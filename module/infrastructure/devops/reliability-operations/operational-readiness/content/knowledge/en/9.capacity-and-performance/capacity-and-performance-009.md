# Defining Overload Behavior, Rate Limiting, and Processing Priority

A service may run smoothly under normal load yet turn unstable when traffic surges, a dependency slows down, or one customer cohort generates most of the traffic. If the service keeps accepting every request, queues can grow unbounded, latency stretches, and timeouts plus retries amplify load until multiple components degrade together. Operational Readiness must prove the service knows its capacity limits, rejects or defers work under control, protects critical capabilities, and recovers once load subsides.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, overload management links capacity, performance, SLIs/SLOs, observability, alerting, and incident response. This lesson focuses on designing admission control, rate limiting, backpressure, bounded queues, load shedding, and processing priority; controlling retries and protecting dependencies; maintaining customer fairness; and verifying these behaviors before production through testing and ORR evidence.

## 1. How Overload Occurs

Overload occurs when incoming work rates or resource demands exceed a component's safe processing capacity over an interval. The constraint may be CPU, memory, thread pools, connection pools, databases, queues, networks, vendor API limits, or a shared resource.

A system need not hit 100% CPU to overload. Thread pools can exhaust while CPU stays low because threads block on I/O; databases can run out of connections; queues can swell even while workers process steadily; or high dependency latency can force requests to hold resources longer.

### 1.1. Arrival Rate vs. Processing Rate

Let:

- \(\lambda\): arrival rate of requests/work items, e.g., requests per second.
- \(\mu\): maximum sustainable processing rate of the system under defined conditions.
- \(L\): number of work items in the system, including both active and waiting.
- \(W\): average time a work item spends in the system.

When arrival rate stays above processing rate, backlog grows. In a simple steady-state model, Little's Law expresses the relationship:

\[
L = \lambda W
\]

As latency climbs, concurrent requests and held resources climb too. This creates a feedback loop: slow requests hold connections/threads longer, concurrency rises, queues lengthen, and latency climbs further.

```mermaid
flowchart TD
    A[Traffic surges or dependency slows] --> B[Requests arrive faster than processing capacity]
    B --> C[Queues and concurrency rise]
    C --> D[Latency and timeouts increase]
    D --> E[Clients retry or resend]
    E --> F[Additional load enters system]
    F --> B
    C --> G[Admission control / rate limit / load shedding]
    G --> H[Keep load within safe limits]
    H --> I[Protect critical functions and recover]
```

### 1.2. Signs of Overload

| Symptom | What May Be Happening | Signals to Inspect |
|---|---|---|
| Sustained high CPU | Compute work exceeds capacity or inefficient loops | CPU utilization, run queue, throughput, latency |
| Low CPU yet high latency | Threads/connections waiting on I/O, lock contention, or slow dependencies | Thread states, connection waits, trace spans, dependency latency |
| Continuously rising queue depth | Workers process slower than enqueue rate | Queue depth, oldest message age, enqueue/dequeue rates |
| Connection pool exhaustion | Requests hold connections too long or pool is undersized/overloaded | Active/idle/pending connections, acquisition waits, timeouts |
| Rising 429/503 responses | Rate limits or service overload protection rejecting requests | Rejection rate, reason, client/tenant, `Retry-After` |
| Rising timeouts and retries | Requests miss deadlines and clients resend | Timeout rate, retry rate, attempts per request, dependency load |
| Rising memory and prolonged GC | Queued requests/buffers holding objects, caches, or payloads | Heap, GC pauses, allocation rate, queue memory |
| One tenant dominates resources | Lack of fairness or per-tenant limits | Traffic/concurrency/CPU by tenant or client |

A single signal rarely tells the whole story. High CPU can be legitimate batch work; rising `429`s can mean rate limiting is working as intended. Cross-check SLIs, throughput, queue age, error rates, and user impact.

## 2. Establishing Safe Limits Before Designing Protection

Overload mechanisms only work when the team knows the service's capacity and where degradation starts. Capacity testing must find the stable operating envelope—not merely a single instantaneous peak throughput.

Establish:

- Sustainable throughput by request type and mixed request ratios.
- p50/p95/p99 latency across load steps.
- Concurrency, thread pool, connection pool, and queue caps.
- CPU, memory, I/O, network, and dependent resource usage.
- Behavior when a dependency slows down or becomes unavailable.
- Scale-out lead time and maximum scale limits.
- Headroom needed for rollouts, failovers, and background jobs.
- Maximum load sustainable while meeting SLOs for critical journeys.

Never set thresholds based solely on a CPU percentage. A service may meet SLOs at 85% CPU yet degrade at 55% CPU once its database connection pool saturates. Base thresholds on controlled testing, production data, and actual bottlenecks.

### 2.1. Classifying Work by Criticality

Before shedding traffic, decide which work protects core user outcomes and which work can be deferred or skipped.

| Work Class | Examples | Handling Under Overload |
|---|---|---|
| Critical / user-facing core | Payment confirmation, order creation, transaction authentication | Keep reserved capacity; prioritize admission within safe bounds |
| Important interactive | Order lookup, profile updates, basic search | Lower priority or throttle based on SLOs and current load |
| Degradable | Product recommendations, personalization, secondary content | Disable or serve cached/fallback data |
| Background / batch | Reporting, non-urgent sync, re-indexing | Pause, lower concurrency, or defer |
| Best-effort / optional | Auxiliary telemetry, non-essential stats updates | Drop under control if needed while ensuring mandatory data is never lost |

Never let clients self-declare arbitrary priority. Assign priority from authenticated identity, route, product policy, or verified metadata so no client can mark every request as critical.

## 3. Admission Control: Deciding Whether to Accept Work

Admission control decides whether incoming requests or jobs may enter resource-heavy execution paths. Its purpose is keeping concurrency and backlogs inside bounds the system can safely serve.

Admission control can live at API gateways, ingress, service edges, workers, database clients, or dependency boundaries. Enforcing checks as close to ingress as possible avoids wasting resources on doomed work; still, layered checks are needed when bottlenecks sit across multiple components.

### 3.1. Concurrency Limits

Concurrency limits cap how many work items execute simultaneously. At the limit, the system rejects immediately, queues in a short bounded buffer, or signals upstream callers to slow down.

For example, a service caps payment handler concurrency at 200 simultaneous requests. Size this cap from real capacity across replica counts, shared pools, and traffic on other routes. If each replica allows 200 concurrent requests across 10 replicas, total concurrency hits 2,000; downstream dependencies must withstand that total.

Concurrency limits protect resources when processing times rise, though they do not directly cap requests per second. Very fast requests at concurrency 200 yield high throughput; slow requests drop throughput automatically. Pair concurrency limits with rate limits, deadlines, and bounded queues where appropriate.

### 3.2. Bounded Queues

Queues absorb short-term mismatches between arrival and processing speed. Queues add zero processing capacity; they only defer work. Unbounded queues eat memory/disk, let requests expire past deadlines before execution, and lengthen recovery times.

When designing queues, define:

- Maximum capacity by message count, bytes, or both.
- Maximum wait time (queue age/TTL) before work loses value.
- Overflow policy when full: reject, shed, spill to durable storage, or pause producers.
- Worker/concurrency counts and per-worker resource caps.
- Retries, dead-letter queues, and DLQ routing rules.
- Ordering or fairness guarantees across tenants/priorities.
- Handling of messages whose deadlines expired or clients cancelled.

Monitor queues via both depth and oldest message age. Low queue depth paired with high oldest message age can still mean stuck items. When consumers lag producers persistently, throttle intake or add capacity under control.

### 3.3. Deadlines and Cancellation

Every request should carry a deadline aligned with its user journey. Propagate deadlines across service calls so requests stop consuming resources once clients time out or users cancel.

Upon deadline expiry:

- Do not start new work without enough remaining useful time.
- Cancel or halt safely cancellable operations.
- Do not retry if remaining deadline cannot cover a meaningful attempt.
- Release held connections, threads, buffers, and resources.
- For tasks that must finish even if clients disconnect, hand off to durable stateful workflows with clear idempotency.

Not every operation can cancel midway; define safe checkpoints and compensating actions for steps that already mutated data or called external dependencies.

## 4. Rate Limiting: Capping Request Rates

Rate limiting restricts how many requests or work units are accepted over a time window. It applies by client, API key, user, tenant, IP, route, dependency, or entire service.

