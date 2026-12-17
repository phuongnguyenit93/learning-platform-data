# The Collector Role in Receiving and Writing Trace Data

The collector is the entry point for receiving traces and forwarding them into Jaeger's storage system. In Jaeger v2, this role is implemented via pipelines based on the OpenTelemetry Collector: receivers accept spans from applications or another Collector, processors inspect and transform data, and exporters send spans to storage or an intermediate queue. Understanding each hop helps design a controlled ingestion path, scale with traffic, and pinpoint where data is refused, dropped, or not yet durably persisted.

This lesson focuses on the responsibilities of the Jaeger v2 Collector from the moment it receives OTLP until data is written to the backend. The examples use receiver, processor, exporter, and extension terminology following OpenTelemetry Collector configuration. Exact component names and specific options may vary depending on the deployed Jaeger v2 release; cross-check configurations against the actual binary version.

## Learning Objectives

After this lesson, you will be able to:

- Explain the position and responsibilities of the collector in the trace data path.
- Distinguish receivers, processors, exporters, and storage extensions in Jaeger v2.
- Configure OTLP ingestion endpoints over gRPC or HTTP.
- Select processors to control memory, batch spans, and normalize span data.
- Distinguish direct storage writes from the Kafka and ingester model.
- Understand backpressure, retries, queues, and the meaning of acknowledgment.
- Scale the collector on Kubernetes and monitor ingestion health.
- Isolate root causes when the collector receives few spans, fails to write, or traces do not appear in Query/UI.

## 1. Where does the collector hold responsibility?

An application creates spans using an OpenTelemetry SDK. The SDK attaches Trace ID, Span ID, timestamps, status, resource attributes, and operation attributes. When a span ends, the SDK sends the data to an OTLP endpoint. The collector receives that data and passes it through the declared pipeline.

Basic data path:

```mermaid
flowchart LR
    A["Application<br/>OpenTelemetry SDK"] -->|OTLP gRPC / HTTP| B["Receiver"]
    B --> C["Processor chain"]
    C --> D["Exporter"]
    D --> E["Jaeger storage"]
    E --> F["Jaeger Query"]
    F --> G["Jaeger UI / API"]
```

The collector is responsible for receiving, policy-based processing, and delivering data to the export destination. Query and UI read data already present in storage; they are not on the normal ingestion path. Consequently, the collector can operate normally while Query/UI still fails to display traces if the exporter writes to a different backend, storage hits indexing errors, or query points to the wrong backend.

Three boundaries must be distinguished:

1. **Sent from SDK:** the application attempted to export spans. This does not prove the collector received them.
2. **Accepted by receiver/pipeline:** the collector received the data and handed it off for processing. This does not necessarily prove the data has been durably persisted.
3. **Written and queryable:** the exporter completed writing to the backend, and Query can retrieve the trace under the corresponding storage configuration.

Treating these boundaries as distinct observation steps prevents jumping to conclusions from a single metric or success status message.

### Collector in Jaeger v2

Jaeger v2 uses the OpenTelemetry Collector framework. A single Jaeger process can be configured to run an ingest pipeline, the Query extension, or multiple functions simultaneously. In production deployments, collector and query are typically separated into distinct workloads for independent scaling and maintenance.

Collector v2 is not a trace generation system. Span creation and trace context propagation belong to applications and instrumentation. Collector is also not a search interface; query responsibility belongs to the Query extension. The collector's role begins when telemetry arrives at a receiver and ends at the exporter or intermediate target configured in the pipeline.

In an all-in-one configuration used for testing, collector and query can run inside the same process. In multi-service environments, collector is typically separated to handle ingest while Query serves read operations. This separation allows scaling collector replicas as span traffic rises without scaling query replicas at the same ratio.

## 2. Receiver: accepting data from applications

A receiver is the entry point of a pipeline. It opens an endpoint, identifies the protocol, decodes payloads, and forwards data into the traces pipeline. A receiver only accepts data when it is declared in a pipeline under `service.pipelines.traces`; merely defining the receiver in the configuration section is not enough to activate it.

