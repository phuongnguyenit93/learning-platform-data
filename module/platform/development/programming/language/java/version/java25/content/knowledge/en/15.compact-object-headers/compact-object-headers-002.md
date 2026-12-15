# Object Header Structure and Impact on Heap Object Size

## 1. Why Does an Object's Header Affect Memory?

Every Java object allocated by HotSpot on the heap requires a metadata region for the JVM to identify the object's class, manage synchronization state, and support the garbage collector. This region is called the **object header**. The header exists even when an object declares no business fields at all.

For applications that allocate millions or hundreds of millions of small objects, a few header bytes per object can add up to a considerable portion of the heap. For instance, an object graph composed of nodes, wrappers, collection entries, and DTOs typically contains very many small objects; header and padding overhead can be large relative to the actual business data.

**Compact Object Headers (JEP 519)** became an official feature in **Java 25**. On 64-bit HotSpot, this mechanism reduces the object header from **96 or 128 bits down to 64 bits** by encoding class information inside the compact header. Oracle notes an average reduction of about **4 bytes per object**; actual savings depend on object count, fields, alignment, and workload characteristics.

The lesson **Object Header Structure and Impact on Heap Object Size**, in the **Compact Object Headers** chapter of the **JAVA_VERSION_JAVA25** track, focuses on:

1. The components inside HotSpot's object header.
2. How the compact header combines mark information and the class pointer.
3. Why shrinking the header can lower heap footprint and GC pressure.
4. Distinguishing headers, fields, array length, compressed references, and padding.
5. Enabling and verifying the feature on JDK 25.
6. Measuring object layout with JOL and comparing workloads with and without compact headers.
7. Identifying the class count limit and JDK upgrade implications.

**Scope:** this is an implementation detail of **64-bit HotSpot JVM**, not an object-layout guarantee of the Java Language Specification. Other JVM vendors, architectures, and versions may organize objects differently.

## 2. Feature Status by JDK Version

Compact Object Headers progressed through the following milestones:

| Version | Status | Key Takeaways |
| --- | --- | --- |
| **JDK 24 – JEP 450** | Experimental | Could be tested using the experimental unlock flag and the compact header flag. |
| **JDK 25 – JEP 519** | Product feature, no longer experimental | Can be enabled with **-XX:+UseCompactObjectHeaders**; still disabled by default in JDK 25. |
| **JDK 26** | Continues to be supported | Can still be explicitly enabled via runtime configuration. |
| **JDK 27 – JEP 534** | Enabled by default in HotSpot | Compact headers are enabled by default; can be temporarily disabled with **-XX:-UseCompactObjectHeaders** for A/B testing or handling regressions. |

For applications running directly on **JDK 25**, use:

~~~bash
java -XX:+UseCompactObjectHeaders -jar app.jar
~~~

There is no need to add **-XX:+UnlockExperimentalVMOptions** on JDK 25. The experimental unlock flag belonged to the JDK 24 phase; copying the older command into Java 25 guides is unnecessary.

If an application runs on JDK 27, compact headers are already enabled by default. When testing the impact against the legacy layout, you can run a control process with:

~~~bash
java -XX:-UseCompactObjectHeaders -jar app.jar
~~~

The distinction between JDK 25 and JDK 27 matters when reading deployment configurations: **being finalized in Java 25 does not mean it is enabled by default in Java 25**.

## 3. What Does a Traditional Object Header Contain?

On 64-bit HotSpot, a traditional object header has two main components:

1. **Mark word:** a multi-purpose metadata area. Depending on state, it supports lock/monitor state, identity hash code, object age, and internal information for GC.
2. **Class pointer (Klass pointer):** a reference to metadata describing the actual class of the object. This metadata lives outside the Java heap in HotSpot's class metadata area.

When compressed class pointers are used, the class pointer is represented in 32 bits; the mark word remains 64 bits. Thus, a traditional header is typically **96 bits (12 bytes)**. If the class pointer is uncompressed, the header can be **128 bits (16 bytes)**.

~~~text
HotSpot 64-bit, compressed class pointers:

+-------------------------------+
| Mark word                 64b |
+-------------------------------+
| Compressed class pointer  32b |
+-------------------------------+
| Total header              96b |
+-------------------------------+

HotSpot 64-bit, full class pointer:

+-------------------------------+
| Mark word                 64b |
+-------------------------------+
| Class pointer             64b |
+-------------------------------+
| Total header             128b |
+-------------------------------+
~~~

