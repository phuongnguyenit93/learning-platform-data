# Prevent Suppressing Check Failures While Returning Success Status

In `DEVSECOPS_PIPELINE_SECURITY`, a pipeline's success status must prove that every mandatory check ran and satisfied policy. A workflow can show green even when a scanner fails, tests are skipped, or reports are not produced if scripts swallow exit codes, steps are configured to allow errors, job conditions mis-evaluate, or result aggregators check only partial data. This is a fail-open flaw: the system continues acting as if safety evidence exists when in reality it does not.

The goal of secure configuration is to **accurately propagate failure states from check steps to security gates and release actions**. For mandatory checks, only policy-compliant results may open the path to privileged jobs. Failures, operational errors, cancellations, timeouts, skipped runs, or missing reports must retain distinct statuses and be handled explicitly. Never convert these states into success merely to let a pipeline continue.

## 1. Distinguish check results from pipeline status

A check step can produce multiple outcome types. Distinguish the business/security result of a scanner/test from the execution status of a job and the overall workflow status.

| Status | Meaning | Handling for mandatory gates |
|---|---|---|
| `PASS` | Check ran completely and met policy | May count as passing if report and result source are valid. |
| `FAIL` | Check detected violations or tests failed | Block merge/publish/deploy per policy; proceed only with a valid exception. |
| `ERROR` | Scanner, runner, helper service, or parser encountered an error | Do not treat as pass; bounded retry or block for investigation. |
| `TIMEOUT` | Check did not finish within allowed time | Do not treat as pass; record timeout and handle per policy. |
| `CANCELLED` | Work was canceled by user, orchestrator, or system | Do not treat as pass if gate lacks complete results. |
| `SKIPPED` | Step was not scheduled or conditions prevented execution | Valid only when policy explicitly defines non-applicability; if mandatory, block. |
| `MISSING` | Required result or report is absent | Do not treat as zero findings; treat as missing evidence. |
| `UNKNOWN` | Reliable status cannot be determined | Block privileged actions or require controlled exception handling. |

Do not collapse all statuses into binary `success/failure` too early. Distinct categorization helps pinpoint root causes and prevents confusing "scanner did not run" with "scanner ran and found no issues." Only after verifying completeness, provenance, and policy compliance of results should a gate render its final decision.

## 2. Paths through which errors get swallowed

Errors can be masked across multiple layers: shell commands, wrapper scripts, step runners, job dependencies, workflow conditions, report aggregators, or status checks sent to source control systems.

| Configuration pattern | How errors are masked | Control approach |
|---|---|---|
| `scanner || true` | Regardless of scanner exit code, the overall command can return success. | Never force exit code to 0; record error and let the gate decide. |
| `continue-on-error` / `allow_failure` | Runner lets the job proceed and may mark the step/job non-blocking for the workflow. | Use strictly for non-mandatory steps; dedicated gates must read actual results and block privileged actions. |
| `exit 0` in error branch | Script exits successfully despite upstream step failure. | Return non-zero exit codes on errors; return 0 only after verifying passing outcomes. |
| Shell pipeline not checking full chain | `scan-command | tee report.log` may reflect `tee`'s exit code rather than the scanner's unless shell mode is set appropriately. | Use `pipefail` where supported by the shell and inspect the primary command's exit code. |
| `always` or `finally` conditions | Cleanup or reporting job runs post-failure yet inadvertently marks overall status successful. | Separate cleanup from gate decisions; store original status and cleanup outcome separately. |
| Overly broad job conditions | Publish job runs despite skipped, canceled, or reportless scans. | Publish conditions must require valid `PASS` results from every mandatory gate. |
| Incomplete report aggregation | Aggregator counts findings without verifying report file existence, run match, and completeness. | Verify schema, origin, commit/run ID, timestamp, scope, and completion status. |
| Misconfigured retries | After repeated failures, wrapper uses stale results or returns success to keep pipelines green. | Bounded retries; when exhausted without valid results, return `ERROR` or `TIMEOUT`. |

### Shell errors and exit codes

Exit codes are vital signals, yet remain meaningful only when propagated accurately through every layer. For instance, in Bash-compatible shells, `set -e` can halt on certain command failures, though it is not a complete guarantee on its own. Its behavior has exceptions in conditional expressions, command lists, functions, command substitutions, and certain pipeline contexts. Therefore, security scripts must inspect exit codes at critical points using explicit control flow.

The example below illustrates preserving scanner failures while saving output. Syntax applies to Bash; other shells require equivalent mechanisms tested independently.

