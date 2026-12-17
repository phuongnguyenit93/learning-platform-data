# Distinguishing SDK Environment Variables from Jaeger v1 Configuration

When deploying Jaeger, a common source of confusion is setting application environment variables on the Jaeger server container, or using server configuration variables to control the OpenTelemetry SDK. These two configuration groups serve different purposes. The SDK running inside the application decides the service name, resource attributes, sampling behavior, and where spans are exported. The Jaeger backend decides which receivers listen, how pipelines process data, where data is stored, and how the query service serves users.

This distinction becomes even more important when migrating from Jaeger v1 to Jaeger v2. The `JAEGER_*` variables often seen in older applications belong to the Jaeger client ecosystem, whereas Jaeger v2 uses component configuration following the OpenTelemetry Collector model. `OTEL_*` variables are OpenTelemetry SDK configuration conventions; they do not automatically configure Jaeger's receivers, storage, or Query Service.

## 1. Three Configuration Layers to Separate

A tracing system typically has at least three configuration layers:

| Layer | Where Configured | Responsibility | Examples |
|---|---|---|---|
| Instrumentation and SDK | Application container/process | Creating spans, setting service/resource, propagation, sampling, export | `OTEL_SERVICE_NAME`, `OTEL_TRACES_SAMPLER` |
| Jaeger backend | Jaeger container/process | Receiving OTLP, processing pipelines, writing storage, serving queries | Jaeger v2 YAML, `otlp` receiver, storage exporter |
| Runtime/container/orchestration | Docker, Compose, Kubernetes | Passing env vars, mounting configs, exposing ports, supplying secrets and resources | `env`, ConfigMap, Secret, Service, volumeMount |

An environment variable is simply a vehicle for passing configuration. Its meaning depends on the program that reads it. The exact same variable name has no effect if the binary does not implement a mechanism to read it.

Typical data flow:

```text
Application
  OpenTelemetry SDK
  OTEL_* env: service, sampler, exporter, propagator
        |
        | OTLP gRPC / HTTP
        v
Jaeger v2
  receiver -> processors -> storage exporter
        |
        v
  Trace storage
        ^
        |
  Query service -> Jaeger UI / Query API
```

Setting `OTEL_EXPORTER_OTLP_ENDPOINT` inside the application container can direct the SDK to send spans to Jaeger. Setting that variable inside the Jaeger container does not make Jaeger's receiver open a port or change storage. The ingestion listener must be declared in the backend configuration and exposed over the proper network.

## 2. Standard OpenTelemetry SDK Environment Variables

OpenTelemetry defines a standard set of environment variables to configure SDKs. Each language SDK must support autoconfiguration or the corresponding variable-reading mechanism; support levels and initialization behavior can vary across Java, .NET, Go, Python, Node.js, and other languages. If an application configures its SDK in code, code values may override or prevent certain environment variables from taking effect.

### Service and Resource Identification

Common variables:

| Variable | Meaning |
|---|---|
| `OTEL_SERVICE_NAME` | Service name attached to the telemetry resource |
| `OTEL_RESOURCE_ATTRIBUTES` | Additional resource attributes in `key=value,key2=value2` format |
| `OTEL_SERVICE_VERSION` | Not a universal standalone standard variable across all SDKs; `service.version` is typically set via resource attributes or SDK configuration |

Example:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging,service.version=1.8.0
```

Resource attributes describe the entity producing telemetry, such as service, namespace, environment, and version. They do not configure the service name in the Jaeger server. The query service obtains service information from the resource/spans that were sent and stored.

### Export Endpoints and Protocols

Common variables:

| Variable | Meaning |
|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Default OTLP endpoint for signals, if supported by the SDK's exporter |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Traces-specific endpoint; can override the shared endpoint |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | Export protocol, typically `grpc` or `http/protobuf` depending on SDK |
| `OTEL_EXPORTER_OTLP_TRACES_PROTOCOL` | Traces-specific protocol if the SDK supports signal-specific configuration |
| `OTEL_EXPORTER_OTLP_HEADERS` | Extra headers on export, often used for gateways requiring authentication |
| `OTEL_EXPORTER_OTLP_TIMEOUT` | Export timeout per the units and rules of the corresponding SDK/spec |

Example of an application sending OTLP gRPC to Jaeger v2 on the same Docker or Kubernetes network:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4317
```

