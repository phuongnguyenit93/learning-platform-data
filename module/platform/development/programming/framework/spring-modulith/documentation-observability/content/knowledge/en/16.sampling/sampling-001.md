# What is Trace Sampling

## Learning Objectives

In the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, Spring Modulith helps generate application module boundary documentation and observe interactions between parts of a Spring Boot application. This lesson explains **trace sampling**: how to select a subset of traces to store and analyze, balancing investigation capability, system load, and storage cost.

After this lesson, you will be able to:

1. Explain what trace sampling is, whether the unit selected is a trace or a span, and why sampling is needed.
2. Distinguish **head-based sampling**, **parent-based sampling**, and **tail-based sampling**.
3. Calculate probabilities and expected trace counts, and understand why a 10% rate does not mean keeping exactly 1 out of every 10 requests.
4. Configure sampling in Spring Boot with Micrometer Tracing, including the default probability and supported OpenTelemetry samplers.
5. Explain why parent-based sampling helps maintain trace consistency across multiple services.
6. Understand how to use OpenTelemetry Collector tail sampling to prioritize traces that have errors, are slow, or belong to critical flows.
7. Distinguish the impact of sampling on module spans versus metrics, logs, and the module graph.
8. Design a sampling policy based on environment, traffic, criticality, and budget.
9. Investigate missing traces without mistakenly concluding that the code did not run or the business logic was not executed.

**Context:** Micrometer Observation provides a unified instrumentation point; Micrometer Tracing connects observations to spans; Spring Modulith adds module entry observations for interactions at application module boundaries; exporters send spans to Zipkin, OpenTelemetry Collector, or another backend. Sampling decides **which traces/spans are kept in the tracing pipeline**, and does not replace module verification, event metrics, transactions, or business reconciliation.

