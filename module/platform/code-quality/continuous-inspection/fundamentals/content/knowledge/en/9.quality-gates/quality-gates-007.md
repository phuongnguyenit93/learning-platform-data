# Handling Pending, Passed, Failed, and Analysis Error States

In a continuous code quality inspection workflow, the quality gate helps the team decide whether a change meets agreed-upon quality conditions. After the scanner submits data, the platform may need time to ingest reports, analyze code, aggregate metrics, and evaluate conditions. Therefore, the status of an analysis run can change over time: pending, passed, failed, or analysis error.

Understanding these states accurately is crucial when integrating quality gates into commits, pull requests (PRs), and CI. Treating pending as passed can allow changes to be merged before final results are available. Treating analysis error as failed can cause the team to edit code when the real cause lies in the scanner, reports, or infrastructure. Conversely, ignoring analysis errors can let a PR be accepted without mandatory checks having completed.

## 1. What Does a Quality Gate Evaluate?

A **Quality Gate** is a configured set of conditions used to evaluate the analysis results of a project or change. A gate typically checks a set of metrics and finding groups, such as:

- No new bugs or vulnerabilities exceeding the allowed level.
- Coverage on new code meets the agreed-upon threshold.
- Duplication on new code does not exceed the limit.
- Complexity or maintainability metrics stay within acceptable bounds.
- No remaining new critical findings under the project's rule set.
- Required reports have been supplied and processed successfully, if the platform supports this condition.

The quality gate evaluates data the system has received and processed under the configuration in effect at analysis time. The gate does not by itself prove the entire program is bug-free. Outcomes depend on the quality profile, analyzer version, code scope, baseline, test data, and selected conditions.

### Quality profile and quality gate have different roles

- **Quality profile** defines which rules are applied when analyzing code.
- **Quality gate** defines which conditions the analysis results must meet.

For example, a profile may enable rules detecting potential bugs and code smells. A gate may require zero new vulnerabilities at high severity, new-code coverage meeting the project's threshold, and new-code duplication below a limit. Changing the profile can alter finding counts; changing the gate can alter the pass/fail decision even when analysis data is unchanged.

## 2. Status Lifecycle of an Analysis Run

An analysis run typically moves through these steps: CI launches the scanner, the scanner prepares metadata and submits reports, the platform ingests the data, the analyzer or processing service completes its work, and then the quality gate is computed and the status is returned to CI/PR.

```mermaid
flowchart TD
    A[CI launches scanner] --> B[Scanner submits reports and metadata]
    B --> C[Analysis is ingested]
    C --> D[Pending: processing]
    D --> E{Processing finished?}
    E -- No --> D
    E -- Yes --> F{Evaluate quality gate}
    F -- All conditions met --> G[Passed]
    F -- Condition not met --> H[Failed]
    C --> I[Ingestion or analysis error]
    I --> J[Analysis error]
    G --> K[Return status to CI/PR]
    H --> K
    J --> L[Investigate and rerun when needed]
```

Status names and transitions can differ across platforms. Some tools use `in progress`, `queued`, `success`, `failure`, `canceled`, or separate states for the upload step and the gate-computation step. When integrating, read the status definitions of the product in use and map them into the project's CI policy.

It is important to distinguish **analysis processing status** from **quality gate evaluation result**. An analysis can be pending before the gate is computed. Once the gate is computed, a passed or failed result reflects quality conditions. Analysis error indicates the system could not complete or could not produce a reliable verdict.

## 3. Pending Status

**Pending** indicates that an analysis request has been submitted or accepted, but the final result is not yet ready. The system may be queuing, processing reports, running analyzers, importing coverage, or computing metrics.

Pending commonly appears when:

- The scanner has submitted reports, but the platform processes them asynchronously.
- The analysis service has a queue because many projects are running simultaneously.
- Test reports, coverage, or data from other tools are still being ingested.
- The platform is still linking results to the right branch, PR, or commit.
- The quality gate has not been computed because analysis steps are not yet complete.

### How to handle pending

1. Confirm the scanner submitted successfully and has an analysis code or identifier.
2. Check job status on the platform via API, webhook, UI, or the wait mechanism supported by the product.
3. Wait until a final result arrives, within the pipeline's timeout limit.
4. If the wait times out, check queues, server status, and relevant logs; never automatically convert pending to passed.
5. Ensure the result belongs to the exact commit being checked.

