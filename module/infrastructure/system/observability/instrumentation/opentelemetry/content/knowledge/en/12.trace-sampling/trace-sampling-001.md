# Head Sampling and Tail Sampling

A distributed system can generate millions of spans per day. Storing all traces helps with detailed investigation, but increases bandwidth, memory, storage capacity, and query cost. Sampling selects which traces are retained for observation. Two common approaches are **head sampling**, which decides when a span starts in the SDK, and **tail sampling**, which decides after the Collector has received the spans of a trace.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, sampling needs to be designed consistently across Java/Spring Boot applications and the OpenTelemetry Collector. This lesson explains when and what data each strategy can use, how to configure parent-based and ratio samplers, how to use tail sampling policies, trace routing requirements, memory limits, and how to combine both tiers.

## 1. What Problem Does Sampling Solve?

A trace can consist of many spans across multiple services. When storing every trace, cost grows with traffic, the number of services, and the level of instrumentation detail. Sampling reduces the volume of traces that need to be exported or stored while retaining enough data to answer operational questions.

A good sampling policy needs to balance:

- **Investigatability:** retaining traces with errors, high latency, or involvement in critical flows.
- **Representativeness:** retaining a sufficiently diverse sample to analyze general behavior.
- **Consistency:** services within the same trace must follow compatible decisions.
- **Resources:** limiting CPU, memory, bandwidth, and backend costs.
- **Decision latency:** not holding data in memory longer than necessary.

Sampling applies to traces. It does not automatically sample metrics or logs. Metrics are typically aggregated as time series; logs have their own pipelines and collection policies. Logs may carry a trace ID to correlate with a trace, but dropping a trace does not mean the corresponding logs are automatically dropped.

## 2. Head Sampling: Deciding When a Span Starts

Head sampling takes place in the SDK within the application process at the time a span is created. The sampler receives information available at the start, such as trace ID, span kind, span name, initial attributes, links, and parent context. Based on that information, the sampler decides whether the span is recorded and exported.

Because the decision occurs before the operation completes, a head sampler usually does not yet know:

- Whether the span will end with an error.
- How long the request will take.
- Whether retries or fallbacks will occur later.
- What the final outcome of the entire trace will be.

Therefore, head sampling cannot accurately select slow or erroneous traces based on their final outcome. Its advantage is early data reduction: spans that are not selected can avoid most recording, queueing, and export overhead in the application.

```mermaid
flowchart TD
    A[Request enters application] --> B[SpanBuilder.startSpan]
    B --> C[SDK head sampler]
    C -->|Keep| D[Record spans]
    C -->|Drop| E[Non-recording span]
    D --> F[SpanProcessor and exporter]
    F --> G[OpenTelemetry Collector]
    E --> H[No span data to export]
```

### 2.1. Always-on, Always-off, and Ratio

Commonly used samplers in OpenTelemetry Java:

| Sampler | Behavior | Use Case |
|---|---|---|
| `alwaysOn` | Keeps every created span | Development, testing, or sending full traces to a tail sampler |
| `alwaysOff` | Does not record spans | Intentionally disabling tracing |
| `traceIdRatioBased(p)` | Selects traces at a ratio based on trace ID | Reducing trace volume by a defined ratio |
| `parentBased(rootSampler)` | Honors parent decision; uses specified sampler for root traces | Maintaining consistent sampling decisions across multiple services |

With ratio `p=0.10`, the goal is to keep approximately 10% of root traces. The actual ratio over a short window may fluctuate, especially at low traffic. A trace ID–based ratio sampler makes the decision deterministic for a given trace ID; a parent-based sampler ensures child spans follow the sampling flag from the parent.

### 2.2. Parent-Based Sampling

In a multi-service system, each service should not independently make random choices for individual child spans. If service A keeps a trace while service B drops its span, the trace will have missing segments and become difficult to investigate.

`ParentBased` handles decisions based on the parent state:

- If there is a sampled local or remote parent, the child span continues to be sampled.
- If the parent was dropped, the child span typically honors that decision.
- If there is no parent (root span), the root sampler is used to decide.

W3C Trace Context carries trace flags in `traceparent`; the sampled flag indicates the sampling decision propagated across service boundaries. HTTP or messaging instrumentation injects/extracts context so downstream services can honor the upstream decision.

Configuration example in Java:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(Sampler.parentBased(
        Sampler.traceIdRatioBased(0.10)
    ))
    .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
    .build();
