# Do Not Grant Permissions from Unverified Claims in Spring Security

## 1. Problem: A Claim Containing Permissions Does Not Mean the Caller Is Authorized

Consider an orders API accepting Bearer access tokens. A client sends a JWT-like string containing:

~~~json
{
  "sub": "user-123",
  "scope": "orders:read orders:write",
  "roles": ["ADMIN"]
}
~~~

If the backend merely Base64-decodes the payload and creates `GrantedAuthority("ROLE_ADMIN")` or `GrantedAuthority("SCOPE_orders:write")`, a sender can craft another string with higher scopes/roles and spoof access rights. **Being able to read a claim does not prove it was issued by a trusted source.**

In Spring Security, the core principle is:

> **Create authorization-grade authorities only from data that has passed complete token verification—right issuer, right audience, right token type, and matching resource policy. Even then, still verify permissions on the specific action and data object.**

This lesson belongs to the **Spring Security authorities** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, covering trust models and token lifecycles, JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OpenID Connect (OIDC), validating claims/scopes/audiences, token revocation, and defending against stolen or replayed tokens.

Examples focus on **Spring Security 6, Spring Boot 3, Java, and Servlet-based OAuth 2.0 Resource Servers**. Certain extension points and token policies may vary by version or Authorization Server; production implementations must align with the issuer's contract.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **parse/decode**, **verify**, and **authorize**.
2. List the checks required before using JWT claims to construct `Authentication` and `GrantedAuthority`.
3. Recognize claims with valid signatures that are **still unsuitable for granting permissions** due to wrong audience, purpose, data source, or semantics.
4. Configure `JwtDecoder`, validators, `JwtAuthenticationConverter`, and `hasAuthority` rules with proper responsibility boundaries.
5. Distinguish JWT verification from opaque token introspection; never use ID tokens or refresh tokens as access tokens.
6. Analyze risks of misgranting permissions via gateway headers, client-supplied data, multi-issuer setups, tenants, and caching.
7. Test token verification, authority mapping, and resource-specific authorization separately.

## 2. Three Distinct Steps: Decode, Verify, and Authorize

| Step | Question | Example | If Skipped |
|---|---|---|---|
| **Decode/parse** | Can the string be parsed into header/payload? | Base64URL-decode a JWT to read `scope`. | Yields only sender-provided data; **no proof of trust**. |
| **Verify/validate** | Was the token issued by an allowed issuer, still valid, and meant for this API? | Check signature, algorithm, key, `iss`, `exp`, `nbf`, `aud`, token purpose, revocation if needed. | Accepts forged tokens, expired tokens, or tokens issued for other services. |
| **Authorize** | Is the authenticated caller permitted to invoke the operation on the specific object? | Check `SCOPE_orders:read` and order owner/tenant. | Callers with valid tokens can read data beyond their grant. |

**JWTs are Base64URL-encoded for transport, not protected by Base64URL.** For signed JWTs (JWS), only the signature alongside key/algorithm rules detects tampering. For encrypted JWTs (JWE) or nested JWTs, the application must use the proper decryption/verification pipeline; never infer trustworthiness merely because JSON parses cleanly.

~~~mermaid
flowchart TD
    A[Receive Bearer token] --> B{Valid format and auth mechanism?}
    B -- No --> U[401: invalid token]
    B -- Yes --> C{Signature / introspection and issuer trusted?}
    C -- No --> U
    C -- Yes --> D{Lifetime, audience, and purpose valid?}
    D -- No --> U
    D -- Yes --> E[Map trusted claims to GrantedAuthority]
    E --> F[Authentication in SecurityContext]
    F --> G{Authority fits action?}
    G -- No --> H[403: insufficient permission]
    G -- Yes --> I{Ownership, tenant, business policy valid?}
    I -- No --> J[403 or 404 per policy]
    I -- Yes --> K[Execute business logic]
~~~

Failures during **authentication** typically require returning 401; missing permissions post-authentication typically return 403. Returning 404 to conceal resource existence is a business policy choice and does not replace permission checks.

## 3. Anti-Pattern Example: Granting Authorities from an Unverified Payload

The snippet below illustrates an **anti-pattern**—do not use in production:

~~~java
// WRONG: illustrative buggy code, never use in real systems.
String token = authorizationHeader.substring("Bearer ".length());
String payload = token.split("\\.")[1];
String json = new String(
    Base64.getUrlDecoder().decode(payload),
    StandardCharsets.UTF_8
);

// Suppose json is parsed and a sender-supplied roles claim is read.
List<GrantedAuthority> granted = List.of(
    new SimpleGrantedAuthority("ROLE_ADMIN")
);
Authentication auth = new UsernamePasswordAuthenticationToken(
    "user-123", null, granted
);
SecurityContextHolder.getContext().setAuthentication(auth);
~~~

This code has no idea whether the token was tampered with, whether its signature is valid, who issued it, which API it targets, or whether it expired. An attacker can craft a payload like `{"roles":["ADMIN"]}` without any grant from the Authorization Server.

**Especially dangerous:** the `UsernamePasswordAuthenticationToken(principal, credentials, authorities)` constructor produces an `Authentication` treated as already authenticated across many pipelines. Placing it into `SecurityContextHolder` from unverified claims grants privileges to untrusted input.

Never use approaches such as:

- `Base64.getUrlDecoder()` followed by manual JSON parsing.
- JWT library methods that read claims **without verifying signatures**.
- Taking `sub`, `scope`, `roles`, or `tenant_id` directly from query strings, request bodies, or headers.
- Parsing `Authorization` with regex and setting `SecurityContextHolder` while bypassing `AuthenticationProvider` and validators.
- Trusting such a JWT merely because the browser "logged in" or an earlier public endpoint succeeded.

You may parse a JWT for **non-sensitive telemetry** or preliminary routing if architecture demands it, provided that result remains strictly **untrusted** until verified. Pre-verification data must never be used to grant authorities or select keys/issuers outside an allowlist.

## 4. What Makes Claims Trustworthy for a Resource Server?

A validly signed JWT is **not enough** to treat every claim as a permission. The Resource Server must establish a clear trust contract with each issuer.

### 4.1. Signature, Keys, and Algorithms Must Be Controlled

- Accept **only allowlisted algorithms** and trusted keys for the issuer; never let the `alg` header dictate an algorithm outside the allowlist.
- Fetch JWKs from a configured/discovered JWKS endpoint for the trusted issuer rather than arbitrarily following `jku` or `x5u` addresses suggested by the token.
- `kid` is merely a hint for selecting a key **within a trusted key set**, not proof that the key or issuer is safe.
- Reject `alg=none` for access tokens requiring signatures; guard against symmetric/asymmetric key confusion when configuring libraries.
- Support key rotation per policy; when caching JWKS, maintain issuer and allowed-algorithm constraints.

**Note:** signature verification proves the token was signed by a trusted key under your configuration; it does not automatically prove every field inside carries authorization semantics for your app.

### 4.2. The Issuer Must Be Accepted

The `iss` claim is meaningful only when checked against Authorization Servers trusted by the Resource Server. A token signed by **issuer B** must not grant **issuer A's** permissions merely because `sub` or `scope` matches.

In multi-issuer systems, maintain per-issuer policies for JWKS, audience, claim mapping, and role semantics. Never accept arbitrary issuers self-asserted by tokens without an explicit allowlist or trust configuration.

### 4.3. Audience Must Match the Target Resource

