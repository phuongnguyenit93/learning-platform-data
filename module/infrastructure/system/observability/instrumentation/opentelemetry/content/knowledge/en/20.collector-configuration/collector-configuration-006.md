# Exporters and Destination Configuration

The OpenTelemetry Collector receives telemetry from applications, processes data along pipelines, and forwards it to one or more observability systems. Within that pipeline, the **Exporter** is responsible for sending traces, metrics, or logs to a destination such as Jaeger/Tempo, a Prometheus-compatible backend, a logging system, or another Collector.

Exporter configuration must specify the right protocol, destination address, TLS, authentication, timeouts, and retry policies on error. At the same time, the exporter must be declared in the right pipeline for each signal. An exporter defined in YAML but not referenced in a pipeline will not receive data.

This lesson covers choosing between OTLP gRPC and OTLP/HTTP, configuring endpoints, securing connections, controlling retries and sending queues, exporting to multiple backends, and verifying data from Java/Spring Boot applications through the Collector.

## 1. Position of the Exporter in a Collector Pipeline

A Collector pipeline typically has three parts:

1. **Receiver** ingests telemetry from applications or an upstream Collector.
2. **Processor** inspects, transforms, filters, batches, or applies policies.
3. **Exporter** sends data out to a backend or another receiving system.

~~~text
Java / Spring Boot
       |
       | OTLP: traces, metrics, logs
       v
+-----------------------------+
| OpenTelemetry Collector     |
|                             |
| Receiver: OTLP              |
|       |                     |
| Processor: memory_limiter   |
|       |                     |
| Processor: batch            |
|       |                     |
| Exporter: OTLP / OTLP-HTTP  |
+-------|---------------------+
        |
        +------> Trace backend
        +------> Metrics backend
        +------> Logs backend
~~~

A pipeline is declared separately per signal:

- `traces`: processes spans and trace data.
- `metrics`: processes metric data.
- `logs`: processes log records.

An exporter can be used in one or more pipelines if the component supports the corresponding signals. Exporter names take the form `type[/name]`, for example `otlp/traces-backend` or `otlphttp/logs-backend`. The `/name` suffix distinguishes multiple configurations of the same exporter type.

### 1.1. Exporter Must Be Wired into a Pipeline

Minimal example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  batch:

exporters:
  otlp/traces-backend:
    endpoint: tempo:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/traces-backend]
~~~

In this example, `otlp/traces-backend` is both defined under `exporters` and referenced in `service.pipelines.traces.exporters`. If you omit the final reference, the Collector does not automatically send traces to that exporter.

### 1.2. Each Signal Needs an Appropriate Export Path

An application may emit all three signals—traces, metrics, and logs—while the backends receiving each signal differ. Therefore, inspect the three pipelines independently. For instance, traces go to Tempo, metrics go to a Prometheus-compatible endpoint, and logs go to a centralized log system.

Do not assume an exporter accepting traces automatically handles metrics and logs. Check the exporter's capabilities in the running Collector distribution and declare the exporter in the proper pipelines.

## 2. Choosing OTLP gRPC or OTLP/HTTP

OTLP is the standard protocol for transmitting OpenTelemetry data. The Collector commonly provides two options:

| Feature | OTLP gRPC | OTLP/HTTP |
|---|---|---|
| Transport | HTTP/2 and gRPC | HTTP |
| Typical endpoint | `collector.example.net:4317` | `https://collector.example.net` |
| Signal path | Defined by gRPC service | Typically `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| Exporter config | `otlp` | `otlphttp` |
| Suitable when | Internal communication between services supporting gRPC | Environments preferring HTTP, proxies, or HTTP gateways |

Ports `4317` and `4318` are common defaults for OTLP gRPC and OTLP/HTTP. Deployments can change ports or paths; always use the actual addresses of the receiver and exporter.

### 2.1. OTLP gRPC Exporter

Example sending traces to a Collector or backend with an OTLP gRPC receiver:

~~~yaml
exporters:
  otlp/traces:
    endpoint: tempo:4317
    tls:
      insecure: true
    timeout: 10s
~~~

A gRPC `endpoint` is typically a hostname and port. Do not append `/v1/traces` to a gRPC endpoint. When using TLS, configure certificates and authentication as required by the destination.

`insecure: true` disables TLS protection for the exporter connection. Use it only in development environments or controlled internal networks where the destination is explicitly configured. In production, prefer TLS with certificate verification.

### 2.2. OTLP/HTTP Exporter

Example sending logs over OTLP/HTTP:

~~~yaml
exporters:
  otlphttp/logs:
    endpoint: https://logs.example.net
    compression: gzip
    timeout: 10s
~~~

With a base endpoint configured, the OTLP/HTTP exporter typically appends the signal path automatically, such as `/v1/logs`. Signal-specific endpoints can be configured if needed; check the exporter version's schema to avoid appending paths twice.

For example:

- Base endpoint: `https://collector.example.net`
- Logs path: `/v1/logs`
- Traces path: `/v1/traces`
- Metrics path: `/v1/metrics`

