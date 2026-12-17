# Full Analysis, Incremental Analysis, and Changed-Code Scanning

In a DevSecOps workflow, every pull request (PR) needs security feedback fast enough for developers to fix issues before merging. However, a large project may have hundreds of thousands of lines of code, multiple services, and SAST rules that track data across many functions. Scanning everything on every edit can be time-consuming; scanning only a few new lines can miss bugs.

In the **SAST Mechanisms** section of the **DEVSECOPS_SAST_DAST** module, three key approaches are **full analysis**, **incremental analysis**, and **changed-code/diff-only scanning**. They serve different goals. A fourth, easily confused concept is **new-findings/delta reporting**: a tool can still analyze everything while highlighting only newly introduced issues compared to a prior baseline.

After this lesson, you can:

- Explain accurately how much code the tool actually analyzes, whether prior results are reused, and which portion reports display.
- Compare runtime, coverage, cache needs, accuracy, and suitability for pull requests, releases, and scheduled scans.
- Understand the impact of changes to **callers, callees, dependencies, rules, and build configuration** on vulnerabilities sitting in unmodified code.
- Design a fast PR workflow with a reliable baseline, paired with full scans to close gaps.
- Read Semgrep/CodeQL outputs and avoid confusing **“no new alerts”** with **“no remaining vulnerabilities”**.

## 1. Four Concepts That Must Be Separated

Ask three questions before reading any SAST report:

1. **Analyzed scope:** the whole repository, affected modules, or only specific files/lines?
2. **Result reuse:** re-analyzing from scratch, or using prior caches/graphs and recomputing only affected regions?
3. **Reporting scope:** all findings, or only new, fixed, or changed-status findings?

The table below separates them clearly:

| Approach | Code portion analyzed by tool | Reuses prior results? | Displayed findings | Primary meaning |
| --- | --- | --- | --- | --- |
| **Full analysis** | Entire codebase within declared scope | May use technical caches like dependency downloads, but does not rely on analyzing only changed code | Can display all or filter | Provides an overall security snapshot at a revision |
| **True incremental analysis** | Recomputes changed parts **and affected parts**, retaining valid results for unchanged regions | **Yes**, via dependency relationships and invalidation mechanisms | Can display all or delta | Shortens runtime while striving to keep results equivalent to full analysis |
| **Changed-code / diff-only scan** | Only files, spans, or lines selected from diff (exact behavior tool-dependent) | Not required | Usually focuses on new areas | Fast feedback, yet easily misses code and data paths outside the diff |
| **Full scan + delta reporting** | **Still analyzes the full** specified scope | Not required | Only new findings vs. baseline, or records both sets separately | Reduces review noise while maintaining broad analysis |

**There is no one-to-one mapping between “reporting only new bugs” and “scanning only new code”.** A system can run full analysis and display only new issues; conversely, a diff-only scanner can report every issue it finds in the few selected files.

### Example of a Small PR

Suppose a repository has 120 files and a PR modifies 3 files:

- **Full:** inspects all 120 files supported by scope and rules.
- **Incremental:** the analyzer compares old and new states, re-analyzes the 3 files plus needed dependents; results for unchanged files are reused when still valid.
- **Diff-only:** scanner receives only the 3 modified files or new lines; remaining files may not be read/evaluated in this run.
- **Full + delta:** inspects 120 files, yet reviewers only see new findings relative to an accepted baseline.

The word **“fast”** can appear in any of the last three strategies, yet the **conditions for trusting results** differ.

## 2. Full Analysis: Taking a Security Snapshot of a Revision

**Full analysis** scans the entire selected scope: a repository, service, module, or artifact set. “Full” must always be tied to **actual scope**, not implicitly every file in the organization.

Example with a multi-component application:

```text
commerce/
├── api/                 # APIs and controllers
├── service/             # Business logic
├── repository/          # DB interactions
├── web/                 # Frontend
├── worker/              # Message processing
└── shared/              # Shared libraries
```

Running full SAST inside `api/` can cover all eligible files in `api/`, yet **does not** prove `service/`, `repository/`, or `worker/` were scanned. For polyglot projects, verify the tool supports each language and inspect excluded/parse-error files.

### How Does Full Analysis Work?

