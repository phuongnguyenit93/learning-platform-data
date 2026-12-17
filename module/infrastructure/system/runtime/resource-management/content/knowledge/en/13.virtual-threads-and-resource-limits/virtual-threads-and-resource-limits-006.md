# Pinning and Behavior Differences Across JDK Versions

Virtual threads help a Java application handle many concurrent tasks without creating one native OS thread per task. When a virtual thread waits at a blocking operation for which the JVM supports unmounting, it is detached from its carrier platform thread; the carrier can run another virtual thread. This mechanism lets the logical task count far exceed the native thread count.

**Pinning** occurs when a virtual thread cannot unmount from its carrier during an execution interval. If the virtual thread performs a blocking operation while pinned, the carrier thread is held as well. When many carriers are held simultaneously, the scheduler has less capacity to execute other virtual threads, reducing throughput and increasing queueing latency.

Pinning behavior depends on the JDK. In JDK 21–23, a virtual thread can be pinned when blocking inside a **synchronized** region or executing native code. Starting in JDK 24, JEP 491 eliminates most pinning caused by monitor synchronization; native and foreign calls still require separate evaluation. Therefore, diagnose on the exact JDK being run rather than mechanically applying guidance from another version.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this lesson helps identify pinning, understand its impact on carriers and concurrency limits, choose solutions suited to the JDK version, and verify with JFR and realistic load.

## Learning Objectives

After this lesson, learners can:

- Explain virtual threads, carrier threads, mounting, and unmounting.
- Distinguish pinning from ordinary blocking and monitor contention.
- Describe pinning behavior caused by `synchronized` in JDK 21–23.
- Explain the changes introduced by JEP 491 in JDK 24.
- Identify remaining pinning when virtual threads invoke native/foreign code.
- Assess the impact of held carriers on the scheduler, throughput, and latency.
- Use JFR and JDK-appropriate diagnostic tools to locate pinning.
- Choose remedies for legacy code and code running on newer JDKs.
- Test and enforce limits on native calls or blocking dependencies.

## 1. How Do Virtual Threads Run on Carriers?

A virtual thread is a `java.lang.Thread` scheduled by the JVM. It is not permanently bound to one native thread throughout its lifecycle. When ready to run, the scheduler mounts the virtual thread onto a carrier platform thread; the carrier is the native thread executing the virtual thread's code on the CPU.

When a virtual thread reaches an unmount-capable blocking point:

1. The virtual thread saves its continuation state.
2. The JVM detaches the virtual thread from the carrier.
3. The carrier returns to the scheduler to run another virtual thread.
4. Once the wait operation finishes, the virtual thread can be mounted onto an available carrier and resume.

Conceptual diagram:

~~~mermaid
flowchart TD
    A["Virtual thread ready"] --> B["Mount onto carrier"]
    B --> C["Execute Java code"]
    C --> D{"Encounter blocking operation?"}
    D -->|No| C
    D -->|Yes, unmount supported| E["Unmount and save continuation"]
    E --> F["Carrier runs another virtual thread"]
    E --> G["I/O or wait condition completes"]
    G --> H["Virtual thread ready to resume"]
    H --> B
    D -->|Pinned| I["Virtual thread stays attached to carrier"]
    I --> J["Carrier held during blocking"]
    J --> K["Carrier freed only when pinned section ends"]
~~~

The number of virtual threads can be large, while the number of carrier platform threads is usually much smaller and managed by the scheduler. Therefore, the ability to unmount is critical to getting the most out of this model.

## 2. What Is Pinning?

Pinning is the state where a virtual thread cannot unmount from its carrier during an execution section. Pinning does not mean the virtual thread cannot run; it continues running normally on the carrier. The problem arises when the virtual thread blocks while pinned: the carrier also cannot switch to run another virtual thread.

### 2.1. Pinning Differs from Ordinary Blocking

Ordinary blocking can release the carrier:

- A virtual thread waits on a socket or JVM-supported I/O operation.
- A virtual thread parks on a synchronization primitive that supports unmounting.
- A virtual thread sleeps or waits on a condition handled by the scheduler.

When unmounting succeeds, the virtual thread waits while the carrier serves other tasks.

When pinned:

- The virtual thread remains attached to the carrier.
- The blocking operation makes the carrier wait alongside the virtual thread.
- Carrier pool capacity drops during that time.
- Many simultaneously pinned virtual threads can reduce capacity to process other tasks.

### 2.2. Pinning Is Not Monitor Contention

Monitor contention occurs when a thread must wait to enter a `synchronized` region held by another thread. Pinning is the inability of a virtual thread to unmount from its carrier.

Both phenomena can appear together, yet they are not the same:

- A very brief, non-blocking `synchronized` section does not necessarily cause carrier issues.
- A virtual thread waiting on a monitor can be pinned on older JDKs when it cannot unmount along that synchronization path.
- A virtual thread can be pinned in a native call without holding any Java monitor at all.
- Starting in JDK 24, monitor implementation changes remove most `synchronized`-induced pinning, but do not turn native blocking into an unmount-capable operation.

Do not use the count of `synchronized` blocks in code as a pinning metric. Look for sections that actually block while the virtual thread is in a pinned state.

## 3. JDK 21–23: Blocking Inside synchronized Can Pin Carriers

Virtual threads were standardized in Java 21. In JDKs 21, 22, and 23, the JVM may be unable to unmount a virtual thread when it blocks inside a `synchronized` block or `synchronized` method. In that case, the carrier is held along with the virtual thread.

Example:

~~~java
public final class LegacyCache {
    public synchronized byte[] load(String key) throws IOException {
        // Cache lookup or state update
        return blockingFileRead(key);
    }
}
~~~

If `blockingFileRead()` waits on file I/O while the virtual thread holds the intrinsic monitor, the virtual thread can be pinned to its carrier in JDK 21–23. Meanwhile, the carrier cannot switch to another virtual thread.

### 3.1. What Increases the Risk?

- Blocking I/O located inside a `synchronized` method/block.
- Network calls or database calls holding a monitor for a long duration.
- Calling `Thread.sleep()` or waiting on I/O while still holding a monitor; `Thread.sleep()` does not release monitors.
- Critical sections whose execution time varies unpredictably with load.
- Many virtual threads passing through a monitor region containing blocking operations.

Not every `synchronized` block needs changing. A small critical section that only updates in-memory state without waiting on I/O may remain completely appropriate.

`Object.wait()` has different semantics from `Thread.sleep()`: `wait()` releases the monitor while waiting and reacquires it before continuing. Do not conflate these two APIs as the same example of sleeping while holding a monitor.

### 3.2. Approaches for JDK 21–23

Move blocking parts outside the monitor region:

~~~java
public final class LegacyCache {
    private final Object lock = new Object();
    private byte[] cached;

    public byte[] load(String key) throws IOException {
        synchronized (lock) {
            if (cached != null) {
                return cached;
            }
        }

        // Perform I/O outside synchronized
        byte[] loaded = blockingFileRead(key);

        synchronized (lock) {
            if (cached == null) {
                cached = loaded;
            }
            return cached;
        }
    }
}
~~~

This example illustrates reducing monitor hold time. In a real application, handle two threads loading the same key concurrently, invalidation, visibility, duplicate I/O, and byte array ownership. Do not copy this snippet without addressing cache correctness.

Another option is `ReentrantLock` if locking must span a parkable operation. Waiting on park-based lock primitives can allow virtual threads to unmount on supported JDKs. Still, replacing `synchronized` with `ReentrantLock` is not a blind mechanical edit: ensure `unlock()` in `finally`, preserve memory visibility, and evaluate fairness/interrupt semantics.

## 4. JDK 24: JEP 491 Changes Monitor Synchronization

