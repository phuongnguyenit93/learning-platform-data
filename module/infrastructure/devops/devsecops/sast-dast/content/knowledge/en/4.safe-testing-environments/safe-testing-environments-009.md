# Preparing Logging, Monitoring, and Emergency Stop Mechanisms

## 1. Why Does a Security Scan Need Observability and Emergency Stop Controls?

Suppose a DevSecOps team runs a DAST scan on staging with OWASP ZAP. For the first few minutes, responses look normal. Then API latency spikes, requests begin returning `429` or `503`, the email queue swells, and several test records are altered. If the team simply waits for the tool to finish before reading the report, they may discover the incident far too late.

Active security scanning is a form of **deliberate traffic generation against a running application**. Payloads can trigger rare code paths, cause side effects, overload databases or downstream dependencies, and pollute operational logs. Even spidering or passive scanning over discovered URLs still issues HTTP requests and can hit side-effect features if the application is improperly designed.

In the **DEVSECOPS_SAST_DAST** module, learners study how to pair **SAST** (static source analysis) with **DAST** (dynamic runtime testing), read and verify alerts, triage false positives, and integrate tools like **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. This lesson in the **Safe Testing Environments** chapter focuses on the operational readiness needed to monitor scans, control impact, and stop rapidly when risks emerge.

Three capabilities to prepare **before** starting:

1. **Logging:** records who ran the scan, which requests reached which layers, how the system responded, and what data changed.
2. **Monitoring and alerting:** surfaces anomalies early—such as rising load, error spikes, unexpected jobs, or affected business functions.
3. **Emergency stop / kill switch:** gives on-call operators or automation a reliable way to halt *new requests*, block the scan source if needed, and verify in-flight side effects have subsided.

### Learning Objectives

After this lesson, you will be able to:

- Identify minimum required log fields across the scanner, reverse proxy/API gateway/WAF, and application.
- Select traffic, latency, error, resource, and business side-effect metrics to monitor.
- Propose alert thresholds and auto-stop conditions grounded in the environment’s **baseline**.
- Execute an orderly stop sequence: halt new requests, block automatic restarts, protect the target, track in-flight work, and verify recovery.
- Build checklists, runbooks, and CI/CD policies ensuring every SAST/DAST run has clear evidence and accountable ownership.

## 2. Comparing Operational Impact Between SAST and DAST

SAST and DAST carry distinct operational risk profiles.

| Aspect | SAST with Semgrep/CodeQL | DAST with ZAP or Similar Tools |
|---|---|---|
| Subject of work | Source code, dependencies, and program representations during analysis. | Running application over HTTP/API/UI. |
| Primary resource consumption | CPU, RAM, disk, build time, runner quotas. | Scanner resources **plus** target web/app/database/network/supporting services. |
| Direct business impact | Typically low when only analyzing code; accompanying build scripts carry their own risks. | Can create, edit, or delete records; send emails/SMS; trigger payments; grow queues; alter sessions. |
| Signals to monitor | Scan duration, runner CPU/RAM/disk, extractor errors, pipeline logs, finding counts. | Request rate, 4xx/5xx, latency, backend resources, DB, queues, business side effects, WAF/gateway logs. |
| Primary stop controls | Cancel analysis process/job, cap resources, preserve partial results. | Stop emitting requests, block job restarts, rate-limit or block scan source at ingress, verify downstream effects. |

**SAST is not automatically “zero risk”:** some analyses require compiling code or running build scripts. Treat untrusted source code, build scripts, and dependencies as elements requiring runner isolation. However, the focus of this lesson is the direct runtime impact caused by DAST.

## 3. Mapping Observability Before Execution

A scan may traverse CDNs/WAFs, reverse proxies, API gateways, and multiple services. Reading only ZAP logs tells you what the scanner received, not whether requests reached the backend. Reading only service logs misses requests blocked at the WAF.

```mermaid
flowchart LR
    CI["CI / operator"] --> SC["ZAP scanner"]
    SC --> EDGE["WAF / proxy / gateway"]
    EDGE --> APP["Staging app"]
    APP --> DB[("Test database")]
    APP --> Q["Queues / external sandboxes"]
    SC -. "scan_id + requests" .-> OBS["Logs, metrics, traces"]
    EDGE -. "HTTP + policy" .-> OBS
    APP -. "business events" .-> OBS
    DB -. "health / changes" .-> OBS
    Q -. "side effects" .-> OBS
    OBS --> ALERT["Alerts + stop decision"]
    ALERT -. "kill switch" .-> CI
```