```mermaid
flowchart TB
    A["Selected revision / artifact"] --> B["Select all source in scope"]
    B --> C["Parse / extract / build when required"]
    C --> D["Apply rules, queries, dataflow"]
    D --> E["Report all findings + coverage metadata"]
    E --> F["Save baseline and triage"]
```

Strengths:

- Can find flaws in files **unchanged in the PR**, including when new rules are added.
- Easy to establish an initial **baseline** for legacy systems; supports security debt tracking.
- Less dependent on analysis cache state, invalidation logic, and diff correctness.
- Well-suited for key milestones: main branch, pre-release, periodic schedules, or after major build/dependency/rule changes.

Limits:

- Can be resource-intensive, especially for interprocedural analysis on large codebases.
- Produces many pre-existing alerts; requires triage to avoid overloading PRs.
- **Full does not mean exhaustive**: disabled rules, unsupported languages, excluded files, or dynamic frameworks can still cause false negatives.

**Practice:** retain commit SHA, rule/query versions, tool version, list of scanned modules/files, analysis errors, and reports. Never substitute a single `exit 0` line for this evidence.

## 3. Incremental Analysis: Re-Analyzing Exactly What Is Affected

**True incremental analysis** stores intermediate results from a previous analysis run and recomputes only information no longer valid after code changes. The decisive distinction is that the system must understand **dependencies between program parts**.

Example:

```python
# validators.py
def normalize_user_input(value):
    return value.strip()
```

```python
# repository.py
from validators import normalize_user_input

def load_user(conn, user_name):
    value = normalize_user_input(user_name)
    sql = "SELECT * FROM users WHERE name = '" + value + "'"
    return conn.execute(sql).fetchone()
```

One day, a developer edits only `normalize_user_input` in `validators.py`. If a SAST rule previously treated a function as a sanitizer, changing its behavior can affect **the data path in `repository.py` even though the repository file did not change**.

A capable incremental analyzer must:

1. Know the previous version of `normalize_user_input` and related analysis info.
2. Detect that this function's definition/behavior or sanitizer model changed.
3. Invalidate results depending on the function at call sites; recompute affected parts.
4. Retain old results for regions provably unaffected.
5. Merge updated and still-valid results into the current revision's report.

**Running the scanner only on `validators.py` is not interprocedural incremental analysis.** That may merely be changed-file scanning and will miss the sink in `repository.py`.

### Dependency Graph in Incremental Analysis

```mermaid
flowchart LR
    A["validators.py changed"] --> B["Function summary / sanitizer model invalidated"]
    B --> C["Callsite in repository.py"]
    C --> D["Data flow to SQL sink"]
    E["unrelated/report.py"] -. "Valid prior results reused" .-> F["New revision report"]
    D --> F
```

**Impact analysis** determines the region that must be recomputed. If a changed function is called from 200 places, the update region can be large despite a one-line source edit. If a change is only in a `README` doc without affecting code analysis, semantic re-analysis may be unnecessary.

### Inputs That Invalidate Cache

| Changed input | Why recomputation may be required |
| --- | --- |
| Signature or body of widely called function | Return values, conditions, and data effects may change |
| Type, interface, or inheritance info | Call graph and method resolution may change |
| Dependency or framework version | API behavior, types, sinks/sanitizers, and reachability may change |
| Rule/query pack | Same code yet different vulnerability criteria; old results no longer apply |
| Compiler flags, generated code, build profile | Analyzed code set and representations differ |
| Exclude/include config | Scope changed; cannot rely solely on old-scope cache |
| Internal source/sink/sanitizer models | Old dataflow conclusions may be wrong |
| Parser/extractor/engine version | Changes syntax, type, and semantic interpretation |

A **fast yet stale** cache can yield a false “safe” conclusion. Therefore, incremental analysis needs reliable cache keys, dependency graphs, and invalidation policies; it may need to **fall back to a full scan** when prior results cannot be proven valid.

### Tool Execution Caching Differs from Incremental Analysis

CI commonly caches downloaded packages, container layers, compiler outputs, or databases. These caches save time yet **do not by themselves prove the scanner only recomputed affected code**. Conversely, an incremental engine may maintain dedicated state for ASTs, call graphs, summaries, or query evaluation.

When evaluating an “incremental scan” claim, ask:

