# Comparing Platform Threads and Virtual Threads Under the Same Downstream Budget

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap, threads, files, sockets, connection pools, and buffers; control allocation and reclamation lifecycles; configure timeouts and load limits; and monitor JVM/container metrics to resolve bottlenecks or leaks. Virtual threads let you run many blocking I/O tasks with lower thread overhead, but they do not increase the capacity of databases, HTTP dependencies, sockets, CPU, or memory.

This lab compares two execution models under the same workload: a platform thread pool and virtual-thread-per-task. Both share the same admission cap, downstream concurrency permits, outbound rate budget, timeouts/deadlines, retry policy, and fault profile. The goal is to measure benefits in thread scheduling and holding many I/O-waiting tasks while proving that downstream resources remain bounded identically.

## 1. Learning Outcomes

After this lab, you will be able to:

- Explain the differences between platform threads and virtual threads in the JVM.
- Design a benchmark that holds workload and downstream budgets constant.
- Bound accepted operations, concurrent downstream calls, and attempt rates.
- Compare queueing, throughput, p95/p99, CPU, heap/RSS, thread counts, and connection usage.
- Inject downstream latency, resets, blackholes, and recovery.
- Verify that timeouts/cancellation release connection leases and semaphore permits promptly.
- Recognize when virtual threads improve scalability and when the bottleneck remains in a dependency.
- Detect pinning, unbounded task creation, and resource retention.

## 2. Questions to Verify

Main hypothesis: for predominantly blocking I/O workloads, virtual threads can serve many waiting operations without dedicating one platform thread per operation. However, if a downstream allows only 64 concurrent calls and 250 attempts/second, both models must obey that exact budget.

Questions to answer:

1. Under the same offered load, which model achieves higher useful throughput?
2. How do p95/p99 and timeout rates change when the downstream slows down?
3. How do platform thread count, virtual thread count, RSS, and heap change?
4. How many operations are waiting for a downstream permit?
5. Do active downstream calls or attempt rates ever exceed their caps?
6. Under dependency blackholes/resets, are resources released within the deadline?
7. After removing faults, how quickly do pools, queues, and latencies recover?

Do not assume beforehand that virtual threads are always faster. For CPU-bound workloads, CPU quota and algorithms generally govern throughput; virtual threads do not add CPU cores.

## 3. Platform Threads vs. Virtual Threads

| Property | Platform Thread | Virtual Thread |
|---|---|---|
| Mapping | Typically tied to a native OS thread for most of its lifecycle | Scheduled by the JVM across a pool of carrier platform threads |
| Creation cost | Higher; each thread requires native thread/stack resources | Significantly lower for many blocking tasks |
| Blocking I/O | Typically blocks the platform thread while waiting | Many blocking operations can park/unmount and yield the carrier |
| CPU-bound tasks | Competes for CPU like any other thread | Does not add CPU cores; still competes for CPU |
| Limits | OS threads, stacks, pids, scheduler, and pool size | Heap/object state, scheduler/carriers, downstream resources |
| Concurrency management | Typically uses a bounded thread pool | Can use virtual-thread-per-task, but still requires admission limits |

A virtual thread is a concurrency abstraction, not a resource quota. One million virtual tasks can still retain payloads, timers, futures, trace contexts, or wait on a small connection pool; that can drive up heap and queue pressure.

## 4. Principles of Fair Comparison

Change only the execution model. Keep constant:

- Same JDK build, JVM flags, heap size, GC, and container CPU/memory limits.
- Same downstream test server/proxy and protocol.
- Same request trace, payload size, arrival rate, and concurrency ramp.
- Same global in-flight admission cap.
- Same downstream concurrency semaphore/bulkhead.
- Same outbound rate limit and retry budget.
- Same connect/read/overall deadlines.
- Same timeout, cancellation, and response-body cleanup.
- Same metrics, tracing sampling, and warm-up duration.

If pool sizes, timeouts, payloads, or downstream connection limits are also changed, differences cannot be attributed to the thread model.

## 5. Budgets Used in the Lab

The values below are illustrative lab settings; replace them with measured capacities from your test environment:

| Budget | Fixed Value | Meaning |
|---|---:|---|
| Max accepted in-flight operations | 256 | Total active + queued/parked root operations |
| Downstream concurrent calls | 64 | Hard cap before calling the dependency |
| Downstream attempt rate | 250 attempts/s | Shared token bucket, max burst 50 |
| Platform workers | 64 | Max native workers in the platform branch |
| Platform executor queue | 192 | Total platform capacity is 64 + 192 = 256 |
| Virtual executor | Per-task | Each accepted operation gets a virtual thread; admission still capped at 256 |
| Overall request deadline | 800 ms | Measured from request receipt, including queue/acquire/call/cleanup |
| Connect timeout | 150 ms | Must not exceed remaining deadline |
| Response/read timeout | Up to 500 ms | Must still fit within the overall deadline |
| Retries | Max 2 attempts total | Retry only safe operations with remaining deadline/budget |

The downstream cap of 64 and attempt rate of 250/s are enforced independently of the executor. Platform thread count is not downstream capacity; virtual thread count is not downstream capacity either.

## 6. Lab Diagram

```text
             Same load generator / request trace
                         |
                         v
              Shared rate + admission gate
                  max in-flight = 256
                         |
             +-----------+-----------+
             |                       |
             v                       v
      Platform executor       Virtual executor
      64 workers              virtual thread/task
      queue 192               accepted tasks <= 256
             |                       |
             +-----------+-----------+
                         |
                         v
              Shared downstream policy
              semaphore = 64 active
              token bucket = 250/s
              deadline = 800 ms
                         |
                         v
              Fault proxy / test service
                         |
                         v
                 Downstream dependency
```

Run only one branch at a time so the two benchmarks do not contend for the same downstream server. Use the same proxy configuration and dataset for both runs.

## 7. Environment Requirements

- JDK 21 or newer for virtual threads.
- A test machine/VM or container with defined CPU and memory limits.
- A downstream test server or fault proxy capable of injecting latency, resets, and blackholes.
- A load generator running outside the measured process or on a separate node.
- Metrics exporters for JVM, process, cgroup, executor, pool, and downstream.
- Synchronized timestamps across generator, application, proxy, and dependency.

Do not run fault injection against production dependencies. If testing in Kubernetes, use dedicated namespaces, services, secrets, quotas, and network policies.

## 8. Configuring Both Executors

The platform executor uses 64 workers and a bounded queue of 192. The virtual executor creates a virtual thread per accepted task; an external admission gate bounds total live tasks.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

enum Mode { PLATFORM, VIRTUAL }

static ExecutorService createExecutor(Mode mode) {
    if (mode == Mode.PLATFORM) {
        return new ThreadPoolExecutor(
            64,
            64,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(192),
            Thread.ofPlatform().name("platform-worker-", 0).factory(),
            new ThreadPoolExecutor.AbortPolicy());
    }
    return Executors.newVirtualThreadPerTaskExecutor();
}
```

Do not rely on the virtual executor to bound concurrency itself. `newVirtualThreadPerTaskExecutor()` is not a bounded queue; submitted tasks must be bounded via an admission gate or equivalent mechanism.

## 9. Identical Admission Gate in Both Modes

The admission gate bounds total accepted operations, including both running and waiting operations. The gate is acquired before submission and released in `finally`; if the executor rejects submission, it must be released immediately.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ExecutorService;

final class Dispatcher {
    private final Semaphore inFlight = new Semaphore(256);
    private final ExecutorService executor;

    Dispatcher(ExecutorService executor) {
        this.executor = executor;
    }

    boolean submit(Runnable operation) {
        if (!inFlight.tryAcquire()) return false;
        try {
            executor.execute(() -> {
                try {
                    operation.run();
                } finally {
                    inFlight.release();
                }
            });
            return true;
        } catch (RejectedExecutionException rejected) {
            inFlight.release();
            return false;
        }
    }
}
```

In a real lab, the admission gate also needs an `accepting` state, deadline metadata, rejection reasons, and shutdown coordination. The snippet above illustrates only the 256-operation cap and permit ownership. This gate uses non-blocking `tryAcquire()`, so it does not provide FIFO fairness; its purpose is a hard cap and fail-fast admission. If per-tenant/workload fairness is needed, place a fair scheduler/quota in a separate admission layer. The downstream semaphore in the next section uses timed acquire per its policy.

## 10. Shared Downstream Budget

