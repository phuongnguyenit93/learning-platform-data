# Actuator Returns Errors Due to Exposure or Security Configuration

> **Chapter:** Troubleshooting  
> **Learning module:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` — using Spring Modulith to document application module boundaries and observe interactions in Spring Boot via the module graph, Actuator, event metrics, tracing, and context propagation.  
> **Problem:** `/actuator/health` works, yet `/actuator/modulith`, `/actuator/metrics`, or `/actuator/prometheus` returns `404`, `401`, `403`, or another error. How do you pinpoint the right cause and restore observability while keeping production secure?

## 1. Scenario and Diagnostic Objective

A retail application has `ordering`, `inventory`, and `billing` application modules. The team added Spring Modulith to verify module boundaries, generate docs, and observe cross-module calls or domain events. Locally, `/actuator/health` returns `200 OK`; after deploying to production, Grafana fails to collect metrics and engineers hitting `/actuator/modulith` see `404` or `403`.

Those symptoms can stem from **different** causes:

- Spring Boot Actuator, Spring Modulith Actuator, or the Prometheus registry is missing from runtime dependencies.
- The endpoint exists but is not **exposed** over HTTP, or is disabled by **access** configuration.
- Wrong URL: the app runs on a separate management port, context path/base path changed, or reverse proxy rewrites differ from expectations.
- Spring Security, a gateway, ingress, or proxy requires authentication/permissions that the monitoring client lacks.
- The endpoint is available yet returns an error due to operational state: e.g., `/actuator/health` returns `503` because status is `DOWN` or `OUT_OF_SERVICE`.
- A collector receives no tracing data even though Actuator HTTP endpoints return `200`; that is a telemetry pipeline issue, not necessarily an HTTP exposure bug.

**Target outcome:** interpret HTTP signals accurately, inspect each layer in sequence, remediate with least-privilege configs, and write tests preventing regressions. Example configs prioritize Spring Boot 3.4/3.5; other branches, especially Boot 4, require checking packages and properties against your application's BOM.

## 2. Diagram of Layers a Request Traverses

```mermaid
flowchart TD
    A[Client: curl / Prometheus / Monitoring] --> B{DNS, port, TLS, network?}
    B -- Error --> X[Timeout / connection refused / TLS error]
    B -- OK --> C{Ingress / gateway / proxy}
    C -- Reject --> Y[401 / 403 / 404 / 429 / 502 / 504]
    C -- Forward --> D{Right management port and path?}
    D -- Wrong --> E[404 / wrong route]
    D -- Right --> F{Endpoint has dependency and bean?}
    F -- No --> E
    F -- Yes --> G{Access permitted?}
    G -- No --> E
    G -- Yes --> H{Exposed over web?}
    H -- No --> E
    H -- Yes --> I{SecurityFilterChain permits access?}
    I -- Unauthenticated --> J[401 or login redirect]
    I -- Insufficient role --> K[403]
    I -- Permitted --> L{Endpoint handles normally?}
    L -- Yes --> M[200 or valid HTTP status]
    L -- No --> N[503 health DOWN / 500 internal error]
