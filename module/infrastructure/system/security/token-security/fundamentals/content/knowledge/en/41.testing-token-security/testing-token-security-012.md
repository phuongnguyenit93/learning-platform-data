# Testing 401 and 403 in Token Security

## 1. Goal: Distinguishing Authentication Failure from Authorization Denial

In APIs using OAuth 2.0/OIDC, **401 Unauthorized** and **403 Forbidden** are two distinct security outcomes. Properly testing both statuses verifies that the system separates:

- **Authentication:** did the request prove an identity with valid credentials?
- **Authorization:** is the authenticated principal permitted to perform the action on the specific endpoint or resource?

Common practical rule:

- **401:** missing credentials or unacceptable credentials (missing token, invalid signature, expired, wrong issuer/audience per policy, revoked, or wrong token type).
- **403:** identity was authenticated, yet permissions are insufficient (missing scope/authority, wrong tenant, no object-level permission, or policy denial).

Example for an order management API:

| Request | Typical Expected Result | Reason |
|---|---|---|
| No Bearer token | 401 | Missing credentials |
| Token with invalid signature or expired | 401 | Invalid credentials |
| Valid token missing `orders:read` | 403 | Authenticated, insufficient permissions |
| Token has `orders:read`, but Alice does not own order 42 | 403 or 404 per anti-enumeration policy | No object-level permission |
| Valid token for `inventory-api` sent to `orders-api` | 401 | Audience not intended for this API |
| Valid token, sufficient scope, matching tenant | 2xx if business logic succeeds | Satisfies both authentication and authorization |

Do not validate tests solely by status name. Verify **body, WWW-Authenticate, side effects, safe logging, and downstream behavior** per API contract.

## 2. HTTP Semantics and OAuth Bearer Challenges

HTTP defines 401 when a request has not been applied because it lacks valid authentication credentials for the target resource; a 401 response must include at least one `WWW-Authenticate` challenge. 403 indicates the server understood the request yet refuses to authorize it. OAuth Bearer Token Usage (RFC 6750) specifies how Bearer tokens and error responses work.

Example challenge when credentials are missing:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/json

{"error":"unauthorized"}
```

Example for an invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/json

{"error":"invalid_token"}
```

Example for a valid token lacking scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Type: application/json

{"error":"forbidden"}
```

RFC 6750 defines Bearer errors including `invalid_request`, `invalid_token`, and `insufficient_scope`. The server may choose error bodies/formats per API contract, yet should never expose sensitive details such as which token failed, internal keys, stack traces, or admin policies. Not every 403 must carry `error="insufficient_scope"`; some authorization denials stem from tenant/object policies and may follow another error contract.

**Note:** 401 does not always mean "the user is not logged into a UI". It is the HTTP outcome of a resource request. In machine-to-machine APIs, clients have no UI login yet must still send an access token or credential per configured mechanism.

## 3. Identifying Which Layer Returns 401 vs. 403

A request typically traverses multiple layers:

```mermaid
flowchart TD
    A["HTTP request"] --> B["Gateway / reverse proxy"]
    B --> C["Bearer token extraction"]
    C --> D["Token authentication"]
    D -->|"Invalid / absent"| U["401 + challenge"]
    D -->|"Valid"| E["Authorization policy"]
    E -->|"Denied"| F["403 (or 404 per policy)"]
    E -->|"Allowed"| G["Controller / business logic"]
    G --> H["2xx / business response"]
