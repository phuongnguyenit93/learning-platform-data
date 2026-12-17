# Tuning Concurrency Based on Application and Scanner Capacity

## 1. Why Optimizing Security Scans Is Not Just Increasing Thread Counts

A DevSecOps pipeline often runs multiple resource-intensive tasks: **Semgrep** or **CodeQL** analyzing source code, compilers building binaries, and **OWASP ZAP/Burp Suite** observing or testing a running application. When trying to shave off runtime, teams are tempted to raise **workers**, run more scanners concurrently, or fire many parallel HTTP requests. Optimizing solely for "finish fast" can cause **CPU throttling, out-of-memory kills, timeouts, HTTP 429/503s, session invalidation, request backlogs**, or incomplete scan results.

Conversely, setting all concurrency to 1 is rarely optimal either: multi-core runners sit idle, staging requests wait on network I/O, and pull-request feedback drags unnecessarily.

The lesson **"Tuning Concurrency Based on Application and Scanner Capacity"** belongs to the **Operational Optimization** chapter of module **DEVSECOPS_SAST_DAST**. Its goal is choosing **the lowest concurrency that meets time and coverage targets** within safe limits, separating **SAST** (Semgrep, CodeQL) from **DAST** (ZAP, Burp Suite), and establishing a **measure–tune–verify** loop with **CI/CD** quality gates.

**Core principle:** Safe scan throughput is bounded by **the capacity of every component involved**, not just the scanner machine's CPU. A fast scan that skips 30% of endpoints, disrupts staging, or fails to complete queries is a **failure**, not an optimization.

## 2. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **concurrency**, **parallelism**, **requests per second**, **throughput**, **latency**, **rate limit**, **queue depth**, and **CI job fan-out**.
2. Identify **distinct capacity limits of scanners**, applications, gateways/WAFs, databases, containers, and sessions/authentication.
3. Estimate concurrency from throughput and latency via **Little's Law** under appropriate conditions, avoiding treating the formula as an absolute ceiling.
4. Design **controlled load-ramp experiments** with baselines, step increases, guardrails, stop criteria, and rollbacks.
5. Interpret p50/p95/p99 latency, `429`, `503`, timeouts, CPU, memory, DB pools, and scanner backlogs.
6. Pick distinct limits for **Semgrep/CodeQL SAST**, **ZAP/Burp DAST**, and **parallel CI jobs** without conflating tool parameters.
7. Constrain requests by **host, route, account, tenant, and environment** and coordinate multiple concurrent runners.
8. Apply adaptive throttling/backoff with fixed budgets rather than infinite retries or exceeding test authorization.
9. Evaluate scan completeness, false negatives, and report integrity during performance tuning.
10. Document auditable configuration decisions to uphold **security quality gates** across deployments.

## 3. Terms to Distinguish Before Configuring

| Term | Meaning | Unit | Hypothetical Example |
|---|---|---|---|
| **Concurrency** | Tasks/requests simultaneously in progress/waiting | In-flight operations | 4 requests |
| **Parallelism** | Work genuinely advancing simultaneously on hardware | Processes/threads/cores | 4 CPU cores |
| **Request rate** | HTTP requests initiated per time interval | requests/second (RPS) | 5 RPS |
| **Throughput** | Useful operations completed per time interval | completions/second | 4.8 responses/s |
| **Latency** | Elapsed time from dispatch to response | ms, p95/p99 | p95 450 ms |
| **Queue depth** | Work items waiting at scanner/app/DB | items | 120 queued |
| **Rate limit** | Request initiation or processing cap enforced by a layer | requests/time-window | 100 requests/minute |
| **Worker count** | Scanner execution actors/threads/tasks | workers | 2 scan threads |
| **CI fan-out** | Independent scan jobs running simultaneously | jobs | 3 jobs |
| **Error budget** | Acceptable error bounds for measurements and environment | %/count/time | 0 service-impacting errors |

### 3.1. Concurrency Is Not RPS

With 4 in-flight requests each taking 2 seconds, steady-state throughput without other bottlenecks is roughly 2 responses/s. At 100 ms latency, the same 4 in-flight requests **can** yield far higher throughput. Adjusting concurrency without measuring latency and RPS easily triggers load spikes.

### 3.2. Scanner Thread Count Is Not HTTP Session Count

`--threads` in a static analyzer typically controls **CPU-level query evaluation**. A "threads per host" setting in an active web scanner governs **outbound HTTP requests**. Cranking both up solves different problems and affects runners and staging very differently.

## 4. Diagram of Where Concurrency Multiplies

```mermaid
flowchart TD
    A["Pull request / CI orchestration"] --> B["N Semgrep jobs"]
    A --> C["M CodeQL jobs"]
    A --> D["K DAST jobs"]
    B --> E["Runner CPU / RAM / I/O"]
    C --> E
    D --> F["Global DAST request budget"]
    F --> G["API gateway / WAF rate limit"]
    G --> H["App pods / HTTP worker pools"]
    H --> I["DB / cache / outbound dependencies"]
    D --> J["DAST scanner queue / session state"]
    F --> J
    E --> L["Build/scan completion evidence"]
    I --> M["Target health / latency / error telemetry"]
    J --> N["Route/role coverage + alerts"]
    L --> O["Security gate"]
    M --> O
    N --> O
```

A setting of "4 requests per job" across **3 concurrent DAST jobs** can drive roughly **12 in-flight requests** to the same host—**before counting user/app traffic and extra auth/spider requests**. Each runner staying under 4 can still overload the target overall. An **environment-wide budget** is required, not just per-scanner caps.

## 5. Four Concurrency Layers Requiring Governance

### 5.1. Concurrency Inside One SAST Scanner

Semgrep/CodeQL can run multiple file/query tasks concurrently on a runner. Limits are typically **CPU, RAM, filesystem, query complexity, and build dependency graphs**. Gains do not scale indefinitely with file count.

### 5.2. Concurrency Across SAST Jobs

Running Java CodeQL and Semgrep simultaneously may share runner CPU/RAM. On one small node, total duration **may rise** from contention; on separate adequately provisioned runners, critical-path time can fall.

### 5.3. Concurrency Inside One DAST Session

ZAP active scanning, crawlers, Burp testing, or API test harnesses can emit many HTTP requests. Constraints include **gateways, app workers, DBs, auth state, network, workflow sensitivity, and scanner stability**. Pure passive analysis of already-captured traffic differs from active request generation, though browsers/crawlers still generate requests.

### 5.4. Concurrency Across DAST Runs and Pipelines

Three teams running DAST against one staging cluster at the same hour can exceed shared capacity even if each job respects its per-host cap. CI needs schedules/quotas/leases or a **coordinator/global rate limiter** when sharing targets.

## 6. Separating "Application Capacity" from "Scanner Capacity"

| Limit Group | Signals to Monitor | Example Impact |
|---|---|---|
| **Scanner CPU** | CPU %, run queue, elapsed time / analysis throughput | Too many SAST threads overload runner |
| **Scanner RAM** | RSS, heap, OOM kills, GC pauses | CodeQL queries fail / yield partial results |
| **Scanner disk** | Free space, I/O wait, temporary DB/cache | Extraction/scan fails or crawls |
| **App CPU/threads** | CPU throttling, thread pool utilization | API p95 spikes |
| **App memory** | Heap/RSS, GC, restarts, OOM | Service returns `5xx` or restarts pods |
| **DB** | Pool active/wait, query latency, locks | APIs hang under high concurrency |
| **API gateway/WAF** | `429`, `503`, quotas, connection rejects | DAST stops observing the real app |
| **Authentication** | Session expiry, lockout, CSRF failures | Scanner loops logins or sees only `401` |
| **Tenant quotas** | Requests/tenant, per-user quotas | One throttled test actor skews coverage |
| **External dependencies** | Timeouts, backpressure, cost quotas | Corrupted data / side effects outside staging |

**The tightest constraint at test time** is the real bottleneck. A smooth scanner does not guarantee a healthy target; a healthy target does not prevent query processes from OOMing.

## 7. Setting Optimization Goals: Fast Yet Accurate and Safe

Before tuning, state a measurable **objective and boundary condition**:

> Complete the mandatory SAST/DAST suite on the release candidate within the allowed CI window, **without overloading staging, disrupting other actors, losing route coverage, or dropping queries**, and without exceeding authorized scope/approvals.

Variables:

- **T_scan:** wall-clock duration from job start until report/gate completion.
- **C:** max in-flight operations, optionally split per-host, per-user, or per-run.
- **R:** request initiation rate limit, distinct from completed throughput.
- **L95/L99:** latency percentiles for qualifying requests.
- **E:** `429/5xx` errors, timeouts, connection resets, auth errors, scanner failures.
- **Q:** scanner and application backlogs.
- **V:** coverage ratio across planned routes, roles, endpoints, modules, and queries.

### 7.1. Never Optimize One Variable While Blindly Dropping Others

