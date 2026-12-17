# Tuning Timeouts, Retries, Concurrency, and Request Rate

## Learning Objectives

After completing this lesson, you will be able to:

- Explain the differences among **timeout**, **retry**, **concurrency** (in-flight requests), and **rate limit** (request initiation rate) in DAST configuration.
- Select timeout thresholds based on measured latency, endpoint characteristics, network scope, and test environment limits.
- Determine when retries are permissible; apply **exponential backoff**, jitter, retry caps, and **Retry-After** handling without accidentally replaying side-effecting operations.
- Throttle traffic by host, endpoint, role, account, and environment, distinguishing initiation rate from concurrent pending requests.
- Configure, monitor, and tune **OWASP ZAP** runs conceptually; accurately interpret 429, 408, 502/503/504 responses and lost sessions.
- Integrate operational parameters into **CI/CD** alongside coverage evidence, tuning rationale, and safe stop criteria.

## 1. Why Are Rate and Timeout Configurations a Security Issue?

Within the **DEVSECOPS_SAST_DAST** module, DAST (Dynamic Application Security Testing) inspects a **running** application over HTTP(S), unlike SAST (Static Application Security Testing) such as Semgrep and CodeQL, which analyze source code or data flows. DAST can only assert behaviors genuinely observed under **specific environment, role, and load conditions**.

A scanner can generate thousands of requests across crawling, OpenAPI imports, and active probes. If configured too aggressively, it can:

- Exhaust services, connection pools, databases, queues, or staging infrastructure.
- Trigger **429 Too Many Requests** protections, WAF blocks, or account lockouts.
- Cause tokens to expire, requests to queue excessively, or scans to run under stale sessions.
- Produce noisy failures: overload-induced 502/503/504s mistaken for normal-load application defects.
- Miss routes because requests timed out before responses arrived or phases terminated prematurely.

Conversely, overly long timeouts paired with excessive retries can drag jobs out uncontrollably, amplify load, and delay or fail CI feedback.

**The right goal is not sending the maximum number of requests.** The goal is gathering **trustworthy test evidence** within the authorized scope at an agreed impact level, while knowing exactly which cases timed out, were throttled, lost sessions, or stayed incomplete.

### 1.1. Four tuning knobs, four different questions

| Parameter | Question it answers | Example | What it **does NOT** solve by itself |
|---|---|---|---|
| Timeout | How long to wait before treating a step/response as incomplete? | Wait at most 15 seconds for response | Does not cap concurrent requests |
| Retry | Should a failed operation be re-sent, when, and how many times? | Retry a GET at most once after a transient error | Does not make a POST safe to replay |
| Concurrency | How many requests may be **in flight at once**? | At most 3 in-flight requests to staging host | Does not guarantee at most 3 requests/second |
| Rate | How many requests may be **initiated per time window**? | At most 2 requests/second | Does not cap queued in-flight requests if responses stall |

Configure all four under a **shared budget**. Retries are new requests and **must consume rate quota**; token refreshes, session verification calls, and spider requests must also count when sharing system limits.

## 2. Distinguishing Timeout Types

A request involves more than a single timer. Across HTTP clients and DAST tools, timeout settings govern specific phases; exact parameter names depend on tool version and components.

### 2.1. Timing phases inside a request

~~~mermaid
flowchart LR
    A[Wait for concurrency / rate slot] --> B[TCP and TLS handshake]
    B --> C[Send HTTP request]
    C --> D[Wait for first response byte]
    D --> E[Read full response]
    E --> F[Analyze result]
~~~

| Timeout type | Phase constrained | Symptom when exceeded |
|---|---|---|
| Connection timeout | Establishing connection to target, per HTTP client | Cannot connect; no application response received |
| TLS/handshake timeout | Completing TLS handshake, if configured separately | Connection fails before valid TLS session forms |
| Read/socket idle timeout | Waiting for the next data chunk on a socket | Response stream stalls too long |
| Response/request deadline | Total HTTP operation as defined by the client | Request canceled after exceeding total budget |
| Queue/acquisition timeout | Waiting for a connection or worker pool slot | Delayed before request even leaves the client |
| Scan/job timeout | Entire spider, active scan, or pipeline phase | Job stops with remaining cases unfinished |

**Read your exact tool's definitions.** Some clients define timeout per socket read rather than total response duration; others define an overall deadline including TCP and TLS. Never map every row above onto a single ZAP field without verifying.

### 2.2. Scanner timeouts differ from server timeouts

A request can fail at multiple layers:

~~~text
DAST client -> reverse proxy -> gateway -> application -> database
   [15 s]         [20 s]       [30 s]       [10 s]
~~~

The numbers above are **examples only**. If the scanner waits 15 seconds while the app takes 18 seconds, the scanner reports a client timeout even though the app is still working. If the gateway expires and returns **504 Gateway Timeout**, the scanner receives an HTTP 504 response—not necessarily an HTTP client timeout exception.

