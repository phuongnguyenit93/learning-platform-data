# Measuring Overhead Before and After Enabling Insight

> **Chapter:** Performance  
> **Context:** Spring Modulith Insight adds the ability to expose module architecture via Actuator and observe interactions across modules using metrics and traces. These capabilities help validate architecture at runtime, but also add work to event processing, cross-module API calls, and the telemetry pipeline. This lesson walks through designing before/after measurements for enabling Insight, isolating request-path overhead from scrape/export cost, and using the results to decide production configuration.

## Learning Objectives

After this lesson, you will be able to:

1. Identify the components Insight adds and where they introduce overhead.
2. Design a baseline and experimental variants that can be compared fairly.
3. Measure event metrics, module spans, Actuator endpoints, and exporter/scrape costs separately.
4. Collect throughput, latency, CPU, allocation, GC, startup time, and telemetry volume.
5. Use realistic workloads to determine statistically meaningful overhead.
6. Separate instrumentation cost from backend or scraping cost.
7. Establish acceptance and rollback criteria before rolling Insight out to production.

## 1. What Does Insight Add?

The Spring Modulith Insight starter is a convenient way to enable Spring Modulith's production-ready features. The starter brings together:

- Spring Boot Actuator and the Application Module Actuator.
- Spring Modulith observability API and core.
- Support for observing interactions between application modules using Micrometer spans and event metrics.

Insight does not automatically connect your application to every monitoring backend. To export traces or metrics to a specific system, the application still requires the corresponding registry, tracing bridge/exporter, and configuration.

### 1.1. Potential Overhead Points

| Component | Activity | When Overhead Occurs |
| --- | --- | --- |
| Module entry spans | Intercepts calls to Spring components belonging to a module API and creates Micrometer spans | When code crosses an instrumented module API |
| Event metrics | Updates the aggregate counter and per-event-type counter | When an application event is published |
| Application Module Actuator | Exposes the module graph and dependencies | When the management endpoint is called |
| Metrics endpoint | Reads/renders registered meters | When the Actuator metrics endpoint is called |
| Prometheus scrape | Renders and transmits all exposed samples | Each time the scraper polls the endpoint |
| Trace exporter | Batches, serializes, and sends spans | When spans are recorded and export schedules fire |
| Collector/backend | Receives, processes, indexes, and stores telemetry | Scales with transmitted data volume |

Not every component sits on the business request path. For example, /actuator/modulith is only processed when called; rendering the module graph does not incur cost on every business request. Conversely, module spans and event counters can add work directly to their corresponding calls/events.

### 1.2. Which Signals Can Insight Generate?

Spring Modulith observability creates module entry spans for calls entering Spring components in a module's API. Tags describing the module and method include:

- module.identifier.
- module.invocation-type.
- module.method.
- module.name.

Spring Modulith also registers two event metrics:

- module.events.published: aggregate counter for event publications.
- module.events.published.$moduleIdentifier.$simpleEventTypeName: dedicated counter per event type.

These signals have different cost profiles. Spans require context, recording/sampling, and export; counters require meter lookup/updates and series creation; Actuator handles management requests.

## 2. Define the Questions to Answer Before Benchmarking

Do not start with a vague question like "How many percent slower is Insight?". Turn it into measurable hypotheses:

1. Does enabling module spans increase p95 latency of cross-module calls?
2. Do event metrics noticeably affect throughput when publishing events at high rates?
3. How much do meter/time-series counts grow once all event types have been exercised?
4. How much CPU, allocation, or queue pressure does exporting traces to the Collector add?
5. Does Prometheus scraping noticeably raise CPU and response time on the management server?
6. Do startup time and readiness time change?
7. At the same business throughput, do error rate, heap, and GC change beyond budget?

Each question requires its own workload and measurement. Changing sampling, scrape interval, custom tags, and replica count simultaneously leaves you unable to tell which factor caused the difference.

## 3. Designing the Baseline and Variants