```

| Layer | Can Produce 401/403 When | What to Test |
|---|---|---|
| API Gateway | Missing/invalid token, route policy rejects | Gateway does not bypass authentication; headers forwarded properly |
| Authentication filter/resource server | JWT/opaque token fails verification | Signature, issuer, audience, expiry, token type |
| Method/URL authorization | Principal lacks authority/scope | Scope/role mapping and accurate rules |
| Tenant authorization | Token tenant differs from request tenant | Prevent cross-tenant access |
| Domain service/repository | Lacks permission on specific order/account | Object-level authorization |
| Exception handler | Normalizes access-denied/authentication exceptions | Does not turn 401 into 403 or vice versa outside contract |

A frequent mistake is testing only controllers when the Security Filter Chain rejects requests before controllers run. Conversely, unit tests calling services directly bypass HTTP authentication altogether. Layer your tests and maintain at least some **integration tests traversing the real filter chain**.

## 4. Authentication Test Matrix

Use test access tokens, never production tokens. For JWTs, generate signed tokens with test keys; for opaque tokens, use a mock introspection endpoint or test authorization server.

| Case | Setup | Expected Result |
|---|---|---|
| Missing Authorization header | Send no credentials | 401; Bearer challenge per contract |
| Wrong header scheme | Send `Basic` to a Bearer-only API | 401 |
| Empty Bearer / syntax error | `Authorization: Bearer` or malformed | 400/401 per RFC and contract; never treat as valid principal |
| Random token | `Bearer abc.invalid.token` | 401 |
| Invalid JWT signature | Modify payload/signature after signing | 401 |
| Expired JWT | `exp` in the past beyond clock skew | 401 |
| Not-yet-valid JWT | `nbf` in the future beyond clock skew | 401 |
| Wrong issuer | `iss` not on allowlist | 401 |
| Wrong audience | `aud` lacks current API | 401 |
| Disallowed algorithm | `alg=none` or algorithm outside allowlist | 401 |
| Unknown Key ID | `kid` missing from trusted JWKS | 401; controlled JWKS refresh if contract permits |
| Wrong token type | ID token or refresh token sent as access token | 401 |
| Revoked token | Introspection inactive or revocation policy triggers | 401 |
| Inactive opaque token | Introspection returns `active=false` | 401 |
| Valid token | Valid claims and status | Passes authentication, proceeds to authorization |

For JWTs, tests should verify the full combination of **signature + algorithm + issuer + audience + exp/nbf + token profile**. Successful payload decoding is not authentication. For opaque tokens, never parse the token string as a JWT; test introspection responses and cache/revocation behavior per contract.

## 5. Authorization Test Matrix

Successful authentication only identifies the principal. Authorization tests must verify permissions per endpoint, tenant, and resource.

| Case | Token/Principal | Expected Result |
|---|---|---|
| Missing read scope | Token lacking `orders:read` calls GET | 403 |
| Missing write scope | Token with `orders:read` calls POST | 403 |
| Matching scope | Token with `orders:read` calls GET | Passes authorization |
| Wrong role/authority | Principal without `ROLE_ADMIN` calls admin endpoint | 403 |
| Tenant mismatch | Token `tid=acme` accesses northwind resource | 403 or 404 per policy |
| Object ownership mismatch | Alice reads Bob's order | 403 or 404 per contract |
| Disallowed service identity | `inventory-worker` calls admin endpoint | 403 |
| Invalid delegation | Actor not allowed to act on subject's behalf | 403 |
| Valid scope, disallowed resource state | Order locked or invalid transition | Business status per contract, do not disguise as 401 |
| Exact least privilege | Token carries only the scope required by route | Only granted action succeeds |

Never grant broader scopes just to make tests pass. For instance, if an endpoint needs only `orders:read`, test with a token holding only that scope and confirm write operations are rejected. This verifies real **least privilege**.

### 5.1. Object-Level Authorization

For example, Alice holds `orders:read` yet may view only orders in tenant Acme. Request:

```http
GET /api/orders/ORD-9002 HTTP/1.1
Host: api.example.com
Authorization: Bearer <alice-token>
```

If ORD-9002 belongs to another tenant, the API must not check only scope and return the data. Ownership/tenant must be verified in the domain service or via tenant-constrained queries.

Depending on policy, the API may return 404 instead of 403 to avoid disclosing whether the resource exists. Tests must lock down this choice in the API contract and verify no side effects or sensitive data appear in the body.

## 6. JWT Access Tokens: Testing Claims Affecting 401/403

A test suite should include dedicated token fixtures for each failure:

| Claim/Attribute | Change in Test | Typical Expected Result |
|---|---|---|
| `iss` | Issuer differs from configuration | 401 |
| `aud` | Audience targets a different API | 401 |
| `exp` | Expired token | 401 |
| `nbf` | Not-yet-valid token | 401 |
| `alg` | Algorithm outside allowlist | 401 |
| Signature | Signed with untrusted key | 401 |
| `kid` | Nonexistent key or removed from JWKS | 401 |
| `scope` | Valid token lacking scope | 403 |
| `tid` | Tenant mismatches context | 403/404 per policy |
| `sub` | Different subject not owning resource | 403/404 per policy |
| `act` | Actor not allowed by policy | 403 |

Include **key rotation** tests: tokens signed with new keys are accepted once JWKS updates; tokens signed with old keys behave properly within the overlap window; compromised keys are rejected per incident policy. Avoid tests tied to real wall clocks: use a fixed clock or configurable clock skew in tests.

If the issuer emits RFC 9068 JWT access tokens, tests should check token profile and token type (`typ`) per contract, rejecting ID tokens even when they share the same issuer and valid signature.

## 7. Opaque Access Tokens: Testing Introspection and State

Opaque tokens carry no claims verifiable offline. The Resource Server typically calls an introspection endpoint or uses a validation mechanism provided by the Authorization Server.

Baseline tests:

| Introspection Response | Result |
|---|---|
| `active=true`, matching audience/scope, unexpired | Passes authentication |
| `active=false` | 401 |
| Timeout/5xx from introspection | Fail closed or explicitly defined behavior; never auto-accept token |
| Response missing required fields | Reject per contract |
| Active token lacking scope | 403 |
| Cache still active after token revocation | Measure max stale window against revocation SLA |
| Invalid introspection credentials | System error; never yield a valid principal |

Measure **revocation latency** by revoking a token at the Authorization Server and timing how long until the Resource Server stops accepting it. When caching introspection results, tests must confirm TTL and invalidation meet requirements. Never claim immediate revocation while the system still caches active state.

## 8. Checking 401/403 Responses and Side Effects

Tests must not stop at status assertions. Verify:

- 401 includes `WWW-Authenticate: Bearer` matching the contract.
- Error codes do not leak private keys, token values, raw claims, stack traces, or internal configurations.
- 403 does not accidentally return data or details of resources the principal is forbidden from reading.
- Rejected requests create no orders, make no database writes, emit no messages, and invoke no side-effecting downstream calls.
- `Content-Type` and error schemas stay stable for clients.
- CORS/security headers remain intact when requests originate from browser clients.
- Logs/traces record only error category, request ID, route, and safe info; never log Authorization headers.

Example 403 response:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "The caller is not allowed to perform this operation.",
  "traceId": "trace-123"
}
```

