# Integrating OAuth2 or OIDC in an Appropriate Test Environment

> **Chapter:** Authentication and Authorization  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI test suites.

An API can pass hundreds of `@WithMockUser` tests and still fail on deployment: tokens issued by the Identity Provider have a mismatched `issuer`, JWKS keys rotate while the resource server keeps a stale cache, a valid JWT for application **A** is accepted by API **B**, or a user in one tenant reads another tenant's orders. Those bugs happen **at the seams** connecting OAuth2/OIDC protocols, Spring Security filters, identity issuance, and business data; a mocked security context cannot prove them.

Conversely, you should not boot a real Keycloak or Identity Provider for every controller validation test. There are multiple appropriate testing levels—from mock principals for local authorization rules, to real JWTs signed with test keys and HTTP-served JWKS, up to OIDC Authorization Code/PKCE against an Identity Provider in Testcontainers. This lesson guides you in choosing the **smallest integration scope that still exercises the risky boundaries**.

## Learning Objectives

After this lesson, you can:

1. Distinguish **OAuth 2.0 access delegation** from **OpenID Connect (OIDC) identity authentication**, and access tokens from ID tokens.
2. Trace the flows of `Authorization Code + PKCE`, `Client Credentials`, JWT resource servers, and opaque-token introspection.
3. Choose among `@WithMockUser`, `SecurityMockMvcRequestPostProcessors.jwt()`, a JWKS HTTP stub, an IdP sandbox / Keycloak Testcontainers, or a staging provider to fit the test goal.
4. Configure Spring Security Resource Server to verify signatures, algorithms, issuer, audience, expiry, scopes, and tenancy claims; prove **`401` differs from `403`**.
5. Write JUnit 5 + `@SpringBootTest(RANDOM_PORT)` tests using **genuinely signed** JWTs, a test-controlled JWKS endpoint, and PostgreSQL Testcontainers to verify tenant authorization.
6. Test JWKS key rotation, caching, IdP outages, timeouts, forged tokens, missing claims, invalid key IDs, and replay mitigations within scope.
7. Test OAuth2 Login / OIDC discovery, redirect URIs, `state`, `nonce`, PKCE, cookies/sessions, and token exchange over real browser/server flows.
8. Design CI-stable tests without production secrets, without unconditionally disabling TLS/CSRF, and with a clear evidence matrix.

## 1. Running Scenario: An Orders API with Users and Tenants

Suppose the Orders platform provides:

- `GET /api/orders/{id}`: users with scope `orders.read` may read only orders belonging to their own tenant.
- `POST /api/orders`: requires scope `orders.write`; the service checks inventory and writes order + outbox to PostgreSQL; a worker can publish to Kafka post-commit.
- `GET /api/me`: returns identity and scopes from the access token **already verified by the resource server**.
- A web frontend uses OIDC login to send users to the IdP; the frontend maintains its own session/cookie, while the Orders API is protected by Bearer access tokens.

```mermaid
flowchart LR
    U["Browser / mobile / service client"] -->|"Authorization Code + PKCE / client credentials"| IDP["Identity Provider / Authorization Server"]
    IDP -->|"ID token (OIDC) + access token"| U
    U -->|"Authorization: Bearer access_token"| API["Spring Security filter chain"]
    API -->|"Verify signature, iss, aud, exp, scopes"| JWK["JWKS endpoint / key cache"]
    API --> C["OrderController"]
    C --> S["OrderService + tenant policy"]
    S --> DB[("PostgreSQL")]
    S -.-> OUT["Outbox / Kafka"]
```

**Important rule:** A Resource Server **should not use an OIDC ID token as a Bearer access token** merely because both can be JWTs. An ID token is issued for the **client to verify a login session**; an access token is issued for the **API to check access rights**. Their purposes, audiences, claims, and validation rules differ.

### Questions to verify independently

| Question | What must run for real | What can be replaced |
|---|---|---|
| Does the controller map body and status right with a principal? | Spring MVC, controller | Principal/mock service |
| Does the filter reject a forged JWT signature? | Bearer filter, `JwtDecoder`, JWS verification | IdP via test JWKS server |
| Is a token issued for another API rejected? | Real audience validator | Provider via stub keys |
| What if a token has valid scope yet wrong tenant? | Filter, policy service, real PostgreSQL | IdP via validly signed test token |
| Does OIDC login enforce `state`, `nonce`, and PKCE? | Browser/session/cookie + OAuth2 client + IdP protocol | Test/sandbox IdP instead of production |
| Does Client Credentials fetch real tokens? | Client registration, HTTP token endpoint, OAuth2 client manager | Controlled Authorization Server |
| Do JWKS rotation or IdP outages make the API fail-open? | Resource server decoder + HTTP JWKS/client cache | Fault-injected IdP |
| Did the user create an order yet Kafka has no event? | HTTP/service/PostgreSQL/outbox | Kafka requires its own test if not started |

## 2. OAuth2 and OIDC Are Not the Same Protocol

**OAuth 2.0** focuses on granting and exercising access: an authorization server issues access tokens so a client can call protected resources. **OIDC** builds on top of OAuth2, adding an authentication layer such as `id_token`, the `openid` scope, UserInfo, discovery, and rules for `nonce`, claims, and client validation.

| Concept | Role and meaning | What tests must observe |
|---|---|---|
| **Resource owner / end user** | Subject granting access or logging in | Login/consent policies if in scenario |
| **OAuth2 client** | Application requesting access tokens | Client ID, authentication, scopes, redirect URI, PKCE |
| **Authorization Server / IdP** | Issues tokens; operates authorize/token/JWKS | Issuer, token endpoint, key rotation, grant policies |
| **Resource Server** | API receiving Bearer tokens and deciding access | Signature/introspection, claims, scopes, business ownership |
| **Access token** | Resource access credential (JWT or opaque) | Signature/introspection, audience, issuer, expiry, scope |
| **ID token (OIDC)** | User login session assertion for the client | Issuer, client audience, `nonce`/`exp`, and OIDC validation |
| **Refresh token** | Lets a client obtain new access tokens per policy | Secure storage, rotation/revocation, grant restrictions |
| **JWKS** | Public key list for verifying JWS signatures | `kid`, algorithms/keys, caching, rotation/outage |
| **Scope** | Permissions granted to the client/token | Authority mapping; never replaces tenant ownership |
| **Role/permission** | Application policies, located in IdP or DB | Proper mapping, tenant/object scoping |

Never assume every access token is a JWT. Many IdPs issue **opaque access tokens** requiring introspection; a resource server cannot validate JWT signatures on a token lacking JWS structure.

### A properly signed token is not enough to read data

A valid JWT might contain:

```json
{
  "iss": "https://login.example.test/realms/orders",
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "tenant_id": "tenant-a",
  "iat": 1760000000,
  "exp": 1760000300
}
```

These sample claims are illustrative; timestamps are placeholder numbers, not valid fixtures for actual test dates. Checks to verify **independently**: signature/`alg`/`kid`, issuer, audience, expiry/`nbf`, `orders.read` permission, and **whether the requested order belongs to `tenant-a`**. A valid token **does not** by default grant read access to every order ID.

## 3. OAuth2/OIDC Flows to Model Accurately

### Authorization Code + PKCE for interactive users

```mermaid
sequenceDiagram
    participant B as Browser / public client
    participant C as OAuth2 client / app
    participant IDP as Authorization Server / OIDC
    B->>C: Start login
    C->>C: Generate state, nonce (OIDC), code_verifier, code_challenge
    C-->>B: Redirect authorize URL + state + PKCE challenge
    B->>IDP: User login + consent (per config)
    IDP-->>B: Redirect to redirect_uri with code and state
    B->>C: Callback?code=...&state=...
    C->>C: Verify state matches initial session
    C->>IDP: POST /token with code, verifier, client auth if needed
    IDP-->>C: Access token, ID token if OIDC, optional refresh token
    C->>C: Validate ID token issuer/audience/nonce/exp
    C-->>B: Create app session / return login outcome
```

`state` binds the callback to the login transaction, guarding against CSRF/login injection. `nonce` binds the ID token to the authentication request when required by OIDC. **PKCE** binds the authorization code to a per-session secret `code_verifier`: the server verifies `S256(code_verifier)` matches the original challenge. Never treat "the client has a secret" as a reason to drop `state`/PKCE when the flow requires them.

### Client Credentials for machine-to-machine

```text
service A --POST /token grant_type=client_credentials--> IdP
service A <-- access_token (scope=inventory.read) ----- IdP
service A --GET /inventory Authorization: Bearer token--> service B
service B --verify token or introspect--> permit/deny
```

There is no end-user login or ID token by default in Client Credentials. The token can represent **client identity** rather than a user, so authorization must not blindly assume `sub` is an email or username.

### Refresh tokens

Refresh tokens are sensitive credentials held by the client per policy. Tests may need to cover refresh grants, token rotation, revoked refresh tokens, and concurrency when multiple requests encounter an expired access token simultaneously. Never store refresh tokens in Git fixtures or logs. Resource Servers normally **do not directly accept refresh tokens** on protected endpoints.

### Flows not to adopt by default in modern tests

`Implicit grant` and `Resource Owner Password Credentials` are not recommended defaults for new clients; avoid designing tests that depend on legacy grants merely because acquiring tokens seems convenient. Test the flows your architecture actually uses under strict security policies.

## 4. Integration Levels: Pick the Right Test Double

| Level | Tools | What is verified | What remains unverified |
|---|---|---|---|
| **L0: authorization unit** | Call policy function with mock identity/scopes | Policy logic / decision table | Spring filters, JWT, IdP, database |
| **L1: MVC security slice** | `@WebMvcTest` + `@WithMockUser`/`jwt()` | Mappings, CSRF/security rules present in slice, controller | Real JWT/JWKS crypto, HTTPS IdP |
| **L2: Spring resource-server integration** | `@SpringBootTest` + real JWT signed with test RSA key + JWKS HTTP stub | Bearer filter, JWS signature, issuer/audience, scope mapping | Real OIDC login / token issuance |
| **L3: API + persistence** | `RANDOM_PORT` + L2 + PostgreSQL Testcontainers | HTTP socket, `SecurityFilterChain`, tenant ownership, committed DB effects | Kafka / live IdP if not run |
| **L4: OAuth2/OIDC flow** | Keycloak Testcontainers or protocol-compliant test IdP | Discovery, authorize/callback, token exchange, session, PKCE/`nonce` per flow | Production IdP federation / HA |
| **L5: provider sandbox/contract** | Staging/sandbox IdP with test accounts/realm | Token format / connection config compatible with externally operated IdP | Production IdP SLAs, outages |

