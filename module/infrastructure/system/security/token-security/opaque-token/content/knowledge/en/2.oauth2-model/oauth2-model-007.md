# Refresh Token

In OAuth 2.0, a **refresh token** is an authentication credential issued by the **Authorization Server** to a client to request a **new access token** when the current access token expires or is no longer suitable. As a result, applications can maintain user-granted access without forcing users to log in or repeat the authorization flow every few minutes.

In systems using **opaque access tokens**, the refresh token's role is particularly clear: the client sends the access token to the **Resource Server (API)**, while the Resource Server can call **token introspection** to verify access token validity. When renewal is needed, **the client only sends the refresh token to the Authorization Server's token endpoint**. The Resource Server does not need and should not receive refresh tokens.

A refresh token is a sensitive credential that typically lives longer than an access token and can be exchanged for multiple new access tokens. Therefore, user-experience benefits always come with strict requirements for lifetime management, scope/audience limits, revocation, secure storage, reuse prevention, and incident handling.

## 1. What problem does a refresh token solve?

If an access token has a very long lifetime, a leaked token can be used for a long time. If an access token has a very short lifetime without a renewal mechanism, users have to log in frequently. OAuth 2.0 resolves this tension by separating two credentials with two purposes:

| Attribute | Access token | Refresh token |
|---|---|---|
| Purpose | Proves permission to call Resource Server | Requests Authorization Server to issue a new access token |
| Destination | API/resource endpoints | Authorization Server's token endpoint |
| Verifier | Resource Server, directly or via introspection | Authorization Server |
| Typical lifetime | Short, e.g., 5–15 minutes depending on policy | Can be longer, with absolute expiration or inactivity timeout |
| Usage scope | By audience and scope of the access token | Bound to client, session/grant, granted permissions, and AS policy |
| When exposed | Can be used to call APIs until expired or revoked | Can be used to obtain further new access tokens, so potential impact is greater |
| Format | Can be an opaque token or JWT | Typically an opaque string; OAuth 2.0 does not mandate a specific format |

**Example:** an order management application receives an access token with a 10-minute lifetime and a refresh token managed per login session. After 10 minutes, the client can send the refresh token to the Authorization Server to request a new access token without showing a login screen, provided the refresh token remains valid and policy permits. These lifetime numbers are examples only, **not fixed OAuth 2.0 values**.

A refresh token is neither the user's password nor unlimited access permission. The Authorization Server can refuse renewal when the session is terminated, the user has revoked consent, the client is no longer permitted, or the refresh token has expired/been revoked.

## 2. Where does the refresh token sit in the OAuth 2.0 flow?

A refresh token typically appears after an authorization flow such as **Authorization Code + PKCE**, if the Authorization Server decides to issue a refresh token to the client. Not every OAuth 2.0 flow issues a refresh token; for example, with the **client credentials grant**, a client can usually authenticate itself to request a new access token, so a refresh token is unnecessary.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server (API)
    U->>C: Đăng nhập và đồng ý cấp quyền
    C->>A: Authorization Code + PKCE (các bước cấp quyền)
    A-->>C: access_token AT1, refresh_token RT1 (nếu được cấp)
    C->>R: API request + Bearer AT1
    R->>A: Introspection AT1 (nếu AT1 là opaque và API cần tra cứu)
    A-->>R: active, scope, aud, exp...
    R-->>C: Dữ liệu được phép truy cập
    Note over C: AT1 hết hạn hoặc sắp hết hạn
    C->>A: POST /token, grant_type=refresh_token, RT1
    A->>A: Xác minh RT1, client, grant, chính sách
    A-->>C: access_token AT2 và có thể refresh_token RT2
    C->>R: API request + Bearer AT2
    R->>A: Introspection AT2 nếu cần
    A-->>R: Trạng thái và quyền của AT2
    R-->>C: Kết quả API
```

Two boundaries to keep in mind:

1. **Refresh tokens only interact with the Authorization Server.** Do not put refresh tokens in the `Authorization: Bearer ...` header when calling business APIs.
2. **Token refresh and introspection are two different operations.** The refresh token grant issues a new access token; introspection tells a Resource Server whether an inspected token is valid and what metadata it carries.

The Resource Server does not need to know which refresh token the client used to get a new access token. It only needs to verify the access token currently in use, including `active`, `aud`, `scope`, and request authorization conditions.

## 3. Calling the token endpoint with the refresh token grant

OAuth 2.0 defines the refresh token grant with `grant_type=refresh_token`. The client sends a `POST` request to the token endpoint over **HTTPS**; parameters reside in an `application/x-www-form-urlencoded` body.

Example with a **confidential client** able to authenticate via HTTP Basic (credentials in the example are placeholders only):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<RT1>
```