```bash
set -o pipefail

if scanner --format json | tee scanner-report.json; then
  echo "Scanner completed"
else
  scan_status=$?
  echo "Scanner failed with status ${scan_status}" >&2
  exit "${scan_status}"
fi
```

If a scanner returns a non-zero exit code when findings are detected, scripts must preserve that semantics for policy gate evaluation. When a scanner uses one exit code for "findings present" and another for "execution error," consult documentation and map codes explicitly rather than treating all non-zero codes identically. Translating results to JSON or internal status must preserve the distinction between `FAIL` and `ERROR`.

### `continue-on-error` and non-blocking steps

Some steps may legitimately be non-blocking, such as generating supplemental reports or running experimental checks not yet enforced as mandatory gates. However, applying error-allowance flags to mandatory scanners lets pipelines report success despite scanner failure. Document whether each step is mandatory or informational, who approved that classification, and which jobs may consume the result.

Never allow publish jobs to infer that "verify job finished" equals "all checks passed." Publish jobs must consume a structured gate decision bound to the exact commit, workflow run, and artifact digest.

## 3. Fail-closed for privileged actions

Fail-closed means that whenever the system cannot verify a mandatory condition, the protected action does not execute. For pipelines, publishing, release signing, or deployment must be blocked if scan/test results are missing, reports are invalid, scanners fail, or policies cannot be loaded.

This does not mean auxiliary steps must stop immediately. Pipelines may still collect logs, send notifications, or clean up after failure. Yet those steps must never overwrite gate statuses or mislead release jobs into assuming checks passed.

| Scenario | Handling action | Publish/deploy action |
|---|---|---|
| Scanner runs with zero policy violations | Record `PASS` with valid report | May proceed if other gates also pass. |
| Scanner detects violations exceeding threshold | Record `FAIL`, store findings and policy version | Block; only approved exceptions may proceed. |
| Scanner fails to start or errors | Record `ERROR`; bounded retry if appropriate | Block until valid results are obtained. |
| Scanner times out or is canceled | Record `TIMEOUT`/`CANCELLED` | Block; never reuse stale reports as current results. |
| Report missing, invalid schema, or wrong run ID | Record `MISSING`/`UNKNOWN` | Block and require regenerating the report. |
| Policy service unreachable | Record policy evaluation error | Block privileged actions until policy can be evaluated. |
| Gate not applicable per defined rules | Record `SKIPPED` and non-applicability reason/condition | Proceed only if policy confirms this case is non-mandatory. |

Some systems permit fail-open under extraordinary circumstances to sustain operations. Such exceptions must be decided outside the failing job, with an accountable owner, scope, expiration, compensating controls, and audit record. Never let scripts automatically switch to fail-open upon encountering errors.

## 4. Validating reports: file existence is insufficient; accuracy and completeness are required

A scanner can exit 0 yet fail to emit a report due to misconfiguration, running against an empty scope, or terminating prematurely. Conversely, a stale report from an earlier run can persist and be mistaken for a fresh result. Gates must therefore verify both command status and report validity.

Minimum checks:

- Report exists at the expected path and has a plausible size; an empty file must never default to clean.
- Format and schema match the version supported by the aggregator.
- Metadata matches repository, commit SHA, workflow/run ID, scanner identity, and current timestamp.
- Scan scope is accurate: intended directories, images, dependency manifests, or artifacts were included.
- Report includes a field indicating complete scan execution, neither truncated nor marked partial.
- Processed item counts or coverage metrics meet minimum thresholds when provided by the scanner.
- No suppressed parse errors, database download errors, authentication errors, or source-access errors.
- Report originates from the outputs of the exact job/run and is protected against substitution by other jobs.

If a scanner does not emit sufficient metadata, a trusted wrapper can generate a result manifest capturing run ID, commit, input digest, scanner version, arguments, and exit code. Manifests must be generated only after verifying scanner completion; never emit `PASS` merely because the wrapper process exited.

## 5. Job conditions and cleanup steps

Workflow conditions can inadvertently hide failures. For instance, configuring a cleanup job to always run after failures makes sense, yet if the workflow uses the cleanup job's status to gate publishing, the initial failure can be bypassed. Separate three distinct roles: checking, gate decision, and cleanup.

```mermaid
flowchart TD
    Run[Run scanners and tests] --> Result{Results complete and valid?}
    Result -->|No| Error[ERROR / TIMEOUT / MISSING]
    Result -->|Yes| Policy{Passes policy?}
    Policy -->|No| Fail[FAIL]
    Policy -->|Yes| Pass[PASS]
    Error --> Cleanup[Cleanup and preserve logs]
    Fail --> Cleanup
    Pass --> Cleanup
    Pass --> Release[Allow publish/deploy if other gates pass]
    Error --> Block[Block privileged actions]
    Fail --> Block
    Cleanup -.-> Audit[Audit original status and cleanup]
    Release -.-> Audit
    Block -.-> Audit
```

