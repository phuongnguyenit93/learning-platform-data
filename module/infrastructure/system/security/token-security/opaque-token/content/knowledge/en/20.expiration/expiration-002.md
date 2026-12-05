# Refresh Token Lifetime

## 1. Why must refresh token lifetime be managed?

In OAuth 2.0, an **access token** lets a Client call a **Resource Server (RS)** for a finite period. When the access token expires, the Client can ask the **Authorization Server (AS)** to issue a new access token using a **refresh token**, if the AS issued a refresh token and the grant remains valid.

For example, a task management app receives an access token valid for only 5 minutes. If the user had to log in again every 5 minutes, the experience would be poor. The AS can issue a refresh token allowed to be used longer, such as up to 30 days by policy; the Client uses it at the token endpoint to obtain a new access token without necessarily forcing the user to repeat the authorization flow.

However, if a refresh token is stolen and lives indefinitely, an attacker can keep requesting new access tokens even after the old access token has expired. Therefore, **refresh token lifetime** is an important security boundary:

- Limits how long a grant can be refreshed without re-authorization.
- Reduces impact when a refresh token is leaked or a device is no longer in use.
- Allows terminating the session/authorization on logout, grant revocation, Client disabling, or policy changes.
- Combines **absolute expiration, inactivity timeout, rotation, and replay protection**.
- Sets clear expectations for applications on when to refresh silently and when to require user re-authentication/re-authorization.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, refresh tokens do not replace RS verification of **opaque access tokens** via introspection. Refresh tokens are processed at the **AS token endpoint**; newly issued access tokens must still satisfy **active, audience, scope, lifetime, revocation**, and business authorization checks when the RS receives a request.

> **Principle:** A short-lived access token does not by itself make a session secure if the refresh token is kept for a long time, is not bound to the right Client, cannot be revoked, or can be replayed. Refresh token policy must be designed independently of access token TTL and must be enforced at the AS.

## 2. How do access tokens and refresh tokens differ?

| Characteristic | Access token | Refresh token |
|---|---|---|
| Purpose | Presented to the RS to access APIs. | Presented to the AS token endpoint to request a new access token. |
| Primary verifier | RS, typically via introspection when it is an opaque token. | AS during the refresh token grant. |
| Lifetime | Usually short, based on API risk. | Can be longer, based on session/grant/Client policy. |
| Scope | Bound to scope, audience, and usage lifetime at the RS. | Bound to Client/grant and limits the permissions that can be refreshed. |
| Usage | `Authorization: Bearer <access-token>` to the API. | `grant_type=refresh_token` with `refresh_token` to the token endpoint. |
| Token format | Can be opaque or JWT. | Usually an unpredictable string; specific format is decided by the AS. |
| Revocation | AS/RS must reflect state according to the verification and cache model. | AS can block new token exchanges and revoke the family/grant per policy. |
| When compromised | Can be used to access APIs until expired/blocked. | Can continuously obtain new access tokens until expired/blocked, so strong protection is required. |

An **opaque refresh token** must not implicitly be used as an access token. The RS must not accept a refresh token in the Bearer header simply because it is also an opaque string.

### 2.1. The lifetime reported to the Client is not identical to the refresh token lifetime

A common token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_access_demo_7V",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read",
  "refresh_token": "opq_refresh_demo_2K"
}
```

In **RFC 6749**, `expires_in=300` indicates the **access token lifetime** in seconds. It does **not** mean the refresh token also expires after 300 seconds.

RFC 6749 does not mandate a common standard field like `refresh_token_expires_in` in the token response. Some ASs/providers may return an extension field to advertise the refresh token lifetime, but **its meaning and reliability must be based on the provider's contract**. Clients must not treat a custom field as a guarantee that the AS will accept the refresh token until that point regardless of revocation, inactivity, or policy.

### 2.2. "Not yet expired" does not mean "permitted to use"

A refresh token can be rejected before its natural expiration because:

- The subject logged out or revoked consent or the grant.
- The Client was disabled, used the wrong authentication method, or was blocked by policy.
- The AS detected refresh token reuse/replay and revoked the token family.
- The parent session or re-authentication rule ended.
- Scope/resource/tenant policy changed and the AS no longer accepts the grant.
- The refresh token is not bound to the right Client/sender or the bound key/certificate changed invalidly.

**Expiration** is a time limit; **revocation** and **authorization policy** are independent conditions.

## 3. Time concepts to distinguish

| Term | Meaning | Example |
|---|---|---|
| **Issue time** (`issued_at`) | Time when the AS created the refresh token or token family. | 01/01 at 10:00 UTC. |
| **Absolute lifetime** | Maximum duration from a defined baseline, not extended on each refresh. | 30 days. |
| **Absolute expiry** (`absolute_expires_at`) | The final timestamp a family/grant may be refreshed per policy. | 31/01 at 10:00 UTC. |
| **Idle timeout / inactivity timeout** | Maximum inactivity duration since last successful use or a policy-defined baseline. | 7 days. |
| **Last successful use** (`last_used_at`) | Timestamp recorded by the AS on success to compute idle time, not necessarily every failed request. | 04/01 at 10:00 UTC. |
| **Idle deadline** | Expiration timestamp due to inactivity. | 11/01 at 10:00 UTC. |
| **Rotation** | Using the current refresh token to obtain a successor token; the previous token must not continue normal use. | `RT-A → RT-B → RT-C`. |
| **Grant/session lifetime** | Lifespan of the authorization/session underlying the refresh token. | May be shorter than the token family's absolute lifetime. |
| **Access token lifetime** | Lifetime of the access token issued after each refresh. | 300 seconds. |

Exact timestamps are typically stored by the AS as UTC timestamps or Unix epochs and compared using a trusted clock. **Do not mix epoch seconds with milliseconds** or arbitrarily rely on the Client clock to decide whether a token is still active.

### 3.1. Three main boundaries

An easy-to-understand policy model:

```text
canRefresh = currentTokenIsValidAndCurrent
          AND now < absoluteExpiresAt
          AND now < idleExpiresAt
          AND sessionOrGrantIsValid
          AND clientAndSenderAreAcceptable
          AND requestedScopeAndResourceAreAllowed
```

If any mandatory condition is not met, the AS must not issue a new token just because the remaining conditions hold.

**In particular:** refreshing with one minute left before the absolute deadline **does not** grant another 30 days if the family is bound to a fixed absolute deadline.

## 4. Absolute deadline: absolute refresh token lifetime

**Absolute lifetime** is a fixed limit on how long refreshing is allowed to continue, even if the Client uses it regularly.

For example, the AS defines:

```text
Family issued_at        = 2026-01-01 10:00:00 UTC
Absolute lifetime       = 30 ngày
Absolute expires_at     = 2026-01-31 10:00:00 UTC
Access token lifetime   = 5 phút
```

Suppose the Client refreshes on 04/01, 10/01, and 30/01. Those refreshes may create new refresh tokens via rotation, **but must not automatically erase the 31/01 deadline** if policy sets an absolute deadline for the family.

### 4.1. At the expiration boundary

If the policy compares:

```text
now >= absoluteExpiresAt  -> không được refresh
now < absoluteExpiresAt   -> mới có thể tiếp tục kiểm các điều kiện khác
```

Right at 10:00:00 UTC on 31/01, the token is no longer eligible. The system should not accept requests arriving after the deadline just because a cache, batch job, or replica has not updated.

### 4.2. Rotation is not unconditional lifetime extension

**Refresh token rotation** exchanges the current token for a successor token to prevent replay. It does not mean extending the **absolute family expiry** on every exchange.

If the AS issues a refresh token with a pre-established end time, modern security policy requires preserving that bound across rotations, unless there is a clear new authorization event and a new grant/family is issued per policy. This prevents a Client from "keeping a session alive forever" by refreshing regularly.

### 4.3. Absolute expiry and login session

Some ASs bind refresh tokens to a **user session**; the login session may expire or require re-authentication before the refresh token's absolute expiry. Some systems do not share the same session clock, so a clear contract must be defined.

Do not assume refresh token lifetime = login cookie lifetime, or = OIDC `max_age`. These are **different kinds of lifetimes** and are only coupled when the AS has a corresponding policy.

## 5. Inactivity duration: idle timeout

**Idle timeout** terminates the ability to use a refresh token if the Client does not successfully refresh within a specified period.

Example:

```text
Refresh token family tạo:   2026-01-01 10:00 UTC
Absolute deadline:         2026-01-31 10:00 UTC
Idle timeout:              7 ngày