Example successful response, when the Authorization Server applies **refresh token rotation**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-access-token-AT2",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read orders:write",
  "refresh_token": "opaque-refresh-token-RT2"
}
```

Meaning of the fields:

- `access_token`: the new token for the client to send to APIs; in this example, an opaque token.
- `token_type`: how to present the token, usually `Bearer`.
- `expires_in`: validity lifetime of the **access token** in seconds from issuance.
- `scope`: permission scope of the new access token; may differ from the initial scope if the request and policy permit.
- `refresh_token`: the new refresh token, **which may or may not be present** depending on the Authorization Server's policy. When rotation is active, the client must securely replace the old token with the new one.

**Do not infer the refresh token's expiration from `expires_in`.** RFC 6749 does not define a universal refresh token expiration field in the response like `expires_in` for access tokens. Some platforms provide custom metadata, such as absolute lifetime or inactivity timeout; read the provider's contract accurately.

A **public client** (such as a mobile app or browser-based app) cannot keep a `client_secret` confidential like a backend. It uses identification and authentication methods supported by the Authorization Server, while also requiring suitable refresh token protections; never insert a static `client_secret` into client code and call it a confidential client. PKCE protects the authorization code flow, but **does not replace** protections for a refresh token once issued.

A client may request a narrower `scope` in some cases; the Authorization Server must not use the refresh grant to automatically escalate privileges beyond the initially permitted scope. Similarly, requesting an access token for a different resource/audience must follow the grant scope and Authorization Server policy, not simply swapping `aud` values at the client's whim.

## 4. Refresh token lifecycle

A refresh token typically goes through the following states:

| State | Interpretation | Authorization Server behavior |
|---|---|---|
| Issued (`active`) | Fresh token, belonging to a client/grant and within lifetime | Can allow refreshing when other conditions pass |
| Used and replaced (`consumed`/`rotated`) | Old token has been exchanged for a new token under rotation | Do not accept reuse; record relationship in the token family |
| Expired (`expired`) | Exceeded absolute lifetime or inactivity limit | Reject refresh grant |
| Revoked (`revoked`) | User, client, or administrator ended permissions/session | Reject refresh grant |
| Suspected compromised (`compromised`) | Replay or theft indicator detected | Reject and potentially invalidate the entire token family/session |

The Authorization Server can enforce **two independent time limits**:

- **Absolute lifetime:** for example, a refresh session can be maintained for at most 7 days from initial issuance. Rotation does not automatically allow a session to be extended indefinitely if policy sets an absolute cap.
- **Inactivity timeout:** for example, a refresh token/grant becomes invalid if not validly used within 24 hours. Valid activity may reset the inactivity mark according to policy.

Distinguish **re-authentication** from **refresh**: when a refresh token expires or is invalidated, the client must rerun a supported authorization mechanism; possession of an old access token cannot be assumed to allow minting a new refresh token.

## 5. Refresh token rotation and replay detection

**Rotation** is the mechanism of issuing a new refresh token after each valid refresh and invalidating the just-used refresh token. Instead of keeping `RT1` reusable multiple times, the system forms a chain of tokens belonging to the same authorization grant (often called a **token family**):

```text
RT1 --refresh hop le--> AT2 + RT2
RT1: consumed

RT2 --refresh hop le--> AT3 + RT3
RT2: consumed

RT1 hoac RT2 bi dung lai --> replay bi nghi ngo
                             --> tu choi + xu ly token family
