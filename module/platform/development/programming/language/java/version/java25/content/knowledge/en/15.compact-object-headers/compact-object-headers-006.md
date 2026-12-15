# Measuring Changes in Heap Footprint, Allocation, GC, and Application Performance

**Compact Object Headers** is a change in how HotSpot stores metadata inside an object's header. On 64-bit JVMs, the standard layout has a 96-bit (12-byte) header when using compressed class pointers; some configurations may use 128 bits (16 bytes). The compact layout brings the header down to 64 bits (8 bytes). Typical observed savings are around 4 bytes per object in common configurations, though actual object size also depends on fields and memory alignment rules.

Java 25 promotes this feature to a **product feature** via **JEP 519**. In JDK 25, the feature remains **disabled by default** and is enabled with `-XX:+UseCompactObjectHeaders`; `-XX:+UnlockExperimentalVMOptions` is unnecessary. This lesson belongs to the **Compact Object Headers** chapter of the `JAVA_VERSION_JAVA25` module and focuses on measuring impact on heap, allocation, garbage collection, and application performance.

One version difference to state clearly when reading current docs: JDK 27 already enables Compact Object Headers by default under JEP 534. Therefore, when benchmarking or switching runtimes, explicitly set both enabled and disabled modes so comparisons never depend on runtime defaults.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what metadata an object header stores and what Compact Object Headers alter.
2. Distinguish compact headers from Compressed OOPs, class pointer compression, and object payloads.
3. Estimate theoretical upper bounds for bytes saved based on object count.
4. Identify workloads likely to benefit strongly versus workloads that change little.
5. Enable/disable the feature on JDK 25 using the product flag.
6. Design an A/B measurement sharing the same JDK, heap, collector, workload, and environment.
7. Use JMH, JFR, GC logs, heap histograms, and layout tools to collect evidence.
8. Correctly interpret live set, allocation rate, GC count, pauses, throughput, and latency metrics.
9. Detect class-count limits, JVM configurations, and interactions that can skew expected results.
10. Plan rollout and rollback based on real application measurements.

## 2. What Does an Object Header Store?

Every object on the Java heap has a JVM-managed header. The header contains runtime metadata such as:

- **Class metadata reference:** identifies which class the object belongs to.
- **Mark word:** holds lock state, identity hash code once generated, object age for GC, and internal status bits.
- **Array-related information:** array objects must also store array length per JVM layout.

Following the header are instance fields or array elements, followed by padding if required to satisfy object alignment. This is HotSpot's internal layout; the Java Language Specification prescribes no specific header byte count, and applications must not depend on these internal offsets.

### 2.1. Standard Layout vs. Compact Layout

In common 64-bit HotSpot configurations with compressed class pointers:

```text
Standard layout:
+-------------------------------+
| Mark word                 8 B |
+-------------------------------+
| Compressed class pointer  4 B |
+-------------------------------+
| Instance fields / array data  |
+-------------------------------+
Common header: 12 bytes (96 bits)

Compact Object Headers:
+-------------------------------+
| Mark word + encoded class 8 B |
| information in one 64-bit word|
+-------------------------------+
| Instance fields / array data  |
+-------------------------------+
Header: 8 bytes (64 bits)
```

Compact Object Headers encode class information inside the same 64-bit word as other metadata. Consequently, the JVM can shrink headers from 96 or 128 bits down to 64 bits depending on configuration. In the common 12-byte-to-8-byte case, the raw header reduction is 4 bytes per object.

### 2.2. Things That Do Not Change

Compact Object Headers do not:

- Remove class fields or reduce element counts in arrays.
- Alter Java data types or application-defined payload sizes.
- Automatically reduce the number of objects allocated.
- Replace Compressed OOPs, which compress references pointing to objects.
- Change serialization formats or wire protocols.
- Change GC algorithms or replace the collector.

The feature changes **how HotSpot represents object metadata on the heap**. Benefits appear when header overhead represents a substantial share of total object size.

## 3. Estimating Memory Savings

