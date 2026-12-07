# Tail Sampling and Trace-Level State Requirements

## Learning Objectives

After this lesson, learners will be able to:

- Explain tail-based sampling and why multiple spans must be observed before deciding whether to keep or drop a trace.
- Distinguish SDK head sampling from tail sampling in OpenTelemetry Collector.
- Identify Trace ID, Context propagation, and routing requirements for consistent trace processing.
- Configure the `tail_sampling` processor with error, latency, attribute, probabilistic, and trace-exclusion policies.
- Estimate buffer capacity based on trace rate, `decision_wait`, span counts, and data size.
- Handle late-arriving spans, decision caches, overflow, and shutdown.
- Design an agent-to-gateway architecture with Trace ID routing when scaling Collectors.
- Monitor sampling effectiveness and test trace completeness prior to deployment.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context, while exporting telemetry through the Collector to diagnose cross-service request flows.

In a distributed request, a trace can span an API gateway, business services, database clients, message brokers, and asynchronous workers. If sampling is decided immediately when the root span begins, the system does not yet know whether the request will error, run slowly, or hit an abnormal dependency. Tail sampling defers the decision until part or all of the trace has arrived during a wait window, then applies policies based on the trace's observed state.

This requires the Collector to maintain temporary state keyed by Trace ID. All spans of the same trace must reach the same Collector instance so the sampler can assemble them and make a consistent decision. Thus, tail sampling is simultaneously a sampling-policy problem and a memory, routing, wait-time, and trace-completeness problem.

## 1. What Is Tail Sampling?

**Head sampling** decides immediately when a trace begins or when a span is created. This saves CPU, memory, and bandwidth because dropped spans never travel onward to the Collector. However, early decisions are typically based on Trace ID or a fixed rate, before the final outcome of the request is known.

**Tail sampling** waits for spans to reach the Collector, groups spans by Trace ID, buffers them, and decides based on the received data. For example, a system can:

- Keep 100% of traces containing an `ERROR` span.
- Keep traces with duration over 1.5 seconds.
- Keep all traces of a critical payment operation.
- Drop health-check traces.
- Keep only 5% of normal traces to control costs.

```mermaid
flowchart TD
    A[Java / Spring Boot app] --> B[OTLP Receiver]
    B --> C[Group spans by Trace ID]
    C --> D[Buffer trace in memory]
    D --> E{Decision time reached?}
    E -->|No| D
    E -->|Yes| F[Evaluate sampling policies]
    F --> G{Keep trace?}
    G -->|Yes| H[Exporter sends all received spans]
    G -->|No| I[Drop trace]
```

Tail sampling cannot reconstruct spans that were already dropped before reaching the Collector. It can only decide over data the processor actually receives.

`tail_sampling` is a component in OpenTelemetry Collector Contrib / Kubernetes distributions, and its traces status is currently published as beta. If using a minimal Collector distribution, verify your binary includes this processor before deploying the configuration.

## 2. Head Sampling and Tail Sampling in the Same System

### 2.1. Limitations of Head Sampling

If a Java SDK or Java Agent exports only 10% of traces, the tail sampler sees only that 10%. A request dropped early by the head sampler has no spans for the Collector to evaluate, even if that request suffered a severe failure.

Therefore, for traces intended for tail sampling decisions, emitting services must be configured to send complete data to the tail-sampling tier. A common setup enables full sampling in the SDK/agent and lets the Collector decide which traces to keep or drop afterward.

Example environment variable for the Java Agent/SDK:

```bash
OTEL_TRACES_SAMPLER=always_on
```

This is an illustrative configuration; verify the sampler and parent-context behavior of your exact distribution. If an upstream service or another gateway still head-samples and omits exporting spans, traces arriving at the tail sampler will be incomplete. Inspect both W3C `traceparent` and sampled flags when multiple systems participate in a trace.

### 2.2. When to Use Head Sampling?

Head sampling fits when early load shedding is needed, when traces do not need outcome-based decisions, or when operating a stateful Collector tier is not yet feasible. Tail sampling fits when prioritizing errors, slow requests, critical operations, or whole-trace policies.

Do not run a low head-sampling rate ahead of tail sampling and expect the tail sampler to capture every error. If two tiers must be combined, explicitly document what fraction was already dropped upstream and accept that the tail sampler can only decide among the remaining traces.

## 3. State Required per Trace ID

The tail sampler requires two related yet distinct types of state.

