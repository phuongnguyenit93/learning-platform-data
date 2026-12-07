# CPU, Memory, and Allocation Costs of Instrumentation

OpenTelemetry instrumentation incurs runtime costs when the application runs. Every span creation, context propagation, metric or log recording, data serialization, and batch transmission uses CPU, memory, and may allocate additional objects on the heap. The Collector and backend continue consuming resources to receive, process, store, and query telemetry.

The goal when integrating OpenTelemetry into Java/Spring Boot is to collect sufficient data for system diagnosis while keeping overhead within the operational budget. There is no single overhead figure that applies to every application: costs depend on request rate, spans per request, number of attributes/events, sampling rate, metric cardinality, batching configuration, export speed, and hardware.

This article analyzes CPU, memory, and allocation cost sources; how sampling and batch export alter costs; instrumentation options in Java; and benchmarking methods to measure overhead under representative workloads.

## 1. Where Telemetry Costs Originate

Telemetry passes through multiple layers. Each layer has its own types of cost:

~~~text
Spring Boot request
      |
      v
Java Agent / Manual instrumentation
      |  CPU: hooks, span start/end, context
      |  Heap: spans, attributes, events
      v
OpenTelemetry SDK
      |  CPU: sampling, aggregation, serialization
      |  Heap: active spans, metric state, queues
      v
OTLP exporter
      |  CPU: batch, encode, compression
      |  Heap: export batches, retry queue
      v
OpenTelemetry Collector
      |  CPU: receive, processors, transform, batch
      |  Memory: buffers, queues, tail sampling
      v
Telemetry backend
         CPU, storage, index, query and retention
~~~

Costs can be grouped into four categories:

| Category | Cost-generating activities | Metrics to observe |
|---|---|---|
| CPU | Instrumentation hooks, context propagation, sampling, aggregation, serialization, compression | CPU time, throughput, request latency |
| Heap and memory | Active spans, attributes, events, metric aggregations, queues, buffers | Heap used, live set, RSS, queue occupancy |
| Allocation and GC | Creating span data, attribute maps, log records, batch objects, temporary buffers | Allocation rate, GC frequency, pause time |
| Network and storage | Sending OTLP, retries, storing traces/metrics/logs, indexing and querying | Egress bytes, ingest rate, storage growth, backend latency |

You should not measure only the duration of the span creation API call. Real-world overhead also lies in retained data, dispatched batches, and the downstream processing pipeline.

## 2. CPU Costs When Instrumenting Java Applications

The Java Agent typically instruments frameworks and libraries via bytecode transformation. When the application invokes instrumented methods, the agent executes hooks to create spans, update context, record attributes, or end spans.

Activities that commonly consume CPU include:

- Creating and ending spans.
- Retrieving the current context, injecting or extracting trace context.
- Evaluating samplers and recording state.
- Recording attributes, events, status, and exceptions.
- Recording metrics into instruments and aggregations.
- Creating log records or adding correlation fields.
- Serializing, compressing, and sending telemetry over OTLP.

### 2.1. Startup Cost and Per-Request Cost

The Java Agent can increase startup time due to reading configuration, transforming classes, and initializing instrumentations. This is startup overhead, which must be measured separately from steady-state cost.

While serving requests, instrumentation runs at entry/exit points of frameworks, HTTP clients, JDBC, messaging, and supported libraries. A request passing through multiple instrumented layers may create multiple spans, so cost increases with the number of recorded operations.

Do not infer runtime overhead solely from startup time. One service may start slower yet have low per-request overhead; another may start quickly yet create too many spans on the hot path.

### 2.2. More Spans Mean More Work

A simple request might create:

~~~text
HTTP server span
  |
  +-- checkout.validate
  |
  +-- HTTP client span: inventory
  |
  +-- JDBC client span: orders
  |
  +-- HTTP client span: payment
~~~

If a request creates 4 spans and the system handles 2,000 requests/second, the application may create around 8,000 spans/second before accounting for background operations. This is an illustrative multiplication for volume estimation, not a CPU benchmark.

The number of spans per request depends on instrumentation and architecture. Inspect actual traces to identify duplicate spans, overly granular spans, or spans that do not help answer operational questions.

### 2.3. Context Propagation Also Has a Cost

