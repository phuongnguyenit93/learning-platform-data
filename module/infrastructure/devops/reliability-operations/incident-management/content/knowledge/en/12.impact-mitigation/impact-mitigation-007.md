# Using Rate Limiting, Load Shedding, and Backpressure Appropriately

When incoming requests exceed a service's or dependency's processing capacity, the system can slow down, accumulate queues, experience rising timeouts, and fall into retry loops that push load even higher. One of the key decisions in incident response is **choosing how to control incoming work** so essential functions stay alive and failures do not spread.

Three commonly cited tools are **rate limiting**, **load shedding** (proactively rejecting excess load), and **backpressure** (signaling load producers to slow down). They are closely related yet not interchangeable: rate limiting sets a request intake budget, load shedding protects the system when actual capacity is insufficient, and backpressure makes senders adjust pace to match consumption capacity.

This lesson belongs to the **Impact Mitigation** chapter of the `DEVOPS_INCIDENT_MANAGEMENT` module. Incident management spans detecting and classifying impact, coordinating Incident Command, selecting safe measures, verifying recovery, and communicating accurately. Afterward, blameless postmortems, runbooks, and drills turn emergency decisions into repeatable operational capability.

**After this lesson, learners will be able to:**

1. Distinguish the purpose, trigger signals, enforcement points, and limits of rate limiting, load shedding, and backpressure.
2. Choose limits tailored to load, dependencies, priority classes, and data traits rather than applying one threshold to every flow.
3. Control retries, timeouts, concurrency, and queues to prevent *retry storms* or dropped/duplicated work.
4. Apply rejection or deferral mechanisms with clear notices, measuring true business success rates and customer impact.
5. Coordinate changes through Incident Command, set stop/rollback criteria, and restore capacity step by step.

## 1. Why Higher Overload Can Make a System Process Less

Suppose an API stably serves around 900 requests per second under measured representative load, yet incoming traffic rises to 1,200 requests per second. If every request enters a queue while processing capacity stays constant, theoretical backlog grows roughly by:

\[
\Delta Q \approx (\lambda-\mu)\times t
\]

Where:

- \(\lambda\): new requests arriving per second;
- \(\mu\): requests completed per second;
- \(t\): time in seconds;
- \(\Delta Q\): additional queued requests, assuming none are dropped and rates stay roughly constant.

In the example \(\lambda=1{,}200\), \(\mu=900\), after two minutes backlog grows by approximately \((1{,}200-900)\times120=36{,}000\) requests. This is an **illustrative model**: real systems have variable traffic, errors, retries, queue limits, and differing processing costs.

Longer queues drive up latency. Clients time out and retry; retries can arrive while original requests are **still running**. Once CPU, thread pools, connection pools, or the database saturate, throughput can actually **drop**, making the backlog grow even faster.

```mermaid
flowchart LR
    A["Incoming traffic increases"] --> B["Queue / in-flight increases"]
    B --> C["Latency and timeouts rise"]
    C --> D["Client retries"]
    D --> A
    B --> E["Resources / DB saturate"]
    E --> F["Processing throughput drops"]
    F --> B
    R["Rate limit"] -. "Cap intake rate" .-> A
    S["Load shedding"] -. "Reject early on overload" .-> B
    P["Backpressure"] -. "Slow down producer" .-> A
```

**The goal is not accepting the most requests per second**, but completing as many valuable transactions accurately as possible, within acceptable time, with controlled data risk. Proactively rejecting part of the traffic can raise **useful throughput** and reduce overall harm.

## 2. Distinguishing the Three Mechanisms

| Mechanism | Primary Question | Typical Enforcement Point | When Activated | Intentional Consequence |
|---|---|---|---|---|
| **Rate limiting** | "Who may send at most how much work within a time window?" | API gateway, ingress, edge, service, per-tenant/user/API quota | Static policy or adjusted during incidents | Excess requests are delayed or rejected once budget is exceeded |
| **Load shedding** | "When overloaded, what do we drop so high-priority work survives?" | Ingress, admission controller, service, worker pool | Saturated resources, rising latency/queues, lost headroom | Early rejection or dropping low-priority load to protect core flows |
| **Backpressure** | "How can the consumer tell the producer to slow down?" | Producer–consumer, message broker, stream, queue, RPC service | Consumer slower than producer, queue near limit | Sender slows down, performs bounded wait, or pauses temporarily |

### Rate Limit Is a Budget, Not Necessarily an Immediate Reaction

