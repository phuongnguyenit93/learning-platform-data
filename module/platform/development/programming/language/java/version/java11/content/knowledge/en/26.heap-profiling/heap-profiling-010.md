# Correlating Sample Data with Heap, GC, and Application Load — Heap Profiling in Java 11+

## 1. Problem to Solve

When a Java service shows signs of rising memory or latency, **allocation samples**, **heap usage**, **garbage collection (GC)**, and **application load** answer different questions. Looking only at a rising heap chart or seeing many allocation events is **not enough to conclude a memory leak**.

This lesson builds a method to correlate all four sources along the **same timeline**:

- **Allocation profiling:** which threads, classes, methods, or stack traces are allocating many objects? Samples reflect observation points under JFR policy, not an inventory of every object.
- **Heap:** how does used memory change; does it drop after GC; does the heap floor after comparable GCs climb under steady load?
- **GC:** what are collection frequency, heap before/after GC, pause duration, and impact on CPU/latency?
- **Application load:** are requests/s, operations/s, concurrency, payload size, p95/p99 response latency, retry/error rates, and request mix fluctuating?

**Goal:** distinguish *load-driven allocation growth* from an *allocation regression*, *GC pressure*, and *object retention/leak*. We use **JDK Flight Recorder (JFR)**, public `jdk.jfr` and `java.lang.management` APIs, and JDK Mission Control (JMC), all still applicable in current JDKs. Programming examples are **Java 11+ compatible** and do not rely on legacy APIs or tools.

## 2. Three Key Measurements That Must Not Be Equated

### 2.1. Allocation Samples Measure Creation Pressure, Not Live Objects

A program can allocate millions of temporary objects per minute. After GC, most may already be dead. Allocation analysis tells you **where objects are created and how fast**, but does not by itself tell you **which objects remain reachable**, so it is not a direct measure of live heap.

Depending on the event type, a sample may include class, thread, stack trace, and byte fields. You cannot assert:

```text
1 allocation sample == 1 object created.
1000 samples == 1000 live objects.
sum of any allocationSize fields == exact heap allocated bytes.
```

These assertions are usually false because of **sampling strategies**, TLAB refills, sample weights, and event differences. When you need a quantitative allocation rate, use an appropriate **estimation model** or direct meter rather than merely counting events.

### 2.2. Heap Used and Live Set Differ

`MemoryMXBean.getHeapMemoryUsage()` returns a `MemoryUsage` containing:

| Field | Meaning |
| --- | --- |
| `used` | Heap bytes currently used by the JVM at snapshot time |
| `committed` | Heap bytes committed by the JVM, which may exceed `used` |
| `max` | Heap limit if known by the runtime |
| `init` | Initial heap size configured/requested by the JVM |

**`used` is not the byte count of objects that will live forever.** It includes garbage eligible to be reclaimed at the next GC. Heap typically climbs during allocation and drops sharply when GC completes, forming a **sawtooth** curve.

To examine retention, you normally observe comparable **heap-after-GC** points across multiple cycles, combined with live-object analysis and reference chains holding objects. Two `used` snapshots taken at different points within a GC cycle can mislead.

**`committed` is not live heap**, and process RSS is not just the Java heap either: metaspace, code cache, native/direct buffers, thread stacks, and JNI use memory outside the heap.

### 2.3. GC Activity Has Impact Yet Is Not Automatically a Bug

GC events help distinguish fast allocation creating temporary garbage from growing retained heap. Observe:

- GC count/rate per window.
- Heap before/after GC from appropriate events.
- Pause times, max pause, pause-time fraction, p95/p99 latency.
- Collector/phase: young, mixed, full, concurrent... each has different duration contracts.

**Do not sum all GC event durations and call the total stop-the-world pause time.** Concurrent phases can span considerable wall-clock time without pausing the application for the entire duration. To compute pause fraction, use the collector's proper pause metrics/event fields.

More frequent GC when requests/s increase can be completely normal. Normalize by load and check impact on latency or throughput.

## 3. Useful Events for Heap Profiling

JFR event types must be verified against the **specific runtime and JFR configuration**. Java 11 and modern JDKs support the following data sources, though default enablement varies by vendor/version:

| Event / API Name | Contents | Limitations |
| --- | --- | --- |
| `jdk.ObjectAllocationInNewTLAB` | Allocation point tied to a new TLAB, class/stack/size per schema | Does not record every object allocated inside the TLAB |
| `jdk.ObjectAllocationOutsideTLAB` | Allocation point outside TLAB | Do not sum counts to infer total objects |
| `jdk.GarbageCollection` | GC event, name/cause/duration depending on GC | Do not use total duration as pause time |
| `jdk.GCHeapSummary` | Heap snapshots around before/after GC | Match by GC ID and before–after phase |
| `jdk.CPULoad` | Sampled CPU load | Very short recordings may have count 0 |
| `jdk.ThreadAllocationStatistics` | Per-thread allocation figures per periodic/chunk settings | Does not represent every allocation |
| `jdk.ObjectAllocationSample` if supported by runtime | Sampled allocation event, may have `objectClass` and `weight` | Do not assume present in **every Java 11** |
| `MemoryMXBean` | Heap `used/committed/max` | Snapshot is not necessarily post-GC |
| `GarbageCollectorMXBean` | GC collection count/time depending on runtime | Does not replace JFR pause attribution |
| Application metrics/custom JFR events | RPS, operations, phases, payloads, p95 | Provide explicit denominators, intervals, and cardinality |

### 3.1. TLAB Sampling Differs from `ObjectAllocationSample`

With `jdk.ObjectAllocationInNewTLAB` and `jdk.ObjectAllocationOutsideTLAB`, an event is recorded at an **allocation observation point** per JVM mechanics. A single TLAB can hold many allocations, so one event does not correspond to every object.

On JDKs with `jdk.ObjectAllocationSample`, the `weight` field is a **relative sample weight**; summing weights by class/thread/stack can estimate allocation pressure under that event's model. Do not mix `weight` with `allocationSize` or `tlabSize` from other event types as if they shared identical semantics.

**Compatibility:** never assert `jdk.ObjectAllocationSample` definitely exists with a specific schema across all Java 11 vendors and updates. Inspect actual event types via `FlightRecorder.getFlightRecorder().getEventTypes()` or file metadata/summary before using. The Java 11 demo below uses **the two TLAB events**, verified thoroughly.

### 3.2. Absence of Events Does Not Mean the Phenomenon Did Not Occur

A very short recording may have zero `jdk.CPULoad` events due to its sampling period. A phase with few allocations may have zero allocation samples. That **does not prove CPU was idle or zero allocations occurred**.

Before concluding, ask:

1. Does the event type exist on this runtime?
2. Was the recording actually running during the observation window?
3. Was the event enabled with `enabled=true` and an appropriate threshold/period?
4. Were events misfiltered by type, thread, category, or timestamp?
5. Was the workload long and active enough for meaningful samples?

## 4. Correlating Along the Same Timeline

A solid approach is dividing time into **labeled windows**, such as baseline, warm-up, load ramp, steady high load, and recovery:

```text
Timeline:      T0         T1          T2          T3
               |----------|-----------|-----------|
Application    baseline   ramp-up     high load   recovery
RPS            low        rising      high        falling
Alloc samples  . .        .::::       ::::::::    . .
Heap used      /\/\       /\/\/\      /\/\/\/\/\  /\/
GC events      |          ||          ||||        |
p95 latency    30 ms      35 ms       60 ms       30 ms
```

This is **illustrative data**, not real benchmark output. On a single timeline, we can check whether GC/heap changes occurred within the same high-load window.

### 4.1. Recommended Calculations

Suppose a window lasts `T` seconds:

```text
Throughput                 = completedOperations / T
Estimated allocation rate  = estimatedAllocatedBytes / T
Estimated bytes/operation  = estimatedAllocatedBytes / completedOperations
GCs/minute                 = GCCount * 60 / T
GC pause fraction          = sumOfMeasuredStopTheWorldPauses / T
```

Denominator units must stay consistent. Byte figures derived from sampling must be labeled **estimated** and computed with an appropriate weight/model—never by substituting `sampleCount * assumed_size`. When computing bytes per request, distinguish accepted, completed, and retried requests as well as payload types.

### 4.2. Only Comparable Windows Are Trustworthy

A system serving 50 requests/s cannot have its raw allocation bytes/s compared directly against 500 requests/s and declared a regression. Keep equivalent:

- JDK version/vendor, heap size, GC algorithm.
- JFR event enablement, period, threshold, stack traces, and byte estimation method.
- Window duration, warm-up/JIT state.
- Request mix, payload size, concurrency, traffic, retries.
- SLOs: p95/p99 latency, error/timeout rates.

