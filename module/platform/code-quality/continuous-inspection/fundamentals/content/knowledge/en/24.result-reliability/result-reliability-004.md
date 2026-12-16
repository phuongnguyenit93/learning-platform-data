# Detecting Empty Analysis or Unexecuted Test Suites

A continuous inspection pipeline can finish green without actually inspecting source code. The scanner might analyze zero files, the build might skip tests, the test runner might discover zero tests, or the coverage report might be empty. If the pipeline only checks exit codes and treats zero findings as success, a run lacking evidence can be mistaken for code meeting quality standards.

Result reliability depends on verifying the entire chain of evidence: the right revision is checked out, the right source scope is analyzed, the build produces fresh artifacts, test suites are discovered and executed, coverage reports are generated from that run, the scanner processes the exact project/branch, and the quality gate evaluates the final outcome. Each step needs clear confirmation criteria.

A key principle is distinguishing **no issues detected** from **no data available to detect issues**. A valid analysis can legitimately have zero findings; an empty analysis or unexecuted tests represent missing evidence and must be reported separately.

## 1. Distinguishing Easily Confused States

The states below are not equivalent:

| State | Meaning | Can quality be concluded as passing? |
| --- | --- | --- |
| Analysis completed, source analyzed, zero findings | Scanner processed a valid scope and detected no findings under enabled rules. | Can evaluate against the gate and remaining evidence. |
| Analysis completed, source present, findings equal zero | Analysis data exists and the outcome has no findings. | Yes, if scope, rules, and revision are correct. |
| Analysis completed with zero source files | Scanner ran, but no source files entered analysis. | No; must verify scope or project eligibility. |
| No analysis task created | Scanner did not submit or initialize analysis. | No; results are missing. |
| Analysis pending or timed out | Server has not returned final results or pipeline stopped waiting. | No; status is incomplete. |
| Analysis failed | Scanner or server reported an error. | No; resolve error before gate evaluation. |
| Test task skipped | Pipeline did not run the test task due to conditions or configuration. | Cannot be treated as tests passing. |
| Test task ran, zero tests discovered | Runner executed, but found no tests. | No; must verify discovery/filters. |
| Test task ran, all tests skipped/aborted | Tests were discovered, but assertions did not execute as expected. | No; inspect skip reasons. |
| Tests ran, zero failures | Tests executed with no failures. | Can be treated as tests passing if counts and scope are right. |
| Coverage report missing or empty | No coverage data to import or insufficient data. | No; must not be interpreted as 100% coverage or passing gate. |

A zero is only meaningful when you know which quantity is zero. Zero findings after analyzing thousands of files is completely different from zero findings because the scanner received no sources.

## 2. The Chain of Evidence to Verify

For trustworthy results, verify step-by-step from revision to quality gate:

~~~text
Check out exact commit
        |
        v
Verify source scope and modules
        |
        v
Build production + test sources
        |
        v
Discover exact test suites
        |
        v
Execute tests and save test reports
        |
        v
Generate coverage execution data + XML report
        |
        v
Scanner analyzes source + bytecode
        |
        v
Server completes analysis
        |
        v
Verify reports, revision, and file counts
        |
        v
Evaluate quality gate
~~~

Every arrow is a dependency. If the test task is skipped, coverage reports may not be generated. If the build does not compile generated sources, the scanner may miss part of the code. If the scanner analyzes the wrong branch or source scope, results do not represent the commit under inspection.

Do not check only whether the final job exited with code zero. Confirm that each mandatory piece of evidence was produced and belongs to the exact revision.

## 3. Detecting Empty Scanner Analysis

An empty analysis can occur even when the scanner command returns success. Causes usually lie in source scope, project metadata, checkout, filters, or how the scanner is invoked.

### 3.1. Warning Signs

- Source files analyzed equals zero or is abnormally low.
- Lines of code equals zero or drops suddenly.
- Scanner logs report no matching source files found.
- Project key or branch differs from expectations.
- Source/test directories do not exist in the workspace.
- All files were excluded by exclusions or ignore patterns.
- Scanner received the wrong working directory or base directory.
- Build tool did not supply the project model or required compile metadata.
- Analysis task was created, but no files/components were indexed.
- Dashboard displays old results even though the pipeline just ran.