Không sử dụng sau khi tạo:
  Idle deadline ban đầu:    2026-01-08 10:00 UTC

Refresh thành công:        2026-01-04 10:00 UTC
  Idle deadline mới:        2026-01-11 10:00 UTC

Không có refresh thêm:
  2026-01-11 10:00 UTC -> không được dùng tiếp.
```

**Note:** the example assumes `last_used_at` is updated on **successful** refresh. If the Client repeatedly sends an invalid refresh token, or an attacker tries an old token, activity time must not be extended merely because a request hit the AS.

### 5.1. The idle deadline can slide, the absolute deadline cannot

With a 7-day idle policy, after a successful use on 04/01, the idle deadline shifts from 08/01 to 11/01. This is a **sliding inactivity window**.

If the Client continues valid refreshes until 30/01, the theoretical idle deadline would be 06/02, yet the family is still blocked at the **absolute deadline 31/01**.

Thus the effective validity deadline can be calculated as:

```text
effectiveRefreshDeadline =
    min(absoluteExpiresAt, lastSuccessfulUseAt + idleTimeout)
```

This is a model for **the two time boundaries**; the AS must still check grant, Client, sender binding, and revocation.

### 5.2. Is idle timeout the same as "not opening the app"?

Not necessarily. **The AS only knows events that policy counts as activity**, such as a successful refresh. An app opened daily that does not perform a refresh may not update `last_used_at` if the system measures idle time by refresh token usage.

Conversely, a background process auto-refreshing hourly can keep the idle window perpetually fresh, even if the user is not actually interacting. If the product needs "user inactivity" rather than "Client not refreshing," **another authenticated session/activity signal** is needed. Do not use a Client-reported timestamp to allow unconditional session extension.

## 6. Policy combining absolute, idle, session, and permissions

An AS may choose a multi-bound model:

```text
Family absolute deadline:       30 ngày kể từ lần cấp ban đầu
Idle timeout:                   7 ngày kể từ refresh thành công
User session maximum age:       12 giờ cho thao tác nhạy cảm
Access token TTL:               5 phút
Risk revocation:                có thể chặn bất kỳ lúc nào
```

There is no **universal standard set of numbers for all systems**. Numbers in this lesson are illustrative and must be tuned to risk level, Client type, user behavior, regulations, and product experience.

### 6.1. Multi-condition check model

```mermaid
flowchart TD
    A[Nhận refresh token tại AS token endpoint] --> B{Client authentication hoặc identification đúng?}
    B -->|Không| X[Không cấp token]
    B -->|Có| C{Refresh token còn là token hiện tại và ràng buộc đúng Client?}
    C -->|Không| Y[Từ chối, xem xét replay]
    C -->|Có| D{Chưa tới absolute deadline?}
    D -->|Không| Z[Hết hạn tuyệt đối]
    D -->|Có| E{Chưa vượt idle timeout?}
    E -->|Không| I[Hết hạn không hoạt động]
    E -->|Có| F{Grant/session/sender binding và chính sách còn hợp lệ?}
    F -->|Không| W[Từ chối theo chính sách]
    F -->|Có| G{Scope/resource yêu cầu nằm trong quyền được cấp?}
    G -->|Không| W
    G -->|Có| H[Atomic rotate nếu policy áp dụng]
    H --> J[Phát access token mới và refresh token kế nhiệm nếu có]
```

At step `H`, the current refresh token's state must be updated **atomically** with recording the successor token per the storage model. If another process has already used the token, this must not be ignored to let both requests succeed.

## 7. Who decides how long a refresh token lives?

The **Authorization Server** sets the lifetime policy. A Client cannot send a value like `refresh_ttl=forever` to ask the AS to accept it indefinitely.

Several design factors:

| Factor | Policy impact |
|---|---|
| **Client type** | Confidential backends can protect secrets; SPA/native public clients have a different risk surface. |
| **Grant type** | Authorization Code + PKCE typically has user context; Client Credentials generally does not need refresh tokens. |
| **Sensitivity level** | Financial/admin apps may need short lifetimes and require re-authentication. |
| **Sender binding capability** | DPoP/mTLS reduces the value of a stolen token if the attacker lacks the key. |
| **Trusted device** | Managed devices can apply different policies than public devices. |
| **Session/consent** | Grants can be withdrawn or expire even before the refresh token's absolute deadline. |
| **Revocation and monitoring capability** | Presence of rotation, reuse detection, audit, and incident response mechanisms. |
| **Availability** | Offline-first and intermittent connectivity may require different idle timeouts, without sacrificing security. |

Do not issue a refresh token just because a Client can read an access token. RFC 6749 lets the AS decide whether to issue a refresh token; especially with **Client Credentials**, the AS should typically **not issue a refresh token** because the Client can already authenticate itself to request a new access token.

### 7.1. Policy examples by Client type

| Client | Illustrative Access TTL | Absolute refresh | Idle timeout | Additional conditions |
|---|---|---|---|---|
| Web app via BFF | 5 minutes | 30 days | 7 days | Refresh token kept only on backend, session cookie protected. |
| Mobile native | 5 minutes | 30 days | 14 days | Stored securely on OS, rotation/sender constraint as supported. |
| Public SPA | 5 minutes | Per AS policy, can be short | Short per risk | Only issue if AS implements appropriate BCP measures like rotation or sender constraint. |
| Sensitive admin console | 2 minutes | 8 hours | 30 minutes | May require re-authentication and device/session limits. |
| Batch service using Client Credentials | 5 minutes | Usually not issued | Not applicable | Uses client authentication to request new access tokens. |

**Do not treat the table as fixed lifetime recommendations.** Values are scenarios for understanding design and trade-offs.

## 8. What do OAuth standards say about refresh token expiry?

### 8.1. RFC 6749: refresh tokens are optional

RFC 6749 describes a refresh token as a credential used to obtain a new access token at the AS. Issuing refresh tokens is at the AS's discretion. When a Client refreshes, the AS must verify the grant and appropriate Client binding; requested scopes must not include permissions outside the original grant.

`expires_in` in the token response is the **access token lifetime**, not a mandatory standard for refresh token expiry.

### 8.2. RFC 9700: security for refresh tokens

**RFC 9700 — OAuth 2.0 Security Best Current Practice** adds guidance for protecting refresh tokens, including:

- Binding refresh tokens to the **Client** and associated authorization scope.
- For refresh tokens issued to **public clients**, the AS must use **sender-constrained refresh tokens or refresh token rotation** to mitigate replay risk.
- Refresh tokens should have an **inactivity expiration** policy over an AS-determined duration, depending on risk and Client type.
- Rotation needs to detect **reuse** of a replaced refresh token and respond via intrusion-detection mechanisms.
- When a refresh token has a pre-established expiration time, rotation must not extend it beyond the initial limit.

These are **AS security principles**, not a reason for Clients to fabricate expiry fields not published by the AS.

### 8.3. Some profiles/providers have extension fields

An AS may include custom metadata such as:

```json
{
  "access_token": "opq_access_demo",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "opq_refresh_demo",
  "refresh_token_expires_in": 2592000
}
```

`refresh_token_expires_in` in the example is a **hypothetical provider extension field**, not part of the required field set of an RFC 6749 token response. The system must check how the provider defines that field—whether for the current token, family, remaining lifetime, or another baseline—and not guess.

Even if a provider returns 30 days remaining, the AS may still block refreshing early due to **revocation, idle timeout, or session policy**.

## 9. Refresh grant from Client to Authorization Server

### 9.1. Confidential Client request

A backend registered with `client_secret_basic` sends:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=opq_rt_demo_A&scope=tasks%3Aread
```

