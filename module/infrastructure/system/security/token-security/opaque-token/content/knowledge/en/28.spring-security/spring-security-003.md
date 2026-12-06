# SecurityFilterChain

## 1. What problem does SecurityFilterChain solve?

When an HTTP request arrives at a Java application using **Spring Security**, the request should not be passed straight into `@RestController` only to arbitrarily check tokens inside each endpoint. Spring Security organizes a chain of **security filters** to perform functions such as finding credentials, authenticating, handling session/security context, handling errors, and deciding access permissions before the request reaches business logic.

In an **OAuth 2.0 Resource Server (RS)** application using **opaque access tokens**, the key responsibilities of the security filter chain are:

1. Receive incoming API requests and locate the Bearer token via supported transport mechanisms.
2. Use `OpaqueTokenIntrospector` to query the **Authorization Server (AS)** about the token.
3. Create an authenticated `Authentication` only when the token is accepted by the AS.
4. Check authorization rules: route, HTTP method, authorities/scope.
5. Ensure the business API also checks **resource-level and tenant permissions**.
6. Reject requests with missing tokens, invalid tokens, or insufficient permissions according to the contract.

**SecurityFilterChain** is the configuration that describes **which filters protect a group of requests and which policies they operate under**. It neither issues new tokens nor acts as a token database.

For example, the Client sends:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_demo_access_token
```

A Spring Boot RS can validate the token through the AS:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as Spring Security Filter Chain
    participant AS as Authorization Server
    participant API as Tasks Controller / Service
    C->>F: GET /api/tasks/42 + Bearer T
    F->>F: Resolve Bearer token
    F->>AS: POST introspection(token=T) + RS credential
    AS-->>F: active=true, aud, scope, sub, exp
    F->>F: Authentication + authorization policy
    alt Token và quyền đều hợp lệ
        F->>API: Chuyển request với SecurityContext
        API->>API: Kiểm task ownership / tenant
        API-->>C: 200 hoặc kết quả nghiệp vụ
    else Thiếu / sai token hoặc thiếu quyền
        F-->>C: 401 / 403 theo trường hợp
    end
```

This lesson belongs to the **Spring Security** chapter, topic **SecurityFilterChain**, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module objective is to understand opaque access tokens in OAuth 2.0, distinguish them from JWTs, see how the RS introspects tokens, and design scope, audience, expiration, revocation, caching, and safe fault tolerance.

> **Principle:** `SecurityFilterChain` helps organize authentication and authorization at the **HTTP boundary**, but it does not replace checking appropriate issuer/audience/token metadata, per-object permissions, and revocation policies. **`active=true` does not mean "allowed to call every API."**

## 2. Learning objectives

After this lesson, the learner can:

1. Explain the roles of `SecurityFilterChain`, `FilterChainProxy`, `BearerTokenAuthenticationFilter`, and `OpaqueTokenIntrospector`.
2. Distinguish **matching a filter chain** from **authorization matching a route**.
3. Configure Spring Boot 3.x / Spring Security 6.x as an OAuth 2.0 RS using **opaque token introspection**.
4. Understand when Spring Security returns **401 Unauthorized** and **403 Forbidden**.
5. Use `hasAuthority("SCOPE_...")` properly with scopes from the introspection response.
6. Create multiple `SecurityFilterChain` beans with `@Order` and a safe fallback to avoid unprotected endpoints.
7. Recognize the limits of default configuration: audience/issuer/tenant/object policies still require additional design per contract.
8. Distinguish `oauth2ResourceServer().opaqueToken()` and `oauth2ResourceServer().jwt()`.
9. Apply stateless session policy, CSRF/CORS, and authentication entry points suitable for each Client type.
10. Test filter chains, role/scope rules, invalid introspection, outages, caching, revocation, and multi-chain matching.
11. Diagnose common errors without logging raw tokens, Client secrets, or sensitive introspection payloads.

### 2.1. Version scope

The **Java Servlet** code snippets illustrate **Spring Boot 3.x and Spring Security 6.x**, using the lambda DSL. Some APIs may be changed or marked deprecated in newer version lines; **verify the API against the version in use before copying into production**. The principles of filter-chain selection, resource-server authentication, and authorization here remain useful when upgrading.

**Reactive WebFlux** uses `SecurityWebFilterChain` and a different API stack; it does not use Servlet's `HttpSecurity` configuration directly.

## 3. Clear roles: Client, AS, and Resource Server

| Component | Responsibility | Inside RS SecurityFilterChain? |
|---|---|---|
| **OAuth Client** | Requests tokens from AS, sends access tokens to the API. | It is the caller, not an RS filter. |
| **Authorization Server** | Issues tokens, stores state, handles introspection/revocation. | No; it is another system or a separate application. |
| **Resource Server** | Protects data/APIs, verifies tokens and authorization. | **Yes**, this is the application configured in this lesson. |
| **SecurityFilterChain** | Selects filters for requests and configures security policy. | **Yes**, one or more beans in the RS. |
| **Controller/Service** | Executes business logic after appropriate auth/authz. | Sits behind the filter chain; still needs object authorization. |
| **Token store/cache** | Provides token state, reduces latency per policy. | Usually in the AS or cache layers, not automatically SecurityFilterChain. |

The RS must not issue refresh tokens or treat a refresh token as an access token. A typical opaque access token is presented via:

```http
Authorization: Bearer <opaque-access-token>
```

Do not put raw access tokens in URL query/path for new APIs. If middleware accepts tokens from multiple locations, you must understand transport risks and the Bearer contract under RFC 6750.

## 4. Distinguishing Spring Security components

### 4.1. `SecurityFilterChain`

An interface representing the **set of filters applied to a request**. An application can configure one `SecurityFilterChain` bean for all routes, or multiple beans for different API groups.

### 4.2. `FilterChainProxy`

The central component of Spring Security that finds the **first matching filter chain** for a request in order and runs that chain's filters.

### 4.3. `DelegatingFilterProxy`

The bridge between servlet filter infrastructure and the Spring-managed security filter chain. Developers typically do not manually register individual `BearerTokenAuthenticationFilter` instances in the servlet container; configure `HttpSecurity` and let Spring Security manage it.

### 4.4. `BearerTokenAuthenticationFilter`

Extracts the bearer token from the request via `BearerTokenResolver`, creates an authentication request, and delegates to `AuthenticationManager`. It does not decide all business permissions on its own.

### 4.5. `OpaqueTokenAuthenticationProvider` and `OpaqueTokenIntrospector`

In opaque-resource-server support, the provider uses `OpaqueTokenIntrospector` to verify the token. The introspector contacts the AS (or a trusted source depending on implementation) and returns `OAuth2AuthenticatedPrincipal` with attributes/authorities.

### 4.6. `SecurityContextHolder` and `Authentication`

Upon successful authentication, principal info and authorities are placed in the security context so downstream layers can read them during the request. This is the **authentication context of the current request**, not a promise that session state must be persisted permanently.

### 4.7. `AuthorizationFilter`

Evaluates authorization policies for HTTP requests, such as `hasAuthority("SCOPE_tasks:read")`. Method security can add controls at the controller/service layer.

### 4.8. `AuthenticationEntryPoint` and `AccessDeniedHandler`

Components that produce responses when credentials are missing/invalid and when already authenticated but lacking permissions. For Bearer APIs, this is usually based on HTTP `WWW-Authenticate: Bearer` and RFC 6750 error semantics.

## 5. Detailed request flow through the filter chain

```mermaid
flowchart TD
    A[HTTP Request] --> B[DelegatingFilterProxy]
    B --> C[FilterChainProxy]
    C --> D{Filter chain nào match trước?}
    D -->|API chain| E[BearerTokenAuthenticationFilter]
    D -->|Fallback chain| F[Policy của fallback chain]
    E --> G{Có Bearer token hợp lệ?}
    G -->|Không có / sai| H[Authentication entry point 401 hoặc deny]
    G -->|Có| I[OpaqueTokenAuthenticationProvider]
    I --> J[OpaqueTokenIntrospector / AS]
    J --> K{Token được xác minh?}
    K -->|Không| H
    K -->|Có| L[Authentication và SecurityContext]
    L --> M[AuthorizationFilter]
    M --> N{Method / scope / request policy đạt?}
    N -->|Không| O[AccessDeniedHandler 403]
    N -->|Có| P[Controller và Business Authorization]
    P --> Q[HTTP Response]
    F --> R[Health permit hoặc deny other requests]
```

This is a **logical diagram**, not the exact full order of every filter that all Spring Security versions require. Spring Security also has many other filters (exception translation, header handling, anonymous authentication, security context, etc.).

### 5.1. Receiving the Bearer token

`BearerTokenAuthenticationFilter` normally reads `Authorization: Bearer T`; with Spring Security's default configuration, URI-query access tokens should not be enabled for convenience. Customizing `BearerTokenResolver` to accept Bearer tokens from `?access_token=...` is discouraged.

### 5.2. Introspection

The AS verifies the token is active under policy and returns allowed metadata. If the AS cannot verify due to timeout/5xx, the RS should not treat the token as active.

### 5.3. Creating principal and authorities

Spring Security converts the response into an authenticated principal and authorities, where OAuth scopes are usually represented with the `SCOPE_` prefix.

