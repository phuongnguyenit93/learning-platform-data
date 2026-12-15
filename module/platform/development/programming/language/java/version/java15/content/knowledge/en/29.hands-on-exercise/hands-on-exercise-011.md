# Comparing Garbage Collectors with a Reproducible Workload

This **Hands-on** exercise guides you through designing and running an experiment to compare Java garbage collectors (GCs). Using the **same program, seed, allocation volume, heap limits, and JDK version**, we vary only the garbage collector and compare **job completion time, GC pauses, and latency-target responsiveness**.

The experiment runs on **JDK 17+**, fitting both Java 15 study and modern Java maintenance. The example tests three collectors currently supported in HotSpot: **G1**, **ZGC**, and **Parallel GC**. Depending on the JDK distribution, you may also test **Shenandoah**. Distinguish stable concepts from version-specific details: starting in **JDK 24**, ZGC supports **generational mode only**; do not use flags from older JDK guides that switch between non-generational and generational modes.

> This scenario is a **measurement and analysis exercise**, not a universal GC ranking for all systems. Even identical logical work shows timing variance from JIT compilation, OS scheduling, CPU core count, CPU throttling, memory state, and background load. Choose a production collector only after measuring **SLO latency, throughput, and resource cost** on a representative workload.

## 1. What You Need to Know Before Measuring

### 1.1. What Problem Does GC Solve?

Objects still **reachable** from GC roots form the live data set (*live set*); unreachable objects can be reclaimed by the JVM. An application continuously allocating short-lived objects while retaining a modest live set creates very different pressure from one with low allocation rates but a huge live set.

GC work can execute in several ways:

- **Stop-the-world (STW)**: pauses application threads to complete a GC phase. These are the observable **GC pauses**.
- **Concurrent**: performs part of GC work while application threads keep running. Concurrent phases **consume CPU and memory bandwidth** even without long pauses.
- **Parallel**: uses multiple GC worker threads to finish collection faster; "parallel" and "concurrent" are not synonymous. A single collector can use both across different phases.

Therefore, **short pauses do not automatically imply high throughput**: a collector may rarely pause the app while spending substantial background CPU. Conversely, a collector with low total elapsed time may still incur individual pauses exceeding a service's latency target.

### 1.2. Three Collectors to Compare

| Collector | HotSpot Flag | Current Characteristics | When Worth Testing |
| --- | --- | --- | --- |
| **G1** | `-XX:+UseG1GC` | Default collector on common HotSpot server environments; generational, region-based heap balancing pauses and throughput | Good starting point for many applications |
| **ZGC** | `-XX:+UseZGC` | Prioritizes **very short pauses**, heavily concurrent; generational in JDK 24+ | Latency-sensitive services, evaluating CPU and heap headroom |
| **Parallel GC** | `-XX:+UseParallelGC` | Throughput-oriented using multiple GC threads; collection phases cause STW pauses | Batch/compute jobs prioritizing total completed work |
| **Shenandoah** (JDK build dependent) | `-XX:+UseShenandoahGC` | Concurrent low-pause collector; availability and options depend on JDK distribution | Additional option when supported by the runtime |

None of these options holds an **immutable ranking**. Nor should you judge collectors by raw "GC count": a G1 collection and a ZGC cycle have completely different phase structures.

### 1.3. Five Metric Groups

| Metric | Meaning | Interpretation Notes |
| --- | --- | --- |
| **Application elapsed time** | Wall-clock time to complete a fixed number of work rounds | Influenced by JIT, GC, CPU scheduling, logging I/O |
| **GC pause p50/p95/p99/max** | Percentiles of **each observed STW pause event** | **Not** the same as HTTP request p95/p99 |
| **Total recorded pause time** | Sum of logged STW pauses in the measurement window | Does not capture concurrent GC CPU cost |
| **Allocation rate / live set** | Objects allocated per second and retained live data | Identical rounds running at different speeds yield different per-second allocation rates |
| **Heap, native memory, CPU/RSS** | Process/host resource consumption | `-Xmx` caps Java heap only, **not total RSS** |

