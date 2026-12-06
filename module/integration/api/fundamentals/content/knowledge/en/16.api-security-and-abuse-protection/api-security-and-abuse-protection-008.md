# Rate Limiting, Quotas, and Concurrency Limits

## 1. An API Can Have Remaining Quota and Still Need to Reject Requests

A partner calls an orders API to synchronize data:

~~~http
GET /v1/orders?status=PAID&pageSize=50 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Suppose the partner's integration plan carries three illustrative policies:

- **Rate:** sustained average up to **2 requests/second**, permitting a short burst up to **20 requests** via a token bucket.
- **Quota:** up to **10,000 usage units/day** across a defined group of operations.
- **Concurrency:** up to **8 in-flight requests** at the Orders API per tenant, within a published enforcement boundary.

These three limits address **three distinct risks**. A client might have made only 100 requests today—well under its 10,000 quota—yet suddenly send 500 requests in one second and hit rate limiting. Conversely, a client sending requests very slowly can still exhaust its daily quota and be rejected. A client keeping 8 heavy report queries running concurrently may stay well under requests/second while saturating all execution slots.

| Scenario | Rate | Period Quota | Concurrency | Likely Blocking Mechanism |
| --- | --- | --- | --- | --- |
| 500 requests in 1 second | Exceeds burst/rate | Remaining | May exceed | **Rate limiting** |
| All 10,000 daily units consumed | May be very low | Exhausted | May be low | **Usage quota** |
| 8 heavy tasks unfinished, 9th arrives | May be low | Plenty left | Full | **Concurrency limit** |
| 1 cheap request/sec, 2 concurrent tasks | Within bounds | Remaining | Within bounds | Likely accepted |

All numbers in this lesson are **hypothetical assumptions for learning design**, not universal thresholds for every API.

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**: request–response, HTTP data, errors, compatibility, security, reliability, and performance must be designed together. The lesson **"Rate Limiting, Quotas, and Concurrency Limits"** belongs to the chapter **Protecting APIs Against Untrusted Input and Traffic**. Its goal is protecting infrastructure from abuse, preventing a single caller from starving shared resources, and providing an error contract that integration clients can handle accurately.

**After this lesson, you will be able to:**

1. Distinguish **request rate**, **usage quota**, **concurrency cap**, **burst**, and **backpressure**.
2. Choose **limit keys** (IP, API client, user, tenant, route, resource) aligned with trust boundaries and fairness.
3. Explain fixed/sliding windows, token buckets, weighted costs, quota ledgers, and semaphores/leases.
4. Ensure **atomicity across multiple instances** so limits are not bypassed via races.
5. Design HTTP **429**, **503**, **`Retry-After`**, and error contracts that avoid client retry storms.
6. Coordinate limits with idempotency, timeouts, queues, background jobs, authorization, telemetry, and load testing.

> **Principle:** Rate limits protect **pacing**, quotas protect **total consumption budget**, and concurrency limits protect **how much work holds resources at one instant**. No single limit replaces all three.

## 2. Defining Each Mechanism and Unit of Measure

### 2.1. Rate Limiting — Bounding Arrival Pace

Caps the number of requests or cost units admitted within a time interval:

~~~text
Sustained rate: 2 requests / second
Burst capacity: 20 requests
~~~

Using a **token bucket** holding 20 tokens refilling at 2 tokens/second where each request costs 1 token allows a brief burst when full. However, **that does not automatically enforce a strict hard cap of 120 requests in every 60-second window**: the bucket lets callers spend accumulated tokens plus newly refilled ones.

**Units:** requests/second, requests/minute, weighted tokens/second, bytes/second, queries/second, etc.

### 2.2. Usage Quota — Total Allowance Over a Period

Quotas track cumulative consumption within a billing or operational window:

~~~text
Tenant A plan:
  10,000 request units / UTC day
  500,000 export units / billing month
~~~

A read might cost **1 unit** while a heavy export costs **100 units** if published in the contract. You must specify **which period, timezone, billable/metered conditions, and reset schedule** apply. Quotas need not count raw requests; they can count exported rows, processed bytes, model tokens, compute time, or confirmed business transactions.

### 2.3. Concurrency Limit — Bounding In-Flight Work

Caps how many requests/tasks may remain **unfinished simultaneously**, regardless of how slowly they arrived:

~~~text
Max concurrent order-export operations = 8 per tenant
~~~

Completing one request **frees a slot**; a 9th concurrent request may be rejected, wait in a bounded queue, or receive an operation ID for async execution.

**Units:** in-flight requests, active jobs, active database queries, open streams, worker slots, simultaneous connections. These units **differ**; capping 8 TCP connections does not equal 8 active business operations.

### 2.4. Backpressure — Signaling When the System Cannot Keep Up

**Backpressure** is how a component signals or throttles upstream callers to slow down or wait when downstream capacity saturates. Rate and concurrency limits help, alongside **bounded queues**, `429`/`503` signals, consumer pacing, deadlines, circuit breakers, or queued-job caps.

Never build an unbounded queue merely to avoid returning `429`/`503`: unbounded queues exhaust memory, spike tail latency, and trigger cascading timeouts.

## 3. Distinguishing Short-Term Limits from Long-Term Budgets

A concrete policy can combine multiple layers:

| Hypothetical Policy | Purpose | Scope |
| --- | --- | --- |
| 20-request burst, refill 2 tokens/s | Absorb short spikes | Per tenant + API group |
| 10,000 usage units per UTC day | Bound total budget | Per tenant |
| 8 active requests | Cap held resources | Per tenant + operation class |
| 100 global active export jobs | Protect worker cluster | Service-wide |
| 50 requests/s pre-auth by risk source | Curb scanning/bots | IP or preliminary fingerprint |
| 4 running export jobs per account | Ensure fairness | Principal/tenant |

**Never copy these table numbers into production** without measuring real workloads. Every policy must answer "who is bounded?", "what is counted?", "when does it reset?", and "how should the caller react when blocked?".

### 3.1. Soft Limits and Hard Limits

- **Hard limit:** refuses excess usage within the designed boundary.
- **Soft limit:** emits alerts, lowers priority, or permits controlled overage per policy.
- **Burst allowance:** absorbs short-term spikes while preserving long-term average rates.

Soft limits must be clearly documented. Never advertise "max 1,000 requests" while silently blocking unpredictably at varying thresholds with no observable rule.

### 3.2. Limits Can Stack

A single request may have to pass **every** layer:

~~~text
Global service protection
    AND tenant rate policy
    AND tenant daily quota
    AND principal/route policy
    AND active-operation concurrency cap
    AND authorization on resource
~~~

Passing one layer must never allow "routing around" another by swapping IPs, keys, or endpoints within the same policy scope. Evaluation order can be optimized to save compute, yet every mandatory layer must hold before side effects commit.

## 4. Choosing Limit Keys: Who Is Consuming Resources?

Systems expose multiple potential identifiers:

- **Source IP:** useful for unauthenticated traffic, though complicated by NAT, CGNAT, proxies, and IPv6 rotation.
- **API key / client ID:** useful for machine-to-machine callers, though one partner may hold multiple keys.
- **User / principal:** protects specific accounts, though one person may hold multiple sessions/devices.
- **Tenant / organization:** typically aligns with contracted customer quotas.
- **Route / operation class:** separates cheap `GET` calls from heavy exports/aggregations.
- **Target resource:** protects a hot SKU, account, or tenant from contention.
- **Global cluster:** prevents total overload even when every individual tenant stays inside its quota.

### 4.1. IP-Only Limits Can Be Unfair

Many legitimate corporate users share one egress IP. Capping an IP at 100 requests/minute allows one noisy user behind NAT to lock out everyone else. Conversely, attackers rotating IPs easily bypass IP-only checks.

**Solution:** pre-auth layers may use IP/ASN/fingerprints as risk signals, while post-auth enforcement must apply **client/tenant/principal** limits derived from verified identity.

### 4.2. Never Trust Arbitrary `X-Forwarded-For` Headers

Example:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.test
X-Forwarded-For: 203.0.113.42
~~~

If the server treats an Internet client's header as the true IP, callers can spoof it to evade IP rate limits.

Use forwarding headers only across a configured **trusted proxy chain**, stripping/overwriting untrusted headers at ingress. Some architectures use mTLS or gateway-authenticated context; never trust an Internet-supplied `X-Client-Id` header as verified identity.

### 4.3. Never Take `tenantId` from the Body to Select Quotas

