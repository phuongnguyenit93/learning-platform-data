# Testing Expiration Behavior

**Chapter:** Expiration  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, **access token lifetime is a security boundary**: a token may be used before its expiration time if other conditions pass, yet must be rejected once expired. With **opaque access tokens**, the Client and Resource Server (RS) cannot read expiration directly from the token string. The **Authorization Server (AS)** holds authoritative state; the RS typically verifies tokens via **introspection (RFC 7662)**, optionally using caches within policy limits.

A system that appears to work properly "mid-lifecycle" can still fail right at the `exp` boundary, when AS–RS clocks drift, before a cache TTL expires, or right after a token is revoked. Therefore, **testing expiration** is not merely running a request after sleeping a few minutes and hoping for HTTP 401; it requires **placing clocks, token state, caches, and infrastructure faults under reproducible conditions**.

In this lesson, we build a testing strategy from unit to integration and end-to-end: testing `exp`, `nbf`, `expires_in`, `active` responses, clock boundaries, cache TTLs, refresh/revocation, concurrency scenarios, and disconnects. The ultimate goal is proving the system **never grants access without evidence the token is currently valid**, while also avoiding mistaking AS outages for an expired Client token.

## 1. Identify the invariants to prove

Before writing test cases, isolate the system invariants:

1. **AS does not recognize expired tokens:** if metadata specifies `expires_at`, checking at `now >= expires_at` must render the token inactive, regardless of whether the record remains in the database.
2. **RS does not accept expired tokens:** if introspection contains a trusted `exp` and the token has expired per policy, the RS must not grant access even if an `active` value or cache is buggy.
3. **`active: false` is always rejected:** expired, revoked, not-yet-valid, or unrecognized tokens never pass checks merely via scope/audience.
4. **Do not equate timeouts with expired:** network/AS/DB errors do not mean the AS confirmed the token inactive; the RS must **fail closed**, with an appropriate service status code.
5. **Positive caches never exceed `exp`:** when using `active: true` results, cache TTL is bounded by token expiration, AS policy, and revocation lag targets.
6. **Clients cannot extend old tokens:** refreshing or requesting a new token creates a new credential/lifetime per AS decision; an expired access token string never "comes back to life."
7. **Expiration does not replace authorization:** an unexpired token with wrong audience, insufficient scope, or missing resource permissions is still rejected.

These checks span **multiple components**. Unit tests of a time-comparison function alone cannot prove the token store, introspection, API Gateway, and Client all enforce the same rule.

### Choosing the right test layer

| Layer | Component under test | Bugs to catch |
|---|---|---|
| **Unit** | Functions evaluating `expires_at`, `nbf`, `active`, computing TTL, and parsing time. | Wrong boundary comparison, seconds/millisecond confusion, wrong data types. |
| **Component** | Token Store + AS logic; RS middleware + introspection stub. | Allowing because record still exists, buggy cache handling, granting access when `active` is missing. |
| **Integration** | Real AS with state store, RS calling real introspection in a test environment. | Unsynchronized issuance/readback, wrong URL/certificate/credentials, schema-violating responses. |
| **End-to-end** | Client → Gateway/RS → AS → API, including refresh if applicable. | Expired tokens passing routes, infinite 401 retries, caches preserving old permissions. |
| **Chaos/resilience** | AS timeout/5xx, DB unavailable, replica lag, clock drift. | Fail open, returning wrong error types, accepting results past TTL. |

**Key measurement:** tests must assert **the API returns no protected data** when a token is expired, not just assert a function returns Boolean `false`.

## 2. Time markers to understand before testing

**RFC 7662** defines Boolean `active` as the mandatory field in a valid introspection response. Fields like `exp`, `nbf`, and `iat` are **optional** metadata, though an AS–RS contract may mandate them for a given API.

| Field/concept | Meaning | What to verify in tests |
|---|---|---|
| **`exp`** | Absolute expiration timestamp, Unix epoch **seconds**. | `now < exp` passes time check; **`now >= exp` is expired**. |
| **`nbf`** | Not before; earliest time the token is accepted if used. | `now < nbf` not yet valid; `now == nbf` can be time-valid. |
| **`iat`** | Issued at; issuance timestamp. | Never use `iat` itself as expiration; test consistency per contract. |
| **`expires_in`** | Validity duration **in seconds** in the token response. | Client estimates renewal point; not a Unix timestamp and does not prove token remains active. |
| **`expires_at`** | Internal field commonly used in Token Stores. | AS evaluates using authoritative clock and state; independent of cleanup jobs. |
| **Cache TTL** | Time allowed to reuse verified introspection results. | Never exceeds AS/RS bounds, never lives past `exp` or outside revocation policy. |