When using OTLP/HTTP protobuf, the endpoint and port must match the receiver's HTTP listener, typically `4318` in common default configurations:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4318
```

For OTLP/HTTP, final URL construction rules depend on whether you use the general endpoint variable or the traces-specific endpoint variable. The general endpoint usually has the signal path like `/v1/traces` appended by the SDK; the signal-specific endpoint is usually used as a full URL. Check the SDK documentation for your language to avoid constructing the wrong path or appending `/v1/traces` twice.

The DNS name `jaeger-collector.observability.svc` and ports in the examples are illustrative. Replace them with actual Services, namespaces, and listeners. If TLS is enabled, use the proper scheme and certificates; do not disable TLS verification in production just to make requests succeed.

### Sampling and Propagation

Common variables:

| Variable | Meaning |
|---|---|
| `OTEL_TRACES_SAMPLER` | Selects the trace sampler |
| `OTEL_TRACES_SAMPLER_ARG` | Sampler argument, e.g., ratio for trace ID ratio sampler |
| `OTEL_PROPAGATORS` | List of propagators used to inject/extract context |

Example:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_PROPAGATORS=tracecontext,baggage
```

The example configures parent-based sampling and samples roughly 10% of root spans using the child sampler. Actual behavior depends on parent context and SDK support. Supported sampler names may differ across SDK versions; verify against language documentation. Sampling in the SDK determines which data is exported; Jaeger cannot store traces already dropped by the SDK before sending.

### Batching and Export Limits

Some SDKs support `OTEL_BSP_*` variables to configure BatchSpanProcessor, such as:

| Variable | Effect |
|---|---|
| `OTEL_BSP_SCHEDULE_DELAY` | Wait interval before sending a batch |
| `OTEL_BSP_MAX_QUEUE_SIZE` | Maximum number of spans in the queue |
| `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` | Maximum spans per batch |
| `OTEL_BSP_EXPORT_TIMEOUT` | Maximum time for a single export |

These values govern export behavior on the application side. They do not control Jaeger v2's batch processor. The Collector pipeline has its own processor settings in the backend YAML.

## 3. `JAEGER_*` Variables in Applications Using Legacy Jaeger Clients

Before OpenTelemetry became standard, many applications were instrumented with Jaeger client libraries. Those clients commonly read environment variables prefixed with `JAEGER_` to configure reporters, agents, samplers, and service names. Those variables belong to the client SDK inside the application, not general configuration for every Jaeger binary.

Common legacy variables include:

| Jaeger Client Variable | Former Purpose |
|---|---|
| `JAEGER_SERVICE_NAME` | Sets the service name for spans |
| `JAEGER_AGENT_HOST` | Host of the Jaeger Agent |
| `JAEGER_AGENT_PORT` | Agent port, typically using legacy UDP transport |
| `JAEGER_ENDPOINT` | Collector HTTP endpoint for sending span batches in supported clients |
| `JAEGER_SAMPLER_TYPE` | Sampler type of the Jaeger client |
| `JAEGER_SAMPLER_PARAM` | Sampler parameter, e.g., sampling rate |
| `JAEGER_TAGS` | Default tags attached to spans/process by the client |
| `JAEGER_REPORTER_MAX_QUEUE_SIZE` | Client reporter queue limit |
| `JAEGER_REPORTER_FLUSH_INTERVAL` | Reporter flush interval |

Not every Jaeger client library or version supports all of the variables above. Some apply only to specific clients or are affected by code configuration. Check the documentation of the library and version integrated into the app.

### Agent and Collector in Jaeger v1

In the traditional Jaeger v1 architecture, applications could send spans to a Jaeger Agent running near the application, typically via UDP, and the Agent forwarded them to the Collector. Some clients could send directly to the HTTP collector endpoint using `JAEGER_ENDPOINT`. `JAEGER_AGENT_HOST` and `JAEGER_AGENT_PORT` therefore describe the destination for a Jaeger client using the legacy Agent protocol, not an arbitrary OTLP receiver address.

Example legacy Jaeger client configuration:

```bash
JAEGER_SERVICE_NAME=order-service
JAEGER_AGENT_HOST=jaeger-agent.observability.svc
JAEGER_AGENT_PORT=6831
JAEGER_SAMPLER_TYPE=probabilistic
JAEGER_SAMPLER_PARAM=0.10
```

This is an example for an application using a Jaeger client compatible with those variables and a v1 Agent with a matching listener. Do not put these variables into a Jaeger v2 container expecting them to enable an OTLP receiver or create a pipeline. When migrating an application to the OpenTelemetry SDK, update exporter and propagation configurations to the new protocol.

## 4. Jaeger v1 Server Configuration Differs from SDK Configuration

