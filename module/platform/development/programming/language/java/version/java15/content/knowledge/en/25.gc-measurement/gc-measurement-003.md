# Fixing Data, Hardware, and Configuration When Comparing GC Measurements (Java 15+)

## 1. Why Does a GC Comparison Require a Controlled Experiment?

When evaluating Java's **Garbage Collector (GC)**, two runs with different timings **are not necessarily caused by different GCs**. Performance also depends on **input data, live object count, allocation rate, host hardware, CPU quota, RAM limit, JVM/JDK, JIT warm-up, thread count, system load, and measurement methodology**. Changing multiple factors simultaneously makes it impossible to know which factor caused the difference.

This lesson belongs to the **GC Measurement** group in the **Java 15** module, focusing on designing comparisons that are **reproducible, verifiable, and yield valid conclusions**. Modern JDKs still use `-Xlog`, Java Flight Recorder (JFR), JMX, and benchmarking tools. The two collectors used as examples are **G1** and **ZGC**; ZGC became a production feature in Java 15, and starting from **JDK 24** only **generational** mode remains per JEP 490. Do not use the removed non-generational ZGC mode flags.

**Core principle:** in comparing "Is G1 or ZGC better for workload X?", **the actively varied variable is the chosen GC**; everything else must be kept constant within practical limits, or documented for analysis when it cannot be fixed.

Distinguish three goals:

1. **Comparing collectors:** keep the same JDK version, application, data, hardware, CPU/RAM, and heap; vary only `-XX:+UseG1GC` vs. `-XX:+UseZGC`.
2. **Comparing configurations of the same GC:** vary only one factor such as `-Xmx`, CPU limit, or a meaningful option; keep other factors fixed.
3. **Comparing JDKs or hosts:** the JDK/hardware itself is the intentionally varied variable. In that case, **you cannot claim the difference is solely due to the collector** if JDK/hardware also differs.

Small tests with few runs are only **smoke tests** of the procedure; they are not sufficient to prove an application's latency SLO.

## 2. Matrix: Which Variables Are Fixed, Which Are Varied?

| Factor | When comparing G1 vs. ZGC on the same JDK | Why does it matter? |
| --- | --- | --- |
| **Application / commit / artifact** | Same JAR file, source code, dependencies, business config | A code change can alter allocation rate and live set. |
| **Input data** | Same fixture/snapshot, seed, sizes, distributions, order, and request ratios | Larger/smaller payloads or different key distributions alter object graphs and GC behavior. |
| **Load pattern** | Same request rate, concurrency, ramp-up, bursts, duration, and operation sequence | GC is highly sensitive to allocation rate, live object count, and object lifetimes. |
| **JDK** | Same vendor, build, architecture, version, VM flags, and JIT mode | GC implementations/ergonomics change across JDK releases. |
| **Collector** | **Varied variable:** `UseG1GC` vs. `UseZGC` | This is the factor under test. |
| **Heap** | Same `-Xms`, `-Xmx`, and memory policy, unless tested separately | Heap headroom affects frequency, concurrent GC, pauses, and stalls. |
| **Hardware** | Same CPU model, RAM, NUMA topology, storage, network; avoid host contention | IPC, memory bandwidth, page faults, and scheduler add noise. |
| **Allocated CPU** | Same quota, cpuset/affinity, `ActiveProcessorCount` if explicitly set | GC threads and app compete for CPU; low quota causes throttling. |
| **Container/OS** | Same image, kernel, cgroups, memory limits, CPU limits, mounts & network | Container OOM or CPU throttling can dwarf GC pause differences. |
| **JVM/GC logging & JFR** | Same tag groups, log level, rotation, and recording policy | Instrumentation itself adds overhead; comparisons must use equal observability. |
| **Warm-up & measurement** | Same warm-up duration, steady state, run count, and statistics | JIT, class loading, caches, and heap state make early runs differ from later ones. |
| **Downstream services** | Same DB dataset, network path, downstream load, or fixed stubs | If a backend slows down on one run, request p99 may be unrelated to GC. |