```

Rotation **shrinks the reuse window of an old refresh token** and helps detect when two parties hold the same token. Suppose an attacker copied `RT1`, while the legitimate client just exchanged `RT1` for `RT2`. When the attacker tries using `RT1` again, the Authorization Server detects the token was already consumed. Conversely, if the attacker uses `RT1` first, the legitimate client's subsequent request may also become the detected replay attempt. The server generally cannot be certain which party is legitimate solely from token reuse.

When replay is detected, a safe policy is usually to **revoke the active refresh token in the same family or invalidate the associated session**, log the event, and require re-authorization. You cannot simply delete the `RT1` record after rotation if the system still needs to detect `RT1` reuse; at minimum, the state/relationship of consumed tokens should be retained for an appropriate duration.

RFC 9700 (OAuth 2.0 Security Best Current Practice) requires Authorization Servers to use **refresh token rotation or sender-constrained refresh tokens** to detect refresh token reuse in **public clients**. Sender-constrained tokens bind token usage to proof of key possession, such as a properly implemented DPoP mechanism; the exact choice depends on client type and threat model. Rotation and sender constraints can be combined, addressing risks in complementary ways.

### 5.1. Avoiding race conditions during concurrent refreshes

If multiple requests simultaneously see an expired access token, they may concurrently use `RT1`:

```text
Request A: refresh(RT1) -> thành công, nhận RT2
Request B: refresh(RT1) -> dùng lại RT1 đã consumed
```

If the Authorization Server handles replay strictly, request B could cause the entire session to be revoked even without an attack. To prevent this:

1. **Client uses single-flight refresh:** within a single session, only one task calls refresh; remaining requests wait for the result and reuse the new access token.
2. **Write the new refresh token atomically:** upon receiving `RT2`, update secure storage without letting other threads continue reading `RT1`.
3. **Server transitions RT1 state and issues RT2 in an atomic transaction:** do not allow two parallel requests to both consume `RT1` successfully.
4. If a policy accepting duplicate requests within a very short window is needed, it must be specially designed with replay risk controls; never allow arbitrary reuse of old tokens by default.

Especially in multi-instance systems, distributed locking or database transactions must preserve refresh token state consistency.

## 6. Scope, audience, and permissions during renewal

A refresh token is bound to an **authorization grant** issued to a client and the resources consented to for access. Refreshing is not a way to bypass a new authorization workflow.

Suppose the user consents to grant `web-client` the `orders:read` permission for `Orders API`. The Authorization Server issues `RT1` for this grant.

| Renewal request | Appropriate behavior |
|---|---|
| Request a new access token with `orders:read` for `Orders API` | Acceptable if grant and RT remain valid |
| Request `orders:read orders:write` when initial grant only had `orders:read` | Reject or only issue the permitted scope; do not self-escalate permissions |
| Request audience `Payments API` when grant only applies to `Orders API` | Do not issue new permissions outside consented/configured resources |
| Account locked or grant revoked | Reject refresh, even if RT has not expired by wall clock |

With **opaque access tokens**, the Authorization Server can store scope/audience and provide them via introspection. The Resource Server must check that audience matches the API, scope matches the operation, and **business permissions apply to the specific resource**. `active: true` does not mean the caller has all permissions; `scope` does not equate to ownership of every order.

If permission policies change while a refresh token remains valid, the Authorization Server needs clear rules: deny refresh, narrow scopes, or require re-authorization depending on the extent of change. Do not blindly copy old claims into a new access token when the grant has been modified or revoked.

## 7. Refresh token revocation and its impact on access tokens

Refresh tokens can be revoked when a user logs out, an administrator locks a session, an application's permissions are removed, token exposure is detected, or security policy requires it. RFC 7009 defines the **token revocation endpoint** allowing clients to request token revocation.

Illustrative example (client authenticates when required):

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token>&token_type_hint=refresh_token
```

The Authorization Server may return `200 OK` for a processed revocation request, even if the token is no longer valid or does not exist; the client cannot rely on this response to probe the status of an arbitrary token. Revoking related tokens depends on the Authorization Server's policy and capabilities.

**Distinguish two important outcomes:**

- **Revoking a refresh token** prevents using it to mint new access tokens.
- **Previously issued access tokens** are not necessarily invalidated immediately just because the refresh token was revoked. Access tokens can continue being accepted until expiration, unless the Authorization Server simultaneously revokes the access tokens/grant and the Resource Server observes the new state.

For opaque access tokens, the Resource Server can detect revoked access tokens via introspection, though **caching `active: true` results** can introduce delay before revocation takes effect at the API. To support near-instant logout or session blocking, revocation policies must cover **refresh tokens, access tokens, and introspection caches** rather than invalidating the RT alone.

Changing a password also does not automatically terminate all OAuth sessions: the Authorization Server must be configured with an appropriate revocation policy if that is a product requirement.

## 8. Securely storing refresh tokens by client type

A refresh token carries the authority to obtain new access tokens, so it must not be treated like ordinary session data that can appear in logs or analytics systems.