Pending does not mean the code is passing or failing. While this status remains, the PR lacks final quality gate evidence. With branch protection, configure the required status check to complete only after the check has produced a result per project policy.

## 4. Passed Status

**Passed** indicates that the platform completed all necessary steps and all configured quality gate conditions were met for that analysis run.

For example, a gate might set the following illustrative conditions:

| Condition | Illustrative threshold | Result |
|---|---:|---:|
| New high-severity vulnerabilities | 0 | 0 |
| Coverage on new code | Minimum 80% | 86% |
| Duplication on new code | Maximum 3% | 1.7% |
| New blocker bugs | 0 | 0 |

With the illustrative data above, the quality gate passes because every condition is met.

### Within what scope is passed meaningful?

Passed applies only to:

- The analyzed project and branch.
- The specific commit or revision.
- The active quality profile, analyzer version, and quality gate.
- The baseline and new-code scope used.
- The input reports successfully ingested by the system.

Passed does not mean the entire codebase has zero technical debt, every feature works correctly, or no other risks exist. A gate may check only new code and not evaluate all old findings. Some test types or manual reviews may also sit outside the gate.

### Actions when passed

- Verify the status belongs to the exact HEAD commit of the PR.
- Verify other required checks such as build, tests, and reviews have completed.
- Allow the merge workflow to proceed under branch protection and project policy.
- Save the result together with revision and configuration for traceability.

Do not reuse the passed status of a previous commit after the PR receives a new commit. Each new revision needs a corresponding result or an explicit platform mechanism confirming the current result remains valid.

## 5. Failed Status

**Failed** indicates that analysis completed, the quality gate was evaluated, and at least one configured condition was not met.

Example:

| Condition | Threshold | Result | Evaluation |
|---|---:|---:|---|
| New critical vulnerabilities | 0 | 1 | Failed |
| Coverage on new code | Minimum 80% | 76% | Failed |
| Duplication on new code | Maximum 3% | 1.5% | Passed |

Just one failing mandatory condition can transition the overall gate to failed per configured logic.

### How to handle failed

1. Open the quality gate details to see which condition failed.
2. Inspect the corresponding metrics, findings, new-code scope, and baseline.
3. Determine whether the issue came from the current change or already existed beforehand.
4. Assign an owner to address it: fix bugs/vulnerabilities, add tests, reduce duplication, or improve code structure where appropriate.
5. Rerun relevant checks and push a new revision.
6. Confirm the quality gate is recomputed on the exact new revision and reaches a terminal state.

Failed is a quality outcome, not necessarily a technical pipeline error. The scanner may have run cleanly, reports may be fully imported, and the analyzer may have finished, yet the code still failed gate conditions. In this case, resolve the violating findings or metrics.

### Do not alter the gate to hide defects

Do not lower thresholds, disable rules, or change baselines solely to turn a PR to passed. If a gate condition is no longer suitable, follow a change proposal with evidence, an approver, and an impact assessment across projects. For real findings, the priority is fixing the cause and re-verifying.

## 6. Analysis Error Status

**Analysis error** indicates that the system could not complete analysis or could not produce a reliable quality gate result. This differs from failed: failed means analysis finished but the code missed conditions; analysis error means the analysis process hit a technical failure or lacked required data.

Common causes:

- The scanner could not connect to the analysis server or failed authentication.
- Expired token, insufficient permissions, or invalid project key.
- Incompatible scanner, analyzer, plugin, or report schema versions.
- The build failed to produce bytecode or metadata required by the analyzer.
- Wrong source, test, or coverage report paths; missing, corrupted, or unreadable reports.
- Report belongs to a different commit or invalid branch/PR metadata.
- Analysis service suffered an internal error, exhausted resources, or timed out.
- Ingestion or quality gate computation failed.

### Distinguishing analysis error from failed

| Criterion | Failed | Analysis error |
|---|---|---|
| Analysis | Completed | Did not complete or result is unreliable |
| Quality gate | Evaluated | May not be evaluated or cannot be verified |
| Cause | One or more quality conditions not met | Scanner, configuration, report, connection, or service error |
| Primary evidence | Failing gate conditions and related metrics/findings | Error logs, job status, input reports, and processing errors |
| Action | Fix code or tests per violated condition | Fix technical error and rerun analysis |

