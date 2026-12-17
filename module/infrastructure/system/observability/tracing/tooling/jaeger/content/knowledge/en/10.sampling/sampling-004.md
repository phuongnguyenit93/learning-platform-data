# Probabilistic Sampling and Rate Limiting Traces Over Time

In the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson covers how to control the volume of traces sent to Jaeger v2 using probabilistic sampling and rate-limiting policies. Jaeger v2 ingests traces over OpenTelemetry Protocol (OTLP), processes data via an OpenTelemetry Collector-based pipeline, stores it, and provides query capabilities. As traffic grows, collecting every trace can drive up bandwidth, CPU, memory, and storage capacity. Sampling helps select a representative subset of data to observe the system within resource limits.

These two mechanisms serve different goals. Probabilistic sampling selects traces at an expected ratio, such as 5% of incoming traces. Rate limiting sets a budget on the amount of data kept within a time interval. A probabilistic ratio is not a hard cap: in any specific second, the number of selected traces can be higher or lower than expected. Conversely, rate limiting caps the output rate in the unit supported by the processor. When deploying Jaeger v2, distinguish between application-side sampling, probabilistic sampling at the Collector, and tail sampling with a rate-limiting policy.

## 1. Why Trace Sampling Is Needed

A trace describes the journey of a request or distributed job. Each trace can contain multiple spans, from the entry server span to client, database, and consumer spans. Span counts grow with request volume and processing flow complexity.

For example, a service receives 8,000 requests per second. If each request creates an average of 12 spans, the system can generate roughly 96,000 spans per second before factoring in retries, background jobs, or other services. Storing all traces long-term can exceed storage budgets and inflate transmission, processing, and query costs.

Sampling lets you select a subset of traces for analysis. The goal is to retain enough data to identify latency, errors, and service relationships while controlling costs. A sampling policy needs to answer:

- Select by percentage ratio or by rate budget?
- Decide at the application SDK or at the Collector?
- Do error traces or slow traces need prioritization?
- Are spans of the same trace handled consistently?
- Does the budget apply per Collector or across the entire cluster?
- When traffic spikes, which types of traces must the system keep?

No single rate fits every service. A high-traffic, stable API can use a lower rate than a low-request payment flow that requires detailed error investigation. Choose sampling based on operational requirements, service criticality, and telemetry budget.

## 2. How Probabilistic Sampling Works

Probabilistic sampling selects a trace with a configured probability. If the ratio is \(p\), the long-term expected number of kept traces equals the total incoming traces multiplied by \(p\).

For example, with a 5% ratio:

\[
N_{\text{sampled}} \approx N_{\text{incoming}} \times 0.05
\]

If there are 20,000 incoming traces per second, the average number of selected traces is around 1,000 traces per second. The actual number in any given second can fluctuate around this level because it is probabilistic sampling, not a hard cap.

A Trace ID-based sampler can compute a stable hash value from the Trace ID and compare it against the probability threshold. When the same Trace ID crosses multiple services, components using the same rule can reach consistent decisions. This prevents one service from keeping a trace while another drops spans belonging to the same trace.

Distinguish trace-level decisions from independent span-level decisions. If each span is randomly selected individually, a trace may retain only part of its span tree. For distributed tracing, the sampling decision should be consistent across the entire trace; child spans typically inherit the parent's decision.

### Head Sampling in Java Applications

Head sampling decides when a trace begins, usually at the SDK inside the application. With the OpenTelemetry Java SDK, you can use a Trace ID ratio sampler wrapped by a parent-based sampler:

~~~java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(
        Sampler.parentBased(
            Sampler.traceIdRatioBased(0.05)
        )
    )
    .build();
~~~

In the example, root traces are selected at a 5% ratio. Child spans follow the parent's decision. If a request receives context from another service, the parent-based sampler honors the sampling flag propagated in the trace context according to the sampler's rules.

When using the OpenTelemetry Java agent or corresponding autoconfigure mechanism, you can configure via environment variables:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.05
~~~

The sampler name and argument value must be compatible with the deployed OpenTelemetry SDK or Java agent version. Configure services uniformly to avoid inconsistent sampling decisions for traces started independently. For traces that already have a parent, preserving the parent's decision matters more than each service applying a new ratio.

Head sampling reduces data right at the source, thereby saving both bandwidth and Collector resources. However, the decision is made before knowing whether the request will be slow or fail. If a trace is dropped at the SDK, Jaeger v2 and downstream tail sampling cannot recover those spans.

