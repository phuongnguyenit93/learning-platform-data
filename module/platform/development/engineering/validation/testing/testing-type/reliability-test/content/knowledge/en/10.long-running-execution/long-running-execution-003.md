# Detecting Memory Leaks, Connection Leaks, and Unreclaimed Resources

## Objectives

A service may work properly during its first few minutes yet degrade after several hours or processing cycles. Memory grows steadily, connection pools run dry, file descriptor counts fail to drop, threads persist after tasks finish, or message consumers hold resources longer than intended. These issues are difficult to spot in short functional tests because individual requests still succeed.

Memory leaks, connection leaks, and other resource leaks reduce serving capacity over time. They can lead to prolonged garbage collection, timeouts, queue backlogs, OS limit exhaustion, or process restarts. Long-running execution tests (soak/endurance tests) help uncover these cumulative trends by repeating a representative workload and observing resources across the entire processing lifecycle.

This lesson belongs to the **Long-Running Execution** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It covers how to:

- Distinguish real leaks from caches, buffers, or legitimate increases in resource utilization.
- Identify memory leaks, connection leaks, and unreclaimed resources.
- Design long-running workloads to expose cumulative issues.
- Measure resource trends, net growth, and recovery times.
- Isolate root causes using metrics, logs, traces, and diagnostic data.
- Set pass/fail criteria, stop conditions, and recovery evidence.

## 1. Understanding Resource Leaks

A resource leak occurs when a component holds a resource longer than its required lifecycle or fails to release it after work completes. Resources may include memory, connections, threads, file descriptors, sockets, locks, subscriptions, buffers, temporary files, or handles to external objects.

Not every increase in utilization is a leak. A cache may grow up to its limit and plateau; a connection pool may open additional connections to handle concurrency; the heap may grow during warm-up and then be reclaimed by the garbage collector. The warning sign is when resources keep accumulating across equivalent cycles and fail to return to an appropriate baseline after load decreases or after objects should have reached the end of their lifecycle.

### Distinguishing Leaks from Legitimate Growth

| Phenomenon | Characteristics | How to verify |
|---|---|---|
| Warm-up | Resource usage rises at startup then reaches a plateau | Compare multiple windows after warm-up |
| Bounded cache | Grows up to limit, then eviction keeps levels stable | Check cache size, eviction, and hit ratio |
| Reusable buffer/pool | Scales with load then retains capacity for reuse | Check pool limits and idle behavior |
| Legitimate data growth | Record or task counts grow with input | Correlate with data creation rate and retention |
| Leak | Resource level rises across equivalent cycles without reclamation | Measure slope, retained objects, resource counts, and drop after idle |

A heap remaining high after load decreases is not necessarily a memory leak: the runtime may keep allocated heap regions for reuse. Inspect objects retained after garbage collection, heap-used trends, RSS/native memory, and evidence of object-retaining references. Similarly, a connection pool keeping connections open is not a connection leak if the count stays within configured limits and connections are reused.

### Diagnostic Questions

1. Which resource is growing: heap, native memory, connections, threads, sockets, or files?
2. Does the increase correlate with the number of processed requests/tasks?
3. After the workload stops or drops, is the resource reclaimed as designed?
4. Which component still holds references to the resource?
5. Is the count bounded or can it grow uncontrollably?
6. Are resources released on success, error, timeout, retry, and cancellation?
7. Does a periodic cycle or a specific request type trigger the increase?

## 2. Memory Leaks: Unreclaimed Memory

### Concept

A memory leak occurs when memory is no longer needed for current operations yet remains reachable via live references, preventing the runtime from reclaiming it. In garbage-collected languages, leaks are usually not from forgetting an explicit free call; they often happen because objects stay referenced in collections, listeners, callbacks, static fields, or background tasks.

Examples:

- A map storing state by request ID without removing entries when the request ends.
- A listener registered every time a session opens without being deregistered on close.
- A cache lacking a size limit or eviction policy.
- A callback capturing a closure that references a large object.
- An internal queue accumulating events faster than it processes them.
- Thread-local variables retaining objects after a thread is returned for reuse.
- Buffers allocated but not returned to a pool when an exception occurs.

