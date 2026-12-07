# Exposing endpoints in standalone Java or via Spring Boot Actuator

Prometheus collects metrics by actively sending HTTP requests to an application's endpoint on a scrape interval. With Micrometer, this endpoint can be created manually in a standalone Java application using PrometheusMeterRegistry, or auto-configured by Spring Boot Actuator when the application has the Prometheus registry on the classpath.

Both implementations share the same Micrometer data source but differ in the HTTP server and configuration lifecycle. A standalone Java application creates the registry itself, opens routes, returns scrape content, and manages the server. Spring Boot Actuator manages the endpoint, while the application focuses on declaring dependencies, configuring exposure, and securing the management port.

This lesson belongs to the OBSERVABILITY_INSTRUMENTATION_MICROMETER module. This module guides you in using Micrometer to instrument Java applications with counters, gauges, timers, distribution summaries, and controlled labels; integrating Spring Boot, exporting metrics to monitoring systems, controlling cardinality, testing instrumentation, and interpreting operational measurements.

## Learning objectives

After this lesson, you can:

- Explain how Prometheus scrapes metrics over an HTTP endpoint.
- Create a PrometheusMeterRegistry in standalone Java.
- Expose scrape content through an HTTP server and choose the right path.
- Enable the Prometheus endpoint in Spring Boot Actuator.
- Configure a Prometheus scrape target matching the port and path.
- Verify the endpoint using an HTTP client and the exposition content.
- Secure the endpoint and avoid exposing metrics data to public networks.

## 1. Prometheus scrape model

Prometheus typically operates on a pull model. The Prometheus server periodically sends an HTTP GET to the application's metrics endpoint, reads data exported in the Prometheus exposition format, and stores samples with timestamps.

Basic flow:

```mermaid
flowchart LR
    A["Java application"] --> B["Micrometer MeterRegistry"]
    B --> C["PrometheusMeterRegistry"]
    C --> D["HTTP endpoint /metrics"]
    E["Prometheus server"] -->|"HTTP GET per scrape_interval"| D
    D -->|"Exposition text"| E
    E --> F["Time-series database"]
    F --> G["PromQL / Dashboards / Alerts"]
```

The endpoint is the interface for reading metrics. The application updates Counter, Gauge, Timer, or DistributionSummary meters during business processing; when Prometheus scrapes, the registry generates content reflecting the current state and measurements.

A scrape endpoint needs to meet these key requirements:

- Allow Prometheus access over the configured network and port.
- Return metrics content in a format supported by the Prometheus client and server.
- Use HTTP GET and return a success status for valid scrapes.
- Have stable response time without performing heavy business work during metrics export.
- Not leak sensitive data in metric names, tags, descriptions, or labels.
- Have network policies and authentication appropriate for the deployment environment.

Prometheus does not require the application to actively push each sample to the server in the standard scrape model. The application only needs to expose an endpoint for Prometheus to read.

## 2. Prometheus registry dependency

To use Micrometer with Prometheus, you need to add the registry implementation. With Gradle in a Spring Boot project, you can declare:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Spring Boot dependency management typically handles compatible Micrometer versions. For standalone Java applications not using Spring Boot, add the `io.micrometer:micrometer-registry-prometheus` dependency and manage its version alongside the Micrometer line in use. Avoid mixing incompatible versions of the registry and micrometer-core.

The Prometheus registry provides two core components:

- `PrometheusMeterRegistry` is the MeterRegistry implementation that converts Micrometer meters into Prometheus data.
- `PrometheusConfig.DEFAULT` provides the default configuration for the registry.

Once you have the registry, the application registers meters into it just like any other MeterRegistry.

## 3. Exposing an endpoint in standalone Java

A standalone Java application does not have Spring Boot Actuator, so it must create the HTTP endpoint itself. You can use the JDK HttpServer for small examples or integrate the registry into the HTTP server/framework that the application already uses.

### Creating the registry and meter

Example creating a Counter for the number of completed checkouts:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;

public final class MetricsApplication {

    public static void main(String[] args) throws Exception {
        PrometheusMeterRegistry registry =
                new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);

        Counter completed = Counter.builder("checkout.completed")
                .description("Number of completed checkouts")
                .tag("channel", "web")
                .register(registry);

        completed.increment();