`expires_in` in the token response **is not required in every case per RFC 6749** (recommended field); if omitted by the AS, the Client needs documentation/contracts on how to behave. Conversely, if an RS requires `exp` in introspection yet the AS omits it, the missing field must become **a contract error or denial reason**, never assumed to be an infinite token.

### Fixed example so all tests are reproducible

Use an **illustrative** set of fixed Unix epoch timestamps, decoupled from wall time:

```text
T0  = 2_000_000_000            # token được phát hành
NBF = 2_000_000_000            # bắt đầu hiệu lực
EXP = 2_000_000_060            # hết hạn sau 60 giây

T0 - 1      -> chưa đến NBF
T0          -> có thể hợp lệ nếu chưa revoked và đủ quyền
EXP - 1     -> còn 1 giây
EXP         -> expired
EXP + 1     -> expired
```

The value `2_000_000_000` is a fixed Unix epoch second. When writing tests, create **tokens/records in the test environment using a controllable clock**, instead of issuing real tokens and waiting until expiration.

## 3. Use a fake clock instead of `sleep`

Testing expiration with `sleep(60)` has three problems: slow execution, imprecise boundaries, and flakiness under CI/scheduler/network load. A better approach is **clock injection** into time-evaluating logic.

### Swappable clock design

```typescript
interface Clock {
  nowSeconds(): number;
}

class SystemClock implements Clock {
  nowSeconds(): number {
    return Math.floor(Date.now() / 1000);
  }
}

class FakeClock implements Clock {
  constructor(private currentSeconds: number) {}

  nowSeconds(): number {
    return this.currentSeconds;
  }

  set(seconds: number): void {
    this.currentSeconds = seconds;
  }

  advance(seconds: number): void {
    this.currentSeconds += seconds;
  }
}
```

Production logic uses `SystemClock`; unit tests use `FakeClock`. Tests can place the clock **at the exact second the token expires** without real-time waiting.

### AS and RS clocks can differ

Do not mock only `Date.now()` at the RS while the AS still runs on real time. An integration test must control or **explicitly set the time of both AS and RS**:

```text
AS clock = T0 + 59
RS clock = T0 + 59       -> trạng thái nhất quán

AS clock = T0 + 61
RS clock = T0 + 59       -> AS đã coi token expired

AS clock = T0 + 59
RS clock = T0 + 61       -> RS có thể thấy exp đã qua
```

The goal is verifying the chosen **clock skew policy**, never assuming both servers share identical time. Without leeway, the conservative choice is `now >= exp` causes RS denial. If the system allows leeway, test the leeway boundary and its lifetime impact explicitly; never silently add minutes to `exp`.

**Separate real-time clocks from monotonic clocks:** comparing Unix `exp` requires a UTC wall clock; measuring **elapsed cache/timeout durations** should use a monotonic clock to avoid bugs when the OS clock adjusts. A test harness can provide **two independent time sources**.

## 4. Unit testing token status at the Authorization Server

With opaque tokens, the AS typically keeps metadata records rather than JWT claims. The pure function below expresses the core logic to illustrate testing:

```typescript
type TokenRecord = {
  notBefore?: number;
  expiresAt: number;
  revoked: boolean;
};

function isActiveAt(record: TokenRecord | null, nowSeconds: number): boolean {
  if (record === null) return false;
  if (record.revoked) return false;
  if (record.notBefore !== undefined && nowSeconds < record.notBefore) {
    return false;
  }
  return nowSeconds < record.expiresAt;
}
```

In real environments, the AS must **validate metadata types and integrity** before calling this function, while also evaluating grant/account state, token class, introspection caller permissions, and other policies. The snippet above isolates the **expiration** core to prove boundary behavior clearly.

### Vitest example testing exact boundary seconds

```typescript
import { describe, expect, it } from "vitest";

const T0 = 2_000_000_000;
const EXP = T0 + 60;
const token: TokenRecord = {
  notBefore: T0,
  expiresAt: EXP,
  revoked: false
};

describe("AS token expiration boundary", () => {
  it("không active trước nbf", () => {
    expect(isActiveAt(token, T0 - 1)).toBe(false);
  });

  it("active đúng nbf nếu các điều kiện khác đúng", () => {
    expect(isActiveAt(token, T0)).toBe(true);
  });

  it("active ở giây ngay trước exp", () => {
    expect(isActiveAt(token, EXP - 1)).toBe(true);
  });

  it("inactive đúng exp, không chờ thêm một giây", () => {
    expect(isActiveAt(token, EXP)).toBe(false);
  });

  it("inactive sau exp", () => {
    expect(isActiveAt(token, EXP + 1)).toBe(false);
  });

  it("revoked trước exp cũng inactive", () => {
    expect(isActiveAt({ ...token, revoked: true }, T0 + 10)).toBe(false);
  });

  it("token không tìm thấy là inactive", () => {
    expect(isActiveAt(null, T0 + 10)).toBe(false);
  });
});
```

