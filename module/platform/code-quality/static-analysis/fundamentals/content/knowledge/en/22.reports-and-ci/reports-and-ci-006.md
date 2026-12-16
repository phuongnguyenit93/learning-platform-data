# Preserving Reports When Verification Tasks Fail

A failed Java check run is often when the team needs **reports the most**. Unit tests just caught a regression, an analyzer just uncovered a dangerous data flow, or the build just stopped on a compilation error. If a pipeline saves reports only when every step succeeds, the team loses the very evidence needed to diagnose the root cause. Conversely, if a pipeline turns the job green by ignoring exit codes, the outcome misleads people into thinking the code met quality criteria.

The lesson **“Preserving Reports When Verification Tasks Fail”** belongs to the **Reports and CI** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The module focuses on static analysis principles for Java source and bytecode, control flow, data flow, abstract interpretation, bug/security rules, warning interpretation, and integrating tools into IDEs, builds, and CI.

The goal of this lesson is designing a workflow where **check results, task status, and evidence persistence are three separate concerns**. When a task fails, the pipeline still attempts to collect generated logs and reports; the failure status is preserved; missing reports or unfinished analyses are explicitly recorded as **partial/incomplete**, never interpreted as “no findings”.

After this lesson, you can:

- Distinguish source errors, policy check failures, analyzer config errors, infra failures, timeouts, and report-storage errors.
- Identify which reports are produced before/after each build step and which may not exist if upstream steps never ran.
- Configure Gradle/Maven to continue independent tasks where appropriate while preserving true exit codes.
- Design artifact collection steps that run even when verification steps fail.
- Use GitHub Actions or GitLab CI to store test results, static-analysis reports, logs, and metadata after failures.
- Distinguish **job failed**, **analysis failed**, **report missing**, **scan incomplete**, and **policy gate failed**.
- Protect reports against overwriting, missing modules, wrong-commit uploads, or sensitive data exposure.
- Validate the pipeline using test cases designed to fail tests or analyzers intentionally.

## 1. Principle: Failure Is No Reason to Discard Evidence

A static analysis task can write a report and then exit non-zero because it detected policy violations. Another task can stop before writing any report because it failed to initialize its engine. Both turn the build red, yet **the remaining evidence differs**.

Example:

```text
Run A:
  Checkstyle parsed the source
  Findings were written to checkstyle-report.xml
  The configured violation threshold was exceeded
  Task outcome: FAILED_BY_POLICY

Run B:
  Checkstyle could not load its configuration
  No source analysis was completed
  Task outcome: FAILED_TO_EXECUTE
  Report: NOT_PRODUCED
```

Saving only the line “Checkstyle failed” leaves reviewers unsure whether to fix code or fix config. Seeing no XML file leaves them unsure whether zero issues existed or the task never ran.

**Operational principle:** collect all available evidence, preserve the original failure status, and explicitly document what went unchecked.

A reliable pipeline does all three:

1. **Keep results:** save generated reports, logs, test results, and metadata.
2. **Keep the truth:** builds/analyzers still return failure per policy; upload steps never turn failures into successes.
3. **Keep boundaries:** record unrun modules/tasks, timeouts, missing reports, or incomplete scans.

## 2. Four Statuses to Keep Separate

Do not use a single `status` field to describe the entire run. Separate at least four dimensions:

| Dimension | Question | Example statuses |
| --- | --- | --- |
| **Build/test execution** | How far did build and tests get? | `PASSED`, `FAILED`, `PARTIAL`, `CANCELLED`, `SKIPPED` |
| **Analysis execution** | Did the analyzer finish across required scope? | `COMPLETED`, `COMPLETED_WITH_FINDINGS`, `FAILED_TO_EXECUTE`, `PARTIAL`, `NOT_RUN` |
| **Report persistence** | Was evidence written and archived? | `STORED`, `PARTIAL`, `MISSING`, `UPLOAD_FAILED` |
| **Policy gate** | Does the commit meet merge/release rules? | `PASS`, `FAIL`, `REVIEW_REQUIRED`, `INCOMPLETE` |

For example, a single run may look like:

```yaml
build:
  outcome: FAILED
  reason: TEST_FAILURE

analysis:
  checkstyle: COMPLETED_WITH_FINDINGS
  spotbugs: NOT_RUN
  reason_spotbugs: REQUIRED_COMPILE_TASK_FAILED

reports:
  junit_xml: STORED
  checkstyle_xml: STORED
  spotbugs_report: NOT_PRODUCED
  build_log: STORED

policy_gate: FAIL
scope_complete: false
```

This is an **illustrative manifest**, not a mandatory Gradle or CI schema. It shows tests failing, Checkstyle finishing, SpotBugs unable to run without bytecode, and generated reports still saved.

### Missing reports do not mean zero bugs

These statuses differ:

- `NO_FINDINGS`: analyzer completed fully, report is valid, and zero findings match enabled rules/scope.
- `REPORT_NOT_PRODUCED`: analyzer never emitted a report or crashed before writing.
- `REPORT_NOT_UPLOADED`: report existed on the runner, yet artifact archival failed.
- `ANALYSIS_PARTIAL`: only a subset of sources/modules/paths was analyzed.
- `ANALYSIS_SKIPPED`: task did not run due to dependencies or conditions.
- `UNKNOWN`: insufficient information to conclude.

Only the first status may be read as “zero findings” within the confirmed scan scope. **An empty reports directory is not clean evidence.**

## 3. Classify Failure Causes Before Designing Storage

