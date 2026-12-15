# Refresh Token Handling

## 1. Where Do Refresh Tokens Sit in the OAuth 2.0/OIDC Model?

In OAuth 2.0, the **Authorization Server (AS)** issues an **access token** for the client to call a Resource Server (API) and may issue a **refresh token** for the client to obtain a new access token when the old one expires or is about to expire. A refresh token is a sensitive credential representing an already-granted authorization; it typically has a longer validity period than an access token, so its issuance, validation, renewal, and revocation must be tightly controlled.

**Refresh token handling** is the set of Authorization Server policies and operations that manage refresh tokens across their entire lifecycle, not merely an endpoint that returns new access tokens.

This lesson belongs to the **Authorization server** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, focusing on the trust model, distinguishing JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC authentication and authorization, and defending against token theft or replay.

| Token Type | Who Uses It, and Where? | Purpose | Key Reminder |
| --- | --- | --- | --- |
| **Access token** | Sent by client to **Resource Server**; API checks token and permissions | Access resources within permitted `audience`, `scope`, and lifetime | Whether JWT or opaque, it can act as a bearer token and be replayed if leaked |
| **Refresh token** | Sent by client to **Authorization Server token endpoint** | Obtain new access tokens without forcing the user to re-authenticate every time | Never send to Resource Servers; must be properly protected, bound, and revoked |
| **ID token** (OIDC) | Checked by client/Relying Party to verify authentication outcome with OpenID Provider | Provides user authentication information per OIDC | Not an access token; never use an ID token to call APIs |
| **Authorization code** | Exchanged by client at token endpoint in a short-lived transaction | Completes the Authorization Code flow | Must be single-use, bound to client/redirect URI/PKCE per flow |

> **Critical distinction:** A refresh token is not direct permission to access an API. It is a credential presented to the **Authorization Server** so the AS can evaluate authority to continue issuing tokens. An unexpired refresh token does not guarantee a refresh request will succeed: the AS may have revoked the grant, changed policy, detected reuse, or required re-authentication.

## 2. Who Decides to Issue a Refresh Token?

The Authorization Server **is not required** to issue a refresh token in every OAuth flow. Issuance depends on client type, grant, policy, offline access needs, device trust, and risk.

- **Confidential client** (e.g., a backend able to safeguard client credentials): the AS typically requires client authentication at the token endpoint and binds the refresh token to the issued client.
- **Public client** (browser-based SPA, native app): cannot keep a `client_secret` truly secret merely by embedding it in code. The AS must evaluate refresh token protection mechanisms, such as **refresh token rotation** or **sender-constrained refresh tokens** per OAuth 2.0 Security Best Current Practice (RFC 9700).
- **OIDC:** The `offline_access` scope has handling and consent rules in OIDC Core for requesting access when the user is not present. Adding this scope **does not guarantee** the AS will issue a refresh token; it still depends on provider policy and conditions.
- **Server-side workloads:** Can use another grant such as client credentials for machine tasks under client identity without necessarily needing refresh tokens. Refresh tokens attach to specific authorizations, not perpetual passwords.

At issuance time, the AS should issue refresh tokens only within approved `scope` and Resource Server boundaries, binding them to a **specific client and grant**, lifetime, and required session conditions. A client logging in successfully once does not mean it can request arbitrary new `scope` or `audience` values later.

## 3. Refresh Token Grant Flow at the Token Endpoint

The client calls the token endpoint over **HTTPS/TLS** using an `application/x-www-form-urlencoded` HTTP POST with `grant_type=refresh_token`. Illustrative example for a **confidential client**:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_AUTHENTICATION_PLACEHOLDER>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_PLACEHOLDER
```

Placeholders are not real credentials. Here `Authorization: Basic …` performs **confidential client authentication** at the token endpoint; it **differs** from `Authorization: Bearer <access_token>` when calling a Resource Server. Client authentication may use `client_secret_basic`, `private_key_jwt`, mTLS, or another registered method. Public clients must never pretend to be confidential clients simply by sending a `client_secret` hardcoded in JavaScript.

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "NEW_ACCESS_TOKEN_PLACEHOLDER",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders:read",
  "refresh_token": "NEW_REFRESH_TOKEN_PLACEHOLDER"
}
```

