# Refresh Token Grant

## 1. The problem addressed by the refresh token grant

An OAuth 2.0 Client uses an **access token** to call APIs of a **Resource Server (RS)**. Access tokens should have a limited lifetime: if exposed, the window during which an attacker can exploit them is somewhat constrained. Yet if every access token expiration forced the user to re-authenticate and re-consent from scratch, the user experience would be disrupted.

The **refresh token grant** solves that problem: if the Authorization Server (AS) has issued a **refresh token** to the Client, the Client can present the refresh token to the **AS's token endpoint** to request a **new access token** without necessarily requiring renewed user interaction. This is a grant defined in OAuth 2.0, RFC 6749, section 6.

For example: a reporting application receives an access token living 10 minutes to read `orders-api`. After about 9 minutes, it exchanges the still-valid refresh token at the AS and receives a new access token. The user keeps working without logging in again every 10 minutes. If the user has withdrawn consent, the refresh token was revoked, the Client was disabled, or the grant is no longer valid, **the AS must deny re-issuance** per policy.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the result of a refresh token grant is usually a **new opaque access token**: a reference string that the RS cannot interpret on its own. The RS verifies the new token via **introspection (RFC 7662)** or an equivalent trusted mechanism, then checks scope, audience, and permissions on each resource. Refresh token grant and introspection belong to two separate communication paths.

| Concept | Where is it used? | Purpose |
| --- | --- | --- |
| **Access token** | Client → RS | Carries API access permissions for the granted duration |
| **Refresh token** | Client → AS, at token endpoint | Requests a new access token while the grant remains valid |
| **Authorization grant** | Managed by AS | Permissions and conditions serving as the basis for token issuance |
| **Introspection** | RS → AS | Queries status/metadata of an access token, does not issue new tokens |

A refresh token is **not a “long-lived” access token** and **must not be sent to an RS** to call APIs.

## 2. Conditions required to use the refresh token grant

A refresh token exists only if the AS **decides to issue** it in an appropriate OAuth flow; not every grant and not every Client has a refresh token.

For example, in Authorization Code Flow combined with PKCE:

1. The Client initiates the authorization flow and requests the needed scopes.
2. The AS authenticates the user, checks permissions, Client, and consent policy where applicable.
3. The Client receives an authorization code and exchanges it for an access token.
4. If policy allows, the AS **may additionally issue a refresh token** to the Client.
5. Thereafter, the Client uses `grant_type=refresh_token` to obtain a new access token.

A system's use of the `offline_access` scope to request long-term access capability is a convention in certain configurations, especially with OpenID Connect; **core OAuth 2.0 does not require all ASs to support or interpret `offline_access` identically**. Follow the specific AS's documentation and policies.

### Confidential Clients and public Clients

| Client type | Examples | Requirements on refresh |
| --- | --- | --- |
| **Confidential Client** | Web backend able to keep secrets | Authenticate Client via registered method (e.g., client secret, mTLS, or private-key JWT) and present refresh token |
| **Public Client** | Mobile apps, JavaScript code running in browsers | Cannot rely on embedded client secrets to authenticate like confidential Clients; AS must control token-to-Client binding and apply appropriate anti-replay measures |
| **Machine-to-machine with client_credentials** | Reporting service calling internal APIs under the app's own permissions | Typically requests a new access token by re-running `client_credentials`; refresh token is not the default mechanism for this grant |

**PKCE protects the authorization code exchange process**, and does not by itself guarantee a refresh token cannot be copied later. Protecting refresh tokens requires separate policies regarding storage location, lifetime, rotation, or sender-constraining.

## 3. Processing sequence from Client to Authorization Server

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Kho trạng thái token/grant
    participant R as Resource Server
    Note over C: Access token sắp hoặc đã hết hạn
    C->>A: POST /token với grant_type=refresh_token
    A->>A: Xác thực Client khi bắt buộc
    A->>S: Kiểm tra refresh token, ràng buộc Client, grant và scope
    S-->>A: Trạng thái hiện hành
    alt Refresh token và chính sách hợp lệ
        A->>S: Ghi access token mới, xử lý rotation nếu áp dụng
        A-->>C: access_token mới, expires_in, refresh_token mới nếu có
        C->>R: Gọi API với access token mới
        R->>A: Introspect nếu token opaque và dùng cơ chế này
        A-->>R: active và metadata được phép công bố
        R-->>C: Phản hồi sau kiểm tra quyền
    else Refresh token/grant không còn hợp lệ
        A-->>C: OAuth error, thường invalid_grant
        Note over C: Xử lý kết thúc phiên hoặc cấp quyền lại
    end
