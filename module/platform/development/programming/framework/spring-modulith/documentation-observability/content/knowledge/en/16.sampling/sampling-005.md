# Sampling in Staging and Production

In a Spring Boot application using **Spring Modulith**, tracing can show a request passing through the `order` module, calling an `inventory` API, and then publishing an application event handled by `billing` or `notification`. When storing every trace, each request can produce many spans and increase telemetry export volume, backend storage, and query cost. Yet if too many traces are dropped, the operations team may miss the very requests that fail or run slowly.

**Sampling** is how you select a subset of traces to process and export. Staging and production have different goals: staging needs enough data to validate releases and reproduce failures; production needs to balance coverage, investigation capability, system load, and budget. This lesson guides you through choosing a strategy, configuring Spring Boot, combining head sampling with tail sampling at the OpenTelemetry Collector, and verifying that module spans are retained as intended.

This lesson belongs to the **Sampling** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The content combines the module graph, Actuator, event metrics, tracing, and context propagation to verify modular architecture behavior while the application runs.

> **Version scope:** Spring Boot 3.5.x examples use `management.tracing.sampling.probability`. Spring Boot 4.2.x adds OpenTelemetry sampler selection via `management.opentelemetry.tracing.sampler`. Match your project's exact BOM and application properties; do not mix prefixes across release lines.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain sampling, sampled traces/spans, and unsampled traces/spans.
2. Distinguish **head sampling** in the SDK from **tail sampling** after the Collector receives traces.
3. Choose different sampling rates for local, staging, and production based on traffic and operational goals.
4. Configure sampling in Spring Boot 3.5.x and select samplers in Spring Boot 4.2.x.
5. Understand the role of parent-based sampling when requests traverse multiple applications or application modules.
6. Design tail-sampling policies to retain error traces, high-latency traces, or traces belonging to critical business groups.
7. Recognize tail-sampling limitations, particularly around memory, decision wait, late spans, and routing traces across multiple Collectors.
8. Verify sampling using metrics, Collector telemetry, and trace backend queries.
9. Distinguish trace sampling from metrics, logs, audit records, and the Event Publication Registry.

## 2. What is Sampling?

A **trace** consists of spans describing an execution. Sampling decides which traces are kept and exported. A trace is sampled when the sampler selects it for processing/export; an unsampled trace is not sent to the tracing backend per the sampling decision.

For example, an application receives 10,000 requests in a given window. At a 10% sampling rate, the expected number of selected traces is roughly 1,000. This is an **expected value**, not an exact quota: actual counts may be higher or lower.

Sampling helps:

- Reduce the number of spans exported, ingested, indexed, and stored.
- Reduce bandwidth between applications, Collectors, and backends.
- Focus data on a representative sample of normal traffic while reserving dedicated policies for errors or slow requests.
- Tune detail levels by environment, service, and traffic group.

Sampling also has costs: if misconfigured, important traces can be dropped; tail sampling also requires compute and memory to buffer data pending decisions. For low-traffic systems, storing 100% of traces is sometimes simpler and cheaper than operating a complex sampling pipeline.

**Sampling only governs traces.** It does not automatically reduce Micrometer metrics, delete application logs, or replace audit data or business state. Use metrics to track overall error/latency rates across all traffic; use traces to investigate execution paths for selected runs.

## 3. Two Sampling Approaches: Head and Tail

### Head Sampling — Deciding Right When the Trace Starts

Head sampling makes an early decision, usually in the application SDK, when the root span is created. With ratio sampling, the sampler uses the trace ID and configured probability to decide whether to keep or drop the trace.

~~~mermaid
flowchart LR
    Request["Request starts"] --> Sampler{"Head sampler"}
    Sampler -->|"Sampled"| Export["Spans are exported"]
    Sampler -->|"Not sampled"| Drop["Do not export trace"]
    Export --> Collector["Collector / backend"]
~~~

