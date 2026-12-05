# Testing Expired Tokens

An access token should only be accepted **within the time window and authorization scope permitted by the Authorization Server (AS)**. With an **opaque access token**, the Resource Server (RS) usually cannot read the expiration date directly from the token string. It sends the token to the **introspection endpoint** per RFC 7662 so the AS confirms `active` and returns metadata such as `exp`, `scope`, and `aud` if provided by the AS. If testing only proves “a valid token causes the API to return 200”, a bug at the **expiration boundary**, **cache**, **clock skew**, **AS failure**, or **claims converter** can still allow an expired token to be used to read/write data.

The lesson **“Testing Expired Tokens”** belongs to the chapter **“Testing opaque token”** of the module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. The module explains opaque access tokens in OAuth 2.0, compares them with JWTs, and covers token verification via introspection as well as scope, audience, expiration, revocation, caching, and fault-tolerance policies. This lesson focuses on a **repeatable expiration testing strategy**, from time-determination algorithms, HTTP introspection, and Spring Security to caching, distributed behavior, and operation when the AS encounters errors.

> **Testing invariant:** When a token has expired according to a trusted policy, **an authenticated principal must not be created and no protected action may be executed**. When the AS cannot provide a fresh result due to HTTP 429/5xx/timeout, **the token must also not be assumed active**. A passing attempt using `MockMvc opaqueToken()` does not prove that an expired token was rejected by the AS.

**Technology scope:** Examples follow **Spring Boot 3.x / Spring Security 6.5+**, Java 17, and JUnit 5 with a Servlet Resource Server. Some APIs change in Spring Security 7/Boot 4 or WebFlux; verify against the actual BOM and version documentation before use. `example.test`, tokens `AT_TEST_*`, and timestamps in 2030 are illustrative data, **not production secrets/tokens**. TTL, skew, and retry numbers are explicitly noted as policy assumptions, not mandatory OAuth lifetimes.

## 1. Which components of expiration must be tested?

Testing expired tokens is not just comparing a single timestamp. Multiple layers contribute to the decision:

| Layer | Who decides? | Test question |
|---|---|---|
| **Token issuance** | AS/token endpoint | Are `expires_in` and `exp`/lifetime calculated accurately upon issuance? |
| **Token/grant store** | AS and datastore | Does the token transition to inactive at the right time; do disabled grant/client/user states take effect? |
| **Introspection endpoint** | AS per RFC 7662 | Does an expired token return `active:false`? |
| **HTTP introspection client** | RS | Does it distinguish `200 active:false` from AS HTTP errors? |
| **Principal/claims mapping** | Spring Security/RS | Is `exp` parsed with the right type/units; is `active:true` contradicting expiry rejected per contract? |
| **Authentication filter** | RS | Is an expired AT blocked **before the controller**? |
| **Authorization** | RS | Even with valid scope/audience, does an expired AT fail to execute the operation? |
| **Positive cache** | RS/cache | Does the cache avoid holding `active:true` past `exp` or approved TTL? |
| **Client refresh/retry** | OAuth client | Does the client request a new AT instead of endlessly retrying the old AT? |
| **Multi-instance/region** | AS + RS | Can clock/replica lag/invalidation cause an expired token to be accepted on another node? |

A test can PASS at the AS layer yet FAIL at the RS layer because **the RS uses a stale principal cache**; or PASS in a custom unit test yet FAIL in real HTTP because **the Spring Security filter chain does not invoke the custom introspector**. Therefore, **multiple complementary test layers** are needed rather than relying on a single assertion.

## 2. Expiration terminology to distinguish

| Term | Meaning | Common mistake |
|---|---|---|
| **`expires_in`** | Relative remaining lifetime (in seconds) described in an OAuth token response | Confusing with an epoch timestamp |
| **`exp`** | Absolute expiration timestamp, usually Unix epoch seconds in introspection metadata | Confusing seconds with milliseconds |
| **`iat`** | Token issuance timestamp | Assuming a token is still valid just because `iat` is recent |
| **`nbf`** | Not-before in profiles that support it | Confusing not-yet-valid with expired |
| **`active`** | AS confirms the token is currently active per RFC 7662 and caller policy | Thinking HTTP 200 equates to active |
| **`revoked`** | State of being revoked before expiration | Thinking a token only becomes invalid once `exp` passes |
| **`access token`** | Credential used to call the Resource Server | Presenting a refresh token/ID token to the API |
| **`refresh token`** | Credential used with the token endpoint to request a new token | Thinking a live RT revives an old AT |
| **`cache TTL`** | Duration the RS reuses verified metadata without querying the AS | Letting cache TTL exceed expiration or revoke freshness |
| **`clock skew`** | Time offset between systems | Adding unbounded leeway that stretches AT lifetime |

### 2.1. `expires_in` is relative, `exp` is absolute

For example, the token endpoint returns:

```json
{
  "access_token": "AT_TEST_NEW",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders:read"
}
```

`expires_in:300` means roughly **300 seconds of lifetime** per the issuance contract, not Unix timestamp `300`. Meanwhile, introspection metadata may return:

```json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "iat": 1893456000,
  "exp": 1893456300
}
```

Here `exp - iat = 300` seconds. This is an example of a **token issued right at `iat`**. In systems with network latency/clock drift or differing refresh/access-token policies, clients should not build their own source of truth as `iat + expires_in` from one separate response and apply it to all other tokens.

### 2.2. Timestamp checking formula

With a **strict expiration** policy and a trusted time source:

```text
token được coi là còn trong thời hạn khi:
    now < exp

token hết hạn khi:
    now >= exp
```

**At the exact instant `now == exp`, the token is expired**. If an organization defines clock-skew leeway at a specific layer, its impact on security freshness must be documented and tested separately; **do not let leeway accidentally extend caching past `exp`**.

## 3. Verification flow of an expired opaque access token

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Orders Resource Server
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    participant T as Token Store
    C->>R: GET /api/orders/123 Bearer AT1
    R->>I: introspect(AT1)
    I->>A: POST /introspect token=AT1 + RS credential
    A->>T: Check token status, exp, grant, client
    T-->>A: exp <= AS current time
    A-->>I: HTTP 200 {"active":false}
    I--xR: Invalid token; no verified principal
    R-->>C: 401 Unauthorized / Bearer invalid_token
```

HTTP 401 in the example is **the Resource Server's response to the API-calling client**, not an HTTP 401 from AS introspection. The AS can return **HTTP 200 `active:false`** per RFC 7662; the RS issues the bearer error for the API request per RFC 6750.

### 3.1. Do not confuse three types of 401

| Origin | HTTP status / payload | Meaning |
|---|---|---|
| **AS introspection** | `200 {"active":false}` | AS concludes the token is inactive / caller is not allowed to know |
| **AS introspection** | HTTP `401` | **RS caller credential** failed authentication; no token verdict yet |
| **Resource Server API** | HTTP `401` + Bearer `invalid_token` | API rejects the presented access token |

**Do not catch an AS HTTP 401 and conclude that the user's AT has expired.** If an RS secret is wrong, all users could receive invalid token errors and clients could trigger a refresh/relogin storm.

## 4. RFC 7662: `active` and `exp`

RFC 7662 defines `active` as a **required property** of an introspection response, of type **JSON boolean**. `exp` is **optional metadata** indicating when the token expires as a Unix timestamp, if provided by the AS.

### 4.1. Unexpired token

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "storefront-client",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "exp": 1893456300
}
```

The RS continues checking `aud`/scope/object. `active:true` alone does not mean the token works across every API/tenant.

### 4.2. Expired token

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

For inactive tokens, RFC 7662 recommends **returning no claims other than `active:false`** to avoid leaking metadata. Do not rely on `exp`/`sub` in an inactive response for authorization, audit identity, or measuring lifetime.

### 4.3. Conditions to check besides expiration

The AS may consider a token inactive when:

- The token is expired per policy.
- The token was revoked, or the grant/user/client was disabled.
- The token does not exist or has an invalid format/type.
- The AS caller lacks permission to introspect that specific token.

**`active:false` does not necessarily tell the RS the exact reason—whether “expired” or “revoked”**. Tests need to know how the fixture/token store was set up; do not infer the cause solely from the response.

### 4.4. AS returns `active:true` yet `exp` is in the past?

This is a **contract inconsistency** or system bug that must be tested and investigated. An AS enforcing strict expiration policy should not return active for an expired AT. At the RS, for a **profile requiring `exp`**, a fail-closed guard can block self-contradictory metadata. Do not rewrite `exp` to “now + 300” to continue.

**Spring Security by default focuses on `active` in the introspection response** and maps claims into the principal; **do not assume the framework always checks `exp` a second time against its own clock** for every custom response. Test real HTTP on your actual version and configure an explicit guard if the contract requires it.

## 5. Timeline table: testing right before, at, and after expiration

Suppose the AS issues a token with:

```text
issued_at = 2030-01-01T00:00:00Z
exp       = 2030-01-01T00:05:00Z
```

| Test time (UTC) | Relative to `exp` | Strict policy expectation |
|---|---:|---|
| 00:00:00 | -300 s | Not expired if not revoked / before nbf |
| 00:04:58 | -2 s | Valid |
| 00:04:59.999999999 | -1 ns | Valid |
| **00:05:00.000000000** | **0 ns** | **Expired** |
| 00:05:00.000000001 | +1 ns | Expired |
| 00:05:01 | +1 s | Expired |
| 00:15:00 | +10 minutes | Expired |

**The most valuable point to test is `now == exp`.** A comparison bug using `now > exp` instead of `now >= exp` can let a token survive right on the boundary. In caches, wrong comparisons often allow active data to be served for an extra cycle.

### 5.1. Do not choose `Thread.sleep(300000)`

Do not create a 5-minute TTL token and wait a real 5 minutes in a unit test. Such tests are slow, flaky when the CI scheduler is delayed, and fail to pinpoint the exact boundary. Use:

1. **`Clock.fixed` or a test-controllable clock** for parser/AS logic you own.
2. **Mock AS HTTP responses** returning `active:false` for the expired scenario when testing the RS.
3. **A fake monotonic ticker** for TTL/cache/admission tests.
4. **A controllable AS test clock** or fixture expiry offset if integration-testing the AS itself.

If the AS is an external provider whose clock you cannot control, conformance testing should use a **short-lived test credential in an authorized test environment**, avoiding pretending that `Clock.fixed` at the RS makes the AS change its time.

### 5.2. Boundary at second precision

`exp` is usually represented as integer epoch seconds. If a token expires at `00:05:00Z`, do not round `00:04:59.999Z` up to `00:05:00` before comparing. In some systems, the time source has only millisecond resolution; test **according to the real precision of the implementation**, rather than expecting an HTTP provider to prove nanosecond behavior when it only stores seconds.

## 6. Required test categories

| Test group | Target | What can be concluded |
|---|---|---|
| **AS unit** | Token store/expiry evaluation function | `exp` algorithm and state transitions are accurate at the boundary |
| **RS unit** | Custom expiration guard/principal mapping | `Instant`/epoch parsing and rejection work per injected clock |
| **HTTP AS contract** | `POST /introspect` | `active:false` after exp; wrong caller/invalid token differ |
| **RS integration** | Real security filter + stub AS | Expired credential does not reach controller; 401/challenge right |
| **Cache tests** | Positive cache/negative cache | No stale serving; TTL capped by `exp`; invalidation |
| **Fault injection** | Timeout, 429, 5xx, TLS failure | No fail-open; dependency errors classified |
| **Concurrency/distributed** | Multi-thread, multi-pod/AS replica | No stale acceptance race at expiry |
| **End-to-end test** | OAuth client ↔ AS ↔ API | Client refreshes and retries with new AT for the right resource |
| **Security regression** | Wrong scope/aud/tenant/PoP | Not accepted merely because exp is in the future |

A project does not necessarily need hundreds of separate test cases; yet it needs **each guarantee at the right layer** and at least one integration test passing through the **real filter chain**.

## 7. Defining fixtures and the “source-of-truth clock”

A standard fixture for tests:

```yaml
test_token:
  token_alias: AT_TEST_2030
  issuer: https://auth.example.test
  audience: https://api.example.test/orders
  scope: orders:read
  subject: user-123
  issued_at: 2030-01-01T00:00:00Z
  expires_at: 2030-01-01T00:05:00Z
  state: ACTIVE
```

This is a **test fixture**, not a mandatory AS YAML schema. `token_alias` is a non-sensitive fixture name; raw bearer strings should not be placed in logs.