When mapping observability, document:

- **Entry points:** URLs, environment, DNS, public routes, hosts/proxies, API endpoints.
- **Request path:** layers that can respond independently, rewrite, redirect, cache, or rate-limit.
- **Dependencies:** databases, caches, message queues, email/SMS, webhooks, payments, partner systems.
- **Monitoring data sources:** metrics, application logs, proxy, WAF, API gateway, traces, business audit/ledgers.
- **Stop points:** people or jobs authorized to kill the scanner, cancel CI triggers, and enforce limits on the test environment.

For asynchronous backends, an HTTP `200` may simply mean *enqueued*. Track queue depth and completed/failed job counts to understand the true downstream effect of a scan.

## 4. What Logs Must Be Kept for Accurate Investigation?

### 4.1. Scanner-Side Logs

Tag each scan with a unique **scan ID** linked to the application version under test. Recommended metadata:

| Field | Purpose |
|---|---|
| `scan_id` | Groups all telemetry produced by a single scan run. |
| `target_environment`, `base_url` | Identifies the authorized environment and surface. |
| `build_sha`, `scanner_version` | Records exact app build and tool version used. |
| `scan_mode` | Distinguishes passive/baseline, active, authenticated scan, and API workflow tests. |
| `scope_policy` | URL scope, methods, excluded features, and approved load limits. |
| `started_at`, `finished_at` | Correlates events and any impacted timeframe. |
| `operator` or `run_owner` | Accountable person for stop decisions, investigation, and recovery sign-off. |
| `job_id`, `runner_id` | Identifies CI runner/container/process. |
| `stop_reason`, `stop_actor` | Records emergency stops, alert-triggered stops, or normal completion. |

Store timestamps in **UTC with explicit timezone markers** and synchronize clocks across components; otherwise correlating requests across WAF, gateway, and app becomes error-prone. You may convert to local time for operator display, but keep stored timestamps consistent.

Illustrative scan-level log entry:

```json
{
  "event": "security_scan_started",
  "scan_id": "stg-scan-20261207-01",
  "target_environment": "staging",
  "base_url": "https://staging.example.test",
  "build_sha": "abc1234",
  "scanner": "OWASP ZAP",
  "scan_mode": "baseline",
  "run_owner": "devsecops-oncall",
  "started_at": "2026-12-07T10:00:00Z",
  "request_budget": 500,
  "max_requests_per_second": 2
}
```

The values `500` requests and `2` requests/s are **illustrative parameters**, not universal safe limits. Choose them based on environment capacity and baseline. `request_budget` and `max_requests_per_second` are operational metadata/policy fields implemented by the team: an arbitrary ZAP command does not enforce them automatically.

### 4.2. WAF, Proxy, Gateway, and Backend Logs

Record at minimum fields useful for correlation:

- Timestamp, `request_id` or `trace_id`, HTTP method, normalized route, status code, and processing duration.
- Request source verified at a **trusted layer**; test account/role or hashed ID when needed.
- Handling layer and applied policy/rule—e.g., WAF allow/block, gateway auth denial, application error.
- Service/instance name, backend build/version, upstream status, and upstream latency if visible to the proxy.
- Triggered business event types, such as `order_created`, `payment_requested`, `message_queued`, `object_deleted`.

A **sanitized** JSON log line might look like:

```json
{
  "timestamp": "2026-12-07T10:00:02.460Z",
  "environment": "staging",
  "scan_id": "stg-scan-20261207-01",
  "request_id": "req-2048",
  "component": "api-gateway",
  "route": "/api/orders/{id}",
  "method": "GET",
  "status": 403,
  "duration_ms": 18,
  "decision": "authorization_denied",
  "upstream_reached": false
}
```

Not every product attaches `scan_id` automatically. Design a trustworthy correlation mechanism: for instance, the scan runner sends a **non-secret identification header** that an authenticated ingress normalizes into an internal observability tag. Allowing arbitrary clients to spoof scan labels corrupts metrics; never use a client-supplied scan ID to **bypass authorization, WAF rules, or rate limits**.

