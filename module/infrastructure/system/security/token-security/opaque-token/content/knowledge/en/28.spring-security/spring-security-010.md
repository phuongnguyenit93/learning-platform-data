# Spring Authentication Flow

## 1. The problem: how does a Bearer token request flow through Spring?

Suppose an application `orders-mobile` has been issued an **opaque access token** by the **Authorization Server (AS)** and calls the API:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_A1
Accept: application/json
```

`orders-api` is a **Spring Boot** application configured with **Spring Security OAuth2 Resource Server**. From a business perspective, the request should succeed only if:

1. The access token is **still active** according to the AS, not revoked or expired.
2. The token belongs to a trusted **issuer**, issued for the **audience/resource** corresponding to `orders-api`.
3. The token has the **`orders.read` scope** and satisfies other constraints of the AS–RS contract.
4. The user/service principal bound to the token **has permission to read order 42**, not just a general scope.
5. If the token is **sender-constrained** with DPoP/mTLS, the request must carry a valid proof/certificate.

Spring Security provides classes to **read the Bearer token from the HTTP request, authenticate it, create an Authentication, and enforce access control**. However, **not every condition above is automatically checked by the framework by default**: specific issuer/audience conditions, object-level permissions, caching/revocation strategies, sender-binding, and AS error handling may require additional contracts and configuration.

The **"Spring Authentication Flow"** lesson belongs to the **Spring Security** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The goal is to understand the **execution flow from Filter to Authorization**, how to connect **RFC 7662 introspection**, compare opaque tokens with JWTs, and design **scope, audience, expiry, revocation, caching, and fault tolerance** safely.

> **Core rule:** In Spring Security, **Authentication** answers "which subject/Client has this request been verified as?", whereas **Authorization** answers "is this request allowed to access this API or specific record?". `active:true` from introspection does **not** replace full authorization at the RS.

## 2. System overview: a Spring Resource Server is not an Authorization Server

| Component | Primary responsibility | Should not be confused with |
| --- | --- | --- |
| **OAuth Client** | Requests access tokens and presents tokens to APIs | Does not decide whether a token is active or authorized at the RS |
| **Authorization Server (AS)** | Issues tokens, manages grants/refresh/revocation, implements introspection | Not a business controller of `orders-api` |
| **Spring Resource Server (RS)** | Verifies tokens, enforces scopes and API permissions | Does not issue access tokens just because it receives a Bearer header |
| **Token Introspection Endpoint** | Lets authenticated callers query token state per RFC 7662 | Not a public API returning full user profiles |
| **Spring Security Filter Chain** | Intercepts requests before controllers and enforces protection | Not a mechanism to create OAuth grants |
| **Business authorization** | Checks ownership/tenant/entitlements for a specific order | Not just checking `SCOPE_orders.read` |

For example, **Authorization Code + PKCE** occurs earlier between the Client and the AS. The Spring Resource Server in this lesson **receives an already-issued access token**, does not need to know the user's password, and does not call the refresh-token grant on the Client's behalf.

**Opaque token** means the RS usually **does not infer metadata from the token string**. The RS sends the token to the AS to introspect or uses an equivalently designed verification mechanism. Spring provides integration for this model via **`OpaqueTokenIntrospector`**.

## 3. Two processing pipelines: Servlet MVC and Reactive WebFlux

Spring Security has two architectures:

| Architecture | Security entry point | Token flow |
| --- | --- | --- |
| **Servlet / Spring MVC** | `DelegatingFilterProxy` → `FilterChainProxy` → `SecurityFilterChain` | `BearerTokenAuthenticationFilter`, `AuthenticationManager`, `OpaqueTokenIntrospector` |
| **Reactive / Spring WebFlux** | `SecurityWebFilterChain` in the reactive web filter chain | Reactive authentication components and `ReactiveOpaqueTokenIntrospector` |

**Do not directly mix Servlet and Reactive APIs**. The main code in this lesson uses **Spring Boot 3.x / Spring Security 6.x, Java 17+, Servlet MVC**, because class names/DSLs may differ across versions. **When implementing on a newer Spring Security version, check the API/deprecations and dependencies of the exact running version**; the principles of token verification, introspection, and authorization remain the same.

Do not take the `SecurityFilterChain(HttpSecurity)` example in this lesson and drop it into a WebFlux project just because both are called Spring Security.

## 4. Servlet entry point: from container to SecurityFilterChain

In a Servlet application, Spring Security filters are wired into the Servlet container via **`DelegatingFilterProxy`**. The proxy delegates responsibility to **`FilterChainProxy`**, typically registered as the `springSecurityFilterChain` bean.

`FilterChainProxy` selects the **first `SecurityFilterChain` with a matching matcher**. That filter chain may include steps to:

- Set up/load **`SecurityContext`** for the request.
- Read Bearer credentials and trigger authentication.
- Handle additional protections, exceptions, and security headers.
- Check **authorization** per route.

Filter ordering matters and **is configured by the framework according to the enabled filters**. Do not claim a single fixed filter order list applies to every version, every filter, and every configuration type.

```mermaid
flowchart TD
    A[HTTP request tới Servlet container] --> B[DelegatingFilterProxy]
    B --> C[FilterChainProxy]
    C --> D{SecurityFilterChain nào khớp?}
    D -- API chain --> E[Security context + Bearer filter]
    E --> F[AuthenticationManager / provider]
    F --> G[Opaque token introspection]
    G --> H[Authentication trong SecurityContext]
    H --> I[AuthorizationFilter / method security]
    I --> J{Có quyền API/object?}
    J -- Có --> K[Controller / service]
    J -- Không --> L[Reject / access denied]
    D -- Chain khác --> M[Quy tắc security của chain đó]
```

**Common pitfall:** if multiple `SecurityFilterChain`s are configured with incorrect `@Order` and `securityMatcher`, a request may enter a chain that does not enable Resource Server or lacks appropriate authorization rules. Checking **matchers and chain ordering** is part of a security review.

## 5. Standard flow: BearerTokenAuthenticationFilter to introspection

In the Servlet opaque token case, the main classes typically include:

1. **`BearerTokenAuthenticationFilter`** reads the Bearer token value from the request using `BearerTokenResolver`.
2. The filter creates an authentication request as a **`BearerTokenAuthenticationToken`**.
3. The filter calls **`AuthenticationManager`**, typically a `ProviderManager` selecting a provider that supports that request type.
4. For opaque tokens, **`OpaqueTokenAuthenticationProvider`** uses **`OpaqueTokenIntrospector`**.
5. The introspector queries the AS about the token; processes the response per contract.
6. On successful authentication, the provider creates a **`BearerTokenAuthentication`** containing principal and authorities.
7. Spring stores `Authentication` in the request's **`SecurityContext`**; authorization steps and controllers can access the principal.
8. **`AuthorizationFilter`**, method security, and business policy decide whether the operation is allowed.

The class names here describe the common architecture of **Spring Security 6.x Servlet Resource Server**; customizations and other versions may alter extension points.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant A as Authorization Server
    participant Z as Authorization tại RS
    participant B as Business Controller
    C->>F: GET /api/orders/42 + Bearer T1
    F->>M: BearerTokenAuthenticationToken(T1)
    M->>P: authenticate(T1)
    P->>A: RFC 7662 POST /introspect
    A-->>P: active và metadata được công bố
    P-->>M: BearerTokenAuthentication + authorities
    M-->>F: Authentication thành công
    F->>Z: SecurityContext có principal
    Z->>Z: Kiểm route + scope + business policy
    Z->>B: Cho phép nếu đạt tất cả điều kiện
    B-->>C: API response
```

**When a token is invalid**, the pipeline **does not proceed to the controller as an authenticated principal**. When a token is valid but lacks permissions, authentication succeeded while authorization failed. The two failures must be distinguished.