~~~json
{
  "tenantId": "tenant-other",
  "externalOrderId": "P-42"
}
~~~

A caller-supplied body never proves tenancy. Quota scope must come from **verified authentication context**, contracts/subscriptions, or authoritative records—never letting callers bill usage to someone else's quota.

### 4.4. Limit Scopes Must Be Documented

Suppose a partner uses two API keys under one tenant. If the quota is **per tenant**, consumption must aggregate across both keys; if rate is **per client credential**, each key may have its own bucket per contract. To protect total tenant load, enforce a tenant-level gate in addition to per-key limits.

Rate and quota policies must pair with **least privilege**: tokens hold only needed scopes, and tenants cannot abuse access limits to bypass resource authorization. Limiters decide **when work may enter**; authorization decides **whether the caller is permitted to do it**.

## 5. Limit by Cost, Not Necessarily Raw Request Count

A `GET /health` and a `POST /v1/reports/export-all-orders` differ vastly in CPU, DB I/O, memory, duration, and downstream fan-out.

If every call costs one token, callers can overload the backend with a handful of ultra-expensive calls while staying far below the request-rate ceiling.

### 5.1. Weighted Rate / Cost

Illustrative policy:

| Operation | Example Cost Units |
| --- | ---: |
| `GET /v1/orders/{id}` | 1 |
| `GET /v1/orders?pageSize=50` | 2 |
| `POST /v1/orders:bulkValidate` | 5 |
| `POST /v1/reports/exports` | 20 |
| `GET /v1/jobs/{id}` | 1 |

A bucket with capacity 40 units refilling at 5 units/second can admit a 20-unit export when enough tokens exist, yet blocks back-to-back export floods.

Weight selection must be calibrated against **actual backend resource measurements**, not guesswork. Operations whose cost scales with input may require pre-execution cost estimation or body limits.

### 5.2. Bounding Input Size and Fan-Out

A query API might receive:

~~~http
GET /v1/orders?include=lineItems,paymentEvents&range=365d&pageSize=5000 HTTP/1.1
~~~

Even a single request can trigger massive queries. Combine:

- **Bounds on `pageSize` and time ranges**.
- **Maximum payload/body size** and JSON nesting depth.
- **Query complexity budgets** or weighted costs.
- **Backend concurrency** and timeouts.
- **Pagination / async exports** for heavy workloads.
- **Authorization** to prevent out-of-scope data reads.

Rate limiting **does not replace input validation or authorization**; it is a complementary layer.

## 6. Fixed Window Counters: Simple Yet Prone to Boundary Bursts

With a policy of **120 requests/minute** on fixed calendar minutes:

~~~text
Window: 10:00:00 - 10:00:59  -> max 120
Window: 10:01:00 - 10:01:59  -> max 120
~~~

A client can send 120 requests right before 10:01 and 120 requests right after 10:01—delivering nearly **240 requests in a few seconds** without exceeding either window's counter.

**Pros:** easy to implement, tiny state footprint, simple to explain for calendar quotas.

**Cons:** boundary bursts, clock-boundary alignment, and synchronized traffic spikes when many clients reset at once.

### 6.1. Sliding Window Log

Stores timestamps of individual requests within a rolling window, e.g., "at most 120 requests in any 60-second span."

~~~text
On each request:
    prune timestamps older than now - 60s
    count remaining requests in window
    if count < 120 -> append new timestamp and accept
    else -> reject
~~~

This yields intuitive semantics yet **costs more memory and operations**, especially on hot keys. Across distributed nodes, checking, counting, and appending must be atomic for hard caps.

### 6.2. Sliding Window Counter

Approximates a rolling window by weighting counters from the current and previous fixed windows by elapsed overlap. It shrinks state compared to logs yet remains an **approximation**, occasionally admitting or denying slightly differently than an exact sliding window. Document actual guarantees rather than claiming exact precision for an approximate algorithm.

## 7. Token Bucket: Balancing Sustained Pace and Bursts

Token buckets are widely used to balance **long-term sustained rate** with brief burst capacity.

State:

~~~text
capacity       = B  (maximum tokens)
refillRate     = r  (tokens per second)
tokens         = current tokens, 0..B
lastRefillTime = timestamp of last update
~~~

When a request costing **cost** tokens arrives:

~~~text
elapsed = max(0, now - lastRefillTime)
tokens = min(B, tokens + elapsed * r)

if tokens >= cost:
    tokens = tokens - cost
    ACCEPT
else:
    deficit = cost - tokens
    retryAfterSeconds = deficit / r
    REJECT

lastRefillTime = now
persist state atomically
~~~

This is **pseudocode**, not a production-complete implementation. You need a reliable clock source, fixed-point/rounding care, token-size bounds, TTLs, and atomicity.

### 7.1. Example: 2 Requests/Second, Burst 20

The bucket starts with **20 tokens**. The client immediately sends 18 requests with `cost=1`:

~~~text
Before: 20 tokens
After 18 successful requests: 2 tokens left
Next request costing 1: succeeds, 1 left
Next request costing 1: succeeds, 0 left
Immediate next request: rate limited
~~~

With no other traffic, after roughly **0.5 seconds** the bucket refills **1 token**, enough for one `cost=1` request (under continuous refill).

**Note:** `capacity=20` with `refill=2/s` does not impose a hard cap of 120 across every 60-second span. If a hard period cap is needed, pair it with a separate window quota/counter.

### 7.2. `Retry-After` Must Reflect Cost and Reality

If a request costs 5 tokens while the bucket holds 1 token at a 2 tokens/s refill rate, accumulating 4 more tokens takes **about 2 seconds** assuming no competing requests. Because concurrent callers can grab tokens first, `Retry-After` is **retry guidance**, not a guaranteed reservation.

### 7.3. Cost Exceeding Capacity

If an operation costs **50 tokens** while bucket capacity is only **20**, it can never succeed under that model. Policy must define how to handle this:

- Reject upfront and direct callers to a supported operation.
- Adjust cost/capacity appropriately.
- Route heavy tasks to a dedicated quota/queue.
- Never return a 100-year `Retry-After` for a request that can **never** succeed.

## 8. Leaky Bucket, GCRA, and Output Pacing

**Leaky bucket** models a queue/bucket draining at a bounded rate to smooth traffic bursts. **GCRA (Generic Cell Rate Algorithm)** tracks the theoretical arrival time using a single virtual-schedule variable plus tolerance to express rate and burst with minimal state.

Each algorithm brings trade-offs:

| Algorithm | Strengths | Watchouts |
| --- | --- | --- |
| Fixed window | Simple counters, easy operations | Boundary bursts |
| Sliding log | Exact rolling window control | Higher memory/storage cost |
| Sliding counter | Low overhead, approximates rolling window | Approximation error |
| Token bucket | Controlled bursts plus sustained rate | Not automatically a hard period quota |
| Leaky bucket / pacing | Smooths outbound flow | Queuing adds latency |
| GCRA | Rate/burst with minimal state | Harder to explain if policy is unclear |

You do not need the same algorithm at every layer. A gateway can run a per-client token bucket while the backend enforces bounded queues and a global concurrency cap on an expensive resource pool.

## 9. Quotas: Time-Bounded Usage Budgets and Accounting

A quota differs from rate in that it can run out **even when requests arrive very sparsely**.

Example product policy:

~~~text
Quota name: daily_order_read_units
Scope: tenant
Limit: 10,000 units
Period: UTC day 00:00 - 23:59:59...
Cost: GET /orders/{id} = 1 unit
      GET /orders list = 2 units
Reset: start of next UTC day
~~~

### 9.1. Quotas Must Specify What Counts

Questions to settle explicitly:

- Do requests returning **`400`/`401`/`403`** consume usage?
- Do **`429`**-rejected requests consume usage?
- Do **`5xx`**, timeouts, or caller cancellations consume usage?
- For async operations, is usage metered at **job acceptance** or **job completion**?
- Do retries with the same **`Idempotency-Key`** consume usage again?
- Does a query returning 0 items cost the same as a normal query?
- Is usage based on actual returned bytes/rows or upfront cost estimates?

There is no universal rule across all APIs; these are **contract terms and usage/billing semantics**. Define them explicitly to prevent disputes and double charging.

### 9.2. Periods and Timezones

If quotas reset at **UTC midnight**, state that explicitly. If they align with a **tenant's billing cycle**, specify the subscription anchor date and timezone. Never compute quota periods from the client's local clock.

### 9.3. Quotas Are Not Necessarily Billing

