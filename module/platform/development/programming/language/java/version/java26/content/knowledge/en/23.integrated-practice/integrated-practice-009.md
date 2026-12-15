# Measuring G1 and Startup with AOT Cache on Java 26

## Objectives

After this lab, you will be able to:

- Explain how JEP 522 changes G1 card table synchronization and why that can improve throughput.
- Measure GC pauses, GC CPU time, heap, throughput, and latency in a repeatable workload.
- Separate the impact of G1 from the impact of the AOT cache.
- Create an AOT cache using either the one-step workflow or separated training and assembly.
- Design a training workload representative enough for production without causing dangerous side effects.
- Verify that the JVM actually loads the cache and know how to handle incompatible caches.
- Compare startup-to-ready and warmup time across runs under identical conditions.
- Make deployment decisions based on measured metrics rather than a single benchmark result.

## 1. Practice Problem

Suppose you operate a Java service with the following responsibilities:

- Starting an HTTP server, loading configuration, and registering dependencies.
- Reading a catalog, searching, and returning JSON responses.
- Handling requests with heavily linked object graphs such as orders, customers, and line items.
- Allocating objects, updating reference fields, and using in-memory caches.
- Running background tasks after the service becomes ready.

The goal is to evaluate two HotSpot changes in Java 26:

1. **JEP 522 – G1 GC: Improve Throughput by Reducing Synchronization:** reduces synchronization overhead between application threads and G1 refinement threads by changing how card tables are managed.
2. **JEP 516 – Ahead-of-Time Object Caching with Any GC:** extends the AOT cache so object caching works with any HotSpot garbage collector, including G1 and ZGC.

The AOT cache also builds on improvements from earlier releases:

- JEP 483 in JDK 24: AOT class loading and linking.
- JEP 515 in JDK 25: storing method execution profiles in the AOT cache so the JIT can optimize earlier.
- JEP 516 in JDK 26: object caching supporting any GC.

These two features solve different problems. JEP 522 improves G1's execution path while the application is running; the AOT cache shifts part of startup and warmup work into a prior preparation phase. Each impact must be measured separately.

## 2. G1 in Java 26: Card Table Changes

G1 divides the heap into regions and maintains remembered sets to track where locations outside a collection set may reference regions being collected. The heap is logically partitioned into small cards. When the application writes a reference, a write barrier marks the corresponding card dirty for G1 to process.

Before JEP 522, application threads and refinement threads coordinated on the same card table. Refinement threads processed dirty cards in the background to update cross-region reference information. Coordinating on the same structure required synchronization and made the write barrier more expensive, especially on workloads that update many reference fields.

JDK 26 introduces a second card table:

1. Application threads update the active card table.
2. Refinement threads work independently on the other card table.
3. When G1 predicts scanning the active table might exceed the pause-time target, G1 swaps the two tables atomically.
4. Refinement threads continue processing the detached table while application threads write to the newly active table.

Conceptual diagram:

~~~text
                 Application threads
                         |
                         | write barrier
                         v
                +-------------------+
                | Active card table |
                +-------------------+
                         |
                  atomic table swap
                         |
                         v
                +-------------------+
                | Card table for    |
                | refinement        |
                +-------------------+
                         ^
                         |
                 Refinement threads
~~~

JEP 522 does not change Java semantics, GC APIs, or how applications allocate objects. It is an internal HotSpot G1 implementation optimization. No preview flag or new application API needs to be enabled to receive this improvement.

Published measurements indicate reference-heavy workloads can see throughput gains of around 5–15%; some less reference-intensive workloads may also see modest gains. On x64, write-barrier instruction counts in some cases drop from roughly 50 to roughly 12. Pause times may decrease slightly. These are benchmark observations, not guarantees for every application. The extra card table may consume roughly 2 MB of native memory per 1 GB of heap.

JEP 522 applies only when using G1. If an application runs ZGC, Parallel GC, or another collector, results cannot be attributed to G1's card table change.

## 3. What Does the AOT Cache Store in Java 26?

The AOT cache is a HotSpot mechanism for storing ahead-of-time preparation results for an application. The cache is produced after a training run and used in subsequent runs to reduce repetitive JVM work.

| JDK | JEP | Contribution to AOT cache |
|---|---|---|
| JDK 24 | JEP 483 | Class loading and linking performed ahead of time and stored in the cache |
| JDK 25 | JEP 515 | Method profiles from training stored to help the JIT optimize earlier |
| JDK 26 | JEP 516 | Object caching works with any GC, including ZGC |

