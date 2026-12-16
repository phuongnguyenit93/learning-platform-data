# Defining Test Boundaries Between the Application and the Identity Provider

An API can return the right result when tested with `@WithMockUser` yet reject every request in an integration environment due to a wrong issuer, missing audience, unreachable JWKS, or mis-mapped scope-to-authority conversion. Conversely, an application may validate a JWT signature properly while still letting a user from tenant A read an order belonging to tenant B. These two kinds of defects live at **two different boundaries**: trust in the identity provider and the application's enforcement of resource-protection policies.

**Defining test boundaries between the application and the identity provider** means explicitly deciding which responsibilities must be verified inside the application, which behaviors must be checked against the OAuth 2.0/OpenID Connect (OIDC) protocol of an Identity Provider (IdP), and what can only be confirmed against a real IdP, sandbox, or deployed environment. The goal is not to boot a full IdP for every test, but to gather **evidence at the right layer** so you avoid false-green tests while keeping CI stable.

This lesson belongs to the **Authentication and Authorization** chapter in the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module focuses on verifying real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation. Examples use Java, Spring Boot 3.x, Spring Security 6.x, PostgreSQL, and IdP testing components; verify exact APIs and dependencies against your project's versions.

**After this lesson, learners can:**

- Trace the trust path: browser/client → IdP → access token → resource server → database.
- Distinguish authentication, authorization, token validation, login flow, and user provisioning.
- Choose `@WithMockUser`/`jwt()`, HTTP/JWKS stubs, an IdP container, or an IdP sandbox based on the risk under test.
- Write contract tests for issuer, signature, algorithm, expiration, audience, scopes, tenant, 401/403 errors, and JWKS rotation.
- Test the OIDC discovery/code-exchange flow when the application is **actually an OAuth2 client**, without confusing it with a resource server that only validates access tokens.
- Combine Spring Security with PostgreSQL Testcontainers to verify object-level access control and committed side effects.
- Design fixture, token, and IdP isolation so parallel CI does not leak secrets or depend on uncontrolled infrastructure.

## 1. Start by Assigning Roles: What Do the Application and the IdP Each Do?

A typical architecture:

```mermaid
flowchart LR
    USER["User / Browser"] --> CLIENT["Web/Mobile Client"]
    CLIENT -->|Login / OIDC| IDP["Identity Provider"]
    IDP -->|Token response| CLIENT
    CLIENT -->|Authorization: Bearer access token| API["API / Resource Server"]
    API -->|JWKS / introspection when needed| IDP
    API --> AUTHZ["Application authorization"]
    AUTHZ --> SVC["OrderService"]
    SVC --> DB[("PostgreSQL")]
    SVC --> OUT["Outbox / Broker"]
```

The **Identity Provider / Authorization Server** is typically responsible for managing identities, authentication, token issuance, keys, and the corresponding protocol endpoints. The **Resource Server** is responsible for receiving and validating the access tokens it accepts, and then enforcing authorization over its own APIs and resources.

To test properly, separate responsibilities:

| Responsibility | Typically belongs to | What the integration test must prove |
|---|---|---|
| User enters credentials, MFA, login session | IdP | Real login/OIDC flow test with an appropriate IdP or sandbox |
| Token signed with the right private key | IdP | Token issuer contract, valid key, signing algorithm |
| Publish JWKS public keys | IdP | HTTP JWKS endpoint, key IDs, rotation/cache |
| Access token has matching issuer/audience/scope | Issued by IdP; checked by resource server | Token validation matches API policy |
| Parse `Authorization: Bearer ...` | Resource server/security filter | Missing/malformed token returns 401 properly |
| Signature, `exp`, `nbf`, issuer, audience | Resource server/decoder | Reject invalid tokens |
| Mapping scope/role/claims → authorities | Resource server/app | Authorities have accurate semantics |
| Tenant/row ownership | Application | Tenant A cannot read/write tenant B resources |
| Order state transition policy | Domain service | Only authorized actors meeting business rules succeed |
| Write audit/outbox after operation | Application and infrastructure | Transaction/commit/event are accurate |
| Actual token revocation/logout | IdP; resource server depending on token model | Revocation/introspection/cache semantics are defined |
| Gateway validates token | Gateway if configured | App still verifies whether identity comes from a trusted source |

**Do not shift business authorization responsibility onto the IdP merely because a token carries a `tenant_id` or `roles` claim.** The token supplies identity/delegation information; the application must decide whether that identity is allowed to access a **specific resource** at request time.

## 2. Pin Down the Type of Application Under Test

An application can play several different roles:

1. **OAuth2/OIDC client (Relying Party)**: redirects the user to the IdP, receives an authorization code, exchanges the code for tokens, verifies the ID token, and creates a session or `OAuth2AuthorizedClient`.
2. **Resource Server**: receives the caller's access token and protects APIs via JWT validation or opaque-token introspection.
3. **Machine-to-machine client**: obtains an access token using client credentials, then calls another API.
4. **Gateway/BFF**: verifies or forwards identity context, cookies/sessions, and tokens.
5. **A service that is both client and resource server**: receives a token from the caller and calls downstream services, potentially needing token exchange/propagation per policy.

### 2.1. What functionality needs testing for each role?

| Role | Flow to test | What not to assume |
|---|---|---|
| OIDC login client | Discovery, redirect/state/nonce, code exchange, callback, session | A simple `jwt()` test has verified login |
| JWT resource server | Bearer parsing, JWT verification, iss/aud/exp/nbf, authorities, 401/403 | IdP login UI is needed for every API test |
| Opaque token resource server | HTTPS introspection, active token, client auth, cache, outage | JWKS signature validation applies to an opaque token |
| Client credentials consumer | Token request, client auth, scopes, cache/expiry, retry | Token endpoint is always available and returns valid format |
| Token forwarding service | Outbound propagation, audience, least privilege | Upstream access tokens can be forwarded to any downstream |
| Gateway | Auth chain, mTLS/headers, principal propagation | App can trust `X-User-ID` from any arbitrary client |

If the task is testing a **REST controller using Spring Security Resource Server**, creating a fake JWT in Spring Security Test is useful for authorization rules. However, to verify **IdP OAuth2 authorization code login**, you need tests for `oauth2Login()` or the real redirect/token-exchange/gateway path as appropriate to the goal.

## 3. Distinguish Authentication from Authorization

**Authentication (AuthN)**: Who is the caller and is the identity proof/token trustworthy? For example, the token has a valid signature, a valid issuer, and has not expired.

**Authorization (AuthZ)**: What is that caller allowed to do with a specific resource? For example, the user has the `orders.read` scope, yet is only allowed to read orders in their own tenant.

**Identity context**: Data about the caller such as `sub`, `iss`, `aud`, `scope`, `roles`, and `tenant_id`. These must be processed according to a defined claim contract, never treating arbitrary client-supplied strings as truth.

```mermaid
flowchart TD
    R["GET /api/orders/{id}"] --> B{"Has Bearer token?"}
    B -- "No" --> U401["401 UNAUTHORIZED"]
    B -- "Yes" --> V{"Is token valid?"}
    V -- "No" --> U401
    V -- "Yes" --> S{"Has scope orders.read?"}
    S -- "No" --> U403["403 FORBIDDEN"]
    S -- "Yes" --> O{"Does order belong to tenant/principal?"}
    O -- "No" --> DENY["403 or 404 per privacy contract"]
    O -- "Yes" --> OK["200 OK + response"]
```

A valid `orders.read` token **does not by default grant read access to every order**. Object-level authorization must check against real data or a sufficiently faithful domain authorization adapter.

### 3.1. 401 vs. 403

- **401 Unauthorized** is typically used when the request lacks valid credentials to be authenticated. The response may include `WWW-Authenticate: Bearer ...` per the RFC/implementation.
- **403 Forbidden** is typically used when the caller is authenticated but lacks permission for the operation or resource.

Some APIs intentionally return `404` when another tenant's resource should not have its existence disclosed; this is a **privacy contract** decision that must be applied consistently, not a rule that "you must always use 403."

