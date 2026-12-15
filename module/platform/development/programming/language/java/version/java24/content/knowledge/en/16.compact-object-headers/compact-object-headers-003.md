# Enabling `-XX:+UseCompactObjectHeaders` on Supported Configurations

## 1. What Are Compact Object Headers and Why Do They Matter?

Every Java object on the heap has an **object header** containing information the HotSpot JVM uses to manage the object, such as lock state, identity hash code, and class identification (*klass*). The header consumes space even when an object only has a few small fields.

**Compact Object Headers** — resulting from **Project Lilliput** — change how HotSpot represents that information to use a **64-bit (8-byte)** header on supported 64-bit configurations. Previously, the header typically took **12 bytes** when using compressed class pointers or **16 bytes** without compression. This difference can reduce heap usage when programs hold many small objects, improve CPU cache locality, and lower garbage collection pressure.

The topic of the **Compact Object Headers** chapter, in module **`JAVA_VERSION_JAVA24`**, is **enabling `-XX:+UseCompactObjectHeaders` properly on truly supported configurations**, verifying the flag took effect, and measuring the results. This is a HotSpot **object layout optimization**, not a language API, not a new garbage collector, and not a feature of Stream Gatherers, the Class-File API, AOT, or post-quantum cryptography.

> **Important limitation:** Shrinking the **header** from 12 to 8 bytes **does not mean every object shrinks by exactly 4 bytes**, nor does it mean total application heap shrinks by a fixed percentage. Actual object size also depends on fields, padding/alignment, reference size, object type (array vs. instance), JVM, GC, and JIT allocation optimizations.

### Official Status by JDK, Updated Through November 2026

| JDK | JEP/Status | Default on Supported HotSpot | How to Enable or Benchmark Against |
| --- | --- | --- | --- |
| **Java 24** | **JEP 450 – Experimental** | **Off** | `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` |
| **Java 25** | **JEP 519 – Product feature** | **Off** | `-XX:+UseCompactObjectHeaders`; **no** experimental unlock needed |
| **Java 26** | Continuing JEP 519 | **Off** | `-XX:+UseCompactObjectHeaders` |
| **Java 27** | **JEP 534 – Enabled by default** | **On** | Can temporarily disable with `-XX:-UseCompactObjectHeaders` for comparison; opt-out option planned for removal in a future release |

**Meaning for Java 24 learners:** Do not mechanically copy Java 24 commands to Java 27. JDK 24 is a non-LTS release past Oracle's normal update window; for new projects requiring long-term lifecycles, choose a supported JDK (such as Java 25 LTS), check the default status of **your target JVM**, and then decide whether specifying the flag is necessary.

## 2. Header Structure and the Impact of Alignment

In the common case on **64-bit HotSpot with 8-byte object alignment**:

```text
Traditional header (compressed class pointer):
┌──────────────────────────┬─────────────────┐
│ mark word: 8 bytes       │ klass: 4 bytes  │  = 12 bytes
└──────────────────────────┴─────────────────┘

Compact header:
┌────────────────────────────────────────────┐
│ mark + compressed klass info: 8 bytes      │  = 8 bytes
└────────────────────────────────────────────┘
```

This is a **conceptual diagram**, not a guide to reading/writing object header bits manually. HotSpot manages identity hashes, locks/monitors, and class information under the new design; Java code using `synchronized`, `Object.hashCode()`, or `System.identityHashCode()` preserves its public semantics without code changes to enable COH.

### Example of Two Objects with Identical Header Reduction Yet Different Actual Sizes

With 8-byte alignment, compressed references, and typical field layout:

| Definition | Estimated Size (12 B Header) | Size (8 B Header) | Why |
| --- | ---: | ---: | --- |
| `class Empty {}` | 16 B | 8 B | Very small object; drops a full alignment block |
| `record Pair(int left, int right) {}` | 24 B | 16 B | Two `int` fields need 8 B total |
| `class OneInt { int x; }` | 16 B | 16 B | Both 12+4 and 8+4 round up to 16 B |
| `byte[]` | Depends on length | Depends on length | Arrays also have a length field and padding; ordinary object formulas do not apply |

**These are estimates to illustrate the principle**, not a Java/JVMS contract. Field packing, reference representation, configured alignment (such as `-XX:ObjectAlignmentInBytes`), special class layouts, and different VM versions can yield different numbers. To verify per-type sizes, use a layout analysis tool compatible with your JDK (such as JOL) or a histogram/heap profiler rather than trusting estimation tables.

