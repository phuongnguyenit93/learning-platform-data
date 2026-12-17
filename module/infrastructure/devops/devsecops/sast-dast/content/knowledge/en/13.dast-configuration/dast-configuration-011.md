# Distinguishing Completed, Partial, Canceled, and Tool-Error Scans

## 1. Why Does the Execution Status of a DAST Run Matter as Much as the Alert List?

Suppose a CI/CD pipeline runs **OWASP ZAP** on staging and outputs a report with zero high-severity alerts. At least four explanations exist:

1. Planned steps executed fully, the tool finished normally, and zero alerts appeared within the **tested scope**.
2. The crawler discovered only part of the API or timed out before probing enough endpoints, yet still wrote a report.
3. An operator or CI system actively **canceled** the running job; partial report files remained on disk.
4. The tool or environment hit a technical failure—proxy failed to start, connection dropped, out-of-memory, broken add-on, or artifact write failure.

Looking solely at alert counts or whether an HTML/JSON file exists collapses all four into “scan done, system safe.” That creates **false assurance**: incomplete verification gets used to approve a release.

This lesson belongs to the **DAST Configuration** chapter of the `DEVSECOPS_SAST_DAST` module. The goal is learning to read, verify, and report dynamic test results on running apps; distinguish ZAP execution states; correlate with **SAST** (Semgrep, CodeQL); handle false positives; and build CI/CD quality gates that never treat failed scans as good security news.

### Learning Objectives

After completing this lesson, you will be able to:

- Distinguish **completed**, **partial**, **canceled**, and **tool error** using execution traces rather than exit codes alone.
- Separate **execution status**, **coverage**, **authentication health**, and **security findings** as independent dimensions.
- Verify which spider, passive scan, active scan, API import, and authenticated workflow steps actually ran.
- Read signals from logs, reports, scan queues, time limits, containers/runners, and CI events.
- Build a verification workflow for scan status, sensible reruns, and preventing misleading reports from unfinished runs.
- Enforce distinct gate policies for real security defects, insufficient coverage, and infra/tool failures.

## 2. Four Statuses to Distinguish

| Primary status | Operational definition | Common signals | Reporting decision |
| --- | --- | --- | --- |
| **Completed** | All **mandatory steps in the scan plan** finished validly with output evidence | Required jobs succeeded, not canceled, scanner drained, report persisted | Safe to evaluate findings; still report **coverage** separately |
| **Partial** | Useful work ran, yet **one or more mandatory steps failed to complete**, without an explicit cancel event or fatal tool crash as primary cause | Spider hit time cap; active scan incomplete; API import partial; intermediate data saved | Never treat “0 alerts” as pass; log completed vs. missing parts |
| **Canceled** | Confirmed stop request or cancel event from operator, orchestrator, or job cancellation policy | Cancel event, sourced SIGTERM, CI superseded run, operator abort, stop call | Log reason, source, timestamp; never count as completed |
| **Tool error** | Scanner, integration, or environment failed technically to execute work | Crash, startup failure, add-on exception, OOM, lost access, missing required output | Fix infra/config, consider retry; never call “no security defects” |

This is an **operational taxonomy**, not fixed enum strings emitted identically by every ZAP version or CI system. One run can exhibit multiple attributes simultaneously: **canceled at 40%**, **tool error after spider finished**, or **all jobs completed while covering only part of the app**.

**Reporting rule:** assign **one primary termination/cause status** for the run while reporting **actual coverage** alongside it. Recording `execution_status: canceled` with `coverage_status: partial` is far more accurate than saying “partial” and hiding the cancellation.

## 3. Separating Execution Status, Coverage, Authentication, and Findings

A trustworthy DAST report breaks out four dimensions:

| Dimension | Question | Example values |
| --- | --- | --- |
| **Execution status** | Did mandatory scan steps run and terminate normally? | `completed`, `partial`, `canceled`, `tool_error` |
| **Coverage status** | Were critical routes, methods, roles, states, and journeys covered sufficiently? | `sufficient`, `partial`, `blocked`, `unknown` |
| **Authentication/target health** | Did the scanner hit the right env with valid sessions/roles, without redirects or WAF blocks? | `verified`, `degraded`, `failed` |
| **Security findings** | Within evaluated scope, what alerts exist and how were they verified? | `confirmed`, `suspected`, `false_positive`, `none_observed` |

### 3.1. Technically completed yet insufficient coverage