JEP 491, *Synchronize Virtual Threads without Pinning*, was introduced in JDK 24. This change allows virtual threads to unmount when waiting on monitors and when blocking inside synchronized methods/statements, eliminating most pinning caused by monitor synchronization.

This means:

- Ordinary `synchronized` code no longer requires wholesale conversion purely to avoid pinning on JDK 24+.
- Virtual threads can unmount when blocked in monitor scenarios that previously held carriers.
- Monitor contention can still make virtual threads wait and impact latency; JEP 491 does not eliminate lock contention overhead.
- Native methods and foreign function calls can still pin virtual threads while executing.

### 4.1. Example: Same Code Across Two JDK Generations

~~~java
public synchronized Result refresh() throws IOException {
    return blockingNativeOrIoOperation();
}
~~~

| Runtime | When a Virtual Thread Blocks Inside This Method |
|---|---|
| JDK 21–23 | May pin because it is executing synchronized code / holding a monitor |
| JDK 24+ | Monitor synchronization no longer causes pinning on its own; check whether the inner blocking operation is a native/foreign call |

If `blockingNativeOrIoOperation()` performs I/O via an unmount-capable Java API, the virtual thread can release its carrier on JDK 24+. If it calls a blocking native method or foreign function, the carrier can still be held.

### 4.2. Do Not Assume All Blocking Is Now Safe

JEP 491 resolves pinning tied to monitor synchronization only. It does not guarantee that every library, JNI call, foreign call, driver, or native I/O can unmount.

After upgrading the JDK:

- Re-verify the exact JDK version inside production containers.
- Capture a JFR recording during workloads containing native calls.
- Read the release notes for the running JDK.
- Re-benchmark throughput, p95/p99, and carrier utilization.
- Keep concurrency limits in front of dependencies even though monitor pinning dropped.

## 5. Native and Foreign Calls: Pinning Sources That Require Attention

A virtual thread can be pinned while executing a native method or foreign function. While the JVM is inside native code, the virtual thread cannot be detached from its carrier via the normal continuation mechanism.

If the native call completes quickly, carrier hold time may be negligible. If the native call blocks long on files, sockets, devices, or external libraries, the carrier can be held for that entire interval.

### 5.1. JNI Example

~~~java
public final class NativeDevice {
    public native int readDevice(byte[] target, int timeoutMillis);

    public int read(byte[] target) {
        return readDevice(target, 5_000);
    }
}
~~~

If `readDevice()` waits on a native resource for seconds, the calling virtual thread can hold its carrier throughout the native call. Creating more virtual threads does not automatically spawn extra carriers to cover every waiting native call.

### 5.2. Foreign Function & Memory API

The Foreign Function & Memory API lets Java call native functions without traditional JNI. When a virtual thread calls a foreign function, evaluate the native function's execution duration and blocking behavior. Long or blocking native calls can hold carriers.

Not every native call causes issues. A short, CPU-bound native function only occupies the carrier during normal execution. Risk concentrates around native calls that run long or block under high concurrency.

### 5.3. Third-Party Libraries

A library may hide native calls behind a Java API. Examples include compression, cryptography, database drivers, TLS, media codecs, or device clients. When using virtual threads, know which APIs cross into native code and can block.

If library documentation is unclear:

- Check documentation and implementation for the exact version in use.
- Use JFR to look for pinned durations.
- Benchmark under target concurrency.
- Set timeouts and limit concurrent native operations.
- Consider running blocking native operations on a separate bounded platform-thread executor to isolate the carrier scheduler.

## 6. How Pinning Affects the Scheduler and Latency

The virtual thread scheduler executes many virtual threads on a pool of carrier platform threads. When a carrier is pinned and blocked, it cannot serve other virtual threads during the hold interval.

### 6.1. Carrier Capacity

Suppose the scheduler has 16 carriers and 12 of them are simultaneously held by long-running native calls. Only about 4 carriers remain available for other virtual threads during that interval. This is an illustrative example, not an exact prediction of scheduler throughput.

