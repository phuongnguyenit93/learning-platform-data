# Building Degradation Modes When Resource Thresholds Are Exceeded

An application does not always have enough CPU, heap, threads, connections, or network capacity to serve every feature simultaneously. When load surges or a dependency slows down, queues and pools can fill; requests retain resources longer; GC, timeouts, and retries increase; and secondary features continue consuming capacity needed by core business operations. If the application still attempts to run every feature as normal, a single bottleneck can bring down the entire process or service.

A **degradation mode** is a predefined set of behaviors enabling an application to shed less critical work when resources approach saturation. The application can temporarily disable expensive features, reduce response quality, defer background tasks, cap concurrency, or reject requests fast when insufficient capacity remains. The goal is to keep critical business flows operating within safe limits while creating conditions for the system to recover.

Degradation modes must rely on saturation signals, have explicit levels and priority ordering, transition with hysteresis, protect reserved capacity, and follow a recovery procedure. A single CPU or heap threshold is not enough to govern all behaviors. You must simultaneously evaluate queue wait, latency, pool pending counts, GC, timeouts, dependency errors, and queued work age.

## Learning Objectives

After completing this lesson, learners can:

- Explain why an application needs degradation modes when resources approach saturation.
- Distinguish utilization, saturation, exhaustion, and request-level symptoms.
- Choose appropriate metrics for CPU, heap, threads, connection pools, queues, file descriptors, and sockets.
- Design NORMAL, DEGRADED, CRITICAL, and RECOVERING levels.
- Configure trigger thresholds, recovery thresholds, dwell times, and hysteresis.
- Classify features by business criticality and resource cost.
- Select degradation actions such as disable, defer, shed, coalesce, cache, or fallback.
- Isolate resources via bulkheads, separate pools, quotas, and concurrency limits.
- Protect capacity for core requests and recovery paths.
- Avoid retry storms, unbounded queues, and data-corrupting degradation.
- Implement a safe state controller in Java applications.
- Monitor states, mode transition reasons, and the effectiveness of each policy.
- Test overload, dependency failures, recovery, and oscillation around thresholds.

## 1. Why Are Degradation Modes Needed?

Runtime resources are finite. A single request can simultaneously use multiple resource types:

- CPU to parse, serialize, compute, and encrypt.
- Heap to retain request contexts, object graphs, responses, and cache entries.
- Threads or virtual threads to execute or wait on work.
- DB connections to execute transactions.
- Sockets and HTTP connections to call dependencies.
- File descriptors to open files, pipes, and sockets.
- Queue slots and buffers to hold waiting work.

When a resource nears its limit, wait times usually rise before the system reports explicit errors. For example, a DB pool may still have a few connections while pending acquisitions surge; CPU may not hit 100%, yet cgroup throttling and run queues push latency up; heap may not hit OOM, yet a high live set keeps GC running continuously.

Without a degradation policy, the system can follow this chain:

~~~mermaid
flowchart TD
    A[Traffic or dependency cost rises] --> B[Resource saturation]
    B --> C[Queue and wait time increase]
    C --> D[Requests retain resources longer]
    D --> E[Timeouts and retries increase]
    E --> F[More work reaches saturated resources]
    F --> G[Service-wide failure]
~~~

Degradation modes break this feedback loop by shedding new work, prioritizing core flows, and freeing capacity.

### Degradation Differs from Crash Recovery

- **Degradation:** the application proactively reduces partial functionality while still able to serve safely.
- **Fail-fast:** early rejection of work that cannot finish within its deadline or lacks remaining capacity.
- **Failover:** shifting traffic to another instance, replica, or dependency.
- **Recovery:** restoring features after saturation signals drop steadily.
- **Crash recovery:** restarting the process or recovering data after the process has stopped.

Degradation can work alongside failover and fail-fast, but does not replace them.

## 2. Utilization, Saturation, and Exhaustion

These three concepts answer different questions.

| Concept | Meaning | Example |
|---|---|---|
| Utilization | Percentage of a resource currently in use | CPU usage 75%, heap used 70% |
| Saturation | Demand exists that must wait or gets throttled | DB pool pending rising, long executor queues |
| Exhaustion | No capacity left to allocate or proceed | Pool acquire timeouts, queue full, FD limit |

High utilization is not always an incident. 90% CPU can be efficient utilization if latency and queues stay stable. Conversely, 50% utilization can still cause failures if a small pool has run out of slots or a hot partition is congested.

Choose thresholds based on saturation and SLOs, not utilization percentages alone.

### Signals to Combine

- Resource utilization.
- Queue depth and oldest queue age.
- Wait/acquisition latency p95/p99.
- Timeout and rejection rates.
- Error rates per dependency.
- Successful throughput.
- GC pauses, allocation rate, and live set.
- Retry rate and in-flight work.
- Processing time of critical requests.

A single signal can trigger emergency protection, but normal mode transitions should require sustained duration or multiple confirming signals to avoid reacting to brief spikes.

## 3. Measuring the Right Saturated Resource

### CPU

Monitor:

- Process/container CPU usage.
- CPU throttled time or throttled periods in cgroups.
- Run queues and runnable threads if exposed by the platform.
- CPU time by operation or endpoint.
- Throughput and latency as CPU rises.