| Failure type | Java/CI example | Reports that may remain | How to interpret |
| --- | --- | --- | --- |
| **Compilation failure** | Type mismatch, missing dependency, annotation processor error | Compiler log; likely no fresh bytecode or test reports | Bytecode-dependent analyzers likely did not run |
| **Test failure** | Failed assertion, unexpected exception | JUnit XML, HTML test report, logs; independent static checks can still run | Tests ran and caught unacceptable behavior |
| **Policy violation** | Checkstyle/PMD/SpotBugs gate exceeded threshold | Reports were typically written before task returned failure | Findings need triage; not an engine crash |
| **Analyzer startup/config failure** | Invalid XML ruleset, plugin failed to load, missing classpath | Logs and possibly diagnostic report | No valid analysis results exist |
| **Analyzer internal failure** | Engine exception, parser error, or OOM | Logs, stack trace, partial report if any | Incomplete analysis; never treat as zero findings |
| **Timeout/cancellation** | Runner ran out of time or user cancelled job | Partial reports/logs depending on timing | Document what scanned and what was missed |
| **Report generation failure** | Write failure, disk full, serialization error | Logs and possibly temp files | Analysis may have run without saving full output |
| **Artifact upload failure** | Network drop, bad permissions, artifact size limit | Files may exist on runner until job ends | Local results exist yet were not persisted |
| **Infrastructure failure** | Dependency repo unreachable, runner disconnected | Logs and any earlier reports | Do not blame source code without evidence |

### Two “task failed” causes frequently confused

**Analyzer found violations and failed threshold:** technically a completed analysis where policy failed.

**Analyzer failed to execute:** an execution error, not a clean or dirty scan result.

Inspect **exit codes, logs, reports, and scope status** together. Never infer from red/green job colors alone.

## 4. Pipeline Ordering Determines Which Reports Can Exist

A Java build has dependency edges:

```mermaid
flowchart TD
    A["Checkout + JDK + dependencies"] --> B["Compile main / generated source"]
    B --> C["Compile tests"]
    C --> D["Run unit and integration tests"]
    B --> E["Source analysis"]
    B --> F["Bytecode analysis"]
    D --> G["Test reports"]
    E --> H["Static-analysis reports"]
    F --> H
    G --> I["Collect logs and reports"]
    H --> I
    I --> J["Upload artifacts"]
    J --> K["Apply final quality gate"]
```

This diagram shows independent tasks can run in parallel. However, bytecode analyzers depend on **valid class files**; if compilation fails, never pretend the bytecode scanner checked new source code.

Examples:
- Compile passes, tests fail: JUnit reports exist; independent source and bytecode checks can still run.
- Compile fails: compiler logs exist; fresh bytecode is incomplete; some source-only checks can still run.
- SpotBugs fails on rule violations: reports can be produced; the task still exits non-zero.
- Runner cancelled before upload: reports may sit on the runner without being archived.

**Good design does not force every task to run ignoring dependencies.** It lets independent tasks proceed where valid, while marking dependent unrun tasks `NOT_RUN` or `SKIPPED`.

## 5. Locate Where Each Tool Writes Reports

Before adding an upload step, verify the **actual paths** each tool uses. Never guess report names solely from plugin names.

| Java component | Common or configurable location | Condition |
| --- | --- | --- |
| Gradle test results | `build/test-results/test/` | Test task actually executed |
| Gradle HTML test report | `build/reports/tests/test/` | Test reporting enabled and task generated it |
| Gradle Checkstyle | `build/reports/checkstyle/` or configured path | Checkstyle task ran; report format enabled |
| Gradle PMD | `build/reports/pmd/` or configured path | PMD task ran; report format enabled |
| SpotBugs Gradle plugin | Report path per plugin/task/config | Compatible plugin version and task ran |
| Maven Surefire | `target/surefire-reports/` | Unit tests executed |
| Maven Failsafe | `target/failsafe-reports/` | Integration-test goals ran |
| Maven Checkstyle | Per goal and `outputFile`/report config | Not all goals write to the same file |
| SAST/taint analyzer | Output path configured in tool | Depends on engine and format |
| Compiler/build | Console log or separately saved log file | Build runner captures stdout/stderr |

These paths are **common defaults or examples**, not guarantees across every plugin. Run once, inspect actual generated files, then put those paths into artifact config.

### Ensure reports are enabled before tasks fail

Some plugins have options creating HTML only on reporting goals; some tasks write XML before throwing a policy error. If you enable only the gate without report output, CI knows the task failed without providing a readable finding list.

Confirm:
- Report formats are enabled (`XML`, `HTML`, `SARIF`, or engine-supported format).
- Output paths are stable and within workspace/artifact directories.
- Reports are flushed/closed before the task exits.
- Files are not deleted by `clean` or cleanup steps before upload.
- If a task fails early, logs are still saved to explain why no report was created.

## 6. Gradle: Continuing Independent Tasks and Preserving Reports

Gradle provides `--continue`. When a task fails, Gradle attempts to run tasks **that do not depend on the failed task**, reporting errors after finishing whatever else can still execute.

Example:

```bash
./gradlew --no-daemon --continue check --console=plain
```

If `test` fails while Checkstyle is independent, Gradle can proceed to run Checkstyle. If `compileJava` fails, SpotBugs depending on that module's bytecode cannot analyze fresh artifacts properly and may be skipped.

`--continue` **does not turn failure into success**. The command still exits non-zero whenever any task fails. It only helps gather additional output from independent tasks.

### Configuring Checkstyle reports in Gradle

Groovy DSL example:

```groovy
plugins {
    id 'java'
    id 'checkstyle'
}

tasks.withType(org.gradle.api.plugins.quality.Checkstyle).configureEach {
    reports {
        xml.required = true
        html.required = true

        xml.outputLocation =
            layout.buildDirectory.file("reports/checkstyle/" + name + ".xml")
        html.outputLocation =
            layout.buildDirectory.file("reports/checkstyle/" + name + ".html")
    }
}
```

