# Server Time

## 1. Why does server time determine whether an access token is still valid?

In OAuth 2.0, an **access token** is issued in the context of a client, grant, scope, and audience, and may carry a **usage lifetime**. With **opaque access tokens**, the Resource Server (RS) does not need to read the token structure: the RS typically calls **token introspection** at the Authorization Server (AS) per RFC 7662 to ask whether the token is still active. The AS may return `exp`, `iat`, and `nbf` metadata if supported by the contract.

All **expiration** decisions rely on **time measured by one or more servers**. If servers have skewed clocks, the same token can:

- Be considered unexpired by the AS yet expired by the RS.
- Be freshly issued by the AS yet rejected by an RS whose clock runs fast.
- Be actually expired yet continue to be accepted by an RS with a slow clock or buggy cache.
- Be revoked at the AS while the RS still uses a previously cached `active: true` introspection result.

A syntactically valid token **does not solve clock issues**. Therefore, a secure token validation system must design **time sources, timestamp representations, clock skew limits, cache TTLs, time synchronization, and behavior when clocks are wrong**.

Example scenario:

~~~text
AS phát hành opaque token lúc 10:00:00 UTC.
Token hết hạn lúc 10:15:00 UTC.

Thời gian thực là 10:14:50 UTC:
  AS clock: 10:14:50 -> token chưa hết hạn.
  RS-A clock: 10:14:52 -> token chưa hết hạn.
  RS-B clock: 10:15:20 -> token có vẻ đã hết hạn.
~~~

RS-B will reject prematurely if it checks `exp` using a clock running **30 seconds** fast. The opposite case (a slow clock) can be more dangerous, because expired tokens can keep being used when the RS trusts an inaccurate local clock.

**Principle:** *Server time is part of token security policy, not merely a display detail in logs.*

This lesson belongs to the **Expiration** chapter of module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. It focuses on server time in the opaque access token lifecycle, relating to OAuth 2.0, JWTs, introspection, scope, audience, revocation, caching, and Authorization Server availability.

## 2. Three kinds of time to distinguish

### 2.1. Wall-clock time — calendar time

**Wall-clock** is calendar time, synchronizable with a standard time source, used to compare absolute timestamps like `exp`. Example:

~~~text
2026-12-05T10:00:00Z
~~~

The `Z` notation denotes UTC. This timestamp describes **one absolute instant**; servers displaying Vietnam, Tokyo, or UTC time are all at the exact same instant.

Wall-clock time can jump when time sync services adjust the system, an administrator changes time, or a VM/container is affected by its host.

### 2.2. Monotonic clock — elapsed duration clock

A **monotonic clock** is used to measure **elapsed intervals** within one process, such as introspection wait time, retry backoff, or cache TTL. It does not share the Unix time epoch.

Pseudocode example:

~~~text
started_at = monotonic_now()
call_introspection()
elapsed = monotonic_now() - started_at
~~~

Its advantage is that duration clocks do not jump on ordinary wall-clock adjustments.

**Do not** take a monotonic timestamp on one machine and send it to another machine to compare against `exp`. Monotonic values generally only make sense within the clock scope of the system/process using them.

### 2.3. Unix timestamp — absolute point in time in seconds

In OAuth- and JWT-related metadata, `exp`/`iat`/`nbf` are typically expressed as seconds since **1970-01-01T00:00:00Z**, not local time strings.

Example:

~~~json
{
  "iat": 1893455100,
  "nbf": 1893455100,
  "exp": 1893456000
}
~~~

These timestamps illustrate a token with `exp - iat = 900` seconds, i.e., **15 minutes**. This is example data, not a mandatory default lifetime in the standard.

| Type | Good for? | Not suitable for? |
| --- | --- | --- |
| UTC wall-clock | Issuing and comparing absolute expiration timestamps; auditing | Measuring timeouts by subtracting across uncontrolled clock adjustments |
| Unix time (seconds) | Exchanging `iat`/`nbf`/`exp` via APIs, storing timestamps | Coupling directly to user timezones |
| Monotonic duration | Timeouts, countdown TTLs, latency measurement | Sending as a global timestamp, comparing directly against Unix `exp` |

**Practical rule:** use **Unix/UTC** for absolute timestamps across servers; use **monotonic clocks** when measuring elapsed time within one component.

## 3. Four common time fields in OAuth 2.0

| Field | Where it appears? | Typical type/unit | Meaning |
| --- | --- | --- | --- |
| **`expires_in`** | AS token response | Relative seconds | How long the access token lives from issuance/response per contract |
| **`iat`** | Token metadata or JWT claim | Unix timestamp, seconds | When the token was issued |
| **`nbf`** | Token metadata or JWT claim | Unix timestamp, seconds | Token must not be used before this time |
| **`exp`** | Token metadata or JWT claim | Unix timestamp, seconds | Token **must not be accepted from expiration time onward** |

Example token response per RFC 6749:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ot_F4m...illustrative-reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
~~~

`expires_in: 900` means **900 seconds**, not Unix timestamp 900 and not 900 milliseconds.

Example introspection per RFC 7662:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893455100,
  "nbf": 1893455100,
  "exp": 1893456000
}
~~~

**Note on standards:**

- Per **RFC 7662**, in a successful introspection response, the **`active`** field is a mandatory Boolean; `iat`, `nbf`, `exp`, `scope`, `aud`, and `iss` are **optional**.
- If the AS returns `exp`/`nbf`/`iat`, the metadata must be interpreted with the exact type/unit per RFC and contract.
- RFC 6749 describes `expires_in` in token responses; it does not require every AS or every grant to always return `expires_in` with the same lifetime.
- **Do not use a client-reported `expires_in` in a request** to decide expiration of an already-issued token.

### 3.1. Reading time in the right unit: seconds vs. milliseconds

One of the most common mistakes in JavaScript or the JVM is mixing units:

~~~javascript
const nowMilliseconds = Date.now();
const nowSeconds = Math.floor(nowMilliseconds / 1000);

const expSeconds = introspection.exp;
const expired = nowSeconds >= expSeconds;
~~~

**Wrong:** comparing `Date.now()` (milliseconds) directly against `exp` (seconds). That typically makes tokens look expired immediately.

**Also wrong:** multiplying `exp` by 1000 twice, making tokens look valid far into the future.

In Java:

~~~java
Instant expiresAt = Instant.ofEpochSecond(expSeconds);
boolean expired = !Instant.now().isBefore(expiresAt);
~~~

