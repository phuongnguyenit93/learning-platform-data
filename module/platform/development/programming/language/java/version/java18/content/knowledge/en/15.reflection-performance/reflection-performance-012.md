# Recording JDK Build, JVM Flags, Hardware, and Input Data for Reproducible Benchmarks

## 1. Why must reflection speed include an environment trail?

In module **JAVA_VERSION_JAVA18**, the **Reflection and Performance** chapter examines how to evaluate the cost of `Method.invoke`, standard Java calls, and `MethodHandle` on the **JDK actually in use**. A figure such as "reflection takes 8 ns/op" is insufficient without details about the JDK, JVM launch arguments, hardware, and input data.

Java 18 is the historical starting point of this module, not advice to benchmark solely on JDK 18. Re-run benchmarks on the modern JDK your project plans to deploy, as VM optimizations, reflection internals, JIT behavior, and GC continue evolving across releases. Never treat performance conclusions from obsolete implementations as truths for newer JDKs.

A **reproducible benchmark** does not mean every run yields the exact same nanosecond figure. It means others have complete **source code, configuration, data, environment specs, and procedure** to repeat the measurement, verify results within reasonable variance, and explain discrepancies.

In this lesson, we construct an experimental record (*benchmark manifest*) containing:

1. **Source and tooling identity:** commit, working tree status, JMH version, and build configuration.
2. **JDK identity:** vendor, full version, build/runtime/VM version, architecture, and selected runtime path.
3. **JVM flags:** actual startup arguments passed to benchmark forks, heap/GC/JIT choices, and verified effective flags.
4. **Hardware and OS:** CPU, core/thread counts, memory, OS, container/VM, resource limits, and machine load.
5. **Input data:** seed, length, distribution, invocation path, signature types, polymorphism, and correctness checks.
6. **Measurement methodology:** warmup, measurement, forks, threads, mode, units, statistics, and raw output files.

Examples use **JMH** (Java Microbenchmark Harness) to avoid biases common when timing short calls manually with `System.nanoTime()`. This document uses Java/JMH APIs valid on modern JDKs; illustrative placeholders are never presented as empirical measurements.

## 2. Variables that make benchmark results unstable

Observed reflection cost can vary for many reasons:

| Variable group | Examples | Potential impact |
| --- | --- | --- |
| JDK / VM | Vendor, build, HotSpot, patch updates | Different JIT optimizations, reflection call mechanics, runtime libraries |
| JVM launch | `-Xms`/`-Xmx`, `-XX` flags, `--add-opens`, `-D` | Heap, JIT, GC, reflection permissions, code paths and profiles |
| CPU | Model, architecture, SMT, clock frequency, caches | Execution time and run-to-run stability |
| OS / scheduler | Version, affinity, power plan, background tasks | Jitter, context switching, CPU migration |
| Container / VM | CPU quota, cpuset, memory limit | Throttling and resources visible to the JVM |
| Data | `null`/non-null, size, distribution, subtypes | Target logic cost, allocations, and branch prediction |
| Invocation style | Direct / `Method.invoke` / `invokeExact` | Argument adaptation, boxing, inlining, access checks |
| Measurement process | Warmup, forks, iterations, threads | JIT stabilization and statistical reliability |

If you change **two variables at once** and conclude "JDK B is faster than JDK A," you cannot isolate the cause. A controlled comparison holds non-target variables constant and documents variables that cannot be fully controlled.

### 2.1. Levels of reproducibility

- **Configuration reproducibility:** running the exact source commit, libraries, JDK build, options, data, and JMH command.
- **Measurement reproducibility:** matching benchmark mode, warmup/measurement counts, forks, threads, and comparable load conditions.
- **Conclusion reproducibility:** multiple independent runs show effects in the same direction, exceeding noise variance, with verified correctness.

A single run showing the lowest score cannot substitute for these three levels.

## 3. Recording JDK and JVM identity before measuring

Never write merely "Java 21" or "Java 25." At minimum distinguish the **JDK used to compile** from the **`java` executable actually running benchmark forks**.

### 3.1. Commands to gather baseline info

Run in the exact environment that will execute the benchmark:

```bash
java -version
javac -version
java -XshowSettings:properties -version
```

If the host has multiple JDKs, record the exact executable path JMH uses. For example, when specifying `-jvm` in JMH or via build/CI settings, that executable must match the intended JDK under test. `JAVA_HOME` is a configuration hint, not **proof** that `java` on `PATH` points to that JDK.

Properties to record include:

| Property | Meaning |
| --- | --- |
| `java.version` | Display version of the Java runtime |
| `java.runtime.version` | Full runtime version, typically including build metadata |
| `java.vendor` | Runtime vendor |
| `java.vm.name` | Virtual machine name |
| `java.vm.version` | VM version |
| `java.vm.vendor` | VM vendor |
| `os.name`, `os.version`, `os.arch` | OS and architecture seen by the JVM |
| `java.home` | Path to actual runtime; consider redacting internal host paths when publishing |

