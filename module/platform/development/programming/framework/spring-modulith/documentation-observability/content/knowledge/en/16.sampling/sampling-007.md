# How Sampling Affects Incident Investigation

## 1. What Can Sampling Change When an Incident Occurs?

In a Spring Boot application using **Spring Modulith**, a single request may cross multiple application modules such as `orders`, `payments`, `inventory`, and `notifications`. Spring Modulith can create observations/spans at module entry points; Micrometer Tracing links spans into a trace so operations teams can follow the request and pinpoint the failing or slow segment.

In production, systems typically do not collect every trace. **Sampling** selects a subset of traces to record and export in order to control telemetry traffic, memory, storage cost, and query speed. This choice directly affects incident investigation: a failing request may have genuinely executed while its trace was not saved; a retained trace may lack downstream spans; and visible traces may underrepresent the rarest or slowest requests.

This lesson **"How Sampling Affects Incident Investigation"** belongs to the **Sampling** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The goal is knowing how to interpret data during an incident, distinguish "no trace" from "no activity", combine metrics/logs/module graphs, and choose an appropriate sampling policy.

After this lesson, you will be able to:

- Explain how sampling affects retained traces, completeness, and representativeness of investigative data.
- Estimate the likelihood of missing rare incidents under probabilistic head sampling.
- Identify traces missing spans due to sampling, propagation, instrumentation, or export errors.
- Understand why tail sampling can prioritize error/slow traces and the prerequisites for it to work properly.
- Combine event metrics, module spans, logs, trace exemplars, and the module graph to identify root causes.
- Establish an incident investigation workflow and make controlled sampling adjustments.

## 2. Where Does Sampling Act in the Pipeline?

A typical observability pipeline:

```mermaid
flowchart LR
    A["Request / module invocation"] --> B["Micrometer Observation"]
    B --> C["Micrometer Tracing"]
    C --> D["SDK sampler"]
    D -->|"Selected"| E["Recorded spans"]
    E --> F["Span processor / exporter"]
    F --> G["Collector"]
    G --> H["Trace backend"]
    D -->|"Dropped"| X["No spans to export"]
    G --> I["Tail sampler (if configured)"]
    I --> H
```

**Head sampling** decides early, usually when the root span/trace is created in the SDK. If the trace is not selected, the SDK may skip recording its spans and omit sending them to the exporter. **Tail sampling** decides later, usually at the OpenTelemetry Collector, once the Collector has received the spans needed to evaluate the trace.

These two stages create critical differences during investigations:

| Stage | What sampling can do | What it cannot do |
| --- | --- | --- |
| SDK/head sampler | Drop traces before export; reduce spans and outbound traffic | Does not stop requests or domain events from executing |
| Exporter | Ships recorded spans | Cannot recover spans already dropped by the SDK |
| Collector/tail sampler | Keeps or drops traces based on errors, latency, attributes, or probability | Cannot evaluate traces the Collector never received |
| Trace backend | Stores and queries exported data | Has no intrinsic visibility into unsampled requests |

**Sampling is a telemetry collection policy, not a business execution policy.** Requests can still place orders, events can still be published, and listeners can still run even when the corresponding trace is not stored.

## 3. Head Sampling Makes Rare Incidents Easy to Miss

With head sampling probability `p`, each new trace is selected with that probability. If an incident produces only a single trace and the sampler keeps 10%, the chance that trace is absent is 90%.

If there are `n` independent traces associated with the same type of incident and each trace has selection probability `p`, the probability of missing all of them is approximately:

\[
P(\text{miss all})=(1-p)^n
\]

Example at 10% sampling:

| Incident-related trace count | Probability of missing all |
| ---: | ---: |
| 1 | 90.0% |
| 5 | 59.0% |
| 10 | 34.9% |
| 20 | 12.2% |
| 30 | 4.2% |

These numbers assume each trace is selected independently with 10% probability. This is an estimation model, not a guarantee for a small set of requests. With parent-based sampling, decisions generally apply to the entire trace rather than independently per span.

### 3.1. Rare Incidents May Not Appear in the Trace Backend