Messages should be helpful enough for clients without revealing internal roles, other tenants, policy expressions, or sensitive security state.

## 9. Testing Examples with Spring Security and MockMvc

Suppose a controller defines endpoints:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{id}")
    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    OrderDto getOrder(@PathVariable String id) {
        return orderService.getOrderVisibleToCurrentPrincipal(id);
    }

    @PostMapping
    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    OrderDto create(@RequestBody CreateOrderRequest request) {
        return orderService.create(request);
    }
}
```

An authorization test using Spring Security Test can mock an authenticated principal:

```java
@WebMvcTest(OrderController.class)
@Import(SecurityConfiguration.class)
class OrderControllerAuthorizationTest {

    @Autowired MockMvc mvc;

    @MockBean OrderService orderService;

    @Test
    void missingScopeIsForbidden() throws Exception {
        mvc.perform(get("/api/orders/42")
                .with(jwt().authorities(
                        new SimpleGrantedAuthority("SCOPE_profile:read"))))
            .andExpect(status().isForbidden());

        verifyNoInteractions(orderService);
    }

    @Test
    void requiredScopeCanReachController() throws Exception {
        given(orderService.getOrderVisibleToCurrentPrincipal("42"))
            .willReturn(new OrderDto("42"));

        mvc.perform(get("/api/orders/42")
                .with(jwt().authorities(
                        new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());

        verify(orderService).getOrderVisibleToCurrentPrincipal("42");
    }
}
```

Adapt this example to your project's Spring Boot/Spring Security version, DTO constructors, and test dependencies. `jwt()` in Spring Security Test constructs a test authentication; it **does not verify real JWT signatures, issuer, audience, or decoder/JWKS**. Therefore, this test proves only that authorization rules work with pre-supplied authorities.

Testing missing credentials can omit any principal:

```java
@Test
void missingBearerTokenIsUnauthorized() throws Exception {
    mvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("Bearer")));