        // Creating the HTTP server and exposing the registry are in the next example.
    }
}
```

The imports in the example use the Prometheus Java client 1.x integration package in current Micrometer versions. For projects using the legacy Prometheus simpleclient-based registry, packages and artifacts may differ; follow the actual dependencies instead of mixing two client generations.

### Opening an HTTP endpoint with JDK HttpServer

The following snippet illustrates a GET endpoint at the `/metrics` path. The registry produces scrape content via `scrape()`, while HttpServer handles receiving requests and returning responses:

```java
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import com.sun.net.httpserver.HttpServer;
import io.micrometer.core.instrument.Counter;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;

public final class StandaloneMetricsServer {

    public static void main(String[] args) throws Exception {
        PrometheusMeterRegistry registry =
                new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);

        Counter completed = Counter.builder("checkout.completed")
                .description("Number of completed checkouts")
                .tag("channel", "web")
                .register(registry);
        completed.increment();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("0.0.0.0", 9464),
                0
        );

        server.createContext("/metrics", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                exchange.sendResponseHeaders(405, -1);
                exchange.close();
                return;
            }

            byte[] body = registry.scrape()
                    .getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                    "Content-Type",
                    "text/plain; version=0.0.4; charset=utf-8"
            );
            exchange.sendResponseHeaders(200, body.length);

            try (OutputStream output = exchange.getResponseBody()) {
                output.write(body);
            }
        });

        ExecutorService executor = Executors.newFixedThreadPool(2);
        server.setExecutor(executor);
        server.start();

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            server.stop(1);
            executor.shutdown();
            registry.close();
        }));
    }
}
```

Key points to understand in the example:

- Port `9464` is an example port for the standalone metrics endpoint; it can be replaced with a deployment configuration.
- Context `/metrics` is the path Prometheus will scrape.
- `registry.scrape()` generates exposition content from the registered meters.
- The handler only serves GET; other request methods receive HTTP 405.
- The Executor allows the HTTP server to process requests with a thread pool.
- The shutdown hook stops the server and closes the registry when the JVM terminates.

JDK HttpServer belongs to the `jdk.httpserver` module. If the application uses the Java module system, declare `requires jdk.httpserver;` in the module descriptor. In a real application, you can expose the same registry via the existing HTTP server rather than opening a separate server.

Binding to `0.0.0.0` allows access across the process's network interfaces. Only use this when Prometheus needs network access and there is a firewall, network policy, or equivalent control layer in place. If Prometheus runs on the same machine, you can bind to loopback; if running in a container, configure the bind address and network according to the container model.

The Content-Type in the example is the classic Prometheus text exposition format. If configuring another exposition format, such as OpenMetrics, keep the response header and corresponding serializer consistent. Across different registry/client versions, verify the default format returned by the scrape method.

### Verifying the standalone endpoint

After running the application, you can check it with curl:

```bash
curl -i http://localhost:9464/metrics
```

A valid response typically has:

- HTTP status 200.
- A Content-Type header matching the exposition format.
- HELP and TYPE lines describing metrics if the registry outputs metadata.
- Samples of registered metrics.

Logical names in Micrometer can be transformed by NamingConvention upon export. For example, `checkout.completed` may be exported under a Prometheus name like `checkout_completed_total`. Use the exact actual name from the response when writing queries.

If the endpoint returns 404, check the context path. If the connection is refused, check that the server has started, the bind port, and the network. If the endpoint returns 200 but lacks the expected metric, verify that the meter is registered into the correct PrometheusMeterRegistry.

## 4. Exposing the endpoint via Spring Boot Actuator

With Spring Boot, you do not need to create an HttpServer yourself for the metrics endpoint. When the application has Actuator and the Prometheus registry on the classpath, auto-configuration creates PrometheusMeterRegistry and the corresponding scrape endpoint.

### Adding dependencies

With Gradle:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Use Spring Boot dependency management to select compatible versions. You do not need to create PrometheusMeterRegistry manually if the application uses the auto-configured registry.

### Enabling endpoint exposure

In `application.properties`:

```properties
management.endpoints.web.exposure.include=health,prometheus
```

By default, Actuator uses the `/actuator` base path, so the scrape endpoint is:

```text
/actuator/prometheus
```

If the application runs on port 8080, the full URL is typically:

```text
http://localhost:8080/actuator/prometheus
```

Actuator only exposes the endpoint over HTTP when the endpoint is exposed via configuration. Having the Prometheus registry dependency without exposing the endpoint means Prometheus may not be able to reach the scrape route.

You do not need to expose all Actuator endpoints just to get metrics. Only include the endpoints actually needed in the exposure list.

### Separating the management port

You can use a dedicated port for management endpoints:

```properties
server.port=8080
management.server.port=8081
management.endpoints.web.exposure.include=health,prometheus
```

Then, the business application continues receiving traffic on port 8080, while Actuator serves management endpoints on port 8081. Prometheus must scrape port 8081:

```text
http://localhost:8081/actuator/prometheus
```

A separate port makes applying network policies and firewalls clearer. It does not automatically secure the endpoint; access controls must be configured at the network layer or application security layer.

### Registering custom meters

Spring components can inject MeterRegistry to register meters:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {

    private final Counter completed;

    public CheckoutMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("checkout.completed")
                .description("Number of completed checkouts")
                .tag("channel", "web")
                .register(registry);
    }

    public void checkoutCompleted() {
        completed.increment();
    }
}
```

