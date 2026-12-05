# Measuring the Overhead of Additional Instrumentation

## 1. Why Must We Measure the Cost of Instrumentation?

Instrumentation gives visibility into a Spring AI application: which retrieval path a request took, which model was called, which tool failed, how long an evaluator took, and how token usage shifted. Yet every observation, span, metric, log, and export consumes resources.

A new span may require reading a clock, allocating objects, attaching attributes, maintaining context, writing to a processor queue, and serializing on export. A new metric label can spawn thousands of time series. A custom observation placed inside a per-token loop can generate far more spans than a single span at the model-operation level.

The lesson **“Measuring the Overhead of Additional Instrumentation”** belongs to the **Custom Observability** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. This module covers evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and testing RAG/tool calling; while tracking metrics, traces, cost, and latency to pinpoint causes of degradation across prompt, model, and pipeline versions.

The goal is to measure the overhead introduced by instrumentation itself, isolate it from model/provider latency, pick sensible instrumentation boundaries, and set an overhead budget before rolling out broadly.

## 2. What Does Instrumentation Overhead Consist Of?

Do not measure only the time spent calling an instrumentation API. Overhead shows up across multiple dimensions:

| Cost category | Components | Symptoms |
| --- | --- | --- |
| CPU | Creating observations/spans, clock reads, context handling, serialization | Higher CPU, lower throughput |
| Allocation | Spans, events, attribute maps, strings, batch objects | Higher allocation rate and GC pressure |
| Threading | Queues, context propagation, exporter workers | Thread contention, scheduling delays |
| Network | OTLP export, TLS, HTTP/gRPC, payloads | Higher egress and network latency |
| Memory | SDK queues, Collector queues, registry series | Higher heap/direct memory |
| Storage | Logs, trace indexes, metric series, retention | Higher ingestion/storage costs |
| Cardinality | High-uniqueness labels/tags | Rapid time-series and index growth |
| Latency | Synchronous handlers/exports or lock contention | Higher p95/p99 request latency |

Instrumentation might increase allocations without noticeably raising p95 if exporting is asynchronous and heap has headroom. Conversely, a single slow synchronous handler can spike request latency even when span counts are tiny.

Therefore, evaluation must measure multiple dimensions together: latency, throughput, CPU, allocation, GC, memory, network, queues, and data received by the backend.

## 3. Distinguishing Observation Creation Cost from Export Cost

To see where overhead comes from, split the pipeline into test modes:

| Mode | Instrumentation | Export | Purpose |
| --- | --- | --- | --- |
| A. Baseline | Custom instrumentation disabled | None | Reference baseline |
| B. Local recording | Observations/spans created | Not sent externally or sent to an in-memory test exporter | Measure creation and recording cost |
| C. Async export | Spans created and sent via SDK exporter | Queue/worker active, excluding full backend impact | Measure application-side export cost |
| D. Full pipeline | SDK + Collector + backend | Complete data path | Measure real-world cost and capacity |
| E. Sampling | Full instrumentation, exporting only selected ratio | Sampling policy active | Measure trade-off between coverage and overhead |

Every mode must preserve identical business logic and workloads. If Mode A skips business processing or alters the model call, the comparison no longer measures instrumentation overhead.

When comparing, check whether the SDK still creates spans that the sampler drops before export, or skips creating spans altogether. The two cases have different costs.

## 4. Designing a Controlled Benchmark

A sound benchmark holds other factors constant:

1. Use the exact same application build, JVM flags, JDK, CPU/memory limits, and dataset.
2. Use the same model/provider profile, or a fixed-latency mock provider when isolating instrumentation overhead.
3. Keep request mix, concurrency, payload sizes, and retrieval/tool call counts identical.
4. Warm up the JVM so JIT compilation and caches do not skew numbers.
5. Run baseline and instrumented modes in alternating or randomized order to reduce thermal/background-load bias.
6. Repeat across multiple runs and report medians and percentiles instead of a single run.
7. Measure both steady state and traffic bursts.
8. Separate tests with an exporter/backend from tests isolating the SDK.
9. Record application, instrumentation, SDK, Collector, and sampling policy versions.
10. Never change prompts, models, retrieval, or rubrics inside the same benchmark.

