# Sampling Probability and Collection Rate

In a Spring Boot application, a single request can create multiple spans: an HTTP server span, a module entry span for `orders`, a span for `payments`, and spans for database or external service calls. Storing every trace at high traffic rapidly increases transmission, storage, and query costs. **Sampling** determines which traces are retained for export to the tracing system; **sampling probability** is the target probability/rate of a probabilistic sampler.

In Spring Boot, the commonly used property is `management.tracing.sampling.probability`. The default value described in Spring Boot documentation is **0.1 (10%)**. Setting `1.0` selects all eligible root traces via the sampler; setting `0.0` causes the ratio sampler to select no root traces. However, the number of traces collected within an observation window **does not necessarily equal the exact configured ratio**, and a parent trace's decision in a distributed system can affect child spans.

This lesson belongs to the **Sampling** chapter in the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module's goal is to use Spring Modulith to generate application module boundary documentation and observe interactions in Spring Boot via module graphs, Actuator, event metrics, tracing, and context propagation. This lesson explains sampling probability, how to calculate collection rates, OpenTelemetry samplers, and how to choose an appropriate policy.

> Main configuration examples use Spring Boot 4.2 and compatible Spring Modulith 2.2. Basic tracing properties also appear in earlier Boot branches, though sampler lists and starter names depend on version. Check the documentation for your actual BOM before applying.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain sampling, sampling probability, sampled traces, and actual collection rates.
2. Calculate expected trace counts from request traffic and sampling probability.
3. Understand why 10% sampling does not mean keeping exactly 1 trace out of every 10 requests.
4. Distinguish head sampling and tail sampling.
5. Interpret the behavior of `parent-based-trace-id-ratio` and OpenTelemetry samplers supported by Spring Boot.
6. Configure sampling probability in `application.yml`.
7. Explain the effect of the parent trace's sampled flag on downstream services and modules.
8. Distinguish tracing sampling from metrics, logging, the module graph, and the event publication registry.
9. Choose a suitable sampling strategy for local development, staging, and production.
10. Diagnose missing traces, incomplete traces, or unexpected collection rates.

## 2. What is Sampling?

**Sampling** is selecting a subset of traces/spans to record and send to the tracing backend. As traffic grows, sampling helps reduce:

- The number of exported spans.
- Bandwidth from the application to the collector/backend.
- Storage capacity and ingest costs.
- Query and rendering load in Jaeger, Zipkin, Tempo, or equivalent systems.

A trace can contain many spans. With a **parent-based** sampler, the decision is usually made at the root span and followed by child spans, keeping traces more consistent across services.

~~~mermaid
flowchart TD
    R["New request / root span"] --> S{"Sampling decision"}
    S -->|"sampled"| K["Record spans"]
    S -->|"not sampled"| D["Do not export trace spans"]
    K --> E["Exporter / Collector"]
    E --> B["Trace backend"]
    D -. "Context may still be propagated<br/>with sampled flag = 0" .-> C["Downstream service"]
~~~

**Not exporting spans** does not necessarily mean the trace ID is stripped from context; trace context can still be propagated so downstream services know the parent and sampled state.

### 2.1. Sampling is Not Context Propagation

| Mechanism | Question | Impact |
| --- | --- | --- |
| **Sampling** | Should this trace be recorded and exported? | Decides whether to keep or drop span data |
| **Context propagation** | Does the next operation know the parent trace/span? | Passes trace ID, parent context, and sampled flag across threads/services |
| **Instrumentation** | Which operations create spans? | Determines which HTTP, database, module entry, or custom operations are observed |
| **Exporter** | Where is recorded data sent? | Ships spans to the collector/backend |

Thus, it is possible to **propagate trace context without exporting spans** when a trace is not sampled. Conversely, if instrumentation or the exporter is not working, setting probability to 1.0 will not produce traces on its own.

## 3. What Does Sampling Probability Mean?

In simple probabilistic configuration, probability `p` lies in the range:

\[
0 \leq p \leq 1
\]

| Value | Interpretation |
| ---: | --- |
| `0.0` | 0% probability of selecting root traces |
| `0.01` | Target roughly 1% of root traces |
| `0.05` | Target roughly 5% |
| `0.1` | Target roughly 10%; documented Spring Boot default |
| `0.25` | Target roughly 25% |
| `0.5` | Target roughly 50% |
| `1.0` | Select 100% of eligible root traces according to the sampler |

