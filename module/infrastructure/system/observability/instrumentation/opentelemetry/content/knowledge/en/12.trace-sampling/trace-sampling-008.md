# Policies Prioritizing Errors, Latency, or Critical Business Flows

A Java/Spring Boot system can generate millions of traces per day. Storing all traces aids full investigation, yet increases data transfer, storage, and query costs. Sampling at a fixed ratio reduces load, but can drop the exact requests that matter most: failing requests, unusually slow requests, or high-value business flows.

An effective sampling policy must distinguish two decision points. **Head sampling** decides right when the root span starts, before knowing whether the request will succeed or fail. **Tail sampling** waits for the trace's spans before deciding, enabling it to prioritize errors, actual latency, or business attributes recorded during the trace. Both approaches can work together, but data dropped at the source cannot be recovered by the Collector.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, the goal is to design policies that retain traces with high diagnostic value while keeping traffic and Collector resources under control.

## 1. Identifying Which Traces Are Worth Keeping

Groups of traces typically prioritized:

| Group | Retention Condition | Diagnostic Value |
|---|---|---|
| Error traces | Contains a span with status `ERROR` | Shows which service or operation produced the failure |
| Slow traces | Total trace duration exceeds threshold | Helps find bottlenecks and slow-responding dependencies |
| Critical business flows | Carries a marker attribute such as `app.business.priority=critical` | Ensures important transactions have traces available for inspection |
| Normal traffic sample | Small ratio selected by trace ID | Provides a baseline for normal behavior and trend comparison |

For instance, a checkout service might retain all error traces, all traces slower than 1.5 seconds, all traces of critical payment flows, plus 1% of normal traces. This policy preserves incident investigation data while maintaining a representative sample of daily operations.

Not every trace needs the same priority. Define operational goals upfront: incident debugging, SLO monitoring, auditing critical transactions, or baseline sampling. Sampling conditions should map directly to the questions the operations team needs to answer.

## 2. Head Sampling and Its Limits When Prioritizing Errors

A head sampler decides when a span is created. With `parentbased_traceidratio`, root spans are selected proportionally based on trace ID; child spans usually honor the parent's decision. This keeps decisions consistent across services within the same trace.

Java Agent or SDK Autoconfigure example:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.05
```

A value of `0.05` corresponds to roughly 5% of root traces selected by ratio. Downstream services using parent-based sampling continue following the sampled flag carried in trace context.

Head sampling has an important limitation: at the time the root span starts, the sampler does not know whether the request will fail or how long it will take. A selected request might complete quickly and cleanly; a dropped request might turn into a severe error later. Therefore, ratio-based head sampling cannot guarantee retaining all error or slow traces.

Head sampling remains suitable when:

- Telemetry traffic must be reduced directly at the application.
- Keeping only a sample of both successful and failing requests is acceptable.
- Cross-service consistency via parent-based sampling is desired.
- Critical flows can be identified at root span creation time and handled with an appropriate custom sampler.

If criticality is only known after business logic runs—such as after detecting an error or taking a fallback—a head sampler cannot use that information to alter its already-made decision. When prioritizing by final outcome, tail sampling is better suited.

## 3. Parent-Based Sampling Preserves Decisions Across Services

Suppose `checkout-api` creates a server span and calls `payment-api`, which then calls `ledger-api`. With parent-based sampling, the sampled flag in context propagated via `traceparent` governs downstream span decisions.

```mermaid
flowchart TD
    A[checkout-api: root sampler] -->|sampled=true| B[payment-api: honor parent]
    B -->|sampled=true| C[ledger-api: honor parent]
    D[checkout-api: root sampler] -->|sampled=false| E[payment-api: non-recording]
    E -->|sampled=false| F[ledger-api: non-recording]
