# JWT Signature, Issuer, Audience, and Token Expiration

## 1. Why Can a "Readable" JWT Still Be Untrustworthy?

Suppose a Spring Boot API reads the `Authorization: Bearer <token>` header and extracts `sub` to query orders. A developer might write a test that Base64URL-decodes the payload, reads `sub="alice"`, and concludes Alice is authenticated. That conclusion is **wrong**: anyone can craft a JSON string containing `"sub":"alice"`. A JWT payload is normally **unencrypted**, and simply parsing JSON **proves neither the issuer nor data integrity**.

A proper authentication integration test must verify at least:

- **Signature:** the signature was genuinely created with a valid key corresponding to an issuer and algorithm trusted by the resource server.
- **Issuer (`iss`):** the token came from the **exact configured issuer**, not another issuer using the same token format.
- **Audience (`aud`):** the token was issued **for this specific API/resource server**, not merely a valid token meant for a different application.
- **Time (`exp`, `nbf`, and `iat` when needed):** the token has not expired, has reached its valid-from time, and satisfies clock skew / token age policies.
- **Authorization:** even an authentically verified token may still lack the scope/role or permission for a specific record.

This lesson, **"JWT Signature, Issuer, Audience, and Token Expiration"**, belongs to the **Authentication and Authorization** chapter in the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module focuses on integration testing of real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI suites.

### Learning Outcomes

After this lesson, you can:

1. Distinguish decoding, signature verification, claim validation, authentication, and authorization.
2. Explain why verifying only signatures while ignoring `iss`, `aud`, or token expiration is insecure.
3. Configure a Spring Security OAuth2 Resource Server to verify RSA-signed JWTs via JWKS, restrict algorithms, and validate required claims.
4. Use `MockMvc`/`jwt()` to test authorization rules without mistaking it for cryptographic verification.
5. Use JUnit to create **genuinely RS256-signed** JWTs, serve public JWKs via an HTTP stub, and call a real API to test `200`/`401`/`403`.
6. Design test cases for corrupted signatures, untrusted keys, wrong issuer/audience, expired tokens, future `nbf`, missing claims, and clock skew.
7. Analyze key rotation, JWKS caching, multi-tenant issuers, logout/revocation, and stolen-token risks.
8. Isolate test data, keys, and containers so the suite runs independently in CI without relying on a production identity provider.

## 2. The Trust Chain: A Token Does Not Vouch for Itself

In an OAuth2 Resource Server, the API typically receives access tokens signed by an Authorization Server / Identity Provider (IdP). The resource server must trust an **administratively configured issuer and public key set**, never an arbitrary key or URL injected into the token by an attacker.

~~~mermaid
sequenceDiagram
    participant C as API client
    participant IDP as Authorization Server
    participant API as Spring Resource Server
    participant JWKS as Trusted JWKS endpoint
    participant DB as PostgreSQL
    C->>IDP: Request access token via valid OAuth2 flow
    IDP-->>C: Signed JWT access token
    C->>API: Authorization: Bearer JWT
    API->>JWKS: Fetch public keys from configured endpoint
    JWKS-->>API: JWK Set (may be cached)
    API->>API: Verify signature + alg/kid
    API->>API: Validate iss, aud, exp, nbf, policy
    API->>API: Build Authentication and check scope/role
    API->>DB: Query scoped to permitted user/tenant
    DB-->>API: In-scope data
    API-->>C: 200 or 401/403 by cause
~~~

Do not confuse the three roles:

| Component | Responsibility | Must not be inferred |
| --- | --- | --- |
| Authorization Server / IdP | Authenticate users/clients, issue and sign tokens | A token signed by the issuer does **not** hold every permission |
| Resource Server / API | Verify tokens and enforce endpoint/data access | A readable token is **not** automatically valid |
| Client | Send issued bearer token to the API | A token issued for a UI client is not valid at every API |

An **access token** is an authorization credential for a resource server matching appropriate scopes and audiences. An **ID token** belongs to OpenID Connect and primarily lets clients confirm a login event. If an API accepts an ID token merely because its JWT signature is valid, it introduces **token confusion**: a token bearing a frontend client's audience gets used as an API access token.

Some providers issue **opaque access tokens** instead of JWTs. For opaque tokens, the resource server usually calls an introspection endpoint; never attempt to split an opaque token into three Base64URL parts and apply JWS validation. This lesson focuses on **signed JWT access tokens**.

## 3. JWT Compact Format and the Limits of Base64URL

A signed compact JWS JWT has three dot-separated segments:

~~~text
BASE64URL(protected header)
.
BASE64URL(claims payload)
.
BASE64URL(signature)
~~~

Illustrative **sample payload**, not a genuinely signed token:

~~~json
{
  "iss": "https://issuer.example.test/realms/orders",
  "sub": "user-123",
  "aud": ["orders-api"],
  "exp": 1790000000,
  "nbf": 1789996400,
  "iat": 1789996400,
  "scope": "orders.read",
  "tenant_id": "tenant-a"
}
~~~

Illustrative protected header:

~~~json
{
  "typ": "JWT",
  "alg": "RS256",
  "kid": "rsa-key-2026-a"
}
~~~

Meaning of each field:

- `alg`: signing algorithm declared in the header; the verifier must **accept only pre-configured algorithms**.
- `kid`: hint for selecting a key inside the trusted JWK set; it **does not** prove the key is trusted by itself.
- `iss`: issuer identifier, usually an exact configured URI.
- `sub`: subject identity within the issuer; does not imply tenant permissions automatically.
- `aud`: intended resource(s); may be a JSON string or array per JWT rules.
- `exp`, `nbf`, `iat`: NumericDate values in **seconds since Unix epoch**, not milliseconds.
- `scope`: permissions granted by the issuer, mapped per the resource server contract.
- `tenant_id`: illustrative application claim; may require separate verification of origin, consistency, and rights.

**JWTs are not encrypted by default.** Never store passwords, refresh tokens, secrets, medical data, or unnecessary PII in the payload just because it is "signed." Signatures verify integrity and key origin, not confidentiality. If payload secrecy is required, use TLS transport encryption and consider JWE per appropriate standards and architecture.

### Never base trust on splitting and parsing JSON

Anti-pattern:

~~~java
// ANTI-PATTERN: never use for authentication!
String[] segments = bearerToken.split("\\.");
String json = new String(
    java.util.Base64.getUrlDecoder().decode(segments[1]),
    java.nio.charset.StandardCharsets.UTF_8
);
// Parses JSON and reads "sub" without checking signature/issuer/audience.
~~~

This merely reads client-supplied data. An adversary can alter `sub`/`scope`/`tenant_id`, re-encode the payload, and attach any header. Using that payload as `Authentication` bypasses JWT security entirely.

## 4. Signature: Checking a Signature Means More Than Three Segments

### 4.1. JWS and key pairs

With RS256 (RSA signature + SHA-256):

1. The Authorization Server holds the **private key**.
2. It signs the Base64URL-encoded header and payload.
3. The API fetches **trusted public keys** from the configured JWKS.
4. The API verifies the signature and rejects if the header/payload/signature was altered or signed with another key.

~~~mermaid
flowchart LR
    ISS["Issuer holds private key"] --> SIGN["Sign RS256"]
    SIGN --> TOKEN["JWT header.payload.signature"]
    TOKEN --> API["Resource Server"]
    CFG["Configured issuer + trusted JWKS URL"] --> JWKS["JWK public keys"]
    JWKS --> API
    API --> CHECK{"Signature matches? alg allowed? valid kid?"}
    CHECK -->|"Yes"| CLAIM["Validate iss / aud / exp / nbf"]
    CHECK -->|"No"| R401["401 Unauthorized"]
~~~

**HS256** uses a shared symmetric secret, not an RSA public/private pair. If the API is configured for RS256, never accept HS256 tokens by treating a public key as an HMAC secret. "Algorithm confusion" vulnerabilities occur when verifiers trust whatever algorithm the token specifies without an allowlist or proper key binding.

### 4.2. Minimum checks

- Allow only explicitly approved algorithms (e.g., `RS256` only).
- Select keys from the **trusted JWKS** with matching key type, key use, algorithm, and `kid`.
- Verify the signature over the **exact** received header and payload bytes.
- Never allow `alg=none` or unexpected switches to `HS256` outside policy.
- Never fetch arbitrary `jku`/`x5u` URLs from the token header (SSRF and key-substitution risk).
- When rotating public keys, support an overlap window for old/new keys without dropping issuer/audience requirements.

### 4.3. Tests must genuinely alter tokens

A strong test takes a real signed JWT, alters `scope` or `sub` in the **payload while keeping the original signature**, and sends the request: it must return `401`. If a test only builds a mock JWT via `jwt()` in Spring Security test support, no signature is ever checked (Section 11).