| Input | Detection layer | Common expected status |
|---|---|---|
| Missing bearer token | Security entry point | 401 |
| Malformed bearer token / bad signature | Decoder/security filter | 401 |
| Expired token | Token validator | 401 |
| Unacceptable token issuer/audience | Token validator | 401 |
| Valid token missing required scope | Access decision | 403 |
| Valid user from another tenant | Application authorization | 403 or 404 per policy |
| Authenticated request with invalid JSON | Request binding | 400 if security already passed |
| Valid token with sufficient permissions | Controller/domain | 2xx or appropriate business status |

Do not assert `is4xxClientError()` across the board. Tests must observe the **exact rejection point** and verify that services and databases are not wrongly invoked or written to.

## 4. OAuth 2.0, OIDC, and Token Types Must Not Be Mixed

OAuth 2.0 is an authorization framework. OIDC adds an authentication layer so clients can verify user identity through a defined workflow. The related tokens serve different purposes:

| Token | Purpose | Should it be sent to a Resource Server API? |
|---|---|---|
| **Access token** | Client calls protected resources per scope/audience | Yes, if the resource server accepts it |
| **ID token (OIDC)** | Relying Party verifies the authentication event/user identity | **Do not** use as an API bearer token in place of an access token |
| **Refresh token** | Client obtains a new access token when permitted | Do not send directly to an API resource |
| **Session cookie** | Maintains session state in client/web app | Depends on app type; not an OAuth bearer token |
| **Opaque access token** | Token without a public JWT structure | API typically introspects or uses a dedicated mechanism |
| **JWT access token** | Token carrying claims, signed/verified per profile | API verifies the exact claims and signature |

JWTs are **not mandatory** in OAuth2. Access tokens can be opaque. ID tokens are usually JWTs in OIDC, but that does not mean every JWT received is an access token intended for an API.

### 4.1. Why must tests block misused ID tokens?

A system might accidentally check only signature and issuer, allowing any IdP-signed JWT into the API, including an ID token whose `aud` points to the OIDC client rather than the resource server. Therefore, validating **audience and token purpose/type/profile** per contract is crucial. A token with a valid signature whose `aud` does not include this API must be rejected.

Do not interpret the `aud` claim as a single fixed string if the IdP issues multiple audiences in an array; choose validation logic conforming to standards/libraries and published policy.

## 5. JWT and JWKS: "Properly Signed" Is Necessary but Not Sufficient

A JWT typically looks like:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Example **illustrating decoded JSON structure**, not a real usable bearer token:

```json
{
  "header": {
    "alg": "RS256",
    "kid": "key-2026-12"
  },
  "payload": {
    "iss": "https://identity.example.test/realms/checkout",
    "sub": "user-123",
    "aud": ["checkout-api"],
    "exp": 1797200000,
    "nbf": 1797190000,
    "scope": "orders.read orders.write",
    "tenant_id": "tenant-A"
  }
}
```

Which properties must a resource server check?

- **Signature**: valid signature with a trusted key and an allowed algorithm.
- **Issuer (`iss`)**: exact IdP/realm/tenant accepted by the application; avoid matching merely on similar hostnames.
- **Audience (`aud`)**: token was issued for this specific accepted API/target.
- **Expiration (`exp`)**: token has not expired within allowed clock skew.
- **Not before (`nbf`)**: token is not used before its valid-from timestamp.
- **Token type/purpose**: matches the access token type per the identity contract.
- **Subject (`sub`)** and required claims: format, non-empty, and link to internal principal.
- **Scope/roles**: accurate mapping without privilege escalation from untrusted claims.
- **Key rotation**: able to fetch new keys from JWKS and reject untrusted keys outside policy.

Do not merely assert that the string has dots or that the JSON payload parses. Base64url decoding **does not verify the signature**. Do not let code pick `alg` arbitrarily from the token header without an allowlist; in particular, never accept `alg=none` in a system requiring signed JWTs.

### 5.1. JWT failures that must have negative tests

| Failure | Expectation at resource server |
|---|---|
| Forged signature / one byte changed in payload | 401, does not enter business layer |
| Header `alg=none` | 401 when policy requires signed tokens |
| Token signed with another issuer's key | 401 |
| `iss` is a different environment/realm | 401 |
| `aud` points to a different service | 401 |
| `exp` in the past | 401 |
| `nbf` in the future | 401 when beyond allowed skew |
| Token has read scope but calls write endpoint | 403 |
| Properly signed token belonging to another tenant | 403/404 per resource policy |
| JWKS URL unreachable when fetch is needed | Behavior per client cache/error policy, never accept unverified token |
| Valid token missing a required app claim | 401/403 or other clearly defined contract |

**Spring Security Note:** Depending on configuration, the default decoder may validate signature, timestamps, and issuer, but **audience is not always validated automatically just because the JWT contains an `aud` claim**. Configure an audience validator appropriate for your Spring Security/Boot version and write tests to verify it; do not assume framework properties protect the entire contract out of the box.

## 6. JWKS: The Trust Boundary at the Public Keys Endpoint

JSON Web Key Set (JWKS) publishes public keys so resource servers can verify signed JWTs. A key set can hold multiple `kid` entries for key rotation. Resource servers typically cache JWKS and refresh according to decoder/library behavior.

```mermaid
sequenceDiagram
    participant C as API Client
    participant A as Resource Server
    participant D as JWT Decoder / JWKS Cache
    participant I as Identity Provider
    C->>A: Authorization: Bearer JWT (kid=k2)
    A->>D: Validate signature, iss, aud, time
    D->>I: GET JWKS when needed / cache miss
    I-->>D: Public keys k1, k2
    D-->>A: Token trusted or rejected
    A-->>C: 2xx or 401/403
```

### 6.1. What to test at the application ↔ JWKS boundary?

1. The application calls the **configured trusted** JWKS endpoint, not an arbitrary URL taken from the token.
2. The token carries a valid `kid` matching a public key and an allowed algorithm.
3. When rotation adds a new key, the resource server updates its key set according to the cache refresh policy.
4. When JWKS is temporarily unavailable, the application does not accept signatures that **have never been verified**.
5. When an old key is retired, tokens are handled according to rotation overlap and cache policy.
6. Never log private keys, access tokens, or `Authorization` headers.
7. Never use `kid` as a file path or arbitrary SQL query input; it is untrusted data from the token header.

### 6.2. How to split JWKS tests

- **Unit authorization test**: bypasses signature via a test security context; does not need JWKS.
- **JWT decoder test**: signs tokens with a test private key, serves the JWKS public key via an HTTP stub, and verifies signature/issuer/audience/timestamps.
- **IdP compatibility test**: obtains real tokens from an IdP container/sandbox, calls the API, and tests the JWT decoder.
- **Deployment smoke**: verifies TLS/DNS/proxy/network/cache in a real running environment.

A test using the `jwt()` request post-processor **does not prove the JWKS endpoint was called** or that signatures were verified; this must be stated explicitly when reporting results.

## 7. Opaque Tokens and Token Introspection Are a Different Integration Path

If the IdP issues opaque access tokens, the Resource Server may call an introspection endpoint per RFC 7662 (or compatible mechanism) to determine whether a token is active. In this model, the IdP can become a **runtime dependency** for certain requests or token cache misses.

```mermaid
flowchart LR
    C["Bearer opaque-token"] --> A["API Resource Server"]
    A --> INT["OpaqueTokenIntrospector"]
    INT --> IDP["IdP introspection endpoint"]
    IDP -->|active/scopes/sub| INT
    INT --> A
    A --> AUTHZ["Policy + tenant access"]
```

The test matrix differs from JWTs:

| Case | JWT with JWKS | Opaque token introspection |
|---|---|---|
| Valid token | Verify signature locally using key cache | IdP returns `active=true` and matching info |
| Revoked token | JWT is typically hard to revoke immediately without extra mechanisms | Introspection can reflect `active=false` per cache policy |
| IdP offline | Tokens with cached keys can still be verified | Introspection call may fail if uncached |
| Key rotation | JWKS rotation | Not necessarily relevant to opaque tokens |
| Client authentication to IdP | JWKS is usually a public endpoint | Introspection typically requires valid client credentials |