**Probability is a sampler parameter, not an exact per-minute count guarantee.** If 100 requests arrive within a short window with p = 0.1, you cannot guarantee that exactly 10 traces will appear.

### 3.1. Expected Trace Count

If there are `N` independent root traces each with sampling probability `p`, the expected number of retained traces is:

\[
E[X] = N \times p
\]

| Root traces in period | Probability | Expected trace count |
| ---: | ---: | ---: |
| 1,000 | 0.1 | 100 |
| 10,000 | 0.1 | 1,000 |
| 50,000 | 0.05 | 2,500 |
| 100,000 | 0.01 | 1,000 |
| 20,000 | 0.5 | 10,000 |

This is an **expected value**, not a guaranteed outcome for every individual run.

### 3.2. Variance Around the Expected Value

Under an independent Bernoulli model, the standard deviation of the number of selected traces is:

\[
\sigma = \sqrt{N p (1-p)}
\]

Example `N = 1,000`, `p = 0.1`:

\[
E[X] = 100,\qquad
\sigma = \sqrt{1000 \times 0.1 \times 0.9} \approx 9.49
\]

Under a normal approximation when sample size is large enough, the interval `E[X] \pm 2\sigma` contains most outcomes. In this example, an actual count around **81 to 119** is completely normal.

These numbers illustrate statistical fluctuation. A trace-ID ratio sampler may use a deterministic decision from the ID/hash rather than flipping an independent coin per request; given appropriately distributed trace IDs, the overall ratio still approaches the target probability as volume grows.

### 3.3. Why Do Short Windows Skew Easily?

Suppose p = 0.1:

- 10 root traces: zero traces might be selected, or 1–3 traces.
- 100 root traces: results tend to be closer to 10, though variance remains.
- 100,000 root traces: the overall ratio tends to stabilize if traffic and sampler are uniform.

Do not conclude the sampler is broken just because a single minute collects 7% or 14% of traces. Inspect a longer window with sufficient root volume and check whether services share the same policy.

## 4. Configuring Sampling in Spring Boot

Spring Boot provides the property `management.tracing.sampling.probability`. The documented default is `0.1`.

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1
~~~

Set 100% sampling in a lab:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

Or disable sampling of root traces under the ratio sampler:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.0
~~~

**Note:** The final behavior still depends on the sampler implementation. With OpenTelemetry and the default parent-based sampler, probability applies to **root traces with no parent**; child spans obey the parent's sampled decision. Therefore, `1.0` on one service will not automatically turn an upstream trace already marked unsampled into a sampled trace.

### 4.1. Example Dependencies with OpenTelemetry

In a Spring Boot 4.2 project whose versions are managed via BOM:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    runtimeOnly 'org.springframework.boot:spring-boot-starter-opentelemetry'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

Illustrative OTLP/HTTP export configuration:

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 0.1
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
~~~

A collector/backend must be listening at that endpoint. Probability only decides whether the sampler retains the trace; it does not replace tracer dependencies, instrumentation, exporter, or network connectivity.

### 4.2. Choosing an OpenTelemetry Sampler

With OpenTelemetry in Spring Boot, you can configure the sampler via `management.opentelemetry.tracing.sampler`.

| Sampler | Behavior |
| --- | --- |
| `always-on` | Sample every trace/span processed by the sampler |
| `always-off` | Sample no traces/spans |
| `trace-id-ratio` | Select a ratio based on trace ID and `management.tracing.sampling.probability` |
| `parent-based-always-on` | If a parent exists, follow the parent's sampled decision; if no parent, always sample |
| `parent-based-always-off` | If a parent exists, follow the parent's sampled decision; if no parent, do not sample |
| `parent-based-trace-id-ratio` | If a parent exists, follow the parent's sampled decision; if no parent, use trace-ID ratio |

Spring Boot's default sampler when using OpenTelemetry is **`parent-based-trace-id-ratio`**. If no sampler is declared, you can still tune the probability with `management.tracing.sampling.probability`.

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
~~~

In this example, root traces are selected at a 10% ratio while child spans follow the parent's decision. This is suitable for distributed traces requiring cross-service consistency.

