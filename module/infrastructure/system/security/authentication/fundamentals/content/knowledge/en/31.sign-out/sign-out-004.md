# Token Logout — Revoking Tokens and Ending Access

**Token logout** is the process of making one or more tokens no longer accepted while updating session state and deleting credential copies on the client. In OAuth 2.0, token revocation is typically performed via a **revocation endpoint** per RFC 7009. This action differs from merely deleting tokens from application memory: if the server continues accepting a copied token, an attacker can still use it.

Signing out may apply only to the current device, a single session, a token family, or the entire account. The design must explicitly state that scope, because already-issued access tokens can remain valid until expiration if resource servers only verify JWT signatures locally. Revoking a refresh token also does not automatically invalidate all existing access tokens instantaneously across every architecture.

This lesson belongs to the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, focusing on credentials, tokens, sessions, trust boundaries, and account recovery. Learners need to understand the token lifecycle, distinguish client-side logout from server-side revocation, choose how to propagate revocation state, and design secure flows under timeouts, retries, or token theft.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish local token deletion, token revocation at the authorization server, and session termination.
2. Explain the role of the OAuth revocation endpoint per RFC 7009.
3. Distinguish access tokens, refresh tokens, ID tokens, and token families in the context of logout.
4. Describe why a JWT access token can remain valid after its refresh token has been revoked.
5. Select an appropriate revocation mechanism: introspection, denylist, session version, token family state, or short access token lifetimes.
6. Design single-device logout, all-devices logout, and responses to token compromise.
7. Handle propagation, caching, race conditions, timeouts, and idempotent retries.
8. Distinguish OAuth token revocation from OpenID Connect RP-Initiated Logout and application logout.
9. Protect tokens across requests, logs, storage, and audits.
10. Write a test suite covering revoked tokens, token replay, session logout, and revocation latency.

## 2. Logout Has Multiple Layers

An application typically stores access state in at least three places:

- **Client:** holds access tokens, refresh tokens, or session cookies in memory, secure storage, or a server-side session store.
- **Authorization server:** manages grants, refresh tokens, token families, consents, and session/authorization state.
- **Resource server:** validates access tokens when APIs receive requests; may verify JWTs locally, introspect tokens, or look up revocation state.

A complete logout typically coordinates multiple operations:
1. Mark the local session inactive and block new requests from using that session.
2. Send a revocation request for refresh tokens or grants to the authorization server per policy.
3. Revoke token families or related tokens if supported by the architecture.
4. Delete client-side tokens/cookies and clear token caches in the application.
5. Cause resource servers to stop accepting access tokens within revocation-time requirements.
6. Write audit events and display the accurate logout scope to the user.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Client / BFF
    participant AS as Authorization Server
    participant DB as Token + Session Store
    participant RS as Resource Server
    U->>C: Select sign out
    C->>C: Block new requests, mark local session pending logout
    C->>AS: POST revocation endpoint with refresh token
    AS->>DB: Revoke token / family / grant per policy
    DB-->>AS: Revoked status
    AS-->>C: HTTP 200
    C->>C: Clear local tokens and cookie/session
    RS->>AS: Introspection or state check if used by architecture
    AS-->>RS: Token inactive
    C-->>U: Signed out within stated scope
~~~

Not every architecture invokes introspection on every request. The diagram illustrates an implementation with centralized state checking; systems using offline JWTs require other mechanisms to bound how long tokens remain accepted.

## 3. Deleting Tokens Locally Is Not Revoking Tokens

If a client only clears the access token from memory and the refresh token from storage, a previously copied token can still be used. For instance, an attacker steals a refresh token from a malware-infected device; the user clicks logout, but the app does not call the revocation endpoint. The attacker can continue exchanging the refresh token for new access tokens.

