# Session Management

> **Chapter:** Authorization Server  
> **Topic:** Session Management  
> **Scope:** OAuth 2.0, opaque access tokens, Authorization Server (AS), Resource Server (RS), and Token Introspection mechanism.  
> **Objective:** Consistently design the lifecycle of login sessions, token issuance rights, refresh tokens, and revocation; understand the impact of logout, caching, network failures, and multiple devices on authentication decisions.

## 1. What does "session" mean in an OAuth 2.0 system?

Someone logs in on a browser, receives an access token, calls an API, and clicks **Logout**. It sounds as though everything belongs to "one session", yet in practice there are multiple entities with **different lifetimes, storage locations, and revocation mechanisms**. Failing to distinguish them leads to bugs such as a user logging out while the access token can still call APIs, or a browser cookie expiring while a mobile app's refresh token remains valid.

| Concept | Where does it exist? | Purpose | When expired/revoked |
| --- | --- | --- | --- |
| **AS login session** | Browser holds session cookie; AS keeps state or validates cookie via secure mechanism | Records that the user authenticated with the AS for subsequent interactions, e.g., Single Sign-On (SSO) | User may have to re-authenticate with the AS; already-issued tokens are **not automatically** revoked |
| **Application session** | Separate cookie/session of the application or BFF | Maintains logged-in state within the application itself | App stops recognizing the session; AS login session and OAuth tokens may still remain |
| **Authorization grant** | AS stores permissions granted by resource owner/client under a grant mechanism | Determines which tokens, scopes, and resources the client may receive | AS can block further token issuance and revoke related tokens per policy |
| **Access token** | Client holds token; AS manages state if it is a reference token | Allows client to present token to RS within granted scope | RS rejects when token is no longer valid or has wrong audience/scope |
| **Refresh token / token family** | Client keeps secret; AS manages state, rotation/binding | Requests new access tokens without repeating the full authorization flow | Cannot request new access tokens once refresh token/grant is invalidated |
| **Permission state at RS** | Business database/ACL/tenant/roles | Checks whether operations on a specific resource are permitted | RS rejects operation even if access token is still `active: true` |

**OAuth 2.0 does not prescribe a universal login session model or a universal logout endpoint.** An Authorization Server can organize login sessions to serve user-involved grants, while OpenID Connect (OIDC) provides additional concepts and specifications for login/logout. Therefore, when saying "revoke session", you must specify **which session**, **which tokens**, **which device**, and the **desired revocation synchronization level**.

For `client_credentials`, an access token may represent only a service client and **have no user session**. Do not design every access token to require linking with `login_session_id`.

## 2. Relationships to model

Suppose a user opens two browsers and a mobile app. The Authorization Server can manage logical relationships:

```mermaid
flowchart TD
    U[Người dùng customer-42]
    S1[AS login session: browser A]
    S2[AS login session: browser B]
    G1[OAuth grant: web client]
    G2[OAuth grant: mobile client]
    RT1[Refresh token family: web]
    RT2[Refresh token family: mobile]
    T1[Opaque access token 1]
    T2[Opaque access token 2]
    T3[Opaque access token 3]
    RS[Orders Resource Server]
    U --> S1
    U --> S2
    S1 -. xác thực khi cấp quyền .-> G1
    S2 -. có thể xác thực thêm .-> G1
    U --> G2
    G1 --> RT1
    G2 --> RT2
    RT1 --> T1
    RT1 --> T2
    RT2 --> T3
    T1 --> RS
    T2 --> RS
    T3 --> RS
```

The diagram is a **design example**, not a mandatory OAuth relationship: a grant can outlive a browser session, one user can have multiple grants, and one grant can issue multiple successive access tokens. Any link between a grant and a login session must be designed explicitly.

Each entity can be represented by an **internal** identifier distinct from the secret held by the client:

```text
user_id            = customer-42
as_login_session   = session-870
app_session        = app-session-550
oauth_grant_id     = grant-610
refresh_family_id  = family-044
access_token_id    = token-913
opaque_token       = <random-secret-known-to-client>
```

Do not use sequential `session_id`, `grant_id`, or `token_id` as bearer tokens. Internal identifiers support correlation and auditing; bearer tokens/cookies are secrets needing separate protection.

