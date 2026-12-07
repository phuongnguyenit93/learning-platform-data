# A/B Comparison When Enabling vs. Disabling Instrumentation

OpenTelemetry instrumentation enables Java/Spring Boot applications to emit contextualized traces, metrics, and logs, yet every measurement activity carries a cost. Instrumentation can add work to the request path, create spans and metric points, allocate objects, update context, write logs, serialize payloads, and transmit data over the network. The Collector and backend continue consuming CPU, memory, network, storage, and ingest budget.

To determine actual costs, measure the same workload in two states: instrumentation off and instrumentation on. Comparisons must hold application version, data, JVM, resources, load, and environment constant. Changing multiple variables at once makes it hard to tell whether differences come from instrumentation or the test harness.

This article belongs to module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, focusing on measuring instrumentation overhead in Java/Spring Boot applications and resulting costs across the entire telemetry path.

## 1. Measurement Goals

A useful benchmark should answer:

- How much does instrumentation increase request latency?
- How does throughput change under identical resource allocations?
- How do CPU, heap, allocation rate, and garbage collection change?
- How much do thread counts, network traffic, and payload sizes grow?
- What extra CPU, memory, and queue capacity does the Collector require?
- How much extra telemetry does the backend receive, and how do ingest/retention costs change?
- How do sampling, batching, and instrumentation filtering alter costs?
- Does overhead remain acceptable under normal load, bursts, and peak traffic?

Do not measure CPU alone. A configuration may raise CPU only slightly while driving up p99 latency noticeably, generating heavy allocations, or inflating storage costs.

## 2. Separating Three Cost Layers

The telemetry path has multiple layers. Distinguish in-application overhead from Collector and backend costs.

~~~mermaid
flowchart LR
    A["Spring Boot request"] --> B["Instrumentation + SDK"]
    B --> C["OTLP export"]
    C --> D["Collector"]
    D --> E["Backend ingest"]
    E --> F["Index / storage / retention"]
~~~

| Layer | Resource-consuming components | Metrics to measure |
|---|---|---|
| Application/JVM | Agent, instrumentation hooks, SDK, span processors, metric readers, log bridge | Latency, throughput, CPU, heap, allocation, GC, threads |
| Transport/Collector | Serialization, network, receivers, processors, exporters, queues, retries | Bytes, CPU, memory, queues, export latency, dropped data |
| Backend | Ingest, indexing, querying, replication, retention | Ingest rate, cardinality, storage growth, query cost, retention cost |

Looking only at Spring Boot CPU can miss costs shifted to the Collector. Looking only at backend ingest can miss request latency regressions occurring right inside the JVM.

Report both per-layer costs and total cost for the deployed topology.

## 3. Designing an A/B Comparison

Create two configurations sharing the same code and workload:

- **A — Baseline:** instrumentation is not initialized or not active.
- **B — Instrumented:** instrumentation is enabled and telemetry is exported under the target configuration.

~~~mermaid
flowchart TD
    W["Identical workload and data"] --> A["Run A: instrumentation OFF"]
    W --> B["Run B: instrumentation ON"]
    A --> MA["Measure latency / throughput / resources"]
    B --> MB["Measure latency / throughput / resources"]
    MA --> C["Compare differences"]
    MB --> C
~~~

If using the OpenTelemetry Java Agent, establish the baseline by running the exact same application artifact without attaching the agent; in branch B, attach the target agent version and configure the target exporter. If configuring the SDK manually, provide a configuration switch to enable/disable provider initialization and instrumentation without altering business logic.

Keep identical:

- Application build and dependencies.
- JVM version, flags, heap size, and garbage collector.
- Container base image and CPU/memory requests/limits.
- Replica count and request distribution.
- Databases, caches, downstream services, and test datasets.
- Load generator, concurrency, request mix, and run duration.
- Network path and backend, unless isolating a specific layer's impact.

Do not compare two different builds and attribute the entire difference to instrumentation.

## 4. Separating Instrumentation Cost from Export Cost

Instrumentation and exporting are related yet distinct overhead sources.

Additional modes can help isolate causes:

| Mode | Instrumentation | Export | Purpose |
|---|---|---|---|
| A | Off | None | Baseline |
| B | On | Send to Collector | Expected end-to-end cost |
| C | On | No-op exporter or export disabled as supported by SDK | Estimate in-process context/span creation and hook cost |
| D | On | Send with different sampling/batching | Evaluate configuration trade-offs |

