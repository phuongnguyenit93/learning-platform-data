# The graph endpoint can reveal system structure

## 1. Why is the module graph data that needs protection?

Spring Modulith helps Spring Boot applications describe application module boundaries and observe interactions between parts of the system. The module graph is very useful for architects and operations teams: it shows which modules exist, which modules depend on which, and which packages belong to each boundary.

However, that same information is also valuable to someone probing the attack surface. If an Actuator endpoint exposes the module graph to unauthorized parties, they can infer:

- Core business areas such as order, payment, identity, or inventory.
- Base packages and naming conventions in the source code.
- Dependencies between modules and notable integration points.
- Boundaries that may contain sensitive data or functionality.
- Display names, named interfaces, or interaction types exposed by the application.

For example, the `shop-service` application has the modules `order`, `payment`, `inventory`, and `customer-profile`. An attacker who learns that the payment module depends on identity or that order calls inventory gains extra clues to choose APIs, business flows, and components to investigate next. The module graph does not directly provide source code or transaction data, but it can significantly shorten the reconnaissance phase.

The lesson **"The graph endpoint can reveal system structure"** belongs to the **Security** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This module guides you in using Spring Modulith to generate application module boundary documentation and observe interactions between parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Identify architectural data that can be exposed via `/actuator/modulith`.
2. Assess the impact of exposing the module graph publicly.
3. Distinguish between endpoint access, HTTP/JMX exposure, authentication, and authorization.
4. Restrict graph read permissions using Spring Security.
5. Protect the management port with network boundaries and TLS.
6. Verify that the endpoint cannot be accessed by unauthorized callers.
7. Provide curated architectural documentation to external audiences when sharing is needed.

## 2. What can the Modulith endpoint reveal?

Spring Modulith provides an Actuator endpoint with the ID `modulith`. When the endpoint is enabled and exposed over HTTP, the default path is:

```http
GET /actuator/modulith
```

The endpoint returns a description of the detected application modules and their dependency relationships. Depending on the version and the contents of the module model, metadata may include:

| Information type | Illustrative example | Risk when exposed publicly |
| --- | --- | --- |
| Module identifier | `payment` | Hints at critical business domains |
| Display name | `Payment Processing` | Reveals functionality in human-readable form |
| Base package | `com.example.shop.payment` | Reveals package structure and code conventions |
| Dependencies | `payment → identity` | Hints at call flows and integration points |
| Parent/nested module | `parent`, `nested` (if any) | Reveals nested module structure |
| Dependency type | `DEFAULT`, `USES_COMPONENT`, or `EVENT_LISTENER` | Hints at inter-module interaction mechanisms |

The abbreviated JSON below only illustrates the structure; the actual schema depends on the Spring Modulith version:

```json
{
  "payment": {
    "displayName": "Payment Processing",
    "basePackage": "com.example.shop.payment",
      "parent": null,
      "nested": [],
    "dependencies": [
      {
        "target": "identity",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "identity": {
    "displayName": "Identity",
    "basePackage": "com.example.shop.identity",
    "dependencies": []
  }
}
```

This endpoint is not an API for reading order, customer, or payment records. Even so, architectural metadata can still help outsiders infer where sensitive functionality lives and how parts connect to one another. You should not equate "returns no business data" with "has no security risk".

### 2.1. The module graph is not a complete runtime diagram

The module graph describes module structure analyzed from code and metadata. By itself, it does not tell you:

- How many requests or events per second a module is handling.
- Whether a dependency is currently healthy or failing at the moment.
- Which user called a module.
- Which data was read or modified.
- Whether a module is currently deployed as a separate process.

This runtime information belongs to metrics, logs, traces, and deployment systems. Nevertheless, static structure is still useful enough for reconnaissance and needs read access control.

## 3. Threat model: who can read the graph and what can they do?

Treat the module graph as an internal information asset. Identify users, access paths, and consequences before exposing the endpoint:

| Actor | Legitimate need | Risk if granted overly broad permissions |
| --- | --- | --- |
| Developer on the team | Understand module dependencies and boundaries | May view more detail than needed for their scope of work |
| Architect | Review the application-wide module graph | Architectural documentation copied outside |
| SRE/on-call | Investigate incidents and inspect structure | Administrative endpoint accessed from an untrusted network |
| Prometheus/monitoring agent | Scrape required metrics | Scrape credentials could be reused to read other endpoints if permissions are broad |
| Public API user | Usually no need to read the graph | Can perform architectural reconnaissance and pick attack targets |
| Attacker with leaked credentials | No legitimate need | Exploits the graph to map out the system |

Key risks:

1. **Information disclosure:** packages, module names, and dependencies are leaked.
2. **Reconnaissance:** attackers prioritize modules containing payments, authentication, or personal data.
3. **Trust boundary exposure:** dependencies can hint at which modules access sensitive data or functions.
4. **Blast-radius expansion when credentials leak:** a monitoring account with broad permissions can read additional administrative metadata.
5. **Leakage via secondary environments:** staging, preview, or test deployments may use looser exposure configurations than production.

You do not need to assume every module name is a secret. The level of protection depends on the system, organizational policy, and architectural sensitivity. However, the endpoint should have a clear owner, audience, and access policy.

## 4. Four control layers that must be configured separately

An Actuator endpoint is only secure when the appropriate control layers are applied together:

| Layer | Configuration/mechanism | Role |
| --- | --- | --- |
| Endpoint availability/access | `management.endpoint.modulith.access` and `management.endpoints.access.*` on supported versions | Whether the endpoint is allowed to exist and allow read operations |
| Exposure | `management.endpoints.web.exposure.*` and `management.endpoints.jmx.exposure.*` | Whether the endpoint is published over HTTP/JMX |
| Authentication/authorization | Spring Security, identity provider, role/authority | Who is calling and whether the caller has permission to read the graph |
| Network boundary | Management port, bind address, firewall, ingress, network policy | Which networks can send requests to the management server |

```mermaid
flowchart TD
    A["Request to /actuator/modulith"] --> B{"Endpoint access allows read?"}
    B -- "No" --> X["Endpoint unavailable"]
    B -- "Yes" --> C{"Exposed over this protocol?"}
    C -- "No" --> Y["No endpoint mapping"]
    C -- "Yes" --> D{"Network policy allows?"}
    D -- "No" --> Z["Request blocked at network boundary"]
    D -- "Yes" --> E{"Authenticated?"}
    E -- "No" --> U["401 Unauthorized"]
    E -- "Yes" --> F{"Has authority to read module graph?"}
    F -- "No" --> V["403 Forbidden"]
    F -- "Yes" --> G["200 OK + module graph"]
```

These layers do not replace one another:

- Exposing an endpoint does not grant permissions to users.
- `read-only` does not authenticate the caller.
- Spring Security cannot allow reading an endpoint that has not been exposed.
- A separate management port does not automatically create authorization.
- A firewall does not replace role-based access if multiple user groups access the management network.

## 5. Expose the endpoint only when genuinely needed

By default, Spring Boot only exposes the `health` endpoint over HTTP and JMX. The `modulith` endpoint only appears on the corresponding protocol when exposure is configured. Even so, keep an explicit allowlist to prevent another environment's configuration from accidentally widening exposed endpoints.

If an internal dashboard or architecture team needs the module graph over HTTP, use an allowlist:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,modulith"
```

In this configuration, HTTP only publishes health and modulith. Endpoints such as `beans`, `env`, `configprops`, or `heapdump` are not opened over HTTP by the allowlist above.

Avoid:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
```

Opening all endpoints increases the administrative surface that must be protected. An endpoint that does not directly modify data can still disclose configuration, beans, packages, or runtime details.

### 5.1. If you do not need the graph at runtime, do not expose it

If the architecture team only needs the module graph in a build pipeline or internal documentation, you can leave `modulith` unexposed over HTTP:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

The module graph can be generated during the build process or in appropriate internal documentation. You do not have to provide a runtime endpoint to every audience simply because the framework is capable of exposing that endpoint.

If your Spring Boot version supports endpoint access properties, you can disable the endpoint:

```yaml
management:
  endpoint:
    modulith:
      access: none
```