## 3. Creating and maintaining login sessions at the Authorization Server

An Authorization Server supporting interactive **authorization code** flows usually needs to know whether a user has already authenticated with the AS to decide if a re-login screen is needed when a client requests authorization. Typical process:

1. Client redirects the browser to the AS authorization endpoint with a protected authorization request (`state`, PKCE, valid redirect URI, and other requirements per configuration).
2. AS determines whether the browser currently has a valid **AS login session**. If not, AS authenticates the user via configured methods, potentially including MFA.
3. AS creates or rotates the session identifier, recording authentication timestamp, authentication level, last activity timestamp, and security bindings.
4. AS issues the session cookie over HTTPS with appropriate protection attributes.
5. After handling consent/authorization policy, AS creates an authorization code; client exchanges the code for tokens at the token endpoint per OAuth rules.
6. Subsequent interactions can leverage the AS login session, though the AS still must check whether the current request requires re-authentication or higher assurance.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant C as OAuth Client
    participant AS as Authorization Server
    participant SS as Session Store
    B->>C: Mở chức năng cần đăng nhập
    C-->>B: Redirect tới AS /authorize
    B->>AS: GET /authorize + AS cookie nếu có
    AS->>SS: Xác minh AS login session
    alt Chưa có session hợp lệ
        AS-->>B: Màn hình xác thực
        B->>AS: Người dùng xác thực và MFA khi cần
        AS->>SS: Tạo/luân chuyển session
        AS-->>B: Set-Cookie session an toàn
    end
    AS->>AS: Kiểm grant, client, consent, PKCE
    AS-->>B: Redirect authorization code
    B->>C: Chuyển code + state
    C->>AS: POST /token + code verifier
    AS-->>C: Opaque access token và có thể refresh token
```

AS cookies and OAuth tokens serve two different communication directions: cookies are sent by the browser to the **AS**, whereas access tokens are sent by the client to the **RS**. Avoid treating an AS cookie as an access token and forwarding it directly to business APIs.

### Cookie attributes and session protection

When using session cookies at the AS, configuration should consider:

- `Secure`: transmit only over HTTPS; apply HSTS and proper TLS standards.
- `HttpOnly`: prevent JavaScript from reading cookies directly, reducing some consequences of XSS.
- `SameSite=Lax` or `Strict` when compatible with redirect flows; use `SameSite=None; Secure` only for controlled cross-site needs.
- Narrowest appropriate `Path`, `Domain`; consider the `__Host-` cookie prefix when the model allows.
- Random, unpredictable session identifiers; rotate upon login, elevation of authentication level, or privilege changes to reduce **session fixation** risk.
- CSRF controls for sensitive actions like logout, consent, and settings changes; `SameSite` is not the sole replacement for CSRF protection.
- Idle and absolute lifetimes, re-authentication policies, device limits, and anomalous session notifications.

Even `HttpOnly` does not eliminate all XSS risks: malicious code on the same origin can send requests to which the browser automatically attaches cookies. Combine XSS prevention, CSRF protection, origin controls, re-authentication for sensitive actions, and monitoring.

## 4. Session state storage models

The Authorization Server needs a consistent way to store and check sessions. An illustrative logical schema (not mandated by OAuth):

| Attribute | Example | Meaning |
| --- | --- | --- |
| `session_id` | `session-870` | Internal identifier for the session |
| `session_lookup_hash` | HMAC of session cookie | Lookup without storing raw session secrets |
| `subject_id` | `customer-42` | Authenticated subject |
| `created_at` | UTC timestamp | Timestamp when session was created |
| `authenticated_at` | UTC timestamp | Timestamp of latest authentication meeting required level |
| `last_activity_at` | UTC timestamp | Timestamp of meaningful activity per policy |
| `idle_expires_at` | UTC timestamp | Expiration due to inactivity |
| `absolute_expires_at` | UTC timestamp | Absolute expiry regardless of activity |
| `revoked_at` | `null` or timestamp | Timestamp when session was invalidated |
| `auth_methods` / `assurance` | `pwd + mfa` | Authentication methods/level for step-up assurance |
| `device_label` | `Laptop` | Display info, never trusted as a standalone security identifier |
| `session_version` | `6` | Supports rejecting stale states or concurrency control |

Device info, IP address, location, and user-agent, if collected, must be limited to fraud-prevention needs, leak reduction, and privacy policy compliance. Do not rely **solely** on IP or user-agent to prove a session is valid: users switch networks, and header values can be spoofed.

A session can have the following logical states:

```mermaid
stateDiagram-v2
    [*] --> Unauthenticated
    Unauthenticated --> Active: Xác thực thành công
    Active --> Active: Hoạt động hợp lệ và cập nhật idle deadline
    Active --> ReauthenticationRequired: Yêu cầu xác thực lại / step-up
    ReauthenticationRequired --> Active: Xác thực lại thành công
    Active --> Expired: Quá idle hoặc absolute deadline
    Active --> Revoked: Đăng xuất / khóa phiên / chính sách
    ReauthenticationRequired --> Revoked: Vô hiệu hóa
    Expired --> [*]
    Revoked --> [*]