## 3. Probabilistic Sampling at the OpenTelemetry Collector

You can place the **probabilistic_sampler** processor in a Collector pipeline to select traces by ratio once data has reached the Collector. This allows managing policies at a centralized collection tier, especially when applications cannot quickly change SDK configurations.

Example processor configuration snippet:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512

  probabilistic_sampler:
    sampling_percentage: 5
    hash_seed: 22

  batch:
    send_batch_size: 8192
    timeout: 5s
~~~

This is an illustrative processor snippet. You must wire the processors into the traces pipeline receiving OTLP and exporting data to the configured Jaeger v2 backend. Memory and batch values must be tuned according to Collector resource limits, span sizes, and actual traffic.

**sampling_percentage** is the selected probability percentage. **hash_seed** participates in the hash used for making decisions. When multiple Collector replicas perform probabilistic sampling simultaneously, configure compatible seeds and policies across replicas so the same Trace ID does not receive conflicting results. Additionally, spans belonging to a trace must be routed consistently if the processing architecture requires a single Collector to observe the full trace.

A probabilistic processor at the Collector can reduce data forwarded to storage, but the data has already traversed the network from the application to the Collector. If the main goal is reducing bandwidth from application pods, head sampling at the SDK is more suitable. If the goal is centralized policy updates, Collector sampling can be more convenient.

Do not place a low-ratio probabilistic sampler before tail sampling if the requirement is to keep error or slow traces. Spans dropped in an earlier step will no longer be available for the tail sampler to evaluate. If using both mechanisms, clearly define the ratio at the source, the ratio at the Collector, and which trace types may be dropped at each step.

## 4. Rate Limiting and How It Differs from Probabilistic Ratios

Rate limiting sets a budget on data accepted within a unit of time. A probabilistic sampler may keep an average of 1,000 traces per second without guaranteeing that every second has at most 1,000 traces. During traffic spikes or random variance, the count selected in a short window can exceed the average.

Rate limiting fits when the system needs to cap telemetry volume forwarded within a time interval. In the OpenTelemetry Collector, the tail sampling processor has a **rate_limiting** policy. This policy configuration uses the **spans_per_second** field, which is a budget measured in spans per second.

This point must be understood accurately: **spans_per_second** is not traces per second. A single trace can contain one span or hundreds of spans. Therefore, limiting spans per second creates a budget by span volume, while the number of traces kept depends on the average size of each trace.

Example tail sampling configuration with an error-keeping policy and rate limiting for remaining traces:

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

      - name: regular-volume-budget
        type: rate_limiting
        rate_limiting:
          spans_per_second: 2000
~~~

In the illustrative config, the error status policy keeps traces with error spans. The rate-limiting policy caps sampled span volume at the configured rate. Tail sampling evaluates traces after collecting spans during the decision wait window. When combining multiple policies, understand how they are evaluated and combined in your Collector version; matching policies can cause a trace to be kept if it satisfies one configured condition.

If the business requirement is to cap the exact number of traces per second, you cannot treat **spans_per_second** as a trace limit. Clearly define the budget unit and select a suitable sampler or trace-counting quota mechanism. When using a custom sampler or sampling coordination service, ensure decisions are propagated consistently via trace context.

## 5. Tail Sampling: Selecting Traces After Knowing the Outcome

Tail sampling defers the decision until the Collector has received a trace's spans over a period of time. As a result, policies can prioritize traces based on attributes observed at the end of processing, such as:

- Keeping traces containing a span with status **ERROR**.
- Keeping traces whose latency exceeds a threshold.
- Keeping traces with business attributes matching a condition.
- Applying a rate budget to normal trace volume.

Unlike head sampling, tail sampling can keep an error trace even if that trace did not fall into a fixed random ratio, provided its spans reach the Collector and match the policy. This is useful when error traces are rare yet carry high investigation value.

Tail sampling requires memory to hold spans awaiting a decision. Three parameters to watch in the illustrative config:

| Parameter | Operational Meaning |
|---|---|
| **decision_wait** | Time the Collector waits for spans to arrive before deciding sampling |
| **num_traces** | Maximum number of traces held in memory awaiting a decision |
| **expected_new_traces_per_sec** | Estimated new trace rate to help size memory and internal data structures |