This is a conceptual diagram illustrating sizes. Field placement, padding, and array-specific extensions also depend on object type and VM configuration.

### The Mark Word Is Not Just a Lock Flag

The name **mark word** sometimes leads newcomers to think it is just a GC mark bit. In reality, HotSpot uses this region for several internal purposes. Bit interpretation changes according to object state—such as unlocked, locked, having an identity hash, or being in a GC-related state.

Applications must not read or decode the mark word themselves. These details belong to the JVM implementation and can change between versions.

## 4. How Do Compact Object Headers Change the Structure?

Compact Object Headers reduce the header to **a single 64-bit word** on 64-bit HotSpot. Class pointer information is encoded inside the compact header alongside required mark metadata, rather than occupying a separate word next to the mark word.

~~~text
Traditional header, compressed class pointer:

+-------------------------------+
| Mark word                 64b |
+-------------------------------+
| Compressed class pointer  32b |
+-------------------------------+
| Total                     96b |
+-------------------------------+

Compact Object Header:

+-------------------------------+
| Compact header             64b |
| - encoded class information  |
| - mark / lock / GC metadata  |
+-------------------------------+
| Total                     64b |
+-------------------------------+
~~~

As a result, the header portion decreases as follows:

| Layout Before Compact Header | Compact Header | Header Difference |
| ---: | ---: | ---: |
| 96 bits (12 bytes) | 64 bits (8 bytes) | 32 bits (4 bytes) |
| 128 bits (16 bytes) | 64 bits (8 bytes) | 64 bits (8 bytes) |

In the common HotSpot configuration using compressed class pointers, the raw header reduction is **4 bytes**. Oracle describes an average footprint reduction of about 4 bytes/object in Java 25. Do not take the raw header difference and conclude that every real object shrinks by that exact byte count; padding and field layout can change the final result.

## 5. How Can the JVM Fold the Class Pointer into the Header?

The JVM needs to identify an object's class to perform type checks, dispatch virtual methods, access metadata, and execute many runtime operations. Compact Object Headers use a compressed class pointer representation placed inside the compact header.

Oracle documents a limit of **4 million distinct loaded classes** when compact headers are enabled. This limit is a trade-off of encoding class information within a compact header.

~~~mermaid
flowchart TD
    A["Object reference"] --> B["Compact 64-bit header"]
    B --> C["Decode class information"]
    C --> D["HotSpot class metadata"]
    B --> E["Mark / lock / GC state"]
    D --> F["Type checks and method dispatch"]
    E --> G["Locking, identity hash, and GC"]
~~~

The 4-million-class limit is very high for typical business applications. However, evaluate carefully if a system:

- Continuously generates classes dynamically via bytecode generation.
- Runs many plugins or many class loaders within the same JVM.
- Acts as an application server hosting many independent applications.
- Creates proxies or runtime classes per tenant/request.
- Uses a hot-deploy architecture that causes class loaders and class counts to grow over time.

If an application is expected to exceed this limit, compact headers are unsuitable for that runtime. Verify the number of loaded classes in a realistic environment before enabling.

## 6. Headers, Fields, Array Length, and Padding Are Distinct Parts

An object's size on the heap is not just its header size. Conceptually:

~~~text
Object size
    = object header
    + instance fields
    + alignment padding
~~~

For arrays, there is also an **array length** field and element alignment factors:

~~~text
Array layout (conceptual):

+-------------------------------+
| Object header                 |
+-------------------------------+
| Array length                  |
+-------------------------------+
| Padding if needed for align   |
+-------------------------------+
| Element 0                     |
+-------------------------------+
| Element 1                     |
+-------------------------------+
| ...                           |
+-------------------------------+
~~~

Therefore, compact headers do not remove array length, do not compress business fields, and do not automatically alter application data types.

### Distinguishing Compressed Class Pointers and Compressed OOPs

Two mechanisms are frequently confused:

| Mechanism | What Does It Compress? | Role |
| --- | --- | --- |
| **Compressed class pointers** | References to HotSpot class metadata. | Shrinks the class pointer portion of a traditional header. |
| **Compressed ordinary object pointers (compressed oops)** | Java object references stored in fields or arrays. | Shrinks the size of references on the heap. |
| **Compact Object Headers** | Folds class information into a 64-bit compact header. | Shrinks the object's header portion. |