The Basic credential is a placeholder. Client credentials must be protected and used with the method registered at the AS; the refresh token is also a private secret and must not be exposed in logs or query URLs.

### 9.2. Public Client and binding

A Public Client cannot be assumed to keep a client secret confidential. The AS can identify the Client via `client_id` and apply refresh token bindings/sender constraints per supported profile. Example request format:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&client_id=mobile-app&refresh_token=opq_rt_demo_A
```

This illustration **does not cover all security profiles**: if the AS requires DPoP or additional bindings, the request must also present the corresponding proof. Do not treat a client secret embedded in mobile/SPA as a security guarantee.

### 9.3. What does the AS check?

The AS needs to verify at minimum per contract:

1. Request is properly formatted per OAuth and `grant_type=refresh_token`.
2. Client authentication/identification matches Client type, method, and registration.
3. Token is recognized in the **authoritative refresh-token store** and bound to the right Client/grant.
4. Token is not past absolute expiry, not idle-timed out, and not revoked/already consumed under rotation.
5. Subject/session/consent/tenant and sender binding still satisfy policy.
6. Requested scope/resource **does not exceed granted permissions** in the grant.
7. State transition/rotation is recorded atomically before returning the new token.

Check ordering and error details can be designed to prevent **enumeration** and leaking token status. Do not disclose to an unauthenticated caller whom a token belongs to or the exact reason a family was invalidated.

## 10. Rotation and token family lifespan

**Refresh token rotation**: after a successful refresh, the AS issues a new refresh token and makes the old token no longer usable as the current token.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Authoritative Token Store
    C->>AS: Refresh với RT-A và client binding
    AS->>DB: Atomic check RT-A còn current, deadline, grant
    DB-->>AS: Hợp lệ
    AS->>DB: Đánh dấu RT-A consumed, tạo RT-B, giữ family deadline
    DB-->>AS: Commit thành công
    AS-->>C: Access token mới + RT-B
    Note over C,AS: RT-A không dùng cho lần refresh tiếp
    C->>AS: Refresh với RT-B
    AS->>DB: Kiểm current và giới hạn family
    AS-->>C: Token mới nếu mọi điều kiện đạt
```

The names `RT-A` and `RT-B` are only labels, not a token string structure or mandatory format.

### 10.1. What is a token family?

**Token family** is an implementation concept to link successive refresh tokens of a single authorization grant/device/session. The AS may store:

```text
family_id
client_id
subject_or_service
grant_id
created_at
absolute_expires_at
idle_timeout_seconds
last_successful_use_at
current_refresh_token_digest
current_generation
family_revoked_at
sender_binding_if_any
```

No RFC requires databases to use these exact field names. The goal is for the AS to know **which token is currently active**, which tokens have been used, which grant is involved, and the expiration bounds that must not be exceeded.

### 10.2. Example of rotation not extending the absolute deadline

```text
01/01 10:00  Tạo family F, absolute expiry 31/01 10:00.
01/01 10:00  Phát RT-A.
04/01 10:00  Dùng RT-A thành công, phát RT-B.
10/01 10:00  Dùng RT-B thành công, phát RT-C.
30/01 09:59  Dùng RT-C thành công, phát RT-D nếu policy cho phép.
31/01 10:00  Family F hết hạn tuyệt đối, RT-D không refresh thêm.
```

The AS may decide **not to issue RT-D** if only a few seconds remain and policy requires a minimum lifetime, or issue a successor token with a very short remaining lifetime. However, the AS must not create **a new 30-day absolute deadline** for the same family simply because a refresh occurred.

### 10.3. New authorization can create a new family

If the user performs a new authorization/consent, the AS can issue a new grant/family per policy. This is **a separate authorization event**, not "rotation extending itself indefinitely."

It is necessary to define when users must re-authenticate/re-authorize, whether step-up authentication is mandatory, and how old sessions are revoked.

## 11. Reuse detection: reusing a rotated refresh token

If RT-A has been rotated to RT-B, a new request using RT-A could be:

- An attacker who obtained RT-A attempting a replay.
- A Client with two concurrent refresh processes.
- A retry because the previous success response was lost on the network.
- An app that failed to persist RT-B and kept RT-A on the device.

**The AS cannot deduce the exact cause solely from seeing an old token.** Therefore, rotation must be paired with an appropriate **reuse policy and telemetry**; security policy may revoke the entire family when reuse of a consumed token is detected, especially for public Clients.

### 11.1. Race between two requests

```text
Request 1: refresh(RT-A)  ----┐
                              ├-- đều đến AS gần như cùng thời điểm
Request 2: refresh(RT-A)  ----┘

Cách sai:
  cả hai đọc state=ACTIVE từ cache
  cả hai phát RT-B1 và RT-B2
  cả hai đánh dấu request thành công

Cách đúng về nguyên tắc:
  chỉ một atomic transition được phép tiêu thụ RT-A
  request còn lại không được phát successor độc lập
  xử lý reuse theo policy
```

Do not use a stale cached `active=true` as sufficient evidence to perform rotation. **Compare-and-swap/transactions** on the authoritative source or an equivalent mechanism ensuring single consumption is required.

### 11.2. Clients should use single-flight refresh

On the Client side, multiple API requests simultaneously discovering an expired access token may call the token endpoint concurrently. **Single-flight** should be used: within a session, only one refresh process actually runs, and other requests await the same result.

```text
if currentAccessToken is fresh:
    return accessToken

if refreshInProgress:
    return await sameRefreshResult

refreshInProgress = performOneRefresh()
try:
    result = await refreshInProgress
    atomicallyReplaceStoredTokens(result)
    return result.accessToken
finally:
    refreshInProgress = null
```

This pseudocode only illustrates application within **one synchronization scope**. Multiple browser tabs, app processes, BFF replicas, or devices require broader coordination; do not assume an in-process mutex protects the whole system.

### 11.3. Lost response after rotation committed

A difficult failure mode:

1. The AS has **committed RT-A consumed and created RT-B**.
2. The response containing RT-B is lost before the Client saves it.
3. The Client only has RT-A and retries.
4. The AS sees RT-A already used and may treat it as replay.

Do not "fix" this by letting RT-A live forever or removing reuse detection. Trade-offs must be decided:

- Have a **bounded, tightly constrained grace/retry policy** when supported by the AS, with clear risk analysis.
- Have a protocol/provider idempotency mechanism or sufficiently trusted sender key if used by the design.
- Or require the Client to re-authorize when safe recovery is not possible.

There is no general rule that every retry of an old refresh token must return the previous successor. With bearer refresh tokens without sender binding, "allowing reuse because it might be a retry" opens the door to token thieves.

## 12. Binding refresh tokens to the Client and sender

**Longer lifetimes increase token protection requirements.** A leaked token with a 30-day absolute lifetime is more dangerous if an attacker can refresh indefinitely during those 30 days.

Measures:

- **Client binding:** the refresh token is only accepted for the Client/grant to which the AS issued it.
- **Client authentication:** confidential Clients authenticate with the AS when refreshing; secrets/keys/certs must be protected and rotated.
- **Sender-constrained refresh token:** token is bound to a key/certificate; the refreshing party must prove key possession per protocol.
- **Refresh token rotation:** used token is replaced with a new token; reuse can be detected and reacted to.
- **Scope/resource binding:** refresh token cannot be used to obtain access tokens exceeding permitted scope.
- **Absolute + idle expiry:** even if credential leakage goes undetected, usability remains bounded.

### 12.1. Public Clients

For browser/mobile public Clients, do not rely on a static client secret embedded in application code. **PKCE** protects the initial authorization code exchange but **does not by itself protect** a refresh token stolen afterward.

Therefore, if the AS issues refresh tokens to public Clients, it must apply **rotation or sender constraints** per Best Current Practice and control storage. "SPA with PKCE" must not be misinterpreted as sufficient to issue a non-rotating, unbound Bearer refresh token that lives indefinitely.

### 12.2. DPoP and mTLS

- **DPoP** can bind a token to a key whose possession the Client proves via a DPoP proof per profile.
- **mTLS** can bind a token to a client certificate when supported by AS/Client/RS.
- Both require managing keys/certificates, key rotation, and handling lost keys per policy.

Sender binding reduces the value of a **leaked token string**, but if an attacker acquires both the token **and the key**, risk remains. Sender constraints also do not replace expiration or revocation.

## 13. Storing refresh tokens securely on the Client

A refresh token is a sensitive credential, typically longer-lived than an access token. Where it is stored strongly affects theft risk.

| Client architecture | Approach and notes |
|---|---|
| **BFF/web backend** | Store refresh token in protected server-side storage; browser only keeps an appropriate `HttpOnly`, `Secure`, `SameSite` session cookie, with CSRF protection. |
| **Web SPA** | Prefer architectures reducing token exposure like BFF if suitable. If the AS issues refresh tokens directly, follow rotation/sender constraint policy, shorten lifetime, and prevent XSS; do not treat `localStorage` as a secure vault. |
| **Mobile native** | Use Keychain/Keystore or OS secure credential storage, manage backups and lost devices; avoid logging tokens. |
| **Backend service** | If using a grant with refresh tokens, store in a secret store/encrypted database and restrict permissions; with Client Credentials, typically obtain new access tokens via client auth rather than keeping refresh tokens. |
| **Public/shared device** | Consider shorter lifetimes, early re-authentication, clearing local state on logout, and revoking at the AS when possible. |

### 13.1. A protected session cookie does not protect against all attacks

An `HttpOnly` cookie cannot be read directly by JavaScript in certain contexts, but the application still needs **CSRF protection, XSS prevention, session fixation defenses, and backend access controls**. If the backend leaks refresh tokens via logs or debug APIs, the benefit of an HttpOnly cookie is insufficient.

### 13.2. Deleting local tokens and revoking at the AS are two distinct actions

Deleting a refresh token from a device stops that Client from continuing to use it. However, **if an attacker already copied the token**, local deletion does not make that copy expire. Remote logout requires **AS revocation/grant invalidation** per policy, and must still account for already-issued access tokens and RS caches.

Do not claim "logout takes effect immediately on every API" if RS introspection caches still hold `active=true` entries.

## 14. Storing refresh tokens at the AS: lifetime metadata

A logical model for a refresh-token family:

```json
{
  "family_id": "family-17",
  "grant_id": "grant-42",
  "client_id": "tasks-web",
  "subject_id": "user-42",
  "created_at": 1767261600,
  "absolute_expires_at": 1769853600,
  "idle_timeout_seconds": 604800,
  "last_successful_use_at": 1767520800,
  "current_generation": 2,
  "current_token_digest": "hmac-digest-placeholder",
  "revoked_at": null,
  "scopes_allowed": ["tasks:read"],
  "audiences_allowed": ["https://tasks-api.example.com"]
}
```

This is an **internal schema sample, not a standard OAuth response**. Timestamps use Unix epoch seconds to **illustrate the fields**; do not use these numbers to infer an exact timeline without verifying with a clock/conversion function. Real data may split family, token, and grant into separate tables or keys.

### 14.1. Store digests instead of raw tokens

For refresh tokens with sufficient entropy, the AS can store a hash/HMAC of the token value for lookup instead of the raw token. Example:

```text
digest = HMAC_SHA256(
    server_side_key,
    token_kind + issuer_partition + client_partition + raw_refresh_token
)
```

Partition components must come from **trusted context**, not merely from a Client-asserted tenant header. Digests do not encrypt metadata, and the HMAC key must be protected.

Do not store raw refresh tokens in databases/caches just because "we need to know when they expire": expiration is stored in `absolute_expires_at` and `last_successful_use_at` metadata, requiring no raw string retention.

### 14.2. Which data should be authoritative?

With rotation, fields like `current_generation`, `current_token_digest`, `consumed_at`, `revoked_at`, `last_successful_use_at`, and `absolute_expires_at` must be modified/checked via an **authoritative state mechanism**.

Caches can speed up reading metadata, but **should not be the final decision source if stale state could allow double-use**. If Redis is truly the authoritative store, it needs persistence, atomicity, failover, and recovery meeting those requirements.

## 15. Expiration checking algorithm at the token endpoint

The AS should evaluate refresh tokens using a **server-side clock** and update success state in a safe transaction.

### 15.1. Conceptual pseudocode

```text
function refreshAccessToken(refreshToken, request, now):
    client = authenticateOrIdentifyClient(request)
    if client is not acceptable:
        return OAUTH_ERROR_FOR_CLIENT_AUTH

    tokenDigest = secureDigest(refreshToken, trustedPartition(client))

    transaction:
        record = authoritativeStore.lockOrCompare(tokenDigest)

        if record absent:
            return INVALID_GRANT

        family = authoritativeStore.lockOrCompare(record.familyId)
        grant = authoritativeStore.getGrant(family.grantId)

        if record.clientId != client.id:
            return INVALID_GRANT

        if record.notCurrent or record.consumed or record.revoked:
            detectPotentialReuseAndApplyPolicy(family, record)
            return INVALID_GRANT

        if family.revoked:
            return INVALID_GRANT

        if now >= family.absoluteExpiresAt:
            markExpiredIfNeeded(family)
            return INVALID_GRANT

        if now >= family.lastSuccessfulUseAt + family.idleTimeout:
            markIdleExpiredIfNeeded(family)
            return INVALID_GRANT

        if not grantAndSessionAreStillAllowed(grant, now):
            return INVALID_GRANT_OR_POLICY_ERROR

        if not validateSenderBindingAndRequestedRights(
            request, family, grant
        ):
            return OAUTH_ERROR_AS_APPROPRIATE

        nextRefreshToken = generateSecureOpaqueToken()
        newAccessToken = issueAccessTokenWithGrantedRights(
            client, grant, request.requestedScope, request.resource
        )

        consumeCurrentToken(record, now)
        saveSuccessorAndFamilyState(
            family,
            secureDigest(nextRefreshToken),
            now,
            keepOriginalAbsoluteDeadline = true
        )
        commitAtomically()

    return tokenResponse(newAccessToken, nextRefreshToken)
```

This is **conceptual pseudocode**, not a directly deployable transaction. In production, you must manage rollback if issuing/recording the successor fails, avoid returning a token before commit, prevent races, verify Client/sender per profile, and synchronize metadata in the token store.

### 15.2. Why use `now >= deadline`?

If a refresh token expires at **exactly** 10:00:00 UTC, a request at 10:00:00 is no longer valid. Using `now > deadline` creates an unwanted acceptance window right at the boundary when timestamps have low resolution.

