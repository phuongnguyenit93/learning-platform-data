# Repeated Start-Stop Testing to Detect Leaks

An application may start and stop cleanly once yet still leak resources on every lifecycle. For instance, each application context creation leaves behind an executor, each database pool retains a socket, or each listener registration keeps a reference to an old class loader. After several restarts, thread counts, file descriptors, connections, or native memory climb steadily until the process slows down, stops accepting connections, or is terminated by the operating system.

Repeated start-stop testing creates multiple application instances sequentially within the same test process, executes an identical representative workload, stops each instance, and measures resources after cleanup completes. This testing exposes leaks that surface only across multiple lifecycles, while verifying that graceful shutdown actually reclaims instance-owned resources.

After this lesson, learners can:

- Design a repeated startup/shutdown test loop with stable workloads and measurement conditions.
- Monitor heap, non-heap, direct buffers, threads, file descriptors, sockets, connection pools, and queues.
- Distinguish temporary growth from JIT, caches, or GC from per-lifecycle leak trends.
- Identify lingering resources after shutdown and trace them back to their owners.
- Test normal shutdown, failed startup, repeated cleanup, and post-failure restarts.

## 1. How Do Resource Leaks Manifest?

A leak occurs when a resource is no longer needed yet remains retained or unreleased. In JVM applications, Java objects are only part of the picture. Sockets, file descriptors, threads, direct buffers, native allocations, and connections to external services all have their own lifecycles.

| Resource group | Symptoms after repeated start/stop cycles | Common causes |
|---|---|---|
| Heap objects | Live heap after GC rises steadily; histograms show objects from old instances | Unregistered listeners left behind, static collections holding objects, task queues holding references |
| Metaspace/class loaders | Class loader count or metaspace grows across reloads | Thread context class loaders, static references, JDBC drivers, or logging registries retaining class loaders |
| Direct/mapped buffers | Direct memory or buffer counts fail to return to baseline | Unreleased `ByteBuffer`/native buffers, unbounded caches, unclosed channels |
| Threads/executors | Thread count grows per cycle; old threads remain RUNNABLE, WAITING, or TIMED_WAITING | Unshut-down executors, schedulers with lingering tasks, threads stuck in loops or holding context class loaders |
| File descriptors/sockets | Open descriptor count rises; abnormal sockets in `ESTABLISHED`, `CLOSE_WAIT`, or `TIME_WAIT` | Unclosed sockets, files, channels, HTTP response bodies, or server listeners |
| Connection pools | Old pools retain active connections; new pools accumulate across restarts | Unclosed pools, datasources held by singletons, unreturned connections |
| Queues/buffers | Item counts or retained bytes grow after each stop | Consumers not stopped, producers still writing, queues holding payloads or callbacks |
| Other system resources | Prolonged cleanup CPU, timers or scheduled tasks keep running | Uncancelled jobs, active retry loops, callbacks registered repeatedly |

Not every increasing metric is a leak. The JVM may retain allocated heap for reuse, JIT builds code cache, DNS/HTTP clients maintain bounded caches, and the OS holds sockets in `TIME_WAIT` temporarily. What to look for are resources belonging to finished lifecycles still being held, or an upward trend failing to plateau once workload and settle times are held constant.

## 2. Identifying Resource Scopes and Owners

Before writing tests, inventory the resources created by an application instance. For each resource, document who allocates it, who closes it, what signal proves closure, and how to observe it.

| Resource | Typical owner | Proof of reclamation |
|---|---|---|
| Database pool | Application context or datasource manager | Pool closed; active connections equal 0; pool worker threads terminated |
| HTTP client | Service/client registry | Client closed; connection manager holds zero leases; selector/evictor threads stopped |
| Executor/scheduler | Module creating the executor | `isShutdown()` and `isTerminated()` true; no tasks left from the instance |
| Consumer/subscription | Message listener container | No new messages received; consumer unsubscribed; active callbacks drained |
| Server socket/listener | Web server or network module | Listener closed; port no longer bound by process; acceptor thread terminated |
| File/channel | Component opening the file | Channel closed; descriptor absent from instance registry |
| Direct buffer/cache | Buffer manager or cache | Held buffer count and retained bytes return to defined baseline |
| Globally registered hooks/listeners | Registering component | Unregistered from registry; registry holds no references to old instance |