An idealized example: holding **1,000,000 independent `Pair` objects**, each shrinking from 24 B to 16 B, saves roughly **8,000,000 bytes** (approx. 7.6 MiB) for those objects alone. Actual heap results also involve arrays holding references, class metadata itself, other objects, and GC/JIT differences.

## 3. Preconditions to Check **Before** Enabling on Java 24

### 3.1. Right JVM, Right Architecture, Right Version

JEP 450 targets **64-bit HotSpot**, with primary deployment architectures **x86-64/AMD64 and AArch64**. On 32-bit systems, non-HotSpot VMs, or unsupported vendor builds, **do not assume** the flag exists or works. Use the exact **`java` binary** your application will run with, not just an IDE SDK check.

```bash
java -version
java -XshowSettings:properties -version
```

In the output, check:

- `java.version`: the target JDK branch, e.g., `24`.
- `java.vm.name` / lines like `OpenJDK 64-Bit Server VM` or `Java HotSpot(TM) 64-Bit Server VM`: identifies the VM; wording varies by vendor.
- `os.arch`: usually `amd64` or `aarch64`; this is only **one** indicator and does not replace running a startup test with the flag.
- `java.home`: where the JDK actually lives. Systems with multiple JDKs may pick up the wrong `java` on `PATH`.

**An actual startup test** is the final verdict: if the VM rejects the flag, do not force-enable it using an unsupported combination of flags.

### 3.2. Do Not Mix in Confounding Flags

During initial evaluation:

- Prefer the **default G1 GC** or specify `-XX:+UseG1GC` in **both configurations** to isolate compact header impact from collector changes.
- Keep `-Xms`, `-Xmx`, `-XX:ObjectAlignmentInBytes`, classpath, module path, architecture, container limits, and workload identical.
- **Do not arbitrarily toggle** `UseCompressedOops` or `UseCompressedClassPointers` just to inflate header differences. They govern pointer representations; notably, `UseCompressedClassPointers` is **obsolete as of JDK 27**. These flags are not prerequisites for enabling COH on JDK 24.
- Do not simultaneously toggle AOT cache, switch JITs, swap collectors, or alter measurement tools across runs and attribute all differences to COH.

**GC/JIT support depends on the build.** A set of flags working on HotSpot 24 + G1 does not mean **every** GC, compiler mode, CPU, or custom VM is supported. If ZGC/Shenandoah, custom runtime images, JVMCI/Graal JIT, or internal instrumentation are needed, test that exact configuration separately and inspect vendor release notes, startup output, and JFR/GC logs.

## 4. How to Enable Properly on **JDK 24**

**Both flags must be used together**, and the unlock flag should be placed **before** the COH flag:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -version
```

To run an existing `app.jar` application:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -Xms512m -Xmx512m \
     -jar app.jar
```

**PowerShell (single line)**:

```powershell
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -Xms512m -Xmx512m -jar app.jar
```

`-XX:+UnlockExperimentalVMOptions` allows the VM to accept options in the experimental group; `-XX:+UseCompactObjectHeaders` actually **requests** enabling compact headers. Passing only the unlock flag without the second flag **does not enable** COH.

### Fair Comparison Template Against Disabled Control (JDK 24)

```bash
# Baseline: JDK 24 default WITHOUT compact headers
java -Xms512m -Xmx512m -XX:+UseG1GC -jar app.jar

# Treatment: exact same JDK 24, G1, heap, and JAR
java -Xms512m -Xmx512m -XX:+UseG1GC \
     -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -jar app.jar
```

In the baseline, there is no need to pass `-XX:-UseCompactObjectHeaders` because on **JDK 24** it is **already off by default**, and the flag itself is experimental. Strengthen verification using `PrintFlagsFinal` in section 5.

**VM flags must appear before the main class name or `-jar`**: any option placed **after** `app.jar` typically becomes an application argument and is no longer interpreted by the JVM as a runtime option.

## 5. Verifying That the Flag Actually Took Effect

Seeing the application run does not prove compact headers are enabled. You can check the **effective value of the VM flag** at startup with `-XX:+PrintFlagsFinal`:

### Linux/macOS (JDK 24)

```bash
# Check baseline; expected output: UseCompactObjectHeaders = false
java -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders

# Check COH; expected output: UseCompactObjectHeaders = true
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -XX:+PrintFlagsFinal -version 2>&1 \
     | grep UseCompactObjectHeaders
```

