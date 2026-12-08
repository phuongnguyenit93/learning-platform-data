# Sentinel and Designing Flow Control or Circuit Breaking with Spring Cloud Alibaba

## 1. Context: Flash Sale Slows Inventory and Brings Down Orders

An e-commerce platform runs Spring Boot microservices on **Alibaba Cloud ACK/ECS**. `orders-service` receives requests through API Gateway/ALB, calls `inventory-service` to reserve stock, `pricing-service` for price quotes, `payment-service` to charge payments, and persists transactions in RDS/PolarDB. A sudden promotional campaign drives 20x traffic; Inventory begins responding slowly, downstream waiting connections and threads build up, and Orders starts returning HTTP 5xx. This is a **cascading failure**: failure in one dependency spreads across multiple services.

A naive fix is scaling up Orders Pods. Yet adding Pods while the **Inventory DB is already saturated** increases concurrent waiting requests, degrading the entire system faster. Another naive fix is returning a fallback `stockAvailable=true`; it hides technical errors on dashboards while overselling inventory.

**Sentinel**, integrated into **Spring Cloud Alibaba (SCA)**, provides **flow control (rate/concurrency limiting), circuit breaking (temporarily opening unstable call paths), system protection, and traffic shaping**. It places protective boundaries around exact resources, yet **does not replace** business validation, transactional idempotency, retry policies, or the source-of-truth database.

Within the **Microservices with Spring Cloud Alibaba** chapter of **CLOUD_PROVIDERS_ALIBABA**, this lesson pairs Spring Boot/SCA concepts with Alibaba Cloud infrastructure: Nacos for rule config, ACK/ECI/ECS for replicas, API Gateway/ALB for edge traffic, RDS/PolarDB as downstream stores, RocketMQ/SMQ for async buffering, RAM/VPC for protecting configs, and CloudMonitor/SLS/ARMS for observability. We focus on **choosing flow control vs. circuit breaking**, setting thresholds and fail-safe behaviors, testing, and real operations.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Explain why **QPS limits**, **concurrent-thread isolation**, and **circuit breakers** are not interchangeable.
2. Define resource boundaries for HTTP endpoints, Feign calls, business units, and downstream DB/HTTP/RocketMQ dependencies.
3. Design `FlowRule` by QPS or concurrent threads; understand **direct/relate/chain** and **fast reject/warm-up/uniform queue**.
4. Design `DegradeRule` by **slow request ratio, error ratio, and error count** with `minRequestAmount`, `statIntervalMs`, `timeWindow`, and **CLOSED/OPEN/HALF_OPEN** states.
5. Integrate SCA Sentinel with `@SentinelResource`, `blockHandler`, `fallback`, OpenFeign, and Spring Cloud Gateway per matching version.
6. Distinguish **in-memory rules**, **Sentinel Dashboard**, and **persistent rule datasources on Nacos**, preventing rules from disappearing on Pod restarts.
7. Understand **per-instance** limits across multiple ACK Pods and when a cluster token server or API Gateway rate limiting is needed.
8. Select safe HTTP responses/fallbacks: 429/503, `Retry-After`, flagged stale reads, and never reporting payment success when dependencies fail.
9. Define metrics, SLOs, load/chaos tests, rollouts, alerts, security, and costs.
10. Complete labs on flash sales, Inventory failures, half-open probes, dynamic Nacos rules, and p95/p99 and block-rate analysis.

**Core message:** *Flow control protects capacity when too many requests arrive; circuit breaking protects callers when a dependency turns unhealthy.* Both must accompany **timeouts, concurrency budgets, idempotency, and business correctness**.

## 2. Architecture Map and Where to Place Guardrails

```mermaid
flowchart TB
    U["Client / Mobile"] --> APIG["Alibaba Cloud APIG / ALB"]
    APIG --> ORD["Orders Pods on ACK"]
    ORD -->|"sync HTTP"| INV["Inventory Pods + RDS"]
    ORD -->|"sync HTTP"| PAY["Payment service / provider"]
    ORD -->|"sync HTTP"| PRICE["Pricing service / cache"]
    ORD -->|"async event"| MQ["RocketMQ / SMQ"]
    MQ --> NOTIFY["Email / Analytics workers"]
    N["Nacos config: flow/degrade rules"] -.-> ORD
    S["Sentinel engine in each app instance"] -.-> ORD
    S -.-> INV
    M["SLS/ARMS/CloudMonitor + metrics"] -.-> S
```

The diagram shows **multiple overload protection layers**:

| Layer | Tool | Primary Problem Handled | What It Does Not Replace |
| --- | --- | --- | --- |
| Internet/edge | APIG, WAF, ALB, authentication/rate limits | Abuse, inbound bursts, per-client quotas | Business resource isolation |
| Service runtime | Sentinel `FlowRule` | Per-resource QPS or concurrent calls | Global quota across all Pods if using local rules only |
| Dependency health | Sentinel `DegradeRule` | Slow/failing downstream, auto trip | HTTP timeouts or payment outcome verification |
| Thread/connection pools | Bounded executors, DB pools, Feign/HTTP clients | Stops one dependency from starving threads/connections | Cross-instance limits |
| Async buffering | ApsaraMQ/SMQ, outbox | Decouples timing, absorbs bursts for background work | Immediate feedback for synchronous steps |
| Elastic compute | ACK HPA/Cluster Autoscaler, ECS scaling | Adds capacity for sustained growth | Immediate overload protection before scaling completes |
| Observability | SLS/ARMS/CloudMonitor, Sentinel metrics | Detects rule overblocking and real errors | Rule correctness / incident response |

### 2.1. Where Does Sentinel Run?

In Spring Boot/Java, **Sentinel Core executes inside the application process**. Each Orders Pod maintains its own rule manager and traffic statistics, unless cluster flow control is explicitly enabled. Nacos is the **config source**; Dashboard is the **control plane/observability UI**; neither Nacos nor Dashboard **decides per-request blocking inline** for the application.

### 2.2. Why Adding Replicas Alone Is Not Enough

Suppose one Orders Pod should send at most **30 requests/s** to Inventory. With **5 Pods**, a local 30 QPS rule yields up to roughly **150 requests/s**, depending on load balancing. If Inventory only sustains 60 requests/s, that aggregate rate still overwhelms it. Throttle at the gateway, use a global token budget, or scale local thresholds with replica count—while also protecting Inventory on the receiving side.

### 2.3. Source of Truth and Fallbacks

Sentinel is a **traffic control** component; RDS/PolarDB remains the source of truth for stock/payments/orders. When Inventory is unavailable, return `UNKNOWN` or `503` asking to retry—**never** convert `stock=UNKNOWN` into `stock=AVAILABLE`. For catalog/price browsing, stale caches may be acceptable **if data freshness is clearly shown** and business policy approves.

## 3. Distinguishing Flow Control, Circuit Breaking, Timeout, Retry, and Fallback

| Mechanism | Decision Question | Signal | Effect | Risk if Misused |
| --- | --- | --- | --- | --- |
| **Flow control** | Too many requests for capacity? | QPS, concurrent threads, caller/route | Controlled rejection/shaping to protect resources | Too low → drops valid traffic |
| **Circuit breaking** | Is the dependency slow or failing often? | Slow ratio, error ratio/count in window | Opens circuit, fails fast, probes half-open | Trips too easily or fails to recover properly |
| **Timeout** | How long can a single attempt wait? | Duration/deadline | Stops waiting, frees resources | Too short → false failures; too long → saturation |
| **Retry** | Can transient errors be retried? | Error class + remaining deadline | Improves completion probability | Retry storms, duplicate business side effects |
| **Fallback** | Is a valid degraded response possible? | `BlockException` or business exception | Returns cached/limited/error response | Masks bad data behind fake `200 OK` |
| **Bulkhead** | How many threads/connections may one dependency consume? | Pool/semaphore | Stops error spread across features | Pool below demand → excessive rejects |
| **Queue buffering** | Does this need immediate completion? | Async business contract/backlog | Absorbs bursts for later processing | Backlog/retention, no instant status |
| **Autoscaling** | Does sustained load need more capacity? | CPU, RPS, lag, custom metrics | Adds worker resources | Slow scale-up or DB connection exhaustion |

### 3.1. One Situation, Three Different Decisions

Inventory service normally serves 100 requests/s at p99 = 80 ms:

- If Orders suddenly sends **500 requests/s** while Inventory is healthy: **FlowRule QPS** or gateway rate limiting protects capacity.
- If Inventory slows to 30 requests/s and **80% of requests take 2 seconds**: **DegradeRule slow-request ratio** trips early so Orders stops holding waiting threads.
- If a payment call hangs for 10 seconds while the client only has 800 ms left: enforce **timeouts/deadline propagation**; a circuit breaker cannot abort an already-running slow attempt.

### 3.2. Mechanisms Can Trigger Together

A request can hit the QPS threshold before calling downstream; `FlowException` and `blockHandler` execute. If it passes QPS while the circuit is `OPEN`, `DegradeException` blocks it without hitting the dependency. If it passes both and the dependency throws an exception, `fallback` (if defined) runs. **Never lump all of them into one generic `error` counter.**

## 4. Spring Cloud Alibaba and Sentinel Version Compatibility in 2026

Per official SCA release documentation at the time of authoring:

| SCA version line | Spring Boot | Spring Cloud | Sentinel core in BOM | Notes |
| --- | --- | --- | --- | --- |
| **2025.0.0.0** | 3.5.0 | 2025.0.0 | 1.8.9 | Boot 3.5 / Spring Cloud 2025.0 line |
| **2025.1.0.0** | 4.0.0 | 2025.1.0 | 1.8.9 | Boot 4 / Jackson 3 compatibility line |

**Never mix** SCA `2025.1.0.0` with Boot 3.2 or Sentinel `1.6.x` merely because Maven resolves the artifacts. Pick a published compatible **Spring Boot–Spring Cloud–SCA BOM**, then verify Spring Cloud Gateway/OpenFeign/Nacos/Sentinel adapters on that same branch. Legacy docs still reference `spring-cloud-starter-alibaba-sentinel`, while APIs/transport/config names can evolve—always verify exact version behavior.

### 4.1. Sentinel 1.8.x Differs from Legacy Examples

Since **1.8.0**, circuit breaking uses **slow request ratio**, **error ratio**, and **error count**, with `CLOSED/OPEN/HALF_OPEN` states. Sentinel 1.6/1.7 docs show older average-RT `DEGRADE_GRADE_RT` examples; **do not copy those directly** when designing thresholds for 1.8.9.

### 4.2. Alibaba Cloud APIs Do Not Share Versions with the OSS Library

**Spring Cloud Alibaba** is a Java integration suite, while **Alibaba Cloud APIG/ALB/managed Nacos** are separate cloud services. Adding a starter does not enable APIG rate limits or grant Nacos permissions. Verify Region, edition, network/ACL, console, and managed capabilities during deployment.

## 5. Sentinel Core: Resource → Entry → Statistics → Rule → Decision

Sentinel protects a **resource**—an observable, rate-controllable unit such as a logical name `inventoryQuery`, endpoint `GET:/inventory/{sku}`, or Feign call. Apps enter a resource via a **Sentinel entry** (explicit API, annotation proxy, servlet filter, or framework adapter); Sentinel checks a **slot chain** using real-time statistics and rules, then either proceeds or throws `BlockException`.

```mermaid
flowchart LR
    R["HTTP / @SentinelResource / Feign entry"] --> CTX["Context and resource name"]
    CTX --> SLOT["Sentinel slot chain"]
    SLOT --> SYS["System / Authority checks"]
    SYS --> FLOW["FlowSlot and QPS/thread/param rules"]
    FLOW --> DEG["DegradeSlot circuit breaker"]
    DEG -->|Pass| BIZ["Business code / downstream"]
    DEG -->|Block| HAND["BlockException → blockHandler"]
    BIZ --> STAT["RT, success/error, QPS stats"]
    STAT -.-> SLOT
```

This diagram shows **logical flow**, not a fixed slot class order across every Sentinel version/adapter; actual execution relies on the SPI/slot chain. Key principle: `@SentinelResource(value="inventoryQuery")` identifies the resource—it **sets no limits**. Limits only apply when a `FlowRule`, `DegradeRule`, `ParamFlowRule`, or matching rule targets that **exact resource name**.

### 5.1. Common Resource Names

| Resource | Owner | Why |
| --- | --- | --- |
| `GET:/v1/catalog/search` | Edge/API | High QPS, read-only, cache fallback available |
| `inventoryQuery` | Orders | Caps lookup rate to Inventory API |
| `reserveStock` | Inventory | Bounds concurrent RDS writes/locks |
| `paymentAuthorization` | Payments | Fails fast when provider slows; never fabricates success |
| `orderReportExport` | Reporting | Prevents concurrent exports starving CPU/OSS |
| `inventoryFeign:getAvailability` | Feign adapter | Tracks dependency health separately from HTTP routes |

### 5.2. Avoid Resource Cardinality Explosion

**Never** create `resource="GET:/orders/1001"`, `resource="GET:/orders/1002"` per ID, or `resource="tenant:actual-user-ID"` across millions of values. Rules and metrics explode, spiking CPU/memory. Use templated names like `GET:/orders/{id}`; for hot-key protection, use **parameter flow control** with a cardinality budget on indexed arguments and never put PII in labels.

### 5.3. Calls Must Actually Cross the Sentinel Entry

Annotations work via AOP proxies; calling `this.method()` inside the same class **bypasses the proxy**. Likewise, placing `@SentinelResource` on an unmanaged utility or `new` object skips instrumentation. Always test **behavior under pressure**, not merely whether an annotation exists in source code.