Some platforms represent scanner failures in a separate job status rather than calling them analysis errors. Therefore, inspect status at each layer: CI job, scanner, ingestion, server-side analysis, and quality gate.

### Procedure for investigating analysis error

1. **Identify the failing stage:** build, test, scanner launch, upload, report ingestion, server-side analysis, or gate computation.
2. **Read logs:** find error codes, timestamps, project key, analysis ID, or correlation ID. Never put tokens or sensitive data in shared logs.
3. **Check connectivity and permissions:** verify endpoint, credentials, project permissions, and service health.
4. **Check inputs:** verify source paths, test reports, coverage reports, bytecode, and metadata all exist, match the format, and belong to the same revision.
5. **Check versions:** compare scanner, analyzer, plugin, and schema against supported versions.
6. **Fix and rerun:** correct the configuration or environment, then run a fresh analysis on the exact commit.
7. **Verify result:** wait for the terminal state and confirm the gate computed successfully.

Do not modify application code just to work around upload errors, auth errors, or missing artifacts. Nor should you mark passed without evidence that analysis completed.

## 7. Action Decision Table by Status

| Status | Meaning | What should PR/CI do? | Next step |
|---|---|---|---|
| Pending | Analysis is still processing | Hold in waiting state; do not pass required check yet | Wait for result or investigate if timed out |
| Passed | All configured gate conditions are met | Allow proceeding if other required checks also pass | Save result by revision |
| Failed | Analysis finished, but a gate condition failed | Mark required check as failed | Fix finding/metric and rerun |
| Analysis error | Could not complete or verify analysis result | Mark check unsuccessful per CI policy | Investigate infra, config, or reports, then rerun |

In some products, statuses like `canceled`, `skipped`, `not computed`, or `no analysis` can appear. Teams need specific rules for them. For example, a canceled job is not passed; a skipped check should not automatically count as passed if it is a required check.

## 8. Integrating Quality Gate Status into CI and Pull Requests

Scanners often send data to a platform and may exit before server-side analysis finishes. Therefore, the pipeline needs a step to obtain the final status via webhook, API, or the tool's official wait mechanism.

Reference flow:

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as CI Pipeline
    participant Scan as Scanner
    participant Platform as Quality Platform
    participant PR as Pull Request
    Dev->>CI: Push new commit
    CI->>CI: Build, test, and generate coverage report
    CI->>Scan: Run analysis with commit SHA
    Scan->>Platform: Submit reports and metadata
    Platform-->>Scan: Confirm ingestion / analysis ID
    Scan-->>CI: Return tracking info
    CI->>Platform: Wait or query gate status
    Platform-->>CI: Pending, then Passed / Failed / Error
    CI->>PR: Update required status check
    PR-->>Dev: Display result and report link
```

### Integration principles

- **Tie to commit SHA:** build, test, scanner, and reports must belong to the same revision.
- **Wait for final status:** do not finish the job successfully right after scanner upload if the quality gate is computed asynchronously.
- **Use a reasonable timeout:** if the limit is exceeded, clearly report timeout or missing result; do not automatically flip to passed.
- **Map statuses cleanly:** pending continues waiting; passed succeeds; failed fails per gate; analysis error fails or retries per policy.
- **Guard against stale results:** when a PR receives a new commit, results from an older commit must not stand in for the new HEAD.
- **Keep traceable logs:** store analysis ID, project, commit, timestamps, and link to the report.
- **Protect branches:** configure the quality gate as a required status check if policy requires it before merging.

### Status-handling pseudocode

The snippet below describes general logic; actual APIs, field names, and status codes depend on the platform:

```text
analysis = submit_analysis(project, commit_sha, reports)

while not analysis.is_terminal():
    if elapsed_time() > configured_timeout:
        mark_ci_failed("Quality analysis timed out")
        stop

    analysis = get_analysis_status(analysis.id)

if analysis.status == "PASSED":
    mark_quality_gate_success()
else if analysis.status == "FAILED":
    publish_gate_conditions()
    mark_quality_gate_failed()
else if analysis.status == "ERROR":
    publish_diagnostic_link()
    mark_analysis_error()
else:
    mark_unresolved_status_as_not_passed()
