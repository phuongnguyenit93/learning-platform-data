# Integrate Spring Boot, Prometheus Registry, and a Secured Endpoint

This hands-on exercise builds a Java application using Micrometer to record metrics, Spring Boot Actuator to expose data, and Prometheus to scrape it. The `/actuator/prometheus` endpoint runs on a separate management port, requiring the `metrics-scraper` identity with role `METRICS`; Prometheus is configured to send Basic Auth when scraping. The business API uses a different account to demonstrate independent authorization.

The scope belongs to the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module: using `Counter` and `Timer` to measure order lookup operations, integrating `micrometer-registry-prometheus`, managing Spring Boot configuration, controlling access, and verifying the pipeline from meters to Prometheus. The exercise uses Spring Boot 3.5.x, Java 21, Maven, and Docker Compose as the sample environment. When applying this to another release train, let the Spring Boot BOM manage the corresponding Micrometer version.

## 1. Expected Outcomes

After this exercise, you will be able to:

- Create a Spring Boot application with Actuator and the Prometheus registry.
- Inject `MeterRegistry` and record `Counter` and `Timer` from business code.
- Run Actuator on a dedicated management port.
- Expose only `health` and `prometheus`.
- Protect `/actuator/prometheus` with HTTP Basic and role `METRICS`.
- Provision an API account with role `USER` separate from the scrape account.
- Let Prometheus scrape over an internal Docker network using `password_file`.
- Test unauthenticated, wrong-role, and valid-role cases.
- Verify that metrics are received in the Prometheus UI and are queryable.

## 2. Lab Architecture

The application opens two ports. Port `8080` serves the API; port `8081` is dedicated to Actuator and is accessible only by containers on the monitoring network. Prometheus runs on port `9090` so learners can open the local UI.

```mermaid
flowchart LR
    U[Developer / API client] -->|8080 + role USER| A[Spring Boot order-service]
    P[Prometheus] -->|8081 + Basic Auth role METRICS| M[/actuator/prometheus]
    M --> R[PrometheusMeterRegistry]
    A --> R
    P --> UI[Prometheus UI :9090]
```

Security boundaries:

| Component | Port | Access permission |
| --- | ---: | --- |
| Order API | 8080 | `api-user`, role `USER` |
| Actuator health | 8081 | Public in the lab, does not return details when unauthorized |
| Actuator Prometheus | 8081 | `metrics-scraper`, role `METRICS` |
| Prometheus UI | 9090 | Published to host machine for lab inspection |

The management port is not published to the host in Docker Compose. Prometheus connects to `order-service:8081` via internal Compose network DNS. This is a lab configuration; production should place APIs behind TLS, restrict network access, centralize secret management, and apply access policies appropriate to the actual infrastructure.

## 3. Prepare the Maven Project

Create a project with the following structure:

```text
micrometer-prometheus-lab/
├── pom.xml
├── Dockerfile
├── docker-compose.yml
├── prometheus.yml
└── src/
    ├── main/
    │   ├── java/com/example/observability/
    │   │   ├── OrderApplication.java
    │   │   ├── api/OrderController.java
    │   │   ├── api/OrderResponse.java
    │   │   ├── metrics/OrderMetrics.java
    │   │   ├── security/SecurityConfiguration.java
    │   │   └── service/OrderService.java
    │   └── resources/application.yml
    └── test/java/com/example/observability/
        └── PrometheusEndpointSecurityTest.java
```

Create `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.16</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>micrometer-prometheus-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
    </properties>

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
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-security</artifactId>
        </dependency>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-registry-prometheus</artifactId>
            <scope>runtime</scope>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.security</groupId>
            <artifactId>spring-security-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

Do not pin separate versions for `micrometer-core` or the registry. The Spring Boot parent imports dependency management to select compatible Micrometer versions. If using a different Spring Boot patch, replace the parent version with an organization-approved patch and re-verify the JDK baseline.

Create the application class:

```java
package com.example.observability;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
```

## 4. Configure Spring Boot and the Management Endpoint

Create `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: order-service
  config:
    import: optional:configtree:/run/secrets/

server:
  port: 8080

