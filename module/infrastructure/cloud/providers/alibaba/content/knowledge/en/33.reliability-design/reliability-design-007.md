# Graceful Degradation and Core Functionality Prioritization

## 1. What Is Graceful Degradation and Why Does It Matter?

In the **CLOUD_PROVIDERS_ALIBABA** module, learners design and operate applications on Alibaba Cloud spanning RAM, VPC, ECS, OSS, databases, ACK, serverless, event integration, observability, and cost control. An application with multiple dependencies can encounter situations where a product recommendation service slows down, a background queue spikes, Redis becomes unavailable, or an ACK node fails. If every request waits on weak components, minor glitches cascade into core functionality.

**Graceful degradation** is the practice of preserving **the most critical functions** when part of a system weakens—by temporarily shedding optional features, reducing detail, switching to explicitly validated fallback data, or rejecting excess traffic with transparent responses. The goal is protecting **correctness and useful availability**, not merely chasing HTTP 200 responses.

Consider an e-commerce platform:

- When the **recommendation service** fails, product pages still display core details while omitting the "You may also like" widget.
- When the behavioral analytics pipeline lags, orders still commit durably; analytics events buffer into a bounded queue for later processing.
- When the invoice emailer breaks, confirmed payments still succeed while emails retry through a durable workflow.
- When the **orders database** cannot guarantee durable writes, the API must reject order placement with a clear error; **never give users the illusion that payment succeeded**.

Graceful degradation **is not synonymous** with graceful shutdown (orderly process termination), high availability (redundancy), autoscaling, or disaster recovery. They complement each other: degradation maintains a viable core experience while dependencies struggle, whereas the others balance load, expand capacity, or restore normal operations.

After this lesson, learners will be able to:

1. Prioritize functions by **business value, correctness requirements, and dependencies**.
2. Identify where to **fail open** for optional conveniences vs. where to **fail closed** to protect data, money, and access control.
3. Design degradation tiers, triggers, wait budgets, exit criteria, and anti-flapping safeguards.
4. Apply timeouts, bounded retries, circuit breakers, bulkheads, load shedding, queues, and valid fallbacks.
5. Map controls onto **MSE, ALB, ACK, CDN, ARMS, CloudMonitor, SLS**, and Spring Boot applications on Alibaba Cloud.
6. Execute failure injection tests, measure **core-flow SLIs/SLOs**, and write recovery runbooks.

## 2. Prioritize Core Functions Before Writing Fallbacks

### 2.1. Tiering by Business Impact

For an e-commerce platform, construct a priority matrix:

| Tier | Function | Criticality | Behavior when dependencies fail |
| --- | --- | --- | --- |
| **P0 – Correctness and security** | Auth, authorization, pricing/billing, payment confirmation, duplicate prevention | Must never corrupt data or leak info | **Fail closed** wherever verification fails; return clear errors without bypassing security checks |
| **P1 – Core business flows** | Viewing valid product info, carts, order creation while transaction stores are healthy | Preserve when possible with valid inputs | Prioritize CPU, connection pools, and bandwidth; fail cleanly if mandatory dependencies break |
| **P2 – Supporting features** | Recommendations, reviews, advanced search, minor stats | Temporarily disable or serve bounded stale data | Circuit breakers, fallbacks, latency/concurrency caps |
| **P3 – Non-urgent background work** | Marketing emails, analytics dashboards, reindexing, report exports | Defer or throttle frequency | Pause consumers/schedulers, bound queues, catch up later |

**P0–P3 are design classifications**, not built-in Alibaba Cloud labels. Priorities vary by domain: in healthcare, emergency record lookups are P0; in ticketing, TTL seat holds may forbid stale reads altogether.

### 2.2. Three Questions for Every Feature

1. **What breaks if wrong data is returned?** Data leaks, duplicate transactions, bad pricing, or merely a missing promo banner?
2. **What breaks if no data is returned?** Direct revenue loss, minor UX annoyance, or delayed reporting?
3. **Is there a provably safe alternative?** Bounded TTL/AAD cache, static assets, durable queue, or a clear "temporarily unavailable" notice?

Examples:

| Dependency | Dependent request | Degradable? | Safety condition |
| --- | --- | --- | --- |
| Recommendation service | Product page view | **Yes** | Omit recommendations; never alter price or stock |
| CDN/OSS product images | Product page view | **Yes** | Show placeholder images; never use fallback images as fulfillment evidence |
| Product reviews service | Page view | **Yes** | Hide reviews or label counts as unrefreshed |
| Orders RDS | View historical orders | **Conditionally** | Only approved caches, zero cross-tenant leaks, clearly mark staleness |
| Orders RDS | Create order (write) | **No unless an engineered durable write path exists** | Reject new orders cleanly; never fake success |
| Payment provider | Payment | **Cannot fake outcome** | Mark status unknown; apply idempotency and reconciliation |
| Identity provider | Auth/authorization | **Cannot bypass** | Deny when unverifiable, except independently verifiable tokens still within lifetime |
| Email service | Post-transaction confirmation | **Yes** | Persist durable outbox/event first; indicate delayed delivery |

For money, inventory, authorization, or personal data, **faking success via a bogus fallback is far worse than returning a temporary error**.