Do not use a fake `JWTDecoder` to test opaque tokens and then claim revocation/introspection was tested. In real tests, stub `active=true`, `active=false`, endpoint timeout, 5xx, wrong client credentials, invalid responses, and caching behavior.

## 8. Authentication Boundary Differs from Service Authorization Boundary

Example API:

```http
GET /api/v1/orders/920b005d-1d22-43c7-b457-ea4983bb5610
Authorization: Bearer <access-token>
Accept: application/json
```

The token carries:

```json
{
  "sub": "user-A",
  "tenant_id": "tenant-A",
  "scope": "orders.read"
}
```

The database row has `tenant_id = tenant-B`. The JWT may be completely valid in signature and basic read scope. Yet the final decision must check:

- Which tenant does the principal belong to?
- Is that person allowed to read this specific order?
- Is the order hidden under a privacy/security policy?
- Are there other object-level permissions or relationship-based rules?

**Object-level authorization must be verified against real data or a sufficiently faithful authorization service adapter.** It cannot be inferred from a successful IdP login test.

### 8.1. Where does Tenant ID come from?

Possible sources include:

- A claim after the JWT **has already been validated**.
- Membership/permissions in PostgreSQL.
- An IAM/policy engine service invoked via a trusted adapter.
- Route tenant ID used as an **input to validate**, not something that grants permission by itself.

Never trust an arbitrary client-sent `X-Tenant-ID` header just because the header name says "tenant." A test must intentionally send a tenant A token with a path/query/header requesting tenant B and assert rejection at the authorization boundary.

## 9. Test Layer Selection Matrix to Avoid Booting an IdP for Every Case

| Goal | Mock principal / `jwt()` | Stub JWKS/IdP HTTP | Real IdP container | IdP sandbox/deployment |
|---|---|---|---|---|
| Controller validation after AuthN | Suitable | Optional | Not needed per case | Not needed |
| `@PreAuthorize` and scope mapping | Suitable if converter is properly wired | Possible | Possible | Smoke only |
| JWT signature, issuer, audience | **No** | Suitable with real signed test tokens | Suitable | Needed for production-like config |
| JWKS HTTP error/rotation | No | **Best for fault injection** | Possible | Do not break shared sandbox |
| OIDC discovery/code exchange | No | HTTP stub suitable for client contract | Suitable for happy path | End-to-end smoke |
| IdP login UI/MFA/consent | No | Cannot fully simulate UI/security semantics | Suitable within local IdP limits | Suitable in sandbox |
| Opaque token introspection | No | Stub introspection HTTP | Suitable | Service integration smoke |
| Tenant/order authorization | Suitable for policy unit | Does not replace DB | IdP does not replace DB | Not needed per row test |
| DB commit/audit/outbox | No | No | Combine with PostgreSQL Testcontainers | Deploy smoke only |
| TLS/mTLS/proxy/redirect URIs | No | Only tests HTTP-stub-level config | Partial | Critical for deployment smoke |
| IdP-specific claim formats/role mappers | Explicitly designed claim fixtures | Partial | **Suitable** | Pre-release smoke |

**Takeaway:** Each test layer supports a bounded claim. `@WithMockUser` can prove method authorization, but does not prove bearer tokens are verified. An IdP container can prove tokens are issued properly for a test realm, but does not by itself prove tenant isolation of orders in the database.

## 10. A Layered Contract Strategy

```mermaid
flowchart TD
    A["Unit: business/authorization policy"] --> B["Spring Security slice: filter, method rules"]
    B --> C["JWT/JWKS or introspection contract tests"]
    C --> D["IdP container: real token issuance + API"]
    D --> E["API + PostgreSQL: tenant/resource side effects"]
    E --> F["Deployment smoke: TLS/gateway/real IdP config"]
```

This is **not** a requirement to run every feature through all 6 layers. Different layers test different kinds of risk:

- **Fast and numerous cases:** policy tests, permission matrices, controller validation.
- **Moderate:** testing HTTP bearer authentication with the real Spring Security filter chain.
- **External contracts:** JWKS/introspection/IdP HTTP contracts, token formats, errors.
- **System fidelity:** real JWT → API → service → DB, side effects.
- **Deployment:** DNS/TLS, IdP hostname, callback URI, proxy headers, clock skew, and secrets provisioning.

Each bug encountered should be placed at the **narrowest layer capable of catching that regression**, without spinning up Keycloak just for field validation.

## 11. Spring Security Resource Server and the Application's Verification Scope

Example Spring Boot 3.x / Spring Security 6.x application receiving a JWT access token:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/realms/checkout
          jwk-set-uri: https://identity.example.test/realms/checkout/protocol/openid-connect/certs
