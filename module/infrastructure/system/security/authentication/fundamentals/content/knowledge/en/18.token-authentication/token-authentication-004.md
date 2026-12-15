# Refresh Token — Securely Extending Access

A **refresh token** is a credential issued by an authorization server to an OAuth client so the client can request a new access token after the current access token expires or is no longer suitable. Refresh tokens usually have a longer lifetime than access tokens and must only be sent to the **token endpoint** of the authorization server that issued them. Resource servers/APIs must never use refresh tokens to authenticate business requests.

In authentication systems, refresh tokens sustain access without forcing users to re-enter passwords or repeat passkey/MFA prompts on every request. In return, refresh tokens become high-value credentials: if stolen, an attacker can continuously obtain new access tokens within the grant scope until the token expires, is revoked, or triggers reuse detection. Therefore, lifecycle management, storage, rotation, client binding, scope limits, reuse detection, and logout must be handled consistently.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish access tokens, refresh tokens, ID tokens, and session cookies.
2. Describe the roles of the authorization server, OAuth client, and resource server in the refresh grant.
3. Design lifetimes, scopes, audience/resource constraints, client binding, and issuance conditions for refresh tokens.
4. Implement refresh token rotation, token families, and reuse detection.
5. Handle concurrent refresh requests, retries, timeouts, and network errors without inadvertently breaking legitimate sessions.
6. Protect refresh tokens across web, mobile, backend, and workload environments.
7. Revoke tokens on logout, credential changes, lost devices, suspected compromise, or permission changes.
8. Write a threat model and test suite for token theft, replay, rotation races, downgrades, and revocation.

## 2. How Do Access Tokens and Refresh Tokens Differ?

| Attribute | Access token | Refresh token |
| --- | --- | --- |
| Purpose | Call resource servers/APIs to access resources | Obtain new access tokens at the authorization server |
| Recipient | API/resource server with matching audience | Token endpoint of the issuing authorization server |
| Lifetime | Usually short | Usually longer, with inactivity/absolute expiry limits per policy |
| Contents/permissions | May carry scope, audience, subject, expiry, and necessary claims | Usually an opaque secret referencing the grant/session; need not carry API permissions directly |
| Sensitivity | High; a leaked bearer access token can be used until expiry/revocation | Very high; can generate many new access tokens |
| Rotation | New tokens can be issued per refresh | Can be rotated on every use to detect reuse |
| Usage location | Sent to APIs/resource servers | Sent only to the allowed token endpoint |

An **ID token** in OpenID Connect (OIDC) has a different purpose: it conveys assertions about the authentication event and subject to the OIDC client. An ID token is neither an access token for calling APIs nor a refresh token. Never arbitrarily substitute ID tokens or refresh tokens for session cookies.

Refresh tokens are commonly random opaque strings looked up server-side by the authorization server. Some systems may use self-contained tokens, yet a valid JWT signature alone does not solve rotation, reuse detection, grant binding, and immediate revocation. If those properties are required, server-side state or an equivalent mechanism is still necessary.

## 3. Components and Trust Boundaries

| Component | Role | Responsibilities |
| --- | --- | --- |
| **Resource owner / user** | Grants access or authenticates via the authorization server | Manages account and can revoke consent/sessions per policy. |
| **OAuth client** | Application requesting access tokens and storing refresh tokens | Protects tokens, authenticates as confidential client if applicable, refreshes only authorized grants. |
| **Authorization server** | Issues, rotates, validates, and revokes tokens | Enforces client, grant, scope, lifetime, token family, and reuse detection controls. |
| **Resource server/API** | Accepts access tokens to protect resources | Verifies access tokens, audience, scope/permission, and state per policy; never accepts refresh tokens. |
| **Client storage / device** | Where the refresh token is persisted between calls | Must be protected from XSS, malware, insecure backups, debug logs, and unauthorized access. |

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Log in and grant permission
    C->>AS: Authorization Code + PKCE
    AS-->>C: Access token + refresh token
    C->>RS: Request with access token
    RS-->>C: Resource response
    Note over C,AS: When access token expires or needs renewal
    C->>AS: Refresh grant with refresh token
    AS->>AS: Validate client, grant, token, and status
    AS-->>C: New access token + new refresh token (if rotation enabled)
    C->>RS: Request with new access token
    RS-->>C: Resource response
~~~

