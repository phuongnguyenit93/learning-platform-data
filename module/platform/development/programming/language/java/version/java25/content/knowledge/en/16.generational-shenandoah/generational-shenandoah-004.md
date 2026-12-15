# Selecting Generational Mode and Verifying the Active Collector

## 1. Goal: Enable the Right Mode and Prove the JVM Is Using It

Shenandoah is HotSpot's concurrent Garbage Collector (GC), designed for applications requiring short pause times. In Java 25, Shenandoah adds a generational mode standardized as a product feature under **JEP 521**. This mode divides the heap into a *young generation* and an *old generation*, based on the observation that most objects tend to die shortly after allocation.

When using generational mode, the JVM can collect the young region more frequently and process the old region at a cadence suited to the volume of long-lived objects. The goal is to reduce repeated work on long-lived objects, improve throughput, and better handle workloads with high object allocation rates, while preserving Shenandoah's low-pause design.

Two options must be distinguished:

- **Selecting the collector:** `-XX:+UseShenandoahGC` instructs HotSpot to use Shenandoah.
- **Selecting the mode:** `-XX:ShenandoahGCMode=generational` instructs Shenandoah to run in the generational model.

JDK 25 does not automatically switch Shenandoah to generational mode merely because JEP 521 is final. If you only enable the collector without specifying the mode, the default mode remains `satb` (single-generation). Generational mode must be selected explicitly. This is the single most important point in this lesson.

The lesson **Selecting Generational Mode and Verifying the Active Collector** belongs to the **Generational Shenandoah** chapter of the **JAVA_VERSION_JAVA25** module. It walks through checking JDK distribution support, configuring the JVM, verifying the collector/mode via logs and diagnostic commands, reading GC data, and comparing on a representative workload.

### After This Lesson, You Will Be Able To

1. Explain why generational GC separates newly allocated objects from long-lived objects.
2. Distinguish between Shenandoah and generational Shenandoah, and between collector and mode.
3. Recognize the status of JEP 404 in JDK 24 and JEP 521 in JDK 25.
4. Enable generational Shenandoah using the exact two required JVM options.
5. Determine whether a JDK/vendor/platform build packages Shenandoah.
6. Verify that the JVM actually starts with the chosen collector and mode.
7. Collect GC logs, JFR, and metrics to evaluate runtime behavior.
8. Design benchmarks comparing `satb` and `generational` without relying on advertised numbers.
9. Identify limitations regarding heuristics, heap sizing, containers, and production configurations.

> **Version scope:** Generational Shenandoah is a product feature in JDK 25 under JEP 521. `-XX:+UnlockExperimentalVMOptions` is not needed to enable this mode on JDK 25. Do not use preview/experimental guides from JDK 24 as current configuration. Shenandoah is not present in every JDK distribution or platform build; always verify the exact runtime to be deployed.

## 2. Why Do We Need Generational Garbage Collection?

A Java application continuously creates objects: request DTOs, strings, collections, buffers, query results, messages, and intermediate objects. These objects have different lifecycles:

- Many objects exist only briefly, such as objects serving a single request.
- A subset of objects survive multiple collections, such as caches, configuration, sessions, or shared data.
- Some objects have lifetimes nearly as long as the application's uptime.

This characteristic is commonly described by the **most objects die young** hypothesis: most created objects do not live long. A generational GC exploits this characteristic by splitting the heap into generations.

~~~mermaid
flowchart TD
    A[Object allocated] --> B[Young generation]
    B -->|Object dies before collection| C[Reclaim young region]
    B -->|Object survives across cycles| D[Promote / move to old]
    D --> E[Old generation]
    E -->|Object still referenced| F[Continues to exist]
    E -->|Object no longer referenced| G[Reclaimed in appropriate old cycle]
~~~

Key idea:

1. New objects enter the young generation.
2. The young generation is collected more frequently.
3. Objects surviving across cycles can be promoted to the old generation.
4. The old generation is processed less frequently, depending on heap state and GC policy.
5. Collecting one generation must account for references from the other generation so objects still in use are not mistakenly freed.

Do not assume every object definitely passes through the exact same number of young GCs before promotion. Age policies, heap partitioning, and implementation details are managed by the collector; applications should not rely on a fixed promotion threshold unless committed by JDK documentation.

### 2.1. Why Can Generational Separation Reduce Work?

With a non-generational collector, the collector must manage the entire heap under a single-generation strategy. Long-lived objects can still be re-examined across cycles even though they rarely change.

With the generational model:

- Young collections focus on regions containing many new objects, which often contain a lot of dead objects.
- The old generation does not necessarily need to be processed in every young collection.
- The collector must maintain information about cross-region/cross-generation references so it can still locate live objects.
- Cycles processing old can be executed on their own cadence based on heap state.

In return, generational GC requires additional mechanisms to track inter-generational relationships and appropriate barrier rules. Therefore, you cannot conclude generational is always faster for every workload.

## 3. What Kind of Collector Is Shenandoah?

Shenandoah is a concurrent, region-based collector focused on reducing application thread pause times. During GC, much work such as marking, evacuation, and reference updating runs concurrently with the application; brief pause phases remain to coordinate required state.

A Shenandoah cycle conceptually:

~~~mermaid
flowchart TD
    A[Application continues allocating] --> B[Concurrent marking]
    B --> C[Select regions to collect]
    C --> D[Concurrent evacuation]
    D --> E[Update references]
    E --> F[Finish cycle and free regions]
    F --> A
~~~

This is a simplified diagram. Actual phases, log names, and detailed ordering depend on the mode and HotSpot version. When investigating production, read the GC logs of the exact running build.

### 3.1. Low-Pause Does Not Mean Zero-Pause

Shenandoah aims for short pauses and performs substantial work concurrently. That does not mean:

- There is never a Stop-The-World pause.
- Every pause has a fixed duration.
- Application latency is always low regardless of CPU load.
- GC needs no extra CPU or memory headroom.
- Any arbitrary heap configuration will meet SLAs.

When concurrent GC runs, it uses CPU and memory bandwidth alongside the application. If a container is CPU-constrained or the heap is too close to the required capacity, the collector may lack time to finish its work before allocation pressure spikes.

### 3.2. Region-Based Heap

Shenandoah divides the heap into regions. A region is the collector's unit of heap management, serving allocation, marking, evacuation, and reclamation. In generational mode, regions are also managed by generation.

Do not deduce region size, number of young/old regions, or specific layout solely from `-Xmx`. These details depend on JVM implementation and ergonomics.

## 4. Feature Status in Java 24 and Java 25

| Version | Generational Shenandoah Status | Configuration Meaning |
| --- | --- | --- |
| JDK 24 | Experimental under JEP 404 | Needed to unlock experimental VM options to try the mode |
| JDK 25 | Product feature under JEP 521 | Can be enabled with the mode flag without experimental unlock |
| JDK 25, Shenandoah only | Default single-generation mode is `satb` | Collector may run, but not yet generational |
| JDK 25, collector and mode enabled | Generational mode explicitly selected | This is the practical configuration of this lesson |

JEP 521 transitioned generational mode from experimental to product feature following development and stabilization. This defines the feature's status in HotSpot JDK 25; it does not mean every vendor build must package Shenandoah on every operating system.

### 4.1. Three Concepts Not to Confuse

| Concept | Example | Meaning |
| --- | --- | --- |
| JVM distribution | OpenJDK build from a vendor | Determines which binary and collectors are packaged |
| GC selection | `-XX:+UseShenandoahGC` | Selects Shenandoah as the collector |
| GC mode | `-XX:ShenandoahGCMode=generational` | Selects Shenandoah's generational algorithm/mode |