```

These are illustrative URLs. In supported versions, configuring both `issuer-uri` and `jwk-set-uri` can avoid discovery dependency during startup while still validating the issuer, though actual behavior must be confirmed for your version. Never point negative tests at a production IdP.

```java
@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        return http
            .sessionManagement(session -> session
                .sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

The pattern above is for a stateless bearer API. Do not automatically disable CSRF if the application uses browser cookies/sessions or adds cookie-authenticated routes. `@EnableMethodSecurity` enables `@PreAuthorize` on the corresponding proxies.

### 11.1. Audience validators are not included by default

Spring Security can automatically validate signatures, timestamps, and issuer per configuration; however, **API-specific audience validation must be verified via configuration and tests**, rather than assuming every major version enforces it out of the box.

Example using `NimbusJwtDecoder`:

```java
@Bean
JwtDecoder jwtDecoder(
        String jwksUri,
        String expectedIssuer) {

    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withJwkSetUri(jwksUri)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

    OAuth2TokenValidator<Jwt> standard =
        JwtValidators.createDefaultWithIssuer(
            expectedIssuer
        );

    OAuth2TokenValidator<Jwt> audience = token -> {
        if (token.getAudience().contains("checkout-api")) {
            return OAuth2TokenValidatorResult.success();
        }

        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error(
                "invalid_token",
                "Audience not accepted",
                null
            )
        );
    };

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            standard, audience
        )
    );
    return decoder;
}
```

`jwksUri` and `expectedIssuer` here are parameters supplied by application configuration; there are **no automatic String beans** in a real project. You can use a validated configuration-properties bean; before using this snippet, add appropriate wiring/constructors and imports. When the IdP allows multiple issuers/audiences or other algorithms, construct an allowlist policy matching the contract.

### 11.2. Scope/role claims must be mapped properly

Spring Security typically converts `scope` or `scp` into `SCOPE_`-prefixed authorities via the default converter. However, `roles`, `realm_access.roles`, or group claims are IdP-specific and do not automatically become all the `ROLE_*` authorities your code expects. If the app needs to map realm/client roles, provide a dedicated `JwtAuthenticationConverter` and test that converter directly.

## 12. When to Use `@WithMockUser` and `jwt()` in MockMvc?

`@WithMockUser` creates a mock principal for cases testing **authorization**, not token verification:

```java
@Test
@WithMockUser(
    username = "user-A",
    authorities = { "SCOPE_orders.read" }
)
void userWithReadScopeCanReachEndpoint() {
    // Assert via MockMvc on a controller with real method security.
}
```

However, `@WithMockUser` does not create an access token, does not verify signature/issuer/audience/JWKS, and typically supplies a `UsernamePasswordAuthenticationToken` rather than a `JwtAuthenticationToken`. Controllers needing `@AuthenticationPrincipal Jwt` should use `jwt()` to match the principal type more closely.

```java
mvc.perform(get("/api/v1/orders/{id}", orderId)
        .with(jwt()
            .jwt(token -> token
                .subject("user-A")
                .claim("tenant_id", "tenant-A")
                .claim("scope", "orders.read")
            )
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_orders.read"
                )
            )
        )
    )
    .andExpect(status().isOk());
```

**Claim boundary:** `jwt()` creates a test authentication context. It does not send a signed Bearer JWT through the decoder/JWKS; when supplying `authorities` directly as shown above, it also bypasses the production claim-to-authority converter. To test the converter, test the converter explicitly or send a real signed JWT via the HTTP `Authorization` header.

| Goal | Is `@WithMockUser`/`jwt()` sufficient? | Additional tests needed |
|---|---|---|
| Controller authorization after AuthN | Yes, if filters/method security are enabled | IdP not mandatory |
| Invalid JWT signature | No | Signed JWT + real decoder |
| Wrong issuer/audience/expiry | No | JWT validators + negative cases |
| JWKS cache/rotation | No | JWKS HTTP stub |
| IdP role mapper | Only if real claims are passed and converter is tested | IdP container for production mapper |
| Tenant/order row access | Can use `jwt()` | Real database when testing row-level access |
| OIDC login redirect + code exchange | No | OAuth2 client + IdP endpoints |

## 13. Coarse Permissions Differ from Object-Level Authorization

A controller may use scopes to protect an endpoint:

```java
@RestController
@RequestMapping("/api/v1/orders")
class OrderController {

    private final OrderQueryService service;

    OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    OrderResponse getOrder(
            @PathVariable UUID id,
            @AuthenticationPrincipal Jwt jwt) {

        return service.findVisibleOrder(
            id,
            jwt.getSubject(),
            jwt.getClaimAsString("tenant_id")
        );
    }
}
```

Yet `orders.read` is only a coarse-grained permission. The service must verify that the user has rights to the **specific order**:

```java
@Service
class OrderQueryService {

    private final OrderRepository orders;
    private final TenantMembershipService membership;

    OrderQueryService(
            OrderRepository orders,
            TenantMembershipService membership) {
        this.orders = orders;
        this.membership = membership;
    }

    @Transactional(readOnly = true)
    OrderResponse findVisibleOrder(
            UUID id, String subject, String tenantId) {

        if (tenantId == null
                || !membership.isActiveMember(
                    subject, tenantId
                )) {
            throw new AccessDeniedException(
                "Tenant access denied"
            );
        }

        OrderEntity entity =
            orders.findByIdAndTenantId(id, tenantId)
                .orElseThrow(() ->
                    new OrderNotFoundException(id)
                );

        return OrderResponse.from(entity);
    }
}
```

The types/methods `OrderRepository.findByIdAndTenantId`, `TenantMembershipService`, and `OrderResponse.from` are assumed domain components. Querying by tenant mitigates IDOR/BOLA risk; checking current membership avoids relying solely on stale claims if the business contract requires reflecting revoked permissions. If the service is also invoked via queues or gRPC, it needs an appropriate identity/authorization boundary so other entry points cannot bypass the policy.

Some APIs return `404` instead of `403` for orders belonging to another tenant to avoid confirming resource existence; this is a privacy contract that must be applied consistently. Tests must not assume a single status across all systems.

## 14. `@WebMvcTest` for 401 and 403 Without Claiming JWT Signature Was Verified

Example slice test with real controller, method security, and mocked service:

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet
    .request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet
    .request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet
    .result.MockMvcResultMatchers.status;

@WebMvcTest(controllers = OrderController.class)
@Import({
    OrderControllerSecurityTest.MockDependencies.class,
    ApiSecurityConfiguration.class
})
class OrderControllerSecurityTest {

    @Autowired MockMvc mvc;
    @Autowired OrderQueryService service;

    @BeforeEach
    void resetService() {
        Mockito.reset(service);
    }

    @Test
    void noCredentialsReturns401() throws Exception {
        mvc.perform(get("/api/v1/orders/{id}",
                UUID.randomUUID()))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(service);
    }

    @Test
    void noReadScopeReturns403() throws Exception {
        mvc.perform(get("/api/v1/orders/{id}",
                    UUID.randomUUID())
                .with(jwt()
                    .jwt(token -> token
                        .subject("user-A")
                        .claim("tenant_id", "tenant-A")
                    )
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_orders.write"
                        )
                    )
                )
            )
            .andExpect(status().isForbidden());

        verifyNoInteractions(service);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class MockDependencies {
        @Bean
        OrderQueryService orderQueryService() {
            return Mockito.mock(OrderQueryService.class);
        }
    }
}
```

This illustration requires separating files and adding imports/dependencies and the real security configuration. `@EnableMethodSecurity` must be active and the filter chain loaded. Some setups need a mocked `JwtDecoder` bean for the Spring Security context to start, yet this test **does not use the decoder to verify signatures**. Do not infer from HTTP status codes that all JWT rules were checked.

## 15. Testing JWT Signature/Issuer/Audience with a JWKS HTTP Stub

Use a test-only RSA key to sign an access token, an HTTP stub returning the public key in JWKS, and send a real `Authorization: Bearer ...` header to the Spring Security filter chain:

```mermaid
sequenceDiagram
    participant T as JUnit
    participant W as JWKS Stub
    participant F as Bearer Filter
    participant D as JwtDecoder
    participant C as Controller
    T->>T: Generate RSA key and sign JWT
    T->>W: Expose public JWKS
    T->>F: Bearer signed JWT
    F->>D: Validate signature/iss/aud/exp
    D->>W: Fetch JWKS on cache miss
    W-->>D: Trusted public keys
    D-->>F: Authentication or error
    F->>C: Authorized request
    C-->>T: Response
```

### 15.1. Generating a key and signing a token with Nimbus

```java
RSAKey testKey = new RSAKeyGenerator(2048)
    .keyID("it-key-1")
    .generate();

String jwksJson =
    new JWKSet(testKey.toPublicJWK()).toString();

String issuer = idp.baseUrl() + "/issuer";

SignedJWT signed = new SignedJWT(
    new JWSHeader.Builder(JWSAlgorithm.RS256)
        .keyID(testKey.getKeyID())
        .type(JOSEObjectType.JWT)
        .build(),
    new JWTClaimsSet.Builder()
        .issuer(issuer)
        .subject("user-A")
        .audience("checkout-api")
        .issueTime(new Date())
        .notBeforeTime(
            Date.from(Instant.now().minusSeconds(5))
        )
        .expirationTime(
            Date.from(Instant.now().plusSeconds(300))
        )
        .claim("scope", "orders.read")
        .claim("tenant_id", "tenant-A")
        .build()
);

signed.sign(
    new RSASSASigner(testKey.toPrivateKey())
);

String token = signed.serialize();
```

`idp` is assumed to be a WireMock/MockWebServer running on a **dynamic port** and serving `jwksJson` at `/jwks`; the token issuer must match the validator. Never use production private keys in tests. Nimbus/JWT imports and packages must match your project version.

### 15.2. Providing endpoints via Spring TestContext

```java
@DynamicPropertySource
static void idpProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.security.oauth2.resourceserver.jwt.issuer-uri",
        () -> idp.baseUrl() + "/issuer"
    );
    registry.add(
        "spring.security.oauth2.resourceserver.jwt.jwk-set-uri",
        () -> idp.baseUrl() + "/jwks"
    );
}
```

With `@SpringBootTest(webEnvironment=MOCK)`, `@AutoConfigureMockMvc`, and the real decoder configured:

```java
mvc.perform(get("/api/v1/orders/{id}", orderId)
        .header("Authorization", "Bearer " + token)
        .accept(MediaType.APPLICATION_JSON)
    )
    .andExpect(status().isOk());