Resources require a clear lifecycle owner. If multiple modules both believe they own closing a pool or executor, cleanup gets skipped or double-called into errors. A test resource registry can record every acquire/release tagged with `instanceId` and report open resources when shutdown finishes.

Distinguish instance-scoped resources from process-shared resources. Logging backends, metrics registries, or shared HTTP clients may stay alive across multiple application contexts. Tests must then verify the instance unregistered or returned its leases while the shared resource remains healthy. Do not require shared resources to drop to 0 when designed to live for the entire process lifetime.

## 3. Designing the Repeated Test Loop

A solid test loop mirrors the exact sequence the system performs during deployments or reloads:

1. Create a new application instance with a unique identifier.
2. Call startup and await true readiness, not merely `start()` returning.
3. Send a representative workload to exercise lazily created resources such as database connections, HTTP connections, cache entries, scheduler tasks, and consumers.
4. Stop admitting new work, drain running requests/messages, and invoke graceful shutdown.
5. Wait for instance-owned threads, pools, sockets, and background tasks to finish within bounds.
6. Capture a resource snapshot after shutdown and inspect the resource registry state.
7. Create the next instance inside the same JVM to check whether resources from the prior instance remain held.

Crucially, create new instances inside the same JVM process. Spawning and killing a fresh OS process per cycle lets the OS reclaim process-level resources, hiding leaks caused by static references, threads, or class loaders in a long-lived JVM. Process-restart tests are still useful, but must complement in-process lifecycle loops.

Not all frameworks support calling `start()` then `stop()` on the same object repeatedly. Unless the framework contract permits it, instantiate a new application context each cycle, close the previous context completely, and then create the next. If reloading the same instance is a requirement, write a separate test for that behavior.

### 3.1. Warm-Up and Baseline

Taking snapshots from the very first cycle can falsely flag leaks caused by class loading, JIT compilation, internal thread creation, TLS initialization, or legitimate caches. Therefore:

- Initialize the test harness and observability tools before taking baselines.
- Run a few warm-up cycles to trigger expected code paths and caches.
- Keep request counts, payload sizes, concurrency, and wait windows consistent across cycles.
- After warm-up, take multiple steady-state snapshots to establish a baseline range instead of relying on a single data point.
- Track test-runner background resources separately from application-instance resources.

Do not dismiss all post-warm-up growth as normal. Caches may grow up to a bound and plateau; if entry counts or sizes continue rising cycle after cycle, inspect eviction policies and key cardinality.

### 3.2. Cycle Count and Settle Time

Cycle counts must be large enough to separate growth trends from noise. Use a small cycle count in pull requests to catch obvious bugs, more cycles in CI integration tests, and longer scheduled soak tests. Choose cycle counts based on runtime, leak rate to detect, and environment variance.

After calling shutdown, do not capture snapshots immediately. Wait for meaningful termination criteria such as executor termination, consumer stop, pool closure, and an empty instance resource registry. A bounded settle window can allow GC, `Cleaner`, or the OS to finish, yet fixed sleeps alone never prove resources were reclaimed.

## 4. Measuring Resource Groups in the JVM and Container

Combine application-level, JMX/JVM, and OS metrics. Each answers a different question: the application knows which resources belong to an instance; the JVM reports heap, threads, and buffer pools; the OS reports how many descriptors and native allocations the process holds.

### 4.1. Heap and Live Objects

Track `MemoryMXBean` and `MemoryPoolMXBean` for heap used, committed, max, old generation, and non-heap. To detect leaks, inspect live objects remaining after workloads finish and after appropriate GC cycles. Committed heap may stay flat even after objects are reclaimed; that is not automatically a leak.

When suspecting a heap leak:

- Compare class histograms at checkpoints after equal cycle counts.
- Look for steadily increasing types such as listeners, tasks, request contexts, cache entries, or old application contexts.
- Use heap dumps and GC-root paths to find retaining references.
- Inspect static maps, `ThreadLocal`s, callback registries, executor queues, and thread context class loaders.

