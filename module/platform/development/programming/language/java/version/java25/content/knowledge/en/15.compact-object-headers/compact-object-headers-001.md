# Goals and Official Status of Compact Object Headers in JDK 25

## Lesson Objectives

Every Java object on the heap has an **object header** managed by the JVM. The header stores metadata needed for the JVM to identify the class, track lock state, store the identity hash code, and maintain information for the garbage collector. For applications that allocate and retain millions of small objects, this repeated per-object metadata can consume a significant amount of heap space.

**Compact Object Headers** is a change in the HotSpot JVM that shrinks object headers on 64-bit architectures. Under **JEP 519**, this feature was promoted from experimental in JDK 24 to a **product feature in JDK 25**. When enabled, the compact layout reduces a typical header from 96 bits (12 bytes) to 64 bits (8 bytes), thereby reducing heap footprint and potentially improving data locality.

The lesson **Goals and Official Status of Compact Object Headers in JDK 25** belongs to the **Compact Object Headers** chapter of the **JAVA_VERSION_JAVA25** module. It focuses on the official status in JDK 25, how to enable and verify it, expected benefits, compatibility limits, and how to evaluate it on real workloads.

After this lesson, you will be able to:

1. Explain what information an object header contains and why compact headers benefit heaps with many small objects.
2. Distinguish the traditional header layout from Compact Object Headers at a conceptual level.
3. State the exact status of the feature in JDK 24, JDK 25, JDK 26, and JDK 27.
4. Enable the feature in JDK 25 using the current JVM option and verify its runtime state.
5. Distinguish header size from the total object size after memory alignment.
6. Identify applications likely to benefit and cases where the benefit is low.
7. Assess risks for agents, profilers, JVMCI, CDS, and tools that depend on internal layouts.
8. Plan a benchmark and a rollback-capable rollout.

> **Current Scope Note:** JDK 25 has finalized Compact Object Headers as an official product feature, yet leaves it disabled by default. JDK 26 continues to keep this option disabled by default. Starting in JDK 27, HotSpot enables Compact Object Headers by default under JEP 534. This lesson distinguishes these milestones so you do not confuse older experimental syntax with current usage.

## 1. Why Does Every Object Need a Header?

The JVM needs to know more than just the fields declared by the program. When managing an object, the runtime must also know which class the object belongs to, its synchronization state, and how the garbage collector should process the object on the heap.

Conceptually, a traditional header contains two primary groups of data:

- **Mark word:** metadata that changes with object state, such as lock state, identity hash code, GC age, and forwarding information needed when moving the object.
- **Class pointer (klass pointer):** a reference to the metadata of the class of which the object is an instance.

In common 64-bit HotSpot configurations with compressed class pointers, a traditional header typically contains:

| Component | Typical Size | Role |
|---|---:|---|
| Mark word | 8 bytes | Lock state, hash code, GC metadata |
| Compressed class pointer | 4 bytes | Identifies class metadata |
| **Total header** | **12 bytes** | Excludes object fields and padding |

An object may contain only a few small fields yet must still carry a header. If an application retains millions of objects—such as graph nodes, map entries, small DTOs, cached objects, or tree structures—the repeated header overhead can consume a substantial amount of memory.

## 2. What Do Compact Object Headers Change?

Compact Object Headers reorganize metadata to store the compressed class pointer together with mark word information inside a single 64-bit header on 64-bit HotSpot.

~~~mermaid
flowchart TB
    subgraph OLD["Traditional Header — 64-bit example with compressed class pointers"]
        A1["Mark word<br/>64 bits"]
        A2["Compressed class pointer<br/>32 bits"]
        A1 --> A2
    end
    subgraph NEW["Compact Object Header"]
        B1["Single 64-bit header<br/>Class metadata + hash + GC/lock bits"]
    end
    OLD -->|"JEP 519"| NEW
~~~

Comparison at the header-size level:

| Layout | Typical Header on 64-bit HotSpot | Notes |
|---|---:|---|
| Traditional with compressed class pointers | 96 bits / 12 bytes | 64-bit mark word + 32-bit compressed class pointer |
| Traditional without compressed class pointers | May be 128 bits / 16 bytes | Depends on JVM configuration |
| Compact Object Headers | 64 bits / 8 bytes | Packs metadata into a smaller header |