Not every tool has a single metric named analyzed files. Use logs, scanner context, component counts, source counts, and project metadata provided by the tool. Document how counts are tracked per tool/version.

### 3.2. Checking Source Directory and Working Directory

Before scanning, the pipeline should check:

1. Workspace is at the exact repository root.
2. Commit SHA checked out matches the triggering event.
3. Source directories exist.
4. Source files reside within the declared scope.
5. Build tool recognizes the right modules and source sets.
6. Scanner runs from the appropriate directory or project context.

A scanner configuration using relative paths might work on a developer's machine but fail in CI if the working directory differs. Print absolute paths and the list of source roots into logs for diagnostics.

### 3.3. Checking Exclusions and Inclusions

An overly broad exclusion pattern can cause all sources to be skipped. For example, an exclusion accidentally matches the root package, a glob behaves unexpectedly, or source/test scopes are swapped.

Check:

- Which patterns are excluding files?
- Are patterns applied to source, test, coverage, or duplication?
- Are configurations combined from project, server, and command line simultaneously?
- Are there branch-level or module-level overrides?
- How many files exist before and after applying filters?

Do not fix this by immediately deleting all exclusions. Identify the pattern causing zero sources and narrow it to the exact intended scope.

### 3.4. Checking Project and Branch Identity

The scanner may send results to the wrong project key, branch, or pull request. The pipeline may report analysis success while the dashboard under review still shows old results.

Each analysis should store:

- Repository URL or repository identity.
- Project key.
- Branch or pull request ID.
- Commit SHA.
- Scanner task/analysis ID.
- Start and completion timestamps.

After server processing completes, query the exact task ID and verify the returned metadata. Do not simply look up the dashboard by general project name and assume it reflects the current run.

## 4. Distinguishing Valid Zero Findings from Empty Analysis

This is the core reliability check.

| Evidence | Valid zero findings | Empty/unreliable analysis |
| --- | --- | --- |
| Analysis task | Has task ID and completed status. | No task, pending, failed, or task does not belong to current revision. |
| Source files | File count matches project scope and baseline. | Zero files or abnormally low count. |
| Components/modules | Expected modules are all indexed. | Critical modules missing or entire project has no components. |
| Rule/profile | Mandatory rules enabled and right profile applied. | Empty profile, wrong language, or rules disabled. |
| Revision | Exact commit SHA under check. | Old SHA, different branch, or unknown metadata. |
| Logs | Contains scan info and file/component stats. | Logs report skip, no files, invalid path, or missing info. |
| Gate | Gate computed on current analysis. | Stale gate, missing result, or defaults to pass on missing data. |

A small project or a new module can legitimately have zero findings. Low file counts alone do not prove an error. Compare against expected scope, history, and module manifests.

### 4.1. Using Baseline-Driven Alert Thresholds

Alert thresholds can be set for analyzed file counts, but a fixed number should not be applied across all repositories. For instance, a module with 20 Java files and a module with 20,000 Java files have different expected counts.

Define:

- Expected source roots per module.
- Typical number of analyzed files or components.
- Maximum acceptable drop between runs.
- Legitimate changes such as deleting modules, switching languages, or changing source scope.
- Owner approval when expected scope changes.

If file counts drop sharply, require review rather than automatically assuming the scanner is broken. When scope changes intentionally, update the baseline/manifest with rationale and timestamp.

### 4.2. Do Not Use Finding Count as the Sole Indicator

Finding counts can drop because:

- Code was fixed.
- Rules were disabled or the profile changed.
- Source scope narrowed.
- The scanner failed to recognize the language.
- Analysis ran on only a subset of modules.
- Finding lifecycles were updated or deduplicated.

Therefore, track source files, lines/components, rule coverage, tool versions, revision, and analysis status together.

## 5. Detecting Unexecuted Test Suites

A pipeline can build successfully without running tests. This occurs when test tasks are not invoked, test discovery finds no tests, filters exclude all tests, build profiles skip tests, or CI runs only a compile task.

### 5.1. Common Signs

