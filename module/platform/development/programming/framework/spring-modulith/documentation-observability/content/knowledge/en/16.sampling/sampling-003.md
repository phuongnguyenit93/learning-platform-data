# Always-On, Always-Off, and Ratio Samplers

## 1. Why is Sampling Needed When Observing Spring Modulith?

A Spring Boot application using **Spring Modulith** may have multiple application modules such as `ordering`, `inventory`, `payment`, and `notification`. When module observability is enabled, a module API call or event handling invocation can create an observation/span. If every request is exported, the tracing system receives a huge volume of data, increasing bandwidth, storage costs, and backend processing load.

**Sampling** is the mechanism for choosing which traces/spans are recorded and exported. Instead of collecting everything, an application can use:

- **Always-on:** collect every trace.
- **Always-off:** drop every trace.
- **Ratio sampler:** collect a percentage of traces, such as 10%.

Sampling is especially useful when Spring Modulith creates multiple module entry spans and event listener spans in the same business flow. An order trace might include steps across `ordering`, `inventory`, and `notification`; the sampling decision should be applied consistently so operators can view a complete journey.

> **Lesson scope:** explains the three sampler types in tracing, Spring Boot/OpenTelemetry configuration, the role of parent-based sampling, and the impact on module spans. Sampling here refers to **trace sampling**, not limiting business events or replacing metrics.

## 2. Distinguishing Traces, Spans, and Sampling Decisions

A **trace** represents the journey of a request or unit of work across multiple components. A trace consists of **spans** sharing the same trace ID and appropriate parent-child relationships or links.

For example:

```mermaid
flowchart TD
    A["HTTP POST /orders<br/>root/server span"] --> B["ordering: placeOrder"]
    B --> C["inventory: reserve"]
    B --> D["notification: onOrderPlaced"]
    C --> E["database span"]
```

Sampling is typically decided when a span starts, especially with **head sampling** in the application SDK. With a parent-based sampler, the decision on the root trace is propagated via trace context so child spans and downstream services follow the same choice.

| Concept | Meaning |
| --- | --- |
| Trace | Set of spans describing an execution flow |
| Span | An instrumented unit of work with start/end times and attributes |
| Sampler | Component deciding whether a span/trace is recorded and sampled |
| Sampling probability/ratio | Target proportion, e.g., `0.10` corresponds to roughly 10% |
| Sampled flag | Flag in the trace context indicating whether the trace was selected for sampling |
| Exporter | Sends recorded spans to the backend via OTLP, Zipkin, or an equivalent protocol |

**A missing trace in the backend does not mean the request did not run.** The request can still process normally, metrics can still increment, and logs can still be written; the sampler only governs tracing data per configuration.

## 3. Always-On Sampler

### 3.1. How It Works

**Always-on** always includes traces for recording and sampling. In OpenTelemetry, the `AlwaysOn` sampler returns a `RECORD_AND_SAMPLE` decision.

This is useful when:

- Developing locally and needing to inspect every step across modules.
- Running integration tests that want full spans to verify parent/child relationships.
- Investigating incidents in a controlled low-traffic environment.
- Running a small service that needs complete traces for diagnostic data.

However, at high traffic, always-on can generate many spans, increasing CPU, network, collector, and trace backend load. Sensitive data inside span attributes may also be stored more frequently.

### 3.2. OpenTelemetry Configuration in Spring Boot

In current Spring Boot versions that support the OpenTelemetry sampler selection property, configure:

```yaml
management:
  opentelemetry:
    tracing:
      sampler: always-on
```

`always-on` is a sampler for **OpenTelemetry**. If the application uses OpenZipkin Brave, do not assume `management.opentelemetry.tracing.sampler` affects Brave; Brave uses the general probability property `management.tracing.sampling.probability` and its corresponding tracer mechanisms.

### 3.3. When Should Always-On Not Be Enabled?

Do not enable always-on unconditionally in high-traffic production. Before enabling it, estimate:

- Requests per second and average spans per trace.
- Error rate and backend retention period.
- Exporter, collector, and storage costs.
- Data sensitivity policies for attributes, events, and baggage.

If you only need to inspect a specific set of critical flows, consider parent-based ratio or appropriate advanced sampling mechanisms instead of capturing every trace.

## 4. Always-Off Sampler

### 4.1. How It Works

**Always-off** drops every trace at the sampling decision. OpenTelemetry `AlwaysOff` returns a `DROP` decision.

When a root trace is dropped:

- Spans are not recorded/exported as sampled spans.
- The trace backend does not receive that trace from the SDK via normal export.
- The application still processes the request and business logic.
- Trace context may still exist to propagate IDs/sampling flags, though spans may be non-recording without detailed data.

Therefore, always-off can be useful when:

- Temporarily disabling trace export in an environment that does not need traces.
- Testing whether the application wrongly depends on traces always being present.
- Reducing tracing data in a dedicated test environment.

Always-off is not a way to disable all observability. Metrics, logs, and event publication state are separate signals with their own configuration and lifecycle.

### 4.2. OpenTelemetry Configuration

```yaml
management:
  opentelemetry:
    tracing:
      sampler: always-off
```

When this configuration is active, do not expect traces from `ordering`, `inventory`, or `notification` modules to appear in the backend. To re-enable, change the sampler and verify export configuration.

### 4.3. Do Not Confuse Always-Off with a Broken Exporter

Two situations can look identical in the backend UI:

| Situation | Sampling decision | Exporter/backend |
| --- | --- | --- |
| Always-off | Drops traces right at the SDK | May still be functioning normally |
| Exporter error / connection failure | Traces are sampled | Data fails to reach the backend as expected |

To tell them apart, inspect the sampler configuration, exporter logs, collector health, and tracing pipeline self-observability metrics. Do not conclude the application is not producing spans merely because the backend finds no traces.

## 5. Ratio Sampler

### 5.1. How It Works

A **ratio sampler** selects a fraction of traces according to a configured probability. For example:

| Ratio | Target rate | Meaning |
| ---: | ---: | --- |
| `1.0` | 100% | Equivalent to capturing every trace |
| `0.5` | 50% | Roughly half of traces on average |
| `0.1` | 10% | Roughly one in ten traces on average |
| `0.01` | 1% | Roughly one in a hundred traces on average |
| `0.0` | 0% | Selects no traces |

This is a **probability over large volume**, not a guarantee that exactly 1 out of every 10 requests is sampled. Over a short interval or low traffic, the observed ratio can deviate significantly.

With OpenTelemetry `TraceIdRatioBased`, the decision is computed deterministically from the trace ID. The same trace ID receives the same decision across corresponding evaluations, helping preserve consistency among spans. A standalone ratio sampler does not automatically respect the parent's sampled flag; therefore, it is important to understand the parent-based wrapper when traces cross multiple modules or services.

**OpenTelemetry version note:** the current SDK specification marks `TraceIdRatioBased` as deprecated in favor of transitioning toward `ProbabilitySampler` and consistent probability sampling mechanisms. The `trace-id-ratio` config name in Spring Boot remains the documented Boot property value; check the bundled SDK version before writing custom samplers or upgrading configs.

### 5.2. Spring Boot Configuration

Spring Boot uses the following general property to configure sampling probability:

```yaml
management:
  tracing:
    sampling:
      probability: 0.10
```

According to Spring Boot documentation, Spring Boot defaults to sampling roughly **10% of requests** to avoid overwhelming the trace backend. Set `1.0` to capture all requests; set `0.0` to sample none by probability.

With OpenTelemetry on Spring Boot versions that support sampler selection, you can explicitly specify:

```yaml
management:
  opentelemetry:
    tracing:
      sampler: trace-id-ratio
  tracing:
    sampling:
      probability: 0.10
```

`trace-id-ratio` uses the value of `management.tracing.sampling.probability`. With OpenTelemetry, current Spring Boot also provides parent-based options; see the next section to understand the right choice when traces span multiple services.

### 5.3. Ratio is Not an Endpoint Filter