If `T_scan` drops while `V` falls from 100% of required endpoints to 70%, that is an **incomplete scan**. If `T_scan` drops while staging restarts or 20% of requests get `503`, that is **unsafe**. If CPU stays pegged at 100% without reducing runtime, you are past diminishing returns.

## 8. Little's Law: An Estimation Aid, Not a Guarantee

For a **stable** system in steady-state average behavior, one form of **Little's Law** is:

\[
N \approx \lambda \times W
\]

Where:

- \(N\): average number of requests/tasks inside the system.
- \(\lambda\): average completion throughput (requests/second) in steady state.
- \(W\): average time a request spends in the system (seconds).

**Purely hypothetical example:** completing 4 requests/s at 0.5 s mean latency implies roughly \(4\times0.5=2\) average requests in flight. This **does not mean "2 threads are always enough"**: scheduler overhead, tail latency, queues, pacing, auth, and dependencies shift actual needs. Little's Law **does not reveal a server's saturation point**; it describes averages while steady-state assumptions hold.

### 8.1. Do Not Plug p95 into Mean Latency and Call It Exact

p95 is a **percentile**, whereas \(W\) in Little's Law is the **mean**. Substituting p95 can serve as a **rough conservative heuristic** for thinking about in-flight counts, yet it is no longer Little's Law strictly. Rely on observed telemetry to set limits and verify tail latency rather than equations alone.

### 8.2. The Formula Excludes Background Load

Apps also handle UI tests, health checks, developers, and other jobs. Sizing solely for DAST scan requests while ignoring **background traffic** overestimates safe limits. Always reserve **headroom** for normal traffic and failure recovery.

## 9. Calculation Assumptions: In-Flight Count vs Initiation Rate

A scanner may constrain traffic via:

- `max_in_flight = 4`.
- `max_start_rate = 3 requests/s`.
- `burst_size = 2`.
- `per_route_cap = 1` for state-changing APIs.

These bounds **complement** rather than replace one another. Against a fast app, an in-flight cap of 4 **does not** stop a scanner from firing 20 requests/s without a pace limiter; against a slow app, a 3 requests/s rate cap **does not** prevent in-flight counts from piling up as requests stall.

### 9.1. Why Both Pacing and In-Flight Guards Are Needed

A rate limiter caps how fast requests **start**; a semaphore/concurrency guard caps how many requests **sit waiting/processing**. Combining both handles both unexpectedly fast responses and stalled/hanging apps.

## 10. Choose Environment Budgets Instead of Scanner Defaults

**Define a DAST budget** prior to execution:

| Component | Design Guidance | Owner |
|---|---|---|
| Target allowlist | Origins, paths, methods, authentication actors | App owner/AppSec |
| Max in-flight requests | Total staging budget and per-job allocation | Platform/SRE |
| Max request rate | Host-wide/tenant-wide/route-specific RPS | Platform/SRE |
| Max total requests | Scan budget per session/build | AppSec |
| Per-request timeout | Tuned to staging APIs with an upper bound | Scanner maintainer |
| Max overall runtime | Timebox preventing runaway retries | CI owner |
| Session quota | Login attempts, cookie lifecycle, lockout allowance | IAM/App team |
| Stop conditions | Sustained `429`, `5xx`, p95 threshold, DB pressure | App owner/SRE |
| Cleanup | Reset test data and audit | QA/AppSec |

**No single concurrency default is safe for all apps.** A public read service handles load differently than an API mutating state, sending emails, processing payments, or issuing tokens. Side-effecting endpoints often require **serial execution** or sandboxed mocks/fixtures even while other routes run in parallel.

## 11. Sample Limit Table — For Budgeting Practice Only

Suppose an isolated staging target is authorized; the team **pre-allocates** a test budget without assuming actual capacity:

| Area | Hypothetical Starting Limit | Conditions |
|---|---:|---|
| Total HTTP in-flight for entire staging | 4 | All scan jobs share one cap |
| Request starts to host | 3 RPS | Includes spider/auth requests |
| Public GET endpoints | Up to 3 in-flight | Confirmed side-effect-free only |
| Authenticated read endpoints | Up to 2 in-flight | Valid test session/actor |
| State-changing endpoints | Max 1 in-flight | With fixtures and cleanup |
| Login attempts | Max 1 in-flight, very low rate | Prevent lockouts / brute force |
| One DAST run | Max 100 requests | Stop cleanly on budget exhaustion |
| Pilot start | 1 in-flight | Gather baseline metrics |

Numbers above **are exercise assumptions**, not benchmarked findings or universal ZAP/Burp recommendations. Real environments may face stricter owner approvals, observability gaps, or system bounds.

### 11.1. Even a "100-Request" Session Can Be Risky

If those 100 requests hit `POST /refund`, impact is far from trivial. **Request risk** matters more than raw count; active testing on state-mutating APIs requires test doubles or staging sandboxes with synthetic data and explicit approval.

## 12. Application Capacity Signals: Do Not Measure by One CPU Metric

During controlled load ramps, monitor at least:

1. **HTTP status distribution:** `2xx/3xx/4xx/429/5xx`; separate expected negative-test errors.
2. **Latency distribution:** p50, p95, p99, and timeouts under identical test fixtures.
3. **App CPU & throttling:** cgroup quotas, throttled time, ready pod count.
4. **Memory/GC:** heap pressure, OOM kills, garbage-collection pauses.
5. **Connection pools:** app HTTP workers, JDBC/DB pool saturation, wait times.
6. **Database metrics:** lock contention, slow queries, transaction failures.
7. **Gateway/WAF/CDN:** rate limiting, circuit breakers, TLS handshake failures.
8. **Auth/CSRF:** test session expiry, login failures, lockouts, stale tokens.
9. **Background jobs:** queue consumers/notifications/search indexing impact.
10. **SLO/SLA:** staging thresholds agreed with owners.

**Stable p95 alongside climbing `429`s** can mean accepted requests stay fast while many others get rejected. **Low average latency** can mask extreme p99 tails. Always inspect distributions and error denominators.

## 13. Scanner Capacity: Measure the Scanner Job, Not Just HTTP Latency

| Scanner Type | Critical Resources | Definition of "Overloaded" |
|---|---|---|
| Semgrep (SAST) | CPU, RAM, file enumeration, parsing/rules | OOM, worker crashes, skipped files/rules |
| CodeQL (SAST) | DB extraction time, RAM, query evaluation, disk | Query timeouts / partial DB, long queues |
| SonarQube Scanner/Java (SAST) | Build bytecode, CPU/RAM, server analysis queue | Scanner uploads OK yet server processing times out / fails |
| ZAP proxy/passive | HTTP history storage, passive scan queue, CPU/RAM | Growing queue, report exported before passive finishes |
| ZAP crawler/active (DAST) | HTTP requests, auth state, memory/queue | `429/503`, rate limits, invalid sessions, timeouts |
| Burp Suite (DAST) | Proxy listener, HTTP history, project RAM/disk, task settings | History backlog, tool saturation, target pressure |

With SAST, **adding CPU threads does not necessarily emit HTTP requests to the app**. With DAST, **adding scan workers directly drives more requests and load**, especially during active scanning. In mixed systems, track both capacity profiles separately.

## 14. Baseline: Measure Identical Scope Before Optimizing

A sound baseline is more than "one run at concurrency 1":

- **Same source SHA and scanner rule/pack revisions** for SAST comparisons.
- **Same deployed artifact digest, gateway config, synthetic fixtures** for DAST comparisons.
- **Same route list, methods, roles, auth state, and crawl limits**.
- **Same time budget, network topology, runner/resources**, or document differences explicitly.
- **Same success criteria** for findings, scan health, and coverage.
- **Cold/warm cache state** recorded rather than mixed unknowingly.
- **Background traffic** observed to detect noise.

If run A covers 10 APIs and run B covers 7, comparing total duration does not prove run B is faster in an **equivalent** sense. Report **time per completed required unit**, coverage, and error rate.

## 15. Controlled Ramp Experiments: 1 → 2 → 4, Never Jump Blindly

To pick concurrency, run an **authorized pilot on isolated staging** using scripts targeting only confirmed safe routes or resettable test data. Steps:

1. Verify target digest, accounts, route inventory, health checks, scope, and baseline traffic.
2. Enforce **hard ceilings** never to exceed, such as owner-approved total request budget and global RPS.
3. Start at **1 request in-flight** and a low rate, observing long enough to spot degradation.
4. Capture p50/p95/p99, successes, expected 4xx, `429`, `5xx`, timeouts, queues, CPU/RAM, DB wait.
5. Only when **all guardrails pass**, step up to 2 in-flight at the same or approved rate cap.
6. Step up to 4 in-flight **only if environment-wide budgets allow** and it is needed to meet targets.
7. If errors, latency, or resource pressure emerge, halt increases, drop back to the last stable level, or abort.
8. Repeat measurements to gauge variance; never pick settings from one lucky run.

