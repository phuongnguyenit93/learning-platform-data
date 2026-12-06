# Token Revocation

An access token may **not yet be expired** but is no longer allowed to be used: a user revokes an application's access, an administrator locks a session, an application is compromised, or the system detects a reused refresh token. That is when **token revocation** is needed.

In systems using **opaque access tokens**, the Authorization Server typically stores token state and the Resource Server can verify validity via **introspection**. With **JWT access tokens**, the Resource Server can verify signatures and expiration itself, but **a valid signature does not prove the token has not been revoked**. Therefore, revocation mechanisms must be designed end-to-end from the Authorization Server to the access enforcement point.

The goal of this lesson is to understand **what is revoked, who is allowed to revoke, which tokens are affected, how the Resource Server learns of the revocation, and how long it takes before access is actually blocked**.

## 1. What is token revocation?

**Token revocation** is the act of making a legitimately issued token **no longer accepted** before its scheduled expiration, or removing the ability to continue obtaining tokens from an issued authorization grant.

Distinguish four easily confused situations:

| Situation | What happens | What should not be assumed |
| --- | --- | --- |
| **Token expiration** | Reached `exp` or the lifetime managed by the Authorization Server | Does not mean overall authorization permissions have been revoked |
| **Access token revoked** | The specific token is no longer allowed to access the API | Does not guarantee the refresh token or other tokens under the same grant are also revoked |
| **Refresh token / grant revoked** | The Client is no longer permitted to exchange that refresh token for a new access token | Already-issued access tokens may still be accepted by the RS for some period depending on verification mechanisms |
| **Application logout** | Ends the client work session or login session per the corresponding workflow | Does not automatically invalidate all access tokens, refresh tokens, or sessions in other apps |

**Do not confuse deleting a token from the client's memory with revoking it at the Authorization Server.** Deleting the local copy stops that client from using the token, but does not invalidate copies that were duplicated or stolen.

### 1.1. Revisiting the entities

- **Resource Owner:** the subject with authority to grant or withdraw resource access, subject to system policy constraints.
- **Client:** the application receiving and using access tokens; may request revocation of its own tokens through supported mechanisms.
- **Authorization Server (AS):** issues tokens, manages state or authorization grants, receives revocation requests.
- **Resource Server (RS):** the API receiving tokens, which must decide whether a token is still valid **and** has sufficient permissions for the current request.

In distributed deployments, **the AS successfully recording revocation** and **the RS having stopped accepting the token** are two different milestones. The gap between these two milestones is a critical design factor.

## 2. Where does revocation sit in the token lifecycle?

A typical lifecycle:

```mermaid
flowchart TD
    A[Client được cấp quyền] --> B[AS phát hành access token]
    B --> C[RS kiểm tra token khi client gọi API]
    C --> D{Token còn hiệu lực và đủ quyền?}
    D -->|Có| E[Chấp nhận yêu cầu]
    D -->|Không| F[Từ chối yêu cầu]
    E --> G{Trạng thái thay đổi?}
    G -->|Chưa| C
    G -->|Đến hạn exp| H[Token hết hạn]
    G -->|Thu hồi token / grant| I[AS ghi nhận thu hồi]
    I --> J[RS nhận biết trạng thái mới]
    J --> F
    H --> F
```

Events that can trigger revocation:

1. **User disconnects an application:** withdrawing access previously granted to the client.
2. **Administrator disables an account, session, or authorization grant:** enforcing security and governance policies.
3. **Detected token leak or lost device:** limiting a third party's ability to reuse credentials.
4. **Client stops using a token itself:** e.g., when a user disconnects a third-party service.
5. **Refresh token rotation detects reuse of an old token:** may indicate the refresh token was stolen.
6. **Organizational permission changes:** related tokens may need early invalidation if waiting for natural expiration does not meet security requirements.

Not every permission change requires revoking every access token. For example, a user loses read permission for one order but may still read other orders: the RS can check permissions **per record** and reject the revoked order, even while the token remains `active: true`. Clearly define the revocation target in each scenario.

