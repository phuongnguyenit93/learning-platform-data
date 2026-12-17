# Designing Utilization, Saturation, and Error Metrics

Runtime resource management needs to answer three questions: how much of a resource is currently being used, how much work is waiting because the resource is insufficient, and what errors the system has encountered due to resource limits or exhaustion. The USE (Utilization, Saturation, Errors) model organizes observability around those three questions. It applies to CPU, memory, threads, file descriptors, sockets, connection pools, executors, and queues.

A dashboard that only shows CPU usage and heap usage often fails to explain why latency is increasing. CPU may not look high yet while the run queue or throttling is already large; heap may still be low while direct memory or thread creation has hit its limit; a connection pool may still have connections while many requests are waiting to acquire one. Therefore, each resource needs appropriate utilization, saturation, and error metrics, along with latency, queue age, and context so operators know what action to take.

## 1. The USE Model

USE is a methodology for inspecting each resource along three dimensions:

| Dimension | Question | Example |
| --- | --- | --- |
| Utilization | How busy is the resource, or what fraction of capacity is in use? | CPU quota usage 75%, heap occupancy 68%, pool active 18/24 |
| Saturation | How much work cannot be served immediately and has to wait? | CPU run queue, pool pending acquire, executor queue depth |
| Errors | What resource-related failures or failed operations have occurred? | OOM kill, rejected task, acquire timeout, FD exhaustion |

### 1.1. Utilization

Utilization describes capacity usage over an interval or at a point in time. You need to define clearly:
- Is the numerator the amount in use, busy time, or active slots?
- Is the denominator configured capacity, runtime capacity, or effective quota?
- Is this an instantaneous gauge or an average rate over a window?
- Is the metric measured at the process, container, node, or fleet level?

For example, active connections divided by maximum pool size is slot-based utilization. CPU usage divided by CPU quota is container-quota utilization. Heap used divided by heap max is the heap occupancy ratio.

### 1.2. Saturation

Saturation describes demand exceeding immediate serving capacity and accumulating as waiting. Indicators include:
- Run queue or CPU pressure.
- Queue depth and queue age.
- Pending connection acquires.
- Blocked/waiting threads.
- Semaphore waiters.
- Broker unacknowledged/prefetched messages.
- Requests delayed due to rate limits.

A resource with high utilization is not necessarily saturated if it still serves requests fast enough. Conversely, low average utilization can hide periods of very high saturation. Therefore, queue metrics, wait duration, and timeouts must be measured alongside utilization.

### 1.3. Errors

Errors are resource-related failures:
- OOM, allocation failure, native thread creation failure.
- Connection acquire timeout, connection reset, pool validation failure.
- Executor rejection or queue overflow.
- File descriptor exhaustion, socket connect/read failure.
- Buffer allocation/release failure.
- Deadline exceeded due to resource wait.
- GC overhead or latency exceeding SLO due to memory pressure.

Do not lump all HTTP 4xx/5xx or business validation errors into resource errors. Classify them by root cause and dependency.

## 2. Designing Metrics Before Building Dashboards

A good metric needs a clear name, unit, data type, scope, and interpretation.

### 2.1. Choosing the Right Metric Type

| Type | Used for | Example |
| --- | --- | --- |
| Gauge | Current value that can go up or down | heap used, active connections, queue depth |
| Counter | Monotonically increasing total events | rejected tasks, OOM events, acquire timeouts |
| Histogram | Distribution of durations or sizes | queue wait, acquire latency, GC pause |
| Summary | Client/library-computed quantiles | Latency quantiles in some systems |
| Info/state metric | Configuration state or discrete states | breaker open, runtime version, cgroup version |

Counters must be queried using rate/increase over a window, not read as cumulative totals as if they were rates. Gauges must not be summed across time; use last value, max/min, or average as appropriate.

### 2.2. Naming and Units

Prefer names that express the resource, state, and unit:
- process_cpu_seconds_total
- container_memory_working_set_bytes
- jvm_memory_used_bytes
- jvm_gc_pause_seconds
- executor_queue_depth
- connection_pool_pending
- file_descriptors_open
- resource_acquire_duration_seconds

Use bytes for memory, seconds for duration, count for quantities, and a consistent 0-to-1 ratio or percentage. Do not name a metric `memory_usage` if it is unclear whether it represents bytes, a ratio, heap, or container memory.

### 2.3. Specifying Scope