Low host CPU usage does not prove a container still has capacity. A container can be quota-limited and throttled while the host stays idle.

Do not use CPU percentage as the sole signal. Combine throttling, runnable backlogs, request latency, and queue age.

### Heap and Garbage Collection

Monitor:

- Heap used/committed/max.
- Post-GC live set where measurable.
- Old-generation occupancy.
- Allocation rate.
- Promotion rate.
- GC pause p95/p99 and concurrent GC CPU.
- Direct buffers/native memory and process RSS.

High heap usage right before GC is not necessarily dangerous. Steadily rising post-GC live sets, near-full old generation, or prolonged GC pauses matter far more.

If the process is nearing OOM, do not wait for multiple scrape cycles before entering CRITICAL. Provide early protection thresholds and a low-allocation emergency path.

### Platform Threads and Virtual Threads

Monitor:

- Platform thread count.
- Runnable/blocked/waiting threads.
- Executor active count and queue depth.
- Task rejections.
- Thread dumps when hangs are suspected.
- Virtual thread count and blocking operations.

Virtual threads lower thread-waiting costs, but do not increase DB connections, sockets, CPU, or downstream capacity. One million virtual threads can still block together on a pool of a few dozen connections.

### Connection Pools

Monitor:

- Active/idle/max connections.
- Pending borrowers.
- Acquire wait p95/p99.
- Acquire timeouts.
- Connection checkout duration.
- Query/transaction duration.
- Validation failures and connection creation rates.

High active pool count alone does not confirm overload. Pending waiters and acquire latency show much more clearly that demand exceeds capacity.

### Queues and Pending Work

Monitor:

- Queue depth/capacity.
- Oldest item age.
- Enqueue/dequeue rates.
- Rejection/drop counts.
- Estimated queued bytes.
- Processing time and queue wait.
- Tasks still in the queue whose deadlines have already expired.

A queue may not be full yet while oldest age already exceeds business deadlines. In that case, evict expired work or reduce intake rather than keeping payloads around.

### File Descriptors and Sockets

Monitor:

- Open FDs versus process limits.
- Socket counts and connection states.
- Connection creation/close rates.
- `TIME_WAIT`/`CLOSE_WAIT` where relevant to the OS.
- Accept backlogs and connect failures.
- File/socket open failures.

Do not wait for "Too many open files" errors before switching modes. Rapidly climbing FDs or unclosed sockets may indicate leaks.

## 4. Establishing Baselines and Thresholds

Do not apply a generic percentage across every service. Thresholds must reflect normal load, peak traffic, real resource limits, SLOs, and system response time.

Process:

1. Measure baselines at steady state and peak load.
2. Find the inflection point where queue wait/latency begins rising rapidly.
3. Identify physical limits or process/container quotas.
4. Measure the lead time from alert to resource exhaustion.
5. Set DEGRADED thresholds early enough to shed load before CRITICAL.
6. Set recovery thresholds lower than trigger thresholds.
7. Run load tests to validate thresholds and actions.

### Example Initial Thresholds

| Signal | Example DEGRADED | Example CRITICAL | Example Recovery |
|---|---:|---:|---:|
| Container CPU throttling | > 10% for 2 minutes | > 35% for 30 seconds | < 5% for 3 minutes |
| Heap live set / max | > 75% | > 88% | < 68% |
| DB pool pending | > 5 borrowers or acquire p95 > 100 ms | Acquire timeouts rising | Pending = 0 and p95 < 50 ms |
| Executor queue | > 70% capacity | > 95% or rejections | < 40% |
| Queue oldest age | > 50% of processing deadline | > 100% of deadline | < 30% of deadline |
| FD usage | > 70% of limit | > 90% | < 60% |

These values are starting examples for measurement. Never copy them straight into production. A service with a 20-connection pool and one with a 500-connection pool require different borrower thresholds. Tune against load and recovery capacity.

### Combine Signals Without Masking Bottlenecks

You can take the highest severity across resources:

\[
ModeSeverity = \max(CPUSeverity, HeapSeverity, PoolSeverity, QueueSeverity, FDSeverity)
\]

This prevents low CPU from masking an exhausted DB pool. Some policies may require two signals above threshold to enter DEGRADED, yet hard limits like imminent OOM heap, pool acquire timeouts, or full queues must still engage protection immediately.

## 5. Designing Degradation Levels

A simple state machine:

| Mode | Goal | Behavior |
|---|---|---|
| NORMAL | Full service | Standard features and baseline concurrency |
| DEGRADED | Early load reduction | Disable secondary work, lower concurrency, use safe cache/fallbacks |
| CRITICAL | Protect core paths | Admit only essential operations, reject the rest early |
| RECOVERING | Controlled return | Re-enable incrementally, keep low caps, monitor response |

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> DEGRADED: sustained saturation
    DEGRADED --> CRITICAL: hard limit or worsening saturation
    CRITICAL --> RECOVERING: all critical signals below recovery threshold
    RECOVERING --> DEGRADED: saturation returns
    RECOVERING --> NORMAL: stable below recovery threshold
    DEGRADED --> RECOVERING: stable improvement
~~~

### NORMAL

- All features enabled per policy.
- Baseline concurrency and admission.
- Cache freshness meets business requirements.
- Background jobs run within quota.
- Metrics continue being collected.

### DEGRADED

