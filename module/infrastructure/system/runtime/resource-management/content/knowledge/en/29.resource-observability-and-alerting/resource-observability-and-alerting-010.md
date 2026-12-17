# Tracking In-Flight Requests, Timeouts, Cancellations, and Rejections

A dashboard that only displays successful request counts and average latency misses many forms of resource contention. Requests can sit in queues, wait for connections, run on workers, time out on the caller while backend operations continue running, or be rejected before acceptance. Each state consumes different resources and must be observed separately.

The key is separating the **request lifecycle** from the **operation lifecycle**. An HTTP request may finish with a 504 or a client disconnect while a database query, HTTP call, or submitted task keeps running. If you decrement the in-flight gauge as soon as the caller times out, the dashboard falsely shows an idle system even though threads, sockets, and connections remain tied up.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: managing application runtime resources across CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Learners control allocation lifecycles, configure timeouts, bound load, monitor JVM/container metrics, and resolve bottlenecks or leaks. The focus here is accurately measuring waiting/running requests, distinguishing timeouts from actual cancellations, detecting rejections, and tying those events to runtime resources.

## 1. Observing the Full Request Lifecycle

A request typically moves through these states:

~~~text
OFFERED
   |
   +---- admission denied ----------------> REJECTED
   |
   v
ADMITTED
   |
   v
QUEUED / WAITING FOR RESOURCE
   |
   v
RUNNING
   |
   +---- normal result -------------------> COMPLETED
   |
   +---- error ---------------------------> FAILED
   |
   +---- deadline exceeded --------------> TIMED_OUT
   |
   +---- client disconnect/cancel -------> CANCEL_REQUESTED
                                              |
                                              v
                                      TERMINATED or STILL_RUNNING
~~~

This is a conceptual observation model. A request can time out while queued, waiting on a pool, or running; cancellation can originate from client disconnects, deadlines, shutdowns, or operators. The branch from `CANCEL_REQUESTED` describes the cancelled operation's lifecycle; the HTTP request may already be terminal at timeout/disconnect while the operation stays in `STILL_RUNNING`. `CANCEL_REQUESTED` is an intermediate event/state—it does not by itself prove work has stopped.

### 1.1. Milestones to Record

| Milestone | Meaning | Related Resources |
|---|---|---|
| Offered | Request arrives at system | Ingress/network |
| Admitted | Request accepted | Admission slot |
| Queued | Waiting for worker or resource | Queue memory, request context |
| Started | Execution begins | Worker/thread, CPU |
| Waiting for pool | Waiting for connection/resource | Pending borrower, deadline |
| Dependency started | Operation dispatched downstream | Sockets, connections, downstream concurrency |
| Timeout observed | Caller/request deadline expired | Operations may still remain |
| Cancellation requested | Stop signal sent | Cancellation coordinator |
| Operation terminated | Operation actually finished/safely aborted | Enables resource cleanup |
| Response completed | Caller received result or error | Request lifecycle ends |

Not every application needs a separate metric for every milestone. However, you must define exact start and end points for every timer/gauge, or metrics across services will not be comparable.

### 1.2. Distinguishing Request In-Flight vs. Operation In-Flight

- **Request in-flight:** requests accepted and not yet terminal at the server layer.
- **Operation in-flight:** actual work still executing or awaiting completion, even if the caller has timed out.
- **Queued request/task:** accepted but not yet started.
- **Orphan operation:** an operation still running with no caller left awaiting its result.

One request can spawn multiple operations—for instance, parallel calls to catalog, inventory, and payment. Conversely, one operation can be awaited by multiple callers via shared caching/coalescing. Therefore, never assume request and operation gauges are always equal.

Example:

~~~text
HTTP request --------------------> 504 response / request ended
       |
       +---- DB query ------------------------------> still running
       |
       +---- HTTP call ------> cancellation requested ----> terminated
~~~

When the request ends with 504, decrement `request in-flight`. The DB operation must only decrement `operation in-flight` once the query truly completes or safely aborts. The remaining window is orphan work that must be observed.

## 2. Defining Metrics Before Implementation

Metrics need clear units, scopes, and semantics:

- Counters only increment; use them for cumulative events.
- Gauges move up and down; use them for current quantities like in-flight or queue depth.
- Histograms record distributions of durations/sizes; use them for percentiles and SLOs.
- Summaries can compute process-local quantiles, though quantiles are hard to aggregate across replicas; prefer histograms when aggregating.