Every metric must define where it is measured:
- JVM process.
- Container/cgroup.
- Pod.
- Node.
- Dependency/client pool.
- Executor instance.
- Service/fleet.

Do not sum metrics across scopes if they describe the same resource. For example, do not add individual container memory to a Pod working set that already includes them.

### 2.4. Capacity Denominators Must Be Accurate

A utilization ratio is meaningful only if the denominator reflects the actual limit:
- CPU: cgroup quota/period, not just host core count.
- Heap: effective heap max, not container memory limit.
- Direct memory: configured/runtime cap or allocator-reported capacity.
- Connection pool: max pool size.
- Executor: worker capacity and queue capacity must be separated.
- File descriptors: soft limit or effective limit applied to the process.
- Queue: configured capacity or byte budget.

If the denominator changes due to autoscaling or runtime configuration, record capacity as a separate metric and compute the ratio at the corresponding point in time.

## 3. Metric Overview by Resource

| Resource | Utilization | Saturation | Errors |
| --- | --- | --- | --- |
| CPU/container | CPU usage / quota | run queue, CPU PSI, throttled time | prolonged throttling, CPU-induced deadlines, process killed |
| Heap | used / max, post-GC live set | allocation pressure, GC work/pause | Java heap OOME, allocation failure |
| Direct/native | direct/mapped bytes, NMT categories | allocator pressure, native allocation wait/failure | direct buffer OOME, native allocation failure |
| Threads | live/platform thread count / budget | runnable/blocked/waiting, queue of submitted work | unable to create native thread, rejected task |
| File descriptors | open FD / soft limit | accept/open wait, FD near limit | EMFILE/ENFILE, open failure |
| Sockets | established/open sockets, state distribution | connect backlog, pending connect/read, TIME_WAIT pressure | connect/reset/timeout errors |
| Connection pool | active/max, idle/max | pending borrowers, acquire wait | acquire timeout, validation/create failure |
| Executor | active workers / max | queue depth/age, task wait | rejected tasks, task failure |
| Application queue | pending items/bytes / budget | oldest age, consumer lag | overflow/drop/dead-letter |

This table is a starting framework. Each service needs additional resource-specific metrics from the libraries in use and the actual workload type.

## 4. CPU and Container CPU

### 4.1. Utilization Relative to CPU Quota

In a container, CPU quota limits how much CPU time may be consumed per period. Measure cgroup CPU usage and normalize by quota:

~~~text
CPU utilization ratio
    = CPU cores consumed / CPU cores quota
~~~

For example, a container with a 2-CPU quota consuming an average of 1.5 CPUs:

~~~text
1.5 / 2 = 0.75 = 75%
~~~

If you only look at host CPU utilization, a container can be throttled even when the node still has spare overall CPU. Display quota/effective CPU capacity alongside usage.

### 4.2. CPU Saturation

Track:
- Runnable thread count.
- Run queue length or scheduler pressure.
- CPU pressure stall information (PSI) if exposed by the kernel.
- Cgroup throttled periods and throttled time.
- CPU throttling ratio.
- CPU usage per process/container.
- CPU quota and CPU request.

Throttling indicates that the cgroup is hitting its CPU limit; PSI indicates time the workload is stalled due to CPU scarcity or memory/I/O pressure. These metrics complement utilization.

### 4.3. Errors and Symptoms

CPU saturation usually does not emit a dedicated exception. It manifests as:
- Request deadlines exceeded.
- Scheduled tasks running late.
- Increasing timeouts.
- Increasing queue age.
- Slow health checks.
- Increased retries due to downstream timeouts.

Do not alert solely because CPU briefly crosses a threshold. Combine throttling, run queue, latency, and queue age to distinguish normal bursts from sustained saturation.

### 4.4. Illustrative PromQL Example

Cgroup metric names depend on the exporter/runtime. If the exporter provides corresponding usage and quota metrics:

~~~promql
rate(container_cpu_usage_seconds_total[5m])
/
(
  container_spec_cpu_quota
  / container_spec_cpu_period
)
~~~

This expression returns the ratio of CPU cores consumed relative to quota. Filter to the exact container and verify that the quota metrics have matching units and semantics in your exporter.

## 5. Heap and Garbage Collection

### 5.1. Utilization

Track:
- Heap used.
- Heap committed.
- Heap max.
- Old generation occupancy.
- Post-GC live set.
- Allocation rate.
- TLAB allocation if available.
- Heap occupancy by pool/generation.