For example, ZAP's spider finishes cleanly, passive scanning drains its queue, and reports export; yet the scanner saw only the login page without credentials for private APIs. **Execution may be `completed`** under a public-only scan plan, while **coverage for authenticated API testing stays `partial`/`blocked`**. If the test contract mandates authenticated API coverage, that run **fails acceptance criteria** even though ZAP exited cleanly.

Never substitute “ran all configured steps” for “tested the whole attack surface.”

### 3.2. Zero alerts does not mean zero vulnerabilities

Suppose 20 endpoints sit in scope yet the crawler only reached 3. Reporting `0 High alerts` means only zero high alerts **among what ZAP observed and enabled rules checked**; it says nothing about the remaining 17 endpoints. Likewise, if CodeQL omits a Java module from its database, `0 findings` proves nothing about that Java code.

### 3.3. Valid findings still matter on incomplete runs

If a run gets canceled halfway through after capturing valid evidence of a cookie misconfiguration or confirmed flaw, that finding still warrants triage. However, **the overall run status remains `canceled`**—never cite one valid finding as proof the entire scan plan finished.

## 4. The Scan Plan Defines What “Completed” Means

You cannot distinguish completed from partial without knowing upfront **which jobs are mandatory**. A passive-heavy ZAP baseline and an approved active scan carry different completion criteria.

### 4.1. Items to lock before running

- **Asset/target:** root URL, scheme, hostname, environment, deployed commit/build, owner.
- **Scope:** hosts, paths, API operations, exclusions with reasons; authorized assets only.
- **Scan type:** baseline/passive, authenticated spider, AJAX spider, API import, approved active scan, or custom workflow.
- **Mandatory jobs:** discovery, import, authentication, passive queue drain, approved active scan, coverage check, report generation.
- **Entry/exit criteria:** must `/api/me` verify post-login? Must passive queue reach 0? Must all scripts finish?
- **Limits:** scan duration, request count, rate, active scope, accounts/fixtures, data mutation rules.
- **Evidence:** logs, run ID, job IDs, error lists, health check outcomes, reports, artifact checksums, tool configs.
- **Policy:** pipeline behavior on High alerts, coverage gaps, timeouts, cancellations, or corrupt artifacts.

### 4.2. Example staging scan plan

Suppose an illustrative service `learning-api` is scanned at `https://staging.learning.example.test`:

| Job ID | Task | Mandatory? | Completion criterion |
| --- | --- | --- | --- |
| **J01** | Target and scope verification | Yes | Exact HTTPS staging origin, healthy app, expected build |
| **J02** | Verify student A & instructor G logins | Yes | `GET /api/me` or verification endpoint returns right identity/role |
| **J03** | OpenAPI import for permitted APIs | Yes | Parsed cleanly; key operations registered |
| **J04** | Scoped spider/discovery | Yes | Finished cleanly with logged results, not merely timed out |
| **J05** | Passive scan of observed responses | Yes | Passive queue drained to planned completion point |
| **J06** | Active scan of approved paths | Per campaign policy | Finished across defined scope with no abnormal stop |
| **J07** | A/B object-level API authz tests | Yes, standalone tests | Permission assertions and post-request fixture checks |
| **J08** | Export reports, metadata, evaluate gate | Yes | Valid artifacts tied to exact run/commit |

If this run was scoped strictly as a **passive baseline** with J06 marked **not applicable** upfront, do not label the run `partial` for skipping active scan. Conversely, if active scan was mandatory yet stalled at 30% due to timeout, never mark `completed` just because J08 wrote an HTML file.

### 4.3. Execution flow and traces

```mermaid
flowchart TD
    A["Plan + scope + build"] --> B["Start ZAP / connect target"]
    B --> C["Auth / API import / spider"]
    C --> D["Passive scan queue drain"]
    D --> E{"Active scan mandatory?"}
    E -->|"Yes, authorized"| F["Scoped active scan"]
    E -->|"No"| G["Verify coverage and evidence"]
    F --> G
    G --> H["Report + metadata + quality gate"]
    B -. "Technical failure" .-> X["Tool error"]
    C -. "Confirmed stop" .-> Y["Canceled"]
    D -. "Timeout / missing job" .-> Z["Partial / coverage gap"]
```

This diagram is a **logical model**, not a guarantee every ZAP mode runs strictly in this order. Some tasks emit requests while the passive scanner processes queues; verify queue drain **after the final request-emitting step** finishes.

## 5. Identifying Completed Scans

### 5.1. Minimum conditions

A run qualifies as `completed` only when evidence shows:

1. The scanner started with the intended config, ruleset, and add-ons.
2. The target matched the authorized environment, responded validly, and **did not accidentally scan login pages or unrelated domains**.
3. Every job marked **required** met its own completion criteria with no unfinished work.
4. No unhandled cancellation or technical failure undermined result trustworthiness.
5. Passive analysis processed in-scope responses; if active scanning ran, it finished cleanly without premature interruption.
6. Required reports exist, are readable, and tie to the exact run ID, build, timestamp, Context, and config.
7. The orchestrator assessed **coverage independently** rather than equating ZAP exit with full business-flow testing.

Not all criteria map to a single ZAP `status` field. You typically aggregate **job outputs, logs, scanner states, timestamps, and targeted checks**.

### 5.2. Does “100% spider” equal 100% coverage?

**No.** Spider progress reflects completion over **paths discoverable within the spider's configuration**, not all API routes or user journeys. Crawlers may miss admin routes, lack fixtures to call `PATCH`, or never see queue workers.

Similarly, active scan finishing does not prove every input was exercised or every defect checked. You still need a route–method–role–state matrix and list of executed check types.

### 5.3. Never confuse “completed” with “passed”

Two separate statements:

- `execution_status=completed`: the execution plan ran to completion.
- `security_gate=failed`: the scan completed yet **confirmed vulnerabilities** breached policy thresholds.

A completed run finding critical bugs is **technically successful execution detecting a security failure**. Never reclassify `completed` as `tool_error` merely because the tool found app defects.

## 6. Identifying Partial Scans

`Partial` describes a run that **did not finish all mandatory steps** yet produced useful partial output, where neither a confirmed cancel nor a fatal tool crash was the primary cause.

### 6.1. Common scenarios

| Symptom | Trace | Why partial? |
| --- | --- | --- |
| Spider hit time/budget cap before covering scope | Job stopped at cap; target routes unreached | Mandatory discovery failed completion criteria |
| ZAP imported only a subset of operations due to spec/config gaps | Actual operation list smaller than mandatory inventory | Part of planned surface untested |
| Active scan cut short at scan window deadline | Progress below 100%; job halted on time budget | Incomplete active-scan evidence |
| Passive scan left unprocessed responses | Queue non-empty when report exported | Report may miss findings still queued |
| Authenticated workflow lost session mid-run | Endpoints bounced to `401`/`302` login | Routes logged without intended role execution |
| Optional stage ended early | Partial data from optional job | Execution may be **completed for mandatory plan**, while optional coverage is logged partial |

**Distinction:** if an import failed due to a parser/add-on crash, primary cause is `tool_error` with partial coverage. If an operator stopped it, use `canceled` alongside completed portions. Never force every incomplete run under one vague label that hides **why it stopped**.

### 6.2. Documenting what ran

A useful partial report answers:

- **What completed?** e.g., J01–J04 finished, 64 valid requests, 12 operations exercised.
- **What stayed unfinished?** J05 queue incomplete, J06 unrun, instructor role lacked session.
- **Why?** Time budget, fixture error, missing schema, or config limit.
- **What remains trustworthy?** Observed alerts still require evidence-based triage, yet “0 alerts” means nothing for unrun parts.
- **Next step?** Full rerun, supported continuation, or risk-based targeted tests.

Never upgrade `partial` to `completed` simply because a report file appeared or the pipeline checks only alert counts.

## 7. Identifying Canceled Scans

### 7.1. “Canceled” requires causal trace evidence

A `canceled` run carries proof of a stop directive: operator clicked Cancel, newer PR commit superseded an older run, scheduler enforced concurrency limits, or an orchestrator/operator cleanly stopped ZAP.

Record:

| Field | Meaning |
| --- | --- |
| `cancel_source` | Operator, CI concurrency policy, scheduler, timeout controller, or orchestrator |
| `cancel_requested_at` | Timestamp when stop was requested |
| `cancel_acknowledged_at` | Timestamp when scanner/job acknowledged or stopped |
| `completed_jobs` | Steps finished prior to cancel |
| `interrupted_jobs` | Steps cut off mid-execution |
| `artifacts_status` | Whether valid intermediate reports exist, or data is stale/incomplete |
| `rerun_policy` | Whether to rerun on current commit or archive purely as history |

Never assume every OS signal exit code means user cancellation. On Linux runners, `SIGTERM` can come from user cancel, job timeout, or orchestrator preemption; `SIGKILL` can reflect OOM kills or forced termination. Cross-check **CI events, runner logs, resource metrics, and timelines**.

### 7.2. Multiple pipeline runs