Cleanup can run under always-execute conditions to wipe workspaces, reclaim temporary resources, or archive logs. However, final workflow status must preserve the original gate result. If cleanup also fails, record the cleanup error separately; never use cleanup failures to erase scanner failure traces, and never use cleanup success to turn a failed gate into a pass.

Publish conditions should reference verified gate outcomes directly. Do not rely solely on broad conditions like "all jobs finished" or "workflow not canceled." With multiple gates, require all mandatory gates to hold `PASS` status or an active exception granted through an independent workflow.

## 6. Retries and handling transient errors

Retries can help when scanners depend on external services or hit transient network issues. Yet retries must never become a way to turn errors into successes.

A sound retry policy should:

1. Define retryable error classes, such as transient connection errors or rate limits.
2. Cap attempt counts and total elapsed time; apply appropriate backoff to avoid overloading services.
3. Ensure retry operations are safe and do not create duplicate artifacts or unintended side effects.
4. Record every attempt, exit code, timestamp, and cause.
5. Return `PASS` only when a complete run produces valid results satisfying policy.
6. Upon exhausting attempts without valid results, return `ERROR` or `TIMEOUT` and block privileged actions.

Never substitute cached results or reports from earlier commits/runs for current checks unless policy includes mechanisms proving inputs did not change and results remain valid. For artifact-dependent scans, digests must match exactly; for source-dependent scans, commits and scanner configs must be verified.

## 7. Aggregating multiple gates without losing errors

A pipeline often has many gates: unit tests, integration tests, SAST, dependency scans, secret scans, license policies, image scans, and provenance checks. Aggregators must know which gates are mandatory, which are not applicable, and which have exceptions.

Example result data model:

```json
{
  "subject": {
    "repository": "org/service",
    "commit": "<commit-sha>",
    "run_id": "<workflow-run-id>",
    "artifact_digest": "sha256:<digest>"
  },
  "policy_version": "pipeline-security-v3",
  "gates": [
    {"name": "unit-tests", "required": true, "status": "PASS"},
    {"name": "sast", "required": true, "status": "PASS"},
    {"name": "dependency-scan", "required": true, "status": "ERROR"},
    {"name": "license-review", "required": true, "status": "PASS"}
  ],
  "decision": "BLOCK"
}
```

In this example, unit tests, SAST, and license review pass, yet dependency scan errored. The overall decision must still be `BLOCK` because a mandatory gate lacks a valid outcome. Aggregators must never merely count passing gates or ignore gates reporting zero findings without verifying status.

Aggregation rules should be explicit:

- Every mandatory gate must have a valid outcome.
- `PASS` is valid only when subject, run ID, origin, and policy version match.
- `FAIL`, `ERROR`, `TIMEOUT`, `CANCELLED`, `MISSING`, or `UNKNOWN` on any mandatory gate blocks release.
- `SKIPPED` is accepted only when policy confirms non-applicability and records the reason.
- Exceptions must bind to a specific gate, finding or scope, approver, and expiration.
- Final decisions must bind to commit and artifact digest, not merely workflow name.

## 8. Conceptual configuration example

The YAML below illustrates the concept of separating mandatory gates, cleanup, and publish actions. This is not platform-specific syntax; translate it into real configurations and verify runner semantics.

```yaml
jobs:
  security_scan:
    required: true
    continue_on_error: false
    timeout_minutes: 20
    steps:
      - run: scanner --format json --output scan-report.json
      - run: validate_report --file scan-report.json --require-complete
      - run: evaluate_policy --report scan-report.json

  gate_decision:
    needs: [security_scan, unit_tests, dependency_scan]
    required: true
    decision_rule: all_required_gates_must_pass
    missing_or_error: block

  cleanup:
    needs: [security_scan, gate_decision]
    run_even_if_failed: true
    purpose: cleanup_and_preserve_logs
    may_override_gate_result: false

  publish:
    needs: [gate_decision]
    condition: gate_decision == "PASS"
    permissions:
      package: write
    input: verified_artifact_digest
```

In real implementations, verify that `continue_on_error: false` or equivalent settings genuinely fail the job when scanners error; `validate_report` verifies reports match the run; and publishing cannot run on spoofed outputs or stale states. If the platform permits cleanup jobs to run after failures, ensure cleanup cannot alter gate outcomes.

