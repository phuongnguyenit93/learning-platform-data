# GC Roots, Thread Stacks, and Sources of Stop-the-World Work

A Garbage Collector (GC) determines which objects are still reachable from starting points the JVM treats as GC roots, then reclaims objects that are no longer reachable according to the collector's algorithm. When a phase requires a consistent state of the heap and references, the JVM may pause Java threads at a safepoint to perform stop-the-world (STW) work.

Thread stacks are an important source of GC roots: live references in local variables of active frames can keep objects on the heap from being reclaimed. However, GC does not treat every memory slot in a stack as a root; the JVM uses liveness information and stack maps maintained by the compiler/runtime to determine which locations actually hold references. Pause latency also depends on how quickly threads reach a safepoint and how much work the collector must perform during the pause.

## 1. What Is a GC Root?

A GC root is a starting reference for tracing the object graph. If an object can be reached from a root by following valid references, it is considered reachable and cannot be reclaimed in that collection.

Common root sources in the JVM include:

- **Java thread stacks:** live references in local variables and operand/frame state of active methods.
- **CPU registers and compiled frames:** the JIT may keep references in registers; metadata/stack maps help the JVM locate references at a safepoint.
- **Static fields:** static references of loaded classes can keep objects alive.
- **JNI references:** global JNI references and currently active JNI handles can keep objects alive; local JNI references persist for the appropriate JNI scope.
- **JVM internal roots:** references held by the runtime, class loader data, system structures, code cache, or synchronization structures depending on the implementation.

The exact list and how roots are scanned vary by JVM, collector, and version. You should not treat an internal HotSpot category list as a uniform contract across all JVMs.

## 2. The Object Graph and Reachability Marking

Imagine a root pointing to object A; A points to B and C; B points to D. Then A, B, C, and D are all reachable from the root:

```mermaid
flowchart TD
    R["GC root<br/>thread / static / JNI"] --> A["Object A"]
    A --> B["Object B"]
    A --> C["Object C"]
    B --> D["Object D"]
    X["Object X"] -. "no path from root" .-> Y["Object Y"]
    style X fill:#f4cccc,stroke:#a61c00,color:#222
    style Y fill:#f4cccc,stroke:#a61c00,color:#222
```

Objects X and Y in the diagram have no path from a root and can therefore be reclaimed if no other root keeps them alive. Merely having two objects reference each other does not keep them alive forever; if the entire cluster is unreachable from any root, GC can still reclaim the whole cluster.

GC roots are not all live objects. Roots are the starting points; GC continues tracing references from roots through the heap according to the collector's algorithm.

## 3. How Thread Stacks Keep Objects Alive

Each Java thread has its own stack containing frames of executing methods. A frame may hold local variables, an operand stack, and execution bookkeeping. If a local variable holds a live reference, the referenced object can be reachable from the thread stack.

Example:

```java
class StackRootExample {
    static void process() {
        byte[] payload = new byte[4 * 1024 * 1024];
        payload[0] = 42;

        // payload is still used in the current frame.
        consume(payload);
    }

    static void consume(byte[] data) {
        System.out.println(data[0]);
    }
}
```

While the `process` method is active and `payload` is still needed for execution, that reference can be treated by the JVM as a root in the corresponding frame/register. The byte array object therefore remains reachable.

After the method finishes or the reference is no longer live according to program liveness, the JVM may not need to keep the object alive just because an old stack slot still contains an address-like bit pattern. GC uses stack maps and runtime information to distinguish live references from data that is no longer a valid reference.

This also explains why you cannot conclude an object definitely stays alive until the end of a method merely by looking at the variable name in source code. The JIT may determine that a variable's lifetime ended before the method's closing brace, or keep the reference in a register instead of a stack slot.

## 4. Stack Maps and Safepoints

The JVM needs to know the exact locations of references in frames when performing GC operations that require consistent thread state. Compilers generate metadata such as stack maps / safepoint maps so the runtime can identify reference locations in interpreted and compiled frames.