Advantages:

- Simple to configure and nearly stateless.
- Reduces traffic immediately at the application.
- Can be applied across multiple services in a distributed trace.

Limitation: at decision time, the sampler does not yet know how the full trace will end. It cannot guarantee keeping all traces with exceptions or total durations exceeding a threshold, because those signals may only appear on later spans.

### Tail Sampling — Deciding After Spans Arrive

Tail sampling is performed at the ingestion tier, typically the OpenTelemetry Collector. The Collector temporarily buffers spans by trace ID, waits for sufficient data over a configured window, and then decides whether to keep or drop the trace based on status, latency, or attributes.

~~~mermaid
flowchart LR
    App["App sends spans"] --> Receiver["Collector receives spans"]
    Receiver --> Buffer["Buffer spans by trace ID"]
    Buffer --> Wait["Wait for data / decision wait"]
    Wait --> Policy{"Tail-sampling policies"}
    Policy -->|"Error / slow / rule match"| Keep["Export trace"]
    Policy -->|"No match"| Drop["Drop trace"]
~~~

Tail sampling can retain all traces with errors, retain traces slower than a threshold, and retain only a small percentage of normal traffic. However, it requires memory, capacity, and the ability to gather **every span of the same trace** at the same decision point.

| Criterion | Head sampling | Tail sampling |
| --- | --- | --- |
| Decision timing | When the trace/span starts | After the Collector receives part or all of the trace |
| Typical executor | SDK/tracer inside the application | Collector or tracing platform |
| Knows late errors in trace? | Cannot rely on errors occurring after decision | Possible, if error spans arrive before decision |
| Reduces traffic from app? | Yes | No; the app still sends spans to the Collector |
| Memory/state requirement | Low | Higher, holds traces awaiting decision |
| Multi-replica operation | Simpler | Must route spans of the same trace to the same sampler |
| Use case | Early load reduction by ratio | Retaining errors/slow traces based on actual outcomes |

## 4. Parent-Based Sampling Preserves Distributed Trace Consistency

A request may travel from a gateway to Spring Boot, call another service, and publish events. If every service sampled independently, traces would lose middle spans. **Parent-based sampling** uses the parent span's decision when a parent exists; for new root traces with no parent, the root sampler decides according to configured policy.

~~~mermaid
flowchart TB
    Root["Root request: trace ID A"]
    Root --> Decision{"Root sampler"}
    Decision -->|"Sampled"| Parent["Parent span sampled"]
    Decision -->|"Not sampled"| NoParent["Child spans follow not sampled decision"]
    Parent --> Order["order span"]
    Order --> Inventory["inventory span"]
    Inventory --> Billing["downstream span"]
~~~

With W3C Trace Context, the sampled state is propagated alongside the trace context in the `traceparent` header. Downstream services must extract the context and use compatible instrumentation/tracers. In Spring Boot, use auto-configured HTTP client builders (such as `RestClient.Builder` or `WebClient.Builder`) so trace context propagates automatically; instantiating standalone clients without auto-configured builders can break propagation.

In a modular monolith, calls between `order` and `inventory` may reside in a single trace/process. When Spring Modulith creates module spans, they generally follow the sampling decision of the active trace. For an `@ApplicationModuleListener` running asynchronously after commit, context must propagate through the executor if the listener should continue the original trace; otherwise, the listener may start a separate trace or have no trace context.

**Parent-based sampling does not automatically fix broken context propagation.** Before debugging sampling, verify that parent spans and trace context actually reach the instrumented points.

## 5. Configuring Sampling in Spring Boot 3.5.x

Spring Boot 3.5.x provides the property:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1
~~~

Valid values range from `0.0` to `1.0`:

| Value | Meaning |
| ---: | --- |
| `0.0` | Sample no new traces |
| `0.01` | 1% of new traces |
| `0.05` | 5% of new traces |
| `0.1` | 10% of new traces; Spring Boot default |
| `0.25` | 25% of new traces |
| `1.0` | 100% of new traces |