### 15.1. Hypothetical Results Table, Not a Real Benchmark

| Config | Completed Throughput | p95 Latency | HTTP `429/5xx` | Target Resources | Hypothetical Verdict |
|---|---:|---:|---:|---|---|
| C=1, RPS cap=2 | 1.6/s | 310 ms | 0 | Good headroom | Stable baseline |
| C=2, RPS cap=3 | 2.7/s | 360 ms | 0 | Good headroom | Candidate |
| C=4, RPS cap=5 | 4.1/s | 940 ms | 429s rising | DB pool waiting | Reject this level |
| C=2, RPS cap=3 (retest) | 2.6/s | 370 ms | 0 | Stable | Selectable per policy |

All numbers **are pedagogical examples**. Never assume "C=2, 3 RPS is safe for all APIs." Decisions hold meaning only for the **measured environment, route mix, timeframe, and approved thresholds**.

### 15.2. Never Treat Experiments as Production Load Testing

The goal is finding **sufficient concurrency for staging security scans**, not stress-testing production capacity limits. If tests slow the app or trigger sustained `429`s, **do not push higher to "find the breaking point."** Dedicated load/stress testing needs separate plans, environments, and approvals.

## 16. What Does Raising Concurrency Without Raising RPS Achieve?

Given a fixed 2 requests/s cap:

- 1 in-flight request leaves the scanner idle whenever API latency exceeds 0.5 s.
- 2 or 3 in-flight requests help sustain the allowed rate across slower responses.
- Raising to 10 in-flight at the same 2 requests/s **will not increase throughput**, yet still raises open connections and memory footprint.

Therefore test the two axes separately:

1. **Hold rate fixed**, vary in-flight cap to eliminate idle waiting.
2. **Hold in-flight cap steady**, raise rate in small steps within approved budgets if headroom exists.
3. At each step, inspect **actual throughput, errors, and latency**.

Never change `C`, `R`, job count, query pack, and target build in one experiment: any regression becomes impossible to attribute.

## 17. Understanding Tail Latency and Degradation Under Load

At constant RPS, sharp p95/p99 spikes can signal:

- Exhausting worker threads or DB connection pools.
- Garbage collection or memory pressure.
- Database lock contention.
- Contention across tenants/services sharing a host.
- External dependency throttling.
- Retry storms making real load **higher** than nominal load.

**p99** fluctuates wildly on small samples. Never draw rigid quantitative conclusions from 10 requests and declare "p99=500 ms." With small samples, state **sample size and uncertainty**, running longer or repeated observations within budget rather than trusting noisy percentiles.

### 17.1. Latency Histograms Outperform Averages

Hypothetical case: 95% of requests finish in 150 ms, 5% time out at 10 s. The average looks far healthier than actual user risk; p95/p99, timeout rate, and rejected requests expose the failure. Stop criteria should reflect **tail performance and availability**, not mean latency alone.

## 18. `429 Too Many Requests`: A Quota Compliance Signal, Not a Reason to Add Workers

A `429` response typically means a layer rejected the request under rate policy. If `Retry-After` is present, clients must parse and **obey** it within allowed limits; values can be **integer seconds or an HTTP-date**. The header may be absent, and layers may apply different semantics.

### 18.1. Handling Rules

- **Slow down or pause**; never rotate IPs, swap accounts, or split jobs to evade quotas.
- Record actual rates and the enforcing layer: gateway, app, IdP, or upstream dependency.
- If retries are permitted, honor `Retry-After`, total request budget, and deadlines.
- For state-mutating endpoints, **do not auto-retry** unless idempotency is confirmed.
- If `429`s leave route coverage incomplete, mark **INCOMPLETE/BLOCKED** rather than treating 429s as proof of no vulnerabilities.
- If `429` reflects normal policy for the scanner identity, collaborate with owners on an appropriate test plan rather than bypassing policy.

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json

{"error":"rate_limited","requestId":"synthetic-req-12"}
```

This response **is illustrative**. It does not guarantee acceptance after 30 seconds: global quotas, token buckets, cluster state, or other clients may continue throttling.

## 19. `503`, Timeouts, and Connection Resets: Health Signals, Not Discovery

| Signal | Likely Meaning | Action |
|---|---|---|
| `503 Service Unavailable` | Gateway/backend overload or maintenance | Check target health, stop increasing concurrency |
| `502 Bad Gateway` | Upstream failed/timed out | Inspect proxy/ingress and app logs |
| `504 Gateway Timeout` | Upstream latency exceeded threshold | Check DB/worker/timeout chain |
| TCP reset / connection refused | Connection limit, pod restart, network | Inspect infrastructure/target state |
| Client read timeout | Slow app, network, proxy, or short client deadline | Correlate metrics; do not assume an app security flaw |
| Scanner process OOM | Scanner/runner out of RAM | Reduce scanner threads/RAM usage; verify query completeness |

**Do not immediately lengthen request timeouts** to make reports green. If p99 climbs from app overload, raising timeouts keeps more operations alive longer and **increases real concurrency and connection pressure**. Depending on root cause, cut load or fix the system rather than masking overload symptoms.

## 20. Backpressure and Bounded Retries

**Backpressure** means scanners/clients throttle or halt new work when downstream loses capacity. A prudent design includes:

- **Token bucket / leaky bucket** or pace limiter capping request start rates.
- **Semaphore** bounding in-flight requests.
- **Bounded queue** preventing unbounded backlog growth.
- **Per-request deadline** and max overall wall-clock cap.
- **Exponential backoff with jitter** for retry-eligible errors.
- **Max retries** and a **retry budget** counted against the overall request quota.
- **Circuit breaker / stop condition** when target health degrades.

```mermaid
flowchart LR
    A["Approved route candidates"] --> B["Bounded queue"]
    B --> C["Global token bucket / rate cap"]
    C --> D["Per-host / per-tenant concurrency guard"]
    D --> E["Per-request deadline"]
    E --> F["Authorized target"]
    F --> G{"Outcome"}
    G -- "2xx/expected 4xx" --> H["Evidence + progress"]
    G -- "429/5xx/timeout" --> I["Reduce / pause / abort by policy"]
    I --> J{"Budget and target health OK?"}
    J -- "No" --> K["BLOCKED + explain missing coverage"]
    J -- "Yes" --> C
```

### 20.1. Preventing Retry Storms

If 4 workers retry every second when a gateway returns `503`, traffic surges right when the server is weakest. Backoff **requires jitter, concurrency caps, shared budgets**, and no nested retry chains per logical request. Side-effecting requests need an **idempotency policy** or no retries at all.

## 21. Safe Concurrency Controller Pseudocode

The code below **describes policy**, not an executable scan script or ZAP/Burp API; it intentionally omits request payloads:

```python
# PSEUDOCODE — requires implementation via a reviewed scheduler.
budget = {
    "allowed_origins": {"https://staging.example.test"},
    "max_in_flight_global": 4,
    "max_request_starts_per_second": 3,
    "max_total_requests": 100,
    "max_runtime_seconds": 120,
    "max_retry_per_request": 1,
}

async def handle(approved_request):
    assert approved_request.origin in budget["allowed_origins"]
    assert approved_request.is_approved_for_this_run
    # Shared, atomic counters are required across ALL workers/runners.
    if not global_budget.can_start_more():
        return "BUDGET_EXHAUSTED"

    async with per_route_guard(approved_request.route):
        async with global_in_flight_semaphore():
            await global_rate_limiter.acquire()
            if target_health.is_unhealthy() or deadline.expired():
                return "BLOCKED_TARGET_HEALTH"
            response = await send_once_with_timeout(approved_request)

    if response.status_code == 429:
        global_rate_limiter.decrease()
        return "RATE_LIMITED_REVIEW_RETRY_POLICY"
    if response.status_code >= 500:
        circuit_breaker.open_if_threshold_exceeded()
        return "TARGET_ERROR_STOP_OR_REVIEW"
    return "CAPTURE_REDACTED_EVIDENCE"
