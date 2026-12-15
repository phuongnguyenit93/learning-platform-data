# Tracking Live and Dead Objects via Heap Profiling in Java 11+

## 1. Distinguishing Live, Unreachable, and GC-Reclaimed Objects

**Heap profiling** helps determine what is on the Java heap, which objects still exist, and why memory is growing. To accurately explain the topic **"Tracking live and dead objects"**, we must first distinguish the different states. Java manages memory automatically via the **garbage collector (GC)** rather than deleting an object immediately when a line of code leaves scope.

| State / Term | Meaning | What Can Be Inferred? |
| --- | --- | --- |
| **Allocated** | The object/array has been allocated on the heap | Exists at allocation time; does not prove it remains alive later |
| **Strongly reachable** | A strong reference path exists from a **GC root** to the object | The GC normally will not reclaim that object while it remains reachable |
| **Eligible for GC / unreachable** | No reference path keeps the object alive under reachability rules | Eligible for GC reclamation, **not necessarily reclaimed yet** |
| **Reclaimed** | The GC has processed the object and its memory region can be reused | Does not mean JFR emits an "Object X died" event |
| **Live after GC** | The object still exists after a GC at a comparable measurement point | Not automatically a leak; may be a valid state |
| **Long-lived / retained** | The object is kept for a long time, e.g., by a collection, thread, static field, or cache | Worth inspecting, though "long-lived" does not equal "leaked" |

Illustrative example:

```java
byte[] data = new byte[4096]; // Object is allocated.
cache.put("request-42", data); // Cache holds a strong reference.
data = null;                  // Can STILL stay alive inside the cache.
cache.remove("request-42");   // Can become a GC candidate.
```

This is a **non-standalone illustrative snippet** requiring a previously defined `cache` variable. After `data = null`, the object can still exist because `cache` holds it. After `remove`, the object may still have other references or GC may not have run yet. Do not interpret setting a variable to `null` as a timestamp for when the object died or memory was returned.

**Key conclusion:** "Dead" can mean either *no longer reachable* or *already reclaimed*. These are **two different milestones**, and heap analyzers must not conflate them. An object can become unreachable very quickly without being reclaimed by GC immediately.

## 2. Reachability and GC Roots: Why Do Objects Stay Alive?

An object is kept alive by a **reference chain** originating from a **GC root**. Common roots include active stack locals, reachable static fields, active threads, and JVM-managed handles/runtime references. A large object may no longer be directly pointed to by a local variable yet remain retained by a data structure elsewhere.

```text
GC ROOT
  |
  +-- Static Application.sessions
          |
          +-- ConcurrentHashMap
                 |
                 +-- Session("s-123")
                       |
                       +-- List<RequestContext>
                               |
                               +-- byte[large]
```

The array can remain alive even after the request that created it has finished. To fix a leak, you must find the **owner** and when the reference should be cleared, rather than merely trying to trigger GC more often.

Note that the Java compiler/JIT can shorten or alter the effective lifetime of local references; brace scope in source code is not absolute proof an object remains reachable at every nanosecond. An object may also be legitimately retained by a TTL cache, pool, or active session. Therefore, **you must understand business semantics before concluding a long-lived object is a leak**.

### Strong, Weak, and Phantom References

- Normal **strong references** keep a referent alive if they lie on a path from a root.
- **`WeakReference<T>`** does not keep its referent alive on its own. Once GC determines the referent is only weakly reachable, the weak reference can be cleared; `ref.get() == null` does not tell you the exact moment the heap region was reused.
- **`ReferenceQueue`** is used to receive signals when `Reference` objects are enqueued according to GC policy. It is not an event stream recording the death of every object.
- **`PhantomReference`** has applications in properly structured cleanup management, yet it is likewise not a mechanism for counting every object death.

**Do not use `finalize()` as an object-death counter**: finalization has unreliable timing and is an approach to avoid in modern Java. Resources requiring closure must be released via explicit lifecycle management (`try-with-resources`, `AutoCloseable`, appropriate management mechanisms), not by waiting for GC.