Compact headers do not mean every reference in the application becomes 32-bit or that all object fields become smaller. Keep these concepts separate when reading heap layouts.

## 7. Alignment Determines Final Object Size

HotSpot aligns objects according to its alignment setting. On common 64-bit configurations, objects are usually aligned to multiples of **8 bytes**, though this can be changed via JVM options such as **-XX:ObjectAlignmentInBytes**.

Illustrative example:

~~~text
An object with:
  Header           12 bytes
  Data field        4 bytes
  -------------------------
  Raw size         16 bytes

If the header becomes 8 bytes:
  Header            8 bytes
  Data field        4 bytes
  -------------------------
  Raw size         12 bytes
  Alignment         4 bytes
  Allocated size   16 bytes
~~~

In this example, the raw layout is smaller, yet the final allocated size is unchanged because of alignment. For other objects, the header reduction may drop the object down to a smaller alignment multiple and save more than 4 bytes—or it may be absorbed by padding.

This is why you must measure **actual instance sizes**, rather than multiplying header bit counts to estimate application heap usage.

## 8. Impact on Heap Footprint and Garbage Collection

When each object is smaller, the same amount of business data can fit in fewer heap bytes. Observable effects can include:

- **Reduced live heap size:** the set of live objects occupies less memory.
- **Increased object density:** more objects can fit within the same cache region or memory page.
- **Reduced data for GC to scan/copy:** some workloads may reduce object relocation or scanning work.
- **Lower heap pressure:** may reduce collection frequency or allow running more instances on the same resources.
- **Improved locality:** small objects may be placed closer together, reducing cache misses on certain access paths.

However, compact headers do not change how many objects the application allocates. If an application retains too many objects, creates reference cycles holding memory, or maintains unbounded caches, compact headers will not fix the root cause of a memory leak.

### Rough Estimation

If using an average savings of about **4 bytes/object** as a rough estimate:

| Live Objects | Approximate Theoretical Reduction |
| ---: | ---: |
| 10 million | 40 MB |
| 50 million | 200 MB |
| 100 million | 400 MB |

This is a rough multiplication based on the average mentioned in Oracle documentation, not a guaranteed heap reduction for every application. Actual results depend on object distribution, arrays, field layouts, alignment, GC, and heap state.

## 9. Which Workloads Benefit More?

The benefit is typically larger when an application has many small objects that live long enough to make up a sizable fraction of the live heap.

| Workload Type | Likelihood of Benefit | Reason |
| --- | --- | --- |
| Object graphs with many small nodes | Higher | Headers represent a significant share compared to data fields. |
| Collections with many entries/wrappers | Higher | High object count, each saving part of its header. |
| In-memory caches of many small DTOs | Potentially high | Many objects live concurrently on the heap. |
| Parsers allocating many intermediate objects | Depends on lifetime | Can reduce footprint and volume of data GC must process. |
| Apps mostly using large primitive arrays | Usually lower | Array data vastly outweighs headers. |
| Apps with only a few large objects | Usually lower | Few headers limit total savings. |

You cannot conclude that compact headers always increase throughput. Some workloads see clear footprint or GC improvements, while others change very little. Always measure on the real application with production-like data and settings.

## 10. Enabling and Verifying Compact Headers on JDK 25

### 10.1. Enabling at Startup

JDK 25 treats this as a product feature. Enable it with:

~~~bash
java -XX:+UseCompactObjectHeaders -jar app.jar
~~~

Run a control comparison with the traditional layout:

~~~bash
java -XX:-UseCompactObjectHeaders -jar app.jar
~~~

The two processes must run separately because the layout is chosen at JVM startup. You cannot toggle compact headers mid-run via a Java API inside the same process.

### 10.2. Viewing JVM Flag Values

~~~bash
java -XX:+UseCompactObjectHeaders -XX:+PrintFlagsFinal -version
~~~

Find the **UseCompactObjectHeaders** line in the output to confirm its value and flag kind. On Windows PowerShell you can filter:

~~~powershell
java -XX:+PrintFlagsFinal -version | Select-String UseCompactObjectHeaders
~~~

On Linux/macOS:

~~~bash
java -XX:+PrintFlagsFinal -version | grep UseCompactObjectHeaders
~~~

For a running JVM, inspect flags via:

~~~bash
jcmd <pid> VM.flags
~~~

