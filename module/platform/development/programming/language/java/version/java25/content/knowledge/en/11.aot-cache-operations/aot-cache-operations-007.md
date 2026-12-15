# Designing Cached vs. Uncached Benchmarks with Multiple Independent Runs

## 1. Goal: Reproducibly Measuring AOT Cache Benefits

The HotSpot JVM AOT cache can reduce startup time and assist warm-up by reusing artifacts prepared during a training run. However, results depend on the application, training workload, JDK, operating system, CPU, classpath, and measurement methodology. One faster run is not enough to prove the cache helps; one slower run is not enough to conclude the cache degrades performance.

This lesson belongs to the **AOT Operations** chapter of the **JAVA_VERSION_JAVA25** module. The exact topic is **"Designing Cached vs. Uncached Benchmarks with Multiple Independent Runs"**. The content focuses on experiment design, establishing baselines, repeating independent JVM launches, measuring startup and warm-up separately, analyzing metric distributions, and making rollout decisions.

In Java 25, the AOT cache is created using the improved command-line ergonomics in JEP 514; JEP 515 adds method execution profiles to the cache. Therefore, measurements should observe both **time-to-ready** and **time to reach steady-state performance**. [JEP 514](https://openjdk.org/jeps/514) · [JEP 515](https://openjdk.org/jeps/515)

### Learning outcomes

After this lesson, you will be able to:

1. Identify the target quantities to measure: process startup, application readiness, warm-up, throughput, or latency.
2. Construct two experimental arms—with and without an AOT cache—using the same artifact and environment.
3. Design multiple independent runs, randomize execution order, and reduce noise.
4. Distinguish a fresh JVM process from a cold OS page cache.
5. Choose appropriate iteration counts and statistics; avoid inferring from a single sample.
6. Measure startup, warm-up, resource usage, and cache creation/distribution costs separately.
7. Verify that the cache actually loaded and identify invalid benchmarks.
8. Write reproducible reports with acceptance thresholds and clear rollout decisions.

## 2. Define the Benchmark Question Before Running

The phrase "the application starts faster" often conflates distinct metrics. Define the question to answer upfront.

| Question | Primary metric | Endpoint |
| --- | --- | --- |
| How long from JVM launch until `main` is invoked? | Process/VM startup | Moment `main` begins |
| When is the application ready to accept work? | Startup-to-ready / time-to-ready | Readiness probe condition met |
| After ready, how long to reach steady performance? | Warm-up time | Reaching defined latency/throughput thresholds |
| How much load can the application handle? | Throughput | Requests/s or records/s over a fixed window |
| How does response quality change? | p50/p95/p99 latency | Latency distribution under identical load |
| Is the cache worth the cost? | Cache size, training/assembly time, CPU/RAM | Total pipeline and operational cost |

**Do not use one metric as a proxy for all.** The AOT cache may improve time-to-ready without changing steady-state throughput; JEP 515 may improve warm-up while startup-to-ready changes little. Conclusions must stay anchored to the exact question asked.

### Defining measurement checkpoints

For a server:

- **T0 — process launch:** the benchmark controller requests launching the JVM process.
- **T1 — process started:** the operating system has created the process.
- **T2 — application ready:** the readiness endpoint or actual readiness signal succeeds.
- **T3 — steady state:** the workload meets predefined performance thresholds across consecutive windows.

When measuring time-to-ready, the primary quantity is `T2 - T0`. When measuring warm-up, the quantity is `T3 - T2` or the elapsed time from T0 to T3 if the system needs total time. State the definition explicitly in the report so others do not compare two different quantities.

## 3. Two Experimental Arms: Uncached and Cached

Each arm must use the exact same application artifact and environment. Change only the AOT configuration being evaluated.

### Arm A — Baseline without AOT cache

Example with JDK 25:

~~~bash
java -XX:AOTMode=off -Xms512m -Xmx2g -jar service.jar
~~~

`-XX:AOTMode=off` instructs the JVM not to use an AOT cache. Keep heap, GC, system properties, environment variables, and application settings identical to the cached arm.

### Arm B — Running with the generated cache

~~~bash
java -XX:AOTCache=service.aot -XX:AOTMode=on -Xms512m -Xmx2g -jar service.jar
~~~

`-XX:AOTMode=on` is the fail-fast mode: if the cache is missing or incompatible, the JVM reports an error rather than silently skipping the cache. This mode is valuable in benchmarks and CI to ensure Arm B is genuinely testing the cache. In production operations, `auto` is usually more suitable if the application must continue running even if the cache fails to load.

### Comparison conditions

| Component | Baseline A | Cached B |
| --- | --- | --- |
| Application JAR | Same artifact | Same artifact |
| JDK vendor/build | Same | Same |
| OS/CPU | Same host or equivalent host pool | Same |
| Heap/GC | Same configuration | Same configuration |
| Environment/config | Same | Same |
| Dependencies/classpath | Same | Same |
| Workload and data | Same | Same |
| AOT cache | Disabled | Verified cache loaded |

If you simultaneously change the JDK, GC, heap, framework, container base image, or code, you are no longer isolating the impact of the AOT cache. That may be a useful upgrade experiment, but it must be named and designed as a separate experiment.

**Note:** `-XX:AOTMode` relates to how the JVM configures AOT class linking. Keep relevant JVM options consistent and record the full command line. If you need to separate the effect of the AOT cache from another JVM optimization, design a separate experimental matrix rather than mixing them into the initial A/B comparison.

## 4. Build the Cache First; Exclude Training Cost from Startup

The benchmark workflow must be split into two phases:

1. **Preparation:** build the artifact, run training, perform assembly, and verify the cache.
2. **Measurement:** multiple fresh application launches, with or without the cache.

Example creating the cache with Java 25:

~~~bash
java -XX:AOTCacheOutput=service.aot -jar service.jar
~~~

This is JDK 25's streamlined workflow per JEP 514. For a server, keep the application running while sending the training workload, then terminate recording in a controlled manner so the JVM completes the cache. Do not use a run that merely starts the server and immediately shuts down if the goal is evaluating warm-up and method profiles.

To separate training from assembly:

~~~bash
java -XX:AOTMode=record -XX:AOTConfiguration=service.aotconfig -jar service.jar
~~~

~~~bash
java -XX:AOTMode=create -XX:AOTConfiguration=service.aotconfig -XX:AOTCache=service.aot -jar service.jar
~~~

The `create` phase does not execute application business logic; it generates the cache from the recorded configuration. Use the split workflow when coordinating resources or multi-stage pipelines.

**Do not count training/assembly time toward the time-to-ready of cached runs.** That is an artifact preparation cost and should be reported separately under overall costs.

### Verify the cache before benchmarking

~~~bash
java -XX:AOTCache=service.aot -XX:AOTMode=on -Xlog:aot -jar service.jar
~~~

Run a smoke test to verify the cache can be loaded. If logs show a mismatch or the cache is unused, halt the benchmark and fix compatibility conditions. Do not label Arm B results as "cached" simply because the command line includes an `.aot` filename.

## 5. What Constitutes an Independent Run?

For startup benchmarks, **one independent sample is one fresh JVM process launch** starting the application from a clean process state. It is not an HTTP request, a loop inside the same JVM, or a method call.

~~~text
Run 01: Fresh JVM process -> readiness -> workload -> shutdown
Run 02: Fresh JVM process -> readiness -> workload -> shutdown
Run 03: Fresh JVM process -> readiness -> workload -> shutdown
...
Run N : Fresh JVM process -> readiness -> workload -> shutdown
~~~

In each run:

- Create a new JVM process.
- Use the same artifact and configuration for that arm.
- Record launch, readiness, and resource metrics.
- Send the workload following the identical scenario if measuring warm-up.
- Terminate the process and wait for resources to be released before the next iteration.

**Do not measure startup multiple times inside the same JVM** and treat the iterations as independent samples. The JVM has already loaded classes, initialized the JIT, and populated its heap and internal caches; subsequent iterations within the same process no longer represent a fresh startup.

## 6. Distinguishing Fresh Process, Cold Start, and OS Page Cache

A fresh JVM process does not mean the entire machine is in a cold state.

| State | Meaning |
| --- | --- |
| Fresh JVM process | New process; heap/JIT state from prior processes is not reused |
| Warm OS page cache | JAR files, native libraries, or cache may remain in OS RAM |
| Cold OS page cache | File pages are not yet in the page cache; physical I/O may occur |
| Fresh container/pod | New container, though host node and page cache may still be warm |
| Fresh host/VM | Brand-new or freshly rebooted machine; still depends on storage and infrastructure |

### Two measurement modes to separate

**A. Cold process on a normal host**

Each sample spawns a fresh JVM, without attempting to clear the OS page cache. This usually matches restarting a process or scaling out an instance on an active node.

**B. Cold host/page-cache**

Measure separately on a machine/VM prepared to reduce OS file cache effects. How this is done depends on the OS and administrative privileges; never arbitrarily run commands to drop page caches on production hosts. When needed, use a dedicated test VM/host, reboots, or approved administrative procedures.

Do not mix both modes in the same dataset. Explicitly label benchmarks as "fresh JVM process, host page cache uncontrolled/warm" or "cold host" to avoid misnaming.

## 7. Choosing a Representative Training Workload

A cache only delivers value when training reflects what the application executes in deployment. JDK 25 includes JEP 515 to store method execution profiles in the AOT cache; therefore, the training workload affects not only class loading but also which method profiles get recorded.

### Training coverage matrix

| Application type | Flows to include in training |
| --- | --- |
| REST API | Startup, authentication, key endpoints, validation, serialization |
| Spring Boot | `ApplicationContext`, controllers/services, repositories/clients, and readiness |
| Batch | Reading sample inputs, pipeline processing, writing test outputs |
| Messaging | Listener initialization, deserializing and processing sample messages |
| CLI | Common commands and primary processing branches |
| Background worker | Schedulers/tasks, queue polling, and representative data operations |

A startup-only training run that exits immediately can be useful for verifying startup artifacts. It does not prove method profiles reflect business flows that were never executed.

### Isolate training from measurement runs

- Create the cache once from a defined workload.
- Do not update source/dependencies between cache creation and measurement.
- Use the same cache across all runs of Arm B.
- Do not retrain mid-way through a sample set.
- If changing the training workload, build a new cache and start a new versioned experiment.

### Avoid overly broad training

Large test suites can load test frameworks, mocks, assertion libraries, and classes absent from production. This bloats the cache and alters class loading. Use selective smoke/integration workloads, synthetic data, and sandboxed external services; avoid replaying production side effects.

## 8. Defining the Warm-Up Measurement Workload

Warm-up requires a stable workload identical across both arms.

A simple scenario for a REST API:

1. Wait for readiness.
2. Start the load generator after a fixed delay.
3. Send the exact same request mix, concurrency, payload sizes, and arrival rate.
4. Record latency/throughput across consecutive time windows.
5. Determine when the predefined steady-state threshold is met.
6. Stop load, save metrics, and terminate the process.

### Define steady state before running

An example convention you might use:

- Throughput reaches at least 95% of the defined target.
- p95 latency does not exceed the SLO.
- Conditions hold for three consecutive 30-second windows.

This is only an example. Systems must select criteria based on SLOs and workload type. For batch jobs, steady state might be records/s; for APIs, throughput and latency under constant load.

### Do not confuse request samples with run samples

Within a single JVM process, 10,000 requests produce 10,000 latency observations, yet they share the same startup, JIT state, heap state, and process environment. They **are not 10,000 independent startup samples**.

For warm-up, compute a single time-to-steady-state value per process run; then compare the distribution across runs. Requests within the same run characterize that run's service quality, without increasing the count of independent JVM runs.

## 9. Iteration Count: How Many Runs Are Enough?

There is no single right number for every application. Sample size depends on variance, the target estimator, expected improvement, and acceptable confidence interval width.

Practical guidelines:

| Purpose | Independent runs per arm | Interpretation |
| --- | ---: | --- |
| Smoke/pipeline check | 3–5 | Only confirms the workflow executes; insufficient for performance conclusions |
| Pilot to estimate variance | 10–15 | Identifies noise, failures, and rough spread estimates |
| Controlled median comparison | 30–50 or more | Pragmatic starting point; still inspect CI width |
| Stable p95 estimation | Often 100–200+ | Requires more samples; choose based on desired precision |
| Multi-zone/instance infrastructure comparison | Stratified | Requires sufficient samples per environment stratum |

These numbers are **planning guidelines**, not statistical guarantees. If data is highly noisy, even 50 samples may be insufficient. For strict decision-making, run a pilot to estimate variance and calculate the required sample size for the minimum effect size of interest.

### Why does p95 require more samples?

p95 is a tail percentile. With 20 launches, only about one observation sits in the upper 5% tail; that single point is insufficient for a stable p95 estimate. When sample counts are small, report the median and confidence interval, and clearly label p95 as an exploratory estimate.

Do not increase request count inside a single JVM to inflate startup sample size. To increase startup sample size, increase the number of independent process launches.

## 10. Randomizing Run Order and Using Paired Blocks

If you run all baseline trials first and all cached trials afterward, the machine may heat up, cloud infrastructure may shift, nodes may trigger background jobs, or the OS file cache may warm up. Results then become confounded with experimental order.

Use a **paired block** design:

~~~text
Block 01: A (no cache) -> B (with cache)
Block 02: B (with cache) -> A (no cache)
Block 03: B (with cache) -> A (no cache)
Block 04: A (no cache) -> B (with cache)
...
~~~

Within each block, the two runs occur close together under similar conditions, with the A/B order randomized. This reduces the impact of temporal drift.

Every run remains a fresh process. Pairing merely compares two conditions closer in time; it does not make samples completely independent of environment shifts. If spanning multiple machines, stratify by host/instance and report per-stratum results before aggregating.

### Practices to avoid

- Running A concurrently with B on the same host, creating CPU/memory/I/O contention.
- Running unrelated benchmarks simultaneously.
- Always running baseline in the morning and cached in the afternoon.
- Selecting run order after looking at results.
- Dropping slow samples without a predefined exclusion rule.

## 11. Controlling Environmental Variables

For a meaningful A/B comparison, hold the following factors constant or record them explicitly:

| Category | What to control |
| --- | --- |
| JDK | Vendor, exact version/build, architecture |
| JVM | Heap, GC, flags, agents, system properties |
| Application | Artifact checksum, dependencies, classpath order |
| OS/host | Kernel/OS build, CPU model, RAM, storage |
| Container | CPU quota, memory limit, image digest |
| Runtime load | Background processes, co-tenancy, CPU throttling |
| Application config | Profile, environment variables, sandboxed secrets |
| Dependencies | Database, broker, network endpoints, test data |
| Logging | Log level, appenders, output destination |
| Observability | Agents, JFR settings, tracing/exporters |
| File cache | Warm/cold page-cache policy |
| Workload | Request mix, payload, concurrency, arrival rate |

### JVM flags and agents

Keep flags identical between A and B, changing only the AOT configuration under test. Agents that alter class loading may render the cache incompatible; verify with `-XX:AOTMode=on` and logs before running the benchmark. If an agent is required in production, the benchmark must include that exact agent.

### Prevent the load generator from becoming a bottleneck

The load generator should run on a separate host or have ample resources. Monitor its CPU and network. If the load generator itself saturates, observed throughput and latency no longer reflect application capacity.

## 12. Measuring Startup-to-Ready Using Real Signals

Do not rely solely on the timestamp of a `"Started ..."` log line if the application still needs to register endpoints, open connections, or complete readiness afterward. Use the actual readiness endpoint or serving signal that production orchestration uses.

With Spring Boot, you can use the readiness health group if Actuator is configured appropriately. For example, the path might be:

~~~text
/actuator/health/readiness
~~~

The benchmark controller should:

1. Record the timestamp right before spawning the process.
2. Launch the JVM.
3. Poll the readiness endpoint at a fixed interval.
4. Record the timestamp when readiness first succeeds.
5. If it times out or the process exits, record the run as a failure; do not substitute a dummy startup number.
6. Send the workload after readiness if measuring warm-up.

Use a monotonic clock in the harness, such as `System.nanoTime()` or an equivalent monotonic clock. Do not compute differences between wall-clock timestamps from two machines because clock skew introduces error.

### Separate timeouts and failures

If a run fails to reach readiness within the limit, record process state, exit code, timeout duration, sanitized error logs, A/B arm, and environment conditions.

Do not omit timeouts from the table and analyze only successful runs; failure rate is a performance/operational outcome that must be reported separately.
## 13. Measuring Warm-Up with Time Windows

Record throughput and latency across fixed windows, such as 10 or 30 seconds. A single run produces a time series:

~~~text
time since ready | throughput | p95 latency | CPU
0-30s            | ...
30-60s           | ...
60-90s           | ...
90-120s          | ...
...
~~~

From this series, identify the first window meeting the steady-state criteria and sustaining them across the predefined consecutive windows.

### Illustrative example

Suppose the criteria are throughput ≥ 950 requests/s and p95 ≤ 100 ms across three consecutive 30-second windows.

| Run | First time meeting both conditions | Sustained for 3 windows? | Warm-up time |
| --- | ---: | --- | ---: |
| A-01 | 120 s | Yes | 120 s |
| A-02 | 150 s | Yes | 150 s |
| B-01 | 60 s | Yes | 60 s |
| B-02 | 90 s | Yes | 90 s |

Numbers are purely for illustrating the calculation. In real benchmarks, save the full time series and apply identical criteria to both arms. Never choose steady-state criteria after seeing which arm wins.

## 14. Analyzing Results: Median, p95, Dispersion, and CI

For each arm, report at least:

- Count of valid independent runs and count of failures.
- Median startup-to-ready.
- p95 if sample count is sufficient.
- Median/p95 warm-up time.
- Dispersion (IQR or MAD; standard deviation may be added if appropriate for the data).
- Confidence interval for the difference or improvement ratio.

### Percentage improvement formulas

For metrics where **lower is better** (startup, latency, warm-up):

\[
Improvement(\%) =
\frac{Baseline - Cached}{Baseline} \times 100
\]

Illustrative example: baseline median time-to-ready 2.4 seconds, cached 1.9 seconds:

\[
\frac{2.4 - 1.9}{2.4} \times 100 \approx 20.8\%
\]

If cached exceeds baseline, the result is negative: the cache worsened that metric.

For throughput (higher is better), use the gain formula:

\[
Gain(\%) =
\frac{Cached - Baseline}{Baseline} \times 100
\]

### Prefer paired difference comparisons

With paired blocks, compute the difference or B/A ratio within each block and analyze the distribution of those differences. Bootstrapping can estimate a confidence interval for the median improvement or median ratio.

Do not simply compare two separate medians and declare certainty. If the effect's confidence interval is very wide or spans both substantial gains and regressions, the appropriate conclusion is **insufficient evidence**, requiring more samples or tighter noise control.

### Do not remove outliers arbitrarily

A slow startup may stem from host contention, GC, disk I/O, or a genuine cache defect. Exclude a sample only with a pre-established rule and independent evidence—such as a host network drop or an unrelated benchmark running accidentally. Report the count of excluded samples, reasons, and before/after results if exclusion significantly alters conclusions.

## 15. Reporting Startup and Warm-Up Separately

The results table should separate metrics:

| Metric | Baseline | Cached | Change | Conclusion |
| --- | ---: | ---: | ---: | --- |
| Startup-to-ready median | ... | ... | ...% | ... |
| Startup-to-ready p95 | ... | ... | ...% | ... |
| Warm-up-to-steady median | ... | ... | ...% | ... |
| Warm-up-to-steady p95 | ... | ... | ...% | ... |
| Steady throughput | ... | ... | ...% | ... |
| Steady p95 latency | ... | ... | ...% | ... |
| RSS peak | ... | ... | ...% | ... |
| CPU during startup | ... | ... | ...% | ... |
| Cache artifact size | — | ... | ... | ... |

An outcome might show startup dropping 20%, warm-up dropping 30%, yet steady-state throughput nearly unchanged. That can still be valuable for services that scale out frequently or are short-lived; for servers running for days with rare restarts, benefits may be smaller than costs.

## 16. Tracking Cache Resources and Costs

Do not evaluate an AOT cache solely by startup seconds. The cache adds an artifact and a preparation pipeline.

Monitor:

- `.aot` file size.
- Training and assembly duration.
- CPU/RAM consumed during cache creation.
- Peak memory when training and assembly processes overlap.
- Storage and cache distribution costs across nodes.
- RSS/heap and CPU on cached startups.
- Cache load success rate after deployment.
- Cost of recreating the cache on every build.

In the single-command `-XX:AOTCacheOutput` workflow, the JVM launches a second JVM for assembly after training. The assembly process has its own heap; with large heap configurations, peak resource usage can reach roughly double the training heap plus additional overhead. When benchmarking inside RAM-constrained containers, inspect memory peaks so you do not mistake a cache-creation OOM for application performance.

## 17. Cache Compatibility Is a Prerequisite for a Valid Benchmark

Per Java 25 documentation, the AOT cache is tied to the application, JDK release, OS, and CPU architecture. Training and deployment must be consistent in environment, classpath, and artifact state.

Pre-benchmark checklist:

- Same JDK release; record vendor and build.
- Same OS and CPU architecture.
- Same application artifact and dependency set.
- Preserve JAR timestamps between training and deployment.
- Classpath is a compatible JAR list preserving order; production classpath must be a superset per AOT documentation requirements.
- No JVMTI agents altering bootstrap/system class loaders in an incompatible way.
- Use identical JVM flags related to class loading and instrumentation.
- Create a new cache after rebuilding the application, changing dependencies, or upgrading the JDK.

### Verify using `AOTMode=on`

~~~bash
java -XX:AOTCache=service.aot -XX:AOTMode=on -Xlog:aot,class+path=info -jar service.jar
~~~

If the cache cannot be loaded, the JVM must report an error in `on` mode. Fix the cause before benchmarking. Production may use `auto` to fall back without a cache if incompatible; in benchmarks, however, strict mode prevents mislabeling an uncached run as cached.

### Specific note on GC in JDK 25

JDK 25's AOT object cache does not yet support ZGC. If the application uses ZGC, do not design a cached arm assuming JDK 25 can load the object cache under that configuration. JDK 26 extends AOT object caching to any GC via JEP 516; when migrating JDKs, build a new cache and design a new experiment rather than mixing measurements across two releases.

## 18. Common Benchmark Design Mistakes

| Mistake | Why it invalidates results | How to fix |
| --- | --- | --- |
| Running each arm only once | Variance is unknown | Repeat across multiple independent processes |
| Sending many requests in one JVM and counting them as startup samples | Requests share JVM state | Every startup sample must be a new process |
| Running all baseline trials then all cached trials | Thermal/host/load drift | Randomized paired blocks |
| Calling a fresh process a cold machine | OS page cache may still be warm | Explicitly document page-cache condition |
| Counting cache creation time in startup | Conflates preparation cost with deployment startup | Report training/assembly separately |
| Startup-only training while drawing warm-up conclusions | Lacks representative method profiles | Train realistic business workflows |
| Not verifying cache load | Arm B may be running uncached | Use `AOTMode=on` and `-Xlog:aot` |
| Different heap/GC/CPU limits between arms | Fails to isolate AOT impact | Keep runtime settings consistent |
| Running benchmarks concurrently on the same host | Resource contention | Serialize runs or use separate hosts |
| Omitting timeouts/failures from reports | Makes results look artificially good | Report failure rates and exclusion rules |
| Reporting only the mean | Outliers skew results | Median, p95, IQR/MAD, CI |
| Using p95 with very few samples | Tail distribution is unstable | Increase samples or mark exploratory |
| Enabling JFR/tracing on only one arm | Instrumentation alters overhead | Identical instrumentation or measure separately |
| Changing code/dependencies mid-benchmark | Cache and artifact no longer match | Freeze artifact, rebuild cache on changes |

## 19. Example Results Report (Illustrative Numbers)

Suppose 40 paired blocks were executed, each containing one baseline run and one cached run, totaling 80 fresh JVM launches. Same JDK 25, same artifact, same host, same heap/GC, and same workload.

| Metric | Uncached | Cached | Improvement |
| --- | ---: | ---: | ---: |
| Startup-to-ready median | 2.40 s | 1.90 s | 20.8% |
| Startup-to-ready p95 | 3.20 s | 2.50 s | 21.9% |
| Warm-up median | 150 s | 95 s | 36.7% |
| Steady throughput | 1,000 req/s | 1,005 req/s | 0.5% |
| Steady p95 latency | 85 ms | 84 ms | 1.2% |
| Peak RSS | 620 MB | 650 MB | +4.8% |
| Cache artifact | — | 38 MB | — |

**Illustrative interpretation:**

- Startup and warm-up improved clearly under this workload.
- Steady-state throughput and latency were nearly unchanged; the cache primarily benefits early phases.
- Peak RSS increased slightly; evaluate whether this increase affects container density.
- Production cannot be decided from this table alone: also examine CI time, cache distribution, cache load success, confidence intervals, and regeneration costs.

For example, if a paired bootstrap CI for median startup improvement is 15–25%, the result carries higher confidence than a single 20.8% point estimate. If the CI spans -5% to +30%, evidence is insufficient to claim consistent improvement.

**All figures in the table are purely illustrative**, not official Oracle benchmarks or predictions for any specific application.

## 20. Acceptance Thresholds and Deployment Decisions

Before running, the team must agree on thresholds:

- What minimum percentage or millisecond reduction in startup-to-ready is required?
- Is warm-up a critical SLO?
- What is the maximum allowable Peak RSS increase?
- How much storage may the cache artifact consume?
- How much CPU/RAM and CI time may training/assembly consume?
- What is the minimum acceptable cache load success rate?
- Is an uncached fallback available if deployment fails?

Illustrative policy example:

| Condition | Decision |
| --- | --- |
| Startup improves with tight CI, warm-up better, RSS within budget | Recommend canary |
| Startup improves yet cache load failures appear | Hold rollout; fix compatibility |
| Warm-up improves yet startup unchanged, very long-lived service | Weigh practical benefit against cost |
| Startup drops yet RSS exceeds container limits | Reject until memory budget is resolved |
| Results show no clear difference | Omit cache from pipeline absent other benefits |
| Small sample size or overly wide CI | Keep measuring, do not conclude |

Good criteria should align with SLOs and business impact, rather than picking thresholds after seeing the numbers.

## 21. Hands-On Exercise: Benchmarking AOT Cache for a Java 25 Service

### Context

You have a REST service running JDK 25, starting in a container and receiving traffic from a load balancer. The goal is reducing time-to-ready during autoscaling without pushing RSS past limits.

### Tasks

1. Record JDK vendor/build, OS/CPU, container limits, JVM flags, and application artifact checksum.
2. Create a training workload covering startup and at least two representative business flows.
3. Generate `service.aot` using `-XX:AOTCacheOutput`.
4. Verify the cache with `-XX:AOTMode=on` and AOT logs.
5. Write two identical launch commands, one with `AOTMode=off` and one with the cache.
6. Use an external harness to launch a fresh JVM process for each run and measure launch-to-readiness with a monotonic clock.
7. Run a pilot of 10–15 iterations per arm to find noise sources; then choose the formal sample size based on variance and target metrics.
8. Run paired blocks, randomize A/B order, and never run two benchmarks concurrently on the same host.
9. In each run, send the same workload and measure warm-up-to-steady-state, throughput, and p95 latency.
10. Report median, p95 (if enough samples), IQR/MAD, confidence interval, and failure rate.
11. Record peak RSS, CPU, cache size, training/assembly time, and pipeline cost.
12. Write a conclusion: whether thresholds are met, applicability limits, and canary/rollback conditions.

### Sample recording table

| Run | Block | Variant | Process start | Ready time (ms) | Warm-up (s) | Peak RSS (MB) | Failure |
| ---: | ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | 1 | A | ... | ... | ... | ... | ... |
| 2 | 1 | B | ... | ... | ... | ... | ... |
| 3 | 2 | B | ... | ... | ... | ... | ... |
| 4 | 2 | A | ... | ... | ... | ... | ... |

This is a template table; each row must correspond to a new process run. Do not log multiple requests from the same process as multiple startup rows.

### Self-assessment questions

1. Does a fresh JVM process imply a cold OS page cache?
2. Why must each startup sample be a new process?
3. Why must the A/B run order be randomized?
4. Why are startup-to-ready and warm-up-to-steady two separate metrics?
5. When is `AOTMode=on` better suited than `auto` in benchmarks?
6. Why should training/assembly time be excluded from deployment startup timings?
7. How does JEP 515 elevate the importance of the training workload?
8. Why are 20 runs usually insufficient for a reliable p95 estimate?
9. How do you distinguish a cache that failed to load from a cache that loaded without improving performance?
10. If warm-up improves while steady-state throughput stays flat, what can be concluded?
11. Why must RSS and cache artifact size be recorded alongside startup time?
12. What limitation does JDK 25 have when benchmarking AOT cache with ZGC?

## 22. Checklist Before Accepting Benchmark Results

- [ ] Benchmark question and primary metrics are defined upfront.
- [ ] Baseline and cached variants use the same artifact, JDK, OS/CPU, heap/GC, and workload.
- [ ] Cache is created separately before measurement, excluding training/assembly from startup.
- [ ] Cached arm is verified with `AOTMode=on` and AOT logs.
- [ ] Every startup sample is a fresh JVM process.
- [ ] Fresh process is distinguished from cold OS page cache.
- [ ] A pilot was run to estimate noise and choose sample size.
- [ ] A/B order is randomized in paired blocks.
- [ ] No concurrent benchmarks cause resource contention.
- [ ] Readiness and steady-state criteria are defined upfront.
- [ ] Warm-up workload is identical across both arms.
- [ ] Load generator is not a bottleneck.
- [ ] Median, p95 when samples suffice, dispersion, CI, and failure rate are reported.
- [ ] Outliers are not dropped without predefined criteria and independent evidence.
- [ ] CPU, RSS, cache size, and training/assembly costs are tracked.
- [ ] Cache matches JDK/OS/CPU/artifact/classpath; stale caches are not reused after rebuilds.
- [ ] Target JDK GC limitations are accounted for.
- [ ] Acceptance thresholds, canary plan, and uncached fallback exist.

**Completion criteria:** learners can design a cached vs. uncached AOT cache comparison using multiple independent JVM runs, verify cache loading, measure startup and warm-up separately, control OS page cache and environmental variables, analyze metric distributions with confidence intervals, and make decisions grounded in SLOs and real costs.

## 23. Official Documentation and Benchmarking Guides

- [The java Command — Java SE 25, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `AOTCache`, `AOTCacheOutput`, `AOTConfiguration`, `AOTMode`, compatibility conditions, and handling unloadable caches.
- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): architecture and consistency between training and deployment.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): streamlined cache creation in JDK 25.
- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): method profiles included in the AOT cache to assist warm-up.
- [Inside Java — Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/): training/assembly workflows, workload selection, compatibility, and cache verification.
- [HotSpotAOTCacheMXBean — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/jdk/management/HotSpotAOTCacheMXBean.html): AOT recording management information and ending recordings.
- [JDK 26 — Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): AOT object caching changes with JEP 516 when upgrading to JDK 26.

When applying this benchmarking guide to JDKs newer than Java 25, check command options, GC limitations, and cache conditions for the target release. Do not merge measurements from two JDK releases into a single comparison and attribute the entire difference to the AOT cache.