**Do not mechanically apply this OpenTelemetry sampler property to Brave.** With Brave, sampler and exporter configuration depends on the corresponding Micrometer Tracing/Boot integration; consult the documentation for the exact bridge.

## 5. Head Sampling and Tail Sampling

- **Head sampling:** decides immediately when the trace/span starts, before knowing the final outcome of the request.
- **Tail sampling:** waits until most or all of the trace is received before deciding to keep or drop based on observed data.

~~~mermaid
flowchart TB
    subgraph H["Head sampling — SDK"]
        A["Root span starts"] --> B{"Sampler decides early"}
        B -->|"keep"| C["Send sampled spans"]
        B -->|"drop"| D["Do not export spans"]
    end
    subgraph T["Tail sampling — Collector"]
        E["Collector receives spans"] --> F["Buffer by trace ID"]
        F --> G["Evaluate status / latency / attributes"]
        G -->|"keep"| I["Export trace"]
        G -->|"drop"| J["Drop trace"]
    end
~~~

### 5.1. Head Sampling

Advantages:

- Early decision, simple, and low cost.
- Reduces data right at the application/SDK before sending over the network.
- Fits high-traffic systems needing a fixed target rate.
- Easy to pair with parent-based sampling to keep traces consistent across services.

Critical limitation:

**A head sampler does not know future outcomes.** When the root span starts, it does not know whether the request will return 500, take 5 seconds, or pass through a failing listener later. Thus, probabilistic head sampling cannot guarantee "keeping 100% of error traces" based on errors occurring later.

If p = 0.1 and a failing request falls into the dropped 90%, the application cannot retroactively recover a trace that was never recorded/sent from the start upon seeing an error at the end of the request.

### 5.2. Tail Sampling

Tail samplers typically live in the **OpenTelemetry Collector**. The collector buffers spans by trace ID, waits for a configured duration, and applies policies such as:

- Keep traces containing a span with status `ERROR`.
- Keep traces whose total duration exceeds a threshold.
- Keep traces carrying a specific attribute.
- Keep a probabilistic percentage of the remaining traces.

Abbreviated example configuration for Collector Contrib:

~~~yaml
processors:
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
      - name: sample-rest
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
~~~

This is **Collector-side configuration**, not Spring Boot's `application.yml`. For tail sampling to evaluate a trace, the Collector must receive the relevant spans before making a decision. Pipeline configuration, Collector Contrib version, policy semantics, and exporters must be verified against your actual deployment.

### 5.3. Operational Prerequisites for Tail Sampling

1. The Collector must **buffer traces** while waiting for a decision; this requires RAM and a `num_traces` limit.
2. Too short a `decision_wait` may trigger a decision before the final span arrives.
3. Spans with the same trace ID must be routed to **the same Collector instance/shard** to decide with complete data.
4. If the SDK already head-sampled and dropped 90% of traces before sending, the tail sampler only sees the remaining 10%; it cannot recover the dropped 90%.
5. The Collector must handle the load, monitoring traces dropped due to buffer exhaustion and decision latency.

If the goal is to retain error traces by status/latency, you typically configure the SDK to send all required data to the Collector (for example, an appropriate sampler like `always-on` at the input of the tail-sampling pipeline), and then let the Collector decide. Configuration must be consistent across participating services; changing only one service can still leave spans missing.

### 5.4. Quick Comparison

| Criterion | Head sampling | Tail sampling |
| --- | --- | --- |
| Decision timing | When the span/trace starts | After Collector receives sufficient data per policy |
| Knows final error/latency? | No | Possible, if spans carry the info and arrive in time |
| Reduces bandwidth from SDK? | Yes, drops spans before export | No if SDK sends everything to Collector |
| Where configured | SDK / Spring Boot sampler | Collector processor |
| Primary resource cost | Application/SDK and receiving backend | Collector RAM/buffers/CPU |
| Keeps 100% error traces? | Impossible with probabilistic head sampling alone | Possible per policy if Collector receives full traces and policy is configured properly |

## 6. Parent-Based Sampling and Distributed Traces

A request may traverse an API gateway, an orders service, and a payments service. Each service has a sampler, yet to avoid broken traces, child services must respect the parent's decision carried in the trace context.

~~~mermaid
sequenceDiagram
    participant G as API Gateway
    participant O as orders
    participant P as payments
    G->>G: Root sampler decides
    G->>O: HTTP + traceparent
    Note over O: Parent-based sampler<br/>reads sampled flag
    O->>P: HTTP + traceparent
    Note over P: Continues parent's<br/>decision
