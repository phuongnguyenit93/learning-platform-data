# Testing Error Responses

> **Chapter:** Testing opaque token  
> **Lesson:** Testing Error Responses  
> **Scope:** OAuth 2.0 opaque access tokens, Bearer HTTP authentication, Authorization Server (AS), Resource Server (RS), RFC 7662 introspection, Spring Security Servlet/WebFlux, MockMvc, WireMock, API Gateway, caching, and multi-API/tenant applications.  
> **Expected outcomes:** Independently design a **test suite proving errors are returned accurately** across HTTP status, `WWW-Authenticate`, JSON Problem Details, privacy, retries, side effects, and logs/metrics. Specifically, know how to isolate **invalid tokens**, **valid tokens lacking permissions**, **AS unavailability**, and **business errors**.

## 1. Why Is “Test API Returns 401” Not Enough?

In a Resource Server application using opaque tokens, a request to `/api/orders` can be rejected at many layers:

```text
Client Authorization header
  -> BearerTokenResolver
  -> SecurityFilterChain / BearerTokenAuthenticationFilter
  -> OpaqueTokenIntrospector
  -> Remote AS /oauth/introspect
  -> OAuth2AuthenticatedPrincipal + authorities
  -> HTTP authorization (scope / method)
  -> Domain authorization (tenant / owner / ACL)
  -> Controller / persistence / side effects
  -> Gateway / public response
```

The exact same `401` can happen due to a revoked token or because the system **misclassified an AS timeout as an invalid token**. The exact same `403` can happen due to missing scope, a CSRF error, a different owner, or a default filter blocking all requests. Merely asserting `status().isForbidden()` does not prove scope was verified properly.

A solid error-response test must verify at least **five dimensions**: **root cause, HTTP status, authentication challenge, error body, and security impact**. Cases must also observe **AS call count**, caller credentials, cache behavior, and log redaction.

## 2. Error Propagation Architecture

```mermaid
flowchart TD
    C[Client gửi Bearer T] --> G[Gateway]
    G --> F[RS Bearer filter]
    F --> R[BearerTokenResolver]
    R -->|Malformed| E400[400 invalid_request]
    R --> I[OpaqueTokenIntrospector]
    I --> AS[AS RFC 7662]
    AS -->|200 active:false| E401[401 invalid_token]
    AS -->|200 active:true| P[Principal + scopes]
    AS -->|401 caller secret| EU[Upstream auth failure]
    AS -->|429/503/timeout| EU
    P --> A[Scope / audience / tenant / owner]
    A -->|Deny| E403[403/404 authz policy]
    A -->|Allow| OK[Business 2xx]
    EU --> FC[Fail closed: không tạo principal]
    FC --> E5[5xx theo app failure contract]
    E400 --> RESP[Public status + headers + body]
    E401 --> RESP
    E403 --> RESP
    E5 --> RESP
    OK --> RESP
```

**Note:** the branch AS outage → public `5xx` in the diagram represents a **target API policy** requiring corresponding mapping code. Do not assume Spring Security or every release converts timeouts into `503` automatically.

Tests must verify **both the decision branch and the actual public response outside the gateway**, not just individual service methods.

## 3. Standards to Put into the Test Oracle

A **test oracle** is an objective ground truth for telling right responses from wrong ones.

| Source | What must be verified |
| --- | --- |
| [RFC 6750 `3](https://www.rfc-editor.org/rfc/rfc6750.html#section-3) | `WWW-Authenticate: Bearer` and challenge parameters |
| [RFC 6750 `3.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1) | `invalid_request`, `invalid_token`, `insufficient_scope`; recommended 400/401/403 statuses |
| [RFC 7662 `2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) | Introspection HTTP 200 + `active:false` is a valid outcome, not an AS outage |
| [RFC 7662 `2.3](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.3) | AS returns HTTP 401 when RS introspection caller credentials are invalid |
| [RFC 7662 `4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) | Cache must not extend responses past `exp` when the response carries `exp` |
| [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) | `application/problem+json`, `type/title/status/detail/instance`, and avoiding information disclosure |
| Spring Security Resource Server docs | Default introspection, scope mapping, `BearerTokenAuthenticationEntryPoint`, `BearerTokenAccessDeniedHandler` |
| OpenAPI/team error contract | Application-specific `code`, public body, 503/502/504 status mapping, trace ID |
| Domain policy | 403/404 decision when owner/tenant fails; zero side effects |
| Gateway/SDK contract | Do not strip Bearer challenges; do not auto-logout when AS is unavailable |

**Do not turn team project choices into RFC requirements.** For instance, `503` for AS timeout, `problem+json` body, `trace_id`, and `AUTH_AS_UNAVAILABLE` are application policies; proper tests rely on the implemented contract.

## 4. Five Complementary Testing Layers

| Test layer | Input | Core assertion | What it does **not** prove |
| --- | --- | --- | --- |
| Unit mapping | Internal error category | Code/status/retry/redaction | That the HTTP security filter ran |
| Unit authorization | Mock principal/authorities | Scope/domain conditions | That a real token was introspected |
| Integration AS HTTP stub | Raw Bearer + fake AS HTTP | Filter→AS→response, `active`/credentials | That the gateway does not rewrite errors |
| Multi-service/gateway E2E | Client calls public URL | Status/header/body seen by client | Production AS replication consistency |
| Chaos/load/client | Timeouts, circuit breakers, concurrency | Fail closed, SLO, retry budget | Legal/content QA validity |

Do not try to do everything in one unit test; nor rely solely on slow E2E tests that cannot isolate root causes.

A good test suite has **many fast unit tests** and **a set of contract/negative integration tests that must never be skipped** at release.

## 5. Standardize Fixtures Before Writing Tests

Create synthetic tokens **that are not real credentials**:

```text
T_READ          = it-orders-read-A
T_WRITE         = it-orders-write-A
T_EXPIRED       = it-expired-A
T_REVOKED       = it-revoked-A
T_UNKNOWN       = it-unknown
T_BILLING       = it-billing-only
T_TENANT_B      = it-tenant-B
T_BAD_FORMAT    = it-malformed
T_DPOP          = it-dpop-bound
```

A stable fixture contains:

```json
{
  "active": true,
  "sub": "test-user-A",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"],
  "iss": "https://as.example.test",
  "exp": 1893499200,
  "client_id": "test-web-client",
  "tenant_id": "tenant-A"
}
```

This is an **RFC 7662-extended application fixture**: `tenant_id` is not a mandatory claim; `aud`/`iss` must match the AS contract. The `exp` value is an example Unix epoch seconds timestamp; **tests must use fixed time or compute expiry dynamically** so they do not become flaky as wall-clock time advances.

Do not commit raw production access tokens, client secrets, or PII into fixtures. With AS mocks, Basic credentials are **test-only**.

## 6. Test Inputs, Outputs, and Auxiliary Observations

Every test case should be expressed as a tuple:

```text
Given:
  resource, AS caller, raw token, AS response/latency,
  gateway, cache, role, tenant, domain fixture

When:
  HTTP method + path + Authorization header

Then:
  public status
  WWW-Authenticate
  Content-Type and error body
  protected-data exposure = none on deny
  side-effects count = 0 on deny
  AS call count / protocol request
  error category + trace correlation
  retry behavior
```

In particular, a `401 invalid_token` with the right status that **already executed a DB write before rejecting** is still a critical flaw.

Tests must verify the service/repository **was not invoked**, transactions rolled back, or DB state remained unchanged, depending on where authorization occurs.

## 7. `401` When No Access Token Is Provided

Request:

```http
GET /api/orders/A-101 HTTP/1.1
Host: api.example.test
```

Expected Bearer response normally:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
```

Assertions:

- Exact `401` with Bearer challenge.
- Zero scope/tenant/owner data.
- Zero AS introspection calls since no token was provided.
- Zero valid `Authentication` created.
- If a body is included, Bearer error `invalid_token` is not required for missing credentials.
- Gateway does not convert `401` into an HTML login redirect on a machine-to-machine API if contract mandates a pure HTTP API.

[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) recommends omitting an error code when the request lacks authentication information altogether.

## 8. `401 invalid_token` When the Token Is Revoked

Mock AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

RS must reject with:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

Verify:

1. The AS actually received `POST /introspect` for the synthetic token.
2. The AS returned HTTP 200, not HTTP 401.
3. The RS created no principal.
4. The RS response carries Bearer invalid-token semantics.
5. Does not reveal revocation/expiry reason or user ID.
6. Does not retry introspection for `active:false` merely because the response said `active:false`.
7. Does not call protected-data domain controllers/repositories.

`active:false` can also mean an unknown token or an AS caller lacking permission to inspect that specific token; **never conclude a token is globally revoked from a single introspection caller**.

## 9. `403 insufficient_scope` with an Active Token

AS fixture:

```json
{
  "active": true,
  "sub": "test-user-A",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"]
}
```

HTTP client sends:

```http
POST /api/orders/A-101/cancel HTTP/1.1
Authorization: Bearer it-orders-read-A
```

If the endpoint requires `SCOPE_orders:cancel`:

- RS authenticates the token successfully.
- AS call succeeds; `active:true`.
- Authorities must include `SCOPE_orders:read`, **must not automatically include** `SCOPE_orders:cancel`.
- HTTP `403` (typically including `error="insufficient_scope"` when the handler recognizes OAuth2 Authentication).
- Order is not cancelled.
- Client does not trigger an immediate “refresh token” loop solely due to `403`.

**Do not assert 403 alone:** a `403` from a CSRF filter can make a scope test pass “green” even if the scope rule was accidentally removed.

## 10. `400 invalid_request` When Bearer Transport Is Malformed

Inputs to test:

```text
Authorization: Bearer             (thiếu token)
Authorization: Bearer T1, Bearer T2   (giá trị header lẫn lộn)
Authorization: Bearer <malformed-characters>
Header Bearer + form/query token đồng thời (khi endpoint/resolver cho phép)
Header quá dài hoặc có ký tự xuống dòng
Request lặp tham số token
```

For malformed Bearer transport, RFC 6750 defines `invalid_request` and recommends `400`. However, **Spring's default `DefaultBearerTokenResolver` has its own policy** for accepting query/form tokens (usually disabled); check the **effective resolver config** and actual response rather than forcing every input to the exact same error.

Distinguish from:

```json
{"quantity":-1}
```

which is business-body validation, not OAuth `invalid_request`, even though both use HTTP 400.

## 11. Testing `WWW-Authenticate` Syntax, Not Just a Substring

Insufficient:

```java
.andExpect(header().string("WWW-Authenticate",
    containsString("invalid_token")))
```

To enforce a stronger contract, use a parser/assertion set verifying:

- Auth-scheme is exact `Bearer`.
- Challenge exists on authentication failures.
- `realm` matches policy, no duplicates.
- `error` belongs to RFC 6750 error codes without broken quoting/escaping.
- `error_description`, if present, contains no CRLF/newline/control characters.
- No raw token, client secret, or exception message appears in the header.
- `scope` on insufficient-scope appears only when disclosure policy allows it.
- If the gateway handles multiple challenges, Basic from AS introspection never mixes into the RS's Bearer challenge.

A simple test helper parser suffices for fixed configurations; for general HTTP auth parsing, **never split naively on commas** when quoted values contain escapes.

## 12. Testing RFC 9457 `application/problem+json`

If the API exposes Problem Details:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://errors.example.test/auth/invalid-token",
  "title": "Unauthorized",
  "status": 401,
  "detail": "The request could not be authenticated.",
  "instance": "urn:request:it-42",
  "code": "AUTH_INVALID_TOKEN",
  "trace_id": "it-42"
}
```

Tests:

- `status` in the body **matches the HTTP status** returned by the server, per RFC 9457.
- `type` is a stable problem type URI, not an internal URL containing secrets.
- Application `code` extension stays stable across service versions.
- `detail` is human-readable text; clients **do not parse text** to drive recovery.
- `trace_id` is safe and does not derive directly from the raw token.
- `instance` never copies raw URL queries holding OAuth codes/states/tokens.
- `WWW-Authenticate` stays present after the JSON error body is added.

**Problem Details is an application option**, not mandatory for RFC 6750 compliance.

## 13. AS 401 Caller Credential Error: Test Separately from `active:false`

Mock AS:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
Content-Type: application/json

{"error":"invalid_client"}
```

