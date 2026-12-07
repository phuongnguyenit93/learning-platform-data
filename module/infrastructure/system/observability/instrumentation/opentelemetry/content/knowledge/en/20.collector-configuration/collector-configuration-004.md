# Receivers for Data Ingestion and Distinguishing Push vs. Pull Models

The OpenTelemetry Collector ingests telemetry from applications, agents, or monitoring systems through receivers. A receiver opens an endpoint to accept pushed data, or actively queries a data source periodically. Two common models are **push** and **pull**: the OTLP receiver typically accepts data sent by SDK exporters; the Prometheus receiver actively scrapes metrics endpoints of applications or exporters.

Choosing the model affects how you configure networking, access permissions, collection intervals, detection of down targets, and Collector scaling. A Java/Spring Boot application can send traces, metrics, and logs via OTLP push; at the same time, the Collector can scrape metrics from a Prometheus exposition endpoint. The key is understanding who initiates the data flow and which receiver fits each signal.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, chapter Collector Configuration. It focuses on receiver roles, distinguishing push vs. pull, configuring OTLP and Prometheus receivers, wiring receivers into traces/metrics/logs pipelines, binding endpoints, security, testing, and troubleshooting.

## 1. Receivers Are the Entry Point of the Collector

A receiver is the component that ingests telemetry from a source. Each receiver supports one or more signals and a specific protocol or format. A receiver does not determine the entire data path on its own; it must be declared in a pipeline inside the service configuration.

A basic pipeline consists of:

- **Receiver:** receives or collects data.
- **Processor:** processes data after ingestion, e.g., batching, memory limiting, attributes, or sampling.
- **Exporter:** sends data to a backend or another destination.

~~~mermaid
flowchart LR
    A["Application / exporter / target"] --> B["Receiver"]
    B --> C["Per-signal pipeline"]
    C --> D["Processors"]
    D --> E["Exporters"]
    E --> F["Backend"]
~~~

The Collector can have multiple receivers simultaneously. For example, traces come from OTLP gRPC, metrics come from OTLP or Prometheus scrape, and logs come from OTLP or filelog. Each receiver must be connected to the corresponding pipeline.

### 1.1 Receiver Is Not Synonymous with Exporter

The two components sit at opposite ends:

| Component | Position | Role |
|---|---|---|
| Receiver | Input | Receives or collects telemetry |
| Processor | Middle | Transforms, filters, batches, samples, or protects resources |
| Exporter | Output | Sends telemetry to a backend or another destination |

For example, the OTLP receiver accepts spans from the Java agent; the OTLP exporter sends processed spans to the backend. Although both use OTLP, they are two distinct components and two opposite communication directions.

## 2. Two Collection Models: Push and Pull

### 2.1 Push: Source Actively Sends Data

In the push model, the application or agent initiates requests sending telemetry to the Collector's endpoint. The Collector opens a listener to receive data.

Example with Java/Spring Boot:

1. The OpenTelemetry SDK records spans, metrics, or logs.
2. The exporter aggregates data in batches/intervals.
3. The exporter sends OTLP to the Collector.
4. The OTLP receiver accepts the request and passes data into the pipeline.

~~~mermaid
sequenceDiagram
    participant App as Java / Spring Boot
    participant Exp as OTLP Exporter
    participant Rec as Collector OTLP Receiver
    participant Pipe as Collector Pipeline
    App->>Exp: Generate telemetry
    Exp->>Rec: Push OTLP request
    Rec->>Pipe: Forward signal to pipeline
    Pipe-->>Rec: Ingestion result
    Rec-->>Exp: Response
~~~

Characteristics of push:

- The sender knows the ingestion endpoint.
- Data is usually sent in batches or on an export interval.
- The application handles retries, timeouts, and queues according to SDK/exporter capabilities.
- The Collector can accept multiple sources sending to the same listener.
- If the Collector is unavailable, the exporter may retry or drop data when its queue fills up.

OTLP gRPC and OTLP/HTTP are typical examples of push from SDK to Collector.

### 2.2 Pull: Collector Actively Collects Data