### Windows PowerShell (JDK 24)

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 | Select-String UseCompactObjectHeaders
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -XX:+PrintFlagsFinal -version 2>&1 | Select-String UseCompactObjectHeaders
```

Actual output may include the flag kind `experimental` and origin `default` or `command line`; **do not depend on a rigid line format**. What must be confirmed is the corresponding `false`/`true` value and a JVM exit code of 0.

### Inspecting a Running JVM

If testing a real application and you have its PID under the appropriate account/permissions, you can run:

```bash
jcmd <PID> VM.flags -all
```

Locate `UseCompactObjectHeaders` in the list and inspect its **current** value. Replace `<PID>` with the exact Java process PID, obtained via `jcmd -l` or process management tools. `jcmd` ships with the JDK and requires the attach mechanism to be permitted. **Missing output due to blocked attach** does not prove the flag is off.

**COH is a VM startup layout option.** Do not try to toggle it dynamically mid-run via `jcmd`; to compare, start **two separate processes**.

## 6. Data Verification Example: Retaining One Million Small Objects

A repeatable test is keeping many **small objects** in an array, then using `jcmd GC.class_histogram` to observe total `bytes` for that specific class. HotSpot's histogram counts actual instance footprint (not just field sizes).

Create **`HeaderLayoutDemo.java`**:

```java
public class HeaderLayoutDemo {
    record Pair(int left, int right) {}

    // Keep live reference across measurement point so JIT/GC does not eliminate the dataset.
    private static volatile Pair[] retained;

    public static void main(String[] args) throws InterruptedException {
        int count = args.length == 0
                ? 1_000_000 : Integer.parseInt(args[0]);
        if (count < 1 || count > 3_000_000) {
            throw new IllegalArgumentException(
                    "count must be in [1, 3000000]");
        }

        Pair[] values = new Pair[count];
        long checksum = 0;
        for (int i = 0; i < count; i++) {
            Pair item = new Pair(i, ~i);
            values[i] = item;
            checksum += item.left();
        }
        retained = values;

        System.out.println("PID=" + ProcessHandle.current().pid());
        System.out.println("Java=" + Runtime.version());
        System.out.println("Items=" + retained.length);
        System.out.println("Checksum=" + checksum);
        System.out.println("Retaining objects to capture class histogram.");

        // Manual measurement window; adjustable for test environment.
        Thread.sleep(120_000);
        System.out.println("Retained=" + retained.length);
    }
}
```

Compile with **JDK 24**:

```bash
javac --release 24 HeaderLayoutDemo.java
```

Run baseline:

```bash
java -Xms512m -Xmx512m -XX:+UseG1GC \
     -Xshare:off HeaderLayoutDemo 1000000
```

In **another** terminal, while the program is still running and has printed `PID`:

```bash
jcmd <PID> GC.class_histogram
```

Record the `HeaderLayoutDemo$Pair` line: instance count and total bytes. After the baseline process exits, run the COH configuration:

```bash
java -Xms512m -Xmx512m -XX:+UseG1GC \
     -Xshare:off \
     -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     HeaderLayoutDemo 1000000