Do not use a single cumulative counter to represent current state. For example, a monotonically rising `app_requests_started_total` cannot tell you how many requests are running right now.

### 2.1. Minimum Metric Set

| Suggested Metric | Type | Meaning |
|---|---|---|
| `app_requests_offered_total` | Counter | Requests arriving at ingress |
| `app_requests_admitted_total` | Counter | Requests admitted for processing |
| `app_requests_in_flight` | Gauge | Requests admitted and not yet terminal |
| `app_requests_queued` | Gauge | Requests waiting for processing |
| `app_request_concurrency_limit` | Gauge | Concurrency limit in same scope as in-flight requests |
| `app_request_oldest_in_flight_seconds` | Gauge | Age of oldest in-flight request |
| `app_requests_started_total` | Counter | Requests that began execution |
| `app_requests_terminal_total` | Counter | Completed requests, tagged by outcome |
| `app_requests_rejected_total` | Counter | Rejected requests |
| `app_request_duration_seconds` | Histogram | Time from admission to terminal |
| `app_request_queue_wait_seconds` | Histogram | Time waiting before execution starts |
| `app_request_timeouts_total` | Counter | Requests ending in timeout, incremented at most once per request |
| `app_dependency_timeouts_total` | Counter | Timeouts per dependency attempt, classified by phase |
| `app_request_cancellations_requested_total` | Counter | Cancellation requests issued |
| `app_operations_in_flight` | Gauge | Operations actually still active |
| `app_operations_running_after_timeout` | Gauge | Operations still running after caller timeout |
| `app_operations_without_waiters` | Gauge | Operations running with zero callers waiting |
| `app_operation_oldest_in_flight_seconds` | Gauge | Age of oldest in-flight operation |
| `app_operation_duration_seconds` | Histogram | Actual lifetime of operations |
| `app_cancellation_latency_seconds` | Histogram | Time from cancellation request to termination |

These are illustrative metric names; adapt to your existing naming conventions. What is mandatory is keeping definitions and update points consistent.

### 2.2. Tracking In-Flight by Lifecycle, Not Inferring from Latency

For admitted requests:

\[
\text{in\_flight}=\text{admitted}-\text{terminal}
\]

This is a consistency identity between counters, not the only way to implement a gauge. Increment the gauge exactly once on successful admission and decrement it exactly once when the request becomes terminal.

Requests rejected prior to admission must not increment `request in-flight`. If the system admits requests into a queue and later rejects them at a worker pool, define consistent admission boundaries: at which layer was the request admitted, and at which layer did rejection occur?

For operations:

\[
\text{operations\_in\_flight}=
\text{operations\_started}-\text{operations\_terminated}
\]

An operation whose caller timed out while it keeps running must remain in `operation in-flight`. This cross-check catches gauges decremented too early or missing terminal events.

Set `operation started` when the operation owner accepts responsibility and starts dispatching or waiting on resources per contract; record `terminated` only when the operation finishes or safely aborts. If you need to split pool wait time from actual query execution time, use dedicated metrics for pool wait and query duration.

## 3. Measuring In-Flight Requests

The in-flight gauge reports how many requests the server is holding at scrape time. Break it down further into:

- Requests waiting on admission or queuing.
- Requests actively executing.
- Requests waiting on dependencies/pools.
- Requests still running after the caller deadline expired.

With only a single aggregate gauge, it is hard to tell whether the bottleneck is in queues, workers, or downstream services.

### 3.1. Queue Wait vs. Service Time

Split latency:

\[
T_{request}=T_{queue}+T_{execution}+T_{response}
\]

Execution may include pool waits, network, database, and CPU processing. Measure separately:

- Queue wait: from admitted to started.
- Pool wait: from requesting a resource to receiving it.
- Dependency latency: from dispatch to dependency completion.
- Handler execution: time spent inside the handler.
- End-to-end duration: from admission to terminal response.

If p95 request latency climbs while execution time stays flat, queue wait is likely growing. If pool wait climbs, adding more workers can make things worse by piling more waiters onto connections.

### 3.2. Measuring the Oldest Request Age

Queue depth does not tell you how long the oldest request has been waiting. A queue of 20 tasks is harmless if tasks are fresh, but critical if the head has waited 30 seconds against a 2-second deadline.