The example assumes `expSeconds` was properly parsed and validated. In production, inject a `Clock` to clearly test clock skew and expiration boundaries.

## 4. Expiration rule: invalid exactly at `exp`

Per the semantics of the `exp` claim described in RFC 7519, a token **may only be processed before its expiration time**. Under a strict comparison policy:

~~~text
valid_if = now_utc_seconds < exp
expired_if = now_utc_seconds >= exp
~~~

| Time per trusted clock | `exp` | Is token expired? |
| --- | --- | --- |
| `t = exp - 1 second` | `exp` | Not yet, if all other conditions pass |
| `t = exp` | `exp` | **Yes** |
| `t = exp + 1 second` | `exp` | **Yes** |

This is the baseline rule, **without adding clock-skew leeway** unless the system has an explicit leeway policy. Do not replace the condition with `now <= exp`, because that grants one extra time unit right at the expiration boundary.

### 4.1. `nbf` and `iat` cannot replace `exp`

- **`nbf` (*not before*):** Token must not be used before this time. Baseline rule: `now >= nbf`.
- **`iat` (*issued at*):** When the token was issued. Can help check token age and detect anomalous future issuance, but **does not by itself define expiration**.
- **`exp` (*expiration*):** End-of-validity boundary per policy.

Example:

~~~text
iat = 10:00:00
nbf = 10:00:05
exp = 10:15:00

10:00:03: chưa đến nbf -> không được chấp nhận.
10:00:05: đạt nbf, chưa đến exp -> có thể được chấp nhận.
10:15:00: đạt exp -> hết hạn.
~~~

**Do not** assume a token is valid just because `iat` looks recent. A revoked token, wrong audience, or insufficient scope must still be rejected even if `iat`/`nbf`/`exp` look valid.

### 4.2. What if the token has no `exp`?

An opaque token may not return `exp` in the introspection response. That **does not violate RFC 7662 by default**.

Possibilities:

1. The AS already checked expiration in `active` and only returns `active:true` if the token remains active.
2. The AS has an internal token lifetime policy without exposing the timestamp to the RS.
3. The AS–RS contract requires `exp`, but configuration is missing or buggy.

The RS must not assign the token an infinite lifetime. When `exp` is absent, accept only based on **a trusted state/TTL contract**; if `exp` is needed to bound caches or endpoint policies and no equivalent information exists, **do not cache or reject the token**.

## 5. Who is the trusted time source at the Authorization Server?

With opaque reference tokens, the AS typically decides lifetime **at issuance time**, writes the absolute timestamp to a Token Store, and evaluates status during introspection.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant ST as Token Store
    participant RS as Resource Server
    C->>AS: Xin access token theo grant và scope
    AS->>AS: Lấy server time tin cậy; kiểm tra client/grant
    AS->>ST: Lưu token + issued_at + expires_at + status
    AS-->>C: access_token + expires_in
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: POST introspection (xác thực RS)
    AS->>ST: Kiểm tra revocation, expiry, client/grant
    AS-->>RS: active + exp/scope/aud... theo contract
    RS->>RS: Kiểm tra policy và quyền nghiệp vụ
~~~

An internal Token Store model:

~~~text
now = authoritative_utc_time()
ttl_seconds = issue_policy_for(client, grant, resource, scopes)

token = BASE64URL(CSPRNG(32 bytes))
lookup_key = HMAC_SHA256(as_lookup_secret, token)

TokenStore[lookup_key] = {
    issuer: "https://auth.example.com",
    client_id: "shop-web",
    subject_id: "user-42",
    scopes: ["orders.read"],
    audience: ["https://api.example.com/orders"],
    issued_at: now,
    not_before: now,
    expires_at: now + ttl_seconds,
    revoked_at: null
}
~~~

This is **illustrative pseudocode**, not a mandatory OAuth schema. Key points:

- `expires_at` is computed at the **AS per policy**, not set by the client.
- Stored timestamps must be consistent across issuance, introspection, and replicas.
- `issued_at`/`expires_at` values must be stored in data types with explicit precision, timezone, and units.
- Token revocation and grant/client disabling can make a token inactive **before** `expires_at`.
- RS roles have no authority to modify lifetimes in the Token Store merely to bypass clock errors.

### 5.1. Application time vs. database time

The AS can read time from the **OS clock** or use **database time** in critical transactions. Each approach has pros and cons:

| Source | Advantage | Risks/controls needed |
| --- | --- | --- |
| AS process time | Easy to use, fewer round-trips, shares clock with issuance logic | Replicas may drift; depends on host synchronization |
| Database time | Can unify transaction time within one database | Database also needs time sync; replica/lag; avoid querying DB just for time on every request without measuring load |
| Infrastructure time service | Provides system-wide synchronization/offset monitoring | Must protect source, detect drift, and handle source loss |

**There is no requirement that every system use the database clock as the sole source.** What is needed is a **clear authoritative time rule and bounded/monitored drift**. Using `now()` in the DB while checking `exp` with an AS clock off by several seconds still causes bugs.

## 6. What is clock skew and where is it dangerous?

**Clock skew** is the offset between component clocks relative to the same real instant or reference source. In OAuth 2.0 opaque tokens, at least three places measure time:

- Authorization Server issuing tokens and determining `expires_at`.
- Resource Server checking `exp` or cache TTLs.
- Token Store, cache nodes, gateways, or IdPs participating in status verification.

~~~mermaid
flowchart LR
    N[Nguồn giờ UTC được quản lý] -->|đồng bộ| A[AS: cấp token]
    N -->|đồng bộ| R1[RS-A: introspection/cache]
    N -->|đồng bộ| R2[RS-B: introspection/cache]
    N -->|đồng bộ| DB[Token Store / DB]
    A -->|exp/nbf/iat| R1
    A -->|exp/nbf/iat| R2
~~~

### 6.1. RS running fast — premature rejection

AS issues a token with `exp=10:15:00 UTC`. At real time `10:14:50`, an RS running 20 seconds fast reads `10:15:10` and rejects even though the AS still considers the token active.

Consequence: client sees early HTTP 401s, refreshes more often, spiking AS load.

### 6.2. RS running slow — risk of accepting expired tokens

At real time `10:15:10`, an RS running 20 seconds slow reads `10:14:50`. If the RS only checks `exp` using this clock without fresh status verification, it may allow an actually expired token to keep being used.

**Security risk:** slow clocks create an unintended usage window past expiration, especially for write scopes, leaked tokens, or expired positive caches.

### 6.3. AS replicas out of sync

