# Reproducing a Missing Report to Distinguish It from Low Coverage

When a Quality Gate reports low coverage or no coverage data, two very different situations can be confused:

- **Genuinely low coverage:** tests ran, the coverage report was generated and imported successfully, yet the fraction of executable code covered by tests is low.
- **Missing coverage report:** tests may have run successfully, yet the report was not generated, not transferred to the analysis step, not read, or failed to map to source code.

If every missing-report scenario is treated as 0% coverage, a team might modify code or write extra tests when the actual fault lies in the pipeline. Conversely, if every no-data result is assumed to be an import error, a team might overlook genuinely low coverage. This hands-on exercise guides a controlled reproduction of both situations to distinguish them using evidence.

In Continuous Inspection, coverage is usually produced by a test runner or coverage collector and then passed to a scanner or analysis platform. Therefore, the entire chain must be checked: running tests, generating the report, archiving the artifact, transferring the artifact, importing the report, mapping sources, computing metrics, and evaluating the Quality Gate. A green check on the test step alone does not prove the report was generated and imported properly.

## 1. Practice Objectives

After this exercise, learners will be able to:

- Describe the coverage data flow from test runner to Quality Gate.
- Distinguish missing, empty, invalid, stale, and valid low-coverage reports.
- Reproduce a missing-report failure in a test environment without altering source code.
- Reproduce genuinely low coverage with a valid report on the same sample code.
- Verify a report belongs to the exact commit, test run, and module.
- Isolate faults to generation, storage, transfer, import, or source mapping.
- Emit an appropriate pipeline status when data is missing.
- Restore artifact flow and verify post-fix results.
- Preserve evidence so others can reproduce and review.

The goal is not to hit a particular coverage percentage. The goal is to pinpoint the true cause of the outcome and ensure the system never emits Passed or Failed based on missing or wrong data.

## 2. Coverage Flow Model in CI

Coverage typically passes through several independent steps. Each step can succeed or fail separately.

~~~text
Checkout source at commit SHA
          |
          v
Build / compile
          |
          v
Run tests with coverage instrumentation
          |
          v
Generate coverage report
          |
          v
Verify report path, size and format
          |
          v
Upload / archive report artifact
          |
          v
Download artifact in analysis job
          |
          v
Scanner imports coverage report
          |
          v
Map report entries to source files
          |
          v
Calculate coverage for configured scope
          |
          v
Evaluate Quality Gate and publish result
~~~

Distinguish at least seven questions:

1. Were the tests actually executed?
2. Was coverage instrumentation enabled?
3. Was the report generated?
4. Was the report archived as an artifact?
5. Did the analysis job receive the exact artifact?
6. Could the scanner read the format and map the report to sources?
7. Were metrics calculated over the right scope and baseline?

If a step is missing, the final state may be No Data or Analysis Incomplete. Only when every step is valid and the ratio is low is there evidence of low coverage within the measured scope.

## 3. Distinguishing Coverage States

Do not use a single 0 for every situation.

| State | Meaning | Required Evidence |
|---|---|---|
| Valid coverage, high | Valid report and high ratio | Report generated, imported, has denominator and numerator |
| Valid coverage, low | Valid report but low ratio | Executable/coverable lines present, covered lines low, import succeeded |
| Missing report | Report not found at configured location | File absent or artifact not transferred |
| Empty report | File exists yet empty or lacks coverage records | Size/record count and parser logs |
| Invalid report | Wrong format or unparseable file | Parser error, schema/format mismatch |
| Stale report | Report from a different commit, branch, or run | Report metadata mismatches current SHA/run |
| Unmapped report | Report readable yet fails to map to source | Source path mismatch, 0 files mapped, or mapping warnings |
| Partial coverage | Only some modules/test suites have reports | Module/file list and per-artifact status |
| No data | Insufficient data to calculate metric | No valid report or metric inapplicable |

**No Data does not mean 0%.** 0% coverage can be concluded only when valid data proves eligible code exists with zero lines or branches covered under the metric definition. Without a report, the system does not know what coverage is.

Some platforms display 0, Unknown, N/A, or unevaluated conditions when a report is missing. Understand your tool's exact behavior and Quality Gate configuration; do not infer solely from dashboard colors or labels.

## 4. Distinguishing Test Success from Coverage Report Success

A test job can exit with code 0 without generating a report. Common causes include:

- The test runner ran without the coverage agent enabled.
- Coverage plugins or dependencies were not loaded.
- Report generation is disabled in build configuration.
- The report was written to a path different from what the pipeline expects.
- Test tasks did not run due to filters or conditions.
- Reports were generated in a submodule while the pipeline checks the root directory.
- Artifact upload ran only under conditions that were not met.
- Artifacts expired or were not downloaded in the downstream job.

Check three statuses separately:

| Step | Example Status | What Can Be Concluded? |
|---|---|---|
| Tests | Passed | Configured tests ran and did not fail |
| Coverage generation | Report found and non-empty | A coverage artifact was produced; inspect contents |
| Coverage import | Imported with mapped files | Scanner read and mapped the data |
| Quality Gate | Passed/Failed | Gate conditions evaluated on concrete data and scope |

Tests Passed does not automatically imply Coverage Generated. Coverage Generated does not automatically imply Coverage Imported.

## 5. Preparing a Safe Reproduction Environment

Perform this exercise on a sample repository, test branch, or pipeline that does not block real releases. Never intentionally drop reports on the main branch or alter production gates to simulate a failure.

Select a small module with:

- Enough source code to contain executable lines.
- Several stable unit tests.
- A coverage collector or test runner supporting reports.
- A scanner or analysis step capable of importing reports.
- A pipeline where artifacts can be observed across jobs.

Lock down before testing:

- Repository and module.
- Commit SHA.
- Branch and target branch if applicable.
- Test command and test selection.
- Runtime, build tool, test runner, and coverage tool versions.
- Expected report path.
- Report format supported by the scanner.
- Scanner version and import configuration.
- New Code Definition and Quality Gate.
- Runner image or execution environment.

Save the commit SHA so all runs remain comparable. If source, test selection, scanner, or scope changes between runs, differences cannot be attributed solely to the missing report.

### Example Experiment Data

Suppose the Order module has 100 eligible executable lines. With the full test suite, the reference report shows 82 covered lines.

| Property | Fixed Value |
|---|---|
| Project | order-service |
| Module | order-domain |
| Commit | a1b2c3d |
| Test suite | unit tests |
| Coverable lines | 100 |
| Covered lines in reference run | 82 |
| Reference coverage | 82% |
| Report format | XML, per tool configuration |
| Expected report path | build/reports/coverage/coverage.xml |

This data is illustrative. In actual practice, pull values from your repository's reports and pipelines.

## 6. Creating a Reference Run with a Valid Report

Before intentionally reproducing a fault, demonstrate that the pipeline can produce and import a report when everything works properly.

Steps:

1. Check out the fixed commit.
2. Run build and the full test suite.
3. Enable coverage instrumentation.
4. Confirm the test job finishes.
5. Confirm the report exists at the expected path.
6. Verify the file is non-empty and structurally valid.
7. Upload the report as an artifact of that exact run.
8. Download the artifact in the analysis job.
9. Confirm the downloaded file matches in size or checksum.
10. Configure the scanner to read the exact path.
11. Inspect import logs and confirm the count of mapped source files.
12. Record coverage, analysis ID, and Quality Gate.

### Evidence to Preserve

- Commit SHA and run ID.
- Test command, test count, and test result.
- Coverage tool/version.
- Report path, size, timestamp, and checksum if available.
- Artifact name and download result.
- Scanner import path and logs.
- Number of mapped files.
- Covered lines, coverable lines, and coverage percentage.
- Quality Gate result.

### Checking the Report Before Upload

Example shell commands on a Linux runner:

~~~bash
test -s build/reports/coverage/coverage.xml
wc -c build/reports/coverage/coverage.xml
sha256sum build/reports/coverage/coverage.xml
~~~

Example PowerShell on a Windows runner:

~~~powershell
$report = "build/reports/coverage/coverage.xml"

if (-not (Test-Path -LiteralPath $report)) {
    throw "Coverage report is missing: $report"
}

$item = Get-Item -LiteralPath $report

if ($item.Length -le 0) {
    throw "Coverage report is empty: $report"
}

Get-FileHash -LiteralPath $report -Algorithm SHA256
~~~

These commands only illustrate file checks. Adapt paths and commands to your project's build/coverage tools.

If the reference run cannot produce a valid report, halt the experiment and fix the setup first. An unverified baseline cannot support conclusions about subsequent runs.

## 7. Reproducing the Missing-Report Scenario

Once a successful reference run exists, trigger a new run on the same commit and test command. Change only one factor: prevent the report from reaching the analysis job.