~~~

### 6.1. Traceparent and the Sampled Flag

With W3C Trace Context, the `traceparent` header carries the trace ID, parent span ID, and flags. The sampled bit indicates whether the parent wants the trace recorded according to the prior sampling decision.

- Parent sampled: the child service's parent-based sampler continues sampling the child.
- Parent not sampled: the parent-based sampler typically does not sample the child.
- No parent: the sampler decides as a new root trace.

This prevents services from making conflicting decisions for the same trace. Services must share compatible propagators and sampling policies.

### 6.2. Why Might Probability 1.0 Still Show No Trace?

A common scenario:

- The gateway receives a request and decides `sampled=0`.
- The gateway propagates the unsampled trace context to `orders`.
- `orders` uses `parent-based-trace-id-ratio` with probability 1.0.
- The `orders` sampler respects the unsampled parent, so the child is still not sampled.

Therefore, **1.0 is not a command to forcibly resample traces already dropped upstream** when using a parent-based sampler. If you want to change policy at a service boundary, you must understand the semantics and impact on trace completeness; avoid arbitrarily ignoring parent decisions, which fragments or duplicates traces.

### 6.3. Services with Different Configurations

| Service | Probability | Sampler |
| --- | ---: | --- |
| Gateway | 0.1 | parent-based ratio |
| Orders | 1.0 | parent-based ratio |
| Payments | 0.1 | parent-based ratio |

For a root trace selected by the gateway, orders and payments continue sampling according to the parent. For a root trace dropped by the gateway, children normally are not sampled. Therefore, you cannot simply add each service's individual ratio to calculate the overall trace rate.

If a service uses an independent sampler that ignores the parent, the backend may receive **partial traces** or disconnected fragments. When investigating, inspect trace IDs, parent span IDs, and sampled flags at every boundary.

## 7. Measuring Actual Collection Rate

Sampling probability is a **configuration setting**. Actual collection rate must be measured from incoming traffic and data retained by the sampler/exporter.

\[
\text{Observed sampling ratio}
=
\frac{\text{Number of traces received by backend}}
{\text{Number of eligible root traces}}
\]

Example over one hour:

- Gateway records 10,000 eligible root requests.
- Backend has 1,020 corresponding traces.
- Observed ratio is approximately:

\[
\frac{1\,020}{10\,000}=10.2\%
\]

10.2% is close to the 10% target. However, the denominator must be defined consistently: which requests create root traces, whether health-check routes are excluded beforehand, whether an upstream parent exists, and whether retries or multiple root operations occur for a single business transaction.

### 7.1. Do Not Divide Total Spans by Total Requests

One trace may have 1 span or 30 spans. Therefore, `span count / request count` is not the sampling ratio. Ratios must be calculated over **root/eligible traces**, not span counts.

Nor should you divide UI trace count by log line count: one trace might produce hundreds of log lines or none at all.

### 7.2. Export Ratio Differs from Sampler Ratio

| Ratio | Meaning |
| --- | --- |
| **Sampler decision ratio** | Fraction of root traces selected by the sampler |
| **Exporter delivery ratio** | Fraction of spans/traces successfully exported to the collector |
| **Backend ingest ratio** | Fraction of data actually received and stored by the collector/backend |

If the sampler selects 10% but the exporter errors or the collector drops data, the backend may receive less than 10%. Diagnosing this requires SDK exporter, Collector, and backend metrics/logs.

### 7.3. Testing Probability in a Lab

1. Set `probability: 1.0`, send 1,000 requests, and confirm nearly all eligible traces are recorded/exported.
2. Set `probability: 0.1`, send 10,000 requests, and count root traces in the backend.
3. Repeat several times under identical conditions.
4. Compare the observed ratio against 10% without expecting an exact 10% every time.
5. Check for exporter errors, gateway sampling, and upstream parents before drawing conclusions.

Do not use numbers from a tiny test load to extrapolate steady-state production rates.

## 8. What Does Sampling Affect in Spring Modulith?

Spring Modulith adds observability at application module boundaries. When instrumentation is enabled, a request can create module entry spans with metadata such as:

- `module.identifier`
- `module.name`
- `module.invocation-type`
- `module.method`

