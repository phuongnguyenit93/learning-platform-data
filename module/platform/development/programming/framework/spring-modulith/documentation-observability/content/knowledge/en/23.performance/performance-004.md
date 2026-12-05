# Impact of Sampling on CPU and Memory

## 1. Why Does Tracing Need Sampling?

In a Spring Boot application using **Spring Modulith**, a single request can pass through multiple application modules. For instance, the **orders** module calls the **inventory** API, publishes an event for **notifications** to handle, and delegates a request to **payments**. Spring Modulith can create module entry spans at module API boundaries to observe those calls in a distributed trace.

Tracing is very useful when investigating latency, exceptions, and cross-module execution flows. However, if the system handles hundreds or thousands of requests per second, and each request creates multiple spans, telemetry volume can grow rapidly. The application must create and manage spans; the exporter must queue, serialize, and send data; the collector must receive and process it; and the backend must store and index it. These steps consume CPU, heap, network bandwidth, and storage capacity.

**Sampling** is the mechanism of selecting a subset of traces to record and export. The goal is to retain enough representative data for investigation while controlling observability costs. Sampling does not make tracing free: even unsampled traces may still require instrumentation and context propagation so services/modules preserve trace relationships.

The lesson **"Impact of Sampling on CPU and Memory"** belongs to the **Performance** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This module uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application. This lesson focuses on the cost of span recording/export, how head sampling and tail sampling work, how to estimate resources, and the process for measuring performance before choosing a sampling ratio.

After this lesson, you will be able to:

- Explain how sampling affects CPU, heap, garbage collection, network, and the trace backend.
- Distinguish head sampling, parent-based sampling, and tail sampling.
- Understand the remaining overhead when a trace is not sampled.
- Estimate span counts and telemetry volume from request rate, span count, and sampling ratio.
- Configure sampling in Spring Boot with the appropriate property.
- Distinguish trace sampling from metrics collection and log volume.
- Measure performance at different sampling ratios and select a configuration based on data.
- Recognize signs of a full exporter queue, dropped spans, and an overloaded collector.

## 2. What Does Sampling Change in the Tracing Pipeline?

A typical tracing pipeline consists of these steps:

1. Instrumentation observes an HTTP request, database call, message handler, or call across a module boundary.
2. The tracer creates a span and attaches it to the tracing context.
3. The sampler decides whether the trace/span is recorded.
4. The span finishes, is processed by span processors, and is passed to the exporter if selected.
5. The exporter sends the span to a collector or trace backend.
6. The collector may process, filter, tail-sample, or forward telemetry.
7. The backend stores and indexes data for operators to search.

~~~mermaid
flowchart TD
    A["HTTP request / module invocation"] --> B["Instrumentation creates observation/span"]
    B --> C["Sampler decides"]
    C -->|Sampled| D["Record span and process"]
    C -->|Not sampled| E["Do not export span"]
    D --> F["Span processor / exporter queue"]
    F --> G["Collector / trace backend"]
    G --> H["Store and query traces"]
    E --> I["Context propagation still needed"]
~~~

Early sampling in the SDK is commonly called **head sampling**. The sampler makes its decision when the span starts, before the final outcome of the request is known. When the decision is not to sample, the SDK typically does not record and export that span. However, instrumentation code may still run and tracing context still needs to exist for propagation across boundaries.

### 2.1. Costs That Can Decrease

When the head sampler drops a trace right inside the application, the following costs generally decrease with the number of unrecorded traces:

- Creating and storing recording span data.
- Collecting attributes, events, and exception details onto recorded spans.
- Invoking span processors and serializing spans for export.
- Using exporter queue space and bandwidth to send traces.
- Collector/backend processing, indexing, and storing spans dropped upfront.

Actual reductions depend on the tracer bridge, instrumentation, and exporter configuration. You should not assume CPU or heap drops in exact proportion to the sampling probability.

### 2.2. Costs That Remain

Even when a trace is not sampled, the application may still pay costs for:

- Instrumentation hooks and context checks across HTTP, database, messaging, or Spring components.
- Creating/reading tracing context and making sampling decisions.
- Injecting/extracting trace headers between services.
- Context propagation across executors or Reactor.
- Log correlation or MDC-related work if logging integration remains enabled.
- Metrics and observations independent of trace sampling.

