# Reading JVM Logs and Measuring the Impact of Changes on Representative Data — Java 9+

## 1. Practice Objectives

After modifying an algorithm, data structure, JVM flag, or memory-management strategy, the question is never simply **"did the program run faster?"**. You must evaluate all five dimensions together:

1. **Functional correctness:** baseline and candidate produce identical outputs for identical inputs.
2. **End-to-end performance:** task completion time, throughput, and percentile latency actually improved.
3. **Resource cost:** CPU, allocations, heap usage, GC activity, and pauses did not regress adversely.
4. **Test conditions:** dataset size, distribution, and concurrency match what the application actually faces.
5. **Explainability:** **JVM logs and JFR data** support your hypothesis for why performance shifted, rather than reflecting coincidental noise.

Starting in **Java 9**, the JVM introduced **Unified Logging** via `-Xlog` to record events across GC, safepoints, class loading, and runtime configuration—still the standard logging mechanism in modern JDKs. **Java Flight Recorder (JFR)**, `jcmd`, and the `jfr` CLI remain actively maintained in current JDKs as well. This lesson targets **JDK 17+** so examples compile and run cleanly while avoiding legacy GC logging flags unsuitable for new projects.

> **Key takeaway:** logs provide technical evidence of JVM behavior, yet **are never the sole performance metric**. A variant with fewer GC cycles is not automatically faster, and a single synthetic run never proves production behavior.

## 2. Forming a Hypothesis and Acceptance Criteria Before Running

Illustrative scenario: an application checks whether thousands of identifiers belong to a known set.

- **Baseline A:** store keys in an `ArrayList<String>` and check each query with `List.contains`. On average, many elements must be compared, giving O(n) lookup complexity.
- **Candidate B:** build a `HashSet<String>` from the same list and check with `Set.contains`. Typically near O(1) average lookup given a sound hash distribution, at the cost of extra memory and index-construction time.
- **Hypothesis:** when the key set is static and queried heavily, pre-building a `HashSet` reduces batch lookup time.
- **Constraint:** both implementations must return **the exact same hit count** over identical inputs without skipping work or fabricating results.
- **Trade-off:** our demo measures **lookup cost after the data structure is already built**, excluding set construction cost. For single-query workloads, frequent mutations, or tight memory budgets, Candidate B might not win.

### What makes data "representative"?

Representative data matches your real workload in **scale, distribution, behavior, and runtime environment**, not merely "lots of elements". Document at minimum:

| Attribute | What to Record | Demo Dataset |
| --- | --- | --- |
| Lookup set size | Small/medium/large count, uniqueness, mutation rate. | 4,000 unique keys. |
| Query count | Queries per request/batch, generation rate, index reuse ratio. | 12,000 queries per batch. |
| Hit rate | Hits and misses can exhibit different costs. | ~40% hit / 60% miss generated from a fixed seed. |
| Key length/type | Short/long strings, Unicode, hash distribution, collision risk. | Short ASCII `id-N` strings. |
| Access distribution | Hot keys vs. uniform, sequential vs. random. | Uniform random across domain. |
| Concurrency | Concurrent threads/requests, locks, contention, saturation. | **Single thread**; does not model production concurrency. |
| Runtime limits | JDK/vendor/version, CPU quota, memory limit, GC, OS/container. | Same JVM, `-Xms128m -Xmx128m` for comparison. |
| Acceptance metrics | Correctness, median/p95 latency, throughput, memory, CPU, GC. | Batch time and GC counters during measurement. |

Our demo input is **synthetic and reproducible**, **not automatically representative of production**. In real evaluations, use anonymized/redacted snapshots reproducing real key lengths, hit/miss ratios, hot-key skew, data sizes, and concurrency from production telemetry.

## 3. Unified JVM Logging: Mastering `-Xlog` Syntax

General syntax in modern JDKs:

```text
-Xlog[:what[:output[:decorators[:output-options]]]]
```

| Part | Purpose | Examples |
| --- | --- | --- |
| `what` | Selects tag sets and log levels. | `gc=info`, `gc*=info`, `safepoint=info`. |
| `output` | Destination; defaults to stdout. | `stdout`, `stderr`, `file=baseline-gc.log`. |
| `decorators` | Timestamps, level, tags, PID, etc. prefixed to each line. | `time,uptime,level,tags`. |
| `output-options` | File rotation limits, etc. | `filecount=3,filesize=5M`. |