**Avoid "false fairness".** Forcing all collectors to have the exact same GC thread count or the same `MaxGCPauseMillis` is not always an equivalent contract: some options do not apply identically, and the algorithms work differently. Baseline comparisons should keep **the same RAM/CPU budget and let each collector use its default ergonomics**. You can run a follow-up **tuned-best-per-GC** round later, but document it as a separate experiment and disclose the adjustments.

## 3. Fixing Data: More Important Than Just Keeping a Seed

### 3.1. A Fixed Seed Is a Starting Point, Not the Entire Fixture

Example using `SplittableRandom` with a fixed seed:

~~~java
SplittableRandom rng = new SplittableRandom(20261108L);
int[] data = new int[16384];
for (int i = 0; i < data.length; i++) {
    data[i] = rng.nextInt(256);
}
~~~

Within the **same verified program and environment**, a seed reproduces the same sequence of values, avoiding a fresh random dataset on every run. However, you must still keep constant:

- **Record count** and **payload sizes**, including large outlier records.
- **Data distribution** (hot keys, read/write ratio, object lifetime, null ratio, duplicates).
- **Operation order** and execution schedule; reordering the same dataset can change the live set.
- **Pre-measurement state**: warm/cold caches, queue backlog, connections, DB state, heap occupancy.
- **Data verification standard**: a checksum/hash or fingerprint recorded per run.

**A simple additive checksum** helps catch accidental defects in an illustrative fixture, yet **is not a collision-resistant fingerprint**. When transferring fixtures across languages/JDKs/machines, store **canonical input bytes** or use a SHA-256 digest of the snapshot along with version/schema to prove the data is truly identical. If using copied production data, follow anonymization, privacy, and access-control requirements.

### 3.2. Controlling Object Graph and Garbage Volume

GC measures **lifetime distribution, live set, allocation rate, reference graph, and heap pressure**, not merely total bytes allocated.

For example, the same 1 GiB of allocated bytes behaves differently when:

- Workload A creates many short-lived objects and immediately discards them.
- Workload B retains many objects across multiple GC cycles.
- Workload C holds large objects/arrays, direct buffers, or native resources.

The three load shapes can yield very different results. To compare **GC**, you must describe both **retained objects**, object sizes, allocation rate, and resource constraints. Stating only `-Xmx` or request count is insufficient.

The test in Section 7 fixes **16,384 records**, allocates an `8,192 + value`-byte array per step, and retains at most **256 arrays**, with a separate warm-up loop. This fixture is **for learning experiment control techniques** and must not be treated as representative of a real web service.

## 4. Fixing Hardware, CPU, and System Memory

### 4.1. CPU Model, NUMA, and Background Noise

Even on the same physical machine, CPUs can run at different frequencies due to turbo boost, power/thermal throttling, other processes' work, available cores, or NUMA memory placement. Therefore:

1. Record **CPU model, core/thread count, RAM, NUMA, kernel/OS**, and virtualization environment.
2. Run A/B comparisons on the **same host** if the goal is collector comparison. If using two hosts, at minimum use an equivalent host class and repeat across host pairs.
3. Isolate benchmark jobs from other heavy loads; avoid running GC tests concurrently with compilers, backups, or CPU-intensive apps.
4. Stabilize CPU frequency/power policy to the extent practically permitted, and note anything you cannot control.
5. On bare metal, consider **CPU affinity/cpuset** and NUMA effects; do not pin cores arbitrarily in ways that create core contention or alter locality.

You cannot "completely freeze" the OS scheduler, network, or temperature. Professional practice is to **reduce noise, log environment state, and execute multiple runs**.

### 4.2. Container CPU Quota Is Not JVM CPU Count

On Kubernetes, **CPU request** mainly affects scheduling and fair-share priority, whereas **CPU limit** is typically enforced via cgroup quota, which can cause **CPU throttling**. `-XX:ActiveProcessorCount=2` only tells the JVM the effective CPU count for ergonomics calculations; **it does not restrict the OS kernel to two cores for the process**.

If you want to test two collectors under the same CPU budget:

- keep `requests.cpu`/`limits.cpu` or Docker `--cpus` identical;
- inspect `cpu.stat` (cgroups v2) such as `nr_throttled` and `throttled_usec`;
- record `Runtime.availableProcessors()`, GC worker counts, and `ActiveProcessorCount`;
- if identical core placement is needed, use the environment's affinity/cpuset mechanism, **not just a JVM flag**.

### 4.3. Container RAM Limit Differs from Java Heap

`-Xmx128m` is the Java heap ceiling; a container also counts metaspace, code cache, thread stacks, direct buffers, native GC/JVM memory, and other cgroup components. Container-level **OOMKilled** is not equivalent to `OutOfMemoryError: Java heap space`. When running G1 and ZGC with the same `-Xmx`, still monitor **RSS, container memory, committed heap, native memory, and OOM events**; equal heap max does not guarantee equal memory footprint.

If one collector needs more headroom to run concurrent GC and hits allocation stalls at the same `-Xmx`, that is a **meaningful result within the chosen budget**. Do not raise `-Xmx` solely for it and still present the test as a GC-only comparison. You can run a second comparison with each collector tuned to its own budget, provided you disclose the difference.

## 5. Keeping JVM Configuration Fixed

### 5.1. Exact Version and Effective Flags

Before each measurement batch, capture:

~~~bash
java -version
java -XX:+PrintFlagsFinal -version
java -Xlog:help
~~~

Record **JDK vendor, build number, architecture, selected GC**, `-Xms`, `-Xmx`, `ActiveProcessorCount`, `UseContainerSupport`, JIT options, code cache, logging, and relevant OS settings. `-XX:+PrintFlagsFinal` prints many lines; extract the relevant details to prove the VM actually ran as planned instead of merely copying launch arguments.

In a G1/ZGC baseline comparison, select the collector via:

~~~bash
-XX:+UseG1GC
-XX:+UseZGC
~~~

These lines are **JVM flags**, used within the full `java` commands in Section 8, not standalone shell commands.

On **JDK 24+**, ZGC is generational-only per JEP 490; do not use `ZGenerational` to toggle the old non-generational mode. Comparing "Java 15 ZGC" with "JDK 27 ZGC" changes many other components and cannot be called a GC-only experiment.

### 5.2. Same Heap, Same Resource Limits, Same Instrumentation

A practical baseline can fix:

~~~text
JDK:             same vendor / build / OS / architecture
Application:     same classes/JAR and dependencies
Data:            same seed, record count, order, and checksum
Heap:            -Xms128m -Xmx128m
JVM CPU:         -XX:ActiveProcessorCount=2
OS CPU quota:    kept identical across both runs (and measure throttling)
GC log:          -Xlog:gc*,safepoint at same level for both
Varied variable: -XX:+UseG1GC  <->  -XX:+UseZGC
~~~

The values `128m` and `2` are **teaching defaults on a test machine**, not production configurations. `-Xms=-Xmx` sets equal heap floor and ceiling to simplify baseline comparison; it also affects footprint and heap-expansion behavior, so if production uses an elastic heap, run a **separate production-representative experiment**.

**Do not compare "G1 with `-Xlog:gc*=trace`" against "ZGC without logging"** when quantifying micro-latency: logging itself is part of the workload. Use the same logging configuration while allowing log content/volume to vary by collector; consider running an additional baseline **without heavy logging** to quantify observer overhead.

### 5.3. GC Goals Differ from Request Goals

`-XX:MaxGCPauseMillis` is a soft goal used by ergonomic GCs such as G1; it is **not** a request p99 guarantee, and setting the same value does not mean two collectors are configured "equivalently". Baselines should keep appropriate ergonomic defaults; when tuning separately, document the rationale and target.

## 6. Designing Controlled Measurements: Warm-Up, Repetitions, and A/B Order

### 6.1. Fresh JVM Startup and Warm-Up

A fresh JVM incurs **class loading, JIT compilation, code cache warm-up, and application cache initialization**. The same program can show a first iteration markedly different from subsequent iterations.

For rigorous measurement:

1. Start a separate process/fork for each trial.
2. Use a **sufficiently long warm-up** to observe stabilization of throughput/JIT/heap state.
3. Measure over a **steady-state** window, excluding warm-up from primary metrics (unless startup performance is the goal).
4. If cold start is also an SLO, measure it **separately** from warm steady-state.

Three warm-up and five measurement rounds in the code below are only enough for a **procedure smoke check**—they do not mean JIT has truly stabilized or statistical p99 is reliable.

### 6.2. Multiple Independent Processes and Balanced Ordering

If you run all G1 trials in the morning and all ZGC trials when the machine is hot or busy, conclusions are easily confounded. Run multiple **paired A/B** rounds, alternating order across trials (e.g., **G1 → ZGC → ZGC → G1**, then another sequence), recording each result while monitoring temperature/background load. Some experiments use seeded randomized ordering to reduce order effects.

**Do not pick only the best-looking run.** Collect distributions and use appropriate statistics such as median, percentiles/CIs, and cross-process-run variance, rather than just min or average of five runs. If testing multiple tuning candidates, document selection criteria and avoid reporting only a "winner" while hiding failed runs.

### 6.3. Microbenchmarks Differ from Whole-System Load Tests

- **JMH** (OpenJDK Java Microbenchmark Harness) is designed for JVM microbenchmarks with warm-up, measurement, forks, state, and safeguards against common pitfalls. Use JMH when comparing a **small code snippet**. Do not replace JMH with a manual `System.nanoTime()` loop and claim high-precision results.
- **Whole-application GC benchmarking:** typically requires a load generator fixing request rate/concurrency, a dataset/DB snapshot, real service dependencies, sufficient steady-state duration, GC logs/JFR monitoring, and **end-to-end p95/p99/p99.9**.
- **The teaching program in Section 7** sits in between: it creates an allocation workload **with checksum verification** and times each round. It is useful for **practicing the procedure**, not for representing HTTP or GC pause p99.

## 7. Standalone Java 17+ Program with a Fixed Fixture

Create **`GcFairCompare.java`**, saved as UTF-8. The program preserves the exact data structure/dataset across runs, verifies the checksum, and prints each measurement round's duration. **Note:** `elapsed_ms` values will naturally vary by GC, OS, JIT, and background load, so there is no single fixed timing stdout applicable across all machines.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Locale;
import java.util.SplittableRandom;

public class GcFairCompare {
    private static final long SEED = 20261108L;
    private static final int ROWS = 16384;
    private static final int WARMUP = 3;
    private static final int MEASURE = 5;
    private static final int BASE_BYTES = 8192;
    private static final int RETAINED = 256;
    private static volatile long blackhole;

    private static int[] dataset() {
        SplittableRandom random = new SplittableRandom(SEED);
        int[] values = new int[ROWS];
        for (int i = 0; i < ROWS; i++) {
            values[i] = random.nextInt(256);
        }
        return values;
    }

    private static long expected(int[] values) {
        long total = 0;
        for (int value : values) {
            total += BASE_BYTES + value + value + (value ^ 0x5A);
        }
        return total;
    }

    private static long round(int[] values) {
        Deque<byte[]> live = new ArrayDeque<>();
        long sum = 0;
        for (int value : values) {
            byte[] buffer = new byte[BASE_BYTES + value];
            buffer[0] = (byte) value;
            buffer[buffer.length - 1] = (byte) (value ^ 0x5A);
            live.addLast(buffer);
            if (live.size() > RETAINED) live.removeFirst();
            sum += buffer.length + Byte.toUnsignedInt(buffer[0])
                    + Byte.toUnsignedInt(buffer[buffer.length - 1]);
        }
        if (live.size() != RETAINED) throw new AssertionError("live set changed");
        return sum;
    }

