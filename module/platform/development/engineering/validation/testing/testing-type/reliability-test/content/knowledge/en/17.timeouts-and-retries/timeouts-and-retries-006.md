# Retry Storms When Multiple Clients Experience Failures Together

Retries help a single client overcome transient errors, but when many clients encounter failures and retry on the same schedule, retries can worsen an incident. An overloaded dependency receives extra requests from all clients; processing time climbs, timeouts multiply, and clients send even more requests. This feedback loop can escalate a minor disruption into a **retry storm**: retry traffic spikes sharply, resources are burned on repeated calls, and the system struggles to recover even after the root cause subsides.

Retry storms commonly arise when many instances start simultaneously, a dependency or network path suffers a disruption, timeouts are configured identically, backoff lacks jitter, or multiple layers in the service chain retry independently. When the dependency recovers, clients can reconnect and flush backlogs en masse, triggering a secondary wave of load right when the system is still fragile.

Reliability testing must verify the behavior of the entire multi-client system: whether retries are dispersed over time, whether aggregate retry load stays within budget, whether deadlines and cancellation are respected, whether dependencies are protected, and whether traffic ramps back up smoothly after recovery. A single-client test cannot fully reveal this synchronized behavior.

## 1. What Is a Retry Storm?

A retry storm is a sharp surge in repeated calls caused by many clients retrying within a short interval, typically adding load to the exact dependency already experiencing trouble. It can happen within a single service or propagate across multiple layers.

Example:

1. A dependency slows down or temporarily stops responding.
2. Thousands of clients send requests and wait until timeout at nearly the same instant.
3. Clients begin retrying after the same fixed delay.
4. The freshly recovering dependency must process both new requests and retry requests.
5. Queues, thread pools, and connection pools overload.
6. Latency rises, causing more new requests to time out.
7. Clients keep retrying, driving load higher.

A retry storm is not simply "having many retries." A system can sustain a high retry ratio stably if retries are bounded, dispersed, and the dependency retains capacity. Conversely, a brief but synchronized wave of retries can produce a peak far exceeding normal traffic.

### Distinguishing Related Phenomena

| Phenomenon | Characteristics | Relationship to Retry Storms |
| --- | --- | --- |
| Thundering herd | Many clients wake up or hit a resource at the same instant | Can trigger a retry storm |
| Retry amplification | One logical request produces multiple wire requests or multi-layer fan-out | Increases total load |
| Connection storm | Many clients reopen connections simultaneously after an outage | Can precede or accompany a retry storm |
| Queue buildup | Work arrives faster than completion rate | Can be a consequence and increase timeouts |
| Cascading failure | One failing dependency drags down other services | Retry storms can amplify propagation |
| Recovery surge | Traffic surges immediately upon dependency recovery | Can trigger a second retry storm wave |

## 2. Why Do Many Clients Retry Simultaneously?

Common causes:

- **Fixed backoff:** every client waits the same 1 second before retrying.
- **Missing jitter:** exponential backoff keeps identical schedules if all clients start together.
- **Synchronized startups:** deployments, autoscaling, or restarts cause clients to open connections and send requests together.
- **Uniform timeouts:** requests sent together hit identical timeout marks.
- **Widespread incidents:** DNS, load balancers, databases, or brokers impact many instances at once.
- **Multi-layer retries:** caller, service, SDK, proxy, and driver each retry independently.
- **Unbounded total retries:** each request keeps retrying past its business deadline.
- **No retry budget:** cluster-wide retries scale unchecked with client count.
- **Simultaneous recovery:** when the dependency reopens, all waiting clients send requests nearly at once.

Client count is not the only factor. One client can fan out a single request into many dependency calls; one service can receive requests from multiple upstreams. Account for fan-out, concurrency, and retries at every layer.

## 3. Load Amplification Feedback Loops

When a dependency slows down, retries increase incoming request rate while processing capacity may be shrinking. A simple model:

`λ_total = λ_new + λ_retry`

Where:

- `λ_new` is the new request rate.
- `λ_retry` is the retried request rate.
- `λ_total` is the total request rate the dependency must handle.

If the failure or timeout probability is `p` and each request can retry per policy, average call counts can rise significantly. In a simplified model with independent failure probabilities and unbounded retries, expected calls grow by `1/(1-p)`. In reality, errors correlate over time and load, so this formula only illustrates amplification mechanics rather than serving as an exact forecast.

