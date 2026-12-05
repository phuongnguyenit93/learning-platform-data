# Mapping Scopes to Authorities

In the **Principals and Authorities** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, the lesson **Mapping Scopes to Authorities** focuses on the question: **how does a `scope` permission granted by the Authorization Server (AS) in OAuth 2.0 become a `GrantedAuthority` used by the Resource Server (RS) to protect APIs in Spring Security?**

This module aims at understanding **opaque access tokens**, distinguishing them from JWTs, and how a Resource Server verifies validity using **RFC 7662 Token Introspection**, while managing scopes, audiences, expiration, revocation, caching, and resilience. This lesson focuses on the **scope-to-authority mapping step**: a token can be `active:true` without necessarily having permission to enter an endpoint; valid `scope` is only one input to the authorization decision.

**Core rule:**

> In Spring Security OAuth2 Resource Server under standard configuration, scope `orders:read` is represented as authority `SCOPE_orders:read`. Route rules use `hasAuthority("SCOPE_orders:read")` to require that permission. **Do not invent authorities not present in the AS-verified scope, and do not confuse an active token with permission on all resources.**

**Version caveat:** Examples follow the style of **Spring Boot 3.x + Spring Security 6.x Servlet + Java 17+**. APIs/DSL and default converters may vary across versions; before deploying, consult the Spring Security Reference/Javadoc matching your actual dependencies. The following content explains standard models and testing strategies, and does not assert that every Spring release handles every AS extension identically by default.

**Learning objectives:**

1. Distinguish OAuth `scope`, Spring `GrantedAuthority`, `role`, and business authorization.
2. Understand the pipeline AS → introspection response → `OAuth2AuthenticatedPrincipal` → `BearerTokenAuthentication` → SecurityContext → request/method authorization.
3. Know how to verify default `SCOPE_`-prefixed authority names and why `hasRole` does not replace `hasAuthority`.
4. Handle missing scopes, empty strings, malformed scopes, duplicate scopes, and lookalike strings.
5. Verify token issuer, audience, expiry, and revocation status before trusting authorities.
6. Write a custom `OpaqueTokenIntrospector` to filter scopes using an allowlist without escalating permissions or leaking PII.
7. Use `SecurityFilterChain`, `@PreAuthorize`, and object-level authorization according to their proper responsibilities.
8. Test 401 vs 403, AS outages, cross-audience/cross-tenant, caching, mTLS/DPoP, and logging.
9. Build a test matrix, runbook, and checklist for production.

---

## 1. Why convert scopes to authorities?

OAuth 2.0 uses **scope** to describe the access boundaries granted to an access token. Meanwhile, Spring Security checks a principal's permissions via the set of **`GrantedAuthority`** inside an `Authentication` object.

The two terms belong to **two different abstraction layers**:

- **`scope`:** grant/token information managed by AS under OAuth.
- **`GrantedAuthority`:** the data type Spring Security uses when applying authorization rules.
- **`SCOPE_...`:** the common mapping convention turning a scope into a clearly named authority.
- **Route/method rules:** decide which authority is required.
- **Business rules:** further determine whether the caller has permission for the specific object/tenant.

For example, token T is issued by AS with `scope="orders:read"`. When calling `GET /api/orders/123`, RS must prove the token is active and has the right audience, then create authority `SCOPE_orders:read` for Spring to check the route. However, RS must still check whether the principal has permission to read **order 123**; scope does not mean permission to read all orders.

### 1.1. Not a permission self-declared by the request sender

A Client cannot write:

```http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <OPAQUE_TOKEN>
X-Scopes: orders:read orders:write
```

and cause RS to grant `SCOPE_orders:write`. The `X-Scopes` header is unauthoritative data. Only scopes from **valid introspection/trust evidence** may be used to create authorities.

## 2. How scopes flow in an opaque-token Resource Server

```mermaid
flowchart TD
    C["OAuth client"] -->|"Bearer opaque token T"| F["BearerTokenAuthenticationFilter"]
    F --> AM["AuthenticationManager / ProviderManager"]
    AM --> P["OpaqueTokenAuthenticationProvider"]
    P --> I["OpaqueTokenIntrospector"]
    I -->|"POST /introspect + RS caller auth"| AS["Authorization Server"]
    AS --> STATE[("Token state / grants")]
    STATE --> AS
    AS -->|"active, scope, aud, exp, iss..."| I
    I --> PRINCIPAL["OAuth2AuthenticatedPrincipal"]
    PRINCIPAL --> MAP["Authority mapping: scope -> SCOPE_*"]
    MAP --> AUTH["BearerTokenAuthentication"]
    AUTH --> SC["SecurityContext"]
    SC --> ROUTE["hasAuthority / @PreAuthorize"]
    ROUTE --> OBJ["Owner/tenant/object authorization"]
    OBJ --> API["Business handler"]
```

The diagram shows the **logical flow**; a specific implementation may build authorities directly inside the introspector before the provider constructs `BearerTokenAuthentication`. Invariant: **Spring must only use authorities derived from verified token metadata**.

### 2.1. HTTP interaction between RS and AS

RS sends:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
```

AS returns:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read orders:write",
  "exp": 1893456900,
  "sub": "orders-subject-42"
}
```

In the example contract, RS checks `active`, issuer, audience, expiry, and then interprets **two space-separated scopes**: `orders:read` and `orders:write`.

### 2.2. Result once mapped

```text
AS metadata:
    scope = "orders:read orders:write"

Spring authorities:
    SimpleGrantedAuthority("SCOPE_orders:read")
    SimpleGrantedAuthority("SCOPE_orders:write")

Authentication:
    isAuthenticated() = true
    authorities       = [SCOPE_orders:read, SCOPE_orders:write]

HTTP authorization:
    GET  /api/orders/** requires SCOPE_orders:read
    POST /api/orders/** requires SCOPE_orders:write
```

A token with `active:true` but lacking `orders:write` can **authenticate successfully**, and then be rejected at the **authorization** step when calling POST.

## 3. What does RFC 7662 say about the scope field?

**RFC 7662 Token Introspection** requires the introspection response to have a boolean `active` field. Other fields such as `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, `iat`, `nbf`, and `token_type` are **optional per the base schema**.

The `scope` field, if returned per RFC 7662, is **a string** containing a space-separated list of scopes, with semantics matching OAuth 2.0.

```json
{"active": true, "scope": "orders:read orders:write"}
```

**Distinguish "optional per RFC" from "mandatory per application contract":** if a GET route requires `orders:read`, a response lacking scope or equivalent permission evidence will **not** permit that route. Never assume "no scope means all scopes."

### 3.1. Active false carries no authorities

```json
{"active": false}
```

Inactive, unknown, expired, or revoked tokens must not be turned into authenticated principals. AS should also avoid disclosing metadata alongside an inactive token per RFC 7662. An HTTP 200 response with `active:false` is a successful introspection call **indicating the token is not active**.

### 3.2. Introspection endpoints must protect metadata

The RS introspection client must authenticate itself and be authorized by AS to view metadata for appropriate tokens. If AS returns scopes and subjects of tokens belonging to other issuers/tenants/resources to any caller, that is **metadata leakage**. Scopes are not passwords, but scope names can expose privileged APIs, roles, or internal architecture.

## 4. How do scope, authority, role, and permission differ?

| Concept | Where defined | Example | Meaning |
| --- | --- | --- | --- |
| **OAuth scope** | AS/grant/token | `orders:read` | Access category granted to the token |
| **Spring GrantedAuthority** | RS/Spring Security | `SCOPE_orders:read` | Permission representation used for authorization checks |
| **Role** | Application/organization policy | `ROLE_ADMIN` | Permission group, usually following its own convention |
| **Business permission** | Domain/tenant/resource policy | "Read only orders of tenant A" | Specific permission on an object |
| **Audience** | AS/token | `orders-api` | Which RS is permitted to accept the token |
| **Principal** | Verified identity | `orders-subject-42` | Subject/workload bound to `Authentication` |
| **Authentication** | Spring Security | `BearerTokenAuthentication` | Authentication result with principal, credentials, and authorities |

**Do not collapse these layers into a single string.** A Billing token with scope `orders:read` from a misconfigured grant still must not be accepted at Orders when `aud` does not match.

### 4.1. Roles do not automatically form from scopes

`hasRole("ADMIN")` in many Spring configurations checks for the authority prefixed with `ROLE_`. It is **not equivalent** to `hasAuthority("SCOPE_ADMIN")`.

The two authorities below are **different**:

```text
SCOPE_admin
ROLE_ADMIN
```

Even if the name suggests privilege, do not automatically convert `scope=admin` into `ROLE_ADMIN`. If an application designs such a mapping, it must have an **AS trust contract, allowlist, risk review, and negative tests**.

## 5. Default `SCOPE_` rule in Spring Security

In Spring Security OAuth2 Resource Server with opaque tokens, the common mapping of the standard introspector implementation is:

```text
Scope từ response:
  "inventory:read inventory:write"

GrantedAuthority:
  SCOPE_inventory:read
  SCOPE_inventory:write