**Never use `Runtime.version().feature()` alone** as a complete JDK identifier: the feature number does not distinguish patch builds or vendors. When comparing JDKs in CI, save the full `java -version` output alongside the JMH version.

### 3.2. API to capture VM metadata inside the process

A helper that captures metadata inside a running JVM:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;
import java.time.Instant;
import java.util.List;

public final class VmSnapshot {
    public static void main(String[] args) {
        RuntimeMXBean vm = ManagementFactory.getRuntimeMXBean();

        System.out.println("timestamp.utc=" + Instant.now());
        System.out.println("java.version="
                + System.getProperty("java.version"));
        System.out.println("java.runtime.version="
                + System.getProperty("java.runtime.version"));
        System.out.println("java.vendor="
                + System.getProperty("java.vendor"));
        System.out.println("java.vm.name="
                + System.getProperty("java.vm.name"));
        System.out.println("java.vm.version="
                + System.getProperty("java.vm.version"));
        System.out.println("os.name="
                + System.getProperty("os.name"));
        System.out.println("os.version="
                + System.getProperty("os.version"));
        System.out.println("os.arch="
                + System.getProperty("os.arch"));
        System.out.println("available.processors="
                + Runtime.getRuntime().availableProcessors());

        List<String> vmArgs = vm.getInputArguments();
        for (int i = 0; i < vmArgs.size(); i++) {
            System.out.println("vm.inputArgument[" + i + "]=" + vmArgs.get(i));
        }
    }
}
```

Run the example:

```bash
javac -encoding UTF-8 VmSnapshot.java
java -Xms512m -Xmx512m VmSnapshot
```

`RuntimeMXBean.getInputArguments()` reports the VM input arguments observed by the runtime; it **does not represent** every effective flag or the entire application command line. Ergonomic defaults chosen by the VM may not appear in this list. Conversely, flags may arrive via JVM environment variables, wrapper scripts, or test harnesses; keep both the real launch command line and effective flags when they matter.

**Crucial for JMH:** running `VmSnapshot` standalone only proves the environment of the **snapshot process**, not necessarily every fork spawned by JMH. For benchmark auditing, record the JMH command/config and capture VM info inside the *actual fork* or preserve verifiable fork logs.

## 4. Recording JVM arguments and effective flags

### 4.1. Distinguishing requested flags from effective flags

Suppose you record `-Xmx1g`. That specifies maximum heap size, without revealing other VM behaviors. The same flag can behave differently as the collector, CPU count, container limits, or JDK build change.

Complementary sources of information:

- **Launch command:** shell scripts, build tasks, and the JMH command, including `-jvm`, `-jvmArgs`, and `-jvmArgsAppend` where used.
- **VM input arguments:** `ManagementFactory.getRuntimeMXBean().getInputArguments()` from the exact process.
- **Effective VM flags:** flags supported by the current JDK, their final values, and origin (`default`/`ergonomic`/`command line`) when printed by diagnostics.
- **Runtime properties:** `java.version`, `java.vm.version`, and relevant `-D` properties.

Example inspecting flags (run on the exact JDK being benchmarked):

```bash
java -XX:+PrintFlagsFinal -version
```

The output can be long. To inspect a JVM fork configured with `-Xms1g -Xmx1g`, pass the *same options* to the diagnostic command rather than reading flags from a bare `java -version`:

```bash
java -Xms1g -Xmx1g -XX:+PrintFlagsFinal -version
```

Even this remains a **separate diagnostic process**, so it does not by itself prove that JMH benchmark forks received identical options. JMH typically prints JVM details, JVM args, forks, and warmup/measurement settings in its log; preserve raw logs to cross-check against the manifest.

### 4.2. Flags worth recording when impactful

| Category | Data to store | Why |
| --- | --- | --- |
| Memory | `-Xms`, `-Xmx`, actual heap sizing | Allocation and GC |
| Collector | Chosen GC, related `-XX` flags | Pauses, throughput, allocation pressure |
| JIT | `-XX:-TieredCompilation` or compiler flags if explicitly set | Warmup and inlining |
| CPU | `-XX:ActiveProcessorCount` if used | VM ergonomics depend on active CPU count |
| Modules/access | `--add-opens`, `--add-exports`, `--add-modules` | Reflection/MethodHandle access paths |
| System | `-D` properties, locale/charset if workload-sensitive | Library and data behavior |
| Agents | `-javaagent`, profilers/coverage agents if attached | Instrumentation alters measured code |

Do not toggle optimization flags arbitrarily just to obtain flattering scores. In particular, **comparing two JDKs with two different sets of JVM flags** measures both JDK and config differences together, not the JDK alone. If a flag does not exist on one JDK, document it and design an alternative comparison rather than ignoring it.

### 4.3. Recording info without exposing sensitive data

Command lines and VM args sometimes contain tokens, passwords, internal URLs, or absolute paths. Before publishing benchmarks, **strip or redact secret values** while preserving configuration meaning (e.g. `-Dservice.token=<redacted>`). Never publish raw `-D` properties or corporate environment dumps without review.

For internal archives, restrict access to those who need to reproduce runs. When proving integrity, pair fingerprints/hashes of data or configs with secure storage rather than embedding sensitive payloads in reports.

## 5. Recording hardware, OS, containers, and host conditions

Even with identical source and flags, two machines with different CPUs or two runs under varying load can yield different distributions. "8-core machine" provides too little detail.

### 5.1. Minimum hardware details

| Property | What to record |
| --- | --- |
| CPU | Model name, vendor, architecture, microarchitecture generation if known |
| Cores / threads | Physical cores, logical processors, whether SMT/hyper-threading is enabled |
| Frequency | Rated base/max and relevant power-management state; never assume nominal GHz equals runtime clock during every trial |
| Memory | Available RAM, NUMA/topology if workload is sensitive |
| Environment | Bare metal vs. VM/cloud/container, vCPU/RAM limits and quotas |
| OS | Name, version/build, architecture, scheduler policy |
| Power | AC/battery, power plan, CPU governor, turbo, any observed throttling |
| Background load | Whether IDEs, CI jobs, browsers, antivirus, or other services compete for CPU/RAM |

You do not need specialized hardware probes for a learning benchmark. However, **explicitly distinguish what is known from what is unknown**, avoiding invented clock speeds or assuming one vCPU equals one physical core.

### 5.2. Linux: commands to inspect the environment

```bash
uname -a
lscpu
free -h
locale
```

If CPU affinity and governors are available:

```bash
taskset -pc <RUNNING_JVM_PID>
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
```

`cat` may report "No such file" inside VMs/containers or on CPU drivers that do not expose that interface. A missing file **does not** prove the CPU lacks power management; record "not accessible."

On Linux with cgroup v2, inspect if present:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/memory.max
```