List **all tags and levels supported by your active JVM**:

```bash
java -Xlog:help
```

Standard levels: `error`, `warning`, `info`, `debug`, `trace`, `off`. Tags are not a frozen formatting contract: exact event messages vary across JDK releases, collectors, and platforms.

### 3.1. Exact tags vs. wildcards

- `-Xlog:gc=info` selects events whose tag-set **is exactly `gc`** at level `info` or higher.
- `-Xlog:gc*=info` selects tag-sets **containing `gc`** (such as `gc,heap` or `gc,init`), via the `*` wildcard.
- `-Xlog:gc*,safepoint=info` specifies **two comma-separated selectors**: tag-sets containing `gc`, plus tag-sets matching exact `safepoint` at level `info`.
- `-Xlog:gc+heap=debug` selects events carrying **both** `gc` and `heap` tags simultaneously (logical AND, not OR).
- `-Xlog:class+load=info` logs loaded classes; `-Xlog:os+container=info` inspects container limits as supported by the OS and JDK.

Never confuse `+` (tags within one tag-set), `,` (multiple selectors), and `*` (wildcard matching any tag-set containing the selected tags).

### 3.2. Separating JVM logs from program output

Standard command for this lab:

```bash
java -Xms128m -Xmx128m \
  '-Xlog:gc*,safepoint=info:file=baseline-gc.log:time,uptime,level,tags:filecount=3,filesize=5M' \
  JvmImpactLab list 4000 12000 42
```