In native or unmanaged memory environments, leaks can occur in buffers, direct memory, native libraries, drivers, or handles not managed directly by the garbage collector.

### Memory Regions to Distinguish

| Region | Examples | Signals to monitor |
|---|---|---|
| Managed heap | Objects, collections, strings, DTOs | Post-GC heap used, retained objects, allocation rate |
| Native/off-heap | Direct buffers, native libraries, memory maps | RSS, native memory, direct buffer usage |
| Stack | Thread stacks | Thread count, stack memory, thread lifecycle |
| Cache | In-memory caches, local indexes | Entry count, size, eviction, hit/miss |
| Buffer/pool | Byte buffers, object pools | Pool in-use, idle, allocation and return rates |
| Temporary storage | Temp files, spill files | File count, size, file age, and cleanup |

RSS (resident set size) measures physical RAM currently held by the process; it is not identical to heap used. Heap used may drop after GC while RSS stays high because the runtime keeps committed memory pages. Conversely, native memory can grow even while the heap remains flat. Watching only one chart—heap or RSS—is therefore insufficient.

### Signs of a Memory Leak

- Heap used after equivalent GC cycles increases steadily.
- Object counts of a given type rise even when active request counts are unchanged.
- Retained heap grows over time.
- Old generation or long-lived memory spaces expand continuously.
- GC runs more frequently, pause times lengthen, or allocation rates spike abnormally.
- Native memory or direct buffers grow without corresponding heap growth.
- Processes hit OOM or restart after a roughly consistent interval.
- After workload stops and tasks finish, resource levels do not drop as expected.

Do not use a single heap increase as conclusive proof of a leak. Compare snapshots taken under equivalent conditions, particularly after workload and GC reach comparable states.

## 3. Common Causes of Memory Leaks

### Unbounded Collections

A map or list keyed by ID can grow with request count. Without a TTL, size bound, or removal on completion, memory grows over time.

Illustrative example:

~~~java
static final Map<String, RequestContext> contexts = new ConcurrentHashMap<>();

void handle(Request request) {
    contexts.put(request.id(), buildContext(request));
    process(request);
}
~~~

If the context is no longer needed after the request finishes, it requires an explicit lifecycle and removal path executed even when exceptions occur. Removing entries only on the success path can cause leaks primarily during dependency timeouts or error handling.

### Uncancelled Listeners, Callbacks, and Subscriptions

Registering a listener creates a reference from publisher to subscriber. If the subscriber finishes but the listener remains registered, related objects cannot be reclaimed.

Verify all paths:

- Listener registration on success.
- Deregistration when a session or request closes.
- Cleanup when initialization fails midway.
- Cleanup on timeout or cancellation.
- Cleanup during service shutdown or worker replacement.

### Unbounded Caches

Caching can be a valid design yet become a leak source when keys have unbounded cardinality or values never expire. Examples include using user IDs, request IDs, or arbitrary URLs as keys without TTL and eviction.

Verify:
- Maximum size or weight limits.
- TTL and expiration policies.
- Hit/miss and eviction ratios.
- Key insertion rate versus deletion rate.
- Key cardinality by tenant or request type.
- Behavior when a single tenant creates many unique keys.

### Thread-Local Storage and Request Contexts

Thread pools reuse threads. If request context or data is stored in thread-local variables without clearing after execution, data can persist across requests and hold references to large objects or sensitive information.

Verify that cleanup executes inside a `finally` block or equivalent mechanism, even on exceptions, timeouts, or cancellations.

### Unconsumed Queues and Tasks

Queue growth can be legitimate backlog during bursts, but if producers consistently outpace consumers, memory holding queued messages can grow without bound. This may be a capacity issue rather than an individual object leak, yet its memory impact is similar.

Monitor message counts, message age, payload sizes, enqueue/completion rates, and memory on both broker and consumer.

## 4. Connection Leaks: Connections Not Returned to Pool or Closed

### Concept

A connection leak occurs when a connection acquired from a pool or opened to a dependency is not returned or closed after the operation completes. Connections can be database connections, HTTP connections, sockets, broker channels, or sessions to external services.