When a PR pushes a new commit, CI cancels the prior commit's scan to save compute. Mark the older run `execution_status=canceled`; the new run must execute all mandatory steps against the **new commit**. Never carry old reports forward as proof for new commits.

A canceled run may still have logged noteworthy alerts: retain evidence and notify owners if warranted, yet **never use a canceled run to pass a release quality gate**.

### 7.3. Safe cancellation

When aborting an active scan, confirm outgoing probes cease, fixtures aren't left unrecoverable, and an owner handles cleanup. Canceling a CI job does not automatically roll back requests already accepted by the server; inspect test app state whenever scenarios have side effects.

## 8. Identifying Tool Errors

### 8.1. Technical error categories

| Category | Symptoms | Verification and fix |
| --- | --- | --- |
| **Startup** | ZAP fails to launch, proxy port busy, missing binary/add-ons | Check startup logs, versions, dependencies, runner config |
| **Resources** | Container OOM, CPU throttling, full disk | Check OOM events, quotas/limits, scan size, system logs |
| **Networking** | DNS errors, wrong proxy/TLS, staging unreachable | Check URLs/CAs/proxies, permissions, target availability |
| **Auth/config** | Auth script exceptions, missing tokens, unparseable API import | Separate tool config bugs from app bugs; inspect fixtures and configs |
| **Add-on/scan job** | Spider/active scan exceptions, stalled progress | Save sanitized exception, job ID, add-on version; reproduce safely |
| **Report/artifact** | Failed writing JSON/HTML/SARIF, corrupt/unreadable output | Check paths, write permissions, disk space, formats, run linkage |
| **CI integration** | Tool ran yet wrapper crashed or mis-mapped exit codes | Inspect wrapper, runner, events, timeouts, exit policies |

**Not every HTTP `500` from the application is a ZAP tool error.** HTTP `500` may be **app evidence needing triage** while ZAP completes fine. Conversely, ZAP crashing is a tool error even when the target app is healthy.

### 8.2. Tool errors and partial coverage can coexist

If the spider finished and active scanning crashed halfway through due to an add-on error:

```yaml
execution_status: "tool_error"
coverage_status: "partial"
last_completed_job: "spider"
interrupted_job: "active_scan"
technical_cause: "scanner add-on exception"
security_gate: "not_evaluated"
```

Never log only `partial` and omit the technical error, or operators won't know to **fix the scanner** before rerunning.

### 8.3. When should you retry?

Retries make sense for transient infra glitches: brief runner network blips, spot-instance preemption, or resolved infra outages. However:

- Never retry endlessly against the same broken config.
- Never retry side-effecting active scans without resetting fixtures.
- Never merge results from two runs across different commits or sessions into one scan.
- After retrying, verify run ID/commit/context, export fresh artifacts, and preserve prior failure records.
- A **scanner detecting a High alert** is never a reason to retry the tool hoping for a green run.

## 9. Reading ZAP Properly: Logs, Progress, Reports, and Exit Codes

### 9.1. Distinguish which layer emitted the status

ZAP runs via **Desktop UI, API, Automation Framework, packaged scan scripts** (like baseline), or custom CI wrappers/containers. Each layer has its own logs, exit codes, and conventions. Never map an exit code blindly into the four statuses without **reading the exact contract of your script/runner version**.

| Data source | What it tells you | What it CANNOT prove alone |
| --- | --- | --- |
| **Process/container exit code** | Exit state per tool or OS convention | All endpoints/roles were scanned |
| **ZAP and automation job logs** | Which jobs started/ended, exceptions, timeouts, cancels, warnings | Zero undiscovered routes remain |
| **Scanner progress/status** | Whether tracked spider/active job reached completion | Full application coverage |
| **Passive scan queue** | Whether responses still await analysis | All key requests/operations were generated |
| **HTML/JSON reports** | Alerts, evidence, sometimes exported scan metadata | All jobs completed or target matched build |
| **CI event timeline** | Cancellations, timeouts, superseding, runner errors | Whether an app alert is TP or FP |
| **Coverage inventory** | Which route–method–role–journeys required testing | Vulnerabilities without real probe evidence |

### 9.2. Exit codes do not equal scan status

Packaged scripts and wrappers often overload exit codes to indicate **policy alert thresholds** (WARN/FAIL), runtime errors, or other outcomes. Therefore:

- **Exit code 0** may indicate script-defined completion, yet still requires verifying target, auth, and coverage.
- **Non-zero exit code** may stem from findings crossing a quality gate, not necessarily a ZAP crash.
- **Non-zero exit code** can also reflect unwritable report paths, environment failures, or cancels; inspect logs and events.
- **Never hardcode** “exit code 1 always means tool error” when the script uses code 1 for security findings.
- Pipelines with `continue-on-error` or wrappers swallowing exit codes can look green even when scanners crashed; inspect artifacts and actual state.

Likewise, a log line reading “scan completed” applies strictly to the **job** printing it—compare against all mandatory jobs in the plan.

### 9.3. Checking progress APIs has limits

When driving ZAP via API, teams can poll spider/active progress by scan ID and check the passive scan queue with explicit timeouts. Yet **never treat a single `100` percent value as full completion**: passive queues may still hold items, or subsequent jobs may emit more requests.

Record:

```text
run_id
target_origin + commit/build
job_id + job_type
job_started_at / job_finished_at
job_progress / terminal_reason
passive_queue_after_last_request
auth_health_check_result
alerts_summary + rule policy
report_path + report_validation
ci_cancel_event / runner_error
```

## 10. Example: Running ZAP Baseline in an Authorized Environment

Example on a Linux runner with Docker, writable working directory, and a **team-owned staging target**:

```bash
# Illustrative ZAP packaged baseline scan.
# Run ONLY when staging.learning.example.test is explicitly authorized.
docker run --rm \
  -v "$PWD":/zap/wrk/:rw \
  -t ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.learning.example.test \
  -J zap-baseline.json \
  -r zap-baseline.html
```

**Meaning and limits:**

- `zap-baseline.py` generally performs **time-bounded web discovery and passive analysis** of observed responses; never interpret it as a **comprehensive active scan**.
- Flags and packaging vary across ZAP releases; inspect docs/`-h` for your **chosen version** before embedding in production pipelines.
- Floating tags like `stable` hurt reproducibility across runs. Organizational pipelines should pin versions/image digests under an upgrade policy.
- Lacking write access to `/zap/wrk`, broken target connectivity, or container termination may prevent valid report creation.
- An existing report with `0 alerts` does not prove the spider reached protected routes, particularly without authentication or API imports.

For staging active scans, add them only with **scope approval, safety policies, synthetic fixtures, and recovery procedures**. Never swap baseline for active scanning against production just to boost coverage.

### 10.1. Completed baseline vs. full DAST plan

If the campaign plan called solely for a public baseline:

```text
J01 target check       COMPLETED
J02 public spider      COMPLETED
J03 passive scan wait  COMPLETED
J04 report             COMPLETED
Active scan            NOT_APPLICABLE_BY_PLAN
Execution              COMPLETED
Coverage               PUBLIC_BASELINE_ONLY
```

If the plan also mandated authenticated APIs and active scanning, **the exact same baseline result cannot substitute**. `completed` means only that the **baseline plan's** jobs finished.

## 11. Auditable Run-Termination Classification Workflow

### 11.1. Question order

1. **Is there a confirmed cancel event?** If yes, mark `canceled`; preserve observed coverage/findings and stop cause.
2. **Did a tool/runner error prevent completion?** If yes, mark `tool_error` (with corresponding partial/unknown coverage).
3. **Did every mandatory job finish validly?** If no, mark `partial`, naming missing jobs and reasons.
4. **If all mandatory jobs finished**, mark execution `completed`.
5. **Independently of Step 4**, evaluate coverage and authentication/target health.
6. **Independently of prior steps**, triage alerts and verification outcomes per security policy.

When both cancellation and errors occur, inspect the **timeline** to establish an evidence-based primary cause: a tool crash prompting an operator cleanup abort differs from a normal cancel causing shutdown exceptions. Never let a rigid precedence rule erase real context.

### 11.2. Decision flowchart

```mermaid
flowchart TD
    A["Run ended / lost contact"] --> B{"Confirmed cancel evidence?"}
    B -->|"Yes"| C["Execution: canceled"]
    B -->|"No"| D{"Fatal tool/runner error?"}
    D -->|"Yes"| E["Execution: tool_error"]
    D -->|"No"| F{"All required jobs finished validly?"}
    F -->|"No"| G["Execution: partial"]
    F -->|"Yes"| H["Execution: completed"]
    C --> I["Evaluate actual coverage"]
    E --> I
    G --> I
    H --> I
    I --> J["Evaluate auth/scope + findings"]
    J --> K["Gate decision and next actions"]
```

### 11.3. Tool-agnostic classification pseudocode