Heap occupancy ratio:

~~~text
heap utilization = heap used / heap max
~~~

This ratio is a general pressure indicator, not proof of a leak. Heap can rise temporarily during bursts and drop after GC.

### 5.2. Saturation

Signals include:
- Rapidly rising allocation rate.
- Increasing GC frequency.
- Increasing GC pause p95/p99.
- Prolonged or continuous concurrent GC cycles.
- Rising post-GC old-gen occupancy across multiple cycles.
- High promotion rate.
- Decreasing mutator utilization.
- Request queue age spikes coinciding with GC pauses.

A post-GC live set that grows steadily across multiple cycles is a stronger signal to investigate than instantaneous heap used. Compare under equivalent workloads and after warmup.

### 5.3. Errors

Track:
- OutOfMemoryError: Java heap space.
- GC overhead limit exceeded.
- Allocation failure.
- Evacuation failure or humongous allocation issues depending on the collector.
- Application deadlines/timeouts spiking during GC pauses.

Do not count only OOMEs. A JVM can stay near OOM for a long time without throwing an exception.

### 5.4. Metrics and Queries

PromQL example with Micrometer/Prometheus-style metrics to view the ratio per heap pool:

~~~promql
jvm_memory_used_bytes{area="heap"}
/
jvm_memory_max_bytes{area="heap"}
~~~

Each series may correspond to a single pool via the `id` label; do not read a single pool series as the ratio for the entire heap. For pools where max is unknown or a sentinel value, do not divide directly. If you need a whole-heap ratio, aggregate `used` and `max` across the same set of pools with additive semantics after verifying the exporter mapping. Track post-GC live set via GC metrics/logs.

## 6. Direct, Mapped, and Native Memory

Heap metrics do not show all memory outside the heap.

### 6.1. Utilization

Track:
- Direct buffer pool used bytes and total capacity.
- Mapped buffer pool bytes.
- Netty allocator active/reserved metrics.
- NMT categories such as Thread, Class, Code, GC, Compiler, Internal, and Other.
- Process RSS and cgroup anonymous/file memory.

Distinguish active allocations from pool reserved memory. An allocator may hold memory regions for reuse after buffers are released; reserved bytes do not necessarily mean a leak.

### 6.2. Saturation

Track:
- Direct memory near cap.
- Allocator arena/chunk pressure.
- Allocation latency or retries.
- Long-held buffers.
- Unexplained native memory growth.
- Cgroup `memory.current` near `memory.max` even while heap remains low.

If direct memory grows alongside in-flight `ByteBuf` count and queue bytes, inspect backpressure, retain/release handling, and payload lifetimes.

### 6.3. Errors

Track:
- OutOfMemoryError: Direct buffer memory.
- Native allocation failure.
- JNI/native library allocation error.
- Netty allocation failure or leak reports.
- Cgroup OOM kill.

Do not rely on heap dumps as the sole source when suspecting a native leak. Combine NMT, `BufferPoolMXBean`, allocator metrics, RSS, and cgroup data.

## 7. Threads and Executors

### 7.1. Utilization

For executors, track:
- Active workers.
- Current pool size and maximum pool size.
- Completed task rate.
- Live platform thread count.
- Virtual thread count if exposed by the application.
- Semaphore permits in use.
- Active connection/worker slots.

Active worker ratio:

~~~text
executor worker utilization = active workers / max workers
~~~

Do not mix worker utilization with queue utilization; they answer two different questions.

### 7.2. Saturation

Track:
- Executor queue depth.
- Queue remaining capacity.
- Queue wait duration p50/p95/p99.
- Oldest task age.
- Runnable/blocked/waiting thread count.
- Semaphore waiters.
- Long-running task count.
- Tasks whose deadline expired before starting.
- Thread starvation or pool deadlock symptoms.

High queue depth combined with rising queue age is a clearer saturation signal than active worker count alone.

### 7.3. Errors

Track:
- RejectedExecutionException.
- Task cancellation/rejection before execution.
- OutOfMemoryError: unable to create native thread.
- Thread creation failure.
- Scheduled task delay.
- Task failures by error type.

Do not use thread count as the sole utilization denominator if a thread budget has not been defined. A process with 300 threads can be normal or dangerous depending on stack size, workload, and PID limits.

## 8. File Descriptors and Sockets

### 8.1. File Descriptor Utilization

Track:
- Open FD count.
- Effective soft/hard FD limit.
- FD count by type if possible: socket, file, pipe, eventfd.
- FD growth rate.
- FD count per process.