### OTLP/gRPC and OTLP/HTTP

Jaeger v2 typically uses the OpenTelemetry Protocol (OTLP) to receive traces:

| Protocol | Default Port | Description |
|---|---:|---|
| OTLP/gRPC | 4317 | SDK sends OTLP TraceService over gRPC |
| OTLP/HTTP | 4318 | SDK sends OTLP payloads to an HTTP endpoint, typically `/v1/traces` |

Both protocols can be enabled simultaneously. Clients must use the exact protocol and endpoint the receiver is listening on. For example, configuring an SDK for OTLP/HTTP when the collector only opens gRPC will cause export errors even though the Kubernetes Service exists.

Example OTLP receiver configuration:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

The `0.0.0.0` address lets the receiver bind across the container's network interfaces. In environments with multiple interfaces or requirements to restrict the access surface, bind to the appropriate interface and use NetworkPolicies/firewalls to restrict senders.

Example environment variables for an application using OTLP/HTTP:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger-collector.observability.svc:4318/v1/traces
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
```

With OTLP/gRPC, the endpoint may be `jaeger-collector.observability.svc:4317` depending on how the SDK parses endpoints. Use the endpoint format matching the OpenTelemetry SDK language and version; some SDKs append the HTTP path automatically, while signal-specific endpoints may require the full path.

### Data the receiver must preserve

A receiver passes a trace dataset consisting of resources, scopes, and spans. Key fields when analyzing ingestion include:

- **Resource:** describes the telemetry source, especially `service.name`, service version, environment, and Kubernetes attributes.
- **Trace ID and Span ID:** identifiers for traces and spans used to link operations within the same journey.
- **Parent Span ID:** parent-child span relationship.
- **Timestamp and duration:** determine the start time and duration of an operation.
- **Attributes, events, and status:** describe the operation, events, and outcome.
- **Span links:** represent relationships to other spans when the relationship is not a direct parent-child one.

The collector cannot recover spans that an application never created or that were dropped during SDK-side sampling. If a trace is split into multiple traces due to lost W3C Trace Context, the receiver can still accept all sent spans, yet cannot accurately reconstruct the original causal relationship on its own.

### Protocol compatibility

Jaeger v2 can enable receivers compatible with other formats to support systems in transition. For new systems, preferring OTLP standardizes instrumentation and reduces the number of protocols to operate. Before enabling legacy receivers, check the support/deprecation status of the component in the exact Jaeger version in use.

A single collector can receive traces from multiple sources: directly instrumented apps, OpenTelemetry Collector agents, gateway collectors, or an intermediate telemetry system. When multiple sources exist, standardize endpoints, resource attributes, and authentication policies to prevent the same service from being tagged with conflicting identities.

## 3. Processor: handling spans before writing

After the receiver, data passes through a list of processors in configured order. Processors can protect memory, batch spans, enrich metadata, strip sensitive fields, or perform sampling. Processing order and conditions directly affect the final data in storage.

A simple pipeline:

```text
OTLP receiver
    ↓
Memory limiter
    ↓
Attributes / Filter (if needed)
    ↓
Batch
    ↓