Therefore, 0% sampling is not equivalent to tracing being completely disabled. To measure baseline application overhead, you also need a measurement with tracing instrumentation disabled or uninstalled.

## 3. Head Sampling and Parent-Based Sampling

**Head sampling** makes a decision when a trace begins. With ratio sampling, the sampler selects a proportion of traces based on trace ID or probability. This decision is propagated through context so child spans know whether the trace is sampled.

Spring Boot example:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
~~~

The property accepts values from 0.0 to 1.0. Current Spring Boot documentation sets the default to 0.1, meaning roughly 10% of requests/traces are sampled to avoid overloading the trace backend. Verify the exact default and active sampler for your Spring Boot version, tracer bridge, and application configuration.

Reference levels:

| Sampling probability | Expected selected traces per 1,000 root traces | Usage |
| ---: | ---: | --- |
| 0.0 | 0 | Test behavior without exporting traces; instrumentation may still run |
| 0.01 | 10 | High traffic, need strong volume reduction |
| 0.05 | 50 | Initial cost exploration |
| 0.10 | 100 | Common Spring Boot default |
| 0.25 | 250 | Need higher visibility for critical services |
| 1.0 | 1,000 | Tests, controlled staging, or time-boxed incident investigation |

These are expected counts, not exact guarantees over every short interval. Probabilistic sampling has statistical variance.

### 3.1. Why Is Parent-Based Sampling Important?

A single request can span multiple services. If each service independently makes sampling decisions per span, traces can break: the first service records spans while the downstream service drops them, or vice versa. A parent-based sampler reuses the parent context's decision for child spans.

With W3C Trace Context, the sampled flag in the traceparent header carries this decision. If the parent trace is sampled, child spans generally continue to be sampled; if the parent trace is not sampled, child spans follow that decision under a parent-based sampler.

In OpenTelemetry, Spring Boot supports sampler choices such as ratio-based and parent-based ratio-based depending on version. Use the appropriate parent-based sampler when you want end-to-end cross-service traces. Do not configure services independently with inconsistent ratios without understanding how they handle the remote parent sampling flag.

### 3.2. What Are the Limitations of Head Sampling?

The sampler decides before the request completes, so it typically does not know:
- Whether the request will end in an error.
- Whether total latency will exceed a threshold.
- Whether an event listener will retry or fail later.
- Whether the trace will hit a rare but important module invocation.

If a trace is not selected at the start, an error occurring late in the journey may lack a complete trace for investigation. Raising the sampling ratio increases the probability of capturing errors, but also increases cost.

## 4. Tail Sampling and Collector Cost

**Tail sampling** defers the decision until the collector receives some or all spans of a trace. The collector can choose to keep traces based on observed properties, such as:
- A trace containing a span with error status.
- Overall latency exceeding a threshold.
- Containing a span from a critical module or operation.
- A trace belonging to a service/tenant prioritized by policy.
- Keeping a small percentage of normal traces as a representative sample.

Tail sampling has the advantage of retaining error or slow traces even when they are rare. However, to decide after execution, the collector must **buffer spans for a period of time** and route all spans of the same trace to the same decision instance.

Costs and constraints:
- The collector needs heap memory to hold spans awaiting a decision.
- It needs CPU to evaluate policies and manage buffers.
- Spans from multiple services must be routed consistently by trace ID.
- If spans arrive late or are missing, tail-sampling decisions may be made without the full journey.
- Applications still send spans to the collector before the collector drops traces, so tail sampling does not necessarily reduce application CPU/network or collector ingress volume.
- Setting wait/buffer windows too large increases memory usage; setting them too small risks deciding before all spans arrive.

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant B as Service B
    participant C as Tail-sampling Collector
    participant P as Trace Backend
    A->>C: Span A
    B->>C: Span B
    Note over C: Buffer spans by traceId
    C->>C: Evaluate status, duration, attributes
    C->>P: Export kept trace
    Note over C,P: Traces not matching policy are dropped
~~~

Head sampling and tail sampling can be combined architecturally, provided decision points are understood. If application head sampling drops a trace before sending, the collector can never recover spans that were never sent. For the tail sampler to decide across more traces, upstream services must send more data to the collector, reducing application-side CPU/network savings.

