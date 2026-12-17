# Policy for Handling Scanner Failures, Timeouts, or Unreachable Targets

## Lesson Objectives

A pipeline can turn green even when **no security scan actually completed**: the runner timed out, a rule had a syntax error, CodeQL failed to build its database, ZAP saw only the login screen, or the network to staging was down. If the system interprets **"no alerts"** from these situations as **"no vulnerabilities"**, the quality gate has equated **missing evidence** with **passing evidence**.

Conversely, blocking all engineering work over a transient scanning service outage can create pressure to disable scanners or grant unlimited exceptions. A sound policy must distinguish **security results**, **execution status**, **coverage**, and **release decisions**, with bounded retries, scoped exception authority, and an auditable recovery path.

This lesson belongs to the **Quality Gates** chapter of the **DEVSECOPS_SAST_DAST** module. The module aims to distinguish SAST from DAST, read and verify findings, handle false positives, and integrate Semgrep, CodeQL, and OWASP ZAP into CI/CD. This lesson focuses specifically on: **when a scanner fails, times out, or cannot connect, what must the pipeline do to still reflect risk accurately?**

After this lesson, you will be able to:

- Distinguish **detected vulnerability alerts** from **technical scanner failures** and **insufficient test coverage**.
- Design **completed / partial / failed / timed-out / unreachable / auth-incomplete / not-scheduled** statuses with clear semantics.
- Define **fail-closed, conditional fail-open, manual review, and break-glass** appropriate for PRs, releases, and scheduled scans.
- Diagnose Semgrep, CodeQL, and ZAP failures from runner, network, authentication, build, and report signals.
- Apply layered timeouts, bounded retries, backoff, and stop conditions when DAST may cause side effects.
- Design a **quality gate** driven by tool status, findings, coverage, policy, and evidence rather than exit codes alone.
- Produce scan reports containing revision, tool/ruleset, operation/file counts, unscanned scope, owner, and retest schedule.
- Write runbooks, test failure policies, and integrate controls into CI/CD.

## 1. Foundational principle: you cannot "pass" with a scan that did not run

A security check involves two independent questions:

1. **Did the scan execute the required portion completely?** This is *execution/completeness status*.
2. **Within what was inspected, are there any policy violations?** This is *security/policy assessment*.

If the first question has not been answered **yes**, the second question **cannot** be marked passing merely because the findings list is empty.

| Scenario | Execution status | Security conclusion permitted |
|---|---|---|
| Full scan, zero alerts under the executed ruleset | Completed | No findings observed **within the scanned scope/rules** |
| Full scan, verified alerts found | Completed | Apply policy based on actual impact |
| Rule parser error, scanner skipped many files | Partial or failed | **Insufficient basis** to conclude those files are safe |
| CodeQL build/extractor error, no analysis data created | Failed/incomplete | No valid SAST analysis for the affected scope |
| ZAP did not log in, received only HTTP 401/302 login | Incomplete auth | No evidence that protected APIs were tested |
| ZAP timed out halfway through operations | Timed out/partial | Results cover only executed portion; remainder unassessed |
| Staging temporarily unreachable | Unreachable | No DAST conclusion for that attempt |
| Deep scan not yet scheduled, not required for this PR | Not scheduled by policy | Do not mark as scanned; gate per defined obligations |

**"0 findings" is merely a count, not a security status.** If there is no output file, no valid credentials, no valid operations, or the job was cancelled, the system must state that explicitly.

### Three separate status axes

~~~mermaid
flowchart TD
    A["A SAST / DAST check run"] --> B["Execution: completed, failed, timed out, unreachable..."]
    A --> C["Coverage: files/rules/routes/roles actually tested"]
    A --> D["Findings: new, existing, verified, still unclear"]
    B --> E["Policy evaluator"]
    C --> E
    D --> E
    E --> F["Gate decision: pass / block / manual-review / not-evaluated"]
~~~

A scan can **succeed operationally** yet fail the security gate due to a severe bug. Conversely, a CLI command returning **exit 0** can still leave part of the scope unassessed. All three axes must be inspected rather than relying on a single green CI indicator.

## 2. Defining unified technical statuses

Tools name statuses, exit codes, and alerts differently. Organizations should define an **internal status model**, without assuming Semgrep, CodeQL, or ZAP natively understand the values below.

| Internal status | Definition | Can it count as a completed scan? |
|---|---|---|
| **NOT_SCHEDULED_BY_POLICY** | Check is not part of the obligations for the current event | No; may be valid for this event's gate |
| **QUEUED / RUNNING** | Pending or in progress | Not yet |
| **COMPLETED_NO_FINDINGS** | Required scope finished, zero findings reported | Yes, **within that scope only** |
| **COMPLETED_WITH_FINDINGS** | Required scope finished, findings reported | Yes, but security gate requires triage |
| **PARTIAL_RESULTS** | Partial evidence exists, but required operations/files/rules are missing | Insufficient for full gate |
| **FAILED_TOOL** | Scanner crashed, invalid rule config, no reliable output | No |
| **FAILED_BUILD_OR_EXTRACT** | Build or CodeQL database extraction/parsing failed | No for affected scope |
| **TIMED_OUT** | Exceeded budget; insufficient proof of completion | No, unless required scope was confirmed complete before timeout |
| **UNREACHABLE** | DNS/TLS/proxy/network/staging prevented connection | No |
| **INCOMPLETE_AUTH** | Invalid token/session/role or login failed | No for authenticated scope |
| **INCOMPLETE_SCOPE** | Failed to reach required files, languages, endpoints, methods, or roles | No |
| **CANCELLED** | Cancelled by user/orchestrator | No, unless completeness was verified |
| **STOPPED_FOR_SAFETY** | Halted due to out-of-scope/load/unexpected side-effect threshold | No; evaluate before retrying |

**Multiple statuses can occur together**, e.g., ZAP finds issues on public routes while hitting **INCOMPLETE_AUTH** on private routes. Retain **observations from what did run** alongside an **aggregate status PARTIAL_RESULTS + reason=INCOMPLETE_AUTH**—neither discard findings nor mark the whole run complete.

### Verdict statuses differ from technical statuses

