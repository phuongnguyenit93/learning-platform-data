# Opaque Token Support

When building REST APIs with **Spring Boot** and **Spring Security**, a common question is: “How can an API accept **opaque access tokens**, verify tokens with an Authorization Server (AS), and turn authentication information into API access permissions?”. Spring Security provides **OAuth 2.0 Resource Server opaque-token support**, helping the Resource Server (RS) receive Bearer tokens, send them to the AS's **introspection endpoint**, and populate `Authentication` in `SecurityContext` when the result is valid.

The **“Opaque token support”** lesson belongs to the **Spring Security** chapter, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The lesson focuses on the **opaque access token mechanism in OAuth 2.0**, how it differs from JWT, and how Spring Security supports **Token Introspection (RFC 7662)**. Beyond getting a basic example running, you will learn what the framework **does not guarantee on its own**: checking audience per the application's contract, object/tenant authorization, sender constraints, cache invalidation, revocation, and fault tolerance when the AS is unavailable.

**Version scope:** The Java examples use the **lambda DSL configuration style familiar in Spring Security 6.x with Spring Boot 3.x**, Java 17+. Class names, factories, HTTP client configuration, and extension APIs may change in newer Spring Security versions; when applying them, verify against your actual dependency version. Sections marked *pseudocode* illustrate design, not production code to be copied verbatim.

> **Security objective:** Spring Security can help the RS determine that a token is **`active: true`** and map `scope` into authorities, but **an active token does not mean a request is allowed to read every resource**. The application must still enforce **audience, scope, policy-based expiration, owner/tenant permissions**, and **proof-of-possession** if the token profile requires it.

## 1. Understanding Spring Security's Role in the OAuth 2.0 Architecture

A Spring Boot application can play different roles:

| Role | Function | In This Lesson |
| --- | --- | --- |
| **OAuth Client** | Requests/refreshes access tokens to call APIs on behalf of a user or the client itself | Not the primary role |
| **Authorization Server** | Issues, manages grants, introspects, and revokes tokens | External AS outside the RS application |
| **Resource Server** | Receives access tokens and protects endpoints | **Primary role** |
| **API Gateway** | Routes and sometimes verifies tokens before the backend | Architecture-dependent, still has a trust boundary |

**Spring Security Resource Server opaque token support** belongs to the **RS** application; it does not turn the application into an AS, does not automatically create a revocation endpoint, and does not manage refresh token lifecycles for clients.

### 1.1. What Does Opaque Token Mean?

Token example:

```text
opq_9Qk7J...opaque-reference...
```

This string does not have a standard JWT structure that the RS trusts itself to decode claims from. The AS may store a token record and use the string as a lookup key; or the AS may use another internal format. The RS should not depend on how the AS generates opaque strings.

**The Resource Server asks the AS**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_9Qk7J...opaque-reference...&token_type_hint=access_token
```

The AS might return:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "dashboard-app",
  "scope": "orders.read orders.write",
  "aud": "https://api.orders.example",
  "token_type": "Bearer",
  "exp": 1893456000
}
```

Per **RFC 7662**, `active` must be a **JSON boolean** in a successful introspection response. Fields like `scope`, `aud`, and `exp` are not mandatory for every implementation under the standard, but an RS may **require them under the AS–RS contract** to grant permissions safely.

### 1.2. Request Flow in Spring Security

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / Browser / BFF
    participant S as Spring Security Filter Chain
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant API as Orders Controller + Domain Policy
    C->>S: GET /api/orders/ord-123<br/>Authorization: Bearer T
    S->>S: Trích xuất Bearer token
    S->>I: introspect(T)
    I->>AS: POST /introspect, xác thực RS
    AS-->>I: active, scope, sub, aud, exp
    I-->>S: OAuth2AuthenticatedPrincipal / lỗi
    S->>S: Authentication + SecurityContext
    S->>S: Kiểm tra URL-level authorities
    S->>API: Principal có nguồn tin cậy
    API->>API: Kiểm tra tenant, owner, quyền đơn hàng
    API-->>C: 200 hoặc 401/403/404
```

The diagram illustrates the **servlet stack** case. Introspection caching or gateway policies may be added; all such optimizations must preserve token validation correctness.

## 2. Key Components of Spring Security

| Component | Role |
| --- | --- |
| **`SecurityFilterChain`** | Declares security policies for HTTP requests |
| **`HttpSecurity`** | DSL for configuring authorization, session, CSRF, and Resource Server |
| **`BearerTokenAuthenticationFilter`** | Participates in processing Bearer tokens on servlet requests |
| **`OpaqueTokenIntrospector`** | Abstract interface for verifying tokens and obtaining principal metadata |
| **`OAuth2AuthenticatedPrincipal`** | Principal built from verified token information |
| **`BearerTokenAuthentication`** | An `Authentication` type holding the principal, token, and authorities |
| **`SecurityContextHolder`** | Provides `SecurityContext` in the request processing flow under the servlet model |
| **`GrantedAuthority`** | Permission used by `hasAuthority`, `@PreAuthorize`, and access decisions |
| **`@EnableMethodSecurity`** | Enables method-level security if the application uses annotations |
| **`ReactiveOpaqueTokenIntrospector`** | Corresponding interface for the WebFlux/reactive stack |

Internal classes/flows may change in detail across versions. More important than the name of a single implementation is the **trust contract**: the input is an untrusted token string from the request; the output after introspection is a principal/authorities that are **only trustworthy once the AS response and policy have been verified**.

### 2.1. Spring Security Does Not Decode Opaque Tokens Itself

A token formatted like a JWT:

```text
eyJhbGciOi...eyJzdWIiOi...signature
```

can still be sent to **opaque-token introspection** if the RS is configured to ask the AS, because in this mechanism the RS does not rely on decoding the format. Conversely, configuring **JWT verification** does not make a random opaque reference token verifiable.

**The verification mechanism is chosen by configuration/contract**, not by a heuristic detecting strings with two dots.

## 3. Adding the Spring Boot Resource Server Dependency

Example of a **Spring MVC / servlet** application with Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
```

The Resource Server starter provides the Spring Security integration required for OAuth 2.0 Bearer resource-server authentication.

If the application already uses web or other security starters, **check the project's dependency management/version BOM** to avoid pulling incompatible Spring Security versions. Do not add JWT verification just because you want to introspect opaque tokens.

### 3.1. Requires an Independent Authorization Server

This example assumes the AS has:

- An introspection endpoint over HTTPS.
- Credentials for the **Resource Server** to call introspection.
- A mechanism returning `active` and required metadata per RFC 7662.
- Token records/grant state to handle revocation as designed.
- An audience/scope/token type contract with the Orders API.

Spring Security **does not spin up an AS** from `introspection-uri`. If the endpoint or credentials are wrong, the RS will have no evidence that a token is valid.

## 4. Configuring Opaque-Token Introspection in application.yml

