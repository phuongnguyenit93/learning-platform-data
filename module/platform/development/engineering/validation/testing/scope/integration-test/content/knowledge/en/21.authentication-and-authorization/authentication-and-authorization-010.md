# Managing Accounts, Keys, and Secrets for Testing

## 1. Why Are Test Credentials Part of Integration Test Design?

A `POST /orders` test runs with `@WithMockUser(roles = "ADMIN")` and passes. Yet when called over a real HTTP port, the server returns `401 Unauthorized` because the request lacks a Bearer token. Another test drops a production admin account into CI environment variables "to skip setting up data," and `DELETE /accounts` accidentally deletes an out-of-scope record. Still another suite shares `integration-user` and the same Redis session key, so Test A revokes the token right when Test B needs to authenticate.

These defects are not caused by bad assertions. They happen because **accounts, signing keys, tokens, certificates, and secrets are also lifecycle-managed resources** with permissions, expiration, and the potential to leak or collide across tests.

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, we design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies—practicing **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to build stable CI suites. In the **Authentication and Authorization** chapter, this lesson focuses on **managing accounts, keys, and secrets for testing** so you test real security boundaries without bringing production privileges or secrets into test environments.

After this lesson, you can:

- Distinguish user accounts, service accounts, client IDs, client secrets, API keys, JWT signing keys, JWT access tokens, keystores/truststores, and infrastructure credentials.
- Choose between **controlled mock identities** and **real test-environment identity providers** based on what must be proved.
- Apply least privilege, create isolated identity fixtures, and verify `401`/`403`, scopes, roles, resource ownership, and tenant isolation.
- Configure Spring Security resource servers, OAuth2/OIDC, JWKS, mTLS, and Testcontainers with **test-only credentials**.
- Handle CI secret injection, rotation/revocation, expiration, log redaction, and cleanup without exposing secrets.
- Write tests over real HTTP sockets, verify real PostgreSQL/Kafka/Redis outcomes, and never confuse authentication success with authorized business outcomes.

**Principle:** A test account is not "some high-privilege user for convenience"; it is a **security fixture** with an owner, purpose, permission level, namespace, lifetime, and cleanup strategy.

## 2. Running Scenario: An Order API with Multiple Identities

Suppose the Order Service receives order-creation requests, reads PostgreSQL, calls Inventory, publishes to Kafka, and updates a Redis cache:

```mermaid
flowchart LR
    U["Test HTTP client / User principal"] --> GW["Order API + Spring Security"]
    GW --> O["OrderService"]
    O --> DB[("PostgreSQL")]
    O --> K[("Kafka")]
    O --> R[("Redis")]
    O --> INV["Inventory HTTP/gRPC"]
    IDP["Test OIDC issuer / JWKS"] --> GW
    SEC["Test secret configuration"] --> GW
    SEC --> DB
    SEC --> K
    SEC --> R
    SEC --> INV
```

The same business workflow uses **multiple distinct identities**:

| Identity / credential | Where it is used | Permissions it should hold in tests |
| --- | --- | --- |
| `customer-A` access token | HTTP requests to Order API | Only create/view orders belonging to customer-A |
| `customer-B` access token | Cross-access testing | Cannot view or edit A's orders |
| `support-agent` token | Permitted support APIs | Only required support scopes under test |
| `order-service` workload identity | Order calling Inventory | Only required `inventory.reserve` scope |
| PostgreSQL app user | Order persisting orders/outbox | Granted schema read/write only, not superuser |
| PostgreSQL migration user | Flyway/Liquibase test setup | Intentional DDL rights, separated from app user when needed |
| Kafka producer principal | Publishing events | Write to required topic only, not all topics |
| Kafka consumer principal | Reading events | Read permitted topic/group per policy |
| Redis application principal | Reading/writing cache keyspace | Only needed commands/key patterns when Redis ACLs are on |
| JWT issuer signing key | Test identity provider | Signs tokens **trusted only by test environments** |
| mTLS client certificate | Service-to-service when mTLS is active | Test-dedicated identity and trust chain |

**Never share one secret across all components.** Specifically, a customer access token is not a Spring Boot PostgreSQL credential; an OAuth2 client secret is not a JWT signing key; a TLS private key is not a Redis password.

### 2.1. Which boundary is under test?

```text
Test Alice token
    -> HTTP request (Authorization: Bearer ...)
    -> Resource server validates signature / iss / aud / exp
    -> Authentication principal
    -> Authorization scope/role + ownership
    -> OrderService / PostgreSQL committed state
```

If a test mocks `SecurityContext`, several of those steps are skipped. That can fit pure business authorization tests, yet is **insufficient** when the goal is token validation, the Spring Security filter chain, or real HTTP requests.

## 3. Classifying "Secrets" to Manage Them Properly

Not every artifact in an authentication flow is a secret, and secrets differ in how they rotate.

| Artifact | Is it a secret? | May it live in source/test fixtures? | Notes |
| --- | --- | --- | --- |
| OAuth2 `client_id` | Usually no | Yes, per context | Even when public, never implies permission |
| OAuth2 `client_secret` | **Yes** | Never put real secrets in source | Needs scoping, rotation, masking |
| API key | **Yes** | Never hardcode keys active on real systems | Can act as both identity and authenticator |
| JWT access token | **Bearer credential** | Never commit tokens valid on real environments | JWTs often carry sensitive claims |
| JWT public key/JWKS | Public material | Yes, as a test public fixture | Public keys do not replace issuer/audience checks |
| JWT private signing key | **Yes** | Test-only ephemeral or strictly isolated unused fixture | Never use production signing keys in tests |
| TLS certificate public part | Public | Yes, test certificates allowed | Carries hostname/expiry/CA trust implications |
| TLS private key / keystore password | **Yes** | Test-only, never shared with production | Never dump private key files into logs/artifacts |
| Database/Kafka/Redis passwords | **Yes** | Generated test-only per container/secret source | Least privilege, clean up |
| Tenant ID / user ID | Not inherently secret | Yes, as synthetic fixtures | Avoid real personal identifiers/PII |
| Idempotency key | Usually not an auth token | Yes, randomized per test | Can leak business IDs if logged raw |

A JWT signed with a test-only key is unlikely to work in production, yet it is **safe only if production does not trust that issuer/key**. Naming a key `test-key` does not create a security boundary; inspect the actual trust configuration.

### 3.1. Sensitivity tiers

- **Public test fixtures:** synthetic tenant IDs, public JWKS, hypothetical role/scope values.
- **Synthetic credentials valid only against test dependencies:** Testcontainers Redis passwords, tokens signed by an ephemeral test issuer.
- **Shared staging environment secrets:** still real secrets for that environment; inject from a secret manager and prevent leaks.
- **Production secrets:** **never** put into CI integration tests, and never copied from production DBs/secret stores to "save setup."

If a staging environment holds real data or bridges to production, manage it under corresponding security controls rather than treating every `staging` resource as disposable.

## 4. Test Goals Determine the Right Identity Fixture

| Test goal | Suitable identity setup | What remains unverified |
|---|---|---|
| Testing method-level `@PreAuthorize` inside a service | Spring Security Test with mocked `Authentication`/context | Whether Bearer tokens are parsed/validated over a socket |
| Testing JWT `iss`/`aud`/`exp`/signature | Real resource server + test issuer/JWKS | Whether production Identity Provider is reachable |
| Testing OIDC login/consent/token exchange | Controlled test identity provider or approved sandbox | All production browser/user journeys |
| Testing service-to-service `client_credentials` | Test token endpoint + real Inventory authorization | Production network policies |
| Testing mTLS handshakes | Real HTTPS/gRPC server with test CA/certs | Production CA rotation |
| Testing DB/Kafka/Redis ACLs | Test dependency instances with ACLs enabled | Permissions on production instances |
| Testing row-level tenant access | API + real security chain + two-tenant DB fixtures | Absence of cross-tenant bugs on untested endpoints |

**Do not boot a full identity provider for every unit test.** Yet an integration test claiming "JWT signature verification works" must genuinely sign and verify tokens against issuer/JWK trust; `@WithMockUser` is not enough.

### 4.1. What evidence layers should a test suite include?

```mermaid
flowchart TD
    UNIT["Unit: scope/role policy functions"] --> SLICE["Security slice: filter/method security"]
    SLICE --> HTTP["HTTP integration: bearer token + real filter chain"]
    HTTP --> IDP["Identity provider integration: OIDC/token lifecycle"]
    HTTP --> DATA["PostgreSQL: ownership/tenant isolation"]
    IDP --> CI["CI with isolated secrets + cleanup"]
    DATA --> CI
```

These layers **complement** one another rather than forming one linear hierarchy. A contract test on an OIDC token endpoint catches breaking responses, while a full-flow HTTP test catches wrong `aud` or permission mapping; match each test type to its failure mode.

## 5. Designing the Test Account Lifecycle

A well-managed test account follows a lifecycle:

```mermaid
flowchart LR
    A["Plan: principal + required roles"] --> B["Provision in test identity store"]
    B --> C["Issue test-only credentials"]
    C --> D["Run integration scenarios"]
    D --> E["Revoke/expire + verify state"]
    E --> F["Cleanup or delete owned account"]
    F --> G["Audit / CI report without secrets"]
```

### 5.1. Fields to define

| Property | Meaning |
|---|---|
| Principal ID | Identifier that will not collide with other tests |
| Tenant/environment | Prevents mixing tests with dev/prod or other tenants |
| Roles/scopes | Least privilege needed for the scenario |
| Owner / test run ID | Identifies who owns and cleans up the credential and state |
| Lifecycle | Lifetime, creation path, revocation/deletion method |
| Expected operations | Permitted endpoints, topics, and resources |
| Forbidden operations | Mandatory negative test scenarios |
| Audit correlation | Distinguishes test traffic from other traffic |

### 5.2. Do not use one "test admin" account for every case

If every test uses an admin, endpoints missing permission checks still return 200, hiding IDOR/BOLA or tenant-scope bugs. Create at least:

- A user with appropriate rights on **their own resource**.
- A second user with the same role who **does not own the resource**.
- A principal missing the required scope/role.
- A broader-scope principal only when genuinely testing administrative workflows.
- An **anonymous** case with zero credentials.

Rather than reusing real emails, generate unique synthetic principal identities per test run (e.g., `it-customer-a-<runId>`) in test-only environments.

### 5.3. Ephemeral accounts vs. shared accounts

| Strategy | Pros | Risks |
|---|---|---|
| Create and delete user per test | Strong isolation, clear teardown | Startup/API overhead, identity provider dependency |
| Create user per class/suite | Fast, minimal provisioning | State can bleed between tests |
| Reuse shared staging user | Simple setup | Concurrency, quotas, token revocation, hard attribution |
| Test-only in-memory issuer/users | Deterministic, safe for unit/slice | Proves nothing about external IdP behavior |

