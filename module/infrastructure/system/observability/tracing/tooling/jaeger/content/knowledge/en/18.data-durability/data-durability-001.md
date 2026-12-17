# Distinguishing Accepted, Queued, and Stored Spans

When an application sends traces to Jaeger, a successful OTLP response does not necessarily mean the spans have been durably written to storage. The data may only have been accepted by the receiver, sitting in the batch processor, waiting for the exporter to send, acknowledged for writing by the backend, or already queryable. These are distinct milestones along a span's path.

In Jaeger v2, the processing pipeline is based on the OpenTelemetry Collector. A span traverses multiple components: the application's SDK/exporter, the OTLP receiver, processors, the Jaeger storage exporter, and the storage backend. When queues, retries, or asynchronous storage are used, the moment the system acknowledges receipt can occur earlier than the moment the data is written to the backend.

To evaluate data durability, four states must be clearly distinguished:

1. **Accepted**: the receiver and pipeline have received the request/spans according to the receiving component's semantics.
2. **Queued**: the spans have been placed into a batch or queue waiting for further processing/sending.
3. **Write acknowledged**: the exporter/backend has confirmed the write operation according to the storage protocol.
4. **Durable and searchable**: the data meets the backend's durability guarantees and has appeared in the query path.

These states should not be lumped together under a generic concept of "sent". When traces go missing after a restart or when Jaeger cannot find the data, knowing which milestone a span reached helps pinpoint the exact component responsible.

## Path of a Span in Jaeger v2

A simplified flow can be represented as follows:

~~~mermaid
flowchart TD
    A["Application creates span"] --> B["SDK batch / exporter"]
    B --> C["OTLP receiver"]
    C --> D["Processors / batch"]
    D --> E["Exporter queue (if configured)"]
    E --> F["Jaeger storage exporter"]
    F --> G[("Elasticsearch / OpenSearch / other backend")]
    G --> H["Index / refresh / query"]
    H --> I["Jaeger Query and UI"]
~~~

Each arrow is a boundary that requires evidence. Checking only application logs or the OTLP HTTP response status reveals only part of the path.

| Milestone | Component | What has happened | What cannot yet be concluded |
| --- | --- | --- | --- |
| Span created | Instrumentation / SDK | Application created the span in-process | Span has been sent out of the process |
| Exported from SDK | OTLP exporter | SDK sent the request and received a response | Storage has durably written it |
| Receiver accepted | OTLP receiver | Collector/Jaeger received the data into the pipeline | Downstream exporter has finished writing |
| Processor/batch | Collector processors | Span has been processed or grouped into a batch | Batch has been flushed to storage |
| Queue accepted | Exporter queue | Queue accepted the item for later sending | Item cannot be lost on process/host failure |
| Backend write acknowledged | Storage exporter/backend | Backend confirmed the write operation | Document is searchable or safely replicated |
| Searchable | Index/query path | Jaeger Query can read the data | Data will survive every failure scenario |
| Durable | Storage durability policy | Data meets the backend's durability guarantee | Data is kept indefinitely; retention still applies |

## 1. A Created Span Is Not Equivalent to an Exported Span

Instrumentation creates spans in the application process. A span may sit in the SDK memory buffer or batch processor before the exporter sends it.

Situations where spans have not left the application:

- The sampler decided not to keep the trace.
- The SDK was not initialized or the exporter was not registered.
- The batch queue has not reached its send threshold and the flush interval has not elapsed.
- OTLP endpoint, DNS, TLS, or authentication failed.
- The application exited abruptly before the SDK flushed.
- The shutdown hook was not invoked or the process was killed before export completed.

With the OpenTelemetry SDK, distinguish between a span ended via `span.end()` and a span actually transmitted by the exporter. `span.end()` completes the span lifecycle inside the SDK; it does not confirm that the Collector received the data.

### Flushing on Application Shutdown

With the Java SDK, close the `TracerProvider` or invoke shutdown cleanly according to the lifecycle so that `BatchSpanProcessor` has a chance to flush queued spans. In Kubernetes, `terminationGracePeriodSeconds` must be long enough for the application to stop accepting requests, finish in-flight processing, flush telemetry, and exit.

Illustrative example:

~~~java
OpenTelemetrySdk openTelemetry = ...;

Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    openTelemetry.close();
}));
~~~

