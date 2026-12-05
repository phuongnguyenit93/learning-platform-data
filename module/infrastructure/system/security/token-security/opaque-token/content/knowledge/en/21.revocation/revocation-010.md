# Post-Revocation Verification

**Chapter:** Revocation  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

**Revocation** is the operation requesting the **Authorization Server (AS)** to invalidate an issued credential prior to or independently of when it expires naturally. For **opaque access tokens**, current state resides on the AS side or in a state store controlled by the AS; the **Resource Server (RS)** typically queries the AS using **token introspection (RFC 7662)** to learn whether a token remains active.

After a Client or authorized party sends a revocation request, the crucial question is not just **"did the revocation endpoint return HTTP 200?"**, but **"is the old token still accepted at any access point, for how long, and how do we prove it?"** An HTTP 200 response from the revocation endpoint **does not disclose whether the original token existed or was active**. Moreover, when RSs cache introspection results or the AS uses asynchronous replicas, there can be a **revocation state propagation lag** that must be measured and controlled.

This lesson walks through **post-revocation verification** end-to-end: confirming state at the AS, reading `active: false` via introspection, re-probing at the RS/gateway, measuring caches and revocation latency, checking refresh tokens and related access tokens, simulating race conditions, network errors, replication, and then designing a repeatable test suite. Principles apply to the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module: distinguishing opaque tokens from JWTs, checking audience, scope, expiration, revocation, caching, and **failing closed**.

## 1. After revocation, what must be verified?

Imagine Client `orders-web` holds an opaque access token `A` to call `orders-api`. The token is scheduled to expire in 10 minutes, yet the employee logs out or the system detects the token leaked at minute two and decides to revoke.

A complete verification journey spans **multiple layers**, not just a single API call:

| Layer | Question after revocation | Verification evidence |
|---|---|---|
| **Revocation endpoint** | Did the AS process the valid request? | Response per **RFC 7009**; distinguishes success from auth/protocol/infra errors. |
| **AS state store** | Was the record/grant transitioned to an invalid state? | Authoritative state committed; verifies the right token or token group to revoke. |
| **Introspection** | Does an authorized AS query still receive `active: true`? | For revoked tokens with full state visibility: **`active: false`**. |
| **Resource Server** | Does re-sending the old token to the API still grant data? | Token rejected per policy, usually **401**; zero unauthorized data or side effects. |
| **Gateway/cache/replica** | How long after revocation do all verification points notice? | Maximum measured latency sits within the defined **revocation SLA**. |
| **Related credentials** | Does revoking the access token affect refresh tokens/grants/other tokens? | Result matches the AS's **cascade policy**, no guessing. |
| **Audit/monitoring** | Can incidents be investigated without leaking tokens? | Has trace IDs, timestamps, and conclusions; **never logs raw bearer tokens**. |

**The definition of success must tie to architectural policy.** If the system allows RSs to use positive introspection caches for 15 seconds, you cannot blindly promise every RS rejects the token the exact millisecond revocation commits. For very sensitive APIs, design reliable invalidation, ultra-short caches, or online state checks.

### Three states not to confuse

- **Token expired:** reached/passed `exp` or `expires_at` per AS clock/policy.
- **Token revoked:** proactively invalidated by AS/authorized subject, potentially occurring **before** `exp`.
- **Unable to verify:** AS/DB/network error; no fresh proof exists that the token is active **or** inactive.

For the RS, both expired and revoked lead to **denying authorization**, yet network errors must be handled as **dependency failures** instead of self-describing them as revoked tokens.

## 2. Components and end-to-end verification flow

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / bên được phép thu hồi
    participant AS as Authorization Server
    participant Store as Token Store
    participant RS as Resource Server / Gateway
    C->>AS: POST /revoke, token=A, xác thực Client
    AS->>AS: Xác thực và kiểm quyền thu hồi
    AS->>Store: Commit trạng thái A đã bị thu hồi
    Store-->>AS: Đã ghi có thẩm quyền
    AS-->>C: HTTP 200 theo RFC 7009
    C->>RS: GET /orders với Bearer A (kiểm thử lại)
    alt RS introspect online hoặc cache đã invalidated/hết hạn
        RS->>AS: POST /introspect A, xác thực RS
        AS->>Store: Đọc trạng thái A
        Store-->>AS: Revoked
        AS-->>RS: HTTP 200, active=false
        RS-->>C: 401, không trả dữ liệu
    else RS còn positive cache được chính sách cho phép
        RS->>RS: Đánh giá TTL và các ràng buộc
        RS-->>C: Hành vi theo cửa sổ cache đã cam kết
    end