Example:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: REPLACE_WITH_SECRET_FROM_SECURE_CONFIGURATION
```

Three commonly used properties:

| Property | Meaning |
| --- | --- |
| `introspection-uri` | AS endpoint to which the RS sends tokens to query status |
| `client-id` | Identifier of the **introspection caller** authorized by the AS |
| `client-secret` | Secret for the RS to authenticate to the AS per the corresponding default configuration |

**`client-id` here is not necessarily the `client_id` of the application that requested the access token.** A token may be issued to `dashboard-app`, while the Orders RS introspects with identity `orders-resource-server`.

### 4.1. Do Not Put Real Secrets into the Repository

The YAML example contains placeholders for illustration. In production:

- Retrieve secrets from a secret manager, vault, or environment injection with appropriate ACLs.
- You can use the corresponding Boot environment variable, e.g., `SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET`.
- Do not commit production secrets to Git, container images, dashboards, or tickets.
- Do not print the `client-secret` value on application startup.
- Have a credential rotation process and evaluate introspection failures.

If the AS requires **mTLS** or **private_key_jwt** instead of HTTP Basic at the introspection endpoint, **configuring the three properties above may not be sufficient**. You must configure an HTTP client/introspector that supports the exact authentication method required by the AS.

### 4.2. The Endpoint Must Come from Trusted Configuration

Do not do this:

```text
GET /api/orders?introspectionUrl=https://attacker.example/check
RS POST raw access token đến URL do client cung cấp
```

The RS must send credentials to a **pre-configured trusted AS endpoint**. Do not take the URL from headers, unverified claims, or a prefix of the opaque token; that creates **SSRF and token leakage** risks.

## 5. Minimal SecurityFilterChain for a Stateless API

Example using Spring Security 6.x lambda DSL:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableMethodSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            // Chỉ dành cho API stateless dùng Bearer token,
            // KHÔNG copy mù quáng sang app cookie/session.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .requestMatchers("/api/me").authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            );

        return http.build();
    }
}
```

**What is configured:**

1. Requests to protected routes require a valid `Authentication`.
2. Spring Security uses **opaque token introspection** instead of JWT signature verification.
3. Scopes are typically mapped to authorities starting with `SCOPE_`.
4. GET Orders requires `SCOPE_orders.read`.
5. POST Orders requires `SCOPE_orders.write`.
6. Undeclared routes are `denyAll` by default in the example.

### 5.1. About CSRF

The example disables CSRF because **it assumes a stateless API accepting only Authorization Bearer tokens and not using browser cookies to automatically authenticate actions**. This is **not** a recommendation to disable CSRF on every Spring application.

If the application has a login form, BFF session cookies, browser-based Basic authentication, or mechanisms where browsers automatically send credentials, you must analyze the **CSRF threat model** and potentially use a separate chain/CSRF policy.

### 5.2. About Sessions

`SessionCreationPolicy.STATELESS` avoids using `HttpSession` to store authentication context for the Bearer API under this configuration. However:

- It does not mean the application has no caching at any layer.
- It does not automatically make the AS revoke tokens after logout.
- It does not automatically solve rate limiting, DPoP replay, or BOLA.
- It should not be applied to a BFF that needs session cookies without a separated architecture.

### 5.3. About Default Route Denial

`anyRequest().denyAll()` is a **fail closed** choice for the example. If the application has multiple endpoint groups, add explicit rules or split into multiple `SecurityFilterChain` beans with careful `@Order` and matchers. **An endpoint not protected by any chain** can create a vulnerability depending on the actual configuration.

## 6. What Steps Does Spring Security Take to Authenticate a Bearer Token?

On a protected request, the main logic path can be summarized as:

```mermaid
flowchart TD
    A["HTTP request vào Spring servlet stack"] --> B["SecurityFilterChain và BearerTokenAuthenticationFilter"]
    B --> C{"Tìm thấy access token đúng vị trí?"}
    C -->|Không| X["401/challenge hoặc xử lý public route"]
    C -->|Có| D["OpaqueTokenIntrospector.introspect(token)"]
    D --> E["HTTPS POST /introspect với AS"]
    E --> F{"AS active=true và response hợp lệ?"}
    F -->|Không| X
    F -->|Có| G["Tạo OAuth2AuthenticatedPrincipal"]
    G --> H["Ánh xạ scope -> GrantedAuthority"]
    H --> I{"HTTP route rule / method rule cho phép?"}
    I -->|Không| Y["403 hoặc từ chối theo policy"]
    I -->|Có| J["Domain owner/tenant authorization"]
    J --> K{"Đúng quyền tài nguyên?"}
    K -->|Không| Y
    K -->|Có| L["Controller/Service xử lý request"]
```

**The diagram is a conceptual model**. Specific 401/403 decision points and exception handling may vary depending on the authentication entry point, access denied handler, or multi-filter-chain setup.

### 6.1. What Happens When Introspection Returns active=false?

Example:

```json
{
  "active": false
}
```

By default, the opaque-token validation path **does not create a valid authenticated principal**. Protected requests will be rejected. This is a **token authentication failure**, not “has principal but insufficient scope”.

### 6.2. HTTP 200 Does Not Automatically Mean the Token Is Valid

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

HTTP 200 indicates the introspection request was processed; **`active: false`** indicates the token is not active. Avoid writing a custom introspector that uses `status == 200` as the authentication condition.

Similarly, `active: "true"` is a **string**, not boolean `true`. Custom adapters or AS mock APIs must not coerce types loosely.

## 7. Principal and GrantedAuthority from Metadata

A response having:

```json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders.read orders.write",
  "client_id": "dashboard-app"
}
```

Typically Spring Security maps each scope into an authority with the `SCOPE_` prefix:

| Token Scope | Authority |
| --- | --- |
| `orders.read` | `SCOPE_orders.read` |
| `orders.write` | `SCOPE_orders.write` |
| `profile.read` | `SCOPE_profile.read` |

Rule:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
.hasAuthority("SCOPE_orders.read")
```

matches the **full authority** `SCOPE_orders.read`, not a substring search for `read`.

### 7.1. Missing `scope` or Insufficient Permissions

If the AS returns `active: true` but no scope, routes requiring `SCOPE_orders.read` **must not be permitted**. A route using only `authenticated()` may suffice for operations that “just need a principal”, but is insufficient for business operations requiring specific scopes.

**Do not default to admin permissions** when the AS omits scope metadata. If the project has a custom authority mapper, it must have dedicated rules and tests.

### 7.2. `sub`, `client_id`, and `getName()`

`sub` typically identifies a subject; `client_id` identifies an OAuth client. In the client credentials flow there may be no end user; never assume every token is a user token.

**Do not use `authentication.getName()` as a global user ID** in a multi-issuer system without a contract mapping. A `sub=user-42` from AS-A is not necessarily the same person as `sub=user-42` from AS-B.

### 7.3. Illustrative Controller

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class IdentityController {

    @GetMapping("/api/me")
    Map<String, Object> me(Authentication authentication) {
        return Map.of(
            "authenticated", authentication.isAuthenticated(),
            "name", authentication.getName(),
            "authorities", authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .sorted()
                .toList()
        );
    }
}
```

