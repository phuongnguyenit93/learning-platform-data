# Impact of Warm-up on Latency and Throughput

A Java application may respond slowly on its first requests and become faster as it continues running. This phenomenon is commonly called **warm-up**. The JVM needs time to load and initialize classes, execute bytecode, collect profiling, and compile hot code paths into machine code. The application may also need to initialize connection pools, caches, serializers, queries, or configuration data.

Warm-up directly impacts two commonly monitored performance metrics:

- **Latency:** the time it takes a single operation or request to complete.
- **Throughput:** the number of operations completed per unit of time.

Early on, latency can be high and throughput low because interpretation, class loading, JIT compilation, and resource initialization happen together. Once commonly used code paths and resources are ready, performance can stabilize. However, warm-up is not a strictly monotonic improvement process: the JIT can deoptimize when profiles shift, GC can cause pauses, caches can experience eviction, and real workloads can differ from warm-up workloads.

This lesson explains warm-up at both JVM and application layers, how it alters latency/throughput, how to accurately measure cold start versus steady state, and how to prepare a Java application for traffic without triggering unpredictable latency spikes.

## 1. Cold start, warm-up, and steady state

Three states are commonly used when analyzing performance:

- **Cold start:** the process just started or has not yet exercised the business path being measured. Many classes, caches, and resources may remain unprepared.
- **Warm-up:** the interval during which the application runs a representative workload so the runtime collects profiles, the JIT compiles code, and application components prepare required state.
- **Steady state:** the phase in which key metrics remain relatively stable under a defined workload and environment.

~~~mermaid
flowchart LR
    A["Cold start"] --> B["Warm-up"]
    B --> C["Steady state"]
    A1["Class loading<br/>Initialization<br/>Interpreter"] -.-> A
    B1["Profiling<br/>C1/C2 compilation<br/>Cache/pool fill"] -.-> B
    C1["More stable machine code<br/>Resources ready<br/>Steady workload"] -.-> C
~~~

Steady state does not mean every method is compiled or every cache holds all data. It simply means observed metrics have reached a sufficiently stable state for the measurement goal. An application with many rare code paths may only be partially warmed up.

### 1.1. JVM warm-up versus application warm-up

Both activities often occur concurrently yet have distinct scopes:

| Type | Examples | Typical effect |
|---|---|---|
| JVM warm-up | Interpreter execution, rising invocation/backedge counters, C1/C2 compilation, profiling | Reduces execution cost of hot code paths once compiled code is ready |
| Class/runtime warm-up | Class loading, verification, linking, initialization, proxy or reflection metadata generation | Reduces first-time work when a type or framework is used |
| Application warm-up | Building connection pools, populating caches, preparing serializers, compiling queries | Reduces latency from resource initialization or initial data loading |
| Platform warm-up | OS page cache, CPU cache, DNS cache, TLS sessions, or network paths | Can lower I/O and connection overhead on subsequent calls |

Do not attribute every improvement after a few requests solely to the JIT. A faster second request might stem from a reused connection or a populated cache, even if the method has not yet been compiled by C2.

## 2. Why are the first requests usually slow?

A first request can trigger multiple pieces of work:

1. The JVM loads classes for controllers, services, DTOs, serializers, or drivers.
2. The JVM verifies and links classes, resolving needed symbolic references.
3. Classes are initialized; static initializers may build registries or read config.
4. The interpreter executes bytecode while methods are not yet hot enough.
5. The runtime gathers profiling on call sites, branches, and receiver types.
6. Compiler threads compile hot methods into machine code.
7. The application opens DB connections, TLS sessions, HTTP client connections, or threads.
8. Application caches load data for the first time.

Example:

~~~java
public Report generate(Request request) {
    Template template = templateCache.get(request.templateId());
    return renderer.render(template, request.data());
}
~~~

On the first run, the application may have to load renderer classes, instantiate template parsers, fetch templates, initialize caches, and open data-source connections. Subsequent runs can reuse templates and connections while the JIT acquires richer profiles to optimize frequently run methods.