Jaeger storage exporter
```

### Memory limiter

The memory limiter helps the pipeline react when the process approaches memory exhaustion. It can temporarily refuse new data to create backpressure upstream while reducing the risk of the collector being terminated by the OS due to OOM.

Memory limits must be set based on the container memory limit, memory reserved for the runtime, and stateful processors. If the memory limiter threshold is higher than the container limit, Kubernetes can still OOM-kill the process before the limiter intervenes. If set too low, the collector may repeatedly refuse data and drive up upstream retries.

### Batch processor

The batch processor groups multiple spans into a single batch before handing them to the exporter. Batch writes are generally more efficient than sending individual spans, especially when storage incurs per-request overhead.

Parameters commonly tuned include:

- `timeout`: maximum wait time before flushing a batch even if the target count is not reached.
- `send_batch_size`: target number of items to emit a batch.
- `send_batch_max_size`: upper bound on batch size if configured.

Large batches can improve throughput efficiency but increase temporary memory usage and waiting latency. Small batches reduce wait time but increase exporter calls and backend load. Measure throughput, latency, and memory with a representative workload before choosing values.

### Attributes and resource processing

The attributes processor can add, update, hash, or delete span attributes. The resource processor handles resource-level attributes. They are useful for standardizing environments, adding metadata, or stripping sensitive fields before writing.

For instance, an environment attribute can be added via resource processing, or an attribute containing disallowed data can be deleted. Be clear about whether an attribute belongs to resource or span; placing it at the wrong level can cause service queries or filtering to behave unexpectedly.

Do not use processors to inject personal data, access tokens, passwords, or request payloads into traces. If spans contain sensitive data from instrumentation, remove it at the source or apply redaction policies before the exporter. Collector-side redaction must also be audited to ensure no other ingest path bypasses that processor.

### Filter processor

The filter processor drops spans or telemetry based on conditions. It is useful for reducing low-value data, though an overly broad filter can break trace links or discard entire traces needed for investigation.

Before deploying a filter, check:

- Whether conditions apply at the span, event, or resource level.
- Affected services and operations.
- Behavior when an attribute does not exist.
- Impact on error traces, slow traces, and audit traces.
- The number of spans dropped after enabling the policy.

Roll out filtering policies in a controlled manner, monitor dropped span counts, and retain the ability to roll back if investigation capability is impacted.

### Sampling processor

The tail sampling processor holds trace state to decide after enough data has arrived. Policies can prioritize error traces, slow traces, or a percentage of normal traces. Because it must buffer spans belonging to the same trace, this processor consumes memory and requires Trace ID-based routing when running multiple replicas.

Head sampling typically happens in the SDK before spans reach the collector. Jaeger remote sampling supplies policies to SDKs. Tail sampling is collector-side processing and requires careful configuration of wait time, maximum retained traces, and load-balancing strategy. Do not confuse receiving fewer spans due to head sampling with processors actively dropping spans after receipt.

## 4. Exporter: forwarding spans to storage

An exporter is the final stage of a pipeline. In Jaeger v2, `jaeger_storage_exporter` writes spans into the backend declared via the `jaeger_storage` extension. The exporter references the backend name to determine where to write.

Direct model:

```mermaid
flowchart LR
    A["OTLP receiver"] --> B["Processor chain"]
    B --> C["jaeger_storage_exporter"]
    C --> D["jaeger_storage extension"]
    D --> E["Trace backend"]
    E --> F["Jaeger Query"]
