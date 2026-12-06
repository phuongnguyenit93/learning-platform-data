# Validating JWT Signature, Algorithm, Issuer, Audience, and Expiration

## 1. A Syntactically Valid JWT Is Not Automatically Allowed to Access an API

An e-commerce application has an **Orders API** receiving access tokens issued by an identity system. Clients call **GET /orders/{id}** with an **Authorization: Bearer ...** header. The API reads the JSON payload inside the JWT:

~~~json
{
  "iss": "https://auth.example.test/realms/shop",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iat": 1794981600,
  "nbf": 1794981600,
  "exp": 1794982500,
  "scope": "orders.read",
  "tenant_id": "shop-7"
}
~~~

These values are **illustrative data**, not a signed token. Simply seeing **sub, scope, tenant_id** is not enough to conclude the request is authenticated. An attacker could forge a JWT string with the same payload, substitute the audience of a token issued for another API, send an expired token, or force the server to use an unexpected algorithm.

To trust a JWT, the **resource server** must validate a chain of conditions: **signature and allowed algorithm; key belonging to a trusted issuer; matching issuer; audience targeting the current API; active validity window**. Only then does the server check **scopes and permissions on the specific resource**. Checking only the signature while skipping audience or issuer still leaves a **token substitution** vulnerability.

This lesson belongs to module **INTEGRATION_API_REST**: connecting Bearer authentication, HTTP 401/403, Spring Security, resource authorization, and testing. **Do not write your own JWT verifier**.

### Learning Outcomes

You will be able to:

1. Explain JWT/JWS, the **alg, kid, iss, aud, exp, nbf, iat** fields, and their limitations.
2. Design an **algorithm allowlist**, select keys for the right issuer, and protect the JWKS endpoint.
3. Distinguish **signature verification, claim validation, authentication, and authorization**.
4. Configure **NimbusJwtDecoder / Spring Security Resource Server** with issuer, audience, and timestamps.
5. Return appropriate HTTP **401/403** responses without leaking tokens, keys, or user info.
6. Test forged signatures, wrong audience/issuer, expired, not-yet-valid, missing permissions, and key rotation.

## 2. What Is Inside a JWT and What Must Not Be Trusted?

A compact JWS JWT typically has three Base64url segments joined by dots:

~~~text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
~~~

Example header before encoding:

~~~json
{"typ":"JWT","alg":"RS256","kid":"orders-key-2026-11"}
~~~

- **header** carries the algorithm and suggested key ID for verification.
- **payload** holds claims. With standard JWS, they are **not encrypted**; anyone possessing the token can decode and view them.
- **signature** protects header/payload integrity under a trusted key **after** the system checks the signature using an allowed algorithm.

JWT also has an encrypted JWE form, so **do not assume every JWT is encrypted—nor that any JWT is encrypted by default**. For a REST API accepting JWS access tokens, never treat Base64url-decoding into JSON as authentication. **Never put passwords, card details, internal secrets, or unnecessary PII in claims**.

### 2.1. The Header Is Controlled by the Sender Before Verification

An adversary can modify the header to:

~~~json
{"alg":"none","kid":"some-key"}
~~~

or try changing **RS256** to **HS256**. If the server blindly trusts the token's **alg** value to pick the algorithm or misinterprets key material of the wrong type, **algorithm/key confusion** occurs.

**Rule:** Configure **accepted algorithms** on the resource server; never let the token choose outside the allowlist. A system designed only for **RS256** must reject **none, HS256, ES256**, and any other variant unless intentionally enabled. **HS256** is not inherently "forbidden" everywhere, but it requires a high-quality shared secret and a different distribution/secrecy model than RSA public-key verification; never mix the two models.

### 2.2. `kid` Is a Key Lookup Hint, Not Proof of Trust

**kid** helps locate the matching key in a set pre-configured on the system or fetched from a trusted **JWKS**. It is not a URL, not permission to switch issuers, and does not verify the signature by itself. Never concatenate **kid** into filesystem paths, SQL queries, or arbitrary URLs/network lookups.

A token containing **jku, x5u**, or other headers hinting where to fetch keys over the network is **untrusted input**. Never perform HTTP requests to URLs embedded in a JWT to obtain verification keys; that opens **SSRF and attacker-controlled key** risks. The JWKS endpoint must come from **trusted issuer discovery or fixed configuration**, with TLS and proper network policies.

