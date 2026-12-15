# JwtAuthenticationToken

## 1. What Is JwtAuthenticationToken?

In **Spring Security**, `JwtAuthenticationToken` is an implementation of the `Authentication` interface representing **the authentication context created from a JWT verified by the Resource Server**. It carries the JWT, the identity (*principal*), and the set of permissions (*authorities*) so Spring Security can decide whether a request is allowed to invoke an endpoint.

Fully qualified class name:

```java
org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken
```

This lesson belongs to the **Spring Security authorities** chapter in the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The context is the OAuth 2.0/OIDC model: the **Authorization Server (AS)** issues access tokens; the **OAuth client** sends tokens to the **Resource Server (RS)**; the RS validates signatures, claims, audience, scope, and permissions; other components handle token refresh, storage, and revocation.

In a Java API using **JWT access tokens**, `JwtAuthenticationToken` is the bridge between **verified identity/permissions from the token** and Spring Security's **authorization** mechanisms such as `hasAuthority`, `hasRole`, `@PreAuthorize`, and `SecurityContext`.

**Distinguish immediately:**

- **`Jwt`** is the object holding the token value, headers, and JWT claims produced by the decoder.
- **`JwtAuthenticationToken`** is the `Authentication` object containing the `Jwt` **along with authorities and principal details** for Spring Security to use.
- **`JwtDecoder`** validates signatures and configured JWT constraints; it **does not automatically authorize every endpoint**.
- **`JwtAuthenticationConverter`** converts a verified JWT into a `JwtAuthenticationToken` and determines how authorities are extracted.
- **`GrantedAuthority`** is a string-based permission, such as `SCOPE_orders:read`; it is not a separate cryptographic proof.

> **Security mindset:** `JwtAuthenticationToken` is trustworthy only when created **after** JWT verification using a trusted issuer, keys, and validators. Decoding a payload yourself, constructing a `JwtAuthenticationToken`, and marking it authenticated is a severe bug if the data comes from an unauthenticated request.

## 2. From Authorization: Bearer to JwtAuthenticationToken

A client typically sends an access token to the Resource Server using an HTTP header:

```http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
```

`<ACCESS_TOKEN>` is only a placeholder. This header presents a **bearer access token**; it is not for sending refresh tokens or OIDC ID tokens to an API.

In a Spring Security Servlet Resource Server, the typical flow:

```mermaid
flowchart TD
    A[Client sends Bearer access token] --> B[BearerTokenAuthenticationFilter]
    B --> C[Unauthenticated BearerTokenAuthenticationToken]
    C --> D[AuthenticationManager / JwtAuthenticationProvider]
    D --> E[JwtDecoder verifies signature and claims]
    E --> F{JWT valid?}
    F -->|No| G[401 / Bearer invalid_token]
    F -->|Yes| H[JwtAuthenticationConverter]
    H --> I[Authenticated JwtAuthenticationToken]
    I --> J[SecurityContext for request]
    J --> K{Endpoint and data allowed?}
    K -->|No| L[403 Forbidden]
    K -->|Yes| M[Controller and service]
```

Explanation:

1. `BearerTokenAuthenticationFilter` extracts the bearer credential via the configured resolver. **Reading the header does not mean the token is valid.**
2. The framework creates a `BearerTokenAuthenticationToken` as an **untrusted authentication request** and passes it to the authentication manager/provider.
3. `JwtAuthenticationProvider` uses `JwtDecoder` to verify the JWT with trusted keys and validators (e.g., issuer, `exp`, `nbf`, and audience when configured).
4. After verification, `JwtAuthenticationConverter` builds `JwtAuthenticationToken`; the authorities converter typically reads `scope` or `scp`.
5. The framework places `Authentication` into `SecurityContext` under request-scoped management. Endpoint/method rules evaluate **authorities** and check permissions against business objects.
6. Once the request finishes, a stateless API application does not need to persist that context into `HttpSession` for subsequent requests.

For APIs using **opaque access tokens**, Spring Security can build `BearerTokenAuthentication` from introspection results instead of `JwtAuthenticationToken`. Therefore, never assume every OAuth2 Resource Server request has a `Jwt` principal.