| Client environment | Appropriate storage measure | Risks to control |
|---|---|---|
| Backend/confidential client | Store in a secret manager or encrypted data with restricted read access; manage client credentials separately | Database, log, backup, or internal access exposure |
| Web using Backend for Frontend (BFF) | Keep refresh token on backend; browser only holds `HttpOnly`, `Secure` session cookie with suitable `SameSite` setting | CSRF, XSS session hijacking, session fixation; require CSRF protection as appropriate |
| Mobile/native app | Use OS secure storage (e.g., Keychain/Keystore), bind token to account and session | Compromised device, unprotected backups, token leakage in crash logs |
| SPA running wholly in browser | Only use refresh tokens if permitted by Authorization Server, applying rotation/sender constraint and risk-reducing storage strategy | XSS can read or use credentials in browser context; `localStorage` is not a secure store by default |

In all environments:

- Never put refresh tokens in URLs, query strings, telemetry, analytics, or application logs; always transmit to the token endpoint over TLS.
- Restrict access to the token; delete the token from memory/storage upon logout or when the server reports `invalid_grant`.
- Do not embed a confidential client's `client_secret` in mobile/SPA source code because users can extract it.
- Only issue refresh tokens when session persistence is truly needed, combined with time limits and invalidation capabilities.
- If storing refresh tokens at the **Authorization Server** for lookup, store a cryptographic hash of a high-entropy random string instead of the raw token; consider HMAC with a server-side key and log only non-sensitive identifiers.

**Cookie note:** `HttpOnly` restricts JavaScript from reading cookies but does not completely eliminate risk if the browser suffers XSS; cookies rely on automatic browser attachment, so CSRF protection and contextual request-origin checks remain necessary.

## 9. Authorization Server design: atomic checks and updates

A secure refresh token implementation typically needs to track fields such as `token_hash`, `client_id`, `grant_id`, `family_id`, `subject`, `scope`, `resources/audience`, `issued_at`, `expires_at`, `idle_expires_at`, `status`, and token replacement relationships. The concrete schema depends on the data store; these fields are design suggestions, not mandatory fields of an OAuth standard.

The illustrative flow below uses rotation. This pseudocode specification only shows processing order, not production code:

```text
refresh(client, presented_refresh_token):
    authenticate_or_identify_client(client)
    token_hash = secure_hash(presented_refresh_token)

    BEGIN TRANSACTION
        rt = lookup_and_lock(token_hash)

        if rt is missing:
            ROLLBACK
            return invalid_grant

        if rt.status == CONSUMED:
            revoke_active_tokens_in_family(rt.family_id)
            COMMIT
            audit_suspected_replay(rt.family_id)
            return invalid_grant

        if rt.status != ACTIVE or expired(rt) or grant_revoked(rt.grant_id):
            ROLLBACK
            return invalid_grant

        if rt.client_id != client.id or client_not_allowed(client):
            ROLLBACK
            return invalid_grant

        effective_permissions = reevaluate_authorized_scope_and_resources(rt)
        if no_allowed_permissions(effective_permissions):
            ROLLBACK
            return invalid_grant

        new_rt = cryptographically_random_secret()
        mark_consumed(rt)
        save_active_refresh_token(hash(new_rt), rt.family_id, ...)
        new_at = issue_short_lived_access_token(effective_permissions)
    COMMIT

    return { access_token: new_at, refresh_token: new_rt, ... }
```

Accompanying technical requirements:

1. **Atomicity:** checking `ACTIVE` and transitioning to `CONSUMED` must occur inside a transaction/compare-and-swap to prevent issuing multiple new refresh tokens from the same old RT.
2. **Client/grant binding:** a token issued to client A must not be accepted from client B, even if B holds the token string.
3. **Server-side expiration checks:** the client must not decide whether a token is valid based solely on its own clock.
4. **Unpredictable tokens:** generate with a CSPRNG; do not construct tokens from sequential IDs or predictable data.
5. **Replay detection:** retain consumed token records long enough to detect and handle reuse; limit sensitive data stored.
6. **No privilege escalation:** new access tokens must respect current consent, scope, resources/audience, and constraints.

If the system applies **sender-constrained refresh tokens** instead of rotation or combines both, the Authorization Server must also verify the corresponding key/device proof per supported protocol. Checking only a public client's `client_id` is **not sufficient** to prove the sender actually owns the token.

## 10. How should the Client handle refreshing?

