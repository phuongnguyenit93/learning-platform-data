# Load Shedding When Unable to Accept More Work

When incoming traffic exceeds processing capacity, a service can accumulate requests in queues, hold connections open too long, exhaust memory, and drive up retries. If it keeps accepting every request, the system can shift from slow to completely unable to serve. Load shedding is the mechanism of proactively rejecting or dropping part of the work when capacity nears or exceeds limits, so the remaining work still has a chance to complete.

The goal of load shedding is not to make every request succeed. The goal is to keep the system in a controllable operating zone, protect essential resources, sustain critical flows, and recover quickly when pressure subsides. Reliability testing must prove the mechanism rejects at the right time, selects the right work to drop, returns clear outcomes to clients, and neither loses data nor causes retry storms.

## 1. Why Load Shedding Is Needed

A service has finite capacity: CPU, memory, connection pools, workers, I/O, bandwidth, and dependency capacity all have limits. When total work arrives faster than the processing rate over a long enough period, backlog grows.

A degradation chain typically unfolds like this:

1. Traffic increases or a dependency slows down, lengthening processing time per request.
2. Waiting requests occupy workers, connections, memory, and queue slots.
3. New requests continue being accepted even though the system cannot process them in time.
4. Queue depth and latency rise; timeouts begin appearing.
5. Clients retry timed-out requests, increasing total incoming traffic further.
6. CPU, memory, or connection pools hit limits; health checks fail and instances are removed from the cluster.
7. Load shifts onto remaining instances, creating a cascade failure.

Load shedding breaks this chain by controlling admission: accepting only the work the system can process within defined limits. Rejected work receives an early response so clients or callers can decide whether to retry, throttle back, reschedule, or display an appropriate status.

For example, an order-creation API may receive 1,000 requests/second while only steadily processing 700 requests/second in its current configuration. If it continues accepting all 1,000 requests/second, backlog can grow by roughly 300 requests every second. After a few minutes, the system may run out of workers or memory. By rejecting excess load early, accepted requests can complete with more stable latency and success rates.

## 2. Distinguishing Load Shedding from Related Mechanisms

Protective mechanisms often work together, but they solve different problems.

| Mechanism | Purpose | Testing question |
|---|---|---|
| Rate limiting | Limits request rate per client, key, or time interval | Is a client exceeding its quota throttled properly? |
| Admission control | Decides whether to accept more work based on current capacity or state | Does the system reject when no suitable processing slot remains? |
| Load shedding | Drops incoming or queued work when the system is overloaded | Under overload, which work is rejected and which continues? |
| Backpressure | Signals upstream to reduce send rate or wait for capacity | Does upstream adjust its rate instead of keeping up load pressure? |
| Queueing | Stores work for later processing | Does the queue have bounds, expiration, and a full-queue policy? |
| Circuit breaker | Stops calling a failing or overly slow dependency for a period | Do requests avoid continuing to pressure the failing dependency? |
| Autoscaling | Adds or removes resources to change capacity | Are new resources ready before backlog exceeds limits? |
| Graceful degradation | Reduces partial functionality to preserve core service | Can secondary features turn off while critical flows stay accurate? |

Rate limiting is typically based on quotas or rates for an actor. Load shedding can be driven by overall pressure such as queue depth, latency, busy workers, or remaining resources. A client can be within its individual quota and still be rejected if the overall system is overloaded.

Backpressure can help upstream slow down before rejections are needed. However, if upstream does not support backpressure, there are multiple independent senders, or the system has reached safety thresholds, load shedding remains necessary.

## 3. Identifying Overload Signals and Thresholds

Load shedding should not rely solely on a single metric such as CPU. Low CPU does not mean the system has capacity if the connection pool is exhausted or the database is slow. Short bursts of high CPU may not require rejections either if queues and latency remain within limits.

### 3.1. Usable Signals

