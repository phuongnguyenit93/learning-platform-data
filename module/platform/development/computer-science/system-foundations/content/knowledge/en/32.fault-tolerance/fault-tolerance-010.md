# Graceful Degradation, Load Shedding, and Work Prioritization Under Overload

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners connect operating systems, networking, performance, and distributed systems to explain how systems preserve reliability when a component fails or demand exceeds capacity. Within the **Fault Tolerance** chapter, this lesson presents how a service continues delivering essential functionality under heavy load through three groups of techniques: graceful degradation, load shedding, and work prioritization.

A service may run smoothly at low load yet destabilize once demand surpasses processing capacity. Queues build up, wait times stretch, timeouts occur, and clients resend requests. Those retries push load even higher, overloading dependent services as well. If the system keeps accepting every request, it risks losing the ability to serve even high-value operations.

The goal of overload management is keeping the system in a controllable state: protecting vital resources, completing high-value work, rejecting requests that cannot finish on time early, and recovering cleanly once load subsides.

## 1. How does overload happen?

Every system has finite capacity. CPU, memory, network bandwidth, database connections, thread counts, queue capacity, and dependent service limits can all become bottlenecks.

**Overload** occurs when demand for a resource or processing capacity exceeds what a component can serve over a period. Overload can arise from:

- Sudden spikes in users or requests.
- Campaigns, events, or releases generating heavy traffic.
- A client sending requests too rapidly or generating skewed load.
- A slow dependent service tying up connections and threads longer.
- Queries or jobs consuming more CPU, memory, or I/O than anticipated.
- Synchronized retries after timeouts or network glitches.
- A failed deployment zone shifting traffic onto remaining instances.

### Queuing makes latency climb rapidly

When arrival rates approach or exceed processing rates, work accumulates in queues. If mean arrival rate is \(\lambda\) requests/second and mean service rate is \(\mu\) requests/second, a simple model stays stable only when \(\lambda < \mu\).

In an idealized M/M/1 queuing model, average time in the system takes the form:

\[
W = \frac{1}{\mu - \lambda}
\]

This formula does not fully capture every real system, yet it illustrates a vital property: as \(\lambda\) approaches \(\mu\), wait times soar rapidly. When arrivals persistently exceed serving capacity, queues grow and can exhaust memory or connections.

For example, a service averages 900 requests per second. As load climbs from 500 to 800 requests/second, spare headroom shrinks dramatically. If load hits 1,000 requests/second, queues grow unless limits or rejection kick in.

Overload often forms an amplifying feedback loop:

1. Requests arrive faster than processing capacity.
2. Queues and response times rise.
3. Clients time out and resend requests.
4. Retries push traffic higher.
5. Dependent services slow down or fail.
6. Even more requests remain in flight, degrading the whole system.

Consequently, merely raising retry counts or extending timeouts fails to address the cause of overload. The system must regulate incoming work.

## 2. Graceful degradation to sustain critical features

**Graceful degradation** is the practice of proactively disabling, simplifying, or substituting less critical features when resources become scarce so core functionality keeps operating.

For example, an e-commerce application might provide:

- Viewing product details and prices.
- Placing orders and processing payments.
- Personalized product recommendations.
- Displaying reviews and statistics.
- Generating thumbnails or analytics payloads.

When the recommendation service is overloaded, the system can temporarily omit recommendations and display cached popular lists. When analytics slows down, the app still allows placing orders and records events into a durable queue for later processing. Core purchasing flows stay protected.

### Classifying features by criticality

Before overload hits, developers must decide which features are vital and which can be deferred or substituted.

| Feature tier | Behavior under overload | Example |
|---|---|---|
| Core, requiring correctness | Maintain protected serving capacity; reject clearly if unsafe to process | Payment confirmation, balance updates, order creation |
| Important, tolerates approximate data | Use cache, nearest snapshot, or trimmed output with explicit limits | Statistics counts, view counts, display statuses |
| Deferrable | Route into bounded queues for later processing | Sending emails, generating reports, event analytics |
| Optional or resource-heavy | Temporarily disable or lower quality | Personalized recommendations, high-res images, advanced search |

Classification must reflect business impact and consistency requirements. Not every feature tolerates stale data. Product prices might allow brief caching per policy, whereas an account balance checked for payment authorization must never be replaced arbitrarily with stale values.

### Ways to degrade gracefully

**Use caches or last-known data.** When a dependency fails to respond in time, the system can serve previously cached results if business logic permits. Define maximum freshness bounds, display staleness indicators when needed, and avoid caches for decisions demanding strong consistency.