Two AS nodes issuing and introspecting have different clocks:

~~~text
AS-A vừa cấp token, nbf = 10:00:00.
AS-B clock chạy chậm 25 giây.
Request introspection đến AS-B ngay sau đó.

AS-B có thể thấy token chưa đến nbf hoặc replica chưa có bản ghi.
~~~

Distinguish **clock skew** from **replication lag**. If a token is missing from a replica due to database sync delay, adjusting clocks will not fix it; consistency/read-after-write and introspection policy must be addressed.

## 7. Clock-skew leeway: a tolerance margin, not token extension

For JWT time claims such as `exp` and `nbf`, RFC 7519 allows validators **a small leeway** to compensate for clock skew between systems, typically at most a few minutes and aligned with risk. Some libraries also support clock skew configuration.

Suppose a system uses `leeway = 5 seconds` (illustrative only):

~~~text
Kiểm tra nghiêm ngặt:
  token valid if now < exp

Nếu validator áp dụng leeway cho exp:
  token may pass local exp check when now < exp + 5 seconds

Kiểm tra nbf với leeway:
  token may pass local nbf check when now + 5 seconds >= nbf
~~~

**Trade-off:** leeway on `exp` **widens the token acceptance window beyond the nominal deadline**. For sensitive permissions, evaluate impact carefully and consider very small or zero leeway if clocks are well managed.

Do not set a huge leeway like 1 hour to "fix" persistently skewed clocks. That is **masking a time-sync incident by weakening security**.

### 7.1. With opaque tokens, do not override `active:false`

For opaque tokens:

- The AS checks token age, grant status, and revocation when producing introspection results.
- The RS may check `exp` per contract and apply its own leeway policy **if approved**.
- If the AS reliably returned `{"active":false}`, the RS **must not flip it to true just because the RS clock thinks the token has not expired**.
- If the AS returns `active:true` yet `exp` has passed the RS's trusted clock, the RS can conservatively reject or report an inconsistency error; **do not unilaterally allow extra time**.

This differs from a purely offline JWT validator: a JWT validator evaluates time claims itself, whereas an opaque-token RS has **the AS status decision** as its primary condition.

### 7.2. Where to configure leeway?

The AS–RS contract must state clearly:

1. Does the AS allow leeway when deciding `active`?
2. Does the RS perform additional `exp`/`nbf` checks and with how much leeway?
3. Does the same leeway apply across all APIs/tenants, or are there risk-based policies?
4. Can cached introspection results outlive `exp`? **Usually not.**
5. Does detecting clock drift trigger alerts or pause sensitive processing?

**Recommendation:** synchronize clocks well and keep leeway minimal. Do not rely on leeway to keep using expired introspection cache entries or AS-revoked tokens.

## 8. Introspection and clocks: who decides `active`?

With opaque tokens, the AS holds token state or has a trusted state-lookup mechanism. When the RS calls RFC 7662 introspection, the AS decides `active` based on policies such as token existence, unrevoked status, unexpired status, valid start time, active client/grant, and introspection caller permissions.

A simplified model:

~~~text
function introspect_token(raw_token, authenticated_rs):
    require authorized_introspection_caller(authenticated_rs)
    record = token_store.lookup_securely(raw_token)

    if record absent:
        return {"active": false}

    now = as_authoritative_utc_seconds()
    if record.revoked_at is not null:
        return {"active": false}
    if now < record.not_before:
        return {"active": false}
    if now >= record.expires_at:
        return {"active": false}
    if not client_and_grant_still_eligible(record):
        return {"active": false}

    return {
        "active": true,
        "exp": record.expires_at,
        "iat": record.issued_at,
        "nbf": record.not_before,
        "scope": serialize_scopes(record.scopes),
        "aud": record.audience,
        "iss": record.issuer
    }
~~~

This is **pseudocode** for an implementation policy; RFC 7662 does not require every AS to keep a Token Store or use this exact algorithm. Notably, **the AS may scope responses by the RS caller's identity** and omit metadata when the token is not meant for that RS.

### 8.1. `active` means status at the moment the AS evaluated it

Introspection returning `active:true` means the AS considered the token active **at evaluation time**. It **does not guarantee**:

- The token will still be active 5 minutes later.
- The token cannot be revoked one millisecond after the AS returns the response.
- The token works on every RS or has permissions for every endpoint.
- Cached results can be used indefinitely.

The RS must verify **audience, issuer, scope, lifetime, and business permissions** before allowing the request. If the AS omits `exp`, the RS needs a clear TTL/introspection policy; never infer expiration from the token string.

### 8.2. Introspection requests do not pass client time as authority

An introspection request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

There is no standard mandatory RFC 7662 parameter for `current_time` sent by the RS/client for the AS to decide active status. The AS uses **its own trusted system time source**. Do not let inputs like `X-Now: 2099-01-01` or `client_time` influence expiration decisions.

If a system has a custom time extension, it must be protected from untrusted callers and have clear semantics, but client time must never be the authoritative source of token state.

## 9. Introspection cache TTL must be calculated from server time

To reduce load, the RS may cache positive introspection results for a short duration. **Cache TTL is not identical to access token lifetime.**

Suppose:

- RS configures `max_positive_cache_ttl = 20 seconds`.
- Token `exp` has 12 seconds left per the synchronized RS clock.
- RS reserves `safety_margin = 2 seconds` to mitigate rounding, latency, and minor drift.

Then:

\[
TTL_{cache}=\max(0,\min(TTL_{policy},exp-now-safetyMargin))
\]

Result:

~~~text
remaining = 12 seconds
max_positive_cache_ttl = 20 seconds
safety_margin = 2 seconds

ttl = max(0, min(20, 12 - 2)) = 10 seconds
~~~

**The RS caches for at most 10 seconds**, not 20 seconds and not the original 15-minute lifetime.

### 9.1. Safe caching model

~~~text
result = trusted_introspection(token)
require result.active is Boolean true
require issuer_audience_scope_contract_valid(result)
require no_expiry_or_time_policy_violation(result)

now_wall = synchronized_utc_seconds()
now_mono = monotonic_now()

if result.exp exists:
    remaining_ttl = result.exp - now_wall - clock_safety_margin
    ttl = max(0, min(configured_max_positive_ttl, remaining_ttl))
else:
    ttl = ttl_per_explicit_as_rs_contract_or_zero

if ttl > 0:
    cache[
        issuer_id,
        rs_identity,
        expected_audience,
        HMAC_SHA256(local_cache_key, token)
    ] = (validated_result, monotonic_deadline = now_mono + ttl)

