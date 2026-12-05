# Separating Security Policies for OSB Endpoints, Dashboard, and Actuator

## 1. Why Separate Access Surfaces?

A Spring Cloud Service Broker typically serves at least three caller groups with different purposes and privilege levels:

- **Deployment platforms** call the Open Service Broker API (OSB API) to read the catalog, provision, update, bind, unbind, and deprovision resources.
- **Users or service administrators** access the dashboard to view details, manage configuration, or monitor service instances.
- **Operations teams and monitoring systems** access Spring Boot Actuator to check health, metrics, and application state.

If all three groups share a single authentication policy or the same set of permissions, a single leaked credential can expand access beyond what is needed. For example, credentials used by Cloud Foundry to call the OSB API should not automatically grant dashboard login; a dashboard account should not have permission to view heap dumps; Prometheus does not need permission to delete service instances.

With the `SPRING_CLOUD_SERVICE_BROKER` module, design these three security surfaces as three separate trust boundaries. Each surface has its own paths, authentication method, principal, permissions, session/CSRF policy, network exposure, and auditing.

```mermaid
flowchart TB
    Platform[Platform: Cloud Foundry / Kubernetes]
    User[Users / administrators]
    Ops[Operations team / monitoring systems]
    Broker[Spring Cloud Service Broker]
    OSB[OSB API: /v2/**]
    Dashboard[Dashboard: /dashboard/**]
    Actuator[Actuator: /actuator/**]
    Platform -->|Broker credential / mTLS| OSB
    User -->|OIDC / session| Dashboard
    Ops -->|Ops identity / private network| Actuator
    OSB --> Broker
    Dashboard --> Broker
    Actuator --> Broker
```

Separating endpoints is only the first step. The broker must still enforce permissions in the business layer—for example, a platform may operate only on instances belonging to that platform, and a dashboard user may view only tenants they are authorized to manage.

## 2. The Three Security Surfaces and Their Requirements

| Surface | Caller | Goal | Typical Policy |
|---|---|---|---|
| OSB API | Cloud Foundry, Kubernetes service catalog, or platform broker client | Machine-to-machine API calls per the OSB contract | HTTPS, HTTP Basic or configured broker authentication, optional mTLS, stateless, platform-scoped permissions. |
| Dashboard | Users, support, or service administrators | Interactive and administrative UI | OIDC/OAuth2 login, sessions, CSRF protection, roles, and tenant/instance authorization. |
| Actuator | Operators, monitoring, and orchestration | Health, metrics, and diagnostics | Dedicated management port/network, expose only required endpoints, OPS role or limited monitoring permissions. |

Do not share a single `admin` account across all three. Separate identity stores, or at minimum separate authentication providers, roles, and credentials by caller. When a platform credential is rotated or revoked, dashboard users and monitoring identities are unaffected.

## 3. Protecting the OSB API for Machine-to-Machine Communication

The OSB API is the interface between the platform and the broker. Requests such as `GET /v2/catalog`, `PUT /v2/service_instances/{id}`, and `DELETE /v2/service_instances/{id}` can create or destroy real resources, so endpoints must be protected by authentication and authorization.

### 3.1. Authenticating Platform Clients

A common setup is HTTP Basic Authentication over TLS. The platform sends credentials issued specifically for the broker:

```http
GET /v2/catalog HTTP/1.1
Host: broker.example.com
Authorization: Basic <base64-encoded-credentials>
X-Broker-API-Version: 2.17
Accept: application/json
```

Base64 is merely a display encoding, not cryptographic encryption. Therefore, Basic Authentication must travel over HTTPS and credentials must be stored in the platform and broker secret stores. Never write the `Authorization` header to access logs or traces.

Hardening options:

- Issue dedicated credentials per platform or per broker registration so they can be rotated/revoked independently.
- Use mTLS at the gateway or ingress if the environment supports client certificate authentication.
- Restrict source networks with firewalls, security groups, or Kubernetes NetworkPolicies.
- Rate limit and detect brute force attempts or anomalous requests.
- Rotate credentials periodically with a replacement procedure that avoids disrupting the platform.

Do not assume every OSB platform supports the same extended authentication mechanisms. Align configuration consistently across the platform, ingress, and broker; HTTP Basic over TLS is the widely compatible baseline, while mTLS or token authentication depends on specific integration capabilities.

### 3.2. Platform-Based Authorization

