# Saving Diagnostic Reports When an Inspection Step Fails

When a CI step fails, what the team needs most is evidence showing what happened: which compiler error occurred, which tests failed, whether the analyzer scanned the full source, which quality gate condition failed, or whether the runner crashed. If the pipeline halts immediately at the failing step without saving logs or reports, developers see only a red X with no data to investigate. They have to rerun jobs, reproduce locally, or ask operators—increasing resolution time and CI costs.

Pipeline design must treat collecting and saving diagnostic reports as part of error handling. When builds, tests, or static analysis fail, appropriate post-processing steps must still run to collect logs, test results, coverage, scanner reports, and run metadata. Saved reports must bind to the exact commit and run, preserve the original failure status, and protect sensitive data inside logs and artifacts.

This lesson belongs to **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**. Content focuses on designing diagnostic collection, post-failure artifact uploads, report validation, handling timeouts/cancellations, managing retention, and using evidence for troubleshooting without turning a failed check into a false pass.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why pipelines must save diagnostic reports even when inspection steps fail.
- Distinguish inspection results from diagnostic collection and upload results.
- Identify logs, test reports, coverage reports, static analysis reports, and metadata to retain.
- Design post-processing steps that execute after build/test/analyzer failures.
- Preserve original exit codes and failure causes while collecting diagnostics.
- Bind artifacts to the exact repository, commit SHA, workflow run, job, and attempt.
- Handle missing reports, empty reports, upload errors, retries, timeouts, and cancellations.
- Protect secrets, source snippets, and vulnerability details in logs/artifacts.
- Establish retention, access controls, and traceable investigation workflows.
- Test pipelines with intentional failure scenarios.

## 2. Why Save Diagnostics When Checks Fail?

A failing step often generates the highest-value data for troubleshooting. Examples:

- Compilers emit diagnostics pinpointing files, lines, and error types.
- Unit tests generate XML/HTML reports containing failing test cases, assertions, and stack traces.
- Coverage tools generate partial reports before a task terminates with errors.
- Static analyzers log which modules were analyzed and which were skipped.
- Quality gates return unmet conditions with actual values and thresholds.
- Runners log timeouts, out-of-memory errors, disconnects, or dependency download failures.

If a pipeline saves artifacts only on job success, this data vanishes precisely when the team needs it most.

### Which Questions Do Diagnostics Answer?

| Investigation Question | Evidence to Inspect |
|---|---|
| Did the build fail due to source code or environment? | Compiler logs, dependency resolution, JDK/build tool versions, and exit code. |
| Which test failed and why? | JUnit/TestNG reports, stack traces, test logs, and test execution metadata. |
| Why was coverage not generated? | Test results, JaCoCo execution data, coverage task logs, and class/source mappings. |
| Did static analysis complete? | Scanner logs, analysis ID, file/module counts, report, and missing-class/parser warnings. |
| Which condition caused the quality gate to fail? | Gate response, policy revision, actual values, thresholds, and related findings. |
| Did the runner fail or was the job cancelled? | Runner/system logs, timestamps, timeout/cancel reason, and job attempt. |
| Do results belong to the right commit? | Commit SHA, branch/PR, workflow run ID, job ID, and artifact metadata. |

Diagnostics do more than help fix bugs. They distinguish source regressions from infrastructure failures, configuration errors, or issues within the analysis tool itself.

## 3. Distinguishing Inspection Results from Diagnostic Collection Results

Pipelines should track at least two independent outcomes:

1. **Inspection result:** whether build, tests, analyzer, or quality gate passed requirements.
2. **Diagnostic collection result:** whether logs/reports were created, verified, and saved successfully.

For instance, unit tests may fail while JUnit reports and logs upload cleanly. Here, the inspection result is `FAIL` and diagnostic collection is `SUCCESS`. Conversely, tests may fail and artifact upload also errors; inspection stays `FAIL` while diagnostic collection is `ERROR`.

| Inspection | Diagnostic Collection | Interpretation |
|---|---|---|
| PASS | SUCCESS | Checks passed and evidence saved. |
| FAIL | SUCCESS | Checks failed; diagnostics ready for investigation. |
| ERROR | SUCCESS | Tool did not complete; error logs saved for investigation. |
| FAIL | ERROR | Checks failed and saving diagnostics also encountered an error. |
| CANCELLED | PARTIAL/UNKNOWN | Job was cancelled; only previously written or uploaded data may exist. |
| UNKNOWN | MISSING | Insufficient data to conclude; investigate pipeline/runner. |