This is a sample configuration for Gradle with a compatible Checkstyle plugin. Report APIs and syntax can differ across versions; verify against your project's Gradle version. The key is **enabling reports before running tasks** and verifying actual outputs.

### Test reports when tests fail

Gradle's test task typically produces:
- Result XMLs under `build/test-results/test/`.
- HTML reports under `build/reports/tests/test/`.

When a test assertion fails, reports still retain test cases, stack traces, and durations. When test compilation fails before the test runner launches, no JUnit results exist for unrun tests; compiler logs are the proper evidence.

### Avoid running analyzers on stale bytecode

If compilation fails while `build/classes/java/main` retains class files from a prior build, a bytecode analyzer can accidentally read stale artifacts unless tasks/configs ensure dependencies and clean outputs. Then the report does not represent the current source commit.

Use a clean build directory at the **start of the run** or verify artifact timestamps/identities. Never run `clean` after a failure occurs before uploading reports.

## 7. Maven: Keeping Test Reports and Reactor Outputs

Maven typically writes Surefire unit test reports under:

```text
module-a/target/surefire-reports/
```

Failsafe integration test reports typically live under:

```text
module-a/target/failsafe-reports/
```

These reports can be emitted even when tests hit assertion failures or exceptions. If compilation fails before the test phase, test reports may not exist because tests never ran.

### Continuing independent modules in multi-module builds

Maven offers `--fail-at-end` (`-fae`) to attempt building unaffected projects in the reactor before failing at the end if any errors occurred.

Example:

```bash
mvn -B --fail-at-end verify
```

This option **does not guarantee all later phases run inside the already-failed module itself**. If Surefire fails the `test` phase, later lifecycle phases in that module may not run. Dependent modules may also fail to build. Read the reactor summary and per-module reports.

### Do not use `--fail-never` to fake a passing pipeline

```bash
mvn -B --fail-never verify
```

`--fail-never` (`-fn`) can prevent Maven from returning failures compatible with quality gates. Never use it to “keep reports and turn the build green” when policy requires failures to block merging.

Prefer separating **execution**, **artifact storage**, and **gate restoration**. Use `--fail-at-end` to collect outputs from independent modules while preserving failure at the end if builds/tests failed.

### Checkstyle and reporting plugins

The Maven Checkstyle plugin has checking goals and reporting goals. The `check` goal can fail the build when thresholds are exceeded; reporting goals output according to plugin configuration. Do not assume declaring the plugin in `pom.xml` guarantees reports are generated.

For each plugin:
1. Identify which goal binds to which phase.
2. Enable the report formats you want kept.
3. Confirm per-module output paths.
4. Check behavior on both violations and engine errors.
5. Check whether reporting goals can run standalone or depend on an already-failed lifecycle.

## 8. GitHub Actions: Uploading Reports Even When Checks Fail

In GitHub Actions, a normal step runs only if prior steps succeed. To upload reports after a failure, use an **explicit condition**, such as `if: always()`.

The example below assumes:
- The repository has the Gradle Wrapper.
- Checkstyle/PMD and other tasks are wired into `check`.
- Reports reside in the listed paths.
- The runner uses Ubuntu and Bash.

```yaml
name: Java verification

on:
  pull_request:
  push:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run checks and preserve console log
        id: checks
        continue-on-error: true
        run: |
          mkdir -p ci-reports/logs
          set -o pipefail
          ./gradlew --no-daemon --continue check --console=plain 2>&1 \
            | tee ci-reports/logs/gradle-check.log

      - name: Upload reports even after check failure
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: java-reports
          path: |
            ci-reports/**
            **/build/reports/**
            **/build/test-results/**
          if-no-files-found: warn
          retention-days: 14

      - name: Restore the verification failure
        if: always() && steps.checks.outcome == 'failure'
        run: exit 1
```

### Reading the workflow behavior accurately

- `continue-on-error: true` lets the workflow continue after the check step fails so reports upload.
- `steps.checks.outcome` still reflects `failure`; `conclusion` may be `success` due to `continue-on-error`.
- `if: always()` lets the upload step evaluate after failure.
- `actions/upload-artifact` saves files created on the runner.
- `if-no-files-found: warn` keeps the upload step from failing merely because a glob matched no files; **it does not prove the scan completed**.
- The final step restores the failed status if checks failed, preventing the pipeline from passing solely because upload succeeded.
- `set -o pipefail` preserves Gradle's failing exit code when piped through `tee`; without `pipefail`, the shell may return only `tee`'s exit code.

This example uses `actions/checkout@v4`, `actions/setup-java@v4`, and `actions/upload-artifact@v4` to demonstrate step wiring. Projects should pin actions per organizational supply-chain policy, such as approved commit SHAs, and select the JDK matching their real toolchain rather than assuming Java 21 for every project. With matrix jobs, name artifacts distinctly per module/JDK/OS to avoid collisions.

### When to use `always()` vs. `!cancelled()`?

`always()` can run the collection step even when a job is cancelled; sometimes useful for salvaging data, though it can delay cancelling jobs if collection stalls. `!cancelled()` runs after normal failures yet skips after cancellation. Choose based on evidence retention needs and runner time budgets.

Whichever condition you choose, upload completion cannot be guaranteed if a runner terminates abruptly or infra drops. For critical pipelines, rely on both platform-captured logs/telemetry and artifact uploads, while recording cases where collection failed.

## 9. GitLab CI: Using `artifacts: when: always`

GitLab CI supports declaring artifacts to save even when a job fails:

```yaml
stages:
  - verify

java-checks:
  stage: verify
  image: gradle:8-jdk21
  script:
    - ./gradlew --no-daemon --continue check --console=plain
  artifacts:
    when: always
    expire_in: 14 days
    paths:
      - "**/build/reports/"
      - "**/build/test-results/"
```

This is a **conceptual template**; choose and pin the Gradle/JDK image per project policy. `artifacts: when: always` tells GitLab to archive declared paths even when the job fails.

Notes:
- `artifacts:reports:junit` lets GitLab parse JUnit outputs for its test UI; configure paths to match actual files.
- `artifacts:paths` saves files for download; both can coexist.
- `artifacts: when: always` still has limits on job timeouts or sudden runner loss; do not treat it as an absolute guarantee.
- If paths do not exist because compile/tests never ran, those reports were not produced. Retain logs and task statuses.
- `expire_in` must align with retention, audit, and access policies.

Do not set `allow_failure: true` on the whole job merely to keep reports if downstream pipelines interpret that job as passing. If pipelines must continue to collect data, use a **separate quality gate** preserving failure or review-required status.

## 10. Do Not Lose Exit Codes When Capturing Logs

A common shell bug:

```bash
./gradlew check | tee gradle.log
```

In some shells, the pipeline's exit code is that of the last command (`tee`), masking Gradle's failure. Bash provides `pipefail` to propagate failures from the pipeline:

```bash
set -o pipefail
./gradlew check --console=plain 2>&1 | tee gradle.log
```

In GitHub Actions, the runner's default Bash shell uses `-e -o pipefail` for multi-line scripts by default, yet stating `set -o pipefail` explicitly makes intent clear and prevents surprises when porting scripts elsewhere.

### Avoid `|| true`

```bash
./gradlew check || true
```

This intentionally turns a failure into a succeeding shell expression. Without an independent gate-restoration step, the pipeline can pass even when tests or analyzers failed.

When you must continue to upload reports:
- Use CI `continue-on-error` while preserving outcome, or
- Write a script storing the exit code in a file/variable and **returning the failure code after collection**.

Never discard an exit code without recording it. Exit codes are part of the evidence, though they must be read alongside reports to understand root causes.

## 11. Collecting Logs and Reports in Layers

A useful artifact bundle typically includes several categories:

| Artifact category | Contents | Answers |
| --- | --- | --- |
| **Build logs** | Compiler output, Gradle/Maven logs, task summary | Which step failed and why? |
| **Test reports** | JUnit XML, HTML reports, test logs, stack traces | Which tests ran, which failed, what stack traces? |
| **Static-analysis reports** | Checkstyle/PMD/SpotBugs/SAST XML, JSON, SARIF | Which rules fired, locations, and traces? |
| **Scan metadata** | Commit, JDK, tool/rule versions, source sets, modules, exit codes | Is it reproducible and was scope complete? |
| **Environment diagnostics** | Tool versions, dependency resolution, classpath summary | Was there env drift or missing dependencies? |
| **Partial outputs** | Partial reports, pre-timeout logs, finished modules | What was checked before stopping? |

### Console logs do not replace structured reports

Logs contain useful messages, yet parsers struggle to reliably extract rule IDs, file/line, fingerprints, severities, and traces. Structured reports enable CI aggregation and finding display.

Conversely, structured reports may not explain why an engine crashed or dependency resolution failed. Therefore **keep both reports and logs**, never just one.

### Do not mix reports across runs

If reports from commit A remain in the workspace and commit B's job produces only partial outputs, an upload glob can bundle stale files. Use clean workspaces at job start, separate output directories per run/module, or verify reports match the exact commit.

Never run `clean` **after failure before upload**. Clean old outputs at the beginning of a run; once tasks finish or fail, keep artifacts intact until upload completes.

## 12. Partial Reports: Explicitly State What Was and Was Not Analyzed

Suppose a project has three modules:

```text
api       : Checkstyle completed; no findings
service   : compile completed; SpotBugs report created with findings
worker    : compilation failed; bytecode analysis not run
```

Do not summarize as “project has 5 findings and scan succeeded”. A proper summary looks like:

```text
Overall analysis: PARTIAL
Modules requested: 3
Modules analyzed: 2 (with different analyzer coverage)
Modules incomplete: worker
Reports stored:
  api/checkstyle.xml
  service/spotbugs.xml
Failure:
  worker compile task failed
Gate:
  FAIL / INCOMPLETE according to project policy
```

An aggregated report should distinguish:
- **Requested scope:** modules, source sets, artifacts, rules expected.
- **Completed scope:** portions actually processed by analyzers.
- **Skipped scope:** tasks unrun due to dependencies/conditions.
- **Failed scope:** engine started yet hit an error.
- **Missing reports:** expected outputs not found.
- **Upload status:** whether files were persisted to the platform.

### Never turn partial into clean

If an analyzer times out after 8 of 10 modules, results for those 8 modules remain useful. Yet the **remaining 2 modules are unverified**. The gate may require reruns or review, never concluding the whole repository is clean.

## 13. Handling Compilation Failures

Compilation failure is critical because many analyzers need fresh class files.

Example:

```text
compileJava: FAILED
checkstyleMain: COMPLETED
test: SKIPPED (depends on compiled classes)
spotbugsMain: SKIPPED (no valid fresh bytecode)
```

A source analyzer may parse parts of the source if it does not require compiler outputs; a compiler plugin or bytecode scanner may be unable to run. Describe accurately per tool.

**Principles:**

