# The SCOPE_ Prefix in Spring Security: From OAuth Scope to GrantedAuthority

## 1. Why Does `SCOPE_` Exist?

When an application receives an OAuth 2.0 **access token**, the Resource Server needs to answer at least two questions: is the token valid and intended for this API; and if valid, what permissions has the token been granted? In Spring Security, permissions used for authorization are typically represented by `GrantedAuthority` objects. By default in Spring Security OAuth 2.0 Resource Server, each scope in an access token is converted into an authority with the **`SCOPE_` prefix**.

For example, a JWT access token has the claim:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "exp": 1893456000,
  "scope": "orders:read orders:write"
}
~~~

After the token **is successfully verified**, the default mapping can produce:

~~~text
JWT claim scope = "orders:read orders:write"
             |
             v
JwtGrantedAuthoritiesConverter
             |
             +--> SimpleGrantedAuthority("SCOPE_orders:read")
             +--> SimpleGrantedAuthority("SCOPE_orders:write")
             |
             v
Authentication.getAuthorities()
~~~

The application can protect an order-reading endpoint with:

~~~java
.hasAuthority("SCOPE_orders:read")
~~~

This is the **SCOPE_ prefix** topic in the **Spring Security authorities** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The lesson ties into the trust model, token lifecycle, and concepts of JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, claim validation, scope, audience, token issuance and revocation, as well as preventing abuse of stolen or replayed tokens.

**Illustrative scope:** Java, Spring Security 6, Spring Boot 3, and HTTP Servlet applications using OAuth 2.0 Resource Server. The examples require declaring imports/dependencies and configuring the issuer/decoder according to the environment. Framework defaults and extension points may vary across other versions.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why the `orders:read` scope becomes the `SCOPE_orders:read` authority.
2. Distinguish **OAuth scope**, **Spring authority**, **role**, and **permission on a specific resource**.
3. Choose the correct `hasAuthority("SCOPE_...")` instead of confusing it with `hasRole("...")`.
4. Understand the effect of `scope`/`scp` in JWTs or introspection metadata of opaque tokens.
5. Configure `JwtGrantedAuthoritiesConverter` and `JwtAuthenticationConverter` when custom authority mapping is needed.
6. Test authorization policies without conflating converter testing with JWT signature verification.
7. Recognize the risks that the `SCOPE_` prefix **does not solve**, such as wrong audience, revoked tokens, and missing ownership checks.

## 2. Scope, Authority, Role: Three Different Concepts

| Concept | Where is it defined? | Example | Meaning |
|---|---|---|---|
| **OAuth scope** | Authorization Server and OAuth 2.0 contract | `orders:read` | A string representing the authorization scope granted to the token. |
| **GrantedAuthority** | Authorization model inside Spring Security | `SCOPE_orders:read` | A permission string attached to `Authentication` for access checks. |
| **Role** | Application authorization policy | `ROLE_ADMIN` | Typically represents a business or administrative role. Spring uses the `ROLE_` convention with `hasRole`. |
| **Ownership/tenant policy** | Resource Server data and business logic | "Order belongs to user-123 in tenant-7" | Permission constraint on **a specific record**, which cannot be replaced by a broad scope. |

**Scope is data inside the token; authority is how Spring Security expresses the mapping result for authorization.** The `SCOPE_` prefix itself is not a mandatory part of the OAuth 2.0 specification. The Authorization Server may issue the scope `orders:read`; the prefix is added by the Resource Server when creating `GrantedAuthority`. Changing the prefix **does not modify the issued token**.

A scope may represent a broad permission such as reading orders. However, it does not prove that the caller is allowed to read **all** orders. The API must still check ownership, tenant, object state, business policies, or other constraints.

### Why Is a Prefix Needed?

Prefixing helps separate permission namespaces:

~~~text
SCOPE_orders:read    <- Scope granted by the token
ROLE_ADMIN           <- Business role of the application
PERM_orders:approve  <- Custom permission if defined by the system
~~~