Successful authentication proves only that the request comes from a valid broker client. The broker must still determine whether that platform is allowed to act on the requested instance.

For example, if the broker serves multiple platforms, do not look up instances by `instance_id` alone. Lookup keys should include platform identity:

```text
platform_instance_id + service_instance_id
```

Similarly, a binding can be identified by platform, instance, and binding ID. Every retrieve, update, bind, unbind, and deprovision operation must verify this ownership relationship. Never treat `organization_name`, `space_name`, or client-supplied context as sole proof of permission.

### 3.3. OSB API Policies

- Allow only necessary OSB routes, typically under `/v2/**` or the configured base path.
- Require authentication for every route; do not leave the catalog public unless broker policy explicitly allows it.
- Use stateless sessions for machine-to-machine communication.
- Disable CSRF in the OSB security chain only when the API does not use browser cookies/sessions for authentication.
- Do not enable broad CORS on the OSB API. This is backend-to-backend communication; if a web dashboard calls it directly, reconsider the architecture and origin allowlist.
- Limit request body sizes, validate JSON Schemas, and validate parameters server-side.
- Audit resource-mutating operations without logging secrets or sensitive payloads.

## 4. Protecting the Dashboard for Users

The dashboard has a different access model from the OSB API. Users log in with personal or organizational identities, typically via OpenID Connect (OIDC) with an enterprise identity provider.

### 4.1. User Authentication

The dashboard can use Spring Security OAuth2 Login:

```java
http
    .securityMatcher("/dashboard/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/dashboard/login", "/dashboard/assets/**").permitAll()
        .anyRequest().authenticated())
    .oauth2Login(Customizer.withDefaults());
```

This is an illustrative snippet inside a separate `SecurityFilterChain`. OIDC client configuration, redirect URIs, issuer, client ID, and secret must be provided via secure configuration or a secret manager. Never hardcode client secrets in source code.

If the dashboard uses session cookies, keep CSRF protection enabled for state-changing requests such as create, edit, credential rotation, or configuration updates. Never disable CSRF application-wide simply because the OSB API is machine-to-machine.

### 4.2. Tenant and Resource Authorization

UI-level roles alone are not enough to protect data. A user with the `SERVICE_ADMIN` role must still only view instances belonging to tenants or organizations they are authorized to manage.

Example:

| Role | Grantable Permissions |
|---|---|
| `VIEWER` | View service instances and status, without viewing secrets. |
| `SERVICE_OPERATOR` | View, perform permitted operational actions, and monitor operations. |
| `SERVICE_ADMIN` | Manage plans or configuration within authorized tenants. |
| `PLATFORM_ADMIN` | Administer platform scope per dedicated policy. |

When the dashboard receives an `instance_id` from a URL, the backend must verify permission to access that instance. Do not query by ID and return data immediately; doing so introduces an IDOR (Insecure Direct Object Reference) vulnerability, allowing users to change the ID in the URL to view another tenant's resources.

### 4.3. Do Not Use Dashboard Sessions for the OSB API

The OSB API must not depend on user login session cookies. Platform clients must authenticate using machine-to-machine credentials. Likewise, a dashboard user should not be used directly as a principal to invoke internal management actions without the corresponding platform/tenant permission checks.

## 5. Protecting Actuator and Management Endpoints

Spring Boot Actuator provides operational endpoints such as `health`, `info`, `metrics`, `prometheus`, `env`, `configprops`, `beans`, `loggers`, `heapdump`, and others depending on dependencies. Some endpoints can expose configuration, environment variables, bean graphs, threads, or sensitive data.

### 5.1. Expose Only Required Endpoints

Minimal configuration example:

```yaml
management:
  server:
    port: 9001
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: when_authorized
      probes:
        enabled: true
```

This example exposes only `health`, `info`, and `prometheus`. The Prometheus endpoint only works if the application has the corresponding registry, such as the Micrometer Prometheus registry. Never add `*` to exposure in production without a clear reason and strict protections.

If the management server uses a dedicated port, restrict it to internal networks. In Kubernetes, use a NetworkPolicy to allow access only from Prometheus or the required kubelet/probes. If bound to loopback, only processes on the same host/pod or a local proxy can reach it; if bound to an internal interface, restrict that network accordingly.

### 5.2. The Health Endpoint and Health Details

The health endpoint typically needs to be probed without login, but health details can expose database names, provider addresses, or dependency statuses. Use `show-details: when_authorized` to return details only to authorized callers.

