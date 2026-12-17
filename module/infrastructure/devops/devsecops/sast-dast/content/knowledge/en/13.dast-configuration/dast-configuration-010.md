# Checking Application Health Before, During, and After Scanning

A DAST run can finish with **“scan completed”** without meeting security goals: the application may have been broken beforehand, the test suite may have bounced to a login page, the backend may have overloaded mid-scan, or test probes may have mutated unintended data. Looking only at alert counts or scanner exit codes risks both misjudging risk and missing the operational impact of testing itself.

In **DEVSECOPS_SAST_DAST**, **SAST** via Semgrep/CodeQL analyzes code without a running application; **DAST** via OWASP ZAP interacts over HTTP(S) with a deployed target. Consequently, DAST depends on **target health**, spanning readiness, latency, error rates, dependencies, authenticated sessions, synthetic data integrity, and recovery to baseline state. Belonging to the **DAST Configuration** chapter, this lesson details building three control gates—**before**, **during**, and **after** scanning—along with stop rules, evidence, and CI/CD integration criteria.

> **Safety principle:** run active checks only on applications, hosts, APIs, and windows authorized by the owner; prefer isolated staging/labs with synthetic accounts and data. None of these practices require sending attack payloads to production. Without monitoring, recovery, and stop controls, **do not launch an active scan**.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **liveness, readiness, availability, correctness, authentication health, and data integrity** when evaluating a DAST target.
2. Establish context-aware **baselines** for HTTP 5xx rates, latency, system resources, databases, queues, and business behaviors.
3. Define pre-scan **go/no-go** criteria covering right environment, synthetic data, test authorization, auth canaries, and kill switches.
4. Spot anomalies **during scanning**, separating scan-induced load, active defenses, expired sessions, and pre-existing bugs.
5. Choose when to **throttle down, pause, or abort** scans based on owner-approved thresholds.
6. Run **post-scan** checks for lingering degradation, mutated data, background jobs, unrevoked test sessions/accounts, or incomplete scope.
7. Design logs, dashboards, reports, and CI/CD quality gates linking health evidence with ZAP findings and Semgrep/CodeQL results.

## 2. DAST Is More Than Sending Requests and Counting Alerts

DAST (*Dynamic Application Security Testing*) observes how a live app actually responds to requests. When a scanner sends many input variants, we must understand **application behavior within safe load limits and authorized business states**. Active scanning in particular can spike CPU, exhaust DB connections, produce messages, trigger rate limits, or mutate test data.

There are three distinct kinds of “success”:

| Outcome type | Example | What remains **unproven** |
| --- | --- | --- |
| **Scanner finished** | ZAP process exited and exported a report | Target stayed healthy or all required URLs were scanned |
| **Application responds** | `GET /health` returns HTTP 200 | Critical APIs, sessions, and permissions actually work |
| **Meaningful security testing** | Probes reached target endpoints with right roles/fixtures, safely, with evidence | The entire application has zero vulnerabilities |

Conversely, a `500` response does not prove an **exploitable vulnerability**. It may reflect a pre-existing bug, bad test data, a config limit, or scan load. Always **compare against baselines and control tests** before classifying something as a security finding, operational issue, or test-environment error.

### 2.1. Three control checkpoints

```mermaid
flowchart TD
    A[Commit/build & approved scope] --> B[PRE: readiness, auth, baseline, synthetic data]
    B --> C{Ready to start?}
    C -->|No| X[NO-GO: fix environment, no active scan]
    C -->|Yes| D[RUN: scoped ZAP within limits]
    D --> E[MONITOR: latency, errors, resources, auth, data]
    E --> F{Stop trigger hit?}
    F -->|Yes| S[PAUSE/ABORT, save checkpoint, notify owner]
    F -->|No| D
    D -->|Finishes| G[POST: recovery, fixture & session audit]
    S --> G
    G --> H{Health + coverage + cleanup passed?}
    H -->|No| I[INCOMPLETE/INCIDENT/RETEST per evidence]
    H -->|Yes| J[Triage ZAP findings, correlate SAST, save report]
```

**PRE** never replaces **MONITOR** because healthy apps can degrade mid-scan. **MONITOR** never replaces **POST** because issues can linger after scanning stops: undrained queues, exhausted connection pools, or mutated fixtures.

## 3. Distinguishing Types of “Application Health”

### 3.1. Liveness: is the process alive?

**Liveness** checks whether a process or pod is running or needs a restart. An endpoint like `/actuator/health/liveness` in Spring Boot may expose this state. Yet **a running process does not mean dependencies and business APIs are ready**.

Avoid hardcoding assumptions about specific liveness URLs: apps and frameworks vary, and some never expose public probes. Confirm with the service owner.

### 3.2. Readiness: can it serve traffic?

**Readiness** indicates whether an instance or service meets deployment criteria to accept requests. It may reflect configs, connections, or dependencies—e.g., `/actuator/health/readiness` when Spring Boot Actuator and probes are enabled.

Readiness **does not verify** that login, order queries, A/B authorization, or webhook logic work properly. An API returning 200 on readiness while failing all authenticated calls is **not ready for authenticated scanning**.

### 3.3. Availability and correctness: do key APIs actually work?

For DAST, also verify **representative behaviors**:

- a read endpoint on synthetic data returns the expected schema;
- a test account logs in and receives expected identity confirmation;
- an unauthenticated guest control is denied where required;
- an authorized tenant-scoped read succeeds;
- invalid requests fail cleanly without unintended state changes.