### 2.1. Initialization overhead does not sit only in business methods

A simple endpoint can call deep into a framework:

~~~text
HTTP request
  -> framework dispatch
  -> dependency injection proxy
  -> authentication
  -> JSON deserialization
  -> service method
  -> ORM query
  -> JDBC driver
  -> connection pool
~~~

This path can warm up many classes and methods simultaneously. Hence, first-request latency does not reflect the isolated performance of the service method alone.

## 3. How does JIT warm-up change execution cost?

HotSpot typically starts in the interpreter and can promote methods across compilation tiers. Once the runtime collects enough data, C1 or C2 builds machine code for paths deemed hot.

Warm-up can help:

- Eliminate bytecode interpretation overhead on compiled paths.
- Inline small calls, reducing call overhead and unlocking cross-method optimizations.
- Optimize branches based on actual profiling.
- Eliminate redundant computations or checks.
- Optimize register usage and data access.

Example:

~~~java
static int normalize(int value) {
    return value < 0 ? 0 : value;
}

static long sum(int[] values) {
    long result = 0;
    for (int value : values) {
        result += normalize(value);
    }
    return result;
}
~~~

If `sum` and `normalize` are called frequently, the JIT can compile them and inline `normalize` into the loop. The hot code path then runs with less overhead than the interpreter.

The JIT does not necessarily compile the entire application. Rarely invoked methods may remain in the interpreter. Thus, warm-up only improves paths executed sufficiently with suitable profiles.

### 3.1. Compilation also consumes resources

Warm-up is not free. While compiler threads analyze and compile:

- CPU is spent on compilation.
- The compiler queue can accumulate requests.
- The code cache is consumed to store machine code.
- Profiling and class loading add runtime work.
- If warm-up overlaps with live traffic, requests and compilers compete for CPU.

Therefore, some systems experience higher latency or lower throughput during warm-up before achieving better performance. The impact depends on how many methods need compilation, spare CPU headroom, tiered compilation configuration, and application load.

## 4. Warm-up and latency

Latency is the duration from when an operation starts until it completes. For HTTP, it may be measured from when the server receives the request until it sends the response; for end-to-end systems, clearly define start and end boundaries.

During warm-up, latency can be high due to:

- Class loading or initialization occurring directly on the request path.
- Methods still running in the interpreter or lower tiers.
- JIT compilation competing for CPU with requests.
- Connection pools lacking pre-established connections.
- First-time DNS resolution, TLS handshakes, or DB connections.
- Cache misses forcing queries to slower data sources.
- Heap expansion or GC handling rising allocations in initial workloads.

### 4.1. Do not look only at average latency

Latency is commonly examined through distributions and percentiles:

| Metric | Meaning |
|---|---|
| p50 | 50% of requests finish at or below this value; represents typical level |
| p90 | 90% of requests finish at or below this value |
| p95 | 95% of requests finish at or below this value |
| p99 | 99% of requests finish at or below this value; sensitive to tail latency |
| max | Slowest request in the sample; highly sensitive to outliers and sample size |
| mean | Arithmetic average; can be skewed upward by a few very slow requests |

Hypothetical example:

| Phase | p50 | p95 | p99 |
|---|---:|---:|---:|
| Cold start | 180 ms | 650 ms | 1.2 s |
| Post warm-up | 35 ms | 80 ms | 150 ms |

Numbers are purely illustrative. When reading real figures, keep workload, sample count, timeouts, hardware, and measurement conditions consistent. A p99 from 100 requests is far less stable than a p99 from hundreds of thousands of requests.

### 4.2. Tail latency can remain high after warm-up

Warm-up does not eliminate every cause of tail latency. Even after the JIT stabilizes, p99 can still spike due to:

- Stop-the-world GC or GC work competing for CPU.
- Lock contention and thread scheduling.
- Slow I/O, DB queries, or downstream services.
- Cache eviction and cache misses.
- Safepoints or other runtime activities.
- CPU throttling or noisy neighbors in shared environments.

