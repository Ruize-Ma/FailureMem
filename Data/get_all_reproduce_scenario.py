from datasets import Dataset, load_dataset
from typing import cast
import subprocess
import os
import json
import requests
import time
import re
import logging

github_token = ""  # Replace with your GitHub token

os.makedirs("Reproduce_Scenario", exist_ok=True)
logging.basicConfig(
    filename="Reproduce_Scenario/errors.log",
    level=logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

def run_command(command, cwd=None):
    result = subprocess.run(command, cwd=cwd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Command failed (exit {result.returncode}): {result.stderr[:500]}")
    return result.stdout.strip()

def search_github_issues(repo, pull_id):
    search_url = "https://api.github.com/search/issues"
    headers = {"Authorization": f"token {github_token}"}
    query = f'repo:{repo} is:pr {pull_id}'
    params = {'q': query}

    response = requests.get(search_url, headers=headers, params=params)

    if response.status_code == 200:
        search_results = response.json()
        if search_results['total_count'] > 0:
            return search_results['items'][0]['html_url']
        else:
            logger.warning(f"GitHub search: no results for {repo}#{pull_id}")
            return None
    else:
        error_msg = ""
        try:
            error_body = response.json()
            error_msg = error_body.get('message', '')
        except Exception:
            error_msg = response.text[:200]
        logger.warning(
            f"GitHub API {response.status_code} for {repo}#{pull_id}: {error_msg}\n"
            f"  Headers: {dict(response.headers)}\n"
            f"  URL: {response.url}"
        )
        print(f"  [ERROR] GitHub API {response.status_code}: {error_msg}")
        return None


def read_json_file(file_path):
    with open(file_path, 'r') as file:
        return json.load(file)

def save_bug_info_file(bug_info_file_path, data):
    with open(bug_info_file_path, 'w') as json_file:
        json.dump(data, json_file, indent=4, ensure_ascii=False) 

def save_bug_reproduce_files(file_path):
    html_file_path = file_path + '/index.html'
    css_file_path = file_path + '/style.css'
    js_file_path = file_path + '/script.js'
    with open(html_file_path, 'w') as html_file, open(css_file_path, 'w') as css_file, open(js_file_path, 'w') as js_file:
        html_file.write("")
        css_file.write("")
        js_file.write("")

def save_issue_report_images(problem_statement, save_dir):
    """
    Extract image URLs and download them. Returns (downloaded, skipped, failed) counts.
    """
    os.makedirs(save_dir, exist_ok=True)

    if type(problem_statement) == str:
        img_url_pattern = r'!\[.*?\]\((https?://[^)]+\.(?:png|jpg|jpeg|gif|bmp|svg))\)'
        image_urls = re.findall(img_url_pattern, problem_statement)
    elif type(problem_statement) == list:
        image_urls = problem_statement
    else:
        return 0, 0, 0

    if not image_urls:
        return 0, 0, 0

    downloaded, skipped, failed = 0, 0, 0
    for idx, url in enumerate(image_urls, 1):
        filename = os.path.join(save_dir, url.split("/")[-1])
        if os.path.exists(filename) and os.path.getsize(filename) > 0:
            skipped += 1
            continue
        try:
            response = requests.get(url, stream=True)
            response.raise_for_status()
            with open(filename, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            downloaded += 1
        except requests.exceptions.RequestException as e:
            failed += 1
            logger.warning(f"Image download failed: {url}\n  Error: {e}")

    return downloaded, skipped, failed

def save_all_repo_scenario(split_dataset, start_idx=0, end_idx=None):
    dataset = cast(Dataset, load_dataset("princeton-nlp/SWE-bench_Multimodal", split=split_dataset))
    total = len(dataset)
    end_idx = end_idx or total
    skip_count, error_count, missing_pull_count = 0, 0, 0
    stage = f"Stage 1: save_info ({split_dataset})"

    for idx, instance in enumerate(dataset, 1):
        if idx - 1 < start_idx or idx - 1 >= end_idx:
            continue
        project_id = instance['instance_id'].split('__')[0]
        bug_id = instance['instance_id']

        bug_info_file_path = f"Reproduce_Scenario/{split_dataset}/{project_id}/{bug_id}/bug_info.json"
        if os.path.exists(bug_info_file_path):
            try:
                existing = read_json_file(bug_info_file_path)
                if existing.get("pull_url") and "http" in str(existing.get("pull_url", "")):
                    skip_count += 1
                    print(f"[{stage}] [{idx}/{total}] {bug_id} ... SKIP (already complete)")
                    continue
            except Exception:
                pass

        bug_info_dict = dict(instance)
        problem_statement = instance['problem_statement']
        repo = instance['repo']
        base_commit = instance['base_commit']
        pull_id = bug_id.split('-')[-1]

        pull_link = search_github_issues(repo, pull_id)
        bug_info_dict["pull_url"] = pull_link
        bug_info_dict["issue_url"] = ''
        bug_info_dict["reproduce_url"] = ''
        bug_info_dict["interaction"] = ''

        for sub in ('BUG', 'FIX', 'PRE', 'IMAGE'):
            os.makedirs(f"Reproduce_Scenario/{split_dataset}/{project_id}/{bug_id}/{sub}", exist_ok=True)

        save_bug_info_file(bug_info_file_path, bug_info_dict)
        save_bug_reproduce_files(f"Reproduce_Scenario/{split_dataset}/{project_id}/{bug_id}/BUG")

        dl, sk, fl = save_issue_report_images(
            problem_statement,
            f"Reproduce_Scenario/{split_dataset}/{project_id}/{bug_id}/IMAGE"
        )
        error_count += fl

        img_detail = f"{dl} downloaded, {sk} skipped, {fl} failed" if (dl + sk + fl) > 0 else "no images"
        if pull_link:
            pull_status = "pull_url OK"
        else:
            pull_status = "pull_url MISSING"
            missing_pull_count += 1
        print(f"[{stage}] [{idx}/{total}] {bug_id} ... OK ({pull_status}, {img_detail})")

        if dl > 0:
            time.sleep(2)

    print(f"[{stage}] Done: {total} total, {skip_count} skipped, {total - skip_count} new, {missing_pull_count} missing_pull, {error_count} img_errors")

def save_all_repo_scenario_image(split_dataset, start_idx=0, end_idx=None):
    dataset = cast(Dataset, load_dataset("princeton-nlp/SWE-bench_Multimodal", split=split_dataset))
    total = len(dataset)
    end_idx = end_idx or total
    error_count, all_skipped = 0, 0
    stage = f"Stage 2: save_image ({split_dataset})"

    for idx, instance in enumerate(dataset, 1):
        if idx - 1 < start_idx or idx - 1 >= end_idx:
            continue
        project_id = instance['instance_id'].split('__')[0]
        bug_id = instance['instance_id']
        image_assets = json.loads(instance['image_assets'])

        image_dir = f"Reproduce_Scenario/{split_dataset}/{project_id}/{bug_id}/IMAGE"
        os.makedirs(image_dir, exist_ok=True)

        dl, sk, fl = save_issue_report_images(image_assets.get('problem_statement', []), image_dir)
        error_count += fl

        if dl == 0 and fl == 0:
            all_skipped += 1
            if sk > 0:
                print(f"[{stage}] [{idx}/{total}] {bug_id} ... SKIP ({sk} images exist)")
            else:
                print(f"[{stage}] [{idx}/{total}] {bug_id} ... SKIP (no images)")
        else:
            detail = f"{dl} downloaded, {sk} skipped, {fl} failed"
            status = "WARN" if fl > 0 else "OK"
            print(f"[{stage}] [{idx}/{total}] {bug_id} ... {status} ({detail})")

        if dl > 0:
            time.sleep(6)

    print(f"[{stage}] Done: {total} total, {all_skipped} skipped, {total - all_skipped} new, {error_count} errors")


def look_all_repo_scenario(split_dataset, start_idx=0, end_idx=None):
    dataset = cast(Dataset, load_dataset("princeton-nlp/SWE-bench_Multimodal", split=split_dataset))

    project_list = []
    all_bug_nums = 0
    reproduce_url_nums = 0
    interaction_nums = 0

    for instance in dataset:
        # print(instance)
        # print(type(instance))

        project_id = instance['instance_id'].split('__')[0]
        bug_id = instance['instance_id']
        bug_info_dict = instance

        repo = instance['repo']
        base_commit = instance['base_commit']
        if repo in ['processing/p5.js']:
            pass
        else:
            continue
        # please find the pull link page
        # pull_link = search_github_issues(repo, pull_id)
        # print(pull_link)
        # bug_info_dict["pull_url"] = pull_link
        # bug_info_dict["issue_url"] = ''
        # bug_info_dict["reproduce_url"] = ''
        # bug_info_dict["interaction"] = ''

        bug_info_file_path = f"Reproduce_Scenario/{split_dataset}/{project_id}/{bug_id}/bug_info.json"

        bug_info_file_dict = read_json_file(bug_info_file_path)

        reproduce_url = bug_info_file_dict['reproduce_url']
        interaction = bug_info_file_dict['interaction']

        if 'http' in reproduce_url:
            reproduce_url_nums += 1
        if 'YES' in interaction:
            interaction_nums += 1

        all_bug_nums += 1

        # break

    # print(type(dataset))
    print(f'Have looked all {all_bug_nums} bug items of the SWE-Bench MultiModel test dataset.')
    print(f'There are {reproduce_url_nums} instances have reproduce url, and {interaction_nums} instances need interaction.')



REPO_CONFIG = {
    "Automattic":          ("https://github.com/Automattic/wp-calypso.git",       "wp-calypso"),
    "chartjs":             ("https://github.com/chartjs/Chart.js.git",            "Chart.js"),
    "diegomura":           ("https://github.com/diegomura/react-pdf.git",         "react-pdf"),
    "processing":          ("https://github.com/processing/p5.js.git",            "p5.js"),
    "markedjs":            ("https://github.com/markedjs/marked.git",             "marked"),
    "GoogleChrome":        ("https://github.com/GoogleChrome/lighthouse.git",     "lighthouse"),
    "alibaba-fusion":      ("https://github.com/alibaba-fusion/next.git",         "next"),
    "bpmn-io":             ("https://github.com/bpmn-io/bpmn-js.git",            "bpmn-js"),
    "carbon-design-system":("https://github.com/carbon-design-system/carbon.git", "carbon"),
    "eslint":              ("https://github.com/eslint/eslint.git",               "eslint"),
    "grommet":             ("https://github.com/grommet/grommet.git",             "grommet"),
    "highlightjs":         ("https://github.com/highlightjs/highlight.js.git",    "highlight.js"),
    "openlayers":          ("https://github.com/openlayers/openlayers.git",       "openlayers"),
    "prettier":            ("https://github.com/prettier/prettier.git",           "prettier"),
    "PrismJS":             ("https://github.com/PrismJS/prism.git",              "prism"),
    "quarto-dev":          ("https://github.com/quarto-dev/quarto-cli.git",      "quarto-cli"),
    "scratchfoundation":   ("https://github.com/scratchfoundation/scratch-gui.git","scratch-gui"),
}


def _find_repo_config(project_id):
    """Match project_id to a REPO_CONFIG entry (substring match)."""
    for key, val in REPO_CONFIG.items():
        if key in project_id:
            return val
    return None


def checkout_all_repo_scenario(split_dataset, start_idx=0, end_idx=None):
    dataset = cast(Dataset, load_dataset("princeton-nlp/SWE-bench_Multimodal", split=split_dataset))
    total = len(dataset)
    end_idx = end_idx or total
    skip_count, error_count, no_config = 0, 0, 0
    stage = f"Stage 3: checkout ({split_dataset})"

    for idx, instance in enumerate(dataset, 1):
        if idx - 1 < start_idx or idx - 1 >= end_idx:
            continue
        project_id = instance['instance_id'].split('__')[0]
        bug_id = instance['instance_id']
        base_commit = instance['base_commit']

        config = _find_repo_config(project_id)
        if not config:
            no_config += 1
            print(f"[{stage}] [{idx}/{total}] {bug_id} ... SKIP (no repo config)")
            continue

        repo_url, clone_repo_dir = config
        clone_dir = f"Reproduce_Scenario/{split_dataset}/{project_id}/{bug_id}/REPO"
        os.makedirs(clone_dir, exist_ok=True)
        repo_path = os.path.join(clone_dir, clone_repo_dir)

        if os.path.isdir(repo_path):
            result = subprocess.run(
                f"cd {repo_path} && git rev-parse HEAD",
                shell=True, capture_output=True, text=True
            )
            if result.returncode == 0 and result.stdout.strip() == base_commit:
                skip_count += 1
                print(f"[{stage}] [{idx}/{total}] {bug_id} ... SKIP (commit {base_commit[:8]})")
                continue

        use_shallow = 'carbon-design-system' in project_id
        try:
            if use_shallow:
                cmd = (f"cd {clone_dir} && git clone --depth 1 {repo_url} "
                       f"&& cd {clone_repo_dir} && git fetch --depth 1 origin {base_commit} "
                       f"&& git checkout {base_commit}")
            else:
                cmd = (f"cd {clone_dir} && git clone {repo_url} "
                       f"&& cd {clone_repo_dir} && git checkout {base_commit}")
            run_command(cmd)
            print(f"[{stage}] [{idx}/{total}] {bug_id} ... OK (cloned + checkout {base_commit[:8]})")
        except Exception as e:
            error_count += 1
            logger.warning(f"checkout failed for {bug_id}: {e}")
            print(f"[{stage}] [{idx}/{total}] {bug_id} ... ERROR (see errors.log)")

    print(f"[{stage}] Done: {total} total, {skip_count} skipped, {error_count} errors, {no_config} no config")


STAGE_MAP = {
    "save_info":  save_all_repo_scenario,
    "save_image": save_all_repo_scenario_image,
    "look":       look_all_repo_scenario,
    "checkout":   checkout_all_repo_scenario,
}

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="SWE-bench Multimodal data preparation")
    parser.add_argument("stage", nargs="?", default="all",
                        choices=["all"] + list(STAGE_MAP.keys()),
                        help="Which stage to run (default: all)")
    parser.add_argument("split", nargs="?", default="all",
                        choices=["all", "dev", "test"],
                        help="Which dataset split (default: all)")
    parser.add_argument("--start", type=int, default=0,
                        help="Start index (0-based, inclusive, default: 0)")
    parser.add_argument("--end", type=int, default=None,
                        help="End index (exclusive, default: all)")
    args = parser.parse_args()

    splits = ["dev", "test"] if args.split == "all" else [args.split]
    stages = list(STAGE_MAP.keys()) if args.stage == "all" else [args.stage]

    for stage_name in stages:
        if stage_name == "look":
            continue
        for split in splits:
            range_str = f", range [{args.start}:{args.end or 'end'}]" if args.start > 0 or args.end else ""
            print(f"\n{'='*60}")
            print(f" Running: {stage_name} ({split}{range_str})")
            print(f"{'='*60}")
            STAGE_MAP[stage_name](split, start_idx=args.start, end_idx=args.end)
