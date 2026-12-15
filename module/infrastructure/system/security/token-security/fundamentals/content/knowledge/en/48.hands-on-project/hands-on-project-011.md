# Write Tests for Token Theft, Replay, and Scope Violations

## 1. Project Objectives

In this hands-on project, you build a small API protected by OAuth 2.0 access tokens, then write integration tests simulating three risk categories:

- **Token theft:** an access token is copied from a legitimate client and used by another client.
- **Replay:** a previously sent request or authentication proof is re-submitted.
- **Scope violation:** a valid token lacking the required permissions attempts to call an endpoint.

The project must demonstrate the actual behavior of Bearer tokens, enforce scope permissions, verify audience and lifetime, and define how tokens are revoked. You will also test idempotency so retried or replayed business requests do not produce duplicate side effects.

Upon completion, you can:

1. Distinguish legitimate Bearer token reuse from token theft and replay attacks.
2. Write tests proving a copied token can be used when relying solely on Bearer authentication.
3. Verify the API rejects tokens with wrong signature, wrong issuer, wrong audience, or expired status.
4. Verify endpoints accept only granted scopes.
5. Verify refresh/revocation behavior according to JWT or opaque token architecture.
6. Prevent duplicate business operations using idempotency.
7. Propose mitigations for token theft such as DPoP or mTLS-bound tokens.

## 2. Lab Scope and Safety Rules

Use an Authorization Server sandbox, test container, or token fixtures created strictly for local environments. Use only simulated identities, tokens, key pairs, certificates, and data. Never take tokens from real browsers, production logs, real accounts, or external systems.

In the lab, you simulate token theft by **copying a simulated access token** from client A to client B. The goal is to observe Bearer token properties and verify protection layers. Do not steal real credentials or access systems outside the test environment.

Rules:

- Run the API and Authorization Server on localhost or an isolated test network.
- Generate dedicated key pairs for tests; never reuse production private keys.
- Never print Authorization headers, access tokens, refresh tokens, or private keys in test reports.
- Log `jti`, issuer, audience, scope, client ID, and correlation ID when needed, but never log raw tokens.
- Use simulated order data; never connect to payment gateways or external services.
- Reset the database, revocation store, and idempotency store between test suites.

## 3. Lab Architecture

Create a small system consisting of an Authorization Server (AS), OAuth clients, and a Resource Server (RS). You can use a custom test AS or an OAuth 2.0-compatible Authorization Server sandbox.

```mermaid
flowchart LR
    C1[Client A: web-store] -->|Request token| AS[Authorization Server]
    C2[Client B: test-attacker] -->|Use copied token| RS[Orders API]
    AS -->|Access token| C1
    C1 -->|Bearer token| RS
    RS -->|Verify JWT or introspect opaque| AS
    RS --> DB[(Test database)]
    RS --> IDEM[(Idempotency store)]
    RS --> AUDIT[(Security test audit)]
```

Components and responsibilities:

| Component | Responsibility |
|---|---|
| Authorization Server | Issues access tokens, refresh tokens; validates clients/users; supports introspection or revocation per configuration |
| Client A | Legitimate client receiving tokens for the Orders API |
| Client B | Client attempting to use a copied token in theft tests |
| Orders API | Validates tokens, audience, and scopes; handles requests |
| Test database | Stores simulated orders and counts side effects |
| Idempotency store | Prevents duplicate processing of business requests |
| Security audit | Logs authentication/authorization outcomes without storing raw tokens |

### API to Build

| Method | Endpoint | Required Scope | Purpose |
|---|---|---|---|
| GET | `/api/orders` | `orders.read` | Read order list |
| GET | `/api/orders/{id}` | `orders.read` | Read a single order |
| POST | `/api/orders` | `orders.write` | Create a simulated order |
| PATCH | `/api/orders/{id}` | `orders.write` | Update an order |
| DELETE | `/api/admin/users/{id}` | `users.disable` | Simulate a sensitive administrative operation |

Never grant administrative scopes to tokens used in order-reading tests. Every API must define an appropriate audience, e.g., `urn:service:orders-api`.

## 4. Designing Token Fixtures

Create at least five test tokens with distinct permissions and states:

| Token Fixture | Audience | Scope | Status |
|---|---|---|---|
| `token-read` | Orders API | `orders.read` | Active |
| `token-write` | Orders API | `orders.read orders.write` | Active |
| `token-wrong-aud` | Inventory API | `inventory.read` | Active but wrong resource |
| `token-expired` | Orders API | `orders.read` | Expired |
| `token-revoked` | Orders API | `orders.read` | Revoked per test store/introspection |

A test JWT access token can contain these claims:

```json
{
  "iss": "https://auth.test.local",
  "sub": "user-204",
  "aud": ["urn:service:orders-api"],
  "client_id": "web-store",
  "scope": "orders.read",
  "iat": 1795400000,
  "exp": 1795400300,
  "jti": "test-at-001",
  "tenant_id": "tenant-test"
}
```

This is an illustrative payload. In integration tests, tokens must be signed with a test private key and the Resource Server must verify the real signature. For opaque tokens, store equivalent metadata at the Authorization Server and let the RS check via introspection.

Claim meanings:

- **iss:** trusted issuer.
- **sub:** subject represented by the token.
- **aud:** restricts APIs permitted to accept the token.
- **scope:** granted API permissions.
- **exp:** timestamp when the token expires.
- **jti:** token identifier, useful for auditing or denylisting if the system checks state.
- **tenant_id:** meaningful only if the API verifies tenant context and permissions for that tenant.

Never assume having a `jti` claim automatically makes a token single-use. Bearer access tokens are normally usable across multiple requests until expired or revoked.

## 5. Building the Resource Server and Scope Controls