- Pause or reduce frequency of non-essential tasks.
- Disable expensive features like recommendations, enrichment, or previews.
- Use caches/fallbacks within freshness limits.
- Reduce payloads, result counts, or detail levels if the contract allows.
- Lower concurrency to saturated dependencies.
- Early-reject low-priority requests or infeasible deadlines.

### CRITICAL

- Keep only core operations and health/control paths.
- Accept no new background or batch work.
- Fail-fast non-essential requests.
- Strictly cap in-flight work.
- Stop retries to saturated dependencies.
- Use proven fallbacks; do not trigger fallbacks consuming the same resource.
- Protect memory/CPU needed for cleanup, metrics, and shutdown.

### RECOVERING

- Do not re-enable all features at once.
- Step up concurrency in small increments.
- Re-enable background jobs within quotas.
- Keep circuit breakers/bulkheads active until dependencies stabilize.
- Monitor queue age, pool pending, error rates, and latency.
- Fall back to DEGRADED if signals worsen again.

## 6. Hysteresis and Dwell Times

If degradation triggers at 80% and recovers immediately below 80%, the mode can oscillate continuously around the threshold. Every mode flip toggles features, alters concurrency, and destabilizes the system.

Hysteresis uses two thresholds:

- A higher entry threshold.
- A lower exit threshold.

Example:

- Enter DEGRADED when queue > 70% for 3 consecutive windows.
- Start recovery only when queue < 40% and oldest age is safe for 5 minutes.
- If queue exceeds 70% again, cancel recovery immediately.

Beyond thresholds, use:

- Minimum dwell time: a mode must persist for a minimum duration before transitioning, except on hard limits.
- Recovery hold-down: require stable healthy signals before re-enabling.
- Consecutive windows: prevent single spikes from flipping modes.
- Cooldown: avoid toggling the same feature repeatedly.

Hard limits like imminent OOM or nearly exhausted FDs should not wait for multiple windows if delay risks killing the process.

## 7. Deciding Which Features to Retain

Before an incident, classify operations by business value and resource cost.

| Priority | Examples | Policy in DEGRADED | Policy in CRITICAL |
|---|---|---|---|
| P0 – Control | Health, shutdown, config, minimal telemetry | Keep | Keep minimal |
| P1 – Core | Login, critical business reads/writes | Keep with quota | Keep bounded |
| P2 – Important | Extended lookups, secondary updates | Reduce concurrency | May reject |
| P3 – Optional | Recommendations, enrichment, previews | Disable or cache | Disable |
| P4 – Background | Analytics, reports, batches, refreshes | Defer/pause | Pause |

Priorities must reflect real business value. Never let every endpoint label itself P0, or priority ceases to exist.

### Classifying by Resource Cost

Alongside priority, each operation should identify its primary resource consumption:

- CPU-heavy.
- Heap/bytes-heavy.
- DB-connection-heavy.
- Network fan-out-heavy.
- Long-running/background.
- Cheap/read-only/core.

A P1 request with fan-out across 20 dependencies may need special bounds when the network saturates. You can retain the operation while dropping non-essential enrichment.

### Prevent the Control Path from Being Blocked by Degradation

Health checks, metrics, shutdown signals, and mode configuration need small reserved capacity. If the health endpoint shares an executor filled with report jobs, the system may be marked unhealthy or fail to shut down cleanly.

## 8. Common Degradation Actions

### Disable

Temporarily switch off an optional feature via feature flags or central policy. Suitable for features that can be omitted without breaking core business logic.

### Defer

Move background work to a later time. Defer only if a bounded or quotaed durable queue exists; never shift into an unbounded in-memory queue.

### Shed

Early-reject requests lacking sufficient priority or remaining deadline. Return explicit statuses/errors so callers can handle them; never fake success.

### Coalesce

Merge identical requests into a single load/computation—such as single-flight for hot keys or cache refreshes. Bound waiter counts and wait durations.

### Cache/Fallback

Serve cached data or backup results when the primary source is slow. Define maximum stale age, versioning, and business conditions permitting staleness.

### Reduce Quality

Reduce result counts, detail, resolution, or processing steps. Do this only if the API contract permits and the response clearly indicates reduced results.

### Pause

Halt consumers/background schedulers or lower poll rates when downstreams saturate. Keep work in durable storage if possible.

### Reject/Fail Fast

Reject before allocating heavy resources. Do not admit requests into queues if deadlines have expired or expected queue age exceeds the deadline.

## 9. Resource-Specific Degradation Policies

A mode should not be just a single `degraded` boolean. Policies must know which resource is saturating to shed the right kind of load.

| Bottleneck | Preferred Actions | Avoid |
|---|---|---|
| CPU | Disable secondary compute, reduce fan-out/serialization, cap CPU concurrency | Adding retries or busy loops |
| Heap/GC | Bound payloads, curb cache admission, pause batches, shed allocation-heavy paths | Building large response/fallback objects |
| DB pool | Reduce DB concurrency, reject secondary queries, shorten transaction duration | Retrying pool acquisitions |
| Executor/thread | Bounded queues, admission control, reduce blocking tasks | Unbounded queues |
| Socket/FD | Reduce connection churn, close streams, bound outbound fan-out | Opening new connections unchecked |
| Network/dependency | Circuit breakers, rate limits, cache/fallbacks | Extra fan-out and hedging |
| Disk/file I/O | Pause exports/batches, cap file handles and I/O concurrency | Creating extra temporary files |