## 3. Identifying Degradation Boundaries in Alibaba Cloud Architecture

### 3.1. Architectural Example

Suppose a Spring Boot checkout service runs on ACK behind WAF and Application Load Balancer (ALB), persisting orders in RDS MySQL, images/invoices in OSS, caches in ApsaraDB for Redis, alongside a recommendation service and a Message Queue for background tasks. These pieces form a **reference architecture**, not mandatory mandates for every Alibaba Cloud app.

~~~mermaid
flowchart LR
    U["Users"]
    EDGE["WAF + ALB"]
    API["ACK / Spring Boot API"]
    DB[("RDS MySQL<br/>orders, transactions")]
    CACHE[("ApsaraDB for Redis<br/>scoped cache")]
    REC["Recommendation API<br/>P2"]
    OSS[("OSS + CDN<br/>static assets")]
    MQ["Message Queue<br/>background events"]
    WORKER["Email/analytics workers"]
    OBS["ARMS + CloudMonitor + SLS"]
    U --> EDGE --> API
    API -->|"P0/P1: queries/writes"| DB
    API -->|"P1: TTL cache"| CACHE
    API -.->|"P2: timeout/fallback"| REC
    EDGE -.->|"static assets"| OSS
    API -->|"P3: durable event"| MQ --> WORKER
    API -.->|"metrics/traces/logs"| OBS
    REC -.-> OBS
    DB -.-> OBS
~~~

**Degradation boundaries** appear at:

- **API → recommendations:** open circuit / drop optional payload without blocking order display.
- **API → cache:** fall back to origin only if capacity and correctness permit; avoid DB cache stampedes.
- **API → RDS:** preserve transaction semantics for writes; surface errors clearly when unavailable.
- **API → Message Queue:** pure analytics events can drop/sample per policy; post-commit business events require durable outboxes/retries.
- **ALB → API:** health checks, readiness, and reserve capacity isolate individual bad backends; when all backends degrade, protect the app tier with quotas and load shedding.

### 3.2. Strong vs. Weak Dependencies

| Category | Meaning | Handling |
| --- | --- | --- |
| **Strong dependency** | Without it, the operation is no longer business-valid | Protect with timeouts, admission control, replication/failover, and **controlled rejection** when unavailable |
| **Weak dependency** | Without it, core results remain accurate | Circuit breakers, fallbacks, caches, feature shedding |

Per **Microservices Engine (MSE) Microservices Governance** documentation, circuit breaking targets weak dependencies specifically; **concurrency isolation** also contains slow strong dependencies so they don't exhaust all threads. Never attach a fake-value fallback onto a strong dependency just to hide errors.

### 3.3. Defining Blast Radius

A timeout in the recommendation service can tie up Order API threads, saturating connection pools and ALB backends. Queued waits push up CPU and heap, breaking P0/P1 endpoints that don't even use recommendations. Therefore, **isolate P2 resources** from **P0/P1**, and measure each flow separately rather than watching aggregate CPU alone.

## 4. Designing Controllable Degradation Tiers

### 4.1. Service-Quality State Definitions

| Mode | System state | Permitted behavior | Prohibited behavior |
| --- | --- | --- | --- |
| **L0 – Normal** | Components meet SLOs | Full experience | No fallbacks active |
| **L1 – Trim optional** | P2 slow/failing or early overload | Drop recommendations, reviews, secondary images; keep P0/P1 | Never alter prices, stock, or permissions |
| **L2 – Protect core** | Capacity/latency nears saturation | Pause P3 jobs, cut refreshes, throttle P2, prioritize P0/P1 | Never route rejected load straight to RDS and crash the core |
| **L3 – Core at risk** | Transaction paths degraded or core limits reached | Quota-based admission control, valid 429/503s, protect data | Never return HTTP 200 for uncommitted writes or skip auth |
| **Recovery** | Dependencies healthy across consecutive windows | Gradually restore traffic/features while watching SLIs | Never snap 100% open and trigger thundering herds |

Not every application needs exactly five tiers. What matters is that **every tier specifies explicit triggers, actions, owners, rollback, and exit criteria**.

~~~mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Trim: P2 errors/latency exceed threshold
    Trim --> ProtectCore: high load or core SLO starts slipping
    ProtectCore --> CoreRisk: core latency/connections exceed threshold
    CoreRisk --> Recovering: core stable consecutively
    ProtectCore --> Recovering: load returns within safe bounds
    Trim --> Recovering: dependency stabilized
    Recovering --> Normal: gradual ramp and observation window met
    Recovering --> ProtectCore: errors recur
    state "L0: Normal" as Normal
    state "L1: Trim optional" as Trim
    state "L2: Protect core" as ProtectCore
    state "L3: Core at risk" as CoreRisk
    state "Recovery" as Recovering
~~~

### 4.2. Triggers Must Be Measurement-Driven, Not Single-Exception

Useful metrics:

- **P0/P1:** transaction success rate, p95/p99 latency, rejections, queue depth, transaction failures.
- **Downstream:** timeout/error ratios, open circuits, in-flight calls, pool connections, CPU/heap, queue backlogs.
- **Capacity:** ALB healthy targets, ACK Ready replicas, Pending Pods, CPU throttling, HPA desired/current replicas.
- **User experience:** percentage of pages loading core details, percentage of degraded responses, stale-read counts.