An **HTTP 408 Request Timeout** typically indicates the server waited too long to receive the client's request; it is not equivalent to the scanner waiting too long for a response. Distinguish **HTTP status codes** from **client-side connection/timeout errors**.

### 2.3. Beware intentionally slow endpoints

Exports, large reports, long polling, streaming, and async jobs have different latency profiles than CRUD APIs. For a job returning **202 Accepted** with a task ID, do not hold an HTTP request open indefinitely waiting for completion. Instead, test separately:

1. Submit the authorized job-creation request with synthetic data.
2. Verify the 202 response, job ID, and initial state.
3. Poll the status endpoint at **low frequency within a total cap** per contract.
4. Stop when the job completes, fails, or hits deadline; mark unfinished cases clearly.

Never apply a single blanket timeout to health checks, huge file downloads, WebSockets, and background jobs. WebSockets, SSE, and streaming require dedicated tests because long-lived connections are normal.

## 3. Choosing Timeouts from Observed Latency

### 3.1. Collect baseline metrics before scaling load

On **authorized staging**, run a safe set of GET/HEAD probes using the right roles and synthetic data. Record:

- Request count and success/error/timeout rates.
- Connection time, time-to-first-byte (if measurable), and total response time.
- Percentiles **p50/p95/p99** and observed maximum.
- Distributions grouped by endpoint type; avoid averaging 50 ms lookups with 15-second exports.
- Background load, health, CPU/DB usage if available, timestamps, and deployment build.

**p95 = 2 seconds** means 95% of responses in the **measured sample** finished within 2 seconds; it does not guarantee every future request finishes within 2 seconds. On small samples, p99 is especially noisy. Factor in CI networking, proxies, cold starts, background jobs, and load added by concurrent scan activity.

### 3.2. Example initial budget selection

Suppose a read-endpoint group measures:

| Metric on staging | Illustrative result |
|---|---:|
| Total response p50 | 0.45 seconds |
| p95 | 2.1 seconds |
| p99 | 5.8 seconds |
| Slowest request in sample | 7.2 seconds |
| Trial total request timeout | 12 seconds |
| Trial connection timeout | 3 seconds |

The last two values are **initial trial settings to validate**, not universal formulas. If an endpoint legitimately takes longer, CI networking lags, or constraints exist, tune with the service owner. When raising timeouts, retain an **overall job deadline** and retry cap to prevent runaway scans.

### 3.3. Fix the real bottleneck

| Symptom | Do NOT do immediately | Investigate first |
|---|---|---|
| p95 rises when raising concurrency | Increase timeout indefinitely | Lower concurrency/rate; inspect queues, DB pools, and system load |
| Frequent connection timeouts | Add dozens of retries | Check network, DNS, proxy, TLS, and connection limits |
| Gateway 504 on the same endpoint | Treat as client timeout bug | Compare gateway timeout, backend logs, and heavy work |
| Slow GET vs. async 202 job | Hold single request open for minutes | Switch to quota-bounded async/polling tests |
| Only a few endpoints are slow | Raise timeouts across all APIs | Group endpoints with tailored budgets |
| Timeouts spike after session changes | Simply raise wait time | Verify scanner isn't looping login/refresh or using wrong role |

**Measured latency must never justify exceeding impact boundaries.** If the environment shows overload, throttle down or halt and coordinate with the owner instead of raising timeouts and pushing more requests.

## 4. Retry Means Re-Executing, Not Just “Waiting Longer”

### 4.1. Retries can create side effects

Consider an order-creation endpoint:

~~~http
POST /api/orders HTTP/1.1
Host: app-staging.example.test
Content-Type: application/json

{"productId":"SKU-TEST","quantity":1}
~~~

Suppose the server created the order, then the connection dropped before the client read the response. If the scanner **auto-retries POST**, it may create a duplicate order. A timeout never proves the server did not process the request. Never auto-retry requests capable of creating, modifying, notifying, charging, or deleting data.

### 4.2. Safe, idempotent, and “retryable” are different concepts

| HTTP method | Typical semantic property | DAST retry decision |
|---|---|---|
| GET | Safe and idempotent by HTTP design | Limited retry acceptable when endpoint is truly read-only and in scope |
| HEAD | Safe and idempotent | Similar to GET, verify server behavior |
| OPTIONS | Safe and idempotent | Useful for contract checks; does not authorize probing all methods |
| PUT | Idempotent in HTTP semantics | **Do not auto-retry** if it mutates unplanned data or server compliance is uncertain |
| DELETE | Idempotent in HTTP semantics | Do not auto-retry in general scans; still performs real deletion |
| POST | Not guaranteed idempotent | Retry only if app supports idempotency and test scope explicitly allows |
| PATCH | Not generally guaranteed idempotent | Retry only after verifying exact semantics and deduplication |

