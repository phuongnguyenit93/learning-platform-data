# Module Span Overhead

In a Spring Boot application using **Spring Modulith**, each time one module calls a component belonging to another module's API, it can be recorded as a span. For example, an order request flows from `order` to `inventory`, continues to `payment`, and then publishes an event for `notification` to handle. The trace shows the order and timing of these steps, but instrumentation also consumes resources.

The cost is not only sending traces to a backend. Spring Modulith uses an aspect to intercept calls to Spring components belonging to an application module's API. That flow can involve proxy/advice execution, creating an Observation and context, running ObservationHandlers, managing scope, and creating a span when tracing is enabled. Afterward, the span is batched, serialized, and exported according to the tracing configuration.

This lesson belongs to the **Performance** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` course. The course uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation. This lesson focuses on identifying the components that create overhead, estimating span volume, measuring overhead with a controlled workload, and tuning instrumentation/sampling while preserving diagnostic capability.

After this lesson, you will be able to:

- Explain the costly steps involved in creating and exporting a module span.
- Estimate the number of module spans generated based on request rate and module API call count.
- Distinguish between instrumentation, recording, export, and storage costs.
- Understand which costs sampling reduces and which ones it does not.
- Benchmark an application before and after enabling Spring Modulith observability.
- Use JFR, metrics, and a trace backend to locate bottlenecks.
- Reduce unnecessary spans, tag cardinality, and exported data volume.
- Choose an observability level suited for local, staging, and production goals.

> **Example scope:** Spring Boot 3.5.x, Spring Modulith 1.4.x, and Micrometer Observation/Tracing. Actual overhead depends on the JDK, hardware, module API call count, tracer, exporter, sampling, Collector, and backend. There is no fixed overhead percentage that holds for every application.

## 1. Where Are Module Spans Created?

Spring Modulith provides observability support to observe interactions between application modules. When you add the `spring-modulith-observability` dependency (or use the Insight starter that includes the corresponding observability support), Spring components belonging to a module's API are instrumented with an aspect to intercept invocations and create Micrometer spans.

Example module structure:

```text
com.example.shop
├── order
│   └── OrderManagement
├── inventory
│   └── InventoryManagement
├── payment
│   └── PaymentManagement
└── notification
    └── OrderNotificationListener
```

A single request may call across modules:

```mermaid
sequenceDiagram
    participant HTTP as HTTP request
    participant O as order
    participant I as inventory
    participant P as payment
    participant N as notification
    HTTP->>O: placeOrder()
    O->>I: reserve()
    I-->>O: reservation
    O->>P: capture()
    P-->>O: payment result
    O-->>HTTP: response
    O-->>N: OrderPlaced event
```

The trace can display nested module entry spans under the HTTP server span. The span count depends on the number of invocations passing through instrumented API components, not simply on the number of modules declared in the application.

### Not Every Java Method Creates a Module Span

- Spring Modulith observes components belonging to an application module's API; this does not mean every private/internal method automatically gets its own span.
- An invocation must pass through the Spring component/proxy interception path for the aspect to run.
- Self-invocation via `this.someMethod()` typically bypasses the Spring proxy, so you should not assume it creates a module entry span.
- One module with API components called many times can produce more spans than another application with the same number of modules.
- Traces from the HTTP server, database, HTTP clients, and messaging can appear in the same trace; not all of them are module spans created by Spring Modulith.

When measuring performance, count module spans separately from total span count to know how much comes from Modulith instrumentation.

## 2. The Cost Layers of a Module Span

The overhead can be broken down into five layers. They occur at different stages and have different optimization strategies.

| Layer | Activity | Potential Overhead |
| --- | --- | --- |
| Interception | Proxy/advice intercepts invocation at module API | Additional call step, dispatch, and checks |
| Observation | Creates Observation, context, key-values, and runs lifecycle | Object allocation, CPU, and scope management |
| Span recording | Tracer creates span, parent-child relationship, timestamps, status, and attributes | CPU, allocation, context propagation |
| Export | Batches, serializes, and sends spans to Collector/backend | CPU, queue memory, network, threads |
| Storage/query | Collector and backend ingest, index, store, and query | Storage capacity, indexing, backend CPU, and operational cost |

```mermaid
flowchart TD
    A["Invocation across module API"] --> B["Spring AOP interception"]
    B --> C["Micrometer Observation + Context"]
    C --> D["Tracing handler / Span"]
    D --> E["Batch and serialize"]
    E --> F["OTLP exporter / Collector"]
    F --> G["Trace backend"]
    G --> H["Index, storage, and query"]