| Action | What Changes? | Limitation |
| --- | --- | --- |
| Delete token on client | Current app no longer holds the token | Does not invalidate copied tokens elsewhere. |
| Delete session cookie | Browser stops sending that cookie on later requests | Server-side session may stay active if not revoked. |
| Revoke refresh token | Authorization server rejects the revoked refresh token | Issued access tokens may remain valid until expiry or state check. |
| Revoke token family/grant | Related refresh tokens in the family/grant are invalidated per policy | Does not guarantee self-contained JWT access tokens vanish immediately at all resource servers. |
| Terminate IdP/SSO session | Login session at the identity provider is terminated per protocol | Does not necessarily revoke every token of every relying party without coordination. |

A "Sign out" button should perform both local cleanup and server-side revocation when the token architecture supports it. If the revocation endpoint temporarily fails, the client must retain a pending-logout state, retry safely, or clearly display limitations; never definitively claim tokens are revoked before the server confirms.

## 4. OAuth 2.0 Token Revocation — RFC 7009

RFC 7009 defines an endpoint for clients to notify the authorization server that a token is no longer needed and should be revoked. The endpoint typically accepts an HTTP POST request with a `form-urlencoded` body over TLS.

Example illustrating refresh token revocation:

~~~http
POST /oauth/revoke HTTP/1.1
Host: auth.studyhub.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-value>&token_type_hint=refresh_token
~~~

Key points to remember:
- `token` is the token value to revoke; send over TLS and do not write to logs.
- `token_type_hint` is a hint to help the authorization server look up the token type; it is not proof of token type and may be ignored.
- Confidential clients must authenticate using their registered method. Public clients must not pretend to possess a confidential client secret.
- The authorization server may revoke related tokens within the same grant per policy and RFC requirements.
- Per RFC 7009, a successful HTTP 200 response is returned both when the token was revoked and when the token is invalid or nonexistent; clients should not use this response to infer whether the token was previously active.
- Client authentication failures or invalid requests must still be handled according to endpoint response/error semantics.

Example response:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
~~~

### 4.1. Revoke the Access Token or Refresh Token?

If a client holds both an access token and a refresh token, it should typically revoke the refresh token first or simultaneously to stop new access token issuance. If the authorization server supports revoking access tokens and policy requires it, the client can send an additional revocation request for the access token. However, revoking one token may affect related tokens depending on the grant and implementation; provider semantics must be understood.

Do not assume a single refresh-token revocation request automatically invalidates all previously issued access tokens. Especially with JWT access tokens verified offline by resource servers, signatures and `exp` may remain valid after refresh-token revocation.

## 5. Access Tokens, Refresh Tokens, and Token Families

| Token | Role | Handling on Logout |
| --- | --- | --- |
| Access token | Accesses resource servers within granted scope/audience | Revoke if supported by endpoint/policy; if self-contained JWT, require introspection/denylist/session check or wait for expiry. |
| Refresh token | Requests new access tokens at authorization server | Should be revoked to prevent new issuance; with rotation, consider revoking the entire family. |
| ID token | Assertion about the authentication event for an OIDC client | Not used as a bearer token to call APIs; OIDC/IdP session logout is a separate workflow. |
| Session cookie | Reference to an application or BFF session | Delete in browser and revoke server-side session. |

With refresh token rotation, successive tokens can belong to the same **token family**. Logout or a compromise incident can revoke the current token and all tokens in the family so no active refresh branches remain. If the system supports multiple devices, each device/session should have its own family or grant reference to support single-device logout.

### 5.1. Single-Device Logout vs. All-Devices Logout

These two actions have different scopes:
- **Current-device logout:** revokes the session/token family tied to the active session; other devices continue working.
- **All-devices logout:** revokes all sessions, refresh token families, or grants associated with the account; resource servers must observe the new state within the revocation SLA.

Do not use a single `user.loggedOut=true` flag if the product needs multi-device management. Store session/device references and let users inspect and revoke specific sessions. For severe account compromise, revoke everything and require re-authentication.

## 6. Why Can a JWT Access Token Remain Valid After Logout?

