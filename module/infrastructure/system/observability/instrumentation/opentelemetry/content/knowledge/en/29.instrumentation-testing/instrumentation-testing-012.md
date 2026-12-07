# Comparing Application Outcomes Before and After Instrumentation

## Learning objectives

After this lesson, you will be able to:

- Design baseline and treatment measurements to evaluate OpenTelemetry's impact on Java/Spring Boot applications.
- Keep workloads, data, runtime environment, and JVM configuration equivalent across runs.
- Simultaneously evaluate functional correctness, latency, throughput, errors, CPU, memory, GC, and network.
- Separate in-process instrumentation overhead from export, Collector, and backend costs.
- Choose appropriate warm-up, repeated runs, and statistical aggregation methods.
- Recognize observer effects, sampling, cardinality, and queue/backpressure skewing results.
- Read results using percentiles and relative change rather than comparing single averages.
- Produce a before/after report with evidence, limitations, and clear decision criteria.

## Context

This lesson belongs to the **Instrumentation Testing** chapter in the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect correlated traces, metrics, and logs, design spans, configure propagation, sampling, semantic conventions, and export telemetry through the Collector to diagnose cross-service request flows.

Adding instrumentation gives teams visibility into request flows, dependency timings, errors, and resource consumption. However, agents, SDKs, context propagation, span creation, log correlation, and export all carry cost. Observed changes may stem from in-JVM instrumentation, network transmission, the Collector, or backend ingestion and indexing.

To measure real impact, compare the same application under two comparable conditions: **baseline** before instrumentation and **treatment** with OpenTelemetry enabled. Measurements must answer two separate questions:

1. Does the application continue processing business logic accurately and meet performance requirements?
2. Does the telemetry system generate and deliver telemetry accurately, completely, and safely?

A trace appearing in the backend does not prove the application suffered no performance impact. Conversely, unchanged latency does not prove traces, metrics, and logs were collected properly.

## 1. Defining exactly what to compare

Before running experiments, write down a clear hypothesis and scope. For example:

> When enabling the OpenTelemetry Java Agent on orders-api, p95 latency and throughput of the order creation flow do not degrade beyond acceptable thresholds; error rates and business outcomes remain unchanged; traces have accurate parent-child relationships and telemetry is exported completely to the Collector.

The hypothesis must specify:

- Target application/service and business flow.
- Enabled signals: traces, metrics, logs, or combination.
- Agent/SDK version, sampling policy, and exporter protocol.
- Workload and experimental environment.
- Primary metrics and maximum acceptable change.
- Stop conditions if errors or resources spike abnormally.

### 1.1. Separating cost categories

| Category | Components | Example impacts to observe |
|---|---|---|
| In-process instrumentation | Bytecode instrumentation, span creation, context propagation, attributes/events | CPU, allocation rate, latency, startup time |
| SDK and signal processing | Samplers, metric aggregation, log bridges, batch processors | Heap, GC, CPU, record counts |
| Application export | Serialization, batching, network, retries, queues | Network bytes, exporter queue, dropped data, request latency |
| Collector | Receivers, processors, batching, sampling, exporters | Collector CPU/memory, queue backlog, export failures |
| Backend | Ingestion, indexing, storage, queries | Ingestion lag, indexing load, quotas, rejected telemetry |

Do not lump everything into one "OpenTelemetry overhead" figure. When results worsen, you need to know which layer created the cost to choose the right mitigation.

### 1.2. Test configuration matrix

| Group | Configuration | Purpose |
|---|---|---|
| A — Baseline | Same app, no Java Agent loaded and no SDK instrumentation enabled | Measure baseline behavior |
| B — Local agent | Agent loaded, exporting to an isolated local Collector or test receiver | Observe in-process instrumentation and nearby serialization/export costs |
| C — Agent + Collector | Agent loaded, exporting to a production-like Collector pipeline | Measure added network and Collector processing costs |
| D — Full pipeline | Agent, Collector, and full destination backend | Measure end-to-end impact and confirm delivery |

Not every project needs all four groups. At minimum, include Group A and the intended deployment configuration. Group B is useful for isolating in-process costs from backend costs; document which receiver/exporter is used and never treat a test receiver as a production backend.