```

Use the **new PID** to run `jcmd <PID> GC.class_histogram` again. On PowerShell, write the `java ...` commands on **one line** (Bash uses `\` for line continuation; PowerShell does not use that syntax).

**Why add `-Xshare:off` in both processes?** Specifically for this *object footprint* measurement, it isolates header layout differences from pre-built or missing CDS archives in JDK 24. **`-Xshare:off` is not a general production recommendation** because it discards CDS/AOT startup benefits. Measuring startup/ready time requires a second scenario with CDS properly configured (section 8).

### Recording Table — Never Fabricate Numbers

| Condition | `HeaderLayoutDemo$Pair` Instances | Total Pair Bytes in Histogram | Bytes per Pair |
| --- | ---: | ---: | ---: |
| JDK 24, baseline, COH **off** | (measured) | (measured) | Total bytes / instances |
| JDK 24, COH **on** | (measured) | (measured) | Total bytes / instances |

**Grounded expectation:** For 1,000,000 `Pair(int,int)` instances, 8-byte alignment, and typical reference layout, you may observe roughly **24 B/Pair** at baseline and **16 B/Pair** with COH enabled. These figures are **directional examples**, not a guarantee: you must read the actual histogram and verify the VM flags of the run.

**Avoid misreading metrics:**

- `GC.class_histogram` can pause the JVM at a safepoint and trigger GC; **do not run arbitrarily in production** under latency-sensitive load.
- Total `Pair` bytes **exclude** the `Pair[]` array holding the references, class metadata, and the rest of the application.
- `-Xms = -Xmx` sets equal **committed/maximum heap sizes** across both processes, not equal **live object** occupancy. Looking only at `total committed heap` hides COH's impact; inspect **live set, histograms, or GC data**.
- Verify equal instance counts and checksums, since comparing total bytes across different element counts is meaningless.
- Machine resources and CPU speed can influence GC/CPU; **do not infer throughput** from a single size measurement.

## 7. Configurations, Flags, and Scenarios to Consider

| Case | What Can Happen | Safe Approach |
| --- | --- | --- |
| **HotSpot 24, 64-bit x64/AArch64, G1** | Can enable experimental COH if the build implements JEP 450 | Pass both flags, check `PrintFlagsFinal`, and run A/B measurements. |
| **32-bit JVM** | Outside JEP 450's target scope | Do not attempt to use the flag; select a supported 64-bit HotSpot build. |
| **Non-HotSpot JVM** | Flag names or VM layouts may differ | Consult vendor documentation rather than applying HotSpot flags. |
| **Uncommon JDK vendor, CPU, or GC** | Support may vary; VM might refuse startup or hit performance limits | Test startup and functionality with the production config; read vendor release notes/JDK bugs. |
| **COH enabled but no process RAM (RSS) drop** | Data has few small objects, padding, native memory, heap commit, or CDS dominates | Measure heap **live set**/histogram; separate native memory from RSS. |
| **Changing object alignment** | Padding may mask header savings | Keep alignment identical in A/B runs; calculate based on actual sizes. |
| **Apps using many arrays/off-heap buffers** | Headers are a small fraction compared to payload/off-heap | Prioritize profiling and select suitable workloads. |
| **High traffic with heavy `synchronized`** | Header structure changes while monitor semantics remain; performance may vary | Test contention, latency, and correctness; do not rewrite locking code just for COH. |
| **Native/JNI/Unsafe reading object layout** | Tools/software relying on internal VM layout may fail | Update tools; use standard APIs instead of hardcoded offsets/headers. |
| **CDS/AOT cache using different layout** | Startup gains may shrink or archives may be incompatible | Build archives matching layout/version; measure startup separately. |
| **Canary rollout** | May reduce live heap yet raise CPU or p99 latency on some workloads | Define clear rollback criteria and compare multiple metrics before expanding. |

### What You Do NOT Need to Do

- Do not rewrite `record`, `class`, or force `new` to use different APIs: **COH is a HotSpot runtime option**.
- Do not enable `--enable-preview`: **JEP 450 is an experimental JVM feature**, not a Java language preview.
- Do not pass `--add-modules`: it is not an incubator module.
- Do not use `-XX:-UseCompressedClassPointers` as a "required trick" to activate compact headers. **Especially in Java 27, that flag is obsolete.**
- Do not use `-XX:+UseCompactObjectHeaders` as a substitute for reducing wasteful allocations, choosing proper collections, or fixing memory leaks.

## 8. Important Interaction with CDS/AOT Archives on **JDK 24**

**CDS (Class Data Sharing)** stores shared class data to accelerate startup. On some **Oracle JDK 24** distributions, dedicated archives for compact headers, such as **`classes_coh.jsa`**, **are not pre-packaged**. That can make COH startup benchmarks look worse even when live heap decreases.

The Oracle JDK 24 release notes (JDK-8341553) provide instructions to generate a matching archive:

```bash
java -Xshare:dump \
     -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders
```

This command can **create/write `classes_coh.jsa` inside the JDK installation tree**, so **only use it on a test JDK you manage and have write permissions to**. Never run it casually against production JDKs, read-only container images, or shared JDK directories. If you lack permissions, do not try to overwrite system resources; consider a separate JDK image or measure heap only with `-Xshare:off` as in section 6.

Additional notes:

1. **CDS archives and AOT caches are not the same thing.** JDK 24's AOT class loading/linking optimizations have their own training/assembly workflow (JEP 483). If object layout changes, do not arbitrarily reuse caches generated under another configuration.
2. Testing **startup time with CDS on** and **heap footprint with CDS off** are **two separate experiments**. Do not compare `-Xshare:off` in one branch with `-Xshare:auto` in another and blame COH.
3. Java 25 distributes better COH-compatible archives out of the box (per release notes JDK-8350457). **Java 27 enables COH by default** and ships matching archives, so do not apply JDK 24's manual CDS generation workflow to every newer release.
4. When building a **custom `jlink` runtime image**, check whether an archive matching the active layout exists. Do not inspect only the JAR or image size; measure startup and check actual logs.

When you need to observe archive/CDS behavior in a dedicated run:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -Xlog:cds=info -version
```