1. Save compiler outputs and annotation processor errors.
2. Save reports from source-only tasks that completed.
3. Mark bytecode analyzers `NOT_RUN` or `SKIPPED`, never `PASS`.
4. Never reuse old class files if they do not match the current commit.
5. Fix compilation errors, then rerun all dependent steps.
6. If compilation failure leaves a source set uncompiled, record that exact source set.

Never run a bytecode analyzer on an unverified artifact just to get one more report. **A report for the wrong commit is more dangerous than a missing report**, because it creates an illusion of verification.

## 14. Handling Test Failures

A failed test run can still produce useful reports:

```text
Test: UserServiceTest.nullNameIsRejected
Result: FAILED
Expected: IllegalArgumentException
Actual: NullPointerException
Stack trace: ...
Duration: ...
```

When a test task fails:
- Save generated JUnit XML and HTML reports.
- Save test runner logs, stack traces, and retry info if any.
- Let independent static analysis continue if supported by the build tool.
- Keep the job in failed status per policy.
- Do not override results to pass via `ignoreFailures` or `testFailureIgnore` just so upload steps run.

### Unrun tests differ from failed tests

| Status | Meaning |
| --- | --- |
| `FAILED` | Tests ran and assertions/exceptions failed |
| `SKIPPED` | Tests skipped via configuration or dependencies |
| `NOT_RUN` | Test runner never launched |
| `ABORTED` | Tests aborted due to environment/cancellation |
| `NO_REPORT` | No report written or stored |

A missing JUnit XML file after a test compilation error does not mean the test suite has 0 failures; it means **no test results exist**.

## 15. Handling Analyzer Failures

Distinguish at least three cases:

### A. Analyzer finishes and finds violations

For example, Checkstyle writes XML and the task fails threshold. Save the XML, logs, and status `COMPLETED_WITH_FINDINGS`. This yields actionable results for triage.

### B. Analyzer fails to start or has invalid config

For example, parser cannot read ruleset. Save logs and config identity; status is `FAILED_TO_EXECUTE`. Never write an empty report pretending zero findings exist.

### C. Analyzer stops midway

For example, timeout or OOM after analyzing some classes. If a partial report is readable, save it as **partial output**; record completed modules/paths if provided by the tool; mark `PARTIAL`. Never compare finding counts from an aborted scan with a full scan as equivalent numbers.

### Exit codes must accompany analyzer status

Some tools exit non-zero on:
- Violations exceeding threshold.
- Configuration errors.
- Internal errors.
- Missing inputs.
- Inability to write reports.

Exact mappings depend on tool/version. **Do not assume every non-zero means “bugs exist” or every zero means “full scan completed”.** Save exit codes, task outcomes, and report parser status.

## 16. Un-uploaded Reports: Distinguishing Local Files from Durable Storage

A file existing on a runner does not mean the team can download it after the job ends. Track two states:

- **Produced:** the tool wrote the file in the workspace.
- **Persisted:** the CI platform or storage successfully received and stored the artifact.

Example:

```text
checkstyle.xml:
  produced: true
  size_bytes: 18422
  upload: success
  artifact: java-reports-12345-1

spotbugs.xml:
  produced: false
  reason: compile task failed before analysis

gradle-check.log:
  produced: true
  upload: failed
  reason: artifact service unavailable
```

This is an illustrative template. If upload fails, report **report persistence failure** separately; never claim “report saved” merely because the file once existed on the runner.

For critical pipelines, consider:
- Uploading reports to CI artifact storage.
- Keeping logs in the runner/platform logging system.
- Linking artifact paths/IDs in PRs or build summaries.
- Using secondary storage only when policy requires and approves it.
- Logging upload status so missing evidence is visible.

Never send reports to an access-uncontrolled location just to avoid losing files.

## 17. Naming Artifacts and Organizing Directories

Artifact names should identify **run, commit, module, and report type**. Example:

```text
java-quality/
  run-<run-id>/
    <commit-short>/
      module-api/
        logs/
        test-results/
        checkstyle/
      module-service/
        logs/
        spotbugs/
        sast/
      manifest.yml
```

This layout is an example. Some CI platforms isolate artifacts per job; in that case, include matrix dimensions in the artifact name to prevent overwrites.

Rules:
- **Never share the same artifact name across multiple matrix jobs** unless the platform explicitly intends appending/merging.
- Never share one output report path across modules running in parallel.
- Store the full commit SHA in metadata, not only the branch name.
- Record attempt/run IDs to distinguish retries.
- Separate raw reports from normalized/aggregated reports.
- Keep raw logs, not just parsed summaries.
- On retries, never mix a failed run's reports into the next run without clear run identity.

### Partial vs. finalized reports

If a tool streams output while running, a crash leaves a truncated file. Where supported, write to a `.partial` filename and rename to the final filename only upon clean serialization. Where unsupported, mark `PARTIAL` in the manifest and validate structure before parsing.

Never rename a broken JSON/XML file to a “final” report without structural validation.

## 18. Validating Reports Before Saving and Displaying

An artifact can exist yet be unusable. Before an aggregator reads a report, perform minimal checks:

1. **File exists:** at the task's exact output path.
2. **Reasonable size:** non-empty when the tool claims results.
3. **Parseable:** valid XML/JSON/SARIF per format/version.
4. **Matches the run:** commit, module, and analyzer version match.
5. **Completeness state:** report states complete or partial if metadata exists.
6. **Accurate paths:** repository-relative paths, not runner-absolute paths treated as source paths.
7. **No unintended data:** secrets, tokens, request payloads, or sensitive source fragments.
8. **No stale/fresh mix-ups:** timestamps or run identities match.

If a report fails parsing, keep the raw file and record `REPORT_INVALID`; never delete evidence simply because the parser failed.

## 19. SARIF and Standardized Reports

