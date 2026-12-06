# Clock Skew

## 1. Why can a few seconds of skew cause OAuth 2.0 errors?

An **Authorization Server (AS)** issues an opaque access token with a 15-minute lifetime. A **Resource Server (RS)** receives the token, calls introspection to check its status, and uses `exp` metadata if provided. If the AS and RS clocks differ by 5 seconds, a request right near expiration can yield two different conclusions:

- RS clock **running fast**: the RS may think the token has expired while the AS still returns `active: true`.
- RS clock **running slow**: the RS may see `exp` has not arrived while the AS already considers the token expired or revoked.
- Different RS instances have differing clocks or cache refresh times: the same bearer token may succeed on one node and fail on another.

This phenomenon is called **clock skew** — the discrepancy between how different machines observe time. In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, understanding it is essential for safely verifying opaque tokens via **OAuth 2.0 Token Introspection (RFC 7662)** while managing scope, audience, lifetime, revocation, caching, and fault tolerance.

**Clock skew does not grant a token extra permissions.** However, it can cause the system to **reject prematurely** or, if handled loosely, **accept past the intended deadline**. This is both an availability issue and a security issue.

> **Principle:** Clock synchronization is foundational. Apply only a small, bounded time tolerance (*leeway*) per contract; do not use clock skew as an excuse to ignore `active`, `exp`, `nbf`, audience, scope, or revocation status.

## 2. Which components' clocks are involved?

A distributed system has multiple time sources:

| Component | Uses time for what? | Risk when clocks drift |
| --- | --- | --- |
| **Authorization Server** | Recording issuance time, expiration, evaluating token/grant status | Issuing tokens with past/future timestamps; introspection returning different results across AS instances |
| **Resource Server** | Verifying metadata lifetime, expiring caches, logging audits | Accepting late or rejecting early |
| **Client** | Scheduling new token requests based on `expires_in`, renewing before expiry | Refreshing too early/late; API requests failing |
| **AS state store** | Storing `expires_at`, `revoked_at`, grant version timestamps | Writers/readers may observe inconsistent state and timestamps |
| **RS introspection cache** | Calculating entry TTL, handling invalidations | `active:true` metadata may be used for too long |
| **Gateway/sidecar** | Verifying JWTs or sender proofs if assigned | Results differing from RS logic |
| **Audit system** | Recording event ordering, tracking revocation lag | Misjudging incident timing or SLOs |

Clock skew differs from **network latency**, **replication lag**, and **cache staleness**:

- *Clock skew*: two machines' clocks do not indicate the same instant.
- *Network latency*: requests/responses take time traveling from one machine to another.
- *Replication lag*: token state replicas have not yet seen new records or revocation events.
- *Cache staleness*: the RS uses an introspection snapshot from before a state change.

These factors can **stack**, but must be measured separately to find the true root cause. If an RS uses a 60-second cache after revocation, perfect clock synchronization **does not make the cache see the revocation immediately**.

## 3. Common time markers: `exp`, `nbf`, `iat`, and `expires_in`

### 3.1. `exp` — expiration time

`exp` is the point in time after which the token **is no longer accepted** per the corresponding claim semantics. In **JWT (RFC 7519)**, the current time must be **before** `exp` for the token to remain valid:

```text
Hợp lệ theo ranh giới exp (không áp dụng leeway):
    now < exp

Hết hạn:
    now >= exp
```

**At the exact instant `exp`, the token is already expired**, not still usable for one last second. Implementations that use `now <= exp` easily cause boundary bugs.

### 3.2. `nbf` — not before

`nbf` is the time **before which the token must not be used**:

```text
Hợp lệ theo ranh giới nbf (không áp dụng leeway):
    now >= nbf
```

If an RS is 3 seconds ahead of the AS clock, a token with `nbf` issued by the AS may be treated by the RS as not yet valid or prematurely valid depending on how the clock is offset.

### 3.3. `iat` — issued at

`iat` describes when the token was issued. **`iat` is not by default an expiration condition or start-of-validity condition.** A system may have a separate policy rejecting `iat` too far in the future, or limiting token age for a sensitive action, but must **explicitly define its own policy**.

Do not replace `nbf` with `iat` or assume any token with `iat > now` is forged if the profile/contract does not specify that. Conversely, an `iat` many hours in the past does not by itself prove a token has expired if `exp` and policy do not indicate so.

### 3.4. `expires_in` — duration, not an absolute timestamp

In an OAuth 2.0 token response, `expires_in` is typically the **number of seconds of access token lifetime expressed relatively**. Example:

```json
{
  "access_token": "otk_example_reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

The Client can use `expires_in` to **schedule early refresh**, but the RS **must not take a Client-supplied value** as a trusted expiration. The authoritative source for the RS is token state and metadata verified by the AS, or the token validation mechanism agreed upon by both parties.

## 4. Time units: Unix seconds, milliseconds, and timezones

In RFC 7519, `exp`, `nbf`, and `iat` use the **NumericDate** type: seconds since the Unix epoch `1970-01-01T00:00:00Z`, per POSIX/UTC time conventions. NumericDate can represent fractional seconds. When RFC 7662 returns these timestamps, the corresponding time semantics apply.

Common errors:

| Mistake | Example | Consequence |
| --- | --- | --- |
| Confusing seconds with milliseconds | Comparing `exp=1893456000` with `Date.now()≈1893456000000` | Token treated as expired very prematurely |
| Confusing timezones | Treating `exp` as 20:00 local time even though it represents UTC | Off by hours, not just seconds |
| Casting `exp` to string and comparing lexicographically | `"100" < "99"` in string comparison | Wrong comparison result |
| Rounding without rules | `Math.round(nowSeconds)` | Boundary bugs around `exp` |
| Using user device display clock for server-side authorization | Client self-reports time | Callers can alter or spoof it |
| Not validating time data types | JSON `exp` becomes object/`NaN` in code | Logic may skip the expiration check |

**UTC is not a clock synchronization method.** Two machines both displaying UTC can still be 7 seconds apart. Timezone is how time is **formatted/represented**; clock skew is the difference in **what instant machines think is now**.

If an application is in `Asia/Ho_Chi_Minh`, displaying dates/times to users can convert to UTC+07:00, but token checks should still compare **absolute timestamps** per contract without manually adding/subtracting 7 hours.

## 5. Example: same token, three machines with different times

Suppose an opaque token has `exp` corresponding to **12:00:10 UTC**. At actual time **12:00:08 UTC**:

| Component | Clock reading | Assessment comparing `now < exp` |
| --- | --- | --- |
| AS on time | 12:00:08 | Token not yet expired |
| RS-A fast by 4 seconds | 12:00:12 | Thinks token expired, rejects early |
| RS-B slow by 5 seconds | 12:00:03 | Thinks 7 seconds left, though actually only 2 seconds left |

At actual time **12:00:13 UTC**, RS-B still reads **12:00:08**. If checking only the RS clock and `exp` metadata, it could **accept a token actually expired by 3 seconds**.

When the RS makes a **fresh** introspection call and the AS already evaluates the token as `active:false`, the RS must reject even if the RS clock is slow. However, if the RS holds a **prior positive cache**, the situation is trickier because the cache does not yet have the new response.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R1 as RS-A clock nhanh +4s
    participant R2 as RS-B clock chậm -5s
    participant A as AS clock chuẩn
    Note over A: exp của token = 12:00:10 UTC
    Note over C: Thời điểm thực tế 12:00:08 UTC
    C->>R1: Request với opaque token
    R1->>A: Introspect
    A-->>R1: active=true, exp=12:00:10
    R1->>R1: Local now=12:00:12, đã vượt exp
    R1-->>C: Từ chối sớm theo policy
    C->>R2: Request với cùng token
    R2->>A: Introspect
    A-->>R2: active=true, exp=12:00:10
    R2->>R2: Local now=12:00:03, chưa hết exp
    R2-->>C: Có thể cho phép nếu đủ audience/scope/quyền
```

The diagram only illustrates clock skew's effect on **the `exp` check step at the RS**. Another implementation might delegate time checks to the authenticated AS or have a separate leeway contract, but **there is no general rule that every RS must allow tokens after `exp`**.

## 6. How does clock skew relate to token introspection?

Per **OAuth 2.0 Token Introspection (RFC 7662)**, the RS can send the token to the AS:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_reference&token_type_hint=access_token
```

Example AS response:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "iat": 1893455100,
  "nbf": 1893455100,
  "exp": 1893456000
}
```

**`active` is a mandatory property in a successful introspection response.** Fields `exp`, `nbf`, `iat`, `scope`, `aud`, and `iss` are **optional per RFC 7662**, though an RS–AS contract may require them for full verification.

**Introspection `active:true` is the AS's assessment of token state at the time the AS checked it**, not a "permanent certificate." The RS must still verify scope/audience/resource permissions and, if required by contract, time checks under its clock skew policy.

If the AS returns:

```json
{
  "active": false
}
```

the RS **must reject**. One cannot argue "the AS might be 5 seconds fast so let the token through despite `active:false`." `active:false` can also result from the token being revoked, nonexistent, or withheld from the caller; one cannot assume by default it is merely a clock error.

If the AS times out or returns `5xx`, that is **unable to verify**, not an implicit `active:true`.

## 7. Separating AS clock and RS clock in the final decision

AS and RS may carry different responsibilities:

- **AS** evaluates whether the token exists, belongs to a valid grant, is unrevoked, and remains valid per the authoritative clock/policy.
- **RS** verifies metadata comes from a **trusted AS**, `active`, matching audience, sufficient scope, and record access permissions. The RS may apply additional `exp` or `nbf` checks if required by contract.

There are two design models:

| Model | How time is checked | Requirements |
| --- | --- | --- |
| **AS fully manages time validity** | RS trusts `active` from fresh introspection and does not calculate `exp` itself if contract allows | AS must check expiration properly; RS must have appropriate cache/TTL and source authentication |
| **AS verifies status, RS additionally checks `exp`/`nbf`** | RS enforces time policy on AS-returned metadata | Requires timestamps present, right units, synced RS clocks, and exact leeway rules |

The first model **does not permit the RS to trust an `active:true` snapshot indefinitely**. If caching introspection, the RS needs a conservative deadline; when cache expires it must re-introspect.

The second model adds an extra control layer, but can cause **false rejections** if the RS clock runs fast. Conversely, if the RS uses an overly wide tolerance for `exp`, it can **unintentionally extend token usage time**.

There is no benefit when both AS and RS "add a few minutes" to the same deadline without designing overall risk. **Multi-layer leeway must not accidentally stack to create a larger acceptance window than desired.**

## 8. What is leeway and how far may it be applied?

**Leeway** is a small configured time tolerance to avoid false rejections due to clocks or latency. RFC 7519 permits a small tolerance for `exp` and `nbf` during JWT verification to account for clock skew; the specification **does not mandate a single number**.

For example, when a JWT verifier accepts leeway `L=3` seconds:

```text
Không leeway:
    exp hợp lệ khi now < exp
    nbf hợp lệ khi now >= nbf

Một chính sách JWT có leeway 3s:
    exp có thể được chấp nhận khi now < exp + 3
    nbf có thể được chấp nhận khi now + 3 >= nbf
```

**This is a choice of a JWT verification policy**, not a requirement of RFC 7662 and not a default recommendation to extend opaque access token lifetimes.

### Different considerations for `exp` and `nbf`