Distinguish liveness from readiness:

- **Liveness:** Whether the process is alive and can keep running.
- **Readiness:** Whether the application is ready to accept OSB requests.

Do not tie liveness to every external provider; a database provider temporarily losing connectivity does not necessarily mean the broker process must be restarted continuously. Readiness can reflect dependencies essential for accepting requests, depending on the architecture.

### 5.3. Endpoints That Should Not Be Publicly Exposed

| Endpoint | Risk If Access Is Broadly Exposed |
|---|---|
| `/actuator/env` | Can expose configuration and sensitive data if masking is misconfigured. |
| `/actuator/configprops` | Exposes configuration bound into the application. |
| `/actuator/beans` | Exposes bean structure and internal components. |
| `/actuator/heapdump` | May contain tokens, passwords, or sensitive data in memory. |
| `/actuator/threaddump` | Exposes internal details and thread states. |
| `/actuator/loggers` | Allows changing log levels if the write endpoint is enabled. |
| `/actuator/shutdown` | Can stop the application if enabled and improperly protected. |

Never expose these endpoints to the Internet or user networks. If diagnostics are needed, grant time-bound operator access, audit usage, and restrict access paths.

## 6. Organizing Spring Security with Multiple SecurityFilterChains

In a Spring MVC/Servlet application, you can define multiple `SecurityFilterChain` beans, each matching a route group with an explicit priority order. This lets each surface use its own policy.

The example below illustrates three chains for the OSB API, dashboard, and Actuator:

```java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;

@Bean
@Order(1)
SecurityFilterChain osbApiSecurity(
        HttpSecurity http,
        AuthenticationProvider osbAuthenticationProvider) throws Exception {
    http
        .securityMatcher("/v2/**")
        .authenticationProvider(osbAuthenticationProvider)
        .authorizeHttpRequests(auth -> auth.anyRequest().hasRole("PLATFORM"))
        .httpBasic(Customizer.withDefaults())
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable);
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain dashboardSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/dashboard/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/dashboard/login", "/dashboard/assets/**").permitAll()
            .anyRequest().authenticated())
        .oauth2Login(Customizer.withDefaults());
    // CSRF protection remains enabled for the browser session.
    return http.build();
}

@Bean
@Order(3)
SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher(EndpointRequest.toAnyEndpoint())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(EndpointRequest.to("health")).permitAll()
            .anyRequest().hasRole("OPS"))
        .httpBasic(Customizer.withDefaults())
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable);
    return http.build();
}
```

`osbAuthenticationProvider` must authenticate the platform client's credentials. An account with the `PLATFORM` role does not imply access to the dashboard or Actuator. The dashboard uses OIDC identities; Actuator uses operator identities or a separate monitoring mechanism.

### 6.1. Fallback Chain for Undeclared Routes

When defining custom `SecurityFilterChain` beans, do not allow unmatched routes to fall into an unclear default policy. Add a final chain to deny all undeclared routes:

```java
@Bean
@Order(99)
SecurityFilterChain denyUnmatchedRequests(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth.anyRequest().denyAll());
    return http.build();
}
```

If the application has other public routes, such as a landing page or static resources, declare them explicitly in an appropriate chain before the fallback chain. Never add `permitAll()` for all routes just to get the application to start.

### 6.2. If the Application Uses WebFlux

The `HttpSecurity` example above is for the Servlet stack. If the application runs on WebFlux, use `SecurityWebFilterChain` and `ServerHttpSecurity`; never mix both chain types in the same security configuration.

Skeleton example for a WebFlux OSB API:

```java
@Bean
@Order(1)
SecurityWebFilterChain osbApiSecurity(ServerHttpSecurity http) {
    return http
        .securityMatcher(new PathPatternParserServerWebExchangeMatcher("/v2/**"))
        .authorizeExchange(exchange -> exchange.anyExchange().hasRole("PLATFORM"))
        .httpBasic(Customizer.withDefaults())
        .securityContextRepository(NoOpServerSecurityContextRepository.getInstance())
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .build();
}
```

This is an illustrative skeleton; add a `ReactiveAuthenticationManager` or appropriate authentication mechanism along with separate chains for the dashboard/Actuator. Adjust matcher names and management endpoint protection according to the Spring Security version, Spring Boot version, and application web stack.

## 7. Independent Route and Network Configuration

