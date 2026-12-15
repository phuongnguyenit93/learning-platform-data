# Interaction with Object Alignment, Compressed References, Locks, and Garbage Collectors

> **Chapter:** Compact Object Headers  
> **Module:** `JAVA_VERSION_JAVA25` — Java 25 capabilities applicable in modern development, such as compact source files, module imports, flexible constructor bodies, `ScopedValue`, KDF API, AOT cache, and JFR.  
> **Lesson Focus:** Understand how Compact Object Headers alter object layout in HotSpot; distinguish object alignment, compressed ordinary object pointers, and compressed class pointers; explain impacts on locks, GC, footprint, and performance; and know how to enable, verify, and benchmark on JDK 25.

## 1. Why Reduce Object Header Size?

Every Java object allocated on the heap requires a metadata region managed by the JVM. This metadata helps HotSpot know which class the object belongs to, its lock state, whether an identity hash code has been generated, and information used by garbage collection.

On 64-bit HotSpot, a traditional object header typically occupies:

- **96 bits (12 bytes)** when class pointers are compressed.
- **128 bits (16 bytes)** when class pointers are not compressed.

For small objects containing only a few fields, the header can account for a large share of total size. An application with millions of objects—such as graph nodes, `HashMap` entries, DTOs, cached objects, or tree structures—can spend substantial heap memory on this repeated metadata.

**Compact Object Headers** reduce the header of an object in the Java heap down to **64 bits (8 bytes)** on 64-bit HotSpot. Java 25 promotes this feature from JDK 24's experimental stage to a product feature via **JEP 519**. When enabled, Oracle documentation estimates an average reduction of about **4 bytes per object**; actual savings also depend on field layout and object alignment.

Example scaling calculation:

| Live Objects | Illustrative Average Savings |
|---:|---:|
| 1 million | ~4 MB |
| 10 million | ~40 MB |
| 50 million | ~200 MB |
| 100 million | ~400 MB |

This is a multiplication of the 4-byte/object average, not an exact forecast for every heap. An object with many fields or a large array can have a much smaller header ratio than an empty or very small object.

### 1.1. Expected Benefits

A smaller header can yield several cascading benefits:

1. The same number of objects requires less heap space.
2. Within the same heap limit, an application can hold more objects before hitting memory pressure thresholds.
3. Objects sit closer together, potentially improving data locality and CPU cache utilization.
4. Allocation and GC may process fewer bytes for the same set of objects.
5. Certain object-dense workloads may see higher throughput or lower latency.

There is no guarantee every application will run faster. If an application primarily holds large byte arrays, direct buffers, off-heap data, or a small number of large objects, headers account for only a minor portion of total memory. In those cases, the benefit may be negligible.

## 2. Compact Object Headers in Java 25: Status and How to Enable

The feature's version history is as follows:

| Version | Status |
|---|---|
| JDK 24 | JEP 450, experimental; required unlocking experimental VM options |
| **JDK 25** | JEP 519, product feature; can be enabled directly with `-XX:+UseCompactObjectHeaders` |
| JDK 25 default | **Off**; applications only use compact headers when explicitly enabled |
| Newer JDKs | Check the release notes for the exact version and vendor before assuming defaults have changed |

Command to enable on Java 25:

```bash
java -XX:+UseCompactObjectHeaders -jar app.jar
```

There is no need to add `-XX:+UnlockExperimentalVMOptions` for JDK 25. The `UseCompactObjectHeaders` flag is already a product option. Do not copy the old JDK 24 experimental enablement command into Java 25 guides.

You can inspect flag values reported by the JVM:

```bash
java -XX:+PrintFlagsFinal -version
```

On Linux/macOS, you can filter:

```bash
java -XX:+PrintFlagsFinal -version | grep UseCompactObjectHeaders
```

On PowerShell:

```powershell
java -XX:+PrintFlagsFinal -version | Select-String UseCompactObjectHeaders
```

The expected output when enabled is `true` with the flag recorded as coming from the command line. To inspect flags of a running process, use:

```bash
jcmd <pid> VM.flags -all
```

Do not merely see a flag in a deployment script and conclude the JVM actually used it. Verify the exact JDK executable, target process/container, and effective configuration.

### 2.1. Toggling On/Off for Control Comparisons

In JDK 25, the default is off. Two benchmark variants can be written as follows:

```bash
# Baseline: traditional header per JDK 25 default
java -Xms4g -Xmx4g -jar app.jar

# Candidate: compact object headers
java -Xms4g -Xmx4g \
     -XX:+UseCompactObjectHeaders \
     -jar app.jar
```