## 6. What happens if a request has no token?

With a configuration allowing only authenticated requests:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Accept: application/json
```

The Bearer filter finds no valid credential to authenticate. The route's **`authenticated()`** rule requires a verified principal. The result is typically **401 Unauthorized** with a **`WWW-Authenticate` Bearer challenge** when the resource server uses the Bearer scheme.

If a route is declared `permitAll()`, a request **without a token** may be allowed to reach the controller. However, **a request carrying a malformed or invalid token** may still be rejected by the Bearer filter before the route's authorization rule is applied. Do not infer that `permitAll()` forces Spring to bypass all authentication mechanisms for requests with a Bearer header.

### Do not parse tokens manually in a Controller

Anti-pattern example:

```java
// KHÔNG KHUYẾN KHÍCH: bỏ qua pipeline Spring Resource Server.
@GetMapping("/api/orders/{id}")
public Order getOrder(
    @RequestHeader("Authorization") String authorization,
    @PathVariable String id) {
  String token = authorization.replace("Bearer ", "");
  return orderService.readWithoutTrustedAuthorization(id, token);
}
```

This approach risks bypassing active/revocation checks, issuer, scope, and Bearer parsing errors. **Let Spring Security authenticate the credential**, then receive the trusted `Authentication` and apply business permissions.

## 7. Configuring dependencies for Spring Boot Resource Server

Gradle example for a **Spring Boot Servlet** application:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Use the project's **Spring Boot dependency management/BOM** to select aligned versions; do not arbitrarily mix `spring-security-*` artifacts across major versions.

If the application only needs to accept opaque access tokens, **do not add Spring Authorization Server to issue tokens itself just for that**. The AS is a separate service unless the architecture is intentionally combined.

If using Maven, the same ideas apply with `spring-boot-starter-oauth2-resource-server` and `spring-security-test`. In a specific Spring Security version, check dependencies for introspection/JOSE against that version's documentation.

## 8. Configuring the introspection endpoint in application.yml

Common Spring Boot configuration example for opaque tokens:

```yaml
server:
  port: 8080

spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

In this configuration:

- `introspection-uri` points to an AS endpoint that the RS **already trusts via configuration**.
- `client-id`/`client-secret` are credentials of the RS (or registered introspection caller) to be allowed to query token state, **not** the mobile app's Client ID/secret.
- Secrets should be **injected from a secret manager/secure environment**, not committed as literal production secrets in source code.
- The endpoint must use **TLS**, and the RS must verify the AS's certificate.
- Do not construct the introspection URI from `iss` or a URL supplied by the API caller before trust verification.

**Configuring a URI and client credentials does not mean issuer/audience have been adequately checked for each token**. The AS and RS need an explicit **metadata contract**; certain attributes must be additionally validated by the RS.

### YAML sample note

The string `${RS_INTROSPECTION_CLIENT_SECRET}` above illustrates a **Spring property placeholder** for an environment variable. Do not let startup logs print secret values; clearly define how secrets are mounted and rotated in the real environment.

## 9. SecurityFilterChain for an API using opaque tokens

Example for **Spring Security 6.x, Java 17+**:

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
public class ApiSecurityConfiguration {