Spring Boot defaults to sampling 10% of requests to avoid overloading the backend. Locally, you can raise it to 100% for easy observation. In staging/production, choose rates based on actual traffic and budget—do not copy 100% from local examples.

Profile separation example (values are **illustrative starting points** only):

**application-local.yml**

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

**application-staging.yml**

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.25
~~~

**application-prod.yml**

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.05
~~~

If staging has low traffic and you need to verify a specific release, you can raise the ratio to 1.0 during a controlled test window. If staging runs production-like load tests, evaluate Collector/backend load before increasing it.

## 6. Choosing an OpenTelemetry Sampler in Spring Boot 4.2.x

With OpenTelemetry, Spring Boot 4.2.x lets you choose the sampler via:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.05
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
~~~

Supported samplers:

| Sampler | Behavior |
| --- | --- |
| `always-on` | Keep every trace |
| `always-off` | Drop every trace |
| `trace-id-ratio` | Sample a fraction of traces based on `management.tracing.sampling.probability` |
| `parent-based-always-on` | If parent exists, follow parent; if no parent, always keep |
| `parent-based-always-off` | If parent exists, follow parent; if no parent, drop |
| `parent-based-trace-id-ratio` | If parent exists, follow parent; for new traces, sample by ratio; documented Spring Boot default |

For multi-service systems, parent-based ratio is usually a sensible starting point so child spans obey the root trace's decision. If you want the Collector to tail-sample by error/latency, the application must send all required spans to the Collector; section 10 explains the corresponding configuration.

**Do not use `always-off` to "disable tracing" while still expecting the tail sampler to catch errors.** If the SDK drops spans before export, the Collector cannot recover dropped data.

## 7. Estimating Trace Volume and the Probability of Missing an Incident

With head sampling at rate `p` and `N` new traces, the expected number of retained traces is:

\[
E[\text{traces sampled}] = N \times p
\]

For example, 100,000 new traces/day at 5% yields roughly 5,000 traces/day in expectation. Actual counts fluctuate around sampling decisions.

An important reality for staging/production is: **a rare error may not appear in sampled traces**. If each request is selected independently with 10% probability, the probability that zero traces are retained out of 10 requests is:

\[
P(\text{no traces kept}) = (1 - 0.1)^{10} \approx 34.9\%
\]

Thus, sending 10 failing requests at 10% sampling does not guarantee you will have a trace to inspect. With more requests, the chance of missing all of them shrinks, but never reaches zero.

Sampling based on trace ID is typically deterministic for a given trace ID, so retries sharing the same trace context can retain the same decision. Never treat probability as an exact per-minute or per-tenant quota.

### Do Not Replace Metrics with Sampled Traces for SLOs

If you need reliable error rates or p95 latency across all requests, use metrics instrumented across all traffic. Trace sampling produces a subset; percentiles computed on a subset can help investigations but are not always equivalent to full-traffic percentiles. For SLA, billing, or compliance decisions, use dedicated data sources required by business policy.

## 8. Strategy for Staging

Staging typically serves integration testing, release candidate verification, smoke tests, and load tests. The goal is collecting enough traces to detect changes in module execution paths without letting test environments generate unnecessary telemetry load.

A practical strategy:

| Staging activity | Suggested sampling | Rationale |
| --- | --- | --- |
| Post-deploy smoke test | 100% in a short test window | Easy to confirm new traces appear and module spans are accurate |
| Moderate-traffic regression test | 25–100% depending on capacity | Enough samples to compare releases |
| Production-like load test | Predetermined ratio with budget cap | Prevent the observability backend itself from becoming a bottleneck |
| Event listener verification | Keep traces by test ID/correlation in a controlled environment or via tail policy | Need to inspect post-commit branches |
| Continuous high-traffic staging | Lower sampling ratio or tail sampling | Control long-term costs |