When forcing an explicit baseline in a script:

```bash
java -XX:-UseCompactObjectHeaders -jar app.jar
```

Use the same JDK 25 build, GC, heap size, CPU limit, container limit, dataset, and workload when comparing. Never compare a Java 24 experimental run against a Java 25 product run and attribute every difference to headers.

### 2.2. Status Update on JDK 27

This lesson belongs to the Java 25 module, but when applying it in current environments you should note the default change in newer JDKs:

| Version | Compact Header Default | Control Mechanism |
|---|---|---|
| JDK 25 | Off | Enable with `-XX:+UseCompactObjectHeaders` |
| JDK 26 | Off | Enable with `-XX:+UseCompactObjectHeaders` |
| **JDK 27** | **Enabled by default** | Can disable with `-XX:-UseCompactObjectHeaders` for controls or regression investigation |

JDK 27 makes compact headers the default layout via **JEP 534 — Compact Object Headers by Default**. Consequently, on JDK 27, normal commands already use compact headers; comparing against the legacy layout requires explicitly passing `-XX:-UseCompactObjectHeaders`. Oracle notes that this disable flag is planned for deprecation and removal in a future release, so use it only for intentional control tests—do not build long-term deployment policies around retaining the old layout.

A related change: `UseCompressedClassPointers` was deprecated in JDK 25 and became obsolete/removed in JDK 27. Do not pass this flag to try toggling class pointer compression; HotSpot JDK 27 always compresses class pointers in objects. Compact headers use this encoding as part of the layout.

Example control benchmark on JDK 27:

```bash
# JDK 27: compact headers enabled by default
java -Xms4g -Xmx4g -jar app.jar

# JDK 27: legacy layout for short-term control comparison
java -Xms4g -Xmx4g \
     -XX:-UseCompactObjectHeaders \
     -jar app.jar
```

## 3. Object Layout: Header, Fields, Array Length, and Padding

A HotSpot object can be visualized conceptually as follows:

```text
Standard object (64-bit HotSpot, compressed class pointer)
+-------------------------------+
| Mark word                     | 8 bytes
+-------------------------------+
| Compressed class pointer      | 4 bytes
+-------------------------------+
| Instance fields               | variable size
+-------------------------------+
| Alignment padding             | if needed
+-------------------------------+

Compact Object Header
+-------------------------------+
| Packed 64-bit object header    | 8 bytes
| (class + mark/GC/lock metadata)|
+-------------------------------+
| Instance fields               | variable size
+-------------------------------+
| Alignment padding             | if needed
+-------------------------------+
```

In the traditional header, the mark word and class pointer sit in two separate parts. The compact header packs class information into a shared 64-bit region alongside other metadata. With the compact layout, the compressed class pointer uses a smaller encoding to fit inside the header.

**The header is not the entire object.** Object size also depends on:

- Instance fields and their data types.
- Padding so fields satisfy natural alignment.
- Trailing padding so the next object's address satisfies object alignment.
- Array length and element layout if it is an array.
- HotSpot's specific layout rules on the running platform.

Therefore, reducing the header from 12/16 bytes down to 8 bytes does not mean every object shrinks by exactly 4/8 bytes. Some objects save more due to reduced padding; some save less after alignment rounding; and large objects show a tiny percentage difference.

### 3.1. Padding Example

Suppose an object has one `int`:

```java
final class Counter {
    int value;
}
```

Assuming the runtime uses 8-byte object alignment:

- A traditional header with compressed class pointer takes 12 bytes.
- The `int` field takes 4 bytes.
- Total is 16 bytes, already a multiple of 8.
- A compact header takes 8 bytes, plus 4 bytes for the `int` field.
- Raw payload is 12 bytes, then rounded up to 16 bytes.

In this simple example, final instance size can remain 16 bytes because trailing object padding absorbs the reduced header bytes. A class with no fields or a different combination of fields may yield different savings.

Do not use this example to deduce the size of every class. To know actual layouts, measure with an object-layout tool on the exact JDK and flags being deployed.

## 4. How Does Object Alignment (`ObjectAlignmentInBytes`) Affect This?

**Object alignment** dictates that an object's starting address on the heap must meet a specific byte boundary. In HotSpot, the default is typically **8 bytes**. JDK 25 allows `ObjectAlignmentInBytes` to be a power of 2 between 8 and 256 bytes.

An object may require padding so its allocated size is a multiple of the alignment. Larger alignment can create extra gaps between objects.