JWTs typically carry claims and a signature. Resource servers can verify the signature, issuer, audience, `exp`, scopes, and required claims without calling the authorization server on every request. Offline verification reduces latency and improves availability, but resource servers do not automatically know when a token has just been revoked elsewhere.

Example:
1. Authorization server issues a JWT access token with `exp` in 10 minutes.
2. User logs out at minute 2 and the refresh token is revoked.
3. Resource server still successfully verifies the JWT signature at minute 3.
4. Without additional state checks, the token can be accepted until `exp`.

This is a trade-off between performance/availability and revocation latency. Rather than saying "JWTs cannot be revoked," it is more accurate to say **offline JWTs do not automatically recognize immediate revocation without additional state or signals**.

### 6.1. Revocation Strategies

| Strategy | How It Works | Trade-offs |
| --- | --- | --- |
| Short access token lifetime | Token expires quickly, reducing post-logout usage window | Not immediate revocation; requires protected refresh tokens. |
| Token introspection (RFC 7662) | Resource server asks authorization server whether token is active | Introduces network dependency, latency, caching, and availability concerns. |
| Denylist by `jti`/token reference | Resource server checks whether the token ID is revoked | Requires synchronization, TTLs, and list protection; store token references, not raw secrets. |
| Session/version check | Token carries session ID or version; API compares against server state | Increases state lookups; must manage caching and propagation. |
| Event-driven revocation | Authorization server publishes revoke events to resource servers/caches | Incurs propagation delay and must ensure events are not lost. |
| Opaque access token | Resource server introspects or queries centralized state | Easier to manage revocation, but depends on central services. |

Choose based on requirements: if near-instant revocation is needed for financial/administrative operations, do not rely solely on offline JWTs with long TTLs. If the system tolerates a short window, short access token TTLs combined with refresh revocation may suffice.

### 6.2. Caching and Propagation

If a resource server caches introspection results or session state, tokens may remain accepted until cache expiration. Define:
- Maximum cache TTL according to risk level.
- How to invalidate caches on revocation.
- Target propagation latency and actual measurement.
- Behavior when the authorization server or event bus is unavailable.
- Handling duplicate/out-of-order events.
- Fail-open vs. fail-closed behavior per API type.

Do not apply a single cache TTL across all resources. A low-sensitivity content-reading API can tolerate longer caching than an API that changes recovery emails or grants roles.

## 7. Logout in OpenID Connect and SSO

OAuth token revocation and SSO sign-out are two distinct operations. OAuth handles tokens issued to clients; OpenID Connect defines logout mechanisms for relying parties and OpenID Providers to coordinate ending login sessions.

### 7.1. RP-Initiated Logout

In RP-Initiated Logout, the relying party redirects the user to the OP's logout endpoint per trusted OIDC metadata. The request can use `id_token_hint`, a registered `post_logout_redirect_uri`, and `state` to correlate the callback. The OP handles the user's session per policy and may redirect back to the registered URI.

Key distinctions:
- Clearing the session at the RP app ends only the local session.
- Calling the OAuth revocation endpoint revokes tokens per policy.
- Calling the OIDC logout endpoint asks the OP to end the SSO session; it does not automatically ensure every other RP has ended its local session without coordination mechanisms.
- Front-Channel Logout and Back-Channel Logout have specific semantics; they must be implemented per spec/profile with verified issuer/session bindings.

Do not build logout URLs from arbitrary user-supplied redirects. `post_logout_redirect_uri` must be registered and validated per OP rules. Do not put tokens or secrets into URLs unnecessarily.

### 7.2. Logout Across Multiple Applications

A user can sign in via an IdP into multiple applications. Logging out of one application may only end that application's session. If full SSO logout is required, RPs/OP must coordinate using appropriate logout mechanisms, manage session identifiers, and handle offline RPs.

UI messages must be precise: "You signed out of StudyHub" differs from "You signed out of all connected applications." Do not claim global logout when only clearing local cookies.

## 8. Secure Client-Side Logout