Mode C is only a supplementary measurement. A no-op exporter does not fully represent production because serialization, queues, networking, and backpressure behave differently. Use it to isolate part of the in-JVM cost, not as a replacement for mode B.

Do not simulate no-op export by pointing to a bad endpoint or making the Collector unreachable. That triggers retries, timeouts, and queue pressure, skewing measurements.

## 5. Preparing a Representative Workload

The workload must exercise the code paths instrumentation observes:

- Simple HTTP requests and multi-step requests.
- Database queries and connection pools.
- HTTP client calls to downstream services.
- Cache hits and cache misses.
- Async tasks or message processing.
- Error paths and exception logging.
- Requests with small payloads and large payloads.
- High-frequency endpoints and low-frequency endpoints.

Benchmarking only an empty endpoint does not represent a service with database queries, network calls, and serialization.

Keep request proportions across groups steady across all runs. If the instrumented run encounters more error requests or larger payloads, the delta no longer reflects instrumentation overhead alone.

## 6. Warm-Up, JIT, and Measurement Duration

Java performs class loading, JIT compilation, tiered compilation, connection pool initialization, and cache warm-up. Measuring right after process startup yields unstable results.

A benchmark run should include stages:

1. Start the service and wait for health checks to stabilize.
2. Warm up with the representative workload so JIT and connection pools stabilize.
3. Run the steady-state measurement window.
4. Run a separate burst or peak phase.
5. Stop load, wait for exporters to flush, and collect final metrics.
6. Repeat multiple times to check variance.

Warm-up and measurement durations depend on the application. Do not apply one fixed duration to every service; confirm steady state via CPU, throughput, latency, and compilation activity.

Alternate or randomize the order of A and B runs across repetitions to reduce bias from machine thermal shifts, backend caches, cluster load timing, and environmental drift.

## 7. Measuring Latency and Throughput

Measure latency from the client or load generator side to capture actual user wait time. Track:

- p50: median latency.
- p90/p95: latency across the bulk of requests.
- p99: tail latency.
- Maximum latency: highest observed value, as an auxiliary signal.
- Error rate and timeouts.
- Throughput: completed requests per second.

Do not compare average latency alone. Instrumentation can affect tail latency disproportionately due to allocations, lock contention, export queues, or CPU contention.

Run the load generator outside the measured service if measuring server overhead. Sharing CPU or network between the load generator and application skews results.

## 8. Measuring CPU per Request

Record CPU utilization alongside throughput. Higher CPU may simply mean the system processed more requests; for a fair comparison, measure CPU time per completed request.

One way to compute it:

~~~text
CPU seconds per request =
    total process CPU seconds / completed requests
~~~

Example:

| State | CPU time in 60 seconds | Completed requests | CPU seconds/request |
|---|---:|---:|---:|
| OFF | 24 CPU-seconds | 12,000 | 0.0020 |
| ON | 27 CPU-seconds | 12,000 | 0.00225 |

In this example, with the same number of requests processed, CPU time/request rises from 0.0020 to 0.00225 seconds—a relative increase of 12.5%.

Measure process/container CPU, not just total node CPU. When running multiple replicas, record both total CPU and per-replica CPU.

## 9. Measuring Memory, Allocation, and Garbage Collection

Instrumentation can allocate extra objects for spans, attributes, events, context, metric aggregations, and log correlation. These objects raise allocation rates and can alter GC behavior.

Monitor:

- Heap used after GC.
- Heap committed and maximum heap.
- Non-heap memory.
- Process RSS/container memory.
- Allocation bytes per second.
- Object allocation rate if supported by the profiler.
- GC count, pause times, and total GC time.
- Promotion rates and old-generation occupancy.
- OOMs or container memory pressure.

Point-in-time heap used is insufficient to determine memory overhead. Two setups can show similar post-GC heap while the instrumented setup allocates much faster and triggers more frequent GCs.

Use Java Flight Recorder (JFR), GC logs, or suitable profilers to locate allocations and hotspots. Do not run a heavy-overhead profiler across a production-like benchmark without accounting for the profiler's own impact.

## 10. Measuring Threads and Contention

The agent, SDK, and exporters can spawn their own workers or schedulers. Instrumentation can also introduce callbacks and synchronization.

Monitor:

- Thread counts by name and group.
- Thread states and blocked time.
- Lock contention.
- Context switches.
- Executor queue depth.
- Rejected tasks.
- Deadlocks or thread leaks.

If instrumentation adds threads without workload growth, identify whether they serve batch export, metric collection, or logging. Do not judge from total thread count alone; check which threads consume CPU or block.

## 11. Measuring Network and Telemetry Size

When instrumentation is active, the application sends OTLP periodically or in batches. Network overhead depends on span, metric point, and log record counts, attributes, events, compression, and batch size.

Monitor:

- Application bytes sent/received.
- Bytes between the agent and gateway.
- Bytes from the gateway to the backend.
- Export request/batch counts.
- Average and p95 payload sizes.
- TLS handshakes and connection reuse.
- Retries, timeouts, and retransmissions.
- Queue occupancy and dropped telemetry.

A trace with many attributes or long exception stack traces can be far larger than a minimal span. Measure actual payloads instead of counting spans alone.

## 12. Measuring Overhead per Signal Type

Traces, metrics, and logs take different processing paths. Enabling all three simultaneously can mask which signal drives overhead.

Design separate runs:

| Run | Traces | Metrics | Logs | Goal |
|---|---|---|---|---|
| A | OFF | OFF | OFF | Baseline |
| B | ON | OFF | OFF | Tracing cost |
| C | OFF | ON | OFF | Metrics cost |
| D | OFF | OFF | ON | Log instrumentation cost |
| E | ON | ON | ON | Combined cost |

Then run the realistic configuration with production-like sampling, batching, and filtering.

Combined overhead across all three signals may not equal the sum of individual runs. They can share threads, context, network connections, or resources; running together can cause contention and allocations to interact.

## 13. Automatic Instrumentation vs. Custom Instrumentation

The Java Agent can automatically instrument HTTP servers/clients, JDBC, messaging, frameworks, and logging. Custom instrumentation adds spans and attributes for business logic.

To measure accurately:

- Toggle instrumentation groups individually if supported by the agent.
- Compare automatic instrumentation against custom spans separately.
- Check for duplicate instrumentation on the same library.
- Count spans per request.
- Count events and attributes per span.
- Measure the proportion of spans with no diagnostic value.
- Check whether instrumentation generates spans for health checks, static assets, or unmonitored endpoints.

Do not delete instrumentation just because it emits many spans; first identify which spans aid diagnosis. Then exclude noisy endpoints or tune granularity appropriately.

## 14. How Does Sampling Affect Measurement Results?

Sampling cuts recorded/exported trace volume, yet does not remove all instrumentation costs.

- Head sampling at the SDK decides whether to record spans as soon as they are created. Unsampled traces still incur some sampler evaluation and context propagation overhead.
- Tail sampling at the Collector must receive spans to evaluate traces; it shrinks data forwarded to the backend while still consuming network, memory, and CPU at the Collector.
- Parent-based sampling keeps sampling decisions consistent along parent context across services.

Measure sampling rates separately—for example 100%, 25%, 10%, and the target production configuration. Do not compare an OFF baseline against an ON configuration with very low sampling and conclude full instrumentation is practically free.

When lowering sampling, verify rare-error investigation capability, trace completeness, and policies retaining error or high-latency traces. Sampling trades cost for observational coverage.

## 15. Cardinality Increases Metrics Costs

Metric costs depend on series counts and data point frequency. A metric with labels carrying highly variable values can generate massive series counts.

Examples of risky labels:

- request ID.
- user ID.
- order ID.
- session ID.
- Full URL with query strings.
- SQL statements containing dynamic values.

Use route templates, methods, status classes, and bounded dimensions. Never put trace ID or span ID in metric labels; use exemplars or trace links where supported by the backend.

Monitor active series, cardinality per metric, samples per second, and ingest bytes. When enabling metric instrumentation, inspect labels generated by auto-instrumentation before broad production rollout.

## 16. Measuring Collector Costs Separately

To separate application costs from Collector costs, measure resource usage of each Collector instance or deployment:

- CPU and memory.
- Received, accepted, refused, and dropped telemetry.
- Queue size and queue utilization.
- Exporter send latency and failures.
- Consumer/worker counts.
- Batch size and processor latency.
- Persistent queue disk I/O if enabled.
- Network bytes to the backend.

A helpful test holds application load steady while comparing the Collector under different instrumentation/sampling levels. If Collector CPU spikes when traces are enabled while application CPU rises only slightly, the bottleneck may sit in processors, batching, exporters, or downstream networking.