# Khi đọc cache:
require monotonic_now() < monotonic_deadline
require time_policy_still_valid_for_cached_result()
~~~

This is pseudocode, not a complete caching library. The **monotonic deadline** measures TTL within a single process independent of routine wall-clock adjustments. If a cache is distributed or persists across restarts, you cannot pass machine A's monotonic value to machine B and interpret it as the same clock.

**HMAC in the cache key** is a design choice to avoid putting raw Bearer tokens into keys that could appear in metrics/logs. It is not an RFC requirement, and keys/caches still must be protected.

### 9.2. Why a margin cannot fix large clock skew

If an RS is **40 seconds** behind real time, `exp - now - 2` can yield a TTL longer than the actual remaining lifetime. A 2-second safety margin **cannot compensate for 40 seconds of drift**.

Therefore:

1. **Synchronize server clocks first**, rather than relying solely on the TTL formula.
2. Monitor offset/drift and detect nodes with abnormal clocks.
3. Choose margins fitting managed max skew and endpoint risk.
4. Do not use clock skew leeway to **extend caches** past nominal `exp`.
5. When time sources are not trustworthy enough, apply safer policies, especially for write APIs.

### 9.3. Caching `active:false` and infrastructure failures

`active:false` results can be cached **very briefly** per contract to reduce brute-force introspection. However, multi-replica systems may encounter sync lag: a token freshly issued on AS-A has not yet appeared on AS-B and temporarily appears inactive.

**Do not** cache:

~~~text
AS timeout -> {"active": false}   # Sai: mất mạng không chứng minh token invalid
AS HTTP 500 -> {"active": false}  # Sai: lỗi AS không phải token inactive
~~~

Connection, TLS, DNS, protocol response errors, or RS introspection credential errors must be classified as **verification unavailable** or integration failures. Without a policy-valid cache entry, the RS **fails closed**.

## 10. Token revocation and effective timing

**Expiration** and **revocation** are two distinct mechanisms:

- **Expiration:** Token expires at the time determined at issuance or by token policy.
- **Revocation:** Token can be invalidated **before expiration**, e.g., when token leakage is detected or a user withdraws permission.
- **Grant/client disable:** AS can stop accepting tokens when the grant or client is no longer valid per policy.

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS phát token và xác định exp
    Active --> Expired: server time đạt exp
    Active --> Revoked: AS thu hồi trước exp
    Active --> Disabled: Grant/client bị vô hiệu
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

### 10.1. Revocation time vs. when the RS learns of revocation

Example:

~~~text
10:00:00 AS cấp token, exp=10:15:00.
10:08:00 RS introspect: active=true, cache tối đa 20 giây.
10:08:07 AS nhận revocation và ghi token revoked.
10:08:20 RS hết TTL cache, introspect lại: active=false.
~~~

Under the example cache policy, the token could still be accepted by the RS for about **13 seconds after the AS wrote revoked**, absent a push cache-invalidation mechanism. This is the **revocation propagation delay window**.

If the system requires an SLO of "a leaked token must stop being accepted within 5 seconds," a 20-second cache TTL **fails in the worst case**. You must shorten TTL, design push invalidation, or use fresh state verification for high-risk endpoints.

Do not set `revoked_at` in the future due to differing clocks; define revocation time from a **trusted time source**, store idempotently, and replicate consistently.

### 10.2. When revocation happens right near `exp`

If a token will expire in 1 second, revocation can still matter for in-flight requests or cached systems. The RS must enforce token acceptance state at **verification time** per contract; for long write operations, re-checking permissions before commit may be needed.

Re-checking before commit is an **additional business/architectural rule** for risky operations, not a default requirement for every OAuth endpoint.

## 11. Time failures in distributed systems

### 11.1. Load balancer routes request to another AS replica

An AS has multiple nodes and Token Store replication:

~~~text
Client -> AS-A /token
RS     -> AS-B /introspect
~~~

If AS-B is slow or the Token Store replica has not synced, a new token may return `active:false` even though AS-A just issued it.

Solutions can include:

- Synchronizing time across **all AS nodes and databases**.
- Designing read-after-write consistency or appropriate routing/replication for new tokens.
- Monitoring time offset and replication lag **separately**, without conflating the two causes.
- Avoiding caching negative results too long on RSs when freshly issued tokens might not yet appear on a replica.

### 11.2. Containers and virtual machines

Containers typically use the host's system clock; changing or breaking the host clock affects many containers simultaneously. VMs can drift after suspend, snapshot/restore, or migration if time-sync configuration is improper.

**Do not assume** each container has an accurate independent clock. Manage **host/NTP/VM time synchronization** and monitor from the running workload's perspective.

### 11.3. Serverless and autoscaling

A newly spun-up instance before its first request needs reliable time. Autoscaling increases node count, also increasing points exposed to clock drift. Check time sync in readiness/health policies when the system strictly depends on expiration.

### 11.4. Forward or backward time jumps

If wall-clock **jumps into the future**, many tokens can be rejected early. If it **jumps into the past**, tokens thought expired can appear valid again.

Preventive measures:

- Do not allow applications to arbitrarily change system time.
- Restrict administrators/processes with privileges to alter clocks.
- Monitor jumps/offsets and alert on thresholds.
- Use monotonic deadlines for timeouts and cache durations.
- When drift exceeds safe thresholds, **do not keep verifying tokens with a suspected bad clock** as if nothing were wrong.

## 12. Time synchronization via infrastructure time services

A production system typically uses time synchronization such as **NTP** or an infrastructure-provided time service. In Linux environments, `chrony` is one NTP implementation example; other environments have equivalent services.

Goals:

1. All ASs, RSs, Token Stores, gateways, and caches have **clocks synchronized** within defined bounds.
2. Each node measures **offset**, sync status, and abnormal time changes.
3. Time sources are **security-controlled**; never trust an arbitrary time server pointed to by client input.
4. Fallbacks and handling rules exist when time sync sources are unreachable.
5. Runbooks exist for when offsets exceed thresholds, with re-checks before nodes serve sensitive requests.

### 12.1. What signals should be monitored?