```

A `200` result occurs only when the token is valid, scope/tenant match, and the order fixture exists. **Unlike `jwt()`**: this request passes through `BearerTokenAuthenticationFilter`/decoder and actually verifies signature, issuer, and audience when the validators are enabled.

### 15.3. JWKS negative test matrix

| Token/IdP variant | Expected |
|---|---|
| Valid RSA signature, valid issuer/audience/time | Passes authentication |
| Signature created with another private key | 401 |
| Token payload altered after signing | 401 |
| `kid` does not match public keys | 401 per refresh/reject policy |
| `iss` from another realm | 401 |
| `aud` does not contain this API | 401 if audience validator is configured |
| `exp` in the past | 401 |
| `nbf` too far in the future | 401 |
| Disallowed algorithm in JWT header | 401 |
| Insufficient scope with valid token | 403 |
| JWKS unavailable on cache miss | Fail closed, do not grant access without verification |
| JWKS has both old and new keys | Handled per rotation overlap policy |

Decoders typically **cache JWKS**; tests must not demand an HTTP GET on every request. When testing rotation, create controlled refresh/decoder lifecycle conditions instead of fixed sleeps. If you use a static stub in a test class and stop it before the cached Spring context expires, subsequent test classes may fail; synchronize lifecycles accordingly.

## 16. Testing an IdP Container/Sandbox to Confirm Provider Contracts

A JWKS stub tests cryptographic and HTTP validation rules effectively, but does not prove a specific IdP **issues tokens with the expected claim mappers, scopes, and audience**. For systems using Keycloak or a hosted IdP, a real provider or test container can additionally verify:

- OIDC discovery endpoints and exact issuer string.
- Client registration and client credentials grant when the app uses M2M.
- Role/scope/audience mappers emit claims matching the schema.
- Key ID/JWKS and valid token signing.
- Refresh/revocation/introspection semantics for the specific IdP.
- Authorization code + PKCE if the application actually has a browser login client.

An IdP container can import test realms/users/clients and issue real access tokens through its endpoints. Pin image versions and assign dynamic ports; tests should wait for readiness before requesting tokens. **Do not put admin credentials, production secrets, production signing keys, or real users into fixtures.**

### 16.1. Limits of an IdP container

A standalone container still does not fully simulate federation, MFA, conditional access, tenant policies, certificates, or redirect security of a hosted production IdP. Where those matter, add appropriate sandbox/deployment smoke tests. An IdP sandbox outside CI can face quotas, maintenance, or configuration drift; do not make all unit tests depend on that external service.

## 17. When the Application Is an OIDC Login Client: Testing a Different Flow

`jwt()` and resource-server decoders do not test the OIDC authorization code flow. A web app using `oauth2Login()` can perform:

```mermaid
sequenceDiagram
    participant B as Browser
    participant APP as OAuth2 Client
    participant IDP as OIDC Provider
    B->>APP: GET /protected
    APP-->>B: Redirect authorize + state/PKCE/nonce
    B->>IDP: User login
    IDP-->>B: Redirect callback with code/state
    B->>APP: Callback
    APP->>IDP: Exchange code + verifier/client auth
    IDP-->>APP: Tokens
    APP->>APP: Verify ID token + build session
    APP-->>B: Session cookie + redirect
```

Key tests:

- `state` is properly used to prevent authorization response CSRF.
- `nonce` is verified per the OIDC flow to prevent ID token replay.
- PKCE verifier/challenge follows client policy, not merely checking that a string exists.
- Redirect URI is protected against open redirect and matches registration.
- Code is properly exchanged, and callback errors are handled safely.
- ID token issuer/audience/exp/signature/nonce are valid.
- Session cookie and logout behavior behave as expected.
- Hosted IdP/gateway impacts on TLS, proxy headers, and callback URL match deployment config.

Spring Security Test provides `oauth2Login()` to mock an authenticated OAuth2/OIDC principal at the controller layer; it **does not execute browser redirects, PKCE, code exchange, or IdP MFA**. Testing those steps requires HTTP stubs or a provider container plus targeted deployment tests.

**Mandatory distinction:** ID tokens are for OIDC Relying Parties; API resource servers typically require an **access token** with the proper audience. Never treat an ID token as an API Bearer token merely because both are JWTs.

## 18. Opaque Token Introspection: Testing a Runtime Dependency

If the IdP issues opaque tokens, the resource server can call an introspection endpoint to determine whether a token is active along with its scopes and identity context:

```json
{
  "active": true,
  "sub": "user-A",
  "client_id": "checkout-web",
  "scope": "orders.read orders.write",
  "aud": "checkout-api",
  "iss": "https://identity.example.test/realms/checkout",
  "exp": 1797200000
}
```

This is an illustrative response; each IdP may emit different claims or omit certain fields depending on the contract.

| Scenario | Introspection response/stub | Resource server expectation |
|---|---|---|
| Active token | `active=true`, valid scopes | Authenticated; proceed to policy |
| Revoked/invalid token | `active=false` | 401 |
| Token lacks read scope | `active=true`, missing `orders.read` | 403 on read endpoint |
| Active token with different audience | Mismatched `aud` | Reject if policy checks `aud` |
| Endpoint timeout | No response within deadline | Do not grant access to unverified token |
| Wrong client credentials | IdP rejects introspection | Do not bypass authentication |
| IdP HTTP 5xx | Dependency failure | Clear fail-closed/error policy; do not assume active |
| Malformed response JSON | Fails contract parsing | Reject safely, log diagnostics |
| Revoked while cache still active | Cached introspection | Revocation latency matches policy |

### 18.1. Introspection client credentials are secrets

Introspection typically requires the resource server to authenticate itself to the IdP. Tests should use test-environment-specific client ID/secret pairs and never write them to test reports or logs. With HTTP stubs, verify the request matches the expected method, endpoint, authentication, and body encoding; with an IdP container/sandbox, verify the introspection client is granted the exact required permissions.

### 18.2. Token cache and revocation

Do not claim immediate revocation if the resource server caches `active=true` for a period. Determine cache TTL, safety requirements, and outage policy. Sensitive operations may require faster token revocation or checking current permissions against an authoritative source. Tests must cover both a cache hit before revocation and behavior after the policy-mandated refresh period—not just a single request against a stub returning `active=false`.

## 19. Testing Object-Level Authorization on Real PostgreSQL

A JWT with valid scopes can still leak data if code fetches an order solely by ID:

```java
// Wrong unless authorization is enforced elsewhere:
return orderRepository.findById(orderId).orElseThrow();
```

A multi-tenant integration test should cover:

- User A belongs to tenant A.
- User B belongs to tenant B.
- Order A is tied to tenant A, order B to tenant B.
- User A has `orders.read` but cannot read order B.
- User A without `orders.write` cannot modify order A.
- Querying a non-existent order returns 404; an order in another tenant returns 403/404 per privacy contract.
- When a request is rejected, the database has zero mutation side effects.

### 19.1. Combining Spring TestContext, MockMvc, and Testcontainers

Skeleton example:

```java
@Testcontainers
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class TenantAuthorizationPostgresIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("authz_it");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url", db::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", db::getUsername
        );
        registry.add(
            "spring.datasource.password", db::getPassword
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    // Fixture: create committed tenants/users/memberships/orders,
    // each test with its own UUID to avoid collisions in CI.
}
```

Ensure appropriate application root, Flyway/Liquibase migrations, JDBC driver, Spring Security, and domain schema. `@Container static` follows the JUnit class lifecycle whereas the Spring TestContext cache may outlive it; avoid reusing a cached datasource pointing to a stopped container.

### 19.2. Test user A reading order B

```java
UUID orderB = seedCommittedOrder("tenant-B");

mvc.perform(get("/api/v1/orders/{id}", orderB)
        .with(jwt()
            .jwt(token -> token
                .subject("user-A")
                .claim("tenant_id", "tenant-A")
            )
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_orders.read"
                )
            )
        )
    )
    .andExpect(status().isNotFound());
```

Expecting `404` is only right if the application intentionally hides cross-tenant resources; others may choose `403`. `seedCommittedOrder` is an assumed fixture helper that writes and commits to real PostgreSQL, not a Mockito stub.

This test **intentionally uses `jwt()`** to focus on row + SQL permissions; it does not verify signatures. Another JWT/JWKS test verifies authentication; a smoke test combining a real signed bearer token with the DB should also exist to protect the wiring between the two layers.

### 19.3. Anti-BOLA/IDOR tests must cover the write path as well

Reading the wrong data leaks information; writing the wrong resource corrupts state:

```text
PATCH /api/v1/orders/<order-B-id>/cancel
Bearer JWT subject=user-A, tenant=tenant-A,
scope=orders.write
```

Assert the rejection status, verify **order B's row retains its prior state** in committed DB queries, and confirm no unauthorized outbox/events were emitted. If the service records security audit entries for rejected attempts, distinguish valid security audit events from unauthorized business mutations; test against the defined contract.

## 20. 401/403 Is Insufficient If External-to-DB Side Effects Already Happened

An API might validate in the wrong order: calling a payment provider or writing an outbox record before checking tenant permission. When a request returns 403 yet already emitted an event, it is still a security defect.

```mermaid
sequenceDiagram
    participant C as Unauthorized Client
    participant API as API / Security
    participant S as OrderService
    participant DB as PostgreSQL
    participant MQ as Broker
    C->>API: POST /orders/{id}/pay
    API->>S: Check permissions before side effects
    S->>DB: Read order/membership
    DB-->>S: Tenant mismatch
    S-->>API: Access denied
    API-->>C: 403/404
    Note over MQ: No unauthorized payment event emitted