In the pull model, the Collector actively connects to a target's endpoint to fetch data. The target does not need to send telemetry requests to the Collector; it only needs to expose an endpoint in a format the receiver understands.

Prometheus receiver example:

1. The Collector reads the target list and scrape interval.
2. At each interval, the Collector sends an HTTP request to the target's metrics endpoint.
3. The target returns Prometheus exposition data.
4. The receiver converts the data into metric data points.
5. Metrics proceed through the pipeline and exporter.

~~~mermaid
sequenceDiagram
    participant Rec as Collector Prometheus Receiver
    participant App as Spring Boot /metrics
    participant Pipe as Metrics Pipeline
    loop Every scrape interval
        Rec->>App: HTTP GET /actuator/prometheus
        App-->>Rec: Metrics exposition
        Rec->>Pipe: Convert to metric data
    end
~~~

Characteristics of pull:

- The Collector needs network connectivity to each target.
- The receiver controls the scrape interval and timeout.
- Targets do not need to know the Collector's address.
- A down or unresponsive target causes the scrape to fail.
- Scrape/target health status can be detected via corresponding scrape metrics.

Pull fits metrics endpoints accessible from the Collector, especially when the system already uses Prometheus exposition.

### 2.3 Comparing Push and Pull

| Criterion | Push | Pull |
|---|---|---|
| Who initiates connection? | Application/agent/source | Collector |
| Primary endpoint | Collector listener | Target endpoint |
| Receiver examples | OTLP, Jaeger, Zipkin | Prometheus scrape |
| Application configuration | Knows Collector endpoint | Exposes endpoint for Collector access |
| Cadence | Per source exporter/processor | Per scrape interval |
| Detecting unresponsive target | Via export errors/queues | Via scrape failure/target health |
| Network rules needed | Source to Collector | Collector to target |
| Best suited for | Traces, logs, OTLP metrics from SDK | Scraping metrics exposition |

Neither model is universally superior. Choose based on source protocol, network topology, operational requirements, and how the system manages targets.

## 3. OTLP Receiver: Ingesting Push from Java/Spring Boot

The OTLP receiver supports receiving telemetry over gRPC and HTTP. Configurations commonly use port 4317 for gRPC and 4318 for HTTP, though actual ports depend on deployment configuration.

Example configuring both protocols:

~~~yaml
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
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

In this example, one OTLP receiver serves all three signals. Each pipeline declares the receiver it uses. If an application only sends traces, only the traces pipeline may be needed; metrics and logs must be declared when you want to ingest those signals.

### 3.1 Configuring Endpoint and Bind Address

The `endpoint` field specifies the listener address and port of the receiver.

- `127.0.0.1:4317` or `localhost:4317`: accepts loopback connections only within the same network namespace.
- `0.0.0.0:4317`: listens on all IPv4 interfaces.
- `[::]:4317`: can be used for IPv6 depending on environment and OS configuration.

In containers, binding to `localhost` inside the Collector container usually prevents other containers from connecting. If the application runs in another container or host, bind on an appropriate interface and configure firewalls/network policies to restrict access sources.

Binding `0.0.0.0` does not mean the endpoint is automatically secure or accessible from the Internet. Reachability also depends on port publishing, routing, firewalls, service exposure, and authentication.

### 3.2 Sending from the Java Agent

Example Java application sending OTLP gRPC:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

If using OTLP/HTTP Protobuf:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

The hostname `otel-collector` must resolve from the application's runtime environment, such as Docker Compose service DNS or Kubernetes Service DNS. Do not use `localhost` when the Collector is in another container or pod, unless a sidecar/local listener is in the same network namespace.

## 4. Prometheus Receiver: Scraping Metrics via Pull

The Prometheus receiver actively scrapes endpoints providing Prometheus exposition. This is a pull receiver commonly used to collect metrics from applications, exporters, or systems already exposing HTTP endpoints.

Example Collector scraping a Spring Boot application:

~~~yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: orders-api
          scrape_interval: 15s
          scrape_timeout: 10s
          metrics_path: /actuator/prometheus
          static_configs:
            - targets:
                - orders-api:9464

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [batch]
      exporters: [debug]
~~~

