# Moving Stack Processing to Concurrent Phases and Its Impact on Latency

## 1. Background: Why Does Stack Processing Affect GC Pauses?

A Garbage Collector (GC) must determine which objects are still referenced to keep them and which objects can be reclaimed. Direct references from running threads are part of the root set (GC roots). One of the places holding these references is the execution stack of each Java thread.

On the stack, each frame of a method call can hold references to objects, such as local variables or parameters. GC needs to identify these references so it does not reclaim objects that the program is still using.

Before Java 16, the Z Garbage Collector (ZGC) handled thread-stack scanning during safepoint phases. When the JVM enters a safepoint, Java threads must pause at a safe point so the VM can perform work requiring a consistent thread state. If an application has many threads or deep stacks, processing stack references can lengthen this pause.

JEP 376, introduced in Java 16, changes how ZGC processes thread stacks: moving most of this work out of safepoints into lazy, cooperative, concurrent, and incremental processing. As a result, ZGC's application pause times become less dependent on the amount of stack-scanning work.

This lesson focuses on the ZGC change in Java 16 and its significance for modern Java applications. This is an internal GC optimization; developers do not need to manage stack watermarks manually in application code.

Objectives:

- Understand why thread stacks are part of GC roots.
- Distinguish safepoints from concurrent phases.
- Explain the changes introduced by JEP 376.
- Understand the role of stack watermarks.
- Evaluate the impact on GC pauses and tail latency.
- Know how to enable ZGC, collect logs, and measure effectiveness.
- Distinguish Java 16 specifics from ZGC's status in modern JDKs.

## 2. What References Do Thread Stacks Contain?

Each Java thread has its own execution stack. When a thread calls a method, the JVM creates a stack frame for that call. Depending on execution state, the frame and related metadata allow the JVM to identify:

- Method parameters.
- Local variables.
- Information needed for bytecode execution.
- Control data such as return addresses.

Some local variables or parameters are references to objects on the heap. These references can keep an object alive even if no other fields point to it. For JIT-compiled code, some values may reside in registers rather than physical stack slots; the JVM uses appropriate frame/OopMap information to identify live references. Thus, when talking about stack processing, we refer to HotSpot processing references associated with a thread's execution stack, which does not mean every local variable always sits strictly in stack memory.

Example:

~~~java
public final class OrderService {
    public void process() {
        Order order = new Order("A-100");
        validate(order);
    }

    private void validate(Order order) {
        // While this method is active,
        // the order variable may hold a reference to the object.
        System.out.println(order.id());
    }
}
~~~

When `process()` calls `validate()`, the stack has frames corresponding to the active methods. GC must recognize the reference to `Order` held in the thread's execution state so it does not reclaim the object prematurely.

Points to distinguish:

- **Thread stack** is the thread's private execution area, holding stack frames and method-call information.
- **Java heap** is the region storing objects.
- **GC root** is a starting point for GC to trace references to live objects.
- **Stack processing** in this lesson refers to the JVM processing references on thread stacks for GC; it is not operations on `java.util.Stack` or application-built stack structures.

Stacks can become deep when an application has many method-call layers or recursion. Many threads and deep stacks increase the number of frames GC must process. This is why stack processing work can impact pauses if performed synchronously at a safepoint.

## 3. Safepoints and Stop-The-World

A safepoint is a coordinated JVM state where Java threads have paused at safe locations so the VM can perform operations requiring a consistent state. A GC operation may have Stop-The-World (STW) phases, meaning the application pauses while the VM executes that portion of work.

Not all GC activities are STW. ZGC performs much of its expensive work in concurrent phases, meaning GC threads work concurrently with Java application threads.

You can visualize this as:

~~~text
Before the change in Java 16:

Application threads:  run ---- PAUSE AT SAFEPOINT ---- run
ZGC:                             scan thread stacks

After JEP 376:

Application threads:  run -- short safepoint -- continuous execution
ZGC:                                  concurrent stack processing
~~~

The diagram only illustrates where stack processing work resides. ZGC still has short safepoints for necessary coordination phases; JEP 376 does not eliminate all safepoints or turn GC into an entirely pauseless operation.

### Pause Time and Latency

- **GC pause time** is the duration application threads are paused for an STW GC phase.
- **Request latency** is the time it takes for an application request to complete.
- **Tail latency** describes the tail of the latency distribution, typically tracked via percentiles such as p95, p99, and p99.9.