| Signal | What it reflects | Caveats to note |
|---|---|---|
| Queue depth | Number of waiting jobs | One queue may hold both cheap and expensive requests |
| Queue wait time | Time work waits before processing | Measure by percentile and by work type |
| In-flight requests | Number of currently executing requests | One request can consume vastly different resources than another |
| Worker utilization | Ratio of busy workers | Busy workers may be doing useful work or stuck on a dependency |
| p95/p99 latency | Experience of slower requests | May lag until after a backlog has already formed |
| CPU saturation | Compute pressure | Does not directly detect I/O or connection limits |
| Memory pressure | Risk of GC pauses, OOM, or OS kills | Inspect heap, RSS, container limits, and trends |
| Connection pool usage | Connection occupancy | Pools can exhaust due to connection leaks or slow queries |
| Dependency latency/error | Responsiveness of dependent services | A failing dependency does not necessarily affect all request types |
| Deadline expiration | Work no longer has enough time to finish usefully | Deadlines must be propagated across layers |

A practical policy usually combines multiple signals. For example: begin reducing admission when queue wait time exceeds threshold and busy workers near maximum; escalate shedding if p99 keeps climbing or connection pools near exhaustion; stop shedding once signals stay in the safe zone long enough.

### 3.2. Hard Limits and Dynamic Thresholds

Hard limits protect resources: maximum in-flight requests, queue capacity, worker count, connection count, or payload size. When hit, the system rejects or blocks further intake.

Dynamic thresholds adjust to real conditions: latency, queue wait, error rate, CPU, memory, or dependency health. Dynamic thresholds respond more flexibly but can oscillate if signals are noisy or control loops adjust too quickly.

Define:

- Threshold to start shedding.
- Threshold to escalate shedding level.
- Threshold to stop accepting new work or accept priority flows only.
- Recovery conditions and stabilization time required before reopening admission.
- Maximum limits for queue, in-flight count, and wait time.
- Fallback behavior when control signals are missing or unreliable.

Avoid setting thresholds purely by resource percentage. Validate with realistic load to find the knee where latency or error rates begin rising sharply, then place guard zones with safety margins.

### 3.3. Estimating Capacity and Backlog

If arrival rate is λ requests/second and processing rate is μ requests/second, backlog tends to grow when λ exceeds μ over a sustained period. When λ is less than μ, the system can drain backlog provided sufficient resources remain and work has not expired.

A simple estimate:

- Arrival rate: 1,000 requests/second.
- Stable processing capacity: 700 requests/second.
- Excess over capacity: about 300 requests/second.
- If sustained for 60 seconds without shedding, theoretical backlog grows by roughly 18,000 requests.

This is only an approximation; processing time, request size, concurrency, and dependencies can shift with load. Experiments must measure arrival rate, completion rate, queue depth, and wait time directly.

Queues must not be treated as infinite extra processing capacity. Queues only delay the moment work must be processed or rejected. If work expires before dequeuing, holding it in a queue wastes memory and raises latency.

## 4. Choosing Which Work to Keep and Which to Reject

Load shedding can be applied uniformly or by priority. Policies should reflect business value, deadlines, processing cost, and rejection impact.

### 4.1. Prioritizing by Work Type

Example for an e-commerce platform:

| Work type | Policy under overload | Rationale |
|---|---|---|
| Confirm paid order | High priority, dedicated protection limits | Must finalize or determine transaction outcome |
| Read product info | Can throttle or serve from cache | Can offload backend |
| Advanced search | Can degrade quality or reject early | Usually non-essential for transaction completion |
| Generate background reports | Defer or reschedule | Immediate response not required |
| Send notifications | Can put into bounded queue | Can execute after primary transaction completes |
| Secondary telemetry | Reduce sampling or drop less critical types per policy | Protect resources while retaining essential operational signals |

Never prioritize solely by endpoint name while ignoring cost and side effects. Even a critical payment flow may need throttling if the dependency cannot process safely. In such cases, early rejection with a clear status is better than accepting requests only to leave them in ambiguous timeouts.

