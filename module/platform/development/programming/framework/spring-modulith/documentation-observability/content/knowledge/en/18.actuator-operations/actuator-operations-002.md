# Exposing Endpoints per Environment

Spring Boot Actuator provides endpoints to check application health, read metrics, inspect runtime configuration, and observe module structure. However, **an endpoint existing in the application does not mean it is automatically open over HTTP**. You need to decide which endpoints are exposed in each environment, who is allowed to access them, and which network port they listen on.

In a **Spring Modulith** application, the `/actuator/modulith` endpoint can provide the application module structure and detected dependencies. The `health`, `metrics`, and `prometheus` endpoints support operations; tracing exporters and backends form a separate pipeline. Therefore, exposure configuration must balance observability against how much internal information is made public.

This lesson belongs to the **Actuator and Operations** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module guides you through using Spring Modulith to generate documentation for application module boundaries and observe interactions between parts of a Spring Boot application via module graphs, Actuator, event metrics, tracing, and context propagation.

> The main examples in this lesson are based on Spring Boot 4.2 and Spring Modulith 2.2. Basic properties may differ on older Spring Boot lines; in particular, the endpoint access model and Spring Security packages change across major versions. Verify against your project's exact BOM before copying configuration.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish between an endpoint being **registered**, **permitted for access**, and **exposed over HTTP/JMX**.
2. Use `management.endpoints.web.exposure.include` and `exclude` to select endpoints per environment.
3. Organize shared and profile-specific configurations for local, staging, and production.
4. Understand `management.endpoints.access.default`, `management.endpoint.<id>.access`, and `max-permitted`.
5. Secure endpoints with Spring Security, a dedicated management port, and internal networks.
6. Restrict returned health, `env`, and `configprops` details.
7. Properly expose the Spring Modulith `modulith` endpoint and understand the data it provides.
8. Verify configuration using the Actuator discovery page, HTTP status codes, and `curl` commands.
9. Diagnose 404, 401, 403 errors and cases where an endpoint is missing from the application context.

## 2. An Available Endpoint Is Not Automatically Exposed

Spring Boot Actuator provides endpoints such as:

| Endpoint ID | Purpose | Operational Notes |
| --- | --- | --- |
| `health` | Application status and health contributors | May contain database, disk, or broker details if enabled |
| `info` | Application metadata provided by configuration | Only include information suitable for disclosure |
| `metrics` | Discover and read meters in the application | May reveal metric names, tags, and internal structure |
| `prometheus` | Export metrics for Prometheus scraping | Requires the Micrometer Prometheus registry |
| `loggers` | Read and change log levels at runtime | Includes write operations; restrict permissions |
| `env` | View environment properties | May contain sensitive data; values are sanitized by default |
| `configprops` | View bound configuration properties | May reveal configuration structure |
| `beans` | List of Spring beans | Reveals application components and structure |
| `conditions` | Auto-configuration condition evaluation results | Useful for local debugging |
| `mappings` | Request mappings | May reveal internal APIs |
| `threaddump` | Thread dump | Large and sensitive payload under load |
| `heapdump` | Download a heap dump | Can be very large and contain sensitive in-memory data |
| `shutdown` | Shut down the application via endpoint | Disabled by default; do not enable without explicit need |
| `modulith` | Application module structure and dependencies | Requires Spring Modulith Actuator support |

An endpoint can only be used when **access is permitted** and the endpoint is **exposed over the corresponding technology**. Over HTTP, endpoint IDs are typically mapped under the `/actuator` prefix—for example, `health` becomes `/actuator/health`.

### 2.1. Three Layers to Check

~~~mermaid
flowchart TD
    A["Endpoint created/auto-configured?"] --> B{"Is access permitted?"}
    B -->|"No"| X["Endpoint unavailable<br/>may be excluded from ApplicationContext"]
    B -->|"Yes"| C{"Exposed over HTTP/JMX?"}
    C -->|"No"| Y["No route over that transport"]
    C -->|"Yes"| D{"Allowed by Network and Security?"}
    D -->|"No"| Z["Connection blocked / 401 / 403"]
    D -->|"Yes"| E["Client accesses endpoint"]