Track:

- Age of the oldest queued item.
- Age of the oldest in-flight request.
- Number of requests past deadline that are not yet terminal.
- Number of operations holding resources past expected duration.

Never put request IDs into metric labels. To inspect an individual request, use sampled traces/logs with correlation IDs.

## 4. Timeouts Must Be Classified by Phase

An aggregate timeout counter does not reveal which resource is bottlenecked. Record the timeout phase:

| Phase | What Is Being Awaited | Metric/Correlation |
|---|---|---|
| Admission | Slot to accept request | Admission wait/reject |
| Queue | Worker or consumer | Queue wait, queue age |
| Connection pool | JDBC/HTTP connection | Pool pending, acquire timeout |
| DNS/connect | Resolution/connection setup | Connect timeout |
| TLS | Handshake | TLS timeout |
| Read/write | I/O progress | Socket/client timeout |
| Database query | Statement execution | Query timeout, active sessions |
| Downstream response | Another service | Dependency latency/timeout |
| Overall deadline | Entire request | Deadline exceeded |

Each timeout event should carry a `dependency` or `phase` label with a finite value set. Avoid raw exception messages or full URLs as labels.

Distinguish a single dependency attempt timeout from a terminal request timeout. A timed-out query attempt might be retried while the request still has deadline budget; that increments `dependency timeout`, whereas `request timeout` increments only if the whole request terminates due to timeout. Preserving these semantics avoids multi-counting request timeout ratios.

### 4.1. Timeouts Are Not Proof That Operations Stopped

A caller timeout only means the caller stopped waiting. After a timeout:

1. Record the timeout event and phase.
2. Send cancellation if policy dictates.
3. Keep the operation in-flight until completion/termination.
4. Clean up resources via the operation owner.
5. Record cancellation latency and late completions if the operation finishes late.

If a caller times out at 500 ms while a query finishes at 4 seconds, request duration and operation duration are two distinct measurements. The extra 3.5 seconds must show up in orphan-work or running-after-timeout metrics.

## 5. Tracking Cancellation Requests vs. Successful Termination

Cancellation involves at least three milestones:

- **Requested:** stop signal dispatched.
- **Acknowledged:** component receives the signal or API reports cancelled.
- **Terminated:** operation actually stops and releases all resources.

`Future.cancel(true)` can mark a future cancelled after sending an interrupt, yet the task keeps running if it ignores interrupts. `CompletableFuture.orTimeout()` completes the future on timeout without stopping the underlying supplier. Cancelling an HTTP client request also cannot roll back side effects already committed on the server.

Metrics must separate:

| Metric | Question |
|---|---|
| Cancellation requested | How many stop signals were sent? |
| Cancellation acknowledged | Did the component receive the signal? |
| Cancellation terminated | How many operations actually stopped? |
| Cancellation latency | How long from request to termination? |
| Running after timeout | How many operations are still running post-caller timeout? |
| Late completion | How many operations finished after the caller left? |

Do not label a metric `cancelled_total` as "operations stopped" if it only counts calls to `cancel()`.

### 5.1. Cancellation Cause

Record causes using a low-cardinality enum:

- Deadline exceeded.
- Client disconnected.
- Parent request cancelled.
- Application shutdown.
- Operator intervention.
- Superseded by newer work.

Causes clarify whether cancellations come from SLAs, client drop-offs, or shutdowns. Never put arbitrary exception strings into metric labels.

### 5.2. Cancellation Latency

A cancellation latency histogram shows whether operations react promptly to stop signals. High p95/p99 can point to:

- Tasks ignoring interrupts.
- Uninterruptible blocking I/O lacking timeouts or abort handles.
- Drivers unresponsive to cancel.
- Cleanup blocked by locks or callbacks.
- Cancelled queued tasks still retaining payloads in the queue.

If cancellation cannot stop an operation, monitor orphan age and held resources. Never decrement the operation gauge merely because a cancellation API returned.

With shared operations, one caller timing out does not make the operation an orphan if other callers are still waiting. Send cancellation per policy only when zero waiters remain or the owner decides to abort the entire operation; the `without-waiters` metric accurately tracks operations with no remaining consumers.

## 6. Tracking Rejections at the Right Layer

Rejection means the system declines to accept new work due to policy or capacity. It differs from timeouts and cancellations:

- Timeout: work was accepted or the caller was waiting, and time ran out.
- Cancellation: a stop request for work that already exists.
- Rejection: refusing to admit new work into a processing layer.

Common rejection sources:

| Layer | Cause | Resources to Observe |
|---|---|---|
| Ingress/admission | Rate/concurrency cap | Offered, admitted, rejected |
| Executor | Queue full or shutdown | Active workers, queue depth, rejections |
| Bulkhead | Out of permits | In-flight, available permits |
| Connection pool | No connections/queue slots left | Active, idle, pending, acquire timeout |
| Message consumer | No downstream demand | Pause duration, lag, pending |
| Memory budget | Cannot reserve byte credit | Retained bytes, buffer usage |
| File/socket limit | Out of descriptors or socket capacity | Open FDs, socket states, accept errors |

Record `rejection_reason` using a stable enum—for example `executor_queue_full`, `bulkhead_full`, `pool_acquire_timeout`, `rate_limited`, `shutdown`, or `byte_budget_exhausted`.

### 6.1. Rejections Can Happen After Successful Admission

An HTTP request may be admitted by the server, only for the executor to reject the task submitted by the handler. At the ingress layer, the request was admitted; at the executor layer, the task was rejected. Record both boundaries:

- `app_requests_admitted_total` increments.
- `app_executor_tasks_rejected_total` with reason `queue_full` increments.
- Request terminal outcome can be recorded as `overload`/`rejected`.
- Do not increment `operation in-flight` if the task never began running.

Do not sum ingress rejections and executor rejections and call the sum total rejected requests; one logical request can touch multiple layers.

## 7. Resource Metrics Must Accompany Request Metrics

Request metrics show symptoms; resource metrics locate root causes:

| Resource | Suggested Metrics | Signals |
|---|---|---|
| Platform threads | Live/daemon/peak threads, runnable/blocked | Thread growth, lock contention |
| Virtual threads | Created/active, pinning/blocking behavior per runtime | Many waiting tasks or pinned carriers |
| Executor | Active, queue depth, completed, rejected | Worker saturation/backlogs |
| JDBC pool | Active, idle, pending, acquire latency | Connection exhaustion |
| HTTP pool | Leased/available/pending, connect failures | Socket/connection saturation |
| Heap | Used, committed, max, GC pauses | Retention or allocation pressure |
| Direct/off-heap | Buffer count/capacity/used | Native memory growth |
| File descriptors | Open/max, failed opens | FD exhaustion |
| Sockets | Established, time-wait, accept backlog, errors | Network resource pressure |
| Queues/buffers | Item count, retained bytes, oldest age | Backlogs and memory pressure |
| Container | CPU throttling, memory current/max, OOM events | Cgroup resource limits |

When timeouts climb, compare timelines against pool pending, executor queues, thread states, CPU throttling, and memory pressure. Correlation alone does not prove causation; verify by phase and reproduce in load tests.

## 8. Instrumenting at Boundaries

Instrument where state genuinely transitions:

1. HTTP server middleware: offered, admitted, request start, and terminal.
2. Admission controller: accept/reject and reason.
3. Queue/executor wrapper: enqueue, dequeue, start, reject, cancel-before-start.
4. Dependency client: attempt start, timeout, completion, cancellation.
5. Pool listener: acquire wait, acquired, release, and timeout.
6. Operation owner: actual termination and resource cleanup.
7. Shutdown coordinator: drain, cancel, remaining work.

Do not instrument only at the HTTP controller. A server filter alone misses queued executor tasks that have not started, or queries still running after the request finished.

### 8.1. Exactly-Once Terminal Accounting

Each lifecycle handle must transition to terminal exactly once, even when callbacks race across paths:

- Response completed.
- Timeout callback.
- Client disconnect.
- Async completion.
- Cancellation callback.
- Shutdown.

Use atomic state transitions or a single owner. Terminal counters increment and in-flight gauges decrement strictly once. Late callbacks must observe that the handle is already terminal.

### 8.2. Example Tracker with Micrometer

The example below illustrates metrics for admitted requests. `route` must be a route template, and `outcome` is a fixed enum. This is a synchronous example; for async requests, call `finish` in the actual terminal callback.

~~~java
final class RequestTracker {
    private final MeterRegistry registry;
    private final AtomicInteger inFlight = new AtomicInteger();