JEP 521 finalized the **generational mode**. It did not change the JVM's default collector, nor did it make Shenandoah's default mode generational.

## 5. Configuring Generational Shenandoah on JDK 25

Core configuration:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -jar app.jar
~~~

On PowerShell:

~~~powershell
java '-XX:+UseShenandoahGC' '-XX:ShenandoahGCMode=generational' -jar app.jar
~~~

The two options serve distinct roles:

- `-XX:+UseShenandoahGC`: enables the Shenandoah collector.
- `-XX:ShenandoahGCMode=generational`: selects generational mode.

**There is no need** to add `-XX:+UnlockExperimentalVMOptions` for generational mode in JDK 25. That flag belonged to guides when the mode was experimental in JDK 24.

### 5.1. Specifying Heap and GC Logs During Testing

Example of a service running with a fixed heap to make comparisons repeatable:

~~~bash
java \
  -Xms4g \
  -Xmx4g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  '-Xlog:gc*,gc+heap=debug:file=gc-generational.log:time,uptime,level,tags' \
  -jar app.jar
~~~

`-Xms` and `-Xmx` here are only examples for an environment with sufficient memory. Size the heap based on live set, allocation rate, container limits, and system headroom. Do not copy 4 GB into production without measuring.

### 5.2. Do Not Port Young-Generation Configs Verbatim from Other GCs

Generational Shenandoah has its own generational management mechanism. Do not take `-Xmn`, `-XX:NewSize`, `-XX:MaxNewSize`, `-XX:NewRatio`, or G1/ZGC tuning values and apply them mechanically. Those options have different semantics and support levels across collectors; a configuration not confirmed by JDK 25 documentation may be ignored, conflict, or fail to yield expected results.

Start with Shenandoah's default ergonomics, measure the workload, and only change options documented as supported for the exact mode.

## 6. Verifying the JDK Supports Shenandoah

Not all JDK distributions include the same collector set. Custom runtime images can also differ from a full JDK. Before modifying application configuration, verify the exact binary that will run in production.

### 6.1. Confirm Version and Vendor

~~~bash
java -version
~~~

Record the vendor, full version, and build number. Do not just write “Java 25,” because distributions and patch releases can differ.

### 6.2. Test Options on the Exact Runtime

Try starting a short-lived JVM with the target configuration:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc+init=info \
  -version
~~~

If the runtime does not support the option/collector, the JVM will fail at startup. If the command succeeds, that confirms the configuration is accepted; proceed to inspect logs to confirm the selected collector and mode.

### 6.3. Check Options After the Application Is Running

Get the PID of the target process:

~~~bash
jcmd -l
~~~

Inspect flags:

~~~bash
jcmd <pid> VM.flags -all
~~~

Look for the relevant values:

- `UseShenandoahGC`
- `ShenandoahGCMode`
- `ShenandoahGCHeuristics`

The expected result is Shenandoah enabled and mode set to `generational`. `VM.flags` output syntax/formatting can vary by build; verify the right process and runtime.

### 6.4. Cross-Check Initialization GC Logs

Enable initialization logging:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc+init=info \
  -version
~~~

The GC initialization log is useful evidence of the collector/mode initialized by HotSpot. Message formats can vary across vendors/builds. Read the logs of the exact deployed binary rather than relying on a fixed output string in scripts.

### 6.5. Inspect the Process Heap

~~~bash
jcmd <pid> GC.heap_info
~~~

This command provides heap information exposed by the JVM at query time. Use it alongside `VM.flags`, GC initialization logs, and GC logs; a standalone heap summary line is insufficient to prove the active mode.

## 7. Reading GC Logs to Verify Actual Activity

Simply seeing the JVM start successfully does not prove the workload has run through a GC cycle. Retain GC logs while replaying the workload and align them with runtime duration.

### 7.1. Enabling Unified Logging

Example:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  '-Xlog:gc*,gc+heap=debug:file=shenandoah-gc.log:time,uptime,level,tags' \
  -jar app.jar