```

If tracing is not configured, module instrumentation may still traverse the proxy/Observation path depending on how the registry and handlers are configured; you should not assume that having no exporter eliminates all instrumentation overhead. When a tracing handler is present, a sampled span performs additional recording and export work.

### Interception and Observation

Each intercepted invocation adds a processing layer around the business method. An Observation has start, error, and stop lifecycle phases and may open/close a scope so the current context can be accessed during execution.

Micrometer Observation uses `ObservationRegistry`, `Observation.Context`, and `ObservationHandler` implementations. Handlers can produce metrics, spans, or other side effects. Therefore, one Observation does not equate to one trace export; the number of handlers and their configuration determine the extra work.

### Span Recording and Context Propagation

When a tracing handler is active, a span can include a trace ID, span ID, parent relationship, timestamps, duration, status, exception, module identifier, and configured attributes. Opening and closing a scope may also require updating thread-local context. In asynchronous execution, executors, or message listeners, context propagation can add context copying/restoration work. Measure both synchronous and asynchronous flows if your application uses both.

### Export and Backend

Exporters typically batch spans before sending them. As traffic grows, the system can consume more CPU for serialization, memory for queues/batches, network bandwidth, and Collector/backend resources. If the backend is slow or the queue fills up, retries, drops, or backpressure may occur depending on configuration.

Do not equate business method execution time with export time. An asynchronous exporter may not sit directly on the request critical path, yet it still consumes CPU, heap, threads, and network under the same workload.

## 3. Estimating Module Span Volume

An initial way to estimate volume is to count how many times a request crosses instrumented module APIs.

Suppose each `POST /orders` request calls:

- `order` once.
- `inventory` twice (reserve and confirm).
- `payment` once.

If all four invocations are instrumented, the request produces roughly four module entry spans, excluding the HTTP server span, database spans, HTTP client spans, and event listener spans.

Under a steady workload, you can estimate:

\[
\text{module spans/s} \approx
\text{requests/s} \times
\text{module spans/request}
\]

If trace sampling is applied with probability `p`, the expected number of recorded/exported module spans is approximately:

\[
\text{exported module spans/s} \approx
\text{requests/s} \times
\text{module spans/request} \times p
\]

This formula is an approximation for relatively steady load and traces sampled consistently per trace. It is not an exact predictor over a short window; retries, event listeners, background jobs, and parent contexts can alter the span count.

### Load Calculation Example

Suppose you have 200 requests/second, an average of 4 module spans/request, and a sampling probability of `0.1`. Then:

\[
200 \times 4 = 800
\]

There are about 800 module span invocations/second before sampling. With a 10% sampling probability, the expected recorded/exported module spans are roughly:

\[
800 \times 0.1 = 80
\]

If you raise sampling to `1.0`, the backend may receive around 800 module spans/second from this flow, plus HTTP, database, client, and other spans.

This is a telemetry budgeting example, not a measured Spring Modulith benchmark. Actual span counts must be taken from your trace backend or exporter metrics.

## 4. Which Costs Does Sampling Reduce?

Spring Boot defaults trace sampling probability to `0.1` (about 10% of traces) to limit the data volume sent to the trace backend. You can configure it with:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
```

Set `1.0` to sample every root trace under the ratio sampler; set `0.05` to sample around 5%.

**Sampling primarily reduces the number of traces recorded/exported and downstream data volume.** For unsampled traces, the tracer generally does not record/export full spans as it does for sampled traces. However, the request still traverses the instrumented path: proxy/advice, Observation lifecycle, context, and the sampling decision can still incur overhead.

| Cost Component | Does Low Sampling Reduce It? | Explanation |
| --- | --- | --- |
| Proxy/advice invocation | Negligibly or no | Invocations still pass through the interception point |
| Observation and context creation | Should not be assumed eliminated | Observation lifecycle/predicates may still run |
| Sampler decision | No | Still must decide whether to sample or not |
| Full span recording | Yes | Unsampled traces do not need full recording/export |
| Span serialization and export | Yes | Fewer spans are sent |
| Collector/backend ingest and storage | Yes | Less trace data received |
| Independent metrics / event counters | Not automatically | Metrics have their own pipeline, independent of trace sampling by default |