For clock skew, the AS may have a bounded tolerance policy for certain time evidence, but **must not arbitrarily extend the absolute deadline**. Do not take `Date.now()`/Client device time as the authoritative source.

### 15.3. When should idle time be updated?

A safe option: update `last_successful_use_at` **only after the refresh transaction succeeds**. If a request is rejected for wrong Client, old token, unauthorized scope, or schema error, idle timeout must not automatically extend.

In rotation, this timestamp can reside on the **family** to preserve history across successor tokens. If each successor gets a new idle deadline, the **old absolute deadline** must still be checked.

## 16. Caching refresh token state and consistency bugs

Refresh tokens are used less frequently than access tokens but involve **state mutation**. Thus refresh token caching cannot be designed like a read-only introspection cache.

### 16.1. A cache hit must not replace an atomic check

An incorrect situation:

```text
Node A: cache says RT-A active
Node B: cache says RT-A active

Node A: returns RT-B
Node B: returns RT-C
```

If both requests are accepted, the system can create two successor branches and defeat reuse detection. **Cached reads may assist lookup, but consumption/rotation must have an atomic decision point.**

### 16.2. Invalidation after rotation

After RT-A is consumed, any cache containing `active=true` for RT-A must be invalidated or guarded by version/tombstone/epoch. A late stale read response must not overwrite new state.

### 16.3. When cache or DB fails

| Incident | Handling |
|---|---|
| Cache miss, authoritative store healthy | Read source of truth; do not treat a miss as invalid or active by default. |
| Cache timeout, authoritative store healthy | May bypass cache and read DB with timeout/rate limiting. |
| Authoritative store cannot check or commit rotation | **Do not issue new tokens by guessing**; return an appropriate service error. |
| Cache stores RT-A active but DB already consumed | Authoritative DB/version must win; do not issue a second successor. |
| Replica has not seen rotation | Read/commit via paths guaranteeing needed consistency; do not trust stale replicas for consumption decisions. |
| Backup restore has old state | Must preserve/reapply revocation and consumed history or fail closed, avoiding resurrecting RT-A. |

### 16.4. Refresh token not yet expired during source-of-truth outage

A refresh token with `absolute_expires_at` in the future is still **not enough** for the AS to issue an access token if the AS cannot verify the grant, Client binding, current generation, and replay state.

This is **INDETERMINATE due to infrastructure failure**, not a reason to skip rotation. The AS should have a fault-tolerant token store and recovery plan instead of extending lifetimes during errors.

## 17. Revoking refresh tokens and impact on access tokens

**Expiration** and **revocation** are different:

- **Expiration:** token exceeds its policy lifetime without needing a separate revoke command.
- **Revocation:** AS invalidates the token/grant upon an event, which can happen anytime before expiration.

Under **RFC 7009**, a Client can call the revocation endpoint when supported by the AS to request token revocation. Example:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_refresh_demo_A&token_type_hint=refresh_token
```

`token_type_hint` is only a hint. The AS must authenticate/authorize the caller per profile and check whether the token belongs to an authorized Client/grant; never let one Client arbitrarily revoke another Client's tokens.

### 17.1. Does revoking a refresh token revoke access tokens?

Depends on the system and policy. Revoking a refresh token **prevents using it to obtain new access tokens**. Already-issued access tokens may:

- Be simultaneously invalidated by the AS / have the grant blocked, so fresh introspection returns `active=false`; or
- Continue existing until `exp` if policy does not cascade revocation to already-issued tokens.

Do not assume by default that logout/revoking a refresh token makes **every API request** fail immediately. RS introspection caches may retain `active=true` until their valid TTL expires.

### 17.2. Types of logout/revocation

| Event | Policy that may be needed |
|---|---|
| User logs out on one device | Revoke that device's refresh family/session; clear local storage. |
| User logs out from all devices | Revoke all families/sessions identified as belonging to the user. |
| Lost device | Revoke the family tied to the device and evaluate active access tokens. |
| Password change, account lock | Apply multi-device session/grant revocation policy per risk requirements. |
| Client disabled/compromised | Block refresh, optionally revoke related access tokens/grants and rotate credentials. |
| User withdraws consent | Revoke grant and related tokens per AS contract. |

**Do not delete records before completing reliable revocation state** if doing so lets backups, replicas, or old active caches resurrect the token. Retention and physical cleanup are separate concerns.

## 18. HTTP errors when a refresh token is expired or disallowed

When a Client calls the token endpoint, distinguish **Client authentication**, **grant/refresh token**, **scope**, and **AS temporary unavailability** errors.

| Situation | Common OAuth error | Meaning |
|---|---|---|
| Refresh token passed absolute expiry | `invalid_grant` | Credential/grant no longer accepted by AS. |
| Exceeded idle timeout | `invalid_grant` | Invalidated due to inactivity per policy. |
| Token revoked/consumed | `invalid_grant` | Refresh no longer usable; may trigger reuse detection. |
| Refresh token belongs to another Client | `invalid_grant` or equivalent security handling | Mismatched Client binding. |
| Confidential Client sends wrong secret | `invalid_client` | AS could not authenticate Client; distinct from refresh token expiry. |
| Client not permitted to use refresh grant | `unauthorized_client` | Grant type not registered/allowed. |
| Requested scope exceeds permissions | `invalid_scope` | Invalid scope request per contract. |
| Request missing parameters or malformed | `invalid_request` | Invalid request. |
| AS/database unable to process | Appropriate service error | Do not assume token expired, do not issue token from untrusted state. |

Example response when a refresh token is not accepted:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

**Do not put detailed causes** like "RT-A was replayed at 10:01 from IP X" in the error response to an unauthorized Client. Investigation details belong in access-controlled AS audit logs.

### 18.1. Refresh token expiry is not an RS `invalid_token` error

When a Client holds a still-valid access token, refresh token expiration **does not automatically make that access token immediately invalid** unless the AS has a cascade/grant invalidation policy.

Conversely, when a Client sends an **expired access token** to the RS, the RS may return `401 invalid_token`. The Client then tries to refresh. If the AS returns `invalid_grant` because the refresh token has also expired, the Client must perform re-authorization/re-authentication through the appropriate flow.

### 18.2. Bounded retries

- `invalid_grant` generally cannot be resolved by retrying infinitely with the same token.
- HTTP `5xx`, timeout, or `429` can be handled with backoff/jitter per policy, while accounting for **ambiguous commit** of rotation.
- Do not self-extend expiry, reuse a consumed token, or switch to a disallowed grant.
- When safe refresh is impossible, the Client should end the session/send the user to re-authorization instead of entering a retry storm.

## 19. Calculating effective lifetime on a timeline

### 19.1. Timeline table

Suppose a family is issued on **2026-01-01, 10:00 UTC** with 30-day absolute, 7-day idle; after each valid refresh the AS updates `last_successful_use_at`, while the absolute deadline stays fixed.

| Point in time | Event | Idle deadline after event | Absolute deadline | Refresh allowed? |
|---|---|---|---|---|
| 01/01 10:00 | Issue RT-A | 08/01 10:00 | 31/01 10:00 | Yes when all other conditions pass. |
| 04/01 10:00 | Use RT-A, issue RT-B | 11/01 10:00 | 31/01 10:00 | Yes, RT-A becomes consumed. |
| 10/01 10:00 | Use RT-B, issue RT-C | 17/01 10:00 | 31/01 10:00 | Yes. |
| 17/01 10:00 | No refresh since 10/01 | 17/01 10:00 | 31/01 10:00 | **No**, idle deadline reached. |
| 18/01 10:00 | Attempt to use RT-C | Idle expired | 31/01 10:00 | No, typically `invalid_grant`. |

In this timeline, the refresh token family **ends due to idle timeout**, even though 13 days remain on the absolute deadline.

### 19.2. Continuous activity up to near the absolute deadline

If the Client keeps making valid refreshes on 16/01, 22/01, and 29/01, the idle deadline continuously slides forward. Yet when **31/01 10:00 UTC** arrives, the absolute deadline still terminates refresh capability.

### 19.3. Issuing access tokens close to the absolute deadline

A scenario that must be clearly defined: on a successful refresh right before the family expires, can the AS issue an access token with a 5-minute TTL even though the family expires in a few seconds?

This is an **AS policy** decision:

- The issued access token may be allowed to **live until its own expiration** if the grant remains valid and there is no cascade rule.
- Or cap the access token lifetime at the session/grant deadline, if policy requires all access tokens to stop together with the session.
- If the refresh grant/session is about to expire, the AS may decline issuing a new token close to the deadline.

**There is no universal rule** that access token `exp` must always equal refresh token family expiry. However, behavior must be clarified and tested so access tokens do not outlive the boundaries promised by the product.

## 20. User experience and Client-side refresh strategies

### 20.1. Refresh before the access token expires

The Client can schedule refresh earlier than `expires_in` to reduce errors from network latency and clock skew:

```text
Access token expires_in = 300 giây
Client refresh dự kiến   = trước hạn 30-60 giây
Jitter / backoff         = theo policy và tải hạ tầng
```

This is a Client scheduling example, **not a general OAuth requirement**. Refreshing the access token early must not create an expectation that the refresh token family never expires.

### 20.2. When the Client is offline longer than idle timeout

A mobile app offline for 10 days may still hold a refresh token in secure storage, while the AS sets a 7-day idle timeout. When connectivity returns:

1. Client attempts to refresh via the token endpoint per policy.
2. AS detects the idle deadline has passed and returns `invalid_grant` or an appropriate error.
3. Client must route the user into re-authentication/re-authorization.
4. Do not reset the idle deadline using device-reported time or by modifying local token storage.

### 20.3. Avoid refresh loops

When an access token expires, the Client may refresh **once** for the group of waiting requests. If the token endpoint returns `invalid_grant`, the Client should not keep retrying immediately with the same refresh token on every new API request; if a new token response is issued and saved successfully, it must replace the old refresh token **atomically**.

## 21. Multiple devices, multiple sessions, and limiting refresh token families

A user may log in on a phone, laptop, and work computer. If the AS uses the same refresh token for every device, a logout or lost device becomes hard to handle without affecting other sessions.

### 21.1. Per-session/device families

A common choice:

```text
user-42
  family-mobile-A:
    client=mobile-app
    device_context=phone-1
    absolute_expiry=...
    idle_deadline=...
  family-web-B:
    client=tasks-web-bff
    session_context=browser-B
    absolute_expiry=...
    idle_deadline=...
  family-web-C:
    client=tasks-web-bff
    session_context=browser-C
    absolute_expiry=...
    idle_deadline=...