These paths are absent on some cgroup layouts. `cpu.max` may show quota/period or `max`. In containers, record both enforced limits and `Runtime.availableProcessors()` observed by the JVM; they do not necessarily reflect total host physical CPUs.

### 5.3. Windows: commands to inspect the environment

In PowerShell:

```powershell
Get-CimInstance Win32_Processor |
    Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed

Get-CimInstance Win32_ComputerSystem |
    Select-Object Manufacturer, Model, TotalPhysicalMemory

Get-CimInstance Win32_OperatingSystem |
    Select-Object Caption, Version, BuildNumber

powercfg /getactivescheme
```

`MaxClockSpeed` and the active power plan name are configuration values, not instantaneous clock measurements during each trial. If numbers shift when switching to battery, under thermal throttling, or during heavy background tasks, note that and re-run under tighter control.

### 5.4. Controlling run conditions before each trial

- Use the same host for initial A/B comparisons whenever possible.
- Keep power plans and AC power consistent; avoid running A on a cool machine and B while thermally throttled.
- Do not run multiple CPU-bound benchmarks simultaneously on the same host where they contend for resources.
- Record benchmark thread counts and affinity/CPU quotas if set, and avoid confusing `availableProcessors()` with physical cores.
- When comparing across machines, present results **per machine configuration**; never pool nanoseconds/op from two different CPUs into one number.

Do not blindly disable turbo boost, SMT, or GC solely to "clean up numbers": doing so alters the environment relative to production. If studying those toggles, treat each toggle state as **a separate experimental configuration** and record it separately.

## 6. Input data: the most commonly overlooked part of reflection benchmarks

Invocation speed depends on both **the target method** and **the input data**. Measuring `Method.invoke` with a constant `String` while measuring `MethodHandle` with a varying data stream is no longer a fair comparison.

### 6.1. Dataset contract

An input profile should capture:

| Field | Example | Purpose |
| --- | --- | --- |
| Data kind | `ascii`, `vietnamese` | Distinguishes different Unicode handling paths |
| Size | `16` / `256` UTF-16 code units | Avoids comparing mismatched input lengths |
| Sample count | `1024` | Defines the working set |
| Seed | `123456789` | Enables regenerating the exact dataset |
| Generator | Name/version of data-generation code | A seed alone does not specify the algorithm |
| Frequency | Uniform or skewed distribution | Affects caches and branch prediction |
| Receiver types | Monomorphic vs. polymorphic | Affects JIT dispatch and inlining |
| Method signature | `String prefix(String)` | Boxing, varargs, and overloads change costs |
| Special values | `null`, empty strings, non-ASCII | Controls edge cases |
| Fingerprint | SHA-256 of canonicalized dataset bytes | Detects input drift relative to the manifest |

Never measure a single `"hello"` sample and generalize to 10 KB `String`s, `null`s, primitive parameters, or exception-throwing methods. When data spans distinct cases, use `@Param` to run them as **separate result groups**.

### 6.2. Ensuring setup is excluded from measurements

Operations such as:

- `Class.getMethod(...)`,
- creating `MethodHandle`s,
- calling `setAccessible/trySetAccessible` where permitted,
- generating random input arrays,
- reading fixture files and computing checksums,

belong in `@Setup(Level.Trial)` **when the goal is measuring already-resolved invocation cost**. Conversely, if production resolves methods per request, build a separate benchmark measuring **lookup + invoke** and label it clearly.