Replace **<pid>** with the application's process ID. Verify the exact executable and JDK vendor; do not infer runtime state solely from deployment configuration files.

### 10.3. Note When Running on JDK 27

JDK 27 enables compact headers by default under **JEP 534**. Therefore:

- On JDK 25: use **-XX:+UseCompactObjectHeaders** to enable; default is off.
- On JDK 27: default is already on; only use **-XX:-UseCompactObjectHeaders** when comparing or falling back.

If a Java 25 guide instructs you always to pass the enable flag, understand that as guidance for Java 25 runtimes; do not apply it blindly to JDK 27 runtimes.

## 11. Measuring Object Layout with Java Object Layout (JOL)

**Java Object Layout (JOL)** is an OpenJDK Code Tools utility for inspecting object layouts inside a running JVM. JOL is not a Java SE API and is not bundled in the JDK; add the **jol-core** library to a test project or run the standalone tool.

Example:

~~~java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.vm.VM;

public final class ObjectLayoutDemo {

    static final class Node {
        int id;
        Object next;
        long value;
    }

    public static void main(String[] args) {
        System.out.println(VM.current().details());

        Node node = new Node();
        System.out.println(
                ClassLayout.parseInstance(node).toPrintable());
    }
}
~~~

Run the program in two separate JVMs:

~~~bash
# Traditional layout on JDK 25
java -XX:-UseCompactObjectHeaders -cp "app.jar;jol-core.jar" ObjectLayoutDemo

# Compact header on JDK 25
java -XX:+UseCompactObjectHeaders -cp "app.jar;jol-core.jar" ObjectLayoutDemo
~~~

On Linux/macOS, the classpath separator is a colon:

~~~bash
java -XX:+UseCompactObjectHeaders -cp "app.jar:jol-core.jar" ObjectLayoutDemo
~~~

Inspect the **object header**, field offsets, and **instance size**. Exact results depend on JDK build, architecture, object alignment, and compressed references.

### Measuring an Entire Object Graph

When estimating the footprint of an object graph:

~~~java
import org.openjdk.jol.info.GraphLayout;

Object root = buildSampleGraph();
System.out.println(GraphLayout.parseInstance(root).toFootprint());
System.out.println(
        "Graph size = " + GraphLayout.parseInstance(root).totalSize());
~~~

`GraphLayout` traverses reachable references to compute the object graph's footprint. It does not include non-heap costs such as metaspace, code cache, thread stacks, or native allocations; nor does it replace a heap dump of a production application.

**Note:** JOL may require internal access permissions or emit warnings depending on the JDK. Use JOL in test environments, keep the tool version compatible with your JDK, and do not extrapolate measurements from one JVM build to assert layout on a different JVM vendor.

## 12. Measuring Impact on Real Applications

A meaningful measurement separates two questions:

1. **How much smaller is each object?** Use JOL to inspect the layout of representative classes.
2. **How much does the application save?** Run the same workload and measure heap footprint, GC, throughput, latency, and CPU.

### Minimal A/B Matrix

| Variant | JVM Option | Goal |
| --- | --- | --- |
| A – Baseline | **-XX:-UseCompactObjectHeaders** | Traditional layout. |
| B – Compact | **-XX:+UseCompactObjectHeaders** | Evaluate compact headers. |

Keep consistent:

- Same JDK vendor, version, and patch build.
- Same OS, CPU, and container limits.
- Same heap size, GC, object alignment, and other JVM options.
- Same artifact, dependencies, and application configuration.
- Same input data, request count, and workload distribution.
- Run each variant in a fresh process; do not reuse a warmed-up JVM.

### Metrics to Record

| Metric | Tool/Source | Meaning |
| --- | --- | --- |
| Shallow size of representative classes | JOL `ClassLayout` | Confirms header and instance size. |
| Footprint of sample object graph | JOL `GraphLayout` | Estimates savings on a specific data structure. |
| Heap used/committed | JMX, `jcmd`, or JFR | Compares heap memory at equivalent workload states. |
| Object counts and bytes by class | Heap histogram/heap dump | Identifies which classes consume the most footprint. |
| GC count and pauses | GC log or JFR | Observes impact on collections. |
| Throughput and p95/p99 latency | Load test/metrics | Checks application performance. |
| CPU and process RSS | OS utilities | Checks off-heap impact and overall cost. |

### Sample Testing Procedure

