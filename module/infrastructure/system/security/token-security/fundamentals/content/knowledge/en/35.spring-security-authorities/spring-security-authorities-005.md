# OpaqueTokenAuthentication: Validating Opaque Access Tokens and Mapping Authorities in Spring Security

## 1. What Is OpaqueTokenAuthentication?

An OAuth 2.0 **Resource Server** receives an access token to authenticate a request and decide whether a client/user is allowed to access an API. With an **opaque token**, the token string does not give the Resource Server enough trustworthy information to decode claims and check permissions locally. The standard implementation is to call the Authorization Server's **Token Introspection Endpoint** per RFC 7662, receive the `active` status along with server-verified attributes, and convert them into an `Authentication` and `GrantedAuthority` instances.

In the **`SECURITY_TOKEN_SECURITY_FUNDAMENTALS`** module, this mechanism connects directly to the trust model and token lifecycle: **issue access token → check state/claims/scope/audience → authorize API → expire/revoke → prevent stolen or replayed tokens**. This is how a Resource Server uses the Authorization Server's decisions to protect resources.

**Naming note:** `OpaqueTokenAuthentication` in the title is the name of the **authentication mechanism**, not the default `Authentication` result class in Spring Security Servlet. The actual classes commonly encountered are:

- `BearerTokenAuthenticationToken`: an **unverified** authentication request holding the bearer token.
- `OpaqueTokenAuthenticationProvider`: the provider that performs authentication by calling `OpaqueTokenIntrospector`.
- `OpaqueTokenIntrospector`: the interface that validates an access token via introspection and returns an `OAuth2AuthenticatedPrincipal`.
- `BearerTokenAuthentication`: the **authenticated** `Authentication` result typically placed in the Servlet Resource Server's `SecurityContext`.
- `GrantedAuthority`: a permission evaluated by Spring Security via `hasAuthority`, `hasRole`, and method security.

Do not assume you can use `new OpaqueTokenAuthentication(...)` to obtain the current user. This lesson focuses on Spring Security **Servlet** (Spring MVC, compatible Spring Boot/Spring Security versions); Reactive WebFlux uses different implementation classes.

### Learning Objectives

After this lesson, you will be able to:

1. Trace the flow from `Authorization: Bearer ...` to introspection and `SecurityContext`.
2. Distinguish access tokens, refresh tokens, JWTs, opaque tokens, ID tokens, and authentication objects in Spring.
3. Configure a Resource Server using `OpaqueTokenIntrospector`.
4. Understand the `scope` → `SCOPE_*` mapping rule and how to customize authorities safely.
5. Enforce `aud`, issuer/client, token expiration, revocation, and object-level authorization.
6. Diagnose 401/403 errors and test introspection, scopes, tenants, caching, and replay.

## 2. Architecture: From Bearer Token to Authentication

A client sends:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer 6f1d3c9e-opaque-demo-token
```

The Resource Server cannot read `sub`, `aud`, or `scope` from the token string alone. It uses a filter and provider:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant A as Authorization
    C->>F: Authorization: Bearer opaque_token
    F->>F: BearerTokenResolver extracts token
    F->>M: authenticate(BearerTokenAuthenticationToken)
    M->>P: Delegates request to provider
    P->>I: introspect(token)
    I->>AS: POST /introspect (token + client auth)
    AS-->>I: active, scope, sub, aud, exp...
    I-->>P: OAuth2AuthenticatedPrincipal
    P-->>M: BearerTokenAuthentication
    M-->>F: Authenticated Authentication
    F->>F: Stores in SecurityContext
    F->>A: Checks GrantedAuthority and policy
    A-->>C: Allows or denies access
```

