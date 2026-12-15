# Allocation Stacks, Object Sizes, and Bias — Heap Profiling with JFR in Java 11+

## 1. Goals and Context

**Heap allocation profiling** answers: which objects is a Java application creating, which calls lead to allocations, and does that allocation volume increase GC pressure, latency, or CPU usage?

**Java Flight Recorder (JFR)** records JVM and application *events* into a `.jfr` file. In **Java 11**, we can use TLAB-based allocation events to observe **allocation stacks**, **object sizes associated with events**, **new TLAB sizes**, and the limits of inference. The file-reading API lives in the `jdk.jfr` module.

This topic has three axes:

1. **Allocation stack:** the call chain at the allocation point recorded by JFR; not the full call stacks of every object.
2. **Object size:** distinguishing `allocationSize`, `tlabSize`, source-level array size, shallow size, and retained size.
3. **Bias:** TLAB events record only a subset of allocation sites; JIT, event selection, stack depth, retention, recording duration, and statistical sampling introduce bias into conclusions.

**Core rule:** a JFR allocation record **does not mean a single unique object existed across the entire heap**, and the event count **is not** the total number of objects created by the application.

This lesson prioritizes **Java 11 APIs that remain usable on modern JDKs**. A later enhancement should be distinguished: `jdk.ObjectAllocationSample` was introduced in **JDK 16**, so do not assume it is available in Java 11. Do not use legacy profiling tricks or unsupported tools as recommended approaches.

## 2. Allocation Rate Is Not Heap Size or a Memory Leak

| Question | Term | What to Observe |
| --- | --- | --- |
| How many bytes per second does the app allocate? | **Allocation rate** | Allocation statistics, weighted samples, or corresponding metrics |
| Which call chain is frequently tied to many allocations? | **Allocation hot spot** | JFR allocation events, stacks, and classes |
| How many heap bytes remain alive after GC? | **Live heap** | Heap/GC metrics, object liveness |
| How does one object keep other objects alive? | **Retained heap** | Heap dump, reference graph, dominator tree |
| Where are long-lived, no-longer-needed objects? | **Leak diagnosis** | `jdk.OldObjectSample`, GC roots, heap analysis |

A program can create 100 MB of temporary objects per second while keeping only a few MB after GC. That is **allocation pressure**, not yet enough to conclude a leak.

Conversely, a cache or listener retaining a few small objects per minute can cause a slow leak; if you only look at allocation hot spots for large arrays, you may miss the root cause holding references.

**When analyzing:** use allocation stacks to locate where objects are created, combine with GC events to verify impact, and use liveness/retained-heap tools when you need to identify objects that are not being reclaimed.

## 3. TLABs and Why Event Count Does Not Equal Object Count

**TLAB (Thread Local Allocation Buffer)** is a region of the Java heap reserved by the JVM for a single thread to allocate small objects with low synchronization cost.

Model:

```text
Thread A
   |
   | new Object(), new byte[1024], ...
   v
Current TLAB   [used................][free]
   |
   | many small allocations, without emitting a new TLAB event each time
   v
TLAB nearly full [used........................][little space]
   |
   | next object needs a different TLAB
   v
Acquire new TLAB
   |
   +-- jdk.ObjectAllocationInNewTLAB
   |
   v
Continue allocating objects in the new TLAB

Some large objects:
   new byte[512 * 1024]
      |
      +-- may be allocated outside TLAB
             |
             +-- jdk.ObjectAllocationOutsideTLAB
```

**`ObjectAllocationInNewTLAB` does not emit an event for every `new`.** A thread can allocate thousands of small objects within the same TLAB. This event is tied to the allocation that triggers acquiring a new TLAB, and does not fully record all earlier allocations that went into the previous TLAB.

Meanwhile, `ObjectAllocationOutsideTLAB` reflects allocations outside a TLAB. Large objects often follow this path, though the threshold depends on the JVM/GC/heap and TLAB configuration; do not claim that every object larger than a fixed byte threshold goes outside TLAB on all runtimes.

**Important:** OutsideTLAB is still an object allocation in the Java heap via its corresponding path; it **does not mean the object was allocated native/off-heap** and **does not mean `OutOfMemoryError`**.

## 4. Events Related to Heap Profiling

### 4.1. Events Available on HotSpot Java 11