This is a **synthetic canary** or **business smoke test**, never designed as an active scan. Pick low-risk checks with tight permissions and call counts.

### 3.4. Data integrity and background health

Post-scan, confirm **synthetic data, queues, and background jobs** remain sound. Upload tests may leave temp files, POSTs may generate synthetic orders or sandbox emails, and callbacks may mutate payment fixtures. A `200` on `/health` misses all of these.

| Health dimension | Useful indicators | Blind spot if viewed alone |
| --- | --- | --- |
| Process/liveness | Process, pod, probe status | DB and business APIs may still fail |
| Readiness | Ready instances, health endpoint | Doesn't verify roles/sessions |
| HTTP | Request rate, 5xx/4xx, latency p95/p99 | Caches can mask errors or reflect different routes |
| Infrastructure | CPU, memory, file descriptors, restarts, connections | Says nothing about permissions or business data |
| Database | Pool usage, wait time, slow queries, tx errors | Some API paths may not touch the DB |
| Queue/background | Lag, backlog, failed jobs, dead letters | Backlog can spike after scanning finishes |
| Authentication | `/api/me`, login success, login redirects | Valid user yet broken business routes |
| Data integrity | Fixture snapshots/counts, states, audit logs | Does not replace availability checks |

## 4. Before Scanning: Verify Target, Scope, and Safety Conditions

**Preflight** prevents launching scanners against the wrong environment or an already unstable target.

### 4.1. Confirm target identity

For each configured URL, record:

```text
Environment: staging-isolated
Expected origin: https://staging.example.test
Expected artifact: deployed commit/build authorized for testing
Approved hosts: staging.example.test, api.staging.example.test
Excluded: production, out-of-scope SSO providers, live payments
Owner/on-call: team assigned for this scan window
Test window: approved schedule slot
Mode: passive discovery or separately approved active scan
```

`example.test` is a reserved example domain. In real systems, **never rely solely on “staging” appearing in a hostname**: verify deployment IDs, env configs, DNS/certs, and owner approval. If redirects leave scope, never expand scans automatically.

### 4.2. Verify sessions and protected endpoints

When DAST requires login, a solid preflight checks:

1. **Guest negative:** without token/cookie, no authenticated identity is returned.
2. **Authenticated positive:** test session returns exact user, role, and tenant from a canary like `GET /api/me`.
3. **Protected route positive:** a business read API returns expected content type, schema, and fixture data.
4. **Redirect check:** requests do not silently redirect to `/login` or IdPs returning HTTP 200 HTML.
5. **ZAP capture check:** requests actually flow through the scanner/proxy session, not directly from a test browser bypassing ZAP.

If the canary fails, report **AUTH_PRECHECK_FAILED / NOT_READY_FOR_AUTHENTICATED_SCAN**, not “ZAP found zero bugs.” You may retain public-surface findings if thoroughly tested, while explicitly flagging protected areas as **unscanned**.

### 4.3. Verify accounts, synthetic data, and recovery capability

Before active scanning, prepare:

- least-privilege role-based test accounts (guest, customer A/B, support…) with short-lived secrets;
- creatable/deletable synthetic fixtures: orders, comments, uploads, sandbox webhooks;
- a **data invariant** checklist covering record counts, owners, states, and immutable resources;
- snapshots or IaC/DB-fixture reset mechanisms in the lab;
- **external service** isolation: email, SMS, payments, queues, and object storage strictly mocked/sandboxed;
- kill switches for ZAP/runners and on-call contacts.

Having a backup/snapshot is not permission to spray arbitrary state-changing requests. Configure scope and exclude risky endpoints from the start.

## 5. Establishing a Pre-Scan Baseline

A `500` during scanning means little unless you know whether the app was **already throwing similar errors beforehand**. A **baseline** distinguishes scan-induced anomalies from ongoing incidents or background load.

### 5.1. Choosing an appropriate observation window

One lab practice measures app health **across consecutive pre-scan windows** (e.g., 5-minute windows or enough traffic for meaningful ratios) paired with light synthetic canaries. No single 5-minute constant fits every system.

On low-traffic staging, an error rate across 2 requests is statistically meaningless. When background traffic is sparse, rely on **controlled canary outcomes** and readiness states, explicitly noting insufficient sample size for p95 or statistical error rates.

### 5.2. Baseline metrics to record

| Metric | What to know pre-scan | Why it matters |
| --- | --- | --- |
| **HTTP request rate** | Requests/second per route/role if available | Separates scanner load from background load |
| **5xx ratio & counts** | Both rate and raw count per window | Avoids false alarms on tiny samples |
| **429 / 401 / 403 / 302** | Baseline counts and typical causes | Separates rate limiting, auth failures, and redirects |
| **Latency p50/p95/p99** | On key endpoints with sufficient samples | Catches slowdowns before 500s appear |
| **CPU/memory/GC** | Normal range, restarts, OOM signs | Detects overload/process instability |
| **DB connections/pool waits** | Utilization and wait durations | Scan load can exhaust connection pools |
| **Queue lag, failed jobs** | Normal backlog and drain speed | Queues can degrade after requests finish |
| **Synthetic probes** | Login canary, health, fixture read API | Verifies real functionality and identity |
| **Fixture snapshot** | Test records/objects state | Detects scan-induced mutations |

For Prometheus or OpenTelemetry HTTP 5xx rates, confirm which routes **metric labels and time windows** cover. Some metrics use seconds while others use milliseconds; unit confusion leads to dangerous thresholds.

### 5.3. Hypothetical baseline table