```

An integration test should prove:

1. Filters/authorization prevent business code from running when credentials/scope are missing.
2. Object-level authorization runs before side-effecting business operations.
3. No committed order/payment mutations occur when the user belongs to the wrong tenant.
4. No outbox row/event is created for the rejected action, except valid audit events per contract.
5. If a database transaction rolls back, do not assume HTTP/broker side effects rolled back automatically; verify them separately.

`@Transactional` on a JUnit test method usually rolls back the test-managed transaction, which can mask whether the production service actually commits. When the goal is **committed-state assertion**, do not infer commits that way; call the public Spring service, wait for the transaction to finish, and read from a separate transaction/connection.

## 21. Token Lifecycle: Refresh, Logout, Revocation, and Key Rotation

Many regressions appear not on the first request, but on **subsequent state changes**:

- Access token expires while the client keeps calling the API.
- Refresh token is revoked yet the client keeps using it.
- User is removed from a tenant; the old JWT still carries `tenant_id` while valid.
- IdP rotates its signing key; the resource server caches the stale JWKS.
- Logout clears the app session, yet the JWT access token remains valid until expiry without additional revocation.
- Client credentials are rotated; M2M token requests need the new key/secret.
- Clock skew causes `nbf`/`exp` differences between the IdP and the API.

### 21.1. Milestones tests should distinguish

| Milestone | What to test |
|---|---|
| Token issuance | Issuer/audience/scope/claim mapper correctness |
| Token validation | Signature, time, purpose, and policy correctness |
| Near expiration | Configured allowed clock skew |
| Token expiry | API rejects with 401 |
| Refresh | Client uses the right grant, secret/session policy |
| Revocation | Latency/caching per token model |
| JWKS rotation | New key accepted properly, old key distrusted per policy |
| Membership revoked | Object-level permissions reflect consistent policy |
| Logout | App session, IdP session, and access token are not conflated |
| Key/secret rotation | Concurrent app versions keep working during overlap |

Do not assume a `JWT` has immediate revocation merely because the IdP supports logout. Similarly, a test signing a fresh JWT with a test private key does not test user federation or MFA of a real provider.

### 21.2. Time testing is not just `Thread.sleep`

When testing JWT expiration, build tokens with `exp` relative to a controlled clock or already in the past; for key rotation/JWKS caching, use explicitly configured decoder/cache lifecycle tests rather than sleeping for seconds. For browser sessions, you may need a fake clock in app logic while real IdPs and Redis TTLs still run on their system time.

## 22. Security Test Fixtures and Parallel CI

Authentication/authorization tests have many resource types to isolate:

| Resource | Appropriate fixture | Risk if shared |
|---|---|---|
| JWT signing test key | New key per class/run when needed | JWKS/key overlap cache conflicts across tests |
| JWT `sub` | Test user ID with no PII | Principal collision |
| Tenant/membership | Distinct tenant ID per invocation | Wrong authorization due to shared rows |
| Order/external reference | UUID or unique key | IDOR test reads wrong row |
| OIDC client/redirect URI | Dedicated test client per suite | Config/secret edits break other tests |
| IdP realm/users | Dedicated realm/import/container per risk | Global role/scope mutations |
| JWKS HTTP stub port | Dynamic port | Another worker binds the same port |
| Access/refresh token | Never log; scoped to scenario | Leakage or reuse outside test |
| Redis introspection cache | Test namespace/container | Revocation test reads stale cache |
| Outbox/event ID | Fresh UUID per logical event | Consumer receives wrong event |
| Database cleanup | Delete by owner | Deletes another worker's tenant/order |

### 22.1. Stale keys and tokens must be cleaned up

- For mock/signed JWT tests, use short-TTL tokens and no production secrets.
- For IdP containers, tear down the container/test realm per lifecycle.
- For IdP sandboxes, use test accounts/clients with clear ownership, retention, and allowed cleanup policies; never delete someone else's global realm.
- For databases, use transaction rollback when testing only query/SQL boundaries, but for committed-state tests clean up by owned IDs.
- For Redis token caches or revocation state, clean up dedicated namespaces; never run `FLUSHDB` on a shared Redis.
- Never log raw Bearer tokens, OIDC authorization codes, refresh tokens, client secrets, or private keys.
- On failure, log status, issuer hash, correlation ID, and non-sensitive claim names instead of dumping credentials.

### 22.2. Avoid mutating global IdP config inside test methods

If multiple CI workers share an IdP sandbox and each test edits client scopes or audience mappers, tests will interfere with one another. For destructive or rotation scenarios, use a dedicated IdP container/realm or controlled serialization; smoke tests against an IdP sandbox should favor read-only operations or test-owned clients.

## 23. When to Test JWT via a Gateway Instead of Directly Against the API?

In practice, an API gateway may validate tokens and forward identity headers to the backend. Security boundary questions include:

- Does the gateway strip arbitrary caller-supplied headers matching identity headers?
- Does the backend verify the connection origin (mTLS/network trust) before trusting forwarded identity?
- Does the backend still need to validate audience/permissions, and at which layer?
- Does the gateway drop `Authorization`, cookies, token exchange context, or correlation IDs?
- Can an internal path calling the backend directly bypass the gateway?
- Are token claims normalized/truncated properly, with no sensitive data leaked in logs?

```mermaid
flowchart LR
    C["Untrusted Client"] --> GW["API Gateway"]
    GW -->|Verified principal / trusted channel| APP["Backend Service"]
    C -. "Forged X-User-ID" .-> BLOCK["Must be blocked"]
    APP --> POLICY["Object-level authorization"]
    POLICY --> DB[("PostgreSQL")]