### 3.1. Processing State Inside the Collector

The processor buffers incoming spans, groups them by Trace ID, and waits out the decision window. This state includes span payloads, arrival times, observed start/end times, and policy evaluation outcomes.

Trace ID is the grouping key. The tail sampling processor groups spans by Trace ID internally, so you do not need to add `groupbytrace` solely to group data for this processor.

### 3.2. Propagated State Across Services

Services must propagate W3C Trace Context across request and message boundaries:

- `traceparent` carries Trace ID, Parent Span ID, and trace flags.
- `tracestate` carries vendor-specific or sampling implementation state.
- All spans in the same trace must share the same Trace ID; each span has its own Span ID and valid parent/child linkage.

The tail sampler can use the `trace_state` policy to select traces by values in `tracestate`. A separate processor feature gate also supports reading/writing probability sampling info in `tracestate`; this is an alpha feature, disabled by default, and version-dependent. Do not confuse `tracestate` propagation with internal buffering: the tail sampler still needs to buffer spans inside the Collector even when requests carry no `tracestate`.

### 3.3. Why Is Trace ID Affinity Mandatory?

Suppose a trace has 8 spans, and a load balancer distributes 3 spans to Collector A and 5 spans to Collector B. Each Collector sees only part of the trace, so:

- Collector A may miss the error span sent to Collector B.
- Collector B may lack the root span or parent spans.
- Latency policies may compute duration over partial data.
- Both Collectors may reach different decisions for the same Trace ID.

For accurate tail sampling, every span sharing a Trace ID must arrive at the same tail-sampling instance throughout the trace lifecycle and processing window.

## 4. Processing Flow of the tail_sampling Processor

With the default `trace-complete` strategy, the general flow is:

1. The receiver ingests spans from OTLP or another traces receiver.
2. The processor reads the Trace ID and appends the span to the corresponding pending trace.
3. A timer tracks the trace's `decision_wait` window.
4. When the decision time arrives, the processor evaluates sampling policies over the accumulated data.
5. If the trace is kept, received spans are forwarded to the next processor/exporter.
6. If the trace is dropped, buffered spans are discarded.
7. Trace data is freed; the decision cache may retain the Trace ID and decision to handle late-arriving spans.

The tail sampler is a stateful processor. It holds trace data in memory during the wait window; this is why capacity sizing and routing must be designed before enabling it in production.

## 5. Buffer and Decision-Timing Parameters

| Parameter | Meaning | How to choose |
|---|---|---|
| `decision_wait` | Wait time before evaluating a trace on timer in `trace-complete`. | Based on trace completion-time distribution and span arrival lag. |
| `num_traces` | Number of traces held concurrently in the buffer. | Estimated from new traces/sec × wait time, plus burst headroom. |
| `expected_new_traces_per_sec` | Expected new trace rate to pre-size internal data structures. | Use actual peak-hour numbers; this is not a hard limit. |
| `decision_cache.sampled_cache_size` | Number of kept Trace IDs remembered by the processor. | Increase if many late spans arrive for kept traces. |
| `decision_cache.non_sampled_cache_size` | Number of dropped Trace IDs remembered by the processor. | Increase to consistently drop late spans of discarded traces. |
| `maximum_trace_size_bytes` | Maximum size cap for a single trace where supported by config/version. | Use to protect against abnormally huge traces. |
| `decision_wait_after_root_received` | Mechanism to expedite decisions after receiving the root span in supported versions. | Use cautiously; root arrival does not guarantee all child spans have arrived. |

Current processor documentation defaults `decision_wait` to 30 seconds and `num_traces` to 50,000. Do not rely blindly on defaults in production; tune configuration to traffic rate, spans per trace, and memory allocated to the Collector.

### 5.1. Estimating Pending Traces

Rough estimate:

\[
N_{pending} \approx R_{new\ traces} \times T_{wait}
\]

For example, if a gateway receives an average of 800 new traces per second and waits 20 seconds, pending traces are roughly:

\[
800 \times 20 = 16,000\ traces
\]

This estimates trace count only, not bytes. Actual memory depends on spans per trace, sizes of attributes, events, links, and Resource payloads. Add headroom for bursts, long traces, late spans, and internal data structure overhead.

### 5.2. A Low Sampling Rate Does Not Mean a Small Buffer

Even if final policies keep only 5% of traces, the tail sampler must still receive and buffer the remaining traces during the decision window to learn which belong in the 5% or exhibit errors/high latency. Required memory therefore scales with incoming trace volume, not exported trace volume.