Suppose the `payments` module times out once in a million transactions. If the application uses only 5% head sampling, the probability that transaction's trace gets selected is only 5%, assuming the decision cannot inspect later error attributes.

An investigator may see:

- Aggregate metrics showing a slight bump in errors or latency.
- Logs recording the exception and correlation ID, depending on logging configuration.
- No trace for the failed request in the trace backend because the trace was dropped before the exporter.

Absence of a trace in the backend **does not prove the request did not run**. Use metrics/logs and business records to confirm the request occurred, then inspect the sampling policy.

### 3.2. Random Sampling Does Not Prioritize Errors

A standard probabilistic head sampler does not know whether a request will succeed or fail when deciding at the start. Therefore, failing traces and successful traces have the exact same selection probability unless additional policies exist.

This can create cognitive bias:

- Operations only sees successful traces and assumes the system is healthy.
- A rare failing path in `inventory` has no representative trace.
- p99 traces or the slowest requests may be absent from a small sample.
- A dashboard counting traces in the backend might be mistaken for total actual requests.

When measuring overall error rates or latency, prioritize **metrics collected independently of trace sampling**. Traces serve to drill down into detailed root causes for a subset of transactions, not to replace aggregate indicators.

## 4. Sampled Traces Can Still Lack Spans

Being selected by the head sampler does not guarantee a trace will arrive intact in the backend. There are several causes:

| Cause | Symptom | How to distinguish |
| --- | --- | --- |
| Head sampling drops trace | No trace or corresponding spans in backend | Check sampler, sampling probability, and trace flags |
| Context propagation lost | Downstream span has a different trace ID or no link to publisher | Inspect HTTP headers, executors, Reactor Context, or message headers |
| Instrumentation does not cover call site | HTTP span exists but module entry span is missing | Check Modulith core, module APIs, and Spring bean call paths |
| Exporter/Collector failure | Some or all spans fail to reach backend | Check exporter errors, queues, Collector logs, and dropped spans |
| Tail sampler decides too early | Late-arriving spans are omitted from retained trace | Check decision wait, routing, and service latencies |
| Backend retention/indexing | Trace was received but fell outside query window or is hard to find | Check retention, service name, time range, and index |

In particular, if `orders` publishes `OrderPlaced` and the `inventory` listener runs on another executor, a missing listener span may be due to lost context. If the listener still executed while the trace broke, inspect **context propagation** before blaming the module or event.

## 5. Sampling and Other Spring Modulith Signals

Sampling primarily affects traces. Other signals have separate collection lifecycles:

| Signal | What question does it answer? | Does trace sampling drop it directly? |
| --- | --- | --- |
| Module graph / `/actuator/modulith` | Which modules exist and which modules do they depend on? | No. This is separate structural/endpoint data. |
| `module.events.published` | How many times were domain events published by module/event type? | No. This is a separate Micrometer counter, not a span. |
| Module entry spans | Which module entry points did a recorded trace traverse? | Yes. Spans belonging to dropped traces may not be exported. |
| Logs | What events, messages, and exceptions did the application record? | Not automatically. Log pipelines may have separate sampling/filtering. |
| Audit/business records | How were transactions and business states durably persisted? | No, when stored in an independent system. |

For example, the `orders` publication counter can increment even when the request's trace was dropped by the head sampler. The module graph still depicts the structural dependency between `orders` and `inventory`. Logs may still capture exceptions while the trace backend has no span to open.

**Never add event metrics and trace counts together to compute request counts.** One publication can trigger multiple listeners, and one trace can contain multiple spans. They are different units of measurement.

### 5.1. Reading Module Spans When a Trace is Retained

Spring Modulith module entry spans can carry tags such as:

- `module.identifier` — identifier of the observed module.
- `module.name` — display name of the module.
- `module.invocation-type` — invocation kind, e.g., bean or event listener.
- `module.method` — method at the module entry point.

If a trace is sampled and instrumentation is active, these tags let you filter interactions crossing `inventory` or `payments`. Yet when tags are absent, check whether the trace was sampled out, instrumentation was missing, or the backend did not index attributes. Never conclude a module was not called based solely on an empty trace query.

## 6. Impact on Interpreting Error Rates and Latency

### 6.1. Do Not Treat Trace Counts as the Request Denominator