Quotas can serve purely as technical protection or plan tiers without per-unit billing. Conversely, usage-based billing usually requires a dedicated ledger with higher durability and auditability than an in-memory rate-limit cache.

**A Redis counter fine for request throttling is not automatically an auditable billing ledger.**

### 9.4. Prolonged Quota Exhaustion

When a monthly quota is depleted, returning `429 Too Many Requests` can still fit many API policies; some products return `403` with `QUOTA_EXHAUSTED` or a plan-status error. What matters is a **machine-readable error code** and remediation guidance: wait for reset, upgrade plan, or contact an admin—never encourage per-second retries when days remain before reset.

## 10. Protecting Quotas Under Contention: Atomic Updates

A dangerous pattern:

~~~text
used = SELECT used_units
if used + cost <= quota:
    UPDATE used_units = used + cost
    ALLOW
~~~

Two concurrent requests reading `used=9,999` against a `10,000` quota (each `cost=1`) can both pass the check if non-atomic, overshooting the limit—or lost updates can undercount usage.

### 10.1. Conditional Updates in Transactions

PostgreSQL-style example:

~~~sql
UPDATE quota_period
SET used_units = used_units + :cost
WHERE tenant_id = :tenant_id
  AND period_id = :period_id
  AND :cost > 0
  AND used_units <= limit_units - :cost
RETURNING used_units, limit_units;
~~~

With proper transaction isolation and database semantics, **quota validation and increment happen in one atomic statement**. When zero rows return, distinguish missing quota rows from exhausted quotas per policy.

Ensure `period_id` derives from trusted server time, enforce uniqueness/indexes, and guard against negative or overflowing counters. Run quota updates inside the same transaction/constraints when coupled with a database mutation.

### 10.2. Reserve Then Commit Usage

For heavy operations whose final cost is unknown upfront:

~~~text
1. Estimate maximumCost or reservationCost.
2. Atomically reserve units in the quota ledger.
3. Accept the operation with a durable operationId.
4. Upon completion: commit actualCost and refund unused remainder per policy.
5. On crash/timeout: reconcile reservations against operation state.
~~~

**Never refund quota twice** if workers receive duplicate completion events. Use operation IDs and idempotent usage transitions.

### 10.3. Reservations Risk Indefinite Quota Lockup

If a job stalls, reserved quota can stay pinned. Use TTLs/leases, reconciliation, refund policies, and auditing. However, **never blindly refund on lease expiry if the job might still be running and incurring costs**. Workflows must distinguish stopped, unknown, and completed states.

## 11. Concurrency Limits: Active Resource-Holding Tasks

Rate limiting counts **arrivals over time**, whereas concurrency limiting counts **unfinished work in flight**.

Example `maxInFlight=8` per tenant:

~~~mermaid
sequenceDiagram
    participant C as Tenant client
    participant G as Concurrency gate
    participant W as Worker / backend
    C->>G: 8 long requests
    G->>W: Grant slots to 8 requests
    Note over G,W: 8 slots occupied
    C->>G: 9th request
    G-->>C: Reject or bounded-queue
    W-->>G: One request finishes
    Note over G: Release 1 slot
    C->>G: Next request
    G->>W: New slot granted
~~~

### 11.1. Atomic Semaphores / Counters

Pseudocode:

~~~text
acquire(tenantKey):
    atomically:
        if activeCount >= maxActive:
            REJECT
        else:
            activeCount += 1
            return PERMIT

try:
    executeWork()
finally:
    releaseExactlyOnce(PERMIT)
~~~

`try/finally` releases within a single healthy process, yet fails when workers crash or networks partition. Multi-instance deployments need **leases/tokens/expirations** with recovery mechanisms.

### 11.2. Leases and Fencing to Prevent "Ghost" Slots

If a worker crashes before releasing its slot, the counter remains permanently stuck at max. **Leases with TTL and heartbeats/renewals** mitigate leaked slots. Yet once a lease expires, the original slow worker might still be alive and attempt writes.

Therefore:

- Enforce contract deadlines and cancellation in workers.
- Align lease expiry with heartbeats and realistic execution durations.
- When operations can perform conflicting writes, use **fencing tokens/epochs** or data-layer guards to block stale workers after lease loss.
- Make releases **idempotent** and ensure one worker cannot release another's slot.
- Back permits with a distributed store supporting atomic compare-and-set or reliable leasing.

**In-flight counting controls capacity; it does not replace transactions, ownership checks, or business side-effect guards.**

### 11.3. Placing Concurrency Caps at Multiple Points

Caps can apply:

- **Per tenant:** cross-customer fairness.
- **Per route:** stops heavy exports from starving order `GET`s.
- **Per downstream service:** bulkheads protecting Inventory/Payment.
- **Per database connection pool:** avoids excessive queries queuing on connections.
- **Global:** caps cluster-wide active load.

If a cap lives **in local instance memory**, three replicas each set to `cap=8` allow up to **24 concurrent** calls, not a tenant-wide hard cap of 8. Enforcing a cluster-wide per-tenant cap requires distributed coordination or deterministic tenant routing.

## 12. Bounded Queues, Slot Waiting, or Fast Rejection?

When concurrency slots are full, three patterns are common:

| Strategy | Behavior | When Suitable |
| --- | --- | --- |
| **Reject fast** | Return `429`/`503` by cause | Interactive APIs needing low latency when clients back off |
| **Bounded waiting queue** | Short wait with deadline and queue cap | Small bursts with predictable service times |
| **Async operation** | Create job resource, return `202` + `statusUrl` | Long-running tasks unsuitable for open HTTP connections |

### 12.1. Bounded Queues Must Have Deadlines

If the backend takes 10 seconds/request, queuing 10,000 requests creates massive wait times and memory pressure. Configure:

~~~text
maxActive = 8
maxQueued = 32
maxQueueWaitMs = 500
requestDeadlineMs = 5000
~~~

These are examples; measure real p95/p99 latency and SLOs. Requests exceeding queue deadlines must exit cleanly and release state rather than silently running later when the contract is synchronous HTTP.

### 12.2. `202` Does Not Mean the Job Finished

~~~http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job_42
Content-Type: application/json

{
  "jobId": "job_42",
  "state": "queued",
  "statusUrl": "/v1/jobs/job_42"
}
~~~

**`202 Accepted`** means the request was accepted for processing, **not guaranteed to succeed**. To honor the contract, the server must durably enqueue or record the job per published guarantees. `GET` job-status endpoints still require auth, authorization, and rate limits.

### 12.3. Never Hide Overload Behind Unbounded Queues

An unbounded queue makes the API return "accepted" for far more work than it can finish, inflating costs, causing downstream timeouts, and losing data when queues overflow. **Admission control** must accept or reject before committing side effects.

## 13. Relationship with Latency and Backend Capacity

In steady state, average in-flight work relates to throughput and latency via **Little's Law**:

\[
L = \lambda \times W
\]

where **L** is the average number of requests in the system, **λ** is completed throughput per second, and **W** is average time spent inside the measured boundary.

Illustrative example:

~~~text
Throughput = 40 requests/second
Average duration = 0.2 seconds
Average in-flight ≈ 40 * 0.2 = 8
~~~

This describes steady-state **averages**, not a guarantee that `maxConcurrent=8` handles bursts or p99 latency. If a few requests take 5 seconds, tail concurrency spikes even while averages look low.

### 13.1. A Single Request Can Hold Multiple Resource Types

Slow requests can pin:

- DB connections or transaction locks.
- HTTP sockets and streams.
- Worker threads or event-loop slots.
- Memory/CPU for deserialization, sorting, or compression.
- Downstream connection pools.
- Resource leases or distributed locks.

Base concurrency limits on **real bottlenecks**, not just CPU core counts.

### 13.2. Concurrency Does Not Equal Throughput

A cap of 100 in-flight requests does not promise 100 requests/second. If each call takes 10 seconds, steady-state throughput tops out around 10 requests/second given ample demand and suitable service threading.

Conversely, a fast service can sustain thousands of requests/second with only a few dozen in-flight requests.

### 13.3. Rate Limits Do Not Cure Slow Requests

Even if an endpoint receives very few requests, calls running for minutes each at 10 requests/minute can accumulate **dozens of concurrent in-flight tasks**. Use deadlines, concurrency caps, and async jobs—not request-window counts alone.

## 14. Distributed Limits: Multiple Instances Must Coordinate Counting

Suppose Orders API runs three replicas:

~~~text
Instance A: local counter = 10
Instance B: local counter = 10
Instance C: local counter = 10
~~~

If each replica permits **10 requests/second per tenant**, the tenant can push up to **30 requests/second** depending on load balancing, violating a cluster-wide limit of 10.

### 14.1. State Distribution Strategies

| Strategy | Pros | Risks / Costs |
| --- | --- | --- |
| **Local counters** | Very fast, simple | Enforces per instance only, not cluster-wide hard caps |
| **Central atomic store** | Shared state, straightforward per-tenant limits | Network latency, hot keys, store availability |
| **Tenant sharding** | Consistent single counting point per tenant | Hot tenants, complex routing/failover |
| **Local leases / budget allocation** | Fewer central calls, scales well | Bounded over-allocation/error on failover |
| **Database transactional ledger** | Strong accuracy/auditability for hard quotas | Higher latency/contention than in-memory counters |
| **Gateway + backend limits** | Stops floods early and protects deep dependencies | Must avoid scope confusion or double-counting |

### 14.2. Check-Then-Increment Must Be Atomic

Insufficient:

~~~text
value = redis.GET(key)
if value < limit:
    redis.SET(key, value + 1)
    ACCEPT
~~~

Two instances can read a low value simultaneously and both accept. Use **atomic increment + condition/TTL**, transactional scripts (such as Redis Lua), compare-and-swap, or store-guaranteed primitives.

For token buckets, **refill + cost check + consume + state write** must execute atomically against a single consistent clock. Writing timestamps from unsynchronized app-node clocks causes drift.

### 14.3. Keys and TTLs Must Match Policy

Logical key examples:

~~~text
ratelimit:tenant:<tenant-hash>:orders-read
quota:tenant:<tenant-hash>:daily:2026-11-27
concurrency:tenant:<tenant-hash>:exports
~~~

Key names are illustrative. Avoid putting raw tokens or PII into keys or metric labels unnecessarily. Counter TTLs must span the active window accurately without retaining inactive tenant state indefinitely.

### 14.4. Fail-Open or Fail-Closed When the Limiter Store Is Down?

When a shared limiter store becomes unreachable, a system may choose:

- **Fail-closed:** reject strictly capped operations; preserves budgets at the expense of availability.
- **Controlled fail-open:** fall back temporarily to local instance caps or deprioritize traffic on low-risk `GET`s with bounded overage.
- **Degraded mode:** serve only cheap endpoints, switch to backup quotas, or reject expensive operations.

No single choice fits every endpoint. **Hard financial quotas and sensitive APIs** demand stricter choices than public catalog reads. Fail-open must never disable authentication, authorization, or business invariants.

Operational docs should specify **allowable degradation overage** and reconciliation procedures where permitted.

## 15. Request Admission Flow: Enforce Limits Before Side Effects

An order-creation endpoint's protective boundaries:

~~~mermaid
flowchart TD
    C["Client sends request"] --> P["Ingress: TLS, body size, pre-auth abuse checks"]
    P --> A["Authenticate caller and resolve trusted tenant"]
    A --> R["Load policy: tenant, route, subscription"]
    R --> L{"Rate budget available?"}
    L -->|No| E429["429 + pacing guidance"]
    L -->|Yes| Q{"Period quota remaining?"}
    Q -->|No| EQ["QUOTA_EXHAUSTED per contract"]
    Q -->|Yes| S{"Concurrency slot free?"}
    S -->|No| EB["429/503 or bounded queue"]
    S -->|Yes| D["Process domain & downstream"]
    D --> M["Commit/meter usage per policy"]
    M --> F["Release slot; respond"]
~~~

This flow is a **logical model**, not a rigid sequence mandated for every production stack. Resource authorization still runs where needed; some systems place concurrency gates before quota checks so queued/rejected calls do not reserve quota. What is mandatory is **consistent enforcement with zero side effects outside contracted bounds**.

### 15.1. Defining When a Request Is "Accepted"

For a side-effecting `POST`, distinguish:

1. **Received:** proxy read the bytes.
2. **Authenticated:** caller/tenant verified from trusted source.
3. **Admitted:** passed limits and allowed to start execution.
4. **Committed:** business side effect persisted successfully.
5. **Responded:** caller received the HTTP response.

**Admitted does not mean committed**, and committed does not guarantee the caller received the response. Metering, quotas, and idempotency must define **which milestone consumes usage**.

### 15.2. When Quota Was Reserved Yet No Concurrency Slot Is Available

If a request reserves quota first and is later denied by a concurrency gate, **refund/release** per policy—otherwise repeated `429` rejections drain quota without doing business work.

Never blindly refund if a worker committed a side effect whose response was lost. Operation IDs and usage states prevent **double charging** and **double refunding**.

### 15.3. Limit Enforcement Must Be Authoritative

A client UI can throttle itself for smoother UX, yet **client-side throttling cannot protect an API from untrusted callers**. Gateways/backends must enforce policies from trusted state rather than trusting a client-sent `"remaining=100"`.

## 16. HTTP Error Contract: `429`, `503`, `Retry-After`, and RateLimit Fields

### 16.1. `429 Too Many Requests` for Caller-Triggered Limits

**`429 Too Many Requests`** (RFC 6585) generally applies when a caller sends too many requests under policy.

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3
Cache-Control: no-store
X-Request-Id: req_rate_42

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "requestId": "req_rate_42"
}
~~~

**`Retry-After: 3`** advises waiting around **3 seconds** before retrying; it does not guarantee acceptance afterward. Other callers may consume tokens or policies may change in the meantime.

### 16.2. `503 Service Unavailable` for Service-Wide Overload

When the **entire service** is overloaded or temporarily unable to accept work, **`503 Service Unavailable`** is generally appropriate:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 10
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/capacity-unavailable",
  "title": "Service temporarily unable to accept more work",
  "status": 503,
  "code": "CAPACITY_UNAVAILABLE"
}
~~~

Not every concurrency cap **must** return `503`. If the cap is a **per-tenant contracted limit**, `429` can fit better. If shared backend capacity is saturated despite the caller staying within tenant limits, `503` reflects the true cause. What matters is **consistent classification so clients apply the right backoff**.

### 16.3. Exhausted Quotas Can Be Long-Lived

Example when daily quota runs out:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/quota-exhausted",
  "title": "Current period quota exhausted",
  "status": 429,
  "code": "QUOTA_EXHAUSTED",
  "resetAt": "2026-11-28T00:00:00Z",
  "action": "WAIT_FOR_RESET"
}
~~~

`resetAt` and `action` are extensions in this example contract, not required RFC 9457 Problem Details fields. For **non-resetting subscription caps**, `action` might be `UPGRADE_PLAN` or `CONTACT_ADMIN`, discouraging rapid retries.

Some APIs return `403` for fixed plan limits tied to contract terms. Choose status per product semantics and document it; **never reuse `QUOTA_EXHAUSTED` for both a 1-second rate burst and a monthly budget if clients must react differently**.

### 16.4. Two Formats for `Retry-After`

Per HTTP semantics, `Retry-After` can be:

~~~http
Retry-After: 5
~~~

or:

~~~http
Retry-After: Sat, 28 Nov 2026 00:00:00 GMT
~~~

The first is **delta-seconds**; the second is an **HTTP-date**. Clients must parse both formats rather than assuming every integer or date is epoch seconds.

### 16.5. RateLimit Fields in HTTP

**RFC 9333 — RateLimit Fields for HTTP** describes fields such as:

~~~http
RateLimit-Limit: 120
RateLimit-Remaining: 0
RateLimit-Reset: 30
~~~

These values **only illustrate one specific policy**, not a mandatory contract for every API. Under RFC 9333, **`RateLimit-Reset`** represents a duration in seconds, **not a Unix timestamp**. **`RateLimit-Remaining`** reflects available units under the described policy; with multi-window or weighted policies, adhere strictly to implemented semantics rather than emitting arbitrary estimates.

These fields aid client scheduling, though **servers are not required to publish every internal limit**, and remaining counts are never atomic reservations for future calls. When both `Retry-After` and `RateLimit-Reset` are present, clients should treat `Retry-After` as the primary retry-delay signal; concurrent callers can still alter availability before the next try.

### 16.6. Responses Can Originate from Different Layers

The gateway may emit `429` before reaching the backend; the service may emit `503` when DB pools fill; queues may reject jobs at capacity. Clients **must not assume every `429`/`503` shares the exact same JSON schema** unless gateways and proxies are explicitly configured to match the contract.