    public static void main(String[] args) {
        int[] values = dataset();
        long dataSum = 0;
        for (int value : values) dataSum += value;
        long reference = expected(values);

        System.out.println("ROWS=" + ROWS);
        System.out.println("SEED=" + SEED);
        System.out.println("WARMUP=" + WARMUP);
        System.out.println("MEASURE=" + MEASURE);
        System.out.println("DATA_SUM=" + dataSum);
        System.out.println("ROUND_CHECKSUM=" + reference);

        for (int i = 0; i < WARMUP; i++) {
            if (round(values) != reference) {
                throw new AssertionError("warmup data changed");
            }
        }

        System.out.println("iteration,elapsed_ms,checksum");
        for (int i = 1; i <= MEASURE; i++) {
            long start = System.nanoTime();
            long got = round(values);
            long elapsed = System.nanoTime() - start;
            if (got != reference) throw new AssertionError("measurement data changed");
            blackhole ^= got;
            System.out.printf(Locale.ROOT, "%d,%.3f,%d%n",
                    i, elapsed / 1_000_000.0, got);
        }
        System.out.println("CHECKSUM_CHECK=PASS");
    }
}
~~~

### What Does the Program Fix?

- `SEED=20261108`, `ROWS=16384`, `WARMUP=3`, and `MEASURE=5` are fixed constants for every run.
- `SplittableRandom` produces the exact same sequence of 16,384 values from 0 to 255 in the tested environment.
- Each record allocates an `8192 + value`-byte array, writes bytes at both ends, and retains at most the latest `256` arrays in a `Deque`.
- `expected(values)` computes the reference result independently of GC; `round(values)` recomputes it from the actual allocated array data. If the checksum mismatches, the program aborts with `AssertionError`.
- `blackhole` is a `volatile` field ensuring an observable side effect, though it does not turn this simple measurement loop into JMH.
- `System.nanoTime()` measures the duration of an **entire allocation round**, which may include GC stalls, GC pauses, scheduling, and other code; **it does not directly measure GC pause p99**.
- Because rounds run inside one JVM process, GC state/heap occupancy can differ across rounds; five rounds must not be treated as five independent samples like five process forks.

### Verified Stable Stdout Lines

Compiled with `javac --release 17` and run on **JDK 24** with both G1 and ZGC. The beginning of stdout for **both**:

~~~text
ROWS=16384
SEED=20261108
WARMUP=3
MEASURE=5
DATA_SUM=2080952
ROUND_CHECKSUM=140465440
iteration,elapsed_ms,checksum
~~~

After the header, the program prints **five lines** in the format `iteration,elapsed_ms,checksum`. The timing in the middle varies across runs; **every line has checksum `140465440`**. Final line:

~~~text
CHECKSUM_CHECK=PASS
~~~

Example of two actual results from the same JDK 24 machine in one test pass:

| Run | Five `elapsed_ms` values by iteration | Valid conclusion |
| --- | --- | --- |
| G1, one process | 11.696; 13.196; 13.874; 12.623; 11.032 | Valid fixture; round durations reflect the test environment. |
| ZGC, one process | 9.633; 78.869; 16.035; 14.991; 13.126 | Valid fixture; contains one large outlier. **Cannot conclude whether ZGC is worse or better than G1**. |

These numbers are only **samples from a single local run**, not a benchmark with sufficient sample size; results change with background load, GC cycles, OS scheduler, and CPU. The very appearance of an outlier illustrates why **you never choose a collector from a single run**.

## 8. Commands to Run Both Collectors Under Equal Conditions

In the directory containing `GcFairCompare.java`:

~~~bash
javac --release 17 -encoding UTF-8 GcFairCompare.java
~~~

**Run G1** — setting heap, CPU ergonomics, and GC logging:

~~~bash
java -Xms128m -Xmx128m -XX:ActiveProcessorCount=2 -XX:+UseG1GC -Xlog:gc*,safepoint:file=g1-run1.log:time,uptime,level,tags:filecount=0 GcFairCompare
~~~

**Run ZGC** — changing only the collector and log file name:

~~~bash
java -Xms128m -Xmx128m -XX:ActiveProcessorCount=2 -XX:+UseZGC -Xlog:gc*,safepoint:file=zgc-run1.log:time,uptime,level,tags:filecount=0 GcFairCompare
~~~

Both commands have been verified with **JDK 24** and compiler `--release 17`. Use separate filenames per collector so logs are not mixed. `filecount=0` is only suitable for **short** tests wanting a single file; in production or long benchmarks, configure appropriate rotation and disk budgets.