GC pauses can contribute to slow requests, especially when in-flight requests are paused or many concurrent requests wait. However, request latency is also affected by CPU scheduling, lock contention, I/O, networking, and other components.

Reducing pauses is one way to reduce a source of tail latency; it does not guarantee that every request becomes faster by the same proportion.

## 4. How ZGC Processed Stacks Before Java 16

Before JEP 376, ZGC scanned thread stacks during a safepoint phase. References from stacks were processed while Java threads were paused.

Conceptually:

1. ZGC requests the JVM to enter a safepoint.
2. Java threads pause at safe points.
3. GC processes the necessary references on thread stacks.
4. The JVM proceeds to subsequent GC phases.
5. Java threads resume execution after the safepoint ends.

This approach was simple in terms of synchronization because stacks do not change while threads are paused. However, the amount of work required at the safepoint could grow as the number of threads or frames to process increased.

For applications with many threads, deep stacks, or many references on stacks, root-processing time could become a significant component of pauses.

You should not infer that a larger heap makes stack pauses longer. These are two distinct quantities:

- Heap size and live set affect many other GC tasks.
- Thread count, stack depth, and number of frames to process affect stack-processing work.
- JEP 376 aims to remove thread-stack processing from ZGC safepoints, reducing the impact of stack root sets on pauses.

## 5. What Does JEP 376 Change?

JEP 376 is titled **ZGC: Concurrent Thread-Stack Processing** and was released in Java 16.

Main goals:

- Remove thread-stack processing from ZGC safepoints.
- Make stack processing lazy, cooperative, concurrent, and incremental.
- Remove other per-thread root processing work from ZGC safepoints.
- Provide a mechanism for other HotSpot components to process stacks on demand.

Instead of forcing GC to scan entire stacks during an application pause, the JVM tracks which part of the stack has been processed and which part still needs processing next. Work is split up and executed while the application continues running, under safe synchronization rules.

Four characteristics:

| Characteristic | Meaning |
| --- | --- |
| Lazy | Processes stack portions only when needed, avoiding forced scanning all at once. |
| Cooperative | Java threads and VM components cooperate to maintain safely processable stack state. |
| Concurrent | Stack-processing work can run concurrently with the application. |
| Incremental | Stacks are processed piecewise rather than concentrating all work into a single safepoint. |

These characteristics work together. They allow ZGC to shift stack-processing workload out of pauses and spread it across time while the application is running.

## 6. What Is a Stack Watermark?

To process stacks concurrently while ensuring GC does not miss references, the JVM needs to know which part of a stack has been processed and which has not.

JEP 376 uses a stack watermark mechanism. A watermark can be understood as a marker tracking the boundary between processed frames and the portion of the stack still needing processing.

When GC or a HotSpot component needs to read references in a frame, the JVM ensures that frame has been processed according to the watermark state before the references are used for that purpose.

General concept:

~~~text
Thread stack

+-----------------------------+
| Active frame                |
+-----------------------------+
| Processed frame             |
+-----------------------------+
| Processed frame             |
+=============================+  <- Stack watermark
| Unprocessed frame           |
+-----------------------------+
| Unprocessed frame           |
+-----------------------------+
~~~

The diagram is conceptual; the watermark position and how frames are processed are managed by the JVM.

Stack watermarks help:

- Track per-thread stack processing progress.
- Enable piecewise processing.
- Coordinate stack access from GC threads and Java threads.
- Ensure stack walkers do not read references in frames not yet processed as required by the mechanism.

This is a HotSpot implementation detail. Java applications do not need to call APIs or set watermarks themselves.

## 7. How Do Lazy and Incremental Processing Happen?

With the old approach, GC scanned stacks during a single pause. With the new approach, the JVM can initiate processing after a brief coordination phase, then continue processing frames while the application runs.

Conceptually:

1. GC transitions phases and marks stack state as needing processing.
2. When a Java thread resumes running, the JVM detects that the processing state has changed.
3. The JVM performs the necessary initial processing to ensure active frames are safe.
4. Remaining frames can be processed gradually as the thread runs or when GC/HotSpot needs to read deeper.
5. The stack watermark is updated to record progress.

This approach avoids concentrating all stack processing into one long pause. The work is spread across more points in time.

### Why Is Initial Processing Needed?

Right after a thread leaves a safepoint, active frames can change as methods are called or return. The JVM must ensure a top region of the stack is always in a safe state before allowing subsequent operations.