```

Or configure via environment variables when using SDK autoconfigure, the Java agent, or a compatible starter:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Property names and binding support depend on the SDK/distribution version; verify the exact initialization mechanism that owns the SDK. When an agent or starter already owns the SDK, do not create an additional `SdkTracerProvider` just to change the sampler.

### 2.3. Pros and Cons of Head Sampling

**Pros:**

- Decides early, reducing the volume of spans recorded and sent from the application.
- Easy to deploy and requires minimal centralized state in the Collector.
- Can maintain cross-service consistency via parent-based sampling.
- Reduces network and memory overhead at the start of the pipeline.

**Limitations:**

- Does not know the final outcome of the request, so it cannot guarantee keeping every error or slow trace.
- A trace dropped by head sampling cannot be recovered by a tail sampler.
- A fixed ratio can miss rare but important cases.
- If services do not propagate context or have incompatible samplers, traces can end up missing spans.

## 3. Tail Sampling: Deciding After the Collector Receives the Trace

Tail sampling takes place after spans have been exported from applications to the OpenTelemetry Collector. The Collector buffers spans by trace ID in memory for a period of time, waits for additional spans to arrive, and then evaluates policies. Because it has information about final duration, status, and attributes, the tail sampler can select traces based on actual outcomes.

For example, it can keep:

- All traces containing a span with status `ERROR`.
- Traces whose overall duration exceeds a threshold.
- Traces related to a critical route or operation type.
- A percentage of normal traces to maintain representative data.

```mermaid
flowchart TD
    A[Services export spans] --> B[Collector receives spans]
    B --> C[Group spans by trace ID]
    C --> D[Buffer until decision window]
    D --> E[Evaluate tail policies]
    E -->|Keep| F[Export complete retained trace]
    E -->|Drop| G[Discard buffered trace]
```

Tail sampling can retain erroneous or slow traces that ratio-based head sampling cannot foresee. In return, the Collector needs memory to hold traces awaiting a decision and must receive all spans of the same trace on the same tail-sampling instance.

### 3.1. Common Policy Types

| Policy | Criteria | Example |
|---|---|---|
| `status_code` | Status of spans in the trace | Keep traces with an `ERROR` span |
| `latency` | Trace duration | Keep traces slower than 1,200 ms |
| `string_attribute` | Value of a string attribute | Keep traces with `http.route=/checkout` |
| `numeric_attribute` | Numeric attribute value | Keep traces with priority above a threshold |
| `probabilistic` | Controlled random selection ratio | Keep 5% of normal traces |
| `rate_limiting` | Rate limit on retained traces | Limit the number of traces per second |

Specific policies and configuration field names depend on the Collector version and distribution. With multiple independent policies in a basic configuration, a trace is typically kept if it satisfies at least one policy (OR logic). When complex combined conditions are needed, look into composite/AND policies supported by your Collector version.

### 3.2. Example `tail_sampling` Processor Configuration

The following example illustrates a traces pipeline in the Collector. The configuration keeps traces with errors, traces slower than 1,200 ms, and an additional 5% sample of remaining traces:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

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
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1200
      - name: sample-normal-traffic
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true # Illustrative only in a trusted test network

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
```

This is an illustrative configuration; verify it against the schema of the Collector version being deployed. `decision_wait`, `num_traces`, and `expected_new_traces_per_sec` must be chosen based on traffic, delay between spans, and available memory. `memory_limiter` should be placed early in the pipeline, and `batch` is typically placed after processors that need to inspect the full trace. Do not enable `insecure` when sending over untrusted networks; production requires proper TLS and authentication.

In this example, the error, slow, and probabilistic policies are evaluated as independent keep conditions. Therefore, a normal trace may be kept by the probabilistic policy; erroneous or slow traces are kept even if they do not fall into the 5% sample.

### 3.3. Decision Window and Late-Arriving Traces

`decision_wait` is the amount of time the Collector waits for spans of a trace before making a decision. If it is too short, some late-arriving spans may not be evaluated with the trace; if it is too long, the Collector must hold more traces in memory and export latency increases.

There is no single value suitable for every system. You need to measure:

- Time from the first span to the last span in a trace.
- Network and message broker transmission delays.
- Level of asynchrony, retries, and request fan-out.
- Rate of incomplete traces when the Collector makes a decision.

For long-running asynchronous tasks, a trace may have spans arriving further apart than a typical HTTP request. Choose the decision window by workload type or separate pipelines if different policies are required.

## 4. Mandatory Requirement: Spans of the Same Trace Must Reach the Same Tail Sampler

