# Impact on Warm-Up, Latency, and Measurement Representativeness

## 1. Why Must Code Optimization Account for Runtime State and Measurement Methods?

A change labeled an optimization does not automatically make a program faster in every scenario. It may cut processing time once the system stabilizes while increasing startup time; improve average latency while making some requests slower; or produce impressive benchmark numbers in a test lab without reflecting real workloads.

Observed performance depends simultaneously on multiple factors:

- Runtime state: cold start, warm-up, steady state, or right after a configuration change.
- Execution mechanisms: interpreter, JIT, AOT, native code, caches, and scheduler.
- System state: CPU frequency, page cache, filesystem cache, network connections, memory pressure, and background load.
- Workload traits: payload sizes, request distributions, concurrency, cache hit/miss ratios, and access patterns.
- Measurement method: chosen clock, boundary placement, sample size, percentiles, and observation window.

Therefore, when evaluating an optimization, ask: **which phase does it improve, for which workload, on which latency percentile, and under which runtime state?**

This lesson belongs to the **Code Optimization** chapter of **RUNTIME_FUNDAMENTALS — Understanding Language-Independent Runtimes**. Here, "runtime" refers to the runtime of programs and software in general, not belonging to a single programming language. These concepts apply to interpreters, JIT/AOT runtimes, native services, VMs, processes, workers, servers, and desktop/mobile applications; JIT is simply one possible source of warm-up, not a mandatory assumption.

After this lesson, learners will be able to:

- Distinguish cold start, warm-up, and steady state.
- Identify sources of warm-up beyond JIT, including caches, connections, and lazy initialization.
- Understand how warm-up shapes latency distributions and throughput.
- Distinguish latency, throughput, CPU time, and resource cost.
- Design benchmarks representative of real workloads.
- Choose appropriate measurement methods, sample counts, and percentiles.
- Recognize the observer effect, coordinated omission, and common measurement biases.
- Evaluate trade-offs among startup, steady-state performance, and tail latency.
- Verify optimizations using repeated measurements and regression checks.

## 2. Cold Start, Warm-Up, and Steady State

A program can exhibit markedly different performance depending on elapsed time since launch:

- **Cold start:** the program or component has just initialized, and much needed state is not yet populated.
- **Warm-up:** the system is accumulating state that improves efficiency—caches fill, connections establish, or code optimizes.
- **Steady state:** metrics and behavior have stabilized over an observation window under a consistent workload.

~~~mermaid
flowchart LR
    A["Cold start"]
    B["Warm-up"]
    C["Steady state"]
    A --> B --> C
~~~

These three phases are not always cleanly separated. A service may have stabilized CPU usage while data caches continue warming; a worker pool may have spawned all threads while connection pools have not yet reached target size.

Never treat the first request as representative of steady-state latency. Nor should you ignore cold start if users frequently launch the app, spin up serverless instances, or scale from zero.

## 3. Sources of Warm-Up

Warm-up is not solely JIT compilation. Common sources include:

| Source | What Changes Over Time | Example |
| --- | --- | --- |
| JIT/compiler | Code is compiled or optimized after observing behavior. | Hot methods compiled to machine code. |
| Runtime metadata | Metadata, types, or bindings resolve on first access. | Lazy class/type loading. |
| Application cache | Computed results or data are retained. | Caching configs, templates, query plans. |
| OS cache | Data pages or executables are brought into page cache. | First file read vs. subsequent reads. |
| Connection setup | Connections and sessions are established. | DNS, TCP, TLS, database connections. |
| Memory allocator | Arenas, pools, and heaps reach reusable states. | Initial allocations expand the heap. |
| Worker/scheduler | Threads, tasks, and queues are created or tuned. | On-demand thread-pool growth. |
| Hardware | CPU caches, branch predictors, and power states shift. | First request after idle runs slower. |

These sources interact. For instance, JIT compilation adds CPU and allocation pressure; during that window, request latency can spike even though compiled code runs faster afterward.

## 4. Warm-Up in Interpreters, JITs, and AOT

Runtimes follow different execution strategies:

- **Interpreter:** may resolve opcodes, look up types, build metadata, or populate internal caches during execution.
- **JIT:** compiles code once criteria are met, then continues optimizing from profiles.
- **AOT (ahead-of-time):** part or all code is compiled before execution; lazy loading, linking, caches, and runtime initialization can still occur.
- **Native executables:** even without a JIT, cold-start costs arise from loaders, page faults, relocations, dynamic library initialization, and caches.

JIT runtimes can pass through multiple optimization tiers. Code initially runs in a lightly optimized mode; once hot enough, the runtime compiles a faster version. Measuring only after warm-up overlooks compile costs and expanded memory footprint.

Conversely, never impose a JIT warm-up procedure on a non-JIT runtime. Identify the actual warm-up sources of the system under test.

## 5. Lazy Initialization and First-Call Cost

Lazy initialization defers creating a resource until first use. This can trim startup time and avoid instantiating unused components, while shifting cost onto the first request touching that component.

Examples:

- Loading schemas or metadata on first access.
- Creating connection pools on the first request.
- Compiling regular expressions or query plans on first use.
- Opening files, initializing TLS contexts, or loading plugins when a feature runs.
- Spawning workers or caches on demand.

If the first user absorbs this cost, P50/P95 of early requests can look poor despite strong steady-state numbers. Preloading proactively lengthens startup time while making early requests faster.

## 6. Warm-Up Is a Policy, Not Just a Benchmark Step

A service can actively warm up before serving production traffic:

1. Initialize modules and dependencies.
2. Load required metadata or plugins.
3. Establish connection pools.
4. Populate critical caches.
5. Execute health-check requests or a representative warm-up workload.
6. Report readiness only before accepting traffic.

~~~mermaid
flowchart TD
    A["Process start"]
    B["Initialize dependencies"]
    C["Load / compile / connect"]
    D["Warm-up workload"]
    E{"Readiness checks pass?"}
    F["Accept traffic"]
    G["Report not ready / retry / fail"]
    A --> B --> C --> D --> E
    E -->|"Yes"| F
    E -->|"No"| G
~~~

Warm-up must be bounded in time and resources. Overly heavy warm-up slows rollouts, warms caches with unrepresentative data, or triggers traffic spikes against shared dependencies.

## 7. Clearly Define the Phase to Optimize

Before benchmarking, clarify the target:

- **Startup latency:** from launch request until process readiness.
- **First-request latency:** latency of the initial request.
- **Warm-up duration:** time required to reach the target steady state.
- **Steady-state latency:** latency once runtime and system stabilize.
- **Recovery latency:** time to return to steady state after deploy, restart, cache eviction, or failover.

An optimization can improve one metric while hurting another. For example, preloading the entire cache lengthens startup while reducing post-readiness latency. You cannot judge good vs. bad without knowing product priorities.

## 8. Latency Is a Distribution

Latency is the duration from a defined start boundary to a defined end boundary. In practice, individual requests vary due to cache hits/misses, scheduler decisions, I/O, contention, garbage collection, networking, and background load.

Consequently, treat latency as a distribution rather than a single number:

- **Minimum:** fastest sample, rarely representative of typical experience.
- **Mean:** arithmetic average; sensitive to outliers.
- **Median / P50:** half of samples complete at or below this duration.
- **P90/P95/P99:** percentiles capturing the slower tail.
- **Maximum:** slowest sample in the window; sensitive to run length and outliers.

~~~mermaid
flowchart LR
    A["Request samples"]
    B["Latency distribution"]
    C["p50"]
    D["p95"]
    E["p99"]
    A --> B
    B --> C
    B --> D
    B --> E
~~~

Two builds with identical means can exhibit vastly different tail latencies. An optimization cutting P50 while raising P99 can speed up most requests while severely degrading experience for a subset of users.

## 9. Tail Latency and Warm-Up Effects

Tail latency is the slow end of the distribution, typically monitored via P95, P99, or higher percentiles depending on scale and system goals.

Warm-up can lower tail latency as:

- Cache misses decline.
- Hot-path code compiles or optimizes.
- Connection pools reach ready state.
- Metadata and resources finish loading.

Yet warm-up can also inject spikes when:

- JIT compilation competes with requests for CPU.
- Cache population triggers heavy I/O.
- Many connections open simultaneously.
- Worker pools grow and contend on locks.
- GC cleans up temporary warm-up allocations.