### 7.1. Which clocks should a test control?

- **AS clock:** decides whether an `ACTIVE` token store entry is still valid against `expires_at` and business policies.
- **RS policy clock:** checks `exp` when the RS has an explicit expiration guard.
- **Cache monotonic ticker:** measures elapsed TTL; do not confuse wall clock/NTP time with elapsed duration.
- **Client clock:** coordinates proactive refresh before expiry if the client does so, yet **does not grant access**.

Each component has its own time source in production. Tests using the same `Clock.fixed` can verify component logic, **not real clock skew in a cluster**; that requires separate offset/chaos tests.

### 7.2. Synchronizing UTC and epoch seconds

A token `exp=1893456300` is Unix epoch seconds, not:

- A local timezone string `2030-01-01 07:05`.
- Epoch milliseconds `1893456300000`.
- Minutes since issuance.
- The `expires_in` value from the token endpoint.

Use `Instant` (UTC timeline) for comparisons; format into the user's timezone **only for display**, never making expiration logic depend on DST, locale, or server timezone.

## 8. Testing expiration with early-revoked tokens

```text
t0  AS issues AT1, exp=t0+10min
t1  AS revokes AT1 at t0+2min
t2  RS introspects AT1 at t0+3min
```

Expect `active:false` at t2 even though `exp > now`. This is **not expired-by-time**, yet must be tested because buggy logic often reads:

```java
boolean active = token.getExpiresAt().isAfter(clock.instant());
```

That snippet **ignores revoked status, disabled grant, disabled client, token type, and caller authorization**. AS tests must combine:

```text
active =
    token_exists
    AND token_state == ACTIVE
    AND now < exp
    AND grant_client_subject_policy_allows
    AND introspection_caller_is_authorized
```

The pseudocode above is an **example policy model**; RFC 7662 does not require the AS to use those exact tables/conditions. Expiration tests must prove the **right state cause from the fixture**, rather than inferring it from `active:false` alone.

## 9. When `exp` is missing?

In RFC 7662, `exp` is an **optional** claim. The AS may return `active:true` without `exp`. There are two valid options depending on the contract:

| Profile | RS policy | How to test |
|---|---|---|
| **AS-driven `active`**, `exp` not required | Relies on AS to decide lifetime; cache is not infinite and uses its own TTL design | HTTP test confirms `active:true` without `exp` is handled per policy; cannot prove expiry at RS alone |
| **Strict RS profile** requiring `exp` | Rejects responses missing/invalid `exp` | Unit + HTTP tests verify missing field is rejected |

**Do not say “every RFC 7662 response missing `exp` is invalid”**. That is a **policy decision stricter than the standard**. If a system uses a strict profile, it must align with the AS/clients and document it in the contract before implementation.

### 9.1. Inputs that can break the parser

```json
{"active":true,"exp":"1893456300"}
```

```json
{"active":true,"exp":1893456300000}
```

```json
{"active":true,"exp":null}
```

```json
{"active":"true","exp":1893456300}
```

A permissive parser that coerces strings to numbers, treats milliseconds as seconds, or coerces `"true"` to boolean can mask **contract drift** and even extend tokens by tens of thousands of years. Prefer **strict schema/types**; if supporting a legacy format, attach an approved version/adapter and test its limits separately rather than guessing units from string length.

## 10. Authentication error of an expired token per RFC 6750

When a Resource Server receives an expired bearer token and decides to reject it, RFC 6750 defines `invalid_token` for expired, revoked, malformed, or otherwise invalid tokens. An illustrative response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

`error_description` may be added per policy, yet **should not expose the token, subject, or sensitive timestamps**. HTTP 401 here is from the **RS to the OAuth client**, not an AS introspection HTTP 401. How Spring Security turns a specific exception into status/headers depends on filter/provider/entry point configuration; **you must test on the running stack**.

### 10.1. Expired token differs from insufficient scope

| Input | Decision | HTTP per Bearer convention |
|---|---|---|
| Expired AT | Failed valid authentication | Usually **401 `invalid_token`** |
| Active AT, right audience, missing `orders:write` | Authenticated, unauthorized | Usually **403 `insufficient_scope`** |
| Active AT, right scope/aud, wrong owner/tenant | Domain authorization denied | 403/404 per information-disclosure policy |
| AS HTTP 429/timeout | No verified verdict | Dependency error, **do not assign invalid_token just because AS is busy** |

Do not turn an AS outage into behavior that makes **every client refresh ATs and re-login**; it both hides the root cause and increases load on the AS.

## 11. Where does Spring Security handle an opaque AT?

In Spring Security Servlet Resource Server:

```mermaid
flowchart TD
    A[Authorization Bearer header] --> B[BearerTokenAuthenticationFilter]
    B --> C[OpaqueTokenAuthenticationProvider]
    C --> D[OpaqueTokenIntrospector]
    D --> AS[Trusted AS /introspect]
    AS --> F{active and accepted?}
    F -->|false| X[Authentication failed]
    F -->|true| G[OAuth2AuthenticatedPrincipal]
    G --> H[Optional strict expiration guard]
    H -->|exp <= now or invalid| X
    H -->|exp valid| I[BearerTokenAuthentication]
    I --> J[AuthorizationFilter / method security]
    J --> K[Controller / service layer]
```

Spring Security documentation describes the default steps:

1. The RS sends the token to the configured introspection endpoint along with **RS introspection caller credentials**.
2. The RS checks that the response has `active:true`.
3. Spring maps `scope` to `GrantedAuthority` with the `SCOPE_` prefix.
4. The principal is constructed as `OAuth2AuthenticatedPrincipal`, and the provider creates `BearerTokenAuthentication`.

**A custom `OpaqueTokenIntrospector` can replace the default behavior**; when replacing it, preserve the **trusted delegate** and expiration policy. Do not assume “Spring Security built-in” means every wrongly typed extension claim is automatically rejected.

### 11.1. Why test the expiration guard step separately?

A buggy AS might return:

```json
{
  "active": true,
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1893456000
}
```

If `now > 1893456000` yet the RS trusts `active:true` alone and has no profile requiring `exp`, the system risks **accepting an expired principal**. Under a strict profile, a decorator with an injectable `Clock` enables exact testing and fails closed on contradictory responses.

### 11.2. Do not check expiration from the token string

An opaque AT may be a random secret containing no claims. Do not do:

```java
// KHÔNG PHẢI introspection:
String[] fields = rawAccessToken.split("\\.");
String exp = fields[1];
```

Even if a token looks like a JWT, Spring Security `opaqueToken()` can still send it to the AS for introspection per configuration. The **source of validation is the AS contract**, not guessing format from the token input.

## 12. Java 17: strict expiration guard after introspection

Below is a **reference decorator** for the Orders Resource Server. Policy of the example:

- Every token must be verified first by the **trusted delegate**.
- `exp` is **mandatory per the Orders contract**, even though RFC 7662 marks it optional.
- `exp` accepts typed `Instant` or Unix epoch seconds of type `Long`/`Integer`.
- `now >= exp` → reject; no default grace period added.
- `exp` must not be farther in the future than an approved remaining-lifetime threshold, catching milliseconds or overlong grants violating policy.
- `aud` must match the Orders API.
- Do not modify authorities already verified by the delegate.

```java
package com.example.orders.security;

import java.time.Clock;
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ExpirationGuardIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector trustedDelegate;
    private final Clock clock;
    private final String expectedAudience;
    private final Duration maxRemainingLifetime;

    public ExpirationGuardIntrospector(
            OpaqueTokenIntrospector trustedDelegate,
            Clock clock,
            String expectedAudience,
            Duration maxRemainingLifetime) {
        this.trustedDelegate = Objects.requireNonNull(trustedDelegate);
        this.clock = Objects.requireNonNull(clock);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.maxRemainingLifetime = Objects.requireNonNull(maxRemainingLifetime);
        if (maxRemainingLifetime.isZero()
                || maxRemainingLifetime.isNegative()) {
            throw new IllegalArgumentException(
                "maxRemainingLifetime must be positive");
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String accessToken) {
        // Không tự xác minh raw token, không tạo principal giả.
        OAuth2AuthenticatedPrincipal principal =
            trustedDelegate.introspect(accessToken);

        Object aud = principal.getAttribute("aud");
        boolean rightAudience = expectedAudience.equals(aud)
            || (aud instanceof Collection<?> audiences
                && audiences.contains(expectedAudience));
        if (!rightAudience) {
            throw invalid();
        }

        Instant expiration = parseExpiration(principal.getAttribute("exp"));
        Instant now = clock.instant();

        if (expiration == null || !expiration.isAfter(now)) {
            // exp == now cũng là expired.
            throw invalid();
        }
        // Strict application contract. Không phải quy tắc bắt buộc của RFC.
        Instant latestPermittedExpiration =
            now.plus(maxRemainingLifetime);
        if (expiration.isAfter(latestPermittedExpiration)) {
            throw invalid();
        }
        return principal; // Preserve verified principal and authorities.
    }

    private static Instant parseExpiration(Object value) {
        if (value instanceof Instant instant) {
            return instant;
        }
        if (value instanceof Long seconds) {
            return epochSeconds(seconds);
        }
        if (value instanceof Integer seconds) {
            return epochSeconds(seconds.longValue());
        }
        // Không tự động convert String, Double, null hoặc milliseconds.
        return null;
    }

    private static Instant epochSeconds(long seconds) {
        try {
            return Instant.ofEpochSecond(seconds);
        } catch (DateTimeException exception) {
            return null;
        }
    }

    private static BadOpaqueTokenException invalid() {
        // Không in raw token, exp hay subject vào message/log.
        return new BadOpaqueTokenException("invalid_token");
    }
}
```

### 12.1. Meaning of each step

| Component | What is guaranteed |
|---|---|
| `trustedDelegate.introspect` | Only processes metadata after successful AS verification |
| `expectedAudience` | Payments tokens cannot be used at Orders |
| `parseExpiration` | Rejects types/units outside the contract |
| `expiration.isAfter(now)` | Rejects at and after `exp` |
| `maxRemainingLifetime` | Protects against absurd expiry or AS issuing longer than policy |
| `BadOpaqueTokenException` | Does not create a verified principal when local strict validation fails |

**Important limitation:** `maxRemainingLifetime` here checks **remaining lifetime from `now`**. It does not prove total original lifetime `exp - iat` if `iat` is absent. If a system requires bounding **lifetime from issuance**, it must validate `iat` and `exp` under a different contract rather than assuming `iat = now`.

### 12.2. Why not use `Instant.now()` directly?

`Instant.now()` uses the test runner's real clock, creating flakiness at boundaries. Inject `Clock`:

```java
Clock clock = Clock.fixed(
    Instant.parse("2030-01-01T00:05:00Z"),
    java.time.ZoneOffset.UTC);
```

When a test changes `Clock`, it **does not change the AS clock**; it only changes how the decorator checks `exp`. That is proper separation of responsibilities.

### 12.3. When not to use this guard?

If the AS contract does not return `exp` and the RS intentionally trusts the **AS's `active`** with separate freshness controls, a guard requiring `exp` would reject every valid token. In that case, test **actual AS lifetime/active**, separate cache TTL, and dependency failure behavior instead of installing a guard mismatched to the contract.

## 13. Spring Boot: wiring trusted introspection and guard

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

app:
  security:
    orders-audience: https://api.example.test/orders
    max-token-remaining-lifetime: PT30M
```

Example bean configuration:

```java
package com.example.orders.security;

import java.time.Clock;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OpaqueTokenSecurityConfiguration {

    @Bean
    Clock tokenClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            Clock tokenClock,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${app.security.orders-audience}")
            String audience,
            @Value("${app.security.max-token-remaining-lifetime}")
            Duration maxRemainingLifetime) {

        OpaqueTokenIntrospector trusted =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(introspectionUri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new ExpirationGuardIntrospector(
            trusted, tokenClock, audience, maxRemainingLifetime);
    }
}
```

Spring Security 6.5 provides the `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` builder as shown in the docs. **Older versions need the corresponding API**; do not mix Spring Security versions with the Boot BOM.

**Note:** When you declare your own `OpaqueTokenIntrospector` bean, Spring Boot may back off its default bean. Never create a bean that only checks `exp` and forgets **AS verification**. The explicit `trusted` delegate in the configuration is the boundary to preserve.

### 13.1. Routes require scopes, not just an unexpired token

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
```

