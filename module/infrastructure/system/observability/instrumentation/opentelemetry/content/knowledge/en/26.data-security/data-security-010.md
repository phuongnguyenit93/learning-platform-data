# Quotas to Prevent Abuse of Ingestion Points and Processing Resources

OpenTelemetry helps observe Java/Spring Boot applications, yet telemetry itself consumes resources. Each request can generate multiple spans, log records, and metric measurements; large payloads, high-cardinality attributes, or abnormal traffic can increase CPU, memory, network, disk queue, and backend costs. If the Collector accepts unbounded data, a buggy or malicious client can exhaust resources across the entire observability pipeline and impact business services.

The solution requires layered quotas: request limits and quotas at ingress, OTLP message size limits, memory/queue controls at the Collector, limits on telemetry generated in the SDK, and concurrency limits in the application. Sampling, rate limiting, and backpressure solve different problems; never use one mechanism as a substitute for all of them.

## 1. Identify Resources and Ingestion Paths Needing Protection

A telemetry pipeline can consume resources at multiple points:

```mermaid
flowchart LR
    A[HTTP / message request] --> B[Spring Boot instrumentation]
    B --> C[SDK batch queues]
    C --> D[OTLP network]
    D --> E[Collector receiver]
    E --> F[Processors and queues]
    F --> G[Exporter]
    G --> H[Backend]
```

Resources to protect:

| Layer | Resources | Abuse or Overload Patterns |
|---|---|---|
| Ingress/API gateway | Connections, CPU, memory, request buffers | Request floods, oversized headers/bodies, many concurrent connections |
| Spring Boot | Threads, heap, executor queues, DB pool, broker consumers | Slow requests, excessive fan-out, unbounded span/log generation |
| OpenTelemetry SDK/agent | Span queues, metric aggregations, log processors | Too many spans/events/attributes, high cardinality |
| OTLP receiver | Network, decode CPU, request memory | Large messages, dense batches, many simultaneous clients |
| Collector processors | Heap, CPU, state, temporary buffers | Expensive transforms/filters, growing tail sampling state, regex/pathological payloads |
| Collector exporter queues | RAM/disk, retry workers, connections | Slow backend or prolonged outage |
| Backend | Ingestion, indexing, storage, query capacity | Volume exceeding quota, too many time series or index fields |

Limiting only one layer can push pressure onto the next layer. For instance, increasing Collector queues buffers more data when the backend slows down, but also increases memory/disk usage. Therefore, set budgets along the entire path and define behavior when each budget is hit.

## 2. Distinguish Rate Limiting, Sampling, Queues, and Backpressure

These mechanisms are often mentioned together, yet have different goals:

| Mechanism | What It Controls | Typical Behavior |
|---|---|---|
| Rate limiting/quota | Number of requests or amount of data a client/tenant may send in a time window | Rejects or delays requests exceeding quota |
| Sampling | Proportion of traces recorded/exported | Keeps a subset of traces per policy |
| Filtering | Telemetry records matching a condition | Drops certain span/log/metric records |
| Queue/buffer | Temporary mismatch between intake rate and send rate | Holds data until processed or queue fills |
| Backpressure | Signals upstream to slow down or pause sending temporarily | Rejects, blocks, or throttles producers depending on protocol/component |
| Resource limiter | CPU/memory/queue/disk levels a process may consume | Rejects data or triggers overflow policies |

Sampling does not limit incoming application requests; rate limiting does not decide which traces have diagnostic value; queues do not add processing capacity; backpressure does not guarantee data will be durably stored. Combine mechanisms according to specific failure modes.

## 3. Enforce Quotas at Ingress Before Requests Consume Deep Resources

An API gateway, ingress controller, or reverse proxy is the right place to throttle client traffic. Here you can enforce:

- Requests per second/minute by API key, client identity, or authenticated tenant.
- Burst allowance to absorb short spikes without allowing traffic to grow unbounded.
- Concurrent request limits per route or upstream service.
- Maximum request body size and header size.
- Connection limits, idle timeouts, request timeouts, and maximum stream duration.
- Dedicated quotas for expensive endpoints or endpoints that trigger heavy downstream fan-out.
- Separate limits for telemetry ingestion endpoints if OTLP endpoints are exposed through a gateway.

