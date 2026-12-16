# Timeouts, Skipped Files, and Analysis Errors Are Not Clean Results

A Java static analysis run finishing with **zero warnings** is not enough to claim the code was thoroughly checked. If the tool **timed out**, **skipped/excluded some files**, **failed to read bytecode**, or **errored during analysis**, the report can show **0 findings** simply because the tool **never saw the problematic code**.

This lesson belongs to the **Guarantees and Limits** chapter of module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. It focuses on interpreting reliability of source and bytecode static analysis results, distinguishing **no defects detected** from **unable to conclude**, and designing IDE, build, and CI workflows so an interrupted scan never turns into a misleading green checkmark.

> **Principle:** “No warnings reported” is an observation about **output**. “Successfully analyzed the entire required scope” is a claim about **process**. Those two facts must be verified **separately** before drawing conclusions.

## Learning Objectives

After this lesson, you can:

1. Distinguish **clean**, **findings**, **incomplete**, **failed**, **not run**, and **unknown** statuses of an analysis run.
2. Explain why timeouts, file exclusions, parser errors, classpath errors, internal exceptions, missing rules, and stale reports can make finding counts equal 0.
3. Design criteria to verify **analysis process coverage**: expected file/module set, attempted set, successfully analyzed set, and skipped set.
4. Build a **three-state quality gate**: PASS, FAIL, and INCOMPLETE/UNKNOWN; never equating execution failure with clean code.
5. Interpret Java analyzer results across IDEs, Gradle/Maven, and CI accurately with respect to source sets, bytecode, dependencies, and rule configurations.
6. Empirically verify that pipelines do not accept empty, missing, or incomplete reports as successful scans.

## 1. Where Does “No Findings” Differ from “Clean Result”?

A **finding** is a specific warning or detection emitted by an analysis rule. Examples: a potential `NullPointerException`, untrusted data reaching a sink, a possibly unclosed resource, or an invalid check.

A **clean result** in the technical sense should be interpreted conditionally:

> Within the **configured scope**, with **enabled rules** and **tool-supported assumptions/models**, the analysis **completed validly** and **reported no findings matching the checked criteria**.

That statement does **not** equal proving the program has no bugs or vulnerabilities. Even a completed scan can miss issues due to rule limits, path modeling, reflection, concurrency, or out-of-scope data.

### 1.1. Four Questions That Must Be Kept Separate

| Question | Example Check | If Unanswered |
|---|---|---|
| **Did it actually run?** | Analyzer task was invoked, not skipped by CI conditions | `NOT_RUN`, not clean |
| **Did it run on the right scope?** | Right modules, source sets, `.java`/`.class`, dependencies, and rules | Results apply only to the scanned scope |
| **Did it complete validly?** | No timeouts, crashes, parse errors, lost reports, or unhandled errors | `INCOMPLETE` / `FAILED` / `UNKNOWN` |
| **Are there any findings?** | Valid report, finding count after baseline/suppression policy | Evaluated **only after** the three checks above pass |

For example, a report shows:

```text
Findings: 0
Processed files: 86
Expected files: 100
Timed out: 9
Parse failures: 5
```

Here **14 files were not successfully analyzed**, so one cannot call the scan “100 clean files.” The proper conclusion is **“no findings reported across 86 processed files; analysis incomplete,”** while investigating the 9 timeouts and 5 parse failures.

### 1.2. Result Interpretation Table

| Situation | Visible Findings | Valid Conclusion |
|---|---:|---|
| All required units processed; rules finished; no findings | 0 | **CLEAN within defined scope/rules** |
| Fully processed, unaccepted findings present | 3 | **FINDINGS**; quality gate may FAIL |
| One file timed out, remaining files have no findings | 0 | **INCOMPLETE**; cannot conclude whole scope clean |
| One module skipped unintentionally | 0 | **INCOMPLETE** due to missing scope |
| Tool did not run because task was disabled | 0 or no report | **NOT_RUN**, not clean |
| Parser errored on a required file | 0 | **INCOMPLETE/FAILED**, depending on error and policy |
| Report missing or unreadable | Unknown | **UNKNOWN/FAILED**, cannot assert clean |
| Tool returns 0 while reusing a report from an old commit | 0 | **Insufficient evidence** for current commit |

A run can also have **both findings and incomplete analysis**. Both pieces of information must be preserved: detected defects require action, while unanalyzed units remain a gap to fix.

## 2. Static Analysis Pipelines Have Multiple Stages That Can Fail

To see why a file yields no findings, look at the general static analyzer pipeline:

```text
[Discover inputs]
       |
       v
[Read source / class / jar]
       |
       v
[Parse and validate format]
       |
       v
[Resolve names, types, dependencies]
       |
       v
[Build AST, CFG, IR, call graph]
       |
       v
[Run rules, data flow, abstract interpretation]
       |
       v
[Aggregate findings + suppressions/baseline]
       |
       v
[Emit report and execution status]
       |
       v
[Quality gate in CI]
```

Failure at any stage can leave part or all of the code **unevaluated**:

- No input files discovered: nothing to parse.
- Unsupported syntax/format in file: cannot build intermediate representation.
- Missing dependencies: incomplete call or type resolution; outcomes depend on tool policy.
- Timeout during CFG/data-flow analysis: no complete conclusion for the method.
- Rule disabled or crashes during execution: no findings generated for defects under that rule.
- Report writing or upload fails: pipeline may never receive real results.
- Quality gate misreads empty/stale report: shows “passed” without fresh evidence.

**Do not assume every tool shares identical stages and failure modes.** Many analyzers run fast AST-based passes, some analyze bytecode, and some use complex interprocedural models. Yet the general rule holds: **each stage has its own success state**, and failure in an earlier stage cannot be turned into evidence of no bugs in a later stage.

## 3. Timeouts Do Not Mean “No Bugs Found”

A **timeout** occurs when an operation is halted for exceeding its time budget. A Java analysis run can time out at multiple levels:

| Timeout Level | Example | Scope Potentially Unanalyzed |
|---|---|---|
| **Rule** | Data-flow rule hits time limit on one method | That rule's conclusion on that method |
| **Method/class** | Loop or branch explosion too large to finish | One or more small units |
| **Module/project** | Analyzer halts after source-set budget expires | Many classes/files |
| **CI job/process** | Runner kills process due to job timeout | All unfinished work, possibly losing the report too |
| **Report upload** | Analysis finished yet upload times out or network fails | Incomplete data in aggregation dashboard |

In static analysis, **complexity can grow sharply** with branches, heap aliasing, context-sensitive call graphs, and abstract state sets. Tools sometimes choose to **stop going deeper** rather than consuming unbounded resources. That can be a sound engineering trade-off, yet must be logged as an **analysis limit**.

### 3.1. Java Example with Multiple Paths

```java
public final class RiskyExample {
    static int lengthOrFail(String input, int mode) {
        String chosen;

        if ((mode & 1) == 0) {
            chosen = input;
        } else {
            chosen = "fallback";
        }

        if (mode > 100) {
            chosen = null;
        }

        return chosen.length(); // Path reaches here with chosen == null.
    }
}
```

If `mode > 100`, the program sets `chosen = null` and `length()` will throw `NullPointerException` (ignoring unrelated prior anomalies in this simple example). A path-aware nullness analyzer can detect this risk.

Yet if the rule times out **before finishing analysis of the method**, a report **containing no warnings** does not prove `chosen.length()` safe. It only says no completed finding was emitted before cutoff.

### 3.2. How Should Timeouts Be Represented?

Instead of:

```text
RiskyExample.java: 0 findings -> CLEAN
```

record:

```text
RiskyExample.java:
    analysis_status = TIMED_OUT
    affected_rules  = [path-sensitive-nullness]
    findings        = unknown/incomplete
```

If the tool already found a finding before timing out, keep that finding. Never **convert** the unanalyzed portion into “checked and bug-free.”

### 3.3. Increasing Timeouts Is Not the Only Fix

When timeouts occur:

1. Identify whether the timeout came from the **runner**, analyzer, rule, or report write/upload.
2. Check logs, call-graph depth, branch counts, heap abstraction, and expensive rules.
3. Ensure the tool has **adequate memory, classpath, configuration, and compatible versions**.
4. Consider splitting source sets/modules, *intentionally* scoping checks, or changing analysis strategy.
5. Raise time budgets appropriately if the cost is acceptable.
6. If it still does not complete, **mark as unverified**, rather than automatically accepting 0 findings.

A timeout can recur systematically on the same class. If CI looks only at finding counts, the hardest-to-analyze code is continuously **dropped from protection** without the team noticing.

## 4. Skipping Files: Scope Changed, Not That Code Became Safe

Files can be skipped intentionally or accidentally:

- **Explicit exclusion:** configuration skips tests, generated sources, or a directory.
- **Implicit exclusion:** glob selects only `src/main/java` and omits other source sets.
- **Module discovery:** a module is excluded from executed tasks or disabled.
- **File filtering:** unsupported format, size, or extension.
- **Incremental analysis:** analyzes only changed files, reusing caches or prior results for the rest.
- **Task skipped / up-to-date:** build system skips re-running the task; if caches or inputs are invalid, conclusions can be wrong.
- **Unsupported language/version:** analyzer skips files containing newer syntax it cannot parse.

**Intentional skipping is not necessarily a bug.** If a project policy excludes generated files because they are not owned source code, `excluded` can be a valid scope decision. Yet the conclusion must state: **“Clean within included scope,”** not “entire repository clean.”

### 4.1. Illustrative Scope Configuration Example

This is **hypothetical YAML for explanation**, not actual configuration syntax for PMD, SpotBugs, or Checkstyle:

```yaml
analysisPlan:
  include:
    - "app/src/main/java/**/*.java"
    - "domain/src/main/java/**/*.java"
  exclude:
    - "**/generated/**"
  requiredModules:
    - "app"
    - "domain"
```

Suppose authorization code actually lives under `gateway/src/main/java/...`, missing from `include`. The pipeline can process every file it **was told to process**, find zero issues, and exit cleanly, yet **module `gateway` was never checked**.

To catch this, compare the **scope applied by the tool** against the **scope required by project policy**. Reading analyzer logs alone sometimes misses modules omitted prior to discovery.

### 4.2. Distinguishing Per-File Statuses

| File Status | Interpretation | Can Be Considered Analyzed Clean? |
|---|---|---|
| `ANALYZED`, no findings, all required rules ran | Successfully analyzed within applicable scope | **Yes, for specific scope/rules** |
| `EXCLUDED_BY_POLICY` | File outside scope per approved policy | No; only **outside evaluation scope** |
| `SKIPPED_UNEXPECTEDLY` | File should have been scanned yet was skipped | **No** |
| `NOT_DISCOVERED` | File in scope yet never enumerated | **No** |
| `UNSUPPORTED` | Format/language not handled | **No** |
| `CACHED_RESULT` | Reused prior result | Only with proof of valid cache for exact input/rule/tool |

In particular, **a file missing from the report** is ambiguous. It might have no findings, have been excluded, or never have been discovered. An **input and processing-status manifest** is needed, not just a list of findings.

### 4.3. For Java Bytecode, “Files” Are Not Always `.java`

Some tools scan `.class` or `.jar` files. If the build system does not compile bytecode for a source set, a bytecode analyzer **will not see** that source set's code.

For instance, running an analysis task on `main` without running the corresponding task for `test` does not mean test code is clean. When modules use annotation processors, generated bytecode, mixed Kotlin/Scala, or external libraries, result scope depends on **artifacts actually fed to the tool**, not just `.java` file counts on disk.

## 5. Analysis Errors Differ from Defects Found in the Program

A **finding** is an issue the analyzer detects **in the code under inspection**. An **analysis error** is a failure **while the tool performs the check**. They must be classified differently.

Examples:

| Error Type | Symptom | Impact on Conclusion |
|---|---|---|
| **Syntax/parse error** | Parser cannot understand file | No complete AST/IR for the file |
| **Type/classpath resolution error** | Cannot locate class, method, or dependency | Related rules may lack required information |
| **Unsupported bytecode/language version** | Unsupported class major version or syntax | Part of artifact remains unanalyzed |
| **Internal analyzer exception** | Stack trace or rule crash | Rule/chunk result interrupted or untrustworthy |
| **OOM/resource exhaustion** | Out of memory, OS kills process | Cannot confirm analysis completed |
| **Report/export error** | Cannot write report file | Quality gate lacks complete evidence |
| **Policy finding** | Null dereference, dead store, taint at sink | Code-check result, not a tool operational failure |

### 5.1. Both Error Sources Can Coexist

```text
Analysis errors: 2
Findings: 5
Analyzed successfully: 83 / 90 expected files
```

Having `5 findings` does not “compensate” for the 7 remaining files not being analyzed successfully. A good system stores **both the finding list and completion status**. A tool may attempt to continue after non-fatal errors; yet the validity of remaining parts follows the tool's own contract and must not be guessed.

### 5.2. Missing Parser or Bytecode Resolver Information Can Lead to “Unknown”

Consider the Java snippet:

```java
static void process(java.util.function.Supplier<String> supplier) {
    String result = supplier.get();
    System.out.println(result.length());
}
```

To decide whether `result` can be null, an analyzer may need the **contract or actual implementations** of `Supplier.get()`. If classpath or call graph is incomplete, the tool may:

- Keep `result` as `MAYBE_NULL` and emit a conservative warning.
- Return **UNKNOWN** due to insufficient model to conclude.
- Skip the rule or mark the result undetermined per policy.
- In some implementations, apply default assumptions that lower or raise warning counts.

Outcomes depend on tool, rule, and analysis policy. **Missing classpath is not equivalent to “result is definitely non-null.”** Similarly, “analyzed all available classes” does not prove all runtime callees were modeled.

## 6. Zero Detections Does Not Prove the Program Has No Bugs

Even when a run **completes technically**, static analysis has limits:

1. **Rule coverage:** without a rule for a bug class, no findings of that class are emitted.
2. **Abstract interpretation:** abstract states may be too coarse or miss inter-variable correlations.
3. **Interprocedural limits:** call graphs, reflection, dependency injection, dynamic proxies, or native calls are incompletely modeled.
4. **Concurrency:** single-threaded results do not prove behavior under data races.
5. **Threat model:** analyzers do not know all business assumptions, authorization rules, or security sinks.
6. **Suppressions/baselines:** findings may be hidden and omitted from new-finding counts.

### 6.1. Soundness, Completeness, and Precision Are Distinct Concepts

In static analysis:

- **Soundness** for a property and model concerns not missing real behaviors/defects in the chosen approximation direction.
- **Precision** concerns the amount of spurious possibilities in results, affecting false positives.
- **Execution completeness** concerns whether the tool finished running all required units.
- **Scope/rule coverage** concerns which code and defect categories were actually checked.

These four concepts do not substitute for one another. An analyzer can complete on 100% of files yet be **unsound for reflection**; a sound analyzer can produce many false positives; and an analyzer with a strong model that **times out** fails to complete.

### 6.2. False Positives and False Negatives Under Incomplete Scope

- **False positive:** reporting a defect along a spurious path due to conservative analysis, lack of path sensitivity, or overly coarse heap abstraction.
- **False negative:** a real bug goes unreported; possibly due to missing rules, missing call edges, unsound assumptions, or the buggy file **never being inspected**.
- **Unknown/incomplete:** insufficient evidence to conclude; neither automatically a false positive nor a false negative of a specific finding.

If source set `billing` is skipped, real bugs in `billing` never get a chance to be reported. That is a **pipeline assurance gap**, not evidence that every method in `billing` is safe.

## 7. Defining a Clear Result Contract for CI

A quality pipeline should **separate at least two dimensions**:

- **Execution/coverage status:** did the run finish completely and cover the right scope?
- **Policy findings status:** are there issues exceeding thresholds that the team must address?

A clean three-state model:

| Gate | Condition | Suggested Action |
|---|---|---|
| **PASS** | Analysis complete, valid; zero policy-violating findings | Allow next step |
| **FAIL** | Policy-violating findings confirmed by valid report | Block or require remediation per policy |
| **INCOMPLETE** | Timeout, unexpected skip, analysis error, not run, missing report, invalid provenance | Do not treat as PASS; investigate/re-run |

A report having **both findings and incompleteness** should retain both. For example, display `INCOMPLETE + FINDINGS_PRESENT` or a two-dimensional status model, rather than discarding findings because the report is incomplete.

### 7.1. Scope Verification Formula

Let:

- `E`: set of **required** analysis units per approved plan (files, classes, modules, or rule-targets).
- `A`: set of units actually **analyzed successfully** by required rules.
- `X`: set of **intentionally excluded** units documented in policy. If a unit is in `X`, it should not appear in `E` for the current check.
- `U = E \setminus A`: portion **lacking valid complete results**.

Then scope completion requires:

\[
U=\varnothing
\qquad\text{or equivalently}\qquad
E\subseteq A.
\]

If tracking counts, a useful metric is:

\[
Coverage_{\mathrm{execution}}=\frac{|E\cap A|}{|E|}\times 100\%.
\]

This metric must clearly define its **denominator**: file count, class count, method count, or `(unit, rule)` pairs. A file might parse while a taint rule times out: counting by file hides rule shortfalls. For interprocedural analysis, units are sometimes **analysis tasks/call-graph components** rather than simple single files.

**Never report 100% when `E` is abnormally empty.** If policy expects source code yet discovery returns 0 files, verify whether the module genuinely has no code or hit a config bug. Minimum input thresholds can be enforced for required modules.

### 7.2. Coverage Calculation Example

Suppose an expected source set has **120** required units:

```text
Analyzed successfully: 108
Timed out:             4
Parse errors:          3
Unexpectedly skipped:  5
--------------------------------
Expected:             120
Findings:               0
```

