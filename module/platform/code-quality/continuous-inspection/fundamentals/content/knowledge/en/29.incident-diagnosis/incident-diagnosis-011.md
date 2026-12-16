# Gate Passed Due to Skipped Step or Swallowed Failure

## 1. Recognizing the Incident: Green Pipeline When Checks Did Not Complete

A continuous inspection pipeline can show a green status even though a critical step never ran, failed without propagating the error, or never had its analysis results verified. This is a false pass: the system reports success without enough evidence to conclude code quality meets requirements.

Common examples:

- An analysis job was skipped due to an incorrect branch condition or environment variable.
- The scanner returned an error, yet the script used `|| true` so the pipeline continued.
- Coverage report generation failed, yet the upload step never checked for the file.
- Quality gate was submitted asynchronously; the pipeline exited before reading the final status.
- An API returned an error or timeout, yet the wrapper defaulted unknown states to pass.
- A test job had `continue-on-error`, and the aggregation step checked only that the job finished.
- An exception was caught and ignored, causing the program to return exit code 0.
- Branch protection required the wrong check name or a check from another workflow.

What these share is that success no longer reflects the true outcome of mandatory checks. Trace status flow across commands, scripts, jobs, scanners, quality gates, and PR checks; looking solely at green UI indicators is not enough.

## 2. Distinguishing Passed, Failed, Skipped, and Unknown

| Status | Meaning | Interpretation |
|---|---|---|
| Passed | Mandatory step ran and satisfied conditions | Completion evidence exists |
| Failed | Step ran and found errors or missed the gate | Must not merge per policy |
| Skipped | Step did not run due to conditions or dependencies | Valid only if the step genuinely does not apply |
| Cancelled | Step cancelled before producing a result | No completion evidence |
| Pending | Waiting for execution or asynchronous results | Must not be treated as pass |
| Timed out | Wait budget expired without a result | Unverified |
| Error/Unknown | Result unreadable or unclassifiable | Indeterminate state |
| Not applicable | Step does not apply per defined policy | Requires explicit reason and conditions |

Never fold Skipped, Cancelled, Pending, or Unknown into Passed. A job exiting 0 only proves the process ended with a success exit code under its own conventions; it does not prove every expected check ran.

Use clear aggregate statuses:

- PASS: all required checks yielded passing results.
- FAIL: at least one required check failed.
- INCOMPLETE: missing required results or an off-policy skipped step.
- ERROR: unable to verify due to infrastructure or integration failure.

If the platform supports only pass/fail, map Pending/Unknown/invalid Skipped to a blocking or waiting state per policy; never automatically turn them into pass.

## 3. Defining Fail-Open and Fail-Closed

**Fail-open** means permitting an action to proceed when a check fails or yields no result. **Fail-closed** means denying sensitive decisions until valid sufficient evidence exists.

In quality gates, fail-open arises when the scanner cannot reach the server yet the job stays green; the API returns no gate result and the wrapper defaults to true; missing artifacts skip import quietly; or required jobs skip undetected by aggregation.

Fail-closed suits mandatory pre-merge or pre-release checks: if verification is impossible, do not treat it as passed. However, fail-closed does not mean every optional job must block every pipeline. A job meant strictly for release branches can be marked Not applicable on routine pull requests. Non-applicability conditions must be predefined, verifiable, and auditable.

| Check type | Typical suitable policy |
|---|---|
| Required PR quality gate | Fail-closed |
| Mandatory security check | Fail-closed |
| Mandatory coverage report | Fail-closed if missing or wrong |
| Optional trend dashboard | May fail-open yet must report errors |
| Job running only on release tags | Not applicable on other branches per explicit conditions |
| Telemetry excluded from merge decisions | May continue yet must log errors |

## 4. Tracing Status Flow from Command to Merge Decision

When a pipeline reports a false pass, trace every layer:

~~~mermaid
flowchart TD
    A[Source commit] --> B[CI trigger and job conditions]
    B --> C[Shell/script command]
    C --> D[Scanner or test process]
    D --> E[Report/artifact]
    E --> F[Server analysis and quality gate]
    F --> G[CI status mapping]
    G --> H[Required check / branch protection]
    H --> I[Merge decision]
    C --> J[Exit code]
    D --> K[Task status]
    E --> L[Artifact validation]
    F --> M[Gate status]
    J --> G
    K --> G
    L --> G
    M --> G
~~~

Every layer can drop information: triggers/job conditions can skip jobs; shells can mask exit codes; scanners can submit successfully while analysis fails later; reports can go uncreated or unimported; API integrations can map strange states to success; branch protection can require the wrong check.

An effective investigation pinpoints the first layer that distorted status and resolves the root cause there.

## 5. Checking Jobs Skipped by Conditions

Jobs can skip intentionally or unexpectedly. Common causes:

- Branch/tag condition mismatch.
- Missing environment variable or input parameter.
- Path filter failed to recognize changed files.
- Job depended on an upstream job whose status condition was unmet.
- Workflow misused always, success, failure, or custom conditions.
- A job declared optional was treated as mandatory evidence.

For each required check, document:

1. Which trigger must run the check?
2. Which branches, events, and paths fall in scope?
3. What are valid skip conditions?
4. Who decides Not applicable?
5. When a dependency skips or fails, what does the aggregate job do?
6. Are logs explaining why the job did not run?

Example: dependency scanning only needs to run when dependency manifests change. If a PR leaves manifests untouched, the job may be Not applicable. But if a broken path filter overlooks lockfile changes, the job must not be deemed Not applicable.

If a check did not run, the pipeline collected no evidence from it. Skip only when policy confirms the check does not apply to the current commit. Distinguish policy-based skips from condition bugs or system errors.

## 6. Checking Dependencies Between Jobs

An aggregate job may inspect only jobs that finished while forgetting to check which jobs ought to have existed.

For instance, a pipeline has build, unit tests, static analysis, coverage import, and quality gate. If static analysis skips, quality gate may still run over an incomplete set of results. An expression like "every job that ran succeeded" is insufficient; verify "every mandatory job holds a valid status."

Create an expected-check manifest or list of required checks by event/branch. The aggregate job compares expected set against actual set:

~~~text
expected = checks_required_for(event, branch, changed_scope)
actual   = checks_reported_by_pipeline

missing = expected - actual

if missing is not empty:
    result = INCOMPLETE
else if any required check is FAILED:
    result = FAIL
else if any required check is PENDING or UNKNOWN:
    result = INCOMPLETE
else if all required checks are PASSED or policy-approved N/A:
    result = PASS
~~~

This is conceptual logic. Real configurations must fetch statuses from the CI provider and quality platform using supported APIs or dependency semantics.

## 7. Exit Codes Are the Contract Between Command and Pipeline

Most CI runners rely on exit codes to tell whether commands succeeded or failed. If a script masks or alters exit codes, the job reports falsely.

Standard convention: 0 means success; non-zero means failure or error condition. Yet wrapper scripts can return 0 even after child commands exited non-zero. Check both the original command's exit code and the wrapper's final exit code.

Faulty example:

~~~bash
scanner-cli analyze
echo "Analysis submitted"
exit 0
~~~

If scanner-cli fails yet the script reaches exit 0, CI sees the job succeed. The script must stop or propagate the error code:

~~~bash
scanner-cli analyze
status=$?
if [ "$status" -ne 0 ]; then
  echo "Scanner failed with exit code $status"
  exit "$status"
fi
~~~

Shell error-checking modes can be enabled, yet you must still understand shell and pipeline exceptions; never add one setting and assume every failure gets caught.

## 8. Bash: Errors in Pipelines and Command Lists

In Bash, several constructs can discard desired exit codes.