~~~

Components:

- `gc*`: collects the GC log tag group.
- `gc+heap=debug`: adds heap information at debug level.
- `file=...`: writes logs to a file.
- `time,uptime,level,tags`: prepends wall-clock time, uptime, level, and tags to each line.

If logs grow too large, lower the detail level or enable them only during the measurement window. Do not assume `debug` is suitable to leave on continuously in production.

### 7.2. What to Observe

| Data Group | Question |
| --- | --- |
| GC initialization | Which collector and mode were initialized? |
| Young collection | Is the young generation collected according to the workload? |
| Old collection | At what cadence is the old generation processed? |
| Pause duration | Do pause phases fall within latency targets? |
| Concurrent phases | How much time/CPU does GC consume while running concurrently? |
| Heap occupancy | Does post-GC heap trend upward, remain stable, or drop? |
| Allocation pressure | Is the application slowed in allocation when GC cannot keep up? |
| Full GC | Do full collections or abnormal fallback conditions occur? |

Phase names and log details depend on the JDK build. Use logs to answer behavioral questions, not depending on an unguaranteed stable phase name.

### 7.3. Do Not Interpret Pauses in Isolation

A single short pause does not prove better GC performance. Examine:

- Number of pauses per unit of time.
- Pause distribution (p50, p95, p99, and max if provided by tooling).
- Concurrent CPU time.
- Application throughput.
- Allocation stalls or pacing.
- Heap occupancy and memory headroom.

If pauses shrink while GC consumes more CPU, throughput can drop or application thread latency can still rise due to resource contention.

## 8. Collecting JFR and Supporting Metrics

GC logs reveal GC phases and timing. JFR adds timestamped events and runtime data to correlate with requests, threads, allocations, and pauses.

Capture a time-bounded recording:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  '-XX:StartFlightRecording=name=shenandoah-lab,settings=profile,duration=180s,filename=shenandoah.jfr' \
  -jar app.jar
~~~

If the service is already running, you can use `jcmd`:

~~~bash
jcmd <pid> JFR.start name=shenandoah-lab settings=profile duration=180s filename=shenandoah.jfr
jcmd <pid> JFR.check
jcmd <pid> JFR.stop name=shenandoah-lab filename=shenandoah-final.jfr
~~~

Inspect the recording:

~~~bash
jfr summary shenandoah-final.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCHeapSummary shenandoah-final.jfr
~~~

Available events and specific fields should be checked using the metadata of the running recording/JDK. Use JDK Mission Control to inspect the event timeline and correlate with application metrics.

### 8.1. Metrics to Save Alongside the Recording

- Process CPU usage and container CPU throttling.
- Heap used/committed/max.
- Allocation rate.
- Live set after GC.
- GC count, duration, and pause distribution.
- Application throughput.
- Request latency p50/p95/p99.
- Error rate, timeouts, and queue depth.
- Container memory usage and memory limit.

A GC recording alone is insufficient to judge service performance without application load and machine resources from the same timeframe.

## 9. Generational Mode and Heuristics

Shenandoah uses heuristics to decide when to start a GC cycle and how much work to process within the cycle. For generational mode in JDK 25, the supported heuristic is **`adaptive`**, which is also the default.

`adaptive` aims to maintain the required amount of free heap during GC. Generational mode does not arbitrarily support heuristics such as `static` or `compact`; do not migrate single-generation tuning to generational without verifying documentation for this mode.

### 9.1. Do You Need to Specify adaptive?

Usually not. The following example is equivalent to keeping the default:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -XX:ShenandoahGCHeuristics=adaptive \
  -jar app.jar
~~~

Specify this flag only when clarifying configuration in a deployment profile or needing an explicit audit value. Without a special requirement, keeping the default reduces the number of tuning variables.

### 9.2. Avoid Forcing Unsupported Heuristics