The same word `admin` can appear in an OAuth scope or a role without automatically carrying the same meaning. Without distinguishing source and semantics, a token with `scope=admin` can be mistakenly mapped to an unintended administrative privilege.

### Note on Case Sensitivity

Authority matching is exact string matching. Under common rules, `SCOPE_orders:read`, `SCOPE_Orders:Read`, and `ROLE_orders:read` are three distinct authorities. Do not arbitrarily change casing or separators without aligning on the contract with the Authorization Server.

## 3. At Which Step Is `SCOPE_` Created?

In a Spring Security Servlet Resource Server, a request can follow this flow:

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant F as BearerTokenAuthenticationFilter
    participant D as JwtDecoder
    participant V as JwtAuthenticationProvider
    participant M as JwtAuthenticationConverter
    participant H as SecurityContext
    participant A as AuthorizationFilter
    participant S as Controller / Service

    C->>F: Authorization: Bearer access-token
    F->>V: Authenticate token
    V->>D: Decode, verify signature and validators
    D-->>V: Verified Jwt
    V->>M: convert(jwt)
    M->>M: Map scope/scp to SCOPE_ authorities
    M-->>V: JwtAuthenticationToken
    V-->>F: Authenticated Authentication
    F->>H: Store Authentication for current request
    F->>A: Continue filter chain
    A->>H: Read authorities
    alt Has required authority per rules
        A->>S: Allow processing
    else Missing authority
        A-->>C: 403 Forbidden
    end
~~~

Each component has a distinct responsibility:

- **`BearerTokenAuthenticationFilter`:** extracts the Bearer token from the request as configured.
- **`JwtDecoder`:** verifies the signature and configured validators, such as issuer, expiration, and audience; some validators like audience require additional configuration depending on the version/application.
- **`JwtAuthenticationProvider`:** uses the decoder and converter to produce the authentication result.
- **`JwtAuthenticationConverter`:** converts the `Jwt` processed by the decoder into an `AbstractAuthenticationToken`, typically `JwtAuthenticationToken` by default.
- **`JwtGrantedAuthoritiesConverter`:** used by default by the converter above to extract scopes and create `GrantedAuthority` instances with the `SCOPE_` prefix.
- **`SecurityContext`:** holds the `Authentication` for processing the current request.
- **Authorization:** `hasAuthority`, `hasAnyAuthority`, `@PreAuthorize`, or an `AuthorizationManager` decides whether the endpoint/operation is permitted.

Once `Authentication` has been created, `getAuthorities()` returns the **mapped** authorities. In the default Spring Security model, the `Jwt` object is typically the `principal` and `Authentication.getName()` defaults to `sub`, unless the application configures otherwise.

**Trust boundary:** the authority converter is not responsible for verifying signatures. If an application merely Base64-decodes a JWT and manually puts the `scope` claim into `SecurityContextHolder`, an attacker can modify the scope to grant themselves privileges. You must rely on a trusted token validation flow and never construct authorities from client-supplied request headers or body.

## 4. Default JWT Mapping Rules

Spring Security typically reads scope-containing claims under the common names `scope` and `scp`, then prepends the default `SCOPE_` prefix to each value. The `scope` claim is usually a space-separated string of scopes; `scp` is often a list of strings in some Authorization Servers.

| Data in verified JWT | Authorities typically produced |
|---|---|
| `"scope": "orders:read orders:write"` | `SCOPE_orders:read`, `SCOPE_orders:write` |
| `"scope": "profile"` | `SCOPE_profile` |
| `"scp": ["catalog.read", "catalog.write"]` | `SCOPE_catalog.read`, `SCOPE_catalog.write` |
| No matching `scope`/`scp` | No scope authorities from the default converter. |
| `"roles": ["ADMIN"]` without a custom converter | Does not automatically produce `ROLE_ADMIN`. |

