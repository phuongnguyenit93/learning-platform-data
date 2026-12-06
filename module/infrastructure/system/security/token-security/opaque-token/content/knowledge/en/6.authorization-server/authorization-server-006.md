# Issuing Refresh Tokens

In OAuth 2.0, the **Authorization Server (AS)** is the component that issues and manages tokens after verifying the authorization grant, identity, or corresponding authorization conditions. A **refresh token** is a credential that the Authorization Server *may* issue to a client so the client can request a **new access token** without repeating the entire authorization flow every time an access token expires.

The key point to understand about **issuing refresh tokens** is: *not every client or every authorization grant receives a refresh token*. The Authorization Server must decide based on client type, login session characteristics, permission scope, risk level, security policy, and the ability to prevent token theft or reuse.

For systems using **opaque access tokens**, refresh tokens help maintain access over time, while the Resource Server verifies **access tokens** via **introspection**. These two processing paths are separate: refresh tokens are sent only to the **Authorization Server's token endpoint**; the Resource Server does not need to know the refresh token and must not accept it to call business APIs.

## 1. Why does the Authorization Server issue refresh tokens?

Access tokens typically have short lifetimes to limit the impact of exposure. For example, an orders API may accept an opaque access token for 10 minutes. If the app forces the user to sign in and re-consent every 10 minutes, the experience is disrupted.

The Authorization Server can issue refresh tokens to:

- **Maintain usage sessions:** the client requests a new access token when the old one expires or is near expiration.
- **Limit access token exposure window:** short-lived access tokens can still be used alongside sessions managed via refresh tokens.
- **Apply centralized control:** the AS can reject renewal when the grant is revoked, the account is locked, the client is no longer valid, or the session exceeds policy limits.
- **Re-evaluate scope and resources:** when issuing a new access token, the AS can determine permissions still allowed under the grant and current policy.
- **Monitor risk:** the AS can detect refresh token reuse, anomalous transactions, or violations of token-holder bindings.

However, refresh tokens also **increase the duration and opportunity for an attacker to exploit a stolen credential**. If an attacker holds a valid refresh token, they can request many new access tokens during the window the AS still accepts that token. Thus, issuance policy must match security objectives instead of assuming every app gets a refresh token by default.

### Distinguishing token types

| Attribute | Opaque access token | Refresh token | ID token in OIDC |
|---|---|---|---|
| Purpose | Allows client to call APIs per scope and audience | Allows client to request a new access token | Represents user authentication result for an OIDC client |
| Intended recipient | Resource Server | Token endpoint of the Authorization Server | Client that requested OIDC sign-in |
| Common verification | API calls introspection provided by AS | AS looks up/verifies token and grant | Client verifies signature and OIDC claims |
| Format | Can be opaque or JWT | Typically opaque; OAuth 2.0 does not mandate one format | Typically JWT per OIDC |
| Lifetime | Usually short | May be longer, but must have policy limits | Depends on auth session and OP policy |

**Do not send refresh tokens to the Resource Server.** Even though a refresh token is also an opaque string, it is not an opaque *access token*. Misusing token roles can turn a sensitive credential into data that gets logged or forwarded unexpectedly.

## 2. Conditions for the Authorization Server to decide issuance

RFC 6749 permits the Authorization Server to issue refresh tokens, but **does not require it**. The decision should pass through specific policy layers.

### 2.1. Grant type and intended use

| Scenario | Should a refresh token be issued? | Reason |
|---|---|---|
| Web/backend app using Authorization Code, needing a session longer than access token | May issue when client and session bindings are appropriate | Client needs to renew access tokens while grant remains valid |
| Native/mobile app using Authorization Code + PKCE | May issue if AS has suitable RT protection mechanisms | App stores credentials on device; must prevent reuse |
| SPA running in browser | Evaluate strictly; prefer BFF architecture when appropriate | Refresh tokens in JavaScript face XSS and token loss risks |
| Client Credentials Grant | Typically do not issue refresh tokens | Client can authenticate itself with token endpoint to request a new access token |
| OIDC flow requiring access when user is offline | May issue per offline access policy and consent | Not every `offline_access` request is approved |
| Client only needs an API briefly | May deny issuance | Reduces number of long-lived credentials needing protection |

