# Relationship Between adaptive_sampling Processor, Strategy Store, and remote_sampling

Jaeger v2 can adjust sampling rates according to real traffic using **adaptive sampling**. This mechanism consists of three collaborating parts: the `adaptive_sampling` processor observes traces entering the pipeline and computes traffic statistics; the strategy store (`sampling_store`) persists observed statistics alongside computed sampling probabilities; and the `remote_sampling` extension serves strategies via an API so SDKs apply them when traces begin.

These three parts do not perform the same job. The processor does not directly decide whether to keep or drop each trace on the application side. It computes probabilities matching the traffic target. The strategy store shares data and calculation results across Jaeger components. The remote sampling extension serves those probabilities to clients. The final head sampling decision is carried out by the sampler in the SDK according to the strategy the client received.

## 1. The Three Components and Each Component's Responsibility

| Component | Role | Input/Output Data |
|---|---|---|
| `adaptive_sampling` processor | Observes traces reaching the pipeline, aggregates traffic by service and operation, participates in probability calculation | Receives spans from the pipeline; writes traffic stats to the strategy store and coordinates with the probability calculation process |
| `sampling_store` | Stores observed traffic data and calculated sampling probabilities | Configured under the Jaeger storage extension and referenced by name from `remote_sampling` |
| `remote_sampling` extension | Exposes HTTP/gRPC Remote Sampling API for clients to fetch strategies | Reads calculated probabilities from the store, translates them into Jaeger-protocol strategies, and returns them to clients |
| Sampler in SDK | Makes sampling decisions when traces start | Receives remote strategies, applies probabilities or rate limits, and writes sampling flags into trace context |

Overall flow:

```text
Application / OpenTelemetry SDK
        |
        | 1. Fetch strategy from Remote Sampling API
        v
Jaeger remote_sampling extension
        |
        | read calculated strategies
        v
      sampling_store
        ^
        | write throughput and probabilities
        |
adaptive_sampling processor
        ^
        | observe root spans in traces pipeline
        |
Application -- OTLP --> Jaeger receiver --> processors --> storage exporter
```

The diagram has two related flows in opposite directions: traces travel from the application into Jaeger for processor observation; sampling strategies travel from Jaeger back to the SDK via the remote sampling API. Policy is centralized on the backend, while head sampling decisions take place where traces originate.

## 2. How Does Adaptive Sampling Work?

Adaptive sampling observes traces ingested by Jaeger and tunes probabilities per service/operation pair to steer collected trace counts toward `target_samples_per_second`. When a new service or operation appears, Jaeger uses `initial_sampling_probability` initially, before enough data exists to compute an adaptive probability.

Architecturally, the process can be understood in three steps:

1. **Aggregator:** the processor in the pipeline observes root spans. Each root span represents a new trace sent to Jaeger. Counts are aggregated by service name and span/operation name, then throughput stats are periodically written to `sampling_store`.
2. **Post-aggregator:** reads statistics from the store to merge data written by multiple Collector replicas, calculates sampling probabilities against targets, and writes results back to the store. In multi-replica deployments, leader election ensures only one post-aggregator computes and writes final results; remaining replicas stay ready to take over if the leader changes.
3. **Provider:** the `remote_sampling` extension periodically reads calculated probabilities, converts them into strategies understood by the Jaeger Remote Sampling protocol, caches them, and serves SDK requests.

For example, a service has a `POST /orders` operation receiving far more requests than `GET /catalog`. If the target is keeping around 5 traces/second per operation, Jaeger can compute a lower probability for the high-traffic operation and a higher probability for the low-traffic operation. The goal is controlling collected trace volume per service/operation rather than forcing every endpoint to use the same ratio.

An intuitive estimate is:

\[
p \approx \min\left(1,\frac{T}{R}\right)
\]