When using `management.endpoints.access.default: none`, you must explicitly grant access to endpoints you still want to use. Access properties were introduced in Spring Boot 3.4; for older versions, use an exposure allowlist and Spring Security.

An endpoint set to `none` access is excluded from the application context. If you only want to change the exposed protocols, use exposure `include`/`exclude`; the two mechanisms serve different purposes.

### 5.2. Restrict the endpoint to read-only

If you need the endpoint to view the graph without write operations, you can configure:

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

`read-only` describes the type of operation allowed on the endpoint. It does not mean everyone is allowed to read it. You still must configure authentication and authorization at the HTTP layer or restrict network access.

## 6. Control exposure over JMX

`management.endpoints.web.exposure.*` only controls HTTP. If the application has JMX enabled, you must check JMX exposure separately.

You can use an allowlist:

```yaml
management:
  endpoints:
    jmx:
      exposure:
        include: "health"
```

Or exclude Modulith specifically from JMX:

```yaml
management:
  endpoints:
    jmx:
      exposure:
        exclude: "modulith"
```

If JMX is not used, consider disabling JMX according to your deployment configuration. Do not conclude an endpoint is protected just because the HTTP URL returns 404; the endpoint may still be exposed over another protocol.

## 7. Authorize reading the module graph with Spring Security

Suppose an organization has the roles:

- `ARCHITECTURE_VIEWER`: allowed to read the module graph.
- `ACTUATOR_ADMIN`: allowed to access other administrative endpoints per a separate policy.
- `USER`: only uses business APIs.

Regular users do not need the role to read the graph. Grant least-privilege permissions per job function, avoiding sharing a broad administrative role across developers, monitoring, and business applications.

### 7.1. Dedicated SecurityFilterChain for Actuator Modulith

Example with Spring Boot 3.x:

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
class ModulithEndpointSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain modulithSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher(EndpointRequest.to("modulith"))
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().hasRole("ARCHITECTURE_VIEWER")
            )
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

Matching by endpoint ID avoids hard-coding the `/actuator/modulith` path. This approach also adapts better if the management base path is changed.

With Spring Boot 4.x, the `EndpointRequest` package is moved to:

```java
import org.springframework.boot.security.autoconfigure.actuate.web.servlet.EndpointRequest;
```

Check the import for your actual Boot version. The authorization rule can keep the same idea.

`hasRole("ARCHITECTURE_VIEWER")` checks the `ROLE_ARCHITECTURE_VIEWER` authority. If your identity provider issues authorities without the `ROLE_` prefix, use `hasAuthority(...)` with the exact granted value.

HTTP Basic in the example illustrates the matcher and role. Production should integrate an identity provider/SSO or OAuth2 Resource Server according to organizational standards, use TLS, and manage credentials centrally.

### 7.2. Protect business APIs as well

When an application declares a custom `SecurityFilterChain`, Spring Boot Security auto-configuration yields control of HTTP security configuration. Therefore, you need a separate chain for business APIs or to preserve existing security configuration:

```java
@Configuration(proxyBeanMethods = false)
class ApplicationSecurity {

    @Bean
    @Order(2)
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

This is a minimal example. In a real project, preserve existing policies such as OAuth2 resource server, CSRF, CORS, session, route authorization, and exception handling. Do not replace the entire application security configuration with this short example without review.

### 7.3. The authentication provider must issue roles from a trusted source

The `ARCHITECTURE_VIEWER` role must come from a trusted authentication source:

- SSO/identity provider mapping architecture groups to roles.
- LDAP/Active Directory or a centralized user store.
- JWT claims mapped by a converter into Spring Security authorities.
- UserDetailsService in test environments or appropriate internal applications.

Do not grant roles solely based on client-sent headers, query parameters, IP headers not verified by a trusted gateway, or self-declared usernames.

## 8. Separate the management port and restrict network access

You can place Actuator on a separate port:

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

The endpoint will then be located by default at:

```text
http://localhost:9091/actuator/modulith
```

A separate port lets you apply firewalls, ingress rules, security groups, or Kubernetes NetworkPolicies to administrative traffic. However, a separate port does not authenticate callers by itself and should not be exposed to the Internet just because it differs from the application port.

If the endpoint only needs local access on the same host/network namespace:

```yaml
management:
  server:
    address: 127.0.0.1
    port: 9091