## 9. Controlled exceptions

Organizations may temporarily accept a finding or a gate unable to run due to service outages. Exceptions must be accountable decisions, not `|| true` or `continue-on-error` lines dropped into workflows.

A valid exception should record:

- Specific exempted gate, finding, or scope.
- Artifact digest, commit, or release to which the exception applies.
- Business justification and residual risk assessment.
- Authorized approver and decision timestamp.
- Compensating controls, such as manual inspection or deployment limits.
- Expiration date and closure criteria.
- Audit evidence and remediation owner.

Check jobs must never grant exceptions to themselves. Exception decisions must originate from an independent system or authorized person, be verified on the publish/deploy job side, and bind to the exact artifact/commit. Once expired, the exception is void; pipelines must rerun gates or block actions.

## 10. Testing detection of swallowed errors

Do not test only passing scanner cases. Construct controlled negative scenarios in test environments to prove pipelines genuinely block when checks fail or lack evidence.

| Test scenario | Expected outcome |
|---|---|
| Scanner returns non-zero exit code | Scan job fails or emits `FAIL`/`ERROR` per convention; publish is blocked. |
| Scanner times out | Status `TIMEOUT`; stale report is not reused; publish is blocked. |
| Scanner fails to emit report file | Gate emits `MISSING`; workflow does not treat as clean. |
| Empty or invalid-schema report | Gate rejects report and logs validation error. |
| Report carries mismatched commit/run ID | Gate rejects due to subject mismatch. |
| Mandatory gate is skipped | Aggregated decision blocks unless policy confirms non-applicability. |
| Step flagged `continue-on-error` encounters error | Failure outcome still reaches gate; publish does not run. |
| Cleanup command succeeds after scanner failure | Gate status remains failed; cleanup logs only cleanup outcome. |
| Retries exhausted | Status is `ERROR`/`TIMEOUT`, never returns success. |
| Required check missing or untrusted source | Merge/publish is blocked. |
| Expired exception | Gate reverts to required status; privileged action blocked without fresh passing results. |

Tests should verify CI display status, repository status checks, and whether publish/deploy jobs are truly blocked. A workflow may show failed while branch-protection status checks still report green due to faulty integrations; verify the entire chain.

## 11. Monitoring and audit evidence

Every gate should produce traceable records linking:

| Field | Meaning |
|---|---|
| Repository and commit SHA | Identifies the checked source code. |
| Workflow/run ID and job ID | Identifies the execution run and producing job. |
| Scanner/test identity and version | Identifies the tool and source generating results. |
| Input/artifact digest | Identifies the exact content checked. |
| Start/end time and status | Distinguishes completion, failure, timeout, cancellation, or not-run. |
| Report URI/digest and schema | Proves report existence, version, and integrity. |
| Policy version and decision | Identifies applied rules and gate conclusion. |
| Exception ID/approver/expiry | Traces waiver decisions if any. |
| Publish/deploy reference | Links gates to artifacts and actual release actions. |

Logs and reports must reside in access-restricted systems. Untrusted jobs must not overwrite gate results; publish jobs must not fabricate `PASS` status without valid evidence sources. Alert whenever gates are skipped, scanners omit reports, error rates spike abnormally, or status checks diverge from actual job states.

## 12. Configuration checklist

- [ ] Every mandatory check has a distinct status and is explicitly defined in policy.
- [ ] Scanner/test exit codes propagate to aggregating jobs without being swallowed.
- [ ] No `|| true`, `exit 0`, `continue-on-error`, or `allow_failure` masks errors on mandatory gates.
- [ ] Shell pipelines check errors of primary commands and chained commands.
- [ ] Timeouts, cancellations, skips, missing reports, and service errors are never treated as passes.
- [ ] Reports are verified for schema, completeness, commit, run ID, input digest, and scanner version.
- [ ] Aggregating gates require all mandatory gates to pass or hold valid exceptions.
- [ ] Cleanup/notification running after failures never overwrites gate status.
- [ ] Retries are bounded; exhausting attempts without valid results blocks privileged actions.
- [ ] Publish/deploy references only verified gate decisions and artifact digests.
- [ ] Exceptions have independent approvers, scopes, justifications, compensating controls, and expirations.
- [ ] Negative tests prove pipelines block on scanner failures, timeouts, or missing reports.
- [ ] Logs trace commit, run ID, scanner, policy, report, exception, and artifact.

Pipelines should report success only when mandatory checks genuinely complete and satisfy policy. Preserving error states, validating reports, and requiring privileged jobs to verify gate decisions prevent technical failures from turning into false safety signals across the entire release process.