The code snippet above is an **illustrative method** inside a `@Configuration` class with `HttpSecurity`, `HttpMethod`, `SecurityFilterChain`, `Customizer`, and `@Bean` imports. Object/tenant permission configuration, CORS/CSRF/session, management routes, and Bearer profile still must be reviewed. With an `expired AT`, **the controller must not run** even if `SCOPE_orders:read` and audience are valid.

## 14. JUnit 5: boundary tests using `Clock.fixed`

The following tests use a **fake trusted delegate** strictly in **unit tests**, focusing on the guard. `DefaultOAuth2AuthenticatedPrincipal` can be instantiated directly with attributes and authorities.

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class ExpirationGuardIntrospectorTest {

    private static final Instant NOW =
        Instant.parse("2030-01-01T00:05:00Z");
    private static final Clock CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);
    private static final String AUD =
        "https://api.example.test/orders";

    private static OAuth2AuthenticatedPrincipal principal(Object exp) {
        Map<String, Object> attributes = new HashMap<>();
        attributes.put("sub", "user-123");
        attributes.put("aud", List.of(AUD));
        if (exp != null) {
            attributes.put("exp", exp);
        }
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-123",
            attributes,
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
    }

    private static ExpirationGuardIntrospector guard(Object exp) {
        OpaqueTokenIntrospector fakeTrusted = raw -> principal(exp);
        return new ExpirationGuardIntrospector(
            fakeTrusted, CLOCK, AUD, Duration.ofMinutes(30));
    }

    @Test
    void oneNanosecondBeforeExpirationIsValid() {
        var result = guard(NOW.plusNanos(1))
            .introspect("AT_TEST_NOT_EXPIRED");
        assertEquals("user-123", result.getName());
    }

    @Test
    void exactlyAtExpirationIsInvalid() {
        assertThrows(BadOpaqueTokenException.class,
            () -> guard(NOW).introspect("AT_TEST_EXPIRED"));
    }

    @Test
    void oneNanosecondAfterExpirationIsInvalid() {
        assertThrows(BadOpaqueTokenException.class,
            () -> guard(NOW.minusNanos(1))
                .introspect("AT_TEST_EXPIRED"));
    }

    @Test
    void epochSecondsIsAcceptedWithinLifetime() {
        long epoch = NOW.plusSeconds(10).getEpochSecond();
        assertDoesNotThrow(
            () -> guard(epoch).introspect("AT_TEST_EPOCH"));
    }

    @Test
    void epochSecondsExactlyNowIsRejected() {
        long epoch = NOW.getEpochSecond();
        assertThrows(BadOpaqueTokenException.class,
            () -> guard(epoch).introspect("AT_TEST_BOUNDARY"));
    }

    @Test
    void millisecondsMistakenForSecondsIsRejectedByPolicy() {
        long milliseconds = NOW.plusSeconds(10).toEpochMilli();
        assertThrows(BadOpaqueTokenException.class,
            () -> guard(milliseconds).introspect("AT_TEST_BAD_UNIT"));
    }

    @Test
    void missingOrStringExpirationIsRejected() {
        assertThrows(BadOpaqueTokenException.class,
            () -> guard(null).introspect("AT_TEST_MISSING_EXP"));
        assertThrows(BadOpaqueTokenException.class,
            () -> guard("1893456300").introspect("AT_TEST_STRING_EXP"));
    }

    @Test
    void unreasonablyLongLifetimeIsRejected() {
        assertThrows(BadOpaqueTokenException.class,
            () -> guard(NOW.plus(Duration.ofHours(4)))
                .introspect("AT_TEST_LONG_LIVED"));
    }
}
```

### 14.1. What these tests prove

- **1 ns before `exp`:** still valid per `Instant` logic.
- **Equal to `exp`:** rejected.
- **1 ns after `exp`:** rejected.
- Epoch seconds in the right units are accepted.
- Epoch milliseconds are rejected **thanks to the max remaining lifetime policy**, not because `Instant.ofEpochSecond` inherently knows which unit is right.
- Missing/wrong-type `exp` is rejected in the **strict profile**.

**Do not claim these unit tests prove the AS actually rejects expired tokens.** The fake delegate returns a principal without making HTTP calls. That is why **AS contract tests and RS HTTP integration tests** are required in the following sections.

### 14.2. Testing local time and DST

Do not create fixtures with `LocalDateTime` and the CI runner's default timezone. Use `Instant.parse("...Z")` for security logic; if displaying `Asia/Ho_Chi_Minh` or UTC+7, test only the formatter separately. Across DST transitions in other timezones, **expiration epoch never changes**.

### 14.3. Testing multiple exp types must match the profile

Since `exp` may be converted to `Instant` by Spring's claims converter, whereas a custom parser may return `Long`, you must unit test the exact type **the application actually receives**. Do not “test all types are accepted” if the actual AS contract allows only one type; negative cases verifying rejected types are part of security.

## 15. Testing expiration logic at the Authorization Server

**An RS unit test cannot make a running AS change its time.** If your organization owns the Authorization Server/token store, you must test **AS token evaluation logic** independently.

### 15.1. Active conditions at the AS

An illustrative policy:

```text
isActive(token, introspectionCaller, time) =
    token exists
    AND token.type == ACCESS_TOKEN
    AND token.state == ACTIVE
    AND time < token.expiresAt
    AND grant is active
    AND client/account policies permit use
    AND introspectionCaller is authorized for token
```

No AS is required by RFC 7662 to have that exact schema; this is a **model for writing tests**. In particular, **never write `active = (time < exp)` and ignore revocation**.

### 15.2. Before – at – after boundary tests using the AS clock

```java
package com.example.auth.security;

import java.time.Clock;
import java.time.Instant;
import java.time.Duration;

public final class TokenExpiryPolicy {
    private final Clock clock;

    public TokenExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isWithinLifetime(Instant expiresAt) {
        return expiresAt != null
            && clock.instant().isBefore(expiresAt);
    }
}
```

Unit test:

```java
@Test
void boundaryExpirationInASPolicy() {
    Instant exp = Instant.parse("2030-01-01T00:05:00Z");

    assertTrue(new TokenExpiryPolicy(Clock.fixed(
        exp.minusNanos(1), ZoneOffset.UTC)).isWithinLifetime(exp));

    assertFalse(new TokenExpiryPolicy(Clock.fixed(
        exp, ZoneOffset.UTC)).isWithinLifetime(exp));

    assertFalse(new TokenExpiryPolicy(Clock.fixed(
        exp.plusNanos(1), ZoneOffset.UTC)).isWithinLifetime(exp));
}
```

Add tests for **revoked** tokens, disabled grants, disabled clients, and callers not permitted to introspect. **`isWithinLifetime` is only one condition**, not a complete AS implementation.

### 15.3. Tokens with zero or negative lifetime

```text
issuedAt = t0
expiresAt = t0             => không có khoảng thời gian active
expiresAt < issuedAt       => invalid issuance configuration
expiresAt = t0 + 1 second  => kiểm tra ngay trước/bằng/sau t0+1s
```

The AS should block or handle 0/negative TTL configurations explicitly. Test token issuance and token status together to avoid bugs where `expires_in=-1` gets cast to a huge unsigned integer.

### 15.4. Only modify the test clock of an AS you manage

With a test AS container, you can inject `Clock` into the expiry evaluator/token service or seed a controlled token record with a specific `exp`. **Do not change the OS clock of developer/CI machines or production hosts** to construct tests; it easily breaks TLS, databases, build caches, and other services.

## 16. HTTP contract tests for RFC 7662 introspection

An AS contract test proves the **real AS HTTP endpoint** or AS test environment returns the right response for expired tokens. At minimum:

```mermaid
sequenceDiagram
    autonumber
    participant T as AS Contract Test
    participant A as Authorization Server
    participant S as Token Store with Test Clock
    T->>S: Arrange AT1 exp = T0+60s
    T->>A: POST /introspect AT1 as authorized RS
    A->>S: Lookup state at T0+59s
    S-->>A: ACTIVE, not expired
    A-->>T: HTTP 200 active=true
    T->>S: Advance controlled AS clock to T0+60s
    T->>A: POST /introspect same AT1
    A->>S: Lookup state at exact exp
    S-->>A: EXPIRED
    A-->>T: HTTP 200 active=false
```

### 16.1. Assertions at the HTTP level

1. Request is sent via **POST** with `Content-Type: application/x-www-form-urlencoded` and `token=...`.
2. The RS introspection caller is **authenticated** (Basic or whichever mechanism the AS profile supports).
3. The AS returns `Content-Type: application/json` and `active` must be a **boolean**, not String/Number.
4. `active:true` when the token is unexpired **and** other status/caller/grant conditions pass.
5. `active:false` right at `exp` and afterward.
6. The inactive response does not leak `sub`/scope/sensitive token metadata.
7. If the AS has replicas/token caches, every request path honors expiration.
8. If AS retries/caching exist, it never returns stale `active:true` after expiry.

### 16.2. AS HTTP 401 is a separate test

Change the RS caller client-secret to an invalid one so the AS returns `401`. This test verifies **caller authentication**, not an expired AT. **Do not mix AS HTTP 401 assertions with `200 active:false` expectations**; the two have different semantics.

### 16.3. Testing `token_type_hint`

`token_type_hint=access_token` can help the AS optimize lookup, yet RFC 7662 does not require the AS to accept only the hint; it is a **hint**, not a trust signal. Expiration/active must still be checked on the token record, without skipping lookup if the hint is wrong.

## 17. RS HTTP integration: stubbing the AS and using a real Bearer header

When testing a Resource Server, do not depend on an external/production SSO AS. **Mock the HTTP AS endpoint** (WireMock or OkHttp MockWebServer) to control responses:

```mermaid
sequenceDiagram
    autonumber
    participant T as MockMvc / HTTP Client
    participant F as Spring Security Bearer Filter
    participant I as Real SpringOpaqueTokenIntrospector
    participant M as AS HTTP Stub
    participant C as Protected Controller
    T->>F: GET /api/orders/123 + Bearer AT_TEST_EXPIRED
    F->>I: introspect(AT_TEST_EXPIRED)
    I->>M: POST /introspect token=AT_TEST_EXPIRED
    M-->>I: HTTP 200 {"active":false}
    I--xF: BadOpaqueTokenException / auth failure
    F-->>T: HTTP 401, invalid_token
    Note over C: Không được gọi
```

### 17.1. Test dependency for MockWebServer

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'com.squareup.okhttp3:mockwebserver:4.12.0'
}
```

Version `4.12.0` is used **for illustration** of the MockWebServer 4.x library. In a real project, align dependency versions with your BOM/license and check Gradle/Maven compatibility instead of copying version numbers arbitrarily.

### 17.2. JUnit integration template through the filter chain

The following example assumes the project has a protected `GET /api/orders/123` and the configuration from section 13. The test uses an AS HTTP stub on loopback:

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ExpiredOpaqueTokenHttpTest {

    private static final MockWebServer asStub = startServer();

    @Autowired MockMvc mvc;

    private static MockWebServer startServer() {
        try {
            MockWebServer result = new MockWebServer();
            result.start();
            return result;
        } catch (IOException exception) {
            throw new ExceptionInInitializerError(exception);
        }
    }

    @DynamicPropertySource
    static void asProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> asStub.url("/oauth2/introspect").toString());
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "TEST_ONLY_CLIENT_SECRET");
    }

    @Test
    void expiredTokenIsRejectedBeforeProtectedController() throws Exception {
        asStub.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"active\":false}"));

        mvc.perform(get("/api/orders/123")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer AT_TEST_EXPIRED"))
            .andExpect(status().isUnauthorized());

        RecordedRequest request = asStub.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(request);
        assertEquals("POST", request.getMethod());
        assertEquals("/oauth2/introspect", request.getPath());
        assertTrue(request.getHeader("Authorization").startsWith("Basic "));
        assertTrue(request.getBody().readUtf8()
            .contains("token=AT_TEST_EXPIRED"));
    }

    @AfterAll
    static void stopServer() throws IOException {
        asStub.shutdown();
    }
}
```

**This is an integration test template** requiring the project's real controller/route, SecurityFilterChain, and data fixtures. It verifies the outbound HTTP `POST`, RS caller Basic credentials, and API status. When sharing a stub across parallel tests, **isolate the server/queue per test class or disable parallel execution** so responses do not mix. `MockWebServer` on test loopback may use HTTP in an isolated CI environment; the production AS must use **verified TLS**.

### 17.3. Verifying the controller **does not execute**

Asserting 401 is necessary yet insufficient. In a real test, mock/spy the service or use a mutation counter:

```text
arrange:
    orderService.getOrder() invocations = 0