```

Only bind loopback when Prometheus, probes, and administrative tools run in the same network namespace or have a suitable local proxy. If monitoring runs from another pod/host, loopback may cause scrapes to fail.

Network layers to consider:

- Only allow monitoring/operations subnets or workloads to access the management port.
- Do not publish the management port through a public ingress/load balancer.
- Use TLS between clients and management endpoints.
- Restrict source IPs/workload identities per deployment environment.
- Keep Spring Security authorization even when network policies already restrict sources.
- Separate Modulith read permissions from permissions to access other Actuator endpoints.

## 9. Do not use CORS or an IP allowlist as authorization

CORS is a mechanism that controls whether a browser is allowed to read a cross-origin response. It does not stop curl, service-to-service clients, or attackers from sending HTTP requests directly. Do not use CORS as an endpoint authentication layer.

An IP allowlist helps reduce which sources can connect, but it does not identify users/roles inside the network. An internal network may host multiple teams, workloads, and credentials. Combine network boundaries with authentication and authorization.

Similarly, merely hiding Actuator links from a web page or omitting URLs from documentation is not a security control. Endpoints require server-side policies.

## 10. When architecture must be shared, create curated documentation

There are cases where partners, external developers, or support teams need to understand part of the architecture. You should not grant read access to the entire production endpoint just to share a few modules.

You can create a separate published document:

1. Select the exact modules and dependencies that need to be published.
2. Remove internal packages, implementation names, and unnecessary details.
3. Use high-level logical names if package/domain names are sensitive.
4. Describe only the required integration contracts.
5. Review with the owner and security before release.
6. Host the documentation where the access policy matches the target audience.

For example, documentation for a partner might describe:

```text
Order API
  -> Inventory availability contract
  -> Payment authorization contract
```

This document does not need to publish the `com.example.shop.payment.internal` package, implementation classes, or the full runtime dependency graph. If a graph needs to be shared, export a curated version from your pipeline/internal docs and inspect the content before publishing.

By default, Spring Modulith does not redact sensitive packages or dependencies in the endpoint. If a public representation is needed, design a dedicated output and review its contents before releasing it externally.

## 11. Test that the endpoint does not expose the graph to unauthorized callers

Tests must cover both valid and invalid callers. Example using MockMvc, Spring Security Test, and the Actuator endpoint exposed in the test profile:

```groovy
dependencies {
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.security:spring-security-test"
}
```

Unauthenticated test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ModulithEndpointSecurityTests {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCallerCannotReadModuleGraph() throws Exception {
        mvc.perform(get("/actuator/modulith"))
            .andExpect(status().isUnauthorized());
    }
}
```

Authenticated test without the required role:

```java
@Test
@WithMockUser(roles = "USER")
void ordinaryUserCannotReadModuleGraph() throws Exception {
    mvc.perform(get("/actuator/modulith"))
        .andExpect(status().isForbidden());
}
```

Allowed role test:

```java
@Test
@WithMockUser(roles = "ARCHITECTURE_VIEWER")
void architectureViewerCanReadModuleGraph() throws Exception {
    mvc.perform(get("/actuator/modulith"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.inventory").exists());
}
```

The example above assumes the module identifier `inventory` exists in the test application and the JSON response has a corresponding key. Adjust assertions according to the actual graph/schema of the Spring Modulith version in use.

### 11.1. Test an unexposed endpoint

If production policy does not require the Modulith endpoint over HTTP, the test profile should verify that requests do not return the module graph. Status may be 404 when the endpoint is not exposed or not available; check Actuator configuration for your exact version.

```java
@Test
void moduleGraphIsNotExposedWhenNotRequired() throws Exception {
    mvc.perform(get("/actuator/modulith"))
        .andExpect(status().isNotFound());
}
```

Do not check only the status code. You can also verify that the response body does not contain internal module/package names. If there is a separate management port, test the management server or deployment-level network policy as well.

### 11.2. Test other Actuator endpoints

