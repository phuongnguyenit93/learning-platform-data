# Measuring Startup Time, Memory Usage, Initial Latency, and Steady-State Performance

## 1. Measuring What the AOT Cache Can Actually Improve

A Java server application typically goes through four performance phases that are easily conflated:

1. **JVM and application startup:** creating the process, initializing the VM, loading/linking classes, building the Spring context or framework container, opening connection pools, and transitioning to the ready state.
2. **First-request latency:** the first request may trigger lazy initialization, metadata loading, serializer creation, template compilation, driver loading, or JIT compilation of newly invoked methods.
3. **Warm-up:** the JVM continues collecting profiles, JIT-compiling code, optimizing hot call paths, and stabilizing application caches.
4. **Steady-state performance:** after the workload and JVM reach a relatively stable state, measuring throughput, p95/p99 latency, CPU, allocation, and GC.

**HotSpot's AOT cache in Java 25** shifts part of the preparation work from application runtime to an earlier training/assembly phase. The cache can help reduce class loading/linking work and data preparation; JEP 515 also adds method execution profiles from training so the JIT has data earlier when the JVM starts.

This does not mean the application has been compiled into a native executable, does not eliminate the JIT, and does not guarantee higher steady-state throughput. Measurement targets must be kept separate:

| Metric | Question to answer | How can AOT affect it? |
| --- | --- | --- |
| Process startup | How long from JVM launch until the process begins running? | May reduce VM/class initialization work |
| Time to readiness | How long from start until the readiness endpoint is ready? | May reduce startup; still depends on framework, I/O, and dependencies |
| First-request latency | How long does the first request after readiness take? | May reduce class loading/JIT/lazy setup, yet does not eliminate lazy initialization |
| Warm-up duration | How long until latency/throughput stabilizes? | Method profiles may help the JIT optimize earlier |
| Steady-state throughput | Once warm, how many requests/second can the system handle? | Usually changes little; must measure empirically |
| p95/p99 latency | Does the latency distribution tail improve? | May improve in early phases; GC, locks, DB, and network still dominate |
| Heap / RSS / PSS | How much memory does the application use? | May change footprint; must not be assumed to decrease |
| CPU and GC | Is there less startup/compilation/GC work? | May change during startup/warm-up; must measure per workload |

### 1.1. The AOT cache is not Native Image

The AOT cache is an **optimization for the HotSpot JVM**. The application still runs on the JVM, retaining the runtime, garbage collector, and JIT compiler. The cache can store pre-prepared artifacts such as class data, pre-prepared heap objects, and method profiles; the JIT can still compile and optimize in production.

`Native Image` is a different technology that builds a native executable through a separate build process. Do not use Native Image benchmark results to draw conclusions about the effectiveness of HotSpot's AOT cache.

### 1.2. What must not be assumed

- The cache does not automatically fix an endpoint slowed by SQL, networking, lock contention, or poor algorithms.
- The cache does not guarantee the first request has no remaining lazy initialization.
- Method profiles in the cache do not replace the JIT observing production workloads; the JVM can continue profiling and optimizing.
- The cache does not automatically reduce heap, RSS, or container memory limits.
- A cache built from an unrepresentative training workload may fail to help production execution paths.
- One faster run is insufficient to prove effectiveness; multiple iterations and distribution comparisons are required.

## 2. Java 24–25 Milestones and Current Status

The AOT cache was introduced in **JDK 24 via JEP 483 — Ahead-of-Time Class Loading and Linking**. Java 25 adds two significant enhancements:

| JEP | Available in | Significance |
| --- | --- | --- |
| **JEP 483 — Ahead-of-Time Class Loading and Linking** | JDK 24 | AOT cache and training → assembly → production workflow to reuse class loading/linking data |
| **JEP 514 — Ahead-of-Time Command-Line Ergonomics** | JDK 25 | Simplifies cache creation commands for common cases; removes manual management of every step |
| **JEP 515 — Ahead-of-Time Method Profiling** | JDK 25 | Includes method execution profiles from training in the AOT cache so the JIT has earlier information at startup |

**Java 25 is the primary milestone of this lesson.** The examples below use current JDK 25 AOT cache commands. Do not take Leyden preview workflows or experimental flags from before JEP 483/514/515 were integrated as production workflows.

### 2.1. Three phases still essential to understand

```mermaid
flowchart LR
    A["Training<br/>Run representative workload"] --> B["AOT configuration<br/>Class info and method profiles"]
    B --> C["Assembly<br/>Create .aot file"]
    C --> D["Production<br/>Load AOT cache"]
    D --> E["JIT continues optimizing<br/>per real workload"]
```

- **Training:** run the application with a sufficiently representative workload so the JVM gathers useful information.
- **Assembly:** use the training data to produce a cache file usable by the JVM in subsequent runs.
- **Production:** launch the application with a compatible cache to leverage the pre-prepared data.

With Java 25, the common workflow is simplified via `-XX:AOTCacheOutput`; the JVM handles recording and subsequent assembly automatically. Understanding the three phases remains necessary to design training properly and diagnose why a cache is unused.

### 2.2. Factors tied to a cache

Oracle JDK 25 describes the cache as tied to the combination of:

- A specific application, expressed via `-classpath`, `-jar`, or `--module-path`.
- The JDK release used to create the cache.
- The operating system and CPU architecture.

When any factor changes, recreate the cache. In production pipelines, use the same JDK vendor/build, application version, dependency artifacts, launch options, and architectural environment across training/assembly and production. Incompatible JVM options can also prevent the cache from loading.