This may be **invalid introspection caller credentials used by Orders RS**. Tests must ensure:

- No principal created from T, even if T is active on a real AS.
- Internal category is `AS_CALLER_AUTH_FAILURE`, not `TOKEN_REVOKED`.
- Never forward the AS's `WWW-Authenticate: Basic` to the OAuth client.
- Never reflect `invalid_client` or AS registration identifiers in the public body.
- Alerts/metrics fire for secret rotation/config faults.
- Public response matches the **configured policy**; e.g., `503 AUTH_AS_UNAVAILABLE` or a generic `5xx`.
- Do not assume Spring Security maps AS 401 to public 503 by default; test the actual behavior of your exact build/version.

**RS caller credentials** and **user access tokens** are two independent credentials. Tests must ensure the frontend does not refresh user tokens when a server-side secret is wrong.

## 14. Testing AS 429, 503, Timeouts, and TLS Errors

Faults to inject separately:

| AS fault | Security invariant | Extra measurement |
| --- | --- | --- |
| `429 Too Many Requests` | No unauthenticated principal created | Bounded retries, backoff, quota |
| `500` | Fail closed | Retry policy / error body |
| `503` | Fail closed | Circuit breaker / Retry-After policy |
| Connect timeout | No infinite waiting | Connect deadline, no AS fallback |
| Read timeout | No access granted | Read deadline, total deadline |
| TLS trust mismatch | No disabling TLS verification | Trust error classification |
| Connection reset | No principal created | Retry cap |
| Malformed JSON | Never parsed as `active:true` | Schema validation |
| Empty body | No principal created | Error propagation |
| Circuit breaker OPEN | No pass-through | Failure category, latency |
| Bulkhead full | No pass-through | Load shedding |

If the application has an **unexpired positive introspection cache**, reuse is permitted **only** per approved policy; expired entry + AS outage tests must reject. **Never treat an AS timeout as evidence of a revoked token.**

Do not use long real retry/connection timeouts in unit tests; use a test clock, mock HTTP faults, or small bounded deadlines.

## 15. Spring Security `opaqueToken()` Helper Does Not Test the AS

Per [Spring Security Testing OAuth2](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html), `SecurityMockMvcRequestPostProcessors.opaqueToken()` constructs a `BearerTokenAuthentication` with mock principal/authorities.

Example:

```java
mvc.perform(get("/api/orders/A-101")
        .with(opaqueToken()
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

This test **is appropriate** for verifying:

- Scope/authority rules.
- Owner/tenant domain checks.
- Controller/principal mapping.
- Method security.
- Response serialization after authentication.

It **does not prove**:

- A real client sent a Bearer header.
- `BearerTokenResolver` works.
- An HTTP call reached the AS.
- The AS returned `active:false`/caller 401.
- Introspection client credentials, timeouts, caching, or revocation.

**Never use `.with(opaqueToken())` to “test a revoked token”**: it already injects a successful Authentication.

## 16. Three Ways to Produce AS Behavior in Tests

| Approach | How it works | Right scope |
| --- | --- | --- |
| Mock `OpaqueTokenIntrospector` | Mockito delegate returns principal or throws exception | Filter/provider mapping, fast |
| WireMock/MockWebServer as AS | Stubs HTTP `/introspect`, RS uses real HTTP client | Form POST, Basic caller credentials, network errors, RFC7662 wire |
| Real AS test instance/integration environment | Runs real AS/test container | End-to-end AS rules, grants, revocation, caller authorization |

Use a mock introspector to test `401` from `BadOpaqueTokenException`, yet **do not claim HTTP 200 active:false semantics were tested**, because no network call ran.

Use an HTTP AS stub to inspect actual requests from the Spring Security introspector, yet if the real AS uses caller-specific response projections, add contract tests against a real/staging AS.

Never send real production tokens or secrets to a mock OAuth server.

## 17. Example Test App Protecting Orders GET/POST

A minimal Spring Security Servlet config:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
class TestOrdersSecurity {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

Notes:

- Requires imports, dependency BOM, and real controller routes.
- If this is a pure stateless Bearer-only API, **CSRF configuration must be intentional** for POST; if CSRF stays enabled, POST tests may return `403` due to missing CSRF rather than scope.
- `securityMatcher("/api/**")` only secures matching routes; you need a fallback SecurityFilterChain covering all remaining paths.
- If the app defines a custom `OpaqueTokenIntrospector` bean, verify whether Boot properties are still used.
- Scopes from introspection map by default to `SCOPE_...` authorities per Spring docs.

## 18. WireMock Dynamic Port and Test-Only Introspection Credentials

A test class setting up an AS HTTP stub without needing a real AS:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersOpaqueErrorIT {

    static final WireMockServer as = new WireMockServer(
        wireMockConfig().dynamicPort());

    static {
        as.start();
    }

    @AfterAll
    static void stopAs() {
        as.stop();
    }

    @DynamicPropertySource
    static void introspectionSettings(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> as.baseUrl() + "/oauth/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
    }

    @Autowired
    MockMvc mvc;

    // Individual tests set AS stubs.
}
```

