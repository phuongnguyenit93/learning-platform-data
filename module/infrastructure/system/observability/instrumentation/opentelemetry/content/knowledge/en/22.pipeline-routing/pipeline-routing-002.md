# Sending One Signal to Multiple Exporters

The OpenTelemetry Collector can route the same telemetry stream to multiple destinations. For example, traces from a Java/Spring Boot application can be sent simultaneously to a live-query backend and a long-term archive; metrics can go to a primary monitoring system and an analytics destination; logs can be forwarded to two storage platforms for operational requirements. In the Collector, the simplest way to perform fan-out is to declare multiple exporters in the `exporters` list of the same signal pipeline.

Fan-out decouples the application from the number of backends and centralizes routing in the Collector. However, each branch adds traffic, cost, and another potential point of failure. You need to understand where data is replicated, which exporter receives which signal type, what happens when one destination slows down or goes down, and how to avoid sending the same data twice to the same backend.

## 1. What is fan-out?

Fan-out is sending a single input data stream to multiple output branches. With the Collector, a pipeline can reference a receiver, a chain of processors, and multiple exporters. After data passes through the processors, the Collector sends the same data stream to all declared exporters.

```mermaid
flowchart LR
    A[Java / Spring Boot] -->|OTLP traces| B[OTLP receiver]
    B --> C[Processors]
    C --> D{Fan-out}
    D --> E[Exporter primary]
    D --> F[Exporter archive]
    E --> G[Query backend]
    F --> H[Long-term archive]
```

For example, a request generates a trace. The Collector receives that trace once, processes it through shared processors, and sends it to both the `primary` and `archive` exporters. The application only needs to send telemetry to the Collector; it does not need to know how many backends sit behind it.

Fan-out does not mean the two exporters split the data in half. In a single-pipeline configuration with two exporters, the typical intent is that each exporter receives a copy of the pipeline's data to forward to its own destination. If you want to split data conditionally—such as sending one group of traces to backend A and another to backend B—you need filters/routing or pipelines designed around those conditions rather than treating the exporter list as a load-sharing mechanism.

## 2. Declaring multiple exporters in one pipeline

Each exporter must have its own configuration in the top-level `exporters` section. Then, list the component IDs in `service.pipelines.<signal>.exporters`.

Example sending traces to two OTLP backends:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 2s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  otlp/primary:
    endpoint: traces-primary:4317
    tls:
      insecure: true
  otlp/archive:
    endpoint: traces-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/primary, otlp/archive]
```

`otlp/primary` and `otlp/archive` are two distinct exporter instances, each with its own endpoint. The exporter list in the traces pipeline contains both IDs, so trace data after the processors is sent to both branches.

These addresses and `insecure: true` are only illustrative for test environments. Production requires proper TLS, authentication, and network policies for each destination. If the two backends use different credentials or CAs, configure them separately on each exporter.

## 3. Component IDs must be unique and of the right type

The Collector identifies components by `type` or `type/name`. Examples:

| Component ID | Meaning |
|---|---|
| `otlp/primary` | OTLP exporter sending to the primary backend |
| `otlp/archive` | OTLP exporter sending to the archive store |
| `debug/inspect` | Debug exporter used to observe data |
| `prometheus/metrics` | Prometheus exporter instance for metrics |

The part before `/` identifies the component type; the part after is the instance name. Each ID must be declared in `exporters` and referenced accurately in the pipeline. You cannot reference `otlp/archvie` if the declared ID is `otlp/archive`.

An exporter must also support the pipeline's signal. A traces exporter cannot be added to a metrics pipeline just because it uses the same OTLP protocol. When using the same exporter type for multiple signals, verify that the component supports each signal and declare the proper instances/configurations.

## 4. Fan-out for traces, metrics, and logs

Each signal can have its own set of exporters. A complete configuration can send traces, metrics, and logs to two telemetry systems:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 2s

exporters:
  otlp/primary:
    endpoint: telemetry-primary:4317
    tls:
      insecure: true
  otlp/secondary:
    endpoint: telemetry-secondary:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/primary, otlp/secondary]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/primary, otlp/secondary]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/primary, otlp/secondary]
```