Jaeger v1 had binaries or modes such as all-in-one, Agent, Collector, and Query. Servers were configured using command-line flags, configuration files, or environment variables supported by the binary/entrypoint. Those settings controlled storage backends, listeners, collector, query, and corresponding server components.

Some common environment variable names in Jaeger v1 packaging included:

| Example Variable | Common Server Role |
|---|---|
| `SPAN_STORAGE_TYPE` | Selects span storage type, e.g., memory or Elasticsearch depending on version/packaging |
| `ES_SERVER_URLS` | Elasticsearch endpoint in the corresponding storage configuration |
| `COLLECTOR_OTLP_ENABLED` | Enables/disables OTLP ingestion in Jaeger v1 builds supporting this option |
| `QUERY_BASE_PATH` | Sets the base path for Query UI/API in supporting deployments |

These are version- and packaging-dependent examples, not a stable set of server variables shared with Jaeger v2. Variable names, defaults, and support must be confirmed against Jaeger v1 documentation for the exact version. In particular, `SPAN_STORAGE_TYPE` is not an OpenTelemetry SDK variable and is not placed on applications to configure samplers.

### Example Jaeger v1 Configuration and Variable Placement

In a Jaeger v1 all-in-one example using memory storage, `SPAN_STORAGE_TYPE=memory` was passed to the server container. That variable selected the server's span storage backend. On the application side, `JAEGER_SERVICE_NAME` or other client variables were passed to the application container for the client SDK to read.

```text
Application Container                  Jaeger v1 Container
---------------------                  -------------------
JAEGER_SERVICE_NAME=order-service       SPAN_STORAGE_TYPE=memory
JAEGER_AGENT_HOST=jaeger-agent          ES_SERVER_URLS=... (if using ES)
JAEGER_SAMPLER_TYPE=probabilistic       COLLECTOR_OTLP_ENABLED=... (if supported)
       |                                         ^
       | Jaeger client protocol                  |
       +-----------------------------------------+
```

Putting `SPAN_STORAGE_TYPE` in the application container does not make the Jaeger client switch the server's storage. Putting `JAEGER_AGENT_HOST` in the server container does not tell the server which apps send where; that variable is primarily read by the client.

## 5. Jaeger v2 Uses Component Configuration, Not v1 Server Configuration

Jaeger v2 is built on OpenTelemetry Collector. Server configuration describes components and pipelines: receivers ingest OTLP, processors handle spans, exporters write storage, and extensions provide query and storage backends. The YAML file is passed to the Jaeger v2 process via the binary's config option, such as `--config=/etc/jaeger/config.yaml`.

Abbreviated example of v2 backend configuration:

```yaml
extensions:
  jaeger_storage:
    backends:
      local:
        memory:
  jaeger_query:
    storage:
      traces: local

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  jaeger_storage_exporter:
    trace_storage: local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
```

The example above illustrates configuration boundaries; available components and detailed schemas depend on the deployed Jaeger v2 build. Memory storage is suitable only for testing. For production backends, configure endpoints, authentication, TLS, indexes/schemas, retention, and required extensions per backend documentation.

Set `OTEL_*` environment variables on applications so SDKs export to the open receiver. Put receiver, exporter, storage, and query settings in the Jaeger v2 configuration file. When endpoints must vary by environment, environment variables can supply values to the configuration if supported by the Collector/Jaeger substitution mechanism in use; variables must still be explicitly referenced in YAML. The mere presence of a variable in a container does not alter components.

## 6. Conversion Table When Migrating from Jaeger Client to OpenTelemetry

Migration is not always a one-to-one variable rename. Transport protocols, sampling models, and resource attributes may differ.

| Legacy Jaeger Client Config | Common OpenTelemetry Config Direction | Migration Notes |
|---|---|---|
| `JAEGER_SERVICE_NAME` | `OTEL_SERVICE_NAME` | Sets service name on resource; verify whether SDK uses autoconfigure |
| `JAEGER_TAGS` | `OTEL_RESOURCE_ATTRIBUTES` or resource builder in code | Normalize keys/values and distinguish resource attributes from span attributes |
| `JAEGER_AGENT_HOST` + `JAEGER_AGENT_PORT` | `OTEL_EXPORTER_OTLP_ENDPOINT` + `OTEL_EXPORTER_OTLP_PROTOCOL` | Moves from legacy Agent protocol to OTLP endpoint; requires OTLP receiver on backend |
| `JAEGER_ENDPOINT` | `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` or shared endpoint | Check HTTP path, protocol, and TLS; do not copy URL if protocol changed |
| `JAEGER_SAMPLER_TYPE` | `OTEL_TRACES_SAMPLER` | Sampler names and behaviors are not strictly equivalent |
| `JAEGER_SAMPLER_PARAM` | `OTEL_TRACES_SAMPLER_ARG` | Parameter meaning depends on selected sampler |
| `JAEGER_REPORTER_MAX_QUEUE_SIZE` | `OTEL_BSP_MAX_QUEUE_SIZE` if SDK uses BatchSpanProcessor | Same semantics or defaults are not guaranteed |
| `JAEGER_REPORTER_FLUSH_INTERVAL` | `OTEL_BSP_SCHEDULE_DELAY` if supported by SDK | Measure latency and throughput after migration |