### 2.3. Distinguishing the AOT cache from benchmark profiles

The `.aot` file is an artifact for the JVM; it is not a benchmark result, JFR file, or user data profile. The `.aotconfig` file is configuration/training data in the explicit workflow. Startup, memory, and latency measurement results must be stored separately as benchmark metrics, dashboards, or reports.

## 3. Preparing a Repeatable Measurement Environment

Before creating a cache or comparing performance, lock down variables that could skew results.

### 3.1. Fix the application and runtime

Record for every measurement pass:

| Attribute | Examples to record |
| --- | --- |
| JDK | Vendor, full version, build number, `JAVA_HOME` path |
| Application | Commit/build ID, JAR checksum, or image digest |
| Dependencies | Dependency lock list and artifact checksums |
| OS/CPU | OS release, architecture, CPU model, allocated core count |
| Container | CPU quota, memory limit, cgroup version, base image |
| JVM options | Heap, GC, module/class path, system properties, agents |
| AOT | Cache file, checksum, training date, command line |
| Workload | Routes, payloads, concurrency, request rate, dataset |
| External dependencies | DB/cache/queue versions, network location, connection pool |

Do not change `-Xms`, `-Xmx`, collector, CPU count, thread pools, heap limits, or database configuration between the two test groups if the goal is isolating AOT's impact. Changing multiple variables simultaneously makes it impossible to tell where improvements come from.

### 3.2. Separating a cold process from a cold operating-system page cache

A **cold JVM start** means launching a new JVM process. This does not necessarily mean a **cold OS page cache**: the operating system may already hold the JAR, native libraries, or AOT file in RAM from an earlier run.

When measuring cold starts:

- Use a fresh process for each run.
- Alternate baseline and AOT runs to reduce bias from host load over time.
- Explicitly note whether the page cache is warm or cold under test conditions.
- Do not arbitrarily flush the OS page cache on a production host; doing so affects other processes and does not reflect typical conditions.
- Measure cold starts and warm page-cache starts separately if both matter.

### 3.3. Selecting a representative training workload

Training should cover critical production flows, such as:

- Framework and core component initialization.
- Common read/write routes, authentication, and authorization.
- Serialization/deserialization, validation, mapping, and data queries.
- Conditional branches, error handling, retries, and commonly used client integrations.
- Code paths that would be skipped if calling only the health endpoint.

Do not merely hit `/actuator/health` and conclude the cache is well trained. A health check may not load serializers, repositories, business services, or hot methods.

Use synthetic or sanitized data. Training must not process payments, send emails, emit production events, or write real business data. All side effects must be disabled or directed to an isolated environment.

## 4. Creating and Operating the AOT Cache on Java 25

### 4.1. Short workflow with JEP 514

With JDK 25, common cases can create a cache in a single command:

```bash
# Run training on the exact JDK 25 and application to deploy.
# AOTMode defaults to auto; AOTCacheOutput activates recording.
java -XX:AOTCacheOutput=build/aot/app.aot -jar app.jar
```

During this run, the application executes the training workload. When recording finishes, the JVM performs the subsequent assembly step to create `app.aot`. If the application is a long-running server, you can end recording proactively using the diagnostic command `jcmd` after the training workload completes.

```bash
# Find the JVM PID
jcmd -l

# End AOT recording after running sufficient representative workload
jcmd <pid> AOT.end_recording
```

When a training application exits normally, recording also ends per the JVM lifecycle. For always-on services, `AOT.end_recording` ends training without embedding training logic into application code.

Use the proper cache path in artifact output; ensure the directory exists and the process has write permission. Do not run multiple training processes writing concurrently to the same `.aot` file.

### 4.2. Explicit workflow with AOT configuration

When needing to separate training and assembly into two independent CI steps, specify an `.aotconfig` file:

```bash
# 1. Training: run the application with a representative workload
java -XX:AOTMode=record \
     -XX:AOTConfiguration=build/aot/app.aotconfig \
     -jar app.jar

# 2. Assembly: create the AOT cache from the training configuration
# The application does not execute main during the create phase.
java -XX:AOTMode=create \
     -XX:AOTConfiguration=build/aot/app.aotconfig \
     -XX:AOTCache=build/aot/app.aot \
     -jar app.jar
```

The explicit workflow is useful when wanting to save training configuration as a separate artifact, inspect it before assembly, or run assembly in a different stage. For typical cases, JEP 514 lets you use `-XX:AOTCacheOutput` and have the JVM handle the steps automatically.

### 4.3. Running production with the cache

In production, use `AOTMode=auto` so the application continues running normally if the cache cannot be loaded:

```bash
java -XX:AOTMode=auto \
     -XX:AOTCache=build/aot/app.aot \
     -jar app.jar
```

`auto` is the safer choice for typical deployments: if the cache is valid, the JVM uses it; if the cache is missing or incompatible, the JVM continues running without the cache. This behavior is helpful when the command line may be altered by container environments, agents, or deployment platforms.

You can use `-XX:AOTMode=on` to **fail fast** when verifying the cache must load, though this mode prevents the application from starting if the cache is incompatible. Use it only in purposeful checks/canaries, not as the default for all production deployments.

### 4.4. Diagnosing why a cache fails to load

Enable unified logging:

```bash
java -XX:AOTMode=auto \
     -XX:AOTCache=build/aot/app.aot \
     -Xlog:aot \
     -jar app.jar
```

Logs help reveal whether the cache was used or skipped due to a mismatch. When comparing production and training, verify:

- JDK release and build.
- JAR/application checksum, classpath/module path.
- OS and CPU architecture.
- JVM options, module options, and active agents.
- Cache file path, read permissions, and checksum.

Do not conclude "AOT was used" merely because `app.aot` exists. Read the logs and confirm the cache loaded in the exact process.

### 4.5. Mode choices to remember

| Mode | Purpose | Behavior |
| --- | --- | --- |
| `auto` | Default mode, suited for production | Automatically chooses record/on/off based on cache options and loadability |
| `record` | Training | Runs the application to collect training data |
| `create` | Assembly | Reads `AOTConfiguration` and writes the AOT cache; does not run application workload |
| `on` | Production fail-fast | Requires the cache to load; compatibility errors cause the JVM to exit |
| `off` | Uncached baseline | Disables the AOT cache for that run |

`-XX:AOTCache` and `-XX:AOTCacheOutput` cannot be used simultaneously on the same command line. `-XX:AOTConfiguration` is used when explicit workflow control is needed; Java 25's short workflow does not require manually managing this file.

## 5. Measuring Startup Time and Time-to-Readiness

### 5.1. Define the start and end points

For an HTTP service, define:

```text
process_start       = timestamp when the launcher creates the JVM process
readiness_success   = timestamp when the first readiness probe returns ready status
startup_to_ready    = readiness_success - process_start
```

Do not default to the `Started Application` log timestamp if the service still needs to register endpoints, initialize connections, or wait on dependencies. It is best to measure from outside the process using the readiness endpoint or the orchestration platform's readiness signal.

For a short-lived CLI program, you can measure process time from launcher invocation to exit. For a continuously running server, however, `time java -jar app.jar` will not return until the process stops; a dedicated harness is required to measure from process start to readiness.

### 5.2. Example polling readiness on Linux with GNU coreutils

Illustrative example for an application with a readiness endpoint at `/actuator/health/readiness` and port `8080`:

```bash
#!/usr/bin/env bash
set -euo pipefail

START_NS=$(date +%s%N)
java -XX:AOTMode=auto -XX:AOTCache=build/aot/app.aot \
     -jar app.jar &
APP_PID=$!

cleanup() {
  kill "$APP_PID" 2>/dev/null || true
  wait "$APP_PID" 2>/dev/null || true
}
trap cleanup EXIT

until curl --fail --silent \
    http://127.0.0.1:8080/actuator/health/readiness >/dev/null; do
  if ! kill -0 "$APP_PID" 2>/dev/null; then
    echo "Application exited before readiness" >&2
    exit 1
  fi
  sleep 0.05
done

END_NS=$(date +%s%N)
awk -v start="$START_NS" -v end="$END_NS" \
  'BEGIN { printf "time-to-ready: %.3f s\n", (end-start)/1000000000 }'

# Here the harness can run first-request / load tests before cleanup.
sleep 2
```

This is a simple local process harness, not a complete benchmarking tool. `date +%s%N` in the example uses GNU coreutils on Linux and reads wall-clock time; for accurate benchmarks, use a harness with a monotonic clock such as `System.nanoTime()` in Java. In CI, record process start and readiness success using the same time source; run multiple iterations and save every sample. If the readiness probe requires authentication, TLS, or routing through a proxy, measure the exact path production users actually take.

### 5.3. Example polling readiness on Windows PowerShell

```powershell
$clock = [System.Diagnostics.Stopwatch]::StartNew()
$process = Start-Process -FilePath "java" -ArgumentList @(
    "-XX:AOTMode=auto",
    "-XX:AOTCache=build/aot/app.aot",
    "-jar",
    "app.jar"
) -PassThru -NoNewWindow

$ready = $false
while (-not $ready -and -not $process.HasExited) {
    try {
        $response = Invoke-WebRequest -UseBasicParsing `
            -Uri "http://127.0.0.1:8080/actuator/health/readiness" `
            -TimeoutSec 1
        $ready = ($response.StatusCode -eq 200)
    } catch {
        Start-Sleep -Milliseconds 50
    }
}

$clock.Stop()
if (-not $ready) {
    throw "Application exited before readiness"
}
"Time-to-ready: {0:N3} s" -f $clock.Elapsed.TotalSeconds
```

This is also a local measurement harness. Run first-request and load tests after readiness succeeds, then stop the application using the service's normal shutdown mechanism. Do not compare a Windows polling script against a Linux script with different timeouts/intervals without normalizing probe frequency.

### 5.4. Measuring process startup vs. time-to-readiness

You can also capture internal milestones such as JVM startup time, framework context refresh time, connection pool readiness time, and when the application emits a readiness event. These milestones help pinpoint which part improved:

| Milestone | How to measure | Meaning |
| --- | --- | --- |
| JVM startup | JFR/application startup events and process timestamp | JVM work |
| Framework initialization | Framework logs/metrics | Component scanning, DI, auto-configuration |
| Dependency ready | Pool/client metrics/logs | DB, cache, queue |
| Service readiness | External probe | Moment valid requests are accepted |
| First request complete | Client-side latency | Cost of the first request |

If AOT reduces JVM time while the framework still spends significant time initializing, time-to-readiness may improve only partially. This is why external and internal milestones must be measured together.

## 6. Measuring First-Request Latency and the Warm-Up Curve

### 6.1. First request is a distinct measurement

Once readiness succeeds, send a single representative request and measure from the client side:

```bash
curl --silent --show-error \
     --output /dev/null \
     --write-out 'first_request_seconds=%{time_total}\n' \
     http://127.0.0.1:8080/api/orders/ORD-100
```