Never turn `FAIL` into `PASS` simply because report upload succeeded. Similarly, an upload failure must never erase information about the primary inspection failure. Final summaries should present both statuses.

## 4. Types of Diagnostic Reports to Retain

Not every pipeline needs every report type. Select based on actual pipeline steps and what your tools generate.

| Data Type | Contents | When Useful |
|---|---|---|
| **Job/step logs** | stdout, stderr, command output, error messages, and timestamps. | Investigating build, test, scanner, dependency, or runner errors. |
| **Build/compiler diagnostics** | Compiler errors/warnings, build scans, or dependency resolution logs. | Pinpointing source errors, toolchain mismatches, or dependency failures. |
| **Test reports** | JUnit/TestNG XML, HTML reports, failing test names, assertions, and stack traces. | Investigating regressions, flaky tests, and test environment failures. |
| **Coverage reports** | JaCoCo XML/HTML, execution data, and source mappings. | Checking whether coverage ran, completeness, and uncovered code. |
| **Static analysis reports** | SARIF, JSON, XML, or analyzer-native reports. | Inspecting findings, rule IDs, severities, source locations, and scan status. |
| **Quality gate response** | Failing conditions, actual values, thresholds, and policy revision. | Explaining why a PR failed the gate. |
| **Dependency/security reports** | Dependency trees, vulnerability scans, SBOMs, or policy violations. | Investigating packages, versions, and supply chain risks. |
| **Environment metadata** | Commit SHA, run ID, JDK, build tool, analyzer version, runner image. | Reproducing and separating source issues from environment drift. |
| **Crash/diagnostic dumps** | Heap dumps, thread dumps, or core dumps if generated by tools. | Investigating crashes, deadlocks, or out-of-memory; usually highly sensitive. |

### Choosing Suitable Formats

- XML such as JUnit XML works well for CI test result parsing.
- HTML is convenient for human inspection of details.
- SARIF can exchange static analysis findings between tools and compatible platforms.
- JSON suits metadata or API integrations.
- Text logs work well for sequential output and stack traces.
- Binary dumps should be collected only for targeted investigations under strict storage controls.

Retain raw reports when needed for auditing or ingestion into other tools. Summaries can supplement quick reading, but should not replace raw evidence if they drop vital context.

## 5. Designing the Diagnostic Flow in a Pipeline

A pipeline should set up an explicit diagnostics directory, direct logs to known paths, and run a post-processing upload step.

Reference flow:

```mermaid
flowchart TD
    A[Checkout exact commit] --> B[Prepare diagnostics directory]
    B --> C[Build / compile]
    C --> D[Tests]
    D --> E[Static analysis / quality gate]
    C --> F[Write build diagnostics]
    D --> G[Write test and coverage reports]
    E --> H[Write scanner and gate reports]
    F --> I[Collect diagnostics]
    G --> I
    H --> I
    I --> J[Sanitize and validate files]
    J --> K[Upload artifacts even after failure]
    K --> L[Publish final status and artifact links]
```

In practice, `Collect diagnostics` must be configured to run after upstream failures. It must not depend on a "job succeeded" condition if its purpose is capturing evidence on failure.

### Separating Execution Steps from Post-Processing Steps

Structure pipelines into:

- **Execution steps:** build, tests, scanner, gate. These preserve standard success/failure semantics.
- **Post-processing steps:** gather files, build manifest, sanitize data, upload artifacts, and publish links.
- **Finalization:** aggregate inspection status and diagnostic collection status.

Avoid putting report uploads inside a script that aborts immediately when a command fails without proper traps/finally blocks. CI providers typically offer `always`, `after_script`, `post`, or `finalizer` constructs; use your platform's exact semantics.

## 6. Preparing Output Directories and Report Paths

Before running checks, create a deterministic output directory so every step knows where to write diagnostics.

Illustrative layout:

```text
artifacts/
  diagnostics/
    manifest.txt
    logs/
      build.log
      tests.log
      analyzer.log
    test-results/
      junit.xml
    coverage/
      jacoco.xml
      html/
    static-analysis/
      findings.sarif
      report.json
    quality-gate/
      gate-result.json
```

This is an illustrative layout. Actual names and paths must match Maven/Gradle, test framework, analyzer, and CI provider configs.

### Organization Principles