## 6. `FlowRule`: Limiting QPS or Concurrent Requests

Key **`FlowRule`** fields:

| Field | Meaning | Example Value |
| --- | --- | --- |
| `resource` | Exact resource name | `inventoryQuery` |
| `grade` | `FLOW_GRADE_QPS` or `FLOW_GRADE_THREAD` | QPS |
| `count` | Threshold matching `grade` | 80 QPS or 20 concurrent calls |
| `limitApp` | Caller/origin matched by rule; default `default` | `default` |
| `strategy` | `DIRECT`, `RELATE`, `CHAIN` | `DIRECT` |
| `refResource` | Related/entrance resource for relate/chain | `createOrder` |
| `controlBehavior` | Fast reject, warm-up, uniform rate limiter | Reject |
| `warmUpPeriodSec` | Ramp duration for warm-up | 30 seconds |
| `maxQueueingTimeMs` | Max wait inside uniform queue | 200 ms |
| `clusterMode` | Enables token-server control if configured | `false` |

### 6.1. QPS Limit

A QPS rule counts **entries per second**, not payload bytes or SQL cost. With one Orders Pod running `FlowRule(resource=inventoryQuery, grade=QPS, count=80)`, excess arrivals throw `FlowException`.

**Never assume** the whole ACK cluster is capped at 80 QPS. Across 5 Pods, aggregate throughput approaches **5 × 80 = 400 QPS** if traffic balances evenly under local rules. If traffic is skewed, one Pod may reject at 80 while another sits idle.

### 6.2. Concurrent-Thread Count

A concurrency rule counts **currently active entries** inside a resource, ideal for protecting pools/slow paths. If each Inventory call takes 200 ms and Orders serves 50 QPS, average concurrency is roughly:

```text
Concurrency ≈ arrival_rate × response_time
            ≈ 50 requests/s × 0.2 s
            ≈ 10 in-flight calls.
```

If latency jumps to 1.2 s, the same 50 QPS creates **60 in-flight calls**, exhausting thread/connection pools. Setting `FLOW_GRADE_THREAD, count=25` isolates the resource before pools drain. This is a **Little's Law estimate**, not a fixed thread allocation Sentinel grants. For async/reactive pipelines, inspect adapter entry lifetimes and thread semantics rather than blindly applying servlet thread assumptions.

### 6.3. Which Should You Prioritize?

| Observed Signal | Rule to Evaluate First | Reason |
| --- | --- | --- |
| Huge flash-sale burst, healthy dependency | QPS limit at edge and per resource | Sheds burst immediately |
| Rising dependency latency, threads piling up | Concurrent rule + circuit breaker | Isolates resources and fails fast |
| Repeated hits on one hot SKU | `ParamFlowRule` | Throttles hot key instead of whole API |
| One tenant/caller abusing a route | Gateway authenticated caller quota; `limitApp` if trusted origin | Prevents shared-budget starvation |
| Uneven instance load or strict global quota | Cluster token limit / APIG rate limit | Local thresholds do not sum cleanly to global |

## 7. Traffic Shaping: Fast Reject, Warm-Up, and Uniform Rate Limiting

Sentinel offers more than `count`; `controlBehavior` governs **what happens when arrivals exceed the threshold**.

| Behavior | Sentinel Java Constant | Behavior | When to Use |
| --- | --- | --- | --- |
| **Fast reject** | `CONTROL_BEHAVIOR_DEFAULT` | Immediately throws `FlowException` when over budget | Latency-sensitive APIs, payment/inventory fail-fast |
| **Warm-up** | `CONTROL_BEHAVIOR_WARM_UP` | Gradually ramps QPS from idle up to steady limit | Fresh Pods needing cache/DB pool warm-up |
| **Uniform rate limiter** | `CONTROL_BEHAVIOR_RATE_LIMITER` | Smooths traffic, queuing excess within a bounded wait | Background jobs, outbound API quotas without tight latency SLOs |
| **Warm-up + rate limiter** | `CONTROL_BEHAVIOR_WARM_UP_RATE_LIMITER` if supported by version | Combines slow ramp with steady pacing | Verify against actual Sentinel build |

### 7.1. Fast Reject Protects Tail Latency

Suppose each Inventory instance handles 60 QPS while upstream sends 180 QPS. Fast-rejecting the excess early lets the **60 admitted requests** meet latency SLOs instead of letting all 180 queue behind the DB and time out. **Never immediately retry every 429**: client backoff and rate limits must cooperate, otherwise retries amplify load.

### 7.2. Warm-Up for New Pods

A newly started ACK Pod may still be warming caches/JIT, opening RDS pools, and fetching credentials. Taking 200 QPS immediately spikes p99 even though it handles that smoothly 30 seconds later. Warm-up ramps the limit over `warmUpPeriodSec`—though it is **not** a startup readiness probe and does not ensure DB health.

Pair warm-up with readiness/startup probes and pool initialization during HPA rolling scales. Setting warm-up too low can reject legitimate traffic on fresh Pods despite cluster headroom; monitor error/block rates during rollouts.

### 7.3. Uniform Queue Increases Latency

Uniform rate limiting holds excess requests in a **bounded wait** before executing. Do not confuse it with a **durable message queue**: if the Pod dies, queued in-memory requests are lost; if queue wait eats into the HTTP deadline, clients time out before execution. For a 500 ms total API deadline, allow at most e.g. `maxQueueingTimeMs=100` if downstream and return paths still fit.

```text
HTTP total deadline          500 ms
Sentinel queueing allowance  100 ms
Inventory p99                200 ms
Network + app overhead       100 ms
Safety margin                100 ms
```

These numbers are an **illustrative budget**, not auto-synced with API Gateway. If work takes minutes or hours, return `202` and use RocketMQ/SMQ/CloudFlow instead of parking HTTP threads in Sentinel.

### 7.4. Choosing Behavior by SLO

- **Checkout payment authorization:** fast reject with clear retryable/unknown states; never queue indefinitely.
- **Inventory read-only:** fast reject or degrade to cached reads **marked stale**; never commit using stale counts.
- **Batch exports:** short queueing/rate limiting or async job queues for long jobs; cap concurrent RDS queries.
- **Pod cold starts:** warm-up paired with readiness; evaluate carefully when scaling down and back up.

## 8. Flow Strategy: DIRECT, RELATE, CHAIN, and Caller Origin

Beyond thresholds, Sentinel supports flow control by **invocation relationship**.

| Strategy | Meaning | Example |
| --- | --- | --- |
| **DIRECT** | Limits resource using its own traffic/caller origin stats | `inventoryQuery` max 60 QPS per instance |
| **RELATE** | Limits one resource based on load of a related resource | Throttle `readStock` while `reserveStock` is saturated |
| **CHAIN** | Limits resource only when entered from a specific entrance/chain | Throttle `dbRead` only when called via `reportExport` |

### 8.1. Direct Is the Sensible Default

Unless you have complex coupling, start with `DIRECT` on stably named resources. It is clear in Dashboard, easy to load-test, and avoids `refResource`/context bugs. `limitApp=default` is not a tenant quota; differentiating callers requires a **trusted `origin`** injected by `RequestOriginParser`/trusted gateways, never raw client headers.

### 8.2. Relate to Prioritize Critical Business Paths

Suppose `reserveStock` is the **write** path in a flash sale and `searchStock` is the **read** path. Under heavy writes, throttling reads preserves valuable checkout capacity. `RELATE` links resource A's rule to resource B's metrics. Watch the direction carefully: **reversing it blocks payment/stock writes instead of report reads**; diagram and drill it first.

### 8.3. Chain Requires Accurate Context Propagation

A `dbRead` method may be invoked from both `checkout` and `reportExport`. Chain/entrance rules throttle only the export path. However, Spring AOP, Reactor, thread pools/async executors, and call chains must propagate context properly; losing context across threads prevents the rule from firing. **Never rely on CHAIN for security enforcement**—it is a traffic rule, not authorization.

### 8.4. Caller-Based Protection

In Sentinel, origin is extracted via `RequestOriginParser` in web integrations or `ContextUtil.enter` programmatically. Never use unauthenticated IPs or user-supplied headers as trusted origins. For per-tenant quotas at the Internet edge, **API Gateway rate limiting + authenticated identity** is usually the right outer layer paired with Sentinel per-service protection.

## 9. Hotspot Parameter Flow Control and System Protection

### 9.1. One Hot SKU Should Not Block the Entire API

A flash sale on SKU `A100` generates 90% of `/inventory/{sku}` traffic. Capping the whole endpoint at 100 QPS blocks unrelated quiet SKUs. **`ParamFlowRule`** targets a specific argument index, e.g., `skuId` at index 0, with per-key thresholds and optional item overrides.

```java
// Lab ParamFlowRule config example; requires Sentinel param-flow dependency.
ParamFlowRule skuRule = new ParamFlowRule("inventoryBySku")
    .setParamIdx(0)
    .setCount(5);
ParamFlowRuleManager.loadRules(java.util.List.of(skuRule));

// Pass arguments at entry so Sentinel inspects paramIdx=0:
Entry entry = null;
try {
    entry = SphU.entry("inventoryBySku", EntryType.IN, 1, skuId);
    // Read stock for skuId in lab service.
} catch (BlockException ex) {
    // Return RATE_LIMITED / 429 per lab HTTP contract.
} finally {
    if (entry != null) {
        entry.exit(1, skuId); // Important: exit with the exact args passed to entry.
    }
}
```

`skuId` is a placeholder obtained from validated method input; import `Entry`, `EntryType`, `SphU`, `BlockException`, and ParamFlow classes. With `SphU.entry(..., args)`, **always call matching `entry.exit(count, args)`** so parameter statistics and context stay clean. **Never** pass raw customer emails/phones/PII as parameter labels; hot-parameter maps can grow large, so bound cardinality and benchmark under high key churn. Hotspot rules **do not stop** bots rotating millions of SKUs; pair with WAF/auth/quotas at the edge.

### 9.2. `SystemRule` Protects the Host/Instance

Sentinel also provides **system adaptive protection rules** tracking system load, CPU usage, average RT, inbound QPS, or thread count per version/mode. This acts as **local instance stability protection**, not a substitute for ACK HPA/cluster sizing or DB pool limits. Avoid setting tiny system CPU/load thresholds derived from a small dev VM, since ECS/container capacities vary.

### 9.3. `AuthorityRule` Is Traffic Origin Control, Not IAM

`AuthorityRule` allows/denies based on the **application-identified origin**. It never replaces **RAM, RBAC, JWT claims, API Gateway auth, database GRANTs, or VPC SGs**. If origin comes from a spoofable header, relying on `AuthorityRule` for security is unsafe.

## 10. Circuit Breaking with `DegradeRule`: Three Strategies Since Sentinel 1.8

A **circuit breaker** does not trip simply because traffic is high; it trips when a resource/downstream looks **unhealthy** over a statistical window. Sentinel 1.8.x provides three strategies:

| `grade` / strategy | What Is `count`? | Trigger Condition | Best Fit For |
| --- | --- | --- | --- |
| **Slow request ratio** | **Maximum allowed response time** threshold in **milliseconds** | Fraction of calls with RT > `count` exceeds `slowRatioThreshold`, meeting min requests | Dependency slowing down, threatening thread exhaustion |
| **Error ratio** | Exception ratio threshold in **0–1** | Exception ratio > `count`, meeting min requests | Elevated HTTP/client/backend errors properly classified |
| **Error count** | Absolute exception count in stats window | Error count > `count`, meeting min requests | Absolute error tracking over longer windows |

### 10.1. Attributes You Must Understand

| Field | Meaning | Example |
| --- | --- | --- |
| `resource` | Logical resource name receiving entries | `inventoryFeignCall` |
| `grade` | One of the three breaker strategies | `DEGRADE_GRADE_EXCEPTION_RATIO` |
| `count` | Threshold whose unit **depends on `grade`** | `0.5` ratio or `500` ms |
| `timeWindow` | Duration circuit stays **OPEN**, in **seconds** | `10` s |
| `minRequestAmount` | Minimum calls in stats window before evaluating | `20` |
| `statIntervalMs` | Statistical window length in **milliseconds** | `10,000` ms |
| `slowRatioThreshold` | Slow-call fraction tripping slow-ratio breaker | `0.6` |

**Never confuse `timeWindow` with the stats window, or `statIntervalMs` with OPEN duration.** `timeWindow=10` means 10 **seconds**; `statIntervalMs=10000` means 10 **thousand milliseconds**. In slow-request ratio mode, `count=500` means **max RT 500 ms**, **not** 500 calls or ratio 500.

### 10.2. Slow Request Ratio

Example rule:

```text
resource=inventoryFeignCall
grade=SLOW_REQUEST_RATIO
count=500 ms (RT threshold)
slowRatioThreshold=0.60
minRequestAmount=20
statIntervalMs=10000 ms
timeWindow=10 seconds
```

If 50 eligible calls occur in the last 10 seconds and 35 exceed 500 ms → slow ratio **70%** > 60% → circuit opens. Sentinel skips calling downstream while OPEN, failing fast via `DegradeException`/`blockHandler`. It does **not** abort 35 slow HTTP calls already in flight; timeouts and concurrency budgets remain essential.

### 10.3. Error Ratio

```text
resource=paymentPartnerQuery
grade=EXCEPTION_RATIO
count=0.50
minRequestAmount=20
statIntervalMs=10000 ms
timeWindow=15 seconds
```