Do not accidentally open `beans`, `env`, or `configprops` when granting a role to view Modulith. Verify:

| Request | Expected result |
| --- | --- |
| Anonymous → `/actuator/modulith` | 401 or unmapped per policy |
| USER → `/actuator/modulith` | 403 |
| ARCHITECTURE_VIEWER → `/actuator/modulith` | 200 |
| ARCHITECTURE_VIEWER → `/actuator/env` | Not allowed / not exposed |
| ARCHITECTURE_VIEWER → business APIs | Per API role/policy, not automatically granted |

Actual results depend on exposure, access properties, security chain, and gateway. Tests should run against a configuration as close to production as possible.

## 12. Distinguish 401, 403, and 404 when investigating

| HTTP status | Common meaning | Action |
| --- | --- | --- |
| `200 OK` | Endpoint is available and caller is authorized | Verify body contains only expected metadata |
| `401 Unauthorized` | Unauthenticated or invalid credentials | Check authentication entry point/token |
| `403 Forbidden` | Caller is authenticated but lacks role/authority | Check role mapping and request matcher |
| `404 Not Found` | Endpoint not exposed, unavailable, or wrong path | Check dependencies, endpoint access, exposure, base path, and port |
| Connection refused/timeout | Request could not reach the management server | Check bind address, network policy, firewall, and port |

Do not use 404 as the sole measure to "hide" an endpoint. Someone with network access or another protocol may still reach it if the endpoint is exposed elsewhere.

## 13. Audit and operate access permissions

The graph endpoint may not change often, but access permissions must be managed across personnel and workload lifecycles:

- Record access logs for management endpoints per system policy.
- Monitor denied requests and unusual access sources.
- Assign roles via groups/identity provider, avoiding long-lived manual assignments.
- Review the `ARCHITECTURE_VIEWER` list periodically.
- Revoke roles when developers/on-call engineers switch teams or leave the organization.
- Use dedicated credentials for monitoring; do not share human user tokens.
- Restrict monitoring permissions to endpoints actually needed for scraping.
- Do not write tokens, passwords, or sensitive data into logs.
- Review exposure and security chains when adding dependencies/starters or upgrading Spring Boot.
- Check HTTP, JMX, management port, ingress, and service mesh.

If the endpoint is called through a gateway, ensure the gateway does not strip or overwrite identity information improperly. Do not trust role headers from clients unless the gateway has authenticated and signed/recorded those headers per security design.

## 14. Checklist for protecting the module graph

- [ ] Clearly define who needs to read the module graph and for what purpose.
- [ ] Treat module identifiers, display names, packages, and dependencies as internal metadata requiring control.
- [ ] Do not expose `modulith` over HTTP if there is no runtime need.
- [ ] Use an allowlist for Actuator HTTP endpoints.
- [ ] Check JMX exposure separately.
- [ ] Use endpoint access `read-only` or `none` when supported by your Spring Boot version.
- [ ] Grant a dedicated role such as `ARCHITECTURE_VIEWER`.
- [ ] Protect business APIs as well when declaring a custom SecurityFilterChain.
- [ ] Use a trusted identity provider to issue authorities.
- [ ] Do not treat CORS, hard-to-guess URLs, or IP allowlists as authorization.
- [ ] Separate the management port and restrict network sources.
- [ ] Use TLS for management traffic.
- [ ] Do not publish the management port through a public ingress.
- [ ] Create curated architectural documentation if external sharing is needed.
- [ ] Test anonymous users, regular users, viewers, and unexposed endpoints.
- [ ] Verify response bodies do not contain metadata beyond expected scope.
- [ ] Periodically review roles, access logs, and endpoint exposure.

## 15. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): the `modulith` endpoint, module graph, and exported data.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint access, exposure, HTTP/JMX, and security.
- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): endpoint access properties, exposure, and permission restrictions.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request matchers, roles, and authorities.
- [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `management.endpoints.*`, `management.endpoint.*`, and management server.
- [OWASP — Information Exposure](https://owasp.org/www-community/vulnerabilities/Information_exposure): risk of information disclosure through application interfaces and responses.