```

Do not put an `X-User-ID` header in an integration test and claim authentication has been tested. If the architecture delegates authentication to a gateway, you must test that the gateway prevents spoofing and that the backend only trusts headers over a protected channel. Direct-to-backend requests bypassing the gateway must be rejected or governed by a dedicated trust policy.

### 23.1. Keep each test at its exact boundary

- Unit/application tests: inject a fake verified principal context to test authorization.
- Gateway integration: send unsigned/malformed/wrong-audience tokens and forged headers; verify the gateway rejects them.
- Backend integration: ensure direct bypass cannot access data if the trust boundary is violated.
- Deployment smoke: real TLS/mTLS, forwarded headers, DNS/proxy, audience, and issuer per environment.

An API test on localhost with a valid `Authorization` header does not prove the production gateway forwards or strips headers properly.

## 24. Comprehensive Boundary-Based Test Matrix

A matrix helps clarify which tests **actually** verify the IdP contract versus internal application policy.

| ID | Scenario | Layer to run | Expectation / evidence |
|---|---|---|---|
| A01 | Controller requires authenticated principal | `@WebMvcTest`/Security | Missing identity → 401 |
| A02 | Principal lacks `orders.read` | `jwt()` + method security | 403, service not called |
| A03 | Tampered JWT signature | Signed JWT + JWKS stub | 401, rejected by decoder |
| A04 | Token signed with unknown key | JWKS stub | 401 |
| A05 | Token `iss` from another realm | JWT validator | 401 |
| A06 | Token `aud` for another service | JWT validator | 401 |
| A07 | Token `exp` in the past | JWT validator | 401 |
| A08 | Token `nbf` too far in the future | JWT validator | 401 |
| A09 | Disallowed `alg` | JWT decoder | Token rejected |
| A10 | Valid token, missing scope | Resource server + method rules | 403 |
| A11 | Custom roles claim | IdP claim fixture + converter | Authorities accurate |
| A12 | JWT has `tenant_id` A, order belongs to B | App + PostgreSQL | 403/404, no record leaked |
| A13 | User membership revoked | App authorization + DB | Access updates per policy |
| A14 | Valid signed JWT, app lacks DB access | API integration | Infrastructure error per contract, no leak |
| A15 | Opaque token `active=true` | Introspection HTTP stub | Authenticated |
| A16 | Opaque token `active=false` | Introspection stub | 401 |
| A17 | Introspection timeout/5xx | Stub/fault injection | Fail closed per policy |
| A18 | JWKS unavailable on cache miss | HTTP stub | Do not trust unverified token |
| A19 | JWKS key rotation | Decoder + stub/IdP | Rotation overlap works properly |
| A20 | IdP issues token with real mapper | IdP container | Claims/scope/aud accurate |
| A21 | OIDC login callback wrong `state` | OAuth2 client/IdP stub | Reject callback |
| A22 | OIDC auth code exchange/PKCE | OAuth2 client + IdP | Token/session accurate |
| A23 | M2M Client Credentials | Token endpoint contract | Client auth/scopes accurate |
| A24 | User A attempts to update order B | API + PostgreSQL | Committed row unmutated |
| A25 | Unauthorized action triggers event | DB + outbox/broker | No unauthorized event emitted |
| A26 | Retry request after expired token | Client token lifecycle | Fetches new token via proper flow |
| A27 | Revocation with introspection cache | App + introspection | Staleness within policy |
| A28 | Gateway forwarded identity spoof | Gateway/backend deployment test | No auth bypass |
| A29 | Two workers share an IdP sandbox | Fixture/realm ownership | No state overwritten/deleted across workers |
| A30 | Deployment smoke | Real TLS/gateway/IdP | DNS/issuer/cert/redirect aligned |

**You do not need to put all of these in a single test class.** Group A01–A02 is fast, A03–A09 tests the JWT decoder, A12–A13 guards against BOLA, A20–A23 verifies provider contracts, and A28–A30 validates deployment. Each group has different dependencies, execution times, and flakiness characteristics.

## 25. Anti-Patterns That Commonly Produce False Positives

| Anti-pattern | Why it is dangerous | Replace with |
|---|---|---|
| All API tests use `@WithMockUser` and claim JWT security | Never tests token parsing/signature/iss/aud | Add signed JWT/JWKS tests |
| All API tests run against production IdP | Slow, unisolated, fault injection disallowed | Mock for app policy, container/stub for contract |
| Only verifying JWT signature | Wrong issuer/audience/token type can still pass | Validate full token policy |
| Accepting ID tokens at the API | Wrong purpose/audience | Accept only access tokens per contract |
| Trusting caller-sent `X-Tenant-ID` header | Caller can escalate to another tenant | Verified principal + membership |
| Checking scope then querying `findById` | Leaks rows of other tenants | Object-level authorization + tenant query |
| Asserting only 401/403 without checking DB | Business code may have written before rejecting | Assert committed state and outbox |
| `jwt().authorities(...)` then claiming scope mapper is tested | Test supplies authorities manually | Test converter or real JWT |
| Mocking introspection success for every token | Ignores revocation/timeout/client auth | Negative HTTP contract tests |
| Decoding JWT via Base64URL and trusting claims | Decoding does not verify signature | Use a trusted `JwtDecoder` |
| Allowing any algorithm in token header | Can lead to algorithm confusion | Allowlist algorithms per key/issuer |
| Reusing one static test signing key for years | Reduces rotation/expiry coverage | Rotate/use dedicated keys in tests |
| Dumping tokens/secrets to logs on test failure | Leaks credentials | Redact and log correlation only |
| `Thread.sleep` waiting for JWKS refresh | Non-deterministic CI scheduling and cache | Test cache/refresh lifecycle explicitly |
| Fixed user/tenant in parallel CI | Data/role/cleanup collisions | UUID namespace per invocation |
| Creating a realm then wiping the whole IdP after tests | Breaks other workers' sandbox | Test-owned realm/client, scoped cleanup |
| Reusing a context after its container stops | Decoder points to dead JWKS URL | Align Spring/IdP container lifecycles |
| Disabling CSRF on all endpoints without analysis | Session/cookie requests may lack protection | Security policy by credential transport |
| Testing only happy path OIDC login with `oauth2Login()` | Bypasses state/nonce/PKCE/callback | IdP/client-flow tests |
| Calling internal services without a principal | Bypasses controller-level rules | Unified authorization boundary |
| Treating logout as equivalent to JWT revocation | JWT may still be valid | Test token lifecycle/revocation model |
| Resource server trusting any custom gateway header | Bypass when backend is directly reachable | Gateway+backend trust tests |

## 26. Observe Failures at the Right Layer Before Changing Tests

| Symptom | Likely cause | Verification step |
|---|---|---|
| All requests 401 only on CI | Wrong issuer/JWKS URL, clock, or bearer parsing | JWT validator errors, config/profile |
| 401 after IdP rotated keys | Cached JWKS not refreshed, wrong `kid` | Keyset/issuer cache policy |
| 401 on fresh token with valid role | Mismatched scope/role mapping | Decode verified claims and converter |
| 403 even though token has `roles` claim | Claim not mapped to authority | `JwtAuthenticationConverter` |
| 200 for user in wrong tenant | Only checking scope, missing object authorization | Repository tenant query + membership |
| 403 before controller on POST | Likely CSRF filter, not expected AuthZ | Security filter chain/entry point |
| In-process token test green, deployed 401 | Proxy/TLS/issuer redirect/secret mismatch | Deployment smoke + URL/cert config |
| Unit `jwt()` test green, signed JWT test 401 | Real decoder signature/audience/issuer differs from mock | Test key/claims/validators |
| Expired token still accepted | Clock skew/validator config | Boundary timestamps |
| Revocation does not take effect immediately | JWT/opaque cache or staleness policy | Token model + TTL |
| JWKS HTTP call timeout | IdP unavailable/network/DNS | Mock server logs, startup readiness |
| Login callback fails `state` | Session/cookie/redirect/PKCE issue | OAuth2 client flow/gateway |
| M2M client credentials fail | Client secret/scope/audience config | Token endpoint request/response |
| Authenticated yet missing principal | Wrong filter chain/context propagation | SecurityContext/test setup |
| API 403 yet outbox still has a record | Authorization ran after side effect | Service transaction/ordering |
| CI suite races during IdP fixture cleanup | Shared realm/user/client mutated | Per-worker fixture ownership |
| Token logs leak secret | Debug middleware dumps headers | Redaction and structured logs |

### 26.1. Ordered diagnostic workflow

1. Identify the **request path**: browser OIDC client, bearer resource server, opaque introspection, M2M, or gateway-forwarded identity.
2. Record request method/path, status, correlation ID, and environment **without raw tokens**.
3. Check where rejection happened: gateway, security filter, decoder, method authorization, domain authorization, or database.
4. Compare issuer/audience/scopes/role claims **after verification** against expectations.
5. If it is a JWT/JWKS error, inspect key ID, algorithm, JWKS URL, HTTP cache, and timestamps.
6. If 403, inspect authorities and DB ownership/tenant, not just JWT claims.
7. If side effects occurred, query committed DB/outbox and broker consumers by correlation ID.
8. If failing only in CI, check context cache, IdP/container lifecycle, ports, fixture IDs, secrets provisioning, clock/skew, and CI capacity.

Never fix a `401 invalid audience` failure by adding `@WithMockUser` to an integration test; doing so simply bypasses the broken boundary.

## 27. Practice Exercise: Designing Boundary Tests for Checkout

**Context:** Checkout API uses Spring Security JWT resource server. The Identity Provider issues tokens containing `sub`, `aud=checkout-api`, `scope`, and `tenant_id`; the app stores orders/memberships in PostgreSQL and publishes `OrderCreated` to an outbox. A web app also uses OIDC authorization-code login. CI runs four parallel workers.

### 27.1. Designing Test Suite A: fast authorization

- Use `@WebMvcTest` for the controller and `jwt()` for authenticated principals.
- Verify no token → 401, missing `orders.read` → 403.
- Verify claim mapping and that `@PreAuthorize` is actually active.
- Mock the domain service at the right boundary and verify it is never called when permissions are lacking.
- Do not claim Suite A tested JWT signing or the database.

### 27.2. Test Suite B: signed JWT/JWKS contract

- Use an HTTP JWKS stub with a test public key.
- Generate JWTs with real `iss`/`aud`/`exp` and signature.
- Send the Bearer token through `MockMvc` without using `jwt()`.
- Test invalid signature, wrong issuer, wrong audience, expired, future `nbf`, and missing scope.
- Test JWKS outage/rotation within a controlled context/decoder cache lifecycle.
- Conclude only that resource-server token validation was tested, not IdP user login.

### 27.3. Test Suite C: IdP contract

- Use an IdP container matching the test version/config or an approved sandbox.
- Create test clients/users/roles in a dedicated realm.
- Acquire an access token via the flow the system actually uses (e.g., client credentials).
- Verify claim mappers, issuer, audience, scope, JWKS, and token format.
- If an OIDC browser client exists, add code flow/PKCE/state/nonce tests.
- Never use real production credentials or secrets.

### 27.4. Test Suite D: resource authorization + PostgreSQL

- Seed user A/tenant A, user B/tenant B, order A/B, and distinct memberships per invocation.
- Call the API with an authenticated tenant A principal requesting order B.
- Assert 403 or 404 per policy, returning no tenant B data.
- Use PostgreSQL Testcontainers with real migrations and query committed rows.
- For rejected requests, verify no order/outbox side effects occurred.
- For valid requests, verify the committed order and matching outbox event.
- To protect full wiring, ensure at least one happy-path real signed JWT runs through the API + PostgreSQL.

### 27.5. Test Suite E: CI + deployment smoke

- Test IdP/JWKS servers and PostgreSQL containers use dynamic ports.
- Each invocation uses distinct tenant/ref/user/event IDs with ownership-based cleanup.
- Wait for readiness with proper timeouts and shutdown hooks.
- Never mutate global IdP sandbox settings while parallel workers run.
- Deployment smoke verifies TLS/gateway/certificates/redirect URIs that in-process tests cannot confirm.

### 27.6. Given–When–Then

```text
Given:
  PostgreSQL Testcontainers has run migrations.
  Order B belongs to tenant-B, user-A belongs to tenant-A.
  JWKS stub holds a trusted test public key.
  JWT is properly signed with sub=user-A, aud=checkout-api,
  tenant_id=tenant-A, scope=orders.read.