```

This model serves the **AS login session**; do not equate the `Active` state of a session with the `active` field of **access token introspection**. The two states may be linked by policy, yet are not required to be identical.

### Storing sessions in a database or in cookies?

Two common groups of approaches are:

- **Server-side session:** cookie contains a random secret; AS looks up the session record. Revocation is straightforward due to centralized state, though dependent on session store and cache.
- **Cryptographically protected self-contained session:** cookie contains signed or encrypted data; AS can verify partially locally. Early revocation still requires a denylist, session version, or an additional state source.

Whichever approach is chosen, **session lifetimes, key rotation, anti-replay, and revocation consistency** still must be addressed. Do not put sensitive information into a signed-only cookie, because signatures protect integrity rather than encrypting data.

## 5. Idle timeout, absolute timeout, and access token lifetime

In session management, at least three milestones must be designed separately:

- **Idle timeout:** the AS session ceases to be valid after a period without AS-recognized activity; e.g., 15 minutes without interaction. Not every request to an RS must update `last_activity_at` of the AS session.
- **Absolute timeout:** the timestamp when the AS session definitely expires, even if the user is continuously active; e.g., 8 hours from login or re-authentication timestamp per policy.
- **Access token expiry:** `exp` of the issued token, e.g., after 10 minutes. Token lifespan is independent of cookie lifespan unless the AS explicitly binds them.

An example:

```text
08:00  Người dùng xác thực tại AS.
       AS session absolute expiry = 16:00.
       AS session idle expiry     = 08:15.

08:03  Client nhận opaque access token (hết hạn 08:13).

08:10  Client gọi Orders API.
       RS introspect token -> active=true.
       Không mặc nhiên cập nhật idle timer của AS session.

08:15  AS session hết hạn do không có tương tác AS.
       Access token đã hết hạn từ 08:13.
       Refresh grant có thể còn hoặc đã bị chặn tùy chính sách.

16:00  Mốc hết hạn tuyệt đối, kể cả session đã được gia hạn nhàn rỗi.
```

Minutes/hours are **design examples**, not universal OAuth rules. High-risk products may require shorter lifetimes and immediate re-authentication before sensitive operations.

### Extending a session differs from extending a token

When a user has valid activity, the AS can extend the idle deadline per policy. That **does not mean** the AS extends `exp` of an already-issued access token. The client must receive a new access token via a permitted OAuth flow; never modify an opaque token string or attach a new expiry.

Conversely, a refresh token can allow a client to request a new access token **after the login session at the AS has expired**, if the grant/refresh token policy permits. If the product requires stopping new token issuance once the AS session expires, the AS must add that binding check to the refresh flow; do not assume OAuth provides it out of the box.

## 6. Logout: scope must be defined accurately

A **Logout** button can carry multiple meanings. Before implementing, the design should explicitly state whether the user wants:

1. **Log out of the current application:** invalidate the application's app session/cookie. May leave the AS SSO session, access tokens, or refresh tokens elsewhere unaffected.
2. **Log out of the Authorization Server:** invalidate that browser's AS login session. Already-issued access tokens do not implicitly lose validity.
3. **Log out of the current device:** revoke the session and refresh grants/token families tied to that device per AS-managed links; optionally also revoke access tokens per policy.
4. **Log out of all devices:** invalidate all sessions/grants/tokens within the defined account scope and synchronize to RSs within the permitted time limit.

**There is no single standard OAuth 2.0 logout endpoint shared across all products.** If the system uses OpenID Connect, corresponding logout specifications such as **RP-Initiated Logout**, **Front-Channel Logout**, and **Back-Channel Logout** can be applied when supported by the parties. These logout notifications primarily concern login/SSO sessions; **they are not by default equivalent to revoking all OAuth access tokens**. To revoke tokens, explicit policies and revocation steps are required.

### Example of logging out one device

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as Web App / BFF
    participant AS as Authorization Server
    participant DB as Session / Grant Store
    participant R as Orders Resource Server
    U->>C: Đăng xuất thiết bị này
    C->>C: Vô hiệu ứng dụng session và xóa cookie phù hợp
    C->>AS: Yêu cầu thu hồi grant/refresh token (nếu được phép)
    AS->>DB: Đánh dấu refresh family/grant bị thu hồi
    AS->>DB: Vô hiệu access token liên quan nếu chính sách yêu cầu
    AS-->>C: Kết quả yêu cầu thu hồi
    C-->>U: Giao diện đăng xuất
    R->>AS: Introspect lần tiếp theo
    AS-->>R: active=false nếu access token đã bị thu hồi
```