Perform this measurement on **a fresh process for every iteration** if the target is the first request after startup. Record whether the HTTP connection is fresh or keep-alive; TLS handshakes, DNS, and load balancers can alter the numbers. To measure pure server processing cost, also run the benchmark from a client on the same host/network and use identical connection management for both baseline and AOT.

Do not use health-check timing as first-request latency. Health endpoints generally do not traverse the same code paths as business use cases. Pick a representative request with a stable payload and controlled test dependencies.

### 6.2. Measuring requests 1, 2, 10, 100, and post-warm-up

A single initial request does not describe convergence speed. Record latency by request count or over time:

| Milestone | What to observe |
| --- | --- |
| Request 1 | Lazy initialization, class loading, initial JIT, connection setup |
| Requests 2–10 | Whether initializers/caches created on the first call are reused |
| Request 100 | Whether the JVM has accumulated more profiles and compiled code |
| After 30–60 seconds | Whether the latency/throughput curve is stabilizing |
| After sustained load | Whether GC, code cache pressure, or latency distribution shifts occur |

Numbers like 1, 10, 100, or 30–60 seconds are **suggested observation checkpoints**, not optimal thresholds for every application. For high-volume systems or rare routes, adjust according to actual traffic and SLOs.

### 6.3. Creating a purposeful warm-up workload

Both the training workload and the benchmark warm-up workload should be defined as repeatable scripts:

- Read/write route ratios close to production.
- Representative payloads, data sizes, and cache states.
- Less frequent routes that are critical for CPU/latency.
- Error, validation, and serialization branches that can impact startup.
- Concurrency and request rates similar to the target environment.
- Enough invocations to trigger methods that normally become hot.

If training hits only one simple route, method profiles may reflect that path without representing other business flows. The JIT will still adapt in production, yet early warm-up gains may shrink or become erratic.

### 6.4. Use the same workload, but separate training from benchmark results

Do not measure performance using the training process itself and compare it directly against a cached production process. Training runs incur recording overhead, cache generation, and separate workloads. Instead:

1. Create the cache in a training environment.
2. Launch a fresh process with the cache.
3. Launch a fresh baseline process without the AOT cache.
4. Replay the exact same first-request/warm-up/load test scenario.
5. Record results independently; do not add training/assembly time to production startup.

## 7. Measuring Steady-State Performance

### 7.1. Define steady state before measuring

Steady state is the phase where latency, throughput, CPU, allocation, and GC reach relatively stable distributions under a constant workload. Do not merely wait an arbitrary duration and start measuring. Track the curves and choose the start point after:

- Throughput stops climbing rapidly from JIT warm-up.
- p95/p99 latency stops dropping significantly across consecutive windows.
- CPU and allocation rates show no large trends from initial setup.
- Connection pools, application caches, and datasets are in a defined state.

For systems with continuously varying load, steady state may be a distribution band rather than a fixed point. Record the measurement window and selection criteria explicitly.

### 7.2. Run controlled load

Load testing tools such as k6, wrk, Gatling, or hey can be used. Example with `wrk`:

```bash
wrk -t4 -c40 -d3m --latency \
    http://127.0.0.1:8080/api/orders/ORD-100
```

The parameters above are only illustrative. Select thread counts and concurrency according to test machine capacity and target load. If the client load generator saturates its CPU or sits across an unstable network, the measurements no longer reflect JVM performance alone.

Each run should hold constant:

- Offered load or concurrency.
- Route ratios and payloads.
- Data volume, cache state, and DB connection pool.
- JVM heap, GC, CPU quota, and memory limits.
- Warm-up duration and measurement collection window.

### 7.3. Metrics to compare

| Group | Metrics | How to interpret |
| --- | --- | --- |
| Throughput | Requests/second | Processing capacity under constant load |
| Latency | p50, p95, p99 | Median and tail latency |
| Errors | HTTP error rate, timeouts, retries | Trading errors for speed is not an improvement |
| CPU | CPU utilization, CPU time/request | Check if reduced startup work affects sustained CPU |
| Allocation | Bytes allocated/request, allocation rate | Distinguish reduced startup allocation from steady allocation |
| GC | GC count, pause time, concurrent cycles | Check GC-induced tail latency |
| JIT | Compilation count/time, code cache | Understand warm-up and compile pressure |

**The AOT cache is not a general-purpose throughput accelerator.** If steady-state throughput is unchanged while time-to-ready and first-request latency improve, that can still be a successful outcome for serverless, autoscaling, or short-lived applications. Conversely, a service running continuously for days may gain little from faster startup; weigh the costs of training, build artifacts, and cache operations.

### 7.4. Do not mix steady state with warm-up

Exclude early requests from steady-state percentile calculations when the goal is measuring steady state. Report separately:

- First request and initial requests.
- Warm-up window.
- Steady-state window.

Merging everything into one histogram unfairly penalizes a variant with a longer warm-up despite identical steady state, or hides a slow first request behind millions of subsequent fast requests.

## 8. Measuring Memory Usage: Heap, Native Memory, and Process Footprint

### 8.1. Heap is not the entirety of JVM memory

A Java process consumes multiple memory regions:

```mermaid
flowchart TD
    A["Process memory"] --> B["Java heap"]
    A --> C["Metaspace / class metadata"]
    A --> D["Code cache / JIT code"]
    A --> E["Thread stacks"]
    A --> F["Direct buffers / native libraries"]
    A --> G["GC structures / VM internals"]
    A --> H["Mapped files / AOT cache pages"]
```