When forced to use shared accounts in a test environment, partition suites by ownership and cap parallelism; never run destructive password resets or revocations on a principal while sibling tests rely on it.

## 6. Authorization Fixtures: Not Just Roles, Also Resource Ownership

Holding role `CUSTOMER` to call `GET /orders/{id}` does not mean the customer can view **all orders**. Real authorization usually combines scopes/roles with ownership:

\[
\text{Allow} =
\text{Authenticated}
\land \text{HasRequiredPermission}
\land \text{ResourceBelongsToTenantAndPrincipal}
\]

This is an **illustrative policy model**. Real systems may add ABAC conditions such as status, region, delegation, feature flags, or relationship-based access.

### 6.1. Minimum permission matrix

| Principal | Resource | Operation | Expected |
|---|---|---|---|
| Anonymous | `POST /orders` | Create | 401 when API requires authentication |
| Customer A | A's order | GET | 200 |
| Customer B | A's order | GET | 403 or 404 per anti-enumeration policy |
| Customer A | B's order | PATCH | Forbidden (403/404) |
| Customer A missing `order:write` | `POST /orders` | Create | 403 when authenticated yet lacking permission |
| Support agent with `order:read:support` | In-scope order | GET | Permitted per tenant/region policy |
| Inventory service principal | Inventory reserve | POST | Permitted with right service scope |
| Inventory service principal | Admin user management | DELETE | Denied |

**Distinguishing 401 and 403:** in an OAuth2 Bearer resource server, missing/invalid credentials usually yield 401, while authenticated principals lacking permissions usually yield 403. Still, existence-hiding 404s, access-denied handlers, and API contracts vary; tests must follow the **exact policy**, never hardcoding 403 for every BOLA check.

### 6.2. Tests must seed data in a real database

If API authorization relies on `tenant_id` or `owner_id` columns in PostgreSQL, a mocked repository returning a canned entity proves nothing about tenant predicates in SQL. Use PostgreSQL Testcontainers to seed:

```text
tenant-A / customer-A / order-001
tenant-B / customer-B / order-002
```

Hit the **exact same `order-001` URL** with Token A and Token B, asserting both HTTP status **and** absence of unauthorized side effects. Never test only whether a token holds role `CUSTOMER`—the bug lives in the **resource constraint**.

## 7. OAuth2/OIDC: Separating Components and Trust Boundaries

In typical OAuth2/OIDC setups:

- **Authorization server / identity provider** issues tokens per the configured flow.
- **Resource server** (Order API) verifies access tokens and enforces authorization policies.
- **OAuth2 client** (Order calling Inventory) obtains tokens via `client_credentials` or another workload identity mechanism.
- **JWKS endpoint** publishes public keys so resource servers can verify JWT signatures.
- **Access tokens** go to resource servers; OIDC **ID tokens** prove user authentication to the OIDC client and must not be substituted arbitrarily for access tokens.

```mermaid
sequenceDiagram
    participant T as Test / OAuth client
    participant IDP as Test authorization server
    participant API as Order resource server
    participant INV as Inventory resource server
    T->>IDP: Token request / test auth flow
    IDP-->>T: Access token for Order audience
    T->>API: Bearer access token
    API->>IDP: Fetch/cache public JWKS when needed
    API-->>T: Authorized response or 401/403
    API->>IDP: Client credentials token request (if configured)
    IDP-->>API: Service access token for Inventory audience
    API->>INV: Bearer service token with reserve scope
```

Not every deployment uses JWTs; OAuth2 access tokens can be **opaque tokens** requiring introspection. Tests must follow the real architecture: JWT resource servers test JWKs/signatures/claims; opaque token resource servers test the introspection endpoint and introspection client authentication; mTLS-bound/DPoP tokens test additional proof-of-possession checks when used.

### 7.1. Issuer, audience, and scope are three distinct checks

| Property | Meaning | Failure example |
|---|---|---|
| `iss` | Who issued the token | Resource server accidentally trusts another environment's issuer |
| `aud` | Which resource/service the token targets | Token issued for Inventory used against Order |
| `exp`/`nbf` | Validity time window | Test clock drift; expired or not-yet-valid token |
| `sub` | Subject identity | User B impersonates User A if unverified claims are trusted |
| `scope`/`scp` | OAuth2-granted permissions | Wrong scope format/mapping → 403 or unintended access |
| `roles`/groups | Application domain authorities | Role claims not mapped into Spring authorities |
| `kid` | Key ID selecting JWK | Rotation leaves resource server unable to find public key |

**Decoding a JWT payload is not verifying a JWT.** A test whose decoder skips signatures, audiences, or issuers is not a "JWT verification integration test."

## 8. Generating Test-Only JWTs and Signing Keys

To test a Spring Security Resource Server, generate a **test-run-scoped RSA/EC key pair**, serve the **public JWKS** from an HTTP test server, and sign access tokens with the private key kept inside the test process/issuer. That tests real signatures without borrowing production signing keys.

### 8.1. Generating a key pair and preparing JWKS

```java
final class JwtTestIssuerMaterial {
    final RSAKey signingJwk;
    final JWKSet publicJwks;

    JwtTestIssuerMaterial() throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        KeyPair keyPair = generator.generateKeyPair();

        signingJwk = new RSAKey.Builder(
                (RSAPublicKey) keyPair.getPublic()
            )
            .privateKey((RSAPrivateKey) keyPair.getPrivate())
            .keyID("it-kid-" + UUID.randomUUID())
            .algorithm(JWSAlgorithm.RS256)
            .build();

        publicJwks = new JWKSet(signingJwk.toPublicJWK());
    }
}
```

Uses Nimbus JOSE + JWT (`com.nimbusds.jose.jwk.RSAKey`, `JWKSet`, `JWSAlgorithm`) and Java Security. Align cryptographic setup with your test lifecycle. `publicJwks.toString()` or `toJSONObject()` serves the JWKS on the test HTTP server—exposing **only the public key**. Never serve the private JWK from an endpoint or print it to CI logs.

**Avoid in practice:** generating a new RSA key on every request and expecting older tokens to verify, or using a test private key to sign tokens trusted by production. Test keys live solely in test environments and hold zero production access.

### 8.2. Signing an access token per contract

```java
NimbusJwtEncoder encoder = new NimbusJwtEncoder(
    new ImmutableJWKSet<>(
        new JWKSet(testKeys.signingJwk)
    )
);

Instant now = Instant.now();
JwtClaimsSet claims = JwtClaimsSet.builder()
    .issuer(testIssuerUrl)
    .subject("it-customer-a")
    .audience(List.of("order-api"))
    .issuedAt(now)
    .expiresAt(now.plus(Duration.ofMinutes(5)))
    .claim("scope", "order:read order:write")
    .claim("tenant_id", "tenant-A")
    .build();

JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
    .keyId(testKeys.signingJwk.getKeyID())
    .build();

String accessToken = encoder
    .encode(JwtEncoderParameters.from(header, claims))
    .getTokenValue();
```

`testKeys` and `testIssuerUrl` are test fixtures. Uses Spring Security OAuth2 JOSE `NimbusJwtEncoder` (adjust imports/versions to your project). **Never assert or log raw `accessToken` strings**, even for test-signed tokens, because habits that log bearer tokens leak into less safe contexts.

### 8.3. Using a JWKS HTTP stub within its proper boundary

```java
WireMockServer issuer = new WireMockServer(
    WireMockConfiguration.options().dynamicPort()
);
issuer.start();

String jwksJson = testKeys.publicJwks.toString();
issuer.stubFor(
    get(urlEqualTo("/oauth2/jwks"))
        .willReturn(aResponse()
            .withHeader("Content-Type", "application/json")
            .withBody(jwksJson))
);

String issuerUrl = issuer.baseUrl();
String jwksUrl = issuer.baseUrl() + "/oauth2/jwks";
```

**This is not a full OIDC provider**: the stub supplies only public JWKS, implementing neither discovery, token endpoints, revocation, authorization code/PKCE, user consent, nor full IdP RFC semantics. To verify a JWT resource server, configure `issuer-uri` and `jwk-set-uri` explicitly in the test app with issuer and audience validators active per contract.

When a test requires **OIDC discovery** (`/.well-known/openid-configuration`) or token issuance, run a controlled test IdP (e.g., Keycloak Testcontainers or an approved sandbox) rather than calling a bare JWKS stub "end-to-end OAuth2/OIDC."

### 8.4. Mandatory negative cases

| Token | Expected |
|---|---|
| Signed with right key, valid `iss`, `aud`, scope | Succeeds per permissions |
| Missing Bearer token | 401 |
| Tampered signature | 401 |
| Signed with another private key absent from trusted JWKS | 401 |
| `iss` from another environment | 401 |
| `aud` meant for another service | 401 when audience validator is configured |
| Past `exp` | 401, accounting for allowed clock skew |
| Future `nbf` | 401 when validator enforces `nbf` |
| Valid token missing `order:write` | 403 |
| Token has `order:write` yet Tenant B accesses A's order | Forbidden/404 per policy |

If a wrong-`aud` test still returns 200, never change the assertion to 200. Check whether an **audience validator** is configured; many resource server configs do not validate every custom claim automatically. Likewise, verify scope/role mapping explicitly: Spring Security maps scopes to `SCOPE_`-prefixed authorities, while role claims usually require a custom converter.

## 9. Spring Security Test: Where Does `@WithMockUser` Fit?

`@WithMockUser`, `SecurityMockMvcRequestPostProcessors.jwt()`, or test security context helpers build an `Authentication` **directly in the test context**, which is convenient for method security and MockMvc tests. However, they carry key limitations:

```java
@WebMvcTest(OrderController.class)
class OrderControllerSecuritySliceTest {
    @Autowired MockMvc mvc;

    @Test
    @WithMockUser(
        username = "it-customer-a",
        authorities = {"SCOPE_order:read"}
    )
    void authenticatedMockUserCanReadAllowedControllerPath()
            throws Exception {
        mvc.perform(get("/orders/it-order-1"))
            .andExpect(status().isOk());
    }
}
```

This requires mocking/wiring controller collaborators and resource ownership fixtures so `200` is meaningful. **Never conclude** this slice test verified JWT signatures, issuer/JWKS endpoints, HTTP sockets, container networking, or real credentials: `Authentication` was injected directly into the mock request.

### 9.1. When to use mocked authentication?

- Unit testing `AuthorizationManager`, policy functions, or method-level authorization.
- Controller slice tests focused on error mapping or input validation.
- Service logic tests where the authenticated principal is a controlled input.

### 9.2. When must requests traverse real HTTP?