If a gateway requires a custom prefix or path, configure the corresponding endpoint and verify with an actual request.

### 2.3. Choosing Protocol Based on Network Path

OTLP gRPC generally fits internal infrastructure communication that supports HTTP/2. OTLP/HTTP can be more convenient when traversing HTTP proxies, ingresses, or gateways.

Check the following factors before choosing:

- Network policies and firewalls allow the target port.
- Proxies support the required protocol and HTTP/2.
- Where TLS termination resides: Collector, ingress, or gateway.
- Whether the backend supports OTLP directly or needs an intermediate Collector.
- Whether the destination requires authentication headers or tenant headers.

## 3. Configuring Endpoints and Routing to Backends

The endpoint must point to an address reachable by the **Collector process**. If the Collector runs in Kubernetes, hostnames typically resolve via in-cluster Service DNS. If the Collector runs outside the cluster, use a network address reachable from the Collector host.

Example:

~~~yaml
exporters:
  otlp/traces:
    endpoint: tempo.observability.svc.cluster.local:4317
    tls:
      insecure: true

  otlphttp/metrics:
    endpoint: https://metrics-gateway.example.net

  otlphttp/logs:
    endpoint: https://logs-gateway.example.net
~~~

The addresses in the example are illustrative. Replace them with actual DNS names, ports, and paths from your system.

### 3.1. Do Not Use `localhost` to Point to Another Machine

`localhost` always resolves to the network namespace of the running process itself. If the Collector runs in its own container, `localhost:4317` inside the Collector container is not the address of a backend in a different container.

In Docker Compose, use the service name as the hostname. In Kubernetes, use the Service DNS name. On VMs, use a DNS name or IP routable from the machine running the Collector.

### 3.2. Distinguishing Receiver and Exporter Addresses

The Collector can simultaneously receive OTLP from applications and export OTLP to backends. These two addresses serve different roles:

- Receiver endpoint: where applications connect to the Collector.
- Exporter endpoint: where the Collector connects to the backend.

For example, applications send to `otel-collector:4317`; the Collector then sends to `tempo:4317`. Do not point an exporter back to its own receiver unless designing an intentional forwarding topology, as it can create a data loop.

## 4. TLS and Certificate Verification

When sending telemetry over the network, encrypt transport with TLS. The exporter needs to trust the backend's server certificate. In environments requiring mutual TLS (mTLS), the Collector must also provide a client certificate.

Example using an internal CA:

~~~yaml
exporters:
  otlp/traces:
    endpoint: tempo.example.net:4317
    tls:
      ca_file: /etc/otel/certs/backend-ca.pem
      cert_file: /etc/otel/certs/collector-client.pem
      key_file: /etc/otel/certs/collector-client-key.pem
~~~

In an mTLS configuration, the backend must trust the client certificate provided by the Collector. Certificate paths must exist inside the Collector runtime environment and the process must have read permissions.

### 4.1. Do Not Disable Certificate Verification in Production

Do not bypass certificate verification to work around TLS errors in production. If the handshake fails, check:

- Does the CA certificate match the CA that signed the backend certificate?
- Is the certificate valid (not expired) with a matching hostname/SAN?
- Can the Collector access the CA/client certificate files?
- Is the system clock skewed significantly?
- Does the backend require mTLS?
- Is a proxy or load balancer swapping certificates along the path?

`insecure: true` and `insecure_skip_verify` do not mean the same thing. `insecure: true` typically establishes a non-TLS connection; `insecure_skip_verify` skips certificate verification on a TLS connection, weakening protection. Do not use these settings in place of proper CA configuration.

## 5. Authentication and Headers

Some backends require an API key, bearer token, or tenant header. Headers can be passed in the exporter configuration if supported by the component:

~~~yaml
exporters:
  otlphttp/traces:
    endpoint: https://telemetry.example.net
    headers:
      Authorization: "Bearer ${env:OTEL_EXPORT_TOKEN}"
      X-Scope-OrgID: "team-checkout"