## 3. What Can Java Flight Recorder Track?

**Java Flight Recorder (JFR)** is the performance and diagnostic event recording system built into the JDK; OpenJDK Java 11 officially includes it via **JEP 328**. For **heap profiling**, JFR provides **allocation-related samples**, **old object samples**, and **GC/heap events**. It **does not guarantee tracking every object from birth to its exact moment of death**.

| Event / Source | What Does It Measure? | Limitation |
| --- | --- | --- |
| `jdk.ObjectAllocationInNewTLAB` | Allocation info when acquiring a new TLAB; class/size/stack when enabled | Does not record every object; these are allocation-related observations |
| `jdk.ObjectAllocationOutsideTLAB` | Certain allocations performed outside a TLAB | Does not directly reflect object life/death |
| `jdk.OldObjectSample` | **Samples of long-lived objects**; may include allocation time, age, root path | Does not list all live objects; does not prove every sample is a leak |
| `jdk.GarbageCollection` | A GC event and related duration/metadata | Not a list of reclaimed objects |
| `jdk.GCHeapSummary` | Heap measurements around GC, aiding trend analysis | No per-object identity or paths |
| `jdk.ObjectCount` / `jdk.ObjectCountAfterGC` | Class count/size statistics at appropriate points, when enabled and supported | Higher cost; not a "death ledger" |
| Custom `jdk.jfr.Event` | Business events emitted by the app, e.g., cache retain/release milestones | Application-recorded numbers only; does not replace GC reachability |

**JFR does not provide a list of "each object that died at 10:25:30.123" in a standard recording.** There is no guarantee every `new` emits an event, or that an `ObjectDeath` event follows GC for every reclaimed object. JFR events are subject to sampling, filtering, thresholds, and retention; taking more samples still does not form a complete heap history.

### Be Careful About JDK Versions

For Java 11, learn `jdk.ObjectAllocationInNewTLAB` and `jdk.ObjectAllocationOutsideTLAB`. Newer JDKs (such as 16+) add `jdk.ObjectAllocationSample` for a different sampling mechanism; **do not copy a `jdk.ObjectAllocationSample` configuration and claim it is always present on Java 11**. Event names, default configurations, and metadata can vary by JDK/GC/provider: check what the JVM actually supports via `jfr metadata` or `RecordingFile.readEventTypes()`.

## 4. Allocation Rate Differs from Live Set

Two metrics are commonly confused:

- **Allocation rate:** how much data is allocated per second and where. Many temporary objects create a high allocation rate and GC pressure, without necessarily creating a leak.
- **Post-GC live set:** the volume of objects still retained after a comparable GC point. If the live set **gradually rises across equivalent GCs** under a controlled workload, that is a memory retention/leak signal worth investigating.

```text
Heap used
  ^
  |  /\\       /\\         /\\          /\\
  | /  \\     /  \\       /  \\        /  \\
  |/    \\___/    \\_____/    \\______/    \\__
  +------------------------------------------> time
            GC cycles produce a sawtooth shape
```

The diagram is conceptual, not plotted from an actual recording. Heap used rising between two GCs is **normal**. What matters more is the "post-GC floor" rising steadily over many comparable cycles without dropping back to a reasonable baseline when load returns to normal.

Examples:

- An API creates 20 MB of temporary objects per request, which become unreachable right after the request. Allocation is high, **yet the live set can stay stable**.
- A static map adds 1 MB per minute without removing entries. Allocation is modest, **yet the live set can climb continuously**.
- A 256 MB bounded cache grows during warm-up and then plateaus. It holds long-lived objects, **yet is not necessarily leaking**.

Using `Runtime.totalMemory() - Runtime.freeMemory()` to inspect heap used yields only a **coarse snapshot** influenced by GC timing. Do not conclude objects have died or memory has been reclaimed just because a single reading dropped once.

## 5. `jdk.OldObjectSample`: Finding Long-Lived Objects

`jdk.OldObjectSample` is an important event for analyzing **potential memory leaks**. It reports information about **a sample of long-lived objects**, sometimes including the reference chain to a GC root.