`System.gc()` is only a hint to the JVM and does not guarantee reclaiming a specific amount of memory. When used in diagnostic tests, treat it as an aid to snapshot preparation rather than proof that leaks are absent. Never put `System.gc()` in production shutdown paths to mask symptoms.

### 4.2. Non-Heap and Direct Buffers

Monitor metaspace, compressed class space, code cache, and non-heap pools. For `ByteBuffer.allocateDirect()` or native libraries, heap dumps may not reflect retained off-heap size. `BufferPoolMXBean` exposes buffer counts, total capacity, and memory used for pools such as `direct` and `mapped`.

If direct memory climbs across cycles:

- Identify who allocates buffers and whether they are shared or scoped per request/instance.
- Check channels, selectors, native wrappers, and libraries with custom release mechanisms.
- Check buffer caches for capacity limits and eviction.
- Enable Native Memory Tracking (NMT) when launching the JVM with supporting flags to observe native allocation trends.

Never assume all direct buffers free synchronously when `close()` is called on an enclosing object. Some libraries use `Cleaner` or internal pools; measure according to library contracts and wait for observable release conditions.

### 4.3. Threads and Executors

`ThreadMXBean` reports live platform threads, peak thread counts, and total threads started. Compare post-shutdown thread counts against baseline; if counts grow cyclically, take thread dumps and group by name, stack trace, state, and context class loader.

Common indicators:

- Thread names bearing old pool or instance prefixes still alive after stopping.
- Scheduler threads still waiting for next runs due to uncancelled tasks.
- Threads stuck in socket reads, queue takes, or latches because shutdown did not signal termination.
- Thread context class loaders pointing to closed application contexts.
- Executors reporting shutdown yet not terminated because a task ignores interrupts.

`ThreadMXBean` primarily observes platform threads. If the application uses virtual threads, add JFR events or metrics suitable for your JDK version and application-layer instrumentation; never infer virtual thread counts from `getThreadCount()` alone.

A thread in `WAITING` state is not automatically a leak. Verify whether the thread belongs to a stopped instance, still holds valid work, and can exit within the shutdown deadline.

### 4.4. File Descriptors and Sockets

On Unix platforms, `com.sun.management.UnixOperatingSystemMXBean` can report open file descriptor counts and maximum limits. Cross-check against `/proc/<pid>/fd` on Linux or equivalent OS tools. Total descriptor counts can fluctuate due to log rotation, DNS, metric exporters, or the test runner, so classify descriptors by type and owner wherever possible.

Specifically verify sockets and listeners:

- Server listeners must close with no instance acceptor threads remaining.
- Client sockets must return to pools or close when pools stop.
- HTTP response bodies/streams must be consumed or closed so connections return.
- Sockets in `CLOSE_WAIT` can indicate the application failed to close locally after the peer closed.
- `TIME_WAIT` is typically managed by the TCP stack after connection closure; `TIME_WAIT` counts alone do not prove the application is holding file descriptors.

Compare total descriptor counts against descriptor and socket listings to avoid false conclusions from a single number. Inside containers, file descriptor limits can differ from host limits; measure within the exact namespace and limits applied to the process.

### 4.5. Connection Pools, Queues, and Caches

Read library-level metrics where available: total, active, idle, pending, acquisition timeouts, and connection open/close counts. Once an instance stops, instance-owned pools must close with zero active leases. With shared pools, total connections may stay non-zero while instance leases drop to zero.

For queues and buffers, track both item counts and byte sizes. A queue with few items holding large payloads still pressures the heap. Verify producers stopped before consumers, pending tasks were cancelled or drained, and callbacks no longer retain request contexts.

Legitimate caches can retain data across cycles. Enforce entry/byte bounds, TTLs, or eviction policies and confirm caches plateau. If each instance creates its own namespace, verify old namespaces are cleared on instance close or carry explicit expiration.

### 4.6. CPU and Cleanup Duration

CPU is not "released" like a socket, yet sustained elevated CPU after shutdown can signal running retry loops, schedulers, or cleanup tasks. Record startup duration, drain duration, per-resource close duration, and process CPU time before/after each cycle.