Do not sum application and Collector CPU if they share a node without separating resource allocations. Report both per-container and topology totals.

## 17. Measuring Backend Ingest and Retention Costs

Backends may bill by ingested GB, series count, span count, log count, indexing, queries, or retention period. Convert telemetry volume into the cost units your platform uses.

Daily bytes estimate:

~~~text
Daily telemetry bytes =
    average bytes per second x 86,400
~~~

Storage retention estimate:

~~~text
Retention bytes =
    daily ingested bytes x retention days
~~~

This is a rough pre-compression, pre-indexing, pre-replication, pre-metadata, and pre-storage-overhead estimate. Use actual backend billing/usage metrics to calculate final costs.

Illustrative example:

| Configuration | Average ingest | Ingest/day |
|---|---:|---:|
| Minimal baseline telemetry | 0.5 MB/s | 43.2 GB |
| Full instrumentation | 2 MB/s | 172.8 GB |
| Instrumentation + payload filtering | 1.2 MB/s | 103.68 GB |

Figures are strictly illustrative of the conversion. Actual payloads depend on workload, sampling, attributes, log volume, and compression.

## 18. Overhead Formulas

For metrics where higher values are worse, such as latency, CPU/request, or memory:

~~~text
Overhead (%) =
    (value_on - value_off) / value_off x 100
~~~

For throughput, lower throughput is an adverse impact:

~~~text
Throughput degradation (%) =
    (throughput_off - throughput_on) / throughput_off x 100
~~~

p95 latency example:

| State | p95 latency |
|---|---:|
| OFF | 80 ms |
| ON | 84 ms |

Latency overhead is 5%.

Throughput example:

| State | Requests/second |
|---|---:|
| OFF | 2,000 |
| ON | 1,940 |

Throughput degradation is 3%.

If the baseline is 0 or very small, percentages may be meaningless. In such cases report absolute differences with explicit units.

## 19. Using Statistics Instead of Single Runs

A single run can be skewed by GC, noisy neighbors, caches, autoscaling, or backend maintenance. Repeat A/B runs and report:

- Median across runs.
- Range or percentiles across runs.
- Standard deviation or confidence intervals when statistically appropriate.
- Number of repetitions and duration per run.
- Excluded runs and exclusion reasons.

For request latency, retain histograms or raw distributions if possible. Do not average p99 values across multiple runs and treat that as an aggregate p99; use proper distribution data.

If differences are smaller than run-to-run noise, state that evidence is insufficient to establish stable overhead.

## 20. Example A/B Results Table

The table below shows hypothetical figures illustrating reporting format, not a benchmark of a specific application.

| Metric | OFF | ON | Difference |
|---|---:|---:|---:|
| Throughput | 2,000 req/s | 1,940 req/s | -3.0% |
| p50 latency | 22 ms | 23 ms | +4.5% |
| p95 latency | 80 ms | 84 ms | +5.0% |
| p99 latency | 140 ms | 151 ms | +7.9% |
| CPU/request | 2.0 ms | 2.25 ms | +12.5% |
| Heap after GC | 420 MB | 448 MB | +6.7% |
| Allocation rate | 180 MB/s | 215 MB/s | +19.4% |
| Outbound telemetry | 0 | 1.4 MB/s | +1.4 MB/s |

From this hypothetical table, p99 rises more than p50 and allocation rate rises more noticeably than post-GC heap. That suggests inspecting JFR/GC and tail latency rather than merely raising heap limits.

## 21. Optimizing Based on Measured Evidence

Once baseline and instrumented measurements exist, optimize by cost source:

- Trim unnecessary or duplicate instrumentation.
- Exclude health checks and noisy endpoints where appropriate.
- Trim span events/attributes lacking diagnostic value.
- Use route templates instead of dynamic URLs.
- Bound metric cardinality.
- Pick sampling aligned with investigation needs.
- Use batch exporters to cut send frequency.
- Tune queues and timeouts to actual throughput.
- Redact or filter unneeded log payloads.
- Split pipelines by signal if the backend has differing retention/cost tiers.

Re-measure after every change. Do not adjust sampling, batch size, or queues just to improve one metric without checking trace completeness, latency, memory, and data loss.

## 22. Mistakes That Invalidate Measurements

