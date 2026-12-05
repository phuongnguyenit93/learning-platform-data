# Rotation Schedules

In an OAuth 2.0 system using **opaque access tokens**, the Authorization Server (AS) issues unpredictable token strings and keeps validity information on the server side. The client sends the token to the Resource Server (RS); the RS typically uses **introspection** per RFC 7662 to check `active`, audience, scope, expiration, and revocation status. When a token or credential is about to expire, is compromised, or must be replaced per policy, the system needs a clear **rotation schedule** to avoid service disruption and avoid extending privileges beyond the allowed time.

The term “rotation” is often used generically for many different actions: **renewing an access token**, **replacing a refresh token after each use**, **changing a client secret/private key**, **changing the HMAC key used to look up opaque tokens**, or **replacing an mTLS certificate/DPoP key**. These actions have different targets, trigger conditions, and compatibility requirements. **There is no single “30-day rotation schedule” applied by OAuth 2.0 to all token and key types.**

This lesson belongs to the **Rotation** chapter and focuses on how to **build, publish, operate, and test a rotation schedule**: choosing timing based on `expires_in`/`exp`, avoiding refresh storms, preventing refresh token replay, designing old–new key overlap, handling incidents, and ensuring the AS/RS still evaluate tokens according to trustworthy state.

## 1. What is a rotation schedule?

A **rotation schedule** is a set of rules that defines:

1. **Target** to replace: access token, refresh token, client credential, HMAC lookup key, certificate, or sender-constrained key.
2. **When** to replace: before expiration, after a single use, on an operational cadence, or immediately upon an incident.
3. **Who is responsible**: client/BFF, Authorization Server, key management system, or Resource Server.
4. **Safety conditions**: the client/grant is still valid, no privilege escalation, synchronization across instances, and proof that the new credential is ready.
5. **When to stop accepting the old credential**: according to `exp`, after single-use rotation, when the overlap window ends, or immediately upon revocation.
6. **How to observe and recover**: alerting, controlled rollback, introspection verification, and logs free of secrets.

**Rotation does not mean revocation.** Rotation replaces a credential in order to use a new credential. Revocation invalidates a credential per policy and can happen at any time, including ahead of schedule. Do not assume an old token is revoked just because the client received a new token; nor keep an old token active if the rotation policy requires it to be consumed.

## 2. Classification table: each credential has a different schedule

| Target | When typically replaced | Who triggers it | What must be ensured |
|---|---|---|---|
| **Access token (AT)** | Before expiration or when new permissions/resources are needed | Client/BFF requests a token from the AS under a valid grant | The new AT has its own `exp`, scope, audience, and state |
| **Refresh token (RT) with rotation** | **On every successful refresh**, per AS policy | AS during the refresh transaction | The old RT is consumed, the new RT replaces it atomically; replay detection is in place |
| **RT family/session** | When absolute/idle lifetime expires or on risk, re-authorization | AS, user, or security policy | Do not extend the grant indefinitely; provide a mechanism to invalidate the family |
| **Client secret** | Per credential management cadence or upon exposure | Client owner and AS | Update client instances before invalidating the old secret |
| **Private key client authentication** | Before certificate/key expiration, per policy, or upon exposure | Client owner/KMS/AS | Publish the new public key, sign with the new key, stop trusting the old key on time |
| **HMAC lookup key of opaque token store** | Per key lifecycle policy, or after suspected key exposure | AS/token platform | Live tokens remain lookable during transition; revoked tokens are not restored |
| **mTLS certificate** | Before `notAfter` and per PKI policy | Client owner/PKI, RS/AS | Certificate chain and token binding match each phase |
| **DPoP key** | Per client/key storage policy or upon exposure | Client and AS per profile | The new AT is bound to the right key, and new proofs match requests |
| **JWT signing key** (if hybrid system) | Per JWT signing/verification and JWKS lifecycle | AS/KMS, RS | Keep old verification key until valid JWTs expire or revoke on incident |

**Do not put JWT signing keys into the mandatory plan for opaque tokens just because both are access tokens.** An opaque token may not use a JWT signature; it typically requires a **token-state store** and an **HMAC/fingerprint key** if the implementation chooses that approach.

### 2.1. Periodic, event-driven, and emergency rotation

| Schedule type | Example | Characteristics |
|---|---|---|
| **By token lifetime** | AT lives for 10 minutes, request a new AT when about 1 minute remains | Proactively avoids expired requests |
| **By usage** | RT1 changes to RT2 when the client refreshes successfully | May happen after 1 minute or 1 day; not fixed to a wall-clock schedule |
| **By management cadence** | Rotate client secret every N days per organizational policy | Requires preparation, overlap, cutover, and verification |
| **By security event** | Detecting key compromise, RT reuse, bearer token exposure | May invalidate immediately; prioritizes containment over overlap |
| **By contract change** | Changing audience, scope, or algorithm/credential profile | Involves migration and cross-AS/RS testing |

A complete schedule needs an **out-of-band response path**. If a client secret is exposed today, you cannot wait until the “end-of-month rotation batch”.

## 3. What do OAuth 2.0 standards specify and what do they not specify?

Relevant standards:

- **RFC 6749**: token endpoint, `expires_in`, authorization grant, refresh grant, scope restriction on refresh.
- **RFC 6750**: Bearer token usage, `invalid_token`/`insufficient_scope` errors at the RS.
- **RFC 7009**: revocation endpoint, revoking tokens and relationship with the grant.
- **RFC 7662**: introspection, where `active` is required; `exp`, `iat`, `aud`, and `scope` are metadata that may be published.
- **RFC 8705**: mTLS client authentication and certificate-bound access tokens.
- **RFC 9449**: DPoP and proof verification for sender-constrained tokens.
- **RFC 9700**: OAuth 2.0 Security BCP, especially requirements for protecting refresh tokens for public clients.

**There is no universal requirement that “every access token must rotate after exactly 10 minutes” or “every client secret must change every 90 days”.** TTL, margin, overlap duration, key change schedule, and SLO depend on the risk model, AS capabilities, network latency, credential lifetime, and organizational policy.

According to RFC 9700, for **public clients** using refresh tokens, the AS should apply **refresh token rotation or sender-constrained refresh tokens** to detect/mitigate replay risk per the BCP requirements. **RT rotation** is a security mechanism triggered by the **refresh event**, and does not mean sending a refresh request **every X days** just to call it rotation.

## 4. Two clocks: remaining validity time and time to act

To schedule access token replacement, it is necessary to distinguish:

| Milestone | Source | Meaning |
|---|---|---|
| `issued_at` / `iat` | AS | When the token was originally issued |
| `expires_at` / `exp` | AS / introspection | Absolute point at which the token may no longer be used by expiration |
| `expires_in` | Token endpoint response | Lifetime in **seconds**, used by the client for scheduling |
| `received_at` | Client | When the client received the token response |
| `refresh_deadline` | Client policy | Point at which the client starts requesting a new token |
| `cache_valid_until` | RS policy | Point at which a positive introspection cache stops being used |
| `rt_family_expires_at` | AS policy | Absolute expiration of the RT family's usage rights, if any |