    RequestTracker(MeterRegistry registry) {
        this.registry = registry;
        Gauge.builder("app_requests_in_flight", inFlight, AtomicInteger::get)
                .register(registry);
    }

    RequestScope begin(String route) {
        inFlight.incrementAndGet();
        Counter.builder("app_requests_admitted_total")
                .tag("route", route)
                .register(registry)
                .increment();

        return new RequestScope(registry, inFlight, route);
    }
}

enum RequestOutcome {
    SUCCESS, ERROR, TIMEOUT, CANCELLED, OVERLOAD
}

final class RequestScope {
    private final MeterRegistry registry;
    private final AtomicInteger inFlight;
    private final String route;
    private final Timer.Sample sample;
    private final AtomicBoolean terminal = new AtomicBoolean();

    RequestScope(
            MeterRegistry registry,
            AtomicInteger inFlight,
            String route) {
        this.registry = registry;
        this.inFlight = inFlight;
        this.route = route;
        this.sample = Timer.start(registry);
    }

    void finish(RequestOutcome outcome) {
        if (!terminal.compareAndSet(false, true)) {
            return;
        }

        String outcomeTag = outcome.name().toLowerCase(Locale.ROOT);
        inFlight.decrementAndGet();
        sample.stop(Timer.builder("app_request_duration_seconds")
                .tag("route", route)
                .tag("outcome", outcomeTag)
                .register(registry));
        Counter.builder("app_requests_terminal_total")
                .tag("route", route)
                .tag("outcome", outcomeTag)
                .register(registry)
                .increment();
    }
}
~~~

This is an illustrative skeleton; add the corresponding Micrometer, `Locale`, and Java concurrency imports. `route` must be a bounded template like `/orders/{id}`, never a path with real IDs. `outcome` is an enum to keep cardinality stable.

For async handlers, do not call `finish` when the method merely returns a future. Call it when the response/request lifecycle actually terminates. Create a separate operation scope to track downstream work if it can outlive the request.

### 8.3. Tracking Operations Separately from Requests

Operation trackers maintain their own gauges and terminal callbacks. DB query example:

~~~java
OperationScope operation = operationTracker.start("inventory-db-query");
try {
    Result result = executeQuery();
    operation.finish("success");
    return result;
} catch (Exception failure) {
    operation.finish("error");
    throw failure;
}
~~~

In real applications, `executeQuery()` might return before the driver or async operation finishes. In that case, attach the operation scope to the callback/handle confirming completion or safe abort. Never put `finish` in the caller's `finally` if the operation keeps running in the background.

## 9. Tracing Requests and Operations Across Async Boundaries

Metrics show aggregate trends; traces help debug a specific request. A trace may contain:

~~~text
HTTP server span
  |
  +-- admission event
  |
  +-- queue wait span
  |
  +-- handler span
       |
       +-- JDBC acquire span
       +-- DB query span
       +-- HTTP dependency span
  |
  +-- response completed
~~~

Useful events:

- `request.admitted`
- `request.rejected`
- `request.queue.entered`
- `request.execution.started`
- `request.deadline.exceeded`
- `cancellation.requested`
- `cancellation.acknowledged`
- `operation.terminated`
- `resource.released`
- `request.response.completed`

If an operation outlives the server span, do not keep the parent span open indefinitely just to represent orphan work. Create a separate operation span and link them with span links or correlation context. Bound span lifetimes and sampling.

### 9.1. Trace Attributes

Useful attributes:

- Route template and method.
- Dependency/service name.
- Operation class.
- Queue name or pool name.
- Timeout phase and cancellation cause.
- Rejection reason.
- Attempt number.
- Resource wait duration.

Do not record tokens, credentials, sensitive request bodies, or unnecessary PII. Never use raw request IDs as metric labels; correlation IDs in logs/traces require appropriate protection and retention policies.

## 10. Cardinality and Observability Cost

A metric labeled with `request_id`, `user_id`, raw URLs, or exception messages can generate millions of time series. This consumes monitoring backend memory, drives up scrape/ingest costs, and slows down dashboards.

Prefer finite-cardinality labels:

- `service`
- templated `route`
- `method`
- `dependency`
- `operation`
- `phase`
- `outcome`
- `rejection_reason`
- `cancellation_cause`