| Event | Fields to Read | Purpose |
| --- | --- | --- |
| `jdk.ObjectAllocationInNewTLAB` | `objectClass`, `allocationSize`, `tlabSize`, `eventThread`, `stackTrace` | Analyze allocations associated with acquiring a new TLAB |
| `jdk.ObjectAllocationOutsideTLAB` | `objectClass`, `allocationSize`, `eventThread`, `stackTrace` | Analyze allocations outside TLAB |
| `jdk.ThreadAllocationStatistics` | `thread`, `allocated`, recording timestamp | Cross-check allocated-bytes trends per thread |
| `jdk.OldObjectSample` | `object`, `objectAge`, `objectSize` and context depending on recording | Investigate long-lived objects and suspected leaks |

Field names are listed for Java 11/HotSpot JFR analysis. **JFR events and field sets can differ across JDK releases, vendors, or JVMs**, so consumers must inspect runtime metadata using `FlightRecorder.getFlightRecorder().getEventTypes()` or `event.hasField(name)`.

A standard recording **does not necessarily enable** both detailed allocation events by default. To measure them, explicitly enable them via `Recording.enable(eventName)` or use an appropriate recording configuration.

### 4.2. ObjectAllocationSample Only Exists Since JDK 16

Per the JDK 16 release notes, the **`jdk.ObjectAllocationSample`** event was added to support **low-overhead sampled allocation profiling**. Notable fields include `objectClass`, `weight`, `eventThread`, and `stackTrace`.

- `weight` is a **statistical weight**, representing the relative allocation pressure represented by the sample.
- Do **not** call `weight` the actual size of the object appearing in the sample.
- Aggregating weights across enough samples by class/thread/stack can estimate allocation pressure, subject to sampling error.
- Runtimes/profilers may apply different throttling and settings; sample counts are not fixed.
- **Java 11 does not have this event.** Do not write `recording.enable("jdk.ObjectAllocationSample")` in a Java 11 example and assume it records data.

For Java 11, `InNewTLAB` and `OutsideTLAB` remain meaningful choices, though usually better suited for **short-term investigations** due to overhead and volume. On JDK 16+, if continuous profiling is the goal, consider next-generation allocation sampling and verify it on the actual runtime.

### 4.3. Allocation Events Differ from GC Events

A single GC cycle can reclaim millions of objects allocated over several prior seconds. Allocation events record **the site and size when an object appears**, not when the object dies or is reclaimed.

Do not sum `allocationSize` values and claim that is **used heap after GC**. To detect leaks, you need liveness data, reference graphs, heap growth, and cross-checks across multiple GC cycles.

## 5. Allocation Stack: What to Read from a `RecordedEvent`?

JFR can attach a **stack trace** to an allocation event, showing the methods on the call path around the time the allocation was recorded.

Illustrative example:

```text
RequestHandler.handle()
  -> JsonSerializer.serialize()
      -> BufferFactory.newBuffer()
          -> new byte[...]
```

Stack traces help pose the question: is the serializer itself what needs optimization, or did the caller pass data into the serializer too many times?

However, **do not treat the stack of `ObjectAllocationInNewTLAB` as the stack of every object inside that TLAB**. It only attaches to the object that triggered the event when the new TLAB was allocated. Many subsequent allocations in that TLAB may come from entirely different methods.

### 5.1. Java 11 API for Reading Stacks

```java
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedFrame;
import jdk.jfr.consumer.RecordedStackTrace;

RecordedStackTrace stack = event.getStackTrace();
if (stack != null) {
    for (RecordedFrame frame : stack.getFrames()) {
        if (frame.getMethod() != null) {
            String methodName = frame.getMethod().getName();
            System.out.println(methodName);
        }
    }
    System.out.println("truncated = " + stack.isTruncated());
}
```

This is a **code snippet** assuming a `RecordedEvent event` variable is available. It does not compile standalone unless placed inside a method.

- `getStackTrace()` can be `null` if the event did not record a stack.
- `getFrames()` returns the recorded Java frames.
- `isTruncated()` indicates whether the stack was cut off due to depth limits.
- Each frame carries metadata about method, line number, and frame type when available.

**Do not assume the top frame is always the originating controller/service.** You may see constructors, helpers, frameworks, inlined methods, or compiler-generated code. To identify the business root cause, inspect the broader call chain.

### 5.2. Enabling/Disabling Stack Traces

```java
Recording recording = new Recording();
recording.enable("jdk.ObjectAllocationInNewTLAB")
        .withStackTrace();
recording.enable("jdk.ObjectAllocationOutsideTLAB")
        .withStackTrace();
```