When a global safepoint is needed:

1. The JVM requests Java threads to reach a safe state.
2. Threads running Java code typically check for safepoints at polling points inserted by the compiler/runtime.
3. Threads in native state or performing certain special operations are handled according to JVM rules.
4. Once the required threads have reached a safe state, the JVM executes the STW phase.
5. After that phase, threads resume running.

The time from when the JVM requests a safepoint until all required threads are ready is often called time to safepoint or safepoint synchronization time. This is a component that can add latency even before GC performs its main work.

Not every collector or every phase needs to stop all threads in the same way. Some collectors use concurrent phases, thread-local handshakes, or other synchronization mechanisms to reduce the scope of pauses. The model above describes the basic understanding of a global safepoint in HotSpot.

## 5. Why Do Thread Stacks Affect GC Cost?

GC needs to find live references in thread state. Root-processing cost can be affected by:

- The number of Java threads that must coordinate at a safepoint.
- The number of active frames and call-stack depth.
- The number of live references in frames/registers.
- The number of JNI handles and internal runtime roots to process.
- Thread states when the JVM requests a safepoint and the time threads take to reach an appropriate polling point.

Many threads do not automatically mean long pauses; a thread with a deep stack also does not necessarily slow down GC if very few references are live. What matters is the workload and actual state at collection time.

An application spawning thousands of threads can increase safepoint coordination and stack management costs even when the heap is not large. Appropriately sized thread pools often help control thread counts, though you should not reduce threads based solely on a single GC log; measure both application throughput and latency.

## 6. Stop-the-World Does Not Mean All GC Always Runs STW

STW describes pausing Java application threads during a phase. Many modern collectors split work into STW phases and concurrent phases:

| Collector | General Characteristics |
| --- | --- |
| Serial GC | Most collection work happens while application threads are paused; suitable for small workloads or simple environments. |
| Parallel GC | STW collection using multiple GC workers to increase throughput. |
| G1 GC | Has STW pauses such as young/mixed evacuation; concurrent marking performs part of the work while the application keeps running. |
| ZGC | Low-latency design, with most heavy work performed concurrently; still has short phases requiring synchronization/pausing threads. |
| Shenandoah | Focuses on concurrent evacuation and concurrent work; still has some short pauses for state synchronization. |

G1 is the default collector in many modern HotSpot server builds, though defaults can depend on vendor and configuration. ZGC and Shenandoah have also become production options in modern JDKs. Choose a collector based on latency SLO, throughput, footprint, and supported JDK version, not by a "pauseless" label.

No collector can guarantee that application threads are never paused. Concurrent means part of the work runs alongside the application, not that every phase is free of safepoints.

## 7. GC Work That Can Cause STW Pauses

Specific phases depend on the collector, but common groups of work include:

### Scanning and Processing GC Roots

The JVM identifies initial references from thread stacks, static fields, JNI handles, and runtime structures. Root scanning is the starting point for tracing the object graph. With a large heap but a small root set, root-scan cost can differ significantly from the cost of processing all objects.

### Initial Mark or Root Marking

Some collectors need an initial marking phase while the application is paused to record the starting set of objects or synchronize state before concurrent marking. G1 can piggyback initial mark onto a young collection pause.

### Remark or Completing Concurrent Marking

While concurrent marking runs, the application can still mutate references. The collector needs to process recorded mutations and complete marking in a synchronized phase; this phase can cause a pause. Phase names and algorithm details depend on the collector.

### Evacuation and Reference Updating

The collector moves live objects from source regions to destination regions to reclaim regions/space. With G1, young and mixed collections have STW evacuation pauses. Work can include copying objects, processing remembered sets, and updating references according to the collector's algorithm.

### Reference Processing and Class Unloading

Processing soft/weak/phantom references, cleaning up metadata, or unloading classes can participate in synchronized phases. The extent and timing of processing vary across collectors and configurations. If there are many references to process or many class loaders eligible for unloading, pauses can increase.

### Full GC