To evaluate individual signals, add separate treatments:

- Traces only.
- Traces and metrics.
- Traces, metrics, and logs.
- Different sampling or attribute policies.

Change only one factor between adjacent treatments. Changing agent version, sampling, exporter, JVM heap, and logging level simultaneously makes it impossible to attribute changes to a single cause.

## 2. Establishing a fair baseline

The baseline represents the application without the instrumentation under test. It is not a casual run on a developer laptop.

### 2.1. Keeping artifacts and runtime identical

Between baseline and treatment, hold constant:

- Exact commit, application artifact, and dependency graph.
- Exact Java runtime/vendor/version.
- Exact JVM flags, heap size, GC, container limits, and CPU limits.
- Exact Spring profiles and application properties.
- Exact database, cache, message broker, and dependency versions.
- Exact dataset, schema, indexes, and initial cache state.
- Equivalent host class, network path, and resource quotas where possible.

The intentional difference is the agent/SDK instrumentation and telemetry config under evaluation. Record every mandatory difference, such as `-javaagent`, Collector endpoint, and `OTEL_*` variables.

### 2.2. Holding workload constant

Workloads should reflect realistic behavior:

- Mix of endpoints or use cases.
- Request rate and concurrency.
- Payload and response sizes.
- Mix of success, error, timeout, and retry requests.
- Read/write ratios and database query types.
- Cache hit/miss ratios and hot/cold data.
- HTTP, JDBC, message broker, and external dependency calls.
- Steady-state duration and ramp-up time.

A test hitting only a health endpoint does not represent the instrumentation cost of order creation, payment, or database queries. Pick a workload exercising all libraries the agent will instrument.

### 2.3. Fixing data and system state

Before each run:

1. Restore a dataset or snapshot with identical size and distribution.
2. Confirm schema/indexes and migrations match.
3. Define cache state explicitly as warm or cold; never compare a cold baseline against a warm treatment.
4. Clear queues/message backlogs or set identical backlog levels.
5. Bring database connection pools and dependencies to equivalent initial states.
6. Wait for the system to stabilize after restart before measuring.

If caches or data cannot be reset, use a repeatable pattern and document state. Never compare two runs with different cache hit ratios without explaining the difference.

## 3. Choosing metrics to measure

Performance evaluation looks beyond latency. A configuration may reduce latency on one endpoint while increasing CPU, lowering throughput, or causing export errors.

### 3.1. Application metrics

| Metric | Meaning | How to compare |
|---|---|---|
| Request throughput | Requests completed per unit time | Compare at equal offered load and request mix |
| Offered request rate | Requests sent by the load generator | Verify treatment did not receive lower load |
| Error rate | HTTP/business errors, timeouts, and failed requests | Must remain unchanged or within threshold |
| p50 latency | Typical latency | Shows shift for most requests |
| p95 latency | Slower request group latency | Critical for majority user experience |
| p99 latency | Tail latency | Reveals contention, GC, and backpressure |
| Startup time | Time from process start to readiness | Evaluates agent loading and SDK init cost |
| Business success | Accurate business outcomes | Reconcile orders, transactions, side effects, and stored data |

Define latency consistently: either from load generator send to complete response, or from server receive to completion. Never mix two latency definitions in the same table.

### 3.2. JVM and host resource metrics

- Process CPU and container CPU usage.
- Heap used/committed, allocation rate, and live set after GC.
- Non-heap/metaspace and direct memory where relevant.
- GC frequency, pause duration, concurrent GC time, and promotion.
- Thread count, runnable/blocked threads, and thread pool queues.
- File descriptors, sockets, and connection pool usage.
- Container memory working set, CPU throttling, and OOM events.

Agents can raise allocation due to creating spans, attributes, and context objects. A point-in-time heap snapshot is insufficient; inspect allocation rates, GC behavior, and memory across steady cycles.

### 3.3. Telemetry pipeline metrics

| Component | Metrics |
|---|---|
| SDK/exporter | Spans/log records/metric points created, exported, failed, or dropped; batch size; queue occupancy |
| Network | Bytes sent/received, connection counts, TLS handshakes, and retries |
| Collector | Accepted/refused/failed items, exporter send failures, queue size, CPU, memory, and processing latency |
| Backend | Ingestion rate, rejected records, indexing lag, throttling, and quotas |