Measure latency over time and across request cohorts rather than collapsing an entire lifecycle into one histogram.

## 10. Throughput and Latency Are Not Interchangeable

- **Latency:** time for one unit of work to finish.
- **Throughput:** units of work completed per unit of time.
- **Concurrency:** units of work actively processed simultaneously.
- **Utilization:** consumption level of resources such as CPU, memory, disk, or network.

A system can boost throughput by raising concurrency while driving latency up via queueing and contention. Conversely, lowering concurrency can cut latency while lowering total throughput when resources remain underutilized.

### 10.1. Queueing and Latency

When arrival rates approach or exceed service capacity, queues grow. Requests wait before processing starts; total latency combines queue wait and service time.

~~~text
total_latency = queue_wait + service_time
~~~

Optimizing code lowers service time, yet if incoming traffic still outpaces capacity, queue wait continues dominating latency.

## 11. Measuring Time with the Right Clock

For measuring durations, timeouts, or latency within a single process, use a monotonic clock per platform semantics. Wall clocks can be adjusted backward or forward, yielding skewed or negative durations.

~~~text
start = monotonic_now()
run_workload()
end = monotonic_now()
elapsed = end - start
~~~

Wall-clock timestamps fit correlating events across calendars or cross-system logs, not default local elapsed-time measurement.

When measuring across machines, account for clock skew and time synchronization. Never subtract one machine's monotonic timestamp from another machine's monotonic timestamp.

## 12. Defining Measurement Start and End Boundaries

Latency is meaningful only when start and end boundaries reflect the experience being evaluated.

Example request flow:

1. Client creates request.
2. Request waits in client queue.
3. Request travels across network.
4. Server queues and processes request.
5. Server sends response.
6. Client receives and parses response.

Measuring only server handler execution excludes client queueing, network transit, and response transfer. That yields useful service time, not end-to-end latency.

Specify explicitly:

- Measured at client, server, or both.
- Whether queue wait is included.
- Whether serialization/deserialization is included.
- Whether connection setup is included.
- Measured to first byte, full response, or application commit.
- Whether retries and timeouts are included.

## 13. Cold-Start Benchmarks vs. Steady-State Benchmarks

These benchmarks answer different questions:

| Benchmark Type | Procedure | Key Metrics |
| --- | --- | --- |
| Cold-start | Launch fresh process/runtime; measure from startup to readiness or first request. | Startup time, first-request latency, resource spikes. |
| Warm-up | Run controlled initialization workload and track state transitions. | Warm-up duration, latency over time, compile/cache activity. |
| Steady-state | Reach stable conditions before sampling. | Latency distribution, throughput, CPU/memory. |
| Recovery | Restart or clear caches/connections and measure recovery. | Time-to-ready, recovery latency, backlog. |

Never merge these into one single measurement. If production scales to zero, cold start is a primary product metric. If services run continuously for days, steady state dominates.

## 14. Warm-Up Workloads Must Be Representative

Warming up with a single trivial request can warm the wrong code paths. A representative workload should mirror:

- Request-type mix.
- Input and output size distributions.
- Data distributions and repetition rates.
- Cache hit/miss ratios.
- Client counts and concurrency.
- Read/write ratios.
- Both common and rare code branches.
- Realistic dependencies and connection states.

Warming up only one endpoint leaves other endpoints cold when live traffic hits. Using identical repeated keys yields artificially high cache hit rates compared to production.

## 15. Representative Does Not Mean Copying All of Production

Benchmarks must capture key characteristics without replicating every production detail. A scaled-down workload works well if it preserves:

- Request size distribution.
- Code-path ratios.
- Cache hit/miss ratios.
- Concurrency and arrival patterns.
- Error, retry, and timeout rates.
- Data and dependency profiles.

Document what is modeled, what is omitted, and why. A compact benchmark with a well-defined model is far more useful than a massive workload whose representativeness is unknown.

## 16. Closed-Loop vs. Open-Loop Load Generation

The two load models can produce very different results:

- **Closed-loop:** clients send a request, wait for the response, and only then issue the next request. When the server slows down, request generation rate drops automatically.
- **Open-loop:** requests are issued on an arrival schedule independent of responses. When the server slows down, backlogs grow.