Thus, if p50 drops while p99 stays high, investigate the slow request cohorts rather than blindly extending warm-up time.

## 5. Warm-up and throughput

Throughput measures completed operations per unit time, such as requests/second or operations/second.

Early on, throughput can be low because each request incurs heavy initialization work and unoptimized code. Once the JIT compiles hot paths, caches fill, and pools have ready connections, the same CPU capacity can process more requests.

Hypothetical example:

| Phase | Throughput | CPU utilization |
|---|---:|---:|
| Cold start | 450 req/s | 65% |
| Warm-up | 700 req/s | 88% |
| Steady state | 1,200 req/s | 82% |

Figures illustrate a single workload. Throughput does not climb endlessly: upon hitting CPU, DB, network, or lock limits, throughput can saturate even after warm-up finishes.

### 5.1. Throughput and latency are related but do not replace each other

A system can raise throughput by handling more concurrent requests, yet that does not guarantee individual request latency drops. As concurrency rises:

- CPU may be utilized more efficiently up to a point.
- Wait queues can lengthen.
- Thread contention and context switching can grow.
- Downstream services can become overloaded.

To evaluate properly, measure both throughput and latency percentiles at the same load level.

~~~mermaid
flowchart TD
    A["Increase concurrency"] --> B["Increase in-flight requests"]
    B --> C{"Resources available?"}
    C -- "Available" --> D["Throughput may increase"]
    C -- "Exhausted / saturated" --> E["Queues and contention grow"]
    D --> F["Track latency alongside throughput"]
    E --> F
~~~

### 5.2. Measure across multiple load levels

Measuring only at low load may fail to uncover bottlenecks. Test several representative concurrency levels, from light load up toward target capacity. Observe:

- Does throughput still rise as concurrency increases?
- Do p95/p99 climb sharply past a knee point?
- Is CPU saturated?
- How do GC time, allocation rate, and thread counts change?
- Are DB pools or downstreams queuing?

If throughput plateaus while latency keeps climbing, the system may be receiving more requests than it can process. Warm-up cannot resolve a capacity bottleneck like that.

## 6. Warm-up does not always improve metrics monotonically

Performance can fluctuate during warm-up as the runtime adapts to the workload:

- The JIT compiles new methods as traffic shifts to different code paths.
- Initial profiling fails to represent later workloads.
- A speculative assumption breaks and triggers deoptimization.
- Code cache or compiler queue introduces pressure.
- Heap grows, allocation rates spike, or GC runs.
- Application caches populate and then evict once data exceeds capacity.
- Connection pools open many connections simultaneously, loading the DB.
- CPU frequency scales with thermal and power policies.

An application may perform well for request type A after warm-up, then slow down when workload shifts to unexercised request type B. Warm-up must represent realistic workloads rather than repeating a single trivial endpoint.

### 6.1. Profiles can shift

Suppose a call site initially sees only `FastParser`; the JIT optimizes based on that profile. After a new plugin is enabled, the call site also receives `StrictParser`. The runtime may need guards, deoptimization, or recompilation.

Therefore, warm-up does not produce machine code "optimal for every situation." It produces profiles and compiled code tailored to what the runtime observed.

## 7. Distinguishing startup time from warm-up time

These two metrics are often conflated:

- **Startup time:** duration from process launch until the application is ready according to a defined criterion.
- **Time to steady state:** duration from launch until performance stabilizes according to chosen metrics and workloads.

For instance, an app might open its HTTP port in 3 seconds yet require 30 more seconds for JIT and caches to stabilize. Conversely, a small app might reach steady state nearly immediately after startup.

Health checks only answer whether the app is ready to serve per its contract. If a system needs warm-up before taking traffic, define readiness clearly and do not equate "process alive" with "sufficiently warmed up."

### 7.1. Readiness and liveness

- **Liveness:** the process is running, not hung or needing a restart.
- **Readiness:** the instance can accept traffic per operational requirements.
- **Warm-up completion:** an internal criterion that can gate readiness, such as critical caches populated and representative code paths exercised.