```

**Note two independent authentication types:**

1. **Client → revocation endpoint:** Client/caller authorized by AS to revoke credentials per RFC 7009 and policy.
2. **RS → introspection endpoint:** RS/gateway uses its own credentials and permissions to check token state via RFC 7662.

Do not use the RS's introspection credentials to arbitrarily revoke another Client's tokens; likewise do not accept a Client-supplied `active: false` response as official proof.

### Check three points in order

1. **Revocation request processed per protocol.** This is the first condition, yet does not prove state reached all caches and replicas.
2. **AS/introspection no longer recognizes the token.** A trusted query, free of unintended caching, must observe the token inactive once revocation state takes effect at the authoritative source.
3. **Protected RSs/gateways deny resources with the old token.** Measure time until this outcome is consistent per policy.

A test that only calls `POST /revoke` and asserts HTTP 200 **is not yet a complete post-revocation verification test**.

## 3. Setting up test data and success criteria

To avoid results depending on real live tokens or system time, create **dedicated fixtures for the test environment**:

```text
Issuer:             https://auth.example.test
Client:             orders-web
Resource Server:    orders-api
Expected audience:  api://orders
Granted scope:      orders:read
Token A:            opa_TEST_RANDOM_A        # Giá trị giả minh họa
Token B:            opa_TEST_RANDOM_B        # Token độc lập, không bị thu hồi
Issued at:          T0 = 2_000_000_000 (Unix epoch seconds)
Expires at:         T0 + 600
Revoked at:         T0 + 120 (trong bài kiểm thử)
RS positive TTL:    20 giây, nếu AS cho phép
SLA thu hồi:        Giá trị do hệ thống đặt, ví dụ <= 20 giây
```

All parameters are **illustrative data**, never automatically becoming a commitment for a production system. A 20-second SLA value only makes sense if all caches, replicas, invalidations, and network paths can meet it.

### Prerequisites

- AS issued token `A` via a **valid grant**, with metadata committed and introspectable.
- Prior to revocation, `A` is **`active: true`**, prior to `exp`, has matching audience/scope, and holds business permissions on the chosen endpoint.
- Token `B` shares or differs in subject depending on scenario yet **is controlled separately**, used to catch accidental over-revocation.
- The test harness can control **clocks, Token Store, cache configs**, and introspection responses; test environments never emit real production credentials.
- The system clearly defines whether revocation targets a **specific token**, **entire grant**, or **token family** so tests avoid arbitrary expectations.

**Crucially:** verifying **before revocation** is essential. If `A` was already expired or had the wrong audience from the start, the test will only see 401 after revoking without proving revocation worked.

## 4. Verifying responses from the revocation endpoint per RFC 7009

RFC 7009 describes the **OAuth 2.0 Token Revocation Endpoint**, typically called by Clients via HTTP POST with an `application/x-www-form-urlencoded` body.

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_TEST_RANDOM_A&token_type_hint=access_token
```

In the example:

- `token` is the parameter holding the **credential to revoke**; must be sent confidentially over HTTPS.
- `token_type_hint` is a **token type hint**, not proof the token matches that type or exists.
- Client authentication/authorization must follow AS registration and policy; **public Clients** may have different identification mechanisms than confidential Clients, yet must never use `client_id` as a password.
- Never place tokens in URLs, query strings, access logs, or arbitrary headers merely for debugging convenience.

### What does a success response mean?

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

According to RFC 7009, the server returns **HTTP 200** when the revocation request is processed successfully; **invalid or unrecognized tokens may also receive HTTP 200**. Success responses need no token status info body. This prevents turning the revocation endpoint into a tool to probe which tokens exist.

Hence, **HTTP 200 neither proves the token was ever active**, nor **proves every RS has forgotten cached state**. Revocation conclusions must be verified at the AS/introspection and via subsequent API requests.

### Errors to distinguish

| Case | Result to check | Must NOT infer |
|---|---|---|
| Revoke active token, valid caller. | HTTP 200 and token state invalidated per policy. | All RS caches cleared immediately. |
| Revoke nonexistent/already revoked token. | HTTP 200 per existence non-disclosure principle. | Token existed and was just revoked for the first time. |
| Missing `token` parameter or malformed request. | Protocol error such as `invalid_request`. | Token exists or does not exist. |
| Unrecognized `token_type_hint` or mismatch with token type. | AS does not treat hint as proof of token type; may ignore hint and check supported types. `unsupported_token_type` applies when **token type is truly unsupported for revocation by AS**. | Token is definitely invalid solely due to hint. |
| Wrong Client authentication or caller lacks permission. | Rejected per AS authentication/authorization policy. | Token was revoked. |
| AS returns HTTP 5xx, timeout, connection reset. | **Unknown outcome** if response lost/write incomplete. | Revocation definitely succeeded or failed. |

**Never design the API to return detailed reasons for an unfamiliar token** like "token ID exists but belongs to Client X." Authorize revocation operations and restrict disclosed details in both errors and audits.

## 5. Checking authoritative state at the Authorization Server

When the AS stores opaque tokens in the Token Store, revocation can be implemented via `revoked_at`, a status flag, a revoked grant record, or credential deletion per policy. OAuth mandates no single internal schema.

### Example record before and after revoke

Before:

```json
{
  "token_lookup_digest": "HMAC_LOOKUP_TAG_DEMO",
  "token_id": "token-A-internal-id",
  "client_id": "orders-web",
  "audiences": ["api://orders"],
  "scopes": ["orders:read"],
  "expires_at": "2033-05-18T03:33:20Z",
  "revoked_at": null
}
```

