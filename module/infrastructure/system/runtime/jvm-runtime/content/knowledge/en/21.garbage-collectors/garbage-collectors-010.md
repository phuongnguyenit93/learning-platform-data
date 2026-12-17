# Epsilon for Non-Reclaiming Allocation Experiments

## 1. What Problem Does Epsilon Solve?

Epsilon is a no-op garbage collector in HotSpot: the JVM allocates objects on the Java heap as usual, yet the collector performs no memory reclamation. Objects that become unreachable continue occupying space until the process terminates. Once the heap lacks enough room for a new allocation, the application can throw `OutOfMemoryError`.

This property makes Epsilon useful for experiments with controlled duration and memory budgets. You can observe an application's allocation cost without periodic reclamation work, measure heap consumption rates, test out-of-heap failure behavior, or establish a baseline to compare against reclaiming collectors.

Epsilon is not a general-purpose collector for long-running services. It does not free dead objects, relocate objects to create space, or automatically fall back to another collector when the heap fills up.

## 2. How Does Epsilon Work?

### 2.1. Allocation Still Works Normally

Java applications continue using `new`, arrays, collections, and standard APIs. The JVM still manages object layouts, headers, fields, TLABs, and runtime-appropriate allocation paths.

On HotSpot, many small objects are still allocated through Thread-Local Allocation Buffers (TLABs). The fast path normally advances an allocation pointer within the thread's dedicated buffer. When a TLAB runs out or an allocation requires special handling, the runtime takes a slow path.

Epsilon omits object reclamation once objects become unreachable. It still performs allocation and heap management work. Therefore, do not interpret Epsilon as "zero memory cost" or "every allocation is merely a pointer bump."

### 2.2. Dead Objects Still Occupy Heap

With a normal collector, unreachable objects can be reclaimed in a GC cycle. With Epsilon, an object becoming unreachable frees zero space for new allocations.

Example:

~~~java
static void allocateTemporaryData() {
    byte[] data = new byte[1024 * 1024];
    // Use data and return from the method.
}
~~~

Once the method returns, the array is unreachable. With a reclaiming collector, its memory can be reused after collection. With Epsilon, that heap space remains consumed until the process exits.

This holds true for large object graphs as well. A parent object may lose its reference, yet Epsilon never traverses the graph to reclaim child objects.

### 2.3. No Collection Cycles to Reclaim Heap

Epsilon is called a no-op collector because it performs no reclamation work such as tracing, sweeping, or evacuation to recover dead objects. There is no regular GC cycle to replenish allocatable heap space.

Applications cannot rely on "waiting for GC to run" to free memory. When heap exhaustion occurs, no fallback collector steps in to clean the heap for Epsilon.

### 2.4. No GC Pauses Does Not Mean Zero Pauses

Epsilon avoids collector-driven reclamation pauses, yet applications can still experience latency from:

- TLAB refills or allocation slow paths.
- Page faults, memory commits, and operating system activity.
- Scheduler delays, CPU throttling, and context switches.
- Locks, I/O, and safepoints triggered by other runtime operations.
- JIT compilation, class loading, or other JVM work.

Thus, Epsilon helps isolate GC reclamation cost in certain measurements, but does not guarantee zero latency or hard real-time behavior.

## 3. JDK Versions and How to Enable Epsilon

Epsilon was introduced into OpenJDK via JEP 318 and appeared in JDK 11 as an experimental HotSpot feature. Availability and flag status depend on JDK vendor/build. Verify the exact runtime you run rather than assuming all JVMs support it.

Enable Epsilon on HotSpot builds requiring experimental options to be unlocked:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -version
~~~

If the command rejects the flag or reports the collector unavailable, check JDK vendor, version, and build. Do not ignore startup errors by assuming the JVM selected Epsilon.

Running an application with Epsilon:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xms2g -Xmx2g -Xlog:gc* -jar app.jar
~~~

In this example, initial and maximum heap are both set to 2 GiB to establish an easy-to-interpret budget. This is illustrative only; calculate values based on actual workload and memory limits.

Unified logging is supported from JDK 9 onward. Older JDKs use different logging syntax; since Epsilon debuted in JDK 11, practical environments typically support unified logging.

## 4. Budgeting the Heap Before Running

### 4.1. Why Must You Calculate Cumulative Allocation Over Time?

With a reclaiming collector, total bytes allocated over a process lifetime can be many times larger than max heap because dead objects are reclaimed and space is reused.

With Epsilon, cumulative allocations on the heap closely match total heap capacity consumed, including unreachable objects. Therefore, run duration is directly part of the memory budget.

A rough estimation formula:

~~~text
required heap ≈ initial live data
                + allocation rate × run duration
                + safety margin
~~~