The client must understand refresh timing, success results, and error categories. Avoid designing unbounded refresh loops that overload the Authorization Server or mask revoked sessions.

A practical workflow:

1. Store access tokens and expiration metadata via an appropriate secure mechanism; compute expected expiration time from `expires_in` with a buffer for network latency and clock skew.
2. Before calling an API, if the access token is nearing expiration and a valid refresh token exists per client state, perform **one** refresh for the session (single-flight).
3. When refresh succeeds, update the access token; if the response contains a new refresh token, replace the old token with a safe, atomic write.
4. If the API returns `401` because the access token is no longer valid, refresh and retry the request **at most once** when request semantics allow; avoid replaying operations with side effects if idempotency cannot be controlled.
5. If the token endpoint returns `invalid_grant` because the refresh token expired, was revoked, or is invalid, clear associated auth state and ask the user to re-authorize/re-authenticate via the appropriate flow.
6. If the token endpoint times out or returns `5xx`, apply bounded retries with backoff and jitter; avoid multiple threads refreshing concurrently. When uncertain whether a previous refresh succeeded, exercise special caution because the old RT may already have been consumed.

| Signal | Common interpretation | Recommended response |
|---|---|---|
| Token endpoint returns `200` | Refresh succeeded | Store new access token and new RT if returned |
| `400` with `invalid_grant` | RT expired, revoked, already used, or invalid | Stop retrying with the same token; restart authorization flow |
| `invalid_client` | Client failed authentication or credentials are wrong | Fix client config/authentication; do not treat as user needing to refresh again |
| `429`, `5xx`, timeout | Rate limiting or temporary service error | Controlled retry; do not turn these errors into `invalid_grant` |
| Resource Server returns `401 invalid_token` | Access token missing/expired/invalid | May refresh once if grant remains valid |
| Resource Server returns `403 insufficient_scope` | Token recognized but lacks sufficient permissions | Do not loop refreshes trying to self-escalate scope; run new authorization if needed |

From the API's perspective, if an opaque access token is rejected via introspection, the Resource Server must return an appropriate error rather than calling the refresh token grant on the client's behalf. The Resource Server does not have the refresh token and should not be authorized to use it.

## 11. Caching, revocation, and fault tolerance

In an opaque access token architecture, there are **two processing paths** to manage separately:

- **Refresh path:** client → token endpoint → verify refresh token/grant → issue new access token. Never cache refresh token responses in a way that allows multiple parties to reuse them; protect results with headers like `Cache-Control: no-store`.
- **Introspection path:** Resource Server → introspection endpoint → verify the access token currently being sent to the API. The Resource Server may cache positive results short-term to reduce latency, but TTL affects its ability to reflect access token revocation.

**Example:** a user logs out at 14:00. The Authorization Server revokes the refresh token and the session's access tokens. If the API caches introspection `active: true` for 20 seconds, it may still temporarily accept the old access token during the cache window, unless an active cache invalidation mechanism exists. Thus, a commitment to "API rejects immediately upon logout" must encompass both introspection and Resource Server caching policies.

When the Authorization Server is unavailable:

- The client may continue using an **unexpired valid access token** if the API can still verify it per policy; a refresh token must not be treated as a fallback access token.
- If refreshing fails and the access token expires, the client should report the session is temporarily disrupted or ask to retry later, without extending token lifetime itself.
- The Resource Server uses cached introspection results only within valid TTL. When a token cannot be verified and no unexpired valid proof exists, apply **fail closed**; a service error may be represented as `503` per the API contract.
- The token endpoint should have timeouts, rate limits, backoff, monitoring, and scaling mechanisms; do not return `invalid_grant` for connection errors since that causes clients to discard valid sessions unnecessarily.

A well-designed architecture monitors at least **refresh success/error rate**, replay event counts, token endpoint latency, number of revoked sessions, introspection cache hit ratio, revocation propagation latency, and Authorization Server load. Never log full tokens in metrics or logs.

## 12. Practical scenario: login session of a sales application

Suppose a web application calls `Orders API`. After the user grants permissions, the Authorization Server issues:

```text
Access token AT1: opaque, scope=orders:read, audience=orders-api,
                  expires_in=600 giây
Refresh token RT1: thuộc phiên web-client, rotation được bật,
                   hạn tuyệt đối 7 ngày, idle timeout 24 giờ
```

These are illustrative parameters chosen by the system itself, not mandatory OAuth limits.