- Test job is skipped or absent from the workflow.
- Build runs only compile/package without running the test lifecycle.
- Test runner reports zero tests found/discovered.
- Test report is not generated.
- Test report exists but contains no test cases.
- Total test count drops abruptly compared to baseline.
- All tests are skipped, aborted, or disabled.
- Unit tests run, but integration tests do not.
- Test sources are not compiled or lie outside the test source set.
- Test filters, tags, or naming conventions do not match.
- CI conditions run tests only on certain branches or events.

### 5.2. Distinguishing Test Stages

| Stage | What to verify |
| --- | --- |
| Test source discovery | Does the build tool recognize the right test directories? |
| Test compilation | Were test classes compiled from the current revision? |
| Test discovery | Did the runner find expected test methods/classes? |
| Test execution | Were tests actually invoked and run, or only discovered? |
| Test result | How many passed, failed, skipped, aborted, and total? |
| Report publication | Were XML/HTML reports generated and uploaded? |
| Coverage collection | Was the agent attached to the right JVM/test task and did it write execution data? |

One step can succeed while the next fails. For example, test compilation passes while test discovery returns zero; test discovery finds tests, yet all tests are skipped due to runtime conditions.

### 5.3. Zero Test Count Is Not a Pass

Some build tools or runners can return exit code zero when no tests are discovered, depending on configuration. If the pipeline relies solely on exit codes, renaming tests or changing include patterns can make all tests vanish while the job stays green.

Set explicit conditions:

- Mandatory test suites must be invoked.
- A minimum number of discovered tests must meet expected inventory or baseline.
- At least one test must execute when the suite is expected to be non-empty.
- Skipped/aborted ratios exceeding thresholds must warn or block.
- Test reports must contain valid metadata and test case records.

Do not require every project to always have at least one test if there are resource-only modules or modules without tests by design. In that case, the module needs a declared exception specifying owner, rationale, scope, and review deadline.

## 6. Checking Maven Surefire and Failsafe

In Maven projects, distinguish lifecycle phases and test execution plugins.

- Maven Surefire typically runs unit tests in the test phase.
- Maven Failsafe typically runs integration tests via integration-test and verify.
- Maven Compiler Plugin compiles production/test sources according to source roots.
- A command running only compile or package with custom lifecycle configuration might not execute tests as expected by the team.

### 6.1. Confirming Surefire Actually Runs

Check:

- Does the Maven command reach the test phase or an appropriate higher phase?
- Is the Surefire plugin skipped via properties or profiles?
- Do include/exclude patterns locate the right test classes?
- Is the test framework provider compatible with the JUnit/TestNG version?
- Are test reports generated in Surefire's reports directory?
- Do reports have executed test cases and pass/fail/skip statuses?

Skip properties can be configured in the POM, profiles, command line, or CI environment variables. Do not check only one place in the POM; inspect the actual command and effective configuration.

### 6.2. Confirming Failsafe Actually Runs

Integration tests often have a separate lifecycle. Check:

- Is the Failsafe plugin declared and bound to the proper phases?
- Does the pipeline invoke `verify` after `integration-test`?
- Do naming conventions or include patterns match test classes?
- Are environment/service dependencies available for tests to run?
- Are integration test reports generated with test cases?
- Do cleanup or failure-handling steps prevent reports from being published?

If unit tests run while integration tests are skipped, do not label the entire test suite as passing. Reports must separate which test suites ran and which lack evidence.

### 6.3. Inspecting Surefire/Failsafe Reports

XML reports typically contain suite name, test counts, failures, errors, and skipped counts. Summary checks can verify:

~~~text
Surefire:
  suites discovered: 12
  tests: 146
  failures: 0
  errors: 0
  skipped: 2

Failsafe:
  suites discovered: 4
  tests: 28
  failures: 0
  errors: 0
  skipped: 0
~~~

These numbers are illustrative. What matters is that the pipeline reads reports from the exact run and compares against expected suites. Do not check only for file existence because stale files can linger from a prior build.

## 7. Checking Gradle Test Tasks

With Gradle, the task graph indicates whether test tasks are scheduled and executed. The Java plugin typically provides a `test` task for the `test` source set; integration tests or additional test suites may use separate tasks.

Check:

- Is the test task in the task graph?
- Is the task status skipped, up-to-date, or executed?
- Did `--tests` filters or tag filters result in zero tests?
- Is the test framework configured properly?
- Is the test source set compiled and wired to the test task?
- Are `integrationTest`/custom suite tasks invoked separately?
- Are test reports and binary results generated from the current run?

An UP-TO-DATE status can be valid if Gradle determines outputs remain accurate for the inputs and cache. However, if fresh evidence is required for every commit or external environments affect tests, understand input/output tracking and cache behavior. Do not assume every UP-TO-DATE task re-executed tests.

### 7.1. Checking Skipped Test Tasks

A task can be skipped due to:

- Unsatisfied `onlyIf` conditions.
- Excluded tasks or commands invoking only compile tasks.
- CI workflow conditions skipping the job.
- Test suite having no sources or zero discovered tests.
- Branch/profile-specific build configuration.
- Misconfigured task dependencies.

Logs must distinguish between tasks not scheduled, scheduled but skipped, up-to-date, and actually executed. These states carry different meanings when proving test evidence.

## 8. Detecting Empty or Invalid Coverage Reports

An empty coverage report can stem from unexecuted tests, unattached agents, unwritten execution data, unexecuted report tasks, or class files mismatching the report.

### 8.1. Coverage States

| State | Interpretation |
| --- | --- |
| Valid report, with classes/sources and counters | Data exists to evaluate coverage. |
| Report exists but lacks classes/counters | Possibly no data or misconfigured report generation. |
| Report does not exist | Test/report task did not run, errored, or output path is wrong. |
| Execution data does not exist | Coverage agent may not be attached or failed to write data. |
| Execution data exists but report is empty | Mismatched class files, incompatible data, or misconfigured report task. |
| Report has old timestamp | Risk of using a report from a prior build. |
| Report mismatches revision | Cannot serve as coverage evidence for the current commit. |

Do not interpret missing reports as 0% or 100% coverage. The proper state is unknown/unavailable until a valid report is produced.

### 8.2. JaCoCo Verification Sequence

In Java projects using JaCoCo, check sequentially:

1. Agent is attached to the right test JVM or task.
2. Test task executes and completes.
3. Execution data file is created or updated in the current workspace.
4. Report task runs after the test task.
5. XML report contains packages/classes/sources/counters within the expected scope.
6. Report uses the exact production class files.
7. Scanner imports the exact report path and logs successful import.

With multiple test tasks, verify execution data merges properly. Integration tests running in separate JVMs may need dedicated agents. Do not assume JaCoCo automatically collects coverage from every external process or service.

### 8.3. Checking Freshness and Revision

To avoid using stale reports:

- Use a clean workspace or clear report outputs before generating new reports via safe build mechanisms.
- Tag reports with commit SHA, build ID, and test task.
- Record report generation timestamps.
- Verify files were updated in the current run.
- Compare class files and report metadata if supported by the workflow.
- Do not upload reports from cache unless proven to belong to the exact inputs/revision.

Checking timestamps alone can be insufficient on low-resolution filesystems or copied artifacts. Writing a manifest containing revision, build ID, tool version, and report lists is better.

## 9. Checking Test Inventory and Expected Scope

To detect missing test suites, the pipeline must know which suites are expected to run.

A test inventory can describe:

| Field | Example |
| --- | --- |
| Module | billing-service |
| Suite | unit |
| Build task | test |
| Framework | JUnit Platform |
| Expected source root | src/test/java |
| Expected report | Surefire XML report |
| Minimum discovered tests | Per baseline or module rules |
| Required in PR | yes |
| Required on main | yes |
| Owner | team-billing |

For integration tests:

| Field | Example |
| --- | --- |
| Module | billing-service |
| Suite | integration |
| Build task | verify / integrationTest |
| Environment | Test database and service dependencies |
| Expected report | Failsafe or Gradle test report |
| Required in PR | Based on risk/change scope |
| Required on main | yes |

The inventory should be managed alongside build configuration. When a module intentionally has no tests or changes testing strategy, inventory updates must be reviewed rather than silently lowering expected counts.

### 9.1. Using Controlled Baselines

Test counts can legitimately rise or fall when suites are split, merged, or obsolete tests are removed. Thus, avoid setting rigid thresholds on historical test counts without an update mechanism.

Checks can monitor:

- Number of discovered suites.
- Number of discovered tests.
- Number of executed tests.
- Skipped/aborted ratio.
- Test counts per module and suite type.
- Delta against the latest baseline.

When drops exceed thresholds, require the owner to confirm the reason and update the inventory/baseline via a reviewed change.

### 9.2. Distinguishing Non-Existent Tests from Unexecuted Tests

A module may not yet have tests by design or may be in a bootstrap phase. That is a coverage/testing maturity status that should be documented. It differs from a module that has tests which CI accidentally skips.

An exception for a module without tests should state:

- Module scope and rationale.
- Responsible owner.
- Alternative verification measures if any.
- Expiration or review date.
- Trigger condition to begin requiring tests.

Never use permanent exceptions to mask a misconfigured test task.

## 10. Designing a Fail-Closed Quality Gate on Missing Evidence

Quality gates must distinguish policy violations from evidence failures. If a mandatory condition lacks data, the outcome must not automatically pass.

### 10.1. Evidence Gate Conditions

A gate can require:

- Analysis task completed.
- Project/branch/commit metadata matches the event.
- Source files analyzed greater than zero or within expected range.
- Mandatory modules all have analysis evidence.
- Required test suites ran.
- Test reports are valid and contain executed test cases per inventory.
- No test failures/errors exceeding policy.
- Coverage report is valid when coverage is a mandatory condition.
- Scanner imported reports and returned final results.

Specific thresholds must be project-based. Do not apply a uniform source file or test count across every module.

### 10.2. Gate States Should Be Explicit

| Gate state | Condition | Action |
| --- | --- | --- |
| PASS | Sufficient evidence and all conditions met. | Proceed to next step per policy. |
| FAIL | Valid evidence shows a condition not met. | Fix findings, tests, or metrics. |
| INCOMPLETE | Missing mandatory analysis, tests, or reports. | Re-run or investigate pipeline; do not treat as pass. |
| ERROR | Tool or integration errored, preventing evaluation. | Fix infra/config and re-run safely. |
| STALE | Results belong to an old revision or were superseded. | Produce analysis for current revision. |
| NOT_APPLICABLE | Control does not apply per approved policy. | Record rationale and scope applicability evidence. |

Some CI providers only represent success/failure/cancelled. Map INCOMPLETE, ERROR, and STALE to failing checks or bounded pending states; logs must state the specific cause.

### 10.3. Do Not Let Infrastructure Errors Be Misread as Code Defects

If the scanner server times out, the test runner fails to start, or the artifact store is unreachable, that is an evidence/infrastructure failure. It neither proves the code has findings nor proves the code passes.

Pipelines may permit bounded retries for transient failures. After maximum attempts, the status must remain ERROR/INCOMPLETE and be addressed; never switch it to PASS to avoid blocking releases.

## 11. Example of Automated Pre-Gate Verification

An independent validation step can verify manifests generated by prior jobs.

~~~yaml
inspection_evidence:
  revision: COMMIT_SHA
  build:
    status: completed
    production_classes: present
    test_classes: present
  analysis:
    status: completed
    project: billing-service
    branch: pull-request
    source_files_analyzed: 428
    analysis_id: ANALYSIS_ID
  tests:
    unit:
      status: executed
      discovered: 146
      executed: 144
      skipped: 2
      failures: 0
      report: reports/unit-tests.xml
    integration:
      status: executed
      discovered: 28
      executed: 28
      skipped: 0
      failures: 0
      report: reports/integration-tests.xml
  coverage:
    status: imported
    report: reports/jacoco.xml
    executable_lines: 1200
    covered_lines: 1014
~~~

These values are illustrative dummy data. Manifests should be generated from actual outputs of build tools, test runners, and scanners; never enter numbers manually in mandatory pipelines.

Conceptual validation logic:

~~~text
if revision != expected_revision:
    return STALE

if analysis.status != completed:
    return INCOMPLETE

if analysis.source_files_analyzed < expected_minimum:
    return INCOMPLETE

for suite in required_test_suites:
    if suite.status != executed:
        return INCOMPLETE
    if suite.discovered < suite.minimum_expected:
        return INCOMPLETE
    if suite.report is missing_or_invalid:
        return INCOMPLETE