- Verifying `Authorization: Bearer` is parsed by the Spring Security filter chain.
- Verifying JWT signature/`iss`/`aud`/`exp` validators execute.
- Verifying `SecurityContext` is populated on the **server request thread**, independent of the JUnit thread.
- Verifying 401/403 statuses, `WWW-Authenticate`, and HTTP error bodies per policy.
- Verifying gateway/header forwarding, TLS, cookies, CORS, and CSRF when part of system requirements.

Under `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the test thread and HTTP server thread do not share an `Authentication` merely because the JUnit method has `@WithMockUser`. The right way is **sending credentials on real HTTP requests**.

### 9.3. Avoid disabling security to turn integration tests green

```java
// Anti-pattern when testing authentication integration:
@Profile("integration")
@Bean
SecurityFilterChain allowEverything(HttpSecurity http) {
    // permitAll() for every endpoint.
}
```

When tests verify security, never replace the production chain with `permitAll()`. You may swap the identity provider for a **test-only issuer**, while keeping **real resource-server validation and authorization policies** active in the app. A filter-stripping test profile fits only when scope is explicitly narrowed to "application logic excluding security."

## 10. HTTP Integration: Sending Bearer Tokens Over Real Sockets

An integration test commonly boots the embedded server via `@SpringBootTest(RANDOM_PORT)` and sends real HTTP to the dynamic port with `TestRestTemplate`, `RestClient`, or `WebTestClient.bindToServer()`.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("integration")
class OrderBearerSecurityIT {

    @Autowired TestRestTemplate http;
    @LocalServerPort int port;
    @Autowired JdbcTemplate jdbc;
    @Autowired JwtTokenFixtures tokens;

    @Test
    void givenCustomerAToken_whenPosting_thenOrderBelongsToA() {
        String externalId = "it-" + UUID.randomUUID();
        String token = tokens.customerToken(
            "customer-A", "tenant-A", "order:write"
        );

        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(token);
        headers.setContentType(MediaType.APPLICATION_JSON);

        HttpEntity<CreateOrderRequest> request =
            new HttpEntity<>(
                new CreateOrderRequest(externalId, "BOOK-001", 2),
                headers
            );

        ResponseEntity<CreateOrderResponse> response =
            http.exchange(
                "/orders",
                HttpMethod.POST,
                request,
                CreateOrderResponse.class
            );

        assertThat(port).isGreaterThan(0);
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.ACCEPTED);

        UUID id = Objects.requireNonNull(response.getBody())
            .orderId();
        assertThat(readCommittedOrderTenant(id))
            .isEqualTo("tenant-A");
    }
}
```

`JwtTokenFixtures`, DTOs, and `readCommittedOrderTenant` are **illustrative test helpers/domain APIs**, not built-in Spring classes. Real tests must configure the test issuer/JWKS, PostgreSQL Testcontainers/migrations, required app dependencies, and read **committed state** from an independent transaction. If the endpoint returns `202` before async order creation finishes, use bounded polling instead of reading immediately.

**Key requirement:** the token is **attached to the HTTP header** and validated by the resource server. `@WithMockUser` on the JUnit method never replaces this.

### 10.1. Negative HTTP requests

```java
@Test
void givenNoBearer_whenPosting_thenUnauthorized() {
    ResponseEntity<String> response = http.postForEntity(
        "/orders",
        new CreateOrderRequest("it-anon", "BOOK-001", 2),
        String.class
    );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.UNAUTHORIZED);
}

@Test
void givenReadOnlyToken_whenPosting_thenForbidden() {
    String token = tokens.customerToken(
        "customer-A", "tenant-A", "order:read"
    );
    HttpHeaders headers = new HttpHeaders();
    headers.setBearerAuth(token);

    ResponseEntity<String> response = http.exchange(
        "/orders",
        HttpMethod.POST,
        new HttpEntity<>(
            new CreateOrderRequest(
                "it-no-write-" + UUID.randomUUID(),
                "BOOK-001",
                2
            ),
            headers
        ),
        String.class
    );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.FORBIDDEN);
}
```

When testing access denied, also assert **zero committed order/outbox/Inventory side effects** for that request ID. A `403` from the security filter is good news, yet if the service wrote before running policy checks, the test needs to catch that wrong side effect.

### 10.2. Session/cookies and Bearer tokens are two different models

If an app uses **session cookies**, test `Set-Cookie`, cookie flags, session fixation/expiration, logout, and CSRF per the authentication architecture. If an API uses stateless Bearer tokens, test the corresponding headers; never disable CSRF everywhere just to silence a 403 test. Distinguish **browser-cookie endpoints** needing CSRF protection from machine-to-machine Bearer APIs with their own policies.

## 11. Testing a Real Identity Provider: When to Use Keycloak or a Sandbox?

A JWKS stub suffices to test **Resource Server token verification**. However, these behaviors belong to the **Authorization Server / IdP**:

- Account creation/disabling, password lifecycles, MFA/OTP flows (if in scope).
- Token issuance for `client_credentials`, authorization code + PKCE, or device flows.
- Client permissions/role mappers, consent, refresh tokens, revocation/session logout.
- JWKS key rotation, discovery metadata, token expiry, and token exchange.

When those behaviors are the goal, use a **controlled test IdP instance** (such as Keycloak Testcontainers or a dedicated sandbox) instead of mocking `JwtDecoder`.

### 11.1. Provision realms, clients, and users strictly in tests

An IdP fixture might define:

```text
realm/environment:   integration-run-<runId>
client:              order-service-it
test customer A:     it-customer-a-<runId>
test customer B:     it-customer-b-<runId>
scopes:              order:read, order:write
service principal:   inventory-caller-it
token TTL:           bounded, realistic
cleanup:             delete test realm/resources or dispose container
```

This is an **illustrative convention**, not a provisioning script that applies directly to every IdP. Some IdPs disallow creating a realm per test; use test tenants/organizations and explicit resource ownership instead. Never use a shared staging admin token for every test unless secret/permission/teardown boundaries are strictly managed.

### 11.2. Test OIDC discovery separately from JWKS verification

A test can assert:

1. The client fetches the discovery document from the test issuer.
2. `jwks_uri`, token endpoint, and supported algorithms match contract.
3. The client obtains a token from the **real test IdP token endpoint**.
4. The Order resource server verifies signature/claims via JWKS.
5. A token from a client lacking scope receives 403.

Never equate "JWT verifier returns 200" with "authorization code + PKCE login works": those are two separate boundaries.

### 11.3. Avoid depending on hosted sandboxes unnecessarily

A hosted IdP test tenant can impose rate limits, require Internet connectivity, or suffer unexpected config changes. Deterministic CI favors local container/in-process IdP fixtures for integration suites, reserving a dedicated sandbox for a smaller compatibility/contract smoke suite with clear ownership and managed credentials.

## 12. OAuth2 `client_credentials`: Machine Accounts Are Not User Accounts

Order calling Inventory via service-to-service HTTP needs an **access token for the Order workload itself**, rather than forwarding Customer A's token unless an explicit token-exchange/on-behalf-of design is used.

```mermaid
sequenceDiagram
    participant O as Order service
    participant IDP as Test token endpoint
    participant I as Inventory
    O->>IDP: client_credentials (client auth)
    IDP-->>O: Access token aud=inventory-api, scope=inventory.reserve
    O->>I: POST /reservations + Bearer service token
    I-->>O: 201 / 401 / 403 according to policy
```

### 12.1. Testing token acquisition properly

With an HTTP stub or test IdP server, verify the outbound token request uses the expected grant type and client authentication scheme. **Supply client secrets from test fixtures/secret sources**, never hardcoding shared secrets in the repository. When the client uses `private_key_jwt` or mTLS client auth, test that exact mechanism rather than falling back to `client_secret_post` for convenience.

### 12.2. Testing that service tokens carry the right audience

- Access tokens issued by the test issuer carry `aud=inventory-api`.
- The token holds `inventory.reserve`, not `order.admin`.
- Inventory resource server verifies signature, issuer, audience, expiry, and scope.
- When Order retries HTTP 503, it preserves **operation identity** while refreshing an expired **access token**; the idempotency key must never change with the new token.

### 12.3. Never pass bearer tokens in URLs

Never send access tokens in query strings like `?access_token=...`; URLs end up in logs, browser histories, proxies, and monitoring. Use `Authorization: Bearer` headers or appropriate proof-of-possession mechanisms, and redact headers in outbound HTTP logging.

### 12.4. Watch out for token caching

OAuth2 clients commonly cache access tokens by client registration and principal. When tests share an `OAuth2AuthorizedClientManager`, a test changing scopes or expiry can be affected by another test's cached token. Separate client registrations or contexts/identities per suite, inject clocks or handle expiry cleanly, and clear token caches when applicable; never let Test A revoke a shared token and break Test B randomly.

## 13. Connecting Testcontainers with Synthetic Credentials, Never Production Secrets

Testcontainers starts PostgreSQL, Redis, Kafka, IdPs, or brokers with test-only credentials. Credentials must be **valid only inside that test's container**, never production env vars.

### 13.1. PostgreSQL Testcontainer with a test-only password

```java
@Testcontainers
@SpringBootTest
class OrdersDatabaseAuthenticationIT {
    static final String TEST_DB_PASSWORD =
        UUID.randomUUID().toString();

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("order_it_app")
            .withPassword(TEST_DB_PASSWORD);

    @DynamicPropertySource
    static void postgres(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            POSTGRES::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            POSTGRES::getUsername
        );
        registry.add(
            "spring.datasource.password",
            POSTGRES::getPassword
        );
    }
}
```

This password is a **synthetic per-test-class secret** valid nowhere else. Testcontainers `PostgreSQLContainer` may create a high-privilege user on the disposable DB for setup convenience; when **testing production-like least-privilege DB ACLs**, provision a **dedicated application role** with limited `GRANT`s separated from the migration/DDL role, and verify over-privileged operations are denied.

**Note:** `@DynamicPropertySource` passes properties to the Spring context without creating a new security boundary. Never `System.out.println(POSTGRES.getPassword())` or dump the entire Spring `Environment` into CI logs.

### 13.2. Dynamic ports and readiness

Spring Boot must take `getJdbcUrl()` and credentials from the exact same container. When the app runs on the **host JVM**, Testcontainers' mapped port is the target. When the app runs in **another container**, use the Docker network alias and internal port. A test with the right password connecting to the wrong host can fail with `authentication failed`; inspect error classes and topology before rotating passwords.

### 13.3. Integration tests should not use public/shared passwords

Example placeholders like `test` or `changeme` appear in documentation, yet must never become hardcoded shared secrets in repositories, pipelines, or production profiles. For disposable local containers, a random password per run prevents cross-run assumptions; for managed staging dependencies, fetch owned secrets from a secret manager or CI credential store.

## 14. Keep Secrets Out of Source, Logs, Reports, and Process Output

A secret's lifecycle path looks like:

```mermaid
flowchart LR
    SRC["Secret manager / CI credential store"] --> RUN["Job runtime"]
    RUN --> APP["Spring config / client auth"]
    APP --> DEP["Test dependency"]
    RUN -.->|"Risk"| LOG["Logs / reports / traces"]
    APP -.->|"Risk"| DUMP["Exception / debug dump"]
    DEP -.->|"Risk"| ART["Artifacts / snapshots"]
```

**Common leak points:** tokens in URLs, `Authorization` headers in WireMock request journals, `application.yml` dumped into test reports, exceptions printing full requests with secrets, `--password=...` build flags, `docker inspect`/container environments, shell history, `ps` output, and artifacts containing keystores.

### 14.1. Rules for protecting secrets in CI

- Use the CI platform's **credential store / secret manager** or workload identity (OIDC federation) when available; never commit secrets to Git.
- Use principals scoped strictly to the **test environment**, with zero path to production unless strictly governed.
- Never put secrets in job names, visible CLI arguments, URLs, cache keys, or test names.
- Disable or restrict HTTP wire logging for `Authorization`, `Cookie`, client assertions, and token endpoints; redact request journals before saving artifacts.
- Enable log masking, yet **never treat masking as an absolute guarantee** (secrets can be re-encoded, split, dumped in binary artifacts, or logged by subprocesses).
- Never print the full `Environment` or `System.getenv()` for debugging.
- Isolate jobs with secret access from builds running untrusted pull-request code.
- Delete or revoke credentials after the suite per policy, not merely dropping local variables at method end.

### 14.2. Secret scanning and leak response

If a test token or client secret ever enters Git history or broadly accessible CI artifacts, deleting the line is not enough. **Revoke/rotate the exposed credential**, assess usage and log retention, scrub artifacts per organizational policy, and add preventative controls.

### 14.3. Fixtures may use placeholders without pretending to be real credentials

In documentation and test source, use explicit placeholders like `<injected-test-client-secret>` or generate synthetic keys at runtime. Never embed a string resembling a production bearer token and claim it "logs in" without real test issuer/credential wiring.

## 15. CI Secret Injection and Workload Identity

A CI pipeline may need credentials to call a **staging IdP**, fetch an artifact from a secret store, or run compatibility smoke against managed dependencies. Distinguish:

1. **Local synthetic credentials** self-generated by tests for disposable Testcontainers.
2. **Environment credentials** pre-provisioned in a credential manager for shared test environments.
3. **Workload identity / federation**, allowing a CI job to exchange a short-lived identity token for service access without storing a long-lived client secret in the repository.

### 15.1. Least-privilege trust model

```mermaid
flowchart LR
    JOB["Protected CI job"] --> OIDC["CI OIDC identity token"]
    OIDC --> STS["Cloud/secret-store federation"]
    STS --> SHORT["Short-lived test environment credential"]
    SHORT --> DEP["Allowed integration dependency"]
    JOB -.->|"Untrusted PR should not receive"| SHORT
```

Providers may enforce **subject, repository/ref, audience, environment, or workflow claims** before issuing credentials. Not every CI platform or secret manager supports identical mechanisms; match your organization's capabilities.

### 15.2. Scope of CI principals

| Principal | Permitted | Forbidden |
|---|---|---|
| Pull-request validation job | Compile, unit/slice/ephemeral Testcontainers | Reading staging/prod secrets by default |
| Protected integration job | Obtaining dedicated test-tenant credentials | Modifying production users or keys |
| Test fixture provisioning job | Creating/deleting test-prefixed users/resources | Deleting other shared users or entire tenants |
| Security smoke job | Defined read-only or scoped mutations | Wildcard admin across all systems |

When write access to a staging test API is needed, use an account **with zero path to production** inside a permitted namespace/resource set. Avoid exposing secrets to untrusted PR workflows merely to boost coverage.

### 15.3. Precedence for sourcing credentials

- For **disposable Docker dependencies**: generate synthetic credentials at runtime and inject via dynamic properties.
- For managed test dependencies: pull least-privilege, expiring credentials from a secret manager / CI credential store.
- Where workload identity is supported: prefer short-lived tokens over long-lived passwords.
- For human accounts: never use a developer's or QA's personal password as a CI credential.

### 15.4. Never leak secrets passed via environment variables

Environment variables are a **runtime delivery channel**, yet can still surface in process inspection, container metadata, or debug dumps depending on environment. Bound lifetime, read access, and logging, and consider secret mounts or credential providers when supported. Never pass secrets in `gradle -Ppassword=...` or CLI flags where process listings capture arguments.

## 16. mTLS and Certificate Fixtures: Testing Real Handshakes

Some service-to-service calls use **mutual TLS** alongside or instead of OAuth2 tokens. Four components must be managed accurately:

- **Server certificate / private key:** server proves its identity; certificate SAN matches the hostname the client dials.
- **Client certificate / private key:** service client presents its cert when the server demands mutual authentication.
- **Truststore / CA:** each side trusts the exact intended CA or certificate per policy.
- **Keystore / key passwords:** secrets protecting key material files.

```mermaid
sequenceDiagram
    participant C as Order mTLS client
    participant S as Inventory mTLS server
    C->>S: TLS ClientHello
    S-->>C: Server certificate + CertificateRequest
    C->>C: Verify server trust chain + SAN
    C->>S: Client certificate + proof of key possession
    S->>S: Verify client CA/cert/policy
    S-->>C: TLS established
    C->>S: Authorized HTTPS request
```

### 16.1. Test-only CA and certificates

To test TLS genuinely, generate a **test-only CA and leaf certificates** with short suite-appropriate validity, SAN matching the exact endpoint hostname the client dials, proper Extended Key Usage for server/client auth, and private keys kept out of logs. Generate them during test bootstrap or store test-only certificates trusted strictly by **test environments**; never pull production private keys or certificates into source.

### 16.2. Negative mTLS scenarios

| Scenario | Expected |
|---|---|
| Valid client cert, trusted server CA/SAN | TLS handshake succeeds; app-level authorization proceeds |
| No client cert when server requires mTLS | Handshake/authentication fails |
| Client cert signed by untrusted CA | Rejected |
| Server cert SAN mismatches host | Client hostname verification fails |
| Expired server cert | TLS verification fails per policy |
| Valid client cert lacking scope/resource permission | TLS succeeds, **application authorization still returns 403** |
| Cert rotated to newly trusted CA | Handshake succeeds after truststore update |

Never "fix" tests with `trustAll`, `insecureSkipVerify`, or disabling hostname verification. Doing so destroys TLS boundary verification.

### 16.3. TCP/network topology impacts SANs

If the app runs on the host JVM dialing `https://localhost:<mappedPort>`, the server test cert needs SAN `localhost` or the matching DNS name. If the app runs on a Docker network calling alias `inventory-it`, the cert needs a SAN matching that alias. Switching from hostname to IP without updating SAN causes a **legitimate TLS failure**, not a CI quirk to ignore.

### 16.4. Certificates and JWTs are independent permissions

A server can require both mTLS client identity **and** an OAuth2 scope. Tests should separate:

- Valid TLS handshake lacking scope → application returns 403.
- Valid token with untrusted client cert → handshake fails before any HTTP response.
- Both valid yet user/tenant lacks resource rights → forbidden per domain policy.

## 17. Kafka SASL/ACL: Producers and Consumers Need Separate Permission Sets

Kafka Testcontainers may start **without authentication or authorization** by default for quick serialization/delivery checks. When testing ACLs and service principals, start a **security-configured test broker** (e.g., SASL/SCRAM or mTLS/ACL matching real policy).

### 17.1. Separate principals by operation

| Principal | Resource | Minimum permission |
|---|---|---|
| Order publisher | Topic `order.created.it` | Produce/write (+ metadata/idempotent permissions as modeled) |
| Reservation consumer | Topic `order.created.it` | Read |
| Reservation consumer | Group `reservation-it-<runId>` | Consumer group read/describe per broker ACL model |
| Test provisioner | Test topics/groups only | Intentional create/delete, no wildcard admin |
| Unauthorized service | Test topic | Denied |

Exact Kafka ACL permissions depend on broker version, security mode, client features (transactional ID, idempotent producer, admin API), and configuration. Never write a generic `READ/WRITE` table and assume permissions are right; run positive and negative tests with **real principals** and assert exact error types.

### 17.2. Testing SASL over Testcontainers

An integration test can:

1. Provision a test broker with real SASL/ACLs and suite-isolated topics.
2. Create a producer principal permitted to publish only to its topic.
3. Produce an event and await broker acknowledgement.
4. Create a consumer principal permitted to read the topic + group, await assignment, and consume the event.
5. Use an under-privileged principal and assert `TopicAuthorizationException`, `GroupAuthorizationException`, or the version-appropriate error.
6. Afterward, revoke test credentials / delete topics if the environment is disposable and won't affect sibling suites.

Never "fix" tests by switching `security.protocol` to `PLAINTEXT` when testing SASL/TLS. If testing Kafka business flows outside security scope, an insecure disposable broker is fine **provided you document that evidence boundary**.

### 17.3. Auth failures differ from an unavailable broker

- Wrong SASL credentials → authentication failure.
- Missing topic/group ACL → authorization failure.
- Wrong advertised listener/DNS/TLS → connection/handshake/transport failure.
- Broker outage → availability/timeout.

Never lump everything into "Kafka timeout"; tests must distinguish whether operators need to rotate credentials, fix ACLs, or fix networking.

## 18. Redis ACLs: Real Key Patterns and Command Permissions

Redis supports ACLs with users, command categories, and key patterns. If a system relies on Redis ACLs to isolate services, test against an ACL-enabled Redis instance rather than trusting key prefixes alone:

```text
order-service:
  may read/write keys matching "it:<runId>:order:*"
  may invoke allowlisted commands only

reporting-service:
  may read only keys matching "it:<runId>:reporting:*"

other-service:
  must not access order-service's namespace
```

This is an **illustrative policy**, not a complete Redis `ACL SETUSER` command. Redis ACL syntax and category/pattern rules vary by version; provision accurately in the test container.

### 18.1. Test both positive and negative cases

- App Redis client with right username/password succeeds on `GET`/`SET` inside its namespace.
- Same user attempting `DEL` outside its prefix or a disallowed command → `NOPERM` / mapped exception.
- Wrong password or disabled user → authentication fails.
- Read-only user cannot write.
- If `RedisCacheManager` uses `SCAN`, `EVAL`, or batch deletes, ACL tests must cover the exact commands the cache manager actually issues.

### 18.2. Prefixes are not firewalls

Prefix `integration:tenant-A` only prevents logical naming collisions; if the Redis credential has `allkeys`, buggy code can still read Tenant B. Design proper **ACLs, instances, and namespaces** alongside endpoint authorization. An API unauthorized for Tenant B must never expose B's data just because it knows a Redis key.

### 18.3. Never run `FLUSHDB`/`FLUSHALL` in shared Redis suites