Rate limits shield capacity, enforce fairness, dampen bursts, and implement product quotas. However, rate limits do not replace concurrency limits: request rates may sit within limits while slow requests still drive concurrency sky-high.

### 4.1. Common Algorithms

| Algorithm | How It Works | Pros | Cons |
|---|---|---|---|
| Fixed window | Counts requests per fixed bucket, resets at boundary | Easy to understand and implement | Can allow double bursts across adjacent window boundaries |
| Sliding window log | Stores request timestamps across a rolling window | Accurate per rolling window | Memory/compute overhead storing individual timestamps |
| Sliding window counter | Combines current and previous window counters to estimate | Lighter than logs, smooths boundary bursts | Approximate, depends on interpolation |
| Token bucket | Tokens refill steadily up to a cap; requests consume tokens | Allows bounded bursts while capping average rate | Requires tuning refill rate and bucket size |
| Leaky bucket / pacing | Processes requests at a steady rate, smoothing bursts | Produces smooth outbound rate | Can increase queue delay; requires queue bounds |

### 4.2. Token Bucket

A token bucket uses two primary parameters:

- Refill rate \(r\): tokens added per second.
- Bucket capacity \(B\): maximum tokens accumulated.

Requests consume tokens by weight or work units. When insufficient tokens exist, requests are rejected or queued per policy. For single-token requests, long-term average caps near \(r\) requests/second while max burst is bounded by \(B\), depending on bucket fill.

Illustrative configuration example:

```yaml
rate_limit:
  scope: tenant
  algorithm: token_bucket
  refill_rate_per_second: 80
  burst_capacity: 120
  cost_per_request:
    default: 1
    export_report: 10
  on_limit:
    action: reject
    http_status: 429
    retry_after: true
```

This is a structural example, not a default threshold. Report exports consume far more CPU/I/O than simple reads and therefore carry a higher cost. Calibrate weights from measurements so clients cannot abuse underpriced endpoints.

### 4.3. Rate Limit Scopes

Rate limits apply at multiple layers:

- **Global:** protects overall service or dependency capacity.
- **Per route:** caps resource-intensive endpoints.
- **Per tenant/customer:** prevents one tenant from exhausting capacity.
- **Per user/API key:** controls usage by identity.
- **Per source IP:** helpful at the edge but weak for users behind shared NAT/proxies.
- **Per dependency:** caps outbound calls to databases, payment providers, or external APIs.

Across multiple replicas, local limiters can let aggregate traffic exceed desired caps. Use centralized/distributed limiters or partition budgets across replicas. Centralized limiters introduce their own cost and dependency; define fallback behavior on limiter outages, latency, and required consistency.

### 4.4. Responding When Limits Are Exceeded

For HTTP APIs, `429 Too Many Requests` signals a client breached rate limits; `503 Service Unavailable` fits temporary service-wide overload. Include `Retry-After` when an appropriate retry delay is known. Clients must respect these signals and apply exponential backoff with jitter.

Avoid returning `Retry-After: 0` across the board if it causes clients to retry immediately and trigger fresh bursts. If a request must not be retried, state so clearly via error codes or response bodies per API contract. For gRPC or messaging protocols, use equivalent status codes and metadata per agreed conventions.

## 5. Backpressure: Slowing Producers When Downstream Falls Behind

Backpressure is a signal or mechanism forcing producers to slow down when consumers or downstream systems cannot keep pace with intake. It is vital in asynchronous pipelines, streaming, message brokers, and reactive systems.

Implementation patterns include:

- Producers emit more only when consumers request demand or signal spare capacity.
- Capping in-flight messages and batch sizes.
- Pausing/resuming consumers or partitions when backlogs cross thresholds.
- Placing bounded queues between stages and propagating busy signals upstream.
- Tuning concurrency/prefetch to downstream capacity.
- Returning `429`/`503` or delayed retry signals to synchronous callers.
- Throttling producers via quotas, pacing, or flow control.

Backpressure works only when signals propagate across every tier. If one tier backs off while an upstream tier buffers infinitely, backlog merely shifts location. Audit the entire pipeline from edge to workers and dependencies.

### 5.1. Backpressure in Message Processing