This response **illustrates the rotation case**: the AS issues a new refresh token to replace the old one. Per OAuth 2.0, a refresh token grant response **may or may not include** a new `refresh_token` depending on the mechanism; under a rotation policy, the client must replace the old token after a successful exchange. `scope` in the response must not expand beyond the old grant's permitted scope; the AS may narrow the scope if policy changes.

```mermaid
sequenceDiagram
    participant U as User
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Log in, grant access
    C->>AS: Valid OAuth flow
    AS-->>C: Access token AT1 + refresh token RT1
    C->>RS: Authorization: Bearer AT1
    RS-->>C: Permitted read data
    Note over C: AT1 expired or near expiry
    C->>AS: POST token endpoint, grant_type=refresh_token, RT1
    Note over AS: Check client, grant, RT1, permissions, and policy
    AS-->>C: New access token AT2 + new refresh token RT2 if rotated
    C->>RS: Authorization: Bearer AT2
    RS-->>C: Data per updated permissions
```

**Never send refresh tokens to a Resource Server**, put refresh tokens in query strings, use GET for refresh requests, or log tokens in access logs or URLs. The RS only receives API access tokens and verifies `iss`, `aud`, expiration, and `scope`/permissions.

## 4. What Must the AS Verify Before Issuing New Tokens?

A `grant_type=refresh_token` request may only succeed when all policy conditions hold. Key check categories:

1. **Protocol and request:** The token endpoint is protected by TLS; the request uses the proper method, content type, required fields, and has no conflicting parameters or malformed structure; size and rate limits are enforced.
2. **Client:** If confidential, authenticate via its registered method; if public, apply appropriate client identification and sender constraints/rotation. The token must belong to the **exact current client**.
3. **Refresh token state:** The token was issued by the trusted AS, is still valid, unrevoked, unconsumed (if using rotation), and within inactivity/absolute lifetime limits.
4. **Grant and session:** The original authorization grant remains valid; the user/client has not been disabled, had permissions revoked, or been required by policy to re-authenticate.
5. **Scope and resources:** Any newly requested scopes must be a subset of previously approved scopes; audience/resources must remain within what the grant permits. Never escalate privileges during refresh.
6. **Sender constraints:** If the refresh token is bound to an mTLS certificate or DPoP key, the request must prove possession of the bound key/certificate.
7. **Risk and operational policy:** Evaluate reuse signals, anomalous behavior, device/session limits, or step-up authentication conditions per designed policy.

Checks can span multiple layers, but **must never rely on client-asserted claims** such as `user_id`, `role`, or `scope` to assign permissions without checking against the stored/verified grant. Refresh tokens **are not a tool to obtain higher privileges** than previously approved by the user/AS.

## 5. Refresh Token Lifecycle: From Issuance to Invalidation

```mermaid
stateDiagram-v2
    [*] --> Active: AS issues RT1
    Active --> Used: Successful exchange and rotation
    Used --> Active: AS issues new RT2 in same family
    Active --> Expired: Absolute/inactivity expiration
    Active --> Revoked: Logout, grant revocation, incident
    Used --> Compromised: Old RT re-presented
    Compromised --> Revoked: Revoke token family per policy
    Expired --> [*]
    Revoked --> [*]
```

This diagram expresses general state transitions. When moving from RT1 to RT2, **RT1 remains in the `Used` state**, while RT2 is a different token in the `Active` state; the arrow from `Used` to `Active` represents issuing the successor token, not resurrecting RT1.

| Status | Meaning at the AS | Behavior on Refresh Request |
| --- | --- | --- |
| **Active** | Refresh token is valid and meets binding conditions | Can be exchanged for new tokens if all checks pass |
| **Used/Consumed** | Old token was exchanged and invalidated by rotation | Reject; if reused, trigger reuse detection policy |
| **Expired** | Exceeded absolute lifetime or inactivity timeout | Reject; client usually sends user through re-auth/re-consent flow |
| **Revoked** | Grant/session/token was revoked | Reject; issue no new tokens |
| **Compromised/Suspected reuse** | AS observed replay of an old token or other risk signal | Reject, log event, and revoke family/session per policy |

### 5.1. Lifetimes: Absolute, Idle, and Sliding

There is no single refresh token TTL right for every application. The AS may combine:

- **Absolute expiration:** Maximum expiration ceiling measured from when the grant/refresh token was issued; even frequent refreshes cannot pass this ceiling if policy enforces the cap.
- **Inactivity expiration:** The token/session expires if unused for a configured period.
- **Sliding expiration:** Each valid refresh can extend the inactivity window, without accidentally bypassing the absolute lifetime ceiling if the system enforces a maximum duration.
- **Event-driven invalidation:** Logout, user revoking app access, security incidents, permission changes, or forced re-login can invalidate grants/refresh tokens.

The AS should tie lifetimes and issuance scopes to client type, API sensitivity, device, credential protection capability, and user policy. For public clients, OAuth 2.0 Security BCP guidance requires replay detection if issuing refresh tokens and recommends bounding validity when tokens sit idle.

## 6. Refresh Token Rotation and Reuse Detection

**Refresh token rotation** is the process where the AS issues a new refresh token on each successful exchange while marking the old refresh token **unusable**. Successive tokens belong to the same **token family** (or grant lineage) so the AS can trace and act if an old token reappears.

Example:

```text
Initial:       RT1 [ACTIVE]
Successful exchange of RT1:
               RT1 [USED] -> RT2 [ACTIVE]
Successful exchange of RT2:
               RT1 [USED] -> RT2 [USED] -> RT3 [ACTIVE]
Attacker reuses RT1:
               REUSE DETECTED -> REVOKE FAMILY (per policy)
```

### 6.1. Why Is Reusing an Old Token a Critical Signal?

With a copied bearer refresh token, both the legitimate client and the attacker may try to exchange it. **Rotation does not prevent the attacker from using the token first.** Rotation's strength is conflict detection: once one party successfully exchanges the token and the AS issues the successor, the other party presenting the old token generates a **reuse signal**.

The AS may be unable to distinguish which party is legitimate from two uses of the same bearer refresh token alone. Therefore, a common policy is to **invalidate the entire token family/associated authorization grant** and require the user to re-authenticate. This cuts off ongoing access via the refresh chain, though it may interrupt the legitimate user's session.

Do not equate:

- **Reuse of an already consumed refresh token**: a critical signal of token theft/replay in rotation systems.
- **Using the same access token across multiple API requests**: normal valid operation in most bearer token systems; never treat this by default as illegal reuse.
- **Network error retries**: can produce a reuse signal even without an attacker; design responses and observability under a clear policy.

### 6.2. Issuance and Consumption Must Be Atomic

Two refresh requests may arrive simultaneously at two AS instances. If both read RT1 as `ACTIVE` and independently issue RT2 and RT3, the system has created multiple valid branches from a single-use token.

The solution requires **transactions or atomic compare-and-swap operations** on token state while protecting token family constraints. Pseudocode:

```text
function refresh(grantType, clientIdentity, presentedRefreshToken, proof):
    require grantType == "refresh_token"
    verifyClientAuthenticationIfRequired(clientIdentity)
    require requestIsWellFormedAndUsesTLS()

    tokenHash = serverSideLookupDigest(presentedRefreshToken)
    BEGIN TRANSACTION
        record = lockRefreshTokenRow(tokenHash)       // SELECT ... FOR UPDATE
        require record belongsTo clientIdentity
        require grantIsActive(record.grantId)
        require tokenNotExpired(record)
        require senderBindingMatches(record, proof)

        if record.status == USED:
            revokeTokenFamily(record.familyId)
            COMMIT
            return invalid_grant                  // Reuse detected

        if record.status != ACTIVE:
            ROLLBACK
            return invalid_grant

        newRefreshToken = cryptographicallyRandomToken()
        markTokenUsed(record)
        saveNewRefreshTokenHash(
            newRefreshToken, familyId=record.familyId, status=ACTIVE)
        COMMIT

    newAccessToken = issueAccessTokenWithinApprovedGrant(record.grantId)
    return accessTokenResponse(newAccessToken, newRefreshToken)
```

This is **conceptual pseudocode**, not a complete production transaction design. Real implementations must clarify **transactional boundaries between access token issuance and refresh token commit**, protect consistency on crashes/timeouts, and ensure reuse branches are recorded and rolled back properly; use tested libraries and storage layers rather than building security logic solely from pseudocode.