```

`device_context` here is application metadata **verified by policy**, not merely a self-asserted Client string treated as trustworthy.

### 21.2. Logout one device or all?

- Single-device logout: revoke the corresponding family, clear that device's local tokens.
- All-device logout: revoke all related families/grants/sessions per policy.
- Lost device: block refreshing the compromised family, evaluate whether already-issued access tokens need cascade revocation.
- For a shared Client used across many devices, do not equate **Client ID** with **one device**.

### 21.3. Limiting the number of active families

The AS can cap the number of sessions/devices, each family having its own absolute and idle deadlines. When the cap is exceeded, confirmation can be required to revoke an old session. This is a **product policy**, not a mandatory OAuth property.

Avoid having a user logging back in on one device accidentally revoke another device's refresh token if the product does not intend that.

## 22. Clock skew, timezones, and wrong time units

Lifetimes are security policies and must be computed consistently.

### 22.1. Use UTC/epoch and server time

The AS should use UTC timestamps or Unix epochs consistently. Timezones are only for user display; changing a phone's timezone must not shift the absolute expiry.

### 22.2. Seconds and milliseconds

```javascript
// Chỉ minh họa chuyển đơn vị; không thay OAuth token validator.
const expiresAtSeconds = 1893456000;
const nowSeconds = Math.floor(Date.now() / 1000);