The example only returns **a limited set of information for learning**. In production, do not automatically return all introspection attributes, raw tokens, group metadata, or sensitive information for debugging.

## 8. Configuring Endpoint Protection by Scope

An Orders API may have:

| HTTP API | Required Scope | Mandatory Domain Check |
| --- | --- | --- |
| `GET /api/orders/{id}` | `orders.read` | Subject is allowed to view that order |
| `GET /api/orders` | `orders.read` | Return only orders belonging to permitted tenant/owner |
| `POST /api/orders` | `orders.write` | Allowed to create order for the right tenant |
| `DELETE /api/orders/{id}` | `orders.delete` | Allowed to delete this order per policy |
| `GET /api/me` | Valid principal | Do not leak unnecessary metadata |
| `GET /actuator/health` | Public per example | Do not include secrets in health response |

Do not allow exporting all orders or switching tenants arbitrarily just because `scope=orders.read`. **Scope is an API-level permission condition**, not the complete decision on each object.

### 8.1. Method-Level Security

You can write:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final OrderRepository repository;

    public OrderApplicationService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and @orderPolicy.canRead(authentication, #orderId)"
    )
    public OrderView readOrder(String orderId) {
        return repository.loadAuthorizedOrderView(orderId);
    }
}
```

Here `orderPolicy` is an **application-implemented bean** checking tenant, owner, authorization relationships, resource state, or delegation. `OrderRepository` and `OrderView` are also illustrative domain components, not default Spring Security classes.

**`@EnableMethodSecurity`** must be enabled for these annotations to take effect in the example configuration. Do not assume adding annotations to code automatically protects every service method if method security is not enabled or internal calls bypass the appropriate proxy.

### 8.2. Preventing BOLA

For example, user-42 has a token:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Requests `GET /api/orders/ord-999`, but `ord-999` belongs to another tenant. Even though the token is active and has `orders.read`, the domain policy must **DENY**. This is a **Broken Object Level Authorization** check, which is not part of the introspection protocol.

## 9. How Does Spring Security Opaque Token Differ from JWT Resource Server?

Spring Security has two common models:

| Aspect | `oauth2ResourceServer().opaqueToken(...)` | `oauth2ResourceServer().jwt(...)` |
| --- | --- | --- |
| Input | Access token string | JWT access token per profile |
| Authentication | Queries AS via introspection/delegate | Verifies JWS and claims per config |
| Metadata source | AS introspection response | Claims in verified JWT |
| AS dependency per request | Yes if uncached or lacking valid metadata | Not required if local verifier has keys |
| Revocation before expiration | AS can report inactive on next introspection | Offline signature verification does not know revocation automatically |
| Cache risk | Stale `active: true` after revocation | Denylist/auxiliary state and key rotation if any |
| Scope → authorities | Can map `scope` | Can map JWT scope/scp |
| Audience/tenant/object | **Must check** per app profile | **Must check** per app profile |
| Token leakage | Bearer opaque can be replayed | Bearer JWT can also be replayed |

**Common misunderstanding:** “Opaque support” in Spring Security does not mean the framework uses custom cryptography to verify opaque strings. It uses the **AS as the authority source**. If the AS experiences an outage, the RS must have a policy controlling the inability to fetch fresh metadata.

### 9.1. Do Not Choose the Mechanism Based Solely on Token Shape

Some ASes can issue both opaque ATs and JWT ATs for different clients/resources. In that case, a **verification contract per route/issuer** is needed; do not switch to JWT mode automatically just because a token has dots. If an RS accepts multiple token formats, configure explicit trust profiles rather than creating loose fallbacks between verification paths.

## 10. RFC 7662 Introspection Contract and Schema Validation

An AS might return:

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "client_id": "dashboard-app",
  "sub": "user-42",
  "aud": ["https://api.orders.example"],
  "scope": "orders.read",
  "iat": 1893455700,
  "exp": 1893456000
}
```

**The RS must define which fields are mandatory per policy:**

- `active`: exact boolean `true`.
- `aud`: must contain the API's expected audience.
- `scope`: must have the permission required for the route or method.
- `exp`: if issued, must not use the token after expiration; if missing, apply the AS–RS contract.
- `iss` or issuer context: must match a configured trusted AS.
- `sub`/`client_id`: inspect according to user vs client credential profile.
- `cnf`: mandatory if the token requires DPoP/mTLS binding.
- `token_type`: if required by profile, verify no other token type is mixed in.

**Not all fields above are mandatory per RFC 7662**. The application can **additionally require them** in the trust contract; when missing, fail closed rather than guessing permissions.

### 10.1. Data Type Validation

| Data | Valid | Invalid/Insufficient per Policy |
| --- | --- | --- |
| `active` | `true` boolean | `"true"`, `1`, `null` |
| `aud` | Exact expected audience string or supported collection | Prefix match, look-alike host |
| `scope` | Intact scope set | `contains("read")` substring |
| `exp` | Unix time seconds or library-normalized type | Confusing seconds with milliseconds |
| `sub` | Subject from trusted metadata | Self-sent `X-User-Id` header from client |
| `cnf` | Confirmation metadata from trusted AS source | Client-supplied unverified fingerprint |

### 10.2. Do Not Substitute HTTP Response Status for `active`

- HTTP 200 + `active:false` → token is not active.
- HTTP 401 from introspection endpoint → RS caller may have wrong credentials or lack permission.
- HTTP 503/timeout → AS dependency has no fresh result.
- Invalid JSON schema → do not grant access.

Do not normalize dependency errors into “valid token” or automatically grant scopes when the backend fails.

## 11. Especially Important: Checking Audience

A typical configuration:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
.hasAuthority("SCOPE_orders.read")
```

**is not yet a complete audience-checking example**. If the AS returns `scope=orders.read` for a token with audience Billing, checking only scope may fail to ensure the token was issued for Orders. Even if the AS can filter introspection by RS caller, **clearly define the contract and enforce audience validation at the appropriate point**.

### 11.1. Wrong Audience Token Example

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read",
  "sub": "user-42"
}
```

Orders API must **DENY**, not rely solely on `active` and `orders.read`.

### 11.2. Decorator for OpaqueTokenIntrospector

Spring Security allows extending `OpaqueTokenIntrospector` to add policies. The Java class example only illustrates the **audience check** step, and uses a delegate already configured with the proper introspection method:

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience
    ) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate phải verify RFC 7662 "active" và AS trust.
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

        Object aud = principal.getAttribute("aud");

        boolean allowed =
                expectedAudience.equals(aud)
                || (aud instanceof Collection<?> values
                    && values.contains(expectedAudience));

        if (!allowed) {
            // Không log token hoặc toàn bộ metadata.
            throw new BadOpaqueTokenException(
                "Access token is not intended for this resource"
            );
        }

        return principal;
    }
}
```

**Points to remember:**

1. The delegate must be a **real introspector configured with a trusted source**, not a stub returning `active=true` for every string.
2. The `aud` value may be normalized differently by libraries across providers; check the specific type and contract.
3. The snippet only checks audience; it **does not replace scope/object policies**.
4. **Do not trust prefixes**: `https://api.orders.example.evil.test` differs from `https://api.orders.example`.
5. Never make HTTP calls to an introspection URL specified by the token.
6. Beyond audience, confirming issuer/subject/client/token type/expiration may be needed per application.

