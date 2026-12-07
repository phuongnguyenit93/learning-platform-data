# Consistent Trace Distribution for Tail-Sampling Collector Groups

Tail sampling decides whether to keep or drop a trace after the Collector has observed that trace's spans. Policies can be based on final outcomes such as having an error span, long processing duration, or business attributes. To decide accurately, all spans belonging to the same trace must arrive at the same Collector running the `tail_sampling` processor. If spans scatter randomly across multiple Collectors, each instance sees only part of the trace and can make wrong decisions.

For Java/Spring Boot applications, architectures typically use a front-tier group of Collectors to ingest telemetry, route traces by trace ID to a dedicated tail-sampling Collector tier, and then export selected traces to the backend. The key is consistent routing by `traceID`; conventional round-robin load balancing does not guarantee spans of the same trace land on the same instance.

## 1. Why does tail sampling require consistent distribution?

A cross-service trace may consist of a server span at the API gateway, a client span in service A, a server span in service B, and a database query span. These spans are created across multiple processes and may reach the Collector at different times.

Tail sampling must observe enough relevant spans before deciding. For example, only the database span in service B carries status ERROR; if that span reaches Collector 2 while the remaining spans reach Collector 1, the two tail samplers see two incomplete traces. Collector 1 may drop the trace seeing a fast, error-free request; Collector 2 may see a lone error span without parent/child context.

```mermaid
flowchart TD
    A[Service A spans] --> E[Edge Collector]
    B[Service B spans] --> E
    C[Database spans] --> E
    E -->|hash trace ID| F{Tail-sampling Collector group}
    F --> G[Collector 1: trace 7A]
    F --> H[Collector 2: trace 9C]
    G --> I[Tail sampling]
    H --> J[Tail sampling]
    I --> K[Trace backend]
    J --> K
```

Consistent routing guarantees that all spans sharing a trace ID are routed to the same member in the tail-sampling group under stable topology conditions. Thus, a single processor has complete data to evaluate policies across the full trace.

## 2. Why are round-robin or random load balancing unsuitable?

Conventional load balancing distributes individual requests or connections across backends via round-robin, random, or least-connections. A single trace spans multiple OTLP batches and multiple export calls over its lifecycle. If each send picks a backend independently, spans of the same trace can land on multiple Collectors.

| Distribution method | Effect on multiple spans of one trace | Suitable for tail sampling? |
|---|---|---|
| Per-request round-robin | Consecutive batches may reach different Collectors | Not guaranteed |
| Per-request random | Any batch can hit any instance | Not guaranteed |
| Sticky by TCP connection | Keeps one connection on one instance, yet a trace spans many connections | Insufficient |
| Consistent hash by trace ID | Same trace ID maps to the same instance in a stable topology | Suitable |

Do not place a standard Kubernetes Service or L4 round-robin load balancer in front of a tail-sampling Collector group assuming traces will be grouped properly. You need a component that understands `traceID` as a routing key, or an equivalent partitioning mechanism keyed by trace ID.

## 3. Two-tier Collector architecture

A common pattern uses two tiers:

1. **Edge/ingest Collector:** receives OTLP from applications, performs lightweight processing such as memory limiting and batching, and routes traces by trace ID.
2. **Tail-sampling Collector:** receives consistently routed spans, retains trace state in memory, waits long enough to observe spans, and applies sampling policies.

Do not place the `tail_sampling` processor in the edge tier before the load-balancing exporter. If the edge tier makes decisions or drops spans before forwarding, the downstream tail-sampling tier will no longer see complete data to evaluate the full trace.

```mermaid
flowchart LR
    A[Java / Spring Boot services] -->|OTLP| B[Edge Collector]
    B --> C[Load-balancing exporter<br/>routing_key: traceID]
    C --> D1[Tail Collector 1]
    C --> D2[Tail Collector 2]
    C --> D3[Tail Collector 3]
    D1 --> E[Tail sampling processor]
    D2 --> E2[Tail sampling processor]
    D3 --> E3[Tail sampling processor]
    E --> F[Trace backend]
    E2 --> F
    E3 --> F
```