| Check | What can tolerance help with? | Risk |
| --- | --- | --- |
| **`nbf`** | Avoid rejecting newly issued tokens when the RS clock is slightly slow | Accepting tokens **before their permitted start time** |
| **`exp`** | Avoid early rejections when the RS clock is running fast | Allowing tokens **after their expiration time** |
| **`iat`** | Avoid treating newly issued tokens as "from the future" due to slow RS clock | Ignoring tokens with abnormal timestamps from misconfiguration or attacks if set too wide |

For sensitive APIs, one may choose **no leeway after `exp`** and instead enforce strict clock synchronization and use a *safety margin* to stop using tokens **earlier**. If policy accepts `exp` leeway, the **maximum extended usage window** must be documented and tested.

**Do not set one variable `CLOCK_SKEW=300` across all components without examining which checks it extends.** With a stolen bearer token, adding 300 seconds can grant 5 extra minutes of token use.

## 9. Do not extend `exp` when AS already returned `active:false`

Suppose a token has `exp=12:00:10` and the RS measures `now=12:00:12`. The AS returns:

```json
{"active": false}
```

The RS must reject, **regardless of whether 3 seconds of leeway is configured for local `exp` checks**. Tolerance never turns a token the AS determined to be inactive into active.

Conversely, suppose the AS returns `active:true`, `exp` is present, and the RS measures `now=12:00:12`:

- If the RS contract requires `now < exp` with no leeway → RS rejects.
- If the contract applies bounded leeway to `exp` → RS may accept within that window when all other conditions pass, accepting the lifetime-extension risk.
- If the AS is the sole time decision-maker per contract → RS must still apply TTL/cache policy and resource permissions, never extending `active` after cache expiration.

The deciding factor is **pre-defined policy**, not ad-hoc rule changes because a specific request failed.

### Same for `nbf`

A token with `nbf` in the future where the AS returns `active:false` cannot be permitted by the RS by "subtracting 5 seconds." If the AS returns `active:true` while `nbf` is in the future per the RS clock, the RS must follow the defined time-checking contract rather than picking whatever favors availability.

## 10. How much clock skew is acceptable?

No single number fits all systems. A public image-reading service has different requirements from a financial API or infrastructure control API. What needs to be specified:

1. **Maximum acceptable clock offset** for AS, RS, gateways, and verification nodes.
2. **Separate leeway** for checks needing tolerance, if any; not necessarily the same value for `exp`, `nbf`, and proof replay.
3. **Risk budget**: may tokens be accepted past `exp`, and for how long?
4. **Alert thresholds and actions** when NTP loses sync or offset exceeds limits.
5. **Multi-zone sync checks**: different AS/RS instances must reach consistent decisions per policy.

**Illustrative** policy example, not standard values:

```yaml
time_validation:
  clock_offset_warning_seconds: 1
  clock_offset_critical_seconds: 3
  not_before_leeway_seconds: 2
  expiration_leeway_seconds: 0
  cache_expiration_safety_margin_seconds: 3
```

Interpretation: the system wants to detect clocks off by more than 1 second, act at 3 seconds, allow up to 2 seconds tolerance on `nbf` per contract, and **not allow tokens to outlive `exp` via RS leeway**. The cache includes a safety margin to mitigate a slow RS clock.

**Do not copy this config verbatim into production.** Values must derive from business requirements, actual clock precision, SLOs, and threat models.

## 11. Time synchronization: NTP, chrony, PTP, and monitoring

Preventing clock skew is better than patching every error with wide leeway. In real infrastructure, servers need time synchronization mechanisms such as **NTP** (for example `chrony`/`systemd-timesyncd` on applicable OSes) or **PTP** when high precision is needed and supported by the platform.

Some practices:

- Use **trusted time sources**, configured and monitored; avoid taking time from arbitrary Client-controlled endpoints.
- Monitor **clock offset**, sync status, stability, and sync source on every node.
- Alert when offset exceeds thresholds; decide whether a drifted RS should **stop authorizing requests** until resynchronized.
- Check container/image behavior, host clocks, and virtualization environments; containers typically share the host clock, so host faults affect every container on it.
- Test behavior after restarts, VM snapshot/restore, suspend/resume, and region failovers.
- Verify policy compatibility with how the infrastructure provider handles leap seconds or *leap smear*.

**NTP does not guarantee every node is always exact.** Network latency, hardware, misconfiguration, sync sources, time-path attacks, and system events can introduce drift. Monitoring actual offset matters more than merely checking "the NTP service is running."

### Do not take time from unauthenticated HTTP `Date` headers

An AS may return a `Date` header, but the RS should not rely on it as an authoritative time source to expand access, especially if responses can be altered by intermediaries or lack a contract. Timestamps from trusted systems can be used for **observation/comparison**; clock adjustment belongs in the time-management layer, not decided per OAuth request.

## 12. Wall clock and monotonic clock serve different purposes

This is an important distinction for security:

| Clock type | Used for what? | Notes |
| --- | --- | --- |
| **Wall clock / UTC timestamp** | Comparing absolute timestamps `exp`, `nbf`, `iat` and logging audits | Can jump forward/backward on clock adjustments, reboots, or sync |
| **Monotonic clock** | Measuring timeout durations, in-process TTLs, latency | Does not represent a UTC date/time and must not be compared directly to `exp` |

For example, `expires_at=12:00:10 UTC` must be compared against a **trusted UTC wall clock**. Meanwhile, a cache entry with `ttl=5 seconds` should be managed by **elapsed time** using the runtime/cache's monotonic mechanism if available.

If the RS wall clock is stepped backward 2 minutes after a cache entry is created, a TTL implemented as `expires_at_wall - now_wall` could accidentally last longer. A monotonic deadline keeps the TTL moving toward expiration within the same process despite minor wall-clock adjustments.

However, **monotonic clocks do not solve everything**:

- After a restart, cache state must be rebuilt using reliable rules; do not reuse monotonic deadlines from an old process.
- When the wall clock is no longer trustworthy, comparing absolute `exp` remains risky.
- Distributed caches may have TTLs managed by the cache server; you must understand that system's clock and mechanisms.

**A good strategy generally uses both**: synchronized wall clocks to check absolute timestamps and monotonic durations to manage timeouts/TTLs.

## 13. Introspection caching: where clock skew easily becomes a vulnerability

Opaque tokens are usually verified by the RS via introspection; calling the AS on every request can cost latency. The RS may **cache `active:true` responses briefly** if policy allows.

Suppose the AS returns:

```json
{
  "active": true,
  "exp": 1893456000,
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"]
}
```

To avoid keeping metadata too long, positive caches need a TTL bounded by multiple conditions:

```text
remaining_seconds = exp - trusted_rs_now

positive_ttl = min(
    configured_max_positive_ttl,
    remaining_seconds - expiration_safety_margin,
    revocation_staleness_budget,
    other_security_limits
)

if positive_ttl <= 0:
    do_not_cache_as_positive()
else:
    cache_verified_metadata_for_bounded_ttl(positive_ttl)
```

`expiration_safety_margin` **shortens**, rather than extends, the TTL to handle clock skew per policy. If the RS could be a few seconds slow, using `exp - now` without a margin can let a cache entry live **past `exp` in real time**.

**Warning:** Do not compute TTL once and skip all checks. On a cache hit, the RS must still verify the cache is unexpired, match audience/scope/permissions, and evaluate current time policy if required by contract. If `exp` is missing, the RS needs a sufficiently trusted AS–RS contract to choose a conservative TTL or skip caching; if `exp` is mandatory, it must reject.

### Cache keys and per-resource state

Cache keys must not be just the token or `sub` when introspection results depend on issuer, RS/caller, audience, tenant, or policy. You can derive a **protected fingerprint/HMAC** from the token and context dimensions so raw tokens are not stored in exposed keys. Positive caches must be protected and never share metadata arbitrarily across RSs.

**Do not extend TTL when the AS loses connectivity.** If cache time has expired and introspection times out, the RS must not keep the token "active for 5 more minutes for service stability."

## 14. Clock skew, token revocation, and detection delay

A token can be revoked **before** `exp`. How quickly the RS stops accepting it after revocation depends on:

- When the AS commits the state change (`t_commit`).
- Whether AS replicas see the revocation promptly.
- Whether the RS is using a positive introspection cache.
- Whether invalidation events reach all RS instances.
- Whether clocks and metrics are measured on the same trusted time base.

```mermaid
sequenceDiagram
    autonumber
    participant R as Resource Server
    participant K as Introspection cache
    participant A as Authorization Server
    R->>A: Introspect token T
    A-->>R: active=true, exp=...
    R->>K: Cache với TTL bảo thủ
    Note over A: t_commit: revoke token T
    Note over R: Đồng hồ RS lệch -4 giây
    R->>K: Request tiếp, cache hit
    K-->>R: Metadata active=true từ trước revoke
    Note over R: Sau khi TTL hết/invalidation
    R->>A: Introspect lại T
    A-->>R: active=false nếu AS thấy revoke
    R->>R: Từ chối token
```

Leeway **is not a mechanism to restore revocation state**. Even if local RS time is still before `exp`, an `active:false` response from a trusted AS must be rejected.

### Do not measure revocation SLOs using two arbitrary timestamps

If the AS logs `t_commit=12:00:05` while the RS clock is off by 4 seconds, subtracting `t_enforced_RS - t_commit_AS` directly can produce **negative latency or errors of several seconds**. Accurate SLO measurement requires time synchronization, measuring offset/uncertainty, and optionally end-to-end measurement from a test agent with a reliable monotonic clock.

A claim that "every RS rejects within 10 seconds after revoke" requires testing **all zones/instances**, not just confirming the AS database wrote `revoked_at`.

## 15. Clock skew at the AS: newly issued token unusable at RS

Clock skew can also affect **issuance time**:

1. AS-A creates a token when its clock reads 12:00:05, writing `nbf=12:00:05`.
2. RS-B is 8 seconds slow, so it reads 11:59:57.
3. The Client just received the token and calls the API.
4. If RS-B checks `now >= nbf` independently, it rejects even though the token was just validly issued.

This is a **false rejection from clock skew**, not necessarily a forged token. Solutions:

- Synchronize AS-A and RS-B first.
- Decide whether the RS needs to check `nbf` itself or whether AS `active` is already the deciding source per contract.
- If using leeway for `nbf`, bound it to an accepted threshold and evaluate the consequences of early acceptance.
- Do not turn any `active:false` from the AS into `active:true` via "clock skew."

Another issue is **read-after-issue replication lag**: AS-A wrote the token, but AS-B has not seen the record yet. That is **data latency**, not clock skew. Increasing `nbf` leeway cannot fix AS introspection failing to find the token.

### When the AS issues `exp` based on an inaccurate clock

If the AS clock is significantly fast or slow, even **the timestamps written to the token record** can differ from real time. The fix is not just tweaking the RS verifier: protect the **issuing clock source**, test issuance, and consider revoking/reissuing tokens issued with wrong timestamps depending on risk.

## 16. Clock skew on the Client: renewing tokens before expiration

Clients typically receive `expires_in` and may need to request a new access token before expiration. If the Client waits until the exact **final second**:

- Network latency and request processing time can make the token expire before the RS checks it.
- An inaccurate Client clock can schedule renewal late.
- A cluster of many Client instances may refresh simultaneously, causing a *thundering herd*.

For example, with `expires_in=900` seconds, the Client can schedule refresh **earlier than expiry** by an amount suited to latency, clock drift, and load variance. A duration-based calculation:

```text
received_at_mono = monotonic_now()
expires_in_seconds = 900
refresh_early_seconds = configured_safety_window

refresh_deadline_mono =
    received_at_mono + expires_in_seconds - refresh_early_seconds
```

Clients should not modify `expires_in` to a larger number to "avoid refreshing." This field coordinates scheduling; **the RS still reserves the right to reject** based on actual state at the AS.

When using refresh token rotation, concurrent refresh requests require consistent coordination on the Client and atomic transactions at the AS. Synchronized clocks **do not replace** replay protection or securing refresh tokens.

## 17. How do opaque tokens and JWTs differ on clock skew?

| Topic | Opaque access token + introspection | Locally verified JWT access token |
| --- | --- | --- |
| Source of truth | AS manages token/grant state and returns `active` | RS checks signature and claims from issued JWT |
| Checking `exp` | Can be at AS and/or RS per contract | RS usually checks `exp` claim directly |
| Checking `nbf` | AS/RS per contract, field may not be returned | RS checks `nbf` if present per profile/verifier |
| Typical clock skew | Skew between AS–RS, RS cache, AS replicas | Skew between issuing AS and verifying RS/gateways |
| Leeway | **Custom policy**, RFC 7662 does not mandate extending `exp` | RFC 7519 allows small leeway when verifying `exp`/`nbf` |
| Early revocation | AS can return `active:false` when seeing new state | Needs additional state mechanism for immediate revocation |
| During AS outage | RS may fail to introspect on cache miss | RS can verify locally if trusted keys and policy remain valid |
| Role of cache | Introspection response cache has TTL and staleness risk | Key/JWKS cache or revocation state also has its own bounds |

**Parsing a JWT's claims is not verification.** Before trusting `exp`/`nbf`/`iss`/`aud`, the RS must verify signature, algorithm, and key source against the configured issuer, along with matching token type/profile. Never pull claim data from an unverified JWT to decide access.

With opaque tokens, do not try Base64-decoding the string to deduce `exp`. **Token format alone does not determine time policy**; verification mechanisms and the AS–RS contract are the trusted source.

## 18. Example code checking expiration at RS under conservative policy

The following **illustrative Node.js/JavaScript** example assumes **the RS received an introspection response from an authenticated AS**, the contract requires numeric `exp`, and requires checking `iss` and `aud`. The RS chooses **not to extend `exp`**, allows small leeway on `nbf`, and uses a safety margin to avoid accepting near expiration.

```javascript
const POLICY = Object.freeze({
  issuer: "https://auth.example.test",
  audience: "https://orders-api.example.test",
  requiredScope: "orders.read",
  notBeforeLeewaySeconds: 2,
  expirationSafetyMarginSeconds: 3
});

function validNumericDate(value) {
  // RFC 7519 NumericDate có thể chứa phần lẻ giây.
  return typeof value === "number" && Number.isFinite(value);
}

function matchesAudience(aud, expected) {
  if (typeof aud === "string") return aud === expected;
  return Array.isArray(aud) &&
    aud.every(x => typeof x === "string") &&
    aud.includes(expected);
}

function parseScopeSet(rawScope) {
  if (typeof rawScope !== "string") return new Set();
  if (rawScope.length === 0) return new Set();
  // Giả định response scope tuân thủ danh sách SP-delimited.
  return new Set(rawScope.split(" "));
}

function validateIntrospectionMetadata(meta, nowMillis = Date.now()) {
  if (!meta || typeof meta !== "object" || Array.isArray(meta)) {
    return { ok: false, reason: "bad_response" };
  }
  if (meta.active !== true) {
    return { ok: false, reason: "inactive" };
  }
  if (meta.iss !== POLICY.issuer ||
      !matchesAudience(meta.aud, POLICY.audience)) {
    return { ok: false, reason: "issuer_or_audience_mismatch" };
  }

  if (!validNumericDate(meta.exp)) {
    return { ok: false, reason: "missing_or_invalid_exp" };
  }
  if (meta.nbf !== undefined && !validNumericDate(meta.nbf)) {
    return { ok: false, reason: "invalid_nbf" };
  }
  if (meta.iat !== undefined && !validNumericDate(meta.iat)) {
    return { ok: false, reason: "invalid_iat" };
  }

  const nowSeconds = nowMillis / 1000; // JS Date.now() là ms.

  // Bảo thủ: ngừng dùng sớm, KHÔNG cộng leeway vào exp.
  if (nowSeconds >=
      meta.exp - POLICY.expirationSafetyMarginSeconds) {
    return { ok: false, reason: "expired_or_too_close_to_expiry" };
  }

  if (meta.nbf !== undefined &&
      nowSeconds + POLICY.notBeforeLeewaySeconds < meta.nbf) {
    return { ok: false, reason: "not_yet_valid" };
  }

  const grantedScopes = parseScopeSet(meta.scope);
  if (!grantedScopes.has(POLICY.requiredScope)) {
    return { ok: false, reason: "insufficient_scope" };
  }

  return { ok: true, principal: meta.sub ?? null };
}
```

**This is only one middleware component**, not complete token validation. Before calling this function, the RS must have authenticated the AS and introspection caller, checked HTTP/schema, handled timeouts/`5xx`, cache TTL, token size limits, and resolved the trusted issuer from config. After `ok:true`, the RS must still check record, tenant, Client, and sender-constraint permissions if applicable.

The `iat` check in the example only checks **data type**, not "too far in the future," because that must be an **explicitly chosen** policy. If a route requires another `iat` condition, write it explicitly and test it.

`parseScopeSet` is illustrative; production code should validate `scope` syntax per contract and not accept malformed data or implicit wildcards. **Protecting the RS clock from large drift** remains necessary despite the safety margin.

## 19. Example computing cache TTL without exceeding timestamp boundaries

An introspection response can be reused across requests if the RS caches briefly. Suppose the RS has a synchronized `nowSeconds`, mandatory `exp`, and policy allowing caching up to 10 seconds.