Conceptual example with 8-byte alignment:

```text
Object A: starts at offset 0, occupies 24 bytes
Object B: starts at offset 24
Object C: starts at offset 40
```

With 16-byte alignment, Object B or C might have to start at the next 16-byte boundary, creating additional padding depending on object sizes. This is an illustrative example, not fixed JVM addresses or layouts.

### 4.1. Why Does Alignment Relate to Compressed References?

Compressed oops represent object references as 32-bit offsets scaled by the object alignment, rather than storing a full 64-bit native address. With 8-byte alignment, a 32-bit offset can address roughly a 32 GB heap under the standard model.

The JDK describes the addressable heap limit by alignment:

\[
\text{Compressed pointer range} \approx 4\text{ GB} \times \text{ObjectAlignmentInBytes}
\]

| Object Alignment | Theoretical Addressable Range per Formula |
|---:|---:|
| 8 bytes (default) | ~32 GB |
| 16 bytes | ~64 GB |
| 32 bytes | ~128 GB |
| 64 bytes | ~256 GB |

This is a theoretical addressing range from the encoding, not a recommendation to size the heap to that exact number. Actual allocation capacity also depends on platform, how the JVM lays out the heap, and runtime limits.

### 4.2. Large Alignment Can Negate Memory Savings

Increasing alignment can allow compressed oops to address larger heaps, but small objects may incur more padding. If a workload has millions of small objects, extra padding can offset part of the compact header benefit.

Do not increase `ObjectAlignmentInBytes` solely to exceed the compressed oops limit without benchmarking. Measure simultaneously:

- Object sizes after alignment.
- Live heap and allocation rate.
- Ratio of small objects to large objects.
- GC frequency, pause time, and throughput.
- Actual container memory usage.

### 4.3. Do Not Confuse Object Alignment with Field Alignment

`long` or `double` fields have their own layout requirements; the JVM may place fields according to natural alignment and insert padding between fields. `ObjectAlignmentInBytes` governs the alignment of objects on the heap, not a directive for developers to manually arrange fields.

Do not add dummy fields or reorder fields in a class merely to "force" compact headers. Let HotSpot decide the layout, then inspect it with appropriate measurement tools.

## 5. Compressed OOPs and Compressed Class Pointers Are Distinct Concepts

Both pointer types share the word "compressed," yet they point to different kinds of data:

| Concept | Points To | Purpose |
|---|---|---|
| **Compressed ordinary object pointers (compressed oops)** | Other objects on the Java heap | Stores object references more compactly than 64-bit native pointers |
| **Compressed class pointers** | Class metadata (`Klass`) managed by HotSpot | Stores class identity in the object header using a smaller encoding |
| **Compact Object Headers** | Object header layout | Combines class metadata and mark/GC/lock metadata into 64 bits |

Example:

```java
final class Order {
    Customer customer;
    Address shippingAddress;
}
```

`customer` and `shippingAddress` are references to objects on the heap. These are the references that can be represented using compressed oops.

The metadata identifying that the object belongs to class `Order` is a JVM-managed class pointer. It belongs to compressed class pointers, not the compressed oop of the `customer` field.

### 5.1. Compact Headers Require Compressed Class Pointers

Compact Object Headers place the class pointer inside the same 64-bit region. HotSpot uses a compressed class pointer encoding with fewer bits dedicated to class identity than in the traditional layout; JDK 25 documentation states a limit of approximately **4 million distinct loaded classes** when the feature is enabled.

This limit is rarely hit by typical server applications, but evaluate it for systems that:

- Generate large numbers of classes dynamically via bytecode generation.
- Keep many class loaders alive concurrently.
- Include plugin engines or dynamic code-deployment platforms.
- Run workloads that continuously generate classes over long periods.

If a system might approach the class limit, measure actual loaded/unloaded class counts and test with the feature flag in a representative environment.

### 5.2. Compressed OOPs Are Not Synonymous with Compact Headers

Compressed oops are an object-reference compression mechanism; compact headers are a way of packing metadata at the start of an object. Both mechanisms interact in heap layout, but their names cannot be used interchangeably.

JDK 25 ships separate CDS archives for compact header configurations with and without compressed oops. That reflects two distinct runtime options; you must not infer that enabling compact headers implies compressed oops are always enabled or always disabled.

Compressed oops are typically enabled automatically by the JVM when heap size and platform are suitable. Before intervening, check effective flags:

```bash
java -XX:+PrintFlagsFinal -version
```