### 4.2. Prioritizing by Deadline and Remaining Time

A request with a 200 ms deadline that has already waited 190 ms in a queue may no longer have enough time to finish. Processing it anyway consumes a worker, yet the result may arrive after the client already timed out.

Deadline-aware shedding requires:

- Propagating deadlines or timeout budgets from clients across layers.
- Estimating remaining wait and processing time.
- Rejecting work that cannot finish before its deadline when continuing only wastes resources.
- Reserving capacity for work with a viable chance of finishing in time.
- Never using client deadlines as an excuse to skip permission checks or business invariants.

Processing time estimates are predictions. Monitor estimation error and avoid overly aggressive policies that reject valid requests en masse.

### 4.3. Fairness and Avoiding Starvation

If only large customers or high-priority tenants are kept, smaller tenants may starve for extended periods. Conversely, splitting request counts evenly can be unfair if requests have vastly different processing costs.

Use per-tenant quotas, weighted fair queues, per-group concurrency limits, or dedicated resource budgets. Test:

- Does a bursting tenant consume all capacity from other tenants?
- Do low-priority tenants still receive a minimum baseline of processing?
- Are expensive requests accounted for by cost rather than raw request count?
- Can priority rules be spoofed via client headers or parameters?
- When the system recovers, is low-priority backlog processed fairly?

Priority must be derived from authenticated identity or server-side policy, never trusting client-declared priority values directly.

## 5. Rejecting Work Safely

### 5.1. Reject Early and Meaningfully

If no capacity remains, reject before occupying a worker or opening an expensive transaction. Responses should indicate the request was not accepted or processed, accompanied by appropriate retry guidance where possible.

With HTTP, systems can use:

- **429 Too Many Requests:** usually appropriate when a client exceeds rate limits or quotas.
- **503 Service Unavailable:** appropriate when the service temporarily cannot accept or process more work.
- Headers such as `Retry-After` when the system has a reasonable estimate of when to try again.

Status codes must align with the API contract and rejection cause. Never return 200 with an error payload if clients might mistakenly treat the operation as successful. Never return 429 for every system-wide overload if the contract specifies 503.

### 5.2. Distinguishing Rejection from Unknown Outcomes

This is especially important for write operations. If the system rejects before processing begins, the client knows the request was not accepted. However, if a timeout or connection drop occurs after a transaction may have committed, the outcome is unknown to the client.

Do not instruct clients to retry blindly in unknown-outcome cases. Use idempotency keys, queryable transaction statuses, or outcome-verification mechanisms to avoid duplicate side effects.

### 5.3. Retries, Backoff, and Jitter

If every client receives 503 and retries immediately, load can surge right when the system is weakest. Retry policies need:

- Exponential backoff or a suitable progressively increasing retry schedule.
- Jitter so clients do not retry in lockstep.
- Limits on retry count and total retry duration.
- Respecting `Retry-After` if provided.
- No retries for errors unresolvable by waiting, such as invalid inputs or missing permissions.
- Avoiding simultaneous retries across multiple layers that multiply call counts.
- Idempotency for operations with side effects.

One request may be retried by the client, gateway, SDK, and internal services. Map out retry layers to compute worst-case call amplification. Unbounded retries can turn a dependency fault into a system-wide overload.

### 5.4. Queue Limits and Wait Times

If the system uses queues, set:

- Maximum capacity by item count or total work cost.
- Maximum wait time.
- TTL or deadline per message type.
- Full-queue policies: reject, priority drop, dead-letter, or durable storage.
- Limits on consumer count and dequeue rate.
- Protections against poison messages retrying endlessly.

Do not delete critical messages simply to shrink queue depth. For work that must be preserved, reject new intake, store in bounded durable queues, and alert clearly when nearing capacity. Policies must distinguish droppable, deferrable, and mandatory work.

## 6. Protecting Resources and Preventing Cascade Failures

