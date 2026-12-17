# Adaptive Sampling by Traffic Target

A system may generate a few hundred traces per second during off-peak hours and jump to tens of thousands of traces per second during campaigns or peak periods. Keeping a fixed sampling rate can under-sample low-traffic periods for investigation while driving up bandwidth, CPU, and storage capacity during high-traffic peaks. Adaptive sampling solves this problem by adjusting sampling rates according to observed traffic and operational targets.

In a Jaeger v2 architecture, applications typically generate spans with the OpenTelemetry SDK, send them over OTLP to a Collector pipeline, and export them to trace storage. Adaptive sampling can be performed at the SDK (head sampling) using a mechanism that adjusts rates over time, or at the Collector (tail sampling) using policies over received traces. Jaeger v2 provides ingestion, processing, and querying; the auto-adjusting sampling controller is part of the operational design and must be deployed/configured appropriately rather than assuming merely enabling Jaeger causes rates to adjust automatically.

## 1. What Is Adaptive Sampling?

Adaptive sampling is the practice of changing sampling decisions based on operational signals instead of keeping a fixed ratio under all conditions. A controller observes traffic, compares it against a target, and adjusts the keep probability within defined bounds.

For example, a service's target is to store about 200 traces per second:

- When the service receives 100 traces/sec, all traces can be kept.
- When the service receives 1,000 traces/sec, about 20% can be kept.
- When the service receives 10,000 traces/sec, the rate can drop to about 2%.

These numbers are illustrative only. Actual rates must account for trace volume, average spans per trace, data size, storage cost, and requirements to keep error/slow traces.

Adaptive sampling typically balances three goals:

1. **Traffic budget:** capping the number of traces/spans or bytes sent and stored per second.
2. **Investigation value:** keeping enough traces to analyze errors, high latency, post-deployment changes, and critical business flows.
3. **Consistency:** services within the same trace must follow the same sampling decision to prevent traces from breaking into disconnected spans.

## 2. Defining Traffic Targets Before Adjusting Rates

Do not start with an arbitrary percentage. First, identify the target to control:

| Target | Unit | When Appropriate |
|---|---|---|
| Kept trace count | traces/sec | When cost and queries scale primarily by trace |
| Exported span count | spans/sec | When exporter/storage load scales primarily by span count |
| Telemetry volume | MiB/sec or GiB/day | When attribute/event sizes vary significantly |
| Kept trace ratio | % of incoming traces | When a simple minimum rate or sampling cap is needed |
| Per-service budget | traces/sec or spans/sec/service | When services differ in traffic and investigation value |

A traces/sec target does not equal spans/sec. A trace can have a single span or hundreds of spans. If average spans per trace increase, the same trace sampling rate can produce significantly more data.

As a simple estimate, if the incoming trace rate is \(\lambda\) traces/sec and you want to keep \(R\) traces/sec, the initial sampling probability can be calculated as:

\[
p = \min\left(1, \frac{R}{\lambda}\right)
\]

If controlling span count and each trace averages \(m\) spans, a rough estimate is:

\[
p = \min\left(1, \frac{S}{\lambda \times m}\right)
\]

Where \(S\) is the target spans/sec. This is only an initial estimate; spans per trace are rarely constant and vary by request type. The controller should observe actual metrics rather than relying solely on a stale average.

## 3. Adaptive Control Loop Architecture

An adaptive sampling design typically has four parts:

1. **Input telemetry:** measures generated, received, sampled, exported, dropped, and stored traces/spans; can include payload size and storage health.
2. **Controller:** compares observed traffic against targets, computes new sampling probabilities, and applies safety limits.
3. **Policy distribution mechanism:** updates SDK sampler configurations or Collector policies through supported mechanisms.
4. **Result verification:** re-measures post-change traffic, checks trace completeness, and adjusts if oscillation occurs.

```mermaid
flowchart TD
    A[SDK and Collector emit metrics] --> B[Estimate traffic per service]
    B --> C[Adaptive sampling controller]
    C --> D[Compute new rate within min/max]
    D --> E[Distribute sampling policy]
    E --> F[SDK head sampler or Collector tail policy]
    F --> G[Jaeger v2 pipeline and storage]
    G --> H[Measure sampled/exported/dropped]
    H --> B
```