The watermark mechanism and checks tied to method calls/returns help maintain this invariant. Implementation details may vary across the interpreter, compiled code, and CPU architectures; that is the JVM's job, not logic the application must implement.

## 8. Cooperative and Concurrent Processing

Stacks belong to individual threads, so concurrent processing requires coordination between the thread owning the stack and VM threads needing to read the stack.

JEP 376 provides a mechanism for GC and HotSpot components to access stacks safely. Stack-reading operations must ensure frames are in the appropriate processed state; the JVM uses internal synchronization and per-thread coordination mechanisms to prevent race conditions.

The division of responsibilities can be understood as:

- Java threads continue executing the program.
- GC threads process necessary stack portions during concurrent phases.
- The JVM maintains watermarks to track which portions of the stack are ready.
- When a component needs to read a frame, the JVM ensures the frame is processed before using its references.

Concurrent does not mean GC reads a stack arbitrarily while the thread mutates it. Coordination and HotSpot's synchronization rules are prerequisites for the mechanism to work correctly.

## 9. Impact on GC Pauses

The direct benefit of JEP 376 is removing thread-stack scanning work from ZGC safepoints. Therefore:

- Pauses no longer bear the full duration of scanning stacks.
- ZGC pauses depend less on the number of frames and root references on thread stacks.
- Applications with many threads or deep stacks can eliminate a source of long pauses.
- Pause times become more consistent for workloads with large stack root sets.

JEP 376 does not make every GC phase concurrent. ZGC still needs short synchronization points to start/finish certain phases and ensure consistent state.

Nor does it guarantee pauses are always 0 or every pause is below a fixed number. Actual pauses depend on the JDK, hardware, workload, other VM operations, and system configuration.

## 10. Impact on Application Latency

For latency-sensitive applications, shorter pauses can reduce the time requests are interrupted. The benefit can be clearly seen in tail latency, especially when previous pauses overlapped with high load or critical in-flight requests.

Example of an API service with many concurrent requests:

~~~text
Before:
Request A: ===== processing ===== [long GC pause] ===== complete
Request B: === processing ===     [long GC pause] ===== complete
Request C: ======== processing ===[long GC pause] == complete

After:
Request A: ===== processing ===== [short pause] === complete
Request B: === processing ===     [short pause] == complete
Request C: ======== processing ===[short pause] == complete
ZGC:                              concurrent stack processing
~~~

The diagram only illustrates pause impact; it is not a fixed JVM execution schedule.

Applications that may be interested:

- API servers with p99 or p99.9 latency requirements.
- Trading or transactional systems with many concurrently active threads.
- Applications maintaining many threads with deep stacks.
- Services with large live workloads requiring short GC pauses.

However, reducing GC pauses does not mean throughput will definitely increase. Work shifted to concurrent phases still consumes CPU. If CPU is already saturated, concurrent work can compete for resources with application threads and increase latency elsewhere.

## 11. Trade-off: Shorter Pauses Still Require Concurrent Resources

When moving stack processing out of safepoints, the JVM distributes the work across the time the application runs. Therefore, both pauses and concurrent costs must be evaluated.

Factors to monitor:

- CPU used by GC threads.
- Remaining CPU available for application threads.
- Application allocation rate.
- Live set and heap capacity.
- Thread count and stack depth.
- Duration of concurrent phases.
- Request throughput and latency percentiles.

If the application creates objects faster than GC can process them, or CPU is insufficient to run both the application and GC concurrently, ZGC may face reclamation time pressure. Reducing pauses via concurrent processing does not eliminate the need to provide enough CPU and heap headroom.

Do not increase GC thread counts or change heap size based solely on a single observation. First collect logs, identify the bottleneck, and re-measure with a representative workload.

## 12. Enabling ZGC for Testing on Java 16

In Java 16, ZGC is already a production collector. It can be enabled with:

~~~bash
java -XX:+UseZGC -jar app.jar
~~~

To collect GC and safepoint logs:

~~~bash
java \
    -XX:+UseZGC \
    -Xlog:gc*,safepoint \
    -jar app.jar
~~~

These logs help observe:

- When GC phases occur.
- Which phases are pauses and which are concurrent.
- Pause durations.
- Safepoints occurring outside GC.
- Frequency and duration of GC cycles.

No separate JVM flag is needed to enable JEP 376. It is an implementation change of ZGC in Java 16, active whenever ZGC is enabled on that version.