Ratio:

~~~text
FD utilization = open FD count / effective FD limit
~~~

Use the limit actually applied to the process, not a default number from documentation or the node if the container has a different ulimit.

### 8.2. FD/Socket Saturation

Track:
- FD utilization near the limit.
- Socket counts in `ESTABLISHED`, `TIME_WAIT`, `CLOSE_WAIT`, and `SYN` states.
- Connect pending/backlog.
- Accept queue overflow.
- Socket wait/read/write duration.
- Socket counts growing without decreasing.
- Connection churn and ephemeral port pressure.

Many `CLOSE_WAIT` sockets may indicate that the application is not closing sockets after the peer closes. High `TIME_WAIT` may reflect churn or connection patterns; do not jump to a leak conclusion without examining the workload.

### 8.3. Errors

Track:
- Too many open files / EMFILE.
- System-wide ENFILE.
- Socket connect failure.
- Connection reset/refused.
- Read/write timeout.
- Bind failure or ephemeral port exhaustion.

Separate local FD exhaustion errors from remote service errors. Raising the FD limit will not fix a socket leak if the application fails to close handles.

## 9. Connection Pools

Connection pools are often a key observation point because they reflect both client capacity and dependency load.

### 9.1. Utilization

Track:
- Active/leased connections.
- Idle/available connections.
- Maximum pool size.
- Connection creation/destruction rate.
- Connection age/lifetime.
- Validation failures.

Active ratio:

~~~text
pool utilization = active connections / max pool size
~~~

Short-lived 100% pool utilization can be a normal burst; if it persists along with pending waits and timeouts, the pool is saturated.

### 9.2. Saturation

Track:
- Pending borrowers/waiters.
- Acquire latency p50/p95/p99.
- Oldest pending acquire.
- Pool wait duration.
- Connection lease duration.
- Number of callers waiting.
- Timeouts while waiting to acquire.

Persistent `pending > 0` and rising acquire p99 indicate the pool is not meeting demand. High lease duration can come from slow queries, unclosed response bodies, or code holding connections during backoff.

### 9.3. Errors

Track:
- Acquire timeout.
- Connection validation failure.
- Connection creation failure.
- Broken connection count.
- Leak detection warnings if supported by the pool.
- Database/remote connection errors.
- Connection resets and TLS handshake failures.

Do not alert based solely on `active/max`. Combine pending counts, acquire latency, and dependency latency to determine whether the pool is undersized or the downstream is slow.

## 10. Queues and Backpressure

### 10.1. Utilization

Track:
- Queue depth.
- Queue capacity.
- Pending bytes.
- Active consumers/workers.
- Consumer lag.
- Prefetch/in-flight items.

Queue ratio:

~~~text
queue utilization = queue depth / queue capacity
~~~

If a queue holds variable-sized payloads, add `queue bytes / byte budget`. Count utilization can be low while the byte budget is already exhausted.

### 10.2. Saturation

Track:
- Oldest item age.
- Queue wait duration p95/p99.
- Arrival rate versus completion rate.
- Increasing consumer lag.
- Held prefetch slots.
- Retry/delayed queue backlog.
- Backpressure pause duration.
- Time spent at high-water mark.

Queues grow continuously when the arrival rate exceeds the service rate. Buffers only absorb finite bursts; they do not solve sustained imbalance.

### 10.3. Errors

Track:
- Queue overflow.
- Rejected tasks/messages.
- Dropped/discarded items.
- Dead-letter count.
- Expired-before-start tasks.
- Consumer processing failures.
- Cleanup failures on discard/cancel.

Drops are not always errors if policy allows losing telemetry, but they must be measured and clearly categorized. For business commands or events, drops can be severe failures.

## 11. Error Metrics Must Have Denominators

Cumulative error counters should be converted into rates or ratios over the same operation population.

For example:

~~~text
resource error ratio
    = resource-related failed operations
      / total resource-dependent operations
~~~

Distinguish:
- Failure count.
- Failure rate over time.
- Error ratio over operation count.
- Timeout ratio.
- Rejection ratio.
- Retry ratio.
- Cleanup failure ratio.

An increase in error count might simply reflect higher traffic. A rising error ratio even at low traffic reveals resource degradation much more clearly. For ratios over logical operations, count at most one terminal outcome per operation in both numerator and denominator; keep separate counters for phase/attempt errors for investigation. If one request has multiple phase errors, do not add them together as multiple failed logical requests.