When bodies are HTML or empty, clients must fall back to **HTTP status and headers** gracefully instead of crashing on JSON parsing.

## 17. Designing Client Behavior: Backoff, Jitter, and Retry Budgets

Server-side rate limiting only helps if clients do not immediately hammer the API with thousands of retries.

### 17.1. Controlled Retry Workflow

A client SDK can follow:

~~~text
if response.status == 429:
    read Retry-After if valid and within policy
    otherwise compute exponential backoff
    add jitter to avoid synchronized retry
    respect overall deadline / maximum attempts
    retry only if request can be repeated safely

if response.status == 503:
    consider server Retry-After
    inspect operation type and idempotency
    never assume a write definitely did not commit

if error.code == QUOTA_EXHAUSTED:
    do not retry every second before the known reset
    follow account/plan or reset guidance
~~~

### 17.2. Exponential Backoff with Jitter

Example starting at **0.5 seconds**, doubling per attempt up to an **8-second** ceiling, plus controlled randomization:

~~~text
attempt 1: backoff base 0.5 seconds
attempt 2: backoff base 1 second
attempt 3: backoff base 2 seconds
attempt 4: backoff base 4 seconds
attempt 5+: backoff base <= 8 seconds

actualWait = randomized wait according to chosen jitter policy
~~~

This illustrates an algorithm, not a universal policy. If a valid `Retry-After` is present, respect it so retries **do not fire early**; still enforce **deadlines and retry budgets** instead of stalling a request for hours.

### 17.3. Avoiding Synchronized Retry Storms

If 1,000 clients receive `429` with `Retry-After: 5`, retrying simultaneously creates another spike. **Jitter** spreads retries out. Consider **client-side token buckets**, local concurrency caps, and shared quota coordination across an application's worker pool.

### 17.4. Distinguishing Retryable Errors

- **`429` rate:** slow down per `Retry-After`/budget.
- **`429` monthly quota:** wait for reset or upgrade; early retries are futile.
- **`503` overload:** bounded retries when safe; distinct from caller-caused `429`.
- **`401` invalid token:** refresh/obtain token with right issuer/audience/scope; never blindly retry stale credentials.
- **`403` unauthorized:** needs permission grant; backoff will not fix it.
- **`400`/`422` invalid input:** fix request rather than resending unchanged payloads.

**HTTP status is a signal; error code and operation contract dictate the actual action.**

## 18. Idempotency: Retried Writes Must Not Cause Duplicate Side Effects

Rate limiting and idempotency do not replace each other.

A partner creates an order:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: partner-a-ord-42

{
  "externalOrderId": "P-42",
  "customerId": "cus_8"
}
~~~

If the request commits before the response drops, the client sees a timeout and retries. **A timeout does not prove the server never processed it.** Generating a new `Idempotency-Key` on retry risks creating a duplicate business order.

### 18.1. Keep the Same Intent Across Retries

Required policies:

- **Same `Idempotency-Key` + same payload/intent** deduplicates or replays the prior outcome/status per contract.
- **Same key + different payload** fails with a stable conflict code.
- **`RequestId`** may vary per HTTP attempt, unlike **`Idempotency-Key`**.
- **Quota metering** must specify whether the same intent counts once or per attempt; avoid race-induced double charging.
- **Rate limiters** may count every HTTP attempt to protect infrastructure, which **differs** from business-operation billing/usage quotas.

### 18.2. Enforce Limiters Before Side Effects When `429` Promises Zero Execution

If the contract promises **`429` means the request was not accepted to cause side effects**, place the admission gate early enough so no downstream branch commits before `429` is returned.

In multi-tier architectures, a downstream `429` after partial upstream writes may require compensation or reconciliation. **Never assume every `429` guarantees zero mutations across all tiers** unless the architecture enforces and documents that guarantee.

### 18.3. Deduplicating Quotas for Async Jobs

A job-creation request with an `Idempotency-Key` might retry 3 times. Once the service creates `job_42`, all retries must resolve to that same job per contract rather than spawning three jobs and deducting quota thrice.

This requires **unique operation keys, atomic claims, `IN_PROGRESS`/`COMPLETED` states, and an idempotent usage ledger**—not merely a gateway request counter.

## 19. Fairness: Preventing Noisy Neighbors and Controlled Prioritization

A large tenant sending 1,000 requests/s can starve small tenants if both share a single global pool. Per-tenant limits help fairness, alongside **service ordering and priority**.

### 19.1. Global Layer Plus Per-Tenant Layer

~~~text
Global cap: prevents cluster-wide overload
Per-tenant cap: stops Tenant A from monopolizing capacity
Per-operation cap: stops heavy reports from slowing order GETs
Per-downstream cap: protects DBs and dependencies
~~~

Systems can apply **weighted fair queuing**, per-tenant queues, or reserved capacity for critical operations—while ensuring higher-paying customers cannot crash shared infrastructure.

### 19.2. Hot Keys and Contention

If every request from a massive tenant increments one distributed cache key, that key becomes a bottleneck. Options include:

- Sharding/partitioning quotas with calculated budget splits.
- Local batch leases with bounded overage and reconciliation.
- Separating global and per-tenant limiters architecturally.
- Using stores/algorithms optimized for atomic operations.
- Measuring limiter latency and retries under backend contention.

**Never promise an exact hard cap** if a distributed lease model allows bounded overages during failover or split-brain. Document the actual guarantee level.

### 19.3. One Customer Holding Multiple Keys

When quotas are per-tenant while rates are per-API-key, a tenant may legitimately spread load across keys. Still, the global tenant gate must cap total budget. Never let creating extra credentials multiply contracted quotas unintentionally.

## 20. Rate Limiting Is One Defense Layer, Not Complete Security

Request throttling reduces:

- Credential stuffing and brute force.
- Resource ID scanning and enumeration.
- Account/OTP spam.
- Unauthorized scraping of public data.
- CPU/DB exhaustion from repeated queries.
- Retry storms from buggy clients.
- Floods against payment or email-sending endpoints.

Yet it **does not replace**:

- Authentication and authorization.
- Object-level access control (stopping BOLA/IDOR).
- Input validation and JSON/body size limits.
- CSRF/CORS policies where applicable.
- Edge WAF/bot detection and DDoS mitigation.
- Idempotency, transactions, and business invariants.
- Multi-dimensional behavioral/velocity abuse detection.
- Secret management and auditing.

### 20.1. Sensitive Endpoints Need Tailored Policies

Login/OTP endpoints may limit by **IP + normalized/hashed account identifier + device risk + tenant**, paired with anti-enumeration policies. Avoid returning `"this email has exactly 3 attempts left"` if that confirms account existence.

Public read APIs may permit higher rates while still enforcing global resource bounds.

### 20.2. Never Leak Excessive Details in Rate-Limit Errors

If an unauthenticated or invalid-token call receives **`RateLimit-Remaining` of an internal tenant** before auth runs, it leaks tenant/quota details. Expose usage data only to authorized callers per policy.

### 20.3. Abuse Prevention vs. Hurting Legitimate Clients

Overly tight limits or poorly scoped buckets spike `429` errors, prompting aggressive SDK retries that degrade availability. Measure baseline traffic, announce policy updates, and offer clean quota-increase paths for authorized integrations.

## 21. Where to Place Limiters: CDN, Gateway, Service, or Downstream?

~~~mermaid
flowchart LR
    C["Client"] --> E["Edge / CDN / WAF"]
    E --> G["API gateway"]
    G --> A["Orders API"]
    A --> DB["Database"]
    A --> D["Inventory / Payment"]
    E -.-> LE["Filter floods and unauthenticated traffic"]
    G -.-> LG["Rate by credential/tenant/route"]
    A -.-> LA["Business quotas and operation costs"]
    DB -.-> LD["Connection pool / query concurrency"]
    D -.-> LB["Downstream bulkheads"]
~~~

### 21.1. Early Rejection Helps, Yet Is Not Enough

Edge and gateway layers shed huge request volumes before hitting DB connections, yet only the application domain knows an **export request's** real business cost or whether an action already committed.

**Gateway rate limiting** and **service quota metering** can share the same principal while avoiding miscounting when multiple layers inspect one request without unified rules.

### 21.2. Bulkheads and Circuit Breakers Differ from Limiters

- **Bulkheads:** partition pools/concurrency by dependency/workload so one failure stays isolated.
- **Circuit breakers:** temporarily halt calls to failing dependencies per policy to relieve load.
- **Rate limiters:** govern request/cost pacing.
- **Concurrency limiters:** govern active in-flight tasks.

