# JEP 450: Compact Object Headers — From Experimental in Java 24 to Default in Newer JDKs

> **Chapter:** Compact Object Headers  
> **Module:** `JAVA_VERSION_JAVA24` — examines Java 24 improvements that remain valuable when developing on newer JDKs, while distinguishing standard features, experimental features, and version-dependent configurations.  
> **Last updated:** November 29, 2026. **JEP 450 is an *experimental* HotSpot feature in JDK 24**, but that is its **historical status**, not the current state: **JEP 519 promoted Compact Object Headers to a product feature in JDK 25**, and **JEP 534 enabled it by default in JDK 27**. This lesson explains JEP 450 and guides appropriate adoption for each JDK version, without recommending enabling the JDK 24 experimental flag for deploying new applications.

## 1. What Problem Does JEP 450 Solve?

Most Java objects have a **header** preceding the field data area. On 64-bit HotSpot, the traditional header provides information used by the JVM such as:

- **Mark word**: status bits for identity hash code, synchronization locking, object age, and GC.
- **Class pointer (Klass pointer)**: information for the JVM to identify the object's type and access class metadata.
- **Arrays** also need to store their **length**, and all objects are subject to **alignment/padding** rules.

In the common layout on 64-bit HotSpot with compressed class pointers, the mark word occupies **8 bytes**, and the compressed class pointer occupies **4 bytes**. Thus, before counting fields, an ordinary object's header occupies **12 bytes (96 bits)**. When compressed class pointers are not used in the legacy layout, the header can be **16 bytes (128 bits)**.

Very small objects such as tree nodes, wrappers, transaction records, DTOs, collection entries, or short-lived/long-lived small objects can contain a relatively large amount of metadata compared to their payload. If an application retains millions of objects, reducing each object by a few bytes can improve:

1. **Live heap footprint** — the amount of memory occupied by live objects.
2. **Data locality** — the likelihood that more objects sit close together in memory/CPU cache.
3. **GC pressure** — the total amount of data GC must track or move in certain workloads.
4. **Deployment density** — the number of instances that can fit on a host/container within a limited memory budget.

**JEP 450** experimented with compressing the header down to **8 bytes (64 bits)** on 64-bit HotSpot. By shrinking the header, some objects also reduce their **aligned total size**; however, **not every object will shrink by exactly 4 or 8 bytes**, because padding and payload size can absorb all of the savings.

**Scope:** This is a change to **object layout in the JVM**, not Java syntax, a library API, a new GC, or an AOT mechanism. Ordinary source code does not need to be rewritten just to use compact headers. The byte counts and flags below are specific to the corresponding **HotSpot/JDK version**, not a memory layout guarantee of the Java Language Specification.

## 2. History to Know to Avoid Outdated Configurations