Do not use configurations like the following for generational mode:

~~~bash
# Do not use as a Generational Shenandoah configuration
-XX:ShenandoahGCHeuristics=static
-XX:ShenandoahGCHeuristics=compact
~~~

Let the JVM use `adaptive`, then evaluate via GC logs and workload. Do not attempt to unlock experimental/diagnostic options to force the mode into an unsupported configuration.

## 10. When Should You Try Generational Shenandoah?

Worthwhile candidates are applications with these traits:

- High allocation rate.
- Many request/operation objects have short lifecycles.
- Relatively large heap needing pause control.
- Sufficient CPU headroom for concurrent GC.
- Reproducible workload and stable throughput/latency measurements.
- The active JDK distribution supports Shenandoah on the target platform.

Do not select it solely because an application has a large heap. If the live set fills nearly the entire heap, the workload retains objects long-term, or the container lacks CPU, benefits may differ from expectations.

### 10.1. Scenarios Requiring Careful Evaluation

| Workload Characteristic | What to Check |
| --- | --- |
| Very high allocation rate | Young GC frequency, allocation stalls, concurrent CPU |
| Large live set | Old generation occupancy, memory headroom, old collections |
| Many long-lived objects | Cost of processing old generation and reference tracking |
| Low CPU quota | CPU contention between application and concurrent GC |
| Heap/container near limit | Committed heap, native memory, and container RSS |
| Highly latency-sensitive | Pause distribution and application p99 during peak load |
| Short-lived service startup | GC initialization cost and warm-up time |

## 11. Comparing `satb` and `generational`

JDK 25 can run Shenandoah in two modes relevant to this lesson:

| Criterion | `satb` | `generational` |
| --- | --- | --- |
| Heap model | Single-generation | Young and old generations |
| Concept | Processes heap as one generation | Collects young region more frequently, old on its own cadence |
| Configuration | Default mode of Shenandoah | Must be selected with `-XX:ShenandoahGCMode=generational` |
| JDK 25 status | Product mode | Product feature under JEP 521 |
| Heuristic | Depends on mode and build support | `adaptive` is the supported heuristic |
| Expectation | Single-generation baseline | Can improve throughput/efficiency on suitable workloads |
| Risk | Can spend effort processing long-lived objects in cycles | Adds generational management overhead and requires workload verification |

There is no universal percentage improvement across all applications. Results depend on object lifetime distribution, allocation rate, live set, CPU quota, heap size, and JDK build. Treat `satb` as a comparison baseline rather than assuming one mode always beats the other.

## 12. Comparing Against G1 and ZGC

Choose a GC based on service goals and measured results:

| Collector | Orientation | When to Evaluate |
| --- | --- | --- |
| G1 | Balances throughput, latency, and memory footprint | General-purpose choice for many server applications |
| ZGC | Low-latency, aiming for very short pauses and large heaps | When latency requirements are strict and the build supports it |
| Shenandoah | Concurrent, low-pause, and region-based | When low pauses are needed and you want to evaluate behavior on real workloads |
| Generational Shenandoah | Adds young/old management to Shenandoah | When allocation is heavy and objects typically die young |

Do not use this table to infer which GC is fastest. Run the same workload on the same hardware and JDK build to compare. Also do not equate a collector's low pauses with end-to-end application latency; queueing, locks, network, and CPU scheduling still exert strong influence.

## 13. Designing Repeatable Benchmarks

A good benchmark must control non-GC variables. When comparing `satb` against `generational`, hold constant:

1. JDK vendor, version, and build.
2. Machine, CPU, NUMA, container limits, and CPU quota.
3. `-Xms`, `-Xmx`, and other heap parameters.
4. Application, dependencies, and build artifact.
5. Dataset, request mix, and concurrency.
6. Warm-up and measurement duration.
7. Number of runs and aggregation method.

Change only the mode:

**Single-generation baseline:**

