# Access Control and Securing Architectural Data

## 1. Why Does Module Actuator Need Protection?

In a Spring Boot system using **Spring Modulith**, an application may be split into application modules such as `orders`, `inventory`, `payments`, and `notifications`. Spring Modulith allows exporting module structure through **Spring Boot Actuator** at the `/actuator/modulith` endpoint. This is a useful tool for verifying module boundaries and dependency relationships while the system is running.

However, the very data that helps engineers understand the system can also reveal internal information to unauthorized parties: module names, Java packages, existing business domains, and how they connect. Therefore, enabling Module Actuator must go hand in hand with a policy on **who can access it, via which channel, in which environment, and how the data is stored/shared**.

In the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** learning module, this topic bridges **generating application module boundary documentation** with **verifying architecture in operation**: the module graph shows structure, while event metrics/tracing/logging show runtime activity. Both groups of data can contain internal context and must be protected accordingly.

### Learning Objectives

- Identify the architectural information returned by `/actuator/modulith` and its sensitivity level.
- Distinguish **having the dependency**, **allowing the Actuator operation**, **exposing over HTTP/JMX**, **authentication**, **authorization**, and **network controls**.
- Configure read permissions following the **least privilege** principle, without treating the read-only nature of the endpoint as making it public.
- Test access control with unauthenticated accounts, unauthorized accounts, and architecture-admin accounts.
- Apply similar controls when exporting module graphs to documentation, storing logs/traces, and sharing design data.

## 2. What Information Does the Endpoint Expose?

When the `spring-modulith-actuator` library (or `spring-modulith-starter-insight`) is configured with Spring Boot Actuator, the endpoint has **ID** `modulith`. The common HTTP route is:

```http
GET /actuator/modulith
```

The actual URL also depends on the base path, management port, and Spring Boot path mapping configuration. The abbreviated data example below is illustrative:

```json
{
  "orders": {
    "basePackage": "com.example.shop.orders",
    "displayName": "Orders",
    "dependencies": []
  },
  "inventory": {
    "basePackage": "com.example.shop.inventory",
    "displayName": "Inventory",
    "dependencies": [
      {
        "target": "orders",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

Fields in the official JSON structure:

| Field | Meaning | Information That Can Be Inferred |
| --- | --- | --- |
| Module key name, e.g., `orders` | Technical identifier of the application module | Existing business surface; functional boundaries |
| `displayName` | Human-readable module name | Terminology, internal business capabilities |
| `basePackage` | Root package of the module | Source-code structure conventions, domain/team names if encoded in package names |
| `parent`, `nested` (if present) | Parent/child module relationships | How parts of the system are organized |
| `dependencies[].target` | Module that the current module depends on | Coupling directions between business areas |
| `dependencies[].types` | Dependency types: `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER` | Integration points via data types, Spring beans, or events |

The endpoint is normally **not designed to return passwords, access tokens, or complete customer data**. Even so, **architectural metadata is still an internal asset**. Outsiders can use this diagram to gather intelligence on critical components, target unauthorized probing, or combine it with other leaked information.

For example, seeing `payments` and `refunds` in the graph indicates the system has related business capabilities; package names or dependencies can help infer processing flows. That does not mean the endpoint itself has an exploitable vulnerability, but it is reason enough to restrict who can view it.

## 3. Threat Model and Authorization Principles

A protection policy must answer three questions: **what the data is, who needs to use it, and what the risk is if it is viewed or distributed out of scope**.

| Role | Legitimate Need | Appropriate Permission |
| --- | --- | --- |
| End users or clients calling business APIs | Place orders, view orders | No access to `modulith` |
| Load balancers / health probes | Check liveness/readiness state | Only necessary health endpoints, with limited detail level |
| Developers tasked with architecture verification | Read module graph to cross-check dependencies | Read-only access to `modulith` within granted environments |
| Authorized SRE/Operations team | Production diagnostics | Read permission for necessary endpoints, accessed via management network with access logging |
| Third parties or unprivileged accounts | No need | Deny |

Risks to consider:

1. **Topology/metadata exposure:** module names, packages, and dependencies exposed over public ingress.
2. **Overly broad authorization:** any authenticated user can view the graph.
3. **Side-channel leakage:** HTTP endpoint is locked down, yet JMX, proxies, exported documentation, or JSON copies remain accessible.
4. **Lack of post-download control:** JSON files, PlantUML diagrams, and dashboard screenshots are posted in public places.
5. **Confusing structure with runtime:** treating the module graph as proof that an event completed or that production data was not accessed without authorization.

Appropriate principles: **deny by default**, **least privilege**, **expose only truly needed endpoints**, **separate management traffic from user traffic**, and **audit access**.

## 4. Distinguishing Five Control Layers

In Spring Boot, an endpoint present on the classpath is **not necessarily** accessible externally. The following five layers serve distinct purposes:

| Layer | Example | Meaning |
| --- | --- | --- |
| 1. Dependency / auto-configuration | `spring-modulith-actuator`, `spring-boot-starter-actuator` | Provides and registers the endpoint when conditions match. |
| 2. Actuator access | `management.endpoint.modulith.access=read-only` | Enables endpoint operations at the Spring Boot level; `none` can exclude the endpoint from the application context. |
| 3. Exposure | `management.endpoints.web.exposure.include=health,modulith` | Controls which endpoints are published over **HTTP**. HTTP and JMX have separate exposure configurations. |
| 4. Authentication/authorization | Spring Security, role `ARCHITECTURE_READER` | Identifies who the caller is and whether they may view the endpoint. |
| 5. Network restrictions | Internal ingress, private IP, firewall, VPN, mTLS | Restricts which machines/network paths can reach the management port. |

For instance, setting `access: read-only` **does not require the caller to log in**. It only states that the endpoint is allowed to perform read operations; layers 3–5 are still needed to control who can invoke that operation.

Conversely, having `hasRole("ARCHITECTURE_READER")` in `SecurityFilterChain` while also exposing the HTTP endpoint to the Internet leaves unnecessary attack surface. Good protection relies on coordinating multiple layers.

```mermaid
flowchart LR
  U["Client / viewer"] --> N{"Via management network?"}
  N -->|"No"| X["Rejected at ingress/firewall"]
  N -->|"Yes"| E{"Endpoint exposed?"}
  E -->|"No"| Y["No HTTP route to modulith"]
  E -->|"Yes"| A{"Authenticated and authorized?"}
  A -->|"No"| Z["401 / 403"]
  A -->|"Yes"| R["GET /actuator/modulith"]
  R --> D["Module structure metadata"]
```

The diagram illustrates the control layers; actual processing order depends on proxy, container, Spring Security, and Actuator configurations.

## 5. Configuring Actuator with Minimal Scope

### 5.1. Expose Only Needed Endpoints

By default, Spring Boot only exposes `health` over HTTP (and JMX under typical configuration). To use the module graph over HTTP, proactively add `modulith` to the exposure list. Example for Spring Boot 3.5+/4.x:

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

- `management.endpoints.access.default: none` is an **opt-in** access approach in supporting versions: other endpoints are denied at the Actuator level.
- `management.endpoint.modulith.access: read-only` allows `modulith`'s read operation; it is **not** authentication configuration.
- `management.endpoints.web.exposure.include` only publishes `health` and `modulith` over HTTP, provided they were created and have access allowed.
- Use the **ID** name `modulith`; do not put the full URL `/actuator/modulith` in the `include` list.

**Version note:** the `management.endpoints.access.*` mechanism is supported in recent Spring Boot lines, such as Spring Boot 3.5/4.x. For older versions, check the corresponding documentation and use exposure configuration together with Spring Security; do not assume newer properties take effect in every version.

Do not use:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
```

in an operational environment that only needs to view the module graph. Wildcards can expose other endpoints such as `beans`, `env`, `configprops`, `mappings`, or `loggers` if they are registered and insufficiently secured. Some endpoints can read detailed configuration or mutate state. Each endpoint needs its own policy rather than overly broad group permissions just for debugging convenience.