Required imports: `@SpringBootTest`, `@AutoConfigureMockMvc`, `@DynamicPropertySource`, `DynamicPropertyRegistry`, `WireMockServer`, `wireMockConfig`, JUnit `@AfterAll`. This pattern relies on a static lifecycle; in real projects, manage server start/stop carefully when Spring context caching or parallel tests reuse a JVM. The WireMock JUnit 5 extension or test containers can also be used where appropriate.

**Test-only secrets must never be reused in production.** Keep real tokens and real credentials out of test output.

## 19. Stubbing RFC 7662 `active:false` with WireMock

Define an AS stub:

```java
as.stubFor(post(urlEqualTo("/oauth/introspect"))
    .withBasicAuth("orders-rs-test", "test-only-secret")
    .withRequestBody(containing("token=it-revoked-A"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"active\":false}")));
```

Then test the HTTP request:

```java
mvc.perform(get("/api/orders/A-101")
        .header("Authorization", "Bearer it-revoked-A"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        "WWW-Authenticate",
        containsString("invalid_token")));
```

Add `as.verify(1, postRequestedFor(...))` and verify `Content-Type: application/x-www-form-urlencoded`, token placed **in the body**, and exact caller Basic auth credentials. Do not assert a Problem Details body if the app has not enabled it.

**Important:** the test above **genuinely tests the Bearer filter and HTTP introspection**, unlike `with(opaqueToken())`.

## 20. Stubbing an Active Read-Only Token

```java
as.stubFor(post(urlEqualTo("/oauth/introspect"))
    .withBasicAuth("orders-rs-test", "test-only-secret")
    .withRequestBody(containing("token=it-orders-read-A"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {
              "active": true,
              "sub": "test-user-A",
              "scope": "orders:read",
              "aud": ["https://api.example.test/orders"]
            }
            """)));
```

With the right SecurityFilterChain and GET controller:

```java
mvc.perform(get("/api/orders/A-101")
        .header("Authorization", "Bearer it-orders-read-A"))
    .andExpect(status().isOk());
```

For a write-requiring POST:

```java
mvc.perform(post("/api/orders/A-101/cancel")
        .header("Authorization", "Bearer it-orders-read-A"))
    .andExpect(status().isForbidden());
```

**Test isolation note:** if the app enables CSRF, supply a CSRF token or use properly configured stateless policy to prove the `403` comes from scope. If the app lacks that POST endpoint, receiving 404 does not prove `SCOPE_orders:write`.

## 21. Why Must We Verify Introspection Caller Basic Credentials?

There are two separate credentials:

```text
Authorization: Bearer it-orders-read-A
  -> Client gửi cho Orders API.

Authorization: Basic <base64 of orders-rs-test:test-only-secret>
  -> Orders Resource Server dùng khi POST /oauth/introspect.
```

Tests must prove:

- The AS receives the RS's exact Basic credentials.
- The raw bearer token is sent in form POST `token=...`.
- The RS does not accidentally use credentials from Billing, staging, or another service.
- The AS never receives the token in URL query parameters.
- Authorization headers are never logged.
- Credential rotation/invalid Basic yields **no authenticated principal**, not `active:false`.
- With multiple AS registrations, test wrong tenant/issuer caller selection.

A test mocking `introspector.introspect(...)` alone cannot check Basic credentials on the wire.

## 22. Testing Malformed `active` Must Check the Actual Implementation

**RFC 7662 standard:** `active` is Boolean:

```json
{"active":true}
```

Non-conforming schema responses:

```json
{"active":"true"}
```

```json
{"active":1}
```

```json
{"scope":"orders:read"}
```

Tests should confirm whether the system **accepts strictly conforming responses** or intentionally supports backward compatibility for a buggy AS.

**An important Spring nuance:** `SpringOpaqueTokenIntrospector` in certain versions converts `"true"` using `Boolean.parseBoolean(...)`, meaning a string may be **coerced to true** rather than rejected. Never claim every library defaults to strict Boolean. If the contract mandates a strict JSON Boolean, place a validator **at raw response reading** or in the HTTP client adapter before the delegate coerces types; verify directly against the version in use.

Tests must guarantee **no access is granted from malformed responses** per the agreed security contract, rather than relying on assumptions about a library.

## 23. Testing Other Introspection Fields for Type Mismatches

An active response does not prove the rest of the metadata is valid:

```json
{
  "active": true,
  "sub": "test-user-A",
  "scope": {"orders": ["read", "write"]},
  "aud": 12345,
  "exp": "not-a-timestamp",
  "tenant_id": ["tenant-A"]
}
```

Counterexamples to check:

- `scope` string/list per AS contract; never fabricate admin authorities if the parser fails to understand it.
- `aud` string/list must contain the right resource identifier.
- `exp` numeric seconds; never confuse with milliseconds.
- `nbf`/`iat` numeric and temporally constrained.
- `sub` may be omitted on machine tokens; never assign a user arbitrarily.
- `client_id` must match principal kind or grant policy.
- `tenant_id` is an extension claim, used only per AS contract.
- `cnf` sender constraints must never skip proof checks.

Do not force all fields to be required if the RFC/AS profile allows omitting them; however, **fields the application relies on to grant access must be validated explicitly**.

## 24. Testing Audience Restrictions and Right API Issuer

Token T has:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.test/billing"],
  "iss": "https://as.example.test"
}
```

When calling Orders, a wrong-audience token must **grant no access**, even though it is active and carries `orders:read`.

Cases to test:

- `aud` matches Orders.
- `aud` contains Billing only.
- `aud` includes both Orders + Billing: per multi-audience contract.
- `aud` is only a similar prefix such as `orders-admin`.
- Missing `aud` when policy requires it.
- Staging `iss` hitting production RS.
- AS returns `active:true` yet response came from the wrong introspection caller.
- Cache hit for a token verified for a different resource.

Spring Boot's `opaquetoken.introspection-uri`/`client-id`/`client-secret` **do not automatically build an audience validator** for every custom AS profile. If the app needs strict audience validation, provide a custom introspector/validator and test that **the bean is actually wired**, not just adding `app.expected-audience` in YAML.

## 25. Testing Tenant/Owner Permissions Even When Token Is Active

```text
T_A = valid Orders token, sub=Alice, tenant_id=tenant-A
Order A-101 belongs to Alice/A.
Order B-201 belongs to Bob/B.
```

Negative test suite:

1. Alice GET `/tenants/tenant-A/orders/A-101` → may succeed.
2. Alice GET `/tenants/tenant-B/orders/B-201` → must deny.
3. Alice GET Bob's order inside tenant A → deny.
4. Alice has read scope yet POSTs delete → deny.
5. Alice's membership is revoked from tenant A while token stays active → deny within freshness SLO.
6. Client tampers with `X-Tenant-Id` → gains no authority.
7. Never leak contents/owner in the error body.
8. Zero side effects on failure.
9. If 404 conceals existence, assert the true cause in audit logs and keep responses consistent.

**A `403` from missing CSRF** does not prove tenant authorization; a `404` from an unregistered route does not prove owner checks either.

## 26. Testing Error Responses vs Introspection Cache

If the project uses positive/negative introspection caching, test these scenarios:

```text
t=0  AS active=true, cache T for 5s
t=2  AS revokes T
t=3  RS may still return previously cached active
t=5  Cache expires; RS asks AS again
t=5  AS active=false
=> Deny from t>=5 under assumed AS consistency
```

Also test:

- TTL never exceeds `exp` when present in the response.
- Cache hits never extend expiry on reads.
- New AS `active:false` is never overridden by stale positive cache.
- Invalidation events take effect across all pods.
- Delayed old active responses never resurrect cache entries after revocation.
- Negative caching `active:false` isolates issuer/RS caller/tenant contexts.
- AS outage + expired entry must fail closed.
- Error bodies are never shared/cached across other users/tokens.

**Test with a fake Clock/time provider**, avoiding `Thread.sleep` in unit tests. For multi-pod/Redis setups, add chaos tests in staging.

## 27. Asserting Zero Side Effects on Errors

An auth failure occurring **after** data was mutated is still a severe vulnerability.

Example for order cancellation:

```java
mvc.perform(post("/api/orders/A-101/cancel")
        .header("Authorization", "Bearer it-orders-read-A"))
    .andExpect(status().isForbidden());

verify(orderCancellationService, never())
    .cancel(anyString(), any());
