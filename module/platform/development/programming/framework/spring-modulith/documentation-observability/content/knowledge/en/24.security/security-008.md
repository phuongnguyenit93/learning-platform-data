# Restricting Actuator read permissions

## Learning objectives

In the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, Spring Modulith helps describe application module boundaries and observe interactions between parts of a Spring Boot application. Actuator provides administrative endpoints to inspect health, metrics, configuration, and runtime state. These endpoints can reveal internal information or allow changing application behavior, so read and operational permissions must be restricted by role.

After this lesson, you will be able to:

1. Distinguish endpoint access, exposure, authentication, authorization, and network restriction.
2. Use the `none`, `read-only`, and `unrestricted` access levels of Spring Boot 4.2.
3. Configure `management.endpoints.access.default` and `management.endpoints.access.max-permitted`.
4. Expose only the Actuator endpoints needed for health checks, metrics, and monitoring.
5. Protect HTTP Actuator endpoints using Spring Security and dedicated roles for operations teams.
6. Understand the impact of a custom `SecurityFilterChain` on Spring Boot auto-configuration.
7. Protect sensitive information from `env`, `configprops`, `health`, `heapdump`, and diagnostic endpoints.
8. Separate the management port, restrict network access, and configure JMX appropriately.
9. Verify permissions using HTTP requests and automated tests.
10. Combine Actuator security with Spring Modulith's module graph, metrics, and tracing.

**Context:** The module graph shows application module structure; Actuator provides runtime information; metrics and tracing help observe performance, errors, and interactions between modules. Securing Actuator ensures operational data reaches only authorized people and systems.

> **Version scope:** The properties `management.endpoint.<id>.access`, `management.endpoints.access.default`, and `management.endpoints.access.max-permitted` are illustrated per Spring Boot 4.2. Older Spring Boot lines may not support this access-level model; in those cases, rely on an exposure allowlist and Spring Security. Always check the reference guide matching your project's BOM.

## 1. Why must Actuator read permissions be restricted?

Actuator provides useful endpoints for operations, but returned data can reveal:

- bean names, packages, classes, and application structure;
- HTTP mappings and internal routes;
- meter names, tags, and metrics traffic;
- database, broker, cache, and dependency status;
- application configuration or environment information;
- loggers and current log levels;
- thread dumps, heap dumps, or log file contents;
- session details if the application uses Spring Session.

Some endpoints also have write or delete operations, such as changing log levels, shutting down the application, or deleting sessions. Opening these endpoints to all clients allows visitors to gather architectural details, disrupt services, or read unnecessary data.

### 1.1. Example in a Spring Modulith application

Suppose an application has these modules:

~~~text
shop
├── orders
├── inventory
├── payments
└── shipping
~~~

The operations team wants Prometheus to scrape metrics and a health checker to check application health. They do not need every API user to have permission to view the Spring bean list, read runtime configuration, download heap dumps, change log levels, or shut down the service.

Permissions should be separated by purpose:

| Actor | Reasonable need |
| --- | --- |
| Load balancer / platform probe | Read the required health endpoint. |
| Prometheus | Read exposed metrics endpoints. |
| Developer / operator | Read authorized diagnostic endpoints. |
| Administrator | Special administrative operations if process permits. |
| Ordinary API client | No access to internal Actuator endpoints. |

## 2. Five layers to distinguish

Protecting Actuator effectively requires understanding distinct layers:

| Layer | Question | Mechanism |
| --- | --- | --- |
| **Endpoint access** | Is the endpoint allowed to be active and which operations does it offer? | `management.endpoint.<id>.access`, `management.endpoints.access.*`. |
| **Exposure** | Is the endpoint published over HTTP or JMX? | `management.endpoints.web.exposure.*`, `management.endpoints.jmx.exposure.*`. |
| **Authentication** | Who is sending the request? | HTTP Basic, OAuth2 Resource Server, LDAP, OIDC, or identity provider. |
| **Authorization** | What permissions does the authenticated caller have? | Roles/authorities in Spring Security. |
| **Network boundary** | Are connections to the management server allowed from that source? | Management port/address, firewall, security group, Kubernetes NetworkPolicy, mTLS. |