Before running, define **real goals**. A transaction service might need p99 request latency below a threshold, whereas a batch job needs to finish a record count before a deadline. Never pick a GC based solely on an attractive "average pause" figure.

## 2. Designing a Reproducible Workload

### 2.1. Hypotheses and Variables

Testable hypotheses:

1. With the same seed and iteration count, the **checksum** must be identical across collectors: the program performed identical logical work.
2. Under identical heap limits, collectors can exhibit **different GC pause counts, durations**, and total elapsed times.
3. Increasing the **live set** or **allocation rate** can change runtime/pause conclusions—which is why multiple workloads are needed rather than a single benchmark.

**Controlled variables:** same JDK binary/build and architecture, same host/cgroup, CPU configuration, `-Xms`, `-Xmx`, source/class files, seed, round count, logging configuration, background load, and iteration count. **Experimental variable:** a single `-XX:+Use...GC` flag.

### 2.2. How Many Objects Does the Workload Allocate?

Inside each `phase` call:

- Allocate **256 `byte[]` arrays x 256 KiB ≈ 64 MiB** retained in `retained`. This is an **intentional live set**.
- Allocate one **64 KiB array per loop round**, storing it in a **16-slot ring** so older arrays are continuously replaced and become collectible.
- Every **64 rounds**, replace one **256 KiB** `retained` array to simulate long-lived data with gradual turnover.
- Use `SplittableRandom` with a fixed seed, touch array bytes, and accumulate `checksum` so the compiler/JIT cannot optimize away the loop as dead code.
- Run a `WARMUP` phase first, then a `MEASURE` phase—both in a **separate JVM per collector**.

Over **200,000 MEASURE rounds**, the requested byte-array payload totals approximately:

~~~text
Initial live set       = 256 x 256 KiB        =    64.00 MiB
Temporary allocations  = 200000 x 64 KiB      = 12500.00 MiB
Replaced retained      = 3125 x 256 KiB       =   781.25 MiB
Total byte-array payload ≈                      13345.25 MiB
~~~

`allocatedMiB` represents the **theoretical array payload requested**, excluding object headers/alignment, auxiliary objects, and JVM internal allocations. It is **not** the number of MiB simultaneously resident on the heap: short-lived arrays are collected and heap space is reused repeatedly.

Never call `System.gc()` to "force" identical collection counts. Collection timing is the collector's decision; forcing GC events distorts the very behavior being compared.

## 3. Hands-on Program: `GcLoad.java`

Create an empty lab directory, then create **`GcLoad.java`** with the full code below. It compiles standalone on Java 17+ with no external dependencies.

~~~java
import java.lang.management.ManagementFactory;
import java.util.Locale;
import java.util.SplittableRandom;

public final class GcLoad {
    private static final int LIVE_SLOTS = 256;
    private static final int LIVE_BYTES = 256 * 1024;
    private static final int TEMP_BYTES = 64 * 1024;
    private static final int RING_SLOTS = 16;

    // Ensure loop results have an observable effect.
    private static volatile long sink;