A valid comparison minimizes differences between runs. Use the exact same source revision and build/profile test variants with controlled dependency/configuration changes.

### 3.1. Recommended Test Matrix

| Variant | Configuration | Purpose |
| --- | --- | --- |
| A — Baseline | Application without Spring Modulith Insight; identical business logic and benchmark infrastructure | Initial performance baseline |
| B — Actuator control | Includes Spring Boot Actuator and the same metrics registry without Modulith observability enabled | Measure baseline cost of management/metrics infrastructure |
| C — Insight | Enables spring-modulith-starter-insight, chosen tracing bridge, and sampling policy | Measure overall Insight impact in application setup |
| D — Insight + scrape | Same as C, adding Prometheus scraping at the expected production interval | Measure impact with active scraper |
| E — Insight + export path | Same as C, exporting traces to a test/staging Collector over production-like network and exporter | Measure export and telemetry processing cost |

Not every project needs all five variants. If you only need to decide whether to enable Insight, A and C form the primary comparison; B, D, and E help explain where overhead comes from.

### 3.2. Keep Infrastructure Identical Between Baseline and Insight

When the goal is to isolate Modulith's share, hold these identical:

- JDK distribution/version and JVM flags.
- Spring Boot version and shared dependencies.
- CPU/memory quotas, container limits, and node type.
- Heap size, garbage collector, and container runtime.
- Database, broker, and dataset.
- Replica count and concurrency.
- Business code, listeners, transaction boundaries, and request mix.
- Shared HTTP client/server instrumentation if already present.

If the baseline lacks tracing infrastructure while the Insight variant adds a tracing bridge/exporter, the A–C comparison measures the combined cost of both changes. Document that clearly. To isolate Modulith instrumentation alone, keep the tracing bridge and exporter identical in both variants and toggle only Modulith observability between them.

### 3.3. Avoid Artificial Configurations

Do not disable sampling, exporters, or instrumentation using guessed properties. Use only configurations documented for your exact Spring Boot/Spring Modulith version.

To separate components for measurement, use clean build variants or explicit profiles:

- Actuator-only control.
- Modulith observability enabled.
- Modulith observability with production-like exporter/scrape.

Do not benchmark a profile wildly different from production and report its numbers as production overhead.

## 4. Defining Workloads for Each Overhead Type

Insight impacts multiple points. Build at least three focused workloads plus one end-to-end workload.

### 4.1. Workload A — Event Publication

Goal: measure event metrics impact when the application publishes many domain events.

Design:

1. Use the same event types and module distribution.
2. Invoke ApplicationEventPublisher.publishEvent() through the real execution path.
3. Keep listener and transaction logic identical.
4. Do not add custom tags in the initial measurement.
5. Measure event publications/second, publish path latency, CPU, and allocation.

With the two default counters, an initial estimate is:

```text
counter updates / second
  ≈ event publications / second × 2
```

This is an estimation model based on the two documented metrics, not a guarantee of internal operations across every version. Inspect actual meters and measure on the running workload.

### 4.2. Workload B — Cross-Module Calls

Goal: measure module entry span overhead.

Design:

1. Invoke Spring beans through module APIs.
2. Build a call chain across two or more modules.
3. Keep method bodies and call counts identical across variants.
4. Measure boundary method latency and overall request latency.
5. Count module invocations to compute overhead per request.

Ensure the benchmark genuinely traverses Spring-managed components belonging to module APIs. Directly calling an object instantiated with new or calling internal methods without crossing instrumented boundaries may not produce the same spans.

### 4.3. Workload C — Management Endpoints and Scraping

Goal: measure overhead incurred only when endpoints are called.

Measure separately:

- /actuator/modulith.
- /actuator/metrics.
- /actuator/metrics/module.events.published.
- /actuator/prometheus.

For each endpoint, record response bytes, p50/p95 latency, request rate, and CPU during scraping. Do not mix management traffic into business endpoint latency if you want to measure the request path cleanly.

### 4.4. Workload D — End-to-End

Run a production-like flow, for example:

```text
POST /orders
  -> orders.CheckoutService
  -> pricing.QuoteService
  -> payments.PaymentService
  -> publish OrderPlaced
  -> inventory.OrderPlacedListener
```

Measure overall throughput and latency while confirming module spans and event counters appear. This workload shows combined impact in a realistic flow; workloads A/B/C explain the breakdown.

## 5. Preparing the Insight Configuration

Example Gradle dependency:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

Dependency versions should be managed by a Spring Modulith BOM/dependency management compatible with your project's Spring Boot version.

If using Prometheus, add the registry:

```groovy
dependencies {
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

If trace export is required, add the tracing bridge and exporter matching your chosen stack. The Insight starter does not automatically add every exporter or pick a backend.

### 5.1. Keep Sampling Identical Across Runs

In Spring Boot, sampling probability is typically configured via:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
```

Current Spring Boot defaults to sampling 10% of requests. Still, inspect your project's effective configuration and document the active sampler. If variant A generates no module spans while C does, the delta includes recording/export overhead for the sampled traces.

Never compare a trace-free baseline against Insight at 100% sampling and claim that exact overhead ratio will occur in production at 10% sampling.

### 5.2. Keep the Exporter and Collector Stable

When measuring export overhead:

- Use the same Collector version/configuration across runs.
- Run the Collector on stable infrastructure, ideally separate from the application process.
- Record endpoint, protocol, TLS, compression, batching, and retry settings.
- Monitor exporter queue, send failures, and Collector CPU/memory.
- Never change the backend or network path between two runs.

To measure exporter-attributable cost, you can compare the same instrumentation/sampling with and without the exporter path configured, explicitly noting these are two different telemetry configurations. Do not present that delta as pure module span cost.

## 6. Controlled Benchmarking Process

### 6.1. Standardize the Environment

Before each run, record:

| Item | Value to Record |
| --- | --- |
| Git revision | Source commit SHA |
| Build variant | Baseline, Actuator-only, Insight, Insight + scrape/export |
| JDK/JVM | Vendor, version, flags |
| Spring Boot | Version |
| Spring Modulith | Version |
| Micrometer/tracing bridge | Version |
| CPU/memory | Container limits and host/node |
| Heap/GC | Heap min/max, collector |
| Dependencies | Database, broker, registry, exporter |
| Workload | Request/event mix, rate, concurrency, duration |
| Sampling | Sampler, probability, and parent behavior |
| Scrape | Interval, targets, and series count |

Do not share a single Collector process that is already warmed or overloaded by other workloads across benchmark runs.

### 6.2. Warm-up

The JVM needs time to warm up JIT compilation, caches, connection pools, and the Micrometer registry. Each run should have:

1. A clean startup.
2. Enough warm-up load for JIT and connection pools to stabilize.
3. The main measurement window.
4. Cool-down or draining of in-flight requests.

Never include startup/warm-up numbers in steady-state performance.

### 6.3. Use a Steady Arrival Rate

For HTTP load testing, prefer an arrival-rate/open-workload model when the goal is holding incoming request volume steady. When the server slows down, closed-loop clients throttle their own send rate and mask throughput degradation.

Specify:

- Target requests/second.
- Virtual users or concurrency.
- Timeout.
- Ramp-up.
- Duration.
- Error threshold.

With k6, you can start with the constant-arrival-rate executor; with Gatling, use an appropriate injection profile. Exact settings must reflect your application's capacity tests.

### 6.4. Repeat and Alternate Order

Run each variant multiple times—for example, at least five post-warm-up runs. Alternate or randomize run order to reduce bias from CPU thermals, caches, noisy neighbors, or backend drift.

Compare medians and percentiles across runs. If the difference is smaller than run-to-run variance, you do not have enough evidence to attribute it to Insight.

## 7. Metrics to Collect

### 7.1. Business Performance