| Signal | Meaning | Suggested response |
| --- | --- | --- |
| **Clock offset vs. reference source** | How fast/slow the node clock is | Alert when exceeding policy thresholds |
| **Time sync status** | Whether the node is synced or lost its time source | Investigate; restrict node from verifying tokens if high risk |
| **Step/jump event** | Clock was just abruptly adjusted | Inspect caches/TTLs and authentication decisions |
| **AS–RS observed disagreement** | RS sees `exp` contradicting AS status | Investigate clock drift, contract, data consistency |
| **Token expired rejection spike** | Abnormal surge in expiration rejections | Check time, AS policy, TTL changes, and clocks |
| **Introspection latency p95/p99** | AS call latency affecting remaining token/cache lifetime | Tune timeouts, HA, and capacity |
| **Revocation propagation lag** | Time from AS revoke until RS stops accepting | Check cache TTL, invalidation, and replication |

**Hypothetical** target example:

~~~text
warning_clock_offset = 100 milliseconds
critical_clock_offset = 500 milliseconds
max_introspection_positive_cache_ttl = 15 seconds
~~~

These numbers are only **example SLOs**, not mandatory RFC thresholds or suitable for every infrastructure. Real thresholds must consider time-source accuracy, network latency, threat models, latency budgets, and business requirements.

### 12.2. When sync is lost without large drift yet

A node may lose connection to a time source briefly before offset grows large. Have a **holdover policy**: monitor growing uncertainty over time, alert, and restrict processing past thresholds.

**Do not** claim a clock is always accurate simply because it currently returns a valid timestamp. Trustworthiness depends on time since last sync, clock stability, and reference source.

### 12.3. Do not use client machine time as a security basis

Browser/mobile clocks can be altered by users or broken due to timezone/clock drift. Clients can use local time to **predict** when to refresh tokens to improve UX, but **never to decide token validity at the RS**.

AS and RS use trusted server time. If the client clock is wrong, refreshes may run too early or too late; the RS still verifies on managed system time.

## 13. Timezones, daylight saving time, and timestamp representation bugs

**Timezone does not change the actual instant** of token expiration. Problems arise when applications **store/parse timestamps as local time without a timezone** or convert data inconsistently.

Example of the same instant:

~~~text
UTC:               2026-12-05T10:15:00Z
Asia/Ho_Chi_Minh:  2026-12-05T17:15:00+07:00
~~~

Both strings describe **the exact same instant**, not a token extended by 7 hours. If one node stores `2026-12-05 17:15:00` while another reads it as UTC, the result can be off by 7 hours.

Rules to follow:

- Store absolute instants in **Unix seconds** or timestamp types with explicit timezone/offset.
- Convert to user timezone **only for display**, never for token verification.
- Avoid parsing `yyyy-MM-dd HH:mm:ss` strings lacking timezone as a security source.
- Be careful with **daylight saving time (DST)** if infrastructure/apps run in regions with seasonal time changes.
- Avoid computing TTL by subtracting **calendar dates** or UI hours; TTL is a **duration in seconds**.
- Do not confuse database type `timestamp without time zone` with a normalized Unix instant.

### 13.1. Do not confuse units or precision

Mistakes that can occur together:

| Error | Example | Consequence |
| --- | --- | --- |
| Seconds vs. milliseconds | `Date.now() >= exp` | Tokens rejected abnormally early |
| Milliseconds vs. seconds | Storing `exp*1000` in a column read as seconds | Tokens appear valid for a huge duration |
| Ambiguous timezone | `2026-12-05 17:15:00` without `+07:00` | Different nodes interpret differently |
| Uncontrolled rounding | Taking ceil instead of floor when computing TTL | Can widen acceptance window |
| Integer overflow | Integer column too small or epoch out of range | Wrong expiry calculation or exceptions |
| Negative/stale clock | Clock turned back to the past | Tokens appear unexpired |

**Do not use timestamps outside supported numeric ranges.** When parsing `exp`, validators should verify valid numbers, non-negative if required by policy, within processable time bounds, and reject mistyped data instead of coercing strings into access permissions.

### 13.2. Leap seconds are no reason to skip expiration checks

Unix/POSIX time and operating systems have different conventions for handling leap seconds. Security applications should use standard time libraries, managed time synchronization sources, and uniform timestamp rules; **do not write custom leap-second add/subtract algorithms** into `exp` inside individual RSs.

If infrastructure applies time smearing, verify all critical components agree on policy and stay within offset thresholds. Regardless of handling, a token marked inactive by the AS must never be permitted merely because leap seconds are displayed differently.

## 14. Early client refresh: UX optimization, not permission decision

When the AS returns `expires_in`, the client can **proactively refresh slightly early** to reduce HTTP 401 failures during page navigation.

Example:

~~~text
Token response:
  expires_in = 900 seconds

Client policy:
  refresh_buffer = 60 seconds
  attempt_refresh_after ≈ 840 seconds
~~~

These values illustrate picking **when to attempt a refresh**, not changing `exp` on the AS.

Clients must remember:

1. Client clocks **are not the token verification source at the RS**.
2. Networks have latency and devices can sleep/pause, so actual refresh times are not always exact to schedule.
3. Refresh tokens, if present, are **different credentials from access tokens**, sent to the AS with their own lifetime/rotation/revocation.
4. Clients **must not request extra scopes or audiences beyond the grant** simply via refresh.
5. If the AS does not issue a refresh token, the client needs an appropriate authorization flow rather than inventing a new local expiration value.

### 14.1. Refresh tokens and server time

The AS may set absolute lifetime, sliding expiration, idle timeout, or rotation policies for refresh tokens by design. That is a **separate policy**, not identical to the access token's `expires_in`.

If a refresh token has expired, the client cannot continue exchanging for access tokens merely because the client clock is slow. The AS must check timestamps, status, client binding, replay/rotation, and grant policy.

### 14.2. Session timeout differs from access token expiration

A web application may have:

- Session cookie lasting 8 hours.
- Access token for Orders API lasting 15 minutes.
- Refresh token with a longer or shorter lifecycle per AS policy.

These three lifetimes do not have to be equal. **An active session does not mean an old Bearer access token is still valid.** The BFF or backend must acquire a new token when permitted; do not reuse expired tokens in resource requests.

## 15. Comparing time management of opaque tokens and JWTs

Both types of access tokens need time limits, but **the source of status evaluation** differs:

| Aspect | Opaque reference access token | Signed JWT access token |
| --- | --- | --- |
| Wire token value | Unpredictable handle; RS generally does not read claims | Structured header/payload/signature token |
| Primary time check | AS uses token state; RS trusts introspection and cache policy | RS checks `exp`/`nbf` with its own clock after verifying signature |
| `exp` metadata | Optional in RFC 7662, can be required per internal contract | Claim in JWT access token profile usually specified by applicable profile |
| Clock skew | Important between AS, RS, and cache | Important between signing AS and verifying RS |
| Early revocation | AS can reflect status via introspection; affected by cache TTL | Offline validation does not automatically learn new revocations without extra mechanism |
| Leeway | AS and RS must agree on policy, never flipping `active:false` | JWT validators may use small leeway per policy |
| AS unavailability | RS may depend on introspection/cache | RS can keep verifying offline if keys and trusted info remain valid |