This formula is for planning, not an exact heap layout calculation. Account for object headers, alignment, array/object overhead, TLAB waste, library allocations, JIT/runtime allocations, and workload fluctuations. If initial live data is already included in total allocation from JVM startup, do not double-count it.

### 4.2. Capacity Calculation Example

Suppose an experiment has:

- Initial retained data: 450 MiB.
- Measured allocation rate: 35 MiB/s.
- Maximum duration: 90 seconds.
- Safety margin: 25% over the projected total.

Allocation over the run duration:

~~~text
35 MiB/s × 90 s = 3,150 MiB
~~~

Total before margin:

~~~text
450 MiB + 3,150 MiB = 3,600 MiB
~~~

Budget with margin:

~~~text
3,600 MiB × 1.25 = 4,500 MiB
~~~

You may pick a heap max larger than 4,500 MiB if your memory budget permits. Never set heap max strictly equal to the calculated figure and assume safety; test with representative data and duration while watching process RSS.

### 4.3. Measuring Allocation Rate

Measure allocation rate on the same JDK, same code paths, and same input distribution. Use JFR allocation events/samples, allocation profilers, or benchmark harnesses to estimate bytes allocated per second.

If the workload varies over time, use peak-phase rates or an appropriate percentile rather than a full-day average. A brief burst can exhaust the heap earlier than an average-based calculation predicts.

### 4.4. Estimating Remaining Headroom by Time

A practical estimate:

~~~text
remaining runtime ≈ available heap headroom / observed allocation rate
~~~

If 700 MiB remains and the current allocation rate is 50 MiB/s, estimated remaining runtime is only about 14 seconds. Actual rates can rise or fall, so treat this metric as an early-stop signal rather than an exact countdown timer.

## 5. Heap Max, RSS, and Container Limits

### 5.1. `-Xmx` Is Not the Entire Process Memory Budget

A Java process also consumes metaspace, code cache, thread stacks, direct buffers, JNI/native allocations, GC/runtime structures, and memory mappings. Epsilon does not reclaim heap objects, nor does it eliminate those native memory usages.

In containers, memory limits apply to the cgroup/process scope per runtime configuration. Setting `-Xmx` right against the memory limit risks OOM-killing the process from native memory or page commitment before Java heap hits its cap.

### 5.2. Leave Headroom for Native Memory

When configuring, inspect together:

- Java heap max and heap committed.
- Native memory and direct buffers.
- Thread count and stack sizes.
- Metaspace and JIT code cache.
- RSS and cgroup memory current/max.
- Memory of auxiliary processes if sharing the cgroup.

Do not assign the entire container memory limit to the heap. The right headroom ratio depends on the application, thread count, native libraries, direct buffers, and OS commit behavior.

### 5.3. Fixed Heap for Repeatable Experiments

Setting `-Xms` equal to `-Xmx` makes the heap budget clearer and avoids variability from heap resizing during experiments. However, a fixed heap can make the JVM commit or reserve more memory earlier depending on runtime/OS. Check RSS and memory commitment rather than flag values alone.

Depending on environment, `AlwaysPreTouch` can touch heap pages at startup so page-fault overhead occurs upfront rather than during measurement. This is an experiment-specific option, not a mandatory default; it alters startup duration and memory commitment.

## 6. Epsilon Use Cases

### 6.1. Benchmarking to Isolate Reclamation Cost

Epsilon can act as a baseline to observe how a workload runs without dead-object reclamation work. Comparing against other collectors helps estimate the overhead attributable to GC reclamation.

This is not a measure of "best production performance." Epsilon lets the heap accumulate dead objects and can require far larger heaps than reclaiming collectors. When comparing, keep workload, JDK, CPU, heap budget, duration, and measurement method consistent; state clearly that Epsilon performs no reclamation.

### 6.2. Short-Lived Applications with Strict Memory Bounds

A short-running process with a known maximum data volume that finishes before exhausting the heap can be a candidate experiment. For instance, a small batch task or one-off processing tool might complete before reclamation is needed.

The critical requirement is that total allocation must be reliably bounded with sufficient headroom. If inputs are unbounded or runtime is open-ended, any load spike under Epsilon turns into heap exhaustion.

### 6.3. Testing Memory Pressure and Heap Exhaustion Behavior

Epsilon is useful for creating predictable exhaustion: allocations steadily consume heap until none remains. You can test:

- How the application behaves when receiving `OutOfMemoryError`.
- Logging and exit policies upon heap exhaustion.
- Supervisor/restart mechanisms.
- Alerting based on heap usage and allocation rate.
- Time-to-exhaustion estimates.

Conduct these tests only in isolated environments with small, controlled heaps and no critical production data.

### 6.4. JVM/Runtime Integration Testing

