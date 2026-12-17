# Setting Rate Limits, Concurrency Caps, and Resource Budgets

## Lesson Objectives

A security scan can uncover vulnerabilities, yet it can also slow down the testing environment, exhaust resources, lock out accounts, or generate unwanted data. Therefore, before running **SAST** (Static Application Security Testing) and **DAST** (Dynamic Application Security Testing), the DevSecOps team must define the request rate, concurrency level, and total resource budget the scan is permitted to consume.

This lesson belongs to the **Safe Testing Environments** topic of the **DEVSECOPS_SAST_DAST** module. After this lesson, you will be able to:

- Distinguish requests-per-second caps, concurrent request caps, duration, CPU, RAM, disk, and total request budgets.
- Calculate a controlled DAST scan budget based on environment capacity, latency, and background traffic.
- Bound resource usage when running SAST with Semgrep or CodeQL in CI/CD.
- Configure monitoring, throttling, and stop rules when the target application shows signs of overload.
- Analyze scenarios where multiple scanners share one environment and choose an appropriate resource allocation strategy.

## 1. Why Must Security Testing Have a Budget?

SAST and DAST generate load in fundamentally different ways:

| Technique | Primary Load Source | Components Potentially Impacted |
| --- | --- | --- |
| **SAST with Semgrep** | Analyzing many files, applying many rules, running parallel workers | CI runner CPU, RAM, I/O, disk, and execution time |
| **SAST with CodeQL** | Building analysis databases, running dataflow queries, storing intermediates | Runner CPU, RAM, I/O, disk capacity, and runner limits |
| **DAST with OWASP ZAP** | Crawling, sending HTTP requests, fuzzing parameters and payloads | Web servers, API gateways, WAFs, databases, caches, queues, third-party services |

SAST generally sends no HTTP traffic to the target app, yet it can starve runner resources and delay build, test, or deploy jobs. DAST sends live traffic to a running application; those requests can write data, trigger background tasks, or incur service charges.

For example, an active scan against a search endpoint may send thousands of parameter combinations. If that endpoint executes complex database queries, even a handful of concurrent requests can impose far heavier load than the same request count against a static page.

**The goal of limits is not to make the scanner finish as fast as possible**, but to sustain sufficiently deep testing within approved bounds while keeping the target system, test users, and pipeline stable.

## 2. Three Types of Limits to Distinguish

### 2.1. Rate Limit

**Request rate** measures how many HTTP requests are initiated over an interval, typically in **RPS (requests per second)** or requests per minute.

- 2 RPS means an average maximum of two requests generated per second under the configured policy.
- **Per-host** limits protect a specific origin.
- **Campaign-wide** limits cap combined traffic across multiple scanners, runners, or sessions.
- **Per-account or per-route** limits protect sensitive functions such as login, notifications, search, or order creation.

A 2 RPS average can still allow clusters of requests at once if the throttling algorithm permits bursts. Define a **maximum burst size** instead of specifying an average rate alone.

### 2.2. Concurrency Limit

**Concurrency** is the number of tasks or requests executing simultaneously. In DAST, this typically means **in-flight requests awaiting responses**; in SAST, it means parallel analysis workers/processes.

If rate is capped at 2 RPS yet each request takes 10 seconds to complete, an un-capped concurrency scanner can pile up dozens of open connections. Conversely, capping concurrency at two in-flight requests can still generate high RPS if the server responds in milliseconds.

Thus, **rate limits and concurrency limits are distinct guardrails**; use both together.

### 2.3. Resource Budget

A budget sets maximum consumption for **a single scan or entire engagement**, spanning one or more metrics:

| Budget Item | Example Unit | Applies To |
| --- | --- | --- |
| Total requests | requests/run | DAST, capping total interaction volume |
| Scan duration | minutes, hours | Both SAST and DAST |
| CPU | vCPU, CPU-seconds | SAST, DAST scanner, target environment |
| RAM | MiB, GiB | SAST, scanner, and application |
| Disk and artifacts | GiB, retention days | CodeQL databases, ZAP reports, logs, and caches |
| Network traffic | MiB/GiB, bandwidth | DAST, proxies, API gateways |
| Retries | retries/request, retries/job | DAST and scanner connections |
| Business resources | test emails, created rows, background jobs, fake orders | Write-capable DAST |
| Cloud cost | approved spend or quota | Environments using metered resources |

Duration limits do not replace request caps: a scanner can impose severe load within a single minute. Conversely, a 500-request cap does not stop a hanging request from tying up workers or exhausting memory. Account for **instantaneous rate, concurrency, and total consumption**.

## 3. Building a Verifiable DAST Budget

### 3.1. Measure Baseline State Before Scanning

Before picking an RPS figure, understand how the environment currently behaves:

1. Confirm this is staging, test, or an owner-approved target; prefer synthetic data and test tenants.
2. Collect baseline traffic, p50/p95 latency, HTTP 5xx rate, HTTP 429 rate, CPU/RAM, DB connections, and queue depth.
3. Identify schedules for batch jobs, syncs, backups, deployments, or other load tests to avoid overlap.
4. Classify endpoints by cost: static content, DB queries, auth, writes, uploads, or external calls.
5. Agree with the environment owner on acceptable incremental load. Never deduce “50% free CPU” means you can add 50% more traffic.

In production, requirements are far stricter: what is permitted, who is on call, stop authority, and max acceptable impact. All thresholds in this lesson are **illustrative learning examples**, not universal safe defaults.

### 3.2. Calculating a Preliminary Budget

Let:

- **R**: average rate limit, requests/second.
- **T**: maximum scan duration, seconds.
- **N**: total requests allowed across the scan.
- **C**: maximum concurrent requests.
- **L**: average processing latency per request, seconds.

When issuing requests continuously at a steady rate, requests allowed by rate and duration are bounded by:

\[
N_{rate} \le R \times T
\]

The effective budget should also enforce the overall cap:

\[
N_{effective} = \min(N_{max},\ R\times T)
\]

If the rate limiter allows an initial burst, account for or manage burst capacity separately per token-bucket semantics; never treat the equation above as an absolute guarantee without a global request counter.

By Little’s Law, in a relatively stable system, average in-flight requests approximate **throughput multiplied by average response time**:

\[
C_{avg} \approx R_{actual}\times L_{avg}
\]

This relationship is an **estimation tool**, not a hard ceiling guarantee. Latency spikes, retries, timeouts, and slow requests can cause concurrency to surge suddenly. Always enforce **max C** directly.

**Example:** Operations approves an incremental DAST run of at most **2 RPS** against staging for **15 minutes**, capped at **2 concurrent requests** and **600 total requests**. Based on rate and time alone, 2 × 900 = 1,800 requests; however, because of the total budget cap, the job must stop upon reaching **600 requests**, even with time left. It must also stop when 15 minutes elapse or another safety condition triggers, whichever comes first.

### 3.3. Enforcing Multi-Level Limits

A practical configuration enforces independent layers:

| Level | Example | Reason |
| --- | --- | --- |
| Campaign-wide | Max 2 requests/sec across all runners | Prevent multiple jobs from compounding load |
| Per-origin | Max 2 requests/sec to staging API | Protect a single service |
| Per-sensitive-route | Max 1 request every 10 seconds to login endpoint | Prevent account lockouts and auth cost spikes |
| Per-scan-session | Max 600 requests and 15 minutes | Ensure finite budget |
| In-flight | Max 2 pending requests | Stop connection buildup when server slows |
| Per-retry | Max 1 retry per safe request | Prevent turning errors into request storms |

If three runners each limit themselves to 2 RPS without a shared coordinator, combined traffic can hit 6 RPS. **A per-job limit is not a campaign-wide limit.** Use a shared queue, distributed rate limiter, or serialize jobs when no centralized throttler exists.

