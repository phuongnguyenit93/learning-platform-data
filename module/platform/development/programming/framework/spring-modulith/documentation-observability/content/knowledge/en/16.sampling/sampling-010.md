# Evaluating Traces Missing Due to Sampling

> **Chapter:** Sampling  
> **Context:** Spring Modulith adds module entry spans and event metrics to observe interactions between application modules in a Spring Boot application. When a trace fails to appear in the backend, the cause may be sampling, instrumentation, propagation, the exporter, or the storage system. This lesson guides you through identifying when a trace was intentionally dropped by sampling and choosing an appropriate sampling policy.

## Learning Objectives

After this lesson, you will be able to:

1. Explain trace sampling and why Spring Boot defaults to sampling only a fraction of requests.
2. Distinguish **head sampling** at the SDK from **tail sampling** at the OpenTelemetry Collector.
3. Interpret `management.tracing.sampling.probability`, trace flags, and parent-based sampling.
4. Distinguish an unsampled trace from an uninstrumented span, lost context, failed export, or delayed backend visibility.
5. Understand why trace sampling does not reduce the module graph or event metrics.
6. Choose sampling rates, policies for keeping error/slow traces, and controlled tail-sampler operations.

## 1. Why Might a Trace Not Appear?

Suppose the `shop-service` application has application modules `orders`, `pricing`, `payments`, and `inventory`. When an order request traverses multiple modules, Spring Modulith and Micrometer Tracing can create spans describing module entry points. However, not every execution is sent to the trace backend.

A tracing pipeline may include:

```mermaid
flowchart LR
    A["HTTP request / event listener"] --> B["Instrumentation<br/>Spring Modulith + Micrometer"]
    B --> C["Sampler at SDK"]
    C -->|"Record / sample"| D["Span processor + exporter"]
    C -->|"Drop"| X["Do not send trace"]
    D --> E["Collector"]
    E --> F["Trace backend"]
```

A trace may fail to appear for many reasons:

- **Sampling:** the sampler decided not to record/export the trace.
- **Instrumentation:** the execution path did not pass through an instrumented point, so no matching module span exists.
- **Context propagation:** spans were created in a different trace because context failed to propagate across an executor or transport.
- **Exporter/Collector:** spans were created, yet queues filled up, timed out, hit network errors, or the Collector dropped data.
- **Backend/query:** data has not finished ingesting, the query targets the wrong service/time range/tenant, or retention expired.

Never look at an empty trace UI and immediately conclude Spring Modulith is not producing observations.

## 2. What is Sampling?

**Sampling** is the process of selecting a subset of traces to store and send to the tracing system. The goal is retaining enough data for investigations while controlling:

- Storage volume and retention duration.
- Bandwidth between applications, Collectors, and backends.
- CPU, memory, and export costs.
- The volume of data operators must search through.

Spring Boot defaults to sampling roughly **10% of requests** to avoid overloading the trace backend. You can adjust the ratio with:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
```

`probability` accepts values from `0.0` to `1.0`:

| Value | Meaning |
| ---: | --- |
| `0.0` | Sample no root traces under this ratio |
| `0.01` | Roughly 1% of eligible root traces selected |
| `0.1` | Roughly 10% |
| `0.5` | Roughly 50% |
| `1.0` | Sample 100% of eligible root traces |

The ratio is a probability, not an exact quota per minute or per batch of 100 requests. Over a small sample, the actual trace count can deviate significantly from expectation.

### 2.1. Probability Example

If there are 1,000 independent root traces and sampling probability is 10%:

```text
Expected traces    = 1,000 × 0.1 = 100
Standard deviation = sqrt(1,000 × 0.1 × 0.9) ≈ 9.5
```

The outcome might be 91, 105, or 112 traces; there is no guarantee of exactly 100 traces. At low traffic, a period may pass with zero visible traces even while sampling is working properly.

### 2.2. Trace Sampling Does Not Stop Requests from Running

When the sampler decides to drop a trace, the application still executes business logic:

- Controllers still process requests.
- Beans in `orders`, `pricing`, or `payments` are still invoked.
- Events are still published and listeners can still run.
- Transactions, databases, and side effects remain governed by application logic.

Sampling only decides **which tracing data is recorded/exported**, not whether business logic executes.

## 3. Head Sampling at the SDK

**Head sampling** makes an early decision when a trace starts, typically at the root span or when upstream context arrives. In Spring Boot, `management.tracing.sampling.probability` controls trace sampling probability per sampler configuration.

Example:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
```