**Idempotent does not mean side-effect free:** sending DELETE twice leaves the same end state, yet the first call already deleted the resource. Also remember apps can misimplement GET with mutating side effects. Therefore, classify **endpoints by actual behavior**, not HTTP verb alone, before allowing auto-retries.

### 4.3. Idempotency keys and duplicate-submission protection

Some mutating APIs support an **Idempotency-Key** or equivalent: the client supplies a fixed key for one logical operation, and the server caches the result to prevent duplicate execution within defined rules.

~~~http
POST /api/test-orders HTTP/1.1
Host: app-staging.example.test
Idempotency-Key: test-run-order-0001
Content-Type: application/json

{"productId":"SKU-TEST","quantity":1}
~~~

This only works when the server **genuinely supports and validates** idempotency keys; attaching an arbitrary header does not magically make POST safe. Retries must reuse the **exact same key for the same logical operation**, never generating fresh keys per retry. Even with keys, use synthetic data, caps, dedicated tests, and final state verification.

## 5. Classifying Errors Before Deciding to Retry

| Outcome | Possible cause | Recommended handling |
|---|---|---|
| Connection failed before sending request | DNS, TCP, TLS, network/route | Limited retry on safe probes; investigate config error |
| Timeout after sending request | Unclear whether server processed it | Never auto-retry side-effecting operations |
| 408 Request Timeout | Server timed out reading request, or intermediary policy | Check method, connectivity, and retry budget |
| 429 Too Many Requests | Rate limit/quota protecting service | Honor Retry-After if present, throttle down, avoid burst retries |
| 502 Bad Gateway | Gateway received invalid upstream response | Possibly transient; inspect backend, limit to safe retries |
| 503 Service Unavailable | Busy, maintenance, or unavailable | Honor Retry-After, lower load, or halt per policy |
| 504 Gateway Timeout | Upstream did not respond in time | Check latency; request may still be running downstream |
| 500 Internal Server Error | Unexplained application error | Do not retry by default; preserve evidence and check impact |
| 400/404/405/422 | Bad input, missing route, disallowed method, validation | Identical retry usually fails identically |
| 401 Unauthorized | Missing/expired/wrong token or auth policy | Check session, refresh via approved flow; never flood retries |
| 403 Forbidden | Insufficient privileges, CSRF, WAF/policy, or tenant | Never retry to “bypass” policy; verify role/CSRF |
| 409 Conflict | Business or resource state conflict | Inspect state; do not retry blindly |

On 429/503, **Retry-After** may be integer seconds or an HTTP-date. Parse the returned format accurately, account for clock skew on HTTP-dates, and wait within the approved budget. If the required wait exceeds the remaining scan deadline, mark the case **BLOCKED_THROTTLED** or incomplete instead of ignoring it and sending anyway.

### 5.1. Exponential backoff and jitter

For **retry-eligible** errors, wait intervals can grow exponentially:

~~~text
base_delay = 1 second
backoff_cap = 8 seconds
max_retries = 2   # at most 2 retries after the initial attempt

delay_before_retry_1 = min(8, 1 * 2^0) = 1 second
delay_before_retry_2 = min(8, 1 * 2^1) = 2 seconds
~~~

**Jitter** adds bounded randomness so workers do not retry in lockstep. Numbers above are illustrative. Real schedules must respect `Retry-After`, role/host limits, deadlines, and the approved test window; jitter must never allow retrying *before* a mandatory server wait directive.

Example formula for transient errors **without Retry-After**:

~~~text
delay = random_between(0, min(backoff_cap, base_delay * 2^attempt))
~~~

When the server specifies a wait boundary, guarantee the next request is **not sent before that timestamp**. If multiple concurrent requests hit 429 together, throttle down at the **shared orchestrator** rather than letting workers retry independently.

### 5.2. Retry budget

Suppose a scanner plans **100 base requests**. Allowing up to 2 retries per request could inflate traffic to **300 requests** in the worst case, sharply increasing load and scan duration.

Set all of:

- **Max retries per eligible request**: e.g., 1–2 attempts per policy.
- **Total retry budget**: max extra retries across the entire job or per host/role.
- **Total job deadline**: mark unfinished cases incomplete upon expiration.
- **Stop threshold**: breach of 429, 503, timeouts, or error signals forces slowdown/halt.
- **Rate accounting**: every retry still passes through the rate limiter.

If the retry budget runs out, record **INCONCLUSIVE / NOT_TESTED completely**, never converting it to PASS just because no findings appeared.

## 6. Concurrency: Requests Executing Simultaneously

**Concurrency = in-flight requests**, meaning started but not yet finished. In DAST clients, concurrency arises from global worker counts, per-host connection pools, separate spider/active-scan threads, or parallel CI runners.

Illustrative timeline:

~~~text
Staging host: max 3 in-flight requests waiting for responses

t=0s  Request A (2.0s)   [running]
      Request B (0.5s)   [running]
      Request C (1.0s)   [running]
      Request D          [waiting for slot]

t=0.5s Request B finishes -> D starts
~~~

Higher concurrency can improve throughput when the server waits on I/O, yet can also saturate application thread pools, DB connection pools, gateways, or storage. Response latency climbs under contention; raising concurrency then **raises errors without raising throughput**.

### 6.1. Estimating via throughput–latency relationship

In a steady-state system, a useful approximation is:

~~~text
average in-flight requests
    ~= average throughput (requests/second)
       * average time a request spends in the system (seconds)
~~~

For example, if responses average **1.2 seconds** and you target **2 requests/second**, average in-flight requests are roughly **2.4**. Starting with a cap of **3** is a reasonable trial, though it **does not guarantee** that throughput: endpoint latencies vary, and queuing or server limits can invalidate simple averages.

Never use this formula to justify ramping production load. Tune based on data from the **authorized environment** and service owner feedback.

### 6.2. Separating concurrency caps

| Cap scope | Benefit | Example consideration |
|---|---|---|
| Entire DAST job | Caps total scanner-generated load | Keep spider and active scan from overlapping freely |
| Per host/service | Prevents one slow host from starving workers | Separate caps for `app-staging` and `api-staging` |
| Per sensitive endpoint | Avoids concurrent heavy tasks | `/api/reports/export` or file uploads |
| Per account/session | Reduces session/token/CSRF race conditions | Prevent one worker from logging out a shared test user |
| Per operation class | Separates GETs from create/modify/delete | Keep active scan from firing concurrent POST bursts |
| Per environment | Stops parallel pipelines from piling onto one target | Multiple PR runs hitting shared staging simultaneously |

**Setting `concurrency=3` on one job does not mean staging only sees 3 requests at a time** if five CI jobs run in parallel. Coordinate or serialize runs against shared environments.

## 7. Rate Limit: Controlling Request Initiation Speed

Rate limits are usually expressed as **requests/second**, **requests/minute**, or quotas per user/token, endpoint, IP, or application. Distinguish limits **self-enforced by the scanner** from limits **enforced by the server**.

**Example:** with `concurrency=3` and average response time 0.1 seconds, refilling slots immediately yields ~30 requests/second; `concurrency=3` **never guarantees 2 requests/second**. You need an independent rate limiter.

### 7.1. Conceptual token bucket

A **token bucket** caps long-term rate while allowing small approved bursts:

~~~text
bucket_capacity = 2 requests
refill_rate = 2 tokens/second

Before each request:
  request 1 token from the host/role bucket
  if unavailable: wait
  once both token and concurrency slot are acquired: send request
~~~

For DAST against sensitive staging, keep burst capacity small or disable large bursts. Some tools use a fixed **inter-request delay** instead of a token bucket; that only approximates a rate cap under narrow conditions and can exceed expected aggregate rates across multiple workers.

### 7.2. Which limit is firing?

| Signal | Careful interpretation |
|---|---|
| 429 with Retry-After | Server requesting slowdown/pause per quota/policy |
| `RateLimit-*` or `X-RateLimit-*` headers | May indicate remaining quota/reset; semantics vary by system |
| 403 from WAF after many requests | May be bot detection, permission policy, or another defense |
| Connection resets or 503 | Do not assume rate limit automatically; could be infra failure |
| Response time spikes as rate rises | Potential application saturation; inspect health/metrics |

**Server rate limits may key on IP, cookie, user, token, endpoint, or API group.** Having multiple test accounts does not imply quotas multiply or may be bypassed. Never split traffic across IPs or accounts to evade rate limits; coordinate budgets and scope with the owner.

### 7.3. Throttling down from real feedback

A prudent tuning strategy:

1. Start at a low approved request rate.
2. Measure latency, success rate, 429/5xx counts, and session stability.
3. Once stable, change **only one parameter per run** and compare.
4. If 429s appear, lower rate and honor `Retry-After`; never raise concurrency.
5. If p95/p99 climbs at unchanged rate, check for system bottlenecks or competing jobs.
6. If the service overloads or the owner requests a stop, **stop testing** and record unfinished cases.

## 8. Combining All Four Parameters in a Scan Budget

### 8.1. Example calculating minimum time by rate

Suppose a staging plan has:

- **600 approved endpoint/method/role cases**.
- Average **2 requests** per case (pre/post check or safe test payload).
- Expected **1,200 base requests**, excluding token refresh, session verification, and retries.
- Max rate **2 requests/second** to the app host.
- Initial concurrency **3** with observed average latency **1.2 seconds**.

The rate limit sets a theoretical minimum dispatch time:

~~~text
1,200 requests / 2 requests per second = 600 seconds = 10 minutes
~~~

