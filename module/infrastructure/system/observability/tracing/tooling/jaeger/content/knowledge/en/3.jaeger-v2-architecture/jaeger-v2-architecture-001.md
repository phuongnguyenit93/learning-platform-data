# One Jaeger Binary with Multiple Roles Determined by Configuration

Jaeger v2 is distributed as a single binary and a single main container image. The same program can receive traces, write data to storage, serve query APIs, display the UI, or read spans from Kafka. The role of a process is determined by its YAML configuration: which components the configuration enables and how it wires them into pipelines.

This is a key architectural shift when operating Jaeger v2. Operators do not need to look for separate images for collector or query. Instead, they choose the same Jaeger v2 image, mount the appropriate configuration file, and decide which part of the system that process executes. As a result, a testing environment can run concisely in a single process, while production can separate write and read paths for independent scaling.

## 1. One binary, multiple roles

Jaeger v2 is built on the OpenTelemetry Collector framework. The Jaeger binary packages standard Collector components, selected components from Collector Contrib, and Jaeger-specific components such as the storage exporter, storage extension, and query extension.

Three concepts should be distinguished:

- **Binary or image** is the program being executed. A single Jaeger v2 release can be used across many deployment topologies.
- **Component** is a functional building block such as an OTLP receiver, batch processor, Kafka exporter, or Jaeger Query extension.
- **Role** is how a process is configured to participate in the architecture, such as collector, query, or ingester.

A role is not a separate executable. The process configuration determines which components are instantiated and which pipelines run. Two Pods running the same image can still have completely different responsibilities if they mount two different YAML files.

| Role | Responsibility | Typical components |
| --- | --- | --- |
| **all-in-one** | Receives traces and serves queries in the same process | OTLP receiver, processor, storage exporter, storage extension, and query extension |
| **collector** | Receives traces from applications, processes them, and forwards them to storage or Kafka | Receiver, processor, storage exporter or Kafka exporter |
| **query** | Serves query APIs and Jaeger UI from stored data | Storage extension and Jaeger Query extension |
| **ingester** | Reads spans from Kafka and writes them to storage | Kafka receiver, processor, and storage exporter |
| **agent** | Runs alongside applications or on a host to receive local traces and forward them to a collector | Receiver and exporter according to agent configuration |

In practice, the two most common deployment styles are all-in-one and separated collector/query. An ingester is introduced when Kafka is needed as a durable buffer between collector and storage. Jaeger can run in an agent role, though Jaeger documentation recommends using the standard OpenTelemetry Collector for sidecar or host agent needs, especially when metrics and logs must also be collected.

## 2. YAML configuration determines the pipeline

Jaeger v2 uses a configuration format compatible with the OpenTelemetry Collector. The YAML file declares components at the top level, then the **service** section enables extensions and wires components into pipelines.

A trace pipeline has the general structure:

~~~text
OpenTelemetry SDK Application
          |
          v
       Receiver
          |
          v
       Processor
          |
          v
       Connector (if needed)
          |
          v
       Exporter
          |
          v
     Storage or Kafka
~~~

The component groups have distinct responsibilities:

| Group | Role | Examples in Jaeger v2 |
| --- | --- | --- |
| **Receivers** | Receive telemetry from a protocol or source | OTLP, Jaeger, Zipkin, Kafka |
| **Processors** | Control, transform, or sample data | memory limiter, batch, attributes, filter, tail sampling |
| **Connectors** | Connect two pipelines or generate derived data | span metrics, forward |
| **Exporters** | Send data to the next destination | Jaeger storage, Kafka, OTLP, debug |
| **Extensions** | Provide shared services or capabilities outside pipelines | Jaeger storage, Jaeger query, remote sampling, health check |

For example, the OTLP receiver accepts spans from applications; the memory limiter helps bound memory pressure; the batch processor groups spans for efficient sending; and the Jaeger storage exporter writes spans to the backend declared in the storage extension. If a collector needs to forward data to a Kafka cluster, the pipeline can use a Kafka exporter instead of a storage exporter.

### Declared components vs. enabled components

Merely declaring a component in YAML does not mean it is running. The **service.pipelines** section specifies the receivers, processors, connectors, and exporters for each pipeline. The **service.extensions** section activates the extensions required by the process.

Roles other than the default all-in-one configuration must be started with an explicit YAML file, for example **jaeger --config /etc/jaeger/config.yaml**. Jaeger v2 supports environment variable references inside the configuration file, but does not read Jaeger v1 configuration environment variables in the legacy manner. When migrating versions, move values into YAML and only use environment variables for fields configured for interpolation.