These tests assume **no leeway is applied**. If the AS has a different tolerance policy, tests must explicitly state the corresponding expectations. Never replace all tests with vague checks like "token roughly expires after one minute."

### Never use `iat` instead of `exp`

A common bug is writing `now - iat < configured_TTL` instead of using authoritative expiration metadata. The two expressions are equivalent only if the AS enforces a fixed TTL–`iat` contract. If the AS revokes or adjusts a token's lifetime, deriving from `iat` breaks. Tests should vary `expiresAt` independently of `issuedAt` to prove logic does not wrongly depend on `iat`.

## 5. Boundary test table for `exp`, `nbf`, and mistyped data

With `NBF=T0`, `EXP=T0+60`, and no leeway:

| Condition | AS expectation | Reason |
|---|---|---|
| `now=NBF-1` | `active: false`. | Not yet reached effective start time. |
| `now=NBF` | May be `active: true` if all other conditions pass. | Start boundary is inclusive of NBF. |
| `now=EXP-1` | May be `active: true`. | Not yet reached deadline. |
| **`now=EXP`** | **`active: false`**. | Reached exact expiration timestamp. |
| `now=EXP+1` | `active: false`. | Past expiration. |
| `revoked=true` at `now=EXP-30` | `active: false`. | Early revocation. |
| Missing token record | `active: false`. | No token recognized by AS. |
| Grant/Client disabled per policy | `active: false` if AS links this state. | Policy can render tokens inactive before `exp`. |

These test **state**, while **schema and consistency** of metadata must also be verified:

| Input data | What must be verified |
|---|---|
| `exp=2_000_000_060` as epoch seconds integer. | Interpreted in the right unit. |
| `exp="2000000060"` as a JSON string. | Never silently coerced to a number if contract requires number. |
| `exp=null`, negative, non-integer, or beyond safe integer bounds. | Reject malformed data; never grant access by guessing. |
| `nbf > exp`. | Detect nonsensical config; token has no valid window in this model. |
| Missing `exp` when contract mandates it. | Detect contract violation; never treat token as infinite. |
| `iat > exp` when system disallows it. | Alert/reject contradictory metadata per policy. |
| `active` is string `"true"` or number `1`. | Never accepted as Boolean `true`. |

**Note:** JSON does not support `NaN` or `Infinity` as valid values; tests should check whether parsers/adapters accidentally create them in memory. Rules like "mandatory `exp`" or "disallow `iat > exp`" are **system contracts** where applied; not all introspection fields are mandatory in RFC 7662.

## 6. Testing token issuance and `expires_in`

Clients typically receive the `expires_in` duration in the **token endpoint response**. Suppose the AS issues a token with a 60-second lifespan:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_RANDOM_VALUE",
  "token_type": "Bearer",
  "expires_in": 60,
  "scope": "orders:read"
}
```

The token response does not have to return `exp`. The AS can store `expires_at=T0+60` and return `exp=2_000_000_060` on introspection if permitted by contract. **Never take `expires_in` from a client-side token response as direct verification data at the RS.**

### Essential issuance test suite

1. **Matches configured TTL:** newly issued tokens have `expires_at > issued_at`, aligning with AS policy and time units.
2. **`expires_in` proper type and meaning:** if returned, it represents seconds, not milliseconds or epoch timestamps.
3. **Never return tokens before commit:** metadata store and indexes are written consistently before returning the token; immediate post-issuance introspection finds the record.
4. **TTL by Client/scope/audience policy:** sensitive-permission tokens can receive distinct lifetimes, verified against real configuration rather than assumptions.
5. **Network response timing:** Client does not treat `received_at + expires_in` as exact as internal `exp`; applies an appropriate renewal buffer.
6. **Edge values:** overly short/invalid TTL; expiration in the past; exceeding configured limits; AS handles per policy.
7. **Logging and caching:** token endpoint returns appropriate `no-store` directives and never records raw bearer tokens in logs, traces, or analytics.

### Test preventing seconds vs. milliseconds confusion

```typescript
const expiresInSeconds = 60;
const receivedAtMilliseconds = 2_000_000_000_000;

// Client chỉ ước lượng hạn theo đồng hồ cục bộ:
const estimatedExpiryMs =
  receivedAtMilliseconds + expiresInSeconds * 1000;

