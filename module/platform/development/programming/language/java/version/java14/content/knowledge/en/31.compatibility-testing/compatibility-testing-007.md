# Measuring JFR Overhead and JVM Option Impact on Representative Workloads (Java 14+)

> **Goal:** learn how to design a fair measurement comparing **JFR off**, **JFR `default`**, **JFR `profile`**, and a changed JVM configuration; verify result correctness, collect CPU/GC/latency/throughput metrics, and analyze measurement noise. The guide uses currently supported JDK 17+ tools: `java -XX:StartFlightRecording`, `jcmd JFR.*`, `jfr summary/print`, and the `GarbageCollectorMXBean` API. Examples were compiled, executed, and produced `.jfr` files on OpenJDK 24. **Do not use legacy commercial JFR unlock flags or obsolete practices.**

## 1. Why measure JFR cost instead of trusting a fixed percentage?

**Java Flight Recorder (JFR)** records runtime events such as GC, allocations, CPU load, thread scheduling, lock contention, and I/O. Recording data incurs CPU, memory buffering, and file I/O costs; the act of observing can alter the observed system (*observer effect*).

Oracle describes the `default.jfc` configuration as typically low-overhead and designed for continuous recording; `profile.jfc` captures more data, useful for profiling while potentially adding overhead. Documentation cites typical low overhead for many applications, **not a speed guarantee or upper bound for every workload**. Only an experiment with representative data and conditions answers how much JFR costs on your application.

Reasons results vary:

- Event emission rates, thresholds/periods, stack traces, and custom events; denser profiling can cost more.
- CPU-bound, allocation-heavy, network-bound, or lock-contention-heavy applications experience different overhead.
- How JFR is used: enabled at startup, attached to a warm JVM, periodic dumps, disk buffering, slow vs fast storage.
- Heap size, GC, thread count, JDK vendor/build, CPU quota/cgroups, filesystem, container/VM.
- Whether the metric measures **in-application processing time** or **total process wall time from start to exit**.

**Do not conclude “JFR is always under 1%”** merely because documentation quotes a typical number, and do not conclude it adds huge overhead based on a single 30 ms loop.

## 2. What counts as a representative workload for compatibility testing?

A meaningful measurement must mirror real activity: the mix of HTTP request types, database operations, batch jobs, cache hits/misses, payload sizes, concurrency, throughput, and external dependencies. A pure CPU loop is only a demo to verify measurement syntax.

| Component | How to keep controlled |
|---|---|
| Application code | Same build, commit, dependencies, and identical input/dataset |
| Machine/VM/container | Same vCPU, quota, RAM, storage, network, and limits |
| JDK | Same vendor, version/build, OS/architecture |
| JVM flags | Same GC, heap, JIT, logging; varying only the factor under test |
| Input load | Same request mix, concurrency, records/s, payload, warm cache |
| Timing | Separate warmup, sufficient duration, fixed timestamps and window |
| Noise | Avoid background jobs; monitor throttling, thermals, and I/O contention |
| Correctness | Checksums/response correctness, error rates, and timeouts always verified |

Measuring only average CPU or throughput is not enough. For a real service, collect **p50/p95/p99 latency**, request errors, throughput, CPU utilization/time, GC pauses, allocation rate, heap/RSS, and throttling levels. When `.jfr` files are produced, also record event counts/types, recording size, and dump duration.

**For short-lived CLIs**, total startup/shutdown time matters heavily. **For long-running services**, steady-state latency and throughput usually matter more than startup; measure both views separately.

## 3. Designing an unconfounded experiment matrix

| Case | JFR | Fixed/varied JVM flags | Question answered |
|---|---|---|---|
| **A: off** | No active recording | `-Xms256m -Xmx256m -XX:+UseG1GC` | Baseline |
| **B: default** | `settings=default` | Identical to A | How much overhead does default JFR add? |
| **C: profile** | `settings=profile` | Identical to A | How does denser profiling affect performance? |
| **D: heap128** | Off | `-Xms128m -Xmx128m -XX:+UseG1GC` | How do two different heap-size configs compare? |