If **decision_wait** is too short, late-arriving spans may not be included in the decision or may arrive after the trace has already been processed. If **num_traces** is too low relative to traffic and wait duration, the Collector can experience memory pressure or evict pending data. If set too high without memory limits, the Collector can consume excessive RAM.

Tail sampling across multiple Collectors requires routing spans with the same Trace ID to the same decision-making instance. If a trace's spans are spread across independent replicas, each replica only sees part of the trace. Use Trace ID-based load balancing or an appropriate centralized architecture, while monitoring queues, memory, and dropped trace rates.

## 6. Combining Probabilistic and Rate-Limiting Approaches in Jaeger v2

Jaeger v2 uses the OpenTelemetry Collector model, so sampling processors are configured inside the traces pipeline. A high-level pipeline may consist of an OTLP receiver, memory management processor, sampling processor, batch processor, and storage exporter:

~~~text
Java Application
    |
    | OTLP
    v
OTLP receiver
    |
    v
memory_limiter
    |
    +--> probabilistic_sampler (if sampling by ratio)
    |
    +--> tail_sampling (if deciding by error/latency/rate limit)
    |
    v
batch
    |
    v
Configured storage exporter for Jaeger v2
    |
    v
Storage and Jaeger Query
~~~

The diagram shows processor options. You do not necessarily enable both **probabilistic_sampler** and **tail_sampling** in the same pipeline. Choose the mechanism based on your goal:

- Only need uniform trace reduction and cost savings at the source: configure head sampling in the Java SDK or agent.
- Want centralized ratios at the Collector: use probabilistic sampler and ensure spans with the same Trace ID are handled consistently.
- Want to keep error or slow traces: use tail sampling with sufficient memory and wait time.
- Want to cap data volume over time: consider the tail sampling rate-limiting policy and accurately understand the **spans_per_second** unit.
- Want to limit bandwidth from application pods: prioritize SDK sampling; rate limiting at the Collector does not eliminate data already sent to the Collector.

The **memory_limiter** processor is typically placed early to protect the Collector. Sampling should be placed appropriately for your data goals. Batching is typically used after decision processors to group data before export. Verify the actual pipeline order and Jaeger v2 exporter/storage configuration; a processor has no effect if it is not attached to the traces pipeline.

If multiple sampling layers exist, document the order and ratios clearly. For instance, if the SDK keeps 50% of traces and the Collector then keeps 10% of received traces, the final ratio is roughly 5% of original traffic if decisions are independent as configured. However, when parent-based sampling or error-prioritizing policies are involved, you cannot simply multiply ratios to predict every case.

## 7. Estimating Traffic and Telemetry Budget

You can estimate post-sampling data volume from incoming trace volume, selected ratio, and average spans per trace.

Suppose:

- Incoming traffic: 12,000 traces/second.
- Probabilistic ratio: 3%.
- Average spans per trace: 14.

Expected kept traces:

\[
12,000 \times 0.03 = 360\ \text{traces/sec}
\]

Expected kept spans:

\[
360 \times 14 = 5,040\ \text{spans/sec}
\]

This is an average estimate. Actual traces vary in span count, and probability does not guarantee a fixed count every second.

When sizing storage capacity, include average span size, retention period, metadata, indexes, and backend overhead. A rough estimation formula can be used:

\[
V \approx R_{\text{span}} \times B_{\text{span}} \times T
\]

Where \(R_{\text{span}}\) is stored spans per second, \(B_{\text{span}}\) is the average size of one span, and \(T\) is retention duration in seconds. This formula only estimates payload; actual storage capacity also depends on format, indexing, compression, replication, and backend architecture.

When applying a rate limit, measure the distribution of spans per trace. If a very large trace arrives, it can consume a major share of the spans/second budget. Therefore, beyond total throughput, monitor kept traces, kept spans, trace sizes, export latency, and memory usage.

## 8. Choosing Policies by Observability Goal

| Need | Suitable Mechanism | Limitation to Understand |
|---|---|---|
| Uniformly reduce trace traffic | Head sampling via Trace ID ratio | Does not know whether a trace has errors when deciding |
| Manage ratios at the Collector tier | Probabilistic sampler | Data has already been transmitted to the Collector |
| Keep error and slow traces | Tail sampling with status/latency policy | Requires buffering and waiting for enough spans |
| Cap span volume over time | Tail sampling rate limiting | Budget is spans/sec, not traces/sec |
| Reduce bandwidth from applications | SDK/agent sampling | Traces dropped at the source cannot be recovered at the Collector |
| Maintain observability during traffic spikes | Combine error priority with normal-trace budget | Requires Collector sizing and verifying policy interactions |