```

**Do not run directly:** `global_budget`, `per_route_guard`, and other calls are placeholders for the CI/test harness to implement. The code intentionally **never auto-retries** `POST/PUT/PATCH/DELETE` to avoid side effects. Across distributed runners, semaphores/tokens require a **shared coordinator or lease**, not process-local variables.

### 21.1. Role of Retries in Coverage

If a request hits `429`, an allowed retry **does not count as "endpoint covered"** until a response matching the oracle and actor arrives. If the budget runs out, record **NOT_ASSESSED**. Never count every HTTP 2xx as meaningful test coverage if the body is actually a login page or mock fallback.

## 22. Adaptive Concurrency: Ramp Slowly, Cut Fast, Never Hunt Breaking Points

A common strategy is **additive increase / multiplicative decrease (AIMD)** within budget limits:

1. Start at an approved `C_min`.
2. After a statistically sufficient observation window with **no errors/quota/latency regressions** and valid coverage, add **one unit**.
3. Upon seeing `429`, tail latency breaching guardrails, or degraded target health, **cut sharply or stop**.
4. Do not ramp back up until recovery criteria pass and the owner permits.
5. Never exceed `C_global_hard_max` or `RPS_cap` regardless of healthy prior metrics.

**This is an illustrative control strategy, not a built-in option across all scanners.** For production or sensitive endpoints, **locking in a low approved rate** is often safer than adaptive probing.

### 22.1. Choosing Non-Oscillating Measurement Windows

Updating concurrency on every single request causes oscillation from network jitter. Use **measurement windows**, hysteresis, and sensible sample counts fitting the budget; never ramp unboundedly to maximize throughput at p95's expense.

## 23. Define Stop Conditions Before Running

Stop conditions should be owner/SRE-approved and monitored **directly**, not only from the scanner host:

| Signal | Action Type | Meaning |
|---|---|---|
| Host outside allowlist | **STOP immediately** | Testing scope violated |
| State-mutating request lacking authorization/cleanup | **STOP immediately** | Risk of unintended side effects |
| Service health check fails | **STOP/PAUSE** | Prioritize app stability |
| DB pool saturation, pod restarts/OOM | **STOP** | Downstream system impacted |
| Abnormal `429` or `503` rise | **PAUSE, cut load, review** | Quota or availability pressure |
| p95/p99 exceeds approved threshold | **Lower concurrency or stop** | Performance guardrail breached |
| Scan timebox/request budget exhausted | **STOP + INCOMPLETE report** | Do not retry endlessly |
| Session/auth expired or locked out | **PAUSE/STOP** | Invalid coverage and IAM risk |
| Scanner query fail/timeout/OOM | **STOP scan health check** | Untrustworthy SAST report |
| Canary/critical API latency degrades | **STOP immediately** | Other workloads impacted |

**Never hardcode a universal cutoff** like "always STOP at p95 > 1 s" without a baseline/SLO. Thresholds are **environment-specific policies**. Without observability to detect stop conditions, do not run concurrency-ramp experiments on sensitive environments.

## 24. Separating Expected Negative-Test Errors from Overload Errors

A DAST/API suite may **intentionally** send malformed input to test validation, producing `400` or `403`. Never count all 4xx responses as system errors. Conversely:

- `429` may reflect **rate limiting** working properly while leaving coverage incomplete.
- `401` on a protected route can mean the **test session expired**, not an expected security pass.
- `403` on a negative authorization test can be PASS **only if actor, resource, and oracle match**.
- Unexpected `500` indicates an app error; do not assume a vulnerability automatically.
- `404` on an out-of-inventory path may be expected, yet on a required route it is a coverage gap.

Measure error rates per **request class** (expected/invalid/negative control/overload) to avoid misdecisions.

## 25. Rate Limiting by Host, Route, and Actor

A single domain-wide cap may be insufficient:

| Quota Layer | When Useful | Risk If Omitted |
|---|---|---|
| Host/global | Multiple tools hit one staging target | Combined jobs exceed gateway/app budgets |
| Per API route | Route runs heavy DB queries or mutates state | One heavy path slows the whole system |
| Per user/account | Auth lockout / session caps | Test account gets locked or 429'd |
| Per tenant | Multi-tenant staging with per-tenant quotas | Impacts other actors/test data |
| Per auth endpoint | Login/refresh/reset token endpoints are sensitive | Lockouts, email spam, or token churn |
| Per external dependency | Third-party APIs carry fees/quotas | Side effects and out-of-scope calls |
| Per scanner type | Burp manual, ZAP crawler, ZAP active behave differently | Background/crawler traffic overlooked |

**Global budgets and per-entity limits must apply together**, preventing host-cap evasion via extra accounts or IPs. In authorization tests, each actor also needs isolated sessions/tokens and strict testcase mapping to avoid false positives.

## 26. Authentication and Concurrency: Requests Are Not Always Independent

DAST often requires logins, refresh tokens, CSRF tokens, and stateful step sequences. Sending requests from **the same workflow** concurrently can break the very condition under test:

- A session may allow only one state update at a time.
- Refresh-token rotation causes concurrent requests holding the old token to receive `401`.
- Single-use CSRF tokens cause parallel replays to fail.
- Login retries trigger account lockouts.
- `create → update → view → delete` APIs have strict ordering dependencies.

### 26.1. Dependency-Aware Scheduling

Only genuinely independent tasks (such as `GET` on confirmed-safe public static resources) should run in parallel within budget; state-dependent steps must run via a **DAG workflow** or serially per session.

```mermaid
flowchart LR
    A["Login alice-blue"] --> B["Get token / session"]
    B --> C["Read own order A"]
    B --> D["Read own profile"]
    C --> E["Compare permitted response marker"]
    D --> E
    E --> F["Logout / cleanup"]
    G["Independent public GET checks"] --> H["Can run in parallel within global cap"]
```

In this diagram, reading order and profile runs in parallel only if **session policy allows it and the workload is approved**. Login and logout remain coordinated so sessions aren't invalidated mid-flight.

## 27. Multi-Tenant and BOLA: Lack of Isolation Corrupts Security Conclusions

Suppose Alice belongs to `tenant-blue` and Carol belongs to `tenant-red`. A BOLA suite requires:

1. Separate Alice and Carol sessions, never sharing tokens/cookies.
2. Synthetic fixtures per actor, e.g., `SYNTHETIC_ORDER_A` and `SYNTHETIC_ORDER_C`.
3. Positive controls passing before negative controls run.
4. Authorized cross-tenant read tests using synthetic data only—never real data.
5. If running in parallel, guaranteeing fixtures **are not mutated by other tests**.
6. Recording source SHA/artifact digest and observed responses/side effects.

A `403` caused by **rate limits/expired auth** must not be reported as "BOLA test PASS" without proving it came from an **object authorization** decision. If concurrency corrupts sessions or fixtures, mark the suite **INCONCLUSIVE**.

## 28. Coverage Must Never Shrink During Optimization

For DAST, evaluate **route/role/method/state coverage**, not just URLs:

| Dimension | Example | How to Report Gaps |
|---|---|---|
| Origin | `https://staging.example.test` | OUT_OF_SCOPE for other hosts |
| Route | `/api/orders/{id}` | NOT_ASSESSED if uncalled |
| Method | `GET`, `POST` | Never assume GET covers POST |
| Actor | anonymous/Alice/Carol/admin | Never assume one token covers all roles |
| Session state | logged out/logged in/expired | Auth preflight FAILED if mismatched |
| Response class | `200` JSON/`401`/`302` login | Never treat redirects as API responses |
| Business state | draft/paid/archived | Untested states are gaps |
| Scan stage | passive/crawl/active/manual | Never assume stages are equivalent |

**For SAST**, coverage covers **source files/languages/modules/rules/query packs**. Raising parallelism so the scanner drops a package, times out queries, or truncates logs is a **failure**. Comparing finding counts across two runs without comparing **coverage and rulesets** yields wrong conclusions.

## 29. Semgrep: Tuning Jobs on the Static Analysis Host

Semgrep uses rules for structural matching and supports taint/semantic modes depending on edition/version. Some CLI versions limit **jobs/parallel workers**, e.g.:

```bash
# Educational example; rule config and Semgrep version must be pinned.
# Run in a team-owned project, not an already-executed command.
semgrep scan \
  --config ./security-rules \
  --jobs 2 \
  --json \
  --output semgrep-results.json
```

**Verify option syntax against the exact Semgrep CLI version in use.** `--jobs 2` tunes local runner concurrency per version behavior; it **does not throttle HTTP request rates to apps**, because Semgrep SAST makes no requests to staging to match code patterns.

### 29.1. Avoid Raising Workers When Runners Lack RAM

As each worker parses/evaluates rules, memory usage rises; heavy files or rules can create worker skew. Check:

- Full source inventory and ruleset completion.
- CPU throttling and peak RSS/memory.
- Per-file/per-rule timeouts, skipped/unsupported files.
- Exit status, JSON report validity, and deduplicated result counts.
- Wall-clock timings at `jobs=1,2,4` on approved runners.

**Goal:** pick enough workers to cut runtime **without dropping files/rules or timing out**, leaving headroom for builds and peer scanners. If 4 workers trigger OOM yielding empty JSON, never call it "0 vulnerabilities."

### 29.2. Keep Semgrep Rulepack and Baseline Fixed When Comparing Performance

If two runs differ in rules, include/exclude config, or Semgrep engine version, runtime and finding counts change for reasons beyond worker count. Record `config revision`, full source SHA, CLI version, and scan status; compare identical workloads first.

## 30. CodeQL: Query Threads, RAM, and Database Extraction

CodeQL separates **database creation/extraction** and **query evaluation/analysis**, each with distinct resource profiles. Given a validly created database/query suite, e.g.:

```bash
# Illustrative; database creation and pinned CodeQL CLI/query suite come first.
codeql database analyze ./codeql-db \
  ./queries/security.qls \
  --threads=2 \
  --ram=4096 \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

Options like `--threads` and `--ram` are **analysis budgets** per CLI version; consult pinned documentation. `--ram=4096` in this example serves as a MB memory limit under that CLI syntax, yet does not guarantee the entire container stays strictly under 4 GiB in all cases. Never copy configs onto low-RAM nodes without accounting for extraction/builds and co-located processes.

### 30.1. More Threads Cannot Fix Missing Bytecode/Build Context

If a CodeQL database missed a Java module or extraction failed, adding query threads will not make the scan complete. Verify **DB creation success, language, build commands/module inventory** before benchmarking query evaluation. Never compare a 20-minute full-DB run against a 5-minute partial-DB run as equivalent optimizations.

### 30.2. Query Cost and Memory Pressure

Dataflow queries consume heavy memory/CPU; extra parallelism can spike **GC/OS paging/heap pressure** and trigger timeouts. Inspect query-level timings, failed queries, SARIF validity, build/extraction logs, and runner resources. Often **capping concurrent CodeQL jobs** beats raising threads per job.

## 31. SonarQube/Java: Build Parallelism Differs from Scanner Upload and Server Queues

In Maven/Gradle projects, do not confuse:

| Setting | Effect | What It Is Not |
|---|---|---|
| Maven `-T` | Parallelizes Maven reactor builds where supported | HTTP DAST rate limit |
| Gradle `--max-workers` | Caps Gradle worker/task concurrency | SonarQube server Compute Engine threads |
| SonarScanner analysis | Reads build/source metadata and uploads report | Active web vulnerability scanner |
| SonarQube Server Compute Engine | Processes reports and computes metrics/gates | Worker pool for CodeQL |
| CI job concurrency | Parallel pipeline jobs | Guarantee of query coverage |

A successful Maven build and SonarScanner upload do not mean the server **finished processing the analysis or passed the Quality Gate**. When many projects upload simultaneously, the **server compute queue** grows and delays completion; adding Maven threads will not clear Compute Engine backlogs.

### 31.1. Sound Optimization Sequence

1. Build Java at tested safe parallelism.
2. Confirm compiled bytecode, tests, and JaCoCo XML match the source SHA.
3. Run the scanner with complete build metadata; never drop modules for speed.
4. Watch server Compute Engine queue/latency and task completion.
5. Fetch the gate for the **exact analysis ID**, never stale dashboard states.

If the server is backlogged, reduce **SonarQube CI project fan-out** or stagger schedules; never treat pending analysis as a security verdict.

## 32. OWASP ZAP: Passive Queues Differ from HTTP Request Concurrency

With **ZAP**, distinguish:

| Component | Emits HTTP Requests to Target? | Controls to Consider |
|---|---|---|
| Proxy observation | Browser/API client emits normal requests | Client traffic rate and scope |
| Passive scan rules | Analyzes captured messages without extra payloads | Passive queue CPU/throughput and drain completion |
| Traditional/AJAX Spider | Crawls and sends many HTTP requests | Requests/host rate, depth, duration, URL exclusions |
| Active Scan | Sends test payloads to target | Threads per host, strength/threshold, rate, stop conditions |
| ZAP Baseline | Usually runs spider/crawl generating requests, then passive analysis | Crawl budget and passive queue drain |
| API automation tests | Test runner sends requests through ZAP | Client-level RPS and in-flight budget |

**Never claim ZAP passive scanning has "zero load"**: it uses scanner CPU/RAM, and any paired spider emits HTTP traffic. Conversely, adding passive-queue worker threads does not necessarily raise HTTP traffic; distinguish traffic sources.

### 32.1. ZAP Configuration Depends on Version and Add-Ons

Settings for **threads, scan policy, max duration, requests per host, or delays** live in the GUI, API, or Automation Framework depending on ZAP version/add-ons. When configuring:

1. Verify the **mechanism and units** of each option on the running version.
2. Align settings with the **target-wide budget** from AppSec/SRE.
3. Verify actual traffic in History/telemetry, not UI inputs alone.
4. When multiple ZAP jobs hit one target, enforce an external global coordinator.
5. Record ruleset/policy revision, timebox, auth state, and queue status.

Never invent flags like `--concurrency=N` if a script doesn't support them; **wrapper scripts and the Automation Framework have distinct schemas**. Pull sample configs from the **exact version** and verify in the lab.

## 33. ZAP Baseline: Passive Analysis Yet the Spider Still Emits Requests

An illustrative Baseline command limiting **spider duration** (not direct thread count):

```bash
# ILLUSTRATIVE ONLY; never run against unauthorized hosts.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -m 2 \
  -r baseline.html \
  -J baseline.json