The controller should not react to every brief fluctuation. It needs measurement windows, data smoothing, rate-of-change limits, and cooldown intervals between updates. If rates swing up and down too quickly, the system can oscillate around the target and cause unstable load.

## 4. Adaptive Head Sampling at the SDK

Head sampling makes decisions when the root span is created. For traces starting at a service, the SDK can use a probabilistic sampler, such as `traceidratio`, to select traces. To adjust rates by load, a controller must update the origin service's sampling probability via a dynamic configuration mechanism supported by the deployed SDK/agent.

Some SDKs support configuring samplers at startup without providing a safe API to update rates while the application is running. In that case, a controller can distribute configuration for the next startup/rollout; do not assume editing a config file automatically updates a running sampler. Explicitly check the hot-reload or remote-configuration capabilities of your OpenTelemetry SDK/Java agent version.

Example static ratio configuration via environment variables for SDKs supporting standard variables:

```bash
export OTEL_TRACES_SAMPLER="parentbased_traceidratio"
export OTEL_TRACES_SAMPLER_ARG="0.10"
```

This example selects roughly a 10% root ratio and lets child spans inherit the parent decision. This is a static initialization-time configuration; it does not turn into adaptive sampling simply because `OTEL_TRACES_SAMPLER_ARG` exists.

With adaptive head sampling, the controller needs to update the root rate for services initiating traces. Downstream services should use a parent-based sampler to continue the same decision. If each service takes an independent rate, a trace may retain only partial spans.

## 5. Maintaining Sampling Consistency Across Services

W3C Trace Context carries the trace ID, parent span ID, and trace flags in the `traceparent` header. The lowest bit of trace flags indicates the sampled state. When a root trace is selected, subsequent services must receive the context and apply parent-based sampling to preserve the decision.

Example:

```text
gateway selects trace T: sampled=true
  |
  | traceparent: ...-T-span-A-01
  v
order-service: inherits sampled=true
  |
  | traceparent: ...-T-span-B-01
  v
payment-service: inherits sampled=true
```

An adaptive controller should generally apply the rate where the root trace is created, or at a designated boundary chosen as the decision point. Downstream services follow the parent context. If a service ignores the parent decision and samples independently, traces may fragment.

For message queues and asynchronous tasks, trace context must be injected/extracted through message metadata. If a consumer starts a new trace, span links can represent the relationship to the message-producing trace. Consumer sampling policies must be designed explicitly; do not assume trace flags automatically cross brokers unless the application puts context into the message.

## 6. Adaptive Tail Sampling at the Collector

Tail sampling waits to receive spans before deciding whether to keep or drop a trace. It fits when prioritizing error traces, slow traces, or traces containing special attributes. In Jaeger v2, the Collector pipeline can use a tail sampling processor if the build includes the corresponding component.

Unlike head sampling, tail sampling requires receiving data before deciding. Therefore:

- The SDK/agent must send enough candidate spans to the Collector; upstream head sampling must not drop traces that the tail sampler needs to evaluate.
- Spans of the same trace must be routed to the same sampler when running multiple Collector replicas.
- The tail sampler needs sufficient memory and wait time to gather late-arriving spans.
- After the decision, batch and exporter forward kept traces to storage.

Tail sampling can combine error/latency retention policies with probabilistic or traffic-limiting policies. However, a `rate_limiting` or `probabilistic` policy by itself is not necessarily an adaptive controller. Adaptive behavior requires a feedback loop observing traffic and updating policies/rates toward a target. Dynamic policy updates depend on the processor, version, and configuration mechanism; if hot reload is unsupported, deploy changes through a tested, safe workflow.

## 7. Combining Traffic Targets with Error Trace Prioritization

If you only lower sampling uniformly during load spikes, error traces may also be dropped. A good design separates normal budgets from priority policies:

- Keep a baseline ratio or budget for normal traffic.
- Prioritize traces with status `ERROR` or latency exceeding a threshold using tail sampling when the Collector receives spans.
- Reserve dedicated budgets for critical services or business flows with audit requirements.
- Cap total volume so priority policies do not push storage past capacity.