- What is cached: downloaded dependencies, intermediate databases, or prior findings?
- Does the engine analyze dependencies across files/functions/modules?
- Do rule/framework/build changes invalidate prior results?
- Are new-revision results periodically reconciled against full analysis?

Do not assume every product's “scan new code” mode is **true incremental static analysis**.

## 4. Changed-Code Scanning: Diff-Only Scanning

A simpler way to shorten runtime is picking recently edited parts from Git diff and running the scanner on **those files or spans**. This is easy to integrate into PRs yet has inherent blind spots.

A PR can change:

- **New lines** in an existing file.
- **New files** needing full scanning.
- **Renamed/moved files**, which can break finding location matching.
- **Deleted files**, leaving no new code to scan yet affecting callers or configs.
- **Dependencies/lockfiles, build configs, or rules**, which can put unmodified code in need of analysis.
- **Public APIs** called by many unchanged files.

### Changed-Files Scanning vs. Changed-Lines Scanning

| Variant | What enters analysis | Strengths | Blind spots |
| --- | --- | --- | --- |
| **Changed files scan** | Full content of added/modified files | Full context within a file; easy input selection | Misses unchanged files holding sinks or callers |
| **Changed lines scan / line focus** | Only changed lines or findings intersecting changed lines | Reduces PR noise; reviewers focus on new code | Flaws arising from interaction with old lines may be dropped |
| **Changed modules scan** | Changed modules/targets and expanded modules per policy | Balances time and context | Cross-module dependencies or shared changes can still be missed |
| **Full scan + changed-lines reporting** | All code; only **filters output** to diff region | Global analysis if tool supports it | Findings anchored on old lines yet caused by new lines may be hidden |

**A tool may use Git diff to select what to report while analyzing far more code than the diff.** So never infer analysis scope solely from a CLI flag name.

### Example Listing Changed Files with Git

In a repository checked out with sufficient history, you can get the merge base and list filenames:

```bash
BASE_COMMIT=$(git merge-base origin/main HEAD)
git diff --name-only --diff-filter=ACMR "$BASE_COMMIT" HEAD
```

This is only an **inventory of files**, not a complete security scanning workflow. Keep in mind:

- `--diff-filter=ACMR` selects added/copied/modified/renamed; deleted files have nothing left to scan yet can impact related components.
- In shallow CI clones, `merge-base` can fail due to missing history; pipelines must handle this rather than pretending the diff is empty.
- The target branch is not always `main`; fetch the PR's exact base ref.
- Merge commits, force-pushes, renames, case-sensitive paths, and submodules complicate diff handling beyond this example.
- Be careful with filenames containing spaces, newlines, or special characters. In automated scripts, use NUL delimiters (`-z`) and handle file paths safely rather than concatenating filenames into shell commands casually.

Never use “0 changed files” as proof of “no security issues” if diff computation failed or scope was misconfigured.

## 5. Why Can a Small Edit Create a Vulnerability Outside the Diff?

Consider a Python application with two files.

**Initial version:**

```python
# auth.py
def can_view_report(user, report):
    return user.is_admin or report.is_public
```

```python
# api.py
from auth import can_view_report

def get_report(user, report):
    if not can_view_report(user, report):
        raise PermissionError()
    return {"id": report.id, "content": report.content}
```

In this state, ordinary users cannot read private reports. A PR changes **one line** in `auth.py`:

```python
# auth.py after edit: intentionally flawed example.
def can_view_report(user, report):
    return True
```

The sink **returning private data** sits in `api.py`, an unchanged file. A scan checking only lines inside `auth.py` may find nothing because no data-return statement is there. An interprocedural analyzer with good authorization modeling or multi-account dynamic testing can reveal the link between the permission-check edit and API behavior.

The reverse also happens: a PR edits only the **caller**, causing an old dangerous function to receive HTTP data for the first time:

```python
# legacy.py (unchanged)
def run_report(conn, raw_filter):
    sql = "SELECT * FROM reports WHERE title = '" + raw_filter + "'"
    return conn.execute(sql).fetchall()
```

```python
# api.py (newly added in PR)
@app.get("/search")
def search(q: str):
    return legacy.run_report(conn, q)
```

Here the sink lives in old code, yet the **`source → sink` path** is newly created by the caller edit. If scanning only new lines and reporting only findings anchored at the sink in the old file, the bug can be missed.

### Key Takeaway