### 11.1. Classifying Errors by Phase

A request using multiple resources can fail at:
- Admission.
- Queue wait.
- Connection acquire.
- Connect/TLS.
- Remote processing.
- Response read.
- Decode/transform.
- Commit/ack.
- Cleanup.

Tagging the failure phase helps pinpoint the saturated resource. For example, a pool acquisition timeout differs from a database query timeout; both may surface externally as HTTP 503, yet require different remediations.

### 11.2. Timeouts Do Not Equal Dependency Errors

Timeouts can happen in local queues, executors, pool acquisition, the network, or downstream execution. Use separate metrics per phase and record the timeout origin. Do not merge everything into a single `request_timeout_total` if you need to investigate root causes.

## 12. Histograms, Percentiles, and Aggregation

Latency and queue wait typically have skewed distributions. Averages can hide a very high p99.

### 12.1. Use Histograms for Durations

Durations that should have histograms:
- Queue wait.
- Connection acquire.
- Connection lease.
- HTTP connect/request/response.
- JDBC acquire/query/transaction.
- GC pause.
- Cleanup duration.
- Task execution.

Histograms enable fleet-wide aggregation when bucket boundaries are consistent. Summary quantiles are generally hard to aggregate accurately across replicas.

### 12.2. Do Not Average Percentiles

Do not compute fleet p99 by averaging each Pod's p99. Use histogram buckets and compute the quantile over the summed rates/counts:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(resource_acquire_duration_seconds_bucket[5m])
  )
)
~~~

Metric and label names in this example should be replaced with the actual instrumentation names.

### 12.3. Distinguish Per-Instance and Fleet Aggregation

Maintain dashboards for:
- Per-instance/container views to spot outliers.
- Per-workload-class or dependency views.
- Fleet aggregates to assess total load.
- Maximum/oldest age to reveal a single bad instance hidden by averages.

Do not look only at sums: one Pod can be saturated while the overall fleet still has spare capacity.

## 13. Labels, Cardinality, and Metric Hygiene

Metric labels must have a bounded, stable set of values:
- service.
- environment.
- cluster.
- namespace.
- pod or instance when drill-down is needed.
- resource type.
- configured pool/executor name.
- dependency name from a controlled list.
- operation class.
- result/reason from a finite enum.

Avoid labels containing:
- request ID.
- user ID/email.
- raw URL/path containing IDs.
- exception message.
- SQL query text.
- arbitrary file path.
- unbounded tenant ID.
- resource handle or connection ID.

High cardinality increases RAM, CPU, and storage usage of the metrics backend; observability itself can become a major resource consumer.

### 13.1. Use Logs and Traces for Details

Metrics are for trends and alerts; traces are for a single request's path; logs are for specific events. When debugging a specific connection or task, use a trace/span ID or structured log instead of turning that ID into a metric label.

### 13.2. Exemplars

If your system supports exemplars, attach sample trace IDs to histogram observations so you can jump from a latency spike to the corresponding trace without creating high-cardinality labels.

## 14. Layered USE Dashboards

An operational dashboard should be organized in layers:

### 14.1. Service Overview

- Request rate and success/error ratio.
- p50/p95/p99 latency.
- CPU utilization/quota and throttling.
- Container memory usage/limit.
- Heap used/max and post-GC live set.
- Direct/native memory.
- Active/pending connections.
- Executor queue depth/age.
- Resource errors and rejected work.

### 14.2. Resource Drill-Down

Each resource has three panel groups:
1. Utilization: current, ratio, and capacity.
2. Saturation: queue, wait, age, and pressure.
3. Errors: timeouts, rejections, allocation failures, and cleanup failures.

Display limits/capacities on the same chart as usage so viewers can see remaining headroom.

### 14.3. Dependency View

Per DB, HTTP service, Redis, or broker:
- Active connections/streams.
- Pending acquires.
- Request rate and attempt rate.
- Latency/error ratio.
- Retry budget.
- Circuit breaker state.
- Pool lease duration.
- Consumer lag/prefetch/unacked.

### 14.4. Fleet and Instance View

Fleet aggregates show total capacity; per-instance views reveal hotspots. With autoscaling, display replica count and total configured capacity because total concurrency scales with replicas.

## 15. Alerting: From Symptoms to Root Causes

Alerts should reflect user impact or impending resource exhaustion. Avoid alerting on every gauge briefly crossing a threshold.