If using Spring Boot/Spring Security, configure the application as an OAuth 2.0 Resource Server. The example below illustrates protecting endpoints by scope:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("SCOPE_orders.write")
            .requestMatchers(HttpMethod.PATCH, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .requestMatchers(HttpMethod.DELETE, "/api/admin/users/**")
                .hasAuthority("SCOPE_users.disable")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
        .build();
}
```

With default configuration, Spring Security typically maps `scope` or `scp` claims into authorities prefixed with `SCOPE_`. Confirm the mapping against your application's actual configuration. If the issuer uses a custom claim or scope format, declare an explicit converter.

Token verification configuration must validate at minimum:

- Trusted issuer.
- Valid signature and allowed algorithm.
- Audience containing Orders API.
- Token is unexpired and past its valid-from timestamp.
- Appropriate token type/profile.
- Sufficient scope for the endpoint.

Example audience validator configuration:

```java
@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://auth.test.local";
    NimbusJwtDecoder decoder = JwtDecoders.fromIssuerLocation(issuer);

    OAuth2TokenValidator<Jwt> issuerValidator =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
        if (jwt.getAudience().contains("urn:service:orders-api")) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Invalid audience", null)
        );
    };

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            issuerValidator,
            audienceValidator
        )
    );
    return decoder;
}
```

This is an illustrative skeleton. Add imports/dependencies and configure the JWKS URI or issuer discovery matching the test Authorization Server. Never skip signature checking just to test audience.

## 6. Writing Scope Tests: Valid Token Lacking Permissions

Write tests for each endpoint using tokens with different scopes. This tests authorization: a token may authenticate successfully yet lack permission for the action.

Example using MockMvc and Spring Security test support:

```java
@WebMvcTest(OrderController.class)
class OrderScopeTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void readEndpointAllowsOrdersRead() throws Exception {
        mockMvc.perform(get("/api/orders")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )))
            .andExpect(status().isOk());
    }

    @Test
    void writeEndpointRejectsReadOnlyToken() throws Exception {
        mockMvc.perform(post("/api/orders")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminEndpointRejectsOrdersWriteToken() throws Exception {
        mockMvc.perform(delete("/api/admin/users/user-901")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.write")
                )))
            .andExpect(status().isForbidden());
    }
}
```

These are MVC-layer authorization tests. The `jwt()` helper constructs a test authentication and **does not verify real JWT signatures**. Therefore, you need separate integration tests sending signed tokens from a test Authorization Server to test the decoder, issuer, audience, expiry, and key rotation.

### Target Scope Matrix

| Token | GET orders | POST orders | DELETE admin user |
|---|---:|---:|---:|
| No token | 401 | 401 | 401 |
| `orders.read` | 200 | 403 | 403 |
| `orders.write` | 403 if lacking read | 200 | 403 |
| `orders.read orders.write` | 200 | 200 | 403 |
| `users.disable` | 403 | 403 | 200 |
| Token with matching scope but wrong audience | 401 | 401 | 401 |

A `401` result indicates the token failed authentication for the API; `403` indicates the token authenticated successfully but lacks required permissions. Standardize status codes per the API contract and clearly distinguish these two layers in tests.

## 7. Token Theft Lab: Copying a Bearer Token Between Two Clients

This is the most important part for understanding token theft risk.

### Step A — Create a Bearer-Only Baseline

1. Client A obtains `token-read` from the test Authorization Server.
2. Client A calls `GET /api/orders` with the Bearer token and succeeds.
3. In the test harness, copy the test token string into Client B's variable.
4. Client B calls the same endpoint with the same token.
5. Record the result.

Illustrative request:

```http
GET /api/orders HTTP/1.1
Host: localhost:8080
Authorization: Bearer <TEST_ACCESS_TOKEN>
```

The baseline result is normally that both Client A and Client B are accepted while the token remains valid if the RS checks only Bearer token, issuer, audience, scope, and lifetime. That is the inherent property of Bearer tokens: **any party holding the token can present it**. The Resource Server does not inherently know whether the token was sent by the original process.

This test demonstrates that token theft leads to token reuse. Do not assert that the second use must be rejected merely because the token was used once.

### Step B — Test Damage Containment

After simulating a copied token, execute sequentially:

- Wait for the token to expire and send it again; the RS must reject it.
- Revoke the token or grant; verify the RS rejects it per the designed mechanism and SLA.
- Use a token with a different audience; the Orders API must reject it.
- Use a token lacking the required scope; the endpoint must return 403.
- Inspect logs; no raw token may appear.
- Verify the token has a short TTL and minimal scope.

With offline-verified JWTs, revoking at the AS does not automatically invalidate old JWTs. Unless the RS uses introspection, a denylist, an authorization version, or an equivalent state mechanism, the token may remain accepted until `exp`. Tests must accurately reflect that architecture.

With opaque tokens, the RS can call introspection. After revocation, the AS returns `active=false`; if the RS caches `active=true`, the remaining cache window creates an acceptance window for the old token. Measure propagation delay rather than checking only the revocation response.

### Step C — Propose Sender-Constrained Mitigations

To reduce the ability for someone who only steals a token string to use it from another client, investigate one of these mechanisms:

- **DPoP:** the client signs a proof for each HTTP request using a private key; the RS verifies the proof, method, URI, timestamp, token hash, and prevents proof replay.
- **mTLS-bound access token:** the token is bound to the client's certificate; the RS verifies the connection's certificate matches the binding in the token.
- **Secure token storage:** reduces the likelihood of tokens being extracted from browser storage, logs, crash dumps, or other processes.
- **Short-lived access tokens and refresh rotation:** limits the exposure window of leaked tokens and detects refresh token reuse.

DPoP/mTLS does not turn an access token into a single-use token. Legitimate clients can still send multiple requests. Sender constraints restrict token usage by parties lacking the matching private key/certificate; they do not replace scopes, authorization, revocation, or idempotency.

## 8. Replay Lab: Distinguish Token Reuse from Request Replay

Replay can occur at multiple layers. The lab needs two separate tests.

### Test 1 — Bearer Token Reuse

Send the same access token for two legitimate GET requests:

1. Client A calls GET orders the first time.
2. Client A calls GET orders a second time with the same token.
3. Confirm both requests are accepted while the token remains valid.
4. Note that Bearer tokens are allowed to be reused; this alone does not prove a replay attack.

### Test 2 — Replaying a Request with Side Effects

Use the simulated order creation endpoint:

```http
POST /api/orders HTTP/1.1
Authorization: Bearer <TEST_ACCESS_TOKEN>
Idempotency-Key: create-order-test-001
Content-Type: application/json

{
  "productId": "demo-01",
  "quantity": 1
}
```

Send the same request twice with the same idempotency key. Expect only one order to be created; the second call returns the stored result or an equivalent response per the API contract.

Idempotency keys must be bound to the appropriate actor/client, tenant, and operation. The server needs to store a fingerprint of the payload. If the same key arrives with a different payload, return a conflict error (e.g., 409). Checking the key, reserving the record, and recording the side effect must be protected from race conditions using a transaction or atomic mechanism.

Pseudocode:

```text
handle_create_order(request, principal):
    require_scope(principal, "orders.write")

    key = request.idempotency_key
    fingerprint = hash_canonical_payload(request.body)

    existing = idempotency_store.find(
        principal.client_id,
        principal.tenant_id,
        "create-order",
        key
    )

    if existing exists:
        if existing.fingerprint != fingerprint:
            return CONFLICT
        return existing.saved_response

    atomically:
        reserve_key(key, fingerprint)
        order = create_order_once(request.body)
        save_response(key, order)
        return order
