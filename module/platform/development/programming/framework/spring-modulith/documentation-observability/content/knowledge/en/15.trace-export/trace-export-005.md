# Sampling Before Export

## 1. Why Is Sampling Needed in Tracing?

In a Spring Boot application using **Spring Modulith**, a single request can traverse multiple application modules such as `orders`, `payments`, `inventory`, and `notifications`. Spring Modulith creates observations at module entry points; Micrometer Tracing can turn those observations into spans to track timing, errors, and relationships across processing steps.

Exporting every trace for every request causes data volume to grow rapidly: each request generates multiple spans, downstream services add more spans, and the backend must ingest, index, store, and serve queries for all of them. **Sampling** selects a representative subset of traces or prioritizes traces with high diagnostic value.

The **"Sampling Before Export"** lesson belongs to the **Export traces** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. It focuses on when the sampling decision is made, especially distinguishing **head sampling in the application/SDK** from **tail sampling in the Collector**, how to configure Spring Boot, and the trade-offs when trying to retain error or slow traces.

After this lesson, you will be able to:

- Explain sampling as the decision to record and export traces/spans, not an error-rate metric.
- Distinguish head sampling, tail sampling, and hybrid sampling.
- Configure sampling probability in Spring Boot, understand OpenTelemetry's default sampler, and understand the effect of parent context.
- Recognize cases where a trace is dropped before the exporter so the Collector cannot recover it.
- Design an appropriate OTLP sending path if tail sampling is needed in OpenTelemetry Collector.
- Verify sampling via logs, metrics, trace backends, and Spring Modulith module spans.

## 2. Where Does Sampling Happen in the Tracing Pipeline?

A typical pipeline:

```mermaid
flowchart LR
    A["Request / module invocation"] --> B["Micrometer Observation"]
    B --> C["Micrometer Tracing"]
    C --> D["Tracer SDK / sampler"]
    D -->|"Sampled"| E["Recording spans"]
    E --> F["Span processor"]
    F --> G["Exporter"]
    G --> H["Collector"]
    H --> I["Trace backend"]
    D -->|"Dropped"| X["No span data created for export"]
    H --> J["Tail sampling (if configured)"]
    J --> I
```

There are two critical sampling points:

1. **Head sampling:** decided very early, usually when the root span/trace is created in the SDK. Spans not selected may not be recorded and never reach the exporter.
2. **Tail sampling:** decided downstream, typically at the Collector, after receiving all or most spans of a trace. The Collector can inspect error status, duration, and attributes across the entire trace before keeping or dropping it.

Thus, **"sampling before export"** usually refers to head sampling in the application: the decision is made before spans reach the exporter. Tail sampling, by contrast, occurs **after data leaves the application and reaches the Collector**, yet before the Collector exports it to the final storage backend.

### 2.1. Do not confuse sampling with export

| Stage | Question | Example |
| --- | --- | --- |
| Instrumentation | Was an observation/span created? | The `inventory` module has a module entry observation. |
| Sampling | Is the trace/span recorded for export? | Root trace is selected with 10% probability. |
| Span processing | How are finished spans handled? | Batch processor groups spans before sending. |
| Export | Where are spans sent? | OTLP exporter sends to Collector. |
| Backend | How is data stored and queried? | Tempo/Jaeger displays the trace. |

If a trace is dropped by the SDK sampler, the exporter generally never receives that span. You cannot fix this simply by increasing exporter retries or queue size. Conversely, a sampled trace missing from the backend may point to exporter, network, collector, authentication, or backend issues.

## 3. Head Sampling: Deciding When the Trace Begins

**Head sampling** makes a decision based on information available at the moment the span/trace is created. With trace-ID-based probabilistic sampling, the sampler selects a configured fraction of traces; child spans generally follow the parent's sampling decision when a parent-based sampler is used.

Advantages:

- Lower resource overhead because dropped traces do not need full recording and export.
- Easy to configure in the SDK using a probability.
- Suited to high-traffic systems needing a representative sample of traffic.
- The decision can propagate across services via trace context and the sampling flag.