For instance, a gateway caps a tenant at 100 requests/second by policy. When traffic hits 150 requests/second, the excess is rejected or delayed depending on the algorithm and API contract. This limit can stay active even when the system is healthy.

### Load Shedding Relies on Remaining Capacity

For instance, the API stays below the gateway's request limit yet the database suddenly slows down: queues grow and checkout risks timing out. The service must **reject low-priority work early** or cap concurrent requests to preserve resources for checkout. A static gateway rate limit may not know database capacity just shrank.

### Backpressure Couples Producer Pace to Consumer Capacity

For example, workers process 500 events/second while the producer emits 900 events/second. If the broker and producer support "stop sending more" signals, the producer can slow down or stop reading new inputs, avoiding unbounded queue growth. **Backpressure works only if senders are able and obligated to obey the signal.** For uncontrolled Internet traffic, you still need admission control/rate limiting or load shedding at the ingress boundary.

All three mechanisms often work **together**: rate-limit policies guard against abnormal traffic; load shedding protects when real capacity drops; backpressure lets internal layers self-regulate instead of pushing congestion onto each other.

## 3. Rate Limiting: Setting a Traffic Budget

Rate limits can be applied by **requests/second, bytes/second, processing cost, concurrent tasks**, or windowed quotas. A heavy report-download request can consume hundreds of times the resources of a status check, so simple request counts alone may not protect the bottleneck.

### Common Algorithms

| Algorithm | Principle | Strengths | Operational Notes |
|---|---|---|---|
| **Fixed window** | Counts requests in fixed intervals | Simple, low overhead | Can allow bursts across two window boundaries |
| **Sliding window** | Counts/estimates requests in a rolling window | Smooths boundary spikes | Requires storing/querying state; precision varies by implementation |
| **Token bucket** | Tokens refill at rate \(r\); requests spend tokens, bucket holds max \(B\) | Allows short bursts within budget | Burst can overwhelm dependencies if \(B\) is too large |
| **Leaky bucket / pacing** | Dispatches work at a relatively steady rate | Smooths downstream load | Can raise latency or require a bounded queue |
| **Concurrency limiter** | Caps **simultaneously active** requests/jobs | Protects threads/connections/CPU at bottlenecks | Must account for timeouts, slot hold duration, and workload types |

With a token bucket refilling at \(r\) tokens/second and capacity \(B\), the system can permit an initial burst up to \(B\) tokens when full, then average roughly \(r\) tokens/second long-term depending on policy and per-request cost. **Burst capacity and refill rate must be tested against downstream**, not picked for UI convenience.

### Single-Process Token Bucket Pseudocode

The Python snippet below illustrates the principle; it is not a distributed limiter or thread-safe production code. Time uses a monotonic clock to avoid system-clock jumps.

```python
class TokenBucket:
    def __init__(self, rate_per_second, capacity, now):
        self.rate = rate_per_second
        self.capacity = capacity
        self.tokens = capacity
        self.updated_at = now

    def allow(self, cost, now):
        elapsed = max(0.0, now - self.updated_at)
        self.tokens = min(
            self.capacity,
            self.tokens + elapsed * self.rate,
        )
        self.updated_at = now

        if cost > self.tokens:
            return False
        self.tokens -= cost
        return True
```

In multi-instance systems, if every instance holds a local bucket with the full quota, total admitted traffic can exceed the intended cap. Decide between **per-instance allocated quotas, centralized counters, or distributed algorithms**; each trades off latency, availability, and transient skew. Failure behavior when the limiter state store is unavailable must also be designed per business path.

### Choosing Meaningful Limit Keys

Rate limits can key off **tenant, account, API key, login session, endpoint, work class, region**, or combinations. Limiting strictly by IP can penalize many legitimate users behind shared NAT; limiting only by user may not stop one tenant from spawning thousands of users. Use server-authenticated identifiers so clients cannot spoof quota keys.

During incidents, prioritize core functions while avoiding unfairness: one noisy tenant must not monopolize the whole connection pool, yet setting quotas too low for large tenants can disrupt valid transactions. Priority policies should provide **minimum guarantees or fairness mechanisms** aligned with service commitments.

## 4. Load Shedding: Rejecting Early to Prevent Larger Harm

Load shedding should be designed as **bounded admission control**. When overload signals appear, the service avoids accepting more work than it can finish on time. Immediate rejection usually saves far more CPU, memory, and connections than letting requests hang until timing out seconds later.

### Overload Signals to Consider