Even if a test user holds `FLUSHDB` rights, running it wipes the logical DB and breaks concurrent tests. Use disposable containers, per-run namespaces, or exact-key cleanup; standard app accounts should not hold destructive admin commands unnecessarily.

## 19. Database Users and Migration Users: Separate Real Privileges to Catch Bugs

Many suites share a PostgreSQL superuser for both Flyway migrations and business queries. That is convenient, yet hides cases where the application accidentally holds `DROP TABLE` or cross-schema rights.

### 19.1. Two-principal principle

```text
Migration identity:
  creates/alters schema during migration, restricted to test DB/schema.

Application identity:
  SELECT/INSERT/UPDATE/DELETE on required tables;
  sequence/function rights if ORM requires them;
  no out-of-scope DDL or admin rights.
```

In PostgreSQL, table privileges, sequence privileges, schema `USAGE`, and default privileges often need explicit grants. If a test fails with `permission denied for sequence`, never blindly grant superuser—grant the **exact privileges** the application genuinely requires.

### 19.2. High-value negative tests

| Operation | Principal | Expected |
|---|---|---|
| Insert order | App identity | PASS |
| Select own order per domain query | App identity | PASS |
| Access out-of-scope private schema | App identity | Permission denied |
| Drop business table | App identity | Permission denied |
| Apply DDL migration | Migration identity | PASS |
| Read out-of-scope test secrets table | App identity | Permission denied |

If production separates schemas/roles while tests use one superuser datasource, integration tests provide zero least-privilege proof. Apps with multiple transaction managers or schemas should grant rights matching the actual design rather than copying this table verbatim.

### 19.3. Never leak passwords in connection diagnostics

When debugging `FATAL: password authentication failed`, log only sanitized usernames, DB aliases/hosts, and error categories. Never log JDBC URLs with embedded passwords, unvetted `DataSourceProperties.toString()`, or `.pgpass` secret contents.

## 20. Token Expiry, Refresh, Revocation, and Session Invalidation

An access token valid during initial authentication can become invalid after subsequent time or events. Different mechanisms behave differently:

| Event | Self-contained JWT | Opaque token / introspection | Session cookie |
|---|---|---|---|
| Token hits `exp` | Verifier rejects past clock skew | Introspection reports inactive | Cookie/session expiry policy |
| User disabled | Issued JWT **may stay valid** until `exp` without extra revocation checks | IdP can report inactive | Session can be invalidated |
| Refresh token revoked | Does not automatically invalidate issued access JWTs | Depends on IdP policy | Depends on session architecture |
| Signing key rotated | JWT verifier needs new/old JWKS during overlap | Not always relevant | Not always relevant |
| Logout | Does not immediately invalidate all Bearer JWTs | May revoke server-side token/session | Server session can be deleted |

**Never promise "logout revokes every JWT immediately"** if the system validates only `exp` and signatures offline. When immediate revocation is required, build a denylist, introspection, or session lookup, and test across that exact boundary.

### 20.1. Testing expiration without long sleeps

In JWT validation unit logic, inject a `Clock` into issuer/validator where supported to build expired or not-yet-valid tokens. In HTTP integration tests, sign a token with `exp` clearly in the past and send it through the real Resource Server. Avoid `Thread.sleep(60_000)` waiting for expiration in CI.

### 20.2. Clock skew requires clear assertions

JWT validators often allow a small clock skew window. A token expired milliseconds ago may still pass under skew policy. To test rejection, set `exp` well before `now - skew`; to test exact boundaries, inject a clock and configure skew explicitly.

### 20.3. Refresh tokens are longer-lived secrets than access tokens

Refresh tokens can mint fresh access tokens; never commit them to source/logs or share them across unisolated tests. Test rotation and reuse detection with per-account/per-run token chains—never reuse the same refresh token in parallel tests unless explicitly testing concurrent refresh behavior.

### 20.4. Session and cache cleanup

If the application stores sessions, revocation lists, or token introspection caches in Redis, revocation/logout tests must observe **real cache-key and session state**. A 200 logout response does not prove subsequent requests are rejected—especially when resource servers cache validation results or gateways cache sessions. Tests must:

1. Log in / acquire a token and successfully call an endpoint.
2. Revoke/log out per contract.
3. Resend **that exact credential** over HTTP.
4. Assert rejection after the permitted consistency window.
5. Clean up Redis keys and account fixtures by owner.

## 21. Signing Key Rotation and JWKS Caching in Spring Security

When an IdP rotates signing keys from `kid=K1` to `kid=K2`, Resource Servers commonly cache JWKS for a period. A new token can fail temporarily if the verifier has not fetched the new key, or an old token can stay valid while the old key remains published and the token is unexpired.

### 21.1. Safe rotation model

```mermaid
sequenceDiagram
    participant IDP as Test issuer
    participant API as Order Resource Server
    IDP->>IDP: Public JWKS initially contains K1
    API->>IDP: Fetch JWKS K1
    IDP->>IDP: Add K2 while retaining K1
    IDP->>IDP: Start signing new tokens with K2
    API->>IDP: Refresh JWKS when needed per cache policy
    API-->>API: Verify K1 and K2 during overlap
    IDP->>IDP: Retire K1 after token TTL/overlap policy
```

### 21.2. Milestones to test

- Token K1 validates before rotation.
- JWKS serves K1+K2; token K2 verifies after cache refresh per policy.
- Token K1 remains valid during the overlap window while unexpired.
- Once K1 is retired and the verifier cache updates, K1 tokens are rejected per security policy.
- Tokens signed with keys never trusted in JWKS are always rejected.

Never rely on a fixed `Thread.sleep` assuming the cache refreshed; use explicitly configured test caches/decoders, trigger refreshes through valid APIs, or await conditions with bounded deadlines. To test a real IdP's end-to-end rotation, use a sandbox/container IdP rather than merely swapping WireMock JSON when the decoder cache does not refresh as assumed.

### 21.3. Avoid abruptly dropping the old key

If an IdP removes public key K1 the instant it starts signing with K2, still-valid K1 JWTs suddenly fail with 401. That can be a valid emergency response to key compromise, whereas planned rotations require a designed overlap/TTL. Tests should distinguish **planned rotation** from **emergency key revocation**.

## 22. Account Lockout, Rate Limits, and Concurrent Sessions

Tests repeatedly attempting bad passwords can trigger **account lockout** or IP/client rate limits, breaking unrelated tests even when a shared account uses "the right password." That is why you must never reuse one shared user across negative login tests.

### 22.1. Separate fixtures per scenario

- `login-success-user`: reserved for happy paths; never subject to brute-force negatives.
- `invalid-password-user`: tests bad-password limits, with cleanup/unlock.
- `locked-user`: provisioned directly in locked state to test 423/401/403 per contract.
- `revoked-user`: dedicated to lifecycle/revocation tests.
- `multi-session-user`: dedicated to concurrent refresh/logout tests.

Exact HTTP statuses and attempt thresholds belong to IdP/app policy; never assume every system uses `423 Locked`. Never hit a production IdP to probe login limits and lock real accounts.

### 22.2. Concurrency tests must not share mutable usernames

Two JUnit tests might reset passwords or MFA on the same test account simultaneously, causing one test's token to fail mid-run. Isolate principals per test/suite, or serialize destructive tests behind locks. When provisioning is eventually consistent, poll IdP readiness APIs with the test principal ID rather than fixed sleeps.

### 22.3. Account deletion does not erase all traces

Deleting an IdP user can leave audit events, Redis sessions, PostgreSQL business rows, Kafka events, or unexpired JWTs behind. Clean up per policy without wiping required audit trails in shared environments. In disposable Testcontainers, tearing down the whole environment post-suite is simpler than deleting individual accounts—just ensure no secret-bearing artifacts remain.

## 23. Verifying Side Effects When Authorization Fails

A security integration test must not stop at `status=403` when controllers/services risk creating side effects **before** authorization checks run. In the Order workflow, unauthorized requests must create zero:

- New order rows in PostgreSQL.
- Outbox events or Kafka messages for unauthorized orders.
- Inventory reservations.
- Redis cache entries exposing another tenant's data.
- Audit records falsely logging a succeeded action.

### 23.1. Checking negative paths over HTTP and committed readers

```java
@Test
void givenCustomerB_whenPostingForTenantA_thenNoOrderIsCreated() {
    String externalId = "it-denied-" + UUID.randomUUID();
    String tokenB = tokens.customerToken(
        "customer-B", "tenant-B", "order:write"
    );

    HttpHeaders headers = new HttpHeaders();
    headers.setBearerAuth(tokenB);
    headers.setContentType(MediaType.APPLICATION_JSON);

    ResponseEntity<String> result = http.exchange(
        "/tenants/tenant-A/orders",
        HttpMethod.POST,
        new HttpEntity<>(
            new CreateOrderRequest(
                externalId, "BOOK-001", 2
            ),
            headers
        ),
        String.class
    );

    assertThat(result.getStatusCode())
        .isIn(
            HttpStatus.FORBIDDEN,
            HttpStatus.NOT_FOUND
        );

    assertThat(countCommittedOrders(externalId)).isZero();
    assertThat(countCommittedOutbox(externalId)).isZero();
}
```

`/tenants/{tenantId}/orders`, DTOs, `tokens`, and count helpers are **illustrative domain/test APIs**. When your contract distinguishes `403` and `404` strictly, avoid `isIn` and assert the **exact contracted status**. DB readers must execute in an independent transaction after the request finishes rather than inside an uncommitted test-managed transaction.

### 23.2. Do not verify "no event" with a single immediate poll

When outbox publishers or Kafka consumers run asynchronously, polling once right after `403` does not prove an event won't appear later. Stop the workflow before the outbox write at the authorization boundary, or check the durable invariant: zero committed order/outbox rows for that external ID so the publisher has nothing to emit. When probing async workers, wait for a terminal/quiescent checkpoint and check logs/journals by correlation ID.

### 23.3. Denial audits differ from success audits

Security systems may intentionally write an `ACCESS_DENIED` audit event whenever a request is rejected. Thus claiming "zero side effects of **any** kind" is inaccurate; distinguish **forbidden business side effects** from **required security audit side effects**. Assert accurate audit event type, actor, resource, sanitized reason code, and zero leaked tokens.

## 24. Test Accounts and Credentials Under Parallel Execution

With parallel JUnit execution, multiple classes can hit shared resources concurrently:

| Shared state | Symptom | Mitigation |
|---|---|---|
| IdP user `test-customer` | Test A changes password, B fails login | User per class/test, or serialize destructive cases |
| OAuth client registration / token cache | Stale scope/token from prior case reused | Dedicated client identity / cache scope |
| JWKS test server | Key rotation in Test A breaks Test B's token | Per-class issuer or suite-stable keys |
| Rate-limit / lockout bucket | Negative login tests block happy paths | Isolated principal/IP buckets or test tenants |
| PostgreSQL data | Owner/tenant FK collisions, mutual cleanup | UUID keys and owner-scoped cleanup |
| Redis session / revocation cache | Logout A invalidates session B | Unique session/token keys and Redis namespaces |
| Kafka topic/group | Tenant A event read by consumer B | Scoped test topics/groups and event IDs |
| WireMock request journal | Token headers from A affect B's assertions | Per-test stubs or controlled resets |
| Cached Spring context | Decoder/JWKS URL points to stopped container | Align container lifetime with context cache |

### 24.1. Separating principal IDs and business owner IDs

```java
record IdentityFixture(
    String runId,
    String tenantId,
    String principalId,
    String operationId
) {
    static IdentityFixture customer(String tenant) {
        String runId = UUID.randomUUID().toString();
        return new IdentityFixture(
            runId,
            tenant,
            "it-customer-" + runId,
            "it-operation-" + runId
        );
    }
}
```

This fixture creates isolated IDs, yet **does not automatically provision IdP accounts** or grant permissions. Test setup must provision accounts/tokens and resources per contract; with simulated test JWT issuers, principals may exist solely in token claims if the app requires no user row in the DB.

### 24.2. Provisioning may be eventually consistent

A hosted test IdP may return success on `create-user` before login or role mappings propagate. Use bounded polling against IdP readiness APIs with the test principal ID—never fixed `Thread.sleep(3000)`. If provisioning misses the deadline, fail with a provisioning error rather than **disabling authorization** to "reduce flakiness."

### 24.3. Scope token revocation properly

Never run a test job that revokes all tokens for an OAuth client registration shared with sibling jobs. Revocation tests need dedicated clients, accounts, or refresh tokens, or sequential execution over owned test tenants/IdP resources.

### 24.4. Teardown order

```text
1. Stop generating new requests/events for test operations.
2. Wait for workflows, HTTP retries, and consumer jobs to go quiescent within a deadline.
3. Revoke test tokens / close sessions when required by policy.
4. Clean up owned business fixtures, cache/session keys, and outbox/inbox rows.
5. Delete test accounts/clients in the IdP or dispose containers.
6. Stop JWKS stubs, brokers, databases, and fault proxies per lifecycle.
```

Exact ordering depends on dependency contracts, yet never delete an IdP account while a background worker still needs that credential and leaks errors into other tests. With disposable per-test containers, clean shutdown and removing secret-bearing volumes/artifacts matter more than manual row deletes.

## 25. Proving CI Never Accidentally Targets Production or Out-of-Scope Environments

An integration test with valid credentials yet the **wrong base URL** can still impact unintended systems. Guardrails must fire **before the first request**:

- Allowlist only approved test IdP, database, broker, and Redis endpoints.
- For destructive tests, require `it-<runId>` resource namespaces and test-only service principals.
- Forbid production issuer URLs or production database hosts in unauthorized integration jobs.
- Never include bypass flags like `security.enabled=false` or `allow-all=true` in security-test profiles.
- Test container credentials must never enter production truststores or production service accounts.
- Protect branches and environments for jobs permitted to read shared staging secrets.

### 25.1. Pre-startup guardrails

```java
@BeforeAll
static void preventUnexpectedExternalTargets() {
    String target = System.getenv("IT_TARGET_ENV");

    if (!"isolated".equals(target)
            && !"approved-staging".equals(target)) {
        throw new IllegalStateException(
            "Integration target environment is not approved"
        );
    }
}
```

This is an **illustrative guardrail**, not sufficient security on its own. An environment variable can be mis-set, and connections can open **when the Spring context initializes before `@BeforeAll`**. Block earlier by validating effective properties/endpoint allowlists **during application test bootstrap**, enforcing CI network policies/credentials, and defaulting to disposable resources. Never validate just an environment name and then permit any URL.

### 25.2. Inspect effective configuration, not just YAML

Spring Boot merges many property sources: env vars, CLI flags, profiles, dynamic registration, config imports, and custom beans. Seeing a value in `application-integration.yml` does not guarantee the HTTP client bean uses it if overridden. At startup, log **sanitized service aliases and hosts** (never secrets, tokens, or password-bearing JDBC URLs) and assert effective targets belong to the allowlist.

### 25.3. Shared staging is real data to colleagues

A staging user used by QA or manual testers is not a disposable synthetic fixture. If a suite resets its password, revokes its client secret, or deletes the tenant, it disrupts others' work. Prefer dedicated test tenants and resource IDs, running destructive flows in isolated IdPs/containers or coordinated by ownership.

## 26. Tracing Credential Failures Without Leaking Information

| Symptom | Possible causes | Safe check |
|---|---|---|
| HTTP 401 missing header | Bearer token not sent | Verify header presence without printing value |
| HTTP 401 JWT signature | Wrong JWKS `kid`/key, altered token | Check `kid`, issuer alias, JWKS refresh; never log private key |
| HTTP 401 issuer | `iss` mismatches trusted issuer | Check issuer config and redacted token claims |
| HTTP 401 token expiry | `exp`/clock skew | Check test clock and remaining lifetime |
| HTTP 403 missing scope | Wrong authority mapping or ungranted scope | Inspect scope names and route policy |
| HTTP 403/404 cross-tenant | Ownership/tenant check blocking properly | Query resource owner and verified tenant claims |
| OAuth token endpoint `invalid_client` | Mismatched secret/cert, wrong registration | Client ID alias, auth method, rotation state |
| TLS handshake fails | Wrong truststore/CA/SAN/EKU/expiry | Inspect public cert subject/SAN/fingerprint; never dump private key |
| PostgreSQL auth fails | Wrong user/password/host/schema/`pg_hba` | App DB role, sanitized host, credential source |
| Kafka SASL auth fails | Wrong username/secret/mechanism | Security protocol, mechanism, principal alias |
| Kafka ACL denied | Topic/group/transactional ID not granted | Exact resource and operation; never open broker wildcards |
| Redis `WRONGPASS`/`NOAUTH` | Wrong ACL user/password | Principal + secret source; never log password |
| Redis `NOPERM` | Missing ACL command/key pattern | Exact namespace + command category |
| Other test fails login randomly | Shared account locked/revoked | Test run ID, auth audit, account lifecycle |
| Disabled user's JWT still works | Offline JWT unexpired, missing revocation policy | Check contract; never assume disable = instant revoke |

### 26.1. Layered triage

```mermaid
flowchart TD
    A["Security integration test FAILS"] --> B{"Connected to right test endpoint?"}
    B -->|No| NET["Host/port, Docker alias, DNS, TLS, network policy"]
    B -->|Yes| C{"Credential transmitted via right method?"}
    C -->|No| AUTH["Bearer header, mTLS client cert, SASL/DB credential source"]
    C -->|Yes| D{"Token/identity verified?"}
    D -->|No| ISS["Signature, issuer, audience, expiry, JWKS, client secret"]
    D -->|Yes| E{"Permitted on resource?"}
    E -->|No| RBAC["Scope/role, tenant ownership, ACL, resource policy"]
    E -->|Yes| F{"Business state / side effects right?"}
    F -->|No| DATA["PostgreSQL commit, outbox, Kafka/Redis/Inventory"]
    F -->|Yes| PASS["PASS at verified boundary"]
```

### 26.2. Distinguish topology bugs from security policy failures

If a JWKS URL points to the wrong port so the decoder cannot fetch keys, that is a **test topology** bug, not a bad-signature token. If Redis ACL rejects `SCAN` while `GET` works, cache-manager cleanup may require a missing command rather than the app failing to read cache. If PostgreSQL migrations run as the app user and hit permission denied, least-privilege design is working properly by blocking DDL.

### 26.3. Never "solve" errors by opening all permissions

Shortcuts that turn tests green while erasing proof:

- Switching `SecurityFilterChain` to `permitAll`.
- Disabling JWT issuer/audience/signature validation.
- Enabling TLS `trustAll` or disabling hostname verification.
- Granting PostgreSQL superuser or Kafka wildcard ACLs to the app test user.
- Setting all Redis users to `allkeys allcommands`.
- Turning off rate limits or account lockouts in tests meant to verify them.

If a test is genuinely out of security scope and mocks a dependency, label it a slice/contract test with a fake security boundary—never claim production-like authentication proof.

## 27. API Keys, HMAC Webhooks, and Non-JWT Secrets

Not all service authentication uses OAuth2. External dependencies may require API keys, webhooks may attach HMAC signatures, or internal APIs may require mTLS. Each credential class has its own lifecycle and verification rules.

### 27.1. API keys: verifying the identifier and attached permissions

API keys may travel in `X-API-Key`, custom `Authorization` schemes, or signature-based schemes. Tests must follow the service contract and:

- Generate keys **valid only on the test provider** with least privilege.
- Send via the contracted header—never in URLs when avoidable.
- Test valid keys, wrong keys, revoked keys, under-scoped keys, and keys from other tenants.
- Never assume an authenticated API key grants access to every resource.
- When providers rate-limit per key, use isolated keys/quotas or serialize destructive tests.

A WireMock matcher like:

```java
inventory.stubFor(
    post(urlEqualTo("/reservations"))
        .withHeader("X-API-Key", equalTo(testApiKey))
        .willReturn(aResponse().withStatus(201))
);
```

proves only that the client **sent the right header to the stub**, not that the real provider validates keys and scopes. Generate/provision `testApiKey` during test setup rather than hardcoding an external key.

### 27.2. HMAC webhook signatures

A webhook provider may sign request payloads via HMAC:

\[
\text{signature} = \operatorname{HMAC}_{K}(\text{timestamp} \,\Vert\, \text{rawBody})
\]

This is a **conceptual formula**, not a universal standard. Exact concatenation, encoding, hash algorithm, header names, and replay windows follow each provider's contract. Tests should use a **synthetic secret** and verify:

1. Valid signature with fresh timestamp → accepted.
2. Changing **one byte of the raw body** post-signing → rejected.
3. Wrong signature or missing header → rejected.
4. Stale timestamp → rejected when replay protection is designed.
5. Same event ID replayed within the window → zero duplicate business effects.
6. Secret rotation supports overlap per policy without accidentally trusting production secrets.

Never re-serialize JSON in a different format before signing in tests if production hashes **raw request body bytes**. Whitespace or key ordering changes break signatures even for semantically identical JSON. Treat raw webhook bytes as untrusted input until signatures and constraints pass.

### 27.3. Secret lifecycle inside provider mocks

WireMock matchers and request journals requiring an API key store the literal key in memory; dumping mappings or publishing test artifacts can leak it. With test-only synthetic keys risk is lower, yet redacting builds good hygiene. For hosted staging secrets, never dump unredacted WireMock mappings or journals.

### 27.4. Secret rotation tests must cover both old and new clients