management:
  server:
    port: 8081
    address: 0.0.0.0
  endpoints:
    web:
      exposure:
        include: health,prometheus
  endpoint:
    health:
      show-details: when-authorized
  metrics:
    tags:
      application: ${spring.application.name}
```

`management.server.port` separates Actuator from the API port. `management.server.address: 0.0.0.0` allows Prometheus in another container to connect to port 8081; Docker Compose restricts access to the internal network and does not publish this port to the host.

`spring.config.import` loads secret files in `/run/secrets/` as properties. For example, a file named `app.security.metrics-password` provides the property `${app.security.metrics-password}`. When running locally without the secrets directory, the `optional:` prefix allows the application to start if properties are supplied via other configurations.

Expose only `health` and `prometheus`. Do not use the wildcard `*` in production. Endpoints such as `env`, `configprops`, `heapdump`, `threaddump`, and `shutdown` are outside the scraping scope of this lab.

## 5. Create the Metrics Bean and Hold Meters for Reuse

Create `metrics/OrderMetrics.java`:

```java
package com.example.observability.metrics;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.function.Supplier;

@Component
public class OrderMetrics {
    private final Counter lookups;
    private final Timer lookupDuration;

    public OrderMetrics(MeterRegistry registry) {
        this.lookups = Counter.builder("orders.lookups")
            .description("Number of order lookup requests")
            .register(registry);

        this.lookupDuration = Timer.builder("orders.lookup.duration")
            .description("Time spent looking up an order")
            .register(registry);
    }

    public void lookup() {
        lookups.increment();
    }

    public <T> T recordLookup(Supplier<T> operation) {
        return lookupDuration.record(operation);
    }
}
```

Spring Boot injects the registry auto-configured from the Prometheus dependency. Both meters are registered in the singleton bean's constructor and stored in `final` fields; each request simply updates the counter or timer. `Timer.record(Supplier)` still records duration when the supplier throws an exception.

## 6. Create the Service and API to Generate Metric Data

Create `api/OrderResponse.java`:

```java
package com.example.observability.api;

public record OrderResponse(
    String orderId,
    String customerId,
    String status
) {
}
```

Create `service/OrderService.java`:

```java
package com.example.observability.service;

import com.example.observability.api.OrderResponse;
import com.example.observability.metrics.OrderMetrics;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final OrderMetrics metrics;

    public OrderService(OrderMetrics metrics) {
        this.metrics = metrics;
    }

    public OrderResponse find(String orderId) {
        return metrics.recordLookup(() -> {
            metrics.lookup();
            return new OrderResponse(orderId, "customer-demo", "FOUND");
        });
    }
}
```

Create `api/OrderController.java`:

```java
package com.example.observability.api;