    private static void phase(String name, int rounds, long seed) {
        byte[][] retained = new byte[LIVE_SLOTS][];
        for (int i = 0; i < retained.length; i++) {
            byte[] block = new byte[LIVE_BYTES];
            block[0] = (byte) i;
            retained[i] = block;
        }

        byte[][] ring = new byte[RING_SLOTS][];
        SplittableRandom random = new SplittableRandom(seed);
        long checksum = 0;

        // Uptime helps filter GC logs strictly to the MEASURE window.
        long startUptime = ManagementFactory.getRuntimeMXBean().getUptime();
        long start = System.nanoTime();

        for (int i = 0; i < rounds; i++) {
            byte[] temporary = new byte[TEMP_BYTES];
            temporary[0] = (byte) random.nextInt(256);
            temporary[temporary.length - 1] = (byte) i;

            int ringSlot = i % RING_SLOTS;
            if (ring[ringSlot] != null) {
                checksum += Byte.toUnsignedInt(ring[ringSlot][0]);
            }
            ring[ringSlot] = temporary;

            // Simulate a live set with gradual churn.
            if ((i & 63) == 0) {
                int liveSlot = random.nextInt(LIVE_SLOTS);
                byte[] replacement = new byte[LIVE_BYTES];
                replacement[0] = (byte) liveSlot;
                retained[liveSlot] = replacement;
            }

            checksum += Byte.toUnsignedInt(temporary[0]);
        }

        // Read both retained and ring at the end of the phase.
        for (byte[] block : retained) {
            checksum += Byte.toUnsignedInt(block[0]);
        }
        for (byte[] block : ring) {
            if (block != null) {
                checksum += Byte.toUnsignedInt(block[0]);
            }
        }

        long elapsedNanos = System.nanoTime() - start;
        long endUptime = ManagementFactory.getRuntimeMXBean().getUptime();
        sink = checksum;

        double allocatedMiB =
                ((double) LIVE_SLOTS * LIVE_BYTES
                        + (double) rounds * TEMP_BYTES
                        + (double) ((rounds + 63) / 64) * LIVE_BYTES)
                        / (1024.0 * 1024.0);

        System.out.printf(Locale.ROOT,
                "%s rounds=%d allocatedMiB=%.1f elapsedMs=%.3f"
                        + " checksum=%d uptimeMs=%d..%d%n",
                name, rounds, allocatedMiB,
                elapsedNanos / 1_000_000.0,
                sink, startUptime, endUptime);
    }

    public static void main(String[] args) {
        int rounds = args.length == 0
                ? 200_000
                : Integer.parseInt(args[0]);

        if (rounds < 1) {
            throw new IllegalArgumentException(
                    "rounds must be positive");
        }

        phase("WARMUP", 4_000, 20261108L);
        phase("MEASURE", rounds, 20261108L);
    }
}
~~~

Compile:

~~~bash
java -version
javac -version
javac --release 17 GcLoad.java
~~~

Test run without specifying a collector:

~~~bash
java -Xms512m -Xmx512m GcLoad 200000
~~~

Structured output:

~~~text
WARMUP rounds=4000 allocatedMiB=329.8 elapsedMs=... checksum=1037174 uptimeMs=.....
MEASURE rounds=200000 allocatedMiB=13345.3 elapsedMs=... checksum=51105704 uptimeMs=.....
~~~

**`elapsedMs` and `uptimeMs` are dynamic measurements** that vary by JVM/host; `...` above merely indicates numbers read from an actual run, **not fixed stdout**. Conversely, with the exact code and round count above, `rounds`, `allocatedMiB`, and `checksum` are deterministic. All three collectors must yield `MEASURE checksum=51105704`. If checksums differ, check source, class files, and arguments before comparing performance.

**Design explanation:**

- Each collector runs in its own JVM. You cannot swap collectors inside a live JVM and treat it as a valid comparison.
- `retained` and `ring` maintain strong reference paths during the phase, while replaced arrays become garbage. We do not assume an exact instant when GC reclaims them.
- `volatile sink`, checksum accumulation, and final array reads make the work observable. This remains a synthetic workload and does not replace real application benchmarks.
- `System.nanoTime()` measures **elapsed duration**, not wall-clock timestamps.
- The warmup phase is only a **minimal warmup** and does not guarantee full JIT compilation, page-fault settling, and collector heuristic stabilization. Real measurements require multiple JVM forks.

## 4. Running the Same Workload Under Each Collector

From the **directory containing `GcLoad.class`**, with enough RAM for a 512 MiB heap plus native regions, run **each process sequentially**. These commands work in both Bash and PowerShell; separate log filenames prevent overwriting.

### 4.1. G1

~~~bash
java -Xms512m -Xmx512m -XX:+UseG1GC "-Xlog:gc*:file=g1-gc.log:uptime,level,tags" GcLoad 200000
~~~

### 4.2. ZGC

~~~bash
java -Xms512m -Xmx512m -XX:+UseZGC "-Xlog:gc*:file=zgc-gc.log:uptime,level,tags" GcLoad 200000
~~~

### 4.3. Parallel GC

