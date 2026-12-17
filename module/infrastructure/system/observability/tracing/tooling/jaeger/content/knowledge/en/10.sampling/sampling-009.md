# Tail Sampling to Prioritize Error or Slow Traces

Head sampling decides whether to keep or drop a trace right when the trace begins, usually at the OpenTelemetry SDK. While this saves resources early, it does not yet know whether the request will succeed or fail, or run fast or slow. **Tail sampling** defers the decision until the collector has received the trace's spans over a wait window. By observing the trace's outcome and attributes, the system can prioritize keeping error traces, slow traces, or traces matching business criteria.

In Jaeger v2, the ingest pipeline is built on the OpenTelemetry Collector. Tail sampling can be placed after the OTLP receiver and before the storage exporter. The processor temporarily buffers spans by trace ID, evaluates policies after the wait period, and forwards selected traces to the storage exporter. Jaeger UI can only query traces written to storage; traces dropped by the tail sampler will not appear in search results.

## 1. What Problem Does Tail Sampling Solve?

Suppose a system receives tens of thousands of requests per minute. Most requests finish normally and quickly, while a small fraction encounter errors or high latency. Storing all traces scales network, CPU, memory, and storage costs with total traffic. If head sampling keeps only a small random fraction, rare error traces can be dropped right from the start.

Tail sampling allows making decisions based on data observed after the request has executed:

- Keep traces with span status `ERROR`.
- Keep traces with duration exceeding a threshold, e.g., over one second.
- Keep traces belonging to critical services or environment groups.
- Keep traces whose business or technical attributes satisfy a condition.
- Sample a percentage of remaining traces to control storage volume.

Tail sampling fits when the goal is preserving ample evidence for anomalous cases while limiting normal trace volume. It does not automatically detect all application failures: if instrumentation fails to set span status, omits required attributes, or fails to send spans to the collector, policies lack the data needed to recognize them.

## 2. Comparing Head Sampling and Tail Sampling

| Criterion | Head Sampling | Tail Sampling |
|---|---|---|
| Decision timing | When trace/span begins | After collector receives spans and waits for an interval |
| Typical location | OpenTelemetry SDK in the application | Collector processor in the ingest pipeline |
| Data available for decision | Context and attributes present at start time | Status, duration, attributes, and received spans of the trace |
| Primary resources | Application, exporter, and upstream network | Memory, CPU, and temporary state inside the collector |
| Ability to keep rare error traces | Can miss them if trace is dropped before outcome is known | Can prioritize if error-related spans reach the processor |
| Latency before storage | Usually lower | Increases by decision wait duration and pipeline processing |
| Main risk | Dropping traces before final outcome is known | Full buffers, late spans, misrouting, or collector restarts |

Both methods can be combined, provided you understand that the tail sampler only evaluates data that reaches it. If the SDK head-samples and does not export a trace, the collector cannot recover that trace. When tail sampling at the collector is required, SDKs are commonly configured to send traces to the collector under an appropriate policy—such as the `always_on` sampler—leaving the final decision to the collector. This increases traffic to the collector, so the pipeline must be sized and protected accordingly.

## 3. Position of Tail Sampling in the Jaeger v2 Pipeline

High-level processing flow:

```text
Application / OpenTelemetry SDK
  create spans and export OTLP
          |
          v
      OTLP receiver
          |
          v
     memory_limiter
          |
          v
      tail_sampling
  buffer by trace ID
  wait decision_wait
  evaluate sampling policies
          |
          v
         batch
          |
          v
   storage exporter
          |
          v
     Trace storage
          |
          v
  Jaeger Query / UI
```

Tail sampling typically sits after memory protection steps and before the storage exporter. Other processors can be placed before or after depending on goals, but attributes required by policies must be present before the decision. If a processor drops spans or alters status/attributes before the tail sampler, policies evaluate the transformed data.