The three groups of stored information can be understood as:

- **Class loading/linking:** which classes were loaded, resolved, and linked during training.
- **Method profiles:** which methods executed frequently and became hot methods in the training workload.
- **Cached heap objects:** certain runtime objects, such as Class metadata and objects they reference like Strings or byte arrays, can be prepared in the cache.

The AOT cache is not a snapshot of business state. Do not use it to restore sessions, transactions, request data, or database state from a prior training run. The application still initializes business state through normal startup procedures.

JEP 516 adds a GC-agnostic object cache format so objects can be materialized into the heap following the rules of the active collector. The JDK can pick an appropriate format heuristically; there is no need to switch collectors just to use the AOT cache. When measuring a G1 workload, keep G1 in both training and production for a fair comparison.

## 4. Defining Metrics to Measure

Do not use a single number to evaluate both G1 and AOT.

| Metric | Interpretation | Goal |
|---|---|---|
| Startup-to-ready | Time from process launch until readiness probe succeeds | Evaluate AOT class loading/linking and object caching |
| Warmup time | Time from readiness until throughput/latency reaches steady state | Evaluate benefits of method profiles and JIT |
| Throughput | Completed requests or operations per second | Evaluate overall processing capacity and G1 impact |
| Latency p50/p95/p99 | Request processing time percentiles | Evaluate user experience |
| GC pause | Time the application is stopped for stop-the-world GC phases | Evaluate GC-induced latency |
| GC CPU time | Cumulative CPU time spent on GC activity | Evaluate collector CPU cost |
| Allocation rate | Amount of objects allocated per unit time | Understand pressure on GC |
| Heap used/committed | Heap currently in use and heap committed to the JVM | Distinguish live set from heap capacity |
| RSS/process memory | Resident memory of the process | Check total resource footprint, including native memory |

Startup-to-ready is not the same as time from `main` invocation until the server opens a socket. Use the exact same readiness probe for all runs and record process start time using a monotonic clock in the orchestrator or benchmark harness.

Warmup also needs a consistent criterion. For example, define the service as stabilized when throughput and latency remain within an agreed variance band across three consecutive measurement intervals. The variance band must match the system's workload; no single percentage threshold fits every application.

## 5. Preparing the Training Workload

The training run must exercise the code paths production actually uses. Starting the server and calling only a health check can leave core business classes and methods out of the cache.

For an HTTP service, select a workload covering request groups such as:

| Request group | Example | Purpose |
|---|---|---|
| Health/readiness | GET /health, GET /ready | Verify service readiness |
| Catalog reads | GET /products, GET /products/{id} | Load data-access and serialization classes |
| Search | GET /search?q=... | Exercise validation, querying, mapping, and responses |
| Order preview | POST /orders/preview | Exercise object-graph paths without writing real data |
| Authentication | POST /login/test | Load security filters and token parsing if in application scope |
| Background tasks | Cache refresh, metadata load | Cover work that actually runs after startup |

Request ratios should come from aggregated application metrics or access logs. For instance, if production sees 60% catalog reads, 25% searches, and 15% order previews, training should approximate those ratios. Do not treat illustrative ratios as universal defaults.

Concurrency levels, payload sizes, data distributions, and request iterations should also resemble production. To collect method profiles, common methods must execute frequently enough; hitting each endpoint once may help class loading without generating useful profiles.

### Isolating Side Effects

A training run executes the real application. A write request may create orders, send emails, publish messages, or call payment services. Therefore:

- Use a staging or sandbox environment configured close to production.
- Use synthetic or anonymized data.
- Use dedicated namespaces, topics, buckets, and accounts.
- Block integrations with irreversible side effects.
- Prefer preview/read-only endpoints if the goal is merely exercising code paths.
- Never replay production messages or create real transactions just to warm up methods.

Do not run the entire unit test suite as training. Test and mock frameworks can load many classes absent in production, bloating and diluting the cache. Pick targeted smoke/integration scenarios.

## 6. Recording the G1 Baseline Without AOT Cache

First, measure the application on JDK 26 with G1 and AOT cache disabled. Use identical heap, JVM flags, artifact, dataset, and workload across all runs.

Example using G1 explicitly to eliminate collector-selection variance:

~~~bash
java -XX:+UseG1GC -XX:AOTMode=off -Xms2g -Xmx2g -Xlog:gc*,safepoint:file=logs/g1-no-aot-%p.log:time,uptime,level,tags -jar app.jar
~~~

