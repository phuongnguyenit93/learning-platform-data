# Late Spans, Wait Windows, and Memory Limits in Sampling

Tail sampling lets you decide whether to keep or drop a trace after the Collector has received its spans. This enables prioritizing traces with errors, long execution times, or critical service ownership rather than randomly selecting a fixed percentage of requests right at the SDK. In return, the Collector must hold spans in memory while waiting for more data. If the wait window is too short, some spans will not arrive before the decision is made; if the wait window or pending trace count is too large, memory usage can surge sharply.

In a Jaeger v2 architecture, tail sampling can be configured in Jaeger v2's Collector pipeline if your distribution includes the processor, or placed in a Collector gateway in front of Jaeger v2. Understand three core limits: `decision_wait` governs how long to wait to gather spans, `num_traces` caps how many traces are held awaiting a decision, and the memory limiter protects the process against memory pressure. These values must be chosen together based on trace rate, request duration, network latency, and actual span sizes.

## 1. Why Must Tail Sampling Wait for Spans?

A distributed trace can span many services and processes. The root span is created at the first service; subsequent services create child spans upon receiving context. These spans do not necessarily reach the Collector simultaneously or in strict chronological order. A downstream service may process slowly, send batches late, or suffer temporary connectivity hiccups. Thus, when the Collector receives the first span, the trace may still be incomplete.

Example request traversing three services:

```mermaid
sequenceDiagram
    participant A as Checkout
    participant B as Payment
    participant C as Inventory
    participant T as Tail sampler
    A->>B: Call payment
    B->>C: Check inventory
    C-->>B: Span finishes early
    B-->>A: Payment slow
    A->>T: Checkout span arrives
    C->>T: Inventory span arrives
    B->>T: Payment span arrives late
    Note over T: Wait for enough data before deciding
```

If the sampler decided immediately upon receiving the checkout span, it might not yet know that payment failed or took too long. Tail sampling temporarily retains the trace to evaluate policies against data received during the wait window.

Head sampling works differently: the SDK decides when the trace starts, before knowing the final outcome. Head sampling reduces Collector traffic and memory, yet cannot selectively capture traces only identified as error-prone or slow after completion. Tail sampling fits when decisions depend on final status or duration, though it requires the Collector to receive enough spans and hold enough resources to wait.

## 2. Late Spans and Their Impact on Decisions

Spans can arrive late for many reasons:

- A downstream service takes longer to process than other services.
- SDKs export in batches or flush periodically, leaving finished spans buffered before transmission.
- Networks, proxies, service meshes, or upstream Collectors add propagation delay.
- A trace crosses multiple Collectors or nodes with uneven load.
- Export retries after failures deliver some spans to the sampler after others.
- Asynchronous jobs or message consumers finish after the initial request.

`decision_wait` is how long tail sampling waits for additional spans of a trace before evaluating policies. If the wait window is shorter than the real arrival delay of critical spans, the sampler may decide on an incomplete trace. For example, a policy keeping error traces will miss an error if the error-reporting span arrives only after the sampler already dropped the trace.

Distinguish two cases:

1. **Spans arriving within the wait window:** spans are appended to the trace buffered in memory and participate in the final decision.
2. **Spans arriving after a decision has been made:** the sampler needs to know whether that trace was kept or dropped to handle late spans consistently. Some tail sampling processor versions support a decision cache for finalized decisions; if the cache is absent, evicted, or unconfigured, a late span may be treated as a new incomplete trace and yield unintended results.

The decision cache typically has regions for sampled and non-sampled decisions. When a late span arrives carrying a trace ID whose decision remains in the cache, the processor can reapply that decision instead of evaluating it as a brand-new trace. Cache size must accommodate trace volume and the timeframe over which spans might arrive late. The cache does not replace `decision_wait`: it supports consistent post-decision handling, whereas the wait window still controls how much data is seen before deciding.

## 3. Choosing decision_wait Based on Actual Latency

Do not pick `decision_wait` solely from a default value. Measure the time from when a trace's first span reaches the sampler to when its remaining critical spans arrive. Measurements should cover peak hours, long requests, retries, message queues, and cross-network paths.

One practical approach:

1. Collect the arrival delay distribution of spans within the same trace.
2. Pick the target percentile to cover, e.g., p95 or p99 depending on trace retention requirements.
3. Add headroom for network jitter, batch exports, and traffic spikes.
4. Set `decision_wait` higher than the time most critical spans need to reach the sampler.
5. Monitor the rate of spans arriving after decisions and adjust accordingly.