**A note on validation ordering:** After verifying client/binding and identifying a valid token, the AS must distinguish **already-consumed** old tokens from non-existent tokens. Never allow a token from an unrelated client to revoke someone else's family by guessing IDs, and never disclose token existence in errors.

### 6.3. Race Conditions and Legitimate Retries

A client might send two parallel refresh requests from multiple tabs, workers, or API requests concurrently receiving `401`. Or the first response may be lost in transit, causing the client to retry with the old refresh token. To reduce false positives:

1. **Client uses single-flight refresh:** Only one refresh task runs per session/grant; other requests await its result and reuse the new access token.
2. **Safe successor token updates:** Store the new refresh token atomically as appropriate for the platform; prevent tab A from saving RT2 only for tab B to overwrite it with RT1.
3. **AS protects via transactions:** Only one request may consume the active RT; the other cannot also succeed.
4. **Choose a clear reuse policy:** Reject and revoke the family, or apply carefully analyzed false-positive mitigations. An arbitrary *grace window* allowing old RTs to be reused **weakens replay detection**; if implemented, it requires strict controls and explicit risk acceptance.
5. **Log events without leaking tokens:** Record family ID, client ID, request ID, error type, and timestamp; never log raw refresh tokens.

## 7. Refresh Token Storage Model at the Authorization Server

**Opaque refresh tokens** as cryptographically random strings are convenient when the AS must manage rotation state, revocation, families, and usage history. An AS can issue refresh tokens as JWTs or structured formats, but signing a JWT **does not replace server-side state** when checking whether a token was consumed, revoked, or replayed.

A minimal storage record may contain:

| Field | Purpose |
| --- | --- |
| `token_hash` | Hash/HMAC value for lookup, avoiding plaintext storage of the refresh token |
| `client_id` | Binds token to the issued client |
| `subject_id` / `grant_id` | Links user and authorization grant |
| `family_id` / `parent_id` | Tracks rotation chain and revokes entire family |
| `status` | `ACTIVE`, `USED`, `REVOKED`, or design-specific state |
| `issued_at`, `expires_at`, `last_used_at` | Enforces absolute/inactivity lifetimes and aids investigations |
| `approved_scopes`, `resource_ids` | Preserves approved permissions and audience |
| `binding_method`, `binding_key_id` | DPoP/mTLS binding if used |

Tokens generated by a **CSPRNG** need sufficient entropy to resist guessing. Lookup hashing can use SHA-256 for high-entropy random tokens, while HMAC with a server-side secret adds protection under certain threat models; manage keys and handle key rotation consistently for lookups. For self-contained structured tokens, evaluate metadata exposure risks and confidentiality rather than assuming hashing alone suffices.

The schema should index token hashes and enforce constraints ensuring only **one valid Active branch** exists per lineage at any time; `Used` records should be retained long enough to detect reuse within the risk window, then pruned per data retention policy. Never store raw tokens in logs, retry queues, analytics, tracing, or monitoring systems.

## 8. Sender-Constrained Refresh Tokens: DPoP and mTLS

**Refresh token rotation** is a reuse-detection mechanism. **Sender-constrained tokens** take another approach: a token can only be used if the client proves possession of the key or certificate bound at issuance.

### 8.1. DPoP

With **Demonstrating Proof of Possession (DPoP, RFC 9449)**, the client generates a keypair and sends a DPoP proof JWT signed with the private key on eligible requests. The AS binds the refresh token to that key; on refresh, the AS verifies the binding and proof properties such as `htm`, `htu`, `iat`/nonce, and `jti` anti-replay; exact required fields depend on the DPoP request context. Do not mechanically require `ath` on every token endpoint request: `ath` specifically binds a proof to an **access token** when calling a Resource Server.

If an attacker only copies the refresh token without access to the bound key, they cannot easily exchange it at the AS. However, if malicious code runs **directly inside the client** and can invoke signing/request primitives, DPoP alone does not eliminate session abuse; client-side and AS-side defenses remain necessary.

### 8.2. Mutual TLS

With **mTLS-bound refresh tokens**, the AS binds the token to the client certificate and requires presenting that certificate on the TLS connection during refresh. A copied token string alone cannot be exchanged if the attacker lacks the certificate/private key. mTLS suits confidential clients or environments capable of certificate management; ensure proxies/TLS termination preserve and never spoof binding metadata.