### 5.2. Protecting Both HTTP and JMX

The two exposure channels are separate:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,modulith"
    jmx:
      exposure:
        include: "health"
```

With this configuration, `modulith` is allowed over HTTP but not exposed over JMX. If JMX is not used, you can configure `management.endpoints.jmx.exposure.exclude: "*"` per operational requirements. Locking down the HTTP URL **does not replace** JMX controls and does not prevent data already copied into another file.

### 5.3. Management Port and Address

In development or a local operational process, you can restrict the management server to listen only on loopback:

```yaml
management:
  server:
    port: 8081
    address: "127.0.0.1"
  endpoints:
    web:
      exposure:
        include: "health,modulith"
```

Then the default URL is typically `http://127.0.0.1:8081/actuator/modulith` **on the very machine/namespace running the application**. Spring Boot only allows setting `management.server.address` differently from the main address when `management.server.port` differs from the application port. Do not copy `127.0.0.1` verbatim into container/Kubernetes environments when probes or monitoring in other containers need access; choose an appropriate private interface, internal Service, and NetworkPolicy.

A separate port or private network **does not mean the caller has been authenticated**. When accessed across network nodes, HTTPS/TLS or mTLS at the appropriate layer, ingress/firewall policies, and authentication/authorization are needed.

## 6. Spring Security Example: Architecture Viewers Only

This example applies to a **servlet application using Spring Boot 3.5.x / Spring Security 6**, with an existing user authentication mechanism and an `ARCHITECTURE_READER` role. If using Spring Boot 4.x, the `EndpointRequest` package import changes; if using WebFlux, use `SecurityWebFilterChain` and corresponding matchers.

```java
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
    SecurityFilterChain actuatorChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .requestMatchers(EndpointRequest.to("modulith"))
                    .hasRole("ARCHITECTURE_READER")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

Key points:

- `EndpointRequest.toAnyEndpoint()` matches Actuator endpoints, including those with a custom base path; avoid hand-writing URL string matchers when Spring Boot provides endpoint-aware matchers.
- `EndpointRequest.to("modulith")` restricts module graph viewing permission to holders of the `ARCHITECTURE_READER` role (Spring Security checks the `ROLE_ARCHITECTURE_READER` authority for `hasRole`).
- `anyRequest().denyAll()` in the Actuator chain blocks other management endpoints even if accidentally exposed.
- The second chain protects application requests because once you define a custom `SecurityFilterChain`, Spring Boot **no longer continues applying default Actuator security**. In a real system, the application chain must be tailored to your existing login/API model.
- `httpBasic` is only an illustrative authentication method; you need a real account/role management system, **HTTPS** over networks, and must never hardcode passwords into source code or YAML. It can be replaced with OIDC/JWT/mTLS depending on your application architecture.

**Example limitations:** the sample focuses only on Actuator authorization and the principle of not leaving the application unprotected; it does not design complete CSRF, CORS, session, API token, account, and firewall policies. With a separate management port, verify that Spring Security policies take effect on the management context and actual runtime access paths. Do not treat the sample configuration as proof of production security without testing denial cases.

### Common Pitfall When Adding a Custom SecurityFilterChain

Spring Boot can automatically protect Actuator endpoints other than `health` if Spring Security is present **and** the application has not provided its own `SecurityFilterChain`. When the application declares a chain to protect business APIs, this auto-configuration backs off; therefore, you must **explicitly declare** policies for Actuator. Simply assuming "Spring Security is a dependency so all URLs are safe" is insufficient.

Furthermore, `management.endpoint.modulith.access=read-only` is not a per-user authorization mechanism. A read-only endpoint can still leak metadata if HTTP exposure and rules allow anyone to call it.

## 7. Verifying Access Control with Test Cases

After running the application with the endpoint and security configured, evaluate **each actual access path** (direct, via reverse proxy, or via management port). The HTTP statuses below describe common expectations; proxies and exception handlers may return different codes, so compare against your intended policy.

| Test Case | Request | Expectation |
| --- | --- | --- |
| Unauthenticated | `GET /actuator/modulith` with no credentials | `401 Unauthorized`, or blocked earlier at the network layer |
| Authenticated, missing role | Regular account calling `modulith` | `403 Forbidden` |
| Authenticated, with architecture reader role | Account granted `ARCHITECTURE_READER` | `200 OK` and module JSON if endpoint is available |
| Any regular user | `GET /actuator/health` | Per health policy, usually permits minimal status response |
| Unapproved management endpoints | `GET /actuator/env`, `GET /actuator/beans` | Inaccessible: `404` if not registered/exposed; or `403` if denied by authorization |
| Access from external network | Calling management port via public ingress | Unreachable, or denied by NetworkPolicy/firewall |
| JMX | Querying endpoints using a JMX client | Only endpoints permitted over JMX appear |

Local testing with illustrative commands (adjust port and account, do not put secrets in shell history):

```bash
# Call without credentials: expected to be denied.
curl -i http://localhost:8080/actuator/modulith

