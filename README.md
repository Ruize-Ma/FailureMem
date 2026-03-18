# FailureMem: A Failure-Aware Multimodal Framework for Autonomous Software Repair

<p align="center">
  <img src="assets/main_figure.png" alt="FailureMem Framework Overview" width="100%">
</p>

<p align="center">
  <b>Overview of FailureMem.</b> (Left) Offline memory construction contrasts failed patches against ground-truth fixes to distill hierarchical memory entries. (Center) The Failure Memory Bank stores contextual, cognitive, and code layers for retrieval. (Right) A hybrid workflow–agent architecture uses memory-guided localization and agentic patch generation with active perception tools.
</p>

---

## About

**FailureMem** is a multimodal automated program repair (MAPR) framework that resolves GUI-related software issues by jointly reasoning over source code, textual issue descriptions, and visual screenshots. It addresses three core limitations of existing repair systems:

- **Rigid vs. Aimless:** Workflow-based pipelines constrain exploration, while fully agentic systems lose direction. FailureMem introduces a **hybrid workflow–agent architecture** that uses structured stages for fault localization and an agentic loop for flexible patch generation.

- **Diluted Visual Attention:** Full-page screenshots spread model attention across irrelevant regions. FailureMem equips the agent with **active perception tools** (*Crop* and *Grounding*) to isolate and annotate bug-relevant UI regions, along with an interactive *Bash* environment for repository exploration.

- **No Learning from Failure:** Prior repair agents treat each attempt as an isolated trial. FailureMem builds a **Failure Memory Bank** offline by contrasting historical failed patches against ground-truth fixes. Each entry is organized into three layers—*Contextual*, *Cognitive*, and *Code*—providing retrieval keys, reasoning constraints, and implementation references. At inference, a selector agent retrieves relevant entries to guide both localization and patch generation.

## Results

On **SWE-bench Multimodal** (617 real-world GUI issues across 17 JavaScript repositories), FailureMem consistently improves over the SOTA baseline GUIRepair across all tested LLM backbones:

| Method | LLM | Resolved Rate |
|:---|:---|:---:|
| GUIRepair | GPT-4.1 | 28.8% |
| **FailureMem** | GPT-4.1 | **31.1%** (+2.3) |
| GUIRepair | GPT-5.1 | 29.4% |
| **FailureMem** | GPT-5.1 | **33.1%** (+3.7) |
| GUIRepair | GPT-5.2 | 29.8% |
| **FailureMem** | GPT-5.2 | **33.3%** (+3.5) |
| GUIRepair | Claude 4 Sonnet | 28.6% |
| **FailureMem** | Claude 4 Sonnet | **32.5%** (+3.9) |
| GUIRepair | Claude 4.5 Opus | 31.5% |
| **FailureMem** | Claude 4.5 Opus | **33.8%** (+2.3) |

## Repository Structure

> **Note:** This release includes the data, environment setup, and failure memory bank. The full pipeline code will be released in a future update.

```
FailureMem/
├── Code/
│   └── requirments.txt         # Python dependencies for the runtime environment
├── Data/
│   └── get_all_reproduce_scenario.py  # Script to download and construct the
│                                       # SWE-bench Multimodal reproduce scenarios
│                                       # (issue descriptions, screenshots, repo snapshots)
├── Memory/
│   └── negative_memory.json    # Pre-built Failure Memory Bank (84 entries)
│                                # with Contextual / Cognitive / Code layers
├── assets/
│   └── main_figure.png         # Framework overview figure
└── README.md
```

### Failure Memory Bank

The `Memory/negative_memory.json` contains 84 hierarchical memory entries distilled from failed repair trajectories on the SWE-bench Multimodal dev set. Each entry includes:

| Layer | Fields | Purpose |
|:---|:---|:---|
| **Contextual** (`meta_info`, `signal`) | Issue Summary, Visual Analysis | Retrieval key for matching similar cases |
| **Cognitive** (`cognitive_diagnosis`, `actionable_guidelines`) | Cognitive Diagnosis, Negative Constraints, Golden Principle | High-level reasoning guidance to avoid known failure modes |
| **Code** (`code_contrast`) | Failed Patch Summary, Golden Patch Summary | Implementation-level contrast between incorrect and correct fixes |

### Data Preparation

`Data/get_all_reproduce_scenario.py` automates the construction of reproduce scenarios from SWE-bench Multimodal. It downloads issue metadata, screenshots, and repository snapshots for each instance. Usage requires a GitHub token:

```python
github_token = "your_github_token"
```

### Environment

Install dependencies:

```bash
pip install -r Code/requirments.txt
```

## Citation

If you find this work useful, please cite:

```bibtex
@article{ma2025failuremem,
  title={FailureMem: A Failure-Aware Multimodal Framework for Autonomous Software Repair},
  author={Ma, Ruize and Jiang, Yilei and Zhang, Shilin and Ma, Zheng and Feng, Yi and Ng, Vincent and Wang, Zhi and Yue, Xiangyu and Li, Chuanyi and Lu, Lewei},
  year={2025}
}
```

## License

This project is released for academic research purposes.