The client must prevent old tokens from continuing to be used while logout is in progress:
- Mark the local session as logging out and stop creating new business requests.
- Stop auto-refresh timers/workers and cancel safely cancelable requests.
- Send the revocation request over TLS to the configured issuer endpoint.
- Delete access tokens, refresh tokens, and token caches after dispatching the request; keep only minimal state needed for retries if policy requires.
- Clear cookies/session cookies using `Set-Cookie` with the same name/path/domain and matching attributes.
- Clear personal cached data and necessary application state, but avoid deleting unrelated local data or unsynced user-needed data.
- Navigate to a signed-out page and prevent back navigation from showing cached sensitive data.

Do not send tokens in query strings, URL fragments, analytics, crash logs, or support tickets. Never display raw tokens in error messages.

### 8.1. BFF Logout

With a Backend-for-Frontend, the browser usually holds an `HttpOnly` session cookie; the BFF stores access/refresh tokens server-side. On logout:
1. BFF authenticates the session and retrieves the corresponding token reference from the server-side store.
2. BFF marks the local session revoked so new requests are rejected.
3. BFF sends the refresh token to the revocation endpoint with client authentication.
4. BFF deletes token records and session state per policy.
5. BFF returns a response clearing the session cookie.

If the revocation step encounters a network error, the BFF must record a pending status and retry via a secure worker. The local session should be blocked immediately so the user cannot continue operating on the application while upstream token revocation is still being processed.

## 9. Timeouts, Retries, and Race Conditions

A common scenario: the client sends a revocation request, the authorization server commits the revocation, but the response is lost. The client does not know whether the server processed it. RFC 7009 designs responses so repeated revocation requests are safe when a token is already invalid; however, clients still need bounded retries and proper handling of client authentication errors.

Principles:
- Use the same token reference for revocation retries; do not create a new token.
- Use timeouts, backoff, and jitter; bound retry attempts.
- Do not treat HTTP 200 as proof that the token previously existed or that all related access tokens were immediately blocked across all APIs.
- Use internal idempotency/event IDs to prevent duplicate auditing or off-policy event emissions.
- If refresh and logout run concurrently, logout must win: the session/family moves to revoked and late refresh responses must not restore tokens.
- Verify session generation/version before committing refresh results.

~~~mermaid
stateDiagram-v2
    [*] --> Active
    Active --> LoggingOut: User requests logout
    LoggingOut --> Revoked: Server confirms revoke
    LoggingOut --> RevokePending: Network timeout / provider unavailable
    RevokePending --> Revoked: Retry succeeds / token already invalid
    RevokePending --> RevokePending: Bounded retry
    Revoked --> [*]
    note right of Revoked
      Local session blocked
      Token state revoked by issuer
    end note
~~~

Never transition from `Revoked` back to `Active` merely because an old refresh response arrives late. If the user signs in again, a new session/grant and new token lineage must be created.

## 10. Revocation on Token Theft

When an access token or refresh token compromise is detected, incident response may require:
1. Identify affected tokens, clients, subjects, sessions, and grants via safe references/audits.
2. Revoke the refresh token family or related grant to prevent new token issuance.
3. Revoke access tokens if supported; update denylists/introspection/session state so resource servers reject them.
4. Revoke related sessions/credentials if there is evidence of account compromise.
5. Rotate client credentials if a confidential client's secret was exposed.
6. Audit requests made with the token and affected data actions.
7. Notify the user via a verified channel and require appropriate authentication/recovery.
8. Retain audits and required evidence per incident policy.

Do not revoke only the reported token if the attacker might have used the refresh token to generate other tokens. Examine token families, grants, sessions, and child tokens according to the authorization server's capabilities.

## 11. Pseudocode for Logout and Revocation

### 11.1. Client/BFF Logout