**Do not confuse sender constraints with client authentication:** They complement each other. Client authentication verifies the client according to its registration method; sender constraints bind a specific credential to a sender's key/certificate. Depending on architecture, mTLS may participate in both, yet each set of validation checks must remain explicit.

## 9. Storing Refresh Tokens Safely on the Client Side

| Environment | Typically Appropriate Approach | Risks to Address |
| --- | --- | --- |
| **Confidential server-side client** | Store credentials/tokens server-side, encrypted or in a secret store, with restricted access | Token leakage via logs, databases, backups, dev tooling; protect client credentials |
| **SPA/browser-based client** | Prefer considering a **Backend-for-Frontend (BFF)** keeping access/refresh tokens on the backend and issuing an `HttpOnly; Secure; SameSite` session cookie | XSS can still perform actions within the open session; cookie auth needs CSRF defense |
| **Public SPA holding tokens in JavaScript** | If the provider permits issuing refresh tokens, require rotation or sender constraints and strict storage/lifetime policies | `localStorage`, `sessionStorage`, IndexedDB, and JS memory are exposed to XSS |
| **Native/mobile application** | OS credential storage (Keychain/Keystore) with appropriate device/key protections | Compromised devices, insecure backups, tokens in logs/crash reports |

`HttpOnly` stops JavaScript from reading cookies directly, **not XSS from making requests using the active session**. If an app stores the refresh token in an `HttpOnly` cookie while the refresh endpoint returns the access token directly to JavaScript, XSS can call that endpoint and read the access token from the response. Evaluate the **entire end-to-end token path**, not just initial storage.

Never transmit refresh tokens via Resource Servers, URLs, query parameters, referrers, frontend analytics, or error logs. On backends and mobile apps, separate token read permissions, audit credential access, and enforce deletion on logout/revocation.

## 10. Error Handling and Token Endpoint Responses

The AS should reject invalid requests with appropriate OAuth errors while **not leaking tokens or detailed session state** in responses. Common errors per RFC 6749:

| Error | Scenario | Client Handling |
| --- | --- | --- |
| `invalid_request` | Missing parameter, malformed request, invalid duplicate parameters | Fix request; do not retry blindly |
| `invalid_client` | Confidential client authentication failed or invalid | Inspect client auth config; never log client secrets |
| `invalid_grant` | Refresh token expired, revoked, wrong client, or already consumed under rotation | Stop using old token; transition to fresh authentication/authorization flow |
| `unauthorized_client` | Client is not permitted to use the refresh token grant | Check client registration/permissions |
| `invalid_scope` | Requested scope invalid or exceeds permitted boundary | Do not escalate privileges; initiate appropriate authorization flow |
| `server_error` / `temporarily_unavailable` | AS service error or unavailability | Apply controlled retry, avoiding parallel refresh storms |

