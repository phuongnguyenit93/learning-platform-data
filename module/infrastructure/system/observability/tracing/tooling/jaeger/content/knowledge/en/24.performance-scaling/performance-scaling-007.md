# Memory Limits When Processing Large Traces or Tail Sampling

## Objectives

A distributed trace can contain dozens or thousands of spans, each carrying attributes, events, links, and resource metadata. When processing large traces or using tail sampling, the Collector must buffer data in memory long enough to assemble spans belonging to the same trace and decide whether to keep or drop the trace. If concurrent traces, span size, or wait times grow beyond estimates, memory can spike rapidly, causing continuous GC, full queues, `OOMKilled` events, or lost traces.

Jaeger v2 is a distributed tracing backend built on the OpenTelemetry Collector. Tail sampling is typically performed in a Collector gateway using the `tail_sampling` processor before traces are forwarded to Jaeger. Distinguish this from SDK head sampling: head sampling decides early when a span is created, whereas tail sampling waits for trace data to arrive at the Collector before deciding. Jaeger storage only stores data sent to it; it cannot recover spans already dropped by the SDK or tail sampler.

This lesson focuses on:

- Estimating active trace counts and memory required for tail sampling.
- Balancing `decision_wait`, `num_traces`, and `expected_new_traces_per_sec`.
- Bounding memory with `memory_limiter`, queues, and Kubernetes resource limits.
- Routing all spans of a Trace ID to the same tail sampler.
- Handling large traces, heavy-payload spans, and late-arriving spans.
- Scaling, rolling out, and restarting Collectors without losing traces awaiting decisions.
- Monitoring signs of memory pressure, sampling drops, and queue backlogs.

## How Does Tail Sampling Hold Data in Memory?

Tail sampling needs to observe a trace's spans before deciding. When the first span of a Trace ID arrives, the processor allocates state for that trace and buffers subsequent spans in memory. After `decision_wait`, the processor evaluates configured policies and forwards selected traces to the exporter or drops traces per the decision.

```mermaid
flowchart LR
    A[SDK / Agent] --> B[OTLP Receiver]
    B --> C[Memory Limiter]
    C --> D[Tail Sampling]
    D -->|Selected| E[Batch / Exporter]
    D -->|Not selected| F[Intentional Drop]
    E --> G[Jaeger v2]
    G --> H[(Trace Storage)]
```

Each trace awaiting a decision consumes memory proportional to span count, attribute/event size, internal data structures, and processor overhead. Beyond the trace buffer, the process also uses memory for receivers, exporter queues, batches, caches, runtime, goroutines, and network buffers.

Three tail sampler parameters to understand:

| Parameter | Role | Memory impact |
|---|---|---|
| `decision_wait` | Wait time collecting spans before deciding | Longer waits increase concurrent trace count |
| `num_traces` | Maximum trace capacity managed by the processor | Higher capacity retains more traces but requires more memory |
| `expected_new_traces_per_sec` | Estimated rate of new traces for sizing internal structures | A sizing/hint parameter, not a rate limit or hard cap |

`num_traces` counts traces, not spans, and does not limit bytes. Two traces occupying one slot each can differ drastically in memory if one has 5 spans and the other has 2,000 spans with many events. Therefore, you cannot pick `num_traces` solely from traces/second while ignoring trace size.

## Estimating Active Trace Count

An initial estimate for concurrently held traces is:

```text
active_traces ≈ new_traces_per_second × decision_wait_seconds
```

This is an average estimate. For production sizing, use peak new trace rate plus headroom for bursts, distribution skew, and late-arriving spans. New trace count is distinct Trace IDs starting per second, not spans/second.

Example:

- Peak of 6,000 new traces per second.
- `decision_wait` is 8 seconds.
- Estimated active traces: 6,000 × 8 = 48,000 traces.
- Adding 25% headroom gives an initial capacity of around 60,000 traces.

This figure is only a starting point. If traces frequently outlast the wait window or concurrent bursts occur, measure actual active traces and adjust.

### Estimating Memory

You can use an approximate model:

```text
tail_sampling_memory ≈
    active_traces × average_in_memory_bytes_per_trace
    + decision_cache_memory
    + receiver_and_exporter_queues
    + runtime_and_other_overhead
```

Illustrative example:

- 48,000 active traces.
- Average in-memory size of 20 KiB/trace.
- Trace buffer portion is roughly 960,000 KiB, or about 938 MiB.
- Excludes decision cache, queues, batches, Go runtime, GC headroom, and unusually large traces.

With overhead and other buffers taking considerable room, the container may need several GiB. Do not use this average calculation as the final production limit; measure working set under representative load, including p95/p99 trace sizes and bursts.

### Measuring Actual Trace Size

Trace size grows with:

- Number of spans in the trace.
- Count and length of attribute values.
- Number of span events and event attributes.
- Number of links and accompanying metadata.
- Repeated resource attributes or attributes retained in object graphs.
- Payload size before/after decoding and in-processor representation.

A trace with few spans but large stack traces, SQL statements, or JSON payloads can still consume heavy memory. Do not attach sensitive data to spans just for easier debugging; use attribute allowlists and length limits.

## Choosing `decision_wait`

`decision_wait` governs how long the tail sampler waits from receiving a trace's first span before evaluating policies. Longer waits capture more spans, especially when services have latency or emit spans asynchronously. In exchange, more traces stay in memory concurrently and traces are forwarded only after the wait expires.

| `decision_wait` | Benefit | Cost/risk |
|---|---|---|
| Short | Lowers memory and decision latency | May decide before error spans or final spans arrive |
| Medium | Balances completeness and memory | Requires measuring actual span arrival spread |
| Long | Allows more time to collect late spans | Increases active traces, memory, and ingest-to-storage latency |

Pick a value based on p95/p99 trace completion time and service export delays. If traces typically last 3 seconds with spans arriving up to 7 seconds late, setting 2 seconds makes the tail sampler decide prematurely. Conversely, setting 60 seconds in a system seeing thousands of new traces per second inflates the active trace buffer enormously.

`decision_wait` is neither an HTTP request timeout nor a storage write timeout. It is how long the processor holds a trace before making a sampling decision.

## Choosing `num_traces` and `expected_new_traces_per_sec`

Tail sampling configuration example:

```yaml
processors:
  tail_sampling:
    decision_wait: 8s
    num_traces: 60000
    expected_new_traces_per_sec: 6000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
```

This example is for an OpenTelemetry Collector build containing the `tail_sampling` processor. The illustrative policies keep error traces, slow traces, and a random baseline percentage; with multiple policies, a trace matching any policy can be retained per the processor's combination semantics. Verify policy semantics and schema for the exact version running. Jaeger v2 builds on the Collector framework, but do not assume every binary or custom distribution packages every Contrib processor. If your Jaeger image lacks `tail_sampling`, run an appropriate OTel Collector gateway in front of Jaeger and export OTLP to Jaeger v2.

### `num_traces` Is Capacity, Not a Sampling Rate

`num_traces` bounds the concurrent traces managed by the processor. Setting it below actual trace counts within the `decision_wait` window prevents the processor from retaining full trace state; the result may be incomplete sampling decisions or dropped traces depending on processor/version behavior. Do not use `num_traces` to control sampling rates.

Choose capacity above peak active trace estimates with headroom. Then inspect memory usage; if memory exceeds budget, reduce `decision_wait`, shrink payloads, or shard load instead of blindly raising `num_traces`.

### `expected_new_traces_per_sec` Is a Sizing Hint

This parameter describes expected new trace arrival rate so the processor can pre-size internal data structures. It neither rate-limits ingest nor replaces `num_traces`. Setting it far below peak forces the processor to resize internal structures under load; setting it far too high allocates unnecessary memory. Use measured new traces/second rather than spans/second.

## Keeping Decisions Consistent for Late Spans

A trace may continue emitting spans after the tail sampler has made a decision. `decision_cache` stores sampled or non-sampled decisions so late-arriving spans are handled consistently rather than evaluated as an entirely new trace.

Example:

```yaml
processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 80000
    expected_new_traces_per_sec: 7000
    decision_cache:
      sampled_cache_size: 50000
      non_sampled_cache_size: 50000
    policies:
      - name: errors
        type: status_code
        status_code:
          status_codes: [ERROR]
```

The decision cache stores decisions by Trace ID only; it does not retain full trace spans indefinitely. Larger caches use more memory. Overly small caches cause late spans arriving after cache eviction to lose the prior decision. Size caches according to the late-span window, trace rate, and memory budget.

You cannot fix all late spans merely by enlarging caches. If spans arrive long after the wait window, improve propagation, clock synchronization, exporter retries, and inter-service latency.