When a connection pool is exhausted, new requests wait, time out, or fail even though the database and service still have capacity. Some leaks only occur when an exception is thrown, a transaction is aborted, or a response stream is left unclosed.

### Correct Connection Lifecycle

~~~text
Acquire connection
       |
       v
Execute operation
       |
       +---- success ----+
       |                 |
       +---- exception --+
       |                 |
       +---- timeout ----+
       |                 |
       +---- cancel -----+
                         |
                         v
               Close/return connection
                         |
                         v
                 Pool can reuse it
~~~

A borrowed connection must have a clear termination point. With connection pools, the connection typically must be returned to the pool rather than physically closing the underlying socket each time. If a connection is broken, the pool or driver may discard it and open a replacement per policy.

### Signs of a Connection Leak

- Active connections rise steadily while concurrency and workload remain stable.
- Idle connections are low or zero even when pool configuration permits them.
- Pending acquisitions or connection wait times rise.
- The pool frequently hits maximum size.
- Requests time out waiting for a connection while the database is not saturated.
- Session counts on the database side grow and do not drop after requests finish.
- Connection age exceeds expected lifecycles.
- Pool leak detection logs connections borrowed for too long.
- Socket/file descriptor counts rise in proportion to dependency calls.

Distinguish connection leaks from pool mis-sizing or workload exceeding capacity. If all connections are occupied by valid long-running queries, the problem may be concurrency or query latency. Inspect stack traces of borrowing threads, hold durations, and associated request states.

### Common Paths That Leak Connections

- Acquiring a connection and throwing an exception before returning it to the pool.
- Failing to close a ResultSet, Statement, cursor, or response body.
- Opening a transaction without committing, rolling back, or ending it.
- Client timing out while the server or stream continues holding the connection.
- Retries opening additional connections while prior calls remain unfinished.
- Failing to close an HTTP response when reading only part of the body.
- Workers stopping mid-operation without running cleanup.
- Pools not shutting down when the application stops or reloads.

Use scoped resource management (`try-with-resources`, context managers, or `finally` blocks) and test error paths. Never verify only the happy path.

## 5. Other Resources That Can Leak

Leaks are not restricted to memory and connections. A long-running process can exhaust OS limits or accumulate operational state.

| Resource | Signs | Potential causes |
|---|---|---|
| File descriptor | FD count grows, errors opening files/sockets | Unclosed files, sockets, or pipes |
| Socket | Long-lived sockets, ephemeral port exhaustion | Unclosed connections or missing timeout cleanup |
| Thread | Thread count grows per cycle | Newly created threads never exit, executors not shut down |
| Timer/scheduler | Periodic task count rises | Repeatedly scheduling without cancelling old tasks |
| Lock/semaphore | Waiters increase or locks held indefinitely | Failing to release on exception or stuck owners |
| Buffer/native handle | Native memory or handle count grows | Buffers not returned or native resources unreleased |
| Temporary file | File count/disk space grows | Not deleted on success or failure |
| Subscription/consumer | Consumer or listener count grows | Failing to unsubscribe at lifecycle end |
| Process/child process | Zombie or lingering child processes | Failing to wait for or terminate child processes per lifecycle |
| Transaction/cursor | Long-running open transactions, growing cursors | Failing to commit/rollback or close cursors |

Some resources may be retained intentionally. For instance, thread pools keep a fixed number of threads for reuse; connection pools hold idle connections; file caches keep files open by design. Compare against the desired state and configured limits rather than demanding every metric drop to zero.

## 6. Designing Long-Running Tests to Expose Leaks

Short tests may lack enough time for a leak to accumulate to an observable impact. Soak tests sustain representative workloads long enough to uncover trends and differences across cycles.

### Defining Hypotheses and Duration

Example hypothesis:

> Under a steady workload of read/write requests and background tasks, post-GC heap, active connections, thread counts, and file descriptors will plateau after warm-up; after each processing cycle, temporary resources must be released or return to the defined baseline band.

Duration must reflect the accumulation rate and operational cycles:
- A fast-growing leak may surface within tens of minutes.
- Leaks triggered only on retries or batches may require multiple cycles.
- Periodic resources such as schedulers, log rotation, or connection refreshes must execute across their respective cycles.
- Slow leaks may take hours or days; if running long enough is infeasible, document conclusion limits and use supplementary checks.

