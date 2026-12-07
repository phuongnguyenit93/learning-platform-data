# Late-Arriving Traces, Incomplete Traces, and Decision Wait Time

Tail sampling allows the OpenTelemetry Collector to select traces after receiving spans, based on information such as errors, duration, or attributes. This is useful when retaining error or slow traces, as such information typically emerges only after an operation finishes.

However, spans of a trace do not necessarily arrive at the Collector simultaneously or in order. One service may send spans early, while another sends spans late due to async processing, queues, exporter batching, or network latency. Consequently, the tail sampler needs a wait period to gather data before deciding. In the OpenTelemetry Collector, this wait period is configured with `decision_wait`.

Too short a wait period can cause the Collector to decide on an incomplete trace. Too long a wait increases export latency and the number of traces held in memory. Good design balances trace completeness, decision latency, throughput, and resource limits.

## 1. Why Do Spans of the Same Trace Arrive at Different Times?

A trace typically passes through multiple services and components. Each process has its own SDK, processor, exporter, and queues. Spans finish at different times, and are only then batched and sent to the Collector.

Common causes:

- Downstream services take longer to process than upstream services.
- A span belonging to an async task or message consumer is created only after a message is processed.
- `BatchSpanProcessor` waits for a full batch or the export interval.
- Exporters retry when the Collector is temporarily unreachable.
- Networks, proxies, or gateways introduce varying latencies along different paths.
- A trace has parallel branches that complete at different times.

As a result, a span with an earlier timestamp may arrive at the Collector after a span with a later timestamp. Data arrival order does not necessarily match execution order.

```mermaid
sequenceDiagram
    participant A as order-service
    participant B as inventory-service
    participant C as payment-service
    participant T as Tail-sampling Collector
    A->>T: Span order.submit
    A->>B: Request inventory
    B->>T: Span inventory.reserve
    A->>C: Request payment
    Note over C: Slow processing / retry
    C->>T: Span payment.authorize (arrives late)
    Note over T: Wait decision_wait then evaluate trace
    T->>T: Apply sampling policies
```

If the Collector decides too early after receiving only spans from `order-service` and `inventory-service`, it may miss an error in `payment-service`. In that case, a "keep error traces" policy can miss a trace that should have been retained.

## 2. Incomplete Traces vs. Late-Arriving Traces

These two situations are related but distinct.

An **incomplete trace at decision time** means the Collector has received only part of the trace's spans so far. Remaining spans may still be in transit, sitting in batch queues, or not yet finished.

A **late-arriving trace** usually refers to a situation where one or more spans show up after the Collector has already received other spans—or even after the tail sampler has already made a decision for that trace.

In addition, a trace can permanently miss spans due to:

- An SDK head sampler DROPping spans before sending.
- Exporters or networks dropping data after retries expire.
- Collector overload or data drops caused by memory limits.
- A service failing to propagate trace context so the span starts a separate trace.
- Spans being sent to different tail-sampling Collector instances.
- A process terminating before flushing data.

Tail sampling cannot recover spans that were never sent to the Collector. It decides strictly on the data it receives within the wait window.

## 3. How Does `decision_wait` Work?

`decision_wait` is the time the tail-sampling processor waits to collect more spans of a trace before evaluating policies and making a decision.

When the Collector receives the first span of a trace, the processor begins tracking that trace. Subsequent spans with the same Trace ID are appended to the pending data. When the `decision_wait` window expires, the processor evaluates the trace against the configured policies.

For example, with `decision_wait: 30s`, the Collector has roughly 30 seconds from the time it starts tracking a trace to receive more spans before deciding. This is a waiting window at the tail sampler—not a request timeout, and not the maximum time an application is allowed to process a request.

```mermaid
flowchart TD
    A[Receive first span of trace] --> B[Start decision_wait]
    B --> C[Collect more spans with same Trace ID]
    C --> D{Wait window expired?}
    D -->|No| C
    D -->|Yes| E[Evaluate sampling policies]
    E --> F{Trace selected?}
    F -->|Yes| G[Export retained trace]
    F -->|No| H[Drop trace]
```

A trace may still be running when the window expires. The tail sampler has no universal signal telling it "this trace is definitively finished"; `decision_wait` is a practical waiting bound for making decisions under asynchronous arrival conditions.

## 4. Setting `decision_wait` Too Short or Too Long

| Configuration | Benefit | Risk |
| --- | --- | --- |
| Too short | Fast decisions, less data held in memory | Misses late-arriving spans, evaluates incomplete traces |
| Too long | Better chance of receiving spans from slow branches | Increases export latency, pending traces, and memory pressure |
| Appropriate | Balances completeness and latency | Must be measured against actual traffic and topology |

Do not choose `decision_wait` based solely on average HTTP request duration. Observe the delta between when the first span arrives at the Collector and when the final critical spans arrive.