This example is for **HotSpot 24** and only logs CDS info; log content and archive behavior depend on the build and available archives.

## 9. Measuring Impact on Real Applications

### 9.1. Identifying Workloads Worth Testing

COH is usually most worth testing on applications retaining **many small objects** such as DTOs, ASTs, tree/graph nodes, cache records, lightweight entities, or message wrappers. Benefits may be small when applications mainly hold **large primitive arrays**, long `byte[]` payloads, or native/direct buffers.

Record identical conditions across **both A/B processes**:

- Same JDK **build and vendor**, CPU/OS, container limits, and GC configuration.
- Same `-Xms/-Xmx`, alignment, heap sizing, concurrency level, and dataset.
- Same application artifact, traffic/request set, and warm-up sequence.
- Record checksums, error rates, successful request counts, and time to readiness.
- Measure live heap after GC, retained objects, CPU, p50/p95/p99, GC pauses, GC cycles, RSS, and native memory; avoid looking at a single number.

**Tooling suggestions:** `jcmd GC.class_histogram` in staging, JFR allocation profiling, GC logs (`-Xlog:gc*=info`), appropriate heap dumps/profilers, and JMH for microbenchmarks. `jcmd VM.native_memory` is only meaningful if NMT was enabled at startup and primarily tracks native memory, **not replacing** histograms for measuring Java object headers.

### 9.2. A/B Table for Recording Real Results

| Metric | JDK 24 COH Off | JDK 24 COH On | Interpretation |
| --- | --- | --- | --- |
| `UseCompactObjectHeaders` | `false` | `true` | Verify with `PrintFlagsFinal`; if wrong, halt evaluation. |
| Retained `Pair` count | (measured) | (measured) | Must be equal. |
| Bytes per `Pair` | (measured) | (measured) | Shows alignment/layout benefit. |
| Live heap (after GC) | (measured) | (measured) | Measures actual objects, not just reserved/committed heap. |
| GC pauses / GC count | (measured) | (measured) | May differ due to locality and heap pressure. |
| CPU / throughput | (measured) | (measured) | No guarantee of always improving. |
| p95 / p99 latency | (measured) | (measured) | Must not cause severe regressions. |
| Process RSS | (measured) | (measured) | Includes heap, native memory, metaspace, code cache, stacks... |

### 9.3. When Should It Be Enabled in Production?

- **Demonstrated** that the workload benefits without causing correctness, performance, or availability issues.
- **Supported JDK/VM** and the flag matches that exact version's status: experimental in 24; product opt-in in 25–26; default-on in 27.
- **Rollback plan exists**: on JDK 24 disable by removing the enabling flag and restarting; on JDK 25/26 remove the flag; on JDK 27 `-XX:-UseCompactObjectHeaders` can investigate regressions, knowing this fallback is planned for future removal.
- Release/test pipelines re-verify CDS/AOT archives, agents/native tooling, and memory profilers after changing JDKs.

**Long-term production deployment on JDK 24 solely to use experimental COH is not recommended.** A newer supported JDK where the feature is finalized is better suited for most systems.

## 10. Troubleshooting Common Errors

| Error or Symptom | Common Cause | Action |
| --- | --- | --- |
| `Unrecognized VM option 'UseCompactObjectHeaders'` | JVM does not support flag or running an older/non-HotSpot JDK | Check `java -version`, vendor, architecture, and flags supported in that build. |
| `VM option 'UseCompactObjectHeaders' is experimental...` | Using JDK 24 without unlocking experimental options | Place `-XX:+UnlockExperimentalVMOptions` **before** `-XX:+UseCompactObjectHeaders`. |
| `PrintFlagsFinal` shows `false` | Missing enabling flag, wrong JVM binary, or option ineffective | Verify command line, version, exit code, and startup logs; do not report COH as enabled. |
| Java 25/26 asked to add experimental unlock | Applying Java 24 instructions to a product release | Use only `-XX:+UseCompactObjectHeaders`; these JDKs have it off by default. |
| Java 27 reports `UseCompactObjectHeaders=true` with no flags | **Feature enabled by default since JEP 534** | Expected behavior; use `-XX:-UseCompactObjectHeaders` only when diagnosing regressions. |
| Changing flags leaves `Runtime.maxMemory()` or `-Xmx` identical | `-Xmx` is the heap cap, not the live object volume retained | Check live set/histogram and GC logs. |
| Live heap does not shrink as expected | Padding, large arrays, few small objects, or JIT scalar replacement/elision | Measure actual retained objects; analyze class histogram/heap dump. |
| Slower startup with COH on in JDK 24 | Missing matching CDS archive or changed environment | Check `-Xlog:cds`; measure heap and startup separately; consider creating archive on a dedicated test JDK. |
| Benchmark fluctuates wildly | GC, JIT, caching, CPU throttling, inconsistent workload | Warm up/repeat runs, isolate allocation cost, record p95/p99 and system metrics. |
| Plugin/agent/debugger displays wrong layout | Tool directly parses object headers with legacy assumptions | Upgrade tools to support the new VM; avoid relying on internal offsets. |
| Warning/error passing `UseCompressedClassPointers` on JDK 27 | Option is obsolete | Remove from launch scripts; do not use it to control COH. |