### 8.1. Pipelines Return Only the Last Command's Status Without pipefail

Example:

~~~bash
scanner-cli analyze | tee scanner.log
~~~

By default, pipeline status reflects only the final command, tee. If the scanner fails yet tee writes the log successfully, the pipeline can return 0.

Enable pipefail so the pipeline fails if any command in the pipeline fails:

~~~bash
set -o pipefail
scanner-cli analyze | tee scanner.log
~~~

You can pair set -e with pipefail, keeping in mind that set -e has exceptions inside if, while, &&, ||, functions, and subshells. Check exit codes explicitly at critical points.

### 8.2. `|| true` Masks Failures

Example:

~~~bash
scanner-cli analyze || true
~~~

This construct deliberately converts failure to success. Use it only when failures genuinely do not affect decisions and are handled explicitly, such as optional telemetry collection. Never use it for required analysis, tests, or quality gates.

If temporary failures must be tolerated, record the outcome separately and let the aggregate job apply policy; never erase traces by forcing exit code 0.

### 8.3. Background Commands

If a script launches the scanner with an ampersand and exits without waiting, the job can finish before the scanner completes.

~~~bash
scanner-cli analyze &
echo "Done"
~~~

Jobs must hold the process handle, wait for completion, and check the process exit code. For server-side asynchronous analyses, wait for the task/gate result after submission completes as well.

## 9. PowerShell: Distinguishing Cmdlet Errors from Native Processes

On Windows runners, scripts may use PowerShell. Two statuses are often confused:

- `$?` reflects the success status of the most recent PowerShell statement.
- `$LASTEXITCODE` holds the exit code of the most recent native executable.

For example, after invoking a scanner CLI, capture LASTEXITCODE immediately before executing another native command:

~~~powershell
& .\scanner-cli.exe analyze
$scannerExitCode = $LASTEXITCODE

if ($scannerExitCode -ne 0) {
    throw "Scanner failed with exit code $scannerExitCode"
}
~~~

`$ErrorActionPreference = 'Stop'` turns certain non-terminating cmdlet errors into terminating errors, yet does not replace checking native process exit codes.

Never check PowerShell status after a Write-Host or Write-Output command and conclude the scanner succeeded; logging commands succeed even when the prior process failed.

## 10. Swallowed Exceptions in Scripts or Applications

Errors can be masked at the application layer before ever reaching CI.

Java example:

~~~java
try {
    runQualityAnalysis();
} catch (Exception ex) {
    logger.warn("Analysis failed", ex);
    // Does not propagate error to caller
}
return 0;
~~~

If the caller receives a success result, the pipeline can pass despite analysis failing. Propagate exceptions to the orchestrator or return an explicit failure result:

~~~java
try {
    runQualityAnalysis();
} catch (Exception ex) {
    logger.error("Required analysis failed", ex);
    throw new IllegalStateException("Required analysis failed", ex);
}
~~~

For optional steps, exceptions can be handled provided they return NOT_APPLICABLE or WARNING per contract; never masquerade as PASSED.

### 10.1. Promises/Futures and Callbacks

In JavaScript/TypeScript, a rejected promise may go unawaited or be caught and ignored. If the pipeline awaits only launch without awaiting promise completion, failures may not affect exit status.

~~~javascript
await runScanner()
  .catch(error => {
    logger.error(error);
    // Error swallowed if not rethrown or returned as failure state
  });
~~~

For required checks, rethrow or return a status object that callers must inspect. Never let a callback log an error and return success.

## 11. continue-on-error and allow-failure

Some CI providers allow jobs to fail while continuing the workflow. This is useful for experimental or advisory checks, yet dangerous for required gates.

Classify checks:

- Advisory check: may not block merging, yet status and errors must remain visible.
- Required check: failures must fail the gate.
- Experimental check: trial results only, never counted as passing evidence.
- Optional check: runs only under defined conditions and reports Not applicable when unneeded.