SARIF is a JSON-based interchange format for static analysis results. When an analyzer supports SARIF, reports can carry:
- Tool identity and version.
- Rule IDs and descriptions.
- Severity (`level`) and messages.
- File/line/region locations.
- Fingerprints to track findings across runs.
- Code flows or related locations, if emitted by the engine.

When a task fails, SARIF may:
- Contain findings discovered before stopping.
- Hold partial results only.
- Not be created if the engine crashed before serialization.
- Exist locally yet fail to upload.

**Do not infer a complete SARIF report merely because the file exists.** Check schema/version, run count, tool identity, and completion status supplied by the engine. Arbitrary JSON does not become valid SARIF merely by using the `.sarif` extension.

### Saving both raw and normalized reports

If CI converts tool XML into SARIF or an internal schema, keep:
- **Raw report** from the analyzer for debugging converter bugs.
- **Normalized report** for dashboards and PR annotations.
- **Conversion log** plus converter version.
- **Rule ID mappings** if rules were renamed or grouped.

If conversion fails, raw reports can still be saved; upload status and conversion status should remain separate.

## 20. Avoid Leaking Information Through Artifacts

SAST reports and logs can expose:
- Internal paths and package names.
- Source snippets or code flows.
- Table/column names, endpoints, configurations.
- Request samples or test fixtures.
- Tokens, passwords, or environment variables accidentally printed.
- Stack traces and runner host details.

Before storing or sharing:
1. Never print secrets to logs in the first place.
2. Redact tokens/passwords if tools can output sensitive literals.
3. Restrict artifact download permissions by repository/project/team.
4. Choose appropriate retention rather than keeping forever without reason.
5. Separate public PR artifacts from internal security artifacts.
6. Never upload the entire workspace when only report directories are needed.
7. Vet data from untrusted pull requests before ingesting into shared dashboards.

**Preserving reports on failure does not mean saving every file indiscriminately.** Keep the right diagnostic evidence within approved access controls and retention bounds.

## 21. Retention Periods and Reproducibility

Retention depends on:
- PR review and defect triage timelines.
- Release/hotfix cycles.
- Audit or incident investigation requirements.
- Internal policies on source code and data.
- Artifact storage costs.
- Ability to rebuild from pinned commits and dependencies.

A policy might specify:
- Routine build logs: shorter retention.
- SAST reports linked to security findings: retain through triage cycles.
- Release artifacts: per release/provenance policy.
- Partial reports of failed runs: retain long enough to diagnose and reproduce.
- Artifacts with sensitive data: restricted access and dedicated retention.

Numbers like 7, 14, or 30 days in CI examples are **illustrative values**, not substitutes for organizational policy.

### Record enough metadata to reproduce

Capture at least:
- Commit SHA and branch/PR.
- JDK and toolchain.
- Gradle Wrapper/Maven version.
- Analyzer/plugin versions and ruleset hash.
- Dependency lockfile or dependency identities.
- Modules/source sets/bytecode artifacts.
- CI run ID, attempt, and runner image.
- Exit codes, task outcomes, timeout/cancel states.
- Report paths, sizes, parse statuses, and artifact IDs.

You do not need to dump all environment variables; record only non-sensitive metadata relevant to reproducibility.

## 22. Matrix: Which Failure Should Leave Which Reports?

| Situation | Evidence to preserve | What must not be concluded |
| --- | --- | --- |
| Compilation fails | Compiler log, build scan/diagnostics, source/module identity | Bytecode analyzer checked successfully |
| Tests fail | JUnit XML, HTML, test logs, stack traces | Whole test suite passed |
| Checkstyle exceeds threshold | Checkstyle XML/HTML, rule config, task logs | Analyzer crashed |
| PMD/SpotBugs finds issues | Raw report, module/classpath, analyzer version | Every finding is a confirmed bug |
| SAST times out | Partial report, timeout log, completed scope | Unscanned code has no findings |
| Analyzer config error | Config file identity, parser/engine log, version | Clean scan |
| Artifact upload fails | Local path/size, upload log, retry status | Report was durably stored |
| Job cancelled | Previously uploaded artifacts, remaining logs/runner state | Unfinished tasks passed |
| Missing report file | Logs and task/dependency statuses | Zero findings |
| Report parse failure | Raw report, parser error, converter version | Valid report merely because file exists |

This matrix helps reviewers know **which reports to demand** and which cannot exist because upstream conditions were never met.

## 23. Aggregating Multi-Module or Matrix Job Results

In multi-module Gradle/Maven builds, each module can fail at a different step. Do not save only one opaque summary report lacking provenance.

A summary should show:

```text
Module       Compile   Tests     Static analysis   Report storage
api          PASS      PASS      COMPLETED         STORED
service      PASS      FAILED    COMPLETED         STORED
worker       FAILED    NOT_RUN   NOT_RUN           LOG_ONLY
integration  PASS      PARTIAL   PARTIAL           STORED_PARTIAL

Overall:
  build: FAILED
  analysis_scope: PARTIAL
  artifacts: STORED
  policy_gate: FAIL
```

When aggregating:
- Preserve **module identity** in reports and artifact names.
- Never fold `NOT_RUN` into `PASS`.
- If a module lacks a report, show that clearly.
- If two analyzers report the same location, deduplicate only when proven to be the same rule/claim.
- Keep raw reports to trace back aggregator conclusions.
- If a matrix job was cancelled, mark that module/job `CANCELLED`, do not guess.

## 24. Checking the Upload Step Independently of the Quality Gate

A good pipeline can surface three distinct outcomes:

```text
Verification result: FAILED
Artifact upload: SUCCESS
Overall workflow: FAILED
```