### Note When Applying on Modern JDKs

ZGC continued evolving after Java 16. Generational ZGC was introduced in JDK 21; it became the default in JDK 23, and starting in JDK 24 only Generational ZGC remains, with the option to switch back to non-generational removed.

On modern JDKs, use:

~~~bash
java -XX:+UseZGC -jar app.jar
~~~

Do not copy flags that switch to non-generational mode from old JDK documentation into new configurations. The concurrent thread-stack processing mechanism from Java 16 remains part of ZGC's evolution; generational changes are another step forward.

## 13. Reading GC Logs and Safepoint Logs

Unified logging can be enabled with:

~~~bash
java \
    -XX:+UseZGC \
    -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
    -jar app.jar
~~~

When analyzing:

1. Find the start/end lines of GC phases.
2. Identify phases whose prefixes or text indicate a pause.
3. Record the duration of each pause.
4. Cross-reference pause timestamps with safepoint logs.
5. Compare pause times against concurrent phases.
6. Determine whether there are long safepoints unrelated to GC.

Log line names and verbosity may differ across JDKs. You should not grep for a single fixed string from one JDK release and assume every release outputs the exact same format.

For example, logs can help distinguish time GC spends running concurrently from time application threads are paused. This is an important distinction when analyzing latency.

## 14. Measuring Impact with Real Workloads

To know whether this change improves a system, measure the application under a production-like workload.

Metrics to collect:

| Metric | Question to Answer |
| --- | --- |
| GC pause p50/p95/p99/max | How do typical pauses and worst-case pauses change? |
| Request latency p50/p95/p99/p99.9 | Do users observe lower tail latency? |
| Throughput | Does the number of requests or units of work completed per second change? |
| GC CPU time | How much additional CPU does concurrent work consume? |
| Application CPU | Is remaining CPU sufficient for the application? |
| Allocation rate | How fast does the application create objects? |
| Heap occupancy/live set | Does the heap have enough headroom for GC to process concurrently? |
| Safepoint duration | Are other pauses besides stack processing dominating? |

### Benchmark Procedure

1. Choose a workload with representative request rate, concurrency, and data.
2. Record JDK vendor/version, collector, heap, CPU, and machine configuration.
3. Warm up the application before taking measurements.
4. Run long enough to observe multiple GC cycles.
5. Record GC logs, safepoint logs, and request latency histograms.
6. Repeat multiple times under equivalent conditions.
7. Compare percentiles and CPU usage, not just averages.
8. Check both throughput and latency to identify trade-offs.

If comparing Java 15 and Java 16 to observe the change from JEP 376, keep workload and hardware equivalent. However, a new JDK release can contain many other changes; do not attribute all performance differences solely to JEP 376 without isolating that factor.

## 15. Using JFR to Supplement Data

Java Flight Recorder (JFR) can collect data about GC, safepoints, threads, and JVM activity over a time interval.

You can start a recording using `jcmd`:

~~~bash
jcmd <pid> JFR.start name=gc-latency settings=profile duration=5m filename=gc-latency.jfr
~~~

Replace `<pid>` with the process ID of the JVM to monitor.

After the recording completes, open the JFR file with Java Mission Control or a suitable JFR analysis tool. Correlate:

- GC phases and pauses.
- Safepoint events.
- CPU load and thread activity.
- Allocation and heap behavior.
- Intervals where request latency increases.

JFR provides an additional view of JVM activity; it does not replace application latency metrics. Combine GC logs, JFR, and histograms from the request system to understand actual impact.

## 16. Distinguishing This Change from Other GCs

JEP 376 is a change in ZGC. Do not apply this conclusion to every garbage collector.

| Collector | General Characteristics | Scope of JEP 376 |
| --- | --- | --- |
| ZGC | Low-latency collector performing much GC work concurrently. | JEP 376 changes how ZGC processes thread stacks. |
| G1 | Mostly concurrent, with STW collection phases. | Not the stack watermark mechanism of JEP 376. |
| Parallel GC | Throughput-oriented, much GC work performed during STW. | ZGC change does not apply. |
| Serial GC | Single-threaded collector suited for small workloads or constrained environments. | ZGC change does not apply. |

Choose a collector based on latency, throughput, footprint, heap, and workload requirements. Do not switch to ZGC solely because one ZGC feature reduces pauses; measure on your actual application.

## 17. Limitations to Remember