~~~

The three layers have distinct meanings:

1. **Endpoint availability/access:** whether the endpoint is created and permitted to execute operations.
2. **Exposure:** whether the endpoint is opened over HTTP or JMX.
3. **Network/security:** whether the client can reach the port and pass authentication/authorization.

Changing `include` alone cannot replace an access policy or Spring Security.

## 3. Default Exposure and include/exclude

According to the Spring Boot 4.2 documentation, only the `health` endpoint is exposed by default over **HTTP and JMX**. This is why calling `/actuator/metrics` or `/actuator/modulith` can return 404 even when the application already includes Actuator.

Two primary properties for HTTP:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include:
          - health
          - info
          - metrics
          - prometheus
        exclude:
          - env
          - beans
~~~

- `include` lists endpoint IDs to expose.
- `exclude` lists endpoint IDs to omit from exposure.
- **`exclude` takes precedence over `include`**. If an ID appears in both lists, the endpoint is excluded.
- `*` can be used to select all, but in YAML it must be quoted.

Example:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
        exclude:
          - env
          - beans
          - shutdown
~~~

This configuration opens a wide range of endpoints and only excludes a few IDs. It is better suited for an isolated lab and should not be used as the default for production.

### 3.1. HTTP and JMX Are Two Independent Exposures

HTTP configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

JMX configuration:

~~~yaml
management:
  endpoints:
    jmx:
      exposure:
        include: "health,info"
~~~

Exposing `prometheus` over HTTP does not automatically expose it over JMX, and vice versa. Choose the transport your monitoring system actually uses.

### 3.2. Endpoints Must Have Their Required Dependencies

An endpoint may fail to appear on the discovery page due to a missing dependency or unmet auto-configuration conditions.

For example:

- `prometheus` requires `micrometer-registry-prometheus`.
- `modulith` requires `spring-modulith-actuator` or an appropriate composite starter.
- `heapdump` depends on the web application/JVM type and endpoint support.
- `shutdown` is disabled by default.

With Spring Modulith 2.2, a convenient way to get Actuator support and observability is the `spring-modulith-starter-insight` starter:

~~~gradle
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

This starter brings Actuator and Modulith observability support into the application; exporters/tracers and registries for your monitoring system may still require separate dependencies.

If you only need the module endpoint, you can use `spring-modulith-actuator` alongside `spring-boot-starter-actuator` per the documentation for your version. When the dependency is present, the endpoint ID is `modulith` and the default URL is `/actuator/modulith`.

## 4. Access Levels in Spring Boot 4.2

Spring Boot 4.2 has a dedicated **endpoint access** model. The global default access property is:

`management.endpoints.access.default`

Possible access values are:

| Value | Meaning |
| --- | --- |
| `none` | Endpoint is not permitted to operate |
| `read-only` | Only read operations are permitted |
| `unrestricted` | All operations provided by the endpoint are permitted |

Opt-in example: deny all by default, allowing read-only access only for `health`, `info`, and `modulith`:

~~~yaml
management:
  endpoints:
    access:
      default: none
  endpoint:
    health:
      access: read-only
    info:
      access: read-only
    modulith:
      access: read-only
~~~

You can set per-endpoint access with `management.endpoint.<id>.access`. Endpoints not permitted for access are omitted from the application context. If the goal is merely to change the exposed transport, use `include`/`exclude` rather than changing access.

### 4.1. Maximum Access Limit

`management.endpoints.access.max-permitted` sets the maximum permitted access level across the entire application. This property takes precedence over default access or per-endpoint access.

Example allowing read-only at most:

~~~yaml
management:
  endpoints:
    access:
      default: unrestricted
      max-permitted: read-only
~~~

Even if an endpoint is configured as `unrestricted`, the `max-permitted: read-only` cap still blocks write/delete operations. This is a useful guardrail to ensure a profile does not accidentally enable state-mutating operations.

**Distinction:** access level does not expose an endpoint by itself. The endpoint must still be listed in `management.endpoints.web.exposure.include` or the corresponding JMX list.

## 5. Environment-Specific Configuration with Spring Profiles