Do not tweak internal flags controlling class pointer encoding to try bypassing the class-count limit. Use configurations supported by JDK documentation and verify against your exact JVM build.

## 6. Interaction with Locking: `synchronized`, Mark Word, and ObjectMonitorTable

Java objects have an associated monitor. When `synchronized` is used, the JVM manages lock state; when multiple threads contend or operations like `wait()`/`notify()` are needed, the JVM may transition to an inflated monitor.

Because Compact Object Headers shrink the header to 64 bits, HotSpot must manage lock state while still preserving class metadata, identity hash code, and GC information. In the compact layout, lock state bits reside in the header; when an inflated monitor is needed, the JVM uses **ObjectMonitorTable** to look up the corresponding monitor structure instead of storing a full monitor pointer directly in the header.

Practical implications:

- Java's synchronization rules remain unchanged.
- `synchronized`, `wait()`, `notify()`, and `notifyAll()` preserve their Java Memory Model semantics.
- The compact header still represents lock state and coordinates with identity hash codes.
- HotSpot's internal monitor mechanism may change how monitors are looked up and managed.
- Workloads with high lock contention need dedicated benchmarks because locking costs may change across fast-lock paths, inflation, and monitor lookups.

### 6.1. Application Code Needs No Changes

```java
final class Inventory {
    private int available;

    Inventory(int initial) {
        this.available = initial;
    }

    synchronized boolean reserve(int quantity) {
        if (quantity <= 0 || quantity > available) {
            return false;
        }

        available -= quantity;
        return true;
    }

    synchronized int available() {
        return available;
    }
}
```

Enabling compact headers does not require rewriting `synchronized`. The JVM handles header layout and monitor implementation. Do not replace `synchronized` with another mechanism merely because compact headers are enabled.

### 6.2. Uncontended vs. Contended Locks

An uncontended `synchronized` block usually takes a lightweight path. When multiple threads contend on an object or a thread calls `wait()`, the JVM may require an inflated monitor and manage its lifecycle.

A compact header holds fewer bits, so the implementation cannot simply overwrite the mark word with a native monitor pointer as in the traditional layout. `ObjectMonitorTable` is part of the mechanism coordinating that behavior.

This does not mean every `synchronized` entry must consult the table. HotSpot has fast locking paths and only requires full monitor structures when runtime conditions demand them.

### 6.3. Identity Hash Code Preserves Its Contract

```java
Object key = new Object();

int first = System.identityHashCode(key);
int second = System.identityHashCode(key);

assert first == second;
```

Compact headers do not alter the contract of `System.identityHashCode`. The JVM still guarantees a stable identity hash value per API semantics over the object's lifetime. How that value is stored and coordinated with lock state is a HotSpot internal detail.

Do not read the mark word directly with `Unsafe` or assume a fixed bit layout. Such assumptions are implementation-dependent and can break across JDKs, vendors, architectures, or flags.

### 6.4. Do Not Extrapolate a Whole Application from a Standalone Lock Benchmark

If an application mostly uses immutable objects with low contention, locking changes may have almost no effect. If a workload has heavy monitor contention, `wait/notify`, or synchronization on shared objects, run dedicated benchmarks measuring:

- Uncontended throughput.
- Throughput as contending threads increase.
- Monitor wait time and p95/p99 latency.
- Monitor inflation counts and lock hold times.
- CPU utilization under contention.

JFR can help observe monitor contention, but cross-check against real workloads rather than relying solely on a synthetic `synchronized` microbenchmark.

## 7. Interaction with Garbage Collectors

Object headers contain metadata that GC and runtime coordinate on when marking, relocating, or reclaiming objects. Compact headers must retain enough information within the smaller 64-bit space.

Key metadata groups include:

- **Object age:** object age tracked by generational collectors for promotion policies between generations.
- **Forwarding state:** when a collector relocates an object, the runtime needs a way to identify that it moved to a new location or preserve required header state.
- **Class identity:** the collector and runtime still need to know which class an object belongs to.
- **Identity hash code:** once computed, the value must be preserved across object relocations.
- **Lock state:** an object may be synchronized or have an associated monitor; GC must coordinate with the runtime to preserve semantics.

Compact Object Headers is not a new garbage collector. It is an object layout change that collectors and related runtime paths must understand.

### 7.1. Generational GC and Object Age

Generational collectors distinguish newly allocated objects from objects that survive multiple collection cycles. Age information informs when an object is promoted from the young generation to the old generation.