In a suitably configured recording, typical fields are described as:

| Field | Meaning |
| --- | --- |
| `allocationTime` | When the sample was allocated; helps distinguish startup objects from objects created near dump time |
| `objectAge` | Age of the object when sampled |
| `lastKnownHeapUsage` | Heap usage context recorded by JFR near the observation; **not the retained size of the object itself** |
| `object` | Description of the sample, class, and part of the reference structure when available |
| `root` | Related GC root information if captured |
| `eventThread` | Thread associated with the recorded allocation in the sample |
| `stackTrace` | Allocation stack trace when enabled and available |

**Do not assert that every recording contains all of these fields/values**, and do not use field names from newer JDKs without checking the Java 11 file's JFR metadata. If `OldObjectSample` is absent from a file, it may simply be due to sampling, configuration, a too-short recording, or root paths not being enabled.

### Illustrating a Leak Candidate

```text
OldObjectSample
  object: java.util.HashMap$Node
  allocationTime: ~90 seconds ago
  objectAge: ~90 seconds
  root: Thread -> Application.sessions -> HashMap -> Node
```

This **is not fixed stdout**. If the application has many logged-out sessions that `Application.sessions` still references, the root path points to where `remove` or a TTL policy needs inspection. Conversely, if all sessions are still valid, long-lived objects are not a bug.

**A live sample is not automatically a leak.** Ask: Who is holding it? Is it still valid per business rules? How many similar objects exist? Does it grow across multiple GCs? Are there duplicate/unremoved references?

## 6. Collecting Paths to GC Roots: Benefits and Overhead

In HotSpot/JFR, when you need **the reference path keeping an object alive**, you can request it at dump time:

```bash
jcmd <PID> JFR.dump name=HeapDiag filename=heap-investigation.jfr path-to-gc-roots=true
```

This is a **command template**; replace `<PID>` with the real process ID and make sure the `HeapDiag` recording is running. `path-to-gc-roots=true` records reference paths from roots to eligible old-object samples.

**Cost:** finding paths to GC roots can incur relatively high pause/CPU overhead, described by Oracle as potentially comparable to a significant GC operation. Enable it only while investigating a memory leak, within a controlled operational window. Do not configure every automated dump to request GC roots without evaluating production impact.

**Distinction:** an allocation stack trace only shows **where the object was created**, whereas a path to GC root shows **who is keeping the object alive**. An object may be created in a shared utility library yet retained by a static map in another module. To fix a leak, "who holds it" can matter more than "who created it."

Also, do not assume a sample without a root path is dead; the path may simply not have been captured, not found within budget, or omitted by the file schema.

## 7. Object Count Difference After Two GCs Is Not Dead Object Count

Suppose class statistics show:

```text
After GC at t1: com.example.Session = 1000 instances
After GC at t2: com.example.Session = 1200 instances
Net difference: +200
```

The figure `+200` **does not mean** exactly 200 new objects were created and all old ones stayed alive. Between `t1` and `t2`, 10,000 sessions might have been created and 9,800 reclaimed by GC. If the count drops by `-300`, you likewise cannot conclude that only 300 objects "died."

Similarly, `jdk.ObjectCountAfterGC` when enabled/supported provides **a point-in-time statistic**, not an identity list of every reclaimed object. Class-count/heap-statistics events can be expensive; enable only when needed and after measuring impact.

**The absence of an `OldObjectSample` does not prove an object died either**: it may have missed sampling, been evicted by retention limits, not been enabled, or not been dumped at the right time.

## 8. Complete Java 11 Example: Marking Retained Objects and Released References

This example uses **custom JFR events** to mark two points in time for how much payload the application **still retains**. It intentionally **does not pretend to be a GC inventory tool** and avoids `System.gc()` as a reliable test.

Scenario:

1. Create four `Payload` objects, each containing a 64 KiB byte array.
2. Hold all four in `List<Payload>`; record custom event `held`.
3. Remove two objects from the list and wrap them in `WeakReference` to allow observation without keeping them alive via strong references.
4. Record custom event `released`; the application knows it still holds **two references in the list**, without knowing whether the other two objects have been reclaimed by GC yet.
5. Read the `.jfr` file via `RecordingFile` and print custom event data at both checkpoints.

Save file **`JfrReachabilityDemo.java`**:

```java
import java.lang.ref.WeakReference;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrReachabilityDemo {
    private static final int PAYLOAD_BYTES = 64 * 1024;

    static final class Payload {
        final byte[] data = new byte[PAYLOAD_BYTES];
    }

    @Name("demo.RetentionCheckpoint")
    static class RetentionCheckpoint extends Event {
        String phase;
        int strongReferences;
        long applicationPayloadBytes;
        int referencesReleased;
    }

    private static void checkpoint(
            String phase, List<Payload> retained, int released) {
        RetentionCheckpoint event = new RetentionCheckpoint();
        event.phase = phase;
        event.strongReferences = retained.size();
        event.applicationPayloadBytes =
                (long) retained.size() * PAYLOAD_BYTES;
        event.referencesReleased = released;
        event.commit();
    }

    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("jfr-retain-");
        Path output = dir.resolve("reachability.jfr");
        try {
            List<Payload> retained = new ArrayList<>();
            for (int i = 0; i < 4; i++) {
                retained.add(new Payload());
            }
            List<WeakReference<Payload>> observations = new ArrayList<>();

            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(RetentionCheckpoint.class)
                        .withThreshold(Duration.ZERO);
                recording.enable("jdk.GarbageCollection")
                        .withThreshold(Duration.ZERO);
                recording.start();
                checkpoint("held", retained, observations.size());

                for (int i = 0; i < 2; i++) {
                    Payload item = retained.remove(retained.size() - 1);
                    observations.add(new WeakReference<>(item));
                }
                checkpoint("released", retained, observations.size());

                // Do not call System.gc(): when GC runs is up to the JVM.
                recording.stop();
                recording.dump(output);
            }

            Map<String, String> report = new TreeMap<>();
            try (RecordingFile file = new RecordingFile(output)) {
                while (file.hasMoreEvents()) {
                    RecordedEvent event = file.readEvent();
                    if (!event.getEventType().getName()
                            .equals("demo.RetentionCheckpoint")) {
                        continue;
                    }
                    report.put(event.getString("phase"),
                            event.getInt("strongReferences") + ":" +
                            event.getLong("applicationPayloadBytes") + ":" +
                            event.getInt("referencesReleased"));
                }
            }

            System.out.println("checkpointEvents=" + report.size());
            for (Map.Entry<String, String> entry : report.entrySet()) {
                System.out.println(entry.getKey() + "=" + entry.getValue());
            }
            System.out.println("weakObservers=" + observations.size());
            System.out.println("outputFileExists=" +
                    Files.isRegularFile(output));
        } finally {
            Files.deleteIfExists(output);
            Files.deleteIfExists(dir);
        }
    }
}
```

**Compile and run** on JDK 11 or newer (`jdk.jfr` module available and temp directory writable):

```bash
javac --release 11 JfrReachabilityDemo.java
java JfrReachabilityDemo
```

**Exact stdout** on OpenJDK with working JFR:

```text
checkpointEvents=2
held=4:262144:0
released=2:131072:2
weakObservers=2
outputFileExists=true
```

Tested with **`javac --release 11` and Java/OpenJDK 24**, producing the exact five lines above. No output depends on temporary filenames or GC timing.

### Interpreting the Output Correctly

- **`checkpointEvents=2`**: two custom events were written and read from the file. Not two GC cycles.
- **`held=4:262144:0`**: the application holds four `Payload` instances in the list; total **application-computed payload array size** is 4 × 65,536 = 262,144 bytes. Not actual total retained heap size (which excludes object headers, alignment, collection overhead, etc.).
- **`released=2:131072:2`**: the list still retains two `Payload` instances after removing two references; the byte value is **the payload of elements remaining in the list**, not bytes reclaimed by GC.
- **`weakObservers=2`**: two weak reference wrappers remain; they do not keep referents alive like strong references. **Do not infer** that the two referents have already been reclaimed.
- **`outputFileExists=true`**: JFR dumped a valid file which was then read. The program deletes the file in `finally`.
- The program also enables `jdk.GarbageCollection` but **does not assert any GC event appeared**, because a short example might experience zero GCs during the recording window.