After:

```json
{
  "token_lookup_digest": "HMAC_LOOKUP_TAG_DEMO",
  "token_id": "token-A-internal-id",
  "client_id": "orders-web",
  "audiences": ["api://orders"],
  "scopes": ["orders:read"],
  "expires_at": "2033-05-18T03:33:20Z",
  "revoked_at": "2033-05-18T03:25:20Z"
}
```

Both records are **illustrative internal schemas**, not standard RFC 7009/7662 JSON. HMAC tags are also not raw tokens; the AS must still protect lookup keys and restrict data store permissions.

### Post-commit invariant

```text
function is_active(record, now):
    if record missing:
        return false
    if record.revoked_at is not null:
        return false
    if record.expires_at is present and now >= record.expires_at:
        return false
    if record.not_before is present and now < record.not_before:
        return false
    if grant_or_policy_denies(record):
        return false
    return true
```

Once `revoked_at` state has committed, **a fresh evaluation at the authoritative source must never return `active: true`** for the same token `A` merely because `exp` remains in the future.

### Storage/transaction checks to have

1. **Look up the exact token** via reliable index/lookup tag; never revoke other tokens sharing a prefix or subject.
2. **Verify caller revocation permission** before mutating records; do not merely check that caller knows internal `token_id`.
3. **Write state atomically** and prevent partial transactions from creating conflicting grant/refresh-token-family states.
4. **Re-read from the authoritative source** post-commit in tests; if reading replicas, account for replication lag.
5. **Never reactivate during data cleanup or job reruns**; a revoked token must not return to active due to stale state synchronization.
6. **Controlled auditing:** store timestamp, authenticated actor, internal target, and categorized reason without logging raw access tokens.

**Deleting records** is one way to make tokens unfindable; however, if the system needs auditing, replay detection, or grant-level revocation, keeping a status flag until retention ends may be preferable. **A record still existing does not mean the token remains active**.

## 6. Verifying via introspection: `active: false`

With opaque access tokens, **the RS cannot self-decode revocation state from the token string**. Common verification calls the AS via **RFC 7662** using the RS's own credentials:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_TEST_RANDOM_A&token_type_hint=access_token
```

Once token `A` is revoked and the AS source observes the new state, typical response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**Do not confuse the two HTTP 200s:**

- **HTTP 200 from revocation endpoint:** revocation request processed per RFC 7009; does not disclose token existence.
- **HTTP 200 from introspection endpoint + `active: false`:** AS does not recognize the token as active for the querying party at evaluation time.

`active` is a **required Boolean in a valid introspection response**. A string value `"active": "false"` is not equivalent to `false`; the RS must strictly validate schema. The AS may omit other metadata for inactive tokens to avoid disclosing identifiers and permissions.

### Inactive is not necessarily caused solely by revocation

An `active: false` outcome can stem from:

- token **expired**;
- token **revoked**;
- token **nonexistent**;
- token not yet valid or violating AS policy;
- AS **not permitted to disclose** the token as active to the introspecting party.

Therefore, to **prove revocation worked**, tests should create an **active, unexpired** token, confirm `active: true` beforehand, revoke, then verify `active: false` once state takes effect. If the token was already expired from the start, `active: false` **cannot prove** the revocation operation was the cause.

### Introspection errors are not negative results

If the AS returns HTTP 401 due to wrong RS credentials, HTTP 5xx, timeout, or invalid JSON, that is a **verification error**; never infer the token was revoked or conversely active. The RS must **not authorize** when lacking fresh evidence or a permitted valid cache.

## 7. Re-sending the old token to the Resource Server

This is the critical step because the goal of revocation is **preventing the token from being used to access APIs**, not merely updating a database column.

Before revocation:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_TEST_RANDOM_A
```

If the token is active, matches audience `api://orders`, carries `orders:read`, and has permission on order 42, the RS may return HTTP 200 with data.

Once revocation is observed per contract:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

The RS must **return zero protected data**, execute no unauthorized business mutations, and never fall back on old scopes to continue allowing access.

### Do not assert HTTP status codes alone

A test suite should verify:

- The API returns an appropriate error when re-presenting token `A` past the revocation effective time.
- **Zero sensitive data payloads** in the body or headers.
- **Zero unauthorized side effects**; e.g., no extra orders created, refunds issued, or business events emitted after the rejection decision.
- The `WWW-Authenticate` header leaks no raw tokens, subjects, or sensitive revocation causes.
- An independent valid token `B` outside the revoked group **is still accepted if other conditions hold**.

### Audience and scope still must be verified

Token `A` could be rejected at `payments-api` **even before revocation** due to wrong audience. A test calling only a wrong-audience endpoint post-revocation produces a **false positive**: thinking it verified revocation worked when the request was already rejected beforehand.

To test properly, use a route `A` **was permitted to call before revocation**, while keeping separate negative tests for wrong audience, missing scope, `exp`, and business permissions.