```

Key takeaways:

- `-m 2` in standard Baseline usage caps **spider duration in minutes**, **not URL count** or safe RPS.
- `stable` is an illustrative tag; reproducible pipelines should **pin container image digests/releases**.
- Browser/spider requests can still alter state if the target has unsafe GET handlers.
- Baseline **does not replace active DAST or business-logic testing**.
- Results are valid only when schema-valid reports exist, the passive queue drains, target/auth coverage suffices, and the scanner didn't fail.

### 33.1. Do Not "Increase Concurrency" by Launching Multiple Baseline Jobs

Running 4 Baseline containers in parallel with each spidering independently **multiplies load on one host** and creates duplicate traffic/alerts. To partition coverage, split across **non-overlapping routes or environments**, apply a shared global RPS/in-flight cap, and record scan provenance.

## 34. Burp Suite: Proxy History, Manual Testing, and Automated Scanning

**Burp Proxy** records test-browser traffic; opening multiple tabs or windows raises HTTP concurrency. **Repeater** resends single requests manually; **Intruder/Scanner** (edition/license dependent) can emit high request volumes. Never confuse UI/proxy capture concurrency with active scanning capacity.

### 34.1. Safe Concurrency Practices in Burp

- Use only **authorized test projects/browsers** with explicit scope, accounts, and fixtures.
- Check request concurrency/throttle controls for the exact scanner edition/version **in official docs**.
- Enforce a shared **global rate budget** whenever Burp runs alongside ZAP or API tests.
- In manual Repeater, avoid firing parallel POST/DELETEs with side effects.
- Record request/response evidence, target health, session context, and tool used.
- On small laptops, HTTP history/project files consume heavy RAM/disk; trim traffic and purge sessions per policy.

**Do not treat Burp Community as having the same Scanner automation as Burp Professional or DAST services.** Capabilities and limits vary by edition and must be verified against the operated product.

## 35. Orchestrating Semgrep, CodeQL, ZAP, and Burp by Resource Class

| Workload | Primary Resource | How to Bound |
|---|---|---|
| Semgrep PR quick scan | Runner CPU/RAM | Semgrep jobs and CI runner limits |
| CodeQL Java dataflow | CPU/RAM/database disk | Query threads/RAM, concurrent CodeQL jobs |
| SonarQube scanner & server | Build/analysis CPU, server queue | Build workers + server queue/fan-out |
| ZAP passive | Scanner CPU/queue, captured traffic | Passive completion + input traffic |
| ZAP active/spider | Target HTTP/DB/auth + scanner | Per-host/global RPS/in-flight, timebox |
| Burp manual proxy | Browser/manual actions + scanner history | Session/scoped manual pacing |
| API security regression | App/DB, test fixtures | Per-actor/route concurrency, global limit |

**Never apply one `threads=4` setting across every scanner**; the parameter means different things. One run may speed up SAST via CPU parallelism on a beefier runner while holding DAST at 1–2 in-flight requests per staging policy.

### 35.1. Critical-Path Optimization

Suppose a pipeline looks like:

```text
Compile/Test (8m) ──┐
Semgrep (2m) ───────┤
CodeQL (10m) ───────┘ → Build release candidate (3m) → DAST staging (6m)
```

If early jobs run in parallel on **isolated, adequately sized runners**, the pre-candidate critical path is **10 minutes**, not 8+2+10 = 20 minutes. Sharing one contended runner can slow all three down. Never crank up DAST request concurrency to compensate for a bottleneck sitting in CodeQL or compilation.

## 36. Enforcing Global Limits When Multiple CI Jobs Hit Staging

Suppose staging allows at most **4 DAST in-flight requests** per approved tests:

- ZAP job A requests 2 slots.
- API test job B requests 1 slot.
- Burp manual lab holds 1 slot.
- ZAP job C arrives and must **wait for a lease**, never taking 2 more slots.

**Setting `MAX_IN_FLIGHT=4` locally inside each job creates no global cap.** A coordinator with atomic counters/leases or a job scheduler is required to enforce the **aggregate** limit.

### 36.1. Lock Resources by Target Identity

A lease key should map to **staging environment + origin/API gateway + tenant quota class**; if two DNS names share one gateway/DB, locking solely by hostname fails to protect the shared bottleneck. Conversely, merging genuinely independent staging clusters under one lock slows pipelines needlessly.

### 36.2. When the Coordinator Fails

Safety rule: **no lease, no outbound HTTP requests** for scans bound by a shared budget. Never fall back to "let each job run up to 4," which shatters the global cap. State must become **BLOCKED/RETRY_LATER** per CI policy, never PASS.

## 37. Scheduling Multiple Scans to Avoid Peak Contention

To reduce staging and CI contention:

1. Use **per-target scan locks** for heavy DAST jobs when needed.
2. Partition test groups by API boundary/tenant sharing an aggregate quota.
3. Schedule full DAST during quiet staging windows with fewer competing tests.
4. Keep fast PR SAST on dedicated runners; run full scans pre-merge/nightly/at release per risk policy.
5. Prevent multiple branches from continuously redeploying **one shared staging target** mid-DAST.
6. Bind scans to immutable artifact digests and deployment leases so versions don't drift mid-run.
7. When halted for health, enforce clear cleanup and rescheduling workflows.

**Never move mandatory security checks outside the release gate just to cut duration** when policy requires pre-deploy verification. Tier scans by risk while preserving mandatory release coverage.

## 38. Configuration Matrix by Endpoint Sensitivity

| Endpoint Type | Default Strategy | Concurrency Level |
|---|---|---|
| Public versioned static assets | Passive/header checks, bounded GETs | Parallelizable within host budget |
| Side-effect-free public GET APIs | Bounded crawler/API tests | Ramp slowly if telemetry holds steady |
| Authenticated read APIs | Per-user sessions, protected fixtures | Cap per session/tenant |
| Login / password reset | Manual/controlled tests, avoid lockouts | Very low; serial when needed |
| Create/update/delete | Synthetic fixtures + idempotency/cleanup | Serial or DAG-aware |
| Payment/notification/external APIs | Mock/sandbox, zero production impact | Minimal and pre-approved |
| Resource-heavy export/search | Dedicated capacity / DB safeguards | Bound by p95/DB pool |
| Admin / privileged API operations | Role-specific approved tests | No indiscriminate auto-discovery |

The goal isn't one uniform rate across every route. **Allowing 4 concurrent public GETs in the lab alongside strictly serial password-reset tests** can happen inside the very same scan.

## 39. CI/CD Gates Must Distinguish Real Completion from Process Exit

A trustworthy **security gate** separates:

| Outcome | Meaning | Decision |
|---|---|---|
| **Scan completed + all coverage met + no blocking risk** | Valid result within policy scope | PASS stage |
| **Scan completed + blocking finding** | Complete evidence, policy violated | FAIL stage |
| **Rate limit / target health stop** | Mandatory DAST scope incomplete | BLOCKED / INCOMPLETE |
| **Scanner OOM / query errors** | SAST failed to execute all rules/queries | BLOCKED |
| **Auth preflight failed** | Authenticated behavior unobserved | NOT_ASSESSED |
| **Report missing/malformed** | Insufficient result evidence | BLOCKED |
| **Server-side analysis pending** | Server still computing, gate unknown | PENDING / BLOCKED on timeout |
| **Risk needing AppSec verification** | Alert lacks data to decide | NEEDS_REVIEW with owner/SLA |

**Never ignore scanner errors on timeout.** `0 findings` in an empty report, failed queries, or HTTP `429` across routes never mean "no vulnerabilities."

## 40. CI Concurrency and Scan-Health Orchestration Diagram

```mermaid
flowchart TD
    A["Immutable source SHA + release artifact"] --> B["SAST runner quotas: CPU/RAM"]
    A --> C["Deploy approved staging digest"]
    B --> D["Semgrep / CodeQL / SonarQube analysis"]
    C --> E["Acquire global DAST quota lease"]
    E --> F["ZAP/Burp/API test bounded HTTP traffic"]
    F --> G{"Target health and scan budget OK?"}
    G -- "No" --> X["Pause/Stop; BLOCKED + missing coverage"]
    G -- "Yes" --> H["Finish required routes/roles and queue"]
    D --> I{"SAST complete, files/queries covered?"}
    I -- "No" --> X
    I -- "Yes" --> J["SAST report + metadata"]
    H --> K["DAST evidence + coverage + metrics"]
    J --> L["Security policy evaluator"]
    K --> L
    L --> M{"Blocking issue or missing evidence?"}
    M -- "Blocking issue" --> N["FAIL with remediation owner"]
    M -- "Missing evidence" --> X
    M -- "No" --> O["PASS stage; retain audit/provenance"]
```

To prevent deadlocks, the coordinator **releases leases** on clean completion or policy stop and uses **TTLs/heartbeats** for killed jobs. Yet TTL expiration must not silently drop a lock while a scanner still emits traffic; stop traffic or quarantine the runner when leases expire.

## 41. Concurrency Configuration Manifest for Reproducing Runs

An **internal** configuration record should capture:

```yaml
# CONCEPTUAL POLICY RECORD, not a native Semgrep/ZAP/CodeQL schema.
policy_id: devsecops-staging-scan-budget-v3
target:
  origin: https://staging.example.test
  artifact_digest: sha256:<SYNTHETIC_ARTIFACT_DIGEST>
  environment: isolated-staging
  approved_route_inventory: synthetic-orders-v2
limits:
  global_http_in_flight: 4
  global_request_starts_per_second: 3
  per_session_in_flight: 2
  state_changing_route_in_flight: 1
  max_requests_per_run: 100
  overall_runtime_seconds: 120
  max_retries_per_request: 1
  require_shared_lease: true
scanner_workers:
  semgrep_jobs: 2
  codeql_threads: 2
  codeql_ram_mb: 4096
  dast_job_fanout: 1
stop_conditions:
  - out_of_scope_request
  - target_health_failure
  - unexpected_overload_response
  - db_pool_saturation
  - scanner_oom_or_query_failure
quality:
  require_static_modules_covered: true
  require_authenticated_route_controls: true
  require_passive_queue_drained: true
  require_report_integrity: true
  fail_closed_on_incomplete: true