**Note:** the custom event `demo.RetentionCheckpoint` only marks **the application's own decisions to retain/release references**. To see objects truly surviving GC, also observe JFR GC/`OldObjectSample` events, heap statistics, or heap dumps. Stdout makes no claim that "GC freed 131,072 bytes."

### Why Not Force GC in the Demo?

`System.gc()` is a **suggestion**, not a guarantee of when GC will run. Even when GC runs, checking `weak.get() == null` can depend on collector, timing, and residual references. Assertions relying on per-object GC precision make integration tests flaky; test application logic via the data it manages, then analyze GC under controlled workloads.

## 9. Practical JFR Workflow to Investigate a Suspected Leak

### Step 1 — Run a Recording During Real Workload

On a JVM you are authorized to diagnose, with a valid PID and file path:

```bash
jcmd <PID> JFR.start name=HeapDiag settings=profile disk=true maxage=20m maxsize=256m
jcmd <PID> JFR.check
```

This is a **command template**; do not run `<PID>` literally. `settings=profile` collects more data/stacks than `default` and can increase overhead; do not enable heavy profiling indefinitely across all production JVMs. For sensitive systems, start with `settings=default` and add only necessary events/stack traces.

### Step 2 — Observe Multiple GC Cycles

Reproduce the load that increases memory (login/logout, cache warm-up, queue buildup, etc.). Read GC timelines, heap usage, and live-set trends; compare **comparable post-GC points**. Do not just compare two `Runtime.freeMemory()` readings between different bursts.

### Step 3 — Dump with GC Roots When Needed

```bash
jcmd <PID> JFR.dump name=HeapDiag filename=heap-investigation.jfr path-to-gc-roots=true
```

**Warning:** collecting path-to-GC-roots can cause significant pause/CPU overhead. If root paths are unnecessary, dump without this option and start with lighter statistics. Do not treat `path-to-gc-roots=true` as a free flag.

### Step 4 — Inspect Samples and Context via CLI/JMC

```bash
jfr summary heap-investigation.jfr
jfr print --events jdk.OldObjectSample heap-investigation.jfr
jfr print --events jdk.GCHeapSummary heap-investigation.jfr
```

**JDK Mission Control (JMC)** provides Memory/Live Objects/Memory Leak Detection views for trends and references. If no `OldObjectSample` samples appear, do not immediately conclude "no leak"; sampling conditions or duration may have been insufficient. When viewing sampled objects, distinguish **allocation stack trace** (origin) from **GC root path** (retainer).

### Step 5 — Fix the Reference Owner

Locate the collection, cache, listener, queue, `ThreadLocal`, future, or session retaining unneeded objects. Add TTLs, size bounds, listener unregistration, `ThreadLocal.remove()`, or lifecycle-bound cancellation of pending tasks. Once fixed, rerun under an equivalent workload and compare post-GC live set and retention behavior; sample counts may still vary between runs.

### Step 6 — Stop Diagnostics

```bash
jcmd <PID> JFR.stop name=HeapDiag
```

Secure and delete `.jfr` files per policy. Files can contain class names, stack traces, thread names, and business identifiers. Never post raw JFR files or heap dumps publicly just to ask questions.

## 10. Querying `OldObjectSample` in Java 11

In Java 11, use `jdk.jfr.consumer.RecordingFile` to read a completed `.jfr` file. The snippet below is **illustrative only** (requires a `Path path` variable and imports):