This is a Java configuration snippet requiring `import jdk.jfr.Recording` and proper `start/stop/dump/close` lifecycle management.

Enabling stack traces helps analyze allocation sites but increases file size and recording overhead. `withoutStackTrace()` reduces data volume at the cost of losing the full diagnostic call chain.

Stack depth is also bounded. On HotSpot, if you have confirmed stacks are being truncated, you may consider a JVM option such as:

```bash
java -XX:FlightRecorderOptions=stackdepth=128 ...
```

This is a **command template**, where `...` denotes the application command/arguments you provide, not a standalone runnable command. Deeper stacks increase overhead; do not configure excessive depth across all systems unless needed.

### 5.3. Reasons Stacks May Be Missing or Unexpected

- The event is disabled or its `stackTrace` setting is false.
- The call path is too deep; `RecordedStackTrace.isTruncated()` is true.
- JIT inlining, escape analysis, or optimized code makes frames differ from source.
- The allocation occurs inside a helper, callback, or framework.
- A different thread creates the object, not the thread reading the request.
- The recording file does not cover the allocation time.
- Only samples associated with TLAB refill moments are captured; this does not necessarily pick the call site with the highest allocation volume.

Therefore, stack traces are an **analytical signal**, not an exact byte attribution table across every method.

## 6. `allocationSize`, `tlabSize`, and Object Layout

### 6.1. `allocationSize` Is the Object Size Reported in the Event

In both Java 11 TLAB events:

```java
long allocationBytes = event.getLong("allocationSize");
```

This field represents the bytes allocated for **the object triggering the event** according to the JVM. It is not the number of objects created, not the entire heap, and not retained size.

Example:

```java
byte[] data = new byte[1024];
System.out.println(data.length); // 1024
```

`1024` is the **number of element bytes in the array**, not the actual object size on the heap. An array object also has a header, a length field, and padding/alignment. Actual size depends on JDK/JVM/architecture and compressed references; do not assume a fixed header byte size across all machines.

### 6.2. `tlabSize` Is the Size of the New Buffer

Only `jdk.ObjectAllocationInNewTLAB` also includes:

```java
long newTlabBytes = event.getLong("tlabSize");
```

This is the size of the **new TLAB allocated to the thread**, not the size of the object triggering the event.

**Simulated illustrative values**, not stdout:

```text
objectClass    = byte[]
allocationSize = 1040 bytes      (illustrative)
tlabSize       = 262144 bytes    (illustrative)
```

**Wrong:** "The method creating the array on this stack allocated exactly 262,144 bytes of objects because `tlabSize` equals that number."

**Right:** "An event is tied to acquiring a new TLAB; the `tlabSize` field describes the buffer size, while `allocationSize` describes the object that triggered the event. Byte attribution by site requires more samples and cross-checking."

A TLAB may still have unused free space. If you attribute the entire `tlabSize` to the call site that triggered the refill, you may misattribute bytes that other methods later consume.

### 6.3. OutsideTLAB Does Not Have `tlabSize`

`jdk.ObjectAllocationOutsideTLAB` has `allocationSize` but **does not have `tlabSize`**. When writing a general consumer, check first:

```java
if (event.hasField("tlabSize")) {
    long bytes = event.getLong("tlabSize");
}
```

Calling `getLong("tlabSize")` on an event lacking that field can throw `IllegalArgumentException`. Do not apply a single rigid schema to all JFR allocation events.

### 6.4. Shallow Size, Retained Size, and Sample Weight

| Size Type | Meaning |
| --- | --- |
| **Shallow size** | Direct bytes of the object itself on the heap; excludes objects it references |
| **Retained size** | Bytes that would become reclaimable per the reference/dominator model if the object stopped holding another set of objects |
| **allocationSize** | Allocated bytes of the object attached to the event |
| **tlabSize** | Size of the thread's new TLAB, not the object |
| **weight** (JDK 16+ sample) | Statistical weight representing allocation pressure |
| **OldObjectSample.objectSize** | Size of the sampled long-lived object, not the entire retained graph |

For example, an `Order` holds a reference to a `List<OrderItem>`. Allocating an `Order` does not mean its `allocationSize` equals the total bytes of the entire list. The object graph may live longer or shorter independently of where the parent object was created.

Java 11 **does not have `Object.getSize()`**. `java.lang.instrument.Instrumentation.getObjectSize(Object)` requires a Java agent and returns only an **implementation-specific approximation of shallow size**, without measuring the retained graph.

## 7. Major Sources of Bias

### 7.1. Bias from Sampling / TLAB Refill

