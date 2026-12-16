# Green Build When Analysis Did Not Actually Run

A pipeline can finish with a `success` status even though the code quality analysis step was never executed. The build and unit tests may complete normally, while the scanner is skipped due to workflow conditions, the analysis task is not invoked, the job is marked non-required, or scanner failures are masked as warnings. As a result, the PR turns green without evidence that the new code was inspected against the agreed rules and Quality Profile.

This is a check coverage incident, not merely a UI issue. A successful build status only proves that the steps that actually ran passed according to how they were configured. It does not prove that all required analysis steps ran, analyzed the right source code, uploaded the report to the server, or evaluated the Quality Gate.

When encountering this symptom, trace the chain of evidence from the trigger to the job, scanner command, report, analysis task, and required status check. Do not draw conclusions solely from the overall green status or because the dashboard still displays old results. A trustworthy result must be tied to the right repository, commit SHA, source scope, tool version, and current CI run.

## Distinguishing a Successful Build from a Successful Analysis

Build, test, static analysis, and Quality Gate are related activities, each with its own purpose and status.

| Activity | What it proves | What it does not automatically prove |
|---|---|---|
| Compile/build | Code was compiled or packaged according to the tasks that ran. | The scanner ran or all quality rules were evaluated. |
| Unit/integration test | The tests actually discovered and executed passed. | Static analysis, security scan, or coverage gate completed. |
| Scanner execution | The analysis command was launched and executed per configuration. | The report was uploaded, finished processing, or the gate passed. |
| Report upload | Analysis results were sent to the target system. | The server processed the report or the results belong to the right PR/head SHA. |
| Analysis processing | The server processed the snapshot and produced results. | The Quality Gate passed or the required check properly blocks merging. |
| Quality Gate | Gate conditions were evaluated on a specific snapshot. | Other checks outside the gate scope also ran. |
| Required status check | The SCM platform received a status from the configured check. | That check actually represents the current analysis if misconfigured or stale. |

Therefore, treat this as a chain of independent conditions. If the pipeline only checks `build == success`, it can miss the analysis step entirely. If the scanner uploads successfully but the server processes asynchronously, the final status may still be pending. If the gate passes based on an old snapshot, the PR still lacks evidence for the current commit.

## Signs That Analysis Did Not Run

Common symptoms:

- The overall pipeline is green, but there is no job or step named scanner/analyze.
- The analysis job shows `skipped`, `not run`, `neutral`, `cancelled`, or an equivalent status.
- Logs have no lines confirming scanner startup, tool version, or project key.
- No new analysis/task ID exists after the commit timestamp.
- The server dashboard still displays an old analysis timestamp.
- The PR has no new findings despite commits changing substantial source code within the analysis scope.
- Coverage, duplication, or complexity is not updated.
- The scanner ran but reported finding no sources, reports, or modules to analyze.
- The scanner command failed, yet the pipeline stayed green because errors were ignored.
- The required check does not appear, has a different name, or points to a job that does not perform analysis.

Not every case with zero findings is an error. A commit that only changes documentation or files outside the source scope can legitimately produce no new findings. Distinguish between "analysis ran and detected no issues" and "analysis did not run or lacked sufficient data."

## Execution Chain to Verify

To determine whether analysis actually took place, check each link in order:

```text
Commit / Pull Request event
          |
          v
Was the workflow triggered?
          |
          v
Was the analysis job scheduled?
          |
          v
Did job conditions allow it to run?
          |
          v
Was the scanner command/task invoked?
          |
          v
Did the scanner read the right source, config, and report?
          |
          v
Was the report uploaded with the right project and commit?
          |
          v
Did the server process the analysis task?
          |
          v
Was the Quality Gate evaluated?
          |
          v
Does the required status check properly block merging?
```

Each arrow is a potential break point. For example, the workflow may run while the job is skipped; the job may run while the scanner task is not in the build lifecycle; the scanner may upload the report while the server rejects it due to a wrong project key; or the server may finish processing while CI does not wait for the gate result.

## Cause 1: Workflow or Job Was Not Triggered

### Trigger Does Not Cover the Actual Event

A workflow may run only on `push` to the main branch and not on `pull_request`, or watch only certain event types. When a PR is opened, synchronized with commits, reopened, or has its target branch updated, the trigger might not match.

Check:

- Is the actual event `push`, `pull_request`, merge queue, scheduled, or workflow dispatch?
- Does the workflow declare the required event types and actions?
- Are there branch/tag restrictions excluding the PR branch?
- Are there separate triggers for forks or internal repositories?
- Is the workflow disabled, renamed, or unrecognized because the file is in the wrong location?

Event names and PR handling differ across CI providers. Cross-reference event logs and the documentation of the platform in use instead of assuming one configuration works everywhere.

### Path Filter Skips the Workflow or Job

Some pipelines only run when files under certain paths change. If patterns do not cover sources, build files, or scanner config, the analysis workflow may not run.

For example, a path filter watching only `src/**` misses changes in `pom.xml`, `build.gradle`, shared library directories, or scanner properties that affect results. A dependency or Quality Profile integration change may require analysis even if no source files changed.

Also check the reverse case: the workflow runs due to documentation changes, but the analysis job is skipped by an `if` condition based on the changed-files list. If policy requires the required check to always produce a result, provide an aggregate check that explicitly reports `not applicable` per policy or requires analysis, rather than letting a missing status be misunderstood.

### Branch Filter or PR Condition Does Not Match

Conditions such as branch pattern, target branch, draft status, fork status, or labels can prevent a job from running. A wrong conditional expression or referencing the wrong context can always evaluate to false.

Check the actual values of:

- Source/head branch and target/base branch.
- Event name/action and PR number.
- Draft/ready-for-review state.
- Actor or repository owner if the workflow branches on permissions.
- Output of the job detecting changed files.
- Variables and contexts used in conditional expressions.

If a condition is meant solely to save resources, confirm it does not accidentally exclude PRs requiring mandatory gates.

## Cause 2: Job Skipped Due to Conditions or Dependencies

A job can appear in the workflow graph without running due to `if`, `needs`, path filters, or conditions from an upstream job. A successful build job does not guarantee the analysis job was scheduled.

Pseudocode example:

```yaml
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: ./mvnw -B verify

  analyze:
    needs: build
    if: ${{ needs.build.outputs.analysis_required == 'true' }}
    runs-on: ubuntu-latest
    steps:
      - run: ./mvnw -B sonar:sonar
```

If `analysis_required` is not produced, the output name is wrong, or the value is not exactly `true`, the `analyze` job can be skipped even though the build passes. Inspect actual outputs and conditional expressions.

### Job Depends on a Skipped Job

When a job uses `needs` to depend on another job that is skipped or fails, that job may not run under the platform's default behavior. This often happens with multi-layer conditions: detect-changes → build → analyze → aggregate.

Redraw the dependency graph and determine the status of each node. Do not look only at the build job. If the changed-file detection job is skipped or outputs empty values, the analyze job can be dropped down the chain.

### `always()` Condition and Result Aggregation

An aggregation step often needs to run to report status even if an upstream branch fails. However, using `always()` does not automatically ensure a correct gate. The aggregation job must inspect the status of every required job and return failure when analysis is skipped, errored, or missing a report.

Example logic:

```text
if analysis is required:
    require analyze_job == success
    require analysis_report exists
    require analysis_task completed
    require quality_gate == passed
else:
    record explicit not-applicable reason
```

A `skipped` status must not be automatically converted to `success` if analysis is mandatory. For checks that are genuinely not applicable, there must be clear criteria and evidence of the reason for non-applicability.

## Cause 3: Build Runs Without Invoking the Scanner Task

This is a common cause when teams assume the build command automatically includes static analysis.

### Maven

`mvn verify` runs the Maven lifecycle phases up to `verify`, but does not automatically mean SonarScanner was invoked. If the configuration does not bind the analysis goal to the lifecycle, you must invoke the scanner goal separately or use a standardized integrated command.

Illustrative example:

```bash
./mvnw -B clean verify sonar:sonar
```

This command runs verify and then invokes the `sonar:sonar` goal according to the corresponding plugin configuration. Verify the appropriate scanner version, server, and project/branch/PR parameters. Do not rely solely on the exit code of `verify` to conclude that analysis ran.

If the scanner is configured in a Maven profile, that profile might not be activated in CI. Check `-P`, active profiles, parent POM, plugin management, and effective POM. A plugin declared only in `pluginManagement` without being included in `plugins` as needed may not execute as expected.

### Gradle

`./gradlew build` runs only the tasks in the `build` task graph. If the scanner task such as `sonar` is not depended upon or invoked separately, analysis may not run.