Epsilon can also aid VM, allocation-path, tooling, or framework tests that require a minimal collector to verify runtime behavior. Specific support scope depends on JDK and test harness.

## 7. When Should You Not Use Epsilon?

Do not use Epsilon as a default choice for:

- Long-running web services.
- Workers continuously processing tasks without bounded total allocation.
- Applications with unpredictable traffic or inputs.
- Processes whose heap budget sits close to memory limits.
- Systems needing automatic object reclamation for sustained operation.
- Workloads where dead objects account for most allocations over time.
- Production services needing to recover from allocation bursts without restarting.

Epsilon has no mechanism to recover heap from unreachable objects. Increasing `-Xmx` only delays exhaustion; it does not turn Epsilon into a reclaiming collector.

## 8. Observing Epsilon at Runtime

### 8.1. GC Logging

Enable logs:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseEpsilonGC -Xms1g -Xmx1g -Xlog:gc*,gc+heap=debug -jar app.jar
~~~

Logs confirm the selected collector and show heap/allocation info published by the runtime. Because Epsilon performs no reclamation, do not expect young/mixed/full collection sequences like reclaiming collectors.

Tags, detail levels, and log contents depend on the JDK. Inspect log headers to confirm the actual collector rather than inferring solely from the command line.

### 8.2. Inspecting the Heap with `jcmd`

Useful HotSpot diagnostic commands:

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

These display heap info, flags, and process command line. Exact syntax and capabilities depend on the JDK. None of these commands make Epsilon reclaim objects.

### 8.3. Allocation Profiles and JFR

JFR can provide allocation samples and execution context to find call paths allocating heavily. Example:

~~~bash
jcmd <pid> JFR.start name=epsilon-allocation settings=profile duration=30s filename=epsilon-allocation.jfr
jfr summary epsilon-allocation.jfr
~~~

If the recording contains suitable allocation events, print them:

~~~bash
jfr print --events jdk.ObjectAllocationSample epsilon-allocation.jfr
~~~

`ObjectAllocationSample` is sampled, not a full record of every allocation. Use it to find prominent classes/call paths; use counters or dedicated benchmarks when exact total allocation counts are needed.

### 8.4. Histograms and Heap Dumps

Histograms can inspect class instances and shallow sizes:

~~~bash
jcmd <pid> GC.class_histogram -all
~~~

Depending on JDK version, `-all` includes unreachable objects in the histogram; verify `GC.class_histogram` syntax for your runtime. With Epsilon, those unreachable objects still occupy heap. Heap dumps and Eclipse MAT can separate objects reachable from GC roots from unreachable objects still occupying heap. When taking a heap dump, check options for including all objects if analyzing unreachable ones is your goal.

This is a critical distinction: "unreachable" does not mean "freed" when running Epsilon.

Heap dumps/histograms can take significant time and memory and may expose sensitive data. Run them in test environments and protect artifacts per appropriate procedures.

## 9. Observing Heap Exhaustion and `OutOfMemoryError`

### 9.1. No Reclamation After Allocation Failure

When the heap lacks space for a new allocation, Epsilon cannot run a GC cycle to recover dead objects. The JVM can throw `OutOfMemoryError`, typically citing Java heap space.

If application code catches `OutOfMemoryError` and continues, subsequent allocations will likely keep failing because the underlying exhaustion remains. Do not treat catching OOME as a general recovery mechanism.

### 9.2. Specifying Process Exit Behavior

In experiments where the process should exit cleanly upon OOME, consider:

~~~bash
-XX:+ExitOnOutOfMemoryError
~~~

This flag instructs the JVM to exit when encountering `OutOfMemoryError` on supporting runtimes. Check documentation and behavior on your target JDK before using. It can be paired with heap dump or OOME logging if needed for analysis, while budgeting extra memory and artifact generation time.

### 9.3. Distinguishing Java Heap OOME from Container OOM-Kill

These are two distinct failure modes:

| Situation | Symptoms |
|---|---|
| Java heap exhaustion | JVM throws `OutOfMemoryError` when heap allocation fails |
| Container/host OOM-kill | OS or cgroup terminates the process for exceeding memory limits; JVM may have no chance to log a Java exception |
| Native allocation failure | Native memory, direct buffers, thread stacks, or native libraries fail to allocate |
| Heap has room yet task fails | May be another resource limit, not necessarily Epsilon heap exhaustion |

Monitor both Java heap and RSS/cgroup memory to identify why a process terminated.

## 10. Designing Controlled Experiments

### 10.1. Bounding Total Bytes Allocated

Example workload allocating a fixed total volume:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class BoundedAllocation {
    public static void main(String[] args) {
        int count = 200;
        int bytesPerArray = 1024 * 1024;
        List<byte[]> retained = new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            retained.add(new byte[bytesPerArray]);
        }

        System.out.println("Allocated arrays: " + retained.size());
    }
}
~~~

