# Designing the Path from Receiver to Data Store

In Jaeger v2, trace data passes through an OpenTelemetry Collector-based pipeline before being written to storage. The pipeline defines which receiver ingests the data, which processors inspect or transform spans, which exporter forwards data to the destination, and which extensions provide supporting services such as storage or query. Designing the path properly helps control data before storage, decouple the ingest point from the backend, scale with load, and pinpoint where traces are rejected or dropped.

A basic trace pipeline looks like this:

~~~text
OpenTelemetry Application
        |
        | OTLP/gRPC or OTLP/HTTP
        v
Receiver
        |
        v
Processors in configured order
        |
        v
Exporter
        |
        v
Jaeger storage backend
        |
        v
Jaeger Query / UI
~~~

The receiver, processor, and exporter form the data processing path. The storage extension declares the backend used by the exporter; the query extension provides the ability to query stored data. Query is not a step in the traces pipeline: it reads the data store after ingest completes.

## 1. Components Making Up a Pipeline

### Receiver: the data ingestion point

A receiver accepts telemetry from an application or an upstream system, decodes the protocol, and forwards the data into the corresponding pipeline. With Jaeger v2, OTLP is usually the primary ingest protocol:

- OTLP/gRPC typically listens on port 4317.
- OTLP/HTTP typically listens on port 4318.

These ports are common defaults and can be changed in configuration. A receiver must be declared in configuration and referenced in the pipeline of the corresponding signal. Declaring a receiver without adding it to a service pipeline does not create an active ingest path.

The receiver is also the first boundary to monitor when investigating errors. A request may fail to reach Jaeger due to DNS, Service, TLS, or network issues; or it may reach the receiver and be rejected because of malformed payloads or exceeded limits. Therefore, you need to distinguish the number of requests arriving at the endpoint from the number of spans actually accepted by the receiver.

### Processor: processing data before export

A processor receives telemetry from the receiver or the preceding processor, then forwards the processed data. Common processors for traces:

| Processor | Purpose | Notes |
|---|---|---|
| memory_limiter | Limits Collector memory pressure | Place early in the pipeline; not a tool for truncating spans |
| batch | Groups spans into batches to reduce export overhead | Usually placed near the end of the pipeline |
| attributes | Adds, modifies, or deletes span attributes | Avoid accidentally overwriting identifying data |
| resource | Adds or modifies resource attributes | service.name should be stable per logical service |
| filter | Drops telemetry based on conditions | Can cause spans to disappear intentionally |
| transform | Transforms data according to rules | Verify expressions and data types before applying |
| tail_sampling | Decides to keep a trace after observing its spans | Requires routing spans of the same trace to the same processing instance |

Processors run in the order declared in the pipeline. The order affects the outcome: if filter runs before transform, filter conditions see the original data; if transform runs before filter, conditions can rely on the modified values. The memory limiter is usually placed at the start of the pipeline to protect the Collector before steps that may consume additional memory; batch is usually placed at the end to group data after processing.

### Exporter: forwarding data to the destination

An exporter sends data that has passed through processors to the backend or next system. In Jaeger v2, the Jaeger storage exporter writes traces to the backend declared in the storage extension. Depending on the distribution, the Collector may include additional exporters to forward traces to Kafka or another Collector.

The exporter is a critical operational boundary. The receiver may accept data successfully while the exporter still fails due to an unavailable backend, authentication errors, timeouts, write limits, or storage misconfiguration. When evaluating ingest, you must monitor both accepted spans at the receiver and sent/failed spans at the exporter.

### Extension: services and functions outside the pipeline

Extensions provide shared functionality or supporting services for the process. In Jaeger v2, common extensions are:

- jaeger_storage: declares one or more trace storage backends.
- jaeger_query: configures storage access and provides the query API/UI.
- Other extensions if required by the distribution and architecture.