Similarly, a JWT signed with a private key **not matching any public key in the trusted JWKS** must be rejected even if `iss`, `aud`, and `exp` match. If the API accepts the token solely because its claims look right, the decode path is skipping cryptographic verification or using a mocked decoder.

## 5. Issuer (`iss`): Which Issuer Produced the Token?

`iss` identifies the entity that issued the token. A resource server should configure one or a small set of trusted issuers; in single-issuer systems, it usually matches the configured URI/identifier **exactly**.

Example:

~~~text
Expected issuer:
  https://login.example.test/realms/orders

Looks similar, must not be treated as equivalent:
  https://login.example.test/realms/admin
  https://login.example.test/realms/orders/
  https://evil.example.test/realms/orders
~~~

A token validly signed by *another issuer* must still not be trusted by this API. Many IdP deployments run multiple realms, tenants, or environments with distinct keys; configuring "accept any key from the shared server" without validating the exact issuer widens trust dangerously.

### Issuer and JWKS URL are not identical

- `issuer-uri` is typically used for metadata discovery and establishing the expected issuer, depending on Spring Security setup.
- `jwk-set-uri` points directly to the configured or discovered public keys endpoint.
- **Having the right JWKS does not automatically validate `iss`.** When configuring only `jwk-set-uri` and constructing a `JwtDecoder` manually, attach an issuer validator explicitly.
- Different paths or realms may share similar key endpoints yet represent distinct trust domains.

### Multi-issuer does not mean "disable the issuer validator"

An API accepting tokens from multiple issuers must verify **an allowed issuer, its matching key source, the API audience, and authority mapping** per issuer. Never treat an arbitrary `jku` header as a JWKS URI. Spring Security provides mechanisms such as `JwtIssuerAuthenticationManagerResolver` for multi-issuer models, yet the trusted issuer list and per-tenant characteristics must be explicitly configured and tested. Never "solve" multi-tenancy by dropping `iss` validation.

## 6. Audience (`aud`): Which API Was the Token Issued For?

A client might hold a valid access token for `payments-api` and send it to `orders-api`. If `orders-api` checks only signature and issuer, a token from the right IdP can be replayed against the wrong resource.

~~~text
Resource Server expects: aud contains "orders-api"

Token A: aud=["orders-api"]               → acceptable
Token B: aud=["orders-api","reports-api"] → acceptable per policy
Token C: aud=["payments-api"]             → must reject
Token D: no aud                           → must reject if policy requires it
~~~

An audience can serialize as a JSON string or array; standard JWT libraries normalize it to a list. When an API permits multiple audiences per policy, tests should explicitly reflect the allowed set. Never treat "audience contains the frontend client name" as sufficient if the resource server is a distinct backend API.

### Questions to clarify with the IdP

1. Is `aud` emitted as an API identifier, resource URI, or application client ID?
2. Are access tokens separated from ID tokens?
3. In which flows may a single token carry multiple audiences?
4. Are tokens scoped per tenant or environment?
5. When an endpoint proxies multiple upstream APIs, how is audience checked at each boundary?

**Audience is a necessary condition, not a specific permission.** A token with `aud=orders-api` still cannot update an order unless scope/role and ownership checks also succeed.

## 7. Token Lifetime: `exp`, `nbf`, `iat`, and Clock Skew

JWT NumericDate claims represent timestamps in **seconds since the Unix epoch**. Common claims:

| Claim | Meaning | What to validate? |
| --- | --- | --- |
| `exp` | Time **after which** the token must be rejected | Expired tokens must fail, optionally with small skew per policy |
| `nbf` | Token **must not be used before** this time | Tokens not yet valid must be rejected |
| `iat` | Time the token was issued | Can enforce maximum age or reject far-future `iat` per policy |
| `auth_time` | Time the user authenticated in certain OIDC flows | Not identical to `iat` and not access-token expiry |
| `jti` | Unique token identifier | Supports auditing, deduplication, or revocation if state is tracked |

### 7.1. Time examples

Suppose the resource server clock reads `12:00:00 UTC`:

~~~text
Token 1: exp=12:10:00, nbf=11:59:00 → valid in time
Token 2: exp=11:50:00               → expired, reject
Token 3: nbf=12:10:00, exp=12:20:00 → not yet valid, reject
Token 4: missing exp                → reject if API mandates exp
Token 5: iat=tomorrow               → reject if policy forbids future iat
~~~

Other rules like clock skew and maximum lifetime need dedicated policies. A library validator may check `exp`/`nbf` when present **without requiring them to exist**. If your API contract requires `exp`, test a token missing `exp` and enforce it in a validator.

### 7.2. Clock skew: do not test expiry on a millisecond boundary

Clocks across issuers, APIs, CI runners, and containers can drift slightly. Resource servers commonly allow a small **clock tolerance/leeway** (e.g., a few dozen seconds) to avoid rejecting valid tokens due to minor skew.

For instance, Spring Security's `JwtTimestampValidator` applies a default skew depending on version and configuration. If a test signs `exp = now - 1 second` and asserts `401`, it may fail spuriously because of leeway. Instead:

- Use expired tokens **clearly past** the skew window, such as 10 minutes ago.
- Use `nbf` **clearly in the future**, such as 10 minutes ahead.
- For exact boundary tests, inject a fixed `Clock` into the validator or test harness (when supported) rather than relying on live timing.
- Audit the app's configured skew: overly generous skew keeps expired tokens alive longer than intended.
- Use `Instant`/`Clock` and convert intentionally to `Date`/NumericDate; never mix up milliseconds and seconds.

### 7.3. Timestamp checks are not revocation

An unexpired token with a valid signature **may still be invalid from a business standpoint**: user locked, role revoked, tenant membership removed, or user logged out. Self-contained signed JWTs reflect grants as of issuance; an offline-verifying resource server does not see immediate permission changes.

Options when early revocation is needed: short-lived access tokens, a `jti` revocation list, opaque-token introspection, database user/tenant state checks, session versioning, or other policies. Choose based on security SLA, performance, and availability when the IdP is unreachable.

## 8. Successful Authentication Can Still Fail Authorization

Keep at least three failure categories separate:

| Scenario | Typical expected HTTP status | Cause |
| --- | --- | --- |
| No token on protected endpoint | `401 Unauthorized` | Unauthenticated |
| Bad signature, wrong `iss`/`aud`, failed `exp`/`nbf` | `401 Unauthorized` | Invalid token |
| Valid JWT lacking `orders.read` | `403 Forbidden` | Authenticated but missing authority |
| Valid JWT and scope, accessing another tenant's order | `403` or `404` per security contract | Resource-level authorization/ownership |
| Valid JWT, scope, and tenant | `200 OK` | Authenticated and authorized |

### Scope is a contractual claim, not magic

Spring Security Resource Server for JWT commonly maps `scope` or `scp` into authorities prefixed with `SCOPE_`. For example:

~~~json
{
  "scope": "orders.read orders.write"
}
~~~

converts to `SCOPE_orders.read` and `SCOPE_orders.write`. However, depending on the IdP and config, roles may live in `roles` or `realm_access.roles`. Configure a `JwtAuthenticationConverter` per contract; **never assume every role is mapped automatically**.

A JWT with `scope=orders.read` does not automatically allow reading **all** orders. Controllers, services, and repositories must filter by tenant/user ownership; relying solely on endpoint scopes leaves IDOR/BOLA (Broken Object Level Authorization) open.

### 401 vs. 403 and tests must verify the right cause

If a wrong-audience token produces `403`, tests might be bypassing authentication and jumping straight to authorization; trace the execution path carefully. In integration tests with a real decoder, **invalid tokens** normally produce `401` with `WWW-Authenticate: Bearer` per Resource Server policy, while valid tokens missing scope produce `403`. Error bodies/formats can be customized—do not assume a fixed JSON shape without checking configuration.

## 9. Spring Security Resource Server: Configuring RS256 and Claim Verification

This example uses Spring Security 6.2+ / Spring Boot 3.2+ for a JWT resource server. Real configurations vary by version and bean layout; the code below illustrates **one** `/api/**` security filter chain and an explicitly configured decoder.

### 9.1. Conceptual dependencies and properties

The application needs compatible dependencies:

~~~text
spring-boot-starter-security
spring-boot-starter-oauth2-resource-server
spring-boot-starter-web
spring-boot-starter-jdbc
spring-boot-starter-test
spring-security-test

test: JUnit Jupiter, AssertJ, Testcontainers PostgreSQL/JUnit,
      WireMock, Nimbus JOSE/JWT (often transitive in the
      OAuth2 Resource Server stack, though explicit dependencies are clearer).