Separating filter chains inside the application is not enough if the ingress or reverse proxy still exposes every route publicly. Coordinate three layers:

1. **Application security:** Spring Security enforces authentication, authorization, sessions, CSRF, and error handling.
2. **Network security:** Firewalls, private subnets, Kubernetes NetworkPolicies, or security groups restrict traffic sources.
3. **Edge security:** Ingress/API gateway routing, TLS termination, rate limits, request size limits, and blocking routes that should not be public.

A deployment can place the OSB API on a public/private ingress dedicated to the platform, the dashboard on a user ingress, and Actuator on a management port reachable only internally. You do not necessarily need to run three separate processes, but you must preserve identity and network boundaries.

When using a reverse proxy, trust `X-Forwarded-*` or identity headers only from explicitly configured trusted proxies. Never allow external clients to send headers that trick the broker into misinterpreting the scheme, host, or user.

## 8. CORS, CSRF, and Cookies

The three surfaces have different browser behaviors:

| Policy | OSB API | Dashboard | Actuator |
|---|---|---|---|
| CORS | Usually unnecessary because it is backend-to-backend. | Enable only specific origins if the frontend is on a different origin. | Usually unnecessary; restrict if browser-based monitoring is needed. |
| CSRF | Can be disabled in stateless chains not using cookies. | Keep enabled for session-based browser interactions. | For stateless machine-to-machine auth, can be disabled per chain; do not use cookie sessions. |
| Session | Stateless. | Sessions protected with appropriate Secure, HttpOnly, SameSite cookies. | Stateless or separate management auth. |
| Cookie | Do not use dashboard cookies to authenticate the platform. | Protect cookies and logout/session expiration. | Do not use dashboard cookies as operator authorization. |

Do not disable CSRF application-wide simply because an OSB endpoint handles PUT/DELETE. Policies must be scoped to the right filter chain. For the dashboard, CSRF tokens must be included on state-changing requests; CORS does not replace CSRF protection.

## 9. Managing Credentials, Secrets, and Rotation

Each surface uses a distinct credential type:

- OSB API: platform broker username/password, token, or client certificate.
- Dashboard: OIDC client secret and user identities from an identity provider.
- Actuator: operator identity, service account, or monitoring system credentials.

Credentials must be stored in a secret manager or the deployment environment's secret management system. Never commit secrets to Git, Docker images, public Helm values, or application logs.

A rotation workflow should include:

1. Issuing a new credential in the broker and the corresponding caller.
2. Allowing an overlap window if the platform supports two simultaneous credentials.
3. Updating the secret in the platform/gateway/monitoring system.
4. Verifying requests using the new credential succeed.
5. Revoking the old credential and recording an audit event.

Never reuse the same password for OSB and Actuator. When a credential is leaked, the blast radius of revocation must be as small as possible.

## 10. Per-Surface Auditing and Logging

Logs should help determine who called which endpoint and with what result, without exposing secrets.

| Surface | Fields to Log | Fields to Avoid |
|---|---|---|
| OSB API | Platform ID, route, method, instance/binding ID, operation ID, status, duration, correlation ID. | Authorization header, passwords, tokens, raw credentials maps, secret parameters. |
| Dashboard | Normalized user subject, tenant ID, action, resource ID, result, trace ID. | Session cookies, access tokens, OIDC client secrets, passwords. |
| Actuator | Operator/service identity, endpoint, timestamp, access result when auditing is needed. | Heap dumps, environment values, full configurations, or tokens. |

Use structured logging and centralized masking. For OSB request bodies, log only required fields; `parameters` may contain sensitive data depending on the service. Never log full binding responses because responses may contain credentials issued to applications.

## 11. Testing Policy Separation

Tests should not only verify that authorized callers succeed; they must verify that a principal from one surface cannot access another surface.

| Request | Identity | Expected Result |
|---|---|---|
| `GET /v2/catalog` | Valid platform credential | Allowed. |
| `PUT /v2/service_instances/{id}` | Valid platform credential | Allowed if request and instance permissions are valid. |
| `GET /v2/catalog` | Missing or invalid credential | `401 Unauthorized`. |
| `GET /dashboard/**` | Platform credential | Must not automatically log into the dashboard. |
| `GET /dashboard/**` | Valid OIDC user | Allowed after authentication and tenant authorization checks. |
| `GET /dashboard/instances/{otherTenantId}` | User outside the tenant | `403 Forbidden` or `404` per resource-enumeration defense policy. |
| `GET /actuator/health` | Permitted probe | Allowed per network policy. |
| `GET /actuator/env` | Platform credential | Denied. |
| `GET /actuator/heapdump` | Dashboard user | Denied. |
| `GET /actuator/prometheus` | Valid monitoring identity/network | Allowed per scrape policy. |
| Undeclared route | Any principal | Denied. |