owner: appsec-platform
review_after: "next scanner or deployment architecture change"
```

**All measurements and thresholds above are hypothetical illustrations**, not verified tuning. Organizations must populate them from measured baselines and approved policies; never upload this YAML assuming ZAP/Burp natively enforce global caps. Controls like `require_shared_lease` require actual **CI coordinator** implementation.

### 41.1. Separate Configuration from Telemetry

**Configured cap = 4** does not prove **actual max in-flight ≤ 4** if outside clients exist. Reconcile manifests against observed telemetry: requests started/received, in-flight gauges, rates, background load, queues, and errors.

## 42. Scan Run Manifest: Which Settings Ran and Was Coverage Complete?

```json
{
  "scanRunId": "scan-staging-1042",
  "policyRevision": "devsecops-staging-scan-budget-v3",
  "sourceSha": "<FULL_SOURCE_SHA>",
  "artifactDigest": "sha256:<SYNTHETIC_ARTIFACT_DIGEST>",
  "tools": {
    "semgrep": {"version": "<PINNED>", "jobs": 2, "status": "completed"},
    "codeql": {"version": "<PINNED>", "threads": 2, "status": "completed"},
    "zap": {"version": "<PINNED>", "mode": "authorized-staging", "status": "completed"}
  },
  "capacity": {
    "configuredMaxHttpInFlight": 4,
    "observedMaxHttpInFlight": 3,
    "configuredStartRateRps": 3,
    "observedStartRateRps": 2.7,
    "httpTimeouts": 0,
    "http429Count": 0,
    "http5xxCount": 0
  },
  "coverage": {
    "requiredRoutes": 12,
    "verifiedRoutes": 12,
    "authRoles": ["alice-blue", "carol-red"],
    "staticModulesRequired": ["orders-api"],
    "staticModulesAnalyzed": ["orders-api"]
  },
  "reports": {
    "semgrepHash": "<REPORT_SHA256>",
    "codeqlSarifHash": "<REPORT_SHA256>",
    "zapReportHash": "<REPORT_SHA256>"
  },
  "releaseGate": "PENDING_APPSEC_REVIEW"
}
```

**Illustrative JSON, not a real scan result.** `observedMaxHttpInFlight` needs a reliable measurement source; if estimated from a single process, note **measurement scope/uncertainty**. Data may miss requests from browsers, load balancers, or jobs outside the coordinator.

### 42.1. Never Mark Completed While Queries or Queues Remain Pending

CodeQL/SonarQube may have asynchronous analysis phases; ZAP has a passive queue; CI report uploads may lag behind execution. Every tool needs its own **health check** before the policy evaluator consumes reports. Without source SHA or artifact digest, never link SAST and DAST to the same release candidate.

## 43. Measuring Throughput Without Creating False Speedups

Valid comparisons measure **the same unit of work**:

| Metric | How to Measure | Pitfall to Avoid |
|---|---|---|
| Wall-clock scan duration | Job start to valid report / drained queue | Measuring only scanner process runtime |
| Completed required requests | Requests passing exact auth/response oracles | Counting `401/302` as successes |
| Unique route/role/method coverage | Inventory vs observed outcomes | Counting duplicate URLs as new coverage |
| SAST analyzed files/modules | Inventory matched to source SHA | Using total repo line counts |
| Query/rule completeness | Succeeded/failed/skipped counts | Treating empty SARIF on query timeout as clean |
| Effective throughput | Valid useful completions / duration | Counting retries as new useful tests |
| p95/p99 | Response timings over sufficient sample size | Reporting p99 from 5 samples |
| Scanner resource efficiency | CPU-seconds / peak RAM per run | Checking instantaneous %CPU once |
| Target impact | Health/DB/other actors' SLOs | Reading only scanner logs |

### 43.1. Never Use Finding Count as a Throughput Metric

A scan producing **more alerts** isn't automatically better than one with fewer; spikes can reflect duplicates, false positives, or rule changes. Concurrency tuning targets **duration, resource usage, and coverage completeness**, not maximizing alert counts.

## 44. Risks of Running Multiple Scanners: Combined Resources and Impact

A pipeline might execute:

- Semgrep on PR: short CPU burst.
- CodeQL dataflow: heavy RAM/CPU.
- Maven build: heavy CPU/disk, plus network dependency downloads.
- ZAP crawler: raises request load on staging.
- ZAP passive: burns runner CPU/queue.
- API authz tests: hold separate session states and fixtures.

### 44.1. Choosing Topologies That Avoid Contention

| Topology | Benefit | Risk |
|---|---|---|
| All tools on one runner | Easy setup, minimal infra | CPU/RAM/disk contention, scan OOMs |
| SAST on independent runners | Cuts query/build competition | Requires quota/cost governance |
| DAST runner near staging | More consistent network latency | May compete on the same cluster if unisolated |
| Multiple DAST jobs sharing target | Potential parallel coverage | Contends on DB, rate limits, auth lockouts |
| Dedicated staging per branch | Isolates runtime state | Higher infra cost; must verify digest/network |

**Adding machines isn't always the answer.** For heavy scanners, cutting fan-out, pinning query suites, allocating verified RAM, or splitting runners often outperforms adding threads. For DAST, extra workers **never replace application capacity quotas**.

## 45. Process When Optimization Causes False Negatives

Red flag: a run finishes dramatically faster yet findings disappear. Before marking "fixed":

1. **Compare source SHA / artifact digest** between runs.
2. Compare scanner / query pack / ruleset versions and profile settings.
3. Compare scope: modules, files, URL/method/actor/state.
4. Inspect skipped files, failed queries, timeouts, passive queues, and HTTP errors.
5. For DAST, verify the **test session remained valid** rather than hitting login pages.
6. For SAST, confirm complete bytecode/DB extraction and valid report hashes.
7. If the scan was incomplete, classify **NOT_ASSESSED/BLOCKED**, never "FALSE_POSITIVE" or "FIXED."
8. Rerun at lower concurrency on the identical workload to isolate config effects.

### 45.1. Example "60% Faster" Gone Wrong

At high concurrency, the crawler finishes in 2 minutes yet 40% of requests hit `429` and only 60% of authenticated routes are evaluated. The report shows fewer alerts; that is a **coverage regression**, not fewer vulnerabilities. Time metrics hold value only alongside **valid completed check ratios**.

## 46. Practice A: Choosing Configuration from Telemetry

**Given hypothetical telemetry on authorized staging:**

| Run | Global In-Flight | RPS Cap | p95 (ms) | 429/5xx | DB Pool Wait | Verified Coverage |
|---|---:|---:|---:|---:|---|---:|
| A | 1 | 2 | 320 | 0/0 | Low | 12/12 |
| B | 2 | 3 | 370 | 0/0 | Low | 12/12 |
| C | 4 | 5 | 1150 | 8/3 | High | 9/12 |
| D | 2 | 3 | 390 | 0/0 | Low | 12/12 |

**Questions:**

1. Which run lacks evidence to PASS, and why?
2. From the given data, which level looks like a **candidate** for further testing?
3. What metrics are still missing before approving a real staging/production policy?
4. If C finished fastest yet verified only 9/12 routes, should it be chosen?
5. If Semgrep `jobs=4` triggers CodeQL OOM on the same runner, which layer do you tune?
6. If `429` occurs only on login, should you adjust the global limit or per-route/per-account policy?

### 46.1. Suggested Answers

- **Run C fails** due to 429/5xx errors, high DB wait, and incomplete coverage; never pick it despite shorter duration.
- **B/D are candidates** in the experiment, yet still require owner thresholds, uncertainty bounds, scanner completeness, and background-load checks.
- Missing metrics: **sample sizes, timestamps, target health/CPU/DB telemetry, total budgets, source/artifact identity, retries, scanner versions**, and approved SLOs.
- When Semgrep/CodeQL contend for CPU/RAM on one runner, lower **SAST concurrency or separate runners**—never tweak DAST HTTP rates to fix runner OOMs.
- For login throttling, tighten **per-auth-endpoint/account rates** to avoid lockouts while preserving the global cap.

## 47. Practice B: Designing a Scan Budget for Two Jobs Sharing a Target

**Hypothetical scenario:** ZAP checks response headers on `orders-api`, while an API test runner checks cross-tenant authorization on `billing-api`. Both traverse the **same gateway**, DB cluster, and staging ingress.

### 47.1. Tasks

Design a policy specifying:

- Owner-approved global max in-flight and global RPS.
- Per-job slots and **lease** registration mechanics.
- Per-account/tenant caps; serial login/refresh where needed.
- Forbidden crawler endpoints and mocked state-changing calls.
- Health guardrails, request/time budgets, backoff/stop rules.
- Coverage inventories for both `orders-api` and `billing-api`.
- Scan manifest recording actors, source SHA, artifact digest, and queue status.

### 47.2. Design Guidance

**Never grant 4 slots per job when the global cap is 4.** Splitting 2 slots for ZAP and 2 slots for the API runner works **only when** route, session, RPS, and health constraints all hold simultaneously. When a job ends, slots return safely; new jobs start only after coordinator lease confirmation. If the coordinator goes down, fail closed rather than breaching quotas.

## 48. Gherkin: Acceptance Criteria for Responsible Concurrency Tuning

```gherkin
Feature: Tune SAST/DAST concurrency within approved capacity

  Scenario: RPS limit and in-flight limit must not be confused
    Given a scanner with a global in-flight limit of 4
    And a global request start rate of 3 requests per second
    When the scanner orchestrates approved requests
    Then the in-flight request count must not exceed the configured limit
    And request start rate is enforced independently per time window

  Scenario: Two DAST jobs share one staging quota
    Given staging has a global in-flight budget of 4
    And ZAP job A holds 3 slots
    When API test job B requests 2 slots
    Then job B must not receive more than the remaining available slots
    And without a valid lease job B must wait or record BLOCKED

  Scenario: Rate limiting leaves DAST results incomplete
    Given the authenticated order API is a required route
    And requests to the API receive 429 due to rate limits
    When the run finishes without a valid response for the intended actor
    Then the route is marked NOT_ASSESSED or INCOMPLETE
    And the report must not PASS merely because zero alerts appeared

  Scenario: Stop conditions protect the staging target
    Given owner-approved app health thresholds
    And raising concurrency pushes app p95 and DB wait past thresholds
    When the controller observes metrics breaching limits
    Then the controller must throttle or halt outbound requests
    And must not resume ramping without authorization and health recovery

  Scenario: Increasing Semgrep jobs preserves rule coverage
    Given two Semgrep runs scanning the same source SHA and ruleset
    When the runner increases jobs from 1 to 4
    Then both runs must analyze all required files and rules
    And OOM or skipped files must mark the affected run BLOCKED

  Scenario: Raising CodeQL threads while DB misses a module
    Given the CodeQL database lacks source for billing-api
    When queries run with 4 threads and SARIF reports zero findings
    Then billing-api remains NOT_ASSESSED
    And zero vulnerabilities must not be concluded for billing-api

  Scenario: Authenticated workflows survive concurrency intact
    Given Alice holds a valid session/token and synthetic order A
    And the workflow uses lifetime-bounded CSRF tokens
    When DAST reads the order at approved concurrency
    Then the positive control must return SYNTHETIC_ORDER_A
    And 401 responses from invalid tokens must not count as security test PASS

  Scenario: Never let scanner errors mask gates
    Given the DAST report is missing due to scan timeout
    And the quality evaluator lacks required evidence
    When CI evaluates the release candidate
    Then the gate must return BLOCKED or require re-evaluation per policy
    And must not return PASS simply because alert count is zero