- **TRUE_POSITIVE:** A finding violating policy that has been verified.
- **FALSE_POSITIVE:** Tool alerted, but the hazardous condition does not exist in the verified context.
- **NEEDS_INFORMATION:** Insufficient data to confirm or refute the finding.
- **RISK_ACCEPTED:** A real risk accepted with limits by an authorized owner.

Do not use **FALSE_POSITIVE** to label **a scanner failing to connect**, because no finding was evaluated; that is an execution/coverage incident.

## 3. Classifying scanner failure causes

Identify the root cause before retrying; a credential error requires fixing permissions, not retrying ten times.

| Category | Signals | Possible causes | First response |
|---|---|---|---|
| Tool/rule config | Unknown option, YAML parse error, invalid rule | Ruleset incompatible with version, config error | Stop and fix config; do not retry unchanged |
| Build/extraction | Compilation failed, extractor skipped files | Missing build dependencies, wrong build mode | Fix build/extractor, verify coverage |
| Runner/resources | OOM, disk full, process killed | Runner lacks CPU/RAM/disk, dataset too large | Collect logs, adjust budget/scope |
| Timeout | Per-step/job deadline exceeded | Scan too broad, slow target, deadlock | Record completeness, review budget and partitioning |
| DNS/network | Name resolution failure, no route, connection refused | DNS, firewall, egress, host down | Health/network preflight; do not widen permissions blindly |
| TLS/proxy | Certificate invalid, proxy auth failed | Wrong trust chain, proxy config, or expired cert | Verify cert/proxy, **do not disable TLS validation** |
| Target HTTP | 401, 403, 404, 429, 5xx | Wrong auth, wrong route, rate limit, app error | Classify by context; never infer from status alone |
| Session/role | Login redirect, expired token, missing role | Broken DAST auth script/session policy | Fix credential fixture and verify principal |
| Scan safety | Out-of-scope request, side effects, overload | Misconfigured redirect/crawler/active policy | Stop, notify owner, investigate safety |
| Report ingestion | Corrupt JSON/SARIF or missing artifact | Scanner failed to flush, publish step broke, schema drift | Do not treat "empty report" as clean; retain raw logs |

### Signals you must not jump to conclusions on

**HTTP 403** can mean authorization works correctly *for a specific principal*, or that the scanner used the wrong token. **HTTP 404** can mean the route does not exist, a different rewrite applies, or a resource is hidden per policy. **HTTP 429** signals rate-limit protection; do not speed up scanning to "push past" it. **HTTP 5xx** may be an environment fault and does not by itself prove a vulnerability.

Every signal must be checked against **the test plan's expectations**: which principal, which operation, which outcome is acceptable, and which side effects must be checked.

## 4. Reading Semgrep failures properly

Semgrep can emit:

- Findings matching rules on analyzed files.
- Errors/warnings from invalid rules, source parse failures, unsupported languages, skipped files, limits, etc.
- Process exit statuses that vary by invocation mode, options, and version.

**Do not hard-code "exit 0 = good security, exit 1 = scanner error."** In some modes, the tool returns nonzero because **findings violated policy** while the scan executed cleanly; nonzero can also mean a technical error. Read **the actual report format** together with logs and the pinned version's execution mode.

### Example result structure to distinguish

~~~json
{
  "tool": "Semgrep",
  "source_revision": "example-commit-a",
  "profile": "pr-fast-v2",
  "results": [
    {
      "check_id": "demo.javascript.raw-html",
      "path": "src/ui/message.js",
      "start": { "line": 18, "col": 3 },
      "extra": { "message": "Review HTML parsing sink" }
    }
  ],
  "errors": [
    {
      "type": "parse_error",
      "path": "src/api/new-feature.ts",
      "message": "Illustrative parse failure"
    }
  ]
}
~~~

**This is an illustrative summary structure**, not Semgrep's official JSON schema (specifically, tool/source_revision/profile are added for teaching). Having an alert in `message.js` **does not erase the parse error in `new-feature.ts`**. The gate must record:

- **Real rule finding** in the scanned file, needing triage.
- **Coverage gap** in the unparsed file, unable to conclude.
- Rule/profile version, required files, and tool/runner status.

### Procedure when Semgrep errors

1. Confirm **tool version** and profile/ruleset are properly pinned.
2. Separate **rule validation errors** from **source parse errors** and findings.
3. Identify which required files/languages were not analyzed.
4. If rule config is broken, fix configuration; do not retry unchanged to mask the pipeline.
5. If files are unsupported, update the ruleset or add an appropriate scanner/test; record a coverage gap.
6. On rerun, compare scope/ruleset and revision so disabling a rule is not reported as "fixed."

## 5. CodeQL: build/database failures differ from zero alerts

CodeQL requires analysis data built from source/builds for supported languages and modes. A run can fail at:

- Initialization / language detection.
- Source extraction or incompatible build mode.
- Incomplete build dependencies/environment.
- Database creation failure.
- Query failure, timeout, or resource exhaustion.
- SARIF generation/export or upload failure to the code scanning service.

### No SARIF does not mean "0 findings"

If CodeQL fails to build a database for a Java service, leaving an empty SARIF artifact or no artifact in the pipeline **does not prove the Java service is safe**. Verify:

1. Were required languages and modules extracted?
2. Did the build truly succeed (or was an appropriate build mode selected)?
3. Did the query suite finish without timed-out or skipped queries?
4. Which file were results written to, and is the format valid?
5. Did SARIF upload succeed and bind to **the exact commit**?

**A publish-only error** does not necessarily mean CodeQL analysis failed: the engine may have finished scanning while dashboard upload failed. However, if the gate requires **stored reports for audit**, a missing artifact still leaves that requirement unmet. **Separate analysis status from report-delivery status.**

### Examples

~~~text
CodeQL build       : FAILED
CodeQL queries     : NOT_RUN
SARIF generated    : false
Code scanning UI   : no new alerts
Conclusion         : INCOMPLETE_SAST (not PASS)
Next action        : repair build/extractor, rerun on same revision
~~~

Conversely:

~~~text
CodeQL build       : COMPLETED
CodeQL queries     : COMPLETED
SARIF generated    : true
Upload to UI       : FAILED
Conclusion         : ANALYSIS_COMPLETED / REPORT_PUBLISH_FAILED
Gate               : per audit policy; still store results safely
~~~