In Jaeger v2, component availability depends on which processors are compiled into the image/distribution. `tail_sampling` usually belongs to OpenTelemetry Collector Contrib. Do not assume every Jaeger v2 image includes this processor; verify that your deployed distribution contains the component and corresponding schema.

## 4. How Does the Tail Sampler Work?

Tail sampling does not know the exact moment a trace finishes. Spans may arrive out of order, arrive late, or be sent from multiple services. Therefore, the processor buffers spans in memory by trace ID and waits `decision_wait` before evaluating policies.

High-level process:

1. The receiver ingests spans and forwards them to the tail sampling processor.
2. The processor looks up the buffer by trace ID; if absent, it creates temporary state for the trace.
3. Subsequent spans of the same trace are appended to the buffer.
4. Once `decision_wait` expires, the processor evaluates policies against currently held data.
5. If a policy selects the trace, buffered spans are forwarded to the next processor/exporter.
6. If policies drop the trace, buffered spans are discarded from the storage path.
7. Temporary state is freed according to the processor's lifecycle and mechanisms.

Waiting does not guarantee every span of a trace has arrived. If a span arrives after the decision, behavior depends on the processor's version and decision cache state; late spans may not be handled identically to spans arriving before the decision. Therefore, pick the wait duration based on request durations, network latency, batch/export delays, and inter-service lag.

### Key Sizing Parameters

| Parameter | Meaning | Effect of Increasing |
|---|---|---|
| `decision_wait` | Time to wait before evaluating a trace | Better chance of catching late spans, but holds data in memory longer |
| `num_traces` | Maximum concurrent traces the processor expects to hold | Increases buffer capacity, but uses more memory |
| `expected_new_traces_per_sec` | Estimated rate of new traces arriving at processor | Helps processor size internal structures and resources for expected load |

These are not three parameters that can be chosen independently. Concurrent trace count is driven by new trace rate, wait duration, trace size, and long-running traces. Increasing `decision_wait` without expanding buffer capacity accordingly can push the processor into memory pressure and past limits.

## 5. Configuring Tail Sampling in Jaeger v2

The example below illustrates a pipeline with policies to keep error traces or high-latency traces while capping regular traces with a ratio policy. This is a sample config for distributions supporting `tail_sampling`; verify component availability, field names, and policy types in your deployed Jaeger v2/Collector version.

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024

  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 1000

      - name: sample-normal-traffic
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

  batch:
    timeout: 2s
    send_batch_size: 2048

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
```

In the example, a trace is kept if it satisfies the error policy, the latency policy, or the probabilistic policy. Independent policies in the list are typically combined so a trace is kept if any policy selects it; for complex policies, carefully review `composite` semantics and evaluation order for your processor version. The final ratio policy does not mean "keep only 5% after excluding error traces" across all configs; if explicit quota splitting among error, slow, and normal groups is required, use a composite policy or separate conditions to prevent unexpected overlap.

`limit_mib`, `num_traces`, `decision_wait`, and batch sizes here are illustrative values only. Real sizing must reflect new trace rates, spans per trace, attributes/events sizes, wait durations, and Pod memory limits. Full receiver, exporter, storage, and other extension configs must also exist in the Jaeger v2 file.

## 6. Policy to Prioritize Error Traces

The `status_code` policy selects traces based on span status. Example:

```yaml
- name: errors
  type: status_code
  status_code:
    status_codes: [ERROR]
```

A trace is selected when it has a span matching the error state as defined by the policy. For this policy to work, instrumentation must set span status to `ERROR` when an operation fails. A span carrying only the attribute `http.response.status_code=500` may not have status `ERROR` if instrumentation does not map or update the status accordingly.

With the Java OpenTelemetry API, you can record exceptions and set status:

```java
try {
    processOrder();
} catch (RuntimeException e) {
    span.recordException(e);
    span.setStatus(StatusCode.ERROR);
    throw e;
}
```

Do not mark every expected business error as a system error if query goals differ. Standardize status conventions across services so the tail sampler does not prioritize the wrong trace types.

## 7. Policy to Prioritize Slow Traces

The `latency` policy selects traces based on observed duration. Example keeping traces with latency of one second or more:

```yaml
- name: slow
  type: latency
  latency:
    threshold_ms: 1000