Never include "per-call lookup" in the reflection benchmark while pre-caching the competing MethodHandle; that compares two different pipelines rather than two invocation mechanisms.

### 6.3. A seed alone is not enough: include a fingerprint

A fixed-seed PRNG reproduces data only with the exact same generator. Changing the generator implementation, algorithm, character table, or normalization step produces a different dataset from the same seed.

Example computing a SHA-256 fingerprint for a `String[]` dataset:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

static String fingerprint(String[] inputs) throws Exception {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    for (String item : inputs) {
        byte[] bytes = item.getBytes(StandardCharsets.UTF_8);
        digest.update(ByteBuffer.allocate(Integer.BYTES)
                .putInt(bytes.length).array());
        digest.update(bytes);
    }
    return HexFormat.of().formatHex(digest.digest());
}
```

Prefixing **each element's byte length** before its payload prevents different datasets from colliding merely by concatenation boundaries, e.g. `["ab", "c"]` vs. `["a", "bc"]`. Record the fingerprint in the manifest using the exact same serialization and element order. For sensitive data, store the hash and distribution summary rather than publishing raw records.

## 7. Using JMH to measure reflection and `MethodHandle` under one workflow

[JMH](https://openjdk.org/projects/code-tools/jmh/) is dedicated to Java microbenchmarking. Annotations specify warmup, measurement, forks, mode, and parameters. JMH **does not automatically validate an experiment** if benchmark paths lack equivalence or data is unrepresentative.

### 7.1. All three paths must perform identical behavior

For example, compare:

1. `direct` — standard Java call.
2. `reflection` — `Method.invoke` with a `Method` resolved in setup.
3. `methodHandle` — `MethodHandle.invokeExact` with a handle resolved in setup.

All three call `Target.prefix(String)` and return `String`; never have one branch return a primitive while another returns `Object`, since boxing/unboxing introduces bias. The target method is small enough to expose invocation differences while still open to differing JIT inlining/optimizations; thus **measurements describe this benchmark configuration**, not a universal overhead constant for all reflection.

### 7.2. Parameterized and fixed-seed JMH example

Place this illustrative class in the **sources of a JMH project configured with JMH dependencies and its annotation processor**; it will not compile with plain JDK alone due to `org.openjdk.jmh.*` imports.

```java
package bench;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Method;
import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Fork(3)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
public class ReflectionCallBenchmark {
    @Param({"ascii", "vietnamese"})
    public String dataset;

    @Param({"16", "256"})
    public int length;

    @Param({"123456789"})
    public long seed;

    public static final class Target {
        public String prefix(String value) {
            return value.substring(0, 1);
        }
    }

    private Target target;
    private Method method;
    private MethodHandle handle;
    private String[] samples;
    private int cursor;

    @Setup(Level.Trial)
    public void setup() throws Throwable {
        target = new Target();
        method = Target.class.getMethod("prefix", String.class);
        handle = MethodHandles.lookup().findVirtual(
                Target.class, "prefix",
                MethodType.methodType(String.class, String.class));

        SplittableRandom random = new SplittableRandom(seed);
        samples = new String[1024];
        char[] vietnamese = {'ă', 'â', 'đ', 'ê', 'ộ', 'ú'};

        for (int i = 0; i < samples.length; i++) {
            StringBuilder text = new StringBuilder(length);
            for (int j = 0; j < length; j++) {
                if ("ascii".equals(dataset)) {
                    text.append((char) ('a' + random.nextInt(26)));
                } else if ("vietnamese".equals(dataset)) {
                    text.append(vietnamese[random.nextInt(vietnamese.length)]);
                } else {
                    throw new IllegalArgumentException(dataset);
                }
            }
            samples[i] = text.toString();
        }

        // Verify correctness before benchmark measurements begin.
        String input = samples[0];
        String expected = target.prefix(input);
        String reflective = (String) method.invoke(target, input);
        String viaHandle = (String) handle.invokeExact(target, input);
        if (!expected.equals(reflective) || !expected.equals(viaHandle)) {
            throw new AssertionError("Three call paths are not equivalent");
        }
    }

    private String nextInput() {
        return samples[(cursor++) & (samples.length - 1)];
    }

    @Benchmark
    public String direct() {
        return target.prefix(nextInput());
    }

    @Benchmark
    public String reflection() throws Exception {
        return (String) method.invoke(target, nextInput());
    }