Do not mechanically replace `JAEGER_*` variables with `OTEL_*` across every deployment. Identify which program reads the variable, the current transport, where sampling occurs, and whether the SDK supports the corresponding standard variables. Some applications require updating instrumentation libraries or code configuration before new environment variables take effect.

### Controlled Migration Steps

1. Inventory whether applications use a Jaeger client library or OpenTelemetry SDK; record versions and initialization methods.
2. Identify the current export destination: v1 Agent, Collector HTTP endpoint, or another gateway.
3. Configure the OTLP receiver and network endpoints on Jaeger v2.
4. Configure the OpenTelemetry SDK for service/resource, exporter, protocol, sampler, and propagator.
5. Verify trace IDs propagate across services and spans appear in the same trace.
6. Compare sampling, queues, batching, retries, and export latency before and after migration.
7. Migrate services in small batches; monitor export errors and received span counts before migrating everything.
8. Remove legacy Jaeger client variables after confirming no process still reads them.

## 7. Example Placing Variables Correctly in Docker Compose

The following example illustrates two separate services: the application configures the OpenTelemetry SDK, while Jaeger v2 receives OTLP and serves queries. The Jaeger config file is mounted into the backend container.

```yaml
services:
  jaeger:
    image: jaegertracing/jaeger:2
    command: ["--config=/etc/jaeger/config.yaml"]
    ports:
      - "127.0.0.1:16686:16686"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
    volumes:
      - ./jaeger.yaml:/etc/jaeger/config.yaml:ro

  order-service:
    image: example/order-service:dev
    environment:
      OTEL_SERVICE_NAME: order-service
      OTEL_RESOURCE_ATTRIBUTES: deployment.environment.name=local,service.version=dev
      OTEL_EXPORTER_OTLP_PROTOCOL: grpc
      OTEL_EXPORTER_OTLP_ENDPOINT: http://jaeger:4317
      OTEL_TRACES_SAMPLER: parentbased_traceidratio
      OTEL_TRACES_SAMPLER_ARG: "1.0"
      OTEL_PROPAGATORS: tracecontext,baggage
    depends_on:
      - jaeger
```

The example assumes the application has an OpenTelemetry SDK supporting those variables, Jaeger YAML enables OTLP gRPC on `0.0.0.0:4317`, and both services share a Compose network. `depends_on` only controls basic container start order; it does not guarantee Jaeger is ready to accept OTLP. Applications need export retries or an appropriate health check wait. A ratio of `1.0` is suitable only for low-volume local testing; do not use it by default in high-traffic production systems.

In Compose, the application uses the service hostname `jaeger` to connect internally. Host port mappings like `127.0.0.1:4317:4317` serve host-side access; the application container should not use `localhost:4317` because `localhost` inside that container resolves to the application container itself.

## 8. Example Placing Variables Correctly in Kubernetes

In Kubernetes, SDK variables belong in the application's Pod template. ConfigMaps or Secrets supply environment-specific configuration values. The Jaeger Service exposes the OTLP receiver; the Jaeger container reads its own configuration file.

Example application container configuration snippet:

```yaml
containers:
  - name: order-service
    image: example/order-service:1.8.0
    env:
      - name: OTEL_SERVICE_NAME
        value: order-service
      - name: OTEL_EXPORTER_OTLP_PROTOCOL
        value: grpc
      - name: OTEL_EXPORTER_OTLP_ENDPOINT
        value: http://jaeger-collector.observability.svc:4317
      - name: OTEL_TRACES_SAMPLER
        value: parentbased_traceidratio
      - name: OTEL_TRACES_SAMPLER_ARG
        value: "0.10"
      - name: OTEL_PROPAGATORS
        value: tracecontext,baggage
```