If 30 calls finish and 18 record exceptions → error ratio 60% > 50% → breaker opens (upon meeting exact statistical checks). **An HTTP 500 response is not always a Java exception**: a client returning `ResponseEntity(status=500)` without throwing will not count as an exception. Configure proper decoders/error tracing, while excluding valid business rejections (`OUT_OF_STOCK`, declined card) from tripping infrastructure breakers.

### 10.4. Error Count

```text
resource=notificationProviderCall
grade=EXCEPTION_COUNT
count=10 errors
minRequestAmount=10
statIntervalMs=60000 ms
timeWindow=30 seconds
```

If 11 errors happen within 60 seconds, the breaker opens. **Absolute counts** depend heavily on volume: 11 errors out of 10,000 requests may be fine, whereas 5 errors out of 6 requests is severe yet stays below 10. Prefer **error ratio** to normalize by volume; use **error count** when absolute counts matter.

### 10.5. Error Accounting: Which Errors Count?

| Outcome | Count Toward Breaker? | Explanation |
| --- | --- | --- |
| Downstream network timeout / HTTP 5xx | Usually **yes** | Client adapter must throw/trace error |
| Connection refused / TLS failure | Yes, if wrapping the right resource | True availability failure |
| Valid `InventoryOutOfStock` | Usually **no** | Business outcome, not unhealthy dependency |
| Valid `PaymentDeclined` | Usually **no** | Do not trip payment gateway on declined cards |
| `FlowException` / other `BlockException` | **No**—not counted as downstream error in breaker stats | Flow rule is shedding capacity |
| `DegradeException` while breaker OPEN | Does not add new dependency failures | Avoids inflating failure ratio while open |

Sentinel's API offers `Tracer.trace(ex)` for **programmatic entries**, and `@SentinelResource` honors `exceptionsToIgnore`. Verify AOP proxying and test metrics: a `fallback` may **hide exceptions from callers**, yet the breaker must still observe failures at the right boundary to avoid falsely treating a broken dependency as healthy.

## 11. `CLOSED → OPEN → HALF_OPEN` States and Recovery Mechanics

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Slow/error threshold breached
    OPEN --> HALF_OPEN: timeWindow elapsed
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails / remains unhealthy
```

### 11.1. CLOSED

Requests flow normally while the breaker tracks outcomes. Once `minRequestAmount` is met within the window and the threshold breaches, state transitions to **OPEN**. `minRequestAmount` prevents tripping on a handful of unrepresentative calls, though setting it too high delays protection during outages.

### 11.2. OPEN

New requests **skip executing downstream code** for `timeWindow` seconds, returning a clear fail-fast contract: `503 Service Unavailable` or a marked valid degraded response (for edge QPS limits, `429 Too Many Requests` fits better). **Circuit OPEN does not prove Inventory is completely dead**; it means resource health stats indicate unacceptable risk.

### 11.3. HALF_OPEN

Once `timeWindow` expires, Sentinel admits **probe calls** to test recovery (exact behavior depends on 1.8.x). Probe succeeds → `CLOSED`; probe fails → `OPEN` again. **Avoid** letting thousands of callers probe simultaneously on timeout; synchronized opening/closing across instances causes thundering herds. Jitter, retry budgets, and staggered rollouts help smooth recovery.

### 11.4. OPEN Duration Does Not Fix the Underlying Fault

`timeWindow=10` does **not** mean "wait 10 seconds then automatically pass all requests"; it is the cooldown before probing. If downstream is still broken, the circuit re-opens. If downstream recovered yet a single probe hits a network blip, recovery waits another window; tune `timeWindow` and `minRequestAmount` using load/chaos tests.

### 11.5. Local Circuit vs. Cluster-Wide Circuit

Each Orders Pod tracks resource stats and opens/closes its own circuit independently. One Pod seeing failures may turn `OPEN` while a peer stays `CLOSED`. **Never mistake this for cluster-wide shared circuit state.** Add protective limits on the receiving dependency itself so it stays safe regardless of caller states.

## 12. Designing Thresholds from Capacity/SLOs Rather Than Guesswork

Measure the **throughput–latency–error curve** under increasing load in Staging. Once concurrency passes capacity, queueing latency shoots up; picking a QPS threshold just below the **knee point** keeps p99 low and downstream healthy. Never copy **peak observed production QPS** directly as a limit—that peak may have coincided with breached SLOs and retries.

### 12.1. Step-by-Step Calibration Process

1. Classify **business criticality**: inventory reserve writes, stock reads, payment authorizations, analytics reads.
2. Capture **baselines**: throughput, CPU, active RDS connections, HTTP p50/p95/p99, error ratios, and queue depths per instance/route.
3. Run ramp-up and steady-state load tests to locate **capacity within p99 SLO**.
4. Set **per-instance flow rules** below saturation, keeping headroom for GC, retries, and HA failovers.
5. Guard variable-latency downstreams with **concurrent-entry rules**.
6. Enable breakers with sufficient `minRequestAmount` and accurate slow/error signals; size `timeWindow` to realistic recovery times.
7. Inject controlled downstream faults and verify **upstream** p99 improves while downstream recovers.
8. Track **legitimate blocks vs. false blocks**, business conversion, and rejected critical actions.
9. Canary on 5–10% traffic, monitor, and keep rule rollbacks ready.

### 12.2. Per-Instance Limit Calculation Example

Suppose the Inventory DB sustains around **240 read queries/s** under p99 < 150 ms, with **80 QPS** reserved for internal/background consumers. Remaining budget for Orders is **160 QPS**. Across **4 evenly balanced Orders Pods**, a starting point is:

```text
Total budget for Orders           = 160 QPS
4 Pods × 30 QPS local max         = 120 QPS
Headroom vs budget                = 40 QPS (~25%)
Background/other consumers        = 80 QPS
Max theoretical all consumers     = 200 QPS (< 240 QPS)
```

**Illustrative only**: backend QPS is rarely perfectly balanced and one request does not always equal one SQL query. Caching, retries, N+1 SQL, and network overhead change multipliers, so measure **actual downstream QPS**. If HPA scales 4 → 8 Pods at 30 QPS local each, potential caller load hits 240 QPS and breaks the budget. Pair with global limits or dynamic adjustment when replicas scale.

### 12.3. Little's Law for Concurrency

At 0.25 s average downstream latency and 80 QPS:

```text
L = λ × W = 80 requests/s × 0.25s = 20 concurrent requests.
```

If the DB connection pool is only 25 and each call holds one connection, allowing 80 concurrent entries is **too high**. Conversely, if most entries hit cache and only a fraction hit DB, measure true dependency concurrency rather than blindly setting `count=25` to match `maxPoolSize=25`. `FLOW_GRADE_THREAD` is lightweight isolation—not a replacement for bulkhead/pool sizing and timeouts.

### 12.4. Rules Against False Positives

A 50% error-ratio breaker with `minRequestAmount=5` can trip on **3 failures out of 5 startup calls**, causing needless outages. Set `minRequestAmount` high enough for statistical stability; for very low-traffic endpoints, rely on fallbacks and health checks rather than twitchy breakers. Never count **business 4xx** (bad user input) as dependency failures tripping the circuit.

## 13. Setting Up Spring Boot/Spring Cloud Alibaba Sentinel with BOM

Example uses a compatible tuple: **Spring Boot 3.5.0 / Spring Cloud 2025.0.0 / Spring Cloud Alibaba 2025.0.0.0**, Sentinel 1.8.9 (per release notes). **This is not a guarantee of the latest security patch**; verify security fixes and releases before building for production.

### 13.1. Abbreviated Maven BOM (Runnable in a Full Project)

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.cloud.alibaba</groupId>
  <artifactId>orders-sentinel-lab</artifactId>
  <version>0.0.1-SNAPSHOT</version>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>

  <properties>
    <java.version>17</java.version>
    <spring-cloud.version>2025.0.0</spring-cloud.version>
    <spring-cloud-alibaba.version>2025.0.0.0</spring-cloud-alibaba.version>
  </properties>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-dependencies</artifactId>
        <version>${spring-cloud.version}</version>
        <type>pom</type><scope>import</scope>
      </dependency>
      <dependency>
        <groupId>com.alibaba.cloud</groupId>
        <artifactId>spring-cloud-alibaba-dependencies</artifactId>
        <version>${spring-cloud-alibaba.version}</version>
        <type>pom</type><scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>

  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-starter-alibaba-sentinel</artifactId>
    </dependency>
  </dependencies>
</project>
```

**Do not pin `com.alibaba.csp:sentinel-core` manually** to an older version when importing the SCA BOM. When `sentinel-datasource-nacos` is needed, use the BOM/compatibility-approved version rather than mixing major libraries. For Gateway/WebFlux, swap `spring-boot-starter-web` for WebFlux in its own project with the matching adapter—never mix Servlet + Reactor gateway stacks haphazardly.

### 13.2. Basic `application.yml`

```yaml
server:
  port: 8081

spring:
  application:
    name: orders-sentinel-lab
  cloud:
    sentinel:
      enabled: true
      eager: true
      transport:
        dashboard: ${SENTINEL_DASHBOARD_ADDR:127.0.0.1:8080}
        port: 8719

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
```

`dashboard` here is a **lab placeholder address**; on ACK use proper service DNS and network policies. Port `8719` is **Sentinel's client command/transport port**, not a business API port—shield it from the Internet. Enable `eager` for early initialization in labs; if the app cannot reach Dashboard, the local engine still enforces already-loaded rules. Never assume `Dashboard offline` means Sentinel is **not enforcing**.

### 13.3. Creating Resources and Invoking Through Proxies

The Spring Cloud Alibaba starter can instrument Servlet routes, `@SentinelResource`, and framework clients, yet **resource names do not necessarily equal controller endpoint names**. For example:

```text
HTTP adapter resource: GET:/v1/inventory/A100 or normalized route
Business resource:     inventoryQuery
Feign resource:        inventory-client:getAvailability
```

If all three are instrumented, one HTTP request can pass through multiple rules (not three copies of traffic). Match rules to exact resource names and inspect `Resources` in Dashboard after sending traffic. To prevent cardinality explosion, configure URL normalization/cleaning so dynamic `/v1/orders/{id}` paths do not spawn thousands of resource names.

## 14. Safe `@SentinelResource`, `blockHandler`, and `fallback` Patterns

### 14.1. Three Distinct Outcomes

- **Business success:** Inventory actually returned remaining quantity.
- **Blocked by Sentinel:** `FlowException` or `DegradeException`; since downstream wasn't called, return `RATE_LIMITED`/`CIRCUIT_OPEN` so callers know **no authoritative stock result exists**.
- **Unexpected service exception:** timeout/network/database failure after the method ran; `fallback` may return `DEPENDENCY_FAILED`, yet **never** assume stock is available.

The example below shows **involved types**; actual `InventoryClient` implementation and error mapping are required on integration. Uses Java 17+/Spring Boot 3.x.

```java
import com.alibaba.csp.sentinel.annotation.SentinelResource;
import com.alibaba.csp.sentinel.slots.block.BlockException;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeException;
import org.springframework.stereotype.Service;

public record StockResult(
        String sku,
        Integer availableQuantity, // null = unknown, NOT zero
        String status,
        boolean stale) {
    public static StockResult unavailable(String sku, String reason) {
        return new StockResult(sku, null, reason, false);
    }
}

@Service
public class InventoryQueryService {
    private final InventoryClient client;

    public InventoryQueryService(InventoryClient client) {
        this.client = client;
    }

    @SentinelResource(
        value = "inventoryQuery",
        blockHandler = "whenBlocked",
        fallback = "whenDependencyFails",
        exceptionsToIgnore = {UnknownSkuException.class}
    )
    public StockResult findStock(String sku) {
        int quantity = client.readAvailable(sku); // trusted client; timeout configured
        return new StockResult(sku, quantity, "OK", false);
    }

    // Same method args + final BlockException; same return type.
    public StockResult whenBlocked(String sku, BlockException ex) {
        String status = (ex instanceof DegradeException)
                ? "CIRCUIT_OPEN" : "RATE_LIMITED";
        return StockResult.unavailable(sku, status);
    }

    // Same args + optional Throwable; same return type.
    public StockResult whenDependencyFails(String sku, Throwable ex) {
        // Log sanitized correlationId/error type, not raw PII.
        return StockResult.unavailable(sku, "DEPENDENCY_FAILED");
    }
}
```

**Note:** In Java, each `public` top-level type normally belongs in its own file; this block combines classes for readability—split into `StockResult.java`, `InventoryQueryService.java`, `InventoryClient.java`, and `UnknownSkuException.java` in a lab project. `InventoryClient` and `UnknownSkuException` are **not implemented in this snippet**, so do not claim this combined block compiles standalone.

### 14.2. Mapping to Meaningful HTTP Status Codes

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/inventory")
public class InventoryController {
    private final InventoryQueryService service;

    public InventoryController(InventoryQueryService service) {
        this.service = service;
    }