### 4.3. Do Not Log Sensitive Data Beyond Investigation Needs

DAST traffic carries tokens, session cookies, user records, and payload-like inputs. Writing raw requests/responses into CI artifacts turns them into leak sources.

Apply these controls:

1. **Mask/redact** `Authorization`, `Cookie`, API keys, secrets, session IDs, and personal data before writing logs/reports.
2. Prefer **route templates** (e.g., `/users/{id}`) over URLs containing sensitive IDs; skip full request bodies unless needed.
3. Separate **business audit logs** from short-retention debug logs; enforce role-based read access.
4. Set retention, encryption, access, and deletion policies for artifacts per organizational standards.
5. Inspect scanner outputs too: SARIF/JSON/HTML files from Semgrep, CodeQL, or ZAP can contain code snippets, internal hostnames, URLs, request evidence, or sensitive strings.

When raw evidence is genuinely required for investigating a severe bug, store it in a restricted vault and share only redacted excerpts in tickets.

## 5. What Should Be Monitored During a Scan?

Do not watch only the scanner’s status. Monitor **the sender, ingress, backend, and side effects**.

| Metric Group | Examples to Observe | Meaning for the Scan |
|---|---|---|
| **Traffic** | Requests/s per scan source, concurrent connections, endpoint counts, body sizes | Reveals actual load and sudden spikes. |
| **Latency** | p50/p95/p99 latency on key endpoints and business flows | Detects performance degradation or overload. |
| **HTTP errors** | 5xx rate, timeouts, 502/503/504, 401/403/429 by endpoint and source | Separates service failures from WAF blocks, auth errors, or rate limiting. |
| **Resources** | CPU, RAM, connections, DB pool, I/O, disk, failing replicas | Shows whether infrastructure hits capacity ceilings. |
| **Database** | Slow queries, lock waits, deadlocks, transaction retries, write counts | Reveals pressure on data persistence. |
| **Asynchronous** | Queue depth, consumer lag, message retries, dead-letter count, email/SMS job count | Catches side effects continuing after HTTP requests finish. |
| **Perimeter security** | WAF blocks/challenges, gateway auth denials, rate-limit hits | Shows if the scanner is blocked and losing coverage. |
| **Business** | Orders created/cancelled, simulated charges, notification events, deleted rows | Detects unwanted side effects even when HTTP returns 2xx. |
| **Test progress** | Requests sent, runtime, endpoints covered, skipped/failed requests | Prevents confusing “scan finished” with “adequately tested.” |

For instance, a gateway `429` shows **rate limiting is working**, not a backend 5xx crash. Yet if 80% of scanner requests receive `429`, DAST coverage is heavily degraded. Track two separate questions: *is the environment safe?* and *are scan results still meaningful?*

### 5.1. Choosing Baselines and Alert Thresholds

A **baseline** is the environment’s normal operating profile under comparable conditions: same configuration, version, data, and background load. Before scanning, measure metrics over a representative window and note any pre-existing anomalies.

No universal threshold like “p95 under 500 ms” or “5xx under 1%” fits every app. Base thresholds on **SLOs**, load capacity, action criticality, and differences between staging and production.

Define at least three tiers:

| Tier | Example Signal | Action |
|---|---|---|
| **Observe (info)** | Planned traffic rise, expected WAF blocks on test payloads | Record and continue monitoring. |
| **Warning** | p95 rises significantly above baseline, steady queue growth, requests nearing budget | Throttle down or pause to investigate; never ramp up scan intensity. |
| **Stop immediately** | Critical endpoint outage, out-of-scope data mutation, real payment/notification triggered, guardrail breached | Activate kill switch, preserve evidence, monitor recovery. |

Express stop thresholds as verifiable conditions with **observation windows** to avoid reacting to tiny sample sizes. Illustrative policy example, applicable only after tuning:

```yaml
# Operational policy example; not ZAP configuration syntax.
scan_guardrails:
  max_duration_minutes: 20
  max_total_requests: 500
  max_rps: 2
  warning:
    p95_latency_ms_over_baseline_multiplier: 2.0
    duration_seconds: 60
  stop:
    critical_endpoint_unavailable: true
    unexpected_external_side_effects: true
    database_connections_over_safe_limit: true
    sustained_server_error_rate_over_approved_threshold: true
```