## 4. Rate Pacing, Bursts, and Timeouts

### 4.1. Fixed Pacing and Token Bucket

Two common approaches:

- **Fixed pacing:** spaces out request start times. For example, 2 RPS enforces at least 500 ms between request dispatches from a single sender.
- **Token bucket:** tokens refill at rate R; each request consumes one token. Bucket capacity sets burst size. For example, R = 2 tokens/sec and capacity = 2 allows two requests immediately back-to-back once full, unlike strict 500 ms pacing.

Avoid large bursts on sensitive endpoints. For expensive APIs, steady pacing and low concurrency are safer than bursty traffic with the same average rate.

### 4.2. Semaphore for Concurrent Requests

The rate limiter controls **when requests may start**; a semaphore controls **how many run simultaneously**. A scan dispatches a request only when both allow it, while staying under total request and time budgets.

~~~text
before sending a request:
  if duration or request budget exhausted: stop
  if host/route out of scope: skip
  acquire token from campaign-wide rate limiter
  acquire token from host/route rate limiter
  acquire slot from concurrency semaphore
  increment total request counter before sending
  send request with configured timeout
  record response, status code, and latency
  release semaphore slot in finally block
  if safety stop condition triggered: halt campaign
~~~

This is **pseudocode**, not direct ZAP configuration. Your tool or CI/CD orchestrator must implement equivalent controls. Across distributed workers, request counters and limiters must be synchronized so independent per-worker counters do not overshoot global caps.

### 4.3. Timeouts and Retries

Every request needs appropriate **connect** and **read/response timeouts**. Timeouts must accommodate normal latency while remaining finite so jobs cannot hang indefinitely.

On HTTP **429 Too Many Requests**, throttle down and honor valid `Retry-After` headers. On **503 Service Unavailable**, timeouts, or latency spikes, do not automatically retry immediately.

Safe retry rules:

- Retry sparingly, with backoff and jitter only when justified.
- Auto-retry strictly **idempotent** operations, or when duplicate execution is provably prevented.
- Count every retry against the total request budget.
- Never allow infinite retries or raise concurrency to “make up” for a slow server.
- On repeated 429/5xx responses or anomalies, slow down or stop per approved safety rules.

In particular, retrying order-creation or mail-sending POSTs can create duplicates if idempotency keys are absent. For DAST, prefer synthetic data and non-impactful behavior.

## 5. Setting Throttling and Stop Conditions

**Rate limits are proactive; stop conditions are the safety net when real load exceeds expectations.** Look beyond whether the scanner exited cleanly—monitor both target application and infrastructure health.

### Illustrative Staging Threshold Set

The thresholds below are **illustrative examples that the environment owner must tune** after measuring baseline:

| Signal | Example Alert Level | Action |
| --- | --- | --- |
| HTTP 5xx rate vs. baseline | +3 percentage points above baseline for 60s | Reduce RPS and assess; stop if sustained |
| p95 latency | Exceeds 2× baseline for 60s | Throttle down, inspect DB and dependencies |
| App or DB CPU | Sustained above 85% for 2 minutes | Pause or stop per runbook |
| Repeated HTTP 429 | Persists after throttling down | Pause, review quota policy and Retry-After |
| Growing unprocessed queue | Exceeds owner-defined operational threshold | Stop scan traffic generating background work |
| Business error or unexpected data mutation | Real transaction, account lockout, data deletion | **Stop immediately** and escalate per incident process |
| Exhausted N, T, or storage budget | Reaches approved limit | End job, save incomplete scan status |

Monitoring should compare metrics against **immediate pre-scan baseline**, accounting for normal variance over time. A single slow request need not indicate overload, whereas severe events like data loss or out-of-scope access mandate an immediate stop.