When a provider rotates API keys:

- The new key is provisioned and distributed before the old key is revoked when overlap is contracted.
- New clients send the new key and succeed.
- Old clients send the old key during overlap per policy.
- Post-cutover, the old key is rejected.
- Audit records never log the raw key.

Never revoke a shared integration key across parallel CI jobs; use a **dedicated client/key** or disposable environment for rotation tests.

## 28. Responsible Security Observability and Logging

Security integration tests need diagnostic details without leaking credentials during debugging. A **diagnostic record** should stick to non-secret properties:

```text
testRunId           = it-2026-001
identityAlias       = customer-A
tenantAlias         = tenant-A
credentialKind      = jwt
issuerAlias         = test-issuer
tokenKid            = it-key-2
tokenExpired        = false
requiredPermission  = order:write
httpOutcome         = 403
policyDecision      = cross_tenant_resource_denied
externalId          = it-order-42
businessRowsCreated = 0
```

This is an illustrative log; never log access tokens, client secrets, private keys, unredacted HMAC webhook secrets, Redis passwords, or `Authorization` headers. `kid` is typically public JWT header metadata, though still follow organizational rules if certain identifiers must be omitted.

### 28.1. Traces and HTTP request journals

While OpenTelemetry tracing and WireMock request journals aid troubleshooting, they can capture `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, webhook signature headers, or `client_secret` in form bodies. Allowlist captured fields, redact/mask at instrumentation, audit failure reports, and enforce retention/access policies.

### 28.2. Security decision audits differ from business outcomes

A 403 request may persist an `ACCESS_DENIED` audit event with actor/resource/reason while creating zero orders. A 201 request may log `ACCESS_GRANTED` right before a business transaction fails. When testing audit fidelity, compare:

| Trace | What it proves |
|---|---|
| Authentication succeeded | Token/credential passed active verification rules |
| Authorization denied | Policy rejected the operation |
| Business database committed | State persisted within the transaction |
| Audit event persisted | Security/business audit trail recorded |
| HTTP response returned | Caller saw status/body, not always durable state |

Never take "an audit event exists" as proof an order succeeded; likewise, never wipe mandatory security audits during suite cleanup in shared environments.

### 28.3. Test redaction instead of trusting guidelines alone

Attach a scoped test appender/log capture, inject a **synthetic test-only sentinel secret**, and assert logs and reports never contain it. Use strictly test-only sentinels and never print them in failure messages. For systems with HTTP wire logging, test that logger/proxy layer directly—not just the application Logback pattern.

**Limit:** not finding a sentinel in one log sample does not prove all future logs are safe; pair with secret scanning, code reviews, and instrumentation allowlists.

## 29. Test Scenario Matrix for Accounts, Keys, and Secrets

A suite can organize scenarios across **identity setup, authentication, authorization, credential lifecycle, and dependency ACLs**:

| Code | Given | When | Then / evidence |
|---|---|---|---|
| `AUTH01` | No credentials | GET/POST protected endpoint | 401; zero business writes |
| `AUTH02` | JWT signed by trusted test issuer | Call endpoint with right audience | AuthN passes; AuthZ runs next |
| `AUTH03` | JWT with tampered signature | Call HTTP endpoint | 401; zero effects |
| `AUTH04` | JWT signed by untrusted key | Call HTTP endpoint | 401 |
| `AUTH05` | JWT with wrong issuer | Call HTTP endpoint | 401 |
| `AUTH06` | JWT with wrong audience | Call HTTP endpoint | 401 when audience validation is required |
| `AUTH07` | Expired JWT | Call HTTP endpoint | 401 per configured clock skew |
| `AUTH08` | Future `nbf` JWT | Call HTTP endpoint | Rejected when validator enforces `nbf` |
| `AUTH09` | Token with `order:read` | `POST /orders` | 403, zero orders/outbox |
| `AUTH10` | Customer A token | GET A's order | 200, matching tenant/owner |
| `AUTH11` | Customer B with same role | GET A's order | 403/404 per resource policy |
| `AUTH12` | Customer B with `order:write` | POST to Tenant A | Forbidden, zero side effects |
| `AUTH13` | Support agent with limited scope | Call admin endpoint | Denied |
| `AUTH14` | Real test IdP | Fetch `client_credentials` token | Token carries right audience/scope |
| `AUTH15` | Service token for Inventory | Call Order API | Wrong audience rejected |
| `AUTH16` | Wrong client secret | Call token endpoint | `invalid_client` or contracted error |
| `AUTH17` | Inactive opaque token | Resource Server introspection | Request rejected |
| `KEY01` | Valid JWKS K1 | Verify K1 JWT | Succeeds |
| `KEY02` | JWKS K1+K2 | Verify K2 JWT post-refresh | Succeeds per cache policy |
| `KEY03` | K1 retired | Verify old token per retirement policy | Matches TTL/cache/revocation rules |
| `KEY04` | Valid test mTLS CA/certs | HTTP/gRPC handshake | Succeeds |
| `KEY05` | Client cert with wrong CA | mTLS handshake | Rejected |
| `KEY06` | Server SAN mismatches hostname | Client HTTPS call | Rejected without disabling verification |
| `KEY07` | Valid cert yet missing scope | HTTP request | 403 at application layer |
| `ACC01` | Ephemeral user | Create, use, revoke/delete | Lifecycle completes; sibling users unaffected |
| `ACC02` | Disabled user | Reuse credential | Matches JWT/introspection/session revocation contract |
| `ACC03` | Shared lockout bucket | Multiple invalid attempts | Locks properly; other tests unaffected |
| `ACC04` | Dedicated refresh token chain | Rotate/revoke refresh token | Reuse detection/expiry per policy |
| `DATA01` | PostgreSQL app principal | Business `INSERT`/`SELECT` | Allowed |
| `DATA02` | PostgreSQL app principal | DDL / unauthorized schema | Permission denied |
| `DATA03` | Migration principal | Apply schema migration | Allowed in test DB |
| `MSG01` | Scoped Kafka producer | Publish to test topic | Ack succeeds |
| `MSG02` | Kafka principal missing ACL | Publish/read wrong topic/group | Authorization failure |
| `MSG03` | Wrong Kafka SASL password | Connect to broker | Authentication failure |
| `CACHE01` | Valid Redis ACL user | `GET`/`SET` own namespace | Allowed |
| `CACHE02` | Restricted Redis ACL user | `DEL`/`SCAN` out of scope | `NOPERM` per config |
| `CACHE03` | Wrong Redis credentials | Connect/command | Auth failure |
| `EXT01` | Valid test API key | Call provider stub/impl | Accepted per scope |
| `EXT02` | Revoked API key | Call provider | Rejected |
| `EXT03` | Valid HMAC webhook | Verify signature/raw body | Accepted |
| `EXT04` | Altered HMAC body | Verify signature | Rejected, zero business writes |
| `CI01` | Parallel test principals | Rotate/revoke one user | Does not break sibling users |
| `CI02` | Test issuer + Redis + PostgreSQL | Logout/revoke and retry | State consistent per policy |
| `CI03` | Untrusted CI job | Attempt reading protected secret | Access denied |
| `CI04` | Container restart / context reuse | Security client re-init | Never points to stopped issuer/container |
| `CI05` | Synthetic sentinel credential | Run tests + collect logs | Zero secrets leaked in inspected artifacts |

### 29.1. Do not force every row into a full-stack test

Some scenarios are **unit/security policy tests** (scope mapping, expiry logic); some need **real HTTP sockets** (Bearer headers/JWKS validation); some need a **real test IdP** (`client_credentials`/revocation); some need **PostgreSQL/Kafka/Redis Testcontainers** (ACLs/committed state). Choose infrastructure **sufficient to prove** the target, without booting the entire stack for every case.

### 29.2. CI focus belongs on negative proof

Positive cases verify credentials are wired right. Negative cases prove boundaries block improper access: bad signatures, wrong audiences, missing scopes, cross-tenant attempts, denied ACLs, untrusted certs, and revoked keys. A suite where "the admin token gets 200 everywhere" lacks authorization proof.

## 30. Practice Exercises: Building Safe Credential Test Suites from Scratch

### Exercise A — JWT Resource Server with test-only keys

**Goal:** Prove Spring Security genuinely checks tokens over HTTP, not only mocked principals.

1. Start a test issuer/JWKS server on a dynamic port. Generate a suite-only RSA key pair publishing only the public JWK.
2. Point the resource server to that test issuer and JWKS endpoint in the test context, **keeping the real `SecurityFilterChain`**.
3. Issue Token A with `iss`, `aud=order-api`, `exp`, `sub=customer-A`, scope `order:write`, and `tenant_id=tenant-A`.
4. Send real HTTP via `TestRestTemplate` or `WebTestClient.bindToServer()`; assert status and `tenant-A` in the committed PostgreSQL row.
5. Send tokens signed with another key, wrong issuer, wrong audience, expired, and lacking scope; assert `401`/`403` accordingly.
6. Verify zero order/outbox business writes for rejected requests.

**Expected evidence:** real filter chain, JWT signature/claim validators, and authorization policy executed over sockets; does not prove hosted production IdP issuance.

### Exercise B — Two tenants, same role, different ownership

**Goal:** Catch BOLA/IDOR bugs bypassing simple role checks.

- Seed PostgreSQL: `order-A` under `tenant-A/customer-A`, `order-B` under `tenant-B/customer-B`.
- Issue two tokens both holding `SCOPE_order:read`, with distinct `sub` and `tenant_id`.
- Request `GET /orders/order-A` with Token A and Token B.
- Assert A reads it and B is denied per 403/404 policy.
- Verify B sees zero sensitive fields or cached responses from A.
- Add an unauthorized `PATCH`/mutation and assert zero committed updates, events, or Inventory side effects.

**Expected evidence:** queries and resource ownership protect data even when two principals share a role. Single-tenant/single-user fixtures prove nothing here.

### Exercise C — Order Client Credentials calling Inventory

**Goal:** Prove machine principals use dedicated permissions instead of borrowing user tokens.

1. Provision test OAuth2 client `order-service-it` on an approved test IdP/sandbox with scope `inventory.reserve`.
2. Supply client auth using a test-only client secret or workload identity/mTLS per architecture.
3. Have Order's adapter fetch an access token with `aud=inventory-api`.
4. Have Inventory's stub/resource server verify the Bearer token and scope before accepting `POST /reservations`.
5. Test a client with `inventory.read` or another audience and verify rejection.
6. Trigger token expiry and verify refresh/reacquisition per policy while **preserving the reservation's idempotency key**.

**Expected evidence:** outbound OAuth client behavior and service-to-service authorization; stubs do not prove production provider deduping or production TLS.

### Exercise D — mTLS, hostname verification, and application permissions

**Goal:** Separate TLS authentication from HTTP-layer authorization.

- Generate a test-only CA, a server cert with a SAN matching the endpoint, and a CA-trusted client cert.
- Call HTTPS/gRPC with valid certs and assert the handshake succeeds.
- Test a wrong-SAN server cert, untrusted-CA client cert, and missing client cert; assert handshake rejection.
- With a valid cert yet missing Bearer scope, assert application-layer `403`.
- Rotate client/server certs in the test fixture, ensuring no production truststore/cert is touched.

**Expected evidence:** real TLS/mTLS validation on test sockets without `trustAll` workarounds.

### Exercise E — Infrastructure privileges in Testcontainers

**Goal:** Prove credentials do not need broad admin privileges.

**PostgreSQL:**

1. Provision a migration role holding DDL rights on the test schema.
2. Provision an app role holding only required DML/sequence rights.
3. Run migrations as the migration role and business tests as the app role.
4. Assert the app role cannot `DROP TABLE` or read out-of-scope private schemas.

**Kafka:**

1. Enable SASL/ACLs on the test broker and create scoped producer/consumer principals for dedicated topics/groups.
2. Assert the producer publishes records and the consumer reads them.
3. Assert an under-scoped principal is rejected without opening wildcards.

**Redis:**

1. Create an ACL user scoped to namespace `it:<runId>:order:*`.
2. Assert `GET`/`SET` succeed on own keys while out-of-pattern operations fail.
3. Clean up by exact keys—never `FLUSHDB` on shared instances.

**Expected evidence:** app identities hold real least-privilege permissions on dependencies; Testcontainers with authentication off cannot substitute for this.

### Exercise F — Key rotation, expiry, and revocation

**Goal:** Verify accounts and keys follow well-defined lifecycles.

1. Issue a K1-signed token and verify acceptance.
2. Publish JWKS K1+K2, switch signing to K2, and verify K2 tokens after JWKS refresh.
3. Define an overlap window; assert K1 remains valid or gets rejected per retirement contract.
4. Use a token with `exp` far past allowed clock skew to verify expiration.
5. For opaque/session tokens, revoke/log out and replay the exact credential; assert invalidation per policy.
6. Distinguish **disabling a user** from **still-valid self-contained JWTs**; where business needs immediate revocation, test denylists/introspection.

### Exercise G — Account lifecycle and parallel isolation

**Goal:** Test A never pollutes Test B's identity state.

- Create `customer-A-<runA>` and `customer-B-<runB>` with distinct usernames and resource IDs.
- Test A enters bad passwords until lockout; B still logs in cleanly.
- Test A revokes its token; B's token stays valid.
- Test A deletes its owned account without touching B's account or resources.
- Run both cases concurrently against the test IdP container; if the IdP has un-isolatable mutable global state, move destructive cases to a serial suite.
- Verify Redis sessions/tokens, audit trails, and cleanup after background jobs reach quiescence.

### Exercise H — Detecting secret leaks with a synthetic sentinel

**Goal:** Verify diagnostics never log credentials.

1. Generate a unique synthetic token/secret used strictly inside an isolated test.
2. Send requests through a client configured with production-like logging.
3. Collect logs/reports the suite is allowed to inspect under appropriate sampling/retention.
4. Assert logs contain no raw secret, `Authorization`, `Cookie`, or `client_secret` per policy.
5. Include failing HTTP 401, TLS, and Kafka SASL cases to catch error paths that accidentally dump credentials.
6. Verify artifacts contain no keystore/private-key files or `application.yml` with real secrets.

Never print the sentinel secret in failure messages if an assertion fails. This is one defense layer among many; continue enforcing secret scanning and log/instrumentation reviews.

### Self-check questions

1. Why doesn't `@WithMockUser` prove JWT signature verification over a real HTTP port?
2. How do JWT `client_id`, `client_secret`, `kid`, public JWK, and private signing key differ?
3. Why must production Resource Servers never trust a test-only issuer?
4. Does a valid token lacking scope normally return 401 or 403? When might a contract choose 404?
5. Why must you test two customers with the same role in two different tenants?
6. When the Order API returns 403, what else must you inspect in PostgreSQL/outbox?
7. Does a mock JWKS endpoint prove authorization code + PKCE token issuance?
8. When a client-credentials token expires, may the retry generate a fresh idempotency key for the same reservation?
9. Why doesn't a successful mTLS handshake prove a user can call every endpoint?
10. How should PostgreSQL migration role and app role permissions differ?
11. How do Kafka authentication failures differ from Kafka authorization failures?
12. Do Redis key prefixes replace ACL key patterns and user permissions?
13. Does disabling a user automatically invalidate every already-issued self-contained JWT immediately?
14. Why can revoking a shared test account make parallel CI flaky?
15. Why is masking an environment variable not an absolute guarantee against secret leaks?
16. How do you distinguish a wrong test IdP/JWKS port from an invalid JWT signature?
17. Do JWT access tokens and OIDC ID tokens serve the same purpose?
18. Why shouldn't shared staging admin users be used in password-reset or lockout tests?
19. What overlap is typically needed during K1→K2 key rotation, and what must tests observe?
20. If a token has the right scope yet the API reads another tenant's cache entry, is that an authentication bug or an authorization/data-isolation bug?

## 31. Pre-Merge / Pre-CI Checklist for Security Integration Tests

### Identities and permissions

- [ ] Every test account and service principal has a defined owner, namespace, and lifecycle.
- [ ] Uses synthetic principal/user/tenant IDs, never personal accounts or production data.
- [ ] Includes both positive **and negative** tests: anonymous, invalid credentials, missing scope, cross-tenant/ownership.
- [ ] Admin/superuser credentials are not substituted for realistic role identities.
- [ ] Scope/role/permission mappings are verified at the right Spring Security boundary.
- [ ] HTTP `401`/`403`/`404` match contract; access denials trigger zero unauthorized business side effects.
- [ ] `@WithMockUser` tests are never described as JWT/network integration tests.

### OAuth2, OIDC, and JWT

- [ ] JWT keys are test-only; production never trusts the test issuer.
- [ ] Private signing keys are never published in JWKS or written to artifacts.
- [ ] JWT signature, `iss`, `aud`, `exp`, and `nbf` validators match scope and are tested.
- [ ] Role/scope mappings never rely on unverified claims.
- [ ] Access tokens and ID tokens are never swapped interchangeably.
- [ ] Opaque-token/introspection tests use the right model when products do not use self-contained JWTs.
- [ ] IdP discovery/token issuance are tested against a real test IdP when required; JWKS stubs are never called full IdPs.
- [ ] Client-credentials tokens target the right audience/resource with least-privilege scopes.
- [ ] Token expiration, refresh, and revocation have dedicated tests without long sleeps.
- [ ] Planned key rotation and emergency revocation are distinguished; JWKS caching/overlap accounted for.
- [ ] JWT/session token caches never leak state across parallel tests.

### TLS and infrastructure

- [ ] mTLS uses a test CA with SAN/EKU/expiry matching the real endpoint.
- [ ] TLS hostname verification and CA trust are never disabled to pass tests.
- [ ] PostgreSQL app user is not superuser when testing least privilege.
- [ ] Migration identity holds separate DDL permissions when required by architecture.
- [ ] Kafka SASL/ACLs are enabled in tests claiming broker authorization coverage.
- [ ] Kafka producers and consumers hold rights strictly for required topics, groups, and transactional IDs.
- [ ] Redis ACL users, key patterns, and commands are tested with positive and negative operations.
- [ ] Testcontainers use dynamic endpoints/credentials; Spring context cache never keeps clients to stopped containers.

### Secrets and CI

- [ ] Zero production secrets, private keys, real passwords, or reusable bearer tokens exist in source or tests.
- [ ] CI credentials come from credential stores, secret managers, or authorized workload identities.
- [ ] Untrusted PR jobs do not receive shared staging/production secrets by default.
- [ ] Environment/endpoint allowlists and network rules block hitting unapproved targets.
- [ ] No credentials placed in URLs, CLI args/logs/reports/artifacts, or metric labels.
- [ ] `Authorization`, `Cookie`, API-key, webhook signature headers, and form `client_secret`s are redacted.
- [ ] Secret masking is reinforced with secret scanning, logging allowlists, and artifact access controls.
- [ ] Exposure response follows a rotate/revoke procedure rather than merely deleting a code line.
- [ ] Secrets live only for their needed lifetime with scoped cleanup/disposal.

### Test isolation and business outcomes

- [ ] User, client, token, and operation IDs are unique per test run or tracked by ownership.
- [ ] Destructive lockout, revocation, and rotation tests never touch shared principals in use by sibling tests.
- [ ] HTTP security integration sends real tokens over sockets rather than expecting JUnit `SecurityContext` to jump to server threads.
- [ ] Unauthorized requests create zero committed orders, outbox rows, or Inventory mutations.
- [ ] Redis sessions/revocation keys, Kafka messages, and PostgreSQL fixtures are cleaned up by owner.
- [ ] Tests await background worker quiescent checkpoints before teardown when needed.
- [ ] CI logs record **credential kind, issuer alias, permission, status, and business outcome**—never raw secrets.
- [ ] Conclusions clearly distinguish "authentication passed," "authorization passed," and "business commit."
- [ ] Failures emit diagnostics rich enough to separate authN, authZ, credential lifecycle, network, and DB consistency.

## 32. Summary

**Managing accounts, keys, and secrets for testing** makes security integration tests both **technically meaningful** and **safe for real environments**. A test credential may be a JWT access token, OAuth2 client secret, API key, HMAC webhook secret, mTLS private key, PostgreSQL password, Kafka SASL principal, or Redis ACL user; each carries its own trust boundary, scope, lifetime, source, and revocation mechanics. Collapsing everything into one "test admin account" hides authorization defects and creates fragile shared state.

With **Spring Security**, use mocked `Authentication` in suitable unit/slice tests, while keeping resource-server validators active and **sending real Bearer tokens over HTTP** whenever proving signatures, issuers, audiences, expirations, scopes, and ownership. Use test-only JWKS/IdPs or Keycloak containers as appropriate; test mTLS with real trust chains and hostnames; test PostgreSQL/Kafka/Redis ACLs against security-enabled dependencies. Across account lifecycles, verify **key rotation, revocation, expiration, lockouts, session cleanup, and negative authorization paths**—especially cross-tenant access.

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, strong suites also observe **committed PostgreSQL state, messaging/outbox, external HTTP effects, and cache/session state** after requests succeed or fail. Combine **JUnit 5, Spring TestContext, Testcontainers, isolated fixture IDs, safe secret injection, redacted logs, and owner-scoped cleanup** to keep CI deterministic. Your evidence must answer clearly: **who was authenticated, which resources they could access, whether the credential remained valid, which side effects truly happened, and whether test accounts, keys, and secrets were controlled without endangering any other user or environment.**