| Component | Job | When is the data trusted? |
| --- | --- | --- |
| `BearerTokenResolver` | Extracts the token, defaulting to the `Authorization` header. | A newly extracted token is **not yet trusted**. |
| `BearerTokenAuthenticationFilter` | Creates the request token, delegates to the manager, stores the successful result. | After the manager returns a valid authentication. |
| `ProviderManager` / `AuthenticationManager` | Dispatches to a provider that handles the matching authentication type. | Depends on the provider result. |
| `OpaqueTokenAuthenticationProvider` | Uses the introspector to validate the token and build the authentication object. | Must rely on a trusted introspector. |
| `OpaqueTokenIntrospector` | Calls the AS or authorized verification component and receives the principal. | After the token state is verified. |
| `OAuth2AuthenticatedPrincipal` | Holds attributes, principal name, and authorities. | Attributes come from a trusted AS, still requiring additional policy checks. |
| `BearerTokenAuthentication` | Result object stored in `SecurityContextHolder`. | Represents a successful authentication. |
| `AuthorizationManager` / method security | Checks scope, role, endpoint rules, or data permissions. | Operates only on authenticated data. |

**Authentication differs from authorization.** A token with `active=true` proves valid status according to the Authorization Server; it does not prove the subject is permitted to view order 42. Spring Security can check `SCOPE_orders.read`, while the service must verify the order belongs to the right user/tenant.

## 3. Introspection Endpoint per RFC 7662

### 3.1. Request

An Authorization Server can issue an access token:

```json
{
  "access_token": "opaque_example_value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read orders.write"
}
```

The Resource Server calls introspection via HTTPS POST, typically authenticating separately with the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <ENCODED_RESOURCE_SERVER_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=opaque_example_value&token_type_hint=access_token
```

`token` is a required parameter; `token_type_hint` **is only a hint**, not a final token-type check. Tokens and Resource Server credentials must **never** be placed in frontends, logs, URL queries, or source repositories.

### 3.2. Active Response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read orders.write",
  "client_id": "web-client",
  "sub": "user-42",
  "token_type": "Bearer",
  "iss": "https://auth.example.com",
  "aud": ["orders-api"],
  "exp": 1900000900,
  "iat": 1900000000
}
```

This is a mock response. RFC 7662 does not require all of these fields to be present; the AS may return fewer attributes. If the API requires `aud` or `iss` to establish the trust domain, **missing claims must be handled explicitly**, not allowed by default.

| Field | Meaning | What the Resource Server Must Care About |
| --- | --- | --- |
| `active` | Token status according to the AS. | `false` means unauthenticated. |
| `scope` | Actual list of granted scopes. | Map to authorities per policy. |
| `client_id` | Client issued the token. | Restrict client type/business flow if needed. |
| `sub` | Subject, which may be a user or service. | Do not automatically assume this is always an end user. |
| `aud` | Target Resource Server/API. | Prevents token substitution against another API. |
| `iss` | Token issuer. | Confirms the configured trust domain. |
| `exp`, `iat`, `nbf` | Token timing metadata. | Determines TTL and time policies. |

### 3.3. Inactive Response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

HTTP 200 only means **the introspection request was processed successfully**, not that the token is valid. The AS may return `active=false` for tokens that do not exist, are expired, were revoked, or which the requester is not allowed to inspect. If client credentials used to call introspection are wrong, the AS may return HTTP 401 — that is an error of the **Resource Server against the AS**, distinct from the 401 the API returns to the caller.

### 3.4. Trust Boundaries

For `orders-api` to trust introspection results, it must:

1. Call the **pre-configured introspection endpoint** over HTTPS with proper authentication credentials.
2. Accept only tokens confirmed active by the AS and authorized for this Resource Server to inspect.
3. Verify `audience` or an equivalent resource-binding mechanism. `active=true` for a token intended for `billing-api` is not valid for `orders-api`.
4. Map roles/scopes solely from trusted responses, never from `X-Role`, query parameters, or client-supplied bodies.
5. Enforce record/tenant permissions in the business layer after authentication.

**The opaque format does not automatically prevent token copying.** Because the token is a bearer credential, anyone possessing a valid token string can replay it unless sender constraints are enforced.

## 4. Scope, GrantedAuthority, and Role

### 4.1. Default Mapping

Spring Security Resource Servers supporting introspection typically convert each scope into a `GrantedAuthority` with the **`SCOPE_`** prefix:

```json
{
  "active": true,
  "scope": "orders.read orders.write"
}
```

This yields the authorities used for authorization:

```text
SCOPE_orders.read
SCOPE_orders.write
```