~~~

Application properties:

~~~properties
security.jwt.issuer=https://issuer.example.test/realms/orders
security.jwt.audience=orders-api
security.jwt.jwk-set-uri=https://issuer.example.test/realms/orders/protocol/openid-connect/certs
~~~

These three `security.jwt.*` properties are **application-defined**, not mandatory built-in Spring Boot properties. Boot also provides standard `spring.security.oauth2.resourceserver.jwt.issuer-uri` and `jwk-set-uri`; when defining a custom `JwtDecoder` bean, attach equivalent validators explicitly rather than assuming auto-configuration still adds them.

### 9.2. Configuring `SecurityFilterChain` and `JwtDecoder`

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class JwtApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/orders"
                ).hasAuthority("SCOPE_orders.read")
                .requestMatchers(
                    HttpMethod.POST, "/api/orders"
                ).hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(
                resource -> resource.jwt(Customizer.withDefaults())
            )
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            // Consider disabling CSRF only if the stateless API
            // strictly accepts bearer headers with no cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .build();
    }

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${security.jwt.jwk-set-uri}") String jwksUrl,
            @Value("${security.jwt.issuer}") String issuer,
            @Value("${security.jwt.audience}") String audience) {

        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(jwksUrl)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> requiredClaims = jwt -> {
            boolean audienceValid = jwt.getAudience() != null
                && jwt.getAudience().contains(audience);
            boolean expires = jwt.getExpiresAt() != null;
            boolean hasSubject = jwt.getSubject() != null
                && !jwt.getSubject().isBlank();
            String tenant = jwt.getClaimAsString("tenant_id");
            boolean hasTenant = tenant != null
                && !tenant.isBlank();

            if (audienceValid && expires && hasSubject && hasTenant) {
                return OAuth2TokenValidatorResult.success();
            }

            OAuth2Error error = new OAuth2Error(
                "invalid_token",
                "JWT is missing or violates required claims",
                null
            );
            return OAuth2TokenValidatorResult.failure(error);
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(issuer),
                requiredClaims
            )
        );

        return decoder;
    }
}
~~~

### 9.3. Exact guarantees and assumptions

- `NimbusJwtDecoder` verifies signatures using public keys fetched from a trusted `jwksUrl` and restricts signing to **RS256**.
- `JwtValidators.createDefaultWithIssuer(issuer)` adds Spring's standard validators (including issuer and timestamp checks per version).
- `requiredClaims` enforces audience, subject, tenant, and `exp` as **mandatory** in this sample API; this is an application policy, not something every JWT inherently guarantees.
- `@Value("${...}")` reads URLs and identifiers from environment/config, never from JWT headers.
- `oauth2ResourceServer().jwt(...)` uses the real decoder for bearer requests, unlike the `jwt()` test post-processor.
- `GET /api/orders` requires `SCOPE_orders.read`; `POST` requires `SCOPE_orders.write`. Other URLs and unmatched methods must be evaluated within the overall filter chain/authorization policy so nothing leaks through a weaker chain.
- CSRF should be disabled only when the threat model is genuinely a stateless bearer-header API without cookie-based browser auth. Re-evaluate CSRF whenever browsers send cookies.
- `tenant_id` is treated as a trusted claim **only after JWT verification** and may still require checking current DB tenant permissions if immediate revocation is required.

Never open arbitrary JWK URLs from token headers. `kid` only selects among keys already inside the **trusted JWKS**; it is never an instruction for the resource server to fetch keys from an attacker-proposed hostname.

## 10. Real Data Path: Valid Tokens Must Still Constrain Tenant Access

Once Spring Security verifies the token, the controller reads the `Jwt` principal and queries PostgreSQL within that exact tenant. Minimal example:

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    reference VARCHAR(100) NOT NULL UNIQUE,
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0)
);

CREATE INDEX idx_orders_tenant_id
    ON orders(tenant_id, id);
~~~

~~~java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record OrderSummary(String reference, long totalMinor) {}

@RestController
@RequestMapping("/api/orders")
class OrdersController {

    private final JdbcTemplate jdbc;

    OrdersController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping
    List<OrderSummary> list(@AuthenticationPrincipal Jwt jwt) {
        String tenant = jwt.getClaimAsString("tenant_id");

        return jdbc.query(
            """
            SELECT reference, total_minor
            FROM orders
            WHERE tenant_id = ?
            ORDER BY id
            """,
            (rs, rowNum) -> new OrderSummary(
                rs.getString("reference"),
                rs.getLong("total_minor")
            ),
            tenant
        );
    }
}
~~~

This snippet illustrates **listing** and omits write endpoints or checking live tenant membership beyond the validated claim. Real services may need DB membership checks, data residency enforcement, or row-level security.

### Why shouldn't `tenant_id` come straight from a query parameter?

If a client calls `GET /api/orders?tenant=other-tenant` and the controller passes the query param directly into SQL, an attacker with `orders.read` can read another tenant's data. A safer design in this model takes the tenant from verified claims (or server-verified membership) and never lets callers widen scope arbitrarily.

Integration tests should seed **two tenants** with similar orders and assert user A sees only A's orders with a valid token—never B's. That **data-level authorization test** complements signature, issuer, and audience checks.

## 11. MockMvc `jwt()` Is Useful, Not a JWT Signature Test

Spring Security Test provides `jwt()` to inject a `JwtAuthenticationToken` into a mock request's security context. It is very handy for testing access rules like `SCOPE_orders.read`, but name the test accurately: an **authorization slice**, not cryptographic integration.

Example testing `JwtApiSecurityConfig` rules from Section 9 using a probe controller:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ScopeProbeController {
    @GetMapping("/api/orders")
    String list() {
        return "scope-ok";
    }
}

@WebMvcTest(controllers = ScopeProbeController.class)
@Import(JwtApiSecurityConfig.class)
@TestPropertySource(properties = {
    "security.jwt.issuer=https://issuer.example.test/realms/orders",
    "security.jwt.audience=orders-api",
    "security.jwt.jwk-set-uri=http://127.0.0.1:9/not-called"
})
class JwtScopeSliceTest {

    @Autowired MockMvc mvc;

    // @MockitoBean requires Spring Framework 6.2+.
    // Mock decoder ensures the test never calls a live JWKS.
    @MockitoBean JwtDecoder decoder;

    @Test
    void readScopeAllowsGet() throws Exception {
        mvc.perform(get("/api/orders")
            .with(jwt()
                .jwt(token -> token
                    .claim("tenant_id", "tenant-a")
                    .claim("aud", java.util.List.of("orders-api")))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )
            )
        ).andExpect(status().isOk());
    }

    @Test
    void validAuthWithoutReadScopeGets403() throws Exception {
        mvc.perform(get("/api/orders")
            .with(jwt()
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.write")
                )
            )
        ).andExpect(status().isForbidden());
    }

    @Test
    void missingBearerGets401() throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

### Valid conclusions from the three tests

| Test | Proved | Not proved |
| --- | --- | --- |
| `jwt()` + `SCOPE_orders.read` → 200 | HTTP access rule for read authority | Real token has valid signature |
| `jwt()` + write scope only → 403 | Endpoint authorization rule | Issuer/audience is valid |
| No Authentication → 401 | Endpoint requires authentication | JWKS key is valid |

`jwt()` builds a test `Authentication`; it **does not execute HTTP Bearer → `NimbusJwtDecoder` → RSA signature validation**. A test calling `jwt().jwt(jwt -> jwt.claim("iss","evil"))` can still reach the controller if it carries a valid authority: that does not mean production accepts an evil issuer, only that the test bypassed the decoder.

**Never use `@WithMockUser` as proof of JWT validation.** `@WithMockUser` injects a fake user into the security context; it is useful for method authorization, not access-token parsing, signatures, issuers, or JWK verification.

### When can `@WebMvcTest` mislead?

Web slices do not always load the application's full security configuration the way you assume. For example, you must `@Import` the filter chain under test, ensure filters are registered, and mock out-of-scope beans properly. If a test runs against a dummy security chain different from production, it only verifies the dummy chain. Behaviors such as repository tenant scoping also require real-DB integration tests and cannot be concluded from a probe controller.

## 12. Designing an Integration Test with Real Signed JWTs and a Trusted JWKS Stub

The key authentication test must traverse the **application's real filter chain and decoder**, without `jwt()`. Generate a **temporary test RSA keypair**, sign JWTs with the test private key, and serve the **public JWK** from a dynamic-port HTTP stub. The Spring Resource Server downloads the public key from **that exact configured test endpoint** and validates signatures/claims using its production mechanism.

Kept real:

- `SpringBootTest(RANDOM_PORT)`, inbound HTTP server, security filters, `NimbusJwtDecoder`.
- Real RSA signatures (Nimbus JOSE/JWT) and JWK Set JSON.
- Real PostgreSQL via Testcontainers, real service/repository/`JdbcTemplate`.
- Tenant scoping in application SQL queries and response JSON.

Controlled replacements:

- **JWKS HTTP endpoint** via WireMock (replaces issuer key discovery, not `JwtDecoder`).
- Synthetic user/tenant/order data **with test-owned identifiers**.
- Fresh runtime-generated private key, never a production issuer signing key.

~~~mermaid
flowchart LR
    J["JUnit/TestRestTemplate"] -->|"Real RS256-signed Bearer JWT"| API["Spring Boot RANDOM_PORT"]
    API --> F["Spring Security filter chain"]
    F --> DEC["Real NimbusJwtDecoder"]
    DEC --> W["WireMock JWKS public key"]
    F -->|"Pass"| CTL["Real OrdersController"]
    CTL --> PG[("PostgreSQL Testcontainers")]
    PG --> CTL
    CTL --> J
~~~

For JWT integration tests, **you do not need a real Identity Provider sandbox** on every PR. A public JWKS stub tests validators and RSA verification deterministically. A separate IdP sandbox test can verify that the real provider issues access tokens with expected claims and scopes, but that is a distinct external contract suite requiring its own accounts, secrets, and quotas (Section 20).

### 12.1. Separating fixtures: test keys vs. DB data

| Fixture | Source | Lifecycle |
| --- | --- | --- |
| RSA private/public test key | Java `KeyPairGenerator` | Per test class or isolated suite |
| JWK Set JSON | Public test key + fixed `kid` | HTTP stub serving decoder |
| RS256-signed JWT | Nimbus `SignedJWT` | Per case, claims per condition |
| Expected issuer/audience | Fixed test configuration | Stable within class |
| Tenant A and Tenant B | Distinct UUIDs per method | Committed PostgreSQL fixtures |
| Order references | Distinct UUIDs tied to tenant | Cleaned up after method |
| Error tokens | Altered `iss`/`aud`/`exp`/`nbf` or tampered payload | Never sent to a real provider |

Expected outcomes must come **from the contract**, not from using the decoder's own output as an oracle. For example, a wrong-issuer token must return `401` even when its signature verifies, because trusting a key differs from trusting an issuer claim.

## 13. JUnit: Real HTTP + PostgreSQL Testcontainers + Real RSA/JWKS

This illustrative test class focuses on the authentication path. To run, the application must provide `JwtApiSecurityConfig`/`OrdersController` from Sections 9–10 and a migration creating `orders`. Use real Flyway/Liquibase if your test also verifies schema migrations; never run `hibernate.ddl-auto=create` and claim production migrations were tested.

