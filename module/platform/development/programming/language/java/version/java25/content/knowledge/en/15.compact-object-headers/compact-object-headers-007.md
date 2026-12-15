# Deployment Decisions Based on Object Size Distribution and Benchmark Results

**Compact Object Headers** is an object layout change in HotSpot that shrinks a Java object's header from 96 or 128 bits down to 64 bits on 64-bit architectures. Its main benefit is reducing the heap memory used for per-object metadata. The cumulative effect can be substantial for applications retaining millions of small objects, yet actual savings cannot be deduced simply by multiplying object count by a fixed constant: **field layout, object alignment, arrays, object count, and workload all shape the result**.

This lesson belongs to the **Compact Object Headers** chapter of the **Java 25** (`JAVA_VERSION_JAVA25`) module, under the topic **"Deployment Decisions Based on Object Size Distribution and Benchmark Results."** It focuses on measuring object distribution, estimating regions likely to benefit, testing on the exact JDK/platform, and making rollout decisions grounded in heap, GC, CPU, throughput, and latency.

**Version context to remember:** in JDK 25, Compact Object Headers is a product feature yet disabled by default; enable it with `-XX:+UseCompactObjectHeaders`. Per the JDK 27 Release Notes, compact headers became HotSpot's default layout starting in JDK 27. Therefore, this lesson distinguishes the opt-in evaluation process on Java 25 from verification/assessment on newer JDKs. Apply only current practices; do not use Java 24's old experimental process.

## 1. What Do Compact Object Headers Change?

An object in HotSpot carries a header holding JVM-managed metadata, such as class information, lock state, identity hash code, and GC information. With the traditional layout on 64-bit HotSpot:

- The mark word typically takes 64 bits.
- The class pointer typically takes 32 bits when compressed class pointers are used.
- Total header is 96 bits, or 12 bytes.
- If the class pointer is uncompressed, the traditional header can be 128 bits, or 16 bytes.

Compact Object Headers compress the header layout down to **64 bits (8 bytes)**. The JVM reorganizes metadata bits to keep required information within a smaller word. This is an internal VM change; normal Java code needs no class or field edits to benefit.

```mermaid
flowchart TB
    subgraph OLD["Traditional Header on 64-bit HotSpot"]
        A["Mark word<br/>64 bits"] --> B["Class pointer<br/>32 bits"]
        B --> C["Instance fields"]
    end
    subgraph NEW["Compact Object Header"]
        D["Compact header<br/>64 bits"] --> E["Instance fields"]
    end
```

Oracle JDK 25 cites an average reduction of about **4 bytes per object** on the heap when compact headers are enabled. This is a reference average for common layouts, not a guarantee that every instance shrinks by exactly 4 bytes. An older 128-bit layout may show a larger arithmetic header drop, while actual object size remains governed by alignment.

## 2. Status by JDK Version

| Runtime | Compact Object Headers Status | Deployment Approach |
| --- | --- | --- |
| JDK 25 | Product feature, disabled by default | Enable with `-XX:+UseCompactObjectHeaders` when testing/deploying |
| JDK 27 and later | Default HotSpot layout | Verify actual runtime state; no enable flag needed |

The JDK 27 Release Notes announce compact headers are enabled by default under JEP 534. The `-XX:-UseCompactObjectHeaders` flag can still disable it in JDK 27 for controlled comparisons, though Oracle notes this flag is slated for deprecation and future removal. Never build long-term production configurations around disabling compact headers on newer JDKs.

On Java 25, `-XX:+UseCompactObjectHeaders` is a product option; **no** `-XX:+UnlockExperimentalVMOptions` is needed. Do not use Java 24's experimental command as current guidance.

Check flag state on the target JDK:

```bash
java -XX:+PrintFlagsFinal -version | grep UseCompactObjectHeaders
```

On JDK 25, default output typically shows `false`. When adding the enable flag, output must reflect `true`. On JDK 27, HotSpot's default is `true`. Always inspect the exact JDK vendor/build that the application actually runs; never infer solely from versions in build files.