Load shedding must engage before the system loses control over itself. Supporting measures include:

- Limiting in-flight requests and worker counts.
- Setting per-dependency timeouts and overall request deadlines.
- Using bulkheads to separate resource pools across critical flows.
- Limiting concurrency and batch sizes.
- Using circuit breakers when dependencies fail or slow down excessively.
- Limiting payload sizes and query costs.
- Reserving capacity for health checks, administration, and recovery flows.
- Preventing the shedding system itself from depending on an overloaded control service.

A load-shedding controller should be simple, bounded, and fail safely when signals are missing. If the controller must call a central service on every request and that central service fails, it can become a new bottleneck. Local thresholds or cached configs can be used, provided divergence across instances is monitored.

Do not allocate 100% of CPU and connections to business traffic. Reserve capacity for health checks, essential telemetry, administration, and recovery operations. Even if all user requests are rejected, operators must still have a way to diagnose causes and restore service.

## 7. Testing Load Shedding

### 7.1. Establishing a Baseline

Before testing overload, determine:

- Stable throughput across major request types.
- p50, p95, p99 latencies and error rates.
- CPU, memory, connection pools, worker utilization, and I/O.
- Queue depth, queue wait time, and completion rate.
- Dependency capacity and external quota limits.
- Workload distribution by tenant or priority tier.
- Relevant SLIs/SLOs and error budgets.

Record versions, configs, instance counts, machine types, test data, and retry policies. Load generators must have enough capacity to produce accurate traffic and record responses; if the load generator saturates, results will not reflect true service capacity.

### 7.2. Controlled Load Ramp-Up

Gradually increase arrival rate, concurrency, or request cost. Hold each step long enough for queues and latencies to show trends. Identify where shedding begins and verify:

- Which requests are accepted and which are rejected?
- Does the rejection rate scale with pressure as designed?
- Do accepted requests maintain latency and error rates within limits?
- Do queues stay bounded without growing infinitely?
- Do CPU, memory, and connection pools stay in safe zones?
- Do clients retry according to policy?

Do not inspect only total successful requests. Separate incoming, admitted, shed, completed, timed-out, and retried requests. Looking only at success counts can hide that the system is rejecting most traffic.

### 7.3. Testing Different Overload Signals

Create isolated pressure conditions:

- CPU saturated while memory and dependencies remain healthy.
- Rising memory pressure or GC pauses.
- Connection pool exhaustion from slow queries.
- Queue full due to throttled consumers.
- Elevated dependency latency or errors.
- Large burst from a single tenant.
- Heavy payloads increasing per-request cost.

Verify policies react appropriately to each signal. For example, a slow database may require throttling concurrency of database-calling flows; rejecting all cache-read requests may be unnecessary.

### 7.4. Testing Recovery After Shedding

When load decreases or dependencies recover, verify:

- Does admission reopen gradually or all at once?
- Is the old queue drained without creating a new spike?
- Do client retries flood back simultaneously?
- Do circuit breakers probe recovery in a controlled manner?
- Are low-priority flows processed after the system stabilizes?
- Do SLIs return to baseline and remain stable over a sufficiently long window?

A shedding mechanism can protect a system during overload yet cause a second overload when reopening. Test recovery ramps, admission reopen rates, and backlog draining capability.

## 8. Sample Test Scenario

Suppose an order-processing API has a stable capacity of roughly 700 requests/second in its current configuration. Normal traffic is 500 requests/second; in the test campaign, load ramps gradually up to 1,100 requests/second. The API has two traffic classes: order confirmation and product recommendation queries.

Planned policy:

- Reserve capacity for health checks and administrative operations.
- Prioritize order confirmation requests with clear transaction states, within limits protecting the database.
- Degrade or reject recommendation queries when queue wait exceeds threshold.
- Bound in-flight requests and queues; do not let requests wait past deadlines.
- Return 503 or 429 per API contract and provide bounded retry guidance.
- Clients retry with backoff, jitter, and idempotency keys for writes.
- When load subsides, reopen admission in steps and drain backlog within limits.