| Lab metric | Pre-scan (hypothetical) | Monitoring goal |
| --- | --- | --- |
| `GET /health/ready` | 200, stable probes | Spot readiness drops |
| `GET /api/me` (A) | 200 JSON, identity customer-a | Monitor session validity |
| `GET /api/orders/ORDER-A` (A) | 200 JSON, matching fixture | Monitor business API health |
| HTTP 5xx | 0 across 100-request window | Spot new errors |
| List route p95 | 180 ms on sufficient sample | Spot latency regression |
| DB pool | 20–35% active normally | Detect saturation |
| Queue lag | Under 10 test tasks | Detect backlog growth |

These numbers are **illustrative only**. Never treat `p95=180 ms` or a pool percentage as universal standards; SLOs and resource budgets belong to ops teams based on system architecture and scale.

## 6. Defining GO / NO-GO Gates Before Active Scanning

A **GO** gate proves **safe testing preconditions are met**, not just green dashboard widgets.

### 6.1. Decision table

| Check | GO when | NO-GO when |
| --- | --- | --- |
| Scope/permission | Host, methods, mode, window, and owners approved | Wrong environment, missing approval, or out-of-scope host |
| Readiness | Essential services stable per lab goals | Failing probes, active rollout, or crash loops |
| Auth & protected routes | Exact account/role/tenant, valid canary + test data | Bounces to login, wrong user, or stale cookies |
| Baseline metrics | Reliable baseline or documented low-traffic substitute | Cannot distinguish background errors from scan load |
| Fixtures & cleanup | Synthetic data and verified reset/rollback | Wired to live payment/email, or unable to clean up |
| Observability | Dashboards/logs/traces live with active monitor | No visibility into degradation or no stop authority |
| Scanner config | Scope, exclusions, concurrency/rate/time caps verified | Unbounded defaults or scanning broad Internet |
| Stop/abort | Triggers and decision owner assigned | No way to halt or handle incidents |

### 6.2. Threshold policies need an owner

Define thresholds pre-scan—e.g., **“if readiness fails across consecutive probes or 5xx exceeds approved bounds across two valid windows, halt and notify owner.”** This is **example logic**, not one rigid rule; account for sample sizes, baseline variance, and observability lag.

Avoid both extremes:

- **Hair-trigger thresholds:** stopping on a single intentional negative-test 500 prevents scans from ever finishing.
- **Overly loose thresholds:** waiting for full app crashes ignores rising latency, pool exhaustion, or queue backups.

Base decisions on **multiple independent signals**—readiness, business canaries, error rates, latency, and resources—paired with an **immediate abort** on out-of-scope targets or unauthorized actions.

## 7. Configuring DAST to Contain Impact

### 7.1. Distinguishing testing modes

| Mode | How it works | Operational risk |
| --- | --- | --- |
| **Proxy traffic observation** | Captures requests driven by browsers/tests | UI journeys themselves can mutate state |
| **Passive scanning** | Analyzes observed responses and metadata | Minimal scanner-initiated requests, yet collects sensitive data |
| **Spider/AJAX crawling** | Discovers links, forms, requests, or UI states | Can trigger unwanted actions if GETs cause side effects |
| **Active scanning** | Sends request variants to test defect hypotheses | Raises load, triggers errors, and can mutate data |
| **Authenticated workflow tests** | Uses test accounts/fixtures along defined sequences | Must guard permissions, state, logout, and cleanup |

Never use “baseline scan” as a guarantee of **zero impact**: real impact depends on **how discovery and tests are actually configured**. Nor equate passive scanning with full parameter coverage.

### 7.2. Upfront caps: scope, concurrency, rate, duration

With OWASP ZAP, configure via **mechanisms supported by your exact version**:

1. Put only **approved hosts/paths** into Context; exclude third parties, production, and destructive routes.
2. Identify **safe methods and endpoints for discovery**, especially create/update/delete, password resets, payments, webhooks, or emails.
3. Set **thread/concurrency, rate, discovery depth, and duration caps** fitting lab capacity; confirm limits apply to the **actual running job**, not just docs.
4. Use separate test users and sessions per role; verify auth canaries mid-scan.
5. Watch **both scanner and target load** so scanner CPU starvation isn't mistaken for an unresponsive app.
6. Verify your **abort** button/script genuinely halts all request generation and related automation tasks.

**No single default concurrency fits every application.** Load safe for a lightweight catalog API can overwhelm an email or heavy reporting API. Scale **incrementally** in the lab, measure impact, and stop per policy.

### 7.3. Preventing unintended state mutations

Common design flaws include **side-effecting GETs** or unprotected POST workflows. Even without active scanning, link crawlers can trigger actions on misdesigned endpoints.

Safeguards:

- ensure apps enforce HTTP method semantics, CSRF, and authorization;
- keep crawlers and scanners off dangerous routes **unless paired with authorized tests and fixtures**;
- sandbox payments, email, SMS, file storage, and queues;
- run with least-privilege test accounts, tight quotas, and network egress rules;
- maintain data/environment resets plus pre/post invariant snapshots.

## 8. During Scanning: Monitor Continuously Instead of Waiting for Reports

Sample metrics over **windows with enough observations** and align them with **scan start, intensity changes, pauses, and completion timestamps**.

### 8.1. Signals to watch in parallel