This is an illustrative configuration. Port and path must match the actual endpoint exposed by the application. If the Spring Boot Actuator Prometheus endpoint runs on a separate management port, use that exact port rather than inferring from the main HTTP port.

### 4.1 Scrape Interval and Timeout

- `scrape_interval`: time interval between scrapes.
- `scrape_timeout`: maximum time to wait for a single scrape to complete.
- `metrics_path`: HTTP path of the metrics endpoint.
- `targets`: list of hosts/ports the Collector accesses.

Normally `scrape_timeout` must not exceed `scrape_interval`. Too short an interval increases requests and CPU on both Collector and targets; too long an interval updates dashboards slowly and can miss short spikes.

Choose the interval based on operational needs and target capacity. There is no need to scrape every second if metrics only serve long-term trends.

### 4.2 Static Targets and Service Discovery

Static targets suit small environments or stable endpoint lists. In systems where instances change frequently, use service discovery supported by Prometheus scrape configurations, such as Kubernetes service discovery or file-based discovery depending on receiver version and environment.

When using service discovery, check:

- Does the Collector have permissions to read the discovery API/source?
- Do target labels and relabeling preserve proper service identity?
- Are discovered endpoints reachable from the Collector's network namespace?
- Are terminated instances removed from the target list?
- Do target count and scrape interval avoid excessive load?

Do not manually list individual pods in production configs if the instance list changes frequently.

## 5. Do Not Confuse the Prometheus Receiver with the Prometheus Exporter

These two components have opposite data directions:

| Component | Role | Direction |
|---|---|---|
| Prometheus receiver | Collector scrapes a Prometheus exposition endpoint | Pull into Collector |
| Prometheus exporter | Collector exposes a metrics endpoint for Prometheus server to scrape | Pull from Prometheus server |

For example, the Prometheus receiver pulls metrics from an application into the Collector pipeline. Conversely, the Prometheus exporter opens an endpoint on the Collector for a Prometheus server to read processed metrics.

~~~mermaid
flowchart LR
    A["Spring Boot /metrics"] -->|"Collector scrape"| B["Prometheus Receiver"]
    B --> C["Metrics Pipeline"]
    C --> D["Prometheus Exporter"]
    D -->|"Prometheus server scrape"| E["Prometheus Server"]
~~~

The component names are similar, but their roles and configurations differ. When reading diagrams, always identify which client initiates the HTTP request.

## 6. Common Receivers by Signal

Collector distributions may package different receivers. Not every Collector build has the same component list.

| Receiver | Typically supported signals | Typical model | Data source |
|---|---|---|---|
| OTLP | Traces, metrics, logs | Push | OpenTelemetry SDK/agent |
| Prometheus | Metrics | Pull | Prometheus exposition endpoint |
| Jaeger | Traces | Push | Jaeger instrumentation/client |
| Zipkin | Traces | Push | Zipkin instrumentation/client |
| Filelog | Logs | Read/tail files per config | Log files on filesystem |
| Hostmetrics | Metrics | Periodic collection | Host CPU, memory, disk, network |

Filelog and hostmetrics have their own collection mechanisms; do not force every receiver into a simplistic push/pull label like OTLP and Prometheus. Read the component documentation to understand whether a receiver reads files, polls the OS, or accepts requests.

### 6.1 One Receiver Can Serve Multiple Pipelines

The OTLP receiver can be declared in traces, metrics, and logs pipelines. Each pipeline specifies its own processors/exporters. This does not mean the receiver converts one signal into another; it simply ingests each corresponding telemetry type and routes it to the matching pipeline.

Example:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces-backend]
    metrics:
      receivers: [otlp, prometheus]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics-backend]
    logs:
      receivers: [otlp, filelog]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs-backend]
~~~

The exporter components in the example must be declared in the `exporters` section of the full configuration. A receiver is only initialized when referenced by a pipeline. Component IDs can include instance names like `otlp` or `otlp/edge`; the name after the slash allows configuring multiple instances of the same component type.

## 7. Securing Receiver Endpoints

Receivers can open network ports and accept data from many sources. If endpoints are unprotected, unwanted clients can send fake telemetry, increase costs, or inject untrusted data into backends.