Do not fail liveness merely because warm-up is underway; that can cause orchestrators to restart instances endlessly without letting them finish preparing. Readiness can stay false during preparation if deployment architecture requires it.

## 8. Designing a warm-up workload

A good warm-up workload must represent the code paths and resources encountered in production.

Design steps:

1. Pick use cases representing the bulk of traffic.
2. Include common data types, branches, and payload sizes.
3. Include rare paths that heavily impact latency if hit right after receiving traffic.
4. Prepare caches, serializers, ORM metadata, or connection pools as needed.
5. Keep warm-up load bounded so it does not overload DBs or downstreams.
6. Measure latency and throughput during warm-up to determine stabilization timing.

For example, a payment service's workload might cover:

| Use case | Components to warm up |
|---|---|
| Read transaction status | Controller, DTO, JSON serializer, cache |
| Create transaction | Validation, service, ORM, DB connection |
| Check limits | Rule engine, configuration, limit cache |
| Verify signature | Crypto provider, key metadata, native/JCA path |
| Export report | Template engine, query path, renderer |

You do not need every possible input combination. Pick a representative subset weighted by frequency and criticality, while ensuring warm-up data is safe and repeatable.

## 9. Warm-up strategies for production deployment

Several strategies are commonly used:

### 9.1. Warm-up before receiving traffic

A new instance starts, executes a set of internal requests or preparation tasks, and only then flips readiness to true.

Advantages:

- Reduces the chance early users pay cold-path latency.
- Easy to measure warm-up duration before the instance takes live traffic.

Risks:

- Warm-up can add load to DBs or downstream services.
- Preparation requests can cause side effects if unsafe data is used.
- Some JIT profiles reflect only the warm-up workload, not real traffic.

### 9.2. Shadow-traffic warm-up

A copy of live traffic or recorded workload is replayed to the new instance without returning responses to users. This simulates real workloads closely.

Mutating operations—writes, payments, emails, event emissions, and other side effects—must be stripped or safely mocked. Never replay production requests carelessly into environments backed by live data.

### 9.3. Gradual warm-up after receiving partial traffic

A new instance receives a small slice of traffic in a canary or controlled rollout. Traffic share increases as latency, error rates, and resources stay within bounds.

The advantage is profiles reflect real traffic. The downside is some early users still experience higher latency, so traffic share must be capped with rollback capability.

### 9.4. Shared caches or out-of-process pre-warming

Certain data can be preloaded into shared caches or prepared artifacts. This reduces initialization work, though versioning, invalidation, and sensitive data must be controlled.

Not all runtime state can be shared across processes. JIT profiles, object heaps, and connections typically belong to an instance's lifecycle.

## 10. Warm-up and multi-instance deployments

In autoscaling or rolling deployments, many instances can start together. If all warm up simultaneously by loading caches or opening connections, downstreams can suffer spikes.

Mitigations include:

- Limit how many instances warm up concurrently.
- Stagger cache-loading start times.
- Add jitter so instances do not call downstreams in lockstep.
- Cap concurrency of warm-up tasks.
- Reuse pre-prepared data where possible.
- Monitor connection pools and DB saturation during rollouts.
- Ramp traffic only after instances pass readiness gates.

~~~mermaid
flowchart TD
    A["Deploy new instance"] --> B["Start process"]
    B --> C["Bounded warm-up workload"]
    C --> D{"Latency/error/resource criteria met?"}
    D -- "Not yet" --> E["Continue warm-up or investigate"]
    E --> D
    D -- "Met" --> F["Readiness = true"]
    F --> G["Ramp traffic per rollout"]
    G --> H{"Metrics degrade?"}
    H -- "Yes" --> I["Reduce traffic / rollback"]
    H -- "No" --> J["Continue rollout"]
~~~

Criteria in the diagram must be defined per service. Do not hardcode a fixed wait duration as a readiness gate if warm-up time varies significantly with load, config, or cache size.

## 11. Warm-up can interact with GC and the heap