| Signal | Warning sign | Diagnostic question |
| --- | --- | --- |
| Readiness/liveness | Repeated probe failures, pod restarts | App crash or concurrent deploy/infra shift? |
| Latency | Sharp p95/p99 rise on core routes | Scan traffic or background load? |
| 5xx | Rising count and rate vs. baseline | Which endpoints, exception types, sample size? |
| 429 | Test traffic hitting rate limiters | Intended defense or scanner exceeding budget? |
| 401/302 login | Auth canary failing | Expired cookie, SSO, wrong role, or mixed sessions? |
| DB pool | Rising connection waits, timeouts, slow queries | Probes triggering expensive queries or locks? |
| Memory/CPU | Saturation, GC pauses, or OOM | Need lower concurrency or immediate stop? |
| Queues | Rising backlog, retries, dead letters | Test API triggering background jobs? |
| Storage | Synthetic files/records growing abnormally | Tests creating objects out of plan? |
| Scanner health | ZAP heap/CPU, unresponsive API, job timeouts | Tool stalling rather than target? |

**p95/p99 on tiny samples fluctuates wildly.** On quiet staging, rely on light repeating synthetic canaries and baseline comparisons rather than misleading percentages over a handful of calls.

### 8.2. Monitor the right service and flow

In multi-service staging, CPU rising on service A doesn't automatically blame ZAP traffic hitting service B. Maintain:

- **scan run ID, timestamps, and target** in run records;
- dedicated test identities, user-agents, or approved tracing metadata for log filtering;
- correlated gateway/backend request IDs/trace IDs, **never putting secrets in tagging headers**;
- per-route/per-instance load alongside downstream dependencies;
- awareness of concurrent deployments or change logs.

If using headers like `X-Test-Run-ID`, use random **non-PII** values, confirm frameworks never trust that header for privilege decisions, and verify it doesn't alter routing or security policies.

### 8.3. Do not mistake 429/403 for vulnerabilities

When a WAF or rate limiter returns **429 Too Many Requests** or **403 Forbidden**, it may show **security controls working**, yet also means the scanner failed to evaluate underlying endpoints. Record:

- policy and conditions triggering 429/403;
- frequency and coverage impact;
- temporary account/IP bans;
- whether to pace down or request an approved test mode.

Never turn off WAF/rate limiting in production or elevate scanner privileges to “scan everything.” Whenever staging config differs from production, note those differences when interpreting outcomes.

## 9. When to Pause, Throttle Down, or Abort the Scan

Define **stop conditions** and tiered responses before execution.

### 9.1. Three response tiers

| Tier | Example triggers | Response |
| --- | --- | --- |
| **Heightened watch** | Mild latency bump, brief spike within approved bounds | Log it, increase check frequency; don't jump to conclusions |
| **Throttle down / pause** | Rising 429s, elevated DB pool waits, flaky canaries | Lower concurrency/rate or pause; re-check over sufficient sample window |
| **Immediate abort / incident** | Out-of-scope requests, unauthorized live calls, broken data integrity, critical outage, resources near danger limits | Abort scan, protect data, notify owner, preserve minimal evidence, begin recovery |

For example, “5xx above baseline across two consecutive windows plus failing business canary” works well as a **compound stop rule**. “Request sent to out-of-scope production host” triggers an **immediate** abort without waiting for more samples.

### 9.2. Abort procedures must be thorough

```text
Trigger from monitor or operator
   ↓
Pause/cancel request-sending jobs in ZAP and test runner
   ↓
Confirm scanner request rate drops to 0 as expected
   ↓
Log timestamp, scan run ID, completed vs. unfinished jobs
   ↓
Assess target: readiness, errors, DB/queues, test data
   ↓
Run incident/rollback steps per authorization if needed
   ↓
Resume only after baseline recovers and owner approves
```

**Killing the scanner process does not stop in-flight background work instantly.** Requests already inside the server may keep executing, queues may keep draining, or resources may stay locked. Observe post-abort stabilization during postflight instead of declaring safety as soon as scanner logs stop.

### 9.3. Operational errors can still signal security flaws

A test probe might crash the server, trigger timeouts, or leak a stack trace. That warrants investigation, yet:

- verify whether it **reproduces under controlled conditions**;
- distinguish load side effects from input-specific bugs;
- assess availability, data integrity, and authorization impact;
- record confidence level alongside unproven hypotheses;
- never keep triggering destructive crashes just to “grab another screenshot” while impacting services.

Coordinate deeper reproduction with the owner in a dedicated isolated lab. Never promote a raw 500 to “remote code execution” or “critical SQL injection” without solid evidence.

## 10. Post-Scan: Verify Recovery and Integrity

**Postflight** confirms impacts subsided and determines whether the report is valid to use.

### 10.1. Compare against pre-scan metrics

| Pre-scan | Post-scan check |
| --- | --- |
| Stable readiness | Returned to expected status across multiple probes? |
| Role/data API canary | Still returns expected data without login redirects or mixed sessions? |
| Latency baseline | Representative p95 back within acceptable range? |
| 5xx baseline | Do errors persist after scanner stops? |
| DB pool/locks | Waiting connections/transactions cleared; any lingering locks? |
| Queue backlog | Jobs and retries drained; no unintended background tasks left? |
| Memory/CPU | No sustained climb or post-stop crash loops? |
| Data fixtures | Test records/files/states satisfy invariants? |

Comparisons require an **ops-defined recovery window**—e.g., waiting for lab background queues to finish before re-measuring. Never declare postflight PASS seconds after stopping when queues lag by minutes.

### 10.2. Deliberately audit data mutations

Example pre-scan fixtures:

```text
Order ORDER-A: owner=customer-a, state=CREATED
Order ORDER-B: owner=customer-b, state=CREATED
Customer profiles: 2 accounts used by scan
Sandbox messages: 0 pending before scan
Object storage fixtures: 3 dummy documents
```