Steps:

1. Run baseline at 500 requests/second and record SLIs and resource usage.
2. Step up load, holding each step long enough to observe queues.
3. Identify when load shedding engages.
4. Record incoming, accepted, rejected, completed, and retried counts per class.
5. Verify order confirmations are not duplicated when clients retry.
6. Introduce controlled database slowdown to verify the system reduces concurrency appropriately.
7. Reduce load below capacity and observe admission reopening.
8. Reconcile orders, payment records, queues, and events.

Illustrative example: at 900 requests/second, the system rejects 200 requests/second in the recommendation class; 700 requests/second are processed within limits. When load returns to 500 requests/second, admission reopens after queue wait and p99 stabilize. These numbers are illustrative only; actual thresholds must be established via baselines, representative workloads, and service objectives.

The pass criterion is not zero rejected requests. The criterion is that rejections occur in a controlled manner, accepted requests complete accurately, business data remains uncorrupted, resources stay within limits, and the system recovers properly.

## 9. Edge Cases to Test

### 9.1. In-Flight Requests When Shedding Begins

Load shedding normally affects new work, though requests may already occupy workers or sit inside transactions. Never arbitrarily abort a write operation that may have committed. Define:

- Which requests are allowed to finish.
- Which requests can be safely cancelled.
- How unknown status is reported to clients.
- How connections and resources are released on cancellation.
- How to retry safely once status is determined.

### 9.2. Multiple Instances Making Independent Decisions

If each instance uses local thresholds, some instances may shed while others still accept full traffic. This may be acceptable if capacity is evenly distributed, or it can cause load skew.

Test differences between local and cluster-wide signals, configuration propagation delays, control plane disconnection handling, and older instances holding stale thresholds. If using global quotas, verify the quota management service does not become a new single point of failure.

### 9.3. Overload from Retries and Queues

A timed-out client may resend a request while the original is still running. Multi-layer retries can multiply call volume. Verify:

- Are retries bounded by total attempts and total duration?
- Do requests have proper idempotency keys or deduplication?
- Are retries counted against quotas and capacity?
- Do queues enforce TTL and handle expired messages?
- Does a single dependency error cause exponential retry growth?

### 9.4. Overload During System Failover

When a node is lost, capacity drops while traffic stays constant. Shedding mechanisms must coordinate with failover:

- Recalculate capacity based on remaining healthy nodes.
- Do not shift more traffic than remaining capacity can handle.
- Protect shared dependencies from retry bursts.
- Preserve capacity for health checks and recovery.
- Reopen traffic only when new nodes are genuinely ready.

### 9.5. Background Tasks and Asynchronous Work

Background jobs, message consumers, and batches can also overload a system. Consumer counts can be reduced, non-essential job types paused, batches deferred, or work placed into durable queues. Verify checkpoints, TTLs, dead-lettering, and resumability after the system stabilizes.

## 10. Metrics and Evidence to Collect

| Category | Metrics or evidence |
|---|---|
| Admission | Incoming, accepted, shed counts, rejection reason, and priority tier |
| Queue | Depth, wait time, message age, TTL expirations, and drain rate |
| Processing | In-flight count, worker utilization, throughput, and processing time |
| Experience | p50/p95/p99 latency, timeouts, 429/503, and error rate |
| Resources | CPU, memory, GC, connection pools, I/O, and network |
| Dependencies | Latency, error rate, quota, circuit breakers, and retries |
| Client behavior | Retry counts, backoff, jitter, idempotency, and final outcome |
| Fairness | Acceptance rates by tenant, work type, and priority tier |
| Recovery | Shedding stop time, admission ramp, queue drain, and stabilization time |
| Data | Business keys, transaction IDs, event IDs, and reconciliation results |