Never use allow-failure for required security/quality checks. If you need to continue gathering other reports after a job fails, the aggregate job must still receive and preserve that job's failure status.

## 12. An `always` Condition Does Not Mean Success

Some workflows use conditions to run cleanup or aggregation steps even when prior steps failed. This is useful behavior, yet an "always run" condition does not validate prior steps passed.

Logic example:

~~~text
run cleanup even if earlier step failed
run summary even if earlier step failed
~~~

The summary job must read the true statuses of required jobs. Never check solely whether the summary command itself ran cleanly.

Likewise, an always-run job can execute after cancellation or failure; inspect input statuses before emitting a final conclusion.

## 13. Successful Scanner Submission Does Not Mean Analysis Passed

Many scanners send data to a server and receive a task ID. The submit command can exit 0 while the server is still analyzing.

A status chain might be:

1. Scanner starts and collects data.
2. Scanner uploads report.
3. Server receives task and returns task ID.
4. Server processes analysis.
5. Quality gate is computed.
6. Integration reads gate status.
7. CI check is updated.

If the pipeline stops at step 3 and treats submission success as a passed quality gate, that is a false pass.

Wait for task completion and read the final gate status. Distinguish submit failed, submit accepted/pending, analysis completed, analysis failed, quality gate passed, quality gate failed, and gate status unavailable. Only Quality gate passed constitutes passing proof for a required quality gate.

## 14. Polling, Timeouts, and API Errors

When awaiting asynchronous results, polling must handle states explicitly.

A safe polling loop must:

- Record task ID and commit SHA.
- Poll the exact task of the current run.
- Use backoff or sensible wait intervals.
- Enforce an overall timeout.
- Distinguish in-progress states from API errors.
- Validate returned schemas/fields.
- Never default null values or unfamiliar statuses to pass.
- On timeout, return Pending/Unknown or fail per policy.

Pseudocode:

~~~text
task = submit_analysis(input)

if submit failed:
    return ERROR

deadline = now + allowed_wait

while now < deadline:
    response = get_task(task.id)

    if response is invalid:
        return ERROR

    if response.status == "PENDING":
        wait_with_backoff()
        continue

    if response.status == "FAILED":
        return FAIL

    if response.status == "COMPLETED":
        gate = get_quality_gate(task.id)

        if gate.status == "PASSED":
            return PASS
        if gate.status == "FAILED":
            return FAIL
        return INCOMPLETE

return INCOMPLETE
~~~

Never write logic like "if not FAILED then PASS." Only an explicit pass status may pass.

## 15. Checking Missing, Stale, or Mismatched Artifacts

A step can be bypassed without process errors if scripts do not verify inputs/outputs.

Examples: test report ungenerated yet upload exits cleanly; coverage file missing and scanner ignores the property; scan job downloads an old run's artifact; report empty or missing modules without parser errors; binary and source belong to two different commits; artifact download fails yet script uses a stale workspace file.

For each mandatory artifact, verify:

1. Producer job ran and passed.
2. Artifact belongs to the current run ID and commit SHA.
3. File exists with reasonable size.
4. Digest matches trusted manifest if present.
5. Format parses cleanly.
6. Expected scope/modules are complete.
7. Timestamps and provenance align.
8. Consumer actually reads the newly downloaded artifact rather than a stale workspace file.

If an artifact is missing, never interpret it as "no findings" or "coverage not applicable" unless policy explicitly states so.

## 16. Status Mapping Between Scanner, CI, and Pull Request

Three status layers may exist: scanner task status, quality gate status, and CI provider check/status.

A buggy integration can map PENDING, ERROR, or UNKNOWN to success. It can also publish statuses to an older commit while the PR already has a newer commit.

Verify:

- Check attaches to the exact repository, PR, and head SHA.
- Check context/name matches the required check in branch protection.
- Check updates only after analysis completes.
- Gate failures map to check failures.
- API or permission errors are never mapped to success.
- Stale statuses from prior runs cannot satisfy the current commit.
- Duplicate-named checks from untrusted workflows cannot satisfy required conditions.

Do not look only at the PR summary status. Open check details to verify run ID, commit SHA, job URL, task ID, and update timestamp.

## 17. Branch Protection and Required Checks

Branch protection protects only the checks it explicitly requires. Misconfiguration can let the main pipeline run while merging is allowed based on a different check.

Inspect required check names/contexts; whether checks are required across all protected branches/PRs; whether another workflow publishes the same check name; whether checks get skipped by path filters/event conditions; branch protection bypass permissions; merge queue rules; and whether required checks re-evaluate when head SHA changes.

If a check is not created, branch protection may show missing status or behave differently per provider/config. Test policy behavior under skipped, failed, pending, and missing-check scenarios.

## 18. Retries Must Not Turn Failures into Passes

Retries suit transient errors such as network timeouts or temporarily unavailable registries. Yet retries must be bounded and retain failure history.

- Retry only errors classified as transient.
- Never retry infinitely.
- Log attempt numbers and per-attempt errors.
- After max attempts, return fail/incomplete.
- Never ignore the final result just because one retry succeeded if output was not verified.
- Never reuse artifacts from another attempt if commit/inputs differ.
- Ensure retries do not cause side effects or confusing duplicate analysis submissions.

If the first analysis submission succeeded yet polling failed, query the old task ID before resubmitting. Repeated submissions spawn multiple analyses and make CI read the wrong task.

## 19. Timeouts and Cancellation

A timeout means no result arrived within the time budget; it means neither pass nor fail for the quality gate. Causes include hung runners, overloaded servers, slow APIs, or disconnected scanners.

Record whether timeout hit the command, upload, server processing, or gate polling; whether the server received the task ID; whether the process was killed; whether artifacts were created and saved; whether polling the existing task can resume; and whether PR checks should stay pending or fail per policy.

Cancellation must also be distinguished. A user cancelling a pipeline does not prove checks passed. If cancellation occurs on a required check, merge decisions must treat the result as incomplete.

## 20. Investigation Process for False-Pass Incidents

When discovering a PR merged or a release shipped while a required check never ran or failed, proceed in order:

1. Record PR, commit SHA, pipeline run, release, and timestamp.
2. Determine which checks policy required at that time.
3. Compare expected checks against actual jobs.
4. Identify whether the job was skipped, cancelled, failed, pending, or never created.
5. Check original command and wrapper exit codes.
6. Read logs for exceptions, warnings, retries, and API responses.
7. Inspect reports/artifacts, run ID, commit SHA, and digests.
8. Check final server-side task status and quality gate.
9. Inspect status mapping and branch protection.
10. Pinpoint the first layer that dropped the error state.
11. Assess other PRs/releases potentially affected.
12. Apply containment and save evidence before fixing.

Do not merely patch the workflow and close the incident. Determine whether false passes affected any other commits or releases in the same window.

## 21. Collecting Evidence and Preserving Audit Trails

Useful evidence includes full CI workflow/job logs; process and wrapper exit codes; job conditions and skip reasons; relevant environment variables stripped of secrets; scanner task ID, analysis ID, and gate response; commit SHA, PR ID, run ID; artifact manifest, digest, and producer identity; check status events and timestamps; branch protection config snapshot; and retry/timeout/cancellation history.

Never alter original logs or delete failed runs. When rerunning, create a new run and link it to the original run. Never put tokens, secrets, or sensitive production data into investigation tickets.

## 22. Reproducing Failures via Fault Injection

Once a hypothesis is formed, reproduce it in a test branch or sandbox environment.

Actively simulate scenarios:

- Scanner command returns non-zero exit code.
- Report file deleted before import step.
- API returns 500, 401, or response missing status field.
- Analysis stays Pending past timeout.
- Gate returns Failed.
- Required job skipped.
- Artifact digest mismatch.
- Script raises an exception.
- An early command in a pipeline fails while the final command succeeds.
- PR head SHA updates while an older analysis is still running.

Define expected outcomes beforehand: pipelines must not pass if required evidence is missing or errored. For valid Not applicable checks, the system must log reasons and policy predicates.

Run fault injection in test environments using safe artifacts/test data. Never intentionally break production pipelines protecting real releases.

## 23. Fixing: Propagating Failure States End to End

A reliable design preserves status from command to final decision.

- Commands return accurate exit codes.
- Wrappers do not swallow exceptions.
- Jobs record clear statuses.
- Artifact producers fail if outputs are missing.
- Consumers validate artifacts and metadata.
- Scanner tasks are awaited to terminal state.
- Quality gates pass only on explicit server pass.
- Summary jobs verify all expected required checks.
- CI checks bind to the exact head SHA.
- Branch protection requires the right check.

Avoid defaulting to success when responses omit fields or contain unknown statuses. Use enums/allowlists for valid states; unfamiliar or unknown values must become Unknown and follow policy.

## 24. Shell Patterns for Explicit Exit Code Handling

Bash example:

~~~bash
set -o pipefail

if ! scanner-cli analyze 2>&1 | tee scanner.log; then
  echo "Required static analysis failed"
  exit 1
fi

if [ ! -s reports/coverage.xml ]; then
  echo "Required coverage report is missing or empty"
  exit 1
fi

scanner-cli wait-for-quality-gate
gate_exit=$?

if [ "$gate_exit" -ne 0 ]; then
  echo "Quality gate did not pass"
  exit "$gate_exit"
fi
~~~

This is conceptual. Confirm the CLI returns appropriate exit codes for both analysis task and quality gate; some tools require dedicated commands/APIs to wait for the gate. Adjust report paths and commands per project.

PowerShell example:

~~~powershell
& .\scanner-cli.exe analyze
$analysisCode = $LASTEXITCODE

if ($analysisCode -ne 0) {
    throw "Analysis failed: exit code $analysisCode"
}

$report = "reports/coverage.xml"
if (-not (Test-Path -LiteralPath $report) -or
    (Get-Item -LiteralPath $report).Length -eq 0) {
    throw "Required coverage report is missing or empty"
}

& .\scanner-cli.exe wait-for-quality-gate
$gateCode = $LASTEXITCODE

if ($gateCode -ne 0) {
    throw "Quality gate failed or could not be verified: $gateCode"
}
~~~

Never use `$?` after a logging command in place of an executable's `$LASTEXITCODE`. Check exit codes immediately after each native command.

## 25. Required-Check Aggregation Pattern

An aggregation step needs an explicit expected set rather than merely counting successful jobs.

~~~json
{
  "requiredChecks": [
    "compile",
    "unit-tests",
    "static-analysis",
    "coverage-import",
    "quality-gate"
  ],
  "checks": {
    "compile": "PASSED",
    "unit-tests": "PASSED",
    "static-analysis": "PASSED",
    "coverage-import": "SKIPPED",
    "quality-gate": "PASSED"
  }
}
~~~

In this example, coverage-import is required yet skipped. The aggregate result must be INCOMPLETE or FAIL per policy, even though other jobs passed.

If coverage does not apply to a project type, determine Not applicable using a verifiable policy—e.g., the project has no sources in that language. Never let a job declare itself Not applicable solely because it could not find a report.

## 26. Improving Logging and Observability

Logs must help distinguish command failures, integration errors, and valid states.

Every stage should log stage/job name and required/optional flag; trigger, branch, event, and commit SHA; start/end times, duration, and attempt number; command/tool versions; original process exit code; task/analysis ID; artifact path, size, digest, and producer run; raw and mapped gate status; skip or Not applicable reason; error category and correlation ID.