Post-scan checks must verify:

- whether any order changed state outside plan;
- whether unexpected records or files were created;
- whether queues hold unexpected jobs or endless retries;
- whether emails/payments leaked outside sandboxes;
- whether scheduled cleanup failed anywhere.

Fixtures need not remain **100% identical** if approved tests intentionally created/updated records. What matters is **changes stay within approved scenarios**, remain traceable, and clean up cleanly. For side-effecting features, assert **expected state**, not merely total row counts.

### 10.3. Audit test accounts and sensitive data

Post-scan:

1. Ensure all scanner/runner jobs stopped emitting requests.
2. Log out/revoke test tokens or expire sessions per lab policy.
3. Delete fixtures or reset the environment as authorized.
4. Confirm reports, logs, ZAP sessions, and HARs are **not publicly exposed**.
5. Redact `Authorization`, cookies, `Set-Cookie`, PII, signed URLs, passwords, OTPs, and sensitive payloads before sharing.
6. Protect raw evidence with ACLs and retention limits; purge when no longer needed.

A complete report does not need full raw request bodies to prove a health regression. Use **request IDs, timestamps, normalized routes, error classes, run IDs, and access-controlled internal artifacts**.

### 10.4. Closing a scan: four distinct statuses

| Status | When used | Next action |
| --- | --- | --- |
| **COMPLETED_HEALTHY** | Scoped scan finished, pre/in/post checks passed, coverage matches plan | Triage findings and publish restricted report |
| **COMPLETED_WITH_FINDINGS** | Valid scan found alerts needing review; target healthy | Assess vulnerabilities; do not misclassify findings as infra bugs |
| **PARTIAL/ANALYSIS_INCOMPLETE** | Auth/capture/coverage/scan interrupted or incomplete | Fix root cause and rerun missing portion |
| **ABORTED_HEALTH/INCIDENT** | Lost readiness, broken data integrity, or safety stop hit | Halt, recover, investigate before resuming tests |

These labels are **internal status examples**. Teams may choose other names, yet must never merge “incomplete scan coverage” into “0 findings.”

## 11. cURL Practice: Pre- and Post-Scan Smoke Checks

Run the commands below only against authorized lab targets, low-impact endpoints, and **never with real tokens**. Requires `curl` (and `jq` for JSON parsing in POSIX-compatible shells). These verify HTTP/API health, **not active vulnerability scanning**.

### 11.1. Measure status, connect time, and total time

```bash
# Replace URL with authorized staging target.
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 8 \
  --write-out 'status=%{http_code} connect=%{time_connect}s total=%{time_total}s\n' \
  https://staging.example.test/health/ready
```

Sample output:

```text
status=200 connect=0.020s total=0.085s
```

`time_connect` and `time_total` reflect timings from the **client's vantage point**. Networks/proxies/TLS affect values; measure consistently from one location across multiple samples rather than generalizing one call as app latency.

### 11.2. Verify JSON response contract

Assuming staging's `GET /health/ready` returns `{"status":"UP"}`:

```bash
set -eu

BASE_URL='https://staging.example.test'
body="$(curl --fail --silent --show-error \
  --connect-timeout 3 --max-time 8 \
  "$BASE_URL/health/ready")"

printf '%s' "$body" | jq -e '.status == "UP"' > /dev/null
echo 'Readiness contract: PASS'
```

**This contract is hypothetical**; not every health endpoint returns a `status` field, and some intentionally return HTTP status only. Match your application's actual contract and avoid dumping sensitive internal health fields into logs. If HTTP 200 returns login HTML, `jq` fails cleanly rather than passing on status 200.

### 11.3. Never commit tokens inside scripts

Authenticated canary checks require **test account** tokens/sessions fetched from a secret store by an appropriate client. Never store `Authorization`/cookies in educational scripts, URLs, or logged commands. Output only summary verdicts:

```text
AUTH_CANARY_RESULT=PASS
EXPECTED_ROLE=customer-test
EXPECTED_TENANT=tenant-test
PROTECTED_API_RESULT=PASS
SECRET_VALUES=NOT_COLLECTED
```

**Never treat a public health URL as authentication proof.** Check readiness and authentication canaries **separately**.

### 11.4. Comparing pre/post measurements

Avoid judging solely by HTTP 200; record pre/post reports as:

```text
Run: DAST-LAB-2026-EXAMPLE
Build: <commit SHA / artifact ID>
PRE:
  readiness: PASS
  authenticated canary: PASS / customer-test
  business read canary: PASS
  5xx baseline: 0 / 100 sample requests
  latency: p95 baseline 180 ms (sample size documented)
  db pool: within agreed range
POST:
  readiness: PASS
  authenticated canary: PASS / customer-test
  business read canary: PASS
  5xx observed: 0 / 120 sample requests
  latency: p95 190 ms (same route/window definition)
  fixture invariant: PASS
  cleanup: PASS
Conclusion: healthy within the stated test scope
```

All numbers are **hypothetical reporting examples**, not measured outputs. Documenting sample sizes, methods, and windows makes checks auditable.

## 12. Combining ZAP with Observability Without Mixing Roles

ZAP is a DAST/proxy tool, **not a service observability platform**. It logs HTTP traffic, alerts, and scan job progress; Prometheus/Grafana, APMs, centralized logs, and observability tools supply resource, latency, DB, and queue telemetry.

### 12.1. Observation sources table