You should not claim that `sampling.probability: 0.1` makes instrumentation exactly 90% cheaper. It can reduce the recording/export portion by nearly 90% under suitable conditions, but it does not cut total application overhead by 90% because interception and Observation still remain.

### Parent-Based Sampling

If the application receives a trace context from upstream, the sampling decision for child spans may follow the parent. In a multi-service environment, not every request is decided independently based solely on the local probability. When comparing benchmark results, fix the parent context or start requests without an incoming trace context to avoid skew.

### Sampling Is Not a Way to Remove Module Instrumentation

If you want to measure pure instrumentation cost, compare builds/configurations with and without Spring Modulith observability support, or use an isolated benchmark environment with different tracing configurations. Simply lowering sampling does not produce a baseline completely free of interception.

## 5. Benchmarking Before and After Enabling Module Spans

There is no universal overhead figure for every application. The reliable approach is to measure the same workload across different configurations.

| Run | Configuration | Objective |
| --- | --- | --- |
| A — Baseline | No Spring Modulith observability instrumentation | Business performance baseline |
| B — Instrumentation | Instrumentation enabled, tracing/export disabled or non-recording per appropriate test setup | Estimate proxy/Observation/interception cost |
| C — Sampled | Tracing enabled, sampling `0.1`, exporter and Collector active | Overhead in a realistic sampled configuration |
| D — Full trace | Tracing enabled, sampling `1.0`, exporter and Collector active | Overhead when keeping all traces |

Run B is only usable if the environment can disable recording while keeping the instrumentation path active. If your specific setup cannot cleanly separate those two parts, document that limitation and compare A, C, and D; do not call B "pure Observation cost" if another tracer/exporter is still involved.

### Fix the Test Conditions

- Use the same JDK, heap size, CPU limits, container image, and JVM flags.
- Use the same test data, database, downstream dependencies, and network conditions.
- Warm up the application before measuring so JIT compilation and class loading do not skew results.
- Keep request mix, concurrency, and load duration equivalent.
- Run each configuration multiple times and record medians/percentiles, not just a single run.
- Ensure the Collector/backend has sufficient capacity so it does not bottleneck one run and not another.
- Separate warm-up time, measurement window, and exporter queue drain time after load finishes.

Do not benchmark by calling a method a few times and extrapolating to production cost. Small per-invocation overhead can become significant when module API call volume is high.

## 6. Metrics to Monitor

Measure both the application and the telemetry pipeline. If you only watch request latency, you can miss an overloaded exporter queue or Collector.

| Group | Metric | What to Observe |
| --- | --- | --- |
| Throughput | Requests/second | Does it drop when instrumentation is enabled? |
| Latency | p50, p95, p99 | How much does tail latency change? |
| CPU | Process/container CPU | Interception, recording, and serialization cost |
| Memory | Heap used, allocation rate | Context/span object allocation |
| GC | Pause time, allocation pressure | Are there extra allocations or GC pauses? |
| Span volume | Spans/second, spans/request | Which flows increase module span count? |
| Export | Queue utilization, export failures/drops | Is the exporter keeping up with span creation rate? |
| Collector | Ingest rate, CPU, memory, rejected spans | Does the Collector have enough capacity? |
| Backend | Ingestion, storage, query latency | Do storage and query costs increase? |
| Network | Bytes sent, connection saturation | Does export create extra network pressure? |

Exact metric names for exporters/Collectors vary by implementation and version. Use your actual telemetry system's metric endpoints rather than assuming one generic metric name across all exporters.

### Computing Relative Overhead

For the same workload, you can compute:

\[
\text{Latency overhead (\%)} =
\frac{L_{\text{instrumented}} - L_{\text{baseline}}}
{L_{\text{baseline}}} \times 100
\]

For CPU:

\[
\text{CPU overhead (\%)} =
\frac{CPU_{\text{instrumented}} - CPU_{\text{baseline}}}
{CPU_{\text{baseline}}} \times 100
\]

Compare p95/p99, throughput, and CPU separately. If latency stays nearly flat while CPU increases, the workload may be I/O-bound or the exporter may be running asynchronously. If p99 spikes while p50 stays nearly unchanged, investigate GC, queue contention, networking, or a request branch with many module invocations.

Do not rely on overhead percentages when the baseline is near zero or the sample size is too small; report both absolute values and measurement conditions.