    @GetMapping("/{sku}")
    public ResponseEntity<StockResult> getStock(@PathVariable String sku) {
        StockResult result = service.findStock(sku); // crosses Spring proxy
        return switch (result.status()) {
            case "OK" -> ResponseEntity.ok(result);
            case "RATE_LIMITED" ->
                ResponseEntity.status(429)
                    .header("Retry-After", "1")
                    .body(result);
            default -> ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE).body(result);
        };
    }
}
```

`429` reflects quota/flow limits, while `503` fits open circuits or unavailable upstreams. For internal synchronous microservices, choose matching gRPC statuses. **Never return `HTTP 200 availableQuantity=0` when Inventory is unreachable**, because zero is an authoritative business figure whereas `null`/UNKNOWN denotes unknown state.

### 14.3. Handler Signatures and Precedence

`blockHandler` must take the exact original parameters plus **`BlockException` at the end** and return the same type. `fallback` takes the same parameters plus an optional **`Throwable`**. When placed on another class, methods must be `static` via `blockHandlerClass`/`fallbackClass`. If both `blockHandler` and `fallback` exist, Sentinel blocks invoke **`blockHandler` first**. `exceptionsToIgnore` skips fallback/breaker tracking for defined business errors.

### 14.4. AOP Self-Invocation and Exception Filtering

Calling `this.findStock(sku)` within the same object **bypasses the Spring AOP proxy**. The controller above calls the `InventoryQueryService` bean externally so the proxy intercepts it. When stacking `@Transactional` + `@SentinelResource` on one method, inspect advice ordering and boundaries: if a fallback swallows an exception into a normal `StockResult`, a transaction might commit instead of rolling back.

**Never enable a catch-all `Throwable` fallback that turns programming bugs or broken business invariants into successes.** Maintain clear exception hierarchies, log sanitized errors, and test rollback behavior.

## 15. Programmatic Entries and Rule Managers: Learn Core Before Dashboard

### 15.1. Creating `FlowRule` and `DegradeRule` via API

```java
import com.alibaba.csp.sentinel.slots.block.RuleConstant;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRule;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRuleManager;
import java.util.List;

public final class LabSentinelRules {
    private LabSentinelRules() {}

    public static void init() {
        FlowRule flow = new FlowRule();
        flow.setResource("inventoryQuery");
        flow.setGrade(RuleConstant.FLOW_GRADE_QPS);
        flow.setCount(60);
        flow.setLimitApp("default");
        FlowRuleManager.loadRules(List.of(flow));

        DegradeRule breaker = new DegradeRule();
        breaker.setResource("inventoryQuery");
        breaker.setGrade(RuleConstant.DEGRADE_GRADE_EXCEPTION_RATIO);
        breaker.setCount(0.5);        // Error ratio 50%
        breaker.setMinRequestAmount(20);
        breaker.setStatIntervalMs(10000); // 10 seconds, stats
        breaker.setTimeWindow(15);        // 15 seconds, OPEN
        DegradeRuleManager.loadRules(List.of(breaker));
    }
}
```

In a lab, call `LabSentinelRules.init()` once after Spring context startup to observe behavior; **never combine this with a dynamic Nacos datasource for the same resource/type in Production** because `loadRules` overwrites rules loaded from external sources. `FlowRuleManager.loadRules` updates an **in-memory rule list**—it does not write to Nacos or survive restarts.

### 15.2. Creating Entries Programmatically Without Annotations

```java
import com.alibaba.csp.sentinel.Entry;
import com.alibaba.csp.sentinel.SphU;
import com.alibaba.csp.sentinel.Tracer;
import com.alibaba.csp.sentinel.slots.block.BlockException;

public PaymentStatus authorizePayment(String orderId, String stableKey) {
    Entry entry = null;
    try {
        entry = SphU.entry("paymentAuthorization");
        return paymentProvider.authorize(orderId, stableKey);
    } catch (BlockException blocked) {
        throw new DependencyUnavailableException("Payment guarded by Sentinel");
    } catch (PaymentDeclinedException businessRejection) {
        // Legitimate business outcome; do not count as dependency outage.
        throw businessRejection;
    } catch (RuntimeException infrastructureError) {
        Tracer.trace(infrastructureError); // recorded in current Sentinel context
        throw infrastructureError;
    } finally {
        if (entry != null) {
            entry.exit();
        }
    }
}
```

This is an **illustrative method**; `PaymentStatus`, `paymentProvider`, and `DependencyUnavailableException` are domain types you must implement—**does not compile standalone**. `Tracer.trace` must run while the entry is still active. Never call `entry.exit()` twice, and never return success inside `catch (BlockException)`. For async/Reactive flows, context propagation and exit require dedicated adapters instead of synchronous `try/finally` that exits before the publisher completes.

### 15.3. When to Use Annotations vs. Programmatic Entries?

| Approach | Pros | Watch Out For |
| --- | --- | --- |
| Servlet filter/framework auto-instrumentation | Protects URLs with minimal code edits | Resource name/URL cardinality, HTTP response mapping |
| `@SentinelResource` | Logical resource names tied to business boundaries, easy maintenance | Spring proxy, handler signatures, self-invocation |
| `SphU.entry` | Exact boundary control, param args, and error tracing | Must exit cleanly; avoid context leaks |
| Feign/RestTemplate/Gateway adapters | Protects RPC/gateway routes out of the box | SDK/Boot compatibility, double instrumentation, fallback semantics |

## 16. Dynamic Rules and Persistence on Nacos

On ACK/ECS, Pods recreate, roll, and autoscale. In-memory process rules disappear or drift. Sentinel supports **`ReadableDataSource`** reading rules from **Nacos** and watching updates. The SCA Sentinel starter auto-configures datasources via `spring.cloud.sentinel.datasource`.

### 16.1. Nacos as Source of Truth for Rule Sets

```mermaid
flowchart LR
    OPS["SRE / approved config change"] --> NACOS["Nacos namespace/group/dataId"]
    NACOS --> WATCH1["Orders Pod A: Sentinel datasource"]
    NACOS --> WATCH2["Orders Pod B: Sentinel datasource"]
    NACOS --> WATCH3["Orders Pod C: Sentinel datasource"]
    WATCH1 --> R1["Local rules in-memory"]
    WATCH2 --> R2["Local rules in-memory"]
    WATCH3 --> R3["Local rules in-memory"]
    DASH["Sentinel Dashboard"] -.-> WATCH1
    DASH -.-> WATCH2
    DASH -.-> WATCH3
```

**Nacos does not inspect QPS on every request.** Pods subscribe to config changes and the local Sentinel engine enforces rules. Config distribution has propagation delay and can encounter connection errors; never claim every Pod applies a rule in the exact same nanosecond. Track **effective rules per instance** and maintain rollbacks.

### 16.2. Spring Boot `application.yml` with Two Datasources

```yaml
spring:
  application:
    name: orders-sentinel-lab
  cloud:
    sentinel:
      enabled: true
      datasource:
        orders-flow:
          nacos:
            server-addr: ${NACOS_SERVER_ADDR:127.0.0.1:8848}
            namespace: ${NACOS_NAMESPACE:}
            group-id: SENTINEL_RULES
            data-id: orders-flow.json
            data-type: json
            rule-type: flow
        orders-degrade:
          nacos:
            server-addr: ${NACOS_SERVER_ADDR:127.0.0.1:8848}
            namespace: ${NACOS_NAMESPACE:}
            group-id: SENTINEL_RULES
            data-id: orders-degrade.json
            data-type: json
            rule-type: degrade
```

This matches the **Spring Cloud Alibaba 2025.x** property style. When using managed MSE Nacos with auth/RAM integration, supply client credentials and private endpoints per deployment policy—**never hardcode username/password**. `orders-flow`/`orders-degrade` are user-chosen datasource names, `data-id` is the Nacos config key, and `rule-type=flow/degrade` selects the rule parser class.

### 16.3. Nacos `orders-flow.json`

```json
[
  {
    "resource": "inventoryQuery",
    "limitApp": "default",
    "grade": 1,
    "count": 60,
    "strategy": 0,
    "controlBehavior": 0
  },
  {
    "resource": "orderReportExport",
    "limitApp": "default",
    "grade": 0,
    "count": 4,
    "strategy": 0,
    "controlBehavior": 0
  }
]
```

In **Sentinel Java 1.8.x**: `FlowRule.grade=1` is QPS, `grade=0` is thread count; `strategy=0` is direct and `controlBehavior=0` is fast reject in this sample. **Use Java constants** in code to avoid magic numbers, and verify JSON serialization against your exact SDK before using numeric fields. `count=4` on `orderReportExport` means **4 concurrent entries per Pod**, not 4 exports cluster-wide.

### 16.4. Nacos `orders-degrade.json`

```json
[
  {
    "resource": "inventoryQuery",
    "grade": 1,
    "count": 0.5,
    "timeWindow": 15,
    "minRequestAmount": 20,
    "statIntervalMs": 10000
  }
]
```

In Sentinel 1.8.x, `grade=1` in **`DegradeRule`** means **exception ratio**, unlike `grade=1` in `FlowRule` (QPS). Never copy numeric grades across rule types blindly. `count=0.5` is the exception ratio over the interval, and `timeWindow=15` keeps OPEN for ~15 seconds. Verify JSON binding and enum constants for your exact SDK/adapter before publishing.

### 16.5. Rule Source Management

- **One rule type, one authoritative source** per service/environment. Never let Dashboard memory edits override Nacos transiently and drift on Pod restarts.
- Organize Nacos configs with **namespaces per environment**, groups/Data IDs per service and rule type, and strict edit/approve permissions.
- Canary changes: update staging first, then a subset of Pods/prod configs per policy; check metrics before expanding.
- If the Nacos datasource **fails to load**, SCA docs note the app may still **start up normally and log an error**; monitor actively to catch missing rules rather than treating "pod ready" as proof rules loaded.
- Define a **last-known-good** rule policy/failsafe for critical dependencies; decide fail-safe vs. fail-open if config is missing at startup.
- Tie Nacos edits to reviews, rollback revisions/history, operator audits, and change tickets.

### 16.6. Watch Out for Stale Rules Across the Cluster

During Nacos network jitter, new Pods may load different rules from older Pods. Emit `config_last_success_timestamp`, rule-set hashes/versions, and drift alerts (instrumenting them yourself if absent). For legal/financial/global quotas, never rely solely on eventual Nacos config + local counters—use **centralized enforcement** at the appropriate boundary.

## 17. Sentinel Dashboard: Observing and Tuning Rules Without Assuming Persistence

Sentinel Dashboard offers **machine discovery, resources/metrics, rule management, and cluster token server/client views** (depending on version). Per OSS Dashboard docs, rules pushed from Dashboard to clients are **stored in memory by default** and vanish on restart.

### 17.1. Connection Flow

```text
Orders Pod (Sentinel client)
  -> sends heartbeat to Dashboard:8080
  <- Dashboard calls HTTP command port 8719 on Pod
  -> client applies rules in-memory

External Nacos config:
  -> client datasource subscribes to changes
  -> updates local rules
```

If Dashboard does not show the app, check `spring.application.name`, `spring.cloud.sentinel.transport.dashboard`, client IP, port 8719, ACK Service/Pod reachability, network policies, and whether **the app has actually received traffic**. Never point multiple Pods to `localhost:8080` for an external Dashboard—`localhost` is the container itself.

### 17.2. Lab Steps on Dashboard

1. Launch Dashboard **in a private lab** with authentication; never expose publicly without controls.
2. Start the Orders app and send traffic to `inventoryQuery`.
3. Inspect Machines/Resources, QPS, blocked requests, RT, and exception counts.
4. Create a low-threshold `FlowRule` on `inventoryQuery` in the lab; send traffic > QPS to trigger `FlowException`.
5. Create a breaker rule and controlled downstream errors to watch `OPEN`, `HALF_OPEN`, and `CLOSED`.
6. Restart a Pod when using **in-memory rules only**; observe rules disappearing and explain why production requires a Nacos datasource.
7. Publish the Nacos rule (same resource) via the approved path and verify Pods load consistently—never run conflicting rule sources concurrently.

### 17.3. Dashboard Does Not Provide Long-Term Historical Monitoring

Sentinel Dashboard docs note it stores **short-term real-time metrics**, not multi-week history by default. In production, send metrics/events/alerts to SLS/ARMS/Prometheus/CloudMonitor per integration support. An SRE checking Dashboard 5 minutes after an incident may miss the pre-trip context.

### 17.4. Administrative Security

Sentinel's command port permits reading and rewriting rules, making it a critical control surface. Block public access and allow only Dashboard/monitoring over VPC/NetworkPolicy; use VPN/bastion + audit for operator access. Never grant Nacos write permissions to public workloads or runtime Pods.

## 18. OpenFeign, RestTemplate, and Spring Cloud Gateway

### 18.1. OpenFeign + Sentinel

Spring Cloud Alibaba Sentinel integrates with **Spring Cloud OpenFeign** when enabled:

```yaml
feign:
  sentinel:
    enabled: true
```

Add Feign dependencies matching your **SCA/Spring Cloud BOM**; example interface:

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(name = "inventory-service", fallbackFactory = InventoryFallbackFactory.class)
public interface InventoryFeignClient {
    @GetMapping("/internal/inventory/{sku}")
    StockResult getAvailability(@PathVariable("sku") String sku);
}
```

`InventoryFallbackFactory` is a custom bean inspecting the cause and returning `StockResult(status="DEPENDENCY_UNAVAILABLE", quantity=null)`; **never return stock 1** just to "keep checkout moving." Property/callback configs can vary across newer Spring Cloud/Feign branches, so verify docs for your exact starter/Boot line. If both Feign Sentinel and `@SentinelResource` wrap the call, **two resource scopes** exist—pick one clear boundary for breaker stats.

### 18.2. RestTemplate Integration

SCA provides `@SentinelRestTemplate` for `RestTemplate` in supported branches, using interceptor-specific `blockHandler`/`fallback` signatures—**do not copy `@SentinelResource` signatures to RestTemplate**. For WebClient/reactive HTTP, use Reactor-compatible integrations or explicit reactive guards; never assume a Servlet filter protects reactive chains.

### 18.3. Spring Cloud Gateway Adapter

Sentinel's **Spring Cloud Gateway** adapter offers:

- `GatewayFlowRule` by **route ID** or `ApiDefinition` (URL pattern groups).
- Splitting traffic by request header, URL param, or client IP when configured properly.
- `SentinelGatewayFilter` and `SentinelGatewayBlockExceptionHandler` to handle gateway blocks.
- `GatewayCallbackManager` custom block handlers returning JSON 429s matching API contracts.

Match the Gateway adapter version to your Spring Cloud Gateway/Reactive stack; SCA 2025.x includes adapter updates for the Spring Cloud version. **Never copy legacy Zuul examples** into Boot 4 WebFlux Gateway expecting compatibility.

### 18.4. Cloud API Gateway and Spring Cloud Gateway Have Distinct Scopes

**Alibaba Cloud APIG/ALB** is a managed infrastructure service; **Spring Cloud Gateway** is a Java app deployed on ACK/ECS. The Sentinel Gateway adapter runs **inside the Spring Cloud Gateway Java app**—it does not alter cloud APIG rate limits. Layer them cleanly:

```text
Internet
  -> APIG: per-client auth/rate-limit/IP/WAF
  -> Spring Cloud Gateway (if present in architecture)
  -> Orders: per-business-resource Sentinel FlowRule
  -> Inventory: receiver local flow and breaker/dependency timeouts
```

Avoid stacking conflicting retries/limits that return inconsistent 429/503s. Define clearly **which layer owns global quotas** vs. downstream health guards, document status/headers, and control egress costs.

## 19. Cluster Flow Control: Why Local 100 QPS Is Not Global 100 QPS

### 19.1. Per-Pod Limits

An Orders Deployment with 10 Pods each running `FlowRule count=100 QPS` permits roughly **1,000 QPS** total (if evenly balanced). If a business contract caps a vendor API at **100 QPS cluster-wide**, local rules **cannot enforce that**. Dividing local limits down to 10 QPS for 10 Pods only approximates and breaks whenever HPA scales Pods or traffic skews.

### 19.2. Sentinel Cluster Token Server

Sentinel offers **cluster flow control**: **token clients** inside apps request tokens from a **token server** enforcing **global/average thresholds**. `ClusterFlowConfig` sets `flowId`, `thresholdType`, and `fallbackToLocalWhenFail`. This differs completely from **Nacos rule distribution**, because Nacos only distributes static configs rather than aggregating live request counts across Pods.

```mermaid
flowchart LR
    P1["Orders Pod A"] --> TC1["Token client A"]
    P2["Orders Pod B"] --> TC2["Token client B"]
    P3["Orders Pod C"] --> TC3["Token client C"]
    TC1 --> TS["Sentinel token server / cluster quota"]
    TC2 --> TS
    TC3 --> TS
    TS --> LIMIT["Global budget e.g. 120 QPS"]
```

### 19.3. Token Servers Introduce Their Own Failure Modes

When the token server is unreachable, `fallbackToLocalWhenFail` controls whether clients fall back to local enforcement. **If local fallbacks are too permissive**, a token-server outage breaches global caps; if strictly fail-closed, it causes availability outages. Design failover, token-server HA/latency, and alerts around business risk (contractual vendor caps vs. best-effort catalog). Cluster flow control adds network round-trips depending on mode—never assume it is cheaper or simpler than APIG quotas.

### 19.4. APIG Rate Limit or Sentinel Cluster Tokens?

| Goal | Better Fit |
| --- | --- |
| Block public callers/tenants at Internet edge | APIG rate limiting on authenticated identity/auth, WAF |
| Protect each service process from overload | Sentinel local QPS/thread |
| Shared quota across Orders Pods to partner API | Sentinel cluster token flow control or distributed limiter |
| Cap total RDS writes across multiple products | Gateway/central quotas and DB safeguards, not just Orders Sentinel |
| Cut calls when downstream slows/errors | Sentinel `DegradeRule` on the caller resource |

**Never confuse local circuit breakers with cluster flow control**: breakers react to resource health outcomes, whereas global token servers govern **aggregate throughput/capacity**.

## 20. Business-Aligned Design: Inventory, Payments, Catalog, and Background Workers

### 20.1. Inventory Reads: When Are Cached Stale Reads Acceptable?

**Problem:** Client opens product details showing `stockQuantity`; when Inventory API is overloaded, recent cache keeps catalog browsing working.

**Design:** `FlowRule` on the read route, `DegradeRule` for slow/failing Inventory; `fallback` returns an object carrying `stale=true`, `checkedAt`, `source=CACHE`, and bounded TTL if business owners approve. **Never** rely on cached inventory as authoritative truth during **stock reservation or checkout**.

```json
{
  "sku": "A100",
  "availableQuantity": 12,
  "stale": true,
  "checkedAt": "2026-11-29T02:00:00Z",
  "source": "CACHE",
  "warning": "INVENTORY_TEMPORARILY_DELAYED"
}
```

This is an **illustrative JSON contract**; if stale numbers risk misleading users into believing stock is guaranteed, have the UI label "estimated, confirmed at checkout" or return `UNKNOWN` instead of a number.

### 20.2. `ReserveStock`: Never Return Fake Success

**Problem:** Need to reserve 2 units in RDS before payment finishes. Both RDS transactions and inventory constraints must prevent overselling.

- Use concurrent-count `FlowRule` to avoid opening excessive DB writes/locks.
- If blocked, return `503/429` or `PENDING_RETRY` per API contract; **never** invent a fake reservation ID.
- Caller supplies an **idempotency key** `orderId + reservationVersion`, backed by DB unique constraints/conditional updates.
- If an error occurs after DB commit yet the response drops, the caller queries reservation state before retrying.
- On timeout/open circuit where business supports deferred processing, enqueue a **durably accepted command** into RocketMQ/SMQ managing `PENDING`—never silently switch to async while returning `RESERVED`.

### 20.3. Payment Authorization: Fail Fast with Breakers, Never Skip Reconciliation

**Problem:** Payment partner p99 jumps from 300 ms to 5 seconds and 65% of HTTP responses are 5xx.

**Design:** Bounded HTTP client timeouts/deadlines, error-ratio/slow-ratio `DegradeRule` on `paymentAuthorization`, `DEPENDENCY_UNAVAILABLE` block response, and half-open probes. When a request times out, **the outcome is ambiguous**: query the provider with a stable idempotency key before deciding to retry or compensate. Never return `approved=true` or initiate a new charge when the partner may have already committed.

### 20.4. Catalog Price/Search: Conditionally Valid Degradation

Catalog search generally tolerates eventual consistency. When the search backend slows, `fallback` can return cached recommendations flagged `partial=true` or `source=CACHE` so browsing continues. Still, **final checkout pricing** must verify authoritative pricing/tax rules so stale prices are never charged.

### 20.5. Background Exporter: Queues Beat Holding HTTP Requests

Reporting needs to export one million RDS rows to OSS. Even if `FlowRule threadCount=2` caps concurrent exports per Pod, an HTTP request running for minutes times out gateways. Better approach: `POST /exports` writes a job + outbox record, returns `202`, enqueues to SMQ/RocketMQ, and rate-limited workers write to OSS and update job status. Sentinel can still protect **individual worker steps** from overload, while **durable queues + job ledgers** handle long waits.

### 20.6. When Every Request Fails Yet the Circuit Breaker Never Trips

If an adapter only records RT on successful calls and fails to trace exceptions on `HTTP 500`, an error-ratio breaker stays `CLOSED` even while downstream fails completely. Inspect Feign `ErrorDecoder`, HTTP client exceptions, and failure recording, while ensuring business `404 sku not found` does not count as an outage. **Test against real SDK behavior**, not dashboard labels alone.

## 21. HTTP Codes, Fallback Contracts, and Client Retries

### 21.1. Consistent Mapping Table

| Outcome Type | Typical HTTP Code | Body and Behavior |
| --- | --- | --- |
| Successful business read | 200 | Authoritative result, clear status |
| Policy-approved cached read | 200 with `stale=true` or appropriate HTTP cache headers | Timestamp, source, TTL/notice |
| Per-caller/API quota exceeded | 429 | `RATE_LIMITED`, `Retry-After` when meaningful |
| Downstream unavailable / circuit OPEN | 503 | `DEPENDENCY_UNAVAILABLE`, never fake business success |
| Caller deadline exceeded | 504 at gateway; or layer-specific timeout status | Never assume downstream did not commit |
| Invalid user input | 400/422 | Business validation error; do not retry like infra error |
| Business conflict / out of stock | 409/422 per contract | Never count as service failure to trip circuit |
| Durably persisted async request | 202 | Operation/status URL; business work pending |

**429/503 are API design conventions**, not automatic defaults of `@SentinelResource`; implement matching `blockHandler` or web/gateway handlers. For **service-to-service** calls, return machine-readable error codes and propagate `traceId`.

### 21.2. `Retry-After` and Jitter

When clients receive 429, prevent hundreds of thousands of callers from retrying together one second later. Enforce exponential backoff, jitter, and max attempts. Even with `Retry-After: 1`, clients must respect overall request deadlines and idempotency; payment/stock mutations may retry only when protected by stable operation keys.

### 21.3. Should You Fall Back to a Secondary Service?

Switching to a **read replica/cache** is safe only when read models and freshness match policy. Switching to **payment provider B** after provider A times out risks **double charging** if A committed. Any alternate side-effecting path requires **cross-provider idempotency, reconciliation, and manual review**—avoid fallbacks that silently call another service and hide the primary failure.

### 21.4. Sentinel `FlowException` Is Not a WAF Alert

WAF/APIG blocks bots/security threats; Sentinel `FlowRule` sheds capacity/throughput. Both can return 429/403 depending on policy, yet **owners differ**: security handles abuse, SRE handles resource capacity, and product tunes business SLOs. Tag traces with `blockSource=APIG/SENTINEL/BUSINESS`.

## 22. Metrics, Tracing, and Alerts: Separate Blocks, Downstream Errors, and Business Errors

### 22.1. Minimum Metrics per Resource/Instance

| Metric/Group | Meaning | When Abnormal |
| --- | --- | --- |
| `passQps` / pass count | Requests admitted by Sentinel | Compare against traffic baseline and downstream capacity |
| `blockQps` / block count | Requests blocked by rules | Rule too tight or burst above capacity |
| `rt` p50/p95/p99 | Latency of instrumented resource | Slow downstream / pool queueing |
| `successQps`, `exceptionQps` | Successful/errored calls in Sentinel stats | Check breaker error classification |
| Circuit state changes | `CLOSED`/`OPEN`/`HALF_OPEN` transitions | Flapping delays recovery, false opens |
| `activeThread` / concurrent entries | In-flight calls | Check resource isolation thresholds |
| Dashboard rule version/hash | Effective rules active on each Pod | Config drift / Nacos load failure |
| HTTP 429/503/504 | Client-visible outcomes | Check SLOs and retry amplification |
| RDS CPU/IO/locks/connections | Downstream health | Verify load shedding is protecting the DB |
| Feign/HTTP client timeouts | Outbound dependency health | Check timeout budgets and breaker alignment |
| HPA replicas / Pod restarts / OOM | Capacity dynamics | Check whether per-instance rules scale safely |
| Business orders accepted/declined | Conversion and correctness | Detect overblocking costing revenue or breaking logic |

**Naming note:** Some metrics above are **conceptual**, not guaranteed verbatim Prometheus labels across every plugin. Map them to exact names from Sentinel logs, ARMS/OpenTelemetry, or CloudMonitor exporters. High `blockQps` is not always an error—during a flash sale it may prove protection is working, though business impact must still be tracked.

### 22.2. Circuit State Observer

Sentinel provides an API to register a **state change observer** logging `CLOSED→OPEN→HALF_OPEN`:

```java
import com.alibaba.csp.sentinel.slots.block.degrade.circuitbreaker.EventObserverRegistry;

EventObserverRegistry.getInstance().addStateChangeObserver(
    "auditCircuit",
    (previous, current, rule, snapshot) -> {
        // Use structured logging and metrics in production.
        System.out.printf("resource=%s %s -> %s metric=%.3f%n",
            rule.getResource(), previous, current, snapshot);
    }
);
```

This is a **startup registration snippet**, not a standalone Java class. Verify exact interface/argument types for Sentinel 1.8.9; never dump full stack traces, secrets, or PII on every state change. Tag service, instance, namespace, resource, and `ruleVersion` to explain why circuits tripped.

### 22.3. Sample SLOs and Alerts

| Condition (illustrative) | Assessment | Action |
| --- | --- | --- |
| Checkout API p99 > 800 ms for 5 min | SLO at risk | Inspect downstream RT, threads, and circuits |
| `inventoryQuery` block rate > 10% for 3 min | Tight capacity or rule | Check per-Pod QPS, HPA, DB health; adjust rule with approval |
| Circuit OPEN > 3 times / 5 min | Flapping dependency or overly sensitive config | Inspect error classification, min requests, and window |
| Payment failures > 1% | Business-critical alert | Reconcile with provider; never fake approved fallback |
| Nacos rule datasource fails to load post-startup | Missing protection | Block rollout / apply last-known-good fallback |
| Dashboard port 8719 publicly exposed | Security incident | Revoke public access, rotate auth, and audit |
| Source RDS CPU > 90%, rising locks | Downstream saturation | Protect concurrency and DB queries |
| API 429 spikes during HPA scale-down | Insufficient local threshold/capacity | Check HPA schedule, warm-up, readiness, and retries |

Thresholds are **for learning only**; calibrate to real SLOs, costs, and traffic, preferring **burn-rate alerts** over paging on single blocked requests. If a resource gets 3 calls/minute, an error-ratio breaker lacks sample volume—never set `minRequestAmount=100` and wonder why it never opens.