Retrieving the current context, opening a Scope, and injecting/extracting headers all have costs. For HTTP clients/servers, context propagation is usually essential to preserve traces across services.

Do not remove propagation just to save a little CPU if the system requires cross-service request analysis. Instead, check whether instrumentation is duplicated, creates unnecessary spans, or propagates context across boundaries that carry no observability value.

## 3. Memory: Data Retained During Processing and Pending Export

Memory is used in several places:

- Open spans must retain state until they end.
- Ended spans may be held in the SDK batch queue.
- Attributes, events, links, and exception details increase span size.
- The Metrics SDK retains aggregation state for each metric stream and attribute set.
- Logs may be buffered by the logging framework, SDK, or exporter.
- The Collector retains batches, sending queues, and data pending processing.
- Tail sampling must retain spans for a period of time to make decisions.

### 3.1. Active Spans and Long-Lived Spans

A span is retained while the operation is running. If the application has high concurrency or spans stay open too long, the number of active spans increases and holds more state.

For example, a span wrapping a background task that runs for several minutes can outlive normal requests. If code forgets to end a span or holds a Scope with the wrong lifecycle, data can be retained for a long time and traces will be incomplete.

Ensure spans are ended in a `finally` block or corresponding lifecycle hook. For async work, end the span when the operation actually completes, not immediately after submitting the task.

### 3.2. Attributes and Events Increase Span Size

A span with only a name, timestamps, and IDs is usually smaller than a span containing many attributes, events, links, and exception stack traces.

Fields that easily bloat telemetry:

- Large request/response bodies.
- Long SQL statements or those containing literal values.
- Full URLs with query strings.
- Very long exception messages and stack traces.
- Lists of items or business objects.
- Repeated events inside a single span.
- Attributes containing payloads that vary per request.

Only record information with diagnostic value. Use route templates instead of URLs with concrete IDs; record error types, statuses, and necessary operations rather than copying entire business objects.

### 3.3. Queues and Buffers Need a Memory Budget

The SDK queue and the Collector queue are two separate buffer regions. The SDK may hold ended spans before export. The Collector may hold batches waiting to be sent to the backend or retried after errors.

A conceptual estimate for queue memory:

\[
M_{queue} \approx N_{queued} \times S_{average}
\]

Where:

- \(N_{queued}\) is the number of queued telemetry items.
- \(S_{average}\) is the average in-memory size of one item.

This is only an estimation model. The object graph on the heap can be larger than the serialized OTLP payload; size depends on attributes, events, strings, collections, and implementation. For actual sizing, measure heap and queue occupancy under load rather than just multiplying JSON byte sizes.

## 4. Allocation and Garbage Collection

Instrumentation can allocate new objects on every operation. Examples include Span, Scope, AttributeKey/Attributes, event data, log records, context wrappers, and batch payloads. Some objects are short-lived and collected in the young generation; others are retained longer in queues or aggregation state.

An increased allocation rate can lead to:

- More frequent young GC cycles.
- Increased CPU spent on GC.
- A larger heap required to absorb allocation bursts.
- Increased pause times or concurrent GC work.
- Reduced throughput as GC competes with request processing for CPU.

Not every allocation causes issues. The JVM is optimized for short-lived objects; what needs to be observed is allocation rate, object lifetime, GC CPU, and pause times under real workloads.

### 4.1. Distinguishing Allocation Rate and Retained Heap

Allocation rate indicates how fast the application creates objects. Retained heap indicates objects still referenced that cannot be collected.

An instrumentation configuration may increase allocation rate without significantly increasing retained heap if objects are freed quickly. Conversely, large queues or long-lived spans can increase retained heap even if the allocation rate is not very high.

Use Java Flight Recorder or a profiler to identify which object types are heavily allocated and the call paths creating them. Use heap dumps when needed to find long-lived objects, but only take them in an appropriate environment and at an appropriate time because this operation can impact the process.

### 4.2. Large Data Increases Both Allocation and GC

An attribute containing a long string can allocate multiple objects and retain that data until the span is exported. When a request creates multiple spans and each span copies the same payload, memory and transmitted data volume can grow multiplicatively.

Avoid storing the same payload across multiple spans. Choose one meaningful span to record necessary metadata, or record only the size, payload type, and processing outcome.

## 5. Sampling Reduces Trace Recording and Transmission Costs