| Source | Signals | Limitations |
| --- | --- | --- |
| **ZAP History** | URLs, methods, statuses, responses, redirects, session traffic | Sees only traffic traversing ZAP, not the whole system |
| **ZAP scan status** | Active jobs, progress, alert counts | Progress never proves the target is healthy |
| **Browser/API tests** | Auth canaries, protected fixtures, DOM behavior | Covers only scripted test cases |
| **Application metrics** | HTTP 5xx/p95, CPU, memory, DB pools | Does not verify business permissions/logic |
| **Infrastructure metrics** | Pod restarts, readiness, disk/network | Can lag behind individual request errors |
| **DB/queue logs** | Locks, timeouts, retries, backlogs | May lack links back to scan run IDs |
| **Audit/fixture checks** | Business state mutations, live/sandbox actions | Requires data protection and access controls |
| **Semgrep/CodeQL** | Code patterns and suspicious data flows | Does not measure runtime health during ZAP runs |

### 12.2. When passive-only vs. active?

Where monitoring is immature or only **surface discovery and passive analysis** are needed, run controlled browsing plus passive ZAP while confirming journey safety. For **active scanning**, require stop thresholds, explicit approval, rate/concurrency limits, and cleanup; never treat it as the default PR mode.

When using ZAP Automation Framework or APIs, YAML structures, parameters, and abort behaviors differ across versions and add-ons. Verify against docs for your pinned version and lab-test before deploying to CI. **Never copy-paste an untested config file assuming exclusions or rate limits actually apply.**

### 12.3. Spotting a scan that lost validity

Example:

```text
ZAP: scanner process exit code 0, 0 alerts
History: repeated GET /orders -> 302 /login -> 200 HTML
Auth canary: HTTP 401 after timestamp T2
Business canary: stopped returning test data
Health readiness: still UP
```

The accurate conclusion: **application readiness remained healthy, yet authenticated DAST coverage broke**. There is zero basis to claim `/orders` internals were tested. Hence health checks must span **multiple dimensions**, not just `/health` or ZAP exit codes.

## 13. Embedding Health Monitoring into CI/CD

### 13.1. Recommended job architecture

```mermaid
flowchart TD
    PR[PR/commit] --> SAST[Semgrep + CodeQL on source]
    PR --> DEPLOY[Build and deploy isolated staging]
    DEPLOY --> FIXTURE[Seed synthetic fixtures / accounts]
    FIXTURE --> METRICS[Baseline health + metrics + identity]
    METRICS --> GATE{GO per policy?}
    GATE -->|NO| NO[Skip active DAST; record reason]
    GATE -->|YES| ZAP[ZAP within scope and limits]
    ZAP --> MONITOR[Monitor health + auth + data]
    MONITOR --> STOP{Stop trigger?}
    STOP -->|YES| ABORT[Abort, record time/range, investigate]
    STOP -->|NO| DONE[Scan ends]
    DONE --> POST[Postflight health/data/cleanup]
    ABORT --> POST
    POST --> REPORT[Coverage + findings + restricted report]
    SAST --> REPORT
```

Never wait until an app collapses to decide who can halt scans. **Owners, operators, GO/STOP/POST criteria, and escalation channels** belong in the plan upfront.

### 13.2. Architectural pipeline pseudocode

This is **architectural pseudocode**, not valid YAML for any specific CI platform. Paths like `./ci/...` denote conceptual team-authored scripts, **not existing files**:

```yaml
steps:
  - name: Deploy isolated authorized target
    run: ./ci/deploy-dast-target.sh
  - name: Seed test accounts and synthetic fixtures
    run: ./ci/seed-dast-fixtures.sh
  - name: Verify scope, auth and health preflight
    run: ./ci/dast-preflight.sh
  - name: Record baseline metrics
    run: ./ci/capture-baseline.sh
  - name: Start monitoring with a defined stop policy
    run: ./ci/start-dast-monitor.sh
  - name: Run approved ZAP profile with explicit limits
    run: ./ci/run-zap-approved-profile.sh
  - name: Verify recovery, business fixtures and coverage
    run: ./ci/dast-postflight.sh
  - name: Publish only sanitized findings and metrics
    run: ./ci/publish-dast-evidence.sh
  - name: Ensure scanner, session and fixture cleanup
    run: ./ci/dast-cleanup.sh
```

In GitHub Actions, GitLab, Jenkins, or similar runners, configure **`finally`/always-run teardown**, since mid-run scan failures otherwise skip trailing cleanup steps. Monitors and kill switches must also **run live during the scan**, not merely summarize metrics afterward.

### 13.3. Multi-dimensional quality gates

| Condition | Reported outcome |
| --- | --- |
| Pre-scan baseline fails | **NO_GO_PRECHECK**; do not start active scan |
| Cannot verify authorized target/host | **STOP_SCOPE**; investigate |
| Auth canary fails while public routes stay up | **PARTIAL_COVERAGE**; never mark authenticated scan passed |
| Error/resource rate crosses stop threshold | **ABORTED_HEALTH**; recover and assess impact |
| Postflight fails to verify data/queue recovery | **POSTCHECK_FAILED**; hold job for intervention |
| Scanner reports 0 alerts with full health and planned coverage | **No matching findings in scope**; never claim whole app is secure |
| Verified real finding while app stays healthy | **SECURITY_FINDINGS**; triage/remediate per policy |
| Incomplete scan due to ZAP/network/timeout | **ANALYSIS_INCOMPLETE**; fix config and rerun |

**Never collapse these statuses into one binary PASS/FAIL in reports.** CI exit status may block merges, yet artifacts must specify **security defect, health failure, auth failure, coverage gap, or infra error**.