## 3. Components Inside JwtAuthenticationToken

| Member / API | Meaning | Usage Notes |
| --- | --- | --- |
| `authentication.getToken()` | Returns the verified `Jwt` | Access claims via `jwt.getClaimAsString(...)`, `getSubject()`, `getAudience()`, etc. |
| `authentication.getPrincipal()` | In standard JWT implementations, the principal is the `Jwt` object | Do not equate with `UserDetails` from form login |
| `authentication.getAuthorities()` | `Collection<? extends GrantedAuthority>` | Authorities created by the converter; typically prefixed with `SCOPE_` |
| `authentication.getName()` | Principal name; defaults typically to `sub` | Customizable via `JwtAuthenticationConverter.setPrincipalClaimName` |
| `authentication.isAuthenticated()` | Indicates whether `Authentication` is marked authenticated in the flow | Do not rely on the flag from an object built by untrusted code |
| `authentication.getTokenAttributes()` | Map containing token claims | Claims are trusted **within the configured validators and issuer**, not automatic permission grants |
| `authentication.getCredentials()` | Authentication-related credential, which may hold the JWT object | Never write raw tokens/credentials to logs or responses |

The class provides constructors accepting `Jwt` and optional `authorities` and `name`. However, when implementing a standard Resource Server, **do not invoke the constructor manually from HTTP requests**: let the framework and `JwtAuthenticationConverter` construct it after verification.

### 3.1. JWT Example and Resulting Authorities

Suppose the AS issues a JWT access token with an illustrative payload:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read orders:write",
  "roles": ["ADMIN"],
  "iat": 1795400000,
  "exp": 1795400300,
  "jti": "at-42"
}
```

This is **JSON describing claims**, not a signed JWT. Once the issuer and audience are properly verified, with default scope conversion Spring Security typically produces:

```text
JwtAuthenticationToken
  name:        "user-42"          (from sub, under default configuration)
  principal:   Jwt
  authorities: ["SCOPE_orders:read", "SCOPE_orders:write"]