If shutdown routinely hits deadlines or CPU keeps climbing after readiness flips false, inspect background tasks, callbacks, and retry policies. Do not measure only total stop time; pinpoint which step holds the process longest.

## 5. Taking Resource Snapshots in Java

The example below shows capturing several JVM metrics via management APIs. File descriptor counts are read when supported by the platform; `-1` denotes unavailable. Connection pool metrics must come from adapters for your chosen pool library.

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.ThreadMXBean;
import java.util.List;

import com.sun.management.UnixOperatingSystemMXBean;

public final class RuntimeSnapshot {
    public final long heapUsedBytes;
    public final long directBufferBytes;
    public final long directBufferCount;
    public final int livePlatformThreads;
    public final long totalStartedThreads;
    public final long openFileDescriptors;

    private RuntimeSnapshot(
            long heapUsedBytes,
            long directBufferBytes,
            long directBufferCount,
            int livePlatformThreads,
            long totalStartedThreads,
            long openFileDescriptors) {
        this.heapUsedBytes = heapUsedBytes;
        this.directBufferBytes = directBufferBytes;
        this.directBufferCount = directBufferCount;
        this.livePlatformThreads = livePlatformThreads;
        this.totalStartedThreads = totalStartedThreads;
        this.openFileDescriptors = openFileDescriptors;
    }

    public static RuntimeSnapshot capture() {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();

        long directBytes = 0;
        long directCount = 0;
        List<BufferPoolMXBean> pools =
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class);
        for (BufferPoolMXBean pool : pools) {
            if ("direct".equals(pool.getName())) {
                directBytes = Math.max(0, pool.getMemoryUsed());
                directCount = pool.getCount();
                break;
            }
        }

        long openFiles = -1;
        java.lang.management.OperatingSystemMXBean os =
                ManagementFactory.getOperatingSystemMXBean();
        if (os instanceof UnixOperatingSystemMXBean) {
            openFiles = ((UnixOperatingSystemMXBean) os)
                    .getOpenFileDescriptorCount();
        }

        return new RuntimeSnapshot(
                memory.getHeapMemoryUsage().getUsed(),
                directBytes,
                directCount,
                threads.getThreadCount(),
                threads.getTotalStartedThreadCount(),
                openFiles);
    }
}
```

This snapshot does not replace a resource registry or connection pool metrics. `heapUsedBytes` fluctuates with GC and workload; `livePlatformThreads` includes JVM and test-harness threads; `openFileDescriptors` varies with process activity. Use snapshots to spot trends, then combine with thread dumps, descriptor listings, and instance-tagged metrics to locate owners.

A pool adapter can be added:

```java
public interface PoolProbe {
    int totalConnections();
    int activeConnections();
    int idleConnections();
    int pendingAcquires();
}
```

If the pool closes alongside the application context and metric objects become inaccessible after shutdown, save final readings into a test recorder before closing or expose a test-only registry. Never keep old pools alive solely to read metrics, as the test harness itself would introduce leaks.

## 6. Repeated Test Loop Example with JUnit

The example below sketches an integration test structure. `ApplicationFactory`, `ManagedApplication`, `PoolProbe`, and `ResourceTracker` are application-specific adapters wired to your project's lifecycle APIs and instrumentation.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

class RepeatedLifecycleLeakTest {
    private static final int CYCLES = 30;
    private static final Duration START_TIMEOUT = Duration.ofSeconds(30);
    private static final Duration STOP_TIMEOUT = Duration.ofSeconds(20);

    private final ApplicationFactory factory = TestEnvironment.factory();
    private final ResourceTracker tracker = TestEnvironment.resourceTracker();

    @Test
    void repeatedStartStopDoesNotAccumulateOwnedResources() throws Exception {
        TestEnvironment.initializeInstrumentation();

        // Warm up class loading, JIT, pools and representative code paths.
        for (int i = 0; i < 3; i++) {
            runOneCycle("warmup-" + i);
        }
        TestEnvironment.awaitStableBaseline();

        RuntimeSnapshot baseline = RuntimeSnapshot.capture();
        List<RuntimeSnapshot> afterStop = new ArrayList<>();

        for (int i = 0; i < CYCLES; i++) {
            String instanceId = "leak-cycle-" + i;
            afterStop.add(runOneCycle(instanceId));
        }

        TestEnvironment.assertNoUnboundedGrowth(baseline, afterStop);
    }

    private RuntimeSnapshot runOneCycle(String instanceId) throws Exception {
        tracker.beginInstance(instanceId);
        ManagedApplication app = factory.create(instanceId);

        try {
            app.start();
            assertTrue(app.awaitReady(START_TIMEOUT),
                    "Application did not become ready: " + instanceId);
            TestEnvironment.exerciseRepresentativeWorkload(app);
        } finally {
            // stop() must also be safe after partial startup failure.
            app.stop(STOP_TIMEOUT);
        }

        assertTrue(app.awaitTerminated(STOP_TIMEOUT),
                "Application did not terminate: " + instanceId);
        assertEquals(0, tracker.openResourceCount(instanceId),
                "Resources still owned by " + instanceId + ": "
                        + tracker.describeOpenResources(instanceId));
        assertEquals(0, app.finalPoolMetrics().activeConnections());
        assertEquals(0, app.finalPoolMetrics().pendingAcquires());
        TestEnvironment.awaitOwnedThreadsExit(instanceId, STOP_TIMEOUT);
        TestEnvironment.awaitResourceSettle();
        RuntimeSnapshot snapshot = RuntimeSnapshot.capture();
        tracker.endInstance(instanceId);
        return snapshot;
    }
}
```