A circuit breaker may immediately return `503` even while a tenant has full rate/quota remaining. A full bulkhead can fail capacity checks without violating per-second rate. Clients need distinct error codes when recovery actions differ.

### 21.3. Identifying Which Layer Rejected the Request

Standardize propagation:

- **`X-Request-Id`/`traceId`** linking gateway and backend.
- **Problem Details** or safe fallback for proxy-generated errors.
- Never forward raw internal stack traces or hosts.
- Preserve origin **`Retry-After`** across gateways rather than stripping it.
- Metrics separating `rejected_by_edge`, `rejected_by_tenant_rate`, `rejected_by_quota`, `rejected_by_concurrency`, and `rejected_by_overload`.

## 22. Observability: Measuring Limiters, Quotas, and Side Effects

Watching HTTP `429` rates alone is insufficient. A limiter might appear "healthy" while limiter-store latency spikes, queues back up, or clients retry relentlessly.

### 22.1. Useful Metrics and Events

| Metric / Event | Purpose |
|---|---|
| `admission_requests_total` by decision/reason | Counts `ACCEPT`/`REJECT` by limit type |
| `rate_limit_rejections_total` | Spots bursts, bots, mispaced SDKs |
| `quota_units_used` / `reserved` / `refunded` | Reconciles usage quotas per policy |
| `quota_exhausted_total` | Highlights customers near/at budget exhaustion |
| `concurrency_inflight` | Tracks occupied slots per pool/workload |
| `concurrency_wait_time` | Monitors queue delays ahead of processing |
| `queue_depth` / `queue_rejections` | Detects failing backpressure |
| `limiter_store_latency` / `errors` | Flags when the limiter store becomes a bottleneck |
| `retry_attempts` / `retry_amplification` | Detects retry storms |
| `backend_cpu`/`memory`/`db_pool` | Verifies limits genuinely protect resources |
| `p95`/`p99` request latency | Tracks impact on client SLOs |
| `idempotency_replays` / `usage_reconciliation` | Prevents double processing and double charging |

### 22.2. Keep Metric Labels Low-Cardinality

Never put **raw tokens**, **`requestId`**, **`userId`**, or individual **`tenantId`** values into per-request metric labels: it explodes cardinality and risks leakage. Use **plan tier**, **route template**, **reason category**, and **operation class**. Use authorized, retention-bounded logs/traces when investigating specific tenants.

### 22.3. Safe Logging on Limit Rejections

~~~json
{
  "timestamp": "2026-11-27T09:00:00Z",
  "event": "admission_rejected",
  "route": "GET /v1/orders",
  "limitType": "RATE",
  "policyId": "orders-read-standard",
  "decision": "REJECTED",
  "requestId": "req_rate_42",
  "retryAfterSeconds": 3
}
~~~

This example omits `Authorization` and raw bodies. `policyId` is an internal identifier; if callers do not need internal algorithm/tier names, omit internal metadata from public responses.

### 22.4. Alerting on User Experience

A `429` spike may indicate client abuse, yet can also mean **an overly tight policy rollout** or **service errors driving client retries**. Monitor acceptance rates, user impact, top rejection reasons, downstream saturation, queue wait times, and recent config changes near incidents.

## 23. Performance, Reliability, and Degradation Modes

### 23.1. The Limiter Must Not Become the New Bottleneck

If every request makes round trips to central Redis or SQL for quota checks, that store's latency and connections sit on the critical path. Therefore:

- Tier limits cleanly across edge, local, and central stores.
- Budget limiter latency with timeouts and policy fallbacks.
- Bound key counts and state TTLs.
- Shard hot keys or lease budgets where needed.
- Benchmark p95/p99 latency at full expected production load.
- Avoid multiple network round trips when one atomic check-and-consume suffices.

### 23.2. Guard Against Key Explosion

Attackers can send millions of fake API keys, spoofed IPs, or random headers to bloat limiter state. Control key creation:

- Create **per-principal quota state** only after identity authentication.
- Bound key cardinality and TTLs at pre-auth layers.
- Never let untrusted caller forwarding headers mint unbounded keys.
- Restrict length/format and exclude PII from keys.
- Monitor new key rates, memory, and cache evictions.

### 23.3. Races, Failover, and Multi-Region

An active-active multi-region deployment can receive concurrent requests against one tenant quota. Independent regional counters without strong synchronization let **global usage exceed limits** by replication lag. Options:

- Authoritative central ledger with appropriate consistency.
- Pre-allocated regional budgets with bounded overage.
- Home-region routing per tenant.
- Documented eventual quota enforcement where policy permits.

**Never promise strict global hard caps** when the architecture provides only eventual consistency.

### 23.4. Store Outages and General Overload

During limiter-store downtime, fallback modes must separate low-risk reads from costly/billing/side-effecting writes. Never open unlimited admission that crushes the DB, nor unconditionally throw unrecoverable `500`s when an approved degraded policy exists.

### 23.5. Tune Limits Based on Data

Measure peak RPS, burst distributions, backend CPU/DB I/O, dependency capacity, p99 latency, `429` rates, retries, and inter-tenant fairness. Test with realistic **mixed multi-tenant + multi-operation** traffic rather than a single trivial `GET` benchmark.

## 24. OpenAPI 3.1: Documenting Predictable Limits and Errors

Abbreviated contract for the Orders API:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrdersPage:
      type: object
      required: [items, nextCursor]
      properties:
        items:
          type: array
          items:
            type: object
            required: [id]
            properties:
              id:
                type: string
        nextCursor:
          type: [string, 'null']
    PublicProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
        resetAt:
          type: string
          format: date-time
        action:
          type: string
paths:
  /v1/orders:
    get:
      summary: List orders
      security:
        - bearerAuth: []
      description: >
        Rate, quota, and concurrency limits apply per tenant,
        plan, and operation policy. Specific thresholds may vary
        according to published plans.
      x-example-rate-limit-policy:
        scope: tenant
        sustainedRateRequestsPerSecond: 2
        burstCapacityRequests: 20
        maxConcurrentRequests: 8
      parameters:
        - in: query
          name: pageSize
          schema:
            type: integer
            minimum: 1
            maximum: 200
            default: 50
      responses:
        '200':
          description: A page of authorized orders.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrdersPage'
        '401':
          description: Missing or invalid credentials.
        '403':
          description: Insufficient permissions.
        '429':
          description: Caller rate or quota limit exceeded per policy.
          headers:
            Retry-After:
              description: Delay seconds or HTTP-date if provided.
              schema:
                type: string
            RateLimit-Limit:
              description: RateLimit field if published by service.
              schema:
                type: string
            RateLimit-Remaining:
              description: RateLimit field if published by service.
              schema:
                type: string
            RateLimit-Reset:
              description: RateLimit field if published by service.
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
        '503':
          description: Service temporarily overloaded or unavailable.
          headers:
            Retry-After:
              description: Advisory wait time if provided.
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
~~~

**`x-example-rate-limit-policy`** is an **illustrative custom OpenAPI extension**, not a mandatory OAS 3.1 property. Keep documented values synchronized with deployed policies for public docs. APIs may withhold exact thresholds on sensitive anti-abuse endpoints.

### 24.1. What OpenAPI Can Describe

- Endpoints, scopes/auth schemes, and query parameters.
- `429`/`503` responses and Problem Details schemas.
- `Retry-After` and RateLimit headers when genuinely supported.
- How clients distinguish `RATE_LIMIT_EXCEEDED`, `QUOTA_EXHAUSTED`, and `CAPACITY_UNAVAILABLE`.
- High-level burst/rate/quota policies and contract versioning.

### 24.2. What OpenAPI Cannot Prove by Itself

- Atomicity of token buckets/counters across replicas.
- Semaphore lease recovery upon crashes.
- Double-charge-free quota ledgers and billing.
- Retries producing zero duplicate side effects.
- Limits actually protecting DBs when downstreams stall.
- Zero tenant/quota leakage ahead of authentication.
- Failover/multi-region honoring promised accuracy.

Implementation, operational runbooks, and live load/fault testing are still mandatory.

## 25. Hands-On with curl: Inspecting Limit Signals

`api.example.test` is illustrative only. When testing authorized staging/lab environments, avoid blasting thousands of requests against live services without an approved load-test plan.

### 25.1. Viewing Status, Headers, and Body

~~~bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/orders?pageSize=10'
~~~

Supply tokens via secure secret management when required; never commit `Authorization` secrets into documentation or shared scripts.