Suppose an Authorization Server issues a token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["catalog-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

Even with a valid signature and syntactically matching `scope`, **`orders-api` must not accept a token issued for `catalog-api`**. The Resource Server must enforce `aud` per API to prevent cross-resource token substitution.

`scope` cannot fix a wrong `aud`. Creating `SCOPE_orders:read` from a wrong-audience token introduces bugs in code and policy. Reject the token at authentication before authorization runs.

### 4.4. Lifetime, Validity Window, and Revocation State

- `exp` defines expiration time; reject expired tokens beyond allowed clock skew.
- `nbf` defines not-before time; apply bounded clock-skew rules as well.
- `iat` can support token-age policies; never assume a token is allowed if `exp` or system-mandated lifetimes are absent.
- Offline JWT verification does not automatically detect **revoked tokens**; if early revocation is required, implement session versions, denylists, introspection, or equivalent mechanisms.
- Stolen bearer access tokens can be replayed while valid; scope/role prefixes do not stop replay. Protect tokens on clients, use short TTLs, and apply sender-constrained tokens like DPoP/mTLS where appropriate.

### 4.5. Right Token Type and Intended Purpose

OAuth access tokens meant for Resource Servers must be distinguished from:

| Type | Primary Purpose | Usable as API Bearer Access Token? |
|---|---|---|
| **Access token** | Client accesses resources per granted scope/audience. | Yes, after passing proper validation. |
| **Refresh token** | Client requests new access tokens at the AS token endpoint. | No. |
| **OIDC ID token** | Client receives authentication event details for the user. | Not by default; normally not for Resource Servers. |
| **Other business JWTs** | Internal tickets, email verification, password resets, etc. | No, unless under a dedicated, explicit protocol matching purpose. |

If the issuer uses `typ: at+jwt` per the JWT Access Token Profile or a custom `token_use: access` claim, configure matching validation. Not all Authorization Servers use identical field names. What matters is that **the API accepts only tokens of the intended purpose**, never turning arbitrary validly signed tokens into `GrantedAuthority` instances.

### 4.6. Signed Claims Can Still Lack Authority

This is a subtle mistake. An Authorization Server might embed user-editable fields into a JWT such as `display_name`, `nickname`, `department_note`, or client-supplied metadata. These fields **sit inside a signed JWT**, yet are not authoritative sources of truth for roles/permissions.

Before turning `roles`, `permissions`, or `tenant_id` into authorities, answer:

1. Who generates and controls the claim value? Can users edit it themselves?
2. Does the issuer guarantee the claim applies to **the right audience and permission domain**?
3. How is the claim updated or revalidated if user permissions are revoked?
4. Is the claim profile info, or an authoritative decision permitting an action?
5. With multiple tenants/issuers, which namespace does the claim belong to?

A signed claim derived from self-asserted input can still cause **privilege escalation** if treated as an admin-granted role.

## 5. Where Does Spring Security Place the Trust Boundary?

In a Servlet app using Spring Security OAuth 2.0 Resource Server, the standard pipeline is:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant P as AuthenticationManager / JwtAuthenticationProvider
    participant D as JwtDecoder + validators
    participant M as JwtAuthenticationConverter
    participant X as SecurityContextHolder
    participant A as AuthorizationFilter / Method Security
    participant R as Controller / Service

    C->>F: Authorization: Bearer token
    F->>P: Authentication request
    P->>D: Decode + verify signature + validate claims
    alt Invalid token
        D-->>P: JwtException / invalid token
        P-->>F: Authentication failed
        F-->>C: 401
    else Valid token
        D-->>P: Verified Jwt
        P->>M: convert(jwt)
        M-->>P: JwtAuthenticationToken + GrantedAuthorities
        P-->>F: Authenticated Authentication
        F->>X: Store Authentication in SecurityContext
        F->>A: Continue request
        A->>X: Read authorities
        alt Sufficient permissions
            A->>R: Execute, plus business checks
        else Insufficient permissions
            A-->>C: 403
        end
    end
~~~

In the default architecture:

- `JwtDecoder` performs signature verification and configured token validators.
- `JwtAuthenticationProvider` invokes `JwtAuthenticationConverter` only after the decoder returns a valid `Jwt`.
- `JwtGrantedAuthoritiesConverter` typically maps `scope` or `scp` from the verified JWT into `SCOPE_`-prefixed authorities.
- `JwtAuthenticationToken` is placed in `SecurityContext` for the current request; method security and controllers rely on those authorities.
- When the request ends, the security context is cleared per lifecycle; never treat it as a global variable or cache authentication across subsequent requests.

**Core rule:** Converters only map permissions; **converters are not responsible for making tokens trustworthy**. Ensure decoders and validators are configured before using converter output.

## 6. Resource Server Configuration Example: Validate First, Map Second

Suppose `orders-api` trusts one issuer and accepts only JWT access tokens with audience `orders-api`.

### 6.1. Filter Chain Configuration

~~~java
@Configuration
@EnableMethodSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .csrf(csrf -> csrf.disable())
            .sessionManagement(sm -> sm
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

This example assumes the API authenticates solely via **Bearer tokens in headers**, not browser-attached cookies/sessions. That is why CSRF is disabled in the sample; in apps using cookies or credentials auto-attached by browsers, configure CSRF defenses appropriately rather than copying `csrf.disable()`.

`SessionCreationPolicy.STATELESS` does not mean requests lack a `SecurityContext`; the context exists throughout request processing. It indicates the API does not use HTTP sessions to remember authentication across subsequent requests.

### 6.2. JWT Decoder Combining Issuer, Audience, and Expiration

~~~java
@Bean
JwtDecoder jwtDecoder() {
    // These three values must come from controlled deployment config.
    String trustedIssuer = "https://auth.example.test";
    String trustedJwkSetUri = "https://auth.example.test/oauth2/jwks";
    String requiredAudience = "orders-api";

    NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri(trustedJwkSetUri)
        .jwsAlgorithm(SignatureAlgorithm.RS256)
        .build();

    // Standard checks, including issuer and token timestamp constraints.
    OAuth2TokenValidator<Jwt> defaults =
        JwtValidators.createDefaultWithIssuer(trustedIssuer);

    OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
        List<String> audiences = jwt.getAudience();
        if (audiences != null && audiences.contains(requiredAudience)) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error(
                "invalid_token",
                "Audience not accepted by orders-api",
                null));
    };

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            defaults, audienceValidator));

    return decoder;
}
~~~