```

In real implementations, prefer webhooks or supported wait mechanisms rather than aggressive polling. If polling is necessary, use wait intervals, timeouts, and bounded retries so you do not overload the platform.

## 9. Example: Handling a Pull Request

Suppose a PR adds report generation functionality. The pipeline builds and tests successfully, and the scanner uploads reports cleanly, while the platform is still processing.

**Scenario 1: Pending then passed.** CI keeps the required check in a waiting state. Once the platform finishes and all gate conditions pass, CI updates the status to success. The PR can proceed when other checks also pass.

**Scenario 2: Pending then failed.** Analysis finishes, but new-code coverage is below threshold or a new vulnerability appears. CI marks the gate failed and attaches links to violated conditions. The author adds tests or fixes the vulnerability, pushes a new commit, and awaits the new result.

**Scenario 3: Scanner upload finished, then analysis error.** The platform cannot read the coverage report because the path is wrong or the schema is incompatible. CI marks the analysis step unsuccessful and supplies diagnostic logs. The author or pipeline maintainer fixes the path/version and reruns analysis. Business logic does not need changing if the code is not at fault.

**Scenario 4: Passed result belongs to an old commit.** After the gate passes, the author pushes a commit fixing a typo or updating code. The old result no longer represents the new HEAD. CI must run or verify a new analysis on the new revision before branch protection permits merging.

## 10. Handling Timeouts, Retries, and Transient Incidents

Asynchronous analysis can slow down due to system load or network errors. Teams must distinguish CI timeouts from terminal platform states.

- **CI timed out while analysis still runs:** check the analysis ID and status on the platform before launching a duplicate run.
- **Upload failed:** verify connectivity and permissions; retry only when ingestion supports safe retries or idempotency.
- **Server overloaded:** check service notices, queues, and operational guidance; use bounded retries with backoff if supported.
- **Missing reports:** rerun the artifact-producing job, verify paths, and ensure artifacts pass between jobs.
- **Gate not updating on PR:** check webhooks, integration permissions, check status, and linked commit SHA.

Retries must not mask permanent configuration errors. For example, an expired token or wrong project key will not be solved by retrying repeatedly. Fix the root cause before retrying.

## 11. Policy When the Quality Gate Has No Result

Every organization needs clear rules for when status is unavailable or analysis encounters errors. For mandatory pre-merge checks, the safe policy is usually to hold the PR ineligible until a verified result exists.

Governance principles:

- Never treat pending, canceled, skipped, or analysis error as passed.
- Do not allow merging when a required quality check has not completed, except under policy-approved exceptions.
- Separate code quality errors from infrastructure errors to route to the right team.
- If fail-open is permitted in emergencies, require an authorized approver, rationale, scope, expiration, and a plan to run makeup checks.
- For critical systems or sensitive data, consider fail-closed for mandatory security checks.
- Track fail-open occurrences and makeup check times so exceptions do not become routine operations.

Fail-open and fail-closed are policy choices, not default attributes of every tool. Balance development continuity against the risk of lacking quality evidence.

## 12. Quality Gate Operations Checklist

- [ ] Quality gate has clear conditions, thresholds, and an agreed-upon new-code scope.
- [ ] Quality profile and quality gate are managed separately with versions and owners.
- [ ] Scanner submits reports cleanly and ties them to the exact project, branch, PR, and commit SHA.
- [ ] Pipeline waits for final status when the platform processes asynchronously.
- [ ] Pending is never interpreted as passed.
- [ ] Passed is accepted only when all mandatory conditions were evaluated.
- [ ] Failed displays specific conditions and metrics/findings for the author to resolve.
- [ ] Analysis error is distinguished from failed and includes diagnostic details.
- [ ] Required test/coverage reports are verified; missing data is not silently treated as passing.
- [ ] Timeouts, retries, and webhooks/polling are bounded and traceable.
- [ ] Old results are never used in place of results for a new HEAD commit.
- [ ] Branch protection requires quality checks per project policy.
- [ ] Fail-open exceptions have approval, expiration, and a makeup-check plan.

## Conclusion

Pending means analysis is not yet finished; passed means all configured quality gate conditions are met on the inspected revision; failed means analysis finished but at least one quality condition failed; analysis error means the system could not complete or verify results due to technical errors or missing data. When CI clearly distinguishes these four states, waits for final results, ties results to the exact commit, and handles errors by root cause, the quality gate becomes a reliable control in commit, PR, and CI workflows.