Warm-up frequently allocates many objects:

- Class metadata and framework metadata are loaded.
- Caches and collections are populated.
- Serializers or proxies allocate helper objects.
- Connection pools and clients create connection-management objects.
- JIT and runtime create metadata or native structures for compilation.

High allocation rates during this period can trigger GC. If the initial heap is small, the JVM may expand the heap or perform early GCs. Some applications retain large caches post-warm-up, raising live set compared to cold start.

When evaluating warm-up, track:

- Heap used and committed.
- Allocation rate.
- GC count, pause duration, and GC time.
- Live set across GC cycles.
- Metaspace and code cache.
- Native memory if the app uses direct buffers or JNI.

Do not automatically treat rising heap usage during warm-up as a leak. Caches may be intentionally filling. Inspect the trend after the workload stabilizes and check retained object graphs if unbounded retention is suspected.

## 12. Designing benchmarks to measure warm-up properly

A benchmark must clearly separate:

- Cold-start duration.
- The warm-up curve.
- Steady-state performance.
- Compilation and GC overhead during measurement.

Running once and taking an average mixes all phases together. One single number may represent neither cold start nor steady state.

### 12.1. Use JMH for microbenchmarks

JMH supports warm-up iterations, measurement iterations, and process forks. Example:

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ParserBenchmark {
    private String input;

    @Setup(Level.Trial)
    public void setup() {
        input = "{\"id\":42,\"status\":\"ready\"}";
    }

    @Benchmark
    public Object parse() {
        return Parser.parse(input);
    }
}
~~~

In the example:

- `@Warmup` defines warm-up iterations before measurement.
- `@Measurement` defines how many iterations record results.
- `@Fork(3)` runs separate JVM forks to limit state carryover from prior runs.
- `@Setup(Level.Trial)` prepares inputs outside the measured benchmark body.

Iteration counts and durations are examples only. Adjust them to actual warm-up duration and benchmark stability. If the benchmark has side effects or results might be optimized away, use `Blackhole` or return values so computations are observed.

JMH is meant for microbenchmarking a method or code snippet. It does not automatically simulate full web-app startup, DBs, networks, autoscaling, or production tail latency.

### 12.2. Measuring whole-application startup and warm-up

For a complete service:

1. Start a fresh process for each cold-start measurement.
2. Record process start, port open, and readiness-true timestamps.
3. Drive a controlled warm-up workload.
4. Record latency distributions and throughput across time windows.
5. Capture JFR, GC logs, and compilation logs over the same window.
6. Define steady-state criteria before running trials.
7. Repeat across multiple runs to measure cross-process variance.

Do not use a long-running process to measure cold start. Nor use a single warm-up run to conclude every deployment has the same preparation time.

## 13. Defining steady-state criteria

Steady state should be determined by metrics rather than feeling it has "run long enough."

Example criteria for a steady workload:

- Mean throughput across consecutive windows no longer varies beyond a chosen threshold.
- p50 and p95 remain stable over a duration.
- Error rate stays within limits.
- CPU, allocation rate, and GC time show no abnormal upward trend.
- Compiler activity subsides to a lower level after the main compilation burst.

An illustrative criterion:

~~~text
Steady state when:
  throughput across 5 consecutive windows varies < 5%
  p95 across 5 consecutive windows varies < 10%
  error rate stays below service threshold
  no sustained upward trend in heap/queues
~~~

The thresholds above are measurement design examples, not standards for every system. Windows must be long enough with enough requests for percentiles to be meaningful.

### 13.1. Avoid coordinated omission

A closed-loop load generator sends a new request only after the previous request completes. When the server slows down, the load generator itself slows its send rate; histograms may miss part of the time requests should have been sent and queued.

This phenomenon is **coordinated omission**. For latency measurements at high load, choose an appropriate tool and load model, such as a time-scheduled (open-loop) send rate or histogram correction supported by the tool. Document the load-generation model in your report.

## 14. Reading runtime data during warm-up

Combine multiple data sources:

| Source | Questions it can answer |
|---|---|
| Latency histogram | Are initial requests slower? When do p95/p99 stabilize? |
| Throughput over time | Is capacity climbing, saturated, or dropping? |
| JIT compilation log | Which methods compiled and at which tiers? |
| JFR | When do compilation, CPU, allocations, GC, and thread activity happen? |
| GC log | Does warm-up cause GC pauses or allocation spikes? |
| Thread dump | Are threads waiting on locks, pools, or I/O during preparation? |
| `jcmd VM.flags` | What are the actual JIT and JVM settings? |
| Code cache/metaspace stats | Are runtime memory limits affecting compilation or class loading? |

### 14.1. Compilation logs

On HotSpot, you can use:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -jar app.jar
~~~

Logs reveal which methods compiled and their tiers. OSR markers may appear for active loops. Format and details vary by JDK.

### 14.2. JFR

Record JFR using `jcmd`:

~~~bash
jcmd <pid> JFR.start name=warmup settings=profile duration=180s filename=warmup.jfr
~~~

In Java Mission Control, examine relevant event groups:

- Execution samples and CPU load.
- Compilation and compiler phases if supported by configuration.
- Allocations and GC.
- Thread parks, monitor contention, and socket/file I/O.

Available events and detail levels depend on JDK and recording settings. JFR provides timeline correlation evidence, not an automatic answer for every latency spike.

### 14.3. GC logs

On HotSpot with unified logging:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Correlate latency spikes with GC pauses, safepoints, and allocation rates. If slow requests coincide with GC pauses, analyze the collector and live set. If latency rises without significant GC or compilation events, inspect downstreams, locks, and caches.

## 15. Strategies to mitigate warm-up impact

No single technique fits every application. You can combine:

### 15.1. Controlled warm-up

Exercise representative business paths before the instance takes full traffic. Bound concurrency and side effects to prevent sudden load spikes.

### 15.2. Keep instances alive and roll out gradually

Rolling deployments, canaries, and gradual traffic shifting give new instances time to warm up. Pair with readiness gates and rollback triggers if metrics degrade.

### 15.3. Class Data Sharing (CDS)

CDS can share prepared class data to reduce class loading time and footprint in certain scenarios. CDS is not equivalent to JIT warm-up: it does not guarantee methods are optimally compiled for a specific workload.

### 15.4. Ahead-of-Time (AOT) and native image

AOT or native-image mechanisms can cut certain startup costs or change how execution starts. Trade-offs depend on technology, profiles, runtime optimization capability, and application requirements. Do not treat AOT as a direct drop-in replacement for all benefits of an adaptive JIT.

### 15.5. Reduce synchronous initialization on the first request

Where feasible, prepare metadata, serializers, or connection pools during a dedicated startup phase. However, do not initialize everything unconditionally; doing so can lengthen startup, enlarge memory footprint, and overload downstreams.

## 16. Common anti-patterns

| Anti-pattern | Consequence |
|---|---|
| Marking readiness as soon as the port opens while critical caches/pools are unready | Early requests suffer very high latency or transient errors |
| Warming up only one trivial endpoint | Profiles fail to represent other business flows |
| All instances loading caches at the exact same instant | DB/downstreams suffer load spikes |
| Replaying production write requests for warm-up | Triggers unintended transactions or side effects |
| Waiting a fixed number of seconds and assuming steady state | Different workloads and hardware take different times |
| Lowering JIT thresholds to cure all cold latency | Increases compilation overhead without addressing class loading, DB, or caches |
| Measuring only mean latency | Misses tail latency and outliers |
| Running benchmarks in a JVM reused across measurements | Prior profiles and compiled code skew cold-start measurements |
| Warming up with overly uniform data | JIT profiles fail to reflect real runtime types and branches |
| Ignoring GC and downstreams during warm-up | Misattributes latency root causes to the JIT |

## 17. Practical workflow: measuring warm-up impact

An experiment can follow these steps:

### Step 1: Define the question