For example, if most critical spans arrive within 5 seconds, while some message-queue requests take 12 seconds, setting a 15–20 second wait window can be a reasonable starting point for testing. These are not fixed numbers for every system; re-measure under realistic traffic and investigation needs.

A longer wait gives traces a better chance to complete, yet also increases concurrent traces sitting in memory. At 2,000 new traces per second and a 15-second `decision_wait`, the sampler may need to hold roughly 30,000 pending traces in steady state, excluding bursts and multi-span traces. Doubling the wait window at constant traffic nearly doubles average pending traces.

`decision_wait` is neither an application request timeout nor the retention period in Jaeger storage. It is solely the data-gathering window for the sampler to make a decision. Once a trace is selected, exporters and storage introduce their own latencies.

## 4. Limiting Pending Traces with num_traces

`num_traces` caps how many concurrent traces the tail sampling processor keeps awaiting a decision. This is a trace-count limit, not a span-count limit and not a byte-level memory cap. A small trace may hold only a few spans; a large trace may hold hundreds of spans with many events and attributes. Consequently, the same `num_traces` can consume vastly different amounts of memory depending on workload.

If new traces arrive faster than decisions complete, pending traces climb. Upon hitting `num_traces`, the processor must free space to keep processing. Depending on the processor version's behavior, the tail sampling processor may force an early decision for the oldest waiting trace when reaching the limit. That trace is then evaluated before `decision_wait` expires, so spans arriving later may be excluded from the initial decision.

Do not set `num_traces` too low solely to save RAM without assessing the impact. If traces typically contain many spans or downstream latency is high, a low limit increases premature decisions. Conversely, setting it too high can push memory past container limits during load spikes.

Monitor:

- Pending trace counts inside the tail sampler.
- Counts of reaching the trace limit or forced early decisions.
- Spans arriving after a decision.
- Sampled and non-sampled trace counts.
- Spans dropped or refused due to memory pressure.
- Heap/RSS usage and container memory limits.

Exact metric names can change by Collector and processor version. Check the running component's internal telemetry to verify available metrics instead of assuming names from other versions.

## 5. Estimating Pending Trace Capacity

Roughly estimate pending trace count with the formula:

```text
Average pending traces ≈ new trace rate per second × decision_wait (seconds)
```

Example:

| New Trace Rate | decision_wait | Estimated Average Pending Traces |
|---:|---:|---:|
| 500 traces/s | 10 seconds | 5,000 |
| 1,000 traces/s | 15 seconds | 15,000 |
| 2,000 traces/s | 15 seconds | 30,000 |
| 3,000 traces/s | 20 seconds | 60,000 |

This is a steady-state estimate. Real traffic fluctuates in bursts, traces vary in duration, and processors may hold traces longer due to decisions or retries. Therefore, `num_traces` needs peak-hour headroom rather than being set equal to the average product.

Memory consumption also depends on spans per trace, attribute counts, string sizes, events, links, and internal processor overhead. Measure real memory usage by running representative load, observing RAM growth as pending traces increase, and using those measurements to size capacity. Do not take a fixed bytes/trace factor from another environment and apply it blindly.

A controlled sizing workflow:

1. Measure new traces per second at normal and peak loads.
2. Select `decision_wait` from the span arrival latency distribution.
3. Compute average pending traces at peak load.
4. Add headroom for bursts and variance in spans per trace.
5. Run load tests to measure actual RAM when the tail sampler reaches projected trace counts.
6. Set `num_traces` and memory limits to leave room for batches, queues, exporters, and other components in the same process.

Do not allocate 100% of container memory to the tail sampler. The Collector also needs memory for receivers, batch processors, exporter queues, connections, metadata, and runtime overhead. If Jaeger v2 runs multiple extensions inside the same process, account for Query and storage client memory according to your deployment architecture.

## 6. Using the Decision Cache to Handle Post-Decision Spans

Once a trace has been marked sampled or non-sampled, spans sharing that trace ID may still arrive late. The decision cache lets the processor remember prior decisions for the active life of the cache, enabling late spans to be handled under the same decision.

Illustrative configuration example for a tail sampling processor version supporting decision cache:

```yaml
processors:
  tail_sampling:
    decision_wait: 15s
    num_traces: 60000
    expected_new_traces_per_sec: 2000
    decision_cache:
      sampled_cache_size: 100000
      non_sampled_cache_size: 100000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1500
```

`sampled_cache_size` and `non_sampled_cache_size` specify cache sizes in decision counts, not bytes. The configuration above only illustrates the relationship among wait duration, held trace count, new trace velocity, and caching; inspect the schema of the `tail_sampling` version packaged in your deployed Collector or Jaeger v2. If the component does not yet support `decision_cache`, omit this field from config or the Collector may refuse to start.