Sampling decides which traces are recorded or kept. With head sampling in the SDK, the sampler makes its decision when the root span is created. Unselected traces can avoid most of the cost of recording and exporting span data, though instrumentation still incurs some overhead such as hooks, context propagation, and sampler evaluation.

Example Java Agent configuration using a parent-based trace ID ratio sampler:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

The 0.10 ratio illustrates selecting roughly 10% of root traces according to the sampler. The actual rate and how the sampler coordinates with parent context should be verified against the running SDK configuration.

### 5.1. Head Sampling

Head sampling decides early at the SDK:

- Reduces the number of spans recorded and exported.
- Reduces OTLP traffic and trace storage volume at the backend.
- Reduces part of the allocation and CPU related to recording.
- May drop important traces if the decision is made before the request outcome is known.

A parent-based sampler makes child spans follow the parent's sampling decision, maintaining consistency within a trace when context is properly propagated.

Head sampling does not eliminate all overhead. The agent still has to intercept operations and create the context required for the application to function.

### 5.2. Tail Sampling

Tail sampling decides after the Collector has received enough spans or sufficient data according to policy. It can keep error traces, slow traces, or traces matching special conditions even when the overall rate is low.

In return, the Collector must receive and buffer candidate data before deciding. Tail sampling increases CPU and memory at the Collector and requires appropriate routing so that spans belonging to the same trace reach the same decision point.

Tail sampling reduces the volume of traces stored in the backend, but does not correspondingly reduce the volume of spans the application already created and sent to the Collector.

### 5.3. Trace Sampling Does Not Mean Metrics and Logs Sampling

A trace sampler does not automatically reduce every metric data point or log record. Metrics typically use aggregation and cardinality control; logs use log levels, filtering, or separate sampling policies.

Do not mechanically lower metric sampling to match the trace ratio. Metrics provide aggregated trends; traces provide request samples; logs provide detailed events. Each signal requires its own policy.

### 5.4. Sampling Must Match Operational Goals

A lower rate reduces trace costs but may reduce the ability to find rare requests. Consider:

- Keeping a higher rate for development and testing environments.
- Preserving parent-based behavior so traces are not fragmented.
- Using tail sampling if errors or high latency need to be prioritized.
- Tracking sampled, dropped, and export failure rates.
- Keeping sample traces for critical operations.
- Evaluating impacts on metric exemplars and trace-to-log navigation.

Do not choose a rate based solely on storage cost. Verify whether the remaining data is still sufficient to answer real investigation questions.

## 6. Metric Cardinality Is a Memory and Backend Cost

The Metrics SDK maintains aggregations per metric stream and attribute set. Each attribute combination can create a separate series. Rising cardinality increases memory in the SDK/backend, exported data point counts, index size, and query cost.

Example of a metric with dimensions:

- 10 route templates.
- 5 HTTP methods.
- 5 status code groups.
- 3 regions.
- 2 environments.

The theoretical number of combinations is:

\[
10 \times 5 \times 5 \times 3 \times 2 = 1500
\]

That is 1,500 series for a single metric in this example, not counting other dimensions or multiple service instances. With histograms converted into multiple bucket series at the backend, the number of stored series can grow further by the number of buckets.

### 6.1. Avoid Nearly Unique Dimension Values

Do not include the following values in metric attributes if they change per request:

- Trace ID or Span ID.
- Request ID or session ID.
- User ID, email, or order ID.
- URL paths containing concrete IDs.
- Arbitrary exception messages.
- SQL statements with literal values.

Use route templates, methods, grouped status codes, and dimensions with controlled value sets.

### 6.2. Histogram Boundaries Also Affect Cost

Histograms can provide latency distributions and percentiles when the backend supports appropriate aggregation. However, many bucket boundaries increase the number of data points or series when converted to the backend format.

Choose boundaries based on SLOs and actual latency distributions. Do not add dozens of buckets if those thresholds do not help distinguish operational states.

### 6.3. Monitor Cardinality Before Broad Rollout

Check the number of attribute combinations on critical metrics. Set alerts when active series or metric streams increase abnormally. If the backend supports cardinality limits, understand the behavior when limits are exceeded and how data is dropped.

## 7. Logs Can Be a Major Cost Source

Logs often contain large bodies and attributes. An application can write more logs than spans, especially when debug logging is enabled or exceptions are logged across multiple layers.