Each tail-sampling Collector can export results to the same backend or gateway. Edge Collectors and tail-sampling Collectors can scale independently by throughput, network, and memory. However, changing membership in the tail-sampling group alters hash mappings; consider rollout behavior and traces currently held in memory.

## 4. Load-balancing exporter routing by trace ID

OpenTelemetry Collector Contrib provides the `loadbalancing` exporter to distribute telemetry across a group of target Collectors based on a routing key. For traces, setting `routing_key: traceID` instructs the exporter to select targets based on the trace ID rather than per-request randomness.

Example edge Collector using a static resolver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 1s

exporters:
  loadbalancing/tail_sampling:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 5s
        tls:
          insecure: true
    resolver:
      static:
        hostnames:
          - tail-sampling-collector-1:4317
          - tail-sampling-collector-2:4317
          - tail-sampling-collector-3:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing/tail_sampling]
```

This is an example for the edge Collector. The `loadbalancing` exporter must exist in the running Collector distribution; this typically requires Contrib or a distribution packaging that component. `insecure: true` is only for controlled test environments; production requires TLS and authentication between the two tiers.

`resolver.static` lists the tail-sampling Collector endpoints. Every edge Collector in the group must share the exact same member list and compatible routing configuration so the same trace ID maps consistently. If different edges use different member sets or incompatible hash configurations/algorithms, the same trace can be routed differently depending on which edge receives a span.

## 5. Tail-sampling Collector

The tail-sampling tier receives OTLP from edge Collectors. The `tail_sampling` processor buffers spans by trace ID for `decision_wait`, then evaluates policies to keep or drop the trace.

Example configuration for a tail-sampling Collector:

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
          threshold_ms: 1000
      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch:
    timeout: 2s

exporters:
  otlp/traces_backend:
    endpoint: traces-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/traces_backend]
```

Policies in this example illustrate keeping errored traces, slow traces, and sampling a baseline percentage of traces. Policy combinations, config fields, and component names must be verified against the `tail_sampling` processor version in your Collector distribution. Verify actual policy behavior with sample traces before deploying to production.

`batch` is placed after `tail_sampling` to batch retained traces before export. If placing batching processors before tail sampling, verify the effect on span arrival times at the sampler and whether traces complete within `decision_wait`.

## 6. `decision_wait`: waiting for enough spans before deciding

`decision_wait` is how long the tail sampler waits for additional spans of a trace before making a decision, measured from when the processor receives the first span of that trace. A distributed trace may have late-arriving spans due to downstream calls, queues, retries, or batch consumers. If the wait is too short, the sampler may decide before an error or slow span arrives.

A longer `decision_wait` improves trace completeness, at several costs:

- Spans stay in memory longer.
- Traces appear in the backend later.
- Concurrent traces in the waiting state increase.
- During traffic spikes, memory can climb rapidly.

Choose `decision_wait` based on the distribution of trace completion times and span transit delays to the Collector—not merely the first service's HTTP latency. Measure p95/p99 arrival time of the final span at the tail-sampling Collector and include appropriate headroom.

## 7. `num_traces` and memory capacity

`num_traces` limits how many traces the tail-sampling processor retains in memory while waiting to decide. The value must cover concurrent traces at your actual ingest rate.

An initial estimate for active traces waiting in memory is:

\[
N_{active} \approx R_{trace} \times T_{wait}
\]

Where:

- `R_trace` is new traces per second routed to a single tail-sampling Collector.
- `T_wait` is `decision_wait` in seconds.
- `N_active` is the estimated concurrent traces in the wait window.

For example, an instance receiving 800 new traces per second with a 15-second wait may hold around 12,000 active traces, before accounting for bursts, long-running traces, metadata, and internal overhead. Therefore, `num_traces` must include headroom; never set it equal to the average estimate.

Each trace can hold many spans and attributes. Actual memory depends on spans per trace, attribute/event/link sizes, and processor implementation. Monitor memory usage and Collector internal telemetry; tune `num_traces`, `decision_wait`, replica count, and container limits together.