    @Benchmark
    public String methodHandle() throws Throwable {
        return (String) handle.invokeExact(target, nextInput());
    }
}
```

**Design explanation:**

- `@State(Scope.Thread)` isolates state and the input cursor per thread, avoiding accidental lock contention.
- `@Param` generates separate combinations of dataset and length, avoiding mixing ASCII and Vietnamese results into a single average.
- `seed` is declared as a benchmark parameter so it appears in result metadata; data generation in `@Setup` lies outside the measured region.
- All three benchmarks pull inputs from the same `nextInput()` and run identical receiver/method logic.
- `@Benchmark` return values are consumed by the JMH harness to curb unused-result elimination; no `System.out.println` is needed inside the loop.
- The handle has signature `(Target, String)String`, so `invokeExact` must match receiver, argument, and return types at the call site.
- `Target.prefix` reads only the first `char` and does not handle emojis/surrogates; the datasets are constrained to ASCII and BMP Vietnamese characters so every sample is non-empty with a valid initial `char`.

This measures **already-resolved invocation path cost** together with `prefix` logic. Never use it to claim "`MethodHandle` is always faster than reflection" or "direct is always N times cheaper" across all JDKs and call sites; examine empirical distributions and test hypotheses carefully.

### 7.3. Limitations to state when publishing results

Even with equivalent setup, the JIT may inline `direct` differently from `reflection` or `methodHandle`; that is part of real behavior under the specific workload. `String.substring` may allocate or optimize; if target work dominates call cost, call-path differences will be obscured.

Beyond cached-invocation latency, an application may need separate benchmarks for:

- Repeated lookups (`getMethod`, `findVirtual`) vs. cached lookups.
- Polymorphic receivers and dispatching across multiple methods.
- Primitive parameters/returns causing boxing/unboxing in reflection.
- Realistic payload sizes and heavier target logic.
- Access/module settings matching deployment.
- Exception paths when target methods throw or arguments fail validation.

Never compare a `ns/op` score from a "lookup + invoke" benchmark directly against a "resolved invoke" score and call the difference pure reflection overhead.

## 8. Running JMH and saving raw outputs

### 8.1. Preparing the benchmark artifact

JMH requires `jmh-core` and the `jmh-generator-annprocess` annotation processor, or a project created from the JMH archetype/Gradle plugin with equivalent settings. Pin the **tested JMH version** in your build file, record it in the manifest, and ensure annotation-processor-generated code is packaged in the benchmark artifact.

The section 7 example must live inside **a working JMH project**—not compiled with plain `javac ReflectionCallBenchmark.java` expecting JMH annotations on the JDK classpath. Record the source commit and build command used to produce the benchmark JAR.

Example assuming the project builds `target/benchmarks.jar`:

```bash
java -jar target/benchmarks.jar ".*ReflectionCallBenchmark.*" \
    -f 3 -t 1 -wi 5 -w 1s -i 8 -r 1s \
    -rf json -rff results-reflection.json
```

In Windows PowerShell, enter the command on one line without Bash `\` line continuations:

```powershell
java -jar target/benchmarks.jar ".*ReflectionCallBenchmark.*" -f 3 -t 1 -wi 5 -w 1s -i 8 -r 1s -rf json -rff results-reflection.json
```

Key JMH flags:

| Flag | Meaning |
| --- | --- |
| `-f 3` | Three JVM **forks** per benchmark case |
| `-t 1` | One JMH worker thread; keeps workload single-threaded |
| `-wi 5`, `-w 1s` | Five warmup iterations, roughly one second each |
| `-i 8`, `-r 1s` | Eight measurement iterations, roughly one second each |
| `-rf json` | Emit JSON result format |
| `-rff results-reflection.json` | Output result file path |
| `-jvm <path-to-java>` | Use a specific Java executable for benchmark forks (when needed) |

`@Fork`, `@Warmup`, and `@Measurement` in source code also define defaults; when CLI flags are supplied, record actual settings from the **executed command log** and JMH report. Never infer settings from source annotations when CLI flags override them.

When comparing two JDKs, run the exact same artifact and JMH options using `-jvm` pointing to each Java executable; save two separate JSON files without overwriting prior runs. If a target JDK cannot run the bytecode or dependencies in that JAR, build a fixed compatible artifact—never silently change benchmark code between runs.

### 8.2. Fork JVM arguments must be recorded explicitly

If you want a fixed heap across every JMH fork, one explicit way is via annotation:

```java
@Fork(value = 3, jvmArgsAppend = {"-Xms1g", "-Xmx1g"})
```

This is a **variant** replacing `@Fork(3)` in the example, not an extra annotation stacked on the same class. Equivalent JMH CLI flags work as well if supported. What matters is recording the exact arguments passed to the forked JVMs.

Never confuse `-Xms1g -Xmx1g` on the **parent** launcher shell with the heap of each **child** JVM forked by JMH. Verify fork VM args in JMH logs. When flags differ between two JDKs, separate "JDK + flags" comparisons from "JDK-only" comparisons.

### 8.3. Never measure by wall-clocking the entire JMH command

Elapsed time from starting the command until exit includes VM startup, benchmark compilation, warmup, forking, measurement, and report writing. It is **not** the latency of a reflection call.

Read `Mode.AverageTime` and `ns/op` for each case in JMH output. When workloads are grouped by `@Param`, each `dataset`/`length`/`seed` combination must have its own metrics.

### 8.4. Collecting allocation/GC data when needed

JMH includes the `gc` profiler to observe GC and allocation metrics on supported platforms:

```bash
java -jar target/benchmarks.jar ".*ReflectionCallBenchmark.*" \
    -f 3 -t 1 -wi 5 -w 1s -i 8 -r 1s \
    -prof gc -rf json -rff results-reflection-gc.json