Then:

\[
Coverage_{\mathrm{execution}}=108/120=90\%.
\]

The run is **INCOMPLETE**, regardless of 0 reported findings. If 5 units were legitimately excluded *before defining E*, they belong in `X` and must be justified by policy scope; omissions must never be silently turned into completion.

### 7.3. Fail-Closed and Fail-Open Policies

- **Fail-closed:** when completion cannot be proven, **forbid** the quality gate from PASSing. Usually suited to mandatory release checks or critical branches.
- **Fail-open:** the pipeline may proceed **under a policy exception**, yet must surface **INCOMPLETE/UNVERIFIED**, recording the reason and owner. Never re-label it as clean.
- **Degraded mode:** if a secondary analyzer fails, other steps may continue; the failed analyzer's status is still reported separately and release policy decides whether to block.

This is an operational risk choice. **Preserving status honesty** is mandatory throughout, even when the team chooses to let the pipeline proceed.

## 8. Designing Auditable Reports

A bare list of findings is insufficient. A trustworthy report or artifact metadata should include:

| Field | Example | Purpose |
|---|---|---|
| `run_id`, timestamp, commit | Job ID + commit SHA | Avoid confusing old reports with new code |
| Analyzer and version | Name, version, rule pack | Know exact engine/rules executed |
| JDK, compiler, dependencies | JDK, classpath, artifact hash | Reproduce Java/bytecode scope |
| Declared scope | Modules, source sets, include/exclude | Define check expectations |
| Actual scope | Manifest of processed files/classes/tasks | Cross-check execution scope |
| Rules enabled/disabled | Rule names/IDs and config | Avoid assuming disabled rules ran |
| Completion | Success, timeout, error, skipped, canceled | Separate scan status from findings |
| Findings | List and severities | Assess detected issues |
| Suppressions/baseline | Hidden count and reasons | Avoid reading `0 new findings` as `0 total findings` |
| Report provenance | Checksum, timestamp, commit/ruleset match | Prevent reusing stale or mismatched artifacts |

An **illustrative** JSON model (not a required schema of any specific tool):

```json
{
  "runId": "ci-423",
  "commit": "abc123",
  "analyzer": "example-analyzer",
  "scope": {
    "requiredUnits": 120,
    "analyzedUnits": 108,
    "timedOutUnits": 4,
    "parseFailedUnits": 3,
    "unexpectedlySkippedUnits": 5
  },
  "ruleExecutionComplete": false,
  "findings": [],
  "executionStatus": "INCOMPLETE",
  "policyGate": "INCOMPLETE"
}
```

`"findings": []` coexists with `"executionStatus": "INCOMPLETE"`. **This is exactly the information to preserve**, instead of converting an empty array into an “all checks passed” signal.

### 8.1. Stale Reports and Caches

Reusing a cache or build artifact can be valid if the tool verifies the **exact cache key** for source code, dependencies, tool version, ruleset, and result-affecting configs. Yet merely checking “report file exists” is insufficient:

```text
report.xml exists
=> does not prove report.xml was generated from the current commit
=> does not prove the analyzer ran with the current ruleset
=> does not prove all required modules were scanned
```

If a cache hit is credible, mark status as **valid cached analysis** and retain provenance. If unverifiable, mark unknown or re-run analysis per policy.

## 9. Exit Codes, Task Failures, and Differences Across IDE, Build, and CI

### 9.1. Exit Code Alone Is Insufficient Without the Tool Contract

A **zero exit code** typically indicates the process exited under success conditions **defined by the tool itself**. It has no universal meaning of “all rules analyzed all files completely with zero findings.”

Some tools use different exit codes for:

- Findings exceeding threshold.
- Configuration or internal errors.
- Insufficient data or unsupported inputs.
- Successful exit with findings written to a report file.

Hence, never apply a blanket rule like `exitCode == 0 ? CLEAN : DIRTY`. Read documentation for the **exact tool and version**, and inspect report completion and scope.

### 9.2. Gradle and Maven Have Multiple Tasks/Source Sets

In Java projects, check tasks are typically attached to Gradle/Maven via plugins. For Gradle, once corresponding plugins are configured, tasks might look like:

```bash
./gradlew --no-daemon check
./gradlew --no-daemon spotbugsMain
```

These are **example commands**, not implying every project has `spotbugsMain` or that `check` includes every analyzer. Task names and lifecycle bindings depend on plugins, build scripts, multi-module structure, and source sets.

Key questions:

1. Is the analyzer actually configured and bound into the current lifecycle?
2. Was the task `SKIPPED`, `UP-TO-DATE`, `FROM-CACHE`, disabled, or actually executed?
3. Are `main`, `test`, integration tests, generated sources, and subprojects in scope?
4. If `compileJava` or a prerequisite task failed, did the bytecode analyzer run at all?
5. Is any task configured with “ignore failures” while actually encountering analysis errors?
6. Which **commit and classpath** does the report correspond to?

For Maven, similarly verify that goal/plugin executions actually bind to the invoked phase; do not infer execution merely because a plugin appears in project config.

### 9.3. IDEs Differ from Official Pipelines

An IDE may show **0 warnings** because:

- It analyzes only open files or editor buffers.
- Project indexing/sync is incomplete.
- Certain rules or inspections are disabled in the profile.
- The analyzer has not resolved dependencies or run interprocedural passes.
- The editor uses unbuilt code while CI analyzes artifacts from another commit.

Conversely, CI may scan whole-module bytecode and apply a different ruleset. When the two differ, compare **inputs, config, completeness, and versions** rather than assuming one side is right by default.

## 10. A Quality Gate That Does Not Swallow Errors

Recommended processing flow:

```text
            [Start analysis]
                     |
                     v
           [Did analyzer run?] -- no --> NOT_RUN / INCOMPLETE
                     |
                    yes
                     v
     [Fresh & valid report?] -- no --> INCOMPLETE
                     |
                    yes
                     v
     [All required units/rules
        finished?] -------------- no --> INCOMPLETE (+ findings if any)
                     |
                    yes
                     v
     [Findings exceed policy?]
                  /        \
                yes         no
                 |           |
                FAIL        PASS
```

### 10.1. Pseudocode for Evaluating Status

This is **pseudocode** for gate design, not a built-in API of any tool:

```text
function evaluate(run, policy):
    if run.wasNotStarted:
        return INCOMPLETE("Analyzer was not run")

    if not run.reportExists or not run.reportMatchesCurrentCommit:
        return INCOMPLETE("Missing or stale report")

    if run.executionHasTimeoutOrError:
        return INCOMPLETE_WITH_FINDINGS_IF_ANY(run.findings)

    required = policy.expectedAnalysisUnits
    successful = run.successfullyAnalyzedUnits
    if not successful.covers(required):
        return INCOMPLETE_WITH_FINDINGS_IF_ANY(run.findings)

    if not run.requiredRulesCompleted:
        return INCOMPLETE_WITH_FINDINGS_IF_ANY(run.findings)

    if run.findings.exceedPolicyThreshold:
        return FAIL(run.findings)

    return PASS("Analysis complete within declared scope")
```

If builds should halt on operational failures, the **quality gate exit code** may return non-zero for both FAIL and INCOMPLETE, while reports still distinguish the cause. Never store only a boolean `success`, as it erases the answer to “did code have findings” vs. “did the tool fail to run enough.”

### 10.2. Common Error-Handling Pitfalls in Scripts

A CI script **must not** do:

```text
try:
    run_analyzer()
catch any_error:
    write_empty_report()
    continue_as_success()
```

That turns **operational failures into fake evidence of zero findings**.

If errors must be caught so the job continues collecting logs, do:

```text
try:
    run_analyzer()
catch error:
    record_execution_error(error)

validate_report_and_scope()

if any_execution_error or missing_required_analysis:
    gate = INCOMPLETE
else:
    gate = evaluate_findings()
```

Some CI platforms allow a failing step while keeping the job running; that can help upload logs, yet **must never change the analyzer status label** from failed/incomplete to clean. Deployment permission must be explicitly decided by higher-level policy.

## 11. Baselines, Suppressions, and “0 New Issues”

Not every warning detected in code appears on the final dashboard. Many workflows apply:

- **Baseline:** list of known findings, reporting only **new findings** after a commit.
- **Suppression:** silencing a finding/rule at a specific code snippet or path.
- **Severity filter:** displaying bugs/security alerts only above a severity level.
- **Policy threshold:** permitting up to a certain number of findings below threshold.

Example:

```text
Raw findings detected:    32
Accepted baseline:        20
Suppressed:                7
New reportable findings:   5
```

If the dashboard shows `5 new`, readers should not think the program has only 5 issues total. Similarly:

```text
Raw findings detected:    27
Accepted baseline:        20
Suppressed:                7
New reportable findings:   0
```