## Routing All Spans of a Trace to the Same Sampler

Tail sampling is stateful by Trace ID. If a trace's first span lands on sampler A while its error span lands on sampler B, each sampler sees only a fragment and may reach different decisions. That causes incomplete traces, policy misses, or inconsistent data.

With multiple sampler replicas, trace-aware routing is mandatory: every span sharing a Trace ID must go to the same instance. A common pattern places an OpenTelemetry Collector gateway in front using the load-balancing exporter with `routing_key: traceID`:

```yaml
exporters:
  loadbalancing:
    routing_key: traceID
    protocol:
      otlp:
        tls:
          insecure: true
    resolver:
      dns:
        hostname: tail-sampler-headless.observability.svc.cluster.local
        port: 4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing]
```

This is an example for a Collector gateway; adapt the resolver, TLS, and component versions. Destination tail sampler instances must run identical policies and compatible configurations. `routing_key: traceID` selects targets by Trace ID; do not use `service` or `random` keys for pipelines that must assemble complete traces.

If using Kafka as a buffer, ensure partitioning and consumer assignment also preserve Trace-ID affinity. Using a Kafka topic alone does not automatically guarantee all spans of a trace hit the same tail sampler. Verify producer keying/partitioning strategies and how consumer groups assign partitions.

### Scaling Samplers and Membership Changes

The load-balancing exporter typically uses consistent hashing or resolver logic to map Trace IDs to endpoints. Adding or removing replicas alters the mapping. Traces sitting in an old sampler's memory may stop receiving subsequent spans at that same instance if the routing table shifts mid-trace.

Therefore:

- Avoid HPA scaling sampler counts up and down rapidly on short fluctuations.
- Use controlled rollouts with drain durations aligned to `decision_wait` and late-span windows.
- Keep resolvers stable; avoid churning endpoint lists frequently.
- Monitor active traces and pending decisions before terminating Pods.
- Test rebalancing during sampler scale-up/scale-down.
- Accept that tail-sampler in-memory state does not automatically migrate to new replicas.

## Memory Limiter and Backpressure

The `memory_limiter` processor helps the Collector temporarily reject data when memory crosses a soft threshold and trigger GC as needed. Place the limiter before `tail_sampling` to bound memory before the processor buffers traces:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 3500
    spike_limit_mib: 500
  tail_sampling:
    decision_wait: 8s
    num_traces: 60000
    expected_new_traces_per_sec: 6000
    policies:
      - name: errors
        type: status_code
        status_code:
          status_codes: [ERROR]
```

The example sets a 3,500 MiB hard limit and 500 MiB spike allowance, yielding roughly a 3,000 MiB soft limit. These numbers are illustrative only. Set `limit_mib` below the Kubernetes memory limit to leave room for runtime overhead, queues, and memory outside processor tracking.

When crossing the soft limit, the memory limiter returns retryable errors upstream to apply backpressure; at the hard limit, the processor can trigger GC and keep rejecting data. Upstream senders/agents need sufficient retries and buffers to absorb rejected batches. If upstream does not retry or its buffer fills too, traces can still be lost. The memory limiter is not a storage layer and does not guarantee durability.

### Processor Ordering

A tail-sampling pipeline can be structured as:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/jaeger]
```

The memory limiter sits before tail sampling to reduce the risk of buffered traces breaching the memory budget. Batching typically sits after tail sampling to group selected traces before export. Do not place a Batch Processor before the tail sampler merely to reduce request counts if doing so extends how long spans sit in memory or complicates backpressure control. Verify pipeline semantics and delivery guarantees per component/version.

## Limiting Trace Size and Span Payloads

Tail sampling can only decide on the data it receives. If traces carry oversized payloads, shrink them at the source:

- Emit only attributes useful for investigations.
- Do not record raw request/response bodies, SQL parameters, tokens, or secrets.
- Limit events and links per span at the SDK where possible.
- Set attribute value length limits in the SDK.
- Use allowlists/redaction for HTTP headers and database attributes.
- Strip redundant or unnecessary metadata at the Collector.
- Avoid attaching large JSON objects as string attributes.

OpenTelemetry SDK Span Limits can bound attribute counts, events, links, and attribute value lengths. Set these limits at instrumentation/SDK level so oversized payloads are never created in the first place. Collector transform/filter processors can strip or scrub attributes before storage, but if a tail sampling policy depends on an attribute, keep it until the decision finishes.