A ratio sampler does not mean "only sample the `/orders` endpoint". It selects traces at an overall rate unless you use a rule-based or conditional sampler by route or custom configuration.

If your goal is to always capture traces for the payment flow while sampling only 5% of health checks, you need a rule-based sampler or collector tail-sampling policy; a single global ratio cannot express that business priority.

## 6. Parent-Based Sampler: Keeping Decisions Consistent Across Modules

### 6.1. Why is Parent-Based Needed?

Suppose a request starts at the gateway service, gets sampled, and then calls the ordering service. If each service independently applies a ratio decision, you can encounter:

- Gateway sends a sampled trace, yet the child service drops its span.
- Gateway drops the trace, yet the child service creates a new trace and exports a partial tree.
- The trace viewer is missing middle spans, making investigation confusing.

A **parent-based sampler** solves this by choosing a sampler for the root trace, then relying on the parent's decision for child spans. With `parent-based-trace-id-ratio`, the root span uses the ratio; child spans follow the existing sampled decision.

### 6.2. Spring Boot's Parent-Based Options

In current Spring Boot OpenTelemetry configuration:

| Sampler | Root trace (no parent) | Child span |
| --- | --- | --- |
| `parent-based-always-on` | Always sample | Follow parent's sampled decision |
| `parent-based-always-off` | Do not sample | Follow parent's sampled decision |
| `parent-based-trace-id-ratio` | Sample by ratio | Follow parent's sampled decision |

`parent-based-trace-id-ratio` is the default option described in current Spring Boot documentation for OpenTelemetry. When the root is selected probabilistically, module spans belonging to the same trace follow that decision rather than rolling an independent probability check per module.

### 6.3. Decision Flowchart

```mermaid
flowchart TD
    A["Span starts"] --> B{"Has parent span?"}
    B -->|"No"| C["Root sampler"]
    C --> D{"Root sampled?"}
    D -->|"Yes"| E["Record and export trace"]
    D -->|"No"| F["Drop trace"]
    B -->|"Yes"| G{"Parent sampled?"}
    G -->|"Yes"| E
    G -->|"No"| F
```

The diagram is a simplified model for a parent-based sampler. Complete configurations also distinguish local/remote parents; the primary goal is **children obey the parent's decision**.

### 6.4. Example Across Spring Modulith

An order request may produce a chain of module spans:

```text
HTTP request
  └── ordering: placeOrder
        ├── inventory: reserve
        └── notification: onOrderPlaced
```

If the root trace is sampled:

- Child module spans can be recorded within the same trace.
- The trace ID stays consistent across instrumented points and services if context propagation works.
- The backend can display a complete journey for timing and error analysis.

If the root trace is not sampled, a parent-based sampler will not unilaterally turn on a child span just because the child passes through an important module. To prioritize certain flows, design an appropriate sampling policy at the root or use an advanced sampling mechanism.

## 7. Configuring by Spring Boot Version and Tracer

### 7.1. General Property vs. OpenTelemetry Property

The two properties have different scopes:

| Property | Scope |
| --- | --- |
| `management.tracing.sampling.probability` | Spring Boot's general tracing probability config; used in Brave examples and ratio samplers |
| `management.opentelemetry.tracing.sampler` | Selects the sampler type when the application uses OpenTelemetry on Spring Boot versions that support this property |

Do not apply `management.opentelemetry.tracing.sampler` to Brave. If using Brave, configure probability according to your Spring Boot version's docs or supply sampler configuration via Brave's own mechanisms.

**Version note:** current Spring Boot 4.x documentation describes `management.opentelemetry.tracing.sampler` with values `always-on`, `always-off`, `trace-id-ratio`, and `parent-based-*`. Spring Boot 3.5 documentation describes `management.tracing.sampling.probability` but does not list this OpenTelemetry sampler selection property. Therefore, check the reference documentation for your exact minor version before copying configuration.

### 7.2. Examples by Environment

**Local development** — need full traces to see module entry spans:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