if coverage_is_required:
    if coverage.report is missing_or_empty:
        return INCOMPLETE
    if coverage.revision != expected_revision:
        return STALE

evaluate_policy_findings_and_metrics()
~~~

This is conceptual logic. Validating XML reports must parse structure and counters, not merely check file existence. Expected minimums should come from a managed test inventory or baseline.

## 12. Diagnosing in Order to Find Root Causes

When an empty analysis or unexecuted tests are detected, trace from the start of the pipeline to the end.

### Step 1: Verify Event and Revision

Check whether the workflow was triggered by push, pull request, schedule, or manual run. Confirm branch, PR ID, and commit SHA. A bad filter can cause the workflow to run on an unintended branch.

### Step 2: Verify Checkout and Workspace

Check repository root, source files, submodules, sparse checkout, and working directory. Ensure the workspace does not hold stale outputs from another run.

### Step 3: Verify Build Graph

Check build commands, active profiles, task graph, and source sets. Confirm production/test sources were compiled.

### Step 4: Verify Test Discovery and Execution

Read runner logs, suite/test counts, passed/failed/skipped/aborted, and reports. Cross-check the test inventory to spot missing suites.

### Step 5: Verify Coverage

Check agent, execution data, report task, XML counters, class files, and source mapping. Cross-check revision/build ID.

### Step 6: Verify Scanner

Check source scope, exclusions, project key, branch, task ID, file/component counts, and analysis status.

### Step 7: Verify Gate

Read condition-level results and evidence references. Confirm the gate belongs to the current analysis and missing data was not treated as pass.

### Step 8: Fix Root Cause and Re-Run

Retry only after confirming a recoverable error or fixing configuration. After re-running, verify fresh reports and fresh revision before concluding.

## 13. Common Causes and Fixes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Scanner reports zero source files | Wrong source path, working directory, or exclusions. | Check source roots, file count logs, and patterns. |
| Scanner analyzes very few files | Only one module built/indexed or overly narrow project filter. | Check module list and project model. |
| Analysis task does not appear | Upload did not run, credentials, or network error. | Check command, auth, endpoint, and upload logs. |
| Dashboard still shows old results | Wrong branch/project queried or new task incomplete. | Cross-check task ID, commit SHA, and server status. |
| Test job green with zero tests | Runner allows no-tests success or wrong discovery pattern. | Enforce minimum tests and inspect reports. |
| Unit tests run but integration tests missing | Failsafe/custom task not invoked or environment unready. | Check lifecycle/task graph and suite inventory. |
| All tests skipped | Filter, tag, assumption, or runtime condition. | Inspect skip reasons and skip policy. |
| Test report has old timestamp | Outputs not cleaned or stale artifact reused. | Generate fresh reports in clean workspace with build ID. |
| Empty coverage XML | No execution data or wrong report task. | Check agent, test task, class directories, and XML counters. |
| Coverage drops to zero | Missing report, wrong mapping, or class files from different revision. | Verify import status, revision, and class/source mapping. |
| Gate passes despite missing report | Gate lacks evidence conditions or wrapper defaults to pass. | Add evidence validation and fail-closed behavior. |
| Test count drops after changing build plugin | Discovery conventions or providers changed. | Compare test inventory, include patterns, and runner version. |

## 14. Tracking Reliability Over Time

A one-off manual check catches current issues, but organizations need metrics to see whether pipelines routinely omit evidence.

Track:

- Rate of analyses completing successfully.
- Rate of analyses with zero source files.
- Rate of modules lacking analysis evidence.
- Rate of skipped test jobs.
- Rate of test runs with zero tests discovered.
- Count of missing mandatory test suites.
- Rate of invalid or ungenerated XML reports.
- Rate of successful coverage imports.
- Count of gates ending in INCOMPLETE/ERROR/STALE.
- Time from pipeline start to evidence completion.
- Retry rate and post-retry success rate.

Group by repository, module, branch, runner image, and tool version to identify systemic issues. For instance, if all Java modules on a given runner image lose coverage reports after a JDK upgrade, the issue likely lies in the image or plugin integration.

### 14.1. Alerting on Anomalous Changes

Beyond absolute zero thresholds, alert when:

- Source file count drops past a set percentage.
- Test discovery drops sharply relative to baseline.
- Skipped ratio spikes suddenly.
- Coverage report size or counters drop to zero.
- A module disappears from analysis.
- Analysis duration drops abnormally low, indicating insufficient processing time.

Anomaly signals should trigger investigation, since valid changes like deleting a module or splitting a test suite can reduce counts. Combine with change metadata and owner review.

## 15. Managing Exceptions for Modules Without Tests or Source

Not every module has production code or tests. A module might contain only schemas, resources, documentation, or build conventions. The system must permit declaring non-applicability without turning accidental missing data into a pass.

A valid exception should include:

- Module ID and source/test scope.
- Rationale for lacking source or tests.
- Responsible owner.
- Evidence confirming the module genuinely needs no such suite.
- Alternative verification measures if applicable.
- Approval date and review date.
- Conditions invalidating the exception, e.g., when the module begins containing runtime code.

When a module expands or changes role, review the exception. Never use a repository-wide exclusion for one special module.

## 16. Design Mistakes to Avoid

**Checking only exit codes:** some configurations exit successfully even with no tests or sources. Verify counts and reports.

**Treating zero findings as perfect quality:** the scanner might have received no sources. Verify file/component counts and profiles.

**Treating zero tests as tests passing:** the test runner might have found no tests. Cross-check inventory and minimum expectations.

**Checking only file existence for reports:** stale reports may linger in the workspace. Check timestamps, build ID, revision, and contents.

**Lumping skipped with passed:** skipped tests do not provide the same evidence as executed tests. Report states separately.

**Running only unit tests while reporting all tests pass:** integration or contract suites might not have run. Separate suites and required statuses.

**Using stale coverage reports:** reports mismatch current class files. Generate fresh reports and verify revision.

**Allowing the gate to pass on scanner timeout:** no final result is not passing evidence. Use INCOMPLETE or ERROR.

**Using identical file/test count thresholds for all modules:** module sizes and roles vary. Use per-module inventories.

**Not managing baseline changes:** legitimate drops in file/test counts can cause false alarms or mask lost suites. Review inventory updates.

**Blindly retrying on empty reports:** configuration errors will repeat and waste runner capacity. Diagnose root cause before retrying.

## 17. Analysis and Test Evidence Verification Checklist

- [ ] Workflow runs for the exact event, repository, branch/PR, and commit SHA.
- [ ] Checkout and working directory match the repository root.
- [ ] Expected source roots and module list exist in the workspace.
- [ ] Scanner scope, inclusions, and exclusions have been checked.
- [ ] Analysis task ID is recorded and server status is completed.
- [ ] Source file/component counts match expected scope or have reviewed changes.
- [ ] Project key, branch, and revision in analysis match the pipeline event.
- [ ] Quality profile and mandatory rules are enabled.
- [ ] Production and test sources are classified properly.
- [ ] Mandatory test tasks appear in the task graph/workflow.
- [ ] Test sources compile and test runner discovery finds expected suites.
- [ ] Discovered/executed/skipped/failed test counts are recorded.
- [ ] No mandatory test suites are skipped or missing reports.
- [ ] Unit, integration, and additional suites are reported separately.
- [ ] Test reports are valid, belong to the current build, and have test case records.
- [ ] Coverage agent is attached to the right test process.
- [ ] Execution data and XML reports are generated from the current revision.
- [ ] Coverage reports have valid classes/counters and were imported by the scanner.
- [ ] Gate distinguishes PASS, FAIL, INCOMPLETE, ERROR, STALE, and NOT_APPLICABLE.
- [ ] Missing mandatory sources/tests/reports cannot automatically become PASS.
- [ ] Exceptions for modules without tests/source have owner, rationale, and review date.
- [ ] Logs capture revision, task ID, tool versions, counts, and report paths for traceability.

A continuous inspection result is only trustworthy when the pipeline proves it analyzed the right code and executed the right test suites. Detecting zero source files, zero tests, empty reports, or stale results prevents runs lacking evidence from being mistaken for passing quality. When evidence validation precedes the quality gate and missing data states are shown clearly, teams can trust analysis results and fix root causes effectively when pipelines encounter issues.