A manageable structure is to place common settings in `application.yml`, then override the exposure list per profile:

~~~text
src/main/resources/
├── application.yml
├── application-local.yml
├── application-staging.yml
└── application-prod.yml
~~~

In Spring Boot, when a list-type property is redeclared in a higher-precedence profile, the list in that configuration source **replaces the previous list** rather than appending to it. Therefore, each profile in the examples below re-lists `health` if that endpoint is still needed.

Profiles are activated via the `SPRING_PROFILES_ACTIVE` environment variable or application launch arguments. For example:

~~~bash
java -jar shop-modulith.jar --spring.profiles.active=local
~~~

### 5.1. Common Configuration: Expose Health Only

`application.yml`:

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include:
          - health
  endpoint:
    health:
      show-details: never
      show-components: never
~~~

This is a safe baseline for environments without a specific profile. Only `health` is exposed; details and component lists are hidden.

### 5.2. Local Development: Expose Debugging Endpoints

`application-local.yml`:

~~~yaml
management:
  endpoints:
    access:
      default: unrestricted
    web:
      exposure:
        include:
          - health
          - info
          - metrics
          - prometheus
          - loggers
          - beans
          - conditions
          - mappings
          - modulith
        exclude:
          - shutdown
  endpoint:
    shutdown:
      access: none
    health:
      show-details: always
      show-components: always
~~~

Local environments can expose extra endpoints to debug beans, conditions, mappings, loggers, and the module graph. This configuration should only be used on developer machines or isolated environments—never expose the management port to the Internet.

If a local app holds real data or runs on a shared network, apply Spring Security and expose only the endpoints needed. Using the `local` profile does not automatically guarantee the server is reachable only from localhost.

### 5.3. Staging: Open Only Endpoints Needed for Testing/Operations

`application-staging.yml`:

~~~yaml
management:
  endpoints:
    access:
      default: none
      max-permitted: read-only
    web:
      exposure:
        include:
          - health
          - info
          - metrics
          - prometheus
          - modulith
  endpoint:
    health:
      access: read-only
      show-details: when-authorized
      roles:
        - OPS
    info:
      access: read-only
    metrics:
      access: read-only
    prometheus:
      access: read-only
    modulith:
      access: read-only
~~~

Staging opens endpoints needed for health checks, metrics scraping, and module structure inspection. Every endpoint is restricted to `read-only`; all other endpoints have no access by default.

If viewing the module graph in staging is unnecessary, remove `modulith` from the list. This endpoint can reveal module names, base packages, and internal dependencies.

### 5.4. Production: Minimal Exposure and Separate Management Port

`application-prod.yml`:

~~~yaml
management:
  server:
    port: 8081

  endpoints:
    access:
      default: none
      max-permitted: read-only
    web:
      base-path: /manage
      exposure:
        include:
          - health
          - info
          - prometheus
      discovery:
        enabled: false

  endpoint:
    health:
      access: read-only
      show-details: when-authorized
      roles:
        - OPS
    info:
      access: read-only
    prometheus:
      access: read-only
~~~

In this configuration:

- The HTTP management server listens on a separate port, `8081`.
- The endpoint prefix changes from `/actuator` to `/manage`.
- Only `health`, `info`, and `prometheus` are exposed.
- Remaining endpoints are blocked by default access.
- The discovery page is disabled so endpoint links are not advertised.

For example, the health URL is `http://host:8081/manage/health` and Prometheus scrapes `http://host:8081/manage/prometheus`.

If operations needs the module graph in production, add `modulith` to the exposure list with `read-only` access, and protect the endpoint via an internal network and Spring Security. Do not expose this endpoint publicly just for convenience in viewing diagrams.

### 5.5. Profile Selection Does Not Replace Network Controls

Spring Profiles help select configuration, but profiles are not a security boundary. Verify the active profile at runtime, higher-precedence configuration sources (environment variables, command-line args, config server), and deployment manifests.

Never put passwords or tokens in committed profile files. Use a secret store or environment variables and configure authentication separately.

## 6. Securing Endpoints with Spring Security