`expected_new_traces_per_sec` informs the processor of expected new trace rates so it can size internal data structures. Set this close to the actual new trace rate per instance, not the cluster-wide total. When distribution is uneven or replica counts change, update the estimate and re-check capacity.

## 8. Sampling policies based on complete traces

Tail sampling can apply policies using various criteria depending on component/version:

| Policy type | Example purpose |
|---|---|
| `status_code` | Keep traces containing ERROR spans |
| `latency` | Keep traces exceeding a duration threshold |
| `probabilistic` | Sample a baseline percentage of traces |
| `string_attribute` / `numeric_attribute` | Keep traces matching normalized attributes |
| `span_count` | Keep traces based on span count |
| `rate_limiting` | Cap the rate of retained traces |

Policy names and config fields vary by processor version. When combining multiple policies, understand how the processor combines decisions; in typical setups, a trace is kept if any policy matches via OR logic across the policy set, though aggregate or composite policies have distinct semantics.

A practical setup might keep all error traces, traces exceeding 1 second latency, and a small percentage of normal traces. For status-code policies to work, failed spans must carry the proper status and reach the tail sampler. If an error is only logged without setting span status/attributes, the status-code policy will not infer the error from logs.

## 9. SDK head sampling must let traces reach the Collector

Tail sampling can only decide on spans the Collector actually receives. If the Java Agent or SDK drops a trace via head sampling before export, the tail sampler cannot recover dropped spans.

For applications sending to a tail-sampling tier, configure upstream samplers so they do not prematurely drop traces needing Collector evaluation. Example for the Java Agent:

```bash
OTEL_TRACES_SAMPLER=always_on
```

With a custom-configured SDK, use the equivalent `AlwaysOn` sampler for pipelines feeding tail sampling. When multiple services participate in a trace, align upstream policies; parent-based samplers inherit the sampled flag from remote parents and can drop parts of a trace if a parent was marked unsampled.

This is a key trade-off: sending every span to the Collector increases network, CPU, memory, and ingest load at the front tier. Tail sampling reduces traces stored in the final backend, but does not eliminate transport and processing costs prior to the decision. Size edge Collectors and tail-sampling Collectors for unsampled traffic.

## 10. Propagation must preserve the trace ID across services

Consistent routing only works if related spans share the same trace ID. The Java Agent or SDK must inject/extract trace context across HTTP, messaging, and RPC boundaries. If a service unintentionally starts a new trace or omits `traceparent`, the trace fractures into multiple trace IDs, and the load-balancing exporter routes them to different instances.

Verify:

- HTTP clients inject W3C Trace Context into request headers.
- HTTP servers extract context and create child server spans within the active trace.
- Messaging producers inject context into message headers.
- Consumers extract context from each message.
- Async executors preserve context across thread handoffs.
- Code does not create a new root span mid-request when a valid parent exists.
- Proxies/gateways do not strip or overwrite `traceparent` unintentionally.

A consistent trace ID is a prerequisite for spans to hash to the same tail-sampling Collector. Broken propagation cannot be fixed merely by changing resolvers or adding replicas.

## 11. Resolvers and member lists

The load-balancing exporter needs to know the tail-sampling Collector endpoints. A resolver supplies the member list and updates it when topology changes.

Common options:

- **Static resolver:** directly declared list of hostnames/ports; simple for small environments or stable endpoint pools.
- **DNS resolver:** resolves addresses from a DNS service name; fits infrastructures with DNS service discovery and managed TTL/refresh.
- **Kubernetes resolver:** discovers via Kubernetes services/pods when supported by the Collector distribution and version.

The static resolver was shown earlier. For DNS or Kubernetes resolvers, use the exact schema of the `loadbalancing` exporter in your deployed Contrib version; never copy resolver configs across versions without validating.

All edge Collectors must see the identical member set and update membership consistently. If one edge lists `[A, B, C]` while another lists `[A, C]`, the same trace ID can be sent to different instances depending on which edge receives the span.

## 12. Scaling and membership changes

The load-balancing exporter typically uses consistent hashing to minimize keys remapped when membership changes. Nevertheless, changing replica counts still remaps a fraction of trace IDs to different instances.