```

This diagram shows an **inspection workflow**, not a rigid execution order across every framework. Security filters can execute before Spring MVC resolves handlers; thus requests to a nonexistent URL may sometimes receive `401`/`403` because a filter or gateway rejects first. Once proper authentication passes, endpoint existence and exposure can be verified reliably.

In Spring Boot, two **distinct** conditions decide whether an Actuator endpoint can serve over HTTP:

1. **Access:** is the endpoint allowed to exist and operate in the application context? Newer releases support `management.endpoint.<id>.access`, `management.endpoints.access.default`, and `management.endpoints.access.max-permitted`.
2. **Exposure:** is that endpoint published over HTTP? Controlled by `management.endpoints.web.exposure.include` and `exclude`.

Spring Security decides **who can call** an existing, exposed endpoint. Separate these three layers clearly before investigating.

## 3. HTTP Status Reference Table Before Editing Config

| Symptom | Common Interpretation | Next Check |
|---|---|---|
| **Connection refused / timeout** | No listener on port, container/pod not ready, firewall, or network policy | Check address, port, binding, service, and network path before editing Actuator |
| **404 Not Found** | Missing endpoint, unexposed, `access: none`, wrong context/base path, or ingress rewrite | Check dependency → access → exposure → runtime URL |
| **401 Unauthorized** | Unauthenticated; proxy or Spring Security requires credentials | Check `WWW-Authenticate`, `Server`, proxy logs, and active security chains |
| **403 Forbidden** | Authenticated but lacks role/authority, or CSRF blocks state-changing request | Check roles/authorities, request matchers, CSRF, and HTTP method |
| **302/303 to login page** | Filter chain uses form login or gateway SSO redirect | Inspect `Location`; `-L` can mask redirects during diagnosis |
| **405 Method Not Allowed** | Wrong HTTP verb for the endpoint operation | Use `GET` for read operations; check `Allow` header and endpoint API |
| **429 Too Many Requests** | Rate limit at app/gateway/ingress | Identify the source returning the code and rate-limit policy |
| **500 Internal Server Error** | Endpoint failed while computing data, serializing, or calling dependencies | Check correlated error logs and stack trace in a safe environment |
| **503 from `/actuator/health`** | Health aggregator or health group reflects `DOWN`/`OUT_OF_SERVICE` | Check health contributors and readiness; do not rush to open security |
| **502/504 from proxy** | Upstream unavailable or timed out | Check reverse proxy, service endpoints, readiness, timeouts, and ports |
| **200 but missing data** | Endpoint succeeded, yet metrics weren't recorded, registry is missing, or exporter isn't sending traces | Inspect data sources and telemetry pipeline |

An HTTP status code is a **starting point**, not a final diagnosis. Proxies, API gateways, auth middleware, or the application itself can all return status codes; determine **which layer actually generated** the response.

## 4. Check Dependencies Before Changing Exposure

Before broadening access, confirm the app contains the component providing the endpoint. Gradle Kotlin DSL example:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // Secure endpoints via SecurityFilterChain (if the app uses security).
    implementation("org.springframework.boot:spring-boot-starter-security")

    // Spring Modulith actuator + observability at runtime.
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")

    // Only needed when Prometheus scrapes /actuator/prometheus.
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

**Version rule:** let compatible Spring Boot and Spring Modulith BOMs manage versions; the snippet above does not pin a specific Spring Modulith release. In apps that already bring in Actuator or Security via another starter, inspect existing dependencies to avoid redundant artifacts.

| Feature | Underlying Requirement | Typical URL |
|---|---|---|
| Health | Spring Boot Actuator and web management | `GET /actuator/health` |
| Info / Metrics | Spring Boot Actuator; meters must be instrumented to hold data | `GET /actuator/info`, `GET /actuator/metrics` |
| Prometheus | Actuator + `micrometer-registry-prometheus` | `GET /actuator/prometheus` |
| Spring Modulith module structure | `spring-modulith-actuator` or Insight starter and Actuator | `GET /actuator/modulith` |
| Cross-module spans | Spring Modulith observability + Micrometer tracing bridge/exporter | Viewed in tracing backend, **not** a default `/actuator/traces` URL |
| Event publication metrics | Spring Modulith observability and runtime event emission | Via Micrometer `/actuator/metrics`/`prometheus` if configured |

`spring-modulith-starter-insight` includes both module actuator and observability in modern Spring Modulith releases; dedicated BOM-aligned modules can be substituted if preferred. The `modulith` endpoint reflects **application module structure**, while `module.events.published` tracks **published domain events**. They are independent data sources; missing the module graph and missing the published-event counter are not necessarily the same bug.

**Distinguish two symptoms:** `/actuator/prometheus` returning `404` while `/actuator/metrics` returns `200` may simply mean a missing Prometheus registry; `/actuator/modulith` returning `404` while `health` works may mean missing Spring Modulith actuator or unexposed `modulith`. Setting `management.endpoints.web.exposure.include` cannot conjure an endpoint whose dependency is absent.

## 5. Distinguish `access`, `exposure`, and `SecurityFilterChain`

### 5.1. `access` Decides Whether an Endpoint Is Instantiated

In Spring Boot lines supporting the `access` model, you can configure:

```yaml
management:
  endpoints:
    access:
      default: none
      max-permitted: read-only

  endpoint:
    health:
      access: read-only
    info:
      access: read-only
    metrics:
      access: read-only
    prometheus:
      access: read-only
    modulith:
      access: read-only