`ObjectAllocationInNewTLAB` only selects allocations tied to acquiring a new TLAB. **Event count does not equal object count**. Within the same TLAB, hundreds of objects can be allocated without emitting another event.

In particular, **the allocation triggering the refill may belong to a different method** from the allocations that filled the old TLAB or will use the new TLAB afterward. Therefore, summing `tlabSize` by the event's stack and calling it "exact bytes created by that stack" is wrong.

For JDK 16+ `ObjectAllocationSample`, `weight` is used for estimation; sufficient sample counts and acceptance of sampling variance are required. A single sample never absolutely represents a class, request, or method.

### 7.2. Bias from JIT and Runtime

A `new` expression in source code may undergo JIT optimization, scalar replacement, or escape analysis; not every `new` corresponds to a heap object visible in JFR.

JIT inlining also alters stack frames. Identical source code at two different warm-up stages can yield different profiler outputs. GC, heap size, TLAB resizing, and collector choice also change event counts.

**Do not count `new` keywords in source code and treat that as the actual object count.**

### 7.3. Bias from the Recording Window

If recording starts **after caches are built**, startup allocations do not appear. If you only record 1 second of a bursty workload, results are easily skewed.

To compare before/after, keep the same workload and time window and measure multiple runs. In services, document request rate, JDK, GC, heap, configs, and incident timing.

### 7.4. Bias from Stacks and Missing Data

- `getStackTrace() == null` because stacks were not recorded.
- Stacks truncated or callers hidden by inlining.
- Object classes loaded across multiple classloaders.
- Event type disabled or runtime not emitting that event.
- JFR repository drops old chunks due to `maxAge`/`maxSize`, or dump file misses the observation window.
- Certain events sampled/throttled or capture capped due to overhead.

**Statistical error** differs from **definitional confusion**. Collecting more data cannot fix mistaking `tlabSize` for object size.

### 7.5. Environment Comparisons Must Be Controlled

If TLAB events drop by 20%, it might be due to fewer allocations, **or** larger TLABs, a different GC, or a changed workload. Cross-check against:

- `jdk.ThreadAllocationStatistics` and per-thread allocation metrics where appropriate.
- GC frequency, pause times, heap used, and throughput.
- Weighted allocation sampling on newer JDKs if supported.
- Repeatable benchmark/production workloads with equivalent input and warm-up.

Do not claim exact savings of X bytes solely from a drop in event count.

## 8. How to Aggregate Data Properly

### 8.1. Do Not Sum `InNewTLAB` `allocationSize` for Total Bytes

Simulated example:

```text
100 InNewTLAB events, each allocationSize = 1 KiB
10 OutsideTLAB events, each allocationSize = 512 KiB
```

**Do not conclude** total application allocation is `100 KiB + 5 MiB`. Many small objects were allocated inside TLABs without emitting individual events.

`sum(allocationSize)` when reading `InNewTLAB` is the total size of **the recorded event-triggering objects**, excluding all other objects.

### 8.2. Total `tlabSize` Is Only a Signal of TLAB Pressure

Summing `tlabSize` across new TLAB acquisitions can be an **estimated indicator** of buffer capacity issued during the observation window, but it is not exact object bytes actually used because of waste, chunk/event coverage, and adaptive TLAB sizing.

In particular, **do not attribute the entire `tlabSize` to the triggering object's stack** as exact per-site allocation bytes. That is an attribution bias problem.

### 8.3. Weighted Samples on JDK 16+

If the runtime has `jdk.ObjectAllocationSample` and enough samples, you can often compute:

```text
estimatedBytes(group) = sum(weight of samples in group)
estimatedRate(group)  = estimatedBytes(group) / durationSeconds
```

This is an **estimate** under sampling conditions; annotate observation duration, sample coverage, and margin of error. **Do not apply this `weight` formula to `allocationSize` from Java 11 TLAB events.**

### 8.4. Grouping by Stack, Class, and Thread

Data is useful when grouped by:

- **`objectClass`:** frequently appearing object types.
- **top frame:** method closest to the event emission point.
- **full stack/call path:** identifying the business path driving allocations.
- **`eventThread`:** distinguishing threads allocating the same object type.
- **time window:** viewing allocation bursts rather than multi-hour averages.

Be cautious: grouping solely by top frame can blame helpers like `Arrays.copyOf` even when business callers are the cause. Grouping solely by class can mix multiple allocation sites.

## 9. Standalone Java 11 Program: Recording Real JFR Allocation Events