perform:
    GET /api/orders/123 with expired bearer

assert:
    http_status == 401
    orderService.getOrder() invocations == 0
    database_read_of_protected_data == 0 (when instrumented)
```

If the controller ran before returning 401/403, the system may have already leaked data or caused side effects before blocking. **An expired token must be rejected in the authentication chain prior to business actions**.

### 17.4. An AS stub test returning `active:true` with past `exp`

Besides testing `active:false`, the stub should return a **contradictory payload**:

```json
{
  "active": true,
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1893456000
}
```

In a strict RS profile with the test clock **past `exp`**, `ExpirationGuardIntrospector` must reject it. If integrating `Clock.fixed` for the test, it avoids depending on the current year/date. **This test intentionally simulates a contract-violating AS** to prove defense in depth, not a conformant AS response for an expired token.

### 17.5. Testing AS `401`, `429`, `500`, and timeouts separately

Stub HTTP statuses/transport errors to prove **no principal is granted** and **the user token is not treated as expired just because the AS failed**. Whether the outward API returns 503 or 401 with a custom exception depends on Spring Security filter handlers; if the organization requires `503 AUTH_DEPENDENCY_UNAVAILABLE`, configure translation in the security layer and **test the full HTTP response**.

## 18. Why is `MockMvc opaqueToken()` insufficient?

Spring Security provides `SecurityMockMvcRequestPostProcessors.opaqueToken()`:

```java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken()
            .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

This is convenient for testing **authorization** when assuming authentication already succeeded. However:

1. It creates a **fake authenticated principal** for the MVC test.
2. It **does not necessarily call HTTP introspection**.
3. It **does not automatically run a custom `ExpirationGuardIntrospector`** on the fake token.
4. It can let the controller proceed even if the test-constructed attributes have a past `exp`.

Therefore, **never conclude “expired opaque tokens are blocked” from a test using only `.with(opaqueToken())`**. To test real authentication, send a **real `Authorization: Bearer` header** through the filter chain and use an AS stub as in section 17.

### 18.1. Which tests should use it for scope?

`opaqueToken()` remains useful to test:

- Verified principal with `SCOPE_orders:read` can GET.
- Missing `SCOPE_orders:write` causes POST to return 403.
- Domain object/tenant checks handle the principal as expected.

Yet to prove expiry, test **AS → actual introspector → provider → filter → HTTP status**.

## 19. Testing claim type conversion: `Instant` or epoch seconds?

Introspection JSON uses numeric `exp`. In Spring Security, a claims converter may normalize it to `Instant` before returning `OAuth2AuthenticatedPrincipal`. A custom mapper may keep numeric `Long`, and this varies across implementations.

### 19.1. Contract test for typed attributes

After a **successful HTTP introspection** in the test environment:

```text
Given:
  AS returns active=true, exp=1893456300, aud=orders, scope=orders:read

Assert:
  principal.getAttribute("exp") has the expected typed representation
  principal expiration instant corresponds to Unix epoch seconds
  principal authorities contain SCOPE_orders:read
  principal aud matches Orders
```

Checking only `principal.getAttribute("exp") != null` is **not enough**; the token might be storing `"1893456300"` as a string or milliseconds causing misinterpretation. Test the exact type per Spring version/claims converter and compare temporal values.

### 19.2. Types to intentionally reject

```json
{"active":true,"exp":"2030-01-01T00:05:00Z"}
```

```json
{"active":true,"exp":1893456300000}
```

```json
{"active":true,"exp":1893456300.5}
```

```json
{"active":true,"exp":{}}
```

If an AS supports a legacy ISO string profile, there must be a **versioned adapter** and a dedicated validator. Do not silently parse every form and treat them as equivalent. Fractional float `exp` or overly large numbers can cause rounding/overflow. If the protocol/client **does not support fractional precision**, a strict policy may reject it outright.

## 20. Testing `iat`, `nbf`, and lifetime policies alongside `exp`

`iat` and `nbf` commonly support timeline controls across token profiles, yet **RFC 7662 does not require every AS to return all three fields**.

| Scenario | `iat` | `nbf` | `exp` | Policy behavior |
|---|---|---|---|---|
| Normal token | t0 | t0 | t0+300s | Active within allowed window |
| Not-yet-valid token | t0 | t0+60s | t0+300s | Not accepted before nbf if profile has nbf |
| Token issued in the future | t0+1h | absent | t0+1h+300s | Reject/alert if issuer-clock skew exceeds threshold |
| Lifetime exceeds policy | t0 | t0 | t0+24h | AS refuses to issue or RS strict profile rejects |
| `exp <= iat` | t0 | t0 | t0 | Reject or token has no active window |
| `nbf >= exp` | t0 | t0+300s | t0+300s | No valid instant for use |

If the system validates `iat` or `nbf`, test exact boundaries and documented clock-skew tolerance **separately**. **Do not treat a past `iat` as expired**; token expiration relies on `exp`/AS status/grant policies.

### 20.1. Leeway must be explicitly defined

Some JWT validators allow skew (e.g., a few dozen seconds) for exp/nbf, yet **opaque introspection does not automatically apply JWT leeway policy**. If an RS adds tolerance for a token source, specify clearly:

- Which component applies leeway (AS, RS guard, cache, gateway)?
- Does leeway apply only to nbf/iat or also to exp?
- Does it allow a token to be used past `exp`?
- Does it violate revoke-to-denial policy or cache max TTL?

**Do not accidentally extend a token by adding leeway multiple times across the AS, Gateway, and RS.** For security-sensitive APIs, strict `now < exp` is easier to audit, combined with clock sync/short timeouts and error handling.

## 21. When does the “expired check” occur?

A request may arrive **right before expiration** and finish processing after that timestamp:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as AS
    participant D as Database
    C->>R: Request arrives at T=exp-1s
    R->>A: Introspect before exp
    A-->>R: active=true
    R->>R: Authentication passes at exp-0.2s
    Note over R: Business processing lasts 3s
    R->>D: Transaction commit at exp+2.8s
    D-->>R: Commit succeeds
    R-->>C: Response
```

**An authentication check at ingress does not automatically abort a transaction when the clock crosses `exp` mid-request.** Token expiration generally governs **credential acceptance at authentication time**, rather than automatically terminating every already-authorized request.

### 21.1. Policy for sensitive operations

For payment transfers, password changes, admin privilege grants, or large exports, you may require:

- Rechecking authorization near **commit time**.
- Using transaction-specific authorization/signed approvals or step-up authentication.
- Protecting idempotency and side-effect ordering.
- Blocking long-running actions if token/state/permission is no longer valid per policy.

That is **additional application policy**; do not assume Spring Security by default re-introspects mid-request.

### 21.2. Testing requests that cross expiration while running

Separate two cases:

1. **Expired before authentication:** must be rejected, controller does not execute.
2. **Valid at authentication yet expires during processing:** behavior depends on business contract; if revalidation is required, test the recheck point at the service/transaction boundary rather than expecting the filter to re-evaluate.

## 22. Positive introspection cache: a severe source of expired-token bugs

An RS may cache `active:true` to reduce HTTP round-trips to the AS. RFC 7662 allows caching yet warns **security information can become stale**, and if the response includes `exp`, it **must not be cached past expiration**.

### 22.1. Bug example: 60-second TTL while token has 3 seconds left

```text
AS response at 00:04:57:
    active=true
    exp=00:05:00

RS positive cache:
    configured TTL = 60s
    naive cache expireAt = 00:05:57

Request at 00:05:20:
    cache hit active=true
    API accepts an expired token    # SECURITY BUG
```

**Right approach:** positive TTL must be bounded by the token's remaining lifetime.

```text
effective_positive_ttl =
    min(configured_cache_ttl,
        max(0, token_exp - current_trusted_time))
```

In the example, cache at most **3 seconds**, not 60 seconds.

### 22.2. Timeline cache test suite

| AS verified at | Token `exp` | Config TTL | Cache valid at most until | Subsequent request |
|---|---|---|---|---|
| 00:00:00 | 00:05:00 | 10 s | 00:00:10 | Cache miss after 10 s |
| 00:04:57 | 00:05:00 | 10 s | **00:05:00** | Unused from `exp` onward |
| 00:04:59.999 | 00:05:00 | 5 s | 00:05:00 | Unused after 1 ms |
| 00:05:00 | 00:05:00 | 5 s | Do not insert | Expired |
| 00:05:01 | 00:05:00 | 5 s | Do not insert | Expired |
| 00:00:00 | No `exp` | 5 s | Per RS contract | Never cache infinitely |

**Do not fix a 10-second configured cache TTL and assume it is safe for every token.** Each token's lifetime can differ and shrinks over time.

### 22.3. Difference between cached metadata and authentication context

Cached `active:true` metadata does not automatically guarantee:

- The token is still unexpired at the **current request**.
- Scope/audience/tenant still match current policy.
- The token has not been revoked.
- Sender proof/mTLS certificate of the **current request** is valid.
- Object/tenant ownership of the resource still holds.

**The RS must enforce post-cache-hit guards** as required, never letting the cache become a bypass around authentication/authorization.

## 23. Java: TTL calculation policy for positive cache

An easily testable pure function:

```java
package com.example.orders.security;

import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class PositiveCacheTtl {
    private PositiveCacheTtl() {}

    public static Duration compute(
            Instant now,
            Instant expiresAt,
            Duration configuredMaximum,
            Duration safetyMargin) {
        Objects.requireNonNull(now);
        Objects.requireNonNull(expiresAt);
        Objects.requireNonNull(configuredMaximum);
        Objects.requireNonNull(safetyMargin);

        if (configuredMaximum.isNegative()
                || safetyMargin.isNegative()) {
            throw new IllegalArgumentException("Negative cache policy");
        }
        if (!expiresAt.isAfter(now)) {
            return Duration.ZERO;
        }
        Duration remaining =
            Duration.between(now, expiresAt).minus(safetyMargin);

        if (remaining.isNegative() || remaining.isZero()) {
            return Duration.ZERO;
        }
        return remaining.compareTo(configuredMaximum) < 0
            ? remaining
            : configuredMaximum;
    }
}
```

**`safetyMargin` is a conservative choice**: it can subtract extra time to account for network latency, clock skew, or processing delay, **never extend** TTL. Choose the margin based on threat model and sync observability, not by copying an unexplained number. If `exp` is required by profile yet missing/invalid, **do not cache** and typically also reject the token per contract.

### 23.1. JUnit checking TTL boundaries

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class PositiveCacheTtlTest {

    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    @Test
    void capsPositiveCacheToTokenRemainingLifetime() {
        assertEquals(Duration.ofSeconds(2),
            PositiveCacheTtl.compute(
                NOW, NOW.plusSeconds(2),
                Duration.ofSeconds(20), Duration.ZERO));
    }

    @Test
    void neverCachesAtOrAfterExpiration() {
        assertEquals(Duration.ZERO,
            PositiveCacheTtl.compute(
                NOW, NOW, Duration.ofSeconds(20), Duration.ZERO));
        assertEquals(Duration.ZERO,
            PositiveCacheTtl.compute(
                NOW, NOW.minusSeconds(1),
                Duration.ofSeconds(20), Duration.ZERO));
    }

    @Test
    void marginNeverExtendsTokenLifetime() {
        assertEquals(Duration.ofSeconds(1),
            PositiveCacheTtl.compute(
                NOW, NOW.plusSeconds(3),
                Duration.ofSeconds(20), Duration.ofSeconds(2)));
    }

    @Test
    void configuredTtlCanBeShorterThanTokenLifetime() {
        assertEquals(Duration.ofSeconds(5),
            PositiveCacheTtl.compute(
                NOW, NOW.plusHours(1),
                Duration.ofSeconds(5), Duration.ZERO));
    }
}
```

### 23.2. Pure function does not replace runtime cache testing

The tests above verify the **formula**, not that Caffeine/Redis/custom cache is actually using the right TTL. For runtime caches, test:

1. Insert **only validated positive metadata**.
2. Cache hit right before exp does not bypass security guards.
3. After effective TTL, cache misses **and calls the AS again** when policy requires.
4. No serve-stale on AS 429/timeout.
5. Invalidation after revocation/security epoch update.
6. Multi-pod distributed cache/Redis TTL does not exceed `exp`.

### 23.3. `TTL=0` must mean no caching, not “cache forever”

Some cache libraries have special semantics for 0 or negative TTLs. Do not pass `Duration.ZERO` casually if the library interprets it as “no expiration”. When `compute` returns zero, **skip insertion**; test each cache backend's adapter to be certain.

