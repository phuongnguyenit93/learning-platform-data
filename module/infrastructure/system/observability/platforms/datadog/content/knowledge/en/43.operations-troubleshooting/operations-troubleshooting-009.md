# Measuring overhead of the Agent, SDK, profiler, and pipelines

Overhead is the extra resource consumption or added time incurred when enabling an observability component under defined conditions. With Datadog, impact can occur inside the application via the SDK and profiler, outside the application via the Agent or Worker, and along transit via buffering, encryption, compression, retries, or data processing.

There is no single overhead percentage that holds true across every system. The exact same configuration may barely affect low traffic yet spike p99 latency once CPU approaches saturation. A lower CPU chart can also appear simply because the pipeline started dropping data.

The goal of measurement is to answer: which configuration meets observability needs, how many resources does it consume at what load, and how does it affect service quality? This lesson covers designing controls, measuring each layer, and checking data quality alongside performance results.

## 1. Define overhead by scope

Before measuring, pick a concrete question:

- How does enabling the tracing SDK change application CPU and latency?
- How much incremental cost does adding the profiler on top of existing tracing add?
- What resources does the Agent need for the current checks, logs, and DogStatsD setup?
- How does a new processor change pipeline throughput and latency?
- How much additional CPU, memory, and network does the whole observability stack consume for the same business load?

These questions have different baselines. The delta from enabling the profiler on an already traced application is the incremental cost of that profiler configuration. It does not equal the combined cost of tracing plus profiling.

Distinguish two perspectives:

| Perspective | Measurement target | Example |
| --- | --- | --- |
| Local | One process, container, or component | Application CPU after enabling SDK |
| System-wide | Application plus related observability components | Application, Agent, and Worker CPU in the same window |

Do not sum the memory of the JVM, the container running the JVM, and the node as three independent charges. They may be nested layers. CPU and memory require clear accounting boundaries to avoid double counting.

## 2. Map components and resource locations

Example architecture:

```text
Application + tracing SDK + profiler
  ├─ traces/profiles → Agent → Datadog
  ├─ custom metrics → DogStatsD → Agent or ADP → Datadog
  └─ logs → Agent/collector → pipeline Worker → destination

Agent checks → infrastructure/application endpoints → metrics
```

This diagram is illustrative; not every system includes every component.

Record for each component:

- Running process/container and host.
- Effective CPU/memory requests, limits, or quotas.
- Agent, SDK, profiler, Worker, and runtime versions.
- Signals processed, collection cadence, and source counts.
- Buffers, disk persistence, retries, and destinations.
- Telemetry source used to measure it.

