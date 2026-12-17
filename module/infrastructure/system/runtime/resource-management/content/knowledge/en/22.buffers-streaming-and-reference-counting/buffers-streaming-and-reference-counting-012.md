# Detecting Buffer Leaks Using Library-Provided Mechanisms

## 1. Why Use Library-Provided Leak Detection Mechanisms?

Buffers are commonly used to pass data across sockets, files, codecs, databases, and streaming steps. Some buffers are ordinary Java objects managed by the garbage collector. Others retain direct or native memory outside the heap. High-performance I/O libraries may also use reference counting and pools to reuse memory regions.

These mechanisms make leak detection more complex than merely watching heap usage. A buffer may no longer be used yet remain unreleased; a memory region may be pinned by a reference in an async branch; or an allocator may retain freed memory for reuse. These situations look similar in aggregate memory metrics, yet their causes and fixes differ.

Buffer-managing libraries normally provide diagnostics matching their ownership model. For example, Netty offers ResourceLeakDetector to locate unreleased ByteBufs; allocators expose metrics on allocated memory; the JVM provides BufferPoolMXBean for JVM-managed direct/mapped buffer pools. Use the mechanism designed for the specific buffer type under investigation.

Objectives of this lesson:

- Distinguish real leaks from memory intentionally retained by pools.
- Understand how reference counting tracks and expresses buffer lifetimes.
- Enable and interpret library-provided leak detectors.
- Combine allocator, JVM, and container metrics to isolate issues.
- Find code branches missing release, unbalanced retains, or broken ownership transfers.
- Validate fixes with load tests and post-workload observation.

Key principle: **each buffer type must be diagnosed using mechanisms matching how its library allocates, tracks, and frees it**. A heap dump, GC log, or RSS alone is insufficient to diagnose every buffer leak.

## 2. Distinguishing Leaks, Pooling, and Active Memory

### 2.1. What Is a Buffer Leak?

A buffer leak occurs when a memory region or buffer object is no longer needed for work yet fails to be freed per the library's lifecycle contract. With reference-counted buffers, the common case is reference count failing to return to 0 because a code branch forgets release or calls retain without a matching release.

Example:

    ByteBuf buffer = allocator.buffer();
    decode(buffer);
    // Missing release if ownership stayed in this method.

If a buffer is allocated with an initial reference count of 1 and ownership is not transferred elsewhere, the method must release along every exit path, including when decode throws an exception.

Leaks can also occur when a buffer is handed to an async task that gets rejected, cancelled before running, or exits via an exception branch without releasing. The main happy path may look clean while a rare path drops resource ownership.

### 2.2. Memory Retained by a Pool Is Not Automatically a Leak

Pools commonly keep returned memory regions for reuse to avoid repeated allocation and deallocation costs. Consequently, total allocator-reserved memory can stay elevated after buffers are released.

Distinguish these states:

| State | Meaning | Common symptoms |
|---|---|---|
| Active buffer | A consumer is validly using it | In-use/active allocations rise with load |
| Returned to pool | No longer tied to a task, retained by allocator for reuse | Reserved memory stays high, active count drops |
| Leaked buffer | Ownership lifecycle failed to terminate properly | Active allocations or retained buffer counts climb across cycles |
| Awaiting GC | Java wrapper unreferenced, memory reclamation depends on GC/cleaner | Heap wrappers drop slowly; direct memory may reclaim lazily |
| Unintentionally retained | Strong reference still points to buffer or container | Heap path-to-GC-roots points to collections, tasks, or fields |

A pool can hold steady high memory after load stops with zero leaks. Conversely, a leak can exist even before RSS rises noticeably if the allocator still has spare capacity. Watch active allocations, releases, leased buffer counts, and multi-cycle trends.

### 2.3. Reference-Count Leaks Differ from Java Heap Leaks

For regular Java objects, GC reclaims objects once no strong reference paths remain from GC roots. For reference-counted buffers, the library requires callers to invoke release to decrement the reference count. A buffer can still have live Java references yet become invalid once reference count hits 0. Conversely, a buffer may no longer be used by the app yet keep reference count > 0, preventing memory reclamation.