These are two illustrative scenarios, not native CLI output.

## 6. ZAP: unreachable targets, failed auth, and incomplete scans

For **DAST**, a "0 alerts" result also depends on whether the scanner **reached the right application** with **the right principal/operations**. Common failures:

| Scenario | Evidence | Suggested status |
|---|---|---|
| DNS fails to resolve staging hostname | Resolver/connect errors | UNREACHABLE |
| TCP refused / TLS failure | Connection/certificate error | UNREACHABLE or FAILED_ENV |
| Only login page received | 302, 401, 200 login HTML instead of expected JSON | INCOMPLETE_AUTH |
| Token revoked / role missing | 401/403 in a flow expected to be readable | INCOMPLETE_AUTH |
| API spec imported, but routes not invoked | Operation inventory unexecuted | INCOMPLETE_SCOPE |
| ZAP active scan ran partially then timed out | Missing progress/target coverage | TIMED_OUT + PARTIAL_RESULTS |
| Probe requests spiked 5xx/latency | Safety thresholds tripped | STOPPED_FOR_SAFETY |
| ZAP history has public and private routes, private hit login redirect | Invalid private coverage | PARTIAL_RESULTS + INCOMPLETE_AUTH |

### Passive scan, crawler, and active scan must be separated

- **Passive scan** analyzes already captured messages, typically without actively sending attack payloads.
- **Spider, AJAX spider, browser/API exploration** still send HTTP requests, so they require scope and request budgets.
- **Active scan** sends additional requests to probe for vulnerabilities; it must be approved for data-mutating or impactful endpoints.

**Passive processing completed** does not prove the full API was crawled. **Spider completed** does not prove role tests or active checks ran. Reports must record each stage's status and the routes/roles actually observed.

### Minimum preflight before DAST

1. Verify **exact scheme, host, port, environment, and deployment revision**.
2. Check a low-impact health endpoint; do not use any random 200 response as proof of the right app.
3. Log in with the test account and verify principal/role via an appropriate check endpoint.
4. Check one sample operation in authenticated scope receives the expected response type and synthetic data.
5. Confirm API inventory, host allowlist, redirect policy, and scan budget.
6. Confirm staging is not undergoing migration or load testing and has a fixture reset mechanism.
7. If preflight fails, mark **NOT_STARTED_DUE_TO_PRECHECK** or the corresponding error status; **do not start active scan**.

**Do not disable TLS certificate validation** or supply production tokens to "fix" connectivity errors. Fix CA/trust chains, proxies, DNS, or staging properly.

## 7. Timeouts: three deadline layers to distinguish

A timeout is not a single number:

| Layer | Examples | Meaning when expired |
|---|---|---|
| **Network operation** | Connect, DNS, TLS, response read | A request or operation failed to complete |
| **Scanner task** | Semgrep query, CodeQL analysis, ZAP spider/active phase | A phase may not have covered its scope |
| **CI job/workflow** | Total runner, container, deploy + scan budget | Orchestrator may kill all steps including cleanup |

### Layer timeouts hierarchically

~~~text
Per-connection budget  <  per-test / per-request budget
Per-test budget        <  scanner phase budget
Scanner phases         <  CI job budget
CI job budget          <  workflow / environment budget
~~~

Inequality signs illustrate **layering and reserving time for cleanup/reporting**; in real systems, parallel execution or retries can alter exact relationships. What matters is that **the job does not terminate before having a chance to write a failure manifest and clean up** when the environment allows.

### An illustrative budget calculation

Suppose an approved deep DAST window is **90 minutes**:

| Component | Budget |
|---|---:|
| Deploy and health/auth checks | 10 min |
| Crawl + traffic capture | 20 min |
| Approved active checks | 40 min |
| Evidence collection and reporting | 10 min |
| Cleanup and buffer | 10 min |
| **Total** | **90 min** |

If crawling takes 35 minutes, **do not silently steal 15 minutes from cleanup to run active checks**. Stop early, record incomplete coverage, and adjust schedules/budgets after review. This is a **policy design** example, not a default ZAP recommendation.

### When a timeout occurs

1. Record exact **phase**, timestamp, and count of files/queries/operations processed.
2. Check whether **the required subset** actually completed before the deadline.
3. Preserve observed findings and output a **labeled** partial report.
4. Stop/coordinate termination of child processes and in-flight requests; check whether they outlive the CI job.
5. Clean up fixtures, state/queues within granted permissions; retain minimal evidence.
6. Do not report PASS for unscanned portions; file a ticket/alert to rerun or partition appropriately.

## 8. When to retry and when never to retry automatically

**Retries apply only to transient failures and safely repeatable operations.** Do not auto-retry an entire DAST active scan or side-effecting operations without knowing whether the prior request completed.

| Scenario | Auto-retry? | Reason |
|---|---|---|
| Flaky network error on idempotent preflight GET health | Possible, bounded | Transient network issue |
| Registry/runner temporarily unavailable before scan starts | Possible per policy | No probe requests or data mutations sent yet |
| Semgrep rule parse syntax error | **No** | Retrying unchanged does not fix config |
| CodeQL missing deterministic build dependency | **No** before fixing | Deterministic fault requiring environment fix |
| ZAP lacks valid token/role | **No** before fixing auth | Repeating 401/403 does not increase coverage |
| HTTP 429 from staging | Stop/throttle, per owner | Never speed up to bypass rate limits |
| Scanner sent job-creating POST and lost response | **No auto-retry** | Side effect may have already occurred |
| Redirect outside allowlist detected | **No** | Scope/safety violation |
| Active DAST timed out mid-run across many operations | Only after review/reset | Partial side effects may remain |
| Invalid TLS certificate | **No** with same config | Fix trust chain; do not bypass validation |

### Bounded backoff

~~~text
Illustrative policy for idempotent health preflight:
  max_attempts = 3
  attempt_1 = immediate
  attempt_2 = after short delay with jitter
  attempt_3 = after longer delay with jitter
  on_exhausted = UNREACHABLE + alert + gate evaluation
~~~