Choose one approach in the test environment:

- Temporarily skip the coverage artifact upload step.
- Rename the artifact during upload while leaving the download name unchanged in the analysis job.
- Change the download path so the scanner fails to locate the report.
- Use a pipeline fixture where artifact transfer is bypassed.
- Add a job condition preventing coverage upload on that trial run.

Do not change source code, the test suite, thresholds, Quality Profile, or scanner version during this reproduction.

### Example Flow with Intentionally Missing Artifact

~~~text
Test job:
  - checkout same commit
  - run same test command
  - generate coverage report
  - intentionally skip artifact upload

Analysis job:
  - checkout same commit
  - attempt to download coverage artifact
  - artifact is not found
  - scanner receives no coverage report
~~~

In this scenario, the report may exist in the test job yet never reach the analysis job. This is a transfer failure, not evidence of low coverage.

You can create another variant: keep the upload step yet intentionally misconfigure the download path. That variant separates upload bugs from download/path bugs.

### Expected Results

- Tests still Pass.
- Coverage report may exist inside the test job workspace.
- Artifact is absent in the analysis job.
- Scanner logs report file not found or not imported.
- Coverage metric must be marked No Data/Incomplete or the platform's equivalent state.
- Pipeline must not report coverage passing merely because data is missing.
- Never conclude source has 0% coverage solely from a failed import.

If the platform converts a missing report into 0%, document that behavior as a risk to control and adjust policy/pipeline to separate missing data from real coverage.

## 8. Reproducing Genuinely Low Coverage with a Valid Report

Now run a control case on the same commit and source code. This time the report must be generated, uploaded, downloaded, and imported successfully, while running only a pre-selected subset of tests yielding lower coverage.

Do this only in a test branch or fixture. The goal is to generate valid data with a large denominator and fewer covered lines, not to alter real system coverage.

Example:

- Full test suite in the reference run covered 82/100 lines.
- An intentional test subset covers only 34/100 lines.
- The coverage tool generates a valid report for that subset.
- The artifact uploads/downloads accurately.
- The scanner imports cleanly and maps all source files.
- Coverage computes to 34% for that report and scope.

Verify test selection and tool report semantics: some collectors record only executed files, while others report across all instrumented modules. Do not assume a subset report shares the same denominator as a full-suite report; inspect actual counts.

### Expected Results

- Test subset Passes.
- Report exists, is non-empty, and parses cleanly.
- Artifact matches the right run ID and commit.
- Scanner imports successfully.
- Source files are mapped.
- Coverable lines > 0.
- Covered lines are lower than the reference run.
- Coverage Gate may Fail if the threshold exceeds the actual ratio.

This is genuinely low coverage within the generated report's scope. When running only a subset, explicitly label it a test subset and never present it as total coverage of the full suite unless policy defines it so.

## 9. Comparing the Three Runs

Three core runs clearly distinguish three states.

| Property | Run A: Reference | Run B: Missing Report | Run C: Low Coverage |
|---|---|---|---|
| Commit | Same SHA | Same SHA | Same SHA |
| Source code | Identical | Identical | Identical |
| Test selection | Full suite | Full suite | Intentional subset |
| Test result | Passed | Passed | Passed |
| Report generation | Succeeded | Succeeded in test job | Succeeded |
| Artifact transfer | Succeeded | Intentionally omitted | Succeeded |
| Scanner import | Succeeded | No report | Succeeded |
| Source mapping | Files mapped | No data | Files mapped |
| Coverage | 82% | No Data | 34% |
| Conclusion | Valid report | Missing report | Genuinely low coverage |

The 82% and 34% figures are illustrative only. In practice, read covered/coverable counts from the imported reports.

Key distinctions:

- Run B gives no basis to conclude 0% coverage.
- Run C has a valid report and low metric, allowing threshold evaluation.
- Run A proves the pipeline has a valid report path on the same source commit.

## 10. Layered Diagnostic Flowchart

When a dashboard reports low coverage or No Data, walk from the start of the chain to the end.