The snippet above only illustrates closing the SDK when the JVM exits. Production applications should manage the SDK via the framework's lifecycle, ensure shutdown hooks are not bypassed, and allow sufficient container termination time. Do not assume a close call always succeeds if the process is OOM-killed, the node loses power, or `SIGKILL` is sent.

## 2. Receiver Accepted: OTLP Has Been Received

The OTLP receiver accepts requests over gRPC or HTTP/protobuf. If the request is valid and the pipeline accepts the data, the receiver can return a success response to the exporter.

A success response is an important signal: the request has crossed a transport boundary and was handled by the receiver according to its contract. However, its exact meaning depends on the pipeline structure and downstream components.

In a synchronous pipeline, the receiver may wait for the consumer to return a result and propagate downstream errors back to the client. When a processor or exporter operates asynchronously, however, data may be placed into a buffer/queue and the receiver returns success before the backend finishes writing.

### OTLP Success and Partial Success

OTLP can return a success status or a partial success response. Partial success indicates that part of the data was rejected; for traces, the response can provide the count of rejected spans and a descriptive message. Therefore, do not check only HTTP 200 or gRPC OK while ignoring the response body.

When the SDK or gateway logs a partial success response:

- Record the number of rejected spans if available.
- Read the error message to identify size limits, invalid data, or other causes.
- Reconcile the number of sent spans against the number of spans accepted by the receiver.
- Inspect receiver logs and telemetry to find the root cause.

An OTLP request containing multiple spans can be partially processed. Do not conclude that every span in the request was accepted solely from an overall response status.

### Receiver Acceptance Is Not Storage Commit

Example:

~~~text
10:00:00.000  SDK sends OTLP Export request
10:00:00.010  Jaeger receiver receives request
10:00:00.012  Batch processor accepts batch and returns control
10:00:00.013  OTLP exporter receives success response
10:00:01.000  Batch processor flushes to storage exporter
10:00:01.020  Backend acknowledges write
10:00:01.500  Search index updates and trace appears in query
~~~

In this example, the application receives success at 10:00:00.013, while the backend only acknowledges the write at 10:00:01.020. This gap is normal when the pipeline uses batching or queuing. If the Collector restarts during that window, the outcome depends on whether the data resides in a memory queue or a persistent queue.

## 3. Queued Spans: Batch and Exporter Queue

The Collector can hold spans in different buffers:

- **Batch processor**: groups spans to reduce overhead and send in batches.
- **Exporter sending queue**: holds requests waiting for the exporter to send to the backend or next endpoint, if the exporter supports queuing.
- **Persistent queue**: stores items to disk storage so they can be recovered after certain types of restarts.

These mechanisms serve different goals. The batch processor optimizes performance; the sending queue decouples ingestion rate from write rate; the persistent queue improves recoverability when a process stops.

### Batch Processor Is Not a Durable Queue

The batch processor typically holds data in memory. Parameters such as `send_batch_size`, `send_batch_max_size`, and `timeout` determine when a batch is sent and its size.

~~~yaml
processors:
  batch:
    timeout: 5s
    send_batch_size: 512
    send_batch_max_size: 1024
~~~

This example accumulates data according to the configured thresholds and dispatches a batch when the timeout or size condition is met. It does not write batches to disk. If the process is killed before the batch is forwarded downstream, data remaining in memory can be lost.

### Exporter Queue

Some OpenTelemetry Collector exporters support `sending_queue`. A queue helps absorb bursts when the backend is slow or temporarily unreachable. When the queue is full, the behavior may be to block, retry, or drop depending on configuration and exporter capabilities.

Illustrative example for an exporter that supports the exporter-helper queue:

~~~yaml
exporters:
  otlp/next_hop:
    endpoint: otel-gateway:4317
    sending_queue:
      enabled: true
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
~~~

This is an example for an OTLP exporter that supports these options; do not copy the configuration verbatim to every exporter. Check the documentation for the specific exporter in use. The Jaeger storage exporter may have a different structure and queuing capabilities than the OTLP exporter.

An in-memory queue only protects data from brief delays while the process remains running. It does not guarantee data survival across restarts, crashes, or node failures.

### Queue Full and Back-Pressure

When the backend writes slower than spans arrive, the queue grows. If the queue reaches its limit:

- The exporter may block the pipeline to apply back-pressure.
- Requests from the receiver may slow down or fail.
- Retries may prolong and consume resources.
- Data may be dropped if the configuration or component cannot continue accepting items.