An endpoint can be permitted at the access layer yet not exposed over HTTP. Conversely, an exposed endpoint can still require authentication/authorization. A separate management port also does not automatically create roles or verify identity.

~~~mermaid
flowchart TD
    A["HTTP request to /actuator/..."] --> B{"Does network allow connection?"}
    B -->|"No"| X["Blocked at firewall / network policy"]
    B -->|"Yes"| C{"Is endpoint exposed?"}
    C -->|"No"| Y["No HTTP route"]
    C -->|"Yes"| D{"Does endpoint access allow?"}
    D -->|"No"| Z["Endpoint unavailable"]
    D -->|"Yes"| E{"Valid authentication?"}
    E -->|"No"| U["401 Unauthorized"]
    E -->|"Yes"| F{"Has role/authority?"}
    F -->|"No"| V["403 Forbidden"]
    F -->|"Yes"| G["Execute permitted read operation"]
~~~

## 3. Access levels in Spring Boot 4.2

Spring Boot 4.2 provides three access levels:

| Access level | Meaning |
| --- | --- |
| `none` | Disallows endpoint access. The endpoint is unavailable and excluded from the application context. |
| `read-only` | Allows read operations only. |
| `unrestricted` | Allows all operations supported by the endpoint, including read/write/delete if present. |

By default, most endpoints have `unrestricted` access; `shutdown` and `heapdump` have more restrictive defaults. If you want an opt-in policy, declare explicitly which endpoints are allowed to operate.

### 3.1. What does read-only mean?

For endpoints based on `@Endpoint`, `@JmxEndpoint`, or `@WebEndpoint`:

- read operations are methods annotated with `@ReadOperation`;
- write operations are methods annotated with `@WriteOperation`;
- delete operations are methods annotated with `@DeleteOperation`.

For `@ControllerEndpoint` and `@RestControllerEndpoint`, `read-only` corresponds to request mappings handling `GET` and `HEAD`. For `@ServletEndpoint`, `read-only` also corresponds to `GET` and `HEAD`.

Therefore, the `loggers` endpoint may allow reading logger levels while disallowing level changes via write operations when access is restricted to `read-only`.

### 3.2. Read-only does not mean data is always safe

A GET endpoint can still return sensitive information. For example:

- `env` and `configprops` can describe configuration;
- `beans` reveals internal structure;
- `mappings` reveals routes;
- `heapdump` can contain in-memory data;
- `logfile` can contain personal data or accidentally logged tokens;
- `prometheus` can reveal module names, dependencies, and system activity.

Therefore, `read-only` restricts **state-changing capabilities**; it does not replace authentication, authorization, sanitization, and network isolation.

## 4. Using max-permitted to restrict the entire application

The property:

~~~yaml
management:
  endpoints:
    access:
      max-permitted: read-only
~~~

sets the maximum permission ceiling for all Actuator endpoints. It takes precedence over default access or per-endpoint access settings.

This means:

- `max-permitted: none`: no endpoints are available;
- `max-permitted: read-only`: at most read-only;
- `max-permitted: unrestricted`: no lower cap is imposed at the application level.

If an individual endpoint is configured as `unrestricted` while `max-permitted` is `read-only`, effective permissions remain capped at `read-only`.

### 4.1. Opt-in default access

To deny all endpoints by default and enable only needed ones:

~~~yaml
management:
  endpoints:
    access:
      default: none
      max-permitted: read-only
    web:
      exposure:
        include: "health,metrics,prometheus"
  endpoint:
    health:
      access: read-only
    metrics:
      access: read-only
    prometheus:
      access: read-only
~~~

In this example:

- `default: none` makes undeclared endpoints unavailable;
- `health`, `metrics`, and `prometheus` are enabled as `read-only`;
- `max-permitted: read-only` guarantees no endpoint exceeds read permissions;
- `exposure.include` publishes only those three endpoints over HTTP.

The `prometheus` endpoint requires the `micrometer-registry-prometheus` dependency. If the application does not use Prometheus, omit this endpoint from the allowlist.

## 5. Exposure is a separate layer from access

By default, Spring Boot only exposes the `health` endpoint over HTTP and JMX. To add endpoints, configure `include` or `exclude`.

Example exposing only health and metrics over HTTP:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics"
~~~

If you want to exclude an endpoint even when included by a broader rule:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
        exclude: "env,beans,heapdump,logfile"
~~~

`exclude` takes precedence over `include`. The `*` character in YAML must be enclosed in quotes.

### 5.1. Do not use include all as a default configuration

Opening all endpoints creates a large administrative surface. When a new endpoint is needed, add its exact ID to the allowlist and review the data it returns.

For example, a monitoring agent may only need:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
~~~

There is no need to expose `env`, `beans`, `mappings`, `loggers`, `heapdump`, or `shutdown` for Prometheus.

### 5.2. How do access and exposure relate?

An endpoint is available only when access is permitted **and** the endpoint is exposed over the corresponding technology. `access: read-only` does not by itself make an endpoint appear on HTTP; `exposure.include` does not by itself grant permissions to users.

| Access | HTTP exposure | Result |
| --- | --- | --- |
| `none` | Present in include | Endpoint remains unavailable. |
| `read-only` | Not in include | Not accessible over HTTP. |
| `read-only` | Present in include | Read operations can be called if security/network allow. |
| `unrestricted` | Present in include | Endpoint can provide any operation it supports, subject to security. |

## 6. Minimal configuration for read-only monitoring

An example for a service needing health and Prometheus:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Configuration:

~~~yaml
management:
  endpoints:
    access:
      default: none
      max-permitted: read-only
    web:
      exposure:
        include: "health,prometheus"
  endpoint:
    health:
      access: read-only
      show-details: never
    prometheus:
      access: read-only
~~~

This configuration focuses on two needs: the health endpoint for probes and the Prometheus endpoint for scraping. Prometheus scrape credentials/network access must be configured in infrastructure. If Spring Security is used, endpoints still must be protected according to policy.

### 6.1. When metrics diagnostics are also needed

The `metrics` endpoint is useful when developers inspect meters on an instance:

~~~yaml
management:
  endpoints:
    access:
      default: none
      max-permitted: read-only
    web:
      exposure:
        include: "health,metrics,prometheus"
  endpoint:
    health:
      access: read-only
    metrics:
      access: read-only
    prometheus:
      access: read-only
~~~

Only open `metrics` to the operations team if needed. It exposes meter names and tags/measurements, which can reveal part of the application structure.

## 7. Protecting Actuator with Spring Security

Access-level properties do not determine **who** may read an endpoint. To restrict by user or service account, use Spring Security.

When `spring-boot-starter-security` is on the classpath and no custom `SecurityFilterChain` exists, Spring Boot automatically protects Actuator endpoints other than `health`. If the application declares a custom `SecurityFilterChain`, Boot's default security auto-configuration yields control to the application's configuration.

### 7.1. Dependencies

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
~~~

### 7.2. Role-based authorization in Spring Boot 4.2

The following example requires role `ACTUATOR_READER` for all Actuator endpoints except health, which is permitted without login:

~~~java
package com.example.shop.security;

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
        http.securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .anyRequest().hasRole("ACTUATOR_READER"))
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
~~~

Explanation:

- `EndpointRequest.toAnyEndpoint()` creates a matcher for Actuator endpoint mappings, even if the base path changes.
- `EndpointRequest.to("health")` matches the health endpoint and its subpaths.
- `hasRole("ACTUATOR_READER")` requires the `ROLE_ACTUATOR_READER` authority.
- `@Order(1)` places the Actuator chain before the application chain.
- The second chain applies to the remaining application requests.