**Staging** — keep a moderate ratio to detect post-deployment issues:

```yaml
management:
  tracing:
    sampling:
      probability: 0.25
```

**Production with OpenTelemetry** — ratio at the root and parent-based for child spans:

```yaml
management:
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
  tracing:
    sampling:
      probability: 0.05
```

These values are examples, not fixed ratio recommendations. Choose your ratio based on traffic, spans per trace, backend costs, investigative needs, and data compliance requirements.

### 7.3. Verifying Configuration Takes Effect

After starting the application:

1. Verify the exact tracer implementation running (OpenTelemetry or Brave).
2. Verify the property is supported in your Spring Boot version.
3. Send a sufficiently large batch of requests through the modules.
4. Check the number of traces received at the backend relative to total requests, allowing for statistical variance.
5. Verify child spans in sampled traces are complete across `ordering`, `inventory`, and `notification`.
6. Check exporter/collector logs if traces do not appear.

Do not test sampling with just one or two requests; an observed ratio over too small a sample is statistically meaningless.

## 8. How Does Sampling Affect Module Spans, Metrics, and Logs?

| Signal | Affected by trace sampler? | Interpretation |
| --- | --- | --- |
| Module entry spans | Yes | Spans may not be recorded/exported if the trace is dropped |
| HTTP/database spans | Yes | Within the same trace under parent-based sampling, children follow the sampled decision |
| Event publication counters | Not directly | Micrometer counters are separate metrics, not exported spans |
| Micrometer metrics | Not directly | Trace sampling is not metric sampling |
| Application logs | Not by default | Logs can still be written; correlation IDs may be missing if there is no active trace context |
| Event Publication Registry | No | Publication/listener state is event-processing data |
| Module graph from `/actuator/modulith` | No | This is the discovered module structure, not a trace |

This is crucial during incident investigation: if a module span is missing, check sampling before concluding the module was never called. The `module.events.published` counter may still be incrementing and listeners may still be processing normally.

## 9. SDK Sampling vs. Collector Tail Sampling

The `always-on`, `always-off`, and ratio samplers in this lesson are examples of **head sampling** at the SDK when a span is created. The decision is made early, before the full trace completes.

**Tail sampling** is when a collector or downstream processor keeps or drops traces after receiving spans and having more information about the entire trace, such as:

- Keeping traces with errors.
- Keeping traces exceeding a latency threshold.
- Keeping traces for a critical group of services/operations.
- Sampling the remainder at a ratio.

Both approaches have trade-offs:

| Criterion | Head sampling | Tail sampling |
| --- | --- | --- |
| Decision timing | When span creation begins | After the collector receives enough required data |
| Reduces traffic from application | Yes, because spans are dropped before export | Does not reduce all traffic sent from SDK to collector |
| Can select traces by final error/latency | Limited | Possible |
| Infrastructure requirement | Sampler in SDK | Collector must buffer and process traces by trace ID |

If the SDK already head-dropped traces via `always-off`, the collector never receives those spans for tail sampling. For tail sampling to be effective, the SDK must send sufficient required data to the collector or use an appropriate head-sampling configuration.

## 10. Testing and Diagnosing Sampling

### 10.1. Test Scenarios

For an application with `ordering`, `inventory`, and `notification` modules:

1. **Always-on:** send an order request; expect the trace to appear containing instrumented spans.
2. **Always-off:** send a similar request; business logic still runs and metrics/logs may still appear, but the trace is not exported by the sampler.
3. **Ratio 0.5:** send many requests; collected traces are roughly half, without expecting an exact split in every group of 10 requests.
4. **Parent-based ratio:** verify `inventory` and `notification` spans follow the root `ordering` sampled decision.
5. **Context propagation:** if a listener is async, confirm trace ID/parent context is propagated properly for sampled traces.
6. **Independent metrics:** confirm event counters still increment even when the trace sampler is always-off.