### 13.4. Protecting against untrusted PR changes

PR pipelines may execute contributor-modified code. Never expose production secrets or high-privilege scanner accounts to PR builds. Use isolated environments, network egress allowlists, restricted test accounts, post-run teardown, and mandatory reviews on PR changes to scan rules/targets. Never allow PRs to overwrite `DAST_BASE_URL` to scan unauthorized external hosts.

## 14. Triaging Findings and Pinpointing Health Root Causes

An alert from ZAP, logs, or monitors does not immediately identify **a security bug vs. an operational issue**. Build an evidence trail first.

### 14.1. Phenomenon triage guide

| Observation | Initial hypothesis | Supplemental evidence needed |
| --- | --- | --- |
| 500 appears after test probe | Server error under tested case | Pre-existing? Reproducible in lab? Exact stack trace and input? |
| 429 climbs during active ZAP | Rate limiting working or overloaded | Limiter policy, RPS, account/IP, blocked coverage share |
| p95 climbs without 5xx rise | Service quality degradation | Which routes, sample size, CPU/DB pool shifts? |
| Queue backlog persists post-scan | Scan triggered heavy async tasks | Test event IDs/fixtures, retries, worker health, cleanup |
| Health UP, auth canary 401 | Service alive yet auth coverage lost | Cookies/session/SSO, roles, History redirect chains |
| 0 alerts after unusually short scan | Missing paths/fixtures/credentials | Inventory vs. ZAP History, active/passive mode, error logs |
| Unintended fixture mutation | Data side effect needing action | Audit logs, called methods/routes, scanner privileges, cleanup |

### 14.2. Causal inference: avoid blaming solely by timestamp

Seeing “errors rose after scan started” shows **temporal correlation**, not sufficient proof the scan caused them. Follow:

1. record pre-scan baseline;
2. log exact ZAP start/stop timestamps, rate shifts, and request traces;
3. check concurrent background load or deployments;
4. inspect affected routes, DB/queues, and logs;
5. throttle down/stop per policy and check recovery;
6. reproduce only post-recovery under approval using safe fixtures.

An HTTP 500 leaking sensitive stack traces may constitute a separate **information disclosure finding**, even if triggered by a validation error. Yet never label a raw 500 “confirmed SQL injection” without corroborating evidence.

### 14.3. Reporting confidence separately from severity

Example:

```text
Run: DAST-LAB-EXAMPLE
Observation: API p95 increased from 180ms to 950ms at T2
Context: active scan concurrency increased within approved lab
Evidence: metric dashboard window, request trace IDs, DB pool waits
Confirmed: latency regression occurred in staging at T2
Not confirmed: vulnerability exploitable by external attacker
Confidence: high for health regression; incomplete on root cause
Severity/priority: assessed separately with service owner
Action: abort, restore, tune scan/profile, inspect code/path and retest
```

**High confidence in a health regression does not imply high security vulnerability severity.** Separate incident triage from vulnerability severity processes rather than slapping “Critical” everywhere without proof.

### 14.4. False positives, false negatives, and verification limits

A **false positive** is an alert whose specific security hypothesis **fails under verified context**—e.g., ZAP flags an info-leak on public synthetic test data intentionally served per policy. Dismissals require evidence across responses, routes, roles, and policies—never “ops says the app still works.”

A **false negative** occurs when a weakness exists yet checks miss it—e.g., redirected to login or unreached routes. **Zero alerts from an under-scoped scan** should be labeled **coverage incomplete**; it indicates conditions risking false negatives rather than proving a specific bug was missed.

| Observation | Proper handling |
| --- | --- |
| 500 caused by pre-broken fixture | Investigate cause; do not default to exploitable security finding |
| ZAP alerts on test text resembling a secret | Trace source, policy, evidence; close FP only after refuting hypothesis |
| 0 alerts while auth canary failed | Mark **analysis incomplete**, fix session, rerun missing scope |
| Genuine failure on critical API post-scan | Preserve evidence, assess both ops impact and security risk; never delete alerts |

**Verdict confidence** differs from **severity**: you may be highly confident active scanning degraded staging performance while remaining unsure whether external attackers can exploit it. State clearly what was observed, what remains unknown, and next verification steps.

## 15. Practice Lab: Checking an Ordering System Before, During, and After ZAP

**Scenario:** a Node.js or Spring Boot app uses PostgreSQL and an email queue in isolated staging. The team approves **passive scanning and a bounded active scan** on test routes. Users `customer-a`, `customer-b`, and synthetic order `ORDER-A` exist. Goals: spot input/output flaws with ZAP, correlate Semgrep/CodeQL findings, and ensure zero lingering post-test degradation.

### 15.1. Preflight snapshot

Recorded metrics:

```text
Deployment: commit TEST-COMMIT-001
Scope: staging.example.test /api/orders (test fixtures only)
Ready probe: PASS
GET /api/me as customer-a: 200 JSON, subject=customer-a
Guest GET /api/me: 401
GET /api/orders/ORDER-A as customer-a: 200 JSON
Baseline HTTP 5xx: 0 / 200 requests
Baseline p95: 220 ms on protected read endpoint
DB pool: stable
Queue backlog: 0 test tasks
Fixture: ORDER-A state=CREATED
Stop condition: readiness failure or other owner-approved thresholds
```

**Question:** is a passing readiness probe alone enough to start active scanning?

**Answer:** no. You also need **auth, protected business routes, scope, fixtures, observability, stop thresholds, and cleanup readiness**. Readiness covers only a slice of service health.

### 15.2. Scenario A: 5xx and DB pool waits climb