Run at least three workload profiles:

- **Light path:** short request, few spans, minimal context.
- **Typical path:** RAG with embedding, vector search, generation, and one evaluator.
- **Heavy path:** long context, many retrieved documents, tool calls, and evaluation.

Instrumentation that looks nearly free on the light path may cause substantial allocation on the heavy path.

## 5. Choosing Representative Workloads for Spring AI

For this module, workloads should cover common operations:

| Operation | Component to instrument | Variables to hold constant |
| --- | --- | --- |
| Chat generation | ChatModel observation | Model, prompt, token limit |
| Embedding | EmbeddingModel observation | Input count, dimensions, batch size |
| Retrieval | VectorStore/custom retriever | Index, top-k, filters |
| Tool calling | Tool selection/execution | Tool schema, response size |
| Evaluation | Relevancy/FactChecking evaluator | Rubric, judge model, dataset |
| Result persistence | Database operation | Schema, transaction, indexes |
| Streaming | Stream lifecycle | Token count, first-token latency, cancellation rate |

With a live provider, model latency and network jitter can mask microseconds or milliseconds of instrumentation overhead. To measure instrumentation code cost, use a fake/mock model with deterministic latency; then run an integration benchmark with a real provider to assess end-to-end impact.

Never draw final production overhead conclusions solely from a mock provider. Mocks isolate code cost; the full pipeline reveals end-to-end impact.

## 6. Metrics to Collect

### Latency and Throughput

- request p50, p95, p99;
- time-to-first-token and stream duration;
- throughput in requests/second;
- model/retrieval/evaluator durations;
- queue wait and exporter duration.

### CPU and Memory

- process CPU and container CPU;
- heap used/committed;
- allocation bytes/second or bytes/request;
- GC count, pause times, and allocation pressure;
- direct buffers/native memory;
- thread counts and thread contention.

### Telemetry Pipeline

- spans created/second;
- spans exported/second;
- events/attributes per span;
- average serialized span size;
- SDK queue utilization and dropped spans;
- Collector accepted/refused/sent/failed counts;
- backend ingest latency.

### Storage and Network Cost

- outbound bytes/second;
- export requests/second;
- metric series count;
- log/trace ingestion volume;
- backend storage growth and retention cost.

No single metric captures all instrumentation overhead. For example, more exported spans might reflect higher request volume rather than heavier per-request instrumentation. Always normalize per request or per operation.

## 7. Overhead Formulas

For metrics where higher values are worse (latency, CPU, allocation):

```text
relative_overhead_percent =
    (instrumented_value - baseline_value)
    / baseline_value
    × 100
```

For throughput, where higher is better, measure the drop:

```text
throughput_drop_percent =
    (baseline_throughput - instrumented_throughput)
    / baseline_throughput
    × 100
```

Example:

| Metric | Baseline | Instrumented | Change |
| --- | ---: | ---: | ---: |
| API p95 | 180 ms | 188 ms | +4.44% |
| CPU | 42% | 45% | +7.14% |
| Allocation/request | 120 KB | 132 KB | +10% |
| Throughput | 500 req/s | 490 req/s | -2% |
| GC pause p99 | 8 ms | 9 ms | +12.5% |

These numbers are illustrative. For latency, report both the absolute delta (8 ms) and the relative delta (4.44%). When the baseline is near 0, percentages can mislead; rely on absolute deltas and appropriate percentiles.

Never add CPU, latency, and allocation overhead percentages into a single combined number. They have different units and different operational impacts.

## 8. Measuring Overhead at Request Level and Operation Level

Measuring only the overall API shows user impact, but does not identify which custom observation is expensive.

Break down a request:

```mermaid
flowchart TD
    A["HTTP request"] --> B["RAG orchestration"]
    B --> C["Embedding"]
    B --> D["Vector search"]
    B --> E["Generation"]
    B --> F["Evaluation enqueue"]
    F --> G["Judge worker"]
    G --> H["Result persistence"]
    A --> I["Request-level observation"]
    C --> J["Operation observations"]
    D --> J
    E --> J
    G --> J
    H --> J
```