Therefore, check both sides:

- **Java reachability**: which threads, collections, callbacks, caches, or tasks still retain the object?
- **Library ownership**: have reference counts, leases, or allocation states properly terminated?

Heap dumps help trace references to wrappers and managing objects. Library leak detectors or metrics expose allocation state under the buffer's own contract.

## 3. Understanding the Reference Counting Lifecycle

### 3.1. Retain and Release Rules

With reference-counted buffers, each buffer carries a reference count. Upon allocation, count typically starts at 1. Whenever holding an additional ownership, increment count via retain. When a usage site finishes its ownership, it calls release.

Conceptual example:

    ByteBuf buffer = allocator.buffer(); // refCnt = 1

    buffer.retain();                     // refCnt = 2

    buffer.release();                    // refCnt = 1
    buffer.release();                    // refCnt = 0, memory freed/returned to allocator

retain/release calls must balance with actual created ownerships. Never call release simply because a local variable goes out of scope; nor call retain defensively to suppress errors before clarifying ownership.

In production code, place each retain right next to the handoff point or new ownership creation. Place release in a matching finally block or completion callback so exceptions and cancellations never skip it.

### 3.2. Ownership Transfer

A buffer created in step A may be handed to step B. Upon transferring ownership, A must stop using or releasing the buffer if the API contract states B assumes full ownership.

Illustrative principle:

    ByteBuf buffer = allocator.buffer();
    boolean ownershipTransferred = false;

    try {
        fill(buffer);
        submitToNextStage(buffer);
        ownershipTransferred = true;
    } finally {
        if (!ownershipTransferred) {
            buffer.release();
        }
    }

This is an illustrative pattern. Set ownershipTransferred to true only when the submit API confirms ownership acceptance succeeded. If submit can throw after partial acceptance, consult the library's exact contract and design a clear handoff protocol.

Functions receiving buffers should specify one of these contracts:

- The function only borrows the buffer during the call and does not retain it.
- The function takes ownership and releases upon completion.
- The function retains an extra ownership and the caller still releases its own.
- The function creates a view sharing memory with dedicated lifetime rules.

Never force callers to guess contracts from method names.

### 3.3. Every Exit Path Must Be Handled

Easy-to-miss branches:

- Exceptions before enqueue.
- Executor rejecting a task.
- Task cancelled before starting.
- Callback never invoked due to timeout.
- Socket write failures.
- Consumer closing early.
- Retries allocating a new buffer while forgetting to release the old buffer.
- Fallback branches returning early.
- Handlers auto-releasing while code manually releases again.

Build an ownership table per path: who holds the buffer after this step, who releases on success, who releases on failure, and who handles cancellation. This forms the basis for reading leak reports and fixing bugs cleanly.

## 4. Netty's Leak Detection Mechanism

### 4.1. ResourceLeakDetector

Netty provides ResourceLeakDetector to track certain reference-counted objects, most notably ByteBuf. The detector can flag objects abandoned without being released per contract.

Common levels:

| Level | Purpose | Usage |
|---|---|---|
| DISABLED | Turns off leak detection | Use only after carefully weighing operational requirements |
| SIMPLE | Sampling-based tracking, lower cost | Suitable as default in many environments |
| ADVANCED | Sampling plus capturing access traces to aid usage tracking | Useful when investigating in test/staging |
| PARANOID | Tracks every allocation in detector scope | For controlled testing because overhead can be high |

Verify exact level names and implementation details for your Netty version. Leak detection incurs CPU and memory overhead; avoid running the heaviest level long-term in production without measuring impact.

### 4.2. Enabling Detection Levels in Test Environments

Can be configured via system properties before startup:

    -Dio.netty.leakDetection.level=advanced
    -Dio.netty.leakDetection.targetRecords=16

Or configured in code prior to creating and using tracked buffers:

    ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.ADVANCED);