If differences are intentional, **document them explicitly** and normalize per operation appropriately.

### 4.3. Use Accurate Timestamps Without Assuming Causation

JFR events carry `Instant`; application metrics should specify timezone/clock offsets clearly. When analyzing multiple processes, account for clock synchronization and timezones.

Simultaneous increases in GC, p95, and allocation **show correlation**, not which caused which. Formulate hypotheses, inspect stack traces, add metrics, and test controlled changes.

## 5. Distinguishing Allocation Pressure from Object Retention

| Phenomenon | Allocation Rate | Post-GC Heap | GC / Load | Initial Interpretation |
| --- | --- | --- | --- | --- |
| Normal traffic increase | Scales with RPS | Flat | GC scales with operations | Temporary objects, not a leak |
| Post-deploy regression | Bytes/op rises at steady RPS | May stay flat | GC/CPU rises | Code creating unnecessary objects |
| Unbounded retention/cache | May rise or not | Heap floor climbs steadily | Old/mixed collections worsen | Find retaining path |
| Valid cache warm-up | High initially | Rises then stabilizes | GC shifts during startup | Not a leak if cache is bounded |
| CPU or I/O bottleneck | May stay unchanged | Flat | p95 rises | Check CPU, locks, network, downstream |
| RSS rises while heap stays flat | May stay unchanged | Flat | GC fairly steady | Check native/off-heap memory |

**Do not diagnose a memory leak** solely from sample counts, heap peaks, or GC counts. A stronger retention signal is **steadily rising heap-after-GC** under valid comparable conditions, then confirmed via live objects and references.

### 5.1. Why One Heap Snapshot Is Insufficient

Suppose `heapUsedAfter` at the end of a phase rises. That could be because GC had not occurred yet, because of valid cache warm-up, or because objects remained retained. You must inspect a sequence of appropriate GCs and load states.

With concurrent collectors, before/after GC boundaries are also subtle. Never force `System.gc()` in production just to obtain a "post-GC" reading, because a full/old GC or heap census can cause pauses and ruin the latency data you are trying to measure.

## 6. Preparing a JFR Recording to Collect Data

An illustrative `jcmd` workflow for a running JVM:

```bash
jcmd -l
jcmd 12345 JFR.start name=heapcheck settings=profile duration=120s filename=heapcheck.jfr
jcmd 12345 JFR.check
```

Replace PID `12345` with the real PID; relative `filename` paths resolve in the target process's environment. Inside containers, verify PID namespaces, disk mounts, and file permissions.

Once the recording completes:

```bash
jfr summary heapcheck.jfr
jfr metadata heapcheck.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary heapcheck.jfr
```

`profile.jfc` usually enables more data than `default.jfc` and can incur higher overhead. Enable **for a bounded duration**, monitoring file size, sampling cost, and data sensitivity. Never turn on heavy heap statistics/old-object analysis on latency-sensitive systems without understanding the overhead.

### 6.1. Enabling Specific Events via the Java API

```java
// Illustrative snippet; requires importing Recording and Configuration.
// Section 8 has the complete start/stop/dump program.
Recording r = new Recording(Configuration.getConfiguration("profile"));
r.enable("jdk.ObjectAllocationInNewTLAB").withStackTrace();
r.enable("jdk.ObjectAllocationOutsideTLAB").withStackTrace();
r.enable("jdk.GCHeapSummary");
r.enable("jdk.GarbageCollection");
r.enable("jdk.CPULoad");
```

Not every JFR event type has an immutable schema or default setting. Newer JDKs may favor `jdk.ObjectAllocationSample` with different weights. Always inspect runtime metadata rather than lumping every `jdk.ObjectAllocation*` event into one quantitative count.

## 7. Custom JFR Markers Tying Application Load to the Sampling Timeline

To segment JFR data meaningfully, emit a custom event spanning each workload phase:

```java
@Name("lesson.LoadPhase")
@Label("Load phase")
@Category({"Learning", "Heap"})
public static class LoadPhase extends Event {
    public String phase;
    public long operations;
    public long requestedPayloadBytes;
    public long heapUsedBefore;
    public long heapUsedAfter;
    public long gcCountBefore;
    public long gcCountAfter;
    public int retainedArrays;
}
```

This is a **nested-class snippet**; the full program includes imports.

Exact meaning of fields:

| Field | Meaning | What It Is Not |
| --- | --- | --- |
| `phase` | Baseline/transient/retained, window classification | Absolute timestamp |
| `operations` | Operations counted by code | Number of JVM objects created |
| `requestedPayloadBytes` | Total array payload size intentionally requested by code | Exact bytes actually allocated by the JVM |
| `heapUsedBefore/After` | `MemoryMXBean` snapshot at phase start/end | Heap after full GC |
| `gcCountBefore/After` | Total GC count from supported management beans | Total pause time |
| `retainedArrays` | Arrays intentionally held via strong refs in the demo | Total live objects in the JVM |

Use `begin()`/`end()` for phase markers. When reading `RecordedEvent.getStartTime()`/`getEndTime()`, allocation events whose timestamps fall inside that window can be assigned to the phase. Never put high-cardinality status/text values or user secrets into custom events.

## 8. Complete Java 11 Program: Transient vs Retained and GC Correlation

The demo below runs fully on JDK 11+ with JFR, requiring no network or external dependencies.

- **transient** phase: creates **24,000 4,096-byte arrays**, retaining almost none long-term.
- **retained** phase: creates **512 8,192-byte arrays**, keeping **256** in a static `List`.
- Records heap/GC snapshots and operation counts per phase.
- Reads JFR and asserts 2 phase markers with expected names, fields, and ordering.
- Counts both TLAB-related event types **separately from `ObjectAllocationSample`** per phase.
- Counts GC and `GCHeapSummary` events; **does not require exact sample/GC counts** across runtimes.

