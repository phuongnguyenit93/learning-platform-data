# Failure Propagation Across Dependency Chains

## Lesson Objectives

In a distributed system, one failing component can degrade many other components that depend on it. A service that initially only responds slowly can cause callers to hold connections longer, retries to spike, workers and queues to fill up, and unrelated features to lose availability as well. This phenomenon of failures spreading from a single point across a dependency chain is called a *cascading failure*.

Reliability testing must identify propagation paths, amplification conditions, and isolation mechanisms to prove that a localized failure does not turn into a wide-scale outage. After this lesson, you will be able to:

- Explain how failures propagate through synchronous and asynchronous dependency chains.
- Identify amplification factors such as retry storms, mismatched timeouts, pool exhaustion, unbounded queues, and shared dependencies.
- Analyze critical paths, fan-out, indirect dependencies, and shared failure domains.
- Design fault injection tests to observe blast radius and the effectiveness of protective mechanisms.
- Evaluate timeouts, deadlines, circuit breakers, bulkheads, backpressure, load shedding, and fallbacks.
- Verify recovery using SLIs/SLOs, backlogs, data consistency, RTO, and RPO.

## 1. What Is a Cascading Failure?

A cascading failure occurs when an error or degradation in one component causes failures in dependent components, and secondary failures continue spreading. The initial component might only be slow or partially failing; upstream and neighboring components gradually exhaust resources or become unable to finish work.

A simple example:

1. Inventory Service starts responding slowly due to bottlenecked database queries.
2. Order Service waits longer for Inventory Service, causing in-flight requests to occupy workers and connections longer.
3. Callers time out and resend requests; Order Service receives extra load while old requests may still be running.
4. Worker pools and connection pools gradually fill up, and request queues grow.
5. Order Service responds slowly or rejects requests, even though it had no initial bug itself.
6. The gateway and other services also retry or time out, spreading the incident further.

The key point is that symptoms at an affected component can differ from the triggering root cause. Order Service's dashboard may show rising CPU, worker usage, and timeouts while the actual cause lies in Inventory Service or the database behind it.

### 1.1. Distinguishing Localized Failures and Cascading Failures

| Characteristic | Localized failure | Cascading failure |
|---|---|---|
| Scope | Mainly confined to one component or feature | Spreads to callers, other dependencies, or multiple business flows |
| Progression | Does not significantly degrade other components | Error rate and load may escalate over time |
| Symptoms | One dependency shows high error rate | Multiple services simultaneously show rising latency, timeouts, or queue depth |
| Resources | Other components still retain capacity | Pools, workers, threads, connections, or queues across multiple tiers are consumed |
| Expected response | Detect and recover the failing component | Isolate failure, shed/limit load, and protect healthy features |

An incident can propagate without every component stopping completely. Some features keep working while p99 latency spikes, background jobs slow down, or a subset of tenants cannot complete transactions.

### 1.2. Relationship Between Fault, Error, and Failure

- **Fault:** the triggering cause, such as an overloaded database, packet loss, or a misconfigured timeout.
- **Error:** an internal incorrect state, such as an exhausted pool, an unboundedly growing queue, or a lagging replica.
- **Failure:** observable behavior breaching the contract, such as request timeouts, unsynchronized data, or incomplete transactions.

One fault can generate multiple errors and failures across different layers. When analyzing a cascading incident, trace this chain instead of fixing only the component firing the loudest alerts.

## 2. Reading Propagation Paths on a Dependency Map

To see where an incident can travel, start with component, call-path, and data-flow diagrams. On each edge in the diagram, record call direction, protocol, timeout, retry, concurrency limit, and behavior when the dependency is unavailable.

### 2.1. Sequential Dependency Chains

```mermaid
flowchart LR
    U[Client] --> G[API Gateway]
    G --> O[Order Service]
    O --> I[Inventory Service]
    I --> D[(Inventory DB)]
    O --> P[Payment Service]
    P --> PG[Payment Provider]
```

In a sequential flow, each call can stretch total processing time. If Order Service calls Inventory and then Payment, end-to-end duration approaches the sum of step durations plus overhead. If an earlier step nearly exhausts the deadline, subsequent steps may lack enough time to finish.

### 2.2. Fan-Out and Fan-In

A request can call multiple dependencies in parallel and wait to aggregate results. If all branches are mandatory, the slowest branch can dictate response time. If one branch fails, the entire request may fail even though the remaining branches finished.

```mermaid
flowchart TD
    A[Dashboard API] --> B[Profile Service]
    A --> C[Balance Service]
    A --> D[Transaction Service]
    B --> E[Aggregate response]
    C --> E
    D --> E
```