If a workload keeps $N$ objects alive and the actual average header reduction is 4 bytes/object, the raw savings estimate is:

```text
raw saving = N × 4 bytes
100,000,000 objects × 4 bytes
            = 400,000,000 bytes
            ≈ 381.5 MiB
```

This is a theoretical estimate, not a promise that heap usage or RSS will drop by exactly 381.5 MiB. Object sizes are rounded to alignment boundaries; some objects shrink by a full alignment unit, while others occupy the same size after rounding. Arrays, multi-field objects, and field layout also influence outcomes.

| Workload | Live Objects | Assumed Raw Reduction | Interpretation |
|---|---:|---:|---|
| Cache with 10 million small nodes | 10 million | 40 MB | Noticeable difference likely if nodes are small and long-lived |
| Graph with 100 million nodes | 100 million | 400 MB | Headers likely form a sizable share of the live set |
| A few large objects | 100 thousand | 0.4 MB | Benefit usually small relative to payloads |
| Apps mostly using large byte arrays | Depends on array count | Cannot be inferred from total payload bytes | Must measure layout and header ratio per array |

Do not use total object count alone to predict exact memory reductions. Inspect object size histograms and class distributions to see whether the application holds many small objects.

## 4. Which Workloads Are Likely to Benefit?

Compact headers are typically worth testing on workloads with many small objects, such as:

- Maps, Sets, and collection structures with many entries/nodes.
- Deserialized JSON/XML object graphs, DTOs, and data models.
- ASTs, compiler models, expressions, and tree structures.
- In-memory caches storing many records/domain objects.
- ORM entity graphs or object-dense relational data models.
- Message processing, event pipelines, and workloads creating many short-lived objects.
- Services with large live sets made up of many small objects.

Workloads are less likely to change noticeably if most memory sits in:

- A few very large primitive arrays.
- Direct buffers or native/off-heap memory.
- Byte buffers containing large payloads.
- A small number of large objects with heavy fields/payloads.
- Native library memory, metaspace, or thread stacks.

| Observable Signal | Priority for Testing Compact Object Headers |
|---|---|
| Very many small instances and large live set | High |
| High byte allocation rate from creating many small objects | High |
| Heap histogram shows many small node/entry/record classes | High |
| Majority of heap is large `byte[]`/`char[]` | Benchmark needed; benefit may be low |
| RSS dominated by direct memory/native libraries | Low |
| Application already has ample RAM and is not latency/startup sensitive | Weigh cost vs. benefit before rollout |

## 5. Status and Enabling in Java 25

JEP 519 promotes Compact Object Headers from a JDK 24 experimental feature to a product feature in JDK 25. The flag can be used directly:

```bash
java -XX:+UseCompactObjectHeaders -jar app.jar
```

In Java 25, the flag is disabled by default. You can force the disabled mode explicitly for baselines:

```bash
java -XX:-UseCompactObjectHeaders -jar app.jar
```

There is no need to add `-XX:+UnlockExperimentalVMOptions` when running Java 25. That unlock flag belonged to the earlier experimental phase; Java 25 exercises use the current product flag.

### 5.1. Confirming Flag State

On Linux/macOS:

```bash
java -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders
```