- Use a dedicated root directory for the current run's diagnostics.
- Do not mix new reports with leftover files from reused workspaces.
- Create directories upfront so logs can be written even on early failures.
- Specify explicit upload paths; avoid uploading the entire workspace.
- Separate public summaries from sensitive raw reports.
- Write a manifest to distinguish generated files from expected-but-missing files.

When runners reuse workspaces, clean or namespace the diagnostics folder before each run. Otherwise, artifacts from an earlier run may be uploaded by mistake as the current commit's results.

## 7. Preserving Exit Codes and Failure Root Causes

A common mistake is using upload commands or `continue-on-error` in ways that accidentally mark a job successful when an inspection step failed.

### Never Mask the Primary Failure

For example, a script runs tests, logs output, and uploads. If the script fails to capture the test exit code and instead exits with the upload command's status, CI may report success despite failing tests.

In shell scripts, preserve the check command's exit code. Bash example:

```bash
mkdir -p artifacts/diagnostics/logs

set -o pipefail
./gradlew test --stacktrace 2>&1 \
  | tee artifacts/diagnostics/logs/tests.log
test_exit_code=${PIPESTATUS[0]}

printf 'test_exit_code=%s\n' "$test_exit_code" \
  >> artifacts/diagnostics/manifest.txt

exit "$test_exit_code"
```

This example saves logs and returns the test pipeline's exit code. `PIPESTATUS` is a Bash feature; in PowerShell, `cmd.exe`, or other shells, use their corresponding mechanisms. In CI, a simpler pattern is usually letting the test step fail naturally and declaring a separate upload step that runs after failure.

### Do Not Use `continue-on-error` to Turn Checks Green

Some platforms let a step fail while keeping the job running. That can help collect diagnostics, but you must separate "continue in order to upload" from "ignore the failure." If using that option, record the exit status and ensure the final gate/status accurately reflects the original failure.

## 8. Configuring Upload Steps to Run After Failure

Syntax differs by CI provider. The common rule is that the upload step must run even if prior build/test/analyzer steps fail.

### GitHub Actions Example

```yaml
steps:
  - name: Run tests
    run: ./gradlew test --stacktrace

  - name: Upload diagnostics
    if: ${{ always() }}
    uses: actions/upload-artifact@v4
    with:
      name: diagnostics-${{ github.run_id }}-${{ github.run_attempt }}
      path: |
        artifacts/diagnostics/**
        build/test-results/test/**
        build/reports/tests/test/**
      if-no-files-found: warn
      retention-days: 14
```

This illustrates GitHub Actions syntax. `always()` allows the post-step to evaluate after earlier step failures; however, runner crashes, hard cancellations, or platform-level workflow terminations can still prevent upload. Review provider cancellation semantics and test real failure cases. `if-no-files-found: warn` avoids hiding the primary failure solely because one report wasn't produced; if a mandatory report is missing, emit a separate diagnostics-incomplete status.

### GitLab CI Example

```yaml
test:
  script:
    - mkdir -p artifacts/diagnostics
    - ./gradlew test --stacktrace
  artifacts:
    when: always
    expire_in: 14 days
    paths:
      - artifacts/diagnostics/
      - build/test-results/test/
      - build/reports/tests/test/
    reports:
      junit: build/test-results/test/*.xml
```

This is a GitLab CI example; verify `when: always` and artifact/report behaviors against your GitLab Runner version and project config. Paths must match actual outputs. If the runner drops abruptly before artifact collection, do not assume files were uploaded.

### Provider-Neutral Pattern

For any CI system, establish:

- Conditions allowing the upload step to run after `failure`.
- Behavior when jobs are `cancelled` or `timed out`.
- Upload handling when some reports do not exist.
- File size and file count limits.
- Unique artifact naming by run/attempt.
- Final status when diagnostic upload fails.

## 9. Collecting Logs for Every Step

Logs need enough detail to pinpoint the command, environment, timestamp, and error while excluding secrets and sensitive payloads.

### Logs to Retain

- Build/compile output and dependency resolution errors.
- Test runner output and stack traces.
- Scanner startup, scope, rule execution summary, and upload response.
- Quality gate evaluation and unmet conditions.
- Runner resource warnings, timeouts, and process terminations.
- Toolchain versions and relevant build configuration details.

### Structured Logging

Every log should include or link to:

- Timestamp and timezone.
- Workflow/run ID, job ID, and attempt.
- Commit SHA, branch, and PR ID if applicable.
- Step/tool name and version.
- Exit code or status.
- Correlation ID or analysis ID.

Avoid keeping only one monolithic log file if it makes finding the failing step hard. Store separate stdout/stderr files or a combined log annotated with step names and timestamps.

### Never Dump the Entire Environment

Environment variables can hold scanner tokens, cloud credentials, or passwords. Log a curated, sanitized allowlist of variables instead of running `env`, `printenv`, or equivalent commands inside jobs with secrets. To debug configuration, print variable names and whether they are "set" without printing their values.

## 10. Saving Test Reports When Tests Fail

Test reports are usually the primary evidence when unit/integration tests fail.

Save:

- JUnit/TestNG XML for CI result parsing.
- HTML reports for detailed developer inspection.
- Failing test names and stack traces.
- Sanitized test logs or output.
- Metadata about test suite, shard, retry/attempt, and runtime.
- Container/service logs when integration tests use databases, queues, or sandbox services.

### Reports May Be Partial

If a test process is killed or the runner times out, some XML reports may remain unflushed. In such cases:

- Keep runner and test process logs.
- Flag missing or incomplete reports.
- Never treat an empty report as "zero test failures."
- If needed, run controlled retries only after preserving data from the first attempt.
- Separate assertion failures from infrastructure errors.

### Test Retries Must Keep History

If a test fails initially and passes on retry, store both outcomes or per-attempt summaries. Never upload only the final report, which hides flaky behavior. Gate policy should define whether flaky retries fail the check, warn, or trigger dedicated tracking.

## 11. Saving Coverage Reports When Checks Fail

Coverage is usually generated after tests run and execution data is collected. If tests fail partway through, coverage reports can still aid debugging but do not represent the full suite.

Explicitly record:

- Which tests ran and which did not.
- Whether execution data flushed completely.
- Whether the report is complete or partial.
- Which commit/build owns the class files and source mappings.
- Whether the metric is line, branch, or another coverage type.
- Whether the report was produced before or after test failure.

Never use partial coverage to pass a quality gate. You may upload it for investigation, provided it is tagged `partial` or `incomplete` and never compared directly against full reports.

With JaCoCo, keep execution data and XML/HTML reports if produced. When report tasks skip due to test failures, configure build-tool task graphs or finalizers carefully without distorting test result semantics.

## 12. Saving Static Analysis and Quality Gate Reports

An analyzer can fail because findings exceeded thresholds or because the analysis process itself errored. These two cases require different diagnostics.

### Findings Violating Policy

Retain:

- Raw reports such as SARIF/JSON/XML.
- Rule ID, severity, file/line, and finding identity.
- Quality profile/ruleset revision.
- Gate response, actual values, and thresholds.
- Commit SHA, branch/PR, analysis ID.
- Access-controlled links to dashboards or detailed reports.

### Technical Analyzer Errors

Additionally retain:

- Scanner logs and error stack traces.
- Tool/plugin/server versions.
- Counts of analyzed sources/classes.
- Missing classes, parser warnings, and skipped modules.
- Upload/communication errors and request IDs.
- Runner, JDK, and memory/timeout settings as needed.

If an analyzer fails to complete or reports are missing, never conclude "0 findings." Set the gate to error/unknown or failed per policy while retaining available diagnostics.

## 13. Creating a Manifest to Tie Reports to the Right Run

Artifacts need metadata so consumers know where they originated. Generic names like `test-report.xml` are insufficient when multiple runs upload to shared storage.

Manifests should record:

- Repository/project identity.
- Commit SHA and branch/PR.
- Workflow run ID, job ID, and attempt.
- Pipeline start/end timestamps.
- Toolchain: JDK, build tool, analyzer, and plugin versions.
- Step names and exit codes.
- Expected report files, generated files, and completeness status.
- Analysis ID, test suite/shard, or correlation ID.
- Artifact name/ID and retention policy.

### Manifest Example

```yaml
run:
  repository: orders-service
  commit_sha: 7a91c2d
  branch: feature/new-pricing
  workflow_run_id: "4821"
  job_id: "test-and-analysis"
  attempt: 2
  started_at: "2026-12-13T10:15:00Z"
steps:
  - name: unit-tests
    status: failure
    exit_code: 1
    reports:
      - path: build/test-results/test/TEST-PricingTest.xml
        state: present
      - path: build/reports/tests/test/index.html
        state: present
  - name: coverage
    status: incomplete
    reports:
      - path: build/reports/jacoco/test/jacoco.xml
        state: missing
diagnostics:
  collection_status: success
  artifact_name: diagnostics-4821-attempt-2
```