## 24. Token clock differs from cache TTL clock

**Wall-clock time** (`Instant.now(clock)`) expresses the `exp` timestamp; a **monotonic ticker** measures elapsed cache TTL duration. If NTP steps the OS clock backward by a few seconds, a cache timer relying on `System.currentTimeMillis()` can be unintentionally extended.

### 24.1. Four kinds of time to separate

| Kind | Basis | Test |
|---|---|---|
| Token absolute expiration | `Instant`/epoch seconds | `Clock.fixed` or test AS clock |
| Cache TTL elapsed | Monotonic time / cache backend expiry | Fake ticker or cache test hooks |
| HTTP timeouts | Monotonic elapsed/deadline | Mock HTTP delays, bounded waits |
| User-visible countdown | Client wall clock | UI timer tests, never for authorization |

### 24.2. Testing RS clock behind AS

```text
AS clock = 00:05:01  (AT expired at 00:05:00)
RS clock = 00:04:56  (behind by 5 seconds)

AS replies active=false => RS must reject.
```

**Never use the RS clock to “revive” a token when the AS has already said inactive.** Even if the RS strict guard sees `exp` in the future per its slow clock, the introspection authority already rejected it.

### 24.3. Testing RS clock ahead of AS

```text
AS clock = 00:04:58
RS clock = 00:05:03
AS may reply active=true before exp.
RS strict guard sees exp in past and rejects.
```

That can cause a **false rejection** due to skew, yet never grants expired access. The operational fix is clock synchronization/health alerts and unified policy, **never automatically adding huge leeway as a quick patch**.

### 24.4. Testing clock jumps while cache is live

Try:

1. Token exp = t0+10s.
2. RS caches verified response with TTL capped at 10s.
3. Advance fake **monotonic** time 6s; cache still valid.
4. Step wall clock backward 60s; verify cache **does not live an extra 60s**.
5. Advance fake monotonic another 4s; cache entry must expire.

If the cache uses Redis server TTL instead of a Java local ticker, test against Redis/the backend's test clock; do not assume a fake Clock in JUnit controls real Redis TTLs.

## 25. Cache stampede right at token expiration

```mermaid
sequenceDiagram
    participant C as 50 Client Requests
    participant R as Resource Server
    participant K as Positive Cache
    participant A as Authorization Server
    C->>R: Same AT1 near exp
    R->>K: Cache lookup
    K-->>R: Entry expires
    R->>A: Introspect AT1 (single-flight leader)
    A-->>R: active=false
    R-->>C: All waiting requests rejected
```

Without **single-flight**, 50 requests can trigger 50 introspection calls, and a slow AS can exhaust RS threads. With single-flight:

- Coalesce **only the same token/issuer/resource/policy context**.
- Followers do not bypass expiration checks.
- Neither leader nor followers may use stale positive cache past TTL.
- Leader receives `active:false` → all followers reject, no “fallback active”.
- Leader receives 429/timeout → followers receive dependency failure per policy, not marking the token invalid without a verdict.
- Bounded waiting and cleanup of in-flight entries on timeout/cancellation.

**Single-flight does not give an expired token extra permissions**; it only reduces duplicate remote calls.

## 26. Negative caching of `active:false`

The AS may return `active:false` due to an expired token, revoked token, unknown token, or the introspection caller not being allowed to see that token. **The RS usually cannot tell the exact reason from the RFC response**.

### 26.1. When is negative caching helpful?

If a buggy client repeatedly sends the same expired AT, a short-TTL negative cache can reduce AS load. Yet a risk review is needed:

| Situation | Risk |
|---|---|
| Expired token never revives | Negative cache may carry low risk if AS state semantics guarantee it |
| AS replica lag makes a newly issued AT temporarily `active:false` | Long negative cache falsely denies a valid token longer |
| AS caller policy changes | An RS initially denied is later permitted; negative cache may be stale |
| Client floods distinct random tokens | Per-token negative cache creates unbounded keys with zero hits |
| HTTP 429/timeout | **Not an inactive verdict**; never negative-cache as `active:false` |

### 26.2. Testing negative cache does not mix in HTTP errors

```text
AS HTTP 200 {"active":false}
    => token verdict is inactive
    => optional bounded negative cache, per policy

AS HTTP 429 / 503 / timeout
    => no token verdict
    => NO negative cache entry "invalid_token"
```

**Do not cache all exceptions under the same `invalid_token` key.** Otherwise, an AS outage will keep denying valid clients long after the AS recovers.

### 26.3. Cache keys prevent security context confusion

Besides the token fingerprint, keys may need issuer, RS introspection caller ID, expected audience/tenant context, and parser/policy version. Never use raw bearer tokens as Redis keys/logs. A cache entry verified at Orders must not turn into a valid principal at Payments.

## 27. Revocation and expiration must be tested together

```text
AT1 iat=t0, exp=t0+10m
AT2 iat=t0, exp=t0+10m

At t0+2m:
  AS revokes AT1 only
  AT2 remains ACTIVE (if distinct grants/policy permit)

At t0+10m:
  both AT1 and AT2 expired by time
```

| Test | AS state | Expectation |
|---|---|---|
| AT1 before revoke | Active, unexpired | May be `active:true` |
| AT1 after revoke yet before exp | Revoked | `active:false` |
| AT2 at the same time | Active, unexpired | May be `active:true` |
| AT2 at exp | Expired | `active:false` |
| Grant-wide revoke | All ATs under grant | `active:false` per AS policy |
| Disabled client/user/session | State changed before exp | `active:false` if AS contract applies disable to AT |

**Expiration does not replace revocation.** Conversely, testing a revoked AT does not prove the **time boundary** algorithm because the token could be inactive for another reason; both test groups are needed.

### 27.1. Revocation-to-denial when caching is enabled

Suppose the RS positive cache of 5 seconds is unexpired:

```text
t0   AS says active=true for AT1
t1   AS revokes AT1
t2   RS receives AT1, cache hit within approved TTL
t5   RS cache expires, re-introspects -> active=false
```

Once positive caching is accepted, a **revocation window** may exist. Tests must measure **from revocation to every RS rejecting**, against the policy/SLO; never claim “opaque tokens revoke instantaneously” when caching can be stale.

### 27.2. Do not let stale caches extend expired tokens

Even if a revoke event is delayed, **`exp` is the upper bound of positive caching per RFC 7662** when present. Test tokens expiring before the cache TTL to ensure they are not extended past expiry.

## 28. Refresh tokens do not extend the old access token's lifetime

A client may hold a refresh token to request a new access token:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant R as Resource Server
    C->>R: Bearer AT_OLD (expired)
    R->>AS: Introspect AT_OLD
    AS-->>R: active=false
    R-->>C: 401 invalid_token
    C->>AS: Refresh grant with RT (if allowed)
    AS-->>C: AT_NEW, optional rotated RT
    C->>R: Bearer AT_NEW
    R->>AS: Introspect AT_NEW
    AS-->>R: active=true (correct aud/scope)
    R-->>C: Authorized response
```

**AT_OLD remains expired** after the client refreshes successfully. The RS must never reactivate the old AT based on the same `sub`, same grant, or unlogged-out client session.

### 28.1. Testing client refresh coordination

1. Send expired AT; API returns `401 invalid_token`.
2. Client is permitted to use a valid RT to request a new AT.
3. If multiple requests receive 401 concurrently, the client should **coalesce the refresh** instead of sending concurrent refresh grant requests.
4. Retry the protected request **using the new AT**, not the old AT.
5. If the RT is expired/revoked/rotated, the client handles it per policy (re-login/consent), **never retrying infinitely**.
6. Verify audience/scope of the new AT; do not take an Orders AT to retry Payments.
7. For non-idempotent operations, protect idempotency and side-effect state; do not blindly retry POSTs.

### 28.2. RT and AT `expires_in` do not have to match

An access token may expire in 5 minutes while a refresh token lasts hours/days or gets rotated/revoked per AS policy. Never use **RT expiry** to assume **AT expiry** has been extended.

## 29. Expiration in multi-tenant / multiple-resource-server setups

An AS may issue audience-bound opaque ATs:

```text
AT_ORDERS:
  aud = orders-api
  tenant_id = blue
  exp = 00:05

AT_PAYMENTS:
  aud = payments-api
  tenant_id = blue
  exp = 00:02
```

Even with the same `sub` and same tenant:

- Expiration is **per AT**, not per shared session ID.
- Orders does not use Payments' response cache.
- Payments does not accept `AT_ORDERS` merely because that token is unexpired.
- A downgraded tenant role may revoke an AT before expiry.
- Multi-AS issuer namespaces and AS caller credentials must be properly isolated.

**Cross-resource test:** Payments token expired, Orders token unexpired, yet Payments must reject the Orders token even though unexpired; conversely, an expired Orders token must not be “rescued” by a verified Payments principal.

## 30. Sender-constrained tokens at the expiration boundary

A DPoP-bound opaque AT or mTLS certificate-bound AT may include `cnf` metadata. Expiration must still block, and unexpired tokens must still verify sender proof/cert.

| State | Token clock | DPoP/mTLS proof | Expectation |
|---|---|---|---|
| AT expired | `now >= exp` | Valid proof | **Reject** |
| AT unexpired | `now < exp` | Proof wrong key/cert | **Reject** |
| AT unexpired | `now < exp` | DPoP `jti` replay | **Reject** |
| AT unexpired | `now < exp` | Valid proof and right aud/scope | May continue domain auth |

**Never use a valid proof to bypass expiration**, and never use cached `cnf` instead of verifying proof on a new request. For DPoP (RFC 9449), test `htm`/`htu`/`iat`/`jti`/`ath` and nonce per profile; for mTLS (RFC 8705), test the client certificate thumbprint.

## 31. AS token store: an existing record does not mean active

A datastore may still retain a token record **after `expires_at`** because cleanup runs asynchronously in batches/TTLs. This is normal for storage, yet **the mere existence of a record must never be used to make an authentication decision**.

### 31.1. Common incident

```text
Token record:
  key = HMAC(AT1)
  state = ACTIVE
  expires_at = 00:05

Store cleanup job runs every 10 minutes.

At 00:07:
  record still exists in DB
  bad AS code: record != null && state == ACTIVE -> active=true
```

**Right approach:** the evaluator must compare `expires_at` against AS trusted time on every fresh decision, even if the record has not been deleted. Cleanup only saves resources; **it is not the source of lifetime truth**.

### 31.2. Testing datastore expiration separately from HTTP

1. Create a token record with `expires_at=t0+60s`.
2. Advance the AS test clock to t0+60s yet **do not run cleanup**.
3. Assert the evaluator/introspection returns inactive.
4. Run cleanup; assert still inactive.
5. Restore a backup containing the old record; assert still inactive due to the exp check.
6. If grant/session/revocation state exists, assert restore does not reactivate a revoked token.

### 31.3. Redis TTL does not replace absolute exp checks

If storing `tokenKey → metadata` with Redis `EXPIRE`, Redis may delete the key when the TTL hits, yet deletion/eviction/replication is a storage mechanism. The AS must still check **metadata `exp`/grant state** if the record remains or is restored from a replica/snapshot. Test replica lag, failover, and clock offsets when calculating TTL.

## 32. Fault injection: when the AS is slow or unresponsive

A request carrying an expired opaque AT can hit an AS outage **before the RS receives `active:false`**. At that moment the RS **has no evidence the token is active**, even if the client claims “the token only just expired”.

### 32.1. Transport failure matrix

| AS behavior | What the RS truly knows | Safe behavior |
|---|---|---|
| `200 active:false` | Token inactive per AS/caller policy | Reject bearer; usually `401 invalid_token` |
| `200 active:true` + valid claims | Token active per AS at that point | Continue exp/aud/scope/domain policy |
| `200 active:true` + expired `exp` | Inconsistent response / strict profile failed | Reject; alert schema/AS bug |
| AS HTTP 401 | RS caller credential wrong/blocked | Fail closed; integration alert |
| AS HTTP 403 | RS caller lacks introspect permission | Fail closed; check AS policy |
| AS HTTP 429 | AS/caller rate-limited | Fail closed; bounded retry/fallback error |
| AS HTTP 500/503 | AS unhealthy | Fail closed; do not infer token invalid |
| Connect/read timeout | No verified verdict | Fail closed |
| TLS certificate failure | Cannot verify AS identity | Fail closed, never disable TLS verification |
| Malformed JSON | Cannot trust response | Fail closed |
| JSON `active:"true"` | Wrong schema | Do not coerce to success |
| Response too large | Resource exhaustion risk | Size/depth limit, reject |

**Never catch all exceptions and return a stale principal from an expired-TTL cache.** An AS outage does not “auto-renew” a token.

### 32.2. Retry right around token expiration

Suppose the initial AS call at `t=exp-0.1s` hits HTTP 429; retry after backoff at `t=exp+0.2s`:

```mermaid
sequenceDiagram
    autonumber
    participant R as Resource Server
    participant A as Authorization Server
    R->>A: Introspect AT1 at exp-100ms
    A-->>R: HTTP 429 Retry-After
    Note over R: Bounded backoff + jitter
    R->>A: Retry introspection at exp+200ms
    A-->>R: HTTP 200 active=false
    R-->>R: Do not authenticate AT1