~~~text
logout(sessionId):
    session = loadSession(sessionId)
    if session is missing:
        clearLocalSessionCookie()
        return alreadyLoggedOut

    atomicallyMarkSessionLoggingOut(session.id)
    blockNewRequests(session.id)
    stopRefreshJobs(session.id)

    result = revokeAtIssuer(
        token=session.refreshToken,
        tokenTypeHint="refresh_token",
        authenticatedClient=currentClient
    )

    if result is success:
        markSessionRevoked(session.id)
        deleteServerSideTokenMaterial(session.id)
        clearLocalSessionCookie()
        return loggedOut

    persistRevokePending(session.id, safeTokenReference)
    clearLocalSessionCookie()
    enqueueBoundedRetry(session.id)
    return loggedOutLocallyRevokePending
~~~

The pseudocode illustrates state transitions. If retries are needed, store token material in a server-side secret vault with a TTL and restricted access; do not put cleartext tokens into queues/logs. If safe storage for retries is unavailable, record the incident and fall back to revocation via session/grant references.

### 11.2. Resource Server Token Verification

~~~text
authorizeRequest(accessToken, request):
    claims = verifySignatureIssuerAudienceExpiry(accessToken)
    if claims invalid:
        reject

    if policy.requiresOnlineRevocationCheck:
        status = introspectOrCheckSessionVersion(claims)
        if status != active:
            reject

    if policy.usesRevocationDenylist:
        if claims.jti is revoked:
            reject

    requireScopeAndBusinessAuthorization(claims, request)
    allow
~~~

JWT signature verification does not replace authorization checks. APIs must still validate scopes, audience, tenant, subject, and resource permissions. Only query a denylist when required by policy and ensure `jti`/references cannot be spoofed.

## 12. Hands-On Exercise: Designing Token Logout for StudyHub

**Context:** StudyHub has a web BFF, a mobile app, and a Course API. The authorization server issues 10-minute JWT access tokens and rotating refresh tokens. Users can sign in across multiple devices. On logout, they have two options: sign out of the current device or sign out of all devices. Instructor accounts have permission to edit grades, and admin accounts have permission to grant roles.

### 12.1. Policy Design

Determine:
1. Where clients store tokens and which tokens are sent to the revocation endpoint.
2. How token families/grants bind to devices and sessions.
3. How current-device logout differs from all-devices logout in server operations.
4. Whether the Course API checks JWTs offline or uses introspection/session state; what revocation latency is acceptable.
5. How introspection/denylist caching handles TTLs and invalidation.
6. Whether OIDC SSO logout is supported and what scope the UI describes.
7. How revocation timeouts, retries, worker outages, and refresh/logout races are handled.
8. When a token is stolen, whether to revoke the family, grant, session, or other credentials.
9. Which references audits store without logging raw tokens.
10. Which sensitive actions must fail closed when revocation state cannot be verified.

### 12.2. Acceptance Test Suite

| Case | Expected Result |
| --- | --- |
| Current-device logout | Device session and token family revoked; other devices continue operating per policy. |
| All-devices logout | All sessions/families/grants within account scope revoked. |
| Client only clears local token | Test proves copied token still works until server revokes/expires; real logout flow must call revoke. |
| Valid refresh token revoked | Authorization server refuses to issue new access tokens from it. |
| Resubmit already-revoked token | Handled idempotently; token is not restored. |
| Nonexistent token sent to RFC 7009 endpoint | Response per RFC does not reveal whether token existed. |
| Confidential client wrong auth | Revocation request rejected per policy; client must not report successful revocation. |
| JWT access token issued before logout | API rejects per designed online/denylist mechanism or accepts only within published TTL window. |
| Introspection cache still active after revoke | Cache invalidation/TTL meets the action's revocation SLA. |
| Concurrent refresh and logout | Logout wins; stale refresh response does not restore session/family. |
| Revocation response timeout after server commit | Bounded retries; final state remains revoked. |
| Authorization server outage | Local session blocked; pending revocation recorded and handled per policy. |
| ID token sent to resource API | API rejects; ID token is not an access token. |
| RP logged out while OP session remains | UI claims only local logout; SSO logout requires separate flow. |
| Unregistered `post_logout_redirect_uri` | OP/client rejects invalid redirect. |
| Replayed logout link | No unauthorized action; `state`/`nonce` and session binding verified. |
| Raw token appears in logs/queues | Test fails; pipeline must redact and payloads must use only safe references. |
| Stolen token | Family/grant revoked and resource server state updated per incident policy. |
| User presses back after logout | No sensitive cached data displayed and new requests rejected. |
| Audit event delivered twice | Event processing is idempotent; no off-policy side effects. |