This is **not job completion time**: add final response time, queuing, login, refreshes, `Retry-After` waits, backoff, analysis, and blocked cases. Concurrency=3 at 1.2 s average latency implies ~2.5 requests/second if unthrottled; here the **2 requests/second rate cap** is the tighter steady-state bound.

If retries rise to **10% of base requests**, sending ~120 extra requests adds at least **60 seconds** at the same rate, excluding backoff waits. Include retries and refreshes in budgets.

### 8.2. An illustrative configuration template

~~~yaml
# TEST CONTRACT TEMPLATE - NOT RUNNABLE ZAP YAML
environment: staging
application_origin: "https://app-staging.example.test"
approved_methods: [GET, HEAD]
identity: MEMBER_TEST
request_budget:
  per_host_rate_per_second: 2
  burst_capacity: 2
  per_host_concurrency: 3
  per_identity_concurrency: 2
timeouts:
  connection_seconds: 3
  request_total_seconds: 12
  scan_total_minutes: 45
retry_policy:
  allowed_methods: [GET, HEAD]
  max_retries_per_request: 1
  total_retry_budget: 100
  backoff_base_seconds: 1
  backoff_cap_seconds: 8
  honor_retry_after: true
stop_conditions:
  - "Repeated 429 or Retry-After beyond scan deadline"
  - "Sustained 5xx/timeout above approved threshold"
  - "Identity check failed and session cannot be recovered"
  - "Service owner requests stop"
report:
  classify_blocked: true
  capture_auth_state: true
  record_tool_and_revision: true
~~~

**This is a policy structure for design and discussion**, not an OWASP ZAP Automation Framework schema. With ZAP, map each requirement onto options genuinely supported by your ZAP/add-on version, HTTP client, reverse proxy, or CI orchestrator. Some global or conditional retry controls must live outside the scanner.

## 9. Tuning OWASP ZAP Without Confusing Configuration Layers

### 9.1. Phases with distinct traffic profiles

| Phase | Request source | What to manage |
|---|---|---|
| Proxy/manual browsing | Interactive user/test harness | Operator-controlled pace and scope |
| Traditional/AJAX spider | Crawler following links, forms, JavaScript | Context scope, worker count, depth, delay, session |
| API import (OpenAPI, etc.) | Spec supplying routes/methods | Distinguish spec import from actual requests sent |
| Active scan | Tool generating probe request variants | Policy, threads, attack strength, delay, rate, behavior limits |
| Passive scan | Analyzing collected responses | Analysis itself emits no probes, though traffic source still adds load |
| Auth/session check | Login, refresh, `/api/me` | Protect secrets, cap logins, do not misread 401/302 |

Never let **spider, active scan, standalone API tests, and multiple CI pipelines** run concurrently unrestricted while limiting only each piece individually. Aggregate load hitting the host is what counts.

### 9.2. Translating policy into actual configuration

Before running:

1. **Lock scope in Context**: approved hosts, schemes, paths; exclude destructive endpoints and external IdPs from active scanning.
2. **Classify endpoints**: read-only, side-effecting, slow jobs, uploads/downloads, login/refresh.
3. **Check version-specific options**: across Spider, AJAX Spider, Active Scan, Network/HTTP Client, and Automation Framework; field names, units, and limits vary.
4. **Start with low concurrency**: per host and per user if supported; avoid overloading DB/IdP.
5. **Enforce a total rate cap**: if a job lacks a global rate limiter, use an approved gateway/orchestrator or run phases sequentially with conservative delays.
6. **Separate timeouts for fast APIs vs. slow jobs**: remember HTTP client timeout differs from overall job deadline.
7. **Set controlled retry policy**: never auto-retry every status code; underlying proxies/gateways/HTTP clients may have hidden retries—prevent compounding loops.
8. **Run a smoke test on fixtures**: verify actual requests, auth headers, roles, statuses, latency, and request rate over time.

**Do not assume a single ZAP knob tunes timeout, retry, concurrency, and rate across all traffic.** Behavior varies across scanners, add-on versions, scripts, and wrappers. What matters is measuring real outgoing traffic and reporting applied limits.

### 9.3. Active scan and probing intensity

In ZAP, rule strength/intensity affects **payload variants and request counts**; changing attack strength is not equivalent to adjusting concurrency. Expanding check coverage can multiply total requests even when rate and timeout remain unchanged.

When tuning, record:

- Rule set/scan policy, ZAP version, and relevant add-ons.
- Context, exclusions, auth type, and test identities.
- URLs/routes, methods, and parameters actually scanned.
- Request count, retry count, observed concurrency, rate, duration, and errors.
- Checks omitted due to impact or lack of authorization.

### 9.4. Observe actual requests rather than reading config values alone