Prefer quotas keyed by authenticated identity or tenant principal. Limiting strictly by IP can be unfair when multiple users share NAT, and can be bypassed by distributed clients. If trusted identity is unavailable yet, IP/network-level limits still help as a coarse guard, but do not replace per-client quotas.

When quota is exceeded, gateways typically return HTTP `429 Too Many Requests` for HTTP APIs; for gRPC, an appropriate status such as `RESOURCE_EXHAUSTED` can be used. Responses should include suitable retry hints if clients are allowed to retry. Never retry indefinitely or immediately, as that can cause retry storms.

## 4. Protect the OTLP Receiver with Transport and Message Limits

The Collector OTLP receiver is the ingestion point for Java agents, SDKs, and other Collectors. Limit network exposure and request sizes per protocol.

Example gRPC receiver configuration with a message size limit:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        max_recv_msg_size_mib: 16
      http:
        endpoint: 0.0.0.0:4318
```

`max_recv_msg_size_mib` limits received message size on the gRPC receiver in versions supporting this field. HTTP body limits can be enforced at a reverse proxy/gateway; fields and direct limiting capabilities on the OTLP HTTP receiver depend on Collector version. Check the schema of the exact binary instead of copying a field unsupported by your version.

Additional controls:

- Bind receivers only to needed interfaces; avoid exposing OTLP ports directly to the Internet.
- Use TLS/mTLS or authentication extensions matching the trust boundary.
- Limit connection counts, HTTP/2 streams, and request bodies at the gateway.
- Set timeouts for handshakes, requests, and upstream forwarding.
- Allow only required workloads/service accounts to reach the receiver.
- Separate internal ingestion endpoints from health/debug/diagnostic endpoints.

Message size limits stop a single oversized payload, but do not limit total request rate. A client can still send thousands of small messages; enforce quotas or rate limits at the ingress layer.

## 5. Use `memory_limiter` Early in Collector Pipelines

The `memory_limiter` processor helps the Collector avoid exceeding its memory budget. It checks memory usage periodically and can refuse data above a soft limit to relieve process pressure. This is an essential safeguard when multiple receivers or pipelines share a single Collector.

Example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1800
    spike_limit_mib: 300

  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

These numbers are illustrative. `limit_mib` must be lower than the container/host memory limit to leave headroom for runtime, networking, exporters, and allocations not counted identically by the processor. `spike_limit_mib` sets the gap between soft limit and hard limit per the processor version's semantics. `memory_limiter` should generally be placed first in pipelines to detect pressure early.

When memory exceeds thresholds, the processor can return errors upstream to create backpressure. If upstream does not retry or retry policies are unsuitable, data can still be lost. Memory limiter is not a per-tenant quota and does not prevent one tenant from consuming most of the budget ahead of another.

## 6. Batching Controls Overhead, Not Rate Limiting

The `batch` processor groups multiple records before export to reduce request counts and network overhead. Common parameters:

- `timeout`: maximum wait time before flushing a batch.
- `send_batch_size`: record count threshold triggering batch emission.
- `send_batch_max_size`: upper bound on batch size in records in supported versions.

`send_batch_size` is not necessarily a hard maximum if `send_batch_max_size` is unset. The `batch` processor also does not limit total records accepted per second; it only alters how data is grouped and sent. An overly large batch can raise peak memory and OTLP message size.

Choose batch sizes based on actual payloads, receiver/backend message size limits, network MTU/throughput, and memory budget. For large log bodies or span attributes, cap per-record size before batching.

## 7. Limit Exporter Queues and Retries

Exporter sending queues absorb temporary mismatches between processing rate and backend speed. Queues must have finite capacity so they do not consume unbounded memory or disk.

Example queue and retry configuration:

```yaml
exporters:
  otlp:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      queue_size: 1000
    retry_on_failure:
      enabled: true
      initial_interval: 2s
      max_interval: 30s
      max_elapsed_time: 5m