Counts and delays are **design patterns**, not defaults for every scanner. Use exponential backoff + jitter for transient faults with an **overall deadline**, never retrying indefinitely. If a server hint like `Retry-After` is present, honor it only within bounds and policy.

**Do not retry "to get past the gate."** Retries handle transient faults, not hoping a tool randomly reports 0 findings.

## 9. Quality gate policy by mandatory level

A gate must not be coded as:

~~~text
if scanner_error:
    pass
~~~

nor reduced to:

~~~text
if scanner_error:
    stop_all_business_forever
~~~

Instead, define **mandatory levels** per check based on event, data, exposure, sensitivity, and release timing.

| Context | Sample policy when required scan errors | Action |
|---|---|---|
| Regular PR, mandatory critical SAST rules | **Block or required review** | Fix tool, rerun, or apply time-bound exception |
| Low-risk PR, deep DAST out of PR scope | **Not scheduled by policy** | Do not run DAST, do not report DAST PASS; keep cron/deep |
| PR touches authz/secrets/query builder, SAST incomplete | **Block** | Critical check unproven |
| Sensitive-data release, authenticated DAST unreachable | **Block release or authorized manual risk approval** | Restore staging and rerun |
| Nightly deep scan timed out, release not imminent | **Alert + remediation ticket** | Need not block unrelated PRs if policy allows, but do not mark deep scan complete |
| Critical hotfix, external scanner service outage | **Conditional break-glass** | Alternative controls, owner, expiry, mandatory retest |
| Scan hit STOPPED_FOR_SAFETY | **Stop and investigate** | Do not permit retries until safe |

**Fail-closed** means missing a **required** check prevents automatic release/merge. **Conditional fail-open** never means indefinite ignoring: it requires an explicit decision, compensating controls, an approver, an expiration, and a catch-up schedule. Depending on internal rules, high-impact changes may **disallow exceptions altogether**.

### Separating security verdict from gate decision

~~~mermaid
flowchart TD
    A["Event: PR / release / scheduled"] --> B["Determine required checks per policy"]
    B --> C["Check execution and coverage of each check"]
    C --> D{"All required checks finished with sufficient coverage?"}
    D -->|No| E["BLOCK / MANUAL_REVIEW per risk + policy"]
    D -->|Yes| F["Evaluate findings, triage, exceptions"]
    F --> G{"Confirmed issue above threshold?"}
    G -->|Yes| H["BLOCK or approved exception"]
    G -->|No| I["PASS within event scope"]
    E --> J["Recover / rerun / alternative controls"]
~~~

A new finding marked `NEEDS_INFORMATION` may trigger a review requirement rather than automatically counting as a true positive. But if the scanner **could not execute**, you cannot assign findings=0 and route straight to PASS.

## 10. Illustrative internal policy in YAML

~~~yaml
security_gate_policy:
  version: "example-policy-v1"

  events:
    pull_request:
      required:
        - check: "semgrep-fast"
          required_coverage: "affected-modules"
        - check: "security-unit-tests"
          required_coverage: "impacted-contracts"
      optional:
        - "zap-deep"
      on_required_incomplete: "block-or-approved-review"

    release_candidate:
      required:
        - check: "semgrep-fast"
          required_coverage: "release-affected-modules"
        - check: "codeql-full"
          required_coverage: "required-languages"
        - check: "zap-authenticated"
          required_coverage: "approved-critical-operations-and-roles"
      on_required_incomplete: "block"

    scheduled_deep:
      required:
        - check: "codeql-full"
          required_coverage: "required-languages"
        - check: "zap-approved-scope"
          required_coverage: "approved-inventory"
      on_required_incomplete: "alert-and-ticket"

  exceptions:
    enabled: true
    require:
      - "authorized-approver"
      - "documented-risk"
      - "compensating-check"
      - "expiry"
      - "mandatory-retest"
~~~

This is a **conceptual policy schema implemented by the team**, not a file natively understood by GitHub Actions, Semgrep, CodeQL, or ZAP. `required_coverage` items also need inventory definitions and actual verification, not merely attaching a string and assuming the scanner met it.

### Do not confuse "valid skip" with "neglected"

- **NOT_SCHEDULED_BY_POLICY:** The current event does not require that check, recorded in a versioned policy.
- **SKIPPED_DUE_TO_CONDITION:** The check should have run, but environment preconditions failed; mark incomplete if no alternative control exists.
- **SKIPPED_BY_UNKNOWN_REASON:** Orchestration or configuration bug; never treat as PASS.

For instance, if a PR only runs fast Semgrep per approved strategy, **scheduled CodeQL** may appear as not-scheduled; however, when release policy requires CodeQL, skipping it becomes an **incomplete required check**.

## 11. GitHub Actions workflow: ensuring the gate does not "swallow errors"

Example PR workflow with a scan step and a **separate result-evaluation step**. Scripts under `ci/security` are **hypothetical integration contracts that the project must build**, not built-in GitHub Actions or scanner commands.

~~~yaml
name: sast-quality-gate

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  sast-gate:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - uses: actions/checkout@v4

      - name: Preflight and select required profile
        run: ./ci/security/preflight-sast.sh

      - name: Run SAST and write execution manifest
        id: scanner
        continue-on-error: true
        run: ./ci/security/run-sast-with-manifest.sh

      - name: Evaluate technical status, coverage and findings
        if: always()
        run: ./ci/security/evaluate-gate.sh
~~~

### Why be careful with `continue-on-error`?

- **`continue-on-error: true`** lets the workflow proceed when the scanner step fails; use it **only to capture evidence and run the final gate evaluator**.
- **`evaluate-gate.sh`** must **exit nonzero** if the manifest is missing, the scanner was incomplete, issues exceed policy, or other conditions fail. If the gate script always exits 0, the pipeline has disabled protection.
- If **preflight fails**, the gate still runs via **`if: always()`** while the runner stays alive; it must recognize that the scan never executed.
- If **the entire job times out or is cancelled**, `always` and cleanup steps are not guaranteed to run. Terminal job failures must be enforced by branch protection/orchestrator; monitoring must detect **a missing manifest**.
- The workflow has only **`permissions: contents: read`**; if SARIF upload or PR comments are needed, grant write permissions **only to the specific job needing them**, never pipeline-wide by default.