Never log secrets, access tokens, or sensitive data. If logs may be shared with external contributors, restrict absolute paths and environment dumps.

Dashboards should alert when required jobs skip, gate results go missing, Unknown rates rise, or check statuses fail to update on schedule.

## 27. Preventing Recurrence with Pipeline Regression Tests

After fixing, add automated tests so bugs do not return.

- Required job skipped → summary does not pass.
- Required command returns non-zero → job fails.
- Shell pipeline with early failure and late success → still fails.
- Wrapper exceptions propagate.
- Missing/empty/wrong-commit reports rejected.
- Pending scanner tasks never map to pass.
- Failed gates and API Unknown never map to pass.
- Old commit checks do not satisfy current PR head.
- Valid optional Not applicable checks do not block pipelines.
- Cancelled/Timed-out required checks yield incomplete/fail.

Use mock APIs, test scripts, and pipeline sandboxes. Tests must verify runtime status-mapping behavior under real errors, not merely YAML syntax.

## 28. Governance of Exceptions and Overrides

Sometimes teams must advance a pipeline while an auxiliary system is disrupted. Overrides are permitted only when allowed by policy and must remain transparent.

An exception record requires the affected required check; incident reason and evidence; risk owner and approver; permitted commit/release scope; compensating controls; expiration timestamp; tasks needed to restore the check; audit record and final decision.

Never turn an override into permanent continue-on-error. Never apply a repo-wide exemption when risk concerns only one project or release. Once expired, the pipeline must revert to normal policy.

## 29. Metrics to Track Pipeline Reliability

| Metric | Meaning |
|---|---|
| Required-check skip rate | Percentage of required checks skipped |
| Unknown/pending rate | Percentage lacking a valid terminal status |
| False-pass incidents | Times pipelines reported pass while required evidence was missing/failed |
| Exit-code mismatch | Times processes failed yet wrappers/jobs reported success |
| Artifact validation failure | Rate of missing, digest-mismatched, or wrong-commit artifacts |
| Gate polling timeout | Rate of failing to retrieve gate results within budget |
| Override rate | Frequency of exception usage |
| Stale-check rate | Checks not belonging to the current head SHA |
| Mean time to detect | Time to detect false passes |
| Mean time to contain | Time to stop additional affected merges/releases |

Do not optimize merely by reducing job failure counts. The goal is cutting indeterminate states and false passes while keeping false blocks manageable.

## 30. Investigation Example: Scanner Errors Yet PR Turns Green

Suppose a PR edits Java code. Scanner CLI uploads analysis, yet the server returns an authentication error when reading the quality gate. The script logs a warning and exits 0. The PR check publishes success.

Investigation:

1. Record PR head SHA and run ID.
2. Open job logs; confirm scanner submit and gate retrieval are separate steps.
3. Check task ID; task has no valid gate result yet.
4. Inspect API response: authentication error, not Passed.
5. Inspect wrapper: exception was caught for logging without rethrowing.
6. Check branch protection: required check depends solely on the wrapper job.
7. Identify other PRs using the same wrapper during the affected window.
8. Temporarily block merges or require analysis reruns for affected commits.
9. Fix wrapper so Unknown/API errors return a blocking status.
10. Add mock tests for 401, timeout, Pending, and gate Failed.
11. Deploy and confirm one truly passing PR and one simulated-error PR classify accurately.
12. Document incident, affected commits, and verification evidence.

The root cause was not a scanner rule. It was status handling in the integration between scanner server and CI.