| Mistake | Why it is invalid | Fix |
|---|---|---|
| Single run only | Environmental noise can swamp overhead | Repeat and alternate A/B |
| Skipping JVM warm-up | JIT and class loading destabilize results | Warm up before recording metrics |
| A and B use different builds | Fails to isolate instrumentation variable | Use identical artifacts and external config |
| Load generator on same node | CPU/network contention distorts numbers | Isolate load generator |
| Measuring CPU only | Misses latency, memory, GC, and network | Measure across multiple metric groups |
| Comparing OFF with low-sampled ON | Does not represent full telemetry setup | Document sampling and test multiple ratios |
| Sharing Collector/backend with other traffic | Cannot isolate test costs | Use isolated environment or tag traffic |
| Measuring application only | Misses Collector/backend costs | Measure the whole pipeline |
| Heavy profiler on only one branch | Profiler creates asymmetrical overhead | Use identical profilers or measure separately |
| Using average latency | Hides tail latency | Compare p50/p95/p99 and histograms |

## 23. Recommended Benchmark Process

1. Define target endpoints, request mix, concurrency, and throughput.
2. Document application build, JVM flags, container limits, and topology.
3. Define OFF baseline and production-like ON configuration.
4. Prepare an independent load generator and fixed dataset.
5. Warm up each configuration until steady state.
6. Run A/B multiple times in alternating order.
7. Record latency histograms, throughput, and error rates.
8. Record CPU/request, memory, allocation, and GC.
9. Record network bytes, telemetry volume, and queues/drops.
10. Measure Collector resources and backend ingest separately.
11. Calculate overhead and throughput degradation.
12. Repeat across different sampling/batching/instrumentation groups.
13. Document trade-offs and select the configuration meeting SLOs within budget.

Do not change multiple parameters in the same run. When optimizing, adjust one deliberate variable group at a time to isolate effects.

## 24. Benchmark Report Template

A report can follow this structure:

| Field | What to record |
|---|---|
| Service/build | Service name and commit/build |
| Runtime | JDK, JVM flags, heap, GC |
| Instrumentation | Java Agent/SDK version and enabled instrumentation groups |
| Export | Protocol, endpoint, batching, timeout |
| Sampling | Head/tail policy and ratio |
| Workload | Request mix, concurrency, duration |
| Environment | CPU/memory limits, replicas, database/backend |
| Latency | p50/p95/p99 and error rate |
| Throughput | Requests/s |
| JVM cost | CPU/request, heap, allocation, GC |
| Collector cost | CPU, memory, queues, export failures |
| Backend cost | Bytes/day, series, retention |
| Conclusion | Overhead, SLO impact, and decision |

Save configurations, run commands, and output data so benchmarks can be reproduced after upgrading the Java Agent, SDK, or Collector.

## 25. Checklist Before Accepting Instrumentation

- [ ] OFF baseline and ON use the exact same application artifact.
- [ ] JVM, container resources, and workload are held constant.
- [ ] Load generator does not compete with the service for resources.
- [ ] Warm-up and multiple repetitions are performed.
- [ ] p50, p95, p99, throughput, and error rate are measured.
- [ ] CPU/request, heap, allocation, and GC are measured.
- [ ] Threads, network, and telemetry payloads are measured.
- [ ] Traces, metrics, and logs are isolated to identify overhead sources.
- [ ] Sampling and batching match production or are explicitly documented.
- [ ] Collector and backend costs are measured.
- [ ] Cardinality and retention are evaluated.
- [ ] Formulas and numbers for overhead calculations are included.
- [ ] Differences are evaluated against SLOs and budgets.
- [ ] Results are reproducible with sufficient runs.
- [ ] Measurement limitations and noise are documented.

## 26. Conclusion

Comparing instrumentation enabled vs. disabled requires a fair baseline, representative workload, and stable environment. Metrics to review include latency distributions, throughput, CPU/request, memory, allocation, GC, network, and telemetry volume. Costs must be separated into JVM overhead, Collector processing/export, and backend ingest/retention.

Instrumentation has no universal fixed overhead across all applications. Span counts, attributes, log volume, sampling, batching, cardinality, exporters, and topology all shape results. Benchmark across multiple load levels, repeat A/B runs, measure both p99 and resource costs, and tune instrumentation based on empirical evidence. A configuration is acceptable when telemetry provides sufficient diagnostic utility while still meeting SLOs and operational budgets.
