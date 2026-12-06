# Adding micrometer-registry-prometheus and exposing /actuator/prometheus

Spring Boot Actuator combined with Micrometer lets an application expose metrics in a format Prometheus can collect. Integration requires completing both sides: the application needs the properly formatted registry and endpoint, and Prometheus needs configuration to reach that endpoint.

In the **Prometheus Integration** chapter, this lesson builds the basic integration flow for a Spring Boot Actuator module: adding dependencies, exposing the endpoint, verifying data, configuring scraping, and diagnosing why metrics might not appear yet. Examples use a web application on Spring Boot 3.5 as a reference point; for other versions, check the matching project documentation.

## 1. Understanding the data flow before configuring

Components have distinct responsibilities:

| Component | Responsibility |
|---|---|
| Instrumentation | Records counts, durations, JVM states, or business values |
| Micrometer `MeterRegistry` | Manages meters inside the application |
| `micrometer-registry-prometheus` | Translates meter data into Prometheus export representation |
| Actuator `prometheus` endpoint | Serves registry data over HTTP |
| Prometheus server | Actively fetches data, stores time series, and executes queries |

```mermaid
sequenceDiagram
    participant User as User
    participant App as Spring Boot Application
    participant Registry as Micrometer Registry
    participant Prom as Prometheus
    User->>App: Call business API
    App->>Registry: Record counters/timers and meters
    Prom->>App: GET /actuator/prometheus
    App->>Registry: Read scrape data
    Registry-->>App: Metrics in Prometheus format
    App-->>Prom: HTTP response
    Prom->>Prom: Store samples with scrape timestamp
```

This is a **pull** model: Prometheus sends requests to the application. In a basic integration, the application does not need to know Prometheus's address to push data to it. Adding the dependency also does not automatically install or start a Prometheus server. See [Micrometer Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html).

Do not use Pushgateway merely to replace scrape configuration for a long-running web service. Short-lived jobs with special lifecycles require their own collection design.

## 2. Example prerequisites

The examples assume:

- The project is a working Spring MVC or Spring WebFlux web application.
- Spring Boot versions are managed uniformly via parent/BOM or the corresponding plugin.
- The application HTTP port is 8080.
- No servlet context path or custom Actuator base path is set.
- For local hands-on testing, the application is reachable from the machine running Prometheus.

If the project has no web stack, Actuator and the registry do not automatically turn it into an HTTP server. If the project already has Spring Web, there is no need to add web dependencies again just for the metrics endpoint.

Verification follows three independent milestones:

1. The application returns data at the endpoint.
2. Prometheus scrapes successfully.
3. Queries find the target metric.

Checking all three milestones avoids confusing "the endpoint opens on my local machine" with "the monitoring system is actually collecting data."

## 3. Adding dependencies properly

### 3.1. Maven

In a project already using Spring Boot dependency management:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

If Actuator is already present, only add the missing registry. Do not declare versions manually for these two dependencies when Boot's BOM manages them.

### 3.2. Gradle

In a Gradle project using Boot's dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-registry-prometheus'
}
```

Do not arbitrarily mix Spring Boot, Micrometer core, and registries from incompatible generations. Compatibility errors may surface at startup or scrape time even though business code compiles.

Spring Boot auto-configures the matching registry when it detects the implementation on the runtime classpath. Normally you do not need to manually instantiate `PrometheusMeterRegistry` or write a controller calling `scrape()`. See [Spring Boot metrics auto-configuration](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html).

### 3.3. Distinguishing the current registry from simpleclient

Modern Micrometer releases include two related artifacts:

| Artifact | Integration direction |
|---|---|
| `micrometer-registry-prometheus` | Current Prometheus Java Client line |
| `micrometer-registry-prometheus-simpleclient` | Legacy client integration for compatibility needs |

This lesson uses the first artifact. Do not add both just because they share the word Prometheus. When upgrading from an older setup, check the dependency tree, package imports, and export format before switching artifacts.

## 4. Exposing the endpoint over HTTP

Minimal configuration in `application.yml`:

```yaml
spring:
  application:
    name: orders-service

server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    tags:
      application: orders-service
      environment: local
```

Key distinctions:

- `health,prometheus` is a list of **endpoint IDs**, not URL paths.
- Actuator's default base path is `/actuator`, so the example URL is `http://localhost:8080/actuator/prometheus`.
- The two common tags `application` and `environment` attach to meters to help identify data.
- Enabling exposure does not grant permission to bypass authentication or firewalls.