### 11.3. Wiring a Custom Introspector

You can attach an `OpaqueTokenIntrospector` to the Resource Server DSL:

```java
// Đoạn minh họa wiring; cần có bean policyIntrospector được
// xây dựng từ một HTTP introspection delegate hợp lệ.
@Bean
SecurityFilterChain apiChain(
        HttpSecurity http,
        OpaqueTokenIntrospector policyIntrospector
) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque ->
                opaque.introspector(policyIntrospector)
            )
        );
    return http.build();
}
```

This is a **configuration structure sample**, not a complete file to place alongside the minimal `SecurityConfig` above. Use only **one consistent SecurityFilterChain configuration**; creating a wrapper `OpaqueTokenIntrospector` bean that injects itself can cause a **circular dependency**.

When a full custom delegate is needed, choose the implementation/factory and HTTP client **appropriate for your project's exact Spring Security version**, then wrap it with the decorator. Do not copy internal classes from another version.

### 11.4. Why Not Check `aud` Only in Controllers?

If each Controller checks manually, a new endpoint could be forgotten. For a mandatory invariant across the entire RS, enforce it in **token validation / authentication policy** or a mandatory policy layer, accompanied by negative tests. Domain object authorization remains in the service/domain layer.

## 12. Custom Scope, Role, and Claim Mapping

By default, `scope` from introspection typically creates `SCOPE_*` authorities. An application might want to:

- Map internal scopes from `scp` or custom claims per AS contract.
- Separate service-account scopes from user scopes.
- Restrict authorities to the RS's own namespace only.
- Reject metadata missing mandatory profile fields.

### 12.1. Do Not Elevate Permissions from Self-Asserted Data

Wrong:

```java
// Không dùng header client làm quyền thật!
String role = request.getHeader("X-Role");
if ("ADMIN".equals(role)) {
    allowDelete();
}
```

Right direction: authorities must come from the **verified principal**, then be checked against policy. If the application maps a `roles` claim to authorities, it must define the **trusted AS source, allowed role list, and resource scope**.

### 12.2. Exact Matching Rules

If a route requires `SCOPE_orders.read`:

- `SCOPE_orders.read` → matches.
- `SCOPE_orders.readall` → does not match.
- `SCOPE_orders.write` → does not match.
- `ROLE_ADMIN` → allowed only if **policy** says admin has that permission, never inferred backwards.

Do not convert all scopes from every issuer into system-wide admin permissions.

## 13. Checking Token Expiration and State

**The AS holds primary responsibility** for deciding whether a token is `active` based on expiration, revocation, grant policy, and other factors. However, the RS needs clear policies on:

- `exp` (Unix seconds) if provided by the AS.
- `nbf`/`iat` if used by the profile and relevant to validation.
- Evaluation time at the RS and clock skew allowance.
- Whether introspection is cached.
- Revoke-to-deny SLO if a token is leaked.
- Where long-running requests or async jobs must re-check permissions.

Do not confuse `expires_in` received by the client when requesting a token with `exp` in the RS's introspection response. The client might think the token is still valid while the AS has already revoked it; **the RS must follow authoritative validation**.

### 13.1. Expiration and Caching

For example, a token has `exp` only 10 seconds remaining, while cache config specifies 60 seconds:

```text
positiveTtl = min(
    configuredMaxCacheTtl,
    max(0, tokenExpiration - now - clockSkewMargin)
)
```

A cached `active=true` must not be kept for 60 seconds if the token already expires in 10 seconds. Conversely, a token with 10 minutes remaining can still be revoked immediately; cache TTL must consider **revocation targets**, not just expiration.

## 14. Caching Opaque Token Introspection: What Should Be Done?

Network introspection introduces latency and AS load. For high-traffic applications, caching metadata is an operational choice — **do not assume the framework guarantees a cache policy aligned with your security SLO by default**.

### 14.1. Do Not Use Simple `@Cacheable` for All Tokens

Dangerous thinking example:

```text
@Cacheable(token)
introspect(token) -> active=true

Cache vô hạn hoặc TTL vài giờ
AS revoke token
RS vẫn dùng active=true cũ
```

Risks:

- Stale cached active after revocation.
- Token already past `exp` while cache has not expired.
- Raw token becomes a cache key/logged metric.
- One issuer/caller's cache used for another issuer/resource.
- Overly long negative cache makes it hard for users to log back in after a valid change.
- AS timeout leading to uncontrolled `allow` fallback.

### 14.2. Controlled Cache Design

```text
function introspectWithSafeCache(rawToken, trustedContext):
    fp = HMAC(cacheKeySecret, rawToken)
    key = (trustedContext.issuer, trustedContext.resource, fp)

    if authoritativeDenyStore.has(key):
        return REJECT

    cached = introspectionCache.get(key)
    if cached exists and cached.notExpired:
        return cached.metadata

    metadata = callTrustedIntrospectionEndpoint(rawToken)

    if metadata.active is not exactly true:
        optionallyCacheNegativeBriefly()
        return REJECT

    validateRequiredMetadata(metadata, trustedContext)

    ttl = min(
        configuredMaxPositiveTtl,
        remainingTokenLifetimeIfKnown(metadata.exp)
    )

    if ttl > 0:
        introspectionCache.put(key, metadata, ttl)

    if authoritativeDenyStore.has(key):
        return REJECT

    return metadata
```

This is **pseudocode**, not a production Spring implementation. A complete solution requires:

- Finite TTL not exceeding `exp` if present.
- Invalidation or deny overlay upon revocation.
- Atomicity/version handling so stale introspection does not overwrite a newer deny.
- Namespacing by issuer and caller/resource context.
- Rate limiting, bounded cache, retry/backoff, and single-flight where appropriate.
- Protecting the fingerprint HMAC key and raw tokens from logs.
- Never applying AS-A's `active=true` to AS-B.

### 14.3. Introspection Cache Differs from Authorization Cache

Metadata `scope=orders.read` can be cached, while permissions on order `ord-123` may have changed since then. Object/tenant authorization requires separate policies/invalidation. **A token metadata cache does not grant resource ownership**.

## 15. Revocation: The Framework Does Not Replace AS Token State

**RFC 7009 — OAuth 2.0 Token Revocation** allows an authorized client/authority to ask the AS to revoke a token. Spring Security Resource Server **does not own the grant** and does not know by itself which client sent a revoke request.

Flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / BFF
    participant AS as Authorization Server
    participant RS as Spring Resource Server
    participant K as Introspection Cache
    C->>AS: POST /revoke token=T
    AS->>AS: Commit T revoked
    AS-->>C: HTTP 200
    C->>RS: Request cũ với T
    RS->>K: Kiểm tra cache
    K-->>RS: Có thể active=true stale
    Note over RS: Cần TTL/invalidation/deny đúng policy
    RS->>AS: Introspect T nếu cache không hợp lệ
    AS-->>RS: active=false
    RS-->>C: 401/invalid_token
```

**HTTP 200 from the revocation endpoint does not prove every RS has blocked the token**. An opaque access token newly introspected after revocation usually yields `active:false` when the AS supports AT revocation; however, caches may still be stale.

### 15.1. Revocation Scope

- Revoking an **access token** does not automatically revoke every RT.
- Revoking a **refresh token** may affect related ATs depending on AS policy.
- Revoking a **grant/refresh family** requires mechanisms the AS actually supports.
- Clearing `SecurityContext` or logging out of a web session **does not automatically revoke** ATs at the AS.
- Key/certificate compromise may require revoking **tokens bound to the old key** and rotating keys.

To verify end-to-end, test both AS state and real requests at the RS across relevant regions/gateways.

### 15.2. Race with Cached Active

```text
T0: RS introspection T -> active=true đang trên đường mạng.
T1: AS commit revoke T, event v42 đến RS.
T2: RS đặt deny marker v42.
T3: Response active=true cũ tới RS.
Expected: Không được xóa deny marker v42.
```

Even when writing an `OpaqueTokenIntrospector` decorator, maintain **deny precedence** over the cache; never let an old result “revive” a revoked token.

## 16. Fault Tolerance: When the Authorization Server Experiences an Outage

Spring Resource Server opaque tokens depend on AS introspection on a **cache miss** or when there is no local token verification mechanism.

### 16.1. Common Errors

| Situation | Meaning | Handling |
| --- | --- | --- |
| `active:false` | Token not accepted by the AS | Deny credential |
| Introspection HTTP 401 | RS caller authentication wrong/expired | Do not grant access, rotate/fix credentials |
| Introspection HTTP 403 | RS caller not permitted by AS to introspect token or endpoint | Do not grant access, investigate policy |
| HTTP 5xx | AS or dependency error | Timeout, backoff, circuit breaker per policy, fail closed |
| Timeout | No fresh result | Do not assume token is active |
| TLS hostname/cert invalid | AS channel untrusted | Reject, fix TLS |
| JSON missing `active` | Schema/contract error | Reject |
| AS returns metadata missing mandatory `aud` | Lacks policy evidence | Reject |

### 16.2. “Fail Closed” Does Not Necessarily Mean HTTP 401

**Not granting access when lacking valid evidence** is the security requirement. However, error responses to the client can distinguish:

- **401**: invalid token, missing credential, or authentication failure.
- **403**: valid authentication but lacking scope/permission per policy.
- **503**: AS dependency unavailable and RS cannot perform fresh verification.

Spring Security by default may map introspection exceptions differently depending on implementation and configuration; if 503 is desired on dependency outages, **design appropriate exception classification/handlers and test them**. Do not indiscriminately catch every `Exception` and turn it into `active=false` or `active=true`.

### 16.3. Timeout and Retry

Depending on SLA, configure the introspection HTTP client with:

- Connect timeout.
- Read/response timeout.
- Bounded connection pool.
- Concurrency/bulkhead.
- Very limited retries with backoff for likely transient errors.
- Circuit breaker and monitoring.
- Bounded response body and TLS verification.

**Specific timeout configuration properties depend on the HTTP client and Spring Security version**. Do not invent `spring.security.oauth2.resourceserver.opaquetoken.timeout` if the framework does not support that property.

### 16.4. Availability Does Not Mean Skipping Authentication

During an AS outage, the option is to use an **unexpired cached result per security policy** or reject the request. Do not write:

```java
// PHẢN VÍ DỤ: tuyệt đối không dùng trong production.
try {
    return introspect(token);
} catch (Exception ex) {
    return authenticatedAsAdmin();
}
```

This is **fail open**: an attacker with an arbitrary token or a revoked token could exploit an AS error to access the API.

## 17. Extending OpaqueTokenIntrospector: Do's and Don'ts

`OpaqueTokenIntrospector` is a powerful extension point, but can also become an **authentication weakness** if implemented improperly.

### 17.1. Valid Use Cases

- **Audience checking** per API.
- Checking issuer/context/token type per AS profile.
- Normalizing principal and authority info from verified metadata.
- Integrating a cache with TTL/invalidation aligned with the security SLO.
- Latency instrumentation and error classification **without logging raw tokens**.
- Blocking tokens based on authoritative deny state.
- Coordinating specific policies for machine-to-machine tokens.

### 17.2. Anti-Patterns

```text
if introspection HTTP 200:
    return principalWithAllAuthorities()

if AS timeout:
    return lastKnownPrincipalWithoutExpiry()

if scope absent:
    grant SCOPE_admin

if aud absent:
    allow every resource

if token begins with "internal_":
    skip introspection
```

The branches above weaken the trust boundary between untrusted credential strings and an `Authentication` accepted by Spring Security.

### 17.3. Authentication Conversion Must Preserve Provenance

If a custom introspector maps `sub`, `client_id`, `tenant`, and `scope` into a principal/domain identity, explicitly specify **which issuer and token type are allowed to supply each attribute**. Never use self-asserted claims from HTTP requests to elevate permissions beyond what the AS/RS domain policy permits.

## 18. Multi-Issuer and Multi-Tenant Resource Server

An Orders API may trust tokens from AS-A and AS-B. Opaque tokens do not have a JWT `iss` that can be self-verified offline, so determining the AS requires a **trusted routing strategy**.

### 18.1. Do Not Select the AS Based on Client-Asserted Tokens

Wrong:

```text
token = request.Authorization
issuer = request.X-Issuer-Url
introspect(token, issuer + "/introspect")
```

An attacker can change `X-Issuer-Url` to make the RS send the raw Bearer token to another host. This causes SSRF/credential exfiltration.

Right direction:

- Issuers/endpoints reside in a governed **registry/allowlist**.
- Gateway or route has verified trust configuration.
- Token namespaces/hints are only used when **AS binding is guaranteed by design**, never letting a token arbitrarily specify a URL.
- Separate caches by issuer, resource, and caller context.
- Identity keys should include issuer + subject in multi-issuer setups.
- Measure/test that issuer A tokens are not sent to issuer B endpoints outside policy.

### 18.2. Multi-Tenant Authorization

A token with `tenant_id` returned by the AS can be **a trusted fact per contract**, yet the user/tenant relationship for the specific object must still be checked.

Do not do this:

```text
GET /api/tenants/tenant-other/orders
Authorization: Bearer token-for-tenant-a