When mapping fan-out, identify which branches are mandatory, which can be skipped or served from cache, maximum wait time, and how running branches are canceled once the caller's deadline expires.

### 2.3. Shared Dependencies

One component can serve multiple services. If a shared database, identity provider, DNS, broker, or gateway experiences an outage, multiple business flows can suffer simultaneously.

For example, Order Service and Billing Service may be independent at the application tier yet both call the same Identity Provider for tokens. When the Identity Provider slows down, both services experience rising timeouts. This is a shared dependency domain that must appear on the map.

### 2.4. Dependency Cycles

If A calls B, B calls C, and C calls A back, an incident can create wait cycles, retry loops, or resource deadlocks. Dependency cycles make recovery ordering hard to determine and can cause application-level deadlocks. Inspect reverse-call edges, callbacks, feedback events, and retry mechanisms that could form loops.

## 3. Incident Amplification Mechanisms

### 3.1. Rising Latency Increases Concurrent In-Flight Requests

When requests arrive faster than they complete, concurrent in-flight requests grow. Little's Law describes this relationship in steady state:

\[
L = \lambda W
\]

Where:

- `L` is the average number of items in the system.
- `λ` is the arrival rate (requests/second).
- `W` is the average time an item spends in the system.

For example, if a system receives 200 requests/second and average processing time is 0.2 seconds, average in-flight requests are roughly 40. If processing time jumps to 2 seconds while arrival rate stays constant, that number rises to roughly 400. If worker or connection pools only hold 150 concurrent requests, the system begins queuing, rejecting, or timing out.

This is an intuitive steady-state model. During sustained overload, where arrival rate exceeds completion rate, queues keep growing and steady-state assumptions no longer hold.

### 3.2. Retry Storms and Load Amplification

Retries can overcome transient errors, yet when many callers retry concurrently, a weakened dependency receives extra traffic right when it needs relief.

For example, 1,000 initial requests timing out with each caller retrying 3 times can generate up to 3,000 additional attempts if all retries are sent. In practice, actual sent volume depends on retry policy, error timing, and whether callers cancel operations.

Factors making retries dangerous:

- Unbounded retry counts or total retry duration.
- Immediate retries without backoff and jitter.
- Multiple layers retrying simultaneously, compounding attempts at each tier.
- Retrying non-idempotent write operations, causing duplicate transactions.
- Retrying unrecoverable errors such as invalid input or denied permissions.

Use maximum attempt limits, exponential backoff, jitter, overall deadlines, retry budgets, and rules to retry only recoverable errors. For write operations, require idempotency keys or result-lookup mechanisms before re-executing.

### 3.3. Timeouts That Do Not Cancel Server-Side Work

A caller-side timeout only caps how long the caller waits. If cancellation is not propagated downstream, the server or dependency can continue processing after the caller has given up. This creates orphaned work, holds resources, and can commit data after the user already retried the operation.

Propagate deadlines or cancellation signals across tiers, check cancellation state at safe checkpoints, and define operation outcomes when timeouts happen close to commit time.

### 3.4. Resource Exhaustion and Unbounded Queue Growth

A slow dependency can force callers to hold connections, threads, workers, or semaphores longer. When pools fill up, new requests cannot start even if CPU utilization is well below 100%.

Unbounded queues mask overload for a while: the system keeps accepting requests as wait times and memory climb. Once queues fill or processes run out of memory, multiple features can crash together.

Metrics to monitor:

- In-flight request counts and resource hold times.
- Connection/worker pool utilization and wait counts to acquire connections.
- Queue depth, oldest item age, and enqueue/dequeue rates.
- Memory, file descriptors, thread counts, and open connections.
- Completion throughput versus ingress rate.

### 3.5. Shared Dependencies and Concurrent Failures

A shared dependency can degrade multiple services simultaneously. If each service retries independently, total load hitting the dependency grows even larger. This is why failures must be evaluated across the dependency graph and failure domains, not merely per standalone service.

## 4. Call-Chain Depth and Time Budgets

### 4.1. End-to-End Deadlines

A journey has an overall deadline, while each call has its own timeout. Step timeouts must fit within the remaining time budget. If every tier independently sets a timeout longer than the caller's deadline, requests keep executing even after results are no longer useful.

For example, if the end-to-end deadline is 2 seconds, authentication takes 200 ms, and inventory takes 1 second, only 800 ms remains for writing data and returning the response, excluding overhead. Allocate budgets based on latency distributions and each step's criticality.

For sequential calls, total latency approximates the sum of step durations. For parallel calls, wait time typically depends on the slowest branch plus overhead. Optional branches can use shorter timeouts or fallbacks to avoid stretching the whole request.