```

If profiler instrumentation perturbs timings, save profiler runs as **a separate run**; never mix them with baseline non-profiler runs. Only compare allocation or GC metrics when the profiler is supported on the target JDK/OS and read units carefully.

## 9. Minimum manifest for a reproducible experiment

A JMH report file records scores and some VM metadata, yet **does not replace** documenting source revisions, hardware, power policies, container quotas, and input fingerprints. Save a companion manifest in your project's benchmark-results directory.

Example YAML **template for filling in real measurements** (not executed results):

```yaml
schema: reflection-benchmark-record-v1

experiment:
  id: "run-001"
  timestampUtc: "<ISO-8601 UTC>"
  purpose: "Direct vs Method.invoke vs MethodHandle.invokeExact"
  notes: "<background load, machine conditions, hypotheses>"

source:
  repositoryRevision: "<git commit SHA>"
  workingTreeClean: "<true | false>"
  benchmarkClass: "bench.ReflectionCallBenchmark"
  jmhVersion: "<version pinned in build>"
  buildCommand: "<actual build command>"
  artifactSha256: "<checksum of benchmark JAR>"

jdk:
  javaExecutable: "<Java path used by JMH fork>"
  javaVersion: "<java.version>"
  runtimeVersion: "<java.runtime.version>"
  vendor: "<java.vendor>"
  vmName: "<java.vm.name>"
  vmVersion: "<java.vm.version>"

jvm:
  forkJvmArguments: ["<actual JVM args>"]
  effectiveGc: "<selected GC>"
  effectiveHeapMinBytes: "<actual value>"
  effectiveHeapMaxBytes: "<actual value>"
  otherRelevantFlags: ["<flag=value>"]

system:
  osName: "<name>"
  osVersion: "<version/build>"
  osArch: "<arch>"
  cpuModel: "<model>"
  physicalCores: "<core count or unknown>"
  logicalProcessors: "<logical CPU count>"
  availableProcessorsInJvm: "<Runtime.availableProcessors() value>"
  ramBytes: "<RAM>"
  containerOrVm: "<none | limit details>"
  cpuAffinity: "<CPU set or default>"
  powerPlanOrGovernor: "<value or unknown>"
  backgroundLoad: "<description>"

dataset:
  generatorRevision: "<commit containing generator code>"
  seed: 123456789
  alphabet: ["ascii", "vietnamese"]
  lengthsUtf16: [16, 256]
  samplesPerCase: 1024
  datasetSha256: "<hash per serialization spec>"
  receiverDistribution: "monomorphic Target"
  invocationSignature: "String prefix(String)"

measurement:
  mode: "AverageTime"
  unit: "ns/op"
  forks: 3
  threads: 1
  warmupIterations: 5
  warmupTime: "1s"
  measurementIterations: 8
  measurementTime: "1s"
  resultFile: "results-reflection.json"