## 31. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating skipped as passed | Unexecuted check turns PR green | Expected-check manifest and Not applicable policy |
| Using `|| true` for required scans | Masks exit codes | Propagate errors to callers |
| Checking only that job finished | Unknown whether job passed or failed | Inspect explicit conclusion/status |
| Shell pipelines lacking pipefail | Early command failures masked by tee | Enable pipefail and check exit codes |
| Checking only `$?` after log commands in PowerShell | Loses native process exit code | Save `$LASTEXITCODE` immediately |
| Catching exceptions and continuing | Errors never reach CI | Rethrow or return failure status |
| continue-on-error on required checks | Workflow stays green despite failed checks | Restrict to advisory checks |
| Treating analysis submission as pass | Server has not computed gate yet | Poll task and final gate |
| Mapping API Unknown to success | Passes with zero evidence | Fail-closed on unknown statuses |
| Ignoring missing reports in scanner | Incomplete coverage/analysis | Validate artifacts before import |
| Reusing artifacts from prior runs | Evidence belongs to wrong commit | Bind run ID, SHA, and digest |
| Wrong required check name/context | Branch protection fails to guard properly | Check check identity and head SHA |
| Infinite retries or duplicate submissions | Wastes resources, reads wrong task | Bound retries and retain task ID |
| Fixing workflow without adding regression tests | Bug can recur | Test fault injection and status mapping |

## 32. Checklist for Diagnosing and Preventing False Passes

### Job Conditions and Statuses

- [ ] Required checks list defined per event/branch/scope.
- [ ] Every required check has a valid terminal status.
- [ ] Skipped accepted only when policy confirms Not applicable.
- [ ] Pending, Cancelled, Timed out, and Unknown never treated as pass.
- [ ] Inter-job dependencies handle skipped/failed properly.

### Commands and Scripts

- [ ] Original command exit codes preserved.
- [ ] Shell pipelines handle errors from every command properly.
- [ ] No `|| true` used on required checks.
- [ ] PowerShell checks `$LASTEXITCODE` immediately after native commands.
- [ ] Exceptions not caught and swallowed.
- [ ] Background processes awaited and checked for outcome.

### Scanner, Reports, and Gates

- [ ] Analysis submission distinguished from analysis completed.
- [ ] Task ID bound to exact commit and run.
- [ ] Pipeline awaits final quality gate.
- [ ] API errors/unknown/missing fields never mapped to pass.
- [ ] Required reports exist, parse cleanly, and belong to exact commit.
- [ ] Artifact digests/provenance verified when required by policy.

### PR Protection and Verification

- [ ] Branch protection requires exact check context.
- [ ] Check published to exact PR head SHA.
- [ ] Stale checks cannot satisfy merge requirements.
- [ ] Fault-injection tests exist for skip, exit code, API error, and timeout.
- [ ] Traceable logs/audits retained.
- [ ] Overrides have owners, reasons, expirations, and audits.

## 33. Long-Term Operating Principles

A trustworthy quality gate reflects collected evidence, not merely that a process exited. Keep Passed, Failed, Skipped, Not applicable, Pending, Cancelled, Timed out, and Unknown distinct; define required checks explicitly by event type and change scope.

When investigating false passes, trace status through job conditions, command exit codes, exception handling, artifacts, scanner tasks, quality gates, and branch protection. Fix the first layer that drops state, then add fault-injection tests proving the failure is blocked. Track skip rates, Unknown rates, stale checks, and false-pass incidents to spot operational drift.

Fail closed on critical merge/release decisions when mandatory evidence is absent. Optional steps can still be skipped under clear, justified, auditable policies. Maintaining this distinction keeps pipelines flexible without falsely reporting passes.

## 34. Conclusion

A gate passing due to a skipped step or swallowed failure is an integrity incident in check status reporting. One green job does not prove the quality gate passed; confirm every required check executed, artifacts match the commit, scanner tasks finished, and the quality gate returned an explicit Passed status.

Control skip conditions, job dependencies, shell exit codes, exception handling, continue-on-error, asynchronous polling, and status mapping. When reports are missing, APIs error, tasks stay pending, or states are unknown, never infer a pass. Combine traceable logs, fault-injection tests, accurately targeted branch protection, and audited override workflows to prevent false passes from recurring.