This is a Spring MVC/Servlet example using Spring Boot 4.2 packages. If the application already configures OAuth2 Resource Server, form login, or custom policies, integrate the Actuator matcher into the existing structure and preserve rules protecting application routes. For WebFlux, use `SecurityWebFilterChain` and the corresponding reactive matcher.

### 7.3. Why is a second chain needed?

When a custom `SecurityFilterChain` bean exists, Spring Boot security auto-configuration stops creating the entire default policy. If you declare only a chain with `EndpointRequest.toAnyEndpoint()`, non-Actuator requests are not handled by that chain.

Therefore, you need another chain for the application routes, or adjust your existing security configuration to cover all routes. Never leave an authorization gap when adding custom security configuration for Actuator.

### 7.4. Operations accounts

The `ACTUATOR_READER` role must be issued by the authentication provider used by the application, such as an identity provider/SSO, LDAP, OAuth2 Resource Server with mapped scopes/authorities, a dedicated monitoring service account, or an internal user store in development environments.

Do not share a single administrative account across Prometheus, developers, and health probes. Never commit real passwords to repositories or `application.yml`.

## 8. Reading health while limiting details

The health endpoint is commonly needed by load balancers or platform probes. However, health details can disclose dependency names, database status, brokers, or internal information.

Safe default configuration:

~~~yaml
management:
  endpoint:
    health:
      show-details: never
      show-components: never
~~~

If operations teams need details after authenticating:

~~~yaml
management:
  endpoint:
    health:
      show-details: when-authorized
      show-components: when-authorized
      roles: "ACTUATOR_READER"
~~~

With `when-authorized`, Spring Boot displays details/components only to authenticated users holding one of the configured roles. If no roles are declared, any authenticated user may be considered authorized for details under default configuration.

Do not enable `always` on a publicly accessible health endpoint if details contain hostnames, dependencies, or unnecessary deployment details.

## 9. Sanitization for env and configprops

The `env`, `configprops`, and `quartz` endpoints can return sensitive values. Spring Boot masks these values as `******` by default.

There are three `show-values` options:

| Value | Behavior |
| --- | --- |
| `never` | Always masks values. |
| `always` | Shows values to anyone authorized to access the endpoint, unless another `SanitizingFunction` applies. |
| `when-authorized` | Shows values only to authenticated users holding a matching role. |

Example allowing only role `ACTUATOR_ADMIN` to view raw values on the `env` endpoint:

~~~yaml
management:
  endpoint:
    env:
      show-values: when-authorized
      roles: "ACTUATOR_ADMIN"
~~~

This configuration does not expose the `env` endpoint by itself; you still must decide whether to include it in the exposure allowlist. If there is no need to inspect configuration values, keep `show-values: never` and leave the endpoint unexposed.

### 9.1. Sanitization does not replace access control

Even when values are masked, endpoints can still reveal property names, configuration sources, profiles, or deployment structure. Expose `env`/`configprops` only when there is a clear need and proper role restriction.

You can register a `SanitizingFunction` to add masking rules for application-specific sensitive keys. Test property names, environment variables, and custom configuration sources.

## 10. Which endpoints require caution?

| Endpoint | Information/impact | Recommended approach |
| --- | --- | --- |
| `health` | Application status and dependency details. | Can expose for probes; hide details by default. |
| `info` | Build, git, or custom application metadata. | Expose only non-sensitive fields. |
| `metrics` | Meter names, measurements, and tags. | Restrict to required monitoring/operators. |
| `prometheus` | All exported metrics. | Allow scraping from monitoring network/service account. |
| `beans` | Bean list and Spring context structure. | Restrict to diagnostics. |
| `conditions` | Auto-configuration conditions and match reasons. | Operators/developers only. |
| `mappings` | HTTP routes and handler mappings. | Do not expose publicly. |
| `env` | Properties and configuration sources. | Keep sanitization; restrict roles. |
| `configprops` | `@ConfigurationProperties` beans. | Keep sanitization; restrict roles. |
| `loggers` | Read and modify log levels. | If viewing only is needed, restrict to `read-only`. |
| `threaddump` | Thread stack traces. | Restrict access and retention. |
| `heapdump` | Memory snapshot that may contain sensitive runtime data. | Do not expose broadly over HTTP. |
| `logfile` | Log file contents. | Protect like operational data potentially containing PII/secrets. |
| `sessions` | Read/delete sessions if Spring Session is used. | Very restricted permissions; do not open to monitoring. |
| `shutdown` | Requests application shutdown. | Disabled by default; do not expose to readers. |

