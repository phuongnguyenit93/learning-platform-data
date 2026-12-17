# All-in-One Mode and Appropriate Use Cases

Jaeger v2 can run as an all-in-one process to receive traces, write data to storage, and serve queries through the Jaeger UI. This is a compact deployment option for getting started with OpenTelemetry/OTLP, testing instrumentation, demonstrating distributed tracing, or running a small observability environment. By understanding the bundled components, storage characteristics, and scaling limits, operations teams can choose the right time to transition to a separated collector/query architecture.

In Jaeger v2, all-in-one is a **deployment role** of the same Jaeger binary, not a separate product or protocol. The Jaeger binary is built on the OpenTelemetry Collector framework and can run in different roles via configuration. The all-in-one role combines collector and query within the same process. [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/).

## 1. Which components are included in all-in-one?

In a typical all-in-one deployment, the same process handles two functional groups:

- **Collector:** receives spans from applications via OTLP or configured receivers, runs processors in the traces pipeline, and writes spans to storage.
- **Query:** reads traces from storage and provides the query API and Jaeger UI for searching and inspecting timelines, parent-child relationships, and errors.

Storage is the data store shared by both functional groups. The default Jaeger v2 all-in-one configuration uses in-memory storage. Consequently, a single container can provide both the trace ingestion endpoint and the UI for viewing traces without deploying separate collector, query service, or external database components. [Jaeger v2 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/).

~~~mermaid
flowchart TB
    A["Application instrumented with OpenTelemetry"] -->|"OTLP gRPC :4317 or HTTP :4318"| B
    subgraph B["Single Jaeger v2 process — all-in-one"]
        C["OTLP receiver"]
        D["Processor pipeline"]
        E["Jaeger storage exporter"]
        F[("Storage backend")]
        G["Jaeger Query API"]
        H["Jaeger UI"]
        C --> D --> E --> F
        F --> G --> H
    end
    U["Operator"] -->|"HTTP :16686"| H
~~~

Basic data flow:

1. The application creates spans via the OpenTelemetry SDK and sends them to the OTLP endpoint.
2. The OTLP receiver in Jaeger ingests the data.
3. Processors execute configured steps, such as batching, memory limiting, or attribute enrichment.
4. The Jaeger storage exporter writes spans into the declared backend.
5. The Query service reads traces from the same backend and returns results to the UI or query API.

All-in-one **does not mean every observability function lives inside Jaeger**. Applications still require instrumentation to generate spans. Jaeger serves as the tracing backend; if log collection, metrics collection, node-level telemetry enrichment, or unified multi-signal processing is needed, a separate OpenTelemetry Collector can be placed in front of Jaeger. Because Jaeger v2 is already a distribution built on the OpenTelemetry Collector, an additional Collector is only necessary when the collection architecture calls for it. [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/).

## 2. Running all-in-one for development and testing

The fastest method is running the official Jaeger v2 image:

~~~bash
docker run --rm --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

Once the container starts:

- Open **http://localhost:16686** to access the Jaeger UI.
- Send OTLP/gRPC to **localhost:4317**.
- Send OTLP/HTTP to **localhost:4318**.

Example endpoint configuration for an application using an OpenTelemetry SDK that supports environment variables:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
~~~

If the SDK runs inside another container on the same Docker network, use the service/container name resolvable on that network instead of **localhost**. Inside the application container, **localhost** refers to the application container itself.

Applications must be instrumented before sending traces. Merely starting Jaeger does not automatically generate spans for requests. Once the SDK exports via OTLP, Jaeger can receive and display traces provided the endpoint, protocol, sampling, and pipeline match. The Jaeger v2 Getting Started guide provides the container command and commonly used ports for this example. [Jaeger v2 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/).

### 2.1. Common ports

| Port | Protocol | Purpose |
|---|---|---|
| 4317 | OTLP/gRPC | Applications send traces over gRPC |
| 4318 | OTLP/HTTP | Applications send traces over HTTP/protobuf |
| 16686 | HTTP | Jaeger UI and HTTP query API |

Expose only the ports actually needed. In development environments, ports can be bound on the local machine. In a cluster, use an internal Service for OTLP and expose the UI only through controlled administrative access.

## 3. Storage determines data retention capability

All-in-one can use in-memory storage, Badger, or an external backend depending on the distribution and configuration. The storage choice directly affects data durability, capacity limits, and the ability to run multiple replicas.

### 3.1. In-memory storage

In-memory storage keeps traces in the RAM of the Jaeger process. This is the default all-in-one configuration when following the quickstart instructions.

Advantages:

- No separate database or storage service needs to be installed.
- Fast startup with minimal configuration components.
- Suitable for demos, labs, integration tests, and short-lived CI environments.

Limitations:

- Traces are lost when the process stops, the container is removed, or the pod is recreated.
- Data exists only in the memory of the instance receiving the spans.
- RAM usage grows with trace count, span size, and traffic volume.
- When a trace count limit is configured, the actual queryable history window depends on incoming trace rate.

A trace limit can be set in the storage configuration:

~~~yaml
jaeger_storage:
  backends:
    dev_store:
      memory:
        max_traces: 100000
~~~

**max_traces** caps the number of traces retained in the memory backend; it is not a retention guarantee measured in hours or days. Under high traffic, the queryable time window can be much shorter than in low-traffic environments. The memory backend is designed for quick startup and loses data upon process termination, making it unsuitable for durable trace storage requirements in production. [Memory storage](https://www.jaegertracing.io/docs/2.23/storage/memory/).

### 3.2. Badger storage

Badger is an embedded local-file storage option suitable when data must persist across restarts without operating an external storage cluster. In Jaeger v2, all-in-one with Badger can serve moderate data volumes.

Limitations to account for:

- Data is tied to a single instance and local filesystem.
- Requires managing data paths, permissions, disk capacity, backups, and recovery.
- Multiple independent replicas cannot share load and concurrently query a single local Badger store.
- Node failure or persistent volume loss can cause data loss if backups are unavailable.

Jaeger v2 architecture notes that all-in-one with Badger can be used in production at moderate data scale, but is limited to a single instance and cannot scale horizontally. Evaluate capacity, availability requirements, and backup procedures before choosing this option. [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/).

### 3.3. External storage

All-in-one can also use an external storage backend supported by Jaeger v2. In that setup, both collector and query in the process reference the same shared backend. This allows traces to outlive process lifecycles and enables running multiple all-in-one instances if the backend supports concurrent access.

However, combining collector and query still entails trade-offs:

- Each replica runs both write and read paths concurrently.
- Hard to allocate dedicated resources separately for ingest and query.
- Network, authentication, and access policies for the two paths are difficult to separate.
- An upgrade or process failure simultaneously impacts ingestion and querying on that replica.

If multiple replicas and an external backend are needed, all-in-one can be a valid choice at suitable scale. When independent control over read/write load or separate security policies is needed, separate collector and query. [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/).

## 4. Jaeger v2 configuration and the all-in-one pipeline

Jaeger v2 uses YAML following the OpenTelemetry Collector configuration format. The configuration defines receivers, processors, exporters, connectors, and extensions. Specifically:

- **jaeger_storage** declares trace backends and shares storage configuration across Jaeger components.
- **jaeger_storage_exporter** writes spans to the declared backend.
- **jaeger_query** exposes the query API and Jaeger UI.
- **receivers.otlp** accepts traces from OpenTelemetry SDKs.
- **processors** define processing stages in the pipeline.

An in-memory storage configuration can declare a backend named **dev_store**:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      dev_store:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: dev_store
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  jaeger_storage_exporter:
    trace_storage: dev_store

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

This illustrates a minimal trace pipeline with an in-memory backend. In real configurations, confirm the components exist in the running Jaeger distribution and verify the version-specific configuration schema. Jaeger Query references the backend by the name **dev_store**; the exporter writes to that exact same backend. Therefore, the data written by the collector is the data read by query.

To use the built-in all-in-one configuration embedded in the binary, run the default image as shown earlier. To override a few values without creating a separate YAML file, Jaeger v2 supports overrides via the **--set** flag. For example:

~~~bash
jaeger --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317
~~~

To switch to another role or define custom pipelines/storage, supply a configuration file with **--config**. Jaeger v2 does not read configuration environment variables the way Jaeger v1 supported; YAML files can reference environment variables using Collector configuration syntax. **OTEL_*** variables controlling OpenTelemetry SDKs can still be used by SDKs to send traces to Jaeger. [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/).

## 5. Deploying all-in-one on Kubernetes

For learning or demo environments in a cluster, a single Deployment and Service can be used. The following example uses default memory storage, one replica, and a pinned image version for reproducibility.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
  namespace: observability
spec:
  replicas: 1
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
            - name: ui
              containerPort: 16686
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

Resource values in the example merely illustrate syntax; measure actual traffic and consumption to choose suitable requests/limits. Traces with many spans or attributes can consume far more memory than simple traces.

Create an internal Service for in-cluster applications to send OTLP and operators to reach the UI:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
    - name: ui
      port: 16686
      targetPort: ui
~~~

Applications in other namespaces can send traces to DNS names such as **jaeger.observability.svc.cluster.local:4317** or use the corresponding HTTP endpoint on port 4318. An Ingress or reverse proxy can provide UI access, but access must be restricted per the cluster's security model.

### 5.1. Considerations when running in Kubernetes

- With memory storage, pod restarts or rescheduling lose traces stored in RAM. A PVC does not make the memory backend durable.
- Do not increase **replicas** for an in-memory all-in-one expecting replicas to share traces. Each process has its own RAM store; queries may hit a replica that did not receive the spans and fail to find the trace.
- If data must survive restarts, choose storage with appropriate durability and configure volumes or an external backend matching that storage type.
- If using Badger on a volume, maintain a single instance with clear data ownership; do not mount the same Badger directory into multiple replicas for concurrent writes.
- Expose OTLP ports only to workloads emitting traces; expose the UI only to operations teams.
- Monitor CPU, memory, storage usage, export errors, queues, and refused spans to detect overload.

Jaeger v2 documentation covers Kubernetes deployment via the OpenTelemetry Operator or the Helm chart for Jaeger v2. The manifests above explain a simple single-Deployment/Service pattern; for shared environments, consider the cluster's appropriate management and upgrade approach. [Deploying Jaeger v2 on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/).

## 6. When should you choose all-in-one?

All-in-one fits when deployment speed, minimal components, and trace volumes within a single process's capacity are prioritized.

| Scenario | Suitability | Rationale |
|---|---|---|
| Developer running Jaeger on a laptop | Highly suitable | Only one container needed to send and view traces |
| Distributed tracing demo or workshop | Highly suitable | Easy to provision, tear down, and reset |
| Integration testing in CI | Highly suitable | Can run ephemerally and query traces before job ends |
| Small QA environment with reproducible data | Suitable | Simple operations; must accept data loss on restart if using memory |
| Low-traffic internal system needing persistence across restarts | Conditional | Can consider Badger or external storage while evaluating single-instance limits |
| Production needing HA, long retention, and high load | Generally unsuitable with memory all-in-one | Requires durable storage, scaling, and clear recovery |
| Production needing independent ingest and query scaling | Operationally unsuitable | Splitting collector/query enables independent scaling and policies |

### 6.1. All-in-one in development and CI

In development, engineers can run a local Jaeger container and configure applications to export OTLP to it. To inspect traces, open the UI and verify:

- Services appear with the expected names.
- Server/client spans have parent-child relationships.
- Calls to databases or dependent services have corresponding spans.
- Attributes and statuses carry sufficient detail for error analysis.
- Traces are visible within the test time window.

In CI, launch Jaeger as a test job dependency, wait for endpoints to become ready, run the workload, query the traces to verify, and then stop the container. Because memory storage loses data when the process exits, you cannot rely on a stopped container to inspect traces after the job finishes.

### 6.2. All-in-one for small environments

A low-traffic internal system can use all-in-one with a durable backend if the distribution supports that backend and the operations team accepts single-process trade-offs. Monitoring, backup, recovery, version upgrades, and access control procedures are still required.

With Badger, this model is limited to one instance. With shared external storage, multiple all-in-one replicas can run, though collector and query still scale together. Decisions should be based on write load, query load, availability requirements, and security policy.

## 7. When should you separate collector and query?

In the separated-role model, collector receives traces and writes to storage; query serves the UI/API from the same backend. Each group scales according to demand:

~~~mermaid
flowchart LR
    A["Applications"] --> B["Collector replicas 1..N"]
    B --> C[("Shared Storage")]
    C --> D["Query replicas 1..N"]
    D --> E["Jaeger UI / Query API"]
    F["Operators"] --> E
~~~

Separating roles makes sense when:

- Ingest traffic grows rapidly while query volume does not increase proportionally, or vice versa.
- Heavy queries degrade span ingestion resources.
- Different network, authentication, or access policies are needed for write vs. read paths.
- Many collectors are required to absorb ingestion while query replicas are sized for user count.
- Durable storage and HA operations are required.

Both collector and query can run multiple instances when backed by suitable external storage. Separating them enables independent scaling in both directions. All-in-one with an external backend can also scale horizontally, but each replica continues to run both collector and query. [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/).

### 7.1. Using Kafka when a durable buffer is needed

In a direct-write architecture, the collector sends spans straight to storage. The collector can use an in-memory queue to smooth brief spikes, but if elevated traffic persists and storage falls behind, data can be dropped.

When ingestion timing must be decoupled from storage write timing, Kafka can be placed between collector and ingester:

1. Collector receives OTLP from applications and writes spans to Kafka.
2. Kafka retains data for the configured duration, creating a durable buffer between the two service groups.
3. Ingester reads spans from Kafka and writes them to storage.
4. Ingester count can be scaled to raise processing throughput, bounded by partition count and backend capacity.

This model adds components to operate such as Kafka, topics, partitions, retention, consumer lag, and error monitoring. It is valuable when preventing data loss during bursts or decoupling ingestion from storage outweighs the simplicity of all-in-one. [Jaeger v2 Architecture — Direct storage and Kafka](https://www.jaegertracing.io/docs/2.23/architecture/).

## 8. Operational limits and troubleshooting

All-in-one reduces component count but consolidates multiple responsibilities into one process. When diagnosing issues, inspect both the trace ingestion path and the query path.

| Symptom | Possible Cause | How to Check |
|---|---|---|
| UI opens but no traces appear | App uninstrumented, wrong OTLP endpoint, sampler drops spans, or pipeline not writing storage | Check SDK exporter, protocol/port, receiver, processor, and exporter |
| Traces disappear after restart | Using memory storage | Choose a durable backend if data must persist across restarts |
| Some queries fail to find traces with multiple replicas | Each replica uses separate memory storage | Use shared storage or run a single replica |
| Container is OOMKilled | Memory storage grows with load, trace limit too high, or oversized spans | Check memory usage, set **max_traces**, trim unnecessary data, and adjust resource limits |
| Slow ingest or dropped spans | Storage cannot keep up with traffic or queue is full | Monitor exporter errors, queues, storage write latency, and consider Kafka |
| UI responds slowly under heavy trace load | Query contends with ingest for CPU/memory in the same process | Separate collector/query or add resources and re-measure |
| Traces appear from only a subset of services | Inconsistent context propagation or exporter configs across services | Check OTLP endpoint, propagator, sampling, and span send errors |

Troubleshooting principles:

- Confirm applications actually generate spans before investigating storage.
- Check that the OTLP receiver matches the protocol and endpoint used by SDKs.
- Verify the traces pipeline connects receiver, processor, and exporter.
- Verify the storage exporter writes successfully and the query extension points to the same backend.
- Correlate restart timestamps with trace disappearance to recognize memory storage.
- When scaling resources, observe CPU, memory, and storage write speed together; adding RAM alone does not fix a persistently slow storage backend.
- If traces must survive maintenance or restarts, durable storage must be used; the memory backend cannot satisfy this requirement.

### 8.1. Sampling and data limits

All-in-one only stores spans that reach its pipeline. If SDKs perform head sampling and drop traces before export, Jaeger cannot recover those spans. If tail sampling is configured in the Collector pipeline, check wait times, memory, and how spans of the same trace are gathered. Tail sampling can significantly raise resource consumption, especially when ingest and query share a single process.

Do not treat memory storage as a historical archive. Retained trace count depends on configured limits and ingestion rate. For production investigations, define retention, durable backends, sampling policies, and data recovery capabilities before selecting a model.

### 8.2. Endpoint security

Do not expose the OTLP receiver or Jaeger UI directly to the Internet without appropriate controls. In Kubernetes, prefer internal Services and NetworkPolicies to restrict which workloads can send traces. For the UI, use an ingress/reverse proxy with authentication, TLS, and access limited to operations teams. Do not place sensitive data into span attributes or debug logs merely for testing convenience.

## 9. Deployment model selection workflow

Decisions can follow this sequence:

1. **Define the goal:** viewing traces during development, storing traces for QA, or operating a production backend.
2. **Define data requirements:** whether traces may be lost on restart, retention duration, and whether backup/recovery is needed.
3. **Estimate load:** spans per second, span size, sampling ratio, querying user count, and query time windows.
4. **Choose storage:** memory for ephemeral environments; Badger for single-instance moderate volume; external storage when sharing data and scaling are required.
5. **Choose roles:** all-in-one for compact operations; separated collector/query when independent scaling or distinct access controls are needed.
6. **Evaluate buffering:** if storage cannot absorb ingest spikes or a durable buffer is required, consider Kafka and ingester.
7. **Failure testing:** test process restarts, slow storage, connection loss, traffic bursts, and concurrent queries to confirm real behavior.

There is no universal traffic threshold dictating when to leave all-in-one. The decision should rest on observed metrics: CPU/RAM consumption, ingest latency, exporter errors, queues, query latency, storage capacity, and system availability targets.

## 10. Checklist before using all-in-one

- [ ] Confirmed all-in-one combines collector and query in one process.
- [ ] Applications are instrumented with OpenTelemetry and send to the right OTLP endpoint.
- [ ] Ports 4317, 4318, and 16686 are exposed only within the necessary scope.
- [ ] Understood that memory storage loses traces when the process terminates.
- [ ] Set trace limits and resource bounds appropriate for the test environment.
- [ ] If durable data is required, selected an appropriate backend and backup plan.
- [ ] In Kubernetes, do not replicate an in-memory all-in-one expecting pods to share traces.
- [ ] Verified traces pipeline, storage exporter, and query backend.
- [ ] Restricted access to OTLP receiver and Jaeger UI.
- [ ] Defined criteria for transitioning to separated collector/query or adding Kafka.

## References

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 — Memory Storage](https://www.jaegertracing.io/docs/2.23/storage/memory/)
- [Jaeger v2 — Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/)