Example when a refresh token is no longer valid:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
```

For `invalid_client`, HTTP status and `WWW-Authenticate` depend on the client authentication method used; e.g., clients using HTTP `Authorization` headers follow specific response rules. **Never map every refresh error to a Resource Server HTTP 401.** The refresh endpoint belongs to the AS and uses OAuth error codes at the **token endpoint**.

When reuse is detected, the public response may simply return `invalid_grant`, while internal telemetry records the event type, family ID, and revocation decision. Never disclose details that help attackers infer valid tokens or another user's grants.

## 11. Revocation, Logout, and Lifecycle of Issued Access Tokens

**Token revocation** (RFC 7009) lets clients ask the AS to invalidate tokens per supported mechanisms and policies. The AS can also revoke due to logout, password change, app disconnect, reuse detection, or anomalous activity. When a refresh token/authorization grant is revoked:

1. The AS stops accepting the refresh token so **no new access tokens are issued**.
2. With rotation, the AS locates the family/grant and invalidates related successor refresh tokens per policy.
3. The AS and RS must establish clear policies for **already-issued access tokens**. Revoking a refresh token **does not guarantee** that JWT access tokens verified offline by an RS immediately become invalid.
4. RS mechanisms can use short token TTLs, introspection, denylists, or session/version checks to achieve the desired revocation SLA.
5. Clients delete or clear locally stored credentials and update logout state; browser cookies/sessions need proper flags and CSRF protections.

Example: RT1 detected reuse and the entire token family was revoked. The client can no longer obtain AT2, yet earlier AT1 may still work until `exp` if the RS checks only signatures and timestamps. Thus, the risk window of token theft depends on **both the AS and the RS**.

The AS must maintain audit records of **who/what request** triggered revocation, affected grants, and active sessions, without storing token copies in audits.

## 12. Real-World Scenarios and Decisions

**Scenario A — Client sends RT1 twice very quickly.** The first request yields AT2/RT2, the second is rejected. If rotation records state atomically, the AS detects RT1 was already used. **Conclusion:** This is a reuse signal requiring policy handling; clients must use single-flight refresh and never assume both requests receive tokens.

**Scenario B — Access token expired and refresh token was revoked.** The client calls the token endpoint and receives `invalid_grant`. **Conclusion:** The client must re-authenticate/re-authorize. Never reuse expired tokens or send refresh tokens to APIs.

**Scenario C — A public SPA sends a hardcoded `client_secret`.** Every user can extract the same secret from the bundle. **Conclusion:** This is not trustworthy client credential protection; the AS needs proper public client handling and refresh token protections.

**Scenario D — Valid RT, yet client requests additional `payments:write`.** The original grant only held `orders:read`. **Conclusion:** Reject privilege expansion; new permissions require a fresh authorization flow.

**Scenario E — Attacker copies a DPoP-bound RT without the key.** **Conclusion:** The AS rejects requests missing a valid proof or matching binding. If the attacker controls the client's signing key/flow, risk remains.

**Scenario F — Refresh token revoked, yet JWT access token continues working for several minutes.** **Conclusion:** Behavior may align with an offline-verifying RS architecture; faster revocation requires status checks or shorter TTLs.

**Scenario G — Client loses response containing RT2 due to timeout.** The client still holds consumed RT1, and a retry may look like reuse. **Conclusion:** This is a key operational trade-off; client, retry, and AS policies must account for it without opening an uncontrolled grace period that defeats replay detection.

### Token Issuance and Refresh Checklist

- [ ] AS issues refresh tokens only when client type, grant, policy, and risk allow.
- [ ] Token endpoint enforces TLS, form-encoded POST, and confidential client authentication per registered method.
- [ ] Refresh tokens are bound to the exact client, grant, subject, approved scopes, and resources.
- [ ] Access tokens issued on refresh never exceed previously approved scopes/audiences.
- [ ] Absolute/inactivity expiration and logout, revocation, or re-authentication policies are enforced.
- [ ] Public clients are protected via rotation with reuse detection **or** sender-constrained refresh tokens per RFC 9700.
- [ ] Rotation consumes the old token and issues the new token atomically via transactions/CAS; races and retries are handled.
- [ ] AS retains necessary token/family state and can invalidate the grant when reuse is detected.
- [ ] RTs are generated with a CSPRNG, stored as hashes/HMACs where appropriate, and never leaked in logs, URLs, traces, or backups.
- [ ] Clients store refresh tokens using platform-appropriate mechanisms; BFF/cookies include CSRF and XSS protections where applicable.
- [ ] RS accepts only access tokens, verifying issuer/audience/scope/expiry; never accepts refresh tokens or ID tokens as access tokens.
- [ ] AS returns context-appropriate `invalid_grant`/client errors and keeps raw tokens out of internal telemetry.
- [ ] Tests cover expired tokens, revoked tokens, reuse, concurrent requests, binding mismatches, scope escalation, and lost responses during refresh.

## 13. Takeaways

**Refresh token handling** is a core Authorization Server responsibility: the AS decides whether to issue refresh tokens, protects and binds them to grants/clients, validates each refresh request, issues access tokens strictly within approved boundaries, detects reuse, and revokes when necessary.

Whether **JWT or opaque** does not alter these principles: even a signed self-contained refresh token still needs revocation and reuse detection if rotation is implemented. **Refresh token rotation** enables replay detection but demands state and atomic operations; **DPoP/mTLS** prevent using copied tokens without possessing the key. Combining secure storage, TTLs, scope/audience limits, and Resource Server coordination limits the impact of stolen credentials.

### References

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant, token endpoint, and OAuth error codes.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token protection, rotation, replay detection, and sender constraints.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking status of AS-issued tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): binding tokens to the sender.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): refresh token grant in OIDC, `offline_access`, and ID tokens where applicable.