Do not pick a duration merely because of a familiar number. Estimate the growth rate needed for detection and ensure enough cycles run to separate trends from noise.

### Soak Test Phases

~~~text
Prepare and record baseline
          |
          v
Startup / warm-up
          |
          v
Steady workload across cycles
          |
          v
Measure resources and state after each cycle
          |
          v
Controlled idle or load-reduction phase
          |
          v
Verify whether resources are reclaimed
          |
          v
Repeat cycles / inject bursts / test error paths
          |
          v
Evaluate trends and stop conditions
          |
          v
Cleanup, reconciliation, and reporting
~~~

A good test does not run flat at a single load level endlessly. Combine load cycles, idle periods, bursts, retries, exceptions, and cancellations to trigger different cleanup paths.

### Representative Workloads

Specify:
- Request mix and read/write ratios.
- Arrival rate, concurrency, and payload sizes.
- Tenant counts, key cardinality, and skew.
- Success, timeout, retry, and cancellation rates.
- Background tasks, batches, and scheduler timings.
- Session or stream hold durations.
- Connection open/close frequency.
- Cache and data states.
- Background load from other components.

Running only a simple endpoint can miss leaks residing in a specific request type. Cover execution paths with varying resource lifecycles, especially streaming operations, long queries, file handling, transactions, and retries.

## 7. Measuring Trends Instead of Instantaneous Values

Leaks typically manifest as cumulative growth. Store time series and compare windows under equivalent workloads.

### Memory Metrics

- Heap used before and after GC.
- Old generation or long-lived object spaces.
- Allocation rate and promotion rate.
- GC count, pause duration, and CPU time spent on GC.
- RSS/process resident memory.
- Native/off-heap/direct buffer usage.
- Object counts by class or data type.
- Retained heap and dominator trees from heap analysis when needed.

A strong indicator is post-GC heap rising across multiple cycles with the same completed request count, while a set of unneeded objects remains held by the same reference chain.

### Connection Metrics

- Active, idle, and total connections in the pool.
- Pending acquisitions and acquisition timeouts.
- Connection hold time and age.
- Session counts on the database or dependency side.
- Long-running open transactions and open cursor counts.
- Connection creation/close rates.
- Socket counts and TCP states when investigating.

Track the ratio between borrowed connections and actual concurrency. If active connections continue rising after requests finish, investigate connection returns or lingering background requests.

### OS Resource Metrics

- File descriptor count per process.
- Thread count and thread states.
- Socket count and connection states.
- Temporary file count and disk usage.
- Child processes and native handles.
- Registered timers, subscriptions, and consumers.
- Lock waits and semaphore waiters.

### Measuring Net Growth and Slope

Compare resources after each equivalent cycle:

\[
\Delta R_i = R_{\text{after cycle }i} - R_{\text{before cycle }i}
\]

If net growth stays positive across multiple cycles, investigate further. For a time series, estimate the slope:

\[
\text{Resource growth rate} =
\frac{R_{\text{end}} - R_{\text{start}}}{T_{\text{end}} - T_{\text{start}}}
\]

Do not conclude a leak solely from a positive slope during warm-up or when legitimate stored data is growing. Compare against request/task counts, cache policies, workloads, and idle states. If resources plateau, the long-term slope should approach zero.

### Post-Idle Observation

After stopping the workload, allow in-flight operations to finish within deadlines and give the runtime a chance to clean up or run GC appropriately. Then observe:
- Heap used and retained objects.
- Active/idle connections.
- Thread, FD, and socket counts.
- Remaining queues, tasks, and subscriptions.
- Temporary files and buffers.
- Whether resources return to baseline bands or desired states.

Do not demand that RSS or pool sizes always drop back to initial values. Runtimes may hold heap or pools for reuse. Inspect actually used resources, retained objects, and configured bounds.

## 8. Isolating Memory Leaks with Evidence

When metrics show rising memory, the next step is identifying the memory region and retained objects.

### Investigation Procedure