**Core decision:** When verifying **whether a controller returns `403` on missing scope**, a mock principal is reasonable. When verifying **whether a bad-signature JWT is rejected**, send a real token in `Authorization` to a real decoder. When verifying **authorization code/PKCE**, a JWKS stub is **insufficient** because it runs neither authorize/token endpoints nor sessions.

### Test names do not manufacture proof

`OrdersSecurityIntegrationTest` using `@MockitoBean JwtDecoder` returning a canned valid `Jwt` proves only filter wiring and policy over mocked output; it **does not prove** signature verification or issuer/audience validation. Similarly, calling `controller.getOrder(userId)` directly bypasses `SecurityFilterChain`; use `MockMvc` or real HTTP according to the boundary.

## 5. HTTP Statuses and Authentication Errors to Distinguish

| Input | Typical outcome | Why |
|---|---|---|
| Missing access token on protected endpoint | `401 Unauthorized` | Unauthenticated |
| Bearer token with bad signature, expired, wrong issuer/audience | `401` | Invalid token |
| Valid token lacking scope/authority | `403 Forbidden` | Authenticated but insufficient permissions |
| Valid token and scope, order belongs to another tenant | `403` or `404` per policy | Object/tenant access denied |
| OIDC callback missing `state` or wrong `nonce` | Login fails; error/redirect per OAuth2 client | Must not create a valid login session |
| IdP JWKS unreachable when decoder needs keys | Authentication failure or controlled service error | Never fail-open and trust unverified tokens |

HTTP `401` may include `WWW-Authenticate: Bearer ...` per standards and Spring Security config; `403` may return `insufficient_scope` when appropriate. Never couple tests to exact error message text unless fixed by API contract. More importantly: **zero protected side effects** may occur when the access token is invalid or permissions are lacking.

### 404 to conceal object existence

If tenant A requests an order ID belonging to tenant B, the API may choose `404 Not Found` to avoid disclosing that the object exists. That is a valid policy when clearly defined; tests must ensure queries/authorization **return neither body nor metadata for B**. Do not label 404 "broken security" merely because 403 is another option.

## 6. Designing JWT Validation: Signature Is One Condition, Not the Whole Contract

A Spring JWT Resource Server must validate:

| Group | Example | Risk if omitted |
|---|---|---|
| Signature/algorithms | RS256 or ES256 allowed by policy; `kid` picks valid key | Accepting forged JWTs or disallowed algorithms |
| Trusted origin | `iss` matches IdP/realm | Accepting tokens from other organizations/realms |
| Intended recipient | `aud` contains `orders-api` | Access tokens for other APIs misused here |
| Time | `exp`, `nbf`, `iat` per rules | Expired or not-yet-valid tokens accepted |
| Scope/authority | `orders.read`, `orders.write` | Accessing endpoints without permission |
| Subject/client | `sub`, `client_id`, or `azp` per grant | Mistaking a machine token for an end user |
| Tenant/owner | Verified `tenant_id` + DB mapping | Cross-tenant access / IDOR |
| Token type/profile | Access token vs. ID token, `typ` when required by profile | Token substitution |
| Revocation | Opaque introspection or dedicated revocation check for self-contained JWTs | Revoked tokens stay valid until `exp` |

### Never trust claims echoed in the request body

If the verified JWT says `tenant_id=tenant-a` yet the client sends JSON `{"tenantId":"tenant-b"}`, the service must never take tenant authority from the body. Tenant ownership checks must rely on the **authenticated principal** and real policies/DB ACLs—not post-filtering after reading another tenant's rows.

### Clock skew

JWT decoders may permit minor clock skew when evaluating `exp`/`nbf`. Expiry tests must use timestamps clearly **beyond** that tolerance or configure a controlled test clock/validator per contract. A token expired by only 1 second can pass under a 60-second skew allowance; do not mistake that for a broken decoder.

## 7. Spring Security Resource Server: Enabling the Bearer Filter and Protecting Endpoints