- In-flight requests, thread/connection pool utilization, or concurrency slots near safe limits.
- Rising tail latency (p95/p99), timeouts, and waiting queues.
- CPU, memory, I/O, downstream quotas, or database saturation elevated across multiple windows.
- Rapidly climbing retry ratios or wasted requests while completed transactions fall.
- Queued work age approaching execution deadlines, making late completion worthless.

A single "high CPU" metric can mislead: 90% CPU on a steady compute service may not be an incident, while a DB-bound service can stall at 20% CPU. **Set thresholds around measured bottlenecks and SLOs**, avoiding arbitrary rules applied across all services.

### Choosing What Gets Prioritized

| Illustrative Work Class | Behavior Under Degradation | Protection Conditions |
|---|---|---|
| **Safety and correctness**: authentication, authorization, valid transaction writes | Do not bypass checks; may temporarily reject new transactions if unsafe to execute | No fake success confirmations, no duplicate or lost transactions |
| **Core flows**: checkout, order creation, essential status lookups | Reserve a share of capacity, fair rate limits | Measure end-to-end completion rate and real latency |
| **Enhanced experience**: recommendations, optional content, non-essential analytics | Disable branch, serve tested fallback, or reject lightly | Ensure OFF branch stops consuming backend load |
| **Non-urgent background**: periodic reports, marketing emails | Reduce concurrency or defer to durable queue | Preserve source events, bound backlog/TTL, safe replay |

**Prioritizing does not mean starving lower-priority users completely.** Systems can use dedicated quotas, weighted fair queueing, or per-tenant floors to protect fairness, especially in multi-tenant SLA services.

### Avoiding "Shedding" That Increases Load

If an API returns an error and clients immediately retry without limits, total incoming requests can surge. Internally, combine **retry budgets, exponential backoff with jitter, deadlines, circuit breakers**, and max attempt caps. For external clients, return proper responses/headers and harden servers against clients that ignore `Retry-After`.

Avoid flapping shedding mode on and off every second. Use asymmetric entry/exit thresholds (*hysteresis*) and stability windows; however, when corrupted data writes are detected, block the harm source immediately without waiting for anti-flapping timers.

## 5. Backpressure: Forcing Work Creation to Match Consumption

In asynchronous systems, growing backlog can signal **producers emitting faster than consumers process**. Unbounded intake causes full queues, expired retention, or resource exhaustion that breaks core flows too.

Common backpressure mechanisms:

1. **Bounded queues:** cap queued items/bytes; when full, producers do bounded waits or receive rejections.
2. **Credits/windows:** consumers grant work "permits"; producers send only within budget.
3. **Pause/resume:** producers or consumers pause reading/sending when downstream crosses thresholds, resuming when headroom returns.
4. **Adaptive concurrency:** reduce parallel tasks when downstream slows, avoiding piling up waiting requests.
5. **Rate signals:** return capacity feedback so upstream slows down with backoff as needed.

Crucially, understand **what accepting work means**. If an API returns `202 Accepted`, the request must be durably stored with contractually trackable status; it **does not mean** the business work finished. If the queue is full or cannot store reliably, returning a clear rejection is safer than accepting work and dropping it.

### Job Lifecycle Pattern with Backpressure

```mermaid
flowchart TD
    A["Producer creates work"] --> B{"Does queue have space and durable storage?"}
    B -->|Yes| C["Write job + tracking ID"]
    B -->|No| D["Slow down/pause or return rejection"]
    D --> E["Backoff and bounded retry if safe"]
    E --> B
    C --> F["Consumer pulls within concurrency limit"]
    F --> G{"Is business outcome certain?"}
    G -->|Success| H["Record completed state and ACK appropriately"]
    G -->|Transient error| I["Bounded retry or route to DLQ"]
    G -->|Unknown| J["Lookup/reconcile before retrying side effects"]
```

With *at-least-once* delivery, the same message may be processed multiple times. Require **idempotency keys, transaction boundaries, deduplication, or compensation**. Never purge queues or bulk-move to a DLQ just to shrink backlog charts; reconcile valid work counts, message age, and replayability.

### When Producers Cannot Slow Down

Some flows like external webhooks or high-rate telemetry have uncontrollable producers. In those cases, **enforce intake limits right at the edge**, route into quota-bounded queues, and apply transparent rejection or sampling policies matching data rules. Never use lossy sampling for financial transactions or mandatory business events when contracts forbid loss.

## 6. Coordinating with Timeouts, Retries, and Circuit Breakers

Rate limiting, shedding, and backpressure can fail if surrounding layers keep unbounded retries or infinite waits.

