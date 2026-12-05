# Consistent Sampling Across Services

## 1. Why Must Sampling Be Considered Across the Entire Trace?

An order-creation request may pass through multiple services:

```text
Client
  └─ order-service
      └─ payment-service
          └─ fraud-service
              └─ notification-service
```

If each service decides sampling independently, the tracing backend might receive only a fragment of the journey. For example, `order-service` records spans while `payment-service` drops them; or the final service records a span with no parent in the trace being viewed. Operators then see disconnected fragments and can easily draw wrong conclusions about timing, errors, or service relationships.

**Consistent sampling across services** means services coordinate around the same trace-level sampling decision so that spans belonging to one journey are recorded consistently. The core principle is: **the service initiating the trace decides sampling at the root; downstream services must respect the decision propagated via trace context**, unless the system deliberately adopts another sampling architecture such as tail-based sampling.

This lesson belongs to the **Sampling** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The module teaches how to use Spring Modulith to document application module boundaries and observe interactions in Spring Boot via the module graph, Actuator, event metrics, tracing, and context propagation. This lesson widens the lens from a single service to the entire path of a distributed trace.

After this lesson, you will be able to:

1. Distinguish root sampling from sampling decisions inherited from a remote parent.
2. Understand the sampled flag in W3C Trace Context and B3.
3. Configure Spring Boot so services share propagation formats and sampling policies.
4. Distinguish head sampling and tail sampling, and know the prerequisites for a tail sampler to receive complete spans.
5. Verify traces across multiple services and diagnose why a trace is partially missing.
6. Distinguish trace sampling from Spring Modulith aggregate metrics.

## 2. Root Sampling and Downstream Service Decisions

### 2.1. A Trace Has One Sampling Decision at Its Entry Point

When a request enters the system with no existing trace context, the first service starts a new trace and creates the root span. The sampler decides whether to record this trace according to configured policy, such as a 10% or 20% probability.

If the trace is sampled, spans are recorded and eligible for export to the backend. If not sampled, instrumentation may still maintain a non-recording context to pass the decision onward to downstream services, depending on the tracer/bridge.

When the request calls the next service, propagation headers carry the trace ID, parent span ID, and sampled state. The downstream service must **inherit the parent's decision** rather than rolling an independent sampling check at every hop.

```mermaid
flowchart TD
    A["Request enters order-service"] --> B["No parent: create root span"]
    B --> C{"Root sampler decides"}
    C -- "Sampled" --> D["Record and export span"]
    C -- "Not sampled" --> E["Do not record span"]
    D --> F["Send trace context via HTTP"]
    E --> G["Send unsampled context"]
    F --> H["payment-service inherits decision"]
    G --> I["payment-service stays unsampled"]
```

This prevents a trace from breaking into arbitrary pieces simply because it traverses multiple services.

### 2.2. Parent-Based Sampling

A **parent-based sampler** handles two cases:

- If the span being created has a parent (local or remote), the sampler inherits the parent's sampled/not-sampled decision.
- If there is no parent, the root sampler (*root sampler*) applies the configured probability or selection rule.

With OpenTelemetry, this is the role of `ParentBased` paired with a root sampler such as `TraceIdRatioBased`. With Brave, child spans normally inherit the existing trace's sampling decision. When using Micrometer Tracing, check the actual bridge/tracer and sampler for your Spring Boot version; if replacing with a custom sampler, ensure it does not arbitrarily override remote parent decisions.

**Do not configure every service as an independent root sampler for every request**, because downstream requests already have parents. If service B receives an unsampled trace yet decides to sample independently by probability, the backend might receive B's span without the beginning of the trace. If B receives a sampled trace yet drops its span, the trace ends up with a hole in the middle.

### 2.3. Must Every Service Have the Exact Same Sampling Probability?

Setting the same root sampling probability across services keeps policies easy to understand and consistent when requests can enter at any service. However, what matters even more is that **downstream services respect the parent decision**.

For example:

| Service | Root sampling probability | Role in request |
| --- | ---: | --- |
| `order-service` | 20% | Typical entry point |
| `payment-service` | 20% | Downstream, inherits parent |
| `fraud-service` | 20% | Downstream, inherits parent |

When a request originates at `order-service`, the 20% probabilities on payment and fraud should not be re-rolled for that trace. They must follow the incoming sampled flag. Their own probability applies only when they receive a new request **without a parent context** and start a root trace themselves.

Hence, "consistency" is not just copying the same number into YAML; it also requires compatible propagation formats, parent-based behavior, samplers, and exporter behavior.

## 3. How Is the Sampled Flag Propagated Over HTTP?

### 3.1. W3C Trace Context

With W3C, the `traceparent` header has the structure:

```text
traceparent: 00-{trace-id}-{parent-id}-{trace-flags}
```

In version `00`, the lowest bit of `trace-flags` is the sampled flag:

| Flags value | Typical interpretation |
| --- | --- |
| `01` | Sampled bit is set |
| `00` | Sampled bit is unset |

Example:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

The receiving service reads the header via its propagator, creates a new span sharing the trace ID, and points parent ID to the sender's span. When the receiving service calls another service, it injects the current span's context into the next request.

Do not manually tweak the sampled flag by string-concatenating headers. The tracer/propagator must manage trace context because the sampled flag is part of the context and must stay consistent with the SDK's recording state.

### 3.2. B3 Propagation

B3 can use a single combined header `b3` or multiple headers such as `X-B3-TraceId`, `X-B3-SpanId`, and `X-B3-Sampled`. The sampling decision is carried via the corresponding sampled/debug field.

Services must agree on how B3 is consumed/produced. Never assume single-header B3 and multi-header B3 are handled identically across every gateway or legacy library; verify actual formats at each hop.

### 3.3. Identical Trace IDs Alone Do Not Prove Consistent Sampling

When checking, inspect all of the following together:

- Is the trace ID identical across services?
- Does each service create its own span ID?
- Does the parent span ID point accurately to the preceding client/server span?
- Is the sampled flag preserved per the root decision?
- Are spans exported successfully to the backend?

A request can keep the same trace ID yet still miss a span in one service if a sampler dropped it, instrumentation was inactive, or the exporter failed. Or the span was recorded yet never reached the backend due to transport/export errors. Separate these cases during investigation.

## 4. Uniform Spring Boot Configuration Across Services

### 4.1. Use the Same Propagation Format

If all newer services support W3C, standardize on W3C as the produced format and ensure services consume W3C. Current Spring Boot defaults to producing W3C and can consume W3C, B3, and B3 multi-header; when an explicit policy is desired, configure it directly.

Example `application.yml` with an identical policy on each service:

```yaml
management:
  tracing:
    propagation:
      consume:
        - W3C
      produce:
        - W3C
```

This configuration fits a system where all services and gateways standardize on W3C. If a service must accept requests from a legacy B3 service, add B3 to the consume list of the integrating service; you can still keep W3C as the standard produce format.

Never configure service A to produce only B3 while service B consumes only W3C. Unless a gateway translates formats, downstream will fail to extract parent context and will start a new trace.

### 4.2. Standardize Root Sampling Probability

Example for staging, selecting 20% of root traces:

```yaml
spring:
  application:
    name: order-service

management:
  tracing:
    sampling:
      probability: 0.2
    propagation:
      consume:
        - W3C
      produce:
        - W3C
```

In `payment-service` and `fraud-service`, configure the same root probability if they can receive independent external requests:

```yaml
spring:
  application:
    name: payment-service

management:
  tracing:
    sampling:
      probability: 0.2
    propagation:
      consume:
        - W3C
      produce:
        - W3C
```

`sampling.probability` in Spring Boot is a sampling probability, not a span count cap or a guaranteed exact per-minute percentage. For instance, 0.2 means the sampler is configured to pick roughly 20% of root traces according to the tracer's algorithm. Over a short window, observed ratios can be noticeably higher or lower.