Minutes into scanning, 500 responses spike, p95 jumps to ~1,200 ms, and DB pool waits mount. Test order routes begin timing out.

**Task:** list two immediate actions and three pieces of evidence to retain.

**Reference answer:** execute the stop policy (throttle/pause or abort per approved thresholds), notify the owner, and check business/canary health—never push more requests “just to finish findings.” Evidence: scan timestamps/rate shifts, request traces hitting heavy routes, and DB pool/p95/5xx metrics vs. baseline. Post-stop, verify recovery and background queues.

### 15.3. Scenario B: Readiness UP while scanner sits on login

ZAP reports `completed; 0 alerts`. `GET /health/ready` stayed 200, yet ZAP History shows `GET /api/orders → 302 /login → 200 HTML`, and `/api/me` returns 401.

**Answer:** healthy readiness **never guarantees authentication health**. Classify **AUTH_FAILURE/PARTIAL_COVERAGE**, fix login/session/Context config, verify user and protected canaries, and rerun the missed scope. Never use `0 alerts` to dismiss CodeQL/Semgrep findings on `/api/orders`.

### 15.4. Scenario C: Zero alerts yet synthetic data mutated

Post-active scan, `ORDER-A` transitioned from `CREATED` to `CANCELLED` outside the test plan. Readiness and latency look normal.

**Answer:** postflight **FAILED** due to violated data invariants. Freeze/preserve state per procedure, trace audit logs to see which request hit the state-changing route, restore fixtures, and audit scope/CSRF/permission configs. This is a **testing safety incident** to resolve; do not claim CSRF or BOLA without verifying origin and permissions.

### 15.5. Scenario D: 500 alert on a special probe input

ZAP sends one in-scope synthetic request receiving 500; afterward, even valid baseline inputs keep returning 500 after the scanner stops.

**Answer:** insufficient proof tying a security bug to that special input. Inspect baseline vs. current health, fixtures, DB/queue errors, traces, and lab reproducibility. Classify **needs review / health regression**, stabilize the environment first, then safely verify the security hypothesis.

### 15.6. Scenario E: SAST flags SSRF, DAST lacks approval to probe

CodeQL or Semgrep flags a URL parameter reaching a server-side HTTP client. To verify, a tester wants to supply an out-of-scope internal service URL.

**Answer:** never send probes to out-of-scope destinations. Inspect source→sink, verify URL validation/network policies, and if needed coordinate an **approved mock service or test sink** inside the authorized lab network. Never cross safety boundaries just for runtime proof.

## 16. Pre-Acceptance Checklist for a DAST Run

### Before scanning

- [ ] Target/host/commit/mode and window verified and authorized?
- [ ] Owner and escalation contact ready if scanning affects the service?
- [ ] Readiness/liveness and synthetic business canaries passing with known limits?
- [ ] Auth canary tested with guest negative and exact user/role/tenant (no login bounces)?
- [ ] HTTP error, latency, CPU/memory, DB pool, and queue baselines captured?
- [ ] Synthetic fixtures and data invariants ready; zero live payments/emails/production SSO touched?
- [ ] ZAP Context, URL exclusions, scan mode, concurrency/rate/time verified?
- [ ] Stop/abort policy, recovery plan, and stop authority defined?

### During scanning

- [ ] Readiness, 5xx, latency, DB/queues, and resource errors monitored across adequate windows?
- [ ] Auth canary re-verified during long scans?
- [ ] ZAP History confirms traffic hits target routes/roles rather than looping `/login`?
- [ ] 429/401/403 handled per policy rather than blindly labeled exploits?
- [ ] Monitor can halt jobs immediately on scope breach or broken safety invariants?
- [ ] Run ID, timestamps, scope, rate changes, and evidence recorded?

### After scanning

- [ ] Scanner/runners confirmed stopped sending requests, even on job failure?
- [ ] Readiness, business canaries, and auth canaries recovered per policy?
- [ ] Error rates, latency, DB connections, queue lag, and resources compared to baseline?
- [ ] All synthetic data mutations match plan or were investigated/restored?
- [ ] Test accounts/tokens, fixtures, sessions, and sandbox services cleaned up?
- [ ] Raw logs/HARs/ZAP sessions free of exposed secrets with ACL/TTL protection?
- [ ] Report distinguishes **COMPLETED**, **PARTIAL**, **ABORTED_HEALTH**, and **SECURITY_FINDINGS**?
- [ ] Findings cite source→sink or runtime evidence, confidence, limitations, and owners?
- [ ] Semgrep/CodeQL findings never dismissed solely due to missing ZAP coverage or 0 alerts?
- [ ] Confirmed flaws and regressions converted into tests/monitors for future runs?

## 17. Conclusion and Key Principles

**Checking application health before, during, and after DAST** proves a scan is **authorized, safely pre-checked, monitored under load, and free of lingering impact**. Before scanning, establish baselines, permissions, synthetic data, readiness, and auth canaries; during scanning, monitor latency, errors, resources, sessions, and stop thresholds; after scanning, verify recovery, data integrity, cleanup, and true coverage.

Never equate **“health endpoint returns 200”**, **“ZAP reports 0 alerts”**, and **“the app is secure.”** A scan failing to reach protected routes is **coverage incomplete**; a scan degrading the app must be **halted and investigated**; genuine findings must be backed by evidence, controls, and confidence ratings. Pairing ZAP with Semgrep/CodeQL and health gates in CI/CD helps DevSecOps teams catch flaws earlier while keeping testing **controlled, reproducible, and accountable**.