```

The authority name is formed by:

```text
authority = "SCOPE_" + scope
```

**The `SCOPE_` prefix is a Spring Security convention, not a mandatory format that AS must put into `scope`.** AS normally returns `inventory:read`, not `SCOPE_inventory:read`.

### 5.1. Do not double-prefix

If AS returns `scope="orders:read"`, Spring needs authority `SCOPE_orders:read`. A buggy custom mapper could produce `SCOPE_SCOPE_orders:read`. Then the right matcher will fail to match.

### 5.2. Do not assume the mapping rule is immutable

A project may define a custom `OpaqueTokenIntrospector` or `AuthenticationProvider` bean, replacing the default mapping. When reading real code, check:

- Which introspector implementation is used by the filter chain?
- How is response `scope` handled by the parser?
- Is it normalized or mapped into different permissions?
- Does `principal.getAuthorities()` properly have `SCOPE_...`?
- Are unexpected authorities like `ROLE_ADMIN` added outside the contract?

**Unit testing a standalone bean does not prove the filter chain uses that bean.** Test real HTTP requests through Spring Security.

## 6. Minimal example with Spring Boot and Resource Server

### 6.1. Dependencies

```xml
<dependencies>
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

Let Spring Boot manage compatible versions; avoid manually mixing `spring-security-*` versions outside Boot's dependency management.

### 6.2. Introspection configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}
```

The three properties configure the RS→AS connection. The secret is a placeholder and must be supplied via a secret manager or runtime environment. **`client-id`/`client-secret` belong to the RS introspection caller, not the OAuth client sending the bearer token**.

### 6.3. Route configuration by authority

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            // CHỈ dành cho API stateless, Bearer-only, không có cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

The example targets an API **not using browser sessions/cookies for authentication**. If the project uses browser cookies or form login, **CSRF** protection must be designed instead of copying the disable config. When multiple `SecurityFilterChain` beans exist, verify matchers/ordering across all routes.

### 6.4. What the example does NOT verify via properties alone

- Whether the token's audience matches `orders-api`.
- Whether the issuer matches the approved AS if required by contract.
- Whether the token was revoked during a cache window.
- Whether the token has `cnf` requiring mTLS/DPoP proof.
- Whether the user has permission for the specific order/tenant.

**Scope-to-authority is one step in the pipeline**, not a substitute for those checks.

## 7. Deciding 401 vs 403

A proper API must distinguish **unauthenticated** from **authenticated but lacking permission**.

| Situation | Authentication | Authorization | Typically appropriate response |
| --- | --- | --- | --- |
| Missing Bearer token on protected route | No valid principal | Cannot check permissions yet | `401` |
| Non-existent/expired/revoked token | Failed | Does not run | `401`, `invalid_token` when appropriate |
| AS returns `active:false` | Failed | Does not run | `401` |
| Active token but wrong issuer/audience | Invalid for RS | Must not pass | Usually `401` |
| Active token, right audience, missing `orders:write` | Succeeded | Fails POST rule | `403`, `insufficient_scope` when appropriate |
| Right scope but order belongs to another tenant | Succeeded | Domain deny | `403` or `404` per policy |
| AS introspection timeout/503 | **No proof of active status** | Does not run | Fail closed; possibly `503` if exception handling is configured |
| AS returns `429` | **Token could not be verified** | Does not run | Fail closed; backoff and error policy |

**Do not claim every Spring Security version automatically returns `503` on AS timeout.** Design an exception taxonomy and run integration tests to map infrastructure errors accurately without creating a fake authenticated principal.

### 7.1. Bearer challenge

Missing or invalid tokens may return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Valid tokens lacking scope may return:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

The examples show **RFC 6750 response shapes**, and do not guarantee every custom handler sends the exact headers automatically. Do not expose user/token metadata or stack traces in error responses.

## 8. `hasAuthority`, `hasAnyAuthority`, and matcher order

Common rules:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")

.requestMatchers(HttpMethod.POST, "/api/orders/**")
    .hasAuthority("SCOPE_orders:write")

.requestMatchers("/api/reports/**")
    .hasAnyAuthority("SCOPE_reports:read", "SCOPE_reports:admin")
```

### 8.1. "Any" vs "All"

- `hasAnyAuthority("A", "B")`: requires only **one** of the two.
- `hasAuthority("A")`: requires authority `A`.
- If an endpoint requires **both A and B**, use an appropriate authorization expression/composed policy instead of `hasAnyAuthority`.

Spring Security 6.x example can use:

```java
.requestMatchers("/api/exports/**")
    .access((authentication, context) -> {
        var names = authentication.get().getAuthorities().stream()
            .map(a -> a.getAuthority())
            .collect(java.util.stream.Collectors.toSet());
        boolean allowed =
            names.contains("SCOPE_orders:read")
            && names.contains("SCOPE_exports:create");
        return new org.springframework.security.authorization.AuthorizationDecision(allowed);
    })
```

This is an **illustrative DSL snippet**; verify the API signature against your Spring Security version. For complex policies, prefer extracting a separate `AuthorizationManager` or combining managers per supported version API, and verify routes with integration tests.

### 8.2. First matching rule matters

Spring request matchers are normally evaluated in declaration order inside the configuration. If you write:

```java
.requestMatchers("/api/**").permitAll()
.requestMatchers("/api/orders/**").hasAuthority("SCOPE_orders:read")
```

in the same authorization rules in that order, the broad rule can match first, preventing the narrow policy from applying. Always test route coverage, matchers, and chain ordering.

### 8.3. Do not use `authenticated()` instead of a scope check

`anyRequest().authenticated()` only requires an authenticated principal; it **does not require `SCOPE_orders:write`**. A sensitive API needs explicit rules or method/service policies. Choosing default deny with `anyRequest().denyAll()` helps prevent new routes from being opened unintentionally.

## 9. Method Security with `@PreAuthorize`

Not every API is sufficiently protected by HTTP method/path checks alone. A service may be called from multiple controllers, jobs, or message consumers; **method-level authorization** places constraints close to business operations.

### 9.1. Enabling method security

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
```

### 9.2. Checking scope at the service layer

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto readOrder(String orderId) {
        return loadAuthorizedOrder(orderId);
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public void updateOrder(String orderId, UpdateOrderCommand command) {
        updateAuthorizedOrder(orderId, command);
    }
}
```

This is an illustrative code skeleton: `OrderDto`, `UpdateOrderCommand`, and `loadAuthorizedOrder`/`updateAuthorizedOrder` must be implemented by the project. Those functions **must still check subject/tenant/object ownership**.

### 9.3. Self-invocation/proxy trap

Depending on Spring's proxy/advice mechanism, one method directly calling another method on the same object can **bypass the method security interceptor**. Do not just write `@PreAuthorize` and assume every invocation path goes through the proxy. Test calls from controllers, other services, and internal paths.

## 10. How do scope and principal differ?

`OAuth2AuthenticatedPrincipal` holds two key sets of information:

- **Attributes:** verified metadata such as `sub`, `client_id`, `aud`, `scope`, `exp`.
- **Authorities:** the `GrantedAuthority` instances Spring uses for authorization.

For example:

```java
OAuth2AuthenticatedPrincipal principal = ...;

Object scopeClaim = principal.getAttribute("scope");
var authorities = principal.getAuthorities();
```

**Do not equate attributes with authorities.** A custom introspector might preserve full `scope` in attributes while **filtering** authorities to the resource; if business code directly reads `scopeClaim` and grants permissions outside the allowlist, it can bypass mapping.

### 10.1. Principal name is not scope

`principal.getName()` does not mean the same thing as `scope`. For user flows, principal identity may be based on `sub`; for Client Credentials, it may be a client/workload identity per AS contract. Do not assume every opaque token has a human user or email.

### 10.2. Do not serialize the entire Authentication

`BearerTokenAuthentication`, principal attributes, or credentials retained by Spring may contain the bearer token or PII. Do not log:

```java
log.info("auth={}", SecurityContextHolder.getContext().getAuthentication());
```

Do not send `principal.getAttributes()` intact in business API responses. Build purpose-specific DTOs, or log safe event fields like outcome, route group, and request ID.

## 11. Parsing scope accurately: space-separated string

In RFC 6749, OAuth scope values take the form of a **space-delimited list**. A typical RFC 7662 response:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

RS creates **two** authorities, not a single authority containing the whole string.

### 11.1. Cases to distinguish

| `scope` response | Reasonable interpretation |
| --- | --- |
| `"orders:read"` | One scope |
| `"orders:read orders:write"` | Two scopes |
| `""` | No scopes |
| Absent | No scope metadata; do not assume full access |
| `"orders:read orders:read"` | Duplicate scope; normalize or reject per contract |
| `"orders:reader"` | Different scope from `orders:read` |
| `"Orders:read"` | Different scope from `orders:read` if policy is case-sensitive |
| `"orders:read,payroll:admin"` | Invalid string vs space-delimited contract; do not split by comma and grant permissions |
| `["orders:read", "orders:write"]` | Not standard RFC 7662 string `scope`; only support if AS–RS contract explicitly declares the extension |
| `{"scope":"orders:read"}` | Wrong type on field; reject per contract |

### 11.2. Case-sensitivity and exact comparison

Authority names are strings. `SCOPE_orders:read` differs from `SCOPE_orders:reader` and `SCOPE_Orders:Read`.

Wrong:

```java
if (scopeString.contains("read")) {
    authorities.add(new SimpleGrantedAuthority("SCOPE_orders:read"));
}
```

With `scope="orders:reader"` or `scope="payroll:read"`, the code above could grant `orders:read` unlawfully.

Right: parse tokens with boundaries, compare the **entire scope string** against an allowlist.

### 11.3. Do not automatically change letter case

If AS grants `Orders:Read` while RS needs `orders:read`, do not lowercase for "convenience" unless that is a reviewed system contract. Changing case can merge two distinct permissions.

## 12. Naming scopes by resource and action

Choose a naming convention that distinguishes **resource** and **operation**:

```text
orders:read
orders:write
orders:cancel
reports:read
payments:initiate
payments:approve
```

There is no fixed global vocabulary of scope names in OAuth 2.0; organizations define them per AS/RS contract.

### 12.1. Advantages of resource-qualified scopes

If only `read` is used, a token issued for one resource can cause confusion if presented to another resource when audience validation fails. Scopes like `orders:read` reduce ambiguity, though **they do not replace audience checks**.

### 12.2. One scope does not automatically imply another

For instance, `orders:write` **does not automatically imply** `orders:read`. If policy intends write to permit read, express it explicitly in the AS grant or RS policy; do not imply it implicitly.

### 12.3. Wildcard scopes have no automatic meaning

`orders:*` or `*` only has special meaning if AS and RS both define its semantics. Spring's `hasAuthority("SCOPE_orders:read")` **does not automatically treat `SCOPE_orders:*` as a match**. Writing your own wildcard matcher can open overly broad permissions if not strictly tested.

## 13. Audience check must precede trusting authorities