If the root trace is sampled and child spans follow the parent, module entry spans can appear in the trace backend. If the root trace is dropped during head sampling, module spans are usually not exported as sampled trace spans.

### 8.1. Sampling Does Not Disable Module Instrumentation

Distinguish between:

- **Instrumentation:** the framework creates an observation/span for an operation.
- **Sampling:** the sampler decides whether to record/export the span.
- **Export:** the exporter ships recorded spans to the collector/backend.

Instrumentation may still execute while the span is not exported due to sampling. Not seeing a module span in the UI does not prove the module was never called.

### 8.2. Sampling Does Not Reduce Event Publication Metrics

Spring Modulith provides publication metrics such as `module.events.published`. Metrics are recorded via `MeterRegistry`; tracing sampling decides which traces to keep. These two pipelines are independent.

| Signal | After 1,000 event publications with 10% trace sampling |
| --- | --- |
| Event publication counter | May increase by ~1,000 if instrumentation and metric registry are fully active |
| Sampled root traces | Expected ~100 traces if 1,000 independent root traces are eligible |
| Exported module entry spans | Depends on traces containing the span, parent sampling, instrumentation, and exporter |
| Listener completion | Requires Event Publication Registry or dedicated processing metrics |

**Do not multiply `module.events.published` by 0.1 to estimate published events.** Publication metrics are not reduced by 90% by the trace sampler.

### 8.3. Sampling Does Not Replace the Module Graph or Actuator

`GET /actuator/modulith` returns the module/dependency model. The module graph describes the structure discovered from code; sampling does not alter that graph. Sampling only affects collected trace data.

Accordingly:

- Use the module graph / Actuator to understand modules and dependencies.
- Use event metrics to count publications.
- Use tracing / module entry spans to analyze sampled executions.
- Use the Event Publication Registry / logs to inspect specific event processing states.

## 9. Choosing Probability by Environment

There is no single optimal ratio for every application. Weigh traffic volume, business criticality, storage cost, investigative goals, and tail-sampling capability.

| Environment | Common approach | Goal |
| --- | --- | --- |
| Local development | `1.0` while debugging | Easily observe every request in the lab |
| Integration test | High rate or `1.0` for tests asserting traces | Reproduce and verify span relationships |
| Staging | High enough rate to observe representative load; can toggle 100% for short tests | Catch regressions without excessive data volume |
| Low-traffic production | Can choose a higher rate | Sufficiently detailed traces at moderate cost |
| High-traffic production | Budget-based rate, optionally combined with tail sampling | Bound ingest while retaining traces of investigative value |

These rows are **decision guidelines**, not fixed recommended rates. Before increasing sampling in production, check backend capacity, ingest quotas, retention, data sensitivity, and peak traffic.

### 9.1. Increasing Sampling Has a Cost

If a system generates 100,000 root traces per hour:

| Probability | Expected traces per hour |
| ---: | ---: |
| 1.0 | 100,000 |
| 0.5 | 50,000 |
| 0.1 | 10,000 |
| 0.05 | 5,000 |
| 0.01 | 1,000 |

That is only the trace count; span count and byte volume depend on operation count, attributes, events, resource metadata, and span payloads. A long trace with many spans can cost many times more than a short trace.

### 9.2. Do Not Lower Sampling Just to Hide Exporter Failures

If the backend receives too few traces because the Collector is overloaded, the exporter times out, the network is flaky, the Collector drops spans due to buffer exhaustion, or the backend exceeds ingest quotas, lowering probability may relieve pressure, but you must measure where drops actually happen. Do not blame the sampler ratio alone when exporter delivery or backend ingestion is the bottleneck.

## 10. Illustrative Configurations by Goal

### 10.1. Local Lab: Capture Maximum Root Traces

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
~~~

Use for short-term debugging with low traffic and controlled upstream parents. If an external parent arrives unsampled, a parent-based sampler will still omit a full trace in this service.

### 10.2. Production: 5% Ratio

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.05
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
~~~

For new root traces, targets ~5%; child spans respect the parent. Evaluate actual trace counts, ingest costs, and investigative capability before locking in a long-term rate.

### 10.3. Do Not Record Traces at the SDK

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.0
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
~~~

For new root traces, the ratio sampler selects 0. Do not use this configuration if you still rely on traces for debugging; metrics and logging may continue working, but they do not replace trace spans.

