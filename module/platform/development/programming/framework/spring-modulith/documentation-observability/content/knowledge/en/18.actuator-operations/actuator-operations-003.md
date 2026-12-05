# Securing the `modulith` Endpoint

## 1. Why Does the Modulith Endpoint Need Authorization?

Spring Modulith can publish the application module structure through Spring Boot Actuator at the `/actuator/modulith` endpoint. The returned data helps development teams see which modules are detected, their base packages, and dependencies between modules. This is valuable when inspecting architecture, yet it also reveals the application's internal organization.

Suppose the `shop-service` application has `order`, `payment`, and `inventory` modules. Developers need to read the module graph to investigate an unexpected dependency; operations needs to check health; business API consumers do not need to know internal packages and dependency structures. Exposing every Actuator endpoint to everyone can leak architectural information beyond what is necessary.

This lesson belongs to the **Actuator and Operations** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This module guides you through using Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via module graphs, Actuator, event metrics, tracing, and context propagation.

After this lesson, you can:

1. Distinguish between an endpoint being enabled, exposed, and permitted by Spring Security.
2. Expose only the `modulith` endpoint over HTTP as needed.
3. Restrict the endpoint to read-only mode via Actuator configuration when supported by the Spring Boot version.
4. Grant read permission for the module graph to a dedicated role using `EndpointRequest`.
5. Preserve security policies for business APIs when declaring a custom `SecurityFilterChain`.
6. Test `200`, `401`, `403`, and `404` scenarios to pinpoint which layer rejected a request.

## 2. What Data Does the `modulith` Endpoint Provide?

Spring Modulith provides an Actuator endpoint with ID `modulith`. When the endpoint is enabled and exposed over HTTP, the default path is:

```http
GET /actuator/modulith
```

The endpoint describes detected application modules and dependencies between them. Condensed example response:

```json
{
  "order": {
    "displayName": "Order Management",
    "basePackage": "com.example.shop.order",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "inventory": {
    "displayName": "Inventory Management",
    "basePackage": "com.example.shop.inventory",
    "dependencies": []
  }
}
```

This information can reveal:

- Technical names and display names of application modules.
- Base packages and source code organization.
- Which modules depend on which modules.
- Dependency types, such as `USES_COMPONENT` or `EVENT_LISTENER`.
- Child modules if the application uses nested modules.

This is not an administrative endpoint with data-mutating operations, yet it remains **internal architectural information**. Do not treat read-only data as public data. Permission to view the module graph should be granted only to people and systems that genuinely need it.

## 3. Three Control Layers to Distinguish

An Actuator endpoint is accessible only when the endpoint exists/is permitted, is exposed over the invoked protocol, and the request passes the HTTP security layer.

| Layer | Configuration or Mechanism | Question |
| --- | --- | --- |
| **Endpoint access** | `management.endpoint.<id>.access` and `management.endpoints.access.*` | Is the endpoint permitted to operate and which operation types are allowed? |
| **Exposure** | `management.endpoints.web.exposure.include/exclude` | Is the endpoint published over HTTP? |
| **Authentication/authorization** | Spring Security, `SecurityFilterChain`, role/authority | Who is calling and are they authorized to access it? |

```mermaid
flowchart TD
    A["Request GET /actuator/modulith"] --> B{"Endpoint available and read access permitted?"}
    B -- "No" --> X["Endpoint unavailable"]
    B -- "Yes" --> C{"Exposed over HTTP?"}
    C -- "No" --> Y["No HTTP mapping"]
    C -- "Yes" --> D{"Authenticated?"}
    D -- "No" --> U["401 Unauthorized"]
    D -- "Yes" --> E{"Has granted role?"}
    E -- "No" --> F["403 Forbidden"]
    E -- "Yes" --> G["200 OK + module graph"]
```

These three layers are independent:

- Adding `modulith` to `exposure.include` does not automatically grant access to users.
- Having a role in Spring Security cannot make the endpoint appear if it has not been exposed.
- `access: read-only` restricts endpoint operations; it **does not authenticate callers** and does not replace role authorization.

## 4. Preparing Dependencies for Modulith Actuator

There are two common ways to bring the Modulith endpoint into an application:

**Option 1 — module graph endpoint only:**

```groovy
dependencies {
    runtimeOnly "org.springframework.boot:spring-boot-starter-actuator"
    runtimeOnly "org.springframework.modulith:spring-modulith-actuator"
}
```