Spring Boot's default sampling probability is typically **0.1 (10%)**. Do not rely on implicit defaults if services run different versions or custom samplers; declare the intended policy explicitly and inspect effective runtime config.

### 4.3. Create Shared Configuration

To avoid each service copy-pasting YAML and drifting over time, manage shared properties in:

- A shared platform Spring Boot config or config server.
- Shared Helm values / Kubernetes ConfigMaps for tracing policy.
- An internal configuration library providing only default sampling/propagation, allowing deliberate service overrides.

Example policy table:

| Property | Standardized value | Allowed exceptions |
| --- | --- | --- |
| Produce format | W3C | Legacy gateways requiring B3 |
| Consume format | W3C | B3/B3_MULTI on legacy integration services |
| Root sampling probability | 0.2 staging | 1.0 in local tests; lower in production per budget |
| Parent decision | Respect remote parent | Only altered by reviewed sampling design |
| Service name | Stable name per service | Never use pod ID as service name |
| Export destination | Environment's OTLP Collector | Varies by environment, not arbitrarily per service |

Services do not strictly need the exact same exporter URL if deployment topologies differ, but they must ship to compatible pipelines without dropping traces.

## 5. Head Sampling and Tail Sampling

### 5.1. Head Sampling

**Head sampling** makes the sampling decision at the start of the trace, before knowing the entire journey and final outcome. The Spring Boot property `management.tracing.sampling.probability` typically configures application-side sampling probability.

Advantages:

- Early decision, lowering span-recording overhead right away.
- Simple to deploy in SDKs and services.
- When downstream respects the parent, traces remain consistent across multiple services.

Limitations:

- Does not know whether the request will error or run unusually slow at decision time.
- A trace dropped at the head usually cannot be fully recovered by a tail sampler if spans were dropped at the SDK.
- Rare yet critical requests may go unrecorded solely due to probability.

### 5.2. Tail Sampling

**Tail sampling** waits to receive a trace's spans before deciding to keep or drop based on full information, such as:

- Keep traces containing error spans.
- Keep traces exceeding 2 seconds total duration.
- Keep a percentage of normal traces.
- Keep traces carrying business attributes matching a policy.

Tail sampling is typically implemented in the OpenTelemetry Collector or observability backend, not merely by changing `management.tracing.sampling.probability` in each service.

For tail sampling to evaluate a complete trace:

1. SDKs/services must send complete spans to the collector; avoid early head-sample drops.
2. The collector needs to receive spans of the same trace within an appropriate wait window.
3. Spans of the same trace must be routed to the same tail-sampling decision point / collector worker (typically via trace-ID load balancing).
4. Memory, decision wait, concurrent trace limits, and overflow policies must fit the load.
5. If one service fails to export or spans arrive after the wait window, traces may still be incomplete even with tail sampling enabled.

```mermaid
flowchart LR
    A["order-service"] --> C["OTel Collector"]
    B["payment-service"] --> C
    D["fraud-service"] --> C
    C --> E{"Tail sampling policy"}
    E -->|"Error / slow"| F["Keep trace"]
    E -->|"No match"| G["Drop trace"]
    F --> H["Trace backend"]
```

**Do not combine low head sampling with the expectation that a tail sampler will catch every error.** If `order-service` drops a trace at the SDK and sends no spans, the collector has no data to decide to keep it. A typical tail-sampling architecture sends all spans to the collector and lets the collector decide; this increases collector/network load and requires a dedicated capacity budget.

## 6. How Are Spring Modulith, Module Spans, and Event Metrics Affected?

Spring Modulith can instrument calls passing through Spring components belonging to application module APIs, creating module invocation observations/spans. When Micrometer Tracing is configured, these spans follow the active sampling/tracing context.

This means:

- If the root trace is sampled and downstream preserves the decision, module spans can appear in the same trace.
- If the trace is not sampled, module spans may not be recorded/exported, even though the module call still ran.
- If instrumentation does not pass through a supported Spring bean/proxy, spans may not be created regardless of sampling.
- If a module span is recorded yet the exporter fails, the backend still will not display the span.

**Event metrics are separate data from trace sampling.** The `module.events.published` counter counts instrumented event publications; it is not scaled down by the trace sampling ratio. A system can record 100% of event counters while storing only 20% of traces. Never multiply the counter by 5 to estimate trace counts or successful transactions.

| Observability source | How does sampling affect it? | Question answered |
| --- | --- | --- |
| Module graph / `/actuator/modulith` | Independent of trace sampling | What are the modules and static dependencies? |
| Event metrics | Independent of trace sampling | How many events were published? |
| Module spans / distributed traces | Yes | Which modules/services did a specific request traverse? |
| Log correlation | Depends on logging and trace context; not necessarily sampled identically to trace export | Which logs belong to a request/trace? |

## 7. Verifying Consistent End-to-End Sampling

### 7.1. Test Scenario

Run three services—`order-service`, `payment-service`, and `fraud-service`—with:

- Compatible tracer/bridge versions.
- W3C produce/consume enabled.
- Root sampling probability `1.0` locally for easy observation.
- Export pointing to the same backend or collector pipeline.
- Auto-configured HTTP client builders and active server instrumentation.

Send a request to `order-service`; follow the trace through payment and fraud. Once confirmed working, change root probability to `0.2` and send many independent requests.

### 7.2. Sampled and Not-Sampled Verification Matrix

| Scenario | Incoming context | Expected downstream outcome |
| --- | --- | --- |
| External request without trace context | order creates root, sampler selects sampled | Payment and fraud inherit sampled; spans recorded if exporters work |
| External request without trace context | order creates root, sampler selects not sampled | Downstream inherits not sampled; does not record an independent trace |
| Request with W3C sampled flag on | order receives sampled remote parent | Downstream continues same trace and keeps sampled decision |
| Request with W3C sampled flag off | order receives unsampled remote parent | Downstream respects unsampled decision |
| Request uses B3 while service consumes W3C only | Fails to extract parent per config | May start a new root trace; must fix consume/format |
| Gateway strips trace headers | Downstream sees no parent context | Trace splits even if services share the same sampling probability |

You can test W3C headers with test requests:

```powershell
# Remote parent marked sampled
curl.exe -X POST http://localhost:8080/orders -H "traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"

# Remote parent marked not sampled
curl.exe -X POST http://localhost:8080/orders -H "traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-00"
```

Reusing the same synthetic trace ID across two requests is solely for illustration; in real tests, generate a fresh ID per trace so the backend does not merge data from separate test runs. Results depend on whether the sampler respects remote parents and the propagator is configured properly.

### 7.3. Inspecting Spans

In the trace backend, confirm:

1. Services belonging to the same request share the same trace ID.
2. Payment's server span has the client span created by order as its parent.
3. Fraud's span continues beneath the corresponding client/server span.
4. Spans are recorded consistently according to the sampled decision.
5. Each service has a distinct, stable, recognizable service name.
6. If spans are missing, inspect exporters/collectors and instrumentation before blaming sampling.

A completely missing trace may indicate an unsampled request; a partial trace may indicate sampling ignoring the parent, stripped headers, inactive instrumentation, or exporter failures. Classify using logs, headers, and effective configuration.