### 4.2. End-to-End Availability

If a feature requires all mandatory dependencies to work, end-to-end availability can be lower than any single component's availability. When dependencies are independent and all mandatory, completion probability can be estimated as the product of readiness probabilities:

\[
A_{e2e} \approx \prod_{i=1}^{n} A_i
\]

For example, three mandatory dependencies each with 99.9% availability yield an estimate of:

\[
0.999^3 \approx 99.7003\%
\]

This is only an estimate when failures are independent and success definitions align. In practice, failures can correlate through shared zones, networks, DNS, credentials, or platforms. When optional dependencies, fallbacks, or asynchronous processing exist, the product formula cannot be applied mechanically.

## 5. Mechanisms to Prevent Failure Propagation

No single mechanism solves every failure mode. Combine multiple layers of defense and test their behavior under dependency degradation.

### 5.1. Timeouts and Deadline Propagation

- Set per-call timeouts matching requirements and real latency distributions.
- Propagate remaining deadlines down to dependencies so lower tiers know how much processing time remains.
- Cancel unnecessary work if cancellation is safe.
- Avoid timeouts that are too long (holding resources indefinitely) or too short (dropping valid requests).

### 5.2. Circuit Breakers

A circuit breaker tracks errors or timeouts and pauses calls to a dependency when thresholds are breached. Common states:

- **Closed:** lets requests pass and monitors outcomes.
- **Open:** blocks calls for a period, failing fast or triggering a fallback.
- **Half-open:** permits a few probe requests to verify whether the dependency has recovered.

Testing must verify trip thresholds, open-state duration, half-open probe counts, behavior when the dependency keeps failing, and close conditions. A circuit breaker does not fix a dependency; it stops callers from adding more load and protects caller resources.

### 5.3. Bulkheads

Bulkheads partition connection pools, workers, or concurrency limits by dependency or feature group. When one dependency slows down, it consumes only its allocated share, leaving capacity for other flows.

For example, Search Service and Checkout Service use separate pools when calling Recommendation Service. If Recommendation slows down, Checkout does not starve Search of connections, or vice versa.

Testing must prove concurrency limits hold, pools are not unexpectedly shared, and independent flows still meet targets when one branch is faulted.

### 5.4. Backpressure and Bounded Queues

Backpressure slows or rejects incoming work when ingress exceeds processing capacity. Queues must have capacity limits and explicit full-queue policies: reject, apply quotas, spill to durable storage, or route to an alternate path if the business allows.

Never simply raise queue sizes to hide missing capacity. Monitor backlog age and processing speed; if arrival rate still exceeds completion rate, queues will keep growing regardless of higher limits.

### 5.5. Load Shedding and Feature Prioritization

Load shedding deliberately drops part of the load near saturation to preserve critical features. Requests can be prioritized by business value, tenant, operation type, or deadline.

Policies must be transparent and measurable: which requests are rejected, at what rate, what response is returned, and whether callers retry. If shedding happens early yet callers immediately retry, the system can still amplify load.

### 5.6. Fallbacks and Graceful Degradation

Fallbacks let a feature keep operating in a limited fashion when a dependency is unavailable. For example, a dashboard can use the most recent cached data for an optional widget.

Fallbacks must fit data semantics:

- Display update timestamps and data freshness limits.
- Do not use stale cache for operations requiring the latest balances or inventory unless business rules allow.
- Do not confirm write transactions before durable commits exist.
- Record degraded state clearly so telemetry and users recognize it.

## 6. Designing Cascading Failure Tests

Every test must start with a measurable hypothesis, select a fault injection point, and define the expected propagation path. Never merely inject a fault and stare at an overall dashboard.

### 6.1. Preparing the Map and Baseline

1. Pick a critical feature and draw dependencies to mandatory components.
2. Record timeouts, deadlines, retries, pools, queues, circuit breakers, and fallbacks on each edge.
3. Define fault injection points, blast radius, and flows that must keep running.
4. Run representative background load and record baselines for availability, latency, throughput, pools, and queues.
5. Verify logs, metrics, traces, and correlation IDs suffice to follow requests across tiers.

### 6.2. Selecting Faults by Escalation Level

| Level | Fault injection | Purpose |
|---|---|---|
| 1. Mild degradation | Increase latency or fail a small percentage of requests to one dependency | Verify timeouts and retries |
| 2. Prolonged degradation | Keep dependency slow long enough to pressure queues and pools | Verify backpressure and bulkheads |
| 3. Outage | Make dependency unresponsive or stop an instance | Verify circuit breakers and failover |
| 4. Combined faults | High load combined with a slow dependency or stopped replica | Verify interactions and blast radius limits |
| 5. Recovery | Remove fault while backlogs and in-flight states still exist | Verify draining, consistency, and stable recovery |