```

If the retry budget runs out before getting a verdict, **fail closed**. Never assume “AT was probably still valid on the first try” to accept it afterward.

### 32.3. Testing `Retry-After`

HTTP `429` may include `Retry-After` per RFC 6585/9110. It can be delay-seconds or an HTTP-date. Test:

- `Retry-After: 1` while remaining request deadline is 100 ms → do not block for 1 second on a servlet thread.
- Missing `Retry-After` → bounded fallback backoff or fail-fast.
- `Retry-After: 120` → do not hold hundreds of threads for 2 minutes.
- Valid/invalid HTTP-dates → safe parsing and bounds.
- Multiple RS replicas receiving 429 simultaneously → jitter, global retry quota, no retry storm.

**Retry-After does not confirm a token is active and does not replace `exp`**. Every retry HTTP attempt must count toward the AS quota.

## 33. Rate limiting and token spraying with expired ATs

A buggy client or attacker can spam expired/random strings:

```text
Client sends 10,000 requests/s with distinct Bearer strings.
No cache hits.
RS naively calls AS 10,000 times/s.
AS store overloaded.
```

**Passing an expiration test does not guarantee the system is resilient**. You simultaneously need:

- Gateway rate limits and Authorization header length limits.
- RS outbound introspection quota/burst and concurrency bulkhead.
- AS caller/global rate limits before token-store lookup.
- Bounded connection/read timeouts, retry budgets, and jitter.
- Single-flight for the same token/context (does not help unique random tokens).
- Metrics distinguishing **AS `active:false`** from **AS 429/5xx**.
- Never creating a permanent cache/Redis key for every unverified raw token.

### 33.1. Very concrete test case

```text
Given:
  RS max outbound introspection attempts = 100/s
  AS fixture returns active=false for all expired tokens

When:
  send 1000 unique expired/invalid tokens in one second

Expect:
  AS outbound attempts do not exceed configured burst/rate envelope
  no request obtains authenticated principal
  RS memory/threads remain bounded
  rejected requests have safe status/error policy
```

This is a **test plan**; `100/s` and `1000` are illustrative figures. If a Redis/global quota exists, test the aggregate across multiple RS replicas rather than a single instance.

## 34. Multi-instance and multi-region expiration

In production, not every RS/AS shares identical clocks, token store replication latency, or cache TTLs. A test on a single pod is insufficient to claim consistent expiration.

### 34.1. Distributed cases needing fault tests

| Distributed condition | Expectation |
|---|---|
| RS-A clock accurate, RS-B slow by 5s | After AS `active:false`, both deny |
| AS-A has reached exp, AS-B clock slow | Do not grant past SLO; alert clock skew, verify AS semantics |
| AS region-B replica lags token issued state | Do not interpret temporary inactive as permanently expired |
| Token store failover/backup restore | Record exists yet past `exp` remains inactive |
| RS cache on node A TTL expired, B still holds metadata | B must not use positive cache past `exp` |
| Shared Redis cache wrong TTL units | Integration test catches entries living past exp |
| Concurrent requests at exp | No new Authentication created after expiry boundary |
| AS CDN/proxy caches introspection | Never return cached `active:true` past expiration/policy |
| Rolling restart cold cache | Never use stale snapshots to improve availability |

### 34.2. Distinguishing AS clock drift from replication lag

If AS region A returns `active:false` while region B returns `active:true` for the same token after expiry, investigate:

- Does B have a **slow clock**?
- Does B have a **stale token store/cache record**?
- Does B have a **different policy** or run an older code version?
- Was there a failover to a backup with wrong `exp`/grant state?
- Is the AS using **server-local timezone** instead of absolute epoch?

Checking HTTP status `200` alone misses this because **both return 200**; compare `active` and fixture timestamps across regions.

### 34.3. Testing NTP jumps and clock health

Monitor skew between nodes and authoritative time; test fast/slow RS clocks using **injectable clocks or isolated containers**, never changing the OS clock of shared CI. If skew exceeds the risk threshold, alert and optionally fail closed on sensitive operations. Never patch over it with arbitrarily large leeway.

## 35. Expiration and long-running transactions

An order may begin processing before exp yet finish after exp. Do not automatically treat this as a bypass if **authentication was valid at ingress**; define policy per action.

### 35.1. Three contract types

| Operation type | Possible contract | How to test |
|---|---|---|
| Fast read API | Auth at ingress, request executes normally | Expired before ingress must reject |
| Long-running report | Enqueue when authorized; worker uses service identity and rechecks per policy | Test enqueue/execute across exp |
| Financial/admin mutation | Step-up/short-lived transaction approval and revalidation near commit | Test exp right before commit |

**Do not store raw user ATs long-term in queues** for workers to execute after the token expired. Pass minimal event context and service-authenticated authorization per domain policy.

### 35.2. AS latency causing token expiry between introspection and principal creation

If the AS begins checking while unexpired yet the response arrives at the RS after exp:

```text
AS evaluates at exp-50ms => active=true
Network delayed 200ms
RS receives response at exp+150ms
```

With a strict RS guard `now >= exp`, the RS **rejects**, avoiding using stale verdicts when constructing the principal. If trusting only `active:true`, behavior may differ; test and decide explicitly per AS–RS contract.

### 35.3. If the token is valid at AS introspection yet expired at the controller

Do not assume the filter performs a second `exp` check before the controller. If no action may execute after expiry, you must have **domain authorization at the action/commit point**. Do not rely on a single test to claim Spring Security has transaction-level expiry enforcement by default.

## 36. Expiration testing workflow for an OAuth client

Clients should not repeatedly send expired ATs “just to see if the server lets them through”:

1. Receive `access_token` + `expires_in` from the AS.
2. Store the AT securely scoped by resource/audience/tenant context; never expose in URLs/logs.
3. Near expiry, proactively refresh per contract/UX, using a safety margin that does not lengthen the token.
4. If the API returns `401 invalid_token`, stop using the old AT and optionally attempt one token refresh per retry policy.
5. The refresh token grant may be rejected due to expired/revoked/rotated RT, which must be handled properly.
6. Retry the request using the **new AT**, checking audience/scope match the API.
7. If the API returns AS dependency busy such as `503`, do not blindly refresh/re-login; use backoff/appropriate UX messaging.
8. For non-idempotent requests, consider idempotency keys and committed state before retrying.

### 36.1. Concurrent client tests

```text
Five requests receive 401 invalid_token at same time.
Client has one valid RT.

Expected:
  one coordinated refresh operation (when client SDK supports it)
  remaining requests wait within bounded budget
  all retry with same newly issued AT or fail safely
  no reuse of expired AT