The downstream concurrency cap must sit before the call and be shared by all requests in the same service instance:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class DownstreamBudget {
    private final Semaphore permits = new Semaphore(64, true);

    <T> T call(long deadlineNanos, DownstreamOperation<T> operation)
            throws Exception {
        long remaining = deadlineNanos - System.nanoTime();
        if (remaining <= 0) throw new java.util.concurrent.TimeoutException();

        if (!permits.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
            throw new java.util.concurrent.TimeoutException(
                "downstream concurrency budget exhausted");
        }
        try {
            remaining = deadlineNanos - System.nanoTime();
            if (remaining <= 0) throw new java.util.concurrent.TimeoutException();
            return operation.execute(remaining);
        } finally {
            permits.release();
        }
    }
}

interface DownstreamOperation<T> {
    T execute(long remainingNanos) throws Exception;
}
```

The `operation.execute()` adapter must return only once I/O has finished or cancellation has completed. With an async client, the permit must be released in the completion/cancellation callback when the transport is truly terminal; do not release simply because the caller timed out if the socket/request is still active.

## 11. Bounding Outbound Attempt Rate

Beyond the concurrency cap, share the same token bucket across both modes:

- Refill 250 tokens per second.
- Maximum burst capacity of 50 tokens.
- Each downstream attempt consumes one token.
- Retry attempts also consume tokens just like initial attempts.
- If no token is available within the deadline, fail/defer per policy; do not queue unboundedly.

The token bucket can live in a shared client adapter or egress policy. Do not create a separate limiter per virtual thread or per request; that multiplies the budget.

## 12. Deadlines Must Be Measured from Ingress

The 800 ms deadline starts when the request is received, not when a worker starts running. Thus platform queue wait and virtual-thread semaphore wait consume the same budget.

```java
long deadlineNanos = System.nanoTime() +
    TimeUnit.MILLISECONDS.toNanos(800);