~~~

The Collector supports environment variable expansion using the `${env:VARIABLE_NAME}` syntax in configs. The environment variable must be present in the Collector process before startup. Do not hardcode real tokens directly in committed configuration files.

### 5.1. Secret Management

Tokens can be supplied via a platform secret store, Kubernetes Secret, or system secret manager. YAML files should only reference environment variables or secret mechanisms supported by the deployment.

Example declaration in Kubernetes:

~~~yaml
env:
  - name: OTEL_EXPORT_TOKEN
    valueFrom:
      secretKeyRef:
        name: telemetry-export-credentials
        key: token
~~~

The snippet above is the environment variable declaration inside the Collector container. Ensure the secret is mounted/injected into the right container and not printed to logs when debugging configurations.

### 5.2. Authenticator Extension

For more complex authentication schemes, the Collector can use an authenticator extension if supported by the distribution and exporter. Extensions can handle Basic Auth, bearer tokens, or system-specific authentication mechanisms.

When using an extension, declare it, enable it in `service.extensions`, and reference it from the exporter according to the component schema. Do not assume every exporter or every Collector build includes the same set of extensions.

## 6. Timeout, Retry, and Sending Queue

Connections to backends can be slow, temporarily drop, or be rate-limited. Exporters usually provide settings to cap send duration, retry on failures, and queue data waiting to be sent.

Distinguish three concepts:

- **Timeout** limits how long a single send attempt is allowed to wait.
- **Retry** reattempts sending on transient, recoverable errors.
- **Sending queue** holds batches waiting for the exporter to send, decoupling telemetry ingestion rate from backend acceptance rate.

Example:

~~~yaml
exporters:
  otlp/traces:
    endpoint: tempo:4317
    tls:
      insecure: true
    timeout: 10s
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000
~~~

Exact field names and defaults depend on the exporter helper version in the Collector distribution. Verify the exact schema for the deployed version.

### 6.1. Timeout

Timeout prevents a single send call from hanging indefinitely when a backend is unresponsive. Setting the timeout too short can trigger unnecessary retries when the backend is simply slow. Setting it too long keeps queues occupied longer and increases latency.

Choose a timeout based on normal backend latency, batch sizes, and network characteristics. Monitor timeout rates to tune it.

### 6.2. Retry on Failure

Retries help with transient errors like connection resets or temporary backend overload. Not every error should be retried indefinitely. Configuration errors, invalid certificates, or rejected authentication usually will not resolve without fixing the root cause.

`max_elapsed_time` bounds the total time the exporter keeps retrying a batch. Once exceeded, the batch may be dropped and telemetry lost. Monitor exporter failures and queue saturation to detect this condition.

### 6.3. Sending Queue

The sending queue allows the exporter to accept batches and dispatch them asynchronously. `queue_size` is capacity measured in the queue units used by the exporter helper; do not assume it always equals the number of original spans or messages. Queue accounting depends on sizer configuration and version.

Too small a queue can fill up during brief backend disruptions. Too large a queue increases memory usage and can delay awareness of an outage. Balance it against:

- Average and peak telemetry throughput.
- Batch sizes.
- Expected duration of backend outages.
- Memory allocated to the Collector.
- Retry policy and acceptable data-loss window.

An in-memory sending queue does not guarantee data survives an unexpected Collector process stop. If durability across restarts is required, evaluate a persistent queue/storage extension and storage mechanisms supported by your Collector version.

## 7. Batch and Memory Limiter Before Export

The `batch` processor groups multiple telemetry records into batches to reduce send calls and improve network efficiency. The `memory_limiter` helps the Collector control memory usage during traffic spikes or backend slowdowns.

Example:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15

  batch:
    send_batch_size: 1024
    timeout: 5s
~~~

In the pipeline, place `memory_limiter` before the `batch` processor:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
~~~

`send_batch_size` is the threshold triggering a batch send; if a hard cap on batch size is required, check and configure `send_batch_max_size` according to the running version's schema.

`batch` does not replace `sending_queue`. The `batch` processor groups data before forwarding; the `sending_queue` resides inside the exporter helper and holds batches awaiting dispatch.

## 8. Sending One Signal to Multiple Backends

The Collector can fan out one pipeline to multiple exporters. For instance, the same traces are sent to a primary backend and an analytics/archive backend:

~~~yaml
exporters:
  otlp/primary:
    endpoint: tempo-primary:4317
    tls:
      insecure: true

  otlp/archive:
    endpoint: tempo-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/primary, otlp/archive]