### 2.3. A Valid Signature Does Not Prove the Token Is Meant for This API

Suppose the same identity provider signs tokens for both **orders-api** and **billing-api**. If Orders API only verifies the signature with the provider's public key and skips **aud**, it could wrongly accept a token issued for Billing API. Likewise, multiple tenants/realms may use distinct issuers; using the wrong key or accepting an issuer outside the allowlist breaks trust boundaries.

A valid signature answers: "the payload was signed with the matching key and has not been altered." It **does not answer**: "is this issuer trusted for this API?", "is the token still unexpired?", or "does the token have permission to read this order?"

## 3. Conditions a JWT Must Satisfy Before Creating an `Authentication`

| Condition | Required Check Under Example Contract | Risk If Skipped |
|---|---|---|
| **alg and signature** | RS256 only; signature matches trusted public key | Forged tokens, altered payloads, algorithm confusion |
| **issuer (iss)** | Matches the configured issuer **exactly** | Accepting tokens from unauthorized systems/realms |
| **audience (aud)** | Contains configured identifier **orders-api** | Accepting tokens issued for another API |
| **expiration (exp)** | Required; current time has not passed exp (within approved clock skew) | Expired tokens remain usable |
| **not before (nbf)** | If present, not used before nbf | Not-yet-valid tokens get accepted |
| **issued at (iat)** | If present, reasonable per clock/skew; policy may bound token age | Anomalous or overly old tokens |
| **token profile/type** | Access token matches the profile supported by the resource server | Confusing ID tokens or other token types for access tokens |
| **scope/roles/permissions** | Sufficient permissions for endpoint and target data | Authenticated users exceed authorized privileges |

### 3.1. `iss` and `aud`: Intentional Exact Matching

**iss** is usually an issuer URI, e.g., **https://auth.example.test/realms/shop**; the API must compare against the **configured value**, never accepting every URI sharing a hostname or prefix. Differences in realm/path/trailing slash can be contractually significant. **Never guess the issuer from an unverified claim and fetch JWKS from it**.

**aud** may be a string or a list of strings per RFC 7519; Spring Security typically exposes the audience list via **Jwt.getAudience()**. Perform **exact element matching**, never substring matching that confuses **orders-api** with **orders-api-dev** or **not-orders-api**. A token with the right audience but **insufficient scope** is still rejected by authorization.

### 3.2. `exp`, `nbf`, and `iat` Have Different Meanings

- **exp:** token expires at/after this time. In JWT, NumericDate is seconds since epoch, **not milliseconds**. APIs should **require exp** for access tokens per policy.
- **nbf:** earliest time the token is valid. Tokens from further in the future than allowed skew must be rejected.
- **iat:** time issued; **does not replace exp**, and an older iat does not expire a token by itself unless a max-age policy is enforced.

Clocks between the identity provider and API may drift slightly. Validators can allow a **leeway of a few tens of seconds** per policy; do not widen skew excessively to "fix" clock drift, as it extends acceptance of expired/not-yet-valid tokens. Synchronize system clocks and test **exact boundary values**.

### 3.3. An Access Token Is Not an ID Token

In OpenID Connect, an **ID token** is primarily proof of login for the **OIDC client**; an **OAuth2 access token** is for calling resource APIs. An ID token validly signed by the issuer must not be accepted as an access token by Orders API. The resource server must validate **audience, type/profile, and access-token policies**; when using **RFC 9068 JWT Access Token Profile**, check header **typ: at+jwt** or the profile's equivalent.

**Do not force typ: at+jwt** onto every system if your authorization server uses another profile: verify the real token contract to avoid being either too loose or rejecting valid tokens unexpectedly. When adopting **at+jwt**, configure **token type validation** on the decoder for your Spring Security version rather than checking only aud/scope. The Spring example below illustrates tokens with header **typ: JWT** under default decoder settings. **Opaque tokens** are not JWTs; use introspection when contracted.

## 4. JWT Verification and HTTP Authentication Flow