```

Trace latency is computed from the timestamps of spans received by the processor. If the start or end span is missing, the trace's observed span may not reflect the true full request duration. Clock skew across nodes can also distort timelines and durations.

Thresholds should align with SLOs or actual latency distributions. Too low a threshold can keep most traffic and defeat volume control; too high a threshold can miss operationally meaningful slow requests.

Multiple thresholds can be used by service or operation type, while avoiding overly broad policies that retain nearly all normal traffic. To distinguish critical endpoints, use attributes with stable conventions and matching policies.

## 8. Policies by Service, Attribute, and Span Count

Beyond status and latency, the tail sampling processor commonly supports policy types such as string attribute, numeric attribute, boolean attribute, span count, trace state, rate limiting, probabilistic, and OTTL conditions. Exact capabilities depend on version.

Example keeping traces from the payment service:

```yaml
- name: keep-payment-service
  type: string_attribute
  string_attribute:
    key: service.name
    values: [payment-service]
```

Example keeping traces with an attribute flagging priority requests:

```yaml
- name: keep-priority-request
  type: boolean_attribute
  boolean_attribute:
    key: request.priority
    value: true
```

Attribute policies can only evaluate resource/span attributes present at the processor before decision time. If a key is added by a processor placed after the tail sampler, the policy will not see it. Place resource detection, Kubernetes attributes, or relevant transforms before tail sampling if policies depend on that data.

The `span_count` policy can help keep traces with many spans or unusual fan-out. However, span counts are affected by instrumentation and late spans; do not use them as a substitute for trace quality checks.

## 9. Combining Policies and Avoiding Over-Retention

Multiple policies can match the same trace simultaneously. For instance, a trace may both have status `ERROR` and exceed the latency threshold. The kept result is still one trace, though policy metrics may record multiple matching conditions depending on processor implementation.

When designing policies:

- Identify groups guaranteed to be kept, such as errors or SLO-breaching requests.
- Identify groups suitable for ratio sampling to observe normal trends.
- Use stable attributes from trusted sources provided by instrumentation before the tail sampler.
- Avoid overly broad policies like keeping every trace of a very high-traffic service without a quota.
- Inspect overlapping policies and total expected kept trace volume.
- Use composite policies when AND/OR logic, rate limits, or per-group quotas are needed; verify syntax and semantics for your processor version.

Do not assume policy declaration order implies strict precedence. When exact quotas or priorities are required, express them explicitly via composite policies and test with sample traces for each branch.

## 10. Why Must the Same Trace ID Be Routed to the Same Tail Sampler?

A distributed trace can contain spans from multiple services and multiple upstream collectors. Each tail sampler instance maintains a local buffer in memory. If spans of the same trace are split across two tail sampler replicas, each replica only sees part of the trace and may make decisions on incomplete data.

In multi-replica deployments, trace ID-based routing is required so all spans of the same trace reach the same tail-sampling instance. A common pattern uses a front-end collector gateway receiving OTLP and a load balancing exporter with routing key `traceID` forwarding to the group of collectors running tail sampling.

```text
Applications
    |
    v
OTLP gateway / receiver
    |
    | route by trace ID
    v
Load balancing exporter
    |
    +------> Tail sampler A ----+
    |                           |
    +------> Tail sampler B ----+----> storage exporter --> storage
    |                           |
    +------> Tail sampler C ----+