Configure early enough. Changing levels after many buffers have been allocated may leave earlier allocations under previous tracking settings.

Sampling means not every buffer is tracked at sampled levels. Thus, zero leak logs do not prove an application is leak-free. When reproducing bugs in tests, raise tracking to PARANOID for a bounded duration and controlled load.

### 4.3. Adding Breadcrumbs with touch()

Netty ByteBuf supports touch(Object hint) to attach diagnostic hints into access traces recorded by the leak detector.

Example:

    ByteBuf buffer = allocator.buffer();

    buffer.touch("after frame decode");
    decodeFrame(buffer);

    buffer.touch("before enqueue to compression stage");
    submitCompression(buffer);

Hints should describe processing steps or component names—never payloads, tokens, credentials, or personal data. When a leak report triggers, these markers help trace where the buffer traveled.

touch() neither increments reference count, transfers ownership, nor replaces retain/release. It is purely diagnostic.

### 4.4. Reading Leak Reports

A Netty report typically states that the leak detector caught an unreleased buffer and may include the allocation stack trace alongside recent access records.

When reading reports:

1. Identify the buffer type and allocator that created it.
2. Check the allocation stack trace to pinpoint the allocating component.
3. Read access records or hints to reconstruct the traversal path.
4. Identify the last step that held the buffer.
5. Inspect every branch past that step: success, exception, cancellation, timeout, and executor rejection.
6. Find the intended ownership termination point and verify release actually ran.
7. Fix the exact branch missing release or clarify ownership transfer.
8. Re-run the reproduction scenario with appropriate leak detection.

The allocation stack trace shows where the buffer was created; it does not necessarily point to the line that forgot release. Trace ownership from creation to completion.

### 4.5. Limitations of Leak Detectors

A leak detector is not a total native memory counter, nor complete proof against every leak type.

Limitations to keep in mind:

- Sampling levels may skip a specific allocation.
- Reports typically appear only when the object is detected as abandoned and eligible for collection, so reporting can lag.
- If the app still holds a strong reference to the buffer, the detector may not report a leak even though the buffer is no longer useful.
- The detector tracks only resource types and allocation paths wired into it.
- Pooled allocators retaining memory for reuse can keep reserved memory high without any leak.
- Raising detection levels can alter workload timing and overhead.

Combine leak reports with allocator metrics, in-flight buffer counts, heap/direct memory, and workload state.

## 5. Inspecting Allocator Metrics

### 5.1. Interpreting Metrics Accurately

Allocators may expose metrics such as:

- Total heap/direct memory managed by the allocator.
- Arena or allocation region counts.
- Allocation and deallocation counts.
- Active or leased buffer counts.
- Buffers cached for reuse.
- Chunk, page, or cache sizes.
- Fresh allocations vs. reuse counts.

Metric names and semantics vary by library and version. Read allocator documentation before labeling a metric as "active", "used", "reserved", or "free".

For instance, a `usedDirectMemory` metric may reflect capacity reserved by the allocator from the OS, not active payload bytes currently held by the app. Treating the two as identical leads operators to mistakenly conclude all memory staying elevated after requests is a leak.

### 5.2. Netty PooledByteBufAllocator Metric Example

Netty exposes allocator metrics to observe allocator-managed heap/direct memory. Example reading reported totals:

    PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
    PooledByteBufAllocatorMetric metric = allocator.metric();

    long heapBytes = metric.usedHeapMemory();
    long directBytes = metric.usedDirectMemory();

These values help track allocator trends. However, do not interpret them in isolation as bytes held by consumers. Pools can retain allocated chunks for reuse after ByteBufs are released.

When separating active allocations from reserved memory, check finer-grained metrics exposed by your Netty version or add application-level ownership counters. Do not hardcode version-specific internal metric names without verifying actual APIs.

### 5.3. Comparing Multiple Load Cycles

A helpful observation workflow:

1. Record allocator metrics while the app is idle.
2. Run a fixed workload and record peaks.
3. Stop producers, wait for consumers to finish processing and cleanup.
4. Record active/in-use allocations and reserved memory.
5. Repeat the same workload across multiple cycles.
6. Compare baselines after each cycle.

If active allocations return to baseline while reserved memory plateaus at a high-water mark, that is likely normal pooling. If active allocations or unreleased buffer counts grow cycle after cycle, hunt for leaks or tasks retaining ownership.

Never compare peaks between runs with different concurrency. Keep load, payloads, duration, and cooldowns consistent for valid comparison.

## 6. Observing JVM Direct Buffers

### 6.1. BufferPoolMXBean

The JVM provides BufferPoolMXBean to observe JVM-exposed buffer pools, typically including `direct` and `mapped`. You can read buffer counts, total capacity, and memory used:

    import java.lang.management.BufferPoolMXBean;
    import java.lang.management.ManagementFactory;

    for (BufferPoolMXBean pool :
            ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
        System.out.printf(
            "%s count=%d capacity=%d used=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed()
        );
    }

These figures reveal direct/mapped buffer growth over time. `getMemoryUsed()` is a JVM-provided estimate; it need not equal total capacity and does not represent every native allocation in the process.

BufferPoolMXBean helps when working with JVM-managed direct ByteBuffers. Libraries with custom native allocators may require their own metrics. Always cross-check JVM metrics against buffer-library metrics.

### 6.2. DirectByteBuffer and GC Lifecycles

DirectByteBuffer offers no close() method like some resource wrappers. Its memory lifetime is tied to internal JVM management and cleaner mechanisms. Once the wrapper loses references, direct memory reclamation can lag behind GC cycles and cleaner execution.

Never use System.gc() as a leak fix or routine cleanup mechanism. Forcing GC does not guarantee immediate reclamation, introduces pauses, and cannot help when strong references remain.

If deterministic lifetimes are required, consider library abstractions with explicit release/close APIs and follow ownership contracts. Never call internal APIs or Unsafe to free memory while a library might still access it.

### 6.3. Limitations of BufferPoolMXBean

BufferPoolMXBean does not represent total process native memory. It may exclude:

- Native memory allocated directly via JNI or C/C++ libraries.
- Allocators with independent management schemes.
- Thread stacks, metaspace, or code cache.
- Certain memory mappings and regions outside JVM-exposed pools.

If RSS climbs without matching increases in direct/mapped buffer metrics, broaden investigation to native allocations, threads, memory mappings, and third-party libraries.

## 7. Using Native Memory Tracking and JVM Tools Within Scope

### 7.1. Native Memory Tracking

Native Memory Tracking (NMT) reports on native memory categories tracked by the JVM. It must be enabled at JVM startup, e.g.:

    -XX:NativeMemoryTracking=summary

You can then inspect summaries via:

    jcmd <pid> VM.native_memory summary

NMT helps identify which native category is growing, though not all third-party native libraries are tracked in full by NMT. Check JDK support scope and how libraries allocate.

NMT carries overhead and must be enabled from process launch; it cannot be fully enabled retroactively on a running process. Assess overhead before enabling in production.

### 7.2. Heap Dumps and Reference Paths

Heap dumps help when Java objects are suspected of holding buffers or wrappers too long. Use dominator trees and paths to GC roots to locate:

- Collections retaining ByteBufs or wrappers.
- Incomplete executor tasks.
- Callbacks or closures capturing request contexts.
- Caches retaining post-processed buffers.
- ThreadLocals or static fields holding objects.
- Futures/completion stages still referencing data.

Heap dumps do not display full off-heap direct/native payloads as Java heap objects. They show wrappers, capacities, or reference paths, yet never mistake wrapper heap size for the native memory region it pins.

### 7.3. Java Flight Recorder

JFR helps observe heap allocations, GC, threads, locks, I/O, and runtime events over time. It helps identify which workloads allocate many wrappers or auxiliary objects and whether GC pressure spikes alongside buffer allocations.