- `-Xms128m -Xmx128m` fixes initial/max heap so A and B run under matching heap bounds. **Do not** treat 128 MB as a blanket recommendation for production services.
- `file=...` writes JVM logs to a file so program stdout stays unpolluted by GC events.
- `time` logs wall-clock time, `uptime` logs time since JVM startup, and `level,tags` provide context.
- `filecount=3,filesize=5M` enables approximate log rotation. **Note:** existing files with the same name may be overwritten; include run identifiers in filenames when preserving history.
- On **Windows PowerShell**, keep the entire command on **one line** with `-Xlog:...` wrapped in single quotes as shown; trailing `\` line continuation applies to Bash/Zsh.

To preview GC logging quickly in the terminal:

```bash
java -Xlog:gc=info -version
```

No source-code edits are required to enable logging because `-Xlog` is configured at **JVM startup**. Setting level `trace` can emit massive output that skews measurements; never turn it on broadly in production while benchmarking speed.

### 3.3. Reading a real GC log line

Observed during testing on OpenJDK 24.0.2 with G1:

```text
[0.038s][info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 35M->1M(64M) 0.598ms
```

Breakdown:

| Segment | Interpretation |
| --- | --- |
| `[0.038s]` | Roughly 38 ms since JVM startup (**uptime**, not request duration). |
| `[info][gc]` | Log level `info` and tag `gc`. |
| `GC(0)` | GC cycle identifier tying related phase lines together. |
| `Pause Young ...` | Collection/pause type reported by the collector; wording varies across collectors and JDKs. |
| `35M->1M(64M)` | Approximate heap used before/after GC; `64M` is **reported heap capacity**, not total process RSS. |
| `0.598ms` | Pause duration for that event per collector format, not end-to-end request latency. |

**Never sum every line containing `GC(0)` blindly:** with `gc*`, lines tagged `gc,phases`, `gc,heap`, and `gc,cpu` can describe sub-phases of **one** GC cycle. Learn your active collector's event hierarchy before counting or summing pauses. Similarly, seeing zero GC pauses in a measurement window never proves zero allocation occurred—objects may have been allocated earlier or failed to trigger a collection yet.

### 3.4. Other common log tags

| Event Group | What You Can Infer | What You Must Not Conclude |
| --- | --- | --- |
| `gc,init` | Active collector, heap settings, CPUs/memory detected by JVM. | Does not guarantee the OS/VM reserves all that capacity exclusively. |
| `gc` | Recorded collections/pauses with duration and heap deltas. | Does not directly reveal which methods allocate most. |
| `gc,heap` | Heap/generation/region details per collector. | Not total process RSS or native memory. |
| `gc,cpu` | CPU time reported by the collector across phases. | Cannot substitute for total application CPU metrics. |
| `safepoint` | Stop-the-world safepoint synchronization and duration. | Not every safepoint is a GC pause. |
| `class,load` | Loaded classes and sources reported by the JDK. | Does not prove class loading is the bottleneck without profiling. |
| `os,container` | Container/cgroup limits observed by the JVM. | Does not guarantee identical cgroup/OS behavior across hosts. |

JVM logs are **diagnostic text**, not a stable JSON schema. When automating log parsing, match a parser to your exact collector and JDK version using sample logs rather than hardcoding fragile regexes across JDK releases.

## 4. Java 17+ A/B Test Harness: Two Algorithms, One Dataset

Save **`JvmImpactLab.java`**. Three design elements keep measurements verifiable:

- `SplittableRandom(seed)` generates the **identical query stream** for runs A and B.
- `expectedHits` cross-checks lookup accuracy, catching broken implementations.
- Includes warmup, 7 batch measurement rounds writing to `volatile sink`, and `System.nanoTime()` within the process.

This is a **batch-level measurement exercise**, not a JMH microbenchmark for publishing formal numbers. It does not simulate networking, databases, multi-threading, or realistic request arrivals.

### 4.1. Complete source

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.SplittableRandom;

public final class JvmImpactLab {
    private static final int WARMUP = 3;
    private static final int ROUNDS = 7;
    private static volatile long sink;

    private JvmImpactLab() {}

    public static void main(String[] args) {
        if (args.length != 4 || (!args[0].equals("list") && !args[0].equals("set"))) {
            throw new IllegalArgumentException(
                    "Usage: java JvmImpactLab list|set keys queries seed");
        }
        String mode = args[0];
        int keys = Integer.parseInt(args[1]);
        int count = Integer.parseInt(args[2]);
        long seed = Long.parseLong(args[3]);
        if (keys <= 0 || keys > 100_000 || count <= 0) {
            throw new IllegalArgumentException("Invalid dataset size");
        }

        List<String> items = new ArrayList<>(keys);
        for (int i = 0; i < keys; i++) {
            items.add("id-" + i);
        }
        Set<String> index = new HashSet<>(items);
        String[] queries = new String[count];
        SplittableRandom random = new SplittableRandom(seed);
        long expectedHits = 0;
        for (int i = 0; i < count; i++) {
            boolean hit = random.nextInt(10) < 4;
            int indexInDomain = random.nextInt(keys) + (hit ? 0 : keys);
            queries[i] = "id-" + indexInDomain;
            if (hit) {
                expectedHits++;
            }
        }

        long[] sampleNanos = new long[ROUNDS];
        long gcBefore = -1;
        long gcTimeBefore = -1;
        long gcAfter = -1;
        long gcTimeAfter = -1;
        for (int pass = 0; pass < WARMUP + ROUNDS; pass++) {
            if (pass == WARMUP) {
                gcBefore = gcCount();
                gcTimeBefore = gcTime();
            }
            long start = System.nanoTime();
            long hits = 0;
            for (String query : queries) {
                if (mode.equals("list") ? items.contains(query) : index.contains(query)) {
                    hits++;
                }
            }
            long elapsed = System.nanoTime() - start;
            if (hits != expectedHits) {
                throw new AssertionError("Mismatch: " + hits + " vs " + expectedHits);
            }
            sink = hits;
            if (pass >= WARMUP) {
                sampleNanos[pass - WARMUP] = elapsed;
            }
        }
        gcAfter = gcCount();
        gcTimeAfter = gcTime();
        Arrays.sort(sampleNanos);
        long median = sampleNanos[sampleNanos.length / 2];
        long p95Batch = sampleNanos[
                (int) Math.ceil(sampleNanos.length * 0.95) - 1];
        System.out.printf(Locale.ROOT,
                "mode=%s keys=%d queries=%d seed=%d hits=%d misses=%d%n",
                mode, keys, count, seed, expectedHits, count - expectedHits);
        System.out.printf(Locale.ROOT,
                "median_batch_ms=%.3f p95_batch_ms=%.3f%n",
                median / 1_000_000.0, p95Batch / 1_000_000.0);
        System.out.printf(Locale.ROOT,
                "gc_count_delta=%d gc_time_ms_delta=%d%n",
                gcAfter - gcBefore, gcTimeAfter - gcTimeBefore);
        System.out.println("checksum=" + sink);
    }

    private static long gcCount() {
        long count = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long value = bean.getCollectionCount();
            if (value >= 0) count += value;
        }
        return count;
    }

    private static long gcTime() {
        long millis = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long value = bean.getCollectionTime();
            if (value >= 0) millis += value;
        }
        return millis;
    }
}
```

**Measurement notes:**

1. Populates 4,000 unique IDs (`id-0` to `id-3999`). Queries include both hits and out-of-range misses, fixed by `seed=42`.
2. Builds `ArrayList` and `HashSet` **before** timing, intentionally isolating **lookup-only** cost. To evaluate Candidate B completely, measure index build time/memory and mutation overhead too.
3. `WARMUP=3` gives JIT/lazy initialization a few passes before sampling; **3 passes do not guarantee steady-state JIT compilation**.
4. `ROUNDS=7` records 7 durations for **the full 12,000-query batch**. Median and "p95 batch" come from sorting those 7 numbers; with only 7 samples, p95 equals the maximum sample and is **statistically noisy**. It is **not** per-request p95 latency.
5. `gcCount()`/`gcTime()` query `GarbageCollectorMXBean` for deltas reported by the collector. Zeros can appear despite active allocations, and summing across concurrent collector beans does not replace a profiler or yield exact pause totals.

### 4.2. Compiling

In the directory containing `JvmImpactLab.java`:

```bash
javac -encoding UTF-8 --release 17 JvmImpactLab.java
```

### 4.3. Running baseline and candidate in separate JVMs

Keep JDK, seed, heap, and logging flags identical:

```bash
java -Xms128m -Xmx128m \
  '-Xlog:gc*,safepoint=info:file=baseline-gc.log:time,uptime,level,tags:filecount=3,filesize=5M' \
  JvmImpactLab list 4000 12000 42

java -Xms128m -Xmx128m \
  '-Xlog:gc*,safepoint=info:file=candidate-gc.log:time,uptime,level,tags:filecount=3,filesize=5M' \
  JvmImpactLab set 4000 12000 42
```

**Windows PowerShell (one command per line):**

```powershell
java -Xms128m -Xmx128m '-Xlog:gc*,safepoint=info:file=baseline-gc.log:time,uptime,level,tags:filecount=3,filesize=5M' JvmImpactLab list 4000 12000 42
java -Xms128m -Xmx128m '-Xlog:gc*,safepoint=info:file=candidate-gc.log:time,uptime,level,tags:filecount=3,filesize=5M' JvmImpactLab set 4000 12000 42
```

**Observed results on one OpenJDK 24.0.2/Windows run, compiled with `--release 17`:**

```text
# Baseline (list)
mode=list keys=4000 queries=12000 seed=42 hits=4753 misses=7247
median_batch_ms=40.159 p95_batch_ms=46.242
gc_count_delta=0 gc_time_ms_delta=0
checksum=4753

# Candidate (set)
mode=set keys=4000 queries=12000 seed=42 hits=4753 misses=7247
median_batch_ms=0.667 p95_batch_ms=1.011
gc_count_delta=0 gc_time_ms_delta=0
checksum=4753
```

These are **observed sample outputs**, not fixed constants across machines. **`keys/queries/seed/hits/misses/checksum`** stay invariant for this fixed input, whereas **timings and GC deltas vary** by JDK, CPU, OS scheduling, dataset, and machine load. Comment lines `# Baseline`/`# Candidate` merely label the two runs here; the program does not print them.

In this single run, B's median batch time dropped substantially. That **supports the hypothesis** for lookup on a pre-built set, **without proving** Candidate B is universally 60× faster in production. This comparison omits index construction, memory footprint, updates, concurrency, and real data distributions; confirm across realistic workloads and multiple JVM forks.

## 5. Reading Logs Across the A/B Runs

In the working directory, inspect `baseline-gc.log` and `candidate-gc.log`. On Unix:

```bash
grep -E 'Using |GC\(|safepoint' baseline-gc.log
grep -E 'Using |GC\(|safepoint' candidate-gc.log
```

Windows PowerShell:

```powershell
Select-String -Path baseline-gc.log -Pattern 'Using ','GC\(','safepoint'
Select-String -Path candidate-gc.log -Pattern 'Using ','GC\(','safepoint'
```

**Interpret carefully:**

- `[gc,init]` lines report visible CPU count, initial/max heap, and selected collector. Verify A and B ran with identical environment settings or account for intentional differences.
- Absence of `GC(n) Pause...` during measurement only means **no collection crossed the collector's threshold** in that window—allocations may still have occurred without triggering GC.
- `uptime=0.01s` is relative to JVM startup, **not aligned with the `nanoTime` measurement loop in `main`**. To correlate phases cleanly, add warmup/measurement markers, JFR timestamps, or instrumentation.
- A change that cuts GC pauses yet increases CPU or lowers throughput is not automatically a win; judge against application SLOs.
- `-Xlog:help` on the exact JDK you are running is the authoritative reference for tags and syntax; events vary across collectors and JDK versions.

**In this demo**, the measurement loop performs pure CPU lookups with negligible allocation, so `gc_count_delta=0` in both variants is **expected**, not missing logging.

## 6. Seeing Real GC Events: A Controlled Allocation Demo

To practice reading **GC pauses and heap before/after deltas** without relying on luck in a low-allocation lookup loop, run a *separate* allocation demo. This is **artificial load purely for reading logs**—never treat it as a realistic workload or speed benchmark.

Save **`GcLogDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class GcLogDemo {
    public static void main(String[] args) {
        List<byte[]> live = new ArrayList<>(256);
        long checksum = 0;
        for (int i = 0; i < 25_000; i++) {
            byte[] block = new byte[16 * 1024];
            block[0] = (byte) i;
            live.add(block);
            if (live.size() == 256) {
                checksum += live.get(0)[0];
                live.clear();
            }
        }
        checksum += live.size();
        System.out.println("allocations=25000 checksum=" + checksum);
    }
}
```

Compile and run with a small heap **strictly for this experiment**:

```bash
javac -encoding UTF-8 --release 17 GcLogDemo.java
java -Xms64m -Xmx64m \
  '-Xlog:gc=info:file=gc-demo.log:uptime,level,tags:filecount=2,filesize=5M' \
  GcLogDemo
```

**Verified stdout:**

```text
allocations=25000 checksum=168
```

**Sample lines observed on OpenJDK 24.0.2/G1 (illustrative; timings vary):**

```text
[0.008s][info][gc] Using G1
[0.038s][info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 35M->1M(64M) 0.598ms
[0.040s][info][gc] GC(1) Pause Young (Normal) (G1 Evacuation Pause) 30M->1M(64M) 0.373ms
[0.046s][info][gc] GC(2) Pause Young (Normal) (G1 Evacuation Pause) 37M->5M(64M) 1.408ms
```

Interpretation: batches of `byte[]` blocks are allocated, temporarily retained, and released, triggering GC inside the 64 MB heap. `GC(0)` identifies one cycle; `35M->1M` shows heap occupancy change rather than "34 MB of physical OS RAM freed back to the OS"; and `0.598ms` is that pause's duration, not average program latency. Other collectors emit different event names, and collection counts vary by JDK and hardware. **Never induce artificial GC pressure like this to "tune" real apps**—it exists solely for learning log interpretation.

## 7. Java Flight Recorder (JFR): Linking Observations to CPU, Allocations, and GC

Unified Logging captures JVM-level events yet lacks full **call stacks pinpointing allocating or CPU-hot methods**. JFR is the built-in low-overhead profiling recorder in modern JDKs, capturing GC, allocations, CPU samples, locks, threads, and I/O depending on settings and permissions. Because it uses sampling and thresholds, **not every individual call or allocation is recorded**.

### 7.1. Recording from startup

Example on the compiled program:

```bash
java -Xms128m -Xmx128m \
  '-XX:StartFlightRecording=filename=baseline.jfr,settings=profile,dumponexit=true' \
  JvmImpactLab list 4000 12000 42
```

After normal exit:

```bash
jfr summary baseline.jfr
jfr print --events jdk.GarbageCollection baseline.jfr
```

**Explanation:** `profile` enables richer events than `default`, `filename` sets output path, and `dumponexit=true` writes the recording on JVM exit; `jfr summary` lists recorded event types and counts. On a tiny program finishing in a few hundred milliseconds, **JFR may capture too few CPU samples** for reliable hot-method ratios. Extend the workload duration, run more iterations, or profile a longer-lived service.

Because JFR files may capture stack traces, paths, class names, or SQL metadata, handle them as **potentially sensitive operational data** with strict access controls and retention policies. JFR also introduces small overhead, so run primary A/B performance timings with identical instrumentation settings on both sides—never profile only one side during speed comparisons.

### 7.2. Attaching to a running process via `jcmd`

For long-lived Java services:

```bash
jcmd -l
jcmd <PID> help JFR.start
jcmd <PID> JFR.start name=impact settings=profile duration=60s filename=impact.jfr
jcmd <PID> JFR.check
```

Replace `<PID>` with an actual **process ID** from `jcmd -l`; these are **operational commands for an active JVM process**, not standalone lines to copy verbatim. `jcmd` generally requires same-host/same-user permissions and an attachable JVM. Never attach to production processes without authorization, as profiling incurs overhead and may expose sensitive data.

Unified Logging can also be reconfigured dynamically via **`jcmd <PID> VM.log`**. Inspect current syntax and state first:

```bash
jcmd <PID> help VM.log
jcmd <PID> VM.log list
```

Exact flags and permissions vary by JDK release; consult the running JVM's `help` output. Outside production diagnostics, prefer configuring `-Xlog` at startup so A and B runs share identical configuration.

### 7.3. How JFR and GC logs complement each other

| Question | JVM Unified Logging | JFR / Profiler |
| --- | --- | --- |
| Which GC did the JVM start with? | `-Xlog:gc*,gc+init=info` or `-Xlog:gc*=info`. | JVM/GC configuration events when enabled. |
| Which GCs ran and how long did pauses last? | `GC(n) Pause...` lines under `gc`. | `jdk.GarbageCollection` and GC phase events per settings. |
| Which methods consume CPU? | Outside `-Xlog:gc`'s scope. | CPU sampling/profiling given adequate run duration. |
| Which objects drive allocations? | Heap/GC logs show aggregate totals only. | Allocation events and call stacks point to allocation sites. |
| Lock contention / thread states? | Selected diagnostic JVM tags may assist. | Lock and thread events depending on configuration. |
| Does the system meet latency SLOs? | Insufficient alone; needs end-to-end metrics. | JFR helps diagnose internals; pair with app-level latency tracking. |

**Never treat correlation in a JFR event as automatic causation:** align events against workload phases, reproduce results, and control confounding variables.

## 8. Measuring the Impact of a Change Methodically

A practical engineering workflow:

### Step 1 — State the question before running

Example: "Does switching ID lookup from `List.contains` to `HashSet.contains` reduce median batch time across 4,000 keys and 12,000 queries while preserving exact results and staying within index-build and memory budgets?"

Define **acceptance criteria upfront**: identical hit/miss counts and checksums, consistent median reduction across multiple runs, memory within budget, and no regression in p95 request latency or SLOs.

### Step 2 — Choose a representative dataset

- Use anonymized snapshots or synthetic generators matching **realistic distributions** (key length, hit rate, hot keys, skew, mutation rate).
- Build a **test matrix** spanning small/medium/large sets, single vs. multi-threaded runs, and 0%/50%/90% miss rates as needed.
- Hold inputs identical between A and B: same seed/dataset version, query count, and business operations.
- Avoid cherry-picking favorable cases: `HashSet` excels at pure lookup yet pays index-build and RAM costs—include construction and lifecycle costs whenever significant.

### Step 3 — Control the environment and vary one factor at a time

Match hardware, CPU quotas, OS, JDK, GC, and heap; avoid noisy background jobs; and never change JDK 17 vs. JDK 26 at the same time as an algorithm change. Record `java -version`, startup flags, worker thread counts, container limits, and dataset hashes. When evaluating a **GC change**, keep code and datasets fixed and change only GC flags.

### Step 4 — Warm up and run multiple independent forks

JIT compilation, class loading, allocations, OS page cache, and CPU frequency scaling make initial runs behave very differently from steady state. Our demo's **3 warmup + 7 batch samples** teaches the workflow yet is **too small** for rigorous claims. In serious evaluations:

- Warm up sufficiently to verify steady-state JIT behavior on short operations.
- Launch multiple **independent JVM processes (forks)** rather than only looping inside one process.
- Alternate run order (`A-B-B-A` or randomized) to cancel thermal throttling or transient host noise.
- Report **distributions**—at least median, min, max, and p95/p99 over realistic request counts—comparing variance rather than one cherry-picked minimum.
- For per-operation microbenchmarks of Java code, use **JMH** (Java Microbenchmark Harness) instead of hand-rolled loops; JMH handles warmup, measurement, forks, dead-code elimination, and common pitfalls far more reliably.

### Step 5 — Observe across multiple measurement axes

| Metric | Source | Proper Interpretation |
| --- | --- | --- |
| Correctness / checksum | Workload assertions/output | **Must match** before comparing speeds. |
| Batch wall time | `System.nanoTime()` around the phase | Elapsed wall time for the batch, not CPU time. |
| Throughput | Successful operations / time | Comparable only under matching concurrency and load. |
| Request latency p50/p95/p99 | Application metrics (many real requests) | Never confuse with "p95" of 7 **batch durations**. |
| GC pauses | `-Xlog:gc` / JFR GC events | Per-event/phase pause times; mind tags and collector semantics. |
| GC count/time delta | `GarbageCollectorMXBean` | Aggregate estimates; may omit concurrent phase breakdowns. |
| CPU & allocation hotspots | JFR, profiler, OS metrics | Correlate with measurement phases; note sampling and overhead. |
| Heap used vs. RSS | GC logs/heap telemetry vs. OS process metrics | Java heap is only one portion of total process memory. |
| Index build cost | `nanoTime` around set construction + heap metrics | Essential if rebuilt often; omitted in lookup-only demos. |

### Step 6 — Write qualified conclusions

Good conclusion template:

> "On JDK X, CPU quota Y, heap Z, dataset version D (N keys, Q queries, H/M split), candidate B preserved exact outputs and lowered median batch wall time across R JVM forks. GC logs show GC was not a bottleneck during the measured phase; because index build time and memory footprint were excluded, **this conclusion applies solely to lookups on a pre-built set**, not extrapolations to production request SLAs."

When distributions overlap heavily, differences lie within noise, or correctness diverges, conclude **evidence is insufficient**—never cherry-pick the best run to claim an improvement.

## 9. Quantifying Improvement with Clear Units

When comparing **identical work** (same queries, identical outputs):

```text
speedup = median_baseline_ms / median_candidate_ms
time_reduction_% = (median_baseline_ms - median_candidate_ms)
                   / median_baseline_ms * 100
```

From **our single illustrative run** in Section 4:

```text
baseline median batch = 40.159 ms
candidate median batch =  0.667 ms

speedup ≈ 60.2×
time reduction ≈ 98.3%
```

These numbers describe **one specific test run on one test machine**, not a universal Java expectation. Factor in variance, multiple forks, index-build cost, memory overhead, and realistic workloads. In end-to-end systems, speeding up one lookup step rarely speeds up total request latency proportionally when network, database, and serialization dominate.

**Never compute percentage speedups across mismatched workloads**: comparing 1,000 baseline requests against 1,200 candidate requests—or differing hit rates—invalidates direct timing comparisons.

## 10. Common Pitfalls When Reading Logs and Benchmarking

| Symptom | Common Misinterpretation | Better Practice |
| --- | --- | --- |
| Log shows `Using G1` with no `GC(n) Pause` | Concluding the JVM did zero allocations | Zero GC events never proves zero allocations; inspect JFR allocations and run longer workloads |
| `gc_count_delta=0` in program output | Assuming "zero memory concerns" | Only means no collection fired inside the measurement window; monitor RAM, allocation rate, and lifetimes |
| Seeing `35M->1M(64M)` | Equating 64M with total process RSS | That is heap capacity only, excluding code cache, metaspace, thread stacks, and direct/native memory |
| Seeing `0.598ms` in GC log | Assuming every request has 0.598ms latency | That is a single GC pause duration, not request latency |
| Passing `-Xlog:gc` and missing `[gc,heap]` lines | Thinking the JVM lacks heap metrics | `gc` only matches exact tag `gc`; pass `gc*` or explicit selectors |
| `trace` logging slows runs down dramatically | Attributing the slowdown to the algorithm | Logging I/O adds noise; match logging levels across A/B and keep verbosity minimal |
| A beats B on first run, reverses later | Relying on cold-start/JIT/scheduling noise | Use proper warmup, multiple forks, alternating order, and full distributions |
| B runs faster while printing a different checksum | Comparing unequal computations | Halt speed comparisons immediately and fix correctness first |
| `HashSet.contains` wins in demo | Declaring it always better than `List.contains` | Account for build cost, RAM, mutations, key distribution, and real data |
| JFR shows empty CPU samples on tiny runs | Assuming CPU executed no code | Recording was too short for sampling; extend workload or profile long-lived services |
| Taking p95 over 7 batch durations | Calling it p95 latency across 12,000 requests | Batch statistics differ from per-request latency; measure individual requests for SLOs |
| `gc,init` shows differing CPU/heap across runs | Uncontrolled container quotas/hardware/JVM flags | Standardize environments, record configs, or document exact differences |
| Using `System.currentTimeMillis()` in microbenchmarks | Coarse resolution and wall-clock jumps | Use `System.nanoTime()` for elapsed spans and JMH for microbenchmarks |
| Parsing GC logs from two JDKs/GCs with one rigid regex | Event names and formats vary | Match parsers to exact JDK/collector versions and validate on sample logs |

## 11. Complete Practice Checklist

1. **Compile the demo:** `javac -encoding UTF-8 --release 17 JvmImpactLab.java`.
2. **Run identical datasets** on A (`list`) and B (`set`) with `keys=4000, queries=12000, seed=42`.
3. **Verify correctness:** both runs must report `hits=4753, misses=7247, checksum=4753`.
4. **Capture and inspect Unified Logs:** `baseline-gc.log` and `candidate-gc.log`; distinguish `gc`, `gc,init`, and `safepoint`.
5. **Preserve units:** report **batch** median/p95 without mislabeling them as per-request p95.
6. **Run `GcLogDemo`** with a 64 MB heap to observe real GC pauses; never treat that synthetic loop as production load.
7. **Capture JFR** when hunting allocation or CPU hotspots, lengthening runs enough to gather meaningful samples.
8. **Repeat across multiple JVM forks** and alternate A/B execution order to suppress environmental bias.
9. **Evaluate trade-offs:** include set construction cost, memory footprint, updates, concurrency, and realistic key distributions.
10. **Write qualified conclusions** recording JDK/GC, inputs, environment, fork counts, measured scope, and known limitations.

## 12. Review Questions

1. **Why does `-Xlog:gc` differ from `-Xlog:gc*`?**  
   `gc` matches only the exact `gc` tag-set; `gc*` matches any tag-set **containing `gc`**, including secondary tags like `gc,init` and `gc,heap`.

2. **What does `GC(0) 35M->1M(64M) 0.598ms` tell you?**  
   One reported GC event, heap occupancy before/after, reported heap capacity, and event duration. It measures neither process RSS nor request latency.

3. **Why must both variants print the same checksum?**  
   Because performance comparisons are meaningless if the two implementations compute different answers or perform unequal work.

4. **One run shows B is 60× faster. Should you publish that result right away?**  
   No. Run multiple forks on representative workloads, control JIT/CPU/environment, factor in index build and RAM costs, confirm correctness, and report variance.

5. **Does `gc_count_delta=0` mean zero allocations occurred?**  
   No. The JVM may allocate objects without needing to trigger a collection within the measured window.

6. **When should you reach for JFR?**  
   When you need method-level CPU, allocation, lock, or detailed GC call-stack insights beyond `-Xlog`, given sufficient run length, permissions, and controlled overhead.

7. **Can you use the p95 of 7 batch rounds as request p95 latency?**  
   No. Request latency SLOs require measuring distributions across many individual requests.

8. **What changes can invalidate an A/B comparison?**  
   Different JDKs, collectors, heap sizes, CPU quotas, seeds, dataset sizes, hit/miss ratios, concurrency, machine load, logging/profiling overhead, or mismatched measured work boundaries.

## 13. Official Documentation and Maintained Tools

- [Java SE 26 — `java` command, JVM Unified Logging](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `-Xlog` syntax, tags, levels, decorators, rotation, GC logging, and current options.
- [Java SE 26 — `jcmd`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html): `VM.log`, `JFR.start`, `JFR.dump`, and `JFR.check` for live JVM diagnostics.
- [Java SE 26 — `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): `getCollectionCount()`, `getCollectionTime()`, and semantic limits of JVM management counters.
- [Java SE 26 — `System.nanoTime()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html#nanoTime()): high-resolution elapsed-time measurement, distinct from wall-clock timestamps.
- [OpenJDK JMH](https://github.com/openjdk/jmh): maintained microbenchmarking harness handling warmup, forks, and common measurement biases.