Closed-loop setups readily suffer from coordinated omission: while waiting on a stalled request, the client fails to send requests that should have arrived during the slowdown. Recorded latency looks better than what users experience under a fixed arrival rate.

Open-loop setups reflect independent-arrival workloads more faithfully, though backlogs must be bounded and the load generator itself must not become the bottleneck.

## 17. Coordinated Omission

Coordinated omission occurs when a benchmark tool fails to record requests that should have been sent while the system was stalled, usually because the generator waits for each prior request to finish before sending the next.

For example, a service pauses for 1 second. A closed-loop client waiting for its response issues no new requests during that pause. The histogram misses all the high-latency samples that real arrivals would have experienced.

To reduce distortion:

- Match the load model to actual arrival patterns.
- Track scheduled arrival times alongside actual completion times where appropriate.
- Report backlogs and unissued/pending requests.
- Use tools with well-understood coordinated-omission correction when appropriate.
- Never interpret percentiles without knowing how the generator issues load.

## 18. Sample Size and Statistical Confidence

A benchmark with only dozens of requests cannot support firm conclusions about P99. Higher percentiles demand substantially more samples to observe the tail reliably.

Consider:

- Completed sample count.
- Measurement duration and independent repetitions.
- Variance across runs.
- Outliers and their root causes.
- Confidence intervals or uncertainty estimates.
- Timeout/error requests excluded from histograms.

Never discard outliers merely because they worsen numbers. First determine whether outliers stem from measurement bugs, environmental noise, or real behavior users can encounter.

### 18.1. Comparing Multiple Runs

Repeating runs on identical setups reveals variance. If a candidate appears 1% faster while run-to-run variance is 5%, evidence is insufficient to claim improvement.

Report the median across runs, dispersion or appropriate confidence intervals, sample sizes, and measurement conditions.

## 19. Choosing Percentiles and Performance Targets

Percentiles should align with product objectives:

- P50 describes a typical middle request.
- P90/P95 tracks the experience of most users while keeping an eye on slower requests.
- P99 or higher matters at large scale or for latency-critical requests.

Avoid optimizing P99 on tiny sample sets where tail estimates are unstable. Likewise, avoid reporting only the mean, which masks tails.

A benchmark report should include at least sample count, duration, P50, P95, P99, throughput, and error/timeout rates where relevant.

## 20. Separating Warm-Up Samples from Steady-State Samples

When measuring steady state, you may discard warm-up samples from the main dataset, provided you disclose:

- How long warm-up lasted or what condition ended it.
- How many samples were discarded.
- Whether the runtime truly stabilized or merely ran for a fixed duration.
- Whether compilation, caching, or connection setup continued during measurement.

Never drop warm-up samples and then claim the system always performs at steady-state speed. When startup or first-request latency matters, report those cohorts separately.

### 20.1. Steady-State Criteria

Use sliding observation windows to verify:

- Latency percentiles show no clear upward or downward drift.
- Throughput and CPU utilization remain relatively stable.
- Cache sizes and hit ratios approach target levels.
- JIT compilation or lazy initialization has tapered off where applicable.
- Connection and worker pools have reached expected sizes.

A fixed timer alone may fall short. Criteria should match the workload and runtime.

## 21. Controlling the Benchmark Environment

Environmental factors can outweigh code changes:

- CPU model, core count, and frequency scaling.
- Thermal throttling and power profiles.
- Memory capacity, NUMA placement, and page faults.
- OS version, kernel, and filesystem.
- Runtime version, compiler flags, and GC configuration.
- Background processes, antivirus, indexing, and backups.
- Container quotas, CPU limits, and memory limits.
- Network paths, DNS, TLS, and dependency states.

Record configurations and keep them identical between baseline and candidate. If the environment changes, re-run the baseline on the new environment instead of comparing measurements taken under different conditions.

## 22. Cache State and Measurement Fairness

Caches operate at multiple layers:

- CPU caches and branch predictors.
- Runtime/JIT caches.
- Application caches.
- Filesystem page cache.
- Database buffers/caches.
- DNS and connection pools.

Benchmarks can target:

- **Warm-cache tests:** measuring behavior once common data is cached.
- **Cold-cache tests:** measuring behavior when caches are empty or controlledly cleared.
- **Mixed-cache tests:** simulating hit/miss distributions matching production.