### 5.4. Authorization at the HTTP layer

Rules check request path, method, and authorities. Routes permitted in the chain may not require a token; protected routes must have a token and the right authority.

### 5.5. Authorization at the business layer

Checks whether the user has permission for the **object ID**, tenant, action, workflow state, and data policy. `scope=tasks:read` does not automatically allow reading someone else's task.

## 6. Preparing the Spring Boot project

Example of a **Servlet application** running Java 17 with Spring Boot 3.x.

### 6.1. Maven dependencies

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
```

Boot dependency management will manage compatible versions if the project uses the proper BOM/parent. **Do not pin this example version as the latest version**; in practice, check Spring Boot and Spring Security compatibility in your project.

### 6.2. Equivalent Gradle Kotlin DSL

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Configuring the dependency does not turn the application into an AS; it enables **Resource Server** support. The token endpoint and introspection endpoint are still implemented by the AS.

## 7. Configuring `application.yml` for opaque tokens

In Spring Boot 3.x, you can configure:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Example deployment environment values:

```text
OAUTH2_INTROSPECTION_URI=https://auth.example.com/oauth2/introspect
OAUTH2_INTROSPECTION_CLIENT_ID=tasks-rs
OAUTH2_INTROSPECTION_CLIENT_SECRET=<secret-luu-o-secret-manager>
```

**Never commit Client secrets to the source repository, Docker image, logs, or configuration screenshots.** Introspection credentials are the **RS's identity when querying the AS**, distinct from the access token sent by the Client to the RS.

### 7.1. Endpoint and TLS

- `introspection-uri` must be a **trusted AS** endpoint, using HTTPS and properly configured/controlled.
- Do not take the introspection URL from query parameters, token body, or unverified metadata to avoid sending tokens to an attacker host.
- The AS must authenticate/authorize `tasks-rs` before disclosing metadata.
- Verify TLS trust, hostname, and certificate chain; do not disable verification to fix environment issues.

### 7.2. Secrets and per-environment configuration

Separate development/staging/production credentials, use a secret manager, and grant least-privilege read access. Do not put documentation sample secrets into real environments. When rotating RS introspection credentials, coordinate between AS and RS to avoid downtime and ensure there is never a fail-open window.

### 7.3. Boot auto-configuration and application-declared chains

Boot can automatically provide resource-server security defaults when a project only declares properties. **When defining a custom `SecurityFilterChain`, you must explicitly specify `oauth2ResourceServer(...opaqueToken...)` for the API chain that needs Bearer authentication**, rather than implicitly expecting the default chain to still protect the API.

## 8. Minimal and safe SecurityFilterChain for the Tasks API

Example:

```java
package example.tasks.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Chỉ dành cho API stateless thuần Bearer;
            // KHÔNG copy vô điều kiện nếu route dùng session cookie.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/actuator/health")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .requestMatchers(HttpMethod.POST, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:write")
                .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:delete")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

This configuration is **a single chain applied application-wide** when no other chain has a higher-priority matcher. It proactively protects declared routes and denies everything outside permitted routes.

### 8.1. Why put `denyAll` at the end?

`anyRequest().denyAll()` creates a **default deny**: newly added endpoints will not be automatically allowed just because no one has written an authorization rule yet. For APIs with many routes, `authenticated()` can be used for a general route set if full authorization exists in the next layer, but `authenticated()` must not be treated as permission to perform every operation.

### 8.2. Why `permitAll` does not mean the API has no filters

`permitAll()` allows matching requests to proceed without requiring an authenticated principal at the authorization rule. Requests may still run through other security filters in the chain, including the Bearer token filter if the request carries credentials. **A request with an invalid Bearer token to a public endpoint can still be processed by the authentication filter and return an error.** If you want public endpoints to completely skip OAuth filters, designing a separate chain may be appropriate.

### 8.3. Why `SCOPE_` matters

Default opaque token support maps OAuth scopes to `GrantedAuthority` instances prefixed with `SCOPE_` by default. `scope=tasks:read` is the scope string, while `SCOPE_tasks:read` is the authority name to use in Spring Security rules.

### 8.4. Do not habitually substitute role for scope

`hasRole("ADMIN")` typically relies on the `ROLE_ADMIN` convention. It is **not equivalent** to `hasAuthority("SCOPE_tasks:delete")` and does not automatically turn an OAuth scope into a role. There must be an explicit policy when converting claims/metadata into authorities.

### 8.5. Deny unreviewed routes

In the example, `PUT /api/tasks/42` does not match GET/POST/DELETE and is rejected by `denyAll`. This is an intentional choice; when adding PUT, design its scope, ownership, method security, and dedicated tests.

## 9. Request matchers and authorization matchers diagram

Two API constructs are easily confused:

- `http.securityMatcher("/api/**")`: decides **whether this chain is selected for the request**.
- `authorizeHttpRequests(...requestMatchers("/api/tasks/**")...)`: decides **what permission a request belonging to the selected chain requires**.

### 9.1. Select chain first, check rules second

```text
Incoming HTTP request
  |
  v
Spring Security FilterChainProxy
  |
  +-- first SecurityFilterChain matching RequestMatcher
          |
          +-- run filters in selected chain
                  |
                  +-- AuthorizationFilter applies rule order
```

**Only the first matching filter chain is used**; filters or authorization rules from two chains are not combined for a single request.

### 9.2. Ordering of authorization rules

Place specific rules before broad rules:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
        .hasAuthority("SCOPE_tasks:delete")
    .requestMatchers(HttpMethod.GET, "/api/tasks/**")
        .hasAuthority("SCOPE_tasks:read")
    .anyRequest().denyAll()
)
```

Do not do this:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
        .hasAuthority("SCOPE_tasks:delete")
    .anyRequest().denyAll()
)
```

A broad `permitAll()` rule placed first can render subsequent rules **ineffective** for the requests it already matched.

### 9.3. Pattern matching must be verified per version

Spring Security supports multiple `RequestMatcher` implementations with different semantics depending on environment and configuration. Do not assume `"/api/*"` and `"/api/**"` cover the same URLs. Check all of the following:

- `/api/tasks` and `/api/tasks/42`.
- Trailing slash and path normalization.
- `GET`, `HEAD`, `POST`, `PATCH`, `DELETE`.
- Servlet context path/forward/error dispatchers.
- Actual Actuator routes and management port configuration.
- URL-encoded or unusual URLs modified by proxies.

**Testing exact request matchers** is part of security acceptance tests.

## 10. Multiple SecurityFilterChains and `@Order`

An application may need:

- API chain: `/api/**` using opaque tokens.
- Public health chain: a few truly public endpoints.
- Admin chain: stronger authentication/policies.
- Default fallback chain: denies all undeclared requests.

A safe example separating **API Bearer** from **fallback**:

```java
package example.tasks.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class MultiChainSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .requestMatchers(HttpMethod.POST, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:write")
                .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:delete")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/actuator/health")
                .permitAll()
            .anyRequest().denyAll()
        );
        return http.build();
    }
}
```

**Use only one of the two illustrative configurations** `SecurityConfig` or `MultiChainSecurityConfig` in the same demo; do not copy both verbatim and create overlapping chains.

### 10.1. Why is a fallback needed?

If every chain uses a narrow `securityMatcher` and **no final chain matches remaining requests**, a request can fall **outside Spring Security's protection**. This is especially dangerous when developers add new endpoints outside the `/api/**` prefix.

The fallback does not have to accept Bearer tokens; its minimum job is **preventing undeclared routes from running through as public**.

### 10.2. @Order is not authorization rule priority

`@Order(1)` orders **`SecurityFilterChain` beans**; the order of `requestMatchers` orders **authorization checks within the selected chain**. Do not confuse the two priority layers.

### 10.3. Overlapping filter chain matchers

If chain A matches `/**` at `@Order(1)`, the API chain at `@Order(2)` may **never be used**. The result could be the API mistakenly using session form-login policy or failing to introspect tokens as designed.

### 10.4. Distinguish Actuator health and management endpoints

Do not open all of `/actuator/**` with `permitAll` just because a health check is needed. Other endpoints such as environment, metrics, config, or heap dump can disclose sensitive information. Open only the necessary health endpoint, and verify the actual management base path/port and exposure configuration.

## 11. Where does opaque token introspection happen?