## 3. Revoking access tokens, refresh tokens, and authorization grants

In OAuth 2.0, three levels of impact should be considered:

| Target | Primary effect | Key considerations |
| --- | --- | --- |
| **Access token** | Allows calling the Resource Server per granted scope/audience/lifetime | Can be revoked before `exp`; RS must have a way to detect it |
| **Refresh token** | Allows the client to request new access tokens per remaining valid permissions | Revoking it blocks further renewal with that refresh token |
| **Authorization grant / grant session** | Source of authority from which multiple tokens may be issued | Revoking a grant may need to invalidate all associated tokens and the refresh-token family, depending on policy |

Example: a client holds an access token with 5 minutes remaining and a refresh token with 30 days remaining. When the user disconnects the app:

- If the system **only revokes the refresh token**, the client cannot renew later, but the stored access token **may still work for up to about 5 minutes**, depending on how the RS verifies it.
- If the system **revokes both the access token and refresh token** and the RS introspects directly, the access token can be rejected on the very next check.
- If the RS caches stale introspection results, rejection may be delayed until the cache is evicted or expires.

**Revocation scope must be defined in policy**, not based on the assumption that revoking one token automatically cancels every token for the same user.

### 3.1. Does revocation need to terminate all devices?

Not necessarily. Administrative operations can differ:

- **Disconnect one application:** cancel grants/tokens tied to one client and one user.
- **Sign out one device:** terminate the session and tokens tied to a specific device or session.
- **Sign out of all devices:** invalidate sessions, grants, or token families within the designed scope.
- **Lock an entire account:** block new token issuance and handle existing tokens per security policy.

To do this accurately, the AS needs to store relationships between `token_id`, `client_id`, `subject`, `session_id`, `grant_id`, and `family_id` when these concepts exist in the model. These are internal data examples; the OAuth standard does not force every implementation to use columns with those exact names.

## 4. Standard mechanism: OAuth 2.0 Token Revocation (RFC 7009)

RFC 7009 describes the **revocation endpoint** so a client can notify the AS that a token is no longer needed or must be revoked. This endpoint differs from the **token endpoint** used to issue/refresh tokens and the **introspection endpoint** used to query token status.

An illustrative request:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client-id:client-secret)>

token=rt_example_opaque_value&token_type_hint=refresh_token
```

Where:

- **`token`:** required parameter containing the token the client wants to revoke.
- **`token_type_hint`:** optional parameter, such as `refresh_token` or `access_token`, to help the AS look it up faster in the token store. This is only a **hint**, not conclusive proof of token type.
- **Client authentication:** the AS authenticates the client if the client type/mechanism used requires it; for **public clients**, do not assume the client can keep a client secret confidential. The AS must still check the binding between the token and client to prevent one client from arbitrarily revoking another client's tokens.
- **TLS/HTTPS:** mandatory to protect tokens and credentials in transit. Never place tokens in query strings, logs, URL analytics, or error messages.

In the example, `Authorization: Basic ...` only illustrates one confidential client authentication mechanism; implementations may use another agreed method, such as mTLS or private-key JWT. **Never hard-code or log credentials**.

### 4.1. What does a success response mean?

A revocation endpoint typically returns:

```http
HTTP/1.1 200 OK
Content-Length: 0
```

Under RFC 7009, the AS can also return **HTTP 200** when the submitted token **is invalid or does not exist**. That helps avoid leaking to the caller whether a specific token ever existed.

Therefore:

- **HTTP 200 means the AS processed the revocation request per contract**, not proof that the token string previously existed.
- **HTTP 200 does not prove that every Resource Server has cleared its cache** or stopped accepting all tokens under the same grant.
- Clients should treat the response as **idempotent**: resending a revocation request for an already-invalid token is not a reason for a business error.
- If the AS returns a client authentication error, network error, or server error, **revocation cannot be considered completed** without appropriate evidence.

If the AS does not support revoking the submitted token type, it may return `unsupported_token_type`. Under RFC 7009, an AS **must support revoking refresh tokens** and **should support revoking access tokens**; if a system requires prompt access token revocation, the issuer's actual capability must be verified during integration.

### 4.2. Cascading revocation: policy matters more than token type

RFC 7009 allows policies to affect related tokens:

- When **revoking an access token**, the AS **may** revoke the refresh token under the same grant.
- When **revoking a refresh token**, if the AS supports revoking access tokens, the AS **should** also invalidate access tokens based on the same authorization grant.
- When needing to invalidate **an entire session/grant**, the application must use the revocation mechanism and scope the AS actually provides, without assuming every token is cancelled simply because of a single revocation call.

Two different ASs may have different cascading revocation policies while both complying with relevant protocol requirements. Document the exact enforcement scope in the system contract and include it in testing.

## 5. Opaque tokens: AS revokes, RS detects via introspection

With opaque access tokens, the Resource Server usually cannot verify validity from the token string. It calls **OAuth 2.0 Token Introspection (RFC 7662)** to ask the AS.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng / Admin
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>AS: Rút quyền / yêu cầu thu hồi
    Note over C,AS: Hoặc Client gọi revocation endpoint được ủy quyền
    AS->>AS: Đánh dấu token/grant không còn hiệu lực
    AS-->>U: Ghi nhận yêu cầu thu hồi
    C->>RS: Gọi API với access token cũ
    RS->>AS: POST /introspect (xác thực RS)
    AS-->>RS: {"active": false}
    RS-->>C: 401 Unauthorized (invalid_token)
```