Never compare a cold-cache baseline against a warm-cache candidate. When caches cannot be safely reset, use symmetric procedures, alternate execution order, or run long enough for states to converge.

## 23. Observer Effect: Measurement Alters the System

Instrumentation carries costs:

- Logging every request creates I/O and lock contention.
- Sampling profilers consume CPU.
- Trace spans increase allocations and memory pressure.
- Debug builds alter compiler optimizations.
- Benchmark harnesses add threads and network traffic.

This is the observer effect: measurement tools modify the observed system.

To minimize interference:

- Prefer sampling over logging every event where suitable.
- Measure instrumentation overhead separately.
- Compare with and without profilers active.
- Keep build configurations identical between compared versions.
- Avoid adding debug assertions or extra logging to only one side of a comparison.

Never eliminate all observability blindly; understand and quantify its overhead.

## 24. CPU Frequency, Thermals, and Power States

CPUs adjust frequencies and power states with load, temperature, and power policies. Short benchmarks may run on turbo boost; long benchmarks can hit thermal limits and throttle.

Results depend on:

- Power profile and governor.
- Initial machine temperature.
- Thermal throttling.
- CPU package power limits.
- Core migration and scheduling.
- Background tasks sharing CPUs.

For accurate comparisons, hold power and thermal conditions steady and monitor frequencies/temperatures when they influence runs. Never disable thermal protections just to make benchmark numbers look better.

## 25. Optimizing Startup Can Slow Steady State

Several techniques trade startup against steady state:

| Technique | Potential Benefit | Cost / Risk |
| --- | --- | --- |
| Lazy loading | Fast startup; instantiates only what is used. | Higher first-use latency. |
| Preloading | Faster initial requests. | Longer startup, higher memory usage. |
| JIT warm-up | Hot paths run faster later. | CPU/latency spikes during warm-up. |
| AOT compilation | Lower runtime compilation cost. | Larger binaries/pipelines; may miss runtime profile optimizations. |
| Aggressive caching | Cuts repeated work. | Memory footprint and invalidation cost. |
| Large worker pools | Higher concurrency under load. | Higher startup, memory, and contention. |

Evaluate the full lifecycle: time-to-ready, first-use latency, steady state, and resource cost.

## 26. Optimizing P50 Can Degrade P99

An optimization can accelerate common cases while slowing rare ones:

- Fast caches speed hits, while misses incur extra lookups or rebuilds.
- Batching boosts throughput, while the first request in a batch waits for the batch to fill.
- Lock-free fast paths cut normal overhead, while retry loops inflate tails under contention.
- Background compaction improves locality while introducing pauses.
- Lazy initialization trims startup while penalizing the first request.

Analyze latency across request types, cache states, concurrency levels, and runtime phases. Averages hide vital trade-offs.

## 27. Benchmarking Before and After Optimization

A structured comparison workflow:

1. Define the hypothesis and target metrics.
2. Lock down workload, environment, and load model.
3. Measure the baseline multiple times.
4. Apply the change.
5. Run the exact same procedure for the candidate.
6. Compare latency distributions, throughput, error rates, and resource consumption.
7. Repeat if differences sit near noise levels.
8. Test additional workloads to catch regressions.

~~~mermaid
flowchart TD
    A["Define hypothesis / metrics"]
    B["Fix workload and environment"]
    C["Measure baseline"]
    D["Apply optimization"]
    E["Measure candidate"]
    F{"Improvement exceeds noise?"}
    G["Check regressions and trade-offs"]
    H["Revise hypothesis / repeat"]
    I["Record evidence and decision"]
    A --> B --> C --> D --> E --> F
    F -->|"Yes"| G --> I
    F -->|"Unclear"| H --> B
~~~

Changing multiple variables simultaneously obscures which change caused improvements or regressions. Whenever possible, isolate one change at a time or use controlled experiments.

## 28. Never Run a Benchmark Only Once

A single run can be skewed by:

- Background tasks.
- CPU cache state.
- Network jitter.
- Garbage collection.
- Compilation or lazy initialization.
- Scheduler timing.