~~~bash
java -Xms512m -Xmx512m -XX:+UseParallelGC "-Xlog:gc*:file=parallel-gc.log:uptime,level,tags" GcLoad 200000
~~~

Meaning of the flags:

- `-Xms512m -Xmx512m`: sets identical **initial and maximum Java heap** across runs to reduce heap-resizing differences. It does not mean process RSS will be identical across JVMs.
- `-XX:+UseG1GC`, `-XX:+UseZGC`, `-XX:+UseParallelGC`: selects one GC at JVM startup. Specify **only one** collector per run.
- `-Xlog:gc*:file=...:uptime,level,tags`: enables **Unified JVM Logging**, writing GC activity and sub-phases to a file with uptime, level, and tags. Line format/details vary slightly by JDK.

Use only one collector per run; never pass conflicting GC flags to the same JVM. On JDK 24+, **do not add `ZGenerational` flags**: non-generational ZGC has been removed.

If the JVM reports **"Unrecognized VM option"** or the collector is absent from your build: record the error and `java -version` output rather than forcing flags from another runtime. For Shenandoah, check availability via `java -XX:+UseShenandoahGC -version` before adding it to extended runs.

### 4.4. Verifying Equivalence Before Comparing Speed

From each stdout, confirm:

1. `MEASURE rounds=200000` in all three.
2. `allocatedMiB=13345.3` in all three.
3. `checksum=51105704` in all three.
4. Each corresponding GC log file exists and is non-empty, and each command exited with code `0`.
5. Same JVM binary, machine, heap, and no heavy interfering background jobs.

If any run throws `OutOfMemoryError`, its timing is **invalid** for normal completion comparisons. When resizing the heap, apply the **same heap size** to all collectors and rerun from scratch, verifying that live set and throughput meet goals.

## 5. Isolating the MEASURE Window in GC Logs

Logs include JVM startup and **WARMUP**. Summing every event from the top of the file mixes pre-measurement work into the results.

`GcLoad` outputs two `uptimeMs` markers, e.g. from an actual run:

~~~text
MEASURE rounds=200000 allocatedMiB=13345.3 elapsedMs=818.082 checksum=51105704 uptimeMs=137..956
~~~

Meaning: measurement began near **137 ms** and ended near **956 ms** since JVM start. A log line tagged `[0.500s]` lies inside the window; `[0.100s]` lies before it. Both bounds come from `RuntimeMXBean.getUptime()` with millisecond granularity, so events right on the **window boundary** are approximate.

Typical HotSpot GC log lines look like:

~~~text
[0.500s][info][gc] GC(7) Pause Young (...) ... 2.123ms
[0.600s][info][gc,phases] GC(9) Pause Mark Start 0.017ms
~~~

These two lines illustrate **format**, not mandatory output for every collector/JDK. Phase names differ: G1 commonly logs "Pause Young" and "Pause Remark", whereas ZGC logs multiple brief phase pauses. **A "GC cycle completed" line is not an STW pause.** Avoid adding concurrent cycle durations into "total pause".

## 6. A Small Tool to Compute Pause p50, p95, and Max