```

Key responsibilities:

- **Client:** knows when a new token is needed, protects the refresh token, sends only one appropriate refresh request per active session/token, and updates received tokens safely.
- **AS:** authenticates the Client when required, verifies the refresh token and grant, determines issuable scope/audience, issues new tokens, handles rotation, records audit logs, and returns the result.
- **RS:** verifies the **new access token** on every request and enforces API and data permissions. The RS never receives the refresh token.

Token issuance can produce opaque tokens or JWTs; **the refresh token grant is an issuance workflow**, not a token format.

## 4. Standard request at the token endpoint

Per RFC 6749, the Client calls the token endpoint over **HTTPS** using HTTP **POST**, placing data in an `application/x-www-form-urlencoded` body. Two required parameters for this grant:

- `grant_type=refresh_token`;
- `refresh_token`: the refresh token previously issued by the AS.

The `scope` parameter is **optional**. The requested scope, if present, **must not exceed the originally granted scope**. Requesting a different audience/resource, if supported by the AS via an extension mechanism (e.g., RFC 8707), is likewise subject to grant and policy limits.

### Example with a confidential Client

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=rt_example_1&scope=orders.read
```

`Authorization: Basic ...` here illustrates only one Client authentication method. In production systems, other AS-supported methods may be used. Never put `client_secret` in public source code or send credentials to URLs not belonging to a trusted AS.

### Example with a public Client

Some ASs allow a public Client to send its `client_id` identifier in the body alongside the refresh token:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example_public&client_id=mobile-app
```

This is an **AS-configuration-dependent example**; `client_id` in the request **does not by itself prove Client identity** as a secret. If the AS binds the refresh token to mTLS/DPoP or a sender key, the Client must present the corresponding proof per the agreed protocol. Do not unilaterally skip the binding step on the basis of “already having a refresh token”.

### How to construct a safe request

1. Obtain `token_endpoint` from trusted issuer configuration, never accepting arbitrary endpoints from user requests.
2. Use a form encoder library, avoiding manually concatenating tokens containing special characters into URLs.
3. Verify TLS/certificates; never automatically forward credentials across redirects to unknown hosts.
4. Send the refresh token **in the body of a protected request**, not in the query string.
5. Limit timeouts, retry counts, and response sizes; never write tokens, client secrets, or sensitive DPoP/mTLS proofs to logs.

## 5. How does the Authorization Server verify a refresh token?

The AS should not process `grant_type=refresh_token` under the rule “if the refresh token exists in the database, issue a new token”. It must decide based on current state, authorization constraints, and security policies.

| Check | Question to answer | If failed |
| --- | --- | --- |
| **Client authentication** | For this Client/grant type, did the caller authenticate as required? | Reject with appropriate error, such as `invalid_client` |
| **Refresh token exists** | Was the token issued by the AS, and is its format/lookup valid? | `invalid_grant` per contract |
| **Right Client** | Was the refresh token issued to the current Client? | Do not issue a new access token |
| **Still within lifetime** | Are the refresh token and session/grant within allowed lifetime, idle timeout, and absolute lifetime? | Do not issue a new token |
| **Not revoked/consumed** | Was the refresh token revoked, consumed by rotation, or locked by replay detection? | Reject and optionally trigger security event handling |
| **Sender constraint** | If the token is bound to a key/sender, is the proof valid? | Reject |
| **Current grant and policy** | Are the user, Client, consent, and access permissions still valid? | Reject or narrow permissions per policy |
| **New scope** | Is the requested scope within the originally granted range and still permitted? | Narrow/reject per policy, do not expand |
| **Audience/resource** | Is the new access token intended for an allowed API? | Do not issue token exceeding constraints |
| **Anti-abuse limits** | Are rate limits, suspicion flags, quotas, and session limits satisfied? | Block or require re-authentication per policy |

In OAuth 2.0, for Clients with issued credentials, the AS must **authenticate the Client when required** and ensure the refresh token belongs to that Client. The AS must not let one Client use another Client's refresh token, even when both Clients represent the same user.

### Processing model at the Authorization Server

```text
function refresh_token_grant(request, now):
    require request.grant_type == "refresh_token"
    client = authenticate_or_identify_client_by_policy(request)
    token = securely_lookup_refresh_token(request.refresh_token)

    if token missing or revoked or expired or consumed:
        return oauth_error("invalid_grant")
    if token.client_id != client.id:
        return oauth_error("invalid_grant")
    if token.sender_binding exists and !binding_matches_request():
        return oauth_error("invalid_grant")
    if grant_is_revoked_or_no_longer_acceptable(token.grant):
        return oauth_error("invalid_grant")

    scopes = permitted_scopes_intersection(
        request.scope if provided else token.granted_scopes,
        token.granted_scopes,
        current_policy
    )
    if requested_scopes_violate_grant_or_policy:
        return oauth_error("invalid_scope")
    audience = determine_allowed_audience(request, grant, current_policy)

    transaction:
        if rotating_refresh_tokens:
            assert token is still current and unconsumed
            invalidate_old_refresh_token_atomically()
            create_successor_refresh_token()
        create_new_access_token(scopes, audience, bounded_lifetime)

    return oauth_success(new_access_token, optional_new_refresh_token)