These values illustrate **policy expression**. YAML keys and flags **will not enforce themselves** without an orchestrator/monitor implementing them. Dangerous side effects may require halting **immediately on a single verified event**, whereas latency or 5xx rates typically use an agreed observation window and threshold.

### 5.2. Separating Scan Impact from Pre-Existing Failures

If staging already had 5xx errors before the scan, do not blame ZAP for every error. Investigate chronologically:

- Compare pre/during/post baselines and whether errors drop when scan traffic slows or stops.
- Segment metrics by source/scan ID or test account whenever possible instead of jumping from aggregate totals.
- Check concurrent deployments, cron jobs, batch tasks, or dependency outages.
- Inspect logs/traces to pinpoint which endpoints and services actually failed.

The purpose of monitoring is **safe detection and response**—you do not need complete root-cause proof before stopping when signs of serious impact appear.

## 6. Designing Emergency Stop Mechanisms

A reliable kill switch specifies **who has authority to trigger it**, **where the button/command lives**, **how to confirm it took effect**, and **whether the scan could auto-restart**.

### 6.1. Stop Layers and Order of Execution

```mermaid
flowchart TD
    A["Risk detected or stop decided"] --> B["Record scan ID, timestamp, reason"]
    B --> C["Stop scanner job / process"]
    C --> D["Prevent retries, schedules, and workflow restarts"]
    D --> E{"New requests still arriving?"}
    E -- "Yes" --> F["Block dedicated scan source at entry point per runbook"]
    E -- "No" --> G["Monitor in-flight requests and side effects"]
    F --> G
    G --> H{"System stable and side effects cleared?"}
    H -- "No" --> I["Incident response, recover data/queues if needed"]
    I --> G
    H -- "Yes" --> J["Preserve evidence, close incident, set resume conditions"]
```

**Layer 1 — Stop at the source:** cancel the CI job, stop the scanner container/process, or flip the orchestrator to “paused/stopped.” Fastest step with narrowest blast radius.

**Layer 2 — Prevent restarts:** disable associated schedules/automations, cancel queued jobs, and check retry configs and other runners. Killing one container fails if CI immediately spawns a retry.

**Layer 3 — Block dedicated scanner traffic:** if traffic persists or runner control is lost, operators can apply a temporary rule at the gateway/WAF/firewall or revoke test credentials *strictly for that scan’s identity*, following the prepared runbook. Avoid blocking the entire system or impacting real users.

**Layer 4 — Verify downstream effects:** requests already accepted by the backend may still be running; transactions, queues, or emitted webhooks can keep producing effects. Stopping the scanner **does not undo already-processed requests**.

**Layer 5 — Recover and clear for rerun:** restart only after confirming root cause, restoring needed test data, adjusting scope/limits, and getting authorized sign-off per team policy.

### 6.2. Runbooks Must Not Depend on One Person

On-call readiness needs at minimum:

- **Scan owner:** watches dashboards and holds authority to hit stop.
- **Environment operator:** holds permissions to kill jobs, block scanner traffic, and inspect services/DB/queues.
- **Communication channel:** designated channel for stop notices and incidents, with backup contacts if primaries are unavailable.
- **Runbook with exact commands:** commands/UI steps to stop the scanner, disable triggers, revoke test credentials, and verify new scan requests drop to 0.
- **No-auto-resume rule:** never resume while an incident remains open or guardrails have not returned to baseline.

Never place the sole kill switch inside a dashboard that becomes unreachable when the target system is overloaded. Maintain control commands independent of the application under test.

### 6.3. Example: Stopping a ZAP Container

Suppose the team starts a named ZAP container in an authorized test environment:

```bash
# Example Baseline Scan only against an authorized isolated staging target.
docker run --rm --name zap-scan-lab \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test -r zap-report.html
```

From another operator terminal, stop **this specific scanner container**:

```bash
# Stop the named container belonging to this exact scan.
docker stop zap-scan-lab

# Verify the container is no longer running (may already be removed by --rm).
docker ps --filter "name=zap-scan-lab"
```

These commands require access to the Docker host running the scanner. `docker stop` sends a graceful stop signal with a timeout before killing the process; it **does not cancel requests already at the server, stop jobs on other runners, or prevent CI retries**. With `--rm`, the stopped container disappears from container lists.