**Illustrative** thresholds requiring calibration against real telemetry:

~~~yaml
# Conceptual policy; NOT directly importable into MSE/ARMS.
service: shop-api
evaluateWindowSeconds: 60
minimumSamples: 100
enter:
  L1:
    recommendationErrorRate: 0.20
    recommendationP95Ms: 400
  L2:
    coreP95Ms: 700
    inflightUtilization: 0.85
  L3:
    coreErrorRate: 0.03
    orderDbPoolUtilization: 0.95
exit:
  healthyWindows: 5
  resumeFeaturePercentPerStep: 10
manualOverride:
  owner: oncall-sre
  expiresAfterMinutes: 30
~~~

Design **AND/OR** combinations explicitly. For instance, L1 triggers when either error rate or p95 breaches threshold with sufficient samples. Avoid triggering degradation on a single isolated error or during near-zero traffic.

### 4.3. Hysteresis and Cool-Down

Toggling modes on one single threshold causes rapid oscillation: high load → degrade → load drops → re-enable everything → load spikes again. **Hysteresis** uses stricter exit thresholds than entry thresholds; **cool-down** enforces multiple consecutive healthy windows and staged restoration.

For example: enter L1 when recommendation error rate exceeds 20% over 60 seconds with sufficient samples; exit only after staying under 5% for 5 continuous minutes with healthy downstream latency. Ramp feature traffic back at 10%, 25%, 50%, then 100% while SLIs hold.

## 5. Core Techniques for Safe Degradation

### 5.1. Timeouts and Deadline Budgets

Never wait indefinitely on a dependency. An HTTP request with an 800 ms deadline budgets auth, DB, downstream calls, and serialization while reserving network margin:

| Step | Illustrative budget |
| --- | ---: |
| Authentication, authorization | 80 ms |
| Fetch order data from RDS | 200 ms |
| Recommendation (optional) | 150 ms |
| Processing, serialization, network, buffer | 170 ms |
| **Reserve** | 200 ms |
| **Total** | **800 ms** |

Numbers are illustrative. If recommendations hit 150 ms, **stop waiting on the optional call and return core data**; never retry in ways that blow past 800 ms. Distinguish **connect timeout**, **read/response timeout**, **pool acquire timeout**, and **end-to-end deadline**.

**Note:** timing out a `CompletableFuture` on a caller thread does not automatically abort underlying I/O. Set timeouts directly on HTTP/RPC clients, bound concurrent calls, and track dangling sockets.

### 5.2. Retries Strictly for Transient Faults and Safe Operations

Retries recover brief timeouts, transient network blips, or 503s from restarting dependencies. Yet thousands of clients retrying in lockstep worsen overload.

- Bound **attempt counts and total deadline**; use exponential backoff with **jitter**.
- Retry only explicitly classified transient faults. Never blindly retry 400/401/403 or validation errors.
- For writes, enforce **idempotency keys**, request IDs, transaction statuses, and reconciliation; never retry if commit outcome is unknown.
- Avoid stacked retries across layers (client → gateway → service → DB) that multiply calls exponentially.
- Stop retrying when a circuit is open or the deadline has passed.

Example: client retries up to 2 times while gateway and services add zero retries. Two layers each retrying 3 times can emit 9 calls for one user request.

### 5.3. Circuit Breakers and Fallbacks

Circuit breakers shield struggling downstreams:

1. **Closed:** forwards normally while tracking error/slow ratios and call volume.
2. **Open:** halts calls to the failing dependency once thresholds trip, switching to an approved fallback.
3. **Half-open:** admits a tiny probe batch; consecutive successes close the circuit, renewed errors re-open it.

Suppose recommendations slow down with error ratio >30% over enough samples: open the recommendation circuit while product pages continue serving from RDS/OSS. Probe gradually as recommendations recover. **Apply fallbacks only to degradable dependencies.** Never return "payment succeeded" when the payment provider's circuit is open.

### 5.4. Bulkheads and Concurrency Isolation

No single dependency should exhaust the app's threads or connections. **Bulkheads** partition concurrency quotas across endpoints or downstreams:

| Group | Illustrative limit | Behavior when full |
| --- | ---: | --- |
| P0/P1 order create/read | 80 in-flight requests | Cap per SLO; return controlled 503 on overflow |
| P2 recommendations | 12 in-flight requests | Drop recommendations and record fallback metric |
| P3 report exports | 4 workers | Bounded queue or defer |

Limits are illustrative and depend on measured capacity. **MSE isolation rules** cap concurrent threads per interface/downstream, while applications can enforce separate semaphores or thread pools. Limits set too high fail to protect core flows; limits set too low shed healthy requests unnecessarily.

### 5.5. Load Shedding and Admission Control

Under saturation, **early rejection** beats queuing requests until everything times out:

- **429 Too Many Requests:** client/tenant/token breached published quotas or rate limits; attach a sensible `Retry-After` when useful.
- **503 Service Unavailable:** service temporarily overloaded or mandatory dependency down; supply `Retry-After` if recovery timing is known.
- **202 Accepted:** valid only once work is **durably persisted** for async processing with status lookup, deduplication, and error handling—never return 202 for best-effort unpersisted events.