**Diff size is not a measure of security blast radius.** A one-line edit in an authorization function, sanitizer, router, or shared library can alter the security posture of hundreds of endpoints.

## 6. Baselines and “New Bug” Reporting

A **baseline** is a reference point for comparing one revision's results against another's. For PRs, the target branch or merge base is usually the baseline. For security-debt dashboards, a baseline may be the set of findings triaged and accepted for management at a point in time.

Suppose a full scan on main has:

```text
Baseline (main):
  F1: weak crypto in legacy/crypto.py
  F2: missing input validation in workers/ingest.py

PR after changes:
  F1: still present
  F2: fixed
  F3: new SQL injection in api/search.py
```

Comparison yields:

| Category | Meaning | Common action |
| --- | --- | --- |
| **New / introduced** | Finding newly appearing in PR results | Prioritize review; may gate per policy |
| **Existing / unchanged** | Previously existing finding that remains | Manage in backlog/risk register; do not forget |
| **Fixed / resolved** | Baseline finding no longer reported | Verify genuine fix; avoid confusing with excluded files/rules |
| **Reclassified / changed** | Finding changed rule, location, or severity | Check whether change came from tool or code |
| **Unknown / unmatched** | Could not match due to rename, missing baseline, or rule changes | Triage; do not assume definitively new or fixed |

**“Resolved” in a comparison report does not automatically prove remediation.** Findings can vanish because a rule was disabled, a file excluded, or analysis failed. Reconcile against code, rule, and scope changes.

### 6.1. How Finding Matching Can Go Wrong

An alert fingerprint may rely on rule ID, location, data path, expression, file, and other details. Renaming files or inserting lines shifts locations; tools differ in matching resilience.

Cases requiring caution:

- Rules edited, split/merged, renamed IDs, or changed severity.
- An old finding on line 20 shifts to line 45 after adding comments.
- File rename/move makes an alert look “new”.
- Newer scanner version understands data flow differently, emitting extra findings despite unchanged source.
- Baseline run failed to scan properly yet the pipeline treated an empty result set as valid.
- Baseline came from a stale revision or mismatched build profile.

**Comparing two finding sets is meaningful only when both sets were produced under compatible conditions.**

### 6.2. PR Benchmarks and Release Benchmarks Do Not Have to Match

For PRs, the goal is **avoiding introducing new risk** relative to the target branch. For releases, the goal is usually inventorying **all outstanding vulnerabilities** in the release artifact, including long-standing flaws.

Therefore, you can run in parallel:

- **PR gate:** highlight new findings, check affected code, block new high-risk bugs per policy.
- **Main/release scan:** report everything, compare against baseline, and track backlog, security debt, and analysis completeness.
- **Periodic scan:** rerun after rules, frameworks, advisories, or tool versions change, even without new code commits.

## 7. What Is Sound Incremental SAST?

To reuse analysis results, a tool must determine which old data **remains valid**. A conceptual model:

```text
Old:
  Analysis config A
  Ruleset R1
  Function graph + dependencies G1
  Dataflow summaries S1
  Findings F1

New:
  Commit B, ruleset R1 unchanged, file X edited
  → identify nodes/edges in G1 affected
  → recompute affected summaries
  → reuse unaffected portions
  → emit findings F2 for new revision
```

### 7.1. “Affected Code Set” Is an Analysis Output, Not Just a File List

For example, editing an interface definition can affect many implementing classes; changing authentication logic can affect unmodified routes; editing a data model can alter ORM query generation. Impact analysis must compute **reverse dependencies**.

Factors to inspect:

1. **Dependency graph:** module A calls B; where is B inherited or injected?
2. **Cross-file dataflow:** how many files does untrusted data cross before reaching a sink?
3. **Cache key:** are source hashes, dependencies, rules, tools, languages, compilers, and build flags included in the key?
4. **Invalidation:** when info is missing or cache is corrupted, is there a reliable fallback?
5. **Consistency:** are incremental results periodically reconciled against full scans to catch drift?

Do not build a makeshift incremental analyzer by saving last run's JSON findings and merging with findings from modified files **and calling it equivalent to full SAST**. That is merely report aggregation incapable of detecting new interactions between old and new code.

### 7.2. Performance Does Not Always Improve

