# Exposing the /actuator/prometheus Endpoint and Controlling Access

## 1. Goal: Let Prometheus Read Metrics Without Expanding the Attack Surface

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, a Java/Spring Boot application needs not only to write logs, but also to expose measurements for tracking traffic, latency, errors, JVM, and process resources. **Spring Boot Actuator** pairs with the **Micrometer Prometheus registry** to provide a *pull*-model scrape endpoint, typically at:

```text
GET http://<host>:<port>/actuator/prometheus
```

The endpoint returns data in Prometheus/OpenMetrics format according to the registry and content negotiation protocol. Prometheus issues HTTP GET requests per `scrape_interval` and writes samples into TSDB; from there, PromQL, recording/alerting rules, and Grafana read the metrics.

**Exposing an endpoint does not mean allowing everyone on the Internet to access it.** A metrics path can leak service names, runtime versions, JVM memory pools, HTTP route labels, connection states, and infrastructure details. A sound implementation balances two goals:

- **Observability availability:** Prometheus or a collector can reliably scrape the endpoint with appropriate labels and frequency.
- **Security:** callers outside the administrative boundary cannot read Actuator arbitrarily; sensitive endpoints like `env`, `beans`, `heapdump`, or `loggers` are not exposed by overly broad configuration.

```mermaid
flowchart LR
    U["Business request"] --> A["Spring Boot app :8080"]
    A --> M["Micrometer MeterRegistry<br/>JVM / HTTP / custom"]
    M --> E["Actuator /actuator/prometheus<br/>management port"]
    P["Prometheus"] -->|"GET + auth/TLS"| E
    E -->|"scrape response"| P
    P --> T[("Local TSDB")]
    T --> Q["PromQL / rules / Grafana"]
    FW["Private network / firewall / auth"] -. "Access control" .-> E
```

The data path in the diagram shows **Prometheus actively scraping**; the application does not push data into the Prometheus server via `/actuator/prometheus` by default.

After this lesson, readers will be able to install the dependencies, configure exposure, control networking and Spring Security, set up a scrape job, inspect HTTP 200/401/403/404 codes, monitor `up`, and control the cardinality of exposed metrics.

## 2. Three Separate Layers: Endpoint Presence, Exposure, and Access Control

Installing Actuator alone does not mean `/actuator/prometheus` returns HTTP 200.

| Layer | Question | Configuration/Condition |
| --- | --- | --- |
| **Endpoint creation** | Is the app capable of exporting Prometheus metrics? | `spring-boot-starter-actuator` and `micrometer-registry-prometheus` present, auto-configuration active |
| **Actuator-level access** | Is the endpoint administratively permitted? | `management.endpoint.prometheus.access` or endpoint access policy on supported Boot versions |
| **HTTP exposure** | Is the endpoint mapped to the web? | `management.endpoints.web.exposure.include` contains `prometheus` and is not excluded |
| **HTTP security** | Is the caller allowed to read the URL? | Spring Security, reverse proxy, API gateway, HTTP Basic, or an appropriate authentication mechanism |
| **Network reachability** | Can Prometheus connect to the host/port? | Firewalls, ACLs, Kubernetes NetworkPolicy, DNS, TLS, routing, and port |

**Failing just one layer causes scraping to fail.** For instance, an endpoint present in the application context but unexposed has no HTTP URL; conversely, proper exposure blocked by Spring Security returns 401/403.

Spring Boot 3.5 and 4.x feature dedicated **endpoint access** settings with levels such as `none`, `read-only`, and `unrestricted`. Older Boot 3.x releases may differ on this property; check the documentation for your **exact version** before copying access settings. HTTP exposure and authentication are always **two separate concerns**.

## 3. Dependencies: Actuator and Micrometer Prometheus Registry

Assume a **Spring MVC** Spring Boot project with an application already running on port 8080 and using Spring Boot BOM/parent or plugin dependency management.

### Maven (`pom.xml` snippet)

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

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

### Gradle (Groovy DSL, `dependencies` block)

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Do not pin Micrometer version numbers independently of the BOM without testing justification. `spring-boot-starter-actuator` provides the endpoint infrastructure and auto-configuration; `micrometer-registry-prometheus` translates meters into Prometheus scrape format. Installing only Actuator while forgetting the registry is a common reason the `prometheus` endpoint fails to appear.

**Spring Boot 4.x:** some starter/autoconfigure APIs and packages may differ from 3.x Java code examples. Inspect the dependency tree and docs for the branch in use; do not copy internal imports from a different major version.

### Which Metrics Are Created Automatically?

Depending on auto-configuration, libraries, and workload, Actuator/Micrometer may export:

- JVM memory/GC/threads, e.g., `jvm_memory_used_bytes`.
- CPU and process metrics, e.g., `process_cpu_usage`.
- HTTP server request counts/durations, typically backed by the `http.server.requests` meter.
- Additional meters if datasource, cache, executor, HTTP client, or optional instrumentation is present.

**Java names and Prometheus names can differ** due to dot-to-underscore normalization, unit additions, or suffixes. For example, `http.server.requests` commonly produces series starting with `http_server_requests_seconds_...`; verify at `/actuator/prometheus` rather than assuming exact names/labels across every version.

## 4. Minimal `application.yml` Configuration

To keep the surface minimal, open only the `health` and `prometheus` HTTP endpoints:

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  endpoint:
    health:
      show-details: never
```

Without a separate management port configured, both business requests and Actuator share port 8080; the endpoint is typically `http://localhost:8080/actuator/prometheus`.

**Why not use `include: "*"`?** By default, only certain endpoints such as `health` are exposed over HTTP. Using `"*"` can expose highly sensitive endpoints if proper protection is missing. Even with Actuator access controls, apply **HTTP surface minimization** right in the configuration.

### "Opt-in" Endpoint Access Configuration on Supported Boot Versions

On Spring Boot lines supporting `management.endpoints.access.default`:

```yaml
management:
  endpoints:
    access:
      default: none
    web:
      exposure:
        include: "health,prometheus"
  endpoint:
    health:
      access: read-only
      show-details: never
    prometheus:
      access: read-only
```

This setup has two layers: permitting Actuator-level access only for the two read endpoints while also exposing only those two over HTTP. If an endpoint is set to `access: none`, it may be omitted from the application context and **cannot be "re-opened" via web exposure alone**.

Choose **one of the two configuration templates** based on version and policy: the minimal template applies more broadly; the default-`none` template is for supported versions. Do not paste both `management` blocks into the same YAML file expecting them to merge automatically.

### Does Changing the Base Path Change the URL?

```yaml
management:
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: "health,prometheus"
```

With this setting, the URL is typically `/manage/prometheus`, **no longer `/actuator/prometheus`**. If a servlet context path or management server base path is also set, check how Spring Boot combines them for your version. A 404 URL does not always mean the endpoint is missing: the path may have been **remapped**.

## 5. Running and Verifying the Endpoint Before Adding Spring Security

Assume the demo application has started with the dependencies and minimal `application.yml`. On a host with access to the app:

```bash
curl -i http://127.0.0.1:8080/actuator/health
curl -i http://127.0.0.1:8080/actuator/prometheus
```

Observe:

1. `/actuator/health` typically returns JSON with status `UP` when healthy.
2. `/actuator/prometheus` returns a **metrics text payload** with `# HELP`, `# TYPE`, and samples such as `jvm_*`, `process_*`, etc., depending on registry, version, and registered meters.
3. The `Content-Type` header must reflect an appropriate exposition format; do not write a custom controller returning an arbitrary string at a Prometheus-like path.

Getting HTTP 200 on a developer machine **does not prove Prometheus on another network can reach it**. Verify from the actual environment where Prometheus runs.

### An Illustrative Exposition Snippet

```text
# HELP demo_orders_created_total Total number of created orders
# TYPE demo_orders_created_total counter
demo_orders_created_total{result="success"} 12.0

# HELP jvm_memory_used_bytes The amount of used memory
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{area="heap",id="G1 Eden Space"} 10485760.0
```

Help strings, decimal formatting, and label sets vary across Micrometer registries/clients/versions. This example only shows structure and does not replace reading the live `/actuator/prometheus` output.

### What If Spring Security Is Already Present?

When Spring Security is on the classpath, **default HTTP behavior changes**. When there is **no** custom `SecurityFilterChain`, Spring Boot typically secures Actuator endpoints other than health. Once the application declares **any** `SecurityFilterChain`, Spring Boot usually **defers Actuator security control to the developer's configuration**.

Therefore, never write runbooks claiming "installing Actuator makes metrics public" or "having Spring Security automatically locks metrics down." Always inspect the actual security configuration.

## 6. Separating the Management Port from the Application Port

In multi-API systems or Kubernetes, using a **separate management port** helps restrict Actuator access paths and separate routing, firewalls, and network policies.

Example:

```yaml
server:
  port: 8080

management:
  server:
    port: 9091
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
```

With this setup:

| Endpoint | Assumed Address |
| --- | --- |
| Business API | `http://orders-api:8080/orders` |
| Actuator health | `http://orders-api:9091/actuator/health` |
| Prometheus scrape | `http://orders-api:9091/actuator/prometheus` |