Enforce **tenant fairness** and endpoint tiers so a flood hitting P3 never starves P0 quotas. Gateway/WAF rate limits shed external excess, while the app itself must still guard local concurrency and pools.

### 5.6. Caching and Stale-While-Revalidate

Caches cut downstream calls, provided **TTLs and staleness tolerances match data sensitivity**:

| Data | Stale usable? | Condition |
| --- | --- | --- |
| Product images, versioned CSS/JS | **Yes** | CDN/OSS, versioned invalidation, avoid leaking private data |
| Product descriptions | **Bounded** | Show last-updated timestamp where appropriate |
| Recommendations/related items | **Yes** | Must not alter price, stock, or permissions |
| Checkout-critical prices/stock | **Carefully** | Re-validate against authoritative source right before committing |
| Balances, payment status, permissions | **Typically no** | Never rely on stale caches for financial or auth decisions |

**Alibaba Cloud CDN offers Serve Stale Content** during origin failures, yet docs explicitly scope it to **cached static content**, **not dynamic content**. Never rely on it to serve dynamic carts or personal profiles during backend outages. On mass cache misses, apply request coalescing, TTL jitter, and bounded RDS queries to prevent **cache stampedes**.

### 5.7. Queues and Compensating Background Processing

When email or analytics lag, decouple via Message Queue, EventBridge, or a verified outbox. Distinguish:

- **Best-effort telemetry:** secondary logs/metrics may sample or drop per policy if primary audit trails remain intact.
- **Business-critical events:** events tied to committed orders must be **durably written and replayable**, e.g. via transactional outbox—never casually drop shipping or payment events.
- **P3 workers:** throttle concurrency or pause temporarily while monitoring backlogs, TTLs, DLQs, delays, and accrued costs.

Never treat queues as infinitely elastic: queues carry retention caps, capacity limits, quotas, and post-recovery latency spikes.

## 6. Mapping Techniques to Alibaba Cloud Services

| Layer | Service / feature | Role in graceful degradation | Limitations to remember |
| --- | --- | --- | --- |
| **Edge / ingress** | WAF, ALB health checks, supported rate limiting | Block abusive traffic; route away from bad backends | ALB health checks don't replace business SLOs and can **fail open** |
| **Traffic governance** | **MSE Microservices Governance** | Throttling, concurrency isolation, circuit breaking, routing, system protection | Must enable governance, check edition/region, configure per interface |
| **Application** | Spring Boot, client timeouts, feature flags, resilience libs | Shed P2 features, bound retries, valid caching, clear statuses | Must never bypass authorization or transactions |
| **Compute** | ACK HPA, cluster autoscaling, ECS Auto Scaling | Expand replicas/capacity as load rises | Scaling has lag; HPA needs node headroom and working metrics |
| **Data/cache** | RDS, ApsaraDB for Redis, OSS | Cache valid reads, reduce DB load, serve static fallbacks | Caches and DBs have throughput caps; stale data breaks invariants |
| **Static content** | CDN Serve Stale Content | Serve cached assets when origin fails | Applies to **static resources**, not dynamic content |
| **Event/async** | Message Queue, EventBridge | Defer P3 work, replay/compensate per policy | Monitor backlogs, DLQs, idempotency, TTLs, and quotas |
| **Observability** | ARMS Application Monitoring, CloudMonitor, SLS | Separate P0/P1/P2 metrics, trace downstream faults, alert | Service-wide averages hide broken core paths |

### 6.1. ALB Health Checks Have a Fail-Open Exception

ALB tracks backend health and stops routing new traffic to unhealthy targets **while healthy targets remain**. Per ALB documentation updated November 2026, if **every server in a server group fails health checks**, ALB may continue distributing traffic across all servers via its balancing algorithm (**fail-open**).

Two rules follow:

1. Never treat health checks as a **guaranteed kill switch** under all failure conditions.
2. Applications must enforce admission control, timeouts, resource protection, and controlled rejections when all backends saturate together.

Distinguish **liveness** (is the process alive?) from **readiness** (can it serve designed core traffic?). Never tie readiness to P2 dependencies—broken recommendations must not pull Order API Pods out of rotation.

### 6.2. MSE for Service-to-Service Resilience

MSE provides three primary rule families:

- **Throttling / flow control:** caps QPS to shield endpoints from spikes.
- **Isolation:** bounds threads/concurrency per interface or downstream so slow calls don't exhaust shared pools.
- **Circuit breaking:** monitors slow/error ratios with minimum call counts, trips open on breach, and probes after cooldown.

Conceptual configuration example (**not an MSE import command**):

~~~yaml
application: shop-api
resource: recommendation-service/suggest
mode: circuit-breaking
minimumRequestCount: 30
statWindowSeconds: 60
slowCallThresholdMs: 350
slowCallRatio: 0.5
openDurationSeconds: 20
recoveryProbeRequests: 5
fallback: omit-recommendations
~~~

YAML fields here are a **mental model**; configure exact fields in the MSE console/API, as names and values vary by edition. Observe baselines and canary rollouts before enabling rules globally so low traffic or one noisy tenant doesn't trip breakers prematurely.

### 6.3. ACK HPA Does Not Replace Load Shedding