Too small a cache can be overwritten before late spans arrive. Too large a cache consumes extra memory. Size it based on trace decision rate and how late spans can arrive. If decisions must persist longer, evaluate cache bounds and load; do not assume the cache holds entries indefinitely.

Nor can the decision cache recover spans dropped at the SDK or filtered at an earlier tier. It solely ensures consistent handling for spans that actually reach the sampler after a decision has been recorded.

## 7. Combining memory_limiter with Tail Sampling

Tail sampling holds data in memory, so a resource guardrail is needed at the start of the pipeline. The `memory_limiter` processor monitors memory consumption and applies backpressure or refuses data when crossing configured thresholds. It protects the Collector process from running out of RAM, though it does not automatically make a tail sampling config sufficiently sized.

Example pipeline:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 4096
    spike_limit_mib: 512

  tail_sampling:
    decision_wait: 15s
    num_traces: 60000
    expected_new_traces_per_sec: 2000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1500

  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger-v2.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/jaeger]
```

In the example, `memory_limiter` precedes `tail_sampling` to control memory early. `tail_sampling` buffers traces and decides by error status or latency; `batch` groups selected data before exporting to Jaeger v2 over OTLP. `tls.insecure: true` is solely an example for internal test networks; production requires proper TLS and authentication.

`limit_mib` is the memory threshold used by the processor to throttle, while `spike_limit_mib` provides a buffer for spikes. Set them far enough below container limits so the runtime and other components still have memory to operate. Exact values depend on CPU count, RAM, heap, Go runtime tuning, queues, and trace sizes.

When the memory limiter refuses data, retry success depends on upstream exporters and sending tiers. SDKs or upstream Collectors need suitable retry/backoff settings; if sources do not retry or queues fill up, spans can still be lost. Thus, `memory_limiter` is a protection mechanism, not durable storage.

## 8. Routing All Spans of a Trace to the Same Sampler

Tail sampling is only accurate when one processor sees enough spans of the same trace. If multiple gateway replicas sit behind a randomly load-balanced Kubernetes Service, spans of the same trace can scatter across replicas. Each replica holds a partial trace and decides on incomplete data.

In multi-replica architectures, route by trace ID so every span of the same trace reaches the same sampler. A Collector gateway can receive data from upstream Collectors via a load balancing exporter configured with trace ID as the routing key or an equivalent consistent hashing mechanism.

```mermaid
flowchart LR
    A["SDK / Node Collectors"] --> L["Load balancing by trace ID"]
    L --> G1["Tail sampler A"]
    L --> G2["Tail sampler B"]
    G1 --> J["Jaeger v2"]
    G2 --> J