```javascript
function positiveCacheTtlSeconds(meta, nowSeconds, config) {
  if (meta?.active !== true ||
      typeof meta.exp !== "number" ||
      !Number.isFinite(meta.exp)) {
    return 0;
  }

  const remaining =
    meta.exp - nowSeconds - config.expirationSafetyMarginSeconds;
  return Math.max(
    0,
    Math.min(
      config.maxPositiveTtlSeconds,
      config.revocationStalenessBudgetSeconds,
      remaining
    )
  );
}

// Ví dụ cấu hình (không phải mức mặc định chung):
// maxPositiveTtlSeconds: 10
// revocationStalenessBudgetSeconds: 6
// expirationSafetyMarginSeconds: 3
```

When a cache entry is created, an implementation should set a **deadline using monotonic duration** for the process lifetime, rather than continually extending lifetime using a wall clock that can step backward.

**However, TTL and checking `exp` are not completely independent.** If the AS clock issued `exp` off by 2 minutes or the RS clock drifts past the designed safety margin, even the conservative formula cannot guarantee real-time deadlines. Thus **measuring offset and failing closed past thresholds** is necessary.

### `exp` absent from the introspection response

RFC 7662 does not mandate `exp`. Two pre-designed possibilities exist:

1. API/RS contract requires `exp` → missing `exp` is **insufficient evidence**, RS rejects and does not cache positively.
2. AS contract guarantees `active` and lifetime by other means → RS can choose not to cache or cache very briefly within an approved limit; do not fabricate `exp` from Client-supplied timestamps.

If the clock is untrustworthy, **do not use the HTTP response `Date` or Client-reported `expires_in` to self-restore access**.

## 20. Clock jumps, VM restarts, and clocks stepped backward

Besides steady drift of a few seconds, machine clocks can **jump suddenly** when:

- A VM/container host is restored from a snapshot;
- NTP performs a large step after losing sync;
- A node resumes from suspend/hibernation;
- Time configuration or sync source changes on the machine;
- Infrastructure incident or system time tampering occurs.

### Backward jump case

If the RS jumps backward from 12:00:20 to 12:00:00, a token with `exp=12:00:10` can **look valid again** if the application relies solely on the local wall clock.

**Never allow a token confirmed expired to "resurrect"** just because the clock stepped backward. Protections can include monitoring clock health, marking a node untrusted upon detecting large jumps, never reusing expired caches, and requiring re-verification via trusted sources upon recovery.

### Forward jump case

If the clock jumps forward 2 minutes, the RS may reject large numbers of live tokens. Do not "fix" this by setting a 5-minute leeway for all tokens. Fix the time source and define behavior while the service cannot trust `now`.

For caches, use monotonic durations and re-establish safely after restart. For token validation, authoritative time sources and clock-health policies remain mandatory.

## 21. Leeway does not apply identically to every related protocol

Beyond `exp`/`nbf`, an OAuth system may involve other timestamps:

| Surface | Example | Rule to remember |
| --- | --- | --- |
| **JWT access token** | `exp`, `nbf`, `iat` | Tolerance per RFC 7519 and configured token profile |
| **Opaque token introspection** | `active`, optional `exp`/`nbf` | AS is the state source; RS checks per contract |
| **Client assertion JWT** | `exp`, `iat`, `jti` | Has its own lifetime, AS audience, and replay protection per client auth method |
| **DPoP proof** | `iat`, `jti`, `htu`, `htm` | Time/replay window per DPoP profile; **do not** copy access token leeway |
| **TLS certificate** | `notBefore`, `notAfter` | Certificate checked per TLS/PKI stack; do not widen due to token clock skew |
| **Session cookie** | `Max-Age`, `Expires` | Separate lifetime mechanism; not identical to access token `exp` |
| **Refresh token** | Absolute expiry, idle timeout, rotation state | AS decides validity per policy; access token `expires_in` does not mean refresh token expires identically |

Setting **a single shared leeway variable** and applying it to JWT signature verification, DPoP proof freshness, client assertions, and cache TTL can inadvertently widen replay windows. Each credential type requires its own **threat model and time policy**, thoroughly tested.

## 22. Handling 401/403/503 errors for time-related issues

The RS must distinguish genuinely invalid tokens from verification failures:

| Situation | Assessment | Usually appropriate response |
| --- | --- | --- |
| No bearer token | Missing credential | `401`, `WWW-Authenticate: Bearer` |
| Introspection returns `active:false` | Token inactive in caller context | `401`, possibly `invalid_token` |
| Token past verified `exp` per contract | Invalid in time | `401`, possibly `invalid_token` |
| Token before `nbf` beyond allowed tolerance | Not yet accepted | `401`, possibly `invalid_token` |
| Valid token lacking scope | Insufficient operation scope | `403`, possibly `insufficient_scope` |
| Right scope, no permission on record | Insufficient business authorization | `403` or `404` per policy |
| AS timeout/`5xx`, cache expired | Cannot verify | **Fail closed**; `503` or appropriate infrastructure error |
| RS clock health exceeds threshold, cannot trust `now` | Cannot safely verify time | Do not grant access; raise appropriate operational incident |
| RS introspection credentials rejected | RS–AS error | Do not assume the Client's token definitely expired |

Example `401` per **RFC 6750**:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Do not return internal JSON containing `sub`, tokens, exact system clock, or sensitive security analysis to the Client. In protected operational logs, record **decision category** and clock health status to separate clock faults from real revocations.

## 23. Monitoring clock skew and key metrics to measure

A system that only logs `token_expired` cannot tell whether tokens actually expired or a node's clock is wrong. Additional infrastructure and token-validation metrics are needed:

| Suggested metric | Measures what? | Notable signals |
| --- | --- | --- |
| `clock_offset_seconds` | Time offset measured by sync service on each node | Exceeding warning/critical thresholds |
| `clock_sync_healthy` | Sync source status | Prolonged loss of sync |
| `clock_jump_events_total` | Count of detected clock step jumps | VM restore, time sync fault |
| `token_expired_denials_total` | Requests rejected due to `exp` | Sharp spike on a single RS node |
| `token_not_before_denials_total` | Requests rejected due to `nbf` | Spike when AS/RS clocks diverge |
| `introspection_latency_ms` p95/p99 | AS call latency | Must be factored into cache/refresh margins |
| `introspection_cache_hit_ratio` | Ratio of snapshot hits | Too high with large TTL can increase revocation staleness |
| `introspection_error_rate` | Timeouts/`5xx`/schema errors | RS unable to verify many requests |
| `revocation_commit_to_enforced_ms` | End-to-end revocation lag | Exceeding security SLO |
| `refresh_early_failures_total` | Client refresh failures despite early scheduling | Credential/grant/Client clock issues |

Metrics must have **appropriate label cardinality**; never place raw tokens, refresh tokens, emails, or `sub` as labels. Audits can use request IDs and controlled issuer/RS IDs; if token fingerprints are needed, protect them with clear retention rules.

### Using a histogram of remaining age

A useful observation is the distribution of `exp - now` when the RS receives a request. If many requests are rejected within **1–3 seconds before expiration** on the same node, check clock offset, request latency, and safety margins. Do not blindly patch by extending every token's expiration by 60 seconds.

## 24. Clock skew and token expiration testing checklist

| Test | Condition | Expected result |
| --- | --- | --- |
| `exp` boundary | `now = exp - 0.001`, no margin | Still before expiration |
| Exact `exp` | `now = exp` | Expired when no `exp` leeway |
| After `exp` | `now = exp + 1` | Rejected per strict policy |
| `nbf` boundary | `now = nbf` | Passes `nbf` check when no other constraints apply |
| Before `nbf` | `now = nbf - 5`, 2s leeway | Rejected |
| Within `nbf` leeway | `now = nbf - 1`, 2s leeway | May pass `nbf` check per policy; must still pass all other checks |
| Fast RS clock | RS +4s, AS on time, token near `exp` | Rejects early per strict policy; offset detected |
| Slow RS clock | RS -5s, token expired per AS | AS `active:false` must be rejected |
| AS replicas with different clocks | Two AS instances return different results | Time source inconsistency detected/fixed per policy |
| Introspection `active:false` | RS configured with 30s leeway | **Still rejected**, never overrides AS |
| Missing `exp` | Route requires `exp` | Do not grant access or cache positively |
| `exp` is a string | `"1893456000"` | Do not coerce when schema requires number |
| `exp` in milliseconds | 13-digit value mismatching contract | Validation catches anomaly; does not auto-convert or grant access |
| Slightly future `iat` | RS clock slow by a few seconds | Handled per `iat` policy; do not assume forged token automatically |
| Far-future `iat` | Token metadata violates profile | Blocked/alerted per defined contract |
| Backward clock jump | RS clock jumps back 2 minutes | Do not resurrect expired tokens/caches |
| Forward clock jump | RS clock jumps forward 2 minutes | Clock health alert and no blanket leeway expansion |
| Cache near `exp` | `remaining=2s`, margin=3s | Do not cache positively per formula |
| Expired cache TTL | AS loses connection after entry TTL expires | Fail closed, do not extend |
| Revoke while RS has cache | AS commits revoke, RS has short positive cache | Blocking delay stays within approved budget |
| Two-zone test | RS in two zones with different offsets | Outcomes follow the same policy |
| JWT verify | Unverified JWT with valid `exp` | Never trust claims before signature verification |
| Client refresh scheduling | Simulated `expires_in` and network latency | Refreshes before deadline with safety window |
| Sender proof | Skewed DPoP proof `iat` | Applies separate window and replay policy |
| Time sync failure | NTP interrupted or offset exceeds threshold | Alarm/fail-closed per runbook |

Combine **unit tests using fake clocks**, **contract tests mocking AS**, and **integration/end-to-end tests** across real nodes/zones. Never use `sleep(900)` to wait for token expiration in unit tests: fake clocks let you test millisecond boundaries deterministically. Infrastructure tests must evaluate clock skew separately from replica lag and cache staleness.

## 25. Design scenario: three zones and a 10-second revocation target

A B2B system has:

- **AS** with instances in two zones, issuing 15-minute opaque tokens;
- **orders-api** with three RS clusters, each with an introspection cache;
- Target: a token revoked at the AS must be **rejected by every RS within at most 10 seconds**, under defined operating conditions;
- Users frequently send requests continuously right near access token expiration.

The engineering team discovers Zone C RS is skewed **-4 seconds**, while AS replicas can lag seeing revokes by **2 seconds**. RS positive cache is **8 seconds**.

Simply summing the illustrative limits gives **2 seconds replication + 8 seconds TTL = 10 seconds**, with zero budget left for network latency, clock offset, or a cache **refreshed right after revoke with stale results from an AS replica**. Thus **the 10-second SLO cannot be claimed as guaranteed**.

### Designing controls

1. Synchronize AS/RS clocks and alert on offset; do not let an untrusted RS clock keep self-validating token lifetimes.
2. Read revocation state from a source whose consistency meets the target; or bound measurable `t_visible - t_commit`.
3. Lower positive TTL to fit the **total budget**, subtracting safety margins and latency headroom.
4. Apply event invalidation if needed to shorten lag, without relying solely on events that can be dropped.
5. Check `active`, audience, scope, and business permissions on every request; never treat a cache hit as skipping authorization.
6. When AS times out and cache expires, **do not grant access**.
7. Test +4/-4 second clock offsets, replica lag, cache hits/misses, and failovers together; measure from revoke commit to the last time an RS accepts the token.