Comparing **B/A** or **C/A** isolates the JFR factor. Comparing **D/A** evaluates the impact of **a 128 MB vs 256 MB heap-size configuration**—since both `-Xms` and `-Xmx` changed, do not describe this as testing a single *flag* alone. Never compare C directly with D and attribute the difference solely to JFR.

You can expand into a **2 × 2** experiment (heap 128/256 × JFR off/on) when *interaction effects* must be measured, keeping the matrix and analysis explicit rather than mixing variables haphazardly.

Run at least **several independent iterations per case**, e.g., 5–10 rounds, with proper warmup, alternating A–B–C–D then D–C–B–A to counter ordering bias. If variance is high, gather more samples and report spread/confidence; never cherry-pick the best run to advertise a single overhead percentage.

## 4. Enabling/disabling JFR properly on modern JDKs

Java Flight Recorder is built into standard JDKs without needing `-XX:+UnlockCommercialFeatures` or `-XX:+FlightRecorder` from very old Java documentation. The commands below are **Bash examples**, where `service.jar` must be replaced with a real artifact.

```bash
# A: same JVM, no JFR recording running
java -Xms256m -Xmx256m -XX:+UseG1GC -jar service.jar

# B: default recording; writes file on normal JVM exit
java -Xms256m -Xmx256m -XX:+UseG1GC \
  -XX:StartFlightRecording=filename=default.jfr,dumponexit=true,settings=default \
  -jar service.jar

# C: profile recording (no change to JVM heap/GC)
java -Xms256m -Xmx256m -XX:+UseG1GC \
  -XX:StartFlightRecording=filename=profile.jfr,dumponexit=true,settings=profile \
  -jar service.jar
```

`settings=default` and `settings=profile` select standard presets from `JAVA_HOME/lib/jfr`. `filename=...` and `dumponexit=true` determine the output recording path when the JVM exits cleanly. Ensure directory write permissions, sufficient disk space, secure `.jfr` storage, and **verify the file exists** rather than trusting startup logs alone.

For a running server, open a recording for a **measurement window** using `jcmd`:

```bash
jcmd -l
jcmd 12345 JFR.check
jcmd 12345 JFR.start name=load-sample settings=default
# Drive representative load and collect metrics within the same window.
jcmd 12345 JFR.dump name=load-sample filename=load-sample.jfr
jcmd 12345 JFR.stop name=load-sample
jcmd 12345 JFR.check
```

`12345` is only an example PID: substitute the real PID. `JFR.dump` writes a snapshot **without stopping the recording**; `JFR.stop` stops it. `jcmd` requires attach permissions and the right PID namespace inside containers.

When measuring steady-state **JFR recording** overhead, do not enable `profile` only after warmup in case C while enabling `default` from startup in case B without accounting for the difference; align the observation window. When evaluating **periodic file dumps**, include scheduled disk I/O/dumps matching production cadence.

Inspect JFR files afterward with current tools:

```bash
jfr summary default.jfr
jfr summary profile.jfr
jfr print --events jdk.CPULoad,jdk.GarbageCollection default.jfr
jfr view default.jfr
```

`jfr summary` reports event types, counts, and size; `jfr print` displays captured events; `jfr view` provides summary views. **Never run `jfr summary` inside the timed benchmark region**, because it also consumes CPU and I/O. An event's absence can mean it was disabled, filtered by threshold, sampled out, or the recording was too short—**not necessarily** that the phenomenon never occurred.

## 5. Runnable Java 17+ program to test the workflow

This is a **synthetic workload** mixing CPU work and allocations, retaining 64 byte arrays, using a `volatile` field so the JIT cannot simply eliminate all work, and computing a checksum to catch misbehaving runs. It demonstrates measurement mechanics, **not** a substitute for a specific HTTP/DB/CI application.