Avoid labels for:

- Request/trace IDs.
- Unbounded user/customer/tenant IDs.
- Raw URLs/paths/query strings.
- Exception messages or stack traces.
- Dynamic SQL statements.

When tenant-level debugging is needed, use sampled logs/traces or bounded top-k aggregations instead of creating a time series per tenant.

### 10.1. Histogram Buckets

Pick buckets matching SLAs and realistic latency bands. For instance, a 1-second deadline needs finer buckets around 100 ms, 250 ms, 500 ms, 750 ms, and 1 second, plus larger buckets to catch late completions. Avoid defining too many buckets, which multiplies series counts.

Use histograms for queue wait, pool acquisition, request duration, operation duration, and cancellation latency when those distributions carry operational value. Do not create histograms for every minor internal method.

## 11. Sample Prometheus Queries

The queries below assume the metric names in this lesson are exported under Prometheus naming conventions. Adjust labels and metric names to match your system.

### 11.1. Timeout Ratio Over Offered Requests

~~~promql
sum(rate(app_request_timeouts_total[5m]))
/
clamp_min(sum(rate(app_requests_offered_total[5m])), 0.001)
~~~

This query measures timeouts across ingress traffic, including timeouts occurring before the handler starts. To measure timeouts solely during execution, filter by the corresponding phase and use `started` as the denominator. Keep the same `service`/`route`/`dependency` scope in numerator and denominator.

### 11.2. Rejection Ratio Over Offered Requests

~~~promql
sum(rate(app_requests_rejected_total[5m]))
/
clamp_min(sum(rate(app_requests_offered_total[5m])), 0.001)
~~~

This query makes sense only if the counter is scoped to ingress rejections. If the metric records rejections across multiple layers, add a `boundary` label and filter to ingress, or use separate per-boundary counters to avoid double-counting one logical request.

### 11.3. P95 Request Duration by Route

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(app_request_duration_seconds_bucket[5m])
  )
)
~~~

### 11.4. Concurrency Utilization

~~~promql
app_requests_in_flight
/
clamp_min(app_request_concurrency_limit, 1)
~~~

The limit must share the exact same scope as the `in_flight` gauge. If limits vary per replica or route, aggregate by the matching dimensions before dividing.

### 11.5. P95 Queue Wait

~~~promql
histogram_quantile(
  0.95,
  sum by (le, queue) (
    rate(app_request_queue_wait_seconds_bucket[5m])
  )
)
~~~

### 11.6. Operations Still Running After Timeout

~~~promql
sum by (dependency) (app_operations_running_after_timeout)
~~~

This metric counts operations still running after the original caller timed out; shared operations may still have other callers. Use `app_operations_without_waiters` to count true orphans, tracking both count and maximum age. A large gauge that drains rapidly means something very different from a handful of operations lingering for minutes while holding connections.

## 12. Alerting on Symptoms and Impact

Good alerts answer three questions:

1. Which users or workloads are impacted?
2. Which resource is exhausted or held?
3. What first step should the on-call engineer check?

Never alert merely because a cumulative counter is large. Use rates, ratios, histogram percentiles, durations, and utilization relative to capacity.

### 12.1. Useful Alerts

| Alert | Suggested Condition | Investigation Path |
|---|---|---|
| Request timeout elevated | Timeout ratio exceeds SLO over sustained window | Timeout phase, dependency latency |
| Request rejection elevated | Rejection ratio climbs on sufficient traffic | Admission, executor, bulkhead, pool |
| Concurrency saturation | In-flight near limit sustained with rising queue age | Workers, downstream, admission cap |
| Queue delay elevated | Queue wait p95 exceeds budget | Executor capacity and consumer rate |
| Cancellation not terminating | Post-timeout operations persist too long | Interrupt/abort support, driver/client |
| Pool acquisition pressure | Pending borrowers and acquire latency climb | Pool sizing, query duration, leaks |
| Orphan work accumulation | `without-waiters` operations grow without draining | Cancellation propagation, late I/O |
| FD/socket pressure | Open descriptors near limit or accept errors | Close lifecycle, connection churn |

Thresholds must come from SLOs, capacity tests, and service baselines. For example, 90% concurrency for 5 minutes is only a reference point; combine it with queue age, rejections, or latency to avoid paging when the system is running at high yet healthy utilization.