When higher load increases timeout probability, `p` is no longer independent of retry volume. This forms a positive feedback loop:

`higher load → higher latency → more timeouts → more retries → higher load`

The dependency can enter **overload collapse**: most resources go toward processing expired requests, retries, or duplicate work rather than completing useful work. Shedding retry load, limiting concurrency, and rejecting early help the system recover faster.

## 4. Quantifying Amplification

Do not count only new requests. Compare logical operations against attempts and wire requests.

For example, within a one-minute window:

| Metric | Example Value |
| --- | ---: |
| Logical operations from callers | 10,000 |
| Attempts generated by application | 18,000 |
| Wire requests observed at gateway | 22,000 |
| Requests validly completed by dependency | 8,500 |
| Retry attempts | 8,000 |
| Requests timed out or rejected | 13,500 |

In this example, each logical operation generated 2.2 wire requests on average. This ratio is the observed amplification factor in that window, not the average retries per individual operation. Wire requests exceeding application attempts may stem from retries in SDKs, proxies, or other layers.

Useful ratios:

- **Retry ratio:** retry attempts divided by logical operations or attempts (always specify the denominator).
- **Request amplification:** wire requests divided by logical operations.
- **Useful completion ratio:** validly completed logical operations divided by started logical operations.
- **Retry success ratio:** retry attempts yielding valid results divided by total retry attempts.
- **Wasted work ratio:** expired, duplicate, or discarded requests after dependency processing divided by total requests.

There is no single universal definition of retry ratio across organizations. Definitions across tests and dashboards must stay consistent to avoid comparing identically named metrics with different denominators.

## 5. Backoff and Jitter to Disperse Retry Timing

Backoff inserts a pause before retrying. Jitter adds variance so clients do not retry at the exact same instant.

### Fixed Backoff

With fixed backoff, all clients wait the same interval—say, 1 second. If they all time out at 10:00:00, the next retries cluster around 10:00:01, preserving synchronization.

### Exponential Backoff

Exponential backoff increases wait duration with failure count:

`delay_n = min(max_delay, initial_delay × multiplier^(n-1))`

It reduces retry frequency over prolonged incidents, but if all clients share start times and configurations, schedules still remain synchronized.

### Exponential Backoff with Jitter

A popular option is full jitter:

`delay_n = random(0, min(max_delay, initial_delay × 2^(n-1)))`

Other algorithms like equal jitter or decorrelated jitter have different distributions. Do not treat them as interchangeable; explicitly document the algorithm, bounds, and random source used.

Jitter must be applied at the layer coordinating retries. If clients use jitter while an upstream proxy retries on a fixed interval, load can still synchronize at the proxy layer. If all clients share the same random seed, distributions can repeat abnormally; tests should check seed generation and random generator lifecycles.

### How to Verify Jitter

Across multiple clients, collect attempt timestamps and inspect the time distribution:

- Attempt count per time bucket.
- Peak attempts/second.
- Variance across clients.
- Percentiles of inter-attempt wait intervals.
- Percentage of retries exceeding max delay.

A test verifying only that individual clients wait within a valid range does not prove the system dispersed load. Measure the aggregate distribution.

## 6. Retry Budgets Limit Aggregate Retry Load

Max attempts bound a single logical operation. A retry budget bounds total retries across many operations or clients within a window.

For example, a policy may allow:

- At most 2 retries per logical operation.
- Total retries not exceeding 10% of original requests in a window.
- Or a fixed maximum retry rate per second toward a dependency.

These numbers are examples only; budgets must align with real capacity and SLOs.

When budget is exhausted:

- Initial attempts may still be allowed per policy.
- No new retries are started.
- Return an early error or degraded result per contract.
- Emit metrics and reason `retry_budget_exhausted`.
- Do not hold requests waiting on backoff when retry permission is already gone.

Retry budgets require an explicit scope: per process, per dependency, per tenant, or cluster-wide. Per-instance local budgets can add up to massive aggregate retries as instance counts scale up. To protect a dependency cluster-wide, account for combined budgets across all instances or use appropriate quota allocation.

## 7. Overall Deadlines and Cancellation

A logical operation must carry an overall deadline across the retry chain. Never reset a full timeout for each attempt or each service hop.

Before every retry, calculate remaining time:

`remaining = deadline - now`

If the deadline has passed or insufficient time remains for a useful attempt, stop retrying. Backoff must also fit within the overall time budget.

Cancellation must stop:

- Pending backoff sleeps.
- Unsent new attempts.
- In-flight requests if transport supports cancellation.
- Downstream work in fan-out chains.

Multi-client tests must confirm that clients cancelled by callers do not keep retrying in the background. If the caller has abandoned the request while the client keeps sending retries, the system is generating load of zero value to users.

## 8. Classifying Errors Before Retrying

Retry storms can be worsened by retrying non-recoverable errors:

| Error | Usually Appropriate Behavior |
| --- | --- |
| Temporary timeout or connection reset | Bounded retries if operation is safe |
| HTTP 429/throttling | Respect Retry-After and budget |
| HTTP 502/503/504 | Can retry while deadline remains and request is safe |
| Temporary DNS resolution failure | Backoff, bounded retries |
| Invalid authentication/authorization | Stop and report configuration error |
| Invalid schema/request | Stop, do not retry unchanged payload |
| Business rejection | Per business contract; usually do not retry immediately |
| Circuit breaker OPEN | Do not send requests to dependency |
| Caller cancellation/deadline | Stop retrying |

Do not rely solely on HTTP status codes. One status can carry different meanings across APIs. For example, 409 can be a retryable version conflict in one API or a business conflict requiring termination in another.

## 9. Circuit Breakers, Load Shedding, and Bulkheads

Protective mechanisms should coordinate to curb retry storms:

### Circuit Breakers

When error or timeout rates cross thresholds, the breaker OPENS to block new calls for an interval. Then HALF-OPEN admits a limited number of probes to check the dependency.

With multiple clients, local breakers on each instance may open at different times. If all switch to HALF-OPEN simultaneously, they can trigger a large probe wave. Jitter or probe distribution helps prevent this.

### Load Shedding

When load exceeds safe capacity, the system rejects a portion of requests early instead of accepting everything and letting them time out. Early rejection saves threads, connections, and memory for work likely to succeed.

Load shedding should prioritize by criticality, tenant, or operation type if product policy defines it. Never bypass hard data-correctness gates.

### Bulkheads and Concurrency Limits

Bulkheads isolate resources allocated to a dependency or work group. Concurrency limits prevent excessive simultaneous attempts. Bound both original requests and retries; limiting only original requests still lets retries exhaust the pool.

### Queues and Backpressure

Queues can absorb brief bursts, but unbounded queues turn retry storms into prolonged backlogs. Enforce size/age limits, overflow policies, and drain rates. While downstream remains unhealthy, do not flush the entire backlog at once.

## 10. Retry Layers and Call Multiplication Risk

A logical request can traverse multiple layers:

`Caller → API service → SDK → service mesh → gateway → dependency`

If every layer retries independently, wire requests can multiply. For example, three layers each allowing up to three attempts can generate up to 27 calls in the worst case, depending on nesting and observed errors.

Testing must inventory:

- Caller retry policy.
- Service code retries.
- HTTP/gRPC SDK retries.
- Database/broker driver retries.
- Proxy/service mesh/gateway retries.
- Job scheduler or message consumer retries.

Pick one primary layer responsible for retrying each operation, or explicitly define how layers coordinate. Propagate deadlines and idempotency keys throughout. Never let lower layers keep retrying after upper layers have expired.

## 11. Recovery Surges After Dependency Recovery

A retry storm does not end the moment a dependency turns healthy. Thousands of clients may be waiting in backoff and wake up together. Producers may flush buffers, consumers may drain backlogs, connection pools may expand rapidly, and breakers may allow probes simultaneously.

Recovery design requires:

- Dispersing reconnect timing via jitter.
- Rate-limiting new connection creation.
- Bounding retry and backlog drain concurrency.
- Opening breakers gradually via controlled probes.
- Ramping load smoothly once health and latency stabilize.
- Prioritizing new requests or critical work per policy.
- Monitoring dependency capacity after traffic returns.

Do not declare recovery merely from a health check or open port. Verify business requests succeed, queues shrink, latencies return to target zones, and no secondary wave of timeouts emerges.

## 12. Idempotency and Side Effects Under Concurrent Retries

Repeated retries can cause duplicate side effects if requests were processed before responses were lost. For write operations:

- Use a stable idempotency key for the same logical operation.
- Preserve the key across all attempts and retry layers.
- Dependencies must handle duplicates per contract.
- Reconcile business effects at the source of truth.
- Look up undetermined outcomes before creating new operations.