long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    throw new java.util.concurrent.TimeoutException("deadline expired");
}
```

In production code, validate budgets to avoid duration overflow and pass the deadline through the operation context. Each downstream stage reads remaining time without resetting the 800 ms budget.

## 13. Replayed Workload

Use the same request trace or deterministic workload generator:

- Same endpoints and payload distribution.
- Same request rate and concurrency ramp.
- Same order/seed for test reproducibility.
- Same tenant mix and priority classes.
- Same think times or open-loop arrival schedule.
- Same warm-up, measurement window, and cool-down.

An open-loop generator maintains an arrival rate independent of response latency; it reveals queue buildup when the service slows down. A closed-loop generator waits for responses before sending the next request, so offered load drops automatically as latency rises and can mask saturation.

## 14. Avoiding Coordinated Omission

If the load generator sends a new request only after the previous one completes, it slows itself down when the service slows down. Latency histograms may then omit requests that would have arrived while the system was busy.

Prefer an open-loop schedule or a generator with coordinated-omission correction. Record offered rate, accepted rate, completed rate, and rejected rate separately. Do not report latency only for successful requests.

## 15. Scenario A: Healthy Downstream

Run ramps of 50, 100, 200, and 400 requests/s sequentially, holding each level long enough to stabilize.

Check:

- Active downstream calls never exceed 64.
- Attempt rate does not exceed 250/s after accounting for the burst window.
- Accepted in-flight operations never exceed 256.
- Active platform workers never exceed 64; queue never exceeds 192.
- Outstanding virtual tasks never exceed the admission cap.
- Useful throughput, p95/p99, and error rates.
- CPU cores, heap/RSS, platform threads, virtual tasks, and connection counts.

Below capacity, both models may yield similar results. Differences become clearer when many requests wait on I/O concurrently or at high concurrency.

## 16. Scenario B: Fixed Downstream Latency

Add 200–300 ms latency at the test dependency while keeping offered rate and budgets unchanged.

Observe:

- Whether active downstream calls reach 64.
- Platform queue wait versus virtual permit wait.
- p95/p99 and deadline exceeded counts.
- Platform worker count and virtual task count.
- Whether CPU usage increases due to context switching/retries.
- Whether heap/RSS increases due to waiting operation contexts and payloads.

Virtual threads can hold many waiters without holding one platform thread per waiter. However, 256 accepted operations still hold objects/contexts/payloads and cannot exceed 64 concurrent downstream calls.

## 17. Scenario C: Tail Latency

Simulate 90% fast responses, 9% moderately slow, and 1% exceeding the deadline. Exact ratios should be grounded in SLOs or failure history.

Measure p50/p95/p99, timeout rate, queue age, and connection lease duration. Check that slow requests do not hold all 64 permits indefinitely and that new requests are rejected when the in-flight cap is full.

Do not compare average latency alone. A small fraction of slow requests can hold permits long enough to degrade throughput for the entire system.

## 18. Scenario D: Connection Refused and Resets

Have the fault proxy refuse connects or reset sockets at different points:

- Before the downstream receives the request.
- After accept but before processing.
- After processing side effects but before the response.
- Mid-response body.

Check exception mapping, connection eviction/reuse, retry budgets, and idempotency. Resets after commit can leave indeterminate outcomes for callers; do not retry write operations without an idempotency contract.

## 19. Scenario E: Blackholes and Timeouts

Drop packets without sending RST/FIN so calls do not fail immediately. Test connect/read/overall timeouts and cancellation.

Assertions:

- Operations end within the overall deadline plus configured tolerance.
- Downstream active count drops after cancellation completes.
- Semaphore permits are not held after the transport is terminal.
- The in-flight gate is released exactly once.
- Platform workers are not held indefinitely in blocking calls.
- Virtual tasks do not accumulate unboundedly; the admission cap remains 256.

Caller timeout does not necessarily mean the transport has stopped. Adapters must expose cancellation completion or hold permits until the request is truly terminal.

## 20. Scenario F: Downstream 429/503

Return 429 or 503 at a configured rate. Both modes use the exact same:

- Retry classification.
- Maximum 2 attempts total.
- Exponential backoff with jitter.
- Per-destination retry budget.
- 800 ms overall deadline.
- Shared outbound token bucket.

Do not hold the downstream semaphore permit during backoff. Retries must reacquire a permit and consume an outbound token for the next attempt.

## 21. Scenario G: Connection Pool Exhaustion

Reduce pool capacity at the test dependency or hold connection leases longer. The goal is to verify that the downstream concurrency cap and client pool limit do not conflict.

Observe active/idle/pending pool counts, acquire wait, timeouts, and connection creation. If the app semaphore allows 64 calls but the pool has only 32 connections, at most 32 calls can progress while the rest wait on the pool; that is a second budget that must be accounted for in the model.

Keep the same pool configuration between both modes. Do not enlarge pool size for virtual threads to make results look better.

## 22. Scenario H: Post-Fault Recovery

Keep the workload running, remove the fault, and observe:

- Circuit breaker half-open/closed transitions.
- Connection pool evicting stale/broken connections and refilling.
- Retry backlog not causing a reconnect storm.
- Queue/in-flight counts returning to baseline.
- p95/p99 and successful throughput recovering.
- Thread counts and RSS stabilizing across multiple cycles.

Virtual threads do not automatically resolve stale connections or retry backlogs. Recovery policies and connection lifecycles must be identical.

## 23. Measuring Throughput and Latency

Collect separately:

| Metric | Meaning |
|---|---|
| Offered requests/s | Load emitted by generator |
| Accepted requests/s | Operations passing the admission gate |
| Completed success/s | Useful throughput |
| Rejected requests/s | Admission/rate/deadline rejections |
| Downstream attempts/s | Attempts actually sent |
| Timeout/error rate | Failures by category |
| p50/p95/p99 | Latency distribution |
| Queue/acquire wait | Wait time prior to downstream |
| Cancellation completion | Time from timeout to transport termination |

Do not count retry attempts as successful logical throughput. Report logical requests and downstream attempts separately to expose retry amplification.

## 24. Measuring Platform and Virtual Thread Counts

Platform thread counts can be obtained via `ThreadMXBean`/JMX or OS `NLWP`. Virtual thread counts require application instrumentation/JFR/appropriate JDK diagnostics; traditional `ThreadMXBean.getThreadCount()` primarily counts platform threads.

In JDK 21, do not assume traditional thread dumps display all virtual threads completely. Use JFR virtual-thread events and tools matching your exact JDK build; verify capabilities before relying on the metric.

Observe:

- Platform thread count and peak.
- Virtual tasks started/ended and outstanding count from application instrumentation.
- Carrier thread count and scheduler utilization.
- Executor queue size or waiters on the downstream semaphore.
- Pinned virtual thread events if supported by the JDK/JFR version.

## 25. Pinning and Blocking Behavior

Virtual threads can unmount from carriers when parking in JVM-supported blocking operations. Certain native/foreign calls or monitor interactions on older JDKs can pin carriers; behavior depends on JDK version.

Check JFR pinned-thread events if supported by the runtime, and inspect whether critical sections perform blocking I/O inside them. On JDK 21–23, avoid holding a `synchronized` monitor while performing blocking I/O if that causes pinning; check guidance for your specific JDK. Newer JDKs have changed some monitor pinning behaviors.

Do not conclude virtual threads are inferior solely from platform carrier counts. Measure pinning duration, scheduler behavior, and throughput.

## 26. Measuring CPU and Context Switching

Virtual threads reduce platform thread costs when many tasks wait, yet CPU costs remain for:

- Business logic and serialization.
- TLS, compression, and protocol parsing.
- Scheduling/parking/unparking.
- Allocation and GC.
- Retry/reconnect storms.

Measure process CPU cores, cgroup throttling, runnable threads, and context switches. If the workload is CPU-bound, a large number of virtual threads may simply increase runnable work and queueing without raising throughput.

## 27. Measuring Heap, RSS, and Allocation

Virtual thread objects and captured task contexts still use heap. A waiting virtual task may hold request payloads, tracing contexts, buffers, or session references.

Measure:

- Heap used/post-GC occupancy.
- Allocation rate and GC pauses.
- RSS and cgroup memory.
- Direct buffer capacity.
- In-flight payload bytes.
- Number of outstanding virtual tasks.

Do not compare only RSS or only heap. If virtual mode spawns many waiting tasks, heap can rise even while platform thread count remains low. Admission caps and byte budgets remain essential.

## 28. Downstream Connection and Socket Budgets

Keep identical:

- Max active downstream operations = 64.
- Client pool/stream limits and protocol version.
- Keep-alive/idle timeout/max lifetime.
- Connection acquire timeout.
- Connect/TLS/read timeouts.
- Connection creation rate and reconnect policy.

HTTP/2 can multiplex multiple streams on one socket; socket count does not equal active calls. Use an application semaphore to bound logical downstream concurrency and client pool metrics to measure transport resources.

## 29. Comparing Queueing Behavior

| Aspect | Platform Pool | Virtual Per-Task |
|---|---|---|
| 64 worker slots busy | New tasks wait in executor queue | Virtual tasks can be scheduled and park on semaphore |
| Downstream permits exhausted | Workers may block waiting for permits | Virtual threads park, usually yielding carriers |
| Queue cap | Executor queue bounded at 192 | Admission gate 256 is the hard bound; no unbounded submission outside gate |
| Queue memory | Runnables/tasks + queue nodes | Virtual threads/tasks + captured contexts |
| Thread count | Up to ~64 workers + JVM threads | Higher virtual task count; carrier platform threads managed by scheduler |

Queue wait and semaphore wait must be measured separately. Do not compare executor queue time in platform mode with total task age in virtual mode and call them the same metric.

## 30. Checking Fairness

Use the same fair semaphore or same admission policy in both modes. With multiple tenants, keep the same quotas/weights and workload mix.

Measure per-class accepted/rejected counts, wait times, and downstream share. Virtual threads do not provide per-tenant fairness automatically; fairness must reside in the scheduler/admission layer.

A fair semaphore can reduce starvation in acquire order but does not replace weighted fair scheduling. Zero-argument `tryAcquire()` calls have different fairness semantics from queued acquires; choose APIs deliberately.

## 31. Interpreting Results When Downstream Is the Bottleneck

If both modes hit the exact 64 active calls and 250 attempts/s, throughput may be similar when the dependency is the bottleneck. Virtual mode may use fewer platform threads and hold more waiters at lower cost.

If p99 stays high, queue wait climbs, and downstream latency dominates end-to-end time, changing thread models will not speed up the dependency. You must reduce offered load, increase downstream capacity with justification, or optimize the query/service.

## 32. Interpreting Results When Platform Threads Are the Bottleneck

Virtual mode can improve things if the platform pool is tied up by blocking I/O while CPU still has headroom and downstream still has capacity. Signs:

- Platform workers are nearly all waiting on sockets/DB.
- Executor queue age climbs.
- CPU utilization is low or moderate.
- Downstream active calls have not reached the cap due to worker starvation.
- Virtual mode increases accepted/completed throughput with the downstream cap unchanged.

Verify the difference is not caused by differing queues, arrival rates, timeouts, or pool configurations.

## 33. Interpreting Results When CPU Is the Bottleneck

If the CPU quota is saturated, runnable work grows, and throttling is high, virtual threads do not create extra CPU. For CPU-heavy code, a bounded platform pool can yield more predictable behavior; virtual tasks still require concurrency bounds to avoid oversubscription.

Measure CPU time per request/class, JFR CPU profiles, throttling, and p99. Try reducing CPU-heavy concurrency or batch sizes before increasing task counts.

## 34. Interpreting Results When Memory Is the Bottleneck

Virtual threads are cheaper than platform threads, but not free. If each task holds a 1 MiB payload and 256 tasks are waiting, payload retention alone can consume around 256 MiB beyond object/context overhead.

Keep the same max in-flight and byte budget. Measure retained payload bytes, post-GC heap, RSS, and direct buffers. For workloads with large bodies, streaming and byte reservations may matter more than thread model.

## 35. Identical Retry and Failure Isolation

Ensure both modes use the same retry executor/policy and do not let retries create concurrency above caps:

- Every attempt must reacquire a downstream permit.
- Every attempt must consume an outbound rate token.
- Backoff must not hold workers/permits if non-blocking scheduling is possible.
- Original deadlines must not be reset.
- Cancelling a request must prevent further retries.
- Side-effecting calls must be idempotent or deduplicated.

Do not let virtual mode retry from an unbounded virtual thread while platform mode uses a bounded retry executor; those are two different workloads.

## 36. Shutdown and Cancellation in Both Modes

Test `SIGTERM`/drain or application shutdown while downstream is slow:

- Close the admission gate first.
- Stop submitting new root operations.
- Cancel or drain operations within the deadline.
- Truly cancel downstream transports.
- Wait for operations to become terminal before releasing permits.
- Close shared clients after all users have stopped.

Virtual thread interrupts support cancellation in many blocking APIs, but do not guarantee every native call or client library stops immediately. Platform workers also require cooperative cancellation. Measure time from cancel to resource release in both modes.

## 37. Executing Each Run

1. Build a single binary/config with mode selectable via a flag.
2. Start the downstream test service and fault proxy.
3. Verify budgets: in-flight 256, downstream permits 64, attempt rate 250/s.
4. Warm up the JVM and client pools; exclude warm-up from measurements.
5. Run platform mode with the saved workload trace.
6. Cool down until in-flight, pools, and queues return to baseline.
7. Reset downstream/test proxy state.
8. Run virtual mode with the same trace and budgets.
9. Repeat at least several runs and alternate mode order to reduce bias from warm caches/host drift.
10. Run each fault scenario separately.
11. Compare percentiles, resource peaks, errors, and recovery.

Do not run both modes concurrently against the same downstream if the goal is an independent comparison.

## 38. Results Table to Fill

| Metric | Platform | Virtual | Notes |
|---|---:|---:|---|
| Offered requests/s | | | Same generator profile |
| Accepted requests/s | | | Admission cap 256 |
| Successful requests/s | | | Logical requests |
| Rejected/timeout % | | | By reason |
| p50 / p95 / p99 | | | End-to-end |
| Downstream active peak | | | Must not exceed 64 |
| Downstream attempts/s peak | | | Must not exceed 250/s outside burst policy |
| In-flight peak | | | Must not exceed 256 |
| Platform thread peak | | | Including JVM/client threads |
| Virtual outstanding peak | | | Virtual mode only |
| Executor queue peak | | | Platform mode |
| Heap post-GC / peak | | | Same heap config |
| RSS / cgroup memory peak | | | Same container limit |
| CPU cores / throttled time | | | Same CPU quota |
| FD/socket peak | | | Same client/pool config |
| Cancellation-to-release p99 | | | Resource cleanup |
| Recovery time | | | After removing fault |

Do not fill in fabricated numbers. Save raw run artifacts, config hashes, JDK version, and timestamps for reproducibility.

## 39. Acceptance Criteria

The lab passes when:

1. Both modes obey the 256 in-flight cap.
2. Both modes never exceed 64 active downstream calls.
3. Outbound attempt rate obeys the shared token bucket.
4. All requests use the same 800 ms overall deadline.
5. Timeouts/cancels eventually release downstream leases and in-flight permits exactly once.
6. Queue/task counts do not grow unboundedly under sustained overload.
7. Reset/blackhole faults do not cause FD/thread/connection counts to grow forever.
8. When faults are removed, successful throughput and latency recover per recovery criteria.
9. Results explicitly identify whether the bottleneck is thread scheduling, CPU, memory, queueing, or downstream.
10. Repeated comparisons yield results stable enough to explain.

Virtual mode is not required to show lower latency in every scenario. Acceptance focuses on budgets, correctness, and explaining results.

## 40. Common Benchmarking Pitfalls

| Skew | Why It Invalidates Results |
|---|---|
| Virtual mode without an admission cap | Creates unbounded tasks and memory pressure |
| Increasing downstream pool only for virtual mode | Compares two different capacities |
| Using different offered loads | Cannot compare throughput/latency directly |
| Closed-loop load generator | Masks queue buildup as latency rises |
| Omitting queue wait from deadline | Gives one mode free extra waiting time |
| Different retry policies | Changes attempt rate and downstream load |
| Skipping JIT/pool warm-up | Results suffer from startup noise |
| Measuring only platform threads | Misses virtual task counts and retained contexts |
| Releasing permit immediately on caller timeout | Over-admits while I/O is still running |
| Skipping recovery tests | Misses stale connections and retry backlogs |

## 41. Lab Extensions: Varying One Variable

Once the fair baseline is complete, run separate variants:

- Increase the downstream cap from 64 to 96 in the test environment and observe whether the dependency holds up.
- Reduce the in-flight cap from 256 to 128 to measure queue/heap impact.
- Reduce the overall deadline to observe stale work being shed earlier.
- Replace small payloads with large streaming payloads and add a byte budget.
- Inject 1% or 5% tail latency.
- Add a CPU-heavy stage before the downstream call.
- Add multiple tenants with weighted admission.

Change only one variable per run and record the exact config diff. Do not use variant results to replace the baseline platform/virtual comparison.

## 42. Post-Lab Analysis Questions

1. When the downstream is healthy and latency is low, which mode achieves higher throughput? Is the difference statistically significant?
2. When the downstream is slow, does waiting occur in the platform executor queue or on the semaphore? How are both waits measured separately?
3. Are platform workers tied up in blocking I/O while CPU remains idle?
4. Does virtual mode retain more request contexts/payloads and increase heap?
5. Is the active downstream peak identical in both modes?
6. Do retry attempts exceed rate budgets or amplification thresholds?
7. Do blackholes cause operations to hold permits past the deadline?
8. Does JFR record virtual-thread pinning or scheduler contention?
9. When CPU-bound, do virtual threads increase throughput or only runnable work?
10. When the dependency is the bottleneck, does changing the thread model change the throughput limit?

## 43. Key Takeaways

- Platform threads usually map to native OS threads; virtual threads are scheduled by the JVM onto carrier platform threads.
- Virtual threads fit high-concurrency blocking I/O tasks, but do not create extra CPU, connections, or downstream capacity.
- Fair comparisons must hold workload, admission caps, downstream concurrency/rate budgets, timeouts, retries, and fault profiles constant.
- An admission gate bounds total accepted in-flight operations; a per-task virtual executor is not bounded on its own.
- Use the same 64-permit semaphore and 250 attempts/s token bucket in both modes.
- Deadlines start at ingress and cover queue/acquire/call/cleanup; do not reset at each stage or retry.
- Release permits when the transport is truly terminal, not merely when the caller stops waiting.
- Measure offered/accepted/completed/rejected rates, p95/p99, queue wait, CPU, heap/RSS, threads, FDs, connections, and recovery.
- Virtual tasks still retain heap/contexts/payloads; unbounded task creation can cause memory pressure.
- Check pinning and scheduler behavior on your exact JDK version.
- Fault injection should include latency, tail latency, refused connects, resets, blackholes, and recovery.
- Conclusions must pinpoint the actual bottleneck; do not assume virtual threads are always faster.

## 44. Lab Conclusion

Comparing platform threads and virtual threads is meaningful only when both modes face the same workload and the same downstream budget. If both are capped at 64 concurrent calls or 250 attempts/second, virtual threads do not make the dependency process faster; their benefit may lie in reducing native threads held waiting on I/O and improving management of many concurrent operations.

The lab succeeds when you prove hard caps remain enforced, timeouts/cancellation release resources, queues do not grow unboundedly, and recovery is stable. Choose an execution model based on workload, CPU/memory profile, libraries in use, and measured numbers, while always keeping admission control and downstream budgets independent of the thread model.