### 10.4. Collector Tail Sampling for Errors and Slow Traces

~~~text
Spring Boot services
  SDK sends required spans
        |
        v
OpenTelemetry Collector
  tail_sampling processor
    - keep traces with ERROR
    - keep traces with latency > threshold
    - probabilistically sample the rest
        |
        v
Trace backend
~~~

At the ingress, the SDK must send enough data for the Collector to evaluate. With OpenTelemetry, you can choose an appropriate sampler like `always-on` for a tail-sampled pipeline, while controlling traffic into the Collector and configuring services consistently. Tail sampling can reduce data at the Collector → backend step, but does not reduce the span volume sent from the SDK to the Collector.

## 11. Common Misconceptions

| Claim | Accurate understanding |
| --- | --- |
| "Probability 0.1 means keeping exactly 1 out of every 10 requests." | It is a target probability/ratio; small-window results fluctuate. |
| "1.0 guarantees the service always has traces." | Only true for eligible root traces with an appropriate sampler, working instrumentation/exporter, and no upstream unsampled parent policy dropping it. |
| "Missing module span means the module was not called." | The trace may have been sampled out or the span failed to export. |
| "Sampling reduces event metrics by 90%." | No; event publication metrics use a separate pipeline from trace sampling. |
| "All spans are sampled independently." | A parent-based sampler typically makes children follow the parent's decision to keep traces consistent. |
| "Head sampling can keep every trace with an ERROR." | Head samplers do not know future errors when deciding at the root span. |
| "Tail sampling can recover traces dropped by the SDK." | No; the Collector only evaluates spans it actually receives. |
| "Tail sampling only needs adding a processor." | Requires buffering, decision wait, trace-ID routing, sizing, and Collector monitoring. |
| "Each service can pick an arbitrary rate and traces stay complete." | Mismatched samplers/propagators can split traces or drop spans. |
| "Sampling probability equals backend ingest rate." | Exporter delivery, collector drops, tail policies, and backend ingest also apply. |
| "Lowering sampling is the only way to cut costs." | You can also optimize attributes, span volume, retention, collector policies, and instrumentation. |
| "Sampling and context propagation are the same." | Sampling selects data; propagation carries trace context and parent relationships. |

## 12. Diagnostic Procedure When Collection Rate Differs from Expectations

When configured probability is 10% but the backend shows 2% or 30%, inspect layer by layer:

1. **Check the denominator:** are you counting root requests, traces, spans, or business transactions?
2. **Check the sampler:** is `management.tracing.sampling.probability` bound correctly for the active profile/environment?
3. **Check the sampler type:** is OTel using `parent-based-trace-id-ratio`, `trace-id-ratio`, or another sampler?
4. **Check the parent sampled flag:** is an upstream caller propagating an unsampled trace context?
5. **Check instrumentation:** do all requests create root spans? Are health-checks or special routes filtered out?
6. **Check the exporter:** are sampled spans successfully sent to the collector?
7. **Check the Collector:** tail policies, memory limits, `decision_wait`, trace-ID routing, and dropped traces.
8. **Check the backend:** ingest quotas, retention, query time range, and service name filters.
9. **Compare across a sufficiently large window:** low traffic fluctuates; do not conclude from a handful of requests.

### 12.1. Symptoms and Troubleshooting Steps

| Symptom | Possible cause | Check step |
| --- | --- | --- |
| Probability 1.0 but no traces | Upstream parent unsampled, tracer/exporter inactive | Check parent context, sampler, dependencies, collector |
| Probability 0.1 but backend near 0% | Exporter/Collector drops, profile override, unsampled parent | Check runtime config and pipeline |
| Probability 0.1 but backend >10% | Counting spans instead of traces, multiple root traces, differing upstream policy, tail sampling | Normalize denominator and inspect samplers at every tier |
| Trace missing child module spans | Different child instrumentation/propagation, inconsistent sampled flag, exporter drop | Check child service, parent span, exporter |
| Error trace does not appear | Head sampling dropped before the error occurred | Consider tail sampling or targeted debug policy |
| Event metrics keep rising while traces are few | Low trace sampling is normal behavior | Separate metrics from tracing |
| Trace ID in logs but missing in backend | Log context created but trace dropped or export failed | Check sampled decision and exporter |
| Collector tail sampler missing spans | `decision_wait` too short, routing not grouping same trace, buffer full | Check trace-aware load balancing and Collector metrics |