### 22.4. Correlation and Business Traces

Illustrative trace log:

```json
{
  "timestamp": "2026-11-29T05:10:00Z",
  "service": "orders-service",
  "instance": "pod-orders-a",
  "resource": "paymentAuthorization",
  "traceId": "trace-lab-0001",
  "ruleType": "DEGRADE",
  "circuitState": "OPEN",
  "httpStatus": 503,
  "businessOutcome": "NOT_CONFIRMED",
  "ruleVersion": "sentinel-orders-v8"
}
```

This is a **custom application log schema**, not Sentinel's built-in format. When blocked, `businessOutcome=NOT_CONFIRMED` is safer than `PAYMENT_FAILED` because it **does not imply the provider declined**. Never log card numbers, tokens, emails, or payment PII.

## 23. Safe Deployment Rules and Load/Chaos Testing

### 23.1. From Staging to Production

1. Identify **critical resources** and dependency owners; draw the call graph.
2. Verify SCA BOM/Sentinel version, Feign/Gateway adapters, and AOP instrumentation.
3. Run traffic smoke tests and verify exact resource names in Dashboard/traces.
4. Confirm Nacos rule JSON parses and loads on **all Pods**, not just one instance.
5. Ramp load tests to locate the p99 knee point; pick QPS/thread thresholds and slow/error strategies.
6. Inject faults into mock Inventory/timeouts to trip breakers; observe 429/503s and zero fake successes.
7. Canary on a Pod subset/namespace or rule version, monitoring fail-fast rates, RDS health, and conversion.
8. Expand rollout with **rollback plans** for code and Nacos configs; avoid changing rules, app code, and gateway limits simultaneously unnecessarily.
9. Verify CloudMonitor/SLS/ARMS alerts, Nacos edit audits, port 8719 network policies, and runbooks.
10. Drill Pod restarts, HPA scaling, and Nacos outages to verify protections hold.

### 23.2. A Responsible Fault-Injection Plan

```text
Healthy baseline:
  Inventory response = 50ms, error ratio ~0
  Orders limit = 60 QPS per instance

Test A — high input:
  Send 120 QPS to one instance for 30s
  Expect FlowException/429 for excess (with variance)
  Assert Inventory/RDS latency stays within lab budget

Test B — slow dependency:
  Mock 80% inventory calls = 800ms (threshold 500ms)
  minRequestAmount=20, stats=10s
  Expect circuit OPEN, fast-fail, then HALF_OPEN probes after timeWindow

Test C — downstream 5xx:
  Mock 60% HTTP 5xx translated to exceptions
  Error ratio count=0.5, minRequests=20
  Expect OPEN after enough samples, no false stock available

Test D — recovery:
  Restore healthy 50ms responses
  Observe HALF_OPEN probe succeeds and CLOSED resumes
  Assert no retry storm and business ledger consistent
```

Expected outcomes hold only when code/adapters, request distribution, mock timings, and stats windows align. This lesson **never** asks to disrupt production or attack public services. With k6/JMeter/wrk, load-test **authorized private lab endpoints** within approved quotas only.

### 23.3. Load Tests Must Compare Before vs. After

| Metric | Without Protection | With Protection | Reasonable Expectation |
| --- | --- | --- | --- |
| Allowed requests | Can overload backend | Capped within budget | Lower peak, higher stability |
| HTTP p99 | Spikes sharply at saturation | Steady for accepted requests | Evaluate alongside blocked rate |
| RDS connections/locks | Can hit ceiling | Reduced via concurrency cap | Never zero due to background load |
| Dependency 5xx | Spreads to callers | Circuit fails fast past threshold | Intentional rise in controlled 503s |
| Business correctness | Risk of oversell/double retry | Still requires DB invariants | Not guaranteed automatically |
| Recovery | Needs manual restarts | Half-open probes + metrics | Does not fix underlying bugs itself |

### 23.4. Avoid Benchmarking in Mismatched Units

`load generator RPS` differs from `Sentinel resource QPS` if one HTTP call invokes the resource twice; `per-instance QPS` differs from `cluster sum QPS`; `Feign error count` differs from `HTTP 5xx` if decoders do not throw. Align measurement points and labels before comparing.

## 24. Security: Nacos Rules, Dashboard Command Port, and API Authentication

### 24.1. Permission Surfaces to Protect

| Resource | Policy / Permission | Common Vulnerability |
| --- | --- | --- |
| **Sentinel Dashboard** | Private network/bastion only, authn/authz enforced | Public Dashboard letting anyone edit limits |
| **Sentinel command port (default 8719)** | Accessible only by Dashboard/authorized control plane | Open to Internet → attackers alter local rules |
| **Nacos namespace/group/dataId** | Role-based audited edits; runtime read-only where possible | Leaked admin credentials or unreviewed edits |
| **ACK Pods/Services** | NetworkPolicy/SG for intra-VPC; separate health/admin endpoints | App debug ports exposed via public ingress |
| **APIG/ALB/WAF** | TLS, JWT, client identity, rate limits | Trusting client-supplied `X-User-ID` |
| **RDS/PolarDB/Redis** | DB credentials, VPC/SG, per-service roles | Caller throttled while DB allows root access |
| **SLS/ARMS** | Masked logs, retention, least privilege | Traces capturing full payment/PII on OPEN |
| **Cloud resource APIs** | RAM policies and change audits | Service holding unneeded `AdministratorAccess` |

**Note:** Sentinel OSS Dashboard is not an enterprise IAM system like RAM. For multi-team governance, use an **approval/config pipeline** pushing versioned Nacos configs via a narrowly scoped service account. RAM secures Alibaba Cloud resources; **Nacos auth** and network policies still must be maintained per deployment.

### 24.2. Never Replace JWTs with `limitApp` or `RequestOriginParser`

Sentinel `limitApp` separates traffic by **trusted** caller identity. If origin reads unverified `X-Tenant-Id` headers directly from clients, attackers spoof headers to bypass quotas. Validate tokens at API Gateway, pass verified identity through trusted channels/context, and apply rate limits—service resource protection is the second line of defense.

### 24.3. Controlling Who Can Lower or Raise Limits

Changing a rule from `count=60` to `count=0` **cuts off traffic**; raising 60 to 100,000 **invites overload**. Both are high-risk production changes requiring:

1. Change requests naming resource, old/new thresholds, effective window, and rationale.
2. Impact review on **RDS/payments/tenant fairness**, not just one Pod's traffic.
3. Canary, metrics, and rollback.
4. Operator audit, config version/hash, and staging promotion.
5. Separation of **viewer**, **editor**, and **approver**—never give developer service accounts blanket edit access across all Nacos rules.

### 24.4. Handling Sensitive Data Consistently

A log entry `CircuitOpen paymentAuthorization for customer 123` may aid debugging, yet **never** log card PANs, credentials, signed URLs, raw emails, or user tokens. Use opaque/hashed identifiers with retention policies for per-user/tenant analysis, and avoid high-cardinality PII trace labels.

## 25. FinOps: Guardrails Lower Infra Costs Yet Can Cost Revenue

### 25.1. Microservices Cost Drivers

| Cost Category | How It Relates to Sentinel |
| --- | --- |
| ACK/ECS/ECI compute | Flow control curbs CPU/thread spikes; provisioned compute still bills |
| RDS/PolarDB compute/IO/storage | Shedding DB overload reduces IO spikes and failures |
| APIG/ALB/WAF | Edge rate limiting bills by requests/traffic per edition; local Sentinel does not reduce edge billing |
| Managed MSE Nacos | Config center cluster, watches/availability, and quotas |
| SLS/ARMS/CloudMonitor | Metric/trace/log ingestion and retention; avoid logging full stack traces per blocked call |
| RocketMQ/SMQ | Async overflow incurs broker storage, requests, retries, and DLQ costs |
| Network/egress | Cross-Region/VPC/public transfers; failed/retried calls add bytes |
| Third-party payment/APIs | Quotas/rate limits prevent overage charges and retry fees |
| Operational cost | Incidents, debugging, and test/rollout complexity |

**OSS Sentinel charges nothing per `FlowRule`**, yet Pod CPU/memory, Dashboard/Nacos networking, and operations carry real costs. Never tune limits purely to slash infra bills at the cost of blocking **valid transactions** and hurting conversion.

### 25.2. Protected Request Volume Example

```text
Flash sale load                        4,000 incoming requests/s
Gateway admits                        2,000 requests/s
Orders local Sentinel sum admits       800 requests/s
Inventory DB sustainable budget        650 queries/s

If 1 admitted HTTP call ≈ 1 inventory query:
  800 > 650: Sentinel rules are still too wide.
If 30% requests hit cache:
  800 × 70% ≈ 560 inventory queries/s
  may fit budget, if cache hit ratio holds.
```

These are **synthetic figures**. Never size production thresholds purely from lab cache hit rates when production hot keys/TTLs differ. Use real measurements with headroom. `blockCount` shows **protection working**, yet must sit beside lost orders, retry loops, and refund metrics.

### 25.3. Scale-Out vs. Raising Limits

When traffic climbs, consider three options:

1. **Add Pods** if Orders CPU is the bottleneck, downstream has spare capacity, and HPA/Cluster Autoscaler reacts fast enough.
2. **Optimize code/cache/DB** if each request fires 20 queries or long transactions; raising Sentinel limits only hammers the DB harder.
3. **Offload background work to queues** if synchronous replies aren't needed, returning `202`/job status instead of holding threads.

Evaluate by **total cost per successful business operation**, p95/p99, and error budgets—not cost per raw request. An edge-blocked request still incurs minor client/network cost yet spares expensive downstream work.

### 25.4. Measure Revenue and Success Rate on Every Rule Change

Raising a QPS cap from 100 to 200 might push 5xx from 0.1% to 8%, lowering total completions and raising retry costs. Dropping 100 to 10 keeps p99 spotless while rejecting 90% of orders. Optimize along the **Pareto frontier** balancing availability, latency, UX, overload risk, and cost.

## 26. Troubleshooting: Sentinel Not Blocking, Overblocking, or Failing to Open Circuit

### 26.1. Diagnostic Tree

```mermaid
flowchart TD
    S["Rule not behaving as expected"] --> A{"Resource name shown in metrics?"}
    A -->|No| RES["Check instrumentation, proxy, URL normalization, traffic"]
    A -->|Yes| B{"Effective rule loaded into Pod?"}
    B -->|No| CFG["Check Nacos DataId/namespace/parse/auth/network"]
    B -->|Yes| C{"Actual test load exceeds threshold?"}
    C -->|No| RATE["Check per-Pod QPS, sample window, HPA/traffic split"]
    C -->|Yes| D{"Flow or Degrade?"}
    D -->|Flow| FLOW["QPS vs thread count, behavior, context/origin"]
    D -->|Degrade| DEG["error tracing, minRequestAmount, statIntervalMs, timeWindow"]
    FLOW --> E["Check handler HTTP status, blocked metrics"]
    DEG --> E
    E --> F["Canary fix, re-test and business reconciliation"]
```

### 26.2. Symptom and Cause Matrix

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| `@SentinelResource` has no effect | Self-invocation via `this`, unmanaged `new` bean, missing AOP | Call through another Spring bean proxy; test explicit entry |
| Dashboard misses the app | Zero traffic/heartbeats, wrong Dashboard addr, Pod IP, port 8719 | Check app logs, network, heartbeats, resource calls |
| Pod restart loses limits | Dashboard rules were in-memory only | Configure Nacos datasource or last-known-good config |
| Pod Ready yet Nacos rules missing | Wrong DataId/group/namespace, JSON parse/auth error | Check datasource logs/effective rules; alert on load errors |
| Limit 60 QPS yet cluster takes 300 | Local per-Pod rule across 5 Pods | Account for per-instance vs. global; use APIG/cluster tokens |
| Limit 60 QPS yet one Pod stops at 20 | Skewed gateway/HPA load or traffic misses resource | Inspect per-instance QPS/route chains |
| `FlowException` spikes while dependency healthy | QPS cap too tight, warm-up/rate limiter | Load-test thresholds and adjust with approval |
| `DegradeRule` stays CLOSED on HTTP 500 | `ErrorDecoder` doesn't throw / `Tracer` missing | Check exception stats and fix instrumentation |
| Circuit stays CLOSED after 3 requests | `minRequestAmount=20` or window too short | Increase test volume; do not blindly drop min |
| Circuit trips constantly on `400` | Business validations counted as infra errors | Exclude/handle business exceptions properly |
| Circuit stays OPEN without recovering | Probe fails, slow downstream, timeout mismatch | Inspect half-open probes and downstream health |
| `fallback` runs instead of `blockHandler` | Wrong handler signature or rule on different resource | Check `blockHandler` args/return type and annotation |
| Client gets HTTP 200 despite DB down | Fallback fabricates stock/business data | Return UNKNOWN/503; audit affected orders |
| Feign calls unprotected | `feign.sentinel.enabled` off or BOM mismatch | Verify adapter, resource names, and calls |
| Gateway lacks route limits | Wrong `routeId`/adapter/WebFlux version | Check `GatewayFlowRule` and `GatewayFilter` wiring |
| Hot SKU still overloads DB | Only route-level limit, no param-flow | Add `ParamFlowRule`/DB locks/cache; guard writes |
| HPA scales up yet DB saturates | Local limits multiply by replica count | Use global quotas/gateway/backpressure/admission |
| Chaos test raises 429/503 while p99 drops | Load shedding is working as intended | Compare accepted success rate and business outcomes |

### 26.3. Runbook: Dependency Failure Opens Circuit