With head sampling:

1. The SDK receives or creates a trace context.
2. The sampler decides whether to record/export or drop the trace.
3. The decision propagates with context so child spans behave consistently.
4. If selected, subsequent spans are recorded and handed to the exporter.

Advantages:

- Fast decision, low overhead.
- Reduces span counts right inside the application.
- Easy to deploy with many backends and minimal centralized memory requirements.

Limitations:

- The decision happens **before knowing the final request outcome**.
- Cannot rely solely on an error near the end of a request to keep a trace if the trace was dropped at the start.
- Total final latency is unknown when the root span is created.
- A trace dropped at the SDK cannot be recovered later by a Collector tail sampler.

### 3.1. Example of a Trace Dropped at the Start

```text
Request starts
  |
  +-- Head sampler decides DROP
        |
        +-- orders.checkout still runs
        +-- pricing.calculate still runs
        +-- payments.authorize still runs
        +-- Event is still published
        |
        +-- No complete trace sent to backend
```

This is why a request can succeed or fail in application logs while having no trace in the UI.

### 3.2. A Missing Trace Does Not Prove the Sampler Dropped It

Head sampling is only one possibility. If probability is `1.0` and traces are still missing, inspect instrumentation, the exporter, the Collector, and the backend. Setting 100% does not fix a wrong OTLP endpoint, queue overflow, or a Collector rejecting data.

## 4. Parent-Based Sampling and Trace Context

In multi-service applications, a trace may start at a gateway or upstream service and enter `shop-service`. The sampler must handle the relationship to the parent's sampling decision.

With a **parent-based sampler**, child spans normally inherit the parent's sampled decision:

- Parent sampled: child continues being sampled via the parent-sampled branch.
- Parent not sampled: child normally is not sampled via the parent-not-sampled branch.
- No parent: the root sampler applies the configured root probability or policy.

This prevents a trace from splitting into pieces with conflicting sampling decisions across services.

### 4.1. W3C `traceparent` and the Sampled Flag

W3C Trace Context passes the trace ID, parent span ID, and flags via an HTTP header:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

In this example:

- `00`: header version.
- `4bf92f3577b34da6a3ce929d0e0e4736`: trace ID.
- `00f067aa0ba902b7`: sender's span ID.
- `01`: flags with the sampled bit set.

If the sampled flag is `00`, a parent-based sampler at the receiving service may continue omitting spans. If flags are `01`, the receiving service normally continues the selected trace.

Never manually rewrite `traceparent` headers to force sampling in production. Arbitrary flag edits can split traces, skew costs, or break upstream sampling policies.

### 4.2. Boot 3.5: Sampling Probability

With Spring Boot 3.5, the basic property is:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
```

The default in Spring Boot 3.5 documentation is `0.1`. When testing in a lab:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

Raising to `1.0` samples eligible root traces; it still does not guarantee every span reaches the backend because exporters and infrastructure can still fail.

### 4.3. OpenTelemetry Samplers on Spring Boot 4.x

Spring Boot 4.1 allows choosing the OpenTelemetry sampler via `management.opentelemetry.tracing.sampler`. Documented options include:

| Sampler | Behavior |
| --- | --- |
| `always-on` | Sample every trace |
| `always-off` | Drop every trace |
| `trace-id-ratio` | Sample a ratio of traces based on `management.tracing.sampling.probability` |
| `parent-based-always-on` | Follow parent decision; if no parent, sample |
| `parent-based-always-off` | Follow parent decision; if no parent, drop |
| `parent-based-trace-id-ratio` | Follow parent; if no parent, apply trace-ID probability |

The default sampler documented in Boot 4.1 is `parent-based-trace-id-ratio`.

Example:

```yaml
management:
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
  tracing:
    sampling:
      probability: 0.1