This example assumes both OTLP exporter instances and both backends support all three signals. If a backend only supports traces or metrics, do not add that exporter to an unsupported signal pipeline. In practice, you can use separate exporters per signal and per destination to control endpoints, protocols, and authentication more clearly.

Not every application sends all three signals. Collector pipelines only process data actually received by a receiver; declaring a `logs` pipeline does not automatically generate log records if the application does not export logs or the Collector has no log-reading receiver.

## 5. Shared processors run before fan-out

In a pipeline, processors declared in the `processors` list process data before passing it to exporters. Therefore, when a pipeline has multiple exporters, the branches typically receive data that has already passed through the same processor chain.

For example, if the Collector deletes `user.email` before batching and then sends to two backends, both branches receive data with that attribute removed:

```yaml
processors:
  attributes/redact:
    actions:
      - key: user.email
        action: delete
  batch:
    timeout: 1s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/redact, batch]
      exporters: [otlp/primary, otlp/archive]
```

This is a suitable choice when the processing policy is the same for all destinations. If the archive backend is allowed to keep certain internal attributes while the query backend must not receive them, a single shared processor cannot selectively keep and remove them for the two branches. You need to split into separate pipelines with distinct processor chains or design appropriate routing/transforms.

## 6. When each branch needs different processing

If each backend needs different data, you can create multiple pipelines for the same signal sharing a receiver. Each pipeline has its own processors and exporters:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch/primary:
    timeout: 1s
  attributes/archive:
    actions:
      - key: archive.retention_class
        value: long_term
        action: upsert
  batch/archive:
    timeout: 5s

exporters:
  otlp/primary:
    endpoint: traces-primary:4317
    tls:
      insecure: true
  otlp/archive:
    endpoint: traces-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces/primary:
      receivers: [otlp]
      processors: [batch/primary]
      exporters: [otlp/primary]
    traces/archive:
      receivers: [otlp]
      processors: [attributes/archive, batch/archive]
      exporters: [otlp/archive]