`BearerTokenAuthenticationFilter` and the authentication provider coordinate authentication. The introspector is the touchpoint with the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-tasks-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_access_token
```

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "tasks-web-bff",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

`token_type_hint=access_token` is an optional **hint** under RFC 7662; the AS must not trust the hint alone and skip checking the actual token type. Introspection client authentication/authorization belongs to the AS.

### 11.1. Response `active=false`

```json
{
  "active": false
}
```

The token is not confirmed active by the AS. The RS must reject it, without inferring from a minimal response whether the token was expired, revoked, unknown, or withheld from the caller.

### 11.2. Errors that are not equivalent to `active=false`

| Result | Meaning | Handling |
|---|---|---|
| HTTP 200, `active=false` | AS does not accept the token for the caller. | Authentication fails. |
| HTTP 200, `active=true` | Token is active per AS and policy. | Proceed to check metadata/authorization. |
| AS HTTP 401/403 for introspection caller | RS credentials are invalid/unauthorized. | **Dependency/auth configuration error**, fail closed. |
| AS HTTP 5xx or timeout | Cannot verify token. | Fail closed; depending on custom error mapping, may return 503. |
| TLS handshake/certificate failure | Connection path is untrusted. | Do not disable TLS verification; fail closed. |
| Malformed JSON response, `active="true"` | Verification contract is untrusted. | Reject and investigate integration. |

Do not claim that **Spring always returns 503 by default** when the AS fails. The actual HTTP status depends on exception handling and customization; the core security rule is **never let a request through if the token cannot be verified**.

### 11.3. How are scopes mapped to authorities?

If the AS returns:

```json
{
  "active": true,
  "scope": "tasks:read tasks:write"
}
```

Spring Security opaque-resource-server support can produce authorities:

```text
SCOPE_tasks:read
SCOPE_tasks:write
```

Each authority is a string name; do not assume that if scope contains `tasks:read`, `hasRole("tasks:read")` will automatically match.

### 11.4. Data types from introspection

An `OAuth2AuthenticatedPrincipal` has attributes like `scope`, `aud`, `exp`, `client_id`, `sub`. Internal representations may have already been converted to `Instant`, `Collection`, or other types depending on the introspector. **Do not hard-cast** `aud` to String or `exp` to Long without checking the contract/library version.

## 12. What Spring does by default vs. what the application must still do

| Need | Default component support | What the application must still decide |
|---|---|---|
| Extract Bearer token | `BearerTokenAuthenticationFilter`. | Allowed token transport channels, proxy headers. |
| Check `active` via AS | `OpaqueTokenIntrospector`. | Endpoint/caller auth and outage handling. |
| Create principal + scope authorities | Opaque resource-server integration. | Custom claim mapping, roles/scopes per policy. |
| Protect method/path routes | `authorizeHttpRequests`. | Matcher order, default deny, HTTP methods. |
| Return auth/authz errors | Authentication entry point/denied handler. | Error contract, correlation, no internal leakage. |
| Audience matches RS | **Do not assume opaque defaults automatically check `aud` per resource.** | Add audience validation in a trusted introspector/authorization policy. |
| Issuer/trust domain | Config trusted introspection endpoint. | Multi-AS trust, `iss`/issuer policy. |
| Appropriate token type | Verify per AS/introspection contract. | Prevent refresh/ID tokens from being used as access tokens. |
| Tenant/object permission | Cannot be inferred from `active=true`. | Business authorization at service/data layer. |
| Replay protection for Bearer access token | Bearer tokens can be reused across requests. | Sender constraint/TTL/anomaly response when needed. |
| Instant revocation across all RSs | Not guaranteed by the filter chain. | Cache TTL/invalidation, SLO, AS consistency. |
| Safe introspection caching | **Do not assume built-in caching exists by default for every request.** | Design cache key, TTL, invalidation, negative caching. |

**Key takeaway:** Spring Security is a **request protection framework**; it does not automatically replace all decisions of the OAuth authorization server and domain authorization.

## 13. Audience validation: do not check only `active=true`

Suppose the AS holds a token:

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "scope": "billing:read",
  "sub": "user-42"
}
```

If the token is sent to the **Tasks API**, the RS must reject it even if the AS returns `active=true`. Otherwise, an attacker holding a token meant for Billing could attempt **token substitution** against Tasks.

### 13.1. Check exact audience

Do not check like this:

```text
actualAud.startsWith("https://tasks-api.example.com")
```

Because `https://tasks-api.example.com.attacker.test` is not the Tasks API. Compare exact identifiers per contract, supporting `aud` as either a String or an array when the contract allows.

### 13.2. Where to validate audience?

Reasonable approaches:

- A **custom/decorating `OpaqueTokenIntrospector`** that performs post-introspection validation before returning the authenticated principal.
- An **`AuthorizationManager`** or authorization policy mechanism with access to the principal's verified attributes.
- Having the AS filter introspection responses by authenticated RS audience, while the RS still maintains an **explicit trust contract** and performs necessary resource binding checks.

Do not place the `aud` check inside an interceptor that runs after the controller has already performed sensitive actions.

### 13.3. Validation pseudocode

```text
function introspectAndValidate(token):
    principal = delegate.introspect(token)

    if principal not verified/active:
        fail authentication

    if not expectedAudienceExactlyIn(principal.aud, TASKS_API_AUDIENCE):
        fail authentication

    if not trustedIssuerContext(principal.iss, configuredAS):
        fail authentication

    if tokenTypeNotAllowed(principal.token_type):
        fail authentication

    if expiryEvidenceInvalidOrDeadlinePassed(principal.exp):
        fail authentication

    return principal
```

This is **architectural pseudocode**. Some introspection fields are optional under RFC 7662, so policy must decide which fields are **mandatory for Tasks** and whether an alternative trusted source exists when metadata is missing. Do not accept a request just because `aud` is absent without another resource binding.

## 14. Example custom `OpaqueTokenIntrospector` with audience binding

An example for **Spring Security 6.x with `NimbusOpaqueTokenIntrospector`**; recheck class/constructor compatibility with your specific Spring Security version (later versions may provide a replacement class or change APIs):

```java
package example.tasks.security;

import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;

@Configuration
public class IntrospectionSecurityConfig {

    private static final String EXPECTED_AUDIENCE =
        "https://tasks-api.example.com";

    @Bean
    OpaqueTokenIntrospector audienceCheckingIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret
    ) {
        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            Object aud = principal.getAttribute("aud");
            if (!audienceIncludes(aud, EXPECTED_AUDIENCE)) {
                throw new OAuth2IntrospectionException(
                    "Token not accepted for this resource"
                );
            }

            return principal;
        };
    }

    private static boolean audienceIncludes(
        Object aud, String expected
    ) {
        if (aud instanceof String value) {
            return expected.equals(value);
        }
        if (aud instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

**Explanation:**

- `delegate.introspect(token)` performs verification against the AS.
- Reads `aud` from the **verified** principal.
- Compares audience by exact type and identifier, rejecting missing/wrong audience.
- Does not implicitly allow when `aud` is null, wrong type, or issuer/AS is untrusted.
- Does not log raw tokens or full introspection JSON in exceptions.

### 14.1. Example limitations

This is **a single audience-check snippet**, not a complete implementation of issuer, token type, expiration, multi-tenant, sender binding, availability, caching, and observability policies. In a real product, all security invariants must be combined.

If using a newer introspector class instead of `NimbusOpaqueTokenIntrospector` in another version, replace only the **delegate implementation**; the audience check logic must retain the same meaning and be tested.

### 14.2. Avoid a global introspector with the wrong audience

If a Spring application simultaneously serves Tasks and Billing via **two different chains**, a `OpaqueTokenIntrospector` bean hardcoded to the Tasks audience can cause Billing to always be rejected or create the wrong policy. You should:

- Use the appropriate introspector per chain inside each chain's DSL.
- Or authorize via `AuthorizationManager`/route using the verified `aud`.
- Or separate applications/RSs along resource boundaries.

**Resource audience is a property of where the API is protected**, not an arbitrary String sent by the Client in the request.

### 14.3. Custom authorities must be controlled

An introspection response may contain `roles`/`permissions` as extensions. Do not automatically convert every unprotected string into `ROLE_ADMIN`; map only from a verified AS, with matching issuer/tenant/client and a reviewed policy. OAuth scopes are not an entire RBAC system.

## 15. Reading authenticated principal info in a Controller

In the RS, a controller can receive `Authentication`:

```java
package example.tasks.api;

import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tasks")
public class TasksController {

    @GetMapping("/me")
    public Map<String, Object> me(Authentication authentication) {
        // Chỉ minh họa truy cập principal.
        // Không trả full principal attributes ra public API trong production.
        return Map.of(
            "principalName", authentication.getName(),
            "authenticated", authentication.isAuthenticated()
        );
    }
}
```

**This is a demo**, not complete authorization logic. `authentication.getName()` may reflect `sub` or the principal name according to the converter; do not treat it as an email/user ID that is consistent across all issuers.

### 15.1. Do not return the introspection payload directly from an API

`OAuth2AuthenticatedPrincipal` can contain `sub`, `client_id`, `scope`, and custom metadata. If a debug endpoint returns `authentication.getPrincipal().toString()` or all attributes, it may leak profile or token metadata to the Client.

### 15.2. Who does the principal actually represent?

With `client_credentials`, the principal may represent a **Client/service**, not an end user. Do not assume `authentication.getName()` is a user account for querying data.

## 16. Method security and object-level permissions

HTTP security such as:

```java
.requestMatchers(HttpMethod.GET, "/api/tasks/**")
    .hasAuthority("SCOPE_tasks:read")
```

only protects **the operation type**; it does not prove that token `user-42` is allowed to view `task-99` belonging to `user-77`.

### 16.1. Enable method security

```java
package example.tasks.security;