1. Identify **resource name, instance/Pod, `DegradeRule` version, strategy, and thresholds**.
2. Pull sample `HTTP 5xx`, `traceId`, Feign/client errors, and source RDS/Inventory metrics for the window.
3. Separate **slowness** (network/DB locks/GC) from **errors** (code/schema/credentials). Never widen breakers before downstream recovers.
4. Verify `timeWindow`, half-open probes, caller SLOs, and HTTP status codes.
5. For ambiguous payment outcomes, **query the provider/ledger by idempotency key**—never retry with a new key.
6. Fix root causes (pools, queries, failover, config), canary traffic safely, and observe transition to `CLOSED`.
7. Once healthy, tune thresholds/timeouts/retry budgets with data and publish an approved Nacos config version.
8. Document timeline, affected request count, business reconciliation, and follow-up tests.

### 26.4. Runbook: Overblocking After Rolling Deploy

1. Diff rules before/after, Pod counts/HPA, and warm-up settings.
2. Check HPA scale-down/CPU, cold starts, Nacos effective rules per Pod, and resource names.
3. Distinguish APIG 429 vs. Sentinel 429 vs. WAF/security blocks.
4. If thresholds are too tight, roll back Nacos rules to last-known-good with approval; never strip all production safeguards.
5. Canary re-test throughput, RDS IO/pools, p99, and valid business completions.
6. Assess whether genuine capacity additions or async offloading are required rather than just bumping limits.

## 27. Lab: Protecting Orders Against Flash Sales and Inventory Outages

### 27.1. Lab Scope and Resources

Use an **authorized Alibaba Cloud sandbox** with approved budget; without cloud permissions, run Spring Boot locally with local Nacos/mock Inventory—**never claim results measured on ACK/Alibaba Cloud**.

```text
Language/Framework:       Java 17+, Spring Boot 3.5.x (example)
Spring Cloud Alibaba:     2025.0.0.0, Sentinel 1.8.9 via BOM
Application A:            orders-sentinel-lab (port 8081)
Application B:            inventory-mock-lab (port 8082)
Rule datasource:          Nacos lab namespace, orders-flow/degrade.json
Observability:            Sentinel Dashboard private, SLS/metrics optional
Deployment:               1 Pod → 2 Pods (ACK lab) or 1 → 2 local processes
Dependency:               RDS MySQL mock/safe dataset, no real payments
Optional:                 Cloud-native API Gateway/ALB private route
Traffic generator:        k6/JMeter/wrk/hey against lab endpoint only
Cost guard:               cap replicas, request rate, duration and cleanup
```

**Never load-test** public Internet endpoints, production RDS/PolarDB, or real payment partners. Use synthetic SKU/Order IDs; for slow-dependency simulation, bound mock delays so shared services never hang.

### 27.2. Preparing the Orders App and Resource Protection

1. Create a Spring Boot app using the Section 13 BOM and `spring-cloud-starter-alibaba-sentinel`.
2. Define `InventoryQueryService.findStock(sku)` with `@SentinelResource("inventoryQuery")`, `blockHandler`, and `fallback` signatures matching Section 14.
3. Controller `GET /v1/inventory/{sku}` calls the service bean through the Spring proxy, mapping `OK→200`, `RATE_LIMITED→429`, `CIRCUIT_OPEN/DEPENDENCY_FAILED→503`.
4. Implement mock Inventory `GET /internal/inventory/{sku}` supporting `healthy`, `slow`, and `errors` modes controlled via **an authorized lab config**; never ship insecure hidden modes to production.
5. Configure fixed `InventoryClient` timeouts, small connection pool, and 5xx exception decoding; do not blindly retry all errors.
6. Send one test request and verify status fields so `null` is never treated as zero stock.

### 27.3. Task A — QPS Limit and HTTP 429

In **lab Nacos**, create `orders-flow.json`:

```json
[
  {
    "resource": "inventoryQuery",
    "grade": 1,
    "count": 5,
    "limitApp": "default",
    "strategy": 0,
    "controlBehavior": 0
  }
]
```

Send ~**15 requests/s** to **one instance** for 30 seconds while mock dependency returns 200. Expected:

- `passQps` hovers near the limit; excess hits `FlowException` mapped to **429**.
- Exact block ratio will not equal 66.7% every second due to windowing, arrival jitter, and generator timing; evaluate over time series.
- Inventory mock and HTTP client pools stay healthy.
- `blockHandler` runs on `FlowException` instead of `fallback`.

Illustrative **k6 script**—run only in authorized environments:

```javascript
import http from 'k6/http';
import { sleep, check } from 'k6';

export const options = {
  vus: 5,
  duration: '30s',
  rps: 15,
  thresholds: {
    http_req_duration: ['p(99)<2000']
  }
};

export default function () {
  const base = __ENV.LAB_URL || 'http://127.0.0.1:8081';
  const r = http.get(base + '/v1/inventory/A100');
  check(r, {
    'response is 200, 429 or expected service-degraded 503':
      (res) => [200, 429, 503].includes(res.status)
  });
  sleep(0.1);
}
```

Note for newer k6 versions: VUs/RPS options vary by executor; for **exact 15 RPS**, use the `constant-arrival-rate` executor with tuned `rate`/`timeUnit`/`preAllocatedVUs`. For a simple lab cap test, the script above suffices—not a scientific throughput benchmark. In production, separate intentional 429s when reporting p99 SLOs.

### 27.4. Task B — Concurrent Calls

1. Update lab flow JSON to `grade=0, count=3` (max **3 concurrent entries per instance**).
2. Switch mock Inventory to `slow=500ms` and fire 10 nearly simultaneous requests.
3. Expect at most 3 entries executing while excess gets blocked, even at modest average QPS.
4. Measure `activeThread`/in-flight counts and HTTP 429s, confirming no more than 3 concurrent downstream calls **within the instrumented resource**.
5. Reset grade back to QPS before testing circuits.

**Note:** `FLOW_GRADE_THREAD` is a Sentinel semaphore cap, not a cap limiting the JVM to 3 threads; HTTP requests can use other threads outside the resource.

### 27.5. Task C — Circuit Breaker by Slow Request Ratio

Update `orders-flow.json` to a non-blocking high threshold for the lab, and `orders-degrade.json`:

```json
[
  {
    "resource": "inventoryQuery",
    "grade": 0,
    "count": 300,
    "slowRatioThreshold": 0.6,
    "minRequestAmount": 20,
    "statIntervalMs": 10000,
    "timeWindow": 10
  }
]
```

In DegradeRule 1.8.x: `grade=0` is **slow request ratio**, `count=300` is the **300 ms** RT threshold, and `slowRatioThreshold=0.6` is 60%. Set mock Inventory to **700–900 ms** for 80% of requests over 10 seconds with enough samples. Observe:

1. Before `minRequestAmount`, the breaker has insufficient statistical samples.
2. Once the ratio breaches threshold, circuit goes **OPEN** and new calls hit `DegradeException`/503 without calling the mock.
3. Wait **`timeWindow`** and observe the **`HALF_OPEN` probe**; if the mock stays slow, the circuit re-opens.
4. Restore mock to healthy 30–50 ms, wait for a successful probe, and observe **`CLOSED`**.
5. Log transitions from `EventObserverRegistry` or Dashboard/metrics, recording p99 before/during/after failure.

**Never** claim every run trips on the exact 20th request; sampling windows, concurrency, completion timing, and SDK details determine the exact moment.

### 27.6. Task D — Error Ratio and `exceptionsToIgnore`

1. Change Nacos DegradeRule to `grade=1, count=0.5, minRequestAmount=20, statIntervalMs=10000, timeWindow=10`.
2. Make mock Inventory return **HTTP 503** for ~70% of requests, ensuring the Feign/HTTP client **translates 503 into an exception** counted by Sentinel.
3. Expect circuit `OPEN` once min samples and error ratio trigger, `fallback` on dependency errors, and `blockHandler` on `DegradeException`.
4. Restore mock to 200; observe `HALF_OPEN → CLOSED`.
5. Make mock return business **`SKU_NOT_FOUND`** (typically 404 domain error) and list `UnknownSkuException` in `exceptionsToIgnore`; it should **not** trip the circuit per business contract.
6. If the circuit fails to open, inspect HTTP decoders/`Tracer` and effective rules—**do not drop thresholds blindly** when errors are uninstrumented.

### 27.7. Task E — Warm-Up and Uniform Rate Limiter

- **Warm-up:** set `controlBehavior=1` (per illustrative Java `FlowRule` mapping), `warmUpPeriodSec=10`; after prolonged idle time, send a small burst and measure `passQps` ramping gradually compared to fast-reject baseline.
- **Uniform queue:** set `controlBehavior=2`, `maxQueueingTimeMs=100`, and an appropriate QPS count; measure wait times and rejections when requests cannot complete within deadline.
- **Acceptance:** zero HTTP requests held past overall gateway/app deadlines unlogged, and zero reliance on in-memory queues for durable jobs.
- **Cleanup:** restore fast reject before later tests to prevent skewed results.

Numeric `controlBehavior` values are **Java `FlowRule` constants**, not generic HTTP configs; verify exact version constants.

### 27.8. Task F — Hot Parameter `skuId`

1. Target resource `inventoryBySku` accepting `skuId` and apply `ParamFlowRule(paramIdx=0, count=5)`.
2. Call `A100` on 1 instance at >5 req/s mixed with other SKUs.
3. Confirm hot `A100` throttles at the threshold while low-traffic SKUs remain unaffected.
4. Verify `EntryType.IN` and `entry.exit(1, skuId)` pass identical arguments.
5. Evaluate cardinality and memory overhead; never pass PII as parameters.

### 27.9. Task G — Single Instance to Multiple ACK Pods

1. With **1 Pod** and `FlowRule QPS=5`, measure `passQps`/`blockQps` on that Pod.
2. Scale to **2 Pods** on ACK (or 2 local processes) sharing the same Nacos rule.
3. Send traffic through the load balancer and compare **per-Pod** vs. **aggregate** QPS. Total admitted rate roughly doubles when load balances evenly.
4. If the system requires a strict **5 QPS** global cap, explain why local rules fail and design an APIG/global token limiter.
5. Simulate a network partition to Nacos in the **lab** (never production); check whether running Pods retain last-known rules or fail startup, then restore networking and verify rule versions.
6. Confirm Pod readiness and transport port 8719 are never exposed to the Internet.

### 27.10. Task H — Correct Fallbacks Without Corrupting Business Semantics

Test three paths:

| Test | Mock Outcome | Required Result |
| --- | --- | --- |
| H1 | Inventory returns 10 available | 200 with `availableQuantity=10` from source |
| H2 | Sentinel flow block | 429, `RATE_LIMITED`, quantity null/UNKNOWN |
| H3 | Circuit OPEN / dependency timeout | 503, `CIRCUIT_OPEN` or `DEPENDENCY_FAILED`, never fabricate stock |

For simulated payments, if the client times out after mock commit, query the **idempotency ledger** before retrying—never return `approved=true` in fallback. This validates **business correctness**, not just `blockHandler` execution.

### 27.11. Task I — Monitoring/FinOps and Rule Rollback

1. Collect Sentinel QPS/`blockQps`/RT/errors/circuit state alongside HTTP 429/503, RDS pools/CPU, and HPA replicas.
2. Record **Nacos `ruleVersion`** before/after changes, inspecting diffs and effective rules per Pod.
3. Compare p99 and valid business completions **before/after** enabling protection; never celebrate rising 503s if false blocks spike.
4. Verify SLS log sanitization, Sentinel command port networking, and Nacos write permissions.
5. Practice rolling Nacos back to last-known-good in the lab and confirm Pods pick up the reverted rules and recover metrics.
6. Record incurred costs: ACK/ECS, Nacos/MSE, Dashboard, SLS/ARMS, RDS, APIG, load generator; tear down resources once approved.

### 27.12. Lab Report Template

```text
Lab environment/Region/SCA Boot Cloud Sentinel versions:
Resources and expected per-instance/global limits:
Nacos namespace/group/DataId and effective rule hashes:
Pod count / traffic generator configuration / test duration:
Before: QPS, blockQps, p95/p99, exception ratio, RDS usage:
Flow: grade/count/controlBehavior, observed 429, blocked ratio:
Thread: concurrent entry max, mock delay, queueing behavior:
Degrade: grade/count/slowRatioThreshold/minRequestAmount/statIntervalMs/timeWindow:
Circuit event timeline CLOSED -> OPEN -> HALF_OPEN -> CLOSED:
Feign/client exception mapping and business exception exclusions:
HTTP status, fallback payload and payment/stock consistency:
Hot SKU param flow test and cardinality check:
1 vs 2 Pods, aggregate accepted QPS and global quota assessment:
Nacos outage/drift findings, rule rollback evidence:
Cost estimates, security checks, incident notes and cleanup:
```

**Never claim to have run k6, Maven/Gradle, Java, or real Alibaba Cloud resources** if you only read/wrote docs. Configs and outputs in this lesson are **templates for learners to execute**, adjusted to actual quotas and SDKs.

## 28. Acceptance Matrix and Anti-Patterns to Avoid

### 28.1. Acceptance Criteria