**Option 2 — both module Actuator and observability:**

```groovy
dependencies {
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
```

The Insight starter includes Spring Modulith's Actuator and observability support. If you only use the module graph endpoint, Actuator combined with `spring-modulith-actuator` is sufficient. The Spring Modulith version must match Spring Boot; use your project's BOM rather than pinning artifacts from different lines.

Spring Security for HTTP authorization configuration:

```groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-security"
}
```

The examples below target Spring Boot 3.5+/4.x and modern Spring Security. On Boot 4, packages for some Actuator Security APIs moved; see the version notes in the Java configuration section.

## 5. Exposing Only the `modulith` Endpoint over HTTP

In `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,modulith"
```

Result:

- `/actuator/health` is exposed for checking application health.
- `/actuator/modulith` is exposed for reading the module graph.
- Other endpoints such as `beans`, `env`, `configprops`, and `heapdump` are not exposed over HTTP by this configuration.

This is an allowlist, which is easier to review than opening everything with:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
```

Do not use `include: "*"` in production without a specific requirement and matching safeguards. Several endpoints can reveal environment variables, the bean registry, configuration, or sensitive runtime details.

### 5.1. HTTP Exposure Differs from JMX Exposure

`management.endpoints.web.exposure.*` controls HTTP only. If the application also uses JMX, review it separately:

```yaml
management:
  endpoints:
    jmx:
      exposure:
        include: "health"
```

Do not assume an endpoint absent from HTTP is also absent from JMX. Configure a separate allowlist for each protocol the system actually uses.

## 6. Restricting the Endpoint to Read-Only Mode

On Spring Boot lines that support endpoint access properties (such as Spring Boot 3.5 and 4.x), you can restrict the Modulith endpoint:

```yaml
management:
  endpoints:
    access:
      default: none
    web:
      exposure:
        include: "health,modulith"
  endpoint:
    health:
      access: read-only
    modulith:
      access: read-only
```

Explanation:

- `management.endpoints.access.default: none` sets the default policy to deny endpoint access.
- `management.endpoint.health.access: read-only` enables read operations for `health`.
- `management.endpoint.modulith.access: read-only` enables read operations for the module graph.
- `exposure.include` is still required to list endpoints published over HTTP.

When an endpoint has no permitted access, Spring Boot can exclude that endpoint from the application context. This differs from merely hiding the URL from HTTP: the endpoint is unavailable across relevant protocols.

**The Modulith endpoint primarily provides read operations.** Setting `read-only` expresses configuration intent clearly and keeps the overall policy safer if the endpoint expands in the future.

### 6.1. Older Spring Boot Versions

The `management.endpoints.access.default` and `management.endpoint.<id>.access` properties do not exist in all older Spring Boot lines. If your project uses a version that does not support them:

- Still use `management.endpoints.web.exposure.include` to allowlist endpoints.
- Use Spring Security to authenticate and authorize requests.
- Do not copy newer access properties into an older config assuming they take effect; check the documentation for your exact version.

Spring Security remains essential for restricting users. Endpoint access properties do not replace authentication/authorization.

## 7. Granting a Dedicated Role for the `modulith` Endpoint with Spring Security

Suppose an organization has these roles:

- `ARCHITECTURE_VIEWER`: allowed to read the module graph.
- `ACTUATOR_ADMIN`: allowed to access other management endpoints per policy.
- Ordinary business users: no permission to read the module graph.

You can use `EndpointRequest.to("modulith")` to match the endpoint by ID rather than hard-coding `/actuator/modulith`. This matcher also handles endpoint subpaths if any exist.

### 7.1. SecurityFilterChain for Actuator

Example for **Spring Boot 3.x**:

```java
package com.example.shop.config;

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
        http
            .securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .requestMatchers(EndpointRequest.to("modulith"))
                    .hasRole("ARCHITECTURE_VIEWER")
                .anyRequest().hasRole("ACTUATOR_ADMIN")
            )
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

With Spring Boot 4.x, the Actuator Security matcher import moved to:

```java
import org.springframework.boot.security.autoconfigure.actuate.web.servlet.EndpointRequest;
```

Authorization rules follow the same pattern. Always use the import matching your running Boot line.

Explanation:

1. `securityMatcher(EndpointRequest.toAnyEndpoint())` scopes the first chain to Actuator requests.
2. `health` is permitted publicly if health-check policy allows.
3. Only callers with the `ARCHITECTURE_VIEWER` role can read the `modulith` endpoint.
4. Other Actuator endpoints require the `ACTUATOR_ADMIN` role.
5. HTTP Basic in this example is a simple way to illustrate the setup. Production should use your organization's identity/SSO/token mechanism.