import com.example.observability.service.OrderService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    public OrderResponse find(@PathVariable String orderId) {
        return orderService.find(orderId);
    }
}
```

The API returns demo data while still generating real metrics. Each successful call increments the `orders.lookups` counter by one and records a sample in `orders.lookup.duration`. Do not put `orderId` into tags; IDs belong only in the path/response to avoid creating time series per order.

## 7. Protect Actuator and API with Separate SecurityFilterChains

Create `security/SecurityConfiguration.java`:

```java
package com.example.observability.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class SecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .requestMatchers(EndpointRequest.to("prometheus")).hasRole("METRICS")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().hasRole("USER"))
            .httpBasic(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain denyUnmatchedRequests(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize.anyRequest().denyAll())
            .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(
            PasswordEncoder passwordEncoder,
            @Value("${app.security.api-password}") String apiPassword,
            @Value("${app.security.metrics-password}") String metricsPassword) {

        UserDetails apiUser = User.withUsername("api-user")
            .password(passwordEncoder.encode(apiPassword))
            .roles("USER")
            .build();

        UserDetails metricsUser = User.withUsername("metrics-scraper")
            .password(passwordEncoder.encode(metricsPassword))
            .roles("METRICS")
            .build();

        return new InMemoryUserDetailsManager(apiUser, metricsUser);
    }
}
```

The three filter chains have explicit ordering:

- Chain 1 applies only to Actuator. Health is permitted per lab policy; Prometheus requires `ROLE_METRICS`; other Actuator endpoints are denied.
- Chain 2 applies only to `/api/**` and requires `ROLE_USER`.
- Chain 3 denies all requests matching neither region above.

`hasRole("METRICS")` corresponds to the `ROLE_METRICS` authority. The API account lacks this role and therefore cannot scrape metrics; the scraper account also lacks `ROLE_USER` and therefore cannot call the API. Requests use HTTP Basic in the lab; production must protect transport with HTTPS/mTLS and use appropriate identity/secret providers.

## 8. Create Secrets for Local Docker Compose

Create a `secrets/` directory and two files:

```text
secrets/
├── app.security.api-password
└── app.security.metrics-password
```

Fill in two long, distinct random passwords using a password manager. Write the files without trailing newlines to avoid appending newline characters to the passwords. Add to `.gitignore`:

```gitignore
/secrets/
```

Do not commit these two files, and do not hardcode passwords directly into `application.yml`, `prometheus.yml`, Dockerfile, or `docker-compose.yml`. Docker Compose mounts the files as read-only secrets inside containers. The Spring Boot config tree reads the application's secrets; Prometheus reads the same metrics secret via `password_file`.

## 9. Configure Authenticated Prometheus Scraping

Create `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: order-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - order-service:8081
    basic_auth:
      username: metrics-scraper
      password_file: /run/secrets/app.security.metrics-password
```

Prometheus connects to the `order-service` service name on the Compose network and management port 8081. `basic_auth` sends the `metrics-scraper` identity; `password_file` reads the password from the mounted secret. Do not use the API password here and do not grant an admin account to the scraper.

## 10. Package the Application and Run Both Containers

Create `Dockerfile`:

```dockerfile
FROM maven:3.9.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
RUN mvn -B -q dependency:go-offline
COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/micrometer-prometheus-lab-1.0.0-SNAPSHOT.jar /app/app.jar
EXPOSE 8080 8081
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Create `docker-compose.yml`:

```yaml
services:
  order-service:
    build: .
    ports:
      - "8080:8080"
    expose:
      - "8081"
    secrets:
      - source: api_password
        target: app.security.api-password
      - source: metrics_password
        target: app.security.metrics-password
    networks:
      - monitoring

  prometheus:
    image: prom/prometheus:v3.5.0
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    secrets:
      - source: metrics_password
        target: app.security.metrics-password
    depends_on:
      - order-service
    networks:
      - monitoring

networks:
  monitoring:
    driver: bridge

secrets:
  api_password:
    file: ./secrets/app.security.api-password
  metrics_password:
    file: ./secrets/app.security.metrics-password
```

Only API port 8080 and Prometheus UI port 9090 are published to the host. Port 8081 is only exposed within the Docker network for Prometheus access. With local Docker Compose, file-backed secrets are a convenient way to practice; production environments should use a secret manager or the deployment platform's native secret mechanism.

## 11. Start Up and Call the API to Generate Metrics

Validate the Compose and Prometheus configurations:

```powershell
docker compose config
docker compose run --rm prometheus promtool check config /etc/prometheus/prometheus.yml
```

Build and start:

```powershell
docker compose up --build -d
docker compose ps
docker compose logs -f order-service prometheus
```

In PowerShell, read the API password from the secret file and call the endpoint:

```powershell
$apiPassword = Get-Content -Raw .\secrets\app.security.api-password
curl.exe -i -u "api-user:$apiPassword" http://localhost:8080/api/orders/order-100
```

Call it repeatedly with different order IDs. The JSON response looks like:

```json
{
  "orderId": "order-100",
  "customerId": "customer-demo",
  "status": "FOUND"
}
```

Each successful request increments the `orders.lookups` counter and records a sample in `orders.lookup.duration`. Varying IDs do not create extra tags or time series.

## 12. Verify the Secured Endpoint

Tests in the next section verify all three states. `curl.exe` can be used when the management port is reachable from a machine on the internal network; in the Compose lab, port 8081 is not published to the host, so Prometheus acts as the direct scrape client.

| Request | Expected result | Explanation |
| --- | ---: | --- |
| No credentials to `/actuator/prometheus` | 401 | Unauthenticated |
| Send `api-user` to `/actuator/prometheus` | 403 | Authenticated but missing `METRICS` role |
| Send `metrics-scraper` to `/actuator/prometheus` | 200 | Correct identity and role |
| No credentials to `/actuator/health` | 200 | Health is permitted in the lab |
| No credentials to `/api/orders/order-100` | 401 | API requires `USER` role |
| Send `api-user` to API | 200 | Valid API account |

Do not publish port 8081 just to test from the host. Use integration tests against a random management port or run a diagnostic client on the same network when direct verification is needed.

## 13. Write Integration Tests for 401, 403, and 200

Create `PrometheusEndpointSecurityTest.java`:

```java
package com.example.observability;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalManagementPort;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "management.server.port=0",
        "app.security.api-password=test-api-password",
        "app.security.metrics-password=test-metrics-password"
    }
)
class PrometheusEndpointSecurityTest {
    @LocalServerPort
    int applicationPort;

    @LocalManagementPort
    int managementPort;

    @Autowired
    TestRestTemplate rest;

    @Test
    void protectsPrometheusEndpointByRole() {
        String url = "http://localhost:" + managementPort + "/actuator/prometheus";

        ResponseEntity<String> anonymous = rest.getForEntity(url, String.class);
        assertThat(anonymous.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);

        ResponseEntity<String> apiUser = rest
            .withBasicAuth("api-user", "test-api-password")
            .getForEntity(url, String.class);
        assertThat(apiUser.getStatusCode()).isEqualTo(HttpStatus.FORBIDDEN);

        ResponseEntity<String> scraper = rest
            .withBasicAuth("metrics-scraper", "test-metrics-password")
            .getForEntity(url, String.class);
        assertThat(scraper.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(scraper.getBody()).isNotBlank();
    }

    @Test
    void protectsApplicationApiWithDifferentRole() {
        String url = "http://localhost:" + applicationPort + "/api/orders/order-100";

        ResponseEntity<String> anonymous = rest.getForEntity(url, String.class);
        assertThat(anonymous.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);

        ResponseEntity<String> apiUser = rest
            .withBasicAuth("api-user", "test-api-password")
            .getForEntity(url, String.class);
        assertThat(apiUser.getStatusCode()).isEqualTo(HttpStatus.OK);

        ResponseEntity<String> scraper = rest
            .withBasicAuth("metrics-scraper", "test-metrics-password")
            .getForEntity(url, String.class);
        assertThat(scraper.getStatusCode()).isEqualTo(HttpStatus.FORBIDDEN);
    }
}
```

`management.server.port=0` tells Spring Boot to pick a random management port for the test; `@LocalManagementPort` provides the actual port. The test overrides secrets with mock passwords rather than reading production secrets. `TestRestTemplate` calls endpoints over real HTTP in the test context, thereby verifying both authentication and authorization on the separate management server.

Run the tests:

```powershell
mvn test
```

If the test reports `@LocalManagementPort` cannot be found, verify the Spring Boot test dependency and that the management server is actually running on a separate port. Do not switch the test to MockMvc on the application port and still claim to have tested the separate management port.

## 14. Verify Prometheus Scraped Successfully

Open the Prometheus UI:

```text
http://localhost:9090/targets
```

The `order-service` job must have status `UP`. If the target is `DOWN`, inspect the scrape error to see the status or connection failure. Next, go to the Graph tab and run the queries:

```promql
up{job="order-service"}
```

Expected result is `1` when scraping succeeds.

```promql
orders_lookups_total
```

The counter should increase after calling the API multiple times and being scraped on the next cycle.

```promql
rate(orders_lookups_total[5m])
```

Queries the average lookup rate per second over a 5-minute window.

```promql
rate(orders_lookup_duration_seconds_sum[5m])
/
rate(orders_lookup_duration_seconds_count[5m])
```

Queries the average lookup duration within the window. Metric names follow standard Prometheus conventions generated from Micrometer names; confirm actual names in the Graph tab or `/actuator/prometheus` if your registry version uses a different naming convention.

## 15. Layered Checks and Diagnostics

| Symptom | Check | How to fix |
| --- | --- | --- |
| 404 `/actuator/prometheus` | Registry dependency, exposure, and base path | Add Prometheus registry, expose endpoint, and check path |
| 401 from Prometheus | Username/password file, file mount, and secret content | Verify username, secret path, read permissions, and no trailing newline |
| 403 from Prometheus | User's role | Scraper account must have role `METRICS` |
| Prometheus target `DOWN` with connection refused | Port, bind address, container network | Check management port 8081 and `0.0.0.0` inside container |
| Prometheus target `DOWN` with timeout | Slow endpoint or network failure | Inspect scrape duration, app logs, and network policy |
| Target `UP` but counter missing | API not called yet or wrong selector | Call API, wait for scrape cycle, and find actual series name |
| API returns 401 | API credentials | Use `api-user`, not the scraper user |
| API returns 403 | API role | API requires `USER`; scraper only has `METRICS` |
| Spring fails to create UserDetailsService | Missing secret property | Check the two config tree files or test properties |
| Secret mismatch | File contains newline or Compose mounted wrong target | Write file without newline and check secret mount |

Debugging should proceed from the inside out: verify application startup and registry bean; verify endpoint on management server; verify authentication/authorization; verify connectivity from Prometheus; finally verify queries. If the registry already has the meters but the target is still `DOWN`, the issue lies in the endpoint/network/authentication rather than Counter or Timer.

## 16. Check Cardinality and Data Access Permissions

In the lab, `orders.lookups` does not have an `orderId` tag. Adding `orderId` as a tag would create a separate time series per order. This increases registry memory, scrape payload, and backend storage costs.

Metrics endpoints can also reveal service names, runtime states, and custom labels. Therefore:

- Never attach tokens, emails, customer IDs, order IDs, or raw URLs to metric tags.
- Use a dedicated `METRICS` role for the scraper.
- Do not expose administrative endpoints just to let Prometheus scrape.
- Do not place the management port on public ingress.
- Use secret files or a secret manager; never store credentials in Git.
- In production, use HTTPS/mTLS between the scraper and management endpoints.

## 17. Completion Criteria and Cleanup

The lab is complete when all the following conditions hold:

- [ ] Spring Boot application starts with the Prometheus registry.
- [ ] API `GET /api/orders/{orderId}` requires role `USER`.
- [ ] `/actuator/health` returns 200 per lab configuration.
- [ ] `/actuator/prometheus` returns 401 without credentials.
- [ ] `api-user` receives 403 when calling the Prometheus endpoint.
- [ ] `metrics-scraper` receives 200 when calling the Prometheus endpoint.
- [ ] Management port 8081 is not published to the host in Compose.
- [ ] Prometheus target `order-service` is in state `UP`.
- [ ] Counter and Timer appear in Prometheus after calling the API.
- [ ] Integration tests for 401/403/200 pass.
- [ ] Secrets are not in source control.

Stop and remove the lab's containers and networks:

```powershell
docker compose down
```

Keep local secret files if you plan to re-run the lab; delete them via your password manager/secret management process when no longer needed. Do not reuse lab passwords in any other environment.

## 18. Next Steps After the Exercise

Once the basic scrape pipeline is working, you can extend it in the following directions:

1. Enable histograms on the Timer and query p95/p99.
2. Add `MeterFilter` to bound or normalize tags.
3. Add `ObservationRegistry` to connect metrics with tracing.
4. Run Prometheus in a separate namespace and apply a Kubernetes NetworkPolicy allowing only the scraper to access the management port.
5. Replace Basic Auth with mTLS or service mesh identity.
6. Create alerts for scrape target down, request rate, and latency.

When changing the registry or Spring Boot release, keep dependencies aligned with the BOM, inspect the dependency graph, and re-run integration tests. If the endpoint, authentication, or metric naming changes, update scrape configs and dashboards in the same upgrade.

## References

- [Spring Boot Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Spring Boot Endpoint Security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.security)
- [Micrometer Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
- [Prometheus Configuration: Basic Authentication](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#basic_auth)
- [Docker Compose Secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