import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
```

### 16.2. Check ownership

```java
package example.tasks.service;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class TaskQueryService {

    @PreAuthorize(
        "hasAuthority('SCOPE_tasks:read') and " +
        "@taskPermission.canRead(authentication, #taskId)"
    )
    public TaskDto readTask(String taskId) {
        // Tầng repository vẫn giới hạn tenant và object.
        return findAuthorizedTask(taskId);
    }

    private TaskDto findAuthorizedTask(String taskId) {
        // Phần truy vấn domain chỉ minh họa.
        throw new UnsupportedOperationException("Implement domain lookup");
    }
}
```

`TaskDto` and `taskPermission` are **hypothetical application components** that must be implemented/registered separately; the snippet illustrates authorization placement, not a standalone buildable project.

### 16.3. What must `taskPermission.canRead(...)` check?

- Trusted principal/issuer/tenant are mapped properly.
- The task exists in the caller's tenant.
- Owner/team membership and the read action are permitted.
- Sensitive/locked/archived data policies, if any.
- Do not trust `X-Tenant-ID` or `userId` from the Client as the sole source of authority.

**`@PreAuthorize` also does not replace DB query policies** if the service can be called from another path or objects are read via queries that do not filter by tenant. Defense in depth helps reduce BOLA/IDOR.

## 17. 401 and 403: distinguishing authentication from authorization

| Scenario | Typical HTTP | Explanation |
|---|---|---|
| No Bearer token sent to protected API | `401 Unauthorized` | No suitable authenticated principal. |
| Unknown, expired, or revoked token | `401 Unauthorized` | AS does not accept the token, or token validation failed. |
| Malformed Bearer token/wrong transport | `400` or `401` per RFC/profile and parser/error handler. | Not necessarily a revoked grant. |
| Active token but missing `SCOPE_tasks:read` | `403 Forbidden` | Authenticated, but lacking authority. |
| Active token, right scope, but does not own task | `403` or safe `404` per domain policy. | Object authorization blocks it. |
| AS introspection HTTP 401 due to wrong RS secret | Cannot verify; fail closed. | Dependency authentication failure; do not treat as verified inactive bearer token. |
| AS timeout/5xx and no valid cached entry | Cannot verify; fail closed. | HTTP status depends on explicit exception mapping; `503` may be appropriate. |

### 17.1. Bearer challenge

Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
```

Insufficient scope example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="tasks:read"
```

These headers illustrate RFC 6750 semantics; actual formatting depends on Spring configuration and profile. Do not return information such as the raw token, user email, or details like "token belonged to user X but was revoked by admin Y" in public responses.

### 17.2. Custom error handlers must preserve boundaries

If uniform JSON API errors are needed, you can customize `AuthenticationEntryPoint` and `AccessDeniedHandler`. However, preserve:

- Distinction between missing/invalid token and authenticated-but-forbidden.
- Appropriate Bearer `WWW-Authenticate` when needed.
- Never return `200` with an embedded `error` JSON for failures.
- Never log raw tokens or full exceptions containing credentials.
- Never allow anonymous fallback after an introspection timeout.

## 18. CSRF and SessionCreationPolicy: do not disable protection in the wrong cases

### 18.1. Stateless Bearer-only API

If routes **only accept Bearer tokens explicitly placed in headers by the Client** and do not use browser cookies for authentication, disabling CSRF for the stateless API chain is usually appropriate:

```java
http
    .csrf(AbstractHttpConfigurer::disable)
    .sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
    );
```

**CSRF is not enabled or disabled based solely on the name "OAuth"**. You must check whether the browser automatically attaches credentials to requests.

### 18.2. BFF/cookie-based session

If the frontend uses session cookies to call the backend and the browser sends cookies automatically, **CSRF protection remains important** for state-changing operations. Do not copy `csrf.disable()` from a token-only API to all BFF routes.

### 18.3. Stateless does not guarantee there are no cookies at all

`SessionCreationPolicy.STATELESS` tells Spring Security not to create/use an HTTP session to obtain the SecurityContext per policy; it **does not delete all cookies or sessions created by other libraries or application code**. You must actually test `Set-Cookie`, gateways, and business code.

### 18.4. CSRF and CORS are different

- **CSRF**: prevents forged requests where the browser automatically carries credentials.
- **CORS**: controls which JavaScript origin can read cross-origin responses.
- **OAuth bearer validation**: authenticates tokens and checks authorization.

CORS does not replace token validation, and CSRF does not check scopes.

## 19. CORS when browsers call the Resource Server

If a browser Client directly calls `https://tasks-api.example.com` from another application origin, CORS must be configured appropriately for the **exact origins, methods, and headers**.

```java
@Bean
org.springframework.web.cors.CorsConfigurationSource corsSource() {
    var config = new org.springframework.web.cors.CorsConfiguration();

    config.setAllowedOrigins(
        java.util.List.of("https://app.example.com")
    );
    config.setAllowedMethods(
        java.util.List.of("GET", "POST", "DELETE", "OPTIONS")
    );
    config.setAllowedHeaders(
        java.util.List.of("Authorization", "Content-Type")
    );

    var source =
        new org.springframework.web.cors.UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
```

With the API chain, you can enable `http.cors(Customizer.withDefaults())` to integrate CORS once a valid `CorsConfigurationSource` exists.

### 19.1. Preflight requests

Browser-sent `OPTIONS` preflight requests usually **do not carry a bearer token**. CORS processing must be ordered properly so valid preflights are not wrongly blocked by authentication requirements. Do not solve this with `anyRequest().permitAll()` for the whole API.

### 19.2. Do not use wildcard CORS to "secure tokens"

CORS is not a defense against attackers using cURL or server-to-server calls with a token. `Access-Control-Allow-Origin: *` does not make a token valid, whereas overly broad CORS can expose responses to unwanted script origins when other scenarios allow it.

### 19.3. Cookies/credentials require separate policies

If using BFF cookies and browser `credentials: include`, CORS configuration for cookies needs an origin allowlist, cookie policies, and CSRF. Do not mix Cookie-based session and Bearer-only rules in the same chain without threat modeling.

## 20. Opaque tokens and JWTs: choose the right Resource Server mode

Spring Security supports both opaque and JWT Resource Servers:

```java
// Opaque:
.oauth2ResourceServer(oauth2 -> oauth2
    .opaqueToken(Customizer.withDefaults())
)

// JWT, cấu hình ở chain khác nếu ứng dụng thực sự dùng JWT:
.oauth2ResourceServer(oauth2 -> oauth2
    .jwt(Customizer.withDefaults())
)
```

**Do not swap the two snippets above arbitrarily based on whether the token has dots.** Token format and validation trust model must be defined by the AS/RS contract.

| Aspect | Opaque mode | JWT mode |
|---|---|---|
| Verification | Introspection to AS/trusted source. | Verify signature/issuer/audience/exp per JWT decoder/validators config. |
| Metadata | Principal from introspection response. | Claims inside the verified JWT. |
| Revocation before expiry | AS changes token state; RS cache, if present, adds delay. | Offline JWT requires additional status/blocklist/epoch or waiting for `exp`. |
| Dependency | AS introspection availability, network latency. | JWKS/key rotation, local verifier/claims policy. |
| Scope mapping | `SCOPE_` from introspection metadata via converter. | `SCOPE_` from JWT claims via converter. |
| Privacy | Claims are less exposed from the token value. | Signed JWT payload is typically readable; JWE differs. |

### 20.1. Correct token type at the RS

The RS must not accept **refresh tokens** or **ID tokens** in place of access tokens. AS introspection and RS must have a clear contract on token type, issuer/recipient, etc. If the AS accepts multiple token types together, define a strict enough policy; `active=true` alone is not necessarily sufficient.

### 20.2. Do not use a JWT parser to "peek at an opaque token"

Opaque tokens are not required to have JWT structure. Do not take substrings/splits, Base64-decode, or inspect format to decide what permissions a token has. Trust results from the verified AS and RS policy.

## 21. Introspection caching: SecurityFilterChain does not guarantee revocation SLOs

Opaque tokens may require a network call to the AS for every token validation; using a **cache** is a separate architectural decision.

### 21.1. What should be cached?

When the AS returns `active=true` with verified metadata, the RS may cache it briefly per policy. Requirements:

- Key based on a protected token digest, **never the raw token**.
- Partition by trusted issuer, RS/recipient/audience policy, and tenant when needed.
- TTL must not exceed remaining `exp` or the revocation staleness budget.
- Store only minimal metadata needed for authorization.
- Invalidation or bounded TTL for revoke/grant changes.
- Version/epoch/tombstone to prevent stale data from resurrecting a token.
- Bound negative cache cardinality caused by attackers sending garbage tokens.

### 21.2. Illustrative TTL formula

```text
effective_positive_cache_TTL <= min(
    configured_cache_TTL,
    remaining_token_lifetime,
    acceptable_revocation_staleness
)
```

This is not a mandatory RFC formula; it is a guardrail. If there is clock skew, asynchronous events, or multi-region replication, additional ordering/consistency evaluation is required.

### 21.3. Caching risks

| Risk | Consequence | Control |
|---|---|---|
| Token is revoked while RS cached `active=true` is still valid. | RS may accept token after AS revoke commit. | Short TTL, invalidation, and measurable SLO. |
| Cache key uses only the token, without issuer/recipient. | Cached metadata wrong for resource/tenant. | Partition trust context. |
| Cache value stores entire introspection response. | Exposes PII and excessive metadata. | Selective metadata projection. |
| Stale read writes `active=true` back after invalidation. | Token "comes back to life" in cache. | Version/tombstone/CAS. |
| AS times out so RS uses expired entry. | Fail open on untrusted data. | Never use expired positive cache per policy. |
| Negative caching for every random token. | Memory exhaustion. | Rate limiting, bounded size/TTL/admission. |