The most critical boundary is **client → authorization server** during refresh. The client must send the token only to the exact issuer/token endpoint; never route it through a resource server or arbitrary URLs. The authorization server issues new tokens only when the refresh token is valid, unexpired, bound to the right client/grant, and satisfies policy.

## 4. When Should Refresh Tokens Be Issued?

Refresh tokens are usually issued during an appropriate authorization flow after the user or policy grants the client access. In modern OAuth 2.0, web/mobile applications typically use **Authorization Code Flow + PKCE**; do not use the Resource Owner Password Credentials grant for new applications. Implicit flow should also not be used for new applications per current security guidance.

A refresh token may be issued when:
- The client needs to maintain access longer than the access token's lifetime.
- The user has granted appropriate consent/authorization.
- Both client and authorization server have refresh token protections suited to the client type.
- Granted scopes/resources are explicit and bounded.
- Session policies, inactivity timeouts, and absolute lifetimes are defined.

Not every client needs a refresh token. A client can require the user to log in again when the access token expires, especially if data is sensitive or access windows should remain short. Issuing refresh tokens merely to avoid all user interaction can dramatically increase impact if a device is compromised.

### 4.1. Confidential Clients and Public Clients

| Client type | Examples | Required controls |
| --- | --- | --- |
| **Confidential client** | Backend web app capable of keeping client credentials secret | Client authentication at the token endpoint, server-side refresh token protection, rotation/reuse detection, and grant restrictions. |
| **Public client** | Browser-based SPA, mobile app, desktop app unable to keep a client secret confidential | Never embed client secrets; use PKCE for authorization code; protect refresh tokens with rotation or sender-constraining per current standards. |

A client secret embedded in JavaScript or a mobile binary is no longer a trustworthy secret. Never rely on it as strong client authentication. For public clients, RFC 9700 requires suitable replay-detection mechanisms for refresh tokens, such as rotation or sender-constrained refresh tokens.

## 5. How Does the Refresh Grant Work?

When an access token expires, the client sends the refresh token to the token endpoint. An illustrative OAuth 2.0 request:

~~~http
POST /oauth/token HTTP/1.1
Host: auth.studyhub.example
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=<refresh-token-value>&
client_id=studyhub-web
~~~

For confidential clients, the request must also authenticate the client using its registered method (e.g., client authentication at the token endpoint). For public clients, do not send fake client secrets; the authorization server applies public client policies and verifies client/token bindings.

The server checks:
1. Does the token exist, match the issuer, and have the refresh token type?
2. Is the token unexpired, unrevoked, unconsumed, and is the grant still active?
3. Was the token issued to this client? Is client authentication/sender constraint valid?
4. Are the user, session, and consent/grant still valid?
5. Are the requested scopes/resources within the originally granted bounds?
6. Does the token family show signs of reuse, anomalous rotation, or compromise?

If valid, the authorization server issues a new access token. When rotation is enabled, the server simultaneously issues a new refresh token, invalidates the old refresh token, and records the lineage between the two tokens in the same family. The client must securely replace the old token with the new one.

### 5.1. Sequence Diagram with Rotation

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token Store
    C->>AS: refresh_token = R1
    AS->>DB: Validate R1, client, grant, and status
    DB-->>AS: R1 active
    AS->>DB: Atomically consume R1, create R2 in same family
    DB-->>AS: Rotation committed
    AS-->>C: Access token A2 + refresh token R2
    C->>C: Store R2 securely, remove R1 from storage
    Note over AS,DB: If R1 is reused after rotation
    C->>AS: Refresh with old R1
    AS->>DB: Detect reuse of consumed token
    AS->>DB: Revoke token family per policy
    AS-->>C: invalid_grant / require re-authentication
~~~

Rotation must be performed **atomically**: two concurrent requests must never consume the same refresh token and produce two unexpected valid token branches.

## 6. Refresh Token Rotation and Token Families

**Refresh token rotation** replaces the current token with a new one upon each successful refresh. The old token becomes invalid. The authorization server tracks state and lineage/family relationships to detect when a consumed token reappears.

Example:
- R1 is initially issued.
- The client uses R1 and receives A2 + R2.
- R1 is marked consumed/revoked; R2 is active.
- If R1 appears again, the server can infer the token was copied or an old client instance is sending stale data.
- Because the server cannot always tell which party is the attacker and which is the legitimate client, policy typically revokes the **active token family** and requires re-authorization.

