# Coordinating Timeouts, Retries, and Bulkheads Across Services on Alibaba Cloud

## Learning Objectives

After this lesson, learners can:

1. Distinguish **connect timeout, read/response timeout, total request deadline, queue wait, server execution timeout, and idle timeout**; explain why setting a single timeout number is insufficient.
2. Allocate a **latency budget** from ALB/MSE Gateway through Spring Cloud Alibaba services, Nacos discovery, databases, and external HTTP; keep total processing time within end-to-end SLOs.
3. Choose bounded **retry conditions** based on idempotency and transaction state, using exponential backoff, jitter, Retry-After, and remaining deadline; avoid retry storms.
4. Understand **bulkhead (semaphore/thread pool), circuit breaker, rate limiter, load shedding, fallback, and timeout** as complementary mechanisms that cannot substitute for one another.
5. Build **order-service** calling downstream **inventory-service, pricing-service, payment-service** on ECS/ACK via Nacos and Spring Cloud LoadBalancer/OpenFeign.
6. Use **Spring Cloud Alibaba Sentinel**, **Spring Cloud CircuitBreaker + Resilience4j**, and **MSE Microservices Governance** intentionally, avoiding duplicate protection layers or conflicting policies.
7. Design **idempotency keys, transactional outbox, request correlation IDs**, and outcome verification when timeouts leave transaction success unknown.
8. Monitor **end-to-end p95/p99, attempts per logical request, retries, bulkhead saturation/rejections, circuit state, 429/503/504**, and RDS/downstream HTTP capacity.
9. Practice simulating slow downstream dependencies, 503/429 errors, connection drops, ACK rollouts, and amplified retries; measure improvements from proper policies.
10. Build **runbooks, SLOs, rollbacks, and cost guardrails** for microservices on Alibaba Cloud.

## 1. Context: How a Small Fault Can Trigger a Cascading Failure

In the **CLOUD_PROVIDERS_ALIBABA** module, learners practice designing infrastructure and applications on Alibaba Cloud, including accounts/RAM, VPC, ECS/ACK, RDS/OSS, containers, serverless, and events. A shop system deployed as microservices typically has:

- **ALB or MSE Cloud-native Gateway** receiving external requests.
- **order-service** running on ACK/ECS, connected to RDS MySQL.
- **inventory-service** checking stock and reserving quantities.
- **pricing-service** returning prices/promotions.
- **payment-service** communicating with the payment gateway, which must never double-charge.
- **Nacos/MSE Registry** for service discovery; Spring Cloud LoadBalancer selects instances.
- **ARMS, SLS, CloudMonitor** recording traces/logs/metrics; MSE Microservices Governance enforces policies when integrated.

~~~mermaid
flowchart LR
    USER["Client"] --> GW["ALB / MSE Gateway"]
    GW --> ORDER["order-service"]
    ORDER -->|"GET pricing"| PRICE["pricing-service"]
    ORDER -->|"POST reserve"| INV["inventory-service"]
    ORDER -->|"POST capture"| PAY["payment-service"]
    PRICE --> CACHE["Tair cache"]
    INV --> RDS["ApsaraDB RDS"]
    PAY --> EXT["Payment provider"]
    ORDER -. "Discover instances" .-> NACOS["MSE Nacos"]
    PRICE -. "Register" .-> NACOS
    INV -. "Register" .-> NACOS
    PAY -. "Register" .-> NACOS
~~~

A failure scenario:

1. The payment provider slows down from **150 ms to 8 seconds**.
2. order-service waits longer; HTTP worker threads and Hikari connections can be held busy.
3. An under-bounded retry fires **three new requests** to payment-service.
4. The gateway also retries, multiplying attempts; payment-service saturates and times out even more.
5. pricing-service and inventory-service remain healthy, yet order-service runs out of threads to serve them.
6. Clients see 503/504, and some payment charges **may have succeeded** while the response was lost.

This is a **cascading failure**. Blindly adding replicas can increase connection counts and attempts, overloading RDS or third-party APIs even faster.

**The right goal:** Keep response times within budget, isolate slow dependencies, retry very selectively, and preserve business correctness. Do not turn every failure into HTTP 200, and do not let all requests wait indefinitely.

### 1.1. Distinguishing the Control Plane from the Data Plane

Nacos only provides the **list of service instances**. It does not forward HTTP business calls in a client-side discovery model. Actual retries and timeouts can reside at:

- Mobile/browser clients.
- ALB/API Gateway/MSE Cloud-native Gateway.
- Spring Cloud Gateway, if present.
- HTTP clients (OpenFeign, RestClient, WebClient).
- Resilience4j/Sentinel/MSE Microservices Governance.
- Sidecars/proxies/service mesh, if deployed.
- HTTP server containers, connection pools, and database drivers.
- Payment providers or external APIs.

A timeout in the Nacos registry **does not automatically apply** to HTTP calls from order-service to inventory-service. Likewise, an MSE Gateway rule **does not automatically change** Feign's timeout inside order-service.

### 1.2. Comparison of Mechanisms

| Mechanism | What does it bound? | When does it trigger? | What does it NOT guarantee? |
| --- | --- | --- | --- |
| **Connect timeout** | Waiting for TCP/TLS connection | Cannot connect to destination within threshold | Overall request duration |
| **Read/response timeout** | Waiting for data/response from HTTP client | Downstream fails to respond in time | Total request time across multiple retries |
| **Total deadline** | Total remaining time allowed for work | End-to-end budget is exhausted | Stopping side effects already committed |
| **Retry** | Retrying recoverable failures | Based on exception/status, budget, and idempotency | Exactly-once side effects |
| **Bulkhead** | Concurrent work/threads/queue capacity | Exceeding capacity allocated to a dependency | Detecting a broken dependency automatically |
| **Circuit breaker** | Allowing/rejecting requests by dependency health | Error/slow-call ratio exceeds threshold | Bounding concurrency without a bulkhead |
| **Rate limiter** | Requests/second within a window | Arrival rate exceeds quota | Preserving p99 when a dependency stays slow |
| **Fallback** | Business-appropriate alternative result | Primary attempt fails or is rejected | Live accuracy if fallback uses stale cache |
| **Load shedding** | Proactively rejecting unservable load | Queue/pool/CPU/latency exceeds threshold | Completing every request |

**Do not use the term "bulkhead" as a catch-all for every fault-tolerance mechanism.** A semaphore bulkhead rejects when concurrent tasks exceed permits; a circuit breaker tracks errors over a statistical window; a rate limiter measures arrival pace.

## 2. Timeout Design: Layering and Aligning Budgets

### 2.1. Commonly Confused Timeout Types

| Timeout | When does the clock start? | Error example | Notes |
| --- | --- | --- | --- |
| **DNS lookup** | When the client resolves hostname | UnknownHost/DNS timeout | Not all clients fold this into connectTimeout |
| **Connect timeout** | When TCP connection is established | Connect timed out/refused | May include part of TLS depending on HTTP client |
| **TLS handshake timeout** | During TLS handshake | SSL handshake timeout | Often requires client/network configuration |
| **Connection pool acquisition timeout** | When requesting a slot from connection pool | Pool pending/acquisition timeout | Must not be confused with connect timeout |
| **Read/socket timeout** | While waiting/reading response | Read timed out | Some implementations reset timer on each read |
| **Response timeout** | Waiting for HTTP response per client | Response timeout | Semantics differ across HttpClient5/Reactor/Netty |
| **Total operation timeout** | From start to outcome | Deadline exceeded | Must include retries, backoff, and queue wait |
| **Gateway route timeout** | After forwarding to backend | HTTP 504 | Does not automatically kill backend processing |
| **Server request timeout** | Per container/handler config | Request aborted/timed out | Does not automatically roll back non-DB work |
| **Idle timeout** | Connection with no data transfer | Connection closed | ALB/keep-alive differs from operation deadline |

**Critical distinction:** Read timeout is not always total request duration. A stream sending one byte periodically can evade a socket idle read timeout while still holding a connection longer than the business SLO.

### 2.2. End-to-End Deadline Model

Assume API **GET /orders/{id}/quote** has an SLO of **p99 under 1,000 ms**. Flow:

~~~mermaid
flowchart LR
    GW["Gateway\n1000 ms external budget"] --> ORDER["order-service\n900 ms remaining"]
    ORDER --> PRICE["pricing\n250 ms cap"]
    ORDER --> INV["inventory\n300 ms cap"]
    INV --> RDS["RDS\n150 ms"]
    ORDER --> MAP["Assemble response\n80 ms"]
~~~

**Example calculation when steps execute sequentially:**

| Component | Illustrative budget |
| --- | ---: |
| Ingress/gateway overhead and network transit | 60 ms |
| Authentication/validation/order processing | 100 ms |
| Pricing call, including one retry if allowed | 250 ms |
| Inventory call | 300 ms |
| Assemble/serialize response | 80 ms |
| Safety margin (GC/scheduling/network) | 210 ms |
| **Total** | **1,000 ms** |

Values of 250/300 ms **are total dependency budgets**, not a 300 ms read timeout multiplied by three attempts. If pricing and inventory run safely in parallel, wall-clock time approaches the max of the two, though shared CPU/thread pools, data dependencies, and backpressure still apply.

### 2.3. Total Retry Duration Can Exceed Per-Attempt Timeout

With maximum attempts \(N\), attempt durations \(T_i\), backoff \(B_i\), and queue wait \(Q_i\):

\[
T_{\mathrm{operation}}
\approx
\sum_{i=1}^{N} (Q_i + T_i)
+ \sum_{i=1}^{N-1} B_i.
\]

For **2 attempts** with a 400 ms read timeout and one 100 ms backoff:

\[
T_{\mathrm{worst}} \approx 400 + 100 + 400 = 900\ \mathrm{ms},
\]

excluding DNS, connect/pool acquisition, serialization, and business logic. If the outer gateway route timeout is 800 ms, the gateway **already returns 504** before the internal client finishes the second attempt.

Therefore, **client per-attempt timeout must be smaller than the total deadline**, and retries must check **remaining budget**. A sensible approach sets an operation cap of 700 ms, attempt timeout 250 ms, max backoff 80 ms, and at most one retry when sufficient headroom remains; all numbers must be measured against real SLOs.

### 2.4. Request Deadline Propagation

At each hop, pass a header carrying an **absolute UTC deadline** or **remaining budget**:

~~~text
Incoming client deadline:     2026-11-29T09:00:01.000Z
order-service now:            2026-11-29T09:00:00.250Z
Remaining =                  750ms
reserve safety margin =      100ms
Max downstream operation =   650ms
~~~

**Security warning:** Never trust an arbitrary deadline declared by an external client as infinite. The gateway must **clamp** it to internal policy; clocks across services require NTP, and each process should use a monotonic clock for elapsed time. Absolute deadlines across multiple hosts require synchronized clocks with evaluated skew bounds.

**Cancellation warning:** Caller timeout does not prove the callee stopped. SQL COMMIT, payment capture, or message publishing may already have completed. Use **idempotency keys**, status queries, and compensation/reconciliation.

### 2.5. Layering ALB/Gateway → Client → DB

~~~text
Browser/mobile request budget
  └── ALB/MSE Gateway route budget
      └── order-service internal deadline
          ├── pricing client + retry budget
          ├── inventory client + bulkhead
          └── payment client + idempotency
              └── payment provider/DB timeout
~~~

A reference policy for a **read-only quote**:

- Client UI tolerates **1,500 ms** total.
- Gateway route timeout around **1,200 ms** per product calculation semantics.
- order-service internal deadline **1,000 ms**.
- pricing operation budget **250 ms**, optionally retrying one connection failure before reaching the target.
- inventory operation budget **350 ms**, retrying an idempotent GET if time permits.
- Leave margin for validation/serialization/observability.

**Do not treat the rule "outer timeout must exceed inner timeout" as mechanical addition.** For parallel branches, per-hop deadlines inherit from the total budget; with long queues or backoffs, the outer deadline must account for all those durations.

### 2.6. ALB Idle Timeout Does Not Replace Business Deadlines

ALB configures connection or request wait timers at different layers depending on listener/protocol. Do not use **ALB idle timeout** to answer "can order-service wait 10 seconds for payment?" because:

- Idle timeout relates to inactivity on a connection.
- Request-response deadlines are business goals enforced at client/gateway/application layers.
- ALB listener/server/target timeouts may differ from MSE Cloud-native Gateway route timeout.
- Streaming/WebSocket needs separate policies rather than sharing REST CRUD budgets.

**If using MSE Cloud-native Gateway**, March 2026 route timeout documentation states that when the backend does not respond within the configured period, the gateway returns **HTTP 504**; **0 means wait indefinitely under this policy**. Never set 0 for ordinary request-response traffic.

## 3. Retries: When Do They Help, and When Do They Harm?

### 3.1. Retrying Is a Business Decision, Not Just a Library Config

A transient connection failure can be retried and succeed. However, retrying after a POST has been **sent to the server** may execute the side effect a **second time**. Classify carefully:

| Event | Auto-retry? | Conditions |
| --- | --- | --- |
| DNS/connection refused **before request reaches server** | Possible | Only within budget and avoiding storms |
| HTTP 503/502 from read-only dependency | Possible | Sufficient SLO remaining, small backoff |
| HTTP 429 with Retry-After | Possible | Respect wait time and total deadline |
| HTTP 400 validation | No | Fix input data |
| HTTP 401/403 auth | Normally no | Fix credentials/permissions |
| HTTP 404 business not found | Normally no | Intentional outcome |
| HTTP 409 concurrency conflict | Business-dependent | Re-read state or fail explicitly |
| HTTP 500 from deterministic bug | Usually no | Fix code, do not multiply load |
| HTTP timeout after **POST payment/capture** | No blind retry | Outcome ambiguous; idempotency/status query |
| Idempotent HTTP GET hitting network reset | Possible | Max 1 retry, bounded by timeout/retry budget |
| Transient RDS deadlock | Transaction retry possible | Only after true rollback, bounded, preserving invariants |

**The HTTP verb is not sole proof of idempotency**: GET can be poorly implemented with side effects, while PUT/POST can be made idempotent via transaction IDs and unique constraints.

### 3.2. Multi-Layer Retry Amplification

Suppose the gateway retries up to 2 times **after the first attempt**, order-service retries 2 times, and the pricing client retries 2 times. Total requests reaching the deepest layer if every tier exhausts retries simultaneously:

\[
N_{\mathrm{deepest}} = 3\times3\times3 = 27
\]

for **a single logical user action**. This is a simplified upper bound when branches chain sequentially and each retry re-invokes downstream tiers; real behavior depends on timeouts, races, and attempt counts. Do not treat 27 as an SLA or Alibaba Cloud default.