**Note on CPU:** `ActiveProcessorCount=2` controls how the JVM calculates CPU count for certain heuristics; it **does not enforce an OS CPU quota/cpuset**. In a Linux container, to keep the same quota you must configure cgroups/Docker/Kubernetes accordingly and verify it. Running locally on Windows here **does not verify cgroup or production-container fairness**.

**Note on output:** when analyzing timings within each process, measure both under identical configuration. But to conclude which collector is better or worse, run **multiple JVM processes** in balanced/randomized order, not just two one-off commands. Capture log metadata and version info alongside each result.

### Saving Results for Comparison

In a shell supporting stdout redirection, you can save measurement output separately:

~~~bash
java -Xms128m -Xmx128m -XX:ActiveProcessorCount=2 -XX:+UseG1GC -Xlog:gc*,safepoint:file=g1-run2.log:time,uptime,level,tags:filecount=0 GcFairCompare > g1-run2.txt
~~~

Do not reuse the same filename when running in parallel; avoid overwriting data between runs. Log filenames should include **GC, JDK build, run ID, timestamp, and workload identifier** in a complete benchmarking setup.

## 9. Measure the Right Metrics to Avoid "False Wins"

Comparing GCs is more than comparing `elapsed_ms` of a Java loop. Collect and compare these metrics:

| Metric | Tool | Why is it required? |
| --- | --- | --- |
| **Application throughput** (ops/s, req/s) | Load generator/JMH or rounds per unit time | A low-pause collector may have lower throughput due to CPU overhead. |
| **Request latency p50/p95/p99/p99.9** | Application histogram, tracing, or load test | This is what users actually observe; it cannot be inferred from GC logs. |
| **GC STW pause events**: count, max, p99, sum | `-Xlog:gc*`, JFR GC pause events | Evaluates whether the collector meets pause targets in the test window. |
| **Allocation stalls / GC pressure** | ZGC logs/JFR, allocation/heap telemetry | Concurrent GC can have short pauses yet threads must wait to allocate. |
| **GC CPU / concurrent cycles** | CPU profiler, GC logs/JFR, runtime metrics | GC competes for CPU with requests and shifts throughput. |
| **Heap used/committed/max, live set** | JMX/GC logs/JFR | Two runs with the same heap max can have different live states. |
| **Total memory / RSS / native memory** | OS/container metrics, NMT when needed | Same `-Xmx` does not guarantee same memory footprint. |
| **CPU quota/throttling** | cgroup `cpu.stat`, container monitoring | Throttled CPU easily causes major request p99 differences. |
| **Errors/OOM/crashes** | Logs, exit status, OOMKilled, error rate | A fast run that OOMs or drops requests is not a good result. |
| **JIT/code cache and safepoints** | JFR, `-Xlog:safepoint`, and appropriate tooling | Explains outliers not caused solely by GC. |

**Do not treat the duration of an entire concurrent GC cycle as an STW pause.** For ZGC, distinguish `Pause` phases from `Allocation Stall`. For G1, parse pause events/GC causes according to the running JVM version's format. **Collectors have different log formats and event taxonomies**; comparison tools must use shared metric definitions rather than assuming one regex applies accurately to both.

### JFR and JMH

**Java Flight Recorder (JFR)** lets you observe structured JVM events and correlate them with the application timeline. Add recording to runs when comparing GC pauses, allocation stalls, CPU, monitor contention, or safepoints, while keeping **equivalent recording level and overhead** across collectors.

**JMH** is recommended for JVM microbenchmarks. It supports warm-up, measurement, forks, multiple modes, and benchmark states; you must still design workloads to avoid dead-code elimination, constant folding, measuring setup, or unrepresentative behavior. JMH **does not automatically make a benchmark trustworthy** if dataset, machine, and application factors are uncontrolled.

## 10. Statistical Analysis: Repetition, Pairing, and Not Dropping Outliers Arbitrarily

### 10.1. Three Distinct Sample Levels