Equivalently, in CI job-container pipelines or Kubernetes, operators need **stop commands specific to that workload orchestrator**; do not assume a local `docker stop` stops a remote pod. Rehearse stop commands on a small environment beforehand.

### 6.4. “Safe Stop” Differs from “Shut Down Everything”

A kill switch can act on different components:

| Scope | Desired Action | Risk If Overly Broad |
|---|---|---|
| Scanner | Stop sending requests from current scan. | Losing unflushed logs or final exit state on abrupt kill. |
| CI/scheduler | Cancel queued jobs and disable related retries. | Accidentally blocking normal build workflows. |
| Gateway/WAF | Block scanner source/identity when source control fails. | Blocking legitimate traffic if rules use shared IPs. |
| Test credentials | Revoke scanner account tokens/keys. | Breaking other test runs if credentials are shared. |
| App/DB/queues | Monitor and selectively clean side effects per runbook. | Destroying data, dropping messages, or corrupting state by wiping whole queues/DBs. |

**Never use wiping a DB, purging queues, or shutting down all services as a default “scan stop button.”** If a real incident requires recovery, follow incident response procedures and verified backup/rollback plans.

## 7. Automated Stop Controls in CI/CD

In automated pipelines, manual stops are necessary yet insufficient. Nightly or release-triggered scans often run when nobody is actively watching a dashboard.

### 7.1. Minimum Guardrails for Every DAST Job

1. **Scope allowlist:** permitted URLs, environment, accounts, and methods only; exclude inappropriate side-effect endpoints.
2. **Timeouts:** max job runtime and per-connection timeouts.
3. **Request budgets and concurrency:** request/rate caps aligned with system capacity, enforced in the tool or execution coordinator.
4. **Health checks:** check critical services/endpoints before and during scanning.
5. **Circuit breaker:** when metrics breach approved stop thresholds, cancel the scan and suppress retries.
6. **Do not infer load safety from scanner output:** a completed report file does not prove the app stayed healthy.
7. **Artifacts and audit trail:** record start/end times, stop reason, request counts, coverage, and sanitized reports.

### 7.2. Orchestrator Pseudocode with Kill Switch

This is **pseudocode**, not a ZAP API or directly runnable script:

```text
load approved_scope, scan_limits, monitor_queries
assert target == approved_staging
assert health_checks_pass()
ensure scan_id and stop_owner are recorded

start_scanner(scan_id, scope, request_budget, rate_limit)

while scanner_is_running():
    metrics = observe_target_and_scanner(scan_id)
    if unexpected_real_world_side_effect(metrics):
        emergency_stop("unexpected side effect")
        break
    if critical_health_failure(metrics):
        emergency_stop("critical health failure")
        break
    if limits_exceeded_for_required_window(metrics):
        emergency_stop("guardrail exceeded")
        break

emergency_stop(reason):
    cancel_scanner_and_queued_jobs()
    disable_automatic_retries_for_scan(scan_id)
    if requests_continue_from_scan_source():
        invoke_preapproved_edge_block_for_scan_source()
    record_stop_and_preserve_sanitized_evidence(reason)
    verify_no_new_scan_requests()
    verify_inflight_work_and_business_side_effects()
    alert_owner_and_environment_operator()
```

Reliability of this control loop depends on **metric ingestion latency**, real job-cancellation ability, and source control. Monitoring that alerts without wiring to a stop action is not an *automatic kill switch*. If critical monitoring telemetry drops out, safety policy should decide upfront whether to pause or abort execution.

### 7.3. Distinguish Three Key Outcomes

| Status | Meaning | What Should the Pipeline Do? |
|---|---|---|
| `SCAN_COMPLETED` | Scanner finished as planned; guardrails and coverage evaluated. | Triage findings per policy. |
| `SCAN_ABORTED_SAFETY` | Scan halted due to confirmed or suspected system impact. | Mark results *incomplete*, open investigation, verify recovery. |
| `SCAN_ERROR_OR_NOT_COVERED` | Scanner crashed, token expired, WAF/429 hid most targets, or data missing. | Fix error/coverage; never report “no vulnerabilities.” |

Stopping a container via `docker stop` typically produces a non-zero exit code. Pipelines must record and tag the stop reason from the **orchestrator or operator**, rather than assuming every non-zero exit code is an application security defect.