**Warning:** The example uses `actions/checkout@v4` for readability. Production pipelines should **pin actions, scanner containers, and dependencies by verified SHA/digest**, protect workflow edits, and avoid running untrusted PR code with privileged accounts/secrets.

### `always` is not an absolute guarantee

The orchestrator can terminate due to timeout, runner crash, or manual cancellation. Therefore, **the existence of a complete status manifest** must be verified at the gate/branch-protection layer. If a mandatory output **does not appear**, the status must be **MISSING_RESULT** or failure/incomplete—never substitute a JSON file with an empty findings array.

## 12. Data contract between scanner and quality gate

Separate the **scanner adapter** from the **policy evaluator**. The adapter translates Semgrep/CodeQL/ZAP native output into normalized states with evidence provenance; the evaluator renders decisions under policy.

### 12.1. Sample manifest

~~~yaml
security_check:
  schema_version: "example-v1"
  run_id: "ci-demo-2026-052"
  tool: "CodeQL"
  tool_version: "pinned-version-example"
  profile: "release-java"
  source_revision: "example-commit-sha"

  execution:
    status: "FAILED_BUILD_OR_EXTRACT"
    phase: "database-create"
    started: true
    completed: false
    exit_code: 42
    retry_count: 0
    error_class: "build-dependency-missing"

  scope:
    expected_languages: ["java"]
    completed_languages: []
    required_modules: ["billing-service"]
    completed_modules: []
    required_queries_complete: false

  findings:
    parsing_complete: false
    count: null
    verified_high_risk_count: null

  artifacts:
    raw_log_ref: "restricted://ci-demo-052/codeql-log"
    sarif_ref: null
    ingestion_status: "not-started"

  policy:
    required_for_event: true
    gate_decision: "BLOCK"
    reason: "Required analysis did not complete"
    owner: "appsec-ci"
    next_action: "Repair build environment and rerun"
~~~

This is an **illustrative internal schema**, not CodeQL's native format. `exit_code: 42` is merely an example value showing exit code capture, **not a CodeQL exit code definition**. For unanalyzed runs, set **`findings.count: null`**, never `0`: zero can be misread as the scanner having scanned and found no alerts.

### 12.2. Fields that should not be omitted

| Field | Why important |
|---|---|
| run ID / event / timestamp | Distinguish scan runs, ensure traceability/audit |
| tool + version + profile | Explain rule/engine differences |
| source revision / deployment | Avoid pairing SAST from commit A with ZAP on build B |
| expected scope | Define **what the scan had to cover** |
| completed scope | Identify what was actually scanned |
| phase + exit/error class | Choose proper error handling |
| report parsing/delivery | Separate scan success from artifact ingestion failure |
| findings / triage status | Avoid conflating "has alerts" with "tool broke" |
| required-for-event + policy version | Know if the check is mandatory for this gate |
| decision + owner + next action | Assign an owner and accountability |

**A manifest is self-reported pipeline evidence**, not self-proving truth. Cross-check against **runner outcomes, original report sources, timestamps, file sizes, and inventory**. To prevent stale results, bind the manifest to the exact **run ID/commit/deployment** under evaluation.

## 13. Quality gate decision algorithm

An evaluator should follow a clear order:

1. Identify **event and policy version**, building the list of required checks.
2. Verify **each required check has a result for the right run/revision**.
3. Verify **execution status** is an eligible completed state.
4. Verify **required scope/coverage**, parser/extractor health, auth/session, and rule completion.
5. Confirm the report is valid and free of required integrity/ingestion failures.
6. Evaluate findings by **verdict, triaged risk, and active exceptions**.
7. Return **PASS/BLOCK/MANUAL_REVIEW/NOT_EVALUATED** with auditable reason codes.

### Illustrative JavaScript pseudocode

~~~javascript
const COMPLETE = new Set([
  "COMPLETED_NO_FINDINGS",
  "COMPLETED_WITH_FINDINGS"
]);

function evaluateSecurityGate(policy, observedChecks) {
  for (const required of policy.requiredChecks) {
    const result = observedChecks[required.id];

    if (!result || result.runId !== policy.runId) {
      return { decision: "BLOCK", reason: "MISSING_OR_STALE_RESULT" };
    }
    if (!COMPLETE.has(result.executionStatus)) {
      return { decision: "BLOCK", reason: "REQUIRED_SCAN_INCOMPLETE" };
    }
    if (!result.requiredCoverageMet) {
      return { decision: "BLOCK", reason: "REQUIRED_COVERAGE_MISSING" };
    }
    if (!result.reportValid) {
      return { decision: "BLOCK", reason: "RESULT_INTEGRITY_FAILURE" };
    }
  }

  if (policy.confirmedBlockingIssues.length > 0) {
    return { decision: "BLOCK", reason: "VERIFIED_RISK_OVER_THRESHOLD" };
  }
  if (policy.criticalFindingsNeedingReview.length > 0) {
    return { decision: "MANUAL_REVIEW", reason: "SECURITY_TRIAGE_REQUIRED" };
  }
  return { decision: "PASS", reason: "REQUIRED_CHECKS_SATISFIED" };
}
~~~

This is a **simplified model for explaining decisions**, not a production library. A real implementation must verify **policy authenticity, tool-result schemas, expected scope, exception approvals, artifact integrity, access controls, and other terminal states**. `MANUAL_REVIEW` **does not automatically allow merging** if branch protection requires a PASS check; an explicit policy approval step is needed.

### Why never count alerts alone?

~~~javascript
// UNSAFE: a missing report can be misinterpreted as zero alerts.
const alerts = result?.findings || [];
if (alerts.length === 0) {
  allowRelease();
}
~~~

If `result` is missing due to a scanner crash, this snippet creates an empty array and allows release. You must check **result exists, run ID matches, scan completed, coverage met, and report valid** before using findings.

## 14. Testing the quality gate like software

Gate policy must be tested by **simulating scanner outputs**, without intentionally breaking production or running hazardous active scans.

### Unit tests for mandatory scenarios