```

Pseudocode illustrates responsibilities and atomicity; it **is not executable production code or an RFC-mandated step-by-step internal procedure**. The AS must use appropriate transactions/conditional updates so it does not accept two competing requests simultaneously consuming a single-use refresh token.

## 6. Successful response and how the Client interprets the result

Example where the AS issues a new opaque access token and rotates the refresh token:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "otk_example_access_2",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read",
  "refresh_token": "rt_example_2"
}
```

The strings above are illustrative only, **not real usable tokens**.

| Field | Meaning | What should the Client do? |
| --- | --- | --- |
| `access_token` | New access token issued by AS | Use the new token when calling the right RS |
| `token_type` | Token usage type, e.g. `Bearer` | Present properly per token type |
| `expires_in` | Expected lifetime of the **new access token**, in seconds | Store expected expiry and set a reasonable renewal margin |
| `scope` (when present) | Permission scope of the new access token | Do not assign permissions outside the response or AS contract |
| `refresh_token` (when present) | New refresh token, possibly a replacement under rotation | Store/swap token per policy, protect as a long-lived credential |

In OAuth 2.0, **`access_token` and `token_type` are required fields in a successful token response**; `expires_in` is recommended and `refresh_token` may or may not appear depending on policy. Do not assume every refresh response returns a new refresh token, unless the system has agreed on a rotation mechanism with the AS.

When a new refresh token is present and the AS uses rotation, the Client must **replace token state consistently**. Do not keep both tokens as concurrently usable credentials if the old token has been invalidated by the AS. When the response omits a new refresh token, the Client must follow the AS contract for the active token; do not assume the old token was revoked or has infinite lifetime.

`expires_in` describes the **access token lifetime**, not “how much longer the refresh token can be used”. Lifetimes of the refresh token and grant are managed separately by the AS, and may depend on idle timeout, absolute lifetime, or revocation events.

## 7. Scope, audience, and permission constraints in the refresh token grant

Suppose the original grant for Client `orders-dashboard` has:

```text
granted scopes  = orders.read profile.read
allowed RS      = https://orders-api.example.test
client_id       = orders-dashboard
subject         = user-123
```

A refresh request asking for scope `orders.read` may be valid. A request asking for `orders.write` **must not expand the grant**. If permission `profile.read` has been revoked by policy, the AS must not re-issue it merely because the refresh token was created prior to the change.

| Request on refresh | What AS needs to evaluate | Outcome per policy |
| --- | --- | --- |
| No `scope` sent | Original grant limits and current permissions | May issue token within still-permitted range |
| `scope=orders.read` | Scope is within grant and still permitted | May issue token with narrower scope |
| `scope=orders.write` | Not in original grant | Do not expand permissions, typically `invalid_scope` error |
| Request access token for `billing-api` | Does the grant allow the new resource? | Do not issue token outside permitted audience/resource |
| Account/grant disabled | Permissions are no longer effective | Reject or require re-authorization flow |