### 10.2. Common Troubleshooting Table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No traces visible at all | Always-off, ratio is 0, exporter error, or backend not receiving | Check sampler, probability, exporter, and collector |
| Traces appear for only ~10% | Spring Boot uses default 10% sampling | Configure `management.tracing.sampling.probability` appropriately |
| Child span missing despite root existing | Non-parent-based sampler, missing instrumentation, or downstream drop/exporter failure | Check sampler and parent sampled flag |
| Module graph shows dependency but trace has no module span | Graph is structural; request hasn't called the API, or trace was sampled/dropped | Check request, module instrumentation, and sampling |
| Event counter increments yet no traces | Metrics are independent of trace sampling, or exporter is broken | Inspect metrics and tracing separately |
| 10% ratio yet zero traces in one minute | Low traffic, probabilistic variance | Observe a longer window with sufficient requests |
| Each service has a disconnected trace | Lost trace context or child makes independent decision | Use a parent-based sampler and verify propagation |
| Changed property but behavior unchanged | Wrong property name, unsupported version, or different tracer type | Check Boot version and tracer implementation |
| Always-on overwhelms backend | Trace/span rate exceeds export/storage capacity | Lower ratio, check batch/exporter, and verify backend capacity |

## 11. Self-Check Exercises

**Exercise 1.** An application receives 10,000 requests in one hour and the ratio sampler is set to `0.10`. What is the expected number of traces?

**Hint:** On average around **1,000 traces**. This is a statistical expectation, not an exact guarantee.

**Exercise 2.** Does `always-off` stop the `ordering` module from publishing `OrderPlaced`?

**Hint:** No. The sampler controls tracing spans; event publication and business logic still run per code.

**Exercise 3.** A root trace is sampled, yet the child span of `inventory` does not appear. Why can `parent-based-trace-id-ratio` be helpful?

**Hint:** A parent-based sampler ensures children follow the parent's sampled decision. If the child is still missing, inspect instrumentation, propagation, exporter, and backend.

**Exercise 4.** Why can a standalone `trace-id-ratio` sampler be unsuitable when a trace crosses multiple services?

**Hint:** A standalone ratio sampler does not automatically respect the parent sampled flag; it may make a different decision at the child. Use the parent-based variant to keep decisions consistent.

**Exercise 5.** No traces appear in the backend, yet the event metric increases. Is there a contradiction?

**Hint:** No. Event metrics are not directly governed by trace sampling. Requests can publish events while traces are dropped or the exporter fails.

## 12. Summary

Three fundamental sampler types:

- **Always-on:** selects every trace; suitable for local, test, and environments needing full visibility, though it can be resource-intensive.
- **Always-off:** drops every trace; useful when tracing must be disabled, without turning off metrics, logs, or event processing.
- **Ratio sampler:** selects a fraction of traces; reduces data probabilistically and requires sufficient traffic to evaluate the actual rate.

When a Spring Modulith application has multiple modules, pay attention to **parent-based sampling** so spans across modules in the same trace follow the root decision. Distinguish the general probability setting `management.tracing.sampling.probability` from the OpenTelemetry sampler selection `management.opentelemetry.tracing.sampler`, and verify your Spring Boot version before using newer properties.

Sampling helps control tracing cost; it does not replace the module graph, event metrics, logs, or context propagation tests. Combining these signals properly enables investigating both architectural structure and actual collected execution flows.

### References

- [Spring Boot — Tracing and Sampling](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): default 10% sampling, `management.tracing.sampling.probability`, OpenTelemetry samplers, and parent-based options.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): probability configuration and tracing dependencies in the 3.5 branch; check before using 4.x sampler selection properties.
- [OpenTelemetry — Tracing SDK, Built-in Samplers](https://opentelemetry.io/docs/specs/otel/trace/sdk/): AlwaysOn, AlwaysOff, TraceIdRatioBased, ParentBased, and sampling decisions.
- [OpenTelemetry — SDK Environment Variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/): sampler names via `OTEL_TRACES_SAMPLER` and ratio arguments.
- [Micrometer Tracing — Sampling](https://docs.micrometer.io/tracing/reference/): tracing bridge and sampler integration with Micrometer.