Adjust heap size to match the real environment. 2 GB is only an example; the key is keeping Xms/Xmx identical across compared configurations.

Create the `logs` directory beforehand. Each run should have its own log file to avoid overwriting data.

Run the chosen workload and record:

- Process start-to-readiness time.
- Warmup time to steady-state threshold.
- Throughput and p50/p95/p99 latency.
- GC pause count, duration, and collection types.
- GC CPU time if available.
- Heap used/committed, allocation rate, and process memory.
- Error rate and business outcomes.

This serves as the baseline for comparison against the same application with the AOT cache enabled.

## 7. Comparing G1 Between JDK 25 and JDK 26

To observe the impact of JEP 522, run the same artifact and workload on JDK 25 and JDK 26, both using G1 and both with AOT cache disabled:

~~~bash
java -XX:+UseG1GC -XX:AOTMode=off -Xms2g -Xmx2g -Xlog:gc*,safepoint:file=logs/jdk25-g1-%p.log:time,uptime,level,tags -jar app.jar
~~~

~~~bash
java -XX:+UseG1GC -XX:AOTMode=off -Xms2g -Xmx2g -Xlog:gc*,safepoint:file=logs/jdk26-g1-%p.log:time,uptime,level,tags -jar app.jar
~~~

Ensure dependencies, data, heap, CPU quota, OS, container limits, and background load are equivalent. Run multiple trials, alternating JDK 25 and JDK 26 order if possible to reduce bias from machine load or CPU thermals.

To run the exact same artifact on both JDK 25 and JDK 26, build the shared application against a Java 25 baseline (e.g., `javac --release 25`) without referencing APIs added in Java 26. If measuring `MemoryMXBean.getTotalGcCpuTime()`, collect that metric only on the JDK 26 run or via an isolated adapter/monitor; do not put calls to new methods into an artifact shared with JDK 25. If the application must use Java 26 APIs, build two artifacts from the same commit and document that difference in the report.

If the workload updates many reference fields, JDK 26 may show improved throughput thanks to JEP 522. However, differences between two JDKs can also come from other runtime changes. This is a release-over-release comparison, not sole proof attributing the entire gain to JEP 522.

JEP 522 has no toggle flag. Do not attempt to disable the second card table or alter write barriers via internal flags to synthesize a baseline. Compare the JDK releases and use a reference-heavy workload to evaluate real-world impact.

## 8. Creating an AOT Cache with the One-Step Workflow

JDK 26 supports convenient cache creation via `AOTCacheOutput`. Under default `AOTMode=auto`, specifying `AOTCacheOutput` automatically puts the JVM into training mode; when the application exits, the JVM launches a second JVM to assemble and write the cache.

~~~bash
java -XX:+UseG1GC -Xms2g -Xmx2g -XX:AOTCacheOutput=app.aot -Xlog:gc*,safepoint:file=logs/aot-training-%p.log:time,uptime,level,tags -jar app.jar
~~~

Workflow:

1. Start the application in the training environment.
2. Wait for the readiness probe to succeed.
3. Run the representative workload at the defined ratios and concurrency.
4. Wait for key initialization steps to complete.
5. Stop the application via graceful shutdown.
6. The JVM performs assembly and writes `app.aot`.

For long-running services, the cache is produced only after the training process exits. Provide a controlled shutdown mechanism for the test service after the workload finishes; do not wait for the cache file to appear while the process is still running.

### Resource Considerations for One-Step Cache Creation

The assembly JVM is a second process. Per Inside Java guidance, the assembly process has its own heap roughly matching the training JVM's heap size; therefore, the environment may require nearly double the configured Xmx in peak memory for the one-step workflow.

For example, if training is configured with `Xmx=2g`, budget additional resources for the assembly JVM and other system components. In small containers, the one-step workflow may fail due to insufficient RAM. In that case, splitting training and assembly into three phases is easier to control.

## 9. Creating a Cache in Three Phases

If you want to run training in a production-like environment while running assembly on a machine with more CPU/RAM, separate the steps.

### Phase 1: Training

~~~bash
java -XX:+UseG1GC -Xms2g -Xmx2g -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -Xlog:gc*,safepoint:file=logs/aot-record-%p.log:time,uptime,level,tags -jar app.jar
~~~

Run the representative workload as before, then perform a graceful shutdown. The JVM records observations into `app.aotconfig`.

### Phase 2: Assembly

~~~bash
java -XX:+UseG1GC -Xms2g -Xmx2g -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -Xlog:aot,class+path=info -cp app.jar
~~~