// Sai: receivedAtMilliseconds + 60
// Sai: dùng expiresInSeconds như Unix epoch.
```

For AS and RS, comparing `exp` requires **Unix epoch seconds** (or equivalent conversion). Testing both **seconds → milliseconds** and **milliseconds → seconds** catches bugs where code compiles and runs yet all tokens appear expired abnormally early or late.

## 7. Integration test: token issuance → introspection → API

An integration test should exercise the **full path** of an opaque token:

```mermaid
sequenceDiagram
    autonumber
    participant Test as Test runner / fake clock
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token Store
    participant RS as Resource Server
    Test->>AS: Đặt đồng hồ T0 và TTL=60 (test config)
    C->>AS: Xin opaque access token bằng grant hợp lệ
    AS->>DB: Commit token + expires_at=T0+60
    AS-->>C: access_token + expires_in=60
    C->>RS: GET /orders, Bearer token ở T0+59
    RS->>AS: POST /introspect
    AS-->>RS: active=true, exp=T0+60, aud, scope
    RS-->>C: Cho phép nếu đủ quyền
    Test->>AS: Đặt đồng hồ T0+60
    Test->>RS: Đặt đồng hồ T0+60 và làm rõ policy cache
    C->>RS: GET /orders, cùng token
    RS->>AS: Introspect lại nếu cần
    AS-->>RS: active=false
    RS-->>C: 401 Unauthorized, không trả dữ liệu
```

**Prerequisite:** the test environment has a way to control AS/RS clocks and TTLs, or a test-only internal interface. **Never add public clock-manipulation endpoints to production.** Without AS clock injection, integration tests can use short-TTL tokens carefully, while keeping exact boundary assertions in unit/component tests with fake clocks.

### Requests and responses to observe

RS sends introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_RANDOM_VALUE&token_type_hint=access_token
```

While the token remains valid, the AS may return:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "iat": 2000000000,
  "nbf": 2000000000,
  "exp": 2000000060
}
```

At exact `EXP`, typical response:

```json
{
  "active": false
}
```

**HTTP 200 from the introspection endpoint does not prove the token is valid.** The Boolean `active` field is the state conclusion to check; `active: false` must be rejected. The AS does not need to disclose metadata or specific reasons for inactive tokens.

### Key integration assertions

- **Nonexistent** or expired token → introspection returns `active: false` without disclosing private info.
- Newly issued and committed token → introspection finds state per **read-after-write** guarantee.
- Token with `active: true`, valid aud/scope, and unexpired → RS permits after checking business permissions.
- Expired token → RS **returns no data**, usually HTTP 401 with `WWW-Authenticate: Bearer`.
- Unexpired yet revoked token → RS still rejects.
- Unexpired token with wrong audience/scope → RS rejects for the right reason.
- **Never equate old token with new token** after refresh; match the exact access token being sent.

## 8. Testing Resource Server when introspection returns inconsistent metadata

Because `exp` is **optional per RFC 7662**, tests must express the **AS–RS contract**: whether the API requires `exp` or accepts online `active` evaluation without an absolute timestamp.

### Response test matrix

| Introspection response / scenario | RS expectation |
|---|---|
| HTTP 200 + `{"active": false}`. | Reject token; typically 401. |
| HTTP 200 + `{"active": true, "exp": 2000000060}` at `now=2000000059`, valid other metadata. | Passes time check; proceeds to audience/scope/permissions. |
| Same response at `now=2000000060`. | **Reject** because `exp` arrived; do not allow due to `active: true`. |
| `active: true`, `exp` is a string while contract requires number. | Deny access; flag data/protocol error. |
| `active: true`, missing `exp`, RS requires this field. | Deny access; integration contract alert. |
| `active: true`, missing `exp` yet RS permitted to trust online active. | May process current request after other checks; **never cache infinitely**. |
| Missing `active` or `active="true"`. | Deny access because no valid Boolean exists. |
| HTTP 401/403 from AS due to bad RS introspection credentials. | Deny access; classify RS↔AS error, never claim Client token expired. |
| HTTP 5xx, timeout, malformed JSON. | Deny access; dependency error may return 503. |

When `active: true` yet `exp` has passed, this indicates an AS data bug, cache bug, or clock skew. **Never fix this safely by turning off `exp` checks just to make tests pass.** Log the inconsistency and inspect clock sources/policies.

### HTTP 401, 403, and 503 must not be conflated

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

401 suits invalid/expired Bearer tokens; **403 Forbidden** suits valid tokens lacking scope or operation permissions. **503 Service Unavailable** can suit when the AS is unreachable for verification. Tests should check **HTTP status codes and absence of returned resources**, not merely error message strings.

## 9. Testing caching at the expiration boundary

When the RS caches `active: true`, there are two independent questions:

1. Is the stored introspection result **still within the cache TTL allowed by AS/RS**?
2. **Is the token still within its validity window** on the current request?

A cache entry still existing in memory does not automatically answer "yes" to both.

### TTL formula to test

When the AS allows caching and `exp` is trustworthy:

```text
remaining = max(0, exp - now)
effective_ttl = min(
    local_cache_ttl,
    AS_permitted_cache_ttl,
    remaining
)