### 12.2. SLO Burn-Rate Alerting

When request latency/availability has an SLO, use error budget burn rate to catch meaningful violations rather than arbitrary timeout thresholds. Combine a short window for fast incident detection with a long window to filter brief bursts.

Alerts need a traffic floor: with only one request in a window, a single timeout creates a 100% ratio without indicating a widespread outage. Combine absolute counts with ratios and durations.

### 12.3. Warning vs. Critical

- **Warning:** queue age or pool wait rising, capacity headroom shrinking, cancellation latency degrading.
- **Critical:** user-facing timeouts/rejections breaching SLO, cgroup OOM events, sustained pool/executor exhaustion, or orphan work accumulating and holding resources.

Every alert should have an owner, runbook, linked dashboard, and resolution criteria. Do not page on isolated timeouts if retries/circuit breakers absorb them within SLO.

## 13. Layered Dashboards

An operational dashboard should contain rows for:

1. **Traffic:** offered, admitted, started, completed, rejected.
2. **Request state:** in-flight, queued, running, oldest age.
3. **Latency:** queue wait, pool wait, handler, dependency, and end-to-end p50/p95/p99.
4. **Timeout/cancellation:** timeouts by phase, cancellation requested/terminated, cancellation latency, orphan work.
5. **Rejections:** by ingress, executor, bulkhead, pool, and byte budget.
6. **Resources:** threads, executor queues, connection pools, file descriptors, sockets, heap, direct memory.
7. **Container:** CPU throttling, memory current/max, PSI, and OOM events.
8. **Dependencies:** latency, error rate, concurrency, and circuit states.

Align time ranges and deployment/replica filters. Display limits next to current usage; a gauge of 80 threads is impossible to interpret without knowing whether the limit is 100 or 1,000.

## 14. Analyzing Common Incident Patterns

### 14.1. In-Flight Rising, Queue Wait Rising, Low CPU

Possible causes:

- Workers blocked on I/O.
- Connection pool out of slots.
- Slow dependency.
- Lock contention or semaphore waits.

Check pool pending, thread dumps, blocked/waiting threads, and downstream latencies. Adding workers may simply add more threads waiting on the same resource.

### 14.2. Low In-Flight but High Rejections

Possible causes:

- Admission limit lower than normal traffic.
- Executor queue too small or shut down.
- Unreleased bulkhead permits.
- Rejections happening downstream before requests enter the gauge.

Verify boundaries and in-flight definitions; rejections can occur before requests are admitted.

### 14.3. Timeouts Rising While Operation In-Flight Does Not Drop

This indicates caller timeouts while background work keeps running. Check:

- Does `Future.cancel(true)` actually stop the task?
- Does the driver/client support cancellation handles?
- Are socket/query timeouts enforced at dependencies?
- Are operations holding JDBC connections, buffers, or permits?
- Are retries launching new attempts before old attempts stop?

Never raise concurrency limits while orphan work is accumulating; doing so can increase total retained resources.

### 14.4. Cancellation Requested Rising While Terminated Stays Flat

Tasks may be ignoring interrupts, I/O may be non-interruptible, or cleanup may be blocked. Inspect the cancellation latency histogram, thread dumps, operation ages, and resource owners. Alert when operations outlive a grace period rather than counting `cancel()` calls alone.

### 14.5. Rejections Rising Alongside Pool Pending and Timeouts

Downstream capacity may be the bottleneck. Inspect active/idle/pending connections, query durations, and pool acquisition timeouts. Check for leaks or transactions holding connections too long. If the pool already saturates backend capacity, raising max pool size can overload the database further.

## 15. Investigation Workflow from Alert to Root Cause

1. Identify affected routes, dependencies, replicas, and timeframe.
2. Compare offered, admitted, started, terminal, and rejected counts.
3. Check request in-flight, operation in-flight, and queue age.
4. Classify timeouts by phase.
5. Compare cancellation requested against actual termination.
6. Check whether orphan operations hold resources after caller timeouts.
7. Inspect executor active/queue/rejected and thread states.
8. Inspect connection pool active/idle/pending/acquire latency.
9. Check heap, direct memory, FDs/sockets, and cgroup CPU/memory pressure.
10. Read traces/logs for representative requests while keeping metric cardinality low.
11. Pinpoint the bottleneck and apply admission control/load shedding if needed.
12. Fix timeout propagation, cancellation, pool usage, or capacity based on root cause.
13. Rerun load tests and verify gauges drain, rejections/timeouts fall, and resources return to baseline.