```

This prevents one service from keeping spans while the next independently picks another ratio, leaving traces with missing segments. Services must agree on propagators and samplers. If a service starts a new trace or ignores parent context, the trace can fragment.

Parent-based sampling does not solve the problem of retaining error traces dropped upfront by a head sampler. When the root trace has the sampled flag off, downstream services typically continue not recording spans under the parent-based policy. The Collector cannot keep spans that were never sent to it.

## 4. Tail Sampling Decides After Observing the Trace

Tail sampling typically runs in the OpenTelemetry Collector. The Collector buffers incoming spans by trace ID for a period of time, waits for sufficient data, and then evaluates policies. Because it has observed error status, duration, and attributes, the Collector can prioritize traces based on actual outcomes.

A typical policy set can combine:

- **Status code:** retain traces containing an `ERROR` span status.
- **Latency:** retain traces whose duration exceeds a threshold.
- **String/numeric/boolean attribute:** retain traces carrying an attribute marking a critical business flow or operational condition.
- **Probabilistic:** retain a small percentage of remaining traces as a baseline.

With a list of independent policies, a trace is usually kept if it satisfies any single policy. When combined AND conditions are required, use `and` or `composite` policies supported by your Collector version. Verify exact semantics and component availability in the specific distribution being deployed.

## 5. Collector Example Retaining Errors, Slow Traces, and Critical Transactions

The example below keeps traces if they contain an error, exceed 1,500 ms in duration, are marked as critical transactions, or fall into a 1% baseline sample. `tail_sampling` processes traces only; metrics and logs have separate pipelines.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048

  tail_sampling:
    decision_wait: 15s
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
          threshold_ms: 1500

      - name: keep-critical-business
        type: string_attribute
        string_attribute:
          key: app.business.priority
          values: ["critical"]

      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 1

  batch:
    timeout: 5s

exporters:
  otlp:
    endpoint: trace-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
```

In this example:

- `keep-errors` keeps traces containing a span with status `ERROR`.
- `keep-slow-traces` keeps traces with duration exceeding the configured threshold.
- `keep-critical-business` keeps traces carrying attribute `app.business.priority=critical`.
- `baseline-sample` keeps a 1% sample for normal baseline data.
- `decision_wait` defines how long the Collector waits for spans before making a decision.
- `num_traces` and `expected_new_traces_per_sec` help the Collector size capacity for pending traces and incoming traffic.

This is an illustrative configuration. Component names, configuration fields, exporters, and policy capabilities depend on the Collector/distribution version. Validate configurations using the exact binary to be deployed and adjust memory limits for actual load. `insecure: true` is appropriate only for isolated test networks; real environments require proper TLS and authentication.

## 6. Applications Must Tag Errors and Critical Business Flows Properly

Tail sampling can decide only on the data the Collector receives. If an error span does not get status `ERROR` set, the `status_code` policy may fail to recognize that error. If a critical flow lacks an identifying attribute, attribute policies will not retain the trace as intended.

Example tagging a critical payment flow when creating a business span:

```java
Span span = tracer.spanBuilder("checkout.submit")
        .setAttribute("app.business.priority", "critical")
        .startSpan();

try (Scope scope = span.makeCurrent()) {
    checkoutService.submit(command);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

The `app.business.priority` attribute should have a small value set, such as `critical`, `standard`, or `background`. Place it on the root span or a business span guaranteed to appear in the trace. Do not use order IDs, customer IDs, emails, exact monetary amounts, or arbitrary values as policy values; they create high cardinality and risk leaking data.

For errors handled via fallback, set status according to each span's outcome. A failed attempt span may be `ERROR`, while the overall business span completes successfully. If the goal is to retain every trace with a recovered dependency failure, a `status_code` policy will keep the trace because the attempt span carries `ERROR`. If you only want end-to-end failures, design a policy based on a final outcome attribute or the status of the span representing the end-to-end operation.

## 7. Tail Sampling Requires Receiving All Spans of the Same Trace

A tail sampler needs spans belonging to the same trace to decide accurately. If spans of one trace are scattered across multiple independent Collector instances, each instance sees only part of the trace and can make wrong decisions.

When scaling tail sampling across multiple replicas:

1. Route by trace ID so every span of the same trace reaches the same tail-sampling instance.
2. Use a load-balancing layer supporting trace ID routing keys in front of the Collector pool.
3. Ensure all services send to that routing layer without bypassing it.
4. Monitor span loss, late spans, and decision wait times.
5. Re-verify routing when scaling replicas or changing topology.

```mermaid
flowchart LR
    A[Spring Boot services] --> B[OTLP ingress / load balancer]
    B -->|route by trace ID| C1[Tail sampler A]
    B -->|route by trace ID| C2[Tail sampler B]
    C1 --> D[Trace backend]
    C2 --> D