Imports omitted: `JwtDecoder`, `NimbusJwtDecoder`, `SignatureAlgorithm`, `Jwt`, `JwtValidators`, `OAuth2TokenValidator`, `OAuth2TokenValidatorResult`, `DelegatingOAuth2TokenValidator`, `OAuth2Error`, and Spring `@Bean`.

In production, replace example strings with trusted environment configuration; use the JWKS URI belonging to the verified issuer, contract-aligned algorithms, and proper key rotation. If the issuer allows multiple algorithms, allowlist only **agreed and evaluated** algorithms. Never read an arbitrary JWKS URI from `jku` inside a JWT or from client requests.

`JwtValidators.createDefaultWithIssuer` combines standard checks and issuer validation. The audience validator is **composed** with those checks; do not accidentally overwrite the entire default validator with only an audience check. This example also rejects tokens lacking a matching audience. If system contract **mandates** `exp`, `nbf`, token type, `token_use`, `client_id`/`azp`, `jti`, or revocation checks, add explicit validators for those mandatory conditions before treating tokens as trusted; never assume default validators mandate every claim's presence.

### 6.3. Use Only Authorities Created by the Authentication Pipeline

~~~java
@RestController
@RequestMapping("/api")
public class OrderController {

    @GetMapping("/orders")
    public List<OrderSummary> listOrders(
            JwtAuthenticationToken authentication) {

        // authentication was created by Spring Security in an authenticated request.
        String subject = authentication.getToken().getSubject();

        boolean canRead = authentication.getAuthorities().stream()
            .anyMatch(a ->
                "SCOPE_orders:read".equals(a.getAuthority()));

        if (!canRead) {
            throw new AccessDeniedException("Insufficient scope");
        }

        // Return only orders this subject is permitted to see.
        return orderService.findVisibleOrders(subject);
    }
}
~~~

Illustrative code; `orderService` and `OrderSummary` are app-defined business components to inject accordingly. In real APIs, permissions are usually checked at filter chain, method security, and policy services per architecture to avoid duplication; checking inside the controller illustrates that data must come from `JwtAuthenticationToken`, **not from self-asserted headers**.

If the Resource Server supports multiple issuers, never treat `sub` alone as globally unique; subject models generally require namespacing by `(issuer, subject)`. More importantly, `findVisibleOrders` must enforce ownership/tenant checks at the data layer for the normalized actor.

## 7. Custom Role Converter: Valid Signatures Still Require Correct Semantics

Spring Security JWT Resource Server typically converts `scope`/`scp` into `SCOPE_...`. Claims like `roles` or `permissions` do not automatically become `ROLE_...` or `PERM_...`. To map custom roles, you must know **the role issuance source and claim governance**.