```java
try (RecordingFile file = new RecordingFile(path)) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        if (!"jdk.OldObjectSample".equals(
                event.getEventType().getName())) {
            continue;
        }
        if (event.hasField("allocationTime")) {
            System.out.println("allocated=" +
                    event.getInstant("allocationTime"));
        }
        if (event.hasField("objectAge")) {
            System.out.println("age=" +
                    event.getDuration("objectAge"));
        }
        if (event.hasField("lastKnownHeapUsage")) {
            System.out.println("heapUsage=" +
                    event.getLong("lastKnownHeapUsage"));
        }
    }
}
```

**Schema check:** `hasField` only checks field presence, not type or annotations. For `.jfr` data from different JDKs, use `event.getEventType().getField(name)` and `ValueDescriptor.getTypeName()/getAnnotation(...)` to confirm compatibility before calling `getInstant`/`getDuration`. An event type present in metadata **does not guarantee** any event instances exist in the file.

JFR reads data **by sample**; the code above is not a scan of all live objects. `RecordingFile` streams through the file, making it better suited than `readAllEvents` for large files. It is not the real-time streaming API added in newer JDKs (such as `RecordingStream` after Java 11).

## 11. When More Detail Is Needed: Histograms and Heap Dumps

**Histograms** show instance counts and bytes by class at a point in time. On HotSpot:

```bash
jcmd <PID> GC.class_histogram
```

This command can trigger GC/overhead depending on options, JVM, and heap size. Two histograms show only **net count differences by class**, not a per-object birth/death list.

**Heap dump** (typically a `.hprof` file):

```bash
jcmd <PID> GC.heap_dump heap.hprof
```

A heap dump allows tools like Eclipse Memory Analyzer to inspect the object graph, paths to GC roots, dominator tree, and retained sizes. It can be **very large, cause pauses, and contain sensitive data** (tokens, passwords, payloads, user IDs), so capture it only when authorized, with sufficient disk space, and with protection/deletion controls.

A heap dump is a **point-in-time snapshot**, not a full history. If you want to know the exact moment an object became unreachable, a final snapshot cannot replay every prior reference change.

## 12. Common Retaining Patterns That Cause Leaks

| Pattern | Typical Retaining Path | Suggested Fix |
| --- | --- | --- |
| **Unbounded cache** | `static Map` or singleton holding old request values | TTL, size bound, eviction, control key cardinality |
| **Session registry** | Map storing logged-out sessions without removal | Cleanup on logout/timeout, lifecycle tests |
| **Listener/callback** | Long-lived registry retaining listeners of closed components | `removeListener`/unsubscribe per lifecycle |
| **`ThreadLocal`** | Reused worker threads holding stale data | `remove()` in `finally` per task |
| **Unbounded queue** | Backlog holding large requests/messages | Bounded queue, backpressure, timeout, metrics |
| **Pending future/task** | Completion callback capturing closure and object graph | Cancel, timeout, clean up listeners/callbacks |
| **ClassLoader retention** | Threads/caches holding class loader from an old deployment | Clean up resources/threads and references on undeploy |

Illustrative example of a cache requiring lifecycle control:

```java
static final Map<String, byte[]> CACHE = new HashMap<>();

static void remember(String key, byte[] value) {
    CACHE.put(key, value); // No TTL or size limit.
}
```

This is **not a standalone program**; it requires `Map`, `HashMap` imports and a surrounding class. GC cannot free values while the cache still holds strong references to them. Calling `System.gc()` more often **cannot fix** this logic bug.

An actual memory leak is **objects retained unnecessarily beyond their business lifecycle**, not "any object that lives a long time." A properly configured cache can retain objects for a long time entirely legitimately.

## 13. Common Mistakes When Tracking "Live" and "Dead"