Do not promise that every error trace will be kept if head sampling already drops traces before the Collector. If tail sampling must see errors reliably, allow candidate data to reach the Collector before applying policies. Even then, the Collector can drop data due to overload, full queues, or storage errors; monitor these limits.

## 8. Example Adaptive Policy Design

The table below illustrates a policy controller targeting 200 traces/second for a service:

| Input Condition | Observed Rate | Suggested Ratio | Expected Trace Rate |
|---|---:|---:|---:|
| Below target | 100 traces/s | 100% | 100 traces/s |
| Increasing load | 500 traces/s | 40% | 200 traces/s |
| High | 2,000 traces/s | 10% | 200 traces/s |
| Very high | 10,000 traces/s | 2% | 200 traces/s |

The ratios above are idealized calculations from instantaneous input rates. In practice, the controller must smooth metrics, set min/max ratios, and account for update latency. Spans/trace and data size must also be calculated separately; the same 200 traces/s with longer traces can consume significantly more storage.

A conceptual policy might look like:

```yaml
adaptive_sampling_policy:
  service: checkout-api
  target_traces_per_second: 200
  min_probability: 0.01
  max_probability: 1.0
  observation_window: 60s
  smoothing: ewma
  max_change_per_update: 0.20
  update_interval: 30s
  parent_based: true
  priority_rules:
    keep_errors: true
    slow_trace_threshold_ms: 1000
```

This is an illustrative structure for a platform-implemented controller, not a standard schema for Jaeger v2 or OpenTelemetry Collector. Fields must be mapped to your actual control plane/remote configuration. Do not paste this block directly into a Jaeger config expecting the Collector to understand it natively.

## 9. Smoothing and Avoiding Rate Oscillation

If a controller computes sampling probability over too short a window, a few-second traffic spike can plunge the rate down; immediately afterward, the rate jumps back up and causes oscillation. Several techniques help stabilize behavior:

- **Observation window:** compute average rates over a long enough window to avoid reacting to individual requests.
- **EWMA:** smooth metrics to weight recent data higher while preserving trends.
- **Hysteresis:** update only when deviation from the target exceeds a threshold, avoiding constant adjustments around the equilibrium point.
- **Policy change rate limit:** cap how much sampling probability can increase or decrease per update.
- **Cooldown:** wait long enough after a policy change before adjusting again.
- **Min/max probability:** do not drop to 0 if baseline data is still needed; do not exceed 1.

The controller must also handle missing data or delayed metrics. If no recent data is available, retain the latest safe policy or fall back to a defined safe value; do not assume traffic dropped to 0.

## 10. Splitting Budgets by Service and Environment

A single system-wide rate can let high-traffic services consume nearly the entire budget while low-traffic but critical services lack sufficient traces. Targets can be allocated by:

- Service or service group.
- Environment such as production, staging, and development.
- Business flow criticality.
- Trace size or estimated storage cost.
- Retention rules and investigation requirements.

Do not create separate policies per user ID or request ID. High-cardinality dimensions increase controller complexity and fragment the budget. Prefer stable dimensions such as `service.name`, `deployment.environment.name`, namespace, or normalized operations.

When a trace spans multiple services, avoid enforcing independent quotas at every hop without considering parent context. You can manage sampling at the trace-initiating service and let parent-based decisions propagate onward. If budgets must be allocated by downstream service, use trace-aware policies and test trace integrity before rollout.

## 11. Integrating with the Jaeger v2 Pipeline

A common deployment flow:

```mermaid
flowchart LR
    A[Java/Go/Node SDK] -->|OTLP| B[Jaeger v2 Collector pipeline]
    B --> C[Processors and tail sampling if used]
    C --> D[Jaeger storage exporter]
    D --> E[(Trace storage)]
    E --> F[Jaeger Query/UI]
    G[Metrics and telemetry] --> H[Adaptive controller]
    H --> I[SDK remote config or Collector policy]
    I --> A
    I --> B
```

Jaeger v2 is responsible for receiving, processing, storing, and querying traces. The adaptive controller can reside in a separate observability platform and update SDKs/Collectors through supported configuration mechanisms. Clarify which component owns the policy, who is authorized to change it, how to roll back, and how to detect unapplied configurations.