For direct/native memory, check which events and observability features exist in your running JDK version. Never assume default JFR tracks every native allocation from every library. Pair JFR with BufferPoolMXBean, NMT, and allocator metrics.

## 8. Finding Ownership Bugs in Netty Code

### 8.1. Auto-Releasing Message Handlers

Some Netty handlers, such as SimpleChannelInboundHandler with default configuration, automatically release messages after the processing callback completes. If code keeps the message for async processing after the callback returns, retain or create a retained view beforehand and release inside the async task.

Example:

    final class AsyncHandler extends SimpleChannelInboundHandler<ByteBuf> {
        private final Executor executor;

        AsyncHandler(Executor executor) {
            this.executor = executor;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf message) {

            ByteBuf taskBuffer = message.retainedDuplicate();
            AtomicBoolean taskStarted = new AtomicBoolean();
            Runnable task = () -> {
                taskStarted.set(true);
                try {
                    process(taskBuffer);
                } finally {
                    taskBuffer.release();
                }
            };

            try {
                executor.execute(task);
            } catch (RejectedExecutionException rejected) {
                if (!taskStarted.get()) {
                    taskBuffer.release();
                }
                throw rejected;
            }
        }
    }

In this example, the original message is auto-released by the handler after channelRead0 returns. retainedDuplicate creates a view with retained ownership for the task. The task releases the view when finished; if the executor rejects, the catch branch releases because the task never assumed ownership.

Verify whether the actual handler uses auto-release. With ChannelInboundHandlerAdapter or custom non-auto-releasing handlers, rules differ. Never apply this pattern mechanically across all pipelines.

### 8.2. Slice and Duplicate

Some ByteBuf view operations share backing memory. Views can have separate position/reader indices without owning independent memory.

Distinguish:

- slice() and duplicate() create views per the buffer's reference-counting rules, usually without adding ownership.
- retainedSlice() and retainedDuplicate() create views with retain for additional ownership.
- When views share memory, releasing the parent while a consumer reads the view causes use-after-release unless properly retained.

Verify exact names and behaviors in your API/version. When passing views across async boundaries, use the matching retained API or copy into a buffer with an independent lifecycle.

### 8.3. CompositeByteBuf and Composite Buffers

Composite buffers can hold multiple component buffers. When adding or removing components, per-component ownership must obey the API contract. Retaining a component reference after releasing the composite can cause use-after-release; retaining a component without releasing can leak.

When investigating, inspect both composite and components. A leak report may point to the composite buffer while ownership originated on a component added earlier.

### 8.4. Error Paths and Executor Rejection

A pattern prone to leaks:

    ByteBuf buffer = createBuffer();
    executor.execute(() -> process(buffer));

If execute throws RejectedExecutionException, the task never runs and nothing releases the buffer. If the caller assumes tasks always run, the buffer is abandoned.

Handle rejection right at submission and define clearly who releases when a task is rejected. For tasks cancelled before starting, the executor/framework needs an explicit cleanup protocol; never assume finally inside a Runnable will execute if the Runnable never started.

## 9. Detecting Leaks in Other Library Types

Not every library uses Netty ResourceLeakDetector. Some use leases, close handles, pool metrics, or dedicated debug allocators.

When using another buffer library:

1. Identify official allocation and release APIs.
2. Check documentation for leak detection/debug modes for that exact version.
3. Verify whether the allocator exposes active, allocated, pooled, cached, or outstanding metrics.
4. Check for allocation-site stack trace logging.
5. Check whether APIs support owner tags, trace hints, or abandoned-resource callbacks.
6. Enable diagnostic modes in test/staging and measure overhead.
7. Never guess system property names or APIs from unrelated libraries.

For libraries providing AutoCloseable, use try-with-resources if ownership fits lexical scope:

    try (BufferLease lease = pool.acquire()) {
        process(lease.buffer());
    }

If the lease transfers to an async task, try-with-resources scope must align with actual ownership; never close the lease while the task still uses the buffer.