Illustrative example:

```bash
./gradlew clean build sonar
```

This command tells Gradle to execute both `build` and the `sonar` task, along with their dependencies per the applied plugins. Task names and configuration depend on the plugin and version. Inspect the task graph with `./gradlew tasks` or `./gradlew sonar --dry-run` where appropriate, remembering that dry-run only shows the planned task graph and does not prove the scanner executed.

### Independent Linters and Analyzers

Linters, formatter checks, SAST, dependency scans, or specialized analyzers may be separate commands. A successful build does not automatically invoke them unless declared in the pipeline. Verify whether the wrapper script actually calls each command and propagates exit codes back to the shell.

A script might only print "Starting analysis" without running the scanner, or launch the command in the background without waiting for completion. Confirm the process ran, the exit code was captured, and the output/report was produced.

## Cause 4: Scanner Failures Masked as Green Status

A pipeline may run the scanner while ignoring errors. Common patterns:

```bash
# Anti-pattern: scanner error ignored
./scanner analyze || true
```

```bash
# Anti-pattern: run scanner then force shell to return success
./scanner analyze
echo "analysis finished"
exit 0
```

```yaml
# Config example to review: step failure allowed
continue-on-error: true
```

Other CI systems may have `allow_failure: true`, `warn`, `soft_fail`, `ignore_errors`, or equivalent options. These mechanisms may fit advisory checks during rollout, but must not be used for mandatory checks without an aggregation step that turns the result into the right decision.

Check:

- Actual exit code of the scanner process.
- Exit code of the shell script or wrapper.
- `continue-on-error`/`allow_failure` configuration.
- Whether the pipeline uses `|| true`, `; exit 0`, or `catch` to ignore failures.
- Whether the job marks a warning while the summary treats warnings as pass.
- Whether the scanner timed out, ran out of memory, or was killed while the wrapper still returned success.

With PowerShell, check how the script handles `$LASTEXITCODE` and `$ErrorActionPreference`; a native executable returning non-zero may not propagate properly through subsequent commands if the script does not check it. With Bash, use `set -e` appropriately while still handling pipelines/command substitutions explicitly where exit status can be lost.

## Cause 5: Scanner Runs but Analyzes Wrong Scope or Has No Data

Scanner logs may appear without producing useful analysis. Cases to distinguish:

- Scanner ran on the wrong directory or checkout lacked source files.
- `sonar.sources` or equivalent config excludes the module to be analyzed.
- File exclusions filtered out all sources.
- Build has not produced the bytecode/classpath needed by the analyzer.
- Coverage report path is wrong or the report has not been generated.
- Project key, branch, or PR metadata is wrong.
- Scanner ran in validate/configuration mode without uploading a report.
- Scanner lacked permission to connect to the server or upload was rejected.
- Report was generated but is empty, malformed, or mismatched with the source revision.

A single log line saying "scanner started" is not enough. Verify the number of analyzed files, recognized modules, report creation, successful upload, and creation of a new server analysis task.

### Checking Source and Test Scope

Record source roots, test roots, include/exclude patterns, and module mappings. If the scanner reports zero source files or an unusually low file count, investigate paths, working directory, case sensitivity, and multi-module configuration.

Generated code, vendor code, and test sources may be excluded by policy, but exclusions must have a reason and must not accidentally exclude all new code. Compare the number of files processed by the scanner with the expected count from the repository.

### Checking Coverage Reports

If the Quality Gate requires coverage, verify that tests actually generated execution data and reports, the report was uploaded/imported successfully, source mapping is accurate, and the snapshot belongs to the right commit. Do not treat an old report in the workspace or artifact store as the fresh report for the current PR.

## Cause 6: Analysis Uploaded but Server Has Not Processed It or Gate Was Not Awaited

Some platforms accept reports and process them asynchronously. The scanner may finish right after uploading, while the server-side analysis task is still pending or has failed. If the pipeline does not wait for processing status and Quality Gate evaluation, the build can turn green before a final quality decision exists.

Distinguish these states:

1. Scanner process started.
2. Report generated.
3. Report uploaded successfully.
4. Server assigned task/analysis ID.
5. Server processed task successfully.
6. Quality Gate evaluated.
7. CI received and published the gate result for the right PR/commit.