The diagram illustrates a policy of actively **invalidating related access tokens**. If only the app cookie or AS session is deleted without a corresponding revocation step, the RS may continue accepting opaque access tokens until `exp`.

**RFC 7009** defines the token revocation endpoint and notes that revoking a refresh token may also revoke access tokens belonging to the same grant depending on AS policy/capability; do not assume every AS will immediately revoke all related tokens. Verify actual behavior through testing.

### Beware of CSRF and forged logout

Logout actions, especially logging out all devices, can cause major disruption. Requests modifying login/consent state should have appropriate CSRF protection and authentication. Never let an unchecked GET link perform broad revocation.

## 7. Refresh tokens and long-lived sessions

The AS often uses **refresh tokens** to let clients obtain new access tokens without requiring user interaction each time an access token expires. From a security standpoint, a refresh token is a **sensitive and longer-lived** credential than an access token; the AS must manage its lifecycle separately, without using the same expiry and default storage location.

Several typical policies:

| Policy | Mechanism | Benefits / trade-offs |
| --- | --- | --- |
| **Refresh token rotation** | Upon successful refresh, issue a new refresh token and invalidate the old token in the same family | Detects potential replay when an old token reappears; requires concurrency handling and state storage |
| **Sender-constrained refresh token** | Bind token to client's key/certificate via an appropriate mechanism | Limits use of stolen refresh tokens without the corresponding key |
| **Idle expiry** | Refresh family becomes invalid when unused for a predefined interval | Limits rarely used credentials lingering |
| **Absolute expiry** | Do not extend past total limit since initial issuance | Prevents infinitely long sessions |
| **Per-device grant/family** | Each installation/device has its own refresh family | Allows logging out one device without affecting all others |
| **Risk-triggered revocation** | Lock family/grant upon anomalous behavior or suspected compromise | Limits replay, though may require user to re-login |

Per modern OAuth security recommendations, refresh tokens for **public clients** require appropriate replay detection, typically **rotation or sender constraints**. When implementing rotation, handle concurrency: two nearly simultaneous refresh requests must not cause both to spawn two independent live token branches.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant F as Refresh Family Store
    C->>AS: POST /token refresh_token=R1
    AS->>F: Giao dịch: kiểm R1 còn là current
    F-->>AS: Hợp lệ, khóa/đánh dấu R1 đã sử dụng
    AS->>F: Lưu R2 current + access token metadata
    AS-->>C: Access token A2 + refresh token R2
    C->>AS: Gửi lại R1 cũ (phát lại/race)
    AS->>F: R1 đã được dùng
    AS->>F: Áp dụng chính sách phát hiện reuse/thu hồi family
    AS-->>C: Từ chối hoặc xử lý theo chính sách an toàn