A token can be `active:true` and have `scope="orders:read"` yet `aud=["billing-api"]`. It must not be used to access Orders.

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["billing-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

An RS that skips audience checking can suffer **cross-resource token substitution**.

### 13.1. Filtering scope alone is insufficient

Wrong:

```text
if scope contains "orders:read":
    allow GET /api/orders/**
```

Right:

```text
if not verified_active:
    reject
if not trusted_issuer:
    reject
if not correct_audience:
    reject
if expired_or_revoked:
    reject
derive only allowed authorities from verified scope
then authorize route and business object
```

### 13.2. `iss`/`aud` are optional in RFC 7662

If AS does not return `aud` or `iss`, the application must have a proven equivalent **AS–RS contract and attestation**. A lesson using them as mandatory fields in examples **does not mean RFC 7662 always forces AS to return them**.

## 14. Scope minimization: least privilege and minimal data

A token:

```text
aud   = [orders-api, payroll-api, reports-api]
scope = orders:read payroll:admin reports:write
```

has a **large blast radius** if leaked and can expose unrelated permission metadata to RS.

A better strategy is usually **issuing tokens for the exact audience** and required scopes, e.g., via **RFC 8707 Resource Indicators** or AS resource policy:

```text
aud   = [orders-api]
scope = orders:read
```

When multi-audience tokens are genuinely necessary, RS can **map only authorities belonging to its own resource**, without altering `aud` to pretend the token was issued solely for RS. If AS returns a scoped metadata projection, preserve accurate semantics and restrict it to the introspection caller's permissions.

### 14.1. Least privilege does not mean cutting security obligations

Do not strip `cnf` or identity needed for object authorization just because you "want fewer attributes." At minimum, keep **enough evidence** to check permissions properly.

## 15. Customizing OpaqueTokenIntrospector: choosing the right extension point

Real-world cases needing non-default mapping:

- AS returns scopes from a dedicated field, requiring normalization **after proving the response is trustworthy**.
- RS wants only `orders:*` authorities granted by AS, excluding scopes of other resources.
- RS needs additional issuer/audience/expiry checks.
- AS uses rich authorization details, needing conversion into resource-scoped permissions.
- The application must avoid putting user PII from introspection into SecurityContext unnecessarily.
- Legacy role migration needs governed mapping instead of default `SCOPE_`.
- RS must enforce token profile (Bearer-only vs mTLS/DPoP) to prevent downgrade.

### 15.1. Do not customize `AuthenticationManager` when only a scope mapper is needed

In an opaque resource server, **wrapping `OpaqueTokenIntrospector`** or using the version-supported converter extension point is usually enough. Avoid building a provider that "allows if AS is down."

### 15.2. Standard decorator

```text
AS-backed OpaqueTokenIntrospector
    -> validate issuer, audience, expiry, profile
    -> parse trusted scope exactly
    -> intersect with RS allowed scopes
    -> build minimal OAuth2AuthenticatedPrincipal
    -> OpaqueTokenAuthenticationProvider
    -> BearerTokenAuthentication
```

**Do not skip checking `active` in the delegate**, and do not loosen permissions by adding new scopes just because a route requires them.

## 16. Java: policy profile and data types

Example RS has contract:

- issuer `https://auth.example.test`;
- audience `orders-api`;
- `scope` is a space-delimited string;
- `exp` must be present and unexpired;
- only map authorities `orders:read` and `orders:write`;
- sender-constrained tokens are not accepted on the **Bearer-only route** in the example;
- principal identity comes from AS-verified `sub` or `client_id`.

Note: the **Bearer-only restriction applies only to the illustrative pipeline**; DPoP/mTLS routes need a different profile with proper request-proof verification.

### 16.1. Contract interface and policy

```java
import java.time.Clock;
import java.util.Set;
import java.util.Objects;

public record ResourceScopePolicy(
        String issuer,
        String audience,
        Set<String> acceptedScopes,
        Clock clock) {

    public ResourceScopePolicy {
        Objects.requireNonNull(issuer);
        Objects.requireNonNull(audience);
        Objects.requireNonNull(acceptedScopes);
        Objects.requireNonNull(clock);

        if (issuer.isBlank() || audience.isBlank()) {
            throw new IllegalArgumentException("issuer/audience required");
        }
        acceptedScopes = Set.copyOf(acceptedScopes);
    }
}
```

`acceptedScopes` is an **allowlist**, not a list of scopes automatically granted to every token.

### 16.2. Why is an allowlist needed?

Suppose AS returns:

```json
{
  "active": true,
  "scope": "orders:read payroll:admin"
}
```

Orders only accepts **`SCOPE_orders:read`**; `payroll:admin` must not become an authority at Orders even though the string was actually returned by AS. If AS issues overly broad tokens, **AS scope design** must also be reviewed, not just filtered at RS.

## 17. Java: introspector class validating metadata and mapping authorities

The example below has enough depth to show the important steps. It **assumes the AS-backed delegate has already verified `active`**. To prevent a wrong-type `scope` field from turning into unexpected permissions, the parser only accepts a string per RFC 7662. Some AS adapters may normalize `scope` into a collection; in that case extend the parser **per contract and tests**, rather than casting ambiguously.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersScopeIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final ResourceScopePolicy policy;

    public OrdersScopeIntrospector(
            OpaqueTokenIntrospector delegate,
            ResourceScopePolicy policy) {
        this.delegate = Objects.requireNonNull(delegate);
        this.policy = Objects.requireNonNull(policy);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate kiểm RFC 7662 active/caller auth/TLS,
        // throw khi inactive hoặc không thể xác minh.
        OAuth2AuthenticatedPrincipal source = delegate.introspect(token);

        if (source == null) {
            throw new BadOpaqueTokenException("No verified principal");
        }

        Object rawIssuer = source.getAttribute("iss");
        if (!(rawIssuer instanceof String issuer)
                || !policy.issuer().equals(issuer)) {
            throw new BadOpaqueTokenException("Untrusted issuer");
        }

        Object rawAudience = source.getAttribute("aud");
        if (!hasAudience(rawAudience, policy.audience())) {
            throw new BadOpaqueTokenException("Wrong token audience");
        }

        Instant expiry = parseExpiry(source.getAttribute("exp"));
        if (expiry == null || !policy.clock().instant().isBefore(expiry)) {
            throw new BadOpaqueTokenException("Missing or expired token");
        }

        // Ví dụ chỉ chấp nhận bearer thuần.
        if (source.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Sender-constrained token requires another pipeline");
        }

        Set<String> grantedScopes = parseScope(source.getAttribute("scope"));

        Collection<GrantedAuthority> authorities = new ArrayList<>();
        Set<String> projectedScopes = new LinkedHashSet<>();
        for (String scope : policy.acceptedScopes()) {
            if (grantedScopes.contains(scope)) {
                projectedScopes.add(scope);
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }

        String subject = nonBlankString(source.getAttribute("sub"));
        String clientId = nonBlankString(source.getAttribute("client_id"));
        String principalName = subject != null ? subject : clientId;

        if (principalName == null) {
            throw new BadOpaqueTokenException("Principal ID unavailable");
        }

        Map<String, Object> attributes = new LinkedHashMap<>();
        attributes.put("iss", policy.issuer());
        // Bài giả định AS–RS contract cho một resource audience tại Orders.
        attributes.put("aud", List.of(policy.audience()));
        attributes.put("exp", expiry);
        attributes.put("scope", String.join(" ", projectedScopes));

        if (subject != null) {
            attributes.put("sub", subject);
        } else {
            attributes.put("client_id", clientId);
        }

        // Không copy username/email/jti/internal risk flags.
        return new DefaultOAuth2AuthenticatedPrincipal(
            principalName, attributes, authorities);
    }

    static Set<String> parseScope(Object raw) {
        if (raw == null) {
            return Set.of();
        }
        if (!(raw instanceof String scopes)) {
            throw new BadOpaqueTokenException("Invalid scope metadata type");
        }
        if (scopes.isBlank()) {
            return Set.of();
        }

        Set<String> parsed = new LinkedHashSet<>();
        for (String candidate : scopes.trim().split(" +")) {
            if (!candidate.matches("[A-Za-z0-9:._-]+")) {
                // Đơn giản hóa theo naming contract CỤ THỂ của Orders.
                // Không phải toàn bộ syntax scope-token của RFC 6749.
                throw new BadOpaqueTokenException("Invalid scope syntax");
            }
            parsed.add(candidate);
        }
        return parsed;
    }

    static boolean hasAudience(Object raw, String expected) {
        if (raw instanceof String aud) {
            return aud.equals(expected);
        }
        if (raw instanceof Collection<?> values) {
            return values.stream().anyMatch(
                item -> item instanceof String s && expected.equals(s));
        }
        return false;
    }

    static Instant parseExpiry(Object raw) {
        if (raw instanceof Instant instant) {
            return instant;
        }
        if (raw instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }
        if (raw instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        return null;
    }

    static String nonBlankString(Object raw) {
        if (raw instanceof String value && !value.isBlank()) {
            return value;
        }
        return null;
    }
}
```

**Important technical notes:**

- This is a **specific illustrative profile**, not a standard converter usable for every OAuth AS. The regex `[A-Za-z0-9:._-]+` is **narrower than RFC 6749 scope-token syntax** and is only valid if Orders' AS–RS contract specifies such scope names; production must design parser/validation matching the AS profile.
- `scope` from RFC 7662 is a string; introspector implementations may normalize the representation. Before using the class, **check the actual `OAuth2AuthenticatedPrincipal.getAttribute("scope")` on your Spring Security version and AS**. If the delegate returns `Collection<String>`, add a tested branch and fail closed on invalid elements.
- If AS returns `exp` NumericDate while the adapter uses `BigInteger`/`Double`, normalize with integer and overflow checks. Do not blindly truncate floating numbers and accept tokens.
- `aud` in the example is projected to one RS audience **only after verifying it exists in the token**; if the token is truly multi-audience, document the projection semantics so no one mistakes it for an intact copy of the grant. A safer design is usually issuing single-audience tokens from the start.
- `sub`/`client_id` can be sensitive identifiers. Retain only fields needed for object/workload authorization; do not echo them in public responses.
- If RS requires `nbf`, `token_type`, tenant, client state, or grant-specific permissions, add corresponding validations.
- For sender-constrained profiles, there must be a separate validator checking `cnf` and **request proof**; do not simply delete the `cnf`-blocking check and let it through.
- Unit tests and AS HTTP integration are mandatory to ensure no wrong scope mapping, expired tokens, or issuer confusion.

### 17.1. Why not copy `source.getAuthorities()`?

A delegate might return `ROLE_ADMIN` or `SCOPE_payroll:admin` from another custom mapping. If the mapper only appends Orders authorities while preserving old authorities, it can **retain privileges exceeding RS policy**.

The right approach is **building new authorities from verified scopes intersected with the RS allowlist**, not copying the old collection unless there is an explicit policy.

### 17.2. Why not add scopes yourself?

Wrong:

```java
authorities.add(new SimpleGrantedAuthority("SCOPE_orders:write"));
// Chỉ vì endpoint cần quyền viết, dù token không có orders:write.
```

Right:

```text
result_authorities =
    granted_scopes_from_trusted_AS
    INTERSECT
    resource_server_allowed_scopes
    THEN prefix "SCOPE_"
```

This is an important invariant: **a mapper can narrow permissions, never escalate them**.

## 18. Registering the introspector and wiring the filter chain

There are two common ways:

1. Let Spring Boot auto-configure the AS-backed introspector from properties when customization is not needed.
2. If customization is needed, create an **explicit AS-backed delegate**, wrap it with `OrdersScopeIntrospector`, and attach it to the right `SecurityFilterChain`.

### 18.1. Configuring delegate via properties

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}

app:
  security:
    oauth:
      expected-issuer: https://auth.example.test
      expected-audience: orders-api
      allowed-scopes:
        - orders:read
        - orders:write
```

`app.security.oauth.*` is a **custom namespace**, not automatically used by Spring Security without `@ConfigurationProperties`/bean wiring.

### 18.2. Creating delegate and wrapper explicitly

Depending on Spring Security version, the AS-backed implementation may be `NimbusOpaqueTokenIntrospector` or another builder/implementation supported by official docs. Illustrative example for a version with the corresponding constructor:

```java
import java.time.Clock;
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class TokenIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret) {

        OpaqueTokenIntrospector asDelegate =
            new NimbusOpaqueTokenIntrospector(
                introspectionUri, rsClientId, rsClientSecret);

        ResourceScopePolicy policy = new ResourceScopePolicy(
            "https://auth.example.test",
            "orders-api",
            Set.of("orders:read", "orders:write"),
            Clock.systemUTC());

        return new OrdersScopeIntrospector(asDelegate, policy);
    }
}
```

**Important:**

- The class/constructor above is an **example for a Spring Security 6.x branch**; some versions moved or replaced the HTTP introspector implementation. **Do not copy if your current API differs**: consult Javadoc/dependencies and pick the implementation supported by your project's version.
- Defining a custom `OpaqueTokenIntrospector` bean can cause Boot auto-config **not to create a delegate**. Avoid creating a wrapper whose constructor injects the same `OpaqueTokenIntrospector` interface without a qualifier, which easily causes circular dependencies/ambiguous wiring.
- Runtime secrets must not be hard-coded; the code above receives them from externalized properties.
- Hard-coded policy issuer/audience/scopes values are for illustration only; production should inject typed validated configuration.
- The example does not customize transport timeouts/TLS/credential rotation; add them per deployment.

### 18.3. Attaching properly to SecurityFilterChain

```java
@Bean
SecurityFilterChain ordersApi(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(introspector)))
        .build();
}
```

This is a snippet placed in a configuration class with imports; policies for routes outside `/api/orders/**` must be added. With multiple filter chains, integration tests must prove the right route actually uses the custom introspector.

## 19. Client Credentials and Authorization Code differ in principal

Scope-to-authority does not require every token to have a human subject.

### 19.1. Client Credentials (machine-to-machine)

AS may grant:

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "client_id": "reporting-batch-worker",
  "exp": 1893456900
}
```

RS can use `client_id` from AS as the workload principal and create authority `SCOPE_reports:read`. **Do not invent `sub=user-guest` or use email** when there is no user. If quotas/business policies rely on client identity, `client_id` may be a mandatory field per contract.

### 19.2. Authorization Code + PKCE (end user)

AS may grant:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "orders-scoped-user-42",
  "exp": 1893456900
}
```

RS creates `SCOPE_orders:read` yet **user ownership** is still checked by scoped `sub` and object/tenant policy. Do not grant permission on another user's resources just because the token has read scope.

### 19.3. Scopes also relate to client policy

AS may restrict scopes by client registration, grant type, consent, and resource indicators. RS must not "fill in" permissions because a client was registered as "trusted." **The current token must only grant permissions AS actually confirmed**.

## 20. Multi-tenant: right scope does not mean seeing every order

In a multi-tenant system, `orders:read` only describes the **action type**, not permission to read every order across every organization.

```text
Token T: active=true; aud=orders-api
         scope=orders:read
         sub=tenant-a-user-42

Request: GET /api/tenants/tenant-b/orders/123

Scope check:    PASS (SCOPE_orders:read)
Tenant check:   DENY (principal A không được xem đơn B)
```

RS must bind identity from a **trusted AS/domain identity** to tenant, ownership, delegation, and object policies. Header `X-Tenant-ID`, URL `/tenants/{tenantId}`, or tenant name in a query is the **target resource identifier**, not proof the caller is permitted in that tenant.

### 20.1. Issuer namespace is also a security boundary

`SCOPE_orders:read` from issuer A does not automatically prove permission for issuer B. If RS serves multiple issuers, it must verify the right issuer/audience and keep cache/identity mappings isolated by issuer, tenant, and policy version.

### 20.2. Checking ownership after `@PreAuthorize`

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto readOrder(String tenantId, String orderId) {
    var actor = currentAuthenticatedActor(); // từ principal đã xác minh
    return orderRepository
        .findByIdAndTenantId(orderId, actor.tenantId())
        .filter(order -> policy.canRead(actor, order))
        .map(orderMapper::toDto)
        .orElseThrow(ResourceNotAccessibleException::new);
}
```

This is **Java pseudocode**. `currentAuthenticatedActor`, repository, mapper, and policy must be defined by the application; do not trust the caller's `tenantId` in place of principal tenant membership.

## 21. An endpoint needing two scopes: AND operation, not OR

An order export operation may require **both** `orders:read` and `exports:create`.

| Token | Granted scopes | Has both scopes? |
| --- | --- | --- |
| A | `orders:read` | No |
| B | `exports:create` | No |
| C | `orders:read exports:create` | Yes if other checks pass |

`hasAnyAuthority(...)` checks **at least one authority**. If both are needed, write an AND policy:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and " +
    "hasAuthority('SCOPE_exports:create')")
public ExportJob createExport(ExportRequest request) {
    return exportService.scheduleAuthorized(request);
}
```

Do not assume `orders:write` implies `orders:read` or `orders:admin` implies all scopes, unless explicitly specified by the AS–RS contract. The business service must still restrict object/tenant, data types, quotas, and audits.

## 22. Should scope be converted to role?

Spring uses the `ROLE_` convention for `hasRole`, yet an OAuth scope is not automatically a role. A legacy application using `hasRole("ADMIN")` should not blindly map `scope=admin` to `ROLE_ADMIN`.

If conversion is unavoidable, you need:

1. Active token, valid issuer/audience.
2. **Explicit resource-scoped mapping**, not substring checking or an `admin` suffix.
3. The new role **must not exceed the permissions the scope actually represents**.
4. Risk review and regression tests for routes using that role.
5. Do not read client-supplied `X-Roles` or `X-Scopes` to create roles.

Example approved internal policy:

```text
(issuer A, aud orders-api, scope orders:operate)
    -> SCOPE_orders:operate
    -> optional ORDER_OPERATOR_FOR_ORDERS

Do NOT automatically grant ROLE_PLATFORM_ADMIN.
```

Best when possible is keeping contextual authorities like `SCOPE_orders:operate` or building an explicit domain `AuthorizationManager`.

## 23. Sender-constrained tokens: authority mapping alone cannot stop replay

A leaked opaque Bearer token can be replayed at the right-audience RS while the token remains active. `GrantedAuthority` only represents permission; it does not prove **the presenter holds the corresponding private key**.

| Mechanism | What else is needed beyond scope? |
| --- | --- |
| Bearer over HTTPS | TLS, right audience, expiry, revocation |
| mTLS certificate-bound token | `cnf.x5t#S256` and verified TLS client certificate **on the current request** |
| DPoP-bound token | `cnf.jkt` and DPoP proof including signature, `htm`, `htu`, `iat`, `jti`, `ath`, nonce when required |

### 23.1. mTLS example

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:read",
  "cnf": {"x5t#S256": "BASE64URL_SHA256_DER_CERT"}
}
```

Only use `SCOPE_payments:read` after verifying the mTLS proof of the **same request** matches the binding per RFC 8705; do not trust `X-Client-Cert` publicly sent by a client.

### 23.2. DPoP example

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "cnf": {"jkt": "BASE64URL_JWK_THUMBPRINT"}
}
```