Where \(T\) is target traces per second and \(R\) is observed trace rate per second for the service/operation group. This is merely a conceptual way to visualize the relationship between traffic and probability; the real algorithm includes aggregation intervals, historical data, smoothing, and implementation-specific bounds. Do not use this formula as a substitute for what Jaeger actually calculates.

## 3. What Does the Sampling Store Save and Why Is It Needed?

`sampling_store` is the storage backend supporting adaptive sampling. It holds two main groups of information:

- **Observed throughput:** root span/trace counts recorded by Collectors per service and operation over aggregation intervals.
- **Sampling probabilities:** calculated sampling probabilities per service/operation used by the provider to build remote sampling strategies.

This is sampling control data, serving a different purpose than the trace storage used to query full traces in the Jaeger UI. In Jaeger configuration, both are managed through the `jaeger_storage` extension and backends are referenced by name. A single backend can serve multiple roles if that backend type supports it; verify sampling store compatibility before selecting.

Sampling store types listed in Jaeger v2 documentation include `memory`, `cassandra`, `badger`, `elasticsearch`, and `opensearch`. `memory` fits all-in-one deployments or experiments because data lives in process memory. For systems with multiple Collector replicas, a shared backend is required so aggregators can write together and the post-aggregator can read cluster-wide statistics. Check your specific Jaeger version and storage configuration before deploying.

If each replica uses its own local memory store, each replica only sees the portion of traffic routed to it. Calculated results may fail to reflect system-wide traffic, and served strategies can become inconsistent. In distributed environments, a shared sampling store is crucial for merging metrics and coordinating the leader.

## 4. How Does the Remote Sampling Extension Distribute Strategies?

Remote sampling is a form of **head-based sampling**. The SDK fetches strategies from the Jaeger backend, typically by service and operation, and applies them when traces start. This allows operations teams to change policies in one place without redeploying separate sampler configurations to each application.

Jaeger's `remote_sampling` extension exposes the Remote Sampling API over HTTP and gRPC. Common default ports are HTTP `5778` with endpoint `/sampling`, and gRPC `5779` with service `jaeger.api_v2.SamplingManager`; endpoints can vary by configuration. Clients must support the Jaeger Remote Sampling protocol or use a compatible component to fetch and forward strategies.

After receiving the strategy, the SDK makes the sampling decision at the start of the trace. If the trace is selected, the sampling flag propagates in trace context so downstream services preserve a consistent decision. If the trace is not selected, downstream services normally do not upgrade it to a sampled trace simply because they have different configs; the initial decision shapes the entire journey.

### Served Strategy Types

Remote sampling supports head sampler strategy types such as:

| Type | How It Works | Example |
|---|---|---|
| `probabilistic` | Selects traces by probability | `param: 0.1` equals roughly 10% of traces over the long term |
| `ratelimiting` | Caps selected traces by rate, typically using a leaky bucket model | `param: 5` targets roughly 5 traces/sec |

Rate-limiting strategies are not supported for operation-level strategies in the described protocol; when per-endpoint tuning is needed, use a strategy type supported at the operation level. Remote sampling also provides a default strategy for services not explicitly declared.

## 5. Two Ways to Generate Strategies: Static File and Adaptive

The remote sampling extension can serve strategies in two main ways:

| Approach | Strategy Source | When Suitable |
|---|---|---|
| File-based | Reads a JSON file containing `service_strategies` and `default_strategy`; file is automatically reloaded when contents change | Policies controlled by operations, relatively stable traffic, or reviewed strategy rollouts required |
| Adaptive | Reads probabilities computed by the adaptive sampling engine and stored in `sampling_store` | Traffic fluctuates frequently and you want trace counts close to targets per service/operation |

These two approaches are mutually exclusive strategy sources in the `remote_sampling` configuration; do not enable `file` and `adaptive` simultaneously in the same extension configuration. If no strategy configuration is provided, Jaeger may fall back to a default policy with probability 0.001 (0.1%) per current version documentation; verify the default behavior of your running Jaeger build.