| JDK Version | Compact Object Headers Status | HotSpot Default | Appropriate Control |
|---|---|---|---|
| **JDK 24** | [JEP 450](https://openjdk.org/jeps/450) — **experimental** | **Off** | Controlled experimentation with `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`. |
| **JDK 25** | [JEP 519](https://openjdk.org/jeps/519) — **product feature**, no longer experimental | **Off** | Can be enabled with `-XX:+UseCompactObjectHeaders` **without** `UnlockExperimentalVMOptions`. |
| **JDK 26** | Continues as a **product feature** | **Off** | Opt-in with `-XX:+UseCompactObjectHeaders` if benchmarks and compatibility tests pass requirements. |
| **JDK 27** | [JEP 534](https://openjdk.org/jeps/534) — **enabled by default** | **On** | **No enabling flag needed**. Can be temporarily disabled with `-XX:-UseCompactObjectHeaders` to investigate regressions; this opt-out is scheduled for future deprecation/removal. |

This is one of the most important distinctions when learning Java 24 from current documentation: **the word "experimental" in JEP 450's title was an accurate description in 2025, but is no longer the conclusion for JDK 27**. Nor should an **experimental VM flag** be confused with a **preview language feature**: Compact Object Headers do not require `--enable-preview` or `javac --release 24` to activate.

Verification references: [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [JDK 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html), and [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html).

## 3. How Does Compact Header Shrink Objects?

### 3.1. Comparing Common Layout Diagrams

```text
64-bit HotSpot, common legacy layout (compressed class pointers)
┌─────────────────────────────┬──────────────────┬─────────────────┐
│ Mark word                   │ Klass pointer    │ Fields / padding│
│ 8 bytes                     │ 4 bytes          │ ...             │
└─────────────────────────────┴──────────────────┴─────────────────┘
          Header: 12 bytes (96 bits)

64-bit HotSpot, compact object header
┌────────────────────────────────────────────────┬─────────────────┐
│ Mark word combined with class information      │ Fields / padding│
│ 8 bytes (64 bits)                              │ ...             │
└────────────────────────────────────────────────┴─────────────────┘
          Header: 8 bytes (64 bits)
```

Conceptually, unused bits in the mark word are repurposed to encode a **more compact class pointer**, rather than placing that pointer in a separate word. The JEP 450/JEP 519 implementation contains the following logical components:

| Component in Compact Header | Role |
|---|---|
| **Narrow Klass / class information** | Identifies class metadata; uses compressed encoding rather than storing a full 64-bit pointer per object. |
| **Identity hash information** | Preserves the identity hash code mechanism Java requires; `System.identityHashCode(obj)` is not removed. |
| **Lock state bits** | Represents state for monitors/locking; does not eliminate `synchronized` semantics. |
| **GC age / forwarding information** | Supports garbage collection and object relocation; encoding is adjusted so class information is not lost. |
| **Reserved bits** | Reserves space for future JVM developments. |

The initial JEPs describe **22 bits of class information**, allowing representation of nearly **4 million loaded classes**; this is a practical limit to watch out for in systems that dynamically generate an extremely large number of classes. You should not write code in a Java application that manipulates individual bits directly; bit positions are HotSpot implementation details that may change as the JVM evolves.

### 3.2. Identity Hash and Synchronization Locks Still Work

```java
Object monitor = new Object();
int first = System.identityHashCode(monitor);

synchronized (monitor) {
    int second = System.identityHashCode(monitor);
    if (first != second) {
        throw new AssertionError("Identity hash changed");
    }
}
```

This code uses **standard Java APIs** and works in both object header modes. Compact headers must preserve language/JVM guarantees related to identity and synchronization. Changing the internal metadata storage details does **not** allow applications to infer heap addresses, class metadata, or lock state by reading at a fixed offset.

### 3.3. Distinguishing Header, Payload, and Alignment

Reducing 12 bytes to 8 bytes is a **header reduction**, not automatically a **4-byte reduction per instance**. Illustrative examples for 64-bit HotSpot with 8-byte object alignment:

| Object Shape | Legacy Layout May Occupy | Compact Header May Occupy | Why? |
|---|---:|---:|---|
| `new Object()` | 16 B | 8 B | With no fields, legacy layout needs 4 B padding after the 12 B header. |
| Object with two `int` fields | 24 B | 16 B | 8 B payload; pre-alignment total is 20 B vs. 16 B. |
| Object wrapping one `long` | 24 B | 16 B | Smaller header lets the 8 B payload fit inside 16 B. |
| Object wrapping one `int` | 16 B | 16 B | Both 12+4 and 8+4 round up to 16 B with 8-byte alignment. |
| A small array | **Depends on element count** | **Depends on element count** | Besides header, there is length, payload, and padding; sometimes the total is unchanged. |

**These numbers are examples dependent on HotSpot layout, architecture, and alignment**, not a universal guarantee across all Java builds. For a specific class with multiple fields, the JVM may order fields differently from intuitive assumptions; size is also affected by superclasses, reference compression, array types, and `-XX:ObjectAlignmentInBytes`. **Measure the actual process** rather than multiplying the object count by "4 bytes saved" and claiming that entire total was saved.

## 4. JDK 24: Enabling the Experimental Feature for Historical Testing

### 4.1. Correct Syntax on JDK 24

```bash
# Only on HotSpot JDK 24 builds supporting JEP 450.
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version
```

**Why are both flags needed?** In JDK 24, `UseCompactObjectHeaders` is registered as an *experimental VM option*, so HotSpot refuses to enable it unless unlocked first. Place `-XX:+UnlockExperimentalVMOptions` **before** `-XX:+UseCompactObjectHeaders` to avoid option-ordering errors.

Example running a compiled application:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders \
     -Xms512m -Xmx512m -jar my-service.jar
```

`my-service.jar` is just a placeholder for an application JAR with a Main-Class. The trailing `\` is line-continuation syntax in **POSIX shells**; when running in PowerShell, write it on a single line or use PowerShell's line-continuation syntax. The `-Xms/-Xmx` flags here only illustrate keeping the same heap limits across benchmark runs; choose limits suitable for the actual application.

**Do not deploy new systems on JDK 24 solely to use experimental compact headers.** On JDK 25–26, the feature is a product flag; on JDK 27, it is enabled by default.

### 4.2. A Historical Limitation Regarding CDS on Oracle JDK 24

In **Oracle JDK 24**, standard CDS archives specifically built for compact headers are **not pre-packaged** in the JDK distribution. The JDK 24 release notes describe creating your own archive with:

```bash
# HISTORICAL MIGRATION information for JDK 24, not general JDK 27 guidance.
java -Xshare:dump -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders
```

This command may require write permissions to the JDK installation's archive location and also depends on the JDK distribution. On JDK 25, supported builds may include `classes_coh.jsa`; JDK 27 adjusted CDS to match **compact headers enabled by default**. **Do not copy the JDK 24 manual archive generation instructions to JDK 27**; use the archives shipped with the runtime or the custom archive creation mechanism per current JDK documentation.

CDS/AOT cache and Compact Object Headers are **distinct optimizations that can interact**. The chosen header layout must match the archive/runtime; do not look solely at startup time to conclude Compact Object Headers are faster/slower when CDS happens to be disabled at the same time.

## 5. JDK 25–26: Product Flag, Controlled Opt-In

JEP 519 promoted Compact Object Headers to a HotSpot **product feature**. Starting in JDK 25, unlocking experimental options is unnecessary:

```bash
# JDK 25 or JDK 26: off by default; enable to benchmark before deployment.
java -XX:+UseCompactObjectHeaders -jar my-service.jar
```

If an A/B comparison is needed:

```bash
# JDK 25/26 Baseline
java -XX:-UseCompactObjectHeaders -jar my-service.jar

# JDK 25/26 Experiment
java -XX:+UseCompactObjectHeaders -jar my-service.jar
```

Both runs must use **the same JDK build, application binary, GC, heap, CPU, workload, and container limits**. On JDK 25/26, adding just the single flag is the supported testing approach; do not keep passing `UnlockExperimentalVMOptions` if Compact Object Headers is the only target, as that reflects outdated JDK 24 configuration.

Moving from experimental to product does **not** mean the feature turns on automatically in Java 25/26. According to release notes, the default in these versions remains **OFF**. JDK 27 flipping the default to ON should be treated as a migration change.

## 6. JDK 27: Compact Object Headers Enabled by Default

According to [JEP 534](https://openjdk.org/jeps/534) and the September 2026 Oracle Release Notes, 64-bit HotSpot on **JDK 27 enables Compact Object Headers by default**. Therefore, for normal applications:

```bash
# No flags needed: compact headers are the default on HotSpot JDK 27.
java -jar my-service.jar
```

When isolating compatibility issues or regressions:

```bash
# JDK 27: temporarily disable compact object headers for comparison.
java -XX:-UseCompactObjectHeaders -jar my-service.jar
```

**Flag lifecycle warning:** `-XX:-UseCompactObjectHeaders` is a **temporary escape hatch**, slated for deprecation and removal in a future release. If a system only works correctly with compact headers disabled, you must **fix the library/agent making layout assumptions**, rather than keeping the opt-out flag as a "permanent solution".

### 6.1. A Flag Not to Carry Over from Older JDKs to JDK 27

Oracle JDK 27 marked `UseCompressedClassPointers` as **obsolete**: if `-XX:+UseCompressedClassPointers` or `-XX:-UseCompressedClassPointers` is passed on the command line, the JVM reports that the option is ignored. As of JDK 27, the JVM always uses compressed class pointers inside objects. Therefore:

- **Do not** advise learners to disable `UseCompressedClassPointers` to "disable compact headers" — on JDK 27 that action has **no effect**.
- When A/B testing is needed, use `-XX:-UseCompactObjectHeaders` on JDK 27 (only while isolating issues).
- Remove `UseCompressedClassPointers` flags from legacy startup templates; watch for launcher warnings after upgrading the JDK.
- `UseCompressedOops` is a **different flag** (compressing object references); do not conflate the two flags or assume one replaces the other.

### 6.2. Checking Actual Flags Instead of Guessing from the JDK

On machines with multiple JDKs, the `java` command may point to a different runtime than expected. Verify with:

```bash
java -version
java -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders
```

On **PowerShell**, use:

```powershell
java -version
java -XX:+PrintFlagsFinal -version 2>&1 | Select-String UseCompactObjectHeaders
```

The output typically contains a line with `true` or `false`. Seeing `false` on JDK 27 warrants checking launcher options, environment variables such as `JAVA_TOOL_OPTIONS`, custom runtime images, and the JDK vendor build. If you need to know the state of a **running process**, inspect that exact process and its JVM flags; running a fresh `java -version` in a shell **does not prove** the production process is using the same flags.

## 7. Measuring Actual Object Size with Java Instrumentation

There is no pure Java API that guarantees reporting the exact memory layout size of every object across all JVMs. However, the Java Instrumentation API provides `Instrumentation.getObjectSize(Object)` to obtain an **implementation-specific approximation of an object's own size**. This API does **not** add the sizes of referenced objects, nor does it measure total heap in use. Nevertheless, it is useful for comparing layouts between the two modes on the same JDK.

### 7.1. Agent for Measuring Shallow Object Size

File `SizeAgent.java`:

```java
import java.lang.instrument.Instrumentation;

public final class SizeAgent {
    private static volatile Instrumentation instrumentation;

    public static void premain(String args, Instrumentation inst) {
        instrumentation = inst;
    }

    public static long sizeOf(Object object) {
        var current = instrumentation;
        if (current == null) {
            throw new IllegalStateException(
                    "Run with -javaagent:size-agent.jar");
        }
        return current.getObjectSize(object);
    }
}
```

File `HeaderSizeDemo.java`:

```java
public final class HeaderSizeDemo {
    record Pair(int left, int right) {}

    static void printSize(String label, Object object) {
        System.out.printf("%-20s: %d bytes%n",
                label, SizeAgent.sizeOf(object));
    }

    public static void main(String[] args) {
        printSize("new Object()", new Object());
        printSize("Pair(int,int)", new Pair(1, 2));
        printSize("boxed Long", Long.valueOf(1_000L));
        printSize("boxed Integer", Integer.valueOf(1_000));
        printSize("long[1]", new long[1]);
    }
}
```

Create `agent.mf` (with a **trailing blank line at the end of the file**):

```text
Manifest-Version: 1.0
Premain-Class: SizeAgent

```

Compile and package the agent JAR on JDK 24+:

```bash
javac --release 24 -d out SizeAgent.java HeaderSizeDemo.java
jar --create --file size-agent.jar --manifest agent.mf -C out SizeAgent.class
```

Then run **the same agent and compiled classes** under both header modes:

```bash
# JDK 25/26: non-compact baseline
java -XX:-UseCompactObjectHeaders -javaagent:size-agent.jar -cp out HeaderSizeDemo

# JDK 25/26: compact object headers ON
java -XX:+UseCompactObjectHeaders -javaagent:size-agent.jar -cp out HeaderSizeDemo

# JDK 27: compact ON by default
java -javaagent:size-agent.jar -cp out HeaderSizeDemo

# JDK 27: for A/B testing or diagnostics only, temporarily disable compact
java -XX:-UseCompactObjectHeaders -javaagent:size-agent.jar -cp out HeaderSizeDemo
```

For JDK 24, the corresponding command to **enable** it is:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -javaagent:size-agent.jar -cp out HeaderSizeDemo
```

Illustrative output on a 64-bit HotSpot with 8-byte alignment might look close to:

| Object | Traditional Header | Compact Header |
|---|---:|---:|
| `new Object()` | 16 B | 8 B |
| `Pair(int,int)` | 24 B | 16 B |
| `Long.valueOf(1000L)` | 24 B | 16 B |
| `Integer.valueOf(1000)` | 16 B | 16 B |
| `new long[1]` | 24 B | 24 B |

**Do not assume every machine returns this exact table.** `getObjectSize` returns an **implementation-specific approximation**, and results can vary with alignment settings, JVM, class layout, architecture, or options. More importantly, `getObjectSize` measures an object's **shallow size**, excluding objects referenced by its fields, allocator/GC overhead, and many aspects of RSS.

**Why use an agent instead of `Unsafe`?** The agent uses the public `java.instrument` API to observe size, avoiding direct address reads or reading header fields through internal APIs. If you need to inspect detailed field ordering and padding, you can use **OpenJDK JOL (Java Object Layout)** updated for the target JDK; JOL is an **external** diagnostic tool, not a `java.base` library or production dependency.

## 8. Measuring Heap and GC: Smaller Objects Do Not Prove Faster Applications

To decide whether to apply Compact Object Headers, you need to know your **application's data profile**. For example:

- Systems holding millions of nodes, entities, wrappers, `Map` entries, or short-lived/small objects: total header overhead can be significant.
- Applications primarily holding a few very large `byte[]` / `int[]` arrays: the header-to-payload ratio is tiny, so the overall impact may be negligible.
- Applications allocating many objects that die very quickly: actual allocation/GC behavior must be measured, not just sample object sizes.
- Systems bottlenecked on DB/network: shrinking headers may reduce memory usage, but **will not by itself solve** latency bottlenecks.

### 8.1. Metrics to Record

| Metric | Suggested Measurement Method | Why Measure It? |
|---|---|---|
| **Live heap after warm-up** | JFR/heap analysis or GC metrics under the same workload | Verifies how much smaller live objects actually are; avoid confusing this with the header reduction percentage. |
| **Peak RSS and container memory** | OS/container metrics, cgroups | RSS includes heap plus native memory, stacks, and code cache; do not expect the same ratio as shallow object size. |
| **GC pause p95/p99** | GC logs/JFR | Less memory does not mean every pause is shorter; depends on the collector. |
| **Allocation rate and throughput** | JFR allocation events/benchmark | Identifies CPU trade-offs from header access, allocation, and GC. |
| **Request p50/p95/p99** | Load test with identical traffic, warm-up, concurrency | Detects performance regressions even when the heap is smaller. |
| **Startup/readiness** | Measure multiple times, note CDS/archive details | CDS may differ between modes, affecting startup observations. |
| **Loaded class count** | Class loading metrics and JVM tooling | Systems generating massive numbers of dynamic classes must watch the ~4 million class limit of this header format. |

### 8.2. Controlled Benchmarking Process

1. **Fix the environment:** JDK vendor and build, JVM architecture, GC, `-Xms`/`-Xmx`, `ObjectAlignmentInBytes`, dependencies, traffic, container CPU/memory.
2. **Measure baseline:** run without compact headers on the **same JDK release**; on JDK 25–27 use `-XX:-UseCompactObjectHeaders`.
3. **Measure compact:** run with `-XX:+UseCompactObjectHeaders` on JDK 25/26 or default on JDK 27, changing only the header layout variable.
4. **Warm up identically:** discard warm-up using the same criteria, repeat multiple times, and record variance.
5. **Compare heap, RSS, pauses, throughput, and latency**, avoiding relying solely on the byte count of `new Object()`.
6. **Verify compatibility:** run tests with real frameworks, native agents, monitoring, code generators, and class loaders.
7. **Summarize benefits and risks:** savings depend on the proportion of small objects; do not promise "20% faster" for every service.

Depending on the workload, studies and JEPs have recorded substantial footprint reductions on object-dense heaps. However, **this is neither an SLA nor a universal reduction rate**. Certain field/padding alignments keep object sizes unchanged, and a service's total RSS may be dominated by large native components.

## 9. Special Compatibility Cases to Check

### 9.1. `sun.misc.Unsafe`, Hard-Coded Offsets, and Native Agents

Some legacy code assumes:

```java
// ANTI-PATTERN: assumes the first field always starts at a fixed offset.
// long value = UNSAFE.getLong(object, 16L);
```

When the header changes, the assumption that **"the field is at offset 12/16 bytes"** may no longer hold. Severe consequences can include reading corrupted values, intermittent bugs, or crashes. Evaluate:

- Native/JNI code, APMs/profilers, or JVM TI extensions reading raw object memory.
- Serialization/proxy/ORM libraries with code paths using `Unsafe.objectFieldOffset` or caching incompatible offsets.
- Frameworks using internal APIs to infer object size, class pointers, or mark words.
- Heap introspection tools, debuggers, crash dump analyzers, and memory agents tightly coupled to HotSpot layout.

**Important distinction:** Not every use of `Unsafe.objectFieldOffset(field)` is wrong; the risk comes from **hard-coded offsets**, assuming a static layout, or reusing offsets obtained under a different runtime. Prefer public APIs, appropriate reflection/`VarHandle`, and library versions tested against the target JDK.

### 9.2. `synchronized` Synchronization and `System.identityHashCode`

With compact headers active, the JVM must still support:

- `synchronized` on ordinary objects, contention, and monitor enter/exit;
- `Object.wait()/notify()/notifyAll()` according to the JVM contract;
- `System.identityHashCode(Object)` and cases where an object is both hashed and locked;
- GC relocating objects and updating metadata.

These code paths should be covered in regression tests, especially when the application uses heavy locking, virtual threads, or concurrency libraries. Never hand-roll mark word decoding in Java to "read lock state", as it is not an interface guaranteed to applications by the JLS/JVMS.

### 9.3. GC, CDS, AOT, and Containers

Compact Object Headers is a **layout** change, not a GC algorithm. It can be used with collectors supported by the corresponding HotSpot version, but the GC component still governs pauses, throughput, and object relocation. G1, ZGC, or Shenandoah have different characteristics; **benchmark with the actual collector**.

Other features in the Java 24 module such as **AOT class loading/linking (JEP 483)**, **Stream Gatherers (JEP 485)**, **Class-File API (JEP 484)**, and **virtual threads** are **independent** capabilities. They may indirectly change class counts, object counts, or application startup, but Java syntax does not need changes to "allow compact headers".

When running in containers, measure **heap + non-heap + native memory**. Even if live heap is smaller, `-Xmx` and cgroup limits do not automatically shrink; increasing deployment density requires checking memory headroom, GC behavior, and SLAs.

## 10. Upgrade Checklist: JDK 24 → 25/26 → 27

| Task | JDK 24 → 25/26 | JDK 25/26 → 27 |
|---|---|---|
| Startup flags | If COH is needed, replace the experimental pair with **`-XX:+UseCompactObjectHeaders`**. | Remove unnecessary enabling flag (default ON); consider `-XX:-UseCompactObjectHeaders` **only for short-term diagnostics**. |
| Product status | Promoted from experimental to product feature, still OFF by default. | Enabled by default ON per JEP 534. |
| Compressed class pointer | Audit legacy code/flags; avoid assuming fixed pointer fields. | Remove `UseCompressedClassPointers` flag as it is obsolete. |
| CDS archives | Do not carry manually generated JDK 24 archives to newer JDKs. | Use archives matching JDK 27 and the default layout; do not copy archives across releases. |
| Tooling | Update JOL, profilers, agents, and JNI/Unsafe-dependent libraries. | Retest since COH is enabled by default even without explicit configuration. |
| Correctness | Unit/integration/soak tests covering hashing/locking/GC. | Same; add tests for legacy code containing hard-coded offsets. |
| Performance | Benchmark same JDK and workload with/without COH. | Keep a non-compact baseline for diagnostics; measure startup, heap, GC, and p95/p99. |
| Rollout | Opt-in per host group/canary if beneficial. | Canary the upgrade, keeping rollback to prior JVM/JDK or **temporary** flag opt-out while investigating. |

**Note:** Disabling compact headers on JDK 27 for comparison is not a long-term strategy, as the option is slated for future removal. If a library depends on raw object layout, update or replace the library.

### 10.1. Canary Rollout Workflow

```mermaid
flowchart TD
    A["Identify target JDK version and runtime vendor"] --> B["Audit Unsafe/JNI/agents and CDS"]
    B --> C["Build + unit/integration tests"]
    C --> D["Compare header ON/OFF on the same JVM"]
    D --> E{"Any regression or bug?"}
    E -->|"Yes"| F["Isolate native tools, field offsets, locking, GC"]
    F --> G["Update code/tools and rerun"]
    E -->|"No"| H["Canary real traffic with monitoring"]
    G --> D
    H --> I{"Do heap, RSS, pauses, p99 meet targets?"}
    I -->|"Yes"| J["Gradually expand rollout"]
    I -->|"No"| F
```

This workflow avoids two extremes: **ignoring a default improvement that can reduce footprint**, or **enabling the feature and assuming everything automatically runs faster**. Benefits must be measured and recorded against the service's metrics.

## 11. Frequently Asked Questions

### 11.1. Does Enabling Compact Object Headers Require Modifying Java Source Code?

**Normally no.** The JVM changes the header, not the Java object model, how fields are accessed in source code, or `javac` compilation requirements. Practical exceptions are code or native tools relying on internal object layout, hard-coded field offsets, or mark word structure. Those are points to audit and fix, not Java language changes.

### 11.2. Is JEP 450 a Preview Feature Requiring `--enable-preview`?

**No.** In JDK 24 it is an **experimental HotSpot VM feature** using `UnlockExperimentalVMOptions`. `--enable-preview` enables *preview language/VM features* in the compiler/runtime; it does not enable compact headers. By JDK 25, COH is a product feature, and by JDK 27 it is enabled by default.

### 11.3. Is Every Object 4 Bytes Smaller?

**No.** That is the reduction of the **common header from 12 B to 8 B**, whereas aligned object size depends on fields, array length, and padding. For example, an object holding a single `int` may remain 16 B in both modes; an empty object may drop from 16 B to 8 B.

### 11.4. Do Objects Still Have Identity Hash and Monitors?

**Yes.** `System.identityHashCode`, `synchronized`, and monitor semantics must still be guaranteed by the JVM. Changing the internal metadata representation does not alter the ordinary Java programming contract.

### 11.5. Can the Same Flags Be Used Across JDK 24, 25, and 27?

**Should not.** JDK 24 requires unlocking experimental options; JDK 25/26 use the product flag; JDK 27 **enables it by default**, and should only disable it temporarily for diagnostics. Carrying over old launcher scripts unchanged easily causes warnings, errors, or perpetuates outdated workarounds.

### 11.6. Does Increasing Dynamic Class Counts Have an Impact?

**Potentially.** Compact headers use compressed class pointer encoding with a representation limit of nearly **4 million classes**. Most applications do not approach this limit, but systems generating millions of class loaders or hidden classes need to monitor live class counts and test realistically.

### 11.7. Are Compact Object Headers and AOT Cache the Same Thing?

**No.** COH changes **per-object metadata** in the heap; AOT cache optimizes **startup/class loading-linking work**. Both can affect performance, so test them separately and watch CDS/AOT artifact compatibility with the header layout and JDK.

## 12. Error and Diagnostics Reference Table

| Symptom | Common Cause | Resolution |
|---|---|---|
| `Unrecognized VM option 'UseCompactObjectHeaders'` | JVM too old, unsupported vendor build, or typo in option. | Check `java -version`, select a supported HotSpot JDK 24+ build, and verify actual flags. |
| VM reports option is experimental | Enabling COH on JDK 24 without unlocking. | Only for historical JDK 24 environments: place `-XX:+UnlockExperimentalVMOptions` before `-XX:+UseCompactObjectHeaders`. |
| Flag enabled on JDK 25 but footprint barely changes | Many objects absorbed by padding, or heap dominated by arrays/off-heap. | Measure shallow sizes + live heap; analyze class histograms and real workloads. |
| JDK 27 reduces footprint even without flags | **Expected new behavior** per JEP 534. | Note that COH is default; benchmark on the same runtime if verification is needed. |
| JDK 27 warns `UseCompressedClassPointers` is ignored | Flag became obsolete in JDK 27. | Remove flag from launchers. To test COH OFF, temporarily use `-XX:-UseCompactObjectHeaders`. |
| Tests using `Unsafe` start reading wrong fields | Code assumes fixed offsets/mark word layout. | Fix code to avoid layout dependencies; update frameworks/agents and verify field offsets. |
| Native/JVM agent crashes only when COH is ON | Tool assumes legacy header or lacks support for newer JDKs. | Halt rollout, update agent/JDK, reproduce in an isolated environment, and report to vendor. |
| Slow startup when testing COH on JDK 24 | Matching CDS archive not bundled with Oracle JDK 24. | Recognize this as a historical limitation; do not conclude COH slows startup. Use a current runtime or explicitly inspect CDS. |
| GC p99 increases despite smaller heap | Workload/collector/heap sizing experiences different trade-offs. | Benchmark with the same GC, latency targets, and heap/container limits; do not judge solely from object size. |
| `Class loading` errors when generating massive class counts | Hitting class index representation limit or other metaspace/classloader pressure. | Reduce class generation, update tooling, stress-test limits, and reconsider design. |

## 13. Practice Exercises

**Exercise 1 — Header Calculation:** An object has 2 `int` fields with 8-byte alignment. Compare its size with a 12 B header versus an 8 B header. **Hint:** 12 + 8 = 20 B rounds up to 24 B; 8 + 8 = 16 B.

**Exercise 2 — Why Don't All Objects Shrink?** An object has one `int` field. Before: 12 + 4 = 16 B; after: 8 + 4 = 12 B, which aligns to 16 B. Explain the role of padding and why you cannot multiply 4 bytes by the total number of objects to determine heap savings accurately.

**Exercise 3 — Launcher Migration:** Given:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -jar app.jar
```

Write the command to use for testing on JDK 25, and the default production command on JDK 27. **Hint:** JDK 25 only needs `-XX:+UseCompactObjectHeaders`; JDK 27 needs no enabling flag.

**Exercise 4 — Measuring Object Size:** Use `SizeAgent` and `HeaderSizeDemo` on JDK 25/26 with the flag ON/OFF. Compare `Object`, `Pair`, `Long`, `Integer`, and arrays. Explain why the API only measures shallow size and why it is not an RSS measurement.

**Exercise 5 — Auditing Native Dependencies:** Locate code using `Unsafe.getLong(obj, fixedOffset)`, cached field offsets, JNI, JVM TI, or native profilers. Explain which assumptions may break with compact headers and propose tests before rolling out on JDK 27.

**Exercise 6 — Designing a Benchmark:** Create a plan to measure p50/p95/p99 latency, live heap, peak RSS, GC pauses, and throughput for the same app build on JDK 27 with headers ON/OFF. Specify how to hold GC, heap, startup/CDS, and warm-up constant; state which conclusions can and cannot be drawn.

**Exercise 7 — Distinguishing Features:** Compare Compact Object Headers with `Stream.gather(...)`, virtual threads, and AOT cache: which require Java source API changes? Which mechanisms primarily affect object layout, loading/linking, concurrency, or pipeline transformations?

## 14. Adoption Decisions in Current Projects

| Project | Reasonable Choice |
|---|---|
| New application on JDK 27 / HotSpot | **Keep default** COH ON; monitor heap and performance, audit native tooling. |
| JDK 25/26 application with many small objects | Test `-XX:+UseCompactObjectHeaders` in benchmark/canary environments; roll out if genuinely beneficial and compatible. |
| Legacy JDK 24 application under maintenance | Understand JEP 450/experimental flags for diagnostics; prioritize **upgrading the JDK** over enabling experimental features on an old release. |
| Tools storing objects via memory offsets or native agents | Update libraries/vendors, write layout-independent tests, and verify on JDK 27; do not keep COH-disabling flags long-term. |
| Applications with mostly large arrays/off-heap data | Likely very small benefit; decide based on actual heap and RSS measurements. |
| Services using CDS/AOT aiming to reduce startup | Verify header mode, CDS archive, and JVM version **together**; COH does not replace startup tuning. |

JEP 450 remains valuable for understanding **why JDK 27 uses an 8-byte header**. However, when writing configuration documentation **today**, you must clearly highlight the transition **experimental (24) → product opt-in (25–26) → default ON (27)**, rather than teaching the JDK 24 experimental flag as a general best practice.

## 15. Official References

1. [OpenJDK — JEP 450: Compact Object Headers (Experimental)](https://openjdk.org/jeps/450) — 64-bit layout design and experimental status in JDK 24.
2. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — notes header reduction from 96/128 to 64 bits and the experimental flag pair.
3. [Oracle JDK 24 — Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — enabling COH and specific notes on CDS archives in JDK 24.
4. [OpenJDK — JEP 519: Compact Object Headers](https://openjdk.org/jeps/519) — becomes a product feature in JDK 25.
5. [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — confirms the feature is no longer experimental.
6. [Oracle JDK 25 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html) — `UseCompactObjectHeaders` as a product option, OFF by default, CDS archives supported.
7. [OpenJDK — JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534) — default ON in JDK 27.
8. [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — 64-bit header as default.
9. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — temporary flag to disable COH and `UseCompressedClassPointers` becoming obsolete.
10. [Oracle JDK 27 — `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:-UseCompactObjectHeaders`, `ObjectAlignmentInBytes`, `UseCompressedOops`.
11. [Oracle JDK 27 — GC Tuning, Other Considerations](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html) — impact on heap and class count limits.
12. [Oracle Java SE 27 — `Instrumentation.getObjectSize`](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/Instrumentation.html#getObjectSize(java.lang.Object)) — measuring approximate shallow object size.
13. [OpenJDK — JOL (Java Object Layout)](https://openjdk.org/projects/code-tools/jol/) — tool for analyzing object layout and padding.
14. [Inside.java — JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/) — confirms Compact Object Headers becoming default.

> **Limitations:** Size figures in this lesson are illustrative for 64-bit HotSpot with common alignment, not an object layout specification for every JVM. Measure on your actual runtime environment and thoroughly check native/agent compatibility before rollout. This is a STEP 4 content draft, prior to subsequent Content QA and expert benchmarking passes.