With RFC 9449, verify the DPoP JWT proof, signature, request method/URI, access-token hash, `jti` replay, and iat/nonce per profile. **`introspect(String token)` does not contain the HTTP request, TLS certificate, or DPoP header**, so separate request-level verification is needed. Do not strip `cnf` and let a bound token pass as plain Bearer.

## 24. Caching introspection stores authorities and also has revocation lag

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Token State
    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS->>DB: Read
    DB-->>AS: active=true, scope=orders:write
    AS-->>RS: Verified metadata
    Note over RS: Cache trong TTL hợp đồng
    C->>AS: Revoke T
    AS->>DB: Commit revoked(T)
    DB-->>AS: Commit OK
    C->>RS: Gửi lại T
    Note over RS: Cached active có thể còn hạn
    RS->>AS: Introspect lại sau TTL
    AS-->>RS: active=false
    RS-->>C: Deny
```

**`SCOPE_orders:write` in cache is not a permanent permission**; the cache entry must retain token lifetime and policy.

### 24.1. TTL capped by expiry

\[
TTL_{\mathrm{effective}}
=\max(0,\min(TTL_{\mathrm{configured}},exp-now-margin))
\]

For example, token has 6 seconds left, cache config is 30 seconds, margin is 1 second → max TTL is 5 seconds. When `exp` is absent, apply TTL per AS–RS contract or reject if `exp` is a mandatory field.

### 24.2. Keys partitioned by trust context

```text
cache_key =
    issuer_id + ":" + authenticated_rs_identity + ":" +
    expected_audience + ":" + tenant_context + ":" +
    authority_policy_version + ":" +
    HEX(HMAC_SHA256(cache_secret, raw_token))
```

Do not use the raw access token as a Redis key/log/metric label. Do not reuse a cached Orders principal for Billing, or from another issuer. If the allowlist/authority policy changes, invalidate or re-namespace.

### 24.3. AS replica lag and negative cache

If an AS read replica still returns active after revocation, lowering RS TTL alone may not solve it. Measure **end-to-end revocation enforcement lag**. Do not cache AS 429/503/timeouts as `active:false`; negative caching for garbage tokens must bound size/TTL/eviction.

## 25. When AS cannot verify the token, do not invent fake scopes

Serious bug:

```java
try {
    return delegate.introspect(token);
} catch (RuntimeException ex) {
    return makePrincipal("SCOPE_orders:read");
}
```

This is **fail-open**: an outage turns into permissions.

| Status | Decision |
| --- | --- |
| **Verified active** | Check issuer/audience/exp/binding then map scopes |
| **Verified inactive** (AS `active:false`) | Reject credential, do not create principal |
| **Verification unavailable** (timeout, 429, 503, TLS/schema) | **Grant no permissions**, handle temporary error |

Normally invalid token → 401, authenticated but missing scope → 403. AS outage may be represented as 503 if **the application configures it specifically**; do not assume Spring maps every HTTP client error to 503.

## 26. Principal projection and privacy

AS may return `username`, email, `jti`, `sub`, `client_id`, or internal risk flags. A mapper that only filters authorities while copying all attributes still risks **leaking PII in SecurityContext, logs, APM, and error responses**.

Only create attributes serving policy:

```java
Map<String, Object> safe = new LinkedHashMap<>();
safe.put("iss", verifiedIssuer);
safe.put("aud", List.of(expectedAudience));
safe.put("exp", verifiedExpiry);
safe.put("scope", String.join(" ", resourceGrantedScopes));
if (scopedSubjectNeeded) {
    safe.put("sub", trustedScopedSubject);
}
```

Keep `client_id` if business quotas need workload identity, and **keep `cnf` if sender-constrained routes must verify proof**. AS should also have a per-RS introspection response allowlist so excess data is not sent over the wire.

Good log:

```json
{
  "event": "oauth.authorization_denied",
  "service": "orders-api",
  "route_group": "orders-write",
  "reason": "insufficient_scope",
  "request_id": "req-730"
}
```

Do not log `Authorization`, secrets, full `Authentication`, raw introspection JSON, `sub`/`jti`, or token fingerprints as metric labels.

## 27. Unit testing scope parser with JUnit 5

```java
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import static org.junit.jupiter.api.Assertions.*;

class ScopeParserTest {
    @Test
    void parsesSpaceDelimitedScopes() {
        assertEquals(Set.of("orders:read", "orders:write"),
            OrdersScopeIntrospector.parseScope(
                "orders:read orders:write"));
    }

    @Test
    void emptyScopeGrantsNothing() {
        assertEquals(Set.of(),
            OrdersScopeIntrospector.parseScope(null));
        assertEquals(Set.of(),
            OrdersScopeIntrospector.parseScope(""));
    }

    @Test
    void duplicateScopeDoesNotAddPrivilege() {
        assertEquals(Set.of("orders:read"),
            OrdersScopeIntrospector.parseScope(
                "orders:read orders:read"));
    }

    @Test
    void nearMatchRemainsDifferent() {
        var scopes = OrdersScopeIntrospector.parseScope("orders:reader");
        assertFalse(scopes.contains("orders:read"));
    }

    @Test
    void caseIsSignificant() {
        var scopes = OrdersScopeIntrospector.parseScope("Orders:Read");
        assertFalse(scopes.contains("orders:read"));
    }

    @Test
    void rejectsWrongTypeForThisContract() {
        assertThrows(BadOpaqueTokenException.class, () ->
            OrdersScopeIntrospector.parseScope(
                java.util.List.of("orders:read")));
    }