### 10.1. Read-only can still be sensitive

`heapdump` is an HTTP GET read operation, yet it can contain memory contents such as tokens, business objects, or personal data. `read-only` does not turn this endpoint into safe public data.

For highly sensitive endpoints, use `access: none` or leave them unexposed over HTTP, allowing only controlled collection procedures when truly necessary.

## 11. Limiting write operations with max-permitted

An application may expose the `loggers` endpoint so operators can read logger levels. If only reading is desired, use:

~~~yaml
management:
  endpoints:
    access:
      max-permitted: read-only
  endpoint:
    loggers:
      access: read-only
~~~

`max-permitted` sets a read-only ceiling for every endpoint; setting `loggers.access` individually makes intent explicit on this endpoint.

Write operations such as changing log levels or delete operations are disallowed at the `read-only` access level. If an endpoint has no read operation, `read-only` may render that endpoint unavailable.

### 11.1. Keep shutdown disabled

The `shutdown` endpoint is disabled by default. Do not enable it merely to test on a service handling live traffic. When graceful shutdown is needed, prefer orchestrator/platform mechanisms and proper administrative lifecycle controls.

### 11.2. CSRF and state-changing operations

Spring Security enables CSRF protection by default. Actuator operations using `POST`, `PUT`, or `DELETE` may return 403 if requests lack a valid CSRF token. `read-only` also eliminates the ability to run write operations at the endpoint access layer.

Do not disable CSRF globally just to make an administrative endpoint work. If a service accepts requests solely from non-browser clients and needs a different CSRF policy, configure the exact scope per the Spring Security reference guide.

## 12. Separating the management port and network boundary

Management endpoints can run on a separate port:

~~~yaml
server:
  port: 8080

management:
  server:
    port: 8081
~~~

If the management listener should only accept loopback connections:

~~~yaml
management:
  server:
    port: 8081
    address: 127.0.0.1
~~~

When bound to `127.0.0.1`, only processes able to reach loopback in the same network namespace can connect. Prometheus running in another pod/container cannot reach this address without a suitable proxy/sidecar.

In Kubernetes or containerized environments, use an internal service/network for monitoring, restrict sources with NetworkPolicy/firewalls, do not publish the management port through a public ingress, and authenticate service accounts or use mTLS if required by the platform.

A separate management port separates routes/ports, but it does not replace authorization. If that port is still publicly routable, Actuator still needs protection.

### 12.1. Management SSL

With a separate management port, dedicated TLS can be configured via `management.server.ssl.*`. If the main application uses HTTPS, decide explicitly whether management endpoints need standalone TLS or are protected behind an internal proxy layer.

Do not assume a management server using HTTP is safe merely because the port is uncommon; network paths and trust boundaries determine who can reach it.

## 13. HTTP exposure and JMX exposure are two separate configurations

Example exposing only health over HTTP while also opening metrics over JMX:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health"
    jmx:
      exposure:
        include: "health,metrics"
~~~

Endpoint access can be enforced via the access model; exposure is configured separately per technology. If remote JMX is enabled, protect the connector, authentication, authorization, and network. Do not assume an HTTP firewall automatically protects JMX.

## 14. Testing with HTTP requests

Assume the management server runs on `localhost:8081` and exposes `health,metrics,prometheus`.

### 14.1. Health endpoint

