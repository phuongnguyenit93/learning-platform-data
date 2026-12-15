# Improved ZGC Concurrent Thread-Stack Processing in Java 16

Java 16 introduced an important change to the Z Garbage Collector (ZGC): processing Java thread stacks was moved out of most safepoint work into concurrent phases. Before this change, ZGC had to pause the application to scan thread stacks; pause times could therefore grow with the number of threads and the number of frames to inspect. Starting in Java 16, ZGC uses a **stack watermark** mechanism to process stacks lazily, cooperatively, concurrently, and incrementally.

This improvement remains a foundational part of modern ZGC. Applications do not need code changes or a separate flag for thread-stack processing; when ZGC is selected, the JVM applies this mechanism automatically. This lesson explains why thread stacks are GC roots, how stack watermarks work, the impact on pause times, and how to evaluate ZGC on real workloads.

## 1. ZGC and the Goal of Reducing Latency

ZGC is a garbage collector aimed at applications that require low response times. The collector performs most of its heavy work concurrently with the application, thereby reducing the time Java threads must pause for GC to finish a phase.

ZGC is suitable to evaluate in systems such as:

- APIs or services that need to keep p99 and p99.9 latency low.
- Applications with large heaps and large live datasets.
- Services handling many concurrent requests.
- Systems with many active threads that need to avoid long pauses.
- Applications with clearer latency targets than maximum throughput targets.

Not every Java application needs ZGC. If the default collector's pauses already meet your SLA and throughput is the primary priority, measure before switching collectors. ZGC uses CPU resources for concurrent work, so latency benefits must be weighed against throughput and memory costs.

## 2. Why Must GC Scan Thread Stacks?

GC needs to determine which objects are still reachable to retain them and which objects are no longer referenced to reclaim them. Direct or indirect references from which GC must begin tracing are called **GC roots**.

Thread stacks are an important source of GC roots. Each Java thread's stack contains frames of active methods. A frame can hold references to objects through:

- Live local variables.
- Method parameters.
- Temporary values held in the frame.
- References stored in stack areas managed by the JVM.

Example:

~~~java
public final class OrderService {
    public void process() {
        Order order = loadOrder();
        validate(order);
        persist(order);
    }

    private Order loadOrder() {
        return new Order();
    }

    private void validate(Order order) {
        // Validate data.
    }

    private void persist(Order order) {
        // Persist data.
    }
}
~~~

When a thread is executing inside **process()**, active frames may hold a reference to the `Order` object. GC must identify these live references so it does not mistakenly reclaim objects the application still needs.

If the JVM does not handle stack roots properly, objects in use could be misidentified as garbage. Therefore, scanning stacks is a necessary part of identifying live objects.

## 3. Safepoints and Stack-Scanning Costs Before Java 16

A safepoint is a state in which the JVM can pause Java threads at safe points to perform certain runtime management operations. In some GC phases, the JVM needs to bring threads to a safepoint before processing internal data.

Before the Java 16 improvement, ZGC performed thread-stack processing during safepoints of certain GC phases. Scan duration depended on the amount of stack to process. The more threads an application had or the deeper the stacks, the larger this work could become.

High-level flow before Java 16:

~~~text
GC requests safepoint
        |
        v
Java threads pause
        |
        v
ZGC scans thread stacks
        |
        v
Finish processing stack roots
        |
        v
Java threads resume execution
~~~

Even though ZGC already performed much of its work concurrently, stack scanning at safepoints still created a pause component tied to the threads' root set.

This issue was especially noticeable for services with many threads. A large heap is not the only factor affecting pauses; the number of roots to process can also impact application pause times.

## 4. What Does Java 16 Change?

JEP 376 introduces **Concurrent Thread-Stack Processing** into ZGC. The goal is to move thread-stack processing out of safepoints while allowing this work to proceed in a way that is:

- **Lazy:** deeper parts of the stack are processed only when actually needed.
- **Cooperative:** application threads and GC cooperate to ensure frames are processed before use.
- **Concurrent:** processing occurs while the application continues running.
- **Incremental:** work is broken into small pieces instead of scanning the entire stack in a single pause.

This change eliminates thread-stack scanning from ZGC's safepoint pause time. Per-thread roots can also be processed during concurrent phases.

High-level flow from Java 16 onward:

~~~text
GC starts a short checkpoint
        |
        v
JVM marks stack state as needing processing
        |
        v