“**No new findings**” differs from “**no findings**.” Baselines and suppressions can be valid policies, yet require **provenance, owners, and review conditions**. In particular, suppressing an entire risky directory or disabling critical security rules creates a blind spot that users mistake for clean code.

**Never use baselines to hide timeouts, skipped files, or internal errors.** Baselines manage **detected findings**, not turning **unanalyzed code** into analyzed code.

## 12. Testing the Quality Gate with Simulated Failure Scenarios

An effective way to trust a pipeline is to **deliberately trigger controlled incomplete scenarios** in a CI test environment.

| Test Scenario | Expected System Behavior | Evidence to Verify |
|---|---|---|
| Analyzer completes cleanly with zero findings | PASS within exact scope | Complete manifest, fresh report, finished rules |
| Introduce clear bug covered by an enabled rule | FAIL or finding per policy | Finding pinned to exact file/rule |
| Trigger controlled timeout | INCOMPLETE, not PASS | Timeout logs and unfinished units |
| Misconfigure missing required module | INCOMPLETE | Gap between expected vs. actual |
| Delete or corrupt report | INCOMPLETE | Report existence/schema check fails |
| Disable/skip analyzer task unexpectedly | NOT_RUN/INCOMPLETE | Task status, missing valid execution evidence |
| Reuse result from an old commit | INCOMPLETE or re-run | Commit/hash/provenance mismatch |
| Suppress/baseline one finding | Hidden as new finding per policy | Suppression/baseline metadata and raw count present |

These tests must run in an **appropriate test branch or sandbox**, never intentionally pushing broken code or disabling checks on release branches. The goal is verifying **the gate catches gaps**, not merely confirming the analyzer catches a few syntax errors.

### 12.1. Testing an “Empty Analysis”

If the pipeline allows zero inputs, test a misconfigured source set where the analyzer sees no files:

```text
Expected required source files: 240
Discovered by analyzer:           0
Findings:                         0
```

The right outcome is **INCOMPLETE**. If the dashboard displays a green “0 issues” checkmark, the quality gate needs fixing because it fails to check **that valid work actually occurred**.

### 12.2. Testing “One Rule Times Out, Other Rules Finish”

Suppose a method is checked by 5 rules: 4 finish, and the 5th (taint analysis) times out. Even if all first four report no findings, the method cannot be marked **complete for all 5 rules**.

A manifest keyed by `(method, rule)` is clearer than one marking `ANALYZED` only at the file level. Rule-level granularity is a technical choice; if the tool cannot export it, document **completeness-measurement limits** rather than inventing precision absent from the data.

## 13. Integrated Practice Scenario

A Java project has three modules:

```text
platform/
  account/   -> 70 required Java files
  billing/   -> 40 required Java files
  gateway/   -> 30 required Java files
```

The team requires nullness and an untrusted-data rule across all three modules. In a CI run:

- `account`: 70 files analyzed successfully, 0 findings.
- `billing`: 36 files succeeded, 4 files timed out on the taint rule.
- `gateway`: 30 files were skipped because the module's check task was omitted from the workflow.
- Dashboard: **“0 new findings — success.”**

Reasonable conclusions:

1. **The whole project cannot be called clean.**
2. `account` can be considered **analyzed clean** within the scope/rules stated above.
3. `billing` has at least **4 units missing complete taint results**.
4. `gateway` was not checked in that CI run.
5. Total units completely analyzed by both rules is **106/140**, assuming the remaining 36 `billing` files and `account` passed both rules.
6. Corresponding coverage is **75.7%** rounded to one decimal place; the figure only has meaning under the definition **files completing all required rules**.

Required actions include: fixing the workflow to check `gateway`, investigating `billing` timeouts, cross-checking manifests, verifying fresh/commit-matched reports, and updating the gate so INCOMPLETE never becomes PASS.

## 14. Self-Check Exercises

### Exercise 1 — Is 0 Findings Clean?

A scan processes 48 of 50 required files; two files time out. The report shows `0 findings` and exit code 0. Can all 50 files be concluded clean? Write one accurate replacement conclusion sentence.

### Exercise 2 — Status Classification

Classify `PASS`, `FAIL`, or `INCOMPLETE` for each case:

1. All required files/rules finish and 0 policy-violating findings occur.
2. All files/rules finish and 3 security findings exceed threshold.
3. Analyzer is disabled yet the job pre-creates an empty JSON `[]` file.
4. One module is skipped due to a typo in task name.
5. Analyzer runs fully and has only accepted baseline findings, zero new findings; public gate policy blocks only new findings.

### Exercise 3 — Computing Coverage