~~~

The two exporters maintain independent queues, retries, and connection states. If one backend fails, its exporter can continue retrying per its configuration while the other exporter keeps delivering data. However, prolonged failures can still fill the failing branch's queue and drop data on that branch.

### 8.1. Do Not Duplicate Exporters Unnecessarily

Every exporter adds network traffic, queue memory, and backend storage costs. Only fan out when there is a clear requirement such as backup archiving, separate analytics, or cross-region forwarding.

If two backends need different subsets of data, use separate processors or pipelines to filter/transform data before export. Do not send all data everywhere and filter only at the backend if that inflates costs or unnecessary data exposure.

## 9. Complete Configuration for Traces, Metrics, and Logs

The following example illustrates a Collector receiving OTLP over gRPC/HTTP, applying `memory_limiter` and `batch`, and sending each signal to its own destination. Hostnames and tokens are placeholders to be replaced per environment.

~~~yaml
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
    limit_percentage: 75
    spike_limit_percentage: 15

  batch:
    send_batch_size: 1024
    timeout: 5s

exporters:
  otlp/traces:
    endpoint: tempo.observability.svc.cluster.local:4317
    tls:
      insecure: true
    timeout: 10s
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000

  otlphttp/metrics:
    endpoint: https://metrics.example.net
    headers:
      Authorization: "Bearer ${env:OTEL_METRICS_TOKEN}"
    compression: gzip
    timeout: 10s
    retry_on_failure:
      enabled: true
      max_elapsed_time: 300s
    sending_queue:
      enabled: true
      queue_size: 3000

  otlphttp/logs:
    endpoint: https://logs.example.net
    headers:
      Authorization: "Bearer ${env:OTEL_LOGS_TOKEN}"
    compression: gzip
    timeout: 10s
    retry_on_failure:
      enabled: true
      max_elapsed_time: 300s
    sending_queue:
      enabled: true
      queue_size: 3000

  debug:
    verbosity: basic

extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces, debug]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/metrics]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/logs]
~~~

In this example:

- Traces travel over OTLP gRPC to Tempo.
- Metrics and logs travel over OTLP/HTTP to two separate endpoints.
- Each exporter has tailored timeout, retry, and queue settings.
- The `debug` exporter aids inspecting data in test environments.
- The `health_check` extension provides an endpoint for Collector health checks.

The `debug` exporter should generally only be used during testing or controlled diagnostics. Detailed verbosity can print large volumes of data, inflate logs, and expose attributes that should not be displayed.

### 9.1. Checking the OTLP/HTTP Endpoint

The example uses base endpoint `https://metrics.example.net`, assuming the backend accepts default OTLP/HTTP paths. If the backend requires a custom prefix or endpoint, configure the endpoint matching the exporter schema. Do not append `/v1/metrics` to the base endpoint if the exporter appends the path automatically and the config does not use a signal-specific endpoint.

### 9.2. Checking Exporter Availability in the Collector Build

Collector Core, Contrib, and custom distributions do not necessarily include the same components. If the configuration reports a nonexistent exporter, check the component name and running build. You may need a distribution with that exporter or a custom-built Collector containing it.

## 10. Exporter Configuration for Java/Spring Boot

Java applications typically just send telemetry to the Collector. The Collector is responsible for routing to backends. This shields the application from needing to know which final backend is in use.

Example Java Agent sending OTLP gRPC to the Collector:

~~~bash
OTEL_SERVICE_NAME=checkout-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

If the application sends via OTLP/HTTP:

~~~bash
OTEL_SERVICE_NAME=checkout-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

This is the application-side configuration. This endpoint points to the Collector's receiver, not the exporter endpoint to the final backend. Service names and Resource attributes must be configured consistently so backends can distinguish applications.

### 10.1. Per-Signal Endpoints

Separate endpoints for traces, metrics, and logs can be configured on the SDK/agent when needed. However, if using the Collector as a shared gateway, usually one receiver endpoint suffices and the Collector routes per pipeline.

Do not configure an application to send directly to the backend while also sending the same data through the Collector unless intentional; doing so can create duplicate records and increase costs.

### 10.2. Collector as the Backend Configuration Boundary

When backends change, applications can keep sending OTLP to the same Collector endpoint. Only the Collector's exporter needs updating and pipeline testing. This reduces the burden of redistributing endpoint, credential, and TLS configs to every service.

## 11. Testing and Diagnosing Exporters

A valid YAML file does not prove the Collector is sending data successfully. Verify from configuration down to network connectivity and the backend.