  @Bean
  SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session ->
            session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
  }
}
```

**Important limitations of the example:**

1. `csrf().disable()` is only illustrated for a **truly stateless API using bearer headers, not relying on browser-sent cookies**. For BFF/session cookies, evaluate CSRF and **do not mechanically copy the disable configuration**.
2. `STATELESS` avoids relying on an HTTP session for this API's authentication; it **does not automatically disable all cookies, CSRF protection, CORS, or other security headers**.
3. `securityMatcher("/api/**")` applies only to `/api/**` requests; other requests need **another security chain** or a default deny policy.
4. `hasAuthority("SCOPE_orders.read")` checks the **granted authority** after introspection; it **does not know whether the user has permission for a specific order**.
5. If the AS does not return scopes per contract, the request must not have the corresponding permission; do not map every active token to `SCOPE_orders.read` by default.
6. If the RS requires issuer/audience/exp and sender-binding, **additional checks** per contract are needed; this example does not yet implement all of them.

## 10. A request passing through each layer in the example

Suppose the Client sends Bearer T1 with scope `orders.read`:

| Stage | Input | Result |
| --- | --- | --- |
| Servlet container | `GET /api/orders/42` | Forwards to Spring filter chain |
| `FilterChainProxy` | Request path | Selects API chain matching `/api/**` |
| `BearerTokenAuthenticationFilter` | `Authorization: Bearer T1` | Creates `BearerTokenAuthenticationToken` |
| `AuthenticationManager` / provider | Credential T1 | Calls opaque introspector |
| `OpaqueTokenIntrospector` | T1 | Verifies token at AS per RFC 7662 |
| `OpaqueTokenAuthenticationProvider` | Principal and metadata | Creates authenticated `BearerTokenAuthentication` |
| `SecurityContext` | Authentication | Provides principal/authorities to remaining layers |
| Request authorization | `GET` and `/api/orders/**` | Requires authority `SCOPE_orders.read` |
| Service policy | `orderId=42` and principal | Checks user/tenant can view order 42 |
| Controller | Authorized request | Returns data |

If at the introspection step the token is `active:false`, the request is blocked **before reaching the controller**. If the scope is only `orders.write`, GET may return **403** due to missing `orders.read`. If the scope is right but the user has no permission for order 42, business policy must still reject it.

**Do not log raw T1 just to "see clearly which filter ran"**. Use redacted debug logs, correlation IDs, and controlled test instrumentation.

## 11. RFC 7662 HTTP introspection that Spring must perform

A typical introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_A1&token_type_hint=access_token
```

Successful response:

```json
{
  "active": true,
  "client_id": "orders-mobile",
  "sub": "orders-sub-89f",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

After the token is revoked, expired, or no longer considered active by the AS in the caller's context:

```json
{
  "active": false
}
```

Key points per **RFC 7662**:

- `active` is a **required** field in a successful introspection response.
- `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, and many other fields are **optional per the standard**, but may be **required in the AS–RS contract**.
- HTTP 200 with `active:false` **does not mean the token is valid**.
- `token_type_hint` is only a **hint**, not a guarantee that the token is verified as the right type if the AS/RS does not check it.
- Introspection must **authenticate and authorize the caller**; the RS must not query an arbitrary AS specified by the Client.
- The AS should not return user email/address/profile if the RS does not need it.

Spring's opaque-token support uses the returned metadata to create the principal and authorities; however, **Spring cannot infer an API's issuer/audience policy solely from the AS returning HTTP 200**.

## 12. When introspection fails, how does Spring authenticate?

Three situations have different meanings:

| Situation | Meaning | Handling approach |
| --- | --- | --- |
| HTTP 200, `{"active":true}`, sufficient metadata | Token may be valid according to AS | Proceed to issuer/audience/scope/rights |
| HTTP 200, `{"active":false}` | AS considers token inactive in caller's context | Authentication fails, do not enter controller |
| Timeout, DNS/TLS failure, HTTP 5xx, malformed response | **Cannot verify** or AS error | **Deny**, but classify operational error |

**Fail closed** is an important invariant: when the RS cannot verify the credential, do not fake `active:true` to preserve availability. However, how **Spring Security by default turns exceptions into HTTP statuses** can depend on exception type, provider, and error handler. Do not assume the framework **automatically returns 503 for every introspection outage**; if distinguishing `invalid_token` from service errors is required, you need **proper exception translation, real tests, and avoiding secret logs**.

A resource server **should not force the user to log in again** just because the AS temporarily loses connectivity if the token has not actually been confirmed invalid; user experience and retry policy should reflect the known cause.

## 13. How does Spring map scopes into GrantedAuthority?

Under the common opaque token integration model, Spring converts scopes in metadata into **`GrantedAuthority` with the `SCOPE_` prefix**.

```text
Introspection:
  "scope": "orders.read orders.write"

Spring authorities tương ứng:
  SCOPE_orders.read
  SCOPE_orders.write
```

When configuring:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
```

Spring checks the exact `GrantedAuthority` string. **`hasAuthority("orders.read")` is not equivalent to `hasAuthority("SCOPE_orders.read")`** when the default mapping is used.

Distinguish:

- **Scope** is a permission constraint granted by the AS in the grant/token.
- **GrantedAuthority** is Spring's permission representation after authentication.
- **Role** in Spring is commonly represented as `ROLE_...` when using `hasRole(...)` APIs by convention.
- **Record-level permission** such as "allowed to read order 42" must be checked against business data.

Do not use `hasRole("orders.read")` to check an OAuth scope without a **clear, tested mapping**. Nor assume scope `orders.read` implies `orders.write` or vice versa.

## 14. Requested scope, granted scope, and effective scope

Example:

```text
Client request:     "orders.read orders.write"
AS grant permitted: "orders.read"
Issued access token scope: "orders.read"
RS route requires:  "orders.write"
Result:             DENY
```

Under OAuth 2.0, scopes are **space-delimited**, **case-sensitive** tokens; there is no automatic hierarchy/wildcard unless the AS–RS contract defines one separately.

A token with `SCOPE_orders.read` does not have `SCOPE_orders.write`. A token `orders.readall` cannot be treated as `orders.read` by using `String.contains("orders.read")`.

**Introspection `active:true` is only a necessary condition**, not proof that every requested scope was granted. The AS may grant **narrower** scopes than the Client requested. The RS relies on **actually issued scopes** and verified metadata.

If you want to define custom hierarchy/role mapping, document it in policy, source of truth, and tests; do not assume `admin` or `*` grants system-wide access unless stipulated by the contract.

## 15. SecurityContext and principal in the Controller

When authentication succeeds, Spring stores **`Authentication`** in the current request's **`SecurityContext`** as managed by Spring Security. In Servlet MVC, a controller can read **`Authentication`** or **`@AuthenticationPrincipal`**:

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
class SessionController {

  @GetMapping("/whoami")
  Map<String, Object> whoami(
      Authentication authentication,
      @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    // Chỉ trả thông tin demo tối thiểu. Không dump all attributes.
    return Map.of(
        "authenticated", authentication.isAuthenticated(),
        "principalName", principal.getName());
  }
}
```

**Notes:**

- `OAuth2AuthenticatedPrincipal` represents trusted introspected metadata, **does not guarantee `getName()` is always an email or exact user ID**. Identity must follow the issuer/AS contract.
- Do not return `principal.getAttributes()` verbatim in APIs or logs, as it may contain `sub`, Client, scope, or PII.
- Controllers only execute after the corresponding authorization rules. For example, `/api/whoami` in the chain in section 9 is blocked by `anyRequest().denyAll()` because no rule was granted yet, even though the controller code exists.
- `SecurityContextHolder` carries the request context; do not store `Authentication` in static/global variables to reuse across users.

### Rule for an intentional demo endpoint

If this route is needed in a test environment, an approved rule must be added before `anyRequest().denyAll()`:

```java
.requestMatchers(HttpMethod.GET, "/api/whoami").authenticated()
```

Do not expose `/api/whoami` to the Internet in production just to debug identity metadata; consider disabling or restricting the endpoint.

## 16. Successful authentication does not guarantee resource access

Suppose introspection returns:

```json
{
  "active": true,
  "sub": "orders-user-89f",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

The user has `orders.read`, but **order 42 belongs to someone else**. `hasAuthority("SCOPE_orders.read")` will let it pass route checks, but the controller/service **must reject when ownership/tenant does not match**.

Service policy example:

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Service;

@Service
class OrderReadService {
  private final OrderRepository orders;

  OrderReadService(OrderRepository orders) {
    this.orders = orders;
  }

  OrderDto readById(String orderId, Authentication authentication) {
    OAuth2AuthenticatedPrincipal principal =
        (OAuth2AuthenticatedPrincipal) authentication.getPrincipal();

    String issuer = principal.getAttribute("iss");
    String subjectRef = principal.getAttribute("sub");
    if (issuer == null || subjectRef == null) {
      throw new AccessDeniedException("Missing trusted identity reference");
    }

    Order order = orders.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);
    if (!order.canBeReadBy(issuer, subjectRef)) {
      throw new AccessDeniedException("Object access denied");
    }
    return OrderDto.from(order);
  }
}
```

**Illustrative code** assumes `OrderRepository`, `Order`, `OrderDto`, and business exceptions already exist. Checks for **tenant, order status, delegation, and business rules** must be added depending on the application.

Using `sub` in permission comparisons must respect its namespace: **issuer + tenant/resource** per contract, never merging two identical `sub` values across two different ASs into the same person.

## 17. Issuer, audience, and expiration conditions at the Resource Server

With opaque tokens, the AS may know the full metadata, yet **the RS must still define which issuers and audiences it accepts**.

| Field | Meaning | Risk if unchecked |
| --- | --- | --- |
| `active` | AS considers token valid in caller's context | Revoked/expired tokens granted access |
| `iss` | Token issuing source | Mixed trust domains, issuer confusion |
| `aud` | Resource Server the token is intended for | Token for API A misused at API B |
| `exp` | Expiration time | Caching or processing expired tokens |
| `scope` | Granted permissions | Active token used on over-privileged routes |
| `sub`/`client_id` | Principal and OAuth Client | Identity mix-up, wrong authorization |
| `cnf` | Sender-binding metadata if required by token | DPoP/mTLS-bound token accepted as bearer |

In **RFC 7662**, fields other than `active` are optional per the standard. **However, the RS can and should require necessary fields in the AS–RS contract**. If the API requires audience/issuer/exp and metadata lacks them, do not infer "allowed".

Spring Security supports opaque introspection and scope mapping, but **checking contract-specific issuer/audience is a configuration/extension responsibility of the RS**. Do not treat `.opaqueToken(Customizer.withDefaults())` as automatically guaranteeing all API policies.

## 18. Customizing OpaqueTokenIntrospector to check issuer/audience

In Spring Security 6.x, you can use an `OpaqueTokenIntrospector` to wrap the standard introspection step, then reject metadata that does not meet policy. The example code below uses **`NimbusOpaqueTokenIntrospector`**, present in many Spring Security 6.x versions; when switching versions, check replacement classes/builders and that version's exception contract.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OpaqueIntrospectionPolicy {

  @Bean
  OpaqueTokenIntrospector opaqueTokenIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);
    String expectedIssuer = "https://auth.example.test";
    String expectedAudience = "https://orders-api.example.test";
    Clock clock = Clock.systemUTC();

    return rawToken -> {
      OAuth2AuthenticatedPrincipal principal = delegate.introspect(rawToken);

      String issuer = principal.getAttribute("iss");
      Object audience = principal.getAttribute("aud");
      Object expiresAt = principal.getAttribute("exp");

      if (!expectedIssuer.equals(issuer) ||
          !audienceMatches(audience, expectedAudience) ||
          !expiresInFuture(expiresAt, clock)) {
        throw new BadOpaqueTokenException(
            "Token does not meet resource server policy");
      }
      return principal;
    };
  }

  private static boolean audienceMatches(Object aud, String expected) {
    if (aud instanceof String value) return expected.equals(value);
    if (aud instanceof Collection<?> values) return values.contains(expected);
    return false;
  }

  private static boolean expiresInFuture(Object exp, Clock clock) {
    Instant instant;
    if (exp instanceof Instant value) {
      instant = value;
    } else if (exp instanceof Number value) {
      instant = Instant.ofEpochSecond(value.longValue());
    } else {
      return false;
    }
    return instant.isAfter(clock.instant());
  }
}
```

**Why is a decorator useful?** After the delegate verifies the token via the AS, the RS enforces a layer of **its own trust conditions**. With the established contract, missing `iss`, `aud`, or `exp` will cause authentication to fail.

**What the example does not yet do:**

- Check `client_id`, token type, grant/security epoch, `nbf`, or system-specific scope policy.
- Handle **AS outages** as a distinct operational error rather than `BadOpaqueTokenException`.
- Verify DPoP/mTLS `cnf` and the current request's proof (an introspector alone lacks full HTTP context).
- Build a WebClient with dedicated timeouts, connection pool, TLS trust, and retry policy.
- Support multiple issuers or different introspection endpoints.

**Do not split/concatenate tokens or use regex to "check aud"**; inspect metadata returned by a trusted AS and ensure only validated data types are accepted.

## 19. Risks of writing an improper custom introspector

Some anti-patterns:

```java
// SAI: tự chấp nhận mọi token, không hỏi AS.
OpaqueTokenIntrospector allowAll = rawToken ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "any-user",
        java.util.Map.of("sub", "any-user"),
        java.util.List.of(
            new SimpleGrantedAuthority("SCOPE_orders.read")));
```

The code above is only suitable as an **isolated-scope test fake** if test design requires it. It is **not a production validator**. If accidentally shipped to production, any token string could become a privileged principal.

Other mistakes:

- Wrapping an introspector and **catching all exceptions** to return stale cached principals indefinitely.
- Treating HTTP 200 `active:false` as a successful request.
- Checking only `scope`, ignoring `aud` or different issuers.
- Reading token metadata from Client-supplied request headers.
- During an AS outage, creating a temporary principal with admin rights to "keep the system running".
- Returning the full introspection JSON to controllers and frontends when unnecessary.
- Trusting `client_id` in metadata as proof that **the current HTTP request** was actually sent by that Client, whereas a bearer token can be copied.

**Do not alter the meaning of `active` or permission scope just to reduce introspection calls**. If caching is needed, design the cache explicitly with TTL, trust context, and revocation.

## 20. Spring Method Security and object-level permissions

In addition to route authorization, Spring supports **method security**:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Example:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderCommandService {

  @PreAuthorize("hasAuthority('SCOPE_orders.write')")
  public void updateOrder(String orderId, UpdateOrderCommand command) {
    // Không dừng ở scope: vẫn phải kiểm user/tenant được sửa orderId.
    // Ví dụ thật sẽ gọi orderPolicy.canWrite(...) và validate state.
  }
}
```

**Do not write a method annotation and skip service-level tenant/object checks**. An attacker with a valid `orders.write` token still must not implicitly modify someone else's order.

Note that **Spring method security relies on proxies/interception** in many configurations; self-invocation within the same class can prevent the annotation from being applied as expected. Critical business authorization checks should have **real tests at the service boundary**, not rely solely on the annotation appearing in source code.

## 21. CSRF, CORS, sessions, and security headers in APIs

OAuth access tokens do not automatically eliminate web security concerns:

| Topic | Decision |
| --- | --- |
| **CSRF** | For APIs accepting only Bearer headers and not using auto-sent browser cookies, policy differs from BFF/session cookies. Do not disable CSRF for cookie-auth apps without evaluation |
| **CORS** | Configure origin/method/header per Client and API; CORS does not replace Bearer token authentication |
| **Session** | `STATELESS` is usually sensible for token-based REST; do not keep SecurityContext across arbitrary users/tenants |
| **TLS** | Protect tokens, introspection credentials, and metadata; do not accept plain HTTP on trusted paths |
| **Security headers** | Mitigate clickjacking/content type sniffing, etc. per app; do not solve OAuth scopes |
| **Cookie** | If using BFF/session: appropriate Secure, HttpOnly, SameSite, and CSRF/session lifecycle |
| **Proxy** | Trust forwarded headers and client cert metadata only through a trusted proxy |

**CORS is not API access control replacing OAuth**. A non-browser service-to-service Client is not subject to the same CORS constraints, so the RS must still verify tokens and permissions.

## 22. Multiple SecurityFilterChains and deny-by-default requirements

An application may have:

- `/actuator/health` exposing certain approved health checks publicly.
- `/api/**` requiring an opaque Bearer token.
- `/admin/**` requiring stricter authentication/authorization.

Typical mistake: the API chain matches only `/api/**`, with no chain protecting `/admin/**`. When **no `SecurityFilterChain` matches**, some endpoints may fail to receive the protections the designer assumed were configured.

Mental model:

```text
Chain 1: /api/**       -> OAuth opaque token + scope/object policy
Chain 2: /admin/**     -> Admin-specific protection
Chain 3: mọi request  -> deny by default / protected fallback
```

Chains can be ordered with `@Order`, and `securityMatcher` restricts each chain's scope. **Order and coverage must be verified with tests**, especially when adding new routes or changing path structures.

Do not treat `permitAll()` on a single route as completely bypassing the **authentication filter**; if an invalid token is sent to a public endpoint, the pipeline may still return a credential error depending on how the filter is configured.

## 23. Authentication failure and access denied: 401 or 403?

Spring Security distinguishes two important situations:

- **Authentication failure:** Credential is missing, malformed, revoked, expired, or fails token validation conditions.
- **Access denied:** Credential is authenticated, but the principal lacks sufficient authorities or is not permitted to perform the operation.

Handling components may include **`AuthenticationEntryPoint`**, **`AccessDeniedHandler`**, and exception translation filters per configuration. For OAuth Bearer, Spring provides components like `BearerTokenAuthenticationEntryPoint` and `BearerTokenAccessDeniedHandler` to produce appropriate responses.

| Situation | Security decision | Typically appropriate HTTP status |
| --- | --- | --- |
| No Bearer token for protected route | Unauthenticated | **401** with `WWW-Authenticate` |
| Malformed, inactive, or revoked token | Authentication failed | **401** / `invalid_token` when appropriate |
| Wrong issuer/audience token | Authentication fails policy | **401** / `invalid_token` when appropriate |
| Active token but missing `orders.read` | Authentication may succeed, Authorization fails | **403** / `insufficient_scope` when appropriate |
| Sufficient scope but wrong tenant/order owner | Not authorized for the resource | **403** or **404** per contract |
| AS cannot verify due to outage | Cannot authenticate; must fail closed | **503** or dedicated operational error if configured |
| Rate limit due to too many Client requests | Quota control, token not necessarily invalid | **429** when appropriate |

Bearer challenge example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Insufficient scope example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

**Do not arbitrarily put tokens, emails, subject IDs, or introspection contents into response messages**. A `scope="orders.read"` message should only appear when disclosing the required scope is necessary/appropriate under the contract and standards used.

An implementation with **DPoP** needs to use the DPoP profile's error/challenge flow; do not infer from a Bearer challenge that a DPoP token can be re-presented under the Bearer scheme.

## 24. Distinguishing AS outages from inactive tokens in Spring

This is a production issue very easy to miss. Along the Resource Server path, **an exception from introspection** can manifest as an unauthenticated request. If the error is due to an **AS timeout**, you should not infer the user was just revoked.

Design direction:

```text
token introspection response active=false:
    classify = INVALID_CREDENTIAL
    allow = false
    report = 401 when suitable

introspection timeout / DNS / TLS / HTTP 5xx:
    classify = VERIFICATION_UNAVAILABLE
    allow = false
    report = 503 or operational failure policy

token verified active but missing permission:
    classify = INSUFFICIENT_AUTHORIZATION
    allow = false
    report = 403 when suitable
```

**Spring note:** Customizing `AuthenticationEntryPoint` or `AccessDeniedHandler` **alone** does not guarantee error differentiation if the provider/adapter layer has already converted multiple causes into the same `AuthenticationException`. To return consistent status codes, you must design **exception types, adapters, and filter error mapping** aligned with the running Spring Security version, then verify with integration tests.

If the AS has not proven the token inactive yet the Client receives 401, an SDK might **repeatedly refresh the token** and add load to the AS. Conversely, if the server "lets it through" on an AS error, it turns an availability failure into an **authorization bypass**. Handle **bounded retries, backoff, and circuit breakers** alongside fail closed.

## 25. Caching introspection: default does not mean Spring caches automatically

An opaque Resource Server may call introspection **on every request** if no cache is designed at the AS/RS layer. To reduce latency and AS load, you can build a **decorator around `OpaqueTokenIntrospector`** or use appropriate caching infrastructure.

```mermaid
flowchart TD
    R[HTTP request tới RS] --> F[Spring Bearer authentication]
    F --> C{Introspection cache hợp lệ?}
    C -- Hit --> M[Trusted cached metadata]
    C -- Miss --> A[AS token introspection]
    A --> V{active và metadata đạt policy?}
    V -- Không --> X[Reject]
    V -- Có --> W[Cache tối thiểu với TTL trần]
    W --> M
    M --> P[Spring Authentication + authorities]
    P --> Z[Scope + object authorization]
```

A safe cache must answer:

1. **Key:** bound to the specific token while **not exposing the raw bearer token** in cache/logs. An HMAC fingerprint with an internal key can be used.
2. **Trust context:** isolate issuer, RS/introspection caller identity, tenant, token type, and policy epoch when these dimensions affect the outcome.
3. **Positive TTL:** does not exceed `exp` if known and the level of **revocation staleness** the API accepts.
4. **Metadata:** cache only `active`, `scope`, `aud`, `iss`, `exp`, and required fields/bindings; **do not store unnecessary PII**.
5. **Negative cache:** if used, must have a very conservative TTL and not turn AS errors into long-cached `active:false`.
6. **Cache isolation:** multiple RSs with different metadata visibility must not share raw responses without an equivalent contract.
7. **Invalidation:** revocation/issuer suspension needs an appropriate blocking path, not relying solely on event delivery.
8. **Failure mode:** when cache expires and the AS fails, **do not extend stale cache to grant access**.

### Conservative TTL

```text
positive_cache_ttl = min(
  max_configured_ttl,
  access_token_remaining_lifetime_if_known,
  maximum_revocation_staleness,
  trust_policy_limit,
  other_security_limits
)

if positive_cache_ttl <= 0:
    do_not_cache_positive()
```

If the AS does not return `exp`, the RS should require it in the contract or choose a policy of **no caching/conservative cache TTL based on authoritative data**. Do not take expiration from a Client-sent field.

**There is no default framework guarantee to block an access token immediately after revocation if the RS has cached `active:true`**. Caching is a decision with trade-offs across performance, staleness, privacy, and security.

## 26. Revocation and propagation: from AS to Spring's decision

When token `T1` is revoked via the AS:

1. The AS updates **token/grant state** according to policy.
2. Subsequent introspection must reflect `active:false` for affected tokens once state is visible.
3. If the Spring RS experiences a cache miss/expiration, it receives the new result and **does not create an authenticated principal** for T1.
4. If the RS still holds a positive cache, requests may continue to be accepted **within the stale window** if invalidation has not arrived.
5. Business authorization must continue validating the request properly; **valid scope does not revive an inactive token**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hoặc attacker
    participant R as Spring Resource Server
    participant K as Cache introspection của RS
    participant A as Authorization Server
    A->>A: Revoke token/grant T1
    C->>R: GET /api/orders/42 Bearer T1
    R->>K: Lookup T1
    alt Cache hit còn trong TTL
        K-->>R: Snapshot active=true cũ
        Note over R: Có thể còn stale nếu chưa invalidation
    else Cache miss/expired
        R->>A: Introspect T1
        A-->>R: active=false
        R-->>C: 401 invalid_token
    end
```

With **RFC 7009**, the Client can request the AS to revoke a token per policy and token type. However, **Spring Resource Server does not necessarily receive push events from RFC 7009**. How state changes reach the RS is an architectural concern: fresh introspection, TTL, invalidation, and state consistency mechanisms.

### SLO to measure

Do not only measure **when the AS committed `revoked_at`**. Measure the time from commit or issuer trust suspension to the **last request accepted by any RS** within the scope of affected tokens.

If multiple RS regions and the AS have replication lag, measure **state visibility**, **cache invalidation**, and **clock skew**.

## 27. Retries and timeouts when calling introspection

Introspection is a network call on the authentication path, so it carries risks of **latency, timeouts, DNS failures, TLS failures, rate limits, and outages**.

An operational policy:

| Control | Principle |
| --- | --- |
| **Timeout** | Have a deadline suited to the API; never let a request hang indefinitely when the AS fails |
| **Connection pool** | Limit connections, balance load steadily to trusted introspection endpoints |
| **Retry** | Retry only transient failures with bounds and backoff; never retry `active:false` |
| **Circuit breaker** | Reduce request storms when the AS fails, without allowing unverified credentials |
| **Rate limiting** | Protect RS and AS from token guessing/introspection storms |
| **Bulkhead** | Do not let API requests exhaust all threads/connections due to introspection |
| **Metrics** | p50/p95/p99, cache ratio, timeout rate, rejected tokens, outage distinct from invalid token |
| **Fallback** | Use only unexpired cache or approved trusted mechanisms; never use expired/stale grants to allow access |

**Not every introspection request is operationally idempotent when rate counters/audits exist**, even though the query is semantically a read. Retries must be bounded because the AS may already be under heavy load; do not turn one RS failure into a system-wide flood.

### Avoiding thread starvation

In Servlet MVC, many introspection setups use a **blocking HTTP client**. When the AS is slow, waiting requests can occupy server threads. Measure concurrency and apply appropriate timeouts/bulkheads. In WebFlux, a reactive client does not eliminate queue exhaustion risks: you must still check backpressure and timeouts.

## 28. Bearer token theft: Spring verifies the token, not who holds it

For `Authorization: Bearer T1`, if an attacker copies T1 from logs, a browser, or a device, they can try calling the same API. If the AS considers T1 active and the token is not sender-bound, **Spring cannot distinguish two senders solely from the T1 string**.

Defenses to combine:

- Short-lived tokens, minimal audience and scope.
- TLS, not logging the raw `Authorization` header, Client-side secret storage.
- Introspection/revocation and reasonable cache TTL.
- Rate limiting, auditing, anomaly detection with **internal HMAC token fingerprints**.
- Sender-constrained tokens via **DPoP/mTLS** when AS, Client, and RS all support them.
- Object-level authorization and tenant isolation in controllers/services.

**Do not treat IP or User-Agent as cryptographic proof** of who holds the token. Mobile roaming, NAT, proxies, and multiple backend workers can legitimately change those signals.

Spring Security solves part of the pipeline, while the threat model and **leak/replay controls** require designing across AS, Client, proxies, and operations.

## 29. DPoP and mTLS with Spring: more than enabling opaqueToken()

**DPoP (RFC 9449)** binds an access token to a public key, requiring the Client to send **`Authorization: DPoP <token>`** and a per-request signed DPoP proof JWT. **mTLS certificate-bound tokens (RFC 8705)** bind the token to a TLS Client certificate.

With opaque tokens, the AS can publish binding metadata:

```json
{
  "active": true,
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "cnf": {
    "jkt": "<public-jwk-thumbprint>"
  }
}
```

Or, with mTLS certificate-bound:

```json
{
  "active": true,
  "cnf": {
    "x5t#S256": "<sha256-client-certificate-thumbprint>"
  }
}
```

**A standard `oauth2ResourceServer(...opaqueToken...)` configuration must not be assumed to automatically enable full DPoP/mTLS sender-binding**. Identify the Spring Security version and supporting components/profile in use, then verify:

- **DPoP:** proof JWT signature, `jkt` binding, `ath`, `htm`, `htu`, `iat`, `jti`, nonce if applicable, replay cache/atomicity.
- **mTLS:** actual TLS connection client certificate, trust chain, cert thumbprint binding, and proxy trust boundary.
- **Anti-downgrade:** a sender-bound token must not be accepted merely as bearer when proof is missing.
- **Metadata:** `cnf` must be returned by the AS and enforced by the RS if required by the route/profile.
- **Outage:** if replay cache, nonce validation, or mTLS proof source is unavailable, do not silently skip the check.

With DPoP, **`BearerTokenAuthenticationFilter` reading the Bearer scheme** does not automatically become a full DPoP validator just by adding a `DPoP` header. Use integration dedicated to the profile/version or a reviewed pipeline; **do not rewrite the DPoP header to Bearer and drop the proof**.

With mTLS through a gateway, the RS must not trust a Client-supplied `X-Client-Cert` header. If the gateway terminates TLS, determine **who enforces sender binding** and how peer cert information is passed over an authenticated/integrity-protected internal channel.

## 30. Refresh token flow does not run inside Spring Resource Server

A common misconception: when an access token expires, the Spring Resource Server should use the refresh token itself to request a new token. **Incorrect under standard OAuth architecture**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Spring Resource Server
    participant A as Authorization Server
    C->>R: API request với access A1
    R->>A: Introspection A1
    A-->>R: active=false nếu A1 hết hạn/revoked
    R-->>C: 401 invalid_token theo profile
    C->>A: Token endpoint + refresh R1 (nếu được phép)
    A-->>C: Access A2 + refresh R2 nếu rotation
    C->>R: API request mới với A2
    R->>A: Introspection A2
    A-->>R: active=true + scope/aud
    R-->>C: API result nếu đủ quyền
```

**A refresh token is a credential for the AS/token endpoint**, not sent to a business RS as an access token. If an API `/api/orders` accepts a refresh token and treats it as a bearer access token, that is a serious **token type confusion** flaw.

With **refresh token rotation**, the AS must detect reuse of an old token and have a policy to revoke active successors/the family when replay is suspected per **RFC 9700**. The Resource Server does not perform that mechanism itself from `BearerTokenAuthenticationFilter`.

The **Client** needs to coordinate single-flight refresh, avoiding three requests using one refresh token simultaneously; the AS must still enforce atomic consumption across multiple instances.

## 31. Opaque vs JWT in Spring Security Resource Server

Spring provides both **opaque token introspection** and **JWT validation** models. The two flows differ at the verification step:

| Aspect | Opaque access token | JWT access token |
| --- | --- | --- |
| Common Spring config | `oauth2ResourceServer().opaqueToken(...)` | `oauth2ResourceServer().jwt(...)` |
| Processing component | `OpaqueTokenIntrospector` | `JwtDecoder`, JWT validators |
| Source of rights | Introspection metadata | Verified JWT claims |
| Online AS dependency | Usually yes on cache miss | Can validate locally if keys/trust are available |
| Early revocation | AS can return inactive, subject to cache lag | Needs additional state/denylist/introspection mechanism |
| Identity metadata | AS can return per RS per disclosure policy | JWS claim payload is usually readable by anyone holding the token |
| Audience/issuer check | Contract/extension in introspector and RS | Claim validators must be configured |
| Sender-constrained | Dedicated DPoP/mTLS verifier with binding metadata | Dedicated DPoP/mTLS verifier with verified `cnf` |

Spring Security 6.x JWT configuration example strictly for **comparing flows**, not for opaque tokens:

```java
.oauth2ResourceServer(oauth2 ->
    oauth2.jwt(Customizer.withDefaults()))
```

Do not "guess" that an opaque token is a JWT by trying to Base64-decode it and letting it pass if it contains dots. **Token format and validator must follow the issuer/resource contract**, not be chosen arbitrarily from Client-sent data.

A signed JWT **does not mean payload confidentiality**; JWS payloads can be read. Opaque tokens can reduce direct exposure from the token string, but AS/introspection/logs/caches must still protect metadata.

## 32. Spring WebFlux: same principles, different pipeline

With WebFlux, instead of `HttpSecurity` and Servlet `SecurityFilterChain`, configuration typically uses `ServerHttpSecurity` and **`SecurityWebFilterChain`**.

Indicative example with the Spring Security reactive DSL:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain reactiveApiSecurity(ServerHttpSecurity http) {
  return http
      .csrf(ServerHttpSecurity.CsrfSpec::disable)
      .authorizeExchange(auth -> auth
          .pathMatchers(HttpMethod.GET, "/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyExchange().denyAll())
      .oauth2ResourceServer(oauth2 ->
          oauth2.opaqueToken(Customizer.withDefaults()))
      .build();
}
```

**Limitation notes:**

- Intended for **reactive Resource Server**; must use appropriate WebFlux dependencies/integrations.
- Reactive introspection uses components like **`ReactiveOpaqueTokenIntrospector`**; do not use blocking Servlet decorators on the event loop.
- The reactive pipeline's security context propagates via **Reactor Context**, not the Servlet thread-local `SecurityContextHolder`.
- Disabling CSRF is only appropriate when endpoints truly do not rely on auto-sent cookies/sessions; re-evaluate for browser-cookie flows.
- DSLs may vary across Spring Security versions; verify signatures of the exact version used.

All constraints on **`active`, issuer, audience, scope, expiration, sender-binding, and object authorization** must still be enforced; **"reactive" is not inherently more secure than "servlet"**.

## 33. Multiple issuers or multiple tenants with Spring

A SaaS system may trust multiple ASs:

```text
Issuer A -> tenant group A -> introspection endpoint A
Issuer B -> tenant group B -> introspection endpoint B
orders-api -> phải chọn issuer theo trust config đáng tin
```

Spring Security offers **`AuthenticationManagerResolver`** mechanisms and extension points for choosing an authentication manager per request, but **not every way of selecting tenant/issuer is safe**.

Common risks:

1. An **unverified token** claims `iss=https://attacker.test`, and the RS uses that URL as the introspection endpoint → SSRF/trust bypass.
2. Token A and B share `sub=user-123` → RS mixes identities because issuers are not namespaced.
3. Introspection cache keys only by token string while responses depend on RS caller/tenant → leaks metadata or grants wrong permissions.
4. An issuer is suspended due to compromise, yet the RS keeps trusting cached `active:true`.
5. A tenant leaves the organization, yet old tokens/grants are not invalidated per policy.

Principles:

- **Issuer allowlists and endpoint configurations** are managed outside untrusted inputs.
- Select issuer/tenant via **verified, controlled host/route/mapping**, not solely from text inside an opaque token.
- Verify `iss`/`aud` and **tenant namespace** after introspection.
- Partition cache by **issuer + RS + tenant/trust epoch**.
- Have the ability to **suspend/distrust an issuer** via a trusted control plane when needed.

For opaque tokens, **the token string is not guaranteed to contain a parseable issuer**; routing/trust may need another design, and you should not try to decode/read `iss` from the token string.

## 34. Logging, APM, and privacy in the Spring flow

The security flow can accidentally leak data at:

- Reverse proxies in front of Spring.
- Spring request debug logging or exception handlers.
- HTTP clients sending introspection requests.
- APM auto-capturing `Authorization` headers, `token=...` form bodies, or response metadata.
- `SecurityContext` or principal attributes dumped by controllers during debugging.
- Cache keys using raw tokens or trace IDs tied to global user IDs.

A minimal event:

```json
{
  "event_id": "evt-91b2",
  "request_id": "req-4aa9",
  "resource_server": "orders-api",
  "issuer_ref": "auth-primary",
  "route_template": "/api/orders/{id}",
  "method": "GET",
  "decision": "DENIED",
  "reason_code": "INSUFFICIENT_SCOPE",
  "token_ref": "hmac-fingerprint-internal-only"
}
```

**`token_ref`** is a keyed HMAC fingerprint for linking events; it still poses behavioral tracking risks and requires retention/IAM controls, not "absolute anonymity".

Do not log **raw bearer tokens, refresh tokens, client secrets, DPoP proofs, or full introspection JSON** into SIEM just because they appear in requests. Store the **route template** instead of URLs containing sensitive emails/IDs when appropriate.

If enabling Spring Security debug logging for investigation, require a controlled environment, log redaction, and a time limit; **do not leave verbose token logging enabled indefinitely in production**.

## 35. Testing Spring Security with MockMvc

Spring Security Test provides request post-processors to simulate an **authenticated opaque token** in Servlet tests.

Conceptual example:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

class OrderControllerSecurityTest {
  @Autowired MockMvc mvc;

  @Test
  void readScopeMayReachOrderController() throws Exception {
    // Test fixture cần gắn Controller, filter chain và OrderService mock
    // sao cho order 42 thuộc principal của test.
    mvc.perform(get("/api/orders/42")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isOk());
  }

  @Test
  void writeScopeAloneMustNotSatisfyReadRule() throws Exception {
    mvc.perform(get("/api/orders/42")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.write"))))
        .andExpect(status().isForbidden());
  }
}
```

These are **illustrative test methods**, not a standalone runnable class: you must configure `@WebMvcTest`/`@SpringBootTest`, controller, `MockMvc`, security filter chain, and proper business stubs.

**Important warning:** `opaqueToken()` in Spring Security Test **simulates Authentication**, and can **bypass real HTTP introspection and custom `OpaqueTokenIntrospector`**. This test is suitable for checking **authorization rules**, **not for proving the AS endpoint works, inactive tokens are blocked, or issuer/audience decorators are correct**.

To test the full flow, send **real HTTP Bearer headers in the test environment** and use an introspection test server/mock HTTP endpoint, not only post-processed principals.

## 36. Introspection integration tests: states and errors must be tested

Test model:

```mermaid
flowchart LR
    T[HTTP test client / MockMvc] --> R[Spring Security filter chain thật]
    R --> I[OpaqueTokenIntrospector thật]
    I --> M[Mock Authorization Server introspection]
    M --> I
    R --> P[Controller + business policy test fixture]
```

Recommended matrix:

| Test | Introspection/input | Expectation |
| --- | --- | --- |
| Valid active token | `active:true`, right issuer/audience, scope `orders.read` | Authentication succeeds, then checks object |
| Inactive token | `active:false` | Does not reach controller |
| Wrong issuer | `iss` differs from expected | Introspector decorator rejects |
| Wrong audience | `aud` does not contain `orders-api` | Do not grant access |
| Missing audience per contract | No `aud` | Fail closed |
| Expired | `exp` in the past | Do not grant access |
| Missing scope | Only `orders.write` | GET returns 403 |
| Principal from another tenant | Scope valid, object belongs to another user | 403/404 per policy |
| AS timeout | No response within deadline | Do not grant access, classify operational error |
| AS returns 5xx | HTTP failure | Do not accept token, do not cache fake `active:true` |
| HTTP 200 but malformed JSON | Fails response contract | Do not grant access |
| Metadata `active` is string `"true"` | Wrong type if contract requires boolean | Do not treat as true |
| Wrong introspection credentials | AS rejects RS caller | Do not leak metadata; configuration/credential error |
| Using refresh token to call RS | Wrong token type | Do not authenticate as access token |
| DPoP token missing proof | Binding required, request is Bearer only | Reject, do not downgrade |
| Revoked token, positive cache remains | Revoke/invalidation event occurs | Enforce within TTL/SLO |

**A mock AS does not replace an integration test against a real AS in a test environment** for TLS, Client authentication, response quirks, and mTLS/DPoP profiles. **Contract tests** should also exist when AS and RS are owned by different teams.

### Testing races and replication

If the system has multiple AS instances or RS regions, test:

- A token just issued by the AS has **read-after-issue visibility** for introspection.
- Revocation in region A is reflected in region B within the defined budget.
- RS cache does not extend positive entries on AS timeout.
- DPoP replay cache, if present, blocks the same proof across multiple RS instances per policy.

## 37. Performance and fault tolerance of Spring Resource Server

Each API request may require introspection; if the system receives `10,000 req/s` without caching, an RS cluster can generate **nearly 10,000 introspections/s** (assuming one token check per request). This is a load calculation example, **not an actual benchmark**.

Factors:

- **Network latency:** introspection p99 affects API p99.
- **Cache hit ratio:** reduces AS requests but increases risk of using stale state.
- **Cardinality:** number of distinct tokens, distinct issuers/tenants, and cache occupancy.
- **Concurrency:** Servlet threads/HTTP connections waiting on the AS.
- **AS rate limit:** RS must distinguish 429/5xx from `active:false`.
- **Revocation freshness:** longer TTL increases the window accepting revoked tokens without invalidation.
- **Privacy:** storing metadata/`sub` in caches across many nodes creates more sensitive copies.
- **Token entropy:** token lookup must resist guessing/DoS; raw tokens must not be used as metric labels.

Suggested operational metrics:

| Metric | Purpose |
| --- | --- |
| `introspection_requests_total` by outcome | Load and distinguishing invalid/outage |
| `introspection_latency_ms` p50/p95/p99 | Track AS latency |
| `introspection_cache_hit_ratio` | Evaluate efficiency and staleness tradeoff |
| `token_authentication_rejected_total` | Observe credential rejections |
| `authorization_insufficient_scope_total` | Detect Clients lacking permissions or probing |
| `resource_object_access_denied_total` | Audit data/tenant policies |
| `revocation_commit_to_enforced_ms` | Measure blocking lag across all RSs |
| `as_introspection_unavailable_total` | Track outages without conflating with inactive |
| `sender_binding_failure_total` | Track DPoP/mTLS tokens with invalid proof if applicable |

Do not add **raw tokens, emails, `sub`, or fingerprints** as high-cardinality labels. The metric names above are **internal examples**, not default Spring metric names or OAuth standards.

## 38. Case study: orders-api implementing Spring MVC with opaque tokens

A system:

- **Authorization Server:** `auth.example.test`, issuing opaque tokens.
- **Spring orders-api:** handles `GET /api/orders/{id}` and `POST /api/orders/{id}`.
- **Client:** `shop-mobile` using Authorization Code + PKCE and separate refresh tokens with the AS.
- **RS introspection:** uses separate credentials `orders-api`.
- **Scopes:** `orders.read` and `orders.write`.
- **Cache:** positive TTL max 5 seconds per illustrative policy; revoke events only optimize blocking time.
- **Business rule:** users may only operate on orders matching their tenant and ownership.

### Scenario 1 — valid token, right permissions

The AS returns `active:true`, `aud=orders-api`, `scope=orders.read`, `sub=orders-user-42`. Spring creates an `Authentication` with authority `SCOPE_orders.read`; the GET route passes filter authorization. The service checks that order 42 belongs to this user/tenant and returns the result.

### Scenario 2 — token intended for billing-api

The AS may return `active:true` because the token is still active, but `aud=billing-api`. Without an **audience validator** in the RS, the token could be misused on the wrong resource if the AS does not restrict introspection per RS. The **audience-checking decorator** rejects it; authorization never reaches the controller.

### Scenario 3 — right scope, someone else's order

The Spring route rule sees `SCOPE_orders.read`. However, the service finds order 99 belongs to another user/tenant; object-level policy returns a denial. **Successful authentication and scope authorization do not replace ownership**.

### Scenario 4 — user changes password or refresh family is revoked

The AS has a policy to revoke related access tokens. Fresh introspection returns `active:false`. Spring rejects the request. If the RS positive cache still has up to 5 seconds left, enforcement may lag; the organization must **measure and accept or shorten this window** based on sensitivity.

### Scenario 5 — AS outage

The RS has no valid cache and introspection times out. No fake Authentication is created. Spring returns an error per **configured error mapping**; it may be `503` for an operational error. The Client should not retry refresh indefinitely assuming the token was definitely revoked.

### Scenario 6 — attacker has a copy of the Bearer token

If the token is plain Bearer and still active, anyone holding a copy can try calling the API. Scope/audience/authorization limit impact, yet **the token string cannot identify who holds it**. DPoP/mTLS, log redaction, short TTL, and monitoring may be required.

## 39. Design checklist and common mistakes

| Question / pitfall to check | Right decision |
| --- | --- |
| Chosen the right stack: Spring MVC or WebFlux? | Do not confuse `HttpSecurity` with `ServerHttpSecurity` |
| Is the Resource Server starter enabled? | Use the right dependency and compatible versions |
| Which `SecurityFilterChain` matches the route? | Test matchers/order and deny-by-default |
| Is the Bearer token parsed in controllers? | Use Spring's authentication pipeline |
| Are RS introspection credentials secure? | Secret manager, TLS, rotation, no logging |
| Is the introspection URI taken from the Client? | No; use trusted AS config/allowlist |
| How is HTTP 200 `active:false` handled? | Do not create an authenticated principal |
| How are introspection timeouts handled? | Fail closed, separate from invalid tokens where appropriate |
| What are scopes mapped to? | `SCOPE_*` with exact semantics; do not invent permissions |
| Does Spring check `iss`/`aud` per API policy? | Custom validator/contract when needed |
| Missing `exp` per contract? | Reject or apply approved conservative policy |
| Is Spring route authorization enough? | Also check object/tenant permissions |
| Request uses refresh token as access token? | Reject token type confusion |
| Are DPoP/mTLS enforced end-to-end? | Do not assume solely from `opaqueToken()` |
| Is CSRF wrongly disabled on cookie browser apps? | Evaluate realistically based on Client type |
| Is CORS treated as authorization? | No; tokens and permissions must still be checked |
| Is cache keyed by trust context? | Token HMAC + issuer/RS/tenant/policy epoch when needed |
| Does positive cache have a TTL cap? | Bounded by exp, revoke budget, and policy |
| Does AS outage make RS use expired cache? | Never by default |
| Does revocation block at all RSs within SLO? | Test realistically across regions |
| Do tokens or introspection metadata enter logs? | Redaction, field allowlist, retention |
| Does MockMvc `opaqueToken()` test real HTTP introspection? | No; separate integration tests are needed |
| Public endpoint receives malformed Bearer? | Test filter behavior before authorization |
| Syncing SecurityContext across async threads manually? | Use proper context propagation, not global storage |
| Recovering from AS outage by "bypassing" auth? | No; fail closed and maintain a runbook |

**The highest-risk mistakes** usually do not come from missing `spring-boot-starter-oauth2-resource-server`, but from **false assumptions about what checks the framework actually performs**: an active token with the wrong audience, missing object-level authorization, over-trusting Client metadata, omitting sender proof, or extending stale cache during an AS outage.

## 40. Self-check questions

1. Through which class is Spring Security wired into the Servlet container in a Servlet app?
2. How do `DelegatingFilterProxy`, `FilterChainProxy`, and `SecurityFilterChain` differ in role?
3. Why can a request enter the wrong security chain when `@Order`/`securityMatcher` are incorrect?
4. What kind of Authentication request does `BearerTokenAuthenticationFilter` create?
5. How do `AuthenticationManager` and `OpaqueTokenAuthenticationProvider` collaborate?
6. What does `OpaqueTokenIntrospector` do with an opaque access token?
7. Why does `active:true` not mean a Controller is allowed to read every order?
8. How do `SecurityContext` and `Authentication` let controllers/method security know the principal?
9. What authority does Spring typically map `scope="orders.read"` to?
10. How does `hasAuthority("SCOPE_orders.read")` differ from `hasRole("orders.read")`?
11. When a token is active but missing `orders.read`, which HTTP code is typically appropriate?
12. When a token is inactive/expired, how does the error differ from missing scope?
13. Why should an AS introspection timeout not be conflated with `active:false`?
14. In RFC 7662, which field is required and which fields may be additionally required by contract?
15. Why must issuer and audience be checked separately for a Spring RS receiving opaque tokens?
16. In an introspector decorator, when metadata lacks `aud`, how should it be handled per contract?
17. Why must you not read `sub` or `aud` directly from an opaque token string?
18. When is method security needed alongside route matchers?
19. Why might `@PreAuthorize` not be applied as expected with self-invocation?
20. For `/api/orders/{id}`, at which layer should object ownership be checked?
21. Why must CSRF not be arbitrarily disabled in a BFF/session cookie application?
22. Does `STATELESS` automatically turn off all CORS or cookie risks?
23. What must an introspection cache key and TTL protect?
24. Why can an unexpired `active:true` cache cause revocation lag?
25. When the AS times out, should cached metadata whose TTL has expired be accepted to maintain uptime?
26. Are DPoP/mTLS-bound tokens fully verified by Spring merely by configuring `opaqueToken()`?
27. If an RS receives a refresh token in `Authorization: Bearer`, should it use it instead of an access token?
28. At which validation step do opaque token introspection and JWT decoders differ?
29. How does Servlet `SecurityFilterChain` differ from Reactive `SecurityWebFilterChain`?
30. Why is an issuer allowlist necessary in a multi-tenant/multi-issuer system?
31. What do tests using the `opaqueToken()` post-processor cover, and what do they skip?
32. Which scenarios must be simulated on a mock introspection endpoint to prove fail-closed behavior?
33. How do you measure the time from AS revocation until all Spring RSs stop accepting the token?
34. Which data must not be logged when debugging Spring Security and introspection?
35. How do you design to reduce AS load without turning the cache into an unbounded grant source?

**Remember:** **The Spring Security authentication flow for opaque OAuth 2.0 access tokens** starts from Servlet **`DelegatingFilterProxy` → `FilterChainProxy` → `SecurityFilterChain`**, passing through **`BearerTokenAuthenticationFilter` → `AuthenticationManager`/`OpaqueTokenAuthenticationProvider` → `OpaqueTokenIntrospector`** to query the **AS via RFC 7662 introspection**. When the token is verified, Spring creates **`BearerTokenAuthentication`** inside **`SecurityContext`**, maps scopes to authorities such as **`SCOPE_orders.read`**, and enforces **route/method authorization**. For a secure API, **do not stop at `active:true`**: the RS must check **issuer, audience, scope, expiry, sender-binding when applicable, and per-resource permissions**; distinguish **401/403 from AS outage errors**, fail closed, bound **cache TTL/revocation lag**, reject refresh tokens at the RS, and never log credentials. **The framework provides the pipeline; the AS–RS contract, business authorization, and operations ultimately determine security.**