In production, do not choose a rate based solely on a low-traffic period. Factor in peak-hour traffic, average spans, largest traces, retention limits, and incident investigation requirements. For critical services, separate sampling policies can be used per service or environment, while ensuring trace context and parent-based decisions stay consistent.

## 9. Diagnosing Unexpected Kept Trace Counts

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Trace count fluctuates around configured ratio | Normal behavior of probabilistic sampling | Measure over a sufficiently long window; do not judge from one second |
| Actual ratio much lower | Sampling applied at both SDK and Collector, or parent not sampled | Check sampler variables, SDK config, and trace flags |
| Same Trace ID has both kept and dropped spans | Components use different seeds/policies, or inconsistent span-level sampling | Check hash seed, routing path, and samplers across all services |
| Traffic exceeds budget when scaling replicas | Rate limit applied individually per Collector instance | Measure per-replica budget and cluster-wide output total |
| Error traces do not appear | Head sampling drops trace before Collector or tail policy mismatch | Check source sampler, span status, and tail sampling policy |
| Traces missing trailing spans | **decision_wait** too short or spans arrive late | Compare span arrival times; increase wait time carefully |
| Collector RAM spikes or drops data | **num_traces** and traffic exceed memory capacity | Monitor memory limiter, queues, pending traces, and processor metrics |
| Traces exported but missing in UI | Exporter, storage, retention, or wrong query time range | Check exporter logs, backend health, and search time window |

When observed rates differ from expectations, trace layer by layer: SDK/agent, OTLP receiver, sampling processor, batch/exporter, and storage. Record trace/span counts before and after each layer where Collector metrics allow. Do not use UI-displayed trace counts as the sole indicator to infer sampling rates, since export errors, retention, and query filters also affect results.

## 10. Implementation and Verification Workflow

1. Measure incoming trace and span traffic during both normal and peak hours.
2. Determine whether the goal is reducing bandwidth at the source, reducing storage at the Collector, or keeping traces by error and latency.
3. Choose head sampling, probabilistic sampler, or tail sampling; explicitly document units and ratios/budgets.
4. If using probabilistic sampling, verify Trace ID ratio, parent-based behavior, and consistent configuration across services.
5. If using tail sampling, size **decision_wait**, **num_traces**, **expected_new_traces_per_sec**, and Trace ID routing.
6. If using rate limiting, verify whether the budget is spans/sec or traces/sec; never conflate the two units.
7. Configure the Jaeger v2 pipeline, confirming the processor is actually attached to the traces pipeline and the storage exporter is active.
8. Generate a test set containing normal traces, error traces, and slow traces; verify which types are kept per policy.
9. Gradually ramp load to observe kept traces/spans, RAM usage, queues, export errors, and storage throughput.
10. Tune ratios or budgets based on measurements, then document the configuration and operational rationale.

## 11. Sampling Checklist

- [ ] Clearly defined whether sampling is probabilistic or rate-limiting.
- [ ] Probabilistic ratio is understood as a long-term expectation, not a per-second hard cap.
- [ ] Spans with the same Trace ID receive consistent sampling decisions.
- [ ] Java SDK or agent uses samplers and arguments valid for the deployed version.
- [ ] Traces are not dropped by head sampling if tail sampling is expected to evaluate them.
- [ ] Probabilistic samplers share compatible hash seeds across involved Collectors.
- [ ] Tail sampling has sufficient decision wait, num traces, and memory.
- [ ] Spans of the same trace are routed to the same Collector running tail sampling.
- [ ] The spans per second unit is clearly distinguished from traces per second.
- [ ] Rate-limiting budgets are evaluated cluster-wide when running multiple replicas.
- [ ] Sampling processors are properly wired into the Jaeger v2 traces pipeline.
- [ ] Metrics and logs distinguish intentional sampling from export errors or drops.
- [ ] Normal traces, error traces, and slow traces have been verified in the Jaeger UI.

Probabilistic sampling helps control kept trace ratios over the long term; rate limiting helps cap data velocity within a defined budget. When understanding units, decision locations, and how policies interact, operations teams can retain high-value traces within resource limits while still diagnosing critical distributed system issues.