### 15.1. JWTs must verify signature before trusting time

A JWT payload might say:

~~~json
{
  "iss": "https://auth.example.com",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1893455100,
  "nbf": 1893455100,
  "exp": 1893456000
}
~~~

**Do not merely Base64url-decode and trust `exp`.** The RS must verify signature, algorithm allowlist, issuer, audience, token profile, time claims, and permissions. A JSON payload self-declaring `exp=2099` does not make a token valid.

### 15.2. Opaque tokens do not let the RS self-parse expiration

With opaque tokens, the RS must not look at `ot_...` and guess the last three characters are expiry, or try parsing as JWT if the token happens to contain dots. The verification contract **does not depend on the AS's internal format**.

An opaque token may return no `exp` while the AS still knows its expiration. In that case, **a valid TTL contract is needed** so the RS caches properly and detects clock errors, rather than assigning lifetimes from token length.

## 16. Availability and failing closed when time or introspection is untrusted

An authentication decision needs **trusted evidence** from the AS or a cached verification result **still within its TTL**. Broken time sources can also render that decision untrustworthy.

| Situation | Can token be inferred valid? | RS behavior |
| --- | --- | --- |
| AS returns `active:true`, token matches issuer/audience/scope, valid time | Possibly, if all policies pass | Continue ACL checks |
| AS returns `active:false` | **No** | Reject token |
| RS clock fast, local exp passed while AS just returned active | Should not ignore inconsistency | Reject conservatively and log drift/policy alert |
| RS clock slow past governance threshold | Local clock untrustworthy | Restrict/handle safely; do not extend cache using bad clock |
| AS timeout, right-context cache within TTL | Verified result exists per policy | Can use if clock/cache deadline remains trustworthy |
| AS timeout, no cache or cache expired | **No** | **Fail closed**; may return HTTP 503 |
| RS introspection AS credentials invalid | Unverified, configuration error | Do not treat client token as invalid; alert operations |
| AS replica hasn't seen token due to lag | No trusted active result yet | Per policy, usually reject temporarily; investigate consistency |
| RS detects mistyped or anomalous `exp` per contract | Insufficient trusted metadata | Do not coerce data into a valid token |

**Fail closed** means **not granting access without valid verification grounds**, while still distinguishing:

- **401 `invalid_token`:** token was determined invalid or unacceptable at the RS.
- **403 `insufficient_scope`:** token was accepted but lacks endpoint permissions.
- **503 or appropriate infrastructure error:** unable to verify due to AS/TLS/clock/infrastructure and no valid cache exists.

Do not change `active:false` to `true` just because local time thinks the token is unexpired. Do not extend expired caches to maintain request success rates during an AS outage.

### 16.1. Circuit breakers and timeouts using monotonic duration

When the AS is slow, the RS needs explicit timeouts:

~~~text
deadline = monotonic_now() + 800 milliseconds
response = call_introspection(deadline)

if timeout:
    if valid_cached_result_for_same_issuer_rs_audience:
        proceed_with_cached_authentication_policy()
    else:
        fail_closed_as_unavailable()
~~~

These parameters are **operational examples**, not RFC requirements. Retries must be **bounded** to avoid overloading the AS; circuit breakers must not become a mechanism to "turn off authentication."

**Monotonic deadlines** for timeouts are completely different from `exp`; never take monotonic time from a request and write it to the Token Store as an absolute expiration.

### 16.2. Long-running requests and authentication timing boundaries

A data-write request may start before the token expires and finish afterward.

~~~text
10:14:59 RS xác minh access token còn hạn.
10:15:00 Token đạt exp.
10:15:03 Request hoàn tất update.
~~~

OAuth does not by default require every in-flight request to be aborted at the exact millisecond `exp` is reached. The system must decide between **authentication at request start** vs. **re-checking before commit** for sensitive actions.

If revalidation is needed, weigh performance, idempotency, transactions, permission changes between request and commit, and AS unavailability. Whichever choice is made, document it in the threat model and test it; do not claim one choice as a standard rule for all APIs.

## 17. Java and Spring Security example: injecting Clock to test expiration

### 17.1. Java `Clock` enables exact boundary testing

In Java, instead of scattering calls to `Instant.now()`, a component can accept a `Clock`:

~~~java
import java.time.Clock;
import java.time.Instant;

public final class ExpirationPolicy {
    private final Clock clock;

    public ExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(long expEpochSeconds) {
        Instant exp = Instant.ofEpochSecond(expEpochSeconds);
        Instant now = clock.instant();
        return !now.isBefore(exp);
    }

    public boolean isNotYetValid(long nbfEpochSeconds) {
        Instant nbf = Instant.ofEpochSecond(nbfEpochSeconds);
        return clock.instant().isBefore(nbf);
    }
}
~~~

This is a **standard Java library** example illustrating strict comparison, without added leeway. With external data, production code must validate types, value ranges, parse errors, and contracts where `exp` may be absent.

### 17.2. Testing at the exact `exp` boundary

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

long exp = 1893456000L;

Clock before = Clock.fixed(Instant.ofEpochSecond(exp - 1), ZoneOffset.UTC);
Clock atExp = Clock.fixed(Instant.ofEpochSecond(exp), ZoneOffset.UTC);
Clock after = Clock.fixed(Instant.ofEpochSecond(exp + 1), ZoneOffset.UTC);

assert !new ExpirationPolicy(before).isExpired(exp);
assert new ExpirationPolicy(atExp).isExpired(exp);
assert new ExpirationPolicy(after).isExpired(exp);
~~~

This test snippet is an illustrative Java snippet; place it in a unit test and enable Java assertions if using `assert` directly. When using JUnit, prefer framework assertions so tests do not depend on JVM assertion flags.

**Advantage:** no need to wait in real time or alter the OS clock to test boundaries.

### 17.3. Spring Security Opaque Token Introspection

Spring Security Resource Server can use introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

The RS's introspection credentials must be stored in a secrets manager or secure runtime config, never committed to source repositories. The example above assumes an authentication method supported by the AS; if the AS requires mTLS/private-key JWT, the RS must configure its introspection client accordingly.