> **Version scope:** The Spring Boot examples use properties according to the current Spring Boot 4.2 documentation. Some Boot 3.x lines have differences in dependencies/exporters, though the sampling probability property is typically \`management.tracing.sampling.probability\`. With OpenTelemetry, the specific sampler is additionally configured via \`management.opentelemetry.tracing.sampler\` in supported versions. Always check the reference guide for your project's exact release.

---

## 1. What is Trace Sampling?

**Trace sampling** is the technique of selecting a subset of traces to continue recording, exporting, and storing, rather than keeping every trace generated. The sampling decision can be based on probability, parent span state, trace attributes, errors, latency, or operational policy.

Suppose the \`shop-service\` application receives 100,000 requests in one hour. Each request may create multiple spans:

- HTTP server span;
- module entry span when calling \`inventory\`;
- database span;
- event listener span in \`payments\`;
- HTTP client span to the payment provider.

If each request creates an average of 8 spans, the system can generate around 800,000 spans in that hour. Storing and querying all of them can increase CPU, network usage, storage capacity, and backend costs.

If you select 10% of traces using a probabilistic sampler, the expected number of retained traces is around 10,000 in that hour. The actual number of spans also depends on the average number of spans per trace.

**Sampling does not reduce how many times the business logic executes.** It decides which tracing data is retained for observability. Requests are still processed, events are still published, and transactions still run according to application logic even when the corresponding trace is not sampled.

### 1.1. Why is Sampling Needed?

| Problem | How does sampling help? |
| --- | --- |
| High traffic generates too many spans | Reduces the number of traces exported and stored. |
| Tracing backend has ingest limits | Throttles the volume of data sent to the backend. |
| Most requests behave normally | Keeps a representative sample to observe the baseline. |
| Need to prioritize failed or slow requests | Tail sampling can retain traces based on the outcome of the entire trace. |
| High query and retention costs | Reduces data that must be indexed and stored long-term. |
| Need to inspect a specific flow | Can increase sampling in local/test or use controlled priority policies. |

Sampling comes with its own costs: policy design, collector operations, monitoring dropped data, and the risk of missing rare incidents. Sampling should not be treated as an automatic solution that makes observability cheaper in every scenario.

## 2. Does Sampling Select Traces or Spans?

In distributed tracing, a trace typically consists of multiple spans sharing the same trace ID. If each span were selected independently, the backend might receive a trace missing critical segments—for example, seeing only the payment provider span without the orders span that called it.

Therefore, common strategies attempt to make **trace-level consistent** decisions:

- Decide at the root span and propagate the sampled state down to child spans.
- Or wait for the collector to receive most or all spans before deciding to keep or drop the entire trace.

It is important to distinguish the terminology:

| Term | Meaning |
| --- | --- |
| **Trace** | A group of related spans within a single tracked execution. |
| **Span** | A single unit of work within a trace. |
| **Trace sampling** | A policy to keep or drop a trace or the spans belonging to it. |
| **Span sampling** | A decision made per span; without careful coordination, it can produce incomplete traces. |
| **Sampled flag** | A state in the trace context indicating whether the trace is marked for recording/export according to the propagation mechanism in use. |

In Micrometer Tracing and OpenTelemetry, the sampler is typically invoked when a span is created. A parent-based sampler ensures child spans follow the parent's decision, producing a consistent trace. Tail sampling, on the other hand, operates later at the collector layer after receiving spans from multiple parts of the trace.

## 3. Sampling Probability and Expected Trace Count

A probabilistic sampler typically takes a parameter \(p\) in the range from 0 to 1:

- \(p=0\): select no new traces by ratio sampler;
- \(p=0.1\): approximately 10% selection probability;
- \(p=0.5\): approximately 50% selection probability;
- \(p=1\): select all eligible traces according to the sampler.

If there are \(N\) independent traces and the selection probability for each trace is \(p\), the expected number of retained traces \(S\) is:

\[
E[S] = N \times p
\]

For example, with 20,000 root traces and \(p=0.1\):

\[
E[S] = 20,000 \times 0.1 = 2,000
\]

This is an **expected value**, not a guarantee that exactly 1 out of every 10 traces is kept. Over a small time window, the actual count may be lower or higher.

### 3.1. Traffic Conversion Examples

| Root trace traffic | Sampling probability | Expected trace count |
| ---: | ---: | ---: |
| 100,000 | 1% | 1,000 |
| 100,000 | 5% | 5,000 |
| 100,000 | 10% | 10,000 |
| 100,000 | 25% | 25,000 |
| 100,000 | 100% | 100,000 |

This calculation is for the **number of eligible root traces** within the chosen scope. It does not directly indicate the number of spans, data bytes, or backend cost because traces vary in size.

### 3.2. Sampling is Not Necessarily Uniform Across Request Types

A trace-ID-ratio sampler generally aims to pick a representative probabilistic sample matching the configured ratio. However, if request traffic contains multiple distinct groups, a small sample can still miss a rare group.

For example:

- 99% of requests are catalog views;
- 0.5% of requests are checkouts/payments;
- 0.5% of requests are refunds.

At 1% sampling, the number of payment/refund traces may be very small or absent altogether in a short window. If you need visibility into high-risk flows, consider attribute-based policies or tail sampling, while evaluating costs.

### 3.3. Load Estimation Formula

You can make a rough estimate:

\[
\text{sampled traces/sec}
\approx
\text{root traces/sec} \times p
\]

\[
\text{sampled spans/sec}
\approx
\text{sampled traces/sec} \times
\text{average spans per sampled trace}
\]

If the application receives 500 root traces/sec, \(p=0.1\), and each trace has an average of 12 spans:

\[
500 \times 0.1 \times 12 = 600
\]

Around 600 spans/sec are expected to be retained. This is only an estimate; trace size and sampling may vary by request type.

## 4. What is Head-Based Sampling?

**Head-based sampling** makes an early decision, usually when the root span starts or when a span is created. Because the sampler has not seen the entire trace yet, it can only rely on information available at that moment:

- trace ID or random value;
- parent sampling decision;
- service or operation if known;
- certain available input attributes;
- sampler configuration.

For example, a sampler selects 10% of root traces by trace ID ratio. If a trace is selected, its child spans continue to be recorded under the parent-based policy. If the trace is dropped at the head, subsequent spans are normally not exported for that trace.

~~~mermaid
sequenceDiagram
    participant A as orders
    participant S as Head sampler
    participant B as inventory
    participant C as payments
    participant X as Trace backend

    A->>S: Create root span
    S->>S: Decide sampled / not sampled
    alt Trace selected
        S-->>A: Record and export
        A->>B: Call module API
        B-->>X: Module span
        A->>C: Call payment flow
        C-->>X: Payment span
    else Trace dropped
        S-->>A: Do not record/export trace
        A->>B: Business logic still runs
        B-->>A: No span retained
        A->>C: Business logic still runs
    end
~~~

The diagram illustrates the early decision and that business logic continues when a trace is not sampled. Record-only details or span handling may differ depending on the tracer implementation.

### 4.1. Advantages of Head Sampling

- Early decision, easy to configure.
- Reduces span creation/recording/exporting overhead on the application side.
- Does not require buffering the entire trace in collector memory while waiting for a decision.
- Can operate per service if trace context is propagated consistently.
- Easy to estimate traffic volume by probability.

### 4.2. Limitations of Head Sampling

Because the sampler does not know the final outcome, it cannot guarantee keeping all failed or slow traces. A request that initially looks normal may fail later when calling the payment provider; if it was dropped at the head, the backend will not have a complete trace for investigation.

Head samplers should also not be configured arbitrarily and independently per service. If services make different decisions without respecting the parent, a trace may lose spans or split into multiple fragments.

## 5. What is Parent-Based Sampling?

**Parent-based sampling** lets a child span inherit the sampling decision from its parent span when a valid parent context is present. For root traces, a root sampler decides probabilistically; for child spans, the parent-based sampler preserves consistency.

For example:

1. The \`orders\` service receives a request and the root sampler selects the trace.
2. The trace context with the sampled state is injected into HTTP headers when calling \`inventory\`.
3. The \`inventory\` service extracts the parent context.
4. Inventory's child/server span follows the parent's decision.
5. Subsequent calls continue following the same trace decision.

If the root is sampled, downstream services can continue the same trace. If the root is not sampled, child spans usually do not unilaterally create a separate full trace for the same request.

### 5.1. Why is Parent-Based Important?

| Inconsistent | Parent-based |
| --- | --- |
| Each service may keep/drop spans independently. | Child spans follow the parent's decision. |
| Traces may miss middle segments. | Easier to preserve cross-service trace structure. |
| Effective sample rate may differ unintentionally. | Root sampler controls the rate; downstream preserves the decision. |
| Hard to interpret fragmented traces. | Easier to trace end-to-end when propagation works properly. |

Parent-based sampling does not automatically fix all propagation bugs. If a client fails to inject context or a server fails to extract it, the target service may treat the request as a new root and make an independent decision.

### 5.2. Parent-Based is Not Tail Sampling

A parent-based sampler decides based on the parent's state **before the full trace finishes**. Tail sampling waits for trace data to arrive at the collector before evaluating spans—for example, checking whether there is an error or whether latency exceeds a threshold.

## 6. What is Tail-Based Sampling?

**Tail-based sampling** makes a decision after the collector receives all or most spans of a trace. At that point, the system can evaluate the final outcome:

- whether the trace contains a span reporting an error;
- whether the total trace duration exceeds a threshold;
- whether a critical operation or service is involved;
- whether it belongs to a prioritized user group or flow per policy;
- whether it matches the baseline sampling rate for normal traces.

Example policy:

- keep 100% of traces with errors;
- keep 100% of traces slower than 1 second;
- keep 5% of fast, successful traces for a baseline sample.

~~~mermaid
flowchart TD
    A["Services emit spans"] --> B["OpenTelemetry Collector"]
    B --> C["Group spans by trace ID"]
    C --> D["Wait for decision window"]
    D --> E{"Does trace have error?"}
    E -->|"Yes"| K["Keep trace"]
    E -->|"No"| F{"Latency over threshold?"}
    F -->|"Yes"| K
    F -->|"No"| G{"In 5% baseline sample?"}
    G -->|"Yes"| K
    G -->|"No"| H["Drop trace"]
    K --> I["Exporter"]
    I --> J["Tracing backend"]
~~~

Tail sampling can prioritize traces with higher investigative value than head sampling because the decision is made with more complete information.

### 6.1. Advantages of Tail Sampling

- Can retain every trace with errors according to policy.
- Can prioritize traces exceeding a latency threshold.
- Can inspect attributes that appear on spans late in the workflow.
- Can combine policies: errors, slow traces, and a baseline percentage of normal traffic.
- Suitable when reducing stored data while retaining anomalous traces.

### 6.2. Costs and Limitations of Tail Sampling

- The collector must hold state and memory for traces awaiting a decision.
- A decision window must be configured; late-arriving spans may be split or miss the decision.
- Increases operational complexity and requires monitoring memory, throughput, queues, and dropped spans.
- With multiple collectors, spans belonging to the same trace must be routed to the same tail-sampling worker.
- Tail sampling cannot recover spans that an SDK or an upstream layer already dropped before sending to the collector.

**Critical prerequisite:** If you want a tail sampler to keep every trace with an error, the SDK must send all candidate spans to the collector. If the application-side head sampler already dropped 90% of traces, the tail sampler can only evaluate the remaining 10%; it cannot detect errors in the 90% that were dropped.

## 7. Comparing Head, Parent-Based, and Tail Sampling

| Criterion | Head-based | Parent-based | Tail-based |
| --- | --- | --- | --- |
| Decision timing | When the span/root starts. | When creating a child span, based on parent; root uses a root sampler. | After the collector receives all or most of the trace. |
| Data used for decision | Information available at the start of the trace. | Parent sampling state and root policy. | Outcomes/attributes from multiple spans. |
| Keeps all errors | Not guaranteed. | Not guaranteed if root was already dropped. | Possible per policy if collector receives complete traces. |
| Application-side cost | Usually lower because traces can be dropped early. | Low, and helps trace consistency. | Usually must send more data to the collector before dropping. |
| Collector cost | Relatively lower. | Relatively lower. | Higher due to buffering, state, and decision window. |
| Best suited for | High traffic needing simple load reduction. | Distributed tracing requiring cross-service consistency. | Prioritizing errors/slow traces based on full-trace outcome. |
| Main risk | Missing rare errors or slow traces if not selected. | Inheriting the wrong decision when propagation breaks. | Missing late spans, running out of memory, or misrouting traces. |

Parent-based is usually **a way of organizing head-sampling decisions across multiple services**, not a mutually exclusive alternative to head sampling. A common setup uses a trace ID ratio sampler for root traces and a parent-based sampler for child spans.

## 8. Configuring Sampling in Spring Boot

Spring Boot integrates Micrometer Tracing and provides the property:

\`management.tracing.sampling.probability\`

Values range from \`0.0\` to \`1.0\`. Current Spring Boot documentation notes a default sampling rate of around **10% of requests** to avoid overwhelming the trace backend.

### 8.1. Default / Production Baseline Configuration

~~~yaml
spring:
  application:
    name: shop-service

management:
  tracing:
    sampling:
      probability: 0.1
~~~

With a probability of 0.1, root traces are selected at an expected 10% rate when a ratio sampler is used. This configuration does not mean the backend will always receive exactly 10 traces per 100 requests in every small window.

### 8.2. 100% Sampling in Local or Test

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

Setting 1.0 is useful during development and testing of a specific scenario because it makes all instrumented spans clearly visible. Do not default to 100% in high-traffic production without evaluating resources and costs.

### 8.3. Disabling Sampling

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.0
~~~

A value of 0.0 drops new traces under the probabilistic sampler. This is not a general switch to turn off metrics or logs; tracing sampling and other telemetry pipelines have separate configurations.

### 8.4. Profile-Based Configuration

Local example:

~~~yaml
# application-local.yml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

Production example:

~~~yaml
# application-prod.yml
management:
  tracing:
    sampling:
      probability: 0.05
~~~

These rates are examples only. Production rates should be based on spans/trace, traffic volume, retention, budget, and risk level. Always verify that the right profile is active and check the effective property after deployment.

## 9. OpenTelemetry Samplers in Spring Boot

When using OpenTelemetry with supported Spring Boot versions, you can select the sampler via:

\`management.opentelemetry.tracing.sampler\`

Options described in current Spring Boot documentation include:

| Sampler | Meaning |
| --- | --- |
| \`always-on\` | Sample every trace. |
| \`always-off\` | Sample no traces. |
| \`trace-id-ratio\` | Sample according to \`management.tracing.sampling.probability\`. |
| \`parent-based-always-on\` | If a parent exists, follow the parent's decision; if no parent, always sample the root. |
| \`parent-based-always-off\` | If a parent exists, follow the parent's decision; if no parent, drop the root. |
| \`parent-based-trace-id-ratio\` | If a parent exists, follow the parent's decision; if no parent, sample the root by the configured probability. |

In Spring Boot 4.2 documentation, \`parent-based-trace-id-ratio\` is described as the default sampler for OpenTelemetry.

Explicit configuration example:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
~~~

Here root traces are selected with 10% probability, while child spans follow the parent state. This sampler property applies to the **OpenTelemetry integration** in supported versions. Do not blindly apply the OpenTelemetry sampler table to Brave or another tracer implementation.

### 9.1. When to Choose always-on?

\`always-on\` is appropriate when:

- local/test requires full traces for a scenario;
- the SDK must send all candidate spans to a collector for tail sampling decisions;
- traffic is low and the backend has sufficient capacity to ingest the data.

If using \`always-on\` for tail sampling, you must control traffic and protect the collector; otherwise, all data is sent through the pipeline before the collector decides what to keep or drop.

## 10. Tail Sampling with OpenTelemetry Collector

The Spring Boot SDK sampler and the Collector tail sampler operate at two different layers:

- **SDK sampler:** decides when a span is created inside the application.
- **Collector tail sampler:** decides after receiving spans via OTLP or the corresponding receiver.

An illustrative processor configuration:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048

  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 500
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000

      - name: baseline-success
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

  batch:
    timeout: 5s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
~~~

This is **an illustrative configuration snippet** for OpenTelemetry Collector; the \`otlp\` receiver/exporter must be declared in their respective sections in a complete Collector config file. The \`tail_sampling\` processor must be included in the Collector distribution in use (typically from the contrib distribution or a custom build containing this processor).

Under this example policy, a trace is kept if it satisfies any of the policies: has status ERROR, exceeds 1 second, or is randomly selected in the 5% baseline. Verify exact processor syntax and semantics for your Collector version before deploying.

### 10.1. Parameter Meanings

| Property | Meaning |
| --- | --- |
| \`decision_wait\` | How long the collector waits for spans before making a decision. |
| \`num_traces\` | Number of traces the collector expects to keep in memory state. |
| \`expected_new_traces_per_sec\` | Estimated rate of new traces so the processor can size internal data structures. |
| \`policies\` | Conditions that determine whether to retain a trace. |
| \`status_code\` | Selects traces by span status, such as ERROR. |
| \`latency\` | Selects traces by duration. |
| \`probabilistic\` | Keeps a percentage of traces as a baseline. |

The values in the example are not production sizing recommendations. You must calculate actual traces/sec, spans/trace, attribute sizes, decision windows, and memory usage.

### 10.2. Why Does Tail Sampling Require Trace-ID Routing?

Suppose trace T has spans across orders, inventory, and payments services. If collector A receives the orders span, collector B receives the inventory span, and collector C receives the payments span, no single collector sees the entire trace to decide accurately.

In deployments with multiple tail-sampling collectors, you need a routing mechanism so that **spans with the same trace ID reach the same tail-sampling worker**. OpenTelemetry Collector can use a load-balancing / trace-ID routing layer in front of the tail-sampling tier. You must monitor load distribution and handle worker disconnects.

### 10.3. Tail Sampling is Not a Magic Data Recovery Tool

If the SDK already dropped a trace before export, the collector never receives those spans. A tail sampler cannot retain an error trace it has never seen.

To retain every error trace via a collector policy, you must ensure all candidate spans are sent to the collector. You can use an appropriate SDK sampler (such as always-on or matching record/export settings) and let the collector decide. In exchange, the network path to the collector must handle higher load.

## 11. Combining Head Sampling and Tail Sampling

A pipeline can use both layers:

1. The SDK reduces initial data volume using a head-sampling policy.
2. The collector receives the remainder and applies tail sampling to retain notable traces within that subset.

This combination can save more resources, but you must understand the limitation: **tail sampling can only evaluate traces that actually reach the collector**. If the head sampler drops 90% of traces, the tail sampler cannot guarantee retaining errors occurring in that dropped 90%.

If the requirement is to retain all traces with errors, the implementation must deliver all candidate spans to the tail sampler, or use another strategy that ensures required traces are not dropped earlier.

### 11.1. When Does Hybrid Make Sense?

- The system has high traffic and lacks capacity to send all spans to the tail-sampling tier.
- It is acceptable that some rare errors do not appear in the subset passing head sampling.
- An extra load-control layer is needed in front of the collector.
- The policy's coverage limits are documented clearly, without falsely claiming "100% of error traces are kept".

### 11.2. When is Hybrid Inappropriate?

If compliance or investigative requirements mandate storing every error in a specific flow, placing a probabilistic head sampler before a tail sampler can violate that goal. You must design the pipeline to preserve mandatory traces and apply appropriate access controls and retention.

## 12. How Does Sampling Affect Spring Modulith?

Spring Modulith can create module entry observations/spans for calls crossing application module APIs. These spans enter the tracing pipeline and are subject to the tracer/SDK sampling policy.

Example sampled trace:

~~~text
HTTP POST /orders
└── orders.place
    ├── inventory.reserve
    │   module.identifier=inventory
    │   module.invocation-type=bean
    └── payments.onOrderPlaced
        module.identifier=payments
        module.invocation-type=event listener
~~~

If a trace is dropped by the head sampler, the module spans belonging to that trace may not appear in the backend. That **does not prove** the inventory call or payments listener did not run.

### 12.1. Distinguishing Module Spans from the Module Graph

| Module graph / Actuator | Module spans |
| --- | --- |
| Describes discovered module structure and dependencies. | Records instrumented runtime interactions. |
| Independent of whether a request is sampled. | Affected by tracing sampling and export. |
| Can list modules that were never called during a period. | Only appear when the entry point executes, is instrumented, and is retained. |
| Supports static architecture review. | Supports investigating a specific execution. |

If the module graph shows 8 modules but a dashboard only shows spans from 5 modules, the remaining modules might not have been called, might not be instrumented, or their traces might not have been sampled/exported. Always compare across the same time range, service, and revision.

### 12.2. Event Metrics are Not Automatically Reduced by Trace Sampling

Event publication metrics and tracing spans are two distinct signals. Tracing sampling decides which spans are kept; it does not automatically apply the same ratio to Micrometer counters/histograms. If you want to reduce metrics, you need a separate metrics policy.

For example:

- The \`module.events.published\` counter may still count publications via metrics instrumentation.
- The module entry span for a given call may be missing because its trace was sampled out.
- Therefore, do not use sampled span counts as a substitute for exact event publication counts or request counts.

## 13. Sampling and Data Representativeness

A 10% sample does not necessarily represent all traffic groups well if:

- traffic varies across tenants/services/regions;
- errors are rare and concentrated on a single endpoint;
- long requests have more spans than short requests;
- traffic spikes during a specific period;
- the sampling policy depends on attributes or parent state.

### 13.1. Do Not Compare Raw Trace Counts Across Different Sampling Rates

Suppose last week sampled at 10% and this week sampled at 50%. If the backend shows 5,000 and 20,000 traces, you cannot conclude traffic simply quadrupled; the sampling rate changed.

When comparing, record:

- sampling probability over time;
- application and sampler versions;
- request counts from unsampled metrics;
- tail-sampling policies and per-policy retention rates;
- average spans per trace.

### 13.2. Estimating Traffic from Samples

With a uniform sampling probability \(p\), a rough estimate of original traces is:

\[
\widehat{N} \approx \frac{S}{p}
\]

Where \(S\) is the number of sampled traces. For example, with 1,000 sampled traces at \(p=0.1\), the estimate is roughly 10,000 original traces.

This is a statistical estimate, not a replacement for request counter metrics. Do not apply the formula mechanically when using error/latency tail sampling, multi-tier policies, or differing probabilities across trace groups; the sample will be biased.

### 13.3. Tail Sampling Creates a Purposive Sample, Not a Random Sample

If you keep 100% of error traces and 5% of successful traces, the dataset intentionally contains a higher proportion of errors than reality. This is useful for investigation, but you cannot use the error ratio inside the retained trace dataset to infer the overall system error rate without accounting for the sampling policy.

## 14. Choosing a Sampling Policy by Environment

| Environment | Commonly suitable policy | Goal |
| --- | --- | --- |
| **Local development** | 100% while debugging | See all spans of a scenario. |
| **CI/integration test** | 100% or test exporter/handler configuration | Verify instrumentation and propagation. |
| **Staging** | High rate or bounded tail sampling | Catch issues before production. |
| **Low-traffic production** | Can retain a higher rate | Sufficient data to store and query. |
| **High-traffic production** | Parent-based ratio sampling or collector tail sampling | Control load, prioritize useful traces. |
| **Critical flows like payment** | Priority policy by error/latency or service/operation | Increase coverage for high-risk paths. |

These are suggestions, not a mandatory configuration table. Critical flows may need custom policies, but you must account for load and ensure consistent sampling decisions across services.

### 14.1. A Reference Policy Example

Suppose a system handles 2,000 requests/second:

- Local: 100% for development.
- Staging: 50% for broad visibility.
- Production: 5% head sampling as baseline, or tail sampling keeping errors/slow traces plus 5% of normal traffic.
- Payment: consider higher priority based on investigation requirements and budget.

Do not treat these rates as Spring Boot defaults. They are merely examples for discussion with the operations team.

## 15. Sampling, Metrics, and Logs: Three Separate Policies

| Signal | How does sampling affect it? | Should be used for |
| --- | --- | --- |
| **Traces** | Selects traces/spans to record and export. | Investigating execution paths, latency, errors, and component relationships. |
| **Metrics** | Usually has a separate pipeline and aggregation mechanism; tracing sampler does not automatically reduce counters. | Aggregated statistics for requests, events, error rates, and latency. |
| **Logs** | Usually governed by log levels, filters, and appenders; trace sampling does not automatically delete logs. | Event content and error details. |

If you only use trace sampling to cut costs while logs still write huge payloads or metrics generate high cardinality, total observability costs can remain high.

Do not put order IDs or trace IDs into metric tags to compensate for sampled-out traces. Use structured logs or trace attributes according to an appropriate data policy.

## 16. Common Pitfalls

### 16.1. Thinking 10% Means Every Request Group Gets Exactly 10%

The ratio is a probability/expectation over eligible traces. For rare groups, a short window may have zero traces selected. If per-group coverage is required, design and verify an appropriate policy.

### 16.2. Configuring Independent Rates Per Service

If a child service samples independently instead of following the parent, traces may be missing spans. Use a parent-based strategy and compatible propagation to maintain consistent decisions.

### 16.3. Expecting Tail Sampling to Keep All Errors When the SDK Drops Most Traces

The collector cannot evaluate traces that were never sent to it. To decide based on errors at the end of a trace, either send full candidate spans to the tail-sampling tier or accept the limitations of a hybrid strategy.

### 16.4. Increasing Sampling to Fix an Exporter

If the collector endpoint is wrong or Zipkin is not running, setting sampling to 1.0 only increases the amount of data the app tries to send. Check the endpoint, network, exporter logs, and backend first.

### 16.5. Using Trace Counts to Report Request Counts

Sampling and spans-per-trace differences mean trace counts do not equal request counts. Use unsampled request metrics for accurate traffic reporting.

### 16.6. Assuming a Missing Trace Means the Module Did Not Run

Module spans may be sampled out, uninstrumented, or lost in the exporter. Cross-check the module graph, logs, metrics, and business data before drawing conclusions.

### 16.7. Insufficient Memory or Decision Window for Tail Sampling

If the collector receives more traces than sized for, it may run out of memory or fall behind. If the decision window is too short, late-arriving spans may be excluded from an already-decided trace. Monitor the processor and test under realistic traffic.

### 16.8. Treating Sampling as a Security Mechanism

Sampling is not redaction. Selected traces can still contain sensitive data. Filter or mask data at the source or an appropriate processor before sending/storing; restrict access and retention.

## 17. Verifying Sampling in Spring Boot

A test procedure you can run locally:

1. Enable a tracing exporter to a test backend.
2. Set \`management.tracing.sampling.probability=1.0\`.
3. Send a recognizable batch of requests during the test window.
4. Open the trace backend and verify that instrumented spans appear.
5. Lower sampling probability to 0.1 and run a larger batch of requests.
6. Count retained root traces over a sufficiently wide window; results should be close to expected without needing an exact match.
7. Verify child spans follow the parent decision and traces are not split due to propagation issues.
8. Check that Spring Modulith module spans appear in retained traces.
9. Compare event metrics/request metrics before and after changing sampling; counters independent of tracing sampling must not drop at the same ratio.
10. If using tail sampling, send full candidate spans to the Collector, test error/slow/baseline policies, and verify trace ID routing.

### 17.1. Testing Non-Sampled and Sampled Cases

| Case | Expectation |
| --- | --- |
| Probability = 0 | No new traces retained by the ratio sampler; requests still process. |
| Probability = 1 | All eligible traces selected; still depends on instrumentation and exporter. |
| Probability = 0.1 | Trace count near 10% over a large enough set; statistical variance applies. |
| Parent sampled | Child spans follow parent decision when using a parent-based sampler and working propagation. |
| Parent not sampled | Child does not unilaterally start a new sampled trace for the same distributed operation under a parent-based policy. |
| Tail policy ERROR | Trace with an ERROR-status span is retained if collector receives enough spans and policy is enabled. |
| Tail policy latency | Trace exceeding threshold is retained if collector receives enough of the trace to evaluate. |

### 17.2. Verifying Effective Configuration

In Spring Boot, check:

- effective properties for the active profile;
- actual tracer implementation on the classpath;
- sampler type (especially when using OpenTelemetry);
- trace context headers being injected/extracted;
- whether the exporter is sending spans;
- whether the collector tail sampler receives complete spans;
- whether the backend stores and displays the data.

Do not rely solely on YAML files; environment variables, command-line args, or a config server can override properties.

## 18. Real-World Scenario: Rare Payment Errors Missed

**Context:** \`shop-service\` receives 20,000 requests per minute. Most orders succeed; about 0.1% of requests time out when calling the payment provider.

With 1% head sampling, the expected number of error traces is only:

\[
20,000 \times 0.001 \times 0.01 = 0.2
\]

That means on average only 0.2 error traces are selected per minute. Many consecutive minutes may pass with zero error traces, even though errors are actively occurring.

### 18.1. How to Adjust

- Raising the head sampling rate increases the chance of seeing errors, but also increases normal trace data.
- Tail sampling can retain 100% of error traces and 5% of normal traces.
- The collector must receive full candidate spans to evaluate errors.
- The payment flow needs proper instrumentation with status/error recorded accurately on the relevant span.
- Dedicated metrics for payment timeout/error rates still must be maintained to accurately count error trends.

### 18.2. Decision Flowchart

~~~mermaid
flowchart TD
    A["Rare payment errors"] --> B{"Using head sampling only?"}
    B -->|"Yes"| C["May miss error traces due to early decision"]
    B -->|"No"| D{"Does collector receive full candidate spans?"}
    D -->|"No"| E["Tail sampling cannot recover dropped traces"]
    D -->|"Yes"| F["Tail policy retains ERROR traces"]
    C --> G["Evaluate raising ratio or using tail sampling"]
    E --> G
    F --> H["Also retain baseline successful traces"]
    G --> H
    H --> I["Monitor error metrics and pipeline costs"]
~~~

**Takeaway:** Sampling should be designed around occurrence probability and the investigative value of errors. Trace sampling does not replace error metrics; the two signals complement each other.

## 19. Sampling Design Checklist

- [ ] Identified root traces/second and average spans per trace.
- [ ] Defined the goal: load reduction, baseline, error investigation, or retaining slow traces?
- [ ] Distinguished head, parent-based, and tail sampling.
- [ ] Parent/child sampling configured consistently across services.
- [ ] Selected probability per environment.
- [ ] Avoided 100% sampling in production without evaluating cost/load.
- [ ] If using tail sampling, SDK sends sufficient candidate spans to Collector.
- [ ] Collector has sufficient memory, decision window, and throughput.
- [ ] Spans with the same trace ID are routed to the same tail-sampling worker when running multiple collectors.
- [ ] Error/latency/baseline policies are meaningful and tested.
- [ ] Monitored dropped traces/spans count and reasons.
- [ ] Request/event metrics are still used for accurate aggregate statistics.
- [ ] Dashboards clearly note the sampling ratio and active policy.
- [ ] Trace counts are not used as request counts.
- [ ] Sampling is not treated as a data redaction measure.
- [ ] Module spans and context propagation verified in real traces.
- [ ] Have an investigation plan when traces are absent or fragmented.

## 20. Self-Study Exercises

1. **Concept:** What is trace sampling? Does it stop unsampled requests from being processed?
2. **Calculation:** A service receives 80,000 root traces in 10 minutes with a sampling probability of 5%. Calculate the expected number of retained traces.
3. **Head sampling:** Why can't a head sampler guarantee keeping every trace that fails at the end of a workflow?
4. **Parent-based:** Service A samples a trace and then calls Service B. Why should Service B follow the parent sampling decision?
5. **Tail sampling:** The collector has a policy to keep ERROR-status traces. Why can't the SDK drop traces before export?
6. **Sizing:** A trace averages 15 spans, the system receives 400 root traces/second, and sampling is 10%. Estimate retained spans/second.
7. **Spring Boot:** Which property adjusts the sampling probability? For OpenTelemetry, which property chooses the sampler type?
8. **Spring Modulith:** Why might module spans be absent in Zipkin even though the module method executed?
9. **Metrics:** Tracing sampling is lowered to 5%, yet the event publication counter continues increasing as before. Is this a contradiction?
10. **Hybrid:** A system head-samples 10% and then tail-samples to keep all errors. Can you claim 100% of errors are kept? Explain.
11. **Collector:** Why must spans with the same trace ID reach the same tail-sampling worker?
12. **Statistics:** A backend has 1,000 traces after 10% sampling. Can you conclude there were exactly 10,000 requests? State the assumptions and limitations.
13. **Security:** Why does sampling not replace stripping tokens or PII from span attributes?
14. **Design:** Propose a sampling policy for local, staging, and production in an order-processing system with a critical payment flow.

## 21. Summary

**Trace sampling is a mechanism for selecting which traces to retain in order to control tracing data volume and focus on information with investigative value.**

Three key concepts to distinguish:

- **Head-based sampling:** decides early when the trace/span starts; efficient and simple, but does not know the final outcome.
- **Parent-based sampling:** child spans follow the parent's sampling decision, preserving distributed trace consistency.
- **Tail-based sampling:** the collector decides after receiving spans, enabling prioritization of failed or slow traces, but requiring buffering, memory, a decision window, and proper routing.

In Spring Boot, \`management.tracing.sampling.probability\` adjusts the probability; current documentation defaults to around 10%. When using OpenTelemetry, you can choose samplers such as \`parent-based-trace-id-ratio\`, \`always-on\`, or \`always-off\` depending on requirements and version.

In Spring Modulith, sampling affects **already-created module spans**, but does not alter the module graph structure and does not automatically reduce event metrics. A missing trace does not prove a module did not run; a retained trace does not prove a transaction committed or an event was processed exactly once. Combine sampling with metrics, logs, module verification, context propagation, idempotency, and reconciliation for a reliable operational picture.

### Official References

1. [Spring Boot — Tracing: sampling probability and OpenTelemetry samplers](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
2. [Spring Boot — Common Application Properties: management.tracing.sampling.probability](https://docs.spring.io/spring-boot/appendix/application-properties/).
3. [OpenTelemetry — Sampling concepts: head sampling and tail sampling](https://opentelemetry.io/docs/concepts/sampling/).
4. [OpenTelemetry — Tail Sampling with the Collector: policies, decision window, and processor](https://opentelemetry.io/blog/2022/tail-sampling/).
5. [OpenTelemetry Collector — Processors and pipeline configuration](https://opentelemetry.io/docs/collector/configuration/).
6. [Micrometer Tracing — Reference Documentation](https://docs.micrometer.io/tracing/reference/).
7. [Spring Modulith — Production-ready Features: Observing Application Modules](https://docs.spring.io/spring-modulith/reference/production-ready.html).