## 5. How Does Sampling Affect CPU?

Tracing CPU generally comes from several areas:

| Component | Work Performed | Impact When Increasing Sampling |
| --- | --- | --- |
| Instrumentation | Hooks into HTTP, database, messaging, module invocations | Mostly remains present; recorded spans can increase processing |
| Sampler | Evaluates sampling decision | Scales with started traces/spans, usually smaller than export but non-zero |
| Span recording | Records name, attributes, events, status, and timing | Increases clearly as more traces are sampled |
| Span processor | Processes finished spans, batches, or enriches | Scales with recorded spans |
| Serialization | Converts spans into export payload | Nearly proportional to exported spans |
| Exporter | Batches, sends HTTP/gRPC requests, and retries | CPU rises with volume and network errors |
| Collector | Parses, processes, tail-samples, routes | Scales with ingested spans and policies |
| Backend | Indexes, compacts, queries, and retains | Scales with ingest and retention period |

CPU does not necessarily scale linearly with the sampling ratio. A well-batched exporter may handle higher volume with lower per-span cost; conversely, full queues and retries can cause CPU to spike. Large attributes, exception stack traces, and spans per request also influence cost.

### 5.1. Module Spans Increase Spans per Trace

In Spring Modulith, observability can create module entry spans for calls crossing an application module's API components. An order creation request might generate:
- An HTTP server span.
- A span at the orders module.
- A span at the inventory module.
- An HTTP client span calling the payment service.
- A span at the notifications module when the listener runs.
- Database or messaging spans created by other instrumentation.

Spans per trace therefore depend on call depth and the number of invoked modules. A cleanly modularized system can produce more spans than a single-layer request; that data is valuable for architectural visibility, yet also increases telemetry volume when traces are sampled.

Do not remove module instrumentation just to lower span count before measuring. Inspect which spans are useful, sampling ratios, attributes, export batching, and investigative needs before deciding.

## 6. How Does Sampling Affect Memory?

Memory is consumed in multiple places:

### 6.1. In the Application

- Span recording retains names, context, attributes, events, links, and state.
- The span processor may buffer completed spans in a queue before export.
- Exporter batches group spans into requests.
- Retries or a slow exporter can cause queues to build up.
- Context propagation retains context data for the duration of a request/task.

Head sampling reduces the number of spans recorded and enqueued for export, generally lowering heap used by span data and queues. However, if the collector performs tail sampling, the application may still have to record and export all upstream spans.

### 6.2. In the Collector

A tail-sampling collector holds spans in buffers until making a decision. Concurrent traces, spans per trace, attribute size, and decision wait time all drive memory usage.

A rough estimate:

\[
M_{\text{buffer}} \approx
R_{\text{traces}} \times W_{\text{wait}} \times S_{\text{trace}}
\]

Where:
- \(R_{\text{traces}}\): traces/second received by the collector.
- \(W_{\text{wait}}\): buffer duration (seconds).
- \(S_{\text{trace}}\): average size of a trace in the buffer.

This formula is only an approximation; object overhead, maps, indexes, batching, and allocator behavior can make actual memory usage substantially higher.

### 6.3. In the Trace Backend

The backend needs memory for ingest buffers, indexes, caches, compaction, and queries. Application sampling reduces the number of traces sent to the backend. Collector tail sampling also reduces forwarded/stored traces, though the collector still has to receive and buffer data before deciding.

## 7. Estimating Telemetry Volume with an Example

Suppose an application has:
- 800 root requests/second.
- An average of 6 spans per sampled trace.
- An average serialized size of 1.5 KB/span before compression.
- A sampling probability of 10%.

Expected selected traces:

\[
800 \times 0.10 = 80 \text{ traces/second}
\]

Exported spans:

\[
80 \times 6 = 480 \text{ spans/second}
\]

Estimated raw volume:

\[
480 \times 1.5 = 720 \text{ KB/second}
\]

If sampled at 100% under the same workload and span count:

\[
800 \times 6 \times 1.5 = 7{,}200 \text{ KB/second}
\]

That is roughly 7.2 MB/second before compression and transport overhead. Over an hour, the theoretical difference can reach tens of GB of raw span data.