This is an **internal HotSpot layout** change. Java source code, public Java APIs, and bytecode do not need to change merely because this feature is enabled. A class is still declared, instantiated, synchronized, and garbage-collected under standard Java semantics.

### 2.1. Information That Still Must Be Represented

The compact header must still provide information for the JVM to:

- Identify the object's class.
- Store the identity hash code when requested.
- Track lock state and required monitor state.
- Store object age information for GC.
- Support internal states needed when relocating objects.

Compacting does not eliminate that metadata. The JVM changes the encoding and bit arrangement to fit it into a smaller structure.

### 2.2. Why Headers Cannot Be Treated as Ordinary Java Structures

An object header is not a developer-declared field. You cannot access the header via a getter, standard reflection, or a standard Java SE API. The exact layout belongs to the JVM implementation and can vary across:

- HotSpot and other JVM implementations.
- JDK versions.
- CPU architectures.
- JVM options and runtime configurations.

Therefore, do not write application code that depends on specific header offsets or bit encodings. Any tool that needs to inspect the layout must be compatible with the exact JVM being run.

## 3. Official Status Across Versions

This is the key table to remember when working with current JDKs:

| Version | Status | Usage |
|---|---|---|
| **JDK 24 — JEP 450** | Experimental | Requires enabling experimental VM options before enabling the feature |
| **JDK 25 — JEP 519** | **Product feature, disabled by default** | Enable with `-XX:+UseCompactObjectHeaders` |
| **JDK 26** | Product feature, still disabled by default | Explicitly enable with `-XX:+UseCompactObjectHeaders` |
| **JDK 27 — JEP 534** | **Enabled by default** | No extra option needed to use the compact layout |

JEP 519 marks the transition from experimental to product feature. This means the feature is integrated as an officially supported HotSpot option and no longer requires the experimental unlock flag.

JEP 534 in JDK 27 switches it to enabled by default. If you need to investigate compatibility on JDK 27, the release notes still document that it can be temporarily disabled with `-XX:-UseCompactObjectHeaders`; this opt-out option is slated for deprecation and removal in a future release.

### 3.1. Do Not Use the Old Experimental Syntax for JDK 25

In JDK 24, the feature was experimental. The historical syntax was:

~~~bash
# Only for recognizing syntax from the JDK 24 experimental phase.
# Do not use as recommended configuration for JDK 25 or later.
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -jar app.jar
~~~

For JDK 25, the current syntax is:

~~~bash
java -XX:+UseCompactObjectHeaders -jar app.jar
~~~

`-XX:+UnlockExperimentalVMOptions` is unnecessary. That unlock flag is no longer required to use Compact Object Headers in JDK 25.

## 4. Enabling Compact Object Headers in JDK 25

JDK 25 disables the compact layout by default. To enable it for a run:

~~~bash
java -XX:+UseCompactObjectHeaders -jar app.jar
~~~

If running a main class directly:

~~~bash
java -XX:+UseCompactObjectHeaders -cp app.jar com.example.Main
~~~

If running in a container, place the option in the JVM arguments of the actual process. For example, in a Docker `ENTRYPOINT`:

~~~dockerfile
ENTRYPOINT [
  "java",
  "-XX:+UseCompactObjectHeaders",
  "-jar",
  "/application/app.jar"
]
~~~

With Kubernetes, it can be placed in `command`/`args`, the image's JVM configuration environment variables, or the platform's startup script mechanism. Confirm that the option is actually passed to the Java process rather than merely declared in an unused configuration file.

### 4.1. Disabling for Baseline Comparisons on JDK 25

Because JDK 25 disables it by default, the baseline does not need an enable option:

~~~bash
java -jar app.jar
~~~

You can explicitly specify the disabled state when comparing two runs:

~~~bash
java -XX:-UseCompactObjectHeaders -jar app.jar
~~~

Use the same JDK build, application, heap, GC, CPU quota, and workload. Do not change multiple other JVM options simultaneously.

### 4.2. Verifying That the Flag Is Active

Use `PrintFlagsFinal` to inspect the value chosen by the JVM:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

On Linux/macOS, filter the output:

~~~bash
java -XX:+PrintFlagsFinal -version | grep UseCompactObjectHeaders
~~~

On PowerShell:

~~~powershell
java -XX:+PrintFlagsFinal -version | Select-String UseCompactObjectHeaders
~~~

When running JDK 25 without passing the enable option, the default value is `false`. When `-XX:+UseCompactObjectHeaders` is added, the value must be `true`, and the output typically reports the origin as `command line`.

Example check when enabled:

~~~bash
java -XX:+UseCompactObjectHeaders -XX:+PrintFlagsFinal -version
~~~

Do not check only environment variables or the Dockerfile. Inspect the **running JVM process**, because launchers, scripts, or platform configurations may alter the final arguments.

### 4.3. Distinguishing a Product Flag from a Java API

`UseCompactObjectHeaders` is a **HotSpot VM option**, not an API in `java.lang` or a Java language syntax feature. Therefore:

- No source code changes are needed to enable it.
- No Maven/Gradle dependencies need to be added.
- There is no Java annotation or method to switch the layout.
- You must verify that the exact JVM implementation and version support the flag.
- Do not assume every JVM vendor exposes the same option or uses the same internal layout.

## 5. How Does the Feature Affect Object Size?

The header is part of an object, not the entire object. Total size also depends on:

- Primitive and reference fields.
- Field layout arranged by the JVM.
- Additional array metadata such as length.
- Object alignment and padding.
- Compressed references configuration.
- JVM architecture and implementation.

Illustrative example with a small object:

~~~java
public final class Coordinate {
    private int x;
    private int y;
}
~~~

With the traditional layout, the typical 12-byte header plus 8 bytes of fields for the two integers. With compact headers, the header portion drops to 8 bytes. However, the final total object size is aligned according to JVM rules; you cannot conclude that every object shrinks by exactly 4 bytes.

Some objects may save more or less after accounting for padding. For some objects, the header reduction is absorbed by alignment so the observed total size does not change. Therefore, when evaluating an application, measure the **total heap footprint and live set**, rather than merely multiplying the object count by 4 bytes.

### 5.1. When Is the Benefit Most Noticeable?

The benefit is typically more noticeable when the heap holds very large numbers of small objects:

- `HashMap` entries and collection nodes.
- Objects representing graph or tree nodes.
- Long-lived small DTOs, records, and domain objects.
- Objects in caches and session stores.
- Intermediate objects in parsers, compilers, or data processing pipelines.
- Structures with a high object count relative to the primitive/reference data inside each object.

If the application primarily retains a few large primitive arrays, byte buffers, or off-heap data, object headers may account for only a small fraction of total memory.

### 5.2. Do Not Equate Header Reduction with Proportional Heap Reduction

Suppose the header shrinks from 12 bytes to 8 bytes in a common configuration. That is a 4-byte reduction in the **header portion**, which does not mean the entire heap shrinks by 33%.

If an object has a 100-byte payload, saving 4 bytes is a small percentage. If an object consists almost entirely of a header and a couple of fields, the relative impact can be larger. Furthermore, alignment can change the actual bytes saved.

Do not treat a benchmark percentage from another application as a guarantee for your own service. The impact depends on object count, object shape, heap occupancy, GC, workload, and platform.

## 6. Impact on GC, Cache Locality, and Performance

When the same set of objects occupies fewer heap bytes, an application may realize several benefits:

1. **Lower heap footprint:** the same live data may require less heap capacity.
2. **Better deployment density:** the workload may require less memory in a container or host.
3. **Potentially reduced GC pressure:** if the live heap is smaller, the collector may process fewer bytes of data in some scenarios.
4. **Potentially better data locality:** more objects can sit closer together in the same memory region or cache line.
5. **Potentially improved throughput/latency:** depending on the workload and the cost of handling the new layout.

These are possibilities, not guarantees. Compact headers also change how the JVM encodes and accesses some metadata; a specific workload might see no improvement or exhibit a performance trade-off. Measuring on the real application is a prerequisite before rollout.

### 6.1. Compact Object Headers Is Not a Garbage Collector

This feature changes the object header layout in HotSpot. It does not replace G1, Parallel, ZGC, Shenandoah, or any other GC policy. Choosing a collector remains a separate decision based on throughput, pause time, CPU, memory, and workload characteristics.

Do not use `UseCompactObjectHeaders` as a substitute for changing collectors. When benchmarking, keep the GC identical between baseline and compact runs to isolate header effects from collector effects.