Internal metric names vary by SDK, agent, Collector, and exporter version. Check the running distribution's metric schema before writing dashboards or alerts.

### 3.4. Instrumentation quality metrics

Good performance with missing spans or broken links is still a failed outcome. Check:

- Percentage of test requests producing corresponding traces.
- Trace ID preserved across service boundaries.
- Reasonable parent-child relationships and span kinds.
- Accurate span names and semantic attributes.
- Error statuses, exception events, and status codes recorded.
- Logs correlated with active spans when a logging bridge is configured.
- Metrics have right instruments, units, temporality, and dimensions.
- No unexpected duplicate spans/records.
- No sensitive data emitted.

## 4. Designing the measurement cycle

Each run should separate phases so warm-up is not mixed into measured numbers:

1. **Prepare:** start application, database, Collector, and load generator.
2. **Warm-up:** send workload until JIT, connection pools, caches, and the system stabilize.
3. **Steady state:** run fixed workload for the measurement window and collect metrics.
4. **Drain:** stop sending new requests and wait for in-flight requests and queues to settle.
5. **Capture:** save load test results, JVM/host metrics, Collector metrics, and telemetry.
6. **Reset:** restore state before the next run.

Warm-up should not be judged solely by a fixed number of minutes. Watch throughput, latency, CPU, and GC until trends caused by JIT or cache warming settle.

### 4.1. Repeated runs

A single run is insufficient because systems experience scheduler jitter, GC, network noise, database activity, and host noise. Perform multiple independent runs per configuration.

Practical guidelines:

- Run at least several independent repetitions for baseline and treatment.
- Use identical repetition counts and measurement durations.
- Alternate configuration order to reduce time-based drift, e.g., A-B-B-A or randomized run order.
- Never run two treatments concurrently on the same host if they contend for CPU, memory, or disk.
- If sharing one environment, leave a cooldown gap and verify baseline state before the next run.

Increase repetitions when variance is high. Record each run individually; never keep only an aggregate average.

### 4.2. Preventing the load generator from becoming a bottleneck

The load generator should run on a separate machine or with ample dedicated resources. Monitor its CPU, memory, and network. If the load generator saturates, actual request rate falls below target and results no longer reflect application capacity.

Record:

- Offered request rate and completed request rate.
- Dropped/failed requests on the load generator.
- Actual virtual users/concurrency.
- Load generator CPU and network.
- Connection reuse and timeout settings.

## 5. Workload example with k6

The following example applies steady load to an order creation endpoint. Replace URL, payload, authentication, and thresholds with your test environment details. Thresholds are illustrative examples showing how criteria are expressed.

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  stages: [
    { duration: '2m', target: 20 },
    { duration: '5m', target: 50 },
    { duration: '2m', target: 50 },
    { duration: '1m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500'],
  },
};

export default function () {
  const payload = JSON.stringify({
    sku: 'test-item-01',
    quantity: 1,
  });

  const response = http.post(
    'https://orders-test.example/api/orders',
    payload,
    { headers: { 'Content-Type': 'application/json' } }
  );

  check(response, {
    'request accepted': (r) => r.status === 201,
  });
}
```

Run the same script for both baseline and treatment:

```bash
k6 run --summary-export=baseline.json order-load.js
k6 run --summary-export=instrumented.json order-load.js
```

Run both commands in independent runs with equivalently reset data and environments. If the script writes records, use unique test IDs and controlled cleanup procedures.

k6 thresholds fail a run when breached; they do not explain root cause. Save raw outputs and auxiliary metrics for analysis.

## 6. Baseline and treatment configurations for Java/Spring Boot

### 6.1. Baseline without agent

Example:

```bash
java \
  -Xms1g -Xmx1g \
  -XX:+UseG1GC \
  -jar app.jar
```

### 6.2. Treatment with Java Agent

Example using OTLP/HTTP to the Collector:

```bash
java \
  -Xms1g -Xmx1g \
  -XX:+UseG1GC \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.traces.exporter=otlp \
  -Dotel.metrics.exporter=otlp \
  -Dotel.logs.exporter=none \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -jar app.jar