```

`queue_size` in the exporter helper usually represents the number of queued requests/batches, not payload bytes. One large batch and one small batch occupy the same slot while consuming vastly different amounts of memory. Measure both queue occupancy and actual memory/disk consumption. Queue/retry settings and units depend on the Collector version.

When the queue is full, the exporter may reject enqueueing or trigger supported overflow behavior; do not assume every exporter blocks or drops identically. Time-bounded retries cannot save data if a backend outage lasts longer than the retry window and the queue fills up. If durability across restarts is needed, evaluate persistent storage as a separate decision.

## 8. Limit Telemetry Volume Generated in the Java SDK

The Collector is not the only place to control telemetry volume. Applications should limit spans, events, links, and attributes right in the SDK.

Example environment variables for the OpenTelemetry Java SDK/autoconfigure:

```bash
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=10000
OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT=64
OTEL_SPAN_EVENT_COUNT_LIMIT=32
OTEL_SPAN_LINK_COUNT_LIMIT=32
OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT=1024
```

These values are examples illustrating how to set limits, not default recommendations. Property names and support may vary across Java agent, SDK autoconfigure, and SDK versions. Check documentation for your actual runtime.

Limiting span attributes/events/links prevents one request from creating spans with thousands of attributes or events. However, count limits do not replace value length limits; a single attribute can still hold an enormous string without a length cap.

## 9. Sampling to Control Trace Volume

Head sampling decides whether to record a trace upon creation or from parent context. It reduces the number of spans created/exported by applications and lowers network/Collector load.

Example ratio-based sampler:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

The `0.10` ratio illustrates keeping roughly 10% of new traces under that sampler; exact behavior depends on parent-based decisions and SDK version. Never apply the same low ratio across every service without considering trace continuity and error-retention needs.

Sampling is not rate limiting. A client can still send requests at a very high rate; the SDK may sample fewer traces, yet the application still pays the cost of handling requests and running instrumentation before the sampler decides. If using tail sampling at the Collector, do not head-sample out traces that need evaluation before reaching the Collector.

## 10. Controlling Metric Cardinality

Metric cardinality rises when attributes take on too many distinct values. Keys like user ID, order ID, session ID, request ID, or raw URL can create millions of time series.

Do:

- Use route templates like `/orders/{id}` instead of raw paths `/orders/ORD-84219`.
- Use enums/small value sets for `error.type`, `payment.result`, or `deployment.ring`.
- Never put Trace ID, Span ID, or business IDs into metric labels.
- Use traces/logs to investigate individual requests; use exemplars if the backend supports linking metrics to sample traces.
- Use SDK Views/aggregations and cardinality limits if supported by your SDK/version.
- Monitor new time series count, active series, and dropped measurements at the backend.

Collector filters can drop certain metric records, but cannot automatically turn high-cardinality metrics into low-cardinality ones while keeping dynamic attributes. Fix schemas and instrumentation at the source.

## 11. Concurrency Quotas in Spring Boot

A single request can generate many spans and call multiple downstream services. Without concurrency limits, thread pools, connection pools, and telemetry queues can grow simultaneously.

Application limits to consider:

- Maximum concurrent requests per server/route.
- Bounded executor queues for `@Async`, scheduled jobs, and background workers.
- Bulkheads/semaphores for downstream client calls.
- HTTP connection pool max size, connection acquisition timeout, and response timeout.
- Database connection pool max size and query timeout.
- Message consumer concurrency and in-flight message counts.
- Limits on fan-out or child tasks spawned from a single request.
- Limits on request body/header sizes and pagination/batch sizes.

Prefer bounded queues over unbounded executor queues. Under overload, systems should fail fast or shed load per an explicit policy instead of queueing requests indefinitely. This protects both the business path and instrumentation running within those requests.

## 12. Do Not Let Telemetry Slow Down Business Requests

Instrumentation should use appropriate batched/asynchronous export. Avoid calling synchronous exporters on request threads or sending a separate OTLP request for every span/log record.

Principles:

- Use `BatchSpanProcessor` or equivalent pipeline batching.
- Cap queue and batch sizes.
- Never serialize full request/response bodies just to attach them to spans.
- Never create spans inside per-item loops when an aggregated span with bounded attributes suffices.
- Avoid repeatedly logging full stack traces on every retry under high volume.
- Never perform network lookups or expensive computation just to populate attributes.
- Ensure shutdown/flush operations have timeouts so request threads do not block waiting on the observability backend.

When exporters fail, instrumentation must not cause business requests to fail outside designed policy. However, full queues or memory pressure can still cause telemetry drops; expose metrics so operators know when this occurs.

## 13. Per-Tenant Rate Limiting and Preventing Noisy Neighbors

In a multi-tenant platform, a Collector-wide quota does not stop one tenant from consuming most of the capacity. When fairness is needed, quotas should bind to authenticated identity/tenant at the gateway or ingestion service.

Design can include:

1. Authenticate clients/service accounts at ingress.
2. Determine tenant from verified claims, never directly from untrusted baggage or span attributes.
3. Apply token buckets or quotas by tenant, signal, and endpoint.
4. Record quota exceeded events via metrics/logs with controlled cardinality.
5. Provision dedicated quotas for priority tenants or critical workloads if SLAs require.
6. Maintain a global emergency limit to protect the cluster when total traffic exceeds capacity.

Collector core does not provide a complete out-of-the-box per-tenant quota system across all receivers and signals. `memory_limiter` protects process memory; `filter` drops records by condition; neither replaces API gateway quotas. If per-tenant fair sharing is required, use a gateway/service with rate-limiting policies or an evaluated and tested dedicated component.

## 14. Resource Isolation Across Pipelines and Workloads

A high-volume logs pipeline must not starve resources needed by critical traces. You can separate receivers, Collector pools, or deployments by workload:

- Separate public telemetry ingestion from internal service-to-service ingestion.
- Separate high-volume logs from traces/metrics when resource isolation is needed.
- Size replicas and resource requests/limits per Collector pool.
- Configure separate queues and exporters by backend or priority tier.
- Restrict CPU-heavy processors such as regex/transforms on untrusted data.
- Use network policies to limit which workloads can send to each receiver.

Splitting pipelines inside a single Collector does not provide strict CPU/heap isolation; pipelines still share the process and many common resources. When strict isolation is required, split into separate deployments/pools.

## 15. Monitoring Quota and Limit Hits

A limit without metrics/alerts is hard to operate. Monitor:

- Request rate, `429`/`RESOURCE_EXHAUSTED`, concurrent connections, and request sizes at the gateway.
- Accepted/refused telemetry at receivers.
- Collector memory usage, CPU, process restarts, and GC pressure.
- Memory limiter refusals, processor errors, and dropped data.
- Exporter queue size/capacity, enqueue failures, retries, and send failures.
- Batch sizes, export latency, and backend ingestion lag.
- SDK span queue drops, export errors, and spans/traces created.
- Metric active series/cardinality and dropped datapoints.
- Spring Boot thread pools, executor queues, HTTP/DB pool utilization, and rejected tasks.

Internal metric names and labels vary by Collector/SDK version. Verify metrics present in the running binary; avoid building alerts around metric names from another version.

Alerts should use tiered thresholds: early warnings when queues or memory rise rapidly, critical alerts near capacity, and data-loss alerts when dropped/refused counters climb. Do not alert only after the process crashes.

## 16. Limit-Setting Workflow

A practical workflow:

1. Measure baselines: requests/sec, spans/request, log bytes/request, metric series, and OTLP payload sizes.
2. Identify peak traffic and burst durations per tenant/workload.
3. Set request/header/body/concurrency limits at ingress and Spring Boot.
4. Choose OTLP message size limits matching payloads and memory budgets.
5. Set memory limiter below container memory limit, leaving runtime headroom.
6. Choose batch sizes, exporter queues, and retry windows matching tolerable outages.
7. Set sampling/span limits and metric cardinality policies.
8. Verify fairness across tenants and split pools if isolation is required.
9. Run load tests, burst tests, and backend outage tests.
10. Tune from real metrics and document the rationale behind each limit.

Never pick numbers purely from documentation examples. Limits must reflect capacity, SLOs, average/peak data, and acceptable telemetry loss.

## 17. Testing Overload and Recovery Behavior

Testing should cover:

- Sending request rates above quota and verifying the gateway rejects the right client/tenant.
- Sending OTLP messages larger than the limit and verifying receiver/gateway handling.
- Raising concurrency to Spring Boot thresholds and confirming queues/threads stay bounded.
- Creating spans with large attribute/event counts to verify SDK limits work.
- Generating high-cardinality metric attributes to test guardrails and alerts.
- Driving Collector memory to the soft limit to observe backpressure/refusals.
- Slowing down the backend to observe exporter queues and retries.
- Filling queues to confirm overflow behavior and dropped-data metrics.
- Restarting the Collector/application to test shutdown and queue behavior.
- Confirming business requests still meet policy when telemetry is throttled or dropped.

Use synthetic data and test environments. Never run load tests directly against a production backend without a separate plan and dedicated quota.

## 18. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Only increasing queue size when backend slows | Memory/disk grows until resources exhaust | Set finite queues, retry windows, and capacity plans |
| Using sampling instead of rate limiting | Request floods still consume CPU/business resources | Rate limit at ingress; sampling only reduces telemetry |
| Using `memory_limiter` as a per-tenant quota | One tenant can still starve most of the Collector | Enforce quotas by authenticated tenant at gateway |
| Setting batch size too large | Peak memory and OTLP message sizes increase | Cap `send_batch_max_size` and per-record payloads |
| Not limiting span attribute counts/value lengths | One span can hold a massive payload | Set span limits and record only needed fields |
| Putting dynamic IDs into metric labels | Cardinality surges sharply | Use route templates, enums, aggregation, and exemplars |
| Unbounded executors in Spring Boot | Threads/queues grow unbounded when downstream slows | Use bounded queues, bulkheads, and timeouts |
| Infinite retries or no backoff | Retry storms and queues never drain | Cap retry duration, use backoff, and alert |
| Exposing OTLP receiver publicly without quotas | Vulnerable to spam or oversized payloads | Network restrictions, auth, gateway quotas, and size limits |
| Monitoring only CPU, ignoring drops | Telemetry lost without early detection | Alert on queues, refused, dropped, and export failures |

## Implementation Checklist

- [ ] Define resource budgets for ingress, Spring Boot, SDK, Collector, and backend.
- [ ] Rate limit by authenticated client/tenant at the gateway.
- [ ] Limit request/header/body sizes, connections, and concurrency.
- [ ] Never expose the OTLP receiver to the Internet without appropriate protection.
- [ ] Set OTLP message size limits per protocol and version.
- [ ] Place `memory_limiter` early in Collector pipelines.
- [ ] Configure finite batch sizes and exporter queues.
- [ ] Design explicit retry/backoff and overflow behavior.
- [ ] Set SDK span queue, attribute/event/link count, and value length limits.
- [ ] Use sampling to control trace volume, not to replace rate limiting.
- [ ] Keep metric cardinality low; never use dynamic IDs as labels.
- [ ] Use bounded executors, connection pools, bulkheads, and timeouts in Spring Boot.
- [ ] Separate Collector pools when resource isolation across workloads is needed.
- [ ] Monitor accepted/refused/dropped counts, queues, memory, latency, and quota violations.
- [ ] Run load tests, burst tests, and backend outage tests before rollout.

Preventing telemetry abuse requires placing limits at the right layers: ingress controls who can send and how much; Spring Boot limits requests/concurrency; the SDK bounds spans, attributes, and metric cardinality; the Collector limits memory, batches, and exporter queues; the backend enforces ingestion/storage quotas. Rate limiting, sampling, queues, and backpressure each serve distinct roles. By sizing capacity and defining threshold behaviors, the system protects observability resources while keeping business requests operating within chosen SLOs.