If the product supports a gate-waiting mode, configure CI to wait and return the appropriate status. For instance, some SonarScanner versions support `sonar.qualitygate.wait=true` to wait for the Quality Gate; verify compatibility and timeouts for the version in use. Do not assume all scanners or servers use the same parameter.

When server processing fails, inspect the analysis task ID, server logs/admin console if permitted, project key, license/quota, plugin compatibility, and report errors. Do not use a previous analysis's gate result in place of the current task.

## Cause 7: Required Status Check Does Not Represent Analysis

Even when the scanner runs properly, a PR can still be merged if the status check is misconfigured.

Common situations:

- Branch protection requires an old check name after the workflow was renamed.
- Required check points to the build job rather than the analysis or aggregate job.
- The analysis job is skipped, yet the aggregate check still turns green.
- Check is posted to a commit SHA different from the current head.
- The workflow has multiple jobs with the same name/context, causing confusion.
- PR has a passing check from an older run while the new run has not completed.
- Required check is not configured for the target branch or active ruleset.

Verify the status check name/context, source app/provider, commit SHA, run ID, and branch protection/ruleset. Use a stable aggregate check that passes only when all mandatory conditions have completed and the gate passes.

## Evidence-Based Diagnostic Process

When the build is green but you suspect analysis did not run, proceed sequentially:

### Step 1: Pin Down the Exact Run

Record repository/project, PR ID, source/head SHA, base SHA, branch, CI provider, workflow run ID, and timestamp. If the PR has received new commits, distinguish the current run from older superseded runs.

### Step 2: Check Workflow and Trigger

Open the event payload and workflow graph. Confirm the workflow was triggered with the right event/action, branch, and path filters. If the workflow did not run, investigate triggers before inspecting the scanner.

### Step 3: Check Each Job/Step Status

Record `success`, `failure`, `skipped`, `cancelled`, `neutral`, `timed out`, or equivalent statuses. Locate the analysis job and aggregate job. If the job is missing, check the workflow definition; if present but skipped, check conditions and dependencies.

### Step 4: Verify Scanner Command/Task

Read the execution logs, not just the summary. Confirm the scanner command was invoked, the process exited, exit codes were preserved, and the right tool version was used. Check the Maven/Gradle task graph if the scanner is integrated through the build tool.

### Step 5: Verify Input Data

Check checkout SHA, working directory, source scope, exclusions, build outputs, classpath, test reports, and coverage reports. Compare the expected number of files/modules with what the scanner actually processed.

### Step 6: Verify Upload and Server Task

Locate the new analysis/task ID, upload timestamp, processing status, and project/branch/PR mapping. If no new task exists, investigate scanner upload or connection configuration. If the task failed, retrieve the specific error message from the system.

### Step 7: Verify Quality Gate

Ensure the gate result belongs to the current analysis ID and commit SHA. Check each condition, metric, new-code baseline, and missing-data status. Do not use an old dashboard snapshot as evidence.

### Step 8: Verify Required Check and Merge Policy

Cross-check the check name/context, provider, commit SHA, and branch protection/ruleset. Check whether an aggregate check can pass when analysis is skipped.

### Step 9: Run a Controlled Rerun

After capturing initial evidence, rerun analysis on the same commit with the standard command and without error suppression. If the PR head has changed, run on the new head SHA and mark the old run stale/superseded.

### Step 10: Document Root Cause and Prevention

Categorize the root cause: trigger, condition, task wiring, swallowed failure, input/scope, upload/server processing, or required check. Fix the configuration at the source, add workflow tests, and save verification evidence.

## Evidence Checklist to Collect

| Evidence | Question to answer |
|---|---|
| Event payload | Which event, PR/branch triggered the workflow? |
| Workflow graph | Does the analysis job exist and get scheduled? |
| Job/step result | Did the job run, skip, cancel, or fail? |
| Command log | Was the scanner/task actually invoked? |
| Exit code | Are scanner errors propagated to the job? |
| Tool version | Which scanner, plugin, JDK, and build tool ran? |
| Source SHA | Did the scanner check out the right commit? |
| Source/file count | Are files and modules within the analysis scope present? |
| Report metadata | When and from which run were coverage/test/analysis reports created? |
| Upload response | Did the server accept the report and assign an analysis/task ID? |
| Server task result | Did analysis processing succeed or fail? |
| Quality Gate result | Which gate, conditions, and metrics were evaluated? |
| SCM status check | Which check was published for which SHA? |
| Branch protection/ruleset | Does merging actually require the analysis check? |