## 8. Diagnosing Inconsistent Sampling

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Order has span, payment does not | Downstream applied its own sampler and dropped span; payment instrumentation/exporter failed | Check parent-based behavior, remote sampled flag, exporter |
| Order unsampled yet payment has trace | Downstream resampled remote parent or headers were lost causing a new root | Check sampler and headers through gateway |
| Different trace IDs across services | Context not injected/extracted or incompatible propagation format | Check W3C/B3, HTTP client builder, ingress |
| Same trace ID yet missing middle span | Span dropped, uninstrumented, or export failed | Inspect sampled decision, module spans, exporter logs |
| Some requests have traces, others do not | Root probability below 1, probabilistic sampling | May be expected behavior; check sampled flag |
| Each service shows wildly different trace rates | Independent entry points, config drift, custom samplers, or uneven scrape/backend | Compare effective config and root/downstream roles |
| Tail sampler misses error traces | SDK head-dropped, spans arrived late, or trace split across collector workers | Check head sampling, decision wait, trace-ID routing |
| Trace backend missing a service | Service not exporting, wrong endpoint, TLS/auth or quota failure | Check exporter, collector receiver/exporter, and logs |
| Dashboard event count stays high while traces are few | Metrics are not subject to trace sampling | Normal difference between metrics and traces |

### 8.1. Root-Cause Flowchart

```mermaid
flowchart TD
    A["Trace missing spans in a service"] --> B{"Are trace IDs identical?"}
    B -- "No" --> C["Check HTTP propagation / gateway / format"]
    B -- "Yes" --> D{"What is parent sampled flag?"}
    D -- "Not sampled" --> E["Check if downstream respects parent"]
    D -- "Sampled" --> F{"Did service record span?"}
    F -- "No" --> G["Check instrumentation / custom sampler"]
    F -- "Yes" --> H["Check exporter / collector / backend"]
```

## 9. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Setting 20% on every service guarantees traces have all spans." | Still requires working propagation, parent-based decisions, instrumentation, and exporters. |
| "Downstream should re-sample at 20%." | Downstream has a parent so it inherits the trace's decision rather than rolling independently. |
| "Sampled flag on means the trace is guaranteed to be in the backend." | Exporters, collectors, networks, and backends can still drop spans. |
| "No visible trace means the request did not run." | The trace may have been sampled out; metrics/logs/business data may still record it. |
| "100% sampling in production is always best." | Increases ingest, storage, and processing costs; policy must match load. |
| "Tail sampling recovers every trace dropped by the head sampler." | The collector cannot select a trace if the SDK never sent the required spans. |
| "Event counters also record only 20% when trace sampling is 20%." | Event metrics are independent of trace sampling. |
| "Identical trace IDs prove parent-child links are right." | Must also verify span IDs, parent IDs, and timeline. |
| "Every service must use the exact same export URL." | Pipelines can differ as long as data reaches compatible backends/collectors without splitting traces. |

## 10. Practical Checklist

- [ ] Identify which services normally start root traces and which receive remote parents.
- [ ] Understand root samplers and parent-based samplers; downstream respects parent decisions.
- [ ] Choose a standard propagation format (e.g., W3C) and configure compatible produce/consume settings.
- [ ] Explicitly document root sampling probability used in each environment.
- [ ] Verify custom samplers do not unintentionally override remote sampled decisions.
- [ ] Test sampled/not-sampled behavior using W3C or B3 headers in a test environment.
- [ ] Verify trace ID, span ID, parent span ID, and service name end-to-end across a request.
- [ ] Distinguish SDK head sampling from collector tail sampling.
- [ ] If using tail sampling, ensure the collector receives complete spans and routes by trace ID.
- [ ] Never derive event counts from trace sampling rates; event metrics and the module graph have separate lifecycles.
- [ ] Monitor exporter/collector errors, observed sampling rates, and missing span counts.

## 11. References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): sampling probability, propagation, and Micrometer Tracing configuration.
- [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `management.tracing.sampling.*` and `management.tracing.propagation.*`.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): head sampling, parent-based sampling, and trace sampling concepts.
- [OpenTelemetry Java — Sampler](https://opentelemetry.io/docs/languages/java/sdk/#sampler): sampler configuration for the Java SDK.
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`, trace flags, and propagating sampled state.
- [Micrometer Tracing — Reference](https://docs.micrometer.io/tracing/reference/): tracing bridges, samplers, and propagation.
- [OpenTelemetry Collector — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): tail sampling policies, decision wait, and collector configuration.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module spans and event metrics.