Log costs include:

- Constructing messages and formatting strings.
- Creating structured fields and correlation metadata.
- MDC/context lookups.
- Async appender queues.
- Serializing JSON or OTLP LogRecords.
- Batch transmission, retries, and index storage.
- Storage and querying on the backend.

### 7.1. Use Parameterized Logging

With SLF4J, parameterized logging avoids message formatting when the log level is disabled:

~~~java
logger.debug("Loaded order {}", orderId);
~~~

However, expressions passed as arguments are still evaluated before the method call. If constructing an argument is expensive, check the level first:

~~~java
if (logger.isDebugEnabled()) {
    logger.debug("Order diagnostic {}", buildExpensiveDiagnostic(order));
}
~~~

Avoid serializing entire objects or request bodies for a debug log on the hot path.

### 7.2. Structured Logs, But Keep Only Necessary Fields

Structured logging helps backends query by severity, logger, error type, and Trace ID. However, you should not add every available field to every record.

Keep only:

- Meaningful event or message.
- Severity.
- Service/resource identity.
- Trace ID and Span ID when context is present.
- Error type and stable error code.
- A few controlled business attributes.

Do not log tokens, passwords, large payloads, or personal information merely for debugging convenience.

### 7.3. Log Sampling and Importance Levels

Repeated DEBUG/INFO logs can be reduced via appropriate log levels, rate limits, or sampling. However, error, security, and audit logs must be retained according to system requirements.

Do not apply a single sampling rate across all logs. A rare log may be the only evidence of a failure mode; weigh investigative value and retention policy before dropping it.

## 8. Batching and Export Impact CPU, Memory, and Latency

Exporting every span immediately upon completion can generate many network calls and increase overhead. A batch processor collects multiple spans and sends them in batches, reducing exporter calls while keeping data in the queue longer.

In the Java SDK, `BatchSpanProcessor` is generally more suitable for production than `SimpleSpanProcessor`, which invokes the exporter for each span as it ends. The latter increases exporter calls and may add work to the thread ending the span; the degree of impact on the request path depends on the specific exporter and how it performs I/O.

Batch span processor parameters are commonly controlled via:

~~~bash
OTEL_BSP_MAX_QUEUE_SIZE=2048
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=30000
~~~

These are example configuration values; defaults and support may vary by OpenTelemetry Java version. A larger queue can absorb bursts longer but uses more memory. Larger batches reduce the number of exports but increase per-request payload size and may increase latency waiting for a full batch.

### 8.1. Full Queues and Dropped Telemetry

If the exporter is slower than the span creation rate, the queue can fill up. In that case, the SDK may drop new spans or report errors depending on the implementation. Increasing queue size only delays filling up if the sustained export rate remains lower than the data generation rate.

Monitor queue occupancy, export duration, failed exports, and dropped spans. Tune batch size, schedule delay, exporter timeout, and backend throughput based on observed measurements.

### 8.2. SDK Batching vs. Collector Batching

The SDK batch processor and the Collector batch processor sit at two different stages:

~~~text
Application
  |
  v
SDK BatchSpanProcessor queue
  |
  | OTLP batch
  v
Collector receiver
  |
  v
Collector batch processor
  |
  | backend export batch
  v
Backend
~~~

Both batching layers can coexist. Each layer has its own queue, batch size, and timeout; total memory must account for both. Do not increase all queue and batch sizes simultaneously without measuring memory and export latency.

### 8.3. Compression Trades CPU for Network Bandwidth

Compressing OTLP payloads can reduce bytes transmitted over the network and egress costs. In return, serialization/compression and decompression consume CPU on the exporter and receiver.

If the system is bandwidth-constrained or egress costs are high, compression can help. If CPU is already saturated and network has headroom, compression may worsen the situation. Measure both CPU and bytes before enabling or changing compression.

## 9. Configuring the Collector to Control Resources

The Collector needs memory limits and batching before export. Example traces pipeline:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15

  batch:
    timeout: 5s
    send_batch_size: 512

exporters:
  otlp:
    endpoint: traces-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

This illustrative example must be adjusted to your Collector version and container limits. The memory limiter should appear early in the processor chain to reduce the risk of the Collector exceeding its memory budget. The batch processor groups data before the exporter.

### 9.1. Sending Queue and Persistent Storage