if AS_response_has_no_store:
    do_not_cache()
```

`AS_permitted_cache_ttl` is a limit from HTTP cache directives/contracts if provided by the AS, **not a mandatory RFC 7662 field**. Without `exp`, only cache under a finite TTL from an authoritative policy, or do not cache.

### TTL test table with `now=2000000040`, `exp=2000000060`

| Local TTL | AS permitted | Token remaining | Max effective TTL |
|---|---|---|---|
| 60 seconds | 60 seconds | 20 seconds | **20 seconds**. |
| 10 seconds | 60 seconds | 20 seconds | **10 seconds**. |
| 60 seconds | 5 seconds | 20 seconds | **5 seconds**. |
| 60 seconds | `Cache-Control: no-store` | 20 seconds | **No caching**. |
| 60 seconds | 60 seconds | 0 seconds | **0 seconds**; do not use active cache. |

If the RS applies a 2-second safety margin, TTL may be **shorter** than the table above. A safety margin never "extends" `exp`.

### Cache tests that must not be skipped

- Cache hit at `exp - 1` can be used **if** the result remains policy-valid and other constraints pass.
- At exact `exp`, a cache hit **must not** allow the token.
- AS returns `no-store` → no positive cache entry after the request.
- Timeouts/HTTP 5xx/malformed JSON responses **must never be cached as `active: true`**.
- A cache entry for `orders-api` must not grant access on `payments-api`; **every route must verify audience and scope**.
- Cache keys never log raw bearer tokens; isolate issuer/tenant and RS context by design.
- Positive cache entries are reused only within defined windows; never "stale-while-error" indefinitely during AS outages.
- If RS uses monotonic time for TTLs, also test wall-clock adjustments to catch errors when checking `exp`.

### Simulating a cache bug

```text
T0+40: AS -> active=true, exp=T0+60
T0+40: RS đặt cache TTL=60 giây (SAI)
T0+61: Client gọi lại API, RS lấy cache active và trả 200 (SAI)