| Supporting Mechanism | Benefit | Risk If Misconfigured |
|---|---|---|
| **End-to-end deadline** | Caps total time a transaction remains meaningful | Too-short deadline causes false failures; server may have committed writes |
| **Per-hop timeout** | Stops holding threads/connections endlessly when dependencies stall | Client timeout does not guarantee server canceled the task |
| **Retry budget** | Caps total retry work per unit time or per request | Multi-layer retries can multiply request counts dramatically |
| **Exponential backoff + jitter** | Prevents all clients from retrying simultaneously | Without max attempts, can still sustain heavy load |
| **Circuit breaker** | Stops calling consistently failing dependencies; fails fast/falls back | Flapping open/closed or unsafe fallback |
| **Bulkhead** | Caps resources used by one flow/tenant | Separate pools fail if all flows still share a saturated DB |

A single request traversing multiple layers can be retried by the SDK, API gateway, service, and database driver. For example, three layers each retrying up to three times can produce **up to 27 calls at the bottom layer** in worst cases, depending on implementation. On-call engineers must locate **where retries actually happen** and set an end-to-end budget to prevent amplification.

For side-effecting operations, **timeouts do not prove business failure**. Retrying charges, order creation, or deletions without checking status can cause duplicate outcomes. Never use retries to "clear backlog" without idempotency and reconciliation.

## 7. API Responses When Limiting or Shedding Load

Returning **semantically accurate, actionable responses** helps clients behave well, informs users, and lets on-call measure degradation.

| Response | When Typically Appropriate | Notes |
|---|---|---|
| **429 Too Many Requests** | Client or tenant exceeds rate limits/quota policy | Consider `Retry-After` if a suitable wait interval is known; avoid leaking sensitive quota details |
| **503 Service Unavailable** | Service temporarily lacks capacity or is shedding overload | Can include `Retry-After` when justified; distinguish from other infrastructure 503s |
| **202 Accepted** | Work durably accepted for async processing per contract | Needs tracking ID/status lookup; do not claim business completion |
| **200/2xx with fallback** | Core function truly succeeded and optional part degraded per contract | Never return fake success for payments, wrong data, or access control |

`Retry-After` can carry seconds or an HTTP date per standard. Do not send overly optimistic guesses that wake thousands of clients simultaneously; clients should apply backoff and jitter. When rejecting requests, document in API contracts whether **the request may have executed**; for write errors, support status lookup via idempotency keys rather than blind retries.

Illustrative response when quota is exceeded:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 5

{"error":"rate_limited","message":"Please try again later."}
```

Choose `429` or `503` based on **actual cause and contract**, never to "keep dashboards green." SLIs must still track intentional rejection rates rather than filtering them out and claiming users recovered.

## 8. Which Mechanism Fits Each Incident Pattern?

| Primary Symptom | Priority Options to Consider | Must Confirm First | If Done Wrong |
|---|---|---|---|
| One tenant sends requests far beyond commitment | Per-tenant rate limit, dedicated quota/concurrency | Reliable identity, fairness, service headroom | Blocking valid customers, inaccurate IP-based sharing |
| Traffic spike, system starts timing out | Priority-based admission control and load shedding | Which classes must stay, end-to-end SLIs, client retries | Retry storm or shedding core flows too |
| DB slow, pool near limit even though RPS is flat | Concurrency limits, circuit breaker, shedding at DB call site | Timeouts, in-flight requests, shared connection points | Shifting errors to another layer, rising queues/timeouts |
| Producer outpaces consumer, backlog grows | Backpressure, slow producer/consumer, bounded queues | TTL, durable storage, whether producer obeys signals | Dropped messages, expired jobs, unbounded backlog |
| Background job class steals checkout resources | Quota/bulkhead; lower concurrency or pause jobs | Source events stored, business deadlines, replay path | Lost customer entitlements or inconsistent data |
| Optional auxiliary service fails under heavy retries | Circuit breaker, disable feature flag, retry budget | Independent and safe fallback branch | Core flow keeps calling failing dependency or serves wrong data |
| Signs of duplicate writes or corrupted data | Strict write-source blocking/rate limiting, investigate & reconcile | Correctness, idempotency, transaction state, decision authority | Continuing irreversible erroneous operations |

**One incident may need multiple mechanisms in sequence:** curb incoming requests first, then cap concurrency and slow producers so the system can drain backlog. Only raise quotas back toward normal after stabilizing.

## 9. Incident Command Workflow Under Overload

```mermaid
flowchart TD
    A["Detect load/errors and classify impact"] --> B["Measure bottleneck, retries, queues, business flows"]
    B --> C["Choose rate limit, shedding, backpressure, or combination"]
    C --> D{"Is action safe for transactions and data?"}
    D -->|Unclear| E["Consult business/data leads, isolate more safely"]
    E --> C
    D -->|Yes| F["IC locks scope, owner, stop thresholds, rollback"]
    F --> G["Deploy under control with logging"]
    G --> H["Measure actual load, rejections, useful throughput, correctness"]
    H --> I{"Core flow recovered, consequences within bounds?"}
    I -->|Not yet| J["Stop, adjust, or switch to safe option"]
    J --> C
    I -->|Yes| K["Communicate degradation level, monitor backlog"]
    K --> L["Fix root cause, reopen load gradually, update runbook"]