HPA scales Pods when CPU, memory, or custom metrics climb. Yet if nodes run short, new Pods sit `Pending` while node autoscaling provisions capacity—taking time and bounded by quotas. During that window:

- Keep **minReplicas** for P0/P1 sized to survive a node/zone loss where feasible.
- Isolate pools or namespaces/resource quotas for P2/P3 so background tasks don't starve core CPU/memory.
- Ensure fast Pod startup/readiness and node capacity so HPA scale-outs actually serve traffic.
- Enforce load shedding at exhaustion rather than expecting HPA to absorb instant spikes.

## 7. Spring Boot Example: Dropping Recommendations While Preserving Accurate Order Data

### 7.1. API Design

`GET /api/orders/{id}` enforces authentication and order ownership. Core order fields come from RDS while recommendations are optional enrichment. When recommendations fail, return accurate order data alongside explicit **degradation metadata**:

~~~json
{
  "order": {
    "id": "ord-001",
    "status": "PAID",
    "totalAmount": 420000,
    "currency": "VND"
  },
  "recommendations": [],
  "degradation": {
    "active": true,
    "omittedFeatures": ["recommendations"],
    "message": "Product recommendations are temporarily unavailable"
  }
}
~~~

If reading the order fails due to RDS errors or authorization, **never fabricate data or return the JSON above**; surface core errors with accurate HTTP statuses and business rules.

### 7.2. Illustrative Code Separating Core From Optional Paths

This Java/Spring Boot example is an **architectural sketch**; interfaces such as `OrderReader`, `RecommendationClient`, `DegradationPolicy`, and `CurrentUser` are project-defined. `RecommendationClient` must enforce HTTP client timeouts, concurrency limits, and circuit breaking at the outbound layer.

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderViewController {
    private final OrderReader orders;
    private final RecommendationClient recommendations;
    private final DegradationPolicy policy;

    public OrderViewController(
            OrderReader orders,
            RecommendationClient recommendations,
            DegradationPolicy policy) {
        this.orders = orders;
        this.recommendations = recommendations;
        this.policy = policy;
    }

    @GetMapping("/{id}")
    public OrderView getOrder(
            @PathVariable String id,
            @AuthenticationPrincipal CurrentUser user) {

        // Core: always verify both order ID and authenticated tenant.
        // If DB fails or user lacks access, propagate the error cleanly.
        OrderDto order = orders.findOwnedBy(id, user.tenantId());

        if (policy.skipRecommendations()) {
            return OrderView.withoutRecommendations(order);
        }

        try {
            // Client must enforce deadlines, network timeouts, and concurrency caps.
            List<String> items = recommendations.findFor(user.userId());
            return OrderView.complete(order, items);
        } catch (RecommendationUnavailableException ex) {
            // Catch only classified failures on the optional dependency.
            policy.recordFallback("recommendations", ex);
            return OrderView.withoutRecommendations(order);
        }
    }
}
~~~

Key design rules:

- Never catch generic `Exception` and return HTTP 200 everywhere; authorization, RDS, validation, and decryption errors **must never turn into fake success fallbacks**.
- `RecommendationUnavailableException` should represent classified downstream timeouts, open circuits, bulkhead rejections, or 5xx errors—never mask programming bugs.
- `withoutRecommendations` sets `degradation.active=true` and lists omitted features so callers don't mistake missing recommendations for a complete result.
- Enforce timeouts and bulkheads at the HTTP/RPC client, not just via controller `try/catch`.
- Never leak access tokens, payment details, or sensitive infrastructure causes in JSON responses.

### 7.3. When Core Transaction Processing Fails

For `POST /api/orders`, if durable persistence in RDS cannot be confirmed or transaction outcome is uncertain, **never return `"PAID"` or `"ORDER_CREATED"`**. Return a safe status instead:

~~~json
{
  "code": "ORDER_TEMPORARILY_UNAVAILABLE",
  "message": "We could not confirm your order yet. Please check order status before retrying.",
  "retryable": true,
  "requestId": "req-example-123"
}
~~~

Pick the HTTP status per cause and API contract—typically **503** when temporarily unable to serve. When a commit may have succeeded behind a lost response, require **idempotency keys + status lookup APIs + reconciliation** rather than encouraging blind duplicate retries. Here, the valid fallback is **reporting uncertainty**, never inventing a fake order.

## 8. Protecting Transactions, Data, and Permissions During Degradation

### 8.1. Non-Negotiable Boundaries

**Authentication/authorization:** never skip token/tenant checks just because an identity provider or permission cache is down. Support offline verification only when explicitly engineered (signatures, token lifetimes, key rotation, revocation policies, and permission scoping).

**Payments and orders:** a gateway timeout never proves a charge failed; query status and reconcile. Unprotected retries create duplicate transactions.

**Inventory and pricing:** cached catalogs work for browsing, yet order confirmation must validate pricing and stock per business rules. Pause checkout if authoritative data is unreachable.

**Sensitive data:** fallback caches must never serve another user's data or stale items violating retention rules. Include tenant/namespace scopes in cache keys for private data, and never cache personal data in shared CDNs.

**Auditing:** legally or policy-mandated audit events must never be casually dropped; if the audit sink stalls, buffer durably or fail closed on privileged operations.

