# Configuring Endpoints, Publish Intervals, and Authentication Credentials

Micrometer can export metrics from a Java application over the OpenTelemetry Protocol (OTLP) to the OpenTelemetry Collector or an OTLP-capable backend. When configuring the export path, you need to specify the correct metrics receiving endpoint, transport protocol, publish interval, and authentication credentials. A wrong path or confusing HTTP and gRPC ports can leave the application running while metrics never reach the collector.

With Micrometer's OTLP registry, the application typically sends metrics periodically over OTLP/HTTP with Protobuf. The default HTTP endpoint usually uses port 4318 and path /v1/metrics. Port 4317 is typically reserved for OTLP/gRPC; you cannot simply change the port number to turn a gRPC endpoint into an HTTP endpoint.

## 1. Metrics Export Flow over OTLP

The basic flow consists of the following components:

~~~mermaid
flowchart LR
    A["Java Application"] --> B["Micrometer MeterRegistry"]
    B --> C["OTLP Registry"]
    C -->|"OTLP/HTTP Protobuf"| D["OpenTelemetry Collector"]
    D --> E["Metrics Backend"]
    E --> F["Dashboard / Alert"]
~~~

Business code records Counter, Gauge, Timer, or DistributionSummary measurements into MeterRegistry. The OTLP registry collects meters periodically, converts them to the OTLP metrics data model, and sends HTTP requests to the receiver. The Collector receives them, can process or enrich the data, and forwards them to the backend via the configured exporter.

The Collector decouples the application from the final backend. The application only needs to know the collector's OTLP endpoint; the collector handles routing, batching, retries, or transformations according to its pipeline configuration.

## 2. Choosing the Right Protocol and Endpoint

The OpenTelemetry Collector typically has two default ports:

| Protocol | Default port | Metrics endpoint |
| --- | ---: | --- |
| OTLP/gRPC | 4317 | Receiver's gRPC endpoint |
| OTLP/HTTP | 4318 | /v1/metrics |

The Micrometer OTLP registry uses OTLP/HTTP. Therefore, the endpoint typically looks like:

~~~text
http://otel-collector:4318/v1/metrics
~~~

Where:

- The http or https scheme determines the transport.
- Host is the DNS name or address of the collector reachable by the application.
- Port is the HTTP receiver port.
- Path /v1/metrics is the OTLP/HTTP metrics receiving path.

Do not configure the collector's root URL if the registry requires the full path to the metrics endpoint. For example, http://otel-collector:4318 may be missing the /v1/metrics path. Check the documentation for the Micrometer version in use to confirm how the url property is interpreted.

### Configuring the Receiver in the OpenTelemetry Collector

Example Collector configuration enabling the OTLP receiver over HTTP:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [debug]
~~~

The receiver listens on port 4318 and the metrics pipeline forwards received data to the debug exporter for inspection. In production, replace or supplement it with an exporter suitable for your backend, and configure authentication and TLS in the places appropriate for your deployment architecture.

If the collector runs in a container or Kubernetes, the host used by the application must be a DNS/service name resolvable from the application's network namespace. localhost only points to the current container or pod itself and does not automatically point to a collector in another container.

## 3. Adding the OTLP Registry Dependency

With Spring Boot, you typically add Actuator and the OTLP registry:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-otlp")
}
~~~

The Spring Boot BOM should manage Micrometer versions so that modules share compatible versions. Do not override micrometer-registry-otlp alone without checking the rest of the Micrometer modules.

When the dependency is present and metrics export is enabled, Spring Boot auto-configuration creates the appropriate registry. Services continue to inject MeterRegistry just as when using other registries:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderMetrics {

    private final MeterRegistry registry;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordCreated() {
        registry.counter(
            "orders.created",
            "channel", "web"
        ).increment();
    }
}
~~~

Business code does not need to send HTTP requests to the collector itself. The registry is responsible for exporting metrics according to configuration.

## 4. Configuring Endpoint and Publish Interval in Spring Boot

You can configure the OTLP metrics exporter in application.yml:

~~~yaml
management:
  otlp:
    metrics:
      export:
        enabled: true
        url: http://otel-collector:4318/v1/metrics
        step: 30s
        connect-timeout: 5s
        read-timeout: 10s
        batch-size: 10000
~~~

Meaning of the properties:

| Property | Role |
| --- | --- |
| enabled | Enables or disables OTLP metrics export |
| url | OTLP/HTTP endpoint receiving metrics |
| step | Time interval between publishes |
| connect-timeout | Maximum time to wait to establish a connection |
| read-timeout | Maximum time to wait for a response |
| batch-size | Maximum number of meters grouped into one batch per registry configuration |

Property names and default values may change across Spring Boot/Micrometer versions. Verify the configuration metadata for the exact dependency version your project uses before deploying.

### Step Interval vs. Scrape Interval

With OTLP push, the application actively publishes metrics per step. A 30-second step means the registry sends on an approximate 30-second cycle; it is not a Prometheus scrape interval.