```

It cannot be concluded that every reuse of `R1` is definitely an attack: flaky networks or retries can produce a similar situation. Still, the AS needs consistent rules, detection/response mechanisms, and must never let an old token keep cloning refresh families. Do not log raw refresh tokens for investigation.

## 8. Linking session state to opaque access tokens

**Opaque tokens enable centralized AS state checks, yet do not by themselves dictate that access tokens depend on the AS login session.** There are two fundamental policies:

**Policy A – token independent after issuance.** When the AS login session expires or is deleted, the access token can still be `active: true` until `exp` or until the token/grant is separately revoked. Suitable when clients continue background work or grants must outlive browser interaction.

**Policy B – token depends on session/grant state.** The AS stores a `token -> grant -> session` link or equivalent state version; introspection reports `active: true` only while all related conditions remain valid. Logout or locking a grant can invalidate tokens on fresh lookups. Explain this clearly to clients because they may lose tokens before `exp`.

| Event | Policy A | Policy B |
| --- | --- | --- |
| AS cookie expires due to idle | Issued tokens can remain active | May become inactive if policy binds token to session |
| User logs out of SSO | Separate token/grant revocation needed to block APIs | Policy can automatically mark access token inactive |
| Refresh token family revoked | Blocks refresh, while old access token depends on policy | May become inactive if introspection checks family/grant |
| AS session store unavailable | Introspection may still proceed if session-independent | Lacks data to verify session conditions, must fail closed |

Do not automatically tie **client credentials** or machine-to-machine integrations to an AS login session. Tokens not representing end users should be checked against their own client/grant policies.

### Pseudocode for session verification at the Authorization Server

Example assuming the system applies **Policy B** to interactive user access tokens, while allowing client credentials independently. This function illustrates domain logic, not a full HTTP server:

```javascript
async function introspectReferenceToken(rawToken, authenticatedRs) {
  // authenticateResourceServer() chạy trước hàm này.
  const lookup = hmacTokenLookup(rawToken);
  const token = await tokenStore.findByLookup(lookup);
  if (!token) return { active: false };

  const now = Math.floor(Date.now() / 1000);
  if (token.revokedAt || now >= token.expiresAt) {
    return { active: false };
  }
  if (token.notBefore != null && now < token.notBefore) {
    return { active: false };
  }

  // Tra cứu nguồn trạng thái đáng tin cậy.
  const grant = await grantStore.get(token.grantId);
  if (!grant || grant.revokedAt) return { active: false };

  if (token.requiresLiveAsSession) {
    const session = await sessionStore.get(token.asSessionId);
    if (
      !session ||
      session.revokedAt ||
      now >= session.idleExpiresAt ||
      now >= session.absoluteExpiresAt
    ) {
      return { active: false };
    }
  }

  // Giới hạn thông tin AS tiết lộ cho từng RS.
  if (!mayIntrospect(authenticatedRs, token.audiences)) {
    return { active: false };
  }

  return {
    active: true,
    client_id: token.clientId,
    sub: token.subjectId ?? undefined,
    scope: token.scopes.join(" "),
    aud: token.audiences,
    iss: "https://auth.example.com",
    exp: token.expiresAt,
  };
}
```

**Essential operational condition:** `tokenStore`, `grantStore`, or `sessionStore` timeouts/errors must raise an **infrastructure error**, never silently turning into `active: true`. Nor should the AS report `active: false` merely due to a network error if the RS needs to distinguish system outages from genuinely invalid tokens. Introspection callers must be authenticated, responses schema-valid, endpoints protected over HTTPS, and timeouts bounded.

According to [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html), `active` is a required field; metadata such as `sub`, `scope`, `aud`, `exp`, and `iss` are optional per the standard. In this example the AS commits to returning the required claims for the RS to validate tokens, and the RS **must still check audience, scope, issuer, lifetime, and business permissions itself**; `active: true` is not an "allow all APIs" decision.

## 9. Multi-device logout and bulk revocation

An account may hold browser sessions, an iOS app, an Android app, and various refresh families. Effective session management should let users or admins view and control:

- **Session/device list:** login time, recent activity, device label, current status; displayed details must be limited and never expose tokens.
- **Log out this session:** invalidate only the specified session/grant/family.
- **Log out other devices:** accurately identify related sessions/grants and revoke those credentials.
- **Log out all devices:** have a scalable mechanism to revoke numerous sessions/grants and tokens, avoiding huge synchronous scans inside a user request.
- **Password change / suspected compromise:** policy may require re-authentication, MFA step-up, and revoking appropriate sessions.

### How to implement bulk revocation

One option is marking `revoked_at` on every related session/grant/token. Another is using a **user state version**:

```text
user.auth_version = 7
token.auth_version_at_issue = 7