```

This example enables only traces and metrics via OTLP; logs exporter is set to `none` to isolate the first two signals. To evaluate logs, create a dedicated treatment with the appropriate logging bridge/appender. Default exporter settings may vary by agent version; declare target signals explicitly and inspect effective runtime config.

Never compare a baseline against a treatment that increases JVM heap, changes GC, or alters application logging levels. JVM flags in both commands must remain identical; add only the agent and telemetry properties under evaluation.

### 6.3. Separating instrumentation from export

For deeper analysis, add an agent treatment that does not ship data to the backend or uses a local test receiver if supported by your version and configuration. The goal is to estimate in-process agent/instrumentation cost versus export/network/Collector/backend cost.

Document clearly how this group is constructed: which exporters are disabled, which signals still record, and which samplers/processors stay active. Do not assume setting exporter to `none` eliminates all telemetry cost; the agent may still load bytecode instrumentation and perform internal work.

## 7. Measuring overhead by layer

### 7.1. Startup and readiness

Measure:

- Time from process start to Spring Boot readiness.
- Time to first successful request.
- Exporter initialization and Collector connection time.
- Restart counts or startup failures.

Do not measure readiness simply by when the process appears in the process list. The JVM may be running before the application is ready to serve traffic.

### 7.2. Request latency and throughput

Compare p50, p95, p99, and throughput at identical offered load. If the treatment received fewer requests, lower latency does not prove it is faster; the system may simply be under lighter load.

Evaluate both steady state and saturation:

- At low load, instrumentation overhead may be barely visible.
- Near CPU or memory limits, small overheads can spike p99 steeply.
- When the exporter/Collector slows down, queues can fill and trigger retries/drops.

### 7.3. CPU and allocation

Record process CPU, container CPU, allocation rate, and GC. If CPU rises while throughput stays flat, assess the extra capacity consumed. If CPU rises alongside throughput, compute CPU per request for a fair comparison.

One normalization approach:

```text
CPU per request = total process CPU time / completed requests
```

Use identical time windows and request mixes. Never divide whole-host CPU by one service's requests if the host runs other workloads.

### 7.4. Memory and GC

Compare:

- Heap after warm-up and after GC.
- Allocation bytes per request.
- GC count and pause time.
- Peak memory/working set.
- Container memory limit and OOM/throttling.

Telemetry batch queues and exporter buffers increase memory with signal count and batch size. A single heap snapshot does not represent steady state; observe across time and multiple GC cycles.

### 7.5. Network and export

Measure bytes sent/received, connection counts, retries, and queue backlog. Telemetry volume grows with:

- Spans per request.
- Attributes/events per span.
- Sampling ratio.
- Metric cardinality and collection interval.
- Log volume and body size.
- Batch size and compression.

If the app sends extra network traffic to the Collector, determine whether that traffic competes with request traffic. Whether the Collector runs on the same node, same zone, or across regions also makes a significant difference.

## 8. Calculating relative change

For metrics with a non-zero baseline, relative change is:

```text
delta_percent = (after - before) / before * 100
```

Example:

| Metric | Baseline | Instrumented | Change |
|---|---:|---:|---:|
| p95 latency | 200 ms | 210 ms | +5% |
| p99 latency | 450 ms | 495 ms | +10% |
| Throughput | 1,000 req/s | 990 req/s | -1% |
| CPU/request | 2.0 ms | 2.1 ms | +5% |
| Error rate | 0.2% | 0.2% | Unchanged |

These numbers illustrate the calculation only, not universal acceptance thresholds.

For lower-is-better metrics (latency, CPU/request, error rate), a positive delta usually indicates regression. For higher-is-better metrics (throughput), a negative delta usually indicates regression. Always state improvement/regression direction for each metric.

When baseline equals 0, do not compute percentage change; report absolute difference or flag the newly introduced value. For very small error rates, report both error counts and total requests to avoid misleading percentages.

## 9. Analyzing distributions and confidence

### 9.1. Do not rely solely on averages

Averages hide tail latency. Most requests may be fast while a small slice stalls on GC or queueing. Reports should include at least:

- p50 for typical requests.
- p95 for the majority of requests.
- p99 for tail behavior.
- Maximum as a secondary signal, never alone for conclusions.

Percentiles must be computed from high-resolution histograms or raw observations. Do not average p95 values across runs as a substitute for an aggregate p95 without verifying statistical validity.

### 9.2. Paired run comparisons

Preserve per-run results and compute paired baseline/treatment deltas. If run A1 pairs with B1 under identical conditions, compute the pair delta first and then aggregate deltas. This reduces time-drift bias.

When measurements vary:

- Report median and range or interquartile range across runs.
- Use bootstrap confidence intervals if estimating uncertainty.
- Inspect distributions and outliers rather than arbitrarily deleting bad runs.
- Run more repetitions when confidence intervals are wide or one run swings the conclusion.

Never claim "zero overhead" just because a difference did not reach statistical significance. The measurement may lack sensitivity or enough repetitions. Report the observed change and uncertainty honestly.

### 9.3. Using run order to reduce bias

Always running baseline before treatment exposes results to time drift from caches, CPU thermals, noisy neighbors, or database activity. Alternate order, such as A-B-B-A, or randomize run order. Use simultaneous timing and isolated infrastructure where possible.

## 10. Controlling the observer effect

The act of measuring can alter the system being measured. This is the observer effect.

Common sources:

- Load generator and profiler competing with the app for CPU.
- Debug logging generating heavy I/O and log volume.
- Heavy backend dashboard queries running during the benchmark.
- Collector sharing the same node and competing for resources.
- JFR/profilers or heap dumps altering execution timing.
- Overly frequent metric scraping or exploding cardinality.
- Trace sampling and span limits altering data volume.

Mitigations:

1. Run the load generator off the application node whenever possible.
2. Disable agent debug logging during standard performance benchmarks.
3. Apply identical profiler/JFR settings to baseline and treatment, or separate profiling runs from primary timing runs.
4. Keep Collector/backend load comparable and monitor their resources independently.
5. Avoid heavy dashboard queries during the measurement window.
6. Record sampling, batching, metric intervals, and span limits.
7. When testing the full pipeline, never turn off the backend in treatment while keeping it active inconsistently in baseline.

## 11. Sampling, cardinality, and telemetry configuration

Sampling alters how many traces are recorded/exported and shifts overhead. Comparing two runs with different sampling ratios does not let you attribute differences solely to adding the agent.

Document explicitly:

- Sampler type and ratio.
- Parent-based behavior.
- Tail sampling in the Collector if present.
- Span limits and attribute/event limits.
- Metric views, aggregations, and collection intervals.
- Batch processor size, schedule delay, and exporter timeout.
- Log levels and log bridges/appenders.

High-cardinality metrics can spike memory and backend storage. Dynamic attributes like request ID or user ID used as metric dimensions create unbounded time series. Keep semantic conventions and attribute policies identical when comparing, and check series counts before/after.

Sampling also alters trace coverage. To verify instrumentation correctness, use a test run with sampling high enough to retain marker requests or use a test exporter; do not infer trace completeness from a backend query when a sampler drops most traces.

## 12. Verifying functionality and data quality

### 12.1. Confirming application behavior is unchanged

Run the exact same functional test suite on baseline and treatment:

- HTTP statuses and response schemas.
- Business outcomes and side effects.
- Counts of database records/messages created.
- Transaction boundaries and retry behavior.
- Timeouts, cancellation, and exception handling.
- Idempotency and concurrency behavior.

Cross-check business numbers independently of telemetry. For example, orders saved in the database must match successful orders recorded by the test harness; never rely solely on metrics emitted by the instrumentation itself.

### 12.2. Checking traces

Pick a test request with a correlation ID:

1. Verify the server span is created.
2. Verify client spans exist for instrumented HTTP/database/message dependencies.
3. Verify Trace ID and parent-child relationships.
4. Inspect span name, kind, status, and semantic attributes.
5. Verify exceptions are recorded properly without leaking sensitive payloads.
6. Confirm no duplicate spans or lifecycle leaks exist.

Do not require every internal method to have a span. Spans should describe meaningful operations and avoid excessive micro-spans that add unnecessary overhead.

### 12.3. Checking metrics

- Metric instruments and units are appropriate.
- Counters increment accurately per test operations.
- Histograms reflect latency for the same workload.
- Resource attributes identify the right service/version/environment.
- No dynamic dimensions explode cardinality unexpectedly.
- Collection/export intervals are documented in the report.

### 12.4. Checking logs

- Log levels and bodies retain business meaning.
- Trace ID/Span ID attached if supported by the log bridge.
- No duplicates from multiple appenders.
- No secrets, tokens, or PII added.
- Logs exporter and Collector Logs pipeline receive the signal if enabled.

### 12.5. Checking dropped data

Reconcile spans/records created, sent, received, and stored using each component's observability signals. Check queue occupancy, send failures, dropped items, retries, and backend rejections. Discrepancies may stem from sampling, batching, retries, filters, or backend rejections; explain them via configuration and corresponding metrics.

## 13. Result table template

Record one row per run:

| Field | Example content |
|---|---|
| Run ID | A-01 or B-01 |
| Commit/artifact | Git SHA and artifact checksum |
| Agent/SDK version | Exact version or None |
| Signal config | traces/metrics/logs and sampler |
| Collector/backend | Version, endpoint class, and topology |
| Workload | Request mix, VUs, offered rate, duration |
| Dataset/cache | Snapshot ID, cache warm/cold |
| p50/p95/p99 | ms |
| Throughput | completed req/s |
| Error rate | count and % |
| CPU/request | ms CPU per completed request |
| Heap/GC | peak/steady heap, allocation, pause |
| Network | bytes sent/received |
| Telemetry | created/exported/failed/dropped |
| Notes | restarts, throttling, noisy neighbor, anomalies |

### 13.1. Summary report template

| Metric group | Baseline | Instrumented | Delta | Verdict |
|---|---:|---:|---:|---|
| p50 latency | — | — | — | — |
| p95 latency | — | — | — | — |
| p99 latency | — | — | — | — |
| Throughput | — | — | — | — |
| Error rate | — | — | — | — |
| CPU/request | — | — | — | — |
| Allocation/request | — | — | — | — |
| Peak memory | — | — | — | — |
| GC pause time | — | — | — | — |
| Network bytes/request | — | — | — | — |
| Telemetry drop rate | — | — | — | — |

Never fill in estimated numbers without running tests. Document units, measurement windows, run counts, and delta calculation formulas.

## 14. Interpreting results and making decisions

### 14.1. Latency increases, CPU unchanged

There may be added network wait, lock contention, exporter backpressure, or tail effects. Inspect p95/p99, thread states, exporter queues, connection reuse, and Collector responses.

### 14.2. CPU increases, latency nearly unchanged

Throughput may not have hit limits yet, but capacity headroom shrank. Calculate CPU/request and watch for CPU throttling at higher load. If the app runs near quota, a small CPU increase can hurt production peaks.

### 14.3. Heap/GC increases

Inspect spans/attributes/events per request, batch sizes, metric cardinality, log body sizes, and queue buffers. Trim unnecessary data or tune batching/limits deliberately; re-measure under the exact same workload.

### 14.4. Throughput drops while p95 stays flat

The load generator may have fallen short of offered rate, a thread pool may be capped, or the system may reject early. Check completed request rate, dropped requests, error rate, and queueing.

### 14.5. App looks stable but telemetry drops

This is a pipeline reliability issue. Check exporter timeouts, queue capacities, retries, Collector memory limiter, exporter send failures, and backend throttling. Never declare instrumentation successful just because the app had no errors.

### 14.6. Better results after instrumentation

Instrumentation rarely speeds up an application. If treatment runs noticeably faster, check run order, cache warmness, JIT, database load, offered rate, and noise. Never credit OpenTelemetry for speedups when experimental design failed to control these variables.

## 15. Acceptance criteria

Define criteria before running, grounded in the service's SLOs and resource budgets. For example:

- Functional tests and business invariants pass.
- Error rate does not increase beyond agreed limits.
- p95/p99 stays within the latency budget or allowed regression.
- Throughput meets target offered load.
- CPU/request and memory remain within resource budgets.
- No OOMs, abnormal GC pauses, or thread pool saturation.
- Telemetry completeness/drop rate meets diagnostic needs.
- No sensitive attributes/labels or uncontrolled cardinality emitted.
- Startup time and readiness meet deployment constraints.

Do not apply one flat percentage threshold across every service. A low-latency API, a batch worker, and a background consumer have different requirements.

## 16. End-to-end execution workflow

1. **Write hypothesis:** specify service, signals, workload, and key metrics.
2. **Lock artifact:** pin commit, Java runtime, dependencies, and JVM flags.
3. **Prepare environment:** set database, cache, broker, Collector, and backend to deterministic states.
4. **Build workload:** use identical request mix, payloads, concurrency, and duration.
5. **Run baseline:** warm-up, steady-state, drain, and save raw results.
6. **Run treatment:** enable only the agent/telemetry config under evaluation; hold everything else constant.
7. **Repeat and alternate:** run multiple times, alternating A/B order to curb drift.
8. **Verify correctness:** functional outcomes, database side effects, and error handling.
9. **Measure resources:** latency, throughput, CPU, memory, GC, threads, and network.
10. **Measure pipeline:** exporter, Collector, queues, drops, and backend ingestion.
11. **Analyze:** compute deltas, percentiles, run-to-run variability, and confidence intervals where needed.
12. **Decide:** compare against defined criteria; record limitations and untested conditions.
13. **Archive config:** store artifact, agent version, sampler, endpoints, and results for reproducibility.

## 17. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Comparing two different commits | Code changes mix with instrumentation | Pin the exact same artifact |
| Running baseline cold, treatment warm | Cache/JIT creates artificial advantage | Apply consistent warm-up and reset |
| Checking average latency only | Hides tail latency | Report p50/p95/p99 |
| Not measuring offered load | Treatment may receive fewer requests | Record offered and completed rates |
| Checking total CPU only | Not normalized by work done | Calculate CPU/request |
| Enabling debug logs during benchmarks | Observer effect inflates I/O and CPU | Disable debug during main measurements |
| Changing sampling between runs | Different telemetry volumes | Hold sampler fixed or separate treatments |
| Co-locating Collector on app host in one group only | Unfair resource contention | Use equivalent topology and measure Collector separately |
| Ignoring telemetry drops | App looks fine while observability data is lost | Check queues, retries, drops, and backend rejections |
| Only verifying a trace appeared | Does not prove semantic correctness | Check parentage, attributes, status, and coverage |
| Concluding from a single run | Noise can dominate results | Repeat runs and report variability |
| Optimizing exporter before finding bottleneck | Fixes the wrong layer | Measure each layer and change one variable at a time |

## 18. Self-assessment checklist

- [ ] I have a hypothesis and acceptance criteria before running.
- [ ] Baseline and treatment use the exact same artifact, JVM, dataset, and dependencies.
- [ ] Workload, request mix, concurrency, and offered rate are equivalent.
- [ ] I have warm-up, steady-state, drain, and multiple independent runs.
- [ ] Load generator is not a bottleneck.
- [ ] I measure p50, p95, p99, throughput, and error rate.
- [ ] I measure CPU/request, memory, allocation, GC, and thread pools.
- [ ] I measure network, exporter queue, Collector, and backend.
- [ ] I keep sampler, batch, metric interval, and attribute policy fixed.
- [ ] I verify business outcomes and side effects.
- [ ] I check trace topology, metrics, logs, and telemetry drops.
- [ ] I protect secrets/PII in telemetry and diagnostic artifacts.
- [ ] Report includes raw run data, deltas, variability, and limitations.

## Conclusion

Comparing an application before and after adding OpenTelemetry is a controlled experiment. Identical artifacts, JVMs, data, and workloads isolate the impact of instrumentation. Evaluation must cover correctness, latency percentiles, throughput, error rate, CPU, memory, GC, network, and telemetry quality. Separate in-JVM costs from export, Collector, and backend; hold sampling and telemetry limits fixed; warm up, repeat runs, and guard against the observer effect. Conclusions are meaningful only when accompanied by raw results, variability, acceptance criteria, and test environment limitations.

## References

- [OpenTelemetry Java — Zero-code instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/)
- [OpenTelemetry Java — SDK configuration](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Collector — Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [k6 — Test types and load testing](https://grafana.com/docs/k6/latest/testing-guides/test-types/)
- [k6 — Results and metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/)