Not every OpenTelemetry SDK or Java agent supports updating a running sampler via a common standard API. If an SDK only reads the sampler at startup, changing the rate may require a rollout/restart or a custom organizational configuration mechanism. Check actual version capabilities before designing the control loop.

## 12. Monitoring Adaptive Sampling Effectiveness

To know whether policies meet their targets, measure both input and output:

| Metric | Meaning | Used To |
|---|---|---|
| Incoming traces/s | Incoming trace rate | Estimate load to process |
| Sampled traces/s | Number of selected traces | Compare against target trace rate |
| Exported spans/s | Number of spans sent out | Estimate exporter/storage load |
| Dropped/refused spans | Spans refused or dropped | Detect data loss outside sampling policies |
| Sampling probability | Currently applied ratio | Verify controller updates took effect |
| Export queue utilization | Queue usage level | Detect exporter/storage falling behind |
| Storage write latency/errors | Storage write latency and errors | Identify if backend is the bottleneck |
| Error/slow trace retention | Kept ratio of error/slow traces | Check investigation quality |

Distinguish intentional drops due to sampling from spans lost due to errors. Monitoring only total traces in Jaeger cannot tell whether reduced data comes from policy or from exporter/Collector/storage failures.

## 13. Common Pitfalls

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Sampling rate unchanged despite traffic spike | SDK lacks hot reload or controller failed to distribute config | Check sampler update capability, config status, and rollout |
| Trace rate oscillates sharply | Short window, missing smoothing, or overly frequent updates | Apply EWMA, hysteresis, cooldown, and change limits |
| Traces only have spans from first service | Downstream lacks parent-based sampling or broken propagation | Check `traceparent`, samplers, and proxies |
| Error traces not kept | Head sampling dropped traces before Collector | Send candidate data to tail sampler and verify error policies |
| Storage still overloaded despite hitting trace/s target | Spans/trace or trace size increased | Monitor spans/s, bytes/s, and adjust targets by actual cost |
| Collector missing spans during tail sampling | Traces split across replicas or spans arrive late | Route by trace ID; tune capacity/decision wait appropriately |
| Controller drops sampling too low | Faulty input metrics, missing data, or no min probability | Validate metrics, set lower bounds, and add fallback policies |
| One service consumes entire budget | Missing per-service quotas or allocation | Split targets by service group and criticality |
| Traces lost while sampling rate unchanged | Exporter queue full, receiver refused, or storage errors | Check dropped/refused spans and full pipeline |

## 14. Best Practices

- Define targets in traces/s, spans/s, or bytes/s before selecting sampling probabilities.
- Monitor real traffic by service and environment; do not use a single fixed rate across all loads if requirements vary.
- Maintain minimum and maximum sampling probabilities; cap policy rate of change.
- Use smoothing, hysteresis, and cooldowns to avoid oscillation.
- With head sampling, update the sampler at root services and use parent-based sampling downstream.
- With tail sampling, ensure the Collector receives enough spans, route traces to the same sampler, and allocate sufficient memory.
- Keep priority policies for error/slow traces while accounting for budgets and storage capacity.
- Do not treat a standalone `rate_limiting` or `probabilistic` processor as an adaptive controller without a policy-updating feedback loop.
- Check SDK/agent hot-reload or remote-config capabilities before designing runtime updates.
- Measure incoming, sampled, exported, dropped, queue, and storage errors to separate intentional sampling from data loss.
- Pilot policies per service, maintain rollback paths, and verify trace quality before expanding.

## 15. Summary

Adaptive sampling adjusts trace retention probabilities based on observed traffic and operational targets like traces/sec, spans/sec, or data volume. The controller measures load, smooths metrics, calculates bounded ratios, and distributes policies to SDKs or Collectors. Head sampling reduces data early but requires parent-based propagation so services share decisions; tail sampling can prioritize error/slow traces but requires receiving sufficient spans and routing each trace to one sampler.

In Jaeger v2, OTLP feeds traces into the pipeline for processing and storage. Automated rate tuning must be designed alongside real SDKs/Collectors and control planes; do not assume Jaeger adjusts sampling rates on its own. Monitoring both selected trace/span counts and dropped data, queues, and storage ensures traffic goals do not compromise incident investigation capability.