### 15.1. Three-Layer Alerting

| Layer | Example | Action |
| --- | --- | --- |
| Symptom/SLO | High request p99, rising error ratio | Identify affected service/dependency |
| Resource saturation | Rising pool pending, queue age, CPU throttling | Check capacity and wait paths |
| Resource failure | OOMKilled, FD exhaustion, surging task rejections | Mitigate incident and protect the system |

Symptom alerts generally take priority over standalone utilization alerts because they map directly to user experience.

### 15.2. Combining Thresholds and Duration

90% CPU utilization for 10 seconds can be a normal burst. Sustained 90% along with throttling and rising p99 is a different situation.

Alerts may require:
- Threshold exceeded continuously over a duration.
- High error ratio with a minimum request floor.
- Queue age exceeding deadline/SLO.
- Persistent pending acquires.
- Memory near limit with a rising trend.
- Occurrence of OOM events or critical rejections.

Choose windows based on rate of change and SLO. Use multiple short/long windows to avoid both false positives and late detection.

### 15.3. Do Not Alert Only on High Pool Utilization

A pool at 100% active with zero pending, low acquire latency, and good request latency may simply be efficient utilization. Alerts should evaluate pending waits, acquire timeouts, and lease durations.

### 15.4. Do Not Alert Only on High Heap Used

High heap used right before GC can be normal. Watch post-GC live set, GC pauses, allocation rate, direct memory, and container headroom.

## 16. PromQL Examples for USE Signals

The metric names below are illustrative; adapt them to your exporter, Micrometer registry, and version.

### 16.1. Connection Pool Utilization

~~~promql
pool_active_connections
/
pool_max_connections
~~~

If `max` can be 0 or missing, guard the denominator condition before alerting.

### 16.2. Executor Queue Saturation

~~~promql
executor_queue_depth
/
executor_queue_capacity
~~~

Combine with queue wait histogram and rejected counter:

~~~promql
sum by (executor) (
  rate(executor_rejected_total[5m])
)
~~~

### 16.3. Acquire Timeout Ratio

~~~promql
sum by (pool) (rate(pool_acquire_timeout_total[5m]))
/
clamp_min(
  sum by (pool) (rate(pool_acquire_attempts_total[5m])),
  1e-9
)
~~~

The denominator must count all requested acquires, including both successes and failures. Do not use a counter that only increments on successful acquires, because when the pool fails the ratio will be wrong or exceed 100%. Metric names in this example are suggested instrumentation names; adjust to your actual library.

### 16.4. Container Memory Utilization

~~~promql
container_memory_working_set_bytes
/
container_spec_memory_limit_bytes
~~~

This is the ratio of working set to limit, not a replacement for cgroup `memory.current`/`max`. Exclude containers without limits or sentinel metric values.

### 16.5. CPU Throttling Ratio

If the exporter provides throttled periods and total periods:

~~~promql
rate(container_cpu_cfs_throttled_periods_total[5m])
/
clamp_min(
  rate(container_cpu_cfs_periods_total[5m]),
  1e-9
)
~~~

This is the ratio of periods experiencing throttling, not the fraction of CPU time lost. You can also track throttled seconds and CPU quota utilization.

### 16.6. p99 Resource Wait

~~~promql
histogram_quantile(
  0.99,
  sum by (le, pool) (
    rate(pool_acquire_duration_seconds_bucket[5m])
  )
)
~~~

## 17. Example USE Alert Set

Metric names and thresholds are examples only. Production thresholds must be based on baselines, SLOs, capacity, and load tests.

| Alert | Suggested Condition | Severity |
| --- | --- | --- |
| Container memory near limit | cgroup usage > 90% limit sustained and trending up | Warning/Critical depending on headroom |
| Container OOM event | OOM kill counter increases or Pod OOMKilled | Critical |
| Heap pressure | post-GC live set > 85% heap max over multiple cycles and GC pause rising | Warning |
| Direct memory pressure | direct used near cap and allocation failures appear | Critical |
| CPU saturation | high quota utilization with throttling/PSI and rising latency | Warning/Critical |
| Pool saturated | active=max, pending > 0, and acquire p99 exceeds budget | Warning |
| Pool acquire errors | acquire timeout ratio exceeds SLO | Critical |
| Executor saturated | queue age exceeds task deadline or rejections rise | Warning/Critical |
| FD exhaustion | FD ratio near soft limit with EMFILE | Critical |
| Cleanup backlog | oldest cleanup age exceeds SLA and queue bytes rise | Warning |
| Resource error burst | sharp spike in native/thread/connection errors | Critical by type |