Khi thu hồi toàn bộ phiên:
  user.auth_version = 8

Introspection:
  token.auth_version_at_issue != user.auth_version
  => inactive (nếu policy áp dụng cho loại token đó)
```

Versioning here is an **optional implementation pattern**, not a standard OAuth claim. Atomic updates, caching, read consistency, and different grant types must be handled. In particular, incrementing a version does not automatically notify RSs currently caching `active: true`; TTL caps or invalidation are still required.

To prevent errors when users have multiple tabs/devices open, revocation operations must accurately identify targets and be idempotent. A repeated logout request must never resurrect an already-revoked session. The AS should not restore old tokens; when permissions are needed again, new tokens must be issued via valid flows.

## 10. Caching and freshness of session revocation decisions

The same opaque access token can be used multiple times. The RS often caches introspection responses to reduce AS calls. Thus, **session revocation at the AS is not necessarily seen immediately by the RS**.

```text
09:00:00  RS introspect token A -> active=true, cache 30 giây.
09:00:04  AS nhận lệnh đăng xuất và thu hồi grant của A.
09:00:05  RS vẫn có thể dùng cache -> chấp nhận A.
09:00:30  Cache hết hạn, RS introspect lại -> active=false.
```

This scenario assumes policy binds token A to the revoked grant. If logout only deletes the app cookie without revoking the grant, token A can remain active even after the cache expires.

An illustrative TTL formula, when the AS provides `exp`:

```text
ttl = max(0, min(max_cache_ttl, exp - now - safety_margin))
```

For fast revocation, consider all layers simultaneously:

| Location holding state/copy | Risk | Approach |
| --- | --- | --- |
| **AS session store** | Session revoked yet replica reads stale copy | Appropriate consistency, monitor replication lag |
| **Grant/refresh family store** | An AS replica has not seen locked grant | Transactions, sync events, and latency bounds |
| **AS internal cache** | AS still considers session or grant active | Invalidation by session/grant/version |
| **RS introspection cache** | RS keeps using stale `active: true` | Short TTL, invalidation, expiry check on every request |
| **API Gateway / sidecar** | Cache or delegated auth not yet updated | Manage TTL/invalidations at every token-checking point |
| **RS ACL/tenant cache** | Object permissions changed while token stays valid | Separate object authorization checks from token checks |

A system requiring "log out all devices takes effect within 10 seconds" must measure **the time from when the AS confirms revocation until all relevant RSs reject the token**, including when replicas lag or invalidation events arrive late. Do not claim a 10-second SLA merely because the database updates within 10 seconds.

### Introspection caching must distinguish context

If there are multiple issuers, audiences, or introspection permission levels, cache keys must distinguish exact context, e.g., token HMAC + issuer + RS identifier. Do not put raw bearer tokens into logs or metric labels. When cache is unexpired, the RS still checks `exp` and business permissions on the current request. Never continue serving from a cache entry past its TTL merely because the AS failed.

## 11. Failure handling in session management

The AS is often shared infrastructure across many services. The session store, grant store, and token store can become single points of failure without redundancy design.

| Scenario | Appropriate behavior |
| --- | --- |
| AS login session expired | Prompt interactively for re-authentication; affects tokens/grants only if policy specifies |
| Refresh token already revoked | Reject issuing new tokens; decide invalidation of old access tokens per revocation scope |
| Introspection returns `{"active": false}` | RS rejects token, typically `401 invalid_token` |
| Introspection returns `401` due to bad RS credentials | RS treats as service-to-service auth failure; fail closed, typically returning `503` to client |
| AS cannot read session/grant store | Do not fabricate valid token results when unverified; return appropriate infrastructure error |
| Network error when RS introspects | RS uses only **still-valid** cache if policy permits; do not fail open |
| Concurrent logout and refresh commands | Use transactions, versioning/CAS, or sync mechanisms ensuring old credentials are not reactivated |
| Replica has not received revocation event | Monitor lag, configure strong consistency for sensitive operations, enforce bounded propagation time |

If an RS requires an active session yet the session data itself cannot be read, the safe handling is **not allowing the request without verification evidence**. The system can return a transient error to the client to distinguish infrastructure outages from invalid user tokens.

### Operational metrics and monitoring

Useful indicators include:

- Number of active sessions, expired/revoked sessions, and re-login rate.
- Rates of login errors, MFA failures, refresh errors, refresh token reuse, and unusual revocations.
- Response times of `/authorize`, `/token`, `/introspect`, and `/revoke`.
- Introspection cache hit rates and timeouts by RS.
- Time from when a revocation command is recorded until tokens are rejected at RSs; measure p95/p99 and worst-case against operational targets.
- Authentication failure rates from RSs or clients; watch for session/token probing signals.

Use correlation IDs and protected internal identifiers for auditing. Do not log session cookies, access tokens, refresh tokens, or passwords. Limit log/metadata retention per security and privacy policies.

## 12. Key security risks

| Risk | Example | Mitigation |
| --- | --- | --- |
| **Session fixation** | Attacker forces browser to use a pre-known session identifier | Rotate ID after authentication, reject client-supplied IDs |
| **Session cookie theft** | XSS, malware, unprotected network | HTTPS, `Secure`, `HttpOnly`, XSS defense, session expiry, and anomaly checks |
| **CSRF** | Browser holding cookie automatically sends dangerous logout/consent requests | CSRF tokens/origin checks and appropriate SameSite |
| **Bearer access token theft** | Token placed in URL or logs | Never log tokens, never send in query string, TLS, and sender constraints when needed |
| **Refresh token leakage** | Device or browser stores secret improperly | Refresh rotation or sender constraint, secure storage, reuse detection |
| **Delayed revocation** | AS revokes while RS caches `active: true` | Low TTL, invalidation, lag testing, absolute expiry |
| **Wrong logout scope** | Logging out one browser breaks all devices | Clear session/grant/family links, transparent policy |
| **Fail open** | Introspection timeout still treats token as valid | Reject without evidence, use only unexpired cache if permitted |
| **Erroneous privilege escalation** | RS trusts token roles/scopes while ignoring latest owner/tenant permissions | RS checks audience, scope, ACLs, and business policy |
| **Introspection abuse** | Unauthorized party guesses tokens to query info | Authenticate RS, authorize, rate limit, minimal responses |

When using sender-constrained tokens like **DPoP** or **mTLS**, verify key/certificate proof of possession per the corresponding mechanism at the RS. An introspection response of `active: true` alone is not enough to confirm a valid sender.

## 13. Architectural example: single-device and all-device logout

Suppose account `customer-42` has three sessions:

| Device | AS session | OAuth grant | Refresh family | Access token |
| --- | --- | --- | --- | --- |
| Laptop browser | `S-A` | `G-A` | `F-A` | `AT-A` |
| Tablet browser | `S-B` | `G-B` | `F-B` | `AT-B` |
| Mobile app | Does not necessarily have current AS cookie | `G-C` | `F-C` | `AT-C` |

Assume the system policy is: **device logout revokes the grant/refresh family and all active opaque access tokens tied to that grant**.

**Scenario A – Laptop logout:** AS revokes `S-A` (if present), `G-A`, `F-A`, `AT-A`. `S-B`, `G-B`, `F-B`, `G-C`, `F-C`, and other tokens remain active per policy. RS rejects `AT-A` upon receiving new state; update time depends on caching and synchronization.

**Scenario B – Log out all devices:** AS increments the account's `auth_version` or marks all sessions/grants/families scoped to the account as revoked. Related opaque access tokens become inactive per the introspection contract. If RSs still cache old results, invalidation or TTL limits matching targets are needed.

**Scenario C – Browser cookie expires:** only the browser's AS login session may expire. The mobile refresh family remains permitted to operate if policy does not force it to depend on that cookie. The browser may have to sign in again when interacting with the AS, even if previously issued access tokens are unexpired.

**Scenario D – Account locked due to suspected compromise:** AS can invalidate all related grants and sessions, require re-authentication, and raise assurance levels. Independent service tokens belonging to the same organization may need separate handling; do not assume all tokens sharing a `sub` follow the same policy.

These scenarios should be turned into integration tests, especially overlapping logouts, concurrent refreshes, tokens revoked while RS caches, AS network partitions, and clock skew across nodes.

## 14. Design and testing checklist

### Model and policy

- [ ] Describe separate lifecycles for AS login session, application session, authorization grant, refresh family, and access token.
- [ ] Identify which sessions need session cookies; do not force client credentials into user sessions.
- [ ] Explicitly define logout from app, logout from AS, single-device logout, and all-device logout.
- [ ] Specify whether access tokens are invalidated when session/grant expires; publish contract to clients and RSs.
- [ ] Define idle/absolute timeouts, re-authentication, and multi-device management.

### Tokens, storage, and security

- [ ] Session cookies use TLS, `Secure`, `HttpOnly`, `SameSite`, CSRF policies, and appropriate ID rotation.
- [ ] Refresh families have appropriate rotation or sender constraints and handle reuse/race conditions.
- [ ] Opaque access tokens have sufficient entropy; never put tokens/cookies into URLs, logs, or analytics systems.
- [ ] AS introspection authenticates RSs; RSs check `active`, issuer, audience, scope, expiry, and business permissions.
- [ ] Revoke by trusted session/grant/token identifiers; never rely solely on IP, user-agent, or device name.

### Operations

- [ ] Have redundancy plans for session/grant/token stores and distinguish infrastructure errors from inactive tokens.
- [ ] Cache TTL is bounded by token expiration and revocation requirements; include invalidation when needed.
- [ ] Measure revocation latency from AS to RSs, including multi-region or failed sync events.
- [ ] Test single-device logout, all-device logout, expired session with unexpired token, concurrent refreshes, and fail closed.
- [ ] Audit with internal identifiers, protect personal data, and never log credentials.

## 15. Self-check questions

**1. A user clicks logout in a web app. Is the held opaque access token guaranteed to become inactive immediately?**

No. If logout only deletes the app session/cookie, the token may remain active until expiry or separate revocation. Only if AS policy binds the access token to the grant/session and syncs promptly can introspection return `active: false`.

**2. The AS login cookie expired, yet the mobile app's refresh token is still valid. Can mobile obtain a new access token?**

Possibly, if the refresh grant remains valid and policy does not force it to depend on the expired AS login session. This is a design decision.

**3. An all-device logout command is recorded by the AS at 14:00:00, and the RS caches `active: true` for 30 seconds. Is the RS guaranteed to reject the token by 14:00:02?**

No. Without invalidation and before cache expiry, the RS may continue accepting the token. Stale state windows must be measured and designed against revocation SLAs.

**4. Can the AS use `active: true` to guarantee the user is allowed to read all orders?**

No. The RS must check audience, scope, and permissions on the specific order; owner or tenant permissions can change independently.

**5. When using `client_credentials` to call an API, must the token be linked to an `as_login_session_id`?**

No. This is typically a grant for apps/services without an end-user session. Enforce permissions per client/grant and AS policy.

**6. Why must refresh token rotation handle two concurrent requests?**

To prevent both requests from accepting the old refresh token and spawning two valid family branches. Transactions or equivalent synchronization are required; reuse handling must match security policy.

**7. The AS cannot read the grant store, so it does not know whether a grant was revoked. May it return `active: true` to keep the API uninterrupted?**

No. If policy requires the grant to remain valid, an AS lacking verification evidence must return an infrastructure error; the RS fails closed or uses unexpired cache per defined policy.

## 16. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): AS/RS/client roles, authorization grants, and access/refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): using and protecting bearer access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation requests and impact on related grants.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active` status, metadata, introspection authorization, and caching.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): modern OAuth security requirements and practices, including refresh tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): authentication session semantics, `auth_time`, and re-authentication requirements in OIDC.
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html), [Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html), [Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): options for coordinating logout between OpenID Providers and applications.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) and [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens.

> **Takeaway:** The Authorization Server manages **authentication sessions, token issuance rights, and token state** across related yet independent lifecycles. When designing logout and revocation for opaque access tokens, explicitly define session–grant–token relationships, control caching and state synchronization, and let the Resource Server verify validity and permissions on each request. Never assume an access token became invalid merely because a browser session cookie was deleted.