~~~mermaid
flowchart LR
    U["1 logical request"] --> G["Gateway ×3 attempts"]
    G --> O["Order ×3 attempts"]
    O --> P["Pricing ×3 attempts"]
    P --> R["Up to 27 downstream attempts"]
~~~

**Goal:** Pick **one owning tier for retries** per failure type and call path, usually closest to the caller that best understands business outcome and idempotency. Cap total end-to-end attempts; when the API Gateway already retries, the application must be aware and avoid inadvertently adding extra retries.

### 3.3. Exponential Backoff + Full Jitter

Reference formula with attempt index \(k=0,1,2,\ldots\):

\[
B_k = \operatorname{Uniform}(0, \min(B_{\max}, B_{\mathrm{base}}\cdot 2^k)).
\]

Example with base 40 ms, max 300 ms:

~~~text
After failed attempt #1: random 0–40 ms
After failed attempt #2: random 0–80 ms
After failed attempt #3: random 0–160 ms
...
~~~

**This is an example application retry policy**, not the default of Feign, Sentinel, Resilience4j, or MSE. Every delay must be deducted from the remaining budget; if insufficient time remains for a new attempt, **do not retry**.

### 3.4. Retry-After and Overload

If a provider returns **429 Too Many Requests** with Retry-After: 2 seconds, while order-service has 300 ms left to finish, **there is no safe way to wait 2 seconds inside a synchronous request**. Proper behavior depends on the business:

- Return 429/503 with a clear message to the caller.
- Place non-interactive work into a durable queue/outbox and return 202 only once **durably accepted**.
- Serve stale cache for read-only endpoints if permitted by data policy.
- Do not treat ignoring Retry-After and retrying 30 ms later as a "fix".

For 503 overload without Retry-After, still apply backoff and a retry budget; do not retry immediately in unison.

### 3.5. Retry Budgets Should Also Bound Retry Ratios

Beyond maxAttempts=2, systems should also govern:

- **Retry attempts per logical request**: actual attempts per incoming request.
- **Retry ratio**: extra attempts divided by initial requests in a window.
- **Retry tokens/budget**: when a dependency fails broadly, prevent all callers from retrying indefinitely.
- **Retry concurrency**: retries must also pass through bulkheads, with no priority lane bypassing quota.
- **Per-tenant fairness**: prevent one tenant spamming retries from starving capacity.
- **Time budget**: retries must conclude before the operation deadline.

A lab policy: GET inventory allows **at most two attempts**, retrying only connection reset/503 with backoff when at least **150 ms remain**. If the error rate exceeds 25% in a window, a circuit breaker cuts requests; retry attempts must not bypass the breaker.

**Thresholds are illustrative examples**, not Spring Cloud Alibaba defaults. For payment mutations, apply a much stricter policy.

### 3.6. Idempotency Keys and Ambiguous Commit States

~~~mermaid
sequenceDiagram
    participant O as order-service
    participant P as payment-service
    participant D as RDS/Payment provider
    O->>P: POST capture idempotency-key=pay-123
    P->>D: Capture / COMMIT transaction
    D-->>P: Success
    Note over P,O: Response lost / timeout
    O-->>O: Outcome UNKNOWN
    O->>P: GET payment status pay-123
    P-->>O: CAPTURED (authoritative result)
    Note over O,D: No blind second capture
~~~

Without a status-query API, retry mutations **only when downstream provides a reliable idempotency contract**, such as a unique business operation key persisted in a durable transactional store alongside the side effect, or a payment provider guaranteeing an idempotent capture API.

A lab RDS design:

~~~sql
CREATE TABLE payment_request_laboratory (
    operation_key VARCHAR(120) NOT NULL PRIMARY KEY,
    order_id BIGINT NOT NULL,
    state VARCHAR(20) NOT NULL,
    provider_txn_id VARCHAR(120) NULL,
    updated_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;
~~~

**Do not use this table as a complete production payment implementation.** Production requires handling concurrent requests, state transitions, transaction boundaries with the provider, locking, and reconciliation/compensation; a unique key alone does not guarantee an external side effect occurred exactly once.

### 3.7. Impact on Distributed Transactions and Event-Driven Workflows

Spring Cloud Alibaba/Seata can support distributed transactions in compatible architectures, but:

- **An HTTP request timeout does not automatically roll back** an already executed global transaction or provider commit.
- Saga compensations can fail or be retried, so every step and compensation must be idempotent.
- Tair locks whose leases expire before retry can create races; do not rely on a distributed lock as the sole exactly-once mechanism.
- For RocketMQ/Kafka, broker retries and acks require separate policies; do not apply OpenFeign HTTP timeouts directly to message consumers without considering acknowledgement and redelivery.

**Synchronous retries** suit short, idempotent work. **Long-running compensations** or email/invoice dispatch should generally run via outbox/queues and idempotent jobs.

## 4. Bulkheads: Isolating Resources to Prevent Cascades

### 4.1. Intuition: Do Not Let Payments Starve Inventory Threads

Suppose order-service has 100 request threads:

~~~text
No isolation:
  100 threads blocked on payment-service 8-second timeout
  New GET /orders and GET /pricing requests cannot get a thread

With per-dependency bulkhead:
  payment-service allowed at most 12 in-flight calls
  excess payment calls rejected or queued within tiny bounded budget
  remaining request threads can still serve other endpoints
~~~

**A bulkhead does not make payment-service faster.** It keeps failures localized by rejecting excess work instead of letting all requests wait until pools exhaust.

### 4.2. Semaphore Bulkhead

A **semaphore** bounds concurrent executions. When no permits remain:

- **Immediate rejection** or wait up to a short **maxWaitDuration** per policy.
- Does not spawn dedicated threads by default.
- Suits synchronous RestClient/Feign with bounded thread models.
- Does not guarantee aborting the physical HTTP call on caller cancellation; client timeouts remain necessary.

~~~mermaid
flowchart LR
    REQ["Requests"] --> GATE{"Semaphore permits = 12"}
    GATE -- "Available" --> PAY["Call payment-service"]
    GATE -- "Exhausted" --> REJECT["Reject fast / bounded wait"]
    PAY --> RELEASE["Release permit in finally"]
~~~

A permit is held **for the duration of the decorated operation**, which can include retries if the bulkhead wraps outside retry. Placing the bulkhead around each individual attempt releases the permit between retries, though total retry attempts still need bounds.

### 4.3. Fixed Thread-Pool Bulkhead

A **thread-pool bulkhead** dedicates a thread pool and bounded queue to a dependency:

~~~text
payment executor:
  core/max threads: 8
  queue capacity: 16
  overflow: reject

inventory executor:
  core/max threads: 12
  queue capacity: 24
  overflow: reject
~~~

Advantages: isolates worker threads so one dependency cannot block all request handling. Drawbacks:

- Queue wait adds to **total deadline**.
- Thread context, security, and tracing must propagate across handoff.
- Unbounded executor queues must never be created.
- TimeLimiter cancellation/interruption does not guarantee stopping blocking network calls if the client ignores interrupts.
- Queue capacity 16 does not mean 16 concurrent executions; those are **waiting** items that may already be stale when dequeued.

In Spring Cloud CircuitBreaker + Resilience4j, documentation notes that if **resilience4j-bulkhead** is on the classpath, the wrapper may auto-apply and **FixedThreadPoolBulkhead** is the default for synchronous calls; you can switch to **SemaphoreBulkhead** via:

~~~yaml
spring:
  cloud:
    circuitbreaker:
      resilience4j:
        enableSemaphoreDefaultBulkhead: true
~~~

**This property belongs to Spring Cloud CircuitBreaker integration**, not a global switch across all standalone Resilience4j usage. For **reactive support**, the bulkhead provider uses semaphores. Verify exact version behavior rather than assuming an app uses no bulkhead when the wrapper auto-enabled one.

### 4.4. How Many Permits Are Needed?

In steady state, by Little's Law:

\[
\text{Concurrency} \approx \lambda \times W,
\]

where \(\lambda\) is successful calls/s and \(W\) is average call duration in seconds.

For a provider handling **200 calls/s** at **0.08 s** average latency:

\[
L \approx 200\times0.08=16\text{ concurrent calls}.
\]

Do not mechanically set permits=16; consider p95/p99, headroom, shared capacity, retry attempts, per-Pod replica count, and load-shedding goals. For dependencies with error or slow tails, **measure peak concurrency** and pick thresholds to prevent saturation rather than trying to eliminate all rejections.

### 4.5. From One Pod to the Entire Cluster

With **10 order-service Pods**, each having a payment bulkhead of **12 permits**:

~~~text
Per-Pod bound = 12 calls
10 Pods × 12 = 120 maximum simultaneous calls cluster-wide
~~~

If the payment provider contract only tolerates **50 concurrent requests**, this configuration **can still overload it**. You need:

- A global rate/concurrency budget at the gateway or supported application layer.
- Per-tenant/service/operation quotas where governance tools exist.
- Sizing per-Pod permits against maxReplicas, not just current replicas.
- Capping aggregate Hikari connection pools when RDS is downstream.
- Accounting for rolling-update overlap so old and new Pods combined do not breach budgets.

Do not claim a local in-process semaphore is a **distributed concurrency limiter**.

### 4.6. Connection Pool Bulkheads Differ from Semaphore Bulkheads

HTTP connection pools, HikariCP, and executors all impose capacity bounds:

| Resource | When exhausted | Impact |
| --- | --- | --- |
| HTTP maxConnectionsPerRoute | Wait to borrow connection | Connection acquisition latency |
| Semaphore permits | Reject/wait on call | Bulkhead rejection |
| Thread-pool executor | Queue fills or rejects | Request waits or overload rejection |
| Hikari maxPoolSize | Requests wait for DB connection | DB acquisition timeout |
| RDS max connections | Database rejects connections | SQL/connect errors |

A service with **bulkhead=20** but **HTTP connection pool=4** may still execute only 4 outbound calls concurrently; the remaining 16 block while holding bulkhead permits. Therefore, **align resource limits together** rather than raising only one threshold.

### 4.7. Bulkheads Differ from Rate Limiters and Queues

If arrival rate=100 requests/s and each request takes 10 seconds, concurrency under Little's Law approaches **1,000**. **A 100/s rate limiter does not prevent 1,000 in-flight requests** when downstream slows down. Conversely, bulkhead=20 can reject many requests even at 50/s if latency spikes.

Hence, systems often need **rate limit + bulkhead + timeout + circuit breaker**, governed under one coherent policy with clear rejection and correctness visibility.

## 5. Circuit Breakers, Fallbacks, and Composition Order

### 5.1. Three States of a Circuit Breaker

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Error/slow ratio exceeds threshold
    OPEN --> HALF_OPEN: Wait duration elapsed
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
~~~

| State | Behavior | What to monitor |
| --- | --- | --- |
| **CLOSED** | Allows requests through, records failures/slow calls | Sliding window, minimum calls |
| **OPEN** | Rejects fast, avoids calling unhealthy dependency | NumberOfNotPermittedCalls |
| **HALF_OPEN** | Permits limited probe requests to test recovery | Probe success/failure |

A circuit breaker should not trip on **a single error** during low traffic; configure an appropriate **minimum number of calls** and sliding window. Do not record expected business 404 or validation 400 responses as failures that trip the breaker.

### 5.2. Circuit Breakers Do Not Guarantee Isolation

If payment-service degrades slowly before enough calls/failures accrue to trip the circuit, 100 threads can still be tied up. **Bulkheads** protect capacity before the circuit opens. **Timeouts** bound per-call time; **retries** handle eligible faults only; **fallbacks** define the business response.

~~~mermaid
flowchart LR
    CALL["Incoming logical call"] --> DEADLINE["Check remaining deadline"]
    DEADLINE --> CB["Circuit breaker"]
    CB --> BH["Bulkhead admission"]
    BH --> RETRY["Limited attempts + backoff"]
    RETRY --> HTTP["HTTP client per-attempt timeout"]
    HTTP --> DEST["Downstream provider"]
    CB -. "Open" .-> FALL["Fallback / explicit failure"]
    BH -. "Rejected" .-> FALL
~~~

**This diagram shows conceptual ordering, not Resilience4j's default AOP order.** When composing annotations or decorators, exact wrapping depends on aspect order and framework behavior. That affects metrics: a breaker outside retry records one outcome across attempts, whereas a breaker inside retry records each individual attempt. Always verify with logs, traces, and tests rather than guessing.

### 5.3. Fallbacks Must Be Business-Meaningful

| Operation | Potentially safe fallback | Dangerous fallback |
| --- | --- | --- |
| GET product recommendations | Return cached/empty list marked degraded | Retry broken service indefinitely |
| GET pricing preview | Return cached price if TTL and policy allow | Use stale price to capture real money unconfirmed |
| Inventory availability (view-only) | Return UNKNOWN and require verification at checkout | Fabricate 10 items in stock |
| Reserve inventory | Fail explicitly, or create PENDING via durable workflow | Return RESERVED before RDS write |
| Payment capture | Return PENDING/UNKNOWN, query status via idempotency key | Return PAID without proof |
| Email notification | Enqueue to durable outbox and return accepted once persisted | Treat email as sent upon API timeout |

**Fallback does not mean turning every exception into HTTP 200.** Define response contracts indicating **degraded, stale, pending, or unavailable** states with tracing so callers and users do not misinterpret outcomes.

### 5.4. HTTP Status Codes and Caller Messages

- **429**: rate limited; provide Retry-After if retrying after that interval is genuinely viable.
- **503**: service unavailable/overload or bulkhead/circuit rejected; include a standardized reason code if helpful.
- **504**: gateway timed out waiting on backend; never infer that the backend did not commit.
- **502**: proxy/backend protocol or connection error; inspect logs to distinguish causes.
- **202 Accepted**: only when work has been **durably accepted** with a status lookup path.
- **200/201**: only on real business success; never convert timeouts into fake success.

### 5.5. When Not to Retry After a Circuit Breaker Opens

An **OPEN** circuit breaker is an intentional fast-fail shield. Do not wrap an outer retry loop firing 3 rapid attempts into an already open breaker—it adds CPU and log noise without improving odds. In HALF_OPEN, permit only policy-controlled probes; a recovery retry storm can break the probe phase.

### 5.6. Resilience4j and Sentinel Need Not Both Be Active Simultaneously

| Tool | Integration style | Best suited when |
| --- | --- | --- |
| **Resilience4j standalone** | Java decorators/annotations: Retry, Bulkhead, CircuitBreaker, TimeLimiter, RateLimiter | Fine-grained per-client/operation config and direct Spring Boot testing |
| **Spring Cloud CircuitBreaker Resilience4j** | Abstraction/factory and optional bulkhead | Apps using Spring Cloud CircuitBreaker or Feign circuit breaker integration |
| **Spring Cloud Alibaba Sentinel** | Resource-based flow control, degrade, system protection, annotations, dynamic rules | Spring Cloud Alibaba apps needing Sentinel rules/policies |
| **MSE Microservices Governance** | Managed console policies like concurrency isolation, circuit breaking, throttling | ACK/ECS apps onboarded to MSE Governance on eligible editions |
| **MSE Cloud-native Gateway** | Route timeout/retry/quota ahead of backends | Protecting the ingress hop to backend services |

Enabling **Feign CircuitBreaker + Resilience4j**, **Sentinel**, and **MSE Governance** at once without clear ownership can block or time out a single request in multiple places, making metrics very hard to interpret. Draft a **policy ownership table** before enabling rules.

## 6. Spring Cloud Alibaba Stack and Compatible Dependencies

### 6.1. 2026 Reference Version Matrix

Per Spring Cloud Alibaba release notes:

| SCA release train | Spring Cloud | Spring Boot | Sentinel in BOM |
| --- | --- | --- | --- |
| **2025.0.0.0** | **2025.0.0** | **3.5.0/3.5.x** | **1.8.9** |
| **2025.1.0.0** | **2025.1.0** | **4.0.0/4.0.x** | **1.8.9** |

This lab selects **Boot 3.5.0 + Spring Cloud 2025.0.0 + SCA 2025.0.0.0 + Java 21** so configuration snippets align to one release train. For production, check approved patch/security versions; this table reflects published releases rather than requiring the initial patch level.

**Do not copy Spring Boot 2.x + Hystrix/Ribbon defaults into 2025.x apps.** Spring Cloud LoadBalancer, CircuitBreaker/Resilience4j, and Sentinel have different autoconfiguration and version behavior.

### 6.2. Shared Maven BOM for Services

~~~xml
<!-- Illustrative Maven dependencies; import Boot parent in actual projects. -->
<properties>
  <java.version>21</java.version>
  <spring-cloud.version>2025.0.0</spring-cloud.version>
  <spring-cloud-alibaba.version>2025.0.0.0</spring-cloud-alibaba.version>
</properties>
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-dependencies</artifactId>
      <version>2025.0.0</version>
      <type>pom</type><scope>import</scope>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-alibaba-dependencies</artifactId>
      <version>2025.0.0.0</version>
      <type>pom</type><scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

For **Nacos discovery + Feign**:

~~~xml
<dependency>
  <groupId>com.alibaba.cloud</groupId>
  <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-openfeign</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-loadbalancer</artifactId>
</dependency>
~~~

**You do not have to enable both Sentinel and Resilience4j.** Choose one illustrative path:

- Path **A**: add **spring-cloud-starter-alibaba-sentinel** and configure Sentinel rules.
- Path **B**: add **spring-cloud-starter-circuitbreaker-resilience4j** (or the non-reactive module matching the release train) and Resilience4j Bulkhead/Retry artifacts per dependency management, then test that they are actually active.
- Path **C**: onboard MSE Microservices Governance with the appropriate agent/edition; do not assume the Nacos discovery starter activates governance rules.

A service may combine mechanisms with clear justification, but **avoid stacking defaults from three frameworks**. Document the full dependency tree and owners during review.

### 6.3. Specifics of OpenFeign 2025.x

Per Spring Cloud OpenFeign documentation:

- **spring.cloud.openfeign.client.config.<name>.connectTimeout** and **readTimeout** take **milliseconds**.
- **Spring Cloud OpenFeign creates `Retryer.NEVER_RETRY` by default**, unlike core Feign's default retry behavior. Do not assume Feign automatically retries I/O errors three times.
- When **Spring Cloud CircuitBreaker** is on the classpath and **spring.cloud.openfeign.circuitbreaker.enabled=true**, Feign methods are wrapped with support for fallback/fallbackFactory and circuit breaker naming.
- **connectTimeout/readTimeout are not a total multi-attempt budget.**
- Spring Cloud OpenFeign is **feature-complete** (Spring directs new features toward HTTP Service Clients), though still usable within supported stacks; there is no need to migrate tools merely to configure timeouts.

### 6.4. Using Nacos Service Names Properly

Example logical name **inventory-service**:

~~~java
@FeignClient(name = "inventory-service", contextId = "inventoryClient")
public interface InventoryClient {
    @GetMapping("/api/inventory/availability/{sku}")
    Availability getAvailability(@PathVariable("sku") String sku);
}
~~~

Enable **@EnableFeignClients** in the Spring Boot configuration matching the module packages. Nacos/LoadBalancer resolves **inventory-service** to provider endpoints; Nacos does not proxy HTTP requests.

If a consumer reports **No instances available** or **UnknownHostException**, inspect namespace/group/service name, Nacos client, LoadBalancer, and networking before increasing read timeouts. **Timeouts cannot fix wrong service identity.**

## 7. Configuring OpenFeign Timeouts and Read-Only Paths

### 7.1. application.yml for Inventory and Pricing

~~~yaml
server:
  port: 18090
spring:
  application:
    name: order-service
  cloud:
    nacos:
      discovery:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: ORDER_PLATFORM
    openfeign:
      client:
        config:
          inventory-service:
            connectTimeout: 150
            readTimeout: 300
            loggerLevel: basic
          pricing-service:
            connectTimeout: 100
            readTimeout: 200
            loggerLevel: basic
          payment-service:
            connectTimeout: 150
            readTimeout: 500
            loggerLevel: basic
~~~

**Units are milliseconds in Spring Cloud OpenFeign.** Each config key must match the client name or context ID used by the Feign client in your project; verify effective properties through tests. Configuration lookup by `contextId` versus Feign name can differ when multiple clients target the same service name.

Do not copy the same readTimeout across every API: payment mutations, status queries, read-only pricing, and inventory reservations have distinct profiles. A **150 ms connect timeout** may be too tight across regions or TLS handshakes; treat these as lab baselines and benchmark p95/p99 inside the actual VPC.

### 7.2. EnableFeignClients and Clients

~~~java
package com.example.shop.order;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
~~~

~~~java
package com.example.shop.order;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(name = "pricing-service")
public interface PricingClient {
    @GetMapping("/api/prices/{sku}")
    PriceQuote quote(@PathVariable("sku") String sku);
}

// PriceQuote is an application DTO that must be defined with compatible JSON mapping.
~~~

~~~java
@FeignClient(name = "inventory-service")
public interface InventoryClient {
    @GetMapping("/api/inventory/availability/{sku}")
    Availability availability(@PathVariable("sku") String sku);
}
~~~

**These snippets are project fragments**, not a single Java file holding multiple public classes. Import DTOs and verify API schemas, security headers, and Nacos group before running.

### 7.3. OpenFeign Default Retry and Avoiding Double Retries

Per official Spring Cloud OpenFeign docs, a **`Retryer.NEVER_RETRY`** bean is created by default (unlike core Feign). Accordingly:

- Without **a custom Retryer**, OpenFeign does not automatically retry I/O failures per core default.
- If using an outer **Resilience4j Retry**, recognize it as the retry manager.
- If enabling both a Feign Retryer and Resilience4j Retry, account for total attempts.
- If **MSE Gateway** also retries routes, control aggregate attempts across all tiers.

**Do not assume circuit breakers and retries are active merely because libraries sit on the classpath.** Write tests verifying actual behavior, instance names, and matched exception classes.

### 7.4. HTTP Client Timeout vs. Time Budget

In the **inventory-service** example with readTimeout 300 ms:

~~~text
Client attempt 1:
  connect + response <= client-specific timeout behavior

Retry if allowed:
  short backoff + attempt 2

Total operation:
  can exceed 300 ms unless explicitly bounded
~~~

OpenFeign `connectTimeout`/`readTimeout` semantics depend on the underlying HTTP client; no single property caps total time at 300 ms across two retries. With Spring Cloud CircuitBreaker TimeLimiter, examine executor behavior and cancellation support on blocking HTTP clients; never assume TimeLimiter rolls back server-side work.

### 7.5. HTTP Service Client / RestClient Alternative

With Spring Framework, a load-balanced **RestClient.Builder** can be used:

~~~java
@Bean
@LoadBalanced
RestClient.Builder serviceRestClientBuilder() {
    return RestClient.builder();
}
~~~

To configure RestClient timeouts, pick the appropriate **ClientHttpRequestFactory** (JDK HttpClient, Apache HttpClient5, or Reactor Netty) and set **connection/read/response timeouts on that library**. **RestClient does not read the `spring.cloud.openfeign...` properties** above.

## 8. Resilience4j: Circuit Breaker, Retry, and Semaphore Bulkhead Configuration

### 8.1. Choosing One Integration Style for the Lab

To avoid confusion:

- **Resilience4j standalone / Spring Boot 3 AOP** uses annotations like **@Retry, @CircuitBreaker, @Bulkhead** when importing **resilience4j-spring-boot3** and the AOP starter.
- **Spring Cloud CircuitBreaker Resilience4j** uses the abstraction/factory and may auto-wrap bulkheads depending on classpath.
- **Resilience4j Java decorators** can specify wrapper ordering explicitly without relying on AOP order.

In this lab, we select **Resilience4j standalone decorators** on a pricing read method to control *one retry policy* cleanly in isolated tests. MSE Governance and Sentinel **are disabled on this route** during baseline measurement.

### 8.2. Sample Spring Boot 3 Properties

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      pricingRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 50
        minimumNumberOfCalls: 20
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 250ms
        waitDurationInOpenState: 5s
        permittedNumberOfCallsInHalfOpenState: 3
  retry:
    instances:
      pricingRead:
        maxAttempts: 2
        waitDuration: 50ms
      paymentCapture:
        maxAttempts: 1
  bulkhead:
    instances:
      pricingRead:
        maxConcurrentCalls: 12
        maxWaitDuration: 0ms
      paymentCapture:
        maxConcurrentCalls: 4
        maxWaitDuration: 0ms
  timelimiter:
    instances:
      pricingRead:
        timeoutDuration: 600ms
        cancelRunningFuture: true
~~~

**Crucial:** Properties apply only when the library or integration actually looks up those **instance names**. Defining YAML instance names **does not automatically wrap every Feign call**. The programmatic snippet below builds standalone configs; **do not mix both and assume they share one instance** unless registries are explicitly wired.

**TimeLimiter** on asynchronous/future/reactive work is a **logical timeout**: when a CompletableFuture cancels or the caller expires, blocking HTTP/DB calls may continue if they do not honor interruption/cancellation. **Always set underlying transport timeouts** and enforce business idempotency.

### 8.3. Java Decorators Example with Explicit Ordering

~~~java
import java.time.Duration;
import java.util.function.Supplier;
import feign.FeignException;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;

// Fragment inside a service class; pricingClient is injected.
Bulkhead bulkhead = Bulkhead.of("pricingRead",
    BulkheadConfig.custom()
        .maxConcurrentCalls(12)
        .maxWaitDuration(Duration.ZERO)
        .build());

Retry retry = Retry.of("pricingRead",
    RetryConfig.custom()
        .maxAttempts(2)  // Includes initial attempt, so at most 1 retry
        .waitDuration(Duration.ofMillis(50))
        .retryOnException(error ->
            error instanceof FeignException
            && ((FeignException) error).status() == 503)
        .build());

CircuitBreaker breaker = CircuitBreaker.of("pricingRead",
    CircuitBreakerConfig.custom()
        .slidingWindowSize(50)
        .minimumNumberOfCalls(20)
        .failureRateThreshold(50)
        .waitDurationInOpenState(Duration.ofSeconds(5))
        .build());

Supplier<PriceQuote> once = () -> pricingClient.quote("SKU-001");
Supplier<PriceQuote> guardedAttempt =
    Bulkhead.decorateSupplier(bulkhead, once);
Supplier<PriceQuote> boundedRetry =
    Retry.decorateSupplier(retry, guardedAttempt);
Supplier<PriceQuote> completeOperation =
    CircuitBreaker.decorateSupplier(breaker, boundedRetry);

PriceQuote quote = completeOperation.get();
~~~

Explanation:

- Bulkhead wraps **each attempt**, releasing permits after every try so the 50 ms backoff does not hold permits.
- Retry allows at most **2 total attempts**, only on FeignException status=503; **never retry BulkheadFullException**, 400/401 errors, or payment mutations.
- CircuitBreaker sits outside retry and counts **logical operation outcomes** rather than each HTTP attempt.
- To enforce a **total deadline**, add an outer deadline-aware guard and shrink attempt timeouts to remaining budget. This snippet **does not cap absolute wall-clock time**.
- Do not deploy this verbatim to production without metrics, retry budgets, circuit slow-call thresholds, Nacos/auth config, and exception mapping.

### 8.4. Resilience4j Annotation Aspects Do Not Necessarily Match Conceptual Diagrams

Per Resilience4j Spring Boot 3 documentation, default aspect order is described roughly as:

~~~text
Retry (
  CircuitBreaker (
    RateLimiter (
      TimeLimiter (
        Bulkhead ( Function )
      )
    )
  )
)
~~~

This means an **outer Retry** can intercept and retry exceptions raised by inner wrappers depending on predicates. To have the breaker record one operation across 2 attempts, you may need **programmatic decoration** or adjusted aspect ordering. **Do not assume Section 5.2's diagram applies automatically to `@Retry + @CircuitBreaker`.**

### 8.5. Thread-Pool Bulkheads and Asynchronous Futures

~~~yaml
resilience4j:
  thread-pool-bulkhead:
    instances:
      reportExport:
        coreThreadPoolSize: 2
        maxThreadPoolSize: 2
        queueCapacity: 4
~~~

For long-running I/O, use asynchronous APIs with bounded queues and deadlines, adding thread-pool isolation when needed. In WebFlux/Reactive pipelines, blocking event loops destroys concurrency; reactive Resilience4j bulkheads are typically semaphore-based and must respect cancellation and backpressure semantics.

### 8.6. Should Circuit Breaker Health Drive Liveness?

No. An OPEN circuit breaker can represent **normal protective behavior** when a downstream fails while the order-service Pod remains healthy and serves other endpoints. If Kubernetes liveness reports DOWN based on circuit state, ACK will restart healthy Pods, triggering connection and retry storms.

To expose dependency health, use **readiness/metrics/alerts per policy**, never turning every degraded dependency into a restart trigger.

## 9. Spring Cloud Alibaba Sentinel: Flow Control, Degrade, and Concurrency Isolation

### 9.1. What Resources Does Sentinel Govern?

**Sentinel** protects resources such as URLs, methods, or outbound client calls. Spring Cloud Alibaba provides starters, the **@SentinelResource** annotation, flow rules, degradation/circuit breaking rules, system protection, parameter flow control, and supported integrations.

| Sentinel capability | Mechanism | Relevance to this lesson |
| --- | --- | --- |
| **Flow control** | Limits QPS or concurrency per resource/rule | Prevents traffic exceeding capacity |
| **Degrade/circuit breaking** | Rejects calls on slow/failure ratio per window | Fails fast when downstream is unhealthy |
| **System protection** | Caps load/RT/threads/entry QPS via server rules | Protects processes under resource pressure |
| **Hot parameter** | Throttles requests by argument/key | Stops a hot SKU/tenant from saturating |
| **Block handler** | Result returned when Sentinel blocks | Returns structured status instead of raw error |
| **Fallback** | Result on method exception per annotation semantics | Business degraded response |

**Sentinel resource QPS != payment provider concurrency**; if calls take 8 seconds, low QPS flow rules can still accumulate many in-flight calls. Use thread/concurrency isolation when threads must be protected.

### 9.2. Maven Starter and Resource Annotation

~~~xml
<dependency>
  <groupId>com.alibaba.cloud</groupId>
  <artifactId>spring-cloud-starter-alibaba-sentinel</artifactId>
</dependency>
~~~

Example **stable resource identifier** without embedding orderId:

~~~java
import com.alibaba.csp.sentinel.annotation.SentinelResource;
import com.alibaba.csp.sentinel.slots.block.BlockException;

@Service
public class PricingLookupService {
    private final PricingClient pricingClient;

    public PricingLookupService(PricingClient pricingClient) {
        this.pricingClient = pricingClient;
    }

    @SentinelResource(
        value = "pricing-lookup",
        blockHandler = "onBlock",
        fallback = "onFailure")
    public PriceQuote quote(String sku) {
        return pricingClient.quote(sku);
    }

    public PriceQuote onBlock(String sku, BlockException ex) {
        // PriceQuote.degraded(...) is an application-defined DTO factory.
        return PriceQuote.degraded(sku, "SERVICE_BUSY");
    }

    public PriceQuote onFailure(String sku, Throwable error) {
        return PriceQuote.degraded(sku, "UPSTREAM_UNAVAILABLE");
    }
}
~~~

**This Java snippet illustrates the mechanism**; PriceQuote, imports, and packages must be supplied, and cached prices must only be used if business policy permits. **`blockHandler`** catches Sentinel **`BlockException`**, while **`fallback`** handles method exceptions; pay attention to Sentinel exception tracking and rules governing both handlers. Never use a fallback on payment capture to emit a fake CAPTURED state.

### 9.3. Simple Flow Control Rule

Local rule example:

~~~java
import java.util.List;
import com.alibaba.csp.sentinel.slots.block.RuleConstant;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;

FlowRule rule = new FlowRule("pricing-lookup");
rule.setGrade(RuleConstant.FLOW_GRADE_QPS);
rule.setCount(20); // 20 QPS within Sentinel rule/caller scope
FlowRuleManager.loadRules(List.of(rule));
~~~

**Never call `FlowRuleManager.loadRules` per request.** It replaces the in-process rule set; this snippet is for lab initialization/testing, not durable distributed global quotas. Production requires rule ownership, persistence/dynamic datasources, and controlled rollout; across 10 Pods each capped at 20 QPS, aggregate traffic can reach **~200 QPS** under even distribution rather than 20 QPS cluster-wide.

### 9.4. Sentinel Degrade Differs from HTTP Timeouts

Sentinel can trip/degrade based on slow-response or error ratios over an **observation window and minimum request count**. It does not automatically set Feign's socket read timeout.

Example:

~~~text
Feign pricing readTimeout: 200 ms
Sentinel slow-response threshold: 250 ms
Sentinel degrade duration: 5 s
~~~

If every call times out via Feign at 200 ms, a Sentinel slow-response rule at 250 ms **may not measure slow calls as intended**, though timeouts may count as exceptions depending on exception statistics. Align thresholds carefully and prove behavior with metrics rather than enabling both unverified.

### 9.5. Dynamic Rules and Nacos Config

Per the **Spring Cloud Alibaba Sentinel Advanced Guide 2025.x**, Sentinel can load dynamic rules via a **Nacos data source**:

~~~yaml
spring:
  cloud:
    sentinel:
      datasource:
        rules:
          nacos:
            server-addr: ${NACOS_SERVER_ADDR}
            data-id: order-service-sentinel-rules
            group-id: SENTINEL_RULES
            data-type: json
            rule-type: flow
~~~

**Illustrates property structure only**, not a complete config file for every SCA branch. Add the matching datasource implementation dependency and authentication method for your version, and ensure the JSON schema matches `rule-type`. Using Nacos for **naming/discovery** does not automatically publish flow rules; this relies on Nacos Config and the Sentinel datasource integration.

If the datasource fails at startup, some integrations **only log an error** and allow the application to start: always inspect **effective rules/metrics**, never assuming Spring Boot Running proves flow rules loaded.

### 9.6. Sentinel Dashboard Is Not Automatic Production Governance

Sentinel Dashboard helps inspect resources/rules in compatible versions, but:

- Dashboard endpoints, credentials, and network access must be secured.
- Rules created through the dashboard may **not persist across restarts** without a backing datasource.
- High-cardinality resource names (per order ID) increase metadata and log load.
- If using **MSE Microservices Governance**, standardize on one approved source of rule management instead of making uncoordinated edits in both Dashboard and MSE console.

### 9.7. Choosing Between Sentinel and Resilience4j

| Criterion | Sentinel | Resilience4j |
| --- | --- | --- |
| Need Nacos dynamic resource rules | Native datasource integration | Custom dynamic config if desired |
| Per-method semaphore bulkhead | Sentinel thread/concurrency isolation per resource/rule | Explicit SemaphoreBulkhead API |
| Thread-pool bulkhead isolating threads | Do not substitute flow rules for executor isolation | FixedThreadPoolBulkhead/ThreadPoolBulkhead |
| Programmatic wrapper ordering | Resource entry/rule semantics | Decorator order explicitly controlled |
| Circuit breaker | Degrade rules | CircuitBreaker with sliding window |
| Retry | Does not replace application retry budgets | Retry module |
| Managed console policy | Dedicated MSE Governance when onboarded | Application-driven/YAML/actuator/metrics |

**Good protection is a unified policy**, not maximizing library count. You can combine Sentinel flow control with HTTP client timeouts without stacking the full Resilience4j retry/circuit suite on the same call.

## 10. Alibaba Cloud MSE: Gateway Policies vs. Microservices Governance

### 10.1. MSE Cloud-Native Gateway Timeout

Per **Microservices Engine: Configure a timeout policy** (March 11, 2026):

1. Open **MSE → Cloud-native Gateway → Gateways → gateway → Routes**.
2. Select the backend route and open **Policies → Timeout**.
3. Set a timeout period aligned with backend p99 and caller budget.
4. If the backend exceeds the timeout, Gateway returns **504**.
5. **Timeout=0 or disabling route timeout** means waiting indefinitely under this policy; avoid this for standard REST traffic.

**Note:** Gateway settings are **route-level**. Feign `connectTimeout`/`readTimeout` inside order-service, outbound payment APIs, DB connection pools, and business deadlines must still be configured independently.

### 10.2. MSE Cloud-Native Gateway Retry

Per **Configure a retry policy** (August 25, 2026), MSE Gateway can retry on:

- HTTP **5xx**: can cover connection failures, resets, and read timeouts per documentation.
- **reset**, **connect-failure**, **refused-stream**.
- **retriable-status-codes** supplied by the operator.
- gRPC statuses such as unavailable, resource-exhausted, or deadline-exceeded on corresponding routes.

In the console:

~~~text
MSE → Cloud-native Gateway → Gateways → Routes
  → select route → Policies → Retry
  Retry Times: 0..10, recommendation <=2
  Retry Condition: selected known-safe conditions
  Retry Status Codes: only for retriable-status-codes
~~~

**An easily missed detail:** August 2026 documentation notes that when **disabling a custom retry policy**, the gateway may **fall back to its internal default retry config (2 retries)**. Therefore, **turning off a custom rule does not guarantee zero retries in practice**. Use product-supported explicit settings and verify total attempts via wire captures/traces. Documentation describes **Retry Times=0** in an enabled rule as disabling retries for that rule; verify behavior on your gateway implementation.

### 10.3. Never Retry Monetary/Order POSTs at the Gateway Without Knowing Outcome

The Gateway sees only HTTP responses or resets, typically **without knowing whether a transaction inside payment-service committed**. For routes including `POST /capture` or `POST /reserve`:

- Disable gateway retries on **read timeouts** by default unless idempotency is proven.
- Selectively retrying requests that never reached the backend is possible, though proving **never sent to server** is not always achievable.
- Propagate and enforce **Idempotency-Key** end-to-end with RDS or provider-side uniqueness.
- On UNKNOWN state, return pending and query status rather than issuing a blind new charge.

**There is no universal rule that "retrying 5xx is always safe."** Decisions depend on resource method, business semantics, and connection failure mode.

### 10.4. MSE Microservices Governance Concurrency Isolation

Per **Configure isolation rules** (August 14, 2025):

- Requires **MSE Enterprise Edition** and **Microservices Governance enabled** for the application.
- Limits concurrent **threads/requests** per interface/dependency.
- When a slow dependency drives concurrent calls above threshold, rules **reject excess calls** instead of piling onto the stack.
- Console path: **Microservices Governance → Application Governance → API Details/Traffic management → Concurrency Isolation**.

Example:

~~~text
inventory-service /api/inventory/availability
  allowed concurrent calls: 30
payment-service /api/payment/capture
  allowed concurrent calls: 6
~~~

**Example numbers are not MSE defaults.** Isolation rules take effect only on workloads properly onboarded with compatible agents/editions; registering with MSE Nacos alone **does not enable governance**.

### 10.5. MSE Microservices Governance Circuit Breaking

Per **Configure circuit breaking rules** (August 27, 2026):

- Tracks **slow-call ratio or error/abnormal ratio**, minimum requests, and statistical window.
- **CLOSED → OPEN → HALF_OPEN**; after cooldown probes are allowed, with configurable progressive recovery.
- Targets **weak dependencies** where the app tolerates fallbacks or temporary unavailability.
- For critical payment dependencies that cannot fake success, do not map breaker rejections to "PAID"; fail explicitly or route to PENDING via a durable workflow.

**MSE governance circuit breaking differs from Gateway retries and Nacos discovery.** Avoid tuning MSE breaker, Sentinel degrade, and Resilience4j breaker thresholds on the same resource simultaneously without clear ownership and metrics mapping.

### 10.6. Application Governance and Gateway Operate at Different Hops

~~~mermaid
flowchart LR
    GW["MSE Gateway: route timeout/retry"] --> ORDER["order-service"]
    ORDER --> GOV["MSE Governance: downstream isolation/breaker"]
    GOV --> FEIGN["Feign client timeout"]
    FEIGN --> INV["inventory-service"]
~~~

One retry at the Gateway can replay **all of order-service processing**, even when order-service already retried pricing/inventory internally. Establish a **retry ownership matrix**:

| Operation | Gateway retry | Application retry | Bulkhead owner | Business fallback |
| --- | --- | --- | --- | --- |
| GET /products | Up to 1 retry | 0 or 1 (not stacked unconditionally) | Product/read pool | Labeled cache/stale |
| GET /inventory/availability | Typically 0 at Gateway | Max 1 budgeted retry | Inventory bulkhead | UNKNOWN |
| POST /inventory/reserve | 0 without idempotency contract | Only with key/outcome check | Inventory writer pool | PENDING/explicit fail |
| POST /payment/capture | 0 | 0 blind retries | Payment bulkhead | PENDING/status lookup |
| GET /analytics/report | Fail fast allowed | No synchronous retry needed | Dedicated analytics | 202 async job once persisted |

These policies are **study design suggestions** and must be approved by owners based on traffic, business semantics, data integrity, and route/API capabilities.

## 11. Aligning Resources and Timeouts on ECS/ACK

### 11.1. Networking and Discovery Are Not Application Resiliency

On Alibaba Cloud, a service call traverses:

~~~text
order-service Pod
  → Nacos/LoadBalancer resolves provider IP
  → VPC/CNI/Security Group
  → inventory-service Pod or ECS
  → HikariCP/RDS or Tair/OSS
~~~

Failure modes arise at distinct layers:

- **No instances available**: wrong service name/namespace/group, unhealthy instances, empty discovery cache.
- **Connection refused**: IP/port not listening, Pod stopped.
- **Connect timeout**: VPC/SG/routing/CNI/DNS/network path.
- **Read timeout**: overloaded server, slow RDS query, or blocking dependency.
- **BulkheadFullException**: caller concurrency cap reached.
- **CallNotPermittedException**: circuit breaker OPEN.
- **HTTP 429**: provider/gateway load shed per quota.
- **HTTP 504**: gateway/proxy timed out waiting for backend.

**Never increase read timeout to fix a wrong Nacos namespace or Security Group.** Doing so only holds request threads longer.

### 11.2. Timeouts and Connection Pools to RDS

Suppose 20 order-service Pods, each configured with:

~~~text
HTTP threads max:            100
Payment bulkhead permits:      6
Inventory bulkhead permits:   20
Hikari maximumPoolSize:       15
Rolling update overlap:      +25% Pods possible
~~~

Steady-state potential Hikari connections ≈ **20 × 15 = 300**, and during rollouts ≈ **25 × 15 = 375**. That upper bound excludes inventory-service, payment-service, monitoring, and DMS/DBA connections.

**Do not mechanically equate bulkhead permits to total DB connections**; each HTTP call may hold zero or multiple DB connections depending on transactions. Track Hikari **active, idle, pending**, RDS CPU/IOPS/locks, and request context.

### 11.3. Retries Can Overload Tair, OSS, and Payment Providers

| Downstream | Timeouts usually needed | Where are retries risky? |
| --- | --- | --- |
| RDS MySQL | Connection acquire, transaction/statement, deadlock budget | Blind duplicate INSERT/reserve |
| Tair cache | Connect/read, cache fallback TTL | Cache stampede, stale data |
| OSS | Connect/read/write, multipart upload idempotency | Re-uploading full objects, extra egress |
| HTTP payment | TLS/response, provider deadline | Double charge on unknown outcome |
| RocketMQ/Kafka producer | Send acknowledgement, broker availability | Duplicate events without event_id |
| Function Compute invocation | Function timeout, concurrency quota | 429 throttling, retry storm |
| External SaaS | Rate quota, Retry-After, outages | Account lockout or inflated bills |

**When working with OSS**, retrying GET is safer than retrying uploads/object creation, which requires object key/version, etag/checksum verification, and byte/network caps. **A request timeout does not guarantee data was not written to OSS.**

### 11.4. Application Pods and Graceful Drain

During an ACK rolling update:

1. Pod receives **SIGTERM**, readiness drops, stops receiving new requests.
2. Nacos client / MSE governance stops routing to the instance per supported mechanisms.
3. Application drains in-flight requests within the grace period.
4. HTTP clients honor timeouts and stop retrying once deadlines expire.
5. Outbox workers / Kafka consumers finish or yield in-flight messages per ACK/offset protocol.
6. Pod closes resource pools and HTTP connections.

~~~yaml
# Kubernetes Deployment fragment for LAB; do not apply verbatim.
spec:
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: order-service
          image: registry.example.invalid/shop/order-service:lab-v1
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 18090
            periodSeconds: 5
~~~

**A 90-second grace period does not alter Feign readTimeout and does not cancel an active payment capture.** Size it around transaction deadlines, Nacos propagation, traffic drain, and HPA lifecycle; avoid hard-killing during non-cancellable critical side effects.

### 11.5. ACK HPA and Sizing Bulkheads by maxReplicas

With **maxReplicas=30** and per-Pod payment bulkhead=6, potential in-flight payment calls reach **180**. If the payment provider caps concurrency at 100, you must:

- Reduce per-Pod permits (for example **3** across 30 Pods → 90).
- Or apply global admission/limits at the gateway or dependency layer.
- Or split payment workloads into a separate service with distinct scaling policies/quotas.
- Define crisp overload behavior: fail fast 503/PENDING rather than unbounded queuing.

**Scaling Pods via HPA will not fix a timing-out dependency** if the bottleneck is RDS or a third-party service. It can multiply retries and connections.

### 11.6. ALB/MSE Gateway and Request Buffering

Some gateways/proxies buffer or retry requests per route policy. For large bodies/uploads:

- Do not retry large POST bodies if the backend already received partial data without idempotency.
- Do not use synchronous 60-second APIs for work taking 10 minutes; return 202 with a **durable job ID** if business rules allow.
- For streaming/WebSocket/gRPC, apply protocol-appropriate deadlines/cancellations instead of copying REST readTimeouts.
- Count **ingress queue wait** and **upstream retries** inside user-visible p99, not only backend execution time.

### 11.7. Separating Critical and Non-Critical Dependencies

Do not lump all external services into one bulkhead:

~~~text
Critical:
  paymentCapture -> permits 4; no blind retry; PENDING/status lookup
  inventoryReserve -> permits 12; idempotency key; strict timeout

Optional:
  recommendation -> permits 20; cached fallback
  emailNotify -> durable outbox queue; async
  analytics -> Kafka/RocketMQ; backlog tolerated within retention
~~~

**Permits are illustrative placeholders** requiring workload benchmarks. Crucially, **each failure domain has its own capacity and fallback**, keeping a slow email API from exhausting checkout slots.

## 12. Observability: From User Request to Every Attempt

### 12.1. Dashboards Must Combine Timings and Outcomes

| Metric | Unit | Why it is needed |
| --- | --- | --- |
| **End-to-end latency p95/p99** | ms | From Gateway/ingress to user response |
| **Downstream attempt duration** | ms | Individual HTTP attempts to target service |
| **Backoff/queue wait duration** | ms | Non-working time still burning deadline |
| **Connection acquisition duration** | ms | Detects pool exhaustion |
| **Total attempts per logical request** | count | Detects retry amplification |
| **Retry rate per operation** | retries/s or % | Measures hidden added workload |
| **Circuit breaker state/opens** | state/count | Tracks fast-fail and recovery |
| **Bulkhead available permits/rejected** | count, rate | Reveals isolation limits hit |
| **Rate limiter rejected** | count, rate | Quota/load shedding |
| **HTTP 429/502/503/504 by route** | rate/% | Separates overload, gateway, and timeout faults |
| **RDS/Tair/OSS/downstream p95/CPU** | ms, % | Pinpoints root bottlenecks |
| **Idempotency duplicate/conflict outcomes** | count | Verifies business correctness |

**High "retry success" is not inherently healthy.** If 70% of requests need retries to succeed, the underlying service has a severe fault and cost/capacity usage rises.

### 12.2. ARMS/SLS/CloudMonitor and MSE Policy Metrics

On Alibaba Cloud:

- **ARMS** provides service maps, distributed traces, dependency p95/p99, exceptions, and thread profiles per integration level.
- **SLS** collects structured logs with traceId, service/instance, operation, attempt number, error category, and remaining deadline.
- **CloudMonitor** reports ALB/MSE Gateway/ECS/ACK/RDS resource metrics and alerts.
- **MSE Governance console** surfaces interface details: QPS, RT, concurrency, circuit/isolation rules when onboarded.
- **Sentinel Dashboard / Resilience4j Micrometer / Actuator** expose their own metrics; correlate route/resource names and tags to see which layer rejected calls.

Never assume a single dashboard correlates every source automatically. **Nacos service registry state** indicates membership, not HTTP success. Investigate both network/data plane signals and business outcomes.

### 12.3. Tracing Every Attempt Without Logging Secrets

Illustrative structured log:

~~~json
{
  "trace_id": "trace-001",
  "operation_id": "quote-1042",
  "caller": "order-service",
  "dependency": "pricing-service",
  "operation": "GET /api/prices/{sku}",
  "attempt": 2,
  "max_attempts": 2,
  "request_deadline_ms_remaining": 184,
  "attempt_timeout_ms": 150,
  "bulkhead": "pricingRead",
  "bulkhead_wait_ms": 0,
  "circuit_state": "CLOSED",
  "http_status": 200,
  "latency_ms": 102,
  "fallback_used": false
}
~~~

This is a **synthetic log**, not default output from ARMS, Resilience4j, or MSE. Never log Authorization headers, Cookies, DB passwords, card details, or raw personal payloads. Keep metric tags **low-cardinality**; use traceId/spanId for correlation rather than putting individual orderIds into metric tags.

### 12.4. Distinguishing Gateway 504 from Client Timeouts

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as MSE Gateway
    participant O as order-service
    participant P as pricing-service
    C->>G: GET /quote
    G->>O: Forward with route timeout 800 ms
    O->>P: Feign call, read timeout 1200 ms
    Note over G,P: 800 ms elapsed
    G-->>C: HTTP 504
    Note over O,P: O may still wait/call P
~~~

This is a **policy mismatch**. It does not mean the caller cancelled work or that backend transactions rolled back. Keep internal total deadlines **smaller than outer timeouts with safety margin**, propagate cancellation where supported, and set transport timeouts.

### 12.5. Distinguishing Bulkhead Saturation from an Open Circuit

| Observation | Likely cause | Priority |
| --- | --- | --- |
| Bulkhead rejected rises, circuit CLOSED, high CPU/DB | Capacity contention | Reduce concurrency, profile downstream |
| Circuit OPEN, downstream calls drop | High error/slow ratio | Investigate root cause, do not bypass breaker |
| High retry attempts, low success | Retry storm | Reduce retries, apply backoff, restore target |
| Gateway 504 while backend logs success | Outer timeout too short / ambiguous commit | Align deadlines, enforce idempotency |
| Feign connect timeout, Nacos list normal | SG/VPC/Pod IP/TLS/network | Verify direct connectivity |
| Feign read timeout, high RDS locks | Slow backend processing/DB | Tune SQL/indexes, lock contention, capacity |
| Duplicate payment captures | Unsafe retries / idempotency bug | Halt retries, reconcile ledger |
| HPA adds Pods while 503 rises | Shared downstream saturated | Enforce global limits/capacity, controlled scale-in |

### 12.6. SLOs and Alert Matrix

Define SLOs per **business endpoint**:

~~~text
quote GET:
  99% responses within 800 ms
  99.9% within 1500 ms
  stale pricing response only when labeled and TTL approved

checkout POST:
  no duplicate successful payment captures per operation_key
  outcome UNKNOWN/PENDING must be queryable
  99% initial response within 1500 ms (success or explicit pending)
~~~

**Values are lab targets, not Alibaba Cloud SLAs.** Measure failure responses as well, separating latency from availability: returning 503 in 2 ms does not count as meeting availability SLOs.

| Example trigger | Owner | Action required |
| --- | --- | --- |
| End-to-end p99 > 1.5 s for 10 min | App/SRE | Trace critical path + deadlines |
| Retry ratio > 20% for 5 min | App | Find failing target, curb amplification |
| Payment bulkhead rejection > 5% | Payment owner | Check capacity, queue/retry, PENDING state |
| Pricing circuit stuck OPEN | Pricing team | Root cause + recovery probe |
| Gateway HTTP 504 surge | Platform/app | Compare route timeout vs backend |
| Accepted payment stuck UNKNOWN | Business/on-call | Reconcile with external provider |
| Hikari pending rises above baseline | DBA/app | Review SQL/connection budgets |
| MSE governance rule unexpectedly active | Platform | Audit config changes |

Thresholds are illustrative and must be tuned to production SLOs; alerts need evaluation windows, owners, severities, and runbooks to avoid paging storms over brief self-healing OPEN states.

## 13. Security, Authorization, and Cost When Applying Resiliency

### 13.1. Retries Multiply Cost and Attack Surface

Heavy retrying does not only increase HTTP traffic; it also:

- Increases RDS QPS/IOPS, locks, and Hikari acquisition times.
- Increases Tair operations and cache misses/stampedes.
- Increases OSS GET/PUT requests and network egress.
- Increases Function Compute invocations or third-party SaaS API calls.
- Increases ARMS trace spans, SLS log ingestion, and retained bytes.
- Raises MSE Gateway/backend connections, CPU, and network spend.
- Can exhaust payment/email provider quotas and trigger throttling.

Relative cost model:

\[
C_{\mathrm{effective}}
\approx C_{\mathrm{initial\ attempts}}
+ C_{\mathrm{extra\ retry\ attempts}}
+ C_{\mathrm{compute/monitoring}}
+ C_{\mathrm{incident/reconciliation}}.
\]

With logical rate \(R=1{,}000\) req/s and average attempts **1.4**, downstream handles roughly **1,400 attempts/s** instead of 1,000. **This is a load calculation**, not an Alibaba Cloud price sheet. Actual billing depends on service, edition, Region, and payload size.

### 13.2. MSE Governance and Gateway Come With Product Requirements

- **MSE Cloud-native Gateway** offers route timeout/retry policies with separate billing by instance/edition and traffic.
- **MSE Microservices Governance** requires onboarding ACK/ECS/ACS apps and eligible editions/features; purchasing MSE Nacos alone does not include it.
- **Self-managed Sentinel** incurs Dashboard/dynamic datasource operational costs despite no managed governance license fee.
- **Resilience4j** runs in-app, yet oversized thread pools, retries, and verbose logging increase cloud resource consumption.

In labs, do not provision a new MSE Enterprise instance or upgrade editions solely to demonstrate a bulkhead; use local Resilience4j in Spring Boot and model MSE settings on paper.

### 13.3. RAM Roles, Network Access, and Secrets

| Component | Required permissions/config | Avoid |
| --- | --- | --- |
| ACK/ECS app | Workload RAM role, least-privilege VPC/SG | Root AccessKey in application.yml |
| MSE Nacos registry | Namespace/group auth, private endpoint | Unprotected public registry |
| MSE Gateway config | Operator permissions for route/retry/timeout edits | Letting everyone alter payment retry policies |
| MSE Governance | Operator rights for flow/circuit/isolation rules | Unaudited rule mixing |
| Payment provider | Short-lived secrets / approved KMS/Secrets Manager | Logging tokens/card numbers |
| SLS/ARMS logs | Redaction, access control, retention | Logging full bodies containing PII |
| RDS | Least-privileged DB user, unique constraints | Opening 0.0.0.0/0 for "testing" |

**Retries must never bypass authentication.** Never retry HTTP 401/403 by disabling TLS verification or falling back to a public endpoint. Fix expired credentials via proper token refresh rather than multiplying rejected calls.

### 13.4. Deadline and Idempotency Headers: Anti-Spoofing

An external client might send:

~~~text
X-Request-Deadline-Ms: 999999999999
X-Idempotency-Key: attacker-controlled
~~~

Never trust unvalidated client headers:

1. Gateway must **clamp deadlines** to max server policy and generate an internal correlation ID.
2. Propagating deadlines internally requires accounting for clock skew and input validation.
3. Scope idempotency keys by **authenticated principal/tenant + operation** so two users cannot collide on or hijack the same key.
4. Persist keys and business outcomes durably in RDS or a provider-backed idempotency store.
5. Size TTL/retention for payment settlement and audit windows; expiring too early allows delayed replays to trigger duplicate charges.
6. Never log keys alongside tokens/PII or treat them as authorization proof.

### 13.5. Bulkheads Do Not Replace Per-Tenant Quotas

A 20-permit semaphore can be monopolized by one noisy tenant, starving all others. For multi-tenant SaaS:

- Apply rate limits/quotas at the Gateway keyed by **authenticated identity**.
- Use fair queueing or priority lanes for critical operations.
- Isolate pools per downstream or tenant tier where workload justifies it.
- Avoid per-tenant metric tags across millions of tenants to prevent high cardinality; use log sampling and aggregated tiers.
- Curb bursts and enforce Retry-After backoff on abusive clients.

### 13.6. Change Management for Resiliency Rules

Before changing timeouts, retries, or bulkheads in production:

1. Document **owner**, affected routes/services, versions/editions, and current vs. pending rules.
2. Document business impact (403/429/503/504, payment idempotency).
3. Establish a **canary target**, baseline p95/p99, success/attempt rates, and load profile.
4. Roll out small, isolated changes; do not raise timeouts, retries, and maxReplicas simultaneously.
5. Watch ARMS traces, MSE rules, and logs on both caller and callee.
6. Define rollback rules, cutoff time, and No-Go criteria.
7. Audit control-plane edits via ActionTrail/MSE logs as supported.
8. Verify **effective rules** post-rollout rather than trusting Git YAML alone.

**Changing a timeout is a capacity change**, since requests hold threads and connections longer. Raising readTimeout from 500 ms to 5 seconds at 500 req/s can expand in-flight concurrency dramatically per Little's Law.

## 14. Runbook: Mitigating Timeouts and Retry Storms in Production

### 14.1. Correctness Comes First

| Priority | Action | Rationale |
| --- | --- | --- |
| P0 | Determine if duplicate payments/reservations occurred | Financial/data integrity |
| P0 | Disable unsafe retries suspected of causing duplicate side effects | Stop ongoing harm |
| P1 | Keep RDS/providers within safe capacity | Halt cascading failure |
| P1 | Distinguish Gateway/Feign timeouts from target failures | Fix the right layer |
| P1 | Track accepted vs. completed logical requests | Avoid false recovery signals |
| P2 | Restore p99/throughput | Recover SLO |
| P2 | Trim cost and extra attempts post-incident | Clean up temporary overrides |

### 14.2. 12-Step Response Procedure

1. **Open incident:** UTC timestamp, trace IDs, affected routes, error codes, recent deploys/changes.
2. **Verify business correctness:** payment ledger, accepted orders, duplicate operation keys, ambiguous outcomes.
3. **Measure request rates and attempts:** original requests/s, retry attempts/s, upstream retries, downstream requests/s.
4. **Inspect latencies:** end-to-end p95/p99, per-attempt, queue wait, and backoff.
5. **Classify failures:** connect timeouts, read timeouts, Gateway 504, 429, BulkheadFullException, CallNotPermittedException.
6. **Check Nacos discovery/network:** service instances, group/namespace, routable IP:port, SG/VPC/CNI.
7. **Inspect downstream health:** RDS locks/QPS, Tair errors, payment provider status/Retry-After.
8. **Verify effective policies:** MSE Gateway retry/timeout, MSE Governance, Sentinel, Resilience4j, Feign settings.
9. **Mitigate safely:** halt unsafe retries, throttle, tighten bulkheads, fail fast/open circuits where helpful; resist raising timeouts hastily.
10. **Fix root cause:** resolve SQL/API/network/credentials or provider capacity, and stagger recovery.
11. **Validate:** p95/p99 and success rate recover, attempts drop, circuits move HALF_OPEN→CLOSED, business ledger reconciles.
12. **Postmortem:** timeline, before/after configs, SLO impact, cost delta, automated regression tests.

### 14.3. Troubleshooting Decision Tree

~~~mermaid
flowchart TD
    A["Timeout / HTTP 5xx surge"] --> B{"Duplicate business side effects suspected?"}
    B -- "Yes" --> C["Stop unsafe retry; reconcile ledger"]
    B -- "No" --> D["Inspect request/attempt ratio"]
    C --> D
    D --> E{"Gateway retries or route timeout?"}
    E -- "Yes" --> F["Compare MSE route policy and internal deadline"]
    E -- "No" --> G["Inspect Feign/Sentinel/Resilience4j policy"]
    F --> H{"Downstream saturated?"}
    G --> H
    H -- "Yes" --> I["Throttle/limit concurrency; fix RDS/API"]
    H -- "No" --> J{"Nacos/network/connect errors?"}
    J -- "Yes" --> K["Check registry, VPC/SG, IP and TLS"]
    J -- "No" --> L["Inspect slow call, queue wait, GC, logs"]
    I --> M["Canary change + business verification"]
    K --> M
    L --> M
~~~

### 14.4. Symptom and Action Matrix

| Symptom | Possible cause | Priority response |
| --- | --- | --- |
| Gateway 504 at 800 ms, Feign timeout 1,200 ms | Outer deadline < inner timeout | Align budgets, reduce retries |
| Gateway 5xx spikes after enabling retry | Retry loop multiplies requests | Count attempts, disable effective retries per policy |
| Custom Gateway retry disabled yet retries continue | Internal default policy active | Check Gateway docs, set retry times=0 if supported, test |
| HTTP 429/Retry-After | Provider rate-limited | Honor backoff; fail fast if insufficient deadline |
| BulkheadFullException spikes | Pool undersized or slow downstream | Check per-Pod permits, queue/latency, RDS |
| Circuit stays OPEN | High error/slow ratio, failing probes | Profile target; allow limited probes only |
| Heavy Sentinel blocks while Feign is healthy | Flow rule too low or changed abruptly | Review effective rules, owner, traffic |
| Timeout on call whose payment already CAPTURED | Ambiguous commit | Idempotency/status lookup, never blind retry |
| Nacos lists instances yet connect times out | Stale Pod IP/SG/network issue | Direct endpoint connectivity test |
| OpenFeign UnknownHostException | Missing LB, logical name sent to DNS | Verify LoadBalancer starter and config |
| Saturated thread pool, low CPU | Blocking I/O / excessive timeouts | Shorten deadlines, bound bulkheads |
| RDS max connections reached | Excessive Pods × Hikari pools | Enforce global budget, fix SQL/capacity |
| HPA adds Pods and errors worsen | Shared bottleneck saturated | Stop scaling oscillation, apply quotas/ramp |
| TimeLimiter triggers yet backend still writes | Logical cancel != physical cancel | Enforce transport timeouts + status queries |
| Fallback reports fake PAID | Broken business mapping | Remove unsafe fallback, reconcile accepted txns |

### 14.5. Recovering After a Circuit Breaker Opens

- Confirm the target is **genuinely healthy** via direct endpoint checks/metrics, not merely cooldown expiration.
- Allow HALF_OPEN's bounded probes rather than forcing open→closed or clearing metrics.
- If the target is still cold or hot-looped, sudden traffic can trip OPEN immediately; ramp up gradually.
- Increase per-Pod permits only when downstream capacity and maxReplicas math remain safe.
- Verify whether rate limiters or gateways are still throttling after the circuit returns to CLOSED.
- Run business reconciliation if mutation timeouts occurred during the outage.

### 14.6. When to Disable Retries Completely

Temporarily turn off retries when:

- The provider is saturated and extra attempts mostly amplify failures.
- Failures are deterministic 401/403/400, schema bugs, or permanent error codes.
- Payment outcome is unknown and no idempotency/status-query contract exists.
- Remaining deadline cannot cover another attempt.
- A retry storm is already tripping circuits or rate limits.

**Disable retries at the right layer.** In MSE Gateway, disabling a custom rule may fall back to internal default retries; confirm via tracing and product-supported settings.

### 14.7. When to Offload to an Asynchronous Workflow

Prefer an outbox/RocketMQ/Function Compute asynchronous workflow when:

- Work takes minutes, exceeding reasonable HTTP request budgets.
- Long retries/backoffs are needed or upstream APIs frequently return 429.
- Business semantics permit returning **PENDING** and letting users poll job status later.
- Controlled replay, DLQ handling, and idempotency are required.

**Never return 202 merely because a job was pushed to an in-memory queue inside a Pod.** Durably commit to RDS/outbox or obtain a persistent broker publish ACK before confirming acceptance.

## 15. Case Study: Slow payment-service Causes Cascading Checkout Failures

### 15.1. Hypothetical Scenario

A shop runs Spring Cloud Alibaba/Nacos inside an Alibaba Cloud VPC:

~~~text
ALB → MSE Gateway → order-service (ACK, 12 Pods)
                       ├── pricing-service (ACK, 8 Pods)
                       ├── inventory-service (ACK, 6 Pods)
                       └── payment-service (ACK, 4 Pods)
                               └── external payment API

Peak arrivals:          600 checkout requests/s
Payment baseline:       p95 180 ms
Payment outage:         p95 5 s, 25% HTTP 503
Gateway route timeout:  2 s
Feign readTimeout:      3 s
Gateway retries:        2 extra attempts
Order retries:          2 extra attempts
Payment retries:        1 extra attempt
~~~

**Numbers define an educational scenario**, not a benchmark or Alibaba Cloud default config. This case intentionally misconfigures timeouts and retries to examine consequences.

### 15.2. Why the System Collapsed Despite Idle ACK CPU

If every tier retries to its maximum:

\[
N_{\mathrm{payment\ attempts,max}}
= 3\times3\times2=18
\]

for one logical checkout, ignoring earlier short-circuits. At **600 req/s** arrivals, the upper bound attempt rate approaches **10,800 payment requests/s**, even though users only sent 600 checkout intents/s. The payment provider saturates, and many attempts time out after the Gateway already sent 504.

**Low order-service CPU** does not mean health: threads are blocked waiting on HTTP, connection acquisition, and retries. At ~5 seconds latency, downstream concurrency can climb into the thousands even at modest throughput, causing connection storms.

### 15.3. Simulated Operational Metrics

| Indicator | Before incident | During incident |
| --- | --- | --- |
| Logical checkout req/s | 600 | 600 |
| HTTP upstream attempts/logical | 1.0 | 5.4 |
| Payment provider latency p95 | 180 ms | 5,000 ms |
| Gateway 504 | 0.1% | 22% |
| order-service active threads | 30% | 98% |
| Hikari pool pending | 0 | High |
| Retry attempts/s | 30 | Thousands |
| Confirmed duplicate payment events | 0 | Undetermined |
| Nacos provider instance count | Normal | Normal |
| Circuit breaker | Disabled | N/A |
| ARMS end-to-end p99 | 900 ms | >2 s / 504 |

Nacos still reports every Pod healthy because client heartbeats remain alive; **a healthy registry does not mean the payment provider is healthy**.

### 15.4. An Incorrect Remediation

An operator tries:

1. Raising Feign `readTimeout` from **3 to 10 seconds**.
2. Scaling order Pods from **12 to 60**.
3. Increasing Retryer attempts to **5**.
4. Increasing Hikari `maxPoolSize` from **20 to 60**.

Consequences:

- Gateway route timeout stays at **2 seconds**, so users still get 504.
- Backend attempts continue executing after 504 is returned.
- 60 Pods × 60 DB pool slots = **3,600 potential connections**, excluding other services.
- Extra retries risk multiple payment capture attempts with unknown outcomes.
- Compute and cloud bills climb without expanding external payment provider quotas.

**Upstream failures cannot be solved by blindly raising every threshold.**

### 15.5. Policy Revised Around Business Semantics

| Operation | Suggested timeout/budget | Retry | Bulkhead | Failure behavior |
| --- | --- | --- | --- | --- |
| GET pricing preview | 250 ms total | Max 1 retry on 503 with jitter | 20 per Pod | Approved cache/DEGRADED |
| GET inventory availability | 300 ms total | Max 1 retry on eligible GET | 15 per Pod | UNKNOWN |
| POST inventory reserve | 500 ms total | No blind retry; operation key | 8 per Pod | PENDING/status query |
| POST payment capture | 650 ms total response | **0 blind retries** | 4 per Pod | UNKNOWN/PENDING, reconcile |
| Gateway checkout route | ~1.2 s (example) | **0 per verified effective config** | Gateway quota | Explicit 503/504 |

These values are **design samples**, not a guarantee of p99 under 1.2 s. Measure real overhead; if the payment provider takes longer, move checkout to an async PENDING workflow backed by a **durable accepted state** before returning PENDING.

### 15.6. Handling an Unknown Payment Outcome

Suppose operation **pay-order-105** was captured by the provider, but the response from payment-service reset in flight:

~~~text
Order API receives timeout.
Order API records state = PAYMENT_PENDING.
Payment request idempotency key = pay-order-105.
Reconciliation worker queries provider by operation key/transaction reference.
Provider returns CAPTURED.
Order transitions to PAID exactly once through RDS unique key/state checks.
No new blind capture is sent.
~~~

If the provider lacks a status-query API or idempotency contract, reconcile against settlement statements under payment-team approval. **Never interpret a timeout as a payment rollback.**

### 15.7. Evaluating Recovery

Do not declare an incident resolved solely because Gateway 504s dropped. Confirm:

1. End-to-end checkout p95/p99 dropped and success rates recovered.
2. Attempts per checkout sit near **1**; retry storms have not returned.
3. Payment bulkhead rejections sit within acceptable limits, and unrelated endpoints serve normally.
4. External provider rates and latencies stabilized.
5. Every ambiguous operation has been reconciled.
6. Zero confirmed duplicate successful captures occurred.
7. RDS Hikari pending threads and max connections returned to baseline.
8. Circuit states stabilized; effective MSE/Sentinel rules match design.
9. ACK replicas and post-incident costs scaled back down sensibly.
10. Follow-up load tests and rollout guardrails are planned/added.

### 15.8. Practical Retry Budget Math

For quote GET with a 900 ms user budget and 200 ms reserved for gateway/logic, 700 ms remain:

~~~text
Pricing attempt 1 timeout      250 ms
Possible jitter backoff         50 ms
Pricing attempt 2 timeout      250 ms
Total configured attempts      550 ms
Remaining operation margin     150 ms
~~~

If the first attempt consumed 600 ms waiting on an uncounted connection pool, zero budget remains for a retry. Enforce an **operation deadline** and measure **queue acquisition time**, rather than just adding `readTimeout` figures on paper.

### 15.9. Lessons from the Case Study

- Set the **deadline budget first**, then design retry policies.
- Place a **bulkhead per dependency** so slow payments cannot starve all request workers.
- Retry only with verified **idempotency/outcome semantics** and remaining budget.
- **Gateway + application retries** require one clear owner and a total attempt cap.
- **Nacos health** reflects registry membership, not database or payment provider health.
- **Business metrics** determine true recovery, not merely lower HTTP error counts.

## 16. Hands-On Lab: Testing Timeouts, Retries, and Bulkheads on Microservices

**Permitted environment:** An owned ECS/ACK/Nacos/MSE lab or purely local Spring Boot applications. Without a cloud account, permissions, or budget, submit **configuration tables and clearly labeled simulated results** without provisioning MSE Enterprise instances.

### 16.1. Architecture and Prerequisites

~~~mermaid
flowchart LR
    GEN["curl / synthetic load generator"] --> GW["MSE Gateway optional"]
    GW --> ORD["order-service:18090"]
    ORD --> P["pricing-service:18091"]
    ORD --> I["inventory-service:18092"]
    ORD --> PAY["payment-service mock:18093"]
    ORD -. "Discovery" .-> NACOS["MSE Nacos / Nacos local"]
    P -. "Register" .-> NACOS
    I -. "Register" .-> NACOS
    PAY -. "Register" .-> NACOS
    ORD --> OBS["Actuator / ARMS / SLS metrics"]
~~~

**Do not connect a real payment gateway.** The lab payment-service simulates accepted/unknown/duplicate states strictly on synthetic data.

| Property | Lab example value |
| --- | --- |
| Java / Spring Boot | Java 21 / Boot 3.5.0 |
| Spring Cloud / Spring Cloud Alibaba | 2025.0.0 / 2025.0.0.0 |
| Nacos server | Compatible Nacos 3.x |
| Registry namespace/group | shop-lab / ORDER_PLATFORM |
| Pricing mock | GET /api/prices/SKU-001 |
| Inventory mock | GET /api/inventory/availability/SKU-001 |
| Payment mock | POST /api/payment/capture with operation_key |
| Gateway quote budget | 1,200 ms |
| Pricing total budget | 450 ms |
| Inventory total budget | 350 ms |
| Duplicate successful captures | 0 |
| Lab permits per Pod | Pricing 12, payment 4 |

All thresholds are **study assumptions**, not Alibaba Cloud SLAs. Never direct synthetic load at shared VPC or production resources.

### 16.2. Task A — Map Deadlines and Retry Ownership

| Hop | Outer deadline | Per-attempt timeout | Max attempts | Backoff | Semantics |
| --- | --- | --- | --- | --- | --- |
| Gateway → order | 1,200 ms | Gateway route 1,200 ms | 1 | 0 | Never retry mutations |
| order → pricing GET | 450 ms | 175 ms | 2 | 50 ms | Retry read-only 503 |
| order → inventory GET | 350 ms | 300 ms | 1 | 0 | Strict budget |
| order → payment POST | Defined by owner | 500 ms | 1 | 0 | Query outcome on timeout |

Nominal pricing worst-case: **175 + 50 + 175 = 400 ms**, leaving 50 ms overhead. That still **excludes connection acquisition and DNS** if client timeouts do not cover them, so measure actual wall-clock latency.

### 16.3. Task B — Build Downstream Mocks

~~~java
// Spring Boot LAB ONLY; supply imports, package, and matching DTOs.
@RestController
public class PricingMockController {
    @GetMapping("/api/prices/{sku}")
    public ResponseEntity<?> quote(
        @PathVariable String sku,
        @RequestParam(defaultValue = "ok") String mode
    ) throws InterruptedException {
        if ("slow".equals(mode)) {
            Thread.sleep(600); // Mock only; never use in production.
        }
        if ("unavailable".equals(mode)) {
            return ResponseEntity.status(503)
                .body(Map.of("error", "SYNTHETIC_503"));
        }
        return ResponseEntity.ok(Map.of(
            "sku", sku, "amount", 250000, "currency", "VND"));
    }
}
~~~

To switch modes from Feign, use dedicated test headers/routes or a test harness. Never expose **`mode=slow`** to production users. Create similar mocks for inventory and payment without touching real databases or providers.

### 16.4. Task C — Healthy Baseline

1. Start a local Nacos instance or authorized MSE lab.
2. Start pricing/inventory/payment mocks and verify registration.
3. Start order-service with Feign connect/readTimeouts from Section 7.
4. Send **50 GET quote requests** with bounded concurrency.
5. Record end-to-end p50/p95/p99 and per-dependency attempt durations.
6. Record attempts/logical request, retry count, and bulkhead active/available permits.
7. Confirm zero 429/503/504 responses aside from intentionally triggered tests.

| Metric | Healthy baseline |
| --- | --- |
| Logical GET requests | 50 |
| Total pricing attempts | Fill in |
| Retry ratio | Fill in |
| Success % | Fill in |
| End-to-end p95/p99 | Fill in |
| Bulkhead rejected | 0 expected under light load |
| Circuit state | CLOSED expected |

### 16.5. Task D — Slow Pricing and Timeouts

1. Enable **slow=600 ms** on the pricing mock lab.
2. Feign pricing `readTimeout` is **200 ms** per Section 7.
3. Send 20 requests; count timeouts and measure wall-clock times.
4. Compare **retry disabled** vs. **2 attempts with 50 ms backoff**.
5. Explain why constant 600 ms latency turns retries into pure amplified work.
6. Enforce a 450 ms total pricing deadline and verify calls respect the budget plus agreed margin.

**Do not raise `readTimeout` to 10 seconds** to accommodate a 600 ms mock against a 1.2 s user SLO.

### 16.6. Task E — Transient 503 Where Retry Helps

Scenario:

~~~text
First request for synthetic key test-503-001: HTTP 503
Second request for the same key: HTTP 200 with price
~~~

Verify:

- Retry predicate matches only 503 on the exact exception type.
- Max attempts = **2 including the initial attempt**, observed physical attempts = 2.
- Operation completes within the overall deadline.
- When the mock persistently returns 503, return explicit degraded/unavailable after budget; never retry endlessly.
- HTTP 400/401 responses are never retried.

**Test only on read-only GET**; do not clone this logic onto POST payment.

### 16.7. Task F — Bulkhead Saturation

Set pricing mock delay to **500 ms**, pricing bulkhead permits=2, `maxWaitDuration`=0. Fire **10 concurrent requests**:

~~~text
At most 2 calls admitted concurrently
Others rejected quickly / mapped to 503 BULKHEAD_REJECTED
No unbounded queue
~~~

Verify unrelated inventory requests still succeed; measure rejected count, wait duration, and thread pressure. Exact rejection counts depend on scheduling/retries; never claim exactly eight calls were rejected without measuring.

### 16.8. Task G — Circuit Breaker and Recovery

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      pricingRead:
        slidingWindowSize: 10
        minimumNumberOfCalls: 5
        failureRateThreshold: 50
        waitDurationInOpenState: 3s
        permittedNumberOfCallsInHalfOpenState: 2
~~~

1. Generate enough 503 failures to trip the breaker per policy.
2. Observe **CLOSED → OPEN** and verify downstream attempts drop.
3. After cooldown, send probes matching the **HALF_OPEN** quota.
4. Restore mock health and verify transition to **CLOSED** and successful responses.
5. Ensure no outer retry loop bypasses the breaker; measure **`not_permitted_calls`**.

### 16.9. Task H — Stacked Retries

Simulate Gateway retries = **2 extra attempts** and app retries = **1 extra attempt**:

~~~text
1 original logical GET
Gateway attempts: 3
Application downstream attempts per Gateway try: 2
Potential pricing attempts: 3 × 2 = 6
~~~

Submit: attempt counts from Gateway traces and order-service logs, end-to-end latency, where the outer deadline expired, and a redesign keeping **sensible total attempts ≤ 2** on the GET path. Without an MSE Gateway lab, **simulate on paper** rather than altering shared gateway policies.

### 16.10. Task I — Ambiguous Payment Commit

Use synthetic data and the payment mock:

1. Send POST with **`Idempotency-Key=pay-lab-001`**.
2. Mock persists **CAPTURED** in its lab store and intentionally drops the response.
3. order-service observes a timeout, records **PENDING/UNKNOWN**, and **never blind-retries capture**.
4. Client polls GET status by operation key.
5. Mock returns CAPTURED; order-service transitions once to PAID.
6. Replay the same idempotency key; confirm no second payment is created.

This is a **simulation**, using no real cards or external payment providers. If the idempotency store is an in-memory map, note explicitly that it is **not durable enough for production**.

### 16.11. Task J — Sentinel Flow Control

In a **separate lab profile**, enable the Sentinel starter and resource **`pricing-lookup`**:

1. Configure a local flow rule of 5 QPS per process.
2. Send 20 synthetic requests/s and observe `BlockException`/`blockHandler`.
3. Confirm responses never fabricate live payment prices.
4. Run multiple Pods and explain why 5 QPS local × N Pods != 5 QPS globally.
5. If testing a Nacos datasource, verify effective rules, persistence, and authorization.
6. Test a separate degrade rule and confirm it is not confused with Feign socket timeout.

**Do not enable Sentinel and the full Resilience4j stack together** in this comparison; benchmark them in separate profiles to isolate mechanics.

### 16.12. Task K — MSE Gateway/Governance Policy Review

If granted an **MSE Cloud-native Gateway lab**:

1. Inspect enabled route timeouts.
2. Check retry policies, distinguishing **custom vs. default** and actual observed attempts.
3. Set `Retry Times` per policy for lab GET routes without touching payment routes.
4. Simulate a backend slower than the route timeout and observe Gateway 504.
5. If an **MSE Enterprise Microservices Governance lab** is available, add a concurrency isolation rule for the pricing mock.
6. Verify MSE breaker recovery; contrast its rules with app-level Resilience4j/Sentinel.
7. Revert lab configurations after testing.

**Do not assume every account includes MSE Enterprise Governance.** Without access, submit a **simulated policy matrix** clearly marked as not live.

### 16.13. Task L — ACK Rollout, HPA, and Resource Limits

In the ACK lab:

- Record Pod count, `maxReplicas`, Hikari max pool, and per-Pod permits.
- Compute cluster max concurrent calls at `maxReplicas`.
- Simulate scaling 2→5 Pods; inspect MSE/Nacos instance updates and total attempts.
- Check readiness and graceful shutdown so discovery stops routing new requests to terminating Pods where supported.
- Never enable unbounded HPA while the payment mock is slow.

For example, **5 Pods × 4 payment permits = 20 potential in-flight calls**. If the provider quota is 12, lower per-Pod permits or add global admission.

### 16.14. Task M — Dashboard and PASS Criteria

| Metric / invariant | Before policy | After policy | PASS when |
| --- | --- | --- | --- |
| Logical req/s | Fill in | Fill in | Comparable load |
| Physical attempts/logical | Fill in | Fill in | Within retry budget |
| End-to-end p99 | Fill in | Fill in | Within user SLO |
| Pricing success % | Fill in | Fill in | Matches healthy baseline |
| Bulkhead rejected | Fill in | Fill in | Protects capacity, no silent drops |
| Circuit state | Fill in | Fill in | Matches fault/recovery |
| Gateway 504 | Fill in | Fill in | Root-caused and within tolerance |
| Duplicate payment captures | 0 | 0 | **0 confirmed duplicates** |
| Reconciled UNKNOWN payments | Fill in | Fill in | Accepted operations resolved |
| RDS CPU / Hikari pending | Fill in | Fill in | Within safe capacity |
| MSE effective rules | Fill in | Fill in | Matches approved policy |
| Cost estimate | Fill in | Fill in | Extra attempts/logs accounted for |

**Never declare PASS solely on low p99**: failing fast on every request in 1 ms yields great latency while failing availability. Business correctness is a hard gate.

### 16.15. Task N — Cleanup and Reporting

- Stop mock services and synthetic load generators.
- Revert only your own MSE Gateway/Enterprise Governance rules; never touch other users' rules.
- Shut down lab ACK/ECS resources and check MSE instance billing and ownership.
- Never delete shared Nacos namespaces or shared MSE instances.
- Delete temporary secrets and revoke unneeded temporary SG rules.
- Submit **architecture diagram, dependency/version matrix, timeout budget, retry ownership, bulkhead sizing, traces, test measurements, failure handling, cost, and cleanup evidence**.

**If measurements are simulated, label them clearly as simulated** rather than calling them live Alibaba Cloud load benchmarks.

## 17. Common Pitfalls and How to Avoid Them

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Raising all timeouts to 30 seconds | Threads/connections held long after user saw 504 | Allocate total deadlines + margins |
| Treating readTimeout as total request timeout | Retries/backoff push requests past SLO | Separate per-attempt from operation deadline |
| Setting only Gateway timeout | Feign/DB continue running past 504 | Configure internal deadlines and transport timeouts |
| Gateway retries 2x and app retries 2x | Attempts multiply to 9+ | Assign one retry-owning layer |
| Assuming Feign defaults match core Feign retries | Misjudged attempt counts | Spring Cloud OpenFeign defaults to NEVER_RETRY |
| Retrying HTTP 401/403 or 400 | Wasted load | Classify permanent errors |
| Retrying HTTP 429 immediately | Worsens overload | Honor Retry-After and deadline |
| Retrying POST payment after read timeout | Double charge | Idempotency key + status query |
| Assuming timeout rolls back DB transactions | Wrong business outcome | Durable state and reconciliation |
| Fallback returning fake PAID/RESERVED | Financial or inventory corruption | PENDING/UNKNOWN or explicit failure |
| Returning HTTP 200 on circuit OPEN | Hides errors from monitoring | Business-safe degraded contract |
| Sharing one bulkhead across all dependencies | Slow payment blocks inventory/email | Dedicated bulkhead per failure domain |
| Unbounded thread pools/queues | OOM, high latency, stale jobs | Fixed/bounded pools and load shedding |
| Bulkhead=20 with HTTP pool=4 | Permits held waiting on sockets | Align resource limits |
| Calling 10 Pods × 12 permits global=12 | Overloads provider | Calculate maxReplicas × permits |
| Setting breaker minimumCalls=1 on low traffic | Spurious OPEN on 1 error | Raise minimum calls + sliding window |
| Retrying CallNotPermittedException | Spams an OPEN breaker | Filter retry predicates properly |
| Assuming TimeLimiter cancel stops server execution | SQL/HTTP side effects still run | Transport timeouts and idempotency |
| Adding Resilience4j YAML without wiring code | No real runtime protection | Enable AOP, decorators, or factory wrappers |
| Assuming @Retry + @Bulkhead follow visual order | Unexpected stats/permit holding | Test aspect order or use decorators |
| Treating Sentinel flow rule as global cluster quota | N Pods multiply capacity | Use MSE/global admission when global caps matter |
| Unpersisted Sentinel Dashboard rules | Rules vanish on restart | Dynamic datasource + auditing |
| Treating MSE Nacos starter as MSE Governance | Console rules have no effect | Onboard governance agent and eligible edition |
| Assuming custom Gateway retry off = zero retries | Internal default may still retry | Inspect effective policies and traces |
| Enabling MSE breaker, Sentinel degrade, and Resilience4j together | Double protection hard to debug | Ownership matrix and canary tests |
| Scaling ACK HPA Pods when RDS saturates | Connection/retry storms | Cap concurrency, fix target |
| Judging business health from Nacos registry | RDS/payment still failing | Track ARMS HTTP/RDS metrics |
| Ignoring retries per logical request | Hidden load goes unseen | Log attempt index and retry ratio |
| Putting orderId in metric labels | High-cardinality explosion | Use trace/log correlation and low-card labels |
| Exposing Actuator metrics unauthenticated | Leaks infrastructure internals | Restrict via RAM/network/Spring Security |
| Relying on Redis locks instead of durable idempotency | Lease expiry/failover permits duplicates | RDS unique keys + state machine |
| Applying HTTP retries blindly to Kafka consumers | Duplicate or dropped events | Dedicated delivery/idempotency rules |
| Running Developer MSE for production HA governance | Outage/billing/feature mismatch | Verify edition, SLA, and feature scope |
| Changing multiple policies simultaneously | Ambiguous root cause | Canary single changes with rollback plan |

## 18. Self-Check Questions

**1. Why doesn't a 300 ms read timeout guarantee a Gateway response under 300 ms?**

Connect/DNS/pool acquisition, application processing, queue waits, retries/backoff, and proxy/gateway overhead all add time. You need a total end-to-end deadline.

**2. How do connect timeout and read timeout differ?**

Connect timeout bounds establishing a connection; read/response timeout bounds waiting to read a response per HTTP client semantics. Neither spans the entire logical operation alone.

**3. Why does ALB idle timeout differ from a business request deadline?**

Idle timeout tracks connection inactivity; business deadlines govern total time allowed to fulfill user intent across all hops and retries.

**4. With 2 attempts of 300 ms each and a 50 ms backoff, what is the nominal worst-case total?**

\(300 + 50 + 300 = 650\) ms, excluding DNS, queue wait, and client-specific overhead.

**5. If Gateway route timeout is 800 ms while Feign readTimeout is 1,200 ms, what is the risk?**

The Gateway may return 504 while Feign and the backend keep running, causing wasted work and ambiguous mutation outcomes.

**6. Why must deadline propagation be clamped at the Gateway?**

External clients can inject arbitrarily large or fake deadlines. The Gateway clamps deadlines to policy; each process measures elapsed time with monotonic timers while accounting for clock skew across hosts.

**7. When is retrying allowed?**

When the error is likely transient, the operation is safe/idempotent, budget remains, downstream rate/capacity limits are respected, and attempt count is capped.

**8. Should HTTP 400 or 401 be retried indefinitely?**

No. Those indicate deterministic input or auth errors; fix the payload or credentials instead of repeating requests.

**9. What should you do on HTTP 429 with Retry-After 2 seconds when only 300 ms remain in the deadline?**

Waiting 2 seconds violates the synchronous deadline; return an explicit failure or durable async acceptance if business rules permit.

**10. If Gateway retries 2 extra times and the app retries 2 extra times, what is the max attempts on a simple chain?**

\(3\times3=9\) downstream attempts per logical request if every tier exhausts retries.

**11. Why is retrying POST payment after a timeout dangerous?**

The server may have committed the capture while the response was lost; resending risks double-charging without provider-side idempotency.

**12. Can idempotency keys live only inside Pod memory?**

Not safely in production: Pod restarts or scaling lose keys. Durable transactional state, outcomes, and uniqueness belong in a persistent store.

**13. What does a semaphore bulkhead protect?**

Concurrent executions within a process or resource; once permits run out, calls reject or wait briefly per policy.

**14. How does `FixedThreadPoolBulkhead` differ from `SemaphoreBulkhead`?**

Thread-pool bulkheads allocate a dedicated executor and bounded queue; semaphores cap concurrency without spawning a separate thread pool.

**15. Does bulkhead=4 per Pod across 30 Pods mean global concurrency=4?**

No. Potential concurrent calls can reach **120**; enforce global admission or rate limiting when downstream quotas are lower.

**16. Why doesn't a 100 QPS rate limit prevent 1,000 in-flight requests?**

If each request takes 10 seconds, concurrent in-flight requests approach 1,000 by Little's Law.

**17. How do circuit breakers and bulkheads differ?**

Breakers use error/slow-call statistics to trip OPEN and fail fast; bulkheads reject based on concurrent capacity even while the breaker remains CLOSED.

**18. What are the three circuit breaker states?**

CLOSED, OPEN, HALF_OPEN; HALF_OPEN admits a small number of probes to verify recovery.

**19. Why shouldn't validation 400 errors count as circuit failures by default?**

Validation 400 is usually normal client error behavior rather than service illness; counting it can falsely trip the breaker.

**20. Should a fallback return PAID when payment-service times out?**

No. Check the authoritative outcome/idempotency state, returning PENDING/UNKNOWN or an explicit failure.

**21. What does the ordering between `@Retry` and `@CircuitBreaker` affect?**

It changes whether the breaker counts per-attempt or per-logical outcomes, which exceptions each layer sees, and whether retries hit an open breaker; inspect AOP aspect order.

**22. Which `Retryer` does Spring Cloud OpenFeign use by default?**

Spring Cloud configures **`Retryer.NEVER_RETRY`** per docs, differing from core Feign's default; configure retries explicitly if needed.

**23. Which properties configure OpenFeign connectTimeout/readTimeout?**

`spring.cloud.openfeign.client.config.<client>.connectTimeout` and `readTimeout`, normally in milliseconds; they do not enforce a total multi-attempt deadline.

**24. Which Boot/Cloud versions pair with Spring Cloud Alibaba 2025.0.0.0?**

Spring Boot 3.5.x / Spring Cloud 2025.0.x, bundling Sentinel 1.8.9 per the published SCA BOM.

**25. Does Resilience4j YAML automatically protect every method sharing that name?**

No. It must be wired via annotations/AOP, programmatic decorators, or Spring Cloud CircuitBreaker factories with matching instance IDs.

**26. Does `TimeLimiter cancelRunningFuture=true` guarantee stopping remote SQL or payment work?**

No. Caller-side cancellation may not abort blocking HTTP or server transactions; enforce transport timeouts and business idempotency.

**27. What is Sentinel's `@SentinelResource` used for?**

Naming a resource so Sentinel can enforce flow/degrade rules, `blockHandler`, and `fallback` per annotation semantics.

**28. Is a local 20 QPS Sentinel FlowRule across 10 Pods equal to 20 QPS globally?**

No. Counters operate per process scope; total traffic can approach 200 QPS if evenly balanced, requiring global policies for global caps.

**29. Does having Nacos Discovery mean Sentinel dynamic rules load automatically?**

No. Sentinel's Nacos datasource / Nacos Config requires explicit setup and permissions beyond the Discovery starter.

**30. Are MSE Nacos registry and MSE Microservices Governance the same thing?**

No. Registry serves instance lists; Governance requires onboarding and eligible editions to enforce circuit/isolation/traffic policies.

**31. What does MSE Gateway route timeout=0 mean?**

Per MSE Gateway route timeout docs, setting 0 or disabling the policy waits indefinitely under that rule; unsuitable for standard REST calls.

**32. Does disabling a custom MSE Gateway retry rule guarantee zero retries?**

No. 2026 docs note it may fall back to internal default retries; verify effective config and trace attempts.

**33. What are the prerequisites for MSE concurrency isolation rules?**

An active MSE Enterprise Edition and application onboarding to Microservices Governance, per documentation.

**34. Why shouldn't you scale ACK Pods when the payment provider slows down?**

Adding Pods multiplies concurrent calls and retries, risking third-party quota breaches, higher cloud bills, and worse overload.

**35. Should a Kubernetes liveness probe fail just because a circuit breaker is OPEN?**

No; the Pod can still be healthy for other endpoints. Mass restarts trigger storms; use metrics/alerts and distinct readiness policies instead.

**36. Why track attempts per logical request?**

One user intent can spawn many physical attempts across Gateway/Feign/Retry; this metric uncovers retry amplification.

**37. Should bulkhead rejections and OPEN circuits be fixed by increasing timeouts?**

Not by default. Diagnose capacity limits or target failures and fix SQL/network/policies; raising timeouts often worsens exhaustion.

**38. When should you return `202 Accepted` instead of a synchronous response?**

When work has been **durably persisted** in DB/outbox/queue with a queryable job ID/status matching an async workflow.

**39. Why shouldn't a Redis lock serve as the sole guarantee of once-only payment?**

Locks can expire or lose state on failover while a transaction continues; rely on durable uniqueness, state machines, and provider idempotency contracts.

**40. What closes a timeout/retry-storm incident?**

End-to-end SLOs restored, physical attempts/logical near baseline, downstream stable, bulkheads/breakers behaving properly, all ambiguous payments reconciled with zero confirmed duplicates, and costs/temporary overrides cleaned up.

## 19. Glossary

| Term | Explanation |
| --- | --- |
| **Distributed system** | Independent services communicating over a network |
| **Upstream / downstream** | Calling service / called service |
| **Service discovery** | Resolving service instances via Nacos/registry |
| **ALB** | Application Load Balancer |
| **MSE Gateway** | Managed gateway in Microservices Engine |
| **MSE Microservices Governance** | Traffic/circuit/isolation management for onboarded workloads |
| **Spring Cloud Alibaba** | Integrations for Nacos, Sentinel, and Alibaba ecosystem services |
| **Nacos** | Naming/discovery and configuration service |
| **OpenFeign** | Declarative HTTP client in Spring Cloud |
| **RestClient/WebClient** | Synchronous / reactive HTTP clients in Spring |
| **Spring Cloud LoadBalancer** | Client-side instance selection |
| **Connect Timeout** | Time limit for establishing a connection |
| **Read Timeout** | Time limit waiting/reading responses per HTTP client |
| **Response Timeout** | Client-implementation response wait limit |
| **Idle Timeout** | Time limit for inactive connections |
| **Deadline / Time Budget** | Cutoff time or remaining budget to complete an operation |
| **Timeout Propagation** | Passing deadlines across service hops |
| **Retry / Max Attempts** | Retrying failures and total tries including the initial attempt |
| **Retry Budget** | Bounds on retry attempts, rate, or time |
| **Exponential Backoff** | Exponentially increasing delay between retries |
| **Jitter** | Randomizing delays to prevent synchronized retries |
| **Retry-After** | HTTP header suggesting when to retry |
| **Idempotency** | Repeated executions of the same intent avoiding duplicate side effects |
| **Idempotency Key** | Key uniquely identifying a business operation |
| **Ambiguous Commit** | Transaction may have succeeded while the response was lost |
| **Transactional Outbox** | Business row and event record committed in one DB transaction |
| **Bulkhead** | Isolating capacity/concurrency per dependency or resource |
| **Semaphore Bulkhead** | Bounding concurrent executions via permits |
| **ThreadPool Bulkhead** | Isolation using a dedicated bounded worker pool and queue |
| **Circuit Breaker** | Failing fast when a dependency exceeds error/slow thresholds |
| **CLOSED/OPEN/HALF_OPEN** | Active, rejecting, and recovery-probing circuit states |
| **Rate Limiter** | Limiting requests per unit time |
| **Load Shedding** | Proactively dropping traffic beyond capacity |
| **Fallback** | Alternative outcome or path when primary execution fails |
| **Degraded Response** | Labeled limited output, typically stale/unknown/pending |
| **Sentinel** | Flow control and degradation engine in Spring Cloud Alibaba |
| **SentinelResource** | Annotation identifying a resource for Sentinel rules |
| **Resilience4j** | Java fault-tolerance library for retry, circuit, bulkhead, and time limiter |
| **TimeLimiter** | Logical timeout around asynchronous operations |
| **AOP Aspect Order** | Nesting precedence of wrapper annotations |
| **Feign Retryer.NEVER_RETRY** | Spring Cloud OpenFeign default no-retry policy |
| **HikariCP** | Common JDBC connection pool in Spring Boot |
| **Nacos Metadata** | Attributes attached to service instances; not traffic encryption |
| **ACK** | Alibaba Cloud Container Service for Kubernetes |
| **ECS** | Elastic Compute Service |
| **RDS** | ApsaraDB RDS managed relational database |
| **Tair** | Managed cache/data service |
| **OSS** | Object Storage Service |
| **ARMS** | Application Real-Time Monitoring Service |
| **SLS** | Simple Log Service |
| **CloudMonitor** | Cloud metrics and alerting |
| **Trace ID / Span ID** | Identifiers correlating requests across services/hops |
| **p95 / p99** | Latency percentiles: 95%/99% of observations fall below threshold |
| **SLO** | Service Level Objective |
| **High Cardinality** | Excessive distinct values in metric labels |
| **Canary Release** | Exposing features/policies to a small slice of traffic |
| **Rollback / Roll-forward** | Reverting configuration / fixing forward |
| **Graceful Drain** | Stopping new requests and completing in-flight work before shutdown |

## Official References

The sources below come from **Alibaba Cloud**, **Spring Cloud/Spring Framework**, and **Resilience4j**, grounding this guide for **2026** environments. Parameters and APIs may vary across Spring Boot 3.5/4.0, Spring Cloud 2025.0/2025.1, SCA Sentinel 1.8.9, MSE editions/Regions, and HTTP clients. Numbers in examples (ms, QPS, permits, Pods) are **lab assumptions**, not universal defaults or SLAs.

### A. Spring Cloud Alibaba and Sentinel

1. [Spring Cloud Alibaba – 2025.x release notes, compatibility matrix](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/).
2. [Spring Cloud Alibaba – Sentinel overview, current limiting and downgrade](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/overview/).
3. [Spring Cloud Alibaba – Sentinel quick start, @SentinelResource](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/quick-start/).
4. [Spring Cloud Alibaba – Sentinel advanced guide, dynamic rules and RestTemplate](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/advanced-guide/).

### B. Spring Cloud, OpenFeign, and CircuitBreaker

5. [Spring Cloud OpenFeign – timeout, default Retryer, and circuit breaker](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html).
6. [Spring Cloud CircuitBreaker – Resilience4j configuration](https://docs.spring.io/spring-cloud-circuitbreaker/reference/spring-cloud-circuitbreaker-resilience4j/circuit-breaker-properties-configuration.html).
7. [Spring Cloud CircuitBreaker – Bulkhead pattern support](https://docs.spring.io/spring-cloud-circuitbreaker/reference/spring-cloud-circuitbreaker-resilience4j/bulkhead-pattern-supporting.html).
8. [Spring Cloud CircuitBreaker – Bulkhead properties](https://docs.spring.io/spring-cloud-circuitbreaker/reference/spring-cloud-circuitbreaker-resilience4j/bulkhead-properties-configuration.html).
9. [Spring Framework – REST clients and HTTP request factories](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html).

### C. Resilience4j

10. [Resilience4j – Getting Started, Java decorators and retry](https://resilience4j.readme.io/docs/getting-started).
11. [Resilience4j – Spring Boot 3 configuration/annotations/aspect order](https://resilience4j.readme.io/docs/getting-started-3).
12. [Resilience4j – Bulkhead design and implementations](https://resilience4j.readme.io/docs/bulkhead).

### D. Alibaba Cloud MSE

13. [MSE Cloud-native Gateway – Configure route timeout policy (2026)](https://www.alibabacloud.com/help/en/mse/user-guide/configure-timeout-policy).
14. [MSE Cloud-native Gateway – Configure retry policy (2026)](https://www.alibabacloud.com/help/en/mse/user-guide/configure-retry-policy).
15. [MSE – Configure route and backend policy](https://www.alibabacloud.com/help/en/mse/user-guide/create-route).
16. [MSE Microservices Governance – Capabilities and onboarding](https://www.alibabacloud.com/help/en/mse/user-guide/microservice-governance/).
17. [MSE Microservices Governance – Concurrency isolation rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-isolation-rules-1).
18. [MSE Microservices Governance – Circuit breaking rules (2026)](https://www.alibabacloud.com/help/en/mse/user-guide/configure-circuit-breaking-rules-1).

### E. Further Reading Before Production

19. [Spring Cloud OpenFeign – Fallbacks, CircuitBreaker names, Retryer](https://docs.spring.io/spring-cloud-openfeign/docs/current/reference/html/).
20. [Spring Cloud CircuitBreaker – TimeLimiter and properties priority](https://docs.spring.io/spring-cloud-circuitbreaker/docs/current/reference/html/spring-cloud-circuitbreaker-resilience4j.html).

### Summary

Resiliency design across microservices must start from **business correctness and end-to-end deadlines**. Allocate timeouts per hop, retry only with **idempotency/deterministic outcome semantics, budgets, and backoff**, isolate slow dependencies with **bulkheads**, and use **circuit breakers** to fail fast under sustained errors. Assign clear policy owners across **MSE Gateway, MSE Governance, Sentinel, Resilience4j, and OpenFeign**; verify real retry behavior with traces because internal defaults can differ from a console toggle. For **payment/inventory mutations**, timeouts do not roll back transactions: implement durable idempotency and reconciliation. A system that responds quickly yet **loses orders or double-charges** still fails its requirements.
