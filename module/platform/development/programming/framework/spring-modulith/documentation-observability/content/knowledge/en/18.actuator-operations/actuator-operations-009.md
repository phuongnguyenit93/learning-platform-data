# Routing Through Gateways and Reverse Proxies

## 1. Why Does Actuator Need Dedicated Routing?

In a Spring Boot application using **Spring Modulith**, Actuator provides endpoints to check health, view metrics, and inspect application module metadata. For instance, operations teams may need `/actuator/health`, `/actuator/prometheus`, or the `modulith` endpoint to verify the module model of the running application build.

When an application is deployed behind an API gateway, ingress controller, or reverse proxy, clients do not call the application's internal address and port directly. The gateway receives a public URL, applies authentication/routing policies, and forwards the request upstream. Consequently, the external path can differ from the Actuator path Spring Boot actually serves.

Example:

```text
Client / monitoring
  https://ops.example.com/ops/shop/actuator/health
                  |
                  v
            API Gateway
                  |
          StripPrefix(2)
                  |
                  v
  http://shop-app:8081/actuator/health
                  |
                  v
        Spring Boot Actuator
```

This lesson aims to configure routing through **Spring Cloud Gateway** and **reverse proxies**, understand prefix and forwarded-header handling, restrict which endpoints are exposed publicly, and test the path end-to-end from external callers to the management server.

Within `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`, Actuator is part of an operational picture covering module graphs, event metrics, tracing, and context propagation. Proper routing lets monitoring read required telemetry without accidentally opening management endpoints to public networks.

## 2. Distinguishing External URLs from Internal URLs

A request traversing a proxy can take several path forms:

| Layer | Example | Who Handles It? |
| --- | --- | --- |
| Public URL | `/ops/shop/actuator/health` | Client, DNS, TLS termination |
| Gateway route path | `/ops/shop/actuator/health` | Route predicate/filter |
| Upstream path | `/actuator/health` | Spring Boot Actuator |
| Management base path | `/actuator` or `/manage` | Actuator configuration |
| Context path | `/shop` if configured | Servlet/WebFlux application |

Never assume the public path matches the internal path. A gateway may strip the `/ops/shop` prefix; a reverse proxy may rewrite `/monitoring/shop` to `/actuator`. Explicitly document **which path is matched, how many segments are stripped, and what the final upstream path is**.

For example, if the public path is `/ops/shop/actuator/health` and a filter strips the first two segments (`ops`, `shop`), upstream receives `/actuator/health`. Stripping three segments leaves `/health`, causing Actuator to return `404` unless the base path is configured to match.

## 3. Actuator Endpoints and Base Paths

By default, Spring Boot maps web endpoints as:

```text
/actuator/{endpoint-id}
```

For example, `/actuator/health`. By default, only the `health` endpoint is exposed over HTTP; other endpoints must be enabled explicitly. `prometheus` requires the Micrometer Prometheus registry, while `modulith` requires Spring Modulith Insight/Actuator integration.

You can change the prefix via `management.endpoints.web.base-path`:

```yaml
management:
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,info,metrics,prometheus,modulith
```

With this configuration, the health endpoint lives at `/manage/health` instead of `/actuator/health`. The `include` list here illustrates an **internal management network** setup; never expose all endpoints to the Internet just because a gateway route exists.

When the application uses the same port for business and management traffic, the base path is relative to `server.servlet.context-path` (Servlet) or `spring.webflux.base-path` (WebFlux). When a separate `management.server.port` is configured, `management.endpoints.web.base-path` is relative to `management.server.base-path`. Confirm both context path and management base path before writing routes.

### 3.1. Expose Only Genuinely Needed Endpoints

Example for an application needing health, metrics, Prometheus, and module metadata:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus,modulith
```

Do not use `include: "*"` in production unless backed by a clear protection design and operational justification. Endpoints like `env`, `configprops`, `beans`, `heapdump`, `loggers`, or `shutdown` can leak sensitive data or permit high-impact operations.

An endpoint being **exposed** and being **permitted for access** are two separate concerns. Gateway routes only decide where requests are forwarded; the application still needs appropriate network policies and authorization.

## 4. Separating the Management Port from the Application Port

One deployment pattern serves business and management traffic on two separate ports:

```yaml
server:
  port: 8080

management:
  server:
    port: 8081
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,metrics,prometheus,modulith
```

Then:

| Traffic Type | Internal Address |
| --- | --- |
| Business APIs | `http://shop-app:8080/...` |
| Actuator | `http://shop-app:8081/actuator/...` |