A job configured with `concurrency=3` can still overload the target if another tool runs concurrently. Proxy-layer retries can multiply backend hits even when the scanner reports zero retries. Inspect staging access logs/metrics **when available** and compare against scanner traces rather than trusting config forms alone.

## 10. Controlled Tuning Workflow

### Step 1 — Fix environment, data, and authorization

Confirm staging, host, tenant, test account, permitted methods, and time window. Never use production accounts or customer data for load sizing. Assign a service owner authorized to halt testing if health degrades.

### Step 2 — Run a slow baseline

Probe a representative read-only subset with low request volume, low concurrency, and low rate. Record p50/p95/p99, connection errors, HTTP statuses, session stability, and coverage.

Example measuring a single GET with `curl` against an authorized target:

~~~bash
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 12 \
  --write-out 'http=%{http_code} connect=%{time_connect}s first_byte=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://app-staging.example.test/api/health'
~~~

This measures **one request only** and does not establish statistically reliable p95/p99. Use a sample set and proper tools for aggregation; a 200 status still requires verifying it came from the target endpoint. For authenticated APIs, never leak tokens into shell history or artifacts.

### Step 3 — Set timeouts per endpoint group

Separate fast read APIs, heavy queries, downloads, and async jobs. Add headroom while keeping phase and overall job deadlines. If you must keep raising timeouts just to avoid errors, inspect performance and load first.

### Step 4 — Control concurrency and rate

Start from low approved levels and increase in small steps, **one parameter at a time**. Re-measure throughput, latency, 429, 5xx, session health, and resource metrics. If p95 climbs unacceptably or 429s appear, reduce load/halt per policy instead of adding workers.

### Step 5 — Add retries only for genuinely suitable transient errors

Retry only confirmed-safe probes with capped attempts, total retry budget, backoff + jitter, and `Retry-After` compliance. Never blindly retry POST, PATCH, DELETE, or mutating workflows; on auth errors, restore the session first before deciding whether to resume that case.

### Step 6 — Record outcomes with accurate labels

Tag each case **PASS**, **FAIL**, **BLOCKED_TIMEOUT**, **BLOCKED_THROTTLED**, **BLOCKED_AUTH**, **INCONCLUSIVE**, or **NOT_RUN** per policy. Cases failing due to timeouts/throttling never count as “no vulnerabilities.”

### Step 7 — Compare changes with evidence

When altering timeout/rate/concurrency/retry, keep deployment build, endpoint set, and test account fixed for valid comparison. Changing multiple parameters simultaneously prevents attributing improvements or regressions to a single setting.

## 11. Triaging Scanner Errors and Security Alerts

### 11.1. Common false conclusions

| Situation | Wrong conclusion | Better-supported conclusion |
|---|---|---|
| Scan reports 0 alerts alongside many timeouts | Application is clean | Many cases lacked valid observation |
| 429 retried dozens of times | System has dozens of distinct errors | Likely one protective limit repeatedly triggered by scanner |
| 504s appear under high concurrency | Application is permanently unavailable | Distinguish behavior under approved load from scanner-induced overload |
| 403 on an expired session | Authorization enforced properly | Could be session/CSRF/WAF; verify identity and policy |
| Spider finishes quickly | All APIs were crawled | Needs comparison against spec, roles, routes, and actual URLs |
| Retried POST after timeout returns 201 on second try | First attempt definitely failed | First attempt may have succeeded; check idempotency and state |
| Raising timeout reduces error counts | All bugs were fixed | May simply have eliminated premature client timeouts |

### 11.2. When to open a finding?

An **HTTP 500** or **504** can signal stability or resource-control issues, yet is **not automatically an exploitable security vulnerability**. Opening a DoS/availability finding requires demonstrating impact, validity of load within scope, controlled reproducibility, and expected system limits—never crank load endlessly to “prove” it.

Conversely, **zero alerts** while most requests hit rate limits or expired auth is not evidence of security. Only cases observed under valid conditions support assessment.

### 11.3. Sample evidence record for a timeout case

~~~yaml
test_case_id: DAST-GET-REPORTS-001
environment: staging
deployment_revision: "<COMMIT_SHA>"
endpoint: "GET /api/reports"
identity: MEMBER_TEST
configured_limits:
  connection_timeout_seconds: 3
  request_timeout_seconds: 12
  rate_per_second: 2
  concurrency_per_host: 3
observed:
  client_result: "request timeout"
  response_received: false
  attempts: 2
  retry_reason: "approved safe GET transient failure"
  total_elapsed_seconds: 27
classification: BLOCKED_TIMEOUT
next_action: "Check gateway/backend latency; do not mark passed"
~~~

This is an **illustrative record**, not real scan output or ZAP schema. Total elapsed 27 seconds is an illustrative figure including waits and backoff; do not assume two 12-second timeouts always sum to exactly 27 seconds.

## 12. Integrating DAST and SAST in CI/CD