With the Servlet stack, use MockMvc and Spring Security Test; with WebFlux, use WebTestClient and reactive Spring Security Test. Integration tests should run through the real filter chains to verify `@Order` precedence, matchers, and the fallback chain.

Key security checks:

- Verify CSRF remains active on dashboard POST/PUT/DELETE.
- Verify CSRF is disabled only in the selected OSB/Actuator chains.
- Verify the platform principal does not hold the `OPS` role or dashboard roles.
- Verify dashboard users cannot access Actuator.
- Verify Actuator details are not returned to insufficiently privileged callers.
- Verify the management port is unreachable from the public ingress.
- Verify logs do not contain Basic credentials, cookies, or binding secrets.

## 12. Common Configuration Mistakes

- **One chain for all endpoints:** Every caller shares the same authentication and roles, erasing boundaries between platforms, users, and operators.
- **Overly broad matchers:** An `/api/**` chain accidentally covers both the OSB API and the dashboard API. Use exact matchers and explicit ordering.
- **Disabling CSRF application-wide:** Leaves the dashboard vulnerable to CSRF simply because the OSB API needs PUT/DELETE. Scope the exception to the corresponding stateless chains only.
- **Public Actuator:** Exposing `env`, `configprops`, `heapdump`, or `loggers` to the Internet. Expose the minimum and restrict network/permissions.
- **Trusting authentication while skipping authorization:** Users log in successfully but can access another tenant's instance by changing an ID in the URL.
- **Sharing credentials:** Platform, dashboard, and monitoring share one admin account. Separate principals and rotation.
- **Protecting only at the ingress:** Internal routes remain exposed on another port or by bypassing the gateway. Enforce protection inside the application as well.
- **Missing a fallback chain:** Newly added routes accidentally lack an explicit policy.
- **Logging full requests/responses:** Can capture credentials, tokens, and sensitive parameters.

## 13. Pre-Production Checklist

1. Enumerate exact routes for the OSB API, dashboard, and Actuator.
2. Define separate principals, authentication providers, and roles for each surface.
3. Protect the OSB API with HTTPS and broker authentication; consider mTLS depending on platform capabilities.
4. Enforce platform/tenant ownership in the business layer for every instance and binding.
5. Use OIDC or an equivalent user login mechanism for the dashboard.
6. Keep CSRF enabled for dashboard sessions and restrict CORS to required origins.
7. Expose minimal Actuator endpoints; protect health details, metrics, and sensitive endpoints.
8. Place the management port on a separate network and enforce firewalls/NetworkPolicies.
9. Use multiple `SecurityFilterChain` or `SecurityWebFilterChain` beans matching the web stack.
10. Include a fallback policy for undeclared routes.
11. Store and rotate credentials via a secret manager; never share credentials.
12. Mask logs, traces, and audits, and never log secrets.
13. Test both permitted access and denied cross-surface access.
14. Monitor 401/403 responses, rate limits, authentication failures, and anomalous Actuator access.

## 14. Key Principles to Remember

- The OSB API, dashboard, and Actuator are three security surfaces with distinct callers and permissions.
- Platform credentials are only for broker-to-platform communication; never grant them dashboard or OPS rights.
- The dashboard requires user authentication and tenant/instance authorization, plus CSRF protection when using sessions.
- Actuator requires minimal exposure, a dedicated management network, and restricted operator/monitoring permissions.
- Spring Security supports multiple filter chains by path/endpoint matcher; ordering and matchers must be tested.
- If the application uses WebFlux, use `SecurityWebFilterChain`; never mix with Servlet `SecurityFilterChain`.
- Enforce separation at the application, ingress, and network layers; no single layer replaces the others.
- Credentials, cookies, tokens, and binding secrets must never appear in logs.

When each caller group can reach only the surface and resources it is responsible for, the service broker minimizes the blast radius of a leaked credential, prevents cross-tenant access, and keeps operational endpoints from becoming a backdoor into administrative APIs.