```

This example uses a Mockito spy/mock service; if the endpoint validates before invoking the service, the assertion fits. However, when business logic runs transactions, side effects may live in event buses, databases, payment providers, or queues:

- DB rows remain unchanged.
- No `order.cancelled` event published.
- No payment/notification dispatched.
- No “success” audit record created.
- No private data returned in the response.
- No partial batch execution before denial when contract requires atomicity.

**Status 403 does not prove zero side effects.** Tests must check every place where effects could occur.

## 28. Distinguishing `@ControllerAdvice` from Filter-Layer Errors

Opaque token authentication runs inside the Spring Security filter chain **before MVC controllers**.

```text
BearerTokenAuthenticationFilter
  -> authentication provider
  -> introspector
  -> AuthenticationEntryPoint on rejection

Authorized request
  -> Controller
  -> Domain service
  -> @ControllerAdvice on MVC exception
```

A `@RestControllerAdvice` can standardize business errors yet **is not guaranteed to receive** exceptions from `BearerTokenAuthenticationFilter`.

When testing Problem Details:

- Missing/invalid tokens must route through `AuthenticationEntryPoint`.
- Missing scope/roles route through `AccessDeniedHandler`.
- Domain business denials route through method security/appropriate exception mapping.
- AS 401/503/timeouts need a classifier **at the right security filter boundary** if mapping to public 503.
- If handlers write bodies after delegates, avoid writing after the response is already committed.
- Never lose `WWW-Authenticate` when adding a JSON body.

You can design a shared error writer, yet **caller sites and exception taxonomies** must sit at the right layers.

## 29. Testing `AS unavailable` Must Follow the Application's Contract

When the AS returns 503 or times out, the invariant holds:

```text
No fresh trustworthy result
  => no newly authenticated principal
  => protected data inaccessible
```

What is not an invariant across every Spring Security release is:

```text
AS 503 => public HTTP 503
```

Because actual behavior depends on exception wrapping, `AuthenticationEntryPoint`, response mappers, and system customization. If the API requirement specifies:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://errors.example.test/auth/introspection-unavailable",
  "title": "Service Unavailable",
  "status": 503,
  "code": "AUTH_INTROSPECTION_UNAVAILABLE"
}
```

you must **implement the classifier + HTTP response mapper at the security filter boundary** and test it against a real AS stub. If default behavior does not produce 503, that indicates missing customization or a contract mismatch—never fabricate assertions beyond library capabilities.

## 30. HTTP AS Stub for 503 and Read Timeouts

Stub a 503 response:

```java
as.stubFor(post(urlEqualTo("/oauth/introspect"))
    .withRequestBody(containing("token=it-as-unavailable"))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"error\":\"temporarily_unavailable\"}")));
```

Stub a response slower than the client's read timeout:

```java
as.stubFor(post(urlEqualTo("/oauth/introspect"))
    .withRequestBody(containing("token=it-read-timeout"))
    .willReturn(aResponse()
        .withStatus(200)
        .withFixedDelay(400)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"active\":true}")));
```

In test config, set read timeout below 400 ms and cap total request deadline. **If the HTTP client timeout is 30 seconds, a 400 ms stub delay will not trigger a timeout.**

Assertions:

- Zero successful Authentications or authorized bodies.
- Public HTTP response matches the **actual app error contract**, e.g., 503 if customized.
- No `WWW-Authenticate: Bearer error="invalid_token"` when status is a dependency error per policy.
- Never expose internal AS error payloads publicly.
- Requests never hang past the total timeout budget.
- Finite retry count, zero avalanche under concurrent callers.

## 31. Writing a Test for Public 503 Without “Mocking the Outcome”

In an application that already implements a custom AS-error mapper returning 503:

```java
@Test
void asUnavailableShouldFailClosedAndUsePublicServiceError()
        throws Exception {

    as.stubFor(post(urlEqualTo("/oauth/introspect"))
        .willReturn(aResponse().withStatus(503)));

    mvc.perform(get("/api/orders/A-101")
            .header("Authorization", "Bearer it-as-unavailable"))
        .andExpect(status().isServiceUnavailable())
        .andExpect(header().string("Cache-Control",
            containsString("no-store")))
        .andExpect(jsonPath("$.status").value(503))
        .andExpect(jsonPath("$.code").value(
            "AUTH_INTROSPECTION_UNAVAILABLE"));

    // Also assert no service/repository read and no success event.
}
```

**This is a contract test for a customized implementation**, not a test guaranteed to pass on every default `SpringOpaqueTokenIntrospector` setup. To run cleanly, a real mapper/filter-level error writer must exist.

If the project has not defined a 503 mapper yet, first write a **characterization test** observing the version's default response, then propose/update the policy; never alter assertions just to “make the test green” at the cost of losing AS outage classification.

## 32. Classifying AS Errors with a Test Table

Separate internal categories from public HTTP statuses:

| AS observation | Internal category | Is token invalid? |
| --- | --- | --- |
| 200 `active:true` | `TOKEN_ACTIVE` | No |
| 200 `active:false` | `TOKEN_REJECTED` | Yes, unusable for this caller |
| 200 malformed body | `AS_PROTOCOL_FAILURE` | **Unproven** |
| 401 caller credential | `AS_CALLER_AUTH_FAILURE` | **Unproven** |
| 403 caller policy | `AS_CALLER_POLICY_FAILURE` | **Unproven** |
| 429 | `AS_RATE_LIMITED` | **Unproven** |
| 500/502/503/504 | `AS_DEPENDENCY_FAILURE` | **Unproven** |
| Timeout/connection reset | `AS_NETWORK_FAILURE` | **Unproven** |
| TLS hostname/trust failure | `AS_TRUST_FAILURE` | **Unproven** |
| Circuit breaker OPEN | `AS_CIRCUIT_OPEN` | **Unproven** |

Two kinds of tests:

- Unit-test classifier: exact enum/category per HTTP exception.
- WireMock/filter integration: exact public HTTP response and fail-closed invariants.

**Never catch every `OAuth2IntrospectionException` and turn it into `BadOpaqueTokenException`**: that can trigger mass client logouts from a server failure.

## 33. Testing That `WWW-Authenticate` Is Not Stripped by the Gateway

Suppose the RS returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
```

A misconfigured gateway might respond:

```http
HTTP/1.1 302 Found
Location: /login
Content-Type: text/html
```

or drop `WWW-Authenticate` when normalizing JSON bodies.

External-gateway E2E tests must assert:

- Public status/headers/body still honor the machine API contract.
- `realm` matches the API, not the AS introspection Basic realm.
- Gateway never converts 401 into an HTTP 200 JSON error.
- Zero HTML login redirects for machine-to-machine clients when contract is Bearer-only.
- Gateway never retries requests uncontrollably and floods the AS.
- `Cache-Control` stays safe.
- Zero protected data and zero side effects on denial.

**MockMvc bypasses the gateway**, so external public responses cannot be assumed identical to controller test output.

## 34. AS HTTP 429 Differs from Resource Server HTTP 429

Two distinct scenarios:

```text
Orders API rate limits user/client:
  client hits Orders 429.
  Client may respect Retry-After within API quota contract.

AS rate limits Orders introspection client:
  Orders calls AS and receives 429.
  RS cannot verify token.
  Public response may be 503 or another documented dependency error.
```

Tests must know who owns the quota. If an AS 429 is copied verbatim to the client, the SDK thinks the user was rate-limited and misses the AS-side saturation.

Assertions:

- AS 429 creates no Authentication.
- Retry counts are finite with backoff/jitter per policy.
- `Retry-After` from the AS is not blindly copied when quota ownership differs from the caller.
- Client 429 at the RS never becomes `invalid_token`.
- Under burst load, AS QPS/retry amplification stays within budget.
- Error bodies/metrics distinguish `as_rate_limited` from `api_client_rate_limited`.

## 35. Testing `Retry-After` and Idempotency

Example public response:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Content-Type: application/problem+json
```

Tests:

- `Retry-After` carries non-negative integer seconds or a valid HTTP-date.
- Omit the header when no reasonable estimate/contract exists.
- Clients retry only when method/idempotency policy allows it.
- A `POST /payments/transfer` never duplicates side effects across retries.
- Total deadlines and max attempts are enforced.
- Retries never reuse an access token known to be invalid.
- Retries receiving `401 invalid_token` do not erupt into retry storms.
- When AS rate limits persist, circuit breakers/bulkheads stop retrying endlessly.

Never use `Thread.sleep(3000)` in unit tests to verify retries; use fake schedulers, HTTP attempt probes, or small bounded integration timeout budgets.