### Gateways are also verification points

If an API Gateway exists, determine:

- Does the gateway introspect and validate tokens for backends?
- Does the gateway merely forward `Authorization` for backend RSs to verify themselves?
- Do both maintain separate caches/verification?

Tests must probe **every actual token-accepting point**, including other routes, direct backend paths (if exposed), and gateway caches. Never allow bypassing the gateway with Client-asserted identity headers.

## 8. Introspection caches and revocation latency

When RSs or gateways cache `active: true`, the AS committing revocation **does not automatically purge every cache entry across RSs**. Example:

```text
T0+100: RS introspect A -> active=true; cache 20 giây
T0+105: AS commit revocation A
T0+106: RS nhận GET /orders với A
T0+120: Cache RS hết TTL (nếu tính từ T0+100)
T0+121: RS introspect lại -> active=false
```

If policy **permits a 20-second positive cache**, the RS relying on cached data at `T0+106` is an **accepted risk window**, not to be described as an instant revocation guarantee. If the system goal is "revocation effective in 2 seconds," a 20-second TTL **fails to meet it** unless backed by sufficiently fast, reliable invalidation.

### Cache TTL bounded by multiple factors

When the AS permits caching:

```text
remaining = max(0, exp - now)
effective_positive_ttl = min(
    local_max_cache_ttl,
    AS_permitted_cache_ttl,
    remaining,
    revocation_freshness_budget
)

if response_has_cache_control_no_store:
    do_not_cache()
```

`AS_permitted_cache_ttl` and `revocation_freshness_budget` are **policy/contract limits**, **not mandatory RFC 7662 fields**. If the AS does not return `exp`, the RS must rely on an explicitly defined finite TTL or introspect online; **never cache infinitely**.

**Important:** tokens can be revoked **earlier than `exp`**, so even if TTL never exceeds remaining lifetime, still evaluate **maximum revocation latency**. A 30-minute positive cache for a token with 60 minutes left is unsuitable if the revocation SLA is only 10 seconds.

### Testing invalidation with push events

If the AS sends token-revoked events to gateways/RSs:

1. Pre-cache `active: true` for token `A`.
2. AS commits revocation and emits a trusted event with ID/correlation.
3. RS receives the event and deletes/marks invalid the related entry.
4. Next request with `A` is rejected; verify no stale entry reuse.
5. Test **delayed, duplicate, out-of-order, or disconnected** events.

An unauthenticated event or one containing solely a Client-supplied `token_id` **cannot be trusted by default**. In multi-tenant/multi-issuer systems, cache keys and events must bind trust domains; never mistakenly evict another tenant's tokens.

### Never use unbounded stale-while-error

When AS introspection times out, the RS may continue using a cached result **still within TTL and permitted for error fallback** per policy. Yet once the cache passes TTL, never **fail open** and extend `active: true` merely to keep the API available.

## 9. Revoking access tokens vs refresh tokens or grants

To verify accurately, know the **revoked target** and **credential linkage policy**.

| Operation | Mandatory/verifiable expectation | What NOT to assume by default |
|---|---|---|
| **Revoke access token A** | A is no longer recognized by AS; RS stops accepting after sync/cache window. | Refresh token of the same grant is automatically revoked. |
| **Revoke refresh token R** | R can no longer request new access tokens. | All issued access tokens immediately turn inactive across all RSs, if AS did not design cascade. |
| **Revoke entire grant** | Credentials under grant affected per policy; no new tokens from that grant. | Only one specific token is impacted. |
| **Revoke token family on refresh reuse detection** | Track/revoke defined token group to prevent takeover. | Every other Client or independent grant is revoked. |
| **Client logout** | Clears sessions/credentials per app flow and AS policy. | Browser logout always means AS revoked all access tokens. |

RFC 7009 defines linkage between refresh tokens and access tokens; actual enforcement depends on token type, AS capability, and policy. **Document the cascade contract explicitly instead of guessing from HTTP 200**.

### Linkage test matrix

Suppose `A1` and `A2` are two access tokens under grant `G1`, `R1` is `G1`'s refresh token, and `B1` belongs to independent grant `G2`:

| Scenario | What to verify |
|---|---|
| Revoke `A1` under policy revoking only specific access token. | `A1` inactive; `A2`, `R1`, and `B1` follow their own states/policies. |
| Revoke `R1`, policy cascades down to grant's access tokens. | `R1` cannot refresh; `A1`, `A2` inactive per contract, `B1` unaffected. |
| Revoke `G1` via admin function. | `G1` tokens/refreshes stop working or evaluate inactive per policy; `G2` independent. |
| Another party tries revoking token outside allowed Client/grant. | AS prevents caller mutating unauthorized state; response discloses no external token. |

**Never try sending a refresh token to the RS** to check revocation status. Refresh tokens are credentials sent to the **AS token endpoint**; RSs only accept access tokens meant for them.

## 10. Testing race conditions and event ordering

Revocation is a state transition occurring while requests may be mid-flight. Check **when the authorization decision occurs**, not just when requests start/finish.