```

**`ROLE_ADMIN` is not automatically created** just because the JWT contains `roles: ["ADMIN"]`: Spring Security OAuth2 Resource Server's default converter typically looks for `scope` or `scp`, and **does not automatically turn every `roles` claim into a Spring Security role**.

Signature verification lets the RS trust that the claims came from the configured issuer. However, the RS must still verify **`aud` intended for this API**, the correct token type, lifetime, and actual endpoint permissions. A JWT issued for another client or another API must not be accepted merely because its signature is valid.

## 4. How Do Scope, Authority, and Role Differ?

In OAuth 2.0, **scope** represents the scope of access granted to an authorization grant/access token, such as `orders:read`. In Spring Security, **authority** is the permission string evaluated by authorization checks. **Role** is typically a naming convention for authorities using the `ROLE_` prefix.

| Input / Configuration | Authority in Spring Security | Check Expression |
| --- | --- | --- |
| Claim `scope: "orders:read orders:write"` (default) | `SCOPE_orders:read`, `SCOPE_orders:write` | `hasAuthority("SCOPE_orders:read")` |
| Claim `scp: ["orders:read"]` (when array format is supported) | `SCOPE_orders:read` | `hasAuthority("SCOPE_orders:read")` |
| Claim `roles: ["ADMIN"]` **without a custom converter** | No `ROLE_ADMIN` by default | `hasRole("ADMIN")` usually **does not match** |
| Claim `roles: ["ADMIN"]` with a custom converter adding `ROLE_` prefix | `ROLE_ADMIN` | `hasRole("ADMIN")` or `hasAuthority("ROLE_ADMIN")` |
| Claim `permissions: ["orders:approve"]` with custom `PERM_` prefix | `PERM_orders:approve` | `hasAuthority("PERM_orders:approve")` |

In the default configuration, `hasRole("ADMIN")` is typically shorthand for checking the `ROLE_ADMIN` authority. Conversely, `hasAuthority(...)` compares against the exact configured authority string. Therefore, **`hasRole("orders:read")` does not replace `hasAuthority("SCOPE_orders:read")`**.

No OAuth 2.0 standard forces every AS to issue `roles` in an identical structure. To turn a custom claim into an authority, the RS must establish a clear contract with the trusted issuer regarding meaning, claim name, data type, namespace, prefix, and collision avoidance.

## 5. Configuring Spring Security Resource Server for JWT

The examples below illustrate **Spring Boot with Spring Security Servlet using modern DSL**, for an API that accepts bearer tokens only via headers and does not use session cookies for authentication. Endpoint names, issuers, and policies are illustrative data.

### 5.1. Issuer Configuration

```yaml
# application.yml — example for JWT access tokens
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
```

The Resource Server requires the Spring Security OAuth2 Resource Server dependency and the corresponding JWT decoding/verification setup. `issuer-uri` allows the framework to use trusted metadata/JWKS per configuration to verify signatures and the issuer. **Do not assume configuring only the issuer checks the API-specific `aud`**, because audience configuration depends on the Spring Security/Boot version and active policies.

### 5.2. SecurityFilterChain Checking Authorities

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
public class ApiSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Suitable only for Bearer-only APIs without auto-sent cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/me").authenticated()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

Meaning:

1. **`STATELESS`** tells Spring Security not to use `HttpSession` to obtain `SecurityContext` for requests; it has nothing to do with whether JWT signature verification is performed.
2. **`oauth2ResourceServer().jwt()`** enables the filter/provider/decoder that produces `JwtAuthenticationToken` for valid bearer JWTs.
3. **`hasAuthority("SCOPE_orders:read")`** checks the exact authority mapped from the scope. There is no need to manually populate `SecurityContext` in a controller.
4. **`anyRequest().denyAll()`** rejects unconfigured routes; do not accidentally open access just because a request carries a JWT.
5. **CSRF:** Disabling CSRF in this sample is appropriate only when the application genuinely does not rely on credentials automatically attached by browsers. If cookies, sessions, form login, or a BFF share the filter chain, evaluate and apply appropriate CSRF protection.

A valid token with scope `orders:read` still **does not automatically grant access to view every order**. Controllers/services must check permissions by **owner/tenant/organization** of the record to prevent broken object-level authorization (BOLA/IDOR).

### 5.3. Reading the Principal and Authorities in a Controller

Once the framework verifies the JWT, you can retrieve `JwtAuthenticationToken` via `Authentication`, or extract the JWT directly with `@AuthenticationPrincipal`:

```java
import java.util.List;
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {
    @GetMapping("/api/me")
    Map<String, Object> me(Authentication authentication) {
        if (!(authentication instanceof JwtAuthenticationToken jwtAuth)) {
            throw new IllegalStateException(
                "This endpoint requires JWT Resource Server authentication");
        }

        String subject = jwtAuth.getToken().getSubject();
        List<String> authorities = jwtAuth.getAuthorities().stream()
            .map(GrantedAuthority::getAuthority)
            .toList();

        return Map.of(
            "subject", subject,
            "name", jwtAuth.getName(),
            "authorities", authorities
        );
    }
}
```

This example uses Java features supporting `instanceof` pattern matching and `Stream.toList()`. In a real API, return only necessary permission info; do not return `jwtAuth.getToken().getTokenValue()` or all sensitive claims in responses. `getName()` may differ from `sub` if the converter is configured with a custom principal claim.

A shorter option:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;

// Illustrative method signature only.
String subject(@AuthenticationPrincipal Jwt jwt) {
    return jwt.getSubject();
}
```

The second snippet only retrieves the JWT principal and does not provide the full set of authorities. With opaque tokens, the principal may not be a `Jwt`; do not cast blindly if the application accepts multiple access token types.

## 6. Customizing JwtAuthenticationConverter

Many Authorization Servers do not use `scope`/`scp` in the default format, or they issue additional application roles/permissions. Spring Security allows customizing the converter, provided you ensure **claims are read only after verification and from a trusted issuer**.

### 6.1. Changing the Authority Claim Name

If the AS issues a JWT with:

```json
{
  "sub": "user-42",
  "permissions": ["orders:read", "orders:approve"]
}
```