| Metric | Meaning |
| --- | --- |
| Throughput | Requests/events processed per second |
| p50 latency | Typical latency |
| p95 latency | Latency of slower requests |
| p99 latency | Tail latency, sensitive to pauses and contention |
| Error rate | Percentage of failed requests/events |
| Queue/consumer lag | Impact on async flows if applicable |

Do not look only at average latency. Insight may have minimal effect on the mean yet a clearer effect at p99 when allocations, contention, or export pressure occur.

### 7.2. JVM and Process

Collect:

- Process CPU usage.
- Heap used/committed.
- Allocation rate.
- GC count and pause duration.
- Thread count and executor queues.
- Class loading and JIT compilation when measuring startup.
- Container CPU throttling and memory pressure.

Spring Boot Actuator/Micrometer provides JVM, process, system, and application metrics when the corresponding registries/instrumentation are configured. Use the same measurement sources across all variants.

### 7.3. Observability Overhead

Record separately:

- Meter count and active time series.
- Event counter rate.
- Module spans created/recorded/exported.
- Trace sampling probability.
- Export queue size and dropped spans.
- Export duration/send failures.
- /actuator/prometheus response bytes and duration.
- /actuator/modulith response bytes and duration.
- Prometheus scrape duration and samples ingested.

Do not use the count of traces found in the backend as the exact invocation count when sampling is enabled.

## 8. Measuring Startup and Readiness

Because Insight adds dependencies and auto-configuration, startup/ready times must also be checked.

Spring Boot publishes application startup metrics:

- application.started.time: time from startup initiation until the application context has started.
- application.ready.time: time until the application is ready to service requests.

Compare these two meters between baseline and Insight on the same JVM/infrastructure. Additionally, record wall-clock time from process start to readiness probe success to capture real deployment startup behavior.

Do not look only at application.started.time: an instance may finish starting its context while still running startup tasks or not yet passing readiness to receive traffic.

## 9. Isolating Each Source of Overhead

### 9.1. Module Spans

Measure cross-module API calls with identical invocation counts. Compare:

- Boundary method latency.
- Request p95/p99.
- CPU and allocation.
- Spans recorded/exported.

Impact can depend on boundary calls per request. A request crossing 20 module APIs can create many more spans than a request crossing a single boundary.

### 9.2. Event Metrics

Measure an event-publishing workload with an identical event type distribution. Compare:

- Event publications/second.
- Publish path latency.
- CPU/allocation.
- Meter/series count after all event types have occurred.

The two default counters can be updated per event publication. Raising event rate increases counter updates, yet does not necessarily increase cardinality if meter names and tag sets stay fixed.

### 9.3. Actuator Management Endpoints

Call endpoints at a controlled rate separate from business load:

| Endpoint | What It Measures |
| --- | --- |
| /actuator/modulith | Cost to build/serialize the module graph response |
| /actuator/metrics | Cost to list meters |
| /actuator/metrics/module.events.published | Cost to read a specific meter |
| /actuator/prometheus | Cost to render exposition format and payload |

Do not hammer /actuator/modulith continuously to simulate business traffic. This endpoint is meant for architecture inspection or management tooling, not the business hot path.

### 9.4. Exporter and Collector

Compare with the same number of recorded spans:

- Exporter disabled / no external export path (if your stack configuration allows).
- Exporter enabled toward a stable Collector.
- Collector forwarding to a real backend.

Measure application CPU, allocation, queues, send failures, Collector CPU/memory, and backend ingestion. Measuring only application response time while ignoring the Collector can hide where the cost shifted.

## 10. Benchmark Results Table

Use this table to record real measurements; never fill in estimates in place of measurements:

| Metric | Baseline | Actuator-only | Insight | Insight + scrape/export |
| --- | ---: | ---: | ---: | ---: |
| Throughput (req/s) | — | — | — | — |
| p50 latency (ms) | — | — | — | — |
| p95 latency (ms) | — | — | — | — |
| p99 latency (ms) | — | — | — | — |
| Error rate (%) | — | — | — | — |
| CPU (%) | — | — | — | — |
| Heap used (MB) | — | — | — | — |
| Allocation (MB/s) | — | — | — | — |
| GC pause (ms/min) | — | — | — | — |
| Startup time (s) | — | — | — | — |
| Ready time (s) | — | — | — | — |
| Active time series | — | — | — | — |
| Prometheus payload (KB) | — | — | — | — |
| Export failures | — | — | — | — |