Exposure only creates a route for an endpoint; it does not authenticate callers. If Spring Security is on the classpath and no custom `SecurityFilterChain` is defined, Spring Boot auto-configuration protects Actuator endpoints except `health` according to default rules.

If the application defines a `SecurityFilterChain` bean itself, Spring Boot's security auto-configuration **backs off completely**. The application must then explicitly declare rules for Actuator and all other routes.

### 6.1. Restricting Actuator Access to the OPS Role

Spring Boot 4.2, Spring MVC/Servlet example:

~~~java
package com.example.shop.config;

import org.springframework.boot.security.autoconfigure.actuate.web.servlet.EndpointRequest;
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
        http.securityMatcher(EndpointRequest.toAnyEndpoint());
        http.authorizeHttpRequests(authorize ->
                authorize.anyRequest().hasRole("OPS"));
        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize ->
                authorize.anyRequest().authenticated());
        http.formLogin(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This example partitions two filter chains: the first applies only to Actuator, and the second protects the rest of the application. A real system should add appropriate user/role providers, authentication mechanisms, CSRF policies, and business access rules.

With Spring Boot 3.x, the package for `EndpointRequest` is typically `org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest`. Do not copy Boot 4.x imports into Boot 3.x without checking the API.

### 6.2. Opening Only the Health Endpoint for Probes

If a load balancer or orchestrator needs an unauthenticated health check, you can create a separate rule for the `health` endpoint while keeping other endpoints restricted to the `OPS` role. Use `EndpointRequest.to("health")` to match the endpoint rather than hard-coding path strings that break when changing the base path.

Do not open all of Actuator just because the health check requires anonymous access.

### 6.3. CSRF with Endpoints Supporting Write Operations

Spring Security enables CSRF protection by default. Endpoints with POST/PUT/DELETE operations such as `loggers` or `shutdown` may return 403 when a CSRF token is missing under default security settings.

Do not disable CSRF application-wide just to make an operational endpoint work. If changing log levels is needed, design `OPS` permissions and dedicated CSRF rules for that endpoint; better yet, restrict exposure and write permissions to actual needs.

## 7. Managing the Management Port and Base Path

### 7.1. Using a Separate Port

`management.server.port` allows Actuator to run on a different port from the application:

~~~yaml
server:
  port: 8080

management:
  server:
    port: 8081
~~~

Then:

- Business APIs: `http://localhost:8080`.
- Actuator: `http://localhost:8081/actuator`.

You can restrict the bind address using `management.server.address` when the management port differs from the application port. For example, `127.0.0.1` only allows clients in the same network namespace/host to access loopback; Prometheus running in another container or host will not be able to connect to the application container's loopback.

If Prometheus or platform monitoring runs on another machine/container, bind to an appropriate internal interface and restrict access with firewalls, Kubernetes NetworkPolicy, service mesh, or private ingress. **A separate port does not provide authentication or encryption.**

### 7.2. Changing the Base Path

`management.endpoints.web.base-path` overrides the default prefix:

~~~yaml
management:
  endpoints:
    web:
      base-path: /manage
~~~

The path `/actuator/health` changes to `/manage/health`. When the management server uses a separate port, the path is relative to the management server context; if on the same port, it relates to the servlet context path or WebFlux base path.

Changing the base path is not a security measure. Do not rely on obscure URLs to protect endpoints.

### 7.3. Disabling HTTP Actuator Completely

If the application is managed solely via JMX or another channel and does not need HTTP endpoints, you can use:

~~~yaml
management:
  server:
    port: -1
~~~

Or exclude all web exposure:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        exclude: "*"
~~~

Both approaches affect HTTP exposure; JMX has its own configuration. Verify that the monitoring stack no longer depends on HTTP Actuator before disabling it.

## 8. Controlling Sensitive Information

Some endpoints can reveal deep internal details about the application:

- `env` and `configprops` can expose property names and configuration structure.
- `beans`, `conditions`, and `mappings` can reveal internal components and APIs.
- `heapdump` can contain in-memory objects, payloads, and live data.
- `threaddump` can reveal thread names, classes, stacks, and operational details.
- `modulith` can reveal base packages, module names, and dependency relationships.

### 8.1. Sanitizing `env` and `configprops` Values

By default, Spring Boot sanitizes `env` and `configprops` values to `******`. For endpoints supporting sanitization, `show-values` can be:

| Value | Behavior |
| --- | --- |
| `never` | Always mask values |
| `always` | Show to everyone unless a `SanitizingFunction` applies |
| `when-authorized` | Show only to authenticated/authorized users matching roles |

Example allowing only the `ADMIN` role to view unsanitized `env` values:

~~~yaml
management:
  endpoint:
    env:
      show-values: when-authorized
      roles:
        - ADMIN
~~~

This is not a reason to expose `env` publicly. Sanitization is a data-protection layer, while exposure and authorization still must be configured separately.

### 8.2. Restricting Health Details

In production, it is generally best to use:

~~~yaml
management:
  endpoint:
    health:
      show-details: when-authorized
      show-components: when-authorized
      roles:
        - OPS
~~~

By default, `show-details` and `show-components` are `never`. Enable `always` only in labs or controlled environments, since contributor details can reveal internal dependencies and system state.

### 8.3. Do Not Put Secrets in `info`

The `info` endpoint displays metadata provided by the application. You can include build info, git commit, or version; never place passwords, tokens, internal hostnames, connection strings, or personal data in `info` just for debugging convenience.

## 9. Exposing the Spring Modulith Endpoint

Spring Modulith can expose module architecture via the Actuator endpoint ID `modulith`. With Spring Modulith 2.2, `spring-modulith-starter-insight` is a convenient choice because it includes Actuator and observability support.

Example configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include:
          - health
          - modulith
  endpoint:
    modulith:
      access: read-only
~~~

When accessing `GET /actuator/modulith`, the JSON response can contain:

| Field | Meaning |
| --- | --- |
| Top-level key | Technical name of the application module |
| `displayName` | Display name |
| `basePackage` | Base package of the module |
| `parent` / `nested` | Nested module information if present |
| `dependencies[]` | Outgoing dependencies from the module |
| `dependencies[].target` | Target module |
| `dependencies[].types[]` | Dependency types such as `DEFAULT`, `USES_COMPONENT`, or `EVENT_LISTENER` |

This endpoint is a **snapshot of the module structure recognized from code**. It is not a trace history, does not count how many times a module was called, and does not indicate whether a listener processed an event successfully.

### 9.1. Combining `modulith` with Metrics and Tracing

| Operational Question | Recommended Source |
| --- | --- |
| Which modules exist and how do they depend on each other? | `/actuator/modulith` |
| How many events have been published? | `module.events.published` via `/actuator/metrics` or Prometheus |
| Which modules did a specific request pass through? | Module entry spans in the tracing backend |
| Did a listener complete or retry? | Event Publication Registry and logs |
| Is the application ready to receive traffic? | `/actuator/health` and health probes |

Exposing the `modulith` endpoint does not automatically enable a tracing exporter. To collect traces, add instrumentation, Micrometer Tracing/OpenTelemetry or Brave, and an appropriate exporter.

## 10. Verifying the Running Configuration

### 10.1. Confirming the Active Profile

Launch with the desired profile:

~~~bash
java -jar shop-modulith.jar --spring.profiles.active=staging
~~~

Or use an environment variable:

~~~bash
SPRING_PROFILES_ACTIVE=prod
~~~

In container environments, profile settings are often passed via deployment manifests or environment variables. Verify that the runtime receives the right profile; a profile file existing on disk does not mean it is active.

### 10.2. Checking the Discovery Page

With default settings, call:

~~~bash
curl -i http://localhost:8080/actuator
~~~

The discovery page lists links to exposed endpoints. If `management.endpoints.web.discovery.enabled=false`, the discovery page is disabled while individual endpoints can still work.

### 10.3. Checking Specific Endpoints

~~~bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/info
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/prometheus
curl -i http://localhost:8080/actuator/modulith
~~~

If using a separate management port and `/manage` base path, replace the URL with `http://localhost:8081/manage/...`. When an endpoint requires authentication, obtain credentials from your secret manager or environment auth mechanism; never record real passwords in shell history or documentation.

### 10.4. Interpreting HTTP Status Codes

| Result | Common Meaning | What to Check |
| --- | --- | --- |
| `200 OK` | Endpoint routed and request accepted | Verify payload matches expected profile/data |
| `401 Unauthorized` | Unauthenticated or invalid credentials | Authentication provider, token/basic auth |
| `403 Forbidden` | Reached security layer but lacks permission, or CSRF blocked the operation | Roles, filter chain, CSRF token |
| `404 Not Found` | Wrong port/path, endpoint not exposed, missing dependency, or endpoint access set to `none` | Discovery page, include/exclude, access property, dependencies |
| Connection refused / timeout | Cannot reach the management server | Port, bind address, firewall, container network |
| `503 Service Unavailable` from health | Health status reports application/dependency not ready | Health contributors and reason for `DOWN` status |

A `404` response alone is not enough to conclude an endpoint is not installed; check dependencies, access, exposure, and management base path as well.

## 11. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `include: "*"` without quotes | YAML parses incorrectly or config behaves unexpectedly | Use `"*"` |
| Treating `exclude` as a suggestion | Endpoints in `exclude` are still removed even if listed in `include` | Remember `exclude` takes precedence |
| Confusing HTTP exposure with JMX exposure | Monitoring via JMX cannot see expected endpoints | Configure the right `web` or `jmx` group |
| Changing `include` while ignoring endpoint access | Endpoint may not be created because access is `none` | Check `management.endpoints.access.*` |
| Using custom `SecurityFilterChain` and forgetting Actuator | Security auto-config backs off; endpoints may lack rules | Create separate chains for Actuator and application |
| Exposing `env`/`configprops` to debug production | Reveals configuration structure | Keep restricted; use `show-values` and proper roles |
| Exposing `heapdump` on a public network | Risk of leaking sensitive data and heavy load | Do not expose, or restrict to internal admin channels |
| Exposing `modulith` publicly | Reveals module names, packages, and dependencies | Restrict network, auth, and exposure |
| Opening a separate port without network restrictions | Any client reaching the port can still probe endpoints | Apply Firewall/NetworkPolicy and Security |
| Running the `local` profile in production | Opens numerous debugging endpoints | Verify `SPRING_PROFILES_ACTIVE` and config precedence |

## 12. Process for Designing Per-Environment Exposure

When adding a new endpoint, go through these steps in order:

1. **Identify the question to answer:** health check, metrics scraping, module graph inspection, or configuration debugging?
2. **Identify the client:** kubelet, Prometheus, operator, developer, or internal dashboard?
3. **Select the endpoint ID:** add only the exact IDs needed.
4. **Select the transport:** HTTP, JMX, or both if justified.
5. **Set the access level:** default to `none`, then opt in `read-only` for endpoints that must be read.
6. **Set per-profile exposure:** local/staging/prod each have their own list.
7. **Secure network and authentication:** separate management port, internal network, Spring Security.
8. **Control the payload:** health details, `env`/`configprops` sanitization, Modulith information.
9. **Verify at runtime:** active profile, discovery page, HTTP status codes, payloads, and logs.
10. **Track changes:** whenever adding endpoints or changing dependencies, update the policy and re-verify.

### 12.1. Pre-Production Deployment Checklist

- [ ] Only genuinely needed endpoints are exposed.
- [ ] `include` does not use a wildcard unless explicitly required.
- [ ] `exclude` is reviewed and enforces intended precedence.
- [ ] Endpoint default access and `max-permitted` are appropriate.
- [ ] State-mutating endpoints are restricted or disabled.
- [ ] Health details are hidden from unauthorized users.
- [ ] `env` and `configprops` do not expose secrets.
- [ ] The Actuator port is reachable only from management/monitoring networks.
- [ ] `SecurityFilterChain` covers both Actuator and application routes.
- [ ] The active profile is verified at runtime.
- [ ] Prometheus and Modulith endpoints have their required dependencies.
- [ ] The discovery page is enabled/disabled as required.
- [ ] Tested unauthenticated requests, unauthorized user roles, and valid monitoring clients.

## 13. Practice Exercises

### Exercise 1 — Create Three Profiles

Create `application.yml`, `application-local.yml`, `application-staging.yml`, and `application-prod.yml` following the examples above. Run each profile and record which endpoints appear on the discovery page.

### Exercise 2 — Test include/exclude

Expose `health,info,metrics,prometheus,modulith`, then add `exclude: modulith`. Verify why `/actuator/modulith` is no longer reachable even though its ID remains in `include`.

### Exercise 3 — Distinguish Access from Exposure

Set `management.endpoints.web.exposure.include: health,info,modulith`, but `management.endpoints.access.default: none`. Then opt in `read-only` for `health` and `modulith`. Observe which endpoints are available and explain the two configuration layers.

### Exercise 4 — Secure with the OPS Role

Create a `SecurityFilterChain` for Actuator using `EndpointRequest.toAnyEndpoint()`, requiring role `OPS`. Call the endpoint with an unauthenticated user, a user without the role, and an `OPS` user. Record the HTTP status for each case.

### Exercise 5 — Configure a Separate Management Port

Move Actuator to port `8081` with base path `/manage`. Verify business APIs stay on port `8080`, Actuator is on port `8081`, and try accessing it from another container to understand the impact of bind addresses and networking.

### Exercise 6 — Expose the Modulith Endpoint

Add the Spring Modulith Insight starter, expose `modulith` in local/staging, and call `/actuator/modulith`. Inspect module keys, `basePackage`, and dependencies; then remove `modulith` from the production profile and explain the operational rationale.

### Exercise 7 — Test Sensitive Information Controls

Test `env.show-values` set to `never`, `when-authorized`, and `always` in a lab environment. Test with a regular user and an `OPS` user; do not use real secrets. Restore `never` after the exercise.

## 14. Review Questions

1. When is an Actuator endpoint considered available?
2. Which endpoint is included in Spring Boot's default HTTP exposure?
3. How do `include` and `exclude` differ?
4. Why does `exclude` override `include`?
5. Why must a wildcard in YAML be enclosed in quotes?
6. Are HTTP exposure and JMX exposure automatically linked?
7. How do `management.endpoints.access.default` and `management.endpoint.<id>.access` differ?
8. What effect does `max-permitted: read-only` have?
9. Why does a custom `SecurityFilterChain` cause Spring Boot security auto-configuration to back off?
10. Which aspects do `management.server.port` and `management.endpoints.web.base-path` control?
11. Why doesn't a separate port replace a firewall or authentication?
12. How does `show-values: when-authorized` protect `env`?
13. What types of information can the Spring Modulith endpoint reveal?
14. Why are the `module graph`, event metrics, and tracing distinct observability sources?
15. How can you distinguish a 404 caused by exposure from a 401/403 caused by security?

## 15. Key Takeaways

**Exposing endpoints per environment is a decision about operational accessibility.** Separate endpoint access, exposure transport (HTTP/JMX), and network/security into distinct layers. Spring Boot exposes only `health` by default; `include` selects endpoints, while `exclude` removes them and takes higher precedence. Spring Boot 4.2 also lets you configure default access, per-endpoint access, and a maximum permitted limit.

Use Spring Profiles so local has full debugging tools, staging has endpoints for testing, and production opens only what monitoring truly requires. Combine a separate management port, firewalls/NetworkPolicy, Spring Security, and sanitization to control data exposure.

With Spring Modulith, the `modulith` endpoint provides module structure and dependencies; `metrics`/`prometheus` provides aggregate figures; the tracing backend provides individual execution paths. Never use one endpoint to infer data it was not designed to answer.

### Official References

- [Spring Boot 4.2 — Actuator Endpoints: access, exposure, security, and sanitization](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
- [Spring Boot — Monitoring and Management Over HTTP: management port and base path](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html).
- [Spring Boot — Common Application Properties: management endpoint properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html).
- [Spring Boot — Profiles and externalized configuration](https://docs.spring.io/spring-boot/reference/features/profiles.html).
- [Spring Modulith 2.2 — Production-ready Features: Application Module Actuator](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Security — Servlet Architecture and SecurityFilterChain](https://docs.spring.io/spring-security/reference/servlet/architecture.html).