Limitations:

- When a request begins, the sampler does not yet know whether the request will succeed or fail.
- Cannot guarantee capturing all error traces or latency-threshold violations using random head sampling alone.
- If a trace is not recorded in the initial SDK, a downstream Collector cannot see that trace's full contents to decide to keep it.

For example, with a 10% probability, roughly one in ten traces will be selected in a sufficiently large population. This is a **probability**, not a guarantee that exactly one trace out of every ten requests is exported.

## 4. Configuring Sampling in Spring Boot

Spring Boot provides the property:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
```

Values range from `0.0` to `1.0`:

| Value | Meaning |
| --- | --- |
| `0.0` | Selects no new traces under the probabilistic sampler. |
| `0.01` | 1% probability. |
| `0.1` | 10% probability; current Spring Boot default. |
| `0.5` | 50% probability. |
| `1.0` | Selects 100% of new traces under the probabilistic sampler. |

By default, Spring Boot samples roughly **10% of requests** to avoid overloading the trace backend. The property above adjusts this probability. 100% sampling is useful locally or in low-load tests, but should not be used by default in high-traffic production.

### 4.1. Spring Boot with Brave

With OpenZipkin Brave, configure sampling probability using the common property:

```yaml
management:
  tracing:
    sampling:
      probability: 0.05
```

This example sets a 5% probability. The Brave sampler decides when a new trace is created; child spans within the same trace follow the propagated sampling context. Do not interpret `0.05` as "keep only 5% of errors" or "5% of slow requests."

### 4.2. Spring Boot with OpenTelemetry

Spring Boot supports configuring the OpenTelemetry sampler type via:

```yaml
management:
  tracing:
    sampling:
      probability: 0.05
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
```

Samplers supported by current Spring Boot:

| Sampler | Behavior |
| --- | --- |
| `always-on` | Selects all traces. |
| `always-off` | Drops all traces. |
| `trace-id-ratio` | Selects a fraction of traces per `management.tracing.sampling.probability`. |
| `parent-based-always-on` | Child follows parent if present; new traces without a parent are selected. |
| `parent-based-always-off` | Child follows parent if present; new traces without a parent are dropped. |
| `parent-based-trace-id-ratio` | If a parent exists, follows the parent's sampling decision; otherwise samples probabilistically. |

`parent-based-trace-id-ratio` is the default sampler described in current Spring Boot documentation for OpenTelemetry. When a request already carries a remote parent context, child services should not make an independent random decision that contradicts the parent; a parent-based sampler keeps the entire trace consistent.

### 4.3. Choosing configuration by environment

Example using profiles:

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
# application-prod.yml
management:
  tracing:
    sampling:
      probability: 0.05
```

These ratios are only **starting examples**, not universal recommendations. Actual ratios depend on throughput, spans per trace, retention, backend budget, and investigation needs. If your organization uses Collector tail sampling, SDK policies must be designed differently from head-sampling-only setups.

## 5. Parent-Based Sampling and Cross-Service Propagation

A distributed trace may start at `orders` and travel through `payments` and `inventory`. When trace context is propagated via HTTP/message headers, receiving services obtain information about the parent trace and its sampling decision.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as orders
    participant P as payments
    participant I as inventory
    participant X as Collector
    C->>O: HTTP request
    O->>O: Root sampler decides on trace T
    O->>P: HTTP + trace context
    P->>P: Parent-based sampler reads T's decision
    P->>I: HTTP + trace context
    I->>I: Continues T's sampling decision
    O->>X: Export sampled spans
    P->>X: Export sampled spans
    I->>X: Export sampled spans