```

Do not copy `management.opentelemetry.tracing.sampler` over to Boot 3.5 if that version does not expose the matching property. Verify your Spring Boot minor version and active configuration metadata.

## 5. How Does Sampling Affect Module Spans?

Spring Modulith creates module entry observations for supported module entry points, such as module API bean calls and event listeners. When a tracing handler creates spans from observations, those spans remain subject to the trace's sampling decision.

Suppose:

```text
HTTP POST /orders
└── orders.Checkout.place
    ├── pricing.QuoteService.quote
    └── payments.PaymentService.authorize
```

If the root trace is dropped by the head sampler, module entry spans may not be recorded/exported to the trace backend. That does not mean those methods failed to execute.

If the trace is sampled yet only one module span is missing, check:

- Did the call truly cross an instrumented module entry point?
- Did the call pass through a Spring bean/proxy or was it a self-invocation?
- Was the module span created yet dropped by a filter/exporter?
- Was the child span split into another trace due to context propagation?

### 5.1. Sampling Does Not Alter the Module Graph

`/actuator/modulith` exposes the application module and dependency model. This is structural data discovered from the application, not sampled trace data.

```text
GET /actuator/modulith
```

If the endpoint continues listing `orders`, `pricing`, and `payments`, dropping traces via sampling does not make modules disappear from the graph.

### 5.2. Trace Sampling Does Not Reduce Event Metrics

Spring Modulith exposes event metrics such as:

- `module.events.published`
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`

These are Micrometer counters for published events. Trace sampling does not filter these counters. Consequently, you can observe:

| Module graph | Event counter | Trace backend | Interpretation |
| --- | --- | --- | --- |
| Module present | Increments | Trace present | Evidence of structure, publication metric, and stored trace |
| Module present | Increments | No trace | Event recorded; trace may be sampled out or failed export/query |
| Module present | Unchanged | Trace present | Traces can still be created for requests that publish no events |
| Module present | Increments | Trace present yet listener span missing | Listener uninstrumented, didn't run, or span lost in pipeline |

Never use trace counts in place of event counters or business outcomes.

## 6. Head Sampling vs. Tail Sampling

Head sampling decides at the start of the trace. **Tail sampling** waits for additional spans of the trace before deciding to keep or drop based on final characteristics such as status, latency, or attributes.

| Criterion | Head sampling | Tail sampling |
| --- | --- | --- |
| Decision timing | When trace starts / receives parent | After Collector receives part or all of the trace |
| Available information | Mainly start-of-trace info and parent context | Can evaluate late errors, latency, and span attributes |
| Location | SDK/application or upstream | Collector |
| Resources | Reduces data early in the application | Must buffer traces temporarily in Collector memory |
| Keeping error/slow traces | Hard if error/slowness hasn't occurred at decision time | Can retain based on final status/latency |
| Risk | Can drop a trace that errors later | Can miss late spans, exhaust memory, or overload Collector |

### 6.1. Example Where Tail Sampling Is Needed

A system has:

- 95% of requests completing fast and successfully.
- 4% of requests slower than an operational threshold.
- 1% of requests failing with errors.

With only 10% head sampling, most traces are dropped before knowing whether the request will succeed or fail. Tail sampling can keep:

- All traces containing a span with status `ERROR`.
- Traces whose total latency exceeds a threshold.
- A small fraction of normal traces as a baseline.