## 36. SDK Behavior on `401`, `403`, and `503`

A client SDK may follow a decision table:

| Response | Action |
| --- | --- |
| 401 + Bearer challenge without error | Request authentication if no token is held yet |
| 401 + `invalid_token` | Reacquire/refresh per OAuth client policy, bounded retries |
| 400 + `invalid_request` | Fix Bearer request syntax, do not replay identically |
| 403 + `insufficient_scope` | Request appropriate grant, do not repeatedly refresh same scope |
| 403/404 domain deny | Stop, do not replay expecting higher privileges |
| 503 AS unavailable per API contract | Retry within budget if idempotent, do not log out |
| 429 local quota | Honor rate limit/Retry-After |
| 502/504 gateway | Decide retries by idempotency and total deadline |

Test the real client against a mock HTTP server: repeated `401` must not enter infinite refresh loops; `503` must not wipe sessions en masse; `403` must not request broader scopes outside the permission model.

**Recovery behavior is part of error semantics, not merely something “handled later by the frontend”.**

## 37. Multiple Resource Servers: Consistent Errors Without Mixing Trust

Suppose Orders and Billing share an AS:

```text
T_orders: active=true, aud=Orders, scope=orders:read
T_billing: active=true, aud=Billing, scope=billing:invoice:read
```

Tests:

1. `T_orders` calls Orders GET → may return 2xx.
2. `T_orders` calls Billing GET → zero valid authentication/authorization.
3. `T_billing` calls Billing GET → may return 2xx.
4. `T_billing` calls Orders GET → deny.
5. Wrong-audience response is `401 invalid_token` if RS policy treats the token as unusable.
6. Right audience yet missing scope is `403 insufficient_scope` when appropriate.
7. Orders/Billing use distinct **introspection caller credentials** if the AS contract demands it.
8. Shared caches never serve an Orders principal to Billing.
9. Error `type`/`code` values remain consistent in **meaning**, without forcing every error into one status.
10. Gateway routing never mixes realms/challenges.

RFC 7662 permits caller-specific introspection responses. An AS may return `active:false` to the Billing caller for an Orders-only token even while returning `active:true` to the Orders caller.

## 38. Multi-Tenant: Testing Existence Concealment

Alice in tenant A requests Bob's order B-201 in tenant B. Domain config may use:

- `403` Forbidden to indicate insufficient rights explicitly, or
- `404` Not Found under a **conceal existence policy**.

Key tests:

- Non-existent resources and ACL-hidden resources share an equivalent safe shape per policy.
- Never leak owner Bob, tenant B, or invoice numbers in `detail`.
- Never leak via `instance` (raw URL queries) or trace metadata.
- Zero side effects emitted.
- `X-Tenant-Id` header selectors are never treated as proof.
- Never return 401 for revoked tenant membership when the token remains active and policy classifies it as a domain denial.
- Subject/tenant/policy `ALLOW` caches are never reused across other resources.
- Internal domain metrics/audit logs still record the true reason in restricted-access channels.

Receiving `404` because a route does not exist does **not** prove ACL checks; verify the domain guard executed properly.

## 39. Negative Test: Error Content Must Never Become an Oracle

An attacker might submit thousands of tokens to deduce:

```text
unknown token -> 401 "unknown"
known but revoked token -> 401 "revoked for Alice"
valid for other tenant -> 401 "belongs to tenant-B"
wrong audience -> 401 "valid for Billing"
```

This creates a token-existence/metadata oracle.

Security privacy tests:

- Public bodies/headers omit `sub`, emails, tenant IDs, raw tokens, exact `exp`, or full audiences unnecessarily.
- Invalid token reasons return generic public categories matching policy.
- Timing/response shape/rate limiting prevent easy enumeration.
- Internal logs store reasons under access control, retention, and redaction.
- Zero stack traces or AS endpoints/secret identifiers in public errors.
- Error `trace_id` does not expose a public endpoint reading internal logs.

Do not misunderstand this as requiring every 401 body to be byte-for-byte identical; **differences are only acceptable when explicitly permitted by the contract and privacy threat model**.

## 40. Header Injection and Client-Controlled Data

Fields susceptible to abuse:

```text
Authorization: Bearer <malformed controls>
X-Request-Id: malicious-CRLF
X-Tenant-Id: long-or-unicode
Accept-Language: unexpected strings
error_uri input controlled by upstream
```

Tests:

- Reject CRLF inside header values.
- `WWW-Authenticate` contains no tokens or unescaped input.
- `error_description` never echoes `AuthenticationException.getMessage()` when it contains user-provided data.
- `instance` and `trace_id` validate length and allowed characters.
- Unicode in `detail` serializes safely with no XSS when rendered by UIs.
- Never return HTML containing reflected input when the API expects JSON.
- Zero HTTP response splitting or injected headers.
- HTTP servers/proxies do not normalize headers into ambiguous Bearer parsing.

Fuzzing supplements, and does not replace, fixed RFC contract tests.

## 41. Property-Based and Fuzz Testing for Bearer Resolvers

A testing strategy:

```text
Generate:
  random whitespace
  token characters
  repeated Authorization headers
  long token
  Unicode control chars
  duplicate query/form/header token methods
  mixed Basic/Bearer schemes

Invariant:
  accepted token matches allowed RFC/service transport grammar
  otherwise deny without stacktrace or private data
  no request causes successful Authentication unexpectedly
  no request hangs or creates memory blowup
```

Use jqwik/QuickTheories/JUnit parameterized tests depending on stack. For every malformed input, **do not assume HTTP 400** if the resolver follows a different policy; enforce the documented contract.

Fuzz fixtures must be synthetic, size-capped, and time-bounded. Never send malformed tokens to a production AS to “test security”.

## 42. Mutation Testing to Avoid False-Positive `403`s

A suite can look green because:

```text
All POST endpoints get 403 from CSRF filter.
Tests expect 403 for missing scope.
But scope checks were removed accidentally.
```

To detect this:

- Mutation: temporarily remove `hasAuthority("SCOPE_orders:write")` → tests must fail.
- Mutation: always return `active:true` → invalid-token tests must fail.
- Mutation: remove audience check → wrong-audience tests must fail.
- Mutation: conflate AS 401 with user invalid token → outage-classification tests fail.
- Mutation: omit `WWW-Authenticate` → contract tests fail.
- Mutation: turn on an allow-all fallback → no-side-effect/tenant tests fail.

Automated mutation tools are optional, yet the principle “**tests must fail when a protection is removed**” applies always. If a `403` test still passes after removing the scope rule, the test is verifying the wrong thing.

## 43. Concurrency: When Remote Errors Strike Across Many Requests

Scenario:

```text
100 simultaneous requests carry token T.
AS becomes slow.
Some requests hit cache, some miss.
One request triggers circuit breaker.
AS recovers and returns active:false.
```

Tests:

- Zero unverified requests are ALLOWED while the AS is down.
- In-flight responses never resurrect a revoked token in cache.
- Single-flight uses accurate issuer/RS/tenant context without mixing outcomes.
- Retry fan-out stays bounded rather than turning 100 requests into 1,000 AS calls.
- Zero cross-request SecurityContext/tenant leakage.
- AS-unavailable error categories never trigger client refresh storms.
- Response status/body stay consistent under the same policy.
- Executor saturation never degrades into a permissive fallback principal.
- Cancellations clean up in-flight futures/resources.

A single-threaded test with one `active:false` token will never catch these concurrency defects.

## 44. Fault Injection, Chaos, and Timeout Budgets

An appropriate chaos exercise simulates:

- Sustained AS 503 for 10–30s in staging.
- Gradually slowing AS exceeding connect/read/total deadlines.
- Packet loss, DNS failures, TLS trust problems.
- Multi-replica AS returning inconsistent state.
- Credential rotation under heavy traffic.
- Redis L2 unavailable while L1 cache expires.
- Gateway retry/error-wrapping failures.
- One pod having clock skew affecting `exp`.
- One pod running an older security filter configuration.

Observations:

```text
public HTTP errors by semantic category
p95/p99 latency for auth failures
AS introspection calls and retry attempts
cache hit/miss and age
denied protected data reads/writes
active:false vs network errors
circuit breaker state
SDK refresh/retry counts
```

**Never run production chaos without defined blast-radius/rollback controls and approvals.** The goal is proving fail-closed behavior and understanding availability degradation, not causing real outages.

## 45. WebFlux: Testing Reactive Error Responses Separately

In Spring WebFlux:

| Servlet | Reactive |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `MockMvc` | `WebTestClient` |
| `AuthenticationEntryPoint` | `ServerAuthenticationEntryPoint` |
| `AccessDeniedHandler` | `ServerAccessDeniedHandler` |
| Servlet response writer | `ServerWebExchange` response writer |

Use `WebTestClient` with a reactive AS mock or embedded HTTP stub; do not rely solely on `MockMvc` tests.

Additional reactive checks:

- `onErrorResume` never returns a fake principal on AS timeout.
- `Mono.error` is never silently turned into an authenticated success.
- Zero blocking `RestTemplate` calls on the event loop when architecture requires non-blocking I/O.
- Cancellation does not write responses after commit.
- Reactive `SecurityContext` is never shared across subscribers.
- Backpressure/timeouts do not hang requests indefinitely.
- Identical Bearer `WWW-Authenticate` and Problem Details contracts across reactive APIs.

**Passing a Servlet test does not prove the reactive filter chain preserves error handling.**

## 46. DPoP/mTLS-Bound Tokens Have Distinct Errors

With DPoP (RFC 9449), the RS may receive:

```http
GET /api/orders/A-101 HTTP/1.1
Authorization: DPoP <opaque-bound-token>
DPoP: <signed-proof-jwt>
```

Besides active status, the RS must verify the proof:

- Signature/key thumbprint matches `cnf.jkt`.
- `htm`, `htu`, `ath` match the request/access token.
- `jti`, `iat`, nonce/replay checks per profile.
- Bad/missing proof → reject; never fabricate `insufficient_scope` as the reason.
- DPoP nonce challenges/errors like `use_dpop_nonce` when required by profile, without allowing unbounded client retries.
- Never log raw signed proofs or private key material.

With mTLS-bound tokens (RFC 8705):

- Current peer certificate must match `cnf.x5t#S256`.
- Test wrong/missing certificates are rejected even if introspection caches `active:true`.
- TLS-terminating gateways need a trust contract and protection against spoofed client-cert headers.

**Do not apply one Bearer-only response template across every sender-constrained profile**; test the exact protocol your project supports.

## 47. Testing Privacy for Error Logs, Bodies, and Metrics

Use synthetic sentinels:

```text
rawToken = "it-secret-token-DO-NOT-LOG-12345"
asSecret = "it-basic-secret-DO-NOT-LOG-67890"
email = "sensitive-fixture@example.test"
```

After executing error cases:

1. Capture structured application logs and the AS stub request journal in a bounded test environment.
2. Inspect **public response headers/bodies** and logs with a sanitizer check.
3. Assert raw tokens/secrets/emails **appear nowhere in unauthorized channels**.
4. Assert `trace_id` is valid and free of credentials.
5. Assert metric tags **exclude token/sub/email**.
6. Verify exception logging never prints full `Authorization` headers or form bodies.
7. Check gateway/APM access logs and error-reporting middleware.
8. Do not retain introspection request bodies longer than test/privacy requirements allow.

Note: **the AS stub in tests needs to see the token to verify requests**; asserting zero raw tokens in public logs does not mean the AS HTTP request body lacks the token. Distinguish **legitimate credential channels** from **disallowed telemetry channels**.

## 48. OpenAPI Contract for an Error Response

An OpenAPI snippet illustrating schemas and headers:

```yaml
components:
  schemas:
    AuthProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
          format: int32
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        trace_id:
          type: string

  responses:
    MissingOrInvalidBearer:
      description: Bearer authentication required or invalid token
      headers:
        WWW-Authenticate:
          description: Bearer challenge per RFC 6750
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/AuthProblem'

    InsufficientScope:
      description: Valid principal lacks required permission
      headers:
        WWW-Authenticate:
          description: Bearer insufficient_scope when appropriate
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/AuthProblem'

    IntrospectionUnavailable:
      description: Resource server cannot currently verify token
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/AuthProblem'
```

In this snippet, `$ref` is a local OpenAPI reference. This is **not a complete OpenAPI spec**; define per-endpoint response statuses, security scheme `type: http, scheme: bearer`, and versioning.

A crucial point: `401` Bearer challenges remain required by RFC 6750 **even when no body is returned**. If the API supports legacy clients, test content negotiation with varying `Accept` headers and avoid unannounced breaking changes.

## 49. Parameterized Tests to Keep Status/Header/Body Consistent

Instead of copy-pasting code for dozens of tokens, build a contract table:

```text
testId | token scenario | AS behavior | HTTP method | expected public category
M01    | missing        | no AS call  | GET         | AUTH_REQUIRED
M02    | revoked        | active=false| GET         | AUTH_INVALID_TOKEN
M03    | read-only      | active=true | POST        | AUTH_INSUFFICIENT_SCOPE
M04    | AS caller bad   | AS 401      | GET         | AUTH_AS_UNAVAILABLE or configured 5xx
M05    | AS timeout      | delayed    | GET         | AUTH_AS_UNAVAILABLE or configured 5xx
```

A test helper can validate Problem Details:

```java
static void assertProblemBody(
        MockMvc mvc,
        RequestBuilder request,
        int expectedStatus,
        String expectedCode) throws Exception {

    mvc.perform(request)
        .andExpect(status().is(expectedStatus))
        .andExpect(content()
            .contentTypeCompatibleWith("application/problem+json"))
        .andExpect(jsonPath("$.status").value(expectedStatus))
        .andExpect(jsonPath("$.code").value(expectedCode));
}
```

This is a **helper for APIs with custom Problem Details bodies**; use overloads/Matchers compatible with your project's Spring MVC Test version. It does **not** verify `WWW-Authenticate`; add dedicated Bearer error code assertions and test bodyless challenge-only endpoints if any exist.

Do not mandate expected `AUTH_AS_UNAVAILABLE` for AS 401 unless your implementation already includes the classifier/response writer; establish the contract first and ensure alignment.

## 50. Test Isolation: Avoiding Overlapping WireMock Stubs

Tests can become **flaky or false-positive** when sharing an AS mock server's fixtures:

```text
Test A installs generic POST /introspect -> active:true.
Test B installs POST /introspect for revoked token -> active:false.
Test A's generic stub matches before B's specific stub.
Test B sometimes gets active:true.
```

Safeguards:

- Reset stubs/request journals before every test (`as.resetAll()` if lifecycle fits).
- Prefer specific matchers for `token=...`, Basic caller, and exact URL.
- Avoid catch-all `active:true` stubs that match any token accidentally.
- If a fallback is needed, stub `active:false` or an error per profile with explicit priority.
- Never run parallel tests sharing a mutable WireMock instance unless ports/fixtures are partitioned or execution stays serialized.
- Never allow Spring test context caching to hold beans pointing to a stopped AS server.
- Verify introspection call counts per token (accounting for retries/custom caching).
- Use unique synthetic tokens for fault scenarios.
- Shut down/restart timers, Redis caches, and background workers between tests where necessary.
- Always prove the test scenario **genuinely triggered** the intended AS stub.

A test getting `status=401` without hitting the AS stub may simply mean an unprotected route, wrong filter chain, missing `Authorization` header, or another error filter. Provenance verification is mandatory for critical security cases.

## 51. Avoiding Brittle Assertions Tied to Messages and Framework Versions

Do not assert:

```java
.andExpect(content().string(
  "{\"error\":\"Provided token isn't active\"}"))
```

Reasons:

- Spring Security changes exception wording.
- Gateways alter JSON indentation.
- Localization/`Accept-Language` varies `detail`.
- The AS intentionally hides invalid-token specifics.
- Problem Details extensions may expand without breaking schema.
- Minor framework upgrades can change whitespace or field ordering.

Assert instead:

- Accurate HTTP status.
- Valid `WWW-Authenticate`, accurate Bearer error code.
- Stable JSON `status/type/code` schema fields.
- Zero raw tokens/PII/stack traces.
- Zero private data/side effects.
- Exact AS observations and request counts.
- Correct client recovery behavior.

Checking `title/detail` minimally per privacy policy is fine, but never couple tests to library stack traces or verbatim exception messages.

## 52. Matrix of 80 Error-Response Test Scenarios