If **both `scope` and `scp` are present**, do not assume Spring will take the union of both claims; the converter follows a configured claim lookup order. Verify which claim your issuer uses and test the actual mapping. Do not rely on invented claim names such as `permissions`, `roles`, or `realm_access` unless a corresponding converter is configured.

Example:

~~~java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

// In a request authenticated with an access token:
for (GrantedAuthority authority : authentication.getAuthorities()) {
    System.out.println(authority.getAuthority());
}
~~~

This snippet only illustrates the API for reading authorities. In a production application, do not log raw tokens or full principals if they contain sensitive information. You can log the decision type and a correlation ID for tracing instead of exposing credentials.

### Which Scopes Are Allowed to Appear in a Token?

The Authorization Server must verify that granted scopes fall within the client's registered permissions and appropriate user/policy/consent limits. The Resource Server must verify that **the issued token is valid for its API** and then check authorities. Mapping `SCOPE_` only uses scopes **already present** in the access token; it does not independently verify that the user consented or that the client is registered for that permission.

## 5. Using `hasAuthority` Correctly

Suppose the orders API has two permissions:
- `orders:read`: read eligible order lists/details.
- `orders:write`: create or update eligible orders.

Spring Security 6 configuration for an API that accepts a Bearer token in the header:

~~~java
@Configuration
@EnableMethodSecurity
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

This is an example for a **pure header-based Bearer token API**, which does not use cookies that browsers attach automatically. That is why the illustrative configuration disables CSRF. If the API accepts cookies/sessions or browser-attached credentials, appropriate CSRF protection must be designed; do not copy `csrf.disable()` when those conditions do not hold.

An example issuer configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

A real configuration must also ensure the **appropriate audience for this API**, allowed verification algorithms, token lifetime, and revocation policy. Adding a `hasAuthority` rule does not replace these steps. If the Resource Server only configures `issuer-uri`, do not assume the application automatically checks all business-required audiences; you need a validator or the audience configuration mechanism of your version.

In Java/Spring Security:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto findOrder(String orderId) {
    return orderService.getOrder(orderId);
}
~~~

`@PreAuthorize` requires enabling method security, for example `@EnableMethodSecurity`, and having the method invoked through a Spring proxy under the standard model. A direct internal call within the same bean can bypass advice in typical proxy mode; enforce security checks at the filter chain and business service as designed rather than relying on misplaced annotations.

### Choosing `hasAuthority` or `hasAnyAuthority`?

~~~java
// Requires one exact authority:
.hasAuthority("SCOPE_orders:read")

// Allows if at least one authority is present:
.hasAnyAuthority("SCOPE_orders:read", "SCOPE_orders:admin")
~~~

`hasAnyAuthority` means **OR**, not that the caller must have both authorities. If an operation requires two authorities simultaneously, the policy must use an expression/`AuthorizationManager` expressing **AND**, for example in method security:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and hasAuthority('SCOPE_audit:read')")
public AuditDto readOrderAudit(String orderId) {
    return auditService.load(orderId);
}
~~~

Even when the authority is valid, the service still needs to verify order ownership or tenant before returning data. In many APIs, to prevent BOLA/IDOR, the read-orders scope is only a **necessary** condition, not a **sufficient** condition.

## 6. Why Doesn't `hasRole` Understand `SCOPE_` Automatically?

Spring Security has a separate convention for roles: `hasRole("ADMIN")` typically checks the `ROLE_ADMIN` authority because it prepends the default `ROLE_` prefix. Conversely, `hasAuthority("SCOPE_admin")` checks the **exact string** specified.

| Check | Authority searched under standard convention | What if the token only has `SCOPE_admin`? |
|---|---|---|
| `hasAuthority("SCOPE_admin")` | `SCOPE_admin` | May PASS if the token is valid and mapped accurately. |
| `hasAuthority("ROLE_ADMIN")` | `ROLE_ADMIN` | FAILS if only `SCOPE_admin` is present. |
| `hasRole("ADMIN")` | `ROLE_ADMIN` | FAILS if only `SCOPE_admin` is present. |
| `hasRole("SCOPE_admin")` | Not a valid way to express scope under standard role conventions. | Do not use to check scopes. |