When compact headers pack metadata, age bits remain represented. This allows GC to continue applying generational policies without requiring application code changes.

### 7.2. Moving/Compacting GC and Forwarding

G1, Parallel, and collectors that relocate objects must coordinate header state with copying/evacuation. When an object is moved, the runtime must preserve or restore required metadata such as class identity, identity hash, and lock state.

A smaller header makes layout and bit usage more intricate, yet preserving state is HotSpot's responsibility. Application code does not manually update references when GC moves objects; the JVM continues to guarantee reference semantics.

### 7.3. ZGC and Other Collectors

Each collector manages metadata, relocation, and pointer barriers in its own way. Do not assume all collectors use the exact same bit layout or forwarding path.

When deploying compact headers, validate the exact combination of:

- JDK vendor and build.
- Selected garbage collector.
- CPU architecture.
- Object alignment.
- Other JVM options affecting heap and class pointers.

If an application uses ZGC or Shenandoah for low latency, benchmark with that exact collector. Never choose a collector purely because of compact headers; the two choices address different concerns: headers alter object footprint, while the collector governs collection policy.

## 8. Combined Impact on Heap and GC

Shrinking headers can reduce live heap bytes, but you should not automatically assume GC pauses shrink proportionally.

### 8.1. When Heap Footprint Shrinks

If an application retains tens of millions of small objects, header savings can be substantial. Within a fixed heap limit, a smaller live set can:

- Increase headroom before the heap hits pressure thresholds.
- Reduce bytes copied during relocating collections.
- Increase the number of objects that fit in the same heap.
- Lower memory bandwidth required for certain scanning/copying operations.
- Improve data locality when objects sit closer together.

### 8.2. Why GC Pauses Do Not Necessarily Shrink by 4 Bytes/Object

GC pauses depend on many factors: object count, bytes scanned/copied, reference graphs, remembered sets, card tables, concurrency levels, CPU, and heap settings. Compact headers reduce per-object metadata, but do not eliminate all collector overhead.

For example, an application whose memory sits mostly in 10 MB `byte[]` arrays or direct buffers may see tiny header gains. Conversely, a cache holding 30 million small `Entry` objects can benefit much more noticeably.

### 8.3. Allocation Rate and Live Set Are Two Different Numbers

- **Allocation rate:** object bytes allocated per second.
- **Live set:** data remaining reachable after GC completes.
- **Heap occupancy:** amount of heap currently used at a given point.
- **RSS / container memory:** resident memory occupied by the process at the OS level.

Smaller headers can reduce allocation bytes and live heap, yet RSS does not necessarily drop at the same rate because the JVM may retain committed heap, code cache, metaspace, thread stacks, and native memory. Measure the exact metric you want to optimize instead of looking only at `-Xmx` or RSS.

## 9. Checking Actual Configuration Before Enabling

Before enabling compact headers, record the current runtime configuration:

```bash
java -version
java -XX:+PrintFlagsFinal -version
```

Focus on relevant flags:

| Flag | What to Understand |
|---|---|
| `UseCompactObjectHeaders` | Whether compact headers are enabled |
| `UseCompressedOops` | Whether heap object references are compressed |
| `ObjectAlignmentInBytes` | Current object alignment |
| `UseG1GC`, `UseZGC`, `UseShenandoahGC` | Selected collector |
| `InitialHeapSize`, `MaxHeapSize` | Actual initial/max heap |
| `UseCompressedClassPointers` | Do not configure as a tuning knob: deprecated in JDK 25 and obsolete/removed in JDK 27 |

Compact headers use compressed class pointer encoding as part of the layout. Do not control class-pointer mode via internal flags. On JDK 27, class pointers are always compressed; if a vendor has backports or custom changes, check the release notes for that specific build.

On a running JVM, inspect flags with:

```bash
jcmd <pid> VM.flags -all
```

If running inside a container, ensure `jcmd` accesses the proper PID namespace and process. Never use output from a developer's host JVM to infer the JVM configuration inside a pod.

## 10. Inspecting Object Layout with Java Object Layout (JOL)

The JVM provides no standard Java API for applications to query the exact byte size of arbitrary objects. Layout is an implementation detail. When you need to inspect HotSpot layout, use **Java Object Layout (JOL)** in tests or a diagnostic harness.

Example:

```java
import org.openjdk.jol.info.ClassLayout;

final class OrderEntry {
    int quantity;
    long productId;
    Object metadata;
}

public class LayoutProbe {
    public static void main(String[] args) {
        OrderEntry entry = new OrderEntry();

        System.out.println(
                ClassLayout.parseInstance(entry).toPrintable());
    }
}
```