Monitor queue size/capacity, enqueue failures, send failures, retry counts, and dropped item counts. Exact metric names depend on the Collector and exporter versions; inspect the internal telemetry exposed in your deployment.

Increasing queue size only delays when it fills up. If the backend has lower throughput than ingestion over a sustained period, the queue will still fill and consume more RAM or disk. Address the backend bottleneck, increase write capacity, or perform controlled ingestion reduction.

## 4. Persistent Queue: Data Queued on Disk

Some exporters support backing the sending queue with a storage extension such as `file_storage`. When the queue is configured to use disk storage, items already written to the persistent queue can be recovered after the Collector process restarts.

Illustrative example with an OTLP exporter:

~~~yaml
extensions:
  file_storage/trace_queue:
    directory: /var/lib/otelcol/trace-queue

exporters:
  otlp/next_hop:
    endpoint: jaeger-collector:4317
    sending_queue:
      enabled: true
      storage: file_storage/trace_queue
    retry_on_failure:
      enabled: true

service:
  extensions: [file_storage/trace_queue]
~~~

This is a skeleton configuration; TLS, authentication, retries, queue capacity, and pipelines must be completed according to the Collector version. The exporter must support a persistent sending queue, and the storage extension must be declared in `service.extensions`.

A persistent queue only improves durability for items successfully written into the queue. It cannot rescue spans still sitting in an SDK buffer, batch processor, or preceding in-memory queue. Nor does it protect by itself against disk loss, volume deletion, filesystem corruption, or node failure if the underlying volume lacks corresponding durability.

### Using Persistent Volumes in Kubernetes

If the Collector runs in Kubernetes, the persistent queue directory must reside on a volume with an appropriate lifecycle:

- Use a PersistentVolumeClaim if the queue must survive Pod recreation.
- Ensure the container has write permissions to the directory.
- Provision capacity for bursts and backend disconnection durations.
- Monitor disk usage and alert before the volume fills up.
- Do not use `emptyDir` if the requirement is to retain the queue across Pod replacement; `emptyDir` is bound to the Pod lifecycle.
- Check access modes and volume attachment strategies when running multiple replicas.

Do not share the same queue directory across multiple Collector processes unless the storage extension and backend filesystem are specifically designed for that model. Typically, each replica requires its own queue directory.

## 5. Exporter Written: Backend Write Acknowledgement

After processors and queues forward spans to the exporter, the exporter calls the storage backend. In Jaeger v2, the storage exporter writes traces to the backend configured in the Jaeger Storage Extension, such as memory, Elasticsearch, or OpenSearch.

When the exporter reports success, it usually means the backend accepted the write operation according to the protocol used by the exporter. The level of durability guaranteed after acknowledgement depends on the backend and its configuration.

### Elasticsearch/OpenSearch Bulk Response

Backends typically receive multiple documents via bulk requests. A bulk HTTP response can succeed at the request level while containing errors at the individual item level. Inspect item-level results, succeeded/failed document counts, and mapping or rejection errors.

Common scenarios:

- The backend rejects writes because the cluster is overloaded or the thread pool queue is full.
- Indices are read-only due to disk watermarks.
- Mapping conflicts or invalid documents.
- Authentication/authorization denies write access.
- Shard unavailable or replica not functioning.
- Timeouts leave the client uncertain whether the request was committed.

Do not check only the HTTP status of a bulk request. Read the response body, exporter logs, and backend logs to verify whether each document was written.

### Write Acknowledged Does Not Guarantee Searchable

Elasticsearch/OpenSearch can accept a document without it appearing in search immediately because index refresh runs periodically. This is a delay between write and search visibility, not necessarily data loss.

Distinguish between:

- **Write acknowledgement**: the backend has confirmed the write operation.
- **Refresh/search visibility**: the document has appeared in search results.
- **Durability**: the data satisfies the backend's translog, filesystem, replica, and recovery policies.

Do not force a refresh after every span just so traces appear instantaneously; doing so can severely degrade throughput. Use an appropriate refresh interval and accept a controlled search delay.

## 6. When Can a Span Be Called Durable?

There is no single signal from OTLP that proves a span is durable across every backend. To consider a span durable, you must know that the backend confirmed the write under the chosen durability configuration and that the data is recoverable under the defined failure model.

### With Memory Storage

Memory storage holds data only in the RAM of the Jaeger process. When the process restarts, crashes, or the Pod is replaced, traces can be lost. A successful write by the exporter to memory storage does not create disk persistence.