Extensions are declared in the `extensions` block and must be enabled in `service.extensions`. Declaring an extension without enabling it is not enough for that service to run. Extensions are not listed in `receivers`/`processors`/`exporters` of the traces pipeline because they are not a span-forwarding step.

## 2. From Component Declaration to an Active Pipeline

An OpenTelemetry Collector configuration has two parts that must be read together:

1. The `receivers`, `processors`, `exporters`, and `extensions` blocks define components along with their parameters.
2. The `service` block wires components into pipelines and enables extensions.

A component can be declared without being used. For example, declaring an OTLP receiver without referencing it in `service.pipelines.traces` will not create a trace ingest path. Similarly, a declared exporter that is not in the pipeline will not receive data. If the query extension is not enabled in `service.extensions`, the query API/UI may not start as expected.

Component names usually take the form of a type and an instance name. When a component has only one instance, the name is typically simple such as `otlp` or `batch`. If there are multiple instances of the same type, the identifier must distinguish them; the pipeline references that exact instance. The component name must exist in the running binary/image and match the release schema.

## 3. Minimal Jaeger v2 Trace Pipeline Example

The following example illustrates a local ingest path from OTLP to memory storage. Memory storage is suitable for testing pipelines and queries in test environments; data is not persistent when the process stops or restarts.

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: local
      traces_archive: local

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
    spike_limit_mib: 256
  batch:
    send_batch_size: 1024
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

The path in this example:

1. The OTLP receiver receives traces over gRPC or HTTP.
2. `memory_limiter` controls the Collector's memory usage.
3. `batch` groups spans before exporting.
4. `jaeger_storage_exporter` writes traces to the `local` backend declared in `jaeger_storage`.
5. `jaeger_query` uses the same backend to serve trace search and viewing.

Component names and configuration fields must be verified against the specific Jaeger v2 image/build. Some distributions may not package every receiver, processor, or exporter from the OpenTelemetry Collector. A production backend configuration also needs to replace memory storage with a supported storage type and declare the required connection details, authentication, TLS, retention, and resources.

Do not treat successful process startup as proof that the entire path works. Send a sample trace, verify that the receiver accepts data, the exporter writes successfully, and the Query API finds the trace.

## 4. Choosing Processor Order

Processor order should reflect processing goals and the impact of each step.

A common sequence:

~~~text
OTLP receiver
    |
    v
memory_limiter
    |
    v
resource / attributes / transform
    |
    v
filter or sampling
    |
    v
batch
    |
    v
storage exporter
~~~

This is a reference order; the actual pipeline depends on data policy:

- **memory_limiter first:** limits memory pressure as data begins entering the pipeline.
- **Normalize resource/attributes:** add or modify metadata before using it in filter or sampling conditions.
- **Filter:** drop unneeded data, such as spans from health checks if policy requires.
- **Sampling:** decide which traces to keep according to a head or tail sampling policy suited to the architecture.
- **Batch last:** group the remaining spans after processing steps.

Do not delete or overwrite `service.name` arbitrarily. If the resource lacks `service.name`, you can add it using clear rules; if a value already exists, define a precedence policy. Assigning all spans to the same service breaks the service graph and hinders troubleshooting.

### Batch is not a span size limit

The batch processor groups multiple spans for efficient export. `send_batch_size` is typically the threshold that triggers sending a batch; if you need to cap the maximum batch size, check the corresponding field such as `send_batch_max_size` in the component version in use. Reducing batch size can help handle requests containing too many spans, but it does not make a single span with overly large attributes smaller.

Batch also does not guarantee that the exporter has written durably. It only controls how data is grouped and forwarded inside the pipeline. When the exporter or storage encounters errors, check retries, the sending queue, and backpressure behavior of the specific component.

## 5. Filtering and Transforming Data Before Storage

Filtering is useful when an organization has a policy to drop certain spans that do not serve investigations. For example, you can drop high-frequency health checks or spans from internal endpoints with no observability value. However, an incorrect filter condition can drop important traces.