The tail sampler needs to group spans by trace ID to evaluate the trace as a unit. If a load balancer distributes spans of the same trace across different Collector instances, each instance sees only part of the trace. In that case, latency or status policies may evaluate inaccurately or miss information.

When scaling tail sampling horizontally, you need trace-aware routing by trace ID so that every span of a trace goes to the same tail-sampling Collector instance during the decision window. You can use an agent/forwarder Collector near the application and a load-balancing exporter or equivalent routing mechanism at the gateway layer.

```mermaid
flowchart LR
    A[Applications] --> B[Agent / Gateway Collectors]
    B --> C{Route by trace ID}
    C --> D[Tail sampler 1]
    C --> E[Tail sampler 2]
    C --> F[Tail sampler N]
    D --> G[Backend]
    E --> G
    F --> G
```

Do not place tail sampling behind a standard round-robin load balancer if it can split spans of the same trace across different instances. Check the routing key and behavior when a Collector instance restarts or scales in/out; topology changes can affect traces currently buffered.

## 5. Resources and Operational Limits of Tail Sampling

Tail sampling trades backend trace storage cost for temporary trace retention cost at the Collector. Memory depends on concurrent traces, spans per trace, attribute/event sizes, and the decision window.

Parameters to monitor:

- `num_traces`: capacity for the number of traces currently being processed/awaiting a decision.
- `expected_new_traces_per_sec`: estimated rate of new traces for sizing internal data structures.
- `decision_wait`: waiting time before making a decision.
- Process memory limits and `memory_limiter` configuration.
- Rate of traces dropped due to overload, timeout, or full buffers.
- Latency from when a span ends until the trace is exported.

If traces arrive faster than they can be processed, the Collector can hit memory limits or drop data. Increasing `num_traces` does not always solve the issue; you may need to recalculate the memory budget, reduce attribute sizes, shorten the decision window where appropriate, or add more tail sampler instances with proper routing.

Tail sampling also cannot recover spans that were never sent to the Collector. Lost spans due to full exporter queues, network failures, SDK head sampling, or upstream Collector drops all result in incomplete traces before policies are evaluated.

## 6. Combining Head Sampling and Tail Sampling

The two tiers can be combined, but you must clearly understand what data reaches the tail sampler.

### 6.1. Low Head Sampling Followed by Tail Sampling

If the SDK sends only 10% of traces to the Collector, the tail sampler sees only that 10%. Tail policies can select error or slow traces within the received set, but cannot find errors in the 90% of traces already dropped by the head sampler.

This model fits when the goal is to reduce load from the application and it is acceptable that tail sampling only refines a pre-selected sample. It is not suitable if the requirement is to retain every error trace.

### 6.2. Broad Head Sampling Followed by Tail Sampling

If you want the tail sampler to select based on the final outcome, the SDK must send enough spans to the Collector. A common configuration is parent-based with an `alwaysOn` root sampler, after which the tail sampler keeps errors/slow traces and a percentage of normal traces:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(Sampler.parentBased(Sampler.alwaysOn()))
    .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
    .build();