### Request verified prior to revocation

```text
T1: RS introspect A -> active=true
T2: RS cho phép bắt đầu tác vụ tạo báo cáo
T3: AS commit revoke A
T4: tác vụ báo cáo từ T2 kết thúc
```

**Revocation does not automatically undo a previously permitted task.** If business rules require immediately halting long work after revocation, design **cancellation/re-authorization at critical steps**. You cannot rely solely on RFC 7009 to make all already-started side effects vanish.

### Request started before yet verified after revocation

```text
T1: Client gửi request với A
T2: AS commit revoke A
T3: RS kiểm A lần đầu qua trạng thái mới -> inactive
T4: RS từ chối, không xử lý nghiệp vụ
```

If the RS must check **online/fresh state**, the request at `T3` must be rejected. If the RS is permitted to use stale caches, verify exact **SLA and cache timing**; do not treat that as proof the AS failed to revoke.

### Concurrent revokes

Test two or more requests revoking `A` concurrently:

- Produces no conflicting state or "second revoke makes token active again."
- Responses follow RFC 7009's existence non-disclosure rule.
- Audits/counters distinguish "requests" from "actual state transitions" when needed.
- Independent token `B` remains unaffected.

### Race between refresh and revoke

For example, one process uses `R1` to refresh while another revokes `R1` or the entire grant. The AS must define **commit ordering and state invariants** so it never issues valid tokens from a revoked grant.

Tests should place barriers among "check refresh/grant," "commit revoke," and "commit new access token" to expose non-atomic transactions or check-then-act bugs. If a new token committed **before** revocation, it may require cascading per policy; if committing **after** entire-grant revocation, the AS must not mint new tokens from an invalidated grant.

## 11. Replication, restarts, and infrastructure failures

In a distributed AS, the **authoritative source** may have written revoked while introspection nodes still observe stale replicas or local caches.

| Scenario | What must be observed | Test goal |
|---|---|---|
| **Commit revoke on primary, read lagging replica** | Replica still shows `revoked_at=null`. | Measure lag and verify SLA; route reads/invalidations appropriately. |
| **AS restarts after commit** | Is the revocation record recovered? | Token `A` remains inactive; no state lost from RAM/cache. |
| **Network partition between AS node and Token Store** | Node does not know current state. | Never returns `active: true` by guessing. |
| **DB write timeout on revoke** | Uncertain whether transaction committed. | Client handles uncertain outcome; never reports "definitely revoked" without proof. |
| **Introspection receives HTTP 5xx** | No reliable `active` response. | RS fails closed when lacking valid cache. |
| **Cache invalidation message lost** | RS retains `active: true` cache until TTL. | TTL ensures committed revocation lag is never exceeded. |
| **Out-of-order events** | Old active event arrives after revoke. | Never resurrects token due to wrong version/order handling. |
| **Token lookup HMAC key lost** | AS cannot index lookups. | Never assume tokens active; handle incident and recover keys safely. |

### Persistence test checkpoints

1. Issue unexpired token `A`, introspect to confirm active.
2. Revoke `A`, confirm state committed.
3. Restart AS nodes or cache processes in the test environment.
4. Introspect `A` through another synchronized node.
5. Assert **`active: false`** and confirm RS grants zero access outside the defined cache window.

If step 4 returns `active: true`, distinguish **stale data on replicas/caches** from persistence bugs. Never delete a test simply because the system is eventually consistent; turn convergence time into a measurable requirement.

## 12. Reproducible test harness architecture

Do not use `sleep(30)` hoping caches expired. Good tests should control **time and read/write points**.

```text
RevocationTestHarness
  |- FakeASClock            # Unix epoch seconds
  |- FakeRSClock            # Kiểm exp/nbf nếu có
  |- MonotonicCacheClock    # Đo TTL cache
  |- InMemoryTokenStore     # Bản ghi token và grant state
  |- FakeIntrospection      # Success / active=false / timeout / 5xx
  |- FakeRevocationEndpoint # Kết quả HTTP và commit hook
  |- FakeReplica            # Replication lag có điều khiển
  |- EventBusStub           # Invalidation trễ, trùng hoặc mất
  |- MockAPI                # Ghi nhận status và side effects
  |- AuditRecorder          # Không lưu credential thô
```

### TypeScript example: verifying state invariants

The code below is a **pure simulation**, used to illustrate unit tests. It **is not a complete** RFC 7009/7662 implementation; it omits Client authentication, TLS, grant authorization, networking, and a production Token Store.