Run the same class with two configurations:

```bash
# Traditional header per JDK 25 default
java -cp jol-core.jar:app-classes LayoutProbe

# Compact Object Headers
java -XX:+UseCompactObjectHeaders \
     -cp jol-core.jar:app-classes LayoutProbe
```

On Windows, classpaths use `;` instead of `:`:

```powershell
java -XX:+UseCompactObjectHeaders -cp "jol-core.jar;app-classes" LayoutProbe
```

JOL reveals the header, field offsets, alignment gaps, and instance size for the current runtime. Results can vary with JDK build, architecture, GC, and JVM flags. Do not treat byte counts reported by JOL as an application API contract.

**Note:** JOL is an external library; add it to test/diagnostic scope rather than bundling it as a runtime service dependency just to enable compact headers.

## 11. Controlled Benchmarking Before Deployment

Compact Object Headers is a layout optimization option. Decide based on your workload rather than solely on the 4-byte/object average savings.

### 11.1. Setting Up Baseline and Compact Variants

Keep the same JDK 25 vendor/build, artifact, GC, heap, CPU quota, container memory limit, dataset, and workload. Change only the compact headers flag.

```bash
# A. Baseline: compact headers disabled by default in JDK 25
java -Xms4g -Xmx4g \
     -Xlog:gc*:file=gc-baseline.log:time,uptime,level,tags \
     -jar app.jar

# B. Compact Object Headers
java -Xms4g -Xmx4g \
     -XX:+UseCompactObjectHeaders \
     -Xlog:gc*:file=gc-compact.log:time,uptime,level,tags \
     -jar app.jar
```

If production uses G1, keep G1 in both runs. If production uses ZGC or Shenandoah, repeat the benchmark with that exact collector. Never change GC, heap size, and object headers at the same time, or you will not know which factor caused the difference.

### 11.2. Data and Metrics to Collect

| Category | Metrics | Goal |
|---|---|---|
| Heap | Post-GC live set, heap used/committed | See whether live data becomes smaller |
| Allocation | Bytes allocated/second, object allocation count | See how allocation cost changes |
| GC | Frequency, pauses, concurrent cycle time, bytes copied | See whether GC is genuinely lighter |
| Performance | Throughput, p50/p95/p99 latency | Measure user-perceived impact |
| CPU | CPU utilization, cycles/instructions if tooling available | Detect layout/locking trade-offs |
| Synchronization | Monitor contention, lock wait time | Detect workloads impacted by lock paths |
| Process memory | RSS, committed heap, metaspace, native memory | Distinguish heap savings from RSS |
| Object layout | Instance size, alignment gaps, field offsets | Confirm small classes save as expected |

Run adequate warm-up and multiple measurement iterations. Alternate baseline/compact run order to reduce bias from CPU frequency scaling, OS caches, and machine load. For services, use load tests with production-like request distributions and concurrency.

### 11.3. Example of Reading Results

Suppose a caching service holds 25 million small `Entry` objects:

| Metric | Baseline | Compact Headers |
|---|---:|---:|
| Post-GC live heap | 3.2 GB | 3.08 GB |
| Throughput | 48,000 req/s | 50,500 req/s |
| p99 latency | 42 ms | 39 ms |
| Total GC pause in 10 minutes | 1.8 s | 1.6 s |
| RSS | 4.1 GB | 4.0 GB |

These are **hypothetical numbers for illustration**, not guaranteed JDK 25 benchmark results. They illustrate that one change can affect live heap, throughput, and latency simultaneously, yet not in equal proportions.

If heap shrinks while throughput stays flat, the feature can still add value for deployment density. If throughput rises while p99 worsens, check SLO targets and variance. Never decide from a single metric.

### 11.4. Heap Sizing Considerations After Enabling

Do not immediately lower `-Xmx` upon seeing a lower heap footprint in a single test. First check:

- Live set at peak workload.
- Allocation spikes and pre-GC headroom.
- Burst traffic and concurrent request counts.
- Native memory, thread stacks, and direct buffers.
- Container memory limits and OS-level OOM risk.

Only after collecting stable data should you step down heap size incrementally and re-benchmark. The goal is reducing total resources while preserving SLOs and operational safety margins.

## 12. When Do Compact Headers Deliver Clear Value?