When a token is valid, an illustrative introspection response might be:

```json
{
  "active": true,
  "client_id": "reporting-client",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

After the token is revoked, the AS may return:

```json
{
  "active": false
}
```

**`active` is the required field** of a successful introspection response per RFC 7662. The remaining fields are optional metadata depending on AS policy and RS context. The AS may withhold the reason a token is invalid, so the RS **should not infer** from `active: false` that the specific token expired or was revoked by the user.

### 5.1. What does the RS need to check?

When processing a request with an opaque access token:

1. Verify the introspection result **comes from a trusted AS**, over HTTPS, with an appropriate authentication/authorization mechanism.
2. Ensure `active` **strictly equals `true`**; if missing or `false`, reject the token.
3. Check that **audience** matches the current API, via introspection metadata or an equivalent trusted binding.
4. Check that **scope** is sufficient for the operation.
5. Check **subject, client, tenant, and permissions on the specific resource**.
6. Enforce lifetime, account status, access policies, and additional constraints.

**A token with `active: true` does not permit every request.** For example, a token intended for the Billing API or having only `orders.read` must not be used to delete orders in the Orders API.

### 5.2. When the AS fails, should old tokens be trusted?

If introspection times out or the AS is unavailable:

- The RS may use an **unexpired and context-matched introspection cache entry** if security policy accepts that revocation lag.
- **Do not use expired cache entries**, do not force `active: true`, and do not trust a token just because it was valid last time.
- If valid evidence is missing, the RS must **fail closed** (deny access). The returned HTTP status can follow service error policy; not every dependency error must be `401`.
- Design timeouts, bounded retries, circuit breakers, and monitoring so AS outages do not cause query storms.

One should not think "opaque tokens revoke instantaneously" in every architecture: **when the AS updates state**, **when caches are invalidated**, and **when the RS receives a new request** determine actual behavior.

## 6. JWT: why revoking at the AS is not enough?

A signed JWS JWT access token contains claims such as:

```json
{
  "iss": "https://auth.example",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "iat": 1893455700,
  "exp": 1893456000,
  "jti": "jwt-unique-id-example"
}
```

The Resource Server can verify the signature with a trusted public key, check `iss`, `aud`, `exp`, `nbf` (if present), and profile conditions, then proceed to authorization. **There is no standard field in the signature proving the grant is still permitted at verification time.**

For instance, the AS revokes a token at 10:01 while the token has `exp` at 10:05. If the RS **only verifies signature + expiration offline**, the old token may still be accepted during those four minutes. Calling the revocation endpoint per RFC 7009 **does not automatically synchronize** state to an RS that only verifies JWTs offline.

### 6.1. JWT revocation strategies

| Strategy | How it works | Trade-offs / limitations |
| --- | --- | --- |
| **Short-lived access tokens** | Limits how long a JWT can be accepted | Early revocation does not take effect immediately; requires more frequent token renewal |
| **Denylist by `jti`** | RS rejects token IDs in a revoked list | Requires storing, syncing, and checking the denylist; `jti` must be reliably issued/interpreted |
| **Denylist by session/grant** | RS rejects tokens belonging to a cancelled session/grant | Requires metadata and a state distribution system |
| **JWT introspection** | RS asks AS about token status before allowing | Introduces network dependency and cache problems like opaque tokens |
| **Event-driven revocation** | AS emits events, RS/gateway updates state copy | Delivery latency, duplicate handling, event ordering, and event-loss risks |
| **Permission version / revocation timestamp** | RS compares version or `iat` against the subject's latest state | Requires latest state and comparison rules; may affect multiple tokens |
| **Revoking permissions at the data layer** | RS checks current ACL/resource permissions | Does not substitute for token revocation if the token works on other APIs or permissions |

When using a denylist by `jti`, the key must be **bound to the issuer** to avoid token ID collisions across issuers. If choosing to hash the token as an identifier, design for the issuance mechanism and performance; strictly avoid putting raw Bearer tokens into logs. Revocation records can be retained until all associated tokens have expired, then cleaned up per policy.

**Never use signing key rotation as a mechanism to revoke a single token.** Removing an old key can invalidate an entire batch of valid JWTs and severely impact service. Key rotation is a key management mechanism; key compromise requires a separate incident response procedure.

### 6.2. Token format does not dictate the entire revocation model

A JWT can be introspected, denylisted, or session-bound for early revocation. An opaque token can be verified using an internal state store without calling HTTP introspection on every request. The real choice is **the source of truth for token state and how the RS receives that information**.

## 7. Refresh token rotation and reuse detection

Refresh tokens typically have longer lifetimes than access tokens. Some systems use **refresh token rotation**: each time a client uses a valid refresh token, the AS issues a new refresh token and invalidates the old token.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant A as Attacker giữ bản sao cũ
    participant AS as Authorization Server
    C->>AS: Dùng refresh token R1
    AS->>AS: Đổi R1 thành used/revoked
    AS-->>C: Access token mới + refresh token R2
    A->>AS: Dùng lại R1
    AS->>AS: Phát hiện reuse
    AS-->>A: invalid_grant
    AS->>AS: Có thể thu hồi token family / grant
    Note over AS: Chính sách xử lý phụ thuộc AS và ngữ cảnh rủi ro
```