**The time to start refreshing is not the time the token expires.** If the AS issues AT1 with a 600-second TTL, the client can proactively refresh 60 seconds before expiration, but the RS must not extend `exp` by 60 seconds on its own.

### 4.1. Illustrative timeline

```text
2026-12-05 09:00:00 UTC    AT1 được AS phát hành
2026-12-05 09:00:00 UTC    iat = 1796461200
2026-12-05 09:10:00 UTC    exp = 1796461800

Client margin                60 giây
Jitter làm mới sớm           0..20 giây
Khoảng refresh khuyến nghị   09:08:40 đến 09:09:00 UTC
Token AT1 hết hạn thật       09:10:00 UTC
```

Suppose the client picks a 12-second jitter; the scheduled refresh attempt is around **09:08:48 UTC**. If successful, the AS issues a **new AT2**, and AT2's metadata has its own `iat`/`exp`. AT1 **does not have its string changed or its “exp reset”**.

### 4.2. Notes on `expires_in`

The token endpoint may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT1-opaque-example",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "RT1-opaque-example"
}
```

The client does not decode the opaque token itself to obtain `exp`. It relies on `expires_in`, the token endpoint contract, and timestamps measured by the client itself. **`expires_in` is in seconds**, whereas `Date.now()` in JavaScript is in milliseconds; mixing up the two units can cause premature refreshes or using a token past expiration.

## 5. Formula for choosing a proactive access token renewal schedule

A pragmatic model:

```text
T0 = monotonic timestamp khi client bắt đầu token request
L  = expires_in_seconds * 1000
M  = safety_margin_ms
J  = random_jitter_ms, 0 <= J <= allowed_jitter_ms

estimated_usable_deadline = T0 + L - M
scheduled_refresh_time    = estimated_usable_deadline - J
```

**Because T0 is taken when starting the request**, the calculation tends to be more conservative than counting from when the client receives the response, avoiding accidentally adding the network round-trip to the lifetime. This is a **client-side model**, not the AS's official `exp` timestamp.

The margin should be sufficient to cover:

- Token endpoint p95/p99 latency and retry budget.
- Network round-trip, gateway queue, and scheduler delay.
- Clock skew when using absolute timestamps across multiple hosts.
- Time to prepare and send the request to the Resource Server.
- Sensitivity of the request (a short GET differs from a long data-writing workflow).

A calculation model:

```text
M = bounded(
      token_endpoint_latency_p99
      + network_budget
      + clock_skew_budget
      + application_scheduling_buffer
    )
```

`bounded` is a **system policy rule**, not a mandatory OAuth algorithm. You must ensure `M + J < L` to avoid a newly issued token immediately entering an infinite refresh loop. If the lifetime is very short, review the TTL or application coordination instead of silently looping refreshes continuously.

### 5.1. Example policy by lifetime

| Illustrative AT lifetime | Base margin | Early jitter | Rotation starts around |
|---|---|---|---|
| 60 minutes | 120 seconds | 0–30 seconds | When 120–150 seconds remain |
| 10 minutes | 60 seconds | 0–20 seconds | When 60–80 seconds remain |
| 2 minutes | 15 seconds | 0–5 seconds | When 15–20 seconds remain |
| 30 seconds | 5 seconds | 0–2 seconds | When 5–7 seconds remain |

These are **not standard thresholds**, and are only reasonable if observed latency/skew permits. On slow mobile networks or systems with high p99, these example thresholds may be **too small**.

### 5.2. Jitter to avoid refresh storms

If tens of thousands of clients are issued tokens on the top of the hour and all refresh with exactly 60 seconds remaining, the AS can receive a **sudden load spike**. Jitter should spread out the timing **earlier than the safe deadline**:

```text
refresh_at = expiry_estimate - margin - bounded_random_jitter
```

**Do not add jitter in a direction that delays** past the deadline. When retrying after a 429/503 error, use **backoff with jitter** while still respecting token expiration; do not keep the old AT alive longer just because the token endpoint is overloaded.

### 5.3. Lazy refresh and background timers

Not every client needs a standalone timer loop:

- **Low-traffic clients:** check remaining time **before each API request** and refresh if needed.
- **Backends with continuous load:** single-flight refresh by deadline or when the first request enters the near-expiry window.
- **Browser/mobile:** timers may be throttled/suspended; when the app resumes, re-check the deadline instead of trusting that the timer fired on time.
- **Batch jobs:** if a job is long, identify API call stages and request an appropriate token at the **point of use**, avoiding carrying a nearly expired AT into the next stage.

A timer is only a **schedule execution optimization**, not proof that a token is valid. The RS must still verify according to the AS/policy.

## 6. How is access token rotation different from refresh token rotation?

**Access token renewal:** the client uses an allowed grant to receive a **new AT**. The old AT may remain valid until `exp` if not revoked by policy. There is no general OAuth requirement to invalidate AT1 immediately when issuing AT2.

**Refresh token rotation:** when a client **uses a valid RT**, the AS issues a new RT and invalidates the used RT under a single-use model; the AS stores the family/generation relationship to detect reuse. Rotation is enforced **at the token endpoint**, not the RS.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Token Manager
    participant A as Authorization Server
    participant S as Refresh Family Store
    participant R as Resource Server
    Note over C: AT1 gần hết hạn
    C->>A: Refresh grant với RT1
    A->>S: Kiểm tra client, grant, family và RT1
    S-->>A: RT1 là current và ACTIVE
    A->>S: Atomic: consume RT1, tạo RT2 và AT2
    S-->>A: Commit thành công
    A-->>C: AT2 + RT2 nếu rotation
    C->>C: Lưu AT2/RT2 nhất quán
    C->>R: Authorization: Bearer AT2
    R->>A: Introspect AT2
    A-->>R: active=true, exp, aud, scope
    R-->>C: Kết quả API sau kiểm tra quyền
```

**Do not equate “rotating the RT every 30 days” with refresh token rotation per RFC 9700.** When the AS applies rotation, the RT changes **when it is validly used**; the actual time between two uses can vary greatly. The AS can still apply **absolute expiry, idle expiry, family lifetime**, or require issuing a new grant on a product schedule.

## 7. Scheduling RTs with absolute lifetime and idle lifetime

A refresh token may be governed by the AS with one or more limits:

| Concept | Illustrative example | Meaning |
|---|---|---|
| **Absolute lifetime** | The RT family expires at most 30 days after the grant | Rotation does not automatically keep a session alive forever |
| **Idle timeout** | The RT expires if unused for 7 days | Inactive sessions require re-authentication/re-authorization |
| **Rotation-on-use** | RT1 is consumed on successful refresh, RT2 is issued | The old token cannot be used a second time |
| **Reuse detection** | A consumed RT1 is sent again | The AS handles replay and may revoke the RT family |
| **Session/grant revocation** | User logout, admin disable, or incident | The RT is no longer allowed to issue new ATs |
| **Sender constraint** | The RT is bound to the client's key/certificate | Prevents using a copied RT without the corresponding proof |

The 30/7-day durations in the table are **only policy examples**, not general OAuth rules. The client needs to know when **re-authorization** is required, because exchanging RTs cannot exceed the absolute lifetime defined by the AS.

### 7.1. Should you proactively use an RT just to keep a session alive?