~~~javascript
test("missing required scan blocks release", () => {
  const policy = {
    runId: "run-test-001",
    requiredChecks: [{ id: "sast" }],
    confirmedBlockingIssues: [],
    criticalFindingsNeedingReview: []
  };

  expect(evaluateSecurityGate(policy, {})).toEqual({
    decision: "BLOCK",
    reason: "MISSING_OR_STALE_RESULT"
  });
});

test("timeout cannot be mistaken for clean scan", () => {
  const policy = {
    runId: "run-test-001",
    requiredChecks: [{ id: "sast" }],
    confirmedBlockingIssues: [],
    criticalFindingsNeedingReview: []
  };
  const checks = {
    sast: {
      runId: "run-test-001",
      executionStatus: "TIMED_OUT",
      requiredCoverageMet: false,
      reportValid: true
    }
  };

  expect(evaluateSecurityGate(policy, checks).decision).toBe("BLOCK");
});
~~~

These are Jest examples; real systems need fixtures covering many statuses and policy branches. Specifically test:

| Test case | Expected decision |
|---|---|
| Required scanner did not run, no artifact | BLOCK/MANUAL_REVIEW per policy; never PASS |
| Required scanner reports TIMED_OUT | Not PASS; preserve partial results |
| CodeQL queries did not run due to DB error | Not PASS |
| Semgrep reports parse error in required scope | Not PASS |
| ZAP reached only login page, missing authenticated coverage | Not PASS for authenticated gate |
| Scanner complete, no findings and coverage met | May PASS |
| Scanner complete, verified blocking issue | BLOCK |
| Scanner complete, unverified critical finding | MANUAL_REVIEW or BLOCK per policy |
| Deep scan not required on PR per approved policy | Record NOT_SCHEDULED_BY_POLICY; gate evaluates actually required checks |
| Report from an old commit | MISSING_OR_STALE_RESULT; do not reuse stale result |
| Artifact upload failed, analysis complete | Decide per audit/report requirements; do not mislabel scan failed |

### Bounded chaos tests

In a test environment, you can simulate:

- HTTP mock returning 503 or dropping connection before scanning.
- Expired test token or revoked role permissions.
- Parser receiving malformed JSON output.
- Simulated process exceeding deadline and being terminated cleanly.
- Report manifest missing required fields.
- Mock ruleset with syntax error, without touching production pipelines.

**Do not run destructive chaos on real staging** or send out-of-scope requests just to prove the gate fails. Unit/integration tests with mocks cover most orchestration logic.

## 15. Step-by-step scanner incident handling procedure

~~~mermaid
flowchart TD
    A["Scan error / timeout / unreachable"] --> B["Mark non-pass status and preserve evidence"]
    B --> C["Classify: tool, build, auth, network, timeout, or safety"]
    C --> D{"Transient fault and safe to retry?"}
    D -->|Yes| E["Bounded retry + backoff + deadline"]
    D -->|No| F["Fix config/credential/coverage or investigate"]
    E --> G{"Run completed fully?"}
    G -->|No| F
    G -->|Yes| H["Evaluate findings and policy gate"]
    F --> I["Owner + ticket + alternative control/approval"]
    I --> J["Rerun on exact revision/target"]
    J --> H
    H --> K["Record verdict, artifact, coverage, and next action"]
~~~

### Step 1 — Prevent inferring a clean result

As soon as a required scan fails, record the **technical status** and retain observed findings while marking **coverage incomplete**. Never set `count = 0` when the scanner returned no valid result.

### Step 2 — Collect logs selectively and identify blast radius

Record tool type, phase, exit code, timestamp, CI run, revision, target, error class, and executed scope. **Never print Authorization, Cookie, password, access token, private key, or customer data** into tickets. If HTTP logs hold secrets, store them in access-controlled storage and redact before sharing.

### Step 3 — Verify infrastructure/environment

For SAST: tool/ruleset version, workspace, build dependencies, memory/disk, parser/extractor. For DAST: DNS/TLS/proxy, host/scheme/port, deployment revision, health, auth roles, API inventory, rate/safety budget.

### Step 4 — Choose remediation

- **Clear misconfiguration:** Fix and rerun.
- **Transient network loss:** Bounded retry if idempotent.
- **Timeout from large scope:** Partition job or optimize build/queries while **preserving required coverage**.
- **Auth expired:** Refresh valid fixture/token, verify principal.
- **Active DAST caused impact or exceeded scope:** Stop and investigate before retrying.

### Step 5 — Apply policy gate and notify

If a required release check failed, **BLOCK or authorized MANUAL_REVIEW**. If a scheduled deep scan failed with no imminent release, create an **incident/task** with owner and deadline rather than blocking unrelated PRs if policy allows.

### Step 6 — Rerun, reconcile, and close

Rerun on the **exact source revision/deployment** or note differences; verify scope/roles, reports, and findings. Close the scanner incident only with proof the scan completed or an approved alternative decision—**never close because an alert disappeared from a dashboard**.

## 16. Incident roles and response timelines

| Group | Responsibility |
|---|---|
| Developer / repo owner | Fix source parser/build issues, verify code and regression tests |
| AppSec / security engineer | Manage rules/profiles, triage findings, define coverage requirements |
| Platform / CI owner | Runners, networking, secret injection, report artifacts, job schedules |
| Staging / service owner | Correct deployment, health/auth, fixtures, quotas, DAST safety |
| Release manager / risk owner | Release/exception decisions within delegated authority |

A **RACI or owner map** should be defined upfront: who gets alerted, who fixes, who approves exceptions, and who verifies catch-up scans. Avoid tickets sitting in "scanner flaky" with no clear owner.

### Example team-defined response tiers

| Incident group | Illustrative timeline | Priority |
|---|---|---|
| Required scan fails on imminent release candidate | Resolve before release | High |
| Critical PR scan blocked by broken scanner | Within PR review cycle | High |
| Scheduled nightly deep scan fails | Triage next business shift | Aligned with ops schedule |
| Reporting failure not affecting analysis but violating audit | Per internal compliance SLA | Depends on evidence retention requirements |

These are **illustrative SLAs**, not mandatory standards. Systems under regulatory mandates must follow approved organizational timelines, exception authorities, and release procedures.

## 17. Break-glass and compensating controls when scanning is impossible