These are **two separate HTTP listeners**. You must configure Docker port publishing/service ports, reverse proxies, firewalls, or Kubernetes Services/NetworkPolicies accordingly; merely adding `management.server.port` does not allow Prometheus in another cluster to connect automatically.

### Binding the Management Address

When the management port differs from the main port, Spring Boot allows restricting the listening address via `management.server.address`:

```yaml
management:
  server:
    port: 9091
    address: 127.0.0.1
```

**On a Linux machine running Prometheus on the same host/network namespace**, loopback binding can work well. **Inside a Docker/Kubernetes container**, `127.0.0.1` is the loopback of **that container/pod itself**; Prometheus from another container/pod may **fail to scrape**. In that case, bind to an appropriate internal address and use NetworkPolicy/firewalls to restrict **source access**.

When using a separate management port, `management.endpoints.web.base-path` is relative to `management.server.base-path`; when sharing the main port, it is usually relative to `server.servlet.context-path`. **Do not guess the URL** when servlet context paths, reverse proxy prefixes, or actuator path mappings are in play.

### Port Separation Does Not Automatically Mean Security

A listener on port 9091 can still be accessed unintentionally if exposed by a Service/Ingress/firewall. Good security combines **private networking + authorization + TLS**, rather than merely "moving to an obscure port."

## 7. Securing the Endpoint with Spring Security

A sound approach is granting Prometheus **a dedicated machine/service identity with read-only metrics permission**, rather than an application admin account. `HTTP GET /actuator/prometheus` needs neither write permissions nor access to other Actuator endpoints.

The following example illustrates **Spring Boot 3.5 / Spring Security 6, Servlet (Spring MVC) application**. For Spring Boot 4.x or WebFlux, check the corresponding package/imports and `SecurityFilterChain` configuration style before applying.

### Two Filter Chains with Explicit Policies

```java
package com.example.orders;

import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration(proxyBeanMethods = false)
public class ManagementSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
        http.securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .requestMatchers(EndpointRequest.to("prometheus"))
                    .hasRole("METRICS")
                .anyRequest().denyAll())
            .httpBasic(withDefaults())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS));
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        // Safe example: business API requires a different role than the scrape account.
        // In practice, replace with your system's JWT, OAuth2, or official auth.
        http.authorizeHttpRequests(auth -> auth
                .anyRequest().hasRole("APP_USER"))
            .httpBasic(withDefaults());
        return http.build();
    }
}
```

Explanation:

- `EndpointRequest.toAnyEndpoint()` matches Actuator endpoints, so the higher-priority chain governs only the Actuator surface.
- `health` can be read unauthenticated in this example, though its content should stay minimal (e.g., `show-details: never`); protect it too if policy requires.
- `prometheus` requires role `METRICS`. `hasRole("METRICS")` maps to authority `ROLE_METRICS` in Spring Security.
- Other Actuator endpoints hit `denyAll`; they should also **not be exposed** in the first place.
- The second chain handles regular APIs, preventing the `METRICS`-roled scrape account from accessing business operations.

**Crucial point:** when defining custom filter chains, never write a chain only for Actuator while leaving the rest of the API **unprotected**. Having two chains here demonstrates the boundary; in a real app, integrate with your existing login/authorization setup without overriding live policies.

### Where Does the Scrape Account Come From?

In a lab, if Spring Security still uses Spring Boot's auto-configured default user:

```yaml
spring:
  security:
    user:
      name: ${METRICS_SCRAPE_USER}
      password: ${METRICS_SCRAPE_PASSWORD}
      roles: METRICS
```

Both environment variables must be supplied from a **secret manager/Kubernetes Secret/secure deployment mechanism**—never commit passwords to `application.yml`. The `spring.security.user.*` pattern only applies while using the auto-configured in-memory user; if you already have a `UserDetailsService`, OAuth2, LDAP, or another identity provider, provision the account and role via that system.

**Security note:** HTTP Basic sends credentials on every request. Use it only over **TLS** or inside a protected network per organizational policy; never store passwords in query strings, logs, tickets, or shell history.

### No Need to Disable CSRF App-Wide for Prometheus Scraping

Prometheus uses **HTTP GET**. CSRF protection primarily affects state-changing methods like POST/PUT/DELETE; there is no need to call global `csrf.disable()` just to make `GET /actuator/prometheus` work. If you hit HTTP 403, inspect roles, matchers, network policies, and real auth configuration rather than immediately disabling CSRF across the application.

## 8. Defense in Depth: Network Paths and Least Privilege