For an Orders API using **JWT Bearer access tokens** without cookie-based session authentication, an illustrative configuration:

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
class ApiSecurityConfiguration {
    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {
        http
            .sessionManagement(s ->
                s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .requestMatchers(
                    HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(
                    HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Explicit scope limitation:** disabling CSRF here is valid only for a **stateless API** using Bearer tokens in `Authorization` headers without browser-sent cookies. If the same app hosts `oauth2Login`, form login, or cookie auth, disabling CSRF globally introduces vulnerabilities. Partition `SecurityFilterChain`s using `securityMatcher`, keep CSRF active on session/cookie routes, and verify with HTTP tests.

Spring Security's default resource-server JWT converter typically maps `scope`/`scp` claims to `SCOPE_`-prefixed authorities. When a provider uses custom claims like `realm_access.roles`, configure an explicit `JwtAuthenticationConverter`; **never assume a roles claim automatically turns into `ROLE_ADMIN`**. Client Credentials tokens may also omit user roles entirely.

### What happens when no bearer token is sent?

`GET /api/orders/{id}` without `Authorization` must be blocked **before** invoking business services. For mutations, verify **zero rows/outbox entries** are created when tokens are invalid; HTTP `401` alone does not prove every internal path is properly guarded.

### `@PreAuthorize` complements, rather than replaces, tenant-scoped queries

`@PreAuthorize("hasAuthority('SCOPE_orders.read')")` guards the service method, yet **object ownership** must still constrain queries and authorization policies. Running `SELECT * FROM orders WHERE id=?` and returning rows to anyone holding `orders.read` leaves **Broken Object Level Authorization (BOLA/IDOR)**.

## 8. `JwtDecoder`: Checking Issuer, Signature, and Audience Together

Spring Resource Server can auto-configure a decoder from `issuer-uri` and/or `jwk-set-uri`. For clarity in this lesson, we declare an explicit `JwtDecoder` so **audience validation is never omitted**:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;

@Configuration
class JwtValidationConfiguration {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${security.jwt.issuer}") String issuer,
            @Value("${security.jwt.jwk-set-uri}") String jwksUri) {

        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(jwksUri)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> expectedAudience = jwt ->
            jwt.getAudience().contains("orders-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Wrong access-token audience",
                        null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(issuer),
                expectedAudience));
        return decoder;
    }
}
```

**Notable details:**

- `jwsAlgorithm(RS256)` locks down the signature algorithm expected by the decoder; it **never** blindly trusts whatever `alg` a token declares.
- `withJwkSetUri(...)` downloads **public keys** from the JWKS endpoint, using `kid` and decoder logic to pick verification keys. Private signing keys **never live inside the resource server**.
- `JwtValidators.createDefaultWithIssuer(issuer)` pairs issuer checks with Spring Security's default timestamp validators; audience validation is added separately.
- `security.jwt.issuer` and `security.jwt.jwk-set-uri` are **custom properties defined by this example**, not Spring Boot built-in property names. Real apps can use Boot's resource-server properties alongside an audience validator/auto-configuration appropriate for their version, avoiding duplicate conflicting decoders.
- When supporting multiple issuers or realms, never add arbitrary values to an open allowlist; configure per-issuer resolvers/trust policies and validate keys, audiences, and tenancy per boundary.

### Avoiding startup IdP dependency via discovery

Configuring only `issuer-uri` in some setups causes Spring to execute **OIDC/OAuth2 metadata discovery** at decoder construction or on the first request depending on version. An IdP outage can break startup or first requests. When both JWKS URI and issuer are known, configuring them explicitly reduces startup discovery coupling—while still requiring JWKS key fetching/refreshing.

In production, access JWKS and discovery over HTTPS with proper trust policies. In integration tests, a **loopback-only** HTTP JWKS server works cleanly to test signatures and claims without coupling TLS into the same test; verify TLS/redirects/SSRF for IdP connections separately.

## 9. JWT Test Data: Dedicated Keypair and Relative Expiration

A **cryptographic verification** suite needs:

1. A test RSA keypair, with the **private key strictly in the test signer**.
2. A JWKS exposing only the public key (no `d`, `p`, `q`, or other private parameters).
3. Signed JWTs whose `kid` matches the public key in JWKS.
4. Negative tokens: bad signature, wrong issuer, wrong audience, expired, missing scope, and wrong tenant.
5. Protected endpoints running the real Bearer filter and decoder—never a mocked `JwtDecoder`.

### Generating RSA/JWKS and test tokens with Nimbus

This is **fixture code** using Nimbus JOSE + JWT, typically present alongside Spring Security JWT (verify actual test dependencies in your project):

```java
import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.Date;

final class JwtTestIssuer {
    private JwtTestIssuer() {}

    static KeyPair newRsaKeys() {
        try {
            var gen = KeyPairGenerator.getInstance("RSA");
            gen.initialize(2048);
            return gen.generateKeyPair();
        } catch (Exception e) {
            throw new IllegalStateException("Cannot create test RSA key", e);
        }
    }

    static String jwksJson(KeyPair pair, String kid) {
        RSAKey publicJwk = new RSAKey.Builder(
                (RSAPublicKey) pair.getPublic())
            .keyID(kid)
            .algorithm(JWSAlgorithm.RS256)
            .build();
        return new JWKSet(publicJwk).toString();
    }

    static String sign(
            PrivateKey privateKey, String kid,
            String issuer, String audience, String subject,
            String tenant, String scope, Instant expiresAt)
            throws JOSEException {
        Instant now = Instant.now();
        JWTClaimsSet claims = new JWTClaimsSet.Builder()
            .issuer(issuer)
            .audience(audience)
            .subject(subject)
            .claim("tenant_id", tenant)
            .claim("scope", scope)
            .issueTime(Date.from(now))
            .expirationTime(Date.from(expiresAt))
            .build();

        SignedJWT token = new SignedJWT(
            new JWSHeader.Builder(JWSAlgorithm.RS256)
                .type(JOSEObjectType.JWT)
                .keyID(kid)
                .build(),
            claims);
        token.sign(new RSASSASigner(privateKey));
        return token.serialize();
    }
}
```

**Never hardcode a production JWT into test resources.** Generating synthetic keypairs and tokens per test run keeps `exp` relative to execution time, prevents leaked credentials, and avoids stale hard-coded timestamps. For negative `exp` tests, set expiration **clearly in the past** (e.g., 10 minutes ago), outside decoder clock skew tolerance.

When testing key rotation, keep **two keypairs with distinct `kid`s**, update the served JWKS explicitly, and ensure the real decoder refreshes keys per its cache policy; never use an unverified token as proof of rotation.

## 10. Real Business Services Must Enforce Tenant Access Themselves

Rather than stopping at `hasAuthority(...)`, build a GET order endpoint taking `tenant_id` from the verified principal.

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderView(UUID id, String status, long totalAmount) {}

@Service
class SecuredOrderQuery {
    private final JdbcTemplate jdbc;

    SecuredOrderQuery(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(readOnly = true)
    public Optional<OrderView> findForTenant(
            UUID orderId, String tenantId) {
        return jdbc.query(
            """
            SELECT id, status, total_amount
              FROM orders
             WHERE id = ? AND tenant_id = ?
            """,
            (rs, row) -> new OrderView(
                rs.getObject("id", UUID.class),
                rs.getString("status"),
                rs.getLong("total_amount")),
            orderId, tenantId
        ).stream().findFirst();
    }
}
```

Illustrative controller:

```java
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class SecuredOrderController {
    private final SecuredOrderQuery query;

    SecuredOrderController(SecuredOrderQuery query) {
        this.query = query;
    }

    @GetMapping("/{orderId}")
    ResponseEntity<OrderView> get(
            @PathVariable UUID orderId,
            @AuthenticationPrincipal Jwt jwt) {
        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            return ResponseEntity.status(403).build();
        }
        return query.findForTenant(orderId, tenantId)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

**Prerequisites:** Section 7's `SecurityFilterChain` must guard `/api/orders/**`, tokens must be decoded/verified via a real `JwtDecoder`, and `orders(id, tenant_id, status, total_amount)` must be created by an appropriate migration.

Filtering `WHERE tenant_id=?` enforces object-level constraints right inside the DB query. If an architecture has multiple tenant sources, cross-tenant admin rights, or complex ownership, the business service needs a dedicated authorization policy testable both directly and over real HTTP; never blindly propagate `tenant_id` claims while bypassing business rules.

### Why not take the tenant from the path or body?

An endpoint like `GET /api/tenants/tenant-b/orders/{id}` may take a tenant in the path **only if** the policy verifies the principal is permitted to access that tenant. If code queries directly by the path tenant without binding it to the principal, a Tenant A user simply edits the URL to read Tenant B.

## 11. What Is a JWT/JWKS Stub, and What Is It Not?

An **HTTP JWKS stub** serves only public keys to the resource server decoder. It tests real JWS access tokens and cryptographic validation **without calling a live IdP**.

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Orders HTTP server
    participant D as JwtDecoder
    participant W as JWKS HTTP stub
    participant DB as PostgreSQL
    T->>T: Generate RSA keypair + sign test access token
    T->>S: GET /api/orders/{id}, Bearer JWT
    S->>D: Decode + validate token
    D->>W: GET /jwks (first time or refresh)
    W-->>D: Public RSA JWK, kid=test-key-1
    D-->>S: Principal, iss/aud/scope/tenant validated
    S->>DB: Query order by id and tenant_id
    DB-->>S: Row if belonging to tenant
    S-->>T: 200 or 404/403
```

**What it still does not prove:** OIDC login, `/authorize`, token exchange, user consent, refresh tokens, IdP sessions, SSO/logout, federation, or production TLS endpoint trust. To verify those, use a protocol-capable test IdP or approved sandbox.

## 12. JUnit 5 Integration Test: HTTP JWKS + Bearer JWT + Real PostgreSQL

The test below combines three boundaries:

- **Real inbound HTTP** via Spring Boot `RANDOM_PORT`.
- **Real JWT signature/issuer/audience/scope** via `SecurityFilterChain`, `NimbusJwtDecoder`, and a dynamic-port JWKS stub.
- **Real DB authorization** via `JdbcTemplate` and PostgreSQL Testcontainers: Tenant A reads Order A and cannot read Order B.

It neither replaces `JwtDecoder` with Mockito nor uses `SecurityMockMvcRequestPostProcessors.jwt()`. The keypair is test-only; only the public key appears in JWKS responses.

### Sample integration test class

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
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

import java.security.KeyPair;
import java.time.Instant;
import java.util.UUID;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrdersResourceServerIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    static final String KID = "rsa-test-1";
    static final KeyPair signingKeys = JwtTestIssuer.newRsaKeys();
    static final WireMockServer jwks =
        new WireMockServer(options().dynamicPort());

    static {
        jwks.start();
        jwks.stubFor(get(urlEqualTo("/jwks")).willReturn(
            okJson(JwtTestIssuer.jwksJson(signingKeys, KID))));
    }

    static String issuer() {
        return jwks.baseUrl() + "/realms/orders-it";
    }

    @DynamicPropertySource
    static void configureApp(DynamicPropertyRegistry p) {
        p.add("spring.datasource.url", postgres::getJdbcUrl);
        p.add("spring.datasource.username", postgres::getUsername);
        p.add("spring.datasource.password", postgres::getPassword);
        p.add("security.jwt.issuer", OrdersResourceServerIT::issuer);
        p.add("security.jwt.jwk-set-uri",
            () -> jwks.baseUrl() + "/jwks");
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    static String signedToken(
            String scope, String tenant, String audience,
            String issuer, Instant exp) throws Exception {
        return JwtTestIssuer.sign(
            signingKeys.getPrivate(), KID, issuer, audience,
            "alice", tenant, scope, exp);
    }

    ResponseEntity<JsonNode> getOrder(
            UUID orderId, String bearerToken) {
        HttpHeaders headers = new HttpHeaders();
        if (bearerToken != null) headers.setBearerAuth(bearerToken);
        return http.exchange(
            "/api/orders/{id}", HttpMethod.GET,
            new HttpEntity<>(headers), JsonNode.class, orderId);
    }

    @Test
    void verifiesSignatureScopeAndTenantOwnership() throws Exception {
        UUID ownedId = UUID.randomUUID();
        UUID otherId = UUID.randomUUID();

        // Given: Committed data outside any test-managed TX.
        jdbc.update(
            "INSERT INTO orders(id, tenant_id, status, total_amount) " +
            "VALUES (?, ?, ?, ?)",
            ownedId, "tenant-a", "ACCEPTED", 250000);
        jdbc.update(
            "INSERT INTO orders(id, tenant_id, status, total_amount) " +
            "VALUES (?, ?, ?, ?)",
            otherId, "tenant-b", "ACCEPTED", 900000);

        String good = signedToken(
            "orders.read", "tenant-a", "orders-api",
            issuer(), Instant.now().plusSeconds(300));

        // Valid token, matching scope, and owns order.
        ResponseEntity<JsonNode> allowed = getOrder(ownedId, good);
        assertThat(allowed.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(allowed.getBody()).isNotNull();
        assertThat(allowed.getBody().path("id").asText())
            .isEqualTo(ownedId.toString());
        assertThat(allowed.getBody().path("totalAmount").asLong())
            .isEqualTo(250000);

        // Same valid JWT, but order belongs to another tenant.
        ResponseEntity<JsonNode> crossTenant = getOrder(otherId, good);
        assertThat(crossTenant.getStatusCode())
            .isEqualTo(HttpStatus.NOT_FOUND);
        // Contract could use 403 instead of 404; this sample uses 404.

        // Valid JWT with WRITE scope only, no READ scope.
        String noReadScope = signedToken(
            "orders.write", "tenant-a", "orders-api",
            issuer(), Instant.now().plusSeconds(300));
        assertThat(getOrder(ownedId, noReadScope).getStatusCode())
            .isEqualTo(HttpStatus.FORBIDDEN);

        // Missing token is unauthenticated.
        assertThat(getOrder(ownedId, null).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void rejectsWrongAudienceIssuerAndExpiredJwt() throws Exception {
        UUID anyId = UUID.randomUUID();
        Instant future = Instant.now().plusSeconds(300);

        String wrongAud = signedToken(
            "orders.read", "tenant-a", "different-api",
            issuer(), future);
        String wrongIssuer = signedToken(
            "orders.read", "tenant-a", "orders-api",
            "http://untrusted-issuer.invalid", future);
        String expired = signedToken(
            "orders.read", "tenant-a", "orders-api",
            issuer(), Instant.now().minusSeconds(600));

        assertThat(getOrder(anyId, wrongAud).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
        assertThat(getOrder(anyId, wrongIssuer).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
        assertThat(getOrder(anyId, expired).getStatusCode())
            .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @AfterAll
    static void stopJwks() {
        jwks.stop();
    }
}
```

### Conditions for this example to run

This is an **illustrative integration skeleton**, not compiled or run against a specific repository. It requires Spring Boot Web/Security/OAuth2 Resource Server, Spring JDBC, PostgreSQL driver/migrations, JUnit Jupiter, Testcontainers PostgreSQL, WireMock, Nimbus JOSE + JWT, Jackson, and AssertJ.

- `ApiSecurityConfiguration`, `JwtValidationConfiguration`, `SecuredOrderController`, and `SecuredOrderQuery` must be scanned/loaded by Spring.
- Migrations must create `orders(id UUID PRIMARY KEY, tenant_id TEXT, status TEXT, total_amount BIGINT)` with appropriate constraints. If the domain has FKs to customers/tenants, fixtures must seed parent rows first.
- `String issuer()` points to WireMock's loopback HTTP URL. **Use HTTP only for local test IdPs**; in production, issuer/JWKS must use HTTPS protected by trust/TLS policies.
- `@DirtiesContext(AFTER_CLASS)` prevents Spring TestContext from reusing a decoder/JWKS URL pointing to a stopped WireMock instance. If using a suite-wide shared JWKS server lifecycle, manage context lifecycles accordingly.
- IDs are distinct UUIDs across scenarios. In parallel suites sharing a database, clean up by ownership or use isolated containers/schemas. Because the test has no `@Transactional`, JDBC inserts commit before HTTP server threads read them.
- Keep assertions covering response status, body, claims, and tenant; asserting `200` alone misses object ownership proof.

### Evidence genuinely produced

| Component | Status in test | Evidence |
|---|---|---|
| HTTP from JUnit to Orders API | **Real** via embedded server | `TestRestTemplate` and `RANDOM_PORT` |
| Spring Security Bearer filter | **Real** | Missing token → 401, wrong scope → 403 |
| JWT JWS signature | **Real** via `NimbusJwtDecoder` | Public JWKS + RSA-signed tokens |
| Issuer/audience/expiry | **Real** via custom validators | Tokens with wrong claims → 401 |
| Product/Orders business ownership | **Real** | Tenant A reads A, cannot read B |
| PostgreSQL | **Real** inside Testcontainers | Queries committed fixture rows |
| Token-issuing Authorization Server | **Replaced** by test signer + JWKS stub | No real token endpoint, consent, or login |
| OIDC login/session/PKCE | **Not run** | Must not claim verified |
| Kafka publisher/consumer | **Not run** | Must not claim event delivery |

**Note:** The tests rejecting `wrongAud`/`wrongIssuer`/`expired` pass a potentially non-existent `orderId`. This still proves the filter returns 401 before business lookup if the security filter chain actually applies; to strengthen it, pass an existing order ID or add a probe/repository spy proving the service never executes for bad JWTs.

## 13. Negative JWT Tests You Must Not Skip

Important cases beyond the snippet above:

| Test ID | Fault in token | Expected |
|---|---|---|
| `JWT-01` | No `Authorization` header | 401 |
| `JWT-02` | Malformed Bearer value (fewer/more than 3 JWS parts) | 401 |
| `JWT-03` | Payload tampered after signing | 401: invalid signature |
| `JWT-04` | Signed with another private key sharing the same `kid` | 401: signature check fails |
| `JWT-05` | Header `alg=none` or disallowed algorithm | 401 |
| `JWT-06` | `kid` absent from JWKS | 401 (or fail closed when JWKS fails to load) |
| `JWT-07` | Issuer from another untrusted tenant realm | 401 per issuer policy |
| `JWT-08` | Audience meant only for another API | 401 |
| `JWT-09` | `exp` expired beyond clock skew | 401 |
| `JWT-10` | `nbf` in the future beyond skew | 401 |
| `JWT-11` | Valid JWT lacking `orders.read` | 403 |
| `JWT-12` | Valid scope, missing `tenant_id` | 403 in example (or per policy) |
| `JWT-13` | Valid scope, order belongs to another tenant | 404/403 per object policy |
| `JWT-14` | JWT issued for another token type/profile | Rejected if profile mismatch |
| `JWT-15` | Duplicate/ambiguous claims or unexpected key type | Fail closed per parser/validation policy |

**Never "fix" negative tests by mocking the decoder to throw exceptions.** That tests only exception mapping. When testing cryptographic validation, **construct real tokens with the exact defect** and let the real decoder/JWKS reject them.

### Do not mask bad-signature tests with wrong-issuer errors

If you sign a token with key B while also putting a wrong issuer, it may fail on issuer or signature, leaving you unsure which check caught it. To test signatures cleanly, **keep `iss`/`aud`/`exp`/scope valid** and vary only the private signing key (with the same `kid` or a different JWKS key per scenario).

### Missing claims and malformed claims

`tenant_id=null`, an absent claim, and a numeric `tenant_id` are three distinct cases. Controllers and services must fail closed per policy. `Jwt.getClaimAsString(...)` may convert or interpret types depending on implementation; if a claim must strictly be a string, add a dedicated validator and test negative types.

## 14. `@WithMockUser` and `jwt()`: Good Tools with Narrow Scope

In a Spring MVC slice using `spring-security-test`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

@WebMvcTest(SecuredOrderController.class)
@Import(ApiSecurityConfiguration.class)
class OrderControllerSecuritySliceTest {
    @Autowired MockMvc mvc;
    @MockitoBean SecuredOrderQuery orderQuery;
    @MockitoBean JwtDecoder decoder; // Wiring only; jwt() skips decoder.

    @Test
    void deniesWhenJwtHasNoReadScope() throws Exception {
        mvc.perform(get("/api/orders/" + UUID.randomUUID())
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.write"))))
            .andExpect(status().isForbidden());
    }
}
```

**Exact meaning:** The request traverses the web security context/filter chain loaded in the slice with a test-constructed `JwtAuthenticationToken`, and the controller is never invoked when authority is missing. `@Import` loads the chain under test; mocking the decoder in the slice merely satisfies the bean dependency when full `JwtValidationConfiguration` is omitted—it is **never** called to verify the test JWT. **Not proved:** that the token was signed, that issuer/audience were checked, that JWKS was fetched, or that the decoder rejects bad signatures. For crypto, use Section 12's HTTP/JWKS test without mocking the decoder.

`@WithMockUser(username="alice", roles="ADMIN")` works well when checking method authorization against a fake principal, yet real OAuth2/OIDC tokens may not yield `ROLE_ADMIN` by default. To test claim/role mapping, use the real converter with decoded JWTs, or unit-test the converter alongside a few full-path tests verifying wiring.

### When to use `MockMvc` instead of a real HTTP server?

`MockMvc` tests Spring MVC mappings and filter behavior synchronously **in-process**, without opening TCP sockets or testing TLS on inbound APIs/proxies. Saving time that way makes sense for controller contracts. When testing Bearer tokens across web server threads and committed DB side effects, use `RANDOM_PORT`/real HTTP clients as appropriate.

## 15. OAuth2 Client Credentials: Test Both Fetching and Using Tokens

A service calling Inventory on **its own behalf** can use the `client_credentials` grant. That makes it an **OAuth2 Client**, distinct from the Orders API's Resource Server role. If tests merely mock `InventoryClient` returning `available=true`, you verify neither the token endpoint, client authentication, token reuse, nor Bearer headers.

### Illustrative client registration configuration

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          inventory-service:
            provider: inventory-idp
            client-id: orders-service
            client-secret: ${INVENTORY_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope: inventory.read
        provider:
          inventory-idp:
            token-uri: https://auth.example.test/oauth2/token
```

Above, `${INVENTORY_CLIENT_SECRET}` is a placeholder environment variable; **never** hardcode real secrets in Git. Test runs must supply a synthetic client secret pointing to a test token endpoint; if the token endpoint uses HTTPS, TLS/trust must be configured cleanly.

### Authorized Client Manager for service-to-service

Imperative Spring Security OAuth2 Client example when no browser request is active:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.*;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;

@Configuration
class MachineTokenClientConfiguration {
    @Bean
    OAuth2AuthorizedClientManager serviceClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService tokens) {

        var manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, tokens);
        manager.setAuthorizedClientProvider(
            OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build());
        return manager;
    }
}
```

When the service needs a token:

```java
var request = OAuth2AuthorizeRequest
    .withClientRegistrationId("inventory-service")
    .principal("orders-service")
    .build();
OAuth2AuthorizedClient authorized =
    authorizedClientManager.authorize(request);
if (authorized == null) {
    throw new IllegalStateException(
        "No OAuth2 client credentials token");
}
String accessToken = authorized.getAccessToken().getTokenValue();
// Pass the token only in the HTTP Authorization header;
// never log it or place it in cache keys or metric labels.
```

These illustrative snippets require Spring Security OAuth2 Client dependencies, imports, and real client/provider configuration. The manager can cache authorized clients and fetch fresh tokens before or upon expiry per provider rules; test refresh/expiry using controlled clocks/TTLs rather than arbitrary sleeps.

### What the test suite should prove

| Scenario | Controlled token endpoint stub | Real HTTP Inventory server | Oracle |
|---|---|---|---|
| Client Credentials succeeds | `POST /token`, client auth + `grant_type=client_credentials`, `scope` | Receives `Authorization: Bearer ...` | Token acquired from endpoint and sent on request |
| Wrong client secret | `401 invalid_client` | Must not be called | Does not skip auth and call Inventory |
| Unapproved scope | `invalid_scope` or token lacking scope | Rejects per policy | Never escalates privileges |
| Expired access token | Token with short `expires_in` | Subsequent request arrives | Client refreshes token boundedly; no infinite loop |
| Slow token endpoint | Stalled response | Must not be called without token | Bounded timeout and error per contract |
| Malformed token response | Missing `access_token`/`token_type` | Not called | Parser rejects safely |
| Inventory returns `401` on current token | Resource Server rejects | Request was sent | Retry/renew only per policy; no infinite loop |

WireMock can serve `POST /oauth2/token`, verify the URL-encoded form body and client authentication (HTTP Basic or provider's configured scheme), and return JSON:

```json
{
  "access_token": "a-synthetic-access-token-issued-for-this-test",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
```

**Scope:** This JSON tests the **OAuth2 client manager and token parsing** when an Inventory stub accepts the synthetic string; it **does not** prove the Inventory resource server validates tokens. To test *token acquisition → Bearer validation at Inventory*, have the token endpoint return a **genuinely signed** JWT and let Inventory Resource Server validate it against JWKS/claims, or use a real test IdP.

## 16. Opaque Access Tokens and Introspection

For opaque tokens, a resource server cannot parse or verify JWS locally. Instead, it sends the token to a protected **introspection endpoint** on the authorization server to ask whether the token is `active` and which scopes/identity/claims apply.

```mermaid
sequenceDiagram
    participant U as API client
    participant API as Orders Resource Server
    participant IDP as Introspection endpoint
    participant DB as PostgreSQL
    U->>API: Bearer opaque-token-xyz
    API->>IDP: POST /introspect (token + authenticated client)
    IDP-->>API: active=true, sub, scope, tenant_id
    API->>DB: Query object by principal/tenant
    DB-->>API: Order row if belonging to tenant
    API-->>U: 200 or 403/404
```

Spring Security supports opaque token introspection with version-dependent properties:

```properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://login.example.test/oauth2/introspect
spring.security.oauth2.resourceserver.opaquetoken.client-id=orders-resource-server
spring.security.oauth2.resourceserver.opaquetoken.client-secret=${INTROSPECTION_SECRET}
```

**Note:** This is an **alternative** to the JWT resource-server path in dedicated introspection tests; avoid combining a JWT decoder and an opaque token introspector implicitly without a clear token-type routing strategy. Client auth to the introspection endpoint and TLS must match the provider contract.

### Sample introspection stub responses

```json
{
  "active": true,
  "sub": "alice",
  "scope": "orders.read",
  "tenant_id": "tenant-a",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

For a revoked token:

```json
{"active": false}
```

**Do not assume defaults:** Introspection responses vary across providers; to enforce audience/issuer/tenant on opaque tokens, a custom `OpaqueTokenIntrospector` or authorization policy must **validate those claims explicitly**. Never assume Spring automatically applies equivalent JWT validators to introspection.

### Required test scenarios

- Active token with valid scope/tenant → permitted per business policy.
- Inactive token → 401, zero protected side effects.
- Missing scope → 403 after authentication.
- Introspection returns `401/403` due to wrong client credentials → fail closed; never assume `active=true`.
- IdP timeout/`5xx` → never permit unverified tokens.
- Malformed introspection response → reject per policy.
- Token revoked between requests: if introspection results are cached, tests must account for the accepted **revocation propagation delay** rather than claiming instant revocation while cache holds `active=true`.

With self-contained JWTs, a resource server can validate offline once JWKS is cached, yet tokens may remain valid until `exp` even after IdP "revocation" without a separate revocation check. Opaque introspection provides fresher status checks at the cost of tighter runtime dependence on IdP availability and latency.

## 17. OIDC Discovery: Not Just a Single `/jwks` Endpoint

An OIDC Provider typically publishes metadata at a well-known configuration endpoint:

```text
https://idp.example.test/realms/orders/.well-known/openid-configuration
```

Illustrative response:

```json
{
  "issuer": "https://idp.example.test/realms/orders",
  "authorization_endpoint": "https://idp.example.test/realms/orders/protocol/openid-connect/auth",
  "token_endpoint": "https://idp.example.test/realms/orders/protocol/openid-connect/token",
  "userinfo_endpoint": "https://idp.example.test/realms/orders/protocol/openid-connect/userinfo",
  "jwks_uri": "https://idp.example.test/realms/orders/protocol/openid-connect/certs",
  "response_types_supported": ["code"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
```

This metadata explains the structure; never assume every IdP uses Keycloak-style paths. OAuth2 Authorization Server metadata also defines its own well-known paths and fields. Tests must use the **real issuer URL and provider-accurate metadata**, rather than guessing from one framework.

### Checks you cannot skip

1. `issuer` in discovery must match the **configured/trusted issuer**; never blindly accept an issuer returned by an untrusted server.
2. `jwks_uri` and token/authorize endpoints must be accessed over valid TLS per policy.
3. Supported grant/response types must match the flow the app requires.
4. Client registration must match `redirect_uri` and authentication method.
5. The browser must observe the expected redirect URI, cookies/sessions, and callback flow.
6. Verify `state`, `nonce`, PKCE, and ID token claims—never assert only a "Logged in" page.

If discovery redirects to another hostname or downgrades from HTTPS, the client must enforce redirect/trust policies. A local HTTP JWKS stub checks only JWT signatures; it **does not** test OIDC login discovery URI or issuer mismatches.

## 18. OIDC Login: Testing `state`, `nonce`, PKCE, Redirect URI, and Session

A real `oauth2Login` integration test must exercise **application and IdP behavior over HTTP**, not merely inject a mock principal post-login.

### Recommended test sequence

1. Send `GET` to a protected web route (without a session).
2. Observe the redirect to the login entry point and `/oauth2/authorization/{registrationId}`.
3. Follow the HTTP 302 to the IdP `authorization_endpoint`; verify `client_id`, `response_type=code`, `scope=openid ...`, `redirect_uri`, and `state`.
4. If using PKCE: verify `code_challenge`/`code_challenge_method=S256`, and verify the IdP rejects code exchange when `code_verifier` is wrong.
5. Complete login at the **test IdP** (synthetic user, dedicated test account) and receive the callback with valid `code` and `state`.
6. Client sends `POST /token`, IdP returns signed access/ID tokens, and client verifies ID token `iss`/`aud`/`exp`/`nonce` per OIDC.
7. Browser holds the app session per policy; protected routes return only that user's data, never another tenant's.
8. Test callbacks with wrong/missing `state`, replayed codes, wrong ID-token `nonce`, token-endpoint timeouts, and unregistered redirect URIs.

**Never share a fixed session cookie** across test cases or workers. Sessions and `state` must be generated and bound to a **single flow**; otherwise tests flake or miss login CSRF bugs.

### Login tests vs. Resource Server tests

| Aspect | OIDC web login | JWT Resource Server |
|---|---|---|
| Entry point | Browser → redirect/callback/session | HTTP API → Bearer header |
| Primary token validated | ID token validated by client | Access token validated by resource server |
| Client state | `state`/`nonce`/code verifier, sessions/cookies | Usually stateless for bearer APIs |
| CSRF | Requires protection for session/cookie actions | Cookie-free token APIs may configure differently |
| Suitable test double | Real IdP protocol or test provider supporting authorize/token | Test signer + JWKS may suffice |
| Core risks | Login CSRF, code injection, `nonce`, redirect URI, cookie security | Signature, issuer/audience, scope, object authorization |

**Spring Security Test's `oauth2Login()`** constructs a logged-in principal inside MVC tests; it never executes Authorization Code exchange or ID token validation. Document that clearly whenever using it.

### `redirect_uri` behind a reverse proxy

Apps often run behind a TLS ingress/proxy: the browser sees `https://app.example.test` while internal Spring sees `http://orders:8080`. With misconfigured forwarded headers, the client may generate `http://orders:8080/login/oauth2/code/...`, failing to match the IdP's registered URI. Test production-like setups behind ingress/proxies or verify forwarded headers safely; never enable wildcard redirect URIs to paper over mismatches.

## 19. Keycloak or IdP Testcontainers: When Do You Need a Near-Real IdP?

Choose a containerized IdP in Testcontainers when your question involves **authorize/login/token endpoints/discovery/JWKS/client role mappers**, or when testing realm/client registration configs close to deployment. Example:

```text
JUnit / browser test
    |
    +-- Spring Boot app @RANDOM_PORT
    |     +-- oauth2Login / OAuth2 Client / Resource Server
    |     +-- PostgreSQL Testcontainers (business DB)
    |
    +-- Keycloak test container
          +-- realm: orders-it
          +-- clients: orders-web, orders-service, inventory-api
          +-- synthetic users: alice-a, bob-b
          +-- roles/scopes/tenant mappers
          +-- OIDC discovery, authorize, token, JWKS, UserInfo
```

### Preparing a deterministic test IdP

- Pin an IdP image version per compatibility matrix; never pull uncontrolled `latest`.
- Import realms/tenants/clients/users/mappers **from reviewed synthetic fixtures** rather than manual clicks after container startup.
- Keep client IDs/secrets **test-only**, never copying production config.
- Configure public issuer/hostname to match the exact URL Spring/browsers hit. If the container's internal issuer differs from the external mapped-port issuer, JWT `iss` mismatch is a config issue—never "fix" it by disabling issuer validation.
- Wait on readiness checks so the app attempts discovery/token exchange only once the IdP is ready; use finite timeouts, never arbitrary sleeps.
- Isolate realms, containers, or namespaces whenever parallel tests mutate users, sessions, keys, or client policies.

### Generic Testcontainers setup (requires your own fixture before running)

```java
// Illustrative pseudocode: exact flags/image depend on Keycloak version.
GenericContainer<?> idp =
    new GenericContainer<>(
        DockerImageName.parse("quay.io/keycloak/keycloak:<pinned-version>"))
        .withExposedPorts(8080)
        .withEnv("KC_BOOTSTRAP_ADMIN_USERNAME", "it-admin")
        .withEnv("KC_BOOTSTRAP_ADMIN_PASSWORD", "synthetic-test-password")
        .withCopyFileToContainer(
            MountableFile.forClasspathResource("idp/orders-it-realm.json"),
            "/opt/keycloak/data/import/orders-it-realm.json")
        .withCommand("start-dev", "--import-realm");
```

**This is pseudocode** and will not run verbatim with `<pinned-version>`. Startup flags, realm imports, and hostname options change across Keycloak releases; consult your chosen version's docs and never use `start-dev`/insecure HTTP in production. In container tests, you may need hostname/issuer settings matching the mapped host port rather than assuming `http://localhost` resolves identically from the host JVM and inside the container.

**This lesson does not create `orders-it-realm.json`**; it is an **assumed test fixture** in your project built from acceptance criteria. Distinguish self-managed test IdPs from enterprise sandboxes: sandboxes have rate limits, external availability, shared accounts/data, and require tailored pipelines.

## 20. JWKS Key Rotation: More Than Changing `kid` in a JSON File

An authorization server normally maintains an overlap window where **both old and new public keys are published** in JWKS so resource servers can validate unexpired tokens during rotation. Resource servers cache JWKS; upon encountering a new `kid`, the decoder may refresh keys per library/cache/HTTP policy.

```mermaid
sequenceDiagram
    participant T as JUnit
    participant RS as Resource server / JwtDecoder
    participant J as Test JWKS endpoint
    T->>RS: JWT A (kid=old), signature A
    RS->>J: GET /jwks
    J-->>RS: public key A
    RS-->>T: 200 if scopes/claims valid
    T->>J: Update JWKS to A + B
    T->>RS: JWT B (kid=new), signature B
    RS->>J: Refresh JWKS per cache/policy
    J-->>RS: public keys A + B
    RS-->>T: 200 once decoder trusts key B
    T->>J: Retire A after compatibility window
    T->>RS: Fresh JWT A (on matching connection/decoder)
    Note over RS,J: Outcome depends on verified cache TTL/rotation policy
```

### A meaningful rotation test suite

1. Create distinct keypairs A/B with `kid=it-a` and `kid=it-b`; never reuse private keys.
2. Test JWKS initially serves only public A; A-signed requests pass.
3. Add public B to JWKS (A+B), issue JWT B signed with private B.
4. Ensure **the decoder genuinely refreshes its cache** per tested policy, either by observing the JWKS HTTP request or using a clean decoder/context where appropriate. Never assume updating a stub body means the client refreshed immediately.
5. Unexpired JWT A continues passing during the overlap window (when specified by contract).
6. Remove A from JWKS, expire/clear cache per setup, and verify JWT A is rejected while JWT B remains valid.
7. If IdP JWKS is unreachable when a new `kid` arrives, the resource server **must never trust the unverified token**, though already-cached public keys may still verify older tokens per policy.

### Example updating JWKS from A to A+B

```java
KeyPair a = JwtTestIssuer.newRsaKeys();
KeyPair b = JwtTestIssuer.newRsaKeys();

RSAKey publicA = new RSAKey.Builder(
        (RSAPublicKey) a.getPublic())
    .keyID("it-a").algorithm(JWSAlgorithm.RS256).build();
RSAKey publicB = new RSAKey.Builder(
        (RSAPublicKey) b.getPublic())
    .keyID("it-b").algorithm(JWSAlgorithm.RS256).build();

jwks.stubFor(get(urlEqualTo("/jwks")).willReturn(
    okJson(new JWKSet(java.util.List.of(
        publicA, publicB)).toString())));
```

This is a scenario test snippet requiring Nimbus/WireMock imports and a live JWKS server. **Never claim rotation PASSED** from `stubFor(...)` alone; send a real token signed by B, assert the status, and observe decoder refresh. Across a suite, **never mutate a global JWKS stub** while sibling tests share the same issuer, or you introduce races; isolate servers/decoders/contexts per class or scenario.

### TLS certificate rotation differs from JWKS key rotation

JWKS public keys verify **token JWS signatures**, whereas TLS certificates secure the HTTPS connection to the IdP. These two key systems can rotate independently. Testing JWKS on a loopback HTTP WireMock server verifies neither TLS certificate rotation nor client truststore reloads. Production requires dedicated HTTPS/TLS tests for discovery, JWKS, and token endpoints.

## 21. When the Identity Provider Is Unavailable

Do not lump every IdP failure into "login failed":

| Scenario | Component needing IdP | Expected design behavior to test |
|---|---|---|
| IdP `/authorize` down | New browser login | Login does not complete; no authenticated session created |
| IdP `/token` down | Code exchange / client credentials / refresh | Bounded timeout/retry, clean error; no fake credentials issued |
| JWKS endpoint down, decoder cached matching key | JWT Resource Server | May still verify signed tokens using cached key within TTL/policy |
| JWKS down, token has unknown `kid` | JWT Resource Server | Cannot verify → reject; never fail-open |
| Introspection down | Opaque token Resource Server | Never assume `active=true`; fail closed / controlled service error |
| UserInfo endpoint down | OIDC client depending on UserInfo | Login fails/degrades per requirements; never invent claims |
| Provider returns malformed discovery/JWKS | OAuth2 client/decoder | Reject invalid config/response with telemetry |
| IdP changes issuer or audiences | All token consumers | Never auto-widen allowlists; verify migration/contract |

### A cached JWT still passing does not mean the IdP is healthy

A Resource Server holding public JWK A in cache can keep validating A-signed access tokens without calling the IdP. That **can be a helpful resilience property**. Yet you must not conclude from HTTP `200` that the IdP was reached, that the token was not revoked at the IdP, or that a new key B would succeed.

### Failure-behavior principles

- **Never** turn signature or introspection failures into a default authenticated principal.
- Never disable issuer/audience checks to ride out an IdP outage.
- When the token endpoint is unreachable, clients may reuse unexpired cached tokens per policy or return errors—never fabricate local access tokens.
- Timeouts, retries, and circuit breakers must be bounded without exhausting connection or thread pools.
- Authorization failures and provider infrastructure failures need distinct logs/metrics; never log access/refresh tokens, authorization codes, or client secrets.

## 22. Authorization Must Hold Even When the JWT Is Valid

**Authentication** establishes who/which app is calling; **authorization** decides whether they may perform a specific action on a specific resource. A test checking valid tokens without verifying object-level access still misses major vulnerabilities.

### Principal – tenant – action matrix

| Principal | JWT scopes | Token tenant | Request | Expected test outcome |
|---|---|---|---|---|
| Alice | `orders.read` | tenant A | Read order A | 200, matching data |
| Alice | `orders.read` | tenant A | Read order B | 404/403 per policy, B not leaked |
| Alice | `orders.write` | tenant A | Read order A | 403, cannot read |
| Alice | `orders.read` | tenant A | POST create order | 403, no DB/outbox write |
| Alice | `orders.write` | tenant A | POST with JSON `tenantId=B` | Created only in permitted tenant or rejected |
| Service token | `inventory.read` | no user tenant | Read Orders | Not treated as Alice or admin |
| Multi-tenant admin | Valid claim/role + policy | org-scoped | Access tenant B | Only if explicitly authorized, with audit |
| Anonymous | no token | none | Protected API | 401 |

### Database assertion for rejected HTTP mutations

Suppose `POST /api/orders` requires `SCOPE_orders.write`, and the token holds only `orders.read`:

```java
String requestId = "it-denied-" + UUID.randomUUID();
String readOnlyToken = JwtTestIssuer.sign(
    signingKeys.getPrivate(), KID,
    issuer(), "orders-api", "alice",
    "tenant-a", "orders.read",
    Instant.now().plusSeconds(300));

HttpHeaders h = new HttpHeaders();
h.setBearerAuth(readOnlyToken);
h.setContentType(MediaType.APPLICATION_JSON);

ResponseEntity<String> denied = http.exchange(
    "/api/orders", HttpMethod.POST,
    new HttpEntity<>(
        Map.of("requestId", requestId,
               "sku", "BOOK-001", "quantity", 1), h),
    String.class);

assertThat(denied.getStatusCode())
    .isEqualTo(HttpStatus.FORBIDDEN);

Long count = jdbc.queryForObject(
    "SELECT COUNT(*) FROM orders WHERE request_id = ?",
    Long.class, requestId);
assertThat(count).isZero();
```

This **extension snippet** builds on the HTTP/JWT test, requiring real `POST /api/orders`, a migration with `request_id`, and `Map`/`MediaType` imports. In Section 7's Spring Security example, CSRF was disabled **only** for a stateless bearer API; on cookie/session endpoints, configure CSRF properly rather than mistaking a missing-CSRF 403 for "scope proof."

### Distinguishing a scope-missing 403 from a CSRF 403

A web login/session test missing CSRF can return 403 even with valid tokens and roles; without checking the cause, the test passes **for the wrong reason**. In authorization tests, configure security context, CSRF, and HTTP methods cleanly so only the **intended condition** triggers denial.

### Do not clean DB via test-thread rollback when the HTTP server committed

`TestRestTemplate` hits `RANDOM_PORT`, running application logic on a separate server thread/transaction. `@Transactional` on the JUnit method **never rolls back** rows committed by the server. Use distinct request IDs, scenario-scoped cleanup, or isolated PostgreSQL containers/schemas. On negative tests, query the DB **after the response** to confirm zero committed side effects.

## 23. Redirect URIs, SSRF, Discovery URLs, and Protecting Credentials

IdP integrations involve multiple HTTP(S) endpoints: authorize, token, JWKS, UserInfo, and introspection. Misconfigurations can expose SSRF or leak secrets if endpoints or redirect targets come from untrusted inputs.

### Safe practices to test

- Issuer and authorization server URLs must live in a **system-configured allowlist**, never blindly trusting an arbitrary `iss` from a Bearer token to call external hosts.
- Fetch JWKS URIs from trusted metadata with TLS certificate/hostname validation; restrict redirects to plaintext HTTP or unapproved origins.
- Register exact `redirect_uri` values with the IdP; never use wildcard callbacks just to make tests pass.
- Send authorization codes and client secrets only to **trusted token endpoints**; never expose them in browser URLs after code exchange.
- Configure browser `Secure`, `HttpOnly`, `SameSite`, and session fixation protections matching the OIDC redirect model.
- When forwarding requests to external APIs, never forward `Authorization`/cookies across redirects to unverified origins.
- Never disable hostname validation or enable trust-all in tests for a local HTTPS IdP; issue a test CA/SAN certificate for the test endpoint instead.

### Testing redirect host mismatches

Have a sandbox IdP issue an authorization response with an unregistered `redirect_uri`: the IdP must reject it or the client must refuse to send the code there. Behind a reverse proxy, test forwarded headers so the public URI matches the registered HTTPS host—never fix mismatches by allowing `http://localhost:*` in production registrations.

### Testing issuer spoofing

An access token carrying `iss=https://evil.example.test` must never trick the Resource Server into fetching JWKS from that host and trusting the attacker's public key. In single-issuer configs, wrong `iss` must return 401; in multi-issuer setups, allow only a **trusted issuer repository/resolver** with explicit authorization boundaries.

## 24. Consistency Across Identity, Database, and Messaging

A valid-token order creation request can commit to PostgreSQL and trigger an outbox/Kafka worker. **Transactions and credentials do not span HTTP and messaging transparently**:

```mermaid
sequenceDiagram
    participant U as Client (Bearer JWT)
    participant API as Orders API
    participant DB as PostgreSQL
    participant K as Kafka
    participant W as Consumer
    U->>API: POST /api/orders (token tenant-a, orders.write)
    API->>API: Verify JWT + authorize tenant
    API->>DB: BEGIN, insert order tenant-a + outbox
    DB-->>API: COMMIT
    API-->>U: 201 Created
    API->>K: Publisher emits OrderCreated
    K->>W: Consumer receives event
    W->>DB: Update projection / notification
```

What to prove **at each boundary**:

1. Invalid JWT or missing scope → HTTP rejects **before DB mutation**.
2. Valid tenant-A JWT → service inserts a **tenant-A** order, never taking arbitrary tenants from the request body.
3. If DB insert fails pre-commit → neither order nor outbox commits partially.
4. When the outbox publisher is disabled, an HTTP → PostgreSQL test **does not prove Kafka received events**.
5. Kafka consumers must not blindly trust tenant data from unauthenticated sources; event producers/consumers need their own ACLs, schemas, topic authorization, and tenancy policies.
6. Consumer side effects must be awaited by `eventId`/`orderId` with a deadline; HTTP 201 does not mean the consumer finished.

**Never embed raw access tokens into events/outbox rows** as a convenient way to "forward the principal." Tokens expire, contain sensitive credentials, and target different audiences; events should carry minimal verified subject/tenant/audit metadata protected on the bus per policy.

## 25. Boundary-Based OAuth2/OIDC Test Matrix

A security test can return 200/401/403 as expected while still **failing to prove** token issuance, signatures, or business ownership. Split goals cleanly so you never boot an IdP unnecessarily:

| ID | Scenario | Real entry point and dependencies | Permitted test double | Primary oracle |
|---|---|---|---|---|
| `AUTH-01` | Controller with valid principal | `@WebMvcTest` + Security MVC | `jwt()`/mock service | Accurate mapping and response |
| `AUTH-02` | Missing scope | Spring filter, authorization rules | Mock `Jwt` principal if testing rules only | 403, service not called |
| `AUTH-03` | Forged JWT signature | Bearer filter + Nimbus decoder + JWKS | JWKS HTTP stub, synthetic RSA | 401, zero side effects |
| `AUTH-04` | Wrong issuer/audience | Real decoder/validators | JWKS stub | 401 before business handler |
| `AUTH-05` | Expired/not-before JWT | Real decoder/time validation | Signed token with controlled time | 401 outside skew allowance |
| `AUTH-06` | Valid JWT, wrong tenant | HTTP server, security + real PostgreSQL | Test IdP signer | 403/404, zero rows leaked |
| `AUTH-07` | Mutation lacking scope | HTTP server, security/service/real DB | Test IdP signer | 403 + zero order/outbox |
| `AUTH-08` | JWKS rotation | Decoder cache + real HTTP JWKS | Test A/B JWKS endpoint | New key accepted post-refresh; old key per policy |
| `AUTH-09` | JWKS unavailable | Decoder + network fault | Stopped IdP/JWKS stub | Rejects unverified tokens |
| `AUTH-10` | Opaque token active/inactive | Resource Server + HTTP introspection | Introspection stub | Permit/deny per `active`/scope/policy |
| `AUTH-11` | Client Credentials | OAuth2 Client manager + token endpoint | OAuth2 token server stub | Proper token request, Bearer sent to API |
| `AUTH-12` | Auth code + PKCE | Browser/client + IdP authorize/token | Keycloak Testcontainers | `state`/PKCE/callback/ID token valid |
| `AUTH-13` | OIDC `nonce` mismatch | OIDC client + test IdP | Controlled token response | Login rejected, no session created |
| `AUTH-14` | Unregistered redirect URI | OIDC client + test IdP | Synthetic IdP realm/client | Code never sent outside allowlist |
| `AUTH-15` | Keycloak realm/scopes | App + real Keycloak container | No IdP mock here | Roles/scopes/claims mapped properly |
| `AUTH-16` | Staging provider contract | Externally run IdP sandbox | Test account/realm, no mocks | Discovery/token/client registration match provider |
| `AUTH-17` | Order authorization + outbox | API, business service, PostgreSQL | Test IdP JWKS signer | DB mutation in right tenant; zero side effects on deny |
| `AUTH-18` | Consumer authorization | Kafka + consumer + DB/ACL | Synthetic events/tokens per architecture | Rejects untrusted tenant/event producer |

### Accurate naming and claim boundaries

`@WebMvcTest` + `jwt()` **does not** verify signatures, issuer, or audience. `@SpringBootTest(RANDOM_PORT)` with `@MockitoBean JwtDecoder` **still does not** verify cryptography. `@SpringBootTest` + real JWT signer/JWKS + PostgreSQL verifies API authentication/authorization, yet **does not** prove OIDC user login or live IdP health. A passing Keycloak login test does not prove BOLA protection if it accesses only a same-tenant order.

### Choose layer-appropriate oracles

| Layer | Evidence examples |
|---|---|
| Transport | HTTP status/headers, redirect URL, token endpoint HTTPS, TLS certificate |
| OAuth2/OIDC protocol | `state`/`nonce`/`code_verifier`, grants, scopes, token endpoint errors |
| JWT validation | Signature, `iss`, `aud`, `exp`, `nbf`, `alg`/`kid` |
| Spring Security | `SCOPE_...`/roles mapping, filter chain, CSRF/session policy |
| Object authorization | SQL tenant predicates and business decisions |
| Persistence | Committed rows/outbox, or **zero** rows on deny |
| Messaging | Topic/ACL/consumer side effects by event ID |

**Never use a lone `"status is 403"` assertion as the sole oracle** across all failures. A 403 can mean CSRF failure, resource ownership denial, missing scope, or an app error mapper. Good tests keep all other preconditions valid so each failure has one isolated cause, while also checking side effects.

## 26. Designing Fixtures, Dynamic Ports, and Lifecycles for CI

OAuth2/OIDC integration tests span multiple independently managed resources: test signers, JWKS stubs, Keycloak, Spring contexts, PostgreSQL, session cookies, and potentially Kafka. All of them must be **isolated and synchronized**.

### Minimum fixture structure

```text
Scenario: tenant-a can read own order
  issuer       = dynamic test issuer URI
  signing key  = RSA test key A (private only in test)
  kid          = rsa-test-A
  audience     = orders-api
  subject      = alice
  tenant_id    = tenant-a
  scope        = orders.read
  expiry       = now + 5 minutes
  order_id     = random UUID belonging to tenant-a
  expected     = 200, content equal DB row

Scenario: tenant-a denied on tenant-b
  same token validity and scope as above
  order_id     = random UUID belonging to tenant-b
  expected     = 404 or 403 per policy, no tenant-b data leak
```

### Test resources and secret handling

- Never commit real access/refresh tokens, authorization codes, login cookies, real user passwords, or production signing private keys.
- Generate **test** RSA keypairs in `@BeforeAll` or class-level static setup. For rotation debugging, log **`kid`/algorithm** and safe metadata—never private keys or tokens.
- Realm import JSON and client credentials must be **synthetic** and valid only in test environments. Depending on organizational policy, even test client secrets may need secret management rather than plaintext commits.
- Compute token expiration relative to test runtime; avoid committed JWTs with fixed dates that expire months later.
- For OAuth2 logins, generate unique `state`, `nonce`, `code_verifier`, and session IDs per flow; never share across parallel tests.
- Declare JWT audience/tenant/subject/scope explicitly per negative case rather than building one "god token" with every permission.

### Conflict risks and mitigations

| CI risk | Mitigation |
|---|---|
| Two IdP/JWKS servers collide on port | Bind port `0`/dynamic mapping; read `baseUrl()` from server |
| Spring app in Docker fails connecting to `localhost` | Use container network aliases and internal ports matching topology |
| JWT `iss` mismatches mapped external port | Align issuer/public hostname config; never drop the issuer validator |
| JWKS server stops while Spring context stays cached | Align lifecycle with context or apply deliberate `@DirtiesContext` |
| Key rotation test mutates JWKS shared with other tests | Isolate servers/decoders per scenario; never reset a shared stub concurrently |
| Leftover PostgreSQL rows from HTTP tests | Distinct request/order IDs, cleanup, or isolated containers/schemas |
| Cache/pool holds stale JWKS | Respect explicit cache policies or recreate decoder/context per goal |
| CI clock drift | Sync clocks, clear skew tolerance, keep token `exp` far from boundary |
| Cross-test session cookie leakage | Dedicated cookie stores / browser contexts |
| Keycloak unready when Spring runs discovery | Readiness checks, startup ordering, finite timeouts |
| 0 tests / skipped yet build passes | Assert JUnit executed count in CI reports |
| Secrets leaked in logs | Redact `Authorization`, `Cookie`, `code`, tokens, and credential fields |

### TestContext and transactions do not share one lifecycle

`@SpringBootTest(RANDOM_PORT)` handles HTTP requests on server threads. `@Transactional` on a JUnit test method **never rolls back DB changes committed by the HTTP server**. Commit fixtures before requests that read DB state, and clean up committed rows by ownership. `@DirtiesContext` invalidates only the Spring context; it does not delete PostgreSQL rows, Keycloak users, Kafka messages, or IdP sessions.

### Do not turn `SecurityFilterChain` tests into out-of-scope infrastructure tests

For a PR changing a controller response, a web-slice test with the right principal may suffice. For a PR changing `JwtDecoder`/issuer policy, run JWT/JWKS tests. For OIDC login or client registration changes, run IdP protocol tests. For tenant query changes, run PostgreSQL integration tests. Layering keeps CI fast while maintaining complete security proof.

## 27. Diagnosing Common Failures

| Symptom | Possible causes | Where to check |
|---|---|---|
| Keycloak token has valid signature yet API returns 401 | Wrong `iss`/`aud`, expired token, missing `kid`, wrong JWKS URL | Secret-free token metadata, decoder/validator cause chain |
| Valid JWT returns 403 | Scope mapping missing `SCOPE_...`, different role mapper, method security | Authorities post-conversion; never log raw tokens |
| Valid-scope JWT returns 200 for cross-tenant order | Query filters by ID only, or trusts tenant from body | SQL tenant ownership, object authorization |
| Unknown `kid` fails during IdP outage | Decoder lacks matching public key | JWKS cache/fetch error; must fail closed |
| Expired-token test occasionally returns 200 | Allowed clock skew tolerance | Keep `exp` well beyond tolerance, check clock source |
| JWT from another API still accepted | Missing audience validator | `JwtDecoder` config and `aud` test |
| Unsigned token accepted in tests | `@MockitoBean JwtDecoder` or `jwt()` | Real path through decoder/JWS verification |
| OAuth2 login callback `invalid_state` | Lost cookie/session, wrong redirect URI, different browser context | Session store and `state` lifecycle |
| OIDC `nonce` mismatch | ID token belongs to another auth request, mixed sessions | `nonce` generation/validation, session isolation |
| Client credentials returns `invalid_client` | Wrong client secret or auth method | Redacted HTTP token request, client registration |
| `invalid_redirect_uri` | Reverse proxy forwarded host/scheme/port misconfigured | Registered redirect URI vs. generated app URI |
| Keycloak localhost issuer mismatch | Container internal vs. external hostname differs | Realm issuer, exposed address, hostname settings |
| Introspection 5xx makes API return 500 | IdP unavailable or timeout | Fail-closed/error mapping; never treat error as `active=true` |
| OIDC login passes yet API Bearer fails | ID token mistakenly sent as access token | Token type, audience, resource server validation |
| `@WithMockUser` passes yet production fails | Mock skipped OAuth2 protocol/claims | Full-path JWT/JWKS or IdP integration |
| HTTP 403 on POST not caused by missing scope | CSRF, cookie auth, or another filter | CSRF config and error origin |
| Passes standalone, fails in suite | Shared JWKS/realm/data/context race | Dynamic ports, unique IDs, class lifecycles |

### Outside-in diagnostic workflow

1. Identify the exact endpoint, HTTP method, and which security chain matched the request.
2. Confirm properly formatted `Authorization: Bearer` or login cookies/sessions for the flow.
3. Verify whether the Resource Server uses a real `JwtDecoder` or Mockito, and JWT vs. opaque tokens.
4. Check signature/JWKS/`kid`/algorithm and any transport errors fetching keys.
5. Check `iss`, `aud`, `exp`, and `nbf` against expected claims.
6. Check which `GrantedAuthority` values the converter produced from scopes/roles.
7. Check how the business service enforces principal/tenant/owner in queries and decisions.
8. Confirm no DB side effects committed before returning an error.
9. When Kafka/consumers apply, confirm events were actually published and consumed.

**Never "fix" failures by turning off filters or validations.** A security test has value only while the control under test remains enabled. When narrowing scope, choose an intentional test double and document what proof was omitted.

## 28. Guided Practice Exercises: A Multi-Boundary OAuth2/OIDC System

**Context:** Orders API is an OAuth2 Resource Server. Web Frontend logs in via OIDC Authorization Code + PKCE. An Orders background worker fetches Client Credentials tokens to call Inventory API. PostgreSQL stores orders and an outbox for Kafka. The test IdP hosts realm `orders-it`, issuing access tokens with `iss`, `aud`, `scope`, and `tenant_id`.

### Exercise 1 — Pick the lowest test level with sufficient evidence

Classify:

1. What JSON does the controller return when the principal has `orders.read`?
2. Does the Resource Server reject a token whose payload was modified after signing?
3. Does the browser callback reject a wrong `state`?
4. Can a Tenant A user read a Tenant B order?
5. Does the Orders service send proper Basic client auth to the token endpoint when requesting Client Credentials?
6. Does JWKS rotation allow tokens with a new `kid` after refresh?
7. Does the Kafka listener process the event after an HTTP order is created?

**Solution guidance:**

- (1) `@WebMvcTest` + mock principal can suffice.
- (2) `@SpringBootTest`/real decoder + signed JWT/JWKS; never mock the decoder.
- (3) IdP OAuth2/OIDC protocol test; mock principals are insufficient.
- (4) API `SecurityFilterChain` + real PostgreSQL + 2-tenant fixtures.
- (5) Real OAuth2 client manager + HTTP token server stub recording requests.
- (6) Real JWKS endpoint/cache + A/B signed tokens + validation.
- (7) HTTP → DB/outbox paired with real Kafka Testcontainers/consumer, or split tests with clear oracles.

### Exercise 2 — Writing unmasked negative JWT tests

Given exact issuer `http://127.0.0.1:<dynamic-port>/realms/orders-it`, audience `orders-api`, scope `orders.read`, tenant `tenant-a`. Use RSA test keypair A with `kid=it-a`.

Tasks:

1. Issue a valid A-signed token; assert `GET /api/orders/{ownedId}` returns 200.
2. Keep all claims and `kid=it-a` identical, yet sign with private key B; assert 401.
3. Keep signature A valid, yet change `aud=different-api`; assert 401.
4. Keep signature A valid, yet change `iss=other-realm`; assert 401.
5. Use a token expired **beyond clock skew**; assert 401.
6. Use scope `orders.write` instead of `orders.read`; assert 403.

**Explanation required:** Why change only one fault per negative case? If both signature and issuer are wrong, you cannot tell which step rejected the token, making validator coverage untrustworthy.

### Exercise 3 — Testing cross-tenant access and zero side effects

Seed:

```text
order A: id=UUID-A, tenant_id=tenant-a, total=250000
order B: id=UUID-B, tenant_id=tenant-b, total=900000
alice token: scope=orders.read, tenant_id=tenant-a
```

Send real HTTP:

- GET A as Alice → 200 with accurate total.
- GET B as Alice → 404 or 403 per policy, **no data from B**.
- GET A without token → 401.
- POST `/api/orders` with read-only token → 403; PostgreSQL query by request ID finds **zero orders/outbox rows**.
- POST with Tenant A token yet JSON containing `tenantId=tenant-b` → must never write Tenant B data.

**Solution guidance:** Object authorization must run against the verified principal/tenant and business policy. A service running `SELECT * WHERE id=?` and filtering afterward can leak data via logs, caches, or mapping errors. Enforcing ownership in queries/policies before returning data is verifiable via integration tests.

### Exercise 4 — OIDC code flow and PKCE

With a test IdP supporting browser login:

1. Inspect authorize redirect for `response_type=code`, `client_id`, exact `redirect_uri`, fresh `state`, `scope=openid`, and S256 code challenge if using PKCE.
2. Log in with a synthetic user and obtain the code.
3. Attempt code exchange with the **wrong verifier**; token endpoint must reject.
4. Attempt callback with **wrong state**; app must not create a new session.
5. Supply an ID token with valid signature/issuer yet wrong `nonce`; app must reject per OIDC validation.
6. Complete happy path and assert session/cookie and protected page reflect the right principal.

**Solution guidance:** `jwt()` or `oauth2Login()` in Spring Security Test only mock the principal; they do not test any of these steps. Use a real protocol IdP or sandbox with a stateful browser/session client.

### Exercise 5 — Client Credentials and IdP failures

An Orders worker calls `POST /oauth2/token` then `GET /inventory`. Write tests with a token endpoint stub and Inventory HTTP server:

- Success: verify `grant_type=client_credentials`, client auth, scope; Inventory receives the issued Bearer token.
- Token endpoint `401 invalid_client`: Inventory is never called.
- Token endpoint exceeds timeout: bounded failure, no infinite retries.
- Token expires: refreshes only when required by policy, never requesting a new token unnecessarily on every call.
- When Inventory resource server validates tokens, use genuinely signed JWTs and JWKS instead of comparing an opaque test string.

**Solution guidance:** Never log client secrets or tokens; client-credentials tokens do not represent an end user, so never assign personal admin privileges to them.

### Exercise 6 — JWKS rotation and cache tests

Scenario with A (old) and B (new):

1. JWKS has only A; JWT A is valid.
2. JWKS has A+B; JWT B is signed with B.
3. Confirm the decoder refreshed its cache when needed, or construct an isolated decoder to verify post-refresh state.
4. Remove A; after cache/revocation window policy, JWT A is rejected.
5. Take JWKS down when a JWT carries an unknown `kid`; that token **must not be accepted**.

**Solution guidance:** "Changed stub body" does not prove "decoder read the new body." Assert JWKS request counts and signed-token outcomes for real proof. Never use arbitrary sleeps to wait out caches without knowing TTL/refresh policies.

### Exercise 7 — Fail-closed opaque introspection

Given token `opaque-it-001`:

- Introspection returns `active=true` + scope `orders.read` + tenant A → GET A succeeds.
- Introspection returns `active=false` → 401.
- Introspection returns `active=true` lacking scope → 403.
- Introspection endpoint unreachable → app denies access per error policy, never assuming `active=true`.
- With a 60-second introspection cache: document the **revocation delay** and which test verifies that rule.

**Solution guidance:** Never treat opaque tokens as JWTs. Error mapping may return 401 or a controlled 5xx depending on failure class/config, yet **never** permit access when the token has not been verified.

### Exercise 8 — Reviewing a PR that changes claims

A new IdP switches the `scope` claim from string `"orders.read orders.write"` to array `["orders.read","orders.write"]` and changes `aud` from `orders-api` to `frontend-web`.

Write a review covering:

1. Can the current Spring Security converter parse the new format?
2. Would accepting the new audience at the Resource Server introduce token substitution?
3. How does a client/web ID token audience differ from an API access token audience?
4. Is a backward-compatibility window required for older tokens?
5. Which JWT, scope, tenant, OIDC login, and full-path HTTP tests must be updated?

**Solution guidance:** Never "loosen the API audience" simply because a new token looks different; ensure the IdP issues an **API-targeted access token** with the right mapper. Claim-format changes may require a custom converter; tests must confirm permissions never escalate unintentionally.

### Exercise 9 — Scope-verified test report

Complete the template:

```text
Requirement: REQ-ORDER-AUTH-01
Public entry: GET /api/orders/{id}
Provider model: JWT Resource Server with test RSA signer + JWKS HTTP stub
Real: Spring Boot server, Bearer filter, NimbusJwtDecoder,
      issuer/audience validators, order query, PostgreSQL Testcontainers
Replaced: Authorization Server token issuance with synthetic signer/JWKS
Excluded: OIDC login, refresh token, Kafka publisher/consumer, live IdP TLS
Cases: valid own-tenant 200; wrong-tenant 404; bad signature 401;
       wrong aud 401; missing scope 403
Oracle: HTTP status/body, no cross-tenant exposure, DB row ownership
CI isolation: dynamic ports, UUID fixture, test keypair, context lifecycle
Residual risk: IdP live compatibility; JWKS failover; distributed ACL
```

**Passing criteria:** A reviewer reading the test can tell **which credentials are real, which identities are mocked, which data was committed, and which security properties remain unproved**.

## 29. OAuth2/OIDC Integration Review Checklist

- [ ] Distinguished OAuth2 **access tokens** from OIDC **ID tokens**; never swapped arbitrarily.
- [ ] Selected the right flow: Authorization Code + PKCE, Client Credentials, refresh token, or opaque introspection.
- [ ] Target boundary clearly defined: web slice, JWT/JWKS, OAuth2 client, OIDC login, PostgreSQL, or messaging.
- [ ] Tests using only `@WithMockUser`/`jwt()` are labeled as mock principals, never claiming real signature verification.
- [ ] When verifying signatures, tokens are **genuinely signed** and `JwtDecoder`/JWKS run for real.
- [ ] Test signer private keys never appear in JWKS or logs.
- [ ] Invalid JWTs rejected: bad signature, unsupported algorithm, unknown `kid`, malformed token.
- [ ] Trusted issuer/realm checked; never accepts attacker-chosen `iss` to fetch arbitrary JWKS.
- [ ] Access token audience matches the resource server; tested with tokens issued for other APIs.
- [ ] `exp`/`nbf`/clock skew tested with fixtures clear of ambiguous boundary thresholds.
- [ ] Scope/authority/role mapping matches the IdP's real claim format.
- [ ] Validly signed tokens lacking permission return 403; invalid tokens return 401 per policy.
- [ ] Tenant and object ownership checked in business service/DB, never trusting tenant authority from request bodies.
- [ ] Cross-tenant denials leak no data, body, metadata, or side effects.
- [ ] Negative mutation tests verify **zero committed rows/outbox** after 401/403.
- [ ] OAuth2 client tests hit a real HTTP token endpoint when verifying grants/client auth.
- [ ] Client Credentials tokens are not treated as user ID tokens or admins.
- [ ] OIDC login tests cover `state`, `nonce`, PKCE, callback URI, sessions/cookies, and ID token validation when in scope.
- [ ] CSRF is not disabled globally in cookie/session web apps; stateless bearer APIs are configured deliberately.
- [ ] OIDC discovery/issuer/JWKS URIs align with local/CI host/port/TLS topology.
- [ ] Keycloak/test IdPs use synthetic realms/clients/users with pinned versions and readiness checks.
- [ ] JWKS rotation tests cover A/B keys, cache refresh, and old/new tokens per policy.
- [ ] JWKS/IdP outages never bypass signatures or grant a default principal.
- [ ] Opaque introspection covers active/inactive/error cases, with explicit cache/revocation-delay policies.
- [ ] Access/refresh tokens, client secrets, authorization codes, and cookies are never written to Git or CI artifacts.
- [ ] Dynamic ports, issuer URLs, Testcontainers network aliases, and Spring TestContext caching do not conflict.
- [ ] Test-managed transactions are never confused with HTTP server thread commits.
- [ ] Browser login sessions, `state`, `nonce`, and JWT fixtures are isolated across parallel test jobs.
- [ ] Rejected requests never flow through Kafka/consumers to create unauthorized side effects.
- [ ] Test reports confirm test methods **executed**, rather than skipped / 0 tests.
- [ ] Reports distinguish IdP test stubs, IdP sandboxes, and production providers without overclaiming.

## 30. Summary

**Integrating OAuth2 or OIDC in an appropriate test environment** means picking the exact seams that must remain real. For straightforward authorization rules, Spring Security Test mock principals keep feedback fast. When testing **JWT signatures, JWKS, issuer, audience, scopes, and tenant ownership**, run real Bearer filters/decoders, test-key-signed JWTs, JWKS endpoints, and real business persistence. When testing **Authorization Code + PKCE, OIDC login, state/nonce, token exchange, client registrations, and sessions**, run a full-protocol IdP such as Keycloak Testcontainers or a managed sandbox—a bare JWKS stub is not enough.

Security tests do not stop at HTTP status codes. Verify **zero data leakage** across tenants, **zero transaction/outbox commits** on invalid tokens or missing permissions, and exact propagation of `iss`/`aud`/`scope`/`tenant_id` down to PostgreSQL queries. For messaging, test publishers and consumers separately without stuffing raw Bearer tokens into events to "reuse" identity. In CI, use synthetic credentials and keys, dynamic ports, per-scenario fixtures, consistent TLS/issuer settings, bounded timeouts, and a crystal-clear evidence matrix.

**Self-assessment check:** Can a validly signed JWT with the wrong audience enter your API? Can a user with read scope see another tenant's order? When JWKS goes down while a token presents an unknown `kid`, does the app fail closed? Does an OIDC callback with a wrong `state` or an ID token with a wrong `nonce` create a session? If you can answer those with **tests running across real boundaries** rather than mock principals alone, you have built a trustworthy OAuth2/OIDC testing foundation.