`-Xmx` only caps the maximum Java heap. It excludes native allocations, thread stacks, code cache, direct buffers, shared mappings, and page residency. Therefore, do not conclude container memory dropped solely because `GC.heap_info` reports lower heap used.

### 8.2. Distinguishing memory metrics

| Metric | Meaning | Tool / source |
| --- | --- | --- |
| Heap used | Volume of live objects in use | JMX, JFR, `jcmd GC.heap_info` |
| Heap committed | Heap committed by the JVM from the OS | JMX / `jcmd` |
| RSS | Pages currently resident in RAM for the process | OS process metrics |
| PSS | RSS divided proportionally among processes mapping shared pages | Linux `/proc/<pid>/smaps_rollup` |
| Private bytes | Private memory committed by the process on Windows | `Get-Process` |
| Native memory categories | Metaspace, threads, code, GC, and VM native allocations tracked by NMT | Native Memory Tracking |
| AOT cache file size | Size of the cache file on disk | Filesystem metadata |

When multiple JVMs share cache pages, **RSS may count the entire shared pages toward each process**, causing total RSS to be double-counted. PSS is more informative when assessing true RAM cost on Linux. On Windows, Working Set can also include shared pages; document the metric and interpretation clearly.

### 8.3. Reading heap with `jcmd`

Get the PID and heap details:

```bash
jcmd -l
jcmd <pid> GC.heap_info
```

`GC.heap_info` has medium impact according to `jcmd` documentation; use it for snapshots rather than calling it continuously during latency-sensitive benchmarks. For longitudinal tracking, use properly configured JMX/metrics or JFR.

### 8.4. Reading native memory with NMT

To use Native Memory Tracking, enable it at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary \
     -XX:AOTMode=auto \
     -XX:AOTCache=build/aot/app.aot \
     -jar app.jar
```

Then query:

```bash
jcmd <pid> VM.native_memory summary
```

NMT introduces overhead and does not track every byte allocated by external native libraries. Run NMT in a dedicated diagnostic pass; do not mix NMT-on results into primary low-overhead performance benchmarks.

### 8.5. Reading RSS/PSS by operating system

On Linux, inspect the process and `smaps_rollup`:

```bash
ps -o pid,rss,vsz,comm -p <pid>
cat /proc/<pid>/smaps_rollup
```

The `Pss` field in `smaps_rollup` is useful when evaluating shared AOT/CDS mapped pages. To measure the whole container, also track cgroup memory current/peak; one JVM's RSS does not represent the total memory charged against container quotas.

On Windows PowerShell:

```powershell
Get-Process -Id <pid> |
  Select-Object Id, WorkingSet64, PrivateMemorySize64
```

`WorkingSet64` is the process working set; `PrivateMemorySize64` is private committed memory. Record these metrics alongside container/VM RAM limits and do not equate them to PSS.

### 8.6. Does the AOT cache reduce memory?

There is no guarantee total process memory will decrease. AOT can alter how class data and objects are loaded/mapped; some pages may be shared while certain structures still consume resident memory. Results depend on:

- How many classes/objects are cached and how the application uses them.
- How many processes share the same cache on the same host.
- Heap sizing and collector.
- Metaspace, code cache, thread count, and native buffers.
- OS page cache, memory mapping, and container accounting.

A minimum report needs **heap used/committed, RSS or PSS, private/native memory, and cache file size**. Heap used alone is an incomplete memory measurement.

## 9. Using JFR to Understand Why Startup and Warm-Up Change

### 9.1. JFR provides evidence behind the timings

Benchmark clocks tell **how long**; JDK Flight Recorder (JFR) helps locate **what work took the time**. For AOT measurements, useful event groups include:

- JVM/application startup and class loading.
- JIT compilation, compiler activity, and code cache.
- Garbage collection, allocation, and heap summaries.
- Thread starts, monitor contention, and socket/file I/O if they sit on the startup path.
- Custom application events for framework lifecycles or request boundaries.

JFR includes two built-in configurations: `default` has lower overhead and suits continuous recording; `profile` collects more detail but may affect performance. Use `default` for long-term observation; use `profile` briefly for investigation.

### 9.2. Recording JFR right from startup

Recording can be enabled directly on the command line:

```bash
java -XX:StartFlightRecording:filename=baseline-startup.jfr,settings=profile,dumponexit=true \
     -XX:AOTMode=off \
     -jar app.jar
```

Repeat with the cache:

```bash
java -XX:StartFlightRecording:filename=aot-startup.jfr,settings=profile,dumponexit=true \
     -XX:AOTMode=auto \
     -XX:AOTCache=build/aot/app.aot \
     -jar app.jar
```

The example uses `profile` to investigate startup; for accurate timing comparisons, run additional benchmarks **without JFR** because instrumentation and event recording incur overhead. Ensure both passes use identical JFR settings during relative analysis.

### 9.3. Starting a recording on a running process

If the application is already running, use `jcmd`:

```bash
jcmd <pid> JFR.start name=Warmup settings=profile \
     duration=3m filename=warmup.jfr