```

Minimal configuration illustrating the link between pipeline, storage extension, and exporter:

```yaml
service:
  extensions: [jaeger_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 50000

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
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
```

This configuration illustrates the ingest flow with an in-memory backend. In-memory data is lost when the process stops, so it is only suitable for development or testing. For production, replace the backend with a storage type supported in the deployed release and configure endpoints, authentication, TLS, indexes, and retention accordingly.

The backend name `primary` must match between the storage extension and the exporter. If the Query extension also runs in the same configuration, Query must reference that same backend. A syntactically valid configuration that points exporter and query to two different backends can produce a situation where the collector writes successfully while users find no traces in the UI.

### Storage exporter is not Query

The storage exporter is only responsible for writing. It does not provide search functionality for applications and does not replace the Query API. Query reads the configured backend to search traces by service, operation, time, duration, or tag.

Separating these responsibilities enables independent scaling and simplifies troubleshooting:

- If the receiver has no spans, investigate the SDK, network, and endpoint.
- If the receiver has spans but the exporter fails, investigate the pipeline and storage.
- If the exporter writes successfully but query finds nothing, inspect backend, indexes, retention, time range, and Query configuration.

## 5. Direct write or via Kafka?

Jaeger can write spans directly to storage or use Kafka as a buffer layer between collector and ingester. Both models address different operational needs.

### Direct write to storage

```mermaid
flowchart LR
    A["Applications / OTel Collector"] --> B["Jaeger Collector"]
    B --> C["Storage exporter"]
    C --> D["Trace storage"]
    D --> E["Query"]
```

The direct model has fewer components, is easy to deploy, and offers low latency. Storage must handle both average traffic and load spikes. If storage becomes slow or temporarily stops, the exporter can retry or queue as configured; when the queue fills, backpressure or export errors can propagate upstream.

This model fits when storage has sufficient capacity, outages are brief, and operations prioritize simplicity. Monitor connection limits, write throughput, latency, retry counts, and dropped spans.

### Kafka and ingester

When decoupling trace ingestion speed from storage write speed is required, the collector can export OTLP spans into Kafka. A Jaeger ingester process reads messages from Kafka and passes them through another pipeline to write to storage.

```mermaid
flowchart LR
    A["Applications"] -->|OTLP| B["Jaeger Collector"]
    B --> C["Kafka exporter"]
    C --> D["Kafka topic"]
    D --> E["Jaeger Ingester"]
    E --> F["Storage exporter"]
    F --> G["Trace storage"]
    G --> H["Jaeger Query"]
```

Kafka helps absorb traffic fluctuations and provides a buffer when storage is slow or temporarily unavailable. The collector can continue receiving data within Kafka write limits; the ingester consumes messages at the rate storage allows.

Kafka does not automatically solve every durability concern. Configure replication, acknowledgments, retention, topic capacity, quotas, security, and consumer lag alerts. When a topic fills up or Kafka becomes unavailable, the collector can still experience backpressure or refuse data. The ingester must also handle write failures and message reprocessing according to consumer policies.

The Kafka model typically involves two pipelines:

- **Collector pipeline:** OTLP receiver → processor → Kafka exporter.
- **Ingester pipeline:** Kafka receiver → processor → Jaeger storage exporter.

Kafka components must agree on the same topic, encoding, and compatible schema. With OpenTelemetry Collector, OTLP Protobuf encoding is a common choice for exchanging OTLP traces. Verify the Kafka receiver/exporter configuration and component versions packaged in the Jaeger v2 release in use.

### When should each model be used?

| Criterion | Direct Write | Via Kafka |
|---|---|---|
| Complexity | Fewer components, simpler to operate | Requires managing Kafka and ingesters |
| Latency | Usually lower | Adds queue write and read steps |
| Spike absorption | Depends on queues and storage | Kafka can buffer up to topic capacity |
| Storage outage | May trigger exporter retries or full queues | Kafka retains messages within retention if configured properly |
| Scaling | Scale collector and storage with load | Scale collector, ingester, and storage separately |
| Observability | Focused on exporter and storage | Adds topics, partitions, consumer lag, and retries |

Choose Kafka when the benefit of decoupling ingest from storage outweighs the operational overhead. For moderate workloads, the direct write path is usually easier to reason about and troubleshoot.

## 6. Queues, retries, and the meaning of acknowledgment

When an exporter cannot write immediately, queues and retries help tolerate transient failures. However, an in-memory queue is not equivalent to a durable log. If the collector hits OOM, the pod is evicted, or the node is lost, data residing only in memory can disappear.

Distinguish the following:

- **Retry:** reattempting when an export operation fails transiently.
- **Queue:** holding batches awaiting exporter processing, temporarily decoupling receive and write rates.
- **Persistent queue:** persisting queue state on disk to reduce data loss risk across process restarts, if supported by the exporter and version.
- **Kafka:** an external distributed queue with independently managed replication and retention.
- **Acknowledgment:** a signal informing upstream that a submission has been accepted at a specific boundary.

A successful OTLP request does not always mean spans have been durably persisted in storage. If the exporter uses an asynchronous queue, the pipeline may acknowledge after enqueueing the batch while the actual write happens later. If waiting for the write outcome is required, the Jaeger storage exporter provides a `wait_for_result` option; review the Data Durability documentation for the exact version and constraints with batching/queuing before enabling it.

No single retry setting guarantees zero data loss. The design must explicitly define:

1. When the receiver is allowed to return success to the client.
2. Whether queues live in memory, on disk, or in Kafka.
3. Retry counts, backoff intervals, and behavior once retries are exhausted.
4. What happens when the queue fills or the backend stays down for an extended period.
5. How rejected or dropped batches are detected and handled.
6. Acceptable data loss levels when collector, node, or storage failures occur.

### Backpressure

Backpressure arises when downstream processes data slower than upstream sends it. For example, storage can only write 20,000 spans/sec while the collector receives 35,000 spans/sec. The queue will steadily grow; without shedding load or increasing downstream capacity, the queue will eventually fill.

When encountering backpressure:

- Monitor exporter send latency, send failures, retries, and queue utilization.
- Inspect storage latency, CPU, disk I/O, connection limits, and throttling.
- Reduce load through intentional sampling adjustments, batch tuning, or backend scaling.
- Do not grow queues unboundedly; large queues increase RAM or disk consumption and may merely delay failure.
- Verify upstream retries properly and does not create retry storms that amplify overload.

## 7. Scaling the collector and routing data

The collector can typically run multiple replicas to increase throughput and availability. For pipelines consisting solely of receivers, stateless processors, and exporters, replicas generally process independently. A Kubernetes Service can distribute connections across collector pods.

However, not every processor is stateless. Tail sampling must gather spans belonging to the same trace before making a decision. If spans sharing a Trace ID arrive at different replicas, each replica may see only a partial trace. In that case, sampling decisions can be wrong.

With tail sampling, Trace ID-based routing must be used so spans of the same trace land on the same collector replica, typically via a properly configured load-balancing exporter/collector gateway. Also bound trace wait times, pending trace counts, memory, and define behavior when a replica is lost.

Factors affecting scalability:

- Spans per second and average span size.
- Number of distinct resources/services and attribute cardinality.
- Whether processors maintain state.
- Batch size, queue capacity, and exporter consumer count.
- Storage throughput and latency.
- Export error rate and retry durations.
- Load-balancing behavior across replicas.

Measure load using representative data. A workload with few spans but very large attributes can consume far more memory and bandwidth than a workload with a similar span count but small payloads.

## 8. Deploying the collector on Kubernetes

In Kubernetes, the collector typically runs as a gateway Deployment or a Collector agent close to workloads. The Jaeger v2 collector can be deployed as a Deployment with an internal Service for applications or OTel gateways to send OTLP.

Reference architecture:

```mermaid
flowchart TB
    subgraph AppNS["Application Namespace"]
      A["Application Pods<br/>OpenTelemetry SDK"]
      B["OTel Agent / DaemonSet"]
      A --> B
    end
    B -->|OTLP| C["Jaeger Collector Service"]
    C --> D1["Collector Pod 1"]
    C --> D2["Collector Pod 2"]
    C --> D3["Collector Pod 3"]
    D1 --> E["Storage exporter"]
    D2 --> E
    D3 --> E
    E --> F["Trace storage"]
    F --> G["Jaeger Query"]
```

Key building blocks:

- **Deployment:** runs one or more collector replicas. Use controlled rolling updates to avoid ingestion disruptions.
- **Service:** provides stable DNS and OTLP ports for applications/gateways.
- **ConfigMap:** holds the Jaeger v2 pipeline configuration. Mount the file and launch the binary with `--config`.
- **Secret:** stores required credentials, certificates, and keys. Never write secrets directly into ConfigMaps or images.
- **Resource requests/limits:** allocate CPU/RAM based on throughput and processors. Tail sampling or large queues require more RAM.
- **Probes:** configure health checks according to the extensions and endpoints enabled in the deployed version.
- **NetworkPolicy:** allow only authorized workloads to reach ingest ports.
- **PodDisruptionBudget and topology spread:** reduce the risk of losing all replicas during maintenance or node failures.

Example internal Service for both OTLP protocols:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-collector
  namespace: observability
spec:
  selector:
    app: jaeger-collector
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
  type: ClusterIP
```

The selector must match the collector pod labels. A Service only routes to pods; it does not verify that the receiver inside Jaeger has opened the corresponding port. Therefore, inspect Service, EndpointSlice, pod readiness, and receiver configuration together.

### Readiness and graceful shutdown

When a pod terminates, the collector needs time to stop accepting new connections, finish or flush pending batches, and close backend connections. Configure the termination grace period to align with maximum flush time. If a pod is killed immediately while batches remain in memory, those spans can be lost.

Readiness should reflect traffic-handling readiness per operational policy. Liveness should only restart the process when it is genuinely unrecoverable; overly sensitive probes can cause restart loops and discard in-memory queues. Even when using persistent queues or Kafka, verify recovery and consumer state before declaring the system healthy.

## 9. Observing collector health

The collector must be monitored as a critical service. Tracking CPU and RAM alone is insufficient to know whether traces are being written successfully. Observe accepted spans, sent spans, dropped spans, export failures, latency, queues, and storage health.

Common OpenTelemetry Collector metrics include:

| Metric | Meaning |
|---|---|
| `otelcol_receiver_accepted_spans` | Number of spans accepted by the receiver |
| `otelcol_receiver_refused_spans` | Number of spans refused by the receiver |
| `otelcol_processor_dropped_spans` | Number of spans dropped by processors |
| `otelcol_exporter_sent_spans` | Number of spans successfully sent by the exporter |
| `otelcol_exporter_send_failed_spans` | Number of spans that failed to send at the exporter |
| `otelcol_exporter_queue_size` | Number of items currently waiting in the queue, if queue metrics are enabled |
| `otelcol_exporter_queue_capacity` | Queue capacity, if exported as a metric |

Metric names and labels can vary by Collector version, internal telemetry configuration, and exporter. Verify actual emitted metrics before building alerts. More important than exact metric names is the relationship between counts: if accepted increases while sent stalls and send_failed rises, the issue likely lies downstream of the receiver.

Additional signals to monitor:

- Pod CPU, memory, GC, restart count, OOMKilled events, and throttling.
- Storage throughput and latency.
- Kafka producer errors, topic utilization, consumer lag, and retry counts if Kafka is used.
- Batch timeouts, queue utilization, and export duration.
- Span counts by service, operation, and error status.
- Rate at which traces appear in Query following a test request.

Jaeger v2 can enable a health check extension and internal metrics endpoint per configuration. Confirm which ports and paths are opened in the configuration file; do not assume all default endpoints are enabled or reachable from outside the cluster.

## 10. Troubleshooting workflow for ingest and write failures

When traces do not appear, check sequentially from upstream to storage. Record the Trace ID, timestamp, service, and endpoint of a test request to correlate logs and metrics.

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| SDK reports connection error | Wrong DNS, Service, port, protocol, or TLS | Check OTLP endpoint, NetworkPolicy, Service port, and receiver protocol |
| No spans at receiver | Uninstrumented SDK, SDK sampling, or requests not reaching collector | Check SDK exporter, sampling decisions, and receiver logs |
| Receiver accepts but processors drop heavily | Filter, memory limiter, or tail sampling | Inspect processor config and dropped/refused metrics |
| Exporter fails to send | Storage unavailable, wrong credentials, index error, or connection limits | Check exporter logs, storage health, TLS, auth, and backend metrics |
| Queue grows continuously | Storage slower than ingest rate or prolonged retries | Check throughput, latency, queue capacity, and downstream |
| Collector OOM/restart | Oversized batches/queues, tail sampling holding many traces, or overload | Check memory, resource limits, processor state, and per-pod load |
| Exporter succeeds but UI is empty | Query reading wrong backend or wrong query criteria | Compare storage exporter and Query configs; check service/time range/index |
| Traces lost during rollout | In-memory batches unflushed or abrupt pod termination | Check shutdown, termination grace period, and persistent queues |

### Hop-by-hop investigation

**Step 1 — Verify the application emits data.** Confirm the OpenTelemetry SDK is initialized, the exporter is enabled, the endpoint is accurate, and sampling decisions permit traces to be sent. Log the trace ID in the application for correlation.

**Step 2 — Check connectivity to the receiver.** From a network environment with access, verify Service DNS, ports 4317/4318, gRPC/HTTP protocol, TLS, and NetworkPolicy. For OTLP/HTTP, check the signal-specific path `/v1/traces`.

**Step 3 — Check receiver metrics.** Inspect accepted and refused spans per receiver, protocol, and pod. If counts do not rise, data is not arriving or the receiver is rejecting it before entering the pipeline.

**Step 4 — Check processors.** Compare span counts before and after processors. Review filter conditions, memory limiter, tail sampling decisions, and batch configuration. Determine whether dropped spans reflect intended behavior.

**Step 5 — Check the exporter.** Review logs and metrics for send success/failure, retries, queue depth, and latency. If errors increase, verify backend, credentials, TLS, connection limits, and capacity.

**Step 6 — Check storage.** Confirm the backend can write records/indexes, has not exceeded quotas or retention, and that the storage extension uses the right backend configuration. With Kafka, inspect topics and ingester consumer lag.

**Step 7 — Check Query.** Confirm Query reads the same backend the exporter writes to. Search by Trace ID if supported by the API, widen the time range, and verify the service name. A query with the wrong time window can make a trace appear missing.

**Step 8 — Verify after changes.** Resend a test request and compare accepted, sent, storage, and query results. Document which change restored data before rolling out broadly.

## 11. Example: collector receives traces while storage is slow

Suppose three collector replicas receive a combined 30,000 spans/sec. Storage can only sustain 18,000 spans/sec during peak traffic. After a few minutes, the exporter queue steadily rises, send latency climbs, and retries begin appearing.

A controlled response workflow:

1. Confirm accepted spans are still climbing, meaning the receiver is still accepting data.
2. Check processor dropped spans to see whether filters or memory limiter are dropping data.
3. Cross-check exporter sent/failed spans and queue utilization to confirm the bottleneck is at the exporter/downstream.
4. Inspect storage CPU, I/O, write latency, indexing, and connection limits.
5. If storage can be scaled, increase backend capacity and watch whether the queue drains.
6. If absorbing load spikes while storage recovers is necessary, consider Kafka and ingester with appropriate retention/replication.
7. Only adjust sampling after evaluating impact on investigation capability and ensuring policies retain critical error traces.

If the queue is in-memory and the collector restarts while the queue is full, unexported data can be lost. Growing the queue only delays the time until exhaustion; it does not resolve a sustained throughput mismatch. Address the storage bottleneck or introduce a durable buffer layer.

## 12. Configuration and operations checklist

Before promoting Jaeger v2 Collector to production, confirm:

- [ ] SDK sends the right OTLP protocol, endpoint, and signal path.
- [ ] Receiver is declared in the traces pipeline and binds the right interface/port.
- [ ] Resources carry a stable `service.name` and required metadata.
- [ ] Processors are ordered sensibly; memory limiter matches container bounds.
- [ ] Batch size and timeout are tested under representative traffic.
- [ ] Filters and sampling policies do not inadvertently drop traces needed for troubleshooting.
- [ ] Storage exporter points to a backend declared in the storage extension.
- [ ] Query extension reads the same backend the exporter writes to.
- [ ] Queues, retries, acknowledgments, and durability semantics are clearly understood.
- [ ] Kafka topics, encoding, replication, retention, and ingester are monitored if used.
- [ ] Collector replicas have appropriate resource requests/limits, probes, and shutdown grace periods.
- [ ] Tail sampling has Trace ID-based routing when running multiple replicas.
- [ ] Metrics, logs, alerts, and test requests verify the flow from ingest to query.
- [ ] OTLP endpoints and Query/UI are protected with appropriate NetworkPolicies, TLS, and authentication.

## Conclusion

Jaeger v2 Collector is the entry point that receives traces and forwards them into the storage system. Receivers accept OTLP, processors enforce processing policies, and exporters write to storage or route data via Kafka for ingesters to process. Ingestion path quality depends on pipeline configuration, downstream capacity, backpressure, retries, queues, and data acknowledgment semantics. By separating each stage and monitoring received, processed, and exported span counts alongside storage health, operators can scale the collector and systematically track down missing traces.

## References

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 — Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/data-durability/)
- [Jaeger v2 — Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Scaling](https://opentelemetry.io/docs/collector/scaling/)