Suppose producers publish 5,000 messages/second while consumers stably process 3,000 messages/second. Backlog grows roughly 2,000 messages/second under simple conditions. Over 10 minutes, queues swell by ~1.2 million messages. Teams must throttle producers, scale consumers within dependency limits, or drop/prioritize stale messages that no longer hold value.

Do not simply boost consumer concurrency if downstream databases are already saturated. Raising connections and concurrent queries intensifies dependency outages. Apply backpressure at the true bottleneck.

### 5.2. Backpressure and Queue Age

Queue depth counts waiting items; queue age shows how long the oldest item has waited. A deep queue with fast workers may clear quickly; a shallow queue with stuck items can still breach deadlines. Track both and set thresholds around useful work lifetimes.

## 6. Load Shedding and Graceful Degradation

Load shedding intentionally rejects or drops lower-priority work as the system nears or crosses safe limits. Graceful degradation preserves core capabilities by scaling back or disabling secondary features under stress.

Typical actions include:

- Disabling recommendations, personalization, or auxiliary content.
- Serving cached data or recent snapshots instead of calling slow dependencies.
- Trimming response detail or skipping non-essential enrichment.
- Pausing batches, exports, reports, or re-indexing.
- Reducing refresh or polling frequencies.
- Rejecting new requests on expensive routes.
- Reserving capacity for core transactions and priority tenants/flows.

### 6.1. Choosing What to Shed

Never shed requests randomly if criticality can be distinguished. Base shedding on business criticality, deadlines, processing cost, transaction state, and retryability.

E-commerce example:

1. Keep authentication, order creation, and payment status confirmation within safe bounds.
2. Drop recommendations, product reviews, and personalization.
3. Defer marketing emails, reports, and non-urgent syncs.
4. Reject expensive search/export queries early once saturated.

Operations mid-transaction or carrying side effects cannot be dropped arbitrarily. Define commit points, idempotency, compensation, and how indeterminate states are communicated to callers.

### 6.2. Fallbacks Must Also Be Bounded

Falling back to caches, replicas, or backup providers preserves availability yet can shift load onto another dependency. Verify cached data meets freshness needs, fallback targets have capacity, and failovers do not trigger retry loops. When fallbacks become unsafe, returning clear errors beats serving corrupt data.

### 6.3. Circuit Breakers Are Not Rate Limiters

A circuit breaker stops calls to a failing or slow dependency by transitioning closed/open/half-open per policy. It shields callers and dependencies from requests likely to fail, yet it does not directly cap inbound traffic rates to the whole service. Rate limiting caps request rates/quotas; concurrency limits cap active tasks; circuit breakers guard outbound dependency calls. Combine all three cleanly.

## 7. Processing Priority and Customer Fairness

When capacity cannot serve every request, the system needs clear rules deciding who gets served first. Priority is not merely a header number; it must tie to entitlements, service objectives, and abuse prevention.

### 7.1. Priority Classes

Classes can be defined as:

| Class | Meaning | Policy Example |
|---|---|---|
| P0 - Critical | Essential flows with severe impact if failed | Reserved capacity; shed only at hard safety limits |
| P1 - High | Important features tolerating brief throughput drops | Minimum quota guarantee, priority queuing and concurrency |
| P2 - Normal | Standard interactive requests | Served via fair share and default rate limits |
| P3 - Best effort | Auxiliary or background tasks | Deferred, paused, or shed first |

Class names and counts vary by organization. What matters is each class having a business definition, owner, quota/reservation, and overload rules.

### 7.2. Priority Queues and Starvation

Priority queues serve high-priority work first. If P0 arrives nonstop, P2/P3 can starve indefinitely. Prevent starvation using weighted fair queuing, aging, or capping the capacity share P0 can claim.

For instance, allocate up to 50% capacity to P0 under contention while reserving the rest for lower classes; unused P0 capacity can be borrowed per policy. This is an example only; split ratios must reflect real demand and criticality.

### 7.3. Fairness Across Tenants

One large tenant can generate more traffic than all peers combined. Sharing a single unguarded queue lets that tenant monopolize workers and connections. Controls include:

- Per-tenant rate limits and concurrency limits.
- Weighted fair queues or round-robin scheduling across tenants.
- Tiered or contractual quotas.
- Reserved capacity for key customer cohorts where justified.
- Per-tenant burst and queue-depth caps.
- Per-tenant tracking of rejections, latency, and throughput.

Never rely on IP alone for fairness, since many users share NAT, proxies, or gateways. Prefer authenticated identities and server-verified tenant IDs.

### 7.4. Preventing Priority Spoofing

Clients must never self-assign `priority=P0` without authorization. Gateways or services must derive priority from verified identity, subscription, route, and approved policies. Audit policy edits and monitor request shares by class. Restrict who can modify priority policies to prevent misconfigurations from breaking fairness.

## 8. Controlling Retries and Avoiding Load Amplification

Retries improve resilience to transient errors, yet under overload, synchronized retries intensify outages. Every retry is a new request consuming resources; multi-tier retries multiply outbound call counts.

### 8.1. Safe Retry Principles

- Retry only errors classified as transient and likely to succeed upon retry.
- Use exponential backoff to space out attempts.
- Add jitter so clients do not retry in lockstep.
- Cap maximum retry attempts and total retry budgets.
- Honor server `Retry-After` headers and deadlines.
- Never retry past the original request's deadline.
- Retry only idempotent operations or requests carrying idempotency keys/deduplication.
- Avoid retrying across multiple layers simultaneously without a combined budget.

### 8.2. Retry Budgets

A retry budget caps retry rate or volume relative to original traffic over a window. Once the budget empties, new failures skip retries and fail fast or fall back per policy. This stops retries from starving fresh requests.

### 8.3. Deadline Propagation

If an API gateway sets a 2-second deadline, Service A spends 1.8 seconds, and then calls Service B with another 2-second timeout, total elapsed time exceeds the user's deadline. Propagate remaining deadlines downstream, size per-hop timeouts accordingly, and skip retries when insufficient time remains.

### 8.4. Retries, Idempotency, and Side Effects

Never blindly retry order creation, payments, or transfers. If the server processed the request yet the response dropped, the client cannot tell. Require idempotency keys, deduplication, or status lookups before retrying to avoid duplicate side effects.

## 9. Coordinating Protection Mechanisms

Overload architectures combine mechanisms across tiers. Each control needs a clear role and limits so mechanisms do not clash.

| Mechanism | What It Protects | Typical Location | Operational Signals |
|---|---|---|---|
| Rate limit | Request/usage rate by scope | API gateway, service edge, dependency clients | Allowed/rejected rates, quota usage |
| Concurrency limit | Active simultaneous tasks | Handlers, workers, pools | Active/in-flight, pending, rejected counts |
| Admission control | Deciding which requests enter execution | Edge and before expensive resources | Admission decisions and rejection reasons |
| Bounded queue | Memory and waiting backlog | Workers, brokers, pipelines | Depth, oldest age, enqueue/dequeue rates |
| Backpressure | Producer pace vs. consumer capacity | Streaming/message pipelines | Pause/resume, demand, in-flight counts |
| Load shedding | Non-essential load under overload | Gateways, services, workers | Shed counts by class/route |
| Circuit breaker | Failing or slow dependencies | Outbound clients | State, failure rate, half-open probes |
| Bulkheads | Resource isolation across work classes | Thread/connection pools, worker pools | Pool saturation and isolated queues |
| Graceful degradation | Core functions during dependency issues | Application/business layer | Fallback state and business outcomes |
| Autoscaling | Adjusting capacity as load shifts | Platform/cluster | Desired/ready replicas, scaling latency |

### 9.1. Bulkheads

Bulkheads segregate pools or quotas across work classes so one class cannot drain everything. For example, Payment Provider calls use a separate pool from report exports. If payments slow down, the payment pool saturates without stealing threads from order lookups.

Bulkheads do not add total capacity; they contain blast radius. Size pools, queues, and timeouts from real capacity while watching for starvation or low utilization caused by overly rigid partitioning.

### 9.2. Autoscaling Does Not Replace Overload Control

Autoscaling carries provisioning lag and quota ceilings. When bursts arrive faster than pods or nodes start, services still overload. Scaling out also fails when bottlenecks sit in databases or fixed-quota providers. Keep overload controls active at service and dependency boundaries even when autoscaling is enabled.