    verifyNoInteractions(orderService);
}
```

If `SecurityConfiguration` permits anonymous access or uses a custom entry point, assert the response per your exact contract. Do not mock the entire filter chain if the goal is testing the authentication entry point.

## 10. Integration Tests for JWT Decoder and Audience

To test real JWTs, use a test key pair and a test JWKS endpoint or configure the decoder with a test public key. Sign tokens with the test private key, then send them via MockMvc/WebTestClient so requests pass through the real resource-server filter.

Fixtures to include:

- JWT signed with the right key, issuer, audience, and timestamps.
- JWT signed with a different key.
- JWT with valid signature but wrong issuer.
- JWT with valid signature but wrong audience.
- Expired / not-yet-valid JWT.
- JWT with valid claims lacking scope.
- JWT with a tenant claim differing from the request tenant.

Tests can be split into two groups:

1. **Decoder/authentication integration:** proves tokens with wrong signature/issuer/audience/expiry receive 401.
2. **Authorization integration:** proves valid tokens lacking scope/tenant/object permissions receive 403 or 404 per contract.

Do not use the `jwt()` post-processor for the first group because it bypasses the decoder. Do not unit-test `JwtDecoder` alone and assume the HTTP filter chain works; include tests running through the real HTTP security chain.

Illustrative token generation pseudocode:

```java
String validToken = signJwt(testPrivateKey,
    claims("iss", TEST_ISSUER,
           "aud", "orders-api",
           "exp", futureTime,
           "scope", "orders:read"));

String wrongAudience = signJwt(testPrivateKey,
    claims("iss", TEST_ISSUER,
           "aud", "inventory-api",
           "exp", futureTime,
           "scope", "orders:read"));
```

`signJwt` and `claims` here are illustrative helpers. In real tests, use a JOSE/JWT library and separately generated test keys; never hardcode production private keys. Fix the clock so expiry tests stay deterministic.

## 11. Testing with curl: Verifying the External Contract

Using a test API environment and canary tokens:

**No token:**

```bash
curl -i "https://api.test.example/orders/42"
```

**Invalid token:**

```bash
curl -i "https://api.test.example/orders/42" \
  -H "Authorization: Bearer invalid-test-token"
```

**Valid token lacking scope:**

```bash
curl -i "https://api.test.example/orders/42" \
  -H "Authorization: Bearer <valid-token-without-orders-read>"
```

**Valid token with sufficient scope:**

```bash
curl -i "https://api.test.example/orders/42" \
  -H "Authorization: Bearer <valid-token-with-orders-read>"