~~~mermaid
flowchart TD
    A["Verify scope, authorization, and budget"] --> B["Measure baseline, enable monitoring"]
    B --> C["Start scan at low rate"]
    C --> D["Observe RPS, concurrency, latency, errors, CPU/RAM"]
    D --> E{"Scope breach, data impact, or severe incident?"}
    E -->|Yes| F["Stop immediately, save evidence, notify owner"]
    E -->|No| G{"Load thresholds or repeated 429/5xx exceeded?"}
    G -->|Yes| H["Throttle down or pause"]
    H --> I{"Recovered and cleared to resume?"}
    I -->|No| F
    I -->|Yes| D
    G -->|No| J{"Time or request budget reached?"}
    J -->|No| D
    J -->|Yes| K["Controlled stop and export report"]
~~~

When a scan halts due to hitting limits or an incident, mark results **incomplete coverage** if intended scope was not finished. Never display “no vulnerabilities” just because a scan stopped early.

## 6. Managing SAST Budgets on CI/CD Runners

SAST consumes no target-app RPS, yet it can degrade pipeline responsiveness and co-located jobs if it exhausts CPU, RAM, or I/O. SAST settings must fit **runner capacity**, codebase size, and analysis depth.

### 6.1. Runner-Level Limits

- Specify **vCPU** and **GiB RAM** allocations per job; enforce container/runner quotas where supported.
- Set job timeouts and cap log/artifact sizes.
- Avoid scheduling multiple heavy SAST jobs simultaneously on the same runner alongside heavy builds and tests.
- Allocate adequate disk space for CodeQL databases, caches, temp files, and reports; monitor disk exhaustion.
- Track **OOM (out-of-memory)** kills, timeouts, and incomplete databases; distinguish “scanner errored” from “zero findings.”

A 4-vCPU runner cannot necessarily run four concurrent CodeQL jobs each using four threads efficiently. Thread oversubscription triggers CPU contention, memory pressure, and sharply higher runtimes.

### 6.2. Tuning Semgrep and CodeQL

| Tool | Tuning Controls | Verification Needed |
| --- | --- | --- |
| **Semgrep** | Parallel worker/job count; file scope and rulesets; per-file/memory timeouts per version | Peak CPU/RAM, scan duration, files or rules skipped due to timeout |
| **CodeQL** | Thread count, RAM limit, database disk usage, build/extraction time | Did DB build finish, did all queries complete, is SARIF complete? |
| **CI runner** | Concurrent jobs allowed, CPU/RAM quotas, timeout, artifact retention | No unrelated jobs starved; reports not truncated by resource limits |

Illustrative SAST commands explicitly bounding resources:

~~~bash
# Semgrep scan using internal rules stored in the repository.
# Verify flags against the installed CLI version.
semgrep scan --config .semgrep/rules --jobs 2 src/

# Analyze an existing CodeQL database with thread and RAM caps.
# Replace DB_PATH, QUERY_SUITE, and output path with real values.
codeql database analyze DB_PATH QUERY_SUITE \
  --threads=2 --ram=4096 \
  --format=sarif-latest --output=codeql-results.sarif
~~~

Check these illustrative flags against your installed Semgrep/CodeQL versions and project build setup. The CodeQL command covers **analyze** only; **database create** and code extraction need their own budgets too.

Note: increasing worker counts sometimes increases RAM usage faster than it improves speed. Start with conservative limits, measure actual runtime and resource usage, and tune based on evidence.

### 6.3. Separating Fast and Full Checks

| Job Tier | Appropriate Cadence | Budget Strategy |
| --- | --- | --- |
| PR SAST | Every PR or code change | Prioritize fast feedback; essential rules, capped workers, tight timeout |
| Full-repo SAST | Post-merge or scheduled | Runner with sufficient RAM/disk, longer timeout, avoid heavy job overlap |
| Deep CodeQL analysis | Per project policy and codebase size | Dedicated slot ensuring database build and queries finish |
| Staging DAST | Post-deploy / approved test window | Request, concurrency, and duration caps plus app monitoring |