The following program **requires no dependencies outside the JDK**. It:

1. Verifies `jdk.ObjectAllocationInNewTLAB` and `jdk.ObjectAllocationOutsideTLAB` exist on the runtime, along with required fields.
2. Enables both event types with stack traces.
3. Within the recording, creates 40,000 small byte arrays (`1024` elements) and 128 large arrays (`512 * 1024` elements).
4. Uses a `volatile` field `escape` to limit the JIT from eliminating all allocations as dead code.
5. Stops and dumps to `heap-allocations.jfr`.
6. Reads the file sequentially via `RecordingFile`, verifying events, positive sizes, positive `tlabSize`, and stacks containing `allocateSmall`/`allocateLarge`.
7. **Does not print event counts as invariant numbers** because event counts depend on JVM/GC/TLAB.

This is a demo for **HotSpot JFR events available since Java 11**; if a JVM/vendor does not support these events, the code reports a specific error. On systems with different GC or heap configurations, the workload may need adjustment to yield enough samples.

Create file **`HeapAllocationProfileDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import jdk.jfr.EventType;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Recording;
import jdk.jfr.ValueDescriptor;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedFrame;
import jdk.jfr.consumer.RecordedStackTrace;
import jdk.jfr.consumer.RecordingFile;

public class HeapAllocationProfileDemo {
    private static volatile Object escape;
    private static final String IN_TLAB =
            "jdk.ObjectAllocationInNewTLAB";
    private static final String OUT_TLAB =
            "jdk.ObjectAllocationOutsideTLAB";

    private static void allocateSmall() {
        for (int i = 0; i < 40_000; i++) {
            byte[] array = new byte[1024];
            array[0] = (byte) i;
            escape = array;
        }
    }

    private static void allocateLarge() {
        for (int i = 0; i < 128; i++) {
            byte[] array = new byte[512 * 1024];
            array[0] = (byte) i;
            escape = array;
        }
    }

    private static boolean hasField(EventType type, String name) {
        for (ValueDescriptor field : type.getFields()) {
            if (field.getName().equals(name)) return true;
        }
        return false;
    }

    private static boolean hasDemoAllocationFrame(
            RecordedStackTrace stack) {
        if (stack == null) return false;
        for (RecordedFrame frame : stack.getFrames()) {
            if (frame.getMethod() != null
                    && frame.getMethod().getType() != null
                    && frame.getMethod().getType().getName()
                            .equals(HeapAllocationProfileDemo.class.getName())
                    && (frame.getMethod().getName().equals("allocateSmall")
                    || frame.getMethod().getName().equals("allocateLarge"))) {
                return true;
            }
        }
        return false;
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Pass output directory");
        }

        Path dir = Path.of(args[0]);
        Files.createDirectories(dir);
        Path target = dir.resolve("heap-allocations.jfr");

        List<EventType> allTypes =
                FlightRecorder.getFlightRecorder().getEventTypes();
        EventType inType = allTypes.stream()
                .filter(e -> e.getName().equals(IN_TLAB))
                .findFirst()
                .orElseThrow(() -> new IllegalStateException(
                        "Missing InNewTLAB event"));
        EventType outType = allTypes.stream()
                .filter(e -> e.getName().equals(OUT_TLAB))
                .findFirst()
                .orElseThrow(() -> new IllegalStateException(
                        "Missing OutsideTLAB event"));

        boolean schema =
                hasField(inType, "objectClass")
                && hasField(inType, "allocationSize")
                && hasField(inType, "tlabSize")
                && hasField(outType, "objectClass")
                && hasField(outType, "allocationSize");

        require(schema, "Allocation event fields not available");
        System.out.println("JFR allocation schema = true");

        try (Recording recording = new Recording()) {
            recording.setToDisk(true);
            recording.enable(IN_TLAB).withStackTrace();
            recording.enable(OUT_TLAB).withStackTrace();

            recording.start();
            allocateSmall();
            allocateLarge();
            recording.stop();
            recording.dump(target);
        }

        long inCount = 0;
        long outCount = 0;
        long withStack = 0;
        long demoStacks = 0;
        boolean inTlabSizePositive = false;
        boolean sizePositive = true;

        try (RecordingFile file = new RecordingFile(target)) {
            while (file.hasMoreEvents()) {
                RecordedEvent event = file.readEvent();
                String type = event.getEventType().getName();
                if (!type.equals(IN_TLAB) && !type.equals(OUT_TLAB)) {
                    continue;
                }

                if (type.equals(IN_TLAB)) {
                    inCount++;
                    inTlabSizePositive |=
                            event.getLong("tlabSize") > 0;
                } else {
                    outCount++;
                }

                sizePositive &=
                        event.getLong("allocationSize") > 0;
                RecordedStackTrace stack = event.getStackTrace();

                if (stack != null && !stack.getFrames().isEmpty()) {
                    withStack++;
                }
                if (hasDemoAllocationFrame(stack)) {
                    demoStacks++;
                }
            }
        }

        require(Files.size(target) > 0,
                "Recording not saved");
        require(inCount > 0 && outCount > 0,
                "Expected both allocation event types");
        require(withStack > 0 && demoStacks > 0,
                "Allocation stack missing");
        require(sizePositive && inTlabSizePositive,
                "Invalid event sizes");

        System.out.println("recording saved = true");
        System.out.println("in-TLAB events present = " + (inCount > 0));
        System.out.println("outside-TLAB events present = " + (outCount > 0));
        System.out.println("allocation sizes positive = " + sizePositive);
        System.out.println("new TLAB sizes positive = "
                + inTlabSizePositive);
        System.out.println("allocation stack present = " + (withStack > 0));
        System.out.println("demo stack frame present = " + (demoStacks > 0));
        System.out.println("ALL CHECKS PASSED");
    }
}
```