A token family is the group of refresh tokens belonging to the same grant/session lineage. Revoking the family prevents subsequent tokens from continuing to work once reuse is detected.

### 6.1. Why Is Reuse Detection Important?

If a refresh token is just a long-lived bearer secret without rotation, an attacker can use it repeatedly until it expires or is revoked. Rotation makes each token single-use. If an old token is reused, the server gets a replay signal and can block the entire refresh chain.

However, reuse does not always prove an attacker is present: concurrent requests, retries after timeouts, or a client failing to persist the new token can also cause an old token to reappear. Clients must therefore coordinate refreshes properly, while servers must design clear state transitions and error handling.

### 6.2. Atomic Rotation

The server needs logic close to compare-and-swap/transactions:

~~~text
rotate(refreshToken, client):
    begin transaction
    record = findTokenByVerifier(refreshToken)

    if record missing:
        reject invalid_grant

    if record.status == consumed:
        revokeActiveFamily(record.familyId)
        audit reuse_detected
        commit
        reject invalid_grant

    assert record.status == active
    assert record.clientId == client.id
    assert record.grantStatus == active
    assert notExpired(record)
    assert senderConstraintMatchesIfConfigured(record, request)

    mark record consumed
    newToken = secureRandomRefreshToken()
    insert newToken with same family and parent=record.id
    update family currentTokenId=newToken.id
    commit

    return new access token and new refresh token
~~~

This pseudocode illustrates the invariants. Token matching, row locking, family updates, and audit logging must be designed so two concurrent requests cannot both win. Avoid holding database transactions open while making unnecessary external service calls.

### 6.3. Race Conditions and Concurrent Refreshes

Some clients have multiple requests that simultaneously notice the access token has expired and all call refresh. If both send R1:
- The first request rotates R1 to R2.
- The second request may be treated as reuse, causing the family to be revoked.
- If the first response is lost or the client fails to save R2, the client may be left holding only the already-consumed R1.

Client-side measures:
- Use **single-flight refresh**: execute only one refresh request per session/token at a time.
- Have other requests wait for the result and use the new access token.
- Update the token store atomically before releasing waiting requests.
- Do not blindly retry indefinitely with the old refresh token after a timeout.
- If a response is lost after server rotation, apply recovery/re-auth per policy; do not assume the server can replay the new token without a safe idempotency mechanism.

Server-side measures:
- Atomic rotation with token families.
- Telemetry distinguishing reuse, duplicate requests, and operational errors when sufficient signals exist.
- If designing a grace window or idempotency, bind it tightly to client, sender key, request ID, and time; avoid creating a replay window for attackers.
- Never use a broad grace period as a default fix for race conditions.

## 7. Secure Refresh Token Storage

Refresh tokens are high-value because they mint new access tokens. Storage depends on client type.

| Environment | Storage approach | Risks to mitigate |
| --- | --- | --- |
| Backend web app/BFF | Protected server-side session/token store or secret store | Database dumps, logs, operational privileges, backups, server compromise. |
| Browser SPA | Prefer a Backend-for-Frontend (BFF) to keep refresh tokens server-side; if browser-only, rigorously evaluate rotation/sender constraints and XSS risks | JavaScript can read `localStorage`/`sessionStorage`; XSS can steal tokens or perform refreshes on the user's behalf. |
| Mobile app | OS-provided secure storage (Keychain/Keystore or equivalent), device and backup protection | Root/jailbreak, malware, backup/restore, lost devices. |
| Desktop app | OS credential vault/keychain or platform-appropriate secret storage | Tokens in config files, profiles, crash dumps, and process memory. |
| Service-to-service | Secret manager, workload identity, or appropriate OAuth client mechanisms | Shared secrets, broad permissions, rotation, and workload lifecycle management. |

### 7.1. Browsers and Cookies

Avoid storing long-lived refresh tokens in `localStorage` whenever possible. Same-origin JavaScript can read `localStorage`; XSS can exfiltrate the token. A BFF keeping refresh tokens server-side and issuing session cookies to the browser generally reduces browser exposure to refresh tokens.

If using cookies:
- Set `Secure`, `HttpOnly`, and appropriate `SameSite` attributes.
- Apply CSRF protection for state-changing requests or session-cookie endpoints.
- Never put refresh tokens in URLs.
- Scope cookies by host/path and necessary lifetime.
- Defend against XSS; `HttpOnly` prevents reading cookies, but malicious scripts can still issue requests under the victim's session.