~~~mermaid
flowchart TD
    A["Low coverage or no data"] --> B{"Did tests actually run?"}
    B -->|No| C["Check job condition, test filter, and build"]
    B -->|Yes| D{"Was coverage instrumentation enabled?"}
    D -->|No| E["Fix coverage collector configuration"]
    D -->|Yes| F{"Was report generated?"}
    F -->|No| G["Check task, output path, and generation logs"]
    F -->|Yes| H{"Is report non-empty and valid?"}
    H -->|No| I["Check format, contents, and module output"]
    H -->|Yes| J{"Did artifact reach analysis job?"}
    J -->|No| K["Check upload/download, name, path, and retention"]
    J -->|Yes| L{"Did scanner import succeed?"}
    L -->|No| M["Check import path, format, and scanner logs"]
    L -->|Yes| N{"Were source files mapped?"}
    N -->|No| O["Check source roots, module paths, and mapping"]
    N -->|Yes| P{"Is covered/coverable ratio low?"}
    P -->|No| Q["Check scope, baseline, and metric display"]
    P -->|Yes| R["Genuinely low coverage in measured scope"]
~~~

This flowchart prevents jumping straight from the dashboard to writing more tests. If the report never reached the scanner, there is no coverage measurement to evaluate yet.

## 11. Diagnosing Layer by Layer

### Layer 1: Test Execution

Check:

- Did the test job actually run or was it skipped?
- Were any tests discovered and executed?
- Does the test command filter by tag, class, or module?
- Do test results belong to the right commit?
- Did test retries or sharding leave partial reports on another job?
- Did tests fail before the coverage finalization step?

If tests did not run, you cannot conclude normal low coverage. Status should reflect unexecuted tests or an unready pipeline.

### Layer 2: Coverage Instrumentation and Report Generation

Check:

- Was the coverage agent/plugin loaded?
- Did the build/test task enable instrumentation?
- Is there a finalize/merge report step?
- Where is the report written?
- Is file size > 0?
- Does the report contain records/source entries?
- Are there per-module reports?
- Was the report overwritten by another job?

File existence alone does not prove validity. A file can be empty, truncated, or contain only metadata without coverage records.

### Layer 3: Artifact Storage and Transfer

Check:

- Did the upload step run?
- Does the artifact name match what the analysis job expects?
- Does the glob/pattern include the report?
- Is the artifact tied to the exact run ID?
- Does the download step depend on the right job?
- Did artifact retention expire?
- Do multi-module or matrix jobs produce colliding artifact names?
- Was an artifact overwritten or downloaded from the wrong run?

A job can generate a report cleanly while the artifact fails to cross job boundaries. This is a common culprit in pipelines splitting test and scan into separate stages.

### Layer 4: Scanner Import

Check:

- Is the scanner configured with the right report path?
- From which working directory is the path resolved?
- Does the scanner support the current report format?
- Do logs mention file not found, parse error, or ignored report?
- Was a property/import setting renamed or dropped from the pipeline?
- Did the scanner run before the artifact finished downloading?
- Are stale reports present in the workspace causing the scanner to read an old file?

Do not inspect only the scanner's exit code. Some pipelines finish cleanly while ignoring missing reports, producing an analysis missing coverage data. Inspect import logs and mapped file counts.

### Layer 5: Source Mapping

A report may parse cleanly yet fail to map to source code.

Causes:

- Report contains absolute paths from another workspace.
- Scanner checked out source into a different directory.
- Multi-module path mismatch.
- Source root or package path changed.
- Report came from stale build output.
- Source files were renamed or moved.
- Generated code/exclusion mappings differ.
- OS case-sensitivity differences across runners.

A telltale sign is that the report is read yet mapped source files or executable lines equal 0 or look abnormally low. Check mapping logs and actual paths.

### Layer 6: Metric Scope and Quality Gate

Once imported, verify:

- Is the gate evaluating New Code or Overall?
- Is the metric line coverage, branch coverage, or another type?
- Are baseline/reference branches accurate?
- Which files enter the denominator?
- Did exclusions change?
- Is the metric calculated per project or module?
- Do thresholds and operators align with policy?
- Are reports present for every required module?

If coverage is low while the report is valid and scope is accurate, that is a genuine test quality gap within the measured scope. If the report covers only one module or a test subset, document that limitation clearly.

## 12. Distinguishing Missing, Empty, Invalid, and Stale Reports

These states require different responses.

| State | Check | Action |
|---|---|---|
| Missing | File absent at output or download path | Trace generation/upload/download/path errors |
| Empty | File exists yet 0 bytes or no records | Check finalize task, output, and test instrumentation |
| Invalid | Parser rejects format or structure | Use supported format; inspect truncation or schema version |
| Stale | SHA/run/timestamp mismatch | Exclude from current analysis and regenerate on right commit |
| Unmapped | Parses cleanly yet source fails to match | Fix source roots/module paths and mapping |
| Partial | Reports exist for only some modules/shards | Collect and merge all configured reports |
| Valid but low | Import and mapping succeed, low ratio | Investigate test gaps and uncovered branches |