Spring Security enforces checks at the application layer; connections should still be restricted at the deployment layer.

| Control | Benefit | Limitation |
| --- | --- | --- |
| Expose only `prometheus` and `health` | Shrinks exposed endpoint surface | Does not block unauthenticated callers on exposed endpoints |
| Separate management port | Simplifies network/firewall separation | Not secure by itself if the port is public |
| Ingress/firewall allowlist | Allows only Prometheus/collectors | Needs maintenance as Prometheus scales or IPs change |
| NetworkPolicy (Kubernetes) | Blocks unauthorized source pods/namespaces | Depends on a CNI that enforces policies |
| HTTP Basic/mTLS/service identity | Authenticates scrape clients | Requires rotation/certificate/secret management |
| TLS | Encrypts credentials and payloads | Requires CA/SNI/cert verification; no long-term `insecure_skip_verify` |
| Monitoring/audit | Detects abnormal scraping/access | Does not replace preventive access blocks |

**There is no need to open `/actuator/prometheus` to the public Internet** merely because Prometheus is centralized. Use private networks, VPNs, peering, or managed collectors/agents. If a reverse proxy handles auth, ensure it cannot be bypassed directly via the management port.

### Avoid Exposing Other Actuator Endpoints

The following config **should not be applied verbatim in production**:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
```

A single firewall or filter-chain mistake could expose sensitive endpoints. While Spring Boot's `exposure.exclude` can block specific endpoints even when `include` lists them, an **explicit allowlist** is much easier to review.

## 9. Configuring Prometheus to Scrape with the Right Path and Auth

### Lab: App and Prometheus on the Same Trusted Network

Assume the app is reachable at internal DNS name `orders-api:8080` and requires no auth yet (strictly for an isolated lab):

```yaml
scrape_configs:
  - job_name: spring-orders-lab
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["orders-api:8080"]
        labels:
          environment: lab
```

**Target addresses are evaluated from where Prometheus runs.** If both share a Docker Compose bridge network, use the service name `orders-api`; `localhost:8080` inside the Prometheus container does not point to the app container. If Actuator moves to port 9091, update the target to `orders-api:9091`.

### Production: TLS and HTTP Basic Over a Private Endpoint

Example Prometheus scraping over HTTPS with a password file:

```yaml
scrape_configs:
  - job_name: spring-orders
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /actuator/prometheus
    scheme: https
    basic_auth:
      username: metrics_reader
      password_file: /etc/prometheus/secrets/orders_scrape_password
    static_configs:
      - targets:
          - "orders-01.metrics.internal:9091"
          - "orders-02.metrics.internal:9091"
        labels:
          service: orders
          environment: production
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
```

Requirements for this example config to work:

1. An Actuator HTTPS listener/reverse proxy exists on port 9091, with hostnames matching the certificate.
2. User `metrics_reader` holds the `METRICS` role in the app or proxy layer.
3. Both the password file and CA file exist **inside the Prometheus environment**, mounted with minimal read permissions.
4. Network rules allow Prometheus to reach both hosts; firewalls do not expose the endpoint to the Internet.
5. Replicas maintain distinct metrics; do not scrape through a load balancer returning random backends if stable series identity is needed.

**Do not mix snippets from the lab and production blocks** expecting ports/schemes to align automatically. If the app only speaks HTTP on port 8080, `scheme: https` on port 9091 will fail to scrape. This configuration is a template for deployments **with TLS and authentication enabled**.

### Validating Prometheus Config and Running Queries

```bash
promtool check config /etc/prometheus/prometheus.yml
```

After loading the config into Prometheus, inspect **Status → Targets** or query:

```promql
up{job="spring-orders"}
scrape_duration_seconds{job="spring-orders"}
scrape_samples_scraped{job="spring-orders"}
```

`up=1` indicates Prometheus **scraped successfully**. `up=0` means the scrape failed (auth, TLS, endpoint, or timeout error). If a target is **dropped from service discovery**, its `up` series may disappear; do not treat "absent" as equivalent to "0".

## 10. Java Practice: Creating Metrics with Safe Labels

The Prometheus endpoint automatically exports JVM/HTTP metrics. When tracking business signals such as orders created, use Micrometer rather than writing a custom controller returning plain text.

Example using a simple Controller with a Counter, assuming the app **does not apply** Section 7's `APP_USER` role restriction when testing directly, or that the caller is already authenticated:

```java
package com.example.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
public class OrdersController {
    private final Counter listedOrders;

    public OrdersController(MeterRegistry registry) {
        this.listedOrders = Counter.builder("demo.orders.list.requests")
            .description("Number of successful list orders requests")
            .tag("operation", "list")
            .register(registry);
    }