| Sampling | Expected traces/sec | Spans/sec | Raw payload/sec |
| ---: | ---: | ---: | ---: |
| 1% | 8 | 48 | 72 KB |
| 5% | 40 | 240 | 360 KB |
| 10% | 80 | 480 | 720 KB |
| 25% | 200 | 1,200 | 1,800 KB |
| 100% | 800 | 4,800 | 7,200 KB |

This is an estimation example, not measured production data. Span sizes vary by attributes, events, exceptions, resource metadata, encoding, and compression. Some requests have more spans than average; probabilistic sampling also causes trace counts over short windows to fluctuate.

## 8. Configuring Sampling in Spring Boot

In Spring Boot, the common property for setting sampling probability is:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
~~~

Valid values range from 0.0 to 1.0. For example:
- 0.01: sample roughly 1% of traces.
- 0.10: sample roughly 10% of traces.
- 1.00: sample all traces.
- 0.00: select no traces for export under the ratio sampler; instrumentation and propagation may still incur overhead.

Spring Boot defaults to sampling 10% of requests per current documentation to avoid overloading the trace backend. Verify the active sampler configuration; when using OpenTelemetry, specific sampler properties can affect how probability and parent decisions are applied.

### 8.1. Test and Production Profiles

In integration tests that assert span export, you can use 100% sampling:

~~~yaml
# application-test.yml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

In production, pick a ratio based on traffic and observability budget. Ensure a 100% test config is never accidentally packaged or allowed to override the production profile.

### 8.2. Do Not Equate Sampling with Disabling Tracing

The following configurations mean different things:

| State | Meaning |
| --- | --- |
| Tracing instrumentation not installed/enabled | No tracing observations/spans generated from those integrations |
| Instrumentation enabled, 0% sampling | Context propagation and instrumentation/sampler cost may remain; spans are not recorded/exported by sampler |
| Instrumentation enabled, 10% sampling | A subset of traces is recorded and exported; remaining traces may still propagate context |
| Instrumentation enabled, 100% sampling | All eligible traces are recorded/exported, yielding the highest telemetry cost among these setups |

To know pure instrumentation overhead, measure both tracing disabled and tracing enabled without export. Do not substitute one for the other.

## 9. Trace Sampling Is Not Metrics Sampling

A common design mistake is lowering trace sampling and assuming all observability data shrinks proportionally.

| Data | Directly Affected by Trace Sampling? | Notes |
| --- | --- | --- |
| Distributed traces | Yes | Unsampled traces are typically not exported by the SDK head sampler |
| Module entry spans | Yes | Spans belonging to unsampled traces may not be exported |
| HTTP metrics | No | Counters/timers still record per metrics configuration |
| module.events.published | No | Spring Modulith's event publication counter is a separate meter |
| JVM metrics | No | CPU, heap, and GC metrics do not depend on the trace sampler |
| Application logs | No | Log volume is governed by logging configuration |
| Log correlation ID | Not necessarily | MDC/context may still hold IDs even if the trace is not in the backend; depends on bridge and logging integration |

Spring Modulith provides the aggregate module.events.published counter and per-event-type counters. These meters do not shrink just because trace sampling probability decreases. To reduce metric volume, address metric cardinality, meter filtering, or scrape policies separately; do not treat the tracing sampler as a switch for metrics.

Logs do not automatically shrink with trace sampling either. If the application logs every request at INFO, log volume remains high even when only 10% of traces are exported.

## 10. Choosing a Sampling Strategy by Goal

| Strategy | Pros | Limitations | Best When |
| --- | --- | --- | --- |
| Head ratio sampling | Decides early, cuts application recording/export | Can miss rare errors or slow traces | High traffic needing representative samples at low cost |
| Parent-based ratio | Keeps decisions consistent across services | Root decision can still miss important traces | Multi-service distributed systems |
| Tail sampling | Can keep error/slow traces based on final outcome | Collector needs buffers, memory, CPU, and consistent routing | Collector infrastructure available and outcome-based selection required |
| Always-on | Complete data, easy debugging | High resource and storage cost | Tests, staging, or short controlled production investigations |
| Always-off | Exports no traces per sampler | No traces for debugging; instrumentation overhead may remain | Control benchmarks, not long-term observability |