```

Here the same receiver feeds data into two traces pipelines. The primary branch uses its own batch settings; the archive branch adds an attribute and uses different batch settings. This is pipeline-level fan-out, appropriate when different processing is required before export.

When a receiver is referenced in multiple pipelines, account for the fact that the same data is forwarded into each pipeline. If two pipelines export into the same backend and same tenant, data may be stored twice. Splitting pipelines does not automatically split data; it generally creates an additional processing path for the same input stream.

## 7. Distinguishing fan-out from load balancing

Fan-out sends a copy of the data to multiple destinations to serve parallel purposes. Load balancing distributes items or requests across multiple destinations to share load. The two goals are different:

| Goal | Fan-out | Load balancing |
|---|---|---|
| Each input item | Sent to every configured branch | Typically sent to one selected branch |
| Purpose | Replication, archiving, or parallel analysis | Load distribution and scaling capacity |
| Cost | Scales with the number of receiving branches | Distributes load across destinations |
| Risk | Duplicates if branches write to the same destination | Uneven distribution or imbalance |

If you need to send every trace to both a query backend and an archive, use fan-out. If you have three equivalent endpoints and want to distribute load among them, use a load-balancing mechanism/exporter suited to your Collector architecture rather than listing three exporters in the same pipeline, because that list means sending to all three.

## 8. Multiple exporters do not provide atomic transaction guarantees

Two independent exporters do not form a two-phase commit. There is no guarantee that either both backends receive the data or neither does. One branch can succeed while the other errors, times out, or rejects requests.

For example:

- The primary backend receives the trace and returns success.
- The archive backend is under maintenance and rejects the request.
- The Collector records an error on the archive branch; data may be retried according to exporter/queue settings, or lost if retries/queues can no longer hold it.

Do not infer from the primary dashboard that the archive has also received complete data. Monitor each exporter branch individually and verify at each backend.

Exact retry, queue, and error-reporting behavior depends on the exporter, exporter helper, Collector version, and configuration. A failed branch does not turn fan-out into a mechanism that rolls back an already successful branch. Design completeness checks at each destination if the data has strict retention or compliance requirements.

## 9. Queues, retries, and backpressure per branch

Exporters can use sending queues and retries as supported by the component and configuration. In fan-out, each branch has its own endpoint, ingest rate, timeout, and availability. A slow backend can cause its branch queue to grow even while other branches remain healthy.

Factors to monitor:

- Queue occupancy and capacity for each exporter.
- Export request rate, latency, retries, and failed requests per destination.
- Items dropped when queues fill up or retries expire.
- Collector CPU, memory, and network usage.
- Payload sizes sent to each backend.
- Actual data arrival rate at each destination.

If a branch remains slow for an extended period, decide whether to keep buffering data, shed load, temporarily disable the branch, or accept data loss per policy. In-memory queues can lose data when the Collector restarts; persistent queues require dedicated storage and configuration, along with evaluation of durability, duplicates, and disk capacity.

Do not increase queue sizes indefinitely to mask an under-provisioned backend. Larger queues delay full-queue failures but increase memory/disk usage and data latency.

## 10. Resource impact of adding exporters

Each exporter adds serialization, network requests, authentication, retries, and state tracking. Sending the same trace to three backends can nearly triple outbound traffic compared to one backend, before accounting for compression and payload differences.

Simple estimation example: if a pipeline receives 20 MB of telemetry per second and fans out to two backends, total logical outbound data can be roughly 40 MB/s before compression, protocol overhead, and retries. The Collector needs sufficient network, CPU, and processing capacity to sustain both branches.

When adding an exporter, evaluate:

- Network egress and bandwidth between the Collector and each backend.
- CPU for serialization/compression and TLS handshakes.
- Memory for batches and sending queues.
- Disk if using persistent queues.
- Export latency and timeouts specific to each destination.
- Ingest, storage, and query costs at the backend.
- Retry impact when one backend slows down.

Adding a branch is not just adding a line of YAML. Load-test both when all branches are healthy and when one branch fails.

## 11. Avoiding duplicate sends to the same backend

Duplicates can occur if the same data is sent to the same backend via multiple paths:

- Two exporter instances point to the same endpoint/tenant.
- A pipeline fans out to primary and archive, but both endpoints actually write to the same system.
- The same receiver feeds two pipelines that both export to the same destination.
- The application sends directly to the backend while also sending via the Collector to that same backend.
- Retries after ambiguous response errors when it is unclear whether the backend received the payload.

Before adding an exporter, document the physical destination, tenant/project, dataset, and retention policy. Two different hostnames may write to the same tenant; two identical endpoints may use different namespaces. Verify at the backend using trace ID, metric identity, or log event ID in a test environment.

Do not rely on exporters having different names to conclude data will not duplicate. Component IDs only distinguish configurations inside the Collector; they do not create new namespaces in the backend.

## 12. Resource and attributes across branches

With a single pipeline and shared processors, exporters generally receive the same post-processed Resource and data point/span/log attributes. This ensures backends share the same `service.name`, `service.version`, `service.instance.id`, trace IDs, and metric dimensions.

If backends have different metadata requirements, decide whether data should be modified per branch. For example, an internal backend might need `export.destination=archive`; an external backend should not receive that internal attribute. Use separate pipelines and branch-specific processors if destination-specific transformations are needed.

Do not alter `service.name` solely to distinguish exporters. Resource describes the telemetry-emitting service; backend/export destination is separate routing metadata. If you need to track branches, use Collector internal metrics/logs or intentional metadata without corrupting source identity.

## 13. Security and sensitive data

Fan-out increases the number of systems receiving data, so review access permissions and data policies for each backend. An archive destination may have a longer retention period; an external backend may have different storage regions or user access controls.

Before adding a branch:

- Determine what data types are permitted to be sent to that backend.
- Delete or obfuscate sensitive attributes before fan-out if all destinations must follow the same policy.
- If policies differ by backend, split pipelines and apply branch-specific redaction/filtering before export.
- Use separate TLS and credentials for each destination.
- Restrict read access to secrets and endpoint configurations.
- Do not send payloads, tokens, or personal information to a debug exporter in production.
- Check retention, residency, and access permissions at each backend.

If different redaction rules are required, a shared processor before fan-out is insufficient. You need branch-specific pipelines so data is processed appropriately before reaching each destination. Never send sensitive data to every backend expecting backends to filter it out themselves.

## 14. Selective fan-out

You do not always want to send all data to every exporter. You may need to send error traces to an investigation store while normal traces go only to the primary backend, or send only a subset of metrics to an archive system. This requires filtering or routing based on explicit attributes and policies.

Approaches:

- Use a filter processor to drop unnecessary data before a pipeline.
- Create multiple pipelines for the same signal with distinct processors so each branch receives data per policy.
- Use a routing connector/component supported by your Collector version to distribute conditionally.
- Perform sampling before or at the Collector based on your goals, while understanding the impact on trace completeness.

A list of multiple exporters in the same pipeline is unconditional fan-out: all data traversing the pipeline is sent to those exporters. If conditions are needed, configure appropriate routing/filter components. Do not treat multiple exporters in one list as a load-balancing list or rule engine.

## 15. Example: traces to query and archive backends

A Spring Boot service sends OTLP to the Collector. The Collector normalizes shared Resource/attributes, batches, and sends traces to two destinations:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  attributes/common:
    actions:
      - key: telemetry.pipeline
        value: application-traces
        action: upsert
  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  otlp/query:
    endpoint: traces-query:4317
    tls:
      insecure: true
  otlp/archive:
    endpoint: traces-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/common, batch]
      exporters: [otlp/query, otlp/archive]
```