Endpoint checking scope:

~~~java
@Bean
SecurityFilterChain security(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Imports, dependencies, and configuration must match the Spring Security version in use.

**Important:** the framework creating an Authentication from introspection and mapping scopes **does not automatically guarantee** that your system's `aud`/`iss`, cache TTL, clock drift, or sender-binding policies are enforced. A custom `OpaqueTokenIntrospector` or verification extension point must be configured to match the AS–RS contract.

### 17.4. Introspector wrapper checking expiration per contract

Pseudocode:

~~~text
function validating_introspector(raw_token):
    principal = trusted_delegate_introspector.introspect(raw_token)
    attrs = principal.attributes

    require expected_issuer_binding(attrs, trusted_as)
    require expected_audience_binding(attrs, ORDERS_API)
    require scopes_and_sender_constraints_are_trusted(attrs)

    # active đã được delegate xác minh từ AS; không tự làm active:false -> true
    if attrs.exp is present:
        require attrs.exp is a valid Unix timestamp (seconds)
        require synchronized_server_now_seconds() < attrs.exp
    else:
        require explicit_no_exp_metadata_policy_is_satisfied()

    if attrs.nbf is present:
        require synchronized_server_now_seconds() >= attrs.nbf

    return principal
~~~

This is **pseudocode**, not directly runnable Java. If the AS has a caller-aware audience contract instead of returning `aud`, the validator must check the documented equivalent guarantee. For `nbf`/`exp`, if the system uses leeway, its value and impact must be pre-reviewed and applied consistently.

### 17.5. JWT validators differ from opaque introspectors

Spring Security provides timestamp validator mechanisms for JWTs in applicable versions/libraries. However, **do not confuse the clock skew configuration of a JWT decoder with expiry control for opaque tokens via introspection**. The two verification paths differ and require independent testing.

## 18. Case study: Orders API across multiple servers

### 18.1. Context

A commerce system uses:

- **AS-A and AS-B:** two Authorization Server replicas behind a load balancer, sharing a Token Store consistent per policy.
- **Orders RS-1 and RS-2:** both serving audience `https://api.example.com/orders`.
- **OAuth client:** `shop-web` using Authorization Code + PKCE.
- **Opaque Bearer access token:** scope `orders.read` or `orders.write`, illustrative TTL **15 minutes**.
- **Introspection:** RS queries AS over HTTPS, authenticating the RS's own identity.
- **RS cache:** positive cache up to **15 seconds**, never exceeding `exp`, with a safety margin.

### 18.2. Case A — Synchronized clocks

~~~text
10:00:00 AS-A phát token T1:
         iat = 10:00:00, nbf = 10:00:00, exp = 10:15:00.

10:05:00 RS-1 nhận GET /orders/123 với T1.
         Introspection trả active=true, aud=Orders, scope=orders.read.
         RS-1 kiểm tra user-42 được xem đơn 123.
         -> Cho phép đọc.

10:15:00 RS-1 nhận lại T1.
         AS đã coi token hết hạn; introspection mới active=false.
         Cache cũ không được kéo dài qua exp.
         -> Từ chối.
~~~

Tokens are handled consistently using absolute timestamps, independent of the client's timezone.

### 18.3. Case B — RS-2 running 30 seconds fast

~~~text
Thời gian thực: 10:14:40.
RS-2 clock:    10:15:10.
AS clock:      10:14:40.

AS có thể trả active=true.
RS-2 thấy local exp đã qua -> từ chối sớm theo policy.
~~~

Operational actions:

1. Check offset/sync on RS-2.
2. Do not increase leeway indefinitely just to hide the bug.
3. If clock drift exceeds threshold, pull RS-2 from the pool or restrict it from verifying tokens until recovered per runbook.
4. Watch for 401 spikes **per instance** to distinguish clock bugs from real authorization errors.

### 18.4. Case C — RS-1 running 30 seconds slow

~~~text
Thời gian thực: 10:15:10.
RS-1 clock:    10:14:40.
AS clock:      10:15:10.

Nếu RS chỉ tin local exp, nó có thể nghĩ token vẫn còn hạn.
Nếu RS introspect mới, AS trả active=false.
Nếu RS dùng cache cũ quá hạn vì clock sai, có nguy cơ cho truy cập quá hạn.
~~~

This is why RSs need **trusted clocks**, controlled cache TTLs, and AS `active` checks per policy. Do not treat synchronized wall-clocks as solely an infrastructure-team problem.

### 18.5. Case D — Token revoked while cached

~~~text
10:07:00 RS-1 cache T1 là active=true, TTL=15 giây.
10:07:05 AS thu hồi T1.
10:07:15 Cache RS-1 hết TTL; introspection mới trả active=false.
~~~

In this example, there can be a **maximum revocation delay window of around 10 seconds** after the AS revokes, absent an invalidation mechanism. If this token authorizes high-risk payment operations, re-evaluate TTL, immediate invalidation mechanisms, or fresh introspection before the operation.

### 18.6. Case E — AS-B has replica lag

AS-A just issued T2 at `10:10:00`; AS-B has not yet read T2's record in the Token Store. An RS introspecting via AS-B receives `active:false`.

Do not conclude "clock skew" before checking **replication lag**. Distributed state bugs must be separated from time bugs: both cause inconsistent results, but their fixes differ.

### 18.7. Case F — AS unavailable

The RS receives a request using token T3 with no valid cache, yet the AS times out. Even if the request arrives before `exp` according to the RS, **being unable to verify the token** still forces the RS to **fail closed**.

If a cache exists matching issuer/audience/caller and within TTL, the RS can use it per policy, without extending token lifetime or skipping per-order permissions.

## 19. Server time and expiration test matrix

| Test | Data/condition | Expected result |
| --- | --- | --- |
| 1 second before `exp` | `now=exp-1`, active and policy valid | May be accepted |
| Exactly at `exp` | `now=exp` | Expired, rejected |
| 1 second after `exp` | `now=exp+1` | Rejected |
| 1 second before `nbf` | `now=nbf-1` | Not accepted if `nbf` is enforced |
| At `nbf` | `now=nbf` | Passes `nbf` check |
| `iat` unusually far in future | `iat > now` outside policy | Warn/reject per contract |
| `exp` in introspection in seconds | JSON number | Parsed properly as Unix seconds |
| `exp` in milliseconds | Value outside expected range | Not silently accepted with wrong unit |
| `exp` is string or object | Mistyped data per contract | Reject bad metadata when field is required |
| No `exp`, policy allows active-only | `active:true`, AS guarantees expiry | RS accepts only per AS guarantee and agreed cache TTL |
| No `exp`, policy requires timestamp | Missing internal mandatory field | Do not cache arbitrarily; reject or integration error |
| `expires_in=900` | Token response | Client understands 900 relative seconds |
| `expires_in` misread as milliseconds | Client refreshes immediately | Test catches unit bug |
| Timezones UTC and UTC+7 | Two representations of same instant | Same expiry conclusion |
| DST/local time changes | Display time changes | Does not alter expiration instant |
| RS fast by 30 seconds | AS active; RS local exp passed | Rejects conservatively, drift alert |
| RS slow by 30 seconds | Actual exp passed | Does not extend lifetime based on bad clock |
| AS replica has clock skew | Nodes A and B decide differently | Time sync issue detected/fixed |
| New token hits replica lag | Token not found immediately | Does not grant access; classified as replication lag |
| Forward clock jump | Batch of tokens rejected early | Monitoring detects and handles node |
| Backward clock jump | Local caches/TTLs risk extending | Monotonic deadline and clock policy prevent overrun |
| Timeout measured monotonically | Wall-clock changes mid-request | Timeout is not abnormally extended |
| Small configured leeway | Skew within permitted threshold | Handled consistently per contract |
| Unapproved large leeway | `exp` passed long ago | Rejected, no expanded access |
| AS `active:false` yet RS thinks unexpired | Trusted negative introspection | RS does not flip to active=true |
| AS `active:true` yet wrong aud | Valid time, wrong audience | RS rejects |
| AS `active:true` yet insufficient scope | Valid time, insufficient permission | RS rejects operation |
| Token revoked before `exp` | `revoked_at < exp` | Fresh introspection returns inactive |
| New positive cache, `exp` only 8s left | Max TTL 20s, margin 2s | Max TTL 6 seconds |
| Positive cache past `exp` | TTL left yet token expired | RS does not use |
| Cache across different issuer/RS | Same token text, different context | Results not reused |
| AS timeout, no valid cache | Cannot verify | Fail closed, possibly HTTP 503 |
| AS timeout, fresh cache | Valid context and expiry | Can use within TTL; still checks ACL |
| RS introspection credential failure | AS HTTP 401 | Handled as RS–AS error, does not mark token valid |
| Refresh token expired | Client requests refresh | AS rejects per policy |
| Client sets clock backward | Browser clock untrusted | Does not alter token status at AS/RS |
| Newly autoscaled node skewed | Readiness reports abnormal clock | Kept out of sensitive verification until fixed |
| Long-running write crosses exp | Request starts before exp, commits after exp | Follows defined revalidation/transaction policy |

**Prioritize testing** `exp-1`, `exp`, `exp+1`; slow clocks; `active:false` when local clock is unexpired; caches near expiry; revocations within TTL; and AS disconnections. These tests catch far more critical bugs than merely testing "whether the token exists."

## 20. Production checklist for server time

1. **Time source:** Do AS, RS, Token Store, and gateways/caches use managed UTC sources with monitored offsets?
2. **UTC/Unix:** Are `iat`/`nbf`/`exp` stored as absolute instants independent of display timezones?
3. **Units:** Are there explicit tests for seconds vs. milliseconds across Java, JavaScript, JSON, databases, and caches?
4. **Boundary:** Is `now >= exp` enforced as expired under strict policy?
5. **`nbf` and `iat`:** Are "not yet valid" and "issued at" separated, without inferring lifetime from `iat` alone?
6. **AS authority:** Does the AS control `expires_at`/`active` per state and policy without trusting client clocks?
7. **RFC 7662:** Is it understood that `active` is mandatory while `exp`/`iat`/`nbf` are optional per spec but can be required by contract?
8. **Issuer/audience:** Does the RS check the right AS/tenant/RS even when the token is unexpired?
9. **Clock skew:** Are drift thresholds, minimal leeway, and runbooks defined for nodes exceeding thresholds?
10. **Time sync:** Is there monitoring for NTP/time source status, offsets, sudden jumps, and sync failures?
11. **Monotonic duration:** Are timeouts, backoffs, and cache TTLs measured with an appropriate duration clock?
12. **Cache lifetime:** Is introspection TTL `min(policy TTL, exp-now-margin)`, never exceeding `exp`?
13. **Cache context:** Does caching isolate issuer, RS caller, tenant/audience, and use safe keys without leaking tokens?
14. **Do not cache infrastructure errors:** Are timeouts/TLS/5xx distinguished from `active:false`?
15. **Revocation:** Is the time from AS revocation to RS rejection measured and bounded?
16. **Consistency:** Is clock skew distinguished from replication lag, with both monitored?
17. **Server availability:** During AS outages with expired caches, does the RS fail closed instead of extending tokens?
18. **Refresh:** Do clients use `expires_in` to refresh early while the AS still checks refresh grant/state independently?
19. **Sensitive operations:** Do data-write endpoints evaluate pre-commit revalidation, ACLs, and business state?
20. **Logging:** Are useful timestamps and error codes logged without logging raw Bearer tokens, refresh tokens, or introspection credentials?
21. **Test clocks:** Are there unit tests with injected/fixed `Clock` at `exp-1`, `exp`, `exp+1`, `nbf`, and clock offsets?
22. **Incident drills:** Have slow/fast RS clocks, AS replica lag, revocation, and lost clock sync been tested?

**Conclusion:** In an opaque access token system, **server time** determines when a token is issued, when it becomes usable, and **when it expires**. The Authorization Server binds lifetime and status to the token; the Resource Server verifies via introspection and enforces caching, audience, scope, and business permission policies. Reliable UTC clocks, accurate timestamp units, bounded clock-skew leeway, cache TTLs never exceeding `exp`, and **failing closed when verification is impossible** are core requirements to prevent both false rejections and post-expiration acceptance.

## Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token issuance, `expires_in`, token responses, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing Bearer tokens and `invalid_token`/`insufficient_scope` responses.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `exp`, `iat`, `nbf`, optional metadata, and protecting introspection endpoints.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): semantics of `exp`/`nbf`/`iat`, NumericDate, and clock-skew leeway.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens and lifecycle impact.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): protecting Authorization Code in user-facing flows.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding tokens to target Resource Servers.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): requirements of the JWT access token profile for comparison with opaque tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): configuring introspection on the Resource Server.
- [Java SE — Clock API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html): injectable time source for testing time-sensitive logic.