Cookies protect tokens during storage and transmission under certain conditions, but do not automatically stop every attack. A BFF still needs proper session checks, authorization, logout, and backend token revocation.

### 7.2. Never Log or Send Refresh Tokens to Telemetry

Never write refresh tokens to access logs, application logs, traces, crash reports, analytics, exceptions, or metrics labels. Redact token headers/bodies at proxies, APMs, and support tools. Log normalized token IDs/family IDs when needed for investigation, never the secret value.

## 8. Lifetimes, Inactivity, and Grant Scope

Refresh tokens usually outlive access tokens, but should not live indefinitely. Policies may include:

- **Absolute lifetime:** maximum duration from token/grant issuance, after which re-authentication/re-authorization is required.
- **Idle/inactivity timeout:** revoke if unused for a specified period.
- **Rotation lifetime:** old tokens become invalid after each use; the family itself can have an overall lifetime.
- **Grant/session status:** if consent is revoked, the account is locked, or the session ends, refresh tokens become invalid.
- **Risk policy:** anomalous activity, lost devices, or credential changes can trigger revocation.
- **Scope/resource restriction:** new access tokens must not expand permissions beyond the original grant.

When a client sends a scope parameter in a refresh request, the authorization server must not grant broader permissions than approved by the user/authorization grant; any requested scope must stay within the OAuth-allowed bounds. A refresh token is not a mechanism to request unlimited new permissions.

### 8.1. Tokens Do Not Replace Business Authorization

A refresh token only helps obtain new access tokens. The resource server must still validate that the access token matches the issuer, audience, expiration, scope, and required constraints. Then the API must check permissions on the specific resource/tenant and action. Never infer "has refresh token" means "allowed to do anything."

## 9. Revocation, Logout, and Account State Changes

Refresh tokens may be revoked when:
- The user logs out or revokes consent.
- The user changes password, passkey, or MFA methods in an event requiring old sessions to terminate.
- A device is lost or suspected of compromise.
- A client is uninstalled, a client secret leaks, or an integration is disabled.
- An account is locked, deleted, or deprovisioned.
- A token family exhibits signs of reuse or replay.
- A grant/scope changes or expires.

OAuth defines a **revocation endpoint** per RFC 7009 for clients to request token revocation. The authorization server must apply policy to the token and related tokens. Some systems revoke the refresh token family or grant; self-contained access tokens may remain valid until expiration if resource servers do not check status. Therefore, combine short-lived access tokens, introspection/revocation, or session version/denylist mechanisms when fast revocation is needed.

### 9.1. Local Logout vs. Federated Logout

Logging out of an application may:
1. Clear local cookies/sessions.
2. Revoke the refresh token or grant at the authorization server.
3. Revoke/expire the refresh token family.
4. Revoke access tokens if supported by the architecture.
5. Coordinate logout with the IdP when using OIDC SSO.

Merely clearing browser cookies does not ensure server-side refresh tokens are revoked. Conversely, revoking a refresh token does not necessarily terminate all already-issued access tokens immediately. Define the exact logout scope and communicate it accurately to users.

### 9.2. Password Changes or Lost Devices

After sensitive credential changes, the authorization server can revoke old refresh tokens/sessions per policy. Not every password change strictly terminates every session in every product, but the system must make an explicit risk-based decision. For lost device reports, revoke the token family/refresh tokens associated with that device and handle any still-valid access tokens.

## 10. Sender-Constrained Refresh Tokens

Bearer tokens can be used by any party that obtains the value. **Sender-constrained tokens** add binding to a key or client, allowing the token to be used only when the request proves possession of the corresponding key.

Two common mechanisms:
- **mTLS-bound token:** binds the token to a client certificate; requests to token/resource endpoints must prove possession of the corresponding private key.
- **DPoP:** the client signs a proof JWT bound to HTTP method, URI, timestamp, nonce (when applicable), and key; the server verifies the proof and binds the token to the public key thumbprint.

Sender-constraining reduces the impact of copied tokens, but does not make tokens invulnerable: attackers could compromise the environment holding the private key, abuse an active client, or attack the application. Rotation/reuse detection and storage protection must still be evaluated under the threat model.

## 11. Refresh Errors and Handling