The sending queue absorbs temporary mismatches between receive rate and backend ingest rate. An in-memory queue consumes RAM; a persistent queue uses disk and adds I/O cost.

A persistent queue can help data survive restarts, but requires monitoring disk usage, IOPS, queue age, and drain rate. Do not use an unbounded volume or let the queue grow indefinitely when the backend fails to recover.

### 9.2. Tail Sampling Has Its Own Memory Budget

Tail sampling retains spans per trace while waiting for enough data to make a decision. Concurrent trace count, spans per trace, and the decision wait window all affect memory.

If traffic spikes, the number of retained traces can grow sharply. Configure trace count limits, decision wait, and policies aligned with Collector RAM. Monitor dropped traces and evictions to understand when data is not retained long enough.

### 9.3. Collector Resources Do Not Replace Application Resources

The Collector can handle batching, filtering, tail sampling, and exporting. However, the application still has to run instrumentation hooks, create contexts, and record data into the SDK. Increasing Collector CPU/RAM does not directly reduce CPU or allocation in the Java process.

Measure each component separately to locate whether the bottleneck is in the application, Collector, or backend.

## 10. Optimizing Instrumentation in Java/Spring Boot

Optimization should begin by eliminating redundant data, reducing cardinality, and keeping instrumentation at meaningful boundaries.

### 10.1. Avoid Computing Expensive Attributes When a Span Is Not Recording

If creating an attribute requires querying, serializing, or building large strings, only execute it when the span is recording and the data is genuinely needed.

~~~java
Span span = tracer.spanBuilder("checkout.calculate-price").startSpan();

try (Scope scope = span.makeCurrent()) {
    if (span.isRecording()) {
        span.setAttribute("cart.item_count", itemCount);
        span.setAttribute("checkout.channel", channel);

        // Only build diagnostic payload when a trace is being recorded.
        span.setAttribute("cart.summary", buildSmallSummary(cart));
    }

    calculatePrice(cart);
} catch (RuntimeException error) {
    if (span.isRecording()) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
    }
    throw error;
} finally {
    span.end();
}
~~~

Do not use `isRecording` as a protection mechanism for sensitive data. If the span is recording, the attribute can still be exported; always enforce data minimization policies.

### 10.2. Use Small Attributes and Stable Schemas

Prefer booleans, numbers, enums, or meaningful short strings. Avoid serializing business objects or storing large collections. Use consistent attribute names following semantic conventions where standard attributes exist.

Do not add the same metadata to every span if it is already present on the Resource. Conversely, do not put per-request changing values onto the Resource.

### 10.3. Choose the Right Span Boundaries

Spans should represent meaningful operations such as HTTP requests, database calls, messaging operations, or business steps. Do not create spans for every line of code or getter/setter.

A span that is too small creates overhead and makes traces hard to read. A span that is too large hides where slowness occurs. Choose a level of detail sufficient to locate bottlenecks.

### 10.4. Avoid Overlapping Auto and Manual Instrumentation

The Java Agent can automatically instrument HTTP, JDBC, and messaging. Manual spans should add business context, not duplicate the same client call.

Before adding manual instrumentation, inspect existing traces. If an operation already has an automatic span, create a business span at a different boundary or add attributes to the current span where supported by the API/integration.

### 10.5. Do Not Use Synchronous Export on the Request Path

For production workloads, use an appropriate batch exporter. Avoid configurations that force request threads to wait for network export when ending a span. If the backend is slow, synchronous export can directly increase request latency.

## 11. Estimating the Telemetry Budget

A simple model helps estimate volume before deployment:

\[
V_{spans} = R \times S \times P
\]

Where:

- \(R\) is the request rate per second.
- \(S\) is the average number of spans per request.
- \(P\) is the fraction of traces sampled and exported.

Example with 2,000 requests/second, 6 spans/request, and a 10% sampling ratio:

\[
V_{spans} = 2000 \times 6 \times 0.10 = 1200
\]

This estimates roughly 1,200 spans/second exported if sampling and traffic are steady. This figure excludes non-request spans, retries, log records, metrics, serialization overhead, and batch behavior.

### 11.1. Estimating Bytes

If the average serialized span size is \(B\), the approximate raw trace data volume is:

\[
D_{day} \approx V_{spans} \times B \times 86400
\]