Situations may arise where an urgent security hotfix must ship while an external scanning service is down. The right response is not **secretly deleting the job**, but an **emergency exception process**.

### Minimum criteria for break-glass

1. **Why must it ship now?** Document delay impact versus unscanned risk.
2. **Who has approval authority?** Reviewers should not self-approve their own changes if policy requires separation of duties.
3. **What alternative checks are feasible?** Two-person code review, unit/integration tests, a second scanner independent of the downed service, config checks, or targeted manual review.
4. **Limit change scope:** Hotfix only; do not bundle unrelated features under the exception.
5. **Expiration and mandatory catch-up:** Record deadline and owner; never leave exceptions open-ended.
6. **Post-release monitoring:** Watch health, errors, audit logs, and ready an appropriate rollback plan.
7. **Keep an audit trail:** Requester, approver, rationale, controls, scope, revision, and review date.

### Invalid exceptions

- Writing **PASS** for an unexecuted scanner just to clear a required check.
- Disabling branch protection or deleting workflows without recording a decision.
- Granting production secrets to untrusted PRs to "scan faster."
- Disabling TLS validation or network allowlists so DAST can connect.
- Running active ZAP scans on production without approval and safety bounds.
- Accepting exceptions with no owner, no expiry, or no retest task.

For certain systems or risk classes, **break-glass is disallowed**; internal policy may require waiting for scanner recovery. This lesson does not assume every organization permits exceptions.

## 18. Data security and trust provenance of scanner results

Tool incidents are not merely "red CI." Over-debugging can leak secrets:

- ZAP HTTP History can contain cookies, bearer tokens, and sensitive data.
- CI logs can print environment variables, signed URLs, or PII responses.
- JSON/SARIF artifacts can contain source snippets, internal paths, or usernames.
- Connection failures sometimes tempt operators to enable **verbose logging** in broadly readable places.

### Controls to enforce

| Area | Action |
|---|---|
| CI identity | Least privilege for runners/tokens; isolate untrusted PRs from secret-bearing jobs |
| Tool supply chain | Pin reviewed scanner/action/container versions/digests |
| Reports | Redact credentials/PII; apply RBAC, retention, and encryption |
| Configuration | Never pass secrets in CLI arguments prone to logging |
| Network | Strict scope/egress; never disable TLS checks to troubleshoot |
| Integrity | Bind artifacts to run ID, source SHA, tool/ruleset versions |
| Exceptions | Audited workflow for approvals and baseline edits |

To debug a network error, you usually need only **HTTP status, request ID, mock/allowed hostname, timestamp, and exception class**; never copy raw tokens or user payloads.

## 19. Monitoring gate quality and scanner reliability

If scanners fail frequently, developers lose trust and look for ways around them. Teams must measure **reliability** alongside **security effectiveness**.

| Metric | Suggested definition |
|---|---|
| **Required-scan completion rate** | Required scans completing full scope / total required scans |
| **Timeout rate** | Runs hitting deadline / total runs in same profile |
| **Unreachable/auth failure rate** | Runs failing network or auth / total DAST runs |
| **Mean time to restore (MTTR)** | Time from detecting scanner failure to next valid scan |
| **False-positive rate** | Alerts concluded FP / sufficiently triaged alerts |
| **Coverage gap age** | Days required modules/operations have lacked sufficient scanning |
| **Manual override frequency** | Overrides by event and owner |
| **Retest completion rate** | Issues validly retested / issues due for retest in period |
| **p50/p95 scan duration** | Scan duration per profile/runner for setting budgets |

Do not use **"green build rate"** to represent coverage if optional checks are skipped. A downward trend in findings can reflect ruleset drift or broken auth rather than improved security.

### Long-term improvement actions

- Recurring timeouts: optimize build/database, partition scope sensibly, scale resources based on measurements.
- Flaky auth: fix fixture lifecycles, token refresh, and readiness checks.
- Rule parse errors: validate rulesets in CI before scanning source.
- ZAP hitting 429/5xx: lower concurrency, isolate scan environments, tune budgets with the owner.
- Report ingestion errors: stage artifacts safely and retry only the idempotent publish step rather than re-running active scans needlessly.
- Rising exceptions: review scanner quality and gate design instead of letting exceptions become the norm.

## 20. Case study exercise: seven runs, seven different decisions

Suppose a project has this policy:

- On **PR**: Fast Semgrep and security unit tests are required; full CodeQL is scheduled.
- On **release candidate**: Semgrep, CodeQL, and authenticated DAST coverage for critical APIs are all required.
- On **scheduled deep**: Failures must alert/create tickets; need not block unrelated PRs before release unless policy specifies otherwise.

Hypothetical results:

| ID | Event | Observation |
|---|---|---|
| R-01 | PR | Semgrep ran fully, 0 findings, unit tests passed |
| R-02 | PR | Semgrep reported 2 findings, one JavaScript file failed to parse |
| R-03 | PR | Full CodeQL did not run because it is outside PR policy; Semgrep and tests passed |
| R-04 | Release | CodeQL database build failed, no SARIF produced |
| R-05 | Release | ZAP saw only login page, 0 alerts, ADMIN auth role unverified |
| R-06 | Scheduled deep | Staging returned 503 during preflight; active scan did not start |
| R-07 | Release | Semgrep/CodeQL/ZAP completed full scope, but one verified issue exceeds policy threshold |

### Questions

1. Can R-01 PASS, and how must its security claim be bounded?
2. For R-02, can the two findings be treated as the complete SAST result?
3. Is R-03 a "CodeQL PASS"?
4. For R-04, can the dashboard's "no new alerts" allow the release?
5. Does R-05 prove ADMIN APIs were tested?
6. For R-06, should active scan be retried immediately and marked clean?
7. Is R-07 a scanner failure or a security gate failure?
8. If this is an urgent hotfix and the release cannot wait, which process applies?

### Reference answers

**1.** Can PASS **within PR policy scope**, provided commit/ruleset and coverage are valid. Do not claim the entire product is safe; deep scan remains on schedule.

**2.** Not yet. Record findings from scanned files **and** the coverage gap from the parse error. If the file is in required scope, the gate must block or require review per policy.