Do not collect or share tokens, passwords, or secret values when sending logs. Redact sensitive data before attaching evidence to tickets.

## Configuration Example: Ensuring the Analysis Job Is Not Silently Skipped

The example below uses GitHub Actions to illustrate an aggregate check. Adjust job names, permissions, scanner, and expressions to match your actual repository.

```yaml
name: Build and quality

on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./mvnw -B clean verify

  analysis:
    needs: build
    if: ${{ always() && needs.build.result == 'success' }}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./mvnw -B sonar:sonar
        
  quality-required:
    if: ${{ always() }}
    needs: [build, analysis]
    runs-on: ubuntu-latest
    steps:
      - name: Enforce required results
        env:
          BUILD_RESULT: ${{ needs.build.result }}
          ANALYSIS_RESULT: ${{ needs.analysis.result }}
        run: |
          test "$BUILD_RESULT" = "success"
          test "$ANALYSIS_RESULT" = "success"
```

This example shows the `analysis` job depending on build and the `quality-required` job required to run to aggregate statuses. If build fails, analysis does not run and the aggregate fails because the analysis result is not success. If analysis is skipped or fails, the aggregate also fails.

This is not yet a complete workflow for every project. Note:

- If the scanner needs bytecode, ensure the analysis job has the right build outputs. Separate runner jobs do not automatically share a workspace; rebuild or pass artifacts in a controlled way.
- If the scanner uploads a report while the Quality Gate is processed asynchronously, the analysis step must wait for the gate or the aggregate must check gate status via the platform's integration mechanism.
- For valid path filters, provide a clear, policy-approved way to represent `not applicable`; do not let a required job be skipped while the aggregate still passes.
- In high-security environments, pin actions by full commit SHA rather than illustrative tags like `@v4`.
- If PRs from forks are not granted server credentials, design tokens/permissions appropriately; do not grant write secrets or privileged permissions to PR code just to make the scanner run.
- `needs.build.result` and `needs.analysis.result` are job statuses; they do not automatically prove the server processed the report or the gate passed if the scanner command did not wait for those results.

For other CI providers, apply the same principle: the aggregate job must wait for mandatory jobs, inspect true statuses, and fail when analysis is missing, skipped, or errored.

## Example: Green Maven Build Without a New Sonar Analysis Snapshot

A repository runs the following command in CI:

```bash
./mvnw -B clean verify
```

The build and tests succeed. However, the quality dashboard still shows yesterday's analysis. Investigation reveals the pipeline assumed `verify` included the scanner, but the analysis goal was not bound to the lifecycle. There was no scanner process, no upload, and no new analysis task.

The team updates the CI step to a standard command that invokes the scanner:

```bash
./mvnw -B clean verify sonar:sonar
```

They then verify logs show the scanner version, project key, and upload response; the server creates a new analysis task for the right commit; the Quality Gate completes; and the aggregate required check reflects the gate status. The earlier green build only proved compile/test, not that analysis ran.

## Example: Scanner Fails Yet the Pipeline Stays Green

A script invokes the scanner in advisory mode:

```bash
./scanner analyze || true
```

The scanner fails due to an expired token, yet the shell continues and returns exit code 0. The CI job is marked success. The dashboard has no new analysis, but the PR is merged because branch protection only requires this job.

The team fixes this by removing error-swallowing for mandatory checks, placing the token in a secret store with least-privilege permissions, checking the upload response, and creating an aggregate check requiring analysis completion. If the organization is rolling out and allows advisory mode, that status must be represented separately, never named or used as the required Quality Gate.

## Anti-Patterns to Eliminate

- Checking only the `build` status without checking the analysis job.
- Assuming `mvn verify` or `gradle build` always runs the scanner.
- Using `|| true`, `continue-on-error`, or `allow_failure` for mandatory analysis without aggregate enforcement.
- Skipping the analysis job when the detect-changes output is missing or undefined.
- Using path filters that cover only sources while ignoring build/scanner configuration.
- Marking the aggregate job successful when the analysis job is skipped.
- Treating a successful scanner upload as a passed Quality Gate.
- Treating existing dashboard results as results for the current commit.
- Using reports/artifacts from older runs or different commits.
- Using a legacy required check name or a check that does not represent analysis.
- Failing to verify how many files/modules were actually analyzed by the scanner.
- Having no timeout or clear failure state for server-side analysis tasks.