| Error | Common meaning | Handling |
| --- | --- | --- |
| `invalid_grant` | Invalid, expired, revoked, already used refresh token, or invalid grant | Stop refreshing with that token; purge stale token; require re-authorization per policy. |
| `invalid_client` | Client authentication failed or invalid client | Check server-side client config; do not retry indefinitely. |
| `unauthorized_client` | Client is not permitted to use this grant | Check registration and policy. |
| `invalid_scope` | Requested scope is invalid/exceeds grant | Do not expand scope; request appropriate consent/authorization. |
| `temporarily_unavailable` / network error | Authorization server or network temporarily failing | Retry with backoff/jitter when safe; do not blindly resend old token if uncertain whether rotation committed. |
| Response timeout after rotation | Server may have consumed old token while client missed new token | Do not loop endlessly; use single-flight, clear client state, and require re-authorization when safe recovery is impossible. |
| Reuse detected | Consumed token was resent | Revoke family per policy, write audit log, and require re-authentication/re-authorization. |

Do not display raw token endpoint responses or tokens in the UI. Clients must distinguish errors requiring user interaction from transient errors safe to retry. Retries must have caps, backoff, and clear idempotency/rotation semantics.

## 12. Client and Authorization Server Pseudocode

### 12.1. Client: Single-Flight Refresh

~~~text
getValidAccessToken():
    if accessTokenStillValidWithSafetyMargin():
        return currentAccessToken

    acquire refreshLock for this session
    try:
        recheck access token after acquiring lock
        if another request already refreshed:
            return currentAccessToken

        response = callTokenEndpointOnce(
            grant_type="refresh_token",
            refresh_token=currentRefreshToken
        )

        if response success:
            atomicallyPersist(
                accessToken=response.access_token,
                refreshToken=response.refresh_token if returned
            )
            return response.access_token

        if response is invalid_grant:
            clearLocalTokenState()
            requireAuthorizationAgain()
        else:
            handleTransientFailureWithoutBlindReplay()
    finally:
        release refreshLock
~~~

This pseudocode only illustrates coordination. In multi-process/multi-device environments, locking must match how the token store is shared; an in-process mutex does not stop two backend instances from refreshing the same token simultaneously. Never log tokens while debugging.

### 12.2. Authorization Server: Refresh Grant Verification

~~~text
handleRefreshGrant(request, authenticatedClient):
    presentedToken = request.refresh_token
    tokenRecord = lookupBySecureVerifier(presentedToken)

    if tokenRecord missing:
        return invalid_grant

    if tokenRecord.status == consumed:
        revokeTokenFamily(tokenRecord.familyId)
        audit("refresh_token_reuse_detected", tokenRecord.id)
        return invalid_grant

    require tokenRecord.status == active
    require tokenRecord.clientId == authenticatedClient.id
    require tokenRecord.grant.status == active
    require tokenRecord.notExpired
    require senderProofValidIfRequired(request, tokenRecord)

    scope = validateRequestedScopeWithinGrant(request.scope, tokenRecord.grant)
    atomically:
        consume(tokenRecord)
        nextRefreshToken = createRandomToken()
        persistNextTokenInSameFamily(nextRefreshToken, tokenRecord.familyId)
        updateFamilyCurrentToken(nextRefreshToken)

    accessToken = issueAccessToken(
        subject=tokenRecord.subject,
        audience=allowedResource(request, tokenRecord.grant),
        scope=scope,
        expiry=shortLifetime
    )
    return accessToken + nextRefreshToken
~~~

This is conceptual logic. In implementation, explicitly validate inputs, database constraints, transactions, and audit logging. Token secrets can be stored as verifiers/hashes; the server does not need to store plaintext tokens for lookup.

## 13. Lab: Designing Refresh Tokens for StudyHub

**Context:** StudyHub has a web app using a BFF, a mobile app, and APIs. Access tokens are short-lived; refresh tokens are issued for grants reading course materials and profiles. Instructors can access grade data; admins hold more sensitive privileges. The app supports logout, consent revocation, and passkey/MFA login via OIDC.

### 13.1. Design Decisions

Create a policy table covering:
- Client type (confidential/public) and client authentication method.
- Whether refresh tokens are issued; corresponding grants and scopes.
- Where rotation is enabled, how token families are stored, and how reuse is handled.
- Absolute lifetime, inactivity timeout, and access token lifetime.
- Token storage in BFF, mobile secure storage, and browser.
- Concurrency handling, post-rotation timeouts, and retries.
- Logout, password changes, lost devices, deprovisioning, and consent revocation.
- Whether sender-constrained tokens via DPoP or mTLS are needed.