```

The diagram only illustrates the routing principle. Load balancing exporter configuration, resolvers, protocols, and TLS depend on the Collector distribution. Running a single tail sampler replica simplifies routing but limits scalability and availability. Scaling multiple replicas without ensuring trace affinity degrades tail sampling decision quality.

When changing replica counts or resolver membership, evaluate whether hash/routing shifts will redirect spans of an already buffered trace to another instance. Rolling updates or autoscaling can affect traces currently awaiting decisions.

## 11. Memory, Latency, and Late-Arriving Traces

Tail sampling trades long-term storage cost for temporary buffer cost. Required memory depends on pending trace count, spans per trace, and span payload size.

Conceptual estimate:

```text
pending traces ≈ new traces per sec × decision_wait in seconds

buffer memory ≈ pending traces × average size per trace
```

This is only a starting estimate. Add overhead for maps/indexes, span objects, attributes, events, the decision cache, and other processors. Trace sizes vary unevenly, so measure under realistic load.

If `decision_wait` is too short:

- Spans from slow services or delayed networks may arrive after the decision has already been made.
- Latency or status policies may miss spans carrying the error/final duration.
- Traces may appear in storage missing branches or spans.

If `decision_wait` is too long:

- Traces stay in memory longer.
- Concurrent trace count grows.
- Traces take longer to appear in the Jaeger UI.
- On collector restart, more pending traces may be lost.

Choose the wait duration from real inter-service latency distributions, batch timeouts, and export retries. Do not pick a huge value merely to "wait safely for all spans"; the system lacks a global trace-completion signal guaranteeing every span has arrived.

## 12. Tail Sampling and Head Sampling in the SDK

For the tail sampler to evaluate thoroughly, spans must be sent to the collector. If the SDK uses a head sampler that drops most traces before export, the tail sampler only sees traces already selected upstream.

Example SDK configuration sending traces to a collector for tail sampling decisions:

```bash
OTEL_TRACES_SAMPLER=always_on
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway:4317
```

`always_on` ensures the SDK records and exports spans per exporter configuration, but increases ingest traffic substantially. Evaluate CPU, network, queues, collector capacity, and costs before enabling in production.

In multi-tier collector architectures, check whether upstream tiers apply any filter or sampling processors before the tail sampler. If an upstream processor already dropped spans, the downstream tail sampling tier cannot recover them. For multi-service traces, SDK sampler decisions and parent-based behavior must also align so child spans are not inadvertently dropped.

## 13. Metrics and Logs for Operating a Tail Sampler

Monitor tail sampling as a stateful, memory-intensive component. Signals to watch include:

- Newly buffered trace counts and traces currently awaiting decisions.
- Traces sampled and dropped per policy, if the processor emits corresponding metrics.
- Traces evicted or unable to be held due to exceeding limits.
- Collector memory and CPU usage.
- Accepted, refused, sent, and failed spans at receiver/exporter stages.
- Latency from application export until traces appear in storage/query.
- Late-arriving spans or decision cache warnings if the version emits such signals.

Exact metric names vary across Collector versions and distributions. Inspect the actual telemetry endpoint of your Jaeger v2 build rather than assuming a metric name always exists. Aggregate counters reveal trends; they do not tell which policy dropped a specific trace ID without detailed logs/debugging.

Avoid leaving detailed per-trace logging enabled long-term in production. When investigating, limit duration and test traffic, since per-trace logs generate heavy volume and can contain sensitive attributes.

## 14. Diagnosing Why Error or Slow Traces Are Not Kept

| Symptom | Causes to Check | Remediation |
|---|---|---|
| Error traces do not appear | SDK head-sampling dropped trace or span status is not `ERROR` | Check SDK sampler and how instrumentation sets status |
| Slow traces not kept | Spans arrive after decision wait, wrong timestamps, or threshold too high | Check wait window, clock sync, and actual latency |
| Traces have only partial spans | Spans split across multiple tail samplers or arrive late | Route by trace ID and tune decision wait |
| Collector memory rises / OOM | `num_traces`/decision wait too large or high trace rate | Re-size buffers, lower traffic, or scale resources carefully |
| Traces appear very late | Long decision wait or slow batch/export/storage | Measure per-stage latency and tune against SLOs |
| Too many normal traces kept | Overlapping policies or overly broad probabilistic policy | Review policy semantics and expected quotas |
| Error traces unmarked | Instrumentation only records HTTP status attribute | Set span status `ERROR` per conventions |
| Traces lost during collector rollout | In-memory buffers lost on Pod restart | Minimize rollout disruption, distribute replicas, and assess loss bounds |
| Traces missing metadata needed by policy | Attribute-enriching processor placed after tail sampler | Move enrichment step before tail sampler |

### Investigation Workflow

1. Obtain the trace ID from application logs or a test request.
2. Confirm the SDK exported all required spans and head sampling did not drop the trace.
3. Verify the gateway routed all spans with the same trace ID to the same tail sampler.
4. Check tail sampler logs and metrics around the time the trace passed through; confirm which policies evaluated.
5. Check whether status, duration, and attributes of spans reaching the processor satisfy policy conditions.
6. Confirm the trace did not exceed `decision_wait` before critical spans arrived.
7. Check the storage exporter and Query Service after the trace was selected.
8. If the trace still does not appear, run a test trace with explicit policy criteria, such as intentionally triggering an `ERROR` span in a test environment.

Do not conclude the tail sampler dropped a trace solely from an empty search result. The trace may not have been exported yet, may have been filtered upstream, sent to another replica, still be inside the wait window, or written to a different backend.

## 15. Hands-On Lab: Keeping Error Traces and Slow Traces

A controlled test can validate policies:

1. Configure an OTLP receiver and tail sampling processor in Jaeger v2 or a compatible Collector.
2. Configure the SDK to send traces to the collector without dropping traces before tail sampling within the test scope.
3. Generate a successful request with duration below the threshold; verify it is kept only if selected by the probabilistic policy.
4. Generate a test request with span status `ERROR`; verify the trace is kept by the `status_code` policy.
5. Generate a test request lasting longer than `threshold_ms`; verify the trace is kept by the latency policy.
6. Inspect processor logs/metrics and the Query API to verify results.
7. Send spans of the same trace across multiple services/collectors and verify they reach the same tail-sampling instance.
8. Try lowering `decision_wait` in the test environment to observe the impact of late-arriving spans.
9. Restore configs, disable debug logging, and evaluate memory/CPU under representative traffic.

When testing policies, use distinct trace IDs and wait sufficient processing time. Do not rely on probability to assert a single normal trace must be dropped; probabilistic sampling only ensures statistical ratios over large sets, not deterministic outcomes per request.

## 16. Production Deployment Principles

- Place the tail sampler before the storage exporter and after processors that populate metadata required by policies.
- Ensure SDKs do not drop traces needing evaluation before sending to the tail sampler.
- Route by trace ID so all spans of the same trace reach a single processor instance.
- Size `decision_wait`, `num_traces`, and `expected_new_traces_per_sec` from measured load and memory budgets.
- Monitor trace buffers, decisions, evictions, CPU, memory, export failures, and ingest lag.
- Base error/slow policies on reliable span statuses and timestamps.
- Use composite policies or explicit conditional structures when quotas across trace groups are needed; do not assume policy order implies precedence.
- Verify the `tail_sampling` component exists in the running Jaeger v2 distribution and check its version-specific schema.
- Plan for restarts/rollouts since tail sampling buffers typically live in memory and pending traces can be lost.
- Keep per-trace logs/debugging bounded and protect sensitive data.

Tail sampling helps Jaeger v2 prioritize critical evidence by waiting for trace data to reach the collector before deciding. Effectiveness depends on complete span delivery, accurate trace ID routing, adequately sized buffers, and policies that faithfully reflect the errors or latencies you need to observe. With proper sizing and monitoring, systems can retain anomalous traces at higher rates while keeping normal trace storage volume under control.