### Do Not Use File Existence as the Sole Check

"File exists" is only an initial check. Verify at minimum:

- File is non-empty.
- Format parses cleanly.
- Contains coverage records.
- Matches source/modules.
- Tied to exact commit and run.
- Scanner confirms import.
- Mapped file/line counts are reasonable.

If a report has contents yet zero executable lines, the module may lack eligible code or source mapping may be wrong. Inspect logs and configuration before concluding.

## 13. Checking Artifacts in Multi-Job Pipelines

A common pipeline splits test and analysis into two jobs:

~~~yaml
jobs:
  test:
    steps:
      - checkout
      - build
      - run-tests-with-coverage
      - verify-coverage-report
      - upload-coverage-artifact

  analyze:
    needs: [test]
    steps:
      - checkout-same-commit
      - download-coverage-artifact
      - verify-artifact-metadata
      - run-scanner-with-coverage-import
      - publish-analysis-result
~~~

This is pseudoconfiguration, not runnable verbatim on every CI provider. Action names and syntax vary by platform.

Verify:

- The `analyze` job depends on the `test` job completing.
- Both jobs check out the same commit SHA.
- Artifact names include or link to the run ID.
- Upload path matches where the report is generated.
- Download path matches the scanner import path.
- Artifacts do not collide across branches or matrix shards.
- Publish runs only after analysis completes with sufficient data.
- If a required report is missing, the job never pretends the gate Passed.

### Artifact Names and Matrix Jobs

If tests run across multiple modules or shards, separate artifacts may be needed:

~~~text
coverage-order-domain-run-1842
coverage-order-api-run-1842
coverage-order-worker-run-1842
~~~

The aggregation job must download the exact artifacts for that run and commit, then merge reports per coverage tool guidance. Never reuse a generic artifact name that shards could overwrite.

## 14. Verifying Report Format and Import Configuration

Coverage tools generate various formats such as XML, LCOV, or proprietary formats. Scanners import only supported and properly configured formats.

Verify:

- Report format emitted by the tool.
- Report schema version.
- Scanner support for that format.
- Accuracy of import properties or options.
- Relative vs. absolute paths.
- Working directory when the scanner executes.
- Whether the report is generated prior to the scanner.
- Whether stale reports remain in the workspace causing false reads.

Do not change report format or scanner properties while reproducing a missing-artifact fault. Changing multiple variables at once destroys root-cause isolation.

### Independent Import Control

If possible, take the saved report from Run A and import it into a test analysis on the same source commit. If import succeeds, the scanner and report format likely work; focus on artifact transfer in Run B. If import fails, inspect compatibility and source mapping.

This control does not replace verifying the real pipeline, yet it separates data bugs from transport bugs.

## 15. Checking Coverage in Multi-Module Projects

In monorepos or multi-module builds, each module may produce its own report. One missing report can cause:

- That module's coverage becomes No Data.
- Overall coverage becomes partially incomplete.
- The scanner displays numbers from remaining modules only.
- The gate evaluates on an incomplete scope.

Maintain an expected report manifest:

| Module | Report Expected | Artifact Received | Imported | Source Files Mapped |
|---|---|---|---|---:|
| order-domain | Yes | Yes | Yes | 42 |
| order-api | Yes | Yes | Yes | 18 |
| order-worker | Yes | No | No | 0 |
| shared-model | Yes | Yes | Yes | 11 |

In this example, `order-worker` is missing its report. Never take coverage from the other three modules and call it full project coverage.

### Do Not Arbitrarily Average Percentages

Suppose:

- Module A: 90/100 coverable lines.
- Module B: 10/100 coverable lines.

Combined line coverage is:

`(90 + 10) / (100 + 100) × 100% = 50%`

A simple average of the two percentages happens to be 50% because denominators match. But if Module A has 900/1,000 and Module B has 10/100:

`(900 + 10) / (1.000 + 100) × 100% ≈ 82.7%`

A simple average of 90% and 10% is 50%, misrepresenting combined line coverage. Use tool-supported aggregation and keep numerators/denominators or raw data for verification.