RS dùng tenant ID trên URL làm quyền thay vì so với principal.
```

Even with the right audience/scope, the request is still rejected if the principal does not have permission for the requested tenant.

## 19. Opaque Token Support with DPoP and mTLS

Configuring `.opaqueToken(...)` in Spring Security provides **introspection**. It **does not by itself prove** that the Resource Server enforces every sender-constrained profile such as DPoP or certificate-bound tokens.

### 19.1. DPoP (RFC 9449)

A DPoP access token can be bound by the AS to `cnf.jkt`. When the client calls the RS, it must send:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: DPoP opq_DPOP_BOUND_ACCESS_TOKEN
DPoP: eyJ...SIGNED_DPOP_PROOF_EXAMPLE...
```

The RS needs to verify:

1. The DPoP proof JWT has a valid signature from the public JWK.
2. The JWK thumbprint per **RFC 7638** matches the token's trusted `cnf.jkt`.
3. `htm`/`htu` match the HTTP method and external URL.
4. `iat`/`jti` are within the time window and the proof is not replayed.
5. `ath` matches the access token; nonce if required by the server.
6. The token has `active=true`, and audience/scope and domain authorization are all valid.

**Do not treat `.opaqueToken(withDefaults())` as a complete DPoP verifier.** Check the capabilities supported by your Spring Security version and add tested security filters/components if required by the profile. Do not fall back to `Authorization: Bearer` when a DPoP proof is missing for a bound token.

### 19.2. mTLS Certificate-Bound Token (RFC 8705)

AS introspection may return:

```json
{
  "active": true,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERTIFICATE"
  }
}
```

The RS or trusted gateway needs to:

- Verify the client certificate in TLS.
- Compute the thumbprint of the **client leaf certificate**.
- Compare it against `cnf["x5t#S256"]`.
- Continue checking token active, audience, scope, and permissions.

If TLS terminates at a gateway, the backend may only see the **gateway's certificate**, not the client's cert. Do not use a self-asserted `X-Client-Cert` header; pass verified client-certificate context across an authenticated trust boundary or delegate binding verification to the gateway.

### 19.3. When the Token String Is Leaked

Sender constraints help reduce the chance that an attacker **holding only the AT string** can replay it, but do not stop an attacker holding **both the private key**, or XSS using the key in the client runtime. Upon compromise, evaluate tokens/grants and keys/certificates, rather than merely enabling `.opaqueToken(...)`.

## 20. Servlet Spring MVC and Reactive WebFlux

Spring Security has two stacks. **Do not accidentally use blocking servlet APIs inside a reactive application**.

### 20.1. Servlet / Spring MVC

Key components:

- `HttpSecurity`.
- `SecurityFilterChain`.
- `OpaqueTokenIntrospector`.
- `SecurityContextHolder` in the servlet model.

The `SecurityConfig` example above applies to this case.

### 20.2. Spring WebFlux

Code illustrated in reactive configuration style:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http
    ) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyExchange().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            )
            .build();
    }
}
```

In WebFlux, custom introspection typically uses **`ReactiveOpaqueTokenIntrospector`**, operating in a non-blocking manner compatible with a reactive HTTP client. Do not call a blocking `RestTemplate`/`RestClient` directly on the event-loop for every request.

**WebFlux CSRF configuration** must be evaluated based on whether the model is browser/cookie or token-based API; the reactive snippet above makes no assumption to disable CSRF. For a stateless Bearer API, configure according to the appropriate policy.

## 21. API Gateway and Resource Server: Who Verifies the Token?

There are two common models:

### 21.1. Backend Introspects Itself

```text
Client -> Gateway (routing/TLS) -> Spring Orders RS
                                     |
                                     +--> AS introspection
                                     +--> domain object policy
```

Pros: the RS does not depend on gateway identity headers to authenticate tokens. Cons: may increase AS load if there are many backends without appropriate caching.

### 21.2. Gateway Is the Primary Verification Point

```text
Client -> Gateway (introspects + validates) -> Spring Orders RS
                           |
                           +--> authenticated identity context
```

Ensure that:

- The gateway validates the **right expected audience and scope**.
- The gateway strips client-asserted identity headers.
- The backend can only be called from a trusted gateway/service identity.
- Gateway→backend has an authenticated channel with integrity.
- The backend still checks **object/tenant authorization**.
- No debug port/alternate route bypasses the gateway.
- DPoP/mTLS, if used, is checked at the proper trust boundary.

Do not configure Orders as `permitAll` and then trust `X-Verified-User` from an unauthenticated request. When the gateway is the enforcement point, choose a clear responsibility model rather than trusting a default header.

## 22. Distinguishing 401, 403, and Dependency Failures

| Case | Appropriate HTTP Response | Notes |
| --- | --- | --- |
| Missing Bearer token on protected route | **401 Unauthorized** | May include `WWW-Authenticate: Bearer` |
| Token introspection `active:false` | **401** + `invalid_token` | Token is not active |
| Token has wrong audience | Usually **401** per token validation policy | Reject tokens issued for other APIs |
| Token active but missing scope | **403 Forbidden** + `insufficient_scope` when appropriate | Different permission needed, do not refresh infinitely |
| Token active but wrong owner/tenant | **403** or **404** per concealment policy | Prevent BOLA |
| AS introspection unavailable, no valid cache | **503** when application handler supports it | Do not grant access; dependency error |
| RS caller rejected by AS | Do not grant access; operational alert | Do not claim the user's token was revoked |
| DPoP/mTLS proof mismatch | **401/challenge** per profile | Do not downgrade to Bearer |

Bearer example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Insufficient scope example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
```

**Do not expose AS introspection credentials, raw tokens, or sensitive metadata contents** in error responses.

## 23. Testing Spring Security Opaque Tokens

Testing should cover **two layers**:

1. **Security integration test**: checks the filter chain, principal, authorities, 401/403, and domain authorization.
2. **HTTP/introspection contract test**: sets up a mock AS to test POST requests, caller auth, TLS/error semantics, `active` body, metadata, timeouts, caching, and revocation.

A `mock principal` test does not verify introspection HTTP. An `AS HTTP 200` test does not verify method-level domain authorization.

### 23.1. Unit Testing the Custom Introspector

For `AudienceCheckingIntrospector`, test:

```text
Given delegate returns:
  active principal
  aud = https://api.orders.example
When introspect(token)
Then return principal unchanged

Given delegate returns:
  aud = https://api.billing.example
When introspect(token)
Then throw invalid-token error

Given delegate returns:
  aud = [https://api.orders.example, https://api.inventory.example]
Then exact audience matching passes

Given delegate throws invalid/timeout
Then decorator does not fabricate an authenticated principal
```

### 23.2. MockMvc Concept

With Spring MVC, you can test requests through `MockMvc` and **mock `OpaqueTokenIntrospector`** to observe the filter chain path:

```java
// Pseudocode kiểm thử; @MockBean/@MockitoBean phụ thuộc phiên bản
// Spring Boot/Spring Framework của dự án.
when(introspector.introspect("test-token-read"))
    .thenReturn(principalWith(
        "sub", "user-42",
        "aud", "https://api.orders.example",
        "scope", "orders.read",
        "SCOPE_orders.read"
    ));

mockMvc.perform(get("/api/orders/ord-123")
        .header("Authorization", "Bearer test-token-read"))
    .andExpect(status().isOk());
```