### With Elasticsearch/OpenSearch

Durability depends on factors such as:

- Translog durability and fsync policy.
- Replica count and shard state at write time.
- Acknowledgement conditions required by the write request.
- Underlying filesystem and storage volume.
- Node/cluster recovery capability and snapshots.

A write acknowledgement does not mean the data has been snapshotted. Nor do replicas replace backups: accidental index deletion or logic errors can replicate across replicas.

### With Other Backends

Each backend has its own semantics for write acknowledgement, replication, flush, and recovery. Use the backend's official documentation to determine the conditions under which data is considered durable. Do not apply Elasticsearch translog semantics by default to Cassandra, Kafka, or memory storage.

## A Stored Span Does Not Mean a Complete Trace

A trace consists of multiple spans that may be sent from multiple services and multiple processes. A successfully stored span only proves that specific span reached storage. The overall trace can still miss other spans because:

- A downstream service has not sent its spans yet.
- One service uses a different sampler or decided to drop the trace.
- Context propagation broke and the downstream service started a new trace ID.
- Part of an OTLP request experienced partial success.
- A filter processor or tail sampling dropped some spans/traces.
- One service's queue or exporter failed.
- Spans arrived late after the operator already queried the trace.

Jaeger Query displays a trace with whatever spans have been stored at the time of the query. There is no universal signal indicating that every service has finished sending all spans for that trace. Evaluating trace completeness requires cross-checking instrumentation, propagation, sampling, and export status across the involved services.

## Monitoring Acceptance, Queueing, and Write Milestones

An operational dashboard should track signals at each layer:

| Layer | Signals to monitor | Failure indicators |
| --- | --- | --- |
| SDK | Export success/failure, dropped spans, queue/flush | Export timeouts, spans lost on shutdown |
| OTLP receiver | Request count, accepted/rejected spans, receiver errors | Partial success, payload rejection |
| Processor | Batch size, memory limiter refusal, processor errors | Growing buffers, drops, or back-pressure |
| Exporter queue | Queue size/capacity, enqueue failure, retries | Queue nearly full or full |
| Exporter | Send success/failure, request latency, retry count | Backend timeouts, rejected writes |
| Storage backend | Bulk item errors, shard health, disk watermark, write latency | Read-only indices, unavailable shards |
| Query/index | Refresh lag, query latency, search failures | Written but not yet searchable |
| Process/container | RSS, heap, disk, restarts, OOMKilled | Memory queue or persistent volume data loss |

Metric names may vary across Collector, exporter, and Jaeger distributions. Check the Collector telemetry endpoint, backend metric catalog, and component logs before writing alerts against a specific metric name.

### End-to-End Count Reconciliation

When investigating missing spans, compare figures over the same time window and in the same units:

1. Spans created or exported by the SDK.
2. Spans accepted and rejected by the receiver.
3. Spans dropped by filter processors or sampling.
4. Items enqueued and items sent out of the queue.
5. Documents acknowledged as written by the backend and failed items.
6. Traces/spans found by queries after refresh.

Do not compare application request counts against backend span counts without accounting for sampling, span kind, retries, and spans per request. One request can generate multiple spans, while sampling may drop a portion of traces.

## Investigation Procedure: OTLP Returns Success but Trace Does Not Appear

Suppose the application sends OTLP and logs `Export succeeded`, yet Jaeger UI cannot find the trace.

1. Record the trace ID, span ID, service name, and timestamp from application logs.
2. Verify whether the SDK sampler kept the trace and whether the SDK exported the corresponding span.
3. Check the OTLP response, including partial success and rejected spans.
4. Inspect receiver logs/metrics to confirm the request reached the intended Collector.
5. Check the batch processor and memory limiter; determine whether spans could still be buffered or were dropped.
6. Inspect the exporter queue, retries, and queue overflow.
7. Check whether the storage exporter reported write success or if the backend rejected bulk items.
8. Verify that the index has refreshed and the Query Extension is reading from the right backend/alias.
9. Query directly by trace ID and compare the span timestamp against the time range.
10. If data previously existed and disappeared, check retention, ILM/ISM, or index cleaner jobs.