Recent Spring Security versions may also add authorities indicating authentication factors, such as `FACTOR_BEARER`; do not assume the collection contains strictly two elements. Authorization evaluation must match the required authority as configured.

### 4.2. Distinguishing Scope and Role

| Concept | Example | Usage |
| --- | --- | --- |
| Scope granted by OAuth AS | `orders.read` | In the introspection response. |
| Granted authority | `SCOPE_orders.read` | `hasAuthority("SCOPE_orders.read")`. |
| Role in application domain | `ADMIN` | Can be mapped to `ROLE_ADMIN` if policy permits. |
| Role-convention authority | `ROLE_ADMIN` | `hasRole("ADMIN")` typically checks this authority. |
| Object-level permission | Order 42 belongs to tenant A | Checked at the service/domain layer. |

Never automatically treat `scope=admin` as equivalent to `ROLE_ADMIN`. If the AS provides a `roles` claim, mapping to `ROLE_*` must be explicitly declared and source-controlled. Scope names containing `.` or `:` are matched by exact authority name; do not arbitrarily transform them into other characters.

### 4.3. Endpoint Rules and Object-Level Authorization

```java
.requestMatchers("/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
```

The rule above restricts the type of API operation invoked, **not** whether the user has rights to every order. For instance, user-42 may be granted `orders.read` yet must not view tenant B's orders. The business layer must verify owner/tenant/resource ID after authentication.

## 5. Configuring Spring Boot Resource Server

### 5.1. Dependency

Maven example with Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

### 5.2. Introspection Configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-resource-server
          client-secret: SECRET_FROM_SECURE_CONFIGURATION