```text
classify_run(run):
    assert run.scope_and_plan_were_recorded

    if run.has_confirmed_cancel_event:
        execution = CANCELED
    else if run.has_fatal_tool_or_runner_error:
        execution = TOOL_ERROR
    else if not all_required_jobs_completed_with_evidence(run):
        execution = PARTIAL
    else:
        execution = COMPLETED

    coverage = evaluate_route_method_role_journey_coverage(run)
    auth_health = evaluate_authenticated_targets(run)
    findings = triage_observed_alerts(run)

    # SECURITY PASS must never be inferred from exit codes or 0 alerts.
    return execution, coverage, auth_health, findings
```

`all_required_jobs_completed_with_evidence` must know which jobs are **required/optional/not applicable**, verify clean completion vs. timeouts, confirm passive queue drain over observed traffic, and check report linkage. This pseudocode clarifies logic; it is not a built-in ZAP state processor.

## 12. Minimum Evidence Per Status

### 12.1. Verification table

| Status | Retain at minimum | Do NOT infer |
| --- | --- | --- |
| **Completed** | Plan ID, target/build, full job checklist, completion logs, valid report, timestamps | All roles/routes are secure |
| **Partial** | Finished jobs, missing jobs, limits/timeouts, scope actually executed | “Zero Highs” across unrun parts |
| **Canceled** | Cancel event, source, timestamp, interrupted jobs, remaining artifacts | Alert metrics represent release-wide state |
| **Tool error** | Exit/event/error logs, env/versions, redacted stack/exceptions, job impact | An app HTTP `500` is a scanner bug |

**Never write tokens, cookies, passwords, or real learner/user data** into shared logs/metadata/reports. Restrict access to artifact paths and reference requests; redact URLs carrying secrets before sharing error logs.

### 12.2. Tool-independent metadata example

```yaml
assessment:
  id: "DAST-EXAMPLE-RUN-042"
  service: "learning-api-example"
  environment: "staging"
  commit: "commit-under-test"
  plan_id: "authenticated-api-baseline-v1"
  approved_scope: "staging.learning.example.test"
execution:
  status: "partial"
  start: "2026-12-07T02:00:00Z"
  end: "2026-12-07T02:10:00Z"
  termination_reason: "time_budget_reached"
  canceled_by: null
  fatal_tool_error: false
jobs:
  - id: "J01"
    name: "target-and-auth-health"
    required: true
    state: "completed"
  - id: "J02"
    name: "api-import"
    required: true
    state: "completed"
  - id: "J03"
    name: "authenticated-spider"
    required: true
    state: "partial"
    reason: "time_budget"
  - id: "J04"
    name: "passive-scan-wait"
    required: true
    state: "not_completed"
coverage:
  status: "partial"
  required_cases: 18
  verified_cases: 7
  uncovered_cases: 11
  authenticated_access: "verified-for-student-only"
findings:
  confirmed: 0
  suspected: 2
  not_evaluated_for_uncovered_scope: true
artifacts:
  report_json: "zap-report-sanitized.json"
  report_validated: true
security_gate: "not_evaluated"
follow_up:
  owner: "appsec-team"
  action: "rerun-with-authenticated-fixtures-and-sufficient-budget"
```

All data above is **strictly illustrative**. `report_validated: true` proves only that the file parses, never turning execution status into `completed`.

## 13. Designing CI/CD Quality Gates Across Two Independent Axes

### 13.1. Separating operational gates from security gates

| Execution / Coverage | Findings | Proper CI/CD behavior |
| --- | --- | --- |
| Completed, sufficient coverage | No findings breaching threshold | Can pass quality gate **within declared scope** |
| Completed, sufficient coverage | Confirmed findings breaching threshold | **Security gate failed**; open fix work—tool did its job |
| Completed, insufficient coverage | Zero alerts | **Coverage gate failed/incomplete**; expand tests or scope |
| Partial | With or without alerts | **Scan incomplete**; do not release on this report alone |
| Canceled | With or without alerts | **Canceled / not evaluated**; rerun on release commit |
| Tool error | No reliable findings | **Infrastructure/tool gate failed**; fix config and rerun |

If an erroring run still produced notable alerts, surface them for triage while **refusing to use that run as release-wide verification**.

### 13.2. Never conflate exit codes with vulnerabilities

Pipelines should separate:

```text
scanner_process_result       = technical execution signal
scanner_policy_findings      = alert/rule classification
plan_job_completion          = mandatory steps finished?
authentication_verification  = did we scan intended roles?
coverage_validation          = expected scenarios exercised?
release_security_decision    = policy over verified evidence
```