If a library only offers reference counting, follow retain/release instead of calling close arbitrarily. If a library uses only GC-managed ByteBuffers, monitor BufferPoolMXBean and references holding wrappers; do not look for release() when the API lacks it.

## 10. Buffer Leak Investigation Workflow

### 10.1. Identify the Buffer Type First

Before enabling tools, determine where buffers originate:

- Heap ByteBuffer.allocate().
- JVM-managed direct ByteBuffer.allocateDirect().
- Netty ByteBuf and allocator.
- Driver or I/O library custom buffer pools.
- Native memory allocated via JNI.
- Buffers managed by framework leases or reference counts.

One application can use multiple buffer types. Never lump every metric into a single "buffer memory" figure.

### 10.2. Capture a Baseline

Record metrics when the app is idle or under steady background load:

- Heap used and post-GC live set.
- Direct/mapped pool count, capacity, and memory used.
- Allocator reserved/active/in-use metrics.
- Leased or in-flight buffer counts.
- Retain/release or lease acquire/close counts if exposed.
- Queue depth, queue age, and pending async task counts.
- Process RSS and container memory limits.

Baselines separate fixed-capacity pools from upward drift per workload cycle.

### 10.3. Reproduce with a Repeatable Workload

Run a load scenario with fixed request counts, payloads, and concurrency. After load ends:

1. Stop the producer.
2. Wait for consumers to finish.
3. Wait for cleanup tasks and callbacks to complete.
4. Re-read active/in-use allocations.
5. Re-read reserved/pooled memory.
6. Compare against baseline.
7. Repeat across multiple cycles.

If active counts fail to return to expected levels while reserved memory stays flat, unfinished ownerships likely remain. If active counts drop while reserved memory holds a high-water mark, the allocator is likely retaining chunks for reuse.

Never call System.gc() as a mandatory "reset" step before measuring. If testing GC-managed direct buffers, explicitly distinguish that test from verifying release on reference-counted buffers.

### 10.4. Enable an Appropriate Leak Detector

For Netty, start with ADVANCED in test/staging to gather access records. If bugs are elusive and test load is small, run PARANOID in a short window. Add touch() at key component boundaries.

For other libraries, enable debug/leak detection per official docs. Never guess system properties or enable every debug flag at once since overhead alters timing.

### 10.5. Trace Ownership

For each leak report:

1. Locate the allocation site.
2. Map the handoff chain across handlers, queues, executors, callbacks, and consumers.
3. Identify who owns the buffer at each step.
4. Find exit branches lacking release or close.
5. Verify retain/release balance.
6. Check whether tasks can be rejected, cancelled before running, or timed out.
7. Check whether handler auto-release conflicts with manual release.
8. Fix the ownership contract or cleanup at the single responsible site.
9. Re-run the same workload and inspect leak reports alongside allocator metrics.

Never blindly insert release at the line closest to a leak report. If ownership already transferred to a consumer, releasing in the producer creates double release or use-after-release. Fix at the proper ownership boundary.

## 11. Trend Analysis and Leak Confirmation

### 11.1. Active Memory vs. Reserved Memory

Plot at least two separate series:

- Active/in-use allocations: buffers currently held by tasks or callers.
- Reserved/pooled memory: memory acquired and retained by the allocator for reuse.

A pool may climb in reserved memory up to a high-water mark and plateau. That can be normal if active allocations drop after load finishes.

A stronger leak signal is active allocations, unclosed leases, or retained buffer counts rising after every identical workload cycle. If active metrics are unavailable, add counters/gauges in wrappers or acquire/release sites—taking care not to break ownership or let instrumentation hold strong references to buffers.

### 11.2. Measure Buffer Hold Duration

Beyond counts, measure time from acquire to release. A buffer that is eventually released yet held longer than expected can still exhaust pools under load.

Useful fields to record:

- Acquire timestamp.
- Component or operation ID.
- Buffer type and capacity.
- Handoff timestamps.
- Release/close timestamp.
- Termination reason: success, failure, timeout, or cancellation.

