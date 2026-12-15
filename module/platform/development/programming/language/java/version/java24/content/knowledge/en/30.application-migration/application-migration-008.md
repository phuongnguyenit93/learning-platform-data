# Establishing Startup, Latency, Throughput, and Footprint Baselines Before Upgrading

## 1. Why Measure **Before** Swapping the JDK?

When upgrading a running Java application (e.g., from JDK 17 or 21) to **Java 24**, verifying that the application **compiles** and **passes unit tests** proves only part of compatibility. The JVM, JIT compiler, garbage collector, class loading, AOT/CDS, security, networking, scheduling, and many standard libraries can all change. A service can keep returning HTTP 200 while **taking an extra second to become ready**, experiencing **higher p99 latency**, **lower throughput**, or **exceeding container memory limits**.

Therefore, before switching JDKs, capture a **baseline**: a reproducible set of measurements, measurement methodology, input data, environment details, and success criteria. A baseline is not a single number from `java -version`, a JVM heap chart, or one benchmark run on a developer laptop.

The lesson **"Establishing Startup, Latency, Throughput, and Footprint Baselines Before Upgrading"** belongs to the **Upgrading Applications to Java 24** chapter in module **JAVA_VERSION_JAVA24**. Its goal is knowing **what to measure, where to measure, under what conditions, what to record, and how to conclude** before testing the new JDK.

> **Currency note as of 29/11/2026:** Java 24 marks the historical milestone of notable changes studied in this module, **not the latest JDK release**. **JDK 27 has already shipped**, and the tools used here — **GC unified logging, Java Flight Recorder (JFR), `jcmd`, and Native Memory Tracking (NMT)** — remain valid on JDK 24–27. For new projects, select a **vendor-supported JDK/distribution** under organizational policy. Delaying security patches merely to stay on Java 24 is not recommended. The methodology here also applies when upgrading from JDK 17/21 to JDK 25/27 or any other maintained JDK line.

**Four mandatory metric groups:**

1. **Startup** — from **process launch** until the service is **genuinely ready** to serve requests.
2. **Latency** — response-time distribution, especially **p50/p95/p99** and the slow tail.
3. **Throughput** — operations **completed successfully** per second under identical load and resource limits.
4. **Footprint** — heap usage, native memory, **RSS/container working set**, and real headroom.

Two companion groups to collect alongside them are **error/timeout rates** and **CPU/GC/safepoint activity**: they explain movements in the four primary groups while preventing claims of "better numbers" when the program simply failed to finish its work.