1. Confirm workload, request/task counts, and configurations match across comparable windows.
2. Separate heap, native memory, direct buffers, and RSS.
3. Compare post-GC heaps or snapshots under identical workload states.
4. Identify classes/object types growing abnormally.
5. Find retaining reference paths (retaining paths).
6. Correlate with the requests, caches, listeners, queues, or schedulers allocating those objects.
7. Verify whether those objects are still needed by business logic.
8. Repeat the workload to confirm the trend and verify the fix.

Heap dumps or memory profiles may contain sensitive data. Collect them only in appropriate environments with proper permissions, protect files per policy, and delete them per retention rules. Never include sensitive contents in general reports.

### Allocation vs. Retained Memory

A high allocation rate is not necessarily a leak. An application may allocate many temporary objects and reclaim them normally. Retained memory shows objects still held after they are no longer directly used.

- Allocation profiles locate where objects are created.
- Heap snapshots reveal currently live objects.
- Retaining paths identify who holds references to them.
- GC logs clarify collection behavior and pauses.
- Native memory profiles help investigate memory outside the managed heap.

If allocation is high yet post-GC heap remains flat, the issue may be GC pressure or performance optimization rather than a leak. If post-GC heap rises across cycles and retained objects increase, a leak is more likely.

### Example

A service records every request in a `recentRequests` map. During a soak test, key count grows nearly linearly with total requests. A heap dump reveals a static map holding every entry without eviction. This is more direct evidence than simply seeing RSS rise.

If the map is a bounded cache yet the hit ratio drops, distinguish cache policy defects from leaks. The fix may require a TTL, maximum size, or removing entries at request end; regression tests must prove size plateaus under equivalent workloads.

## 9. Isolating Connection Leaks

Connection leaks are typically caught through pool metrics and connection hold times.

### Pool Analysis

Monitor simultaneously:
- Maximum pool size.
- Active connections.
- Idle connections.
- Pending borrowers/waiters.
- Acquisition latency and timeouts.
- Usage/hold duration.
- Connection validation failures.
- Evicted and newly created connections.

If active connections creep toward the maximum while active requests do not grow proportionally, connections are likely being held. If pending acquisitions rise due to slow queries, it may be a dependency bottleneck rather than a leak. Combine stack traces or pool leak detection to pinpoint the borrowing site.

### Testing Termination Paths

Create scenarios for:
- Successful requests.
- Queries throwing exceptions.
- Transaction rollbacks.
- Database wait timeouts.
- Client cancellations during running queries.
- Partially read response streams.
- Retries after connection resets.
- Worker shutdown while holding connections.

After each scenario, verify connections are returned or removed from the pool properly. Check `finally` blocks, context managers, and automatic resource management APIs carefully.

### Connection Leak Example

A handler borrows a database connection, executes a query, and serializes the result. If serialization throws an exception before the cleanup block, the connection stays held. Happy-path tests miss this; tests with malformed data or serialization errors cause active connections to climb with each iteration.

Tests must repeat the failure path enough times, monitor active/idle/pending counts, and verify the pool retains capacity. After fixing, rerun the identical workload and compare connection hold durations.

## 10. Checking Lifecycle Reclamation of Other Resources

For every resource, define its lifecycle from acquire/create to release/close/cancel. Failure paths must also include cleanup.

### Lifecycle Matrix

| Resource | Create/Borrow | Normal termination | Failure paths to test |
|---|---|---|---|
| File | Open/create | Close/delete | Exceptions, parse failures, cancellation |
| Socket | Connect/accept | Close or return to pool | Timeouts, resets, peer disconnects |
| Thread/executor | Create/submit | Complete/shutdown | Task exceptions, service shutdown |
| Timer | Schedule | Cancel/dispose | Cancelled owners, duplicate scheduling |
| Subscription | Subscribe | Unsubscribe | Consumer restarts, handler failures |
| Lock/semaphore | Acquire | Release | Exceptions, timeouts, owner cancellation |
| Buffer | Allocate/borrow | Release/return to pool | Partial reads/writes, exceptions |
| Temporary file | Create | Delete | Crashes, retries, failed processing |
| Transaction/cursor | Begin/open | Commit/rollback/close | Timeouts, deadlocks, worker stops |