Tail sampling is helpful when keeping **anomalous traces** without storing all normal traces. However, to evaluate completely, the Collector must receive the required spans before making its decision.

### 6.2. You Cannot Tail-Sample Traces Already Dropped by the SDK

This is an essential rule:

```text
SDK head sampler DROP
    -> spans are not exported
    -> Collector never receives spans
    -> tail sampler has no data to evaluate
    -> trace cannot be recovered
```

When using tail sampling at the Collector, **all services along the trace path must send required spans to the Collector**. Do not let an ingress or upstream service head-drop traces before spans reach the Collector. A common setup configures SDKs to record 100% of incoming traces and lets the Collector decide which traces to save. Downstream services must inherit the sampled context from the start or be configured consistently; merely setting high probability on a single downstream service cannot recover spans already dropped upstream.

With Spring Boot 4.1 and OpenTelemetry, a lab setup might select:

```yaml
management:
  opentelemetry:
    tracing:
      sampler: always-on
```

With Spring Boot 3.5, an example 100% root ratio configuration in a lab:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

For versions/configs using probabilistic samplers, set an appropriate root ratio so data is not head-dropped before the Collector. Synchronize policies across the gateway and all services participating in the trace. **This architecture costs more than head sampling** because the Collector must ingest and process the full span volume before filtering.

It shifts processing and memory load onto the Collector; total tracing cost is not zero.

## 7. Configuring Tail Sampling at the OpenTelemetry Collector

`tail_sampling` is a processor in OpenTelemetry Collector distributions that bundle it (typically Collector Contrib). Below is a condensed lab example that keeps traces on error, latency threshold breach, or baseline ratio:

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
          threshold_ms: 1000

      - name: baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

  batch:
    send_batch_size: 1024

exporters:
  otlp:
    endpoint: tempo:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