| # | Scenario | Core outcome / assertion |
| --- | --- | --- |
| 1 | Missing Authorization header | 401, Bearer challenge, AS not called |
| 2 | Basic header on a Bearer-only API | Never treated as authenticated Bearer |
| 3 | Empty Bearer credential | Deny per resolver contract |
| 4 | Token containing control characters in header | Reject, zero CRLF/header injection |
| 5 | Oversized token exceeding limit | Deny with bounded resource usage |
| 6 | Multiple token transport methods | `invalid_request` per RFC/resolver |
| 7 | Bearer header + query token | Never allow ambiguous token acceptance |
| 8 | Bearer header + form token | Never accept multiple methods |
| 9 | Unknown token, AS HTTP 200 inactive | 401 `invalid_token` |
| 10 | Revoked token, AS HTTP 200 inactive | 401 `invalid_token` |
| 11 | Expired token, AS inactive | 401 `invalid_token` |
| 12 | AS HTTP 200 `active:false` | Token rejected; not AS outage |
| 13 | AS HTTP 200 `active:true` | Continue authorization |
| 14 | AS response missing `active` | Fail closed, contract/protocol policy |
| 15 | AS string `active:"true"` | Enforce strictness policy, understand parser coercion |
| 16 | AS numeric `active:1` | Fail closed/schema policy |
| 17 | AS malformed JSON | No principal, classify protocol failure |
| 18 | AS empty body | No principal |
| 19 | AS truncated HTTP body | No principal |
| 20 | AS 401 wrong RS Basic secret | No principal, zero user-token invalidation assertions |
| 21 | AS 403 caller forbidden | No principal; upstream caller policy category |
| 22 | AS 429 rate limit | Bounded retries, no principal from error |
| 23 | AS 500 | Fail closed; app public error contract |
| 24 | AS 502/503/504 | Fail closed; dependency category |
| 25 | AS connection refused | Fail closed; bounded latency |
| 26 | AS read timeout | Fail closed; bounded latency |
| 27 | AS connect timeout | Fail closed; bounded latency |
| 28 | AS TLS trust failure | No TLS bypass, no principal |
| 29 | AS DNS lookup failure | No principal, safe public details |
| 30 | AS circuit breaker OPEN | No unverified principal |
| 31 | AS bulkhead full | No unverified principal |
| 32 | AS returns valid read token | GET may pass after domain ACL |
| 33 | Read token calls write endpoint | 403 insufficient_scope / zero side effects |
| 34 | Token scope capitalization differs | No accidental extra scope |
| 35 | Token holds valid scope yet wrong audience | Deny wrong recipient |
| 36 | Token holds valid audience yet wrong issuer | Deny per issuer trust policy |
| 37 | Missing audience when required | Deny, verify custom validator wired |
| 38 | Wrong type for `aud` | Deny/schema contract |
| 39 | Wrong type for `scope` | Never escalate privileges |
| 40 | Wrong type/ms confusion for `exp` | Reject/validate; never over-cache |
| 41 | Positive cache entry past hard `exp` | Never reuse past exp |
| 42 | Cache hit repeated every second | Zero sliding TTL extension |
| 43 | Cache expired, AS unavailable | Fail closed |
| 44 | Cache fresh yet AS unavailable | Approved reuse only within freshness budget |
| 45 | Revoke event arrives within cache TTL | Deny within revoke visibility SLO |
| 46 | Old active response races after revocation | Fence stops cache resurrection |
| 47 | Negative cache AS caller A vs caller B | Zero cross-context false responses |
| 48 | Orders token sent to Billing | Deny, never reuse cross-RS projections |
| 49 | Tenant-A token sent to tenant-B | Zero cross-tenant data |
| 50 | Valid token lacks current membership | Domain authorization denial |
| 51 | Valid scope yet wrong owner | Domain 403/404 policy |
| 52 | Valid machine token hits user-only route | Principal-kind rule denial |
| 53 | CSRF failure produces 403 | Tests never mislabel as insufficient_scope |
| 54 | CORS/preflight mismatch | Tests distinguish CORS from OAuth auth |
| 55 | Invalid business JSON | 400/422 domain error, not Bearer invalid_request |
| 56 | Missing token through rewriting gateway | Challenge preserved in public response |
| 57 | Gateway turns 401 into 302 login HTML | Fails machine-API contract |
| 58 | Gateway turns 401/403 into HTTP 200 | Fails HTTP semantics |
| 59 | Gateway drops `WWW-Authenticate` | Fails RFC6750 contract |
| 60 | AS Basic challenge leaked externally | Fails; must never leak AS auth challenges |
| 61 | 401 body has `status=200` | Fails RFC9457 consistency |
| 62 | 503 body has `status=401` | Fails RFC9457 consistency |
| 63 | 401 invalid_token omits Bearer error in configured contract | Fails contract |
| 64 | 403 insufficient_scope has unrelated body code | Fails taxonomy |
| 65 | Error body contains raw token | Fails privacy/redaction |
| 66 | Error body contains AS secret/internal host | Fails privacy/security |
| 67 | Error body leaks subject/email/tenant reason | Enforce disclosure policy |
| 68 | `instance` echoes secret URL query | Fails privacy |
| 69 | Header `error_description` contains CRLF | Prevent response splitting |
| 70 | Duplicate/invalid Bearer challenge parameters | Fails parser compliance |
| 71 | AS outage triggers SDK refresh loop | Fails client recovery contract |
| 72 | 403 insufficient_scope triggers repeated same-grant refreshes | Fails client recovery contract |
| 73 | Payment POST retried after 503 without idempotency | Fails operation-safety contract |
| 74 | AS 429 triggers unbounded retries | Fails retry budget |
| 75 | Shared WireMock catch-all falsely matches case | Detect stub match/provenance |
| 76 | Concurrent same token/different RS contexts | Zero cross-context success |
| 77 | DPoP-bound cached token lacks valid proof | Deny sender binding |
| 78 | mTLS-bound token presented with wrong cert | Deny |
| 79 | Parallel A/B requests reuse mutable SecurityContext | Fails isolation test |
| 80 | Fully authorized active token and resource | Expected 2xx, zero false denials |

**Using the matrix:** pick critical rows (1, 9–13, 20, 22–28, 32–36, 41–46, 48–51, 56–64, 65–74) as release-gating contract tests. Performance/chaos/concurrency rows can run periodically at scale. **Never delete negative tests because they slow CI down**; move them to a gated pipeline that must pass before production changes.

## 53. Acceptance Criteria and CI Gates

A CI report might show:

```text
Unit category mapping:              PASS
Bearer WWW-Authenticate contract:  PASS
Introspection 200 inactive:         PASS
Introspection 401 caller credentials: PASS
AS timeout fail-closed:            PASS
Scope and tenant denial:           PASS
Problem Details schema:            PASS
Gateway public response:           PASS
Privacy (no token/secret leak):    PASS
Client recovery budget:            PASS
```

Suggested gates:

- **MUST PASS:** invalid token, missing token, wrong audience, insufficient scope, owner/tenant ACL, AS outage fail closed, privacy redaction.
- **MUST PASS if enabled:** published error body schema and custom 503 mapping.
- **MUST PASS if enabled:** cache `exp`/revocation behavior when deployment uses caching.
- **MUST PASS if enabled:** DPoP/mTLS proof checks when sender-constrained tokens are enabled.
- **PERIODIC:** chaos, multi-replica AS and Redis failures, load/retry storms, gateway failover.

Never rely solely on the number of passing tests. Prove **tests fail when guards are removed** using mutations/negative controls.

## 54. Case Study: An AS Outage Incident Treated as Token Expired

A system has an Orders API and an SPA:

```text
09:00:00 SPA has valid opaque token T.
09:00:10 AS introspection service begins returning 503.
09:00:11 Orders converts any introspection exception to invalid_token.
09:00:11 SPA receives HTTP 401 Bearer invalid_token.
09:00:11 SPA refreshes token repeatedly, increasing AS traffic.
09:00:12 SPA logs out user despite T not known to be revoked.
```

**Turning the incident into a test suite:**

1. HTTP AS stub returns `200 active:true` for T proving the happy path.
2. Switch AS stub to `503` for T.
3. Assert RS sends no `200` protected data and creates no principal.
4. Assert internal reason is `AS_UNAVAILABLE`, not `TOKEN_REJECTED`.
5. If a custom `503` mapper exists, assert HTTP 503 + Problem Details code.
6. Assert RS never forwards AS bodies carrying secrets/internal service details.
7. Fake SPA client receives the response and **does not refresh the token** on dependency 503.
8. Inject 50 concurrent requests and measure bounded retries/AS QPS.
9. When the AS recovers while T remains active, GET Orders succeeds without needing a new token if T has not expired.
10. In a separate test, return `active:false` to verify `401 invalid_token` and new token reacquisition trigger properly.

Key takeaway: **AS unavailability is not proof that a Bearer token expired.** A test mocking only `BadOpaqueTokenException` fails to reproduce an incident caused by upstream HTTP 503.

## 55. Practical Checklist Before Declaring “Error Responses Tested”

### Standards, Statuses, and Headers