Not automatically. If a client continuously refreshes the RT just to avoid idle timeout without meaningful activity, it may contradict the AS's security/UX policy. The system must clearly define **what counts as activity**, idle extension rules, consent, and conditions requiring fresh authentication.

**RT rotation does not replace user authentication freshness.** A newly issued AT from an RT has a new `iat`, but does not prove the user just logged in; sensitive operations require an appropriate step-up/`auth_time` mechanism.

### 7.2. Each refresh must issue a new AT with new metadata

The AS checks the current grant and issues an AT according to **current** permissions, without blindly copying scope/audience from the old token:

```text
AT1.iat   = t0
AT1.exp   = t0 + 600s
AT1.scope = orders:read

refresh RT1 ở t1:
  AT2.iat   = t1
  AT2.exp   = t1 + TTL_new
  AT2.scope = granted_scopes_under_current_policy
```

If a user/tenant has privileges reduced, AT2 may be issued with a narrower scope or the refresh may be rejected. **A rotation schedule does not create new permissions and does not restore a revoked grant**.

## 8. Single-flight: the rotation schedule must withstand concurrent requests

A client might send 30 API requests when the AT has only 45 seconds left. If all 30 requests call the refresh endpoint with the **same RT1**, one request may succeed while the rest are treated as reusing a consumed RT.

```text
Request A -> refresh(RT1) -> AT2 + RT2
Request B -> refresh(RT1) -> invalid_grant / replay
Request C -> refresh(RT1) -> invalid_grant / replay
```

**Single-flight** is needed per session/grant within a process: if a refresh is already running, other requests **wait for the same result**. If multiple BFF instances/workers can use the same RT, **distributed coordination** is required via a lock/lease with fencing, CAS on session version, or a unified token manager.

### 8.1. Token manager pseudocode

```text
get_access_token(session, endpoint):
    state = load_session_token_state(session)
    remaining = estimate_remaining_lifetime(state.access_token)

    if remaining > required_refresh_margin(endpoint):
        return state.access_token

    acquire_or_join_single_flight_refresh(session.id, state.version)
    recheck_current_state_after_coordination()

    if access_token_now_has_sufficient_remaining_lifetime:
        return latest_access_token

    result = request_new_token_with_current_valid_grant()
    if result.success:
        CAS_persist_AT_and_rotated_RT(state.version, result)
        notify_waiters_of_new_generation()
        return latest_access_token

    if result.invalid_grant:
        stop_using_current_refresh_family()
        return REAUTHORIZATION_REQUIRED

    if result.transient_failure:
        return existing_AT_only_if_still_valid_and_allowed
    return FAILED_CLOSED
```

**Do not treat a client-side lock as the sole security control.** The AS must still enforce RT single-use via transaction/CAS, because a legitimate client and an attacker can send the same RT from uncoordinated processes.

### 8.2. Atomic rotation at the AS

```text
BEGIN_ATOMIC_STATE_CHANGE
  verify RT1 is current / ACTIVE / not expired
  verify client, grant, resource and sender-binding
  mark RT1 as CONSUMED
  persist RT2 as current generation + 1
  persist AT2 with new iat, exp, aud, scope
  update family state
COMMIT
```

This is a **logical transaction model**. If RT/AT/grant live in different stores (SQL + Redis + event bus), a transaction in one KV store does not provide atomicity across the whole system. Consistency and recovery must be designed for partial failures.

### 8.3. Timeout after the AS has rotated: do not blindly retry RT1

```text
Client gửi RT1
AS consume RT1, commit RT2 và AT2
Đường truyền lỗi trước khi response tới client
Client không có RT2
```

If the client resends RT1, the AS may treat it as **replay** and revoke the family. The rotation schedule must have a **timeout/recovery strategy** aligned with the AS, not “infinite retry with the same token”. Depending on the profile, the client needs to restart the authorization flow or use a recovery protocol supported by the AS; do not arbitrarily add a “grace reuse” window that defeats RT theft detection.

## 9. Backend client scheduling example

The TypeScript example below illustrates **proactive AT renewal + single-flight within a single process**. It assumes the client/BFF keeps the refresh token in a protected area; the function `refreshAtTokenEndpoint` already performs OAuth client authentication, TLS, response parsing, and policy checks.

```typescript
type TokenState = {
  accessToken: string;
  refreshToken: string;
  usableUntilMonotonicMs: number;
};

type TokenResponse = {
  access_token: string;
  refresh_token?: string;
  token_type: string;
  expires_in: number;
};

let state: TokenState;
let inFlight: Promise<TokenState> | null = null;

declare function refreshAtTokenEndpoint(rt: string): Promise<TokenResponse>;
declare function persistSessionTokensAtomically(next: TokenState): Promise<void>;

async function getTokenForApi(): Promise<string> {
  const refreshMarginMs = 60_000; // Ví dụ policy cho AT TTL đủ dài.
  if (state.usableUntilMonotonicMs - performance.now() > refreshMarginMs) {
    return state.accessToken;
  }

  if (inFlight === null) {
    const old = state;
    const startedAt = performance.now();
    inFlight = (async () => {
      const response = await refreshAtTokenEndpoint(old.refreshToken);
      if (response.token_type.toLowerCase() !== "bearer" ||
          !response.access_token ||
          !Number.isSafeInteger(response.expires_in) ||
          response.expires_in <= 0) {
        throw new Error("Invalid token endpoint response");
      }

      const next: TokenState = {
        accessToken: response.access_token,
        refreshToken: response.refresh_token ?? old.refreshToken,
        // Tính từ lúc gửi request, không từ lúc nhận response.
        usableUntilMonotonicMs: startedAt + response.expires_in * 1000
      };
      await persistSessionTokensAtomically(next);
      state = next;
      return next;
    })();
  }

  const task = inFlight;
  try {
    return (await task).accessToken;
  } finally {
    if (inFlight === task) inFlight = null;
  }
}
```

**Limitations of the example (must be understood before real use):**

- Coordinates **within a single process only**; multiple instances need CAS/lock/fencing on the session/grant.
- `performance.now()` is a per-process monotonic clock; **do not reuse old values after a restart**. When restoring from storage, recompute the deadline from trustworthy data or refresh before the request.
- The function assumes an RT is available; if using the `client_credentials` grant or the AS does not issue an RT, use the mechanism to request a new AT per the grant instead of calling a dummy refresh.
- `persistSessionTokensAtomically` must handle **RT rotation** and check session version so an old state does not overwrite a new RT.
- If AT lifetime ≤ margin or the token is already near expiry, a policy is needed to cap the margin and avoid a continuous refresh loop.
- Does not include timeout recovery logic for an already-consumed RT, `invalid_grant`, rate limits, DPoP/mTLS, sender proof, or cross-host clock skew.
- Do not store raw ATs/RTs in logs or frontend local storage just because the example uses string variables.

The example shows that **the client only schedules requesting a new token**. The AS still decides whether to accept the grant/RT; the RS still checks `active`/scope/audience per request.

## 10. Rotation schedule for the `client_credentials` grant

Many backend workloads use `client_credentials` and **do not have a refresh token**. RFC 6749 notes that an RT **should not** normally be issued with this grant. When the AT is near expiration, the service uses valid client authentication to **request a new AT**.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

For frequently running workloads:

1. Cache the AT in a protected location and track a conservative deadline.
2. A single token manager enforces **single-flight** so all requests do not ask for a new AT at once.
3. Schedule proactive renewal with margin/jitter as in Section 5.
4. If the AS returns 429/503, retry with backoff within the time budget; do not use an AT past `exp`.
5. **Client secret/private key** rotation is a different schedule from **AT renewal**; both must be managed.

Do not embed a client secret in a browser or mobile app just because a service needs a schedule to obtain new tokens. Confidential clients need appropriate credential storage such as a secret manager/HSM/KMS and access controls.

## 11. Periodic schedule for client secrets

A client secret may have a lifecycle of many days or months depending on organizational policy and AS capabilities. The goal of rotation is to reduce the window during which a compromised credential can continue to be used, while avoiding outages from unsynchronized deployments.

### 11.1. Prepare – overlap – cutover – retire process

```mermaid
flowchart LR
  A[Kiểm kê client và owner] --> B[Tạo secret mới, lưu trong secret manager]
  B --> C[AS cho phép secret mới theo policy]
  C --> D[Triển khai client dùng secret mới]
  D --> E[Canary + giám sát token endpoint]
  E --> F{Mọi client instance đã chuyển?}
  F -->|Chưa| D
  F -->|Đã| G[Vô hiệu secret cũ đúng hạn]
  G --> H[Kiểm chứng secret cũ bị từ chối + audit]
```

In **planned rotation**, the AS may support **two valid secrets concurrently during an overlap window**, if the product has that feature. If the AS allows only one secret, a grouped swap/cutover plan is needed, which may cause brief disruption and must be communicated.

### 11.2. Illustrative operational schedule

| Relative milestone | Work | Completion evidence |
|---|---|---|
| `T−14 days` | Inventory instances, owners, and old secret lifecycle | Consumer list and rollback plan exist |
| `T−7 days` | Create new secret, update secret manager and AS | New secret works in test environment |
| `T−2 days` | Canary/rollout by instance group | Token endpoint authenticates successfully with the new secret |
| `T` | Cut over all traffic to the new secret | Telemetry shows no remaining requests using the old secret |
| `T+2 days` | Disable the old secret if the overlap policy allows | Old secret is rejected; token issuance is normal |
| `T+3 days` | Audit, update inventory, and close ticket | No old consumers or logged secrets remain |

The days above are **only an example to illustrate the process**, not a mandatory security cadence. For a compromised credential, **do not wait for T+2 days**: prioritize blocking the old secret immediately once a containment plan is ready per incident policy.

### 11.3. A new secret does not automatically revoke issued ATs

Changing a confidential client's credential typically **blocks issuing new tokens with the old credential** after retirement. Previously issued access tokens may still remain `active:true` until `exp` unless the AS enforces revocation/grant-state gating.

If compromise is suspected, the plan must **revoke affected tokens/grants** and verify introspection, not merely swap a secret in the secret manager.

## 12. Rotating the HMAC key used to look up opaque tokens

An AS can avoid storing raw bearer tokens in the token store by looking them up via a derived key:

```text
lookup_key = "at:v4:" + hex(
  HMAC_SHA256(K_lookup_v4, "access-token:" || raw_opaque_token)
)
```

The **HMAC lookup key** differs from the **opaque access token secret** and differs from the **JWT signing key**. When `K_lookup_v4` changes to `K_lookup_v5`, the same token produces a different HMAC. If the AS only knows `v5`, ATs/RTs stored under `v4` keys may **no longer be lookable**.

### 12.1. Key lifecycle: PREPARE → DUAL-READ → NEW-WRITE → RETIRE

A reasonable plan when **there is no key exposure incident**:

1. **PREPARE:** create `K_lookup_v5` in the secret manager/HSM; distribute to all authorized AS instances.
2. **READ-OLD-AND-NEW:** each instance can look up using v4 and v5 **according to a trusted key version**, or via a mechanism that checks a bounded set of allowed keys.
3. **WRITE-NEW:** the AS starts issuing new tokens with HMAC/index v5; old v4 tokens remain lookable.
4. **DRAIN:** wait for v4 tokens to expire/be revoked, or migrate the index consistently.
5. **RETIRE:** remove permission to use v4 when no valid credentials depend on v4; verify no introspection failures occur.
6. **AUDIT:** check v4 lookup counts, key version errors, and verify revoked tokens do not become active again.

```mermaid
gantt
    title Ví dụ giai đoạn planned HMAC lookup-key rotation
    dateFormat YYYY-MM-DD
    axisFormat %d/%m
    section Khóa mới
    Tạo và phân phối v5           :a1, 2026-12-01, 3d
    Duy trì đọc v4 + v5           :a2, 2026-12-04, 25d
    Phát hành token mới bằng v5   :a3, 2026-12-05, 24d
    section Khóa cũ
    Theo dõi token v4 còn sống    :a4, 2026-12-05, 22d
    Kiểm chứng retire v4          :a5, 2026-12-27, 2d
```

**The chart only illustrates how overlap works**, and does not set a real schedule for a system. If a v4 refresh token can live for **90 days**, retiring after 25 days, for example, is **invalid** unless credentials depending on v4 have been safely migrated/revoked.

### 12.2. The old-key retention window must be based on actual lifetimes

```text
retire_old_lookup_key_after >=
    latest_possible_expiry_of_all_credentials_indexed_with_old_key
    + allowed_operational_safety_buffer
```

This is an **illustrative conservative condition**, not a mandatory OAuth formula. With a 10-minute AT TTL and a 30-day RT family lifetime, the old key may still be needed for the RT for a longer period if there is no index migration mechanism. **Do not use the short AT TTL as the basis for retiring the RT HMAC key**.

If the system uses a **key version attached to the token identifier** to select the lookup key, it must ensure the version does not replace the secret portion and does not make tokens guessable. If checking multiple keys, limit the number of versions and support duration to avoid added load/side-channels.

### 12.3. When the HMAC key is compromised

**Planned rollover with overlap** differs from **emergency key compromise**. If `K_lookup_v4` is exposed along with token store data or the system is breached, it may be necessary to:

- Isolate access to the key/store and investigate scope.
- Generate a new key from a trusted source and rotate secret management policies.
- Revoke potentially affected tokens/grants or force re-issuance per incident policy.
- Restrict or terminate reading with the old key even if doing so invalidates old tokens.
- Check caches/backups/replicas and prove that revoked tokens do not come back to life.

Do not try to maintain a long overlap **just to avoid logging users out** when there is evidence that the old key is compromised.

## 13. DPoP and mTLS certificate rotation schedules

### 13.1. DPoP key rotation

Under RFC 9449, a DPoP-bound access token is tied to a public key; the client sends a **DPoP proof** on each request to prove possession of the private key. If the client changes its DPoP key:

1. Generate a new key pair in appropriate protected storage.
2. Complete the flow to obtain a **new AT bound to the new key** as supported by the AS.
3. Use proofs signed with the new private key when calling the RS with the new AT.
4. Ensure in-flight requests use **consistent AT/key pairs**, not signing proofs with the old key for a token bound to the new key.
5. When retiring the old key, stop reusing the old AT if the sender constraint can no longer be proved.