For multi-module systems, a common starting point is parent-based head sampling in the application, followed by evaluating the need to retain error/slow traces. If tail sampling is required, deploy collectors with sufficient resources and ensure all spans of a trace route to the same decision point.

## 11. Measure CPU and Memory Instead of Guessing

To pick an appropriate sampling ratio, run benchmarks with a representative workload and compare multiple configurations.

### 11.1. Benchmark Matrix

Hold code, dataset, request mix, concurrency, and run duration constant; vary sampling:

| Run | Tracing | Sampling | Purpose |
| --- | --- | ---: | --- |
| A | Instrumentation disabled | — | Application baseline |
| B | Instrumentation enabled | 0% | Measure instrumentation/context/sampler overhead |
| C | Instrumentation enabled | 1% | Measure low sampling level |
| D | Instrumentation enabled | 10% | Measure common default level |
| E | Instrumentation enabled | 25% | Measure higher observability level |
| F | Instrumentation enabled | 100% | Measure maximum cost in tests |

Do not change exporter, backend, and sampling ratio simultaneously in the same pass if your goal is to isolate sampling impact. To measure tail sampling, run a separate matrix covering the collector and backend.

### 11.2. Metrics to Collect

| Group | Metrics |
| --- | --- |
| Application CPU | CPU cores/usage, process CPU time |
| Request performance | Throughput, p50/p95/p99 latency, error rate |
| Memory | Heap used/committed, allocation rate, live objects |
| Garbage collection | GC count, pause time, allocation pressure |
| Tracing | Spans created/recorded/exported, exporter queue occupancy, dropped/failed spans |
| Network | Bytes sent/received, exporter request rate |
| Collector | CPU, heap, queue/buffer size, refused/dropped spans |
| Backend | Ingest rate, storage growth, query latency, retention usage |

Use the same warm-up and measurement duration for each run. Repeat enough times to spot variance from JIT, GC, and environment noise. Record versions of Spring Boot, Spring Modulith, tracer bridge, exporter, collector, and backend for future comparisons after upgrades.

### 11.3. How to Interpret Results

- If tracing off and 0% sampling show nearly identical CPU, overhead likely sits mostly in instrumentation/context; also inspect allocation and latency.
- If CPU/heap rise sharply from 0% to 10%, span recording/processors/export are likely significant contributors.
- If the app is stable while collector memory climbs, check tail-sampling buffers, batch size, and arrival rate.
- If the exporter queue frequently fills or dropped spans increase, the exporter/backend cannot keep up with span generation rate.
- If p99 latency increases without high CPU, inspect network export, blocking processors, or synchronous export.
- If 100% tracing overloads the backend, lowering the sample ratio solves only part of the issue; inspect retention, ingest capacity, indexing, and attributes.

Do not declare a fixed percentage CPU savings from sampling based on a single benchmark. Impact depends on request mix, spans/trace, attributes, exporter, network, and backend.

## 12. Tuning to Cut Cost While Retaining Useful Data

### 12.1. Pick Ratios by Volume and Criticality

- High-traffic services can start at lower ratios.
- Low-traffic services or critical business flows may need higher ratios to capture enough traces.
- Payment, ordering, or severe error-handling flows need a retention strategy aligned with investigative requirements.
- Do not raise sampling uniformly across the entire system if only one service/module needs detailed traces.

### 12.2. Reduce Span Count and Span Size Meaningfully

Sampling is not the only way to trim telemetry:
- Instrument only boundaries that provide useful diagnostic insight.
- Avoid creating duplicate nested spans for the same operation.
- Keep attributes operationally valuable; never attach large payloads or object graphs.
- Avoid writing sensitive data into span attributes/events.
- Use module entry spans to reveal module boundaries, while reviewing redundant custom observations.
- Do not remove important module spans solely because span count grew without checking diagnostic impact.

### 12.3. Tune the Exporter and Collector

- Prefer asynchronous batch export when the integration supports it.
- Monitor queue capacity, batch size, export timeout, and retries.
- Ensure the exporter does not block request threads along normal execution paths.
- Allocate sufficient CPU/heap to the collector for the ingest rate.
- For tail sampling, align buffer windows and decision wait times with span arrival delays.
- Monitor dropped spans, queue saturation, and export failures.
- Audit backend retention and indexing so costs do not grow unexpectedly.