### 25.2. Extracting HTTP Status and Timing

~~~bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} time=%{time_total}s\n' \
  'https://api.example.test/v1/orders?pageSize=10'
~~~

Sample output:

~~~text
status=429 time=0.021s
~~~

A **fast `429`** often suggests gateway rejection ahead of DB queries, yet latency alone cannot prove which layer blocked it. Use authorized `requestId`/traces to confirm.

### 25.3. Checking `Retry-After`

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED"
}
~~~

Clients must parse `Retry-After` and apply reasonable deadlines and jitter. Never parse responses as JSON when `Content-Type` differs or bodies are empty.

### 25.4. Never Load-Test with Infinite Loops

Load testing requires:

- Authorized staging environments and dedicated test tenants.
- Defined max RPS, concurrency, duration, and abort criteria.
- Zero production credentials.
- No resource contention impacting other tenants on shared dependencies.
- Measuring both backends and limiters, not just status counts.
- Assigned owners and kill switches if service degrades.

Short benchmarks can make a rate limiter "pass" while missing clock skew, races, failover, or quota resets. Write targeted tests for those scenarios.

## 26. Matrix of 50 Rate-Limit and Abuse-Protection Test Cases

| # | Scenario | What to Verify |
| --- | --- | --- |
| 1 | Below sustained rate with quota remaining | Request executes per permissions and contract |
| 2 | Burst within token bucket capacity | Only token-covered requests succeed |
| 3 | Immediate burst exceeding capacity | Excess rejected without spilling downstream |
| 4 | Token bucket refill over time | Tokens replenish at contracted rate/policy |
| 5 | `cost=5` with only 4 tokens left | Rejected or queued per policy |
| 6 | Cost larger than bucket capacity | Clear failure, never infinite invalid retry loops |
| 7 | Fixed window straddling reset boundary | Boundary-burst behavior understood and handled |
| 8 | Sliding window log with identical timestamps | Races never breach hard cap |
| 9 | Approximate sliding counter | Error margin stays within accepted tolerance |
| 10 | 100 concurrent calls for same tenant/key | Atomic counters prevent over-admission |
| 11 | Three replicas enforcing tenant hard cap | Cluster-wide total matches contracted scope |
| 12 | Three regions receiving traffic | Precision/overage matches published design |
| 13 | Client rotates IPs under same tenant | Cannot bypass tenant quota |
| 14 | Multiple clients behind shared NAT IP | One caller does not wrongly block other tenants on IP alone |
| 15 | Spoofed `X-Forwarded-For` from Internet | Cannot alter trusted source IP |
| 16 | Body asserts a different `tenantId` | Quotas bind to authenticated tenant, never body |
| 17 | Multiple API keys under one tenant | Total tenant quota does not multiply |
| 18 | Continuous garbage/unauthenticated API keys | Does not create unbounded per-key state |
| 19 | Quota hits exact limit | Next request rejected per policy |
| 20 | Two concurrent calls near quota exhaustion | Only budgeted calls admitted |
| 21 | Daily quota resets at `00:00` UTC | Never resets on client local clock |
| 22 | Monthly subscription quota boundary | Period transitions handle timezones/DST accurately |
| 23 | `400`/`401`/`429` requests | Metered strictly per published rules |
| 24 | Same-`Idempotency-Key` retry after timeout | Never creates duplicate intents or double charges |
| 25 | Same `Idempotency-Key` with different payload | Conflict error; never consumes/corrupts old intent's quota |
| 26 | Job reserves quota then crashes | Reconciled cleanly without pinning quota forever |
| 27 | Duplicate job completion event | Never double-refunds or double-commits usage |
| 28 | Prolonged quota exhaustion | `QUOTA_EXHAUSTED` and action discourage retry storms |
| 29 | 8 in-flight, 9th arrives | Concurrency cap holds without overshoot |
| 30 | Request completes | Slot released exactly once |
| 31 | Worker crashes holding slot | Lease/TTL/recovery reclaims slot |
| 32 | Worker lease expires while still running | Guards/fencing stop stale writes where needed |
| 33 | Request cancelled while waiting in queue | Queue item removed without leaking slot |
| 34 | Queue reaches max depth | Controlled rejection without memory blowup |
| 35 | Queue wait exceeds deadline | Timeout/cancellation and slot accounting stay accurate |
| 36 | Backend pool saturated below rate cap | Appropriate `503`/capacity error returned |
| 37 | Prolonged downstream timeout | Bulkheads stop overload from cascading |
| 38 | One tenant spams heavy exports | Other tenants' `GET` calls not starved beyond policy |
| 39 | Weighted requests with huge `pageSize` | Cost/input bounds enforced accurately |
| 40 | `RateLimit-Reset` and `Retry-After` | Clients parse units and semantics properly |
| 41 | HTTP-date `Retry-After` | Clients never misread as epoch integers |
| 42 | Gateway returns HTML `429` | Clients fall back gracefully to status/headers |
| 43 | `503` from global overload | Never misreported as tenant quota exhaustion |
| 44 | `429` response metadata isolation | Never leaks other tenants' details in headers/bodies |
| 45 | Limiter state store unavailable | Fail-open/closed/degraded per risk policy, auth intact |
| 46 | High store latency | Stays within latency budget without stalling whole system |
| 47 | Hot key for huge tenant | Throughput and accuracy meet SLOs/guarantees |
| 48 | Proxy retries `POST` after lost response | Zero duplicate side effects; operation reconciled |
| 49 | Metrics/logs on rejections | Zero tokens, sensitive bodies, or high-cardinality tenant labels logged |
| 50 | Live threshold adjustment under traffic | Controlled rollout, compatibility, and client behavior |

### 26.1. Test Layering

**Unit tests:** token bucket math, time policies, resets, cost weights, `Retry-After`, and rate/quota errors.

**Integration tests:** real Redis/SQL atomic updates, quota reservations, lease expiry, gateway metadata, and idempotency.

**Load/concurrency tests:** hundreds of parallel requests across multiple replicas and tenants, high-rate bursts, long-running jobs, queue saturation, and real DB pools.

**Chaos/failure tests:** limiter-store disconnects, replica restarts, split-brain, network partitions, clock skew, key evictions, worker crashes, and retry storms.

### 26.2. Properties to Assert

For hard period quotas inside a transactional database:

~~~text
acceptedCostSum(period, tenant) <= quotaLimit(period, tenant)
usedUnits >= 0
reservedUnits >= 0
request rejected before business side effect => zero side effects created
each operation commits/refunds usage at most once per policy
~~~

For concurrency gates:

~~~text
activeLeases(tenant, operationClass) <= maxActive
each permit has an identity and is released only by its valid owner
expired leases cannot continue invalid commits where fencing is required
~~~

Assert properties matching **actual system guarantees**. If distributed local leases allow bounded overage, do not assert zero cluster-wide error and then "fix" flaky tests by ignoring races.

## 27. Case Study: `429` Spikes, Quota Remaining, Yet Database Collapses

**Context:** A company runs Orders API across three replicas. Ops configures **100 requests/second per tenant** using **local in-memory counters per replica**. Meanwhile, `POST /v1/reports/exports` runs 10-second report queries with no concurrency cap. When downstream slows down, the SDK retries every `503` immediately.

Observed symptoms:

1. Tenant A sends **180 requests/second** balanced evenly across the three replicas. Each replica sees 60, so local limiters never trigger.
2. Export requests run slowly, piling up active DB queries and exhausting the connection pool.
3. Tenant B sends light traffic yet receives `503` because the shared pool is full.
4. Both A and B SDKs retry simultaneously, amplifying load.
5. Product dashboards show only **`429` count** and **quota usage**, reporting "quota remaining, overload cause unknown."

### 27.1. Classifying the Flaws

| Observation | Root Issue | Defense to Add |
| --- | --- | --- |
| 180 RPS passes "100 RPS per tenant" | Effective scope is per instance | Shared limiter / tenant routing or update contract |
| 10-second exports | In-flight count explodes despite modest RPS | Concurrency cap, timeout, async jobs |
| Tenant B gets `503` | Noisy neighbor sharing pool | Per-tenant fairness and global bulkheads |
| SDK retries `503` immediately | Retry amplification | Exponential backoff, jitter, retry budgets |
| Dashboard tracks only quota | Missing limiter and backend visibility | Active slots, queues, latency, dependency metrics |

### 27.2. Redesigning Contract and Architecture

An improved approach:

- At **edge/gateway**, block unauthenticated floods and apply sensible per-client limits.
- At **tenant limiters**, use shared atomic state or explicitly bounded budget allocations; publish real scope.
- For **exports**, enforce a dedicated concurrency cap, bounded queue, and consider **`202` + job resources**.
- In the backend, apply **global pools/bulkheads** so one workload cannot exhaust all DB connections.
- For daily/monthly quotas, use a **business usage ledger/reconciliation** rather than bare Redis request counters.
- Client SDK distinguishes **`429` rate**, **`QUOTA_EXHAUSTED`**, and **`503` capacity**, honoring `Retry-After` and deadlines.
- Every side-effecting `POST` needs **idempotency/operation tracking** so retries never duplicate jobs.
- Add metrics for limiter decisions, in-flight counts, queue waits, DB pool saturation, retries, and latency.

### 27.3. Self-Assessment Questions

1. Why do per-instance counters fail to enforce a cluster-wide per-tenant hard limit?
2. If a request runs for 10 seconds, does capping RPS alone stop high in-flight counts?
3. How does exhausting a daily quota differ from exceeding a 1-second burst?
4. Why is `Retry-After` not a guaranteed slot reservation?
5. When the limiter store is unavailable, may you also skip authentication/authorization?
6. Why do billing quotas need stronger safeguards than a typical rate-limit cache?
7. Does retrying after a timeout guarantee the first job was never created?
8. When should concurrency overload return `429` vs. `503`?
9. With a token bucket (`capacity=20`, `refill=2/s`), is a hard cap of 120 in every 60s automatically enforced?
10. Why can shared NAT IPs make IP-only limiters unfair?
11. Why does `RateLimit-Remaining` in one response not guarantee the next request will pass?
12. What must be re-tested after adding a new replica?

**Hints:** (1) Each replica sees only local state. (2) No, concurrency caps and timeouts are needed. (3) Period budget vs. short-term pacing. (4) Other callers can claim capacity first. (5) Never. (6) Needs accurate accounting, reconciliation, and audits. (7) No, outcome may be unknown. (8) Per-caller policy vs. global service capacity. (9) No. (10) Many callers share one IP. (11) State can change under contention. (12) Cluster-wide totals, races, failover, and latency.

## 28. Safe Rollout and Policy Change Process

Limits are **part of the service contract**, especially when clients orchestrate thousands of calls.

### 28.1. Observe Before Tightening Limits

1. Measure **traffic baselines** by tenant/route/plan, peak RPS, bursts, and real costs.
2. Measure **backend bottlenecks**, p95/p99 latency, and SLOs.
3. Choose suitable policies/algorithms and test in dry-run or shadow mode if feasible.
4. Define status/error codes, `Retry-After`, and documented client behavior.
5. Test multi-replica, concurrency, failover, and multi-tenant cases.
6. Roll out incrementally by percentage/tenant while watching metrics.
7. Maintain rollbacks and an escalation path for tenants needing higher legitimate quotas.

### 28.2. Tightening Thresholds Can Be a Behavioral Breaking Change

If a client previously ran at 500 RPS and is cut to 50 RPS, the HTTP schema has not changed, yet the client's workflow may miss its deadlines. Therefore:

- Publish limits by plan/SLO.
- Avoid abrupt reductions for live integrations except during security/emergency incidents.
- Offer batching, pagination, webhooks, async jobs, or quota upgrades.
- Test SDKs and partner apps against `429`/`503` responses, not happy paths alone.
- Keep error codes and response formats stable where possible.

### 28.3. Monitor Post-Rollout Outcomes

Verify whether CPU/DB pool saturation and incidents dropped, whether `429` spikes remain reasonable, whether legitimate tenants stay unstarved, and whether retry traffic subsided. **A limiter succeeds only when it protects the backend while keeping service quality inside the contract.**

## 29. Pre-Production Review Checklist for Rate, Quota, and Concurrency Policies

1. **Scope keys:** Limited per IP, principal, API key, tenant, route, or cluster?
2. **Identity source:** Derived strictly from auth/trusted proxy context, never body `tenantId`?
3. **Units:** Counting requests, weighted cost, bytes, jobs, or in-flight tasks?
4. **Rate:** Burst and sustained refill match needs without confusing with hard window quotas?
5. **Quota:** Period, timezone, reset, usage metering, charge/refund, and plan tiers clear?
6. **Concurrency:** Slots represent requests, DB queries, streams, or jobs; global/per-tenant?
7. **Fairness:** Prevents noisy neighbors, hot tenants, and priority inversion?
8. **Complexity:** Heavy requests bounded by `pageSize`, payload caps, and cost budgets?
9. **Atomicity:** Counter/refill/check-and-consume atomic across replicas?
10. **Multi-region:** Hard caps vs. bounded overages; failover verified?
11. **Leases:** Worker crashes, timeouts, retries, and fencing prevent leaked/lost slots?
12. **Queues:** Bounded queues, deadlines, cancellation, and drop/reject rules?
13. **Admission:** `429` enforced ahead of side effects per contract commitments?
14. **Idempotency:** Same-intent retries avoid duplicate jobs and double charges?
15. **Backpressure:** `429`/`503`, `Retry-After`, client jitter, and retry budgets designed?
16. **HTTP:** `Content-Type`, Problem Details, RateLimit fields, and proxy fallbacks consistent?
17. **Quota exhausted:** Distinguishes long-term exhaustion from short bursts with clear actions?
18. **Security:** Guards against spoofed forwarded headers, account enumeration, and key explosion?
19. **Availability:** Limiter-store outages follow risk-appropriate fail-open/closed/degraded modes?
20. **Privacy:** Responses/logs never expose tenant metadata, tokens, or other accounts' usage?
21. **Observability:** Tracks `ACCEPT`/`REJECT`, reasons, concurrency, queues, usage, retries, and p99?
22. **Performance:** Limiter avoids becoming a bottleneck; indexes/TTLs/hot keys tested?
23. **Compatibility:** Threshold changes announced, SDK-tested, and backed by rollout/rollback plans?
24. **Testing:** Tested concurrency races, window boundaries, multi-replica, chaos, and tenant fairness?
25. **Documentation:** Request-response examples, scopes, units, expiry, retries, and tooling complete?

## 30. Remember

- **Rate limiting** governs arrival pace and bursts. **Quotas** govern total consumption over a period. **Concurrency limits** govern simultaneous resource-holding work.
- **Token buckets** support bursts and sustained rates, yet do not automatically equal strict hard quotas across every window. Fixed and sliding windows carry distinct trade-offs.
- **Limit keys must come from trusted sources**: IP helps pre-auth yet is unfair under NAT; tenant/client/principal keys require authentication, and cluster-wide scopes require cross-replica enforcement.
- **Quota/cost decisions must be atomic** for hard caps; billing or side-effecting usage needs reservations, commit/refund, and reconciliation to avoid double charges.
- **Concurrency limiters need leases/releases and crash recovery**, not bare local counters. Bounded queues, deadlines, bulkheads, and async jobs prevent overload.
- **`429`** fits caller-triggered limits; **`503`** typically fits service overload. **`Retry-After`** advises waiting without guaranteeing availability; **RateLimit fields** provide contract-defined hints.
- **Clients need backoff, jitter, retry budgets, and idempotency.** Uncontrolled retries turn minor overloads into retry storms and duplicate side effects.
- **Limits do not replace authentication, authorization, validation, or business invariants.** They are one layer in abuse protection.
- **Telemetry and distributed testing are essential**: multi-replica/multi-region behavior, hot keys, crashes, key rotation, quota resets, tenant fairness, and store outages must be tested for real.
- **Limit policies are part of the API contract**: changing thresholds impacts clients even when HTTP schemas stay unchanged.

**Normative References:** [RFC 6585 — Additional HTTP Status Codes (429)](https://www.rfc-editor.org/rfc/rfc6585), [RFC 9110 — HTTP Semantics (503, Retry-After)](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9333 — RateLimit Fields for HTTP](https://www.rfc-editor.org/rfc/rfc9333), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), and [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0). Specific token-bucket, quota, and concurrency policies are **architectural/product decisions**, not mandatory algorithms dictated by those RFCs.

A reliable API must answer not only **"Is this caller allowed to invoke this endpoint?"** but also **"Should this request be admitted right now, within current budgets and real capacity?"** Designing rate, quota, and concurrency limits together protects backends, preserves inter-partner fairness, and gives clients a clear recovery path when throttled.