For example, a JWT carrying `"scope": "admin"` does not automatically turn the caller into a business admin:

~~~text
scope claim:  "admin"
    |
    +--> GrantedAuthority("SCOPE_admin")

hasRole("ADMIN")                  -> checks ROLE_ADMIN -> no match
hasAuthority("SCOPE_admin")       -> checks SCOPE_admin -> match
~~~

Do not "fix" this by converting all scopes into `ROLE_`. That conflates delegated permissions granted to a client with internal user roles. If the API needs roles, you must identify a **trusted role source**, role semantics, resource-appropriate namespace, and an explicit mapping.

In a multi-issuer/multi-tenant system, a `roles=ADMIN` claim from one issuer can mean something completely different from `ADMIN` of another issuer. Adding `ROLE_` does not make a claim trustworthy if the token lacks the proper audience, issuer, and policy.

## 7. Customizing the Prefix with `JwtGrantedAuthoritiesConverter`

Normally, keep `SCOPE_` and use `hasAuthority("SCOPE_...")` so all services remain consistent. However, an API may need a custom claim like `permissions` or want to change the prefix according to an internal contract.

### 7.1. Changing Only the Prefix for Scopes

~~~java
@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter authorities =
        new JwtGrantedAuthoritiesConverter();

    authorities.setAuthorityPrefix("PERMISSION_");

    JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();
    converter.setJwtGrantedAuthoritiesConverter(authorities);
    return converter;
}
~~~

Once this converter is wired into the Resource Server, the `orders:read` scope becomes `PERMISSION_orders:read`. Then:

~~~java
.hasAuthority("PERMISSION_orders:read")  // Matches new converter
.hasAuthority("SCOPE_orders:read")       // No longer matches
~~~

The example above **does not alter the scope string inside the JWT**. It only changes the authority name inside the application. You must update every corresponding authorization check when changing the prefix: filter chain, method security, tests, policy services, and documentation.

Wire the converter into the JWT configuration:

~~~java
.oauth2ResourceServer(oauth -> oauth
    .jwt(jwt -> jwt.jwtAuthenticationConverter(jwtAuthenticationConverter())))
~~~

This snippet **replaces** the `.jwt(Customizer.withDefaults())` line in the previous configuration rather than adding a second duplicate configuration to the same filter chain.

### 7.2. Reading a Non-Default Claim Name

If a controlled issuer issues:

~~~json
{
  "sub": "staff-7",
  "permissions": ["orders:approve", "orders:refund"]
}
~~~

you can use:

~~~java
JwtGrantedAuthoritiesConverter permissions =
    new JwtGrantedAuthoritiesConverter();
permissions.setAuthoritiesClaimName("permissions");
permissions.setAuthorityPrefix("PERM_");
~~~

The expected mapping is `PERM_orders:approve` and `PERM_orders:refund`. However, if you use **only** this converter, scopes from `scope`/`scp` may no longer be mapped; decide explicitly whether to retain or combine both sources.

### 7.3. Combining Standard Scopes and Custom Permissions

For example, a system wants to keep OAuth scopes in the `SCOPE_` namespace while mapping a `permissions` claim issued by **the same trusted issuer** to `PERM_`:

~~~java
@Bean
JwtAuthenticationConverter combinedConverter() {
    JwtGrantedAuthoritiesConverter scopes =
        new JwtGrantedAuthoritiesConverter();

    JwtGrantedAuthoritiesConverter permissions =
        new JwtGrantedAuthoritiesConverter();
    permissions.setAuthoritiesClaimName("permissions");
    permissions.setAuthorityPrefix("PERM_");

    JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();

    converter.setJwtGrantedAuthoritiesConverter(jwt -> {
        List<GrantedAuthority> granted =
            new ArrayList<>(scopes.convert(jwt));
        granted.addAll(permissions.convert(jwt));
        return granted;
    });

    return converter;
}
~~~