A script may exit non-zero because **an alert triggered a FAIL rule**. Labeling that `tool_error` blurs **a flawed application** with **a broken scanner**. Conversely, wrappers using `exit 0` everywhere to avoid red builds hide genuine tool crashes. Read the exit contract of your exact ZAP invocation.

### 13.3. “Fail visibly” gate flow

```mermaid
flowchart TD
    A["CI runs DAST on staging"] --> B{"Execution completed?"}
    B -->|"Canceled / Tool error / Partial"| C["Do not mark Security PASS<br/>log cause + owner"]
    B -->|"Completed"| D{"Coverage & auth sufficient?"}
    D -->|"No"| E["Coverage incomplete<br/>add fixtures/roles/tests"]
    D -->|"Yes"| F{"Findings breach policy?"}
    F -->|"Yes"| G["Security FAIL<br/>triage/fix/retest"]
    F -->|"No"| H["PASS within tested scope"]
```

**Not every incomplete state must block all org activity**: final release governance depends on policy, service criticality, approved exceptions, and compensating controls. Yet any incomplete run must display **visibly as incomplete**, never greenwashed as a passing security check.

## 14. Typical Scenarios on the Same Application

Suppose the staging learning service defines 16 route–method–role–journey combinations.

### Scenario A — Completed per plan, with a defect

- Target and test accounts verified cleanly.
- Mandatory J01–J08 finished; valid reports produced.
- 16/16 cases executed with assertions; one authorization flaw confirmed.

**Conclusion:** `execution=completed`, `coverage=sufficient`, `security_gate=failed`. Never call it `tool_error` just because a bug was found.

### Scenario B — Scanned only the public surface

- ZAP ran spider and passive scan cleanly, exporting 0 High alerts.
- Authenticated APIs were in plan, yet login scripts broke or test accounts expired; 5/16 cases have evidence.

**Conclusion:** if auth is a **mandatory unfinished step**, `execution=partial` or `tool_error` depending on cause; `coverage=blocked/partial`. If the plan covered public surface only, **public baseline** execution may be completed, yet **fails acceptance criteria** for authenticated APIs.

### Scenario C — Run canceled by PR update

- J01–J04 finished; during active scan, CI cancels due to a new commit.
- One alert warrants review, yet full reports weren't generated.

**Conclusion:** `execution=canceled`, `coverage=partial`, logging the old commit and cancel event. Rerun on the new commit while preserving the alert for triage.

### Scenario D — Container resource failure

- Spider finished; active scan started.
- Runner reports OOM and kills the process abnormally; logs and intermediate reports remain.

**Conclusion:** `execution=tool_error`, `coverage=partial/unknown`, `security_gate=not_evaluated`. Adjust memory limits or workload per policy before rescanning.

### Scenario E — Tool ran cleanly against the wrong target

- ZAP finished with valid reports and zero alerts.
- Target pointed to an obsolete sandbox or unauthorized host.

**Conclusion:** reject the run for assessing the **intended release**; record `target_health=failed` or `invalid_scope` in metadata and never cite the report as evidence. On out-of-scope scanning, stop and follow incident procedures. Clean scanner termination never validates results against the wrong target.

## 15. Distinguishing False Positives, False Negatives, and Incomplete Runs

| Situation | Is it FP/FN? | Proper initial classification |
| --- | --- | --- |
| ZAP flags a flaw yet code/runtime checks prove controls mitigate it | **Likely FP**, post-verification | Finding false positive; execution may remain `completed` |
| Vulnerability sits in an uncrawled route | Do not infer FN for an executed rule | **Coverage gap** or `partial` run |
| Tool crashes before testing the endpoint | Cannot evaluate detection accuracy | **Tool error**; never claim zero bugs |
| Run canceled before active scan | No ground truth for unrun portion | **Canceled + partial coverage** |
| DAST probed exact endpoint/conditions, other tests prove the flaw, yet rule missed it | **Potential FN for that specific rule/technique** | Inspect inputs, models/rules, and test cases |
| DAST reports `500` inferring injection, yet server crashed on broken fixture | Needs root-cause check | `Suspected` until verified |

**Core insight:** missing a bug because the scanner **never ran** differs fundamentally from a scanner **failing to detect after running under valid conditions**. Never count unreached cases inside **true negative** or **false negative** statistics without clear definitions and evidence.

## 16. Practice Exercise: Classifying Four Hypothetical Scan Logs