### 8.2. HTTP Responses and Application Contracts

| Status | When to use | What to avoid |
| --- | --- | --- |
| **200 OK + degradation metadata** | Core flow succeeded; P2 omitted per contract | Hiding P0/P1 failures or mislabeling stale data as real-time |
| **202 Accepted** | Work durably persisted with a status-tracking API | Returning 202 before writing to a queue/outbox |
| **429 Too Many Requests** | Quota/rate limit reached | Absurd `Retry-After` causing synchronized retry waves |
| **503 Service Unavailable** | System/core temporarily unavailable | Returning 200 with fake "success" payloads |
| **403/401** | Insufficient permissions or unauthenticated | Falling back to skip auth just to boost availability |

Never misuse **206 Partial Content** to signal a JSON response "missing one field"; 206 carries specific **HTTP range request** semantics. Define a clean degraded-response schema aligned to your protocol.

## 9. Observing Quality Under Degraded Modes

### 9.1. SLIs/SLOs Must Track Core Flows

Suppose the target is **99.9% of order-view requests completing accurately** with p95 latency under 500 ms over an agreed window. When recommendations fail while the API returns accurate orders, core order reads keep meeting their SLO. Conversely, if the API returns HTTP 200 with fake orders, **HTTP 200 rates stay high** while business SLOs collapse.

Track separate SLIs:

| SLI | Meaning | Observation source |
| --- | --- | --- |
| `core_order_read_success_ratio` | Valid orders returned with proper auth and accurate state | Business events + API logs |
| `checkout_commit_success_ratio` | Transactions committed and confirmed with zero duplicates | RDS/transaction logs + app |
| `optional_recommendation_fallback_ratio` | Share of responses omitting recommendations | Custom metrics/trace tags |
| `degradation_mode_duration_seconds` | Time spent in L1/L2/L3 | Mode controller metrics |
| `shed_requests_by_priority` | Requests shed across P0–P3 | Gateway/application counters |
| `downstream_timeout_ratio` | Timeout rate per dependency | ARMS traces, HTTP client metrics |
| `queue_lag_seconds` | Business backlog delay | Message Queue metrics + workers |
| `cache_stale_age_seconds` | Maximum age of served fallback data | Cache metadata + app metrics |

**Custom** metric names above are implementation suggestions, **not built-in Alibaba Cloud metric names**.

### 9.2. Leveraging ARMS, CloudMonitor, and SLS

- **ARMS Application Monitoring:** inspect app topology, dependencies, error rates, response times, slow traces, and business traces where supported by edition/region; separate checkout flows from P2 traffic.
- **CloudMonitor:** monitor ECS/ACK/RDS/network resources, instance events, alarms, and emerging capacity exhaustion.
- **SLS:** capture structured logs with `traceId`, `requestId`, `degradationMode`, `fallbackReason`, `dependencyName`, and timestamps—scrubbing tokens, secrets, and PII.
- **MSE metrics/rule events:** track triggered throttling/circuit-breaking rules, rejected call counts, and downstream health.

Alert not only on P0 failures, but also on **prolonged fallback ratios**. An app stuck in L2 for three days still logs plenty of HTTP 200s while user experience suffers badly; assign an owner and recovery deadline.

### 9.3. Dashboard Example

~~~text
Shop API - Region ap-southeast-1 - hypothetical
-------------------------------------------------------
Checkout commit success      99.96%  (target 99.95%)
Order read p95               310 ms  (target < 500ms)
Recommendation fallback      78.0%   (currently failing)
API degraded mode            L1      (13 minutes)
ALB healthy targets          6 / 6
RDS connection utilization   48%
Queue event lag              42 s
-------------------------------------------------------
Assessment: core healthy, P2 recommendations degraded.
Action: continue protecting core and remediate P2 dependency.
~~~

Numbers above are purely **illustrative**, not real Alibaba Cloud telemetry. Dashboards must slice by account/region, service, endpoint, tenant tier (where applicable), and time window so aggregate numbers don't hide an impacted customer cohort.

## 10. Entering and Exiting Degraded Mode Safely

### 10.1. Phased Operational Runbook

1. **Detect:** alerts fire or SRE spots error/latency/in-flight/queue breaches; confirm it isn't a telemetry collection outage.
2. **Locate:** trace requests via ARMS and logs to distinguish a P2 fault from P0/P1 RDS/payment/auth breakage.
3. **Activate appropriate tier:** L1 drops optional features; L2 pauses background tasks and caps P2 concurrency; L3 shields P0 via admission control if capacity is truly exhausted.
4. **Communicate:** log incident/change ID, active mode, user impact, owner, start time, and recovery path; keep customer messaging honest.
5. **Monitor:** watch core SLIs, shed counts, cache stale age, queue backlogs, DB health, and circuit breaker states.
6. **Controlled recovery:** once downstream stabilizes across consecutive windows, close circuits via probes and ramp features 10% → 25% → 50% → 100% backed by evidence.
7. **Post-check:** confirm backlogs drained, zero missing/duplicate transactions, caches refreshed, and mode returned to Normal.

### 10.2. Feature Flag Governance and Manual Overrides