```

If the root trace is selected, child spans typically continue to be recorded under parent-based sampling. If the root is dropped, child services may skip recording corresponding spans. That is why configuring consistent propagation across services is critical.

Spring Boot can automatically propagate trace context when you use auto-configured builders such as `RestClient.Builder` or `WebClient.Builder`. Creating uninstrumented HTTP clients manually can skip injecting trace headers. For message brokers, inject/extract context via headers using the corresponding integration.

**Note:** Propagating the sampling decision in trace context does not remove the need to verify executors/transports. If a listener switches threads and loses context, the trace may split or the sampler may fail to see the expected parent.

## 6. Tail Sampling: Deciding After Seeing Trace Data

**Tail sampling** defers the decision until the Collector has received enough data for a trace. It can then apply policies based on:

- Whether the trace contains a span with error status.
- Whether total trace duration exceeds a threshold.
- Whether the trace passes through a specific module or service.
- Whether diagnostic attributes are present, such as a new release or high-priority transaction type.
- A random fraction of healthy traffic kept as a baseline sample.

For example: always keep traces with errors or total latency above 2 seconds, while keeping only 5% of fast successful traces.

### 6.1. Why is tail sampling useful?

A head sampler cannot know a request's future. A tail sampler sees the final outcome:

| Scenario | Probabilistic head sampling | Error/latency tail sampling |
| --- | --- | --- |
| Fast, successful request | Kept or dropped probabilistically | Usually dropped or sampled at a low rate |
| Request fails in final listener | May already have been dropped at the root | Can be kept if the Collector receives enough spans |
| Request slow due to downstream module | Final duration unknown upfront | Can be kept if total duration exceeds threshold |
| Request needs attribute-based investigation | Can only use attributes known at start | Can decide based on attributes across received spans |

Tail sampling has **higher operational cost**: the Collector must hold trace data in memory during a wait window to assemble spans of the same trace before deciding. You must size capacity, decision wait time, concurrent trace count, and overload behavior.

### 6.2. Mandatory requirement: the Collector must see all spans of a trace

For accurate tail sampling decisions, spans of the same trace must arrive at the **same Collector instance**. If a load balancer sprays batches randomly across multiple Collectors, each instance sees only a fragment of the trace and can make wrong decisions.

When scaling multiple Collector gateways, OpenTelemetry recommends a **trace-ID-aware load-balancing exporter** to route spans sharing a trace ID to the same gateway. This is an advanced architecture; test scaling, gateway count changes, caching, and decision consistency thoroughly.

### 6.3. Configuring tail sampling in the Collector

Conceptual configuration example for OpenTelemetry Collector Contrib:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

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
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 2000
      - name: sample-healthy
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

exporters:
  otlp:
    endpoint: trace-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling]
      exporters: [otlp]
```

This is an **illustrative configuration example** that must be adapted to your actual Collector version and exporter/backend. Do not deploy `insecure: true` in production without a clear rationale and protected network; configure TLS/auth per infrastructure standards. Processors only run when declared in a pipeline as shown.

For tail sampling, applications must send the required spans to the Collector. If the SDK head sampler exports only 5% of traces, the Collector can only tail-sample within that received 5%; it **cannot recover the 95% dropped in the SDK**. To keep all errors with a tail policy, the SDK/agent generally needs to send full trace data to the tail-sampling tier, which then decides what to export onward.

With Spring Boot 4.2 and OpenTelemetry, you can configure the SDK sampler to send every new trace to the Collector:

```yaml
management:
  opentelemetry:
    tracing:
      sampler: always-on
```

With a probabilistic sampler configuration, setting `management.tracing.sampling.probability: 1.0` also selects 100% of new traces. In Spring Boot 3.5, the shared probability property is the common way to configure this. Services participating in the same trace must have compatible policies; if an upstream service drops a trace, a downstream service cannot reconstruct the missing upstream spans. Sending 100% of spans from applications to the Collector increases network and Collector load, so bound downstream export with tail-sampling policies, monitor memory/queues, and size infrastructure accordingly.

## 7. Hybrid Sampling: Combining Head and Tail

In very high-traffic systems, both tiers can be combined:

1. Head sampling at the application reduces initial ingestion volume, while keeping a ratio high enough for downstream goals.
2. Collector tail sampling prioritizes errors, high latency, or targeted traces.
3. Kept traces are exported to the backend.