Consequences can include:

- Runnable virtual threads waiting for carriers.
- Rising queueing delay.
- Dropping throughput despite creating vast numbers of virtual threads.
- Rising p95/p99 latency.
- Unrelated tasks unaffected by native calls still suffering because they share the carrier pool.

### 6.2. The Scheduler Does Not Replace Resource Limits

Virtual threads lower thread-per-task cost without making dependencies infinitely scalable. An application can create many waiting virtual threads, yet a database still accepts only a fixed number of connections and a native library may support only a bounded number of concurrent calls.

Use semaphores, connection pools, rate limiters, or bounded executors to limit scarce resources. Do not rely on virtual thread counts as the sole bound for DB, remote APIs, or native devices.

### 6.3. Distinguishing Carrier Starvation from CPU Saturation

Two conditions can both raise latency:

- **CPU saturation:** carriers are executing CPU-bound work; CPU utilization is high and runnable work is abundant.
- **Carriers held due to pinning:** carriers are blocked in pinned sections; application CPU utilization may look disproportionately low while available carriers shrink.

Cross-reference JFR pinned events, carrier thread states, CPU utilization, throughput, and queue delays to tell them apart.

## 7. Diagnosing Pinning by JDK Version

Diagnosis must start by confirming the exact runtime. Build JDK, IDE JDK, and production container JDK may differ.

### 7.1. Verify the Running Version

~~~shell
java -version
jcmd PID VM.version
~~~

Record vendor, version, build, and JVM flags. If the service runs in a container, inspect the actual executable and process inside the container rather than just the build machine's JDK.

### 7.2. JFR: VirtualThreadPinned

Java Flight Recorder includes the `jdk.VirtualThreadPinned` event to record virtual threads pinned during blocking. You can capture a time-bounded recording:

~~~shell
jcmd PID JFR.start name=vt-pinning settings=profile duration=120s filename=vt-pinning.jfr
jfr summary vt-pinning.jfr
jfr print --events jdk.VirtualThreadPinned vt-pinning.jfr
~~~

Events can supply duration and stack traces depending on recording settings and JDK. Check the event configuration and threshold of the active profile; do not assume all short pins are recorded.

When analyzing:

- Group stack traces by native method, foreign call, or synchronized code.
- Inspect durations and frequencies of pinned events.
- Correlate timestamps with throughput, p95/p99, and carrier states.
- Identify associated dependencies or endpoints.
- Repeat under representative workload to confirm.

### 7.3. jdk.tracePinnedThreads on Older JDKs

In some JDK 21–23 builds, you can pass the system property:

~~~shell
-Djdk.tracePinnedThreads=full
~~~

or `short` to instruct the JVM to print a stack trace when a virtual thread is pinned in supported situations. This is a version-dependent diagnostic tool; check documentation for your specific JDK and do not treat the absence of logs as proof of zero pinning.

On JDK 24+, prefer JFR to locate remaining pinning cases, especially native/foreign calls. Event names, configuration, and diagnostic capabilities should be verified on the deployed JDK build.

### 7.4. Thread Dumps and Runtime Metrics

You can capture virtual-thread-aware thread dumps on supporting JDKs:

~~~shell
jcmd PID Thread.dump_to_file -format=json threads.json
~~~

Dump command and capabilities depend on the JDK version. Thread dumps help inspect stacks and thread states, yet do not replace JFR pinned events for measuring pinning duration.

Monitor additionally:

- Live virtual threads and carrier thread counts.
- Carrier runnable, blocked, and active durations.
- Active native calls and completion times.
- Queue delay before tasks execute.
- Throughput, p50/p95/p99, and timeouts.
- CPU utilization, context switching, and memory.

## 8. Choosing Remedies by JDK