~~~bash
curl -i http://localhost:8081/actuator/health
~~~

If health is `permitAll` and exposure is enabled, the request can return 200 with health status. Detailed content depends on `show-details` and `show-components`.

### 14.2. Metrics endpoint without credentials

~~~bash
curl -i http://localhost:8081/actuator/metrics
~~~

If the endpoint requires a role and the request is unauthenticated, the result is typically `401 Unauthorized`.

### 14.3. Reading with an operator account

~~~bash
curl -i -u "$ACTUATOR_USER:$ACTUATOR_PASSWORD" \
  http://localhost:8081/actuator/metrics
~~~

In real environments, obtain credentials from a secret manager or protected environment variables. Never record passwords in shell history, committed scripts, or logs.

### 14.4. Attempting a write operation

If the `loggers` endpoint is exposed and access is `read-only`, attempting a write request must not change the log level. Inspect the response according to endpoint/version mappings and verify the logger level stays unchanged.

### 14.5. Distinguishing HTTP status codes

| Result | Common meaning |
| --- | --- |
| 200 | Request allowed and operation completed. |
| 401 | Unauthenticated or invalid credentials. |
| 403 | Authenticated without required authority, or CSRF blocked the operation. |
| 404 | Endpoint not exposed/unavailable or route does not exist. |
| 405 | HTTP method not supported by endpoint, e.g. write operation absent from read-only mapping. |

Do not rely solely on status codes to verify policy; inspect endpoint access, exposure, security chains, and returned payloads.

## 15. Automated testing of Actuator permissions

Tests should cover at least these cases:

| Caller | Request | Expected result |
| --- | --- | --- |
| Anonymous | `GET /actuator/health` | Allowed if health is public per policy. |
| Anonymous | `GET /actuator/metrics` | Denied if endpoint requires authentication. |
| Authenticated user without role | `GET /actuator/metrics` | 403. |
| `ACTUATOR_READER` | `GET /actuator/metrics` | 200 if endpoint is exposed and access is `read-only`. |
| `ACTUATOR_READER` | Write operation on `loggers` | Cannot modify logger level. |
| `ACTUATOR_READER` | `GET /actuator/env` when env is unexposed | Not accessible. |
| `ACTUATOR_ADMIN` | `GET /actuator/env` with `show-values: when-authorized` | Sees raw values only if endpoint is exposed, role matches, and no other sanitization rule masks them. |

You can use Spring Security MockMvc tests with `@WithMockUser(roles = "ACTUATOR_READER")` or suitable request post-processors. If testing live endpoints over the network, add integration tests for the management port and authentication provider.

### 15.1. Testing misconfigurations as well

Verify that:

- `include: "*"` does not accidentally appear in the production profile;
- sensitive endpoints are not exposed;
- reader roles cannot invoke write operations;
- the application chain still protects non-Actuator routes;
- health details are not leaked;
- `env`/`configprops` remain sanitized;
- Prometheus scrapes only from permitted sources;
- the management port is not opened through public ingress.

## 16. Spring Modulith and Actuator information

Spring Modulith can provide the module graph or module information via Actuator integration when the corresponding starter/endpoint is configured. The module graph can reveal application module names, package/module structure, dependency relationships, and part of the system's internal design.

This is useful information for developers and operators, but not necessarily needed by API users or monitoring agents that only scrape metrics.

If exposing a Modulith-related endpoint, identify the exact endpoint ID for your starter version, add that ID to an allowlist instead of opening all endpoints, set access to `read-only`, require an operator/developer role, and inspect the payload to ensure it contains no information that should not be public.

Module entry spans, metrics, and tracing backends can also disclose module names, methods, or dependencies. Securing Actuator does not automatically secure Zipkin, Prometheus, Grafana, log stores, or OpenTelemetry Collector; each system needs its own policy.

## 17. Differences when using Spring Boot 3.x

The access-level properties in this lesson belong to the Spring Boot 4.2 model. For 3.x lines that do not yet have `management.endpoints.access.max-permitted` or `management.endpoint.<id>.access`, do not copy these settings expecting them to take effect.

