# Designing Footprint Measurements and Identifying Compatibility Limits

> **Chapter:** Compact Object Headers · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** November 29, 2026.  
> This lesson focuses on **controlled measurement of actual heap savings** from *Compact Object Headers* (COH), distinguishing header size from aligned instance size, and identifying compatibility cases to verify during JDK upgrades. It uses Java 24 as the historical starting point while prioritizing **current applicability on JDK 25–27**, avoiding outdated VM flag advice.

## 1. JDK Milestones to Distinguish Before Measuring

Compact Object Headers is an **object layout change inside the HotSpot JVM**, not a new Java data type or syntax. Three release milestones directly shape experiment design:

| JDK | JEP and Status | HotSpot Default | Setting to Test Compact Headers |
| --- | --- | --- | --- |
| **24** | [JEP 450 — Experimental](https://openjdk.org/jeps/450) | **Off** | `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` |
| **25–26** | [JEP 519 — Product feature](https://openjdk.org/jeps/519) | **Off** | `-XX:+UseCompactObjectHeaders` |
| **27** | [JEP 534 — Enabled by Default](https://openjdk.org/jeps/534) | **On** | No flag needed; can test disabling via `-XX:-UseCompactObjectHeaders` |

**As of November 29, 2026**, JDK 27 has been released with compact headers enabled by default. Oracle's [JDK 27 release notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) also state that **`-XX:-UseCompactObjectHeaders` is expected to be deprecated and removed in a future release**. Therefore, disabling compact headers should only be treated as a **time-bounded control** or temporary compatibility measure, not a permanent operational direction.

JDK 24 is a **non-LTS** release, and `UnlockExperimentalVMOptions` is only needed when **reproducing Java 24**. On JDK 25 LTS, the feature is a product option (not incubator/preview), yet **not enabled by default**. Do not copy enable/disable recipes across versions without checking the actual JVM.

> **Distinction:** JEP 450/JEP 519/JEP 534 address **object headers on the Java heap**. They are not AOT Class Loading & Linking, native memory reduction, `Metaspace` metadata reduction, JAR compression, `jlink`, or API changes like Stream Gatherers and the Class-File API.

## 2. Shrinking Headers from 12 to 8 Bytes Does Not Mean Every Object Saves 4 Bytes

In typical 64-bit HotSpot configurations prior to compact headers, an object header consists of:

- **8-byte mark word**, holding information such as identity hash, lock state, object age, and GC bits.
- **4-byte compressed class pointer (klass word)**, pointing to class metadata.

Totaling **12 bytes (96 bits)**; with uncompressed class pointers on older JDKs, headers could be **16 bytes (128 bits)**. Compact headers merge the mark word and a tighter compressed class pointer into **one 8-byte (64-bit) word**. The class pointer is represented in **22 bits**; identity hash, lock/age bits, and GC mechanisms are reorganized. Java-level `hashCode`, `System.identityHashCode`, and `synchronized` must preserve their **functional contracts**.

```text
Traditional HotSpot (64-bit, compressed class pointer)
+---------------------------+----------------------+-----------+
| Mark word: 8 bytes        | Klass word: 4 bytes  | Fields... |
+---------------------------+----------------------+-----------+
                    Header = 12 bytes

HotSpot compact object headers
+----------------------------------------------------+-----------+
| One compact header word: 8 bytes                   | Fields... |
| (klass ID + identity hash + lock/GC metadata)      |           |
+----------------------------------------------------+-----------+
                    Header = 8 bytes
```

**Most important measurement rule:** An object's allocated size is **rounded up by `ObjectAlignmentInBytes`** (typically 8 bytes). Conceptual formula:

```text
instanceSize = roundUp(headerBytes + fieldBytes + internalPadding,
                       objectAlignment)
```

Because `fieldBytes` is also governed by field ordering/packing, per-type alignment, inheritance, and VM layout decisions, this formula is only a mental model. **Always obtain measurements from the JVM/JOL for actual classes**, rather than simply summing field sizes yourself.

### 2.1. Four Cases Yielding Very Different Results

Assuming **64-bit HotSpot**, **8-byte object alignment**, and compressed class pointers/references under common configs. These numbers are **theoretical illustrations**, not measurements taken on your current machine:

| Object Kind | Traditional Size | Compact Headers | Change | Why |
| --- | ---: | ---: | ---: | --- |
| `new Object()` | 16 B | 8 B | **−8 B** | Both align to multiples of 8 |
| `OneInt { int x; }` | 16 B | 16 B | **0 B** | Header shrinks, but padding absorbs the difference |
| `Pair { int x; int y; }` | 24 B | 16 B | **−8 B** | 12+8 rounds to 24; 8+8 equals 16 |
| `new int[3]` | 32 B | 24 B | **−8 B** | Arrays also have a length field and alignment |

These numbers show clearly: **a 4-byte header reduction does not mean object size drops by 4 bytes**. With 8-byte alignment, an instance typically shrinks by 0 or 8 bytes; object type and field layout determine the outcome. Large arrays may shrink by a few bytes **per array**, never 4 bytes **per element**.

### 2.2. Heaps with Many Small Objects Benefit More Than Large-Array Data

- **Many millions of small instances**: e.g., graph nodes, cache entries, ASTs, boxed numbers, or DTOs — the header is a high fraction of each instance, yielding significant potential savings.
- **Very large `byte[]`/`int[]` arrays**: payload data overwhelms the header; per-array header savings are usually negligible relative to total size.
- **Apps relying heavily on direct `ByteBuffer`s/off-heap/native memory**: compact headers do not directly shrink regions outside the Java heap.
- **Apps with few live objects yet high transient allocation**: allocation traffic and GC may improve, while **live heap footprint** barely changes; check allocation rate as well.
- **Large sets of objects whose field layouts hit alignment boundaries**: can save **0 B/instance** even though the header itself is smaller.

Thus, the goal of an experiment is measuring **how many live bytes actually remain**, not promising "20% heap reduction" for every application. Numbers in JEPs are reference benchmarks, not guaranteed outcomes for individual services.

## 3. Identifying the Actual VM and Flags Before Experimenting

The JEP design targets **64-bit HotSpot**. Non-HotSpot vendors/JVMs, specialized builds, or other environments may use different flags/layouts. Before every run, verify:

```text
java -version
java -XX:+PrintFlagsFinal -version
```

In `PrintFlagsFinal` output, look for flags such as:

```text
UseCompactObjectHeaders
ObjectAlignmentInBytes
UseCompressedOops
UseG1GC / UseZGC / UseParallelGC (depending on config)
MaxHeapSize
```

On Linux/macOS you can filter:

```bash
java -XX:+PrintFlagsFinal -version 2>&1 |
  grep -E 'UseCompactObjectHeaders|ObjectAlignmentInBytes|UseCompressedOops'
```

On Windows PowerShell:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String 'UseCompactObjectHeaders|ObjectAlignmentInBytes|UseCompressedOops'
```

Record **`java.home`, `java.vm.name`, `java.runtime.version`, vendor/build, OS/architecture, GC, alignment, and heap options**. Do not assume that because you are on Java 27 **every JVM** shares the same internal layout; verify HotSpot and flag values from **the real process**. For a running app, use:

```text
jcmd <PID> VM.version
jcmd <PID> VM.flags -all
jcmd <PID> GC.heap_info
```

`<PID>` is the Java process ID; substitute the real value. `VM.flags -all` prints the target JVM's flags and is more reliable than checking a shell on another host. You cannot toggle compact headers by modifying flags **on a running heap**: it is a **JVM startup** layout choice requiring a **restart** in the control configuration.

### Legacy Flags No Longer Recommended

In **JDK 27**, `UseCompressedClassPointers` became **obsolete**: Oracle notes the JVM **ignores** `-XX:+UseCompressedClassPointers` or `-XX:-UseCompressedClassPointers` and warns that support was removed. Class pointers are always compressed in current HotSpot designs. **Do not instruct enabling `UseCompressedClassPointers` as a required step on JDK 27.**

Conversely, `UseCompressedOops` controls **heap object references** (oops), distinct from the compressed **class pointer** in the header. It remains an important measurement factor: toggling `UseCompressedOops` alters reference field and reference array sizes. When studying compact headers alone, **keep `UseCompressedOops` and `ObjectAlignmentInBytes` identical across runs**.

Sources: [Oracle JDK 27 Release Notes — UseCompressedClassPointers obsolete](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), [Oracle Java Command JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 4. A/B Design Must Isolate a Single Variable

Goal: measure the impact of **compact headers on/off on the exact same JDK build**, without accidentally measuring changes in GC, JIT, class libraries, CDS, container CPU, or vendor builds.

### 4.1. Three Experimental Layers

| Layer | Question to Answer | Suitable Tools/Metrics |
| --- | --- | --- |
| **A — Per-instance layout** | How many bytes does one `Pair`, `OneInt`, or array actually take? | **JOL** `ClassLayout` or `Instrumentation.getObjectSize` on the exact JVM |
| **B — Live heap / class mix** | How many live instances exist and how much do total shallow bytes change? | `jcmd GC.class_histogram`, `GC.heap_info`, heap dump + analyzer, heap used after GC |
| **C — Real/operational workload** | Do throughput, p95/p99, GC, RSS, CPU, and startup improve? | Unified GC logs, JFR, JMH for microbenchmarks, load tests, OS/container metrics |

Layer A confirms the mechanism; layer B shows **which components** save memory; layer C informs **production rollout** decisions. Never take one JOL object result and claim the whole heap shrinks by that exact percentage.

### 4.2. Control Groups by JDK Version

| Environment | Baseline **COH Off** | Treatment **COH On** |
| --- | --- | --- |
| **JDK 24** (reproduction only) | No extra flag | `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` |
| **JDK 25 or 26** | Default, or `-XX:-UseCompactObjectHeaders` | `-XX:+UseCompactObjectHeaders` |
| **JDK 27** (recommended for current behavior) | `-XX:-UseCompactObjectHeaders` | **Default**, or `-XX:+UseCompactObjectHeaders` |

These are **separate runs on the same JDK**. Do not compare JDK 24 default against JDK 27 default and credit headers for the entire difference: across releases, G1, compilers, CDS, and many other JVM subsystems change too.

In late 2026, **JDK 25 LTS or JDK 27 (still actively maintained)** is preferable to non-LTS JDK 24. If research targets JDK 25 production, run A/B **on JDK 25**; if evaluating an upgrade to 27, run **both arms of the JDK 27 A/B pair** before comparing across versions.

### 4.3. Holding Confounding Variables Constant

- **Same JDK vendor/build binary and CPU/OS**; do not compare across x86_64/arm64 containers or nodes with differing RAM/CPU quotas.
- **Same `-Xms`/`-Xmx`, GC, alignment, compressed oops, and container limits**. Do not shrink `-Xmx` in the COH-on run if testing pure layout impact.
- **Same classpath/module path, instrumentation agents, app version, dataset**, thread count, and request rate.
- **Same warm-up and measurement duration**; never treat a single startup run as throughput proof; record medians, p95/p99, and variance across multiple runs.
- **Same CDS/AOT policy** for footprint tests. Oracle JDK 24 did not bundle CDS archives for COH by default, whereas JDK 27 ships layout-matched archives; check logs so **CDS startup differences** are not mistaken for header changes.
- **Do not enable heavy profiling on only one branch.** If taking histograms/heap dumps, do so symmetrically and preferably in staging, as diagnostic commands can trigger major GCs.

```mermaid
flowchart TD
    A["Select exact JDK vendor/build and workload"] --> B["A: COH off"]
    A --> C["B: COH on"]
    B --> D["Measure JOL layout, histogram, live heap"]
    C --> D
    D --> E["Load test with warm-up and multiple runs"]
    E --> F["Measure GC, CPU, RSS, p95/p99, and class count"]
    F --> G{"Consistent benefit and no regression?"}
    G -- "Yes" --> H["Canary by host group, continue monitoring"]
    G -- "No" --> I["Investigate layout, GC, agents, or keep baseline"]
```

## 5. Runnable Example: Retaining One Million `Pair`s and Reading Histograms

A repeatable check is creating **N instances of one class**, retaining them, and using `jcmd` to inspect shallow bytes. The example below uses **only standard Java APIs** without relying on specific JVM flags.

Create `FootprintProbe.java`:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;

public class FootprintProbe {
    static final class Pair {
        final int x;
        final int y;

        Pair(int x) {
            this.x = x;
            this.y = x ^ 0x5a5a5a5a;
        }
    }

    // Strong root keeping all Pair[] and Pair instances alive until exit.
    static volatile Pair[] retained;

    public static void main(String[] args) throws Exception {
        int count = args.length == 0 ? 1_000_000 : Integer.parseInt(args[0]);
        if (count < 0) {
            throw new IllegalArgumentException("count must be >= 0");
        }

        Pair[] values = new Pair[count];
        for (int i = 0; i < values.length; i++) {
            values[i] = new Pair(i);
        }
        retained = values;

        System.out.println("PID = " + ProcessHandle.current().pid());
        System.out.println("Retained Pair instances = " + count);
        System.out.println("Press Enter to exit after running jcmd...");
        new BufferedReader(new InputStreamReader(System.in)).readLine();

        // Keep reference used after observation point to avoid dead-code elimination.
        System.out.println("Count = " + retained.length);
    }
}
```

Compile **once** on your chosen JDK:

```text
javac FootprintProbe.java
```

### 5.1. Running the Control Pair on JDK 27

In **terminal A**, run the legacy-layout baseline:

```text
java -Xms256m -Xmx256m -XX:-UseCompactObjectHeaders FootprintProbe 1000000
```

In **terminal B**, replace PID with the number printed by the program:

```text
jcmd <PID> VM.flags -all
jcmd <PID> GC.class_histogram
jcmd <PID> GC.heap_info
```

Save the histogram output in an OS-appropriate way, recording the `FootprintProbe$Pair` row's **`#instances` and `#bytes`**. Then press Enter to exit the baseline.

Repeat with **COH enabled** (JDK 27 default) under identical data volume:

```text
java -Xms256m -Xmx256m -XX:+UseCompactObjectHeaders FootprintProbe 1000000
```

Read the histogram and flags again. On **JDK 25/26**, use the same `-XX:-UseCompactObjectHeaders` / `-XX:+UseCompactObjectHeaders` pair. On **JDK 24**, the enabling run requires adding `-XX:+UnlockExperimentalVMOptions`.

**Expected benchmark—not yet an actual measurement:** With `Pair` holding two `int`s and 8-byte alignment as in the example, each instance may take **24 bytes** in legacy layout and **16 bytes** in compact layout. If `#instances` is 1,000,000, the **`Pair` class shallow bytes** difference can be around **8,000,000 bytes** (≈7.63 MiB). Meanwhile, `Pair[]` holding one million references, other JVM objects, GC, and alignment differences give **total heap** a different value from that figure.

### 5.2. Reading `GC.class_histogram` Output Properly

Two **hypothetical** example lines, not logs from a running machine:

```text
Baseline:  1000000  24000000  FootprintProbe$Pair
Compact:   1000000  16000000  FootprintProbe$Pair
```

Calculate:

```text
avgShallowBytes = classBytes / classInstanceCount

baselineAvg = 24 B/Pair
compactAvg  = 16 B/Pair
savedTotal  = 8,000,000 B for this Pair class
savedRatio  = (24 - 16) / 24 = 33.33% for Pair shallow bytes
```

**This 33.33% applies only to the shallow footprint of `Pair`**, not the percentage reduction of the **entire Java heap**, total process RSS, or per-request cost.

`GC.class_histogram` carries high overhead and typically gathers data after a GC depending on configuration; it can pause the application and alter the live set. **Do not run it continuously in production** merely to monitor footprint. For live services, prefer JFR/GC logs for long-term monitoring, reserving histograms/heap dumps for specific investigations after assessing impact.

Sources: [Oracle jcmd JDK 27 — `GC.class_histogram`, `GC.heap_info`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html), [Oracle Diagnostic Tools JDK 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html).

## 6. Inspecting Layouts with OpenJDK JOL and Distinguishing Size Types

[**Java Object Layout (JOL)**](https://openjdk.org/projects/code-tools/jol/) is an OpenJDK tool for analyzing object layouts, field offsets, alignment, and reference graphs. It is convenient for answering "why did one type save 0 B while another saved 8 B?".

The example below requires adding **`org.openjdk.jol:jol-core`** compatible with your JDK. **Do not treat the code below as dependency-free standard Java.**

```java
import org.openjdk.jol.info.ClassLayout;

public class LayoutProbe {
    static class OneInt {
        int value;
    }

    static class Pair {
        int first;
        int second;
    }

    public static void main(String[] args) {
        System.out.println(ClassLayout.parseInstance(new Object()).toPrintable());
        System.out.println(ClassLayout.parseInstance(new OneInt()).toPrintable());
        System.out.println(ClassLayout.parseInstance(new Pair()).toPrintable());
        System.out.println(ClassLayout.parseInstance(new int[3]).toPrintable());
    }
}
```

Use the **same JOL version**, running two JVMs with `UseCompactObjectHeaders` off/on. Compare:

- **Header fields and offsets**: separate mark + klass words vs. a single compact header.
- **Instance size**: whether an alignment boundary is crossed.
- **Internal/external padding**: why header reduction does not always shrink instances.
- **Class/array layout**: arrays include length; records, inheritance, and field packing can be harder to interpret than plain classes.

**Reliability warning:** JOL relies on internal mechanisms such as Unsafe/JVMTI/Serviceability Agent; older versions may misread new layouts, fail on some `record`s, or fall back to estimation models. When JOL warns it cannot query the VM layout, upgrade JOL or cross-check with `Instrumentation.getObjectSize` and histograms. Never treat output from an outdated tool as "ground truth".

### 6.1. Shallow Size, Retained Size, and Heap Used Are Not Synonyms

| Metric | What Does It Measure? | What Does It NOT Tell You Directly? |
| --- | --- | --- |
| **Shallow size** | Bytes of **one object itself** including header, fields, padding | Data inside objects it references |
| **Graph size** (e.g., JOL `GraphLayout`) | Total objects reachable from a root per tool traversal | Not identical to retained size in a GC dominator tree |
| **Retained size** (heap dump analyzer) | Memory becoming unreachable if an object/root is removed from the heap graph | Cannot simply be summed if retained sets overlap |
| **Live heap used** | Heap occupied by live objects at measurement / GC cycle | Total RSS or native memory |
| **Committed heap** | Memory committed by the VM for the Java heap | Current live object volume |
| **Process RSS** | Resident memory of the whole process: heap + VM native + stacks + code + ... | Object header overhead alone |

**Specifically:** Holding `-Xms = -Xmx` as in our example stabilizes test conditions, yet committed heap may stay flat even as COH lowers **live object bytes**. Thus, "`RSS` did not drop" **does not prove** compact headers are useless. To assess real RAM usage in production services, run a dedicated phase with production heap/container configs and watch RSS, GC, workload, and commit levels over sufficient duration.

### 6.2. What Do Heap Dumps and JFR Add?

- `jcmd <PID> GC.heap_dump filename=...` creates a heap dump to analyze object graphs, dominators, and retention paths. It is expensive, can trigger major GC, and contains **sensitive application data**; restrict access and delete when done.
- **JFR** captures allocation samples, GC, heap statistics, and CPU to see which classes **allocate heavily**, even when most objects die before a histogram snapshot. Choose the `profile` template when needed and measure overhead.
- **GC unified logging** measures pauses, frequency, pre/post-GC heap usage, and allocation pressure; use identical log configs for A/B runs.

Example for a test service:

```bash
java -Xms1g -Xmx1g \
  -XX:+UseCompactObjectHeaders \
  -Xlog:gc*:file=gc-compact.log:time,uptime,level,tags \
  -XX:StartFlightRecording=filename=compact.jfr,settings=profile,dumponexit=true \
  -jar service.jar
```

Run the control with `-XX:-UseCompactObjectHeaders` on the **exact same JDK**, using distinct log/JFR filenames. JFR/GC logging configurations for both sides must be **identical**. If running in containers, include `memory.current`/RSS/cgroup limits, latency, and throughput from monitoring systems.

Sources: [Oracle JDK 27 Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html), [Oracle JDK 27 Troubleshooting Memory Leaks](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshooting-memory-leaks.html).

## 7. What Columns Should a Measurement Report Include?

A reproducible report must record **both configuration details and results**, rather than just writing "compact is 15% better".

| Group | Minimum Columns | Reason |
| --- | --- | --- |
| **Identity** | JDK vendor/build/update, OS/arch, app commit, workload ID | Ensures identical binary and inputs |
| **VM** | `UseCompactObjectHeaders`, `ObjectAlignmentInBytes`, `UseCompressedOops`, GC, `Xms/Xmx` | Isolates layout/heap changes |
| **Data profile** | Object counts per class, array lengths, small/large object mix | Explains potential savings |
| **Footprint** | JOL instance bytes, histogram shallow bytes/class, live heap after GC | Separates per-instance vs. live-set effects |
| **Performance** | Throughput, CPU, GC count/pauses, p50/p95/p99 latency | Confirms no regressions |
| **System** | RSS/committed heap, cgroup memory, thread count, native memory | Avoids overlooking non-heap regions |
| **Stability** | Run count, median/variance, errors/OOMs, supporting logs | Avoids decisions from a single run |
| **Compatibility** | GC, CDS/AOT, JFR/profilers, JNI/agents, dynamic class loading | Assesses canary risk |

### 7.1. Calculating Percentages Without Misleading Readers

```text
savingBytes = baselineBytes - compactBytes
savingPercent = 100 * savingBytes / baselineBytes
```

Always state the **metric name** immediately alongside the calculation: e.g., "**live heap after GC dropped 12%**" or "**Pair shallow bytes dropped 33%**". Never write vaguely "memory dropped 33%" when the figure comes from one class alone. For latency, include **dispersion**, such as median across ≥5 independent runs and p95/p99 at fixed load.

### 7.2. Do Not Judge Rollout on Footprint Alone

A change can reduce live heap while increasing CPU in contended locking paths or altering CDS startup costs. Evaluate **simultaneously**:

- Post-GC heap reduction, GC frequency, and allocation pressure on object-heavy workloads.
- Throughput/CPU at fixed vCPU count, p95/p99 latency, and behavior near memory/cgroup limits.
- Startup time with proper CDS/AOT modes, cache archives, and application classes.
- Business correctness under high load and concurrent monitor/identity-hash usage.
- Stability of installed agents, profilers, JNI libraries, and runtime extensions.

For large data arrays, do not expect live heap savings comparable to workloads with millions of nodes: object profiles differ fundamentally.

## 8. Current Compatibility Limits Matrix

Compact headers **do not change Java language semantics or class-file major versions**. Ordinary Java code calling `equals`, `hashCode`, `System.identityHashCode`, `synchronized`, reflection, and serialization follows public contracts. Risks lie mainly in software **guessing/reading internal headers directly**, specialized VM configurations, or exceeding class limits.

| Scenario | Condition to Watch | Verification / Risk Mitigation |
| --- | --- | --- |
| **Extremely high loaded class count** | 22-bit compact klass encoding limits to roughly **4 million distinct loaded classes** | Measure loaded classes and classloader churn; stress-test extreme dynamic class generation |
| **Legacy `UseCompressedClassPointers`** | **Deprecated in JDK 25**, **obsolete in JDK 27**; VM ignores option and warns | Remove old flag from startup scripts; do not use it as a COH switch |
| **`UseCompressedOops`** | Compresses **object references**, not klass pointers; toggling changes footprint | Hold constant in A/B tests and verify heap/alignment |
| **Legacy stack locking / old lock configs** | COH uses lightweight locking/monitor table; legacy lock modes conflict and were removed in newer JDKs | Avoid legacy `LockingMode=1`; test locking/`wait`/identity hash under contention |
| **JNI/JVMTI/profilers/agents** | Public APIs have contracts, yet native code reading mark words or hardcoded offsets may fail | Use agent versions supporting target JDK; test startup, instrumentation, heap dumps, crash logs |
| **Unsafe and non-public object memory access** | Assumptions of 12/16-byte header/klass offsets break | Stop reading/writing headers via raw addresses; use public APIs or version-appropriate layout introspection |
| **Legacy JOL / heap inspection tools** | May misread compact layout or fall back to estimation | Upgrade JOL/profilers; cross-check histograms and JVM flags |
| **Garbage collector / VM architecture** | COH support depends on specific VM/JDK/GC; do not infer solely from flag presence | Test startup on production GC, confirm effective flag, run GC stress tests |
| **CDS/AOT archives** | Archives can depend on header layout and VM flags | Check archive logs; measure startup separately; never mismatch configs |
| **Object alignment / field packing** | Some instance types save 0 bytes despite smaller headers | Use JOL/histograms instead of assuming "4 B × N" |
| **Binary data / native memory** | Native structs and direct buffers do not shrink | Measure heap and native/RSS independently |
| **Non-HotSpot JVM vendors** | Compact layout and flags are HotSpot-specific | Consult vendor docs; do not treat HotSpot flags as Java SE APIs |

### 8.1. Is the ~4 Million Loaded Classes Limit a Real Concern?

Oracle's [GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html) warns that with compact headers enabled, **different loaded classes** are capped around **4 million**. Most services load far fewer; however, bytecode generators, plugin platforms, or multi-classloader engines creating endless classes can approach it.

Do not confuse "total classes loaded since startup" with **simultaneously live classes**. Monitor **currently loaded** class counts, class unloading rates, metaspace/loader churn, and class metadata errors. Applications generating dynamic classes aggressively need realistic stress tests and architectural plans rather than relying forever on disabling COH, since the opt-out flag is slated for removal.

### 8.2. Hash Codes and Monitors: Test Semantics, Do Not Treat Bit Layout as API

Compact headers still contain identity hash and locking metadata. Example adhering to Java APIs:

```java
final class Key {
    int value;
    Key(int value) { this.value = value; }
}

static int checkIdentityAndLock(Key key) {
    int before = System.identityHashCode(key);
    synchronized (key) {
        int during = System.identityHashCode(key);
        if (before != during) {
            throw new AssertionError("Identity hash changed");
        }
        key.value++;
    }
    return before;
}
```

This test verifies the **public contract** when identity hash is requested before/during locking. Do not inspect "bit 37.." or guess object addresses from `identityHashCode`; identity hash **is not a memory address**.

**JEP 491** in Java 24 prevents virtual threads from pinning as before when waiting on ordinary monitors; it is a **separate** improvement from compact headers. If a Java 21 → 27 lock/virtual-thread benchmark changes throughput, do not automatically credit COH for all gains.

### 8.3. CDS Archives Can Skew Startup Conclusions

Oracle's [Java 24 release notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) mention that **CDS archives for COH are not pre-packaged** in some Oracle JDK 24 builds, potentially requiring manual archive creation when using COH. That was context **for experimental JDK 24**, not general guidance for JDK 27.

Oracle's [JDK 27 release notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) describe CDS archives for compact layout (`classes_coh.jsa`, `classes_nocoops_coh.jsa`) alongside alternatives when disabled. Therefore, **do not repeat JDK 24 archive creation instructions as mandatory on JDK 27**. Inspect logs/startup tests on the real JVM to see which archive is active.

If isolating shallow object size alone, you can use `-Xshare:off` **on both arms** in small layout experiments. For **production startup**, restore exact deployment CDS/AOT configurations and run that as a separate measurement.

### 8.4. Bytecode and Storage Compatibility

This is a **JVM runtime heap layout**, not `.class` file encoding. Toggling COH on the **same JDK** requires no application API changes or automatic bytecode changes. However, when **upgrading JDKs**, binary compatibility and class-file targets still follow their own rules (e.g., Java 24 class file major 68 and Java 27 major 71).

Public Java serialization formats, database contents, and JSON should never embed a "12-byte object header" for transport across JVMs. If software or tests wrote raw internal object bytes to network/off-heap as if they were a stable format, replace that with an explicitly defined data format.

## 9. Diagnostic Workflow When a New JDK Alters Footprint or Latency Unexpectedly

```mermaid
flowchart TD
    A["JDK 27 deployed, footprint/latency changed"] --> B["Verify JVM flags, GC, heap, and workload"]
    B --> C{"Many small objects in live heap?"}
    C -- "No" --> D["Analyze arrays, direct/native memory, GC, and cgroup"]
    C -- "Yes" --> E["JOL + histogram: savings per class"]
    E --> F{"Same-JDK A/B toggling only UseCompactObjectHeaders"}
    F -- "Positive difference" --> G["Check p95/p99, CPU, GC, agents, startup"]
    F -- "Unclear benefit" --> H["Check alignment, object mix, compressed oops, profiling"]
    G --> I["Canary and monitor before rollout"]
    H --> J["Prioritize finding real bottleneck, avoid guesswork optimization"]
```

| Symptom | First Check | Distinction |
| --- | --- | --- |
| JDK 27 uses compact by default yet heap barely shrinks | Histogram class mix, field alignment, many large arrays | Many object types may save 0 B or headers do not dominate |
| RSS does not drop in tests with `-Xms=-Xmx` | Live heap after GC, committed heap, native memory | RSS/committed and live object size are different metrics |
| An object type shows unchanged shallow size | JOL layout, padding, alignment | Header shrunk but padding absorbed the savings |
| Slow startup on JDK 24 + COH | CDS availability/archives, JIT warmup | Likely due to missing/mismatched archive, not lost footprint gains |
| Agent/profiler crashes or reports odd offsets | Agent version, JVM crash logs, Unsafe/JVMTI dependencies | Not a Java syntax bug; check VM internal accesses |
| `UseCompressedClassPointers` ignored by JVM | JDK 27 made option obsolete | Remove flag from scripts and do not use it to control COH |
| `OutOfMemoryError`/class metadata issues during class generation | Loaded classes, metaspace, classloader lifecycle, COH limit | May hit klass encoding cap; inspect actual error messages |
| Throughput shifts alongside GC | GC flags, heap occupancy, GC logs, OS | May stem from GC defaults/changes across JDKs |
| App runs fine yet CPU increases | Same-JDK A/B, contention/hot paths/JIT | Lower footprint does not guarantee higher throughput |
| Measurements vary widely across two hosts | CPU arch, kernel, vendor/update, memory limits | Do not put mismatched environments into the same A/B table |

## 10. Acceptance Checklist Before Enabling or Keeping Default in Production

- [ ] Confirm **JEP 450 experimental JDK 24**, **JEP 519 opt-in JDK 25–26**, **JEP 534 default JDK 27**; do not mix up version flags.
- [ ] Record actual vendor/build/update, architecture, GC, `UseCompactObjectHeaders`, `UseCompressedOops`, `ObjectAlignmentInBytes`, and `Xms/Xmx`.
- [ ] On JDK 27, **stop configuring obsolete `UseCompressedClassPointers`**.
- [ ] Perform at least one **same-JDK A/B** run changing only `UseCompactObjectHeaders`, with warmup and repetitions.
- [ ] Use JOL (compatible version), histograms, and post-GC live heap to measure both instance layout and footprint of populous classes.
- [ ] Evaluate efficiency by **class mix and alignment**, without assuming 4 B per instance or 20% total heap savings.
- [ ] Compare throughput, CPU, allocation rate, GC count/pauses, p95/p99 latency, and RSS/cgroup memory under realistic load.
- [ ] Audit agents, profilers, JNI/JVMTI, Unsafe, custom serializers, and code reading VM internal offsets.
- [ ] Verify locking/`wait`/identity hashing, GC stress, and dynamic class loading per application profile.
- [ ] Assess the ~**4 million distinct loaded classes** limit if the service generates dynamic classes at unusual scale.
- [ ] Verify the CDS/AOT archive used by the actual JVM; avoid repeating Java 24 workarounds unneeded in Java 27.
- [ ] Avoid running `GC.class_histogram`/heap dumps routinely in production; verify overhead and handle sensitive data properly.
- [ ] Canary rollouts with clear rollback criteria; treat `-XX:-UseCompactObjectHeaders` on JDK 27 as a **temporary** switch given planned future removal.
- [ ] When migrating from Java 24 to a newer JDK, run full API, GC, security, and startup suites: multi-release shifts include far more than compact headers.
- [ ] Choose a **still-maintained** JDK for new applications in late 2026 rather than staying on non-LTS JDK 24.

## 11. Scenarios and Review Questions

**1. One million `Pair { int x; int y; }` objects shrink from 24 B to 16 B. Can we say total heap shrunk by 33%?** No. 33% is only the **shallow size reduction of `Pair`** under measured conditions; the heap also holds reference arrays and other object types.

**2. Why does `OneInt { int x; }` sometimes keep the same instance size even when header shrinks 12 → 8 B?** Because alignment padding absorbs the change: `12 + 4 = 16` and `8 + 4 = 12`, both rounding up under 8-byte alignment to 16 B.

**3. Are two tests comparing default JDK 24 vs. default JDK 27 enough to determine COH benefits?** No. You must toggle ON/OFF on the **same JDK build** first before analyzing cross-release differences.

**4. Why is `-XX:-UseCompressedClassPointers` no longer a compatibility option on Java 27?** Because 64-bit HotSpot in JDK 27 marked this flag **obsolete** and ignores it. Do not confuse it with `UseCompressedOops`.

**5. A JVM runs normally yet an older JOL version reports strange layouts; should you trust its output?** Not immediately. Upgrade JOL, check internal warnings, and compare with histograms/`Instrumentation.getObjectSize` on the same JVM.

**6. Can compact headers shrink a 1 GiB direct buffer down to 0.8 GiB?** Not via this mechanism. Native memory resides outside the Java heap; headers only affect Java heap wrapper objects and related heap objects.

**7. Can we keep `-XX:-UseCompactObjectHeaders` permanently to avoid updating an old agent?** Not advisable. JDK 27 states the opt-out flag will be deprecated/removed in the future; upgrade the agent and eliminate fixed-header assumptions.

**8. What happens to applications dynamically generating millions of classes?** Watch the ~**4 million loaded classes** limit of compact klass encoding; it is a specialized boundary to analyze, though most applications never reach it.

## 12. Official Sources and Still-Applicable Technical Documentation

1. [JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): initial design in **JDK 24**.
2. [JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): promoted to **product feature in JDK 25**.
3. [JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534): **default configuration as of JDK 27**.
4. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms the two Java 24 experimental flags.
5. [Oracle Java Command JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) and [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `UseCompactObjectHeaders` flags across releases.
6. [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): default enabled, opt-out removal plan, `UseCompressedClassPointers` obsolete, and CDS archives.
7. [Oracle JDK 27 GC Tuning — Other Considerations](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html): loaded class limit and footprint impact.
8. [OpenJDK Java Object Layout (JOL)](https://openjdk.org/projects/code-tools/jol/) and [repository guide](https://github.com/openjdk/jol/blob/master/README.md): layout analysis tool and caveats regarding newer JDK support.
9. [Oracle JDK 27 — jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `GC.class_histogram`, `GC.heap_info`, `GC.heap_dump`.
10. [Oracle JDK 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) and [Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshooting-memory-leaks.html): heap/JFR/GC measurements and production overhead.
11. [Inside Java — JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/): overview of JEP 534 and upgrade implications.

> **Guiding principle:**
> * The most important change is not memorizing 12 B vs. 8 B headers, but **measuring the same workload on the same JVM**, checking **alignment and live class mix**, and confirming **correctness, GC, startup, throughput, and tool compatibility**. On JDK 27, compact headers are **default**; disabling them should only serve as temporary investigation/rollback while preparing compatibility for future JDKs.