This is the **right outcome**: evidence was preserved, while quality still failed.

Other cases:

```text
Verification result: SUCCESS
Artifact upload: FAILED
Overall workflow: FAILED or REVIEW_REQUIRED
```

If saving artifacts is a mandatory audit requirement, an upload failure must be handled as a pipeline error. If reports are purely optional conveniences, policy may allow the workflow to proceed while explicitly stating artifacts do not exist.

Do not set `continue-on-error: true` on both upload and gate without a final verification check. If upload fails, the job could turn green despite missing mandatory reports.

### A clear composite status taxonomy

You can use:

- `PASS`: scan completed over required scope, policy passed, required artifacts saved.
- `FAIL`: valid scan found gate-exceeding violations or build/tests failed.
- `INCOMPLETE`: missing modules, timeout, compile failure blocking dependent analyzers, or insufficient reports.
- `INFRA_FAILURE`: runner/dependency/storage prevented completion.
- `REVIEW_REQUIRED`: findings or exceptions require human decision.

A project may choose a different taxonomy, provided meanings are published and `INCOMPLETE` is never conflated with `PASS`.

## 25. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Alternative |
| --- | --- | --- |
| Upload artifacts only on job success | Lose reports right when debugging is needed | `always()`/`artifacts: when: always` while noting cancellation limits |
| Use `|| true` so commands never fail | Lose exit codes, false green CI | Preserve outcome, upload, then restore gate |
| Treat missing report as zero findings | False negatives in reporting | Record `NOT_PRODUCED`/`INCOMPLETE` |
| Run bytecode scanner on stale classes | Report mismatches commit | Verify artifact freshness and compile dependencies |
| Run `clean` after failure before upload | Deletes newly created tests/reports/logs | Clean before run or after upload |
| Save HTML only, drop raw XML/SARIF | Hard to aggregate and audit automatically | Save raw + presentation formats as appropriate |
| Save summary only, drop logs | Cannot tell analyzer crash from policy fail | Keep console/build logs |
| Use `--fail-never` to keep Maven running | Can mask real failures | Use `--fail-at-end` where suited and keep final gate |
| Use `allow_failure` with no downstream gate | Pipeline continues as if passing | Separate collection from policy decision |
| Share one artifact name across matrix jobs | Overwrites or collides artifacts | Name by module/OS/JDK/run |
| Upload whole workspace | Leaks secrets and unneeded files | Select explicit report/log paths only |
| No retention policy | Artifacts bloat or vanish too early | Set retention by data type |
| Parse partial report as complete | Wrong finding counts and statuses | Validate format, completeness, run identity |
| Mix reports across commits | Findings misattributed to wrong source | Attach commit SHA/run ID and clean workspace |
| Treat skipped tasks as passing | Missed modules | Track `SKIPPED`/`NOT_RUN` and scan validity gate |

## 26. Workflow After Receiving Failure Artifacts

When a reviewer downloads reports from a red job, proceed in order:

1. **Identify run and commit.** Check SHA, attempt, branch, and modules.
2. **Read overall status.** Build/test, analyzer, report persistence, and gate.
3. **Check scope completeness.** Which modules/source sets ran? Any skipped/timed-out tasks?
4. **Read logs before reports.** Determine whether failure occurred at compile, test, config, engine, serialization, or upload.
5. **Read appropriate reports.** Do XML/SARIF/JUnit parse cleanly and match the commit?
6. **Classify findings.** True positive, false positive, potential issue, or unknown based on evidence.
7. **Reproduce when needed.** Rerun with matching JDK, dependencies, ruleset, and inputs.
8. **Decide remediation.** Fix code, fix model, tune pipeline, or issue an evidence-backed exception.
9. **Check rerun reports.** Do not look solely at job color; verify tasks ran and outputs saved.
10. **Keep evidence links.** Link reports/logs to PRs or tickets for future audits.

### Example: reading a failed job

```text
Job: java-checks
Commit: 9f...c2
Overall: FAILED

Tasks:
  compileJava: SUCCESS
  test: FAILED (2 tests)
  checkstyleMain: SUCCESS (1 violation)
  spotbugsMain: SUCCESS (0 findings)

Artifacts:
  junit-xml: STORED
  checkstyle-xml: STORED
  spotbugs-report: STORED
  gradle-log: STORED

Gate:
  FAIL (test failures and style policy)
Analysis scope:
  COMPLETE for configured source sets
```

In this example, `spotbugsMain` finding zero issues **does not make the job pass**. Tests and Checkstyle failed policy; reports were saved for triage.

## 27. Practice Exercises

### Exercise 1 — Tests fail yet report remains

A Gradle `test` task runs 50 tests, 2 fail, and XML is written. What statuses apply to build, test report, and upload?

### Exercise 2 — Compilation fails

`compileJava` fails due to a missing dependency. SpotBugs does not run because no fresh classes exist. Can you record `SpotBugs: PASS, 0 findings`? What must be saved?

### Exercise 3 — Gradle `--continue`

An independent Checkstyle task fails on policy, while PMD and test tasks do not depend on it. How does `--continue` help? Does it turn the build into success?

### Exercise 4 — Maven `--fail-at-end`

One module's tests fail in a multi-module reactor. Does `--fail-at-end` guarantee all later phases run inside that failed module? What difference must be remembered?

### Exercise 5 — GitHub Actions

Why does the upload step have `always()` and the verification step have `continue-on-error: true`? Why is a final step restoring failure still required?

### Exercise 6 — Pipes and exit codes

The command `./gradlew check | tee gradle.log` can mask errors in some shells. What preserves the exit code?

### Exercise 7 — Report not found

The upload action prints “No files were found”, yet the verify job failed. Can you conclude the analyzer found zero findings? List at least three possibilities.