### 17.1. Alerts Must Have Runbooks

Every alert should include:
- Resource and scope.
- Metric/query and evaluation window.
- Current capacity/limit.
- User-facing impact.
- Drill-down dashboard.
- First verification step.
- Safe load-shedding/mitigation actions.
- Owner/escalation path.

A "CPU high" alert is not enough for an on-call engineer to know whether to add CPU, reduce batch sizes, check throttling, or hunt down a busy loop.

## 18. Linking Metrics with Traces and Logs

A request may pass through multiple resources:
- Waiting on an executor.
- Waiting on a connection pool.
- Calling an HTTP dependency.
- Reading a response body.
- Decoding buffers.
- Writing to a database.

Traces should have spans or events for each phase with attributes:
- queue wait duration.
- pool acquire duration.
- connection reused/new.
- attempt number.
- deadline remaining.
- resource class.
- cancellation reason.
- payload size bucket.
- dependency name.

Do not record secrets, tokens, or sensitive payloads in spans. Use structured logs to capture cleanup failures, resource generation, and error causes when needed.

## 19. Designing Instrumentation in Java

Micrometer or OpenTelemetry can help standardize metrics, but naming and tags must be intentional.

Example gauge for active connections and counter for timeouts:

~~~java
Gauge.builder("resource.pool.active", pool, Pool::activeCount)
        .tag("pool", "primary-db")
        .register(registry);

Counter acquireTimeouts = Counter.builder("resource.pool.acquire.timeout")
        .tag("pool", "primary-db")
        .register(registry);
~~~

On an acquire timeout, call `acquireTimeouts.increment()` exactly once per counted event.

Measuring duration with a Timer/histogram:

~~~java
Timer acquireTimer = Timer.builder("resource.pool.acquire")
        .tag("pool", "primary-db")
        .publishPercentileHistogram()
        .register(registry);

ConnectionLease acquire() {
    return acquireTimer.record(() -> pool.acquire());
}
~~~

This snippet illustrates API style; method names and return types should be adjusted for your pool and Micrometer version. Do not create new meters per request ID or dynamic key.

### 19.1. Counters Increment per Event, Not Reset

Counters for acquire timeouts, rejected tasks, or OOM events should increase monotonically over the process lifetime. The backend calculates rate/increase. Counter resets on process restart are normal; queries must handle resets.

### 19.2. Gauges Must Have Long-Lived Owners

Gauges hold a reference to an object or supplier. Do not register a gauge per request and let the callback capture an object without a clear lifecycle. Register once for the pool/executor owner and deregister on owner shutdown if required by the registry.

### 19.3. Do Not Let Instrumentation Slow Down the Hot Path

Avoid:
- High label cardinality.
- Synchronous remote exports on the request path.
- Logging stack traces for every repeated timeout.
- Histograms with too many buckets.
- Scraping more frequently than warranted by the benefit.
- Continuously creating dynamic meters.

Metrics must be lightweight and bounded just like the resources they monitor.

### 19.4. JVM, Linux, and Container Data Sources

Combine application instrumentation with JVM and OS metrics:

| Source | Appropriate Data |
| --- | --- |
| Micrometer/application metrics | Pools, executors, queues, operation latency, rejections, and timeouts |
| JMX/BufferPoolMXBean | Heap pools, direct/mapped buffers, threads, and GC |
| JFR | Allocations, GC, thread contention, socket/file I/O, and time-ordered events |
| Native Memory Tracking | Native memory categories tracked by the JVM |
| cgroup files | CPU quota/throttling, memory usage/limit/events, and PSI if available |
| /proc and OS tools | FDs, process RSS, threads, socket states, and process limits |
| Broker/database/client metrics | Consumer lag, unacked, connections, and dependency-side saturation |

Linux examples, depending on container permissions and namespaces:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.pressure
cat /proc/<pid>/limits
ls /proc/<pid>/fd | wc -l
ss -s
~~~

Cgroup v1 paths differ from cgroup v2; some PSI or stat files do not exist on every kernel. For detailed socket inspection, use appropriate OS tools and filter by process/network namespace. Do not shell out to heavy commands on every request; collect on a reasonable schedule or use a dedicated exporter.

## 20. USE Investigation Workflow

When latency or errors increase:

1. Identify the user-facing symptom and affected service/instances.
2. Select suspect resources along the dependency path.
3. Check utilization against capacity in the right scope.
4. Check saturation: queue depth, oldest age, wait duration, pressure.
5. Check error counters by phase.
6. Compare per-instance metrics against fleet aggregates.
7. Cross-reference traces to pinpoint whether time is spent in queue, acquire, I/O, or compute.
8. Check logs for exceptions and resource lifecycle events.
9. Reduce admission or concurrency if a dependency is saturated.
10. Increase capacity only when CPU, memory, dependencies, and nodes have headroom.
11. Verify after changes: latency, errors, queue age, and resource usage all improve together.

### 20.1. Example: Low CPU but Slow Requests

Possible causes:
- Workers blocked on I/O.
- Connection pool exhausted.
- Long executor queue.
- Lock contention.
- Increased downstream latency.

Check pool pending, executor queue age, thread dumps, and traces. Do not increase CPU requests simply because latency increased.

### 20.2. Example: Stable Heap but Rising Container Memory

Possible causes:
- Growing direct buffers or native allocations.
- Rising thread count.
- Growing mmap/page cache.
- Auxiliary processes increasing memory.
- Rising cgroup kernel memory.

Cross-reference NMT, `BufferPoolMXBean`, RSS, and cgroup `memory.stat`.

### 20.3. Example: Low Pool Active but Rising Acquire Timeouts

Possible causes:
- Wrong scope on max pool size metric.
- Connections reserved or pending validation.
- Slow connection creation.
- Pool lock/contention.
- Too-short timeout.
- Connection leak in a subset or pool partition.

Inspect pending count, acquire histogram, creation/validation duration, and pool configuration.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Measuring only utilization | Misses queues and waits | Add saturation metrics |
| Measuring only CPU and heap | Misses FDs, direct, native, pools | Apply USE per resource |
| Using requests as CPU/memory capacity | Wrong ratios | Use enforced quotas/limits |
| Merging all timeouts into one counter | Unknown failing phase | Classify timeout origin |
| Looking only at averages | p99 and outliers hidden | Histograms and per-instance views |
| Alerting immediately on pool active=max | False positives when there are no waiters | Combine with pending and acquire latency |
| Alerting on high heap used pre-GC | False positives | Use post-GC live set and pauses |
| Using raw URL/user ID as labels | Cardinality explosion | Finite labels; details in traces/logs |
| Summing metrics across scopes | Double counting | Identify process/container/Pod/node clearly |
| Not exporting capacity denominators | Meaningless ratios | Export limit/configuration metrics |
| Looking only at fleet average | Hides saturated instances | Per-instance max/percentiles |
| Alerts without runbooks | Hard to act on | Attach owner, dashboard, and remediation steps |

## 22. USE Metrics Checklist

- [ ] List all runtime resources to manage.
- [ ] Define the scope and capacity denominator for each metric.
- [ ] Have utilization metrics for CPU, heap, direct/native, threads, FDs, pools, and queues.
- [ ] Have saturation metrics for run queues, PSI, GC pressure, pending acquires, queue age, and waiters.
- [ ] Have error metrics for OOM, rejections, timeouts, allocations, FD/sockets, and cleanup failures.
- [ ] Use gauges, counters, and histograms with proper semantics.
- [ ] Measure durations with histograms for percentile aggregation.
- [ ] Track both item counts and byte budgets for queues/pending payloads.
- [ ] Have both per-instance and fleet views.
- [ ] Ensure labels have finite cardinality and no dynamic IDs.
- [ ] Link metrics with traces/logs without putting sensitive data into labels.
- [ ] Combine symptoms, saturation, and resource errors in alerts.
- [ ] Ensure alerts have evaluation windows, SLO-aligned thresholds, and runbooks.
- [ ] Monitor both heap and off-heap/cgroup memory.
- [ ] Test instrumentation under bursts and dependency degradation.
- [ ] Ensure telemetry does not introduce excessive load or cardinality.

USE turns resource observability from a collection of isolated gauges into a structured set of operational questions. For each CPU, memory region, thread pool, file descriptor, socket, connection pool, and queue, measure utilization against actual capacity, saturation via waiting/pressure, and errors by phase. Combining histograms, queue age, per-instance views, fleet aggregation, and runbooks lets you detect bottlenecks before exhaustion, separate symptoms from root causes, and choose the right load-mitigation action.