| Time/scenario | What happens | What the system must guarantee |
|---|---|---|
| 09:00 | Client uses AT1 to call `GET /orders` | API introspects AT1 and checks `orders:read`, `aud=orders-api` |
| 09:09 | Client approaches AT1 expiration | Only one refresh request with RT1 is sent to AS |
| 09:09 | AS verifies RT1 and issues AT2 + RT2 | RT1 moves to `CONSUMED`, RT2 securely saved replacing RT1 |
| 09:10 | Two API requests run concurrently | Both use AT2, do not concurrently refresh with RT1 |
| 10:00 | Administrator revokes session | RT2 is revoked; related access tokens are also handled per policy |
| 10:01 | Client attempts refresh with RT2 | AS returns `invalid_grant`; client ends session and requests re-authorization |
| 10:01 | Client still holds old AT2 | API only rejects immediately if revocation state is reflected, including introspection cache |

The example shows refresh tokens support **controlled session persistence**, while opaque access tokens and introspection support **validity checks during API access**. To revoke sessions as expected, both paths must adhere to shared policies on grant status, permission limits, and caching.

## 13. Common misconceptions

**"A refresh token is a long-lived access token so it can be used to call APIs."** False. Refresh tokens are for the token endpoint; business APIs only accept the access token types they support.

**"With a refresh token, the user will never need to log in again."** False. The Authorization Server can set an absolute lifetime, inactivity timeout, require re-authentication, or revoke the grant.

**"Every refresh definitely returns a new refresh token."** False. Rotation is a common protection policy, but the response may contain only an access token if the Authorization Server does not issue a new RT on that turn. Clients must follow the platform contract.

**"Rotation completely prevents refresh token theft."** False. Rotation helps detect reuse; an attacker can still use a stolen RT before the client does. Sender constraints and additional storage/monitoring measures reduce risk.

**"Revoking a refresh token automatically invalidates all old access tokens immediately."** False. This depends on access token revocation policy, state at the Authorization Server, and introspection cache duration at the Resource Server.

**"If a refresh token was issued for a scope, the API does not need to check audience."** False. New access tokens must still be verified by the Resource Server for exact audience, scope, and request business permissions.

**"Client credentials grant always needs a refresh token."** False. The client can authenticate itself to request a new access token; refresh tokens are normally unnecessary for this grant.

## 14. Design checklist and conclusion

When implementing refresh tokens in a system using opaque access tokens, check the following points:

1. **Conditional issuance:** only issue refresh tokens when the client needs to maintain a session and satisfies security requirements.
2. **Bind to grant:** tie the refresh token to client, user/session, scope, and authorized resources.
3. **Clear lifetimes:** keep access tokens short-lived; consider absolute lifetime, inactivity timeout, and re-authentication policies for refresh tokens.
4. **Anti-replay:** apply refresh token rotation or appropriate sender-constrained refresh tokens; for public clients, comply with OAuth 2.0 Security BCP requirements.
5. **Storage security:** do not log tokens; use backend storage, Keychain/Keystore, or BFF depending on environment; protect the token endpoint with TLS and proper client authentication.
6. **Client synchronization:** use single-flight, atomic new-RT updates, and handle `invalid_grant` differently from timeouts/`5xx`.
7. **Session-wide revocation:** define logout impact on RT, access tokens, grants, and introspection caches.
8. **Independent Resource Server:** accept only access tokens; introspect opaque tokens and verify `active`, `aud`, `scope`, and resource permissions.
9. **Monitoring:** track replays, refresh failures, token endpoint latency, and revocation delay; avoid exposing credentials in observability data.

**Conclusion:** refresh tokens allow combining **short-lived access tokens** with a **continuous user experience**, yet are themselves high-impact credentials that must be strictly controlled. In the opaque token model, the refresh grant issues new access tokens at the Authorization Server, while introspection helps the Resource Server verify the access token in use. Understanding this boundary—alongside rotation, revocation, scope/audience, caching, and fault tolerance—is fundamental to designing secure token authentication.

**Reference standards:** RFC 6749 (The OAuth 2.0 Authorization Framework, especially §1.5 and §6), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7662 (Token Introspection), RFC 8707 (Resource Indicators for OAuth 2.0), RFC 9449 (OAuth 2.0 Demonstrating Proof of Possession), and RFC 9700 (Best Current Practice for OAuth 2.0 Security).