A resource lifecycle should have a clear owner. If ownership transfers from component A to B, specify the handoff point and which party is responsible for release. Ambiguous ownership is a common cause of leaks.

### Shutdown and Restart

Verify service shutdown:
- Stop accepting new work.
- Wait for or cancel running tasks per deadline.
- Close consumers, subscriptions, and schedulers.
- Return or close connections.
- Close files, sockets, and buffers.
- Shut down executors/thread pools.
- Log lingering resources if shutdown is incomplete.

Restarts can mask leaks because new processes start with clean memory. Never use periodic restarts as proof that a leak is resolved. Detect trends within a single process lifetime and verify proper cleanup.

## 11. Setting Pass/Fail Criteria for Soak Tests

Criteria should reflect SLOs, resource limits, workload characteristics, and acceptable growth. Never use a single generic threshold across all services.

A criteria set may include:

| Category | Sample criteria | Evidence |
|---|---|---|
| Memory | Post-GC heap reaches a plateau; retained objects do not grow per cycle | Heap time series, snapshots/profiles |
| Native memory | RSS/native usage stays within limits without abnormal slope | Process metrics, native profiles |
| Connections | Active connections return to expected range; no prolonged rise in pending waiters | Pool metrics, DB sessions |
| Threads | Thread count plateaus; does not grow per request/task | Thread metrics/dumps |
| Files/sockets | FD/socket counts stabilize and release after idle | OS/process metrics |
| Queues | Backlog age and depth do not grow unbounded | Queue metrics |
| Service SLIs | Success ratio and latency meet targets across the whole window | SLI dashboards |
| Recovery | Resources and SLIs return to acceptable ranges after load/faults | Before/after metrics |
| Correctness | No missing, duplicate, or invalid data beyond limits | Reconciliation, invariant checks |

Criteria should state:
- Workload and duration.
- Warm-up and measurement windows.
- Absolute limits per resource.
- Maximum net growth or slope if justified.
- Idle/cleanup time to verify reclamation.
- Safety stop conditions.
- Number of cycles to observe.
- How to handle missing metrics or incomplete telemetry.

### Do Not Require "Memory Must Drop to Zero"

Running applications always require memory, threads, connections, and caches. The goal is for resources to be managed within limits, show an appropriate plateau, and not grow unbounded with completed work volume.

For instance, a pool may hold 20 idle connections after load for reuse; that is not a leak if the pool size is within configuration, connections pass validation, and they close on shutdown. Conversely, 20 active connections remaining held with no requests and no clear owner warrant investigation.

## 12. Stop Conditions and Safety in Long-Running Tests

Soak tests consume resources over extended periods and can exhaust environments if an actual leak occurs. Define stop conditions prior to running.

Stop or throttle load when:
- Memory, disk, FDs, or connections approach safety limits.
- GC pauses or error ratios breach thresholds.
- Queue age grows uncontrollably.
- Service restarts or OOMs recur.
- Test load impacts out-of-scope components.
- Telemetry drops enough data to make evaluation impossible.
- Kill switches or cleanup mechanisms fail to operate.

When stopping:
1. Stop generating new workload.
2. Let running requests/tasks finish or cancel per deadline.
3. Capture snapshots and timestamps before cleanup if safe.
4. Remove injected faults if any.
5. Reconcile indeterminate transactions and tasks.
6. Release test resources per the runbook.
7. Verify pools, queues, and services have returned to a safe state.

Do not keep running just to gather more data once thresholds risking environment damage are breached. If stopped early, document the duration and scope of collected data to bound the conclusions.

## 13. Practical Example: Leak Appearing Only After Many Failed Requests

Suppose a file-processing API executes these steps: receive request, open temporary file, read contents, write metadata to the database, and return result. On the happy path, the file closes and the connection returns to the pool. However, if the file is malformed, an exception is thrown before the cleanup block.

### Experiment Design

- Prepare a dataset containing valid and malformed files.
- Record baseline heap, FD count, active/idle connections, threads, and throughput.
- Warm up with a mixed workload.
- Repeat cycles of 80% valid files and 20% malformed files for the planned duration.
- Include a short idle window after each cycle to observe resource release.
- Collect error logs, file IDs, request IDs, and pool metrics.
- Set stop conditions for FDs, memory, pool wait, and error ratio.