If multiple resources saturate simultaneously, apply combined policies by severity. Do not treat only the first detected resource if an action spikes another bottleneck.

## 10. Admission Control and Load Shedding

Admission control decides whether to accept a new operation. Decisions should occur before a request claims significant resources.

Factors:

- Current mode.
- Priority.
- Estimated resource cost.
- Remaining deadline.
- Tenant quota.
- In-flight counts/bytes.
- Dependency health.
- Queue capacity and oldest age.

Example logic:

~~~text
if request.isCancelled or request.deadlineExpired:
    reject(EXPIRED)

if mode == CRITICAL and request.priority > P1:
    reject(OVERLOADED)

if inFlightBytes + request.estimatedBytes > byteBudget:
    reject(CAPACITY)

if dependencyBreaker.isOpen and request.requiresDependency:
    useAllowedFallbackOrReject()

admit(request)
~~~

This is pseudocode. `estimatedBytes` must be validated against bounds and never blindly trusted from clients. Estimate server-side or enforce maximum payloads.

### Rejecting Early Beats Holding Hopeless Requests

If expected queue wait is 5 seconds while the request has 1 second of deadline left, enqueueing only holds payloads and contexts until timeout. Reject immediately or route to a durable async workflow if the contract supports it.

### Error Contract

When shedding load:

- Use consistent error codes/HTTP statuses.
- Provide appropriate retryability hints.
- Include `Retry-After` when safe retry timing is known.
- Never instruct callers to retry immediately.
- Never return fake success for unexecuted operations.
- Never expose internal details about resources or other tenants.

## 11. Isolating Resources with Bulkheads

Bulkheads partition capacity so one workload cannot consume another's resources.

Examples:

- Dedicated executors for core requests and background jobs.
- Dedicated DB pools for read-heavy and write-critical paths if database capacity allows.
- Dedicated semaphores per dependency.
- Per-tenant quotas.
- Dedicated queues by priority.
- Container or process CPU/memory limits.
- Dedicated network client pools for critical dependencies.

### Separate Pools Must Account for Total Capacity

Splitting pools creates no extra database capacity. If a DB handles only 100 connections, creating two 100-connection pools can send 200 connections to the backend. Total quotas must stay within the database budget.

### Bulkhead by Dependency

If a service calls A, B, and C:

- A has its own semaphore and timeout.
- B has its own pool and circuit breaker.
- C has lower concurrency matching its rate limit.

When B slows down, workers waiting on B must not take all workers needed by A and C.

### Bulkhead by Priority

Reserve a slice of capacity for P0/P1. Do not let P3/P4 consume every semaphore or connection pool slot before core requests arrive.

Reserved capacity must be sized realistically; over-reserving lowers utilization and throughput.

## 12. Bounding Concurrency and Queues

Concurrency limits control running operations. Queue limits control waiting operations. Bound both counts and bytes when payload sizes vary.

~~~mermaid
flowchart TD
    A[Incoming request] --> B[Priority admission]
    B --> C{Reserved capacity available?}
    C -- Yes --> D[Core worker]
    C -- No --> E{Optional capacity available?}
    E -- Yes --> F[Optional worker]
    E -- No --> G[Reject or defer by policy]
    D --> H[Release permit]
    F --> H
~~~

### Bounded Queues

- Size capacity from memory budgets and deadlines.
- Track oldest item age.
- Drop expired tasks before running.
- Reject or pause intake when full.
- Never use unbounded queues to hide worker shortages.

### Queue Age Matters More Than Depth Alone

A queue depth of 1,000 may be fine if workers drain quickly; a depth of 50 can be dangerous if each task takes 30 seconds against a 2-second deadline. Monitor depth, age, and service time together.

### Weighted Permits

If operations vary in cost, use weighted semaphores/quotas by estimated CPU units, bytes, or fan-out count. Cap maximum weight so one request cannot claim an unreasonable share of capacity.

## 13. Degradation Under CPU Saturation

When CPU is the bottleneck:

- Disable inline recommendations, ranking, or analytics.
- Reduce items to sort/transform.
- Reduce JSON expansion and response enrichment.
- Cap concurrency of CPU-heavy work.
- Pause non-urgent batches, compression, or report generation.
- Suppress debug/trace logging.
- Avoid rapid retries and polling busy loops.
- Reserve CPU headroom for event loops, cleanup, health, and control paths.

Do not lower concurrency blindly. If the workload is I/O-bound, reducing workers can hurt throughput while CPU sits idle. Check runnable queues, throttling, and per-operation CPU time before tuning.

### Beware of Logging During Incidents

Logging every retry or every shed request adds CPU, allocations, and I/O. Use rate-limited logging, aggregation, and counters. Do not turn off all error logs needed for investigation.

## 14. Degradation Under Heap/GC Saturation

When heap live set or GC pressure rises:

- Stop admitting oversized payloads.
- Lower concurrency of requests building large object graphs.
- Curb cache admission or lower cache budgets under safe policies.
- Pause reports/exports and batches.
- Bound response sizes and decompression.
- Avoid copying payloads multiple times.
- Skip optional enrichment early.
- Release streams, buffers, and references as soon as unused.