**Scope** specifies operation groups; **audience** identifies the target receiving the token; **record-level permission** is a business decision of the RS. A token with `orders.read` and the right audience still does not implicitly grant viewing every order. Issuing a new token also does not replace authorization checks at the RS.

RFC 8707 defines the **resource indicator** parameter for systems supporting target RS specification. The AS must confirm the requested resource falls within authorized scope and policy, never accepting arbitrary audience changes just because the Client sent a new URL.

## 8. Refresh token rotation and reuse detection

If a refresh token is copied, an attacker may try using it to obtain new access tokens. **Refresh token rotation** reduces the value of a copy by **issuing a replacement refresh token and invalidating the previous token** once it is used successfully.

```text
Thời điểm ban đầu:    access_1 + refresh_1
Refresh hợp lệ lần 1: access_2 + refresh_2  (refresh_1 đã tiêu thụ)
Refresh hợp lệ lần 2: access_3 + refresh_3  (refresh_2 đã tiêu thụ)
Replay refresh_1:     từ chối; kích hoạt xử lý reuse theo chính sách
```

Per OAuth 2.0 requirements, when the AS **issues a replacement refresh token**, it may revoke the old token, and under refresh token rotation the old token needs to be invalidated to preserve single-use behavior. The AS should be able to link a **token family/grant** to respond when reuse of a consumed token is detected.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant A as Authorization Server
    participant X as Bên có token bị sao chép
    C->>A: Refresh bằng refresh_1
    A->>A: Đánh dấu refresh_1 đã dùng, cấp refresh_2
    A-->>C: access_2 + refresh_2
    X->>A: Dùng lại refresh_1
    A->>A: Phát hiện replay/reuse
    A-->>X: invalid_grant
    Note over A: Có thể revoke family/grant và yêu cầu xác thực lại
```

In OAuth 2.0 Security Best Current Practice (RFC 9700), refresh tokens issued to **public Clients** must be protected by **sender-constraining** or **rotation** to detect/prevent replay. Sender-constraining can use mTLS or DPoP if supported by AS and Client; besides the token, the corresponding key must also be protected. Rotation cannot rescue every scenario either: if an attacker uses the token before the legitimate Client, the Client may later be rejected, and the AS cannot always tell who the legitimate user is.

### Two cases requiring explicit design

**Two simultaneous refreshes:** multiple requests arriving at the Client in the same second may all try to refresh with `refresh_1`. If sent concurrently, one request succeeds while the others may be treated as reuse. The Client needs per-session **single-flight**, while the AS needs atomic state updates.

**Lost response:** the AS has consumed `refresh_1` and issued `refresh_2`, yet the connection drops before the Client receives the response. If the Client automatically retries `refresh_1`, the later request may be flagged as replay. The Client must handle per AS policy on retries, grace periods (if supported with security trade-offs), or prompting user re-authentication; **never assume retrying the same refresh token is safe**.

## 9. Concurrent renewal: Client and state store design

In a system with many API requests, an active refresh token needs to be managed like a **versioned** resource. If rotation is enabled, updating the new refresh token must be synchronized across requests, browser tabs, and backend instances that may concurrently serve one session.

Example **Client pseudocode**:

```javascript
// Chỉ minh họa single-flight trong một tiến trình.
// refreshAtAS() phải thực hiện HTTP POST, xác thực/binding đúng,
// và lưu refresh token mới một cách an toàn.
let inFlightRefresh = null;