jcmd <pid> JFR.check
```

Once the recording completes, inspect summaries and events:

```bash
jfr summary warmup.jfr
jfr view all-views warmup.jfr
jfr print --categories GC warmup.jfr
```

`jfr summary` shows event counts and recording size; `jfr view` aggregates events into views; `jfr print` outputs filtered events. You can open `.jfr` files in Java Mission Control to analyze timelines, threads, allocations, and compilations.

### 9.4. Reading signals in recordings

| Signal | Follow-up question |
| --- | --- |
| Reduced class loading/linking | Did the AOT cache reduce JVM class-preparation work? |
| Framework startup still long | Are component scanning, reflection, bean initialization, or network calls dominating? |
| Heavy JIT compilation during warm-up | Did method profiles help hot methods get optimized sooner? |
| GC pauses near first request | Is there a startup allocation spike or unsuitable heap sizing? |
| Blocked threads during readiness | Are DB connections, DNS, file I/O, or locks blocking startup? |
| Large allocations on first request | Are lazy initialization or serializers/caches creating objects for the first time? |

Do not draw conclusions from a single isolated event. Correlate the JFR timeline with client-side latency, readiness timestamps, and load-generator metrics. If an event aligns with a slow request, inspect stack traces and thread states before determining root cause.

### 9.5. Distinguishing JFR profiling from AOT training

JFR recording is for **observation and diagnostics**. AOT training is for **collecting data to build a cache**. Both can happen during the same run, yet they are neither the same file nor the same mechanism.

- `.jfr` is a recording for event analysis.
- `.aotconfig` is training data for assembly in the explicit workflow.
- `.aot` is the AOT cache loaded by the JVM in production.

Do not pass a JFR file as input to `AOTCache`, and do not substitute an AOT cache for JFR when investigating a slow request.

## 10. Designing an A/B Benchmark Matrix

### 10.1. Two configurations to compare

With the exact same JDK 25 and application binary, compare at least:

| Variant | Primary JVM options | Purpose |
| --- | --- | --- |
| Baseline | `-XX:AOTMode=off` | No custom AOT cache used |
| AOT | `-XX:AOTMode=auto -XX:AOTCache=app.aot` | Load cache if valid; fall back if unloadable |

Keep other options identical, such as `-Xms`, `-Xmx`, collector, CPU/memory quotas, classpath/module path, system properties, and agents. When evaluating the effect of AOT method profiles, remember Java 25 writes profiles into the cache during training; do not accidentally compare a cache trained against a different workload.

### 10.2. Phase-by-phase matrix

| Phase | Baseline | AOT | Key metrics |
| --- | --- | --- | --- |
| Process start → readiness | JVM without AOT cache | JVM loads cache | Time-to-ready |
| First request | Fresh process, first request | Fresh process, first request | First-request latency |
| Warm-up | Same route mix and duration | Same route mix and duration | Latency curve, JIT compilation, CPU |
| Steady state | Same offered load | Same offered load | Throughput, p95/p99, error rate |
| Memory | Same timestamp and workload | Same timestamp and workload | Heap, RSS/PSS, native memory |
| Artifact | No custom AOT cache | Cache file present | Build time, cache size, deployment cost |

### 10.3. Repetition, alternation, and reporting distributions

A practical workflow:

1. Build the AOT cache from a versioned training workload.
2. Launch multiple fresh processes for baseline and AOT.
3. Alternate order, e.g., baseline → AOT → AOT → baseline, to reduce thermal or host-load drift.
4. Measure readiness, first request, and steady state in separate windows.
5. Store every sample, not just averages.
6. Report medians and spread; for request latency, report p50/p95/p99 along with error rate.
7. Repeat on machines/containers representative of production.

Do not pick the fastest single run as the result. Startup times fluctuate due to OS page cache, CPU scheduling, background processes, storage, and dependency readiness.

### 10.4. Sample reporting table

Use the following table for each build. Empty cells must be filled with real measurements; **do not treat illustrative numbers as performance guarantees**.

| Metric | Baseline | AOT | Difference |
| --- | ---: | ---: | ---: |
| Time-to-ready median (ms) | — | — | — |
| First request p50 (ms) | — | — | — |
| First request p95 (ms) | — | — | — |
| Warm-up to plateau (s) | — | — | — |
| Steady-state throughput (req/s) | — | — | — |
| Steady-state p95 (ms) | — | — | — |
| Steady-state p99 (ms) | — | — | — |
| Error rate (%) | — | — | — |
| Heap used at fixed checkpoint (MB) | — | — | — |
| RSS/PSS at fixed checkpoint (MB) | — | — | — |
| Native memory (MB) | — | — | — |
| AOT cache size (MB) | N/A | — | — |
| Training + assembly time (s) | N/A | — | — |

Compute percentage differences only when both sides share the same units and measurement method. For example, for startup time, compute `(baseline - aot) / baseline × 100`; explicitly note positive values indicate time reduction. For throughput, the favorable direction is reversed. Do not combine metrics with different meanings into a single "overall performance" column.


## 11. Integrating the AOT Cache into Build and Release Pipelines

### 11.1. Create the cache from the exact artifact to be deployed

A recommended pipeline:

```mermaid
flowchart TD
    A["Build application JAR / image"] --> B["Lock JDK, OS, and CPU target"]
    B --> C["Training in staging with representative workload"]
    C --> D["Assembly creates .aot"]
    D --> E["Verify checksums and metadata"]
    E --> F["Benchmark baseline vs AOT"]
    F --> G{"Meets SLO and cache loads successfully?"}
    G -->|"No"| H["Keep baseline deployment<br/>Investigate or recreate cache"]
    G -->|"Yes"| I["Package app + cache"]
    I --> J["Production canary"]
    J --> K["Monitor readiness, latency, memory"]