Then configure:

~~~java
.oauth2ResourceServer(oauth -> oauth
    .jwt(jwt -> jwt.jwtAuthenticationConverter(combinedConverter())))
~~~

With a valid JWT containing:

~~~json
{
  "scope": "orders:read",
  "permissions": ["orders:approve"]
}
~~~

the result is:

~~~text
SCOPE_orders:read
PERM_orders:approve
~~~

Here `permissions` is a **custom claim**. The Authorization Server and Resource Server must agree on who can be issued it, when, and for which audience. Never take `permissions` from a client-sent request body/header and use it as an authority.

The code snippet relies on Spring Security/JDK classes `JwtGrantedAuthoritiesConverter`, `JwtAuthenticationConverter`, `GrantedAuthority`, `List`, and `ArrayList`; imports are omitted for brevity. In a real application, validate the claim structure guaranteed by the issuer, handle null or mistyped values per contract, and write tests for custom converters.

### 7.4. Do Not Configure Claim Names Blindly

Suppose the issuer actually uses `scp`, yet the development team calls:

~~~java
converter.setAuthoritiesClaimName("scope");
~~~

The converter is forced to read `scope` and may ignore `scp`. Consequently, every endpoint requiring `SCOPE_...` denies requests even though the token is valid and carries scopes in `scp`. Before overriding the claim name, confirm the actual token structure and write tests for both present and missing claims.

If an issuer uses a non-standard scope delimiter, some Spring Security versions provide a delimiter configuration on `JwtGrantedAuthoritiesConverter`. Customize it only when the token contract requires it and the library version supports it; prefer standard OAuth scope output when possible.

## 8. `SCOPE_` with Opaque Access Tokens

A JWT can carry scopes directly in its claims. With an **opaque access token**, the Resource Server typically calls **token introspection** at the Authorization Server to verify that the token is `active` and retrieve metadata, including scopes if present.

Example introspection response:

~~~json
{
  "active": true,
  "client_id": "web-portal",
  "sub": "user-123",
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

In standard Spring Security opaque-token Resource Server configurations, scopes returned by the introspector can be converted into authorities following the same `SCOPE_...` convention. After authentication, `Authentication` is typically `BearerTokenAuthentication` rather than `JwtAuthenticationToken`.

Example Spring Boot configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspector
          client-secret: YOUR_SECRET_FROM_SECURE_CONFIGURATION
~~~

`client-secret` here is an illustrative placeholder; in production you must use a secret manager or environment variables and avoid committing real secrets. To avoid writing secrets in YAML, configure the value via the deployment environment.

Key points to remember:

- `SCOPE_orders:read` is still a **Resource Server-side authority**, whether the scope originates from introspection responses or JWT claims.
- Do not blindly apply `JwtGrantedAuthoritiesConverter` to opaque tokens; if customization is needed, use the appropriate extension point on the introspector/provider.
- An introspection response with `active=true` does not automatically replace audience, issuer, client/tenant, or ownership policies required by the API.
- Caching introspection results can affect how fast token revocation is observed. `SCOPE_` does not govern revocation enforcement.

**JWT and opaque token are access token representations; access token and refresh token are token roles.** Resource Servers use access tokens to protect APIs. Do not accept a **refresh token** or an **OIDC ID token** as an access token simply because a `scope` claim appears in it and you can map `SCOPE_`.

## 9. End-to-End Example: Valid Token but Insufficient Permissions

A company operates two APIs: `orders-api` and `billing-api`. A client receives a JWT:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "employee-17",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

Scenarios:

| Request | Expected outcome | Reason |
|---|---|---|
| `GET /api/orders/42` on `orders-api`; order #42 is within the employee's access scope | May return 200. | Token has the right audience, `SCOPE_orders:read`, and passes ownership checks. |
| `POST /api/orders/42` on `orders-api` | 403. | Missing `SCOPE_orders:write`. |
| `GET /api/orders/99` on `orders-api`; order #99 belongs to another tenant | 403 or 404 depending on policy. | Read scope does not permit viewing another tenant's data. |
| `GET /api/invoices` on `billing-api` | 401 because the token is invalid for this API when checking `aud`. | `SCOPE_orders:read` does not validate the wrong audience. |
| Using an expired JWT or one rejected for wrong issuer/signature | 401. | No valid authentication is created. |
| Using an unexpired but revoked JWT when the API only checks signature/`exp` offline | Risk of still being accepted until expiration. | Requires an appropriate revocation mechanism, independent of `SCOPE_` mapping. |

**HTTP 401** is typically for missing or invalid credentials. **HTTP 403** typically occurs when credentials are authenticated but lack policy permissions. Under the Bearer scheme, responses may include `WWW-Authenticate` with `invalid_token` or `insufficient_scope` as appropriate; actual handler configuration and policy determine response details.

One way to separate the boundaries:

~~~mermaid
flowchart TD
    A[Request with Bearer token] --> B{Token valid? signature, issuer, exp, aud}
    B -->|No| C[401 - Reject authentication]
    B -->|Yes| D[Map scope/scp -> SCOPE_ authorities]
    D --> E[Place Authentication into SecurityContext]
    E --> F{Sufficient authority for action?}
    F -->|No| G[403 - Insufficient authority]
    F -->|Yes| H{Permitted for record/tenant?}
    H -->|No| I[403 or 404 per policy]
    H -->|Yes| J[Execute business logic]
~~~

## 10. Common Mistakes Related to the `SCOPE_` Prefix

### Mistake 1: Checking `hasAuthority("orders:read")` When the Converter Adds `SCOPE_`

The token has `scope=orders:read`; the converter creates `SCOPE_orders:read`, while the rule looks for `orders:read`. The result is typically 403 even though the JWT is valid.

**Fix:** use `hasAuthority("SCOPE_orders:read")` or deliberately change the converter configuration and update all related rules.

### Mistake 2: Writing `hasRole("orders:read")`

`hasRole` uses the `ROLE_` convention and does not automatically convert to `SCOPE_`. This confuses roles with OAuth scopes.

**Fix:** use `hasAuthority("SCOPE_orders:read")` to check scopes, reserving `hasRole` for actual roles if defined by the application.

### Mistake 3: Changing the Prefix in Only One Place

The development team switches the converter prefix from `SCOPE_` to `PERM_`, yet controllers, `@PreAuthorize`, and tests still check `SCOPE_`, resulting in widespread 403s or bypassed rules.

**Fix:** treat the mapping and rules as a single contract; update them in sync and run integration tests.

### Mistake 4: Assuming a Role Claim Automatically Produces `ROLE_ADMIN`

The JWT contains `roles=["ADMIN"]`, yet the default converter usually reads only `scope`/`scp`. The system does not produce `ROLE_ADMIN` as expected.

**Fix:** only add a role converter from a trusted source and valid audience. Never automatically promote `SCOPE_admin` to `ROLE_ADMIN`.

### Mistake 5: Forgetting to Check `aud` Because the Scope Matches

The token has a valid signature and `scope=orders:read`, yet it was issued for another API. If the Resource Server does not check audience, the token is used for the wrong target.

**Fix:** configure an API-specific audience validator; authenticate/validate the token first, authorize second.

### Mistake 6: Believing a Scope Means Permission to View Every Object

`SCOPE_orders:read` does not allow reading orders across all tenants. Skipping specific-resource checks creates **Broken Object Level Authorization (BOLA)** or IDOR vulnerabilities.

**Fix:** use scopes to gate functional capabilities and ownership/tenant policies to gate objects. Deny according to the principle of least privilege.

### Mistake 7: Creating Authorities from an Unverified Token

Base64-decoding a JWT, extracting `scope`, and constructing a `UsernamePasswordAuthenticationToken` with authorities. An attacker can tamper with the scope and grant higher privileges.

**Fix:** let `JwtDecoder`/providers verify the token and required claims; do not substitute a plain JSON decoder for verification.

### Mistake 8: Confusing Access Tokens with ID Tokens or Refresh Tokens

An OIDC ID token is primarily for the client to verify login results; a refresh token is for requesting new tokens. Neither becomes an API access token merely because a scope-like claim appears in it.

**Fix:** accept only tokens of the right type, issuer, audience, purpose, and Resource Server policy.

### Mistake 9: Confusing the Prefix with Replay Protection or Revocation

`SCOPE_` does not make a token single-use; a stolen token that is still valid can continue to be sent. JWTs also do not automatically invalidate upon user logout.

**Fix:** limit token lifetimes, protect credentials, use mTLS/DPoP when appropriate, and enforce revocation checks and refresh-token rotation/reuse detection per system requirements. Prefixing is only an authorization mapping.

### Mistake 10: Enabling Method Security While Bypassing the Actual Call Path

`@PreAuthorize` may not apply during self-invocation within the same bean under standard proxy mode or when executed through an unmanaged layer.

**Fix:** place security boundaries on Spring-managed layers, check both route and method security, and write integration tests over real call paths.

## 11. Testing Scope Mapping and Authorization

Separate **authority logic testing** from **actual token validation testing**.

### 11.1. Unit Testing the Default Converter

For example, with Spring Security, you can construct a `Jwt` in a test to verify mapping:

~~~java
Jwt jwt = Jwt.withTokenValue("fake-jwt-for-test")
    .header("alg", "none")
    .claim("sub", "user-123")
    .claim("scope", "orders:read orders:write")
    .build();

JwtGrantedAuthoritiesConverter converter =
    new JwtGrantedAuthoritiesConverter();

Collection<GrantedAuthority> authorities = converter.convert(jwt);

assertTrue(authorities.contains(
    new SimpleGrantedAuthority("SCOPE_orders:read")));
assertTrue(authorities.contains(
    new SimpleGrantedAuthority("SCOPE_orders:write")));
~~~

A fake token in a converter test is an **unverified** fixture; constructing a `Jwt` like this is suitable for unit-testing mapping, and **does not** prove that a token with `alg=none` would be safely accepted by the Resource Server. In production, the decoder must be configured to accept only trusted algorithms and keys.

### 11.2. Testing Endpoints with Spring Security Test

With MockMvc and `spring-security-test`:

~~~java
mockMvc.perform(get("/api/orders/42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/orders/42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:write"))))
    .andExpect(status().isForbidden());