Suppose out of 10,000 requests, 500 fail. At 10% sampling, the backend may receive ~1,000 traces; errors in the sample might be ~50 if sampling is random and consistent, though exactly 50 is not guaranteed.

If a dashboard computes:

\[
\text{error rate}=\frac{\text{error traces}}{\text{all traces}}
\]

the result is merely the **error rate of the sampled trace set**, which may approximate the true rate under random sampling with a large enough sample, but should never replace fully instrumented request/error metrics. With error-prioritizing tail sampling, retained traces are intentionally skewed toward errors; dividing error traces over that set will **overestimate** the actual error rate.

Use HTTP server request metrics, business outcome metrics, or consumer success/failure metrics as aggregate figures. Tracing helps drill down from metrics or alerts into concrete detailed examples.

### 6.2. Latency Percentiles from Sampled Traces Can Miss the Tail

Under random sampling with a large sample, latency distributions can provide a useful estimate. However, when rare incidents cause extremely slow requests, a small sample can miss the p99/p99.9 tail. Tail sampling prioritizing slow traces aids debugging, yet the retained trace set no longer represents the raw latency distribution.

Therefore:

- Use continuously collected histogram/timer metrics to monitor percentiles when supported by your registry/backend.
- Use traces to pinpoint which modules/spans caused latency in retained slow samples.
- Do not compute overall traffic p99 from tail-sampled traces and treat it as true p99.
- Clearly label dashboards to indicate whether latency reflects **sampled traces** or full-traffic metrics.

### 6.3. Weighted Estimation Only Fits Known Probabilistic Sampling

With uniform random head sampling at probability `p`, you can roughly weight counts by `1/p` to estimate total traces from a sample, provided sampling decisions and collection satisfy the assumptions. For example, 100 sampled traces at p=0.1 may represent roughly 1,000 traces.

This is a **statistical estimate**, not an exact count. Never apply this simple multiplier to traces retained by a tail sampler filtering for errors/latency, because that policy selects traces purposefully with non-uniform retention probabilities.

## 7. How Does Tail Sampling Keep Critical Traces?

**Tail sampling** defers the decision until the Collector receives the trace's necessary spans. The Collector can then keep:

- Traces containing spans with status `ERROR`.
- Traces whose total latency exceeds a threshold.
- Traces passing through a specific module or service.
- A percentage of successful traces to maintain a baseline sample.

Example policy: keep all error traces, keep traces slower than 2 seconds, and keep 5% of remaining traces. This increases the odds of having useful traces during an incident, though it is not free.

### 7.1. Prerequisites for Tail Sampling to Aid Incident Investigation

1. The SDK/agent must send the necessary spans to the Collector. If the app's head sampler dropped the trace, the Collector cannot recover it.
2. All spans of the same trace must be routed to **the same tail-sampling Collector instance**.
3. The Collector must wait long enough for late spans; too short a `decision_wait` can leave spans missing.
4. Error statuses and required attributes must be properly instrumented for policies to match.
5. The Collector needs sufficient memory/CPU and monitoring for queues, dropped spans, decision cache, and export errors.

### 7.2. Policy Illustration

The abbreviated snippet below only illustrates the concept; adapt it to your OpenTelemetry Collector Contrib version:

```yaml
processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 2000
      - name: keep-baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
```

For tail policies to see sufficient traces, the SDK may need to send 100% of spans to the Collector, e.g., configuring the `always-on` OpenTelemetry sampler in Spring Boot 4.2:

```yaml
management:
  opentelemetry:
    tracing:
      sampler: always-on
```

With this configuration, the Collector becomes the final decision-maker on which traces reach the backend. You must account for application-to-Collector traffic and Collector capacity; it does not mean the final backend has to store 100% of traces.

With multiple Collector gateways, use trace-ID routing so spans of a single trace are not scattered randomly across instances. If spans arrive after decision time, the Collector may fail to include late spans in the already-made decision.

## 8. Incident Investigation Workflow When Traces Are Sampled

When an alert reports elevated latency in `inventory` or errors in the `notifications` listener, follow this sequence:

### Step 1: Identify Scope and Time Window