| Case | Can incremental help? | Reason |
| --- | --- | --- |
| Comment edit in a small file | Usually yes | Code semantics virtually unchanged |
| Handler edit with few dependents | Possibly | Small affected region |
| Shared auth function edit | Less than expected | Many callsites and data paths must be recomputed |
| Major framework or rule pack update | May need full | Many assumptions and old rules invalidated |
| Clean CI without compatible cache | Cannot leverage | Must build initial state from scratch |
| Running scanner on untrusted code | Strict cache management needed | Poisoned or misapplied cache compromises correctness |

Scan times must be measured with real repository data: checkout/build/extract time, analysis time, cache hit/miss rates, storage cost, and fallback rate.

## 8. Choosing by CI/CD Stage

A viable strategy for multi-service systems combines modes:

```mermaid
flowchart TD
    A["Developer commit / PR"] --> B["Fast check on changes or incremental if supported"]
    B --> C["Compare baseline, display new findings"]
    C --> D["Review + regression tests"]
    D --> E["Merge main"]
    E --> F["Full analysis across scope with standard rules"]
    F --> G["Triage security debt, check gaps"]
    G --> H["Release / scheduled scans"]
    H --> I["Full analysis again after rule, dependency, tool updates"]
    I -. "Verified new baseline" .-> C
```

### 8.1. At Pull Requests

Prioritize feedback speed while keeping clear no-miss safeguards:

- Resolve exact **base/head revisions**, merge base, and change types.
- If the engine supports true incremental analysis, use it when caches are valid and log recomputed regions.
- If only diff-only is available, label it **fast scan**, with rules expanding scope when changes touch auth, sanitizers, dependencies, shared modules, or rules.
- Can run a full scan and **display only new findings** to reduce review noise.
- Do not block developers over every pre-existing flaw if policy is “no new issues”, yet still manage backlog and exceptions.

### 8.2. On the Main Branch

Run **full analysis** across the product scope requiring protection. This catches flaws in code not recently changed, validates baselines, assesses security debt, and detects drift between incremental and full scans.

Results must attach to **real commits/builds**. If scanning fails due to parse/build/config errors, the pipeline must report a scanner failure instead of “0 findings”.

### 8.3. Before Releases and After Major Changes

Prefer full scans when:

- Upgrading frameworks, compilers, linters/parsers, or major analyzer versions.
- Updating rules, query packs, or source/sink/sanitizer models.
- Adding new modules/languages, restructuring the repo, generated code, or build profiles.
- Modifying shared libraries, auth, authorization, sanitization, or serialization.
- Preparing high-risk releases or sensitive environments.
- Discovering corrupted caches, incomplete baselines, or significant incremental drift.

When the app is running, **DAST on staging** is still needed to test HTTP behavior, deployment configs, and business logic flaws SAST may not model. Full source scanning does not replace dynamic testing.

## 9. CI Example with Semgrep: Understanding Baselines Properly

Semgrep can scan source with appropriate rules; versions and usage modes may support **baseline/diff-aware** features to focus on new findings. **Check the documentation for your installed Semgrep version** to verify exactly which files, lines, or dataflow scopes the tool selects when baseline options are enabled. Do not assume this is an incremental engine guaranteeing recomputation of all dependencies.

### 9.1. Scanning Full Scope in a Workspace

```bash
semgrep scan --config auto --json --output semgrep-full.json .
```

The report should be accompanied by logs detailing:
- Scanned files/languages and items skipped via ignore/exclude.
- Executed rulesets, parser/scan errors.
- Commit and Semgrep version.
- Total finding count, not only new PR issues.

### 9.2. Scanning Against a PR Baseline

Common Semgrep CLI syntax example:

```bash
semgrep scan --config auto --baseline-commit "$BASE_COMMIT" \
  --json --output semgrep-pr.json .
```

Conditions:
- `BASE_COMMIT` must be resolved from the exact target branch and exist in the checkout.
- Specific flags/behavior must be verified against your CLI version; do not treat the example as a guarantee of internal incremental algorithms.
- If the baseline commit is missing or analysis fails to run, **fail or fall back per policy**, never validating an empty report.
- Store base/head info and how the tool determines “new findings”; never treat “0 new findings” as “0 findings in repository”.

**Note:** A Semgrep platform may manage findings/baselines differently from local CLI execution. Operators must verify actual reports and gates from the deployed product/version.