```typescript
import { describe, expect, it } from "vitest";

type TokenState = {
  expiresAt: number;
  revoked: boolean;
  clientId: string;
};

class FakeAuthorizationServer {
  private tokens = new Map<string, TokenState>();
  constructor(public nowSeconds: number) {}

  seed(token: string, state: TokenState): void {
    this.tokens.set(token, { ...state });
  }

  // Chỉ mô phỏng khi caller đã được xác thực và phân quyền.
  revoke(token: string): 200 {
    const found = this.tokens.get(token);
    if (found) found.revoked = true;
    return 200; // Không công bố token có tồn tại hay không.
  }

  introspect(token: string): { active: boolean } {
    const state = this.tokens.get(token);
    if (!state) return { active: false };
    return {
      active: !state.revoked && this.nowSeconds < state.expiresAt
    };
  }
}

const T0 = 2_000_000_000;

describe("verify after revocation", () => {
  it("active trước revoke, inactive sau revoke dù chưa expired", () => {
    const server = new FakeAuthorizationServer(T0 + 10);
    server.seed("token-A", {
      expiresAt: T0 + 600, revoked: false, clientId: "orders-web"
    });

    expect(server.introspect("token-A").active).toBe(true);
    expect(server.revoke("token-A")).toBe(200);
    expect(server.introspect("token-A")).toEqual({ active: false });
  });

  it("revoke nhiều lần và revoke token lạ đều 200", () => {
    const server = new FakeAuthorizationServer(T0 + 10);
    server.seed("token-A", {
      expiresAt: T0 + 600, revoked: false, clientId: "orders-web"
    });

    expect(server.revoke("token-A")).toBe(200);
    expect(server.revoke("token-A")).toBe(200);
    expect(server.revoke("unknown-token")).toBe(200);
    expect(server.introspect("token-A").active).toBe(false);
  });

  it("không thu hồi nhầm token B độc lập", () => {
    const server = new FakeAuthorizationServer(T0 + 10);
    const state = {
      expiresAt: T0 + 600, revoked: false, clientId: "orders-web"
    };
    server.seed("token-A", state);
    server.seed("token-B", state);

    server.revoke("token-A");
    expect(server.introspect("token-A").active).toBe(false);
    expect(server.introspect("token-B").active).toBe(true);
  });
});
```

**Important limitation:** the test above only proves internal map logic. It **is insufficient** to conclude a production system handles revocation safely. Integration/end-to-end tests are needed with real endpoints, real test-environment credentials, transactional state stores, caches, replicas, and authorization middleware.

### Clock test: revoked and expired must be independent

```text
Token A: issued=T0, exp=T0+600

T0+1:  active=true
T0+2:  revoke(A) commit
T0+3:  active=false       # Do revoke, chưa đến exp
T0+601: active=false      # Cũng đã expired
```

If you only probe at `T0+601`, you cannot tell whether revocation logic works because the token already expired. Keep **`exp` far enough out** in the primary test to isolate the cause.

## 13. End-to-end HTTP verification after revocation

An integration test can follow these steps:

1. Create a test Client with valid grants/permissions and fetch token `A` for `orders-api`.
2. Call `GET /orders/42` with `A`; **must succeed prior to revoke** per fixture.
3. If needed, seed a **positive cache hit** at the RS/gateway via a prior introspection.
4. Send `POST /revoke` from the exact Client, with a separate authentication credential, over HTTPS.
5. Assert the revocation response per RFC 7009; **infer no other results from HTTP 200**.
6. Read AS state from the authoritative source in the test; or introspect along a freshness-guaranteed verification path.
7. Assert introspection **`active: false`** once commit/replica converges per contract.
8. Re-send `A` to the RS **past cache/SLA deadline**, assert zero data or side effects.
9. Verify independent token `B` still works; verify refresh/grants per cascade policy.
10. Confirm logs/traces/errors contain no raw tokens, Client secrets, or introspection credentials.

### Probe across multiple Resource Servers

If token `A` was authorized by the AS across multiple audiences, check **every place the token was accepted before revocation**, such as `orders` and `reports` gateways. Token rejection at one RS **does not automatically prove** another RS updated its cache.

Conversely, if `A` only has `aud=api://orders`, calling `payments-api` and getting 401/403 does not prove revocation because wrong audience was already enough to reject beforehand.

### Classifying HTTP responses

| Source/condition | Usually appropriate code | Meaning |
|---|---|---|
| Revocation endpoint processes valid request, even unknown token. | **200 OK**. | Does not disclose token existence; does not guarantee RS caches expired. |
| Valid introspection, inactive token. | **200 OK** with `active: false`. | AS does not recognize token as active for the querying party. |
| RS receives revoked/expired token. | **401 Unauthorized**, possibly `invalid_token`. | Rejects Bearer credential. |
| RS receives active token lacking scope/permissions. | **403 Forbidden**, possibly `insufficient_scope`. | Token lacks permission to execute operation. |
| AS/introspection fails and no valid cache exists. | **503 Service Unavailable** or API-appropriate dependency error. | Unable to verify; **do not authorize**. |

Never copy HTTP 401 from an **AS introspection credential failure** into the Client's `invalid_token`: those are two different authentication boundaries.

## 14. Post-revocation test matrix

### A. Protocol and AS state