### 12.3. Self-Assessment Questions

1. Why is deleting local tokens insufficient for post-logout protection?
2. How does RFC 7009 define the endpoint and responses?
3. Why does HTTP 200 from the revocation endpoint not prove the token was previously active?
4. Does revoking a refresh token automatically invalidate all JWT access tokens immediately?
5. What problem do introspection and denylists solve, and at what cost?
6. How does single-device logout differ from all-devices logout?
7. How does OAuth token revocation differ from OIDC RP-Initiated Logout?
8. Why must logout win over a concurrently running refresh request?
9. When a token is stolen, why must the entire token family/grant be examined?
10. What should the system tell the user if local logout finished while upstream revocation is pending?

**Completion criteria:** Learners can describe the full logout flow from client to authorization server and resource server, explain the limits of offline JWTs, choose appropriate revocation mechanisms, distinguish local/OAuth/OIDC logout, and prove via tests that revoked tokens cannot continue granting access beyond the published window.

## 13. Operations and Monitoring

Metrics to track:
- Count of logout requests by scope: device, session, family, or all sessions.
- Rate of successful, pending, timed-out revocations and client auth failures.
- Latency from logout request until each resource server stops accepting tokens.
- Rate of revoked tokens still accepted due to caching or propagation delay.
- Queue backlog, retry counts, and duplicate events.
- Rate of post-logout refresh requests and reuse attempts.
- Number of sessions/families revoked due to compromise incidents.
- Rate of successful OIDC logout callbacks and redirect validation failures.

Audits should record account reference, client ID, session/family reference, token type, issuer, timestamp, logout scope, actor, outcome, and policy version. Do not store raw access tokens, refresh tokens, ID tokens, cookies, or client secrets. Restrict audit access and configure retention per policy.

Define a concrete revocation SLA per API category. For example, administrative APIs may require faster propagation than content-reading APIs. Measure actual time from revocation commit until token rejection; do not measure only the endpoint's HTTP 200 response time.

When providers or event buses experience incidents, keep local logout state consistent, safely persist pending work, apply bounded retries, and alert operations. Upon service recovery, reconcile unprocessed events and verify token families remain revoked. Never automatically reactivate a session simply because a retry worker failed.

## 14. Further Reading

- **RFC 7009 — OAuth 2.0 Token Revocation**: token revocation endpoint and response semantics.
- **RFC 6749 — OAuth 2.0 Authorization Framework**: roles of access tokens, refresh tokens, and grants.
- **RFC 7662 — OAuth 2.0 Token Introspection**: checking token state at resource servers.
- **OpenID Connect RP-Initiated Logout**: requesting the OP to end an SSO session.
- **OpenID Connect Front-Channel Logout / Back-Channel Logout**: coordinating logout between OP and RPs.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security**: token protection, refresh token rotation, and replay.
- **OWASP OAuth 2.0 Cheat Sheet and Session Management Cheat Sheet**: best practices for protecting tokens/sessions and logout.
- **OWASP ASVS**: verification criteria for authentication, sessions, and access control.

In production implementations, define the logout scope, issuer semantics, how resource servers verify state, propagation SLAs, and fallbacks when revocation services are unavailable. **Secure logout is complete when clients stop using credentials, the authorization server revokes further issuance, and resource servers reject tokens within the committed revocation window; merely clearing tokens from the UI is not enough.**