Never drop mandatory rules just to save time, and never treat a timed-out job as passing security checks. If a job stops early, explicitly report the scope and skipped checks.

## 7. Managing Load When Using OWASP ZAP

ZAP encompasses multiple activities: **spider/crawl** discovers paths and generates requests; **active scan** sends probing payloads; **passive scan** inspects HTTP messages passing through ZAP without injecting active payloads. Consequently, a workflow labeled “passive” still generates load if paired with a spider.

When running ZAP, check and configure:

1. **Targets and context:** only approved URLs, methods, accounts, and environments. Prevent crawlers from blindly following external redirects.
2. **Threads, connections, or concurrent requests:** cap per host and per scan profile; verify available flags in your ZAP version.
3. **Delays and send rate:** configure pacing delays or place an approved proxy/coordinator if exact RPS enforcement is needed.
4. **Max duration for spider/active scan and individual rules:** prevent runaway scans on slow endpoints.
5. **Rule selection:** reduce or disable high-impact rules in restricted environments; enable only with explicit approval.
6. **External monitoring:** watch application, gateway, and DB metrics to pause/stop on overload.

**Do not assume thread count equals RPS.** Setting host threads caps only that component’s concurrency; actual RPS depends on latency and any other request-generating components. To guarantee a system-wide RPS ceiling, measure actual request rates and throttle at the traffic source—especially when multiple jobs run.

### Illustrative Policy Manifest for a DAST Run

This is an **illustrative operational schema**, not YAML natively read by ZAP/Semgrep/CodeQL. CI/CD or an orchestrator must translate these values into concrete flags and monitoring rules.

~~~yaml
scan_plan:
  application: shop-api
  environment: isolated-staging
  approved_host: staging-api.example.internal
  owner: shop-platform
  approval_reference: SEC-DAST-042

  rate_limits:
    campaign_rps: 2
    per_host_rps: 2
    burst_requests: 2
    sensitive_route_rps: 0.1

  concurrency:
    campaign_max_in_flight: 2
    per_host_max_in_flight: 2
    parallel_active_scans: 1

  budgets:
    max_total_requests: 600
    max_duration_minutes: 15
    max_retry_per_safe_request: 1
    test_accounts: 2
    max_created_test_records: 20

  stop_policy:
    stop_at_budget: true
    stop_on_unapproved_target: true
    stop_on_real_transaction: true
    reduce_rate_on_repeated_429: true
    stop_on_sustained_error_or_latency_regression: true

  observability:
    metrics: [requests_per_second, in_flight_requests, http_429,
              http_5xx, latency_p95, cpu, memory, db_connections]
    on_call: staging-service-owner
~~~

This manifest does not cover every aspect of safe scanning—such as run windows, state-mutating endpoints, and provider permissions. Pair it with the project’s scope approval, test accounts, and emergency stop runbook.

## 8. Allocating Budgets Across Concurrent Jobs

### Problem 1 — Two DAST Jobs Scanning Staging Together

The staging owner approved **3 RPS total**, while two independent pipelines each plan to run ZAP at 2 RPS. Running concurrently, they can generate 4 RPS, breaching approval.

At least two solutions exist:

- **Serialize** both jobs using a shared lock group. Job B starts only after Job A finishes or stops. Simple and easy to audit.
- **Share a global throttler** enforcing the 3 RPS ceiling and shared in-flight cap; each job gets a smaller quota while avoiding combined bursts.

Merely lowering each job to 1.5 RPS without burst control can still cause spikes. Without a shared limiter, serialize jobs or set conservative caps with tight monitoring.

### Problem 2 — Multiple SAST Jobs on a 4-vCPU Runner

A runner has 4 vCPUs and 8 GiB RAM. The pipeline schedules simultaneously:

- CodeQL using two threads and requesting a 4 GiB RAM limit.
- Semgrep using two workers.
- Application build/test also needing CPU and RAM.

Combined demand can exceed runner capacity once build, caches, OS processes, and peak spikes are counted. Prefer separating runners, queuing heavy analysis jobs, or staggering schedules. Never assume 8 GiB is 100% free or equate thread count to vCPUs as a guarantee of memory safety.

### Problem 3 — API Responds Abnormally Slowly

The scanner uses R = 2 RPS, C = 2. Endpoint latency jumps from 300 ms to 8 seconds due to a slow database. Even without exceeding C = 2, effective throughput drops sharply; requests queue up, timeouts occur, and the scanner may retry.

Increasing connections to maintain 2 RPS will pile more load onto a struggling server. The right response is **keep C capped, throttle down or pause**, record metrics, and investigate. Never push through to finish a request budget at all costs.

## 9. Designing Enforcement Gates in CI/CD

In CI/CD, resource limits only work when enforced automatically with transparent reporting.

~~~mermaid
flowchart LR
    PR["PR or scheduled run"] --> POLICY["Read scope and budget policy"]
    POLICY --> SLOT{"Runner / staging slot free?"}
    SLOT -->|No| QUEUE["Queue job"]
    QUEUE --> SLOT
    SLOT -->|Yes| SCAN["Run scanner with quota"]
    SCAN --> MONITOR["Monitor budget and health"]
    MONITOR --> DECISION{"Overload / over budget / timeout?"}
    DECISION -->|Yes| STOP["Stop, mark incomplete if lacking coverage"]
    DECISION -->|No| FINISH["Export findings + coverage + metrics"]
    STOP --> REPORT["Notify owner, log reason"]
    FINISH --> GATE["Evaluate security policy"]
~~~

A pipeline should include:

1. **Preflight:** verify authorized assets and environment, scan source, time window, rulesets, test accounts, and limits.
2. **Concurrency control:** lock resources per staging/cluster/runner so pipelines never exceed aggregate quotas.
3. **Scanner limits:** enforce threads, duration, request caps, and timeouts in the tool or orchestrator.
4. **Observability:** collect RPS, in-flight count, latency, 429/5xx, CPU/RAM, request count, and generated records.
5. **Stop conditions:** halt when budgets expire, scope is breached, health degrades, or unauthorized data impact occurs.
6. **Honest reporting:** distinguish *completed*, *stopped by budget*, *environment unhealthy*, *scanner failed*, and *findings detected*.

A DAST job finishing with 0 findings while covering only 15% of critical endpoints must be reported as **low coverage**. An OOM-killed SAST job must be reported as **scan incomplete**, never “pass.”

### Metrics to Store Alongside Reports

| Metric | Question It Answers |
| --- | --- |
| Actual total requests and per host/route | How much budget did the scanner consume? |
| Peak and average RPS | Were rate or burst limits exceeded? |
| Peak in-flight requests | Were concurrency limits exceeded? |
| Total retries, 429s, 5xxs, and timeouts | Did the system begin throttling or failing? |
| p95 latency before/during/after scan | Did scanning impact performance? |
| Runner and service CPU/RAM/disk | Did resource contention or OOM occur? |
| Duration and termination reason | Did the job finish, hit budget, or get stopped? |
| Actual URLs/files analyzed | What was real coverage vs. intended scope? |

Most target-environment metrics must come from independent monitoring; scanners cannot directly measure database CPU or internal queues. Redact cookies, tokens, and personal data from logs and reports.

## 10. Phased Rollout Guide for Scan Budgets

Use a gradual ramp-up once testing permissions and scope are confirmed:

**Phase A — Small pilot scan:** pick a few non-mutating endpoints, one test account, and low RPS/concurrency. Measure actual traffic, service health, timeouts, and unintended effects.