```

Pseudocode only describes behavior. In real implementations, a unique constraint or atomic insert is needed so two concurrent requests cannot both pass the check. An idempotency key is not a credential; you must still authenticate the token and check scope before returning a saved response.

## 9. DPoP Proof Replay — Extension Exercise

If the lab has a DPoP-capable Authorization Server and Resource Server, add a test proving the same proof is never accepted twice.

A DPoP proof is a JWT signed with the client's private key for a single request. Key fields include:

| Field | Meaning |
|---|---|
| `jti` | Unique proof ID |
| `htm` | HTTP method |
| `htu` | HTTP URI |
| `iat` | Proof creation timestamp |
| `ath` | Access token hash when the proof is bound to an access token |
| `nonce` | Server challenge if required |
| `cnf.jkt` | Key thumbprint bound to the token |

Test sequence:

1. Client creates a valid proof for GET Orders.
2. Sends the access token with the proof; RS accepts.
3. Re-sends the exact same proof JWT; RS rejects because the proof was already used.
4. Creates a new proof with a new `jti` and valid timestamp; RS accepts.
5. Alters `htm`, `htu`, `ath`, key, or signature; RS rejects.
6. Sends the same proof to two RS instances; only one instance may accept.

The replay store must be shared across instances and the check-and-set operation must be atomic. If each instance maintains an isolated cache, the same proof could be accepted once per instance.

Do not implement DPoP cryptography manually in the lab. Use a library and implementation compliant with RFC 9449; if your current stack does not support it, keep DPoP as an extension and document the limitation.

## 10. Testing Revocation and Token Lifecycle

Write tests for two cases:

### Refresh Token

1. Obtain an access token and refresh token in the test.
2. Use the refresh token to obtain a new access token; confirm success.
3. Revoke the refresh token or token family.
4. Resend the old refresh token; the AS must refuse to issue a new token.
5. If rotation is enabled, reuse a consumed refresh token to test reuse detection.
6. Verify other refresh tokens or sessions remain unaffected if policy revokes only one family.

### Access Token

- Opaque token: revoke, call introspection, and verify `active=false` within the propagation SLA.
- Offline JWT: check denylist/version/introspection if present; if not, confirm the token becomes invalid only upon expiration and document that limitation.
- Expired token: RS returns 401.
- Wrong audience or issuer token: RS returns 401.
- Valid token lacking scope: RS returns 403.

Do not assert only HTTP 200 from the revocation endpoint. Per RFC 7009, a success response does not necessarily prove the token previously existed or was just invalidated; you must try using the token after revocation.

## 11. Suggested Integration Test Suite

Name tests clearly so CI reports reflect behavior:

| Test ID | Scenario | Expected Result |
|---|---|---|
| AUTH-001 | Valid token, right audience and scope | 200 |
| AUTH-002 | No token | 401 |
| AUTH-003 | Token with invalid signature | 401 |
| AUTH-004 | Token with wrong issuer | 401 |
| AUTH-005 | Token with wrong audience | 401 |
| AUTH-006 | Expired token | 401 |
| SCOPE-001 | Read scope calls GET orders | 200 |
| SCOPE-002 | Read-only token calls POST orders | 403 |
| SCOPE-003 | Orders token calls admin endpoint | 403 |
| THEFT-001 | Client A uses valid bearer token | 200 |
| THEFT-002 | Client B uses copy of same bearer token | 200 in bearer-only baseline |
| THEFT-003 | Copied token expired | 401 |
| THEFT-004 | Token revoked | Rejected per architecture and SLA |
| REPLAY-001 | Repeated GET request with unexpired token | Allowed per Bearer semantics |
| REPLAY-002 | Repeated POST with same idempotency key and payload | Only one side effect |
| REPLAY-003 | Same idempotency key with different payload | 409 or conflict error per contract |
| REPLAY-004 | Two concurrent POSTs with same idempotency key | Only one side effect |
| DPOP-001 | Valid proof on first use | Accepted |
| DPOP-002 | Same DPoP proof replayed | Rejected if DPoP replay protection is enabled |
| DPOP-003 | Wrong method/URI/token hash/key | Rejected |
| REV-001 | Refresh token after revocation | Does not issue new access token |
| LOG-001 | Inspect logs after theft tests | No raw tokens or secrets |

## 12. Checking Logs and Test Evidence

Each test should record enough metadata for traceability:

- Test ID and correlation ID.
- Issuer, client ID, test subject, and audience.
- Granted scopes and endpoint-required scopes.
- `jti` or safely derived token fingerprint.
- Authentication and authorization outcomes.
- Revocation request timestamp and time RS begins rejecting.
- Side-effect counts before/after replay.
- Outcomes of the idempotency store or DPoP replay store.

Never log:

- Intact Authorization headers.
- Raw access tokens or refresh tokens.
- Private keys, symmetric keys, or client secrets.
- Full DPoP proofs if they contain unnecessary sensitive data.
- Business payloads containing unrelated PII.

In tests, you can compute token fingerprints using HMAC with a test-only secret or store dummy `jti` values. Do not use unkeyed hashes for low-entropy data or guessable secrets.

## 13. Project Completion Criteria

The project is considered complete when:

1. Orders API validates tokens for issuer, signature/introspection, audience, and lifetime.
2. Scopes are checked separately for GET, POST, PATCH, and admin endpoints.
3. Tests prove Client B can use a copied Bearer token in the bearer-only baseline.
4. Tests prove expired, wrong-audience, or revoked tokens are rejected per the chosen mechanism.
5. Tests distinguish legitimate token reuse from business request replay.
6. Repeated POSTs with the same idempotency key never create duplicate side effects.
7. If DPoP is enabled, duplicate proofs are rejected even across different instances.
8. Logs and reports contain no raw tokens, refresh tokens, or key material.
9. CI runs the test suite in an isolated local/test environment.
10. The report documents remaining limitations, notably offline JWT revocation windows and bearer token risks.

### Deliverables

- Orders API source code and Resource Server configuration.
- Test fixtures or test Authorization Server configuration.
- Unit tests for scopes/authorization.
- Integration tests for signature, issuer, audience, expiry, and revocation.
- Tests simulating token theft using two test clients.
- Replay and idempotency tests.
- Test results report with test IDs, expected/actual outcomes, and proof of zero raw secrets.
- Short ADR documenting JWT/opaque choice, revocation SLA, and token theft mitigations.

## 14. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Expecting a Bearer token's second use to be rejected | Bearer tokens are reusable while valid | Use this test to demonstrate token theft risk |
| Decoding JWT without verifying signature | Attackers can tamper with claims | Use a Resource Server decoder and test real signed tokens |
| Checking scopes only on the frontend | Clients can call APIs directly | Enforce scopes server-side |
| Omitting audience validation | Tokens from another API can be accepted | Audience validator on every RS |
| Adding `jti` without persisting state | `jti` alone does not prevent replay | Denylist or replay store if policy requires one-time semantics |
| Revoking only the refresh token and assuming access JWTs expire immediately | Offline JWTs can remain valid | Denylist/version/introspection or short TTL |
| Caching introspection too long | Revoked tokens remain accepted | Cache TTL aligned with revocation SLA |
| Testing sequentially only, ignoring concurrency | Two requests can both create side effects | Concurrency tests and atomic idempotency reservation |
| Using MockMvc `jwt()` to conclude signatures work | The test helper bypasses signature verification | Add integration tests with real signed tokens |
| Logging tokens for debugging | Creates another credential leak vector | Log metadata, `jti`, or safe fingerprints |

## 15. Reference Standards

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): usage and risks of Bearer tokens.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, scopes, and clients.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking opaque token status.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access tokens and refresh tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and proof replay protection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): binding tokens to certificates.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and validation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting refresh tokens and secure OAuth practices.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT validation in Spring Security.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and opaque token authentication.

**Key takeaway:** A good test suite must accurately demonstrate Bearer token properties, detect out-of-scope access, and verify side effects when requests are replayed. Token formats, sender constraints, revocation, and idempotency address distinct layers of risk; combine them per your threat model and verify with integration tests.