Java threads resume execution
        |
        +-------------------------------+
        |                               |
        v                               v
Thread uses or unwinds frame        GC processes remaining frames
        |                               |
        +---------------+---------------+
                        |
                        v
           Stack is processed on demand
~~~

The stack processing work does not disappear. The JVM changes when and how the work is distributed so that bulk scanning no longer sits inside safepoints as before.

## 5. How Do Stack Watermarks Work?

To defer scanning the entire stack while remaining safe, ZGC uses a **stack watermark** mechanism.

You can picture a stack watermark as a boundary on the stack distinguishing:

- Frames that have been processed and can be used safely.
- Frames that have not yet been fully processed and must be processed before entering execution or being read by a stack walker.

When a GC checkpoint occurs, the JVM updates the stack's processing state. A small portion at the top of the stack is processed initially so the thread can continue. Deeper frames are processed as needed.

Illustration:

~~~text
Top of stack
+---------------------------+
| Frame A: processed        |
+---------------------------+
| Frame B: processed        |
+---------------------------+
| ---- Stack watermark ---- |
+---------------------------+
| Frame C: pending          |
+---------------------------+
| Frame D: pending          |
+---------------------------+
| Frame E: pending          |
+---------------------------+
Bottom of stack
~~~

A watermark is not a memory region holding objects. It is management state allowing the JVM to know which frames have been processed in the current GC phase.

### When a Thread Prepares to Return to a Deeper Frame

When a method finishes, the thread may prepare to return to the caller frame. If the frame about to re-enter execution still lies below the watermark, the JVM must process that frame before continuing.

A barrier mechanism on the return/unwind path checks the watermark state. If the frame is not yet safe, the JVM performs the required processing before allowing the thread to proceed.

### When a Stack Walker Needs to Read the Stack

Some JVM components need to traverse the stack, such as runtime tools or stack-trace capture mechanisms. If a stack walker wants to access an unprocessed frame, the JVM must ensure that frame is processed before references inside the frame are read.

As a result, lazy processing does not alter GC safety rules. The JVM defers the work while still processing frames before they need to be observed or executed.

## 6. Why Does Lazy Processing Reduce Pauses?

If every frame across all threads is scanned at a safepoint, the pause must wait for that work to complete. With the new approach, the JVM only needs to perform minimal initialization at the checkpoint; the rest is distributed to concurrent phases.

This brings two main changes:

1. Pauses no longer have to wait for scanning entire thread stacks.
2. Pause times no longer grow with root-set size merely because stack scanning sits inside safepoints.

Comparison:

| Before Java 16 | From Java 16 Onward |
| --- | --- |
| Thread stacks scanned in safepoints | Thread-stack processing moved to concurrent phases |
| Pauses affected by amount of stack to scan | Pause portion related to stack scanning removed |
| Large-batch stack processing at checkpoints | Lazy and incremental processing |
| Threads wait for stack scanning to finish at safepoint | Threads resume; barriers ensure frames are processed when needed |

This improvement is especially useful for workloads with many threads or deep stacks. For applications with only a few threads and short stacks, the practical improvement may be smaller.

## 7. Concurrent Processing Does Not Mean Free

When moving work out of safepoints, the JVM still must use CPU to process stacks. The work is distributed while the application is running.

This means:

- GC and the application can compete for CPU.
- If CPU is already saturated, concurrent work can affect application thread throughput or latency.
- If the allocation rate is too high, ZGC needs enough heap headroom to collect while the application continues allocating.
- Workloads with a large live set need a heap large enough to hold live data plus new allocations while GC runs.

Concurrent processing reduces pause times, but it does not make total GC work disappear.

## 8. How to Enable ZGC in Java 16

Concurrent thread-stack processing is part of the ZGC implementation starting in Java 16. There is no separate option to enable or disable JEP 376.

On Java 16, you can enable ZGC with:

~~~bash
java -XX:+UseZGC -jar application.jar
~~~

Example enabling ZGC and logging GC along with safepoints:

~~~bash
java -XX:+UseZGC \
  -Xms2g \
  -Xmx4g \
  -Xlog:gc*,safepoint=info \
  -jar application.jar
~~~

In this example:

- **-XX:+UseZGC** selects ZGC.
- **-Xms2g** sets the initial heap size.
- **-Xmx4g** sets the maximum heap size.
- **-Xlog:gc*,safepoint=info** logs GC and safepoint information for analysis.