The meter is registered into the registry managed by Spring Boot, so the `/actuator/prometheus` endpoint can export that metric. Avoid creating a SimpleMeterRegistry inside a business component if the goal is to export metrics through Actuator; an isolated registry is not automatically connected to the application's Prometheus registry.

## 5. Configuring the Prometheus scrape target

Once the endpoint is running, Prometheus needs to know the target address and path. Example for a standalone Java application:

```yaml
scrape_configs:
  - job_name: "checkout-standalone"
    scrape_interval: 15s
    metrics_path: "/metrics"
    static_configs:
      - targets:
          - "localhost:9464"
```

Example for Spring Boot Actuator on the default application port:

```yaml
scrape_configs:
  - job_name: "checkout-api"
    scrape_interval: 15s
    metrics_path: "/actuator/prometheus"
    static_configs:
      - targets:
          - "localhost:8080"
```

If the management port is 8081, change the target to `localhost:8081`. If running in Docker or Kubernetes, the target must be a hostname and port reachable by Prometheus within the corresponding network; `localhost` inside a Prometheus container points only to the Prometheus container itself.

Key fields:

| Field | Role |
| --- | --- |
| `job_name` | Job name used to group targets |
| `scrape_interval` | Interval at which Prometheus collects metrics |
| `metrics_path` | HTTP endpoint path |
| `targets` | Application host and port |

Choose a scrape interval suited to the rate of metric change and operational requirements. Scraping too frequently increases load and sample volume; scraping too infrequently can miss short-lived Gauge fluctuations. With Counters, Prometheus can compute the rate of increase between scrapes using functions such as `rate()`.

## 6. Verifying the endpoint and scrape data

You can verify across three layers.

### HTTP layer

Call the endpoint directly:

```bash
curl -i http://localhost:8080/actuator/prometheus
```

Verify:

- Status code is 200.
- URL and port are correct.
- Content-Type is appropriate.
- Response body is non-empty when meters exist.
- Not redirected to a login page or error page.

For endpoints protected by authentication, use appropriate credentials or client certificates to test. Do not write tokens or passwords into public configuration files.

### Prometheus exposition layer

Look for the custom metric in the body. For example, if the application has called Counter increment:

```text
# HELP checkout_completed_total Number of completed checkouts
# TYPE checkout_completed_total counter
checkout_completed_total{channel="web",...} 1.0
```

This is an illustrative format; exact names, metadata, labels, and suffixes depend on the registry/client version and NamingConvention. Do not hard-code exported names without checking the actual response.

Also inspect some JVM or HTTP metrics provided by binders and Spring Boot if they are enabled in the application.

### Prometheus server layer

In the Prometheus UI, check the Targets page to confirm the target has status UP. If the target is DOWN, inspect the error message to distinguish DNS errors, connection refused, timeout, HTTP status, or exposition parse errors.

Once the target is UP, run a PromQL query using the actual metric name. For example:

```promql
checkout_completed_total
```

The rate of increase of a Counter can be observed using:

```promql
rate(checkout_completed_total[5m])
```

If the metric has tags, Prometheus represents tags as labels. You can group by controlled labels, for example:

```promql
sum by (channel) (
  rate(checkout_completed_total[5m])
)
```

## 7. Securing the metrics endpoint

The metrics endpoint can expose system structure, dependency names, environment details, JVM state, and application-generated labels. Therefore, treat it as an administrative endpoint.

Deployment principles:

- Only expose the Prometheus endpoint that is needed; do not use wildcard exposure in production without reason.
- Restrict network access to authorized Prometheus servers or collectors.
- If the endpoint traverses untrusted networks, use authentication, TLS, or mTLS according to the deployment architecture.
- Do not put tokens, emails, user IDs, session IDs, request IDs, or personal data in tags.
- Do not put exception details, raw URLs, or payloads in metric names, labels, or descriptions.
- Check Spring Security rules so the endpoint is neither accidentally blocked nor left publicly open.
- Avoid logging the entire scrape content to application logs on every request.

Exposing via a separate management port helps segregate traffic but does not replace authentication or network policies. Likewise, an obscure path is not a reliable security mechanism.

## 8. Standalone Java vs. Spring Boot Actuator: which to choose?

| Criterion | Standalone Java | Spring Boot Actuator |
| --- | --- | --- |
| Registry creation | Create PrometheusMeterRegistry manually | Auto-configured when the registry dependency is present |
| HTTP endpoint | Implemented manually with a server/framework | Prometheus endpoint provided by Actuator |
| Path | Chosen by the application, e.g. `/metrics` | Default `/actuator/prometheus` |
| Port | Managed by the application's HTTP server | Can use server port or separate management port |
| Exposure | Determined by routes and HTTP server | Configured via Actuator exposure |
| Security | Managed by existing HTTP server/framework | Integrates with Spring Security and network policies |
| Suitable for | Small Java apps, non-Spring Boot services, or needing custom HTTP control | Spring Boot apps wanting standard management mechanisms |

If the application already uses Spring Boot Actuator, leverage the endpoint managed by Actuator. For Java applications not using Spring Boot, creating a PrometheusMeterRegistry and wiring it to the existing HTTP server is usually the direct approach.

## 9. Common errors

| Error | Cause | How to fix |
| --- | --- | --- |
| Endpoint returns 404 | Wrong path or Actuator has not exposed the endpoint | Check context path and `management.endpoints.web.exposure.include` |
| Endpoint returns 401/403 | Security rule blocks Prometheus | Allow the proper scrape identity or network per policy |
| Prometheus target DOWN | Wrong host, port, path, or application not listening | Test curl from an environment Prometheus can reach |
| Target UP but missing custom metric | Meter registered in a different registry or not yet created | Inject the right MeterRegistry and check instrumentation |
| Response parse error | Incompatible Content-Type or exposition format | Use the corresponding serializer/format and header |
| Running in container but target uses localhost | localhost points to the Prometheus container | Use service DNS or the application's network address |
| Exposing all Actuator endpoints | Exposure configuration too broad | Expose only necessary endpoints |
| Metric appears with a different name | NamingConvention transforms names and units | Use the actual name from the scrape response |
| Using SimpleMeterRegistry to serve endpoint | SimpleMeterRegistry is not a Prometheus exporter | Use PrometheusMeterRegistry |
| Creating a new registry per component | Each registry has its own meters and lifecycle | Use and inject the application-managed registry |

## 10. Implementation checklist

Before bringing a Prometheus endpoint into a real environment, confirm:

1. Have the right Prometheus registry dependency and a compatible version been added?
2. Are custom meters registered into the right PrometheusMeterRegistry?
3. Does the endpoint return HTTP 200 and a valid exposition format?
4. Do the path and port in the Prometheus scrape config match the endpoint?
5. Can Prometheus reach the target over the actual network?
6. Is the target status UP and do queries return the expected metrics?
7. Does Actuator expose only the required endpoints?
8. Is the endpoint protected by an appropriate network policy or security?
9. Do tags and descriptions avoid sensitive data and unbounded cardinality?
10. Is the endpoint re-verified after upgrading Spring Boot, Micrometer, or the Prometheus client?

## Conclusion

Exposing an endpoint is the link between Micrometer instrumentation and the Prometheus server. In standalone Java, the application creates PrometheusMeterRegistry, calls scrape to get exposition text, and serves the content through an HTTP server. In Spring Boot, you only need to add the Prometheus registry and Actuator and configure exposure to use the default `/actuator/prometheus` endpoint.

Once the endpoint is running, configure Prometheus to scrape the right host, port, and path; verify the HTTP response, exposition body, and target status. Protecting the endpoint and label data enables the monitoring system to collect necessary metrics without leaking internal information or creating an unintended attack surface.