Minimal file-based example:

```yaml
extensions:
  remote_sampling:
    file:
      path: /etc/jaeger/sampling-strategies.json
    http:
    grpc:
```

JSON example with per-service and per-operation strategies:

```json
{
  "service_strategies": [
    {
      "service": "orders-api",
      "type": "probabilistic",
      "param": 0.2,
      "operation_strategies": [
        {
          "operation": "POST /orders",
          "type": "probabilistic",
          "param": 0.5
        }
      ]
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.05
  }
}
```

In this example, service `orders-api` has a 20% default strategy, while operation `POST /orders` has a dedicated 50% strategy. Unlisted services use the 5% default strategy. This is a manual configuration, not the output of adaptive sampling.

## 6. Configuring Adaptive Sampling in Jaeger v2

For adaptive sampling to work, declare and enable all of the following together:

1. A backend under `extensions.jaeger_storage.backends` capable of acting as a sampling store.
2. `remote_sampling.adaptive.sampling_store` referencing the exact backend name.
3. `remote_sampling.adaptive.initial_sampling_probability` setting the initial probability for new services/operations.
4. `remote_sampling` enabled in `service.extensions` so the API starts.
5. `adaptive_sampling` processor declared and placed in the traces pipeline.

Illustrative configuration example for an all-in-one environment using a memory store:

```yaml
extensions:
  jaeger_storage:
    backends:
      sampling_backend:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: sampling_backend

  remote_sampling:
    adaptive:
      sampling_store: sampling_backend
      initial_sampling_probability: 0.1
    http:
    grpc:

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}
  adaptive_sampling: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: sampling_backend

service:
  extensions: [jaeger_storage, jaeger_query, remote_sampling]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch, adaptive_sampling]
      exporters: [jaeger_storage_exporter]
```

This is a condensed configuration explaining how components connect. Verify the memory backend and components included in your specific Jaeger v2 binary. Memory store fits all-in-one/testing; it does not share state across independent Pods and data can be lost when the process stops. Production configurations require a supported sampling backend with appropriate durability and shareability.

The processor can accept target-control options such as `target_samples_per_second` (target sampled traces per second per operation) and `min_samples_per_second` (desired minimum for low-traffic operations). Illustrative example:

```yaml
processors:
  adaptive_sampling:
    target_samples_per_second: 1
    min_samples_per_second: 0.0166667
```

Default values and available options depend on the Jaeger v2 version. Check the schema of the deployed binary before adding these fields; the sample snippet above simply illustrates targeting one trace/sec/operation and a minimum of roughly one trace per minute.

The key link is `sampling_backend`: this name is declared once in `jaeger_storage`, then referenced by Query, the storage exporter, and `remote_sampling.adaptive.sampling_store`. In real deployments, trace storage and sampling store backends can be separated if configured with supported backend types and operational goals require it. Either way, `sampling_store` must point to a backend capable of storing adaptive sampling data.

## 7. Relationship Between the Processor and the Remote Sampling API

The `adaptive_sampling` processor must be added to the traces pipeline to observe live data. The `remote_sampling` extension must be enabled so SDKs can fetch strategies. Having only the processor without the extension means Jaeger might compute probabilities with no Remote Sampling endpoint serving clients. Having only the adaptive extension without the processor means there is no fresh throughput data to calculate adaptive probabilities.

Likewise, if `sampling_store` is undeclared or uses the wrong backend name, the adaptive engine cannot save/read required data. If the backend is not shared across Collector replicas, strategies will not reflect cluster-wide traffic.

The processor should observe traces before steps that skew the metrics it calculates. For example, a filter dropping root spans before `adaptive_sampling` can cause the processor to see lower throughput than Jaeger actually receives. Design processor ordering so adaptive sampling observes data aligned with your target; if filtering/redaction is needed, evaluate its effect on statistics and data protection.