However, if head sampling is too low, the tail sampler never sees the dropped traces. Hybrid sampling must explicitly define **which traces have a chance to reach the Collector** and **which traces may be discarded immediately at the SDK**.

| Model | Where is the decision made? | Can it select error traces after completion? | Cost/complexity |
| --- | --- | --- | --- |
| Head only | SDK/tracer at start | Not guaranteed | Low, easy to configure |
| Tail only | Collector after receiving trace | Yes, if enough spans reach Collector | Higher, requires memory and routing |
| Hybrid | SDK then Collector | Only for traces passing head sampling | Can balance cost, requires careful design |

## 8. How Does Sampling Affect Spring Modulith?

Spring Modulith Observability Core can create observations for application module entry points and event listeners. When a Micrometer Tracing handler is configured, these observations can become module spans.

Sampling decides **which traces are recorded and exported**, not whether a module is invoked:

- Events can still be published and listeners still run even if the request's trace is dropped by the head sampler.
- The `module.events.published` counter is a separate metric; trace sampling does not reduce event counters.
- If a `module.identifier=inventory` span is missing, the trace may have been sampled out, instrumentation may not cover that call site, context may have been lost, or the exporter may have failed.
- The module graph/Actuator describes module structure and is unaffected by trace sampling.

Example:

```text
orders publishes OrderPlaced
  module.events.published{module.identifier="orders"} increases

Trace T1: sampled -> module spans for orders/inventory exported
Trace T2: not sampled -> no spans exported

Both T1 and T2 may still have executed the business flow.
```

This is a critical distinction during investigations: **not finding a trace does not mean the business action did not happen**. Cross-check event metrics, logs, business state, and sampling rates.

## 9. Choosing a Sampling Policy by Goal

| Goal | Suitable Approach | Notes |
| --- | --- | --- |
| Local development | 100% sampling | Only under low load; easy to inspect all spans. |
| Staging | Higher than production, or 100% in tests | Watch cost and sensitive data. |
| Moderate-traffic production | Probabilistic head sampling | Choose rate from trace count, spans/trace, and budget. |
| Production needing error/slow trace capture | Tail sampling at Collector | SDK must send enough spans; monitor Collector. |
| Multi-service / polyglot | Parent-based sampling and unified propagator | Prevent services from making conflicting sampling decisions. |
| Auditing every transaction | Do not rely on sampled traces as the sole source | Use a dedicated durable business audit/event store. |

Sampling should never replace **metrics** for aggregate statistics. If you only need to know how many times an event was published or the error rate per module, metrics are far more suitable and cheaper than storing full traces.

## 10. Verifying Sampling in the Application

### 10.1. Check configuration

- Confirm tracer/bridge/exporter dependencies match your Spring Boot version.
- Read the active profile's `management.tracing.sampling.probability` value.
- If using OpenTelemetry on Boot 4.x, check `management.opentelemetry.tracing.sampler` and parent-based behavior.
- Check propagation format across services (W3C/B3) and instrumented client builders.
- Verify the exporter sends to the right Collector/backend.

### 10.2. Test with a sufficiently large request batch

At 10% probability, send a sufficiently large batch of test requests (e.g., 1,000 requests) and count the traces found in the backend. Expect an average around 100 traces, though actual counts can be higher or lower because sampling is probabilistic; do not expect an exact count of 100.

Test further:

1. Run the same request several times with 100% head sampling locally; verify all module spans appear.
2. Set sampling to 10%; send multiple requests; observe trace count drop while business metrics still reflect published events.
3. If Collector tail sampling is available, configure an error-retention policy; trigger an intentional failure in test and confirm the trace is kept when all spans reach the Collector.
4. Send requests across `orders` and `inventory`; verify parent-based sampling and propagation keep spans in the trace consistent.
5. Monitor Collector memory, queues, dropped spans, decision wait, and exporter errors.

### 10.3. Diagnosing missing traces