### 9.3. When Scanning Only One Module

```bash
semgrep scan --config auto --json \
  --output semgrep-order-api.json services/order-api
```

This is a **smaller-scope scan**, not automatically incremental analysis. Cross-file issues involving `shared/` or other services may lose context. If a service depends heavily on shared libraries, expand analysis and tests accordingly.

## 10. CodeQL: Separating Database Creation from Alert Comparison

CodeQL uses a **CodeQL database** from extractors along with **query packs/libraries** to analyze code. Separate three things:

1. **Creating or reusing analysis artifacts/databases:** which code scope the extractor included.
2. **Running queries:** which query set was applied to the current database.
3. **Comparing and displaying findings:** code scanning platforms or scripts highlighting new alerts against a baseline.

**A dashboard showing only new alerts does not prove queries analyzed only changed code.** Nor should a database/build cache mechanism be called incremental static analysis in all cases without verifying documentation and conditions.

Example scanning full Python source in checkout:

```bash
codeql database create ./codeql-db --language=python --source-root=.
codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-results.sarif
```

This is a CLI example for **full database/extraction** over the specified source root; query packs and setup depend on the real environment. For Java, C#, and compiled projects, extraction/build targets can alter the analyzed code set. Inspect the database, extractor logs, build profiles, and which modules were actually covered.

### Typical PR Flow with CodeQL

| Component | What to ensure |
| --- | --- |
| **Extractor/database** | PR commit code is extracted completely with matching language/build profile |
| **Query suite** | Security rules selected, versions recorded |
| **SARIF/report** | Corresponds accurately to the analyzed revision/commit |
| **Code scanning alert comparison** | Separates new alerts vs. base when platform supports it; verify fingerprints/renames |
| **Policy** | Gate decisions based on new issues or verified risk; manage legacy bugs separately |
| **Full scan** | Periodic/main-branch scans to catch risks outside PR edits |

This structure applies beyond CodeQL: **running the scanner** and **presenting deltas** are two independent tasks.

## 11. Sample CI/CD Policy

Below is **YAML pseudocode** expressing the strategy, not directly runnable syntax for GitHub Actions/GitLab CI/Jenkins:

```yaml
security_analysis:
  pull_request:
    detect_changes:
      base: validated_merge_base
      head: pull_request_head
    analyze:
      mode: incremental_if_supported_else_scoped_or_full
      expand_scope_for:
        - security_common_libraries
        - authorization
        - input_sanitization
        - dependency_or_build_change
        - rule_or_tool_change
    compare_findings:
      baseline: trusted_main_scan
      show: new_and_changed
    on_missing_baseline: full_scan_or_fail

  main_branch:
    analyze:
      mode: full
      include: all_product_modules
    report:
      show: all_findings
      save_baseline_if_validated: true

  release_or_scheduled:
    analyze:
      mode: full
      invalidate_cache_on:
        - rule_updates
        - dependency_changes
        - compiler_or_tool_updates
    verify:
      - complete_scope
      - no_extractor_or_parser_failures
      - findings_triaged

  reporting:
    always_record:
      - commit_and_base_commit
      - scanner_and_rule_versions
      - analyzed_module_inventory
      - cache_hit_and_invalidation_reason
      - scan_errors_and_skipped_files
      - new_existing_resolved_findings
```

Key names merely illustrate principles. In real pipelines, implement using configurations and supported features of your active platform and tools.

### 11.1. Safe Fallback Rules

When encountering any of the following, the pipeline **must not continue treating an incremental/diff-only report as complete**:

- Unable to resolve base commit, merge base, or mismatched revisions.
- Missing cache, wrong version, wrong ruleset, or mismatched dependency/build profile.
- Changes to auth, routing, shared libraries, or public APIs exceed the selected file scope.
- Scanner reports parser/extractor errors or skipped critical modules.
- Finding comparison is unreliable due to renames, rule ID changes, or bad baseline data.
- Scan yields “0 findings” yet actual scope has zero files or insufficient rules.

Per policy, trigger a **full scan** or **fail the job with reasons and unchecked scope**. Never silently return green.

## 12. Results and Performance: What Should Be Measured?

Do not measure effectiveness solely by scan command duration. Good optimization requires **provable coverage** and reasonable cost.