### Never Build Fallbacks More Expensive Than the Primary Request

If the service is short on heap, never allocate a huge JSON error response or serialize full diagnostic contexts. Use small, predefined, low-allocation responses.

### Heap Near OOM Requires Early Action

When the live set nears `Xmx`, CRITICAL mode must trigger before the process loses allocation capacity. Never wait for `OutOfMemoryError` to engage the controller. Use GC/heap metrics and allocation pressure for early detection.

### Off-Heap and Container Memory

Free heap does not mean free process memory. Direct buffers, native memory, metaspace, thread stacks, and socket buffers also count against container limits. Degradation must inspect RSS/container memory and `BufferPoolMXBean` when using off-heap memory.

## 15. Degradation Under Thread or Executor Saturation

Actions:

- Pause intake into full executors.
- Reject optional tasks.
- Separate executors for blocking I/O and CPU work.
- Limit concurrent blocking tasks.
- Cancel expired tasks before they start.
- Never submit retries into the same full queue.
- Enforce timeouts on locks, semaphores, and pool acquisitions.
- Inspect blocked threads and lock contention.

Virtual threads reduce thread creation costs, not dependency capacity. DB connections, remote concurrency, and queues must still be bounded.

### Do Not Use CallerRunsPolicy Blindly

`CallerRunsPolicy` can provide useful backpressure in some executors, yet if the caller is an event loop, broker thread, or HTTP acceptor, running blocking tasks on the caller can stall request intake. Pick rejection policies according to thread ownership.

## 16. Degradation Under Connection Pool Saturation

When DB or HTTP pools have pending borrowers:

- Lower concurrency on endpoints using that pool.
- Disable secondary queries and optional fan-out.
- Bound transaction durations.
- Early-reject requests without remaining deadlines.
- Serve caches with valid freshness on read paths.
- Open circuit breakers when dependencies are truly unhealthy.
- Do not retry pool acquisitions when the pool is saturated.
- Do not raise max pool size if the database/server lacks capacity.

### Do Not Hold Connections While Waiting on Secondary Features

Execute the core DB transaction, commit, and return the connection before calling secondary services whenever business rules allow. Avoid holding DB connections across long network waits.

### Connection Reserves

You can reserve quotas for critical operations, provided aggregate connections across all pools and replicas stay controlled. Separate pools help only when backend capacity is explicitly partitioned.

## 17. Degradation Under Network/Socket Saturation

Actions:

- Reduce outbound fan-out.
- Disable enrichment from optional dependencies.
- Cap response body bytes.
- Reduce connection churn via proper keep-alive/pooling.
- Close response bodies and streams per lifecycle.
- Cap sockets/connections per dependency.
- Pause large uploads/exports.
- Reduce polling and retries.
- Use controlled caches/fallbacks.

If FDs climb rapidly, check for leaks and connection lifecycle bugs. Degradation reduces intake, but does not substitute for closing leaked resources.

## 18. Fallbacks and Stale Caches Must Preserve Correctness

Fallbacks keep core paths alive when secondary dependencies fail, but require explicit contracts.

Examples:

- Product descriptions may use stale cache up to 10 minutes old.
- Recommendations may be skipped or return a default list.
- Analytics features may be deferred.
- Authorization must never use stale cache past freshness requirements.
- Balance/payment states must never be replaced with stale data if that could cause business errors.

### Fallback Classification

- **Exact fallback:** equivalent backup data meeting the correctness contract.
- **Stale fallback:** older data within maximum stale age.
- **Reduced response:** omits optional fields or features.
- **Unavailable:** rejects when a correct result cannot be returned.

Responses must indicate degradation whenever callers need to know content was omitted or stale. Never disguise stale results inside flows requiring fresh state.

### Fallbacks Must Not Call Failing Dependencies Again

A fallback calling the same DB/service through another path adds load. Audit the fallback's resource cost and dependency graph.

## 19. Multi-Tenancy and Fairness

One noisy tenant or client can consume most CPU, connections, and queues. Service-wide degradation then hurts healthy tenants as well.

Use:

- Per-tenant request rates.
- Per-tenant concurrency.
- Partitioned queues or weighted fair queues.
- Per-tenant byte/payload budgets.
- Quotas for background jobs.
- Priority classes with reserved capacity.
- Dedicated circuit breakers/quotas for tenant integrations where suitable.

Never create metric labels by raw tenant ID when cardinality is large. Use aggregation or bounded top-N reporting.

### Fairness and Priority

Priority should not mean one tenant always wins. Combine priority with quotas, weighted fair scheduling, and starvation protection. P3 work can be deferred, yet must not starve indefinitely once the system recovers.

## 20. Protecting the Control Plane and Reserve Capacity

In CRITICAL, the application still needs enough resources to:

- Return minimal health/status.
- Emit metrics and rate-limited logs.
- Receive shutdown signals.
- Close sockets and return connections.
- Roll back transactions.
- Complete cleanup.
- Run bounded recovery probes.

Reserve headroom for the control path. If every thread, queue, and connection goes to business traffic, the application may become unable to recover or shut down cleanly.

### Do Not Make the Degradation Controller Depend on Exhausted Resources