- [ ] Use RFC 6750 as the oracle for Bearer challenges.
- [ ] Missing credentials → 401 and `WWW-Authenticate: Bearer`.
- [ ] `active:false` → unusable token, not an AS outage.
- [ ] Malformed Bearer requests → `invalid_request` per resolver policy.
- [ ] Valid token missing scope → 403 from the right source; never fooled by a CSRF test.
- [ ] AS caller HTTP 401 never lazily mapped to user invalid token.
- [ ] AS 429/5xx/timeouts create no principal.
- [ ] AS Basic challenge never forwarded to external clients.
- [ ] `WWW-Authenticate` stays present alongside JSON bodies.
- [ ] Header values resist CRLF and token disclosure.

### Data, Bodies, and Domain

- [ ] When using RFC 9457, `Content-Type: application/problem+json` matches.
- [ ] Body `status` matches actual HTTP status.
- [ ] `type`/`code` are stable; clients do not parse `detail`.
- [ ] Zero raw bearer tokens, AS secrets, sub/emails, or private tenant data in responses.
- [ ] `trace_id`/`instance` are safe and never reflect query secrets.
- [ ] Denied requests never access protected data or produce side effects.
- [ ] Tenant, owner, principal-kind, and audience checks are never bypassed.
- [ ] 404 conceal-existence policy is tested with the right denial source.
- [ ] Response/cache `Cache-Control` prevents cross-client leakage.

### Spring Security and AS HTTP

- [ ] `opaqueToken()` tests are reserved solely for principal/authorization simulation.
- [ ] Raw Bearer headers + AS stubs test real HTTP introspection.
- [ ] Verify AS POST form-urlencoded body and exact Basic caller credentials.
- [ ] Spring Boot properties/custom `OpaqueTokenIntrospector` beans are wired properly.
- [ ] `BearerTokenAuthenticationEntryPoint`/`BearerTokenAccessDeniedHandler` configs are not broken unintentionally.
- [ ] `@ControllerAdvice` is not relied on exclusively for filter-level errors.
- [ ] If wanting 503 for AS outages, implement and test the real mapping.
- [ ] Servlet/WebFlux test stacks match the application runtime.
- [ ] Tests reset WireMock stubs, request journals, and local caches.
- [ ] Positive tests prove the route exists and actually ALLOWS when authorized.

### Cache, Gateway, Client, and SRE

- [ ] `exp`/TTL/revocation budgets are tested if caching is enabled.
- [ ] Caches across multiple RSs/issuers/tenants never mix projections.
- [ ] AS outage + expired cache = fail closed.
- [ ] Public gateway responses preserve statuses, challenges, and bodies.
- [ ] Clients do not erroneously refresh/log out while AS is down.
- [ ] Retries have budgets, idempotency, and never amplify AS load.
- [ ] DPoP/mTLS proofs are verified per request if profiles are enabled.
- [ ] Logs/metrics/traces never leak secrets/PII.
- [ ] Dashboards separate `invalid_token`, `insufficient_scope`, and `as_unavailable`.
- [ ] Chaos/load/multi-replica tests are scheduled with rollback plans.

## 56. Self-Check Questions

**1. Is testing HTTP `401` enough to prove opaque token revocation?**  
No. You need a real/stubbed AS returning `active:false`, verifying HTTP introspection ran and zero protected data was accessed.

**2. Does Spring Security Test's `with(opaqueToken())` call the AS?**  
No. It injects a fake `BearerTokenAuthentication` to test authorization/controllers.

**3. Is AS HTTP 200 `active:false` an AS error or a token rejection?**  
It is a valid introspection response; the token is unusable for that caller.

**4. Does AS HTTP 401 from a wrong RS Basic secret mean the user token expired?**  
No. That is an upstream caller authentication failure.

**5. Which HTTP status does RFC 6750 recommend for `invalid_token`?**  
401, with a protocol-compliant Bearer challenge.

**6. When do you use `403 insufficient_scope`?**  
When a bearer token authenticates validly yet lacks privileges for the requested resource/action.

**7. Why can a `403` test produce a false positive?**  
A CSRF/WAF/fallback rule may return 403 before the scope/ACL guard ever executes.

**8. Does RFC 9457 allow `status` in JSON to differ from the HTTP status line?**  
No. Generators must use the exact HTTP status code when including `status`.

**9. When the AS times out, can we assume Spring returns 503 by default?**  
No. It depends on release/exception mapping; custom policy and integration tests are required if 503 is desired.

**10. Why is testing `WWW-Authenticate` important?**  
It is the Bearer HTTP challenge, which custom error bodies or gateways can accidentally strip.

**11. Which test verifies the Basic credentials used by the RS to call introspection?**  
An HTTP AS stub/WireMock checking the request's `Authorization: Basic` header and `token` form field.

**12. What should be tested when the AS returns `active:"true"`?**  
Strict vs compatibility schema policy; recognize some Spring versions coerce strings into Boolean rather than rejecting strictly by default.

**13. How must Orders handle an active token whose audience is Billing?**  
Orders must deny per audience policy regardless of AS `active:true`.

**14. Can a cache hit skip tenant/owner checks?**  
No. Cached token state never replaces domain-layer permission checks.

**15. What must be done when promoting a Redis L2 entry into an L1 cache?**  
Preserve absolute expiry and trust namespaces; never reset TTL or mix RS/tenants.

**16. Must an AS 429 always be forwarded as a public 429?**  
No. AS caller rate limits differ from RS client quotas; follow the dependency error contract.

**17. Why should you not automatically retry `POST` after `503`?**  
It can duplicate side effects; idempotency keys, deadlines, and retry budgets are required.

**18. Why are gateway E2E tests needed beyond MockMvc?**  
Gateways can rewrite statuses, strip `WWW-Authenticate`, or expose upstream errors.

**19. How do you prove a test checks the real security source?**  
Verify AS stub matches/request counts, filter/handler provenance, and mutation/negative controls—not just status codes.

**20. What is the core rule when testing opaque-token error responses?**  
**Verify the right failure source, status, Bearer challenge, body, privacy, and absence of protected side effects; AS unavailability must fail closed without blindly claiming the token is invalid.**

## 57. References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): token transport, `WWW-Authenticate`, error codes.
- [RFC 6750 `3 — WWW-Authenticate](https://www.rfc-editor.org/rfc/rfc6750.html#section-3): syntax and challenge parameters.
- [RFC 6750 `3.1 — Error Codes](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1): `invalid_request`, `invalid_token`, `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, caller authorization, caching, privacy.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): HTTP 200 `active:false`.
- [RFC 7662 `2.3 — Error Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.3): AS HTTP 401 caller credential error.
- [RFC 7662 `4 — Cache and Expiry](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): stale/revocation tradeoff, never cache past `exp`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): machine-readable response bodies and public disclosure.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): 400/401/403/404/429/503 and `Retry-After`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): issuer/audience restrictions and token theft.
- [RFC 9449 — Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449.html): DPoP proof/nonce/replay errors.
- [RFC 8705 — OAuth mTLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [Spring Security — Servlet Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): default introspector, scope authorities, and custom wiring.
- [Spring Security — Testing OAuth2 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, principal/authority stubs.
- [Spring Security — BearerTokenAuthenticationEntryPoint](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html): `WWW-Authenticate` generation.
- [Spring Security — BearerTokenAccessDeniedHandler](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html): `insufficient_scope` behavior.
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail` and `ResponseEntityExceptionHandler`.
- [WireMock — Stubbing](https://wiremock.org/docs/stubbing/): HTTP fault/response stubs and request matching.
- [WireMock — Verifying](https://wiremock.org/docs/verifying/): verifying AS calls, headers, form body.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): parameterized tests and lifecycle.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authentication, failure handling.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, least privilege.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): credential/PII redaction.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): domain tenant/owner checks.

> **Remember:** Testing opaque token error responses **is not merely asserting `401`/`403`**. You must produce realistic AS behavior with HTTP stubs, go through the **real Bearer filter**, verify `WWW-Authenticate` per RFC 6750, distinguish RFC 7662 `200 active:false` from AS introspection caller `401` and from timeouts/`503`, check scope/audience/tenant/owner after the token is active, keep RFC 9457 Problem Details accurate if used, and test **zero protected data/side effects** on denial. `with(opaqueToken())` only simulates principals without proving introspection. When the AS fails, the RS must **fail closed**, yet public 503 is an implemented and tested policy; never fabricate invalid tokens causing pointless client refreshes. Test thoroughly across gateway, caching, multi-RS, and SDKs using synthetic fixtures, and never allow raw tokens/PII to appear in errors or logs. **A trustworthy test suite must fail if any required protection layer is removed.**