Suppose the contract with the Authorization Server specifies:

- The trusted issuer emits JWTs for `orders-api` and does not let users/clients edit `app_roles`.
- `app_roles` are roles **specific to orders-api** and may only be `SUPPORT` or `OPS`.
- Values outside the allowlist must never receive administrative authorities.
- If a role is revoked, TTL/revocation mechanisms match the required assurance level.

You can define a converter:

~~~java
@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter scopes =
        new JwtGrantedAuthoritiesConverter();

    JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();

    converter.setJwtGrantedAuthoritiesConverter(jwt -> {
        Set<GrantedAuthority> granted =
            new HashSet<>(scopes.convert(jwt));

        Object rawRoles = jwt.getClaims().get("app_roles");

        if (rawRoles instanceof Collection<?> roles) {
            for (Object role : roles) {
                if ("SUPPORT".equals(role) || "OPS".equals(role)) {
                    granted.add(new SimpleGrantedAuthority(
                        "ROLE_" + role));
                }
            }
        }

        return granted;
    });

    return converter;
}
~~~

And in the JWT configuration replace the default line with:

~~~java
.oauth2ResourceServer(oauth -> oauth
    .jwt(jwt -> jwt
        .jwtAuthenticationConverter(jwtAuthenticationConverter())))
~~~

Relevant imports are `JwtAuthenticationConverter`, `JwtGrantedAuthoritiesConverter`, `GrantedAuthority`, `SimpleGrantedAuthority`, `Set`, `HashSet`, and `Collection`. This pattern maps **after the decoder validates the JWT**; it is not a signature verifier.

**Prerequisite:** the `app_roles` claim must genuinely be governed by the issuer and defined for this audience. If users can edit a profile field named `app_roles` and the Authorization Server signs it into the JWT, the converter above still creates `ROLE_SUPPORT`/`ROLE_OPS` from self-asserted data. In that case, fix the **claim issuance source**, role management policy, or fetch permissions from another trusted system rather than merely adding an allowlist.

In multi-issuer setups, separate converters and policies per issuer/tenant or build a normalized actor; never apply a role claim from issuer A to issuer B without an explicit trust mapping.

### Casing and Role Namespace Concerns

`hasRole("SUPPORT")` checks `ROLE_SUPPORT` under standard conventions. Meanwhile `hasAuthority("SCOPE_orders:read")` checks the exact scope authority. Never automatically treat `SCOPE_admin` as `ROLE_ADMIN`. Both permission sources have different semantics.

Holding an `ADMIN` role in a finance app does not make it usable in an orders app. Tokens must match the audience and map only roles recognized inside this Resource Server.

## 8. Opaque Access Tokens: Do Not Misread Introspection Results

With opaque tokens, the Resource Server does not decode JWT claims. Instead, it sends the token to the Authorization Server's **trusted introspection endpoint** and receives metadata per RFC 7662 or system contract.

Illustrative response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "web-portal",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

In Spring Security, `OpaqueTokenIntrospector` and its provider validate token/metadata to create `BearerTokenAuthentication`, and scopes are typically converted to `SCOPE_...`. However, do not treat `active=true` as sufficient proof for every application:

- Call only the **configured trusted introspection endpoint** over TLS with proper client authentication.
- Ensure responses come from the trusted Authorization Server, never accepting client-supplied "introspection" JSON.
- Verify the token matches the right API, client/purpose/issuer, and audience per contract. Introspection responses do not always include every claim, so define clear policies; reject when mandatory conditions are missing.
- Size introspection caches against revocation-detection requirements. Caching too long lets revoked tokens keep working until cache expiry.
- Never map arbitrary metadata into admin roles if that source lacks permission-governance authority.

JWT and opaque tokens are **access token representations**. Regardless of format, the Resource Server uses only verified data with proper semantics to create authorities.

## 9. Spoofed Claim Sources and Identity Propagation via Gateways

An API gateway can validate tokens and forward user/role details to backends via headers. This architecture is valid **only when the backend can trust the gateway and the channel is protected**.

Example direct request from the Internet:

~~~http
GET /api/orders/42 HTTP/1.1
Host: orders.internal.example
X-User-Id: admin
X-User-Roles: ADMIN
X-Authenticated-Scope: orders:write
~~~

These headers are merely HTTP data any client can send. **The backend must never turn `X-User-Roles: ADMIN` into `ROLE_ADMIN` unless the gateway/proxy authenticated it over a trusted transmission boundary.**

Requirements when choosing a gateway-authentication model:

1. Block external clients from reaching the backend directly on interfaces that trust internal headers.
2. Have the gateway strip all incoming identity/permission headers from the Internet, then populate fresh headers after verifying the token.
3. Protect the gateway → backend channel (e.g., mTLS, network policy, workload identity) and verify only the gateway can send trusted info.
4. Bind user, tenant, issuer, and scope to the actual request; never accept a caller-asserted "authenticated" header.
5. Specify exactly what the backend delegates to the gateway while still enforcing business policies/ownership.
6. If revocation is required, define where checks happen and maximum cache lag.

An alternative is **having the backend verify Bearer tokens directly** with Spring Security Resource Server, reducing reliance on custom identity headers. Whichever approach is chosen, avoid mixing two permission sources with unclear trust levels.

### When the Authorization Server Accepts Client Data

An issuer may sign a JWT containing metadata previously supplied by a user or client. The signature protects **the JWT's integrity**, not whether that metadata was vetted by an administrator. For example:

- A free-form `preferred_username` claim should not act as a role key.
- A `tenant_id` claim alone is not sufficient to allow reading every record in that tenant.
- A `groups` claim synced from an unverified source does not automatically become `ROLE_ADMIN`.
- A granted `scope` claim must also be checked for issuance to **the right client, right audience, and consent/policy**.

Define the **source of truth for permissions**: the Authorization Server, a governed entitlement service, or a policy engine; trace how data enters claims before allowing a converter to consume it.

## 10. Attack Scenarios and Lessons

| Scenario | Weakness | Mitigation |
|---|---|---|
| Tampering JWT payload from `scope=read` to `scope=admin` | Backend only parses token. | Mandate signature and validator checks before creating authentication. |
| Sending JWT with `alg=none` or unexpected algorithm | Library/config blindly trusts algorithm header. | Allowlist algorithms and keys from trusted issuers. |
| Pointing `jku` to attacker's JWKS | Backend fetches keys from token-suggested URL. | Use JWKS solely from configured trusted issuers/allowlist. |
| Validly signed token with `aud` for another API | Missing audience check. | Enforce `aud` in decoder/introspector before authorization. |
| Using ID token instead of access token | Token type/purpose confusion. | Enforce token type/purpose/audience per issuer contract. |
| Signed `roles=ADMIN` claim originating from user-editable profile | Trusting wrong claim provenance semantics. | Derive roles from governed permission sources with policy-driven mapping. |
| Gateway forwards client-supplied `X-User-Roles` | Header spoofing. | Strip/overwrite headers, authenticate gateway, isolate backend path. |
| Issuer B token shares `sub` with Issuer A | Identity namespace mix-up. | Map issuer + subject; enforce per-issuer trust policies. |
| `SCOPE_orders:read` token accesses another tenant's order | Missing business ownership check. | Enforce object, tenant, and live-data authorization. |
| Revoked JWT still has future `exp` | Offline-only validation. | Design revocation/TTL, session versions, or introspection. |
| Same Bearer token copied and replayed | No sender binding, loose storage. | Protect credentials, short TTLs, sender-constrained tokens where appropriate. |
| Mocked-authority tests treated as signature tests | Tests bypass decoder. | Separate unit authorization tests from integration token-verification tests. |

## 11. Testing Trust Boundaries Properly

### 11.1. Converter Tests Verify **Mapping**, Not Signatures

~~~java
Jwt jwt = Jwt.withTokenValue("fixture-only")
    .header("alg", "RS256")
    .claim("sub", "user-123")
    .claim("scope", "orders:read")
    .build();

JwtGrantedAuthoritiesConverter converter =
    new JwtGrantedAuthoritiesConverter();

Collection<GrantedAuthority> authorities = converter.convert(jwt);