You can use `JwtGrantedAuthoritiesConverter`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter granted = new JwtGrantedAuthoritiesConverter();
    granted.setAuthoritiesClaimName("permissions");
    granted.setAuthorityPrefix("PERM_");

    JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
    converter.setJwtGrantedAuthoritiesConverter(granted);
    return converter;
}
```

Then `permissions: ["orders:approve"]` can produce the `PERM_orders:approve` authority. **Note:** the converter above **replaces the default mapping**, so it does not automatically retain `SCOPE_` authorities from `scope`. If both scopes and permissions are needed, you must **merge both sources explicitly**.

### 6.2. Merging Default Scopes with Application Roles

Suppose the AS issues `scope: "orders:read"` and `roles: ["ADMIN"]`. The following configuration preserves scope authorities and adds issuer-signed roles:

```java
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Set;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter scopes = new JwtGrantedAuthoritiesConverter();

    JwtGrantedAuthoritiesConverter roles = new JwtGrantedAuthoritiesConverter();
    roles.setAuthoritiesClaimName("roles");
    roles.setAuthorityPrefix("ROLE_");

    JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
    converter.setJwtGrantedAuthoritiesConverter(jwt -> {
        Set<GrantedAuthority> authorities =
            new LinkedHashSet<>(scopes.convert(jwt));
        authorities.addAll(roles.convert(jwt));
        return authorities;
    });

    // By default, sub should be used as the stable identity.
    // converter.setPrincipalClaimName("preferred_username");
    return converter;
}
```

This example illustrates a `JwtAuthenticationConverter` **replacing** the example in Section 6.1, not a duplicate bean to be declared alongside it. When using a custom converter, you must wire it into the Resource Server:

```java
.oauth2ResourceServer(oauth2 ->
    oauth2.jwt(jwt -> jwt.jwtAuthenticationConverter(jwtAuthenticationConverter()))
)
```

The snippet above is **a DSL fragment of `HttpSecurity`**, not a standalone call. In a real project, inject the `JwtAuthenticationConverter` bean into the `SecurityFilterChain` configuration method rather than declaring multiple beans of the same name or accidentally leaving a converter unregistered.

**Regarding `getName()`:** `converter.setPrincipalClaimName("preferred_username")` makes `getName()` return the display name from that claim. However, `preferred_username` can change or fail to be unique; for associating data ownership, auditing, and tenants, you should generally rely on a durable identifier such as the **`iss` + `sub`** pair rather than only a display name.

**Regarding permission integrity:** Never blindly read an unvetted claim like `role: ADMIN` and elevate privileges without a data contract with the AS. In particular, if the AS issues JWTs for multiple audiences, the RS must check `aud` and distinguish API tokens from ID tokens to prevent **token confusion**.

## 7. JwtAuthenticationToken Does Not Replace JwtDecoder or Business Authorization

### 7.1. What JwtDecoder and the Resource Server Must Validate

Suppose a JWT has a valid signature and contains `scope: orders:read`. The RS **still does not have enough basis** to process the request until it evaluates:

- **Signature and algorithm:** Token is signed by the trusted AS using an allowed algorithm; never accept `alg=none` or resolve keys from an arbitrary URL specified by an untrusted JWT.
- **Issuer (`iss`):** Matches the configured Authorization Server.
- **Audience (`aud`):** Contains this RS's identifier, e.g., `orders-api`; tokens intended for other APIs are invalid here.
- **Time (`exp`, `nbf`, `iat` per policy):** Token is still valid; clock skew is bounded and intentional.
- **Token type (`typ`, structure/profile):** Reject ID tokens or refresh tokens presented as access tokens; if the AS uses the JWT Access Token Profile (RFC 9068), enforce the corresponding profile requirements.
- **Permissions (`scope`, authorities):** Permissions must fit the operation, tenant, target data object, and current business state.
- **Revocation/sender constraints if applicable:** Self-contained JWTs do not automatically revoke upon user logout; DPoP/mTLS requires an additional step to verify sender-binding proof.

`JwtAuthenticationToken.getAuthorities()` **does not answer** whether `GET /orders/123` belongs to this user or tenant. Authorities govern the ability to perform a **type of action**; the service layer or authorization manager must check **permission on the specific object**.

### 7.2. Audience Validator Example

In a multi-API environment, an RS can add a validator requiring `aud` to contain `orders-api`. Example when the AS's exact JWKS URI is known:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://auth.example.test";
    NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri("https://auth.example.test/oauth2/jwks")
        .build();

    OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
        jwt.getAudience().contains("orders-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Invalid audience", null));

    decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
        JwtValidators.createDefaultWithIssuer(issuer),
        audienceValidator));
    return decoder;
}
```