In this example, the AS cannot inherently know which party is the legitimate client if two parties hold the old token. Therefore, for public clients or risky cases, **reuse detection** may lead to invalidating the refresh-token family/grant and requiring the user to re-authenticate/re-authorize.

Design requirements:

- **Atomic refresh operation:** do not let two concurrent requests exchange one refresh token into two new tokens.
- **Bind tokens to client/session/family:** revoke only the proper scope and clarify the relationship with issued access tokens.
- **Retry/race handling policy:** distinguish network errors, client retries, and theft signals; do not ignore reuse just to avoid errors.
- **Handling leaked tokens:** when compromise evidence exists, revoke renewal rights and apply additional measures to still-valid access tokens.

Rotation is a measure to detect and limit risk for **refresh tokens**, not proof that existing access tokens have been rejected by every RS.

## 8. Caching introspection: measurable revocation latency

The Resource Server can cache `active: true` introspection results to reduce latency and network dependency. In return, when the AS revokes a token, the RS may use **stale cached results**.

Example:

| Timestamp | Event | What can happen |
| --- | --- | --- |
| 10:00:00 | RS introspects token, gets `active: true`; caches for 60 seconds | Token is accepted |
| 10:00:01 | User requests revocation; AS marks token inactive | State at AS has changed |
| 10:00:20 | Client/attacker resends token to RS | RS may still accept if using stale cache |
| 10:01:00 | Cache expires and RS re-introspects | Gets `active: false`, rejects |