The heap values are only examples. Choose them according to live set, allocation rate, memory limits, and workload characteristics.

## 9. Configuring ZGC on Modern JDKs

The concurrent thread-stack processing mechanism is retained in modern ZGC. When using newer JDKs, still select ZGC with:

~~~bash
java -XX:+UseZGC -jar application.jar
~~~

There is a historical difference to be aware of: ZGC in Java 16 did not yet have a generational mode. Starting in JDK 24, ZGC only has generational mode. When using modern JDKs, follow the documentation for that exact runtime version; do not carry historical Java 16 configurations over to newer JDKs.

The key takeaway of this lesson remains unchanged: stack watermarks and concurrent thread-stack processing are part of ZGC, not a separate GC mode to enable.

## 10. Sizing Heap with Enough Headroom for Concurrent GC

ZGC performs work concurrently with the application, so the heap must have enough room for:

- The current live set.
- New objects allocated while GC is running.
- Allocation rate spikes during peak hours.
- Space needed for GC to complete a collection cycle.

If the heap is too small relative to the live set and allocation rate, the application may have to wait for GC to free enough memory to continue allocating. This is a sizing and allocation-handling issue, not a bug specific to thread-stack processing.

Approach:

1. Measure the live set after the application stabilizes.
2. Measure the allocation rate under normal and peak load.
3. Set max heap large enough to hold the live set plus headroom.
4. Run a representative workload and monitor GC cycles, pauses, and CPU.
5. Adjust the heap once you have measurements.

Oracle recommends sizing max heap large enough for the live set plus headroom so allocations can continue being served while GC runs. More headroom generally makes it easier for ZGC to keep up with allocations, though it must still be balanced against machine memory limits.

## 11. CPU and Concurrent GC Thread Count

ZGC can automatically select the number of concurrent GC threads based on the environment and workload. The **-XX:ConcGCThreads** option adjusts the number of GC threads running concurrently.

Do not set an arbitrary thread count up front:

- Too many GC threads can take CPU away from the application.
- Too few GC threads can prevent GC from keeping up with the allocation rate.
- CPU quotas in containers can make behavior differ from physical machines with the same core count.
- Application load varies over time, so benchmark results must reflect peak hours as well.

Start with the JVM's automatic configuration. Only tune the concurrent GC thread count when logs and benchmarks show that CPU or collection speed is the bottleneck.

## 12. Observing Pauses and Safepoints

You can enable unified logging to record GC and safepoints:

~~~bash
java -XX:+UseZGC \
  -Xlog:gc*,safepoint=info \
  -jar application.jar
~~~

When reading logs, focus on:

- Duration of ZGC pauses.
- Safepoint times.
- Duration of concurrent phases.
- Frequency and interval between GC cycles.
- Signs that the application had to wait for allocation because GC had not reclaimed memory in time.
- CPU used by the process inside and outside GC cycles.

Do not look only at total GC time. For latency-sensitive applications, observe pause durations, request latency distribution, and throughput together.

You can inspect running JVM flags with:

~~~bash
jcmd <pid> VM.flags
~~~

And inspect heap information:

~~~bash
jcmd <pid> GC.heap_info
~~~

Diagnostic commands may vary across JVM vendors and versions. Check the supported list on the running runtime if additional data is needed.

## 13. Evaluating Impact with Real Workloads

To know whether concurrent thread-stack processing benefits your application, measure on a representative workload.

A benchmark procedure can include:

1. Choosing a scenario with thread counts close to production.
2. Using the same data, allocation patterns, and request mix.
3. Running long enough for the JVM to warm up and the workload to stabilize.
4. Recording GC logs and safepoint logs.
5. Collecting p50, p95, p99, and p99.9 latency.
6. Recording throughput, CPU utilization, and heap occupancy.
7. Repeating multiple times to avoid drawing conclusions from a single run.
8. Comparing results against real SLAs.

If the system has many threads, you can test pause trends as thread counts increase in a test environment. There is no need to spawn huge numbers of threads in production just to exercise this feature.

When comparing JDK versions, keep heap configuration, hardware, container quotas, data, and workload as identical as possible. A newer JDK may contain many changes besides JEP 376, so do not attribute the entire performance difference to one improvement.

## 14. Limitations to Understand Correctly