## 7. Using JFR and Profilers to Find Hotspots

Java Flight Recorder (JFR) lets you observe CPU samples, allocations, GC, thread contention, and runtime events in a single benchmark run. You can enable JFR when starting the application:

```bash
java \
  -XX:StartFlightRecording=filename=module-span.jfr,settings=profile,dumponexit=true \
  -jar target/shop-modulith.jar
```

After the workload finishes, open the recording file with Java Mission Control or an appropriate JFR analysis tool.

When comparing baseline and instrumented runs, inspect:

- Stack frames related to Spring AOP/proxies and interceptors.
- Micrometer Observation lifecycle and context creation.
- Tracing bridge/tracer implementation.
- Span processor/exporter and serialization.
- Thread/lock contention in batch processors or logging.
- Increased allocation rate and GC pressure during load.

Exact class names depend on your Spring Modulith, Micrometer, tracer, and exporter versions. Use flame graphs or JFR stack traces to identify actual stacks rather than drawing conclusions from package names alone.

### Distinguishing In-Request CPU from Background CPU

An asynchronous exporter can perform most serialization and network I/O on worker threads. As a result, request latency may rise only slightly while process CPU or network traffic rises noticeably. Measure process/container metrics alongside request latency to see the full impact.

## 8. Factors That Increase Module Span Count

Span count generally scales with invocations across module APIs, not merely with the number of modules. Watch out for the following cases:

- A single request repeatedly calls the same module multiple times.
- A loop iterates over items and calls a module API for each item.
- Retries generate extra invocations or traces/spans depending on how the application handles them.
- Event listeners execute asynchronously and create additional module entry observations.
- Many modules are invoked within a single request.
- APIs are overly fine-grained, creating many boundary crossings for simple operations.
- An API component is called from multiple threads or many concurrent requests.

Example:

```java
for (OrderItem item : items) {
    inventory.reserve(item);
}
```

If each `reserve` call passes through an instrumented API component, 100 items can create roughly 100 module entry spans for the `inventory` module alone.

Consider a batch API:

```java
inventory.reserveAll(items);
```

A batch invocation can generate fewer module entry spans, though you should only change the API when batch semantics fit the business domain and transactional behavior. Do not merge modules or introduce batch APIs solely to reduce trace counts if doing so weakens domain boundaries.

## 9. Reducing Overhead While Preserving Observability Value

### Choose the Right Boundaries to Observe

- Keep module APIs aligned with meaningful business boundaries.
- Avoid creating many tiny entry points solely to wrap internal methods that do not need observation.
- Use batch operations when that is the natural way to model the business behavior.
- Avoid calling across a module API repeatedly for the same data when the operation can be structured better.
- Do not turn every method in the application into a custom span.

The goal is for traces to show which modules actually participate and where time is spent, not to create as many spans as possible.

### Tune Sampling per Environment

Example configuration:

```yaml
# application-local.yml
management:
  tracing:
    sampling:
      probability: 1.0
```

```yaml
# application-staging.yml
management:
  tracing:
    sampling:
      probability: 0.25
```

```yaml
# application-production.yml
management:
  tracing:
    sampling:
      probability: 0.05
```

These staging/production rates are examples only. Base them on traffic, span budget, retention, and investigation needs. Local environments typically need more traces for debugging; production needs a balance between coverage and cost.

To reiterate: sampling reduces the volume of traces recorded/exported, not the full cost of interception/Observation. Do not set sampling extremely low just to fix a CPU issue without measuring and identifying the exact stack consuming resources.

### Keep Attributes Small and Cardinality Bounded

- Use stable module identifiers.
- Prefer low-cardinality tags such as module, outcome, and event type.
- Do not attach request bodies, user IDs, order IDs, or arbitrary values to metric tags.
- Only add span attributes when they aid investigation.
- Avoid serializing large objects into span events or attributes.

Numerous and large attributes increase allocation, export bytes, index size, and query cost. For metric tags, high cardinality can also cause time-series explosion.

### Optimize the Exporter and Collector

- Use an appropriate batch span processor/exporter instead of sending spans synchronously when the implementation supports it.
- Size queues/batches, timeouts, and retries according to actual throughput.
- Monitor queue saturation and dropped spans.
- Provision Collector resources appropriately for the spans/second rate.
- Check network latency and backend ingestion limits.
- Do not grow queues unboundedly; oversized queues increase heap usage and drain time when the backend slows down.