## 3. Distinguishing Object Headers from Compressed Object Pointers

These mechanisms relate to memory layout yet optimize different parts:

| Mechanism | Optimized Component | Meaning |
| --- | --- | --- |
| **Compact Object Headers** | Metadata at the start of every object | Shrinks headers from 96/128 bits down to 64 bits |
| **Compressed Oops** | References pointing to objects on the heap | Uses compact reference representations instead of full pointers in suitable configs |
| **Compressed Class Pointers** | Pointers to class metadata | Compresses class pointers; involved in traditional header layout |

Do not disable `UseCompressedOops` to "enable" compact headers. These are separate mechanisms; changing compressed oops can enlarge references and invalidate comparisons. On JDK 27, class pointers in objects are always compressed and the `UseCompressedClassPointers` option has been removed; do not include this option on new JVM command lines.

Compact headers also do not make object fields, `String` payloads, or `byte[]` vanish. Savings come mainly from headers; objects with large payloads can still have their heap footprint dominated by fields and array elements.

## 4. Why Inspect Object Size Distribution?

Benefits depend on **object count** and the **share of headers in total shallow size**. A heap holding 30 million small nodes can benefit much more than a heap of the same capacity dominated by a few large arrays.

| Common Distribution | Benefit Potential | Reason |
| --- | --- | --- |
| Many small objects with few fields | Higher | Headers make up a large share relative to data |
| Many nodes in `HashMap`, `ConcurrentHashMap`, graphs, or caches | Higher | One business structure can spawn very many nodes/wrappers |
| Many small DTOs, entities, or records held concurrently | Potentially high | Large instance count accumulates header savings |
| Many `String`s and auxiliary objects | Potentially significant | One logical value may comprise multiple heap objects |
| Few large objects with heavy payloads | Lower | Fields, arrays, or payloads dominate size |
| Long `byte[]`, `int[]`, `long[]`, or direct buffers dominating | Usually lower | Array elements/off-heap payloads dominate footprint |

Do not evaluate purely by class count ratios. One class might have very few instances that are each huge; conversely, `HashMap$Node` can spawn millions of tiny instances. Observe **instance counts, shallow sizes, and total bytes by class**.

### Hypothetical Distribution Example

| Object Group | Instances | Avg Shallow Size | Total Shallow Size |
| --- | ---: | ---: | ---: |
| Small nodes/cache entries | 12,000,000 | 32 B | 366.2 MiB |
| DTOs/entities | 3,000,000 | 64 B | 183.1 MiB |
| `String` | 2,000,000 | 40 B | 76.3 MiB |
| Large `byte[]` | 20,000 | 32 KiB | 625 MiB |

These numbers are illustrative only. Nodes and DTOs have high instance counts, making headers a sizable share; large `byte[]` instances are few yet dominate total capacity due to payloads. Measure on a real heap to see which group drives total footprint.

## 5. Alignment Makes Actual Savings Non-Uniform

After headers and fields, HotSpot typically aligns object sizes to an alignment boundary. Consequently, shrinking a header by 4 bytes does not guarantee allocated size shrinks by 4 bytes.

Conceptually:

\[
\text{allocatedSize} =
\operatorname{alignUp}(\text{headerSize} + \text{fieldAndArrayData},\ \text{alignment})
\]

Illustrative example with 8-byte alignment and a 12-byte traditional header:

| Object Shape | Old Header + Fields | Old Aligned Size | New Header + Fields | New Aligned Size |
| --- | ---: | ---: | ---: | ---: |
| No fields | 12 B | 16 B | 8 B | 8 B |
| One `int` field | 16 B | 16 B | 12 B | 16 B |
| Two `int` fields | 20 B | 24 B | 16 B | 16 B |