Concurrent thread-stack processing addresses one pause component of ZGC. It does not guarantee that every operation in the JVM never pauses threads.

Other pauses can still exist due to checkpoints or other runtime work. Beyond GC, application latency also depends on:

- Scheduler behavior and CPU contention.
- Lock contention and synchronization.
- I/O, network, and database latency.
- JIT compilation and class loading.
- Stop-the-world work from other JVM components.
- Pauses from the operating system or virtualization environment.

Modern ZGC documentation describes pause times under one millisecond under suitable conditions, but this is not a guarantee that end-to-end p99.9 request latency is always under one millisecond. Measure end-to-end latency in your deployment environment.

## 15. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| ZGC no longer has safepoints | ZGC still has safepoints; this improvement moves thread-stack processing out of the pause portion |
| Thread stacks no longer need scanning | Stacks still contain GC roots and still must be processed |
| Concurrent means zero CPU cost | Work still requires CPU; it is just distributed concurrently |
| JEP 376 can be enabled separately via a flag | It is built-in ZGC behavior starting in Java 16 |
| Only heap size determines pauses | Root processing, thread stacks, and other runtime work also matter |
| ZGC guarantees all request latency under 1 ms | Documentation describes GC pauses; application latency has many other components |
| Increasing GC threads always improves latency | Too many GC threads can compete with the application for CPU |
| JDK 16 and modern JDKs share the same ZGC generational model | ZGC switched to generational-only starting in JDK 24 |

## 16. When Should You Evaluate ZGC?

ZGC is worth benchmarking when an application has strict latency targets and GC pauses are visibly affecting tail latency.

Signs worth investigating:

- GC pauses appear during the slowest requests.
- The application has many concurrently active threads.
- Workloads have deep stacks or many active frames.
- Large heap and high live set.
- G1 or the current collector misses latency goals even after reasonable tuning.

If throughput is the top priority and current pauses already meet requirements, ZGC may not be the better choice. Decisions should be based on benchmarks with identical workloads and resource limits.

## 17. Operational Checklist

- [ ] Determined whether GC pauses impact p99/p99.9 latency.
- [ ] Confirmed ZGC is supported on the runtime and deployment platform.
- [ ] Selected ZGC with **-XX:+UseZGC** when needed.
- [ ] Heap is large enough for the live set plus headroom for allocations while GC runs.
- [ ] Enabled GC and safepoint logs in test environments.
- [ ] Monitored CPU and throughput while GC runs concurrently.
- [ ] Benchmarked with thread counts close to production.
- [ ] Checked plugins, native code, and frameworks that affect stack walking if used by the application.
- [ ] Evaluated on the exact JDK version planned for deployment.
- [ ] Checked end-to-end latency rather than relying solely on GC pauses.

## 18. Conclusion

Java 16 improved ZGC by moving thread-stack processing out of safepoints. The stack watermark mechanism marks processed and pending frames, allowing the JVM to process deeper parts of the stack lazily, cooperatively, concurrently, and incrementally. As a result, the pause component from scanning thread stacks no longer scales with root-set size as before.

This improvement remains relevant in modern ZGC and requires no separate configuration. To take proper advantage of it, choose ZGC when workloads need low latency, provide sufficient heap headroom, monitor CPU, and measure actual pauses alongside application latency. Concurrent processing reduces application pause times, but GC work still consumes resources and other parts of the system can still affect response times.

## References

- [JEP 376: ZGC: Concurrent Thread-Stack Processing](https://openjdk.org/jeps/376)
- [The Z Garbage Collector — Java SE 16](https://docs.oracle.com/en/java/javase/16/gctuning/z-garbage-collector.html)
- [Significant Changes in JDK 16 Release — Oracle Migration Guide](https://docs.oracle.com/en/java/javase/16/migrate/significant-changes-jdk-release.html)
- [Concurrent Thread-stack Processing in the Z Garbage Collector — Inside Java](https://inside.java/2022/05/31/zgc-concurrent-thread-stack-processing/)
- [ZGC Concurrent Thread-Stack Processing — OpenJDK/Oracle technical presentation](https://cr.openjdk.org/~pliden/slides/ZGC-Joker-2021.pdf)
- [The Z Garbage Collector — Java SE 24](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html)
- [Available Collectors — Java SE 26](https://docs.oracle.com/en/java/javase/26/gctuning/available-collectors.html)
- [Significant Changes in JDK 24 Release — Oracle Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html)