**3.** No. CodeQL is **NOT_SCHEDULED_BY_POLICY** on this PR; the PR can PASS based on its actual obligations, but never mark CodeQL as tested.

**4.** No. Build/database failure leaves CodeQL as **INCOMPLETE_SAST**; missing SARIF/findings is not a clean result.

**5.** No. ZAP is **INCOMPLETE_AUTH**; fix session/role fixtures and retest critical operations.

**6.** Do not auto-run active scan. Preflight hit 503, so verify staging readiness and load; mark **UNREACHABLE/FAILED_ENV**, alert, and perform bounded rerun once safe conditions return.

**7.** It is a **security gate failure**: scanners completed and detected a verified policy violation. Never label it a tool failure to bypass the risk.

**8.** Use only **policy-permitted break-glass**, with approval, risk/compensating controls, scope, expiry, and retest; if policy prohibits it, do not release past the gate.

### Extended exercise

Create a gate policy table with columns:

~~~text
Event | Required check | Expected scope | Execution result
Observed coverage | Findings verdict | Retry eligible?
Decision | Owner | Approval | Next action | Retest deadline
~~~

Then add a scenario where **the runner is cancelled before writing a manifest** and prove the evaluator returns **MISSING_RESULT**, not PASS.

## 21. Common mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| No report → findings = [] | Pipeline stays green even if tool died | Missing report = incomplete/failure |
| Relying solely on exit 0/1 | Confuses findings with technical errors | Read tool mode, report, and execution metadata |
| Semgrep parse error yet reported clean | Missed files | Check source/required coverage |
| CodeQL failed to build DB yet UI shows 0 alerts | No real analysis | Block required check, fix extractor/build |
| ZAP hit login page only yet marked "scan complete" | Auth route flaws missed | Principal/auth preflight and operation coverage |
| Timeouts treated as "no findings" | False assurance | TIMED_OUT + partial results + rerun |
| Retrying every failure 5 times | Wastes time / mutates data | Retry transient, idempotent operations with deadline |
| Retrying POST when response dropped | Duplicate side effects | Inspect state/fixtures first; review |
| Switching staging URL to HTTP to silence TLS errors | Reduces security | Fix certificates/trust/proxy properly |
| Speeding up after HTTP 429 | Causes overload past limits | Stop/throttle, coordinate with owner |
| Disabling active scan on production without recording skip | Misrepresented scope | Transparent NOT_SCHEDULED_BY_POLICY |
| `continue-on-error` without a final gate | Swallows scanner errors | Mandatory gate evaluator decision |
| Treating `always` step as guaranteed to run | Runner crash/timeout can still skip it | Required check + missing-manifest detection |
| Not pinning revision/artifact | Stale scan reports used | Bind run ID, commit, deployment digest |
| Treating false positives as tool errors | Wrong incident handling | Finding triage differs from execution handling |
| Indefinite overrides | Gate permanently disabled | Approver, expiry, compensating controls |
| Printing tokens to debug ZAP | Secrets leaked in CI artifacts | Redact plus RBAC/retention |
| Reporting alert counts without coverage | Misleading security posture metrics | Completion/coverage/error metrics |

## 22. Quality gate operations checklist

**Statuses and policy**

- [ ] Distinct statuses exist for completed, partial, failed, timeout, unreachable, incomplete auth/scope, and not-scheduled.
- [ ] Separate execution, coverage, findings, gate decision, and remediation.
- [ ] Required checks are defined per PR/release/scheduled/critical hotfix.
- [ ] Incomplete required scans never auto-convert to PASS.
- [ ] Never assign `findings=0` to runs lacking qualifying data.
- [ ] False positives and accepted risks have separate workflows from tool failures.

**Tools and environment**

- [ ] Semgrep: verify rule validation, source parse errors, scanner status, coverage.
- [ ] CodeQL: verify database/extraction, query completion, SARIF/report delivery.
- [ ] ZAP: verify staging host, exact deploy, auth roles, API operations, target scope.
- [ ] Timeouts for network, scanner phase, and CI job reserve time for reporting/cleanup.
- [ ] Retries classify transient/idempotent cases, apply backoff, limits, and stop conditions.
- [ ] Never disable TLS validation, widen network scope, or use production secrets to fix scanners.

**CI/CD and reporting**

- [ ] Pipeline binds tool/version/ruleset, source revision, deploy digest, and run ID.
- [ ] Manifest follows schema with expected/completed scope and failure/partial indicators.
- [ ] Gate checks manifest existence, exact revision, integrity, and coverage before findings.
- [ ] If `continue-on-error` is used, a final gate step enforces the proper decision.
- [ ] Cancelled/timed-out runners or missing artifacts are detected by monitoring.
- [ ] Owners and alerts exist when scanners or scheduled runs fail to finish.
- [ ] Artifacts mask tokens/PII with retention and access controls.
- [ ] Untrusted PRs never run with privileged credentials/permissions.

**Remediation and verification**

- [ ] Logs capture phase, error class, and next action—not just "scanner flaky."
- [ ] Retry only when safe; active DAST uses fixtures, request budgets, and cleanup.
- [ ] Mechanism exists to rerun on exact commit/deploy/rule/role with proven scope.
- [ ] Exceptions/break-glass require approval authority, expiry, and compensating controls.
- [ ] Scanner incidents close only once assessment completes or an approved alternative decision is recorded.
- [ ] Track required completion, timeout/auth failure rates, MTTR, and coverage gaps.

## Key Takeaways

**A quality gate must never treat a failed scanner as a safe application.** Semgrep can miss files due to parse/rule errors; CodeQL can fail to create a database or export SARIF; ZAP can fail to connect, fail to authenticate, or scan incompletely. In every case, separate **execution status**, **coverage**, **findings**, and **gate decision**. Retry only transient errors when safe, stop when exceeding scope or load, fix misconfigurations at their root, and rerun on the exact revision. For required checks, hold **BLOCK/MANUAL_REVIEW** until sufficient evidence or an approved exception exists; for scheduled checks, assign an owner/alert and restore coverage. A trustworthy CI/CD pipeline not only finds vulnerabilities with Semgrep, CodeQL, and ZAP—it **proves that the checks themselves actually took place**.