For example: "How long does warm-up take for p95 of the pricing endpoint to stabilize?" or "How much does throughput improve from cold start to steady state at 100 concurrent clients?"

### Step 2: Fix the environment

Record:

- JDK vendor/version.
- JVM flags, heap size, GC, and tiered compilation.
- CPU, memory, container limits, and OS.
- Application version and configuration.
- DB/downstream and cache state.

### Step 3: Define the workload

Choose endpoints, payloads, request ratios, concurrency, and duration. Use safe test data; avoid real side effects.

### Step 4: Measure cold start

Launch a fresh process. Record startup time, readiness time, latency, and throughput from the very first request.

### Step 5: Observe warm-up

Drive the representative workload. Collect windowed latency histograms, throughput, JFR, compilation logs, and GC logs.

### Step 6: Identify steady state

Apply pre-defined metric criteria rather than picking an endpoint favorably after looking at the data.

### Step 7: Repeat

Run multiple fresh forks/processes. Report medians and cross-run variance; do not pick only the fastest run.

### Step 8: Interpret causes

Correlate latency/throughput with compilation, GC, class loading, cache fills, and downstreams. Isolate factors with dedicated experiments if needed.

## 18. Example result report

A concise report might look like:

| Phase | p50 | p95 | Throughput | Notes |
|---|---:|---:|---:|---|
| 0–10 seconds | 140 ms | 520 ms | 300 req/s | Class loading, cache misses, interpreter |
| 10–30 seconds | 75 ms | 240 ms | 650 req/s | C1 compilation, pools populating |
| 30–60 seconds | 42 ms | 110 ms | 950 req/s | C2 compilation and more stable profiles |
| 60–120 seconds | 40 ms | 105 ms | 980 req/s | Metrics relatively stable |

These are hypothetical numbers showing presentation format. A real report should also include p99, error rate, CPU, GC pauses, allocation rate, request count per window, iteration count, and JVM configuration.

Conclusions should state:

- Whether readiness time differs from steady-state time.
- Which code paths or resources drive initial cost.
- Whether JIT compilation correlates with latency/throughput gains.
- Whether tail latency spikes occur during warm-up.
- Whether the warm-up strategy creates abnormal load on downstreams.
- Whether improvements repeat consistently across processes.

## 19. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Warm-up is only JIT compilation | Also includes class loading, initialization, caches, pools, DNS, TLS, and platform caches. |
| Open port means the app is warmed up | Port/liveness does not prove business paths are ready. |
| Sending one request is enough warm-up | One request cannot represent all methods, branches, data types, and caches. |
| Warm-up always reduces latency smoothly | Compilation, GC, profile changes, and downstreams can cause fluctuations. |
| Higher throughput guarantees lower latency | Queuing and concurrency can raise tail latency even as throughput rises. |
| Good p50 means every request is fast | p95/p99 can still be high due to GC, locks, or I/O. |
| Steady state means every method is compiled | Only target metrics have stabilized; rare code may still be cold. |
| CDS replaces JIT warm-up | CDS mainly lowers certain class-loading costs; it does not build workload-specific JIT profiles. |
| JMH measures full service startup | JMH targets microbenchmarks; service startup/load requires integration tests. |
| Longer warm-up duration is always better | It can lengthen rollouts, raise costs, and generate unnecessary load. |

## Key takeaways

Warm-up is the phase where both the JVM and the application adapt to the workload. Class loading, initialization, the interpreter, profiling, C1/C2 compilation, caches, connection pools, and platform resources all influence latency and throughput. Once common code paths are compiled and resources are ready, performance tends to stabilize, yet shifting workloads, deoptimization, GC, and contention can still cause metrics to fluctuate.

Measuring warm-up requires separating cold start, warm-up, and steady state; tracking latency percentiles alongside throughput under representative load; and correlating results with JFR, compilation logs, GC logs, and application state. In production, use safe warm-up workloads, readiness gates, controlled traffic shifting, and downstream load caps. For microbenchmarks, use JMH with multiple forks to avoid mixing state across measurements.