Repeat runs and report dispersion. When feasible, alternate execution order (A/B/B/A or randomized order) to mitigate thermal and time-drift biases.

If the candidate always runs after the baseline, the candidate might benefit from warmer caches—or suffer from thermal throttling. Run order itself is an experimental variable.

## 29. Regressions to Check Beyond Target Metrics

When optimizing latency, do not overlook:

- CPU time and utilization.
- Peak and steady-state memory.
- Allocation rates and GC activity.
- Throughput and queue depth.
- Error, timeout, and retry rates.
- Startup time and warm-up duration.
- Tail latency per endpoint or tenant.
- Infrastructure and energy costs where relevant.

Cutting latency by 5% while doubling memory can trigger OOM failures at scale. Raising throughput while inflating P99 can hurt interactive users.

## 30. Data and Workload Representativeness

A workload is more than requests per second. It should reflect:

- Input size distributions.
- Key distributions and locality.
- Fresh vs. older data ratios.
- Cache hit/miss ratios.
- Burst and idle periods.
- Read/write mixes.
- Client counts and concurrency.
- Dependency latency and failures.
- Request cancellations, retries, and timeouts.

Benchmarking a single repeated key can yield near-100% cache hits. Production with millions of keys may miss constantly. Benchmark findings fail to generalize when data patterns differ sharply.

## 31. Benchmarking in Containers and Virtual Machines

Containers may enforce CPU quotas, memory limits, or I/O bandwidth caps. VMs can share physical hosts, suffer oversubscription, or experience hypervisor scheduling delays.

These affect:

- Warm-up and JIT compilation times.
- Scheduler latency and timer dispatch.
- GC pauses and memory pressure.
- CPU frequency and steal time.
- I/O and network throughput.

Record effective resource limits rather than only CPU counts visible inside the guest. Baseline and candidate should run under identical quotas and host classes, or be normalized appropriately.

## 32. Reproducible Benchmark Reports

A report should document:

| Category | Information |
| --- | --- |
| Software | Commit/build ID, runtime version, compiler flags, dependency versions. |
| Hardware | CPU, memory, storage, network, and architecture. |
| Environment | OS/kernel, VM/container, quotas, power profile. |
| Workload | Input distribution, arrival model, concurrency, duration. |
| Warm-up | Procedure, termination criteria, discarded samples. |
| Measurement | Clock, start/end boundaries, sampling, histogram method. |
| Results | P50/P95/P99, mean, throughput, error rate, CPU/memory. |
| Repetition | Run count, ordering, variance, uncertainty. |
| Caveats | Unmodeled production traits or measurement limits. |

Results can be compared fairly only when others understand how they were produced.

## 33. Diagnosing Anomalous Benchmark Results

When results fluctuate or contradict production behavior, check:

| Symptom | What to Investigate |
| --- | --- |
| Slow first run, fast afterward | Cold start, lazy init, JIT, caches, connection setup. |
| Good mean, bad P99 | Tail latency, GC, lock contention, queueing, background work. |
| Fast benchmark, slow production | Unrepresentative workload/load model, differing dependencies and cache state. |
| High throughput, rising latency | Concurrency, queue depth, saturation. |
| Results vary by run order | Caches, thermal state, frequency scaling, environmental drift. |
| Low CPU, high latency | I/O waits, locks, queues, network, scheduler delays. |
| Unstable warm-up | Unrepresentative workload or ongoing compile/load/cache activity. |
| Candidate faster on only one endpoint | Skewed workload mix or code paths. |
| Fast startup, slow first request | Lazy initialization or incomplete preloading. |
| P99 swings wildly across runs | Sample size, tail events, noise, coordinated omission. |

### 33.1. Questions Before Accepting a Result

- Were the right clock and boundaries used?
- Were cold start and steady state separated?
- Are sample counts sufficient for the target percentile?
- Did the load generator sustain the arrival model?
- Did baseline and candidate share identical cache and environmental states?
- Were errors/timeouts excluded from statistics?
- Were CPU, memory, and error rates checked alongside latency?
- Does the workload represent production?

## 34. Common Misconceptions

**"Warm-up is just JIT compilation."** False. Caches, lazy initialization, connections, page faults, allocators, and hardware states all contribute to warm-up.