This is a simplified calculation showing padding effects, not a substitute for actual class layouts. HotSpot can reorder fields, handle inheritance, array lengths, and alignment per its internal rules. For some classes, header savings are absorbed by padding; for others, an object drops by an entire alignment unit.

Therefore:

- Do not treat `4 bytes × object count` as exact savings.
- Do not modify `ObjectAlignmentInBytes` just to make benchmark results look nicer.
- Re-measure each key class shape on the exact target JDK, flags, and architecture.
- For arrays, account for array headers, length, and element counts; long arrays are typically payload-dominated.

## 6. Determining Object Distribution with the Right Tools

No single tool answers allocation, live set, object layout, and retained heap simultaneously. Combine multiple sources:

| Tool | Question Answered | Limitations |
| --- | --- | --- |
| JOL (`ClassLayout`) | Class layout, field offsets, header, alignment, and shallow size | Inspects specific classes/samples; does not replace an application heap census |
| JOL (`GraphLayout`) | Footprint of an object graph reachable from a root | Depends on chosen root and graph |
| `jcmd GC.class_histogram` | Instance counts and total shallow bytes by class | High impact; depends on heap size/contents |
| Heap dump + MAT/JOL | Object distribution, array lengths, dominators, and retained heap | Storage-heavy; can trigger pauses/full GC; requires data protection |
| JFR `jdk.ObjectAllocationSample` | Allocation pressure by class/thread/stack | Sampled allocations, not a complete point-in-time live-object census |
| GC/JVM metrics | Heap used/committed, GC count/pauses, allocation rate | Does not expose per-object layout |

### Distinguishing Allocation from Live Object Distribution

A service might allocate 100 million temporary objects per minute while retaining only 2 million objects on the heap. JFR allocation samples help pinpoint **where objects are created** and relative allocation volume; heap histograms/heap dumps illuminate **objects surviving** at capture time. The two perspectives answer different questions.

If your goal is reducing heap live set and container memory, inspect retained/live objects too. If your goal is reducing allocation pressure and GC work, analyze allocation rate alongside object lifetimes.

## 7. Measuring Class Layout with Java Object Layout (JOL)

**Java Object Layout (JOL)** is an OpenJDK toolset for inspecting actual JVM object layouts. JOL displays headers, field offsets, padding, instance sizes, and object graph footprints.

Example domain class:

```java
package com.acme.shop;

public final class OrderLine {
    private final long productId;
    private final int quantity;
    private final int unitPriceCents;
    private final boolean taxable;

    public OrderLine(
            long productId,
            int quantity,
            int unitPriceCents,
            boolean taxable) {
        this.productId = productId;
        this.quantity = quantity;
        this.unitPriceCents = unitPriceCents;
        this.taxable = taxable;
    }
}
```

In an analysis program with dependency `org.openjdk.jol:jol-core`:

```java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;
import org.openjdk.jol.vm.VM;

public class ObjectLayoutReport {
    public static void main(String[] args) {
        System.out.println(VM.current().details());
        System.out.println(
                ClassLayout.parseClass(OrderLine.class).toPrintable());

        var sample = new OrderLine(101L, 2, 1599, true);
        System.out.println(
                GraphLayout.parseInstance(sample).toFootprint());
    }
}
```

Run this program separately under each JVM configuration:

```bash
# Baseline on JDK 25: compact headers disabled by default.
java -cp "app.jar:jol-core.jar" com.acme.shop.ObjectLayoutReport

# Candidate on JDK 25: compact headers enabled.
java -XX:+UseCompactObjectHeaders \
  -cp "app.jar:jol-core.jar" \
  com.acme.shop.ObjectLayoutReport
```

Reading output:

- `VM.current().details()` shows the VM mode, compressed references, and object alignment detected by JOL.
- `ClassLayout` shows offsets/header/fields and instance size of the class.
- `GraphLayout` shows total footprint of objects reachable from the sample root.
- Compare the same class/sample across two runs; do not compare outputs from two different JDKs without clearly noting differences.