~~~mermaid
flowchart TD
    A[HTTPS request + Authorization Bearer] --> B[Extract token]
    B --> C[Bounded structural decode]
    C --> D[Fixed issuer + alg allowlist + trusted JWKS]
    D --> E{Valid JWS signature?}
    E -->|No| X[401 invalid_token]
    E -->|Yes| F{Valid iss, aud, exp, nbf, profile?}
    F -->|No| X
    F -->|Yes| G[Authenticated principal + authorities]
    G --> H{Scope and resource permission?}
    H -->|No| Y[403 / or hiding 404]
    H -->|Yes| I[Controller/Service processing]
~~~

**This is a logical flow**, not a guarantee that every framework checks steps in this exact physical order. Authentication, authorization, and application business checks may run across different filters/layers.

### 4.1. HTTP Bearer Example

~~~http
GET /orders/ord-101 HTTP/1.1
Host: api.example.test
Authorization: Bearer <signed-access-token>
Accept: application/json
~~~

When the token has a tampered signature, is expired, or has wrong issuer/audience:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

When the token is valid but lacks **orders.read**:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
~~~

Under **RFC 6750**, **WWW-Authenticate** carries the Bearer challenge/error as appropriate. If no token was sent, the challenge may simply be **Bearer** without a detailed error. Not every 401/403 requires the exact same JSON body, and never expose sensitive technical details like internal key IDs, raw tokens, or stack traces. Where resource-level authorization must **hide existence**, the API may return **404** under a consistent policy.

**Do not confuse authentication with authorization:** a validly signed token with matching audience authenticates a principal, yet **orders.read** still does not grant access to **another tenant's order**. Resource/owner/tenant permissions must be enforced in the service or dedicated policy layer even when the filter already requires scopes.

## 5. Spring Security Resource Server: Configuring a Decoder That Validates the Whole JWT

Examples use **Java 17+, Spring Boot 3, Spring Security 6** with **spring-boot-starter-security** and **spring-boot-starter-oauth2-resource-server** (plus matching JWT/JOSE support). Orders API trusts only a fixed issuer and **RS256**, requiring audience **orders-api** and claim **exp**. URLs/values are placeholders; production must load them from protected configuration, never from requests.

~~~java
import java.util.List;
import java.util.Objects;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class ApiSecurityConfig {
    private static final String ISSUER =
        "https://auth.example.test/realms/shop";
    private static final String AUDIENCE = "orders-api";

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {
        http
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/actuator/health")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withIssuerLocation(ISSUER)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> requiredAudience =
            new JwtClaimValidator<List<String>>(
                JwtClaimNames.AUD,
                audiences -> audiences != null &&
                    audiences.contains(AUDIENCE));

        OAuth2TokenValidator<Jwt> requiredExpiration =
            new JwtClaimValidator<>(
                JwtClaimNames.EXP, Objects::nonNull);

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTime, requiredAudience, requiredExpiration));
        return decoder;
    }
}
~~~

**What this code protects:**

1. **NimbusJwtDecoder** selects keys and verifies JWS signatures against **trusted issuer metadata/JWKS**, accepting only **RS256** as configured. If no key matches or the signature fails, no authenticated principal is created.
2. **JwtValidators.createDefaultWithIssuer** validates the issuer and Spring Security's default timestamp rules, specifically **exp/nbf when present**. The custom validator makes **exp** mandatory even if a token omits that claim.
3. **audience** checks for the exact element **orders-api**. A valid token containing only **billing-api** is rejected.
4. **SecurityFilterChain** requires **orders.read/orders.write** by HTTP method. By default, Spring Security maps **scope/scp** into authorities prefixed with **SCOPE_**; verify how your Authorization Server formats scopes.
5. **@EnableMethodSecurity** enables service-level authorization via **@PreAuthorize** when needed, though it does not replace business-layer tenant/owner checks.

**Configuration notes:** **withIssuerLocation** uses metadata discovery of the configured issuer to locate the JWK Set URI; the runtime environment must reach that endpoint under TLS/egress policy. If discovery is unavailable or you want startup decoupled from metadata discovery, configure a **trusted managed JWKS URI** and still wire issuer/audience/time validators explicitly. **Never pick a JWKS URI from an unverified iss or jku per request**.