## 10. End-to-End Example: Checkout During Peak Hours

Consider an e-commerce platform with a Checkout API, Payment Provider, Recommendation Service, and email system. During a promotion, traffic quadruples. Payment Provider latency climbs and starts timing out; Recommendation Service slows down too.

### 10.1. Identifying What to Protect

Priorities set by the team:

- Preserve order creation and payment status resolution.
- Prevent duplicate transactions when clients retry.
- Recommendations and personalization can temporarily turn off.
- Confirmation emails can queue durably for delayed sending.
- Report exports and batch analytics can pause during peak windows.

### 10.2. Applying Controls

| Situation | Mechanism | Expected Behavior |
|---|---|---|
| Traffic exceeds edge capacity | Per-tenant rate limit and admission control | Reject excess requests early with `429` and appropriate `Retry-After` |
| Checkout concurrency climbs | Concurrency limit and bounded queue | Cap active requests; short queue for bursts; reject when full |
| Payment Provider slows down | Circuit breaker, timeouts, and bulkheads | Isolate payment pool, stop hammering failing provider |
| Recommendations slow down | Graceful degradation | Render pages without recommendations or serve bounded-age cache |
| Email backlog grows | Backpressure and durable queue | Throttle producer rate or defer workers, watch queue age |
| Reports contend with P0/P1 | Priority classes and fair queuing | Reserve capacity for checkout; pause reports/batches |
| Clients retry in unison | Retry budget, exponential backoff, jitter | Dampen duplicate traffic, honor deadlines and idempotency keys |

### 10.3. Success Criteria

In peak testing, verify more than raw throughput. Prove critical checkout latency/error rates stay within approved bounds; rejected requests receive clear responses; queues do not grow unbounded; Payment Provider avoids retry storms; recommendations degrade cleanly; email backlogs drain afterward; and zero duplicate orders/transactions occur.

When rate limiters run per replica, compute the cluster-wide aggregate cap. When circuit breakers open, verify half-open probes do not flood the recovering dependency. When email queues fill, enforce business-event preservation rules instead of silently dropping messages.

## 11. Designing Signals and Alerts for Overload

Telemetry must reveal when limits approach, how much work is rejected, which request classes are impacted, and which dependency bottlenecks.

Useful metrics:

- Inbound request rates by route, tenant, and priority class.
- Accepted/rejected/admitted request rates and rejection reasons.
- Active concurrency, pending requests, and queue wait time.
- Queue depth, oldest message age, enqueue/dequeue rates, and DLQ counts.
- Rate-limit usage, token balances, or quota consumption.
- Retry attempts/request, retry budget usage, and timeout rates.
- Circuit breaker states and transition counts.
- CPU, memory, GC, thread pools, connection pools, I/O, and network saturation.
- Dependency latency/errors/connections and quota responses.
- Per-journey SLIs/SLOs and fallback/degraded response shares.
- Per-tenant/customer load and outcomes to catch unfairness.

Never attach unbounded-cardinality labels like user ID or request ID to metrics. Use bounded tenant/tier/route groupings, relying on sampled traces and logs for deep debugging.

### 11.1. Symptom and Guardrail Alerts

Actionable alerts fire when:

- SLO burn rate accelerates or critical-journey latency/errors breach thresholds.
- Queue age exceeds business deadlines or queue depth grows steadily.
- Rejection rates climb enough to impact customers.
- Concurrency/pool saturation persists without easing.
- Retry ratios breach budgets or circuit breakers stay open.
- One tenant hogs capacity or others starve.
- Dependency quotas/throttling rise and impair features.

Standalone high CPU may not warrant paging if service quality holds. Conversely, checkout SLO degradation or queue age breaching business deadlines demands urgent attention even at low CPU.

## 12. Testing Overload Behavior

Overload protections must be proven under controlled load and fault scenarios. Reading rate-limit or circuit-breaker configs does not prove they work.

### 12.1. Test Types