~~~bash
java -Xms4g -Xmx4g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=satb \
  -jar app.jar
~~~

**Generational:**

~~~bash
java -Xms4g -Xmx4g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -jar app.jar
~~~

Both commands use the same heap size and workload. `satb` is the single-generation mode serving as baseline; `generational` is the mode under evaluation.

### 13.1. Metrics for Comparison

| Group | Metrics |
| --- | --- |
| Application | Throughput, request latency p50/p95/p99, error rate |
| GC pauses | Count, total duration, p50/p95/p99/max |
| GC work | Concurrent CPU time, cycle frequency, allocation stalls |
| Memory | Heap used/committed, live set, RSS, peak container memory |
| Runtime | CPU utilization, CPU throttling, thread count |
| Stability | Timeouts, OOM, full GC, pause outliers |

### 13.2. Avoiding Benchmark Bias

- Do not compare a single run of `satb` with a single run of `generational`.
- Do not run two benchmarks simultaneously competing for the same CPU or disk.
- Do not change heap size between modes.
- Do not use tiny synthetic workloads and extrapolate to production behavior.
- Do not skip warm-up and JIT compilation.
- Do not compare only average pauses; tail latency usually matters more for services.
- Do not ignore GC CPU time and throughput when pauses drop.

### 13.3. Decision Criteria

Proceed to roll out generational mode only if:

- The representative workload shows throughput or latency improvements matching goals.
- Pause distribution meets SLAs.
- CPU and memory headroom remain adequate at peak load.
- No OOMs, full GCs, or abnormal allocation stalls occur.
- Results are reproducible across multiple runs.
- Logging, monitoring, and rollback paths are ready.

## 14. Practice Creating an Object-Allocating Workload

The following example creates many short-lived objects and retains a small subset to simulate a workload where most objects die young. This is an illustrative workload to observe GC, not a standard benchmark.

~~~java
import java.util.ArrayList;
import java.util.List;

public class AllocationWorkload {

    private static volatile List<byte[]> retained = List.of();

    static void allocateBatch(int count, int objectSize, int keepEvery) {
        List<byte[]> survivors = new ArrayList<>();

        for (int i = 0; i < count; i++) {
            byte[] payload = new byte[objectSize];
            payload[0] = (byte) i;

            if (i % keepEvery == 0) {
                survivors.add(payload);
            }
        }

        retained = survivors;
    }

    public static void main(String[] args) throws Exception {
        int count = args.length > 0 ? Integer.parseInt(args[0]) : 100_000;
        int objectSize = args.length > 1 ? Integer.parseInt(args[1]) : 1024;
        int keepEvery = args.length > 2 ? Integer.parseInt(args[2]) : 100;

        for (int batch = 0; batch < 200; batch++) {
            allocateBatch(count, objectSize, keepEvery);
            Thread.sleep(100);
        }

        System.out.println("Retained arrays: " + retained.size());
    }
}
~~~

Compile:

~~~bash
javac --release 25 AllocationWorkload.java
~~~

Run single-generation:

~~~bash
java -Xms2g -Xmx2g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=satb \
  '-Xlog:gc*:file=satb.log:time,uptime,level,tags' \
  AllocationWorkload
~~~

Run generational:

~~~bash
java -Xms2g -Xmx2g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  '-Xlog:gc*:file=generational.log:time,uptime,level,tags' \
  AllocationWorkload
~~~

This program produces a relatively simple controlled allocation pattern. Surviving objects are retained only across the current batch; it does not fully simulate caches, object graphs, or long-lived data of a real service. Increase complexity and use production-like workloads when evaluating.

## 15. Deploying in Containers and Production Environments

### 15.1. Check the Exact JDK in the Image

A container may use a different JRE/custom runtime than the JDK on the build machine. Run checks inside the exact image:

~~~bash
java -version
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xlog:gc+init=info -version
~~~