Common safeguards:

- Bind to appropriate interfaces and open only necessary network paths.
- Use TLS to protect data in transit.
- Use mTLS or an authentication extension when client authentication is required.
- Place receivers behind private networks, service meshes, or appropriate gateways.
- Apply firewalls, security groups, and Kubernetes NetworkPolicies.
- Limit request/message sizes and resources.
- Do not leave telemetry ingestion endpoints publicly open without access control.

Example TLS configuration for the OTLP gRPC receiver:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otel/certs/server.crt
          key_file: /etc/otel/certs/server.key
~~~

Certificate/key paths must exist on the Collector container or host filesystem. If using mTLS, configure CA/client authentication per the Collector version's schema and manage certificate rotation.

### 7.1 Authentication Extension

The Collector can integrate an authenticator extension with a receiver if the component supports it. Illustrative example configuring basic auth server:

~~~yaml
extensions:
  basicauth/server:
    htpasswd:
      file: /etc/otelcol/htpasswd

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        auth:
          authenticator: basicauth/server

service:
  extensions: [basicauth/server]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

The example must match an authenticator component available in the deployed Collector distribution and version. The `htpasswd` file must be mounted and protected with proper file permissions. Do not store passwords or tokens directly in configuration files committed to a repository.

## 8. Scaling Receivers and Routing Data

When running multiple Collector instances, determine how push or pull sources are distributed.

### 8.1 Scaling with Push

With OTLP push, applications can send to a load balancer or service fronting multiple Collectors. Watch out for:

- The load balancer must support the protocol used, especially HTTP/2 for gRPC.
- Collectors must have equivalent pipeline configurations.
- SDK retries must have limits and backoff.
- If using tail sampling, spans with the same Trace ID must reach the same tail-sampling instance or be routed by Trace ID via an appropriate mechanism.
- Do not assume random load balancing guarantees spans of the same trace land on the same Collector.

Tail sampling needs to gather enough spans of a trace before making a decision. If a load balancer scatters spans of the same trace across multiple independent Collectors, each instance may see an incomplete trace. You can use a gateway/agent tier and trace-aware routing to send the same Trace ID to the same processing group.

### 8.2 Scaling with Pull

With the Prometheus receiver, if multiple Collector instances scrape the same target, the target receives duplicate requests and metrics may be ingested multiple times. Targets or scrape ownership must be clearly partitioned.

Strategies include:

- Sharding targets across instances.
- Using service discovery and relabeling to distribute targets.
- Running one Collector to scrape a target group and export to a shared backend.
- Using leader election or sharding mechanisms if supported by the platform.

Do not blindly duplicate scrape configurations across all replicas without accounting for duplicate scraping.

## 9. Push OTLP and Pull Prometheus in the Same System

A Java/Spring Boot application can use both models:

- The Java agent pushes traces via OTLP.
- The SDK pushes metrics/logs via OTLP.
- The Prometheus receiver scrapes the metrics endpoint of the application or another exporter.

This is useful when dealing with legacy telemetry sources or collecting metrics from components that only support Prometheus exposition. However, if the same metric is emitted via OTLP and simultaneously scraped from a Prometheus endpoint, duplicate data can occur.

~~~mermaid
flowchart TD
    A["Spring Boot application"] -->|"OTLP push traces"| B["OTLP Receiver"]
    A -->|"OTLP push metrics/logs"| B
    A -->|"Expose /actuator/prometheus"| C["Prometheus Receiver"]
    B --> D["Collector pipelines"]
    C --> D
    D --> E["Backend"]
~~~

Before enabling both paths, decide which metric travels through which path. Compare metric names, Resources, attributes, and timestamps to spot duplicate series.

## 10. Observing the Receiver Itself

The Collector needs internal telemetry to monitor receivers:

- Number of requests or scrape attempts.
- Accepted/refused telemetry.
- Failed scrapes and scrape duration.
- Receiver errors and decode failures.
- Queue pressure downstream of the receiver.
- Process memory and CPU.
- Network connections and request rates.

Internal metric names vary across Collector versions and components. Check the internal telemetry of the running version and its corresponding dashboards. Do not assume a metric name from an older version exists in a newer one.