assertTrue(authorities.contains(
    new SimpleGrantedAuthority("SCOPE_orders:read")));
~~~

A manually constructed `Jwt` object **has not passed verification**. Getting `SCOPE_orders:read` from a converter unit test does not prove a network token with `scope=orders:read` was authenticated. It proves only the string-to-authority conversion logic.

### 11.2. MockMvc `jwt()` Tests Do Not Prove the Decoder Either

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

This example relies on fixtures returning success when permissions and ownership match; build appropriate repository/service stubs. `jwt()` from Spring Security Test injects mock authentication into the test, **bypassing signature/issuer/audience verification**. It is suitable for testing authorization rules, not sufficient to prove safe token validation.

### 11.3. Integration Tests with a Real Decoder

Tests need a controlled test issuer/JWKS, genuinely test-signed tokens, and requests flowing through the filter chain. Test:

| Test Case | Expected Outcome |
| --- | --- |
| JWT with valid signature, issuer, lifetime, audience, and scope | Valid authentication; scopes mapped properly; API checks ownership. |
| Base64URL-decodable yet invalid signature | 401; no authentication created for granting permissions. |
| Wrong or disallowed `alg` header | 401. |
| `jku` header pointing to attacker-controlled endpoint | Backend does not fetch arbitrary keys; rejects token failing trusted keys. |
| JWT from another issuer with same `sub` | 401 if issuer untrusted; if multi-issuer, policies stay partitioned. |
| Valid signature yet `aud=catalog-api` | 401 at `orders-api`. |
| Expired JWT or before `nbf` | 401 per configured clock skew. |
| ID token or refresh token sent to Resource Server | Rejected per token purpose/type policy. |
| Valid JWT lacking `SCOPE_orders:read` | 403 on endpoint requiring that scope. |
| JWT has scope yet order belongs to another user | 403 or 404 per policy. |
| Valid JWT carrying `app_roles` from untrusted source | Does not create admin authority; test claim provenance checks. |
| Revoked access token | Outcome matches revocation guarantees (immediate or TTL-bounded). |
| Opaque token introspection returns `active=false` | No authentication granted. |
| `X-User-Roles: ADMIN` sent directly by client | Ignored/rejected per trust boundary; creates no role. |

If claim-based role granting depends on another entitlement service, test both the data source and synchronization timing. Never mock a role as already present and conclude the **granting path** is secure.

## 12. Fail-Closed Rules and Error Handling

A secure system must define behavior when mandatory conditions are missing:

- No matching verification key or JWKS endpoint unreachable as required: **never fall back to accepting unsigned payloads**.
- Missing `aud` in JWT when policy mandates audience: **reject the token**; never accept implicitly because `scope` is present.
- Mistyped `roles` claim, out-of-allowlist value, or disallowed issuer: **grant no roles**; reject the entire token if contract requires.
- Introspection network error: never assume `active=true`.
- Expired or revoked token: never retain an old `SecurityContext` to skip authenticating new requests.
- Converter finds no scopes: return empty authorities per contract or reject if scopes are required; never add broad default permissions.
- Authorization check hits policy-store error: deny sensitive operations per policy rather than defaulting to "allow".

### Error Responses and Log Data

When a token is invalid, APIs typically return **401** and may include an appropriate `WWW-Authenticate: Bearer`. When authenticated yet lacking scope/permission, return **403** per policy. Never disclose raw tokens, keys, bearer credentials, or sensitive data in exceptions/logs. Log correlation IDs, error categories, and normalized issuer/subject following data-protection rules to aid investigation.

**Denials must be consistent:** if `SecurityContext` holds no valid authentication, controllers/services must have no "fallback" reading a user ID directly from the request and continuing.

## 13. Scenario Exercises

### Scenario A: JWT with Valid Signature Yet Wrong Audience