The JVM reads the configuration file and produces `app.aot`. The application is not executed during the assembly phase. This step can run on a larger machine with the same OS and CPU architecture as the deployment environment.

### Phase 3: Production

~~~bash
java -XX:+UseG1GC -Xms2g -Xmx2g -XX:AOTCache=app.aot -Xlog:aot,class+path=info -Xlog:gc*,safepoint:file=logs/g1-aot-%p.log:time,uptime,level,tags -jar app.jar
~~~

In default `auto` mode, the JVM attempts to load the cache. If compatible, AOT optimizations are used; if incompatible, the JVM continues running the application without using the cache.

Use `AOTMode=on` in staging for fail-fast verification:

~~~bash
java -XX:+UseG1GC -XX:AOTMode=on -XX:AOTCache=app.aot -Xlog:aot,class+path=info -jar app.jar
~~~

If the cache cannot be loaded, `on` mode reports an error and exits. This validates configuration in CI/staging; production should generally keep `auto` so the application still starts if a cache is missing or incompatible.

## 10. Verifying Whether the AOT Cache Is Actually Used

Do not conclude the cache is active merely because `app.aot` exists. Inspect JVM startup logs:

~~~bash
java -XX:AOTCache=app.aot -Xlog:aot,class+path=info -jar app.jar
~~~

The logs reveal whether the cache was found and used or skipped due to a mismatch. If the cache fails to load, check:

- Whether the JDK release matches.
- Whether the artifact and classpath/module path match training.
- Whether the OS and CPU architecture match.
- Whether JARs were rebuilt or had their timestamps changed.
- Whether JVM options or agents rendered the cache incompatible.
- Whether the cache file exists and is readable.

In JDK 26, AOT object caching works with G1, Parallel, Serial, and ZGC. JEP 516 lifted the previous limitation that prevented object caching from working with ZGC. Even so, the cache remains tied to a specific application, JDK release, and platform; supporting all GCs does not mean a cache can be moved freely across different JDKs or OS/CPU architectures.

## 11. Conditions for Reusing a Cache

Training, assembly, and production require consistent configurations. Before releasing a cache, verify:

- **JDK:** use the same JDK release for training and production; keep the same vendor/build in the cache-creation pipeline for reproducibility.
- **Application:** build the cache from the exact artifact and dependencies to be deployed.
- **Classpath/module path:** use an explicit JAR list; avoid directories, wildcards, or nested JARs in the training classpath.
- **Production classpath:** must be a superset of the training classpath.
- **JAR timestamps:** preserve JAR timestamps across training and production.
- **Platform:** same operating system and CPU architecture.
- **JVM options:** keep compatible options between training and production.
- **JVMTI agents:** avoid agents calling `AddToBootstrapClassLoaderSearch` or `AddToSystemClassLoaderSearch`.
- **Artifact updates:** rebuild the cache whenever creating a new build or adding/upgrading dependencies.

Do not use a JDK 25 cache on JDK 26 or vice versa. A cache is an artifact specific to the trained JDK release and application.

## 12. Reading G1 Logs to Understand What GC Is Doing

Unified logging is the standard way to collect GC logs on HotSpot.

Example:

~~~bash
java -XX:+UseG1GC -Xlog:gc*,safepoint -jar app.jar
~~~

What to observe:

- Counts of young GCs and mixed GCs.
- Pause durations and pause-time distributions.
- Heap occupancy before/after collection.
- Individual GC phase durations if deep investigation is needed.
- Whether concurrent marking finishes before the heap fills up.
- Whether evacuation failures or Full GCs occur.
- Whether safepoint times differ significantly from GC pauses.

When you need per-phase details:

~~~bash
java -XX:+UseG1GC -Xlog:gc+phases=debug -jar app.jar
~~~

This is a deep-diagnostic run. Debug logging can increase log volume and I/O overhead; do not use heavy debug settings for final latency measurements without evaluating overhead.

### Identifying Signs to Investigate

| Symptom | What to inspect |
|---|---|
| Frequent young GCs | Allocation rate, heap size, object creation rate, and object lifetimes |
| Rising pause times | Live set, number of copied objects, selected regions, and dominant GC phases |
| Full GC | Old-generation occupancy, humongous objects, allocation pressure, concurrent marking, and `System.gc()` callers |
| Evacuation failure | Whether sufficient target regions remain, promotion rate, and pinned objects |
| High GC CPU despite short pauses | Concurrent GC/refinement may be consuming heavy CPU outside pauses |
| Throughput drops as load grows | CPU contention between application and GC threads, allocation, and application locks |