### 5.3. `decision_wait` Is a Trade-Off

A longer wait captures more late spans and gives richer data for latency/status evaluation. In return, buffered trace counts and pre-export latency increase.

A shorter wait reduces memory and export latency, but increases the chance of deciding before the last span arrives. Measure trace completion times and transport delays across services, agents, and gateways before picking a value.

### 5.4. Overflow and Oversized Traces

When the buffer reaches `num_traces`, `block_on_overflow` determines the behavior. Under current defaults, the processor may evict the oldest trace to make room for new ones; if blocking on overflow is enabled, ingestion can be stalled. Both options impact latency and completeness.

A single trace with excessive spans or large payloads can consume substantial memory. If your version supports `maximum_trace_size_bytes`, set a cap to protect the Collector and monitor traces dropped for exceeding it.

## 6. Common Sampling Policies

The tail sampling processor supports multiple policy types. Top-level policies are generally combined such that any single policy choosing to keep a trace is enough; the `drop` policy is an exception that can actively discard a trace even when another policy wants to keep it. Use `and`, `not`, or `composite` when explicit boolean or budget combinations are needed.

| Policy | When to use | Notes |
|---|---|---|
| `status_code` | Keep traces containing `ERROR`, `OK`, or `UNSET` spans as needed. | Useful to avoid missing errors in child spans. |
| `latency` | Keep traces whose duration exceeds a threshold. | Computed from earliest start to latest end; does not sum span durations. |
| `string_attribute` | Match route, service, operation, or string attributes. | Supports exact match or regex per configuration. |
| `numeric_attribute` | Match numeric values such as retry count or business score. | Verify the exact span/resource attribute used. |
| `boolean_attribute` | Keep traces carrying a business flag such as `app.force_sample=true`. | Control who is permitted to set this flag. |
| `probabilistic` | Keep a percentage of traces by Trace ID. | Suitable as a baseline for normal traces. |
| `span_count` | Keep traces within a span-count range. | Incomplete traces may not have their final span count yet. |
| `rate_limiting` | Cap kept spans/sec using a token bucket. | Can allow bursts via `burst_capacity`. |
| `bytes_limiting` | Cap kept trace bandwidth in bytes/sec. | Useful when downstream cost depends on trace byte size. |
| `trace_state` | Select by key/value in W3C `tracestate`. | Ensure upstream actually injects expected values. |
| `trace_flags` | Select traces with sampled flags conditionally. | Depends on upstream sampling state. |
| `ottl_condition` | Write flexible OTTL conditions over spans, resources, or span events. | Test expressions on real data before rollout. |
| `always_sample` | Keep all traces in a policy branch. | Can generate very large traffic. |
| `and`, `not`, `drop`, `composite` | Combine conditions, negate, exclude, or allocate rate budgets. | Verify ordering and decision semantics. |

### 6.1. Example: Keeping Error Traces, Slow Traces, and a Sample of Normal Traces

```yaml
processors:
  tail_sampling:
    decision_wait: 15s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    decision_cache:
      sampled_cache_size: 100000
      non_sampled_cache_size: 200000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 1500

      - name: keep-critical-operation
        type: string_attribute
        string_attribute:
          key: app.operation.tier
          values: [critical]

      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
```

In this example, a trace is kept if the error, latency, critical-operation, or baseline probabilistic policy selects it. This preserves all errors and slow requests while sampling only a fraction of ordinary traces.

### 6.2. Example: Dropping Health Checks with a drop Policy

```yaml
processors:
  tail_sampling:
    decision_wait: 10s
    policies:
      - name: drop-health-checks
        type: drop
        drop:
          drop_sub_policy:
            - name: health-routes
              type: string_attribute
              string_attribute:
                key: http.route
                values: ["/health", "/ready", "/metrics"]

      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
```

The `drop` policy states exclusion rules explicitly and can override other keep policies. Before deploying, verify which route attribute instrumentation actually emits; if a framework emits URL path instead of route template, adjust the key/values accordingly.

### 6.3. Combining Conditions with AND

Example keeping only slow traces from the `checkout` service:

```yaml
- name: slow-checkout
  type: and
  and:
    and_sub_policy:
      - name: checkout-service
        type: string_attribute
        string_attribute:
          key: service.name
          values: [checkout]
      - name: latency-over-threshold
        type: latency
        latency:
          threshold_ms: 1000
```