### 10.1. Computing Percentage Overhead

For metrics where higher values are worse, such as latency or CPU:

```text
overhead (%) = (Insight - Baseline) / Baseline × 100
```

For throughput, good/bad direction is reversed:

```text
throughput change (%) = (Insight - Baseline) / Baseline × 100
```

For example, if baseline p95 is 100 ms and Insight is 104 ms:

```text
(104 - 100) / 100 × 100 = 4% p95 latency increase
```

This is a calculation example, not a benchmark result from a specific application.

### 10.2. Reading Results Across the Distribution

If p50 stays nearly unchanged while p99 rises:

- Check allocation spikes and GC pauses.
- Check export batches or queue contention.
- Check CPU throttling and thread pool saturation.
- Check module span counts on slow requests.

If throughput drops while latency stays flat, the load generator, CPU quota, or concurrency may be capping load. Do not blame Insight when the workload failed to sustain the target arrival rate.

## 11. Appropriate Measurement Tools

### 11.1. Load Generators

- k6: well suited for HTTP arrival-rate profiles and repeatable API scenarios.
- Gatling: well suited for multi-step workloads, data distributions, and concurrency.
- wrk/wrk2: well suited for simple HTTP benchmarks; pay attention to open-loop/constant-rate behavior.
- Integration tests: well suited for measuring event publications and module boundaries inside the application.

Keep scripts, datasets, and target rates identical across builds.

### 11.2. JVM Profiling

**Java Flight Recorder (JFR)** helps inspect:

- CPU samples and hot methods.
- Allocations by class/call path.
- Garbage collection and pauses.
- Thread park/lock contention.
- Socket/file I/O and thread activity.

Run JFR with identical settings for baseline and Insight. Use a sufficiently long profiling window and compare on the same workload. JFR has its own overhead, so either enable it in both variants or run a separate profiling pass outside the main latency run.

### 11.3. Micrometer and Actuator