JOL requires a version supporting the target JDK and may use mechanisms such as `Unsafe`/JVMTI/Serviceability Agent to read layouts. If JOL fails to recognize the runtime or reports missing attach permissions, do not use simulated results as production measurements. Consult OpenJDK JOL project documentation and manage dependency updates carefully.

## 8. Using Heap Histograms to Find High-Instance Classes

In staging or during an approved diagnostic window, capture a histogram:

```bash
jcmd -l
jcmd <pid> GC.class_histogram
```

Replace `<pid>` with the JVM's PID. The histogram lists classes, instance counts, and total shallow bytes. Use the output to locate:

- Classes with very high instance counts.
- Collection node/wrapper/entry classes.
- Small objects appearing frequently from boxing, mapping, or serialization.
- Array classes with high total bytes.
- Internal framework or library classes occupying a sizable share.

**Warning:** Oracle rates `GC.class_histogram` as **High** impact, depending on heap size and contents. Do not run it repeatedly on heavily loaded production systems. Use staging, traffic clones, or off-peak windows; evaluate pause risk and impact before relying on results.

Histograms provide shallow statistics by class, not retained-size reports. If you need to know which objects retain entire graphs in memory, use heap dumps and dominator trees in an appropriate analysis tool.

## 9. What Additional Perspectives Do Heap Dumps and JFR Provide?

### Heap Dump

```bash
jcmd <pid> GC.heap_dump /secure/diagnostics/shop-before.hprof
```

Heap dumps show object counts, instance/array sizes, and retained graphs. Per JDK 25 documentation, `GC.heap_dump` has **High** impact and by default triggers a full GC unless `-all` is specified. Therefore, generate dumps only in authorized environments or after assessing pause and disk-space risks. Heap dumps may also contain business data/PII; store them securely.

### Java Flight Recorder

The `jdk.ObjectAllocationSample` event helps identify allocation pressure by class, thread, and stack trace. It is helpful for spotting code paths creating many objects, yet it is **not** an exact census of every live object on the heap. Use JFR to see where objects are allocated; use histograms/heap dumps to see which objects are retained.

Combined workflow:

1. JFR to identify classes and stacks driving heavy allocation.
2. Heap histogram to rank instance counts and shallow bytes.
3. Heap dump to investigate retained graphs when needed.
4. JOL to inspect layouts of key classes under the exact flags.

## 10. Estimating Savings Before Benchmarking

For each class $i$, record instance count $N_i$ and shallow size measured under both configurations. Estimate:

\[
\text{Estimated saving} =
\sum_i N_i \times
(\text{size}_{i,\text{off}} - \text{size}_{i,\text{on}})
\]

For classes with varying instance shapes (especially arrays of different lengths), group by size buckets or use heap dumps to avoid overly coarse averages.

Hypothetical example:

| Class / Shape | Instances | Size Off | Size On | Estimated Reduction |
| --- | ---: | ---: | ---: | ---: |
| Small node | 10,000,000 | 32 B | 24 B | 76.3 MiB |
| DTO | 2,000,000 | 48 B | 40 B | 15.3 MiB |
| Large payload array | 10,000 | 8,208 B | 8,200 B | 0.08 MiB |
| Estimated total | — | — | — | 91.7 MiB |

These numbers are hypothetical to illustrate the calculation; they are not benchmark results for a real application. Do not multiply total instance count by 4 bytes if JOL shows key classes achieve different reductions due to alignment.

## 11. Designing a Trustworthy A/B Benchmark

To decide whether to enable compact headers, run the same application under identical conditions, changing only the object header layout.

### Hold the Environment Constant

- Same JDK vendor, build, and patch level.
- Same application artifact, dependencies, classpath/module path, and agents.
- Same OS, CPU model, container CPU quota, and memory limit.
- Same `-Xms`, `-Xmx`, GC configuration, and other JVM flags.
- Same database/broker/cache state and dataset.
- Same request mix, concurrency, arrival rate, and operation count.
- Same warm-up, measurement window, and reset procedure.