**Phase B — Planned scan:** expand coverage within approved scope and budget; increase modestly per step and observe long enough to catch background jobs and DB impact. Never raise rates solely because CPU looks low at a single instant.

**Phase C — Controlled deep scan:** run only with owner approval, adequate resources, and active monitoring; apply dedicated rules for expensive or side-effect endpoints.

**Phase D — Re-evaluation:** reconcile request counts, duration, system health, coverage, and findings. Re-evaluate budgets whenever adding endpoints, changing architecture, switching providers, or adding jobs.

Phased ramp-up does not authorize unlimited scaling. **Maximum budgets remain hard limits** changeable only via formal policy approval.

## 11. Practice Exercises with Solutions

Suppose a team has staging for an ordering system. The owner authorizes one ZAP active scan for **10 minutes**, max **1 RPS**, **2 concurrent requests**, **300 total requests**, and at most **one active scan job** at a time. Meanwhile, the SAST runner has 4 vCPUs and 8 GiB RAM; PR checks need fast feedback, while deep CodeQL analysis runs on a schedule.

**Question 1:** Calculate maximum requests if the scanner tries to sustain 1 RPS for 10 minutes. Which limit actually binds?

**Answer:** By rate and duration: 1 × 600 = 600 requests. However, the total budget is 300 requests, so the scanner must stop at **300 requests**, even before 10 minutes finish. If another quota or health signal trips first, stop earlier.

**Question 2:** Why is capping concurrent requests at two insufficient to guarantee at most 1 RPS?

**Answer:** With an API responding in 100 ms, two in-flight requests finish rapidly and get replaced continuously, exceeding 1 RPS. An independent rate limiter is required to pace request starts.

**Question 3:** Two staging pipelines start active scans simultaneously—which limits are violated, and how do you fix it?

**Answer:** Violates the one-active-scan cap and risks breaching campaign-wide RPS, concurrency, and total request limits. Enforce a serialization lock or centralized scheduler; individual jobs cannot enforce global quotas independently.

**Question 4:** CodeQL runs out of RAM and hits the CI timeout mid-analysis. Can this pass because zero vulnerabilities were reported?

**Answer:** No. The job did not finish, so mark **scan incomplete**, record the RAM/timeout cause, and move to an adequately sized runner or schedule. Never infer safety from an aborted analysis.

**Question 5:** ZAP encounters frequent HTTP 429s after test login. Should you add more workers to finish faster?

**Answer:** No. Throttle down, inspect `Retry-After`, limit or stop retries, verify per-account/endpoint quotas, and confirm no account lockouts occurred. Adding workers amplifies the problem.

## 12. Pre-Scan Checklist

- [ ] Environment, targets, accounts, and test types approved by authorized owners.
- [ ] Baseline traffic, latency, error rates, and resource state captured prior to scanning.
- [ ] **Campaign-wide** and per-host/route RPS caps defined; bursts bounded.
- [ ] Concurrency, duration, total request, retry, and business-resource limits set.
- [ ] SAST CPU/RAM/disk/timeout and concurrent jobs matched to runner capacity.
- [ ] DAST profile, request timeouts, and zero-real-data rules configured.
- [ ] Stop mechanism, on-call monitor, alert thresholds, and incident runbook in place.
- [ ] Multiple scanners cannot aggregate past approved ceilings.
- [ ] Mechanisms exist to store consumed budget metrics and real coverage with results.
- [ ] Stopped, failed, or under-covered jobs report clearly without masquerading as passes.

## Key Takeaways

**Rate limits** control dispatch pacing; **concurrency limits** cap parallel execution; **resource budgets** bound total consumption. All three must align with approved scope, health monitoring, and explicit stop conditions. For Semgrep and CodeQL, budget runner CPU, RAM, disk, and time; for ZAP, budget requests, concurrency, app impact, and test data. Trustworthy security results always include evidence that scanning completed **within safe limits and known coverage**.