Save the code below as **`JfrCostWorkload.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.Locale;

public final class JfrCostWorkload {
    private static volatile Object escape;

    private static long work(int iterations, int blockBytes) {
        byte[][] ring = new byte[64][];
        long checksum = 0L;
        for (int i = 0; i < iterations; i++) {
            byte[] block = new byte[blockBytes];
            long x = i + 1L;
            for (int j = 0; j < 64; j++) {
                x ^= x << 13;
                x ^= x >>> 7;
                x ^= x << 17;
            }
            block[0] = (byte) x;
            block[blockBytes - 1] = (byte) (x >>> 8);
            ring[i & 63] = block;
            checksum += (block[0] & 255L) +
                        257L * (block[blockBytes - 1] & 255L);
        }
        escape = ring;
        return checksum;
    }

    private static long gcCount() {
        long sum = 0L;
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long count = gc.getCollectionCount();
            if (count >= 0L) {
                sum += count;
            }
        }
        return sum;
    }

    public static void main(String[] args) {
        int iterations = Integer.parseInt(args[0]);
        int blockBytes = Integer.parseInt(args[1]);
        if (iterations <= 0 || blockBytes < 2) {
            throw new IllegalArgumentException(
                "iterations > 0 and blockBytes >= 2 required");
        }

        for (int i = 0; i < 3; i++) {
            work(Math.min(iterations, 20_000), blockBytes);
        }
        long before = gcCount();
        long started = System.nanoTime();
        long checksum = work(iterations, blockBytes);
        long elapsedNanos = System.nanoTime() - started;
        long collections = gcCount() - before;

        System.out.println("iterations=" + iterations);
        System.out.println("blockBytes=" + blockBytes);
        System.out.println("checksum=" + checksum);
        System.out.println("gcCollections=" + collections);
        System.out.printf(Locale.ROOT, "elapsedMs=%.3f%n",
            elapsedNanos / 1_000_000.0);
        System.out.printf(Locale.ROOT, "operationsPerSecond=%.1f%n",
            iterations * 1_000_000_000.0 / elapsedNanos);
    }
```

Compile:

```bash
javac -encoding UTF-8 JfrCostWorkload.java
java -Xms128m -Xmx128m -XX:+UseG1GC JfrCostWorkload 250000 2048
```

These three output fields were verified **verbatim** on OpenJDK 24 with the smoke test command:

```text
iterations=250000
blockBytes=2048
checksum=8223925148
```

The program also prints `gcCollections=...`, `elapsedMs=...`, and `operationsPerSecond=...` with runtime numbers; **those numbers vary by machine and run**, so there is no single “correct” timing stdout across runs.

Measurement mechanics: `System.nanoTime()` measures elapsed time of `work` **after three short warmup loops**; `GarbageCollectorMXBean.getCollectionCount()` reads the JVM-reported collection count delta; throughput computes `iterations / elapsedSeconds`. Do not confuse `gcCollections` with total pause time or normalized GC wall-time across collectors.

The short warmup only demonstrates the API; it is **not enough** to conclude JIT has stabilized for all workloads. For real benchmarks, increase warmup, run longer, use multiple JVM forks, and verify business metrics such as throughput, p99, and error rate from an independent source.

## 6. PowerShell script to run multiple cases and export CSV

This script was tested on **Windows PowerShell 5.1 and OpenJDK 24** in a smoke test with `rounds=1`, `iterations=250000`; all three JFR variants (off/default/profile) plus the heap-size variant produced results, `.jfr` files existed, and the CSV contained four rows. The full script below runs **5 rounds** with higher iterations to show noise reduction; tune it for your real workload/machine before benchmarking.

Create **`run-experiment.ps1`** in the directory containing `JfrCostWorkload.class`:

```powershell
# run-experiment.ps1 - Windows PowerShell 5.1+
$ErrorActionPreference = 'Stop'
$iterations = 5000000   # Tune to run long enough on your machine
$blockBytes = 2048
$rounds = 5
$outDir = Join-Path (Get-Location) 'measurements'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$results = [System.Collections.Generic.List[object]]::new()
$referenceChecksum = $null

for ($round = 1; $round -le $rounds; $round++) {
    if ($round % 2 -eq 1) {
        $order = @('off', 'default', 'profile', 'heap128')
    } else {
        $order = @('heap128', 'profile', 'default', 'off')
    }
    foreach ($mode in $order) {
        $jvm = @('-Xms256m', '-Xmx256m', '-XX:+UseG1GC')
        if ($mode -eq 'heap128') {
            $jvm = @('-Xms128m', '-Xmx128m', '-XX:+UseG1GC')
        }
        $recordingPath = $null
        if ($mode -eq 'default' -or $mode -eq 'profile') {
            $recordingPath = Join-Path $outDir ("$mode-r$round.jfr")
            $jvm += "-XX:StartFlightRecording=filename=$recordingPath,dumponexit=true,settings=$mode"
        }
        $timer = [System.Diagnostics.Stopwatch]::StartNew()
        $lines = & java @jvm -cp . JfrCostWorkload $iterations $blockBytes 2>&1
        $exit = $LASTEXITCODE
        $timer.Stop()
        if ($exit -ne 0) { throw "Java failed in mode $mode : $lines" }

        $data = @{}
        foreach ($line in $lines) {
            $s = [string]$line
            if ($s -match '^(iterations|blockBytes|checksum|gcCollections|elapsedMs|operationsPerSecond)=(.+)$') {
                $data[$Matches[1]] = $Matches[2]
            }
        }
        if ($data.Count -ne 6) {
            throw "Missing stdout fields for $mode : $lines"
        }
        if ($null -eq $referenceChecksum) {
            $referenceChecksum = $data['checksum']
        } elseif ($data['checksum'] -ne $referenceChecksum) {
            throw "Workload checksum changed: $mode"
        }
        $jfrSize = 0L
        if ($null -ne $recordingPath) {
            if (-not (Test-Path -LiteralPath $recordingPath)) {
                throw "Missing JFR file: $recordingPath"
            }
            $jfrSize = (Get-Item -LiteralPath $recordingPath).Length
        }
        $results.Add([pscustomobject]@{
            Round = $round
            Mode = $mode
            Checksum = [long]$data['checksum']
            InnerMs = [double]::Parse($data['elapsedMs'],
                [System.Globalization.CultureInfo]::InvariantCulture)
            WallMs = [math]::Round($timer.Elapsed.TotalMilliseconds, 2)
            GcCollections = [long]$data['gcCollections']
            JfrBytes = $jfrSize
        })
    }
}
$results | Export-Csv -Path (Join-Path $outDir 'runs.csv') -NoTypeInformation -Encoding UTF8
$results | Format-Table Round,Mode,Checksum,InnerMs,WallMs,GcCollections,JfrBytes -AutoSize

# Median per case: only meaningful with enough rounds.
$medians = @{}
foreach ($group in ($results | Group-Object Mode)) {
    $sorted = @($group.Group | ForEach-Object { $_.InnerMs } | Sort-Object)
    $mid = [int][math]::Floor($sorted.Count / 2)
    if ($sorted.Count % 2 -eq 1) {
        $median = [double]$sorted[$mid]
    } else {
        $median = ([double]$sorted[$mid - 1] +
                   [double]$sorted[$mid]) / 2.0
    }
    $medians[$group.Name] = $median
}
$baselineMs = $medians['off']
foreach ($mode in @('off', 'default', 'profile', 'heap128')) {
    $deltaPct = 100.0 * ($medians[$mode] / $baselineMs - 1.0)
    '{0}: medianInnerMs={1:N3}, deltaVsOff={2:N2}%' -f
        $mode, $medians[$mode], $deltaPct
}
```

Run in that directory:

```powershell
javac -encoding UTF-8 .\JfrCostWorkload.java
.\run-experiment.ps1
Import-Csv .\measurements\runs.csv |
    Format-Table Round,Mode,InnerMs,WallMs,GcCollections,JfrBytes
jfr summary .\measurements\default-r1.jfr
```

Each round reverses case order to reduce time-drift bias. The script checks `$LASTEXITCODE`, all six output fields, checksum **equality**, and `.jfr` **existence** when enabled; failures abort the experiment instead of reporting invalid numbers. To handle paths with spaces, the entire JFR option is passed as **one JVM argument**.

`measurements/runs.csv` stores:

| Column | Meaning |
|---|---|
| `Round`, `Mode` | Identifies iteration and case |
| `Checksum` | Verifies cases actually did equivalent work |
| `InnerMs` | Time of `work` **inside the JVM**, excluding startup/dump |
| `WallMs` | Time PowerShell waited for the entire process from start to exit |
| `GcCollections` | Delta in GC collection counts during the measured window |
| `JfrBytes` | Size of `.jfr` after JVM exit (0 for off case) |

**Do not infer that `JfrBytes=0` in the off case means the JVM never initialized JFR**; it only means the script did not actively record one. To check whether a real service has other active recordings, run `jcmd PID JFR.check`.