## 8. How Does Adaptive Sampling Differ from Tail Sampling?

Both mechanisms can reduce stored trace volume, yet they decide at different points in time:

| Criterion | Adaptive + Remote Head Sampling | Tail Sampling Processor |
|---|---|---|
| Decision timing | SDK decides when trace starts, based on fetched remote strategy | Collector decides after receiving trace spans per configured conditions |
| Jaeger's role | Calculates probabilities and distributes strategies | Collects spans, holds state, and selects traces to forward |
| Ability to prioritize error traces | Hard to guarantee because errors may only appear after the start-of-trace decision | Can keep traces based on status, duration, or attributes once enough spans are observed |
| Cost | Reduces recording and export cost from applications when traces are head-dropped | Applications must record/export more; Collector needs memory and processing to wait for traces |
| Core components | `adaptive_sampling` processor, `sampling_store`, `remote_sampling` extension, and compatible SDK | `tail_sampling` processor plus routing mechanism so spans of the same trace reach the right collector |

Adaptive sampling optimizes kept trace counts by service/operation traffic. Tail sampling is useful when decisions depend on complete trace contents, such as keeping errors or slow traces. Sampling layers can be combined in one architecture, provided you account for traces already dropped by head sampling before tail sampling sees them.

## 9. Multi-Replica Collector Deployments and the Role of the Shared Store

In a cluster with multiple Jaeger Collectors, each replica observes the portion of traffic routed to it. Each replica's aggregator writes throughput to the shared `sampling_store`. The post-aggregator merges data across replicas and calculates global probabilities. Leader election coordinates so only one replica writes final probability results at a time.

The remote sampling extension's provider periodically reads calculated probabilities from the store and serves clients. When multiple replicas expose the Remote Sampling API, they must read the same calculated results so returned strategies stay consistent. Configure a backend reachable from every replica, along with read/write permissions, connections, timeouts, and storage monitoring.

Operational considerations:

- Do not use an isolated per-Pod memory store in a cluster if global probability calculation is required.
- Use a sampling backend supported by Jaeger and reference its exact name in `sampling_store`.
- Ensure replicas share the same target configuration and service/operation naming conventions.
- Monitor leader status, throughput update lag, and newly written probabilities.
- During rolling updates, allow graceful shutdown time so processes stop cleanly without prolonged disruption to the sampling API.
- Verify Remote Sampling API HTTP/gRPC endpoints are allowed by Kubernetes Services and NetworkPolicies for client access.

If using the OpenTelemetry Collector as a sidecar or host agent, the Collector can serve static remote sampling configs or proxy requests to the Jaeger backend. This lets applications reach a node-local endpoint, though you must verify the Collector version and Jaeger Remote Sampling protocol support.

## 10. Diagnosing Unupdated Strategies or Unapplied SDK Policies

| Symptom | Possible Cause | How to Check |
|---|---|---|
| SDK cannot fetch strategy | Remote sampling extension not enabled, wrong endpoint, or unsupported client protocol | Check `service.extensions`, HTTP/gRPC ports, `/sampling` endpoint, and client logs |
| API returns default strategy | No strategy exists for service yet or adaptive engine has not written probabilities | Check `initial_sampling_probability`, service name, and sampling store contents |
| Probability does not change with traffic | Processor missing from pipeline or not receiving root spans | Check `service.pipelines.traces.processors`, trace IDs/root spans, and processor logs |
| Adaptive sampling fails to start | Wrong `sampling_store` name or unsupported backend | Match backend name in `jaeger_storage` and check extension logs |
| Collectors return different strategies | Replicas use separate stores or providers have not read the same results | Check shared store config, connectivity, and provider caches |
| New service stays at low/high rate initially | Using `initial_sampling_probability` before enough data accumulates | Check collection window and probability calculation interval |
| Actual trace count exceeds target | SDK has not refreshed strategy, instances hold stale configs, or fragmented operation naming | Check last poll time, service/operation names, and per-replica traffic |
| Error traces not kept | Head sampling dropped traces before the error occurred | Consider tail sampling or raising probabilities for flows under investigation |