Never change heap size, GC, CPU limits, or application version simultaneously. If multiple variables change together, differences cannot be attributed to compact headers.

### Configuration on JDK 25

Baseline (flag disabled by default):

```bash
java -Xms2g -Xmx2g -jar shop-service.jar
```

Candidate:

```bash
java -Xms2g -Xmx2g \
  -XX:+UseCompactObjectHeaders \
  -jar shop-service.jar
```

If the application uses other JVM flags in production, preserve them in both runs. The two commands above illustrate only the compact-header flag difference.

### Configuration on JDK 27

JDK 27 enables compact headers by default. Use the default configuration as the candidate. If a control baseline is needed in a short-term test, also run:

```bash
java -XX:-UseCompactObjectHeaders \
  -Xms2g -Xmx2g \
  -jar shop-service.jar
```

This is a temporary disable flag for A/B testing; the JDK 27 Release Notes state it is slated for deprecation and future removal. Never make it a long-term production configuration.

## 12. Choosing Workloads and Measurement Methods

Benchmarks must reflect real application object distributions:

| Workload | Why Needed |
| --- | --- |
| Read-heavy / cache-heavy load | Tests many small objects held in caches |
| Creating/updating entities or DTOs | Evaluates business object graphs and allocations |
| Serialization/deserialization | Evaluates temporary objects, wrappers, and array payloads |
| Large batches | Tests concurrent object volume and lifetimes |
| Background consumers | Covers objects allocated in workers and event pipelines |
| Steady-state traffic | Evaluates heap/GC/latency under sustained operation |

Include two measurement groups:

1. **Memory-focused:** process an identical record count, preserve identical end state, and measure live heap/shallow bytes after an identical completion procedure or steady-state checkpoint.
2. **Performance-focused:** run identical arrival rate/concurrency and duration, measuring throughput, CPU, GC, and latency.

Run multiple iterations, alternating baseline/candidate order to reduce bias from CPU thermals, OS caches, dependencies, and environmental noise. Report medians and dispersion across runs; never conclude from a single run.

## 13. Metrics to Compare

| Metric | Interpretation |
| --- | --- |
| Live heap / used heap at matching checkpoints | Measures memory reduction for retained objects |
| Total shallow bytes by class | Identifies which classes actually shrank |
| Heap committed and RSS / container memory | Evaluates deployment footprint impact; RSS also includes native memory, stacks, and mapped files |
| Allocation rate | Checks whether object creation rate changed |
| GC frequency and pauses | Checks whether GC pressure decreased |
| CPU time / CPU utilization | Checks whether layout changes impacted CPU on this workload |
| Throughput | Checks whether processing capacity rose or fell |
| p50/p95/p99 latency | Checks both median and tail latency |
| Error rate | Ensures correctness is not compromised |

If comparing post-GC live sets, execute the exact same GC procedure in an isolated benchmark environment. Never force full GCs in production just to obtain clean numbers. Under production-like load, inspect equivalent checkpoints and use JFR/GC logs to explain variance.

Do not expect RSS to shrink by the exact heap savings: the JVM can maintain committed heap, native allocations, and memory mappings independently. Heap used, heap committed, and process RSS are distinct metrics.

## 14. Compatibility Limits and Cases Requiring Caution

Per Oracle JDK 25/27 documentation:

- Compact Object Headers applies to 64-bit HotSpot.
- When enabled, there is a limit of approximately **4 million distinct loaded classes**. Applications/plugin platforms with very high class counts must verify beforehand.
- Tools or libraries relying on internal header layouts, hard-coded field offsets, or HotSpot layout assumptions may need updates.
- Verify the runtime vendor/build, agents, native integrations, and compiler/JVMCI components in use.

Normal Java code accessing fields through the language/APIs should not rely on object byte offsets. Avoid:

- Reading/writing internal header bits or class pointers directly.
- Hard-coding offsets captured from another JVM or another run.
- Assuming `Unsafe.objectFieldOffset` yields identical values across runtimes/layouts.
- Using outdated heap inspection tools that misunderstand compact headers to judge object sizes.

If an application loads agents/native libraries that manipulate object memory directly, confirm vendor support and run integration tests with compact headers before rollout.

## 15. Deployment Decision Matrix

| Workload Evidence | Benchmark Result | Decision |
| --- | --- | --- |
| Very many small objects; headers represent a significant share | Live heap drops noticeably; p95/p99 and throughput do not degrade | Prioritize enabling on JDK 25; re-verify on target JDK |
| Many small, short-lived objects | Allocation/GC improves or stays stable; latency meets SLO | Eligible for deployment after testing under real load |
| Heap dominated by large arrays/direct buffers/off-heap | Small heap difference | Benefit may be low; prioritize optimizing payloads or dominant regions |
| Loaded class count nears 4 million limit | Risk of hitting limit | Do not enable on JDK 25 until limit is resolved/assessed |
| Library/agent/native component lacks support | Failures or unverified layout assumptions | Defer rollout, upgrade component, or obtain vendor confirmation |
| Heap drops yet CPU/p99 degrades significantly | Violates SLO | Investigate root cause; never accept solely for smaller heap |
| No meaningful difference observed | Operational/compatibility cost outweighs benefit | On JDK 25, keep default off; on JDK 27+, evaluate under new default and fix regressions rather than relying long-term on the disable flag |

A deployment decision should include:

1. Evidence of object count/size distribution.
2. Layout reports for classes with high instance counts.
3. Reproducible baseline/candidate benchmarks.
4. Compatibility and functional test results.
5. An owner accountable for monitoring heap, GC, and SLOs post-rollout.

## 16. Rollout and Post-Deployment Monitoring

For applications running JDK 25:

1. Enable compact headers in staging with `-XX:+UseCompactObjectHeaders`.
2. Run relevant functional, integration, serialization, concurrency, and native/agent tests.
3. Compare heap/GC/CPU/latency against the baseline.
4. Canary a subset of instances and inspect metrics within the same traffic window.
5. Expand rollout when memory benefits are meaningful and SLOs do not degrade.
6. Store flag configurations and benchmark results alongside release metadata for reproducibility.

For JDK 27 and later, compact headers are already the default. When upgrading, audit libraries relying on internal layouts and monitor metrics post-upgrade. If a control baseline is needed, use the disable flag only in controlled tests; do not turn that workaround into a permanent configuration.

Post-rollout, monitor:

- Heap used/committed and container RSS.
- GC frequency, pauses, and allocation rate.
- CPU utilization, throughput, and p95/p99.
- Error rates, crashes, and warnings from native/agent components.
- Loaded class counts if the application performs heavy plugin or dynamic class loading.

If regressions occur, reproduce on the exact build/JDK/flags and compare using the same workload. Do not blame compact headers from a single deployment or a single noisy metric.

## 17. Practice Exercise: Choosing Deployment for `shop-service`

### Scenario

`shop-service` retains many `OrderLine`, `ProductView`, `HashMap.Node`, and `String` instances in cache. Heap dumps show millions of small objects; several batch jobs allocate many additional temporary objects. The team is upgrading to Java 25 and wants to determine whether to enable compact headers before deployment.

### Tasks