| Step | Common impact |
| --- | --- |
| Short, e.g. 10–15 seconds | Data reaches the backend faster; send frequency and network overhead increase |
| Medium, e.g. 30–60 seconds | Balances data freshness latency and export cost |
| Long, e.g. several minutes | Fewer requests, but dashboards and alerts update more slowly |

Choose the step based on incident detection needs, metric volume, payload size, and collector capacity. A shorter step does not automatically make data more accurate; it only changes how export intervals are divided and how often sends occur.

The registry step also differs from the query window in the backend. For example, the registry may publish every 30 seconds while a dashboard computes a rate or rolling window over 5 minutes.

## 5. Batch Size and Payload Limits

The registry can group multiple meters into a single send. Batch size affects how many meters are in one request and the payload size:

- Too large a batch can create heavy requests, increasing temporary memory usage and processing time at the collector.
- Too small a batch can increase the number of requests, HTTP overhead, and processing invocations at the collector.
- The actual number of meters also depends on tags, histogram buckets, resource attributes, and the number of exported series.

Do not choose batch size based solely on the total number of meters in the application. Observe request sizes, response times, errors from the collector, and application resources. If the registry/version in use does not provide a batch-size property, do not invent properties outside the configuration contract; check the capabilities of the specific exporter.

## 6. Authentication Credentials via HTTP Headers

A collector or gateway may require an API key, bearer token, or custom header. OTLP HTTP supports sending headers with requests. Micrometer/Spring Boot can configure a headers map depending on the version in use.

Example with a bearer token:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: https://otel-gateway.example.com/v1/metrics
        headers:
          authorization: Bearer ${OTLP_METRICS_TOKEN}
~~~

Example with an API key:

~~~yaml
management:
  otlp:
    metrics:
      export:
        headers:
          x-api-key: ${OTLP_METRICS_API_KEY}
~~~

Header names, map binding syntax, and placeholders must be verified against the Spring Boot/Micrometer version. A gateway may require a different header name or a token in a specific format. Do not send both a bearer token and an API key if the server does not require them.

### Managing Secrets Safely

- Do not hardcode real tokens in application.yml, build files, Docker images, or repositories.
- Read secrets from environment variables, a secret manager, or the platform's secure configuration mechanism.
- Scope token permissions so it can only send metrics to the intended tenant or endpoint.
- Maintain a process for rotating and revoking tokens.
- Do not log the Authorization header, API keys, or full configuration dumps containing secrets.
- Do not put secrets into resource attributes or metric tags.

The placeholder ${OTLP_METRICS_TOKEN} is only an example. The deployment environment must provide that variable; otherwise, the application should detect the missing configuration at startup rather than sending unauthenticated requests.

## 7. TLS and Securing Transport

When metrics leave a host or cluster, use HTTPS to protect data in transit. Example:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: https://otel-gateway.example.com/v1/metrics
        headers:
          authorization: Bearer ${OTLP_METRICS_TOKEN}
~~~

The application must trust the endpoint's certificate chain and verify the hostname properly. Do not disable certificate verification to work around TLS errors in production. If the collector uses an internal CA, configure the trust store or certificate trust mechanism appropriate for the Java runtime and HTTP client used by the registry.

Mutual TLS requires both a client certificate and a private key. Support for configuring mTLS directly depends on the exporter version and built-in HTTP client; do not assume the url/headers properties are sufficient. If mTLS is required, use the TLS mechanism supported by the registry or place an OTLP gateway/service mesh where it can manage client certificates, and verify end-to-end.

## 8. Resource Attributes and Metric Tags

Resource attributes describe the source emitting telemetry, such as service name, version, and environment. Metric tags describe the analytical dimensions of an individual meter. These two types of metadata serve different purposes.

Example resource attributes:

~~~yaml
management:
  otlp:
    metrics:
      export:
        resource-attributes:
          service.name: order-service
          service.version: 2.4.0
          deployment.environment: production
~~~

Resource attributes help the backend distinguish which service or deployment metrics come from. Tags such as channel=web or result=success group a specific business metric.

Do not put hostnames, pod UIDs, or request IDs into resource attributes if every deployment creates too many distinct resources without a corresponding query need. Similarly, do not put personally identifiable data or secrets into tags. Control cardinality across both resource and metric dimensions.

## 9. Handling Connection and Response Errors

When metrics fail to send, the cause may lie at several layers:

| Symptom | Likely possibilities to check |
| --- | --- |
| Connection refused | Collector is not listening, wrong host/port, or blocked by network policy |
| Unknown host | DNS/service name cannot be resolved from the application |
| 404 Not Found | Wrong path, often missing /v1/metrics or incorrect gateway route |
| 401 Unauthorized | Missing or invalid token |
| 403 Forbidden | Token lacks permission to send to the tenant/endpoint |
| 415 Unsupported Media Type | Receiver/gateway does not accept the encoding or content type |
| 429 Too Many Requests | Collector/gateway rate limit or quota exceeded |
| 5xx | Collector or intermediate backend is experiencing errors |
| Timeout | Connection, collector, or network responds slower than configured timeout |
| TLS handshake failure | Mismatched certificate, hostname, trust store, or TLS protocol |

Investigation procedure:

1. Check registry logs for the URL, status codes, and transport errors; ensure logs do not contain secrets.
2. Verify DNS and TCP connectivity from the exact container/pod running the application.
3. Check whether the OTLP/HTTP receiver is listening on the right port and path.
4. Check the token, tenant permissions, and TLS trust chain.
5. Inspect Collector logs or internal telemetry to determine whether requests reached the receiver.
6. Check whether the metrics pipeline has active receivers and exporters.
7. Check whether the backend receives the data and expected resource attributes.

Do not conclude everything works solely because the application starts up successfully. The exporter may be constructed properly while subsequent publishes still fail due to endpoint, authentication, or network issues.

## 10. Testing the Endpoint Before Integration

Before running the application, you can verify that the Collector is listening on the HTTP port and the OTLP/HTTP route is configured. A request without a valid metrics payload may receive an error response; the goal of this check is to confirm DNS, TCP, TLS, and routing, not to prove telemetry is successfully ingested.

End-to-end testing should use an easily identifiable metric name:

~~~java
Counter counter = registry.counter(
    "otlp.smoke.test",
    "environment", "test"
);
counter.increment();
~~~

Wait at least one step interval, then verify:

- The registry performed a publish.
- The Collector received the request at the OTLP/HTTP receiver.
- The metrics pipeline processed the data.
- The backend shows the expected metric and resource attributes.
- There are no 401/403 errors, timeouts, or decode errors.

With Spring Boot, you can create an integration test with a test OTLP receiver or a test collector in CI. SimpleMeterRegistry cannot test HTTP export, headers, or OTLP serialization.

## 11. Operational Safeguards for Periodic Publishing

Things to monitor after deployment:

- Publish success rate and transport error count.
- Request send duration and payload size.
- Number of exported meters/series and cardinality growth.
- CPU, memory, and threads associated with the exporter.
- Collector receiver accepted/refused records and exporter queue/backpressure if applicable.
- Latency from the time the application records a metric until the backend can query it.

Step, batch size, and timeouts are interrelated. If payloads are large while read-timeout is too short, requests may time out frequently. If step is too short relative to collector capacity, request volume and overhead may increase. Tune based on actual metrics rather than raising timeouts or batch sizes arbitrarily.

If the collector has queue/retry mechanisms, configure and monitor them on the Collector according to the documentation for the running version. Do not assume all export failures from the application are durably stored or retried indefinitely; clearly identify where buffering happens and the potential for data loss when a process stops.

## 12. Combined Configuration Sample

Example application.yml for a Spring Boot application sending metrics to a Collector over HTTPS:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  otlp:
    metrics:
      export:
        enabled: true
        url: https://otel-gateway.example.com/v1/metrics
        step: 30s
        connect-timeout: 5s
        read-timeout: 10s
        batch-size: 10000
        headers:
          authorization: Bearer ${OTLP_METRICS_TOKEN}
        resource-attributes:
          service.name: order-service
          service.version: 2.4.0
          deployment.environment: production
~~~

The sample above illustrates the configuration structure; verify which properties are supported by the Spring Boot version in use. The OTLP_METRICS_TOKEN variable must be supplied via a secret store or deployment environment. The endpoint must support OTLP/HTTP metrics and the certificate must be trusted by the runtime.

If you prefer keeping configuration in application.properties:

~~~properties
management.otlp.metrics.export.enabled=true
management.otlp.metrics.export.url=https://otel-gateway.example.com/v1/metrics
management.otlp.metrics.export.step=30s
management.otlp.metrics.export.connect-timeout=5s
management.otlp.metrics.export.read-timeout=10s
management.otlp.metrics.export.batch-size=10000
management.otlp.metrics.export.headers.authorization=Bearer ${OTLP_METRICS_TOKEN}
~~~

Do not commit real token values into the properties file.

## 13. Pre-Production Checklist for OTLP

- [ ] Added micrometer-registry-otlp at the version managed by the BOM.
- [ ] Endpoint is the full OTLP/HTTP metrics URL, including the /v1/metrics path.
- [ ] Collector has the OTLP/HTTP receiver enabled on the appropriate port.
- [ ] HTTP port 4318 is not confused with gRPC port 4317.
- [ ] Step matches data freshness requirements and collector capacity.
- [ ] Batch size and timeouts are chosen based on actual payloads.
- [ ] Authentication headers are sourced from a secret store or environment variables.
- [ ] HTTPS and certificate validation are enabled when traversing networks that require protection.
- [ ] Resource attributes accurately describe the service and deployment.
- [ ] The Collector metrics pipeline has an exporter to the backend.
- [ ] End-to-end publishing has been tested and metrics verified at the backend.
- [ ] Monitoring is in place for export errors, backpressure, and potential data loss.

Successful OTLP configuration requires aligning three layers: the application sends to the right endpoint and protocol, the collector authenticates and receives the payload, and the pipeline forwards metrics to the backend. Step and batch size govern the sending cadence; headers and TLS protect the transport path. Testing end-to-end after at least one publish interval is the reliable way to confirm metrics actually traverse the entire pipeline.