| Test case | Expectation |
|---|---|
| Token `A` active and unexpired prior to revoke. | Introspects `active: true`; API permitted per policy. |
| Revoke `A` with valid Client. | Endpoint processes HTTP 200; state A invalidated. |
| Revoke `A` a second time. | HTTP 200 per existence non-disclosure principle. |
| Revoke nonexistent token. | HTTP 200 per RFC 7009. |
| Revoke missing `token` parameter. | Appropriate request error, other tokens unchanged. |
| Client unauthorized to revoke another party's token. | No out-of-scope token mutation; no metadata disclosure for that token. |
| Unrecognized `token_type_hint` or mismatched with token type. | Does not conclude token wrong solely from hint; `unsupported_token_type` reserved for token types unsupported for revocation by AS. |
| Post-commit, introspect `A` at authoritative source. | `active: false`. |
| Independent unexpired token `B`. | Remains `active: true` if other policies hold. |
| AS restarts after revoke commit. | `A` remains inactive. |

### B. RS, gateway, and cache

| Test case | Expectation |
|---|---|
| Re-call API with `A` before old cache expires, caching allowed. | Behavior matches defined cache duration; **never claim instant revocation**. |
| Re-call after committed TTL/SLA. | Do not authorize; typically 401. |
| Successful invalidation event applied. | Cache entry A invalidated; subsequent request rejects. |
| Duplicate, out-of-order, or lost invalidation event. | Never resurrects token; TTL mechanism guarantees max staleness per policy. |
| AS returns `Cache-Control: no-store` for introspection. | RS does not cache that result. |
| Active cache unexpired yet `exp` already passed. | RS still rejects expired token; never uses cache to exceed `exp`. |
| Gateway rejected, backend has direct path. | Backend verifies itself or rejects unprotected direct traffic. |
| Token wrong audience/scope prior to revoke. | Test separately for right reason, never count as proof revocation succeeded. |
| RS lacks valid cache and AS times out. | Fail closed; never allow merely because token was once active. |

### C. Related credentials and distributed systems

| Test case | Expectation |
|---|---|
| Revoke access token A, policy does not cascade to refresh token. | A inactive; refresh token evaluated separately. |
| Revoke refresh token R, policy cascades grant. | R cannot refresh; related access tokens affected per contract. |
| Revoke grant G1 while G2 independent. | Does not mistakenly affect G2. |
| Refresh running concurrently with grant revoke. | Never issues active tokens from revoked grant past specified commit point. |
| Lagging replica read after commit. | Measure convergence time and meet SLA; never mask with vague sleep tests. |
| Same token A revoked concurrently by multiple requests. | Final state inactive, no race turning active back on. |
| Revocation HTTP response lost after commit. | Client/test reports uncertain status until reliable verification step. |
| Token already expired prior to revocation. | Never use simple inactive outcome alone to "prove" revocation worked. |

## 15. Observability and real-world checking without leaking tokens

When investigating a revocation event, you often need to know **when the revocation request occurred**, **when AS committed**, and **from when RS rejected**. Yet Bearer credentials must never appear in logs.

### Useful metrics and traces

| Data to record | Goal |
|---|---|
| `revocation_request_id` or independent trace ID. | Correlate events across Client/AS/RS. |
| Controlled `client_id`/principal and authorization check result. | Identify who requested revocation without exposing secrets. |
| Internal `token_id` or protected audit reference. | Cross-check token state in role-restricted channels. |
| `revoke_committed_at`. | Pinpoint when authoritative source wrote the new state. |
| `introspection_active_false_seen_at` per RS. | Measure state propagation time. |
| `last_positive_cache_expiry_at` and invalidation latency. | Analyze old-token acceptance window. |
| Rate of 401 `invalid_token` and introspection 5xx/timeout errors. | Separate credential rejections from infra failures. |
| Controlled `issuer`/`tenant`/`audience`. | Catch trust boundary mix-ups in multi-domain systems. |

**Never log** raw bearer tokens, raw refresh tokens, `Authorization` headers, introspection credentials, client secrets, or live JWT assertions. If using HMACs/digests as lookup indexes, also protect **lookup tags** from public log/telemetry channels since they can link token data.

### Measuring revocation effectiveness latency

```text
revocation_propagation_delay =
    first_time_RS_consistently_denies_A
    - revoke_committed_at
```

Measure carefully: probe requests can land between milestones and be skewed by polling intervals. Record the **measurement window and polling resolution**, never claiming "0 ms" latency from one lucky failed request.