**`principalWith(...)` is a hypothetical test fixture helper**, not a built-in Spring Security API. The `ord-123` endpoint and domain policy must be created in the fixture. The purpose of the snippet is to **test the real HTTP path through SecurityFilterChain**, not to assert that the code runs verbatim.

You can use a test `OAuth2AuthenticatedPrincipal` with `SCOPE_orders.read` authorities; ensure the mock always simulates **the state of a token already verified by the introspector**, without injecting authorities to bypass the policy the test intends to evaluate.

### 23.3. Contract Testing with a Mock Authorization Server

An AS fixture can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Test sequentially:

- RS sends **POST**, body contains `token` and proper caller authentication.
- AS returns `active:false`.
- AS returns malformed JSON schema.
- AS returns `active:true` but missing scope.
- AS returns wrong audience.
- AS timeout/HTTP 401/HTTP 500.
- AS revokes token while cache still has active.
- RS uses cache scoped by expected issuer/resource.

Use synthetic test tokens and a mock AS in an authorized environment; **never send production tokens to an HTTP mock/public test endpoint**.

## 24. Comprehensive Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Introspection URI not configured | Startup/configuration fails per setup; never silently allow |
| Wrong RS introspection client ID/secret | Authentication fails; protected API grants no access |
| Introspection URI uses unprotected HTTP | Policy/configuration review blocks production environment |
| Client sends token in Authorization Bearer header | Resource Server processes per profile |
| Client sends no token for protected endpoint | 401/challenge |
| Client sends multiple conflicting credentials | Rejected per token resolver policy |
| AS returns `active:true` + `orders.read` | Scope mapper creates `SCOPE_orders.read` |
| AS returns `active:false` | 401 invalid token |
| AS returns `active:"true"` | Not treated as authenticated |
| AS returns `active:1` | Not coerced to true |
| AS returns missing `active` | Do not grant access |
| AS returns malformed JSON/oversized response | Do not grant access; bounded processing |
| AS returns 401 due to wrong caller credentials | Do not fail open |
| AS returns 403 due to introspection caller lacking permission | Do not fail open |
| AS returns 500 or timeout | Fail closed or valid cache per policy |
| Token active, right scope, wrong audience | Reject |
| `aud` contains fake host with matching prefix | Exact match, reject |
| Multi-audience token including Orders | Proceed only if profile allows |
| `aud` metadata missing when route requires it | Reject |
| Token `scope=orders.readall` when route requires `orders.read` | Reject |
| Token has `orders.read` when POST requires `orders.write` | 403 insufficient scope |
| Token has `orders.write` when GET requires `orders.read` | Do not infer read permission unless policy permits |
| Token has right scope but subject cannot view object | 403/404 |
| Token has right scope but different tenant | Reject |
| `@PreAuthorize` without method security enabled | Tests detect annotation is not protecting |
| JWT-looking token sent into opaque introspection mode | Follows AS contract, does not auto-verify JWT offline |
| Opaque token sent into JWT mode | Do not assume JWT signature verification succeeds |
| Access token `exp` already past | Not accepted per AS/policy |
| Introspection `active:true` but cache exceeds `exp` | Do not extend token |
| AS revokes token, next introspection returns false | RS rejects |
| AS revokes token while active cache remains long-lived | Measure/check revoke-to-deny SLO |
| Old active response arrives after deny event | Deny marker wins |
| Duplicate/out-of-order revoke events | Do not resurrect token |
| Gateway region A receives revoke, region B has not yet | Detect propagation gap |
| RS caches under wrong issuer or caller context | Do not reuse metadata across contexts |
| Client puts introspection URL in request | RS does not fetch client-chosen URL |
| Client tries to inject `X-Verified-User` | Do not create principal from fake header |
| Backend called directly bypassing gateway | Rejected/blocked at network |
| BFF forwards AT to URL outside allowlist | Do not send credentials |
| DPoP-bound opaque token missing proof | Reject, do not downgrade to Bearer |
| Valid DPoP proof but `cnf.jkt` mismatch | Reject |
| DPoP proof `ath`/`htu`/`htm` wrong | Reject |
| DPoP proof `jti` replayed across two replicas | Blocked per anti-replay policy |
| mTLS-bound token with different cert | Thumbprint mismatch, reject |
| mTLS cert comes from client-asserted header | Do not trust |
| RS introspection TLS trust invalid | Reject |
| Secret appears in application logs | Security regression test catches it |
| Raw token appears in tracing/error response | Redact and verify in audit |
| 401 token revoked causes client to refresh infinitely | Client bounded retry/reauth |
| Grant/refresh token revoked | Do not assume AT cascade, test AS behavior |
| Controller `@AuthenticationPrincipal` receives user metadata | Use only verified attributes and limit output |
| Chain config forgets an admin/debug route | Route is not left unintentionally unprotected |
| Reactive WebFlux uses blocking introspection directly on event-loop | Test/architecture review catches it |
| High AS load increases introspection latency | Circuit breaker/timeout/capacity policy does not fail open |
| Other tokens of same user outside incident scope | Do not auto-revoke outside policy |
| Active token has admin scope while object policy blocks | Domain authorization still blocks |
| Client-id in RS config differs from token `client_id` | Do not confuse introspection caller with token client |
| AS outage and expired cache | Protected API does not auto-ALLOW |
| Signed introspection response if implementing RFC 9701 | RS verifies JWT response per profile before using metadata |

## 25. Debugging by Symptom

| Symptom | Causes to Check | What Not to Do |
| --- | --- | --- |
| Every request returns 401 | Wrong AS URI/credentials, inactive token, principal parsing | Disable security |
| GET works, POST returns 403 | Missing `SCOPE_orders.write` or unsuitable CSRF policy | Enable `permitAll` for POST |
| Token active, scope right, yet 401 | Audience validator/issuer/token type/expiry | Remove audience check |
| Token active yet 403 | Domain ACL, method security, scope mapper | Grant admin role by default |
| AS 401 on introspection | Caller client ID/secret/cert expired or rejected | Use browser client's credentials |
| High latency | Introspection network, AS load, timeouts, caching | Cache active indefinitely |
| Revoked token still works | Stale cache, lost event, backend bypass | Test only the AS database |
| One region fails, another is OK | Divergent config/caches/secrets/AS routing | Relax token policy system-wide |
| DPoP token does not work | Missing proof verifier, nonce, proxy `htu` | Fall back to Bearer |
| mTLS cert mismatch | TLS terminator using wrong cert context | Trust client-supplied `X-Client-Cert` |
| JWT mode works, opaque mode fails | Confused validation strategy | Parse opaque as JWT |
| Client cannot read response due to CORS | Browser CORS policy | Treat CORS as authentication |
| 503 spikes when AS is down | No valid cache or dependency error | Fail open |
| Bean circular dependency | Custom introspector injects itself | Remove all validation |
| Method annotation has no effect | Missing `@EnableMethodSecurity`/proxy boundary | Trust annotations without testing |