### 12.1. SAST provides context for DAST tuning

Semgrep and CodeQL do not measure latency, yet locate relevant code:

- Side-effecting API routes: uploads, exports, order creation, deletions, callbacks.
- Resource-heavy operations: decompression, large file reads, external calls, complex queries.
- Client/server retries, API loops, timeout configs, HTTP clients, and circuit breakers.
- Login, token refresh, CSRF, authorization, and session expiry affecting scanners.

A SAST warning about loops or sensitive APIs is an **investigation hint**, not proof of endpoint performance. DAST tested under valid environments and loads cross-checks behavior; dedicated performance suites should handle load/stress testing. **Do not turn security DAST into unplanned load testing.**

### 12.2. Illustrative CI/CD phases

~~~mermaid
flowchart TD
    A[Pull request / release] --> B[SAST + review side-effecting endpoints]
    B --> C[Deploy staging and synthetic data]
    C --> D[Verify scope, auth, and baseline latency]
    D --> E[DAST with approved timeouts, retries, concurrency, and rate]
    E --> F{Health / 429 / timeouts within limits?}
    F -->|Yes| G[Continue and check session]
    F -->|No| H[Throttle down or stop; mark blocked cases]
    G --> I[Compare coverage and triage findings]
    H --> I
    I --> J[Apply policy gate and archive artifacts]
~~~

A practical pipeline should record:

| Info group | What to store |
|---|---|
| Scope | Hosts, schemes, routes/methods, roles, test objects, and permitted actions |
| Versions | Commit, deployment build, ZAP/add-ons, rules/policies, relevant gateway configs |
| Parameters | Per-phase timeouts, retry eligibility/budget, concurrency, rate/burst, and deadlines |
| Operational metrics | Requests, duration, p50/p95/p99, 429, 5xx, client timeouts, retry count |
| Session state | Login/refresh success, time auth was lost, affected cases |
| Test outcomes | PASS/FAIL/BLOCKED/INCONCLUSIVE and coverage with explicit denominators |
| Evidence | Secret-redacted requests/responses, shareable logs/metrics, owners, and triage rationale |

### 12.3. Setting proper stop conditions and gates

- **Stop immediately** on scope breach, unplanned data mutation, or owner stop request.
- **Stop/throttle down** on sustained 429/503 spikes, response time degradation, or breached health thresholds.
- **Stop authenticated cases** if sessions drop and cannot be restored with exact user/role/tenant.
- **Never gate on 0 alerts alone**: require valid login, minimum coverage, and low blocked-case counts.
- **Never erase unfinished case traces** just to paint the pipeline green; assign owners and follow-up actions.

### 12.4. Operational profiles

| Profile | Purpose | Sound design |
|---|---|---|
| PR smoke | Catch core regressions on small endpoint set | Small safe subset, low rate, short runtime, minimal retries |
| Nightly scoped | Deeper staging coverage | Approved scope, load caps, test accounts, ample time for tests and triage |
| Integration workflow | Test POST/PATCH or async jobs | Isolated fixtures, verified idempotency, controlled impact and cleanup |
| Dedicated resilience/load test | Assess capacity and service limits | Dedicated plan, system observability, separate approval; never mix blindly into DAST |

All profiles must follow **consistent evidence classification rules**. A passing PR smoke run never replaces nightly scans; a nightly run with many BLOCKED cases cannot report “all features tested.”

## 13. Hands-On Exercise: Tuning a ZAP Run on Staging

**Context:** The DEVSECOPS_SAST_DAST team is authorized to test staging host **app-staging.example.test** using test account `MEMBER_TEST` and synthetic data. Read GET/HEAD APIs are in scope; order-creation POST runs only in a separate integration test. The gateway enforces per-account quotas; ops requires zero impact on shared staging services.

### Task A — Diagnose initial metrics

In a smoke run configured with **concurrency=8**, no rate cap, and 5-second total timeout:

| Observation | Illustrative count |
|---|---:|
| Requests sent | 400 |
| Valid 2xx | 278 |
| 429 | 60 |
| 5xx | 12 |
| HTTP client timeouts | 50 |
| p95 of received responses | 4.2 seconds |

Explain why **400 sent requests** do not equal **400 valid security checks**. Give three reasons to re-measure at lower rate/concurrency before raising timeouts.

### Task B — Propose a test profile

Suppose the owner agrees to trial **rate 2 requests/second**, **concurrency 3**, 3-second connection timeout, 12-second total timeout, and max **1 retry** for eligible transient GET/HEAD errors. Describe:

1. Host-wide limits including retries.
2. Conditions requiring throttling down or stopping.
3. How to verify the account stays logged in throughout the scan.
4. How to record config versions, request counts, and durations for comparison.

### Task C — Dangerous retry scenario