A run expects 80 required units: 64 complete, 6 time out, 5 parse errors, and 5 unexpected skips. Compute execution coverage and the right gate status if zero findings are reported.

### Exercise 4 — Distinguishing Tool Errors from Findings

A Java bytecode scanner emits `unsupported class version` across 10 classes, while reporting 2 nullness defects in processed classes. Can those 2 findings alone decide no issues exist in the 10 skipped classes? What information must be recorded?

### Exercise 5 — Scope and Generated Code

The team approved excluding `generated/**` for auto-generated code, yet the CI maintainer accidentally excluded `security/**` too. Are the two exclusions equivalent? How do you detect the second?

### Exercise 6 — Exit Codes

Why is `exitCode == 0` insufficient to prove the analyzer finished all rules? Name two other evidence sources to verify.

### Exercise 7 — Stale Reports

A new CI job skips running the analyzer yet reads `report.xml` cached from last week's commit and displays “0 issues.” What minimum provenance fields must be checked and what status applies when unverifiable?

### Exercise 8 — Baselines and Suppressions

A report has 23 real findings, 18 in the baseline, and 5 suppressed. The dashboard shows “0 new.” Is that statement accurate? Does it prove the code has no latent warnings?

### Exercise 9 — Testing the Gate on Timeouts

You plan to test the pipeline by simulating a rule timeout. Name signals in logs/reports that must force the gate to INCOMPLETE and one thing never to do to “keep the job green.”

### Suggested Answers

- **Exercise 1:** No. “No findings reported across 48 successfully analyzed files; 2 files timed out so whole-scope results are incomplete.”
- **Exercise 2:** (1) PASS; (2) FAIL; (3) INCOMPLETE/NOT_RUN; (4) INCOMPLETE; (5) may PASS **under the stated no-new-findings policy**, provided baseline is valid and scope/rules actually completed; does not mean zero historical findings across the project.
- **Exercise 3:** `64/80 = 80%`; status INCOMPLETE despite zero findings because 16 units were not processed successfully.
- **Exercise 4:** No. Record failed classes, bytecode/JDK/analyzer versions, unexecuted rules, existing findings, and per-class/unit completion status.
- **Exercise 5:** No. `generated/**` is a policy exclusion; accidental exclusion of `security/**` leaves required scope missing. Compare expected manifest against tool manifest and effective exclusion config.
- **Exercise 6:** Exit codes can reflect different tool-specific conventions. Verify manifest/coverage, timeout/error logs, report completion/provenance, and rule statuses.
- **Exercise 7:** Check commit SHA, timestamp, tool/ruleset versions, source/classpath or artifact hash, and scope. With insufficient evidence, mark INCOMPLETE/UNKNOWN, not CLEAN.
- **Exercise 8:** “0 new” may be accurate relative to baseline/suppression, yet 23 raw or policy-hidden findings remain. Does not prove clean code or complete scanning.
- **Exercise 9:** Timeout counts, rule errors/statuses, units lacking results, and completion flags must force the gate to INCOMPLETE; never catch exceptions to write an empty report or convert non-zero exits into clean status.

## 15. Checklist When Operating Java Static Analysis

Before accepting a scan as **PASS**, cross-check:

- [ ] Evidence exists that the analyzer actually ran or cache was verified for the **current commit**.
- [ ] **Required scope** is declared: modules, source sets, files/classes, and rules.
- [ ] **Actual unit** manifest matches required units after approved exclusions.
- [ ] No timeouts, unplanned skips, unsupported inputs, or parse/resolution/internal errors affect required rules.
- [ ] Report exists, is readable, is not stale, and ties cleanly to analyzer, version, ruleset, and artifact/commit.
- [ ] Findings, baselines, and suppressions are separated from **completion status**.
- [ ] Quality gate distinguishes **PASS**, **FAIL**, and **INCOMPLETE**, preserving findings even when part of the analysis failed.
- [ ] Any decision to proceed when INCOMPLETE is a **documented policy exception**, never displayed under a clean label.
- [ ] Timeout, skipped-task, empty-report, and stale-cache/report scenarios were tested in an appropriate environment.

**Remember:** In static analysis, **0 findings does not mean 0 risk**. Timeouts, skipped files, or analysis errors primarily degrade **completeness and coverage of the check process**; they are **not evidence** that source code or bytecode is safe. To trust a green checkmark in an IDE, build, or CI, you must know **what was scanned, which rules actually ran, whether anything failed, and which version the report belongs to**. Only once scope and execution are verified can “no findings” serve as a clean result **within declared limits**.