### 6.2. Not All Workloads Benefit Equally

| Workload Type | Likelihood of Benefit | Reason |
|---|---|---|
| Many small, long-lived objects | Potentially high | Headers account for a larger share of the live set |
| Maps/graphs/caches with many nodes | Potentially high | Large object count |
| Many wrapper objects or small DTOs | Potentially significant | Header overhead repeats many times |
| Mostly large primitive arrays | Usually lower | Array payloads dominate |
| Direct buffers / off-heap | Low | Primary memory resides outside heap objects |
| A few very large objects | Usually lower | Header is small relative to payload |

## 7. Limitations and Compatibility Requirements

Compact Object Headers is a HotSpot implementation change. When enabling it, consider:

- **Architecture:** the feature targets 64-bit JVMs; do not extrapolate to 32-bit.
- **Compressed class pointers:** the compact layout uses compressed class pointers; do not configure the JVM in a way that disables this prerequisite.
- **Class count:** compact class pointer encoding has a finite representation space. Applications loading an extraordinarily large number of classes must verify actual conditions and JVM limits.
- **JVMCI/compiler:** deeply integrated compiler components must support the new layout.
- **Native agents/profilers:** tools that read object headers directly or rely on internal offsets must be compatible.
- **CDS archives:** archives must be generated for the corresponding header configuration.
- **Vendor/runtime:** do not assume all JVMs share the same flags and layout.

### 7.1. Avoid Depending on Object Headers in Application Code

Avoid using:

- Internal offsets of the mark word or klass pointer.
- `Unsafe` to read/write header bits based on layout assumptions.
- JNI/JVMTI agents that assume object headers always have a fixed size.
- Serializers or profilers that access object layouts directly without supporting the running JVM version.

Standard Java APIs require no changes. Risks lie primarily in native code, agents, diagnostic tools, or libraries that depend on VM internals.

### 7.2. Note on the Compressed Class Pointer Option

The `UseCompressedClassPointers` option was deprecated in JDK 25 and removed in JDK 27. Do not use `-XX:-UseCompressedClassPointers` to tune Compact Object Headers or as a recommended setting for new applications.

JDK 27 always uses compressed class pointers in objects. When upgrading, remove the legacy option from scripts and JVM arguments in accordance with the release notes.

## 8. CDS and Custom Runtime Images

JDK 25 ships dedicated CDS archives to support compact headers configurations. For custom runtime images built with `jlink`, Oracle notes that the corresponding archive must be generated after creating the image.

Example for a custom image:

~~~bash
<image>/bin/java -XX:+UseCompactObjectHeaders -Xshare:dump
~~~

This command creates the `classes_coh.jsa` archive for the Compact Object Headers configuration. If the application has a special configuration using non-default compressed ordinary object pointers, consult the release notes and generate the matching archive; do not alter pointer options merely to test the feature.

The CDS archive must match the JVM configuration. If the object header layout changes between archive creation and application execution, the JVM may not use the archive as expected. Check CDS logs and keep archive generation consistent with runtime flags.

## 9. How to Measure Object Layout

You can use **Java Object Layout (JOL)** to inspect object layouts on a running JVM. JOL is an independent tool, not a Java SE API or a required default JDK utility.

Example class to inspect:

~~~java
package com.example.memory;

public final class Customer {
    private long id;
    private int tier;
    private boolean active;
    private String name;
}
~~~

Example using the JOL API:

~~~java
package com.example.memory;

import org.openjdk.jol.info.ClassLayout;

public final class ObjectLayoutDemo {

    public static void main(String[] args) {
        System.out.println(
                ClassLayout.parseClass(Customer.class).toPrintable()
        );
    }
}
~~~

Run the same program twice with the same JDK:

~~~bash
# Baseline: JDK 25 disables Compact Object Headers by default.
java -cp "app.jar:jol-core.jar" com.example.memory.ObjectLayoutDemo

# Test the compact layout.
java -XX:+UseCompactObjectHeaders \
     -cp "app.jar:jol-core.jar" \
     com.example.memory.ObjectLayoutDemo
~~~

The example uses the Linux/macOS classpath separator. On Windows, use a semicolon. Ensure both `Customer` and JOL are on the actual classpath.