| Workload Type | Likelihood of Benefit | Reason |
|---|---|---|
| Caches holding tens of millions of small objects | Higher | Headers account for a significant share of each entry |
| Graphs, ASTs, trees, or node-heavy object models | Higher | Many small interconnected objects |
| Deserialization producing many DTOs/records | Potentially high | High object count and dense allocation |
| Messaging pipelines creating many wrappers/events | Potentially high | Many short-lived objects or objects surviving several GCs |
| Apps mostly processing large `byte[]`/primitive arrays | Usually lower | Payloads dominate memory usage |
| Apps using direct/off-heap buffers | Lower | Primary data sits outside heap object headers |
| Services with few objects and low heap pressure | Usually lower | Headers are a minor fraction |
| High monitor-contention workloads | Measure carefully | Lock implementation and contention may affect results |
| Apps generating huge numbers of dynamic classes | Check limits | Compact class pointers have a class-count limit |

### 12.1. Impact on Deployment Density

If a pod retains many small objects and compact headers shrink the live heap, you may run the same workload with a smaller heap or pack more pods per node. However, container memory requests/limits also cover:

- Committed Java heap.
- Metaspace and compressed class space.
- Code cache.
- Thread stacks.
- Direct buffers and native allocations.
- JVM, agents, and native libraries.

Do not cut Kubernetes memory limits by the exact heap-savings percentage. Measure RSS and peak process memory under heavy load.

## 13. Things That Do Not Change and Limits to Remember

| Claim | Reality |
|---|---|
| Compact headers change the Java object model | Changes internal HotSpot layout; Java source/APIs do not change |
| Every object shrinks by exactly 4 bytes | Docs cite an average; padding and field layout dictate actual savings |
| Enabling compact headers automatically disables compressed oops | False; the two mechanisms are separate |
| Enabling compact headers automatically makes GC faster | Can reduce heap data; pause/throughput also depend on collector and workload |
| `synchronized` stops working as before | Java semantics remain intact; HotSpot changes internal monitor management |
| Compact headers are always faster | Not guaranteed; benchmark real workloads |
| Code changes are required for compatibility | Usually not; audit only code relying on internal layout/Unsafe/agents |
| This is a portable Java API across all JVMs | No; it is a HotSpot option—verify vendor/runtime |

### 13.1. Compatibility with Native Libraries and Tooling

Normal Java applications do not see object headers. However, certain tools can read internal layouts:

- Java agents or native agents using JVMTI.
- Heap inspection tools, debuggers, or the Serviceability Agent.
- Internal code using `Unsafe` or native code relying on layout offsets.
- Profilers or instrumentation inspecting object headers.

These tools must be compatible with JDK 25 and the compact headers configuration. Do not assume an older agent supports the new layout merely because it runs on the same major version.

### 13.2. Do Not Manipulate the Mark Word Manually

The mark word is a HotSpot internal detail, not an accessible Java field. Never use `Unsafe` or native pointer arithmetic to modify lock bits, age, identity hash, or forwarding metadata. Doing so can corrupt the heap, crash the JVM, or break synchronization semantics.

## 14. Common Issues and Diagnosis

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| JVM reports unrecognized option | Runtime is not a HotSpot build supporting the flag or wrong JDK | Check `java -version`, vendor, and `java -XX:+PrintFlagsFinal -version` |
| Added `UnlockExperimentalVMOptions` unnecessarily | Copied JDK 24 guide | On JDK 25, use `-XX:+UseCompactObjectHeaders` directly |
| Flag appears in script yet runtime reports false | Script launches a different JVM or option is overridden | Check command line and `jcmd <pid> VM.flags -all` |
| Heap shrinks less than expected | Workload has few small objects, many arrays/direct buffers, or padding | Use JOL, heap histogram, and allocation profiling |
| Heap shrinks yet RSS barely changes | Heap remains committed, native memory dominates | Measure heap, metaspace, thread stacks, direct memory, and RSS separately |
| Throughput drops in locking workload | Contention/monitor management changed | Benchmark lock contention; inspect JFR monitor events |
| p99 rises while average drops | Certain synchronization paths or allocation outliers affected | Compare p95/p99, thread states, GC, and lock waits |
| Legacy heap/profiler tool fails | Agent assumes traditional object layout | Upgrade agent/tool and retest with compact headers |
| Dynamic class loading hits limit | Class count approaches encoding limit | Measure loaded/unloaded classes and evaluate classloader design |
| Increased alignment yet heap does not shrink | Trailing object padding increased | Revert to default alignment and compare layouts |

### Diagnostic Sequence