This example must be adapted to the Spring Security/AS version in use, especially regarding algorithms, access token types, JWKS URI, and key rotation support. Do not remove the standard validator just to add audience validation. Some framework versions provide direct audience configuration properties; choose the approach suited to your deployment version.

### 7.3. Method Security and Data Permissions

You can enable method security with `@EnableMethodSecurity` and then:

```java
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto findOrder(String orderId) {
    // In addition to checking scope, business queries MUST restrict owner/tenant.
    return orderService.findVisibleOrderForCurrentPrincipal(orderId);
}
```

This is **pseudocode on the business side**, not a complete standalone method. `OrderDto` and `orderService` are hypothetical components. A sound design combines permission checks via `@PreAuthorize` with owner/tenant-scoped queries or an authorization service to prevent BOLA/IDOR.

## 8. 401, 403, and When JwtAuthenticationToken Exists

| Scenario | Typical Result | Is a valid `JwtAuthenticationToken` present? |
| --- | --- | --- |
| No `Authorization` header sent to a protected endpoint | **401 Unauthorized**, Bearer challenge | **No** |
| Bearer JWT with bad signature, expired, wrong issuer/audience | **401**, typically `invalid_token` | **No** |
| Request has malformed bearer credential | Possibly **400** `invalid_request` depending on case | **No** |
| Valid JWT, missing `SCOPE_orders:read` | **403 Forbidden**, possibly `insufficient_scope` | **Yes**, but insufficient authority |
| Valid JWT, sufficient scope, but record not owned | **403** or resource-hiding response per policy | **Yes**, but object access denied |
| Valid JWT, sufficient scope and data permissions | **2xx** depending on operation | **Yes** |

An authenticated `JwtAuthenticationToken` only proves the token and claims meet the **configured authentication policy**; it does not prove the entire business operation is safe.

With OIDC, the AS/OP may issue an **ID token** for the client to confirm login and an **access token** for the RS. The RS must reject ID tokens used improperly, even if they are validly signed JWTs. Refresh tokens must only be presented to the **AS token endpoint**, never in an RS Bearer header.

## 9. Common Issues in Practice

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| Valid token yet API always returns 403 | Actual authority is `SCOPE_orders:read`, while rule checks `ROLE_orders:read` or `orders:read` | Check converter and exact authority string |
| `roles: ["ADMIN"]` yet `hasRole("ADMIN")` fails | Default converter does not map `roles` | Map only AS-committed claims, with `ROLE_` prefix if needed |
| Converter configured yet authorities do not change | Bean not wired into `oauth2ResourceServer().jwt()` or multiple chain configs exist | Inspect the actual `SecurityFilterChain` selected for the request |
| Using `jwt.getClaimAsString("scope")` directly for authorization | Bypasses mapping conventions, data permissions, and tests | Place permissions in `GrantedAuthority` and use consistent authorization rules |
| `getName()` differs from `sub` | `principalClaimName` or custom converter configured | Distinguish display name from stable `iss` + `sub` identity |
| API accepts JWT intended for another service | RS lacks an audience validator | Add mandatory `aud` validation |
| Logged-out token still accepted | Offline JWT has not reached `exp`, no revocation check | Short TTL, introspection/denylist, or appropriate session-version mechanism |
| Reusing the same access token flagged as replay | Replay protection placed at the wrong layer | Access tokens are normally used across multiple requests; protect DPoP proofs/refresh tokens against replay with dedicated mechanisms |
| `ClassCastException` casting `Authentication` to `JwtAuthenticationToken` | API uses opaque tokens, another auth mechanism, or unauthenticated endpoint | Inspect actual `Authentication` type; use appropriate interfaces/annotations |
| Using `@WithMockUser` expecting `JwtAuthenticationToken` | Mock user produces a different `Authentication` type | Use JWT test support and test decoder/validator separately |