Do not start by blindly increasing every pool and worker count. First determine where requests are waiting and which resource is the real constraint.

## 16. Load Testing and Fault Injection

Minimum test scenarios:

1. Normal traffic with varying request durations.
2. Bursts exceeding admission limits.
3. Full executor queues rejecting tasks.
4. Exhausted connection pools timing out acquires.
5. Slow dependencies that do not return errors.
6. Caller timeouts while operations continue running.
7. Fast cancellations vs. ignored cancellations.
8. Client disconnects in synchronous and asynchronous handlers.
9. Completion callbacks arriving after timeout callbacks.
10. Shutdown with queued tasks and pending I/O.
11. Retries overlapping with prior attempts.
12. File descriptors, sockets, or direct buffers near limits.
13. CPU throttling or memory pressure inside containers.
14. One unhealthy replica alongside healthy peers.

Verify:

- Every admitted request undergoes exactly one terminal transition.
- Every started operation undergoes exactly one termination transition.
- `request in-flight` returns to baseline once requests finish.
- `operation in-flight` drops only after actual completion/abort.
- Rejections are not double-counted across layers.
- Cancellation latency and orphan age stay within design limits.
- Queues, pool pending, FDs, and memory do not grow without bound.
- Alerts fire accurately under impact and auto-resolve upon recovery.

## 17. Common Mistakes

1. **Counting only successful requests:** misses queued, timed-out, and rejected requests.
2. **Sharing one gauge for requests and operations:** hides orphan work after caller timeouts.
3. **Decrementing in-flight immediately on `cancel()`:** cancellation requests are not terminations.
4. **Treating timeouts as cancellations:** callers stop waiting, yet resources may still be held.
5. **Treating `Future.isDone()` as proof workers stopped:** futures can be cancelled while tasks keep running.
6. **Summing rejections across layers:** one logical request can be counted at both ingress and executor.
7. **Not measuring queue age:** small queues can still contain expired-deadline tasks.
8. **Measuring only average latency:** hides tail latencies and pool waits.
9. **Using request IDs as metric labels:** causes uncontrolled cardinality growth.
10. **Using exception messages as labels:** explodes series and can leak sensitive data.
11. **Alerting on absolute counters:** counters climb over time even when services are healthy.
12. **Alerting solely on CPU:** threads can block on pools/network while CPU stays low.
13. **Adding workers when pools are exhausted:** adds more waiters and increases memory/thread pressure.
14. **Not splitting timeout phases:** makes locating awaited resources difficult.
15. **Not monitoring late completions:** orphan operations consume resources after callers leave.
16. **Alerts without runbooks:** on-call engineers see symptoms without knowing what to inspect.

## 18. Request Observability Checklist

- Clearly define offered, admitted, queued, started, and terminal boundaries.
- Maintain separate gauges for `request in-flight` and `operation in-flight`.
- Measure queue wait, pool wait, execution, and end-to-end durations.
- Measure oldest request/operation age.
- Classify timeouts by phase and dependency.
- Separate cancellation requested, acknowledged, and terminated.
- Collect cancellation latency and running-after-timeout/orphan metrics.
- Give rejections explicit reasons and layer boundaries.
- Ensure every lifecycle executes exactly one terminal transition.
- Pair resource metrics with request metrics: threads, executors, pools, FDs, sockets, heap, direct memory, and cgroups.
- Emit trace events at admission, queuing, timeout, cancellation, termination, and resource release.
- Keep metric labels low-cardinality without request/user IDs or raw URLs.
- Align histogram buckets with SLAs and realistic latencies.
- Base alerts on rates/ratios/percentiles/durations with traffic floors.
- Display current usage alongside configured limits on dashboards.
- Cover timeouts, cancellation races, rejections, and late completions in load/fault tests.
- Attach runbooks specifying concrete investigation steps for every alert.

Tracking in-flight requests is meaningful only when request state and operation state are measured separately. By properly instrumenting admission, queues, execution, timeouts, actual cancellations, and rejections—and linking them with thread, pool, socket, buffer, and container metrics—operations teams can pinpoint held resources, detect orphan work early, and alert on real user impact instead of raw request counts or CPU alone.