### 21.4. Caching must not decide object authorization

`scope=tasks:read` may be cached short-term, but permissions on `task-42` change independently; do not cache "user can read every task" solely from the token. Domain authorization requires appropriate data version/owner policies.

## 22. Fail closed when AS introspection has an outage

If the AS times out, the RS has no proof the token is still active. Never do:

```text
try introspection
catch timeout:
    return authenticatedPrincipal("unknown", SCOPE_admin)
```

Or:

```text
if (introspectionUnavailable) {
    skipAuthAndCallController();
}
```

This is a **fail-open vulnerability**.

### 22.1. Safety rules

- If there is a **still-valid verified cache entry** per policy, it may be used within the designed window.
- Otherwise, **fail closed**; do not grant access.
- Distinguish AS HTTP 401 for introspection credentials from `active=false` for the token.
- Do not retry infinitely on every API request when the AS fails.
- Timeouts, connection pools, bulkheads, circuit breakers, and rate limits must be configured appropriately.
- Consider `503 Service Unavailable` if the contract wants to distinguish dependency outage from invalid token, but error handling must be safely configured per Spring version.

### 22.2. Avoiding cache stampede

A single token T receiving 1,000 concurrent requests right as the cache expires can trigger 1,000 introspection calls. You can use **single-flight/coalescing** by cache key, but never reuse metadata from the wrong recipient or without checking version.

### 22.3. Both AS token store and RS cache have staleness

The RS cache is only one layer. The AS itself may also cache token metadata or read a stale DB replica. When the AS revokes a token, ensure authoritative queries, consistency for revoke state, and end-to-end measurement.

## 23. Revocation: how does the filter chain know a token was revoked?

Opaque tokens allow the AS to change the introspection answer:

```text
Trước revoke:
    introspect(T) -> active=true

AS commit revoke(T)

Sau khi RS thấy trạng thái mới:
    introspect(T) -> active=false
```

If the RS holds a stale active cache entry, it might not call the AS on the next request. This creates **revocation propagation lag**.

### 23.1. Do not confuse token expiration with revocation

- `exp`: token expires at a timestamp.
- `revoked`: invalidated before expiration.
- `inactive`: AS returns `active=false`, not always disclosing the reason.
- `RS positive cache`: a cached copy of old state still within policy TTL.

### 23.2. Revocation SLO

Suppose a product commits that the RS stops accepting revoked tokens within at most **5 seconds**. This is a **hypothetical scenario number**, not an RFC standard. The system must measure from **AS revoke commit** to **RS API deny**, covering caches, event delays, replica lag, and deployment regions.

### 23.3. Refresh family compromise

If a refresh token is stolen and reused, the AS may revoke the refresh family/grant. That **does not automatically make every access token at every RS inactive instantaneously**; cascade policies and introspection/cache behavior must be clearly defined.

### 23.4. Avoid bypassing the security chain to "fix slow revocation"

Do not move token checks out of `SecurityFilterChain` only to check "token exists in local cache" without version/expiry/revoke policy. That can make revocation harder.

## 24. Authentication and authorization layers in the Tasks API

A `DELETE /api/tasks/42` request requires three layers:

```text
Tầng 1 — Token validity:
    bearer token present
    AS introspection active=true
    trusted issuer / type / expiration / sender binding

Tầng 2 — OAuth authorization:
    aud includes Tasks API
    scope includes tasks:delete
    Client policy phù hợp

Tầng 3 — Business authorization:
    principal belongs to tenant of task 42
    principal can delete task 42
    task state permits deletion
```

```mermaid
flowchart TD
    R[DELETE /api/tasks/42] --> A{Token active và hợp lệ?}
    A -->|Không| A1[401]
    A -->|Có| B{Issuer và audience Tasks đúng?}
    B -->|Không| B1[401]
    B -->|Có| C{SCOPE_tasks:delete?}
    C -->|Không| C1[403]
    C -->|Có| D{Tenant / ownership / policy hợp lệ?}
    D -->|Không| D1[403 hoặc safe 404]
    D -->|Có| E[Thực thi DELETE]
```

Layer 3 is what the framework cannot accurately infer from `scope` alone; it requires the application's domain model and authorization logic.

## 25. Multi-tenant and multiple Authorization Servers

In an enterprise, the Tasks API may serve multiple tenants or integrate with multiple ASs. If each tenant uses a different issuer, a single `OpaqueTokenIntrospector` hardcoded to one AS may be insufficient, yet **you must not automatically trust an issuer declared by the Client**.

### 25.1. SSRF and token leakage risks

Do not do:

```text
GET /api/tasks
X-Introspection-URL: https://attacker.example/introspect
Authorization: Bearer T

RS:
    POST raw T tới URL trong X-Introspection-URL
```

If the RS trusts the header, an attacker can make the RS send the raw bearer token to an untrusted host.

### 25.2. Proper multi-AS design

- Maintain a configured or verified-discovery registry of trusted issuers/tenants.
- Select the AS based on **authenticated** routing/domain/tenant context.
- Separate introspection credentials per issuer with least privilege.
- Verify response issuer/binding per contract.
- Partition caches by issuer, tenant, and resource.
- Test that a token issued by AS-A is not automatically valid at a resource trusting only AS-B.

### 25.3. `client_id` is not a user

`client_id` identifies the Client that initiated the grant according to AS info; it does not prove the bearer presenter is the original Client or the user owning the object. With client credentials, the principal is a service; with authorization code, there may be a user subject.

## 26. Custom authorities and role mapping: beware of privilege escalation

The AS may return a custom field:

```json
{
  "active": true,
  "scope": "tasks:read",
  "roles": ["TASKS_VIEWER"],
  "tenant_id": "tenant-A",
  "aud": "https://tasks-api.example.com"
}
```

If the application converts `roles` into Spring authorities, you must:

- Trust only verified introspection responses from an authenticated AS.
- Check issuer/tenant/client and schema/types.
- Have an allowlist of roles the RS recognizes.
- Never map arbitrary strings in tokens/requests into `ROLE_SUPER_ADMIN`.
- Check object/tenant permissions at the domain layer.
- Have unit tests for nonexistent roles, duplicate roles, malformed JSON, and privilege escalation attempts.

### 26.1. Scope and role are two different axes

A user with role `TASKS_ADMIN` may be issued a token with only `tasks:read` for a specific Client. The RS should not use the role to expand scope beyond the grant; the intersection between **OAuth grant** and **domain permission** must be clearly defined.

## 27. SecurityFilterChain and protecting auxiliary paths

Besides `/api/tasks/**`, review:

- `/actuator/**`: expose only necessary endpoints.
- `/error` and error dispatchers: do not leak internal stacktraces/token metadata.
- `/swagger-ui/**`, `/v3/api-docs/**`: access permissions per environment/policy.
- `/internal/**`: do not assume internal paths are safe if the gateway is bypassed.
- `/admin/**`: strong authentication and per-target authorization.
- Static resources/callback routes if in the same app: do they need different CSRF/session handling?
- Servlet forwards: verify filter chain/security context behavior across different dispatcher types.

### 27.1. "No filter chain matches" is a vulnerability

If a new API adds `/v2/tasks` while chains only protect `/api/**` and there is no fallback, requests can bypass Spring Security. Always test new routes.

### 27.2. Gateway auth does not replace backend trust boundaries

If the API Gateway already introspected the token and attached `X-Verified-Subject`, the backend should trust that header only over a trusted authenticated channel, with header sanitization and no direct bypass path. Do not accept identity headers from the Internet.

### 27.3. Reverse proxies and header handling

Proxies may alter or drop the `Authorization` header or route requests to the wrong endpoint. Test hop-by-hop transport, TLS, headers, and response codes; do not work around issues with query tokens.

## 28. Protecting sensitive information when logging SecurityFilterChain

Do not log:

- Raw `Authorization: Bearer T`.
- Raw RS Client secrets used for introspection.
- Token strings or token responses in exceptions.
- Full introspection JSON containing `sub`, email, device, or unnecessary metadata.
- Full URLs/queries if they contain access tokens/callback codes.

### 28.1. Structured security logging

```json
{
  "event_type": "resource_server.authorization_decision",
  "request_id": "req-93",
  "route_template": "/api/tasks/{id}",
  "http_method": "DELETE",
  "issuer_partition": "auth-main",
  "client_category": "web-bff",
  "auth_result": "DENIED_INSUFFICIENT_SCOPE",
  "introspection_status": "SUCCESS_ACTIVE",
  "expected_audience": "tasks-api",
  "cache_source": "MISS"
}
```

For example, omit user ID and token fingerprint if not needed for that event. If forensic correlation is required, use a protected HMAC fingerprint inside an access-controlled, retention-bounded system.

### 28.2. Spring Security DEBUG logs

In controlled development environments, DEBUG logging can help reveal which chain was selected, which rules applied, or the authentication flow. **Do not leave broad DEBUG/TRACE enabled long-term in production** without reviewing log contents and access controls in detail.