const expired = nowSeconds >= expiresAtSeconds;
```

`Date.now()` returns milliseconds. Do not compare directly with epoch seconds or confuse Redis `PX` with `EX`.

### 22.3. Multi-node AS clocks

If the AS runs across multiple regions, clock skew or replica lag can cause one node to accept a refresh token another node already considered expired. Time synchronization, choosing a trusted time source for transactions, and bounding leeway per policy are necessary.

A system with a hard absolute deadline should not "add 5 minutes" by default on every node just to avoid time-sync errors.

### 22.4. When deadlines have missing values

If a refresh token record lacks `absolute_expires_at` when required by contract, the AS must treat it as a **data/policy error**, not assume the token lives forever. Similarly, `idle_timeout_seconds` must have a valid configured value; do not infer it from Client-sent parameters.

## 23. Multi-region, backups, and refresh token resurrection bugs

Refresh token rotation has strict consistency requirements because each current token is typically permitted to be consumed only once.

### 23.1. Stale replicas

```text
Region A: RT-A được consume, RT-B là current.
Region B: replica chưa nhận cập nhật, vẫn thấy RT-A current.
Client/attacker: gửi RT-A đến Region B.
```

If Region B only reads a stale replica and issues RT-C, the system can create two successors. **Rotation decisions must not rely solely on eventually-consistent reads** if policy requires one-time use.

Solutions may include:

- Routing a family to an authoritative leader/partition.
- Transactions/CAS on storage guaranteeing the required atomicity.
- Managing monotonically increasing family generation/version.
- Replication, failover, and fencing so stale nodes cannot commit illegitimately.
- Temporarily rejecting when required consistency cannot be achieved, rather than defaulting to active.

### 23.2. Backup restore

If the AS restores a snapshot taken before RT-A was consumed, the snapshot may record RT-A as still active. Mechanisms such as **revocation/consumed logs, epochs, recovery checkpoints**, or invalidating refresh families whose post-restore state cannot be proven are needed.

Do not claim "DB restore succeeded so old refresh tokens are safe" if replay state was lost.

### 23.3. Issuer and tenant partitioning

Refresh tokens must be bound to issuer/Client/tenant per trusted context. Cache keys or token store lookups must not rely purely on a caller-supplied `tenant_id`. If one AS serves multiple tenants, binding and refresh permissions must be verified in the authoritative record and policy.

## 24. Availability and fail-closed when refresh tokens cannot be verified

A system must distinguish:

- **Expired/truly invalid token:** the AS has evidence to reject with the appropriate OAuth error.
- **AS/token store unavailable:** the AS cannot verify the token yet and must not issue a new token by guessing.
- **Client loses connection after AS commits rotation:** outcome may be ambiguous on the Client; handle per retry/idempotency/re-authorization policy, do not re-issue from a consumed token.

### 24.1. Failure modes

| Incident | Safe behavior |
|---|---|
| Refresh token DB unreachable | Do not issue new access tokens without verifying/committing state; return an appropriate service error. |
| Refresh token cache miss while DB is healthy | Read authoritative store; do not treat a miss as an active token. |
| Late rotation message | Check generation/version; do not reverse consumed state. |
| Network timeout after refresh request | Do not retry infinitely with the same refresh token; handle the possibility the AS already committed. |
| Wrong Client credentials | Client authentication error; do not skip authentication just because the refresh token is unexpired. |
| RS introspection outage | RS fails closed if no trusted access token metadata remains; do not assume the refresh token still works. |
| Abnormal clock | Bound discrepancy and alert; do not automatically extend deadlines. |
| Excessive load | Rate limit, backpressure, bounded retries; do not lower verification standards. |

### 24.2. Refresh failures must not be masked by extending access tokens

A dangerous bug is a Client/server modifying `expires_in` or the AS "extending" an old access token whenever the token endpoint fails. If an access token has expired, the RS must reject it per its validation, not based on Client wishes.

Increase availability through HA storage, appropriate replication/consistency, timeouts, circuit breakers, and observability — **not** by reviving expired tokens.

## 25. Case study: multi-device task management app

### 25.1. Context

Illustrative system:

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Web Client: `tasks-web-bff`, using Authorization Code + PKCE.
- Mobile Client: `tasks-mobile`, using Authorization Code + PKCE.
- Access token: opaque, 5-minute TTL, `aud=tasks-api`.
- Refresh token: 30-day absolute family lifetime, 7-day idle timeout.
- Rotation: current token is consumed on successful refresh, AS issues a successor.
- RS introspects access tokens and may cache `active=true` for a short TTL per revocation SLO.

### 25.2. Regularly active user

On 01/01, `tasks-web-bff` is issued RT-A. On 04/01 the Client validly refreshes into RT-B. The AS updates last successful use, shifting the idle deadline from 08/01 to 11/01, while the absolute deadline stays 31/01.

When the Client uses RT-B again on 10/01, the idle deadline shifts to 17/01. The Client can continue refreshing if grant/session/Client policies remain valid and deadlines have not arrived.

### 25.3. Inactive user

After the 10/01 refresh, the user stops using the web Client; no further successful refreshes occur. At 17/01 10:00 UTC, the idle timeout reaches its limit. On 18/01 the Client tries to refresh, but the AS rejects even though the 31/01 absolute deadline has not arrived.

The Client should ask the user to re-authorize/re-authenticate via the appropriate flow, not extend the idle deadline from local storage.

### 25.4. Lost phone and remote logout

The mobile family has a different refresh token than the web family. The user reports a lost phone; the AS revokes the mobile family and can cascade-revoke access tokens per security policy.

The web family does not necessarily have to be revoked if policy only targets one device. However, if there are signs of account compromise, the AS can revoke all families and require re-login.

### 25.5. Stolen token and reuse

An attacker copies RT-B from the web Client. The legitimate Client refreshes RT-B into RT-C. The attacker tries RT-B: the AS recognizes the token is already consumed. If policy enables reuse detection, the AS flags the incident and can revoke the family to cut off both the legitimate Client and the attacker, then require re-authentication.

Do not return details like "user-42's token was used from IP X" to an unauthorized token endpoint caller. Internal telemetry/audit must retain sufficient secure traces for investigation.

### 25.6. State at the Resource Server

An access token newly issued by refresh must still have `aud=tasks-api`, granted scopes, proper lifetime, and active introspection status. Tasks API must not accept refresh tokens as Bearer tokens, and must not allow a Client with `tasks:read` to delete a task requiring `tasks:delete`.

**Case study conclusion:** Refresh token lifetime governs **the ability to keep requesting access tokens**; access token validation at the RS governs **whether the current API request** is permitted.

## 26. Refresh token lifetime test matrix

A good test suite must verify **timestamps, grant/family state, concurrency, and network failures**, not just test one successful refresh.

| Scenario | Condition | Expected result |
|---|---|---|
| Valid refresh | Current token, before absolute/idle, correct Client. | AS issues new token per policy. |
| Exactly at absolute deadline | `now == absolute_expires_at`. | Does not refresh. |
| After absolute deadline | `now > absolute_expires_at`. | Rejected, typically `invalid_grant`. |
| One second before absolute deadline | No other limits violated. | Can refresh per policy; successor does not extend absolute. |
| Idle timeout at exact boundary | `now == last_use + idle_timeout`. | Rejected per deadline comparison. |
| Inactive longer than idle | Family not past absolute but past idle. | Rejected. |
| Successful refresh before idle deadline | Current token, valid. | Updates last successful use, keeps absolute deadline. |
| Failed refresh | Wrong scope/wrong Client. | Does not update idle deadline. |
| Continuous rotation | RT-A → RT-B → RT-C. | Only current token works; family absolute preserved. |
| Reuse of old token | RT-A after RT-B was issued. | Rejected and replay handled per policy. |
| Two concurrent refreshes | Both use RT-A. | Only one atomic consumption succeeds; do not create two independent successors. |
| Timeout after commit | AS created RT-B, Client never received it. | Recovery/re-auth behavior per policy; do not arbitrarily revive RT-A. |
| Revoked refresh token | Family/token revoked. | Does not issue new token. |
| Expired user session | Refresh still before absolute/idle but session policy requires reauth. | Rejected/reauthorized appropriately. |
| Disabled Client | Credential/Client no longer accepted by AS. | Does not issue new token. |
| Wrong Client binding | Token belongs to Client A but Client B sends it. | Rejected, without disclosing sensitive metadata. |
| Wrong sender binding | Missing/invalid DPoP/mTLS proof when required by AS. | Rejected. |
| Scope expansion | Grant only has `tasks:read`, requests `tasks:delete`. | Does not grant permissions exceeding grant. |
| Out-of-scope audience | Requests token for Billing when grant is only for Tasks. | Rejected per resource/scope policy. |
| Client Credentials | Client not issued a refresh token per policy. | Requests access token via Client auth, not refresh. |
| Token response `expires_in=300` | Refresh token 30-day absolute. | `expires_in` reflects access token; do not assume refresh expires in 300 seconds. |
| Seconds/milliseconds timestamp | Converter uses wrong unit. | Test detects and prevents exceeding lifetime. |
| Multiple AS nodes | Rotation across two nodes/regions. | No double-consumption of current token. |
| Authoritative DB outage | Cannot verify/commit rotation. | Does not issue token from stale cache. |
| Redis cache miss | DB still has valid token. | Proper read-through/cache-aside; do not treat miss as expired. |
| Backup restore | Snapshot before rotation/revocation. | Consumed/revoked tokens are not resurrected. |
| Single-device logout | Only that device's family is revoked per policy. | Other families are not unintentionally blocked. |
| Full logout | All related families revoked. | Cannot refresh on old devices. |
| RS access token validation | Access token expired, refresh token unexpired. | RS rejects old token; Client can refresh via AS. |
| RS cache after revoke | AS revoked, RS still has active cache. | Access token blocking delay stays within committed SLO. |
| Safe telemetry | On `invalid_grant`/reuse/expiry. | Logs reason code without leaking raw token or Client secret. |

### 26.1. Testing with a fake clock

Instead of waiting 30 days, tests should use a simulated clock on the AS to check:

```text
family_created_at = T0
absolute_deadline = T0 + 30 days
idle_deadline     = T0 + 7 days