Attach correlation IDs, authenticated tenant IDs, request IDs, and shedding reasons to appropriate logs or traces. Avoid putting high-cardinality values into metric labels. For aggregate metrics, use bounded-value labels such as normalized route, priority class, and rejection reason.

## 11. Common Mistakes When Implementing Load Shedding

- **Waiting until CPU hits 100% to shed:** queues and latency may already have exceeded limits beforehand.
- **Unbounded queues:** requests keep accumulating until memory runs out.
- **Random rejection without policy:** critical flows can be dropped while secondary work keeps consuming resources.
- **No deadlines:** holding requests too long even when results arrive after clients no longer need them.
- **Immediate retries:** piling more load onto the system right as it degrades.
- **Multi-layer retries:** one request can trigger far more calls than intended.
- **No idempotency:** client retries can produce duplicate transactions or side effects.
- **Reopening full admission immediately:** backlog and client retries trigger a second overload wave.
- **Not reserving administrative capacity:** the system has no resources left for health checks or recovery.
- **Measuring only rejected request counts:** failing to verify whether accepted requests still meet SLOs.
- **Trusting client-supplied priority:** callers can tag themselves high priority to bypass policy.
- **Not testing multi-instance setups:** nodes making diverging decisions destabilize load distribution.

## 12. Test Report Checklist

| Item | Verification question |
|---|---|
| Baseline | Were stable capacity, SLIs/SLOs, and resources measured? |
| Thresholds | Were conditions to start, escalate, and stop shedding defined upfront? |
| Admission | Can incoming, accepted, and rejected request counts be reconciled? |
| Priority | Are critical flows, tenants, and background work handled per policy? |
| Queue | Are capacity, TTL, deadlines, wait time, and full-queue behaviors bounded? |
| Response | Do error codes, payloads, and `Retry-After` match the API contract? |
| Retry | Were backoff, jitter, retry budgets, and idempotency verified? |
| Resources | Did CPU, memory, workers, connections, and dependencies stay in safe zones? |
| Fairness | Did any tenant suffer starvation or spoof priority? |
| Recovery | Did admission reopen gradually, backlog drain, and SLIs stabilize? |
| Data correctness | Were any write requests, messages, or jobs lost or duplicated? |
| Evidence | Were timestamps, request IDs, rejection reasons, queues, and business outcomes saved? |

## 13. Conclusion Template

**Scope:** [version, environment, instance count, workload, and dependencies].

**Baseline:** [stable throughput, p95/p99, error rate, queues, CPU, memory, and connections].

**Shedding policy:** [signals, thresholds, priority tiers, in-flight/queue limits, and client responses].

**Overload results:** [arrival rate, processing rate, accept/reject ratios, SLIs, and resources].

**Retries and data:** [backoff, jitter, idempotency, unknown-outcome requests, and reconciliation].

**Recovery:** [admission reopen conditions, reopen rate, queue drain, and SLI stabilization time].

**Limitations:** [untested load types, dependencies, tenants, or scenarios].

**Conclusion:** [which flows the system protected, under what conditions it rejected, which invariants passed, and next testing steps].

Conclusions should describe both rejected work and protected work. "Load shedding works" does not mean the system still serves every request; it must prove rejections are intentional, bounded, clearly communicated, and cause no data corruption. If accepted requests still breach SLOs or resource usage continues climbing, the policy has not achieved its protection goal.

## 14. Takeaways

Load shedding protects services by controlling the amount of work accepted when capacity is insufficient. A solid policy requires reliable overload signals, bounded queues and in-flight limits, clear priority rules, deadlines, appropriate responses, retries with backoff/jitter, and controlled admission reopening.

Testing must intentionally raise load, apply multiple forms of pressure, verify which requests are rejected and which continue, confirm resources are protected, verify clients retry safely, and prove data stays accurate. After pressure drops, verify queues drain, admission reopens stably, and SLIs/SLOs return to target. Only with evidence across both overload and recovery phases can we conclude the system sheds work properly when unable to accept more.