```

Do not use simple round-robin across multiple tail samplers if it can split spans of the same trace across different replicas. Exact load-balancing configuration depends on the Collector topology and resolver used.

## 8. How Should Head Sampling Be Configured When Using Tail Sampling?

If the goal is to retain all error or slow traces, spans must be sent to the Collector before the tail sampling decision. If the SDK head sampler sends only 5% of traces, the Collector can prioritize errors and slow traces only within that 5%.

For tail sampling that needs visibility across all traces, source configuration typically uses a sampler that retains all spans for Collector evaluation:

```bash
OTEL_TRACES_SAMPLER=always_on
```

Apply this consistently across services along the trace path. If a downstream service still uses a parent-based sampler and receives an unsampled flag from upstream, it may continue dropping spans before sending them to the Collector.

This increases OTLP traffic, CPU, memory, and bandwidth between applications and the Collector. Tail sampling shifts where the decision is made and consumes resources holding traces during the wait window; it does not eliminate initial collection overhead.

Alternative models can be chosen if resources are constrained:

- Keep full traces within a high-priority service group or business flow.
- Use ratio head sampling for normal traffic while accepting that errors dropped at the source cannot be recovered.
- Use a custom head sampler when criticality is known at root span creation, combined with tail sampling on transmitted data.
- Separate pipelines or Collector pools by workload class to limit blast radius and resource usage.

Do not set `parentbased_traceidratio` at the source with a low ratio and claim the Collector will capture all error traces. Traces not recorded and sent by the SDK never reach the tail sampler.

## 9. Custom Head Sampling for Pre-Known Critical Flows

Some business flows can be identified right at entry—for example, payment processing endpoints or sensitive administrative actions. If you need to shed load before the Collector, a custom sampler can inspect attributes supplied when creating the root span.

Key considerations:

- The sampler can use only information available at `startSpan()`.
- Attributes added after the span has started cannot change the head sampling decision.
- Custom samplers must be deployed, tested, and versioned like application code.
- Parent-based behavior should be preserved so downstream services honor the trace's decision.

Conceptually: if a request is already classified as `critical` before creating the root span, the sampler can choose `RECORD_AND_SAMPLE`; other requests are selected by ratio. This is custom logic in the Java SDK, not an automatic capability of `parentbased_traceidratio` achieved merely by adding an attribute afterward.

When using the Java Agent with standard sampler config via `OTEL_*`, do not assume complex business rules can be expressed via environment variables alone. Verify which custom sampler/integration hooks your agent version supports, or move decision logic to Collector tail sampling.

## 10. Choosing Meaningful Latency Thresholds

A fixed latency threshold set too low can keep most traces; set too high, it can miss degradations users already notice. Choose thresholds based on SLOs and actual duration distributions.

Examples:

- Standard read API with a p95 target under 300 ms: a 1,000 ms threshold can catch anomalous requests.
- Checkout API with a p95 target under 1 second: a 1,500 ms threshold may suit catching clearly slow traces.
- Background jobs running for minutes: require separate thresholds rather than sharing one with HTTP requests.

Do not apply a single latency threshold across all span types when normal processing times vary widely. You can group policies by service, route, or workload class using low-cardinality attributes. Also account for clock skew, missing spans, and late-arriving traces when analyzing duration.

## 11. Which Errors to Prioritize and at What Level?

A `status_code` policy typically retains a trace whenever any span carries status `ERROR`. That means a recovered error on a child span can still cause the whole trace to be kept. This is often desirable when investigating dependency failures, but can inflate retention rates if the application marks too many expected or normal business errors as `ERROR`.

Make clear distinctions:

| Situation Type | Representation | Policy Impact |
|---|---|---|
| Unrecovered technical error | Relevant span has status `ERROR` and exception event | Trace kept by status policy |
| Dependency failure with successful fallback | Attempt span has `ERROR`; business span succeeds | Trace still kept if policy checks any error span |
| Valid business rejection | Recorded via outcome/attribute per convention, not necessarily `ERROR` | Not retained as technical error unless a dedicated policy exists |
| Request ultimately fails | Business or server span reflects error per semantic conventions | Trace kept by status policy |

If you want to keep only end-to-end failing traces, you can set an attribute such as `app.operation.outcome=failure` on the business span and use an attribute policy. Ensure the attribute is set before the span ends and that the Collector receives that span.

## 12. Controlling Tail Sampling Costs and Limits

Tail sampling must hold spans in memory until a decision is made. Key cost factors include:

- New traces per second.
- Average spans per trace.
- Size of attributes and events.
- `decision_wait`.
- Concurrent traces held (`num_traces`).
- Exporter throughput and backend ingestion capacity.

If `decision_wait` is too short, the Collector may decide before important spans arrive. If it is too long, waiting traces accumulate and require more memory. If `num_traces` is too low for the load, the Collector may lack sufficient state to evaluate traces. If the backend slows down, exporter queues can also grow independently of the tail sampler.

Measure peak traffic, trace sizes, and trace completion times. Provision headroom for bursts, monitor dropped spans and memory pressure, and set memory limiters and queue caps. Never treat example values in sample configs as production sizing.

## 13. Monitoring Sampling Policies

A sampling policy itself must be observable. Monitor:

- Total traces ingested into the Collector.
- Traces retained and dropped per policy if your processor version exposes those metrics.
- Traces currently awaiting decision and overload indicators.
- Late-arriving spans or incomplete traces if corresponding indicators exist.
- CPU, memory, queue usage, and exporter errors.
- Retention rates of error traces, slow traces, and critical flows.

Compare internal Collector metrics against the backend to spot discrepancies between traces decided to keep and traces actually exported successfully. Collector health checks alone do not prove policies are retaining the intended kinds of traces.

## 14. Testing Policies with Controlled Scenarios

Before rolling out broadly, generate sample traces with clear conditions:

| Scenario | Attributes / Outcome | Expected Result |
|---|---|---|
| Normal request | No errors, below latency threshold, not critical | Kept only if hit by baseline sample |
| Error request | One span with status `ERROR` | Kept by `keep-errors` |
| Slow request | Trace duration exceeds 1,500 ms | Kept by `keep-slow-traces` |
| Critical flow | `app.business.priority=critical` | Kept by business policy |
| Critical and failing | Critical and has status `ERROR` | Kept; verify matching policy if diagnostic telemetry exists |
| Primary fails, backup succeeds | Attempt has `ERROR`, parent outcome success | Kept if policy keeps all error spans |
| Missing business attribute | Priority key absent | Not kept by critical policy |
| Late-arriving span | Part of trace arrives after `decision_wait` | Verify late-span behavior per version and topology |

Verify trace IDs and parent-child relationships in the backend. In particular, confirm all spans of a trace reach the same tail sampler; otherwise, policy results will not reflect the full trace.

## 15. Common Design Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Using low head ratio while expecting to keep all errors | Error traces dropped before Collector sees them | Send sufficient traces to tail sampler or accept explicit limitations |
| Failing to set span status `ERROR` | Error policy fails to recognize the trace | Instrument exceptions/status per span semantics |
| Marking all business rejections as errors | Retention rate inflates and creates noise | Distinguish technical errors from valid business outcomes |
| Omitting business priority attribute | Critical traces fail to match policy | Tag at root span or a stable business span |
| Using arbitrary values in attributes | Cardinality grows and management suffers | Use enums/small value sets, free of PII |
| Multiple tail samplers receiving same trace round-robin | Each instance sees only part of the trace | Route by trace ID |
| `decision_wait` too short | Spans missing at decision time | Measure trace completion time and raise wait appropriately |
| Capacity lower than peak traffic | Loss of trace state or data | Size for traces/s, spans/trace, payload size, and bursts |
| Assuming tail sampling costs nothing | Collector overloads receiving all traces | Measure CPU, memory, network, and exporter queues |

## 16. Policy Design Workflow for Java/Spring Boot

1. Classify traces to keep: errors, latency, critical business flows, and baseline.
2. Choose where decisions happen: head sampling, tail sampling, or a combination with understood limits.
3. If retaining errors/slow traces based on outcomes is required, ensure the SDK sends enough traces to the Collector.
4. Standardize `ERROR` status and exception events on responsible spans.
5. Set stable, low-cardinality, non-sensitive business priority attributes.
6. Configure tail-sampling policies with appropriate conditions and processing order.
7. Route all spans sharing a trace ID to the same tail-sampling instance.
8. Size `decision_wait`, `num_traces`, memory, and exporter queues from measured load.
9. Test normal, error, slow, critical, fallback, and late-span traces.
10. Monitor ingested/kept/dropped trace counts, dropped spans, and Collector resources after deployment.

With `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, a good policy keeps the data needed for operational questions: where errors occur, which requests are slow, and which business flows require investigation. Head sampling sheds load early without knowing future outcomes; tail sampling prioritizes by actual results yet needs complete spans and resources to wait for decisions. Combining both mechanisms properly allows Java/Spring Boot applications to control costs while preserving high-value traces.