In the example, the maximum lag is nearly **59 seconds** if the cache entry was created right before revocation and there is no active invalidation. The number is hypothetical for illustration, not a guarantee for every system.

### 8.1. TTL rules

When `exp` is present, bound TTL by remaining lifetime and internal security thresholds:

```text
remaining = max(0, exp - now - clockSkewMargin)
ttl = min(configuredMaxTtl, remaining)
```

Where:

- `exp` and `now` share the same time unit (e.g., Unix seconds).
- `configuredMaxTtl` reflects the maximum revocation lag the API accepts when relying solely on cache TTL.
- `clockSkewMargin` helps prevent extending cache when clocks drift; systems need time synchronization.

If `exp` is not returned by the AS, a **finite maximum TTL** per contract must be used, or positive results should not be cached on sensitive paths. Never cache a token past the lifetime known by the AS or RS.

### 8.2. Proactive cache invalidation

If revocation faster than the TTL is needed, the AS can emit signals so RSs/gateways delete corresponding cache entries.

Considerations:

1. **Right key:** invalidation by token identifier, grant, subject, or session must match how the cache is indexed.
2. **Reach every node:** applications running multiple pods/instances must ensure all relevant nodes update state.
3. **Ordering and duplication:** revocation events must be processed idempotently, preventing old events from overwriting newer state; consider version/sequence.
4. **Event loss:** have a reconciliation process or TTL capping so stale caches do not persist indefinitely if a node misses an event.
5. **Event channel security:** do not accept signals from untrusted sources; do not transmit raw tokens if a safe identifier/hash can be used.
6. **Measurable results:** track from when the AS commits revocation state to when relevant RSs reject the token.

If **near-instantaneous revocation** is required, relying solely on a 5-minute cache TTL will not suffice. Choose TTL limits, invalidation mechanisms, or direct introspection according to risk level.

## 9. Designing an end-to-end revocation workflow

The workflow can be split into four stages:

```mermaid
flowchart LR
    A[Nhận lệnh thu hồi] --> B[Kiểm tra caller và phạm vi]
    B --> C[AS ghi trạng thái token/grant]
    C --> D[Đồng bộ trạng thái tới RS/cache]
    D --> E[RS từ chối token ở request kế tiếp]
```

### Stage 1 — Request authentication and authorization

The request source may be a client calling RFC 7009, a user acting on a permissions management page, or an administrator using a dedicated admin API.

Verify that **the caller has permission to revoke that target**. Never allow someone to send an arbitrary `token_id` to cancel another user's/client's permissions. On a permissions management screen, require user authentication and verify the exact grant/session they have authority to manage.

### Stage 2 — Durable state persistence

The AS updates state in an atomic transaction, avoiding races between:

- Issuance of new access tokens/refresh tokens.
- Revocation commands for grants or token families.
- Concurrent refresh token requests from multiple clients.
- Account deactivation or policy change events.

If a token is already revoked, repeating revocation must be safe; never "reactivate" a token due to retries or out-of-order event processing. If the AS returns success before state changes are durably committed, the system can create a security gap; explicitly define what success means.

### Stage 3 — State distribution

Depending on architecture:

- **Opaque + direct introspection:** RS queries the AS again on the next request.
- **Opaque + cache:** RS waits for TTL or receives invalidation.
- **JWT + denylist/events:** RS updates state data from the AS or a trusted revocation source.
- **Offline-verify-only JWT:** does not see revocation state before `exp`, unless supplementary checks exist.

This stage determines the **actual effective revocation time**.

### Stage 4 — RS enforces rejection