1. **Record baseline:** JDK vendor/build, OS/CPU, container limits, heap, GC, and JVM flags.
2. **Capture histogram:** run `jcmd <pid> GC.class_histogram` in staging to rank classes by instance count and shallow bytes.
3. **Measure layouts:** use JOL `ClassLayout` for `OrderLine`, `ProductView`, and key node classes.
4. **Measure graph:** use `GraphLayout` on a sample object graph to see which child objects contribute to footprint.
5. **Inspect allocations:** collect JFR `jdk.ObjectAllocationSample` to identify stacks allocating many objects; do not treat it as a live heap census.
6. **Estimate:** compute deltas using class counts and measured sizes, clearly documenting assumptions about array lengths and alignment.
7. **Run A/B:** same artifact/JDK 25, default baseline vs. candidate with `-XX:+UseCompactObjectHeaders`.
8. **Representative load:** exercise catalog reads, order creation, cache warm-up, and batch workloads with identical datasets/arrival rates.
9. **Measure:** heap used/committed, RSS, GC, CPU, throughput, p95/p99, and error rate.
10. **Verify compatibility:** class counts, agent/native integrations, and libraries manipulating internal layouts.
11. **Decide:** enable, defer, or deprioritize based on evidence and SLOs.
12. **Plan rollout:** canary, dashboards, rollback thresholds, and monitoring owner.

### Report Template

| Item | Baseline | Compact Headers | Notes |
| --- | --- | --- | --- |
| JDK vendor/build | Not recorded | Not recorded | Must match runtime |
| Object count | Not measured | Not measured | Same workload/checkpoint |
| Top classes by instance count | Not measured | Not measured | Histogram |
| Shallow bytes | Not measured | Not measured | By class |
| JOL layout of key classes | Not measured | Not measured | Same JOL/JDK |
| Heap used/committed | Not measured | Not measured | Same checkpoint |
| RSS / container memory | Not measured | Not measured | Do not equate with heap |
| GC frequency/pauses | Not measured | Not measured | Same traffic |
| CPU/throughput | Not measured | Not measured | Same load |
| p95/p99/error rate | Not measured | Not measured | Per SLO |
| Compatibility | Not verified | Not verified | Agents/native/class count |
| Decision | Pending | Pending | Include owner and rationale |

Never fill in fabricated numbers in the report. Record commands, controlled JFR/heap dump files, workload manifests, and build metadata so others can reproduce the work.

### Completion Criteria

- Explain how 96/128-bit headers shrink down to 64 bits.
- Distinguish compact headers from compressed oops/class pointers.
- Explain why alignment makes per-instance reductions non-uniform.
- Provide object distribution data by class and size rather than total heap alone.
- Use JOL/histograms/heap analysis/JFR in their proper roles and understand each tool's overhead.
- Run A/B benchmarks changing only header layout while holding workload and runtime constant.
- Base rollout decisions on measured heap, GC, CPU, throughput, p95/p99, and compatibility.
- Distinguish enabling on Java 25 from default-on status starting in JDK 27.

## References

- [JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): promotes compact object headers to a product feature in JDK 25.
- [JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534): makes compact object headers HotSpot's default layout in JDK 27.
- [Oracle JDK 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:+UseCompactObjectHeaders`, default status, and average footprint reduction.
- [Oracle JDK 25 — Garbage Collection Tuning Guide, Other Considerations](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html): 64-bit header, class limit, and impact on live data.
- [Oracle JDK 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `GC.class_histogram`, `GC.heap_dump`, and impact levels.
- [Oracle JDK 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): heap histograms, heap dumps, and diagnostic tools.
- [OpenJDK JOL — Java Object Layout](https://github.com/openjdk/jol): `ClassLayout`, `GraphLayout`, field offsets, alignment, and footprint.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): default compact headers per JEP 534 and status of the disable flag in JDK 27.

**Conclusion:** Compact Object Headers deserve priority when the heap holds **very many small objects** and measurements confirm headers represent a substantial share. Measure instance counts, shallow sizes, alignment, and object graphs; use JOL, histograms, heap dumps, and JFR for their intended roles; then run A/B tests on the exact JDK, artifact, and workload. On Java 25, enable with `-XX:+UseCompactObjectHeaders` after testing; on JDK 27 and later, compact headers are already the default, so focus on compatibility verification and post-upgrade SLOs. Final decisions must rest on measured heap/GC/CPU/throughput/latency rather than a fixed savings percentage.