~~~

This test mocks `Authentication` with authorities, which is suitable for verifying **authorization rules**. The endpoint must have data/ownership fixtures for the success path; the `jwt()` test postprocessor **does not** verify signatures, issuer, audience, expiration, or real revocation mechanisms.

If you want to test the converter in an integration test, configure the `scope` JWT claim through the postprocessor alongside the corresponding converter mechanism or invoke the converter directly; never treat manually supplying a `GrantedAuthority` in a fixture as proof that production mapping works.

### 11.3. Full Token Testing Through the Filter Chain

An integration test suite should prove:

| Scenario | Expectation |
|---|---|
| Validly signed JWT, right `iss`, right `aud`, right scope | Decoder accepts; authentication has `SCOPE_...`; rules allow when object permissions match. |
| Valid scope but `aud` is another API | Authentication rejected (typically 401); no authorities created for the request. |
| JWT with invalid signature, past `exp`, or future `nbf` | Token rejected (typically 401). |
| Valid JWT missing required scope | Authentication succeeds but rules deny (typically 403). |
| JWT uses `scp` instead of `scope` | Converter maps the committed format properly. |
| Token has right scope but lacks ownership | Object policy denies (403/404). |
| Converter prefix changed but rules not updated | Test catches 403; fix the authorization contract consistently. |
| Opaque token introspection `active=false` | No valid authentication granted. |
| Token revoked under mandatory policy | API rejects via the implemented revocation mechanism. |
| Client sends ID token or refresh token instead of access token | API rejects wrong token purpose. |