Before enabling a filter:

1. Identify the exact attribute and data type used in the condition.
2. Check the percentage of spans that would be dropped on test data.
3. Ensure the filter does not drop error spans or traces needed for investigations.
4. Monitor the dropped spans metric after deployment.
5. Keep the configuration version and rollback capability.

The attributes and transform processors can normalize data, remove sensitive fields, or add environment labels. Do not put tokens, cookies, authorization headers, request bodies, or personal information into traces. When referencing a business record is necessary, record only an identifier approved by data policy.

If you change attributes used for querying, check existing dashboards, alerts, and queries that depended on the old name. Transforming data in the pipeline can affect compatibility with downstream analysis tools.

## 6. Placing Sampling in the Right Spot

Sampling can happen at multiple layers:

- **Head sampling in the SDK:** decided when the trace starts. Dropped traces are not sent to the receiver.
- **Sampling in the Collector:** decided after the receiver has received data. Can reduce data before writing to storage.
- **Tail sampling:** decided based on spans of the trace, for example keeping error traces or high-latency traces.

Tail sampling requires sufficient spans to make a decision. If spans of the same trace are distributed across multiple Collector instances, each instance may see only part of the trace and make the wrong decision. You must configure trace-ID-based routing so that spans of the same trace reach the same tail-sampling processor, or use a dedicated gateway/collector architecture capable of maintaining trace affinity.

An illustrative architecture:

~~~text
Application
   |
   v
Gateway collector receiving OTLP
   |
   v
Route by trace ID
   |
   v
Tail-sampling collector
   |
   v
Batch
   |
   v
Jaeger storage
~~~

Tail sampling typically requires memory to hold incomplete traces along with a decision wait time to wait for late-arriving spans. If the wait time is too short, traces may be decided before enough spans arrive; if too long, memory usage grows. You should test with span arrival latency and ordering under realistic workloads.

Do not drop tail sampling into an arbitrary distributed pipeline and assume traces are always complete. Verify load balancing, routing keys, replica count, rebalancing, and late-arriving spans before putting the policy into production.

## 7. One Receiver Can Feed Multiple Destinations

The Collector supports configuring multiple exporters in the same pipeline to fan out data. For example, a trace stream can both write to Jaeger storage and forward a copy to a downstream system if the architecture and components support it.

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, otlp/secondary]
~~~

The snippet above only illustrates how to declare multiple exporters. The `otlp/secondary` component must be declared in the `exporters` block, the destination endpoint must be reachable, and the component must be present in the image. Two destinations can have different latencies, errors, and retry policies.

Fan-out increases network traffic and processing cost. If one exporter is slow or failing, whether processing continues or backpressure occurs depends on the fan-out mechanism and configuration of the Collector version. Monitor errors per exporter, not just total spans received. Avoid sending the same traces to multiple backends without a clear purpose because that increases cost and creates multiple copies of data to manage.

## 8. Separating Ingest, Processing, and Storage at Scale

In small environments, Jaeger v2 all-in-one can run receiver, processor, storage, and query in a single process. This model reduces component count and is convenient for development.

When load grows or lifecycles need separation, dedicated roles can be deployed:

~~~text
Application
   |
   v
Collector gateway
   |
   | OTLP or Kafka
   v
Collector / ingester tier
   |
   v
Storage backend
   |
   v
Query service and UI
~~~

Separating tiers allows scaling collectors by ingest request rate and scaling ingesters by storage write rate. Kafka can act as a buffer between tiers if you need to absorb bursts, maintain a backlog, and recover consumers. In return, the system gains brokers, topics, partitions, consumer groups, retention, ACLs, and lag-monitoring requirements.

Do not add Kafka just because Jaeger v2 supports pipelines. If direct storage writes meet load and availability targets, a simpler pipeline is usually easier to operate. Only add an intermediate tier when there is a measurable requirement for burst buffering, fault isolation, replay, or independent scaling.