By default, the Prometheus endpoint must be included in the exposure list before it can be accessed over HTTP. The registry and endpoint must also satisfy auto-configuration conditions. See [Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

Do not open every endpoint using `include: "*"` just to get metrics. Endpoints like `env`, `configprops`, `loggers`, or `heapdump` have their own purposes and access policies.

### When base configuration disables registries

If the project has configuration disabling default registries, check effective configuration and explicitly enable Prometheus:

```yaml
management:
  prometheus:
    metrics:
      export:
        enabled: true
```

This property enables auto-configuration of the registry; it does not replace `management.endpoints.web.exposure.include`. Conversely, exposure cannot produce Prometheus data if the registry is disabled or the dependency is missing at runtime.

In versions supporting `management.endpoint.<id>.access`, an endpoint can also be excluded by individual or global access policy. Check that layer as well when troubleshooting, not just exposure.

## 5. Checking the application before configuring Prometheus

Restart the application after changing dependencies and configuration. Using PowerShell:

```powershell
$response = Invoke-WebRequest -Uri 'http://localhost:8080/actuator/prometheus'
$response.StatusCode
$response.Headers['Content-Type']
$response.Content
```

Expected result:

- A successful HTTP status code.
- A `Content-Type` matching the negotiated metrics format.
- A body containing metric names and numeric values, not business JSON or a login page.

An excerpt of the output may look like:

```text
# HELP jvm_memory_used_bytes The amount of used memory
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{application="orders-service",environment="local",area="heap",id="G1 Eden Space"} 3.145728E7
```

This is illustrative data; memory pool names, labels, values, and meter sets depend on the JVM, registry, and application configuration.

In the text format:

- `HELP` describes the metric.
- `TYPE` describes the metric type.
- Content inside braces represents labels.
- The trailing number is the observed value of that series.

The registry may serve Prometheus text or OpenMetrics via content negotiation. Do not write a parser assuming the body always matches one sample snapshot verbatim. See [Prometheus Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/).

### The metrics endpoint vs. the prometheus endpoint

| Endpoint | Purpose |
|---|---|
| `/actuator/metrics` | Diagnosing meter names, measurements, and tags inside the application |
| `/actuator/prometheus` | Exporting scrape data for Prometheus |

The Prometheus server does not scrape JSON from `/actuator/metrics` in place of the Prometheus endpoint. Nor do you need to expose the `metrics` endpoint for the `prometheus` endpoint to work.

If you want diagnostics via the metrics endpoint in a protected environment, add the `metrics` ID to exposure specifically for that purpose.

## 6. Adding a small business metric for verification

JVM metrics are usually available as soon as the application starts. A business counter helps verify data produced by your application's own request flow.

Place the controller under a component-scanned package:

```java
package com.example.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PingController {

    private final Counter pingRequests;

    public PingController(MeterRegistry registry) {
        this.pingRequests = Counter.builder("demo.ping.requests")
                .description("Number of successful demo ping requests")
                .tag("result", "success")
                .register(registry);
    }

    @GetMapping("/api/ping")
    public Map<String, String> ping() {
        pingRequests.increment();
        return Map.of("message", "pong");
    }
}
```

Injecting the Spring-managed `MeterRegistry` ensures the meter goes into the auto-configured registry. If you instantiate a separate registry with `new` and record only into it, the data will not appear on the endpoint under inspection.

Call the API a few times:

```powershell
1..10 | ForEach-Object {
    Invoke-RestMethod -Uri 'http://localhost:8080/api/ping'
}
```

Search for the metric in the body:

```powershell
$response = Invoke-WebRequest -Uri 'http://localhost:8080/actuator/prometheus'
$response.Content -split "\r?\n" |
    Select-String 'demo_ping_requests_total'
```

Example:

```text
demo_ping_requests_total{application="orders-service",environment="local",result="success"} 10.0
```

If called previously or under concurrent traffic, the value may exceed 10. Counters belong to the current process and reset after a restart.

The code name `demo.ping.requests` converts per backend conventions, in this example to `demo_ping_requests_total`. Use the original name when writing Micrometer config; use the actually exported name when querying Prometheus.

Never put request IDs, user IDs, or message text in tags. Every label value combination can create a new time series.

## 7. Configuring Prometheus to scrape the endpoint

Assuming Prometheus and the application run directly on the same machine, create `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: orders-service
    metrics_path: /actuator/prometheus
    scheme: http
    static_configs:
      - targets:
          - localhost:8080
```

Explanation:

| Field | Meaning |
|---|---|
| `scrape_interval` | Collection cycle interval |
| `scrape_timeout` | Maximum duration for one scrape, must not exceed interval |
| `job_name` | Group of targets sharing a monitoring purpose |
| `metrics_path` | Endpoint path |
| `scheme` | HTTP or HTTPS |
| `targets` | List of host:port entries reachable by Prometheus |

Do not put the full URL `http://localhost:8080/actuator/prometheus` into `targets`. Scheme and path are configured in their own fields. See [Prometheus scrape configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).

If Prometheus tooling is available locally, validate syntax before running:

```powershell
.\promtool.exe check config .\prometheus.yml
```

Start Prometheus with the chosen config file, for example on Windows:

```powershell
.\prometheus.exe --config.file=.\prometheus.yml
```

In a running system, apply changes via that system's reload or deployment mechanism. Editing a file on disk alone does not prove the running process has loaded the new config.

## 8. Choosing the address based on where Prometheus runs

`localhost` is resolved from the process sending the request. This is a common source of error when moving local examples into containers.

| Prometheus location | Application location | Target to consider |
|---|---|---|
| Running directly on machine A | Also running directly on A | `localhost:8080` |
| Container on shared Docker network | Service container named `app` | `app:8080` |
| Machine B | Machine A | DNS/IP of A reachable from B |
| Kubernetes | Application pod | Service discovery or cluster-managed scrape mechanism |

Prometheus inside a container will call that same container if the target is `localhost:8080`. It does not automatically interpret that as the application port on the host machine.

If the application runs on the host while Prometheus runs in a container, pick a host address appropriate for your Docker platform and network setup; do not assume a special hostname exists across every OS.

Within the same Docker network, configuration might look like:

```yaml
scrape_configs:
  - job_name: orders-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - app:8080
```

Opening the URL from a dev workstation does not prove the Prometheus container can open it. Check DNS, routing, port, and access permissions from the exact environment running Prometheus.

### Scraping each instance individually

Prometheus should identify each application instance. A target pointing to a load balancer can alternate metrics from different replicas, causing counter series to show confusing jumps or resets.

Example with two static instances:

```yaml
scrape_configs:
  - job_name: orders-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-1.internal:8080
          - orders-2.internal:8080
```

In dynamic environments, use service discovery to manage targets rather than manually maintaining a constantly changing pod list.

## 9. Verifying Prometheus receives data

After Prometheus starts and completes at least one scrape cycle, inspect the Targets status page in the Prometheus UI:

- Job name is correct.
- Endpoint has the right scheme, host, port, and path.
- Target state is healthy/up.
- No authentication, timeout, or format parsing errors appear.

Then query:

```promql
up{job="orders-service"}
```

`up = 1` means the corresponding scrape succeeded. It does not guarantee payment business logic, the database, or all dependencies are healthy. `up = 0` can be caused by a stopped app, network error, invalid credentials, or invalid scrape output.

Prometheus automatically attaches labels like `job` and `instance` to scraped data. Consequently, those labels appear in Prometheus queries even though they are absent from the raw response returned directly by the application. See [Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/).

Query the newly created counter:

```promql
demo_ping_requests_total{job="orders-service"}
```

Observe the rate of increase:

```promql
rate(demo_ping_requests_total{job="orders-service"}[5m])
```

If you generated ten requests and stopped, the counter holds the total inside the process while the rate drops to 0 once the window contains no new requests. To see the total rate across replicas:

```promql
sum(rate(demo_ping_requests_total{job="orders-service"}[5m]))
```

Enough scrape samples are needed to compute a rate. Querying right after startup may not yield meaningful results yet. Using a windowed rate also handles counter resets when processes restart.

## 10. Changing the management port or base path

You can separate the management port from the business port:

```yaml
server:
  port: 8080

management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

Now the business API listens on 8080 while the metrics endpoint is at:

```text
http://host:8081/actuator/prometheus
```

The Prometheus target must be updated to port 8081. Separating ports enables applying separate firewalls or network policies, though it does not create authentication on its own.

Changing the base path:

```yaml
management:
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,prometheus
```

With no other context path, the endpoint becomes `/manage/prometheus`; update `metrics_path` accordingly. With a servlet/reactive context path or a dedicated management server, how path segments combine depends on that configuration. See [Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

The YAML snippets in this lesson are configuration options to merge under a single `management` tree, not duplicate `management` keys pasted back-to-back in the same file.

## 11. Protecting the endpoint while keeping scraping working

Metrics can reveal service names, API routes, business tags, and operational details. Choose a clear access model:

- Internal monitoring network with firewall or network policy.
- HTTPS and machine credentials or an organizational auth mechanism.
- Dedicated management port with separate ingress rules.

If Spring Security is present and the application does not declare its own security chain, Boot protects Actuator endpoints other than health. When an application defines its own `SecurityFilterChain`, it must manage rules for both Actuator and the rest of the application; do not assume defaults still cover what you omitted. See [Actuator Security](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.security).

Example Prometheus config when the system provides an HTTPS endpoint using Basic authentication:

```yaml
scrape_configs:
  - job_name: orders-service
    scheme: https
    metrics_path: /actuator/prometheus
    basic_auth:
      username: prometheus-reader
      password_file: /run/secrets/orders_metrics_password
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.crt
    static_configs:
      - targets:
          - orders.internal.example:8443
```

This replaces the local HTTP example. Referenced files must exist in Prometheus's environment with proper read permissions, and the certificate must match the hostname. The account needs metrics read permissions on the application side. Never commit real passwords to docs or source control.

An HTML login response with status 200 is still not valid metrics data. Prometheus needs a machine-friendly authentication mechanism, not browser login sessions.

GET requests to the Prometheus endpoint normally do not require disabling CSRF globally. When encountering 401 or 403, first check credentials and granted permissions.

## 12. Diagnosing by symptom

| Symptom | Possible cause | Next check |
|---|---|---|
| 404 at endpoint | Missing dependency, unexposed endpoint, wrong path/port, access disabled | Check classpath and effective config |
| 401 | Prometheus did not send valid credentials | Verify account and client configuration |
| 403 | Insufficient privileges or blocking policy | Check security rules, proxy, and network policy |
| Connection refused | Wrong port, no listener, or app not running | Check active listeners and actual target |
| Timeout | Network unreachable or slow endpoint response | Test from Prometheus's environment |
| Works in browser, fails in Prometheus | Different network namespace, DNS, or auth session | Compare paths for both clients |
| Target up, yet business counter missing | No calls yet, recorded into wrong registry, filtered | Search for metric directly at the endpoint |
| Target format error | Proxy returning HTML/JSON or invalid Content-Type/body | Inspect raw response from target |
| Empty query despite metric at endpoint | Wrong label filter, scrape hasn't run, or config not loaded | Strip filters, check target and sample timestamps |
| Metrics from only one replica | Scraping a load balancer or missing discovery targets | Check instance list |
| Sharp series count increase | High-cardinality labels or overly wide histograms | Review tags and meter configurations |

Do not fix issues by opening every endpoint or stripping away security layers. Isolate failures in order: dependency → registry → endpoint → network path → scrape → query.

If you need to inspect auto-configuration conditions, use diagnostic mechanisms permitted by the project. Do not expose sensitive configuration endpoints publicly just to track down a metrics issue.

## 13. Completion criteria and hands-on exercise

A basic integration is complete when:

1. Runtime includes Actuator and the right Prometheus registry.
2. The endpoint returns scrape data at the defined URL.
3. At least one JVM or system metric is present.
4. A business counter appears and increments when calling the API.
5. Prometheus identifies each target properly and scrapes successfully.
6. Queries filtering by job/instance locate the business metric.
7. Network and access policies fit the deployment environment.

Practice with the sample application:

- Add dependencies, expose `health` and `prometheus`.
- Call `/api/ping` ten times, then inspect the counter directly.
- Configure a Prometheus job and query both `up` and the counter.
- Intentionally misconfigure `metrics_path` to observe the target error, then restore it.
- Move the management port to 8081 and update the target.
- If running two instances, verify Prometheus assigns two distinct `instance` values before aggregating.

Be ready to explain these questions:

- Why can the URL still return 404 even when the dependency is present?
- Why does opening `/actuator/metrics` not replace the Prometheus endpoint?
- Why does the application not need to know Prometheus's address in a pull model?
- Why can `localhost` inside a container point to the wrong place?
- Why does `up = 1` not prove the application meets business SLOs?
- Why should you not instantiate your own registry when Boot already manages one?

From this integration flow, you can build dashboards, alerts, and latency distributions. Those steps rest on data flowing cleanly from in-app meters to individual time series in Prometheus, with clear instance identity and access controls.