```

Explanation:

- `decision_wait`: wait window before making a per-trace sampling decision; must be long enough for key spans to reach the Collector.
- `num_traces`: number of traces held in memory awaiting a decision.
- `expected_new_traces_per_sec`: estimated rate of new traces so the processor prepares internal structures.
- `status_code` policy: retains traces with error-reporting spans.
- `latency` policy: retains traces whose duration exceeds 1,000 ms.
- `probabilistic` policy: retains a percentage of baseline traces.

In this example without a `drop` policy, the error/slow/baseline policies act as retention criteria. When adding `drop`, `not`, `and`, or `composite` policies, read the combination rules for your exact Collector version; a drop policy can discard a trace even if another policy matched.

This is an illustrative configuration; processor names, Collector version, policy combination semantics, and config schema must match your deployed Collector. Never use `tls.insecure: true` for production connections over untrusted networks.

### 7.1. The Tail Sampler Must Receive Complete Traces

The tail sampler groups spans by `trace_id`. **All spans belonging to the same trace must arrive at the same Collector instance** so the processor has complete data to decide.

With multiple Collectors:

- Place trace-ID-aware load balancing ahead of Collectors running tail sampling.
- Never scatter spans of the same trace randomly across instances.
- Check gateway/load balancer configs and retries so traces do not fragment.

Tail sampling is a stateful processor: it holds data in RAM while waiting to decide. Improper horizontal scaling can leave each instance with only part of a trace.

### 7.2. `decision_wait` and Late Spans

If `decision_wait` is too short, the Collector may decide before error or slow spans arrive. Spans arriving after the decision may be handled via a decision cache or fail to alter the initial decision, depending on version and config.

If `decision_wait` is too long:

- Traces stay in memory longer.
- Pending traces awaiting decisions accumulate.
- `num_traces` may overflow, evicting older traces before the sampler decides.
- Traces take longer to appear in the backend.

Choose `decision_wait` based on trace completion time distributions and span delivery latency, not solely on HTTP request timeouts.

## 8. Diagnosing Traces Missing Due to Sampling

When someone reports "the order request has no trace", triage first:

| Signal | Possibility | How to verify |
| --- | --- | --- |
| No trace ID in logs | Logging/tracing context not attached or log pattern omits MDC | Check instrumentation and logging correlation |
| Logs have trace ID yet backend has no trace | Trace unsampled, exporter error, or backend hasn't received it | Check sampled flag, sampler, exporter, and Collector |
| Trace has HTTP span yet lacks module span | Module entry not instrumented or span filtered | Inspect API bean/listener entry points and span attributes |
| Module spans have a different trace ID | Context propagation broken or incompatible propagation formats | Check executor, `traceparent`, W3C/B3 |
| Child has parent ID yet parent isn't visible | Parent remote, sampled out, expired retention, or query missing service | Search same trace ID across upstream and relevant backends |
| Trace appears only partially | Inconsistent sampling, late spans, exporter/Collector drops | Check sampled flags, tail sampling, and drop metrics |
| Traces appear delayed | Batch export or tail `decision_wait` | Check processor delay, Collector queues, and backend ingestion |

### 8.1. Checking Sampling Probability

Inspect actual configuration from:

- Active `application.yml` / profiles.
- Environment variables and deployment arguments.
- Spring Boot configuration metadata for the exact version.
- Custom sampler / OTel SDK configuration if configured manually.

Do not inspect only the default `application.yml` when production uses profile or environment overrides.

### 8.2. Checking Sampled Flags and Parents

With W3C Trace Context, inspect incoming `traceparent`:

- Sampled flag `01`: parent indicates the trace is sampled.
- Sampled flag `00`: parent indicates not sampled.

If the sampler is parent-based, an upstream decision can explain why the current service emits no child spans even when local probability is set high. Custom configurations can alter behavior, so inspect the actual instantiated sampler.

### 8.3. Checking the Exporter Separately

Once you confirm a trace was sampled, check next:

1. Did the span processor receive the finished span?
2. Is the queue full or dropping spans?
3. Did the exporter hit timeouts, HTTP/gRPC errors, TLS issues, or auth failures?
4. Did the Collector receiver ingest the trace?
5. Did a Collector processor drop the trace?
6. Did the backend ingest and index the trace in the right tenant/time range?

Sampling does not explain every missing-data case. If probability is `1.0` and traces are still lost, inspect the export pipeline and backend.

## 9. Using Metrics and the Module Graph as Independent Evidence

Sampling affects traces only. During investigations, combine multiple signals:

| Source | Depends on trace sampling? | Used to check |
| --- | --- | --- |
| `/actuator/modulith` | No | Architecture modules and dependencies |
| `module.events.published` | Not governed by trace sampler | Number of published events |
| Module entry spans | Yes | Module interaction paths inside sampled traces |
| HTTP request metrics | Not governed by trace sampler | Aggregate traffic, status, and latency |
| Application logs | Not automatically dropped by trace sampler if logging is independent | Errors and business correlation |
| Business data | No | Whether orders/payments/inventory actually changed |

Example:

```text
HTTP request counter increments
module.events.published increments
application log contains orderId
trace backend has no trace
```

In this situation, the request may still have run and the event may still have been published while the trace was dropped by head sampling or failed to export. Verify the sampled decision before drawing conclusions.

## 10. Choosing a Sampling Policy by Environment

### 10.1. Local Development

In local development, you can sample 100% to inspect traces easily:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

Low traffic keeps trace storage cheap. Still, if running heavy load tests locally, 100% can still spike CPU, memory, and exporter volume.

### 10.2. Integration/Staging

You can use a higher rate than production, or 100% during brief controlled test runs. Key practices:

- Use a Collector/backend with clear resource bounds.
- Keep sensitive data out of spans.
- Record the sampling config of the build/profile under test.
- Do not extrapolate staging results directly to production trace ratios.

### 10.3. Production with Head Sampling

Choose probability based on:

- Actual request/trace rate.
- Average spans per trace.
- Average span size.
- Collector/backend throughput and quotas.
- Visibility needs per service.

Example 10% configuration:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
```