## 16. Quality Gate Rules When Reports Are Missing

An explicit policy must define whether coverage reports are mandatory and which status applies when reports are absent.

Suggested behavior:

| Condition | Safe Behavior |
|---|---|
| Required report missing | Analysis Incomplete/Error; do not publish Passed |
| Report present but invalid | Analysis Error; require fixing format or generation |
| Report stale/wrong commit | Do not use for current commit; regenerate |
| Valid report, low coverage | Evaluate threshold and return Gate Failed if unmet |
| Valid report, coverage passes | Evaluate gate per policy |
| Coverage inapplicable for project type | Not Applicable per approved configuration |
| Partial reports in multi-module project | Partial/Incomplete until scope is complete |

If the platform lacks a distinct missing-report status, the pipeline needs a validation step prior to gate evaluation. Never let missing reports silently default to not applicable or Passed.

Nor should missing reports default to 0% if the purpose is measuring test quality. 0% can be a valid outcome in certain cases, but only when sufficient report data proves zero executable lines were covered.

## 17. Remediation by Root Cause

| Root Cause | Corrective Measure | Post-Fix Evidence |
|---|---|---|
| Coverage instrumentation disabled | Enable corresponding agent/plugin and task | Generation logs and new report |
| Wrong report output path | Align output path with artifact upload | File exists at expected path |
| Upload step skipped | Fix job dependencies/conditions | Artifact appears in run |
| Artifact name mismatch | Standardize artifact name and run ID | Correct artifact downloaded |
| Wrong download path | Fix destination and scanner path | Scanner locates file |
| Artifact expired | Adjust retention to match CI cycle | Artifact remains available for analysis |
| Unsupported report format | Select a scanner-supported format | Clean import log |
| Wrong source mapping | Fix source root/module mapping | Reasonable mapped file count |
| Stale report | Generate report from exact commit/run | Metadata matches SHA/run |
| One module missing report | Collect and merge reports per module | Complete manifest |
| Scanner runs before artifact download | Fix job dependency/ordering | Import runs after download |
| Genuinely low coverage | Add tests for key behaviors/branches | Valid report and improved coverage |

Never edit source code to work around an artifact transfer bug. Never tweak the pipeline to mask genuinely low coverage. Act on the verified root cause.

## 18. Practice Recovery and Post-Fix Verification

After identifying the root cause in Run B:

1. Restore upload/download steps or fix paths.
2. Keep source commit and test command unchanged.
3. Re-run the pipeline.
4. Verify the report is generated and non-empty.
5. Verify the artifact ties to the right run and commit.
6. Verify scanner import and source mapping.
7. Record covered lines, coverable lines, and coverage.
8. Inspect the Quality Gate on the exact scope.
9. Compare against Run A.
10. Verify no stale result from Run B overwrites the new status.

Expected outcomes upon proper recovery:

- Tests Passed.
- Report generated.
- Artifact transferred.
- Scanner import succeeded.
- Source files mapped.
- Coverage aligns closely with Run A if test selection and conditions match.
- Analysis result attaches to the exact commit.
- Quality Gate reflects configured thresholds.

If coverage still differs from Run A, investigate test selection, runtime data, parallel shards, source mapping, and scope. Do not assume restoring artifact flow automatically restores every metric.

## 19. Comprehensive Exercise: Three Runs on the Same Commit

### Context

You are asked to investigate why a dashboard shows no coverage data on a pull request. The test job reports Passed. The development team suspects coverage is genuinely low.

### Tasks

**Part A — Establish Baseline**

- Pick a fixed commit.
- Run all unit tests with coverage.
- Preserve reports and artifacts.
- Verify scanner import succeeds.
- Record coverage and Quality Gate.

**Part B — Reproduce Missing Report**

- Keep commit and test command unchanged.
- In a test pipeline, omit the artifact upload step.
- Run the analysis job.
- Collect logs and import status.
- Document why 0% coverage cannot be concluded.

**Part C — Reproduce Low Coverage**

- Keep commit unchanged.
- Run an intentional test subset in a fixture.
- Generate and transfer a valid report.
- Verify scanner import and source mapping.
- Record low coverage along with covered/coverable counts.

**Part D — Recover**

- Restore artifact transfer.
- Re-run with the full test suite.
- Compare results with the baseline.
- Verify commit, report, and policy metadata.
- Write an evidence-backed conclusion and next steps.

### Results Recording Table