- JEP 376 does not eliminate all JVM safepoints.
- It does not make every GC phase concurrent.
- Stack watermarks are not an application-facing API.
- ZGC still consumes CPU for concurrent work.
- Request latency also depends on locks, I/O, scheduling, networking, and application code.
- Benchmark results depend on workload, thread count, stack depth, CPU, and heap.
- ZGC is not necessarily the best choice for every application.
- On modern JDKs, consult version-accurate documentation because ZGC gained Generational ZGC and many other changes after Java 16.

## 18. Common Mistakes and How to Avoid Them

1. **Thinking stack means `java.util.Stack`:** JEP 376 refers to Java thread execution stacks and frames holding object references.
2. **Assuming stack processing is heap scanning:** stack processing finds GC roots on thread stacks; scanning the object graph on the heap is separate work.
3. **Saying ZGC has no more safepoints:** JEP 376 moves stack processing out of safepoints, not all safepoints entirely.
4. **Assuming pauses are 0:** ZGC still has synchronization points and other STW work.
5. **Equating GC pause with request latency:** pauses are one factor that can slow requests; measure application latency too.
6. **Looking only at average pauses:** track p95, p99, p99.9, and max to understand tail latency.
7. **Ignoring concurrent GC CPU:** concurrent work can compete for CPU with the application.
8. **Assuming JEP 376 applies to G1 or Parallel GC:** this is a ZGC change.
9. **Using legacy ZGC flags on modern JDKs:** starting in JDK 24, ZGC is generational-only and legacy mode-switching flags were removed.
10. **Increasing GC threads immediately when seeing pauses:** collect data and identify the bottleneck before tuning.
11. **Comparing two JDKs with different workloads:** keep concurrency, allocation rate, heap, and hardware equivalent.
12. **Concluding from a single benchmark run:** repeat runs and check latency distribution stability.

## 19. Practice Exercises

1. Explain why thread stacks contain GC roots.
2. Draw a diagram of a stack frame holding a reference to an object on the heap.
3. Describe how ZGC processed thread stacks before Java 16.
4. Present the four characteristics—lazy, cooperative, concurrent, and incremental—in JEP 376.
5. Explain the role of stack watermarks.
6. Distinguish safepoint, Stop-The-World, and concurrent phase.
7. Run a Java 16 application with `-XX:+UseZGC`.
8. Enable `-Xlog:gc*,safepoint` and identify pause/concurrent phases.
9. Measure p50/p95/p99/max pause times under a workload with many threads.
10. Measure p99 and p99.9 request latency before/after changing JDKs.
11. Collect JFR and correlate GC phases with safepoints.
12. Analyze a CPU-bound workload to see how concurrent GC affects throughput.
13. Explain why a reduction in pause times does not guarantee request latency drops by the same proportion.
14. State the differences between ZGC in Java 16 and Generational ZGC in modern JDKs.
15. Write a benchmark report including JDK version, GC, heap, thread count, allocation rate, GC pauses, CPU, and request latency.

## Summary

JEP 376 introduced concurrent thread-stack processing into ZGC starting in Java 16. Thread stacks contain references that can keep heap objects alive, so GC must process them as part of the root set. Before this change, ZGC scanned thread stacks at safepoints; after the change, HotSpot uses a lazy, cooperative, concurrent, and incremental mechanism along with stack watermarks to safely process stacks while the application continues running. This removes part of the work from GC pauses and reduces pause dependence on thread-stack root sets. ZGC still has safepoints and still consumes CPU for concurrent work. Evaluate effectiveness using GC/safepoint logs, JFR, throughput, and request latency percentiles on real workloads. Stack-processing knowledge still applies to modern ZGC; starting in JDK 24, ZGC is generational and no longer has an option to revert to non-generational mode.

**Official References:**

- [JEP 376 – ZGC: Concurrent Thread-Stack Processing](https://openjdk.org/jeps/376)
- [JEP 377 – ZGC: Production Ready](https://openjdk.org/jeps/377)
- [JEP 439 – Generational ZGC](https://openjdk.org/jeps/439)
- [JEP 474 – ZGC: Generational Mode by Default](https://openjdk.org/jeps/474)
- [JEP 490 – ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490)
- [Oracle Java 26 – The Z Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/z-garbage-collector.html)
- [Oracle Java 16 – The java Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/java.html)
- [Oracle presentation – Concurrent Thread-Stack Processing in ZGC](https://cr.openjdk.org/~pliden/slides/ZGC-Joker-2021.pdf)