### 13.2. Acceptance Test Suite

| Case | Expected outcome |
| --- | --- |
| Valid refresh token, matching client and grant | Issues new access token; rotation issues new refresh token if policy enabled. |
| Expired or revoked refresh token | Returns appropriate error; does not issue access token. |
| Client A's refresh token used at Client B | Rejected. |
| Refresh token sent to resource server | API rejects; refresh tokens must only go to token endpoint. |
| Old refresh token reused after rotation | Reuse detected and family revoked per policy. |
| Two concurrent requests refresh the same token | Client single-flight; server atomic; does not create two valid token branches. |
| Response timeout after server rotated | Client does not blindly retry with old token; handles state per policy or requires re-authorization. |
| Refresh scope broader than initial grant | Rejected or capped within original grant bounds. |
| Client secret from public app sent | Not treated as trusted client authentication; public client policy applied. |
| Local logout | Local session invalidated; refresh token/grant revoked per published requirements. |
| Lost device | Associated token family/session revoked; still-valid access tokens handled per policy. |
| Deprovisioned account | Refresh grant no longer valid; no new access tokens issued. |
| Missing or invalid sender-constrained proof | Token endpoint rejects. |
| Refresh token appears in logs | Test fails; system must redact. |
| Reuse detected | Audit event recorded; user prompted to re-authenticate/re-authorize. |
| ID token sent as refresh token | Rejected due to wrong token type/grant. |

### 13.3. Self-Assessment Questions

1. Why are refresh tokens higher-value than access tokens in many architectures?
2. Can refresh tokens be sent to resource servers? Why or why not?
3. How do rotation and reuse detection work?
4. Why is a token family needed rather than storing only the current token?
5. What happens if two concurrent requests refresh the same token?
6. Why is a timeout after server rotation dangerous for retries?
7. What risks does a BFF mitigate when browsers use refresh tokens?
8. Does logging out of an application automatically revoke all access tokens?
9. How do sender-constrained tokens differ from bearer tokens?
10. Why does a JWT refresh token with a valid signature still require revocation/rotation state in many systems?

**Completion criteria:** Learners can diagram the refresh grant, identify where tokens must be sent, explain token families and reuse detection, handle concurrency/timeouts, protect token storage, and prove via tests that expired, revoked, or replayed tokens cannot mint new access tokens.

## 14. Operations and Monitoring

Events to monitor:
- Successful/failed refreshes by client, grant, and token family ID.
- Revoked token families and reasons (logout, reuse, account disabled, incident).
- Reuse detection rates and anomalous refresh failure spikes.
- Refresh frequency, token age, and inactivity.
- Spikes in concurrent refresh requests or retries.
- New devices/clients using a refresh token.
- Changes to scope/consent, credentials, MFA, and account state.
- Elapsed time from revocation request until access tokens are no longer accepted per design.

Audit logs should record only normalized token IDs/family IDs, client ID, internal subject, timestamp, outcome, and reason. Never log refresh tokens, access tokens, ID tokens, or client secrets. Restrict log access and set retention per policy.

When reuse is detected, it may be necessary to revoke the family, flag the suspicious session, notify the user, require re-authorization, and investigate the leak source. Operations teams should distinguish token theft from concurrency/retry bugs to minimize false positives, but must never silently accept old tokens indefinitely.

## 15. Further Reading

- **RFC 6749 — OAuth 2.0 Authorization Framework**: refresh token grant and scope rules.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security**: protecting refresh tokens for public clients, rotation, sender-constraining, and replay detection.
- **RFC 7009 — OAuth 2.0 Token Revocation**: token revocation.
- **OpenID Connect Core**: distinguishing ID tokens, access tokens, and refresh tokens in OIDC.
- **OAuth 2.0 Security Best Current Practice / OAuth browser-based apps guidance**: token storage and BFF architecture.
- **OWASP OAuth 2.0 Cheat Sheet and ASVS**: translating requirements into controls and tests.

In production implementations, define client types, grants, token audiences, scopes, lifetimes, rotation semantics, and revocation mechanisms before picking libraries. **Refresh tokens should only be accepted at the authorization server, within the exact grant and client they were issued to; rotation is complete when old tokens can no longer mint access tokens and that behavior is verified.**