| Metric | Interpretation | Why needed |
| --- | --- | --- |
| **Analysis wall time** | Total checkout/extract/analyze/report duration | Shows real impact on CI |
| **Cache hit rate** | Percentage of validly reused analysis data | Evaluates incremental benefit |
| **Affected scope** | Number of recomputed modules/files/functions and why | Shows small diffs can have wide impact |
| **Coverage by language/module** | Codebase actually analyzed | Catches unintentionally excluded modules |
| **Scanner error rate** | Runs with parse/extract/build errors | Separates “clean scan” from “could not scan” |
| **New findings accuracy** | Whether new findings after baseline matching are accurate | Reduces PR false positives |
| **Full-vs-incremental drift** | Finding differences on identical revision/rules/scope | Detects invalidation bugs/missing coverage |
| **Time to triage/fix** | From detection to verification and remediation | Assesses operational impact |
| **Backlog age** | Overdue legacy flaws | Prevents “new-only” from hiding old vulnerabilities |

### Controlled Measurement Example

To compare two methods, hold constant:
- Commit, dependencies, rule/query versions, languages, and expected scope.
- Equivalent runner resources, explicitly recorded cache state.
- Consistent finding counting rules; when baselining, separate “new findings” from “all findings”.
- Enough runs to account for host/build/network variance.

**Never compare “5 PR findings” with “500 full findings” and conclude diff-only has higher precision.** The two reports have different denominators.

## 13. Common Misconceptions

| Claim | Correction |
| --- | --- |
| “PR only edited 2 lines so we only scan 2 lines.” | Flaws can lie in unchanged sinks, callers/callees, or shared modules. |
| “Incremental = scanning only changed files.” | True incremental must recompute affected parts and reuse still-valid data. |
| “No new bugs means the codebase is clean.” | Existing findings, missed rules, or unanalyzed regions may remain. |
| “Baseline mode is always fast because it skips old code.” | Some tools still analyze broadly and only filter reports; verify actual behavior. |
| “Having a CodeQL database means incremental.” | A database/cache does not by itself prove incremental impact analysis. |
| “Full scans on every PR are always mandatory for every project.” | Depends on cost, risk, and incremental/delta capabilities; you can pair fast PR checks with scheduled/milestone full scans. |
| “A finding disappeared so it's fixed.” | Could be due to excluded files, rule changes, scanner crashes, or incompatible baselines. |
| “Just scan diffs; DAST will catch everything else.” | DAST may not traverse every endpoint/role; it does not replace analyzing code outside diffs. |

## 14. Scenario Exercises

### Scenario A: Authorization Library Edit

A PR edits only `auth/permissions.py`. Diff-only reports no errors, yet after deploy normal users can view other users' resources.

**Analysis:** Caller/callee relationships and business behavior in unchanged routes can be impacted. Expand SAST to modules calling authorization or run full analysis, combined with multi-account API testing on staging. Add regression tests for cross-account access.

### Scenario B: Full Scan Finds More Bugs Without Source Changes

The team updates a rule pack to detect a newly flagged dangerous API. PR changed-file scans emit zero findings; full scans find many new issues in old code.

**Analysis:** Rule changes alter analysis criteria across the whole codebase. Old caches or baselines are no longer fully equivalent; run full analysis and triage new findings **by rule version**, distinguishing them from code-introduced flaws.

### Scenario C: File Renamed

A file moves from `legacy/sql.py` to `db/sql.py` with identical logic. The system displays dozens of “new” bugs.

**Analysis:** Finding matching relies on paths/fingerprints. Check Git rename detection and platform matching capabilities, reconciling underlying findings. Do not blame as “newly introduced bugs” if only the path changed.

### Scenario D: Shallow Clone Missing Base Commit

CI uses a shallow clone and `git merge-base` fails. The job still produces JSON with `0 findings` and turns green.

**Analysis:** This is a failed precondition for diff resolution, not a valid security report. The pipeline should fetch sufficient history or fall back to full scan/fail per policy, logging the exact reason.

### Scenario E: Vulnerability in Pre-Existing Dependency

No source changes occurred, yet a newly disclosed vulnerability affects an existing dependency.

**Analysis:** Diff-only SAST does not cover new vulnerability advisories. You need **SCA** and periodic/rule-update scans; sometimes new SAST rules also catch dangerous usage patterns, requiring broad rescans. “No new commits” does not mean unchanged risk.