| Scenario | JDK 21–23 | JDK 24+ |
|---|---|---|
| Blocking I/O inside `synchronized` | Can pin carrier; extract I/O from monitor or consider parkable locks | Monitor no longer causes pinning on its own; still verify I/O APIs |
| Short, non-blocking critical section | Usually needs no change just for pinning | Usually needs no change just for pinning |
| Long-blocking native method | Can pin carrier | Can still pin carrier |
| Long-blocking foreign function | Can pin carrier | Can still pin carrier |
| Many virtual threads waiting on a dependency | Bound with pools/semaphores and timeouts | Must still bound with pools/semaphores and timeouts |
| Need to investigate pinning | JFR and version-appropriate diagnostic properties | JFR and inspecting native/foreign calls |

### 8.1. Keep synchronized Where Appropriate

If a critical section is short, contains no blocking operations, and has simple semantics, `synchronized` remains a valid tool. JDK 24 further removes reasons to replace every monitor solely for virtual threads.

Never replace all monitors with `ReentrantLock` without evaluating:

- Correctness and memory visibility.
- Interruptibility while waiting on the lock.
- Fairness and throughput.
- Lock ordering and deadlock risks.
- Unlock lifecycle inside `finally`.

### 8.2. Isolating Blocking Native Workloads

If a native library has long-blocking calls, isolate them in an executor using platform threads with a bounded worker count. Virtual threads submitting to that executor wait for results; the virtual thread's carrier can be released while awaiting the `Future` if the wait API supports unmounting.

Example:

~~~java
ThreadPoolExecutor nativeExecutor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());

Future<Integer> result = nativeExecutor.submit(
        () -> nativeDevice.readDevice(buffer, 5_000));

int bytesRead = result.get(6, TimeUnit.SECONDS);
~~~

This example isolates native calls across at most 8 platform workers with a bounded queue. Handle rejections, timeouts, cancellation, and shutdown; timing out in `get()` does not guarantee the native call stopped. If the native library does not support interruption, configure timeouts inside the native API itself or use a dedicated cancellation mechanism.

### 8.3. Bounding Native Concurrency

If a native library is only safe or provisioned for a limited number of concurrent calls, place a semaphore before submitting native work. This prevents thousands of virtual threads from pushing calls into the native layer simultaneously.

Semaphores bound concurrent operations, not make a blocking native call unmount from its carrier. When paired with a dedicated platform-thread executor, align the semaphore and worker count to prevent queue retention or holding permits too long.

## 9. Testing Pinning Under Load

Do not test only with a single unit test calling a `synchronized` or native method. Pinning is a carrier-retention issue under concurrency.

### 9.1. Designing the Workload

Construct a workload with:

- Many virtual threads calling an endpoint concurrently.
- A group of tasks passing through `synchronized` code with blocking operations.
- A group calling native/foreign functions with controlled execution times.
- A group of normal I/O tasks as a baseline.
- Explicitly recorded arrival rates and concurrency levels.

Run on both JDK 21–23 and JDK 24+ if comparing monitor behavior. Keep workload, scheduler settings, CPU quota, and dependencies identical for meaningful comparison.

### 9.2. Metrics to Compare

- Count and total duration of `jdk.VirtualThreadPinned`.
- Carrier utilization and carrier hold duration.
- Successful throughput.
- p50, p95, and p99 latency.
- Queueing delay and waiting runnable virtual threads.
- CPU utilization and GC.
- Native call concurrency and timeouts/rejections.

### 9.3. Evaluation Criteria

A good change should:

- Reduce pinned duration or long-held carriers.
- Improve or preserve throughput at the target arrival rate.
- Reduce queue delays and tail latency.
- Avoid raising errors, timeouts, or memory past budget.
- Avoid spawning excessive platform threads or queue backlogs in auxiliary native executors.

If JFR pinned events drop yet p99 does not improve, the latency cause may lie in dependencies, queues, or another CPU saturation source. Never conclude from a single metric alone.

## 10. Common Pitfalls