If a custom runtime image or vendor build lacks Shenandoah, the JVM may reject the option. Do not assume the collector is present just because an image is named “OpenJDK 25”.

### 15.2. Provision Appropriate CPU and Memory

Concurrent GC needs CPU to complete work while the application continues running. If a container is heavily throttled, GC may fall behind the allocation rate. During testing, record:

- CPU request/limit.
- Memory request/limit.
- Max heap (`-Xmx`).
- RSS and native memory.
- CPU throttling.
- Instance count and request concurrency.

Do not set `-Xmx` right up against the container memory limit while forgetting metaspace, thread stacks, code cache, direct buffers, and native memory. Generational mode does not eliminate the need for headroom.

### 15.3. Canary Before Expanding

A safe rollout process:

1. Select a single instance or small group.
2. Keep the build and heap sizing identical, changing only the GC mode.
3. Record GC logs and application metrics.
4. Compare against baseline instances under the same load.
5. Monitor tail pauses, throughput, CPU, and memory.
6. Expand gradually when results are stable.
7. Retain the `satb` configuration as a rollback option.

This is a runtime configuration change; no business code changes are required just to enable generational mode.

## 16. Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `Unrecognized VM option 'UseShenandoahGC'` | Distribution/build does not package Shenandoah or option unavailable on runtime | Verify vendor/build and test on a JDK with Shenandoah |
| JVM reports invalid mode | Typo or build does not support mode | Check `ShenandoahGCMode` and version |
| Configuration runs but no GC logs appear | Incorrect log selector/output path or workload has not triggered GC | Check `-Xlog`, file write permissions, and runtime duration |
| Only `satb` seen | Generational mode not set or option overridden by another configuration | Check command line and `jcmd VM.flags -all` |
| Low pauses but throughput drops | Concurrent GC competing for CPU/memory bandwidth | Cross-check CPU, allocation rate, and throughput |
| Old generation grows continuously | Live set growing, workload retaining objects, or old collection not reclaiming enough | Inspect retention, heap summary, and GC cycles |
| Allocation stall | GC not keeping up with allocation or low heap headroom | Check CPU quota, heap size, allocation rate |
| OOM in container | Heap plus native memory exceeds limit | Cross-check `-Xmx`, RSS, direct memory, and container limit |
| Unstable benchmark | Different warm-up/load/CPU contention | Standardize environment and repeat runs |

### 16.1. JVM Does Not Recognize the Option

If the command reports `UseShenandoahGC` is unrecognized, do not add `UnlockExperimentalVMOptions` as a workaround. JEP 521 cannot add a collector to a binary built without Shenandoah. Switch to a supported JDK distribution/platform or choose an available collector.

### 16.2. JVM Starts but Mode Is Wrong

Check the actual command line, `JDK_JAVA_OPTIONS` environment variable, entrypoint scripts, manifest/container args, and JVM configurations injected by frameworks. Then cross-check `jcmd <pid> VM.flags -all` with the GC initialization log.

### 16.3. Generational Does Not Improve Performance

That is not necessarily a bug. Workloads with low allocation, many long-lived objects, constrained CPU, or different heap sizing may not benefit. Compare against the baseline and select the collector that meets overall SLAs.

## 17. Habits to Avoid When Configuring

To keep this lesson aligned with current Java 25:

- Do not add `-XX:+UnlockExperimentalVMOptions` for JDK 25 Generational Shenandoah.
- Do not assume Shenandoah is automatically chosen as the default collector.
- Do not assume Shenandoah's default mode is generational; the default remains `satb`.
- Do not apply `static` or `compact` heuristics to generational mode; this mode supports the default `adaptive` heuristic.
- Do not port young-generation parameters verbatim from G1 or other collectors.
- Do not set a fixed pause target and treat it as a Shenandoah guarantee.
- Do not use benchmark numbers from another machine to predict percentage gains for your service.
- Do not treat `java -version` succeeding as proof the collector is selected; inspect flags and GC initialization logs.