With 10,000 root traces/sec at 10% sampling, expect roughly 1,000 traces/sec recorded at the root, excluding child spans. Measure real span counts and export costs; never size using raw request counts alone.

### 10.4. When Errors or Slow Traces Must Be Kept

Probabilistic head sampling cannot foresee future errors when the root span starts. If operational requirements call for:

- Keeping all traces with status `ERROR`.
- Keeping traces exceeding a latency threshold.
- Keeping only a small fraction of normal successful traces.

consider tail sampling at the Collector. In return, applications must send sufficient spans to the Collector, and the tail-sampling tier needs memory, trace-ID routing, and decision wait windows.

## 11. Sampling is Not an Instrumentation Filter

Several reasons a module span fails to appear are unrelated to sampling:

### 11.1. Not Passing Through an Instrumented Module Entry Point

Spring Modulith targets supported module interaction points. Internal helpers, self-invocations (`this.method()`), objects instantiated with `new`, or calls bypassing Spring beans/proxies may not produce dedicated module entry spans.

### 11.2. Missing Tracing Handler/Exporter

Observations may be created without becoming spans if a Micrometer Tracing bridge or matching tracing handler is absent. Metrics can still function independently.

### 11.3. Broken Context Propagation

An async listener may execute and create spans yet land in a separate trace from the request if the executor fails to propagate tracing context. That is a trace-linking issue, not pure sampling.

### 11.4. Backend Filtering or Pending Ingest

Spans may have left the application yet remain invisible due to queues/batches, Collectors, tenants, retention, or query filters. Inspect export logs/metrics before changing sampling probability.

## 12. Troubleshooting Table

| Symptom | Possible cause | Action |
| --- | --- | --- |
| Only ~10% of requests have traces | Spring Boot uses default probability 0.1 | Confirm sampling config; this may be intended behavior |
| Local has traces, production misses many | Production uses lower sampling or unsampled upstream parent | Check active profile, env overrides, and parent-based sampler |
| Probability set to `1.0` yet traces still missing | Exporter, Collector, backend, or instrumentation | Inspect pipeline downstream of sampler and span creation points |
| Trace ID in logs yet no trace in UI | Trace unsampled or export/query failure | Check sampled flag, exporter logs, and backend |
| Child service emits no spans despite high local probability | Remote parent has sampled flag `00` with parent-based sampler | Inspect incoming `traceparent` from upstream |
| Trace has HTTP span yet lacks module span | Module entry uninstrumented or span filtered | Check module API beans, listeners, and instrumentation |
| Listener appears in a separate trace | Context propagation missing across executor | Check task decorators, messaging headers, and propagation type |
| Traces delayed/lost at tail sampler | Misconfigured `decision_wait`, `num_traces`, or trace routing | Check late spans, buffer pressure, and trace-ID-aware load balancing |
| Tail sampler misses error traces | Error span never reached Collector or policy mismatches status | Check exception instrumentation, status codes, and policy config |
| Event metric increments yet no traces | Metrics are independent of trace sampling | Check sampling/export; verify listener via logs/registry |
| Traces vanish after deploy | Sampling config changed or Collector/backend rollout | Compare effective config, exporter, and ingest state |
| Only parent span is missing | Parent in another service, sampled/filtered out, or narrow query scope | Search same trace ID across upstream and related backends |

## 13. Self-Check Exercises

### Question 1 — Probability

An application has 2,000 root traces in a period with `probability=0.1`. What is the expected number of sampled traces? Can you require the result to equal that exact number?

### Question 2 — Parent-Based

The `orders` service receives `traceparent` with sampled flag `00`. The service sets local probability `1.0`, yet uses a parent-based sampler. Why might child spans still not be exported?

### Question 3 — Missing Trace Yet Event Metric Increments