**PKCE protects the authorization code**, not the refresh token after the client receives it. Public clients like native apps or SPAs cannot prove secrecy with a `client_secret` packaged inside the app.

OAuth 2.0 Security Best Current Practice (RFC 9700) recommends assessing risk before issuing refresh tokens and requires appropriate replay prevention for **public clients**. An implementation can choose **refresh token rotation** or **sender-constrained refresh tokens**; both approaches are explained below.

### 2.2. Is the client allowed to hold a refresh token?

The AS needs to know which client is requesting and how the client can protect tokens:

- **Confidential client:** backend capable of protecting credentials server-side and authenticating with the AS. The AS must still protect the RT and bind it to the issued client.
- **Public client:** native app or client-side code. The AS must not trust the secrecy of client code; rotation or sender constraint is needed to detect/limit replay.
- **Untrusted client or no need for session persistence:** the AS can omit issuing a refresh token, even when the authorization code is successfully exchanged for an access token.

This is a **separate issuance policy**. A client being eligible to receive an *access token* does not guarantee it is eligible to receive a *refresh token*.

### 2.3. Permitted scope, audience, and grant

A refresh token must be bound to **approved permissions**. For instance, the user grants `orders-web` the `orders:read` permission for `Orders API`:

- The AS can issue a refresh token for this grant if policy permits.
- The client can use the RT to request new access tokens for `orders:read` within the permitted resources.
- The client **must not** use that RT to elevate itself to `orders:write` or switch to an unauthorized `Payments API`.

The AS must bind the refresh token to the **consented/permitted scopes and Resource Servers**. A new token must not have a scope exceeding the original grant or current policy. When user permissions change, the AS can **reduce scopes**, deny refresh, or require re-authorization per policy.

### 2.4. Account status, consent, and risk

Before issuing an RT, the AS can check:

1. The newly created grant is valid, and the authorization code is unexpired and unused.
2. Client and redirect URI/PKCE satisfy the authorization request policy.
3. The user has authenticated at the required level; sensitive operations may require re-authentication or MFA.
4. Consent and access rights for the client/resource match and are not blocked.
5. Account, organization, or device is not locked; session does not exceed risk limits.
6. Client has storage and RT usage mechanisms satisfying credential protection policies.

With OpenID Connect, the `offline_access` scope relates to access when the user is not present. The OpenID Provider's policy and consent rules still govern whether to issue an RT. Do not assume that merely adding the string `offline_access` to a request forces the AS to return a refresh token.

## 3. Refresh token issuance flow after Authorization Code + PKCE

This is the typical flow: the user signs in and authorizes the client; the client receives an authorization code, exchanges the code for an access token, and **may** receive a refresh token.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant A as Authorization Server (có thể tích hợp IdP)
    participant D as Grant/Token Store
    participant R as Resource Server
    U->>C: Mở ứng dụng và đăng nhập
    C->>A: /authorize + scope, resource, state, PKCE
    A->>U: Xác thực, MFA/consent nếu cần
    U-->>A: Hoàn tất xác thực và đồng ý
    A-->>C: Authorization code + state
    C->>A: POST /token (authorization_code, code_verifier)
    A->>A: Kiểm tra code, client, PKCE, redirect_uri, grant
    A->>A: Quyết định có cấp refresh token không
    A->>D: Tạo AT, tùy chính sách tạo RT và lưu ràng buộc
    D-->>A: Giao dịch lưu token/grant thành công
    A-->>C: access_token + expires_in + refresh_token nếu được cấp
    C->>R: GET /orders + Bearer opaque access token
    R->>A: Introspect access token
    A-->>R: active, aud, scope, exp
    R-->>C: Kết quả API theo quyền đã kiểm tra
    Note over C,A: Sau này client gửi RT vào /token để xin AT mới