    @GetMapping("/orders")
    public Map<String, Object> listOrders() {
        listedOrders.increment();
        return Map.of("orders", 2);
    }
}
```

Each `GET /orders` request increments the Counter. `operation="list"` is a bounded label suitable for aggregated reporting.

**Do not write:**

```java
// Flawed metric design: creates a new label value per order.
registry.counter("demo.orders.list.requests", "order_id", orderId).increment();
```

`orderId` here is an illustrative variable: each unique ID generates a separate series, causing cardinality explosion. Put order IDs in logs/traces, not as Prometheus labels.

### An Uncalled Counter Can Still Export 0

In the constructor example, `Counter.builder(...).register(registry)` registers a Counter with fixed tags. Depending on registry/version, the series may initialize at 0 once the bean starts up. If code only constructs the Counter **for the first time inside a rare branch**, the series may **not exist** before the first event.

Do not treat an empty PromQL selector result as "measured 0." For bounded status sets that must always emit series, consider pre-initializing valid Counters at startup; for meaningless unset values like last-processed timestamps, do not initialize to 0 just to keep a chart non-empty.

### Automatic HTTP Server Labels

Micrometer can generate labels for `method`, `status`, `uri`, `outcome`, and `exception` depending on instrumentation. For `uri`, use **route templates** like `/orders/{id}`, not live URLs containing IDs or query strings. Avoid attaching headers, user IDs, or trace IDs as metric labels.

## 11. PromQL and Grafana: Confirming Metrics Are Exposed Properly

The queries below assume targets carry `job="spring-orders"`; confirm exact metric names from your running version's endpoint.

### Availability and JVM Signals

```promql
# Can the app be scraped?
up{job="spring-orders"}

# JVM heap in use per instance
sum by (instance) (
  jvm_memory_used_bytes{job="spring-orders",area="heap"}
)

# JVM heap used by memory pool
sum by (instance, id) (
  jvm_memory_used_bytes{job="spring-orders",area="heap"}
)
```

`jvm_memory_used_bytes` is a **Gauge**; do not apply `rate()` to measure "current RAM level." JVM heap also **does not equal host RAM**; to observe Linux host CPU/RAM, disk, and network, add **Node Exporter**.

### Request Rate and Error Ratio

If Micrometer exports the HTTP server Timer in classic `http_server_requests_seconds_count` form:

```promql
# Requests/s per instance
sum by (instance) (
  rate(http_server_requests_seconds_count{job="spring-orders"}[5m])
)

# HTTP 5xx error requests per second
sum by (instance) (
  rate(http_server_requests_seconds_count{
    job="spring-orders",status=~"5.."
  }[5m])
)

# 5xx error ratio, meaningful only when traffic exists
sum(rate(http_server_requests_seconds_count{
  job="spring-orders",status=~"5.."
}[5m]))
/
sum(rate(http_server_requests_seconds_count{job="spring-orders"}[5m]))
```

When total requests in the window are 0, the denominator can be 0 or absent, yielding `NaN`/no data for the ratio. Dashboards should not render "0% errors" when the system actually has no traffic or lost scraping.

### P95 Latency: Only When Histogram Buckets Exist

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{job="spring-orders"}[5m])
  )
)
```

This expression only works when the HTTP server timer **is configured to export classic histogram buckets**. Not all defaults emit `_bucket`; if only `_count`, `_sum`, or other time series exist, p95 cannot be computed with this classic formula.

For Spring Boot using Micrometer and corresponding distribution properties:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
```

This enables histograms for the `http.server.requests` meter **in versions supporting that property**. Inspect `/actuator/prometheus` after enabling it; series count will grow by bucket count × label combinations. If using native histograms, sample structure and PromQL queries differ; verify registry/client/Prometheus support beforehand.

### Recommended Grafana Dashboard Panels

| Panel | Data Source | Meaning |
| --- | --- | --- |
| Target availability | `up{job="spring-orders"}` | Scrape status per replica |
| JVM heap | `jvm_memory_used_bytes` | Heap reported by the JVM |
| HTTP throughput | `sum by(instance)(rate(http_server_requests_seconds_count[5m]))` | Requests/second once enough samples exist |
| HTTP error rate | `status=~"5.."` / total requests | Error ratio, checking denominator presence |
| HTTP p95 latency | `histogram_quantile(0.95, ...)` | Only when histograms are genuinely instrumented |
| Scrape health | `scrape_duration_seconds`, `scrape_samples_scraped` | Duration and sample count per scrape |

Do not blindly coalesce every missing value to 0 in Grafana. Missing targets and missing business metrics are incidents to monitor, not mere display glitches.

## 12. Risks When Exposing Endpoints in Kubernetes, Docker, and Behind Proxies

### Docker Compose

If the app runs as service `orders-api`, Prometheus on the **same bridge network** can scrape `orders-api:9091` when management port 9091 listens on an appropriate interface. You do not need to publish port 9091 to the host just so containers on the same network can reach it.

For manual verification from the host machine in a lab, you can publish the management port **on loopback only**:

```yaml
services:
  orders-api:
    build: .
    ports:
      - "127.0.0.1:8080:8080"
      - "127.0.0.1:9091:9091"