This especially impacts traces currently sitting in tail-sampler memory. If early spans landed on Collector A, and after a topology change subsequent spans route to Collector B, both instances hold fragments of the trace and make decisions on incomplete data.

Scaling workflows should consider:

1. Monitor new traces/sec, buffered trace counts, and memory per instance.
2. Add capacity before hitting `num_traces` or memory limits.
3. Change membership incrementally, avoiding repeated churn within the `decision_wait` window.
4. Use graceful shutdown/draining for retiring instances if supported by your deployment.
5. Wait for in-flight traces to decide or finish draining before stopping an instance.
6. Synchronize membership across all edge Collectors.
7. Test active traces during scaling events to measure trace fragmentation.

Consistent hashing reduces remapping, yet does not create shared tail-sampling state across Collectors. The tail sampler remains stateful per instance. If membership changes frequently, design appropriate rollout/draining procedures or evaluate managed stateful partitioning mechanisms.

## 13. Failures and fault tolerance

If a tail-sampling Collector stops abruptly, traces held in that instance's memory can be lost. Once the resolver removes the dead instance from membership, subsequent spans of those traces may route to surviving instances; the new instance lacks earlier spans, so tail sampling decisions operate on incomplete data.

Key risks:

- Instance crashes before `decision_wait` expires.
- Network disruption between edge and tail tiers.
- Exporter queue fills up or retries exhaust.
- Membership changes while traces remain open.
- One instance receives disproportionate traces due to skewed distribution or traffic bursts.
- Traces run longer than the wait window and emit late spans after the decision.

In-memory tail sampling is not a durable state store. Improving fault tolerance requires evaluating buffering/queuing architectures, durable partitioning mechanisms, and state recovery designs. Do not assume restarting a Collector restores in-flight traces.

## 14. Ensuring spans arrive within the decision window

Routing to the right instance is insufficient if spans arrive after the sampler has already decided. `decision_wait` must accommodate the meaningful maximum arrival delay of spans in a trace.

Causes of late spans:

- Slow downstream services.
- Message queues buffering messages or slow batch consumers.
- Client retries and backoff.
- Async tasks executing after the original request ends.
- Network congestion or exporter queues on edge Collectors.
- Batch processors holding data before the load-balancing exporter sends it.

Measure the span from first arrival to last arrival for traces at the tail tier. Set `decision_wait` higher than your target percentile plus headroom. Too long raises memory and appearance delay; too short causes traces to miss spans at decision time.

## 15. Metrics and logs do not necessarily use the same routing key

Tail sampling requires trace-level affinity because decisions evaluate whole traces. Metrics and logs follow different data models:

- Metrics typically require aggregation by Resource and attributes; distributing by trace ID is not a natural fit.
- Logs may require routing by tenant, service, or other partition keys depending on the backend.
- Traces require all spans with the same trace ID to land on the same tail-sampling instance.

Do not apply `routing_key: traceID` to metrics or logs just because they originate from the same application. Use separate pipelines, separate exporters, or dedicated Collector groups tailored to each data goal. To correlate logs with traces, retain `trace_id`/`span_id` inside log records while routing logs under their own policy.

## 16. Testing routing consistency

Before production, generate test traces containing multiple spans across multiple services and confirm all spans reach the same tail-sampling Collector.

Testing procedure:

1. Send a request traversing at least two services and one downstream dependency.
2. Confirm spans share the same trace ID and valid parent span IDs.
3. Observe which edge Collector receives each span and confirm the load-balancing exporter picks the same endpoint for that trace ID.
4. Send multiple OTLP batches of the same trace over multiple connections to verify routing is connection-independent.
5. Generate a trace with an ERROR span and verify the policy keeps all received spans of that trace.
6. Generate a slow trace exceeding the latency threshold and verify the corresponding policy.
7. Generate normal traces to verify baseline sampling.
8. Test a trace with late-arriving spans and tune `decision_wait`.
9. Add or remove a tail-sampling Collector in a test environment; observe in-flight traces and remapping.
10. Stop an instance to observe queue, retry, and potential data-loss behavior.
11. Compare span counts at edge, tail tier, and backend to detect loss or duplication.