### Attribute Processing Order

If a tail sampling policy evaluates `http.response.status_code`, `error.type`, or a business attribute, do not delete that attribute before the tail sampler. Instead:

1. Redact secrets immediately upon ingest so sensitive data is never held.
2. Keep attributes needed by sampling policies.
3. Evaluate the sampling decision.
4. Strip or trim attributes unnecessary for query/storage in a post-sampling processor.

Do not use post-sampling transforms to remove information that policies require before deciding.

## Coordinating Head Sampling and Tail Sampling

Head sampling decides at the SDK when a trace starts, usually via parent-based or probabilistic policies. Tail sampling decides at the Collector after receiving spans across a time window.

| Mechanism | Decision timing | Data visible to processor | Memory impact |
|---|---|---|---|
| Head sampling | At SDK/span creation | Only traces/spans recorded and exported by SDK | Reduces transmitted volume early |
| Tail sampling | After Collector receives spans and waits `decision_wait` | Spans forwarded to the tail sampler | Must hold trace state in memory |

If SDK head sampling drops a trace before export, the tail sampler cannot recover it. When you want tail sampling to select error/slow traces, configure upstream SDKs/agents to send all candidate traces—typically using an appropriate sampler such as always-on or parent-based at 100% within that pipeline's scope. That increases ingest bandwidth and memory, requiring matching capacity.

Do not confuse Jaeger remote sampling strategies with tail sampling. Remote sampling supplies sampling strategies to SDKs and normally decides before spans are exported; tail sampling is stateful processing at the Collector after traces arrive.

## Kubernetes Resource Limits and Scaling

A tail sampler is a memory-intensive workload. Requests/limits must reflect peak active traces, trace size, caches, and queues—not average CPU alone.