Use sizes measured from actual payloads. Attributes, events, links, resource metadata, and compression change bytes on the wire and in storage. Backend indexes may require more capacity than the ingested payload.

### 11.2. Estimating Metric Streams

The number of metric streams grows with combinations of attribute values. A rough calculation:

\[
N_{series} \approx \prod_{i=1}^{n} C_i
\]

Where \(C_i\) is the expected number of values for the i-th dimension. This is a simple upper bound; not every combination occurs. Still, just one unbounded dimension like user ID can make series counts grow rapidly.

### 11.3. Do Not Optimize Based Solely on Estimates

Estimates help with capacity planning, but benchmarks must use realistic traffic. Peak traffic, bursts, retries, backend outages, and new cardinality often cause costs to diverge significantly from averages.

## 12. Measuring Overhead with Controlled Benchmarks

No generic benchmark replaces measuring on the actual service. A sound comparison requires the same workload, data, JVM flags, hardware, and warm-up state.

### 12.1. Establish a Baseline

Run the application with telemetry disabled or at a minimal baseline configuration to measure:

- Throughput (requests/second).
- p50, p95, and p99 latency.
- CPU usage.
- Heap used and RSS.
- Allocation rate.
- GC count, GC CPU, and pause time.
- Network bytes and backend calls if applicable.

Record JVM configuration, heap size, garbage collector, CPU quota, container memory limit, and workload generator settings.

### 12.2. Enable Telemetry Incrementally

Compare configurations step by step:

| Run | Configuration | Purpose |
|---|---|---|
| A | No instrumentation | Baseline |
| B | Java Agent, low trace sampling | Hook and basic trace cost |
| C | Trace sampling at 100% | Full recording/export cost |
| D | Traces + metrics | Metric instruments and aggregation cost |
| E | Traces + metrics + logs | Correlation and log pipeline cost |
| F | Target production configuration | Overhead after sampling, batching, and Collector |

Keep the workload identical across runs. Change only one group of settings at a time to isolate the source of cost increases.

### 12.3. Warm-Up and Repetition

The JVM needs warm-up time for the JIT compiler to optimize code. Do not treat measurements from the first few seconds as steady-state results.

Run multiple iterations, use the same measurement window, discard the warm-up interval, and compare medians or distributions. Record variance across runs; a difference smaller than measurement noise may not be meaningful.

### 12.4. Observation Tools

You can use:

- Java Flight Recorder (JFR) to inspect allocations, CPU samples, GC, and thread activity.
- JDK Mission Control to analyze JFR recordings.
- Async-profiler to profile CPU and allocations.
- GC logs or JFR GC events to evaluate pauses and allocation pressure.
- Load testing tools to generate a consistent request mix.
- Collector internal telemetry to observe queues, export failures, and process resources.
- Backend usage metrics to track ingest, storage, and query costs.

JMH is suitable for microbenchmarking small operations such as creating attributes or recording metrics. It does not replace end-to-end load testing because it does not fully simulate frameworks, networking, the Collector, and the backend.

### 12.5. Computing Overhead Against the Baseline

Percentage change for a metric can be computed as:

\[
Overhead(\%) = \frac{Value_{telemetry} - Value_{baseline}}{Value_{baseline}} \times 100
\]

For throughput, the inverse direction can be expressed as throughput loss:

\[
ThroughputLoss(\%) = \frac{R_{baseline} - R_{telemetry}}{R_{baseline}} \times 100
\]

Do not collapse CPU, latency, memory, and throughput into a single number if they involve different trade-offs. Report each metric and measurement condition separately.

## 13. Interpreting Results and Choosing Optimization Directions

| Observation | Possible cause | What to check |
|---|---|---|
| CPU increases when agent is enabled | Many instrumentation hooks or spans | Profile hot methods, check span volume |
| Allocations increase sharply | Attributes, events, log payloads, or object creation | JFR allocation profile |
| GC pauses increase | Queues/aggregations retaining objects or allocation bursts | Check live heap and GC logs |
| Collector RSS increases | Large queues, tail sampling, or batch buffers | Queue occupancy, memory limiter, decision wait |
| Request latency increases | Synchronous export or instrumentation on hot path | Check exporter and profiler |
| Network egress increases | High sampling, large batch payloads, or log volume | Check export rate, compression, and payload size |
| Backend storage grows | Trace volume, metric cardinality, or log retention | Check sampled spans, series count, and retention |
| Metric queries are slow | High cardinality or histogram dimensions | Reduce unnecessary dimensions and buckets |
| Queues frequently fill up | Slow backend ingest or prolonged retries | Compare input/export rates and backend capacity |
| Tail sampling drops increase | Insufficient memory or improper trace routing | Adjust capacity and policy |