```

`default: none` allows only explicitly re-enabled endpoints. `max-permitted: read-only` caps operations to reads, preventing accidental exposure of state-mutating operations. An endpoint with `access: none` can be excluded from the application context: HTTP requests to it cannot be restored merely by adding roles in Spring Security.

**Version note:** `management.endpoints.access.*` is the modern mechanism (Spring Boot 3.4+); older Boot projects use `management.endpoint.<id>.enabled` or `management.endpoints.enabled-by-default`. Follow docs for your exact version; do not mix properties from different branches assuming identical behavior.

### 5.2. `exposure` Only Publishes Over a Transport Protocol

Configure endpoints to be active over HTTP:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus,modulith"
```

By default only `health` is exposed over HTTP; others must be explicitly included, provided they exist and have valid access. `exclude` takes **higher precedence** than `include`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus,modulith"
        exclude: "modulith"
```

In this second config, `/actuator/modulith` remains unexposed. Therefore inspect `include`, `exclude`, and every override from `application-{profile}.yml`, environment variables, `SPRING_APPLICATION_JSON`, command-line arguments, or centralized config sources.

Do not use `include: "*"` in production as a "quick fix" for 404 errors: wildcards can publish `env`, `configprops`, `loggers`, `heapdump`, `beans`, or sensitive endpoints. If using `*` in YAML for test environments, quote the asterisk; in production, maintain a small, intentional allowlist.

### 5.3. Security Decides Identity and Authorization

Access and exposure settings are **not authentication mechanisms**. Even when `modulith` is ready, unauthorized callers can receive 401/403.

With Spring Security on the classpath, when an app **declares no** custom `SecurityFilterChain`, Spring Boot's auto-configuration protects most Actuator endpoints while typically permitting health. Once an app declares any `SecurityFilterChain` bean, Actuator security auto-configuration backs off and the app takes responsibility for both management endpoints and business requests.

This is a frequent bug source: a developer defines a chain for the API, assumes Spring Boot still secures Actuator automatically, and then sees some URLs return 401/403 or open unexpectedly. The next section provides an explicit security pattern for both request groups.

## 6. Determine the Exact URL, Port, and Proxy Path

Standard Actuator endpoints live under `/actuator/{id}`. However, actual URLs change with:

```properties
server.port=8080
server.servlet.context-path=/shop
management.endpoints.web.base-path=/manage
```

If management shares the port and the servlet app uses context path `/shop`, an illustrative path is:

```text
http://localhost:8080/shop/manage/health
```

When running management on a separate port:

```properties
server.port=8080
management.server.port=9090
management.endpoints.web.base-path=/manage
management.server.address=127.0.0.1
```

Management paths are served on **port 9090** under base path `/manage`, e.g.:

```text
http://127.0.0.1:9090/manage/health
```

`management.server.address=127.0.0.1` is only appropriate when the monitoring agent runs on the same host or via a controlled internal access path. In Kubernetes/containers, binding loopback-only prevents Services or Prometheus in other pods from connecting. When management uses a separate port, also check `management.server.base-path`, address binding, and platform routing; do not assume the management port inherits the main application's servlet context path.

Example remapping health's URL specifically:

```yaml
management:
  endpoints:
    web:
      base-path: /manage
      path-mapping:
        health: healthcheck
```

With this, health moves to `/manage/healthcheck`, and `/manage/health` returns 404 even while health works.

**Check both inside the pod and from outside.** If `curl` to `127.0.0.1:9090/manage/health` inside the container returns 200 while Prometheus through the Service gets timeout/502, inspect ports/Services/Ingress and network policies. Editing `management.endpoints.web.exposure.include` will not fix routing errors.

Distinguish `GET /actuator` (the discovery page) from `GET /actuator/health`: discovery can be disabled by `management.endpoints.web.discovery.enabled=false`, remapped, or restricted. Not seeing `_links` is **insufficient** to conclude all endpoints are missing.

## 7. Spring Security Pattern Handling 401 and 403

The example below targets Spring MVC, Spring Security 6, and Spring Boot 3.x. The intent is to allow basic health unauthenticated; Prometheus requires `METRICS`, while the module graph and detailed metrics require `OPS`. Business APIs have their own security chain.

```java
package com.example.shop.config;