Use tags free of sensitive data. Avoid capturing full stack traces on every production allocation if overhead is too high; sample or enable in reproduction environments.

### 11.3. Heap Grows While Direct Memory Stays Flat

If heap climbs while direct pools remain steady, suspect wrappers, queue entries, payload objects, tasks, or collections retaining data. Use heap dumps to examine dominator trees and paths to GC roots.

### 11.4. Direct Memory Grows While Heap Barely Changes

If direct memory rises while heap wrappers stay flat, check allocator metrics, BufferPoolMXBean, leased buffer counts, and native allocations. Check whether release is being invoked or the allocator is holding pools high.

### 11.5. RSS Grows Without Heap or Direct Pool Explanations

Expand investigation to JNI/native libraries, thread stacks, memory mappings, metaspace, code cache, and other process-level allocations. NMT can help partially if enabled and allocations fall within its tracking scope.

## 12. Example: Fixing an Async Task Leak

A handler receives a ByteBuf, dispatches a decoding task onto an executor, and returns immediately. If the handler auto-releases the message upon callback return, the task must acquire its own ownership before the callback exits.

Broken pattern:

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf message) {
        executor.execute(() -> decode(message));
    }

The task may execute after the handler releases message, causing use-after-release. Trying to retain in one branch without releasing on executor rejection causes a leak instead.

Pattern with clearer ownership:

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf message) {

        ByteBuf taskBuffer = message.retainedDuplicate();
        AtomicBoolean taskStarted = new AtomicBoolean();
        Runnable task = () -> {
            taskStarted.set(true);
            try {
                decode(taskBuffer);
            } finally {
                taskBuffer.release();
            }
        };

        try {
            executor.execute(task);
        } catch (RejectedExecutionException rejected) {
            if (!taskStarted.get()) {
                taskBuffer.release();
            }
            throw rejected;
        }
    }

Here:

- The handler owns the original message during the callback and the framework auto-releases it per handler config.
- The task receives a retained view with independent ownership.
- The task releases the view in finally whether decode succeeds or throws.
- If the task is not accepted, the rejection branch releases the view.
- Never release taskBuffer in both caller and task once the executor accepts the task.

AtomicBoolean prevents double release if the executor uses a caller-runs policy and the task itself throws RejectedExecutionException. For executors that silently discard tasks or drop queued tasks without running Runnables, dedicated cleanup hooks are still needed; a `taskStarted` flag alone cannot catch every task-discard policy.

If an executor uses silent discard policies or cancels queued tasks without executing Runnables, add matching cleanup hooks. Handling RejectedExecutionException alone is insufficient for all executor policies.

## 13. Common Mistakes When Using Leak Detectors

| Mistake | Why it misleads | Fix |
|---|---|---|
| Treating high RSS as proof of buffer leak | Pools can retain memory for reuse | Compare active vs. reserved memory |
| Enabling detector and passively waiting for logs | Sampling and GC timing can delay reports | Reproduce workload and use an appropriate level |
| Assuming no reports means no leaks | Detectors have scope limits and sampling | Combine ownership metrics and load tests |
| Releasing everywhere to silence warnings | Can introduce double release/use-after-release | Define owners at every boundary |
| Ignoring executor rejection branches | Task never runs so task's finally never runs | Clean up in caller if submission fails |
| Ignoring tasks cancelled before starting | Runnable may never enter finally | Use executor/framework cleanup protocols |
| Holding buffers past auto-release callbacks without retain | Callback end invalidates ownership | Retain/retained view or copy per API |
| Adding retains to "fix" use-after-release | Creates extra ownerships that may never release | Fix lifetimes and ownership transfers |
| Treating allocator reserved memory as active payloads | Pools retain chunks for reuse | Read exact metric definitions |
| Checking heap dumps only | Direct/native payloads are not fully on heap | Use allocator/JVM metrics and NMT |
| Calling System.gc() to make leaks disappear | Does not fix broken ownership or guarantee immediate reclamation | Fix release/close and re-measure |
| Leaving PARANOID on long-term unmeasured | Detector can hurt latency and CPU | Use controlled test windows |