~~~mermaid
flowchart TD
    A["OTLP export returns success"] --> B{"Did receiver get the span?"}
    B -->|"No"| C["Check endpoint, network, TLS, and client"]
    B -->|"Yes"| D{"Did processor/queue hold or drop the span?"}
    D -->|"Yes"| E["Check batch, memory limiter, queue, and retries"]
    D -->|"No"| F{"Did storage exporter write successfully?"}
    F -->|"No"| G["Check backend rejection, auth, shards, and disk"]
    F -->|"Yes"| H{"Is the trace searchable?"}
    H -->|"Not yet"| I["Check refresh, alias, query backend, and time range"]
    H -->|"Yes"| J["Reconcile trace ID and missing spans"]
~~~

If the queue is persistent, also verify that file storage survived on the volume after restart, access permissions, disk capacity, and queue recovery logs. If the queue is in-memory, a restart while items remain queued can lose data.

## Example Pipeline Configuration and How to Interpret Acknowledgement

A simple Jaeger v2 pipeline can receive OTLP and write directly to a memory backend in a test environment:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

extensions:
  jaeger_storage:
    backends:
      traces_local:
        memory:
          max_traces: 10000

  jaeger_query:
    storage:
      traces: traces_local

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_local

processors:
  batch:
    timeout: 2s

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

In this illustrative configuration:

- The OTLP receiver ingests spans.
- The batch processor can hold spans in memory until flushed.
- The Jaeger storage exporter writes spans to the memory backend.
- The Query Extension reads the same backend to serve Jaeger UI/API.

If the client receives OTLP success while the spans are still in the batch processor, the data has not yet been written to memory storage. Once the storage exporter finishes writing, the trace becomes queryable. However, because the backend is in-memory, traces are still lost when the process restarts. This clearly illustrates the difference between accepted, queued, written, and durable.

In production, replace memory with a durable backend, configure security, resource limits, retries/queues according to exporter capabilities, and monitor write acknowledgements. Do not treat this example configuration as production-ready.

## Designing Data Durability Targets

To choose appropriate protection levels, define the failure model first:

| Failure to withstand | Mechanism to consider | Remaining limitations |
| --- | --- | --- |
| Backend slow for a few seconds | Batch and bounded sending queue | Buffer can fill if the outage lasts longer |
| Collector restart | Persistent queue on durable volume | Spans not yet in the persistent queue can still be lost |
| Pod replacement | PVC or external storage queue outside Pod | Node/volume loss still requires replication/backup |
| Backend node failure | Backend replication and shard allocation | Depends on acknowledgement settings and replica state |
| Accidental index deletion | Snapshots/backups and restore procedure | Snapshots have lag and require restore testing |
| Full cluster loss | Off-cluster backups/snapshots in another failure domain | Requires DR plan and RPO/RTO targets |
| Abrupt application termination | SDK shutdown/flush and adequate termination period | Does not protect against SIGKILL/OOM or instant node loss |

RPO (Recovery Point Objective) defines the maximum acceptable data loss; RTO (Recovery Time Objective) is the target time to restore service. Queues, replication, and snapshots address different failure modes; no single mechanism replaces all the others.

## Best Practices

- Log trace ID and span ID to correlate the same span across layers.
- Distinguish between a span ended in the SDK and a span successfully exported.
- Inspect OTLP response bodies and partial success, not just HTTP/gRPC status codes.
- Treat the batch processor as a performance optimization buffer, not a durable queue.
- Only enable an exporter sending queue if the specific exporter supports it; verify full-queue behavior.
- Use a persistent queue on a durable volume if enqueued items must survive restarts.
- Set queue, retry, and disk limits to prevent unbounded queue growth.
- Monitor enqueue failures, dropped spans, exporter errors, backend rejections, and queue utilization.
- Check bulk item errors rather than only inspecting the overall HTTP status.
- Distinguish write acknowledgement from search visibility after refresh.
- Define durability according to backend semantics and the failure model, rather than inferring it from OTLP success.
- Use replication and snapshots/backups for distinct layers of protection.
- Test restarts, queue recovery, backend outages, and restores in staging.
- Distinguish a single stored span from a complete trace containing all spans from every service.
- Configure adequate timeouts/shutdown budgets so the SDK and Collector have time to flush data.
- Never log payloads, tokens, passwords, or personal data in spans/logs during investigation.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Storage](https://www.jaegertracing.io/docs/2.23/storage/)
- [OpenTelemetry – Collector configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Protocol – OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry – SDK trace concepts](https://opentelemetry.io/docs/concepts/signals/traces/)
- [Kubernetes – Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