This skeleton illustrates required synchronization points rather than a test that compiles verbatim without defining project adapters. Specifically, `stop()` must be safe after partial startup; `finalPoolMetrics()` must return metrics captured before pool closure; `ResourceTracker` must track real resources at acquire/release time; `awaitOwnedThreadsExit()` must filter threads by controlled owner or prefix rather than demanding zero threads across the whole JVM. If `factory.create()` itself allocates resources, start tracking before creation and ensure the factory rolls back if constructor/factory initialization fails.

In real tests, enforce cleanup inside `finally` so even if assertions or workloads fail, the current instance still stops. The example calls `stop()` in `finally`; adapters must support safe cleanup after partial startup. A leak-detection test must never create additional leaks when it fails.

## 7. Evaluating Trends Instead of Single Snapshots

Establish baseline $B$ after warm-up. Let $S(i)$ be the snapshot after cycle $i$ has stopped and settled. For a metric such as descriptor count or direct buffer bytes, compute:

\[
\Delta_i = S(i) - B
\]

If $\Delta$ climbs cycle over cycle without plateauing, investigate. An approximate slope can also be computed:

\[
\text{slope} = \frac{S(n)-S(k)}{n-k}
\]

over a post-warm-up window of cycles. A sustained positive slope indicates cyclical growth; a near-zero slope after initial rise can fit bounded caches or pools. This is a screening signal, not an automated conclusion.

Apply distinct criteria per metric type:

| Metric | Post-shutdown criterion |
|---|---|
| Per-instance resource registry | Must have 0 open resources; otherwise fail with names and owners |
| Instance active connections/leases | Zero; shared pools may retain idle connections by design |
| Instance pending tasks/requests/messages | Zero or in an explicitly defined drained state |
| Instance threads | No live threads after deadline; if present, capture stack traces and owners |
| Instance file descriptors | All closed; total process descriptors return to baseline within configured tolerance |
| Direct buffers/native memory | No unbounded growth; verify buffer pools or native allocations plateau |
| Heap after GC | No upward retained-object trend across cycles; verify via histograms/heap dumps as needed |
| Metaspace/class loaders | No growth per closed context creation; locate retained old class loaders |
| Startup/shutdown duration | No abnormal upward creep; record slow steps and timeouts |

Never apply a single byte or thread threshold across all applications. Thresholds must reflect CI environment baselines, workload size, JDK version, monitoring agents, and container limits. For noisy metrics, use medians or percentiles across multiple snapshots with explicit tolerances. For invariants like open resource registries or active post-stop leases, fail immediately rather than merely warning on slope.