**Do not simply add 30 seconds to `exp` for all tokens** to reduce boundary errors. Fix refresh scheduling, time synchronization, and reasonable lifetimes. If the whole system needs more active time, that is a **token lifetime** decision to be issued and governed by the AS, not silently added by the RS.

## 26. Runbook when many requests report expired tokens together

A spike in `401 invalid_token` or `token_expired` errors does not necessarily mean users were logged out en masse. Investigation steps:

1. **Confirm scope:** all RSs or one zone/host? Does it coincide with a deployment, VM restore, or NTP incident?
2. **Check clock health:** offset, sync source, clock jumps, AS and RS timestamps; do not rely on browser-displayed time.
3. **Cross-check introspection:** did the AS return `active:false` or `active:true` while the RS rejected locally due to `exp`/`nbf`?
4. **Check error categories:** were timeouts/`5xx`/introspection credential failures mislabeled as `invalid_token`?
5. **Check caches:** TTL, safety margin, cache creation timestamps, hit/miss ratios, and invalidations.
6. **Check Clients:** `expires_in`, early refresh schedule, concurrent refreshes, and retries after token expiration.
7. **Isolate drifted nodes:** apply defined security/availability policy; fix the time source before restoring request traffic.
8. **Verify recovery:** test `exp`/`nbf` boundaries, revocation, and new tokens across all zones after time sync stabilizes.

**Avoid dangerous workarounds:** disabling `exp` checks, accepting `active:false`, extending caches during AS errors, or setting multi-minute leeway without impact assessment. These measures can mask clock bugs by widening the bearer token usage window.

## 27. Misconceptions to avoid

1. **"Switching every machine to UTC eliminates clock skew."** False: UTC is a representation; clocks can still drift by seconds.
2. **"Per RFC 7662, `exp` is always returned."** False: `active` is mandatory; `exp` is optional per spec.
3. **"AS returns `active:false`, but the RS has leeway so let it pass."** False: never override trusted inactive results.
4. **"Leeway is always beneficial and has no security impact."** False: `exp` leeway can extend token life, and `nbf` leeway can allow early use.
5. **"`iat` is when the token expires."** False: it is the issuance time and does not replace `exp`.
6. **"`expires_in` is a number of seconds the Client may modify."** False: it is a value advertised by the AS for Client coordination, not an authorization source at the RS.
7. **"`exp` is in milliseconds because JavaScript uses `Date.now()`."** False: NumericDate is in seconds.
8. **"If caches use monotonic clocks, AS/RS don't need NTP."** False: comparing absolute timestamps still requires reliable wall clocks.
9. **"Clock skew, replication lag, and cache TTL are the same bug."** False: their causes and remedies differ.
10. **"Setting a 5-minute leeway fixes newly issued tokens failing on another AS replica."** No: if the replica lacks the record, fix consistency.
11. **"Clock skew doesn't affect revocation SLOs because revokes use events."** False: cross-node measurement and cache handling are still affected.
12. **"A parsed JWT has had `exp` verified."** False: unverified claims are not evidence.
13. **"When a node clock steps backward, expired tokens become valid again."** Never allow tokens to resurrect due to clock changes.
14. **"Using the same leeway for access tokens and DPoP proofs makes sense."** Not by default; replay windows and threat models differ.
15. **"During an AS outage, skip time checks to preserve uptime."** False: without valid verification evidence, fail closed.

## 28. Self-check questions

1. How does clock skew differ from timezones, network latency, and replication lag?
2. At the exact time `exp` per RFC 7519 semantics, is a token still valid without leeway?
3. How do `nbf` and `iat` differ? Why shouldn't `iat` replace `nbf`?
4. What does the Client use `expires_in` from the AS for? Why doesn't the RS trust Client-reported time?
5. If the RS clock is 4 seconds fast while the AS still reports `active:true`, what can make the RS reject prematurely?
6. If the RS clock is slow while the AS returns `active:false`, may access be granted via leeway?
7. Does RFC 7662 require returning `exp`/`nbf`/`iat` in every introspection response?
8. Why must `exp` checking policy in a JWT verifier be distinguished from opaque token introspection?
9. What different kinds of risk do `exp` leeway and `nbf` leeway introduce?
10. To prevent tokens from outliving expiration, why choose an **expiration safety margin** instead of adding `exp` leeway?
11. Why does a cache TTL using monotonic duration still require a synchronized wall clock system?
12. When an RS clock jumps back 2 minutes, what mechanisms prevent expired tokens or caches from "coming back to life"?
13. If an AS replica has not seen a new token yet, will increasing `nbf` leeway solve it?
14. Besides cache TTL, what latency components must a 10-second revocation target account for?
15. How should a Client use `expires_in` and a safety window to refresh?
16. During a `401` spike in one zone, what data should be checked to distinguish clock skew from real revocations?
17. Should DPoP proofs and JWT client assertions use the same leeway as access tokens? Why?
18. What boundary tests are needed to catch `now <= exp` bugs, seconds/milliseconds confusion, and mistyped time fields?

**Key takeaway:** **Clock skew is the time offset between OAuth 2.0 components**, easily causing tokens to be rejected prematurely or accepted past expiration. With **opaque access tokens**, Resource Servers typically rely on **RFC 7662 introspection** and the AS's `active` response; `exp`, `nbf`, and `iat` are optional metadata per spec but may be mandatory per contract. **Synchronize and monitor clocks**, distinguish `exp`/`nbf`/`iat`/`expires_in`, use **intentional small leeway**, never override `active:false`, and bound **cache TTL by `exp`, revocation budget, and safety margin**. When verification evidence is insufficient, the RS must **deny access**, while continuing to check issuer, audience, scope, and specific resource permissions. **Fixing the time source and token lifecycle design is better than implicitly extending tokens at the RS.**