```

Placeholders must be replaced with test tokens issued in an authorized test environment. Never paste real tokens into tickets, chats, shared shell history, or terminal screenshots. When sharing results, save only status codes, sanitized challenge/error codes, trace IDs, and timestamps.

## 12. Testing Tenant, Object Ownership, and Service Identity

For multi-tenant APIs, 401/403 tests require tenant context:

| Token | Request Context | Resource | Result |
|---|---|---|---|
| Acme, valid issuer/audience | Acme | Acme order owned by Alice | Allow if scope suffices |
| Acme, valid issuer/audience | Northwind | Northwind order | 403/404; Acme token must not access Northwind |
| Acme, valid issuer/audience | Acme | Bob's order | 403/404 if Alice lacks permission |
| Inventory service token | Acme | Orders admin endpoint | 403 if service lacks authority |
| Delegated token subject Alice, valid Gateway actor | Acme | Resource Alice is allowed | Allow per delegation policy |
| Delegated token with invalid actor | Acme | Any resource | 403 |

Tests must confirm tenant context comes from a trusted source and is matched against verified claims. Never let clients switch tenants via self-declared headers. If the API returns 404 to prevent enumeration, still verify no side effects occur and the response reveals no other tenants or resources.

## 13. Anti-Bypass and Misconfiguration Tests

A security regression suite should check:

- Direct upstream calls bypassing the Gateway still enforce authentication and authorization.
- Spoofed headers like `X-Authenticated-User`, `X-User-Roles`, or `X-Tenant-Id` do not escalate privileges.
- ID tokens, refresh tokens, or tokens for other services are not accepted as access tokens.
- JWT algorithms outside the allowlist or untrusted `jku`/`x5u` key resolvers are rejected.
- When JWKS/introspection/STS is unreachable, the system does not fail open.
- 401/403 responses are not mis-cached across users/tenants; responses with private data use proper cache policies, typically `Cache-Control: no-store` where needed.
- Retries do not turn 401 into infinite refresh loops or leak Authorization headers.
- CORS/preflight does not accidentally bypass authorization for business requests.
- Method-level and URL-level security stay consistent; new endpoints are not public by default.
- Audit logs record denials per policy without logging tokens or secrets.

In particular, test **deny-by-default**: a new endpoint or route without an explicit policy must never allow access simply because a request arrives from an internal network.

## 14. Design Mistakes in 401/403 Tests

| Mistake | Why the Test Fails to Validate | Fix |
|---|---|---|
| Asserting only status codes | Does not check challenge/body/side effects | Assert headers, schema, zero service calls, and safe logging |
| Using `jwt()` to test signatures | Test helper bypasses the decoder | Send real signed JWTs through the filter chain |
| Expecting 401 for missing scope | Token may have validly authenticated | Expect 403 per authorization contract |
| Expecting every 403 to say `insufficient_scope` | 403 can come from tenant/object policies | Check exact API error contract and specific policy |
| Skipping audience tests | Validly signed tokens can be abused at wrong APIs | Create valid-issuer, wrong-audience tokens and expect 401 |
| Testing only standard users | Misses service identities/actors/tenants | Add workload, client, delegated token, and tenant mismatch tests |
| Using production tokens in fixtures | Credential leak risk and poor reproducibility | Use test issuers/keys/canary tokens |
| Skipping side-effect checks | Rejected requests may still write data | Verify services/repositories/message publishers were not called |
| Mocking the entire Security Filter Chain | Skips real authentication | Include integration tests using the real chain |
| Accepting 200 from a mocked service | Bypasses Resource Server policy | Test authorization at the actual target service |

## 15. Test Suite Completion Checklist

1. **Authentication 401:** missing token, malformed Bearer, invalid signature, expired/not-before, wrong issuer, wrong audience, unsupported algorithm, unknown key, revoked/inactive opaque token, and wrong token type.
2. **Authorization 403:** missing scope/authority, wrong role, tenant mismatch, object ownership, service identity, and delegation policy.
3. **HTTP contract:** `WWW-Authenticate`, error schema, status mapping, `Cache-Control`, CORS/security headers, and no internal detail leaks.
4. **JWT/opaque integration:** real decoder/JWKS or introspection in test environment, rotation, and revocation latency.
5. **Side effects:** rejected requests perform no DB writes, emit no events, and call no downstream services.
6. **Multi-tenant:** token A cannot access tenant B; inspect both data and caches.
7. **Regression:** spoofed headers, Gateway bypass, ID/refresh token confusion, JWKS outages, and fail-closed behavior.
8. **Telemetry:** no logging of Authorization headers, tokens, secrets, private keys, or raw introspection responses.
9. **Test stability:** fixed clock, dedicated test keys, controlled seed data, and cleanup.
10. **Boundary coverage:** unit tests for policies, integration tests for filter chains, contract tests for APIs, and security regression tests for past vulnerabilities.

**Core principle:** 401 confirms the system rejects authentication credentials; 403 confirms a principal was recognized yet the action was denied. Good tests prove both boundaries while guaranteeing rejected requests cause no side effects and leak no tokens.

### Reference Standards

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): defines 401, 403, and `WWW-Authenticate`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer challenges and `invalid_token`/`insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and metadata of opaque tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims such as `iss`, `sub`, `aud`, `exp`, `nbf`, `jti`.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT verification and preventing token confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): configuring JWT resource servers.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): security testing support with MockMvc.