When the token is no longer valid, the RS rejects the request with a Bearer-compliant response and API policy. For invalid access tokens, `401 Unauthorized` with appropriate `WWW-Authenticate: Bearer` details is typically used (RFC 6750). If the token is valid but lacks scope, `403 Forbidden` with `insufficient_scope` is typically used.

Do not return sensitive details about why the token was revoked to unauthorized clients. Likewise, a token still being valid does not replace checking **scope, audience, tenant, and permissions on specific resources**.

## 10. When revocation encounters errors

| Incident | Safe behavior | What to verify |
| --- | --- | --- |
| Caller lacks permission to revoke token | Reject operation per policy | Other people's tokens remain unaltered |
| RFC 7009 returns HTTP 200 for unknown token | Handle as a completed request per protocol | Does not leak whether token exists |
| Revocation endpoint times out | Do not assert success without evidence | Safe retry, final state, and monitoring |
| AS updates grant while RS has unexpired active cache | RS may still accept per current cache policy | Effective revocation time, invalidation |
| AS/introspection unavailable | Use unexpired cache if policy allows; otherwise fail closed | Avoid falling back to allowing all |
| RS hasn't received JWT denylist event | Offline-only verify may keep accepting JWT | Event delivery SLA, missed-event compensation |
| JWT unexpired but grant revoked | Must have extra state checks if early blocking is required | Do not rely only on signature/`exp` |
| Old refresh token reused after rotation | Reject old refresh; execute reuse response policy | Atomic rotation and family handling |
| User loses permission on one record | RS rejects the record even if access token is active | ACL and API permission checks |

### 10.1. Measuring revocation latency as an SLO

You can define:

```text
revocation_effective_latency =
    thời điểm RS bắt đầu từ chối token
    - thời điểm AS commit trạng thái thu hồi
```

For example, an internal target of "95% of revocations take effect across all relevant RSs within 15 seconds" needs telemetry and testing to prove that level. The number **15 seconds is just an example**, not a mandatory OAuth standard.

Also track: revocation counts by reason and token type; endpoint success/error rates; number of tokens still accepted by RSs after revocation; cache hits and cache age; introspection errors; backlog/lost events; cross-region key/denylist sync health.

Operational docs must distinguish **"request received"**, **"AS invalidated"**, and **"all RSs enforced"** so commitments to users are not overstated.

## 11. End-to-end scenario: user disconnects a third-party app

Suppose the app `calendar-sync` was previously authorized by a user to read calendars with scope `calendar.read` and audience `https://api.calendar.example`. The AS issued:

- An opaque access token with 10 minutes remaining.
- A refresh token with 30 days remaining.
- The Resource Server caches `active: true` introspection results for up to 30 seconds.

At 14:00, the user disconnects `calendar-sync`.

**Desired design**:

1. Verify the user has permission to manage `calendar-sync`'s grant.
2. AS revokes the grant/refresh token, blocking the refresh token from issuing new access tokens.
3. AS invalidates associated access tokens per the "disconnect" policy and records the revocation timestamp.
4. AS emits invalidation to gateways/Resource Servers, or lets RSs detect it via introspection after the maximum 30-second cache expires.
5. Upon receiving the old token, the RS checks the token is **no longer active** and rejects it; even with 10 minutes left, it no longer grants access.
6. Test requests before/after the revocation timestamp, across multiple replicas and when one node drops an event.
7. If committed revocation visibility is **shorter than 30 seconds**, change the cache/invalidation strategy or introspect directly.

If replacing the opaque token with a **signed 10-minute JWT** and the RS only verifies offline, steps 4–5 **do not happen automatically**. Mechanisms like a denylist, introspection, or shorter token lifetimes are needed; otherwise, the token can keep passing validation until `exp`. That is the difference between **revocation capability at the Authorization Server** and **revocation enforcement at the Resource Server**.