When:
  Caller sends GET /api/v1/orders/<order-B-id>
  with Authorization: Bearer <signed-jwt>.

Then:
  Resource server verifies signature/issuer/audience/expiry.
  Caller passes AuthN and coarse scope check.
  Domain authorization determines order does not belong to tenant-A.
  API returns 403 or 404 per privacy contract.
  No order-B details are leaked.
  No unauthorized committed mutation/outbox event exists.
  Test cleans up only data owned by this invocation.
```

## 28. Self-Assessment Questions

1. Why does a green `@WithMockUser` test not prove IdP/JWKS works?
2. When should you use `jwt()` and when must you sign a real JWT?
3. How do `iss`, `aud`, `exp`, and `nbf` guard against different risks?
4. Why must ID tokens and access tokens be kept separate?
5. Why is a valid signature alone insufficient to authorize access to a resource?
6. If a token has `orders.read`, can user A read every order?
7. Tenant permissions may change before a JWT expires; what policy should the application follow?
8. Why does 401 differ from 403, and when is 404 used for cross-tenant resources?
9. Does a `jwt().authorities(...)` test verify `JwtAuthenticationConverter`?
10. Does JWKS caching allow a test to demand a GET on every request?
11. Why does an IdP container still not replace deployment smoke against a hosted IdP?
12. How does an opaque token resource server differ from JWT regarding runtime IdP dependency?
13. How does an introspection cache affect revocation latency?
14. Which risks do OIDC `state`, `nonce`, and PKCE protect against?
15. Why does an `oauth2Login()` test with a mock principal fail to test code exchange?
16. Why must a gateway strip client-supplied custom identity headers?
17. If an API returns 403 yet the outbox still contains an unauthorized `OrderCreated`, which boundary failed?
18. Why can `@Transactional` on a JUnit test mask committed side effects?
19. How do you isolate realm/client/user fixtures when four CI workers share an IdP?
20. If the production issuer changes its hostname, which tests detect that?

## 29. Pre-CI Checklist for Security Integration Tests

- [ ] Explicitly documented whether the app is an OIDC client, JWT resource server, opaque-token introspection server, or M2M client.
- [ ] Separated AuthN, scope-based AuthZ, and resource/tenant-level AuthZ.
- [ ] Never used `@WithMockUser`/`jwt()` to claim JWT signature/JWKS was verified.
- [ ] JWT validation has negative tests for signature, algorithm, issuer, audience, expiration, and not-before.
- [ ] Checked token-purpose policy so ID tokens are not accepted as access tokens.
- [ ] Verified role/scope/claim mapping against the real IdP contract.
- [ ] Endpoints without a Bearer token return 401 per the real security configuration.
- [ ] Authenticated callers lacking permission return 403 per the API contract.
- [ ] Cross-tenant requests neither leak data nor mutate unauthorized resources.
- [ ] Object-level authorization is tested against real PostgreSQL on critical paths.
- [ ] Unverified HTTP tenant/user headers are never treated as trusted identity.
- [ ] JWKS stub serves public keys only; never exposes private keys or raw tokens in logs.
- [ ] JWT/JWKS caching, key rotation, and IdP outage behavior are tested per policy.
- [ ] Opaque introspection has active/inactive/timeout/5xx/revocation-cache tests.
- [ ] OIDC clients have `state`, `nonce`, PKCE, redirect URI, and code exchange tests when in scope.
- [ ] IdP container/sandbox issues tokens with accurate claim mappers and scope/audience/issuer.
- [ ] Gateway/backend trust boundary is tested when the application relies on gateway authentication.
- [ ] Unauthorized requests cause no committed DB mutations or unauthorized business events.
- [ ] Tests requiring committed state do not assert solely inside an uncommitted transaction.
- [ ] User/tenant/order/idempotency/event-key fixtures are independent across CI workers.
- [ ] Container/IdP/JWKS stub lifecycle is compatible with Spring TestContext caching.
- [ ] Tests use dynamic ports, readiness checks, and timeouts—never fixed sleeps waiting for services.
- [ ] No production credentials, signing private keys, or user data appear in fixtures.
- [ ] Cleanup acts only on test-owned resources, never deleting shared realms/DBs/Redis arbitrarily.
- [ ] Fast policy tests and full IdP/database/deployment tests are split by risk.
- [ ] Reports state the exact kind of evidence: mock identity, signed JWT, real IdP token, committed DB, or gateway.

## Conclusion

**Boundaries between the application and the identity provider must be drawn by responsibility, not by framework or annotation names.** The IdP authenticates users and issues tokens per protocol; the resource server verifies accepted credentials/tokens; the application enforces authorization on specific actions and resources. A properly signed JWT does not by itself prove a user may view every order, and a green `@WithMockUser` test does not prove issuer, audience, JWKS, or OIDC login flows work.

A trustworthy integration test suite combines **Spring Security Test for fast authorization logic**, **JWT/JWKS or introspection HTTP contract tests** for the authentication boundary, **an IdP container/sandbox** for provider behavior, and **JUnit, Spring TestContext, and PostgreSQL Testcontainers** to verify tenant permissions and committed side effects. When every layer makes calibrated claims, fixtures stay isolated, and CI enforces proper timeouts and cleanup, the team catches real security bugs without making every single test depend on an external IdP.