Agent Data Plane handles DogStatsD in place of the main Agent when enabled, while checks remain in the main Agent. DogStatsD resource usage can shift to the ADP process/container, so monitor the full group of related components. [Agent Data Plane](https://docs.datadoghq.com/agent/configuration/agent-data-plane/)

Looking only at the main Agent before and after an architectural change may make usage look smaller simply because work moved to another process.

## 3. Select quantities to observe

| Group | Quantities | Question |
| --- | --- | --- |
| Service | Achieved throughput, errors, timeouts, p50/p95/p99 | Are end users affected? |
| CPU | CPU time, average cores, throttling | Is there extra work or CPU clamping? |
| Memory | RSS/working set, heap, native memory, peak | How much more is used; is there unbounded growth? |
| Runtime | Allocations, GC, threads, locks | Where does the impact sit? |
| Network/I/O | Bytes sent/received, packets, disk writes | Did transfer or buffering cost rise? |
| Pipeline | Accepted/sent, queue, retries, drops, lag | Is everything processed completely and on time? |
| Quality | Coverage, context, required fields/tags | Can operational questions still be answered? |

Write units and aggregation methods next to every figure. "20% CPU" lacks a denominator; "500 MB memory" does not clarify heap, RSS, working set, or limit.

For latency, keep both distributions and request counts per run. Never average per-instance p99 values and call it system-wide p99. Without raw distributions/histograms to aggregate properly, report p99 per instance or per run.

## 4. Normalize CPU by cores and work completed

From cumulative process CPU time:

```text
CPU_seconds = CPU_time_end - CPU_time_start
Elapsed_seconds = wall-clock elapsed time
Average_cores = CPU_seconds / Elapsed_seconds
Percent_of_one_core = 100 × Average_cores
Percent_of_allocated_CPU = 100 × Average_cores / Allocated_cores
```

Example where a process consumes 30 CPU-seconds over 10 wall-clock seconds:

```text
Average_cores = 30 / 10 = 3 cores
Percent_of_one_core = 300%
If quota is 4 cores: 75% of quota
```

Do not treat process CPU over 100% as a bug if the tool normalizes to one core. Nor divide by all logical node CPUs when the container actually holds a smaller quota.

To compare per unit of work:

```text
CPU_ms_per_request =
  CPU_seconds × 1,000 / completed_requests
```

Record failed requests and admitted work alongside results. A configuration that rejects many requests early can distort CPU per successful request. For batch jobs, pick an appropriate business unit such as CPU-ms per completed job and report attempted jobs as well.

If a process restarts inside the window, counters can reset or PIDs can be reused. Split the window or use lifecycle-aware metric sources; never report a negative delta as CPU savings.

## 5. Distinguish memory types

| Quantity | Meaning during measurement |
| --- | --- |
| Heap used | Runtime-managed objects under a specific metric definition |
| Allocation rate | Speed of object creation; not live memory retained |
| RSS/working set | Resident memory pages per OS semantics |
| Native/off-heap | Off-heap memory requiring dedicated inspection tools |
| Container memory | Cgroup/container scope per metric source |
| Limit | Configured ceiling, not active usage |

Profilers, SDKs, queues, compression, and runtimes impact different regions. Stable heap with rising RSS does not prove a memory leak on its own; inspect native allocations, caches, buffers, threads, and lifecycle.

Measure across three phases:

1. Startup and instrumentation loading.
2. Steady state after warm-up.
3. Sustained runtime and post-burst recovery.

A step increase that plateaus differs from monotonic growth that never recovers across load cycles. Compare at matched warm-up and GC states; never compare a fresh post-restart snapshot against a process running for hours.

Do not force GC on only one branch and call it a fair comparison. If a special diagnostic measurement is needed, mark clearly how it differs from normal operation.

## 6. Build a repeatable baseline

A baseline must hold constant:

- Application build, runtime, business config, and input data.
- Machine type, CPU/memory quotas, and topology.
- Dependencies, caches, and stateful data affecting execution.
- Load generator, rate, concurrency, and request mix.
- Measurement tooling outside the variable under test.
- Warm-up duration and measurement window.

In a lab, an "SDK disabled" baseline can still run the Agent for shared measurements, provided that config is explicitly documented. Do not label it a zero-observability baseline.

When measuring Agent impact on a node, use an independent observation source and matching app/load. If you shut off the component collecting metrics and then look at metrics disappearing, you have no basis to claim resource usage dropped.

In production, test only within organization-approved scope with canary controls, stop conditions, and rollback capability. Never turn off observability across the board just to create a measurement baseline.

## 7. Design variants matching the question

Example feasible matrix in a lab environment:

| Variant | Tracing SDK | Profiler | Purpose |
| --- | --- | --- | --- |
| A | Disabled | Disabled | Application baseline for the test |
| B | Enabled target config | Disabled | Measure incremental tracing impact |
| C | Same as B | Enabled target profiles | Measure incremental profiler impact atop B |
| D | Same as C | Same as C | Test one pipeline change |

Keep other components such as the Agent and shared measurement tools consistent by design; note that the Agent receives additional telemetry in B/C. Resource deltas outside the application are also results to report.

Not every profiler operates independently of the SDK, nor is every combination supported. Use only valid combinations for your actual runtime.

`B - A` measures the difference between those two defined configurations. `C - B` measures the incremental cost of enabling the profiler under condition B. `C - A` is the total difference of C over baseline, not an arbitrary sum of percentages.

For pipelines, use identical input datasets and equivalent destination behavior. Changing processors alongside payload shapes, sampling, and destinations prevents isolating processor impact.

## 8. Reduce ordering and environmental bias

Running A once and B once can confuse instrumentation overhead with JIT compilation, caching, autoscaling, or noisy neighbors.

An illustrative schedule:

```text
Warm-up A → measure A
Warm-up B → measure B
Warm-up B → measure B
Warm-up A → measure A
```

You can alternate or randomize order across sufficient iterations. The essential rule is consistent procedure and visibility into natural run-to-run variance.

Separate startup results from steady state. Log deploys, major GC pauses, scaling events, slow dependencies, or saturated load generators. Never discard outlier points silently without stating why.

If run-to-run variance exceeds the delta you are trying to measure, report the result as inconclusive and improve the test design. Do not claim 0% overhead simply because smoothed charts hide differences.

Repeat enough times for the question and noise floor; do not extend indefinitely once sound evidence is established. Version upgrades or major config shifts justify re-measuring.

## 9. Measure at equivalent load and at capacity limits

Two tests answer two distinct questions:

| Test | What is held fixed? | What it reveals |
| --- | --- | --- |
| Fixed realistic offered load | Rate and workload mix | Resource cost and latency at operating load |
| Sustainable ceiling test | Latency/error criteria and stability duration | Remaining capacity headroom |

At identical offered load, report achieved throughput, errors, timeouts, and queue depth. If variant B simply completes fewer requests, do not interpret lower CPU as lighter overhead.

The load generator must have sufficient capacity to drive and measure load. Under closed-loop load models that wait for the prior request to finish, a slower system reduces its own offered rate. Know your load model before interpreting numbers.

Step load upward in a test environment, wait for steady state, and find where queues or latency diverge unsustainably. Near saturation, small CPU increases can trigger sharp tail-latency spikes. Do not extrapolate percentages measured at low load linearly to peak saturation.

Record maximum sustainable throughput only when both service quality criteria and required observability completeness still pass.

## 10. Gather evidence from the Agent

Agent status reports check instances, sample counts, execution times, and send indicators; it helps pinpoint which component generates work. It is not a substitute for OS/container CPU and memory measurements. [Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/)

Datadog lists high metric/check instance counts, heavy logs or DogStatsD throughput, process monitoring, and runtime complexity as potential drivers of high Agent CPU/memory usage. Collection scope and check intervals are key levers when tuning. [High CPU or Memory Consumption](https://docs.datadoghq.com/agent/troubleshooting/high_memory_usage/)

An Agent measurement sheet should include:

```text
Version and enabled features
Agent processes/containers and companion components
Check instance counts, cadence, and execution durations
Metric samples/sec and active contexts processed
Log events/sec, bytes/sec, and event sizes
DogStatsD packets/sec, parse errors, and drops
CPU cores, memory, network/I/O
Forwarder queues, retries, errors, and output freshness
```

One node's Agent using more resources than another may simply reflect heavier workloads or higher log rates. Normalize by input load before comparing.

If one check is suspected of driving usage, narrow that exact check/instance in a control setup. Raising intervals reduces work at the cost of lower resolution and slower detection of spikes. Record this tradeoff in your results.

## 11. Measure the SDK inside the application

Hold application code and request mix constant while measuring:

- Process CPU and CPU per unit of work.
- Client-facing latency alongside errors and timeouts.
- Allocation/GC, threads, and native memory where relevant to runtime.
- Spans/metrics/events generated per request.
- Attributes/tags, payload sizes, and export cadence.
- Writer, buffer, or drop errors.

Do not assume cutting ingestion rate proportionally cuts every span-creation cost. Instrumentation hooks, context propagation, and partial processing may still run before data gets dropped. Measure the work that actually still executes.

Datadog provides multiple SDK/Agent ingestion mechanisms along with `ingestion_reason` to analyze why data was sent. Verify which mechanism is actually active when comparing sampling configs. [Ingestion Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/)

If enabling the SDK raises CPU, inspect key hotspots: span creation, serialization, tag enrichment, stack capture, custom instrumentation, or export. Flame graphs suggest CPU hotspots, yet resource and latency deltas across runs still require control measurements.

Avoid silently enabling debug logs on one branch without recording it. Writing debug logs can become a significant share of the measured delta.

## 12. Measure the profiler as a distinct configuration

"Profiler enabled" is underspecified. Record runtime, version, engine, enabled profile types, sampling frequencies/settings, and collection/upload intervals.

Different profile types measure different things: CPU time differs from wall time, and allocations differ from live heap memory. Available profile types depend on language and version. [Profile Types](https://docs.datadoghq.com/profiler/profile_types/)

For Java, engines vary by OS and runtime; troubleshooting docs guide checking CPU, memory, or latency spikes alongside environment details when investigating overhead. [Troubleshooting the Java Profiler](https://docs.datadoghq.com/profiler/profiler_troubleshooting/java/)

Measurement workflow:

1. Verify the profiler is actually active in the enabled variant.
2. Record exact collected profile types, not merely config flag names.
3. Run across enough collection and upload cycles.
4. Compare process CPU, memory, GC, and latency.
5. Check whether periodic spikes align with collection/upload cycles.
6. Test a narrower profile type or config if targeting a specific hypothesis.
7. Confirm diagnostic fidelity remains adequate for needs.

Do not use the share of profiler frames inside the profile itself as sole proof of total overhead. Profilers have coverage bounds and sampling rules; native/kernel or external component work may sit outside that view.

Do not attach an extra heavy profiler and attribute the combined delta to the profiler under evaluation. Any extra diagnostic tool is a separate variant that must be logged distinctly.

## 13. Measure pipelines by throughput and complexity

For logs or telemetry pipelines, characterize workload beyond events/second:

| Characteristic | Why it affects measurement |
| --- | --- |
| Bytes/event and size distribution | Parsing, compression, network, and buffers change |
| Format, nesting depth, and field count | Processing cost per event varies |
| Patterns/regex and processor branches | Expensive code paths may trigger selectively |
| Cardinality and state | Dedupe/aggregate/enrichment hold varying state |
| Destination count | Multiplies delivery and retry work |
| Destination speed/latency | Drives queue growth and backpressure |
| Disk buffers | Adds disk I/O and full-buffer behavior |

Observability Pipelines Health/Workers views show resources, traffic, errors, and discarded events per component. Use them to correlate Worker resources with live data flows. [Monitoring Pipelines](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/monitoring_pipelines/)

Processor tests should use representative datasets: small/large events, normal/error samples, and targeted branches. Small flat JSON samples rarely represent heavy payloads or complex regex parsing.

If a processor intentionally drops data, report input, output, and discarded counts. That configuration may be a smart optimization, yet you are no longer comparing two pipelines doing identical output work.

## 14. Read pipeline metrics using exact metadata

Observability Pipelines metrics help measure Workers:

| Illustrative metric | Purpose |
| --- | --- |
| `pipelines.cpu_usage_seconds_total` | CPU time to compute cores over matching rate |
| `pipelines.cpu_max_cores` | Allocated CPU limit |
| `pipelines.resident_memory_used_bytes` | Worker RSS |
| `pipelines.component_discarded_events_total` | Categorize discards via intentional tags |

Worker CPU spans sources, destinations, and background tasks, so do not expect processor-attributed CPU to sum to total Worker CPU. Verify metric type/unit and version support before querying. [Pipelines Usage Metrics](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/pipeline_usage_metrics/)

Do not assume from a `_total` suffix that every metric in Datadog still needs a manual derivative. Intake paths and types may already transform representation. Cross-check against a short window with known CPU or event volume.

Inspect input/output, errors, queues, lag, and recovery time together. Low Worker CPU paired with a steadily growing queue may indicate waiting on a slow destination or another bottleneck.

## 15. For OpenTelemetry Collector, measure transport health too

The Collector exposes internal telemetry for CPU/memory, accepted/refused items, processor input/output, exporter sent/failed items, and queues. Metric names vary across versions and exporters, so check your running binary's telemetry endpoint against its version docs. [Collector Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)

Separate pipeline states:

```text
Data accepted
→ processed by processors
→ queued for export
→ exported successfully
→ fresh at destination
```

Rising queues, refused payloads, or enqueue failures must be read alongside resource usage. Adding more Collector instances does not fix a slow destination; stateful topologies or scraping also require proper work distribution. [Scaling the Collector](https://opentelemetry.io/docs/collector/scaling/)

If adding replicas causes multiple instances to scrape the same endpoint, per-replica CPU may drop while total work rises and data duplicates. Measure the full Collector group plus coverage, not a single replica.

With stateful sampling, never alter topology just to lower CPU while breaking trace-level routing needed by decision nodes.

## 16. Buffers and backpressure are part of the result

Buffers absorb bursts, not sustained capacity deficits. If arrival rate persistently exceeds outbound capacity, queues fill to their limit or block upstream sources.

Observability Pipelines offers memory/disk buffers with configurable block/backpressure or drop behavior when destination buffers fill. Read these settings before calling a Worker "error-free." [Buffering and Backpressure](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/buffering_and_backpressure/)

Measure across three regimes:

1. Steady load, queue not growing continuously.
2. Burst of defined duration and intensity.
3. Post-burst drain time back to baseline.

For example, flat CPU paired with lag rising from seconds to minutes is a freshness tradeoff. If buffers saturate and drops begin, outbound throughput may look steady below arrival rate; that is data loss, not lighter processing.

Report both bytes and events. A byte-capped buffer holds very different event counts as average payload size shifts.

## 17. Example process CPU measurement with PowerShell

Use OS counters for an independent check. `Get-Process` provides process statistics; direct properties like working set use raw bytes, differing from formatted table columns. [Get-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-process)

The example below measures a process on a Windows lab machine. Substitute a verified PID; this is illustrative code and does not find or modify process configuration:

```powershell
$targetProcessId = 1234
$beforeProcess = Get-Process -Id $targetProcessId -ErrorAction Stop
$processStart = $beforeProcess.StartTime
$cpuBefore = $beforeProcess.TotalProcessorTime.TotalSeconds

$measureClock = [System.Diagnostics.Stopwatch]::StartNew()
Start-Sleep -Seconds 10

$afterProcess = Get-Process -Id $targetProcessId -ErrorAction Stop
$cpuAfter = $afterProcess.TotalProcessorTime.TotalSeconds
$measureClock.Stop()

if ($afterProcess.StartTime -ne $processStart) {
    throw 'Process changed during the measurement window.'
}

$cpuSeconds = $cpuAfter - $cpuBefore
$elapsedSeconds = $measureClock.Elapsed.TotalSeconds

if ($cpuSeconds -lt 0 -or $elapsedSeconds -le 0) {
    throw 'Invalid measurement window.'
}

[pscustomobject]@{
    ProcessId = $targetProcessId
    ElapsedSeconds = $elapsedSeconds
    CpuSeconds = $cpuSeconds
    AverageCores = $cpuSeconds / $elapsedSeconds
    WorkingSetMiBAtEnd = $afterProcess.WorkingSet64 / 1MB
}
```

`WorkingSetMiBAtEnd` is only an end-of-window snapshot, not peak or average. In PowerShell, `1MB` denotes `1 MiB` (`1,048,576` bytes). Measuring steady state requires multiple windows and appropriate memory sources.

This script introduces minor measurement overhead; it demonstrates principles rather than replacing a full performance harness. In containers, add cgroup quotas and cgroup metrics; a single Windows process does not represent an entire pod or node.

If the process disappears or access is denied, mark the window invalid. Never substitute zero for missing readings.

## 18. Compute deltas and state denominators clearly

For identical quantities:

```text
Absolute_delta = Value_test - Value_baseline
Relative_delta_percent =
  100 × Absolute_delta / Value_baseline
```

When baseline is zero or near zero, relative percentages mislead; report absolute values and context instead.

Example where CPU rises from `0.20` to `0.25` cores:

```text
Absolute increase = 0.05 cores
Relative increase = 25%
If quota is 2 cores: rises from 10% to 12.5% of quota
Quota share delta = 2.5 percentage points
```

"25% relative increase" and "2.5 percentage points of quota" express the same change against two different denominators. Never lump both together as "2.5% overhead."

For latency, report millisecond deltas alongside percentages. A p99 shift from 2 ms to 3 ms is +50% yet carries very different impact than 2 s to 3 s. Evaluate against service SLOs and needs.

For memory, specify MiB/MB, peak vs. steady state, process vs. container, and measurement timestamps.

## 19. Controlled measurement example

The numbers below are hypothetical for a 600-second run completing 600,000 requests with identical mix and zero unexpected errors or drops:

| Variant | App CPU (s) | Observability CPU (s) | Total CPU (s) | Client p99 |
| --- | ---: | ---: | ---: | ---: |
| A: defined baseline | 600 | 120 | 720 | 120 ms |
| B: tracing enabled | 660 | 150 | 810 | 124 ms |
| C: B plus profiler | 672 | 156 | 828 | 125 ms |

Comparing B against A:

```text
App CPU: +60 seconds = +10%
App CPU/request: 1.00 → 1.10 ms
Full-scope CPU: +90 seconds = +12.5%
Client p99: +4 ms
```

Comparing C against B:

```text
Additional app CPU: +12 seconds ≈ +1.82%
Additional full-scope CPU: +18 seconds ≈ +2.22%
```

Comparing C against A, app CPU rose 12% and full-scope CPU rose 15%. Never add 10% and 1.82% directly because the two percentages use different baselines.

These figures apply only under the stated workload and settings. Because C adds profile data by design, verify profiles were genuinely collected and uploaded. Across repeated runs, report central tendency and spread; never treat a hypothetical table as a product overhead guarantee.

If run B only completed 500,000 requests, you cannot keep the "same work" comparison above. Report offered load, backlog, errors, and achieved throughput, then redesign the comparison.

## 20. Diagnose when overhead exceeds expectations

| Symptom | Hypothesis to inspect |
| --- | --- |
| App CPU scales with spans/request | Overly granular instrumentation, tag enrichment, or serialization |
| RSS grows with active contexts | Cardinality, state retention, or buffers |
| Periodic CPU spikes | Flush, upload, check schedules, or batching |
| Tail latency spikes near CPU limit | Insufficient headroom or CPU throttling |
| Worker CPU low while queue grows | Slow destination/network or blocking |
| Agent CPU high on one node | Distinct workload/check/log volume |
| Resources drop while data disappears | Drops, sampling, or changed scope |
| Slow only when debug is enabled | Diagnostic logging itself altered load |

The APM Agent enforces resource limits that can reject payloads; inspect rate-limit errors and status before assuming capped low CPU means sufficient capacity. [Agent Rate Limits](https://docs.datadoghq.com/tracing/troubleshooting/agent_rate_limits/)

Test one hypothesis with one small trial. For example, if custom spans are too dense, trim instrumentation on one operation and measure spans/request, app CPU, latency, and investigability. Never lower sampling, disable profiling, and resize Workers simultaneously and credit one factor.

## 21. Optimize from evidence while protecting quality criteria

Options to evaluate:

- Narrow checks/endpoints or lengthen intervals where resolution remains sufficient.
- Remove verified duplicate collection paths.
- Drop tags or attributes no longer serving concrete questions.
- Remove noisy custom spans while keeping critical boundary spans.
- Select profile types matching active diagnostic needs.
- Optimize expensive processors or narrow traffic routed through heavy branches.
- Use client-supported buffering/batching while checking latency and drops.
- Scale allocated resources when legitimate workloads need capacity.

The DogStatsD throughput guide notes that sending one datagram per metric increases client, OS, and Agent work; client-side buffering, when supported, is an optimization to measure alongside packet sizes and receive errors. [Sending Large Volumes of Metrics](https://docs.datadoghq.com/extend/dogstatsd/high_throughput/)

Increasing buffers or batch sizes reduces syscall/send frequency while increasing latency and memory use. Reducing collected data saves resources while sacrificing coverage. Document each tradeoff explicitly and verify it.

Never set ultra-low quotas/limits just to make resource charts look neat. If limits reject telemetry or slow the application, that is a failed test, not successful optimization.

## 22. Set resource budgets and stop conditions

Budgets are team policy within a defined scope, not universal constants across all services.

Items to align upfront:

```text
Representative load and mix:
Required CPU/memory headroom:
Acceptable latency/error delta:
Required coverage and freshness:
Unintentional drops: threshold/condition requiring action
Post-burst queue drain time:
Owner and canary scope:
Stop conditions, rollback, and review date:
```

Set criteria before inspecting results to avoid moving goalposts to fit measured numbers. If overhead exceeds budget, decide whether to narrow config, add capacity, fix a bug, or accept a documented tradeoff.

Datadog ingestion billing and runtime resource usage are two separate axes. Fewer ingested bytes do not automatically cut SDK CPU proportionally; lower CPU does not prove storage/indexing cost fell. Report them separately instead of converting arbitrarily.

Never translate extra CPU cores directly into dollar bills without the environment's actual pricing and allocation model.

## 23. Measurement report template

```text
Question:
Application and observability component scope:
Baseline / variants:
Versions, runtime, effective config:
Machine/quota/limit/topology:
Workload: offered/achieved rate, mix, payload, concurrency
Warm-up, measurement window, trials, and order:
Measurement source, units, and aggregation:

App / collector / full-scope CPU:
Memory steady state / peak / trend:
Latency p50/p95/p99, errors, and timeouts:
Input/output bytes and events:
Queue, retries, drops, freshness:
Metrics/logs/traces/profiles coverage:
Absolute and relative deltas:
Run-to-run variance:
Confounding events:
Conclusion within tested scope:
Proposed change, owner, stop conditions:
Limitations and triggers to re-measure:
```

A strong conclusion reads: "At workload X and config Y, variant B adds Z cores and N ms to p99 while target telemetry arrives cleanly and queues stay stable; startup and larger bursts were not measured." This lets others evaluate and reproduce your findings.

Avoid claiming "low overhead" without stating baseline, load, units, and output quality.

## 24. Lab exercise

Pick a lab application and a hypothetical or authorized test pipeline. Do not toggle live tooling in production.

Execute:

1. Draw boundaries for application, Agent/ADP, profiler, Collector/Worker, and destination.
2. Pick one measurable overhead question.
3. Define a baseline and a variant changing only the primary factor.
4. Record workload, warm-up, window, and an independent measurement source.
5. Compute cores from CPU-seconds, then CPU-ms per unit of work.
6. Record memory by type, latency, and achieved throughput.
7. Verify queues/drops/freshness and required retained data.
8. Report deltas with variance, limitations, and next decision.

Reasoning prompt: after shrinking a buffer, RSS drops by 100 MiB yet the exporter starts dropping events; after enlarging batches, CPU drops yet data arrives 30 seconds later. Explain why you cannot simply pick whichever config minimizes a single resource number.

Overhead measurement pays off when it links resource usage to completed work and preserved observability. That enables teams to choose right-sized configurations, catch limits before outages, and avoid "optimizing" by silently losing telemetry.