An `and` policy requires every sub-policy to match. Use `not` to invert a policy's result. Avoid legacy `invert_match` options when explicit `drop` or `not` policies exist in your running version.

### 6.4. Probabilistic Policy and Hash Salt

The `probabilistic` policy typically hashes the Trace ID (defaulting to FNV-1a with `hash_salt`) to pick a fraction of traces. It does not need to wait for an entire trace to compute the probabilistic decision, but inside the tail sampler it coordinates with latency/status policies over the same buffer.

If running probabilistic sampling across multiple Collectors or tiers, verify how hash salts and sampling contexts interact. Do not assume two independent samplers keep the exact same trace set if their configurations differ.

### 6.5. Policies Based on W3C TraceState

If upstream has injected a key/value in `tracestate`, traces can be selected by that key:

```yaml
- name: keep-priority-tenant
  type: trace_state
  trace_state:
    key: tenant
    values: [priority, regulated]
```

The `trace_state` policy matches only when the value is actually present in the propagated context. Do not place tokens, personal data, or business payloads into `tracestate`; use only short, intentional metadata agreed upon across system components.

### 6.6. Stopping Evaluation After the First Match

Some versions provide `sample_on_first_match` to decide immediately once a policy matches. This can save evaluation work, but prevents subsequent policies from running. Do not combine this option with the `processor.tailsamplingprocessor.usetracestate` feature gate, because calculating the effective sampling threshold requires inspecting all policies that could keep a trace.

### 6.7. Rate Limiting and Composite Policies

`rate_limiting` uses a token bucket to cap spans per second, with continuous refill and burst allowance. `bytes_limiting` caps kept data in bytes/sec. These are budget-control policies, not fixed percentages.

`composite` orders sub-policies and allocates budgets using `max_total_spans_per_second`/`rate_allocation`. Use it when you have explicit span budgets across multiple trace categories. Check Collector version features/configs because budget calculations can vary with shard counts and policies.

## 7. Processor Order and Context Data

The tail sampler regroups spans into new batches by Trace ID. Re-batching drops some original request-level context, so run processors needing Resource/connection context before the tail sampler.

Example gateway ordering:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - memory_limiter
        - k8sattributes
        - tail_sampling
        - batch
      exporters: [otlp]
```

- `memory_limiter` should sit first in the pipeline to protect the Collector.
- `k8sattributes` or metadata/context-dependent processors should run before `tail_sampling`.
- `tail_sampling` makes decisions after accumulating spans.
- `batch` and exporters run after sampling to batch/export retained traces.

Do not place `k8sattributes` after the tail sampler expecting it to always have original connection context. If policies inspect Resource attributes, ensure those attributes are already attached before the tail sampler evaluates.

## 8. Agent-to-Gateway Architecture to Scale Tail Sampling

In small deployments, a single Collector instance can ingest OTLP, run the tail sampler, and export to backends. When scaling horizontally, ordinary round-robin load balancing cannot sit ahead of the tail sampler because spans of the same trace would land on different instances.

Common deployment pattern:

```mermaid
flowchart LR
    A[Java service A] --> E[Agent Collector]
    B[Java service B] --> E
    C[Java service C] --> F[Agent Collector]
    E -->|route by traceID| G[Gateway 1: tail sampling]
    E -->|route by traceID| H[Gateway 2: tail sampling]
    F -->|route by traceID| G
    F -->|route by traceID| H
    G --> I[OTLP Backend]
    H --> I
```

Agent Collectors use the `load_balancing` exporter with `routing_key: traceID` to route every span of a trace to the same gateway. Gateways then execute tail sampling.

### 8.1. Agent Collector: Routing by Trace ID

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512

exporters:
  load_balancing:
    routing_key: traceID
    resolver:
      dns:
        hostname: otel-gateway-headless
        port: 4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter]
      exporters: [load_balancing]
```

This example uses a DNS resolver targeting a headless gateway service. Configure TLS, timeouts, queues, and resolvers to match your environment. Component names and schemas must match your running Collector distribution.

### 8.2. Gateway Collector: Receiving Partitioned Traces

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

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
          threshold_ms: 1500
      - name: baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