Plotting each metric against cycle count alongside baseline and threshold lines makes patterns obvious. Linear climb usually hints each cycle retains a fixed allocation; rise-then-plateau suggests bounded caches or pools; noise around baseline indicates runtime jitter. Verify resource types and owners before concluding.

## 8. Testing Failure Paths and Concurrent Scenarios

Testing only clean startup and normal shutdown is insufficient. Leaks commonly appear when a step fails mid-way or shutdown executes while resources remain busy.

| Scenario | Fault injection approach | What to verify |
|---|---|---|
| Startup fails after partial allocation | Throw at step $N$ after opening pools/sockets/executors | Attempted steps roll back in reverse order; zero instance resources remain |
| Unavailable dependency | Stop database/broker or force DNS/connect timeouts | Retries obey deadlines; startup withholds readiness; cleanup completes |
| Shutdown with in-flight requests | Hold a request for a set duration then call stop | Rejects new requests; running request drains or cancels per policy; pool stays open |
| Shutdown while consumer processes messages | Hold handler running then call stop | Consumer stops polling new messages; ack/nack/retry obey contract; handler drains |
| Stop called twice | Call `stop()` back-to-back or send duplicate stop signals | Cleanup is idempotent; no exception masks root errors or closes shared resources |
| Timeout during cleanup | Create interrupt-ignoring task or slow-closing socket | Shutdown honors overall deadline; logs remaining resources and final action |
| Concurrent start/stop | Call stop before startup finishes or send adjacent lifecycle commands | State transitions serialize; no listener remains open after entering `STOPPING` |
| Consecutive restarts | Create multiple fresh contexts in the same JVM | Zero accumulation of old listeners, threads, class loaders, connections, or registrations |
| Resource cleanup throws | Force one `close()` to fail while others can close | Remaining cleanup continues; close error recorded without masking original startup/shutdown cause |

With startup failure injection, inject failures at multiple positions: after creating executors, after opening the database pool, after registering listeners, and right before readiness flips true. This exercises rollback across every prefix of the dependency order rather than one fixed error path.

## 9. Diagnostic Tools When Tests Detect Growth

When a test flags growth, save snapshots, logs, and diagnostic artifacts keyed by `instanceId` and cycle number. Never log only "memory leak"; preserve enough evidence for before/after comparison.

### 9.1. Thread Dumps and JMX

Capture thread dumps at baseline and after final cycles. Compare thread names, stack traces, states, and context class loaders. If threads sharing a prefix accumulate repeatedly, trace back to where that executor or scheduler was created. Use `ThreadMXBean` to pull IDs and stack traces of live threads as needed.

JMX exposes heap, non-heap, buffer pools, threads, and pool library metrics. Tag application-layer metrics with instance or resource owner to separate JVM threads, monitoring agents, and module-created threads.

### 9.2. Java Flight Recorder

JFR captures allocations, GC, thread start/end, file I/O, socket I/O, and CPU time. Enable recording during a soak test or capture short recordings around the final cycles. Use events to pinpoint which code paths continuously allocate objects or spawn threads/sockets.

Example launching a test process with recording:

```bash
java -XX:StartFlightRecording=filename=repeat-lifecycle.jfr,settings=profile,dumponexit=true -jar lifecycle-leak-test.jar
```

Option names and event capabilities depend on the JDK version. Verify `java -version` and CI runtime JFR settings; profile recordings add overhead and produce large files.

### 9.3. Native Memory Tracking