- Run monitors on a dedicated small-capacity scheduler/executor.
- Avoid large allocations during state transitions.
- Pre-build policy snapshots for fast reads.
- Never run JMX/heap dumps or heavy database queries per request to decide degradation.
- Never emit thousands of new metric label combinations on mode switches.
- Never flush caches or reconnect en masse the instant RECOVERING starts.

The control path also needs its own timeouts and failure handling.

## 21. State Controller: Deciding the Mode

The controller periodically ingests metric snapshots and decides the mode. The request path only reads the current mode/policy snapshot; it never recomputes all metrics per request.

A severity example:

~~~java
enum DegradationMode {
    NORMAL,
    DEGRADED,
    CRITICAL,
    RECOVERING
}

enum Severity {
    OK,
    WARNING,
    CRITICAL
}

record ResourceSignals(
    Severity cpu,
    Severity heap,
    Severity databasePool,
    Severity executorQueue,
    Severity fileDescriptors
) {
    Severity worst() {
        return java.util.stream.Stream.of(
            cpu, heap, databasePool, executorQueue, fileDescriptors
        ).max(java.util.Comparator.comparingInt(Severity::ordinal))
            .orElse(Severity.OK);
    }
}
~~~

This example uses records, requiring Java 16 or later. Severities must be computed from metrics normalized against real resource limits—such as heap warning from live set and GC, database warning from pending/latency, and queue warning from depth and age.

### Mode Transition Conditions

- NORMAL → DEGRADED: warning sustained across enough windows.
- DEGRADED → CRITICAL: hard limit or multiple critical signals.
- DEGRADED → RECOVERING: all key signals below recovery thresholds long enough.
- CRITICAL → RECOVERING: hard limits cleared and dependencies/queues stabilized.
- RECOVERING → NORMAL: incremental re-enablement stable long enough.
- RECOVERING → DEGRADED/CRITICAL: signals worsen again.

Modes should not rely solely on an average score. One exhausted pool may demand CRITICAL even while CPU and heap remain low.

## 22. Java: Policy Snapshots and Request Guards

A useful pattern is creating immutable policy snapshots per mode. The monitor updates the snapshot atomically; request handlers read it once at operation start.

~~~java
record DegradationPolicy(
    boolean recommendationsEnabled,
    boolean analyticsEnabled,
    boolean expensiveEnrichmentEnabled,
    int maxResults,
    int maxInFlight,
    boolean allowStaleCache
) {}

record RuntimeModeSnapshot(
    DegradationMode mode,
    DegradationPolicy policy,
    String reason,
    long changedAtEpochMillis
) {}
~~~

Request guard:

~~~java
RuntimeModeSnapshot snapshot = modeProvider.current();

if (snapshot.mode() == DegradationMode.CRITICAL
        && request.priority().isOptional()) {
    throw new ServiceOverloadedException();
}

if (!snapshot.policy().recommendationsEnabled()) {
    response.withRecommendationsSkipped();
} else {
    response.withRecommendations(loadRecommendations());
}
~~~

This is illustrative. `modeProvider.current()` should return an immutable snapshot from an `AtomicReference` or equivalent mechanism. Never mutate separate feature flags while a request is executing, or the request might read half of an old policy and half of a new one.

### Updating Snapshots Atomically

~~~java
private final AtomicReference<RuntimeModeSnapshot> current =
    new AtomicReference<>(initialSnapshot);

void publish(RuntimeModeSnapshot next) {
    current.set(next);
}

RuntimeModeSnapshot current() {
    return current.get();
}
~~~

Construct the complete snapshot before publishing. Only one controller or synchronized mechanism should decide transitions; avoid multiple monitors writing conflicting modes.

### Never Run Blocking Work in Mode Lookups

Mode lookup must be an atomic read or small cache access. Never query a database, remote JMX, or metrics backend on the request path to decide whether to degrade.

## 23. Applying Policies Without Breaking Semantics

When disabling or reducing a feature:

- Identify which fields are optional and which are mandatory.
- Preserve authentication, authorization, and validation.
- Never skip transaction invariants.
- Never return a success response if core side effects did not complete.
- Explicitly note omitted features if the API requires transparency.
- Preserve idempotency keys and correlation contexts.
- Never reorder events or alter business state outside the contract.

For instance, a product page can drop recommendations while returning product data. A payment operation must not skip mandatory fraud/risk checks just because CPU is high; instead, reject early or route to an approved path.

Degradation policies must be reviewed with business owners, not decided solely by the runtime team.

## 24. RECOVERING: Re-Enabling Incrementally

When metrics drop below recovery thresholds, do not jump straight to NORMAL if queues remain deep or a dependency only just recovered.

A recovery sequence:

1. Stop aggressive load shedding while keeping low quotas.
2. Re-enable one low-cost optional feature group.
3. Observe CPU, heap, queue age, and dependency latency.
4. Raise concurrency in small increments.
5. Re-enable background jobs in small batches.
6. Raise retry budgets only after dependencies stabilize.
7. Confirm error rates and p99 lie within SLOs.
8. Transition to NORMAL after the hold-down period.

### Avoiding Recovery Storms

If every instance opens cache refreshes, reconnects, retries, and consumer intake simultaneously, the dependency can overload a second time.

Add jitter to recovery probes, roll out across instances/partitions, and bound warm-up concurrency. Recovery is a load-bearing process, not flipping every switch at once.