async function getFreshAccessToken() {
  if (inFlightRefresh) {
    return inFlightRefresh;
  }

  inFlightRefresh = (async () => {
    const result = await refreshAtAS();

    // Cập nhật access token, expires_in, và refresh token thay thế
    // bằng giao dịch phù hợp. Không ghi log các credential.
    await persistNewTokenStateAtomically(result);
    return result.access_token;
  })();

  try {
    return await inFlightRefresh;
  } finally {
    inFlightRefresh = null;
  }
}
```

The example above **is not a complete OAuth library**: it does not yet handle tokens not near expiry, failed refreshes, multi-tab, multi-process, or race conditions during persistence. Across multiple processes or tabs, use per-session locks and conditional updates (such as compare-and-swap by token version), and avoid sharing refresh tokens across multiple users.

What must be guaranteed is that a second request **does not automatically send the old token after the first request succeeded**. When a refresh outcome is uncertain due to network error, do not leak the token or cause an infinite retry loop.

## 10. Expiration, revocation, logout, and the refresh token grant

When processing a refresh, the AS may reject even if the refresh token was previously valid:

| Event | Impact to consider |
| --- | --- |
| **Old access token expires** | Does not automatically expire the refresh token; Client can request a new token if refresh token and grant remain valid |
| **Refresh token expires** | Cannot use that token to refresh; requires a new grant/authorization when appropriate |
| **Refresh token revoked** | AS rejects use of the revoked token |
| **Grant/consent canceled** | AS does not issue new tokens from an invalidated grant |
| **Client locked or user disabled** | AS applies current policy, possibly invalidating related tokens as well |
| **Scope/role withdrawn** | Do not automatically re-issue withdrawn permissions on refresh |
| **Logout** | Client clears session state; when supported, requests AS to revoke related tokens/grants |
| **Replacement refresh token issued** | Old token may be invalidated under rotation policy; Client must use the new token |

RFC 7009 defines the **token revocation endpoint** to ask the AS to revoke a token; effects on related tokens depend on AS design and policy. Simply deleting the token at the Client **does not invalidate a stolen copy**. For high-risk cases, the system needs to link grants and revocation state with active access tokens.

**A successful refresh does not mandate immediately revoking old access tokens.** The old token may remain valid until expiry if the AS does not apply a policy revoking old access tokens; this matters when evaluating the usable window of an exposed token.

### Limiting refresh token lifetime

AS policy should define **absolute lifetime**, **idle expiration**, session limits, re-authentication requirements, and logout mechanisms. If using rotation, issuing a new refresh token **does not mean the session lifetime is extended infinitely**. The original grant lifetime and new time bounds must be evaluated per current policy.

## 11. Refresh token grant with opaque access tokens and introspection

Suppose the AS returns a new opaque token:

```json
{
  "access_token": "otk_example_access_2",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
```

The Client sends `otk_example_access_2` to `orders-api`. The RS receiving an opaque value **does not parse it locally** to confirm scope, user, or expiration. It can call the introspection endpoint:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=otk_example_access_2&token_type_hint=access_token
```

The AS may return (illustrative only):

```json
{
  "active": true,
  "client_id": "orders-dashboard",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

The RS must check that `active` has exact boolean type and is `true`, check issuer, audience, and lifetime conditions per contract, route scope, and record permissions. **Never reuse the introspection result of the old access token for the new access token**: the two values are two objects requiring independent verification.

If the AS revokes the token, a fresh introspection may return `{"active": false}`. An RS caching positive results may only see the change after TTL expires or an invalidation arrives. TTL must be bounded by `exp` if present and by the revocation latency budget. The Client **cannot use a refresh token to force the RS to extend the old access token's validity**.

### Compared to JWT access tokens

When the AS issues a new JWT access token, the RS can typically verify signature and claims locally using trusted keys instead of introspecting every request. Even so, the RS must still check issuer, audience, expiration, scope, and data permissions; early revocation may require an additional state check. **The refresh token grant is an OAuth 2.0 issuance step regardless of whether the new access token is opaque or JWT.**

## 12. Handling errors from the token endpoint

An invalid refresh request typically receives an error JSON from the AS per RFC 6749. Example of an expired/invalid refresh token:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

Typical cases:

| Error/situation | Meaning | Suggested behavior at Client |
| --- | --- | --- |
| `invalid_grant` | Refresh token expired, revoked, wrong Client, or invalid grant | Stop using this refresh token; initiate re-authorization when needed |
| `invalid_client` | Client authentication failed or Client not authenticated as required | Check credential/binding config; do not retry infinitely |
| `invalid_scope` | Requested scope invalid, exceeds permissions, or unacceptable | Fix scope or run proper authorization flow |
| `unsupported_grant_type` | AS does not support `refresh_token` grant at this endpoint/config | Check Client registration and permitted grants |
| `unauthorized_client` | Client not allowed to use this grant | Check AS/Client policy; do not attempt to bypass |
| `invalid_request` | Missing/wrong parameter, bad encoding, duplicate parameters | Fix request |
| Timeout, connection loss, HTTP `5xx` | Unknown whether AS already consumed the refresh token | Do not blindly retry a token that may have been consumed by rotation |

**Do not equate `invalid_grant` with AS outage errors.** A legitimately rejected token usually requires user re-authentication/re-authorization; infrastructure errors require reporting service health and following retry policy. For confidential Clients using HTTP Basic, the AS may return `401` with an appropriate `WWW-Authenticate` when Client authentication fails.

### Retrying API requests after refresh

A Client might receive `401 invalid_token` from the RS due to an expired access token and try refreshing for a new token. However, not every `401` is caused by expiration; the token might have the wrong audience or be revoked by policy. Only attempt renewal on appropriate signals and limit attempts.

In particular, **do not automatically resend state-mutating requests when uncertain whether the prior request was already processed**. For operations like creating orders/payments, an idempotency key or status verification is needed before retrying. `403 insufficient_scope` does not turn into higher permissions simply by refreshing.

## 13. Protecting refresh tokens and fault tolerance

A refresh token is a **high-value credential**, because it can mint new access tokens. A 10-minute access token does little good if the refresh token is leaked and usable for many days.

### Storage and transport channels

- **Backend/confidential Client:** store refresh tokens in encrypted or access-controlled secret storage, restrict processes allowed to read them, and control backups.
- **Mobile apps:** use OS-supported secure storage, Authorization Code + PKCE, and appropriate AS policies; still account for compromised devices.
- **Browser:** consider a backend-for-frontend architecture to keep refresh tokens server-side; if a public browser Client directly receives refresh tokens, it must comply with AS requirements, defend against XSS, and use appropriate rotation or sender-constraining.
- **All Clients:** use HTTPS; never place tokens in URLs, logs, traces, crash reports, analytics, or error messages. Limit storage duration and permission scope.

### When the AS is unavailable

If the token endpoint times out/`5xx`:

1. Separate **authentication/authorization errors** from **network/infrastructure errors**, to avoid forcing mass user re-logins when the AS is merely experiencing an outage.
2. Apply timeouts, concurrency limits, and backoff/jitter per contract; avoid a **retry storm**.
3. With rotation, recognize that **a request without a response may have already succeeded at the AS**. A supported recovery procedure is needed, rather than unconditionally reusing the old refresh token.
4. If the old access token is still valid, the Client may use it **within its remaining lifetime and permitted scope**; never extend `exp` or fabricate a new token.
5. When no valid access token remains and refresh is impossible, stop calling APIs and report that the session/service is temporarily unavailable per policy.

In cases where the RS uses introspection to verify opaque access tokens, another outage can happen: the RS cannot reach the AS even though the Client already holds a token. Without valid verified metadata, the RS must **fail closed**. Do not use the refresh token grant to “work around” an introspection outage; those are two mechanisms solving two different problems.

## 14. Checklist for implementing and testing token issuance via refresh

| Test scenario | Expected observation |
| --- | --- |
| Unexpired refresh token, right Client, valid grant | AS issues new access token with accurate lifetime and scope |
| Missing `grant_type` or missing `refresh_token` | AS rejects invalid request |
| Confidential Client authenticates wrongly | AS does not issue token, returns appropriate auth error |
| Refresh token belongs to another Client | AS does not issue token to current Client |
| Expired/revoked refresh token | AS rejects, does not issue access token |
| Grant or account lost permissions | AS does not re-issue withdrawn permissions |
| Requested scope exceeds initial scope | Do not grant permissions beyond grant; appropriate error |
| Requested audience disallowed | Do not issue token usable at wrong RS |
| Single-use rotation | Old token consumed, Client switches to new token |
| Replay of old refresh token | AS rejects and enforces reuse detection policy |
| Two concurrent refresh requests | Do not create two valid refreshes violating policy; Client has single-flight |
| Lost refresh response | Do not blindly retry token that may have been consumed |
| AS timeout or HTTP 5xx | Client stops/retries with controls, without leaking credentials |
| New opaque access token issued | RS properly introspects new token, checking `active`, audience, scope, and data permissions |
| Revocation when RS has introspection cache | Delay before RS stops accepting stays within security budget |
| Renewal when session hits absolute lifetime | AS rejects per limit, does not extend session infinitely |

Useful metrics include refresh success rate, errors by `invalid_grant`/`invalid_client`/`invalid_scope`, token endpoint latency p50/p95/p99, rotation reuse rate, concurrent refresh requests per session, time for AS to issue new access tokens, and latency for RS to accept new tokens. **Never record raw refresh tokens or access tokens in metrics or logs.**

## 15. Practice scenario: reporting application in a 45-minute session

Suppose the AS issues to a user:

```json
{
  "access_token": "otk_report_A",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "reports.read",
  "refresh_token": "rt_report_1"
}
```

The token is intended for `https://reports-api.example.test` per AS policy. The Client wants to maintain a 45-minute session if the user and grant remain valid:

| Illustrative timestamp | Event | Action |
| --- | --- | --- |
| 09:00 | Client receives token A, 10-minute lifetime | Protect token, record expected expiration timestamp |
| 09:09 | Token A near expiry | Only one refresh request uses `rt_report_1` |
| 09:09 | AS verifies grant and rotation | Issues token B, may issue `rt_report_2` |
| 09:10 | Client calls RS with token B | RS verifies token B via introspection and checks `reports.read` |
| 09:20 | Admin withdraws report-viewing permission | AS updates permissions/grant, applies revoke when needed |
| 09:29 | Client uses remaining refresh token to request new token | AS must not re-issue withdrawn `reports.read` permission |
| 09:45 | User logs out | Client clears tokens and requests revoke per policy if AS supports it |

Timestamps are examples only, not standard values. If token B was issued before permission revocation and the RS caches `active: true`, **the RS may notice slowly**, depending on TTL, invalidation, and state sync. Hence, **token issuance controls and token verification are two parts that must be evaluated together**.

To solve the exercise, answer: (1) after 09:20, which refreshes must the AS reject or narrow; (2) what must the RS do upon receiving a token issued prior to revocation; (3) what happens if the Client receives an incomplete refresh response at 09:09; (4) how does operations measure actual revocation time?

## 16. Common misconceptions

1. **“The refresh token grant extends the old access token itself.”** No. It asks the AS to **issue a new access token**.
2. **“Every Client is issued a refresh token.”** No. Token issuance depends on grant type, Client, and AS policy.
3. **“A refresh token is used to call APIs when the access token expires.”** No. Refresh tokens go only to the AS's token endpoint.
4. **“Just having a refresh token means the AS must issue a new token.”** No. The AS still verifies Client, grant, lifetime, rotation, scope, and current permissions.
5. **“Refreshing can request any additional scope.”** No. Requested scope must not exceed the granted authorization.
6. **“Issuing a new refresh token means the Client can keep the old one as a backup.”** Not if the AS applies rotation that invalidates the old token.
7. **“On network error, infinitely retry the old refresh token.”** No. The AS may have already consumed the old token before the response was lost.
8. **“If the new access token is opaque, the RS can skip introspection because a refresh just succeeded.”** No. The RS must verify the new token via a trusted mechanism.
9. **“A successful refresh means the old access token was revoked.”** Not necessarily; AS policy decides this.
10. **“Adding lifetime to the introspection cache helps extend the session.”** False. Caching only holds verified state; it does not alter `exp` or token permissions.

## 17. Self-check questions

1. In the refresh token grant, which request parameters are required per RFC 6749?
2. Why must the token endpoint authenticate confidential Clients and ensure the refresh token belongs to that exact Client?
3. Does `expires_in` in a token response describe the lifetime of the access token or the refresh token?
4. If the Client wants to change `scope=reports.read` to `reports.write` on refresh, what should the AS check?
5. How does refresh token rotation help detect replay? Why are atomic updates needed?
6. Why can two concurrent refresh requests cause a session to be rejected?
7. What should be done when the AS already consumed the refresh token yet the response was lost?
8. How does the RS verify a new opaque access token after the Client refreshes successfully?
9. If a user loses permissions mid-session, at which points must the AS and RS coordinate?
10. How must `invalid_grant` be distinguished from an AS timeout to avoid wrong retries or false logouts?

**Remember:** The **refresh token grant** is the mechanism by which a **Client sends a refresh token to the Authorization Server's token endpoint to request a new access token** within still-permitted authorization bounds. The AS must verify the **Client, refresh token, grant, lifetime, revocation status, scope, audience, and security constraints**, while managing rotation/reuse per policy. With **opaque access tokens**, the Resource Server still verifies the new token via introspection or an equivalent trusted mechanism; caching and error handling must ensure withdrawn permissions do not continue being accepted beyond security limits.