Service `jaeger-collector` must point to Pods with an OTLP receiver listening on the matching port. If using a different namespace, adjust the DNS name and namespace accordingly. Never place these `OTEL_*` variables on the query Pod just because that is where the UI lives; they must be read by the SDK of the application generating spans.

For the Jaeger server, declare the receiver in YAML and mount the configuration into the Pod. Sensitive variables such as passwords or tokens should come from a Secret and be referenced using a supported configuration mechanism. Never embed credentials as literals in `OTEL_EXPORTER_OTLP_HEADERS` inside public manifests or repositories.

## 9. Common Configuration Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| App does not send spans | SDK does not read env, exporter uninitialized, or wrong endpoint | Check app logs, SDK autoconfiguration, and exporter errors |
| Jaeger does not open OTLP port | Only set `OTEL_EXPORTER_OTLP_ENDPOINT` without declaring receiver | Check Jaeger v2 YAML, listeners, and Kubernetes Service |
| App uses `JAEGER_AGENT_HOST` but Jaeger v2 does not receive | Client is sending legacy Agent protocol | Migrate SDK/exporter to OTLP or use an intentional compatible gateway |
| Traces appear under unexpected service name | `OTEL_SERVICE_NAME` missing, overridden in code, or unexpected resource merge | Inspect span resource attributes and SDK configuration |
| Only partial traces appear | Sampling, propagation, or export failure | Check sampler, traceparent, queues, and collector metrics |
| Jaeger v1 does not use expected storage | Server var placed on wrong binary/entrypoint or wrong version | Check startup flags, logs, and exact Jaeger v1 docs |
| Jaeger v2 reports unknown component | Copied component config from another version/distribution | Verify component is built into image and matches YAML schema |
| OTLP/HTTP returns 404 | Endpoint path or protocol mismatch | Check `/v1/traces`, signal-specific endpoint, and HTTP listener |
| OTLP/gRPC fails to connect | Wrong port, DNS, TLS, or protocol | Check gRPC endpoint, Service targetPort, and certificates |

When investigating, verify where the variable is declared, which process reads it, and that process's logs. Seeing a variable in `docker inspect` or `kubectl describe` only proves the runtime passed the variable into the container; it does not prove the application or Jaeger actually used it.

## 10. Configuration Verification Procedure from SDK to Backend

1. **Check the application.** Confirm the OpenTelemetry SDK is initialized, autoconfiguration is enabled, and `OTEL_*` variables exist in the right container.
2. **Check resources.** Verify spans have the expected `service.name` and resource attributes.
3. **Check the exporter.** Confirm endpoint, protocol, TLS, headers, and timeout match the receiver.
4. **Check propagation and sampling.** Verify trace context flows across services and the sampler does not drop requests unexpectedly.
5. **Check the Jaeger v2 receiver.** Read YAML, startup logs, listeners, and Service/port mappings.
6. **Check the pipeline.** Verify processors and exporters are activated, spans are not dropped unintentionally, and storage writes succeed.
7. **Check queries.** Search by service, time range, and trace ID to verify stored data is readable.
8. **Cross-check versions.** If Jaeger v1 or legacy Jaeger clients remain, verify exactly which variables belong to clients, which belong to servers, and which binary supports them.

## 11. Principles to Remember

- `OTEL_*` primarily configures the OpenTelemetry SDK inside applications: resource, exporter, protocol, sampler, propagator, and batch processor.
- `JAEGER_*` in many older applications configures Jaeger client libraries; do not assume they control the Jaeger server or Jaeger v2.
- Jaeger v1 server variables like `SPAN_STORAGE_TYPE` or `ES_SERVER_URLS` depend on binary, version, and packaging; they are not SDK variables.
- Jaeger v2 uses Collector component/pipeline configuration to declare OTLP receivers, processors, storage exporters, storage, and query extensions.
- Set export endpoints on the application and configure ingestion listeners on the backend; both sides must match in protocol, host, port, TLS, and network.
- Migrating from Jaeger clients to OpenTelemetry requires checking sampling, resource, propagation, batching, and retry behavior—not just renaming variables.
- Always verify which process reads a variable and inspect actual logs/traces to confirm configuration takes effect.

Understanding the boundary between SDK, Jaeger server, and container runtime makes configuration far easier to verify. The application is responsible for generating and sending telemetry; Jaeger v2 is responsible for receiving, processing, storing, and serving data; Docker/Kubernetes delivers configuration and connects components. Separating these layers properly prevents confusing Jaeger v1 variables with OpenTelemetry variables and gives migrations and troubleshooting a solid foundation.