## 9. Backpressure, Retries, and Exporter Queues

The pipeline must handle cases where ingest rate exceeds export rate. If the receiver ingests faster than storage writes, data can accumulate in processors or exporter queues. When a queue is full, the Collector may reject or drop data depending on the component and configuration.

Mechanisms to understand:

| Mechanism | Role | Risk if misconfigured |
|---|---|---|
| Batch | Groups data to reduce overhead | Overly large batches increase memory and request size |
| Sending queue | Holds data waiting for exporter send | Full queue causes rejections/drops; large in-memory queues can cause OOM |
| Retry | Retries sending on transient errors | Infinite or overly long retries grow backlog |
| Memory limiter | Keeps process memory within threshold | Unsuitable thresholds reject data or fail to protect the process |
| Persistent queue | Preserves data across restarts if supported by exporter/component and configured | Requires persistent volumes, capacity management, and semantics verification |

Retries suit transient errors such as backend unavailable or timeout. Invalid payload errors, schema mismatches, or oversized requests are generally not resolved by repeated retries. Classify errors to avoid creating pointless retry loops.

Do not assume every Jaeger v2 exporter has the same queue, retry, or persistent storage features. Check the specific component in the distribution, release documentation, and exporter metrics. When using Kafka, topic retention and consumer offsets form a separate buffering layer and do not replace queue management inside the collector.

## 10. Pipeline Configuration and Deployment on Kubernetes

In Kubernetes, receivers are typically exposed via an internal Service. Applications configure the OTLP endpoint using the Service DNS, protocol, TLS, and port. Do not use `localhost` when Jaeger runs in a different pod.

Components that need to stay aligned:

- ConfigMap containing the pipeline YAML.
- Deployment or StatefulSet using the exact Jaeger v2 image tag/digest.
- Service exposing the correct receiver ports and query endpoint.
- Secret containing credentials and certificates if required by backend or clients.
- Readiness/liveness probes reflecting process health and essential components.
- Resource requests/limits suited to ingest rate and processors.
- NetworkPolicy allowing proper traffic from applications to the receiver and from Jaeger to storage.

Example internal Service for OTLP:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-collector
spec:
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
~~~

The selector must match the labels of the actual collector pods. If collector and query run in separate Deployments, do not share a selector or expose mismatched Service role ports. Expose only required endpoints; restrict UI/query and ingest access with internal networking, authentication, and appropriate TLS.

When updating a ConfigMap, roll out the pods mounting the configuration as required by the deployment setup. Verify that all replicas run the same image digest and config hash. Having some pods on old config while others run updated config can produce inconsistent ingest results.

## 11. Monitoring Each Stage of the Pipeline

Do not measure only trace counts in the Jaeger UI. Observe data at each boundary:

| Stage | Metrics/logs to observe | Question |
|---|---|---|
| Receiver | Accepted/refused spans, request errors | How many spans were received and how many were refused? |
| Processor | Dropped spans, memory usage, processor errors | Did any step filter or reject spans? |
| Exporter | Sent/failed spans, retry, queue size/capacity | Is data being sent to the backend? |
| Storage | Write latency, rejected writes, index health, disk/heap | Can the backend persist and index writes? |
| Query | Query latency, errors, trace lookup | Can stored traces be queried? |

Exact metric names depend on the Collector version and components; check internal telemetry of the running distribution. When comparing values, use the same time window and units. For example, OTLP request count does not equal span count because one request can contain multiple spans.

A workflow to investigate missing traces:

1. Obtain the trace ID and verify the SDK created/exported spans.
2. Check receiver accepted/refused spans and OTLP errors.
3. Check processor drops, sampling, and memory limiter.
4. Check exporter sent/failed spans, retries, and queue.
5. Check storage writes, indices, and retention.
6. Query Jaeger by trace ID, service, and an appropriate time range.