| Symptom | Possibility | How to Check |
| --- | --- | --- |
| Only ~10% of traces visible | Default 10% sampling is active | Check property and sampler. |
| Zero traces visible | `always-off`/0 probability, wrong exporter endpoint, or backend not receiving | Check sampler, exporter logs, network, and Collector. |
| Root trace exists but downstream spans missing | Propagation headers not sent/read or child sampled differently | Check W3C/B3, auto-configured client builders, and parent-based sampler. |
| Tail sampler drops error traces | SDK dropped trace before Collector, missing spans, or policy mismatch | Check SDK sampler, status codes, latency, and Collector pipeline. |
| Traces split across Collectors | Routing not keyed by trace ID | Use trace-ID load-balancing exporter/consistent routing. |
| Event metric increments without traces | Event ran, but trace was not sampled or exported | Cross-check event counters, sampling, and exporter. |
| Trace has module span without module attributes | Instrumentation/version/convention differs from expectations | Check Spring Modulith core, module API, and span attributes. |
| Collector uses high memory or drops spans | Tail sampling holds too many concurrent traces, mis-sized decision wait/limits | Tune capacity, memory limiter, trace routing, and sampling policies. |

## 11. Pitfalls to Avoid

- **10% sampling does not mean 10% of requests failed.** It is the fraction of traces selected for recording.
- **100% sampling is not a default production setting.** It can dramatically inflate span volume and backend costs.
- **Exporter retries do not recover traces dropped by the sampler.** The two stages serve different purposes.
- **Tail sampling cannot keep traces that never reached the Collector.** If the SDK dropped them, the Collector has no data to evaluate errors/latency.
- **Tail sampling needs enough spans of the same trace.** Misrouted spans cause Collectors to decide on incomplete traces.
- **A missing trace does not mean a module did not run.** Metrics, logs, and business data provide complementary evidence.
- **Never use traces as an audit ledger.** Sampling intentionally discards data; auditing requires dedicated durable persistence.

## 12. Key Takeaways

**Sampling is the decision to select traces for recording and export in order to control observability data volume.** In Spring Boot, `management.tracing.sampling.probability` configures sampling probability, with a current default of 10%. With OpenTelemetry, parent-based samplers help services respect the parent trace's decision.

**Head sampling** decides early in the SDK—efficient and simple to configure, but blind to whether a request will fail or be slow. **Tail sampling** decides in the Collector after seeing spans—capable of keeping error/slow traces, but requiring full data, memory, and trace-ID routing so all spans of a trace reach one Collector instance. If the SDK drops a trace before export, the Collector cannot recover it.

In Spring Modulith, sampling only affects recording and exporting module spans; event metrics and the module graph maintain their own roles. Choose a policy aligned with load, cost, and investigation goals, and verify using traces, logs, metrics, and business state rather than inferring from a single signal.

## References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): 10% sampling default, `management.tracing.sampling.probability`, OpenTelemetry samplers, and parent-based behavior.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): sampling and tracer configuration in Boot 3.5.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): rationale for sampling, head sampling, tail sampling, and selection criteria.
- [OpenTelemetry — Trace SDK specification](https://opentelemetry.io/docs/specs/otel/trace/sdk/): sampler decisions, recording spans, and exporter behavior.
- [OpenTelemetry Collector — Agent to Gateway](https://opentelemetry.io/docs/collector/deploy/other/agent-to-gateway/): trace-ID routing so tail sampling sees complete traces.
- [OpenTelemetry — Tail Sampling](https://opentelemetry.io/blog/2022/tail-sampling/): tail sampling processor configuration and full-span delivery requirements.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry observations/spans and event metrics.
- [Micrometer Tracing — Sampling and Propagation](https://docs.micrometer.io/tracing/reference/): tracer abstraction, sampling, and propagation in Micrometer Tracing.

> **Version boundaries:** Sampler properties and auto-configuration may differ between Spring Boot 3.5 and 4.x; Collector examples depend on distribution/version and backend. Always check documentation for your exact version, test in low-load environments, and monitor the Collector before rolling out production sampling policies.