## 25. Distinguishing Local Mode from Cluster Mode

One process may enter DEGRADED due to high local heap while other replicas remain healthy. Conversely, a shared dependency may require the entire cluster to throttle traffic.

You can combine:

- **Local mode:** reflects local heap, threads, FDs, executors, and pools.
- **Dependency mode:** reflects a dependency's health/capacity.
- **Cluster policy:** coordinates aggregate rate/concurrency across replicas.
- **Global emergency mode:** toggled by the control plane during widespread incidents.

Never let one local instance declare the entire cluster CRITICAL over a local leak. Conversely, never let every instance independently retry an outaged dependency without a shared budget.

### Aggregate Quotas Across Replicas

If each instance allows 100 concurrent outbound requests across 20 replicas, the dependency can see 2,000 requests. Local limits must translate into cluster budgets or per-replica shares.

During autoscaling, recalculate capacities so adding replicas does not inadvertently push more load onto an already saturated dependency.

## 26. Observability for Degradation Modes

Dashboards should display the current mode, reasons, and resource signals.

### Mode Transitions

- Current mode.
- Time in mode.
- Transition count.
- Transition reason/resource.
- Trigger and recovery thresholds.
- Policy version/config version.
- Manual override state and expiry.

### Resource Signals

- CPU usage/throttling.
- Heap live set/GC pauses/allocations.
- Thread/executor active/queue/rejections.
- DB/HTTP pool active/pending/acquire latency.
- Queue depth/oldest age/bytes.
- FD/socket usage.
- Container memory/RSS.

### Degradation Outcomes

- Requests admitted/rejected/deferred.
- Requests by priority.
- Feature disable/degrade counts.
- Stale cache served counts and ages.
- Fallback successes/failures.
- Suppressed retry counts.
- Background work paused/resumed.
- Core throughput and p95/p99.
- Error rates before/during/after degradation.

### Cardinality

Never put request IDs, raw keys, or user IDs into metric labels. Use standardized service, endpoint template, priority, resource class, mode, and reason labels. Store granular details in sampled, access-controlled logs/traces.

## 27. Alert on Impact, Not Mode Alone

DEGRADED mode is not necessarily an incident if policies are working and core SLOs still hold. Conversely, NORMAL mode alongside bad queue age and p99 indicates the controller is failing to detect saturation.

Alerts should examine:

- Core SLO violations.
- Prolonged CRITICAL mode.
- Unusually prolonged DEGRADED mode.
- Rapidly oscillating mode transitions.
- Rejection rates exceeding budgets.
- Rising queue oldest age.
- Stalled recovery progress.
- Fallback failures or stale ages exceeding limits.
- Unresponsive control paths.

Tie alerts to action runbooks. Avoid paging on every brief mode flip during a burst.

## 28. Manual Overrides and Feature Flags

Manual overrides help operators disable a feature before metrics trigger or hold degradation during an investigation.

Requirements:

- Authorization controls and audit logs.
- Reason/incident reference.
- Expiry or automatic time-to-live.
- Clear distinction between auto mode and manual override.
- Precedence rules for emergency overrides.
- Validation before publishing config changes.
- Rollback capability.

Never leave manual overrides active indefinitely without an owner. Never allow an override to force-enable a feature blocked by a hard safety limit.

## 29. Operational Runbook When Thresholds Are Exceeded

When a service transitions to DEGRADED or CRITICAL:

1. Identify which resource signal triggered the mode.
2. Check mode transitions and active policy version.
3. Compare core throughput, latency, and error rates before and after degradation.
4. Inspect queue age, pending acquisitions, and in-flight bytes.
5. Identify which feature or workload consumes the bottleneck resource.
6. Check retry amplification and downstream health.
7. Maintain or tighten load shedding if core SLOs remain degraded.
8. Do not raise pools/concurrency before verifying backend capacity.
9. If a leak exists, start cleanup/rolling restarts per runbook instead of merely raising thresholds.
10. When resources recover, use RECOVERING and restore features incrementally.
11. Confirm queue drain, p99, and dependency health before NORMAL.
12. Record triggers, duration, actions, and effectiveness to tune thresholds.

### Example: DB Pool Saturation

Symptoms:

- Active connections near max.
- Pending borrowers rising.
- Acquire p99 climbing.
- Core write latency rising.
- Reporting endpoints holding connections long.

Actions:

- Pause reports/exports.
- Limit concurrency of read-heavy endpoints.
- Ensure short transactions and early connection returns.
- Stop retrying pool acquisitions.
- Preserve quotas for core writes.
- Watch pending drop to 0 and acquire p99 fall.
- Re-enable reports only at low concurrency during RECOVERING.

### Example: Heap/GC Pressure

Symptoms:

- Rising post-GC live set.
- High old-gen occupancy.
- Rising GC pauses and concurrent GC CPU.
- Large-payload endpoints driving high allocation rates.

Actions:

- Reduce or reject large payloads.
- Pause exports/batches.
- Curb cache admission and refreshes.
- Disable optional enrichment.
- Keep fallback responses small.
- Capture heap/JFR diagnostics per runbook while headroom remains.
- Inspect leaks and retained object graphs.