```

**This is behavior of a well-designed client SDK**, not an OAuth 2.0 mandate to use single-flight. Test against the actual SDK/runtime; under refresh token rotation, concurrent refreshes can trigger RT reuse and cause the AS to revoke the grant family.

## 37. Testing against data leaks on expired tokens

A security test does not assert only `401`. You must verify:

- Protected controllers/services **are not invoked** when authentication fails.
- No DB writes, object reads, file exports, queue publishes, webhook triggers, or payment charges occur.
- Responses contain no user/tenant metadata from the expired token.
- `WWW-Authenticate` never prints raw ATs or AS client secrets.
- Logs/APM do not record `Authorization` headers, introspection form `token=...`, or full AS responses.
- Metrics do not attach token/subject/email as high-cardinality labels.
- Audits distinguish `TOKEN_INACTIVE` from `AS_UNAVAILABLE` without leaking user identity from unverified tokens.

### 37.1. “Token sentinel” test

In staging, send an identifiable test marker (not a real token), for example:

```text
AT_TEST_SENTINEL_DO_NOT_LOG_9F24
```

After testing the expired token, inspect **logs/traces/error responses** to ensure the sentinel string does not appear. This catches accidental bearer credential logging; never use real tokens in leak scan tests.

## 38. Full expiration testing matrix

This matrix separates **AS-owned expiration logic**, **RS strict guard**, **HTTP integration**, and **cache/distributed policy**. A single case may require multiple test layers.

| Case | Input / circumstance | Security expectation |
|---|---|---|
| Newly issued token | `now=iat`, `exp=iat+300s` | Active if grants/policies pass |
| 1 second remaining | `now=exp-1s` | Still within lifetime |
| 1 ns remaining | `now=exp-1ns` | Still within lifetime per Instant test |
| **Token right at exp** | **`now=exp`** | **Expired, reject** |
| 1 ns past expiry | `now=exp+1ns` | Expired, reject |
| 1 minute past expiry | `now=exp+60s` | Expired, reject |
| 1 day past expiry | `now=exp+24h` | Expired, reject |
| Zero lifetime token | `exp=iat` | No active instant |
| Negative lifetime token | `exp<iat` | Reject issuance/policy |
| Token exp near/before epoch | Negative epoch seconds | Parse timeline accurately or reject per contract |
| Server timezone changes | Asia/Ho_Chi_Minh ↔ UTC | Exp epoch does not change |
| Daylight saving transition | Local timezone has DST | Does not shift absolute `Instant` |
| 64-bit epoch seconds | Year 2038 and beyond | No Int32 overflow |
| Epoch milliseconds mistaken for seconds | 13-digit `exp` | Strict guard/max policy rejects |
| String exp | `"1893456300"` | Reject per strict contract |
| ISO string exp | `"2030-01-01T00:05:00Z"` | Reject without versioned adapter |
| Fractional numeric exp | `1893456300.5` | Do not silently round outside contract |
| Null exp | `null` | Reject in strict profile |
| Missing exp | No `exp` | Strict RS rejects; AS-driven profile applies its own policy |
| Map/List exp | Wrong type | Reject |
| Exp too far in future | +30 years | Reject if max remaining-lifetime policy forbids |
| Exp long overflow | Extremely large seconds | Do not crash; fail closed |
| Iat far in future | `iat > now + allowedSkew` | Reject/alert if profile requires |
| Future nbf | `now < nbf` | Reject if AS profile enforces |
| Nbf equals exp | No usable interval | Grant no active window |
| Missing active | JSON missing `active` | Invalid RFC response, reject |
| String active | `"active":"true"` | Reject schema, no coercion |
| Number active | `"active":1` | Reject schema |
| Active false | HTTP 200 JSON Boolean false | Do not create Authentication |
| Active true before exp | Valid token/grant/RS caller | Continue aud/scope/object checks |
| Active true after exp | AS returns contradictory metadata | RS strict guard rejects/alerts |
| Active false before exp | Revoked token / caller not allowed to know | Reject; do not assume cause is expired |
| Store record still exists after exp | Slow cleanup job | AS still returns inactive |
| Store deleted before expected expiry | Wrong TTL / storage bug | Do not fabricate active; diagnose |
| Grant revoked before exp | Exp still in future | AS returns inactive per policy |
| Client disabled before exp | Client access policy | AS returns inactive if state policy applies |
| Subject/session disabled before exp | Account security state | AS returns inactive per policy |
| Wrong token type | Refresh token/ID token sent to RS | Do not accept as access token |
| Valid AS introspection caller | Authenticated RS identity | AS may return active metadata |
| AS introspection caller wrong secret | HTTP 401 | Fail closed, do not mark user AT expired |
| AS introspection caller lacks permission | HTTP 403 / `active:false` per contract | Do not grant principal |
| AS HTTP 429 | Rate limit | Do not infer token active or expired |
| AS HTTP 500/503 | Dependency failure | Fail closed |
| AS connection timeout | No verdict | Fail closed, release resources |
| AS TLS trust failure | Cannot verify AS | Fail closed, never disable TLS |
| AS malformed JSON | Unreliable parse | Reject/contract failure |
| AS response body too large | Memory exhaustion attempt | Reject with size/depth limits |
| Missing Bearer on private route | No AT | 401/challenge per filter policy |
| Expired Bearer on private route | Introspection inactive | 401 invalid_token |
| Expired Bearer with right scope | `orders:read` | Still 401; does not enter controller |
| Active Bearer wrong scope | `orders:read` calls POST | 403 per authorization policy |
| Active Bearer wrong aud | Payments AT at Orders | Reject audience |
| Active Bearer wrong tenant | Blue AT with Red object | Deny object/tenant |
| Request active at ingress, expired mid-processing | Long request | Per contract, do not assume auto-cancel |
| Transaction-specific recheck | High-risk action | Fail if policy requires valid at commit |
| Cache insertion at exp | Computed TTL = 0 | Do not positive-cache |
| Cache TTL larger than token lifetime | `TTL=60s`, 2s remaining | Effective TTL ≤2s |
| Cache TTL smaller than lifetime | `TTL=3s`, 60s remaining | Effective TTL ≤3s |
| Cache TTL equals 0 | Adapter has special zero semantics | Do not insert / never cache forever |
| Cache hit right before exp | Verified entry still within TTL | May use per policy |
| Cache hit right at exp | Entry expiration boundary | Must not be used |
| Cache hit after exp | Stale data | Reject/revalidate; do not serve |
| Cache hit while AS revoked | Unexpired TTL | Measure revoke-to-denial SLA, never promise instant |
| AS timeout after cache TTL | Stale positive | Do not serve stale |
| Cache clock jumps back 30s | NTP adjustment | Monotonic TTL does not extend |
| Cache clock jumps forward 30s | NTP adjustment | Does not grant extra permissions |
| Redis TTL seconds/milliseconds mismatch | Wrong units | Never cache past exp |
| Negative cache active:false | AS returns inactive | Per bounded negative TTL policy |
| AS 429 negative-cached | Classification error | Must not mark token invalid |
| AS replica just issued AT | Temporary replica lag inactive | Do not negative-cache longer than policy |
| 50 requests same AT near expiry | Cache stampede | Single-flight does not bypass expiration |
| 1000 unique expired ATs | Token spraying | Quota/bulkhead keeps AS/RS safe |
| Two RS pods, skewed clocks | Before/after exp | After AS inactive, both deny |
| AS region backup lag | Stale active replica | Bound inconsistency, alert, fail closed per policy |
| AS restores expired record | Old snapshot has ACTIVE | AS still checks exp |
| Shared cache Orders/Payments | Same token key wrong context | Never reuse principal across wrong audience |
| RT refresh succeeds | AT_OLD expired, AT_NEW issued | AT_OLD remains expired |
| Revoked RT refresh | Client fails to get new AT | Do not reuse old AT |
| 5 concurrent refreshes | RT rotation enabled | Client coordination prevents reuse storm |
| DPoP-bound AT expired, valid proof | `now>=exp` | Reject |
| DPoP-bound AT unexpired, wrong proof | `cnf` mismatch | Reject |
| mTLS-bound AT expired, valid cert | `now>=exp` | Reject |
| Multi-tenant token expired | `tenant_id`/scopes present | Reject across all tenants |
| Metrics/leak sentinel | Fake raw AT | No raw token in logs/traces |
| MockMvc `opaqueToken()` | Injects fake Authentication | Never use as proof of AS expiry behavior |
| AS stub real Bearer header | HTTP 200 active:false | Filter rejects before controller |
| AS stub active:true, exp in past | Intentionally inconsistent AS | Strict guard rejects |

### 38.1. Four test groups that should be mandatory in CI

**Group A — Boundary:** `exp-ε`, `exp`, `exp+ε` with fake clock.

**Group B — Protocol:** AS returns `active:false` and RS blocks the request through the real filter chain.

**Group C — Cache:** Cache TTL does not exceed `exp`, never serves stale on AS error.

**Group D — Cross-control:** Unexpired tokens that are revoked, wrong audience, or missing scope are all rejected.

If a system misses any group, the security claim “expiration is thoroughly tested” is not yet solid.

## 39. Additional tests for token issuance and response semantics

### 39.1. Testing issuance `expires_in`

If the AS issues an AT with a 300-second lifetime:

```text
issued_at = t0
expected exp = t0 + 300 seconds
```

Assert:

- Token endpoint returns `expires_in` as a valid integer.
- `expires_in` is non-negative/no overflow.
- Token store saves `expires_at` in the right units.
- AS introspection `exp` reflects that policy (if the field is present).
- Token cannot be used after `exp`, even before store cleanup runs.

If the token endpoint returns a rounded `expires_in` or infrastructure introduces delay, tests should specify **contract-permitted tolerance**; do not perform an exact epoch comparison across two calls without a shared timestamp and treat every small network delta as a bug.

### 39.2. Token response omitting `expires_in`

An OAuth AS may have its own profile; if a client does not receive a reliable relative lifetime, it can await API rejection or use other metadata/contracts to coordinate refresh. **The RS does not take lifetime from the client's `expires_in`**; the RS queries the AS/verified source and enforces expiration policy independently.

### 39.3. Testing AT with exp > now yet `active:false`

This is a critical case proving `exp` **is not enough to grant access**. Set up a token record that is future-expired yet revoked or caller-disallowed; the API must deny. Never use an “expiry check passed” function to bypass AS status.

### 39.4. Testing invalid tokens even if containing “.jwt.”

Opaque tokens follow an AS-based validation model; raw credentials may look like a JWT or not. Do not allow a fallback to “parse JWT claims locally” when introspection returns inactive or a dependency fails, unless the system has an **explicitly designed and preconfigured JWT validation path** with its own issuer/JWKS/audience/revocation policies.

## 40. Operational metrics and SLOs related to expiration

**Not every 401 invalid_token is caused by expiration.** RFC 7662 `active:false` can encompass expired, revoked, unknown tokens, or caller-visibility restrictions. Do not increment an `expired_token_total` metric simply upon seeing `active:false` at the RS if the RS lacks separate expiry evidence.

| Metric / event | Appropriate data source | Purpose |
|---|---|---|
| `as_token_expired_decisions_total` | Internal AS token evaluator | Accurately count expiry decisions if AS tracks reasons |
| `as_token_revoked_decisions_total` | AS token/grant evaluator | Distinguish revocation from expiry |
| `rs_introspection_inactive_total` | RS receiving `active:false` | Track inactive tokens without guessing reason |
| `rs_exp_claim_rejected_total` | RS strict guard | Detect past/missing/wrong-type exp |
| `rs_exp_millis_suspected_total` | RS schema validator | Monitor wrong exp units per contract |
| `rs_bearer_invalid_token_total` | Security filter/entry point | Track user-facing invalid tokens |
| `rs_insufficient_scope_total` | Authorization layer | Separate missing scope from expired |
| `rs_introspection_as_401_total` | RS HTTP client | Wrong RS caller credential |
| `rs_introspection_as_429_total` | RS HTTP client | Overload/rate limited |
| `rs_introspection_timeout_total` | RS HTTP client | AS/network timeout |
| `rs_positive_cache_hit_ratio` | Cache | Caching efficiency |
| `rs_cache_expired_hit_prevented_total` | Cache guard | Detect blocked stale cache hits |
| `rs_cache_effective_ttl_seconds` | Cache policy distribution | Verify TTL capped by exp |
| `as_rs_clock_skew_seconds` | Time sync monitoring | Alert clock drift |
| `as_introspection_latency_p95_p99` | AS metrics | Authentication SLO |
| `revocation_to_denial_seconds` | E2E synthetic test | Time for revoke to take effect across all RSs |
| `expired_token_to_denial_seconds` | Controlled fixture test | Delay after `exp` until API rejects |

**The names above are instrumentation suggestions**, not built-in Spring metrics. Define low-cardinality labels (`service, issuer_alias, route_template, region, reason_code`), never raw AT, `sub`/email, bearer fingerprint, or high-entropy token IDs.

### 40.1. Safe structured event

```json
{
  "request_id": "req-123",
  "resource_server": "orders-api",
  "issuer_alias": "primary-as",
  "authn_decision": "deny",
  "reason_category": "STRICT_EXPIRATION_REJECT",
  "http_status": 401,
  "clock_skew_alert": false
}
```

Only log `reason_category=STRICT_EXPIRATION_REJECT` if **the strict exp guard itself compared timestamps and rejected**. If the AS returned `active:false` without giving a reason, log `TOKEN_INACTIVE`; do not guess expired from inactive status.

### 40.2. Useful alerts

1. **Token accepted after exp in synthetic monitor:** serious security regression signal.
2. **Invalid `exp` schema spikes after AS release:** contract drift.
3. **Cache hits occurring past `exp`:** cache path needs immediate stop/fix.
4. **AS inactive spikes alongside RS client auth 401:** possible credential rotation issue.
5. **AS clock skew > policy threshold:** elevated risk of false reject/accept.
6. **AS HTTP 429/timeouts + client refresh spikes:** check for retry storms.
7. **Revoke-to-denial exceeds SLO:** cache/region inconsistency.

Do not treat every expired token as an incident—**expiration working is normal safe behavior**. Alerts should focus on **false acceptance, misclassification, drift, and data leaks**.

## 41. Runbook: detecting a Resource Server accepting expired tokens

Suppose an integration/synthetic test reports:

```text
TEST FAILURE:
  token_alias = AT_TEST_EXPIRED
  exp = 2030-01-01T00:05:00Z
  observed RS clock = 2030-01-01T00:05:02Z
  HTTP status = 200
```

### 41.1. Verify before concluding

1. **Determine whether the token was truly expired at authentication time**. Do not confuse a request arriving before exp and finishing after exp.
2. Confirm the fixture gets `exp` from the AS token store/verified metadata, not client self-assertion.
3. Confirm `resource audience`, issuer, token type, and scope are right to rule out using the wrong token.
4. Confirm the **HTTP request went through the real filter chain**, not `MockMvc.with(opaqueToken())`.
5. Check whether the AS returned `active:true` or `active:false` at inspection time.
6. If the AS returned active:false yet the RS returned 200, look for **cache/filter bypass or swallowed exceptions**.
7. If the AS returned active:true after exp, inspect the **AS evaluator, clock, token store, response cache, and replica consistency**.
8. If the AS returned active:true with past `exp` yet the strict RS profile still accepted, inspect **bean registration, claims converter, guard, and clock/leeway**.
9. Check whether `exp` was parsed as milliseconds/seconds or with the wrong timezone.
10. Check cache effective TTL, Redis key expiration, and whether instances/regions are using stale principals.

### 41.2. Common code bugs

```java
// BUG 1: equality boundary được chấp nhận.
if (now.isAfter(expiresAt)) {
    reject();
}

// BUG 2: chỉ nhìn token record tồn tại.
if (tokenRecord != null) {
    authenticate();
}

// BUG 3: milliseconds bị dùng như epoch seconds.
Instant exp = Instant.ofEpochSecond(expMilliseconds);