### Observed Symptoms

After each cycle, the file descriptor count increases and fails to drop during idle periods. Active connection pool counts also creep up slightly whenever malformed files are processed. Throughput initially holds steady, but after some time requests begin waiting for connections and timing out.

### Isolation

- File descriptor traces show file handles still open from the parse-failure branch.
- Pool leak detection reveals connections borrowed in the handler are not returned when serialization fails.
- Heap does not grow significantly, so the primary problem is not a memory leak.
- Failed task counts correlate with FD/connection increases.

### Fix Verification Criteria

After moving cleanup into a mechanism guaranteed to execute on all termination paths:
- Repeat the exact workload and duration.
- FDs and active connections reach a plateau.
- During idle periods, temporary resources return to expected ranges.
- Pending acquisitions do not increase.
- Success ratio for valid files does not degrade.
- Malformed files are reported accurately without leaking resources.
- No files or transactions remain in indeterminate states.

This example demonstrates that leaks can live exclusively on exception branches. Running only valid data in long-running tests can still miss the bug.

## 14. Common Mistakes

**Concluding a leak solely from rising RSS.** The runtime may keep allocated memory regions. Check post-GC heap, retained objects, and native memory separately.

**Treating cache growth as a leak.** Verify limits, TTL, eviction, and plateaus before concluding.

**Testing only the happy path.** Leaks frequently arise on exceptions, timeouts, retries, or cancellations. Cover different termination paths.

**Measuring only the start and end of the test.** You may miss when a leak began or cyclic resource climbs. Collect time series and cycle markers.

**Omitting idle periods.** Under continuous load, it is hard to tell if resources are reclaimed once work ends. Add controlled idle windows.

**Restarting processes to clean metrics.** Restarts hide trends and fail to prove correct resource lifecycles. Measure long enough within the same process.

**Increasing pool size to hide a connection leak.** Larger pools only delay exhaustion and can increase database pressure. Locate the holder and fix the lifecycle.

**Failing to distinguish leaks from capacity bottlenecks.** High active connections may reflect slow queries; growing queues may reflect too few workers. Cross-check owners, hold times, throughput, and dependency latency.

**Not saving snapshots and configurations.** Makes before/after comparisons or root-cause reproduction impossible. Tag all evidence with Experiment ID and version.

**Cleaning up data before investigating.** Deleting files or resetting pools too early can destroy evidence. Capture needed diagnostics before cleanup if safe and permitted.

## 15. Leak Detection Checklist for Long-Running Tests

- [ ] Defined memory leaks, connection leaks, and resource leaks relevant to the system.
- [ ] Distinguished leaks from warm-up, caches, buffer pools, and legitimate data growth.
- [ ] Recorded baseline heap, RSS/native memory, connections, threads, FDs, sockets, and queues.
- [ ] Workload covers success, exceptions, timeouts, retries, cancellations, and shutdowns.
- [ ] Duration and cycle count match the accumulation rate to detect.
- [ ] Included warm-up, steady workload, and idle/cleanup phases.
- [ ] Monitored time series, net growth, and slopes across cycles.
- [ ] Inspected post-GC heap, retained objects, and native memory separately.
- [ ] Monitored active/idle/pending connections and hold durations.
- [ ] Checked files, sockets, threads, timers, subscriptions, buffers, and temporary files.
- [ ] Established stop conditions when resources or SLIs breach safety thresholds.
- [ ] Saved diagnostic evidence securely and linked it to an Experiment ID.
- [ ] Re-verified fixes under identical workloads and conditions.
- [ ] After cleanup, resources plateau or return to desired ranges.
- [ ] No transactions, tasks, or test files remain in indeterminate states.

Detecting memory leaks, connection leaks, and unreclaimed resources requires observing resource lifecycles across many cycles, not just checking a single request. When representative workloads are repeated, resources are measured over time, error paths are executed, and results are reconciled after idle phases, teams can spot leaks early, distinguish them from legitimate usage, and prove that fixes restore stable behavior in long-running tests.