## 8. End-to-End Operational Procedure

### 8.1. Before Running: Preflight

| Question to Answer | Acceptance Criteria |
|---|---|
| Is this an authorized scan target? | URLs/routes, scope, accounts, and scan mode confirmed by owner. |
| Is data safe? | Synthetic data, proper backup/restore; email/SMS/payments use sandboxes/mocks where applicable. |
| Is monitoring active? | Dashboards/logs/metrics/traces accessible, baseline captured. |
| Are on-call and stop paths ready? | Owner, backup, and actionable runbook available immediately. |
| Were stop commands tested? | Dry-run job stop completed and confirmed request generation halted. |
| Are scan limits set? | Budget, concurrency, timeouts, rate, and excluded endpoints enforced at execution layers. |
| Is correlation evidence ready? | Scan ID, build SHA, scanner version, synced clocks, and tagged logs in place. |
| Are stop criteria defined? | Measurement windows, alert tiers, and stop triggers explicitly agreed. |

If you cannot verify how to stop the scanner or observe key side effects, do not start a state-mutating active DAST scan.

### 8.2. During Execution: Observe and Decide

1. **Record start time, accountable owner, and baseline.** Confirm both scanner signals and target metrics are flowing.
2. **Continuously watch** request rates, errors, latency, resources, DB/queues, and sensitive business events.
3. **Interpret in context:** WAF 403 differs from backend 500; 429 indicates throttling that may reduce coverage; a healthy `/health` check does not prove checkout works.
4. **React per policy:** throttle down on warning thresholds; trigger immediate stop on safety stop conditions.
5. **Log stop state clearly:** scan ID, timestamp, reason, actor, and actions taken.

### 8.3. After Stopping: Verify the System Is Truly Safe

- Verify **new requests from the scanner** dropped to 0 at ingress—not merely that a local operator terminal process exited.
- Verify CI jobs/runners/retries/schedules are not re-launching traffic.
- Monitor **already-accepted backend requests** and queued jobs until drained or handled per runbook.
- Inspect record counts, transactions, sandbox messages/emails/SMS, and related side effects.
- Compare pre/during/post metrics: have latency, errors, CPU/RAM, DB connections, and queue depth returned to acceptable levels?
- Save sanitized reports, file incident tickets if needed, and identify who authorizes reruns.

If asynchronous background tasks continue producing effects after the scanner halts, the accurate status is **“new requests halted, still draining downstream effects,”** not “fully recovered.”

## 9. Practice Scenario: Email Queue Growth During ZAP Scan

### 9.1. Context

An account management app runs at `https://staging.example.test`. It exposes `POST /api/accounts/send-invitation`, which enqueues an email job upon valid input. The test environment uses an email sandbox, yet still has message quotas and queue workers.

The DevSecOps team runs ZAP in this authorized environment. After starting:

| Illustrative Milestone | Observation | Expected Action |
|---|---|---|
| Pre-scan | Queue depth near 0; 5xx rate and latency steady at baseline. | Save baseline, verify kill switch. |
| Minute 1 | Scanner discovers endpoints; rate within limits. | Watch requests and event logs. |
| Minute 3 | Queue climbs steadily; dozens of `invitation_queued` events from test account. | Alert on unplanned side effect; halt scan per policy. |
| Post-stop | Scanner sends no new requests; workers finish queued messages. | Watch queue/workers and sandbox to assess fallout. |
| Post-investigation | Found invitation endpoint wasn’t excluded and test data spawned many jobs. | Fix scope, update fixtures/guardrails, rerun small controlled test. |

### 9.2. Response Steps

1. **Log scan ID and timestamp**, trigger stop at the runner/ZAP.
2. **Lock related triggers**, verify CI does not retry; if traffic persists, operators apply the prepared scan-identity block/limit.
3. **Check correlated logs** to separate scan-triggered messages from pre-existing background jobs.
4. **Inspect the queue**, processed sandbox emails, and dependency health; never blindly wipe the queue.
5. **Identify root cause:** unexcluded route, unenforced request limits, or lack of side-effect controls.
6. **Update plan:** exclude the email endpoint from general active scans, replace with a bounded dedicated API test using sandbox data, and drill the kill switch before rescanning.

**Lesson learned:** watching HTTP status codes alone can miss incidents, since endpoints may return `200/202` normally while queues grow out of control. Monitor **post-request business consequences** too.