### 8.1. Create File `HeapLoadCorrelationDemo.java`

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;
import jdk.jfr.Category;
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class HeapLoadCorrelationDemo {
    @Name("lesson.LoadPhase")
    @Label("Load phase")
    @Category({"Learning", "Heap"})
    public static class LoadPhase extends Event {
        public String phase;
        public long operations;
        public long requestedPayloadBytes;
        public long heapUsedBefore;
        public long heapUsedAfter;
        public long gcCountBefore;
        public long gcCountAfter;
        public int retainedArrays;
    }

    static final List<byte[]> RETAINED = new ArrayList<>();
    static volatile byte[] lastTransient;

    static long usedHeap() {
        return ManagementFactory.getMemoryMXBean()
                .getHeapMemoryUsage().getUsed();
    }

    static long collections() {
        long total = 0;
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            if (gc.getCollectionCount() >= 0) {
                total += gc.getCollectionCount();
            }
        }
        return total;
    }

    static void runPhase(String name, int count, int payloadSize, boolean retain)
            throws Exception {
        LoadPhase phase = new LoadPhase();
        phase.phase = name;
        phase.operations = count;
        phase.requestedPayloadBytes = (long) count * payloadSize;
        phase.heapUsedBefore = usedHeap();
        phase.gcCountBefore = collections();

        phase.begin();
        for (int i = 0; i < count; i++) {
            byte[] data = new byte[payloadSize];
            data[0] = (byte) i;
            if (retain && (i % 2 == 0)) {
                RETAINED.add(data);
            } else {
                lastTransient = data;
            }
        }
        Thread.sleep(150);
        phase.end();

        phase.heapUsedAfter = usedHeap();
        phase.gcCountAfter = collections();
        phase.retainedArrays = RETAINED.size();
        phase.commit();
    }

    static boolean inWindow(Instant when, RecordedEvent phase) {
        return !when.isBefore(phase.getStartTime()) &&
                !when.isAfter(phase.getEndTime());
    }

    static boolean isTlabSample(RecordedEvent event) {
        String name = event.getEventType().getName();
        return name.equals("jdk.ObjectAllocationInNewTLAB") ||
               name.equals("jdk.ObjectAllocationOutsideTLAB");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("output directory");
        }
        Path output = Path.of(args[0], "heap-load.jfr");

        try (Recording r =
                new Recording(Configuration.getConfiguration("profile"))) {
            r.enable(LoadPhase.class).withoutStackTrace();
            r.enable("jdk.ObjectAllocationInNewTLAB").withStackTrace();
            r.enable("jdk.ObjectAllocationOutsideTLAB").withStackTrace();
            r.enable("jdk.GCHeapSummary");
            r.enable("jdk.GarbageCollection");
            r.enable("jdk.CPULoad");
            r.setMaxSize(32L * 1024 * 1024);

            r.start();
            runPhase("transient", 24000, 4096, false);
            runPhase("retained", 512, 8192, true);
            r.stop();
            r.dump(output);
        }

        List<RecordedEvent> all = RecordingFile.readAllEvents(output);
        List<RecordedEvent> phases = all.stream()
                .filter(e -> e.getEventType().getName()
                        .equals("lesson.LoadPhase"))
                .sorted(Comparator.comparing(RecordedEvent::getStartTime))
                .collect(Collectors.toList());

        if (phases.size() != 2) {
            throw new AssertionError(
                    "Expected 2 phase markers, got " + phases.size());
        }
        RecordedEvent transientPhase = phases.get(0);
        RecordedEvent retainedPhase = phases.get(1);

        boolean phaseNamesCorrect =
                transientPhase.getString("phase").equals("transient") &&
                retainedPhase.getString("phase").equals("retained");
        boolean payloadPlanCorrect =
                transientPhase.getLong("requestedPayloadBytes")
                        == 24000L * 4096 &&
                retainedPhase.getLong("requestedPayloadBytes")
                        == 512L * 8192;
        boolean countsCorrect =
                transientPhase.getLong("operations") == 24000L &&
                retainedPhase.getLong("operations") == 512L &&
                transientPhase.getInt("retainedArrays") == 0 &&
                retainedPhase.getInt("retainedArrays") == 256;
        boolean timesCorrect =
                transientPhase.getDuration().toNanos() > 0 &&
                retainedPhase.getDuration().toNanos() > 0 &&
                !retainedPhase.getStartTime()
                        .isBefore(transientPhase.getEndTime());
        boolean heapSnapshotsValid =
                transientPhase.getLong("heapUsedBefore") >= 0 &&
                transientPhase.getLong("heapUsedAfter") >= 0 &&
                retainedPhase.getLong("heapUsedBefore") >= 0 &&
                retainedPhase.getLong("heapUsedAfter") >= 0;

        if (!(phaseNamesCorrect && payloadPlanCorrect &&
                countsCorrect && timesCorrect && heapSnapshotsValid)) {
            throw new AssertionError("JFR phase fields/timestamps mismatch");
        }

        long tlabTransient = all.stream()
                .filter(HeapLoadCorrelationDemo::isTlabSample)
                .filter(e -> inWindow(e.getStartTime(), transientPhase))
                .count();
        long tlabRetained = all.stream()
                .filter(HeapLoadCorrelationDemo::isTlabSample)
                .filter(e -> inWindow(e.getStartTime(), retainedPhase))
                .count();
        long gcEvents = all.stream()
                .filter(e -> e.getEventType().getName()
                        .equals("jdk.GarbageCollection"))
                .count();
        long heapSummaryEvents = all.stream()
                .filter(e -> e.getEventType().getName()
                        .equals("jdk.GCHeapSummary"))
                .count();

        System.out.println("phase markers: " + phases.size());
        System.out.println("phase names correct: " + phaseNamesCorrect);
        System.out.println("payload plan correct: " + payloadPlanCorrect);
        System.out.println("operation/retention fields correct: " + countsCorrect);
        System.out.println("phase timestamps ordered: " + timesCorrect);
        System.out.println("heap snapshots valid: " + heapSnapshotsValid);
        System.out.println("retained arrays held: " + RETAINED.size());
        System.out.println("JFR file nonempty: " + (Files.size(output) > 0));
        System.out.println("TLAB-related samples during transient phase: "
                + tlabTransient);
        System.out.println("TLAB-related samples during retained phase: "
                + tlabRetained);
        System.out.println("GC events: " + gcEvents);
        System.out.println("GC heap summary events: " + heapSummaryEvents);
    }
}
```

### 8.2. How to Compile/Run

Linux/macOS:

```bash
mkdir -p jfr-heap-output
javac --release 11 -encoding UTF-8 HeapLoadCorrelationDemo.java
java -Xms32m -Xmx64m HeapLoadCorrelationDemo jfr-heap-output
jfr summary jfr-heap-output/heap-load.jfr
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path .\jfr-heap-output
javac --release 11 -encoding UTF-8 HeapLoadCorrelationDemo.java
java -Xms32m -Xmx64m HeapLoadCorrelationDemo .\jfr-heap-output
jfr summary .\jfr-heap-output\heap-load.jfr
```

`-Xms32m -Xmx64m` is a **lab configuration** to stimulate GC, not a recommended heap size for production. The program avoids `System.gc()` because forcing GC distorts the timing data being observed.

### 8.3. Tested Stdout

**The first eight lines assert fixture correctness:**

```text
phase markers: 2
phase names correct: true
payload plan correct: true
operation/retention fields correct: true
phase timestamps ordered: true
heap snapshots valid: true
retained arrays held: 256
JFR file nonempty: true
```

**The next four lines have runtime-dependent counts. One actual run:**

```text
TLAB-related samples during transient phase: 329
TLAB-related samples during retained phase: 12
GC events: 7
GC heap summary events: 14
```

**Do not hardcode 329/12/7/14** as expected outputs across runs. Those counts can change with JDK/vendor, GC, heap size, CPU speed, JIT, TLABs, or scheduling. Accurate measurement requires proper methodology and sufficient duration.

`jfr summary` in one run identified 2 `lesson.LoadPhase` events, 7 `jdk.GarbageCollection` events, 14 `jdk.GCHeapSummary` events, and multiple TLAB-related samples. `jdk.CPULoad` count can be **0** in a very short recording; never interpret that as an idle CPU.

### 8.4. Meaning of the Program

- `phase markers: 2`: the file contains both transient and retained windows.
- `payload plan correct`: application fields hold the exact `24000*4096` and `512*8192` **requested payload bytes**, excluding object headers and auxiliary allocations.
- `retained arrays held: 256`: strong references in the static `List` still retain 256 arrays; this does not claim to be the entire JVM live heap.
- `heap snapshots valid`: `heapUsed` from `MemoryMXBean` is valid, yet the test **does not assert `heapUsedAfter > heapUsedBefore`**, because GC may occur in between.
- The two sample counts are **counts of events of the two TLAB types filtered by phase timestamps**. They are not total object/byte counts.
- GC counts indicate GC activity occurred during the recording. To analyze pauses, inspect actual pause metrics rather than arbitrarily summing event durations.

In source, `lastTransient` is a volatile reference to the latest array so allocation work remains observable in the demo; `RETAINED` strongly holds arrays across phases. Do not adopt this load-generation trick as real application code.

## 9. Reading JFR Files and Correlating in JDK Mission Control

Once `heap-load.jfr` exists, use the CLI:

```bash
jfr summary jfr-heap-output/heap-load.jfr
jfr metadata jfr-heap-output/heap-load.jfr
jfr print --events lesson.LoadPhase jfr-heap-output/heap-load.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary jfr-heap-output/heap-load.jfr
jfr print --events jdk.ObjectAllocationInNewTLAB,jdk.ObjectAllocationOutsideTLAB jfr-heap-output/heap-load.jfr
```

`jfr summary` shows event type counts and sizes; `jfr metadata` reveals the actual schema; `jfr print --events` helps inspect a narrow set of events. Do not dump entire production `.jfr` files to the console, as they may contain stack traces, paths, and sensitive data.

In JMC (tab names may vary by version):

1. Open the `.jfr` file and locate **Memory / Allocations** (or Event Browser).
2. Inspect top classes, threads, allocation stack traces, and sampling types.
3. Inspect **Memory / Garbage Collections**, GC pauses, and heap usage before/after.
4. If the recording is long enough, compare CPU load/CPU method samples.
5. Place application load phases and operation/request metrics on the same timeline.
6. Compare baseline/peak/recovery with traffic mix; never compare two windows of different lengths and call the difference a regression.

### 9.1. Avoiding Misreading Event Schemas

When supporting multiple JDKs:

```java
// Snippet: RecordedEvent event was read from the file.
if (event.hasField("objectClass")) {
    jdk.jfr.consumer.RecordedClass clazz =
            event.getClass("objectClass");
    if (clazz != null) {
        System.out.println(clazz.getName());
    }
}
if (event.hasField("weight")) {
    long sampleWeight = event.getLong("weight");
    // Interpret according to the exact event type and sampling model.
}
```

This is **illustrative code, not standalone**. `hasField`/`getFields` provides safe inspection when event schemas may differ. Never add `weight` from `ObjectAllocationSample` to `allocationSize` from a TLAB event.

For large files, avoid `RecordingFile.readAllEvents` because it builds a `List` retaining every event; instead loop with `RecordingFile.hasMoreEvents()/readEvent()` to aggregate into buckets and free memory.

## 10. Interpreting Typical Scenarios

### 10.1. High Traffic, Rising Allocation and GC, Stable Post-GC Heap

This may simply be **load-proportional allocation pressure**, not a leak. Check bytes/request, top allocation stacks, and GC pauses relative to your latency budget. If code makes many temporary copies/buffers, optimize after profiling identifies hotspots; do not switch collectors before gathering evidence.

### 10.2. Flat RPS Yet Rising Bytes/Operation After a Deploy

Suspect an **allocation regression**: an endpoint creating more temporary `String`s, boxing, DTOs, buffers, or retries. Use JFR stack traces and per-endpoint metrics, compare both builds under matched workloads, and test a code fix.

### 10.3. Steadily Rising Post-GC Heap Floor

Possible **object retention**, though still distinguish valid cache warm-up and request backlogs. Inspect ownership, eviction policies, thread-local objects, unbounded collections, session buffers, and retaining paths to GC roots. When necessary, use approved heap dumps/live-object tools. Heap statistics or heap dumps can cause pauses, memory pressure, and expose sensitive data.

### 10.4. Stable Heap Yet Rising RSS

Inspect direct buffers, native memory, metaspace, code cache, thread stacks, JNI, and container RSS. Use `BufferPoolMXBean`/Native Memory Tracking as configured; a heap-only profile cannot prove a native leak.

### 10.5. Poor Latency Yet Few Allocation Samples

Do not automatically blame the heap. Inspect CPU scheduling, locks, I/O, downstream latency, thread pool saturation, retry amplification, and request tracing. Sparse sampling during a short window can also explain low sample counts.

## 11. Illustrative Table Showing How to Normalize

Suppose two 60-second windows share identical JFR settings and request mix:

| Metric (hypothetical) | Baseline | High Load |
| --- | ---: | ---: |
| Completed operations | 6,000 | 18,000 |
| Throughput | 100 ops/s | 300 ops/s |
| Estimated allocation | 120 MiB/s | 360 MiB/s |
| Estimated allocation per operation | ~1.2 MiB | ~1.2 MiB |
| GC count | 4 | 12 |
| Post-GC heap | 500 MiB | 510 MiB |
| p95 latency | 40 ms | 45 ms |

**The numbers above are hypothetical examples**, not output from the Java code in Section 8. When bytes/op stay constant, post-GC heap stays nearly flat, and RPS triples, seeing total allocation/s and GC count triple can be completely expected.

If 60 seconds saw **0.3 seconds of properly measured stop-the-world pauses**, pause fraction = `0.3/60 = 0.005 = 0.5%`. Do not deduce that p99 latency only rises by 0.5%: pauses are not distributed uniformly.

If RPS stays steady while estimated bytes/operation climbs sharply, suspect a regression; if the post-GC heap floor climbs steadily, investigate retention. **Conclusions must combine multiple metrics, never just a single column.**

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating sample count as object count | Breaks the sampling model | Use schema-appropriate weights/metrics |
| Treating sum of sample `allocationSize` as exact allocated bytes | Ignores TLABs and sample bias | Compute proper estimates or use complementary meters |
| Mixing `ObjectAllocationSample` and TLAB counts | Two different sampling schemes | Keep event types separate |
| Seeing no `CPULoad` means CPU=0 | Short recording/periodic event not yet emitted | Record longer, check system metrics |
| High heap used = leak | Garbage may simply await GC | Compare heap-after-GC across cycles |
| Heap committed = live set | Committed is capacity | Check used/live evidence |
| High GC count = bug | High load can legitimately drive GC | Normalize by operations and pause budget |
| Total GC duration = STW pause | Concurrent GC does not pause the whole app | Use proper pause fields |
| Rising RSS = heap leak | Includes off-heap/native | Monitor heap and native separately |
| Comparing samples across different JDKs/templates | Sampling policies differ | Standardize environment or document differences |
| Comparing raw bytes/s when RPS differs | Unnormalized for load | Use bytes/op and request mix |
| Skipping warm-up | Startup caches/JIT skew data | Analyze steady state |
| Forcing `System.gc` in benchmarks | Artificial GC alters latency | Do not force GC routinely |
| Leaving Heap Statistics always on | Can cause heavy GC/overhead | Enable selectively for investigation |
| Treating `.jfr` as a transaction log | Sampling/filtering/retention lack audit guarantees | Use durable audit logs |
| Ignoring timezones | Misassigns events to phases | Use `Instant`/UTC and clock sync |
| Recording tokens/PII in JFR | Data leak | Record only permitted metadata |
| Loading oversized files wholly into RAM | OOM and memory pressure | Stream with `RecordingFile` |
| Inferring causation from matching timestamps | Mere correlation | Test controlled changes |

## 13. Checklist for Production or CI

- [ ] JDK/runtime, GC algorithm, heap limits, and JFR settings are explicitly recorded.
- [ ] Event types and schemas verified with `jfr summary/metadata` or the JFR API.
- [ ] TLAB events, `ObjectAllocationSample`/weight, and measured bytes kept distinct.
- [ ] Application throughput, concurrency, request mix, and p95/p99 captured in the same window.
- [ ] Baseline, load ramp, steady-state, and recovery windows included where applicable.
- [ ] Compare allocation per operation, not merely raw sample counts.
- [ ] Compare heap-after-GC across multiple equivalent cycles.
- [ ] Distinguish GC duration, pauses, concurrent work, and CPU utilization.
- [ ] Bound profiling duration, file size, and stack-trace overhead.
- [ ] Avoid forcing full/old GCs for production metrics unless necessary.
- [ ] If retention is suspected, confirm live objects and retaining paths.
- [ ] Test canaries/code fixes under controlled load before finalizing root cause.
- [ ] `.jfr` files stored/anonymized/retained per policy, free of secrets.

## 14. Self-Check Exercises

**1.** Allocation rate triples when throughput triples; does that prove a leak?  
**Answer:** No. Check bytes/operation, post-GC heap, and latency.

**2.** Why does `jdk.ObjectAllocationInNewTLAB` not count every object?  
**Answer:** Many allocations are served within a single TLAB; these are sampling/refill observation points, not a log of every object.

**3.** Can you sum `ObjectAllocationSample#weight` with `OutsideTLAB#allocationSize` and call it total bytes?  
**Answer:** No, because their semantics and sampling methods differ.