- **A single operation/request**: unit for computing request latency.
- **A measurement round inside a JVM**: e.g., the five `elapsed_ms` values from `GcFairCompare`; they **can be correlated** because they share a process, heap, and JIT state.
- **An independent process fork / benchmark run**: sample unit measuring variance across JVM startups, GC schedules, and environment noise.

Do not compute confidence intervals as if 5,000 requests in a single process were fully independent across five JVM forks. Hierarchical analysis or block/process bootstrap may be needed to avoid underestimating uncertainty.

### 10.2. Distributions and Presentation

For each GC, report:

1. Number of process forks, warm-up duration, measurement duration, operation/request counts, and any excluded runs (with reason).
2. Median and p95/p99 of **application latency** with sufficiently large sample counts; throughput and error rate.
3. GC pause-event count/max/p99 per exact definition, allocation-stall events, and GC CPU.
4. CPU/RSS/container metrics, signs of throttling/OOM, and host stability.
5. Confidence intervals or dispersion **across runs**; never just a single "fastest" value.

**Do not delete an outlier just because it hurts a collector.** Outliers must be inspected alongside logs, CPU throttling, load levels, GC events, and root causes. If a run genuinely broke the fixture (checksum mismatch, OOM, dropped requests, hardware failure), document it and exclude it under a **pre-established rule**, never invent rules after seeing results.

A few percent difference on very noisy data may lack statistical support. Run more trials and discuss uncertainty; there is no fixed number of rounds that is always sufficient for every workload.

## 11. A Pragmatic, Verifiable A/B Workflow

### Step 1: Freeze the Artifact and Workload

Record commit/image digest, dependencies, dataset version, seed, checksum, DB snapshot, and request-mix script. If data changes between the G1 run and the ZGC run, the GC comparison is confounded. For distributed services, control downstream latency and state too.

### Step 2: Freeze the Hardware Budget

Record host/CPU/NUMA/OS/kernel, CPU quota & cpuset, memory limit, thread counts, and actual available headroom. If only shared Kubernetes nodes are available, treat **noisy neighbors** as a variance source and collect enough samples across paired runs.

### Step 3: Freeze the JDK/JVM

Ensure identical JDK build, `-Xms`/`-Xmx`, non-GC flags, logging/JFR levels, and startup options. For baseline tests, vary only the collector; for advanced tuning, tabulate flags per collector and keep them separate from the baseline.

### Step 4: Execute Balanced-Order Trials

An illustrative A/B sequence is **G1 → ZGC → ZGC → G1** within the same condition block; in other blocks use a reversed or randomized order. All runs must follow the same warm-up and steady-state protocol. Stop and launch a fresh JVM for each compared process fork.

### Step 5: Verify Inputs and Outputs

Verify `DATA_SUM` and `ROUND_CHECKSUM` in the sample program, served request counts, error rates, business results, and versions. If data does not match, **do not use that run's timing to score GC**.

### Step 6: Analyze Latency/Throughput + GC + Host Together

Align timelines of GC pauses, allocation stalls, safepoints, and CPU throttling with request p99. For instance, a run with high throughput that increases OOMKilled fails availability goals. A run with sub-1 ms GC pauses where CPU throttling pushes request p99 up also fails the SLO.

### Step 7: Make a Conditional Decision

State conclusions as: **"On JDK/build, hardware, CPU/RAM budget, dataset, and load X, collector Y exhibited the attached latency/throughput distributions, subject to the stated measurement limits."** Do not generalize "collector Y is always faster" to every application.

## 12. Common Mistakes in Comparison Design