```

Inspect scaling and rollout behavior as well. When replica counts change, the distribution algorithm can reassign active traces to different replicas. Combine wait windows, connection draining, readiness, and rollout strategies to reduce the chance a trace splits across two samplers. For systems needing strong consistency, test gateway restarts or scaling while traces are still pending.

If trace ID routing cannot be guaranteed, consider using only head sampling or placing the tail sampler at a single point seeing complete data. A standard Kubernetes Service balances connections or requests at the network layer; it does not natively inspect trace IDs to maintain affinity across spans sent in separate OTLP requests.

## 9. Pipeline Configuration and Ordering in Jaeger v2

Jaeger v2 uses the OpenTelemetry Collector architecture, while available components depend on the image/distribution and version. Before using `tail_sampling` or `memory_limiter`, verify the corresponding component is included in your running Jaeger v2 build. If processors reside in a standalone Collector gateway ahead of Jaeger, confirm that Collector version supports the corresponding config.

Typical pipeline ordering to preserve:

1. Receiver ingests OTLP.
2. `memory_limiter` sits early to protect memory.
3. Processors adding or normalizing attributes needed for sampling run before `tail_sampling`.
4. `tail_sampling` holds spans and makes decisions.
5. `batch` groups selected spans.
6. Exporter sends data to Jaeger v2 or the target storage pipeline.

If a sampling policy relies on `deployment.environment.name` but the Resource processor only appends that field after the tail sampler, the policy will not see the expected value. Similarly, if a filter strips error status attributes before the tail sampler evaluates, the error-keeping policy may fail. Processor ordering must reflect data dependencies across stages.

Do not place `batch` before the tail sampler just to reduce request counts without understanding pipeline behavior. Tail sampling must receive spans to group them by trace ID and time; batching at upstream sending tiers remains usable, yet does not replace proper wait windows and routing. Monitor batch latency and sizes to avoid introducing unnecessary delay.

## 10. Diagnosing Span Loss and Memory Pressure

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Trace missing downstream spans | `decision_wait` too short or downstream export delayed | Measure span arrival times at sampler and increase wait window carefully |
| Error trace not kept | Error span arrived after decision or status not set properly | Check arrival timing, span status, and policy |
| Traces decided prematurely under load | `num_traces` too low for trace rate and wait duration | Compare new traces/s, pending traces, and limit |
| Collector RAM rises or OOM | Huge traces, long wait window, high pending traces, or large queues | Inspect RSS/heap, `num_traces`, `decision_wait`, and memory limiter |
| Late spans create fragmented traces | Decision cache disabled, too small, or evicted | Check cache support, sizes, and late-span traffic |
| Single trace split across gateways | Routing not based on trace ID or topology shifted | Check load balancing exporter and receiving replicas |
| Spans refused at receiver | Memory limiter exerting backpressure or improper upstream retries | Inspect OTLP responses, logs, and receiver metrics |
| Kept trace ratio changes unexpectedly | Policy, head sampling, overflow, or cache changed | Check sampler configs at SDK and Collector |

Investigation steps:

1. Pick a trace ID with missing spans and identify which service should have produced them.
2. Check whether the SDK created and exported the spans; traces head-dropped at the source never reach the tail sampler.
3. Identify which Collector received the spans and when.
4. Check when the sampler decided, whether the trace hit `num_traces`, and whether the cache still holds a decision for that trace ID.
5. Inspect memory limiter metrics, RSS, queues, retries, and dropped span counts.
6. Verify all spans of the trace are routed to the same sampler.
7. Once a trace is sampled, check the OTLP exporter and Jaeger storage to distinguish sampling drops from storage write errors.

Do not simply increase `decision_wait` when noticing missing spans. If the root cause is misrouting or an SDK failing to export, lengthening the wait only raises memory and latency. Likewise, raising `num_traces` without measuring trace size can drive the process to OOM. Pinpoint where data is lost before tuning parameters.

## 11. Hands-On Parameter Selection by Load

Suppose a system averages 1,500 new traces per second at peak hour. Measurements show 99% of critical spans reach the sampler within 12 seconds, while traces involving slow message consumers can take longer. A test configuration could start with a 15-second `decision_wait` and `num_traces` above the 22,500 average pending traces—say 40,000–50,000 for headroom. This is only a starting point; run representative load to measure RAM and post-decision span rates.

If `decision_wait` increases to 25 seconds, average pending traces at the same rate climb to roughly 37,500. You must then raise `num_traces` or deliberately reduce traffic via head sampling, while confirming the memory limiter retains enough margin. If RAM is insufficient, split tail samplers into a gateway pool with trace ID routing and scale horizontally with load rather than raising a single pod's memory limit indefinitely.

During testing, adjust one parameter at a time and record:

- New trace rate and average spans per trace.
- Span arrival latency distribution at the sampler.
- Pending trace counts and limit-hit counts.
- Sampled trace ratios per policy.
- Peak RAM, memory limiter refusal counts, and restart counts.
- Spans arriving after decisions and cache status.
- Export latency after the sampler reaches decisions.

Results must be evaluated for both critical trace retention and resource cost. A config that keeps plenty of error traces yet triggers OOMs or swells queues to the point of data loss fails operational goals.

## 12. Tail Sampling Operations Checklist

- Measure span arrival latency and pick `decision_wait` at an appropriate percentile.
- Calculate pending traces from new traces per second multiplied by the wait duration.
- Set `num_traces` with headroom for bursts and large traces.
- Configure `expected_new_traces_per_sec` to match projected new trace velocity so the processor allocates appropriate internal structures.
- Enable the decision cache if supported by your version and needed to handle late spans.
- Route all spans with the same trace ID to the same sampler.
- Place `memory_limiter` early in the pipeline and reserve memory for receivers, queues, exporters, and runtime.
- Place attribute-normalizing processors before the sampler if policies rely on those fields.
- Check SDK head sampling to know which traces are dropped before the Collector.
- Monitor pending traces, overflows, late spans, caches, RAM, queues, and span drops.
- Test gateway restarts, scaling, and rollouts.
- Confirm traces are exported, stored in Jaeger v2, and fully queryable post-sampling.

Tail sampling balances trace completeness, decision latency, and Collector memory. `decision_wait` must be long enough for critical spans to arrive, `num_traces` large enough for concurrent trace volume, the decision cache handles late spans consistently, and `memory_limiter` protects the process from unexpected load. Combining these parameters with trace ID routing and pipeline monitoring enables Jaeger v2 to retain traces of investigative value while keeping latency and resources under control.