Advance to the next level only after the current level yields results and data is reconciled. Severity must match the test environment and approved stop conditions.

### 6.3. Example: Slow Inventory Service Degrading Order Service

Suppose Order Service calls Inventory Service synchronously before creating orders. The team wants to verify whether circuit breakers and bulkheads stop the failure from spreading.

**Hypothesis:** When Inventory Service latency rises, Order Service rejects inventory-dependent operations in a controlled manner; independent flows keep working; worker pools do not exhaust; no duplicate orders or corrupt inventory state occur.

**Scenario:**

1. Run steady background load and record p95/p99, request rate, worker pool, connection pool, queue depth, and error rate.
2. Inject latency into Inventory Service scoped to the test tenant.
3. Observe when Order Service times out, retry counts, and circuit breaker state.
4. Send requests to a flow independent of Inventory to verify bulkhead isolation.
5. Hold the fault long enough to confirm queues do not exceed bounds and load shedding activates if configured.
6. Remove the fault, track circuit breaker half-open/closed transitions, and track backlog drain rate.
7. Reconcile operation IDs to identify which timed-out requests committed, did not commit, or retried.

**Illustrative pass criteria:** circuit breaker opens at threshold; independent flow pool retains capacity; retries stay within budget; requests are rejected cleanly; no duplicate orders or wrong inventory records exist; end-to-end feature and backlog return to steady state within agreed SLO/RTO limits.

## 7. Observing and Identifying Root Causes

When multiple services fail together, determine which component initiated the issue and which were merely downstream victims. Combine three types of telemetry:

- **Metrics:** show trends and magnitude such as error rate, p95/p99, throughput, concurrency, queue depth, pool utilization, and retry rate.
- **Logs:** record events, circuit breaker states, timeouts, cancellations, connection errors, and operation IDs.
- **Distributed traces:** connect spans per request to reveal which dependency is slow, which branch retried, and where time is spent.

Record synchronized timestamps and end-to-end correlation IDs. When external dependencies lack tracing, document the observable boundary and use call timings, error codes, request IDs, or caller-side telemetry to narrow down scope.

### 7.1. Early Warning Indicators

| Metric | Warning sign | Investigation question |
|---|---|---|
| p95/p99 latency | Rises before error rate rises | Which dependency is consuming time? |
| In-flight requests | Climbs continuously | Are requests stalling at a slow dependency? |
| Pool utilization | Approaches ceiling | Which pool is exhausted and which flow holds it? |
| Queue depth/age | Grows rapidly or oldest message ages steadily | Does arrival rate exceed processing rate? |
| Retry rate | Jumps simultaneously across multiple tiers | Are nested or synchronized retries occurring? |
| Circuit breaker state | Multiple breakers open together | Is there a shared dependency or lower-tier root error? |
| Segmented error rate | One region/tenant/endpoint spikes abnormally | Are errors masked inside global averages? |

### 7.2. Separating Root Cause from Symptoms

Do not conclude Order Service is the root cause merely because it logs many timeouts. Trace spans and timestamps:

1. At which span do requests first slow down?
2. Did that dependency show rising latency or errors at the same time?
3. Do other callers of that dependency show similar symptoms?
4. Which pool or queue began filling up first?
5. Did retries add extra traffic to the dependency?
6. After the dependency recovered, which components still hold backlogs or error states?

A shared dependency can be the root cause even while many upstream services fire alerts simultaneously.

## 8. Evaluating Propagation Scope with SLIs/SLOs

Track each perspective separately so degradation is not overlooked:

- **Availability:** rate of valid business requests succeeding and duration the feature is unavailable.
- **Latency:** p50/p95/p99 of end-to-end requests and individual dependencies.
- **Throughput:** completion rate, not merely request ingestion rate.
- **Saturation:** pools, workers, CPU, memory, connections, and queues.
- **Correctness/consistency:** count of lost, duplicate, out-of-order, or unconverged operations.

SLOs must attach to specific features and measurement windows. For example, Order API might meet request availability yet still breach latency SLOs or consistency SLOs. A 2xx response is insufficient if the operation failed to commit or downstream data fails to converge within committed limits.

During cascading failures, error budgets can burn rapidly because multiple endpoints suffer together. Segment SLIs by business flow and dependency to see which features suffered hardest.

## 9. Verifying Recovery After Fault Removal

A cascading failure can continue hurting the system after the initial fault ends. Even when the dependency recovers, callers may still hold backlogs, stuck connections, open circuit breakers, or unsynchronized data.