    @Test
    void rejectsCommaSeparatedScopes() {
        assertThrows(BadOpaqueTokenException.class, () ->
            OrdersScopeIntrospector.parseScope(
                "orders:read,orders:write"));
    }
}
```

**Limitation:** the example parser only accepts `String`; other AS adapters may normalize `scope` into a collection. In that case extend the parser **per contract**, rather than assuming every Spring version yields a String. The example's regex is narrower than `scope-token` in RFC 6749, and must be adjusted if AS uses different scope names.

## 28. Unit testing custom introspector authority mapping

Use `Clock.fixed` so expiry checks do not depend on the machine clock.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import static org.junit.jupiter.api.Assertions.*;

class OrdersScopeIntrospectorTest {
    static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    static final ResourceScopePolicy POLICY =
        new ResourceScopePolicy(
            "https://auth.example.test", "orders-api",
            Set.of("orders:read", "orders:write"),
            Clock.fixed(NOW, ZoneOffset.UTC));

    static OAuth2AuthenticatedPrincipal principal(
            String scope, String aud) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "subject-42",
            Map.of(
                "iss", "https://auth.example.test",
                "aud", List.of(aud),
                "scope", scope,
                "exp", NOW.plusSeconds(300),
                "sub", "subject-42",
                "email", "should-not-leak@example.test"),
            List.of(new SimpleGrantedAuthority("ROLE_ADMIN")));
    }

    static OrdersScopeIntrospector mapper(
            OAuth2AuthenticatedPrincipal input) {
        OpaqueTokenIntrospector delegate = token -> input;
        return new OrdersScopeIntrospector(delegate, POLICY);
    }

    @Test
    void grantsOnlyVerifiedRelevantScopes() {
        var actual = mapper(principal(
            "orders:read payroll:admin", "orders-api"))
            .introspect("synthetic-active");

        var names = actual.getAuthorities().stream()
            .map(a -> a.getAuthority())
            .collect(java.util.stream.Collectors.toSet());

        assertEquals(Set.of("SCOPE_orders:read"), names);
        assertFalse(names.contains("ROLE_ADMIN"));
        assertFalse(actual.getAttributes().containsKey("email"));
    }

    @Test
    void rejectsWrongAudience() {
        assertThrows(BadOpaqueTokenException.class, () ->
            mapper(principal("orders:read", "billing-api"))
                .introspect("synthetic-active"));
    }

    @Test
    void emptyScopeGivesNoAuthorities() {
        var result = mapper(principal("", "orders-api"))
            .introspect("synthetic-active");
        assertTrue(result.getAuthorities().isEmpty());
    }
}
```

**Unit tests use a stub delegate returning a principal without going through AS**: they do not yet test RFC 7662 `active`, caller authentication, HTTP/TLS, or the filter chain. Integration tests are needed before production.

## 29. HTTP integration and MockMvc: must verify real authorities

Unit testing the parser/wrapper does not prove:

- Whether `BearerTokenAuthenticationFilter` actually reads the Bearer header.
- Whether `SecurityFilterChain` has the right matcher/ordering.
- Whether AS receives `POST /introspect` with RS's credentials.
- Whether Spring's introspector implementation parses `scope` into the expected shape.
- Whether `active:false` produces an authentication failure.
- Whether a route lacking authority returns 403 or is blocked earlier by CSRF.
- Whether method/business authorization actually works.
- That no alternate provider/chain lets requests slip through.

### 29.1. Test AS server returns a token with real scopes

WireMock, MockWebServer, or an isolated test AS can be used:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900,
  "sub": "subject-42"
}
```

Do not just mock `OAuth2AuthenticatedPrincipal` in all tests: doing so can skip **Spring's HTTP parser** and default scope mapping.

### 29.2. MockMvc sketch

```java
// PSEUDOCODE: cần MockMvc có Spring Security filters,
// AS test server/introspector, controller và service test phù hợp.

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-write-token"))
    .andExpect(status().isOk());
```

**Design tests for the right cause:** a POST `403` can come from CSRF (if enabled), owner/tenant, expired token, or missing scope. To prove missing authority, keep **all other conditions valid** and inspect the appropriate reason/handler behavior.

### 29.3. Do not use only `@WithMockUser`

`@WithMockUser` can pre-populate SecurityContext and **skip the Bearer token → RFC 7662 → authorities path**. It is useful for testing business/method authorization independently, but there must be integration tests with a real Bearer header.

### 29.4. Check response status and challenge

- Invalid/inactive token → usually `401` with appropriate Bearer challenge.
- Active token, right audience, missing scope → usually `403`/`insufficient_scope`.
- AS 429/503/timeout → do not grant permissions, though the HTTP error type depends on the configured exception handler.
- Object/tenant deny → 403 or 404 per data disclosure policy.

Do not hard-code every error to `403` or assert every AS outage defaults to `503`.

## 30. Test matrix of 80 scope → authority test cases

The table below illustrates **end-to-end** criteria; each item should map to specific unit tests, integration tests, monitoring, or review evidence.

| # | Scenario | Expected result |
| ---: | --- | --- |
| 1 | `active:true` token, right issuer/audience, read scope | Has `SCOPE_orders:read` |
| 2 | `active:true` token, right issuer/audience, write scope | Has `SCOPE_orders:write` |
| 3 | `scope="orders:read orders:write"` | Two separate authorities |
| 4 | `scope=""` | No authorities self-granted |
| 5 | `scope` absent | Do not infer full access |
| 6 | `scope="orders:read orders:read"` | Duplicate creates no new privilege |
| 7 | `scope="orders:reader"` | Does not match `orders:read` |
| 8 | `scope="Orders:Read"` | Not automatically lowercased |
| 9 | Comma-separated scope outside contract | Not split and granted permissions |
| 10 | `scope` is a map | Reject schema per contract |
| 11 | `scope` collection from custom adapter | Only accepted when explicitly supported by contract/tests |
| 12 | `scope` has disallowed characters per policy | Reject, do not silently grant |
| 13 | `scope=payroll:admin` at Orders | No payroll authority granted |
| 14 | `scope=orders:read payroll:admin` | Grant only Orders per allowlist |
| 15 | Valid scope but mapper copies old `ROLE_ADMIN` | Test detects privilege leak |
| 16 | Mapping `orders:read` to `ROLE_ADMIN` | Test must fail without policy |
| 17 | Mapper adds `orders:write` itself | Test fails if AS did not grant write |
| 18 | Mapper produces `SCOPE_SCOPE_orders:read` | Test catches double prefix |
| 19 | `hasAuthority("SCOPE_orders:read")` with read token | Matches |
| 20 | `hasRole("orders:read")` with read token | Not treated as equivalent |
| 21 | `hasAnyAuthority(read,write)` with read token | Matches per OR |
| 22 | Policy requires both read and export, only read present | Denies per AND |
| 23 | Policy requires both read and export, both present | Passes scope layer |
| 24 | `orders:write` but route requires read | Does not assume write implies read |
| 25 | Undefined wildcard `orders:*` | Does not automatically match `orders:read` |
| 26 | Active token with wrong issuer | Reject before trusting authorities |
| 27 | Active token with wrong audience | Reject before trusting authorities |
| 28 | AS omits `iss` when required by contract | Reject |
| 29 | AS omits `aud` when required by contract | Reject |
| 30 | Multi-audience token containing Orders | Accept only per exact AS–RS policy |
| 31 | Multi-audience token not containing Orders | Reject |
| 32 | Token expired at `now == exp` | Reject |
| 33 | Token `exp` in the past | Reject |
| 34 | Wrong type/unit for `exp` | Reject or normalize per contract, tested |
| 35 | Revoked token | No auth success after enforcement window |
| 36 | HTTP 200 + `active:false` | Reject credential |
| 37 | HTTP 200 missing `active` | Do not create principal |
| 38 | HTTP 200 `active:"true"` | Reject wrong type |
| 39 | AS HTTP 401 due to wrong RS caller secret | Fail closed, alert config |
| 40 | AS HTTP 403 due to unauthorized RS caller | Do not expose token metadata |
| 41 | AS HTTP 429 | Do not treat as inactive, do not grant |
| 42 | AS HTTP 503/timeout | Do not grant fake authority |
| 43 | TLS AS certificate hostname mismatch | Do not send credentials to untrusted peer |
| 44 | AS redirects to foreign host | Do not send token/RS secret outside trust |
| 45 | Non-existent token | No authorities |
| 46 | Right scope but wrong tenant | Business authorization deny |
| 47 | Right scope but wrong order owner | Deny object |
| 48 | User-supplied `client_id` header | Does not alter trusted principal |
| 49 | Client Credentials token missing `sub` | Uses workload identity when contract permits |
| 50 | User token missing `sub` for object-owned route | Deny if no valid alternative identity |
| 51 | Excess `username`/email in introspection | Principal projection does not leak PII |
| 52 | Full Authentication logged | Privacy test catches it |
| 53 | Raw bearer token appears in trace | Secret redaction test catches it |
| 54 | Token fingerprint used as metric label | Privacy/cardinality test fails |
| 55 | Cache key is raw token | Security review/test catches it |
| 56 | Cache key mixes issuer A/B | Test detects cross-issuer confusion |
| 57 | Cache key mixes RS callers Orders/Billing | Do not reuse projected authorities |
| 58 | Cache lacks policy version | Test invalidation on mapper change |
| 59 | Positive cache TTL exceeds `exp` | Unacceptable |
| 60 | Token revoked while cache still valid | Measure lag against approved policy |
| 61 | AS replica stale after revocation | Measure end-to-end enforcement lag |
| 62 | AS timeout and cache TTL expired | Do not use stale active |
| 63 | Cache HTTP 503 as inactive | Test fails due to wrong semantics |
| 64 | Negative cache flooded with random tokens | Bounded size/TTL/eviction |
| 65 | Single-flight coalesces same token | Reduces duplicate AS requests |
| 66 | 1,000 distinct tokens cause load | Rate/concurrency limits protect AS |
| 67 | mTLS token right scope but wrong cert | Reject sender binding |
| 68 | mTLS token missing cert | Reject on bound route |
| 69 | DPoP token right scope but missing proof | Reject |
| 70 | DPoP `ath` mismatches token | Reject |
| 71 | DPoP `jti` replayed across two instances | Replay protection rejects |
| 72 | Introspection cache hit yet wrong DPoP proof | Reject per request |
| 73 | Client spoofs `X-Client-Cert` | Do not trust public header |
| 74 | Client sends `X-Issuer` to select AS | Prevent SSRF/token exfiltration |
| 75 | `securityMatcher` does not protect Orders | Integration test detects public route |
| 76 | `permitAll` matcher matches before scope rule | Route coverage test detects it |
| 77 | `@WithMockUser` test passes while introspection is broken | Bearer E2E detects it |
| 78 | POST gets 403 due to CSRF instead of scope | Test identifies exact reason |
| 79 | Spring Boot/Security upgrade changes scope converter | Contract/regression tests detect it |
| 80 | Scope mapping policy changes while old principal cached | Reprojection/invalidation before trusting permissions |

### 30.1. Criteria that cannot be proven by a single unit test

- **AS HTTP contract:** requires integration test against a real endpoint and RS client authentication or equivalent stub.
- **Spring filter coverage:** must test via Bearer header/MockMvc or real HTTP server.
- **Object/tenant authorization:** requires database policy fixtures.
- **mTLS/DPoP:** requires verified transport/proof and replay-store tests.
- **Revocation lag:** requires end-to-end tests with AS state/replicas/cache.
- **Secrets/PII:** requires inspecting logs/traces/APM using test markers.
- **Config drift:** requires runtime effective-config validation, not just reading YAML in Git.

## 31. Gherkin: core behavior scenarios

```gherkin
Feature: OAuth opaque token scope trở thành Spring GrantedAuthority

  Scenario: Token active có scope read trở thành authority tương ứng
    Given AS xác minh token T active cho orders-api
    And token T có scope orders:read
    When client gọi GET /api/orders/123 bằng T
    Then Spring có authority SCOPE_orders:read
    And request còn phải qua object ownership policy

  Scenario: Token active nhưng thiếu scope write
    Given T active, đúng issuer/audience, chưa expired
    And T chỉ có scope orders:read
    When client POST /api/orders yêu cầu orders:write
    Then Authentication thành công
    And authorization từ chối vì thiếu SCOPE_orders:write
    And response là 403 theo API contract

  Scenario: Wrong audience chặn scope dù chuỗi scope đúng
    Given T active với aud=billing-api và scope orders:read
    When client gọi Orders API bằng T
    Then token validation từ chối
    And Orders không cấp authority có hiệu lực

  Scenario: Scope gần giống không khớp
    Given AS chỉ cấp scope orders:reader
    When Orders mapper xử lý token
    Then mapper không tạo SCOPE_orders:read

  Scenario: Role của delegate không được copy vô điều kiện
    Given delegate trả SCOPE_orders:read và ROLE_ADMIN
    And policy Orders chỉ cho phép orders:read
    When wrapper map authorities
    Then principal chỉ có SCOPE_orders:read
    And không giữ ROLE_ADMIN

  Scenario: Không tự cấp write khi AS chưa cấp
    Given scope từ AS chỉ là orders:read
    When custom mapper chạy
    Then SCOPE_orders:write không xuất hiện

  Scenario: Tenant khác bị chặn dù scope đúng
    Given token có SCOPE_orders:read và thuộc tenant A
    When client đọc đơn hàng của tenant B
    Then object/tenant authorization từ chối

  Scenario: Token bị thu hồi không sinh authorities mới
    Given T đã revoked tại nguồn có thẩm quyền
    And RS không có positive cache hợp lệ
    When client gửi T tới API
    Then AS trả active=false
    And RS không tạo authenticated principal

  Scenario: AS outage không được tạo principal giả
    Given RS không có cache validation còn hạn
    And AS introspection timeout
    When client trình bày bearer token
    Then RS không tạo SCOPE_orders:read
    And business operation không chạy

  Scenario: DPoP proof sai không được vượt qua nhờ scope đúng
    Given token DPoP-bound active có SCOPE_reports:read
    And request DPoP proof có ath sai
    When RS kiểm request
    Then proof verifier từ chối dù scope hợp lệ

  Scenario: Bảo vệ token khỏi logs
    Given client gửi một synthetic bearer token
    When RS introspect rồi authorize
    Then logs không chứa raw Authorization header
    And metrics không chứa subject hoặc token ID làm label