Do not simply swap the DPoP key on the client and keep using the old AT like a bearer token. For tokens requiring a DPoP proof, the RS must verify `htm`, `htu`, `iat`, `jti`, `ath`, the key, and `nonce` when present.

### 13.2. mTLS certificate rotation

With RFC 8705, an AT can be bound to a client certificate. A certificate change plan needs to:

- Issue the new cert before `notAfter`; verify the chain, trust anchors, and certificate mapping.
- Update client authentication at the token endpoint if the AS uses mTLS.
- Request a new AT matching the **new certificate** per policy.
- Maintain proper routing between old/new tokens and certs during the overlap window if permitted.
- Invalidate the old certificate/credential on schedule or immediately upon compromise.

**`Authorization: Bearer ...` can still appear with an mTLS-bound access token**, but the bearer string alone is not enough: the RS must match the client certificate against the binding confirmed by the AS.

### 13.3. Do not mix the three lifecycles

| Rotation | What changes | What does not change automatically |
|---|---|---|
| DPoP key | Private/public key used for proof | Grant and scope do not automatically increase |
| mTLS cert | Certificate and connection authentication key | Old ATs do not automatically bind to the new cert |
| Client secret | Credential authenticating the client to the AS | Already-issued ATs are not automatically revoked |

Each plan needs its own **owner and cutover conditions**; do not assume a “Rotate all” button can safely replace every credential in a single transaction.

## 14. Rotation schedule for systems using JWT alongside opaque tokens

A platform may issue **opaque tokens** for one group of APIs and **JWT access tokens** for another. When rotating a JWT signing key:

- The AS signs new JWTs with the new key carrying an appropriate `kid`.
- The RS must know the new verification key before or at the same time the AS starts issuing newly signed JWTs.
- In a planned rotation, the RS can continue trusting the old key for still-valid JWTs within the policy-permitted window.
- On a signing key compromise, you may need to stop trusting the old key **before the JWTs naturally expire** and accept disruption/reauthorization.

This **does not mean** checking `kid` on a random opaque string. For opaque tokens, the AS remains the place managing state; HMAC lookup key rotation per Section 12 serves a different function.

## 15. Sample operational schedule: multiple layers and owners

A proper schedule table helps avoid confusing three types of work: **frequent AT refreshes**, **single-use RTs**, and **key/credential replacements with rollout phases**.

| Target | Illustrative trigger | Execution window | Owner | Completion criteria |
|---|---|---|---|---|
| Orders Portal AT | 60–80 seconds left with a 10-minute TTL | Before API request or via timer if appropriate | Client/BFF | New AT obtained; requests use a valid AT |
| Orders Portal RT | Every successful refresh grant | Within the same AS transaction | AS + client token manager | RT1 consumed, RT2 current, no replay |
| RT family | Revoke, absolute/idle expiry, or risk | Per policy and incident SLO | AS Security | RT issues no new ATs; family state verified |
| Inventory backend AT | Near `exp` | Before the next workload | Backend token manager | New `client_credentials` token, matching audience/scope |
| Partner client secret | Illustrative 90-day internal cadence | Canary, cutover, retire old | Partner owner + AS | Old secret rejected, new secret working |
| HMAC lookup key | Illustrative 180-day internal cadence | DUAL-READ/NEW-WRITE/DRAIN | Token Platform | Unexpired tokens still introspect or are handled per policy |
| mTLS cert | Before `notAfter`, e.g., 14 days prior | Appropriate cert/key/token overlap | PKI + client owner | New connections/ATs use new cert; old cert retired |
| DPoP key | When policy requires or key is at risk | Tied to issuing a new AT | Client + AS | New token/proof match; no downgrade |

**90/180/14 days are all examples**, not default recommended policies for every company. Choose based on risk, credential lifetime, recovery needs, and AS/RS technical capabilities.

### 15.1. Rotation schedule metadata template

```yaml
# Ví dụ tài liệu vận hành; KHÔNG phải cú pháp bắt buộc của OAuth.
rotation_policy:
  audience: orders-api
  access_token:
    example_lifetime_seconds: 600
    refresh_margin_seconds: 60
    early_jitter_seconds: 20
    renewal_strategy: before_use_or_proactive
  refresh_token:
    rotation: on_successful_refresh
    replay_detection: enabled
    absolute_lifetime: defined_by_authorization_server
    multi_instance_coordination: required
  client_credential:
    owner: orders-platform
    cadence: according_to_secret_management_policy
    overlap: only_when_supported_and_approved
  hmac_lookup_key:
    rollover: dual_read_then_new_write
    retire_when: no_live_dependents_or_emergency_revoke
  validation:
    positive_introspection_cache_ttl_seconds: 15
    no_cache_beyond_token_exp: true
    no_reactivation_after_revocation: true
```

Do not copy the illustrative configuration as a production policy without checking **actual RT lifetime, whether the AS supports overlap, key compromise risk, and deployment regions**.

## 16. Relationship between rotation schedules and introspection

When a client refreshes AT1 into AT2, the RS **cannot trust the new token just because it is named `AT2`**. With opaque tokens, the RS must use introspection or an equivalent trust mechanism:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT2-opaque-example&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1796461740,
  "exp": 1796462340
}
```

The RS still needs to check **`active`, audience, scope, expiration, and permissions on the data**. `active:true` does not by itself authorize reading another tenant's orders. In RFC 7662, `active` is the required field; other metadata such as `aud`/`scope`/`exp` may be optional by the standard, but an API needs clear policy/contracts if they are required.

### 16.1. Does AT1 stay active after AT2?

**Depends on AS policy.** AT1 and AT2 are two separate tokens:

- The AS may let AT1 stay active until `exp` while AT2 is also valid.
- The AS may revoke AT1 when issuing AT2 if security/session policy requires it.
- The AS may block both if the grant/client is revoked or a disabled client has policy gating.

The client schedule **is not a command to revoke AT1**. If a system wants “at most one active AT per session”, the AS must design appropriate state/epoch conditions and consistency.

### 16.2. Introspection cache TTL does not follow the client schedule

```text
positive_cache_ttl =
    min(RS_policy_cache_ttl, max(0, token_exp - now))