Generate signed test tokens using test keys and a trusted test issuer/JWKS so requests pass through the real `JwtDecoder`, or use a test server for introspection. Then test authority generation, endpoint protection, scope checks, and business policies. **MockJwt does not replace security integration tests.**

## 12. Scenario Exercises

### Scenario A: 403 Even Though the Token Has the Scope

Token:

~~~json
{
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

Configuration:

~~~java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("orders:read")
~~~

Question: Why might the request return 403 after the token is authenticated? How do you fix it in one line? If you change the converter to an empty prefix as a "fix," what consistency risks arise?

**Hint:** the default converter creates `SCOPE_orders:read`, whereas the rule looks for `orders:read`. Fix the rule to match the actual mapped authority. Changing the prefix is also possible if intentional, but you must update and test the entire policy.

### Scenario B: Token Intended Only for the Catalog API

A client sends a JWT with scope `orders:read` and a valid signature, but `aud=["catalog-api"]`, to `orders-api`. Question: Can the Resource Server rely solely on `SCOPE_orders:read` to grant access? Which component must reject the token?

**Hint:** no. A wrong-audience token must be rejected at the authentication/validator layer before authorities have any weight in authorization decisions.

### Scenario C: Role and Scope Name Collision

A JWT contains:

~~~json
{
  "scope": "admin",
  "roles": ["VIEWER"]
}
~~~

The API is protected by `hasRole("ADMIN")`. Question: Which authority does the default converter produce? Does the call succeed? Should `SCOPE_admin` automatically be converted to `ROLE_ADMIN`?

**Hint:** the default scope converter creates `SCOPE_admin`; `hasRole("ADMIN")` checks `ROLE_ADMIN`. Automatically converting scopes to roles can grant unintended administrative privileges unless it is an audited policy and the claim matches the right context.

## 13. Pre-Deployment Checklist

- **Issuer and token:** Is the access token verified with a trusted algorithm/key, checking `iss`, `exp`/`nbf`, and the API's `aud`?
- **Scope claim:** Does the issuer use `scope` or `scp`, string or list format, with a consistent case-sensitivity policy?
- **Prefix:** Does the converter produce `SCOPE_` or another name? Are filter chain, method security, and tests aligned on the same contract?
- **Roles:** Where do `ROLE_` authorities come from, and are they clearly separated from `SCOPE_`?
- **Authorization:** Are ownership/tenant and per-action rules enforced rather than only API-level scope checks?
- **Token lifecycle:** Are access/refresh/ID tokens distinguished, along with TTL, revocation, theft, and replay risks?
- **Testing:** Do you have converter tests, 401 on invalid tokens, 403 on insufficient permissions, audience checks, and object-level checks?

### Self-Check

1. Why does a JWT containing `scope=orders:read` typically produce `SCOPE_orders:read` rather than `ROLE_orders:read`?
2. How does `hasRole("ADMIN")` differ from `hasAuthority("SCOPE_admin")`?
3. When an issuer uses `scp` instead of `scope`, what can happen if you call `setAuthoritiesClaimName("scope")`?
4. Why must a token with the right scope but wrong audience still be rejected?
5. Why does a test using `with(jwt().authorities(...))` not prove that real JWTs are verified?
6. Which application layers must be checked when changing the prefix from `SCOPE_` to `PERM_`?

**Key takeaway:** `SCOPE_` is **a convention for mapping OAuth scopes to Spring Security `GrantedAuthority` instances**. It makes authorization rules clear, but is meaningful only after the access token has been thoroughly verified and matched to the right audience. Scope does not replace internal roles, data ownership, or token lifecycle/revocation controls.