```

Gherkin is a **behavior specification**, not yet an executable test suite without step definitions, fixtures, AS stubs, and assertions.

## 32. Case study: Orders, Billing, and Reports sharing an Authorization Server

Suppose AS issues opaque access tokens and all three RSs use RFC 7662. Each RS has its own caller credentials and appropriate introspection permissions.

| API | Audience | Primary scopes | Required principal | Additional checks |
| --- | --- | --- | --- | --- |
| Orders | `orders-api` | `orders:read`, `orders:write` | Scoped `sub` | Order owner/tenant |
| Billing | `billing-api` | `payments:read`, `payments:initiate` | Client/actor reference | mTLS certificate binding and transactions |
| Reports | `reports-api` | `reports:read` | `client_id` workload | Quota/service-level authorization |

### 32.1. Valid scenario

Client sends an Orders token with `scope="orders:read"`. AS returns active true, valid issuer/aud/exp. Orders mapper creates `SCOPE_orders:read`. GET route passes, domain check verifies subject belongs to tenant/order → returns authorized data.

### 32.2. Insufficient scope scenario

The token remains active with read scope, yet the client sends POST. Spring authentication succeeds; matcher `hasAuthority("SCOPE_orders:write")` denies with 403. Do not refresh the token or blame AS when the cause is a **missing grant**.

### 32.3. Cross-audience scenario

A Billing token with `payments:read` is presented at Orders. Even if AS returns active true, Orders must **reject the wrong audience**, rather than attempting to map Billing scopes to Orders roles.

### 32.4. Cache-before-revoke scenario

Reports token is active, RS caches `SCOPE_reports:read`; AS revokes the token. Reports may continue seeing cached active up to the allowed TTL, so revoke lag must be measured. More sensitive Billing may choose lower TTL and mTLS binding; this is an **operational policy**, not a universal hard-coded value.

### 32.5. AS failure scenario

An RS is flooded with random tokens causing AS slowdowns/429s. RS must not grant default principals and must not skip scope checks. Increase AS capacity, apply pre-auth rate limiting, bounded retries, concurrency limits, and single-flight where appropriate. Do not turn an outage into `permitAll`.

## 33. Observability: measuring authority decisions without leaking credentials

Useful metrics:

- `opaque_introspection_requests_total` by RS caller and safe outcome.
- `opaque_authentication_failures_total` by `inactive`, `wrong_audience`, `wrong_issuer`, `malformed`.
- `resource_authorization_denied_total` by route group and `insufficient_scope`/`object_denied`.
- `introspection_latency_seconds` p50/p95/p99.
- `introspection_cache_hit_ratio`, cache TTL, and eviction.
- `revocation_enforcement_lag_seconds` by resource/region, not by token.
- `scope_mapping_unexpected_metadata_total` by safe field category.
- `security_policy_version` and non-sensitive config revision.

### 33.1. Avoid high-cardinality metrics

Do not put raw tokens, `sub`, `jti`, email, DPoP `jti`, or per-token HMAC fingerprints into labels. Those labels both explode cardinality and create tracking/correlation handles.

### 33.2. Know which layer blocked the request

`401 invalid_token` differs from `403 insufficient_scope` and `403 object_denied`. If dashboards lump all three into "login failed," operators may tell clients to obtain a new token when the real issue is missing scope or BOLA.

### 33.3. Do not log the entire Authentication

`BearerTokenAuthentication` or principal may contain credentials and sensitive metadata. Log only safe outcomes, route templates, request IDs, and reason enums; do not serialize objects.

## 34. Common anti-patterns

| Anti-pattern | Risk | Remediation |
| --- | --- | --- |
| Using `active:true` as permission to read all endpoints | Authorization bypass | Scope/route/object policy |
| Using `hasRole("orders:read")` instead of `hasAuthority("SCOPE_orders:read")` | Rule mismatch | Check convention |
| Checking scope with `contains("read")` | Near-match privilege escalation | Parse exact tokens |
| Auto-lowercasing scopes | Merges distinct permissions | Match exact case per contract |
| Comma-separated scopes split without review | Grants permissions outside schema | Parse/validate per RFC/AS profile |
| Adding `ROLE_ADMIN` from generic `admin` scope | System-wide privilege escalation | Explicit resource policy |
| Copying all delegate authorities | Retains privileges outside RS | Build authorities from allowlist |
| Prefixing to `SCOPE_SCOPE_...` | Policy mismatch | Test mapping |
| Adding missing scopes so endpoint runs | Privilege escalation | Never grant ungranted permissions |
| Using only `authenticated()` for update endpoints | No write scope required | Explicit rules |
| Using `hasAnyAuthority` instead of AND | Missing one scope still passes | Composed policy |
| Skipping audience because scope exists | Cross-resource token reuse | Aud validation |
| Trusting issuer from client header | SSRF/confusion | Trusted AS registry |
| Treating Client Credentials tokens as human users | Wrong identity/ownership | Workload principal policy |
| Skipping tenant/object checks | BOLA/IDOR | Domain authorization |
| Positive caching past `exp` | Expired token still works | Bounded TTL |
| Sharing cache across issuers/tenants/policies | Cross-context principal leak | Scoped cache namespace |
| Caching `503` as `active:false` | False inactive/masks outage | Error taxonomy |
| Using stale active when AS is unavailable | Fail-open | Deny/unavailable |
| Stripping `cnf` of bound tokens | Token replay/downgrade | Per-request proof verification |
| Logging full `Authentication` | Raw token/PII leak | Structured allowlist logs |
| Using only `@WithMockUser` | Skips testing introspection/mapper | Bearer HTTP integration |
| 403 from CSRF mistaken for passing scope check | False confidence in tests | Verify exact cause |
| Custom bean not used by filter chain | Expected mapping does not run | E2E route tests |

## 35. Rollout runbook for new scope mappings

### Before changes

1. Lock down AS issuer, audience, scope contract, and resource policy.
2. Verify actual `scope` from AS-backed introspector, matching String/collection type.
3. List all HTTP routes, method security, and object/tenant policies.
4. Define allowlist; **new mappings must not invent permissions not granted by AS**.
5. Evaluate role conversions/wildcards, DPoP/mTLS, PII, and revocation lag.
6. Finalize cache TTL, policy version, and invalidation plan.

### During implementation

1. Write exact parser and unit tests for case/duplicates/near-matches.
2. Place issuer/aud/exp validation before trusting authorities.
3. Build new authorities from trusted scopes intersected with resource allowlist.
4. Do not copy full principal/roles out of scope.
5. Wire the right `OpaqueTokenIntrospector`/filter chain.
6. Enforce route and method policies.
7. Protect TLS/AS credentials and secrets redaction.
8. Verify cache namespaces and expiry.

### Before production

1. Run parser/mapper unit tests.
2. Run AS HTTP contract tests.
3. Run MockMvc/E2E using real Bearer headers.
4. Test wrong audience/issuer, expired/revoked, missing scopes.
5. Test 401 vs 403, ownership/tenant, and CSRF interactions.
6. Test AS 429/503/timeouts and verify no fail-open.
7. If sender-constrained, test DPoP proof/replay and mTLS certificate mismatches.
8. Test cache invalidation/revoke lag and anti-token-spraying.
9. Verify logs/metrics/APM contain no raw tokens/PII.
10. Canary with monitoring for false-denies, privilege-denies, and a rollback plan.

### On failure

Never resolve a series of 403s by changing `hasAuthority` to `permitAll`. First confirm the token is active, issuer/audience match, actual granted scopes, mapper/route policies, and business tenant permissions. If there is an AS outage, address capacity/trust/credentials without **inventing fake permissions**.

## 36. System verification checklist

### AS and token metadata

- [ ] RS only trusts configured AS/issuers and authenticates the introspection caller.
- [ ] `active` is checked as a proper boolean; inactive tokens create no principal.
- [ ] `aud`/`iss`/`exp` are processed per AS–RS contract.
- [ ] Scope comes from an authoritative source, not user-supplied headers.
- [ ] Inactive/revoked/expired tokens receive no authorities.
- [ ] Scopes are issued narrowly per resource/least privilege.

### Spring mapping

- [ ] Scope tokens are parsed accurately, case-sensitive, no substring matching.
- [ ] `SCOPE_` prefix is applied exactly once.
- [ ] `hasAuthority`/`hasAnyAuthority`/AND policies match semantics.
- [ ] Scopes are not automatically turned into admin roles.
- [ ] `GrantedAuthority` instances outside the allowlist are not copied.
- [ ] `OAuth2AuthenticatedPrincipal` retains only necessary metadata.
- [ ] Client Credentials uses appropriate workload identity.
- [ ] Method/route matchers and multiple filter chains are verified.

### Business authorization and binding

- [ ] Object/tenant/owner checks are independent of scopes.
- [ ] `authenticated()` does not replace authority rules on sensitive routes.
- [ ] mTLS/DPoP tokens are only accepted when request proof is valid.
- [ ] `cnf` is not stripped from profiles requiring binding.
- [ ] Replay checks are not bypassed on introspection cache hits.

### Cache, resilience, and monitoring

- [ ] Positive TTL never exceeds `exp` or policy.
- [ ] Cache keys isolate issuer, RS, tenant, and policy version.
- [ ] Negative cache size/TTL are bounded and 429/503 are not cached as inactive.
- [ ] AS outage does not create fake authorities or use stale active entries.
- [ ] Appropriate rate limits/concurrency/single-flight are in place.
- [ ] Revoke enforcement lag is measured.
- [ ] Logs/metrics/traces do not expose raw tokens, secrets, or PII.
- [ ] Contract tests run after Spring Security/Boot upgrades.

## 37. Self-check questions

1. Why are OAuth scopes and Spring GrantedAuthorities not the same data type?
2. Which authority does scope `orders:read` usually become?
3. Who is the authoritative source confirming an opaque token's scopes?
4. Does RFC 7662 require the `scope` field?
5. Why does `active:true` not mean the token can read every order?
6. When HTTP introspection returns 200 with `active:false`, may RS create a principal?
7. How do `hasAuthority("SCOPE_orders:read")` and `hasRole("orders:read")` differ?
8. How does `hasAnyAuthority` differ from requiring **both** authorities?
9. Why is `orders:reader` not treated as `orders:read`?
10. What risk can automatic scope lowercasing introduce?
11. When AS returns duplicate scopes, what should the mapper do?
12. Why must authority `SCOPE_orders:write` not be invented when a token only has read?
13. If the delegate returns `ROLE_ADMIN` not in RS policy, should it be copied?
14. Do wildcard scopes have default semantics in Spring's `hasAuthority`?
15. How should a token with Orders scope but Billing audience be handled?
16. When AS does not return `aud`, what conditions does RS need to stay safe?
17. Must Client Credentials tokens have a human `sub`?
18. Why might `client_id` be needed for workload quotas?
19. When is `sub` sensitive metadata?
20. Right scope yet the order belongs to another tenant—what must happen?
21. By which self-invocation/proxy path can `@PreAuthorize` be bypassed?
22. Why is `@WithMockUser` insufficient to prove scopes were created from introspection?
23. Does an HTTP 403 from CSRF prove `insufficient_scope`?
24. Why must positive cache TTL be capped by `exp`?
25. Why can AS replica lag keep a revoked token active even with a short RS TTL?
26. What risks arise from a cache key using only the raw token?
27. When the allowlist policy changes, how must old cached authorities be handled?
28. How do AS HTTP 429 and `active:false` differ?
29. Why must RS not fail-open on AS timeouts?
30. How must an mTLS certificate-bound token be verified?
31. Does `cnf.jkt` prove the current DPoP request is valid?
32. On a token state cache hit, can DPoP proof verification be skipped?
33. Why shouldn't the entire `Authentication` be logged?
34. When might mapping OAuth scopes to roles be acceptable?
35. Should an API needing two scopes apply AND or OR?
36. How do you distinguish 401 invalid token, 403 insufficient scope, and 403 object denied?
37. When upgrading Spring Security versions, which components need re-testing?
38. What end-to-end evidence does a "correct" scope-to-authority implementation require?

## 38. Key takeaways

**Scope-to-authority mapping connects permissions granted by the Authorization Server with Spring Security's authorization mechanism.** With opaque tokens:

```text
Client -> Bearer opaque token
       -> Resource Server
       -> RFC 7662 introspection
       -> active/issuer/audience/expiry validation
       -> verified scope: orders:read
       -> GrantedAuthority: SCOPE_orders:read
       -> hasAuthority / @PreAuthorize
       -> owner/tenant/object authorization