```

All `<...>` strings are **placeholders**, never measurements or invented values. In real reports, populate values observed from the JVM and host. If a field was not collected, write `unknown` or `not recorded` rather than guessing from a hostname.

### 9.1. Which artifacts should one run produce?

| Artifact | Purpose |
| --- | --- |
| `manifest.yaml` (or JSON) | Identifies code, runtime, hardware, data, and run conditions |
| `results-reflection.json` | JMH scores, units, error/detail metrics per JMH version |
| JMH console log | JVM args, JMH options, fork progress, warnings |
| `java -version` output | Identifies executable, vendor, and build |
| Effective flags output | Verifies GC/heap/JIT when needed |
| Input fingerprint | Detects dataset drift relative to baseline |
| Commit/tag or source archive | Allows rebuilding the exact benchmark |

In artifact storage, group files by `experiment.id` or timestamp—for instance, one directory per run. Never keep only chart screenshots while discarding raw logs/JSON; when investigating outliers or changing statistical summaries, raw data is far more valuable than images.

### 9.2. Tracing which JDK was actually measured

A common mistake is saving `java -version` from the parent terminal while JMH spawns forks using a different Java executable. Record all of:

- `java -version` from the shell/build environment.
- `-jvm` or Java executable path selected by JMH.
- `java.version`, `java.vm.version`, and VM arguments inside the benchmark fork (from logs/harness or fork-bound snapshots).
- Hash of the benchmark artifact used in the run.

On CI runners, also record the container image ID/digest or VM template. Writing merely "Ubuntu latest" or "JDK latest" is insufficient to reproduce runs once tags update.

## 10. Reading numbers and comparing two JDK builds

### 10.1. Never compare across mismatched cases

Suppose JMH outputs scores for four dataset cases:

| Benchmark | Dataset | Length | Unit |
| --- | --- | --- | --- |
| `direct` | `ascii` | 16 | `ns/op` |
| `reflection` | `ascii` | 16 | `ns/op` |
| `methodHandle` | `ascii` | 16 | `ns/op` |
| `reflection` | `vietnamese` | 256 | `ns/op` |

Compare `direct`, `reflection`, and `methodHandle` **only within the same combination** of `dataset/length/seed/JDK/flags/hardware/threads`. The `reflection` row at `vietnamese/256` is not a valid counterpart for `direct` at `ascii/16`.

### 10.2. Differences, ratios, and uncertainty

If mean scores for run A and run B on the same case are `a` ns/op and `b` ns/op, you can describe:

- **Absolute difference:** `b - a` ns/op.
- **Ratio:** `b / a`, provided `a > 0`.
- **Percent change:** `100 × (b - a) / a` %.

These calculations are descriptive; they **do not by themselves prove** a reliable difference. Inspect spread across iterations/forks, JMH error intervals, outliers, and independent repeats. Never declare a winner merely because two rounded numbers differ or confidence intervals are misread.

### 10.3. Checking fork and warmup stability

- If warmup iterations still trend up or down sharply at the end, warmup may be insufficient.
- If forks diverge widely, inspect GC, code cache/JIT, CPU frequency, affinity, background load, or data.
- If sample sizes are tiny and the target method is trivial, harness/input-selection overhead can dominate.
- If scores shift substantially when enabling a profiler or logging, instrumentation is altering the measured workload.
- If a benchmark ran only one fork, do not claim stability across independent JVM startups.

Use longer warmup when a real workload has slow JIT stabilization, and **document** the updated config. Never adjust warmup after seeing results just to publish the best-looking run.

### 10.4. Comparing JDK 18 and modern JDKs

Java 18 introduced [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416), changing core reflection's underlying implementation. Thus measurements of `Method.invoke`, `MethodHandle`, and direct calls across JDKs can reflect how the runtime implements reflection and optimizes call sites. This is why you must benchmark **the target deployment JDK**, rather than extrapolating a single JDK 18 figure.

Even on the same JDK, a `Method` stored in a `static final` field can optimize differently from a `Method` in a regular field or looked up every time. If production uses a different cache/call-site shape than the JMH example, add a benchmark matching that exact shape before deciding.

To evaluate differences between two JDKs:

1. Pin commit, dataset fingerprint, JMH version, and compatible build artifact.
2. Run forks with `-jvm` pointing to JDK A; save manifest/JSON A.
3. Run with JDK B on the same machine and equivalent settings; save manifest/JSON B.
4. Inspect effective flags (GC, heap, tiered compilation) and document unavoidable default differences.
5. Repeat across multiple rounds; to reduce time-drift bias, interleave A/B runs under matching host conditions rather than always running all A before all B.
6. Compare each case at matching seed/length/dataset and report uncertainty; never claim all reflection workloads improved from a single microbenchmark.

If the goal is comparing each JDK's **default configuration**, keep default flags and label the comparison "JDKs with their own defaults." If the goal is isolating runtime/JIT effects, align equivalent flags supported by both JDKs and note anything that cannot be aligned. These are two distinct questions and must not be conflated.

## 11. Flawed benchmark practices that yield false conclusions

### 11.1. Timing once manually with `System.nanoTime`

The snippet below is not a reliable microbenchmark:

```java
long start = System.nanoTime();
method.invoke(target, input);
long elapsed = System.nanoTime() - start;
```

It captures clock overhead, lacks warmup, and has no statistics. A single call is heavily skewed by JIT, GC, and OS scheduling. `System.nanoTime()` is great for application-level timing where appropriate, yet cannot replace JMH when comparing nanosecond-scale differences across invocation paths.

### 11.2. Changing dataset or target logic between branches

Measuring reflection on Unicode inputs and direct calls on ASCII strings lacks experimental control. Measuring a target returning `int` against a target returning `String` adds boxing asymmetry. With `MethodHandle`, `invoke` and `invokeExact` have different type-conversion contracts; state the exact API measured rather than writing merely "MethodHandle."

### 11.3. Dead-code elimination and constant folding

If results go unused, the compiler/JIT can optimize away the computation. Conversely, constant inputs let the compiler precompute answers. JMH consumes return values or `Blackhole` inputs; adding a seeded dynamic dataset reduces the chance of measuring an unrealistic collapsed path.

JIT inlining is part of real Java performance; never disable the JIT by default in the name of "fairness." Pick production-representative workloads and analyze optimization behavior.

### 11.4. Changing environment mid-comparison

Running one side on battery and the other on AC; one during antivirus scans and the other idle; one inside a CPU-throttled container and the other bare-metal—each invalidates comparisons. When conditions cannot be locked completely, record them and interpret deltas cautiously.

### 11.5. Cherry-picking the best result as representative

Picking the fork with the prettiest score hides system variance. Preserve all per-fork/per-iteration JMH data, state the aggregation used, and never discard outliers arbitrarily after seeing the direction you wanted.

## 12. Checklist so others can reproduce your runs

Before citing microbenchmark results in a performance decision, confirm:

- [ ] Recorded commit/tag, working tree status, JMH version, and benchmark artifact hash.
- [ ] Recorded the exact Java executable running **JMH forks**, including full vendor/runtime/VM version.
- [ ] Recorded launch command, fork JVM arguments, and verified key effective flags (heap, GC, compiler/module).
- [ ] Recorded OS build, architecture, CPU model, logical processor count, RAM, and VM/container/CPU quota details if applicable.
- [ ] Recorded power source, power plan/governor/affinity, and background load or control limits.
- [ ] Documented full input generator, seed, `@Param`, sample count, length, distribution, and fingerprint.
- [ ] Verified functional correctness across all three call paths before measurement.
- [ ] Recorded mode, unit, threads, forks, warmup, and measurement settings.
- [ ] Archived console log, JMH JSON result, and manifest under one run ID.
- [ ] Never mixed cases differing in dataset, target logic, JDK, CPU, or flags.
- [ ] Reported variance and limitations rather than a single average.
- [ ] Redacted sensitive data before sharing artifacts outside the team.

A simple rule: if someone receives a score table without knowing **which JDK, which JVM, which CPU, and which dataset** produced it, the results are not ready for reproduction or root-cause debate.

### 12.1. Run summary template for review

Include a concise summary paragraph in reports:

> Benchmark `ReflectionCallBenchmark` at commit `<commit>`, run with JMH `<version>` on `<JDK vendor/version/build>`, VM `<name/version>`, host `<CPU/OS>`; `3` forks, `1` thread, `5` warmup iterations, and `8` measurement iterations. Inputs generated from seed `123456789` across `ascii`/`vietnamese` cases, lengths `16`/`256`, with dataset fingerprint recorded in the manifest. Full JVM flags and `ns/op` results are archived in the run artifacts; comparisons apply strictly to that workload and those conditions.

Replace all placeholders with **real observed data**. This template gives reviewers minimal context; the manifest and JSON provide detailed evidence.

## 13. Practical exercises with verification criteria

### Exercise A — Identify two JDKs beyond major version

Pick two JDK builds authorized in your project. Run `java -version` and `javac -version`, recording full vendor/build and executable paths. Compare two environments sharing a major version with different patches/vendors if available; explain why writing "Java 21" is insufficient.

**Pass when:** you have enough information to select the exact runtime again and know which version is the compile toolchain vs. which runs benchmark forks.

### Exercise B — Verify VM arguments inside the fork

Run a JMH benchmark with default heap, then another run fixing `-Xms`/`-Xmx` for forks. Record commands, arguments, GC, and inspectable effective flags; do not change only the launcher shell's heap.

**Pass when:** you verify flags inside the actual measurement process and tie each configuration to its own manifest/result JSON.

### Exercise C — Vary dataset, keep method fixed

Run `ReflectionCallBenchmark` with `ascii`/`vietnamese` and `length=16`/`256`. Hold target method, forks, threads, and JDK constant. Regenerate inputs with the same seed and verify the fingerprint.

**Pass when:** case groups stay separated; you never use an `ascii/16` score as the baseline for `vietnamese/256`.

### Exercise D — Compare lookup vs. resolved invoke

Create a separate benchmark executing `Target.class.getMethod("prefix", String.class)` inside the timed region alongside another using `Method` cached from setup. Both must invoke the same target with identical inputs. Name them clearly as `lookupPlusInvoke` vs. `cachedInvoke`.

**Pass when:** you explain why measurements including lookup cannot be interpreted as isolated `Method.invoke` overhead.

### Exercise E — Inspect cross-fork variance

Run the same case multiple times, keeping raw JSON. Compare mean, cross-fork spread, and CPU/OS conditions. If unstable, document hypotheses (throttling, GC, warmup, scheduler) and re-run after controlling one variable at a time.

**Pass when:** you never report only the best fork and can articulate statistical uncertainty.

### Exercise F — Produce a complete reproducibility bundle

For one completed run, deliver:

- Source commit + build artifact fingerprint.
- JMH command and actual options used.
- JDK/VM version + JVM args/key effective flags.
- CPU/OS/limits and load conditions.
- Dataset generator, seed, parameters + hash.
- Logs and `results-reflection.json`.

Hand the bundle to someone else to rerun on a matching environment. If results differ, audit **configuration and distribution variables** before concluding one JDK or API is slower.

**Completion criteria:** you not only produce JMH scores for `Method.invoke`, `MethodHandle.invokeExact`, and direct calls, but also an auditable record detailing **who measured, on which runtime/VM, with which flags, on which hardware, with what data, and via what procedure**. This standard stays valuable on modern JDKs without depending on outdated speed claims.

### References

- [JMH — OpenJDK Code Tools](https://openjdk.org/projects/code-tools/jmh/): tool, annotations, and goals of Java microbenchmarking.
- [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): underlying core reflection change from Java 18 whose effects require empirical verification.
- [Java SE RuntimeMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/RuntimeMXBean.html): `getInputArguments()` and JVM metadata.
- [Java SE Runtime](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html): `availableProcessors()` and runtime info.
- [Java launcher — Java SE](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-X`, `-XX`, and startup options.
- [Java SE Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `Method.invoke` contract.
- [Java SE MethodHandle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact` and call-site typing.
- [Java SE MessageDigest](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/MessageDigest.html): SHA-256 for verifying data or artifact fingerprints.