**"Measuring after warm-up suffices for every application."** False. Cold starts and first requests can dominate user experience.

**"A single first request represents performance."** False. It may absorb initialization and cache-miss penalties.

**"Mean latency captures the whole experience."** False. Tail latencies can differ dramatically despite similar means.

**"Higher throughput means every request is faster."** False. Queueing and concurrency can raise per-request latency.

**"Benchmarks at the same requests/second are always fair."** False. Arrival models, input distributions, concurrency, and cache states must also match.

**"Dropping warm-up samples means warm-up doesn't need reporting."** False. Explicitly disclose discarded data and report cold start separately if relevant.

**"High percentiles can be concluded from small sample counts."** False. P99 requires ample data and still carries uncertainty.

**"Profilers don't affect results."** False. Instrumentation consumes CPU, memory, and I/O.

**"Running the candidate after the baseline allows direct comparison."** False. Caches, thermals, and machine state can drift with execution order.

**"One synthetic benchmark represents all workloads."** False. Define the simulated scope and test across diverse workloads.

## 35. Self-Check Scenarios

**Scenario A — First request.** A service's first request takes 800 ms while subsequent requests take 20 ms. What should be investigated? **Lazy initialization, JIT, caches, connection setup, and page faults; report first-request latency separately from steady state.**

**Scenario B — JIT warm-up.** Later on, hot paths run faster, yet CPU spikes during warm-up. Is this contradictory? **No.** Compilation overhead can raise warm-up load while steady-state execution runs faster afterward.

**Scenario C — Tail regression.** A candidate lowers P50 by 10% yet raises P99 by 40%. Can the optimization be declared a success? **Not yet.** Investigate the slow request cohort, workload, and SLO targets.

**Scenario D — Closed-loop.** The server pauses for 2 seconds; the client sends a new request only after the previous finishes. What might the benchmark miss? **Arrivals that should have occurred during the pause, causing coordinated omission.**

**Scenario E — Throughput.** Raising concurrency boosts throughput while P95 climbs sharply. What may be happening? **Queueing, contention, or saturation is growing.**

**Scenario F — Cache fairness.** Baseline runs on cold cache; candidate runs on warm cache. Is this comparison fair? **No.** Use symmetric cache procedures or identical mixed-cache workloads.

**Scenario G — Startup trade-off.** Preloading increases startup by 300 ms while cutting first-request latency by 500 ms. Is it better? **Depends on readiness goals and user experience.** Evaluate the full lifecycle and traffic-routing behavior.

**Scenario H — Sample size.** Only 100 samples were gathered to assess P99. Is that enough? **Insufficient for reliable tail estimation; gather more samples and report uncertainty.**

**Scenario I — Observer effect.** Enabling verbose logging makes the candidate slower than the baseline despite identical code. What should you do? **Measure logging overhead and keep instrumentation identical across both runs.**

**Scenario J — Representative workload.** A benchmark repeats a single key while production holds millions of keys. What is the risk? **Unrepresentative cache locality and hit ratio; benchmark results may overestimate real performance.**

**Scenario K — Container quota.** A benchmark runs on a 16-CPU host while the container receives a 2-CPU quota. What must be reported? **Effective CPU quotas/limits, not just host or guest-visible CPU counts.**

**Scenario L — Multiple runs.** The candidate is 1% faster, while run-to-run variance is 4%. Is that enough evidence? **No.** Control noise, increase repetitions, or improve measurement sensitivity.

## 36. Takeaways

Performance depends on runtime state and observation phase. Cold start, warm-up, and steady state differ due to JIT, lazy initialization, caches, connections, allocators, schedulers, and hardware. Clarify whether you are optimizing startup, first request, warm-up, steady state, or recovery.

Latency is a distribution; track P50 and tails such as P95/P99 alongside throughput, error rates, and resource costs. Use monotonic clocks for durations, define exact start/end boundaries, and choose load models carefully to avoid coordinated omission. Workloads, cache states, environments, and sample sizes must be representative and documented so benchmarks remain reproducible.

Sound optimizations require verification across multiple runs, diverse request paths, and relevant runtime phases. Do not chase a flattering average: evaluate trade-offs across startup, first-use latency, steady state, tail latency, throughput, memory, and real-world stability.