```

**Do not grant new scopes in the mapper.** A mapper can restrict scopes via an RS allowlist, but must never create permissions AS did not grant. Do not confuse `SCOPE_` with `ROLE_`, `hasAnyAuthority` with an AND requirement, or `orders:reader` with `orders:read`.

**Scope is only one layer of protection.** The token must still be active, match issuer/audience, and be unexpired/unrevoked; mTLS/DPoP profiles require valid per-request proofs; route/method and object/tenant policies must pass. Introspection caches can lag per TTL/revocation delay, but must never be used past expiry or fail-open when AS is unavailable.

**Write tests proving the real path:** parser/mapper unit tests, AS HTTP contract, Spring Bearer filter, 401/403, object authorization, outages, replay/caching, and redaction. Only when these layers align can authorities built from scopes be considered sound permission evidence.

### Standards and references

- [Spring Security Reference — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and mapping scopes to authorities.
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `AuthenticationManager`, providers, `Authentication`, and `GrantedAuthority`.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `hasAuthority`, matchers, authorization policy.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): resource server integration/auto-configuration.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): `scope` semantics and scope-token syntax.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token` and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `scope`, response metadata, and caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation lifecycle.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained mTLS tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, proof/`jti`/`ath`, and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security best practices.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): BOLA and object-level authorization checks.

*This is a STEP 4 lesson written for module SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN. URIs, epochs, principal identifiers, Java code, TTLs, policies, and tests are technical examples; verify against the exact Spring Security/Javadoc version, run integration tests against a test AS, and perform expert Content QA in STEP 6.*