```

This is an illustrative configuration. Gateways need enough CPU/memory for all incoming traces, including those ultimately dropped. Do not insert a round-robin service load balancer between agents and tail samplers if it can scatter spans sharing a Trace ID.

### 8.3. Keeping Routing Stable When Scaling Gateways

Consistent hashing depends on the backend list. Adding/removing gateways, DNS membership changes, or rollouts shift the hash ring, causing new spans of an in-flight trace to route to another instance. This reduces trace completeness during transitions.

To reduce risk:

- Use stable service discovery and controlled gateway rollouts.
- Avoid frequent membership churn during long-lived traces.
- Use a headless service or suitable resolver so the load-balancing exporter sees the exact backend list.
- Test sticky routing during scaling and rolling updates.
- Prefer a single sufficiently provisioned tail-sampling gateway until reliable partitioning and multi-gateway operations are in place.

## 9. Late-Arriving Spans and the Decision Cache

Not all spans arrive in order. Queues, retries, async messaging, network delays, or service shutdowns can cause child spans to arrive after the tail sampler has decided.

`decision_cache` stores Trace IDs along with their sampling outcome so late spans follow the same decision:

- `sampled_cache_size`: retains decisions for kept traces.
- `non_sampled_cache_size`: retains decisions for dropped traces.

The cache stores only decisions, not full span payloads. If the cache fills up and a Trace ID is evicted by LRU, a very late span may be treated as a brand-new trace and trigger a second decision. Size the cache according to trace rate and observed late-span frequency; processor documentation recommends sizing the cache significantly larger than `num_traces` if decisions must outlive the span buffer.

### 9.1. Distinguishing Three Cases

1. Span arrives before decision: added to the pending trace and can influence policy evaluation.
2. Span arrives after decision while Trace ID remains in cache: inherits the stored decision; does not change the original decision.
3. Span arrives after decision was evicted from cache: may be treated as a new trace, risking missing spans or inconsistent decisions.

Increasing `decision_wait` reduces late spans at the cost of higher memory. Increasing decision cache sizes preserves decisions for late spans after trace data has been freed. Monitor both rather than tuning only one parameter.

## 10. Sampling Strategy and Decision Timing

In current processor versions, `trace-complete` is the default sampling strategy. The processor evaluates accumulated trace data on a timer after `decision_wait`; some versions also support `decision_wait_after_root_received` to shorten waiting once the root span arrives.

Another strategy is `span-ingest`, which evaluates each span batch upon receipt. Terminal outcomes can be finalized early; undecided traces are finalized during cleanup without re-evaluating the entire trace like `trace-complete`. This strategy does not support stateful policies and rejects incompatible policies; use it only after checking the supported policy list for your exact version.

Do not enable early decision modes purely to lower latency without measuring child span arrival times. The root span may arrive first while downstream spans are still executing.

## 11. Shutdown, Restart, and Durability

The tail sampler holds pending traces in memory. When the Collector stops or restarts:

- Already-decided and exported traces may have already left the pipeline.
- Pending traces may be evaluated from partial received data or discarded depending on configuration and shutdown timing.
- A process crash loses all pending traces in memory.

`drop_pending_traces_on_shutdown` configures whether pending traces are discarded on shutdown rather than evaluated over partial data. Check semantics for your deployed version and design graceful termination/drain appropriately.

Some versions offer a `tail_storage` extension behind a feature gate. This is version- and implementation-dependent; do not assume it is enabled by default or provides durability equivalent to a full persistent store. Even with storage, Trace ID routing and cross-gateway consistency still require design.

## 12. Monitoring the Tail Sampler

Do not monitor only the percentage of kept traces. Monitor whether buffers have capacity, timers keep up, and late spans occur frequently.

Internal metrics potentially exposed by the tail sampling processor include:

| Metric | Meaning | How to use |
|---|---|---|
| `otelcol_processor_tail_sampling_new_trace_id_received` | Count of new Trace IDs received. | Track incoming trace rate and bursts. |
| `otelcol_processor_tail_sampling_sampling_trace_dropped_too_early` | Traces evicted from buffer before being sampled. | Alert on overflow/capacity shortage; raise `num_traces` or lower `decision_wait` after measuring. |
| `otelcol_processor_tail_sampling_sampling_trace_removal_age` | Age of traces when removed from buffer. | Compare against `decision_wait` to detect early eviction risk. |
| `otelcol_processor_tail_sampling_sampling_decision_timer_latency` | Processing duration of one timer/decision tick. | Check whether the processor falls behind trace arrival rate. |
| `otelcol_processor_tail_sampling_sampling_late_span_age` | Delay of spans arriving after decision. | Evaluate wait window and decision cache sizing. |
| `otelcol_processor_tail_sampling_global_count_traces_sampled` | Total traces kept/dropped by outcome. | Compute actual sampling rate. |
| `otelcol_processor_tail_sampling_count_traces_sampled` | Outcomes broken down by policy. | See which policies select the most traces. |

Metric names, stability, and feature gates can change across Collector versions. Inspect internal telemetry in your exact distribution. Some span/byte statistics require enabling alpha feature gates.

### 12.1. Metrics to Alert On

- `sampling_trace_dropped_too_early` rising continuously or non-zero during peak hours.
- Decision timer latency rising close to the wait interval.
- High percentiles of late span age approaching or exceeding `decision_wait`.
- Pending trace count surging while memory limiter repeatedly applies backpressure.
- Sudden spikes/drops in sampled ratio compared to expected policy behavior.
- Increasing exporter queues, retries, or backend rejections downstream of the tail sampler.

If `sampling_trace_dropped_too_early` rises, increasing `num_traces` can help but raises memory usage. Lowering `decision_wait` also reduces pending traces but risks incomplete traces. Cross-check both against late-span metrics and memory headroom.

## 13. Testing Policies and Trace Completeness

Test tail sampling using deterministic structured traces rather than random traffic alone.

### 13.1. Basic Test Suite

| Scenario | Test data | Expected outcome |
|---|---|---|
| Normal trace | OK spans, low duration, non-critical. | Kept only per baseline probability/rate. |
| Error trace | One child span with `ERROR` status. | Kept by status policy. |
| Slow trace | Root/child spans producing total duration above threshold. | Kept by latency policy. |
| Health check | Route matching drop policy. | Dropped even if baseline policy might select it. |
| Critical trace | Carries business attribute `app.operation.tier=critical`. | Kept by attribute policy. |
| Distributed trace | Spans from multiple services sharing Trace ID. | All spans reach the same gateway and are decided together. |
| Late span | Child span arrives after decision. | Follows decision cache while Trace ID remains cached. |
| Overflow | Generate new traces exceeding `num_traces`. | Observe configured block/evict behavior and internal metrics. |
| Shutdown | Stop Collector while traces remain pending. | Matches `drop_pending_traces_on_shutdown` and graceful drain. |

### 13.2. Verifying Trace ID and Parent Relationships

Send a request spanning at least two services and check the backend:

- All spans of the request share the same Trace ID.
- Parent/child spans carry accurate Parent Span IDs.
- Downstream error spans appear inside kept traces.
- No Trace ID is decided twice by two different gateways.
- Resource attributes and service identities remain intact after the processor.

### 13.3. Verifying Policies with Real Data

Attributes from Java Agent/Spring Boot instrumentation depend on framework and version. Before referencing `http.route`, `service.name`, `app.operation.tier`, or status attributes in policies, inspect real OTLP spans to confirm keys, types, and placement (Resource vs. Span attributes).

Do not write policies by guessing keys from endpoint names. One wrong key can prevent a policy from ever matching, skewing actual sampling rates away from the design.

## 14. Safe Rollout Process

1. **Inventory trace volume.** Measure new traces/sec, spans/trace, span sizes, and completion-time distribution.
2. **Define traces to keep.** Document error, latency, critical-operation, baseline, and exclusion rules.
3. **Prevent upstream head-drops.** Verify samplers in Java SDK/Agent and upstream services.
4. **Verify propagation.** Check W3C `traceparent`, Trace IDs, and parent relationships across services.
5. **Select topology.** Single well-provisioned gateway or agent-to-gateway with Trace ID routing.
6. **Configure processors.** Put `memory_limiter` first, metadata enrichment before tail sampler, and batch/exporters after.
7. **Estimate memory.** Start from trace rate × decision wait, then measure under realistic load.
8. **Size decision caches.** Base on observed late-span rates and ages.
9. **Run a canary.** Compare kept error/latency rates, trace completeness, memory, and dropped-too-early counts.
10. **Scale carefully.** Test Trace ID affinity across rollouts, scale-outs, and backend membership changes.
11. **Set alerts.** Monitor overflow, timer latency, late spans, exporter queues, and memory.
12. **Version policies.** Store configurations and rationale for each policy to compare pre/post-change outcomes.

## 15. Common Errors

| Symptom | Possible cause | Remediation |
|---|---|---|
| Error traces not kept | Error span was head-sampled before Collector, wrong status attribute, or wrong policy key. | Check SDK sampler, OTLP spans, and `status_code` policy. |
| Traces have only partial spans | Round-robin scattered the same Trace ID across Collectors or spans arrived after decision. | Route by Trace ID; tune `decision_wait` and caches. |
| Slow traces dropped | `decision_wait` too short or spans had not arrived when timer fired. | Measure late span age and raise wait window appropriately. |
| High memory usage | High trace rate/bursts, high span count per trace, large payloads, or long decision wait. | Tune `num_traces`, wait time, trace size limits, and gateway resources. |
| `sampling_trace_dropped_too_early` rising | Buffer full, traces evicted before decision. | Increase capacity or shorten wait after checking memory headroom. |
| More traces kept than expected | Multiple OR policies matching or wrong key on drop policy. | Inspect per-policy decision metrics and use explicit `and`/`drop`. |
| Traces dropped despite keep policy | `drop` policy matched and took precedence. | Review drop conditions and policy precedence. |
| Late spans create conflicting decisions | Decision cache disabled/too small or already evicted Trace ID. | Size caches for late-span volume and verify routing. |
| Kubernetes metadata missing | `k8sattributes` ran after tail sampler. | Move context-dependent processors ahead of tail sampler. |
| Traces fragment after scale-out | Ring/backend membership shifted mid-trace. | Stabilize routing, control rollouts, and test sticky routing. |
| Backend missing kept traces | Exporter queue, retry, TLS, or backend failed downstream of tail sampler. | Monitor exporters separately; tail sampling only decides keep/drop, not backend delivery. |

## 16. Common Misconceptions

- **Tail sampling can recover spans dropped by the SDK.** It only evaluates data that reaches the Collector.
- **Sharing one Trace ID is enough.** All spans must also route to the same tail-sampling instance within the processing window.
- **`decision_wait` guarantees complete traces.** It only sets a wait limit; late spans can still occur.
- **Sampling 5% only requires buffering 5% of traffic.** The tail sampler must still inspect incoming traces before deciding.
- **`groupbytrace` is required before `tail_sampling`.** The tail sampling processor groups spans by Trace ID itself.
- **Gateways can scale via round-robin.** Tail sampling requires Trace ID affinity.
- **Decision cache stores full traces.** The cache stores only decisions per Trace ID, not span payloads.
- **`status_code` policy equals sampled flag.** `status_code` filters by span status; `trace_flags` inspects the context sampled flag.
- **Collector keeping a trace guarantees backend receipt.** Exporters, networks, and backends can still fail after sampling.
- **Tail sampling applies to metrics and logs.** This processor handles traces; metrics and logs need their own pipelines and policies.

## 17. Self-Assessment Checklist

- [ ] I can explain the difference between head sampling and tail sampling.
- [ ] I know the SDK must not pre-drop spans needed for tail sampler evaluation.
- [ ] I verified spans in a trace share a Trace ID and valid parent relationships.
- [ ] I route all spans of a trace to the same Collector instance.
- [ ] I choose `decision_wait` based on completion time and span arrival lag.
- [ ] I estimate `num_traces` from trace rate, wait window, and bursts.
- [ ] I understand status, latency, attribute, probabilistic, rate-limiting, and drop policies.
- [ ] I know `drop` can discard a trace even if another policy selects keep.
- [ ] I place processors needing Resource/context ahead of `tail_sampling`.
- [ ] I configure decision caches for late-arriving spans.
- [ ] I test overflow, shutdown, restart, and gateway scale-out.
- [ ] I monitor dropped-too-early, timer latency, late span age, and memory.

## Conclusion

Tail sampling enables keeping traces based on errors, latency, business attributes, or budgets rather than sampling solely when a request starts. In return, the Collector must hold state by Trace ID, wait for spans to arrive, and provision enough memory for all incoming traffic during the decision window. The foremost requirement is that every span of a trace reaches the same tail-sampling instance; when scaling gateways, route by Trace ID using a load-balancing exporter. Coordinate SDK sampling, Context propagation, `decision_wait`, buffer capacity, decision caches, and processor ordering, and verify with multi-service traces and internal metrics before rolling policies into production.

## References

- [OpenTelemetry Collector Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [OpenTelemetry Collector: Agent-to-Gateway Deployment Pattern](https://opentelemetry.io/docs/collector/deploy/other/agent-to-gateway/)
- [OpenTelemetry Collector Load Balancing Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