1. Prepare a fixed dataset whose object counts and field distributions resemble production.
2. Start JVM A with compact headers disabled; wait for the workload to reach steady state.
3. Record heap histogram, heap usage, GC count/pauses, and throughput/latency.
4. Stop JVM A; start JVM B with compact headers enabled and identical settings.
5. Re-run the exact same workload and measurement duration.
6. Repeat several times, alternating A/B order to reduce environmental noise.
7. Compare object sizes, heap footprint, and application metrics together.

Do not draw conclusions from **RSS** alone or a single GC cycle. RSS also includes native memory, thread stacks, metaspace, and other regions; heap usage alone does not reflect total process memory. Both sets of metrics must be read together.

## 13. Limits, Compatibility, and Common Issues

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| JVM reports unrecognized flag | Runtime is too old or JVM vendor does not support the HotSpot flag. | Check **java -version**, **java -XX:+PrintFlagsFinal -version**, and vendor docs. |
| JDK 25 does not enable compact headers even after installing new JDK | Default in Java 25 is disabled. | Launch with **-XX:+UseCompactObjectHeaders**. |
| JDK 27 uses compact headers despite no flag set | This is the default under JEP 534. | Check **VM.flags**; use **-XX:-UseCompactObjectHeaders** as a control. |
| Cannot use compact headers due to too many classes | Application exceeds the ~4 million loaded classes limit. | Monitor class loading/class count and review class loader architecture. |
| JOL reports unexpected layout | Different JDK, alignment, compressed references, or VM. | Print **VM.current().details()** and compare in the same environment. |
| Heap shrinks less than predicted | Many large objects/arrays, padding absorbed savings, or low live object count. | Analyze class histogram and actual object sizes. |
| Heap shrinks yet RSS barely changes | Process memory also includes metaspace, native memory, code cache, and stacks. | Measure heap and native/process memory separately. |
| Throughput degrades negatively | Workload sensitive to layout, locks, GC, or specific architecture. | Repeat benchmarks and cross-check JFR/GC logs; try disabling flag to confirm. |
| Agent or native tool malfunctions | Tool assumes old HotSpot layout or uses internals. | Update agent/tool; test with compact headers enabled. |

### Important Limit: Loaded Class Count

Oracle Java 25 documents a limit of **4 million distinct loaded classes** when using compact headers. This condition must be checked for applications with heavy class generation or complex class loaders. Do not confuse the number of classes in the source repository with the number of classes actually loaded at runtime.

### Do Not Rely on Object Headers as an API

Java does not define header offsets, header sizes, or field ordering across JVMs. Avoid:

- Reading the mark word via `Unsafe` or JNI as a stable contract.
- Assuming the first field always sits at a fixed offset.
- Writing agents that depend on internal layouts without testing per JDK.
- Using object sizes measured on HotSpot to deduce sizes on GraalVM Native Image or other JVMs.

Java APIs such as **synchronized**, **System.identityHashCode(...)**, **Object.getClass()**, and reference semantics continue to work according to the Java contract. The JVM manages how lock state, identity hash, and class metadata are represented.

## 14. JDK Upgrade Impact and Production Rollout

When moving from Java 24 to Java 25, the key change is that compact headers move from experimental to a product feature. Applications should re-verify:

- Whether **-XX:+UseCompactObjectHeaders** is intentionally enabled.
- Startup scripts, container entrypoints, and JVM options in deployment.
- Loaded class counts, especially with plugins/proxies/dynamic class generation.
- Whether JOL/agents/native tooling are compatible with the new layout.
- Heap footprint, GC, and latency under representative workloads.

When subsequently moving from Java 25 to Java 27, note that compact headers become the default. If an application previously ran JDK 25 without the flag, upgrading to JDK 27 may change object layout even if startup commands remain unchanged. This is why performance and low-level tooling compatibility should be checked on every JDK upgrade.

### Rollout Strategy

1. **Local/staging:** enable compact headers, run functional tests, and inspect with JOL.
2. **Performance test:** run A/B comparisons with the same JDK build, GC, heap, and workload.
3. **Canary:** deploy to a slice of traffic; monitor heap, GC, CPU, latency, and errors.
4. **Scale out:** gradually increase rollout percentage if metrics remain stable.
5. **Fallback:** keep the option to toggle the flag off on JDK 25/26; on JDK 27, **-XX:-UseCompactObjectHeaders** can revert to the old layout during investigation.