The application configures OTLP HTTP Protobuf to the Collector:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

The Collector receives HTTP Protobuf on port `4318` and exports OTLP gRPC to both backends on port `4317`. `insecure: true` is for test environments only; production requires TLS and dedicated authentication. Both backends receive the same traces after the shared processors.

## 16. Example: one signal to two different exporter types

A metrics pipeline can send to two different exporter types if both support metrics. For example, sending metrics to an OTLP backend and a Prometheus exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:
    timeout: 5s

exporters:
  otlp/metrics_backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: true
  prometheus/metrics:
    endpoint: 0.0.0.0:9464

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/metrics_backend, prometheus/metrics]
```

The OTLP exporter pushes metric data to a backend; the Prometheus exporter exposes an endpoint for Prometheus to scrape. These are two different delivery mechanisms for the same metrics stream. Check the Prometheus exporter of your Collector distribution and that version's name/unit/temporality conversion rules. Do not assume metric names and histogram representations will be identical to OTLP.

## 17. Testing each exporter branch

After configuring fan-out, verify each branch independently. Do not check only one backend.

Testing procedure:

1. Send a trace with a known trace ID from the Java/Spring Boot application.
2. Confirm the Collector receives the trace through the receiver.
3. Inspect debug output or internal telemetry to confirm data passes through the shared processors.
4. Query the primary backend and confirm the trace ID appears once per backend semantics.
5. Query the archive backend and confirm the same trace ID appears.
6. Compare Resource, attributes, events, links, and timestamps between the two destinations.
7. Stop one backend in a test environment; observe the remaining branch, export errors, retries, and queues.
8. Restore the failed backend and confirm whether data is retried or if dropped items need to be accounted for.
9. Test the case where two exporters accidentally point to the same tenant to catch duplicates.
10. Measure CPU, memory, network egress, and export latency while both branches are active.

For metrics, use a set of measurements with known count/sum and confirm each backend receives the expected type, unit, and temporality. For logs, send a unique log marker and check the record count at each destination. If a backend converts formats, compare semantics rather than just field names.

## 18. Monitoring the health of each branch

Each exporter needs independent monitoring. Operational signals should include:

- Export success/failure per exporter instance.
- Request latency and retry count.
- Queue size, queue capacity, and dropped items.
- Receiver accepted/refused counts.
- Collector memory and memory limiter status.
- Network egress per destination.
- End-to-end latency from ingest time to backend queryability.

Collector internal metric names can vary by version and distribution. Inspect the internal telemetry of your running binary and attach sufficient labels/Resource to distinguish exporter branches. Do not put credentials or sensitive data into labels.

If one backend has a different SLA, set separate alerts for that branch. Do not use primary success to infer that the archive is healthy.

## 19. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Only one backend receives data | Wrong exporter ID, exporter does not support signal, or endpoint error | Check component ID, exporter logs, and endpoint for each branch |
| Both backends receive data twice | Two pipelines or exporter paths write to the same destination | Redraw routing, check tenant/dataset and trace IDs |
| Primary works, archive lags | Archive backend is slow, queue is full, or retries take long | Check queues, retries, export latency, and archive capacity |
| One exporter increases Collector memory | Queue/buffer for the slow branch is growing | Set queue limits, appropriate persistent storage, and backpressure policy |
| Two backends have unexpected different Resources | Separate pipelines/processors or different mappings | Compare Resource and processor chains per branch |
| Archive is missing attributes | Shared processor deleted or transformed them before fan-out | Use separate pipelines if policies require different data |
| Backend receives wrong histogram/name | Exporter converts OTLP to another format | Check mapping, temporality, units, and native histogram support |
| Data lost during long backend outage | Queue insufficient or retries expired | Evaluate persistent queues, capacity, and retention |
| Bandwidth spikes after adding exporter | Fan-out multiplies outbound traffic | Estimate bytes/s, measure egress, and re-evaluate destination count |
| One branch has no alert yet data is lost | Only primary backend is monitored | Create per-exporter health/lag/error monitoring |

## 20. Pre-production checklist

- [ ] Each exporter instance has a unique component ID and is fully declared.
- [ ] Each exporter supports the pipeline's signal.
- [ ] The exporter list represents intentional fan-out, not mistaken load balancing.
- [ ] Destination backend, tenant, and dataset are documented for every branch.
- [ ] Shared processors only apply transformations valid for all destinations.
- [ ] If different processing is required, pipelines/processors are split by branch.
- [ ] TLS, CA, headers, and credentials are configured separately per destination.
- [ ] Queue, retry, timeout, and persistent storage match each backend's SLA.
- [ ] CPU, memory, network egress, and ingest costs for fan-out have been evaluated.
- [ ] Checked for duplicates caused by multiple pipelines or multiple exporter paths.
- [ ] Verified traces/metrics/logs at each backend.
- [ ] Separate dashboards/alerts exist for export failures, lag, queues, and dropped data per branch.
- [ ] Tested single-backend failure and recovery scenarios.
- [ ] Rollback plan exists for exporter branches when needed.

## 21. Design principles

To send one signal to multiple exporters, declare each exporter instance at the top level and list all component IDs in `service.pipelines.<signal>.exporters`. Exporters in the same pipeline receive data after the shared processor chain. This approach works when destinations require identical telemetry content; if each destination needs different filtering, redaction, or transformations, create separate pipelines for the same signal with distinct processors.

Fan-out is replicating data to multiple destinations—not load balancing and not an atomic transaction. Each branch has its own endpoint, TLS, queue, retries, ingest capacity, and failure state. Clearly identify backends/tenants, avoid multiple paths writing to the same destination, monitor each exporter, and test when one branch goes down. With clear ownership and monitoring, the Collector can distribute traces, metrics, or logs from Java/Spring Boot applications to multiple systems while maintaining control over integrity, cost, and latency.