On Windows PowerShell:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 | findstr UseCompactObjectHeaders
```

You can inspect flags of a running process via:

```bash
jcmd <pid> VM.flags -all
```

Replace `<pid>` with the target JVM process ID. Verify the exact executable/JDK used by the process; running `java --version` in another terminal does not guarantee the production service runs the same JDK.

### 5.2. Status Across Versions

| JDK | Status |
|---|---|
| JDK 24 | Experimental feature; do not use this procedure for current deployments |
| JDK 25 | Product feature, disabled by default; enable with `-XX:+UseCompactObjectHeaders` |
| JDK 26 | Still verify and set flag explicitly per runtime |
| JDK 27 | Enabled by default under JEP 534; can disable with `-XX:-UseCompactObjectHeaders` |

Because this module teaches Java 25, the primary benchmark commands below explicitly pass `-XX:-UseCompactObjectHeaders` and `-XX:+UseCompactObjectHeaders`. This practice also works cleanly when comparing on JDK 27, where the default has changed.

## 6. Principles of Designing an A/B Benchmark

A measurement is valid when two runs differ only in Compact Object Headers state. Keep these factors identical:

- Same vendor, JDK update/build, and CPU architecture.
- Same application binary, dependencies, config, and dataset.
- Same `-Xms`, `-Xmx`, GC collector, and GC flags.
- Same CPU quota, memory limit, container image, and host class.
- Same workload, concurrency, warm-up duration, and measurement window.
- Same JFR settings or both runs without JFR.
- Same CDS settings and launch method.
- Same collection method for RSS, heap, GC, and latency.

Do not change Compact Object Headers, collector, heap size, and JDK update at the same time. If multiple variables change together, you cannot tell which variable caused the difference.

### 6.1. Two Configurations to Compare

| Run | Object Header Setting | Goal |
|---|---|---|
| Baseline | `-XX:-UseCompactObjectHeaders` | Measure standard layout |
| Treatment | `-XX:+UseCompactObjectHeaders` | Measure compact layout |

Run multiple iterations in alternating order, e.g., baseline → compact → compact → baseline. This reduces bias from machine load, CPU thermals, or background processes changing over time.

### 6.2. Keep Heap Limits Identical Across Runs

For example, both runs share a 4 GiB heap:

```bash
java -Xms4g -Xmx4g \
     -XX:+UseG1GC \
     -XX:-UseCompactObjectHeaders \
     -jar app.jar

java -Xms4g -Xmx4g \
     -XX:+UseG1GC \
     -XX:+UseCompactObjectHeaders \
     -jar app.jar
```

In this benchmark, G1 is chosen to hold the collector constant; that does not mean G1 is always the best choice for every application. If production uses another collector, run an A/B pair with that exact production collector and verify compatibility for the specific runtime.

## 7. Measuring Object Layout and Heap Live Set

To determine whether an application has many small objects, inspect **instance counts, shallow sizes, retained/live data, and class distributions**. Do not inspect only committed heap or RSS.

### 7.1. Heap Histogram

Use `jcmd` on a staging process:

```bash
jcmd <pid> GC.class_histogram
```

The histogram lists instance counts and total shallow bytes per class. This helps identify classes with very high instance counts. Note that the command can impose significant overhead on the process and trigger GC; run it only in controlled measurement environments, never repeatedly on latency-sensitive production instances.

To check current heap info:

```bash
jcmd <pid> GC.heap_info
```

Histograms do not report exact retained size of an entire object graph. To find which objects retain the most memory, capture a heap dump and use an appropriate heap analyzer.

### 7.2. Object Layout with JOL

Java Object Layout (JOL) is an external tool outside the JDK for inspecting class layouts in a specific JVM. Example:

```java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.vm.VM;

public class LayoutInspection {
    static final class Node {
        int id;
        Node next;
    }

    public static void main(String[] args) {
        System.out.println(VM.current().details());
        System.out.println(
            ClassLayout.parseInstance(new Node()).toPrintable()
        );
    }
}
```

Run the same program twice with the flag off/on on the same JDK 25. Choose a JOL version supporting the target JDK's layout; older layout tools may misread compact headers and print inaccurate interpretations. JOL provides supporting evidence at the class level, while heap/application benchmarks still must be measured independently.

### 7.3. Interpreting Memory Quantities Correctly

| Quantity | Meaning |
|---|---|
| Shallow size | Direct byte size of one object, excluding referenced objects |
| Retained size | Memory freed if the object/subgraph becomes unreachable |
| Live set | Data remaining alive after GC reclaims unreachable objects |
| Heap used | Portion of heap currently occupied at observation time |
| Heap committed | Heap memory committed by the JVM from the OS |
| Heap max | Maximum configured/runtime heap limit |
| RSS | Process resident memory, including resident heap and many native regions |

With fixed `-Xms`, committed heap can stay nearly constant even when objects are smaller. Compare live set and used heap after equivalent workload phases; RSS is an aggregate metric influenced by metaspace, code cache, thread stacks, direct memory, and native libraries.

## 8. Measuring Allocation with JMH

JMH is well-suited for comparing allocation costs of small object structures. The example below builds a three-node graph and returns the root so objects escape the method and are consumed by the benchmark harness.

```java
import org.openjdk.jmh.annotations.Benchmark;