| Test | Purpose | What to Observe |
|---|---|---|
| Load test | Verify expected load and stable envelope | Throughput, latency, errors, saturation, and SLOs |
| Stress test | Find limits and behavior past capacity | Admission, rejections, queue bounds, degradation, and recovery |
| Spike test | Verify sudden bursts | Token buckets, concurrency, autoscaling lag, and queues |
| Soak test | Catch time-accumulating issues | Memory, connection leaks, queue growth, and retries |
| Dependency fault test | Simulate slow/failing downstream | Timeouts, circuit breakers, bulkheads, retry budgets, fallbacks |
| Fairness test | Ensure one tenant cannot monopolize capacity | Throughput/latency/rejections by tenant and priority |
| Recovery test | Verify post-surge or post-recovery behavior | Queue drain rate, half-open transitions, cooldowns, SLI recovery |

### 12.2. Testing Queues and Load Shedding

Drive load above processing speed for a set interval. Confirm queues respect capacity bounds; overflow policies execute cleanly when full; high-priority items are not accidentally dropped; expired-deadline requests stop consuming resources; and queues drain after load drops.

### 12.3. Testing Rate Limits

Test below, at, and above thresholds. Verify burst capacity, refill rates, window boundaries (for fixed/sliding windows), tenant/route scopes, and aggregate cluster limits across replicas. Validate response codes/`Retry-After` and client retry behavior.

### 12.4. Testing Priority and Fairness

Mix P0/P1/P2/P3 traffic across multiple tenants. Confirm critical workloads get served per policy, lower classes do not starve indefinitely where fairness applies, and no tenant can elevate priority via self-declared metadata.

### 12.5. Testing Recovery

After load drops or dependencies heal, verify:

- Backlogs drain at expected rates without triggering a second overload wave.
- Circuit breakers transition half-open/closed cleanly without over-probing.
- Autoscalers scale down with proper cooldowns.
- Retries do not replay every failed request in a synchronized burst.
- SLIs/SLOs return to baseline.
- Zero lost or duplicated durable work.
- Responders can verify the system exited degraded mode.

## 13. Overload Incident Response Procedure

Overload runbooks should guide responders to locate bottlenecks, protect critical functions, and shed load safely.

### Step 1: Confirm Impact

Check SLIs/SLOs, latency, error rates, rejections, queue age, and affected tenants/routes. Distinguish a user-impacting incident from high load within expected envelopes.

### Step 2: Locate the Bottleneck

Cross-check CPU/memory, thread/connection pools, queues, databases, networks, and dependencies. Use sampled traces and logs to see where requests wait.

### Step 3: Keep Load Within Safe Bounds

Enable or tighten approved admission controls/rate limits; cap concurrency; pause non-critical batches or workers; avoid increasing retries. Never raise limits just to hide `429`s if downstream dependencies are already saturated.

### Step 4: Protect Critical Flows

Preserve reserved capacity for P0/P1, activate tested graceful degradation, disable auxiliary features, or switch to bounded fallbacks. Verify changes preserve business state integrity.

### Step 5: Shield Dependencies

Enforce timeouts, circuit breakers, bulkheads, and retry budgets per policy. Respect provider quotas and `Retry-After` signals, escalating to vendor contacts if needed.

### Step 6: Scale Capacity Only Where Helpful

Scale out only when quotas, infrastructure capacity, and dependency headroom exist. Verify autoscaling will not push databases or providers past their limits.

### Step 7: Monitor Recovery

Watch SLIs/SLOs, queue age, rejections, retries, and dependencies. Disable degraded modes incrementally once stability holds. Never drain backlogs by replaying everything in one burst.

### Step 8: Document and Improve

Record timelines, decisions, tuned thresholds, impacted request cohorts, and outcomes. Post-incident, update capacity models, policies, dashboards, alerts, and runbooks.

## 14. Acceptance Criteria for Overload Behavior