// BUG 4: AS outage dẫn tới fail-open.
try {
    return trustedIntrospector.introspect(token);
} catch (Exception e) {
    return cachedPrincipalEvenAfterTtl(token);
}
```

The snippets above are **anti-patterns**, not code recommended for production use.

### 41.3. Immediate risk mitigation

- Pause the affected endpoint/action or roll back the deploy that broke the expiry guard/cache.
- Restore AS evaluation `now < exp`, default deny, and trusted introspection.
- Disable/reduce positive caching causing serve-stale if safe to deploy, balancing AS capacity.
- Ensure no code fabricates an authenticated principal from AS errors.
- Run the regression suite with `exp-ε`, `exp`, `exp+ε`, and HTTP AS stubs.
- Inspect all RS replicas, gateways, service meshes, and async paths.
- If tokens were exposed/abused, revoke tokens/grants appropriately and preserve audit evidence.
- Never paste raw production ATs into tickets or logs just to debug.

### 41.4. After the fix

1. Measure **earliest expiration rejection time** and **latest acceptance time** for a synthetic AT across RS instances.
2. Run cold-cache, AS outage, clock skew, 429 retry, and token revocation tests.
3. Reconcile current AS/RS policies with the `exp`/`active` contract.
4. Add filter-chain and cache TTL assertions to CI.
5. Review SLOs and false-positive impact on still-valid tokens.
6. Ensure test clocks/test beans cannot leak into production runtime.

## 42. Common misconceptions when testing expired tokens

**“Opaque tokens have no claims so `exp` cannot be tested.”** False. Expiration is managed by the AS/token store; the RS can introspect. If the AS returns `exp`, a strict RS guard can check it further per contract.

**“A string that looks like a JWT can be decoded locally for `exp` without the AS.”** Incorrect for systems validating via opaque introspection; never infer trust models from string appearance.

**“`expires_in` and `exp` are the same kind of value.”** False. One is a relative duration; the other is an absolute timestamp.

**“`exp` is always milliseconds.”** False. Introspection `exp` uses Unix timestamps (seconds); mixing up units can keep tokens alive for thousands of years.

**“`exp` is mandatory in every RFC 7662 introspection response.”** False. It is optional, although a strict application contract may require it.

**“HTTP 200 from the AS means the token is active.”** False. HTTP 200 can carry `active:false`.

**“`active:false` always means expired by time.”** False. It may be revoked, an unknown token, or a caller not allowed to know the token.

**“AS introspection HTTP 401 means the user AT expired.”** No. Usually the **RS caller credentials** are wrong or unauthenticated.

**“AS HTTP 429 can be stored in the negative cache as `active:false`.”** No. 429 is a rate-limit/dependency failure with no token verdict.

**“A token 1 ms before exp and right at exp are both valid.”** False under strict policy: **`now < exp`**; at `now == exp` it is already expired.

**“To block right on expiration, just use `now > exp`.”** False. Strict comparisons must reject the **equality boundary** as well.

**“You can test by sleeping until the token expires.”** Possible in a dedicated smoke/E2E test, yet deterministic unit/integration tests are better with fake clocks and AS stubs; long/flaky sleeps fail to measure boundaries accurately.

**“`Clock.fixed` at the RS makes the test AS server change time.”** No. It controls only the components injected with that Clock.

**“An AS using UTC versus Asia/Ho_Chi_Minh will decide differently on the same epoch `exp`.”** No, provided the implementation uses `Instant`/epoch properly; timezones affect display only.

**“UTC has DST so expiration can repeat.”** No. An absolute UTC timeline is not made ambiguous by local DST.

**“A recent `iat` means the token is not expired.”** False. `iat` is issued-at; you must check AS status/`exp` and policies.

**“A token with a future `exp` is definitely active.”** False. It may be revoked/disabled or have the wrong audience/scope/token type.

**“Spring Security by default definitely checks `exp` a second time using the RS clock.”** Do not assume; Spring opaque token support primarily verifies `active` from the AS. Test your actual version; if the contract requires strict RS `exp`, add a guard.

**“Having a custom `OpaqueTokenIntrospector` bean means Spring still calls default AS verification underneath.”** Not automatically. A custom bean can replace the default; it must explicitly delegate to a trusted AS.

**“AS exceptions can be caught to return a principal to preserve availability.”** That is fail-open.

**“`BadOpaqueTokenException` should be used for every AS HTTP error.”** No. Misclassifying timeouts/RS credentials/429 triggers client refresh/relogin storms.

**“A Resource Server 401 guarantees the controller did not run.”** Not on every code path; integration tests must assert side effects/service spies, not just status.

**“A `.with(opaqueToken())` test proves expired tokens are blocked.”** No. It injects an authenticated principal and can bypass real HTTP introspection.

**“An AS stub HTTP `active:false` test proves the real AS evaluates exp accurately.”** No. It proves the RS handles the verdict; the AS needs its own contract tests.

**“An AS policy `now<exp` test proves the RS filter chain is safe.”** No. Integration tests through Bearer headers and controllers are required.

**“A cache TTL under 10 seconds is good enough.”** Not if the token only has 1 second left; TTL must never exceed `exp`.

**“Cache TTL 0 always means no caching.”** Not necessarily; a library may treat zero as no-expiration. Test your backend adapter.

**“NTP stepping the clock backward only affects log timestamps.”** It can prolong wall-clock-based TTLs/cached principals; use a monotonic elapsed timer or backend TTL plus guards.

**“If a token has a future `exp`, the cache doesn't need to worry about revocation.”** False. Revocation can occur before exp; caches have security freshness windows.

**“If the AS returns 429, an expired positive cache may be used.”** No. Without valid unexpired evidence, fail closed.

**“An AS replica hasn't seen a new token yet, so `active:false` means the new token already expired.”** Not necessarily. Check consistency/issuance lag.

**“The record is still in the token store so the token is active.”** False. Cleanup may lag; the AS must check exp/state independently.

**“A token expired at Payments, yet same user, so the Orders principal can be used.”** No. Token/audience/cache contexts are independent.

**“A live refresh token means the old access token is extended.”** False. Refresh issues a new AT per grant; the old AT remains expired.

**“A client getting 401 should retry infinitely with the same AT.”** No. Refresh if the RT is valid; bound retries and protect idempotency.

**“Multiple concurrent refreshes are harmless.”** Not under refresh token rotation; it can trigger RT reuse and grant revocation.

**“Once a token expires, Spring automatically cancels all running controller calls.”** No. Authentication usually occurs at ingress; business reauthorization must be explicit if needed.

**“A long-running export should keep the raw bearer AT for workers to continue.”** No. Credential leak/stale permissions; use service identity and domain policies.

**“A valid DPoP proof rescues an expired AT.”** No. Sender proof and expiration are two independent conditions.

**“Having `cnf.jkt` in introspection means DPoP is verified.”** No. Proof must be verified on the **current request**.

**“To test clock skew, changing the CI server's OS clock is fastest.”** Dangerous. Use injected Clocks/isolated containers instead.

**“AS `active:false` always includes `exp` for debugging.”** No. The RFC recommends inactive responses contain only `active:false`.

**“Checking HTTP 401 alone suffices to know the cause is expiration.”** No. Internal AS fixture/reason and RS claims guards (if any) are needed; `invalid_token` covers multiple causes.

**“An `expired_total` metric can be incremented on every `active:false`.”** Not without evidence; it causes misdiagnosis.

**“Using the raw token as a log label makes analysis safer.”** No. It leaks bearer credentials and causes high cardinality.

**“Expiration testing is just business testing, unrelated to security.”** False. Accepting expired tokens can lead to unauthorized access, bypassing revocation/sessions, and credential replay.

## 43. Checklist for designing an expiration test suite

1. Identify the **AS source of truth** for token expiration, revocation, and grant/client/subject state.
2. Distinguish **opaque AT** from RT and ID tokens at the RS.
3. Distinguish `expires_in` (duration) and `exp` (absolute epoch seconds) without confusing units.
4. Document whether the AS profile **requires `exp` in introspection** or relies solely on `active`.
5. If the RS has a strict `exp` guard, align missing/wrong-type/large-exp policies with the AS.
6. Define the **authorization instant**: ingress or transaction action point for high-privilege APIs.
7. Use UTC `Instant` rather than `LocalDateTime`/machine timezone when comparing exp.
8. **Test `now=exp-ε`, `now=exp`, `now=exp+ε`** with an injected Clock.
9. Test zero, negative, 1-second, and over-policy max token lifetimes.
10. Test epoch seconds/int/long, wrong milliseconds, string, fractional, null, object, and overflow.
11. Test `iat`/`nbf` if used by the AS profile without confusing their meaning with exp.
12. Test revoked ATs with future exp.
13. Test disabled client/grant/session effects on active per AS policy.
14. Test that **slow AS token store cleanup** never keeps expired records active.
15. Test **AS response `200 active:false`** at and after exp.
16. Test `active` must be JSON boolean, rejecting `"true"`/`1`.
17. Test authorized AS caller, wrong caller secret `401`, and caller lacking permissions.
18. Test proper HTTP introspection `POST` form and separate RS client credentials.
19. Test expired tokens never produce `OAuth2AuthenticatedPrincipal` or `BearerTokenAuthentication`.
20. Test outward API `401` / `WWW-Authenticate: Bearer error="invalid_token"` per filter contract.
21. Test active token with valid audience yet missing scope → 403, not merged with expired.
22. Test active token with wrong audience/tenant/object → deny independently of exp.
23. Test **real Bearer header + AS stub**; never treat `opaqueToken()` fake principals as expiry integration.
24. Test `Clock.fixed` guard code and AS-owned expiry evaluator with separate unit tests.
25. Test claims converter outputs `exp` with the right type and absolute time.
26. Test custom `OpaqueTokenIntrospector` beans **delegate to a real AS**, never fabricating principals from raw tokens.
27. Configure TLS/credentials/timeouts for the AS; never send ATs to untrusted endpoints.
28. **Positive cache TTL ≤ remaining token lifetime** if `exp` is present.
29. Test `TTL=0` genuinely **does not insert**, never “caches forever”.
30. Test cache hits at `exp-ε`, `exp`, and `exp+ε`.
31. Test cache TTL with fake monotonic time/Redis backend, not just wall clock.
32. Test forward/backward clock jumps and NTP drift without extending caches past exp.
33. Test cache invalidation/revocation and define the revoke-to-denial SLO.
34. Test negative caching of `active:false` separately from AS 429/timeout/5xx.
35. Test single-flight/cached requests at expiry do not bypass verified guards.
36. Test multi-pod caches, AS region lag, token-store backup restores, and clock skew.
37. Test RS responses on AS HTTP `401/403/429/5xx`/timeout/TLS failure.
38. Never fail-open or serve stale expired positive cache on AS errors.
39. If retrying AS, bound HTTP attempts and deadline; respect `Retry-After` per policy.
40. Test clients spamming expired/invalid ATs do not overload the AS/token store.
41. Test client refresh flow: expired AT does not revive, new AT has right audience/scope.
42. Test refresh token rotation and concurrent refreshes preventing reuse.
43. Test DPoP/mTLS sender-bound tokens cannot exceed exp despite valid proof/cert.
44. Test long-running requests clarifying which boundaries need extra revalidation.
45. Test no controller/domain side effects occur after authentication failure.
46. Test token sentinel never appears in logs, APM, exceptions, metrics, or HTTP bodies.
47. Monitor AS expiry verdicts separately from RS inactive/revoked/dependency errors.
48. Establish synthetic expiration-to-denial probes across multiple RSs/regions.
49. Pin framework dependencies/BOM in CI and run regressions on Spring upgrades.
50. Maintain a runbook for handling expired-token acceptance and cluster-wide post-fix verification.

## 44. Conclusion

**Testing expired tokens** in an opaque access token system requires verifying **the entire path from token issuance, AS token-store evaluation, and RFC 7662 introspection to the Spring Security Resource Server, caches, and client refresh**. The time rule **`now < exp`** must be tested right at the boundary; yet `exp` is not the only factor: an unexpired token can still be revoked, have the wrong audience/scope, belong to the wrong tenant, or be off-limits to the introspecting RS caller.

A trustworthy test suite needs to combine **`Clock.fixed` to test algorithms**, **HTTP AS stubs to test the real filter chain**, **AS contract tests to prove `active:false` after expiration**, and **cache tests ensuring positive TTL never exceeds `exp`**. In addition, fault injection for 401/429/5xx/timeouts, clock skew, multi-region lag, and refresh token rotation is essential, because bugs commonly appear at the **boundary between two components** rather than inside a single Java method.

The ultimate safety criteria are: **an expired token creates no new principal, enters no protected action, is not reused via stale cache, is not revived by refresh tokens or retries, and is never handled fail-open when the AS is unavailable**. Whether a request authenticated before exp is allowed to finish or must reauthorize at commit is a **dedicated business policy** that must also be tested. Only when these invariants are proven across the actual AS/RS/cache topology does a system have grounds to claim consistent expiration enforcement.

## 45. References

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): `expires_in` in token responses, client/AS/RS roles, refresh token grant, and token issuance.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): required boolean `active`, optional `exp` metadata, inactive response, caching, and privacy considerations.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): `invalid_token` for expired/revoked ATs, `WWW-Authenticate`, and 401/403 responses.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation distinct from expiration.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): HTTP 429 when introspection is rate-limited.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): `Retry-After` as delay-seconds/HTTP-date.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): audience/resource-bound AT.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): sender-bound AT via mTLS.
- [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): proof validation independent of expiration.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth threat model, token handling, audience restriction, and lifetime considerations.
- [Spring Security 6.5 — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): default introspector, authority mapping, and custom bean/builder.
- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` test post-processor and limitations of mocking authenticated principals.
- [Spring Security — OpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): `introspect(String)` contract.
- [Spring Security — BadOpaqueTokenException Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html): invalid opaque token exception.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): ReactiveOpaqueTokenIntrospector for WebFlux.
- [Java SE — Clock API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): `Clock.fixed` and testable time sources.
- [Java SE — Instant API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Instant.html): UTC timeline/epoch seconds for expiry comparisons.