```

This is only an illustrative Compose snippet: the app must actually listen on 9091, Prometheus must share a reachable network, and endpoints should enforce auth if configured. In production, do not publish management ports widely to hosts/networks.

### Kubernetes

When separating the management port, declare a **named containerPort/service port**. With Prometheus Operator, use a **ServiceMonitor** or **PodMonitor** defining path `/actuator/prometheus`, port, interval, and TLS/auth. Core Prometheus does not understand these CRDs natively without the Operator or corresponding scrape-config conversion.

Inside the cluster, prefer a NetworkPolicy allowing the Prometheus namespace/pods to reach the **management port** while blocking unrelated workloads. Verify that your CNI enforces NetworkPolicies, since a valid policy manifest does not block traffic if the platform lacks enforcement.

### Reverse Proxy/Ingress

If Nginx, an API gateway, or Ingress sits in front of the API, never forward all `/actuator/**` paths to the public Internet. To expose metrics internally only, create dedicated rules for the monitoring network and require auth. If the proxy rewrites paths, update `metrics_path` so Prometheus requests the post-rewrite path.

**Scraping through a shared load balancer** mixes metrics across replicas under a single `instance`: Counters jump up and down depending on which backend answers. To monitor per-replica JVM and request metrics, scrape **each pod/instance** rather than a single VIP returning random backends.

## 13. Troubleshooting 404, 401, 403, 5xx, and `up=0`

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `404 Not Found` at `/actuator/prometheus` | Missing registry, `prometheus` not exposed, endpoint access denied, wrong base path/port | Check dependencies, properties, actual URL |
| `401 Unauthorized` | Missing or invalid credentials | Verify auth method and scrape account; never log passwords |
| `403 Forbidden` | Authenticated but insufficient role, policy block, or security matcher/CSRF on other operations | Check chains, roles, methods; GET scrapes do not require global CSRF disable |
| `Connection refused` | Management listener not open, wrong port, or invalid loopback binding | Check `management.server.port/address`, container ports, Service |
| TLS handshake/`x509` error | Wrong HTTPS scheme, CA, SNI, cert hostname | Check certificates and `tls_config`; avoid long-term verification bypass |
| Timeout | DNS/network policy, proxy, slow exporter, excessive series | Check routing, scrape duration, response size |
| HTTP 5xx | App/Actuator error or registry/collector issue | Read application logs, exceptions, and HTTP response |
| `up=0` | Prometheus scrape failed | Inspect Targets `lastError`, HTTP status, TLS/auth |
| `up=1` but expected metric missing | Meter uninitialized, label not triggered yet, metric relabel drop, wrong query name | Inspect `/actuator/prometheus`, `scrape_samples_*`, labels |
| `up` absent | Target not discovered or dropped by relabeling, or wrong selector | Service Discovery/Targets, count expected targets |

### A Three-Sided Debugging Workflow

**From the app side:** does the endpoint return valid data and HTTP status?

```bash
# If no auth in lab:
curl -i http://127.0.0.1:9091/actuator/prometheus

# If using HTTP Basic over HTTPS, curl prompts for the password:
curl -i -u metrics_reader https://orders-01.metrics.internal:9091/actuator/prometheus
```

**From the Prometheus environment:** can DNS resolve and connect to the internal port? When testing with `curl` in a temporary container/pod, place it on the equivalent network as Prometheus; success from a laptop does not prove pod networking works.

**From Prometheus:** open **Status → Targets**, read `lastError`, and run:

```promql
up{job="spring-orders"}
scrape_samples_scraped{job="spring-orders"}
scrape_samples_post_metric_relabeling{job="spring-orders"}
scrape_duration_seconds{job="spring-orders"}
```

When `up=1` yet business metrics are missing, compare samples before and after `metric_relabel_configs`. Dropping metrics post-scrape removes them from local TSDB even though the app returned a valid response.

### Notes for Spring Boot 3.x/4.x

During major version upgrades, verify simultaneously:

- Dependency names and Prometheus `MeterRegistry` auto-configuration.
- Whether `management.endpoints.*` properties remain valid for that version.
- `EndpointRequest` package and `SecurityFilterChain` APIs (Servlet vs. Reactive).
- Metric names, labels, and histogram shapes in Micrometer and Prometheus exposition.
- Final endpoint path after context path, base path, and management port settings.

Do not assume a scrape outage simply because **Prometheus series names changed** after an upgrade; inspect the raw response directly and maintain a dashboard/recording-rule migration plan.

## 14. Protecting Cardinality, Latency, and Endpoint Resources

The Actuator Prometheus endpoint builds a response that can hold hundreds to thousands of series depending on instrumentation. Labels like `uri`, `status`, `method`, `exception`, `instance`, and `application` add analytical value, but their **value sets** must stay bounded.

For example, with 40 route templates, 5 statuses, and 4 methods:

```text
Naive upper bound:
40 routes × 5 statuses × 4 methods = 800 combinations/instance

If 12 instances emit all of them:
800 × 12 = 9,600 series for ONE base metric
```

In practice many combinations never occur, so count **actually exported `(uri, status, method)` tuples**. With histograms enabled, each tuple adds its bucket/counter/sum series, raising series counts significantly compared to a single Counter.

### Do Not Put Unbounded Labels Into Micrometer Meters

Avoid:

- `user_id`, `order_id`, `session_id`, `trace_id`, `request_id`.
- Live URLs like `/orders/123456` instead of route template `/orders/{id}`.
- User headers or exception messages containing arbitrary payloads.
- Tenant IDs with tens of thousands of values without a monitoring strategy and cardinality budget.

Keep per-request details in logs/traces; metrics should rely on bounded, stable labels that answer aggregate questions.

### Guarding with MeterFilter in a Controlled Way

Micrometer allows using `MeterFilter` to cap or deny certain meters/tags by policy. Illustrative configuration limiting `uri` tag values on `http.server.requests`:

```java
package com.example.orders;

import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricsPolicy {

    @Bean
    MeterFilter httpUriLimit() {
        return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny()
        );
    }
}
```

This is a **secondary guardrail**, not a replacement for route normalization at the source. Once the cap is exceeded, new meters are denied; if deployed unknowingly, dashboards can **lose data**. Test its impact and watch library warnings for denied meters. The number `100` is a **learning example**, not a universal limit for all apps.

### Monitoring Scrape Duration and Sample Counts

```promql
scrape_duration_seconds{job="spring-orders"}
scrape_samples_scraped{job="spring-orders"}
scrape_samples_post_metric_relabeling{job="spring-orders"}
prometheus_tsdb_head_series
```

If `scrape_duration_seconds` frequently approaches `scrape_timeout` or the metrics response grows huge, review meters/labels and collectors rather than endlessly raising timeouts without addressing cardinality.

## 15. Recording/Alerting Rules for Scrape Availability

Even a properly configured endpoint can suffer scrape interruptions that leave SLO dashboards stale or empty. Monitor the collection pipeline itself.

```yaml
groups:
  - name: spring-orders-monitoring
    interval: 30s
    rules:
      - alert: SpringOrdersMetricsScrapeFailed
        expr: up{job="spring-orders"} == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Failed to scrape Actuator on {{ $labels.instance }}"

      - alert: SpringOrdersScrapeSlow
        expr: |
          scrape_duration_seconds{job="spring-orders"} > 8
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Slow Actuator scrape on {{ $labels.instance }}"

      - record: job:spring_orders_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_server_requests_seconds_count{job="spring-orders"}[5m])
          )
```

The `8`-second threshold only fits the example's `scrape_timeout: 10s` and must be tuned to your workload. This alert **does not** catch targets that vanished completely from discovery; verify expected target counts against Service Discovery or orchestration sources.

Recording rules only build aggregated series **after reading source data**; they do not fix or replace missing raw series. If application metrics vanish due to auth/network failures, rules will emit nothing—never coerce missing rates to 0.

## 16. Scenario-Based Practice

### Scenario A — HTTP 404 Right After Adding Actuator

You added `spring-boot-starter-actuator` and `management.endpoints.web.exposure.include=health,prometheus`, yet the Prometheus URL still returns 404.

**Check:** was `micrometer-registry-prometheus` added? Was the app restarted after dependency changes? Is `management.endpoints.access.default=none` set without enabling `prometheus.access`? Are you hitting the right port and base path? If the registry is absent or the endpoint is excluded from the context, adding exposure alone is insufficient.

### Scenario B — Scrape 401

Prometheus Targets reports HTTP 401, while an admin can view metrics in a browser.

**Explanation:** The browser may hold an existing session or different credentials. Prometheus scrapes as an independent client and needs an authorized account, TLS, and matching `basic_auth`/authorization config. Do not solve this by making `prometheus` `permitAll` on the public Internet.

### Scenario C — Local GET Works, Container Prometheus Times Out

Your laptop reaches `http://localhost:9091/actuator/prometheus`, but the Prometheus container cannot reach `localhost:9091`.

**Explanation:** `localhost` inside the Prometheus container refers to that container itself. Use the proper service hostname/IP and ensure the management listener does not bind solely to the app container's loopback; inspect Compose networking and firewalls.

### Scenario D — Target UP, No p95 Visible

`up=1` and `http_server_requests_seconds_count` has data, yet `http_server_requests_seconds_bucket` does not exist.

**Explanation:** The HTTP timer is not exporting histogram buckets. Enable histogram settings for your Boot version or instrument the timer with appropriate buckets/SLOs, then inspect exposition. Never fabricate p95 by averaging Max values or dividing sum by count (that is merely the mean).

### Scenario E — Enabling a Separate Management Port in Kubernetes

The app uses port 8080 and management uses port 9091, yet ServiceMonitor still scrapes 8080.

**Explanation:** Port and path must match what the Service/Pod exposes, and ServiceMonitor/PodMonitor must point to the right port name. NetworkPolicy must also permit Prometheus traffic to port 9091. Changing `management.server.port` does not automatically update Kubernetes manifests.

### Scenario F — Sudden Series Spike After Deployment

A new release started adding `order_id` or full URLs to HTTP metric tags.

**Explanation:** Every unique value adds new time series. Remove dynamic tags at the source, use route templates or bounded label sets, and test cardinality before rollout. `MeterFilter` can act as a secondary safety net alongside monitoring sample counts and TSDB series.

## 17. Production Readiness Checklist for `/actuator/prometheus`

1. Verified both `spring-boot-starter-actuator` **and** `micrometer-registry-prometheus` matching the Spring Boot BOM?
2. Enabled **explicit HTTP exposure for `prometheus`** without misusing `include: "*"`?
3. If your version supports endpoint access, set `prometheus: read-only` and ensured it isn't overridden by global access?
4. Confirmed the final URL accounting for `server.servlet.context-path`, `management.server.port`, `base-path`, and reverse proxies?
5. Configured a separate management port when traffic separation and firewall control are needed?
6. Ensured the management port is **reachable from Prometheus** yet not unintentionally exposed publicly?
7. Configured **metrics-read-only** authentication/authorization, a dedicated account/identity, TLS, and secret rotation?
8. If using Spring Security, reviewed **all filter chains** covering both Actuator and APIs?
9. Tested connectivity from the **actual Prometheus environment**, not only from a laptop?
10. Aligned `scrape_configs.metrics_path`, scheme, port, TLS, and auth with the real listener config?
11. Verified `up=1`, `scrape_samples_scraped`, and valid JVM/HTTP/custom metric data?
12. Configured `up=0` alerts and **missing target/replica** detection against expected counts?
13. Distinguished 404 (endpoint/path), 401/403 (auth), 5xx, timeouts, and missing series?
14. Verified HTTP metrics use stable route templates and never attach order IDs, user IDs, trace IDs, or query strings as tags?
15. If histograms are enabled, budgeted bucket count, cardinality, sample rate, and desired SLO resolution?
16. Monitored scrape duration, target health, series counts, and TSDB/remote-write costs?
17. Checked exact metric names/labels across Boot/Micrometer upgrades and updated Grafana dashboards/recording rules if needed?
18. Tested collection continuity across restarts, rollouts, port changes, credential rotations, and network policy updates?

**Conclusion:** Exposing Spring Boot metrics for Prometheus requires **Actuator + Prometheus registry + HTTP exposure**. Operating it safely requires **access control, network boundaries, TLS, accurate scrape configs, and verification from Prometheus**. An endpoint returning HTTP 200 does not prove a system is secure; a locked-down endpoint that Prometheus cannot reach fails observability. Sound design balances **collectability** with **least privilege and controlled cardinality**.

### Official References

- [Spring Boot – Metrics and Prometheus Actuator endpoint](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot – Actuator endpoints, exposure, and security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot – Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html)
- [Spring Boot 3.5 – Endpoint SecurityFilterChain patterns](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)
- [Micrometer – Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
- [Micrometer – Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Prometheus – Configuration: scrape_config and basic_auth](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