## 10. Testing Authority Mapping and Security Paths

### 10.1. Testing Endpoints with Spring Security Test Support

With Spring MVC MockMvc and `spring-security-test`, the `jwt()` request post-processor simulates a request with JWT authentication to **test endpoint authorization**:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

// Inside a test class with mockMvc and the corresponding route:
mockMvc.perform(get("/api/orders/123").with(jwt().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

This illustration assumes the endpoint exists and record `123` is readable in the fixture. If the service also checks owner/tenant permissions, the test must set up matching data. **Security note:** `jwt()` in MockMvc tests mainly simulates authentication and **does not prove JWT signatures or actual `JwtDecoder` validation are enforced**. Using `.authorities(...)` can even bypass the production converter itself.

Therefore, separate at least three testing layers:

1. **Converter unit tests:** Construct test `Jwt` instances with relevant claims, invoke `JwtAuthenticationConverter`, and check `getAuthorities()` and `getName()`; test empty, missing, mistyped claims, prefixes, and duplicate roles.
2. **Authorization tests:** Use `MockMvc` with `jwt()` to check requests with sufficient/missing authorities and owner/tenant permissions on endpoints; include 401/403 per setup.
3. **Decoder/integration tests:** Use test tokens signed with test keys/matching JWKS or a test AS environment, verifying the RS rejects bad signatures, `iss`, `aud`, `exp`, `nbf`, wrong token types, and key rotation cases. Never use production tokens in tests.

### 10.2. Cases to Include in the Test Suite

| Scenario | What to Verify |
| --- | --- |
| Space-separated scopes: `orders:read orders:write` | Converter creates two exact `SCOPE_` authorities |
| `scp` claim as a list | Converter handles the issuer-committed format properly |
| `roles` claim without configuration | Does not automatically produce `ROLE_ADMIN` |
| `roles` claim with custom converter | `ROLE_ADMIN` authority is generated only when trusted rules permit |
| Validly signed JWT with wrong audience | Does not produce an accepted principal |
| Expired access token | Returns 401 instead of creating a valid `JwtAuthenticationToken` |
| Valid JWT missing scope | Returns 403 for protected endpoint |
| User has scope but record belongs to another tenant | Object authorization denies |
| Consecutive requests across instances | No `SecurityContext` leakage between users |
| Refresh token/ID token sent to API | Rejected based on token type and audience constraints |

## 11. Token Protection, Storage, and Replay Resistance

`JwtAuthenticationToken` is not a token-theft prevention tool. It represents **the authentication result of a single request**. With a bearer JWT, anyone who steals a valid token can attempt to reuse it; a valid signature, `jti`, `aud`, and `scope` do not prove the sender is the legitimate token holder.

- **Transport protection:** Use HTTPS; send access tokens via the `Authorization` header, avoiding URL/query strings and systems that log raw requests.
- **Client protection:** Avoid placing long-lived bearer tokens in JavaScript-readable storage such as `localStorage` when architecture permits; mitigate XSS via output encoding, CSP, Trusted Types, and third-party script controls. Consider a BFF holding tokens on the backend with `HttpOnly; Secure; SameSite` session cookies plus CSRF defense.
- **Least privilege:** The AS issues short-lived tokens with exact RS `aud` and minimal `scope`; the RS re-verifies every request and object permissions.
- **Revocation:** Offline JWTs that have not expired may still be accepted by the RS after logout. Depending on needs, use short TTLs, denylists/token hashes, session-version checks, or introspection.
- **Sender-constrained tokens:** DPoP (RFC 9449) and mTLS (RFC 8705) make it harder to use copied tokens from environments lacking the key/certificate. The RS must actually verify proof/binding; **`JwtAuthenticationToken` alone does not perform that step**.
- **Do not log credentials:** Never write `Authorization`, `Jwt.getTokenValue()`, `getCredentials()`, or entire `JwtAuthenticationToken` objects to traces or analytics. Log request IDs, verified issuers, appropriate internal identifiers, and sanitized authorization decisions.

**Do not use an access token's `jti` as a "single-use only" flag across all requests**: multiple legitimate requests normally reuse the same bearer access token. Per-request replay protection applies specifically to DPoP proofs (checking `jti`/time/nonce) or single-use credentials such as authorization codes and refresh token rotation.

## 12. Self-Assessment Scenarios

**Scenario A — JWT has scope `orders:read`, rule `hasAuthority("orders:read")`:** The controller returns 403 despite a valid JWT signature. **Explanation:** Spring Security defaults to creating `SCOPE_orders:read`, not `orders:read`. Update the rule or converter so they align.

**Scenario B — Token has `roles: ["ADMIN"]`, `hasRole("ADMIN")` does not match:** **Explanation:** The default converter does not necessarily read `roles`. Confirm the contract with the AS and configure `ROLE_ADMIN` mapping if API policy actually requires it.

**Scenario C — Developer uses a custom Base64URL decoder then `new JwtAuthenticationToken(...)`:** **Risk:** Lacks verification of signature, issuer, audience, and timestamps. **Fix:** Use `JwtDecoder` and the Spring Security Resource Server flow.

**Scenario D — Verified JWT with `SCOPE_orders:read`, yet the order belongs to another user:** **Explanation:** Authority does not replace object-level authorization. The API must deny access to unauthorized data.

**Scenario E — ID token used as Bearer at the Resource Server:** **Explanation:** An ID token is issued for an OIDC client, not as an access token for an RS; enforce token-type and audience validation rather than accepting it merely for a valid JWT signature.

**Scenario F — API uses opaque tokens yet the controller casts to `JwtAuthenticationToken`:** **Explanation:** The `Authentication` type will differ; check the actual type or design controllers to depend only on appropriate principal/authority abstractions.

**Scenario G — Client logged out yet JWT still authenticates successfully:** **Explanation:** `JwtAuthenticationToken` reflects the current verification result; if the RS does not check revocation, the JWT remains valid until `exp`. Design a revocation mechanism matching security requirements.

### Implementation Checklist

- [ ] Distinguish `Jwt`, `JwtDecoder`, `JwtAuthenticationConverter`, `JwtAuthenticationToken`, and `GrantedAuthority`.
- [ ] Trust `JwtAuthenticationToken` only when created by the authentication pipeline after verification.
- [ ] RS checks signature/algorithm, issuer, audience, expiration, token type, and AS-contract constraints.
- [ ] `scope`/`scp` is mapped to authorities with the proper prefix; do not confuse `SCOPE_` with `ROLE_`.
- [ ] Custom converters are genuinely registered on `SecurityFilterChain`; do not accidentally drop scopes when adding roles.
- [ ] `hasAuthority`/`hasRole`/`@PreAuthorize` verify the right permissions, alongside owner/tenant checks in business logic.
- [ ] Never accept ID tokens or refresh tokens in place of access tokens at the Resource Server.
- [ ] Stateless APIs do not rely on `HttpSession` per request; CSRF is still handled if cookie auth exists.
- [ ] 401/403 responses are classified properly; no claims, tokens, or signing keys leak in errors or logs.
- [ ] Separate tests for converter, authorization, and decoder/integration; do not treat MockMvc `jwt()` as signature verification.
- [ ] Have a plan for TTL, revocation, and preventing token theft/replay; bind via DPoP/mTLS if required by the system.

## 13. Key Takeaways

**`JwtAuthenticationToken` is the `Authentication` object Spring Security uses after a JWT access token has been verified**. It provides the principal, `Jwt`, and `GrantedAuthority` list for security rules to make decisions. By typical default, OAuth access token scopes are mapped to `SCOPE_...`; custom roles/permissions must be configured intentionally.

To remain secure in OAuth 2.0/OIDC, complete the entire chain: **right access token type → verify issuer/signature/audience/expiration → map claims to authorities → check endpoint and object permissions → protect token lifecycle and revoke when needed**. A validly signed JWT or a populated `JwtAuthenticationToken` alone does not solve business permissions, token theft, or replay.

### References

- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoder, mapping scopes/authorities, and converters.
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): `Authentication`, `GrantedAuthority`, `hasRole`, and authorization.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`.
- [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing bearer tokens and HTTP error handling.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token format for Resource Servers.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): protecting JWTs, preventing algorithm/token-type confusion.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): lifecycle management, token theft, and replay.