### 9.3. Finding and Coverage Assessment Table

| Situation | Accurate Status | Required Action |
|---|---|---|
| Scanner completes scope, target stable | Completed within confirmed scope. | Triage findings and evaluate coverage. |
| WAF blocks many requests, reports 0 flaws | Insufficient backend coverage via this path. | Correlate WAF logs, review rules and goals; supplement with SAST/authorized tests. |
| ZAP stopped due to queue spike | Safety-aborted; incomplete scan results. | Handle side effects, update scope and guardrails. |
| Scanner exited yet ingress sees scan ID | Source not fully stopped or another job running. | Check retries, other runners, and source-specific blocks. |
| Logs contain tokens or real data | Evidence governance violation. | Restrict artifact access, remediate leak, fix logging. |

## 10. Practice for SAST: Runner Logging and Stop Controls

SAST rarely sends app requests, yet still requires monitoring **CI availability and runner resource safety**.

For Semgrep, logs should capture CLI/rule versions, commit, duration, runner CPU/RAM, exit status, and finding counts. For CodeQL, also capture database build details, language, build/extractor status, database size, query suite, and SARIF output.

Example control flow:

```text
PR -> Isolated runner -> Semgrep/CodeQL -> Report -> Triage
         |
         +--> time limit / memory limit / disk budget
         |
         +--> cancel job if resource or time limit exceeded
```

Never store secrets in build logs or findings output. If an analysis job is killed due to out-of-memory, never report “0 findings”; mark it **scan failed**, adjust limits or scope per policy, and rerun.

## 11. Reusable Operational Checklist

| Phase | Mandatory Task | Evidence |
|---|---|---|
| **Pre-scan** | Scope and scan mode confirmed. | Scan plan and target allowlist. |
| **Pre-scan** | Test/sandbox data, test accounts, load limits prepared. | Fixtures, scope exclusions, guardrail config. |
| **Pre-scan** | Logs, metrics, traces, and alerts active with baseline. | Dashboards and start marker. |
| **Pre-scan** | On-call staff, stop authority, and stop drill ready. | Runbook and dry-run log. |
| **During scan** | Monitor traffic, layer health, and side effects. | Scan ID and timeline charts. |
| **During scan** | Stop on threshold breach, record reason/actor. | Stop event and related logs. |
| **Post-scan** | Verify zero new requests and zero retry jobs. | Ingress metrics / CI queue. |
| **Post-scan** | Reconcile backlog, data state, and recovery. | Queue/DB/audit checks. |
| **Post-scan** | Review results, coverage, findings, and exceptions. | Sanitized report. |
| **Post-incident** | Fix root cause, update runbook and rerun conditions. | Incident record and resume approval. |

## 12. Self-Assessment Questions

1. Why does `docker stop` finishing not prove the target application is free of scan impact?
2. Which log fields are needed to trace a single request from ZAP through WAF, gateway, and backend service?
3. If `429` counts climb while `5xx` rates stay flat, how do you assess **coverage** and **target health**?
4. Why should you avoid applying one fixed threshold across every staging environment and endpoint?
5. If a scanner triggers thousands of sandbox emails while HTTP returns `202`, which metric catches the issue early?
6. How does an incident-aborted scan differ from a completed scan with zero alerts?
7. Which mechanisms stop a CI runner or nightly schedule from auto-restarting a scan after an operator stops it?

## 13. Summary

A safe security scan must be **observable, controllable, and stoppable**. Logging shows what the scanner did and where requests traveled; monitoring surfaces load, errors, and business effects in flight; emergency stop controls halt new requests before incidents escalate. Stopping at the source must always pair with disabling retries/schedules, tracking in-flight requests, and verifying downstream databases, queues, or dependencies.

For **SAST** tools like Semgrep/CodeQL, protect runners, bound resources, preserve evidence, and distinguish scan errors from clean findings. For **DAST** tools like ZAP, enforce authorized staging scope, synthetic data, baselines, runtime metrics, side-effect monitoring, and rehearsed stop runbooks. In **CI/CD**, “completed,” “coverage gap,” and “safety-aborted” outcomes must be reported distinctly—enabling DevSecOps teams to uncover meaningful flaws while protecting test environments and substantiating every result.