**Disable optional features.** Feature flags or operational modes can turn off expensive steps like personalization, live analytics, or auxiliary queries. Toggling off needs bounds and visibility so teams do not forget to re-enable features post-incident.

**Return trimmed responses.** An API can return core fields first while supplementary data loads later. Interfaces should indicate missing sections clearly rather than letting users mistake missing data for zero values.

**Offload to background processing.** Tasks not needing immediate results can be written to durable queues for deferred processing. Queues still require capacity bounds, retention deadlines, and eviction rules; otherwise they merely shift overload from CPU to memory or disk.

**Reduce quality based on load.** For example, serve smaller images, skip complex ranking queries, or return fewer search results. Set minimum quality floors so outputs remain useful and contract-compliant.

Graceful degradation must be engineered ahead of time. Improvising feature shutdowns mid-incident leaves operators unsure what is safe to disable or what side effects changes might trigger.

## 3. Load shedding to protect the system

**Load shedding** actively drops a portion of requests or jobs before they consume substantial resources. Rather than letting every request travel deep into the system and fail together, the service rejects excess requests early.

Load shedding can happen at multiple layers:

- Ingress or load balancers capping traffic before forwarding to services.
- API gateways rate-limiting by client, user, or tenant.
- Applications capping concurrent in-flight requests.
- Workers refusing to pull more jobs when internal queues fill up.
- Dependent services rejecting new requests once connection or capacity caps are reached.

### Admission control: deciding before accepting work

**Admission control** determines which requests are permitted to enter a resource or processing stage. Decisions may inspect:

- Active concurrent request count.
- Queue depth and queue age.
- CPU, memory, or connection utilization.
- Remaining request deadline.
- Quotas per client, tenant, or feature group.
- Priority and likelihood of completion.

A simple rule caps active requests. If a service has at most 200 processing slots, once all 200 are busy, new requests fail fast or enter a small bounded queue. The system does not create unbounded queues to disguise insufficient capacity.

### Queues must be bounded

Queues smooth short bursts, yet overly long queues drive latency up until work becomes worthless. For instance, a search request with a 500 ms deadline waiting 3 seconds in a queue is already failed even if eventually processed.

A queue should enforce bounds:

- **Item count limit:** prevents unbounded memory growth.
- **Total byte limit:** important when task sizes vary.
- **Wait-time limit:** drops expired jobs past their deadlines or no longer useful.
- **Per-tenant or per-feature limits:** stops one load source from starving everyone else.
- **Full-queue policy:** reject, replace stale jobs, or drop lower-priority items per explicit rules.

Not every task can be dropped arbitrarily. If an event represents mandatory business data, persist it durably or return an error so the sender can recover. Silent drops create hard-to-detect data loss.

### How do rate limiting and load shedding differ?

The two mechanisms are related yet address distinct goals:

| Mechanism | Primary goal | Example |
|---|---|---|
| Rate limiting | Keep a source's request rate within defined quotas | Each API key may send at most 100 requests/second |
| Load shedding | Protect the system when actual serving capacity is insufficient | Reject new requests when queues or active slots exceed thresholds |
| Admission control | Decide whether a request enters a processing stage | Admit queries only if sufficient deadline and slots remain |
| Backpressure | Signal upstream sources to slow down when busy | Consumer asks producer to throttle or pause |

Rate limits can apply even when the system is idle for fairness or cost control. Load shedding responds dynamically to live capacity. Systems often combine both.

### Rejection responses must be clear

For HTTP APIs, two status codes are common:

- **429 Too Many Requests:** typically returned when clients exceed rate limits or quotas.
- **503 Service Unavailable:** typically returned when the service is temporarily unable to accept or process additional load.

Responses may include a **Retry-After** header suggesting when to try again. Even so, clients must bound retries, apply backoff, and honor deadlines. Never return 200 with an empty payload when a request was not actually processed, as clients may mistake it for success.

For RPCs, use appropriate protocol status codes and clearly indicate whether errors are retryable. Rejection paths must stay lightweight—avoid expensive database queries or synchronous logging while under overload.

## 4. Work prioritization under constrained capacity

When all requests cannot be served, the system must decide which work runs first. **Work prioritization** allocates capacity according to business value, urgency, deadlines, or service commitments.

For example, in a ticketing system:

- Confirming pending transactions may outrank loading leaderboards.
- Cancellation requests may take precedence over analytics tasks.
- Notification dispatch can be delayed by several minutes.
- Advanced search queries can degrade in quality or be temporarily rejected.

### Priority queues

A system can partition work into priority tiers:

| Priority tier | Work category | Behavior under overload |
|---|---|---|
| P0 – critical | Preserving data, finishing in-flight transactions, safety actions | Reserve dedicated headroom with strict limits, shielded from lower-tier traffic |
| P1 – high | Core interactive user requests | Prioritize processing within deadlines |
| P2 – normal | Search, data reads, less urgent business actions | Serve when capacity permits |
| P3 – background / low | Analytics, reporting, personalization, non-urgent alerts | Defer or throttle as load climbs |

Priorities must reflect genuine business impact rather than trusting client self-declarations. If any client can stamp P0 onto its own requests, prioritization breaks down. Servers must assign or validate priority based on identity, permissions, and operation type.

### Avoiding starvation

If high-priority work always runs first, low-priority work may never execute during prolonged high load. This is **starvation**.

Ways to mitigate starvation:

- **Weighted fair scheduling:** allocate capacity shares across tiers—for example, P1 gets at least 60%, P2 25%, and P3 15% whenever all tiers have queued work.
- **Reserved capacity:** dedicate baseline capacity for critical tasks while capping it to avoid wasting idle cycles.
- **Aging:** gradually boost priority of long-waiting tasks, bounded so they do not crowd out genuinely urgent operations.
- **Deadline-aware scheduling:** evaluate remaining time and processing cost so expired jobs do not waste slots.
- **Per-tenant fairness:** cap or share capacity across customers so one large tenant cannot monopolize resources.

No single policy fits every workload. Payment services, telemetry pipelines, and image processors have different prioritization needs. Policies must be documented, measured, and load-tested.

### Priority never excuses skipping correctness

High-priority requests must still obey authentication, authorization, input validation, and transaction invariants. Never skip safety or consistency checks just for speed. When a critical operation cannot execute safely, an explicit rejection beats returning wrong results.

## 5. Backpressure: throttling work from the source

**Backpressure** lets a receiving component signal sending components that it is busy or needs slower send rates. The goal is preventing unbounded buildup at consumers.

For example, a worker processes messages from a queue. As workers and dependencies near capacity, the consumer can shrink its pull batch or pause fetching. The broker buffers work within configured limits, and producers notice consumption slowing down.

Backpressure and load shedding work together:

- Backpressure tells upstream sources to slow down or wait.
- Load shedding drops load exceeding intake capacity.
- Bounded queues absorb short fluctuations.
- Admission control blocks work from stages lacking capacity.

If producers do not support backpressure or cannot slow down, the system needs an explicit rejection policy or durable staging. Never assume all upstream senders cooperate.

### Finite queues and throttling signals

An event-processing pipeline can follow this flow:

~~~mermaid
flowchart LR
    P["Producer"] --> B["Broker / Bounded queue"]
    B --> C["Consumer"]
    C --> W["Worker"]
    W --> D["Dependent service"]
    C -. "slow down / pause fetch" .-> B
    B -. "busy signal / limit" .-> P
    B -->|Full| R["Reject or store per policy"]
~~~

Bounded queues establish an explicit boundary. When full, the system must choose an action: block producers if the protocol supports it, reject requests, spill to quota-bounded durable storage, or drop pre-classified droppable events.

Never inflate queue limits infinitely to avoid immediate errors. Huge queues inflate latency and memory consumption, prolong recovery, and keep expired requests occupying resources.

## 6. Retries, circuit breakers, and cascading effects

When a dependent service slows down, clients may time out and retry. If every layer retries independently, one original request multiplies into many downstream calls. Under overload, this scales traffic exponentially or triggers recurring load waves.

Principles to prevent amplification:

- Bound retries and apply only to recoverable errors.
- Use exponential backoff and jitter so clients do not retry together.
- Propagate deadlines or time budgets across layers.
- Enforce retry budgets capping the fraction of retry traffic.
- Use idempotency keys for retried writes.
- Do not retry at all layers simultaneously; assign clear retry ownership.

### Circuit breakers

A **circuit breaker** stops sending requests to a dependent service once error rates or timeouts pass thresholds. It typically has three states:

- **Closed:** requests flow normally while errors are tracked.
- **Open:** temporarily blocks new requests to the dependency, failing fast or using fallback.
- **Half-open:** after a wait, allows a few trial requests to probe whether the dependency recovered.

Circuit breakers eliminate futile requests to failing components and shield caller resources. They do not repair the dependency nor replace load shedding for the current service itself.

When open, applications can serve cached data or degrade features if appropriate. Without safe fallbacks, fast clear errors beat holding requests in long queues.

## 7. Decision flow under overload

Incoming requests can follow this order:

1. Authenticate and identify tenant, operation, and priority tier.
2. Check deadline and request limits.
3. Inspect resource and queue state.
4. If capacity exists, enqueue into the appropriate priority tier.
5. If capacity is lacking, attempt graceful degradation or pre-defined fallbacks.
6. If still unable to finish within deadline, fail fast with an appropriate error code.
7. Emit overload telemetry and signals to tune admission control.

~~~mermaid
flowchart TD
    A["Request arrives"] --> B["Authenticate, classify, and check deadline"]
    B --> C{"Intake capacity available?"}
    C -->|Yes| D["Enqueue in bounded priority queue"]
    D --> E["Execute core functionality"]
    C -->|No| F{"Safe fallback available?"}
    F -->|Yes| G["Degrade features or use cached data"]
    G --> H{"Enough time and capacity left?"}
    H -->|Yes| I["Return trimmed result"]
    H -->|No| J["Fail fast"]
    F -->|No| J
    J --> K["429 / 503 or appropriate RPC error"]
    E --> L["Record outcome and metrics"]
    I --> L
    K --> M["Client backs off per guidance"]
~~~

For example, an order-lookup API can prioritize transaction-status queries and omit product recommendations. If worker slots remain full, the API rejects new requests with a temporary error instead of holding them forever. Clients retry after the advised delay within their own retry caps and deadlines.

## 8. Observing and operating overload modes

Overload policies only help when operators know when the system entered degradation, which requests were shed, and which features are disabled.

Useful metrics:

| Metric | What to watch | Warning signal |
|---|---|---|
| Request rate | Incoming vs. completed requests/second | Arrival rate stays above completion rate continuously |
| Queue depth | Queued item count | Queue grows steadily or hits limit |
| Queue age | Oldest waiting item or wait-time percentiles | Work approaches deadline expiration before starting |
| In-flight requests | Active processing count | Pinned at concurrency cap for extended windows |
| Latency percentiles | p50, p95, p99 | Sharp tail-latency spikes |
| Rejection rate | Fraction of shed requests | Sudden spikes or concentration on one tenant |
| Retry rate | Fraction of requests originating from retries | Retries form a large share of total traffic |
| Dependency health | Latency, errors, circuit breaker state | Dependent service creates bottlenecks |
| Degradation state | Disabled features or active fallbacks | Prolonged degradation or failure to recover automatically |

Do not watch CPU alone. A service can overload due to exhausted database connections or full queues even while CPU sits low. Monitor the actual resources limiting throughput and latency.

### Thresholds and hysteresis

Toggling degradation at a single threshold causes rapid flapping as load oscillates around that line. **Hysteresis** uses distinct activation and deactivation thresholds, or requires stability over a duration.

Example:

- Enable graceful degradation when queue depth exceeds 800 requests for 30 seconds.
- Disable it only after queue depth drops below 300 and p95 latency stabilizes for a defined period.

Exact thresholds must come from load testing and service profiles. Provide both automated triggers and controlled manual overrides.

### Testing overload resilience

Before shipping policies to production, test:

- Sudden traffic spikes and sustained high load.
- One tenant generating the majority of traffic.
- Slow or unresponsive dependent services.
- Full queues when producers ignore backpressure.
- Synchronized retries after a brief outage.
- Low-priority work starving while high-priority arrivals stay continuous.
- Post-spike recovery without triggering secondary retry storms or backlog surges.

Test outcomes must answer: do core features stay operational, where does shedding happen, do queues stay bounded, do clients retry properly, and does degradation turn off cleanly upon recovery?

## 9. Design principles

Resilient overload design follows these principles:

- **Identify core features before incidents happen:** specify which features can be disabled, deferred, or served from recent caches.
- **Bound every queue and concurrent resource:** counts, bytes, connections, workers, and wait times.
- **Fail fast:** never hold requests once deadlines expire or capacity cannot handle them.
- **Prioritize by business value:** never let optional work starve critical transactions.
- **Enforce fairness:** bound per-tenant usage and prevent starvation.
- **Combine backpressure with load shedding:** throttle upstream where possible and shed unabsorbable excess.
- **Control retries:** apply backoff, jitter, retry budgets, deadlines, and idempotency.
- **Keep fallbacks safe:** stale data, trimmed outputs, or deferred work must preserve business semantics.
- **Measure per layer:** track queues, latency, rejections, retries, and dependency health.
- **Drill recovery:** verify the system returns to full mode without oscillating or duplicating work.

Graceful degradation preserves key experiences when parts weaken. Load shedding protects resources by capping intake. Prioritization directs capacity toward high-value work, while backpressure throttles demand at the source. Combining these with deadlines, controlled retries, and operational visibility keeps systems recoverable when demand outstrips capacity.