Thiết kế đúng:
T0+40: TTL hiệu dụng <= 20 giây
T0+60: Token phải bị từ chối, dù cache chưa bị dọn vật lý
```

Tests should simulate both **cache TTL** and **cache entry consumption**. Testing only that a cache eviction job runs on schedule without testing middleware expiration checks can still leak requests near the boundary.

## 10. Testing early revocation and its interaction with expiration

**Expired** is a time-driven state; **revoked** is a state where the AS actively invalidates the token. An unexpired token can already be revoked.

### Revocation matrix

| Time / state | Expectation |
|---|---|
| Token has `exp=T0+60`, revoked at `T0+10`. | Subsequent introspection returns inactive per revocation policy. |
| Token has `exp=T0+60` and unrevoked, checked at `T0+60`. | Inactive because expired. |
| Token revoked then reaches `exp`. | Remains inactive; never "flips back" to active. |
| Token expired yet record remains in store. | Inactive; cleanup does not determine validity. |
| Revocation occurs while RS holds active cache. | Detection lag depends on TTL/invalidation; must satisfy defined **revocation commitment**. |

**Do not expect instant revocation at the RS if design permits a 30-second positive introspection cache without invalidation.** Proper tests either assert the max allowed lag or require a different architecture when faster reaction is needed.

### Testing RFC 7009

For the revocation endpoint, test caller authentication/authorization, ensuring tokens belong to the right Client/grant, responses do not disclose nonexistent tokens, and revocation events update Token Store state accurately. Prevent Clients from using an internal ID or another party's refresh token to revoke out-of-scope tokens.

After revocation, the AS must never return `active: true` just because the token record is not deleted yet. On the RS, if positive caching exists, test both unexpired-cache and expired-cache cases to measure **actual revocation lag**.

## 11. Testing refreshes and new tokens after old tokens expire

**Expired access tokens never come back to life.** Clients can request new access tokens via valid refresh tokens if supported by grant/AS policy, or execute another grant. **Refresh tokens are never sent to the RS.**

### Valid test sequence

```text
1. AS phát access_token_A: exp=T0+60.
2. Ở T0+59, RS có thể chấp nhận A nếu đủ audience/scope.
3. Ở T0+60, RS từ chối A.
4. Client dùng refresh_token hợp lệ tại AS nếu được phép.
5. AS cấp access_token_B với thời hạn và metadata riêng.
6. RS chấp nhận B nếu đang active và đủ quyền.
7. RS vẫn từ chối A, kể cả sau khi B được cấp.
```

### Client tests needed

- **Early renewal:** Client schedules using `expires_in` and a safety margin, avoiding sending up to the last second without race handling.
- **Single-flight refresh:** multiple concurrent requests hitting a near-expired token do not trigger parallel refreshes causing refresh token rotation reuse.
- **Expired/revoked refresh token:** token endpoint properly rejects the grant; Client stops sending expired access token A.
- **Lost response after rotation:** AS may have consumed old refresh token yet the new-token response was lost; test Client handling without blind retries.
- **Changed scope/audience on new token:** never assume B keeps all of A's permissions if AS policy changed.
- **HTTP 401 vs. 503:** Client does not loop infinitely on refresh/re-login whenever AS introspection is temporarily unavailable.

### Races at the boundary

A Client might send a request at `T0+59` that reaches the RS at `T0+60`. If RS/AS evaluates the token once expired, **rejecting the request is valid**, even though the Client thought it sent before expiration.

Tests should control **the exact time the RS verifies**, rather than using the Client's send timestamp as the final verdict. Do not assume a request started before expiration must always finish successfully past expiration; that requirement is a separate policy if designed into the system.

## 12. Testing skewed clocks and leeway windows

A system with AS, RS, and gateways across multiple nodes must test both **clock drift** and **clock adjustments**.

| Simulation | Risk uncovered | Design expectation |
|---|---|---|
| AS clock runs 10s faster than RS. | AS returns inactive while RS still thinks token hasn't reached `exp`. | RS respects AS conclusion; never self-authorizes. |
| RS clock runs 10s faster than AS. | RS sees `exp` passed even though AS may return active. | Enforces conservative check/leeway per explicit policy; never allows by default. |
| AS clock stepped significantly backward. | AS might treat expired tokens as unexpired if relying solely on bad clock. | Monitor clocks and check anomalies; test operational alerts. |
| RS clock stepped forward. | RS rejects early; wall-clock caches misbehave. | Use appropriate clock for TTL, check drift. |
| Clock skew equal to allowed tolerance. | `<` vs. `<=` bugs at the boundary. | Test right before, exactly at, and right after configured limit. |
| Timezone/DST change. | Bugs when using local time instead of UTC Unix epoch. | Compare `exp` in UTC epoch; never use locale time strings. |

**Example:** if the system allows **no** leeway, `now >= exp` causes rejection. If policy permits a small leeway to absorb offset, tests must state exactly "how long is allowed, on which component, and its impact on revocation," never inferring that RFC 7662 grants a fixed "grace period" for opaque tokens.

### Tests must separate two clock types

A bug occurs if an app compares a **monotonic clock** directly against Unix epoch `exp`; both have different origins. Conversely, using wall-clock to measure TTL can be skewed by NTP adjustments. Tests should define separate clock abstractions for:

```text
wallClock.nowEpochSeconds() -> dùng kiểm exp/nbf
monoClock.elapsedSeconds()  -> dùng đo TTL/timeout
```

When shifting the wall clock mid-test, **elapsed time** must not jump if only simulating a clock adjustment. This uncovers caches misbehaving when the OS clock resynchronizes.

## 13. Testing consistency, concurrency, and downtime

### 13.1. New token unseen by replica

AS just committed an opaque token to primary and returned it to the Client, yet introspection reads from a lagging replica:

```text
T0:        token row được commit ở primary
T0+0.01s:  Client gọi RS bằng token mới
T0+0.02s:  Introspection đọc replica cũ -> không thấy row
T0+0.50s:  Replica mới đồng bộ
```

If the system requires **tokens to work immediately after issuance**, tests must prove the read path satisfies **read-after-write** or equivalent consistency. Never fix this by having the AS return `active: true` when a token is not found or having the RS skip checks on first request.

### 13.2. Revoked yet replica still holds active data

Conversely, AS just marked revoked on primary while introspection reads an old replica. The RS may keep seeing active. Tests must measure lag and verify read routing, invalidation, replication, or caches satisfy the **revocation SLA**.

### 13.3. Concurrent requests right at `exp`

Send a burst of requests across `EXP-1` to `EXP+1`, using a fake clock and barriers to control when AS/RS verify. Assertions:

- No request **verified after `EXP`** receives permission based on an expired token.
- No "extra life window" is created by a node caching active longer than policy.
- No race between updating lifetime/revocation and reading state breaks committed consistency.
- No addition/multiplication overflow or unit-mismatch errors occur.

Requests **verified before `exp` that keep executing business logic past `exp`** require a specific authorization-timing policy: usually checked at request start, though one cannot assume all services re-check mid-long-task. Write tests aligned with the **permission-decision timestamp** the system promises, not when the response returns.

### 13.4. AS, database, or introspection endpoint temporarily unavailable

| Injected fault | What must AS/RS do? |
|---|---|
| Token Store timeout. | Never fabricate `active: true` from missing data; report observable dependency error. |
| AS returns HTTP 5xx for introspection. | RS fails closed if no permitted unexpired cache exists; may return 503. |
| AS rejects RS introspection credentials. | Deny access; classify RS↔AS config error rather than expired token. |
| Truncated JSON response or mistyped `active`. | Deny access; log protocol error, never coerce types. |
| Cache holds a valid active entry and policy allows during AS errors. | Can use within TTL; still checks `exp` and other permissions. |
| Cache TTL expired, old token looks valid per Client. | Deny access; never trust Client claims. |

**Fail closed** means denying resources when valid verification evidence is missing; **it does not mean every failure must return 401**. Tests should distinguish 401 for invalid credentials, 403 for insufficient permissions, and 503 for unavailable introspection dependencies.

## 14. Reproducible test harness architecture

A good test harness separates four concerns instead of sharing one clock and one stub "returning active":

```text
TestHarness
  ├── asClock (wall-clock epoch seconds)
  ├── rsClock (wall-clock epoch seconds)
  ├── cacheClock (monotonic elapsed time)
  ├── tokenStore (in-memory / ephemeral database)
  ├── fakeIntrospectionTransport (success, timeout, 5xx, malformed)
  ├── authorizationPolicy (audience, scope, tenant, object permission)
  └── requestRecorder (status, leaked headers, AS call count)