Do not increase heap size or tweak dozens of G1 flags just because GCs occur. First determine whether the issue is pauses, throughput, allocation, or insufficient memory. G1 is designed to self-tune the young generation toward its pause-time goal; fixing the young generation via flags like `Xmn` can restrict that control.

## 13. Measuring GC CPU Time with MemoryMXBean

Java 26 adds `getTotalGcCpuTime()` to `java.lang.management.MemoryMXBean`. The method returns approximate cumulative CPU time spent on GC activity, in nanoseconds.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;

MemoryMXBean memory = ManagementFactory.getMemoryMXBean();

long before = memory.getTotalGcCpuTime();

// Run the workload to measure in the same process.

long after = memory.getTotalGcCpuTime();

if (before >= 0 && after >= before) {
    long gcCpuNanos = after - before;
    double gcCpuMillis = gcCpuNanos / 1_000_000.0;

    System.out.printf("GC CPU delta: %.3f ms%n", gcCpuMillis);
} else {
    System.out.println("GC CPU time is unavailable");
}
~~~

Understand the metric's limitations:

- The value is cumulative since JVM start, so take two samples and compute the delta over the measurement window.
- Returns `-1` if unsupported by the JVM or unavailable.
- This is CPU time, not wall-clock time and not total GC pause duration.
- Total CPU time may sum across multiple GC threads running in parallel.
- HotSpot includes overhead and implementation-specific activity; the value may be non-zero even before a distinct collection cycle occurs.

Use this metric alongside GC logs and process CPU time to understand resource ratios. Do not treat it as an SLA or compare directly across JVM vendors without checking implementation semantics.

## 14. Experiment Matrix to Isolate Effects

Run at least three configurations:

| Configuration | JDK | GC | AOT cache | Purpose |
|---|---|---|---|---|
| A | 25 | G1 | Off | Baseline before JEP 522 |
| B | 26 | G1 | Off | Evaluate runtime/G1 changes in JDK 26 |
| C | 26 | G1 | On | Measure startup and warmup gains from AOT cache |

Keep the compatible artifact, dataset, request mix, concurrency, CPU quota, heap, and OS identical. Because JDK 25 and 26 contain multiple runtime changes, the A/B difference is a release-level comparison. Use JEP 522 knowledge and reference-heavy workloads to interpret trends, without claiming every difference comes solely from JEP 522.

Configurations B and C both run on JDK 26, so differences in startup-to-ready and warmup primarily reflect using the AOT cache when other conditions are held constant.

For each configuration:

1. Warm up using the exact same procedure if steady state is the target.
2. Measure at least 10 independent runs; increase trial count if variance remains high.
3. Alternate run order or use dedicated test machines to reduce background-load bias.
4. Separate cold starts from warm starts if filesystem page cache has a noticeable effect.
5. Record startup-to-ready, warmup time, throughput, p50/p95/p99, GC pauses, GC CPU, heap, and RSS.
6. Check error rates and output correctness.
7. Report medians, min/max, and dispersion; never cherry-pick only the fastest run.

Do not run the load generator in the same JVM process as the measured application. If sharing a host, ensure the load generator does not starve the service of CPU or RAM.

## 15. Interpreting Results and Making Decisions

A good report explains what changed and why.

### Example Interpretations

- If B increases throughput over A on a reference-heavy workload while GC CPU or pauses dip slightly, the outcome aligns with JEP 522's goal. Still note other changes between JDK 25 and 26.
- If C reduces startup-to-ready relative to B and AOT logs confirm the cache loaded, the AOT cache is moving class loading/linking and object preparation into the prior phase.
- If startup is faster but warmup does not improve, check whether the training workload exercised hot methods and whether the JDK saved relevant method profiles.
- If the cache failed to load, check JDK, classpath, artifact, timestamps, OS/CPU, and JVM options before evaluating performance.
- If GC pauses are unchanged while throughput increases, that can still fit JEP 522 since its primary aim is reducing synchronization overhead on the application mutator path.
- If the AOT cache slows startup, check cold/warm filesystem cache, object cache format, CPU cost for streaming/materialization, and cache size.

The AOT cache primarily targets startup and warmup. Do not assume steady-state throughput will jump significantly just because the cache is enabled. G1 JEP 522 targets collector throughput; do not assume it accelerates startup.

### Conclusions You Should Not Draw