For the Prometheus receiver, scrape metrics help distinguish an unresponsive target from a failing pipeline exporter. For the OTLP receiver, accepted/refused data and receiver errors help isolate issues before data enters processors.

## 11. Testing Receiver Configuration

Before deploying, verify the configuration is valid and the receiver can connect to the right sources.

### 11.1 Validate Collector Configuration

Use the validate command for the exact deployed distribution and version. Example:

~~~bash
otelcol validate --config=/etc/otelcol/config.yaml
~~~

The binary name may be `otelcol`, `otelcol-contrib`, or another distribution name. Different builds have different components; a successful validation only confirms the syntax and that the build recognizes the components—it does not prove network connectivity or that data actually reaches the backend.

### 11.2 Testing OTLP Push

- Confirm the Collector is listening on the right port.
- Confirm the application can resolve the Collector hostname.
- Verify protocol and endpoint match.
- Send a test request and check receiver logs/metrics.
- Confirm data enters the right signal pipeline.
- Verify the downstream exporter and backend.

### 11.3 Testing Prometheus Pull

- Confirm the target endpoint returns HTTP 200.
- Check the metrics path and port.
- Confirm the target is reachable from the Collector's network namespace.
- Cross-check scrape interval and timeout.
- Check scrape status and target health.
- Confirm metric data enters the metrics pipeline.

You can use `curl` from the Collector's environment or a debug container sharing the same network policy to test the endpoint. A command that works from a developer laptop does not necessarily work from inside the Collector container.

## 12. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Java exporter cannot connect to OTLP receiver | Wrong endpoint, port, or protocol | Cross-check gRPC 4317 / HTTP 4318 and receiver config |
| Connection refused | Receiver not bound to right interface or port not open | Check endpoint bind address and port publishing |
| Collector only receives data from localhost | Bound to loopback inside container | Bind appropriate interface and restrict access with network policy |
| Prometheus target DOWN | Wrong target DNS, port, path, or network | Test from Collector's network namespace |
| Scrape timeout | Target is slow or timeout is too short | Measure endpoint latency and adjust interval/timeout |
| Duplicate metrics | Multiple Collectors scraping same target or same metric via OTLP and Prometheus | Partition target ownership and pick one ingestion path |
| Pipeline reports receiver does not exist | Component missing from distribution or wrong ID | Use correct distribution/component ID |
| Receiver ingests data but backend is empty | Processor drops/filters data or exporter fails | Check each stage and exporter queue |
| TLS handshake failure | Certificate, hostname, CA, or protocol mismatch | Check trust chain and SAN |
| Tail sampling missing spans | Spans of same trace hit multiple independent Collectors | Use trace-aware routing |
| No scraped metrics in pipeline | Receiver not referenced in metrics pipeline | Add receiver to the proper signal pipeline |

## 13. Workflow for Selecting and Configuring a Receiver

When integrating a new telemetry source:

1. Identify the signals to receive: traces, metrics, or logs.
2. Identify whether the source supports OTLP, Prometheus exposition, Jaeger, Zipkin, files, or another protocol.
3. Determine push vs. pull by seeing who initiates the connection.
4. Select a receiver available in the Collector distribution.
5. Configure endpoint bind, port, protocol, or scrape targets.
6. Attach the receiver to the right signal pipelines.
7. Configure appropriate processors and exporters.
8. Secure the endpoint with TLS/authentication/network policies.
9. Check scaling, duplicate ingestion, and routing.
10. Validate the config and test connectivity from the exact network namespace.
11. Monitor receiver errors, scrape status, accepted/refused data, and downstream exports.
12. Document receiver ownership and operations to prevent duplicate collection by multiple Collectors.

Receivers define how telemetry enters the Collector. Push fits when applications or agents actively send OTLP to a listener; pull fits when the Collector needs to scrape endpoints like Prometheus exposition. When you choose the right receiver, configure it in the proper signal pipelines, enforce network/security controls, and clearly partition target ownership, the Collector can ingest traces, metrics, and logs from Java/Spring Boot and other systems consistently and reliably.