### 13.1. Setting up the RSA key, WireMock JWKS, and PostgreSQL

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.KeyUse;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.Base64;
import java.util.Date;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class JwtRealVerificationIT {

    private static final String ISSUER =
        "https://issuer.example.test/realms/orders";
    private static final String AUDIENCE = "orders-api";
    private static final String KID = "integration-rsa-1";

    private static final KeyPair SIGNING_KEY = newRsaKeyPair();
    private static final WireMockServer jwks =
        new WireMockServer(options().dynamicPort());
    private static final ObjectMapper JSON = new ObjectMapper();

    // HTTP stub publishes only the public key; it does not own the decoder.
    static {
        jwks.start();

        RSAKey publicJwk = new RSAKey.Builder(
                (RSAPublicKey) SIGNING_KEY.getPublic()
            )
            .keyID(KID)
            .algorithm(JWSAlgorithm.RS256)
            .keyUse(KeyUse.SIGNATURE)
            .build();

        jwks.stubFor(get(urlEqualTo("/.well-known/jwks.json"))
            .willReturn(
                okJson(new JWKSet(publicJwk).toString())
            )
        );
    }

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void trustedConfig(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);

        registry.add("security.jwt.issuer",
            () -> ISSUER);
        registry.add("security.jwt.audience",
            () -> AUDIENCE);
        registry.add("security.jwt.jwk-set-uri",
            () -> jwks.baseUrl() + "/.well-known/jwks.json");
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String tenantA;
    private String tenantB;
    private String refA;
    private String refB;

    private static KeyPair newRsaKeyPair() {
        try {
            KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            return generator.generateKeyPair();
        } catch (Exception error) {
            throw new IllegalStateException(
                "Cannot initialize test RSA key", error
            );
        }
    }

    @BeforeEach
    void seedCommittedTenantOrders() {
        tenantA = "it-tenant-a-" + UUID.randomUUID();
        tenantB = "it-tenant-b-" + UUID.randomUUID();
        refA = "it-order-a-" + UUID.randomUUID();
        refB = "it-order-b-" + UUID.randomUUID();

        // Under default JDBC auto-commit, HTTP server threads
        // see this data when requests arrive.
        jdbc.update(
            """
            INSERT INTO orders(tenant_id, reference, total_minor)
            VALUES (?, ?, ?)
            """,
            tenantA, refA, 10000L
        );
        jdbc.update(
            """
            INSERT INTO orders(tenant_id, reference, total_minor)
            VALUES (?, ?, ?)
            """,
            tenantB, refB, 20000L
        );
    }

    @AfterEach
    void cleanupOwnedRows() {
        if (tenantA != null && tenantB != null) {
            jdbc.update(
                "DELETE FROM orders WHERE tenant_id IN (?, ?)",
                tenantA, tenantB
            );
        }
    }

    @AfterAll
    static void stopJwksEndpoint() {
        jwks.stop();
    }

    private String issueToken(
            KeyPair signer,
            String issuer,
            String audience,
            Instant expiration,
            Instant notBefore,
            String scope,
            String tenantId) throws Exception {

        JWTClaimsSet claims = new JWTClaimsSet.Builder()
            .issuer(issuer)
            .subject("user-integration")
            .audience(audience)
            .issueTime(new Date())
            .notBeforeTime(Date.from(notBefore))
            .expirationTime(Date.from(expiration))
            .jwtID("it-jti-" + UUID.randomUUID())
            .claim("scope", scope)
            .claim("tenant_id", tenantId)
            .build();

        SignedJWT jwt = new SignedJWT(
            new JWSHeader.Builder(JWSAlgorithm.RS256)
                .keyID(KID)
                .type(JOSEObjectType.JWT)
                .build(),
            claims
        );

        jwt.sign(new RSASSASigner(
            (RSAPrivateKey) signer.getPrivate()
        ));
        return jwt.serialize();
    }

    private String validToken(String scope) throws Exception {
        Instant now = Instant.now();

        return issueToken(
            SIGNING_KEY, ISSUER, AUDIENCE,
            now.plusSeconds(600),
            now.minusSeconds(30),
            scope, tenantA
        );
    }

    private ResponseEntity<String> getOrders(String token) {
        HttpHeaders headers = new HttpHeaders();
        if (token != null) {
            headers.setBearerAuth(token);
        }

        return http.exchange(
            "/api/orders",
            HttpMethod.GET,
            new HttpEntity<Void>(headers),
            String.class
        );
    }

    @Test
    void validSignedJwtMayReadOnlyOwnTenant() throws Exception {
        ResponseEntity<String> response =
            getOrders(validToken("orders.read"));

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(response.getBody())
            .contains(refA)
            .doesNotContain(refB);
    }

    @Test
    void absentBearerIs401() {
        assertThat(getOrders(null).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void missingScopeIs403Not401() throws Exception {
        assertThat(getOrders(validToken("orders.write"))
            .getStatusCode()
        ).isEqualTo(HttpStatus.FORBIDDEN);
    }

    @Test
    void wrongIssuerAndWrongAudienceAre401() throws Exception {
        Instant now = Instant.now();

        String wrongIssuer = issueToken(
            SIGNING_KEY,
            "https://issuer.example.test/realms/other",
            AUDIENCE,
            now.plusSeconds(600), now.minusSeconds(30),
            "orders.read", tenantA
        );

        String wrongAudience = issueToken(
            SIGNING_KEY, ISSUER, "payments-api",
            now.plusSeconds(600), now.minusSeconds(30),
            "orders.read", tenantA
        );

        assertThat(getOrders(wrongIssuer).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
        assertThat(getOrders(wrongAudience).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void expiredAndNotYetValidTokensAre401() throws Exception {
        Instant now = Instant.now();

        String expired = issueToken(
            SIGNING_KEY, ISSUER, AUDIENCE,
            now.minusSeconds(600), now.minusSeconds(3600),
            "orders.read", tenantA
        );

        String notYetValid = issueToken(
            SIGNING_KEY, ISSUER, AUDIENCE,
            now.plusSeconds(3600), now.plusSeconds(600),
            "orders.read", tenantA
        );

        assertThat(getOrders(expired).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
        assertThat(getOrders(notYetValid).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void differentSigningKeyWithSameKidIs401()
            throws Exception {
        String forged = issueToken(
            newRsaKeyPair(), ISSUER, AUDIENCE,
            Instant.now().plusSeconds(600),
            Instant.now().minusSeconds(30),
            "orders.read", tenantA
        );

        assertThat(getOrders(forged).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void editingPayloadWithoutResigningIs401()
            throws Exception {

        String valid = validToken("orders.read");
        String[] parts = valid.split("\\.");

        Map<String, Object> claims = JSON.readValue(
            Base64.getUrlDecoder().decode(parts[1]),
            new TypeReference<Map<String, Object>>() {}
        );

        // Keep the signature intact while altering the tenant.
        claims.put("tenant_id", tenantB);
        parts[1] = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(JSON.writeValueAsBytes(claims));

        String tampered = String.join(".", parts);

        assertThat(getOrders(tampered).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }
}
~~~

### 13.2. Why does this example need both an HTTP JWKS stub and real PostgreSQL?

- **JWKS stub:** supplies only **public RSA keys**; it neither returns `Authentication` nor decodes JWTs. Signature verification stays in the real `NimbusJwtDecoder`.
- **Token helper:** uses Nimbus to sign RS256 JWS tokens with a test private key. Never shares production private keys or pulls secrets from a real IdP account.
- **Inbound HTTP:** `TestRestTemplate` sends bearer headers to a real server port, running the actual filter chain.
- **Claims:** bad issuer, bad audience, expired, and future `nbf` all carry valid signatures yet must return `401` due to each validator.
- **Bad signature:** tokens signed with another private key under the same `kid`, or payloads modified after signing, must return `401`.
- **403:** valid signature and claims lacking the required authority.
- **Tenant scoping:** the DB holds orders for both A and B; A's token sees only A's orders, catching data-boundary authorization bugs.
- **Lifecycle:** each JUnit method uses distinct tenants/references, and `@AfterEach` deletes only its owned rows; no table-wide `TRUNCATE`.
- **Context cache:** `@DirtiesContext(AFTER_CLASS)` prevents reusing a context pointing to a stopped JWKS stub/container in the suite. It carries startup cost; projects with JVM-wide resources can design lifecycles differently.

### 13.3. Execution prerequisites and constraints

This is a **multi-layer illustrative example**. It expects `JwtApiSecurityConfig`, `OrdersController`, the `orders` migration, Spring Security Resource Server, Jackson, Nimbus, WireMock, and Testcontainers in the same project with compatible imports/packages/classpath. Adjust assertions to match your contract if your app adds extra Spring Security filters, CSRF/cookie auth, global exception mapping, or custom test profiles.

WireMock starts in a static initializer so the JWKS URL is ready before Spring constructs `JwtDecoder`. The class-scoped PostgreSQL container is managed by the Testcontainers extension; migrations must run before `@BeforeEach`. If project infrastructure overrides the DataSource with an embedded DB, apply `@AutoConfigureTestDatabase(replace = NONE)` on the appropriate slice or configure integration settings accordingly.

This test **does not verify a real IdP issuing access tokens** and does not test external private-key rotation. Those belong to a separate contract. It also does not test full OAuth2 login/refresh flows; the focus is the Resource Server **validating received tokens**.

### 13.4. Not every test needs a JWT from an IdP sandbox

If every JUnit method had to fetch real tokens over the Internet from an IdP test account, suites could fail from rate limits, credential expiry, sandbox outages, or clock drift unrelated to application code. For resource-server signature/claim validation, a public JWKS stub and test RSA private key give real, deterministic cryptography. Run separate IdP sandbox smoke tests to check token issuance policies, claim mapping, discovery metadata, and provider-side key rotation.

## 14. Negative Error Matrix: What Must Be 401 vs. What Must Be 403?

Build negative cases **independently**, avoiding a token that simultaneously fails signature, issuer, and `exp` and pretending all three validators ran.

| Case | Signature | Claims/authority | Expected | Meaning |
| --- | --- | --- | --- | --- |
| Valid token, read scope | Valid | Valid iss/aud/time; read scope | `200` | Success path |
| Missing Bearer header | None | None | `401` | Protected endpoint |
| Only Base64URL header/payload | Invalid | Claims may look valid | `401` | Decoding is not verification |
| Payload altered after signing | Invalid | Possibly elevated to admin scope | `401` | Integrity |
| Signed with another private key | Invalid | Valid issuer/aud | `401` | Trust anchored to public key |
| Header `alg=none` | No signature | Valid claims | `401` | Reject unsigned tokens |
| Header uses `HS256` when only RS256 allowed | Wrong algorithm | Valid claims | `401` | Algorithm allowlist |
| `kid` absent from trusted JWKS | Unverifiable | Valid claims | `401` | Trust only trusted keys |
| Valid signature, wrong `iss` | Valid | Other issuer | `401` | Reject other issuers' tokens |
| Valid signature, wrong `aud` | Valid | `payments-api` | `401` | Prevent cross-resource replay |
| Valid signature, missing `aud` | Valid | No audience | `401` per policy | Enforce audience |
| Valid signature, missing `exp` | Valid | No expiry | `401` per policy | Enforce expiration |
| `exp` 10 minutes past | Valid | Expired | `401` | Timestamp validator |
| `nbf` 10 minutes ahead | Valid | Not yet valid | `401` | Not-before validator |
| Valid signature/claims, missing read scope | Valid | Write scope only | `403` | Authentication vs. authorization |
| Valid signature/claims/scope, tenant B | Valid | Requests tenant A order | `403/404` per policy | Object-level access |
| Token revoked in DB | May still be valid | `jti`/session rejected | `401/403` per policy | Revocation is not inherent in signature |

### Key principles for structuring tests

- Wrong-issuer tokens must be **signed with the same test key** and carry valid `aud`/`exp`/scope to isolate the issuer validator.
- Wrong-audience tokens must carry valid signature, issuer, and timestamps to isolate the audience validator.
- Expired tokens must exceed skew (e.g., by 10 minutes) to avoid 1-second boundary flakiness.
- Negative `alg` tests should genuinely construct a token with the disallowed algorithm in a separate case rather than modifying only the header string while signing with a mismatched algorithm.
- Missing-`exp` tests require a helper able to **omit `exp`** so the resource server's custom policy is genuinely exercised.
- Valid tokens lacking scope must **authenticate successfully** and fail authorization, yielding `403`; if the token also fails signature checks, receiving `401` proves nothing about authorization.
- Tenant access tests need single-resource endpoints: `GET /api/orders/{id}` should return `403` or `404` per anti-enumeration policy; tests must follow that contract rather than extrapolating from list endpoints.

## 15. Testing Clock Skew and Time Without Flaky CI

### 15.1. Validators need a controllable `Clock`

To test exact expiration boundaries, Java's `Clock.fixed(...)` establishes an immutable point in time. Spring's `JwtTimestampValidator` supports configurable skew and, in compatible versions, `Clock` injection via its API. Whether testing at the validator or API layer, keep these distinct:

- **Unit validator test:** calls the validator directly with a `Jwt` object and fixed clock; needs no RSA or HTTP.
- **Full HTTP test:** genuinely signs tokens for the decoder; tests clearly expired and clearly future-`nbf` tokens against system time.
- **Clock-skew boundary test:** perform only when you can inject a clock into the real validator/resource server. Never race real time with millisecond sleeps.

### 15.2. Example testing leeway at the validator layer

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;

class JwtClockSkewPolicyTest {

    @Test
    void tokenSlightlyExpiredMayPassConfiguredSkew() {
        Instant now = Instant.parse("2026-12-12T10:00:00Z");

        JwtTimestampValidator validator =
            new JwtTimestampValidator(Duration.ofSeconds(30));
        validator.setClock(Clock.fixed(now, ZoneOffset.UTC));

        Jwt jwt = Jwt.withTokenValue("unit-test-only")
            .header("alg", "RS256")
            .subject("user-1")
            .issuedAt(now.minusSeconds(600))
            .expiresAt(now.minusSeconds(10))
            .claim("aud", java.util.List.of("orders-api"))
            .build();

        assertThat(validator.validate(jwt).hasErrors())
            .isFalse();
    }

    @Test
    void tokenTooOldFailsEvenWithSkew() {
        Instant now = Instant.parse("2026-12-12T10:00:00Z");

        JwtTimestampValidator validator =
            new JwtTimestampValidator(Duration.ofSeconds(30));
        validator.setClock(Clock.fixed(now, ZoneOffset.UTC));

        Jwt jwt = Jwt.withTokenValue("unit-test-only")
            .header("alg", "RS256")
            .subject("user-1")
            .issuedAt(now.minusSeconds(900))
            .expiresAt(now.minusSeconds(60))
            .build();

        assertThat(validator.validate(jwt).hasErrors())
            .isTrue();
    }
}
~~~

**This is not a signature test.** `Jwt.withTokenValue` builds an in-memory `Jwt` object without signing anything. It verifies only `JwtTimestampValidator`'s time rules against a fixed clock. If your Spring Security version lacks `setClock` on this API, use the clock-injection mechanism supported in that version or test an app-defined validator wrapper rather than forcing an incompatible snippet.

### 15.3. Never widen skew just to make tests pass

To work around near-boundary CI failures, people sometimes bump clock skew from 30 seconds to 30 minutes. That extends acceptance of expired tokens contrary to security policy. Instead, synchronize infrastructure clocks, write boundary tests with fixed clocks, keep `exp`/`nbf` far from the boundary, and maintain small skew per SLA/IdP policy.

## 16. JWKS, `kid`, Rotation, and Caching: Which Keys Does the Verifier Trust?

JWKS (JSON Web Key Set) publishes public keys for verification. In an RSA setup:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "rsa-2026-a",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus-base64url>",
      "e": "AQAB"
    }
  ]
}
~~~

This is an **illustrative structure**; `n` is not a real modulus. Never put private key components (`d`, `p`, `q`, ...) in a public JWKS endpoint.

### 16.1. Rotation is not merely swapping one key immediately

A sensible plan:

~~~text
T0: JWKS holds old public key (kid=old).
T1: Provider publishes new public key (kid=new) alongside old.
T2: Issuer starts signing new tokens with new private key.
T3: Still-valid old tokens still need old public key for verification.
T4: After max token lifetime + skew + cache policy elapses,
    provider retires old key per operational runbook.
~~~

If the provider drops the old key too early, tokens issued right before rotation fail with mass `401`s. If the resource server caches the old JWKS too long without refreshing, new tokens are rejected. Decoder libraries have varying cache/refetch policies; **never write tests assuming every unknown `kid` triggers an instant refresh**.

### 16.2. Key rotation cases to test

| Case | JWKS state | JWT | Expected |
| --- | --- | --- | --- |
| Old token, old key still present | old/new | old `kid`, old signature | Accepted if unexpired |
| New token, new key published | old/new | new `kid`, new signature | Accepted after JWKS refresh |
| New token before public key published | old only | new `kid` | 401 until valid key appears |
| Old key retired | new only | old `kid` | 401 once no longer trusted |
| Same `kid` with different key | key wrongly replaced | Signature mismatch | 401 |
| HS256 token in RS256 system | RSA JWKS | Header HS256 | 401 |
| JWKS endpoint outage | Cached key may remain | Old valid token | Outcome per configured cache policy |
| JWKS URL altered via token header | Trusted URL unchanged | Arbitrary `jku` | Attacker URL never called |

### 16.3. JWKS rotation tests should not rely on hidden caches

One testing pattern constructs a **fresh `JwtDecoder`** pointing to a mock JWKS configured for each case, or manages context/decoder lifecycles explicitly. Mutating a WireMock JWKS response between two requests while the decoder still caches the old keyset makes test outcomes depend on timing and cache state. Solutions:

- Isolate cases by decoder instance or dedicated context lifecycle.
- Or explicitly control cache TTL/refresh configuration and timing.
- Use distinct key IDs rather than silently swapping key material under the same `kid`.
- When testing JWKS outages, establish beforehand whether the cache is warm or cold.
- Emit safe rotation metadata in metrics/logs without ever logging full JWTs or private keys.

## 17. Testing When JWKS/IdP Is Unavailable

A resource server may need public keys upon encountering a new `kid`. When JWKS is unreachable, typical behaviors include:

1. If the decoder already cached the matching key, older tokens can still verify within cache policy limits.
2. If the decoder lacks the key, requests fail authentication, returning `401` or a controlled dependency error depending on entry point / exception mapping.
3. Concurrent cache-miss requests can create load spikes against the JWKS endpoint.
4. An IdP outage blocking new token issuance **need not** break already-valid access tokens if resource servers hold cached keys.

### Place tests at the right boundary

- **JWKS stub test:** simulate 503, delays, malformed JWK Sets, unsupported key types, and missing `kid`.
- **HTTP resource server test:** verify key-fetch errors never turn into "skip authentication."
- **Performance/reliability:** verify timeouts and caching when JWKS is down so threads never hang indefinitely.
- **Sandbox IdP test:** verify real discovery metadata and keys when permitted—never try to cause outages on a sandbox IdP.

Never degrade the API to decode-only claim trust when JWKS fails. **Fail closed** on authentication: if a new token's signature cannot be verified, never grant data access. You may return operational error metrics/responses for diagnostics without leaking secrets.

### Never make network calls to arbitrary `jku` headers

If a decoder trusts `jku` from a token header or allows arbitrary issuers/audiences in dynamic URLs without an allowlist, an attacker can coerce the API into querying internal metadata endpoints or their own fake JWKS. Trusted key sources must come strictly from server configuration/allowlists, never directly from untrusted JWT fields.

## 18. Token Confusion, Multi-Tenancy, and Custom Claims

A properly signed JWT can still be used **out of context**. Signature verification proves only that a payload was signed by a private key matching a trusted public key; all access decisions stay at the resource-server and application boundaries.

### 18.1. An ID token is not an API access token

Suppose a web client receives an ID token after login with `aud=frontend-client-id`. If `orders-api` fails to check audience and token type, that token could be replayed as an access token even though it was issued only to inform the client of login. This is **cross-JWT confusion**. Mitigations:

- Resource servers enforce dedicated expected audiences and issuers for access tokens.
- For providers emitting `typ`/`token_use`/`azp` or explicit token profiles, validate them per provider documentation when required.
- Never infer token type solely from payload fields like `email` or `sub`.
- Never accept tokens from another issuer merely because they share a JSON structure.
- Avoid passing OAuth2 ID tokens as bearer access tokens to backend APIs.

**A properly signed token must still receive `401` if issued for another audience.**

### 18.2. Multi-tenant trust has two layers

**Layer 1: issuer/token authentication.** Tokens for the right tenant/realm are verified against a trusted key source and allowed issuer.

**Layer 2: permissions on the tenant/business resource.** A `tenant_id=tenant-a` claim can be read by the resource server, yet the user must also be permitted to perform the requested action inside that tenant. If memberships can be revoked before JWT expiration, check live DB or authorization service state.

~~~text
Token A:
  iss=https://issuer-a.example.test
  aud=orders-api
  sub=user-123
  tenant_id=tenant-a
  scope=orders.read

Request:
  GET /api/orders?tenant=tenant-b

What NOT to do:
  accept tenant=b merely because the user has scope orders.read.

What MUST be done:
  enforce issuer/tenant validation and scope data queries
  strictly to the verified permitted tenant, never arbitrary query params.
~~~

In multi-issuer setups, never concatenate arbitrary `iss` strings into JWKS URLs. Every accepted issuer must sit in an **allowlist** paired with an issuer-specific decoder, key source, audience, and verified claim mapping.

### 18.3. Permission changes before token expiration

Suppose a user holds an `orders.write` token, has their permission revoked at minute three, while the token's `exp` remains valid for ten minutes. Depending on design:

- An offline resource server verifying signatures/claims may still honor the old scope until expiry.
- When immediate revocation is required, use session/version/revocation state, introspection, or online policy checks.
- A `jti` claim does not automatically create a denylist; state tracking and enforcement must be built explicitly.
- Refresh-token rotation or revocation does not automatically invalidate already-issued JWT access tokens without extra resource-server checks.
- User/tenant permission caches also need TTL/invalidation like any other data cache.

**Never promise "logout invalidates every JWT immediately" merely by clearing tokens from the browser.** Security tests must reflect actual guarantees.

## 19. Additional Tests: Missing Claims, Array Audiences, and Maximum Token Age

In Section 9's example, `requiredClaims` mandated `aud`, `exp`, `sub`, and `tenant_id`. A thorough integration suite tests **validly signed** tokens missing each of these claims.

### 19.1. Missing `exp` is a different test from expired

To build a JWT **without `exp`** in Nimbus, omit `expirationTime(...)` on `JWTClaimsSet.Builder`:

~~~java
JWTClaimsSet withoutExp = new JWTClaimsSet.Builder()
    .issuer(ISSUER)
    .subject("user-integration")
    .audience(AUDIENCE)
    .issueTime(new Date())
    .claim("scope", "orders.read")
    .claim("tenant_id", tenantA)
    .build();

SignedJWT jwt = new SignedJWT(
    new JWSHeader.Builder(JWSAlgorithm.RS256)
        .keyID(KID)
        .build(),
    withoutExp
);

jwt.sign(new RSASSASigner(
    (RSAPrivateKey) SIGNING_KEY.getPrivate()
));

assertThat(getOrders(jwt.serialize()).getStatusCode())
    .isEqualTo(HttpStatus.UNAUTHORIZED);
~~~

This snippet belongs **inside** Section 13's test class, reusing its declared constants and helpers. It tests the real required-`exp` policy; a token with `exp` 10 minutes in the past tests only the timestamp validator.

### 19.2. Audience can be an array

A token authorized for multiple resources may contain:

~~~json
{
  "aud": ["orders-api", "reports-api"]
}
~~~

Under Section 9's policy ("`aud` **contains** `orders-api`"), it is accepted. A token carrying only `["reports-api"]` must return `401`. If policy requires a **single exclusive audience** to restrict cross-resource token reuse, the validator must match the exact audience set rather than calling `contains`. This is an architectural choice with no single rule fitting every system.

### 19.3. `iat` and maximum lifetime

Suppose an IdP is misconfigured to issue access tokens with a 24-hour `exp` even though the API permits at most a 15-minute lifetime. Signature, issuer, and `aud` may all pass. If the API enforces a lifetime cap, add a custom validator:

~~~java
OAuth2TokenValidator<Jwt> maxLifetime = token -> {
    Instant issuedAt = token.getIssuedAt();
    Instant expiresAt = token.getExpiresAt();

    boolean acceptable = issuedAt != null
        && expiresAt != null
        && !expiresAt.isBefore(issuedAt)
        && !expiresAt.isAfter(
            issuedAt.plus(java.time.Duration.ofMinutes(15))
        );

    if (acceptable) {
        return OAuth2TokenValidatorResult.success();
    }

    return OAuth2TokenValidatorResult.failure(
        new OAuth2Error(
            "invalid_token",
            "JWT lifetime exceeds policy",
            null
        )
    );
};
~~~

This is an **optional policy**: IdPs vary in lifetime rules, and `iat` is not mandatory in every access-token format. Enforce it only when the issuer contract and business requirements call for it. If `iat` sits too far in the future, you may need a separate clock/skew-aware validator; max-lifetime alone will not catch a shifted `(iat, exp)` pair.

## 20. When Do You Need an IdP Sandbox or Testcontainers Keycloak?

Section 13 tests **real resource server code** using an RSA key and trusted JWKS stub. However, it does not prove that an external Authorization Server actually issues access tokens with the expected audience, scopes, claim names, signing algorithms, and metadata.

There are three clear scopes:

| Goal | Tool/environment | Evidence |
| --- | --- | --- |
| Endpoint scope/role rules | `MockMvc` + `jwt()` | Authorization logic, not signatures |
| Verify JWT, JWKS, and claims | Real signed JWT + WireMock JWKS + Spring Resource Server | Decoder/filters enforce token policy |
| Real IdP token issuance profile | IdP test server/container or approved sandbox | Real issuance/discovery/claim mapping of that IdP |

### 20.1. Keycloak/Testcontainers is valuable when IdP end-to-end behavior matters

A Keycloak container or test IdP instance helps verify:

- OAuth2 client credentials / authorization flows in test scope.
- Realm/client/scope configuration and real JWT claims.
- IdP-served JWKS/discovery metadata and key rotation behavior.
- How access tokens differ from ID tokens for clients and APIs.
- Issuer, audience, and scope mapping from test identity configurations.

However, booting a Keycloak container per JUnit method is heavy and unnecessary for testing a timestamp validator. Place IdP E2E tests in a dedicated integration suite with secure test realm/client/secret management and cleanup. Keep cryptographic negative tests and claim matrices on a fast, deterministic JWKS stub.

### 20.2. External sandboxes must be opt-in

If your organization uses a hosted SaaS IdP test tenant, enforce:

- Trusted sandbox issuer/realm, test client ID, and secrets in CI secret storage.
- Host/issuer allowlists so credentials are never sent to unintended environments.
- Least-privilege test accounts, bounded token lifetimes/roles, and non-sensitive data.
- Run frequency, quotas, and rate limits approved by the provider.
- No JWTs or refresh tokens printed to logs or test reports.
- Never brute-force, overload, or attack the sandbox.
- Classify IdP outages as **external dependency failures** rather than blindly blaming code regressions.

Never grab production tokens or hit a production IdP just to "test more realistically." Production paths carry strict access and monitoring policies.

### 20.3. Do not replace real JWT verification with a mocked IdP response

A stub returning `{"access_token":"abc.def.ghi"}` does not prove the Resource Server verifies JWTs. Such stubs fit the client token-acquisition boundary, whereas API JWT authentication requires genuinely signed tokens or a real IdP matching the chosen scope.

## 21. Combining PostgreSQL, Kafka, and Tokens in Business Integration Tests

Resource Server authorization is only the first gate. Afterward, the application may write to the DB, outbox, and Kafka. A key integration test verifies that **rejected requests produce zero side effects**.

~~~mermaid
flowchart LR
    U["HTTP request + Bearer JWT"] --> S["Spring Security"]
    S -->|"401 invalid token"| X["Does not enter business service"]
    S -->|"403 missing scope"| Y["No output created"]
    S -->|"Authorized"| B["OrderApplicationService"]
    B --> TX["PostgreSQL transaction"]
    TX --> ORD[("orders")]
    TX --> OUT[("outbox_events")]
    OUT --> K["Kafka publisher"]
~~~

### 21.1. Security + side-effect matrix

| Request | HTTP | PostgreSQL | Kafka/outbox |
| --- | --- | --- | --- |
| No bearer | 401 | No new order | No new event |
| Bad-signature token | 401 | No new order | No new event |
| Valid signature, wrong `aud` | 401 | No new order | No new event |
| Expired token | 401 | No new order | No new event |
| Valid token lacking `orders.write` | 403 | No new order | No new event |
| Valid token, write scope, wrong tenant ownership | 403/404 per policy | No other-tenant row modified | No wrong event |
| Valid token, write scope, business conditions met | 201/200 per contract | Correct tenant order written | Matching outbox event |
| Valid token, constraint/gateway failure | Per error contract | Transaction rolls back cleanly | No wrongly committed event |

In `RANDOM_PORT` HTTP tests, the server thread manages its own transactions. `@Transactional` on the JUnit method **never rolls back** server-committed data. Seed committed fixtures beforehand with distinct request IDs/tenants and clean up by owner key. If a background publisher runs concurrently, wait for the expected event/offset or disable the publisher via a real config flag **only in tests not verifying Kafka**, avoiding races.

### 21.2. What identity should Kafka messages carry?

Never drop raw bearer tokens into Kafka events: tokens expire, carry sensitive claims, and target a different audience. If downstream consumers need actor attribution, store verified **subject ID/tenant/correlation** limited to audit policy fields, or use explicit token exchange/delegation contracts when upstream user authorization is genuinely needed.

Never let a Kafka consumer treat `sub` inside an event payload as a verified JWT; events have their own contract and trust boundary. If messages themselves are signed, that is a separate message-signing mechanism rather than inherited HTTP access-token trust.

### 21.3. Do not use MockMvc `jwt()` to prove no side effects on invalid signatures

A controller request sent with `jwt()` already holds an `Authentication` before security filters decode any token. Claiming "no DB write on wrong issuer" is meaningless if the request failed for missing scope or never ran the decoder. For **invalid signature/issuer/audience/exp**, use the real-JWT HTTP setup from Section 13 to prove the security filter rejects the request before the business layer causes side effects.

## 22. Common Pitfalls and How to Diagnose Them

| Symptom | Common cause | How to check |
| --- | --- | --- |
| Payload-tampered token still accepted | Decode-only logic or mocked decoder in IT | Enable real decoder, test tampered JWT |
| Validly signed token from another realm passes | Missing issuer validation | Pin `iss`, test wrong realm |
| Token for API B calls API A | Missing `aud` validator | Enforce API-specific audience |
| Client ID token works as access token | Token confusion | Verify `aud` and token profile |
| Token expired 1 second ago passes | Allowed clock skew | Test clearly expired token, define skew policy |
| Token missing `exp` passes | Validator checks `exp` only when present | Add required-`exp` validator |
| Future `nbf` passes | Timestamp validator absent or mocked | Real signed token with `nbf` +10 min |
| Valid `scope` yet API returns 403 | Authority mapping uses different claim source | Inspect converter config and `SCOPE_` |
| Valid token yet tenant B sees A's data | Checked scope, omitted ownership | Filter SQL by verified tenant |
| Request without token enters endpoint | Wrong `SecurityFilterChain` match / `permitAll` | Test HTTP 401 and URL mappings |
| New JWK after rotation returns 401 | Decoder cache stale or `kid` mismatch | Test keys/decoder lifecycle explicitly |
| JWK outage causes mass errors | Missing cache/timeout configuration | Test warm/cold cache and fail-closed |
| HS256 JWT accepted in RS256 API | Algorithm confusion | Configure `alg` allowlist, negative test |
| App fetches keys from token header URL | Broken trust / JWK injection / SSRF | Use only server-configured JWKS |
| `jwt()` test always 200 despite wrong `iss` | Post-processor bypasses decoder | Real signed-token test |
| Passes alone in CI, fails in suite | Test key/JWKS/container lifecycle, shared data | Unique resources and proper `@DirtiesContext` |
| HTTP test misses DB fixture | Fixture uncommitted inside JUnit tx | Commit before server request |
| Security tests fail on IdP sandbox | External downtime/quota/secret | Separate local vs. external suites |
| JWT appears in CI logs | Debug logs dump raw `Authorization` | Redact/mask, log metadata only |
| Revoked user's token still works | No revocation policy | Short TTL/introspection/session versioning |

### A layered investigation workflow

1. Verify whether the request actually traversed the Spring Security filter chain or the test used `jwt()`/`@WithMockUser`.
2. Inspect the selected decoder, confirm the JWKS URL comes from trusted config, and verify the signing algorithm allowlist.
3. For real signed tokens, isolate whether failure occurred at signature, issuer, audience, or timestamps—without logging full bearer tokens.
4. If authenticated yet returning `403`, check scopes/authorities and resource ownership.
5. If User A reads Tenant B's data, inspect query/DB authorization; passing signature checks never fixes data scoping.
6. If failing only in the full suite, check context caching, WireMock key servers, container lifecycles, and shared fixtures.
7. If failing only against an IdP sandbox, inspect issuer, keys, claim mappings, clock skew, and quotas instead of weakening unit tests to hide it.

## 23. Exercise: Securing a Multi-Tenant Orders API

A system exposes:

- `GET /api/orders`: requires `orders.read`; returns only orders belonging to the authorized tenant.
- `POST /api/orders`: requires `orders.write`; writes order + outbox to PostgreSQL.
- JWTs from issuer `https://login.example.test/realms/orders`, audience `orders-api`, RS256-signed, carrying `sub`, `tenant_id`, `scope`, `exp`.
- API reads keys from a configured JWKS endpoint.
- Outbox publisher sends `OrderCreated` events to Kafka.
- Two tenants `A` and `B`, two users; one user just had write permission revoked.

### Tasks

1. Why must the API never merely Base64URL-decode the token and read `tenant_id`?
2. Should a token from another realm with identical `sub`/`scope` be accepted? Explain the issuer's role.
3. Should a valid token with `aud=["payments-api"]` read the Orders API?
4. Write an `exp`/`nbf` policy with 30-second clock skew; design a clearly expired token and a clearly not-yet-valid token for non-flaky tests.
5. Configure `NimbusJwtDecoder` trusting only RS256 and validating issuer, audience, and mandatory expiry.
6. Write one `MockMvc jwt()` case for `orders.read` → 200 and missing read scope → 403; state its limitations.
7. Use test RSA keys + WireMock JWKS to verify tampered signature and wrong key → 401.
8. Use PostgreSQL Testcontainers with tenant A/B rows and verify a tenant A token cannot read or write B's rows.
9. For POST with an invalid token or missing scope, assert zero committed orders or outbox events.
10. Design a key rotation test with old/new `kid`s and explicit decoder cache lifecycle.
11. If a user loses write access while their JWT remains unexpired, explain an appropriate revocation policy.
12. Classify which cases run on every PR vs. which belong to IdP sandbox or reliability suites.

### Answer Guide

| Question | Approach |
| --- | --- |
| Decode-only | No signature verification; attackers can forge claims |
| Wrong issuer | Reject even if key or JSON looks plausible |
| Wrong audience | 401 because the token was not issued for Orders API |
| Exp/nbf | Use real validator, test ±10 minutes offset, small skew policy |
| Decoder | Trusted JWKS URL, RS256 allowlist, issuer + `aud` + required `exp` |
| MockMvc | Tests authority rules, does not verify real signatures |
| Real JWT | Nimbus `SignedJWT` RSA-signed, public JWK on stub, real HTTP bearer |
| Tenant | Query filtered by verified tenant, test two-tenant fixture |
| Side effects | 401/403 commits no order/outbox and emits no Kafka event |
| Rotation | Old/new JWK overlap, separate decoder cache per test |
| Revocation | Introspection/denylist/session version/short access lifetime per SLA |
| CI | Local deterministic on every PR; IdP sandbox with dedicated permissions and cadence |

### Test-flaw analysis exercise

A colleague writes:

~~~java
@Test
void rejectsWrongIssuer() throws Exception {
    mvc.perform(get("/api/orders")
        .with(jwt().jwt(token ->
            token.claim("iss", "https://evil.example.test")
        ))
    ).andExpect(status().isUnauthorized());
}
~~~

Why doesn't this test guarantee issuer validation? `jwt()` **never invokes `JwtDecoder`**; the request already received a synthetic `Authentication`. Even if the request returns `401` due to another security filter or broken test config, it still does not prove the issuer validator ran. The right way to test issuer validation is to sign a real JWT with valid signature, timestamps, and audience but a wrong `iss`, send it in the `Bearer` header through the real resource server, and assert `401`.

## 24. Pre-CI Checklist for Reviewing JWT Integration Tests

- [ ] Distinguished JWT decoding, signature verification, claim validation, and authorization.
- [ ] Resource server accepts only approved JWS algorithms; `alg=none` is disallowed.
- [ ] Public keys come from a configured trusted JWKS source, never an arbitrary URL in the token header.
- [ ] Tested a JWT signed with the matching test private key and verified the accepted path succeeds.
- [ ] Tested payload modification after signing → 401.
- [ ] Tested wrong private key or invalid `kid` → 401.
- [ ] Tested unsupported algorithms → 401 when part of policy.
- [ ] Tested wrong issuer even with valid signature → 401.
- [ ] Tested wrong or missing audience even with valid signature → 401 per policy.
- [ ] Tested expired tokens and future `nbf` well clear of clock skew.
- [ ] If `exp` is mandatory, tested a token missing `exp`, not just an expired `exp`.
- [ ] `iat`/maximum lifetime tested separately if required by contract.
- [ ] Clock skew is small and intentional, and boundary tests use a fixed clock.
- [ ] Access tokens and ID tokens cannot be used interchangeably due to missing audience/profile checks.
- [ ] Valid tokens missing scope return 403, never conflated with invalid-token 401.
- [ ] Scope/role authorities map per the real issuer contract.
- [ ] Tenant/row authorization does not rely solely on endpoint permissions.
- [ ] Tested tenant A cannot see tenant B's data on real PostgreSQL.
- [ ] Invalid tokens or missing permissions cause zero DB/outbox/Kafka commits.
- [ ] Never used `jwt()`/`@WithMockUser` to claim RSA signatures were verified.
- [ ] Integration tests use a real `NimbusJwtDecoder` and a dynamic-port public JWKS stub.
- [ ] Test private keys never live in the repository as production credentials or shared secrets.
- [ ] JWKS rotation, key caching, and outages are tested within system scope.
- [ ] JUnit HTTP tests do not rely on `@Transactional` to assume server transactions roll back.
- [ ] Fixtures and keys have clear ownership so parallel CI tests never collide.
- [ ] Spring TestContext and container/stub lifecycles never keep dead endpoints cached.
- [ ] No JWTs/bearer tokens, private keys, ID tokens, or sensitive data appear in CI logs.
- [ ] IdP sandbox tests are approved/opt-in and do not tie every PR to external uptime.
- [ ] Each test documents which rules it proved and which boundaries remain untested.

**Core principle:** A JWT is trustworthy only when the resource server **verifies the signature against a trusted key**, **validates issuer and audience**, **enforces timestamp policies**, and then **enforces scopes and data ownership**. Spring Security's `jwt()` helper is useful for authorization, not cryptographic proof. To test the real authentication path, send **genuinely RSA-signed JWTs** over HTTP to a Spring Boot Resource Server running a real `NimbusJwtDecoder` and a trusted JWKS stub, and verify PostgreSQL and side effects whether requests are accepted or rejected. Multi-layered evidence like this catches token confusion, issuer/audience drift, expired-token bugs, and authorization gaps before they become production incidents.