Exporter property names and defaults depend on the bridge/SDK and Spring Boot version. Consult documentation for the exact implementation in use; do not copy an OTLP configuration to Zipkin or Brave without checking.

## 10. When Should Module Observability Be Turned Off?

You may consider disabling instrumentation in an environment or profile if:

- A benchmark requires a baseline without aspect/module Observation overhead.
- The application runs an extremely high-throughput workload and module traces do not serve current operational goals.
- Another instrumentation layer is already producing the same spans and causing duplication.
- You are isolating a regression and need to determine which instrumentation introduces the cost.

The cleanest way to get an uninstrumented baseline is to run an artifact/profile that excludes `spring-modulith-observability` from the runtime classpath (or omits the Insight starter containing it). Simply setting sampling probability to `0.0` is not a baseline completely free of interception.

If you need to keep module metrics while reducing traces, check how Observation handlers and the tracing sampler are configured for your exact version. Do not rip out all observability solely because the exporter backend is failing; first check the exporter queue, Collector, and backend capacity.

## 11. Verifying Correctness After Optimization

Reducing span count can strip away critical diagnostic information. After each change, verify:

- Requests still have an HTTP server span or root trace under current instrumentation.
- Important module boundaries still produce spans.
- Parent-child relationships remain intact.
- Exceptions and status are recorded.
- Async event flows carry proper context/correlation.
- Log `traceId` values still correlate to traces.
- Metrics and event counters still reflect actual activity.
- Sampling and exporters are not silently dropping more data than expected.

An optimization is only successful when it achieves both goals: measurably reducing overhead and retaining enough signal to investigate important operational scenarios.

## 12. Lab: Measuring Module Span Overhead

**Scenario:** A Spring Modulith application has `order`, `inventory`, `payment`, and `notification`. An order placement request typically produces multiple module entry spans; the operations team wants to know the overhead before enabling full tracing in production.

Steps:

1. Verify whether `spring-modulith-observability` or the Insight starter is in use; record the Spring Boot, Spring Modulith, Micrometer, and tracer versions.
2. Choose a fixed workload, such as an order request with 1 item and an order request with 100 items.
3. Measure a baseline without module observability instrumentation.
4. Enable module instrumentation and run the same workload; keep exporter/tracing settings explicitly documented.
5. Run with sampling `0.1`, then `1.0`; use the same request mix and concurrency.
6. Record throughput, p50/p95/p99, CPU, allocation, GC, spans/second, and exporter queue/drop metrics.
7. Use JFR to inspect stack frames related to proxies, Observation, tracer, and exporter.
8. Compare module span counts between a 1-item request and a 100-item request; identify which invocations produce the most spans.
9. Test a batch API if it fits the business domain, then re-measure and verify that traces still accurately reflect module interactions.
10. Inspect traces after optimization: verify key module spans, parent-child relationships, errors, and async context remain intact.
11. Calculate latency/CPU overhead relative to the baseline and document the environment, run count, warm-up, and benchmark limitations.
12. Recommend sampling, instrumentation scope, and exporter capacity based on measurements rather than a default percentage.

**Completion criteria:** You can explain where overhead arises, estimate span volume, measure overhead on a representative workload, understand how sampling affects recording/export, and optimize while keeping traces useful.

## References

- [Spring Modulith 1.4 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/1.4/production-ready.html): application module observability mechanism, aspect intercepting module API components, and Micrometer span creation.
- [Spring Modulith 1.4 — Observability API](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/observability/support/ModuleEntryInterceptor.html): interceptor creating an Observation for module entry.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): Micrometer Tracing, exporters, sampling probability, and trace propagation.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html): default value and scope of `management.tracing.sampling.probability`.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): ObservationRegistry, Context, Handlers, lifecycle, and metrics.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): Observation lifecycle, handlers, and scope.
- [Micrometer Tracing — Configuring with Observation](https://docs.micrometer.io/tracing/reference/configuring.html): connecting Observation with tracing handlers.

**Key takeaway:** Module span overhead comes from interception, Observation, span recording, context propagation, export, and the backend. Sampling reduces the volume of recorded/exported traces but does not eliminate all instrumentation cost. Benchmark with the same workload, measure both the application and the telemetry pipeline, and tune module APIs, tags, sampling, and exporters based on real measurements.