This example retains references in a list to represent live data. Even if you drop references on each iteration, Epsilon still does not reclaim allocated arrays; total allocation must still fit inside the heap budget.

Actual object footprint is at least the array payload plus object headers/alignment and auxiliary structures. Leave headroom rather than assuming 200 arrays of 1 MiB consume exactly 200 MiB of heap.

### 10.2. Running Workloads for a Fixed Duration

For workloads allocating continuously, set a fixed time limit or iteration cap. Never let benchmarks run unboundedly. For a 60-second run, calculate required heap upfront using peak-load allocation rate.

Add an early-stop condition based on heap headroom or allocation budget when the harness permits. Controlled shutdown is cleaner than letting the process crash into OOME.

### 10.3. Isolate Each Collector in Its Own Process

Run each collector in a separate JVM process or fork. You cannot switch collectors inside a running JVM via system properties or application APIs.

When comparing Epsilon against G1/Parallel/ZGC:

- Keep JDK vendor/version identical.
- Keep CPU, container quota, and inputs identical.
- Define the same throughput target or fixed amount of work.
- Specify heap max and memory budget clearly.
- Use multiple forks/iterations appropriately.
- Never compare an Epsilon run that died early with OOME against another collector completing the full workload and conclude Epsilon was faster.

### 10.4. Interpreting Results Against the Right Question

If the goal is measuring allocation throughput without reclamation, Epsilon provides a useful baseline. If the goal is measuring production latency, you need a real collector and runs long enough to capture GC behavior.

A faster Epsilon result reflects reclamation work removed from the measurement. It does not prove the application will enjoy better throughput or latency if deployed on Epsilon long-term.

## 11. Common Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| Epsilon does not allocate objects | The JVM allocates objects normally |
| Unreachable objects are freed immediately | Dead objects continue occupying heap until process exit |
| Epsilon has zero runtime cost | TLABs, allocation slow paths, page faults, JIT, and OS still incur costs |
| Zero GC pauses means zero latency spikes | I/O, scheduler, safepoints, and memory pressure can still cause delays |
| Increasing `-Xmx` is a long-term fix | It only delays heap exhaustion |
| Epsilon automatically switches to G1 when the heap fills | There is no automatic fallback collector |
| Heap histograms contain only reachable objects | Unreachable objects remain in heap because they were not reclaimed |
| Allocation rate equals live set | Allocation rate is bytes over time; live set is data retained at a point in time |
| Epsilon suits every low-latency service | Long-running services need heap lifecycle management; without reclamation they run out of heap |
| Epsilon benchmarks represent production GC | They remove reclamation cost and suit only clearly scoped measurement questions |

## 12. Epsilon Practical Workflow

1. **Verify runtime:** record JDK vendor, version, OS, CPU, and confirm the Epsilon flag is supported.
2. **Define the experiment question:** measuring allocation paths, memory pressure, heap exhaustion, or isolating GC overhead.
3. **Measure workload:** determine allocation rate over time, initial live data, and burst peaks.
4. **Budget the heap:** calculate cumulative allocation over duration, add safety margin and native-memory headroom.
5. **Bound the workload:** set iteration/duration caps and early-stop guards.
6. **Launch a separate process:** enable Epsilon, set appropriate `-Xms`/`-Xmx`, and turn on needed logging.
7. **Observe:** monitor heap info, RSS, allocation profiles, JFR, and cgroup memory.
8. **Stop safely:** stop before heap exhaustion or test OOME strictly in an isolated environment.
9. **Compare:** run other collectors in separate processes with equivalent workload and conditions.
10. **Interpret:** state clearly that reclamation was removed from the experiment and do not generalize to production without re-measuring.

## 13. Key Takeaways

Epsilon is a no-op collector: the JVM allocates objects normally, yet never reclaims dead objects. Cumulative allocation over time therefore becomes the core of heap budgeting. When the heap runs out, no GC cycle recovers space; the application throws `OutOfMemoryError` or the OS/container terminates the process if memory limits are exceeded first.

Use Epsilon for clearly framed benchmarks, short workloads with bounded allocations, memory-pressure tests, or runtime testing. Never use it as a default for long-running services or unbounded workloads. Zero GC pauses also does not mean zero latency, zero memory pressure, or zero allocation cost.

Confirm JDK Epsilon support, size the heap by allocation rate and duration, preserve native-memory headroom, bound the workload, and monitor with GC logging, `jcmd`, JFR, histograms/heap dumps, and OS/container metrics. When comparing collectors, run separate processes and explicitly note that Epsilon excludes reclamation from the measurement.