```

### Step 1 — Verify Impact and Bottleneck

The IC confirms affected users, tenants, regions, endpoints, business functions, severity per organizational SEV scale, and spread trend. The *Technical lead* reviews **incoming RPS, completed RPS, error rate, p95/p99, in-flight, queue depth/age, retry rate, and pool saturation** across meaningful slices.

Never infer from "high CPU" that adding replicas is needed; the real bottleneck may be the database, a third-party API quota, or a lock-holding worker. Unconditional scale-out can push DB connections even further past limits.

### Step 2 — Set Objective and Choose Policy

Example objective: "Prevent checkout timeouts and ensure zero duplicate transactions; internal reports can be deferred and recommendations reduced." Ask:

- Which request classes are **mandatory**, and which can be delayed, rejected, or degraded?
- Where can limits cut load **before** consuming scarce resources?
- When rejecting/deferring, do clients get accurate responses and is work stored durably?
- Does a per-tenant/group policy create unfairness or security risk?
- Can effectiveness be measured on business outcomes, not just HTTP errors or CPU?

Runbooks should carry **pre-tested starting limits**, not random guesses made mid-incident. If adjustments must exceed tested ranges, the IC must log assumptions and verification checkpoints.

### Step 3 — Assign Roles and Ensure Reversibility

- **Incident Commander:** locks priorities, shedding modes, scope, update checkpoints, and decisions if measures underperform.
- **Technical lead/on-call:** verifies limiter placement, downstream, queue limits, executes, and measures before/after.
- **Communications lead:** notifies support and stakeholders of rejection/deferral rates; states unavailable functions.
- **Data/business/security leads:** join for payments, access rights, data, or compensation handling.

Record **pre-change values**: quotas, bursts, concurrency, deadlines, retry policies, priorities, and queue rules. Assess whether reverting will unleash a traffic surge back onto the system. Do not let multiple people edit quotas simultaneously across gateway, service, and broker without coordination.

### Step 4 — Apply and Monitor in Steps

When data is safe, apply limits at a sufficient initial scope, observe reactions, then adjust. When corrupted writes are ongoing, **block the harm source immediately** instead of canarying dangerous traffic.

At each checkpoint:

1. Verify the policy actually took effect: admitted, rejected, and delayed requests by endpoint/tenant.
2. Measure **business completion** throughput, latency, and in-flight counts; watch for rising retries.
3. Check downstream resources, queue depth/age, DLQ, and work retention limits.
4. Reconcile indeterminate transactions, duplicate/missing records, and side effects of the change.
5. Compare against stop criteria; hold, relax, or tighten based on evidence.

If tight quotas reject valid orders en masse without relieving the bottleneck, that is a **failed option**—do not keep it simply because resource graphs look prettier.

### Step 5 — Communicate and Confirm Recovery

Status can read: "load reduced, checkout operating stably while reporting and secondary features remain limited." Do not say "service completely normal" when users still receive 429/503 or queued work remains unprocessed.

Confirming recovery requires checking **core user-flow SLIs, data correctness, rejected request scope, backlog age, and stability over a representative window**. Once the cause is fixed, relax quotas and raise concurrency **step by step**, preventing a released wave of requests/retries from hitting all at once.

## 10. End-to-End Scenario: Checkout Overloaded by Analytics Jobs

**Hypothetical context:** An e-commerce platform shares a database between checkout and reporting jobs. As a promotion starts, purchase traffic climbs. Simultaneously, analytics workers run heavy queries and SDKs retry on timeout. The DB connection pool nears exhaustion and checkout latency spikes.

Metrics below are **learning examples only**, not standard SLO/SEV thresholds:

| Hypothetical Time | Observation | Decision and Expectation |
|---|---|---|
| 20:01 | Checkout 5xx jumps from <0.5% to 8%, p95 from 500 ms to 5s | Open incident, verify transaction impact |
| 20:04 | DB connections hit limit; report workers show many queued queries and retries | Resource contention hypothesis, inspect traces/jobs |
| 20:07 | Lower report job concurrency from current level to a pre-tested safe quota | **Backpressure/concurrency limit:** slows DB-loading consumers |
| 20:09 | Limit new report job intake, buffer requests in bounded durable queue | **Rate limit/admission control:** avoids admitting uncompletable work |
| 20:12 | If DB remains near ceiling, prioritize early rejection of low-priority report/recommendation requests | **Load shedding:** preserves budget for checkout |
| 20:18 | Checkout 5xx drops near baseline, p95 falls; DB pool stabilizes; report jobs queued | Conclude only **core flow recovering**; report delayed reporting |
| Post-stabilization | Reconcile orders, measure backlog and catch-up duration, fix retries and separate DB budgets | Complete mitigation, prepare full restoration |
| Before reopening | Raise concurrency in steps, monitor aged connections/queues and transactions | Avoid a fresh load wave crashing DB again |

### Why Not Just Increase the Connection Pool?

If the database's total connection limit is already near maximum, raising per-instance pools can exhaust the database faster. Throttling analytics jobs where load originates protects the bottleneck directly. **However**, if checkout transactions themselves hold long locks or run abnormal queries, still investigate checkout; throttling reports is only temporary mitigation.

### Note on Deferring Reports

Never auto-confirm "report complete" upon intake. If reports carry strict SLAs, on-call must track **backlog age**, project whether it drains within deadline, and coordinate delay notices with business owners. Never delete jobs or drop requests just to make queue graphs shrink.

## 11. Another Scenario: Public API Hit by a Retry Storm

An external provider slows down; mobile apps time out and retry immediately. The gateway rate-limits by IP, yet thousands of mobile users share carrier NAT IPs—blocking valid users while abusive traffic slips past on other IPs.

Steps to consider:

1. Locate where retries happen: SDK, gateway, service, or upstream; separate client retries from fresh requests.
2. Key quotas off authenticated customer/tenant IDs and endpoint classes for fairness; stop relying solely on IP once false-blocking is proven.
3. Cap concurrency at the dependency call site with timeouts and a circuit breaker to cut calls when downstream fails.
4. Return 429/503 with appropriate retry guidance; verify real clients honor backoff/jitter.
5. Measure **action completion rate** per client cohort, not just gateway error rate; if capacity stays insufficient, degrade secondary features.

If the API handles **write operations**, clients must not retry blindly without knowing whether the earlier request succeeded. Use idempotency keys and status lookups per designed contracts. Reconcile outcomes, especially for payments or order creation.

## 12. Sample Load-Control Coordination Runbook

This is an **illustrative decision-log template for study**, not auto-applied platform configuration. Every limit, algorithm, and quota key must be tested on real workloads before production use.

```yaml
incident_id: "INC-EXAMPLE-507"
service: "checkout-and-reporting"
phase: "impact_mitigation"
incident_commander: "On-duty IC"
technical_owner: "On-call backend"
communications_owner: "Communications lead"
impact:
  observed: "Checkout 5xx/p95 rising, database connections near limit"
  affected_journeys: "Order creation and payment; reporting running slow"
  data_integrity: "Checking transactions in unknown states"