- Record incident start/end times, environment, service name, and deployed version.
- Identify the affected module/operation, e.g., `inventory.reserve`.
- Check metrics dashboards for traffic, error rate, latency, and event publication rate.

Do not start by assuming the trace backend contains every request.

### Step 2: Check Metrics Independent of Trace Sampling

In Spring Modulith, inspect `module.events.published` by module/event type; for HTTP/consumers, inspect separately instrumented request counts, error counts, durations, and processing outcomes.

Illustrative PromQL examples if your exporter emits matching series:

```promql
# Domain event publication rate by module.
sum by (module_identifier) (
  rate(module_events_published_total[5m])
)

# Error request rate by service/route if the application exposes matching metrics.
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
```

Metric and label names must be verified via `/actuator/prometheus` and your actual backend. These queries measure metrics independent of trace sampling decisions; they can still be affected by scrape gaps, meter filters, or separate metrics pipelines.

### Step 3: Inspect the Active Sampling Policy

- Check `management.tracing.sampling.probability` for the running profile.
- With OpenTelemetry, verify sampler type and parent-based behavior.
- If using tail sampling, verify Collector policies, decision wait, and trace-ID routing.
- Confirm sampling config is applied across all services participating in the trace.

### Step 4: Locate Traces and Check Completeness

- Search by trace ID from logs if available; otherwise filter by service, time range, route, and attributes.
- Confirm the presence of root/server spans and expected downstream spans.
- Open module entry spans and inspect `module.identifier`, `module.invocation-type`, and `module.method`.
- Check span status, exceptions, duration, parent IDs, and span links.
- If module spans are missing, check instrumentation and context propagation before concluding the module did not run.

### Step 5: Correlate Logs and Business State

Search logs sharing the trace ID/span ID if correlation is enabled. Read exceptions and business messages; cross-check order status, publication registry, or transaction records within authorized access. Never dump all user IDs/order IDs into metric labels just to solve a single investigation.

### Step 6: Evaluate Whether Sampling Needs Adjustment

- If the incident is rare and head sampling missed traces, consider a controlled rate increase or tail sampling.
- If the Collector receives incomplete spans, fix SDK sampler/propagation/routing before changing policies.
- If the backend is overloaded, do not hastily switch to 100% system-wide head sampling; bound scope, duration, and traffic.
- Log the change, approver, start/end times, and rollback plan to restore baseline sampling after the incident.

## 9. Common Investigation Scenarios

| Scenario | Observable data | Interpretation |
| --- | --- | --- |
| Request fails yet no trace found | HTTP/error metrics or logs show exception; trace backend empty | May be dropped by head sampling, exporter failure, or wrong query time range. |
| Root trace exists but `inventory` span is missing | HTTP and `orders` spans appear | Check Modulith instrumentation, proxy/API boundaries, and propagation into executor/listener. |
| Only successful traces visible | Traces look healthy, yet error metric rises | Head sampling may be missing rare errors; inspect metrics/logs and review tail policy. |
| Tail sampler retains many error traces | Backend shows a high share of error traces | This is a purposefully selected subset; do not treat this ratio as overall error rate. |
| Module spans appear disconnected | Span exists on publisher while listener starts a new trace | Check context propagation; for message brokers check header inject/extract. |
| Trace backend p99 lower than metrics dashboard | Sampled traces omit extreme slow outliers | Compare calculation methods, sampling policies, and metric histograms. |
| After raising sampling, Collector starts dropping spans | Traffic/queues/memory grow | Narrow scope or tune Collector; check trace-ID load balancing. |
| Event counter rises while matching traces are absent | Publication metric still records; trace sampled out or export failed | Two independent pipelines; do not infer the event never ran. |

## 10. Adjusting Sampling During an Incident

When extra visibility is needed during an incident, sampling changes must have **clear scope and time limits**:

1. Prefer applying to relevant services/routes/modules if your architecture supports selective policies.
2. If only service-wide head sampling probability is available, increase incrementally while watching spans/sec, queues, exporter errors, Collector memory, and backend ingestion.
3. If using tail sampling, confirm the SDK sends full spans to the Collector, spans of the same trace route properly, and policies match status/latency.
4. Record the change timestamp, duration window, and responsible owner.
5. Once required evidence is gathered, restore baseline sampling to prevent unintended cost and sensitive data accumulation.