Do not leave staging at 100% permanently just because "it is a test environment". A large load test can generate more spans than normal production and overload the Collector. Conversely, too low a rate can leave small test runs with zero traces to compare.

### Post-Deploy Staging Checks

1. Send a representative request through `order` to `inventory`.
2. If events are involved, verify `@ApplicationModuleListener` and context propagation.
3. Search traces by `service.name` and timestamp; verify HTTP spans, module spans, and event listener spans if instrumented.
4. Record sampling probability and sent request count versus received trace count.
5. Compare identical scenarios between the previous release and the new release.

For small smoke tests, using 100% during a brief window gives clearer, repeatable results than low sampling. Once testing finishes, restore the baseline staging ratio.

## 9. Strategy for Production

Production must balance three goals:

- **Coverage:** enough traces to identify anomalous paths and incidents.
- **Cost/load:** avoid overloading applications, Collectors, and backends.
- **Investigation value:** prioritize traces with errors, slowness, or critical business flows.

One way to start is ratio-based head sampling suited to traffic—for example, 5% or 10%—and then monitoring volume and data quality. For high-traffic systems, analyze traces/sec, average trace size, spans/trace, retention, and backend capacity before choosing a ratio.

| Production scenario | Strategy to consider |
| --- | --- |
| Moderate traffic, trace volume within budget | Parent-based ratio sampling |
| High traffic, most requests healthy and uniform | Lower-rate head sampling based on trace ID |
| Need to keep nearly all error traces | Tail sampling at Collector receiving full candidate spans |
| Need to keep slow and failed requests by module/route | Tail policies by status/latency/stable attributes |
| Short-term incident investigation | Temporarily increase sampling and monitor resource impact |
| Full audit evidence required | Do not rely on sampled traces; use audit/business records per policy |

Rates like 5%/10% are examples only. **There is no single production sampling rate right for every application.** Set a budget, measure actual trace volume, and adjust based on evidence.

## 10. Tail Sampling to Keep Error or Slow Traces

If the requirement is "keep every trace with errors and every trace slower than one second, while keeping only 5% of normal traffic", simple ratio head sampling cannot fully satisfy it. The reason: a head sampler decides before knowing whether the request errors or runs slowly at the end.

You can use the OpenTelemetry Collector tail-sampling processor:

1. Applications export candidate spans to the Collector.
2. The Collector groups spans by trace ID.
3. The tail sampler waits for `decision_wait` to receive late-arriving spans.
4. Policies check status, latency, or attributes.
5. Matching traces are forwarded to the backend; non-matching traces are dropped.

**Critical condition:** if application-level head sampling already dropped 95% of traces, the tail sampler only sees the remaining 5%. It cannot guarantee retaining errors inside the dropped 95%. If you want tail sampling to make the final decision, send full candidate traces to the Collector (e.g., 100% sampling at the SDK/parent root), and let the Collector reduce volume before the backend.

Example application-side configuration when the Collector makes the final decision:

**Spring Boot 3.5.x**

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

**Spring Boot 4.2.x with OpenTelemetry**

~~~yaml
management:
  opentelemetry:
    tracing:
      sampler: parent-based-always-on
~~~

With a parent-based sampler, new root traces are kept; child spans continue following the parent's decision. Gateways/services upstream of the application must also propagate trace context and avoid dropping traces before they reach the Collector. If an upstream service already marked a trace unsampled, a downstream parent-based sampler will continue respecting that decision.

### Collector Contrib Tail-Sampling Pipeline Example

The Tail Sampling Processor is shipped in the corresponding Collector Contrib / Kubernetes distribution; verify the component exists in your deployed binary. The example below keeps all traces with `ERROR` status, keeps traces lasting over 1,000 ms, and probabilistically samples 5% of the rest:

~~~yaml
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
    limit_percentage: 75
    spike_limit_percentage: 15

  tail_sampling:
    decision_wait: 15s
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
      - name: sample-healthy-baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

  batch:
    timeout: 1s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [debug]
~~~

This is an illustrative configuration for local/staging using the `debug` exporter to inspect retained traces. In production, replace it with a tracing backend exporter configured with TLS/auth and appropriate sizing. The values for `decision_wait`, `num_traces`, `expected_new_traces_per_sec`, and memory limits **are not universal production settings**; size them according to your traffic and trace sizes.

### Policy Meanings

| Policy | Condition | Purpose |
| --- | --- | --- |
| `keep-errors` | Trace contains a span with status `ERROR` | Preserve incident evidence |
| `keep-slow` | Trace duration exceeds 1,000 ms | Retain slow requests |
| `sample-healthy-baseline` | Probabilistic 5% sample | Provide a representative sample of normal traffic |

In the example, positive retention policies are combined so a trace matching at least one condition is kept. Check exact policy semantics and ordering/drop rules for your processor version before adding exclusion rules.

**Error policies only work if spans actually carry error status.** A caught exception converted into a normal response might not set span status `ERROR` as expected. Inspect instrumentation, statuses, and attributes on real traces before relying on a policy.

## 11. Operational Limitations of Tail Sampling

Tail sampling is more powerful when deciding on final outcomes, but it is not simply "enable the processor and forget it":

- **Stateful:** the Collector holds spans in memory before deciding. Higher traffic or longer decision wait increases memory requirements.
- **Decision wait:** too short may decide before final spans arrive; too long increases wait latency and memory usage.
- **Late spans:** spans arriving after a decision may be dropped or fail to alter an already-made decision.
- **Trace affinity:** all spans of the same trace must arrive at **the same Collector instance** so the tail sampler has complete data. When scaling to multiple Collectors, route by trace ID (sticky/hash routing), not random round-robin.
- **Processor distribution:** the tail sampling processor typically requires Collector Contrib or a distribution bundling it; do not assume every Collector binary includes it.
- **Monitor the sampler itself:** track traces held, sampling decision latency, dropped/late spans, memory, and queues. If the sampler overloads, data may be dropped before reaching the backend.

When adding context/resource-dependent processors (such as Kubernetes attributes), place them before tail sampling if the processor requires original context. Tail sampling can re-batch spans and strip original context.

Tail sampling should be tested with load tests resembling real traffic, including long traces, error traces, and late spans. Never push complex policies straight to production without verifying load capacity.

## 12. Spring Modulith: How Sampling Affects Module Spans and Event Listeners

Suppose an order-creation request flows through:

~~~text
HTTP POST /orders
  └─ order module
       ├─ inventory module call
       └─ publish OrderPlaced
              └─ billing listener (async, after commit)
~~~

When a trace is sampled, spans instrumented within the same context can be exported together. When a trace is dropped by head sampling, module spans under parent-based sampling are usually not exported either. This does not mean the modules did not run; the trace simply was not selected.

With `@ApplicationModuleListener`:

- The listener runs asynchronously after commit in its own transaction.
- If context propagation across the executor works, the listener span can continue the original trace and the tail sampler sees the full branch.
- If context is lost, the listener may start a new trace or have no parent; the sampling policy for the new root trace may differ.
- If a publication is retried after a restart, the original trace context may no longer exist; correlation/event IDs and publication state help tie business events together.

**Do not use sampling to count events accurately.** Event publication metrics and consumer metrics should record all events by design. Trace sampling only decides which traces are retained for investigation.

## 13. Sampling and Sensitive Data

Traces can contain URLs, exceptions, module names, tenant attributes, or business metadata. Sampling is not a data protection mechanism: a retained trace can still expose sensitive data if instrumentation records improper attributes.

Before deployment:

1. Never attach passwords, access tokens, session cookies, or payment credentials to spans.
2. Avoid placing emails, tenant IDs, order IDs, or personal data in traces unless clearly needed and governed by policy.
3. Apply redaction/filtering before export or at the Collector where appropriate.
4. Restrict backend access permissions and retention windows.
5. For audit/compliance requirements demanding complete records, use dedicated audit logs or business records; never rely on sampled trace ratios.
6. Verify route/module policies do not unintentionally retain sensitive data.

## 14. Verifying Sampling in Staging and Production

### Application-Side Checks

With Spring Boot Actuator and tracing configured, send a controlled batch of requests. Record:

- Actual request counts from HTTP metrics.
- Active sampling probability/sampler per profile.
- Trace/span counts received by the Collector.
- Trace counts stored by the backend.
- Export errors, queue/drops, and Collector health.

Actuator metrics reflect full traffic unless meters are separately sampled; the trace backend contains only the selected subset. Do not compare trace counts to request counts expecting them to match.

### Stage-by-Stage Verification

~~~mermaid
flowchart TD
    A["Verify profile and sampler"] --> B["Send controlled traffic"]
    B --> C{"App creates/exports spans?"}
    C -->|"No"| D["Check instrumentation, parent context, sampling"]
    C -->|"Yes"| E{"Collector receives full candidate spans?"}
    E -->|"No"| F["Check endpoint, network, exporter, and head sampling"]
    E -->|"Yes"| G{"Tail policy retains desired traces?"}
    G -->|"No"| H["Check status, latency, attributes, decision_wait"]
    G -->|"Yes"| I["Verify backend, service.name, and trace IDs"]
~~~

### Verifying Error and Latency Policies

In staging:

1. Call a successful endpoint, a controlled slow endpoint, and a controlled failing endpoint.
2. With low head ratio, expect that individual traces may not appear.
3. With tail sampling, confirm the Collector receives candidate spans and retains error/slow traces per policies.
4. Inspect span status codes/statuses, not just HTTP responses.
5. Verify module spans for `order`/`inventory` if integration instrumentation is enabled.
6. Confirm async listeners remain linked to the right trace if context propagation is enabled.

In production, observe over a sufficiently wide time window and compare against full-traffic metrics. A specific missing trace may be due to sampling, exporter failure, tail policy, or an incorrect query; do not immediately assume the module did not run.

## 15. Sampling Troubleshooting Table

| Symptom | Possible cause | Check step |
| --- | --- | --- |
| Request succeeds but no trace found | Head sampler did not select trace | Check probability and parent sampled flag |
| Child service missing spans | Parent context not propagated or child sampler ignores parent | Check `traceparent`, client builder, and sampler |
| Error trace missing despite tail policy keeping ERROR | SDK head-dropped before Collector, or span lacks ERROR status | Check SDK ratio, Collector input, and span status |
| Trace appears in Collector debug but not in backend | Exporter/pipeline/backend error | Check Collector exporter logs, auth/TLS, and query |
| Trace missing trailing spans | `decision_wait` too short or spans arrive late | Monitor late spans, increase wait, and check network |
| Tail sampler memory spikes sharply | Traffic, trace size, `num_traces`, or `decision_wait` too high | Size properly, configure memory limiter, shard/route, and load test |
| Single trace split across multiple Collectors | Routing not keyed by trace ID | Use trace-aware load balancing / sticky routing |
| Staging test cannot reproduce trace | Low sampling ratio and few requests | Temporarily raise sampling during the test window |
| Module spans missing while HTTP span exists | Module instrumentation inactive or module span dropped | Check Insight, module graph, and trace tree |
| Event listener outside original trace | Context propagation lost or listener retried after restart | Check executor, trace context, and correlation/event ID |
| Error rate on dashboard differs from trace backend | Metrics measure full traffic; traces are only a sample | Expected difference; do not infer error rate from raw trace count |
| Production costs jump after deployment | Sampling rate, span count, or attributes increased | Compare volume/trace, spans per trace, and backend ingestion |