### Exercise 8 — Analyzer timeout

SAST scanned 6/8 modules before timing out. Should you use the 6 modules' finding count as a project-wide clean result? How should it be reported?

### Exercise 9 — Artifact upload fails

An XML file was generated on the runner, yet the upload action failed. How should report status be recorded? Might the job still need to fail?

### Exercise 10 — Maven test reports

Surefire reports do not exist after a test compilation failure. What does this tell you about test execution?

### Exercise 11 — `clean` at the wrong time

The pipeline runs `./gradlew clean` after Checkstyle created reports yet before the upload step. What is the consequence? Where should `clean` move?

### Exercise 12 — Stale reports

A matrix job uploads `build/reports/**`, yet the workspace is reused from an earlier run and one module did not run this time. How do you avoid attributing old reports to the new commit?

### Exercise 13 — Two different causes

Checkstyle creates XML and then fails on threshold; in another run Checkstyle crashes before parsing source. Classify both outcomes and their fixes.

### Exercise 14 — Security and artifacts

A SARIF report contains code snippets and internal paths. What must be considered before uploading it for everyone with PR read access?

### Exercise 15 — Gate vs. saving reports

Verification failed, upload succeeded. Should the overall workflow be `PASS` or `FAIL`? Why?

### Exercise 16 — Checking scan validity

The job is green, yet `spotbugsMain` was `SKIPPED` because task dependencies were misconfigured. Can you say the module passed bytecode analysis?

### Suggested answers

1. Build/test: `FAILED`; test report: `STORED`/contains failure results; upload: `SUCCESS`. Save XML, HTML if present, and logs. Never mark the job pass merely because reports saved.
2. No. SpotBugs must be `NOT_RUN`/`SKIPPED`, scope `INCOMPLETE`. Save compiler logs, dependency errors, module/commit metadata, and reports from independent tasks that ran.
3. Gradle attempts independent tasks to produce additional reports; the build still fails if any task failed. Tasks depending on the failed task still cannot run validly.
4. `--fail-at-end` attempts to continue unaffected projects/modules in the reactor; it does not guarantee later phases run inside the module that already failed an earlier phase.
5. `continue-on-error` lets subsequent steps run while preserving `steps.checks.outcome`; `always()` lets upload run after failure. The final step restores failure so successful uploads do not mask verification failures.
6. Enable `set -o pipefail` in Bash so the pipeline returns the middle command's failure, or explicitly store/restore exit codes.
7. Analyzer never ran; task skipped; compilation failed; wrong output path; engine crashed before serializing; glob mismatch; report written elsewhere. Missing report does not mean zero findings.
8. No. Record `PARTIAL`, list the 6 scanned and 2 unfinished modules, save partial reports/logs, and rerun or require review per policy.
9. `produced=true`, `persisted=false`/`UPLOAD_FAILED`. If the artifact is mandatory evidence, the job should fail or at least report `INCOMPLETE/REVIEW_REQUIRED` per policy.
10. The test runner never yielded results; test compilation failed before the test phase. You cannot conclude tests passed or had zero failures.
11. `clean` deletes build-directory outputs, wiping newly created reports. Place cleanup at the beginning of the run before creating reports, never before upload.
12. Use clean workspaces or separate output directories per run/module/commit; verify timestamps and metadata; never upload stale artifacts.
13. First run: `COMPLETED_WITH_FINDINGS`/`FAILED_BY_POLICY`; reports exist for triage. Second run: `FAILED_TO_EXECUTE`; incomplete scan; keep logs/config error and fix engine/config.
14. Access permissions, retention, secret/PII redaction, source snippets, internal paths, artifact visibility, and repository security policy.
15. `FAIL`. Successful upload proves only evidence storage; tests/analyzers failed policy so the overall gate remains failed.
16. No. Skipped task means bytecode was never analyzed. A green job indicates a quality-gate misconfiguration; fix the task graph and mark that run's scope incomplete.

## 28. Checklist Before Considering a Failed Run Properly Preserved

- [ ] Original exit codes of build/test/analyzers are preserved.
- [ ] Which tasks ran, failed, skipped, timed out, or were cancelled are recorded.
- [ ] Each tool's report paths have been verified on the runner.
- [ ] Test XML/HTML are saved when tests ran, even with failures.
- [ ] Static-analysis reports are saved when generated by the engine, even on gate failure.
- [ ] Compiler/analyzer/build logs are kept alongside run identity.
- [ ] Partial scans are never recorded as completed or zero findings.
- [ ] Bytecode reports correspond to fresh class files of the current commit.
- [ ] Upload steps are configured to run after failure per CI platform.
- [ ] Upload failures are reported separately, never swallowed.
- [ ] Artifact names distinguish run, attempt, module, and matrix dimensions.
- [ ] No `clean`/cleanup deletes reports before upload.
- [ ] Reports are parsed/validated and bound to the right commit/version.
- [ ] Secrets and sensitive data are protected.
- [ ] Retention and access permissions follow policy.
- [ ] Final quality gate still reflects real failures.

**Remember:** When a verification task fails, the pipeline must try to **save available evidence** while still keeping the **failure outcome**. Failing tests with saved JUnit XML, an analyzer finding issues and failing policy, and an engine crashing before creating a report are three distinct cases. Separate **execution, analysis, report persistence, and policy gate** statuses; collect reports/logs with post-failure steps; preserve exit codes; explicitly record `PARTIAL`, `NOT_RUN`, or `UPLOAD_FAILED`; and never turn “no report” into “no bugs”. A report's value lies in helping the team **reproduce, verify, and fix the true root cause**, even when the initial run ended red.