## 18. Practical Exercises

### Exercise A — Check JDK 25 Status

Run `java -version`, then try `-XX:+UseShenandoahGC` with `-XX:ShenandoahGCMode=generational` and `-Xlog:gc+init=info`.

**Pass when:** you confirm the binary supports Shenandoah and logs show generational mode initialized.

### Exercise B — Distinguish Collector and Mode

Run in sequence:
1. Without Shenandoah flags.
2. Only `-XX:+UseShenandoahGC`.
3. Both `-XX:+UseShenandoahGC` and `-XX:ShenandoahGCMode=generational`.

**Pass when:** you can explain why selecting Shenandoah alone does not mean generational mode is selected.

### Exercise C — Read GC Logs

Use `AllocationWorkload` to generate allocations. Record logs for both `satb` and `generational`, reading cycle counts, pauses, and heap occupancy.

**Pass when:** you identify GC activities and do not draw conclusions from a single pause.

### Exercise D — Compare Performance

Run the identical workload in both modes with the same heap, CPU limit, warm-up, and measurement window. Record throughput, p99, GC pauses, CPU, and RSS.

**Pass when:** you produce a repeatable results table and explain the trade-offs.

### Exercise E — Container Test

Build an image using the target JDK 25 runtime, verify Shenandoah availability, and run a canary with generational mode.

**Pass when:** you verify the runtime inside the container rather than relying on the host machine's JDK.

### Exercise F — Write a Rollback Plan

Prepare two launch configurations for `satb` and `generational`. Describe the conditions to revert to the baseline if throughput, latency, or memory degrades.

**Pass when:** rollback can be performed by changing a JVM option and redeploying without touching business code.

### Acceptance Checklist

- [ ] Understand the roles of young and old generations.
- [ ] Know Shenandoah is a concurrent low-pause collector and still has pauses.
- [ ] Know JEP 521 makes Generational Shenandoah a product feature in JDK 25.
- [ ] Distinguish JDK 24's experimental JEP 404 from JDK 25 status.
- [ ] Use `-XX:+UseShenandoahGC` properly.
- [ ] Use `-XX:ShenandoahGCMode=generational` properly.
- [ ] Do not add `-XX:+UnlockExperimentalVMOptions` for JDK 25.
- [ ] Know `satb` remains the default mode unless generational is selected.
- [ ] Verify collector/mode via GC initialization logs and `jcmd VM.flags`.
- [ ] Know not every JDK distribution packages Shenandoah.
- [ ] Keep the default `adaptive` heuristic for generational mode.
- [ ] Compare using identical workloads, heap, CPU, and load.
- [ ] Evaluate throughput, pause tail, CPU, heap, and allocation stalls.
- [ ] Have canary, GC logging, monitoring, and rollback plan ready.

## 19. Official References

1. [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): promotes generational mode from experimental to product feature in JDK 25.
2. [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): early context of generational mode in JDK 24.
3. [OpenJDK — The java Command](https://github.com/openjdk/jdk/blob/master/src/java.base/share/man/java.md): describes `-XX:+UseShenandoahGC`, `-XX:ShenandoahGCMode`, `satb`/`generational` modes, and supported heuristics.
4. [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): launcher syntax and unified logging options; check collector support per specific JDK distribution.
5. [OpenJDK — Shenandoah GC Wiki](https://wiki.openjdk.org/display/shenandoah/Main): architecture, modes, heuristics, and operating Shenandoah.
6. [Inside Java — What's New in JDK 25](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/): confirms JEP 521 is a final feature in JDK 25.

**Expected outcome:** learners can properly select generational mode on a JDK 25 build supporting Shenandoah, prove the mode actually initialized via flags and GC logs, and evaluate benefits using representative workloads. Remember that JEP 521 finalized the feature without changing defaults: Shenandoah must be explicitly selected, and `generational` mode must also be explicitly requested.