Foundational sources: [Oracle JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html), [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html), [Oracle JDK 24 `java` manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html), [Oracle JDK 24 Diagnostic Tools](https://docs.oracle.com/en/java/javase/24/troubleshoot/diagnostic-tools.html).

## 2. Defining Metrics So Two Runs Are **Truly Comparable**

A useful baseline needs consistent **definitions, units, observation windows, and data sources**.

| Group | Minimum metric | Unit | Notes |
| --- | --- | --- | --- |
| Startup | **Process launch → readiness** | ms or seconds | Measure **outside the JVM**; do not rely solely on timers inside `main()` |
| Startup | Launch → **first successful business request** | ms | Readiness 200 does not prove DB/cache connections and real requests are warm |
| Startup | **Warmup time** to steady-state | seconds | Distinct from readiness: an app can report ready while JIT/class loading continue |
| Latency | **p50, p95, p99, max** per endpoint/transaction | ms | Compute over **successful requests**; report errors/timeouts **separately**, never hide failures |
| Latency | **Timeout/error rate** | % or count | Timeouts must count toward SLA impact, not be stripped from dashboards |
| Throughput | **Successful operations per second** | req/s, jobs/s, records/s | "Success" must share the same business definition |
| Throughput | **Sustained throughput at specified load** | req/s | Compare at the **same arrival rate and concurrency/capacity** |
| Footprint | **Java heap used/committed/max** | MiB | `-Xmx` is a cap, **not** total RAM consumed by the JVM |
| Footprint | **RSS / container memory working set** | MiB | Also includes stacks, metaspace, code cache, direct/native memory |
| Footprint | **Peak memory and OOM count** | MiB, count | Low average RSS still fails if peaks breach cgroup limits |
| Diagnostics | GC pauses, GC CPU, safepoints, CPU throttling | ms, %, count | Explain root causes; never substitute for application metrics |

**Never replace percentiles with averages.** If 99% of requests are fast while 1% stall for hundreds of milliseconds, averages look healthy while p99 SLOs fail. **P95/P99 computed over the same window and operation set** are what matter; do not compare search-endpoint p99 against whole-API p99.

### 2.1. Formulas and Units

Given `N_ok` successful transactions in measurement window **`T_seconds`**:

\[
\text{Successful throughput} = \frac{N_{\mathrm{ok}}}{T_{\mathrm{seconds}}}
\]

Given `N_total` issued transactions:

\[
\text{Error rate} = \frac{N_{\mathrm{failed}}}{N_{\mathrm{total}}} \times 100\%
\]

Illustrative example: over **120 seconds**, **144,000** successful requests yield **1,200 req/s**. If **800 timeouts** occurred in the same window, **never** report just "1,200 req/s" while omitting failure rate. "Higher req/s with higher error rate" can be a **regression**, not an improvement.

**Latency p99** is the threshold below which approximately **99% of observations fall**. Statistical libraries differ in interpolation/estimation rules; document the method and use the **same tool** across all runs.

## 3. Which Variables Must Be Locked Before Benchmarking?

If environments differ, measurements can reflect **configuration differences** rather than JDK differences.

| Variable | Must lock/record | Why |
| --- | --- | --- |
| **Artifact** | Git commit, JAR checksum, dependencies, DB schema, config version | Changing source/libraries simultaneously makes attributing JDK effects impossible |
| **JDK** | Vendor, `java --version`, exact build, architecture, VM options | Builds and providers can differ |
| **CPU** | Core count, CPU model, CPU quota/period, cpuset, SMT, throttling | JIT/GC/thread scheduling depend on CPU resources |
| **Memory** | Container limit, `-Xms`/`-Xmx`, direct memory policy, page size | Heap size and native headroom alter latency/RSS |
| **GC** | Actual collector, GC-specific flags, and log setup | G1/ZGC/Shenandoah use different algorithms |
| **CDS/AOT** | Whether cache exists and is valid, train/profile mode | Strongly affects startup/warmup |
| **Concurrency** | Client connections, inflight requests, workers, virtual/platform threads | Changes contention and queueing |
| **Data** | DB snapshot, cache hit rate, payload distribution, key cardinality | Cold/warm caches shift performance |
| **Network** | Load generator, RTT, TLS, DNS, proxy/load balancer | p99 often originates outside the JVM |
| **JVM instrumentation** | JFR, GC logs, NMT, profilers, agents, metrics exporters | Observation **itself** adds overhead |
| **OS & runtime** | Kernel, filesystem, container runtime, image digest, cgroups v1/v2 | Changes memory/CPU accounting |
| **Time** | Time window, background jobs, cron, compaction, deploy events | Noise from work outside the benchmark |

**Two distinct comparison types must be clearly labeled:**

- **Isolation run:** A = old JDK, B = new JDK, holding **artifact, GC selection, heap, CPU, compatible flags, and load** constant. Measures pure JDK upgrade impact.
- **Realistic target run:** B = new JDK **under recommended post-migration configuration**, potentially using new defaults/features. Evaluates the final deployment posture.

Do not conclude "an improvement from JDK 24" if you simultaneously enabled AOT caching, switched G1 to ZGC, changed `-Xmx`, or swapped HTTP clients.

### 3.1. Creating a Traceable Run Manifest

Example template saved **alongside** every run:

```yaml
run_id: baseline-oldjdk-steady-01
app_git_sha: "<commit-hash>"
artifact_sha256: "<sha256>"
jdk_vendor: "<vendor>"
jdk_version_output: "<complete java --version>"
vm_options: "<non-secret effective options>"
gc: G1
heap_xms: "512m"
heap_xmx: "512m"
cpu_limit: "2 CPU"
memory_limit: "1024 MiB"
machine_and_container_image: "<recorded identifiers>"
database_snapshot: "<test dataset version>"
cache_state: "warm"
load_profile: "steady-state, 400 req/s"
warmup_duration_seconds: 120
measurement_duration_seconds: 300
observability: "GC log on, JFR off, NMT off"
```

Values in this template are **placeholders**, not empirical measurements or mandatory settings. Never record **passwords, access tokens, private keys, or full JVM system properties containing secrets** in manifests. Protect logs, JFR files, and command lines as they may contain sensitive paths, endpoints, or parameters.

## 4. Startup Baseline: Measure from the Right Start to the Right Finish

### 4.1. Three Distinct Startup Definitions

```text
Process launch
  │
  ├── JVM initialization, class loading, dependency injection, services
  │
  ├── Application logs "started" ──────┐ may NOT be ready yet
  │                                    │
  ├── Readiness check succeeds <───────┘ T_ready
  │
  ├── First business request succeeds             T_first_request
  │
  └── JIT/caches/connection pools warm up ─────── T_steady
```

**Three milestones normally differ:** `time-to-ready`, `time-to-first-request`, and `time-to-steady-state`. An HTTP service may return readiness = 200 yet stall on the first request due to lazy initialization, TLS handshake, DNS, class loading, or unwarmed connection pools.

For **batch/CLI programs**, replace readiness with **elapsed time from process launch to valid output or exit code 0**. Do not bolt an HTTP health probe onto a non-server program.

**Measure outside the JVM** for full startup comparison: calling `System.nanoTime()` inside `main` **excludes** JVM startup prior to `main`. In-process stopwatches help break down internal phases, yet should not replace `process-start-to-ready`.

### 4.2. Cold Start and Warm Start

**Cold start** must specify which layer is cold:

- **Fresh JVM process**, holding no application objects — though OS page cache may still be warm.
- **Cold application caches** like connection pools, local caches, DB caches.
- **Cold OS filesystem/page cache**, very different from a normal JVM restart.
- **CDS/AOT cache** reused from a prior run vs. freshly built vs. unused.

In practice, "cold" need not mean "drop all OS caches" — forcing cache drops can affect the entire host and skew tests away from production reality. Instead of wiping host caches indiscriminately, **define exact cache states** and apply the same rule to both A and B.

**Recommended practice:** at least **10–20 independent launches** following a repeatable procedure, recording median, p95, and individual outliers; run cold-like and warm cases separately. This is an **example measurement plan**, not a fixed sample rule for every SLA; increase repetitions when variance is high.

### 4.3. AOT/CDS Configuration Is a Real Variable

**JDK 24's AOT cache (JEP 483)** helps improve startup/warmup when training and deployment match. Caches can depend on **application/classpath, exact JDK release, OS, and CPU architecture**, so **never assume archives are reusable across JDKs**. Later JDK releases continue evolving AOT along their own milestones.

If the old JDK baseline used no AOT while the target uses AOT, the result reflects **"new JDK + AOT rollout"**, not just a VM version swap. Separate the **isolated A/B step** from the **optimization step**:

1. Old JDK with existing configuration.
2. New JDK with matching flags, **without adding new AOT mechanisms yet**.
3. New JDK with configured AOT/CDS, trained and cached per that release's docs.

Do not blindly copy JDK 24 AOT/CDS flags to JDK 27 without checking `java --help-extra` and the release manual, as defaults/cache formats may differ across releases.

Sources: [JEP 483](https://openjdk.org/jeps/483), [Oracle `java` JDK 24 — Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html), [Oracle `java` JDK 27 — AOT Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 5. Latency Baseline: Distributions by **Business Flow** and Load State

### 5.1. Selecting Representative Transactions

Do not merge all requests into one global latency histogram and watch a single p99. Select distinct groups:

- `GET /catalog/items/{id}` — read path, cached, many small requests.
- `POST /orders` — write path, DB transaction, idempotency, and contention.
- `POST /search` — CPU-heavy, serialization, and large payloads.
- Message/job consumer — elapsed time **from job receipt to successful completion**.

For each group, preserve **identical payload distributions, authentication models, datasets, response validation, and downstream behavior** across both JDKs. An endpoint serving purely from hot cache hides impacts on DB, networking, or allocation profiles.

**Ideal data source:** a load generator measuring **end-to-end** at the client, paired with server-side spans/histograms for breakdown. Server timestamps inside `main`/controllers miss network transit, pre-JVM queues, and client retries.

### 5.2. Percentiles Do Not Replace Error Rates

A service answering 90% of requests quickly while timing out 10% can show an artificially low p99 over **successful requests**. Pair every latency measurement with:

- Requests sent/completed/failed, timeouts, 4xx/5xx statuses (distinguishing intentional client errors from server errors).
- **Response size and business outcome**: skipping processing or dropping payloads is not a valid optimization.
- **Observation window, arrival rate, inflight concurrency**.

Do not look solely at **whole-run total** p99: split **warmup, steady, peak, and recovery**; a single combined p99 hides regressions that surface only during traffic bursts.

### 5.3. Avoiding Coordinated Omission

If a load generator runs **closed-loop**, it sends the next request only after the previous finishes. When the server slows down, the sending rate drops automatically, making measured latency look **better** than a real system receiving requests at a fixed arrival rate.

In serious load testing, if production traffic arrives **open-loop**, use a tool/mode enforcing a **fixed arrival rate** and record full-system queueing/timeouts. Closed-loop tests remain useful for finding capacity when labeled accordingly. **Never** compare old-JDK open-loop p99 against new-JDK closed-loop p99.

## 6. Throughput Baseline: Measuring **Successful Completions** Under Equal Load

Throughput should be evaluated across at least three regimes:

1. **Steady-state:** request rate below saturation, e.g., 50–70% of estimated service capacity.
2. **At-target-load:** arrival rate and payload matching peak SLA expectations.
3. **Saturation test:** controlled load ramp until throughput plateaus or p99/errors breach thresholds — executed in **authorized test environments**, never overloading production automatically.

Record **requests issued**, **successes**, **errors/timeouts**, **retries**, **request size**, and **window duration**; do not rely solely on raw HTTP RPS from a reverse proxy. For batch jobs, use **accurately processed records/s**; for ingestion, add lag/backlog to catch "throughput gains" caused by skipping work.

**Ensure downstream systems do not become uneven bottlenecks between A and B:** DB connection pools, circuit breakers, rate limits, API quotas, storage IOPS, and cache hit rates must be recorded. If DB saturation caps both A and B equally, a JVM CPU improvement may **not appear** in throughput, though it can still show up in CPU/headroom.

### 6.1. Equal CPU Quotas Do Not Guarantee Equal Real CPU

In Kubernetes/containers:

- CPU limits/throttling govern how much CPU the JVM actually receives.
- `availableProcessors()`, JVM container ergonomics, and GC/JIT worker counts can depend on **cgroup settings**.
- Noisy neighbors, turbo boost frequencies, NUMA locality, and pod placement alter results.

Record **CPU limits, CPU throttled time, CPU saturation, and node specs** in manifests. Interleave A/B runs (e.g., A-B-B-A) or pin to controlled benchmark nodes to reduce time-drift bias.

## 7. Footprint Baseline: **Heap, Native, RSS** Are Not One Number

### 7.1. Memory Layers

```text
Container / process memory footprint
  ├── Java heap (live objects, committed heap regions)
  ├── Metaspace, class metadata, and code cache
  ├── JVM/native runtime allocations and GC bookkeeping
  ├── Thread stacks and runtime buffers
  ├── DirectByteBuffer, off-heap, malloc/JNI/FFM/native libraries
  ├── Memory-mapped files, shared libraries, pages
  └── Regions counted under OS/container accounting policies

-Xmx: Java heap cap, NOT total RSS or total container limit.
```

**Never simply add `heap used + native committed = RSS`**: virtual memory mappings, shared pages, page cache, and container accounting do not map 1:1. **NMT** tracks memory **managed by HotSpot**, yet **misses allocations made by third-party native/JNI code**. To know whether memory limits will OOM, measure from the **OS/container** too.

### 7.2. Four Complementary Views

| Measure | Tool | What it actually describes |
| --- | --- | --- |
| `heap used/committed/max` | JFR GCHeapSummary, GC logs, `jcmd GC.heap_info` | Java heap; committed differs from occupied/live set |
| `NMT reserved/committed` | `-XX:NativeMemoryTracking=summary` + `jcmd VM.native_memory` | Virtual/committed memory tracked by HotSpot; **reserved is not RSS** |
| `Process RSS` | `ps`/`/proc`/OS metrics/`Get-Process` | Resident process pages per OS; shared-page accounting varies |
| `Container memory.current / working set` | cgroup metrics, runtime/container monitoring | Container/cgroup memory, including non-heap usage |

**Hypothetical example:** A container has a **1,024 MiB** memory limit and `-Xmx=768m`. Do not assume "256 MiB left for native is plenty". Metaspace, code cache, thread stacks, direct memory, libc, JIT/GC, and workload spikes can exceed that margin. **Headroom** must come from **peak RSS/container memory and OOM behavior** in real tests, not naive subtraction.

### 7.3. Footprint Checkpoints to Record

- **After JVM launch** before readiness (startup peak).
- **Immediately after readiness**.
- **After warmup**, once JIT/class loading and caches stabilize.
- **Steady load**, e.g., median and p95 container working set over time.
- **Peak load**, **peak RSS/container memory**, and **post-peak recovery**.
- **Over an extended soak**, to spot memory growth/leaks or shrinking headroom.

For **NMT**, capture it in a **dedicated profiling run** because enabling it adds **overhead**; do not compare throughput of "old JDK without NMT" against "new JDK with NMT" and blame the new Java release.

Sources: [Oracle JDK 24 Diagnostic Tools — Native Memory Tracking](https://docs.oracle.com/en/java/javase/24/troubleshoot/diagnostic-tools.html), [Oracle JDK 27 Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html).

## 8. Collecting Data with **JDK Tools** Valid on JDK 24–27

### 8.1. Capturing Exact Versions and Startup Flags

```bash
# Read-only commands, run with the JDK used for each benchmark pass.
java --version
javac --version
java -XshowSettings:vm -version
java -XshowSettings:system -version

# While the service is running: replace PID with the real process ID.
jcmd PID VM.command_line
jcmd PID VM.flags
jcmd PID GC.heap_info
```

**`PID` is only a placeholder**, not an automatic `jcmd` keyword. Use `jcmd -l` or OS tools to locate the process ID, noting container PID namespaces can hide JVMs from external `jcmd -l`. `jcmd` requires appropriate privileges, typically the **same effective user** as the target JVM.

**Security:** `VM.command_line` and system properties can expose endpoints, passwords, tokens, or credentials passed via JVM args. Do not upload raw outputs to public issue trackers or unprotected log stores; redact per policy.

### 8.2. GC Logs and Safepoints

Create the `logs` folder first, and keep flags consistent across runs for direct comparison:

```bash
mkdir -p logs
java -Xms512m -Xmx512m -XX:+UseG1GC \
     -Xlog:gc*,safepoint=info:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
     -jar service.jar
```

**This command templates a real `service.jar`**, not a JAR provided by this lesson. `-Xms512m`/`-Xmx512m`/`UseG1GC` are **parameter-fixing examples only**: **do not silently alter your product's actual collector or heap** without recording it, and run only where RAM suffices. In PowerShell, put the command on one line or use PowerShell line continuation instead of Bash's trailing `\`.

Collect **GC pause duration, Full GC count, concurrent GC CPU, safepoint time, heap after GC, and allocation pressure**, correlating with p99. Remember that a **10 ms GC pause does not mean request p99 = 10 ms** — latency also includes queueing, DB, IO, CPU scheduling, locks, and application logic.

Oracle documents **Unified Logging `-Xlog:gc*`** and GC log interpretation in the [Java 24 GC Tuning Guide](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-collector-implementation.html). When comparing ZGC/Shenandoah across source/target, event structures differ; **do not compare "young GC count" as an identical metric across collectors**.

### 8.3. JFR for In-JVM Work

**JFR** records runtime events including GC, safepoints, thread scheduling, allocations, and CPU depending on enabled events/settings. Against a running JVM:

```bash
# Start profiling window on the target JVM with real PID.
jcmd PID JFR.start name=upgrade_baseline settings=profile

# Run authorized load test / traffic during the defined window.

# Dump file without restarting the service.
jcmd PID JFR.dump name=upgrade_baseline filename=logs/steady.jfr
jcmd PID JFR.stop name=upgrade_baseline

# Inspect recording with JDK tool.
jfr summary logs/steady.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.CPULoad \
    logs/steady.jfr
```

At startup:

```bash
java -XX:StartFlightRecording=filename=logs/startup.jfr,settings=default,dumponexit=true \
     -jar service.jar
```

Note: `dumponexit=true` writes the file only when the JVM **exits** if the recording is still active and configuration allows; **do not** expect the file to exist right as the service becomes ready. For mid-run snapshots, use `jcmd JFR.dump`. `.jfr` files can contain class/method names, hosts, URLs, or sensitive data; enforce retention and access controls.

**JFR does not replace client-side request metrics.** It explains where latency occurs inside the JVM, without automatically knowing business SLAs unless custom JFR events or framework telemetry are emitted.

Sources: [Oracle JDK 24 `jfr` manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html), [Oracle JDK 24 `jcmd` manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html).

### 8.4. Native Memory Tracking to Diagnose Footprint

**Enable NMT at startup** in a separate run:

```bash
java -XX:NativeMemoryTracking=summary \
     -Xms512m -Xmx512m \
     -jar service.jar
```

Once warmed up and knowing the PID:

```bash
jcmd PID VM.native_memory summary scale=MB
jcmd PID VM.native_memory baseline

# After 5-15 minutes under steady load:
jcmd PID VM.native_memory summary.diff scale=MB
```

When call sites are needed, `NativeMemoryTracking=detail` provides finer attribution at higher overhead; avoid enabling it by default in production without measuring cost. **You cannot enable full NMT retroactively** on a JVM started in `off` mode and expect historical allocations. Nor does NMT measure all third-party native library memory.

**NMT metric distinctions:** `reserved` = virtual address space reserved; `committed` = memory the JVM committed to use, not total **RSS**. Keep NMT columns and RSS/container measurements **separate** in reports.

### 8.5. Avoiding Commands That Distort Benchmarks

`jcmd PID GC.class_histogram` and especially `GC.heap_dump` carry **high impact**, triggering pauses/GCs and heavy IO. `jcmd PID GC.heap_info` also has environment-dependent impact. Run them only in **separate diagnostic passes** or outside throughput/latency windows, annotating timestamps on charts. Never invoke `System.gc()` to "normalize" heap state and treat the run as representative workload.

## 9. Startup Lab: Measuring **Process Launch → Readiness** with Bash on Linux

The example below uses **GNU `date`** (supporting `%s%N` nanoseconds), `curl`, and Bash. It **runs only when you already have a service JAR** exposing **`http://127.0.0.1:8080/ready`**, and **only in authorized test environments**. Do not run this script repeatedly in production.

Create `measure-readiness.sh` in a test workspace:

```bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p logs
start_ns=$(date +%s%N) # GNU date; macOS/BSD needs a different timer.

# These exact flags must stay consistent across comparison runs.
java -Xms512m -Xmx512m -XX:+UseG1GC -jar service.jar \
  > logs/service-startup.log 2>&1 &
pid=$!
ready=0

for attempt in $(seq 1 600); do
  if ! kill -0 "$pid" 2>/dev/null; then
    echo "JVM exited before readiness; inspect logs/service-startup.log" >&2
    wait "$pid" || true
    exit 1
  fi

  # Readiness should pass only when dependencies/health are genuinely ready.
  if curl --fail --silent --show-error \
      --connect-timeout 1 --max-time 1 \
      --output /dev/null http://127.0.0.1:8080/ready 2>/dev/null; then
    ready=1
    break
  fi
  sleep 0.1
done

if [ "$ready" -ne 1 ]; then
  echo "Readiness did not succeed within probe window" >&2
  # Do not kill production services; clean up isolated lab processes separately.
  exit 1
fi

end_ns=$(date +%s%N)
elapsed_ms=$(( (end_ns - start_ns) / 1000000 ))
printf 'pid=%s ready_ms=%s\n' "$pid" "$elapsed_ms"
# Service stays running so you can measure first request / warmup.
# When ending the lab, stop this exact process via your test harness.
```

**Accuracy notes:** measurement includes process creation and the **polling interval** (error/lag up to ~100 ms plus timeouts). `curl` hits localhost so network-stack overhead is included. To compare p95 startup at tens-of-milliseconds resolution, shorten the poll interval and use dedicated tooling; **keep polling intervals identical** across A and B. GNU `date +%s%N` is unavailable on default macOS; this script **is not presented as portable POSIX**.

**Mandatory cleanup and isolation:** before the next launch, **stop the prior instance** and confirm port 8080 is free; otherwise the probe could hit the **old process** and report "0 ms" startup. Record the process ID, container ID, and port for each run; on Kubernetes, ensure probes target the newly launched pod rather than a service load balancer routing to old replicas.

On Windows PowerShell, use `[System.Diagnostics.Stopwatch]::StartNew()` for monotonic elapsed time, `Start-Process -PassThru`, and `Invoke-WebRequest -UseBasicParsing` for readiness polling. Ensure `-ArgumentList`, quoted paths with spaces, and ports target the exact **test process**. This is an equivalent workflow, not a literal Bash-to-PowerShell syntax port.

## 10. Java 24 Lab: Measuring Latency and Throughput Against an **Authorized GET Endpoint**

The standalone program below uses **standard Java 24 APIs** (`HttpClient`, `ExecutorService`, `System.nanoTime()`) to capture **success/failure counts**, **p50/p95/p99 of successful requests**, and **successful throughput**.

**Important:** This is a **simple closed-loop load generator** for learning measurement mechanics. It **does not** enforce open-loop arrival rates, coordinate multiple endpoints, or replace dedicated load-testing tools. **Only invoke an idempotent HTTP GET endpoint you own/have permission to test**; never send bursts to external sites or third-party services.

Create `HttpBaseline24.java`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class HttpBaseline24 {
    record Sample(long durationNanos, boolean success) { }

    private static double millis(long nanos) {
        return nanos / 1_000_000.0;
    }

    private static double percentile(List<Long> sorted, double fraction) {
        if (sorted.isEmpty()) return Double.NaN;
        int rank = (int) Math.ceil(fraction * sorted.size()) - 1;
        int index = Math.max(0, Math.min(rank, sorted.size() - 1));
        return millis(sorted.get(index));
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            System.err.println(
                "Usage: java HttpBaseline24 <GET-URL> <requests> <concurrency>");
            System.exit(2);
        }

        URI uri = URI.create(args[0]);
        if (!"http".equalsIgnoreCase(uri.getScheme())
                && !"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("Only HTTP(S) URLs allowed");
        }
        int requests = Integer.parseInt(args[1]);
        int parallelism = Integer.parseInt(args[2]);
        if (requests < 1 || requests > 100_000
                || parallelism < 1 || parallelism > 128) {
            throw new IllegalArgumentException("Out of lab safety bounds");
        }

        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .timeout(Duration.ofSeconds(10))
                .build();

        try (HttpClient client = HttpClient.newBuilder()
                        .connectTimeout(Duration.ofSeconds(3))
                        .followRedirects(HttpClient.Redirect.NEVER)
                        .build();
             ExecutorService workers =
                        Executors.newFixedThreadPool(parallelism)) {

            List<Future<Sample>> pending = new ArrayList<>();
            long start = System.nanoTime();

            for (int i = 0; i < requests; i++) {
                pending.add(workers.submit(() -> {
                    long begin = System.nanoTime();
                    try {
                        HttpResponse<Void> response = client.send(
                                request, HttpResponse.BodyHandlers.discarding());
                        int status = response.statusCode();
                        boolean ok = status >= 200 && status < 300;
                        return new Sample(System.nanoTime() - begin, ok);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        return new Sample(System.nanoTime() - begin, false);
                    } catch (Exception ex) {
                        return new Sample(System.nanoTime() - begin, false);
                    }
                }));
            }

            List<Long> successfulLatencies = new ArrayList<>();
            int failed = 0;
            for (Future<Sample> future : pending) {
                Sample sample = future.get();
                if (sample.success()) {
                    successfulLatencies.add(sample.durationNanos());
                } else {
                    failed++;
                }
            }
            double seconds = (System.nanoTime() - start) / 1_000_000_000.0;
            Collections.sort(successfulLatencies);
            int ok = successfulLatencies.size();

            System.out.printf("sent=%d ok=%d failed=%d%n",
                    requests, ok, failed);
            System.out.printf("duration=%.3f s success_rps=%.2f%n",
                    seconds, ok / seconds);
            System.out.printf("success_latency_ms p50=%.3f p95=%.3f p99=%.3f%n",
                    percentile(successfulLatencies, 0.50),
                    percentile(successfulLatencies, 0.95),
                    percentile(successfulLatencies, 0.99));
        }
    }
}
```

Example usage against a **test service under your control**:

```bash
javac --release 24 HttpBaseline24.java

# SEPARATE warmup, discard these numbers from steady measurement.
java HttpBaseline24 http://127.0.0.1:8080/api/test-read 500 8

# Steady measurement; adjust URL and load within approved limits.
java HttpBaseline24 http://127.0.0.1:8080/api/test-read 5000 8
```

**Produced metrics:**

- `sent`: total requests sent; `ok`: **HTTP 2xx only**; `failed`: non-2xx HTTP or exception/timeout.
- `success_rps`: **successful** requests divided by total elapsed measurement time.
- `success_latency_ms`: p50/p95/p99 **of 2xx only** using the *nearest-rank* method.

**Do not equate 2xx latency with the entire SLO:** if timeouts/failures climb, those requests are excluded from percentiles. For release decisions, pair with timeout-budgeted histograms or open-loop tools recording every **scheduled arrival**, and enforce **separate error/timeout gates**. This program also **queues all 5,000 tasks upfront**, so reported latency excludes **load-generator queue wait time** — do not use it as an arrival-to-completion measurement. In real systems, also check request correctness, payload integrity, retries, HTTP statuses, and gateway metrics.

**Safety/reproducibility:** Do not increase `parallelism`/`requests` to hunt for saturation in production. Halt tests if errors spike or an authenticated endpoint isn't configured; use approved HTTP clients/tools for real transactions. The code outputs no sensitive data and sends no POSTs, though URLs may remain in shell history; avoid passing tokens in query strings.

## 11. Pre- and Post-Upgrade Baseline Procedure

### 11.1. Selecting Three Measurement Scenarios

| Scenario | JDK / flags | Question answered |
| --- | --- | --- |
| **A — Before** | Current **source JDK** with production config | What are startup, p99, RPS, and RSS today? |
| **B — Isolated JDK change** | **Target JDK** with **same app artifact, load, quotas, and compatible GC/heap flags** | What does changing only the JDK alter? |
| **C — Intended deployment** | Target JDK + independently chosen new optimizations/policies (e.g., valid AOT) | Does the final intended configuration meet SLOs? |

When baselining a JDK 17/21 system to **learn upgrading to JDK 24**, target B can be Java 24. **In 2026**, if production targets JDK 27 or another vendor-supported long-term JDK, use **that JDK as target** rather than deploying Java 24 merely because of module naming.

### 11.2. Typical Run Sequence

```text
1. Freeze artifact + dataset + JVM/OS/container configuration
2. Launch fresh process → measure startup/readiness/first request
3. Fixed-duration warmup or warmup until steady criteria
4. Steady-load window → collect latency, throughput, errors, CPU, RSS
5. Peak/burst-load window → measure tail latency, peak RSS, throttling
6. Recovery window → verify GC/memory/backlog return to normal
7. Export GC logs, JFR (diagnostic runs), metrics, and manifest
8. Tear down instance, archive run result, repeat under new run ID
```

**Never measure directly with JFR `profile`, NMT `detail`, or heap dumps active and compare against a run without them.** Collect **GC logs and low-overhead metrics** on all runs; execute separate **diagnostic runs** with extra instrumentation to explain regressions. If an organization runs continuous always-on JFR in production, enable identical JFR settings on both A and B.

### 11.3. Repeating Runs and Reducing Noise

- Repeat A/B on the **same reference hardware** or identically profiled nodes without uncontrolled background jobs.
- Alternate **A-B-B-A** or randomize and record timestamps/nodes to control for time-of-day/cache drift.
- Persist **raw time series and histograms** alongside aggregate percentiles; never log just a mean.
- For startup, report **cold-like** and **warm OS cache** separately; for throughput, report per arrival rate.
- Separate **warmup** from **measurement** windows by pre-defined rules; never inspect results first and selectively drop inconvenient outliers.

## 12. Illustrative Scorecard: Set Thresholds Upfront, Not After Seeing Results

A scorecard should be reviewed **before upgrading the JDK** by app teams, SREs, and SLO owners. Values below are **purely hypothetical** to illustrate decision-making:

| Metric | A — Source JDK | B — Target JDK | Hypothetical threshold | Assessment |
| --- | ---: | ---: | --- | --- |
| Startup p95 (process → ready) | 3.0 s | 3.2 s | **≤ 4.0 s** | Pass |
| First-request p99 | 110 ms | 118 ms | **≤ 150 ms** | Pass |
| Steady request p99 at 400 req/s | 74 ms | 89 ms | **≤ 80 ms** | **Fail** |
| Successful throughput at test capacity | 1,200 req/s | 1,260 req/s | **≥ 1,140 req/s** | Pass |
| Error/timeout rate at peak | 0.05% | 0.05% | **≤ 0.10%** | Pass |
| Peak container working set | 720 MiB | 805 MiB | **≤ 900 MiB** | Pass |
| Full GC or container OOM | 0 | 0 | **0** | Pass |

Even though target throughput rose, **p99 at SLO load** breached 80 ms: **do not roll out under current thresholds**. Investigate the cause and re-measure the **same workload**, or obtain explicit SLO-owner approval for a justified threshold change.

**Distinguish "absolute threshold" from "regression vs. baseline":** A p99 of 89 ms might still pass another SLO, yet represents roughly a **20%** increase from 74 ms. If an organization enforces a *regression budget* (e.g., max +10%), evaluate against that too. Thresholds are **engineering/business decisions**, not defaults supplied by the JDK.

### 12.1. Real Baselines Include Uncertainty

Instead of reporting "startup = 2.314 s" from one run, report **median + p95 + min/max or confidence intervals** across multiple runs. With p99 over only dozens of requests, estimates fluctuate wildly; gather larger sample sizes, especially for tail latency. Avoid mechanical statistical significance tests over a tiny handful of non-independent benchmark runs.

## 13. When Numbers Regress: Mapping Symptoms to Likely Causes

| Observed regression | Next data to check | Investigation hints |
| --- | --- | --- |
| **Startup increased** | Class loading/JIT/JFR startup, CDS/AOT logs, dependency init | Invalid AOT/CDS cache, cold app caches, lazy DNS/TLS/DB init |
| **Slow first request** | First trace, JIT, connection pools, TLS handshake | Service ready yet unwarmed or downstream cold |
| **p99 increased, throughput flat** | GC/safepoint logs, CPU throttling, locks, IO spikes | Tail dominated by GC, contention, or OS/network |
| **Throughput dropped at same arrival rate** | CPU per request, JFR allocation/compilation, DB saturation | Hot-path regression, backpressure, JIT shifts, or downstream bottleneck |
| **Throughput rose yet error rate rose** | HTTP outcomes, retries, queue depth, validation | Work not actually completing; reject as invalid optimization |
| **Heap used rose while RSS stayed flat** | GC logs, allocations, after-GC heap, NMT | Live-set/GC shift; may not raise container footprint |
| **RSS/container memory rose while heap stayed flat** | NMT committed, thread stacks, code cache, direct/JNI native, OS stats | Native/off-heap or accounting shift; do not "fix" by raising `-Xmx` |
| **OOM with `-Xmx` below limit** | Peak container working set, native memory, cgroup events | Heap is not the only consumer of RAM |
| **Fewer GCs yet worse p99** | GC pause distributions, concurrent CPU, request latency, scheduling | GC counts do not capture full application latency |
| **Starts fast, degrades over time** | Time-series RSS, live heap, GC frequency, queue/backlog | Leak, unbounded cache growth, memory pressure, or saturation |

### 13.1. JDK 24 Changes That Can Shift Measurements

In module **JAVA_VERSION_JAVA24**, topics like **AOT Class Loading & Linking (JEP 483)**, **Stream Gatherers**, **Class-File API**, **virtual threads/pinning (JEP 491)**, and GC updates can affect an application **when the app or VM actually exercises them**.

For instance, **JEP 491** alters how virtual threads interact with `synchronized` in JDK 24; it can boost scalability for workloads previously pinning many virtual threads. Yet upgrading the JDK **does not guarantee** your app uses virtual threads or that p99 will drop. Measure **thread counts, blocking, throughput, and p99** under identical load instead of quoting percentage gains from feature docs.

Similarly, switching collectors (ZGC/Shenandoah/G1) cannot be judged by **average GC pause** alone; collectors carry different CPU/heap overheads that can shift throughput. Hold the collector constant in isolation runs, then benchmark collector/tuning changes separately.

**JDK release notes inform hypotheses; they never substitute for real baselines**. Many changes trigger only when code exercises specific paths, while security/compatibility changes can halt startup before benchmarking even begins.

## 14. When Must Rollout Stop and Roll Back?

**A solid JDK upgrade plan sets explicit stop conditions:**

- **Startup/readiness:** process crash, removed JVM options, readiness exceeding budget, first request failing functionally.
- **Functionality:** business outputs differ from baseline, serialization/protocol errors, incompatible TLS or cryptography provider behavior.
- **Latency:** p95/p99 breaches SLO or regression budget on priority workloads.
- **Throughput:** reduced sustained-load capacity or growing backlogs.
- **Memory:** peak container memory approaches limit, OOMKill, repeated Full GCs, unbounded native growth.
- **Reliability:** rising errors/timeouts, stuck threads, deadlocks, connection saturation.

**Canary rollouts** should compare new-JDK instances against baseline instances **concurrently**, under matching endpoint/payload mixes and node specs — not this morning's release against last week's average. Define clear thresholds and windows, such as **p99 breaching threshold across consecutive windows under identical load** or **even a single OOMKill**. Never extend a canary by discarding bad data points.

When rolling back, restore the baseline's **JDK artifact, flags, container image, startup config, and release config**. If schemas/protocols already advanced, **never** assume reverting the JVM automatically reverses data changes.

## 15. Common Measurement Mistakes

| Bad practice | Why it is wrong | How to fix |
| --- | --- | --- |
| Running `time java -version` and calling it service startup | Loads no app/classpath/dependencies/network | Measure process launch → readiness/first transaction |
| Measuring `System.nanoTime()` in `main` as full startup | Omits JVM startup prior to `main` | Use external stopwatch and real health probe |
| Running once and concluding | High OS/JIT/cache variance | Repeat runs and store distributions |
| Comparing JDK 21 + G1 vs. JDK 24 + ZGC + AOT as "JDK upgrade effect" | Multiple variables changed at once | Separate isolation run and optimization run |
| Comparing A's steady load against B's cold start | Different JVM lifecycle stages | Separate startup/warmup/steady/peak/recovery |
| Checking p99 without failure rates | Timeouts may be dropped from histograms | Report errors/timeouts alongside latency |
| Using closed-loop to claim p99 at fixed arrival rate | Coordinated omission | Use open-loop when traffic model requires it |
| Shrinking payloads on the new JDK | Less business work performed | Use identical datasets and response validation |
| Measuring heap used while ignoring RSS/container limit | Native/off-heap can still trigger OOM | Measure heap + NMT + RSS/container working set |
| Adding NMT reserved to RSS | Reserved is virtual address space, not resident RAM | Report reserved/committed/RSS separately |
| Enabling NMT `detail` only on B | Instrumentation overhead skews comparison | Dedicated diagnostic pass or match A/B settings |
| Taking heap dumps during steady p99 windows | Causes heavy pauses and IO | Move to diagnostic runs |
| "GC count dropped so the release must be faster" | Concurrent GC CPU/latency may differ | Compare throughput, p99, CPU, and headroom |
| Not knowing which JVM flags were active | Env/launcher/agents injected flags | Save redacted effective options and JDK build |
| Probing readiness through an old load balancer | Might hit an old replica | Probe the newly launched instance/pod directly |
| Reusing AOT caches from a different JDK | Cache is bound to app/release/platform | Build/retrain cache per target release docs |

## 16. Baseline Handover Checklist and Official Sources

### Execution Checklist

1. **Choose a security-supported target JDK** per vendor policy; keep Java 24 as a learning milestone where suitable.
2. **Record artifact SHA, configuration, JDK vendor/build, flags, CPU/memory quotas, GC/CDS/AOT state, and test dataset** per run.
3. **Define readiness and first business transaction**, measuring from **process launch** with consistent polling/harnesses.
4. **Separate cold-like, warmup, steady-state, peak, and recovery**, never pooling p99 across phases.
5. **Collect p50/p95/p99 and failures/timeouts** per transaction/endpoint from client or true end-to-end telemetry.
6. **Measure successful throughput** at identical arrival rates, concurrency, and correctness, distinguishing closed vs. open loop.
7. **Measure heap, NMT, RSS/container working set, and peaks/OOMs**, never equating `-Xmx` with total JVM RAM.
8. **Use GC logs, JFR, and `jcmd` mindful of overhead**, avoiding asymmetric NMT/JFR profiling across A and B.
9. **Repeat A/B and alternate run order**, recording detailed results, timestamps, nodes, and error budgets.
10. **Lock scorecards before measuring** with absolute SLOs and regression budgets; never move thresholds after seeing data.
11. **Run isolation first, intended-configuration second**; introduce AOT/CDS and collector/tuning changes in separate steps.
12. **Apply canary and gated rollback**, tracking readiness, p99, RPS, errors, peak memory, and OOMs.

### Official Sources Still Applicable

1. [Oracle Java 24 Migration Guide — Preparing for Migration](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html): testing the app on the target JDK, updating dependencies, checking flags, APIs, and behavior.
2. [Oracle Java 27 Migration Guide — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): confirming compatibility and testing steps remain valid on newer JDKs.
3. [Oracle Java 24 — `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) and [Oracle Java 27 — `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xlog`, JFR startup flags, container ergonomics, CDS/AOT, and JVM tuning.
4. [Oracle Java 24 — `jcmd` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html): `VM.command_line`, `VM.flags`, `GC.heap_info`, `JFR.start/dump`, `VM.native_memory`, and impact warnings.
5. [Oracle Java 24 — `jfr` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html): `summary`, `print`, `view`, `metadata`, and recording analysis.
6. [Oracle Java 24 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/24/troubleshoot/diagnostic-tools.html): NMT reserved/committed, `baseline`/`summary.diff`, tool overhead, heap/thread management.
7. [Oracle Java 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): confirming NMT/JFR/`jcmd` remain proper tools.
8. [Oracle Java 24 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-collector-implementation.html): reading `-Xlog:gc*`, GC durations, young/full cycles, and before/after GC memory.
9. [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache and its **JDK 24** startup/warmup impact.
10. [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): example runtime impact **only when workloads have matching virtual threads and locking patterns**.
11. [Oracle Java 24 — Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/24/troubleshoot/troubleshooting-memory-leaks.html): GC logs/JFR and limits of leak/footprint measurements.

**Conclusion:** A good baseline is not a table listing `java --version` alongside a one-off p99 number, but a **reproducible measurement**: identical work, identical conditions, covering all four pillars — **startup, latency, throughput, footprint** — explained by **errors/CPU/GC**, backed by raw data and **pre-defined rollout/rollback thresholds**. Only then can you separate the impact of **upgrading the JDK** from **application or infrastructure changes**.