`hasRole("ARCHITECTURE_VIEWER")` checks for the `ROLE_ARCHITECTURE_VIEWER` authority by default. If your system issues authorities without the `ROLE_` prefix, use `hasAuthority(...)` with the exact authority string.

### 7.2. Protecting Business Requests Too

A critical point: when an application declares a custom `SecurityFilterChain` bean, Spring Boot Security auto-configuration **yields control of HTTP security configuration**. If you only declare the Actuator chain, make sure business API requests also have their own security chain.

Example second chain:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class ApplicationSecurityConfiguration {

    @Bean
    @Order(2)
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

This is a minimal example to demonstrate the principle. If the application uses OAuth2 Resource Server, form login, CSRF, CORS, or multiple URL groups, preserve all existing policies and order chains with appropriate matchers and priorities. Do not replace your project's business security configuration with these two snippets without review.

### 7.3. Role Sources

The configuration above assumes the application already has an authentication provider, user store, or identity provider returning the appropriate roles/authorities. For instance, in a test environment you can create a user with the `ARCHITECTURE_VIEWER` role, but never embed production passwords in source code.

Roles can be granted via:

- An identity provider/SSO mapping an architecture group to the `ARCHITECTURE_VIEWER` role.
- LDAP/AD or a centralized user store.
- An OAuth2/JWT converter mapping claims to Spring Security authorities.
- `UserDetailsService` in integration tests.

Never grant roles solely from a username or a client-supplied header. Roles must come from a trusted authentication source.

## 8. Distinguishing 401, 403, and 404

When testing the endpoint, the status code identifies which layer stopped the request:

| HTTP status | Common Meaning | Example |
| --- | --- | --- |
| `200 OK` | Endpoint available and caller authorized to read | User has role `ARCHITECTURE_VIEWER` |
| `401 Unauthorized` | Unauthenticated or invalid credentials | Request missing Basic/Bearer token |
| `403 Forbidden` | Authenticated but insufficient permissions | User only has role `USER` |
| `404 Not Found` | Endpoint/path unavailable or not exposed | Missing dependency, wrong base path, or endpoint excluded from context |

Do not assume every `404` means a missing dependency. Check in order:

1. Is `spring-modulith-actuator` or the Insight starter on the runtime classpath?
2. Is endpoint access permitted in configuration?
3. Is the endpoint listed in `management.endpoints.web.exposure.include`?
4. Is the base path still `/actuator`, or was it changed via `management.endpoints.web.base-path`?
5. Is the management server running on a separate port?
6. Did the request reach the right instance/environment?

Similarly, `403` can come from Spring Security roles, CSRF, a gateway, or a network policy; check response bodies and logs before changing endpoint configuration.

## 9. Testing Authorization

Suppose the application runs at `localhost:8080` and uses HTTP Basic in a test environment. Exercise these cases:

### 9.1. Sending No Credentials

```powershell
curl.exe -i http://localhost:8080/actuator/modulith
```

Expected result: `401 Unauthorized` if the Actuator security chain requires authentication.

### 9.2. User with the Architecture Role

```powershell
curl.exe -i -u architecture-viewer:TEST_PASSWORD http://localhost:8080/actuator/modulith
```

Expected result: `200 OK` and the module graph JSON. `TEST_PASSWORD` is a placeholder for a test user; do not use real passwords in shell history or shared documentation.

### 9.3. Authenticated User Missing the Role

```powershell
curl.exe -i -u ordinary-user:TEST_PASSWORD http://localhost:8080/actuator/modulith
```

Expected result: `403 Forbidden` if the user lacks the `ARCHITECTURE_VIEWER` role.

### 9.4. Health Remains Accessible per Policy

```powershell
curl.exe -i http://localhost:8080/actuator/health
```

Expected result: `200 OK` if `health` is exposed and allowed for public access.

### 9.5. Other Endpoints Are Not Unintentionally Opened

```powershell
curl.exe -i -u architecture-viewer:TEST_PASSWORD http://localhost:8080/actuator/beans
```

If `beans` is not in the exposure allowlist, the request cannot read the bean registry even if the user holds the Modulith viewer role. This is the desired behavior when policy publishes only `health` and `modulith`.

## 10. Separating the Management Port and Restricting the Network

In addition to Spring Security, you can place Actuator on a separate management port:

```yaml
server:
  port: 8080

management:
  server:
    port: 9091
  endpoints:
    web:
      exposure:
        include: "health,modulith"
```

Then the default endpoint URL is:

```text
http://localhost:9091/actuator/modulith
```

A separate port helps configure firewalls, network policies, or dedicated ingress for management traffic. However, **a separate port does not create authentication** and does not guarantee internal-only access. You must restrict network paths, security groups, Kubernetes NetworkPolicy, or reverse proxies according to your deployment architecture.

If the application runs on a single host and management endpoints only need local access, consider binding the management server to loopback:

```yaml
management:
  server:
    address: 127.0.0.1
    port: 9091
```

Use a loopback address only when probes/monitoring actually run in the same network namespace/host. If Prometheus or a monitoring system runs in another pod or host, binding to loopback can prevent scraping.

## 11. Common Configuration Mistakes

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| `/actuator/modulith` returns 404 | Missing actuator/module dependency, not exposed, wrong base path, or endpoint has `access=none` | Check runtime dependencies, access, and exposure |
| Dependency present but `/actuator` does not advertise `modulith` | Endpoint unavailable or not exposed over HTTP | Check `/actuator`, allowlist, and access properties |
| Architecture viewer user gets 403 | Wrong authority or another matcher/chain applies | Check `ROLE_ARCHITECTURE_VIEWER`, chain order, and request matchers |
| Unauthenticated user gets 403 instead of 401 | Gateway/custom security entry point or CSRF/other policy | Check which layer emitted the response and security logs |
| After adding `SecurityFilterChain`, business APIs become open | Boot security auto-configuration backed off, missing application chain | Add/restore the API-protecting chain |
| Health check prompts for login | `health` matcher not permitted or endpoint chain mismatch | Check `EndpointRequest.to("health")` |
| Endpoint only works on application port, not management port | `management.server.port` not configured or environment failed to bind | Check port, address, firewall, and context |
| Viewer role can read `/actuator/beans` | Exposure or matcher too broad, incorrect fallback rule | Narrow allowlist and authorize endpoints by ID |
| JMX still shows endpoint even though HTTP hides it | Only web exposure was configured | Configure JMX exposure separately |

### Troubleshooting Flow

```mermaid
flowchart TD
    A["Cannot access /actuator/modulith"] --> B{"Endpoint present at runtime?"}
    B -- "No" --> C["Add spring-modulith-actuator or Insight"]
    B -- "Yes" --> D{"Allowed by HTTP exposure?"}
    D -- "No" --> E["Fix web exposure allowlist"]
    D -- "Yes" --> F{"Endpoint access permits read?"}
    F -- "No" --> G["Set access read-only per version"]
    F -- "Yes" --> H{"Spring Security permits role?"}
    H -- "No" --> I["Fix Authentication/Authorization"]
    H -- "Yes" --> J["Check base path, port, gateway, and network"]
```

## 12. Operations Checklist

- [ ] Confirmed the Modulith endpoint has the appropriate runtime dependency.
- [ ] Exposed only `health` and `modulith` over HTTP if that matches actual needs.
- [ ] Used `management.endpoint.modulith.access: read-only` when supported by the version.
- [ ] Understood that endpoint access, exposure, and Spring Security are three separate layers.
- [ ] Used a dedicated role such as `ARCHITECTURE_VIEWER` for reading the module graph.
- [ ] Used `EndpointRequest.to("modulith")` instead of hard-coding URLs when supported by Spring Security config.
- [ ] Kept a filter chain protecting business APIs when declaring a custom Actuator `SecurityFilterChain`.
- [ ] Tested unauthenticated users, viewers, ordinary users, and health probes.
- [ ] Verified unintended endpoints such as `beans`/`env` are not exposed.
- [ ] Restricted the management port via network policy/firewall; did not treat a separate port as authentication.
- [ ] Configured JMX exposure separately if the application uses JMX.
- [ ] Monitored security logs and reviewed roles/permissions as team membership changes.

## 13. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight/Actuator dependencies and JSON structure of the `modulith` endpoint.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint access, exposure, security, and `EndpointRequest`.
- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): endpoint access properties and security configuration in Boot 3.5.
- [Spring Security — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): authorizing HTTP requests with roles/authorities and request matchers.
- [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `management.endpoints.*` and `management.endpoint.*`.