## 30. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using CPU utilization alone | Misses saturated pools/queues | Measure saturation and wait times |
| One threshold for every resource | Triggers too early or too late | Baseline per resource and SLO |
| Flipping mode on a single spike | Mode oscillation | Consecutive windows and hysteresis |
| Using a single `degraded` boolean | Cannot distinguish severity levels | State machine with explicit policies |
| Disabling every feature together | Loss of core functionality | Priorities and dependency maps |
| Degrading while keeping unbounded queues | Heap keeps growing | Admission control and bounded queues |
| Fallback calling the same failing dependency | Amplifies load further | Audit fallback dependencies |
| Serving stale cache with no limit | Incorrect business data | Maximum stale age and versioning |
| Retrying when pools are exhausted | More waiters and load | Fail fast/backpressure |
| Splitting pools while raising total quotas | Backend overloads | Calculate total capacity |
| Using virtual threads to replace concurrency limits | Too many requests wait together | Bound downstream resources |
| Using `CallerRuns` on event loops | Stalls request intake path | Rejection policy matching thread owner |
| Failing to reserve control path capacity | Unable to serve health or shut down | Reserve headroom |
| All replicas recovering simultaneously | Recovery storm | Jitter and staged rollout |
| Manual overrides without expiry | Degradation left stuck on | Audit, owners, and TTLs |
| Alerting solely on mode | Noisy alerts or missed SLOs | Alert on impact and duration |
| Re-enabling features as soon as CPU drops | Queues/pools still unrecovered | RECOVERING gated on multiple signals |

## 31. Testing Degradation Modes

Do not test threshold math alone. Test end-to-end behavior when resources genuinely saturate.

### State Transition Tests

- NORMAL enters DEGRADED after sufficient warning windows.
- A brief spike does not flip mode.
- Hard limits immediately enter CRITICAL per policy.
- Hysteresis prevents rapid back-and-forth transitions.
- RECOVERING falls back to DEGRADED when signals worsen.
- Hold-down lasts long enough before returning to NORMAL.
- Manual overrides enforce expiry and audit logging.

### Resource Saturation Tests

- CPU throttling.
- High heap live set and allocation bursts.
- DB pool pending/exhaustion.
- Full executor queues.
- Near-limit FDs/sockets.
- Large payloads/decompression.
- Slow dependencies and connection resets.
- Queue oldest age exceeding deadlines.

### Behavior Tests

- P0/P1 retain reserved capacity.
- P3/P4 defer or reject per policy.
- Optional features disable while core results stay accurate.
- Fallbacks never call failing dependencies.
- Stale caches never exceed maximum age.
- Retries throttle when dependencies overload.
- Cleanup and shutdown still operate in CRITICAL.
- RECOVERING does not trigger reconnect/cache refresh storms.

### Load and Chaos Tests

- Ramp and burst traffic increases.
- Slow down one dependency while others remain healthy.
- Kill a replica while queues are deep.
- Restart multiple replicas in waves.
- Exhaust one pool while keeping other pools normal.
- Test multi-tenant noisy neighbors.
- Measure core SLOs, rejections, and resource headroom across every mode.

Set quantitative pass criteria: core p99, error rate, maximum heap, pool pending, queue age, mode transition time, and recovery time. Never mark a test as passed solely because the mode transitioned.

## 32. Design Checklist

- [ ] Every critical resource has utilization and saturation metrics.
- [ ] Thresholds are calibrated to quotas, baselines, and SLOs.
- [ ] Hard limits have a fast path into CRITICAL.
- [ ] Hysteresis, dwell time, and recovery hold-down exist.
- [ ] State machine defines explicit policies per mode.
- [ ] Operations are classified by priority and resource cost.
- [ ] P0/P1 have realistic reserved capacity.
- [ ] Admission control runs before allocating heavy resources.
- [ ] Queues bound count, bytes, and oldest age.
- [ ] Bulkheads isolate dependencies and workloads.
- [ ] Total pool quotas fit backend capacity.
- [ ] Fallbacks carry correctness/freshness contracts.
- [ ] Retries are throttled in DEGRADED/CRITICAL.
- [ ] Control plane and cleanup have reserved resources.
- [ ] Policy snapshots publish atomically.
- [ ] Manual overrides enforce auditing and expiry.
- [ ] RECOVERING restores capacity incrementally with jitter.
- [ ] Metrics expose transition reasons and outcomes.
- [ ] Alerts track core SLOs and time spent in modes.
- [ ] Load/chaos tests cover triggers, degradation, and recovery.

## Conclusion

Degradation modes keep critical business flows running when CPU, heap, threads, pools, queues, or networks near saturation. To achieve this, systems must measure saturation and wait times, calibrate thresholds against baselines/SLOs, classify operations by priority, and pick load-shedding actions tailored to the congested resource.

A state machine with hysteresis avoids oscillation; bulkheads, bounded queues, and admission control preserve capacity for core paths; fallbacks must respect freshness and correctness; retries must be throttled when dependencies overload. Controllers should publish policy snapshots atomically without relying on exhausted resources to operate.

When recovery signals stabilize, re-enable incrementally in RECOVERING, watch queues, latencies, and dependencies, and only then return to NORMAL. Degradation is useful only when core SLOs are protected, resource pressure genuinely subsides, and the system recovers without triggering a fresh wave of load.