~~~text
10:01:00 POST /api/orders (test data) sent to server
10:01:12 HTTP client reports request timeout
10:01:13 Scanner auto-retries POST /api/orders
10:01:14 Server returns 201 Created
~~~

**Questions:** Can we conclude the first POST failed? If the server supports an idempotency key, which checks are needed before allowing retries? Without idempotency guarantees, how should this case be handled?

### Task D — Handling 429 and Retry-After

Suppose the API returns:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json

{"error":"rate_limit_exceeded"}
~~~

With **20 seconds** remaining before the scan deadline, should we retry after 5 seconds or raise concurrency to catch up? State the status to record and why.

### Task E — Budget calculation

A run has **600 cases**, averaging two base requests/case, capped at 2 requests/second. What is the theoretical minimum time to **initiate** 1,200 requests before delays/refreshes/retries? If 10% of base requests retry once, roughly how much extra sending time is needed at the same rate?

### Task F — Classifying results

Out of 120 matrix cases: 70 PASS, 8 FAIL, 16 BLOCKED_TIMEOUT, 12 BLOCKED_THROTTLED, 14 NOT_RUN. Calculate the valid-evidence percentage. Why can we not claim all 120 cases were thoroughly tested simply because ZAP exited with code 0?

### Suggested Answers

1. **A:** 429s indicate quota pressure; 5xx may reflect load rather than confirmed security defects; 50 timeouts lack valid responses. Unthrottled concurrency likely overloaded staging. Re-measure baseline at low load to establish normal latency.
2. **B:** Enforce host-wide 2 RPS cap and max 3 in-flight, plus per-identity caps if needed; route all retries through the rate limiter. Monitor 429/5xx/p95 and `/api/me` checkpoints; slow down/stop per policy. Record configs and build revisions for comparison.
3. **C:** A timeout does not prove the server failed to create the order. Retry POST only with a verified idempotency contract, reusing the exact same key and synthetic data under authorization. Otherwise mark **INCONCLUSIVE**, inspect transaction state, and never auto-replay.
4. **D:** Do not retry after 5 seconds and do not raise load. `Retry-After` requires waiting 30 seconds, beyond the remaining deadline; mark **BLOCKED_THROTTLED** and report the run incomplete.
5. **E:** 1,200 / 2 = **600 seconds = 10 minutes** theoretical initiation time. 10% of 1,200 equals 120 extra requests, requiring at least **60 seconds** at the same rate, excluding backoff.
6. **F:** 70 + 8 = **78 cases** produced evaluable evidence; rate = **78/120 = 65%**. Forty-two cases were blocked or unrun and must not be counted as PASS.

**Passing criteria:** Response covers timeout/retry/concurrency/rate; distinguishes retries from initial calls, handles POST and 429 safely; provides accurate math, stop criteria, session checks, and coverage totals with transparent denominators.

## 14. Pre-Run and Pre-Publish Checklist

- [ ] Authorized host, environment, accounts, data, and methods verified.
- [ ] Endpoints classified into read-only, data-mutating, streams, and async jobs.
- [ ] Baseline measured with p50/p95/p99 recorded per endpoint group.
- [ ] Connection, read/request, and job timeouts distinguished per actual tool semantics.
- [ ] Concurrency capped per host, account, and staging environment as needed.
- [ ] Rate limit enforced independently of concurrency; retries and auxiliary calls consume quota.
- [ ] Only eligible probes retried, with max attempts, total budget, backoff, and jitter.
- [ ] `Retry-After` honored; no infinite retries on 401/403/429 or business errors.
- [ ] Never auto-replay POST/PATCH/DELETE after timeouts without confirming impact.
- [ ] Login/role checkpoints active; post-expiry requests never counted as authenticated.
- [ ] Slowdown/stop criteria set for 429, 5xx, timeouts, or health degradation.
- [ ] ZAP/HTTP client configs verified against exact installed versions.
- [ ] Actual outgoing traffic verified, not just UI settings.
- [ ] PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT_RUN reported per approved matrix.
- [ ] Commit/build, policy, request counts, duration, errors, and coverage archived.
- [ ] Tokens/cookies redacted, logs protected, no sensitive data exposed in artifacts.

## Summary

**Timeout** limits wait duration, **retry** governs re-sending failed requests, **concurrency** caps simultaneous in-flight requests, and **rate** caps request initiation speed. They interact without substituting for one another: low concurrency can still generate high RPS on fast responses; uncontrolled retries multiply load; short timeouts cause false negatives while long timeouts never cure overload. For DAST, start from **approved scope and baseline metrics**, adjust one knob at a time, honor 429/`Retry-After`, constrain side-effecting operations, verify sessions, and report unfinished cases accurately. OWASP ZAP supplies runtime evidence while Semgrep/CodeQL illuminate code paths and impact; CI/CD results are only reliable when paired with **traffic budgets, versioning, coverage, and transparent triage records**.