Run on JDK 11+ in a writable test directory:

```bash
javac --release 11 HeapAllocationProfileDemo.java
java HeapAllocationProfileDemo .
```

The `.` passes the output directory; the program will create `heap-allocations.jfr` there. **Verified output when compiled with `--release 11` and run on HotSpot JDK 21:**

```text
JFR allocation schema = true
recording saved = true
in-TLAB events present = true
outside-TLAB events present = true
allocation sizes positive = true
new TLAB sizes positive = true
allocation stack present = true
demo stack frame present = true
ALL CHECKS PASSED
```

In the test run, the file contained both `InNewTLAB` and `OutsideTLAB` events, and stacks included frames from the program. **Output reports only true/false** rather than hardcoding event counts into the demo's assertions.

### 9.1. Why Use a `volatile` Escape?

`escape` is a `static volatile Object` field. Assigning each new array to this field gives the allocation an observable effect and limits the JIT from eliminating the array completely.

This is **not** proof that every array stays alive: older arrays no longer referenced via `escape` can be reclaimed by GC. Nor does it turn profiling into an exact byte measurement.

### 9.2. Reading and Inspecting the File with `jfr`

After running:

```bash
jfr summary heap-allocations.jfr
jfr print --events jdk.ObjectAllocationInNewTLAB heap-allocations.jfr
jfr print --events jdk.ObjectAllocationOutsideTLAB heap-allocations.jfr
```

`jfr summary` shows event types/counts; `jfr print` displays fields and stacks. For large files, do not print all events to a production terminal; use JDK Mission Control or a streaming aggregation program.

**Example observed in one JDK 21 run:** 157 `InNewTLAB` events and 129 `OutsideTLAB` events. These numbers are **not fixed**, nor are they **counts of all objects**. In other environments, heap/TLAB sizing and GC frequency will affect event counts.

### 9.3. Empirical Limitations

- The program tests **event presence** and valid sizes/stacks, not exact object bytes across the heap.
- It does not verify every `new` produces an event.
- It does not measure retained heap, lifetime, or leaks.
- It does not compare overhead under production load.
- Stack traces can vary when JIT/GC/JDK change.
- If a provider lacks the stated events, the program stops with a missing-event/schema message instead of showing misleading numbers.

## 10. Analyzing Hot Spots by Stack, Class, and Thread

Several ways to group data:

1. **By class** to find the object family creating pressure.
2. **By full stack** to see the business path leading to object creation.
3. **By top frame** when only the immediate allocation site is needed, while still checking callers.
4. **By thread** to distinguish request threads, background jobs, and GC helpers.
5. **By time** to identify allocation bursts.
6. **By config/environment** to verify before/after optimizations.

Helpers such as `Arrays.copyOf`, `StringBuilder`, or serializers can appear in many call chains. If the top frame of an allocation sample is a library method, the **business root cause** may lie in an upper caller invoking that library too frequently.

**For `InNewTLAB`, do not treat a stack ranking of `sum(tlabSize)` as exact allocation-by-site.** It is only a sampling view requiring cross-checking. On runtimes supporting weighted samples, you can check total `weight` and stability across repeated runs.