Example Deployment for a tail-sampling gateway:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tail-sampler
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: tail-sampler
  template:
    metadata:
      labels:
        app: tail-sampler
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: otel-collector
          image: otel/opentelemetry-collector-contrib:<pinned-version>
          args: ["--config=/etc/otel/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
          resources:
            requests:
              cpu: "1"
              memory: 4Gi
            limits:
              cpu: "2"
              memory: 5Gi
```

This is a structural example; choose a pinned image version and ensure the image includes `tail_sampling`, `memory_limiter`, and required exporters. If running a Jaeger v2 binary as the sampler, verify the build includes the exact processor. With multiple sampler replicas, expose them via service/discovery compatible with trace-aware routing; do not send directly to a random ClusterIP while ignoring affinity requirements.

### Avoiding OOM During Rolling Updates

When a Pod terminates, traces waiting inside the tail sampler sit mainly in process memory. Restarts can drop undecided or unexported traces. Exporter-side persistent queues generally persist batches only after the processor decides; they do not automatically persist active trace state inside the tail sampler.

To reduce risk:

- Set `terminationGracePeriodSeconds` long enough for `decision_wait`, export timeouts, and draining.
- Stop accepting new traces before stopping the sampler if the architecture permits.
- Keep routing to old samplers stable during the drain phase.
- Wait for active traces to drop or the decision window to elapse before terminating.
- Use PodDisruptionBudgets and appropriate rollout `maxUnavailable` settings.
- Test restarts/rollouts while long traces and peak traffic are in flight.
- Use an upstream durable buffer if high recovery guarantees are required, ensuring trace-aware partitioning on that buffer.

Increasing termination grace period offers no guarantee if the process is OOM-killed or a node fails abruptly. For tail sampling, memory headroom and preventing OOM matter more than merely extending shutdown windows.

## Monitoring Memory and Tail-Sampling Health

Monitoring tail sampling requires combining process metrics, processor metrics, and end-to-end signals:

| Signal | Meaning | Alert when |
|---|---|---|
| Process memory/working set | Total Collector memory | Approaching soft/hard memory limits |
| GC frequency/pause | Runtime pressure | Continuous GC and rising latency |
| Active traces | Traces awaiting decision | Approaching `num_traces` capacity |
| Sampled/not-sampled decisions | Policy outcomes | Ratios shift abnormally or error traces drop |
| Decision latency | Time from trace receipt to decision | Exceeds expected `decision_wait` |
| Late spans/cache behavior | Spans arriving post-decision | Late spans or cache misses rise |
| Receiver refused spans | Backpressure from memory limiter | Sustained rise or upstream retries fall behind |
| Exporter queue size/capacity | Data waiting to ship to Jaeger | Queue nears capacity |
| OOM/restarts | Process killed or restarted | Any `OOMKilled` on tail sampler |

Exact metric names depend on Collector and processor versions. Check the telemetry endpoint of your exact binary instead of copying metric names from another release. Use histograms and counters to distinguish normal traffic growth from an overloaded processor.

Specifically, verify the retention rate of error traces in Jaeger using intentional synthetic traces. A tail sampler can still report health 200 while active trace capacity is full or policies fail to retain error traces as intended.

## Sizing and Tuning Workflow

1. Measure average distinct trace rate, peak rate, and burst duration.
2. Measure p50/p95/p99 spans per trace and in-memory span/trace size.
3. Measure span arrival delay at the sampler and trace completion duration.
4. Choose `decision_wait` from p99 span arrival plus reasonable headroom.
5. Estimate active traces as peak trace rate × decision window.
6. Set `num_traces` above the estimate with burst headroom, then verify actual memory.
7. Set `expected_new_traces_per_sec` from measured new trace rate.
8. Size decision caches according to late-span ratio and memory budget.
9. Configure `memory_limiter` before the tail sampler and set Kubernetes limits above the hard threshold.
10. Ensure trace-aware routing to the right sampler replica.
11. Run load tests featuring large traces, late spans, and storage faults.
12. Scale samplers by active traces/memory/CPU while avoiding frequent rebalances.
13. Test rollouts/restarts while the active trace buffer holds live data.
14. Reconcile expected error/slow traces against actual traces in Jaeger.

Change only one group of parameters at a time. When lowering `decision_wait`, verify completeness; when raising `num_traces`, verify memory; when scaling replicas, verify partition/routing affinity and storage capacity.

## Troubleshooting

| Symptom | Possible cause | Check/remediation |
|---|---|---|
| Tail sampler `OOMKilled` | `num_traces`, `decision_wait`, or trace payloads too large | Shrink active trace window/payloads, shard scale, add measured memory |
| Active traces hit `num_traces` | Capacity below peak trace rate × decision window | Recalculate peak distinct traces/s and headroom |
| Error traces missing | Wrong policy, error attribute never reaches sampler, or SDK head sampling dropped them | Check policy, span status/tags, and SDK sampler |
| Traces have only partial spans | Spans of same Trace ID hit different samplers or decision fires too early | Check trace-aware routing and `decision_wait` |
| Late spans handled inconsistently | Decision cache too small or spans arrive too late | Check late-span distribution and cache sizing |
| Memory climbs despite flat trace rate | Traces larger than expected, growing queues/caches, or memory leak | Measure span counts, payload size, caches, and exporter queues |
| Continuous GC, falling throughput | Heap near limit with too many active traces | Trim payloads, tune wait/capacity, and scale samplers |
| Memory limiter rejects data | Process exceeds soft limit | Check peaks, upstream retries, and limiter thresholds |
| Replicas increased yet traces still miss spans | Load balancing ignores Trace ID or rebalances mid-trace | Use `routing_key: traceID`, inspect resolver/membership churn |
| Rolling update drops waiting traces | Tail sampler in-memory state destroyed | Drain before terminating, curb disruptions, use durable upstream buffer |
| Jaeger receives fewer traces than expected | Tail policy drops traces or exporter queue/retry fails | Compare sampled decisions, exporter errors, and canary traces |
| Query shows traces missing needed attributes | Transform/filter deletes attributes prior to sampling or export | Preserve policy attributes until post-decision; inspect pipeline order |

Isolation workflow:

1. Determine whether missing spans stem from SDK head sampling, routing, or tail policy.
2. Inspect memory working set, active traces, `num_traces`, and GC.
3. Compare `decision_wait` against p99 span arrival.
4. Confirm all spans sharing a Trace ID route to the same sampler.
5. Check memory limiter refusals, upstream retries, and queue capacity.
6. Check late-span decision cache and processor logs.
7. Check exporter queues, Jaeger ingest, and storage write errors.
8. Cross-check synthetic error/slow canary traces against expected policy outcomes.

## Guided Practice

### Exercise 1: Estimating Memory for Tail Sampling

1. Measure distinct trace rate during peak hours.
2. Select `decision_wait` based on p99 trace completion time.
3. Calculate active traces and choose `num_traces` with headroom.
4. Measure p95/p99 trace size and estimate buffer memory.
5. Compare against the Kubernetes memory limit and configure the memory limiter.

### Exercise 2: Policy to Retain Error and Slow Traces

1. Configure `ERROR` status code and latency threshold policies.
2. Send controlled success, error, and slow traces.
3. Verify traces are retained in Jaeger per policy.
4. Vary `decision_wait` and observe late spans.
5. Confirm upstream head sampling does not drop traces before the tail sampler.

### Exercise 3: Verifying Trace Affinity

1. Run two tail sampler replicas.
2. Configure a `loadbalancing` exporter with `routing_key: traceID` at the gateway.
3. Send multiple spans belonging to the same Trace ID across multiple Collector instances.
4. Verify all spans of that trace arrive at the same sampler.
5. Scale replicas in staging and observe rebalance effects on active traces.

### Exercise 4: Simulating Memory Pressure and Restarts

1. Generate large traces with many spans/events in a test environment.
2. Monitor active traces, memory, and GC.
3. Lower `num_traces` or raise `decision_wait` step by step to observe pressure.
4. Trigger the memory limiter and confirm upstream sees backpressure/retries.
5. Perform a rolling restart with traces waiting in flight and note durability limits.
6. Tune draining and rollouts to minimize dropped traces.

Never trigger OOM or restart storms in production to run exercises.

## Production Checklist

- [ ] Tail sampling runs in a Collector gateway with a version-verified supported component.
- [ ] SDK head sampling does not discard traces that need tail-sampler evaluation.
- [ ] `decision_wait` is derived from p99 span arrival and trace completion time.
- [ ] `num_traces` is sized for peak distinct traces/s × decision window with headroom.
- [ ] `expected_new_traces_per_sec` is based on trace rate, not span rate.
- [ ] P95/p99 trace size and span payloads have been measured.
- [ ] Decision cache is sized for late-span behavior and memory budget.
- [ ] Every span with the same Trace ID reaches the same sampler replica.
- [ ] Resolver/load balancing and scaling events do not unexpectedly break trace affinity.
- [ ] `memory_limiter` sits before `tail_sampling`.
- [ ] Kubernetes memory limit leaves headroom above the limiter's hard threshold.
- [ ] Batch/queue/fetch buffers are included in the total memory budget.
- [ ] Attributes required by sampling policies are preserved until decision completion.
- [ ] Secrets, tokens, and sensitive payloads are stripped/redacted before storing traces.
- [ ] Metrics exist for active traces, decisions, memory, GC, refused spans, and exporter queues.
- [ ] Synthetic error/slow traces verify policy behavior continuously.
- [ ] Rolling updates have an appropriate drain strategy and PDB.
- [ ] OOM, late spans, rebalancing, and restarts have been tested in staging.

## Key Principles to Remember

Tail sampling buffers trace spans in memory until `decision_wait` elapses; concurrent traces equal roughly new trace rate multiplied by wait time. `num_traces` is a trace-count capacity, not a byte cap, and `expected_new_traces_per_sec` is a sizing hint. Keep all spans sharing a Trace ID on one sampler, place `memory_limiter` before the tail sampler, and bound payloads and queues. Head sampling can drop data before the tail sampler sees it; restarts can lose active in-memory trace state. Sizing must rely on peak trace rate, p95/p99 trace size, late spans, and rollout behavior.

## References

- [OpenTelemetry Collector Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor) — `decision_wait`, `num_traces`, expected trace rate, policies, and decision cache.
- [OpenTelemetry Collector Memory Limiter Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/memorylimiterprocessor) — soft/hard memory limits, spike allowance, and backpressure.
- [OpenTelemetry Collector Load Balancing Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter) — Trace-ID routing to preserve trace affinity.
- [OpenTelemetry Collector Resiliency](https://opentelemetry.io/docs/collector/resiliency/) — queues, retries, backpressure, and durability.
- [OpenTelemetry Trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/) — sampling, span limits, and SDK behavior.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — component pipelines, receivers, processors, and exporters in Jaeger v2.
- [Jaeger Sampling](https://www.jaegertracing.io/docs/2.23/sampling/) — sampling strategies and distinguishing SDK sampling from collector-side processing.