Property names and defaults for batch processors/exporters depend on the bridge and version. Do not copy queue/batch values from one OpenTelemetry or collector version to another without verifying.

## 13. Signs That Sampling or Export Is Causing Issues

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| CPU spikes when 100% tracing is enabled | Span recording, processors, serialization, and export increase | Compare tracing off, 0%, 10%, 100% |
| Heap grows with traffic | Many spans/attributes or exporter queue buildup | Inspect allocation, queue occupancy, and exporter latency |
| GC pauses increase | Span object and attribute allocations increase | Profile allocations and trim attributes/span volume |
| Traces missing spans in downstream services | Sampler not parent-based or broken propagation | Check remote parent sampled flag and propagator |
| Trace backend shows fewer traces than expected | Sampling ratio, exporter failures, or backend ingestion | Reconcile sampled/recorded/exported/dropped counts |
| Collector heap climbs sharply | Tail-sampling buffer or decision wait too large | Check trace rate, buffer size, and wait window |
| Collector receives heavy data but backend stores little | Tail sampling drops traces by policy | Inspect policies and kept/dropped trace counts |
| Exporter queue full | Exporter/backend cannot keep pace with span rate | Check batching, timeout, network, and backend capacity |
| Logs have trace ID but trace cannot be found | Trace was unsampled or export/retention failed | Check sampling, exporter, and backend time range |
| Metrics remain high despite lower trace sampling | Metrics do not use the trace sampler | Inspect meter cardinality and metrics scrape/export separately |

## 14. Sampling Rollout Checklist

| Item | Acceptance Criteria |
| --- | --- |
| Sampling goal | Clarified whether reducing application export, collector ingest, or backend storage |
| Sampling strategy | Head/parent-based/tail chosen per requirements |
| Ratio | Justified by traffic and trace volume data |
| Context propagation | Sampling decisions stay consistent across services/modules |
| Module spans | Spans per trace measured and diagnostically valuable |
| Metrics | Trace sampling is not confused with metrics collection |
| Logs | Separate policy exists for log volume and correlation |
| Memory | Heap, exporter queue, and collector buffer monitored |
| CPU | Measured on both application and collector under identical workload |
| Exporter | No queue saturation or dropped spans beyond threshold |
| Tail sampler | Sufficient buffer, trace affinity, and decision wait configured |
| Security | Attributes/events contain no payloads or sensitive data |
| Testing | 100% sampling used only in controlled test/staging |
| Rollout | Ratio changes monitored with rollback capability |

## 15. Key Takeaways

**Sampling reduces the volume of traces recorded and exported, but does not eliminate all tracing overhead.** Head sampling decides early in the application, reducing span recording, exporter queues, network traffic, and backend ingestion. Instrumentation, the sampler, and context propagation still incur cost. Tail sampling selects traces after the collector receives spans, allowing retention of error/slow traces at the expense of collector buffers, CPU, and memory; the application still sends data upstream.

In Spring Modulith, module entry spans per request depend on how many module boundaries are crossed. Measure span counts alongside request rate to estimate volume; do not confuse trace sampling with metrics such as module.events.published or log volume. Pick sampling ratios by benchmarking equivalent workloads while tracking CPU, heap, GC, exporter queues, dropped spans, and backend ingestion. The goal is to preserve enough useful traces for operations within real resource limits.

## References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): sampling probability, samplers, and trace export.
- [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): configuring management.tracing.sampling.probability.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): head sampling, tail sampling, costs, and trade-offs.
- [OpenTelemetry Collector — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): policies, buffers, and tail sampling at the collector.
- [OpenTelemetry — Batch Span Processor](https://opentelemetry.io/docs/specs/otel/trace/sdk/#batching-processor): batch export and queue behavior.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry spans and event publication metrics.
- [Micrometer Tracing — Sampling](https://docs.micrometer.io/tracing/reference/sampling.html): sampler abstraction and tracing bridge configuration.

> **Limitations:** Sampling behavior, sampler names, exporter queues, and processor defaults depend on Spring Boot, Micrometer Tracing, tracer bridge, and OpenTelemetry Collector versions. Volume examples are estimates under stated assumptions and do not replace benchmarking. When changing configuration, verify trace completeness, metrics/logs, and resource usage in a representative load environment.