### 25.1. What Should Logs and Observability Record?

- Introspection latency, timeouts, HTTP class (never log caller Basic secrets).
- 401 invalid vs 403 insufficient scope vs dependency failures.
- Configured issuer/resource namespace.
- Cache hit/miss, positive TTL, stale/missing metadata.
- Revoke-to-deny latency per RS/region.
- Audience/scope check failures, object/tenant permission failures.
- DPoP/mTLS binding failures if applicable.
- Frequency of unknown-token/invalid inputs to detect token spraying.

**Do not log raw access tokens, refresh tokens, `Authorization` headers, client secrets, or raw sensitive introspection payloads**. When correlation is needed, use a derived HMAC token fingerprint with an internally protected key and avoid putting fingerprints into unbounded-cardinality metric labels.

## 26. End-to-End Practice Exercise

Suppose you need to protect the Orders API using Spring Boot 3.x:

**Illustrative parameters:**

```text
AS introspection:
  https://auth.example/oauth2/introspect

RS expected audience:
  https://api.orders.example

Scopes:
  GET /api/orders/{id}  -> orders.read
  POST /api/orders      -> orders.write

Principal:
  sub = user-42
  tenant = tenant-a
```

### Step 1 — Enable Opaque Token Support

- Add the Resource Server starter.
- Configure `introspection-uri`, `client-id`, and `client-secret` from a secure source.
- Create a `SecurityFilterChain` and declare route permissions.
- Choose the appropriate stateless/API or session/BFF mode.

### Step 2 — Verify the Positive Path

AS returns:

```json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

Client sends:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_TEST_READ_TOKEN
```

Spring authenticates and maps `SCOPE_orders.read`. The domain service returns the order only if user-42 is genuinely authorized to read `ord-123`.

### Step 3 — Verify Wrong Audience

AS returns `aud=https://api.billing.example` while scope is still `orders.read`. **Expected: DENY** via the audience validator, not relying solely on scope.

### Step 4 — Verify Insufficient Scope

AS returns the right audience but only `orders.read`. Client POSTs Orders. **Expected: 403** per the `SCOPE_orders.write` rule.

### Step 5 — Verify Revoked Token

AS returns `active:false`. **Expected: protected API rejects**, creating no trusted principal.

### Step 6 — Verify AS Outage

Simulate HTTP 5xx/timeout. If there is no unexpired, policy-valid cached metadata, **Expected: do not ALLOW**; use 503 or an appropriate mapped error per handler.

### Step 7 — Verify Cache and Revocation

Cache `active:true` for a finite duration, have the AS revoke the token, then test across regions/gateways. **Expected: does not exceed the revoke-to-deny target**, and newer deny takes precedence over old responses/cache.

### Step 8 — Verify Owner/Tenant

Token has the right audience/scope, but `ord-123` belongs to another tenant. **Expected: 403/404**, no data returned.

### Step 9 — Verify Token Leakage

Verify that access logs, APM, error trackers, traces, and test snapshots **contain no raw tokens or client secrets**.

### Step 10 — Verify Real Rollout

After canary deployment, monitor 401/403, introspection latency, AS errors, cache hit/miss, backend bypass, and domain authorization metrics. Do not expand rollout when trust/identity guarantees are missing.

## 27. Production Checklist for Spring Security Opaque-Token Resource Server

1. **Choose the right Resource Server role**, without confusing OAuth Client/Authorization Server.
2. **Use a Resource Server dependency** compatible with your Spring Boot/Security version.
3. **Configure a trusted introspection URI**, never letting requests specify the endpoint.
4. **Manage introspection credentials via a secret manager**, with rotation/auditing.
5. **Use an explicit `SecurityFilterChain`**, defaulting to deny for unpermitted routes.
6. **Analyze CSRF and sessions per architecture**; do not disable CSRF blindly if using cookies/BFF.
7. **Check `active` as boolean true**, never using HTTP 200 as evidence the token is active.
8. **Map `scope` to `SCOPE_*`** and test exact permissions per route/method.
9. **Add audience validation** if required by the AS–RS contract; do not check scope alone.
10. **Separate issuer, subject, client, and tenant contexts** in multi-issuer/multi-tenant setups.
11. **Check object/owner/tenant permissions** in the domain service to prevent BOLA.
12. **Do not self-parse opaque tokens as JWTs**, and do not trigger uncontrolled fallback validation.
13. **Extend `OpaqueTokenIntrospector` safely**, delegating to a trusted AS source and failing closed.
14. **Bound introspection HTTP duration/size**, configuring TLS, timeouts, retries, and connection pooling.
15. **Cache with finite TTL**, never exceeding `exp` and scoped to the right caller/issuer/resource context.
16. **Have a suitable revocation mechanism**: invalidation or deny overlay if fast revocation is needed.
17. **Never let old cached active entries overwrite newer denies**, testing races and event ordering.
18. **Define an AS outage policy**, never turning missing metadata into ALLOW.
19. **Verify DPoP/mTLS additionally if required**, never assuming the opaque DSL enforces binding on its own.
20. **Do not trust identity headers from clients**, protecting the gateway→backend trust boundary.
21. **Test authn and authz separately**: 401, 403, audience, scope, object, and active=false.
22. **Use MockMvc/WebTestClient and a mock AS contract**, not just controller unit tests.
23. **Never log raw Bearer/refresh tokens or introspection secrets**, including on error paths.
24. **Monitor latency, AS failures, stale caches, and revoke-to-deny SLO**.
25. **Verify against your actual Spring Security API/version** before implementing custom classes or advanced DSL.

**Conclusion:** **Opaque token support in Spring Security** provides the foundation for a Spring Boot **Resource Server** to receive Bearer tokens, perform **OAuth 2.0 introspection**, and produce `Authentication`/`GrantedAuthority` for URL- and method-level security. It eliminates the need for the RS to understand opaque token structures itself while allowing the AS to decide whether a token remains `active`. However, `.oauth2ResourceServer(...opaqueToken...)` **does not replace** audience checks, object/tenant authorization, DPoP/mTLS sender-binding, timeout management, caching, and revocation. A proper implementation treats introspection metadata as **authoritative input that still requires proper context and policy enforcement**, and never fails open without valid token evidence.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Client, AS, RS, grants, and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** HTTP Bearer tokens, `invalid_token`, `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` and metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens before expiration and scope of impact.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** matching audience/resource.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS token binding.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** DPoP proofs and sender-constrained tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth 2.0 security best practices.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** signed responses if the AS supports the profile.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Token:** configuring servlet and reactive resource servers.
- **Spring Boot Reference — OAuth 2.0 Resource Server Auto-configuration:** `spring.security.oauth2.resourceserver.opaquetoken` properties.
- **OWASP API Security Top 10 — Broken Object Level Authorization:** per-object access control.
- **OWASP Logging Cheat Sheet:** protecting credentials in logs and telemetry.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** evaluating CSRF for browsers/sessions.