import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class SecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorChain(HttpSecurity http)
            throws Exception {
        http.securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(EndpointRequest.to("health"))
                    .permitAll()
                .requestMatchers(EndpointRequest.to("prometheus"))
                    .hasRole("METRICS")
                .requestMatchers(
                    EndpointRequest.to("modulith", "metrics", "info"))
                    .hasRole("OPS")
                .anyRequest().denyAll())
            .httpBasic(withDefaults());
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .httpBasic(withDefaults());
        return http.build();
    }
}
```

This is an **illustrative pattern**, not a drop-in security config for every production system. `hasRole("OPS")` requires authority `ROLE_OPS`; when using JWT/OAuth2, map claims to the right authorities. HTTP Basic is only suitable over TLS with managed identities; real systems may use mTLS, OAuth2, or gateway policies.

**Why two `SecurityFilterChain` beans?** Once an app declares a chain, Spring Boot stops applying default Actuator security. The `@Order(1)` chain matches Actuator endpoints, while the second chain protects remaining application requests. Do not define a single chain matching `/api/**` and assume Spring Boot automatically blocks everything else.

`EndpointRequest` relies on the endpoint registry, making it safer than hardcoding `/actuator/**` when base paths change. The code above imports Spring Boot 3.x's `org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest`; packages and auto-configuration classes differ in Boot 4.x, so match imports to your project version. With a **separate management port**, verify the security actually applied on the management context/port rather than inferring from the API port.

### Roles, CSRF, and HTTP Methods

- `401`: typically missing or unverified identity. Check `WWW-Authenticate`, Basic/Bearer/SSO setup, and whether ingress strips headers.
- `403` on `GET`: usually missing role/authority, gateway policy, or security matcher mismatch. Authenticate with an operational account holding the right role.
- `403` on `POST`, `PUT`, or `DELETE` operations: beyond roles, check CSRF if Spring Security is active. State-changing operations may be rejected by default without a CSRF token.
- `405`: endpoint does not support the HTTP method sent, e.g., sending `POST` to a read-only operation. Check API docs and the `Allow` response header.
- `read-only` in `management.endpoints.access.max-permitted` blocks write operations at the **access layer** even with valid roles.

Never disable CSRF globally or grant anonymous access to all Actuator endpoints to "quick-fix" 403s. Keep state-changing operations unexposed or access-disabled if production does not require them.

`management.endpoint.health.show-details: never` controls **health response content**, not authentication. `show-details: when-authorized` lets operators view extra info with the right role, while protecting database/queue/dependency details.

## 8. Inspection Workflow with `curl` and Logs

Assuming management runs on `http://127.0.0.1:9090/manage`, the first step is collecting evidence directly from the connection source.

### Step 1 — Capture Raw Responses Without Following Redirects

```bash
curl --silent --show-error --include --max-time 5 \
  http://127.0.0.1:9090/manage/health

curl --silent --show-error --include --max-time 5 \
  http://127.0.0.1:9090/manage/modulith

curl --silent --show-error --include --max-time 5 \
  http://127.0.0.1:9090/manage/prometheus
```

Record **status**, `Content-Type`, `Location`, `WWW-Authenticate`, `Server` (if present), and a non-sensitive body snippet. Do not add `-L` right away: if the URL returns `302` to a login page, auto-following redirects can mislead you into thinking the API returned `200` HTML. Never pass `-k` to bypass TLS verification in production; fix trust/certificates properly instead of masking errors.

To test an authorized role with Basic auth in an appropriate environment, use `--user ops-user` (`curl` prompts for the password, keeping it out of shell history):

```bash
curl --include --max-time 5 --user ops-user \
  https://management.internal.example/manage/modulith
```

Substitute hostname and username for your test environment. If actual auth uses Bearer tokens or mTLS, test with that mechanism; Basic auth cannot satisfy proxies requiring another identity form.

### Step 2 — Compare Direct vs. Ingress

| Inside Pod / Host | Via Ingress / Service | Likely Cause |
|---|---|---|
| `200` | `404` | Wrong path rewrite or mismatched ingress route |
| `200` | `401/403` | External auth/gateway/WAF policy |
| `200` | Timeout/502 | Port mapping, listener binding, service target, or network policy |
| `401` | `401` | Valid credentials not supplied, or shared multi-layer policy |
| `404` | `404` | Check dependency, access, exposure, URL/port, and request matchers |

On Kubernetes, `management.server.address=127.0.0.1` blocks other pods/Services from connecting even when `localhost` checks succeed. If management uses a separate port, the Service must target **the exact management port**. On traditional hosts, firewalls or reverse proxies need explicit routes to the management port. None of these are fixed by `management.endpoints.web.exposure.include`.

### Step 3 — Verify Effective Configuration

Inspect deployment configs and startup logs through authorized channels:

```text
SPRING_PROFILES_ACTIVE
server.port
server.servlet.context-path
management.server.port
management.server.address
management.server.base-path
management.endpoints.web.base-path
management.endpoints.web.path-mapping.*
management.endpoints.web.exposure.include
management.endpoints.web.exposure.exclude
management.endpoints.access.default
management.endpoints.access.max-permitted
management.endpoint.modulith.access
management.endpoint.prometheus.access
```

Configuration can be overridden by `application-production.yml`, environment variables, command-line flags, Kubernetes ConfigMaps/Secrets, or config servers. Reading `application.yml` in the repository shows **only one source**, not runtime values. Do not expose `/actuator/env`, `/actuator/configprops`, or `/actuator/conditions` publicly to diagnose; they can reveal internal details even with masking.

### Step 4 — Inspect the Right Layer by Status Code

**If 404:** verify the Actuator starter and endpoint-providing dependency, access/`max-permitted`, `include`/`exclude`, base path, and ingress routing, and only then consider filters returning intentional 404s. `/actuator/metrics` may work while `/actuator/prometheus` is missing due to an absent Prometheus registry. `/actuator/modulith` requires Spring Modulith actuator or the Insight starter.

**If 401/403:** determine whether Spring Security or a proxy returned the code, and check filter chain order, `securityMatcher`, credentials, authorities, CSRF, and HTTP method. Sometimes a filter intercepts a nonexistent URL and returns 401 before `DispatcherServlet` can return 404; test authenticated to separate them.

**If 503 from health:** read health groups/statuses and corresponding dependencies; `DOWN`/`OUT_OF_SERVICE` normally maps to 503. Fix the failing database/queue/connection rather than altering Actuator exposure.

**If 200 yet metrics are missing:** check instrumentation, runtime events, meter registries, and scraping; security and exposure are likely already right. Do not treat "metric name not found" as a 404 on **all** of Actuator.

### Step 5 — Apply the Smallest Change

If exposure is missing, add only the needed endpoint. If a role is missing, update policy for the right service account. If the registry is missing, add the runtime dependency. If routing is wrong, fix the proxy mapping or management URL. Every change must map to a testable before/after hypothesis; avoid opening wildcards and disabling security together, or you will lose track of the real root cause.

## 9. When Actuator Works, but Spring Modulith Has No Data

In `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`, distinguish three observability sources:

| Source | Location | What It Shows | When Data Is Missing |
|---|---|---|---|
| Module graph | `/actuator/modulith` | Detected modules and dependency relationships | Check Modulith actuator/Insight starter, module detection, access, and exposure |
| Event metrics | `/actuator/metrics` or `/actuator/prometheus` | Published-event counters, app-instrumented timers/counters | Check observability dependency, registry, and whether real events published |
| Traces | Tracing backend (Tempo/Jaeger/Zipkin) | Instrumented, sampled, and exported invocations/spans | Check tracing bridge, sampler, exporter, collector, and async context propagation |

You may encounter:

```http
GET /actuator/metrics                   -> 200
GET /actuator/metrics/module.events.published -> 404
```

This shows the `metrics` endpoint works; the `module.events.published` metric may not exist yet because no event has published or observability is not instrumenting. Do not fix this by broadening exposure: emit a valid test event in staging, check dependencies, and inspect actual meters. Spring Modulith documents this counter in production-ready docs, yet **published events** do not equal **successful listener processing**.

Similarly, `/actuator/modulith` returning `200` does not prove event listeners run properly. The graph reflects module structure, whereas event processing status must be verified via listener metrics, logs, and the Event Publication Registry. If the tracing backend lacks async listener spans, check executor context propagation (e.g., `ContextPropagatingTaskDecorator` on supported versions), sampling, and exporters. Retries after restarts may create new traces; use durable `eventId` or correlation IDs to link attempts.

`management.tracing.sampling.probability` controls trace sampling; it **does not** cause `/actuator/modulith` to return 404 or `/actuator/prometheus` to return 401. Never edit Actuator security when the real bug is the tracing pipeline or missing metrics.

## 10. Sample Least-Privilege Production Profile

Example for a Spring Boot 3.4/3.5 application **serving Actuator on the same port as the API**, paired with the `SecurityFilterChain` in Section 7:

```yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    access:
      default: none
      max-permitted: read-only
    web:
      base-path: /actuator
      exposure:
        include: "health,info,metrics,prometheus,modulith"

  endpoint:
    health:
      access: read-only
      show-details: never
      probes:
        enabled: true
    info:
      access: read-only
    metrics:
      access: read-only
    prometheus:
      access: read-only
    modulith:
      access: read-only

  tracing:
    sampling:
      probability: 0.10
```

**Explanation:** `access.default=none` excludes endpoints not explicitly permitted. `max-permitted=read-only` prevents write operations. `exposure.include` publishes only required endpoints; `SecurityFilterChain` and network policies further govern caller access. `tracing.sampling.probability=0.10` does not reduce default instrumented metrics and does not alter endpoint availability.

If production needs `/actuator/prometheus` while `micrometer-registry-prometheus` is absent, this YAML alone still cannot create the endpoint. If management runs on a separate port, adjust URLs, Service/Ingress, and verify security on that port. Never assume merely changing `management.server.port` makes endpoints secure automatically.

For Boot earlier than 3.4, access controls use different properties; for Boot 4.x, some Java packages change. When applying, cross-check your project BOM with the matching reference docs instead of mixing configs.

## 11. Automated Testing for 200, 401, 403, and Exposure

Write a Spring MVC test using `spring-boot-starter-test`, `spring-security-test`, `spring-boot-starter-actuator`, and required dependencies. The example assumes the security chain from Section 7, `health` returning `UP` in tests, and the `modulith` endpoint present:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    "management.endpoints.web.exposure.include=health,metrics,modulith",
    "management.endpoints.web.base-path=/actuator"
})
@AutoConfigureMockMvc
class ActuatorAccessTests {

    @Autowired
    MockMvc mvc;

    @Test
    void healthCanBeRead() throws Exception {
        mvc.perform(get("/actuator/health"))
            .andExpect(status().isOk());
    }

    @Test
    void anonymousMetricsRequiresLogin() throws Exception {
        mvc.perform(get("/actuator/metrics"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "VIEWER")
    void viewerCannotReadMetrics() throws Exception {
        mvc.perform(get("/actuator/metrics"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "OPS")
    void opsCanReadMetrics() throws Exception {
        mvc.perform(get("/actuator/metrics"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(roles = "OPS")
    void opsCanReadModulithGraph() throws Exception {
        mvc.perform(get("/actuator/modulith"))
            .andExpect(status().isOk());
    }
}
```

`MockMvc` verifies routing/filters inside the application context. If a health indicator in test data reports `DOWN`, fix the test fixture or assert the expected status instead of forcing `200`. If `modulith` is not created in the test context, add valid dependencies/modules. This test **does not replace** live verification through management ports/ingress/TLS in staging.

Additional test matrix:

| Test Case | Expectation |
|---|---|
| `modulith` removed from `exposure.include` | Endpoint unreachable over HTTP |
| `management.endpoint.modulith.access=none` | Endpoint unavailable even if exposed |
| User with `OPS` calls `metrics` | HTTP 200 |
| Different user calls `metrics` | HTTP 403 if authenticated without the role |
| Anonymous calls `metrics` | HTTP 401 under the illustrative HTTP Basic config |
| Health contributor `DOWN` | HTTP 503 (per default status mapping) |
| Management base path changed to `/manage` | `/manage/health` works; old URL stops working |
| Misconfigured ingress rewrite | Direct HTTP succeeds, proxy URL fails |
| Missing Prometheus registry | `/prometheus` endpoint unavailable |
| No events published | Specialized meter may not exist yet; `/metrics` endpoint still works |

For any security change, test both **authorized** and **unauthorized** access, and ensure you never accidentally expose `env`, `heapdump`, `loggers`, or sensitive configs.

## 12. Symptom-Based Diagnostic Cases

### Case A — Health 200, Modulith 404

`GET /actuator/health` succeeds; `GET /actuator/modulith` returns 404 even when properly authenticated. Check `spring-modulith-actuator`/Insight dependency, `management.endpoint.modulith.access`, `include`/`exclude`, and paths. If `modulith` is merely missing from exposure, add **that single endpoint ID** and keep security intact; then verify the JSON graph and role access.

### Case B — Prometheus 401, Operators 200

Prometheus uses a service account lacking credentials or proper authority, while admin accounts succeed. Check `WWW-Authenticate`, scrape target, and active security chain; grant the service account least privilege (`ROLE_METRICS` in the pattern) and secure transport/network. Never solve this by opening all of Actuator anonymously.

### Case C — Health 503, Security Still Sound

`GET /actuator/health` returns `{"status":"DOWN"}` or `OUT_OF_SERVICE`. This may stem from a database, queue, disk, or health group during startup/shutdown. Inspect contributors via a secured operational channel, logs, and dependency metrics; fix the underlying unhealthy dependency rather than changing `exposure.include` or roles.

### Case D — Direct 200, Ingress 404

Running `curl` inside the pod against `localhost:9090/manage/health` returns 200, while `/actuator/health` via ingress returns 404. Either ingress routes/rewrites do not match `/manage`, or the Service target port is wrong. Check path rules, service ports, readiness, management base path, and address binding; changing exposure will not fix it.

### Case E — Metrics 200, but Event Metrics Missing

`GET /actuator/metrics` displays JVM/HTTP meters, yet `/actuator/metrics/module.events.published` has no data. Check Modulith observability dependencies, whether any events actually published, and exact meter names for your version. Emit a test event in staging and observe; do not edit security while `/metrics` is already accessible.

## 13. Runbook and Self-Check Exercises

When receiving an alert, on-call operators follow this sequence:

1. Record full URL, timestamp, HTTP method, status, headers, call origin, and request/correlation ID; never paste tokens or passwords into tickets.
2. Compare direct management port against ingress/gateway paths; resolve connectivity, TLS, routing, and base paths first.
3. Check endpoint dependencies and **effective** configuration: profiles, access, exposure include/exclude, context paths, and overrides.
4. Identify the Spring Security chain and proxy policy; test anonymous, authenticated-without-role, and authenticated-with-role.
5. Distinguish endpoint failures from **missing observability data**: Modulith graph, event metrics, registries, tracing exporters, and context propagation.
6. Fix the exact offending layer, add protective tests, verify via real HTTP and Prometheus scrapes, and document before/after configs.

**Exercise 1.** `spring-modulith-starter-insight` is installed and the user holds role `OPS`, yet `management.endpoints.web.exposure.include=health`. Why does `/actuator/modulith` fail to work? What minimal change fixes it?

**Exercise 2.** The security chain requires `.hasRole("OPS")`, while the JWT carries authority `SCOPE_ops.read`. Why does an authenticated user still receive 403? Propose a consistent rule or authority-mapping update.

**Exercise 3.** The health endpoint returns 503 when the database loses connectivity. Why is this not an exposure/permission bug? Which data source verifies the failing health contributor?

**Exercise 4.** Direct management URL works, yet scraping through ingress returns 404. Check ports, base path, route rewrites, and network policies, and describe how to prove the root cause.

**Exercise 5.** `/actuator/modulith` returns 200, yet Grafana shows no async listener spans. Distinguish sampling, exporter, context propagation, and listener registration; why does `eventId` still matter during retries across restarts?

### Completion Criteria

You can accurately interpret 404/401/403/503 responses, configure endpoint access and exposure properly, enforce least privilege with ordered security chains, verify URLs across management ports/base paths, test positive/negative permissions, and separate Actuator issues from missing Spring Modulith observability data. Every change must have before/after evidence and must never widen permissions beyond operational need.

### References

- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): access, exposure, endpoint security, CSRF, and responses.
- [Spring Boot 3.5 — Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html): base paths, management port, address binding, and custom mapping.
- [Spring Boot — Actuator Endpoints (current branch)](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): compare changes across versions.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module graph, Actuator endpoint, published-event metrics, and spans.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): matchers, `SecurityFilterChain`, and authorities.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, meters, and Prometheus.

> **Version note:** Core Java code and properties target Spring Boot 3.4/3.5 + Spring Security 6; Spring Boot 4 changes auto-configuration package layouts. Confirm APIs and dependencies against your application's actual BOM before promoting examples to production.