```

`SECRET_FROM_SECURE_CONFIGURATION` is a placeholder, not a production value. Real applications must obtain the secret from a secret manager or protected deployment environment, avoiding hard-coding in docs/repositories. This is the **introspection endpoint**, distinct from the token endpoint that issues access tokens.

When Spring Boot detects the dependency and matching configuration, it can auto-configure `OpaqueTokenIntrospector` and wire it into the filter chain. However, you still need to declare permissions for API routes.

### 5.3. SecurityFilterChain and Authorities

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .requestMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers("/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

Meaning:

- `opaqueToken(...)` enables bearer token authentication via introspection.
- `hasAuthority(...)` matches the exact authority derived from the scope.
- `anyRequest().denyAll()` blocks new routes not yet authorized.
- `permitAll()` does not require a token for `/public/**`, though if an invalid bearer token is sent, the filter may still attempt authentication and reject it per configuration.

This example illustrates the mechanism and does not replace a full design for HTTP methods, CSRF when session cookies exist, CORS, exception handling, and per-record access permissions. Do not disable CSRF globally across a website simply because an API uses bearer tokens.

### 5.4. Reading the Principal After Authentication

Spring Security Servlet typically stores `BearerTokenAuthentication` in `SecurityContext`. Controllers can inspect the name and authorities:

```java
import java.util.Map;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class WhoAmIController {
    @GetMapping("/api/whoami")
    Map<String, Object> whoAmI(BearerTokenAuthentication auth) {
        return Map.of(
            "name", auth.getName(),
            "authorities", auth.getAuthorities().stream()
                    .map(a -> a.getAuthority()).toList()
        );
    }
}
```

This is a learning endpoint only. Never expose raw access tokens, credentials, sensitive identifiers, or all claims in public responses.

Or access `OAuth2AuthenticatedPrincipal`:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/api/profile/subject")
String subject(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    String sub = principal.getAttribute("sub");
    return sub != null ? sub : principal.getName();
}
```

The second snippet is an **example method** that must be placed inside a controller with proper route configuration. `getName()` may derive from `sub` depending on the response; with client credentials, the principal may represent a service rather than a user. Verify tenant/owner independently.

### 5.5. Method Security

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {
}
```

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderQueryService {
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public String getOrder(String id) {
        // In a real application, also check permissions for this specific order.
        return "order:" + id;
    }
}
```

In Spring AOP proxy mode, self-invocation via `this.getOrder(...)` may bypass the proxy enforcing method security. Structure bean calls properly so the rule actually executes.

## 6. Customizing Authorities with OpaqueTokenIntrospector

### 6.1. Problem

Suppose introspection returns:

```json
{
  "active": true,
  "sub": "user-42",
  "iss": "https://auth.example.com",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "roles": ["orders_auditor"]
}
```

The application wants to keep `SCOPE_orders.read`, reject tokens with the wrong audience, and add `ROLE_ORDERS_AUDITOR` when the `roles` claim from the **trusted Authorization Server** actually contains `orders_auditor`.

### 6.2. Java Example

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OpaqueAuthoritiesConfig {
    @Bean
    OpaqueTokenIntrospector customIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
                .withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return token -> {
            OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

            Object aud = principal.getAttribute("aud");
            boolean accepted = "orders-api".equals(aud)
                    || (aud instanceof Collection<?> values
                            && values.contains("orders-api"));
            if (!accepted) {
                throw new BadOpaqueTokenException("Invalid audience");
            }

            List<GrantedAuthority> authorities =
                    new ArrayList<>(principal.getAuthorities());
            Object roles = principal.getAttribute("roles");
            if (roles instanceof Collection<?> values
                    && values.contains("orders_auditor")) {
                authorities.add(
                        new SimpleGrantedAuthority("ROLE_ORDERS_AUDITOR"));
            }

            return new DefaultOAuth2AuthenticatedPrincipal(
                    principal.getName(),
                    principal.getAttributes(),
                    authorities
            );
        };
    }
}
```

The three `@Value(...)` parameters pull values from the `application.yml` configuration in Section 5.2; in deployment, the secret must be managed via environment variables or a secret manager. `@Value` can be replaced with `@ConfigurationProperties` to group configuration into a typed object. Never hard-code client secrets in Java code.

**Explanation:**

1. `delegate.introspect(token)` must complete authentication with the AS before claims are used for policy.
2. `aud` is checked as either a string or a collection. If `aud` is missing, the example intentionally **fails closed**; align the introspection contract with the AS to apply the desired policy.
3. Retains default authorities from scopes, adding only an **allowlisted** role.
4. `getAttributes()` is preserved; the new principal carries the updated authorities.
5. With multiple tenants/issuers, also bind the issuer source and per-API policies, never mapping generic roles for arbitrary token sources.

Registering an `OpaqueTokenIntrospector` bean typically replaces the default auto-configuration when no explicit DSL configuration takes precedence. Verify the final configuration, as multiple beans/filter chains can cause the application to use an unexpected introspector.

### 6.3. Using the Mapped Role

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/audit/**").hasRole("ORDERS_AUDITOR")
    .requestMatchers("/api/orders/**").hasAuthority("SCOPE_orders.read")
    .anyRequest().denyAll()
);
```

This is a DSL excerpt placed inside a `SecurityFilterChain` with OAuth2 opaque token enabled. `hasRole("ORDERS_AUDITOR")` requires the `ROLE_ORDERS_AUDITOR` authority under default conventions. If the project changed the role prefix, use the corresponding value.

### 6.4. When Scope/Roles Data Deviates from the Standard

`scope` per RFC 7662 is normally a space-separated string. Some ASes may return proprietary claims such as `scp` or role lists. Do not assume arbitrary data types; write an adapter matching the API contract and fail closed when required data is missing. Never map arbitrary unvetted role names to `ROLE_*`.

## 7. How Do JWT and Opaque Tokens Differ?

| Aspect | Locally Verified JWT Access Token | Introspected Access Token |
| --- | --- | --- |
| Validation method | `JwtDecoder` verifies signature, algorithm, issuer, audience, and timestamps. | `OpaqueTokenIntrospector` calls the AS to obtain `active` and attributes. |
| Network dependency | Usually not needed per request once JWKs are cached. | Usually a network call per request, unless controlled caching is used. |
| Revocation | Requires an extra denylist/check or waiting for expiry if validated strictly offline. | Can reflect `active=false` on the next request, depending on replication/caching. |
| Spring Servlet principal | Typically `Jwt` inside `JwtAuthenticationToken`. | Typically `OAuth2AuthenticatedPrincipal` inside `BearerTokenAuthentication`. |
| Authority mapping | `JwtGrantedAuthoritiesConverter` or custom converter. | Scopes/attributes from introspection via introspector. |

**JWTs can also be introspected** if supported by the AS: the "opaque token" feature name in Spring primarily describes **validation via introspection**, without forcing the token to always be an unstructured string. Even then, audience/scope/issuer must be validated according to AS and Resource Server policy.

### Distinguishing Access Tokens, Refresh Tokens, and ID Tokens

| Credential | Correct Purpose |
| --- | --- |
| Access token (JWT or opaque) | Sent to a Resource Server with matching audience to access APIs. |
| Refresh token | Sent to the Authorization Server's token endpoint to obtain a new access token. |
| OIDC ID token | Used by an OIDC client to verify login events, not as a substitute for an access token. |
| Authorization code | Single-use credential exchanged by a client for tokens under authorization code flow and PKCE. |

A refresh token may still be active inside the AS yet **must never be used as an access token** on a business API. AS/introspection policies and Resource Servers must enforce token type and audience for the intended purpose. `token_type_hint=access_token` alone is not a strong enough security control.

## 8. Revocation, Caching, and Token Replay Resistance

### 8.1. When an Access Token Is Revoked

```mermaid
flowchart TD
    A["Receive bearer token"] --> B["Call introspection"]
    B --> C{"active=true?"}
    C -->|No| D["Reject authentication"]
    C -->|Yes| E{"Valid audience, issuer, token type?"}
    E -->|No| D
    E -->|Yes| F["Create principal and GrantedAuthority"]
    F --> G{"Sufficient scope/role and object permission?"}
    G -->|No| H["Reject authorization"]
    G -->|Yes| I["Allow API"]
```

Introspection can reflect token revocation sooner than waiting for an access token to expire, **provided the AS returns fresh state and the Resource Server does not serve stale cache entries**. Actual revocation speed still depends on the AS backend, replication lag, and cache TTL.

### 8.2. Caching and Trade-offs

| Approach | Advantage | Risk |
| --- | --- | --- |
| No introspection caching | Gets the freshest status from the AS on each request. | Network latency, high request volume, and AS dependency. |
| Short cache | Reduces load and lowers latency. | Revocation may lag within the TTL window. |
| Long cache | Increases throughput. | Larger window where revoked tokens or changed permissions remain accepted. |
| Local JWT verification | Fewer calls to the AS per request. | Requires extra revocation mechanisms or short TTLs. |

If caching, the TTL must not exceed the token's remaining lifetime when `exp` is present, nor exceed the maximum revocation policy window. Do not cache raw tokens in logs or exposed mechanisms; cache keys are also sensitive data that must be protected.

### 8.3. When the Introspection Endpoint Fails

The AS may time out, return 5xx, suffer TLS errors, or rotate credentials. Never **fail open** by allowing arbitrary tokens when verification cannot complete. Bound timeouts, monitor latency and errors, control retries/circuit breakers, and return safe failures per Spring Security configuration.

Diagnostics should log `requestId`, error category, identified client ID, latency, and endpoint; **never log** bearer tokens, refresh tokens, client secrets, or full `Authorization` headers.

### 8.4. Stolen/Replayed Tokens

Opaque tokens can still be bearer credentials: an attacker holding the token string can replay it until expiration or revocation. Layered protections must work together:

- Short access token TTLs, narrow scopes, tight audiences, and object-level permission checks.
- Protect access/refresh token storage; enforce HTTPS and keep tokens out of URLs/queries, logs, or analytics.
- Refresh-token rotation or sender constraints per policy, with reuse detection where designed.
- Monitor anomalous access, support revocation, and enforce rate-limiting policies.
- mTLS/DPoP when supported by the ecosystem; the Resource Server must verify **binding/proof**, not rely solely on `active=true`.

Not every introspected access token inherently prevents replay. Token security depends on consistent configuration across the AS, client, and Resource Server.

## 9. Diagnosing 401, 403, and Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| 401 when bearer token is missing | Endpoint requires authentication. | Check client header transmission and filter chain rules. |
| 401 for a revoked token | Introspection returned `active=false`. | Check AS status without exposing raw tokens. |
| 401 even for a "freshly issued" token | Wrong audience, introspection credentials, token type, or endpoint. | Separate AS authentication errors from Resource Server policies. |
| 403 despite `active=true` | Missing authority such as `SCOPE_orders.read`. | Inspect returned scopes, authority mapping, and route rules. |
| 403 despite correct scope | Object-level/tenant policy denied access. | Check resource ownership. |
| `hasRole("ADMIN")` always fails | Only `SCOPE_admin` exists, not `ROLE_ADMIN`. | Add explicit mapping from a trusted claim or fix the rule to match the right authority. |
| API latency spikes | Introspection on every request, slow AS, connection pool issues. | Measure SLA, configure timeouts, and cache within acceptable revocation lag. |
| Some nodes accept revoked tokens | Desynchronized caches or replication. | Monitor consistency lag and TTLs. |

These 401/403 outcomes are **typical**; exact HTTP status codes also depend on `AuthenticationEntryPoint`, `AccessDeniedHandler`, and exceptions. Never turn network failures into successful authentication to "work around" an outage.

### Pitfalls to Avoid

1. **Confusing the `OpaqueTokenAuthentication` mechanism with a result class.** In Servlet, the result object is typically `BearerTokenAuthentication`.
2. **Assuming introspection HTTP 200 is enough.** You must confirm `active=true` and matching policies.
3. **Treating `active=true` as global access.** Audience, scope, issuer/client, token type, and object permissions all matter.
4. **Confusing scope with role.** `orders.read` normally becomes `SCOPE_orders.read`, not `ROLE_ADMIN`.
5. **Mapping roles from unverified input.** Trust only claims returned by an authorized introspection source.
6. **Assuming opaque tokens cannot be stolen.** Copied bearer tokens can still be reused.
7. **Caching introspection infinitely.** Revoked tokens could continue to be accepted.
8. **Skipping object-level authorization.** Having the right endpoint scope does not authorize viewing someone else's resources.

## 10. Practical Testing

### 10.1. Sending Test Tokens to the Resource Server

```bash
# Without a token: a protected endpoint typically returns 401
curl -i https://api.example.com/api/orders/42

# Use only a test access token issued by a test Authorization Server
curl -i https://api.example.com/api/orders/42 \
  -H "Authorization: Bearer OPAQUE_TEST_ACCESS_TOKEN"
```

`OPAQUE_TEST_ACCESS_TOKEN` is only a placeholder, not a real credential. Avoid leaving access tokens or secrets in terminal history and logs.

### 10.2. Calling Introspection with a Test Resource Server Account

```bash
curl -i https://auth.example.com/oauth2/introspect \
  -u "orders-resource-server:TEST_SECRET_ONLY" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=OPAQUE_TEST_ACCESS_TOKEN" \
  --data-urlencode "token_type_hint=access_token"
```

Run only against authorized test environments and credentials. Verify `active=true` when valid, `active=false` after revocation, proper audience/scope, and avoid logging responses/tokens. Introspection credentials belong strictly on the backend, never in the frontend.

### 10.3. MockMvc `opaqueToken()`

Spring Security Test provides `opaqueToken()` to construct mock authentication, suitable for testing **authorization** without making live introspection calls:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersSecurityTest {
    @Autowired MockMvc mvc;

    @Test
    void scopeReadIsAllowed() throws Exception {
        mvc.perform(get("/api/orders/42").with(opaqueToken()
                .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void missingScopeIsForbidden() throws Exception {
        mvc.perform(get("/api/orders/42").with(opaqueToken()
                .authorities(new SimpleGrantedAuthority("SCOPE_profile.read"))))
            .andExpect(status().isForbidden());
    }
}
```

This test assumes endpoint `GET /api/orders/42` exists, returns 200 when authorized, and is not denied by owner/tenant rules. Real projects need appropriate fixtures. This test **does not verify** actual introspection requests or real revocation; write integration tests against a fake/stub introspection server to verify `active=false`, wrong audience, timeouts, wrong secrets, and error responses.

### 10.4. Testing Matrix

| Case | Response/Attributes | Expectation |
| --- | --- | --- |
| Valid token | `active=true`, `aud=orders-api`, `orders.read` | Passes authentication; granted access when object policy permits. |
| Non-existent or revoked token | `active=false` | Authentication rejected. |
| Token for another API | `active=true`, `aud=billing-api` | Rejected by audience policy. |
| Missing scope | `active=true` without `orders.read` | Typically 403 on read routes. |
| Sufficient scope, wrong owner | `orders.read` yet data belongs to another tenant | Denied at service/method security. |
| Valid role | `roles=["orders_auditor"]` from trusted AS | Has `ROLE_ORDERS_AUDITOR` when mapped properly. |
| Forged role header | `X-Role: admin` from client | Role not granted unless confirmed by introspection. |
| Refresh token used as access token | Wrong token type/audience/AS policy | Rejected. |
| AS introspection timeout | No verification result | Request not allowed through. |
| Newly revoked token still cached | Cache holds stale `active=true` | Check staleness window and TTL against SLA. |

## 11. Applied Scenarios

### Scenario A: Valid Token Yet Insufficient Permissions

Introspection returns `{"active":true,"scope":"orders.write"}`. Endpoint `GET /api/orders` requires `hasAuthority("SCOPE_orders.read")`.

**Analysis:** Authentication may succeed, but authorization lacks the read scope. Typically returns 403. Never automatically elevate `orders.write` to `orders.read` unless policy explicitly permits it.

### Scenario B: JWT Introspection

A three-part JWT-like access token is received, yet the API uses `opaqueToken()` and introspection returns `active=true`. Is this a misconfiguration?

**Analysis:** Not necessarily. Spring can introspect JWTs when supported by the AS. "Opaque" here describes the introspection strategy. The Resource Server must still validate audience, issuer/client, and appropriate scopes.

### Scenario C: Role Taken from a Header

A frontend sends `X-Role: ADMIN` alongside an access token carrying only `orders.read`. A developer wants to map that header to `ROLE_ADMIN`.

**Analysis:** Prohibited. Client-controlled headers are not authorization evidence. Map only from claims/permissions supplied by the AS or verified business sources, applying an allowlist.

### Scenario D: Token Revoked Yet API Still Accepts It

The AS revokes a token at 10:00; the Resource Server cached the `active=true` introspection result until 10:05.

**Analysis:** Caching creates a window accepting revoked tokens up to the TTL/synchronization limit. If revocation must take effect within one minute, a 5-minute cache is inappropriate; adjust the design.

### Scenario E: Introspection Endpoint Unreachable

The introspection endpoint returns 503; operations proposes letting requests with "plausible-looking tokens" continue through.

**Analysis:** Never fail open. Handle outages gracefully via bounded timeouts, monitoring, pre-approved short caching policies, or an alternative trusted verification architecture.

## 12. Summary Checklist

1. `OpaqueTokenAuthentication` is the **introspection mechanism**, whereas `BearerTokenAuthentication` is the typical authentication result in Spring Security Servlet.
2. `OpaqueTokenAuthenticationProvider` uses `OpaqueTokenIntrospector`, returning a principal with attributes and authorities from a trusted source.
3. `active=false` means the token is invalid, even though introspection returned HTTP 200.
4. Scopes typically become `SCOPE_<scope>`; roles must be mapped explicitly if using `hasRole(...)`.
5. `active=true` is not enough: enforce audience/issuer/client/token type, scope, and per-resource permissions.
6. Opaque tokens can be revoked at the AS faster than offline-verified JWTs, though behavior depends on caching and synchronization state.
7. Opaque bearer tokens can still be copied/replayed. Protect TTL, scope, audience, storage, revocation, and sender constraints as needed.
8. Test introspection and authorization separately: MockMvc's `opaqueToken()` tests rules, while integration tests verify actual AS interaction.

### References

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): configuration, provider, introspection, scopes, and authorities.
- [Spring Security API — BearerTokenAuthentication](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/BearerTokenAuthentication.html): authentication result from bearer tokens.
- [Spring Security API — DefaultOAuth2AuthenticatedPrincipal](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html): principal attributes and authorities.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc `opaqueToken()`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): request format, `active` response, and endpoint protection.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer token transport, errors, and protection requirements.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): token lifecycle, preventing theft and replay.