assert refresh(T0 + 6 days) succeeds if other checks pass
assert family.absolute_deadline remains T0 + 30 days
assert refresh(exactly idle_deadline) fails without another use
assert refresh(exactly absolute_deadline) fails
```

Tests must note that **after a successful refresh the idle deadline has changed**, so each assertion must use fresh state or set up separate families per scenario to avoid faulty tests.

### 26.2. Security and distributed consistency testing

- Two requests using the same refresh token sent in parallel to **two different AS nodes**.
- After the AS commits consumed, stale caches/replicas must not generate a new successor.
- Reuse detection must not be bypassed by retry storms or failovers.
- Backup restores preserve consumed/revocation history or force tokens with unknown state to be rejected.
- Logout/revocation is reflected across all token families and RSs as committed.

## 27. Observability: measuring token lifespan and refresh incidents

Useful metrics on the AS side:

| Category | Metric/measurement | Meaning |
|---|---|---|
| Token lifetime | Distribution of issued absolute lifetimes by Client type/risk tier. | Detects overly broad policies. |
| Idle expiry | Number of families expiring from inactivity. | Evaluates UX/offline usage. |
| Absolute expiry | Refresh failures due to absolute deadline. | Evaluates reauthorization demand. |
| Rotation | Success/failure per Client, commit errors, and concurrency conflicts. | Detects races/state-storage bugs. |
| Replay | Confirmed reuse events and revoked families. | Detects compromised tokens or Client bugs. |
| Client auth | `invalid_client` by authentication method. | Separates credential rotation from refresh expiry. |
| Token endpoint | `invalid_grant`, `invalid_scope`, `429`, `5xx`, p95/p99 latency. | Separates user errors from infrastructure issues. |
| Retention | Expired tokens/families awaiting cleanup. | Prevents unbounded accumulation of sensitive data. |
| Revocation | From AS revoke until refresh fails and RS stops accepting access tokens. | Measures true end-to-end impact. |
| Reliability | DB/cache failures, replication lag, stale state detection. | Protects expiration/rotation conclusions. |

**Do not log** raw refresh tokens, access tokens, client secrets, JWT assertions, private keys, or full HTTP `Authorization` headers. Audit reason codes should be protected and not disclose unauthorized subject/Client details.

A dashboard showing only "99.9% refresh success rate" does not prove security; you must measure **rotation double-consumption, post-deadline token usage, and revocation lag**.

## 28. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "`expires_in` is the refresh token lifetime." | Per RFC 6749, it is **access token lifetime**; refresh expiry requires separate policy/metadata. |
| "Refresh tokens never expire." | ASs can and should apply policy limits, including absolute/idle, session, and revocation. |
| "Refreshing daily guarantees never having to log in again." | Idle windows may slide, but absolute/session limits still end refresh capability. |
| "Rotation creates a new RT so it resets the 30-day absolute timer." | It must not exceed the pre-established family deadline. |
| "Access token expired means refresh token also expired." | Both types have separate lifecycles. |
| "Refresh token expiry invalidates all issued access tokens immediately." | Depends on cascade/grant policy; RS caches may delay impact. |
| "Having a `client_id` is enough for a Client to refresh." | Confidential Clients must authenticate when policy requires; refresh tokens must be bound to the right Client. |
| "PKCE is enough to protect a leaked refresh token." | PKCE protects the authorization code; refreshing needs rotation or sender constraints and secure storage. |
| "Reusing RT-A after rotation is just a normal retry." | It may be a replay; AS must have a handling policy and not return the successor by default. |
| "Cache shows RT-A active, so allow refresh." | Rotation requires an atomic authoritative state transition. |
| "When AS DB fails, issue tokens because cache records are still alive." | Do not issue if state/grant/rotation cannot be proven as required. |
| "Changing the phone's timezone extends the refresh token." | AS uses trusted UTC/server clock. |
| "Deleting a token from the Client revokes it at the AS." | Local deletion does not invalidate stolen copies; revocation/expiry per policy is required. |
| "A refresh token can call APIs as a Bearer access token." | RS only accepts access tokens of the proper type/profile/audience. |
| "Client Credentials must always have a refresh token." | Typically a new access token can be requested via Client auth; AS should generally not issue refresh tokens for this grant. |
| "`invalid_grant` always means the refresh token expired." | It can be revoked, reused, wrong Client binding, invalid grant, or other conditions. |

## 29. Self-check questions

**1.** A Client receives a token response with `expires_in=300` and a refresh token. Can it conclude the refresh token expires in 5 minutes?  
**Answer:** No. `expires_in` describes the access token lifetime; refresh token lifetime is set by the AS and may not be returned in a common standard field.

**2.** The AS sets 30-day absolute and 7-day idle. The Client successfully refreshes after 3 days. What changes?  
**Answer:** The idle deadline can slide based on the successful use; the family's absolute deadline remains fixed if pre-established.

**3.** A family has 1 day left before its absolute deadline. The Client refreshes successfully and the AS issues a successor token. Does the new token automatically live another 30 days?  
**Answer:** Not automatically. Rotation must not extend beyond the pre-established deadline unless there is a new grant/authorization per policy.

**4.** A Client does not refresh for 8 days, idle timeout is 7 days, while 20 days remain on the absolute deadline. What should the AS do?  
**Answer:** Reject the refresh due to idle timeout if policy measures activity by successful refreshes and no other valid event occurred.

**5.** Two concurrent requests use RT-A to exchange tokens. Both read `active=true` in Redis cache. May two successor tokens be issued?  
**Answer:** No. Atomic authoritative transitions/compare-and-swap must be used so only one consumption succeeds.

**6.** The AS commits RT-A → RT-B, but the RT-B response is lost. The Client still has RT-A and retries. Is the retry guaranteed to be accepted?  
**Answer:** No. The AS may treat RT-A as consumed/replayed. Ambiguity must be handled via policy/recovery/reauthorization; do not arbitrarily relax reuse detection.

**7.** The refresh token still has absolute/idle lifetime remaining, but the Client is disabled. Should new tokens continue to be issued?  
**Answer:** No if AS policy disallows that Client/grant. Unexpired time does not override revocation/Client policy.

**8.** If a public SPA uses PKCE, can it keep a non-rotating Bearer refresh token indefinitely?  
**Answer:** No. PKCE does not replace refresh token protection; if an AS issues them to public Clients, it must follow security BCP on rotation or sender-constrained tokens.

**9.** User logs out, Client deletes the local refresh token. Does a previously stolen copy of the token automatically lose validity?  
**Answer:** No. AS revocation or waiting for expiry/policy is required; local deletion does not affect copies.

**10.** The refresh token has expired, but the current access token is still valid. Must the RS reject the access token immediately?  
**Answer:** Not necessarily, depending on AS/grant cascade policy. The RS verifies the access token according to the access token's state, audience, scope, expiration, and revocation.

**11.** The AS authoritative store is unavailable, while cache reports the refresh token as `active=true`. Can a new access token be issued?  
**Answer:** No if rotation/grant state cannot be safely verified and committed. Fail closed and report an appropriate service error.

**12.** At exactly `absolute_expires_at`, is the refresh token still accepted?  
**Answer:** No under the model where `now >= deadline` is expired. Time boundaries and clock sync must be tested.

## 30. Standard references and related specs

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant (`6), token response (`5.1), Client binding, scope, and token endpoint error codes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how RSs use access tokens; refresh tokens are not Bearer access tokens for APIs.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and impact on related tokens/grants.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting the authorization code grant; PKCE does not replace refresh token rotation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque **access tokens** via `active` and metadata; RS must check scope/audience/expiration.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication and token binding when using mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and proof-of-possession per profile.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding tokens to target resources/audiences when requesting tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): rotation/sender constraint for public Clients, refresh token lifetime/idle expiry, and replay-reduction practices.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): distinguishing JWT access token claims/lifetimes from refresh tokens in the AS.

**Conclusion:** **Refresh token lifetime** is a policy enforced by the Authorization Server to bound **the ability to re-issue access tokens**, not an extension of `expires_in`. Secure designs combine **absolute deadlines**, **idle timeouts**, **Client/grant/session binding**, **rotation or sender constraints**, **reuse detection**, **revocation**, and **atomic state transitions**. Successful refreshes can renew the **idle deadline** but do not automatically erase the pre-established **absolute deadline**. When the AS cannot verify state, it must not issue tokens by guessing; and when the Client receives a new access token, the Resource Server must still verify **active, audience, scope, expiration, and resource permissions** as usual.