```

This model preserves the ability to decide based on final outcomes at the Collector, but the application still has to record and export more spans. Tail sampling reduces the volume forwarded to the storage backend; it does not eliminate transmission cost from the SDK to the Collector. Place the Collector close enough to the application and provision appropriate resources.

### 6.3. Choosing a Model by Objective

| Objective | Recommended Strategy | Trade-off |
|---|---|---|
| Reduce CPU, memory, and bandwidth right at the application | Head sampling | May miss unselected error/slow traces |
| Retain error or slow traces based on final outcome | Tail sampling with sufficiently broad head sampling | Increases traffic from SDK to Collector and requires buffering |
| Retain critical traces while reducing overall load | Controlled head sampling + tail policies | Tail only evaluates traces that passed head sampling |
| Want a representative sample of normal traffic | Ratio/probabilistic policy | Must evaluate representativeness and actual retention rate |

Do not stack multiple sampling layers without documenting the scope and objective of each. You need to know which ratio is applied at the SDK, which at the Collector, and what set of traces the backend ultimately receives.

## 7. Sampling, Parent Context, and External Services

A trace can traverse services operated by multiple teams or vendors. A parent-based sampler typically honors the sampled flag received from upstream. This helps maintain consistency, but also means downstream services may inherit sampling decisions from an external caller.

Across untrusted boundaries, consider trust policies and appropriate propagator/sampler configurations. Do not use the sampled flag as proof of authentication. Sampling is strictly a telemetry collection decision; it does not grant access or alter business outcomes.

If a service receives a request without a valid parent, the root sampler decides. If it receives context from upstream, the parent-based sampler applies the corresponding rule. Verify cases where traces pass through a gateway that modifies or strips Trace Context.

## 8. Sampling Is No Substitute for Good Instrumentation

Sampling selects which spans are kept, but cannot fix poorly designed spans. Before increasing the sampling rate, ensure:

- Span names are stable and do not contain IDs or dynamic values.
- Span kind accurately reflects server/client/producer/consumer/internal.
- Status and exceptions are recorded accurately so tail policies can recognize errors.
- Attributes required for policies (e.g., route, operation) are created before the Collector evaluates them.
- Context propagation links spans across services.
- Attributes do not contain secrets or unnecessary payloads.

If instrumentation does not set span status `ERROR`, the `status_code` policy may fail to retain error traces as expected. If a route attribute does not exist or its key name differs from the configuration, route-based policies will not match.

## 9. Observing Sampling Effectiveness

Sampling needs to be verified in both the application and the Collector. Monitor the following signals:

| Metric or Signal | What to Verify |
|---|---|
| SDK sampled trace rate | Whether it matches head sampler ratio and parent behavior |
| Spans arriving at Collector | Whether it aligns with traffic and SDK configuration |
| Traces retained per tail policy | Whether error/slow/route/probabilistic policies work |
| Incomplete traces | Whether spans arrive late or are routed to different instances |
| Collector memory | Whether it scales with traces awaiting a decision |
| Export errors/dropped spans | Whether there are queue, timeout, or backend bottlenecks |
| Sampling pipeline latency | Whether the decision window delays trace visibility |

A useful test generates three types of requests: a fast successful request, a failing request with span status `ERROR`, and a slow request exceeding the threshold. Confirm that error/slow traces are retained by the tail sampler, normal requests are kept proportionally, and all spans of a trace share the same trace ID.

## 10. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Tail sampler does not see error traces | SDK head sampler already dropped the trace | Increase head sampling or use a root sampler suitable for tail sampling |
| Trace has only partial spans | Spans were routed to different Collectors or arrived late | Route by trace ID and adjust the decision window |
| Error traces are not retained | Span lacks `ERROR` status or policy uses the wrong key | Check instrumentation, status, and policy configuration |
| Collector memory grows continuously | Long decision window, high trace concurrency, or large buffers | Resize `num_traces`, window, and memory limiter |
| Tail sampling delays trace appearance | Long `decision_wait` | Balance completeness against latency requirements |
| Not enough slow traces retained | Final span arrives after decision or latency policy is misconfigured | Check span timing, window, and threshold |
| Retention rate lower than expected | Combined head/tail sampling or incorrect policy logic | Calculate effective rate per tier and verify policy semantics |

## 11. Sampling Design Workflow for Java/Spring Boot

1. Define the objective: reduce application load, keep errors/slow traces, or balance both.
2. Choose the SDK head sampler; use parent-based to keep decisions consistent across services.
3. If using tail sampling to decide on final outcomes, ensure the SDK sends enough required spans to the Collector.
4. Define policies by status, latency, route, or normal traffic ratio.
5. Configure the tail sampling processor, memory limiter, decision window, and capacity in the Collector.
6. When scaling horizontally, route all spans with the same trace ID to the same tail-sampling instance.
7. Verify the status, attributes, and context propagation that policies depend on.
8. Test successful, error, slow, and async requests; verify trace completeness.
9. Monitor memory, dropped spans, export errors, decision latency, and actual retention rates.
10. Document sampling policies per environment so operators understand what data may have been dropped.

## 12. Key Takeaways

- Head sampling decides in the SDK when a span starts; it reduces load early but does not yet know the operation's final outcome.
- Parent-based sampling helps services honor the sampled decision propagated via trace context.
- Tail sampling decides at the Collector after receiving spans, so it can select traces by errors, latency, or final attributes.
- Tail sampling requires buffering, a decision window, memory, and trace ID–based routing to gather complete spans.
- A tail sampler cannot recover traces already dropped by head sampling or an upstream layer.
- Combining low head sampling with tail sampling only selects from the subset of traces that passed head sampling.
- For broad evaluation in tail sampling, the SDK must send enough spans; cost from application to Collector is therefore higher.
- Sampling applies only to traces; metrics and logs have separate pipelines and policies.
- Instrumentation must record accurate status and attributes for tail policies to work properly.