Basic workflow:

1. Confirm the Collector starts with the right configuration file.
2. Check startup logs for missing components or invalid schema fields.
3. Check the health check endpoint if the extension is enabled.
4. Send a request through the Java/Spring Boot application.
5. Confirm the Collector receives telemetry at the receiver.
6. Confirm the exporter sends data without continuous retry errors.
7. Search for the service name, trace ID, or metric/log record in the backend.
8. Inspect queues and memory as load increases.

### 11.1. Using the Debug Exporter in Test Environments

The `debug` exporter can display telemetry that has passed through receivers and processors. If data appears in the debug exporter output but is missing from the backend, the issue likely lies in the destination exporter, endpoint, TLS, authentication, or backend ingestion.

If no data appears in the debug exporter, verify that the application sends to the right endpoint, the receiver enables the matching protocol, and the pipeline handles that signal.

### 11.2. Monitoring Collector Internal Telemetry

The Collector can expose internal telemetry to observe ingested/exported counts, exporter errors, queues, and memory usage. Metric names and how they are enabled depend on the Collector version.

Indicators to monitor:

- Number of spans, metric points, and log records received.
- Number of records successfully sent by the exporter.
- Number of failed or dropped records.
- Exporter queue size and queue capacity.
- Retry count and send latency.
- Memory usage and number of times the memory limiter refused data.

If the queue grows continuously while the backend receives no data, check ingest rate, authentication errors, and network connectivity. If the queue fills up, the Collector may have to refuse new data or propagate backpressure to receivers.

## 12. Common Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Collector reports nonexistent exporter | Distribution lacks component or misspelled name | Check build and component registry |
| Pipeline exports no data | Exporter not referenced in pipeline | Check `service.pipelines.<signal>.exporters` |
| gRPC connection failed | Wrong host/port, DNS, or firewall | Test endpoint from Collector's environment |
| OTLP/HTTP returns 404 | Wrong base path or signal path appended twice | Check endpoint and `/v1/<signal>` |
| TLS handshake error | CA, hostname, certificate, or mTLS mismatch | Check cert chain and file read permissions |
| Backend returns 401/403 | Missing/expired token or insufficient permissions | Check secret and auth header |
| Data arrives for only one signal | Other pipelines unconfigured or exporter lacks signal support | Inspect traces/metrics/logs separately |
| Queue grows to capacity | Backend slow, unreachable, or prolonged retries | Check exporter errors, queue, and ingest rate |
| Data lost after Collector restart | Queue stored in memory only | Evaluate persistent queue/storage |
| Duplicate data in backend | App sends both directly and via Collector, or redundant fan-out | Inspect export paths |
| Collector uses excessive memory | Large batch/queue or backend cannot keep up | Tune memory limiter, batch, and queue |
| Debug exporter prints too much data | High verbosity in high-traffic environment | Lower verbosity or disable after diagnostics |

## 13. Production Exporter Deployment Checklist

- [ ] Select an exporter present in the running Collector distribution.
- [ ] Declare distinct exporters per backend or signal as needed.
- [ ] Attach exporters to the right traces, metrics, or logs pipelines.
- [ ] Use endpoints reachable by the Collector process.
- [ ] Choose OTLP gRPC or OTLP/HTTP matching the backend and network.
- [ ] Verify OTLP/HTTP signal paths.
- [ ] Enable TLS and verify CA/hostname in production.
- [ ] Use mTLS when the backend requires client certificates.
- [ ] Supply authentication tokens via secret managers or environment variables.
- [ ] Set timeouts matching latency and batch size.
- [ ] Configure bounded retries (`max_elapsed_time`).
- [ ] Enable the sending queue and size it for throughput, memory, and expected outages.
- [ ] Place `memory_limiter` before the `batch` processor.
- [ ] Fan out to multiple backends only with clear purpose.
- [ ] Avoid high-verbosity debug exporters in production.
- [ ] Monitor exporter failures, queue saturation, memory, and backend ingestion.
- [ ] Test traces, metrics, and logs from a real request.

## Conclusion

Exporters determine where and how the Collector sends telemetry. Proper configuration requires reachable endpoints, the right OTLP protocol, valid TLS and authentication, bounded timeouts/retries, and a properly sized sending queue. Every exporter must be referenced in the pipeline for the right signal. When the Collector ingests traces, metrics, and logs from Java/Spring Boot and routes them to backends, applications can keep a stable export target while destination configurations are managed centrally in the Collector.