Separating ports simplifies routing and firewall control. However, it **does not secure endpoints by itself**: if port 8081 remains reachable from untrusted networks, clients can still call it directly.

In containerized environments, a gateway in another container cannot reach `127.0.0.1:8081` inside the application container. Binding management strictly to loopback restricts access to processes in the same network namespace. Bind to an internal address/interface fitting your network topology and restrict access using firewalls, Kubernetes NetworkPolicy, or security groups. Avoid binding management to all public interfaces unnecessarily.

## 5. Routing Actuator Through Spring Cloud Gateway

The following example uses **Spring Cloud Gateway Server WebFlux 4.3.x**. The gateway receives the public path `/ops/shop/actuator/health`, strips the first two segments, and forwards to `shop-app`'s management port:

```yaml
spring:
  cloud:
    gateway:
      routes:
        - id: shop-actuator-health
          uri: http://shop-app:8081
          predicates:
            - Path=/ops/shop/actuator/health
          filters:
            - StripPrefix=2
```

Result:

```text
Request entering gateway:
  /ops/shop/actuator/health

After StripPrefix=2:
  /actuator/health

Upstream:
  http://shop-app:8081/actuator/health
```

`StripPrefix=2` removes the first two path segments. If the public path is `/ops/shop/actuator/health/readiness`, the route must also match subpaths; `Path=/ops/shop/actuator/health/**` does not necessarily match the root `/health` endpoint in every setup, so declare both patterns or an explicit pattern covering your needs.

### 5.1. Routing an Endpoint Group for the Management Network

If Prometheus servers and operations tools need multiple endpoints, create dedicated routes per endpoint or a protected group route:

```yaml
spring:
  cloud:
    gateway:
      routes:
        - id: shop-actuator-ops
          uri: http://shop-app:8081
          predicates:
            - Path=/ops/shop/actuator/**
          filters:
            - StripPrefix=2
```

This group route forwards all remaining paths under `/ops/shop/actuator/` to Actuator. **Use this only when the gateway enforces matching authentication/authorization and network access controls**, and the application exposes only approved endpoints. On public ingress, usually route only required health checks; keep metrics and module metadata on a separate monitoring/ops network.

### 5.2. `RewritePath` for Complex Prefix Mappings

`RewritePath` uses a regular expression to transform paths. For example, mapping public `/monitoring/shop/health` to `/actuator/health`:

```yaml
spring:
  cloud:
    gateway:
      routes:
        - id: shop-health-rewrite
          uri: http://shop-app:8081
          predicates:
            - Path=/monitoring/shop/**
          filters:
            - RewritePath=/monitoring/shop/?(?<segment>.*), /actuator/$\{segment}
```

In YAML, the `$` symbol in the replacement must be escaped according to the Gateway version's filter syntax/documentation; the official example uses `/$\{segment}`. Inspect route logs and live requests to verify rewrite output. For simple prefixes, `StripPrefix` is usually clearer and less error-prone than regex.

Gateway property names vary across versions and WebFlux/Web MVC variants. The examples above target Gateway Server WebFlux 4.3; do not copy verbatim to Gateway 5.x or Server MVC without checking documentation for the exact artifact.

## 6. Routing Through an Nginx Reverse Proxy

Nginx can terminate public HTTPS requests and proxy them to the internal management port. The example below permits only specific health and readiness paths:

```nginx
upstream shop_management {
    server shop-app:8081;
}

server {
    listen 443 ssl;
    server_name ops.example.com;

    # General health.
    location = /ops/shop/actuator/health {
        proxy_pass http://shop_management/actuator/health;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Prefix /ops/shop;
    }

    # Readiness/liveness groups.
    location ^~ /ops/shop/actuator/health/ {
        proxy_pass http://shop_management/actuator/health/;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Prefix /ops/shop;
    }

    # By default, do not route other Actuator endpoints from this virtual host.
    location ^~ /ops/shop/actuator/ {
        return 404;
    }
}
```

This is an illustrative configuration; production requires TLS certificates, access controls, network limits, rate limiting, and logging per organizational standards. If Prometheus scraping is needed, create a separate virtual host or location reachable only from the monitoring network, and route `/actuator/prometheus` behind appropriate authentication/allowlists.

An Nginx `proxy_pass` with a URI `/actuator/...` replaces the prefix matched in `location`. Check trailing slashes on both `location` and `proxy_pass` carefully: a mismatched trailing slash can alter the upstream path unexpectedly. Test with `curl` against both the public URL and internal upstream.