public class CompactHeaderBench {

    @Benchmark
    public Node createSmallGraph() {
        Node root = new Node(1);
        root.next = new Node(2);
        root.next.next = new Node(3);
        return root;
    }

    static final class Node {
        final int id;
        Node next;

        Node(int id) {
            this.id = id;
        }
    }
}
```

This is a microbenchmark example. In real projects, package it with your chosen JMH build and add benchmarks for representative application object shapes such as map entries, DTO graphs, or AST nodes.

### 8.1. Running the Baseline

```bash
java -jar target/benchmarks.jar CompactHeaderBench.createSmallGraph \
     -wi 5 -i 8 -f 3 -prof gc \
     -jvmArgsAppend "-Xms2g -Xmx2g -XX:+UseG1GC -XX:-UseCompactObjectHeaders"
```

### 8.2. Running with Compact Object Headers

```bash
java -jar target/benchmarks.jar CompactHeaderBench.createSmallGraph \
     -wi 5 -i 8 -f 3 -prof gc \
     -jvmArgsAppend "-Xms2g -Xmx2g -XX:+UseG1GC -XX:+UseCompactObjectHeaders"
```

Keep warm-up iterations, measurement iterations, forks, heap, and collector identical. JMH's `gc` profiler reports metrics such as:

- `gc.alloc.rate`: allocation rate in bytes/second.
- `gc.alloc.rate.norm`: average bytes allocated per operation.
- `gc.count`: GC count during measurement.
- `gc.time`: total recorded GC time.

`gc.alloc.rate.norm` is useful for seeing whether an identical object graph consumes fewer bytes. The number of objects allocated per operation does not drop on its own; the change comes primarily from bytes occupied per object and indirect effects on locality and GC.

### 8.3. Avoid Concluding from a Single Microbenchmark

One `Node` class does not represent all objects in an application. Add benchmarks for:

- Objects with no fields or only primitive fields.
- Objects holding references to other objects.
- Graphs with many small nodes.
- Object arrays and primitive arrays.
- Collections with many entries.
- Workloads calling `synchronized` or `System.identityHashCode` if the real app uses them.

Microbenchmarks explain mechanics, whereas rollout decisions should rest on application benchmarks or production-like traffic replays.

## 9. Measuring GC and Allocation in Real Applications

To test application impact, run the identical workload in two separate JVM processes.

### 9.1. Baseline: Standard Header

```bash
java -Xms4g -Xmx4g \
     -XX:+UseG1GC \
     -XX:-UseCompactObjectHeaders \
     -Xlog:gc*,gc+heap=debug:file=baseline-gc.log:time,uptime,level,tags \
     -XX:StartFlightRecording=filename=baseline.jfr,settings=profile,dumponexit=true \
     -jar app.jar
```

### 9.2. Treatment: Compact Headers

```bash
java -Xms4g -Xmx4g \
     -XX:+UseG1GC \
     -XX:+UseCompactObjectHeaders \
     -Xlog:gc*,gc+heap=debug:file=compact-gc.log:time,uptime,level,tags \
     -XX:StartFlightRecording=filename=compact.jfr,settings=profile,dumponexit=true \
     -jar app.jar