Measure spans per request, attributes per span, and payload bytes. If a request creates 60 spans for just 6 business operations, check for duplicate instrumentation or overly granular spans.

Do not instrument individual getters, individual tokens, or tight loops without a clear investigative goal. Spans should represent meaningful operations long enough to analyze.

## 9. Custom Observations in Spring

Spring Boot usually provides an `ObservationRegistry` configured via auto-configuration. You can inject this registry to create custom observations for operations not yet fully instrumented by the framework or provider.

Example instrumenting a retrieval step:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class InstrumentedRetriever {

    private final ObservationRegistry observationRegistry;
    private final VectorSearchService vectorSearchService;

    public InstrumentedRetriever(
            ObservationRegistry observationRegistry,
            VectorSearchService vectorSearchService) {
        this.observationRegistry = observationRegistry;
        this.vectorSearchService = vectorSearchService;
    }

    public SearchResult search(SearchRequest request) {
        Observation observation = Observation
                .createNotStarted("app.ai.retrieval", observationRegistry)
                .lowCardinalityKeyValue("retriever", "knowledge-base");

        observation.start();
        try (Observation.Scope scope = observation.openScope()) {
            return vectorSearchService.search(request);
        }
        finally {
            observation.stop();
        }
    }
}
```

This is an illustrative example. Service names and `SearchRequest`/`SearchResult` are application types. Only create a custom observation if the operation is not already auto-instrumented or if you need a meaningful business boundary. If the framework already emits a span for the same operation, adding another span duplicates trace data and increases cost.

Never attach questions, prompts, document content, user IDs, or request IDs to low-cardinality keys. Only add metadata with a small, controlled set of values.

## 10. Choosing Sensible Span Granularity

Spans that are too coarse lack investigative detail; spans that are too fine inflate volume and cost.

| Instrumentation level | Example | Recommendation |
| --- | --- | --- |
| Request | Chat or RAG API request | Recommended |
| Model operation | ChatModel call, embedding call | Recommended |
| Retrieval operation | Vector search, reranking | Recommended if useful for analysis |
| Tool execution | Tool call with distinct latency/failures | Recommended |
| Evaluation job | Judge call, result persistence | Recommended |
| Per token | One span per streaming token | Avoid in most systems |
| Per attribute access | Span for a tiny getter | Do not do |
| Per document | Span per document when top-k is large | Only for special debugging |

For streaming, use one span for the generation/stream lifecycle and metrics for token count, time-to-first-token, and cancellation. Do not create a span for every token unless you have a specialized diagnostic need.

## 11. Cardinality Is Also a Form of Overhead

Metric labels with large value sets create many time series. For example, tagging `model` with a few model profiles has low cardinality; tagging `request_id` creates a new value on every request.

| Attribute/tag | Appropriate place | Notes |
| --- | --- | --- |
| provider | Metric + span | Small value set |
| model_profile | Metric + span | Controlled aliases |
| operation | Metric + span | Finite operation set |
| outcome | Metric + span | success/error/timeout |
| prompt_version | Span/result store | Metric label only if version set is bounded |
| trace_id | Trace/log | Never a metric label |
| request_id | Log/result store | Never a metric label |
| document_id | Trace or secured result reference | Avoid as metric label |
| Prompt/response text | Do not store by default | Sensitive, large payload |

Rising cardinality increases registry memory, scrape payload sizes, ingestion CPU, and storage index size. Overhead can appear in Prometheus or the backend even when application CPU barely changes.

## 12. Measuring Exporter Cost Separately

An exporter may run asynchronously, yet it is not free. It consumes worker threads, queues, serialization, compression, TLS, and network bandwidth.

Design layered measurements:

1. Create spans using an in-memory exporter.
2. Enable the OTLP exporter against a local Collector.
3. Enable batch processors and queues configured near production settings.
4. Send from Collector to a real or staging backend.
5. Compare CPU, allocation, queue wait, export duration, network bytes, and drops.

If enabling the exporter spikes request p95, check for synchronous processors/handlers, `forceFlush` on the request path, lock contention, or queue backpressure.

Never call `forceFlush` after every request. Frequent flushing defeats batching and drives up network overhead. Rely on lifecycle shutdown or flush hooks designed for batch boundaries.

## 13. Sampling: Reducing Cost While Keeping Coverage

Sampling reduces exported trace volume, though it does not necessarily eliminate all instrumentation cost. Head samplers usually decide early at trace creation; the SDK still performs context handling and sampler checks.

Options:

- **Always-on:** suitable for local/testing or low traffic.
- **Parent-based ratio:** preserves the parent trace's sampling decision and samples a fraction of new traces.
- **Tail sampling:** the Collector decides whether to keep a trace after observing its spans; requires memory and wait time to buffer full traces.
- **Error/latency-biased policy:** prioritizes error or slow traces when supported by the pipeline.
- **Evaluation sampling:** selects a subset of requests for judging; this is evaluation workload sampling, distinct from trace sampling.

Do not use trace sampling to throttle evaluation jobs when their goals differ. A request whose trace is unsampled may still need to be scored by an evaluator, and vice versa.

Measure coverage and overhead together across multiple sampling rates, such as 100%, 25%, 10%, and 1%. Verify that rare errors are still captured frequently enough for investigation.

## 14. Separating Instrumentation Overhead from Model Latency

Model providers usually dominate total request latency. Measuring end-to-end without decomposing spans can hide instrumentation overhead.

Example:

- generation latency: 1,200 ms;
- retrieval: 90 ms;
- custom instrumentation and local processing: 2 ms;
- async export: 4 ms CPU on an off-request-path worker.

Looking only at 1,292 ms total latency makes the instrumentation share hard to spot. Use a controlled mock model with steady latency, or compare modes on the exact same workload to measure the delta.

Conversely, never ignore overhead at high throughput. Adding 0.1 ms per span looks tiny on one request, yet becomes significant CPU at thousands of requests per second.

## 15. Using JFR and Profilers to Find Allocation and CPU Hotspots

Java Flight Recorder (JFR) captures CPU samples, allocations, GC, lock contention, thread parks, and socket activity.

Workflow:

1. Run the baseline workload.
2. Capture a JFR recording over the benchmark window.
3. Enable custom instrumentation and rerun the exact same workload.
4. Compare stack traces appearing in observation handlers, span processors, attribute encoding, exporters, and serialization.
5. Spot increased allocations in maps, lists, strings, and byte buffers.
6. Inspect lock contention and thread scheduling.
7. Confirm findings with a repeat run.

Profilers add their own overhead. Use identical profiling settings for baseline and instrumented runs, or run an unprofiled pass to confirm final numbers. Never compare profiled numbers against unprofiled numbers as equivalent measurements.

JFR excels at locating resource hotspots; it does not replace an end-to-end load test.

## 16. Microbenchmarks and Load Tests Answer Different Questions

| Method | Answers | Limitations |
| --- | --- | --- |
| JMH microbenchmark | How many ns/op and allocations/op does creating an observation/attribute cost? | Does not represent a full Spring request |
| Integration test | Are observations/spans created and exported properly? | Insufficient load to measure p99 |
| Load test | How do throughput, latency, and CPU shift under load? | Hard to isolate individual methods |
| Soak test | Do queues, memory, and storage leak or grow over time? | Time-consuming to run |
| Production canary | What is the overhead on live traffic? | Requires safe rollout and rollback |

Use JMH for pure code paths like creating observations or building attribute maps. Use load tests to decide whether instrumentation is safe to deploy to a live service.

Never benchmark tiny methods using a naive hand-written loop; JIT optimizations, dead-code elimination, and constant folding will skew the numbers. Use an appropriate harness for microbenchmarks.

## 17. Example Controlled Benchmark Table

Suppose we run the same 200 req/s workload for 20 minutes with a 5-minute warm-up and 3 repetitions. Illustrative results:

| Mode | API p95 | CPU | Allocation/request | Spans/request | Export drops |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 210 ms | 38% | 105 KB | 0 | 0 |
| Local recording | 212 ms | 39% | 116 KB | 8 | 0 |
| Async OTLP | 214 ms | 41% | 121 KB | 8 | 0 |
| Full Collector | 216 ms | 42% | 121 KB | 8 | 0 |
| Full + 10% sampling | 212 ms | 39% | 113 KB | 8 created / ~0.8 exported | 0 |

These figures are hypothetical to illustrate reading the table. Clarify whether `Spans/request` counts created or exported spans; under sampling, those two numbers differ.

If API p95 increases by 6 ms while the SLO still has 100 ms of headroom, the overhead may be acceptable; however, CPU and allocation must still be checked under peak load and soak testing. Never decide from a single table alone.

## 18. Setting an Instrumentation Budget

A team can define an internal budget for instrumentation:

| Indicator | Example internal budget |
| --- | --- |
| API p95 regression | No more than 2–3% on standard workload |
| CPU increase | No more than 5% relative |
| Allocation/request | No more than 10% increase without clear benefit |
| Dropped spans | Within defined budget, ideally 0 under normal load |
| Queue utilization | Must not grow continuously in steady state |
| Telemetry delivery freshness | Within operational window |
| Cardinality | Within agreed backend limits |

These are examples, not universal standards. Budgets must derive from your existing SLOs, capacity headroom, backend costs, and the diagnostic value instrumentation provides.

A custom span can be worth its cost if it helps diagnose hard-to-reproduce production bugs. Conversely, dozens of attributes that nobody queries or uses can be removed.

## 19. Analyzing Overhead Across Dimensions

When numbers regress, diagnose by symptom:

| Symptom | Likely cause | Investigation path |
| --- | --- | --- |
| CPU rises, latency stays flat | Serialization/attribute processing | JFR CPU profile |
| Allocation and GC rise | Excessive spans/events/strings | JFR allocations, span count |
| p99 spikes sharply | Synchronous handler or contention | Thread/lock profile |
| Queue grows | Exporter slower than producer | Export throughput, backend latency |
| Drops rise | Queue capacity or backend outage | SDK/Collector queues |
| Backend cost rises | Cardinality or large payloads | Series count, bytes/span |
| Only heavy RAG slows down | Oversized context/attributes | Payload size and operation counts |
| Streaming slows down | Per-token instrumentation or blocking | Stream lifecycle/profile |
| Metrics endpoint heavy | Too many meters/series | Registry size, scrape payload |

Always check request counts and operation counts. If traffic doubles, doubled CPU is not necessarily an instrumentation regression.

## 20. Illustrative Dashboards and PromQL

The metric names below are examples defined by an application or exporter. Substitute names matching your actual registry.

**Process CPU:**

```promql
avg_over_time(process_cpu_usage[5m])
```

**API p95:**

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

**Allocation rate (if JVM allocation metrics are available):**

```promql
rate(jvm_gc_memory_allocated_bytes_total[5m])
```

**Collector failed span exports** (series name depends on version):

```promql
sum(rate(otelcol_exporter_send_failed_spans[5m]))
```

**Spans per request** (if the app exposes the corresponding metric):

```promql
sum(rate(app_ai_spans_created_total[5m]))
/
clamp_min(sum(rate(http_server_requests_seconds_count[5m])), 1)
```

Dashboards should compare baseline and instrumented cohorts by application/instrumentation version, while avoiding request IDs, trace IDs, or checksums as labels.

## 21. Verifying Overhead in Production with a Canary

Once staging benchmarks pass, roll out incrementally:

1. Deploy the new instrumentation to a small canary group.
2. Keep model/prompt/retrieval versions identical if your goal is to measure instrumentation.
3. Compare latency, throughput, CPU, allocation, GC, and exporter drops against the control cohort.
4. Check trace coverage, span counts, and backend ingestion cost.
5. Expand rollout if overhead stays within budget.
6. Roll back instrumentation if SLOs suffer or queues/drops exceed thresholds.
7. Save versions and benchmark results for future comparisons.

If canary and control traffic differ in distribution, stratify by operation, model profile, token volume, and region. Never blame instrumentation for slowness simply because the canary happened to receive longer prompts.

## 22. Security and Data Quality When Optimizing

Reducing overhead must never sacrifice semantics or leak sensitive data into inappropriate places.

- Do not store full prompts/completions to avoid creating large attributes.
- Do not put user/document/request IDs into metric labels.
- Keep fields needed for correlation in controlled traces/logs.
- Do not strip critical error spans just to cut volume without assessing diagnostic impact.
- Sampling policies must be versioned and accompanied by coverage metrics.
- Do not change a metric's unit or meaning in place while optimizing.
- Verify redaction before sending telemetry to external backends.

Lightweight instrumentation that misreports usage or hides errors does more harm than instrumentation with modest overhead that measures accurately.

## 23. Measurement Completion Checklist

- [ ] Baseline and instrumented builds run identical business logic.
- [ ] JVM, hardware/container limits, and workload are held constant.
- [ ] Warm-up and multiple repetitions are included.
- [ ] p50/p95/p99, throughput, CPU, and allocation are measured.
- [ ] GC, heap, threads, and network are measured.
- [ ] Spans/request, attributes/span, and payload bytes are counted.
- [ ] SDK queues, exporter, Collector, and backend are measured.
- [ ] Created spans are tracked separately from sampled/exported spans.
- [ ] Cardinality and storage costs are verified.
- [ ] Profiling evidence exists for major hotspots.
- [ ] Results are compared against the instrumentation budget.
- [ ] Canary and rollback plans are ready.
- [ ] Application/SDK/Collector/instrumentation versions are recorded.

## 24. Practice Exercises

1. **Baseline:** design a benchmark for a RAG endpoint at 200 requests/second.
2. **Isolation:** set up four modes: baseline, local recording, async exporter, and full Collector.
3. **Span granularity:** a single request emits 80 spans. Identify which spans are redundant or overly fine-grained.
4. **Observation:** add a custom Observation around retrieval and measure span counts.
5. **Cardinality:** predict the impact of adding request ID to a metric tag.
6. **Allocation:** JFR shows String/Map allocations rising after instrumentation. Propose ways to reduce them.
7. **Sampling:** compare 100%, 25%, and 10% sampling on CPU, coverage, and storage.
8. **Exporter:** simulate a slow Collector and measure queue buildup and drops.
9. **Streaming:** compare one span per stream lifecycle against one span per token.
10. **Microbenchmark:** determine which code fits JMH vs. which requires a load test.
11. **Overhead math:** baseline p95 is 150 ms, instrumented p95 is 156 ms. Compute absolute and relative overhead.
12. **Budget:** define an instrumentation budget grounded in SLOs and capacity.
13. **Canary:** design control/canary cohorts so traffic differences are not mistaken for overhead.
14. **Profiler:** choose JFR events to investigate CPU, allocation, and lock contention.
15. **Review:** decide to remove a custom span if it is unused in dashboards and incident runbooks.

## References

- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): ObservationRegistry, metrics, and tracing integration.
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer MeterRegistry, meters, and exporters.
- [Spring Framework – Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html): Observation API and custom instrumentation.
- [Micrometer Observation – Concepts](https://docs.micrometer.io/micrometer/reference/observation.html): Observation lifecycle, handlers, conventions, and context.
- [OpenTelemetry – Trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/): span processors, sampling, and exporter behavior.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queues, retries, and exporter pipelines.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api.html): profiling CPU, allocation, GC, and runtime events.
- [JMH](https://openjdk.org/projects/code-tools/jmh/): microbenchmark harness for the JVM.

> **Verification Note:** The `app.ai.*` metrics, budgets, benchmark tables, and Observation examples in this guide are illustrative. JVM/Collector metric names, exporter configurations, and APIs depend on your Spring Boot, Micrometer, OpenTelemetry SDK/Collector, and JDK versions. Verify APIs against your actual dependencies, run controlled benchmarks in staging, and document the test environment. This article is an overhead measurement guide, not benchmark output from a live system.