```

### Example TTL test using fake clock

```typescript
type CacheInput = {
  exp: number;
  now: number;
  localTtl: number;
  asPermittedTtl: number;
  noStore: boolean;
};

function positiveCacheTtlSeconds(input: CacheInput): number {
  if (input.noStore) return 0;
  const remaining = Math.max(0, input.exp - input.now);
  return Math.max(0, Math.min(
    remaining,
    input.localTtl,
    input.asPermittedTtl
  ));
}

// Ví dụ cho một phản hồi đã được xác minh thành công:
import { expect, it } from "vitest";

it("TTL không được vượt thời gian còn lại", () => {
  expect(positiveCacheTtlSeconds({
    exp: 2_000_000_060,
    now: 2_000_000_040,
    localTtl: 60,
    asPermittedTtl: 60,
    noStore: false
  })).toBe(20);
});

it("AS no-store thì không cache", () => {
  expect(positiveCacheTtlSeconds({
    exp: 2_000_000_060,
    now: 2_000_000_040,
    localTtl: 60,
    asPermittedTtl: 60,
    noStore: true
  })).toBe(0);
});
```

**Note:** the function is a **simplified example** computing TTL only after `exp`, TTL bounds, and caching permission are validated. Production must check data types, negative/anomalous values, real cache directives, clock skew, and network latency accounting. Never put Client-supplied values into `exp` and treat them as authoritative token deadlines.

### Tests independent of real time

Avoid writing:

```text
issue token TTL 60s
sleep(61s)
assert 401
```

Replace with:

```text
set AS clock = T0
issue token TTL = 60s
set AS clock = T0 + 59; set RS clock = T0 + 59
assert active and authorized if other policies pass
set AS clock = T0 + 60; set RS clock = T0 + 60
assert inactive and API denies access
assert no cache hit can override expiration
```

The result runs fast and catches **exact equality boundary** bugs that `sleep`-based tests easily miss.

## 15. Minimum end-to-end matrix before production

A concise yet risk-complete test suite for `orders-api`, expected audience `api://orders`, required scope `orders:read`:

| Group | Test | Expected result |
|---|---|---|
| **`exp` boundary** | Before, at, after `exp`. | Only accepted before `exp` if other conditions pass. |
| **`nbf` boundary** | Before, at, after `nbf`. | Rejected before `nbf`; from `nbf` onward, evaluate other conditions. |
| **Inactive** | `active: false` before `exp`. | Reject token. |
| **Schema** | `active="true"`, string `exp`, missing mandatory contract fields. | Deny access. |
| **Missing `exp`** | AS omits `exp` while system permits trusting online active. | Process per policy; never cache indefinitely. |
| **Audience** | Unexpired token with `aud=api://payments`. | Reject wrong API. |
| **Scope** | Unexpired token missing `orders:read`. | Reject insufficient permissions. |
| **Object** | Right scope/audience yet no permission on order 42. | Business rejection. |
| **Cache** | Active cache when token has little time left. | Never cache past `exp`. |
| **Cache policy** | AS returns `Cache-Control: no-store`. | Do not cache introspection. |
| **Revocation** | Revoked early. | AS inactive; RS rejects per TTL/invalidation commitment. |
| **Refresh** | Token A expired, valid token B issued. | A stays rejected, B evaluated independently. |
| **Client clock** | Client renews early, in-flight request crosses boundary. | Never rely on Client request start timestamp. |
| **Drift** | Controlled AS/RS clock skew. | Follows leeway policy; never fails open. |
| **Infrastructure** | AS timeout/HTTP 5xx/wrong credentials. | Deny access; separate service errors from token errors. |
| **Storage** | Replica lag after issuance/revocation. | Detected and meets consistency/SLA commitments. |
| **Concurrency** | Multiple requests at `exp` and concurrent cache invalidation. | No request verified past expiration is allowed. |
| **Secret protection** | Logs/traces/errors and cache keys on expired/errored tokens. | Never leak raw bearer tokens, refresh tokens, or introspection credentials. |

