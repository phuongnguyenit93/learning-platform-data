# Scope-Based Request Matchers

## 1. Lesson Objectives

An API uses **Spring Security OAuth2 Resource Server** to accept access tokens issued by an authorization server. When an access token carries scopes `orders:read`, `orders:write`, and `orders:delete`, the resource server needs to know which HTTP requests are allowed for each scope. Combining `authorizeHttpRequests` with `requestMatchers` and `hasAuthority` is one way to declare such a policy.

After this lesson, you will be able to:

- Explain the flow from **access token** to **GrantedAuthority**, distinguishing scope, authority, and role.
- Write request matchers by **HTTP method + path** for read, create, update, and delete APIs.
- Understand matcher ordering, default-deny principles, how to require one or multiple scopes, and the difference between `401` and `403`.
- Ensure issuer, audience, expiration, and token signature/status are verified **before** trusting authorities.
- Combine HTTP endpoint protection with per-resource, owner, and tenant authorization.
- Test policies, identify common misconfigurations, and recognize the limits of scopes when access tokens are stolen or replayed.

This article sits in the **Spring Security authorities** group of the curriculum on trust models and secure token lifecycles. The focus is authorization decisions at the **resource server**; the authorization server is responsible for issuing tokens and approved scopes.

## 2. How Do Scopes Enter Spring Security?

Suppose a client `orders-web` uses OAuth 2.0 to obtain an access token with permission to read orders. It calls:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
```

The resource server processes it in sequence:

```mermaid
flowchart TD
    C["Client sends request with Bearer access token"] --> F["Spring Security filter chain"]
    F --> V{"Token valid and intended for this API?"}
    V -->|No| E401["Authentication rejected: typically 401"]
    V -->|Yes| A["Build Authentication and map scopes to authorities"]
    A --> M["Find request matcher by method + path"]
    M --> P{"Has authority required by matcher?"}
    P -->|No| E403["Authorization rejected: typically 403"]
    P -->|Yes| O{"Authorized for specific resource/tenant?"}
    O -->|No| NO["Reject per business policy"]
    O -->|Yes| YES["Controller/service handles request"]
```

The process involves three distinct decisions:

1. **Token authentication:** Is its signature/status valid, unexpired, from a trusted issuer, and targeted to this API's audience?
2. **Request authorization:** Which authority does the called endpoint require, such as `SCOPE_orders:read`?
3. **Object authorization:** Is the user or service in the token permitted to view **order 123**?

Never decode a JWT manually and trust the `scope` field: a JWT payload can be read or forged before signature verification. For opaque tokens, validate via introspection or a trusted verifier per the authorization server contract.

### 2.1. Scope Is the Scope of Access Granted by the Authorization Server

**Illustrative** JWT access token payload:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "client_id": "orders-web",
  "scope": "orders:read orders:write",
  "iat": 1893452400,
  "exp": 1893453000
}
```

This is not a complete signed token and the timestamps are illustrative only. The authorization server determines actual scopes based on client, grant, user permissions, and policy. Clients cannot elevate their own scopes via request parameters or forged headers.

Some authorization servers use an array-format `scp` claim:

```json
{
  "scp": ["orders:read", "orders:write"]
}
```

Establish an AS–RS contract regarding which claim holds scopes, what each scope means, and the data format. Do not assume tokens from all issuers share identical semantics.

### 2.2. Scopes Are Converted to GrantedAuthority

In Spring Security Resource Server for JWTs, `JwtGrantedAuthoritiesConverter` recognizes common scope claims such as `scope` and `scp` by default, prepending `SCOPE_` to each value.

| Granted Scope | Default Authority |
| --- | --- |
| `orders:read` | `SCOPE_orders:read` |
| `orders:write` | `SCOPE_orders:write` |
| `orders:delete` | `SCOPE_orders:delete` |
| `reports:export` | `SCOPE_reports:export` |

Thus, the standard condition is:

```java
.hasAuthority("SCOPE_orders:read")
```

| Spring Security Condition | Meaning |
| --- | --- |
| `hasAuthority("SCOPE_orders:read")` | Authorities collection contains the exact string `SCOPE_orders:read`. |
| `hasAnyAuthority("SCOPE_orders:read", "SCOPE_orders:admin")` | Has at least one listed authority (**OR**). |
| `hasRole("ADMIN")` | Under default conventions, requires the `ROLE_ADMIN` authority. |
| `authenticated()` | Request has a valid `Authentication`, without yet requiring a specific scope. |
| `permitAll()` | Allows matching requests through; use only for intentionally public endpoints. |
| `denyAll()` | Denies matching requests. |