This manifest only illustrates structure. Generate real values automatically from CI context and the filesystem rather than manually. Never include secrets, tokens, or full environment dumps in manifests.

## 14. Validating Reports Before Uploading

A file existing does not guarantee it is valid. It may be empty, truncated, belong to a different commit, or be stale output.

Before uploading, verify:

- File exists and has a reasonable size.
- XML/JSON/SARIF parses cleanly where applicable.
- Report embeds metadata or has a manifest binding it to the exact SHA/run.
- Timestamp falls within the current run's execution window.
- No leftover files from previous workspaces exist.
- Partial/incomplete reports are explicitly labeled.
- Secrets and sensitive data are sanitized or placed in restricted-access artifacts.

### Classifying Report Status

| Status | Meaning | Action |
|---|---|---|
| **Present/complete** | Report generated completely and verified valid. | Upload and link to the run. |
| **Present/partial** | Data exists, but execution aborted or scope is incomplete. | Upload labeled partial; do not use as complete gate evidence. |
| **Missing/expected** | Report should exist, yet was not generated. | Mark diagnostics incomplete and investigate task/runner. |
| **Not applicable** | Step did not run or report does not apply by design. | Record explicit skip reason. |
| **Invalid/stale** | Malformed file, outdated, or revision mismatch. | Do not use as evidence; save error info if safe. |

If reports are absent because the build failed before the analyzer ran, that may be `not applicable` for the analyzer report, though build logs must still be retained. Avoid collapsing every missing-file scenario into one generic status.

## 15. Handling Diagnostic Upload Failures

Artifact uploads themselves can fail due to networking, permissions, quotas, file sizes, or storage outages.

### Never Mask the Primary Failure

Suppose unit tests fail and upload also fails. The summary should show:

- Inspection: `FAIL` — test assertion failed.
- Diagnostics: `ERROR` — artifact storage returned permission error.
- Primary failure: test report/logs may still exist in CI job logs.
- Follow-up: investigate upload permissions and retain provider job logs.

Never overwrite the test failure with the upload error, and never mark the pipeline green because the upload step was flagged `continue-on-error`.

### Retrying Uploads

- Retry transient network errors with bounded attempts and backoff.
- Never retry indefinitely or spawn uncontrolled duplicate artifacts.
- Include run ID and attempt in artifact names to avoid overwrites.
- When retrying uploads, record the new attempt and artifact ID.
- If retries exhaust, report diagnostic collection error and preserve available links/logs.

### Size and Storage Limits

Debug logs, heap dumps, and core dumps can grow massive. Select needed files, compress appropriately, and set size limits. When hitting quotas, prioritize manifests, error logs, test reports, and scanner summaries; clearly log which files could not upload. Never silently drop required reports without notice.

## 16. Timeouts, Cancellations, and Runner Crashes

Post-processing steps can execute only while the runner stays alive and the CI provider lets the job proceed. No `always` configuration guarantees uploads when a runner terminates abruptly or a job is hard-killed.

### Scenarios to Distinguish

- **Step failure:** command returns non-zero exit code, yet the job can execute subsequent steps.
- **Job timeout:** provider terminates processes and may deny sufficient time for post-processing.
- **Manual cancellation:** post-step behavior depends on the provider and cancellation mode.
- **Runner loss/crash:** processes and workspaces may vanish before upload.
- **Workflow cancellation:** downstream jobs may be skipped.

### Measures to Improve Evidence Retention

- Stream important logs to stdout/stderr so the provider captures job logs.
- Write diagnostics to disk continuously during execution rather than waiting until the end.
- Upload checkpoints or reports per stage if size and cost allow.
- Use ephemeral runners paired with approved log forwarding if needed.
- Reserve sufficient timeout headroom for post-processing, accounting for artifact upload time.
- Use external log/observability services when operations require retaining logs despite runner crashes.
- Explicitly note when collection failed due to a runner crash.

Do not keep persistent runners or widen permissions solely to preserve logs. Solutions must balance reliability against security and cost.

## 17. Securing Logs and Diagnostic Reports

Diagnostics can contain secrets or application vulnerability details. Successful uploads do not imply artifacts can be shared broadly.