A client's token contains:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "staff-21",
  "aud": ["catalog-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

`orders-api` trusts the same issuer and JWKS yet forgot audience validation. The Resource Server creates `SCOPE_orders:read` and returns order data.

**Question:** Why is this a bug despite a valid signature? Should it be fixed in the decoder or by adding `hasAuthority`? Should wrong-audience tokens return 401 or 403?

**Solution:** The token was issued for `catalog-api`, so `orders-api` must reject it at **authentication** via `aud` validation (typically 401). `hasAuthority` only checks scopes post-authentication and cannot fix a token used against the wrong target.

### Scenario B: Signed Role Editable by the User

The Authorization Server syncs a `roles` claim from a profile page where users can type arbitrary values. The JWT is properly signed with the right audience. The API maps `roles=["ADMIN"]` to `ROLE_ADMIN`.

**Question:** Is the signature enough to trust this role? Where must the fix happen?

**Solution:** No. A signature proves **the issuer signed it**, not that the claim reflects an authorization decision. Fix the claim-issuance pipeline to source roles from a trusted governance store, restrict edit permissions, and enforce matching mapping at the Resource Server.

### Scenario C: Gateway Trusts Headers from the Internet

A request sends `X-Authenticated-User: ceo` and `X-Authenticated-Roles: ADMIN` directly to the backend. The app constructs an `Authentication` with `ROLE_ADMIN` without validating a token.

**Question:** What conditions must hold if the backend wants to trust identity data from a gateway? When those conditions are absent, what must be done?

**Solution:** The gateway must validate credentials, strip client-supplied headers, emit trusted headers itself, and use a protected network/identity channel to the backend; the backend must block direct access or authenticate the source. Without this boundary, ignore headers and validate tokens directly at the Resource Server.

### Scenario D: Token Stolen After Being Verified

An unexpired JWT access token is copied. The token still has a valid signature, audience, and scope, yet the owner has logged out.

**Question:** Do signature checks and `SCOPE_` automatically invalidate the old token? What options reduce the risk?

**Solution:** No. Enforce short TTLs, secure token storage/handling, sender binding where appropriate, and revocation/denylist/session-version/introspection checks when early invalidation is needed.

## 14. Implementation Checklist

- [ ] Access tokens are extracted from valid Bearer locations, never taking identity/roles from arbitrary headers.
- [ ] JWTs undergo signature verification using allowlisted algorithms/keys and trusted issuers.
- [ ] Validators check `iss`, lifetime, `aud`, token type/purpose, and mandatory custom conditions.
- [ ] Opaque tokens are introspected at a trusted Authorization Server; `active`, audience, and semantics follow contract.
- [ ] `GrantedAuthority` is created solely from post-verification claims/attributes with **valid authorization semantics**.
- [ ] Scopes `SCOPE_...`, roles `ROLE_...`, and application permissions have clear namespaces and issuance sources.
- [ ] User profiles or client-supplied inputs cannot become admin roles merely by being packaged into a JWT.
- [ ] `SecurityContext` is populated and cleared by Spring Security; never build authenticated tokens from unverified claims.
- [ ] Endpoint/method security rules check scope/role; services verify permissions on **specific objects and tenants**.
- [ ] TTL, revocation, and token-replay defenses match security requirements.
- [ ] Converter unit tests, decoder/filter-chain integration tests, audience, issuer, token type, and ownership tests all exist.
- [ ] Gateway channels and internal identity headers have verifiable trust boundaries.

### Self-Check Questions

1. Why is `Base64URL decoding` a JWT not JWT verification?
2. A JWT has a valid signature from Issuer A yet carries an audience meant for API B: can API C use its scope as permissions?
3. Why might a signed `roles=ADMIN` claim still be untrustworthy?
4. Does `JwtGrantedAuthoritiesConverter` verify JWT signatures automatically?
5. Distinguish a 401 due to an invalid token from a 403 due to an authenticated token lacking an authority.
6. Why is `jwt()` in Spring Security Test insufficient to prove the system rejects forged tokens?
7. Why does a valid scope not prove the user owns the requested order?
8. When opaque introspection returns `active=true` without a required audience, how should the API respond?

**Key takeaway:** **Never grant permissions from unverified claims.** Even after verifying signatures, validate issuer, audience, intended purpose, lifetime, and per-claim semantics before mapping to `GrantedAuthority`. Then enforce permissions on the specific action, user, tenant, and actual resource; use dedicated revocation/anti-replay mechanisms for the token lifecycle.