**About CSRF:** the example uses Bearer headers with stateless sessions; if deploying an API that truly uses no cookies/sessions to authenticate, CSRF may be disabled on that specific chain after review. **STATELESS does not replace CSRF analysis** if other endpoints in the system still support cookies or browser sessions. Never disable CSRF application-wide just because JWT was added to one API group.

### 5.1. Stricter Time Policies per Token Contract

Default validators may allow finite **clock skew**. If product policy requires otherwise, configure **JwtTimestampValidator** with an approved duration and test boundary values; never widen skew arbitrarily. To reject **iat too far in the future**, cap issuance age, or bound **exp - iat**, write a custom validator with clear error codes, compute in `Instant`, and avoid breaking valid tokens due to seconds-vs-milliseconds confusion.

An example business rule might be: **exp required, iat required, exp > iat, max lifetime 15 minutes**. That is a specific access-token policy, **not a default of all RFC 7519 JWTs**. Enforce it only when the Authorization Server actually commits to issuing tokens with that structure.

### 5.2. Request Tokens Are Bearer Secrets, Not Passwords

~~~http
GET /orders/ord-101 HTTP/1.1
Authorization: Bearer <valid-jwt-access-token>
Accept: application/json
~~~

Never accept JWTs via query parameters like **?access_token=...** or log raw Authorization headers: URLs enter browser history, proxies, and analytics. The API must enforce **HTTPS** at the public edge and verify TLS to the issuer/JWKS as well—never run unencrypted HTTP in production.

## 6. From Verified Token to Per-Resource Authorization

Once decoded successfully, Spring Security stores a **JwtAuthenticationToken** in the SecurityContext. Controllers can read the verified JWT via **@AuthenticationPrincipal**, yet **claims must be treated purely as issuer-asserted data for this token**, not automatic access to every object.

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

record OrderView(String id, String state, long totalAmount) {}

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {

        String subject = jwt.getSubject();
        String tenant = jwt.getClaimAsString("tenant_id");
        OrderView order =
            orders.getVisibleTo(id, subject, tenant);

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(order);
    }
}
~~~

**OrderService** is a placeholder abstraction. It must check **which tenant owns the order, what membership/role the subject currently holds, whether read permission is still active**, and return only allowed fields. A `tenant_id` in an access token does not supersede domain rules if membership can be revoked before token expiry. In multi-tenant-source APIs, verify that issuer, subject, tenant, and service policy share a consistent trust model.

### 6.1. Scope and Object-Level Authorization Are Two Different Layers

A token with **scope: orders.read** can call the order-reading API, but only for orders the principal is permitted to view. In REST:

- **401**: no valid access token / signature, issuer, audience, or validity window fails.
- **403**: valid token lacking scope or lacking permission on the resource.
- **404**: may be used to **hide existence** per policy, even when the ID is known; apply consistently.

**Do not return 403 for an unauthenticated token** just because the auth header holds a JWT-like string. Conversely, do not return **401** simply because a valid token lacks a required scope; that is an authorization failure, typically **403**.

### 6.2. Risk of Misusing Tokens Across Multiple Services

When Orders API calls Billing API, it should not blindly forward the frontend token issued for Orders if that token has audience **orders-api**. Billing API must require **aud=billing-api** and the proper scope; suitable approaches include **OAuth2 token exchange**, service credentials, or a designed delegation flow. If every service only checks signatures without checking audience, the entire system becomes vulnerable to **cross-service token replay**.

## 7. JWKS, Key Rotation, and Multiple Issuers

**JWKS** holds public keys so resource servers can verify signatures; private signing keys belong in the Authorization Server/KMS, never in Orders API. For a token carrying **kid**, look up keys **only within the JWKS of the configured trusted issuer**. Enforce an algorithm/key-type allowlist, verify TLS, and restrict network egress. Never fetch an arbitrary **jku/x5u/iss URL** from an unverified JWT.

**Planned rotation:**

~~~text
T0  JWKS contains K1, issuer signs with K1
T1  Publish public key K2
T2  Issuer begins signing new tokens with K2
T3  Keep K1 long enough for old tokens and cache/skew
T4  Remove K1 from JWKS
~~~

Bound **JWKS caching and refresh rates** so thousands of random `kid` values cannot flood the identity provider. Unverifiable unknown `kid`s must **fail closed**, never skip signature checks. If a signing key is compromised, follow an emergency rotation/revocation runbook rather than waiting for the normal schedule.