```

For example, the RS caches for 15 seconds, but AT1 has 3 seconds left until `exp`: **do not use the positive cache past 3 seconds**. AT1's cache does not automatically become AT2's cache; the cache key must be tied to the exact token, issuer/AS, and RS/audience/policy.

**The client changing tokens does not automatically clear AT1's introspection cache.** If AT1 is revoked and the RS still holds a positive cache entry, invalidation latency depends on TTL/invalidation. This must be measured against the **revocation-to-denial SLO**, not only the refresh schedule.

## 17. Multi-instance AS and key cutover schedules

In distributed systems, failures often happen when AS instances **do not share the same key version or token policy**:

```text
AS node A: biết HMAC key v5, ghi token v5
AS node B: chưa nhận v5, chỉ đọc key v4
Client nhận token từ A, RS introspect qua B
-> B không tìm thấy token, trả inactive dù token vừa được phát hành
```

A safe rollout sequence:

1. **Distribute-read-first:** deploy the ability to **read/verify v5** to all AS instances first.
2. **Readiness gate:** verify every node/region has the key version and corresponding health check.
3. **Enable-new-write:** enable issuing tokens/keys with v5 on nodes after they are ready.
4. **Observe:** monitor rates of introspection false inactive, HMAC lookup failures, and token endpoint errors.
5. **Drain-old:** track remaining live old tokens and RT families depending on key v4.
6. **Retire-old:** disable v4 on schedule and verify valid tokens do not suffer unexpected access loss.

### 17.1. Eventual consistency after rotation/revocation

If the AS reads the token store from a lagging replica, a newly issued token may not be visible immediately; a recently revoked token may still appear `ACTIVE`. The cutover schedule must include:

- Read-after-write requirements for new tokens.
- Consistency level for revocation/client epoch checks.
- Replica/region lag bounds.
- A fail-closed approach when data cannot be verified.
- End-to-end testing on real request paths through gateway/RS/AS across regions.

**No single “rotate key” operation can fix every cache/replica simultaneously** if the infrastructure does not provide that guarantee.

## 18. Planned rotation vs. emergency rotation

| Characteristic | Planned rotation | Emergency rotation due to compromise |
|---|---|---|
| Goal | Controlled replacement, avoiding disruption | Stop credential abuse as fast as possible |
| Preparation time | Can use canary and alerts | Limited; prioritizes containment |
| Old–new overlap | Can be supported if policy allows | May require stopping acceptance of the old key immediately |
| Old tokens | Usually remain valid per expiration/grant | May require broad revocation |
| Rollback | Can revert within a conditional window | **Do not** restore a key/credential confirmed compromised |
| Verification | Availability, backward compatibility | Attack path blocked; old tokens inactive |

**When risk is detected, the periodic schedule is overridden by incident policy.** If a client secret is exposed, do not wait for the 90-day rotation cycle; if a signing/HMAC key is exposed along with the token store, do not extend overlap just to avoid UX disruption.

### 18.1. Why not simply restore the old credential?

An exposed key may still be in an attacker's hands. If you roll back by **re-enabling the old key** after confirming compromise, the system reopens the attack path. Safe recovery typically means **issuing a new credential from a trusted source, revoking the old credential, and updating consumers**.

For revoked tokens/grants, do not re-enable old tokens when a user/client is re-enabled if policy requires irreversible invalidation. Use a **security epoch/tombstone** or an equivalent state mechanism.

## 19. Preventing refresh storms and key-rotation storms

A rotation schedule can cause overload if many clients/AS instances act at once:

- **Token thundering herd:** many ATs share the same deadline and refresh simultaneously.
- **RT concurrency:** multiple tabs/processes use the old RT at once, triggering `invalid_grant`/reuse detection.
- **Secret cutover storm:** all backends restart/reconnect simultaneously with the new key.
- **Cache miss burst:** invalidating the entire introspection cache causes a sudden QPS spike at the AS.
- **Multi-region mismatch:** one region begins issuing new tokens before another region is ready to verify them.

Mitigations:

1. Jitter **earlier than** the AT deadline and bounded backoff after transient errors.
2. Single-flight per session/grant, without creating a global mutex that blocks all users.
3. AS atomic RT rotation and replay detection independent of client coordination.
4. Canary/batched rollout with health gates in each region.
5. Load testing on `token endpoint`, `introspection`, and cache invalidation during peak periods.
6. Circuit breakers/queue admission at the AS; **do not** skip token verification to mitigate overload.

## 20. When rotation fails: layered decisions

| Situation | What is certain | Recommended action |
|---|---|---|
| AT near `exp`, token endpoint healthy | Time remains and grant is valid | Request a new AT on schedule; do not extend the old `exp` |
| AT past `exp`, new AT not yet obtained | Old AT is no longer valid by expiration | Do not send the old AT hoping the RS skips checking |
| Refresh response timeout after AS may have committed RT2 | Unsure whether RT1 is still usable | Do not blindly retry RT1; apply recovery policy |
| AS returns `invalid_grant` | RT/grant was rejected by the AS | Stop using the RT; re-authorize if eligible |
| AS returns `invalid_client` | Client credential was rejected | Check secret/key cutover; do not create a refresh loop |
| AS returns 429/503 | Service transient failure or rate limit | Backoff/jitter, honor `Retry-After` if present; do not escalate privileges |
| RS returns 401 `invalid_token` after AT2 | AT2 was not accepted | Check issuance visibility, audience, expiry, revocation, sender constraint |
| RS returns 403 `insufficient_scope` | Token is valid but lacks permissions | Do not treat refreshing the same grant as a way to elevate scope |
| Introspection timeout, no valid cache | RS has no trustworthy verification result | Fail closed with an appropriate service error, e.g., 503 |
| New secret has not reached one instance | That node fails client authentication | Halt canary/rollout, fix secret distribution, avoid reviving exposed keys |
| HMAC v4 retired too early | Live ATs/RTs cannot be looked up | Investigate key/version support; recover per planned vs. compromise policy |

**A 401 error at the token/introspection endpoint differs from a 401 error at the Resource Server.** If the RS calls introspection and the AS returns 401 because the RS's own credentials are wrong, that is a configuration/authorization error of the introspection caller, not proof that the user's AT was revoked.

## 21. Rotation schedule and revocation schedule are two operational paths

A **complete rotation schedule** must have an override mechanism:

```text
Planned schedule:
    refresh AT before exp
    rotate RT on valid use
    roll credential/key at policy milestone

Security event:
    immediately evaluate scope of compromise
    revoke affected AT/RT family/grant/client/key
    invalidate cache or shorten acceptance window
    verify actual denial at Resource Servers
    issue replacement credentials via approved flows
```

### 21.1. Security epoch

An internal model:

```text
client.security_epoch = 9
AT1.issued_epoch = 8

Introspection active =
    token.status == ACTIVE
    AND token.issued_epoch == client.security_epoch
    AND client.status == ENABLED
    AND now < token.expires_at
    AND grant_and_other_policy_valid