## 13. Hands-On Exercises

### Exercise 1 — Calculating Expected Sampling

An application receives 20,000 root traces in one hour. Calculate the expected trace count for `p = 1.0`, `p = 0.25`, `p = 0.1`, and `p = 0.01`.

**Suggested answer:** 20,000; 5,000; 2,000; 200. These are expectations, not exact counts for every hour.

### Exercise 2 — Observing Variance

Set `p = 0.1` and send 100 requests in three separate runs. Record how many traces the backend receives. Explain why the three results can differ even though the configuration stayed unchanged.

### Exercise 3 — Parent-Based Sampling

Simulate gateway, orders, and payments. Have the gateway mark a root trace unsampled and propagate trace context to orders. Set orders probability = 1.0 with the `parent-based-trace-id-ratio` sampler. Predict whether the child will be sampled and explain based on the parent sampled flag.

### Exercise 4 — Head Sampling and Errors

Set head sampling probability = 0.1. Create a failing endpoint that returns 500 100% of the time. Explain why the backend does not show all error traces even though every request failed. Propose how to keep error traces via tail sampling and list the prerequisites.

### Exercise 5 — Distinguishing Metrics from Traces

Publish 1,000 domain events with 10% trace sampling. Check how much `module.events.published` increases and roughly how many root traces the backend receives. Can you infer successful listener count from those two numbers? Explain the role of the Event Publication Registry if you need to determine completion.

### Exercise 6 — Measuring the Pipeline

Create a table recording counts at four points: eligible root traces, traces selected by the sampler, spans successfully sent by the exporter, and traces ingested by the backend. Identify the layer with the largest drop ratio; do not merge these ratios into one number with an unclear denominator.

## 14. Review Questions

1. What range of values does `management.tracing.sampling.probability` accept?
2. What is the documented Spring Boot default value?
3. With 10,000 root traces and p = 0.1, what is the expected trace count?
4. Why does the actual trace count not necessarily equal the expected count?
5. How does `parent-based-trace-id-ratio` decide when a parent is present versus when no parent is present?
6. Why might a service configured with p = 1.0 still fail to sample a trace from an unsampled parent?
7. How does head sampling differ from tail sampling in decision timing?
8. Why can't head sampling guarantee retaining every trace whose error occurs later?
9. What conditions does tail sampling require at the Collector?
10. Why can't the Collector recover spans already dropped by the SDK?
11. Does sampling reduce `module.events.published`?
12. How do sampler ratio, exporter delivery ratio, and backend ingest ratio differ?
13. Why shouldn't you divide total spans by total requests to compute the sampling ratio?
14. When a module entry span is missing, which layers must you check before concluding the module did not run?

## 15. Key Takeaways

**Sampling probability is a target probability/rate for the sampler to select traces, not an exact count guarantee over any single time window.** Spring Boot defaults to sampling 10% of requests per its tracing documentation; `management.tracing.sampling.probability` tunes values from 0.0 to 1.0.

With OpenTelemetry, the default `parent-based-trace-id-ratio` sampler selects root traces by ratio and has child spans obey the parent's decision. **Head sampling** reduces data right at the SDK but cannot act on errors or latency occurring later; **tail sampling** can decide based on outcomes at the Collector, in exchange for buffering, routing, and sufficient resources.

In Spring Modulith, sampling affects exported module entry spans, **does not reduce event publication metrics, and does not change the module graph**. To diagnose accurately, separate sampler decisions, context propagation, exporter delivery, and backend ingest; and rely on metrics/registries for questions that sampled traces cannot answer.

### References

- [Spring Boot 4.2 — Tracing: Sampling, probability and OpenTelemetry samplers](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
- [Spring Boot — Common Application Properties: management.tracing.sampling.probability](https://docs.spring.io/spring-boot/appendix/application-properties/index.html).
- [OpenTelemetry — Sampling concepts: Head sampling and Tail sampling](https://opentelemetry.io/docs/concepts/sampling/).
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor).
- [OpenTelemetry — Trace API and sampling specification](https://opentelemetry.io/docs/specs/otel/trace/sdk/).
- [Spring Modulith — Production-ready Features: Observing Application Modules and event metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html).