### 9.1. Sequential Verification Steps

1. Confirm the fault has been cleared at the exact injection point.
2. Verify the dependency responds stably, not just on a single probe.
3. Verify circuit breakers transition through half-open and close per policy.
4. Confirm connection pools and worker pools release resources.
5. Track queue drain rate and oldest message age.
6. Inspect in-flight requests and operations that timed out on the caller.
7. Reconcile records, events, sequences, idempotency keys, and state across systems.
8. Run end-to-end transactions to confirm features return to steady state.

### 9.2. RTO and RPO

- **RTO (Recovery Time Objective):** maximum acceptable time for the business to restore a feature.
- **RPO (Recovery Point Objective):** maximum acceptable data loss interval, measured by recoverable data point.

Measure RTO from the agreed incident start marker until end-to-end transactions reach steady state. Do not stop the clock the instant a dependency responds or a process boots. Measure RPO using timestamps or sequences of the latest completely and validly recovered data compared against a reference marker.

### 9.3. Data and Backlog Verification

For asynchronous flows, reconcile counts of emitted, received, processed, and acked events. Check dead-letter queues, retries, and replays. For transactional data, use operation IDs, unique keys, transaction logs, or checksums to find missing/duplicate records. Under eventual consistency, measure convergence time and compare against defined limits.

## 10. Stop Conditions and Safety Boundaries

A cascading failure test must have clear stop thresholds before injecting faults. Halt or remove the fault when:

- Error rate, latency, or queue depth exceeds approved safety thresholds.
- Pools or resources approach limits that could crash the environment.
- Signs of data loss, irreconcilable duplicates, or split-brain appear.
- The fault leaks beyond the selected tenant, region, instances, or dependency.
- Critical telemetry drops out, preventing the team from assessing impact.
- The system fails to recover within the defined maximum time.

Before running, assign an owner, emergency kill switch, fault-removal steps, and recovery plan. Execute only in authorized environments and scopes; never escalate faults when current results already cross stop criteria.

## 11. Scenario and Results Recording Template

```text
Scenario name:
Related feature and SLO:
Dependency diagram/path:
Suspected root dependency:
Injected fault:
Scope and blast radius:
Background load:
Timeout/deadline/retry policy:
Pool/queue limits:
Circuit breaker/bulkhead/backpressure/fallback:
Fault start and active timestamps:
Metrics before, during, and after fault:
Observed propagation path:
Root cause and secondary symptoms:
Did any stop condition trigger:
Stable recovery timestamp:
Reconciled backlog and data:
Measured RTO/RPO:
Results vs. SLIs/SLOs:
Logs, metrics, traces, and operation IDs:
Remaining risks:
```

## 12. Common Mistakes

- **Faulting one service and watching only error rate:** missing propagation paths to callers and other dependencies.
- **Monitoring only CPU:** missing exhausted connections, workers, threads, or queues.
- **Retrying at multiple tiers without a shared budget:** multiplying attempts and load on a weak dependency.
- **Not propagating timeouts downstream:** callers give up while servers keep holding resources or commit late.
- **Using unbounded queues:** delaying overload symptoms and creating unrecoverable backlogs.
- **Testing only circuit breaker opening:** skipping half-open, recovery, and post-close load behavior.
- **Assuming fallbacks are always safe:** stale cache data can corrupt business decisions.
- **Checking only the first component to recover:** overlooking queues, divergent data, and callers still holding error state.
- **Failing to segment telemetry:** an outage in one tenant or region gets hidden inside global averages.

## 13. Completion Checklist

- [ ] Dependency paths and critical paths for key features have been identified.
- [ ] Shared dependencies, call cycles, and common failure domains are marked.
- [ ] Retry storms, timeout mismatches, pool exhaustion, and queue buildup risks are identified.
- [ ] Timeouts, deadlines, retry budgets, and cancellation behavior are documented.
- [ ] Circuit breakers, bulkheads, backpressure, load shedding, or fallbacks are tested where applicable.
- [ ] Availability, latency, throughput, saturation, and correctness/consistency are monitored.
- [ ] Triggering root cause and secondary symptoms are identified via traces/logs/metrics.
- [ ] Queue drain, in-flight request state, and data are checked after fault removal.
- [ ] RTO/RPO are measured against clear markers and end-to-end transactions are verified.
- [ ] Stop conditions, test scope, and reproducible evidence are documented.

Cascading failures typically form when a localized error combines with long wait times, uncontrolled retries, shared resources, or unbounded queues. Mapping dependencies, testing isolation mechanisms, and verifying recovery down to the data layer help teams prove the system can keep critical features running when one component fails.