For instance, if 99% of spans in a trace arrive within 12 seconds of the first span, a 20–30 second window can be a starting point to test. This is purely illustrative; actual values must rely on arrival delay distributions, throughput, memory, and operational requirements.

Also distinguish:

- **Span duration:** operation time from start to end.
- **Arrival delay:** time from when a span ends or is emitted until the Collector receives it.
- **Decision wait:** tail sampler waiting period measured from when it starts tracking the trace.
- **Export delay:** time from decision until data reaches the backend.

A span with a short duration can still arrive very late due to batching, retries, or network issues. Conversely, a long span can reach the Collector promptly if its exporter sends data right after the span ends.

## 5. Configuring the `tail_sampling` Processor

Tail sampling is typically deployed in OpenTelemetry Collector Contrib or a distribution packaging the tail-sampling processor. Condensed configuration example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048

  tail_sampling:
    decision_wait: 30s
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
          threshold_ms: 1500

      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

  batch:

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/backend]
```

This is an illustrative configuration. `num_traces`, `expected_new_traces_per_sec`, and `decision_wait` must be sized according to traffic, average spans per trace, and memory limits. `insecure: true` is suitable only for controlled test environments; production requires proper TLS and authentication.

In the example, policies retain traces with status `ERROR`, traces exceeding the latency threshold, or a baseline percentage. The tail-sampling processor combines policies according to processor rules; with standard independent policies, a trace matching any policy is kept. Check documentation for your exact Collector version and composite policy settings if more complex AND/OR logic is needed.

## 6. `num_traces` and `expected_new_traces_per_sec`

Beyond `decision_wait`, the tail sampler needs memory to hold data for traces awaiting a decision.

- `num_traces` caps the number of traces held in waiting state / managed by the processor.
- `expected_new_traces_per_sec` helps the processor estimate and allocate internal data structures for the expected rate of new traces.

You can roughly estimate the number of waiting traces with `N ≈ R × W`.

Where:

- `N`: concurrent traces inside the wait window.
- `R`: new traces per second.
- `W`: wait duration in seconds.

For example, with 800 new traces per second and a 30-second wait window, average waiting traces may be around 24,000—before accounting for bursts, traces with many spans, overhead, and safety margins.

This is only an initial sizing estimate. One trace can contain many spans and varying payload sizes; therefore, measure actual memory usage rather than relying purely on trace counts.

If capacity is too small relative to arrival rate and wait window, the processor may fail to retain enough data to decide accurately. Watch Collector warning logs, internal metrics, and dropped trace states to detect overload.

## 7. Traces Arriving After a Decision Was Already Made

If a new span arrives after the tail sampler has already decided for that Trace ID, the processor must handle it based on whatever decision state it still retains.

Some versions of the tail-sampling processor support a decision cache to remember decisions made for sampled and non-sampled traces. The cache helps late-arriving spans follow the prior decision rather than being evaluated as an entirely new trace. Capabilities, field names, and configuration depend on the processor/distribution version deployed.

Without a decision cache, or if the decision was evicted from the cache:

- Late spans may not be treated the same way as the already-decided portion of the trace.
- The processor may treat late data as a new trace or lack enough state to merge it with the prior decision, depending on implementation.
- The trace in the backend may miss spans or appear as fragmented entries.

Do not assume `decision_wait` automatically guarantees every future span will merge into the trace. Check late-span and decision-cache support for your exact Collector version, and configure decision retention durations aligned with observed late arrivals.

## 8. All Spans of a Trace Must Reach the Same Tail Sampler

Tail sampling needs to see related spans to make a trace-wide decision. If spans of the same Trace ID are split across multiple independent Collector instances, each instance sees only partial data.

Example:

- Server span arrives at Collector A.
- Database span arrives at Collector B.
- Payment span arrives at Collector C.

No Collector has enough data to evaluate the full trace. One instance may see a trace with no errors, while another sees only an error span; decisions can become inconsistent.

Therefore, architectures typically place a routing layer ahead of the tail-sampling Collector pool. This layer routes by Trace ID so every span of the same trace reaches the same instance.

```mermaid
flowchart LR
    A[Application instances] --> B[OTLP receivers / gateway]
    B --> C{Route by Trace ID}
    C --> D[Tail sampler 1]
    C --> E[Tail sampler 2]
    C --> F[Tail sampler 3]
    D --> G[Backend]
    E --> G
    F --> G