## 16. Lab Exercise: Building a Sampling Policy for Staging and Production

Prepare a Spring Boot/Modulith application with `order` and `inventory` modules, a tracing exporter, and a test OpenTelemetry Collector.

1. **Local baseline:** set 100% sampling, invoke an endpoint across both modules, and verify HTTP and module spans.
2. **Staging ratio:** set a 25% ratio, send a known batch of requests, and compare expected vs. received traces over a wide enough window.
3. **Staging smoke test:** temporarily raise to 100% during a release verification window, confirm traces for every scenario, then restore config.
4. **Production ratio:** pick an initial rate based on traces/sec, trace size, and retention; document the budget before deploying.
5. **Tail policy:** configure policies to keep `ERROR`-status traces, keep traces above a latency threshold, and sample a small baseline percentage.
6. **Head/tail interaction:** verify the SDK sends full candidate traces if the goal is keeping all errors; do not let ratio head sampling drop traces before the Collector.
7. **Distributed consistency:** call a downstream service and confirm parent-based sampling preserves full-trace consistency.
8. **Async listener:** publish `OrderPlaced`, check context propagation across the executor, and inspect listener spans.
9. **Collector capacity:** run a load test and observe memory, pending traces, decision latency, and late spans.
10. **Data verification:** compare full-traffic metrics with sampled trace counts, and confirm audit/business state does not depend on trace sampling.

Decision record template:

| Environment | Head sampler/rate | Tail policies | Goal | Post-deploy evidence |
| --- | --- | --- | --- | --- |
| Local | always-on / 100% | Optional or experimental | Easy reproducible debugging | … |
| Staging | 25% steady-state; 100% for timed smoke tests | Keep error/slow if Collector is deployed | Release verification | … |
| Production | Budget-based parent-based ratio | Keep error/slow plus baseline sample if capacity permits | Incident investigation at controlled cost | … |

Values in the table are **design examples** and must be tuned to your project's workload and backend.

### Self-Check Questions

1. When does head sampling make its decision, and why can't it know whether a request will fail at the end?
2. What data does tail sampling need to buffer before deciding?
3. Why does setting SDK sampling to 5% prevent the tail sampler from guaranteeing retention of all error traces?
4. How does parent-based ratio sampling help when a request crosses multiple services?
5. Why can 10 requests at a 10% rate yield zero traces in the backend?
6. Why are full-traffic error metrics still necessary when traces are sampled?
7. If an async `@ApplicationModuleListener` loses trace context, how will the tail sampler see the listener branch?
8. Why must every span of a trace reach the same Collector instance when using tail sampling?
9. What are the impacts of a `decision_wait` that is too short versus too long?
10. Can trace sampling replace audit records or the Event Publication Registry? Why or why not?

## 17. Summary

**Sampling in staging and production is an operational decision**, not merely a number in YAML. Spring Boot lets you configure trace probability with `management.tracing.sampling.probability`; newer versions with OpenTelemetry also let you select samplers like `parent-based-trace-id-ratio`. Staging can temporarily elevate sampling during verification windows; production requires rates grounded in traffic, SLOs, capacity, and budget.

Head sampling reduces traffic immediately at the application, but cannot select traces based on errors or latency appearing after the decision. Tail sampling at the Collector can keep failed/slow traces, yet requires full candidate spans, waiting windows, sufficient memory, and trace-aware routing so all spans of a trace reach the same sampler. In Spring Modulith, verify module spans and event listener context before concluding a branch is unobserved. Finally, use metrics for full-traffic statistics, traces for investigating selected executions, and audit/business records for complete business evidence.

## References

- [Spring Boot — Tracing and Sampling](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html).
- [OpenTelemetry — Sampling Concepts](https://opentelemetry.io/docs/concepts/sampling/).
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/).
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/tailsamplingprocessor/README.md).