```

These Gherkin scenarios are **acceptance criteria**, not runnable tests by themselves. They require step definitions, metrics adapters, policy evaluators, scanner configs, and scoped fixtures. Never run load tests on production to prove a training scenario.

## 49. Troubleshooting: When Concurrency Tuning Fails to Help

| Symptom | Possible Cause | Safe Check |
|---|---|---|
| Raising Semgrep `jobs` barely changes runtime | I/O/file parsing/other bottleneck; overhead or unbalanced rules | Compare scanner timings and runner CPU/RAM |
| Semgrep finishes faster yet skips many files | Memory/timeout/path exclusions | Inspect scan health, file inventory, rules |
| Raising CodeQL threads triggers OOM | Insufficient RAM for concurrent queries | Lower threads, add verified RAM, or split runners |
| CodeQL SARIF reports fewer findings | Failed queries, missing DB module, or changed rule pack | Compare source SHA, query/DB coverage, and logs |
| SonarScanner uploads fast yet gate lags | Compute Engine server queue/backlog | Monitor analysis task/gate; trim CI fan-out |
| ZAP passive queue stretches out | Passive rules burn CPU/IO; too many messages | Trim input traffic; ensure queue drains |
| ZAP active runs fast yet `429` spikes | Excessive RPS or multiple jobs sharing target | Throttle, check global budget and `Retry-After` |
| Burp browser requests feel sluggish | Proxy interception/History/project bloat or slow target | Separate client/proxy/target latencies |
| API `401` under higher concurrency | Session rotation/CSRF/cookie race | Serialize per session; verify auth positive control |
| API `403` on cross-tenant tests | Valid authz **or** WAF/quota block | Inspect oracle, security headers, server policy |
| API p95 spikes while CPU stays low | DB pool, locks, slow network/upstreams | Watch DB wait, pool occupancy, dependencies |
| p99 looks strangely smooth after ramping | Tiny sample size; 429s excluded from latency stats | Report n/denominator/errors and retest |
| Retries push traffic past budget | Uncounted retries, independent jobs | Bound retries and enforce atomic global counters |
| Empty scan report on timeout | Swallowed errors / `|| true` | Separate FAILED/BLOCKED from validation |
| DAST target switches version mid-run | Shared staging redeployed mid-test | Deployment lease + immutable digest |
| Nightly full scan fast, PR scan slow | Different runner capacity/queues/caches | Compare environments and critical paths |
| Multiple jobs share one gateway | Per-job caps without global coordinator | Target-wide lease/rate limiter |

### 49.1. Investigation Order to Avoid Tuning the Wrong Layer

1. Check **identity and scope**: source SHA, artifact digest, scanner version, ruleset, route inventory.
2. Check **scan health**: process exit, report integrity, query/errors/queue, auth preflight.
3. Check **actual traffic**: requests started/completed, RPS, in-flight, retry counts.
4. Check **target health**: app p95, DB/worker pools, rate limits, error types.
5. Check **runner resources**: CPU/RAM/disk I/O and CI job co-location.
6. Tune **one parameter at a time**, repeat pilot within quota, compare against equivalent baseline.
7. Record **disposition/owner/next action** if evidence remains incomplete.

**Never crank concurrency higher to "force" a failure to reproduce** once overload signs appear. Without trustworthy telemetry or controlled side effects, pause tuning and establish safety prerequisites first.

## 50. Checklist Before Changing Thread Counts or Adding Scanners

### 50.1. Scope and Application Capacity

- [ ] Target origin, environment, and deployment artifact digest approved.
- [ ] Test data, accounts, and assets are synthetic/authorized.
- [ ] Mandatory routes/methods/roles/states list defined.
- [ ] **Global in-flight request budget** established across all scanners/runners.
- [ ] **Request starts/second** capped alongside the in-flight limit.
- [ ] Per-route/per-account/per-tenant limits added where needed.
- [ ] Side-effecting, login, token-rotation, email/payment endpoints isolated.
- [ ] Global request quota includes **retries, auth requests, and spider requests**.
- [ ] Max overall duration, timeouts, and shutdown/cleanup policies defined.
- [ ] Background load and headroom for peer users/services factored in.
- [ ] Target p95/p99, status codes, `429/5xx`, and health checks monitored.
- [ ] App/DB/connection-pool/queue metrics available, or experiments stay at baseline.
- [ ] Owner-approved stop conditions defined, beyond scanner completion alone.

### 50.2. Scanners and CI Runners

- [ ] Semantics of **Semgrep jobs**, **CodeQL threads/RAM**, build workers, and DAST concurrency separated.
- [ ] Scanner versions, query packs/rulesets, configs, and source SHA pinned before benchmarking.
- [ ] Verified Semgrep does not skip files/rules or time out at higher job counts.
- [ ] Verified CodeQL database extraction/modules/queries finish without OOM.
- [ ] Verified SonarQube Java build/bytecode/test reports cover full scope.
- [ ] SonarScanner upload completion not mistaken for server quality gate PASS.
- [ ] ZAP passive queue drained before drawing conclusions.
- [ ] ZAP Baseline spider traffic counted in the request budget.
- [ ] ZAP/Burp active scanner settings verified for exact edition/version.
- [ ] Never assume extra scanner CPU boosts DAST HTTP coverage.
- [ ] CI job fan-out constrained against global target quotas.
- [ ] Distributed jobs enforce atomic lease/rate-limiter coordination.
- [ ] Coordinator failure fails closed rather than breaching rate/in-flight caps.
- [ ] Runner CPU, RAM, disk, cgroup quotas, and OOM events monitored.

### 50.3. Measurement, Accuracy, and Security

- [ ] Baselines, target builds, and route sets held equivalent across runs.
- [ ] Actual throughput measured, not just configured worker counts.
- [ ] **Mean latency** used in Little's Law; p95 never treated as an exact identity.
- [ ] p95/p99 reported alongside sample sizes and error rates.
- [ ] Expected negative-test 4xx separated from overload/auth failures.
- [ ] `429/Retry-After` respected; never bypassed via extra accounts/IPs.
- [ ] Retries use backoff/jitter, quotas, and deadlines; never retry endlessly.
- [ ] State-changing requests never auto-retried without verified idempotency.
- [ ] Auth/session positive controls PASS for every required role.
- [ ] Route/method/tenant/state coverage preserved against timeouts/throttling.
- [ ] SAST file/module/query coverage never trimmed to hit runtime targets.
- [ ] HTTP response markers/classes confirm expected route and actor.
- [ ] Rate-limited login pages never counted as tested APIs.
- [ ] DAST and SAST reports record source SHA/artifact digest for correlation.
- [ ] Tool errors, incomplete scans, and missing reports return **BLOCKED/NOT_ASSESSED**, never PASS.
- [ ] Scanner reports and telemetry stored with hashes/retention/access controls.
- [ ] No tokens, session cookies, or PII written into shared artifacts.
- [ ] Quota/gate exceptions/overrides carry reviewers, owners, and expiries.

### 50.4. After Selecting Concurrency

- [ ] Configuration verified on **at least one equivalent retest** or per policy.
- [ ] Selected level balances time, coverage, and health rather than maxing throughput alone.
- [ ] Hard caps and stop conditions committed to controlled CI policy.
- [ ] Re-evaluation scheduled when scaling, DB pools, API routes, or scanner versions change.
- [ ] Clear lease/quota ownership and escalation paths when teams share staging.
- [ ] Results recorded in scan manifest; hypothetical numbers never cited as real benchmarks.
- [ ] Security quality gates still enforce Semgrep/CodeQL and DAST/API tests in declared scope.

## 51. Summary

**Tuning concurrency based on application and scanner capacity** requires separating **in-flight work**, **request start rate**, **completion throughput**, **latency**, and **independent CI jobs**. For **SAST**, Semgrep/CodeQL are bounded mainly by **CPU, RAM, database/builds, and query completeness**; for **DAST**, ZAP/Burp or API harnesses directly raise **HTTP load, consume auth/session quotas, and risk application side effects**. Optimal concurrency therefore emerges from **shared budgets, controlled experiments, and measured evidence**, never one universal default across tools.

A sound workflow starts with **explicit source/artifact identity and scope**, establishes **rate caps + in-flight caps + bounded queues**, benchmarks a low baseline, ramps stepwise only while metrics stay healthy, and cuts/halts on **`429`, `5xx`, p95/p99 degradation, DB pressure, or auth drift**. Multiple CI jobs targeting one staging environment require **global lease/rate coordination**; per-job caps alone fail to protect shared infrastructure. Little's Law clarifies average relationships among throughput, latency, and concurrency, yet **cannot predict saturation limits or replace real telemetry**.

In **DEVSECOPS_SAST_DAST**, operational optimization succeeds only when **Semgrep/CodeQL scan all required files/queries**, **ZAP/Burp cover all authorized routes/actors/states**, reports finish processing, and security gates cleanly distinguish **PASS, FAIL, NEEDS_REVIEW, and BLOCKED/NOT_ASSESSED**. **Speed must never come at the expense of coverage, finding accuracy, or target application stability.**