Ordinary source code changes are not required merely to use compact headers. The primary work lies in JVM configuration, environment verification, and performance measurement.

## 15. Practice Exercises

### Exercise A — Sketch an Object's Layout

Create a class containing one `int`, one `long`, and one reference. Use JOL to print its layout with compact headers disabled and enabled on JDK 25. Record header size, field offsets, instance size, and padding.

**Pass criteria:** explain why the header shrinks while final size still depends on fields and alignment.

### Exercise B — Compare Small Objects and Arrays

Create a small object, an object with many fields, and `byte`/`int`/reference arrays. Measure layouts with JOL. Compare relative savings across each type.

**Pass criteria:** do not confuse array length with the object header and do not assume every object saves exactly 4 bytes.

### Exercise C — Estimate Heap Footprint

Build an object graph consisting of many small nodes. Use `GraphLayout` to measure footprint in both modes. Compute the difference and compare it against the 4-byte/object estimate.

**Pass criteria:** clearly state that `GraphLayout` measures only the traversed object graph, excluding native memory and metaspace.

### Exercise D — Inspect Class Loading

Observe loaded class counts in an application using proxies or plugins. Assess safety margins relative to the 4-million-class limit of compact headers.

**Pass criteria:** distinguish classes in source code from classes actually loaded at runtime.

### Exercise E — Benchmark an Application

Run the same workload in two separate JVMs: compact headers disabled and enabled. Collect heap, GC, CPU, throughput, and p95/p99 latency. Repeat multiple times.

**Pass criteria:** base conclusions on multiple metrics and identical measurement conditions, rather than extrapolating performance from a single object's size.

### Exercise F — Upgrade Verification

Run the application on JDK 25 without flags, JDK 25 with the flag enabled, and JDK 27 by default. Verify flag values in each process and document differences in startup commands and layout output.

**Pass criteria:** explain JEP 519 in Java 25 and JEP 534 in JDK 27.

## 16. Self-Check Questions

1. What information does HotSpot's object header manage?
2. Why can a traditional header on 64-bit HotSpot be 96 or 128 bits?
3. What size do Compact Object Headers reduce the header to?
4. Where does the compact header encode class information?
5. Why is the raw header reduction not always equal to the actual allocated size reduction?
6. Is array length removed when compact headers are enabled?
7. How do compressed oops differ from compressed class pointers?
8. What does the 4-million-class limit mean for plugin or class-generation systems?
9. What is the flag to enable compact headers on JDK 25? Is `UnlockExperimentalVMOptions` required?
10. Why can JDK 27 use compact headers even when no enable flag appears in the startup command?
11. When might an object graph with many small nodes benefit more clearly than an application dominated by primitive arrays?
12. Why is it necessary to combine JOL, heap histograms, GC logs, and application benchmarks?
13. Do compact headers change the semantics of `synchronized` or identity hash codes?
14. Why should you not write code that depends on internal HotSpot header offsets?

## 17. Official References

- [JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): product feature in Java 25 and header-reduction goals.
- [JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): historical experimental phase in JDK 24; used only to understand development history.
- [Oracle Java 25 — Compact Object Headers](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html): 96/128-bit down to 64-bit header size, enable flag, and 4-million-class limit.
- [The java Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): default state and **-XX:+UseCompactObjectHeaders** option.
- [Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms JEP 519 as a product feature in Java 25.
- [JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534): default change in JDK 27.
- [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): confirms compact headers are enabled by default in JDK 27.
- [Performance Improvements in JDK 27 — Inside Java](https://inside.java/2026/09/28/performance-update-jdk27/): measurement data and notes that benefits depend on object distribution, alignment, and workload.
- [Java Object Layout (JOL)](https://github.com/openjdk/jol): tool for inspecting object layouts and footprints on real JVMs.

**Currency Note:** JEP 519 is a finalized Java 25 feature, no longer experimental. On JDK 25, compact headers remain off by default and are enabled with **-XX:+UseCompactObjectHeaders**; on JDK 27, they are on by default under JEP 534. Always measure layout and performance on the exact target JDK vendor, architecture, and deployment workload.

**Deliverables:** diagrams of traditional and compact object headers, JOL output for at least two classes, a heap footprint comparison table across both modes, runtime loaded class count, benchmark results, and JDK upgrade compatibility notes. The deliverables must demonstrate understanding of the relationship between headers, fields, alignment, and actual heap object size.