Given a plan with mandatory steps: `target-check`, `auth-check`, `api-import`, `spider`, `passive-scan-wait`, `report`. `active-scan` is **not mandatory in this baseline campaign**.

### Log 1

```text
target-check: done
auth-check: done
api-import: done
spider: done
passive-scan-wait: done (queue empty after final request)
report: done
alerts-high: 1
ci-cancel-event: none
fatal-tool-error: none
```

**Answer:** `completed` execution. The High alert requires triage and may fail the security gate; not a tool error. Still evaluate role/route coverage to judge release readiness.

### Log 2

```text
target-check: done
auth-check: done
api-import: done
spider: stopped at configured time budget
passive-scan-wait: skipped
report: done (intermediate)
alerts-high: 0
ci-cancel-event: none
fatal-tool-error: none
```

**Answer:** `partial`. Intermediate reports help on observed traffic, yet 0 Highs proves nothing about full scope. Tune time budgets/fixtures/targets to satisfy the plan.

### Log 3

```text
target-check: done
auth-check: done
api-import: done
spider: running
ci-cancel-event: superseded-by-new-commit
scanner-process: terminated after cancel
report: absent
```

**Answer:** `canceled` with insufficient coverage. Record the canceled commit and rerun on the new commit. Never call it a tool error merely because the process exited upon cancel.

### Log 4

```text
target-check: done
auth-check: done
api-import: done
spider: started
scanner-process: crashed
runner-event: out-of-memory
ci-cancel-event: none
report: incomplete
```

**Answer:** `tool_error` with partial/unknown coverage. Inspect memory caps/add-ons and rerun after fixing. Never mark `passed` or infer zero vulnerabilities.

### Extension Questions

1. **What if Log 1 reached only 3/20 authenticated endpoints?** Execution of the plan may be `completed`, yet `coverage=partial` and fails release criteria if all 20 endpoints are mandatory.
2. **What if Log 2 contained a confirmed High alert?** Execution stays `partial`; the confirmed alert still needs fixing rather than being ignored due to an incomplete run.
3. **What if Log 3 logged an exception after cancel?** Check the timeline to see whether termination caused the exception or an earlier error occurred; record both events accurately.
4. **What if Log 4 left a readable JSON report?** That never erases the OOM crash or proves scan completion.
5. **What if a packaged script returns non-zero due to a WARN/FAIL rule?** Check your exact script's exit-code contract and separate `security finding` from `tool execution`.

## 17. Checklist Before Publishing DAST Results in CI/CD

- [ ] Campaign plan records target, build/commit, approved scope, and scan type.
- [ ] Mandatory/optional/not-applicable jobs listed with explicit completion criteria.
- [ ] ZAP launched and connected to the right target; never scanned login pages or wrong environments.
- [ ] Authentication verified via test accounts with matching roles and fixtures.
- [ ] API import, spider, passive scan, and active scan (if mandatory) carry start/finish traces.
- [ ] Passive queue drained properly after the final planned request.
- [ ] Never equate `100% spider` with `100% route–method–role–journey coverage`.
- [ ] Never equate report file existence or exit code 0 with `completed`.
- [ ] Timelines and sources documented whenever runs cancel, time out, crash, or disconnect.
- [ ] `Execution status`, `coverage status`, `auth/target health`, and `findings` reported separately.
- [ ] Confirmed alerts still triaged/remediated even on `canceled`/`partial`/`tool_error` runs.
- [ ] Untested cases logged `not-tested`/`blocked`, never counted as true negatives.
- [ ] Exit codes mapped accurately per tool/wrapper contract before enforcing gates.
- [ ] Retries controlled—never infinite, corrupting fixtures, or mixing distinct runs/commits.
- [ ] Active scanning limited strictly to authorized scope with load caps and data recovery.
- [ ] Artifacts/reports validated, stripped of cookies/tokens/PII, and stored with proper ACLs.
- [ ] CI/CD distinguishes `security gate failed` from `scan incomplete`, `canceled`, and `infrastructure/tool error`.
- [ ] Reports name owners, root causes, coverage gaps, and next verification actions.

**Key Takeaway:** A DAST run is **completed** only when mandatory steps of a **defined plan** finish validly; **partial** when the plan finishes incompletely; **canceled** when a confirmed stop event occurs; and **tool error** when the scanner or infrastructure fails technically. None of these labels replaces evaluating **coverage and vulnerabilities**. Only by cleanly separating execution, coverage, authentication, and findings can DevSecOps teams pair ZAP with Semgrep, CodeQL, and API tests for evidence-backed CI/CD decisions.