1. Confirm the exact 64-bit JDK 25 HotSpot vendor/build.
2. Confirm `UseCompactObjectHeaders` is genuinely `true`.
3. Record compressed oops, object alignment, GC, and heap flags.
4. Use JOL or a heap histogram to identify which classes account for the most objects.
5. Measure live heap and allocation rate before/after.
6. If regressions appear, inspect lock contention, GC behavior, and agents.
7. Disable compact headers in a control run to determine whether the regression is tied to the new layout.

## 15. Practice Exercises and Completion Criteria

### Exercise 1 — Calculate Potential Heap Savings

A service retains 18 million small objects and assumes an average reduction of 4 bytes/object. Compute the theoretical bytes/MB saved. Why must that number not be used as a guaranteed RSS reduction?

### Exercise 2 — Distinguish Two Compressed Pointer Types

A class has two fields: `Customer customer` and `Address address`. Explain how these two fields relate to compressed oops and how they differ from the class pointer in the header.

### Exercise 3 — Choosing Object Alignment

An application needs a heap larger than 32 GB and is considering raising `ObjectAlignmentInBytes` from 8 to 16. Explain how the compressed oop range expands, how much memory might be lost to padding in return, and what needs to be measured.

### Exercise 4 — Lock Contention

A service has many threads calling `synchronized` on the same object. Propose a benchmark comparing compact headers and baseline, including throughput, monitor wait time, p99, and CPU. Why can you not conclude solely from an uncontended lock benchmark?

### Exercise 5 — GC Interaction

A cache holds 30 million small objects surviving multiple young GCs. Explain what roles object age and forwarding state play at runtime, and why shrinking headers can shrink the heap without guaranteeing a proportional drop in pause time.

### Exercise 6 — Verification on JDK 25

Write two commands running the same application with identical `-Xms`/`-Xmx`—one baseline and one with compact headers enabled. State how to confirm the flag is effective and list at least five metrics to collect.

### Completion Criteria

You have completed this lesson when you can:

1. Explain why a traditional header takes 96 or 128 bits and how compact headers shrink it to 64 bits.
2. State the exact status by version: JDK 25 has JEP 519 as a product feature disabled by default; JDK 27 enables compact headers by default via JEP 534.
3. Distinguish object alignment, compressed oops, and compressed class pointers.
4. Explain the relationship between alignment, compressed oop address range, and padding.
5. Recognize the ~4 million loaded classes limit when compact headers are enabled.
6. Explain runtime impacts on the mark word, `synchronized`, monitor inflation, and `ObjectMonitorTable`.
7. Describe the object age, forwarding, class identity, and identity hash metadata that GC/runtime must preserve.
8. Use `PrintFlagsFinal`, `jcmd`, and JOL to verify configurations and layouts.
9. Design a controlled benchmark with a baseline, identical workload, and measurements of heap, GC, latency, throughput, and RSS.
10. Avoid treating compact headers as a new GC, a portable Java API, or an optimization guaranteed to help every workload.

### References

1. [JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): promotes Compact Object Headers to a product feature in JDK 25.
2. [JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): design context and initial experimental phase in JDK 24.
3. [Oracle JDK 25 — The `java` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `UseCompactObjectHeaders`, compressed oops, and `ObjectAlignmentInBytes`.
4. [Oracle JDK 25 — Garbage Collection Tuning Guide, Other Considerations](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html): compact header size, class-count limit, and related metadata.
5. [Oracle JDK 25 — HotSpot Performance Enhancements](https://docs.oracle.com/en/java/javase/25/vm/java-hotspot-virtual-machine-performance-enhancements.html): compressed ordinary object pointers and offset decoding.
6. [OpenJDK — ObjectMonitorTable](https://wiki.openjdk.org/display/HotSpot/ObjectMonitorTable): monitor table design and internal monitor management.
7. [Java Object Layout (JOL)](https://openjdk.org/projects/code-tools/jol/): tool for inspecting JVM object layouts.
8. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): compact headers enabled by default via JEP 534 and `UseCompressedClassPointers` removed.

> **Current Note:** JDK 25 promotes Compact Object Headers to a product feature yet keeps it disabled by default; JDK 27 enables this layout by default. When benchmarking on JDK 27, explicitly disable it with `-XX:-UseCompactObjectHeaders` if a legacy-header baseline is needed. Do not use the removed `UseCompressedClassPointers`, do not treat internal bit layouts as APIs, do not rely on biased locking or stack-locking from older docs, and always benchmark on the exact target JDK vendor/build, GC, alignment, and workload prior to deployment.