Verification steps:

1. Confirm `adaptive_sampling` is in the traces pipeline and `remote_sampling` is in `service.extensions`.
2. Verify `sampling_store` references the right backend and the backend is healthy.
3. Confirm the processor observes root spans with stable `service.name` and operation names.
4. Check that throughput stats and probabilities are being written into the store.
5. Call the Remote Sampling API or inspect client logs to confirm the returned strategy.
6. Verify the SDK polls updated strategies and the sampler applies them to new traces.
7. If running multiple replicas, check the shared store, leader election, and provider status across replicas.

Do not use span counts in the Jaeger UI alone to conclude adaptive sampling miscalculated. Compare incoming request/trace rates, distributed probabilities, SDK-sampled trace counts, and actual traces written to storage over the same interval.

## 11. Hands-On Lab: Tracing Probabilities from Processor to SDK

Execute in a Jaeger v2 all-in-one test environment with a memory sampling store:

1. Enable `adaptive_sampling` in the traces pipeline and `remote_sampling.adaptive` with `sampling_store` and `initial_sampling_probability`.
2. Enable the HTTP/gRPC Remote Sampling API and confirm the endpoint is reachable from your test client.
3. Configure an SDK supporting the Jaeger Remote Sampling protocol for service `orders-api`.
4. Send a small volume of requests to operation `POST /orders`; observe traces reaching Jaeger and adaptive sampling metrics being aggregated.
5. Increase traffic during the test window, wait for the calculation cycle and provider refresh.
6. Query the returned strategy for `orders-api` and compare the operation's probability against the earlier stage.
7. Reduce traffic and continue observing to see the strategy adjust to the new data.
8. Add a new service to observe the `initial_sampling_probability` phase before sufficient data exists.

Record request timestamps, input rates, service/operation names, returned remote probabilities, and trace counts found in storage. Results should demonstrate that the processor produces observation data, the store holds data and probabilities, the extension serves strategies, and the SDK performs head sampling.

## 12. Adaptive Sampling Operations Checklist

- [ ] `adaptive_sampling` processor is declared and wired into the traces pipeline.
- [ ] `remote_sampling` extension is declared and enabled in `service.extensions`.
- [ ] `adaptive` configuration references the exact `sampling_store`.
- [ ] Sampling backend is a type supported by the Jaeger version.
- [ ] Multi-replica environments use a shared sampling store with leader coordination.
- [ ] `initial_sampling_probability` is suitable for new services/operations.
- [ ] `target_samples_per_second` and related goals match trace budgets.
- [ ] `service.name` and span/operation names are stable, avoiding high cardinality.
- [ ] SDKs or Collector clients support the Jaeger Remote Sampling protocol and can reach the API.
- [ ] Verified returned strategies, refresh intervals, and probabilities applied by SDKs.
- [ ] Dedicated handling exists for error/slow traces if head sampling might drop them before outcomes are known.
- [ ] Monitoring covers the sampling store, processor, provider, API, and actual trace counts.

Adaptive sampling in Jaeger v2 forms a feedback loop between incoming trace data and strategies pushed back to SDKs. The `adaptive_sampling` processor observes traffic, `sampling_store` shares statistics and probabilities, and the `remote_sampling` extension serves strategies to client samplers. When all three parts are configured in sync and SDKs actively apply the strategies, Jaeger can tune trace volume per service/operation to balance investigation capability against ingestion and storage costs.

## References

- [Jaeger v2 - Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 - Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 - APIs and Remote Sampling endpoints](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger adaptive sampling implementation notes](https://pkg.go.dev/github.com/jaegertracing/jaeger/internal/sampling/samplingstrategy/adaptive)