### 10.1. Before/After Comparison Workflow

- Warm up the JVM equivalently, keeping input and request volume the same.
- Keep JDK vendor/version, GC, heap size, stackdepth, and JFR settings consistent where possible.
- Record at least several runs to recognize random variation.
- Compare **bytes allocated/thread**, GC behavior, and application latency.
- Cross-check stack/class hotspots; avoid concluding from a single rare event.
- Report trends and margins of error rather than claiming false precision.

## 11. Checking Runtime Capabilities and Safe Configuration

Java 11 lets you inspect available event types:

```java
for (EventType type :
        FlightRecorder.getFlightRecorder().getEventTypes()) {
    if (type.getName().contains("ObjectAllocation")) {
        System.out.println(type.getName());
    }
}
```

This is a snippet requiring `EventType` and `FlightRecorder` imports; it prints event names actually present in the JVM, without guaranteeing an identical list across every JDK.

A simple configuration snippet:

```java
try (Recording r = new Recording()) {
    r.setToDisk(true);
    r.enable("jdk.ObjectAllocationInNewTLAB").withStackTrace();
    r.enable("jdk.ObjectAllocationOutsideTLAB").withStackTrace();

    r.start();
    // Run the workload to observe.
    r.stop();
    r.dump(Path.of("allocations.jfr"));
}
```

This is a **code snippet**, lacking a `main` method and requiring `jdk.jfr.Recording`, `java.nio.file.Path`, and exception handling.

**In production:** do not enable all allocation events with stack traces indefinitely. High-frequency recordings can cause overhead, large files, or contain sensitive information. Prefer verified default configurations, enable detailed profiling only in short windows when needed, and measure actual impact.

With `-XX:StartFlightRecording` or `jcmd JFR.start`, specific event settings must be provided via `.jfc` or a compatible configuration tool. Do not assume `settings=profile` alone enables both TLAB events identically on every JDK; templates have changed across versions.

## 12. Security and Operations for JFR Files

JFR files can contain class/method names, thread names, stack traces, file paths, JVM metadata, or data in custom events. Therefore:

- Store `.jfr` files in directories with restricted read/write permissions.
- Never write credentials, tokens, or personal data into custom event fields.
- Set retention policies and delete/rotate exported files; repository `setMaxAge` does not clean up all dumped files.
- Do not set maximum stack depth without measuring cost.
- Avoid loading entire large files with `RecordingFile.readAllEvents`; use streaming.
- Ensure the file covers an adequate window before/after an incident.
- When investigating leaks, consider `OldObjectSample`, GC roots, or heap dumps under controlled procedures; collecting GC root paths can be resource-intensive.
- When sharing profiler data, include JDK version, settings, workload, and verification metrics.

## 13. Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| No `InNewTLAB` events | Not enabled, workload had few refills, or different runtime | Check event metadata, workload, and recording lifecycle |
| No `OutsideTLAB` events | Objects did not allocate outside TLAB or event not enabled | Use suitable workload, check JVM/GC |
| `ObjectAllocationSample` absent on Java 11 | Only introduced in JDK 16 | Use Java 11 events and document the limitation |
| `getLong("tlabSize")` fails | `OutsideTLAB` does not have this field | Check event name/`hasField` |
| `allocationSize != array.length` | Header, alignment, object layout | Distinguish payload size from heap allocation size |
| `tlabSize` very large compared to `allocationSize` | TLAB is a buffer, not the object | Do not attribute the entire TLAB to this stack |
| Low event count despite many `new`s | Sampling via TLAB refills, JIT | Do not use event count as total object count |
| Stack trace is null | Stack disabled or not recorded | Enable `withStackTrace()`, check config |
| Business caller missing | Stack truncated, runtime/inlining/helper | Check `isTruncated()` and call chain |
| Large file, slow application | Capturing too many events/stacks | Limit profiling window and event types |
| Heap grows while allocation samples are few | Retained objects/leak do not match allocation hot spots | Use heap dump/`OldObjectSample` |
| Heap small despite heavy allocations | Objects reclaimed quickly by GC | Evaluate allocation rate and GC overhead |
| Results differ between two JVMs | Different JIT, GC, TLAB sizing, settings, workload | Standardize environment, measure multiple times |
| Reading file exhausts RAM | Loading all `RecordedEvent`s into a `List` | Stream with `RecordingFile` |
| Concluding exact per-stack allocation from `sum(tlabSize)` | Attribution bias of TLAB events | Cross-check thread/GC stats and other sampling |