```

Both runs must receive identical input data and the same number of requests/jobs. For servers, use a load generator with fixed rate, concurrency, and warm-up duration; never compare a low-load run against a high-load run.

### 9.3. Analyzing GC Logs

GC logs reveal:

- Counts of young/mixed/full GCs.
- Heap size before and after GC.
- Pause durations and total GC time.
- Heap occupancy over time.
- Any abnormal allocation stalls or GC overhead.

Inspect both files using the same analysis tool or filtering rules. If GC count drops, verify both runs completed the same amount of work over the same duration; fewer GC cycles alone do not prove better latency.

## 10. Using JFR to Observe Allocation and GC

JFR can collect allocation samples, heap summaries, and GC events. Profile recordings help observe allocation sites and GC events, though allocation samples are sampled data rather than an exact counter of every object.

View recording summaries:

```bash
jfr summary baseline.jfr
jfr summary compact.jfr
```

View allocation samples:

```bash
jfr view allocation-by-site baseline.jfr
jfr view allocation-by-site compact.jfr
```

If your JDK build lacks that view, check supported commands:

```bash
jfr view --help
```

Or print specific events for analysis:

```bash
jfr print --events jdk.ObjectAllocationSample baseline.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary baseline.jfr
```

Compare allocation sites, sample proportions, GC events, and heap summaries. Never use `ObjectAllocationSample` counts alone to compute absolute total bytes allocated; pair with JMH `gc.alloc.rate.norm`, GC logs, or dedicated allocation metrics.

## 11. Measuring Application Performance

The goal is not solely shrinking the heap. Verify whether the change improves behavior that users and systems care about.

| Metric | How to Measure | Meaning |
|---|---|---|
| Throughput | Requests/operations per second | Work processing capacity |
| p50 latency | Median percentile | Typical user experience |
| p95/p99 latency | Tail latency | Slowest tail requests |
| CPU time / CPU utilization | Process/container metrics | Computational cost |
| Allocation bytes/op | JMH `gc.alloc.rate.norm` | Bytes allocated per operation |
| Allocation rate | JFR/JMH/GC metrics | Allocation pressure over time |
| GC count/time | GC logs/JFR | Collection frequency and cost |
| Post-GC live set | Heap metrics/heap analysis | Live retained data |
| RSS / container memory | OS/container metrics | Actual process memory footprint |

### 11.1. Why Can Throughput Increase?

When many small objects occupy fewer bytes:

- More objects can fit within the same cache line.
- GC has fewer heap bytes to scan/copy in suitable scenarios.
- The same heap limit can hold a larger live set.
- Lower byte allocation pressure can reduce frequency of some GCs.

These gains depend on data structures, collector, CPU, object alignment, and workload. Throughput increases are not guaranteed for every application.

### 11.2. Why Might Some Workloads Not Improve?

- The application primarily processes primitive arrays or off-heap buffers.
- Time is dominated by network, database, or external services.
- Few objects exist and payloads are large.
- Locking, identity hash, or layout-sensitive paths skew results.
- The workload does not create meaningful heap/GC pressure.

If heap shrinks yet p99 stays flat, the application may be bottlenecked by I/O or another component. If heap shrinks yet CPU rises, analyze profiles and lock-heavy paths before rolling out.

## 12. Interpreting Results: How Are Allocation, GC, and Heap Related?

Compact headers do not make a program allocate fewer objects. They reduce per-object metadata; therefore, allocated bytes can decrease in object-dense workloads.

Example for an operation creating 1,000 objects:

| Quantity | Baseline | Compact Headers |
|---|---:|---:|
| Logical objects created | 1,000 | 1,000 |
| Payload and fields | Per class | Unchanged |
| Raw header per object | Larger | Smaller |
| Total bytes allocated | Depends on layout/alignment | Potentially lower |
| GC count | Depends on heap pressure | Potentially lower |
| GC time | Depends on collector/workload | Potentially lower |
| Throughput | Baseline result | Must be measured |

Do not confuse **object allocation count** with **allocation bytes**. If objects per request remain unchanged while `gc.alloc.rate.norm` drops, that matches expectations for compact headers.

### 12.1. Committed Heap Does Not Necessarily Drop Immediately

If both JVMs run with `-Xms4g -Xmx4g`, the JVM may commit the exact same heap capacity upfront. The feature reduces the space occupied by live objects rather than forcing the JVM to immediately return committed heap to the OS.

Therefore, when evaluating, separate:

- Heap used and live set.
- Heap committed and heap max.
- Process/container RSS.
- Native memory and metaspace.

### 12.2. GC Count Is Not the Only Metric

GC count can fall when the same heap accommodates more objects or allocation bytes drop. However, pause times, concurrent CPU, promotion rates, and p99 latency still require monitoring. A collector may change collection frequency or pause structure as heap occupancy shifts.

## 13. Real-Workload Benchmarks and Traffic Replay

A sound benchmark setup should include at least two layers:

**Microbenchmark:** use JMH to isolate object allocation and measure bytes/op.

**Macrobenchmark:** run the full application or replay traffic to measure heap, GC, CPU, throughput, and end-to-end latency.

### 13.1. Standardizing the Workload

- Use the same dataset, payload sizes, and request distribution.
- Use the same concurrency and run duration.
- Warm up the application before recording metrics.
- Run multiple times; report median and percentiles instead of a single run.
- Alternate baseline/treatment order across runs.
- Separate startup phase from steady-state measurement window.
- Record CPU quota, RAM limit, GC, and JDK build.

### 13.2. Test Both Hot Paths and Rare Paths

Testing only happy paths can miss:

- Error-handling paths creating many exception/stack objects.
- Large batches building complex object graphs.
- Cache evictions or refreshes.
- Lock contention on shared caches.
- Operations invoking identity hash codes.
- Scheduled jobs creating object profiles different from normal requests.

The workload suite must reflect realistic weights and memory-intensive paths.

### 13.3. Reference Results Are Not Mandatory Targets

JEP 519 published benchmark results for specific configurations: one SPECjbb2015 configuration saw roughly 22% less heap usage and 8% less CPU time; another saw roughly 15% fewer GCs with G1 and Parallel; a highly parallel JSON parser benchmark ran roughly 10% faster. These figures describe only those measured workloads, not guarantees for your application.

## 14. Limits and Compatibility Conditions

The Oracle Java SE 25 GC Tuning Guide documents several conditions to note:

- Compact headers shrink headers to 64 bits.
- When enabled, distinct loaded classes are limited to roughly **4 million**.
- Compressed class pointers are a prerequisite for the compact layout; do not disable them when using this feature.
- This is a HotSpot-specific layout; other JVMs may lay out objects differently.

If an application creates dynamic classes at massive scale—such as frameworks continuously generating proxies/classes—check class counts and proximity to the limit before enabling.

### 14.1. Checking Class Loading

Use class-loading monitoring and histograms in staging. Class metadata and loaded class counts can be inspected via JMX/management tooling or existing observability tools. Pay special attention to plugin systems, code generation, and long-lived classloaders.

### 14.2. Interaction with Low-Level Tools

Libraries, agents, or profilers reading object headers directly via `Unsafe`, JVMTI, or internal mechanisms may assume the old layout. These are not guaranteed stable Java APIs. Verify agent, profiler, APM, and native integration versions before rolling out across a fleet.

Do not write application code that depends on byte offsets of the mark word or class pointer. Use supported Java APIs for synchronization, identity hashing, and reflection.

### 14.3. Checking Lock and Runtime Configurations

Compact headers change how HotSpot stores lock metadata in object headers. For applications sensitive to synchronization or identity hashing, benchmark those exact paths using the target JDK build and workload. Never deduce from an allocation-only benchmark that locking paths behave identically.

If the runtime cannot use the compact layout due to compatibility conditions, check startup logs and flag status to see whether the JVM actually enabled the feature or disabled it ergonomically.

## 15. CDS and Custom Runtime Images

JDK 25 ships CDS archives suited to Compact Object Headers configurations to preserve startup speed. If building a custom runtime with `jlink`, generate the matching CDS archive after building the image.

Example:

```bash
<image>/bin/java -XX:+UseCompactObjectHeaders -Xshare:dump
```

This creates `classes_coh.jsa` for the image with compact headers. If packaging custom runtimes, include archive generation in the build pipeline and verify the exact image/flags at runtime. Never reuse a CDS archive from a different configuration assuming universal compatibility.

For heap/GC benchmarks, keep CDS settings identical between baseline and treatment. Changing CDS alongside object headers mixes two variables into startup measurements.

## 16. Common Measurement Mistakes

| Mistake | Why Results Are Skewed | Fix |
|---|---|---|
| Comparing two runs with different `-Xmx` | Heap capacity alters GC and live set | Keep `-Xms`/`-Xmx` identical |
| Looking only at RSS | RSS includes heap, native, metaspace, stacks, and code cache | Also measure heap used/live set and native memory |
| Looking only at GC count | GC count omits pause duration/CPU/latency | Compare GC count, GC time, pauses, and p99 |
| Running only once | JIT, OS caches, and machine load add noise | Multiple forks/runs and alternating A/B order |
| Using non-representative workload | Fails to match production object distribution | Replay traffic or use anonymized realistic datasets |
| Enabling JFR on only one side | Instrumentation changes overhead | Use identical recording settings or separate non-JFR benchmark runs |
| Taking histograms under peak load | Command can cause pauses/GC and skew measurements | Run in staging or controlled measurement windows |
| Treating JFR allocation samples as exact counts | Allocation samples are sampled | Use JMH allocation profiler/appropriate metrics for bytes/op |
| Assuming object count drops | Compact headers do not eliminate objects | Distinguish object count from allocation bytes |
| Treating SPECjbb numbers as an SLA | Different workload and hardware | Measure your own application |
| Setting flag without checking actual runtime | Service may run a different JDK | Check `java --version`, command line, and VM flags |
| Adding experimental unlock flag on Java 25 | Unnecessary for a product option | Use only `-XX:+UseCompactObjectHeaders` |

## 17. Acceptance Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| COH-01 | Verify Java runtime is Java 25 | Exact JDK vendor/build selected |
| COH-02 | Check default flag state on JDK 25 | `UseCompactObjectHeaders` is disabled by default |
| COH-03 | Launch with `-XX:+UseCompactObjectHeaders` | JVM enables compact layout |
| COH-04 | Launch with `-XX:-UseCompactObjectHeaders` | JVM uses standard layout |
| COH-05 | Confirm experimental unlock not needed | Product flag works directly on JDK 25 |
| COH-06 | Compare header layout using compatible JOL | Compact header is smaller per HotSpot layout |
| COH-07 | Compare histogram under same workload | Instance counts per class are comparable |
| COH-08 | Run JMH with `-prof gc` | Collects allocation bytes/op and GC metrics |
| COH-09 | Run identical workload A/B | Differs only in Compact Object Headers flag |
| COH-10 | Compare heap live set after same phase | Comparable live set measurements obtained |
| COH-11 | Compare allocation rate | Distinguishes bytes/s from object count/s |
| COH-12 | Compare GC count and GC time | Data on GC frequency and cost collected |
| COH-13 | Compare p50/p95/p99 and throughput | Application-level impact determined |
| COH-14 | Test lock/identity hash paths | No unexplained regressions |
| COH-15 | Check class count | Safely below the 4-million-class limit |
| COH-16 | Test agents/profilers/native libraries | All observability components compatible |
| COH-17 | Check custom `jlink` image if used | Properly configured CDS archive generated |
| COH-18 | Repeat multiple times and alternate A/B order | Results stable and independent of run order |
| COH-19 | Verify JDK 27 if migrating | Understand default-on behavior and set explicit flags during benchmarks |
| COH-20 | Compile rollout report | Clear benefits, risks, scope, and rollback plan |

## 18. Comprehensive Practice Exercises

### Exercise A — Inspect a Small Class's Layout

Create a `Node` class with one primitive field and one reference field. Use a JDK 25–compatible JOL version to print layouts with the flag off and on. Record header, field offsets, object size, and alignment. Explain why raw header savings do not always equal the rounded object size reduction.

### Exercise B — Measure Allocation Bytes/Op

Use JMH to create a graph of many small nodes. Run baseline and treatment with identical heap, collector, warm-up, measurement, and fork counts. Record `gc.alloc.rate.norm`, `gc.alloc.rate`, throughput, and GC count/time. Explain why node count per operation stays constant while bytes/op drops.

### Exercise C — Measure a Real Service

Run the same application version with `-XX:-UseCompactObjectHeaders` and `-XX:+UseCompactObjectHeaders`. Replay identical traffic in staging. Record heap live set, allocation rate, GC pauses, CPU, RSS, throughput, and p95/p99. Repeat at least three times in alternating order.

### Exercise D — Analyze a Low-Benefit Workload

Create a workload processing large payloads in `byte[]` or direct buffers. Compare it against a workload with many small nodes/DTOs. Explain why header share of total footprint differs.

### Exercise E — Check Compatibility Limits

Run tests with your active agents/profilers and frameworks. Confirm no component depends on internal layout. Check class count if the application uses proxies or dynamic code generation.

### Exercise F — Write a Rollout Decision

From measured data, recommend enabling or keeping disabled on JDK 25. The report must include:

- Changes in live set and allocation bytes/op.
- Changes in GC count, pauses, and CPU.
- Throughput, p95/p99, and error rate.
- Impact on RSS/container memory.
- Tested frameworks, agents, and collectors.
- Rollout scope, monitoring thresholds, and rollback via the disable flag.

## 19. Self-Assessment Questions

1. What metadata types does HotSpot's object header store?
2. From how many bits to how many bits do Compact Object Headers shrink the header?
3. Why does raw header savings not always equal actual object size reduction?
4. How do Compact Object Headers differ from Compressed OOPs?
5. Why do workloads with many small objects typically benefit more than workloads with a few large arrays?
6. Why does the number of allocated objects not drop automatically when compact headers are enabled?
7. Which flag enables the feature in JDK 25, and what is its default state?
8. Why should benchmarks explicitly specify both enable and disable flags?
9. What does `gc.alloc.rate.norm` tell you, and how does it differ from allocation count?
10. Why might RSS not shrink even when the heap live set shrinks?
11. Which GC metrics besides GC count should be measured?
12. Why are JFR allocation samples not an exact counter?
13. Why is a JMH microbenchmark insufficient by itself for a rollout decision?
14. What is the loaded class limit when using compact headers?
15. Why must profilers, agents, and native libraries be verified?
16. How does JDK 27 change the default for Compact Object Headers?
17. Why should lock-heavy paths and identity hashing be tested?
18. When does a custom `jlink` image need its own CDS archive?

**Completion Criteria:** you can enable/disable Compact Object Headers on Java 25, design reproducible A/B measurements, explain changes across object layout, heap live set, allocation bytes, and GC, and make decisions grounded in throughput, latency, and resource usage of real applications.

## 20. Official References

- [OpenJDK JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519)
- [OpenJDK JEP 450 — Compact Object Headers (Experimental, JDK 24 history)](https://openjdk.org/jeps/450)
- [Oracle Java SE 25 — Garbage Collection Tuning Guide: Other Considerations / Compact Object Headers](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html)
- [Oracle Java SE 25 — Consolidated Release Notes: UseCompactObjectHeaders Is a Product Option](https://www.oracle.com/java/technologies/javase/25all-relnotes.html)
- [Inside.java — Performance Improvements in JDK 25](https://inside.java/2025/10/20/jdk-25-performance-improvements/)
- [OpenJDK JEP 534 — Compact Object Headers by Default (JDK 27)](https://openjdk.org/jeps/534)
- [Oracle JDK 27 Release Notes — Compact Object Headers Are Enabled by Default](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JMH — Java Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/)
- [JOL — Java Object Layout](https://openjdk.org/projects/code-tools/jol/)

**Key Point:** Compact Object Headers shrink per-object metadata, not object counts or payloads. To prove value, measure object layout, live set, allocation bytes/op, GC, and end-to-end performance together. On Java 25, enable with the product flag and always compare against a baseline with the flag explicitly disabled; positive results must be confirmed on real workloads and runtimes.