**4.** Is `MemoryMXBean.getHeapMemoryUsage().getUsed()` at the end of a phase the live set?  
**Answer:** Not necessarily, as no GC may have occurred right before it.

**5.** Does a short JFR recording lacking `jdk.CPULoad` mean the CPU was idle?  
**Answer:** No; the periodic event may simply not have fired yet.

**6.** When suspecting a leak, is viewing only top allocation stacks enough?  
**Answer:** No. You must check surviving objects, retaining references, and the heap-after-GC trend.

**7.** Why does the demo program need two custom phase markers?  
**Answer:** To align sampling, heap, and GC data with the transient and retained phases on the same timeline.

**8.** When heap stays flat while RSS rises, what should you inspect?  
**Answer:** Native/off-heap buffers, thread stacks, metaspace, code cache, and process/container metrics.

**9.** If 7 GC events were observed in the lab, must other machines show exactly 7?  
**Answer:** No. GC and sample counts depend on runtime, JIT, and workload timing.

**10.** Should heavy heap statistics be enabled in every production recording?  
**Answer:** No. It can hurt overhead and trigger heavy GCs; use only when live-set analysis clearly requires it.

## 15. Takeaways and Official Documentation

**Golden rule:** **Allocation samples point to where objects are created; heap-after-GC shows the trend of retained memory; GC events reflect collection work; application load provides the denominator and impact.** Sound analysis connects all four metrics by timestamp, uses the proper sampling model, and normalizes per operation.

`HeapLoadCorrelationDemo` uses Java 11 JFR, `MemoryMXBean`, and `GarbageCollectorMXBean`, compiled cleanly with `--release 11`, and reads back a file containing **2 custom phase markers**, **256 retained arrays**, GC events, and TLAB-related events. Sampling-based counts must be interpreted in the context of the actual JDK and GC.

**Official, still-applicable sources:**

1. [Oracle Java 11 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/11/troubleshoot/troubleshoot-performance-issues-using-jfr.html).
2. [Oracle Java 11 — Diagnostic Tools / JDK Mission Control](https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html).
3. [Oracle Java 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html).
4. [Oracle Java 11 — Configuration](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Configuration.html).
5. [Oracle Java 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html).
6. [Oracle Java 11 — RecordedObject and hasField/getClass/getLong](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html).
7. [Oracle Java 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html).
8. [Oracle Java 11 — MemoryMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryMXBean.html).
9. [Oracle Java 11 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html).
10. [Oracle — JDK Mission Control Flight Recorder Guide](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/using-jdk-flight-recorder.html).
11. [Dev.java — JFR commands and analysis](https://dev.java/learn/jvm/monitoring-troubleshooting/monitoring/jfr/).