| Field | Run A | Run B | Run C | Run D |
|---|---|---|---|---|
| Purpose | Baseline | Missing report | Low coverage | Recovery |
| Commit SHA | | | | |
| Test command | | | | |
| Test status | | | | |
| Report generated | | | | |
| Report size | | | | |
| Artifact uploaded | | | | |
| Artifact downloaded | | | | |
| Scanner import | | | | |
| Source files mapped | | | | |
| Covered/coverable | | | | |
| Coverage | | | | |
| Gate status | | | | |
| Conclusion | | | | |

Do not enter fabricated numbers into an actual report. Every figure must come from the exact run's logs, reports, or artifacts.

## 20. Review Questions to Validate Conclusions

Upon finishing the exercise, reviewers should ask:

1. Did the missing-report run use the exact same commit and test command as the baseline?
2. Did tests actually execute, or was the job merely marked Passed?
3. Where was the report generated, and did it exist in the test workspace?
4. Did artifact upload/download succeed?
5. Did the scanner read the right report path and format?
6. Did the report belong to the exact commit/run?
7. Were any source files mapped?
8. If the report is valid, what are the covered and coverable counts?
9. Is the metric New Code or Overall coverage?
10. Did the gate fail due to low coverage or incomplete analysis?
11. Did remediation target the right root-cause layer?
12. Are post-fix results reproducible and traceable?

A strong conclusion states: data status, verified root cause, affected scope, evidence, remediation action, and re-run outcomes.

## 21. Common Diagnostic Mistakes

| Premature Conclusion | Why It Is Wrong | How to Verify |
|---|---|---|
| Tests Passed so the report surely exists | Test execution and coverage generation are separate steps | Inspect file after tests |
| Seeing no coverage means 0% | No data does not prove zero lines were covered | Check report/import status |
| Report file exists so it is valid | File can be empty, malformed, or stale | Parse, inspect records and metadata |
| Scanner exited cleanly so coverage imported | Scanners may skip unfound reports | Inspect import logs and mapped files |
| Coverage dropped so more tests are needed | Could be scope, report, or source mapping | Compare commit, denominator, and report |
| Coverage rose so quality improved | Could be exclusions or missing modules in denominator | Check scope and file counts |
| One module having a report represents the project | Other modules may lack data | Use a per-module report manifest |
| Retrying the pipeline will fix itself | Path/config or artifact conditions will recur | Reproduce and fix root cause |
| Gate Passed means data is complete | Missing reports may be ignored depending on config | Check completeness and required-report policy |
| Edit source code to fix a missing report | Targets the wrong root-cause layer | Fix the artifact/report pipeline |

## 22. Exercise Completion Checklist

- [ ] Selected a test environment without impacting real release branches.
- [ ] Locked down repository, module, commit, and test selection.
- [ ] Recorded scanner, coverage tool, runtime, and build versions.
- [ ] Created Run A with a valid report and successful import.
- [ ] Verified report path, size, format, and metadata.
- [ ] Reproduced Run B missing artifact without changing source/tests.
- [ ] Demonstrated Tests Passed does not equate to Coverage Report Imported.
- [ ] Reproduced Run C with a valid report showing low coverage.
- [ ] Distinguished Missing, Empty, Invalid, Stale, Unmapped, and Valid but Low.
- [ ] Checked upload/download, artifact names, retention, and job dependencies.
- [ ] Checked scanner import path, format, and source mapping.
- [ ] Verified New Code/Overall scope and covered/coverable counts.
- [ ] Restored artifact flow and executed Run D.
- [ ] New results attached to the exact commit without stale-run overwrites.
- [ ] Gate never reports Passed when required reports are missing.
- [ ] Preserved traceable results table, logs, reports, and conclusions.

## Conclusion

Distinguishing a missing coverage report from genuinely low coverage requires checking the data chain from test execution through scanner import and source mapping. Tests Passed does not prove a report exists; report existence does not prove valid contents; a completed scanner run does not prove coverage was imported. Only when a report matches the commit, parses cleanly, maps to source, and contains covered/coverable counts can coverage ratios be concluded within that scope.

This exercise uses the same commit to create three states: a valid report as baseline, an intentionally dropped artifact to reproduce No Data, and a valid report from a test subset to reproduce low coverage—followed by restoring artifact flow and verifying outcomes. This discipline helps teams fix the exact root-cause layer, avoid unnecessary code edits, and ensure Quality Gates reflect trustworthy testing data.