If the receiver accepts spans but the exporter is not sending, focus on processors/exporters. If the exporter reports success but the UI shows no trace, check the backend and query. If only certain replicas fail, compare image, config hash, resources, and network path across pods.

## 12. Common Configuration Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Process reports non-existent component | Image does not package the referenced receiver/processor/exporter | Choose an image/build with the required component or remove the reference |
| Receiver starts but receives no traces | Not wired into traces pipeline, wrong port, or wrong bind address | Check `service.pipelines.traces` and the Service |
| Exporter is inactive | Exporter declared but not referenced in pipeline | Check the pipeline's `exporters` list |
| Query UI unavailable | Query extension not declared or not enabled | Check `extensions` and `service.extensions` |
| Trace exists but misses spans | Filter/sampling, processor drop, or export error | Inspect each processor and exporter |
| Trace split or missing relationships | Broken context propagation or wrong trace-ID routing | Check `traceparent`, links, and trace affinity |
| Collector OOM | Large batch/queue, ingest burst, or processor holding many traces | Check memory limiter, queue, batch, and tail sampling |
| Storage write errors | Backend, credentials, TLS, quota, or index not ready | Check exporter and backend logs |
| Replicas return different results | Inconsistent image/config | Compare digest, ConfigMap version, and rollout status |

When a configuration is invalid, read startup logs before changing multiple fields at once. The Collector usually indicates which component failed to parse, is missing, or is misreferenced by a pipeline. Record the image tag, digest, and config hash alongside the error so it can be reproduced.

## 13. Process for Designing a Pipeline from Requirements

Before writing YAML, determine:

1. **Data sources:** which applications send traces, using OTLP/gRPC or OTLP/HTTP, and whether proxies or a service mesh are involved?
2. **Metadata:** which `service.name`, environment, namespace, and instance attributes must be preserved?
3. **Processing policy:** are transform, filter, sampling, or sensitive data protection needed?
4. **Load:** average and peak spans/s, span size, batch size, and expected replica count?
5. **Storage target:** which backends are supported, and what retention, indexing, TLS, and authentication are required?
6. **Querying:** which query service/UI uses the backend, and who is allowed access?
7. **Durability:** are retries, queues, Kafka, or persistent queues necessary?
8. **Pipeline observability:** which metrics, logs, and alerts identify failures in receiver, processor, exporter, or storage?

Next, design a minimal pipeline and validate step by step. Start with an OTLP receiver, memory limiter, batch, and storage exporter. Once the basic path works, add one processor or exporter at a time, measuring impact on span counts, latency, memory, and errors. Keep a known-working configuration to roll back if a change introduces errors.

## 14. Production Readiness Checklist for Pipelines

- Every receiver, processor, exporter, and extension is included in the version-pinned image/build.
- Receivers are wired into the right traces pipeline and expose endpoints on the right protocols.
- Processors have an explicit order; memory limiter is placed early, batch is placed near the end.
- Filters and sampling have been tested on representative traces, including error traces.
- Tail sampling has proper routing/trace affinity and decision wait time.
- `service.name` and resource attributes are stable without erroneous metadata overwrites.
- Exporter points to the right storage backend with necessary credentials/TLS.
- Query extension is enabled and reads the right backend.
- Queue, retry, timeout, and memory limits match load, are bounded, and have monitoring metrics.
- Kubernetes Services, selectors, ConfigMaps, Secrets, NetworkPolicies, and probes match deployment roles.
- Dashboards cover receiver, processor, exporter, storage, and query.
- Procedures exist for testing with a sample trace ID, rollout, recovery, and rollback.

Designing the path from receiver to data store is the central architectural decision in Jaeger v2. The receiver determines where traces enter; processors decide how data is protected, transformed, or retained; the exporter forwards spans to the backend; and the storage and query extensions handle persistence and querying. By configuring each component for the exact release, monitoring every boundary, and testing with specific trace IDs, operators can scale the pipeline while still pinpointing where errors or data loss occur.