Do not test only a single trace. Test concurrently across many traces, services, edge Collectors, and connections to verify every node shares the same membership and routing configuration.

## 17. Monitoring the tail-sampling group

Monitor each tail-sampling Collector and the group as a whole:

- New traces received per second per instance.
- Traces currently held and sampled/dropped ratios.
- Heap/RSS memory and memory limiter activity.
- Spans received per trace and late spans arriving past the decision window.
- Queue occupancy, export latency, and errors on the load-balancing exporter.
- Trace distribution across instances; spot noticeably hot nodes.
- Traces dropped due to capacity or timeouts.
- Membership/resolver changes and rollout timestamps.

Collector internal metric names vary by version and distribution. Inspect the internal telemetry of your running binary and build dashboards using available metrics. Do not rely on metric names from outdated examples without verification.

Uneven distribution can stem from skewed real traffic, mismatched resolver memberships, or inconsistent hash keys. Compare new trace counts per instance against total traces and audit configs across all edge Collectors.

## 18. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Traces split into fragments | Round-robin or random LB placed before tail tier | Use loadbalancing exporter keyed by `traceID` |
| Each tail Collector sees only partial traces | Edge Collectors have differing membership/resolvers | Synchronize member lists and routing configs |
| Errored traces not retained | Error span never reached sampler, upstream head sampling dropped it, or policy mismatch | Check upstream sampler, status, and policies |
| Slow traces dropped | `decision_wait` too short or spans arrive late | Measure span arrival window and increase wait thoughtfully |
| Tail sampler uses excessive memory | `num_traces`/wait too large or trace rate climbed | Size by traces/sec, wait, spans/trace, and scale out |
| Single Collector overloaded | Skewed routing, inconsistent membership, or under-provisioned node | Check resolver/hash distribution and capacity |
| Scaling causes missing spans in traces | Mapping changed while traces were open | Roll out incrementally, drain, and minimize membership churn |
| No traces visible in backend | Policy dropped them, exporter error, or wrong pipeline | Check decision metrics, exporter, and backend ingest |
| Spans missing despite accurate routing | Upstream sampler or exporter queue dropped spans | Check Java sampler, OTLP exporter, and edge queues |
| Loadbalancing exporter fails to initialize | Collector binary lacks component or schema version mismatch | Use a distribution containing the component and validate config |

## 19. Production checklist

- [ ] Applications send traces to edge Collectors via OTLP.
- [ ] Upstream Java Agent/SDK does not head-sample away traces requiring tail decisions.
- [ ] Trace context propagates accurately across HTTP, messaging, and async boundaries.
- [ ] Edge Collectors use the loadbalancing exporter with `routing_key: traceID`.
- [ ] All edge Collectors share the same resolver membership and routing configuration.
- [ ] Tail-sampling Collectors receive traces via OTLP and run the `tail_sampling` processor.
- [ ] `decision_wait` accommodates the trace's final span delay.
- [ ] `num_traces` and memory limits cover trace rate and bursts.
- [ ] Status, latency, and baseline policies are tested with sample traces.
- [ ] Tail sampling runs before final batching/export in the pipeline.
- [ ] Membership changes have a rollout/draining plan.
- [ ] Per-instance metrics, exporter queues, dropped spans, and memory are monitored.
- [ ] Tested Collector failure, backend failure, and scaling during active traces.
- [ ] Verified trace completeness at the backend.

## 20. Design principles

Tail sampling must observe all spans of a trace on the same instance before deciding. Use a front-tier Collector layer with the `loadbalancing` exporter and `routing_key: traceID` to route consistently to a tail-sampling Collector pool. In the destination tier, the `tail_sampling` processor buffers traces for `decision_wait`, applies policies, and forwards kept traces to the backend.

Never use round-robin or random load balancing for spans prior to tail sampling. Ensure upstream SDKs do not drop needed spans, trace context propagates across services, every edge Collector shares identical membership, and the tail tier has sufficient capacity. When scaling or updating membership, manage rollouts and draining because consistent hashing does not share tail-sampler state across instances. Test trace completeness, late spans, node failures, and memory under realistic load before broad rollout.