An example SLA like "all target RSs stop accepting tokens within at most 10 seconds after commit" must be tested **across every region, gateway, route, and AS failure scenario**. If the system currently has a 30-second cache without invalidation, fix the design or set a realistic SLA; never falsify test results.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Asserting only that `POST /revoke` returns 200. | Does not prove token is rejected by RSs. | Check AS state, introspection, and APIs post-revoke. |
| Using an already expired token to test revoke. | `active: false` even if revocation is broken. | Use an unexpired token active prior to revoke. |
| Assuming `active: false` confirms the exact reason "revoked." | Confuses expired, unknown, policy-denied with revoked. | Have fixtures and commit proof in test environment. |
| Ignoring introspection caches. | RS can accept old tokens after AS already revoked. | Define and measure TTL/SLA, invalidate when needed. |
| Caching `active: true` past `exp` or `no-store`. | Token used past expiry or violates AS directive. | Finite TTL and re-check expiry every request. |
| On AS timeout, assuming token was active so passing it through. | Fail open, no reliable verification. | Only use permitted unexpired cache; otherwise fail closed. |
| Treating revoking access token as automatically revoking refresh token. | Wrong policy test, misses credentials able to mint new tokens. | Define cascade and check each credential type. |
| Treating UI logout as proof AS revoked. | Tokens stay alive even though Client cleared local session. | Execute revocation flow and verify effectiveness per design. |
| Testing RS via wrong-audience or missing-scope endpoint. | Test "passes" 401/403 even before revoke. | Use an endpoint permitted before revoke, keep negative tests separate. |
| Reading only stale replica and concluding revoke permanently failed. | Fails to separate lag from bugs. | Read authoritative source, measure convergence and SLA. |
| Ignoring requests in-flight prior to revoke. | Expects revocation to undo already-happened side effects. | Define permission recheck/cancellation points for long tasks. |
| Logging raw tokens for correlation. | Tokens leak again via observability systems. | Use protected correlation IDs/audit references. |
| Returning RS↔AS credential errors as Client token errors. | Unnecessary Client refresh/re-login, hard to diagnose. | Separate HTTP 401/403/503 by boundary. |

## 17. Self-check questions

**1. Client sends `POST /revoke` and receives HTTP 200. Can we assert the token was just revoked and all RSs immediately rejected it?**  
No. RFC 7009 returns 200 even for nonexistent/invalid tokens. If AS/RS uses positive caching, new state may still need time to propagate. Check state and convergence time separately.

**2. What does introspection returning `HTTP 200 + {"active": false}` after revoke mean?**  
The AS does not recognize the token as active for the introspecting party. This result **does not by itself state the cause is revoke**, unless the test has proof the token was previously active/unexpired and revocation state committed.

**3. Token A has 5 minutes left, RS caches `active: true` for 30 seconds. Is revoking A guaranteed to take effect at the RS immediately?**  
No, unless invalidation or another design meets that commitment. Positive cache TTL partially determines the window during which RS uses stale state.

**4. If the revocation endpoint times out, can the Client be sure the token is still active?**  
No. The AS may have committed revocation yet the response got lost. Handle the uncertain outcome and re-verify via an authorized channel, rather than inferring from timeout.

**5. Does revoking an access token cause the refresh token of the same grant to be rejected?**  
Cannot be assumed by default. Rely on the AS's contract and cascade policy; check each credential requiring invalidation.

**6. AS introspection 5xx, RS has no unexpired cache. Can RS pass through to maintain uptime SLA?**  
No. **Fail closed** never grants resources without valid proof; can return 503 to distinguish dependency errors from rejected tokens.

**7. A request was verified by the RS before revoke, yet the response returns after revoke. Is that by default a security bug?**  
Not by default. Whether to re-check mid-task or cancel tasks post-revoke is a **separate policy for long-running work or sensitive business operations**.

## 18. Implementation checklist and key takeaways

Before declaring a system thoroughly verified post-revocation:

1. **Create an active, unexpired token prior to revoke**, verifying matching route/audience/scope and business permissions.
2. **Send the RFC 7009 request from an authorized caller**; do not confuse HTTP 200 with proof the token existed or all RSs updated.
3. **Verify authoritative state at the AS** after commit and verify fresh introspection returns Boolean `active: false`.
4. **Re-send the old token to the exact API permitted before revoke**; assert zero data or side effects past the committed effective time.
5. **Check all applicable gateways/RSs/regions**, including other routes the token was permitted to use and backend bypass paths.
6. **Measure cache TTL and propagation delay**, honoring `Cache-Control: no-store`, `exp`, and revocation latency policy.
7. **Check related tokens** per policy: access, refresh, grant/token family; do not accidentally revoke independent credentials.
8. **Test race conditions:** multiple revokes, revoke concurrent with refresh, requests verified before/after commit point, and delayed invalidation events.
9. **Test replication/restarts/partitions:** prevent token resurrection from stale state, recognize uncertain results, and fail closed when AS is unavailable.
10. **Separate protocol and HTTP semantics:** `revoke 200`, `introspection active:false`, RS `401`, missing permission `403`, dependency error usually `503`.
11. **Keep audits/telemetry safe**, logging no raw Bearer/refresh tokens or internal credentials.
12. **Publish realistic revocation SLAs**, grounded in measurements and cache/invalidation bounds, instead of promising "instant revocation" when architecture cannot guarantee it.

**Core takeaway:** **Post-revocation verification tests state transitions and enforcement along the entire path**, not just HTTP 200 from the revocation endpoint. With opaque access tokens, the AS holds authoritative state, RSs typically verify via RFC 7662 and must reject inactive tokens. How "instant" it is depends on caches, replicas, networking, and system policy; when unable to verify, the rule remains **never grant access without valid evidence**.

### Standard documents

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