## 11. Self-Check Exercises

1. **Distinguishing flags:** On HotSpot **JDK 24**, is `-XX:+UseCompactObjectHeaders` enough? **No**; `-XX:+UnlockExperimentalVMOptions` must precede it.
2. **Three JDK versions:** On Java 25/26, must you pass a flag? **Yes, if you want COH**, without experimental unlock. On Java 27? **No**, because it is enabled by default.
3. **Padding:** Why can `OneInt(int x)` stay 16 bytes even though the header shrinks? **Due to alignment**: 8+4 bytes round up to 16 bytes.
4. **Real verification:** A JVM starts cleanly with some `-XX` flags. How do you know COH is truly on? Use **`-XX:+PrintFlagsFinal`** or `jcmd VM.flags -all` and verify **`UseCompactObjectHeaders=true`**.
5. **A/B fairness:** If GC/CPU changes when enabling COH, can you conclude the header alone caused it? **Not yet**: verify identical JDK, collector, heap, traffic, CDS, and workload, then repeat measurements.
6. **CDS:** Why might a JDK 24 test report worse startup even though `Pair` histogram bytes shrink? **A CDS archive matching compact layout may be missing**; check `-Xlog:cds`.
7. **Compatibility:** Why shouldn't `-XX:-UseCompressedClassPointers` be recommended across all JDKs? Because it is not a prerequisite for COH and is **obsolete in Java 27**.

## 12. Pre-Production Checklist

- [ ] Confirm supported **64-bit HotSpot**, CPU, and JDK vendor/build.
- [ ] Identify status: **Java 24 experimental / Java 25–26 product opt-in / Java 27 default-on**.
- [ ] Place JVM flags **before** `-jar` or main class; do not mistakenly pass `--enable-preview`.
- [ ] Verify `UseCompactObjectHeaders` via `PrintFlagsFinal` or `jcmd VM.flags -all`.
- [ ] Keep CPU, JDK, GC, alignment, heap limits, and workload identical in A/B runs.
- [ ] Measure **live objects/class histogram**; do not infer from `-Xmx` or RSS alone.
- [ ] Verify correctness of synchronization/hashing/agents, p95/p99, and GC.
- [ ] Check CDS/AOT archives matching layout and JDK; have a fallback/rollback plan.
- [ ] For JDK 24, treat this as evaluating an experimental feature; **do not deploy to production without thorough testing and vendor support**.

## Official and Still-Applicable References

1. [OpenJDK – JEP 450: Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): design and experimental status in Java 24.
2. [Oracle – JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): two-flag HotSpot instructions and note on `classes_coh.jsa` archive (JDK-8341553).
3. [Oracle – Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms header reduction from 96/128 bits to 64 bits on 64-bit configurations.
4. [Oracle – `java` Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): `UnlockExperimentalVMOptions`, `PrintFlagsFinal`, `-Xshare`, and HotSpot options.
5. [Oracle – `jcmd` Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html): `VM.flags -all` and `GC.class_histogram`.
6. [OpenJDK – JEP 519: Compact Object Headers](https://openjdk.org/jeps/519) and [Oracle – `java` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): product option enabled on demand, off by default in JDK 25.
7. [Oracle – `java` Command, JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): confirms JDK 26 still leaves compact headers off by default.
8. [OpenJDK – JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534), [Oracle – JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), and [Oracle – `java` Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): enabled by default, opt-out flag for comparison, and obsoletion of `UseCompressedClassPointers`.