| Mistake | Why is it wrong? | How to fix |
| --- | --- | --- |
| Running G1 with 10,000 requests and ZGC with 20,000 | Workload changed alongside collector | Use identical data, request count, mix, and concurrency/rate. |
| G1 with `-Xmx128m`, ZGC with `-Xmx512m` called pure GC comparison | Heap headroom also changed | Fix heap for baseline; memory tuning is a separate experiment. |
| Running G1 on a laptop, ZGC on a large server | Different hardware/JDK/OS | Use the same host or a paired design and document noise. |
| Setting only `ActiveProcessorCount` thinking it enforces CPU quota | JVM flag does not enforce OS quota | Check cgroups/CPU quota/cpuset and actual throttling. |
| Running once and taking the lowest number | Scheduling/GC/JIT noise | Warm up, use multiple forks, balance order, report distributions. |
| Seeing low GC pause p99 and claiming request p99 passes | Two different distributions | Measure end-to-end request latency separately. |
| Comparing durations of all GC log lines | Mixes STW, concurrent cycles, and nested stats | Classify events properly per collector/build. |
| Calling `System.gc()` between measurements to "clean up" | Artificially perturbs GC and differs from reality | Launch a fresh JVM per fork; define proper warm-up/cold-vs-warm. |
| Benchmarking while running backups or CI builds | CPU/IO/memory contention | Isolate the host or record/exclude noisy blocks. |
| Dropping runs with allocation stalls as "exceptions" | Those may be the exact issue under test | Investigate and report them; do not filter after seeing unfavorable data. |
| Enabling debug logs for one GC but not the other | Unequal observer overhead | Use equivalent logging/JFR policies. |
| Comparing ZGC on JDK 15 with G1 on JDK 27 and blaming GC | JDK and collector changed together | Test both GCs on the same JDK for collector comparisons; test version independently. |
| Assuming dataset sum alone proves exact data identity | Additive checksums can collide | For critical benchmarks, store fixture bytes and strong hashes. |
| Using an allocation microbenchmark to represent all services | Lacks real DB/network/traffic mix | Re-measure on a production-representative whole-application workload. |

## 13. Pre-Publication Checklist for GC Benchmarks

1. Clear **hypothesis** and **single active variable** in the baseline comparison.
2. **Artifact/JDK build/OS** recorded and used consistently.
3. Dataset version, seed, **fixture fingerprint**, record count, and distribution documented.
4. Request count, concurrency, target rate, arrival pattern, and duration fixed.
5. Object lifetime/live set, allocation rate, and retained memory described.
6. Host/CPU/RAM/NUMA, CPU quota/cpuset, and memory limits recorded.
7. `-Xms`, `-Xmx`, and JVM flags published; GC collector is the varied variable.
8. Warm-up separated, multiple process forks executed, and A/B order balanced.
9. GC logs/JFR observed alongside app-level p95/p99, throughput, and error rate.
10. CPU throttling, RSS/native memory, OOM, and environmental incidents reported.
11. Checksum validation, failed-run exclusion, and outlier handling rules defined upfront.
12. Distributions, sample sizes, uncertainty, and conclusions **bounded to the tested environment**.
13. Current JDK flags verified; no non-generational ZGC configuration removed in JDK 24.
14. If using JMH, forks/warm-ups/measurements and dead-code safeguards verified; if using a custom harness, limitations documented.

## 14. Applicable Standard References

- [Java SE 27 — Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/): GC goals, throughput, latency, and current collectors.
- [Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xms`, `-Xmx`, `-XX:+UseG1GC`, `-XX:+UseZGC`, `ActiveProcessorCount`, `-Xlog`, and GC ergonomics.
- [Java SE 24 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): concurrent operation, headroom, low pauses, generational ZGC.
- [JEP 377 — ZGC Production](https://openjdk.org/jeps/377): ZGC became a production feature in Java 15.
- [JEP 490 — Remove the Non-Generational Mode of ZGC](https://openjdk.org/jeps/490): only generational ZGC remains starting in JDK 24.
- [OpenJDK — JMH Java Microbenchmark Harness](https://github.com/openjdk/jmh): current tool for designing JVM microbenchmarks with warm-up/measurement/forks.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, CPU throttling, and memory enforcement.
- [Linux kernel — Control Group v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html): CPU quota, `cpu.stat`, and memory accounting.

**Conclusion:** GC measurement results are only meaningful when **data, hardware, JDK, heap, CPU/memory budgets, load profile, and measurement methodology** are held constant or explicitly disclosed. Use checksum-verified fixtures to validate workloads, compare **multiple JVM runs** in balanced order, and examine **application latency/throughput, GC pauses, allocation stalls, RSS, and CPU throttling** together. A single run where G1 is faster than ZGC—or vice versa—is not proof for choosing a production collector.