```

The cache should be created from the **exact application artifact** that will run in production. Do not train on a debug build and apply the cache to a JAR that has been shrunk, relocated, woven, or had dependencies altered. Whenever the artifact changes, create a new cache.

### 11.2. Version the cache by deployment identity

For example, cache filenames can include the application version, JDK build, and platform:

```text
app-2.4.1-jdk25.0.1-linux-x86_64.aot
app-2.4.1-jdk25.0.1-linux-aarch64.aot
```

This is a team-chosen governance convention, not a mandatory JVM naming rule. Store alongside a release manifest:

| Metadata | Example |
| --- | --- |
| Application version | `2.4.1` |
| JAR/image digest | SHA-256 |
| JDK vendor/build | Vendor + full version |
| OS/architecture | Linux x86_64 |
| Training workload version | `orders-smoke-v3` |
| AOT cache checksum | SHA-256 |
| Creation timestamp | UTC |
| Benchmark report | Link/artifact ID |

When upgrading the JDK, switching architectures, changing JARs/dependencies, or altering JVM/module options that affect compatibility, recreate the cache and re-benchmark. Never copy a cache file from Linux x86_64 to Windows ARM64 hoping it will work.

### 11.3. Canary and fallback

Deploy incrementally:

1. Deploy a canary instance with the cache in `auto` mode.
2. Confirm logs show the cache loaded.
3. Compare time-to-ready, first-request latency, memory, and error rate against a baseline instance.
4. Verify steady-state latency/throughput under the same traffic mix.
5. Expand rollout if results satisfy SLOs and no compatibility errors occur.
6. If the cache fails to load, `auto` lets the JVM run uncached; emit an alert and investigate the artifact mismatch.

The cache is an optimization artifact. The application must function correctly when uncached; do not build business logic that depends on the AOT cache being present.

### 11.4. Do not train arbitrarily with production data

The training workload should reproduce production's **execution shape** while avoiding real side effects. Use staging, synthetic data, or sanitized datasets; disable real emails/payments/webhooks; isolate queues and databases. Method profiles are only useful when the training workload is representative, yet there is no reason to put secrets or personal data into the training pipeline.

## 12. Diagnosing Issues When Operating an AOT Cache

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| JVM runs yet shows no AOT benefit | `auto` mode fell back because cache is incompatible or unreadable | Enable `-Xlog:aot`, inspect load/fallback logs |
| JVM exits immediately at startup | `AOTMode=on` requires cache load, yet cache failed | Verify cache identity; use `auto` for deployments needing fallback |
| Cache file does not exist | Training/assembly incomplete, wrong output path, or write permissions | Inspect training logs, `AOT.end_recording`, output file, and permissions |
| Training finishes yet assembly fails | Unsuitable JDK/runtime options or artifact creation error | Save stdout/stderr, JDK build, and command line; rebuild cleanly |
| Cache loads yet startup is not faster | Startup dominated by DB/network/framework or cache lacks key paths | Use JFR to break down startup; expand training workload |
| First request remains slow | Lazy initialization, connection pools, serializers, or untrained JIT paths | Measure first route; train that route; consider eager initialization if appropriate |
| Warm-up remains prolonged | Unrepresentative method profiles, late hot paths, or traffic differs from training | Improve training mix; observe JIT compilation and latency curves |
| Steady-state throughput is lower | Different workload, CPU throttling, GC, unsuitable profiles, or benchmark noise | Repeat controlled benchmarks; compare JFR, GC, CPU, and allocations |
| RSS increases despite similar heap used | Shared mapped pages, metaspace, code cache, or native memory shifts | Measure PSS, NMT, and container memory; do not inspect heap alone |
| Cache works on build machine, fails in container | Different JDK, OS/CPU, application artifact, or JVM options | Build cache in matching image/architecture; verify checksums and `-Xlog:aot` |
| Stale cache after deploy | Pipeline failed to build new cache on JAR/JDK change | Tie cache to build ID/JDK/platform; invalidate per release |
| AOT cache makes training stage too slow | Training workload too long or too many scenarios | Pick a representative workload, bound duration, and weigh build cost vs. startup gain |

### 12.1. Using logs to distinguish absent cache from rejected cache

During a test production run:

```bash
java -XX:AOTMode=auto \
     -XX:AOTCache=build/aot/app.aot \
     -Xlog:aot \
     -jar app.jar