## 14. Investigation and Prevention Checklist

- [ ] Identify whether buffers belong to heap, direct, native, or reference-counted allocators.
- [ ] Read acquire/release or retain/release contracts for your exact library version.
- [ ] Define owners clearly at every synchronous and asynchronous step.
- [ ] Check whether handlers auto-release messages.
- [ ] Audit exception, timeout, cancellation, and executor rejection branches.
- [ ] Enable library-provided leak detection/debug modes in suitable environments.
- [ ] Use access hints or allocation traces to map buffer traversal.
- [ ] Monitor active/in-use and reserved/pooled memory separately.
- [ ] Monitor BufferPoolMXBean for JVM-managed direct/mapped buffers.
- [ ] Use heap dumps to trace strong references holding wrappers or payloads.
- [ ] Use NMT when investigating native memory within JVM tracking scope.
- [ ] Measure leased buffer counts and hold durations.
- [ ] Repeat identical workloads across multiple cycles to compare trends.
- [ ] Confirm active allocations return to expected baseline after load ends.
- [ ] Never mistake reserved memory plateauing at a high-water mark for a leak if active usage dropped and the pool intentionally retains it.
- [ ] Test that no double releases, use-after-release, or leaks occur after fixes.

## 15. Illustrative Scenario

A Netty gateway receives payloads, decodes them into frames, and offloads some work to an executor for async processing. After several hours under heavy load, process direct memory climbs and the pool begins reporting buffer exhaustion.

The operations team initially checked only RSS and suspected an allocator leak. After enabling ADVANCED leak detection in staging with a reproducible load, logs showed several ByteBufs allocated in the decode handler lacked matching releases. Access records showed the buffers passing through the executor enqueue step.

Code inspection revealed the handler extended SimpleChannelInboundHandler with default auto-release. Synchronous processing returned before the task ran, because the task held a plain Java reference to the original message without retaining. An earlier patch had added retain on the happy path yet missed releasing when the executor rejected tasks.

The team standardized ownership under a unified rule:

1. The handler creates a retainedDuplicate before submitting the task.
2. The task takes ownership of the retained view and releases in finally.
3. If the executor rejects, the caller releases the retained view immediately.
4. The original message follows the handler's auto-release mechanism.
5. Tasks cancelled prior to execution are cleaned up via an executor-compatible cleanup hook.

After re-running the same workload, leak reports disappeared during the test window. Active allocations dropped back to baseline once tasks finished; reserved direct memory stayed at the allocator's high-water mark yet remained flat across cycles. The team confirmed this was pool-retained memory for reuse, not an active buffer leak.

This scenario highlights combining three pieces of evidence: leak detectors point to abandoned resources, code ownership locates the missing cleanup branch, and allocator metrics confirm active usage falls after the fix. Watching RSS alone fails to distinguish these three states.

## 16. Conclusion

Effective buffer leak detection relies on the lifecycle mechanisms used by the library itself. For reference-counted buffers, hunt for unbalanced retain/release calls and missed ownership handoff branches. For JVM-managed direct ByteBuffers, watch BufferPoolMXBean and wrapper reference paths. For custom native allocators or buffer pools, rely on library-provided leak detectors and metrics.

When investigating:

1. Identify the buffer type and official release API.
2. Enable leak detection appropriate for the library version and environment.
3. Inspect allocation traces, access records, and hints to trace ownership.
4. Distinguish active memory from reserved memory retained by pools for reuse.
5. Audit exception, cancellation, timeout, and executor rejection paths.
6. Combine allocator metrics, JVM metrics, heap dumps, and NMT within their proper scopes.
7. Re-run identical workloads across multiple cycles to confirm active usage returns to expected levels.

A leak report is a starting point for tracing lifetimes—not a reason to scatter ad-hoc releases. When ownership is explicit and verified with library mechanisms, applications catch leaks early while retaining the benefits of pooling and streaming.