When suspecting native memory or metaspace leaks, enable Native Memory Tracking at JVM startup, such as `-XX:NativeMemoryTracking=summary`. Once the process stabilizes, establish a baseline and compare after cycles using `jcmd`:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
```

NMT carries overhead and does not track every native allocation across third-party libraries. Use it to isolate trends, then cross-check against library metrics, native profilers, or OS tools.

### 9.4. Heap Dumps and Class Histograms

When retained heap grows, capture class histograms under identical workloads after identical cycle counts. If one class grows steadily, take a heap dump to trace GC-root paths. Inspect static collections, `ThreadLocal`s, listener registries, callbacks, and queues. In applications reloading modules or plugins, check whether old class loaders remain referenced by threads or global registries.

Heap dumps and recordings can contain sensitive payloads or object graphs. Store artifacts only in controlled test environments with restricted access and retention matching project policy.

## 10. Interpreting Results and Tracing Root Causes

When a metric grows, determine its resource type, which owner created it, and which lifecycle phase allocated it. An investigation workflow can follow:

1. Confirm workload, cycle count, JDK, container limits, and instrumentation match across runs.
2. Identify whether the growing metric is heap, native, threads, descriptors, connections, queues, or cleanup CPU.
3. Compare snapshots right after startup, after workload, and after shutdown to isolate which phase retains the resource.
4. Use owner registries, thread dumps, descriptor listings, pool metrics, or heap/native profilers to identify the exact resource.
5. Trace back to acquire/create sites and check whether matching cleanup branches executed.
6. Fix the lifecycle owner, add a regression assertion, and rerun the identical workload under identical conditions.

For example, if threads grow by exactly one per cycle, compare names and stack traces of the new threads. If all are `cache-refresh-*`, locate the scheduler or executor created by the cache module and verify `shutdown()` and `awaitTermination()` are invoked. If thread counts hold steady while direct memory climbs, check `BufferPoolMXBean` and NMT; verify whether buffer caches or native clients retain buffers after the application context closes.

If descriptors grow while active pool connections stay at 0, classify the descriptors. Perhaps HTTP clients returned leases while a server socket or file stream stayed open. If post-GC heap climbs while descriptors and threads remain flat, inspect retained objects, listeners, and class loaders. Each symptom requires matching tools; never diagnose every leak solely from heap usage.

## 11. Integrating Tests into CI and Operations

Split tests into tiers balancing speed and sensitivity:

- **Pull request:** a few cycles with a light workload checking strict invariants such as zero remaining items in resource registries, active leases, or instance threads.
- **CI integration:** more cycles inside one JVM using real dependencies or test containers, collecting per-cycle snapshots and checking trends.
- **Nightly/soak:** higher cycle counts and longer runs with varied concurrency and payloads; archive JFR/NMT as needed.
- **Pre-release:** run under CPU, memory, file descriptor, and grace period limits matching production to verify behavior near thresholds.

Each run should record application version, JDK, OS/container, resource limits, pool configs, cycle count, workload, baseline, final snapshot, and diagnostic artifacts. If CI uses agents or profilers, keep those configurations constant across comparisons.

Do not fail tests solely on noise in a single heap snapshot. Instead, fail hard on invariant violations and evaluate multi-cycle trends for noisy metrics. When reporting a leak, include the metric, baseline, per-cycle values or slope, suspected owner, and artifacts to inspect. Actionable alerts help maintainers locate the exact resource much faster.

## 12. Completion Checklist

Before considering repeated startup/shutdown testing reliable, verify:

- [ ] Every resource has an owner, acquire/release operations, and cleanup proof.
- [ ] Tests instantiate fresh application contexts inside the same JVM across multiple cycles.
- [ ] Workloads exercise lazily initialized resources consistently across cycles.
- [ ] Warm-up and baselines are measured after instrumentation is ready.
- [ ] Shutdown awaits draining, pool closure, executor termination, and resource registry completion.
- [ ] Heap, non-heap, direct buffers, threads, file descriptors, sockets, and pools are observed via appropriate sources.
- [ ] Shared resources are distinguished from instance-owned resources.
- [ ] Evaluation criteria use invariants and multi-snapshot trends with environment-specific tolerances.
- [ ] Tests cover mid-startup failures, repeated stops, in-flight requests/messages, and cleanup timeouts.
- [ ] When growth is detected, tests preserve sufficient logs, snapshots, thread dumps, or recordings for root-cause tracing.
- [ ] The test harness always cleans up the current instance even when assertions or workloads fail.

A strong test proves not just that the application stops, but that resources owned by the stopped instance do not survive into the next cycle. Repeating identical workloads inside one JVM and tracking per-cycle trends lets teams catch leaks in heap, native memory, threads, sockets, pools, and background components early before they become production incidents.