JOL output reports the layout observed by the JVM in that specific process. It provides evidence at the class/object layout level and does not replace a full-application heap benchmark.

## 10. Before-and-After Benchmarking

To quantify benefits, run two configurations:

~~~bash
# Baseline on JDK 25.
java -Xms2g -Xmx2g -jar app.jar
~~~

~~~bash
# Compact Object Headers on JDK 25.
java -Xms2g -Xmx2g \
     -XX:+UseCompactObjectHeaders \
     -jar app.jar
~~~

Hold constant:

- JDK vendor, version, and build.
- OS, CPU architecture, and container limits.
- Heap size, GC, and other JVM options.
- Application artifact and dependencies.
- Dataset, request count, concurrency, and warm-up duration.
- External services and connection settings.

Metrics to measure:

| Metric | Why Measure It |
|---|---|
| Live heap after steady-state workload | Determines how much heap live data occupies |
| Heap occupancy and GC frequency | Observes memory pressure and collector activity |
| Allocation rate | Checks whether the change affects allocation-heavy workloads |
| CPU utilization | Determines overall runtime cost |
| Throughput | Measures completed work rate |
| p50/p95/p99 latency | Detects tail-latency impact |
| RSS / container memory | Determines impact on container memory limits |
| Object layout via JOL | Verifies headers and field packing for sample classes |

Do not compare only `Runtime.freeMemory()` immediately after startup. Instantaneous readings are affected by allocation, GC, and heap expansion. Run a representative workload long enough and compare across multiple runs.

### 10.1. Interpreting Benchmark Results

Suppose a test yields:

| Metric | Baseline | Compact | Interpretation |
|---|---:|---:|---|
| Live heap | 1.4 GB | 1.25 GB | Live set decreased in this workload |
| GC count / 10 min | 14 | 12 | Possibly due to lower heap pressure |
| CPU | 62% | 59% | Improved in the tested configuration |
| p95 | 120 ms | 116 ms | Needs confirmation across multiple runs |

These numbers are illustrative only, not guaranteed outcomes of JEP 519. If heap decreases while p99 increases, investigate the root cause rather than focusing solely on memory savings.

### 10.2. When Should You Enable It in Production?

Consider enabling on JDK 25 after:

1. Verifying vendor/runtime support.
2. Confirming compatibility of agents, profilers, native libraries, and frameworks.
3. Benchmarking in staging with a production-like workload.
4. Checking CDS archives if using a custom runtime image.
5. Canarying a slice of traffic or a subset of instances.
6. Monitoring heap, GC, CPU, throughput, p95/p99, and restarts.
7. Expanding rollout once metrics meet agreed thresholds.

Do not enable globally solely because headers are smaller. Base the decision on evidence from your application's workload.

## 11. Differences When Upgrading to JDK 27

In JDK 27, Compact Object Headers are enabled by default under **JEP 534**. Therefore, when moving from JDK 25/26 to JDK 27, an application can transition from the traditional layout to the compact layout without adding any JVM flags.

Upgrade checklist:

| Item | JDK 25 | JDK 26 | JDK 27 |
|---|---|---|---|
| COH status | Product feature | Product feature | Default layout |
| Default | Off | Off | On |
| Explicit enable | `-XX:+UseCompactObjectHeaders` | `-XX:+UseCompactObjectHeaders` | Not needed |
| Temporary disable | `-XX:-UseCompactObjectHeaders` | `-XX:-UseCompactObjectHeaders` | Opt-out available, slated for deprecation/removal |
| `UseCompressedClassPointers` | Deprecated | Deprecated | Removed/obsolete |

When upgrading JDK versions, test the application with the new default layout. Pay special attention to agents or native libraries that may rely on internal object layouts.

### 11.1. Do Not Use the Opt-Out as a Long-Term Configuration

JDK 27 allows temporarily disabling Compact Object Headers with:

~~~bash
java -XX:-UseCompactObjectHeaders -jar app.jar
~~~

This is a temporary diagnostic or compatibility tool for isolating regressions. Oracle notes that this option is scheduled to be deprecated and removed in the future. Do not build a long-term operational strategy around disabling the new default.

### 11.2. Remove Deprecated/Removed Options

Do not keep legacy settings:

~~~text
-XX:-UseCompressedClassPointers
~~~

This option was deprecated in JDK 25 and removed in JDK 27. Audit:

- Dockerfiles and entrypoints.
- Kubernetes Deployments/StatefulSets.
- JVM startup scripts.
- Helm values and ConfigMaps.
- `JAVA_TOOL_OPTIONS` or `JDK_JAVA_OPTIONS` environment variables.
- CI/CD configurations and service managers.

## 12. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Flag not recognized | JVM vendor/version does not support the option | Verify `java -version` and HotSpot implementation |
| JDK 25 still shows `false` | `-XX:+UseCompactObjectHeaders` not passed to the actual JVM | Check command line and `PrintFlagsFinal` |
| JVM does not use CDS archive | Archive was built with a different layout | Generate matching archive using the exact runtime image and option |
| JOL does not show expected header | Wrong JDK run or process lacked the option | Verify JVM flags inside the same process running JOL |
| Heap does not shrink noticeably | Workload has few small objects or payloads dominate | Analyze object count, live set, and object shapes |
| p95/p99 degrades | New layout altered runtime characteristics or workload variance | Repeat benchmarks, inspect CPU/GC and agents |
| Native agent fails | Agent relies on internal object layout | Update agent or confirm Compact Object Headers support |
| JVMCI/compiler incompatible | Integrated compiler does not yet support layout | Check vendor docs and runtime settings |
| JDK 27 results differ from JDK 25 | JDK 27 enables compact by default plus other runtime changes | Compare actual flags and isolate version effects |
| Script warns about deprecated option | Still using `UseCompressedClassPointers` | Remove deprecated/removed option from configuration |

## 13. Comprehensive Practice Exercise

You have a Java service managing a product catalog with many small objects: `Product`, `Category`, `Price`, `InventoryEntry`, and cache nodes. The heap live set grows high under large data loads.

Tasks:

1. Record the JDK vendor/version, OS, and CPU architecture.
2. Verify `UseCompactObjectHeaders` state using `PrintFlagsFinal`.
3. Use JOL to inspect the layout of several representative classes.
4. Run a baseline on JDK 25 without compact headers enabled.
5. Enable `-XX:+UseCompactObjectHeaders` and run the same workload.
6. Measure live heap, GC count, CPU, throughput, and p95/p99.
7. Test one workload with many small objects and one workload dominated by large primitive arrays.
8. Compare the differences to determine which data types benefit.
9. Verify agents/profilers and CDS archives if the application uses them.
10. Write a canary and rollback plan for production.
11. Re-run tests on JDK 27 to verify the default layout and remove deprecated JVM options.

**Deliverables:** before/after JOL table, JVM commands, benchmark results, compatibility report, and an enable/defer decision backed by real data.

## 14. Modern Adoption Checklist

- Use JDK 25 or later and confirm HotSpot supports Compact Object Headers.
- In JDK 25/26, enable with `-XX:+UseCompactObjectHeaders` when opting in.
- Do not add `-XX:+UnlockExperimentalVMOptions` for JDK 25 or later.
- Recognize that JDK 27 enables Compact Object Headers by default.
- Do not rely on `UseCompressedClassPointers`; it is deprecated and removed in JDK 27.
- Evaluate object count and live heap before expecting memory savings.
- Use JOL to inspect layouts and benchmarks to measure application benefit.
- Verify agents, profilers, JVMCI/compilers, and native integrations.
- Generate matching CDS archives if using a custom `jlink` runtime image.
- Measure throughput and tail latency alongside heap/GC.
- Roll out in a controlled manner and retain rollback capability during evaluation.
- Do not treat another system's benchmark numbers as a performance guarantee.

## Official References

- [JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): promotes Compact Object Headers to a product feature in JDK 25.
- [JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): design background and experimental phase in JDK 24.
- [Oracle JDK 25 Release Notes — UseCompactObjectHeaders Is a Product Option](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): flag, default state, and CDS archives.
- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms the feature was promoted to a product feature.
- [Oracle JDK 26 — The java Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): confirms the option remains disabled by default in JDK 26.
- [JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534): enables compact headers by default in JDK 27.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): default-on status and deprecation/removal roadmap for the opt-out option.
- [Oracle JDK 25 — java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): JVM option syntax in JDK 25.
- [Java Object Layout (JOL)](https://openjdk.org/projects/code-tools/jol/): tool for inspecting JVM object layouts.