If `DegradationPolicy` uses feature flags, every flag needs an **owner, scope (account/region/service/tenant), rationale, start time, auto-expiring TTL, exit criteria, and audit trail**. Restrict production toggle permissions via least privilege. Never hold flag state solely in one Pod's local memory across multi-replica deployments; synchronize distributed state or bound divergence intentionally.

Avoid dueling controllers: define **clear precedence** between an automated MSE circuit breaker and an operator-toggled manual flag (e.g., an approved emergency flag forcing P2 off overrides within its TTL).

### 10.3. Returning From Degraded to Normal Carries Its Own Risks

Recovery can trigger a **thundering herd** as thousands of recommendation calls or backlog workers fire simultaneously. Enforce:

- Rate limits on reopen, bulkheads, and cache warming.
- Batched queue replay with idempotency and DLQ checks.
- Capacity monitoring before raising traffic percentages.
- Hysteresis and stabilization windows—never re-enable features after a single successful probe.

## 11. Failure Injection and Load Testing

Graceful degradation must be **verified before production**. Test in authorized environments under formal test controls; never inject faults with unbounded blast radius.

| Scenario | Safe simulation method | Expected outcome |
| --- | --- | --- |
| 2-second recommendation latency | Staging test double/proxy adds delay | API returns core data within deadline; recommendations omitted; circuit opens on threshold |
| Recommendations return 5xx | Stub dependency injects proportional 5xx | Fallback metrics rise; core 5xx stays flat |
| Redis unavailable | Controlled test-cache disablement | Falls back to RDS with bounded concurrency; zero stampede |
| Orders RDS unavailable | Staging test DB/proxy | Checkout returns 503/unconfirmed; zero fake orders written |
| Slow P3 workers | Throttle test consumer | Queue backlog measured; zero P0 thread starvation |
| 3× traffic surge | Quota-bounded load test with ramp-up and stop triggers | HPA/bulkheads/load shedding coordinate; core SLIs hold |
| All ALB backends unhealthy | Isolated staging traffic | Verify ALB fail-open behavior and app admission control |
| MSE circuit transitions half-open | Gradual dependency recovery test | Bounded probes without traffic flood |
| Feature flag TTL expires | Test in staging | Reverts to approved state or alerts/escalates to owner |

### 11.1. Acceptance Criteria Set

Example pre-defined test criteria:

~~~text
Scenario: recommendations 100% failing for 5 minutes
Load: 150 RPS on GET /api/orders/{id} (staging)
Pass criteria:
  - Zero wrong-tenant, wrong-price, or wrong-status order responses.
  - Core order reads meet target success ratio on valid requests.
  - p95 response <= approved deadline.
  - >= 95% of requests after circuit opens skip calling recommendations.
  - Fallback logs include traceId, reason, mode, with zero PII.
  - When downstream recovers, bounded reopening avoids traffic spikes.
Abort conditions:
  - RDS pool > 85%, continuous core error climb, or staging impacts unrelated services.
~~~

Thresholds are **exercise assumptions**; calibrate against real SLOs and capacity. Evaluate **entry transition**, **steady degraded impact**, and **recovery phase** separately.

## 12. Practice Exercise: Designing Checkout Prioritization on Alibaba Cloud

**Scenario:** a Spring Boot app on ACK runs 4 Pods behind ALB, backed by RDS MySQL, ApsaraDB for Redis, OSS/CDN, a recommendation service, and a Message Queue for email and analytics. During a sale, recommendation latency jumps to 2 seconds; Redis then disconnects while traffic surges 2.5×. Goal: **zero erroneous orders or wrong payments**, keeping checkout within SLO while core capacity holds.

### Task 1 — Classify Features

List at least **8 features/flows** and assign P0–P3. For each, note assets, dependencies, SLO, and whether stale cache, fallback, queueing, or fail-closed applies. Explain why recommendations can be dropped while payment confirmation cannot be faked.

### Task 2 — Map Dependencies and Blast Radius

Diagram **ALB → ACK API → RDS / Redis / recommendation / MQ / OSS**. Label strong vs. weak dependencies and shared resource pools: thread pools, DB connections, CPU/memory, node capacity, network egress. Explain what happens if all 4 Pods block for 2 seconds waiting on recommendations.

### Task 3 — Author the Degradation Policy

Propose L0–L3 with **triggers, actions, hysteresis, override TTLs, owners, and exit criteria**:

| Mode | Illustrative condition | Action |
| --- | --- | --- |
| L0 | Core and P2 SLIs normal | All features enabled |
| L1 | Recommendations erroring/slow over threshold for 60 s | Omit recommendations; use static images/valid caches |
| L2 | Redis down and core load nearing saturation | Pause P3, cap P2, prevent RDS stampedes |
| L3 | RDS pool or core latency breaches threshold | Admission control; valid 429/503s, protect data integrity |

### Task 4 — Design Controls and Configurations

Specify measures across:

- **Application:** per-dependency timeouts, retry budgets, circuit breakers, fallback types, HTTP contracts.
- **MSE:** throttling/isolation/circuit rules per interface, edition limits, and metric sources.
- **ACK:** min replicas, HPA metrics, node autoscaling, resource requests/limits, readiness.
- **ALB/CDN:** health checks, fail-open limits, TTL-bounded static serve-stale.
- **ARMS/CloudMonitor/SLS:** core-flow metrics/traces, degradation ratios, and alerts.