The `module.events.published` counter increments after placing an order, yet no trace appears in the backend. List at least three possibilities to check.

### Question 4 — Keeping Error Traces

A team wants to store only 5% of normal traces while keeping every trace where an error occurs near the end of the request. Can 5% head sampling meet this requirement? Why or why not?

### Question 5 — Tail Sampling

An application already head-samples 10% before sending to the Collector. The Collector uses tail sampling to keep all error traces. Can the Collector recover error traces already dropped by the SDK?

### Question 6 — Scaling Collectors

A tail sampler has two Collector instances, yet a load balancer distributes individual spans randomly. Why might a trace become incomplete or receive the wrong sampling decision?

### Question 7 — Module Spans

`/actuator/modulith` still shows the `orders` module, yet traces lack `orders` spans. Can you conclude the module was deleted or did not run?

### Suggested Answers

1. Expected `2,000 × 0.1 = 200` traces. Exactly 200 is not guaranteed because this is statistical probability.
2. The parent-based sampler inherits the upstream unsampled decision; local probability applies to root traces without a parent under that sampler branch.
3. Trace dropped by sampling; exporter/Collector failure; backend hasn't ingested yet or query is wrong; instrumentation didn't create spans; trace ID may appear in logs while sampled flag is off.
4. No. The head sampler decides before knowing the error at the end of the request. You need tail sampling or another decision mechanism with access to the outcome.
5. No. Spans dropped by the SDK are never exported, leaving the Collector with no data to evaluate.
6. Spans of the same trace split across two instances; each tail sampler sees only part of the trace, potentially missing root/error spans and deciding on incomplete data. Route by trace ID.
7. No. The module graph is structural architecture; traces may be sampled out, instrumentation may not cover the call site, or the exporter/backend dropped spans.

## 14. Missing-Trace Investigation Checklist

- [ ] Identify request, service, environment, timestamp, and trace ID (if available).
- [ ] Check effective `management.tracing.sampling.probability` and custom samplers.
- [ ] Check parent-based sampler and sampled flag in `traceparent`.
- [ ] Distinguish dropped root traces from uninstrumented module spans.
- [ ] Check context propagation across HTTP, executors, and event listeners.
- [ ] Check span processors, exporter queues, timeouts, and export errors.
- [ ] Check Collector receivers/processors, tail-sampling policies, and trace-ID routing.
- [ ] Check backend tenant, ingestion delay, retention, and query filters.
- [ ] Cross-check module graph, event metrics, logs, and business records.
- [ ] Only increase sampling probability within controlled scope while monitoring resulting costs.

## 15. Key Takeaways

Spring Boot defaults to sampling roughly **10% of requests**. `management.tracing.sampling.probability` controls root trace sampling probability; parent-based samplers typically inherit decisions from upstream. Therefore, logs containing a trace ID while the backend has no trace can still be valid sampling behavior.

Head sampling decides early and saves resources, yet does not know final request outcomes. Tail sampling can keep failed/slow traces based on complete received data, in exchange for sending full spans to the Collector, grouping by trace ID, and buffering traces in memory while waiting to decide. Traces already dropped by the SDK cannot be recovered by a tail sampler.

Trace sampling does not alter the module graph, event metrics, or business execution. When investigating missing traces, inspect samplers, parent flags, instrumentation, propagation, exporters, Collectors, and backends layer by layer instead of jumping to conclusions from an empty trace UI.

### References

- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): sampling probability and 10% default.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `management.tracing.sampling.probability`.
- [Spring Boot 4.1 — Tracing](https://docs.spring.io/spring-boot/4.1/reference/actuator/tracing.html): OpenTelemetry samplers and parent-based sampling.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): head sampling, parent-based sampling, and trace sampling concepts.
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): policies, decision wait, in-memory traces, and trace-ID routing.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`, trace flags, and sampled bit.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry spans, event metrics, and module observability.