hypothesis: "Report workers contend for DB connections, retries amplify load"
priority:
  preserve: "Valid checkout, authentication, and transaction data"
  reduce: "Report jobs and non-urgent analytics features"
changes:
  - action: "limit_report_job_concurrency"
    scope: "Production report workers"
    before: "Record current quota/concurrency"
    after: "Safe limit tested against DB"
  - action: "limit_report_admission"
    scope: "Report API; differentiated by tenant/priority"
    behavior: "Accept into bounded durable queue or reject clearly"
  - action: "shed_optional_load_if_needed"
    scope: "Optional features, based on real overload thresholds"
    behavior: "Reject early or use tested fallback"
preconditions:
  - "Events/jobs are durably stored with IDs"
  - "TTL/backlog and safe replay path are known"
  - "Transaction checks and authorization are not skipped"
expected_effect:
  - "DB connections, in-flight, and retries decrease"
  - "Checkout completes accurately; 5xx/p95 drop"
verification:
  - "Incoming/admitted/rejected requests by API and tenant"
  - "Checkout success rate, p95, 5xx, DB pool, and retry rate"
  - "Backlog depth/age, DLQ, completed/missing/duplicate jobs"
  - "Reconcile transactions in indeterminate states"
stop_conditions:
  - "Checkout worsens further or data discrepancies appear"
  - "Backlog nears retention limits or SLA deadlines"
  - "Rate limiting locks out valid customer cohorts"