Use the exact same meter registry across all variants to gather JVM/process metrics. When exposing endpoints, limit the list to what is needed:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus,modulith
```

The metrics and prometheus endpoints require the appropriate registry/exposure. The modulith endpoint requires Insight or Spring Modulith's Actuator dependency.

### 11.4. Using JMH in the Right Scope

JMH is suited for measuring a small operation, such as comparing registry counter updates under thread contention. It does not replace full-application benchmarks because it omits real event dispatch, transactions, module proxies, exporters, and networking.

If using JMH, record fork count, warmup iterations, measurement iterations, thread count, and registry implementation. Treat JMH results as supplementary data explaining hot paths, never as the sole criterion for enabling Insight.

## 12. Acceptance Criteria Before Enabling in Production

Set thresholds based on service SLOs and budgets. Example criteria structure:

| Item | Acceptance Condition |
| --- | --- |
| Business latency | p95/p99 stays within SLO and increase does not exceed approved budget |
| Throughput | Meets target arrival rate with error rate within threshold |
| CPU | Retains headroom for peak traffic and bursts |
| Memory/GC | Heap, allocation, and pauses stay within pressure thresholds |
| Startup/readiness | Ready time still meets rollout/startup budget |
| Metrics cardinality | Active series and scrape payload within budget |
| Trace export | Queue does not grow continuously; dropped/send-failed spans within threshold |
| Actuator | Management endpoints respond within monitoring timeout |
| Correctness | Event metrics, module spans, and module graph reflect truth |

Do not impose one fixed overhead threshold across every service. An API with a tight p99 SLO needs a different budget than a batch worker. Define thresholds before benchmarking to avoid moving goalposts after seeing results.

## 13. Optimizing When Overhead Exceeds Budget

### 13.1. Check Boundary Call Counts

If a single request produces too many module spans:

- Check whether module APIs are called repeatedly inside loops.
- Inspect the dependency graph and call patterns.
- Measure spans/request per operation.
- Change instrumentation only after confirming which boundaries carry diagnostic value.

Do not remove a module boundary solely to trim span counts if that boundary is architecturally meaningful or needed for debugging.

### 13.2. Control Event Metric Cardinality

- Keep module/event tags bounded.
- Never add order ID, customer ID, request ID, or email as tags.
- Only add normalized enums/value groups.
- Measure active series after exercising all event types.

High counter increment rate does not inherently cause high cardinality; dynamic tag sets are what inflate series counts.

### 13.3. Tune Sampling with Evidence

If trace recording/export creates heavy load:

- Inspect sampling probability and the parent-based sampler.
- Weigh retained trace ratio against investigation needs.
- Retain error/slow traces via tail sampling if your Collector architecture supports it with adequate capacity.
- Measure ingress load, queues, and backend storage after changes.

Sampling affects traces; it does not reduce event metrics counters. Never lower sampling to fix a cardinality issue caused by dynamic metric tags.

### 13.4. Optimize Scraping and the Exporter

- Choose a scrape interval aligned with required detection latency.
- Cut series count by fixing tag schemas at the source.
- Check response size and scrape duration.
- Tune batch/queue settings after measuring throughput and memory.
- Place the Collector close to workloads when network latency is significant.

Do not grow queues unboundedly to hide an under-provisioned backend.

### 13.5. Expose Only Needed Endpoints

Management endpoints should only be scraped/called purposefully. Avoid polling the module graph or metrics endpoints at unnecessarily high frequencies. Use dedicated health probes for orchestrators and separate scrape intervals for monitoring.

## 14. Phased Rollout

1. **Baseline:** run pre-Insight benchmarks and save results.
2. **Canary:** enable Insight on a subset of instances or staging with equivalent traffic.
3. **Compare:** compare throughput, latency, CPU, memory, GC, series, and export metrics.
4. **Inspect:** confirm module spans and event counters are useful with no abnormal tag cardinality.
5. **Tune:** adjust sampling, exporter, scraping, and instrumentation from data.
6. **Expand:** widen rollout once all acceptance criteria pass.
7. **Rollback:** revert to the prior dependency/config version if SLOs or resource budgets are exceeded.

During rolling deployments, compare canary and baseline concurrently whenever possible. Traffic mix, campaigns, or downstream degradation can skew before/after numbers even when Insight is unchanged.

## 15. Diagnostic Results Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| p95 rises on cross-module workloads | Module span creation, proxy/interceptor, or allocation | JFR hot methods, spans/request, boundary latency |
| Event publish throughput drops | Counter updates, meter lookup, or registry contention | Event-only workload, CPU profile, meter count |
| CPU spikes during Prometheus scrapes | Many series or large render payload | Response bytes, scrape rate, active series |
| Heap grows after enabling Insight | Growing meters/tag sets, exporter queue, or trace buffers | Heap histogram, meter count, queue metrics |
| p99 spikes on export intervals | Batch export, network, or Collector backpressure | JFR I/O, exporter duration/queue, Collector logs |
| Slow startup/readiness | Added auto-configuration/dependencies or startup instrumentation | application.started.time, application.ready.time, startup logs |
| Metrics rise yet trace count is low | Low sampling or exporter drops | Sampling config, sampled spans, send failures |
| Trace volume rises while event metrics stay flat | Sampling/export policy changed; event volume unchanged | Separate trace pipeline from counter rate |
| /actuator/modulith slow while business latency stays steady | Management endpoint response/render cost | Measure endpoint separately from business requests |
| Active series grow rapidly | High-cardinality custom tag | Inspect tag values and customizer |

## 16. Self-Check Exercises

**Question 1.** Where can Insight add overhead in an application? Which point does not execute on every business request?

**Question 2.** Why must baseline and Insight use the same JDK, heap, CPU quota, database, and workload?

**Question 3.** You need to measure event metrics. Why should you create a dedicated event-publishing workload instead of relying solely on an aggregate HTTP endpoint?

**Question 4.** A request calls across 12 module APIs. Why can module span count affect latency differently from a request crossing one module boundary?

**Question 5.** Prometheus scraping increases from 15 seconds to 5 seconds. Does this increase counter increments inside the application? Which costs change?

**Question 6.** JFR shows higher allocation while p50 is unchanged and p99 increases. Which signals should you inspect?

**Question 7.** Sampling is lowered from 10% to 1%; do event metric counters drop as well?

**Question 8.** Why can't a JMH microbenchmark of Counter.increment() alone determine Insight's overall overhead?

### Answer Key

1. Module spans occur when calls cross instrumented module APIs; event counters increment on event publication; Actuator renders when management endpoints are called; scraping/export runs on pipeline schedules. The module graph endpoint does not run on every business request.
2. To minimize confounding variables and attribute differences accurately to the component under test.
3. Because HTTP flows also involve databases, transactions, listeners, and multiple module calls; an event-only workload isolates counter updates from other costs.
4. More boundary calls create more spans, increasing context/span creation, recording, and export work; total overhead depends on call count and sampling.
5. No. Event counters still increment per event publication. More frequent scraping increases rendering, network traffic, samples/second, and backend ingestion.
6. Check allocation hot spots, GC pauses, exporter batching, queues, CPU throttling, and spans/request.
7. No. Trace sampling controls which spans are recorded/exported; event counters are independent of sampling.
8. JMH does not simulate Spring proxies, event dispatch, transactions, context propagation, scraping, exporters, and the Collector.

## 17. Benchmark and Production Rollout Checklist

- [ ] Recorded source revision, JDK, Spring Boot, Spring Modulith, and Micrometer versions.
- [ ] Built baseline and Insight variants on identical business code.
- [ ] Kept CPU/memory quotas, heap, GC, database, and dataset identical.
- [ ] Separated event publication workload from cross-module invocation workload.
- [ ] Measured Actuator endpoints and Prometheus scraping independently.
- [ ] Measured exporter/Collector path with reproducible configuration.
- [ ] Warmed up the JVM and executed multiple runs.
- [ ] Maintained target arrival rate and recorded error rate.
- [ ] Collected throughput, p50/p95/p99, CPU, allocation, GC, and ready time.
- [ ] Recorded meter count, active series, scrape payload, and export failures.
- [ ] Kept sampling policy identical or explicitly documented differences between variants.
- [ ] Verified event metrics are not confused with trace sampling.
- [ ] Defined acceptance criteria before inspecting results.
- [ ] Prepared canary, rollback plan, and designated owner.

## 18. Key Takeaways

Measuring Insight overhead requires separating three cost groups: **in-path business instrumentation, management/scraping, and the export/backend pipeline**. Module spans occur when calls cross instrumented module APIs; event counters increment when events are published; Actuator endpoints and Prometheus scrapes add load only when invoked.

Compare baseline against Insight using identical source code, JVM, infrastructure, and workloads. Measure event publication, cross-module invocations, management endpoints, and end-to-end flows separately; collect throughput, p95/p99, CPU, allocation, GC, startup/readiness, series count, and exporter queues. Hold sampling/scrape policies steady, run multiple iterations, and set acceptance criteria before rollout. Only tune instrumentation, tags, sampling, or scraping after identifying the true overhead source from data.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, module entry spans, event metrics, and customizers.
- [Spring Modulith — Appendix: Modules](https://docs.spring.io/spring-modulith/reference/appendix.html): components pulled in by the Insight starter.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registry, JVM/process metrics, and metrics endpoints.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Observation pipeline and instrumentation configuration.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): Observations producing metrics and spans.
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): meter types, registries, and tag/cardinality concepts.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/): recording and analyzing JVM behavior.
- [k6 — Constant Arrival Rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): generating workloads with a steady arrival rate.