**Scope is not role.** `hasRole("orders:read")` defaults to looking for `ROLE_orders:read`, which does not match `SCOPE_orders:read`. `hasAuthority("orders:read")` also fails to match when the converter prepends `SCOPE_`.

If the project customizes the prefix or claim via a converter, request matchers must use the exact resulting authority names. Spring Security does not automatically infer that `orders:write` implies `orders:read` or that `orders:admin` implies all scopes.

### 2.3. Authentication Differs Between JWT and Opaque Tokens

With JWTs, the framework typically creates `JwtAuthenticationToken` after verifying signatures and claims. With opaque access tokens, the framework can create `BearerTokenAuthentication` from valid introspection results. Both `Authentication` types hold a collection of `GrantedAuthority` instances for `hasAuthority` to check.

Both token formats can share the **same** `SCOPE_orders:read` rule if scope-to-authority conversion is consistent. Still, the AS and resource server must agree on metadata, audience, and accepted token types; `active: true` from introspection does not automatically prove the client may access the API or a specific record.

## 3. Request Matchers Decide by Method and Path

In the `authorizeHttpRequests` DSL, `requestMatchers` selects groups of requests by HTTP method, path, or explicit matcher. When a rule matches, Spring Security applies `hasAuthority`, `hasAnyAuthority`, `authenticated`, `permitAll`, or whatever condition is declared.

Example policy:

| Request | Required Scope |
| --- | --- |
| `GET /api/orders` | `orders:read` |
| `GET /api/orders/{id}` | `orders:read` |
| `POST /api/orders` | `orders:write` |
| `PUT /api/orders/{id}` | `orders:write` |
| `PATCH /api/orders/{id}` | `orders:write` |
| `DELETE /api/orders/{id}` | `orders:delete` |
| `GET /actuator/health` | Public if intentionally exposed |
| Other undeclared requests | Deny by default |

### 3.1. Matcher Ordering: First Match Wins

`authorizeHttpRequests` applies the first rule that matches the request. Consequently, this configuration is dangerous:

```java
.requestMatchers("/api/**").authenticated()
.requestMatchers(HttpMethod.DELETE, "/api/orders/**")
    .hasAuthority("SCOPE_orders:delete")
```

The `/api/**` rule matches first, so the subsequent DELETE rule is never evaluated. An authenticated token lacking `orders:delete` can pass request authorization.

Fix by placing specific rules first and choosing a safe fallback:

```java
.requestMatchers(HttpMethod.DELETE, "/api/orders/**")
    .hasAuthority("SCOPE_orders:delete")
.anyRequest().denyAll()
```

When an API requires specific scopes, `denyAll` is a helpful fallback: new endpoints will not accidentally open up just because a caller holds any valid token.

### 3.2. Including the HTTP Method in Matchers

A path-only rule:

```java
.requestMatchers("/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
```

matches `GET`, `PUT`, and `DELETE` on those paths. It does not distinguish reading from modifying or deleting.

Method-aware rules:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
.requestMatchers(HttpMethod.DELETE, "/api/orders/**")
    .hasAuthority("SCOPE_orders:delete")
```

enforce distinct checks for the two action classes. Document a complete table for `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, and `OPTIONS` per actual requirements. Never assume every matcher applies GET rules to HEAD automatically, or allow `OPTIONS /**` indiscriminately to fix CORS; preflight requests must be handled via CORS configuration aligned with origin policy.

### 3.3. Mind Path Semantics

`/api/orders`, `/api/orders/`, and `/api/orders/123` may match differently depending on Spring MVC/Security settings and version. Test trailing slashes, encoded segments, context paths, servlet paths, and non-API URLs sharing a similar prefix.

Avoid hand-rolled checks like:

```java
request.getRequestURI().startsWith("/api/orders")
```

It can mistakenly match `/api/orders-export`. Prefer matchers aligned with the application's routing mechanism; if the system has multiple `SecurityFilterChain` beans, also inspect chain ordering and `securityMatcher` definitions. A request entering a different chain may bypass the rules you think are protecting it.