### Observed numbers from smoke test only

A short run with 250,000 iterations on **OpenJDK 24 Windows**:

| Case | Checksum | `gcCollections` | `elapsedMs` | JFR file |
|---|---:|---:|---:|---|
| off, heap 128 MB | 8.223.925.148 | 6 | 34,011 | No |
| default, heap 128 MB | 8.223.925.148 | 7 | 50,518 | Yes |
| profile, heap 128 MB | 8.223.925.148 | 7 | 48,758 | Yes |
| off, heap 256 MB | 8.223.925.148 | 4 | 43,029 | No |

**This is not a reliable overhead measurement:** duration is only a few tens of milliseconds, one run per case, and JIT/cache/OS noise is uncontrolled. Another test run gave completely different times despite the same checksum. **Do not calculate or publish “JFR is X% slower” from that table.** In this smoke-test table the initial run's default heap config was **128 MB**; the main script's matrix uses **256 MB** for A/B/C and 128 MB specifically for D. Never mix numbers from two different matrices to compute deltas.

## 7. Fair result analysis: time, throughput, and noise

With a fixed operation count and identical checksums:

```text
Runtime overhead (%) =
    100 * (median_elapsed_JFR / median_elapsed_off - 1)

Throughput loss (%) =
    100 * (1 - throughput_JFR / throughput_off)

Hypothetical example: median off = 1000 ms, JFR = 1030 ms.
Runtime overhead = 3.0%.
Throughput loss (same operations) ≈ 2.91%.
This is NOT a result from the test machine.
```

**Keep denominators consistent:** compare `InnerMs` of B against `InnerMs` of A, or `WallMs` of B against `WallMs` of A. Never compare `InnerMs` of one case against `WallMs` of another.

- `InnerMs` excludes Java startup, JFR initialization, shutdown, and writing the dump on exit. It helps evaluate in-JVM processing work, yet gives an **incomplete** picture for short-lived CLIs.
- `WallMs` includes startup, warmup, execution, printing output, flushing/dumping the `.jfr` file, shutdown, and shell process-launch overhead. When optimizing CLI UX, this can be the more important metric.
- `JfrBytes` reflects artifact size, **not** direct conversion to CPU % or heap occupancy.
- `GcCollections` across different MXBeans may be defined differently by GC implementations; inspect GC pauses/durations via logs/JFR alongside application metrics.

**Invalidation criteria:** differing checksums, skewed request mix, differing error rates, missing JFR file, overly short samples, CPU throttling, thermal throttling, abnormal GC/OOM, or differences smaller than run-to-run variance. Report variance/percentiles, sample counts, measurement conditions, timestamps, and excluded runs with reasons.

If `median JFR - median off` is smaller than baseline natural variance, it does not prove significant JFR overhead. Increase duration/repetitions and apply sound statistics. **Never cherry-pick favorable runs** or discard outliers without pre-established criteria.

## 8. Inspecting recording contents to know what you actually measured

Once `.jfr` files exist, inspect `jfr summary` and compare event configs. Useful events:

| Category | Usable events | Interpretation warning |
|---|---|---|
| CPU | `jdk.CPULoad`, `jdk.ThreadCPULoad`, `jdk.ExecutionSample` | Sampling does not represent exact CPU time of every thread |
| GC | `jdk.GarbageCollection` and corresponding GC/heap events | Read pause/time from the actual event, not from file size |
| Allocation | `jdk.ObjectAllocationSample` | Sampled, not total allocations unless weighting is understood |
| I/O | `jdk.FileRead`, `jdk.FileWrite`, `jdk.SocketRead`, `jdk.SocketWrite` | Thresholds can filter out short operations |
| Contention | `jdk.JavaMonitorEnter`, `jdk.ThreadPark` | Absence of events does not prove absence of contention |

`default.jfc` and `profile.jfc` are built-in configs; exact contents and event counts depend on JDK version. If finer detail is needed for one case, **create a custom `.jfc` config** via `jfr configure`; never edit the JDK's standard config files.

```bash
jfr configure --input default.jfc --output custom.jfc
jfr help configure
jfr summary measurements/default-r1.jfr
jfr print --events jdk.GarbageCollection measurements/default-r1.jfr
```