For Jaeger, **jaeger_storage** holds the shared trace backend configuration for reading and writing components. **jaeger_storage_exporter** references that backend to write spans. **jaeger_query** also references the same backend to read traces and provide the API/UI. Therefore, when separating collector and query into two processes, both must be configured to point to the same shared storage.

A minimal collector pipeline can be wired as follows. The example uses Elasticsearch as the backend; URLs, credentials, TLS, and index policies must be adjusted to match the environment:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      trace_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: trace_store

service:
  extensions: [jaeger_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

In the example, **trace_store** is an operator-chosen backend identifier. The storage exporter uses this exact name via the **trace_storage** field. If the backend name changes, every reference to it must be updated consistently. The pipeline above only receives traces over OTLP; other protocols require their corresponding receivers to be declared and added to the pipeline.

For a standalone query process, the configuration must declare the storage extension and query extension. The query extension references the trace backend using the same name used by the collector. Because the query process does not receive traces from applications, the configuration can use a no-op receiver and exporter for an unused pipeline:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      trace_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
  jaeger_query:
    storage:
      traces: trace_store

receivers:
  nop: {}

exporters:
  nop: {}

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [nop]
      exporters: [nop]
~~~

In the query configuration, the backend must point to the same Elasticsearch cluster used by the collector. Query processes can declare the same backend type and endpoint, then use Secrets or the environment's secure configuration mechanism to supply credentials. Do not use independent memory backends in collector and query and expect query to see the collector's traces: the memory of the two processes consists of two separate data regions.

## 3. All-in-one: combining collector and query

All-in-one runs trace ingestion and querying within the same process. This is the fastest way to start learning Jaeger, verify instrumentation, or run demos on a local machine.

The default all-in-one configuration can be started via container:

~~~bash
docker run --rm --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

Applications send OTLP gRPC traces to port 4317 or OTLP HTTP to port 4318. Open **http://localhost:16686** to view the Jaeger UI. The all-in-one configuration is embedded in the binary, so the basic startup command does not require specifying a YAML file.

The default configuration uses temporary in-memory storage. Data can be queried while the process is running, but will be lost when the container stops or restarts. This behavior is suitable for short-term testing, not a production storage choice.

All-in-one can still use an external backend instead of memory. This is useful when you want to keep a simple topology while retaining durable data. However, collector and query still share process resources, making it difficult to tune resources or access policies separately for write and read paths.

## 4. Separating collector and query

When a system has many services emitting traces, collector and query can be deployed as separate process groups:

~~~text
OpenTelemetry Applications
          |
          | OTLP
          v
   Collector Service
          |
          v
   Collector replicas
          |
          v
    Shared Storage
          ^
          |
     Query replicas
          |
          v
        Ingress
          |
          v
       Jaeger UI
~~~

Collector is responsible only for receiving and writing traces. Query is responsible only for reading data and serving the API and UI. Both access the same configured persistent storage. Because collector and query are stateless components, multiple replicas can run and scale according to load.

Separating roles enables tuning resources for each workload type:

- When incoming span volume rises, scale up collector replicas or tune ingestion and storage write capacity.
- When many users search traces or open dashboards, scale up query replicas without scaling collector.
- Different network and access policies can be enforced: the OTLP endpoint is dedicated to telemetry-emitting workloads, while the query UI/API is restricted to users and systems authorized to read traces.
- Each group can be deployed, updated, and observed more independently.

In return, this architecture requires shared storage capable of serving both write and read paths, along with consistent configuration across processes. If collector writes to backend A while query reads from backend B, the system may appear to run normally, yet the UI will not find newly sent traces.

## 5. Using Kafka to decouple ingestion and storage

For high traffic or when a durable buffer between collector and storage is desired, Kafka can be placed between the two roles:

~~~text
Applications
   |
   | OTLP
   v
Collector
   |
   | Kafka exporter
   v
Kafka topic containing spans
   |
   | Kafka receiver
   v
Ingester
   |
   | Jaeger storage exporter
   v
Shared Storage
   ^
   |
Query
   |
   v
Jaeger UI / Query API
~~~

Collector receives traces from applications and exports spans to Kafka. Ingester reads messages from the topic and writes them to storage. Query reads data from storage just as in the standard separated collector/query architecture.

Kafka acts as an intermediate storage queue. When storage is slow or temporarily unavailable, Kafka can retain messages within its retention period for ingester to process later. As a result, collector does not have to absorb full write backpressure directly against storage on the same synchronous path.

Several aspects must be planned:

- **Partitions and consumer groups:** partition count limits the useful parallelism of the ingester group. Partitions should be sufficient to scale load without being increased arbitrarily.
- **Retention:** topic retention must be long enough to cover storage outages and expected recovery time.
- **Consumer lag:** monitor the gap between the latest message and the position read by the ingester. Continuously growing lag indicates processing capacity is lower than ingestion rate.
- **Backpressure:** tune consumer count, batching, memory limits, and ingester resources to avoid overloading storage.
- **Storage write errors:** define retry handling, handling of unwriteable messages, and alerts when data is rejected.

Kafka reduces immediate coupling between collector and storage, but does not by itself guarantee zero data loss. Durability also depends on replication configuration, acknowledgments, retention, producer retries, consumer offsets, and error-handling policies. The entire end-to-end path must be verified rather than looking solely at Kafka broker health.

## 6. Role of storage in the architecture

Storage is where trace state resides after the ingestion pipeline completes. Collector or ingester writes spans into the backend; query reads spans back to reconstruct traces. In a multi-process architecture, storage is the shared data bridge between roles.

Jaeger v2 uses the **jaeger_storage** extension to declare trace and metric backends. Other components reference backends by name. The storage exporter writes spans; the query extension reads traces and exposes APIs. Some storage types work well for demos, whereas production typically requires a durable backend that scales with traffic.

When choosing storage, consider:

- Average and peak write rates, spans per second, and average span size.
- Query rate, trace search latency, and concurrent users.
- Data retention period, daily storage growth, and old-data deletion policies.
- Redundancy, backup, recovery, and schema upgrade mechanisms.
- TLS, authentication, authorization, and credential management.

Do not treat a local memory backend as shared storage across multiple Pods. Each process has its own memory; when a Pod is replaced, in-memory data can be lost. If using a local backend like Badger, understand the single-instance and scaling limits of that deployment model. For multi-replica collector/query architectures, use external storage accessible by all required replicas.

## 7. Deploying roles on Kubernetes

In Kubernetes, the same Jaeger v2 image can be used across multiple Deployments. Each Deployment mounts a ConfigMap containing the corresponding role configuration and starts the binary with the **--config** flag pointing to the mounted file.

| Kubernetes Workload | Jaeger Configuration | Commonly Exposed Services |
| --- | --- | --- |
| **jaeger-collector** | OTLP receiver, processor, storage exporter or Kafka exporter | OTLP gRPC 4317 and OTLP HTTP 4318 |
| **jaeger-query** | Storage extension and query extension | HTTP UI/API 16686; gRPC query 16685 |
| **jaeger-ingester** | Kafka receiver, processor, and storage exporter | Usually only needs access to Kafka and storage; metrics port for monitoring |
| **jaeger-all-in-one** | Combined collector and query configuration | OTLP 4317/4318 and UI/API 16686 |

A common layout:

1. Create separate ConfigMaps for collector, query, and ingester. Keep each role's configuration readable and reviewable.
2. Create Secrets for storage passwords, TLS certificates, and Kafka credentials. Avoid writing secrets directly into ConfigMaps or configuration files committed to Git.
3. Create separate Deployments and Services for collector and query; only create ingester when using Kafka.
4. Configure application OpenTelemetry SDKs to send OTLP to the collector Service DNS name.
5. Expose the UI through an Ingress or reverse proxy with TLS and authentication. Do not expose ingest or query ports more broadly than necessary.
6. Connect collector, ingester, and query to the same storage backend using the backend name declared in each process's configuration.
7. Configure readiness, liveness, CPU/memory limits, and metric monitoring for each workload.

For example, collector can run multiple replicas behind a stable Kubernetes Service. As application count or trace volume grows, a Horizontal Pod Autoscaler can scale replicas based on CPU, memory, or custom metrics. Query can also scale independently with read load. Storage and Kafka require separate capacity planning because they are stateful systems.

For production environments, do not leave the default all-in-one configuration with memory storage as a long-term backend. Choose durable storage, configure retention policies, and protect the API/UI. Jaeger v2 can be managed on Kubernetes via the OpenTelemetry Operator or a Helm chart supporting Jaeger v2; verify chart/operator versions and configuration schemas against the deployed image.

## 8. Choosing roles based on operational requirements

No single topology fits every system. Choose based on traffic, data retention requirements, and how the operations team wants to separate responsibilities.

| Requirement | Suitable Deployment | Rationale |
| --- | --- | --- |
| Learning, demos, quick tests | All-in-one with memory storage | Few components, easy to start and tear down |
| Small production, steady load | All-in-one with durable storage | Simple when read/write separation is not yet needed |
| Many trace-emitting apps, many querying users | Separate collector and query | Independent scaling and control over both paths |
| Spiky write traffic or intermediate queue needed | Collector, Kafka, ingester, and query | Kafka absorbs short bursts and decouples collector from storage write speed |
| Node or sidecar telemetry enrichment needed | OpenTelemetry Collector in front of Jaeger | Use the same collector for traces, metrics, logs, and source-side processing |

When using external storage, both all-in-one and collector/query models can run multiple instances. However, separating collector and query provides clearer resource allocation and access policies per path. If only a simple UI and low traffic are needed, splitting into too many roles can increase operational overhead without proportionate benefit.

## 9. How to diagnose when a role is not working

When traces fail to appear or the UI cannot query data, check along role boundaries. This helps avoid confusing receiver configuration errors with query or storage issues.

| Symptom | Role or Component to Check | Action Required |
| --- | --- | --- |
| Applications cannot connect to OTLP endpoint | Collector receiver and Kubernetes Service | Check endpoint, ports 4317/4318, protocol, DNS, NetworkPolicy, and bind address |
| Collector receives spans but storage has no data | Collector pipeline, processors, and exporter | Verify traces pipeline wires receiver, processor, and Jaeger storage exporter; inspect exporter and backend errors |
| Collector runs but receives no data | Service pipeline and receiver | Verify receiver is included in pipeline and required extensions are enabled |
| Storage has data but UI finds no traces | Query extension and storage | Verify query extension is running and references the same shared backend |
| UI/API unreachable | Query Service, Ingress, and authentication | Check HTTP port 16686, routes, TLS, proxy, and access permissions |
| Kafka topic has messages but traces do not reach storage | Ingester, Kafka receiver, and storage exporter | Check topic, consumer group, partitions, consumer lag, Kafka permissions, and storage write errors |
| Data disappears after Pod restart | Storage backend | Check whether memory storage or an ephemeral volume is being used |
| Some spans disappear between steps | Processors and sampling | Check filters, tail sampling, memory limits, queues, and accepted/refused/sent/failed metrics |

In Collector configurations, a component can be declared yet inactive if it is not listed in a pipeline or in **service.extensions**. When reading startup logs, look for unrecognized component errors, component configuration errors, and pipeline initialization errors. A backend name mismatch can also cause collector to write elsewhere or prevent query from reading the intended storage.

In a Kafka architecture, monitor both collector and ingester. Collector may succeed in sending to Kafka while ingester is stopped or falling behind. In that situation, data remains in the topic but has not appeared in the UI because query only reads storage. Conversely, if consumer lag is low but the storage exporter errors on write, the problem lies in the ingester-to-storage hop.

Do not use UI availability as proof that the ingest pipeline is working. Query can serve the UI normally even when collector is receiving zero spans. Verify each hop separately: application to receiver, receiver through processors, exporter to storage, and query reading from storage.

## 10. Hands-on exercise

Deploy two Jaeger v2 configurations in a test environment:

**Run one: all-in-one**

1. Start the Jaeger v2 image with the default configuration.
2. Configure an OpenTelemetry application to send OTLP to the collector.
3. Send several requests and verify traces appear in the UI.
4. Restart the container, then observe the effect of memory storage on the collected data.

**Run two: separated collector and query**

1. Prepare a shared storage backend and create a collector configuration with an OTLP receiver and Jaeger storage exporter.
2. Create a query configuration with the Jaeger storage extension and Jaeger Query extension referencing the same backend.
3. Run two Deployments using the same Jaeger v2 image but two different ConfigMaps.
4. Create Kubernetes Services for the OTLP collector and query UI/API; send traces from the application through the collector Service.
5. Open the UI via the query Service and confirm traces are read from the shared backend.
6. Scale up collector replicas, then scale up query replicas. Observe how the two workload groups can scale independently.

Upon completion, explain why two Pods with the same image can have different roles; which components receive, process, write, and query spans; why storage must be shared; and why the UI can still operate when the ingest pipeline is failing.

## 11. References

- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): roles, components, and topology choices.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): YAML structure, pipelines, storage extension, query extension, and exporters.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): running the binary/container, configuration, and scaling collector/query.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): running all-in-one and sending test traces.
- [Jaeger v2.23 – Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/): deploying with OpenTelemetry Operator or Helm chart.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): ingest, query, and remote sampling APIs.