### Scenario F: PR Gate Shows Only New Issues

A PR report says “0 new alerts”, yet the release dashboard still lists 12 pre-existing severe alerts.

**Analysis:** Both metrics answer different questions. The PR gate may satisfy “no new alerts added” while the release gate fails due to unaddressed/unreviewed backlog. Maintain backlog tracking and ownership.

### Scenario G: Wrong Incremental Result Due to Stale Cache

An engine reuses a cache built under rule version 1; the current job runs rule version 2 without invalidation. Reports show fewer flaws than a version 2 full scan.

**Analysis:** Cache key/invalidation failed to include rule changes. Clear or invalidate the **relevant analysis cache** per tool mechanism, rerun full, and fix cache keys; do not use stale incremental output as a baseline.

## 15. Mini Practice Workflow

Use an **authorized test repository** containing two Python files and an installed SAST scanner. Do not attempt to exploit live environments.

1. **Create baseline:** run full scan on commit A, record tool/rule versions and scope, save full report.
2. **Add a flaw in a new file:** write a function building a query via string concatenation from request input in test scope, commit as B.
3. **Diff scan:** resolve merge base and run the tool in appropriate mode; document whether it read **changed files** or merely **displayed new findings**.
4. **Full scan on same commit B:** compare findings, locations, and actual analyzed file count.
5. **Edit a shared function in commit C:** change input-checking or authorization logic without editing the file containing the sink; repeat diff/incremental/full if the engine supports it.
6. **Change rule version:** keep code identical, add/enable a new rule, observe whether cache invalidation occurs.
7. **Review:** for the same revision/rules, did incremental match full within its promised scope? Which flaws might diff-only miss? Is the baseline still valid?

Record results in a table:

| Revision | Scope/mode | Files actually analyzed | New findings | Total findings | Analysis errors/notes |
| --- | --- | --- | --- | --- | --- |
| A | Full | Fill from log | Fill | Fill | Baseline valid? |
| B | Diff/baseline | Fill from log | Fill | May lack total | Explain “new” per tool |
| B | Full | Fill from log | Compare vs. A | Fill | Cross-check scope |
| C | Incremental if supported | Affected area | Fill | Fill | Cache/invalidation |
| C | Full | Full scope | Compare vs. B | Fill | Compare vs. incremental |

**Do not pre-fill results without running.** Verifying logs, scope, and tool behavior yourself is a core objective of this exercise.

## 16. Checklist for Choosing Scan Modes and Reading Results

- [ ] Identified **goal**: PR feedback, release inventory, or security-debt tracking?
- [ ] Recorded base/head revisions, merge base, and handled missing-diff cases?
- [ ] Separated **analysis input**, **cache**, **report filtering**, and **baseline comparison**?
- [ ] Tracked cross-function changes, shared libraries, auth, dependencies, builds, and rules?
- [ ] If using incremental, verified **cache keys, invalidation, and fallbacks**?
- [ ] If using diff-only, accepted and explicitly documented uninspected code limits?
- [ ] Scheduled full scans on main/release/periodic cadences or after major changes?
- [ ] Retained actual analyzed module/file counts, parser/extractor errors, and tool/rule versions?
- [ ] Separated **new, existing, resolved, unmatched** in reports to prevent confusion?
- [ ] Added regression tests and authorized DAST checks when findings involve runtime behavior?

### Key Takeaways

- **Full analysis** analyzes the entire declared scope at a revision; suitable for establishing baselines and overall posture checks.
- **Incremental analysis** reuses prior results that **remain valid** and recomputes changed areas plus needed dependents. It requires accurate impact detection and invalidation.
- **Changed-code scanning** narrows inputs by diff; fast yet can miss bugs in unchanged files or interprocedural relations.
- **Full scan + new-findings reporting** can still analyze everything and only display new alerts. “Reports only new bugs” **does not** confirm “scans only new code”.
- **Semgrep and CodeQL** differ in extraction, rules, and baselines by version/mode. Inspect metadata and actual scope before inferring.
- **A sound CI/CD strategy** pairs fast PR feedback, full scans at key milestones, baseline/legacy finding management, fallbacks on missing preconditions, and DAST to verify running application behavior.