```

When an incident increments the epoch from 8 to 9, AT1 becomes inactive even though it has not expired. Re-enabling the client does not make AT1 active again. **Epoch is not a required field in RFC 7662**, but it is a way to handle revoking a set of tokens and preventing old credentials from “coming back to life” when rotating keys or re-enabling a client.

### 21.2. Do not auto-revoke based on an off-schedule client

An AT issued with valid permissions and still within its lifetime that the client has not yet refreshed by timer **is not automatically revoked by the AS** just because it was not replaced on schedule. Rules for `exp`, revoke/grant state, and sender binding are decided by the AS/policy. Conversely, a newly and successfully rotated AT can still be revoked immediately if risk is detected.

## 22. Runbook for executing a rotation schedule

### 22.1. Before the change window

1. Build a credential **inventory**: type, owner, issuer, client/grant, audience, storage system, expiration, key version.
2. Identify the **source of truth** for token/key state: AS, KMS, token store, client session.
3. Calculate the **latest dependent expiry** for the key to retire, especially long-lived refresh tokens.
4. Choose rollout milestones, overlap duration per policy, monitoring, and conditional rollback.
5. Verify instances already support both old/new versions before enabling **new-write**.
6. Prepare the incident runbook and approval authority in case immediate revocation is needed.

### 22.2. During the change window

1. Generate/distribute the new credential through a trusted secret management channel; do not put raw keys into tickets/logs.
2. Canary by client/AS/RS/region group; verify token endpoint and introspection.
3. Confirm AT issuance has the right audience/scope and the RS accepts the new tokens.
4. Monitor `invalid_client`, `invalid_grant`, unexpected `active:false`, cache misses, and p99 latency.
5. Keep overlap within **approved** bounds; do not extend it indefinitely when a rollout is slow.
6. Once health gates pass, cut over all consumers to the new credential.

### 22.3. After the change window

1. Disable the old credential on schedule; verify requests with the old credential are rejected.
2. Confirm no valid tokens remain dependent on the old key/version, or handle them per published policy.
3. Audit cases of AS/RS version mismatch, cached tokens, RT reuse, or rotation errors.
4. Test failover/restore: must not make revoked tokens active again.
5. Update inventory, owner, next milestone, and verification results.

Do not mark “complete” just because a new secret was created. **Completing rotation** requires evidence that **consumers are using the new credential**, **the old credential was retired per policy**, and **the verification system does not accept incorrectly**.

## 23. SLOs and metrics to monitor

| Metric | Operational question |
|---|---|
| `access_token_remaining_lifetime_at_request` | Are clients frequently sending ATs close to `exp`? |
| `proactive_renewal_success_rate` | Does the proactive schedule prevent 401s due to expiration? |
| `token_endpoint_latency_p95_p99` | Is the safety margin still sufficient? |
| `refresh_attempts_per_session` | Is there a refresh storm or missing single-flight? |
| `refresh_token_reuse_detected` | Is there concurrency bugging or a sign of replay? |
| `rotation_generation_conflicts` | Is there contention on CAS/RT versions? |
| `client_secret_old_version_usage` | Which consumers are still using the old secret? |
| `hmac_lookup_key_version_reads` | Are any tokens still depending on the old key? |
| `introspection_active_false_after_rotation` | Are new tokens treated as inactive by another AS instance? |
| `cert_days_until_not_after` | Which certificates are close to expiring? |
| `rollout_key_version_mismatch` | Which nodes/regions have not received the new key? |
| `revocation_to_denial_latency` | How quickly is a compromised credential blocked at the RS? |
| `positive_cache_ttl_tail` | Is any RS caching results beyond `exp` or beyond the revoke SLO? |
| `rotation_failure_recovery_time` | When a rotation fails, how long does the service take to recover? |

**Do not put raw ATs/RTs, Authorization headers, client secrets, private keys, or DPoP proofs into metric labels/logs/tracing.** Use fingerprints/HMACs, versions, request IDs, and non-sensitive error codes.

## 24. Real-world scenario: Orders Portal + partner backend

The platform has:

- **Orders Portal:** public client using Authorization Code + PKCE, issued ATs and RTs by the AS per policy.
- **Orders API:** RS that introspects opaque ATs, requiring `aud=orders-api` and scope `orders:read`/`orders:write`.
- **Partner Sync:** confidential client using `client_credentials`, with no RT.
- **Authorization Server:** token store, RT family state, and HMAC lookup key versions.

### 24.1. Orders Portal AT/RT schedule

Suppose:

```text
AT1 được phát hành:       09:00:00 UTC
AT1 hết hạn:             09:10:00 UTC
Client margin:           60 giây
Jitter đã chọn:          12 giây
Client refresh dự kiến:  09:08:48 UTC
RT rotation policy:      one-use RT per successful refresh
```

| Milestone | Event | What to verify |
|---|---|---|
| 09:00:00 | Client receives AT1/RT1 | Tokens stored securely, TTL calculated accurately |
| 09:08:48 | Token manager detects AT1 near expiry | Only one refresh for the same RT1 |
| 09:08:49 | AS consumes RT1, issues AT2/RT2 | Atomic rotation transaction, AT2 has right aud/scope |
| 09:08:50 | Client persists AT2/RT2 | RT2 is not overwritten by RT1 from another process |
| 09:08:51 | Client calls Orders API with AT2 | RS introspects `active:true`, right audience/scope |
| 09:10:00 | AT1 reaches `exp` | RS rejects AT1 after expiration |

### 24.2. Partner Sync client secret rotation

Suppose internal policy requires changing the partner secret on an approved cadence:

1. Register the new secret in the AS and secret manager, and determine available overlap.
2. Canary one Partner Sync instance with the new secret to request an AT via `client_credentials`.
3. Ensure the received token is only for `inventory-api` and the granted scopes.
4. Shift all instances, measuring `invalid_client` and token endpoint latency.
5. Retire the old secret; test that it cannot obtain a new AT.
6. If the old secret was ever exposed, revoke affected tokens/grants per incident policy; do not just retire the secret.

### 24.3. HMAC lookup key rotation

Suppose Partner Sync's AT lives for only 10 minutes, while Orders Portal's RT can live up to 30 days. If the same HMAC version is used for both (with domain separation), the AS **cannot retire the old key after 10 minutes** if valid RTs still rely on the old index and have not migrated. The system must maintain controlled dual-read, migrate indices, or revoke/re-authorize as planned.

**A proper schedule must consider the longest dependency, not just the shortest-lived credential.**

## 25. Rotation schedule test matrix

| Test case | Input / event | Expectation |
|---|---|---|
| AT with plenty of time left | Remaining 300 seconds, margin 60 | No unnecessary refresh |
| AT reaches threshold | Remaining = 60 seconds | Starts refresh per `<=` condition |
| AT past `exp` | `now >= exp` | RS rejects old AT, client stops using it |
| Milliseconds/seconds | `expires_in=600`, `Date.now()` ms | Deadline uses the right unit |
| Browser sleep | Tab suspended past refresh milestone | Re-checks before API call |
| Jitter | 10,000 clients share same `exp` | Refresh times spread out earlier than expiry |
| Margin exceeds lifetime | AT TTL 30 seconds, margin 60 | Does not create an immediate infinite refresh loop |
| Multiple requests in one process | 20 requests with same RT1 | One single-flight refresh |
| Multiple BFF instances | Same session/RT family | CAS/coordination and AS single-use |
| Successful RT rotation | RT1 → RT2 | RT1 consumed, RT2 current |
| RT1 sent again | Reuse after consumption | Replay policy handles it, does not arbitrarily issue RT3 |
| Timeout after AS commit | Client does not receive RT2 | Does not blindly retry RT1 |
| RT family absolute expiry | Many RT rotations | Does not exceed AS absolute lifetime |
| Grant revoked | Client tries to refresh | AS refuses to issue new AT |
| Refresh asks for broader scope | Grant only has `orders:read` | Does not issue `orders:write` outside grant |
| Client Credentials | No RT | Requests new AT via client authentication |
| New secret canary | AS accepts new secret | Token endpoint works, scope/aud correct |
| Old secret retired | Client uses old secret | Rejected by AS, unless permitted overlap is still valid |
| HMAC v5 new-write | AS node B does not know v5 yet | Health gate prevents cutover, avoids false inactive |
| HMAC dual-read | Old token indexed v4, new token v5 | Both lookable within appropriate overlap |
| HMAC retired too early | v4 RT still alive | Test blocks retire or requires migration/revoke plan |
| JWT signing key rollover | RS has not received new public key | Does not start issuing new JWTs too early |
| DPoP key changed | Old AT bound to old key | Rejects proof signed by new key with old AT |
| mTLS cert changed | New AT bound to new cert | RS checks cert/token binding accurately |
| HMAC/secret compromise | Security event before schedule | Emergency revoke/rotate, no dangerous overlap kept |
| Re-enable after incident | Old token still before `exp` | Does not revive old token when policy is irreversible |
| Introspection `active:false` | RS has new AT but AS revoked it | Rejected even though client just rotated |
| RS cache near `exp` | Token has 3 seconds left, cache policy 15 | Cache does not exceed 3 seconds |
| AS outage and cache expired | No fresh verification | Fail closed, service error |
| Replica lag | AS A issues AT2, AS B does not see it yet | Read-after-write/consistency meets SLO |
| Rollback planned rotation | No compromise detected | Restored within approved window |
| Rollback compromised key | Old key confirmed exposed | Old key is not re-enabled |
| Restore old backup | Backup from before revocation | Revoked tokens are not revived |
| Redaction | Tokens/secrets in real requests | Not leaked into logs, traces, or dashboards |

Testing should be run **end-to-end across client/BFF → gateway → RS → AS → token/credential store**, including multi-instance AS, multi-region, failover, and failure injection. Counting “how many tokens were issued” is not enough to prove a rotation schedule is safe.

## 26. Misconceptions to avoid

**“Rotation means all credentials change on the same fixed date.”** False. AT renewal follows TTL; RT rotation follows refresh usage; secrets/keys/certs have separate management schedules; incidents may force immediate change.

**“The RFC requires refreshing access tokens exactly 60 seconds early.”** False. Margin and jitter are application parameters chosen from latency, skew, and SLO.

**“When AT2 is issued, AT1 is automatically revoked.”** Not by default. Both ATs can be concurrently valid depending on AS policy.

**“Refresh token rotation means sending a refresh request every 30 days.”** False. Rotation is **replacing the RT after a valid use** when the AS implements that mechanism, not a fixed wall-clock schedule.

**“Having single-flight on the frontend means the AS doesn't need replay detection.”** False. An attacker or another process can still send RT1; the AS must enforce single-use per the rotation model.

**“On a refresh timeout, you can keep retrying the old RT.”** Dangerous. The AS may have already consumed RT1; retrying can trigger reuse detection and revoke the family.

**“Rotating a client secret means all old ATs become invalid.”** False. Separate token/grant revocation is needed if you want to block already-issued credentials.

**“Rotating the HMAC lookup key only requires changing one config variable.”** False. Old tokens may become unlookable; key-version support, overlap, or migration is required.

**“The AT lives only 10 minutes, so the old HMAC key can be deleted after 10 minutes.”** False if RTs/other credentials live longer and share indices under the same key version.

**“Using a new DPoP key for an old access token is fine.”** No, if the token is bound to the old key; a new AT with the new binding is required.

**“A new mTLS cert automatically transfers tokens bound to the old cert to the new cert.”** False. Token binding must be verified properly.

**“When the AS fails, extend `exp` at the Resource Server so rotation succeeds.”** False. Client scheduling must never extend a token's validity rights.

**“When old–new overlap exists, always keep the old key as long as possible.”** False. Overlap widens the acceptance window for old credentials; it must be bounded and cut short on compromise.

**“After re-enabling a client, pre-incident tokens can automatically work again.”** Unsafe if policy requires irreversible revocation; use epoch/tombstone and issue new tokens.

## 27. Rotation schedule design checklist

1. **Classify each credential type**: AT, RT, client secret, private key, HMAC lookup, mTLS cert, DPoP key, JWT signing key if any.
2. **Assign an owner and source of state** for each type: client/BFF, AS, KMS, PKI, token store.
3. **Define clear triggers**: `expires_in`/`exp`, successful refresh, absolute/idle lifetime, internal cadence, compromise event.
4. **Choose margins from measured latency/skew**, with a cap fitting the lifetime and early jitter to avoid herds.
5. **Check deadlines at point of use**; do not rely solely on browser/mobile timers.
6. **Do not extend `exp` at the RS** to rescue a late refresh.
7. **Use the right grant**; `client_credentials` typically requests a new AT without assuming an RT exists.
8. **Single-use RT rotation** per policy and **atomic CAS** at the AS.
9. **Multi-instance single-flight/coordination** for sessions/grants sharing an RT.
10. **Handle timeouts after AS commit**; do not blindly retry the old RT.
11. **Do not escalate scope/audience** on refresh or rotation; check the current client/grant.
12. **Document absolute/idle RT family lifetimes**, avoiding keeping sessions indefinitely outside policy.
13. **Client secret rollover has rollout/canary** and retires old keys on time, without logging secrets.
14. **HMAC lookup-key rollover supports dual-read/new-write**, accounting for the longest-lived dependent credential.
15. **DPoP/mTLS key/cert rotation goes with new AT binding**, without downgrading sender constraints.
16. **Hybrid JWT platforms have a separate JWKS/signing key schedule**, without applying JWT logic to opaque tokens.
17. **Multi-region AS/RS have the new key version ready before new-write**; verify read-after-write.
18. **Positive introspection caches do not exceed `exp`**, and expired caches are not used during an AS outage.
19. **Have an emergency revoke/rotate path** and forbid re-enabling keys/tokens confirmed compromised.
20. **Monitor rollouts via metrics and audits without exposing tokens**; measure errors/latency, RT reuse, version mismatch, revoke SLO.
21. **Test failover/restore** against reviving revoked tokens; do not treat “new secret created” as complete.
22. **Only close the rotation schedule after verifying** new clients work, old credentials are rejected per policy, and the RS grants no improper access.

## 28. Conclusion

A **rotation schedule** in an opaque token system is not a cron job that changes every secret string on a fixed cycle. It is a **plan coordinating multiple lifecycles**: the client requests a **new access token before expiration** based on `expires_in` and a safety margin; the Authorization Server enforces **refresh token rotation on use** with single-use/replay detection; operations teams replace **client credentials, HMAC lookup keys, and DPoP/mTLS keys/certs** on approved schedules with an emergency path when risks are detected.

A safe schedule must define **replacement timing, dependency scope, overlap/retirement, atomicity, consistency, failover capability, and completion criteria**, without extending `exp` or token privileges for availability reasons. With opaque access tokens, the Resource Server continues to rely on **introspection, `active`, audience, scope, expiration, sender constraints, and business permissions**. When rotation schedules are aligned with token state, caching/revocation, and multi-instance testing, systems can rotate credentials more frequently **without allowing old tokens to be accepted outside policy or causing unnecessary disruption**.

**Standard references:** RFC 6749 (OAuth 2.0 Authorization Framework, `expires_in` and refresh grant); RFC 6750 (Bearer Token Usage); RFC 7009 (Token Revocation); **RFC 7662 (OAuth 2.0 Token Introspection)**; RFC 7519 (JSON Web Token, for contrasting JWT cases); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 8707 (Resource Indicators); RFC 9449 (DPoP); **RFC 9700 (OAuth 2.0 Security Best Current Practice)**.