- A single faster run does not prove an improvement.
- Fewer GC pauses do not always mean lower GC CPU.
- Lower GC CPU time does not always mean lower p99 latency.
- The presence of an AOT file does not prove the JVM used the cache.
- A 5–15% throughput gain is not a JEP 522 guarantee for every workload.
- AOT cache compatibility across all GCs does not mean compatibility across different JDKs, OSes, or CPUs.

## 16. Common Practice Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Training hits only health checks | Cache lacks business classes and methods | Run a representative workload |
| Training uses a broad test suite | Cache contains many classes absent in production | Pick targeted smoke/integration scenarios |
| Using production data with side effects | Generates real transactions or messages repeatedly | Use staging/sandbox |
| Skipping graceful shutdown of training app | Assembly step never runs, so no cache is created | Shut down the process cleanly |
| One-step assembly runs out of RAM | Second JVM needs extra heap and resources | Split record/create or increase resources |
| Rebuilding JARs after training | Cache no longer matches the artifact | Regenerate cache after each build |
| Moving cache across different JDKs or OS/CPUs | JVM rejects or ignores the cache | Build cache on the exact target platform |
| Looking only at startup time | Misses warmup and GC behavior | Measure startup, warmup, steady state, and GC |
| Enabling GC debug logging for all benchmarks | Log I/O distorts measurements | Use info logging for benchmarks, debug in separate diagnostics |
| Tuning many G1 flags upfront | Unclear which change had what effect | Start from defaults, change one variable at a time |
| Using `AOTMode=on` in production | JVM exits if cache cannot load | Use `auto` in production, `on` to fail fast in staging |

## 17. Lab Completion Checklist

- [ ] Verified the application actually uses G1 across measurement runs.
- [ ] Kept artifact, data, CPU quota, heap, and workload constant.
- [ ] Separated the JDK 25/26 baseline from the AOT experiment.
- [ ] Measured startup-to-ready with the exact same readiness probe.
- [ ] Defined steady-state warmup criteria.
- [ ] Training covers class loading, hot methods, and required initialization steps.
- [ ] Side effects isolated via sandbox/staging.
- [ ] AOT cache built via one-step or three-phase workflow.
- [ ] Budgeted RAM for the assembly phase.
- [ ] AOT logs confirm the cache actually loaded.
- [ ] Cache built with the exact JDK, artifact, OS, and CPU architecture.
- [ ] GC logs include pauses, heap, and safepoint data as needed.
- [ ] GC CPU time sampled as a delta with units properly understood.
- [ ] Measured at least 10 runs or enough runs for stable distributions.
- [ ] Reported median and variance rather than cherry-picking the best run.
- [ ] Results validated in a production-like environment.

## 18. Feature Status in Java 26

| Component | First release | Status in Java 26 |
|---|---:|---|
| AOT class loading/linking – JEP 483 | JDK 24 | Stable HotSpot feature |
| AOT method profiling – JEP 515 | JDK 25 | Included in AOT cache |
| AOT object caching with any GC – JEP 516 | JDK 26 | Stable HotSpot feature, supports G1 and ZGC |
| G1 card table synchronization reduction – JEP 522 | JDK 26 | G1 implementation optimization |
| MemoryMXBean.getTotalGcCpuTime() | JDK 26 | Stable Java SE API, not preview |

`--enable-preview` is not needed for any of the features above. AOT cache and `-XX` flags are HotSpot/JDK functionality; if using another JVM vendor, verify their documentation and support.

## Conclusion

JEP 522 reduces G1 card table synchronization by decoupling application-thread writes from refinement-thread scanning, improving throughput for some reference-heavy workloads. JEP 516 extends AOT object caching to all GCs, building on JEP 483 and JEP 515's class loading/linking and method profiling from earlier JDKs. To evaluate properly, measure G1 without AOT on JDK 25 and 26, then compare JDK 26 without AOT against JDK 26 with an AOT cache. Training must represent production, the cache must match the application and platform, and results should cover startup-to-ready, warmup, throughput, latency, GC pauses, and GC CPU time. Deploy only once cache loading is verified and gains repeat reliably in a production-like environment.

## References

- [JEP 522: G1 GC: Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522)
- [JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483)
- [JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515)
- [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516)
- [Oracle JDK 26 – The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Oracle JDK 26 – G1 Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html)
- [Oracle JDK 26 – G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html)
- [Java SE 26 API – MemoryMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Inside Java – Performance Improvements in JDK 26](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
- [Inside Java – Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/)
- [Inside Java – Java 26 for DevOps](https://inside.java/2026/03/02/jdk-26-rn-ops/)