```

**Steps the AS must ensure:**

1. Authorization code is bound to client, redirect URI, and PKCE; the AS verifies them before issuing tokens.
2. Authorization code is single-use; repeated code-exchange requests must be rejected or handled per safe policy.
3. Access token is issued per grant, audience/resource, and actually permitted scope.
4. Refresh token issuance rules are evaluated separately and may result in **not issuing**.
5. If issued, the AS generates a high-entropy RT string, binds it to the client/grant, and stores metadata before returning the result.
6. Token response is sent over TLS, avoiding unintended caching; the client stores tokens in an appropriate secure area.

### 3.1. Token response with a refresh token

Example of a **confidential client** authenticating via HTTP Basic. Placeholders in `<...>` are not real credentials:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-verifier>
```

Illustrative response when the AS issues an **opaque access token and refresh token**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT-opaque-random-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "RT-opaque-random-value"
}
```

`expires_in=600` is the **access token** lifetime of 600 seconds in the example; it **does not define the refresh token's lifetime**. OAuth 2.0 does not mandate a uniform RT lifetime field in the token response. The AS can enforce an absolute lifetime and inactivity timeout in separate policies/metadata.

The AS may also return the same response **without `refresh_token`**:

```json
{
  "access_token": "AT-opaque-random-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

This can occur when the client is not allowed to hold an RT, the grant needs no renewal, or security policy refuses issuance. The client **must not** assume a response missing an RT is a protocol error.

### 3.2. Issuance in OIDC

When an Authorization Server also serves as an OpenID Provider, the response may additionally contain an **ID token** for sign-in. An ID token does not replace an access token for calling APIs, nor does an ID token replace a refresh token. The client must verify the ID token per OIDC rules, while the Resource Server verifies the access token under a separate contract.

## 4. Designing refresh token identifiers and state at the Authorization Server

Refresh tokens are typically designed as **random opaque strings** with high unpredictability. The AS looks up the corresponding record to determine whether the token belongs to a valid client/grant and is still usable to request a new access token.

An illustrative record structure:

| Server-side field | Meaning | Security notes |
|---|---|---|
| `token_hash` | Lookup key for the RT string | Prefer appropriate HMAC/hash for high-entropy random tokens; avoid storing raw RTs unnecessarily |
| `client_id` | Client issued the RT | Verify binding when RT is used |
| `grant_id` | Authorization grant represented by the RT | Used to check consent, revocation, and permission policies |
| `subject_id` | Related user/subject if any | Do not infer identity solely from email |
| `scope` | Permission boundary of the grant | Do not let refresh elevate beyond scope |
| `resources` / `audiences` | Approved resources | Block issuing ATs for Resource Servers outside the grant |
| `issued_at` | Issuance timestamp | Used to check token/session age |
| `absolute_expires_at` | Absolute expiration timestamp | Do not extend automatically due to rotation |
| `idle_expires_at` | Expiration timestamp from inactivity | Updated per policy and valid activity |
| `family_id` | Group of RTs in the same lifecycle/grant | Detects replay and revokes replacement tokens |
| `status` | ACTIVE, CONSUMED, REVOKED, EXPIRED… | Atomic state transitions |
| `sender_binding` | Holder key/certificate identifier if any | Enforce proof verification per supported protocol |

This is a **design model**, not a mandatory RFC schema. The AS can implement it with a relational database, key-value store, or another model, provided it maintains consistency of issuance and revocation states.

### 4.1. Generating sufficiently unpredictable tokens

The Authorization Server must use a **cryptographically secure random number generator (CSPRNG)** to create credentials with sufficient entropy; for example, 32 random bytes (256 bits of entropy) encoded in Base64URL is a common design choice. Do not construct refresh tokens solely from user IDs, timestamps, sequential numbers, or predictable values.

When using an opaque RT, **there is no need to place sensitive claims into the token string itself**. The AS stores metadata server-side, reducing the information readable by anyone holding the token. However, an RT remains a bearer credential if not bound to its holder; an RT leak is still a security incident.

### 4.2. Persisting tokens and returning responses consistently

The issuance path should bind consuming the authorization code, creating the grant/token, and persisting state into a consistent transaction or workflow. The AS should not return a refresh token and only attempt to save the record in an unguaranteed step, because the client might receive a credential that the AS cannot subsequently verify.

The AS can retain a **hash or HMAC of the RT** for lookup. With random strings of sufficiently high entropy, storing a keyed fingerprint controlled by the server reduces exposure risk if data is leaked. HMAC keys, backups, token store access permissions, and audit events all require commensurate protection.

## 5. Lifetime limits: access tokens and refresh tokens

An RT issuance policy typically defines **three distinct timeframes**:

- **Access token lifetime:** e.g., 10 minutes; limits usage duration of an opaque access token while unrevoked.
- **Refresh token absolute lifetime:** e.g., 7 days from when the grant/session was issued; expires even if the RT was validly used during that period.
- **Refresh token inactivity lifetime:** e.g., expires if 24 hours pass without a valid refresh, depending on policy.

The values above are **illustrative examples**, not mandatory OAuth 2.0 numbers.

Example:

```text
09:00 ngày 01: AS cấp AT1 (10 phút) và RT1 (absolute 7 ngày; idle 24 giờ)
09:08 ngày 01: Client dùng RT1 xin AT2; nếu rotation bật, AS cấp RT2
09:08 ngày 01: RT1 chuyển thành CONSUMED
09:08 ngày 01: Inactivity deadline được cập nhật nếu chính sách cho phép
09:00 ngày 08: Grant/RT family đạt absolute deadline -> không refresh tiếp
```

**Rotation does not mean the session is extended indefinitely.** When issuing RT2, the AS should preserve the absolute limit of the approved grant/family, unless there is a truly valid new authorization flow. Do not turn the access token's `expires_in` into the RT's expiry.

Sensitive systems can enforce shorter limits, require re-authentication based on risk, or limit the number of sessions/devices. The AS needs a mechanism to clean up expired records while retaining data needed to detect replay for an appropriate period.

## 6. Protecting refresh tokens: rotation and sender constraints

This is what determines whether **issuing** refresh tokens to public clients is acceptable.

### 6.1. Refresh token rotation

With rotation, each time a client uses a valid RT, the AS issues a new RT and **invalidates the old RT**:

```text
AS cấp RT1 (ACTIVE)
Client: refresh(RT1) -> AS cấp AT2 + RT2
AS: RT1 = CONSUMED, RT2 = ACTIVE
Client: refresh(RT2) -> AS cấp AT3 + RT3
AS: RT2 = CONSUMED, RT3 = ACTIVE

Nếu có refresh(RT1) hoặc refresh(RT2) sau khi chúng đã CONSUMED:
  nghi ngờ replay -> từ chối, điều tra và xử lý token family theo chính sách.
```

The AS stores the relationship between RTs in a **token family**. When seeing an already-used RT submitted again, the AS usually cannot tell which request belongs to the legitimate user and which belongs to an attacker. Therefore, the safe reaction is usually to **revoke the active RT in the family** and require re-authorization.

Rotation **cannot prevent the first use of a stolen RT**. It mainly helps detect reuse and limit continued use of old tokens. Hence, client storage and anomaly monitoring remain critical.

### 6.2. Sender-constrained refresh tokens

In this mechanism, the AS accepts an RT only when the caller proves possession of a key/certificate bound to the token, such as DPoP or mTLS when properly implemented per protocol. An attacker possessing only the RT string without the corresponding key will have greater difficulty using the token.

The AS must **verify proof of possession** on every refresh, check proof replay if required by protocol, and verify the binding saved when the RT was issued. `client_id` alone does not prove possession for a **public client**.

**According to RFC 9700**, refresh tokens issued to public clients need to use **rotation or sender constraints** to detect replay. The AS can combine both. A protection policy must be defined per client type and fully implemented before issuing RTs.

### 6.3. Avoiding race conditions and self-inflicted revocations

An app with multiple requests concurrently noticing an expired AT might send two refresh requests with the **same RT1**:

```text
Request A: refresh(RT1) -> thành công, nhận RT2
Request B: refresh(RT1) -> RT1 đã CONSUMED -> replay nghi ngờ
```

The system must handle both sides:

1. **Client:** use single-flight refresh (one refresh request per session/grant); other requests wait for the result and use the new AT.
2. **AS:** check `ACTIVE` state and transition to `CONSUMED` inside an atomic transaction or compare-and-swap; never let two requests both receive valid replacement RTs from one old RT.
3. **On timeout:** the client might not know whether the first request already issued RT2; do not infinitely retry the same RT1. Any duplicate-request handling mechanism must be explicitly designed so it does not disable replay detection.

Especially with multiple AS instances, consistent data storage is required: one instance must not continue accepting RT1 after another instance has used RT1 to issue RT2.

## 7. Refreshing after issuance: what does the AS verify?

Once the client holds an RT, it calls the **refresh token grant**:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token-RT1>&scope=orders%3Aread
```

This is an illustrative request from a **confidential client**. Public clients follow the identification and token-protection methods supported by the AS, without using a client secret assumed to be secret.

The AS must verify:

1. Client is identified/authenticated according to its type and appropriate token endpoint permissions.
2. RT exists, belongs to the right client, is in a usable state, and is unexpired.
3. Authorization grant has not been revoked; consent and resource permissions remain appropriate.
4. If using sender constraints, proof matches the stored binding.
5. If using rotation, RT has not been consumed; if already consumed, apply replay policy.
6. Requested scope does not exceed grant scope; requested resource/audience for the access token is allowed.
7. Other policies such as locked account, session expiry, or risk changes are enforced per system contract.

A response when rotation succeeds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT2-opaque-random-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "RT2-new-random-value"
}
```

The Authorization Server **may or may not issue a new RT**, depending on the provider's policy. If the AS enables rotation, the client must replace the old RT with the new RT immediately after receiving a successful response, using consistent storage.

## 8. Pseudocode on the Authorization Server side: issuance and rotation

The following snippet is **architectural pseudocode**, not code to deploy directly. Function names and states are for logic illustration only; real implementations must add request origin checks, transaction error handling, replay/sender-constraint checks, and secure storage.

### 8.1. Issuance decision after exchanging the authorization code

```text
exchange_authorization_code(request):
    client = authenticate_or_identify_client(request)
    grant = validate_and_consume_code_atomically(
        client,
        request.code,
        request.redirect_uri,
        request.code_verifier
    )

    permissions = evaluate_current_authorized_scopes_and_resources(grant)
    access_token = issue_opaque_access_token(
        client, grant, permissions, short_lifetime_policy
    )

    response = access_token_response(access_token)

    if should_issue_refresh_token(
        client_type=client.type,
        grant_type="authorization_code",
        user_session=grant.session,
        permissions=permissions,
        client_security_posture=client.security,
        risk_policy=current_risk_policy
    ):
        rt_secret = secure_random_token()
        save_refresh_token_record(
            token_hash=protected_hash(rt_secret),
            client_id=client.id,
            grant_id=grant.id,
            scope=permissions.scope,
            resources=permissions.resources,
            absolute_expiry=policy_absolute_expiry(grant),
            idle_expiry=policy_idle_expiry(grant),
            status="ACTIVE",
            sender_binding=client.sender_binding_if_any
        )
        response.refresh_token = rt_secret

    COMMIT_TOKEN_AND_GRANT_TRANSACTION
    return response
```

**Note:** the "consume authorization code" step and persisting token/grant info must be consistent; do not return success before token issuance data is committed. If policy declines an RT, an access token can still be issued if the grant and client meet conditions.

### 8.2. Refreshing with refresh token rotation

```text
refresh(request):
    client = authenticate_or_identify_client(request)
    rt_hash = protected_hash(request.refresh_token)

    BEGIN TRANSACTION
        rt = lookup_and_lock(rt_hash)

        if rt is missing:
            ROLLBACK
            return invalid_grant

        if rt.status == "CONSUMED":
            revoke_active_refresh_tokens_in_family(rt.family_id)
            COMMIT
            audit_suspected_replay(rt.family_id)
            return invalid_grant

        if rt.status != "ACTIVE" or is_expired(rt):
            ROLLBACK
            return invalid_grant

        if rt.client_id != client.id or is_grant_revoked(rt.grant_id):
            ROLLBACK
            return invalid_grant

        if not verify_sender_binding_if_required(rt, request):
            ROLLBACK
            return invalid_grant

        permissions = enforce_grant_scope_and_resource_limits(
            rt.grant_id, request.scope, request.resource
        )
        if not permissions.allowed:
            ROLLBACK
            return invalid_scope_or_invalid_grant_per_policy

        next_rt_secret = secure_random_token()
        mark_consumed(rt)
        save_next_active_refresh_token(
            token_hash=protected_hash(next_rt_secret),
            family_id=rt.family_id,
            absolute_expiry=rt.absolute_expiry,
            permissions=permissions
        )
        next_at = issue_opaque_access_token(
            client, rt.grant_id, permissions, short_lifetime_policy
        )
    COMMIT

    return {access_token: next_at, refresh_token: next_rt_secret}
```

The pseudocode above illustrates **rotation** and storing a token family. In real products, client authentication checks must follow protocol; if client authentication fails, the AS may return `invalid_client` instead of `invalid_grant`. Mechanisms tracking consumed RTs should retain them long enough to detect replay, while not storing excessive sensitive data unnecessarily.

For a refresh request that the AS committed successfully yet lost connection before the client received RT2, the client may still hold only the consumed RT1. This is a **fault-recovery** issue needing its own policy: it must not be solved by allowing unlimited reuse of RT1.

## 9. Revoking refresh tokens and relationship to opaque access tokens

The AS should support terminating grants/sessions and revoking RTs and related access tokens per security policy. OAuth 2.0 Token Revocation (RFC 7009) describes the revocation endpoint for clients to request token revocation.

Example of a client revoking a refresh token:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-RT1>&token_type_hint=refresh_token
```

**Distinguish two effects:**

- **RT revoked:** the RT can no longer be used to issue new access tokens.
- **Already-issued access tokens:** may still be accepted by APIs until expiration **unless** the AS also revokes them and the Resource Server checks revocation status.

With **opaque access tokens**, the Resource Server can call introspection and receive:

```json
{"active": false}
```

However, when the API has cached `active: true`, it may continue using stale data until the TTL expires. A policy like "logout invalidates all APIs within 5 seconds" is feasible only if both the AS and Resource Server support **revocation synchronization, cache TTL caps, and/or active invalidation** accordingly.

When a user changes password or is locked at the Identity Provider, the AS must decide whether already-issued grants/RTs are revoked. **Account status changes do not implicitly invalidate every token** without a state-linking mechanism.

## 10. Distinguishing errors when issuing and using refresh tokens

| Scenario | Handling point | Typical error/behavior | Resolution |
|---|---|---|---|
| Client is not issued RT per policy when exchanging code | Token endpoint | Returns access token **without** `refresh_token` field | Client uses AT until expiry, re-authorizes when needed |
| Authorization code expired or already used | Token endpoint | `invalid_grant` | Stop exchanging with the old code |
| Confidential client authenticates wrongly | Token endpoint | `invalid_client` | Fix configuration/credentials; do not confuse with locked user |
| RT does not exist, expired, or revoked | Token endpoint | `invalid_grant` | Stop refreshing with old token; re-run authorization flow |
| RT already CONSUMED due to rotation | Token endpoint | Reject, investigate replay, and possibly revoke family | Client must re-login/re-authorize per policy |
| Scope request exceeds grant | Token endpoint | Reject, potentially `invalid_scope` depending on context | Do not elevate permissions via refresh grant |
| Token endpoint timeout or 5xx | Token endpoint/AS | Transient error, transaction status may be unknown | Bounded retry and handle consumed RT; do not assume token invalid |
| AS issues RT yet client fails to persist token | Client storage | Client lacks reliable RT state | Handle session safely, avoid reusing old RT after rotation |
| Resource Server receives RT instead of AT | Resource Server | Reject wrong credential type | Accept only access tokens for APIs |

**Service errors do not mean the token is invalid.** Returning `invalid_grant` for every timeout or 5xx will make clients wipe valid sessions and cause mass re-logins. Conversely, the AS must not allow an unverified refresh request merely because the datastore is temporarily unreachable.

## 11. Client security and refresh token storage

The AS decides whether to issue RTs partly based on how the client holds credentials:

| Environment | Recommendation | Remaining risks |
|---|---|---|
| Server-side web/BFF | Keep RT on backend, protected by access control/encryption; browser keeps `HttpOnly`, `Secure`, `SameSite` session cookie per policy | Server compromise or session hijacking; still need CSRF/XSS defenses |
| Native/mobile | Store RT in appropriate Keychain/Keystore; have rotation or sender constraint | Compromised device, unprotected backups |
| SPA in browser | Issue RT only if AS supports appropriate protection policies; consider BFF to keep RT server-side | XSS can read or use tokens in browser context |
| Backend service | Protect credentials in secret manager/restricted datastore; if using client credentials grant, usually no RT needed | Leaked client credentials, logs, or deployment environment |

General rules:

1. Transmit RTs over **TLS**; never place them in URLs, query strings, error messages, or telemetry.
2. Do not log raw RT strings in application logs, proxy logs, or tracing. Use secure session/token identifiers to correlate events.
3. At the AS, issue only to authorized clients and authenticate confidential clients per registered method.
4. Defend against brute force at the token endpoint with rate limiting and monitoring policies; RTs must have enough entropy to be unguessable.
5. Define deletion/revocation mechanisms on logout, app revocation, account lock, or replay detection.
6. Retain sensitive data at client/AS only as long as needed for sessions and audit policies.

## 12. Fault tolerance and operations of refresh token issuance

The Authorization Server becomes the control point for issuing new access tokens. If the token endpoint or RT store experiences an outage, clients can lose the ability to refresh even while current access tokens remain valid.

**Key operational concerns:**

- **Consistency across multiple instances:** every instance must see RT states as CONSUMED/REVOKED; do not issue two new RTs from the same old token due to slow data replication.
- **Atomic commit:** updating the token family and grant state must succeed before returning the issuance response.
- **Bounded timeouts and retries:** avoid simultaneous refresh storms overloading the AS. Use appropriate backoff/jitter on the client.
- **Separate service failures from invalid grants:** 5xx/timeout errors do not mean the RT expired. Server fails closed when unable to verify, while returning appropriate service error codes.
- **Lockout/revocation procedures:** update session and permission state promptly; coordinate with Resource Server introspection caching.
- **Risk observability:** track RT issuance rates, refresh success/failure, replay events, invalidated token families, token endpoint latency, and device risk.
- **Monitoring protection:** store only appropriate metadata; do not export raw tokens into metrics, traces, logs, or dashboards.

A system typically has two distinct flows to monitor:

```mermaid
flowchart TD
    C[Client] -->|Refresh token grant| A[Authorization Server Token Endpoint]
    A -->|Kiểm tra RT, grant, rotation| D[Token/Grant Store]
    A -->|Opaque access token mới| C
    C -->|Bearer access token| R[Resource Server]
    R -->|Introspection access token| I[Authorization Server Introspection]
    I -->|Tra cứu trạng thái access token| D
    I -->|active, scope, audience, exp| R
```

The **refresh path** is impacted by RT issuance/exchange policies and grant store consistency. The **introspection path** is impacted by caching, network latency, and the AS's ability to provide access token status. When the AS fails, the Resource Server uses only **unexpired** cached introspection results **per policy**; never extend TTL on its own to maintain access when valid evidence is gone.

## 13. Deployment scenario: Orders Portal

A company has `Orders Portal` as a BFF-architecture web app, `Orders API` as Resource Server, and an Authorization Server issuing opaque access tokens.

Example policy:

```text
Client:                orders-web (confidential client)
Grant:                 Authorization Code + PKCE
Audience:              orders-api
Scope:                 orders:read
Access token lifetime: 10 phút
RT absolute lifetime:  7 ngày
RT inactivity limit:   24 giờ
Refresh protection:    rotation
```

| Milestone/scenario | What the AS does | Client/API outcome |
|---|---|---|
| 09:00: User signs in and approves permissions | Verifies code, client, PKCE, and grant; issues AT1 + RT1 | BFF stores RT1 on server, calls API with AT1 |
| 09:09: AT1 about to expire | AS accepts RT1, issues AT2 + RT2; RT1 becomes CONSUMED | BFF persists RT2 atomically, uses AT2 |
| 09:10: A request accidentally uses RT1 | AS sees RT1 is already CONSUMED | Rejects and handles token family per replay policy |
| 10:00: Admin revokes access | AS revokes grant and related tokens per policy | No further refresh; API reflects AT status per introspection and TTL |
| 10:01: Token endpoint unavailable | AS cannot issue tokens | BFF uses still-valid AT if any, does not self-fabricate access tokens |
| Day 8: RT hits absolute limit | AS rejects refresh | Client asks user to re-run authorization flow |

Numbers are illustrative only. If the product requires revocation within at most a few seconds, the target must be bound to **grant updates**, **access token revocation**, and **introspection cache TTL/invalidation**, not merely setting the RT's TTL.

## 14. Checklist for reviewing a refresh token issuance system

### Issuance

1. Which clients/grants are allowed to receive RTs? Are there cases where the AS returns an AT without issuing an RT?
2. With Authorization Code, has the AS verified single-use code, client, redirect URI, and PKCE?
3. Is the RT properly bound to client, grant, subject/session, scope, and resources?
4. Is the token generated via CSPRNG with sufficient entropy and stored safely per policy?

### Anti-theft and revocation

5. Do public clients have rotation or sender-constrained RTs per RFC 9700 requirements?
6. Are consuming old RTs and issuing new RTs atomic across all AS instances?
7. Does the system detect reuse of CONSUMED RTs and handle the token family?
8. Are there clear absolute expiry, inactivity expiry, and re-authentication policies?
9. Do grant revocation, logout, account lockout, and risk detection deactivate RTs as expected?

### Permissions and operations

10. Does the refresh grant prevent issuing scopes/audiences exceeding the grant?
11. Does the client store RTs in the right environment, swap new RTs atomically, and use single-flight refresh?
12. Does the token endpoint distinguish `invalid_grant`, `invalid_client`, network/5xx errors, and return non-cacheable responses?
13. Does the API accept only access tokens, check opaque ATs via introspection, and check scope/audience/business permissions?
14. Have revocation delay, introspection cache impact, and replay rate under high load been measured?

## 15. Common misconceptions

**"The Authorization Server must issue a refresh token alongside an access token."** False. Refresh tokens are optional, depending on client, grant, consent, and risk policy.

**"Adding `offline_access` guarantees a refresh token is issued."** False. It is an OIDC-related signal and still depends on OpenID Provider policy, consent, and client type.

**"`expires_in` in the token response is the refresh token's lifetime."** False. In standard OAuth 2.0 responses, `expires_in` describes the access token's lifetime.

**"A public client with `client_id` is considered to have secured the refresh token."** False. `client_id` is not a secret. Public clients need rotation or sender constraints to address replay risk.

**"Rotation completely prevents stolen RTs from being used."** False. Rotation helps detect reuse and shrinks the old token's usable window; an attacker can still use an exposed RT before the legitimate client uses it.

**"Revoking an RT immediately invalidates all issued access tokens."** False. An access token revocation policy and introspection cache handling are needed; old tokens may remain valid for some time.

**"The Authorization Server verifies RTs in place of the Resource Server verifying ATs."** False. The AS processes refresh grants at the token endpoint; the Resource Server remains responsible for verifying access tokens and per-API access permissions.

## 16. Conclusion

**Issuing refresh tokens** is a security decision of the Authorization Server, not just adding another string field to the token response. The AS must select appropriate clients/grants, restrict scopes and audiences, set lifetimes, issue unpredictable tokens, and apply **rotation or sender constraints** per the threat model, especially for public clients.

In an architecture using **opaque access tokens**, issuing and refreshing RTs determines **whether the client can keep requesting access tokens**; whereas **introspection at the Resource Server** determines **whether an access token in use is still valid**. To protect sessions and revoke permissions as expected, RT issuance/revocation policies, authorization grant rights, access token state, cache TTLs, and Authorization Server fault tolerance must be connected.

**Standard references:** RFC 6749 (OAuth 2.0, especially sections 1.5, 4.1, 5, and 6), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7636 (PKCE), RFC 7662 (Token Introspection), RFC 8707 (Resource Indicators), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security Best Current Practice), and OpenID Connect Core (offline access).