### Suggested assertions beyond HTTP status

Do not check only `response.status === 401`. Also verify:

- **No protected data** or unauthorized business side effects.
- RS introspection call count matches cache policy; no wrong cache hits.
- No fake `active: true` when AS cannot query the Token Store.
- State freshness after revocation meets measurable targets.
- Appropriate `WWW-Authenticate` content; never forward internal AS credential challenges to the Client.
- Logs/audits have correlation IDs yet **no raw bearer tokens**.
- Every route still checks right audience/scope/tenant even after passing expiration tests.

## 16. Anti-patterns that often make expiration tests misleading

| Anti-pattern | Why dangerous | Fix |
|---|---|---|
| Waiting via `sleep` hoping token expired. | Slow, time-skewed, misses exact `now == exp`. | Use fake clocks and boundary tests. |
| Unit tests pass yet no introspection integration tests. | Misses commit/replica/schema bugs and HTTP handling. | Test end-to-end from issuance to RS, with DB/transport tests. |
| Using fake JWTs and calling an opaque token's `exp` parser. | Test does not reflect real opaque tokens. | Store state at AS; RS introspects and handles metadata. |
| Checking only `active` while skipping contract-required `exp`. | Can allow expired tokens via inconsistent responses/caches. | Check all required time metadata. |
| Comparing `Date.now()` milliseconds with `exp` seconds. | Every token may be mis-evaluated. | Align units; test fixed constants. |
| Fixed cache TTL regardless of `exp`. | Lets tokens live past expiration. | Cap TTL by token limit, cache directives, and policy. |
| Mocking AS to always return `active: true` for all tokens. | Proves nothing about expired/revoked handling. | Stateful stub with controllable clock. |
| Assuming 401 from introspection endpoint means token expired. | RS credentials or AS may be misconfigured. | Layer RS↔AS and Client↔RS errors separately. |
| Checking only 401 without verifying data/side effects. | Request might mutate data before returning error. | Assert zero unauthorized access/mutations. |
| Assuming refresh revives the old token. | Misses expired-token reuse. | Verify A and B are two distinct credentials. |
| Testing instant revocation when cache allows lag. | Tests wrong architecture requirement or hides real risk. | Define and measure revocation SLA. |
| Mocking one shared clock across all nodes. | Misses drift or timezone bugs. | Test AS clock, RS clock, and monotonic cache separately. |
| Running tests only with maximum Client permissions. | Misses active tokens lacking scope/audience. | Separate authorization tests from expiration tests. |

## 17. Completion checklist and key takeaways

Before marking an implementation "expiration-tested," verify:

1. **Clear invariants:** expired tokens are unused; exact boundary condition per policy is `now >= exp`.
2. **Fake clocks or time control:** tested right before/at/after `exp` and `nbf`, independent of `sleep`.
3. **Both AS and RS tested:** AS computes `active` from authoritative state; RS parses introspection strictly and fails closed.
4. **`expires_in` and `exp` distinguished:** Client handles second durations; RS checks absolute timestamps when provided.
5. **Missing/bad schema tested:** Boolean `active`, time metadata, and AS–RS contract-required fields.
6. **Cache tested:** obeys `no-store`, finite TTL, never uses positive cache past `exp`, measures revocation lag.
7. **Revoked tested separately from expired:** unexpired tokens are still rejected if revoked by AS.
8. **Refresh tested:** old tokens never revive; new tokens have distinct lifetimes/scopes; clients never retry infinitely.
9. **Clock skew and concurrency tested:** same-second boundaries, cross-node skew, races with cache/invalidation, and verification timestamps.
10. **Fault tolerance tested:** AS/DB timeouts or broken JSON never turn into allow; dependency errors differ from credential errors.
11. **Non-expiration policies tested:** right audience, scope, issuer/tenant, sender-binding if present, and resource permissions.
12. **Safe observability:** latency/denial rate metrics, traces/correlation without raw tokens or sensitive credentials.

**Core takeaway:** With opaque access tokens, **testing expiration means testing a distributed decision**, not just comparing two numbers. The AS holds authority to determine `active`; the RS must verify trusted evidence alongside audience, scope, and business permissions; caches and clocks can skew when new states become visible. A good test suite **controls time, injects faults, tests exact boundaries, and proves the system never grants access once evidence has expired**.

### Standard references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7519 — JSON Web Token (JWT), time claims when comparing](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