## 7. Forwarded Headers and External Prefixes

When a proxy terminates TLS or strips a prefix, the backend application may see only:

```text
scheme = http
host = shop-app:8081
path = /actuator/health
```

While the client actually called:

```text
scheme = https
host = ops.example.com
path = /ops/shop/actuator/health
```

Proxies can pass original request details via RFC 7239 `Forwarded` or common `X-Forwarded-Host`, `X-Forwarded-Proto`, `X-Forwarded-Port`, `X-Forwarded-For`, and `X-Forwarded-Prefix` headers.

With Spring Boot 3.5, forwarded-header handling can be configured using:

```yaml
server:
  forward-headers-strategy: framework
```

Common options:

| Value | Meaning |
| --- | --- |
| `NONE` | Do not process forwarded headers |
| `NATIVE` | Use the embedded web server's native support |
| `FRAMEWORK` | Use Spring Framework's forwarded header support (`ForwardedHeaderFilter` or equivalent transformer) |

`X-Forwarded-Prefix` support varies by web server and Spring Boot version. If the application generates URLs or redirects that need the public prefix, verify support for your version; the `framework` strategy may fit when native servers do not handle prefixes as needed. Newer Spring Boot versions add dedicated forwarded-prefix settings for native support.

Forwarded headers are trustworthy only when requests actually arrive from a trusted proxy. Edge proxies must **strip or overwrite** arbitrary forwarded headers sent by clients before attaching canonical values. If an application blindly trusts `X-Forwarded-Host` from the Internet, attackers can spoof hosts or schemes used in redirects and generated URLs.

## 8. Protecting Forwarded Headers and the Management Network

A secure configuration must answer clearly:

1. **Which proxies are trusted?** Only gateways/load balancers inside managed infrastructure may send effective forwarded headers.
2. **Can clients connect directly to the management port?** If not, firewalls/network policies must block direct paths.
3. **Which endpoints should be routed?** Expose only required IDs; avoid wildcards.
4. **Who is authorized to access them?** Enforce authentication/authorization at both gateway and application—never rely solely on obscure paths.
5. **Is internal TLS required?** If traffic traverses an untrusted network, enforce TLS/mTLS between proxy and upstream.
6. **Are management requests logged?** Log enough for auditing while avoiding credentials or sensitive payloads.

Never treat `X-Forwarded-For` as an authenticated identity. Header IP addresses are meaningful only when the proxy chain is trusted and properly configured. Authorization must rest on verified credentials/identities, not client-supplied headers alone.

## 9. Protecting Actuator with Spring Security

When Spring Security is present and the application defines no custom `SecurityFilterChain`, Spring Boot can auto-configure Actuator protection. Once you define a custom security chain, auto-configuration backs off; the application must define complete access rules itself.

The example below permits the health endpoint for probes while requiring role `OPS` for all other Actuator endpoints:

```java
package com.example.shop.security;

import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class ActuatorSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
        http.securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .anyRequest().hasRole("OPS"))
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

This example assumes the application already has an authentication provider/users or identity provider integration. `EndpointRequest` matches Actuator endpoints by endpoint ID and subpaths without hard-coding `/actuator/**`, which helps when the base path changes.

If the application uses a separate management port or multiple `SecurityFilterChain` beans, verify chain order and actual matchers. If health details must be protected, require an appropriate role instead of `permitAll()`. Health endpoints should expose only minimal information needed for probes.

## 10. Health Endpoints and Readiness Through a Gateway

Spring Boot Actuator Health supports check groups such as `liveness` and `readiness` when configured properly. Example:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,db
```

Commonly used endpoints:

```text
/actuator/health
/actuator/health/liveness
/actuator/health/readiness
```

Liveness reports whether the process is healthy enough to continue running; readiness reports whether the instance should receive business traffic. Do not put every external dependency into liveness checks if doing so could cause orchestrators to restart all instances simultaneously during a brief downstream outage.

Gateway routes for probe health endpoints must be designed deliberately. If a health endpoint is intended solely for Kubernetes kubelet inside the cluster, it usually does not belong on the public Internet. Kubelet can probe the management port directly over the internal network instead of routing through a public gateway.

## 11. How Should Prometheus and Module Metadata Be Routed?

`/actuator/prometheus` is typically scraped periodically by a Prometheus server. Let the scraper reach it over a private network or internal service discovery rather than exposing the endpoint on a user-facing gateway.

Example route dedicated to the monitoring network:

```yaml
spring:
  cloud:
    gateway:
      routes:
        - id: shop-prometheus-internal
          uri: http://shop-app:8081
          predicates:
            - Path=/monitoring/shop/actuator/prometheus
          filters:
            - StripPrefix=2
```

After `StripPrefix=2`, upstream receives `/actuator/prometheus`. The route must be guarded by network policy/allowlists and optionally authentication if scraping infrastructure supports it. The Prometheus registry dependency must be present; otherwise the `prometheus` endpoint is unavailable.

Spring Modulith Insight can provide the `modulith` endpoint at **`/actuator/modulith`** (assuming the default base path) to read module metadata of the running build. Route this endpoint only to operations/architecture audit teams with proper permissions. It can reveal packages, module names, and dependency relationships; it should not be public by default.

## 12. Discovery Page and Path Mapping Issues

Actuator includes a discovery page listing endpoint links under the management base path. When a proxy strips a prefix, links on the discovery page may require properly handled forwarded prefixes to point back to public URLs. If the discovery page is unneeded, disable it:

```yaml
management:
  endpoints:
    web:
      discovery:
        enabled: false
```

Some applications expose only required endpoints and disable the discovery page to reduce public metadata. This does not replace authentication or network restrictions.

If using `management.endpoints.web.path-mapping`, e.g., mapping `health` to `/healthcheck`, proxy routes must forward to the exact internal path. Public `/ops/shop/health` may need to rewrite to `/healthcheck` rather than `/actuator/health`. Always test against the **final path after filters**.

## 13. Testing Routing Layer by Layer

Do not test only the public URL; verify upstream behavior and access policies as well:

| Layer | Check | Expected Result |
| --- | --- | --- |
| Internal application | `curl http://shop-app:8081/actuator/health` | `200` and appropriate health status |
| Management port | Attempt from an unauthorized network | Connection blocked/unreachable |
| Gateway route | Call `/ops/shop/actuator/health` | Forwarded to exact upstream path |
| Path rewrite | Check upstream access logs | Request path is `/actuator/health` |
| Authentication | Call ops endpoint without credentials | `401` or `403` per policy |
| Endpoint exposure | Call an unexposed endpoint | `404` or not routed |
| Forwarded headers | Check host/scheme/prefix in redirects/links if any | Reflects trusted proxy's public URL |
| Monitoring route | Scrape Prometheus from monitoring network | Only authorized scrapers succeed |

Example testing the public URL:

```bash
curl -i https://ops.example.com/ops/shop/actuator/health
```

Testing upstream inside the internal network:

```bash
curl -i http://shop-app:8081/actuator/health
```

If the endpoint requires Basic authentication in a test environment:

```bash
curl -i -u ops-user:REDACTED \
  https://ops.example.com/ops/shop/actuator/metrics
```

Never record real passwords in shell history or CI logs. Use a secret manager and appropriate credential injection for automated testing.

## 14. Common Troubleshooting Scenarios

| Symptom | Possible Cause | Check / Fix |
| --- | --- | --- |
| `404` on public URL while upstream returns `200` | Gateway predicate mismatch or wrong `StripPrefix`/`RewritePath` | Check route matching and path after filters |
| `404` on both upstream and gateway | Wrong base path, context path, management base path, or endpoint not exposed | Read Actuator config and test endpoint internally |
| `401` | Missing/invalid credentials | Check authentication at gateway and app |
| `403` | Valid identity lacks permission or IP not allowlisted | Check roles/authorization/network policies |
| `502` or `503` | Gateway cannot reach upstream or management port not listening | Check DNS, port, bind address, and app health |
| Redirect uses `http` instead of `https` | Forwarded proto ignored or proxy omits header | Configure forwarded header strategy and proxy headers |
| Discovery links drop `/ops/shop` | `X-Forwarded-Prefix` missing or unsupported | Check forwarded prefix support per Boot/web server version |
| Health is public, yet metrics are public too | Wildcard route or overly broad exposure | Narrow endpoint routes and exposure; add auth/network policy |
| Gateway routes to `localhost:8081` and fails | `localhost` refers to the gateway container, not the app container | Use the right upstream service DNS/IP |
| Prometheus fails to scrape | Endpoint unexposed, missing registry, or wrong route/network | Check dependencies, internal `/actuator/prometheus`, and scraper network |
| `modulith` returns `404` | Missing Insight/Actuator integration or endpoint unexposed | Check dependencies and endpoint ID for your version |

Distinguish **route**, **upstream**, **exposure**, and **authorization** failures. Widening exposure with wildcards to fix a `404` can turn a routing mistake into a security vulnerability.

## 15. Practice Exercise: Exposing Actuator Through an Internal Gateway

**Scenario:** `shop-app` serves APIs on port `8080` and management on port `8081`. A gateway provides a public health URL for the load balancer and a Prometheus route restricted to the monitoring network.

| Step | Action | Completion Criteria |
| --- | --- | --- |
| 1 | Configure a separate management port | Actuator serves at `shop-app:8081` |
| 2 | Expose only `health`, `prometheus`, `modulith` as needed | No wildcard enabled |
| 3 | Test health directly from the internal network | Upstream returns valid output |
| 4 | Create a public Gateway health route with `StripPrefix=2` | Public path maps accurately to `/actuator/health` |
| 5 | Create the Prometheus route on the private network | Only monitoring scrapers can reach it |
| 6 | Add Spring Security for Actuator | Ops endpoints require appropriate roles |
| 7 | Configure forwarded headers if app generates public URLs | Host/scheme/prefix are accurate |
| 8 | Test invalid paths and unexposed endpoints | Other endpoints are not leaked |
| 9 | Attempt direct access to the management port from external networks | Blocked by network policy |
| 10 | Cross-check the `modulith` endpoint with the module graph | Metadata accurately reflects the running app build |

### 15.1. Self-Check Questions

1. **Which endpoint does Actuator expose over HTTP by default?** Usually only `health`; other endpoints require exposure configuration.
2. **What does public path `/ops/shop/actuator/health` become after `StripPrefix=2`?** `/actuator/health`.
3. **Why is separating the management port insufficient to secure Actuator?** Because the port can still be reached directly if the network is unrestricted and endpoints lack authorization.
4. **What is `X-Forwarded-Prefix` used for?** Indicates the external prefix stripped by a proxy before forwarding upstream, useful when the app builds URLs or redirects.
5. **Why trust forwarded headers only from trusted proxies?** Clients can forge headers to spoof the host, scheme, or source address seen by the application.
6. **Should `/actuator/**` be routed publicly?** Not by default; route only needed endpoints behind appropriate networks and security policies.
7. **When a Gateway returns `404`, what should you check first?** Predicates, rewrite/strip filters, upstream paths, base paths, and endpoint exposure.
8. **How does the `modulith` endpoint help operations?** It exposes module metadata of the running build to cross-check against the module graph and architectural design.

## 16. Key Takeaways

Routing Actuator behind gateways or reverse proxies requires distinguishing **public path**, **rewritten path**, **upstream path**, **management base path**, and **context path**. By default, Spring Boot uses `/actuator/{id}` and exposes only `health` over HTTP; `management.endpoints.web.base-path`, `management.server.port`, and `management.server.base-path` can alter the actual paths.

Spring Cloud Gateway provides `StripPrefix` and `RewritePath` to map public URLs to internal endpoints. Nginx can proxy allowlisted locations to the management port. When a proxy terminates TLS or strips prefixes, headers like `X-Forwarded-Proto`, `X-Forwarded-Host`, and `X-Forwarded-Prefix` must be forwarded cleanly and trusted only from verified proxies.

Expose and route only needed endpoints; enforce authentication/authorization at the application, restrict the management network, and test both public URLs and upstreams. In particular, keep `/actuator/prometheus` and module metadata inside appropriate monitoring/ops networks. This lets you operate Spring Modulith via Actuator while keeping the application's management surface controlled.

### References

- [Spring Boot — Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html): base path, management port, address, and exposure.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint access, security, and exposure.
- [Spring Boot 3.5 — Running Behind a Front-end Proxy Server](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html): forwarded headers and `server.forward-headers-strategy`.
- [Spring Cloud Gateway 4.3 — `StripPrefix` Filter](https://docs.spring.io/spring-cloud-gateway/reference/4.3/spring-cloud-gateway-server-webflux/gatewayfilter-factories/stripprefix-factory.html): stripping path segments before proxying.
- [Spring Cloud Gateway 4.3 — `RewritePath` Filter](https://docs.spring.io/spring-cloud-gateway/reference/4.3/spring-cloud-gateway-server-webflux/gatewayfilter-factories/rewritepath-factory.html): rewriting paths using regular expressions.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability and Actuator integration.