| Mistake | What to Remember |
| --- | --- |
| `obj = null` means the object died immediately | Other reference paths may remain, and GC may not have run |
| Exiting a method means all objects are reclaimed | Objects may have escaped into maps/lists/closures |
| `System.gc()` guarantees a full GC finishes | It is a suggestion; do not use it as a deterministic assertion |
| `WeakReference.get() == null` proves reclamation time | No, it only reflects weak reachability/clearing |
| An `OldObjectSample` means that object is a bug | It may be a legitimate long-lived object |
| Seeing no `OldObjectSample` means no leak | Sampling may have missed it |
| High allocation proves a leak | Check live set and root paths, not allocation rate alone |
| A TLAB allocation event fires for every `new` | No, these are allocation-related observations/sampling |
| A histogram drop of 300 objects means 300 objects died | It is only a **net count change** between two points |
| `ObjectCountAfterGC` is a log of each dead object | It is a statistic when enabled/supported |
| Root paths are always collected for free | Must be enabled; can cause pauses |
| `lastKnownHeapUsage` is the sample's retained size | It is heap context, not the sample's own size |
| One increase in heap used is a leak | Need post-GC trend across multiple comparable cycles and loads |
| JFR contains every event since JVM startup | Recording settings, retention, and sampling govern what is kept |
| Java 11 code always has `jdk.ObjectAllocationSample` | That event belongs to newer JDKs; check the current JVM |
| JFR and dump files can be shared publicly | Files may contain sensitive data; protect access/retention |
| Using a finalizer to count object deaths | Unreliable, not a modern Java approach |

## 14. Self-Check Questions

**Question 1:** An array was removed from a `List`, yet it is still stored in a `static Map`. Is it dead?

**Answer:** No. If the `Map` is still reachable from a GC root and holds a strong reference to the array, the object remains alive.

**Question 2:** Can `System.gc()` be used to prove all unreferenced objects are reclaimed immediately?

**Answer:** No. GC timing, algorithms, and whether the suggestion is acted upon are not guaranteed.

**Question 3:** Why does `jdk.ObjectAllocationInNewTLAB` not prove whether an object is alive or dead?

**Answer:** It is a TLAB-allocation-related event; it does not record whether the object stays reachable across GCs or when it is reclaimed.

**Question 4:** Does `jdk.OldObjectSample` show all live objects in the JVM?

**Answer:** No. It samples long-lived objects; with appropriate configuration it can carry allocation and GC root-path information.

**Question 5:** The class count difference after two GCs is `+200`. Can you conclude only 200 objects were created and none died?

**Answer:** No. Many allocations and reclamations may have offset each other. `+200` is only the net difference.

**Question 6:** In the demo, does `released=2:131072:2` mean the JVM just freed 131,072 bytes?

**Answer:** No. 131,072 is the total bytes of the two payloads still held by the application via the list. Two references were removed, but no reclaimed heap bytes were measured.

**Question 7:** Why is path-to-GC-roots helpful for fixing leaks yet shouldn't always be enabled?

**Answer:** It shows the retaining chain from a GC root, but discovering paths carries significant CPU/pause cost.

**Question 8:** Why compare the "post-GC floor" rather than random heap-used readings?

**Answer:** Heap-used between two GCs includes many temporary objects; readings after comparable GCs better reflect the live-set trend.

**Question 9:** When is a heap dump more suitable than JFR?

**Answer:** When deep object-graph, dominator, and retained-size analysis is needed and JFR samples are insufficient to pinpoint the cause, provided you have authorization/resources and can accept the cost.

**Remember:** In **heap profiling on Java 11+**, **live** means still reachable/retained at a suitable measurement point; **no longer reachable** makes an object eligible for GC, not necessarily **already reclaimed by GC**. JFR uses **`jdk.OldObjectSample`** to surface long-lived object samples and retaining paths, **allocation events** to find creation sites, **GC events/statistics** to observe live-set trends, and **heap dumps/histograms** when a fuller snapshot is needed. Never interpret JFR as a death ledger for every object; investigate root references and application data lifecycles.

**Official Documentation:** [Oracle Java SE 11 — Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/11/troubleshoot/troubleshooting-memory-leaks.html); [OpenJDK — JEP 328 Flight Recorder](https://openjdk.org/jeps/328); [Java SE 11 — JFR Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html); [Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html); [Java SE 11 — RecordedObject](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html); [Java SE 11 — WeakReference](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/ref/WeakReference.html); [Dev.java — Configuring JFR](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/).