### Data to Exclude

- API tokens, passwords, private keys, authorization headers.
- Environment variables containing credentials.
- Request/response bodies holding personal or customer data.
- Unnecessary source snippets or vulnerability details exposed to broad audiences.
- Heap/core dumps containing sensitive in-memory data.
- Internal URLs, hostnames, or infrastructure details not meant for disclosure.

### Required Controls

- Redact/mask before saving or uploading; CI provider masking is only an extra layer.
- Apply repository/team-level access controls and separate summaries from raw reports.
- Never publish sensitive diagnostics from fork PRs into public locations.
- Set proper retention and delete artifacts once expired.
- Never upload the entire workspace or runner home directory.
- Audit access/downloads of sensitive reports where supported.
- When secret exposure is suspected, revoke/rotate credentials; deleting logs does not make exposed credentials safe again.

### Separating Summaries from Raw Diagnostics

PRs can display statuses, finding counts, and links to reports. Raw scanner reports, stack traces, or dumps should sit behind authenticated, narrower access controls. Avoid dumping full error logs into public comments merely for convenience.

## 18. Retention and Artifact Naming

Retention should align with investigation needs, audits, costs, and data classification.

| Data | Retention Considerations |
|---|---|
| PR test reports | Keep long enough for code review and regression investigation. |
| Build/compiler logs | Match CI retention and build support needs. |
| Raw vulnerability reports | Follow security policy; restrict audience. |
| Coverage/static analysis trend data | Retain across analysis cycles for historical comparisons. |
| Heap/core dumps | Short retention, tightly restricted access, and clear purpose only. |
| Release diagnostics | Follow audit and release support requirements. |

No single day count suits every organization. Assign an owner and policy for each artifact class.

### Traceable Artifact Names

Example:

```text
diagnostics-orders-service-pr-248-commit-7a91c2d-run-4821-attempt-2
```

Names should include project/repository, PR or branch context, commit prefix, run ID, and attempt. Avoid sensitive data inside artifact names. Artifact storage must still maintain complete metadata, as names can be truncated or collide depending on provider.

## 19. Displaying Diagnostic Status in PRs and CI Summaries

After uploading, the pipeline should expose clear links and status summaries.

Example summary:

```text
Inspection result: FAIL
- Unit tests: 2 failed, 184 passed
- Static analysis: completed; quality gate failed on 1 blocking finding

Diagnostic collection: SUCCESS
- Test report: uploaded
- Build/test log: uploaded
- Coverage report: partial (test process stopped early)
- Analyzer report: uploaded

Revision: 7a91c2d
Run: 4821 / attempt 2
Artifacts: [diagnostics] [test report] [analysis report]
```

If upload errors:

```text
Inspection result: FAIL
Diagnostic collection: ERROR
- Test report: created but upload failed (storage permission error)
- Job log: available in CI provider
- Primary failure: PricingServiceTest assertion failed
```

Summaries must keep the primary error prominent and prevent upload status from overshadowing inspection results. If reports hold sensitive data, links must enforce access checks.

## 20. Testing Diagnostic Collection

Do not validate pipelines only on green runs. Test controlled failure cases to verify reports are actually saved.

| Test Case | Expected Outcome |
|---|---|
| Unit test assertion failure | Job still fails; JUnit report and test log are uploaded. |
| Compile failure before tests | Build log uploaded; test/coverage marked not applicable or missing per contract. |
| Analyzer fails on rule violations | Raw report and gate response saved; inspection still fails. |
| Analyzer crashes/times out | Scanner log and metadata saved if runner stays alive; status is error/incomplete. |
| Coverage task produces no XML | Manifest marks report missing; old coverage is not reused. |
| Artifact upload permission error | Primary failure preserved; diagnostics status is error and logs remain referenced. |
| Job cancelled | Cancellation recorded; only checkpointed/uploaded reports expected. |
| Sudden runner loss | Collection limits confirmed; job/remote logs checked if available. |
| Two retry attempts | Artifacts receive separate run/attempt IDs; prior attempt evidence not overwritten. |
| Stale report in workspace | Validation catches SHA/run mismatch and excludes from current evidence. |

### Periodic Re-testing

After upgrading CI providers, runner images, upload actions, or retention rules, re-run failure test cases. Upload step semantics can shift across plugin/action upgrades even while green-path runs stay green.

## 21. End-to-End Example: Tests Fail While Reports Still Save