```

The OpenTelemetry Collector can use the load-balancing exporter with a Trace ID routing key to distribute traces to tail-sampling gateways. Design discovery, health checks, and rebalancing carefully so a trace does not switch Collectors mid-flight during its wait window.

## 9. Head Sampling Can Make Traces Incomplete Before Reaching the Collector

Tail sampling can select only among spans that actually arrived at the Collector. If an SDK in a service uses a head sampler to DROP a trace, discarded spans are not sent to the Collector for the tail sampler to evaluate.

This is especially important when the goal is "keep every trace with an error":

- If the root span was already DROPped in the SDK, the Collector cannot know the trace later errored.
- If a downstream service receives an unsampled parent context and its `ParentBased` sampler drops child spans, the Collector will not receive those spans either.
- If head sampling is too low, tail sampling sees only a pre-filtered subset.

To give tail sampling a chance to select on final errors or latency, configure head sampling at the source so candidate traces reach the Collector. You can use a broader ratio or a policy aligned with load and cost requirements. This increases data entering the Collector, requiring matching capacity and resource protection.

## 10. Clock Skew Is Not Arrival Delay

Clocks across machines can drift. Clock skew affects start/end timestamps and timeline rendering, but does not mean spans arrived late at the Collector.

Distinguish:

- **Clock skew:** unsynchronized clocks across hosts; spans may appear out of chronological order.
- **Arrival delay:** spans physically reach the Collector after a delay from when they ended or were emitted.
- **Out-of-order arrival:** the Collector receives spans in a different order than their timestamps or execution order.

Increasing `decision_wait` does not fix skewed clocks. Synchronize system time via NTP or infrastructure time mechanisms, and inspect queues and exporters when investigating arrival delay.

## 11. Calculating the Wait Window from Actual Data

To select `decision_wait`, gather data on span arrival timing:

1. Measure when spans are created/ended at the source if suitable operational telemetry is available.
2. Measure when the Collector receives spans.
3. Group by Trace ID to compute the spread between the first arriving span and the last arriving span.
4. Examine P50, P95, P99 percentiles and outliers.
5. Identify special flows such as batches, messaging, retries, or long-running tasks.
6. Choose a wait window covering most of the spread you need to support.
7. Re-measure memory, queues, decision latency, and missing trace counts after changes.

Do not pick P99 mechanically. If some traces run tasks lasting hours, raising `decision_wait` to hours is impractical. Long-running flows may need a different trace model, splitting work into independent traces, or using Span Links to connect them rather than keeping one trace open indefinitely.

## 12. Monitoring Tail Sampler Health

Tail sampling increases state held in the Collector. Alongside general Collector metrics, observe processor-specific metrics and logs for your running version.

Operational signals to monitor:

- Number of traces awaiting decision.
- Count of sampled and non-sampled traces.
- Spans/traces dropped due to limits or errors.
- Collector memory and heap.
- CPU and policy evaluation time.
- Exporter queues and backend send failures.
- New trace throughput per second.
- Latency from receiving the first span to decision.
- Late-arriving spans or under-evaluated traces if the processor exposes those metrics.

Internal metric names can change between Collector versions. Inspect the internal telemetry of your specific distribution rather than depending on unguaranteed metric names.

## 13. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Error traces not retained | Span containing error arrived after decision window | Increase wait window after measuring arrival delay; check decision cache |
| Trace missing spans in backend | Spans arrived post-decision or were never sent | Check late-span behavior, exporter, and head sampling |
| Trace split across multiple Collectors | Routing not keyed by Trace ID | Use Trace ID routing key to the same tail sampler |
| High Collector memory usage | Long `decision_wait`, high throughput, or large traces | Size `num_traces`, set memory limits, and scale with load |
| Slow trace export | Long wait window or large batch/exporter queues | Measure decision delay and export delay separately |
| Raising `decision_wait` does not fix timeline | Cause is clock skew | Synchronize clocks across hosts |
| Long-running traces always miss final spans | Work exceeds wait window | Adjust trace modeling or bounded wait policy |
| Traces never reach tail sampler despite policy | Head sampler DROPped in SDK | Check source sampler and sampled flag |
| Instances make conflicting decisions | Spans of same trace hit multiple tail samplers | Route consistently by Trace ID |

## 14. Tail Sampling Implementation Checklist

- [ ] Define policies needed: errors, latency, attributes, or baseline ratio.
- [ ] Measure arrival delay between the first and last span of a trace.
- [ ] Choose `decision_wait` based on percentiles and operational requirements.
- [ ] Size `num_traces` and `expected_new_traces_per_sec` to match throughput.
- [ ] Ensure all spans sharing a Trace ID reach the same tail-sampling instance.
- [ ] Check decision cache and late-span behavior for your Collector version.
- [ ] Confirm head sampling does not drop traces needed for tail evaluation.
- [ ] Monitor memory, CPU, queues, decision latency, and dropped data.
- [ ] Distinguish arrival delay from clock skew.
- [ ] Test traces with slow branches, retries, late errors, and async tasks.
- [ ] Define how to handle long-running traces exceeding the wait window.
- [ ] Verify the backend receives complete spans after configuration changes.

Tail sampling can make sound decisions only when the Collector receives sufficient data within the wait window and all spans of the same trace are routed consistently. `decision_wait` needs to be long enough to cover arrival delays for critical spans, yet not lengthened arbitrarily because doing so raises memory usage and export latency. Combining arrival delay measurement, capacity sizing, Trace ID routing, and late-span verification enables Java/Spring Boot applications to keep high-value traces while keeping Collector resources under control.