For reproducible log summaries without installing external libraries, create **`GcLogStats.java`**. It reads a **Unified GC Log** decorated with `uptime,level,tags` as configured above, matches lines containing `GC(...) Pause` and a `ms` duration, and filters to the MEASURE window.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class GcLogStats {
    private static final Pattern UPTIME =
            Pattern.compile("^\\[([0-9]+(?:\\.[0-9]+)?)s\\]");
    private static final Pattern PAUSE =
            Pattern.compile("\\bPause\\b.*\\s([0-9]+(?:\\.[0-9]+)?)ms\\s*$");

    private static double percentile(
            List<Double> sorted, double fraction) {
        int index = Math.max(0,
                (int) Math.ceil(fraction * sorted.size()) - 1);
        return sorted.get(index);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "usage: java GcLogStats log-file"
                            + " startUptimeMs endUptimeMs");
        }

        double startSeconds = Double.parseDouble(args[1]) / 1000.0;
        double endSeconds = Double.parseDouble(args[2]) / 1000.0;
        List<Double> pauses = new ArrayList<>();

        for (String line : Files.readAllLines(Path.of(args[0]))) {
            if (!line.contains(" GC(")
                    || !line.contains(" Pause ")) {
                continue;
            }

            Matcher uptime = UPTIME.matcher(line);
            Matcher pause = PAUSE.matcher(line);
            if (uptime.find() && pause.find()) {
                double when = Double.parseDouble(uptime.group(1));
                if (when >= startSeconds && when <= endSeconds) {
                    pauses.add(Double.parseDouble(pause.group(1)));
                }
            }
        }

        if (pauses.isEmpty()) {
            System.out.println(
                    "No completed GC pauses in selected window");
            return;
        }

        Collections.sort(pauses);
        double totalMs = pauses.stream()
                .mapToDouble(Double::doubleValue)
                .sum();

        System.out.printf(Locale.ROOT,
                "pauses=%d totalMs=%.3f"
                        + " p50Ms=%.3f p95Ms=%.3f maxMs=%.3f%n",
                pauses.size(),
                totalMs,
                percentile(pauses, 0.50),
                percentile(pauses, 0.95),
                pauses.get(pauses.size() - 1));
    }
}
~~~

Compile:

~~~bash
javac --release 17 GcLogStats.java
~~~

For the **exact reference G1 run** above with `uptimeMs=137..956`, invoke:

~~~bash
java GcLogStats g1-gc.log 137 956
~~~

Result observed on the reference run:

~~~text
pauses=71 totalMs=160.194 p50Ms=2.526 p95Ms=3.001 maxMs=5.274
~~~

**In your own run, replace `137` and `956` with the bounds printed on your G1 stdout.** For ZGC and Parallel GC, pass their respective log files and the uptime bounds from **each corresponding process**; never reuse G1's uptime bounds for another JVM.

This parser targets the **exact GC log format and level** configured here; the regex is not a stable cross-JDK log API. If you get `"No completed GC pauses"`, inspect sample log lines to check uptime window, tags, and unit formatting; the run may be too short, GC may not have paused during the window, or your JDK may format logs differently. **Never treat zero pauses as proof that GC had zero cost.** For production analysis, consider dedicated tooling or Java Flight Recorder (JFR) GC events correlated with Unified Logging.

Percentile calculation uses **nearest-rank** over the sorted pause list: p95 picks element `ceil(0.95 x pause_count)` (1-based). With small sample sizes, p95 is noisy; examine max and sample count as well.

## 7. A Verified Sample Run: Reading the Results Properly

One execution on **OpenJDK 24**, using `GcLoad` and `GcLogStats` compiled with `javac --release 17` for **200,000 rounds and 512 MiB heap**, yielded the following. Numbers represent **a single host observation in one run** and must not be used as predictions for other machines:

| Collector | `MEASURE elapsedMs` | Pause Events | Total Pause (ms) | p95 Pause (ms) | Max Pause (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| G1 | 818.082 | 71 | 160.194 | 3.001 | 5.274 |
| ZGC | 1375.699 | 220 | 3.908 | 0.027 | 0.041 |
| Parallel GC | 1026.711 | 96 | 152.007 | 2.175 | 8.290 |

**All three runs produced checksum `51105704`.** Allocated payload was `13345.3 MiB` in every MEASURE phase.

What can be concluded from **this data alone**:

- **ZGC had shorter STW pauses in this run**, at the cost of higher total elapsed time. Concurrent GC work does not show up in total STW pause time.
- **G1 finished fastest in this run**. That **does not** prove G1 always beats Parallel GC in throughput: sub-second to few-second benchmarks are highly sensitive to JIT, CPU, and logging overhead.
- **ZGC's higher pause count** does not mean worse GC: ZGC's STW phases are tiny and structured differently from G1/Parallel. Compare pause distributions and real application latency rather than raw event counts.
- **Total pause should not be subtracted from `elapsedMs` and labeled "application execution time"**. Concurrent GC consumes CPU concurrently, and JIT plus other JVM work also affect elapsed time.

Do not declare a "best" collector from this single table. On an HTTP service, measure **p95/p99 request latency under load**, request/s throughput, error rate, and CPU/RSS across each collector.

## 8. Multi-Run Measurement Workflow to Reduce Noise

### 8.1. Run at Least Several JVM Forks per Collector

Valid comparisons require multiple **independent** runs, not just calling `GcLoad.main` repeatedly inside one JVM. Aim for **5–10 forks** per collector to capture variance; increase `rounds` if MEASURE is too short relative to startup and JIT warmup.

**PowerShell** example running G1 across five separate JVMs with individual log files:

~~~powershell
1..5 | ForEach-Object {
    java -Xms512m -Xmx512m -XX:+UseG1GC "-Xlog:gc*:file=g1-$_.log:uptime,level,tags" GcLoad 200000
}
~~~

Repeat for ZGC and Parallel using distinct log names. On Bash, the equivalent loop is:

~~~bash
for i in 1 2 3 4 5; do
  java -Xms512m -Xmx512m -XX:+UseG1GC "-Xlog:gc*:file=g1-$i.log:uptime,level,tags" GcLoad 200000
done
~~~

Record **every MEASURE line and log file** under a consistent run ID. Rotate collector order across rounds (e.g., G1 -> ZGC -> Parallel; then Parallel -> G1 -> ZGC) to reduce bias from CPU thermals, caches, and background activity. Never run measured JVMs **concurrently** when comparing standalone performance on shared hardware.

### 8.2. Recording and Summarizing Data

For every fork, record at minimum: collector, JDK build, OS, CPU/memory limits, `rounds`, `Xms/Xmx`, checksum, `elapsedMs`, pause count, p95/max pause, any JVM errors, and log file path. Compute the **median `elapsedMs`** across forks and inspect dispersion (min/max or interquartile range).

To get closer to production behavior:

- Use workloads with **concurrency, request/response patterns, read/write ratios, object sizes, and live sets** mirroring the real application.
- Measure **client-side tail latency**; GC pause p99 and response-time p99 are not equivalent.
- Track application and GC CPU time, RSS/native memory, throughput, allocation rate, and error rate. G1 and ZGC have different concurrent-GC CPU footprints.
- Consider final throughput runs **without verbose GC logging**; high-volume logging adds varying overhead across collectors. Keep GC-logged runs for diagnostics.
- Extend MEASURE and warmup durations to fit service characteristics. Never treat this short synthetic workload as a substitute for a properly engineered benchmark suite.

### 8.3. JVM Options Not to Tune Prematurely

When starting comparisons, **keep collectors at their default heuristics**, fixing only heap and workload. Avoid tweaking `-XX:MaxGCPauseMillis`, worker thread counts, generation sizing, region sizes, or other tuning flags before gathering root-cause evidence.

If the live set is too large relative to `-Xmx`, concurrent collectors like ZGC need **headroom** to sustain allocations during collection. Testing with only 512 MiB heap can expose resource starvation unrepresentative of RAM-rich production deployments. Before drawing conclusions, repeat measurements at a larger heap size **applied equally to all three collectors**.

## 9. Follow-Up Experiments: Change One Variable at a Time

### Experiment A — Increase Heap

Rerun the same seed and rounds with `-Xms1g -Xmx1g` across all three collectors (assuming sufficient host RAM). Observe GC frequency, pauses, and elapsed time. **Hypothesis**: extra heap can reduce GC pressure, especially for concurrent collectors; verify by measuring rather than assuming it is always better.

### Experiment B — Increase Live Set

Change `LIVE_SLOTS` from `256` to `768` in `GcLoad.java`, **recompile**, and run all three collectors with an appropriate heap. Initial live payload rises to roughly `192 MiB`. Compare against the 64 MiB baseline to see retention effects; do not reuse the old code's checksum to validate the modified workload.

### Experiment C — Increase Allocation Rate

Raise `rounds` from `200000` to `500000` for all collectors while keeping `LIVE_SLOTS` constant. Rounds and total allocated payload grow, yet **the new target checksum must still match across all three**. Watch log sizes and runtimes so logs stay manageable and runs are not too brief.

### Experiment D — Latency-Bounded Workload

Add a request-issuing thread or timed worker alongside a background allocation thread, then measure the **client-side request latency histogram**. A collector with low p95 GC pauses may not yield the best p99 request latency if concurrent GC contends for CPU. Never treat single-threaded loop `elapsedMs` as request latency.

### Experiment E — Include Shenandoah When Available

Add `-XX:+UseShenandoahGC` only if **your current JDK build supports it**, keeping source, heap, seed, rounds, and measurement identical. Consult your distribution's JVM docs before tuning specialized modes.

## 10. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Comparing G1 on one JDK against ZGC on another | Mixes JVM/JIT/API changes with collector differences | Use identical JDK binary/build and base flags |
| Ignoring checksum verification | Runs might not have done the same work | Assert identical `rounds` and checksums |
| Measuring only a single run | Skewed by JIT, OS scheduling, CPU throttling | Multiple forks, median, and dispersion |
| Including WARMUP logs in MEASURE | Distorts total pause and p95 for the measured phase | Filter strictly by each JVM's `uptimeMs` |
| Equating raw "GC count" across collectors | Compares structurally incompatible events/cycles | Account for collector design; compare pauses and app latency |
| Treating total pause as total GC overhead | Ignores concurrent CPU and memory-bandwidth cost | Measure CPU, wall time, request throughput, RSS |
| Treating `-Xmx` as total process RAM cap | Overlooks native, Metaspace, code cache, threads | Monitor RSS and native memory |
| Seeing zero pauses in window and concluding zero GC cost | Window too short or parser missed log lines | Inspect logs, duration, JFR, and measurement window |
| Passing deprecated/removed GC flags | JVM fails to start or behaves unexpectedly | Read docs for your exact JDK; use current flags |
| Changing heap or tuning flags for one collector only | Breaks single-variable controlled experiment | Keep heap and baseline flags identical first; tune individually later |
| Writing huge logs on slow storage | Logging becomes a sizable share of elapsed time | Test throughput without verbose logs; keep logged runs for diagnostics |
| Extrapolating synthetic `byte[]` runs to web-service speed | Misses object graphs, allocations, concurrency, I/O, and real latency | Build an app-representative workload and measure against SLOs |

## 11. Self-Check Questions

1. Why is **matching checksum** necessary yet **insufficient** to prove a fair benchmark?  
   *Hint:* checksum verifies logical work, while CPU/JDK/JIT, config, logging overhead, and host load can still differ.
2. If ZGC shows the lowest p95 GC pause yet the highest `elapsedMs`, is that a bug?  
   *Hint:* not necessarily; concurrent GC cost and latency vs. throughput trade-offs differ.
3. Why must uptime bounds come from **each process's** stdout rather than reusing G1's numbers for ZGC?  
   *Hint:* uptime is measured from each individual JVM's startup.
4. Does `allocatedMiB=13345.3` mean the process used 13 GiB of RAM at once?  
   *Hint:* no; it is cumulative payload allocated over time inside a reusable heap.
5. Is a collector with three times as many "Pause" events necessarily worse?  
   *Hint:* no; inspect **individual pause durations**, phase structure, and application-level metrics.
6. Why does low p99 GC pause not guarantee low **p99 HTTP response time**?  
   *Hint:* requests also face queueing, CPU contention, I/O, locks, databases, and other delays.

## 12. Current Authoritative References

- [Oracle JDK 25 — HotSpot Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/index.html)
- [Oracle JDK 25 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html)
- [Oracle JDK 25 — G1 Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html)
- [Oracle JDK 24 — ZGC: generational and removal of `ZGenerational`](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html)
- [Oracle JDK 25 — `java` command, Unified JVM Logging `-Xlog`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [OpenJDK — JEP 439: Generational ZGC](https://openjdk.org/jeps/439)
- [OpenJDK — JEP 474: ZGC Generational Mode by Default](https://openjdk.org/jeps/474)
- [OpenJDK — JEP 490: Remove ZGC Non-Generational Mode](https://openjdk.org/jeps/490)
- [OpenJDK — JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521)