failure_response: "Halt adjustments; re-evaluate quotas, priorities, or deeper isolation"
remaining_impact:
  - "Reports may run slowly or be intentionally rejected"
  - "Check backlog before relaxing quotas"
review: "At IC checkpoints and shift handoff"
restoration: "Relax limits gradually with headroom, drain backlog safely"
follow_up:
  - "Fix retry/timeout logic, add separate bulkheads/quotas"
  - "Test overload handling, backlog alerts, and business SLIs"
  - "Update runbook, blameless postmortem, and drills"
```

Real runbooks should add **control-plane paths, dashboards, authorized operators, distributed-limiter verification, rollback procedures, and config propagation times**. Never store access keys, tokens, or personal data in documentation.

## 13. Verifying Effectiveness: Measure Useful Throughput, Not Just Rejections

What matters post-change is **whether more core transactions finish accurately**, not "empty queues" or "lower CPU."

| Evidence Group | What to Observe | Signs the Option Falls Short |
|---|---|---|
| **Incoming demand** | Genuine customer requests, retries separated, traffic by tenant/API | Traffic drops because clients cannot connect or time out |
| **Admission & rejection** | Accepted rate, 429/503, load-shed rate, priority classes | Most customers blocked while bottleneck barely improves |
| **Business completion** | Checkout success, accurate order states, end-to-end p95/p99 | HTTP 200 rises while real transactions never complete |
| **Bottleneck** | Concurrency, DB pool, CPU, memory, I/O, downstream quotas | Downstream stays near ceiling or retries keep climbing |
| **Backlog** | Queue depth, message age, TTL, DLQ, catch-up rate | Backlog grows unbounded, messages expire or vanish |
| **Correctness** | Duplicate/missing transactions, reconciliation, idempotency, retries | Corrupted data or jobs falsely confirmed successful |
| **Fairness** | Rejection rates across customer segments, SLA impact | One tenant/group locked out by bad quota or limit key |

Separate **intentional rejections** from **unintended errors** for root-cause debugging, yet include both when assessing real user experience and impact. Avoid measuring success solely on requests that passed the limiter; that hides the share of users failing their goal.

### Measurement Caveats to State Explicitly

- Gateway metrics may exclude requests that never reached the edge.
- Shrinking queue length can reflect deletion/drops/DLQ, not completed processing.
- High request success rates can hide duplicated side effects across transactions.
- Five green minutes are insufficient for slow connection leaks, backlog buildup, or hourly peaks.
- One user cohort can be over-throttled even while global metrics improve.

When facts are missing, mark "verifying" and add proper signals instead of declaring the incident over.

## 14. Relaxing Limits and Draining Backlog Post-Incident

Restoring capacity carries the risk of **re-triggering overload**: once quotas reopen, retrying clients and waiting jobs can execute all at once. Never automatically restore old limits just because CPU graphs look normal.

Suggested process:

1. **Verify root cause is controlled:** dependencies recovered, queries/timeouts/retries fixed, or resources have verified headroom.
2. **Inventory pending work:** backlog count, job age, retention deadlines, priority groups, and continuing fresh demand.
3. **Pick a safe drain pace:** raise concurrency/consumers step by step within database, network, and downstream capacity.
4. **Maintain stop thresholds:** if p95/5xx, resources, or transaction errors worsen, slow down or return to protective mode.
5. **Reconcile:** verify jobs finished accurately without drops/duplicates, and users see accurate statuses.
6. **Communicate and close loop:** announce remaining degraded features, actual restoration time, and assign action items for design updates and drills.

A good postmortem action item has concrete acceptance criteria: "Load-test reporting workers at 3x normal traffic; verify checkout quota holds, queues stay within retention bounds, retries remain bounded, and zero duplicate effects occur." Test targets must reflect real capacity and commitments.

## 15. Common Mistakes

| Misconception | Why Dangerous | Right Approach |
|---|---|---|
| "Lower RPS means the incident is over." | Users may be rejected en masse; transactions still fail | Measure business completion throughput, rejection rates, and end-to-end SLIs |
| "Rate limiting by IP is always fair." | NAT, proxies, and mobile networks share IPs across users | Prefer authenticated keys, check per-tenant impact |
| "Raising queue limits is always safer." | Latency, RAM, and message age pile up until TTL expires | Bounded queues, backpressure, and clear rejection policies |
| "Retries speed up recovery." | Multi-layer retries amplify load and duplicate side effects | Retry budgets, backoff/jitter, deadlines, and idempotency |
| "Load shedding means dropping any random request." | Can drop high-priority work and lose data | Prioritize by business class, reject before admitting, watch impact |
| "More pods eliminate concurrency limits." | More pods can overload DBs or external APIs | Measure bottlenecks, downstream budgets, per-flow quotas |
| "Pausing consumers solves everything." | Producers keep pushing; backlog expires retention | Monitor queue depth/age, apply backpressure at source |
| "HTTP 202 means the task is done." | Promises success before execution or durable storage | Clear pending/complete states and tracking IDs |
| "Reopen quotas immediately once green." | Bursts and backlogs trigger repeat overload | Ramp gradually with stop criteria, observe long enough |

## 16. Scenario Exercises

**Scenario A — Where to limit?** An API receives 1,000 RPS, yet the database handles only ~80 concurrent queries. Heavy requests vary wildly in query duration; the gateway currently caps at 1,500 RPS.

*Hint:* Total RPS limits may not protect the pool. Consider concurrency/admission limits at DB call sites, classify requests by cost, apply timeouts, and measure true headroom; combine ingress rate limits to block large bursts.

**Scenario B — False blocking from NAT.** Many customers share an IP and hit 429 while other tenants still consume heavy resources. Someone suggests raising the quota for all IPs.

*Hint:* Review identity and fairness policies; raising global IP quotas can worsen overload. Prefer authenticated tenant/account rate limits or transaction classes, keeping total limits within downstream capacity.

**Scenario C — Queue grows while CPU drops.** The team paused consumers to spare the DB. An hour later worker CPU is low, queues keep growing, and many messages near TTL expiration.

*Hint:* Not recovery yet. Calculate enqueue/dequeue rates, backlog age, producer throttling options, priority processing, or safe consumer resumption. Do not purge queues for prettier charts; assess deadline risks and communicate.

**Scenario D — Payment timeouts.** Payment gateway slows down; clients time out and retry. Every retry can issue a new charge without idempotency.

*Hint:* Never just raise retries or return 200 on unknown outcomes. Slow down intake, query provider status, enforce idempotency keys/reconciliation, cap concurrency, and protect users from double charges. If guarantees cannot hold, temporarily reject new transactions with accurate messaging.

**Scenario E — Relaxing quotas during recovery.** Post-mitigation, checkout p95 stabilizes while 200,000 report jobs sit queued. One engineer wants to start all workers and drop rate limits to clear it in minutes.

*Hint:* Ramp concurrency in stages while monitoring DB headroom, queue age, retries, and core transaction rate; keep stop thresholds. Prioritize near-expiry jobs if possible and plan outcome reconciliation.

## 17. On-Call Shift Practice Checklist

**Before enabling limits or shedding load:**

- [ ] Identify user impact, core flows, reducible features, and data risks.
- [ ] Measure incoming requests, completed requests, retries, in-flight, queue depth/age, and bottlenecks.
- [ ] Pick appropriate rate limiting, load shedding, and backpressure; define quota keys, scope, and responses.
- [ ] Verify rejection/deferral paths do not drop, corrupt, or duplicate business effects.
- [ ] Record initial values, execution permissions, owner, stop thresholds, and restoration path.

**After changing:**

- [ ] Verify policy actually takes effect across gateways, services, workers, and relevant downstreams.
- [ ] Measure both rejected requests and transaction completion rates, not just 5xx or CPU.
- [ ] Check for retry storms, DB/connection pools, external quotas, and load shifting to other regions.
- [ ] Watch queue depth/age, DLQs, indeterminate transactions, and catch-up capacity.
- [ ] Communicate degradation level with update checkpoints; log decisions and owners.
- [ ] Once stable, ramp capacity gradually, verify backlog/data, then close runbook improvements.

## Takeaways

- **Rate limiting** sets a budget on accepted request rates or costs.
- **Load shedding** proactively rejects excess work when real capacity falls short, protecting critical functions.
- **Backpressure** signals producers to pace output to consumption capacity and bound backlogs.
- **Controlled early rejection** beats accepting too much and letting everything time out, provided rejected users get honest responses.
- **Correctness, idempotency, durable storage, bounded retries, and observability** are mandatory safety conditions, especially for writes and queued systems.

In Incident Command, sound choices rest on **business impact, real bottlenecks, and remaining capacity**—not a single RPS chart. After cutting impact, verify core flows recovered, drain backlog, step limits back up gradually, and fold lessons on quotas, retries, queues, runbooks, and drills into blameless postmortems.