# Call health: check the level of detail actually returned.
curl -i http://localhost:8080/actuator/health

# Call another management endpoint: expected not to be exposed.
curl -i http://localhost:8080/actuator/env
```

To test users with and without permissions, use test credentials provisioned by your project's authentication system. In automated tests, you can use `MockMvc` with `spring-security-test` and mock accounts with/without roles; assert both the status code **and** that architectural content does not appear in denied responses. For production, test through the real ingress/host, not just `localhost` inside a container.

### Distinguishing Configuration Errors from Permission Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `404 Not Found` | Missing Modulith Actuator, endpoint not created/exposed, different base path, or masked by proxy | Check dependencies, Actuator endpoint discovery, `management.*`, and proxy routes |
| `401 Unauthorized` | Missing or invalid credentials | Check login mechanism, bearer token, HTTP Basic, middleware |
| `403 Forbidden` | Authenticated but missing role; or Spring Security/CSRF policy on another operation | Check actual role/authority and matching rule |
| Works on `localhost` but fails from dashboard | Management port bound to loopback only, firewall, container networking, ingress | Check network route and where probe/monitoring runs |
| Changed `access=read-only` yet anyone can still read | `access` governs operations, not authentication | Add Spring Security / ingress authorization |
| Locked HTTP yet someone can still see the graph | Data still available via JMX or exported JSON/diagrams were shared | Audit exposure channels and artifact storage locations |

## 8. Protecting Data After Retrieving It from Actuator

An endpoint can be tightly locked down yet information still leaks if copied into unmanaged documents. When the development team captures diagrams/module graphs or exports JSON to cross-check architecture:

1. **Classify the data:** treat packages, module names, and dependencies as internal information unless the organization has approved public release.
2. **Restrict storage locations:** store JSON/diagrams in repositories or documentation stores with appropriate ACLs; avoid pasting raw production data into public issues or open-access pages.
3. **Minimize data:** reports for partners or public docs should include only the necessary level of abstraction (e.g., "Order Processing" instead of internal packages); omit unrelated details.
4. **Control lifecycle:** track who created a snapshot, which time/environment it came from, and when it should be updated or deleted. Architecture evolves across releases, so stale graphs can mislead.
5. **Monitor access:** log access to management endpoints or documentation distribution systems at an appropriate detail level; avoid writing credentials and full sensitive JSON into access logs.
6. **Apply to other observability:** logs may contain order details; traces have URLs, span attributes, or correlation IDs; metric tags should not contain customer/order IDs. Apply appropriate access controls and retention policies to each backend.

### Module Graph and Telemetry Serve Different Purposes

| Data | Contents | Question Solved | What Needs Protection? |
| --- | --- | --- | --- |
| Module graph / Actuator | Modules, packages, dependencies | "How is the system organized?" | Architecture diagrams, internal names |
| Logs | Specific events and errors | "What happened to this order?" | Business data, user info, tokens if mislogged |
| Event metrics | Event emission rate, duration, and outcome if instrumented | "Is there a widespread incident?" | Tag sets, operational scale/rhythm, cardinality |
| Traces | Paths/spans, processing duration | "Which part of the flow is slow?" | Span metadata and attributes, correlation IDs |

For example, `/actuator/modulith` shows `notifications` depends on `orders` via `EVENT_LISTENER`; event metrics indicate `OrderPlaced` was published; traces/logs help verify whether the listener actually executed and whether errors occurred. **The module graph does not itself prove a listener succeeded**, and a sampled-out trace does not itself prove a module was never called.

## 9. Real-World Scenario: Deploying Module Actuator Safely

Suppose an e-commerce operations team wants to check why a change in `inventory` affects `orders`. They need to view the module graph in staging and occasionally cross-check against production.

Deployment plan:

1. **Staging:** add Insight starter / Modulith Actuator, expose `health,modulith` via an internal management service; grant the architecture-reader role to the development team.
2. **Production:** keep the endpoint on the management network; only on-call operations and authorized personnel can view it. You may omit exposing `modulith` in environments that have no need to read the graph.
3. **SecurityFilterChain:** isolate Actuator rules; enforce authentication and role conditions; deny remaining management endpoints; verify the business API chain.
4. **Verification:** run test cases for no credentials, missing role, valid role, public routes, and JMX; verify only the expected metadata is returned.
5. **Sharing results:** save snapshots in an internal documentation area noting environment name and release version; publish sanitized versions stripped of sensitive info only upon approval.

When investigating module communication failures, combine the module graph with logs, event metrics, and traces. Each backend needs its own access policy; do not grant access to all telemetry simply because a user has permission to view the graph.

## 10. Pre-Production Checklist

| Item | Verification Question | Passes When |
| --- | --- | --- |
| Dependencies | Does the app have the right Modulith Actuator and Boot Actuator? | Endpoint exists only where intentionally enabled. |
| Endpoint access | Is `none` or `read-only` used as required in supporting Boot versions? | Only needed operations are registered. |
| HTTP exposure | Is `health,modulith` whitelisted instead of `*`? | Only needed endpoints have routes. |
| HTTP authorization | Is there a dedicated role for reading architecture? | Users without the role are denied. |
| Custom SecurityFilterChain | Do both Actuator and business APIs have complete rules? | No gaps from Boot auto-configuration backing off. |
| Network | Is management isolated by network/ingress and appropriate TLS? | Unreachable outside permitted boundaries. |
| JMX | Has JMX exposure been audited separately? | No unintended access paths remain. |
| Data copies | Do diagrams, JSON, logs, and traces have proper storage/ACL/retention? | Unauthorized users cannot view artifacts. |
| Test results | Have `401/403/200` and real public paths been tested? | Rules behave properly in the deployed environment. |

## 11. Takeaways

- `/actuator/modulith` is a **module structure read endpoint**. Even though read-only, module names, packages, and dependencies still require protection.
- **Actuator access**, **HTTP/JMX exposure**, **Spring Security authorization**, and **network policy** are distinct layers. Combine them to control read permissions.
- Expose `modulith` only when needed; use an explicit endpoint list, dedicated roles, port/ingress controls, and test across account types.
- When defining a custom `SecurityFilterChain`, explicitly protect both Actuator and other APIs, because Boot's default Actuator security may back off.
- Protect both **copies** of the graph and telemetry (logging, metrics, tracing), and distinguish dependency structure from runtime execution paths.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): `/actuator/modulith` structure, dependency types, and Insight starter integration.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): access, exposure, HTTP/JMX, Spring Security, and endpoint protection.
- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): access/exposure syntax and Boot 3.5 `EndpointRequest` import.
- [Spring Boot — Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html): base path, separate port, and management server bind address.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying architectural dependencies during development, distinct from runtime graph read permissions.

> **Example limitation:** security configuration snippets follow Spring Boot 3.5 / Spring Security 6; depending on version and deployment architecture, package names, APIs, servlet/WebFlux runtime, networking, and authentication mechanisms may differ. Test access controls in a real environment before production use.