| ID | Topic | Passing Condition |
| --- | --- | --- |
| T01 | Version compatibility | SCA 2025.x, Spring Cloud/Boot, Sentinel core, and adapters align via BOM |
| T02 | Resource instrumentation | `inventoryQuery` appears after real calls with a stable name |
| T03 | QPS flow | Excess requests on **one instance** are throttled |
| T04 | Thread flow | Concurrent entries capped without needing high QPS |
| T05 | Fast reject | Rejects promptly without parking requests in memory queues |
| T06 | Warm-up | Admitted throughput ramps smoothly from cold/idle per policy |
| T07 | Uniform queue | Wait times bounded within HTTP deadlines |
| T08 | Flow strategies | Distinguishes DIRECT/RELATE/CHAIN with valid `refResource`/context |
| T09 | Origin | Uses trusted caller identities, never raw client headers |
| T10 | Hot parameter | Hot SKU throttles without blocking low-traffic SKUs |
| T11 | Param entry lifecycle | Every `entry(..., args)` pairs with matching `exit(count, args)` |
| T12 | Circuit slow ratio | RT threshold (ms) and `slowRatioThreshold` configured accurately |
| T13 | Circuit error ratio | `count=0.5` means 50%, with sufficient min requests/interval |
| T14 | Circuit error count | `count` tracks absolute errors, not a ratio |
| T15 | Time units | `statIntervalMs` in ms, `timeWindow` in seconds |
| T16 | `CLOSED→OPEN` | Opens past threshold on real errors/slow calls |
| T17 | `OPEN` fail-fast | Requests block without hitting downstream |
| T18 | `HALF_OPEN` probe | Probes evaluate recovery and return `CLOSED` when healthy |
| T19 | Exception accounting | HTTP 5xx traced as dependency failure where appropriate |
| T20 | Business error exclusion | `OUT_OF_STOCK`/`PaymentDeclined` do not open circuits |
| T21 | Annotation handler | `blockHandler` takes `BlockException` with matching signature |
| T22 | Fallback | `fallback` never turns unknown stock into available stock |
| T23 | AOP proxy | Bean proxy intercepts calls; self-invocation gaps recognized |
| T24 | Programmatic entry | Every `SphU.entry` pairs with `exit` and proper error tracing |
| T25 | Nacos datasource | FLOW/DEGRADE Data IDs and JSON parsers load cleanly |
| T26 | Rule persistence | Pod restarts retain rules persistently from Nacos |
| T27 | Rule consistency | Effective rules/versions verified across all Pods |
| T28 | Dashboard | Machines/resources/metrics visible; memory-only caveat understood |
| T29 | OpenFeign | Adapter enabled; fallback never masks business state |
| T30 | Spring Cloud Gateway | `GatewayFlowRule` applied by route/`ApiDefinition` with adapter |
| T31 | Local vs. global | 2 Pods at 5 QPS local never mislabeled as 5 QPS cluster-wide |
| T32 | Cluster token flow | Token server/client and fail-to-local trade-offs understood |
| T33 | HTTP status | QPS 429, circuit/dependency 503, timeouts not faked as business failures |
| T34 | Downstream safety | RDS/Inventory p99/connections stay within budget under load |
| T35 | Monitoring | Tracks pass/block/exception/RT/circuit events and business SLOs |
| T36 | Alerts/runbooks | Isolates root causes and rolls back rules with approval |
| T37 | Security | 8719/Dashboard/Nacos write unexposed publicly; least privilege |
| T38 | Capacity | HPA replicas factored into aggregate QPS |
| T39 | FinOps | Evaluates compute/DB/broker/observability costs and conversion impact |
| T40 | Cleanup | Lab resources cleaned up safely without lingering charges |

### 28.2. Anti-Patterns and Consequences

| Anti-Pattern | Consequence | Better Approach |
| --- | --- | --- |
| Adding `@SentinelResource` assuming QPS limit is active | Zero rules exist, nothing blocks | Name resource and load `FlowRule` separately |
| Calling `this.findStock()` inside same class | AOP proxy bypassed | Call via Spring bean or explicit entry |
| Setting `FlowRule count=100` on 10 Pods calling it global 100 QPS | Admits ~1,000 QPS | APIG / cluster token flow / central quota |
| Using `DegradeRule` instead of `timeout` | HTTP calls still hang until client timeout | Combine deadlines/timeouts + circuit breakers |
| Setting `count=500` for error ratio | Wrong unit; broken rule | Use 0–1 for error ratio |
| Setting `statIntervalMs=10` wanting 10 seconds | 10 ms window causes noisy stats | Set `10000` ms for 10 seconds |
| Dropping `minRequestAmount` to 1 "so circuit definitely opens" | Flapping/false positives on low traffic | Balance sample size with real traffic |
| Counting all business `4xx` in error ratio | Circuit opens from invalid user input | Classify errors and exclude business rejections |
| Returning `stock=100` fallback when Inventory is down | Overselling and corrupted data | `UNKNOWN`/503 or marked stale cache |
| Payment timeout falling back to `approved=true` | Double charges / wrong orders | Query provider ledger by idempotency key |
| Retrying every 429/503 immediately | Retry storm defeats load shedding | Capped backoff + jitter and retry budgets |
| Configuring rules only in Dashboard | Pod restarts wipe rules | Persistent Nacos datasource |
| Editing both Dashboard and Nacos without precedence | Rule drift or silent overwrites | Single source of truth and change pipeline |
| Nacos rule fails to load yet readiness stays green | New Pods run unprotected | Validate effective rules/config health |
| Exposing command port 8719 publicly | External actors alter rules/read state | Private networking + auth/ACL |
| Basing `limitApp` on client-supplied header | Callers spoof headers to bypass quotas | Trusted identity from APIG/tokens |
| Scaling Pods endlessly to fix 429s | Connection storm against RDS | Rate-limit to downstream budget |
| Holding HTTP requests in rate limiter for minutes | Gateway timeouts, lost memory queues | Durable queues + `202` |
| Declaring victory just because p99 fell after blocking | Might be blocking 90% of customers | Evaluate accepted completions, conversion, and SLOs |
| Load-testing Production payment providers | Affects real users, fees, and ledgers | Use mocks/staging with rate/cost caps |

## 29. Production Checklist: From Capacity Planning to Rule Governance

### 29.1. Architecture, Resources, and Thresholds

- [ ] Clearly chose **flow control** (capacity) vs. **circuit breaker** (health) per resource.
- [ ] Documented Orders/Inventory/Payments/Pricing call graph, latency budgets, and source-of-truth DBs.
- [ ] Aligned SCA/Boot/Cloud/Sentinel/Feign/Gateway versions from the compatibility matrix without mixing legacy bits.
- [ ] Stabilized resource names with normalized URLs, avoiding per-user resource explosion.
- [ ] Defined QPS and concurrency budgets **per Pod**, accounting for replica counts and global downstream limits.
- [ ] Validated thresholds with load tests rather than copying defaults.
- [ ] `FlowRule` uses proper QPS/thread grade, DIRECT/RELATE/CHAIN strategy, and `controlBehavior`.
- [ ] `DegradeRule` configures exact grade, count, min requests, stats window, and OPEN duration.
- [ ] Independent timeouts/deadlines/connection pools/bulkheads/retry budgets configured alongside Sentinel.
- [ ] Business errors excluded from downstream error ratios.
- [ ] Hot SKU/caller origin protection configured where needed without raw PII or untrusted origins.
- [ ] Global quotas enforced at APIG/cluster token server when cluster-wide caps are required.
- [ ] HPA scaling will not push aggregate admitted requests past RDS/partner capacity.

### 29.2. Business Correctness

- [ ] `blockHandler` accepts `BlockException` with exact signature and returns machine-readable statuses.
- [ ] `fallback` never fabricates payment/stock/order success.
- [ ] HTTP 429 vs. 503 vs. 504 documented clearly without conflating retryable business states.
- [ ] Payment/stock mutations use stable idempotency keys and transactional ledgers.
- [ ] External provider timeouts are treated as **unknown outcomes** until reconciled.
- [ ] Stale cached reads carry `stale`/`checkedAt`/`source` and are blocked from checkout commits per policy.
- [ ] Long background tasks use durable queues/`202` rather than blocking HTTP threads.
- [ ] Sentinel/rule errors never swallow exceptions and cause improper transaction commits.

### 29.3. Rule Persistence, Security, and Operations

- [ ] Nacos persistent datasource configured; one authoritative source per service + env + rule type.
- [ ] Nacos `dataId`/group/namespace/credentials/versioned configs reviewed; zero hardcoded secrets.
- [ ] Dashboard accessible only over trusted networks; client port 8719 never public.
- [ ] Effective rules verified after startup/restart/rollout with alerts on datasource load failures.
- [ ] Nacos rule rollback runbook, operator audits, change approvals, and canary procedures established.
- [ ] Sentinel pass/block/RT/exception/circuit-state metrics and correlation-ID logs monitored.
- [ ] SLOs measured at HTTP/business layers, RDS/PolarDB CPU/IO/locks, HPA replicas, and consumer health.
- [ ] Chaos tests run for slow/failing dependencies, half-open probes, HPA scaling, and Nacos outages.
- [ ] SLS/ARMS metrics/logs enforce PII masking, retention, and cost budgets.
- [ ] When cluster token server is unavailable, fallback-to-local matches actual quota risks.
- [ ] Operations team understands `Dashboard online` does not equal `rules persisted`.
- [ ] Cost/performance reviewed before raising limits or scaling replicas.

## 30. Official Documentation and References

Sources below belong to **Spring Cloud Alibaba/Sentinel** or official OSS project documentation cross-referenced in **11/2026**. When deploying, check exact **Spring Boot/Cloud/SCA/Sentinel versions**, enabled features in your Region/instance, and doc updates. Never copy Sentinel 1.5/1.6 snippets into 1.8.9 without verifying circuit-breaking semantic changes.

### 30.1. Spring Cloud Alibaba

- [Version compatibility — SCA 2025.x](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/) — Boot/Cloud/Sentinel BOM matrix, 2025.0 and 2025.1 branches.
- [Sentinel overview](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/overview/) — Sentinel's role in SCA, stability features.
- [Sentinel quick start](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/quick-start/) — `spring-cloud-starter-alibaba-sentinel` starter, resource annotations.
- [Sentinel advanced guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/advanced-guide/) — Dashboard/port 8719, Feign/RestTemplate/Gateway, Nacos datasources, and properties.
- [Spring Cloud Alibaba GitHub releases](https://github.com/alibaba/spring-cloud-alibaba/releases) — changelogs, compatibility, and adapter fixes.
- [SCA 2025.1.x Sentinel sample](https://github.com/alibaba/spring-cloud-alibaba/blob/2025.1.x/spring-cloud-alibaba-examples/sentinel-example/README.md) — dynamic datasource config and rule naming.

### 30.2. Sentinel Core, Flow Control, and Circuit Breaking

- [Sentinel: How to Use](https://github.com/alibaba/Sentinel/wiki/How-to-Use) — `SphU.entry`, `@SentinelResource`, `FlowRule`/`DegradeRule`, and `try/finally`.
- [Flow Control](https://github.com/alibaba/Sentinel/wiki/Flow-Control) — QPS/thread counts, DIRECT/RELATE/CHAIN, warm-up, and uniform queueing.
- [Flow Control: Warm Up](https://github.com/alibaba/Sentinel/wiki/Flow-Control%3A-Warm-Up) — cold-start traffic shaping.
- [Circuit Breaking (Sentinel 1.8+)](https://github.com/alibaba/Sentinel/wiki/Circuit-Breaking) — slow request ratio, exception ratio/count, and state transitions.
- [Circuit Breaking documentation](https://sentinelguard.io/en-us/docs/circuit-breaking.html) — English 1.8+ documentation.
- [Sentinel `@SentinelResource` annotation support](https://github.com/alibaba/Sentinel/wiki/%E6%B3%A8%E8%A7%A3%E6%94%AF%E6%8C%81) — `blockHandler`/`fallback` signatures, `exceptionsToIgnore`.
- [Hotspot parameter flow control](https://sentinelguard.io/en-us/docs/parameter-flow-control.html) — `ParamFlowRule`, entry args, and hot-key pressure.
- [FlowRule Java source (1.8 branch)](https://github.com/alibaba/Sentinel/blob/1.8/sentinel-core/src/main/java/com/alibaba/csp/sentinel/slots/block/flow/FlowRule.java) — grade, strategy, `controlBehavior`, queue params.

### 30.3. Rule Governance, Dashboard, and Gateway/Cluster

- [Dynamic Rule Configuration](https://github.com/alibaba/Sentinel/wiki/Dynamic-Rule-Configuration) — in-memory vs. persistent Nacos dynamic datasources.
- [Sentinel Dashboard](https://github.com/alibaba/Sentinel/wiki/Dashboard) — discovery, metrics, default in-memory rules, short-term retention.
- [API Gateway Flow Control](https://github.com/alibaba/Sentinel/wiki/API-Gateway-Flow-Control) — `GatewayFlowRule`/`ApiDefinition` and adapters.
- [Cluster Flow Control](https://sentinelguard.io/en-us/docs/cluster-flow-control.html) — token server/client, global thresholds, fail-to-local.
- [Sentinel FAQ](https://github.com/alibaba/Sentinel/wiki/FAQ) — common errors, multiple rules on one resource, `BlockException`.
- [Sentinel project releases](https://github.com/alibaba/Sentinel/releases) — engine updates, adapters, security/dependencies.

**Conclusion:** With Spring Cloud Alibaba on Alibaba Cloud, choose **`FlowRule`** to protect resources from **excessive request rates or concurrency**, and choose **`DegradeRule`** when a downstream turns **slow/error-prone enough to fail fast**. Calibrate thresholds from load tests and SLOs rather than using one number everywhere. Keep **rules persistent in Nacos**, secure Dashboard/admin ports, remember **local limits are not ACK cluster-wide limits**, and above all **never turn fallbacks into fake inventory or payment successes**. Combine with timeouts, idempotency, ledger verification, observability, and FinOps to protect both system stability and transaction correctness.