A retry storm test must measure not only wire requests, but also committed transactions, messages, and side effects. Many requests can reflect valid retry behavior; unexpected duplicate business effects are correctness bugs.

## 13. Designing Multi-Client Tests

The goal is to reproduce synchronization and observe how the system disperses load. A scenario must define:

- Client/instance count and distribution.
- Arrival rate, concurrency, and operation mix.
- Request start times and timeout distributions.
- Dependency failure type and fault duration.
- Retry policy, backoff, jitter, max attempts, and budgets.
- Overall deadline and cancellation behavior.
- Capacity limits of dependencies and clients.
- Safety criteria, stop conditions, and recovery procedures.

Include at least two groups:

1. **Synchronized control:** many clients start together using fixed retry schedules or a no-jitter configuration to induce a controlled worst case.
2. **Protected configuration:** identical workload and fault, enabling backoff/jitter, retry budgets, deadlines, concurrency limits, and breakers per design.

Do not compare two groups if input load, topology, or fault duration differ without documenting it. The objective is to quantify how protections change peak retries, useful completion, and recovery time.

## 14. Retry Storm Testing Workflow

### Preparation

1. Identify dependencies, endpoints, and request paths across layers.
2. Document all retry policies and timeouts across callers, services, SDKs, proxies, and drivers.
3. Define client count, replicas, workload, and operation mix.
4. Select a controllable fault profile, e.g., elevated latency, 503, or network interruption.
5. Record baselines: request rate, retry rate, latency, error rate, CPU, queues, and connections.
6. Set hard limits for concurrency, retry rate, queue depth, and fault duration.
7. Enable telemetry at clients, gateways, and dependencies.
8. Prepare idempotency keys and reconciliation data for write operations.

### Execution

1. Start all clients and confirm stable baseline.
2. Begin workload per defined profile.
3. Activate fault and record exact activation timestamp.
4. Observe timeouts, disconnects, and initial retry timestamps per client.
5. Measure attempts/second, wire requests/second, and peak concurrency.
6. Monitor queues, pools, CPU, memory, threads, and dependency latency.
7. Apply or verify retry budgets, breakers, load shedding, and deadlines.
8. Restore the dependency per plan.
9. Observe reconnects and recovery surges.
10. Verify useful completion, backlog drain, and SLIs/SLOs.
11. Reconcile business effects, duplicates, and unresolved operations.
12. Archive timelines, configurations, metrics, logs, traces, and conclusions.

### Repeatability Checks

Repeat multiple times with recorded seeds or profiles. For jitter, vary seeds to inspect multiple distributions while keeping input conditions fixed. Compare peak load and retry distributions across runs; do not look only at averages, because peaks are what overwhelm dependencies.

## 15. Scenario Matrix

| Scenario | Setup | What to Verify |
| --- | --- | --- |
| Multiple clients timing out together | Fault causes simultaneous request timeouts | Retries do not create peaks exceeding safe capacity |
| Fixed backoff | All clients use the same delay | Observe and quantify retry synchronization |
| Exponential without jitter | Many clients start simultaneously | Retry clusters stay synchronized periodically |
| Exponential with jitter | Same workload, jitter enabled | Retries disperse; peaks drop |
| Retry budget exhausted | Prolonged outage | New retries blocked per budget |
| Deadline expired | Fault outlasts caller deadline | Zero attempts past deadline |
| Mass cancellation | Callers cancel many operations | Backoff and attempts stop; zero background retries |
| Circuit breaker OPEN | Error rate breaches threshold | Requests blocked before reaching dependency |
| Multi-instance HALF-OPEN | Dependency just recovered | Probes bounded; no herd created |
| Multi-layer retries | Enable retries in caller and SDK/proxy | Wire request count reflects amplification |
| Recovery surge | Restore dependency while many clients are in backoff | Connections and requests ramp up smoothly |
| Backlog drain | Buffers/queues build up during outage | Drain rate does not overload downstream |
| Writes with lost responses | Dependency commits while client times out | Idempotency prevents duplicate business effects |
| One failing dependency in fan-out | One branch slow, others healthy | Retries do not multiply load on healthy dependencies |

## 16. Required Metrics and Evidence

Monitor across multiple layers:

**Clients and Logical Operations**

- Logical operations started/completed/cancelled.
- Attempts and retries by dependency/outcome.
- Wire requests observed at the gateway.
- Retry delay, attempt duration, and overall operation duration.
- Deadline exceeded, retry exhausted, and retry budget rejected counts.
- In-flight operation count.