**Multiple issuers:** allowlist issuers with dedicated decoder/JWKS/validation configurations per issuer. An unverified `iss` value may select a decoder **from a pre-trusted set**, never specify a new trusted endpoint from input. Never merge keysets and ignore issuer checks: a token from another realm does not automatically gain rights in the current realm.

**Replay and revocation:** a stolen Bearer JWT remains usable until expiration without additional controls. **jti** is only a token ID and does not revoke tokens itself; use short TTLs, revocation lists/introspection, mTLS, or DPoP where contracted. Logging out or revoking membership does not automatically invalidate already-issued JWTs immediately.

## 8. Test Matrix: Test Both Valid and Forged Tokens

A JWT test suite with only "send valid token → 200" is inadequate. Create **signed JWT test fixtures** able to vary each condition independently without ever copying production tokens into the repository:

| Case | Modification from Valid Token | Expected |
|---|---|---|
| T01 | RS256 signed by trusted issuer, right aud, unexpired, sufficient scope and permissions | **200** |
| T02 | Flip one byte of payload, keep old signature | **401**, no Authentication created |
| T03 | Signed with a private key not in trusted JWKS | **401** |
| T04 | Header **alg: none** or HS256 in an RS256-only system | **401** |
| T05 | **iss** is another realm, even if validly signed by some source | **401** |
| T06 | **aud = billing-api**, missing **orders-api** | **401** |
| T07 | **exp** in the past (beyond skew) or missing exp | **401** |
| T08 | **nbf** in the future (beyond skew) | **401** |
| T09 | Unauthenticated / missing or malformed Authorization Bearer | **401** |
| T10 | Valid token, missing **orders.read** | **403**, order not read |
| T11 | Valid token, right scope, order belongs to another tenant | **403/404** per policy |
| T12 | **kid** absent from trusted JWKS, JWKS endpoint failing | **Never fail-open**; reject unverified tokens |
| T13 | Rotation K1 → K2; valid tokens from each key during transition | Accepted in valid window; cache/refresh handled |
| T14 | ID token mistakenly sent as access token | **401** when profile/audience is invalid |

For **T05**, to specifically test the **issuer validator**, sign a JWT with a key already trusted by the decoder but with the wrong `iss` claim; signing with an unknown key only tests **signature** rejection. Likewise, when testing audience/expiry, **keep the signature valid** and vary only the target claim. Every test should make clear **which condition** it is actually exercising.

### 8.1. Time Is Test Data, Not `sleep()`

Use controlled timestamps and test **before/at/after exp or nbf** alongside configured clock skew. When testing custom validators, inject a controllable **Clock** instead of relying on wall-clock time or `Thread.sleep()`. Test **exp in seconds**, JSON NumericDate, and tokens missing exp. Never inflate clock skew just to make tests pass when infrastructure clocks drift.

## 9. Test Authorization with MockMvc, Verify Signatures with Real Signed Tokens