A PR modifies pricing calculation logic. The pipeline runs compile, unit tests, coverage, and static analysis. A unit test catches a rounding bug and returns a non-zero exit code.

Proper design requires:

1. Preserving the unit test failure status and logging the cause.
2. Collecting JUnit XML/HTML produced before the task ended.
3. Collecting test logs and attempt metadata.
4. Labeling any partial coverage report as partial; never using it to pass the gate.
5. Retaining any independent analyzer report and analysis ID from the same commit.
6. Running the diagnostic upload step under post-failure conditions.
7. Publishing a PR summary indicating inspection failed while diagnostics uploaded cleanly.
8. Developer opens the report, fixes logic, and pushes a new commit; the new run gets distinct artifact names and SHA.

This gives the team immediate evidence to fix bugs without rerunning just to fetch logs. The new run still executes all required checks on the new commit; the old commit's reports serve only historical troubleshooting.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Uploading artifacts only on job success. | Loss of test/scanner reports precisely when needed most. | Configure post-step uploads to run after failures. |
| Upload step turns job green despite failing tests. | Quality gate bypassed or misleading status shown. | Keep inspection status separate from diagnostics status. |
| Upload failure overwrites original error. | Obscures the primary cause of pipeline failure. | Preserve primary exit code and report secondary upload error separately. |
| Reusing reports from an earlier run. | Investigating wrong commit or gate using stale evidence. | Namespace outputs per run, clean stale files, and verify SHA. |
| Treating missing report as zero findings. | Passing conclusion when analyzer never finished. | Use missing/incomplete/error and block pass on missing required reports. |
| Keeping only monolithic logs without metadata. | Hard to identify step, versions, and revision. | Record manifest, run ID, job ID, attempt, and tool versions. |
| Dumping full environment to debug. | Secrets leak into logs/artifacts. | Use metadata allowlists and redaction. |
| Uploading entire workspace. | Exposes `.env`, caches, credentials, and unrelated files. | Specify explicit report paths. |
| Infinite upload retries. | Inflates costs and risks duplicate artifacts. | Bound retries with backoff and attempt-scoped artifact names. |
| Assuming `always` guarantees uploads on runner crash. | Missing diagnostics when job is hard-killed. | Stream logs/checkpoints during execution and recognize provider limits. |
| Never testing failure paths. | Pipeline only verified on happy paths. | Test failing tests, compile errors, timeouts, cancels, and upload errors. |

## 23. Checklist for Saving Diagnostics on Step Failure

### Preparation and Collection

- [ ] Dedicated diagnostics directory exists per run/attempt.
- [ ] Build, test, coverage, scanner, and gate have explicit report paths.
- [ ] Logs stream during execution rather than waiting until job end.
- [ ] Post-step upload executes after failures per CI provider semantics.
- [ ] Exit codes and primary failures are preserved.
- [ ] Partial, missing, not applicable, and invalid reports are distinguished.

### Metadata and Integrity

- [ ] Artifacts bind to repository, commit SHA, run ID, job ID, and attempt.
- [ ] Toolchain/plugin versions and analysis ID included where relevant.
- [ ] Manifest tracks expected reports, generated reports, and completeness.
- [ ] No leftover files from workspace or cache are uploaded.
- [ ] Reports validated for existence, size, format, and revision.

### Security and Storage

- [ ] No secrets or personal data appear in logs/reports.
- [ ] Summaries and raw diagnostics enforce appropriate access controls.
- [ ] Entire workspaces or credential files are never uploaded.
- [ ] Artifacts have defined retention and clear owners.
- [ ] Upload retries are bounded and never overwrite older evidence.

### Status and Testing

- [ ] Inspection result and diagnostic collection result display separately.
- [ ] Successful upload never alters test/analyzer outcomes.
- [ ] Upload failures never mask primary failure causes.
- [ ] Timeouts, cancellations, and runner crashes have documented behavior.
- [ ] Failure scenarios tested and artifacts verified accessible.
- [ ] PR summary links to reports bound to the exact commit/run.

Saving diagnostic reports on step failure is a core CI design requirement, not an optional afterthought. When a pipeline streams logs and reports during execution, runs post-failure collection, preserves exit codes, binds artifacts to exact revisions, and protects sensitive data, teams troubleshoot quickly while maintaining trustworthy quality gates. A failing check may indicate unmet criteria, yet complete diagnostics turn that failure into actionable evidence for the next fix.