## 12. Common mistakes and how to prevent them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating client-side logout/token deletion as token revocation | Stolen tokens can still be used | Revoke at the AS and define impact scope |
| Revoking refresh token while forgetting live access tokens | APIs continue accepting existing tokens | Explicit cascade policy; verify RS behavior |
| Treating RFC 7009 HTTP 200 as all tokens already invalid across all RSs | Misunderstanding system consistency | Track AS commit, cache/invalidation, and RS rejection time |
| Allowing any client to revoke another party's tokens | Causes intentional denial of service | Authenticate caller, verify binding and permissions |
| Using offline-verify JWTs while advertising "instant revoke" | Tokens still pass signature check until `exp` | Add state checks, realistic SLAs |
| Caching `active: true` for too long | Revocation takes effect late | TTL aligned with token expiry and security needs |
| Defaulting to allow when AS fails | Invalid tokens may gain access | Fail closed; cache only when valid and unexpired |
| Event invalidation reaching only one replica | Access blocked inconsistently | Fan-out, reconcile, bounded TTL, and measure across all replicas |
| Revoking wrong scope (entire user instead of one app) | Disrupts legitimate access | Clearly bind client, grant, session, and token family |
| Logging Bearer tokens | Credential leak enables reuse | Log safe identifiers, appropriate hashes, and redact sensitive info |

## 13. Minimum test suite for revocation

A secure token system should have **end-to-end behavioral** tests, not only unit tests for the revocation endpoint:

1. Revoke a **refresh token**, try refreshing again: must fail per policy; verify whether old access tokens still work.
2. Revoke an active **access token**, introspect again: must return inactive when the AS supports revoking that token type.
3. Resend a revocation request for an already-revoked token: safe, idempotent handling per RFC 7009.
4. One client attempts to revoke another client's token: must not break the other party's permissions.
5. AS times out right after receiving a request: client does not blindly assert success; verify retry logic and final state.
6. Token revoked right after RS caches `active: true`: measure actual acceptance window per TTL and invalidation.
7. Multiple RS instances across regions: confirm no replica keeps accepting beyond the committed window.
8. JWT revoked at AS, still unexpired with valid signature: verify denylist/introspection/events actually block it.
9. Refresh token reused after rotation: test token family handling policy.
10. Token still active, but wrong `aud`, missing scope, or subject cannot access resource: must be rejected.
11. AS or event system disconnects: never grant access to unverified tokens; observe fault tolerance per policy.
12. Expired token: cache and denylist are cleaned up properly without allowing the token to become accepted again.

## 14. Design principles to remember

A revocation policy must answer **five concrete questions**:

1. **Who** is allowed to request revocation? Which user, client, admin, or automated task?
2. **What is revoked?** One access token, one refresh token, a token family, a session, or an entire grant?
3. **Where is the source of truth?** Authorization Server, revocation store, denylist, or resource permission state?
4. **How does the Resource Server find out?** Introspection, cache invalidation, events, denylist lookup, or short TTLs?
5. **How long until it takes effect?** Revocation lag limits per API, how it is measured, and how infrastructure failures are handled?

For **opaque access tokens**, the advantage usually lies in centralized AS control and the RS querying state again; effective revocation also depends on **caching and introspection availability**. For **signed JWT access tokens**, local verification reduces network dependencies, yet **does not inherently observe revocation state**; it must combine lifetimes, denylists, introspection, or event distribution if blocking before `exp` is needed.

**A successfully recorded revocation only delivers full security value when relevant Resource Servers actually stop accepting the withdrawn access.** Therefore, design the AS workflow, token/grant policies, audience/scope/resource-permission checks, caching, operations, and end-to-end testing together.

### Reference Standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** role model, access tokens, refresh tokens, and authorization grants.
- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** sending Bearer tokens, `invalid_token`, and `insufficient_scope` errors.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint, client authentication, token type hint, and response handling.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` state and metadata for Resource Servers to verify tokens.
- **RFC 7519 — JSON Web Token (JWT):** claims such as `exp`, `iat`, `jti`, `iss`, and `aud`.
- **RFC 8725 — JSON Web Token Best Current Practices:** security checks when verifying JWTs.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** structure and validation of JWT access tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth 2.0 security guidance, including refresh token rotation and threats.