- **Assuming every `synchronized` pins:** the core risk is a virtual thread blocking under un-unmountable conditions; short non-blocking sections do not mean carriers are held long.
- **Applying JDK 21 guidance to JDK 24:** JEP 491 changes monitor pinning.
- **Assuming JDK 24 eliminates all pinning:** native/foreign calls can still hold carriers.
- **Confusing pinning with monitor contention:** contention is waiting for a lock; pinning is inability to unmount.
- **Adding virtual threads to compensate for held carriers:** does not add native carrier capacity.
- **Using virtual threads while removing semaphores/connection pools:** dependencies remain finite.
- **Watching only CPU utilization:** carriers can be blocked while CPU looks idle.
- **Using `ReentrantLock` to replace every `synchronized`:** increases complexity and alters semantics.
- **Assuming cancel/timeout halts native calls:** native APIs require dedicated timeouts or cancellation support.
- **Failing to check the JDK inside containers:** production versions may differ from local/build environments.
- **Relying on the absence of pinning logs:** event thresholds and diagnostic support vary by JDK/settings.
- **Isolating native calls in an executor with an unbounded queue:** queues still retain payloads and raise memory usage.

## 11. Diagnostic and Remediation Workflow

**1. Verify JDK.** Record exact vendor/version/build of the live JVM, specifically whether runtime is prior to or from JDK 24 onward.

**2. Identify symptoms.** Record throughput, p95/p99, timeouts, CPU, virtual thread count, and carrier metrics over the same window.

**3. Capture JFR.** Enable a time-bounded recording and inspect `jdk.VirtualThreadPinned`; verify event settings and thresholds.

**4. Read stack traces.** Classify pinning as monitor-related on older JDKs or native/foreign-call-related.

**5. Inspect code paths.** Locate blocking operations inside `synchronized` regions, native methods, foreign functions, and third-party libraries.

**6. Choose JDK-appropriate fixes.** For JDK 21–23, move blocking out of monitors where needed; for JDK 24+, focus on remaining pinning in native/foreign calls.

**7. Enforce resource controls.** Configure semaphores, bounded executors, queues, timeouts, and rejection/backpressure for native/dependency operations.

**8. Re-test.** Run the identical workload and compare pinned duration, carrier utilization, throughput, queue delay, and p99.

**9. Verify lifecycles.** Confirm timeouts/cancellations do not release buffers or shared resources while native operations still access them.

**10. Document scope.** Save JDK version, JVM flags, JFR recordings, workload, and conclusions to avoid misapplying findings across runtimes.

## 12. Operational Checklist

- [ ] Verified JDK vendor, version, and build in the live runtime environment.
- [ ] Distinguished virtual threads, carriers, and platform/native threads.
- [ ] Distinguished pinning from ordinary blocking and monitor contention.
- [ ] Evaluated `synchronized` blocking for JDK 21–23 vs. JDK 24+.
- [ ] Audited native methods and foreign function calls.
- [ ] Captured JFR and inspected `jdk.VirtualThreadPinned` with appropriate event settings.
- [ ] Used diagnostic properties only when supported by the specific JDK.
- [ ] Correlated carrier utilization, queue delay, throughput, and p95/p99.
- [ ] Extracted blocking I/O from monitors where needed on older JDKs.
- [ ] Bounded native/dependency concurrency with semaphores or bounded executors.
- [ ] Set timeouts and verified native cancellation semantics.
- [ ] Checked queue capacity and rejection handling on auxiliary executors.
- [ ] Tested identical workloads before and after changes.
- [ ] Confirmed memory, CPU, and resource budgets remain within limits.

Pinning forces a virtual thread to keep occupying its carrier when it cannot unmount. JDK 21–23 can pin when blocking inside `synchronized` code; JDK 24 with JEP 491 eliminates most monitor pinning, yet native and foreign calls can still hold carriers. Diagnosing against the exact JDK, inspecting JFR, and bounding native/dependency concurrency let you leverage virtual threads while protecting throughput, latency, and resource budgets.