A Full GC in HotSpot is typically an expensive STW event that may include marking, compaction, and metadata processing. If Full GCs occur frequently, investigate causes such as allocation pressure, heap sizing, promotion failure, explicit GC, or memory limits.

## 8. Safepoint Pauses That Are Not GC Pauses

An easily overlooked point: the JVM can pause threads at a safepoint for a VM operation that is not garbage collection. For example, some administrative or runtime operations require consistent thread state to perform internal work.

Therefore, total application pause time can consist of:

- Synchronization time for threads to reach the safepoint.
- Time spent executing a GC pause.
- Time spent executing another VM operation at the safepoint.

If logs show a safepoint pause without a corresponding GC event, do not assume GC is slow. Read the safepoint tag, operation name, and JFR events to distinguish pause sources.

## 9. Reading GC Logs and Safepoint Logs with Unified Logging

Modern JDKs use Unified Logging. You can enable GC and safepoint logs when launching the JVM:

```text
-Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags
```

When more phase detail is needed in an investigation environment:

```text
-Xlog:gc+phases=debug,gc+heap=info,safepoint=info:file=gc.log:time,uptime,level,tags
```

Example running an application:

```powershell
java -Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags -jar app.jar
```

Tags and log verbosity can vary across JDK builds. Debug level produces more data, so enable it only when needed and evaluate log overhead/volume.

When reading logs, distinguish:

- **GC pause duration:** the time a collection phase pauses the application.
- **Safepoint time to reach:** the time the JVM waits for threads to reach a safe state.
- **Safepoint cleanup/VM operation:** synchronization or cleanup work associated with the safepoint.
- **Concurrent phase duration:** the time the collector works while application threads continue running; this is not pause duration.

Do not add all concurrent durations into total STW time. Conversely, do not look only at the GC pause line and ignore the time spent waiting for threads to reach a safepoint.

## 10. Using JFR to Correlate Pauses with Thread Activity

Java Flight Recorder (JFR) can record GC events, pause phases, and safepoint events. You can start a time-bounded recording using `jcmd`:

```powershell
jcmd <pid> JFR.start name=gc-latency settings=profile duration=60s filename=gc-latency.jfr
```

Once the recording finishes, open the file with JDK Mission Control (JMC) or a compatible JFR reader. Look for events related to:

- `jdk.GarbageCollection` and GC phase events.
- `jdk.GCPhasePause` along with sub-phases if present in that JDK version.
- `jdk.SafepointBegin` and safepoint synchronization events if recorded.
- Thread CPU load, thread park/block, allocation, and GC activity in the same time window.

Specific event names and data fields can change across JDK versions. Inspect the recording's event metadata rather than assuming every version has the exact same set of events.

JFR helps place GC pauses in workload context: which threads were active, when allocations spiked, and whether any safepoint operation coincided with a latency spike. It does not replace GC logs or heap analysis; combine multiple data sources.

## 11. Example of Interpreting a Latency Spike

Suppose a request experiences high latency right when GC occurs. Inspect at least three intervals:

| Time Interval | Question |
| --- | --- |
| Before pause | Did allocation rate increase? Are there many threads or deep call stacks? |
| Waiting for safepoint | Which threads took a long time to reach a safe state? |
| During pause | Is GC scanning roots, evacuating objects, processing references, or running a Full GC? |

For example, if safepoint wait time is long while the GC pause portion is short, tuning heap size may not solve the root cause. Investigate thread states, long-running Java/native transitions, or polling points in the workload.

Conversely, if safepoint time is short while evacuation pauses are long, inspect the number of live objects to move, remembered sets, allocation/promotion pressure, and collector configuration.

This is a triage approach to form hypotheses, not a rule for concluding from a single log line. Repeat observations across multiple events and correlate with request traces.

## 12. What Thread Dumps Help With—and What They Do Not

You can capture a thread dump with:

```powershell
jcmd <pid> Thread.print
```

Thread dumps are useful for inspecting:

- Thread counts and `RUNNABLE`, `WAITING`, `BLOCKED` states.
- Stack traces of threads at the moment of capture.
- Lock contention or threads performing long-running work.
- Thread pools with too many workers or stuck tasks.

A thread dump is not a complete list of GC roots and does not prove that a local variable is currently treated by GC as a live root. Exact liveness depends on stack maps and runtime state; investigating object retention requires heap dumps, class histograms, JFR, or appropriate heap analysis tools.

## 13. Reducing Pause Costs by Addressing the Root Cause

There is no single flag that fits every GC latency issue. Follow the evidence:

| Symptom | Investigation Direction |
| --- | --- |
| Long safepoint synchronization | Thread count, stack depth, threads in native state, or long-running activity before safepoint. |
| Root scan takes significant time | Thread count, live references, JNI handles, and collector root categories. |
| Long young evacuation pauses | Allocation rate, object survival, promotion pressure, heap sizing, and GC worker utilization. |
| Long remark pauses | Concurrent marking work, reference mutation, reference processing, and class unloading. |
| Repeated Full GCs | Heap pressure, promotion failure, explicit GC, humongous allocations, or heap limits. |
| Short GC pauses but requests still slow | Non-GC safepoints, lock contention, CPU scheduling, queueing, or I/O. |

Improvement directions may include:

- Bounding thread pools and avoiding unnecessary thread creation.
- Avoiding holding large objects in local variables longer than needed; watch long-running tasks retaining many objects via stacks.
- Properly managing the lifecycle of `ThreadLocal`, static caches, listeners, and class loaders to avoid retention.
- Tuning allocation and object lifetimes before increasing heap size or switching collectors.
- Choosing a collector based on SLO and workload, then benchmarking on the target JDK.
- Keeping GC/safepoint logs and JFR during reproduction to compare before/after.

Do not mechanically clear references by assigning `null`. The JIT may already determine variable lifetimes; setting `null` is not guaranteed to reduce pauses and can make code harder to read. Focus on real object retention and verify with profiling.

## 14. Key Takeaways

- A GC root is the starting point for tracing the object graph; objects not reachable from roots can be reclaimed.
- Thread stacks, registers, static fields, JNI handles, and JVM internal structures can contain roots.
- GC uses stack maps/liveness to identify live references; it does not treat every stack slot as a root.
- Safepoint synchronization time is distinct from GC pause duration.
- STW is a pause of application threads during a phase; it does not mean all work of every collector is STW.
- Root scanning, initial/remark, evacuation, reference processing, class unloading, and Full GC can contribute to pauses depending on the collector.
- There are non-GC safepoint operations; distinguish them using GC logs and safepoint logs.
- Use Unified Logging with `-Xlog:gc*,safepoint=info` and JFR to correlate pauses with workload behavior.
- Thread dumps show stacks/thread states, not a complete list of GC roots.
- Optimize based on measured phases and root causes, not a single isolated pause number.

When analyzing GC latency, separate the question "which objects are being kept alive?" from "what work did the JVM have to stop threads to perform?". GC roots and stack maps explain reachability; safepoint/GC logs explain whether pauses come from waiting for threads, root scanning, or a particular collection phase. Combining both perspectives leads to the actual root cause.

## References

- [Garbage Collection Tuning Guide – Java SE 16](https://docs.oracle.com/en/java/javase/16/gctuning/)
- [HotSpot Virtual Machine Garbage Collection Tuning Guide – Java SE 26](https://docs.oracle.com/en/java/javase/26/gctuning/)
- [Unified Logging – Java SE 16 Tools Reference](https://docs.oracle.com/en/java/javase/16/docs/specs/man/java.html)
- [jcmd – Java SE 16 Tools Reference](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jcmd.html)
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/26/jfapi/)
- [JEP 333: ZGC: A Scalable Low-Latency Garbage Collector](https://openjdk.org/jeps/333)
- [JEP 379: Shenandoah: A Low-Pause-Time Garbage Collector](https://openjdk.org/jeps/379)