## 4. Configuring Resource Server for JWT and Enforcing Scopes

Assume the `orders-api` accepts JWT access tokens from `https://auth.example.test`. Tokens must carry audience `orders-api` and undergo expiration/signature checks.

In Spring Boot 3 / Spring Security 6, the project needs `spring-boot-starter-oauth2-resource-server`. Example `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
          audiences: orders-api
```

The `audiences` property is supported in matching Spring Boot versions to validate `aud`. If your version does not support it, configure `JwtDecoder` with a custom `OAuth2TokenValidator<Jwt>` to **mandate** audience validation. Configuring the issuer **does not replace** audience validation.

### 4.1. SecurityFilterChain Example for the Orders API

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class OrdersApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/actuator/health")
                    .permitAll()

                .requestMatchers(HttpMethod.GET,
                    "/api/orders", "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")

                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders:write")
                .requestMatchers(HttpMethod.PUT, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .requestMatchers(HttpMethod.PATCH, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")

                .requestMatchers(HttpMethod.DELETE, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:delete")

                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

This configuration has the following properties:

1. **GET** passes the scope check only if Authentication has `SCOPE_orders:read`.
2. **POST/PUT/PATCH** require `SCOPE_orders:write`, while **DELETE** requires `SCOPE_orders:delete`.
3. Health-check GET is declared public; other HTTP requests are not implicitly allowed.
4. Matchers are evaluated **in order**, from specific rules to the fallback.
5. `oauth2ResourceServer(...jwt(...))` verifies the Bearer JWT before building Authentication and authorities.
6. `@EnableMethodSecurity` enables protecting services with `@PreAuthorize` to add business-level checks.

`STATELESS` is the choice for APIs that do not maintain an authenticated HTTP session. In the example, `csrf(...disable)` makes sense only because the API is assumed to **authenticate solely via Bearer tokens in the Authorization header**, without auto-attached cookies authenticating state-changing operations. If the same application uses session/cookie authentication, retain or configure appropriate CSRF protection; do not copy the CSRF-disabling call into every application.

### 4.2. Which Requests Pass?

Suppose a validly verified JWT carries:

```json
{
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read"
}
```

After default conversion, Authentication contains `SCOPE_orders:read`.

| HTTP Request | Request Check Outcome | Explanation |
| --- | --- | --- |
| `GET /api/orders` | Passes scope check | Has `SCOPE_orders:read`. |
| `GET /api/orders/123` | Passes scope check | Must still check order owner. |
| `POST /api/orders` | Authorization denied, typically `403` | Missing `SCOPE_orders:write`. |
| `PATCH /api/orders/123` | Authorization denied, typically `403` | Missing `SCOPE_orders:write`. |
| `DELETE /api/orders/123` | Authorization denied, typically `403` | Missing `SCOPE_orders:delete`. |
| `GET /api/admin/audit` | Denied by `denyAll` | Not declared. |
| `GET /actuator/health` | Allowed by `permitAll` | Intentionally public. |

This table covers only the **HTTP authorization layer**. The controller/service can still return `404` if the record does not exist, `409` on business conflicts, or deny per object policy.

### 4.3. If Audience Must Be Validated Manually

An explicit JWT decoder can be used in applications needing direct validator control. The following example omits imports and uses hypothetical URLs:

```java
@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://auth.example.test";

    NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri("https://auth.example.test/oauth2/jwks")
        .build();

    OAuth2TokenValidator<Jwt> defaultChecks =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audienceCheck = jwt ->
        jwt.getAudience().contains("orders-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Invalid audience", null));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(defaultChecks, audienceCheck));

    return decoder;
}
```

The JWKS keys must come from the configured **trusted issuer**, never from a URL extracted from an unverified token. For specific access-token JWT profiles, you may also need to validate token type, `typ`, and profile requirements. Never accept a JWT validly signed by the right issuer if it was intended for another resource server.

## 5. Requiring One or Multiple Scopes

### 5.1. OR: One of Several Authorities

For example, a reports endpoint allowing either `reports:read` or `reports:admin`:

```java
.requestMatchers(HttpMethod.GET, "/api/reports/**")
    .hasAnyAuthority("SCOPE_reports:read", "SCOPE_reports:admin")
```

`hasAnyAuthority` requires **at least one** authority in the list. It does not require both simultaneously. The name `admin` here is just a scope issued by the AS and recognized by the API; Spring does not automatically grant privileges because of the word "admin" in the name.

### 5.2. AND: Requiring Both Scopes

Suppose a sensitive data-export service requires `reports:read` **and** `personal-data:export`. With `@EnableMethodSecurity`, you can write:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_reports:read') and " +
    "hasAuthority('SCOPE_personal-data:export')")
public byte[] exportPersonalReport(UUID reportId) {
    // Load data, check permissions on reportId, and generate the report.
    // ...
}
```

Remember `and` in SpEL means **AND**, whereas `hasAnyAuthority` means **OR**. To enforce combined conditions directly at the request layer, compose `AuthorizationManager` instances using the API supported by your Spring Security version and test the behavior.

### 5.3. Write Scope Does Not Automatically Imply Read Permission

Spring Security does not assume `orders:write` implies `orders:read`. If policy wants writers to be able to read, decide explicitly:

- Have the AS also grant `orders:read` to eligible clients/users.
- Or have the GET rule allow `hasAnyAuthority("SCOPE_orders:read", "SCOPE_orders:write")`.

Do not create inconsistent implicit rules across request matchers, controllers, and services.

## 6. Scope Alone Is Not Enough to Protect Individual Orders

Consider a verified JWT token:

```json
{
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read"
}
```

This token can pass the `GET /api/orders/**` matcher. Yet `GET /api/orders/999` must be denied if order `999` belongs to `user-99` and `user-42` lacks proper delegated authorization.

This marks the boundary between:

- **Scope/authority:** permission to invoke the "read orders" category of operations.
- **Object-level authorization:** permission to read **this specific order**.
- **Tenant isolation:** whether the data belongs to the permitted organization/tenant.

One way to use method security:

```java
@Service
public class OrderQueryService {
    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@orderAccess.canRead(authentication, #orderId)")
    public OrderDto getOrder(UUID orderId) {
        Order order = repository.findById(orderId)
            .orElseThrow(OrderNotFoundException::new);
        return OrderDto.from(order);
    }
}
```

The `orderAccess` bean can check permissions against the database:

```java
@Component("orderAccess")
public class OrderAccess {
    private final OrderRepository repository;

    public OrderAccess(OrderRepository repository) {
        this.repository = repository;
    }

    public boolean canRead(Authentication authentication, UUID orderId) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }

        String subject = authentication.getName();

        return repository.findById(orderId)
            .map(order -> subject.equals(order.getOwnerSubject()))
            .orElse(false);
    }
}
```

This example assumes `authentication.getName()` maps from the verified `sub`. With custom JWT converters, opaque tokens, or machine-to-machine tokens, verify whether the principal represents a user or a service and whether issuer/tenant should be combined for unique identification. Never trust client-sent `userId`/`tenantId` values to decide who is authorized.

**Note:** `@PreAuthorize` takes effect only when method security is enabled and the invocation passes through a Spring proxy. Direct calls between methods inside the same bean (*self-invocation*) can bypass interception. Test real controller → service paths rather than only invoking the method directly.

## 7. HTTP 401 and 403 When Checking Scopes

| Scenario | Typical HTTP | Reason |
| --- | --- | --- |
| No Bearer token on a protected endpoint | `401 Unauthorized` | Unauthenticated. |
| Expired JWT, bad signature, wrong issuer, wrong audience | `401 Unauthorized` | Does not establish a trusted Authentication. |
| Opaque token with `active: false` | `401 Unauthorized` | AS did not confirm the token is active. |
| Valid token lacking the scope needed for method/path | `403 Forbidden` | Authenticated but insufficient privileges. |
| Token has enough scope yet does not own the object | `403` or `404` per policy | Passed request matcher but lacks rights on the resource. |
| Introspection timeout or AS unavailable | Appropriate auth/service error per deployment; grant no access | Insufficient evidence to trust the token. |

Missing-token example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

Valid token missing `orders:delete` example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:delete"
```

Actual headers depend on `AuthenticationEntryPoint`, `AccessDeniedHandler`, and framework configuration. Never return full tokens, key details, stack traces, sensitive claims, or introspection secrets in responses; safe logs should contain only correlation IDs, error categories, and sanitized necessary fields.

## 8. Opaque Tokens and Request Matchers

If the authorization server issues **opaque access tokens**, the API can use introspection. Example `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${RS_INTROSPECTION_SECRET}
```

In `SecurityFilterChain`, replace JWT verification configuration with:

```java
.oauth2ResourceServer(oauth2 ->
    oauth2.opaqueToken(Customizer.withDefaults())
)
```

Example introspection metadata returned by the AS:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "client_id": "orders-web",
  "scope": "orders:read",
  "exp": 1893453000
}
```

Spring Security can convert scopes to `SCOPE_orders:read` and enforce the **same** matchers. However, `active: true` is not enough to conclude the API is authorized: the RS must verify issuer/audience, token type, scopes, subject, and other contractual conditions. If mandatory metadata is missing, never accept the token by default.

Revocation and token storage affect how long a leaked token remains usable. When the AS revokes an opaque token, fresh introspection can return `active: false`; caching introspection results can extend the detection window. When the AS revokes a signed JWT, an RS that checks only signatures and `exp` may keep accepting the token until expiry. If fast access revocation is required, use short TTLs, introspection/denylists, or an appropriate revocation-state sync mechanism. Scope matchers only restrict operations on a Bearer token; **they do not prevent replay on their own**.

## 9. When a Custom Authority Converter Is Needed

If the authorization server uses a `permissions` claim instead of `scope`:

```json
{
  "permissions": ["orders:read", "orders:write"]
}
```

You can create a converter for JWTs:

```java
@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter granted =
        new JwtGrantedAuthoritiesConverter();

    granted.setAuthoritiesClaimName("permissions");
    granted.setAuthorityPrefix("SCOPE_");

    JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
    converter.setJwtGrantedAuthoritiesConverter(granted);
    return converter;
}
```

And wire it into JWT authentication:

```java
.oauth2ResourceServer(oauth2 ->
    oauth2.jwt(jwt ->
        jwt.jwtAuthenticationConverter(jwtAuthenticationConverter()))
)
```

Then `permissions = ["orders:read"]` becomes `SCOPE_orders:read`. However, a `permissions` claim **is not inherently an OAuth scope**. Apply this mapping only when AS/RS have defined identical semantics; if it represents distinct internal permissions, consider another prefix like `PERM_` and update matchers accordingly. Avoid blindly merging `scope`, `permissions`, and `roles` across multiple issuers, which can escalate privileges unexpectedly.

Converters for JWTs and opaque tokens have different configuration points. When a system accepts both formats, test empirically to ensure authorities remain consistent and never pull scopes from untrusted data.

## 10. Testing Scope-Based Request Matchers

A test suite should test **HTTP policy**, **token validation**, and **object authorization** separately.

| Test | Expected Outcome |
| --- | --- |
| `GET /api/orders` with right-audience token and scope `orders:read` | Passes scope check. |
| `POST /api/orders` with only `orders:read` | `403` due to missing `orders:write`. |
| `DELETE /api/orders/123` with only `orders:write` | `403` due to missing `orders:delete`. |
| `DELETE /api/orders/123` with `orders:delete` | Passes scope; still enforces order permissions. |
| `GET /api/orders/123` with only `orders:write` | Denied unless an inclusion relationship is explicitly configured. |
| `GET /api/admin/audit` with any valid token | Denied by fallback `denyAll`. |
| `GET /actuator/health` without a token | `permitAll` when the public route is properly configured. |
| Missing Bearer token on protected API | Typically `401`. |
| JWT with bad signature or expired | Typically `401` before reaching matchers. |
| JWT with right scope yet `aud = profile-api` | Rejected for wrong audience. |
| Opaque token with `active: false` | Authentication rejected. |
| Token with right scope yet `sub` lacks rights to the order | Denied at object policy. |
| URL `/api/orders-export` or trailing slash/encoded path | Does not mistakenly match permissions of another endpoint. |
| CORS preflight from frontend | Handled cleanly without unintentionally opening API access. |

### 10.1. Testing the Request Authorization Layer with MockMvc

With `spring-security-test`, `jwt()` builds a test Authentication with specified authorities, verifying matcher rules without calling an issuer. The example below requires a controller and matching test configuration:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

class OrdersScopeSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void readScopeCannotCreateOrder() throws Exception {
        mvc.perform(post("/api/orders")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isForbidden());
    }
}
```

This illustrative snippet needs to reside in a test class configured with `@SpringBootTest` + `@AutoConfigureMockMvc` or an equivalent test slice, along with the controller and dependencies. **`jwt()` mocks bypass signature, issuer, audience, and expiration checks**, so add true integration tests using test-signed JWTs or mock JWKS/introspection endpoints.

### 10.2. Testing Matcher Order with Negative Tests

Send `DELETE /api/orders/123` with an Authentication carrying `SCOPE_orders:read` but not `SCOPE_orders:delete`. The result **must be rejected** by request authorization. If it passes, inspect whether a broad rule like `/api/**.authenticated()` precedes the DELETE matcher or whether a matcher omits the HTTP method.

Whenever adding endpoints or changing routing, re-verify both the `denyAll` fallback and `HEAD`/`OPTIONS` cases if supported by the application. Request matchers are part of the API security contract and must evolve in lockstep with controller mappings.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `hasAuthority("orders:read")` with default converter | Does not match `SCOPE_orders:read`, causing unexpected denials. | Use the exact authority name and test the converter. |
| Using `hasRole("orders:read")` | Prepends `ROLE_`, inappropriate for scopes. | Use `hasAuthority("SCOPE_orders:read")`. |
| Path-only matcher covering both GET and DELETE | Read-only token can pass write-operation scope checks. | Distinguish HTTP methods explicitly. |
| Broad `/api/**` rule placed before specific rules | Specific rules are never evaluated. | Order specific rules first. |
| Using `authenticated()` as an unconditional fallback | New APIs might require only any valid token. | Consider `denyAll` for APIs requiring scopes. |
| Decoding JWT and trusting scope without verification | Attackers can tamper with claims to gain privileges. | Mandate signature, issuer, audience, and time verification. |
| Not checking `aud` | Tokens issued for other APIs are misused. | Reject tokens not intended for this resource server. |
| Having `orders:read` scope allows viewing all orders | Exposes other users' or tenants' data. | Check permissions at service/domain level per record. |
| Assuming `write` implies `read` | Inconsistent authorization rules. | Declare OR/AND explicitly or issue sufficient scopes clearly. |
| Adding `@PreAuthorize` without enabling method security | Service permission checks are bypassed. | Add `@EnableMethodSecurity` and test through proxy. |
| Disabling CSRF in an app using cookie auth | CSRF risk on state-changing operations. | Apply CSRF matching the actual authentication model. |
| Token revoked yet RS checks JWT locally | Unexpired tokens remain usable. | Short TTLs and additional state checks when needed. |
| Logging access tokens while debugging 403 errors | Tokens can be stolen and replayed. | Redact tokens; log minimal data. |

## 12. Scenario Exercise

An invoices API has:

- `GET /api/invoices/{id}` requires `invoices:read`.
- `POST /api/invoices` requires `invoices:write`.
- `DELETE /api/invoices/{id}` requires `invoices:delete`.

The authorization server issues an access token with `aud = invoices-api`, `sub = user-7`, and `scope = "invoices:read invoices:write"`. Invoice `invoice-12` belongs to `user-9`.

**Question 1: Matcher protecting invoice reads?**

```java
.requestMatchers(HttpMethod.GET, "/api/invoices/**")
    .hasAuthority("SCOPE_invoices:read")
```

If the API also exposes `GET /api/invoices`, include that route in the corresponding matcher.

**Question 2: Can it DELETE invoice-12?** No. The token does not contain `SCOPE_invoices:delete`.

**Question 3: Can it GET invoice-12?** The token has enough read scope to pass the request matcher, yet subject `user-7` does not own `invoice-12`. The service must deny it unless another authorization policy applies.

**Question 4: What if the token has audience `orders-api`?** `invoices-api` must reject the token before performing request authorization, even though the scope says `invoices:read`.

**Question 5: Do scope matchers stop stolen and replayed tokens?** Not on their own. They only restrict what someone holding the Bearer token can invoke. To reduce risk, enforce HTTPS, protect token storage, use appropriate TTLs, support revocation, and use sender-constraining mechanisms (DPoP/mTLS) when supported by the system.

**Key takeaway:** `requestMatchers(HttpMethod, path).hasAuthority("SCOPE_...")` turns **verified** scopes into concrete HTTP rules. Check exact methods/paths, order rules carefully, block undeclared routes, and always authorize per resource beyond scopes.