| ID | Acceptance Criterion | Evidence |
|---|---|---|
| LOAD-ADM-01 | New requests are admitted within defined concurrency and resource caps | Stress tests, active/pending metrics, and rejection reasons |
| LOAD-QUEUE-02 | Queues enforce capacity/TTL; overflow policy runs cleanly without unbounded growth | Queue configs, saturation tests, oldest age, and overflow outcomes |
| LOAD-RATE-03 | Rate limits enforce scope, burst, and refill; cluster-wide limits across replicas align | Rate-limit tests, quota metrics, and `429`/`Retry-After` responses |
| LOAD-BP-04 | Producers throttle or receive busy signals when consumers/downstream lag | Backpressure tests, in-flight counts, producer/consumer rates |
| LOAD-SHED-05 | Best-effort/degradable work sheds before critical functions per policy | Mixed-priority overload tests and business outcomes |
| LOAD-PRIO-06 | Priority derives from trusted sources; fairness/starvation meet approved criteria | Identity/policy reviews and tenant fairness tests |
| LOAD-RETRY-07 | Retries enforce caps, backoff/jitter, deadlines, and proper idempotency | Fault tests, attempts/request, retry budgets, and duplicate checks |
| LOAD-DEP-08 | Slow/failing dependencies do not exhaust all service resources | Circuit breaker, bulkhead, timeout, and dependency fault drills |
| LOAD-REC-09 | Service recovers after load drops without secondary bursts or losing critical work | Recovery tests, queue drains, SLI recovery, and reconciliation |
| LOAD-OBS-10 | Responders observe overload, rejections, queue age, retries, and route/priority impact | Dashboards, alert tests, and runbook drills |

Numeric thresholds must reflect the service's actual traffic, SLOs, contracts, and capacity test results. Example numbers in this guide are not defaults. Mark criteria met only after tests cover real configurations, representative environments, and critical dependencies.

## 15. Common Design Mistakes

**Using unbounded queues to avoid rejecting requests.** Backlogs eat memory/disk and let jobs expire before running. Enforce queue bounds, TTLs, and overflow policies.

**Rate limiting solely by IP.** NAT/proxies merge many users behind one IP while attackers rotate IPs. Combine identity/tenant/route controls with global limits.

**Capping only requests/second.** Slow requests still pin connections and threads. Combine concurrency limits with deadlines.

**Raising worker concurrency when dependencies slow down.** Sends extra load into already saturated databases or vendors. Cap concurrency at dependency boundaries.

**Retrying immediately upon `429`/`503`.** Immediate retries trigger secondary bursts. Honor `Retry-After`, exponential backoff, jitter, and retry budgets.

**Retrying non-idempotent operations.** Creates duplicate orders or transactions. Require idempotency keys and state checks.

**Uncontrolled high priority.** Letting callers self-assign P0 renders priority meaningless. Derive priority from trusted identity and policies.

**Priority queues causing starvation.** Lower-priority work may never run. Apply fairness, aging, or reserved capacity shares.

**Unbounded fallbacks.** Shifting traffic to another cache or provider can overload the new target. Test and cap fallbacks.

**Testing only ramp-up without testing recovery.** Queue drains and retries can spark a second overload wave. Always test the recovery phase.

## 16. Pre-ORR Practical Checklist

- [ ] Sustainable capacity, bottlenecks, and headroom are established per request type.
- [ ] Functions are classified into critical, important, degradable, and best-effort.
- [ ] Admission control and concurrency limits guard key choke points.
- [ ] Queues bound counts/bytes, TTL, queue age, and overflow behavior.
- [ ] Rate limits define scopes, algorithms, burst/refill, and multi-replica totals.
- [ ] Clients receive `429`/`503`/`Retry-After` signals and honor retry policies.
- [ ] Backpressure propagates far enough to actually throttle producers.
- [ ] Load shedding preserves core flows without corrupting critical side effects.
- [ ] Priority derives from trusted identity/policies with fairness and anti-starvation.
- [ ] Retries enforce backoff, jitter, budgets, deadlines, and idempotency.
- [ ] Circuit breakers, bulkheads, and timeouts shield dependencies.
- [ ] Autoscaling has verified quotas/capacity and does not overload dependencies.
- [ ] Dashboards/alerts expose rejections, queue age, retries, concurrency, and SLI/SLO impact.
- [ ] Load, stress, spike, dependency fault, fairness, and recovery tests cover target scope.
- [ ] Overload runbooks define owners, triggers, actions, guardrails, and rollbacks.
- [ ] Evidence documents environments, versions, loads, durations, outcomes, and limits.

A service is ready for overload when it recognizes its limits, keeps backlogs and concurrency within safe bounds, throttles traffic by quota and priority, shields dependencies, sheds non-essential features under control, and recovers without sparking a secondary load wave. Test these behaviors and codify them in runbooks so on-call responders act on evidence rather than improvising thresholds mid-outage.