```

If the JVM keeps running while logs show the cache was not used, that is not evidence AOT took effect. Capture logs from the exact PID/container, because a deployment may run multiple processes or sidecars.

### 12.2. When should the cache be recreated?

Create a new cache upon any of the following changes:

- JDK release/build or runtime vendor.
- Application JAR, classpath, module path, or dependency graph.
- OS or CPU architecture.
- JVM/module options altering compatibility conditions.
- Training workload no longer reflecting production traffic.
- Cache missing, corrupted, failing to load, or logs showing a mismatch.

If only application configuration changes without changing the binary, assess whether that configuration alters class loading, code paths, or JVM options. There is no need to recreate the cache for an unrelated business environment variable, yet verify via testing rather than guessing.

## 13. Hands-On Scenario: Order Service on Java 25

### 13.1. Context and goal

A Spring Boot service has:

- Readiness endpoint `/actuator/health/readiness`.
- Order lookup API `/api/orders/{id}`.
- PostgreSQL and Redis.
- Several lazily initialized serializers, validation rules, and repositories.
- Deployment in a Linux x86_64 container on JDK 25.

The team wants to shorten scale-out time when launching additional instances. Measure baseline and AOT cache with the exact same binary, configuration, and workload.

### 13.2. Execution steps

1. **Lock baseline:** build the JAR, record full JDK version, image digest, CPU/memory quotas, JVM flags, and dependency versions.
2. **Measure baseline startup:** launch fresh processes without a custom AOT cache, measuring process start to readiness success via the real endpoint.
3. **Measure first request:** after readiness, call an order-lookup API with fixed data; record latency and result.
4. **Measure warm-up:** run a route mix covering order lookup, search, serialization, and validation errors; record latency by window.
5. **Create cache:** run `java -XX:AOTCacheOutput=build/aot/orders.aot -jar app.jar` in staging; execute a representative training workload and end recording.
6. **Verify artifacts:** save JAR/cache checksums, JDK, architecture, training workload version, and assembly logs.
7. **Measure AOT:** launch fresh processes with the cache and `auto` mode; enable `-Xlog:aot` in the verification pass.
8. **Measure memory:** capture heap snapshots, RSS/PSS, container memory, and cache file size at readiness, first request, and steady state.
9. **Measure steady state:** run the exact same load test and route mix for baseline/AOT; report throughput, p95/p99, and error rate.
10. **Evaluate rollout:** if startup/first request improve while steady state holds flat and memory stays within limits, run a canary; if the cache fails to load or results are unstable, keep baseline and investigate.

### 13.3. Interpreting the results

- If time-to-ready drops while first request does not, startup class loading likely improved while lazy initialization still runs on the first request.
- If first request drops and warm-up shortens, AOT class data and method profiles are likely helping the trained code paths.
- If steady-state throughput is equivalent, that does not negate startup gains; scale-out workloads can still benefit.
- If RSS rises while PSS/heap do not rise proportionally, examine shared mappings and OS accounting.
- If the cache fails to load yet the app still runs in `auto` mode, do not classify those results as AOT; record them as a fallback baseline.
- If the training workload was too narrow, recreate the cache after adding key production routes.

### Self-practice exercises

1. Create two caches from two different training workloads: health-endpoint-only vs. realistic API workload. Compare file size, time-to-ready, and first-request latency.
2. Measure process start → readiness via an external script; repeat across multiple runs and compute median/spread.
3. Capture a JFR recording covering startup/warm-up and locate relevant class loading, compilation, GC, and allocation events.
4. Compare heap used, RSS/PSS, and container memory; explain why they cannot substitute for one another.
5. Test running the cache with a different JDK/architecture or application artifact in a test environment; observe AOT logs and fallback behavior.
6. Design a canary rollout where the cache is an optional optimization and the application continues working when the cache fails to load.

## 14. Operational Checklists and Standard Documentation

### 14.1. Pre-cache-creation checklist

- [ ] Use JDK 25 and confirm full version/vendor.
- [ ] Lock application artifact, dependencies, classpath/module path, and launch options.
- [ ] Select target OS/CPU architecture and build the matching cache.
- [ ] Training workload represents startup and critical production routes.
- [ ] Training data is sanitized; real side effects are disabled.
- [ ] Training/assembly has logs, checksums, and version metadata.
- [ ] Cache is successfully created and loadable in a fresh process.

### 14.2. Performance measurement checklist

- [ ] Measure process start → readiness from outside the JVM.
- [ ] Measure first request on a fresh process with fixed route and payload.
- [ ] Separate warm-up window from steady-state window.
- [ ] Hold concurrency, request rate, route mix, dataset, and dependency state constant.
- [ ] Report p50/p95/p99, throughput, error rate, and CPU.
- [ ] Report heap used/committed, RSS/PSS or private memory, native memory, and cache file size.
- [ ] Use JFR to explain results; note whether `default` or `profile` settings were used.
- [ ] Run multiple iterations, alternating baseline/AOT order, and report distributions instead of picking only the best run.
- [ ] Exclude training/assembly timings from production startup metrics.

### 14.3. Production checklist

- [ ] Cache is versioned by app/JDK/platform.
- [ ] Production uses `-XX:AOTMode=auto` when safe fallback is required.
- [ ] `-Xlog:aot` confirms the cache actually loaded in canary.
- [ ] Application remains functionally correct when the cache is missing or incompatible.
- [ ] Plan exists to recreate the cache when JDK, artifact, or platform changes.
- [ ] Monitor readiness, first-request latency, p95/p99, memory, and error rate post-rollout.
- [ ] Can roll back to the baseline launch command without modifying business code.

### 14.4. Java 25 reference sources

- [JEP 483 — Ahead-of-Time Class Loading and Linking](https://openjdk.org/jeps/483): AOT cache mechanism, training/assembly/production, and compatibility conditions.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simplified AOT cache workflow in Java 25.
- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): method profiles recorded during training and used at JVM startup.
- [Oracle Java SE 25 — The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `AOTCacheOutput`, `AOTCache`, `AOTConfiguration`, `AOTMode`, fallback, and `-Xlog:aot`.
- [Oracle Java SE 25 — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): summary of JEP 514 and JEP 515.
- [Oracle Java SE 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `AOT.end_recording`, JFR, and diagnostic commands.
- [Oracle Java SE 25 — The jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `jfr summary`, `jfr view`, `jfr print`, and recording management.
- [Oracle Java SE 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): JFR, `jcmd`, and JVM diagnostics.

**Conclusion:** Operating an AOT cache is valuable when its impact can be measured on the exact workload. Java 25 simplifies cache creation via JEP 514 and adds method profiles via JEP 515, helping the JVM prepare class data and optimize warm-up earlier. To evaluate properly, separate time-to-readiness, first-request latency, warm-up, steady state, and memory layers; use JFR to explain causes; version caches by JDK, application, and platform; and finally roll out using `auto` mode with fallback. There is no universal improvement percentage across all applications—only controlled benchmarks reveal whether AOT is worth operating in a given system.