### Task 5 — Test and Measure

Write 5–8 staging failure-injection scenarios; record baselines, trigger timings, fallback ratios, core success rate/p95, queue lag, shed request counts, and time to return to Normal. Include **RDS failure** to confirm zero fake transactions succeed.

### Task 6 — Runbook and Handoff

Deliver a change/incident playbook specifying on-call roles, mode toggles, TTL bounds, escalation thresholds, user messaging, reopening steps, and duplicate-event prevention checklists, paired with test results and residual risks.

**Required learning deliverables**:

| Illustrative artifact | Contents |
| --- | --- |
| `feature-priority.md` | P0–P3 matrix and fail-open/fail-closed boundaries |
| `dependency-map.md` | DFD, strong/weak dependencies, blast radius |
| `degradation-policy.md` | Triggers, modes, thresholds, owners, hysteresis, auditing |
| `failure-test-plan.md` | Scenarios, baselines, stop conditions, evidence |
| `recovery-runbook.md` | Traffic restoration, backlog draining, data and SLO checks |

These filenames are **illustrative lab deliverables**; you do not need to create them while authoring this Markdown lesson.

## 13. Common Pitfalls

| Pitfall | Impact | How to avoid |
| --- | --- | --- |
| Returning HTTP 200 on every error to inflate availability | Fake green SLOs, corrupted data, financial loss | Measure business SLIs; fall back only on weak dependencies |
| Missing HTTP client timeouts | Threads stay pinned; upstream runs past controller timeout | End-to-end and per-client timeouts plus bulkheads |
| Unbounded retries in gateways and services | Retry storms multiply load | Retry budgets, backoff+jitter, idempotency |
| Wrapping everything in circuit breakers with fake fallbacks | Breaks transactions and authorization | Separate strong from weak dependencies |
| Caching everything when RDS fails | Stale prices, stock, permissions, or orders | Data-specific TTLs; check authoritative source where required |
| Tying readiness to P2 dependencies | Drops all backends whenever recommendations break | Readiness reflects core serving capability only |
| Assuming ALB always blocks all unhealthy backends | Surprised by fail-open behavior | App-level admission control and all-unhealthy tests |
| Expecting HPA to absorb instant spikes | Pods Pending / slow node scaling crashes core | Reserve warm capacity and shed excess load |
| Dropping all background events when queues fail | Lost transactions / broken audits | Distinguish best-effort telemetry from business-critical events |
| Snapping features back to 100% on one clean probe | Thundering herds trip circuits back open | Hysteresis and progressive recovery |
| Watching only CPU and HTTP 200s | Misses P0 business bugs and prolonged degradation | Track business SLIs and fallback ratios |
| Unowned flags/rules | Stuck indefinitely in degraded mode | Enforce owners, TTLs, change IDs, audits, runbooks |

## 14. Self-Check Questions

1. Why can a system returning 99.99% HTTP 200s still violate its business SLO?
2. If recommendations stall for 2 seconds with 200 concurrent API requests, how can a P2 fault take down order reads?
3. Distinguish **fail-closed**, **load shedding**, and **circuit breaking** when a payment provider fails.
4. Why distinguish 429 from 503, and why is 202 valid only after durable acceptance?
5. What can ALB do when **all backends fail health checks simultaneously**, and what app-layer protection is needed?
6. When Redis fails, why can sending every Pod straight to RDS worsen the incident?
7. Does CDN Serve Stale Content fit dynamic carts and payment statuses? Why or why not?
8. HPA raises `desiredReplicas` yet Pods remain Pending—what should you inspect?
9. After recommendations recover, why reopen by percentages with cool-down windows?
10. When an order-placement request loses DB connectivity before responding, how do you prevent duplicate writes on user retry?

## 15. Official References

Use these Alibaba Cloud sources to verify service behavior, editions, and regional support before applying:

1. [MSE — Traffic protection (throttling, isolation, circuit breaking)](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-protection/).
2. [MSE — Configure circuit breaking rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-circuit-breaking-rules-1).
3. [MSE — Configure isolation rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-isolation-rules-1).
4. [MSE — Traffic governance overview](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-governance/).
5. [ALB — Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check).
6. [ALB — Troubleshoot backend health check failures](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors).
7. [ACK — Horizontal Pod Autoscaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/horizontal-pod-autoscaling).
8. [ACK — Workload and node autoscaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/).
9. [CDN — Serve stale content when origin is unavailable](https://www.alibabacloud.com/help/en/cdn/user-guide/serve-stale-content).
10. [ARMS — Application Monitoring overview](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/).
11. [ARMS — Application Monitoring alert rules](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/create-and-manage-alert-rules-in-application-monitoring-new/).
12. [ARMS — Trace Explorer](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/trace-explorer).
13. [ARMS — Business traces](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/business-traces-list).

**Expected takeaway:** graceful degradation does not mean "keep running at all costs." A reliable design proves **what must always stay right → what can shed → which dependencies and resources need isolation → entry/exit rules → transparent responses → business-aligned metrics → verified testing and recovery**. During partial outages on Alibaba Cloud, the system protects core workflows safely and never corrupts data for the sake of appearing available.