### 28.3. Exposing stacktraces and error bodies

A custom `@ControllerAdvice` can accidentally return internal exception messages to the Client. Security failures should not disclose introspection URI/secret, token ID, subject of a rejected token, or TLS path details.

## 29. Testing with MockMvc and `spring-security-test`

Tests must cover both **HTTP authorization rules** and **integration with AS introspection**. The two test layers do not replace each other.

### 29.1. MockMvc with simulated opaque token

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class TasksSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void readScopePermitsTasksRead() throws Exception {
        mvc.perform(get("/api/tasks/me")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_tasks:read")
                )))
            .andExpect(status().isOk());
    }

    @Test
    void writeScopeDoesNotImplyReadScope() throws Exception {
        mvc.perform(get("/api/tasks/me")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_tasks:write")
                )))
            .andExpect(status().isForbidden());
    }

    @Test
    void noTokenReturnsUnauthorized() throws Exception {
        mvc.perform(get("/api/tasks/me"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Note:** `opaqueToken()` is a **test request post-processor** that creates a simulated authentication/principal to test MVC authorization; it **does not replace integration tests for AS introspection**. Tests need a corresponding demo endpoint and `SecurityFilterChain` in the application context; use the correct test classes/imports for your Spring Security version.

### 29.2. Why `@WithMockUser` is not enough

`@WithMockUser` creates a mock Spring Security user, which can test method authorization but does not prove Bearer token resolution, OAuth scope mapping, or the introspection flow. For opaque token workloads, include tests simulating **Bearer tokens** alongside real tests against a mock AS.

### 29.3. Integration tests with a mock AS introspection server

Use an appropriate test HTTP server (WireMock/MockWebServer or equivalent) so the RS actually calls `POST /introspect` in the test environment:

```text
Given: client GET /api/tasks/me, Authorization: Bearer T

AS test responses:
  A. 200 {"active":true, "aud":"tasks-api", "scope":"tasks:read"}
  B. 200 {"active":false}
  C. 200 {"active":true, "aud":"billing-api", "scope":"tasks:read"}
  D. 200 {"active":true, "aud":"tasks-api", "scope":"billing:read"}
  E. HTTP 401 for introspection caller
  F. HTTP 500 / timeout
  G. malformed JSON or active="true"

Expect:
  A -> authorized if all other policies pass
  B -> 401
  C -> rejected due audience check
  D -> 403 due missing scope, if audience valid
  E/F/G -> fail closed (HTTP status per explicit mapping)
```

These abbreviated responses are only for illustrating test ideas; if the implementation also requires `exp`/issuer/token type, test data must satisfy the contract. Do not trust a mock test claiming a policy is implemented just because the test has an expected comment.

## 30. Unit tests for audience / issuer / scope policy

### 30.1. String and Collection audience

```text
Expected audience: https://tasks-api.example.com

Input "https://tasks-api.example.com"
    -> allow (khi token active và các điều kiện khác đạt)

Input ["https://tasks-api.example.com", "https://reports-api.example.com"]
    -> tùy resource policy multi-audience, ít nhất exact match

Input "https://tasks-api.example.com.attacker.test"
    -> reject

Input ["https://billing-api.example.com"]
    -> reject

Input null / unexpected type
    -> reject khi contract yêu cầu aud
```

### 30.2. Exact scope matching

```text
Grant scope: "tasks:read"
Required:    "tasks:read"       -> match

Grant scope: "tasks:read-all"
Required:    "tasks:read"       -> must NOT match

Grant scope: "tasks:read"
Required:    "tasks:delete"     -> reject

Grant scope: "billing:read"
Required:    "tasks:read"       -> reject
```

Do not use `String.contains("tasks:read")` to check scopes; parse the scope list into tokens and compare exact matches.

### 30.3. Tenant and subject

- Token for tenant A accessing tenant B task → reject.
- Token subject user 42 accessing user 77 task → reject without explicit permission.
- Token from issuer B when RS route trusts only issuer A → reject.
- Client Credentials token without user `sub` → do not allow access to user-scoped APIs by guessing.

## 31. SecurityFilterChain test matrix

| # | Scenario | Expected secure outcome |
|---|---|---|
| 1 | GET Tasks with read scope and active token. | `200` if object policy allows. |
| 2 | GET Tasks without token. | `401`. |
| 3 | GET Tasks with fake Bearer token. | `401`, no token leaked in logs. |
| 4 | GET Tasks with `active=false`. | `401`. |
| 5 | GET Tasks with write scope but missing read. | `403`. |
| 6 | DELETE Tasks with delete scope, valid object. | Allowed per domain policy. |
| 7 | DELETE Tasks missing delete scope. | `403`. |
| 8 | PATCH Tasks undeclared. | Default deny. |
| 9 | GET `/api/tasks/me` with `opaqueToken()` test processor. | Authorization rule test passes; does not count as testing network introspection. |
| 10 | AS introspection returns HTTP 401 due to wrong RS secret. | Fail closed, log dependency auth error. |
| 11 | AS introspection timeout/5xx. | Do not permit; service error per policy. |
| 12 | AS returns malformed response. | No authenticated principal. |
| 13 | `active` is string `"true"`. | Reject malformed schema. |
| 14 | Active token but aud is Billing. | Reject at Tasks. |
| 15 | Active token but missing aud per contract. | Reject or require equivalent verified binding; do not guess. |
| 16 | Aud URL has spoofed suffix `.attacker.test`. | Exact match rejects. |
| 17 | Token `exp` has passed. | Reject, including stale positive cache. |
| 18 | Token revoked, AS switched active to false. | RS rejects after propagation within SLO. |
| 19 | Token revoked, RS positive cache TTL not yet expired. | Measure revocation lag, must not exceed SLO. |
| 20 | DPoP/mTLS-bound token missing proof. | Reject if profile requires sender binding. |
| 21 | Tasks token presented at Billing API. | Billing rejects wrong audience. |
| 22 | Token with right scope but wrong tenant. | Object/tenant authorization rejects. |
| 23 | Token with right scope but does not own task. | Domain authorization rejects. |
| 24 | `client_id` from token is a confidential service. | Do not automatically treat as user subject. |
| 25 | Query request `?access_token=T` in header-only API policy. | Do not accept query fallback. |
| 26 | Request contains header token A and query token B. | Do not pick arbitrarily; reject per policy. |
| 27 | `Authorization` header stripped by proxy. | API denies, does not fail open. |
| 28 | Introspection URL altered via untrusted request header. | Do not send token to attacker host. |
| 29 | RS introspection client secret rotated improperly. | Dependency auth failure, no auth bypass. |
| 30 | Multi-chain `@Order` causes fallback to match before API. | Test catches wrong chain selection. |
| 31 | `/api/v2/**` lies outside `/api/**`. | Fallback denies or must be explicitly declared. |
| 32 | Broad `permitAll("/api/**")` before scope rules. | Security test fails, fix rule order. |
| 33 | Public health endpoint without token. | Permits exact path/method. |
| 34 | Public health endpoint with malformed Bearer token. | Result follows tested filter behavior; do not assume permit. |
| 35 | Admin endpoint outside API matcher. | Protected by admin/fallback chain, not public. |
| 36 | Actuator env/metrics endpoints. | Not unintentionally permitted. |
| 37 | Browser preflight OPTIONS to API. | CORS preflight handled properly, does not permit all other requests. |
| 38 | CSRF for cookie-based BFF. | CSRF protection active; do not copy disable from Bearer API. |
| 39 | Bearer-only stateless API. | Does not rely on session cookie to permit access. |
| 40 | Direct backend request spoofing `X-Verified-Subject`. | Untrusted-source header ignored. |
| 41 | Spring method `@PreAuthorize` on TaskService. | Insufficient permission denied even if HTTP route permits. |
| 42 | Scope `tasks:read-all`, required `tasks:read`. | Does not substring-match. |
| 43 | Custom role mapping from introspection extension. | Does not create ADMIN authority from untrusted field. |
| 44 | Two AS issuers with identical token format. | Trusted issuer context verified properly. |
| 45 | Cache key missing recipient/tenant partition. | Test catches metadata mix-up. |
| 46 | Cache stale write after revoke invalidation. | Version/tombstone prevents token resurrection. |
| 47 | AS cache/outage falls back to active=true. | Fail closed. |
| 48 | Access token TTL expired while `scope` remains cached. | Do not allow API to use expired token. |
| 49 | Anomaly token from unfamiliar IP. | Do not conclude theft from IP alone; follow policy evidence. |
| 50 | Bearer access token validly used 20 times. | Do not treat token equality as malicious replay. |
| 51 | Refresh token sent to RS. | Reject wrong token type/profile. |
| 52 | JWT ID token sent to opaque RS. | Do not accept just because token has JWT format. |
| 53 | Client logs full principal attributes. | Privacy/security tests catch PII/token metadata leakage. |
| 54 | TRACE logs contain token/secret. | Redaction/retention tests catch it. |
| 55 | AS returns scope with whitespace and multiple values. | Authority mapping matches contract. |
| 56 | Error body leaks introspection URI/credential. | Do not expose sensitive internals. |
| 57 | Health GET passes fallback, POST /actuator/health. | POST is not permitted if policy allows only GET. |
| 58 | Spring Boot auto-config replaced by custom chain. | Bearer introspection remains explicitly enabled. |
| 59 | Dispatcher/error/forward routes. | Do not create bypass violating security policy. |
| 60 | Synthetic e2e: issue → use → revoke → RS deny. | Status and scope/aud/object behavior measured up to cache SLO. |

### 31.1. Response-status-only tests are not enough

A `200` can come from the wrong chain or a mocked security context without proving a real token was verified by the AS. Tests must assert:

- Which chain matched.
- Whether AS introspection was actually called in the integration flow.
- Whether `active` and metadata responses are interpreted properly.
- Route/method/scope authorization.
- Object/tenant policy.
- No raw token logged.
- Revoked/expired tokens are actually rejected.

### 31.2. Testing the fallback

Create a dummy endpoint `/unprotected-debug` in the test app. Verify that fallback `denyAll` prevents the request from reaching controller logic. This catches vulnerabilities caused by narrow chain matchers.

## 32. Troubleshooting: common errors and root cause analysis

| Symptom | Likely cause | How to check |
|---|---|---|
| API call without Bearer still returns `200`. | Broad `permitAll`, unmatched chain, gateway bypass, test mock context. | List chains/order/matchers, send negative request. |
| Valid Bearer still returns `401`. | AS returns inactive, wrong RS credentials, custom aud reject, expired, introspection URL/TLS error. | Inspect safe status/logs/AS audit. |
| Token has `scope=tasks:read` but returns `403`. | Wrong `SCOPE_` prefix, different rule, method/business policy. | Check mapped authorities and route rules. |
| Billing token works at Tasks `200`. | Missing audience validation. | Add exact `aud` policy/tests. |
| Only one endpoint does not require a token. | Matcher pattern/method or fallback gap. | Test path normalization/HTTP methods. |
| After custom `SecurityFilterChain`, token auth stops working. | Forgot `oauth2ResourceServer().opaqueToken()`. | Check selected chain and filters. |
| AS timeout produces `401` while dashboard says token revoked. | System is conflating dependency error with inactive. | Separate error classes, audit accurately. |
| After revoke, still returns `200` for a few seconds. | RS/AS cache, propagation lag. | Measure AS commit → RS deny, TTL/SLO. |
| Browser CORS preflight fails. | Incorrect CORS integration/processing order. | Test OPTIONS and allowed origins/headers. |
| Cookie-based BFF suffers CSRF. | Copied global CSRF disable from stateless example. | Separate chains/CSRF policies. |
| Client sends token in query. | Legacy middleware accepts fallback. | Block query method, migrate to header. |
| Redirects to HTML login instead of `401` JSON. | Form-login/default security chain matched. | Check `@Order` and authentication entry point. |
| `@PreAuthorize` does not run. | Method security not enabled or invocation/proxy limitations. | EnableMethodSecurity, call through Spring proxy, test service. |
| Principal name is unexpected. | `sub`/name attribute mapping per converter. | Read trusted principal contract, do not assume email. |
| API works from edge but direct backend bypasses auth. | Gateway-only authorization, flawed network boundary. | Block direct access and untrusted verified headers. |

### 32.1. Do not fix with `permitAll()`

When `401` occurs due to an AS error, temporarily switching to `anyRequest().permitAll()` to keep uptime is **fail-open**. Instead, fix credentials, timeouts, HA, cache policies, and HTTP dependency error mapping.

### 32.2. Do not disable TLS verification

If the AS certificate fails, fix the truststore/certificate chain or endpoint host; never set `trustAllCertificates=true` in production to let introspection pass.

### 32.3. Do not log raw tokens for debugging

You may log request ID, issuer partition, outcome class, AS HTTP status, latency, and a controlled token HMAC fingerprint. Never log Bearer tokens, introspection Basic credentials, or full request headers.

## 33. Operational observability and SLOs

Suggested metrics:

| Metric | Purpose |
|---|---|
| `resource_server_auth_success_total` | Track successful authentication. |
| `resource_server_auth_failure_total{reason_class}` | Distinguish missing/malformed/inactive/dependency errors. |
| `resource_server_authorization_denied_total{route,scope_class}` | Measure insufficient permissions at RS. |
| `introspection_requests_total{issuer,outcome}` | AS introspection traffic and errors. |
| `introspection_latency_seconds{issuer}` | p95/p99 latency per AS. |
| `introspection_dependency_errors_total` | AS timeout/TLS/401/5xx separate from inactive tokens. |
| `introspection_cache_hit_ratio` | Cache impact on performance/availability. |
| `revocation_effective_delay_seconds{region}` | AS revoke commit to RS deny. |
| `security_chain_fallback_denied_total` | Detect routes not yet declared in policy. |
| `bearer_wrong_audience_total` | Detect token substitution/misrouting. |
| `authz_object_denied_total` | Track domain-level policy denials. |
| `token_credential_leakage_findings_total` | Count raw secret/token detections in traces/logs. |

Do not use raw tokens, user emails, full IPs, or token fingerprints as high-cardinality metric labels. Forensic details belong only in access-controlled audits with retention policies.

### 33.1. SLOs to separate

- **Introspection availability**: Is the AS endpoint responding validly?
- **Authentication latency**: How long do users/APIs wait?
- **Revocation propagation**: How fast is a token blocked at the RS after AS revoke commit?
- **Authorization correctness**: Are wrong `aud`/scope/tenant always rejected?
- **Log/metadata privacy**: Are raw tokens absent from out-of-scope collectors/vendors?

High uptime while allowing wrong-audience tokens into the API is not a secure system.

## 34. Code review checklist for SecurityFilterChain

1. Is the application **Servlet** or WebFlux? Is `SecurityFilterChain` vs. `SecurityWebFilterChain` used properly?
2. Which HTTP routes are covered by the chain? Is there a fallback chain?
3. Does `@Order` cause a wrong chain to match before the API chain?
4. Are `securityMatcher` and `requestMatchers` used for their intended purposes?
5. Is there an overly broad `permitAll` rule before rules requiring scopes?
6. Is `anyRequest().denyAll()` or an equivalent default deny correct?
7. Does the API chain explicitly enable `oauth2ResourceServer().opaqueToken()`?
8. Does `application.yml` have per-environment introspection URI and credentials without hardcoded secrets?
9. Does introspection use HTTPS, TLS verification, and a trusted AS endpoint?
10. Does the AS authenticate/authorize the introspection caller as the right RS?
11. Are Bearer tokens extracted from the Authorization header per contract, not URL query parameters?
12. Are `active=false`, AS 401 for RS, and AS timeouts distinguished?
13. Are scopes mapped to `SCOPE_` and compared by exact authority name?
14. Is there an exact audience check or equivalent trusted binding?
15. Are issuer/tenant/token type/expiration checked per policy?
16. Is there method/object-level authorization for resource IDs and tenants?
17. Is a Client Credentials principal ever mistaken for an end user?
18. Is CSRF decided per Client/credential type rather than globally disabled?
19. Does CORS preflight work without opening the entire API?
20. Are public health/Actuator endpoints restricted to exact methods/paths?
21. Are cache key/TTL/invalidation bound to issuer/RS/aud/expiry/revoke SLO?
22. When AS or cache is unavailable, does it fail closed?
23. Are raw tokens/secrets/introspection payloads kept out of logs and error responses?
24. Are there tests for missing token, inactive, wrong aud/scope, wrong tenant/object, outage, and multi-chain fallback?
25. Are there e2e tests verifying AS revoke commit → RS denial within SLO?
26. Was the active Spring Security version checked before copying custom introspector APIs?

## 35. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "`SecurityFilterChain` is an OAuth authorization server." | It configures HTTP request protection for the application; the RS can call AS introspection. |
| "Once `spring.security...opaquetoken` is set, custom chains always enable resource server automatically." | When defining a custom chain, ensure the resource-server DSL is explicitly configured. |
| "A request runs through all matching `SecurityFilterChain`s." | `FilterChainProxy` selects the **first** matching chain. |
| "`securityMatcher` and `requestMatchers` are the same." | The former selects the chain; the latter defines authorization rules inside it. |
| "`permitAll` first and `hasAuthority` after still blocks." | The broad rule can match first, preventing the specific rule from being evaluated. |
| "`active=true` means the token works at every RS." | Also need `aud`, issuer, type, scope, `exp`, and object/tenant policy. |
| "Opaque tokens are undecodable JWTs." | Opaque tokens do not have to be JWTs or carry self-decodable claims. |
| "`scope=tasks:read` means `hasRole("tasks:read")`." | Scopes usually become `SCOPE_tasks:read` authorities; role mapping is separate. |
| "`hasAuthority` suffices to stop users from reading others' tasks." | Business authorization/object-level checks are required. |
| "Client ID is the user identity." | `client_id` is the OAuth Client identity; grants may have no user. |
| "401 and 403 are the same." | 401 is authentication/token failure; 403 may mean authenticated but lacking permission. |
| "AS introspection timeout means the token is inactive." | Timeout means unverifiable; fail closed, do not infer status. |
| "`csrf.disable()` is always right for every OAuth app." | Consider only for stateless Bearer-only APIs; cookie sessions need CSRF protection. |
| "CORS replaces access token verification." | CORS is a browser origin policy, not bearer presenter authentication. |
| "Skipping a fallback chain is still safe." | Requests matching no chain can bypass Spring Security. |
| "An RS token works at another RS if scopes match." | Audience must match the receiving resource accurately. |
| "Opaque token introspection caches/revokes instantaneously by default." | Caching and propagation SLOs must be designed and measured separately. |
| "Offline-verified JWTs can be revoked immediately." | Offline JWTs typically need online state/blocklist/epoch or waiting for `exp`. |
| "Log token strings for easier debugging." | Raw tokens are abusable credentials; use protected forensic metadata. |
| "Enabling DEBUG resolves all issues without risk." | DEBUG/TRACE can expose internals; control data and access rights. |
| "DPoP/mTLS works just because `cnf` is present." | Proof/key/cert binding must be verified per profile. |
| "`@PreAuthorize` automatically protects all internal calls." | Proxy/self-invocation and method configuration must be understood and tested. |

## 36. Self-check questions

**1.** Is `SecurityFilterChain` responsible for issuing access tokens?  
**Answer:** No. It organizes the application/RS filters to authenticate and authorize requests; tokens are issued by the AS.

**2.** Two chains both match `/api/tasks`. Which chain runs?  
**Answer:** The **first** matching chain in Spring Security's selection order, so check `@Order` and matchers.

**3.** What is the difference between `http.securityMatcher("/api/**")` and `requestMatchers("/api/tasks/**")`?  
**Answer:** `securityMatcher` selects which **filter chain** applies; `requestMatchers` inside `authorizeHttpRequests` defines **authorization rules** for requests already inside that chain.

**4.** Should missing a token on a protected API return 401 or 403?  
**Answer:** Typically 401 due to missing authenticated principal/valid Bearer token.

**5.** Token is active but missing `tasks:delete` on DELETE; how should it be handled?  
**Answer:** 403 Forbidden/`insufficient_scope` per contract; do not check only whether the token is active.

**6.** If the AS returns `scope=tasks:read`, what authority does Spring default usually create?  
**Answer:** `SCOPE_tasks:read`; rules can use `hasAuthority("SCOPE_tasks:read")`.

**7.** A token from Billing has `active=true` and `scope=tasks:read` but aud Billing. May Tasks RS accept it?  
**Answer:** No. Must verify the expected audience or equivalent trusted binding; scope does not replace audience.

**8.** Why include `anyRequest().denyAll()`?  
**Answer:** So undeclared routes are not permitted by default, reducing mistakes when adding new endpoints.

**9.** Why is a fallback chain needed if the API chain only matches `/api/**`?  
**Answer:** Because routes outside every chain's matchers may not be protected by Spring Security; fallback establishes default deny.

**10.** Does `@Order(1)` mean the `/api/tasks` rule takes priority over the `/api/admin` rule?  
**Answer:** No. `@Order` sets priority among **chains**; authorization rules inside a chain have their own order.

**11.** AS introspection returns HTTP 401 for RS credentials. Does that prove the bearer token is inactive?  
**Answer:** No. That is an introspection caller authentication/authorization failure; the RS cannot verify the token and must fail closed.

**12.** AS times out, with no valid cache entry. Can token validation be skipped to preserve availability?  
**Answer:** No. Fail closed; service error status may need explicit configuration.

**13.** Can a Spring Boot RS use a JWT decoder and an opaque introspector interchangeably without distinguishing trust policies?  
**Answer:** Should not. Choose validation strategy by AS/RS contract and explicit routing/profile, not arbitrary token shape.

**14.** For a Browser BFF using session cookies, should you copy `csrf.disable()` from a Bearer-only API?  
**Answer:** No. Cookies are attached automatically by the browser, so the CSRF threat model differs; appropriate protection is required.

**15.** Token has the right `tasks:read` scope, and the user tries to view another user's task. Will the filter chain block it automatically?  
**Answer:** Not necessarily. Object/tenant authorization in the service/data layer and tests are required.

**16.** With `OAuth2AuthenticatedPrincipal` in a controller, should all attributes be returned in debug JSON?  
**Answer:** No. It can leak `sub`, Client metadata, scopes, or PII; expose only authorized business information.

**17.** Why must introspection caching never exceed token `exp`?  
**Answer:** Because an old `active=true` must not allow an expired token to remain usable.

**18.** Admin revokes a token at the AS. Why might the RS still accept it for a few seconds?  
**Answer:** Positive introspection caches, AS replicas/caches, and invalidation propagation. Revocation SLO must be measured.

**19.** Can a `permitAll()` public route still be processed by the Bearer filter if the request carries an invalid token?  
**Answer:** Yes. `permitAll` is an authorization rule, not removing the authentication filter from the chain.

**20.** Does testing `opaqueToken()` in MockMvc prove the server called `/introspect`?  
**Answer:** No. That test processor simulates an authenticated principal; integration tests with a mock AS or real verification endpoint are required.

**21.** If `/internal/debug` sits outside the API chain and there is no fallback, what is the risk?  
**Answer:** Requests can bypass Spring Security, leaving an unprotected endpoint.

**22.** Why does checking `client_id` alone fail to prove the presenter is a legitimate user/Client?  
**Answer:** `client_id` is OAuth Client/grant metadata, not authenticating the bearer presenter at the RS. Sender binding or other policies must be verified separately if needed.

**23.** When using a DPoP-bound access token, is `active=true` alone sufficient?  
**Answer:** No. Must verify DPoP proof/signature, method/URI, `ath`, key binding, replay rules, and appropriate authorization metadata.

**24.** What is the difference between token validation and business authorization?  
**Answer:** Validation confirms the token is trustworthy/valid; business authorization decides which operations the principal may perform on which specific objects.

**25.** What is most important when reviewing a new `SecurityFilterChain`?  
**Answer:** Ensure proper request matching and default deny, explicitly enable Bearer/introspection authentication, check issuer/audience/scope/expiry and object policy, handle failures closed, avoid leaking credentials, and include negative/integration tests.

## 37. Suggested hands-on exercises

### 37.1. Exercise 1 — Build a Tasks Resource Server

Create a Spring Boot Servlet app using the dependencies and `application.yml` above. Build:

```text
GET    /api/tasks/me         requires tasks:read
GET    /api/tasks/{id}       requires tasks:read + ownership
POST   /api/tasks            requires tasks:write
DELETE /api/tasks/{id}       requires tasks:delete + ownership
GET    /actuator/health      public health only
Other routes                 deny
```

Expected results:

- No token → 401 on protected paths.
- Active token with right aud/scope → passes HTTP layer.
- Active token with wrong aud → rejected.
- Active token missing scope → 403.
- Valid scope but wrong object owner/tenant → rejected.
- Revoked token → rejected after propagation within SLO.

### 37.2. Exercise 2 — Catch a multi-chain bug

Intentionally place the fallback matcher `/**` at `@Order(1)` and the API chain at `@Order(2)`. Run negative tests to detect that the API does not use the Bearer chain properly, then fix the order.

### 37.3. Exercise 3 — Prove fail closed

Make the AS test server return timeout/HTTP 500 when the RS introspects an uncached token. Verify the controller **does not execute** and the error response does not leak tokens/secrets.

### 37.4. Exercise 4 — Revocation SLO

Issue a synthetic opaque access token, introspect successfully, revoke at AS, keep calling multiple RS instances at permitted intervals, and record:

```text
revoke_committed_at
first_RS_rejection_time
last_RS_rejection_time
AS_cache_version
RS_cache_hit_or_miss
```

Compare these timestamps against the system SLO; do not assume "instant revocation" from an HTTP 200 on an admin endpoint.

## 38. References

- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque resource server mechanism, introspection, and scope authorities.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`, `SecurityFilterChain`, filter ordering, and chain matching.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `authorizeHttpRequests`, request matchers, and authorization.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`.
- [Spring Security Reference — Servlet Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): testing security filters, MockMvc, and security test processors.
- [Spring Boot Reference — OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html): Spring Boot security auto-configuration and resource-server support per version.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens, Client/AS/RS, scope, grants, and Client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer header, `WWW-Authenticate`, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, introspection caller authorization, and failure semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation, related grants/tokens, and impact.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): bearer protection, refresh token rotation/sender constraint, and modern OAuth threats.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource binding and token scope restriction.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT validation and comparison with opaque introspection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof/key binding, replay prevention when using DPoP.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender constraints and client authentication via mTLS.

**Conclusion:** `SecurityFilterChain` is the **critical HTTP security orchestration point** of a Spring Security Resource Server: select the right chain, authenticate Bearer access tokens with `OpaqueTokenIntrospector`, place the verified principal into the security context, and apply authorization rules per HTTP method/route. A secure configuration must have **default deny**, clear matchers/order, proper `SCOPE_` mapping, **audience and issuer trust**, object/tenant authorization, CSRF/CORS tailored to Client type, **fail-closed** AS outage handling, and SLO-measured revocation/cache policies. Combine **MockMvc authorization tests** with **real integration introspection tests**, protect logs/credentials, and never assume an `active=true` token can be used on every endpoint.