Prioritize addressing root causes that generate excessive data or hot-path overhead. Increasing heap or CPU only helps when the bottleneck is genuinely capacity and the workload can be absorbed by additional resources.

## 14. Performance and Cost Control Checklist

- [ ] Measure a baseline before enabling instrumentation.
- [ ] Separate startup overhead from steady-state overhead.
- [ ] Measure CPU, throughput, p95/p99 latency, heap, RSS, allocation, and GC.
- [ ] Profile Java Agent hooks and hot instrumentation methods.
- [ ] Check the average number of spans per request.
- [ ] Avoid overly small spans or duplicate instrumentation of the same operation.
- [ ] Use head sampling or tail sampling based on investigation needs.
- [ ] Understand that tail sampling still requires the Collector to receive and buffer candidate spans.
- [ ] Keep attributes small, stable, and meaningful.
- [ ] Do not store large payloads or sensitive data in spans.
- [ ] Keep metric cardinality under control.
- [ ] Choose histogram boundaries based on SLOs and actual distributions.
- [ ] Use parameterized logging and avoid expensive formatting when log levels are disabled.
- [ ] Use `BatchSpanProcessor` appropriately for production.
- [ ] Size SDK queues and Collector queues separately.
- [ ] Monitor export failures, dropped telemetry, and queue occupancy.
- [ ] Evaluate compression based on CPU and network bandwidth.
- [ ] Measure Collector memory and disk, especially when using persistent queues/tail sampling.
- [ ] Benchmark with representative workloads after JVM warm-up.
- [ ] Repeat measurements and document JVM settings, CPU quotas, memory limits, and telemetry configuration.

## 15. Hands-On Exercise: Measuring Checkout Service Overhead

A Spring Boot checkout service is handling steady traffic. Measure the cost of adding OpenTelemetry through these steps:

1. Run a load test with telemetry disabled and record baseline throughput, p95/p99 latency, CPU, heap, RSS, allocation, and GC.
2. Enable the Java Agent with low trace sampling, keep the workload identical, and measure again.
3. Increase sampling to 100% to observe the full recording and export cost.
4. Enable metrics with normalized route, method, and status dimensions.
5. Enable structured logs with Trace ID/Span ID correlation.
6. Check spans/request, metric series, and log records/second.
7. Use JFR or async-profiler to identify the methods and allocation sites that increased the most.
8. Tune one factor: sampling, span attributes, batch size, or log level.
9. Re-run the same workload and compare against the baseline.
10. Document trade-offs between telemetry detail, application overhead, and Collector/backend costs.

The hands-on report should include a table:

| Metric | Baseline | Telemetry config | Difference |
|---|---:|---:|---:|
| Throughput | Measured | Measured | Percentage |
| p95 latency | Measured | Measured | Percentage |
| CPU | Measured | Measured | Percentage |
| Heap/RSS | Measured | Measured | Percentage |
| Allocation rate | Measured | Measured | Percentage |
| GC pause | Measured | Measured | Percentage |
| Exported spans/second | 0 or baseline | Measured | Record volume |
| Metric series | 0 or baseline | Measured | Record cardinality |
| Log records/second | Baseline | Measured | Record volume |

Do not fill in hypothetical numbers in the report. Use empirical measurements and explicitly document sampling configuration, Java Agent/SDK versions, Collector resources, backend, and measurement duration.

## Conclusion

OpenTelemetry costs arise from instrumentation hooks, span and context lifecycles, metric aggregation, log correlation, allocations, batching, exporting, and Collector/backend processing. Sampling, cardinality reduction, attribute limits, batch export, and log discipline help control costs, though each choice involves trade-offs in detail, latency, and investigative capability. A reliable decision-making process is to measure a baseline, enable telemetry signal by signal, profile CPU/allocation/GC, monitor queues and backend ingest, and then tune based on the actual workload of your Java/Spring Boot service.