In older versions, combine the allowlists `management.endpoints.web.exposure.include` and `management.endpoints.web.exposure.exclude`, Spring Security `SecurityFilterChain` and `EndpointRequest`, network restrictions/management ports, and the sanitization and health detail properties available in that release.

The `EndpointRequest` package also changed between major versions. In Spring Boot 4.2, the Servlet example in this lesson uses:

~~~java
import org.springframework.boot.security.autoconfigure.actuate.web.servlet.EndpointRequest;
~~~

Common Boot 3.x lines use the older package:

~~~java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
~~~

Consult the API Javadoc for your exact version before upgrading or copying code.

## 18. Common mistakes

### 18.1. Setting read-only and assuming the endpoint is safe

`read-only` only restricts write/delete operations. Callers with GET access can still read structural information, metrics, or heap dumps if the endpoint is exposed.

### 18.2. Configuring Spring Security while forgetting exposure

An endpoint not exposed over HTTP cannot be accessed over HTTP even if a user holds the role. Conversely, exposure does not mean every user is allowed to read it.

### 18.3. Adding a custom SecurityFilterChain and forgetting the application chain

Spring Boot backs off security auto-configuration when a custom chain is declared. Both Actuator and application routes must be protected.

### 18.4. Using include all for convenience

Opening all endpoints can expose `env`, `beans`, `mappings`, `heapdump`, `logfile`, or state-changing endpoints. Use a minimal allowlist.

### 18.5. Public health details

Health status is usually enough for probes. Dependency details can reveal databases, brokers, hostnames, or topology. Show details only when needed and authorized by role.

### 18.6. Giving Prometheus admin permissions

Prometheus typically only needs GET access to metrics endpoints. Never grant roles capable of changing loggers, shutting down the app, or deleting sessions to a scraping service account.

### 18.7. Treating a separate management port as authentication

A separate port only isolates the listener. If the port remains reachable from untrusted networks, endpoints still need security policies and network controls.

### 18.8. Disabling CSRF globally to fix a 403

A 403 can come from CSRF or a missing authority. Identify the cause before changing policy. For read-only goals, keeping endpoints at `read-only` removes the need for write operations from clients.

## 19. Process for designing an Actuator policy

1. List endpoints needed for health probes, monitoring, and diagnostics.
2. Identify which endpoints only need GET/HEAD.
3. Use `management.endpoints.access.default: none` to start from an opt-in baseline if using Boot 4.2.
4. Set `management.endpoints.access.max-permitted: read-only` if the application does not need write operations from Actuator.
5. Expose separate allowlists for HTTP and JMX.
6. Assign dedicated roles to operators and service accounts.
7. Keep `env`/`configprops` sanitized; set health details appropriately.
8. Separate the management port/address and restrict network access.
9. Test anonymous, reader, admin, and write operations.
10. Review downstream telemetry systems such as Prometheus, tracing backends, and log stores.
11. Document owner, purpose, duration, and runbook for every opened endpoint.

~~~mermaid
flowchart TD
    A["List operational needs"] --> B["Select minimal endpoints"]
    B --> C["Access default = none"]
    C --> D["Max permitted = read-only"]
    D --> E["Expose HTTP/JMX allowlists"]
    E --> F["Role-based authorization"]
    F --> G["Network / TLS boundary"]
    G --> H["Test anonymous, reader, admin"]
    H --> I["Review payloads and audit policy"]
~~~

## 20. Actuator protection checklist