**Gateways and Dependencies**

- Request rate by route/status/client cohort.
- Peak concurrent requests and active connections.
- Queue wait, thread pool saturation, and connection pool wait.
- CPU, memory, disk, network, and request queues.
- Latency p50/p95/p99, timeouts, and rejections.
- Useful completions vs. total requests.

**Recovery**

- Time broker/dependency becomes healthy.
- Time clients return to READY.
- Time of first successful business request.
- Connection ramp-up and probe rates.
- Backlog size, oldest age, and drain rate.
- Time until SLIs/SLOs stabilize.

Traces should link logical operations to each attempt and wire request. Use operation IDs in traces/logs rather than high-cardinality metric labels. Record retry reason, attempt number, deadline remaining, and terminal outcome; never log secrets or sensitive payloads.

## 17. Evaluation Criteria

A protective configuration passes when:

- Peak retry rate and peak concurrency remain below configured limits.
- Request amplification stays within acceptable thresholds.
- Backoff/jitter disperses retries instead of forming large synchronized clusters.
- Retry budgets curb retry load when dependencies cannot serve.
- Deadlines and cancellation stop useless requests from continuing.
- Circuit breakers/load shedding protect dependencies and local resources.
- New requests and retries are served per priority policy.
- Recovery surges ramp up cleanly without overloading the dependency a second time.
- Backlogs drain within target times without degrading downstream.
- Logical operations finish accurately; no lost or duplicated business effects.
- SLIs/SLOs, latencies, and error budgets return to target zones.

FAIL if retries breach hard capacity limits, form unbounded loops, continue past deadlines/cancellations, lose or duplicate data, or prevent the dependency from recovering. INCONCLUSIVE if load generators, telemetry, or fault controllers are insufficiently reliable to verify peaks and outcomes.

Do not conclude a pass solely because retry rates dropped. If retries are blocked while useful completion also drops to zero, the system protected the dependency yet failed business goals. Evaluate availability, correctness, and recovery simultaneously.

## 18. Common Design and Testing Mistakes

- Using fixed backoff for simultaneously starting clients.
- Assuming exponential backoff automatically eliminates synchronization.
- Adding jitter at one layer while missing hidden retries in another layer.
- Setting local retry budgets without summing cluster-wide totals.
- Resetting full timeouts for every attempt or service hop.
- Retrying permanent errors like wrong credentials or invalid schemas.
- Failing to cancel retries when the caller cancels.
- Leaving concurrency and buffers unbounded.
- Letting all clients run HALF-OPEN probes simultaneously.
- Flushing the entire backlog the instant a dependency becomes healthy.
- Counting attempts without counting wire requests and business effects.
- Measuring only average retry rate while ignoring peak attempts/second.
- Testing with a single client, hiding herd behavior.
- Failing to check duplicate side effects after response loss.
- Sharing the same jitter seed across all clients, keeping schedules synchronized.

## 19. Acceptance Checklist

- [ ] Inventoried retries across callers, services, SDKs, proxies, drivers, and schedulers.
- [ ] Logical operations, attempts, wire requests, and business effects distinguished.
- [ ] Max attempts and retry budgets have clear scopes, denominators, and windows.
- [ ] Backoff has appropriate caps and jitter.
- [ ] Retry distributions measured across multiple clients, including peak attempts/second.
- [ ] Overall deadlines propagated across layers.
- [ ] Cancellation stops backoff and new attempts.
- [ ] Permanent errors are not continuously retried.
- [ ] Concurrency, connections, queues, and buffers are bounded.
- [ ] Circuit breakers and load shedding protect dependencies.
- [ ] HALF-OPEN probes and reconnects are dispersed.
- [ ] Recovery surges and backlog drains ramp up smoothly.
- [ ] Idempotency protects write operations across attempts.
- [ ] Business effects and data reconciled after outages.
- [ ] Metrics/logs/traces suffice to pinpoint amplification and root causes.
- [ ] Stop conditions, fault rollback, and environment restoration defined.

Retries only improve reliability when they do not trigger a secondary outage caused by the repeated calls themselves. With multiple clients, inspect retry timing distributions, aggregate load across all layers, deadlines, retry budgets, concurrency, and post-recovery behavior. When jitter lowers peaks, budgets and breakers cap load, and idempotency protects data, systems survive transient errors without self-amplifying outages into retry storms.