Spring Security Test **jwt()** creates a mock principal to test HTTP authorization and **does not verify JWS/iss/aud/exp via JwtDecoder**. Example in a test class with MockMvc and an **ord-101 fixture belonging to shop-7**:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void readScopeCanReadVisibleOrder() throws Exception {
    mockMvc.perform(get("/orders/ord-101")
            .with(jwt()
                .jwt(t -> t.subject("user-42")
                    .claim("tenant_id", "shop-7"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isOk());
}

@Test
void writeScopeAloneCannotRead() throws Exception {
    mockMvc.perform(get("/orders/ord-101")
            .with(jwt()
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.write"))))
        .andExpect(status().isForbidden());
}
~~~

Add JUnit imports, SimpleGrantedAuthority, and fixtures. Also test requests **without a token → 401** and principals from another tenant → **403/404** without sensitive bodies/ETags.

**Signature/claims integration test:** generate **test-only** RSA keypairs, serve public keys via a test JWKS server (such as WireMock), sign JWTs with the test private key, and send real HTTP requests through the Bearer filter/decoder. Separately test: (1) valid token → 200; (2) payload tampered after signing or unknown key → 401; (3) valid signature but wrong **iss/aud** → 401; (4) **expired/missing exp, future nbf** → 401; (5) **alg none/non-allowlisted, unknown kid** → rejected; (6) valid token lacking scope or wrong tenant → 403/404. To verify each validator individually, **keep signatures valid** when testing invalid claims.

Test rotation with K1/K2 and JWKS caching; verify status, **WWW-Authenticate**, no business side effects, and no token logging. Mock `Jwt` objects in validator unit tests **do not prove signature verification**. Never depend on a production identity provider in CI; localhost JWKS should only be allowed in test environments.

## 10. Anti-Patterns and Monitoring Authentication Errors

| Anti-Pattern | Consequence / Fix |
|---|---|
| Trusting payload after Base64url decode | Unauthenticated; use a decoder verifying signature and claims |
| Letting tokens choose **alg, jku, JWKS URL** | Key confusion/SSRF; fix algorithms and key sources in config |
| Verifying signature only, skipping **iss/aud/exp** | Token substitution/expired tokens; validate all required claims |
| Accepting ID tokens, ignoring token profile | Wrong audience; define an access-token contract |
| Valid scope allows reading any ID | BOLA; enforce tenant/owner permissions in the service |
| Using 401/403 interchangeably | Wrong semantics; 401 is authentication, 403 is authorization |
| Logging Authorization or ignoring revocation | Bearer leakage/replay; use redaction and TTL/revocation policies |

Monitor **401/403 by route template, general failure reasons, JWKS refreshes, clock skew, and latency**; never include tokens, PII, or raw subjects/tenants in metric labels. When errors spike after rotation, inspect kid/cache, issuer/audience, and clocks before relaxing any policy.

## 11. Lab Exercise: Protecting the Orders API

Issuer **https://auth.example.test/realms/shop** issues RS256 JWTs with audience **orders-api** and a maximum token lifetime of 15 minutes. **GET /orders/{id}** requires **orders.read**, **POST /orders** requires **orders.write**, and **GET /actuator/health** is public.

**Requirements:** (1) configure a decoder allowlisting RS256 + iss/aud/exp/nbf; (2) protect orders of **shop-7** against valid tokens from **shop-8**; (3) choose status codes for bad signature/aud/exp, missing scope, and wrong tenant; (4) design at least six tests, with three using **real signed JWTs**; (5) describe K1/K2 rotation.

**Hints:** validate signature and claims before building Authentication; then verify scope and resource permissions. Invalid tokens → **401**; insufficient permissions → **403** or **hiding 404** per policy. Use test keys to verify signatures rather than `jwt()` mocks. Publish K2 before signing with it, and keep K1 long enough under normal rotation; key compromise requires rapid revocation.

## 12. Checklist and References

- [ ] Accept only **allowlisted algs**, verify JWS with public keys from a trusted issuer; never follow token-suggested URLs/keys.
- [ ] Validate **exact issuer**, **matching resource-server audience**, mandatory exp, nbf, and reasonable clock skew.
- [ ] Enforce policies for **iat, token type/profile, and maximum lifetime** if committed by the Authorization Server.
- [ ] Reject OIDC ID tokens or tokens from other APIs in place of Orders access tokens.
- [ ] Configure Spring **JwtDecoder + validators + SecurityFilterChain** with matching scopes/HTTP methods.
- [ ] After authentication, verify **tenant, owner, and per-resource permissions**; distinguish 401 from 403.
- [ ] JWKS cache/rotation/fail-closed, private keys only at issuer/KMS, never fetch keys from arbitrary jku or iss.
- [ ] HTTP Bearer over HTTPS, no tokens in queries/logs; safe Problem Details and WWW-Authenticate headers.
- [ ] Test with **real** signed tokens for signature, issuer, aud, exp/nbf/alg; keep MockMvc tests separate for authorization.
- [ ] Monitor revocation/replay risk, synchronize clocks, and observe errors after key rotation.

References: [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519); [RFC 7515 — JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515); [RFC 7517 — JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517); [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725); [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068); [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html).

**Takeaway:** A JWT is **trustworthy only after verifying its signature with an allowed algorithm/key and validating issuer, audience, expiration, and token type per contract**. After that, scope and per-resource authorization decide whether the request is permitted. **A signed JWT does not automatically imply sufficient permissions or immunity to replay.**