Example profile for a test environment:

```yaml
# application-incident-lab.yml
management:
  tracing:
    sampling:
      probability: 1.0
```

This is strictly a **lab or low-traffic investigation window** config. It is not a recommendation to turn on 100% sampling across all of production. With OpenTelemetry + tail sampling, SDK samplers must align with the tail-sampling architecture; if the SDK already dropped traces, Collector policies cannot save them.

## 11. What Sampling Cannot Replace

- **Metrics:** track counts, rates, and distributions over time across all traffic; trace sampling does not replace counters/histograms.
- **Logs:** record concrete events and exceptions. Log pipelines may have their own sampling, so know whether logs are filtered independently.
- **Audit/event store:** durably persists business data for reconciliation. Sampled traces are not an audit ledger.
- **Module graph:** describes module structure and dependencies; sampling never changes the graph.
- **Context propagation:** carries trace context across threads or transports. Sampling cannot fix lost context.
- **Instrumentation:** creates observations/spans at proper points. Sampling cannot generate module spans for uninstrumented code.

When querying specific users or orders, use authorized business data and appropriate correlation IDs in logs/traces; do not turn metric tags into an identity database.

## 12. Checklist When Reading Traces During an Incident

| Question | What to verify |
| --- | --- |
| Could the trace have been dropped by the head sampler? | Sampling probability, sampler type, and parent decision. |
| Is tail sampling in use? | Collector policies, decision wait, capacity, and trace-ID routing. |
| Do services agree on propagation? | W3C/B3 headers, auto-configured HTTP clients, and message instrumentation. |
| Does the trace contain full module spans? | Modulith core, module APIs, listener instrumentation, and async context. |
| Did the backend receive full data? | Exporter errors, queues, Collector dropped spans, backend ingestion/retention. |
| Do metrics confirm business activity? | Event publication counters, HTTP/consumer metrics, and scrape health. |
| Do logs have correlation? | Trace ID/span ID, MDC integration, log sampling, and retention. |
| Can conclusions be drawn from sampled traces? | Explicitly state that traces are a sample, noting policy and statistical limits. |
| Is a temporary sampling change needed? | Scope, duration, capacity, access permissions, and rollback. |

## 13. Key Takeaways

Sampling helps control tracing costs, yet also means **the trace backend does not contain every request that ran**. Head sampling can miss rare incidents right at the start; even selected traces can lack spans due to instrumentation, context propagation, exporters, or tail samplers. Therefore, not finding a trace never proves business logic failed to execute.

In Spring Modulith, combine **module spans** to follow instrumented boundaries, **event metrics** to measure publications, **module graph/Actuator** to understand structure, and **logs/business records** to confirm specific errors. When error/slow traces must be prioritized, tail sampling helps, provided the Collector receives complete spans for the trace with proper routing and capacity.

During incident investigation, first check the sampling policy and trace completeness, then cross-check metrics/logs and business state. Keep any sampling adjustments time-bounded, monitor telemetry load, and restore baseline configuration once the incident concludes.

## References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): sampling probability, parent-based samplers, trace propagation, and exporters.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): tracing and sampling configuration in Boot 3.5.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): head sampling, tail sampling, and rationale for sampling choices.
- [OpenTelemetry — Trace SDK specification](https://opentelemetry.io/docs/specs/otel/trace/sdk/): sampler decisions, recording, and exporting spans.
- [OpenTelemetry Collector — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): error/latency policies, decision wait, and processor operations.
- [OpenTelemetry Collector — Agent to Gateway](https://opentelemetry.io/docs/collector/deploy/other/agent-to-gateway/): routing spans by trace ID so tail sampling receives complete traces.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry observations/spans and event metrics.
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/): tracer abstraction, context propagation, and log correlation.

> **Disclaimer:** Sampling policies, sampler names, exporters, and Collector processors depend on your Spring Boot/OpenTelemetry versions. Metrics, PromQL, and YAML in this lesson are illustrative examples; verify metric names, property binding, status codes, transports, and capacity in your actual environment before using them in production investigations.