- [ ] Verified Spring Boot version and corresponding access properties.
- [ ] Distinguished endpoint access from HTTP/JMX exposure.
- [ ] Set default access to opt-in where appropriate.
- [ ] Capped `max-permitted` at `read-only` when write operations are unnecessary.
- [ ] Exposed a minimal allowlist instead of `*`.
- [ ] `health` does not expose details/components publicly beyond need.
- [ ] `env`, `configprops`, and sensitive endpoints keep sanitization enabled.
- [ ] Protected metrics/Prometheus via roles or network policy.
- [ ] Configured a dedicated Spring Security role for Actuator readers.
- [ ] Custom `SecurityFilterChain` still protects application routes.
- [ ] Verified CSRF and write/delete operations.
- [ ] Management port/address reachable only from permitted networks.
- [ ] JMX exposure and remote connector protected separately.
- [ ] `heapdump`, `logfile`, `sessions`, and `shutdown` unexposed without an approved need.
- [ ] Tested 401, 403, 404/405, and response payloads.
- [ ] Prometheus, tracing backend, and log store each have separate policies.
- [ ] Owner and runbook exist for each exposed endpoint.

## 21. Self-practice exercises

1. **Concepts:** Distinguish endpoint access, exposure, authentication, and authorization.
2. **Access levels:** How do `none`, `read-only`, and `unrestricted` differ?
3. **Configuration:** Write YAML allowing read-only access to `health`, `metrics`, and `prometheus`, while setting `max-permitted: read-only`.
4. **Exposure:** Why is an endpoint with `read-only` access that is absent from the HTTP exposure allowlist still unreachable over HTTP?
5. **Spring Security:** What do `EndpointRequest.toAnyEndpoint()` and `hasRole("ACTUATOR_READER")` do?
6. **Filter chains:** Why is a second chain needed for application routes when adding a custom `SecurityFilterChain` matching only Actuator?
7. **Health:** When should `show-details: when-authorized` be used instead of `never`?
8. **Sanitization:** What is the effect of combining `env.show-values: when-authorized` with `roles`?
9. **Threat model:** Why is `heapdump` still sensitive despite supporting only HTTP GET?
10. **Network:** Does a separate management port replace authentication? Describe an appropriate network policy.
11. **JMX:** Why does configuring HTTP exposure not automatically protect JMX?
12. **CSRF:** A POST to Actuator returns 403. How do you distinguish a CSRF failure from a missing role?
13. **Spring Modulith:** Why should the module graph be restricted to developers/operators?
14. **Upgrading:** A Boot 3.x application does not recognize `management.endpoints.access.max-permitted`. How should you handle this?
15. **Testing:** Design a test verifying that a reader can GET metrics but cannot change log levels.

## 22. Summary

Restricting Actuator read permissions requires combining multiple layers:

- **Endpoint access** decides whether an endpoint is available and which operations are permitted.
- **Exposure** decides whether an endpoint is published over HTTP or JMX.
- **Authentication/authorization** determines who is allowed access.
- **Network boundary** restricts which sources can connect.
- **Sanitization** reduces the risk of exposing sensitive values in responses.

With Spring Boot 4.2, `management.endpoints.access.default: none` establishes an opt-in baseline; `management.endpoints.access.max-permitted: read-only` sets a read-only ceiling across the application. Next, expose the exact allowlist and use dedicated Spring Security roles for operators/monitoring.

In a Spring Modulith application, the module graph, metrics, and observability spans are valuable operational assets that can also reveal internal architecture. Grant access only to people and systems with a genuine need, and separately secure Prometheus, tracing backends, and log stores. The goal is to give operations teams sufficient diagnostic data while keeping operational powers and information scope under control.

### Official references

1. [Spring Boot 4.2 — Endpoints: Access levels, exposure and security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
2. [Spring Boot 4.2 — Spring Security: custom SecurityFilterChain and EndpointRequest](https://docs.spring.io/spring-boot/reference/web/spring-security.html).
3. [Spring Boot 4.2 — Monitoring and Management over HTTP: management port, address and SSL](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html).
4. [Spring Boot — Actuator Endpoint API](https://docs.spring.io/spring-boot/api/rest/actuator/index.html).
5. [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html).
6. [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).
7. [Spring Modulith — Production-ready Features: Module Actuator and Observability](https://docs.spring.io/spring-modulith/reference/production-ready.html).