## Preventing Recurrence

To prevent false green builds in the future:

1. Maintain a single standard, version-controlled analysis command or task.
2. Clearly define events, branches, paths, and conditions under which analysis must run.
3. Use a stable aggregate check and configure branch protection/rulesets to require it.
4. Distinguish pass, fail, skipped, not applicable, error, pending, and cancelled.
5. Ensure scanner and upload errors propagate to CI status.
6. Verify report, analysis ID, and Quality Gate belong to the right source SHA.
7. Periodically test a sample PR with source changes to prove analysis actually runs.
8. Test a PR changing only documentation or out-of-scope files to verify policy-compliant `not applicable` handling.
9. Test scenarios with scanner failure, expired token, missing report, server pending, and job timeout.
10. Review workflow conditions, shared workflows, and branch protection after every pipeline change.

### Testing the Pipeline with Positive and Negative Scenarios

A reliable workflow needs testing beyond just happy paths:

| Scenario | Expected result |
|---|---|
| PR changes sources and scanner passes | New analysis created, gate evaluated, aggregate passes if all conditions met. |
| PR introduces a blocking finding | Analysis runs and aggregate fails per policy. |
| Scanner command does not exist | Job/aggregate clearly fails. |
| Upload token expired | Upload/analysis fails; green build must not be treated as sufficient. |
| Coverage report missing | Gate reports missing data or fails per policy. |
| Analysis job unexpectedly skipped | Aggregate fails if analysis is mandatory. |
| PR changes only documentation | Per policy: analysis runs or is marked not applicable with a reason. |
| Server analysis still pending | Check remains pending, does not pass early. |
| Server task fails | Check fails and retains task ID/logs for investigation. |
| PR gets a new commit while old run is active | Old run is stale/superseded; new result ties to new head SHA. |

## Metrics to Track Analysis Completeness

Besides build duration, track:

- Percentage of PRs needing analysis that have a new analysis task.
- Percentage of analysis jobs skipped, cancelled, timed out, or errored.
- Rate of successful scanner uploads and completed server tasks.
- Percentage of Quality Gate results attached to the right head SHA.
- Count of PRs with green builds missing analysis/gate results.
- Number of occurrences using stale reports or status checks from older commits.
- Rate of successfully imported coverage/test reports.
- Count of empty analysis scopes or unexpectedly missing modules.
- Time from PR event to completed analysis task and gate result.
- Count of active advisory or `not applicable` exceptions.

These metrics help distinguish a pipeline that is fast due to real optimization from one that is fast because it skips work. Analysis completeness and status check correctness are just as important as build duration.

## Troubleshooting Checklist for Green Build When Analysis Did Not Run

- [ ] Recorded repository, PR, source SHA, base SHA, and CI run ID.
- [ ] Workflow triggered by the right event/action.
- [ ] Branch filter, path filter, and PR conditions cover cases requiring analysis.
- [ ] Analysis job appears in the workflow graph and was not unexpectedly skipped.
- [ ] `needs`/stage dependencies do not cause the analysis job to be bypassed.
- [ ] Scanner task/command was actually invoked, not just build/test.
- [ ] Scanner version, project key, and effective configuration are recorded.
- [ ] Scanner exit code propagates to the job; no off-policy error swallowing exists.
- [ ] Source scope, modules, bytecode/classpath, and report inputs are complete.
- [ ] Scanner generated the report and uploaded it successfully.
- [ ] Server created a new analysis/task ID for the right commit.
- [ ] Server-side processing completed and Quality Gate was evaluated.
- [ ] Missing, skipped, error, pending, and cancelled are not treated as pass.
- [ ] Required status check has the right name, right provider, and right head SHA.
- [ ] Branch protection/ruleset actually requires the aggregate analysis check.
- [ ] Tested scanner error, missing report, and PR not requiring analysis scenarios.
- [ ] Saved evidence, root cause, and preventive changes.

A green build when analysis did not actually run is a sign that the pipeline proves less than the team thinks. Verify the entire chain from trigger, job conditions, scanner command, source/report inputs, upload, and server task to Quality Gate and required status check. Only allow a PR to pass when mandatory checks have completed on the right commit with fresh evidence; skipped, missing, error, or stale states must be surfaced clearly. When the aggregate check accurately reflects every link, pipeline green truly means the code passed the inspection process required by the repository.