Options such as `eventName#enabled`, `eventName#threshold`, `eventName#period`, and `eventName#stackTrace` strongly affect event volume and recording cost. **Lowering thresholds or shortening sampling periods** changes measurement conditions and should be tested separately; do not enable every event/stack trace just to get “more data”.

If a recording has a very short duration, `jfr summary` may round its displayed duration to `0 s` even when the file is valid. Also check event count, file size, start/end timestamps, and workload duration instead of assuming JFR failed due to the rounded duration line.

## 9. Comparing JVM option impact without confusing it with JFR

JVM options also require controlled experiments:

- `-Xms` and `-Xmx`: changing heap can affect GC frequency, RSS, resizing, OOM, and latency. The `heap128` demo changes **both**, so call it comparing **two heap-size configurations**, not “changing one flag”.
- `-XX:+UseG1GC` or another current collector: affects throughput and pauses, yet GC MXBean counts are not directly comparable across collector types.
- `-XX:MaxGCPauseMillis` is a G1 **heuristic target**, not a hard pause guarantee. Measure p95/p99 and GC logs to evaluate.
- `-XX:ActiveProcessorCount` changes how the JVM sees CPU count for ergonomics/GC; when testing, match actual CPU quotas.
- `-XX:StartFlightRecording`, `settings=default/profile/custom`, and event thresholds form a **separate** variable group that must remain constant when evaluating heap/GC.

Verify the JVM's actual active flags, not just the intended launch script:

```bash
# A fresh test JVM, NOT a running production service process:
java -Xms256m -Xmx256m -XX:+UseG1GC -XX:+PrintFlagsFinal -version

# With a real PID and attach permission:
jcmd 12345 VM.command_line
jcmd 12345 VM.flags -all
jcmd 12345 JFR.check
```

When using Unified Logging to observe GC, use modern `-Xlog` and keep logging options **identical** across cases. Never enable `-Xlog:gc*=debug` only for JFR-on and blame all overhead on JFR.

```bash
java -Xms256m -Xmx256m -XX:+UseG1GC \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
  -jar service.jar
```

This is an illustrative command for a real `service.jar` application; log files, verbosity, and paths also carry overhead. Compatibility means the **application runs accurately within acceptable SLAs** under the target config; a flag that speeds up a microbenchmark can worsen p99 on a real workload.

## 10. Compatibility testing workflow for real applications

1. **Lock the baseline:** fix application version, JDK, GC, heap, CPU quota, config, load generator, and sample dataset; record `java -version`/startup args.
2. **Functional check:** run business validation before benchmarking; every case must return valid results without elevated errors. For the demo this is the checksum; for a service, response codes and data/transactions.
3. **Warmup:** start the JVM and warm JIT/caches/dependencies. Do not collect steady-state metrics while class loading/JIT compilation is still surging unless startup is what you are measuring.
4. **Case A:** measure without JFR recording. Record timestamps, request counts, latency histograms, throughput, and CPU/GC/memory.
5. **Case B/C:** drive the exact same load with `settings=default` then `settings=profile` on equivalent instances/forks. Capture `.jfr` files and verify readback with `jfr summary`.
6. **Case D:** disable JFR and change only the selected heap configuration (or chosen JVM option) to evaluate tuning impact.
7. **Repeat & alternate:** run multiple rounds per case; record variance. For production services, consider canary/isolated load tests of sufficient duration; never run stress experiments that harm users.
8. **Analyze:** compare p95/p99, throughput, resource utilization, JFR event counts, GC stats, and percentage deltas against baseline.
9. **Conditional conclusion:** state JDK/OS/workload and confidence; never treat the result as a universal law for all apps.
10. **Rollback:** keep a way to stop recordings or revert flags when SLO/CPU/disk footprint thresholds are breached.

A realistic test plan can cover normal load, near-saturation, and brief spikes; define each scenario's request mix and goal upfront instead of averaging multiple load levels into one number.

## 11. Security and safety of `.jfr` data

Recordings can contain class/method names, stack traces, thread names, file paths, JVM options, host details, or custom events. They are not harmless files to share publicly:

- Restrict read/write permissions and storage locations; avoid uploading production `.jfr` files to public repositories.
- Set sensible retention, `maxsize`/`maxage` for continuous recordings, and monitor disk usage and file lifecycle.
- Before sharing, consider `jfr scrub` if your JDK supports it, **and inspect the file manually after scrubbing** rather than assuming all sensitive metadata was removed.
- Never enable `path-to-gc-roots=true` unconditionally: tracing GC roots can take significant time and trigger pauses.
- Never lower all event thresholds/periods or enable heavy stack traces in production without evaluating impact.
- Restrict `jcmd`/attach permissions per environment security policy; never expose unauthenticated diagnostic ports.

## 12. Common misconceptions

| Misconception | Why it is wrong | How to fix |
|---|---|---|
| “JFR is always under 1%” | Overhead depends on workload/settings | Measure on your app and representative load |
| Running once for 30–50 ms | JIT/GC/OS noise dominates | Warm up, run longer, multiple rounds |
| Comparing profile/heap128 against baseline heap256 | Changes two factors simultaneously | Compare B/A, C/A; D/A is a separate heap experiment |
| Writing byte arrays equals real HTTP workload | Lacks network/DB/concurrency/queueing | Use realistic E2E workloads |
| Checksums differ yet still comparing runtimes | Cases did not perform the same work | Abort benchmark, fix input/code |
| Treating `JfrBytes` as CPU overhead % | File size does not directly represent CPU | Measure CPU, latency, throughput |
| Missing events means no problem exists | Events may be off/thresholded/sampled | Inspect config and recording coverage |
| Combining `WallMs`/`InnerMs` in one overhead ratio | Two clocks measure different phases | Compare matching metric types |
| Measuring only averages, ignoring p99/error rate | Tail latency can degrade sharply | Track SLOs and distributions |
| Changing JVM flags and enabling JFR in the same case | Cannot tell which change caused the delta | Isolate variables or design a factorial test |
| Analyzing files with `jfr summary` during timed section | Analysis tools consume resources | Analyze offline after measurement |
| Trusting CLI flags without checking the recording | Start/dump/config could be wrong | `JFR.check` and inspect `jfr summary` |
| Recording `profile` continuously in prod without limits | Can increase overhead/disk usage | Measure against SLO, set retention/limits |
| Using legacy commercial JFR flags | Obsolete on modern JFR | Use `-XX:StartFlightRecording` |
| Sharing unreviewed `.jfr` files | Can contain sensitive metadata | Secure/scan/scrub before sharing |

## 13. Closing checklist

- [ ] JDK source/version and JVM options are recorded accurately.
- [ ] Load and inputs are representative, with identical checksums/business outcomes.
- [ ] A/B/C vary only recording settings; D isolates the JVM configuration change.
- [ ] Warmup, sufficient duration, multiple rounds/forks, and noise checks are included.
- [ ] Throughput, p50/p95/p99 latency, error rate, GC, and resource metrics are collected.
- [ ] Matching time metrics are compared, without mixing startup and steady state.
- [ ] `.jfr` files exist, are readable, and contain expected events/settings.
- [ ] Medians/spread, outlier exclusion rules, and environment details are documented.
- [ ] No overhead percentage is claimed from a short smoke test.
- [ ] JFR disk/security policies and a rollback plan are in place.
- [ ] Only tools and flags supported in current JDKs are used.

## Official documentation

- Oracle Java SE 25, **The java Command** — `-XX:StartFlightRecording`, `settings`, `dumponexit`, JVM options: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- Oracle Java SE 25, **The jcmd Command** — `JFR.check`, `JFR.start`, `JFR.dump`, `JFR.stop`, `VM.flags`: https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html
- Oracle Java SE 25, **The jfr Command** — `jfr summary`/`print`/`configure`: https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html
- Oracle Java SE 25, **Troubleshoot Performance Issues Using Flight Recorder** — overhead depends on app, events, thresholds: https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html
- Oracle Java SE 24, **Flight Recorder Configurations** — `default.jfc`/`profile.jfc`: https://docs.oracle.com/en/java/javase/24/jfapi/flight-recorder-configurations.html
- Official Java Developer, **Configuring the JDK Flight Recorder**: https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/
- Oracle Java SE 25, **GarbageCollectorMXBean**: https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html