## 14. Self-Check Questions

**Question 1.** Does `ObjectAllocationInNewTLAB` emit one event for every Java object?  
**Answer:** No. It only records allocation points associated with a new TLAB; many other objects in the TLAB generate no separate event.

**Question 2.** How does `allocationSize` differ from `tlabSize`?  
**Answer:** `allocationSize` is the size of the object tied to the event; `tlabSize` is the size of the new TLAB, not the object size.

**Question 3.** Why can `byte[1024]` take more than 1,024 bytes on the heap?  
**Answer:** Array objects have a header, length, alignment/padding, and environment-dependent JVM layout.

**Question 4.** Can you use the number of `InNewTLAB` events to count the exact number of objects created?  
**Answer:** No. TLAB events do not record every allocation, and the JIT can optimize away some allocations.

**Question 5.** Does `getStackTrace() == null` prove an object has no call site?  
**Answer:** No. The stack may not have been recorded or may have been disabled.

**Question 6.** Why is the stack of the event triggering a TLAB refill not the stack of every byte in that TLAB?  
**Answer:** The TLAB is used by many subsequent allocations, potentially from different methods.

**Question 7.** Is `jdk.ObjectAllocationSample` present in Java 11?  
**Answer:** No; that event was added in JDK 16.

**Question 8.** Is `weight` of `ObjectAllocationSample` an exact object size?  
**Answer:** No, it is a statistical weight used to estimate allocation pressure.

**Question 9.** Is a high allocation rate necessarily a memory leak?  
**Answer:** No. Temporary objects can be reclaimed quickly by GC; a leak involves unneeded live objects and retained references.

**Question 10.** When should you use `OldObjectSample` and heap dumps?  
**Answer:** When you need to identify long-lived objects, reference chains, and retained heap, not just where objects are allocated.

**Question 11.** Which API do you use to analyze stacks in a JFR file in Java 11?  
**Answer:** `RecordingFile`, `RecordedEvent.getStackTrace()`, `RecordedStackTrace.getFrames()`, and `isTruncated()`.

**Question 12.** What is a trustworthy way to report allocation optimization effectiveness?  
**Answer:** Keep workload and JDK settings closely equivalent, measure multiple runs, aggregate by stack/class, cross-check allocated bytes/thread, GC, and latency, and disclose error bounds.

## 15. Summary

```text
Java 11 heap allocation profiling via JFR
  |
  +-- jdk.ObjectAllocationInNewTLAB
  |     allocationSize = size of object triggering event
  |     tlabSize = size of new TLAB, NOT the object
  |     stackTrace = stack attached to refill event
  |
  +-- jdk.ObjectAllocationOutsideTLAB
  |     allocationSize = size of object outside TLAB
  |     NO tlabSize
  |
  +-- JDK 16+ (if runtime supports it)
  |     jdk.ObjectAllocationSample
  |     weight = statistical weight, NOT object size
  |
  +-- Analysis
        class + stack + thread + time
        cross-check GC, heap metrics, workload
        leak/retained graph needs separate tools
```

**Remember:** Allocation stacks only show points where the JVM **actually recorded events**; `allocationSize` does not equal array payload length, `tlabSize` does not equal object size, and event count does not equal object count. To draw responsible conclusions, place numbers in the **context of sampling, JIT, TLABs, and the recording window**.

All primary Java 11 APIs in this lesson remain useful today; when using newer JDKs, inspect the actual event set and choose the appropriate allocation sampling mechanism.

### Official Documentation

- [Oracle Java 11 — Troubleshoot Memory Leaks, TLAB allocations and OldObjectSample](https://docs.oracle.com/en/java/javase/11/troubleshoot/troubleshooting-memory-leaks.html)
- [Oracle Java 11 — JFR Recording API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html)
- [Oracle Java 11 — FlightRecorder API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/FlightRecorder.html)
- [Oracle Java 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html)
- [Oracle Java 11 — RecordedObject.getLong/getClass/hasField](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html)
- [Oracle Java 11 — RecordedStackTrace.getFrames/isTruncated](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedStackTrace.html)
- [Oracle Java 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html)
- [Oracle JDK 16 release notes — ObjectAllocationSample introduced](https://www.oracle.com/java/technologies/javase/16all-relnotes.html)
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328)
- [OpenJDK JFR metadata — verify exact events/fields on runtime](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/jfr/metadata/metadata.xml)
- [Dev.java — Configure Flight Recorder and stackdepth](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/)
