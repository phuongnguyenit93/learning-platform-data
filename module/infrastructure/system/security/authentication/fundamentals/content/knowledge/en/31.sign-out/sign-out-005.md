# Session Invalidation on Logout

> **Chapter:** Sign-out  
> **Scope:** The **SECURITY_AUTHENTICATION_FUNDAMENTALS** module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson explains how to properly terminate sessions when a user logs out: revoking server-side state, deleting cookies in the browser, handling distributed tokens and sessions, synchronizing logout across applications, and verifying that old credentials are no longer accepted.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish deleting cookies in the browser from invalidating sessions server-side.
2. Describe the logout lifecycle for server-side sessions, access tokens, refresh tokens, and SSO sessions.
3. Design secure, CSRF-protected, idempotent, and auditable logout.
4. Invalidate sessions in multi-instance systems or systems using distributed session stores.
5. Understand the revocation limitations of self-contained JWTs and select appropriate mechanisms.
6. Handle single-application logout, IdP logout, and all-device/all-session logout.
7. Handle in-flight requests, race conditions, caching, and browser back-forward cache after logout.
8. Implement logout in Java/Spring Security and build a testing matrix.

## 2. What Does Logout Truly Mean?

When a user signs in, the system creates one or more credentials that sustain access:

- A session ID in a cookie pointing to server-side session state.
- An access token allowing resource API calls.
- A refresh token capable of issuing new access tokens.
- A session cookie at the Identity Provider (IdP).
- Individual local sessions at each application participating in SSO.

**Secure logout means making the relevant credentials or session state no longer accepted within the chosen logout scope.** The browser not sending the cookie on future requests is only one part of the process.

For example, An logs into an application. The server creates session `S-123` and the browser receives a cookie containing the session ID. An clicks Logout. If the application only deletes the cookie in the browser while session `S-123` remains active on the server, an attacker who copied the cookie earlier can still send it and keep using the session.

Therefore, distinguish carefully:

| Activity | Where State Changes | Result |
|---|---|---|
| Clear cookie | Browser | The current browser stops automatically sending that cookie |
| Invalidate session | Session store/server | The old session ID no longer maps to a valid session |
| Revoke refresh token | Authorization server/token store | That refresh token can no longer be used to request new tokens |
| Revoke access token | Authorization/resource server per supported mechanism | The token is rejected within the system's timing and scope |
| Clear client state | SPA/browser memory/cache | The UI does not continue displaying a logged-in user state |
| IdP logout | Identity Provider | Terminates the login session at the IdP per protocol |
| Global logout | Multiple RPs/devices/sessions | Revokes the sessions covered by the request |

Logout must clearly define its scope: only the current session, all sessions of one application, the IdP session, or all sessions and refresh tokens of the account.

## 3. Logout Model with Server-Side Sessions

In the traditional session model, the browser holds the session ID; the server holds authentication state, the principal, and session metadata.

~~~mermaid
sequenceDiagram
    autonumber
    actor User
    participant Browser
    participant App as Application
    participant Store as Session store

    User->>Browser: Click Logout
    Browser->>App: POST /logout + session cookie + CSRF token
    App->>App: Validate request and identify current session
    App->>Store: Invalidate session ID
    Store-->>App: Session invalidated
    App-->>Browser: Clear session cookie + no-store response
    Browser->>Browser: Clear local authenticated state
    Browser-->>User: Redirect to public page
~~~

The order matters:

1. The server validates the logout request and identifies the exact session.
2. The server invalidates the session in the authoritative state store.
3. The server deletes or replaces the cookie using `Set-Cookie` with the exact same cookie scope.
4. The browser clears UI state and navigates to a public page.
5. The system logs an audit event without storing cookies/session secrets.

If the session store is unreachable, the application must handle it according to defined policy. Never report system-wide logout success if only the browser cookie was deleted while the server session remains active.

## 4. Why Is Deleting Cookies Not Enough?

A cookie is a client-side copy of a credential in the browser. Deleting the cookie affects only the current browser's copy. It does not delete:

- Cookies already copied by an attacker.
- Cookies in another browser profile or device.
- The session record in Redis/database/session cluster.
- Issued refresh tokens or access tokens.
- Local sessions at other applications.
- The login session at the IdP.

Example:

~~~text
Before logout:
  Browser A -> Cookie SESSION=S-123
  Attacker  -> Copied cookie SESSION=S-123
  Server    -> Session S-123 = ACTIVE

After clearing cookie only in Browser A:
  Browser A -> Cookie removed
  Attacker  -> Still has SESSION=S-123
  Server    -> Session S-123 = ACTIVE

After server invalidates session:
  Browser A -> Cookie removed
  Attacker  -> Still has old SESSION=S-123
  Server    -> Session S-123 = INVALID
~~~

The old session ID must be rejected regardless of which browser or IP sends the request. Do not rely on the user having closed the tab, closed the browser, or cleared history.

## 5. Deleting Cookies with the Exact Scope

Browsers identify cookies by attributes such as name, domain/host-only, path, and related policies. When deleting a cookie, the response must specify the same name and scope used when the cookie was created, and set `Max-Age=0` or `Expires` in the past.

Example:

~~~http
HTTP/1.1 302 Found
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store
Location: /signed-out
~~~

If the old cookie was created with a different `Path` or a `Domain` attribute, sending an empty cookie with a mismatched scope may fail to delete the old copy. With the `__Host-` prefix, the cookie requires `Secure`, `Path=/`, and no `Domain`.

Notes:

- Do not place session IDs in URLs to support logout.
- Do not use GET to perform state-changing logout; use POST or an equivalently safe mechanism.
- Delete the application's own session cookies; do not delete cookies outside the application's management scope.
- Do not treat `Max-Age=0` as server-side session revocation.
- Cookie deletion must work even when requests arrive through a reverse proxy/HTTPS termination.

## 6. CSRF Protection for Logout

Logout is also a state-changing operation. If cookies are automatically attached by the browser, a malicious site can attempt to send a logout request on the user's behalf, causing forced logout or interrupting workflows.

Forced logout is usually less severe than unauthorized fund transfers, but it can be used to cause denial of service, disrupt workflows, or combine with login CSRF/session confusion.

Controls:

- Use POST for logout.
- Enable framework CSRF protection for cookie-based sessions.
- Use CSRF tokens or an appropriate anti-CSRF mechanism.
- Configure `SameSite` appropriately, but do not treat it as the sole defense layer.
- Validate `Origin`/`Referer` when appropriate for the architecture.
- Do not allow a simple GET endpoint, image, or link to execute logout.

For bearer-token APIs that do not rely on automatically sent cookies, the threat model differs; authorization and token protection are still required, though traditional cookie CSRF may not apply in the same way.

## 7. Logout in Multi-Instance Applications

If an application runs across multiple nodes, invalidating a session only in one instance's memory is insufficient. Subsequent requests may be routed by the load balancer to another node still holding the old session.

Models:

| Model | Behavior | Requirement |
|---|---|---|
| Per-node in-memory session | Session exists in only one process | Sticky sessions do not solve cluster-wide revocation; requires synchronization or a shared session store |
| Shared Redis/session store | Nodes read the same session state | Invalidate in the shared store and handle caches |
| Database-backed session | Sessions are stored in the DB | Appropriate transactions/conditional updates and indexing |
| Stateless JWT | No central session record by default | Requires revocation/denylist/introspection strategy or short lifetime |
| Hybrid | Cookie session and downstream tokens | Logout must handle each credential type |

~~~mermaid
flowchart LR
    B["Browser"] --> LB["Load balancer"]
    LB --> N1["App node 1"]
    LB --> N2["App node 2"]
    LB --> N3["App node 3"]
    N1 --> S[("Shared session store")]
    N2 --> S
    N3 --> S
    N2 -->|"Invalidate session key"| S
    S -->|"Invalid state visible to all nodes"| N1
    S -->|"Invalid state visible to all nodes"| N3
~~~

With a shared store, every node must observe the invalidated state within the defined consistency/SLA bounds. If the application caches sessions locally, that cache must be cleared or expired when the session is revoked.

## 8. Logout and JWT Access Tokens

JWT access tokens are typically self-contained: resource servers verify the signature, issuer, audience, and expiration without querying the authorization server on every request.

This reduces runtime dependencies, but creates limitations for logout:

- Deleting browser cookies does not invalidate a copied JWT.
- Revoking a refresh token prevents new token issuance, but old access tokens can still be used until `exp`.
- Rotating signing keys is not a normal per-token revocation method and has broad impact.
- Resource servers may keep accepting tokens unless an additional state check exists.

Strategies:

1. **Short-lived access tokens:** shrink the window in which old tokens remain valid.
2. **Opaque tokens + introspection:** resource servers ask the authorization server for token status, optionally cached for a bounded period.
3. **Denylist/revocation store:** resource servers check revoked token IDs or `jti`; requires protecting and synchronizing the store.
4. **Session/version claims:** tokens carry a session/account version and APIs compare against server-side state when needed.
5. **Event-driven revocation:** publish events to APIs/gateways to update state; must handle lost events and replay.
6. **Sender-constrained tokens:** DPoP or mTLS reduces the ability to use copied tokens from another sender, though it does not replace revocation.

Choose a strategy based on risk, acceptable revocation latency, system scale, and operational cost.

## 9. Refresh Token Revocation and Token Families

Refresh tokens typically live longer than access tokens and can mint new tokens. Logout must revoke the refresh token or associated token family if stored by the application.

With refresh token rotation:

- On each successful refresh, the old token is invalidated and a new token is issued.
- If an old token is reused, the authorization server can detect reuse and revoke the token family per policy.
- Logout should revoke the current refresh token or corresponding family, not merely delete the browser's copy.
- If refresh tokens are stored server-side in a BFF, the BFF must delete/revoke both the record and the credential at the authorization server as supported.

Do not log refresh tokens or put them in query strings. When logout partially fails, record which credentials were revoked and which may still be active.

## 10. OAuth Token Revocation Endpoint

OAuth Token Revocation (RFC 7009) defines an endpoint for clients to request token revocation from the authorization server. The client sends the token and required details per configuration/provider.

Illustrative example:

~~~http
POST /oauth/revoke HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

token=<url-encoded-refresh-token>&token_type_hint=refresh_token
~~~

Do not use real URLs or real tokens in examples. The endpoint and client authentication method depend on the authorization server.

Notes:

- The client must authenticate using its registered method.
- The authorization server must handle tokens belonging to the client/issuer per policy.
- A successful response does not automatically guarantee all resource servers have stopped accepting self-contained JWTs.
- With opaque tokens/introspection, the inactive state can be observed according to timing/caching.
- The client must handle network failures and not report system-wide revocation without appropriate confirmation.

## 11. Logout in OpenID Connect SSO

OIDC can involve multiple sessions:

1. Local session at the RP (application).
2. Login session at the OpenID Provider (OP/IdP).
3. Access/refresh tokens issued to the client.
4. Local sessions at other RPs.

Logging out of one RP does not automatically end the remaining sessions.

### RP-Initiated Logout

OIDC RP-Initiated Logout allows the RP to redirect the browser to the OP's end-session endpoint per discovery/configuration. The RP can send `id_token_hint` and a registered `post_logout_redirect_uri`; some implementations support `state`.

Conceptual sequence:

1. RP invalidates the local session.
2. RP deletes local cookies.
3. RP redirects the browser to the OP end-session endpoint per configuration.
4. OP processes the IdP session and may prompt for interaction/consent per policy.
5. OP redirects to the registered post-logout redirect URI if permitted.

The local session must be invalidated even if the OP logout endpoint errors or the browser does not complete the redirect. Never rely solely on redirecting to the IdP to protect the current application.

### Back-Channel Logout

Back-channel logout allows the OP to send a Logout Token to the RP server-side. The RP verifies the token per profile, identifies affected sessions/users, and invalidates the corresponding local sessions.

The RP must:

- Verify issuer, audience, signature, expiration, and the logout event claim.
- Check `sid`/`sub` per profile.
- Prevent replay with appropriate `jti`/event tracking.
- Invalidate only sessions belonging to the corresponding issuer/client.
- Handle retries idempotently.

### Front-Channel Logout

Front-channel logout uses browser redirects or loading content from RPs to signal logout. It depends on the browser, cookie policies, and whether pages actually load. Front-channel should not be treated as the sole guarantee of system-wide logout.

## 12. SAML Single Logout

SAML 2.0 defines a Single Logout (SLO) profile to pass logout requests/responses between SPs and the IdP or session participants depending on deployment.

An SP must:

- Verify issuer and signatures per trust configuration.
- Validate destination/recipient and request correlation.
- Identify the exact session/user based on `NameID`/session index per profile.
- Prevent replay and handle repeated requests idempotently.
- Invalidate the local session even if other participants do not respond.

SAML SLO can become complex when multiple SPs participate; browser closures, timeouts, or a failing SP can leave the distributed flow incomplete. Each SP must still invalidate its own local session upon a valid request.

## 13. Current Logout vs. Logout All Devices

### Logout Current Session

Invalidates only the current session and tokens bound to that session. Other devices continue working per policy.

### Logout All Sessions

Revokes all sessions/token families of the account within the service scope. Required steps:

1. Re-verify the user and check authorization to perform the action.
2. Retrieve sessions/token families from a server-side source.
3. Invalidate/revoke in retryable batches.
4. Increment the session/account version or publish events to block old sessions.
5. Revoke refresh tokens and handle unexpired access tokens.
6. Report the outcome and audit the number of credentials processed.

If some services do not confirm revocation, the UI must clearly disclose the pending or failed scope; never report all sessions revoked if only a partial revocation succeeded.

### Account/Session Version

One model stores a session generation/version on the account. On logout all or security reset, the server increments the version. Sessions/tokens carrying an older version are rejected when checked against current state.

In return, this introduces a dependency on server-side state or synchronized caches; a version claim cannot be used without a place to compare it against.

## 14. Logout During In-Flight Requests

Logout and business requests can happen almost simultaneously:

- Request A has verified the session and is executing a transaction.
- Request B invalidates the session because the user clicked Logout.
- Request A completes after logout.

Invalidating a session does not automatically cancel every request that already passed authentication middleware. Define semantics clearly:

- Should requests started before logout be allowed to finish?
- For high-value actions, should session/account version be re-checked right before commit?
- Can running jobs be canceled or only new requests blocked?
- Must logout wait for active transactions to finish?

For sensitive operations, verify session/account state and authorization at the commit point or transaction boundary. Never assume that once middleware validated a request, the state cannot change.

### Race Conditions and Idempotency

Two concurrent logout requests must yield the same final outcome: the session is no longer active. Invalidation should be idempotent; calling it again must not resurrect the session or throw errors that confuse the client.

If logout all runs concurrently with a new login, policy must define whether the new login is allowed or requires re-authentication after a security reset. Use versioning/generation or event ordering to avoid revoking a brand-new session by mistake or reviving an old one.

## 15. Caching, Browser History, and Back-Forward Cache

After logout, sensitive pages may remain visible due to browser cache, memory state, or the back-forward cache (BFCache). Visibility does not mean the server session is still valid, but it can expose data on shared devices.

Controls:

- Sensitive responses use `Cache-Control: no-store` when appropriate.
- SPAs clear access tokens, user profiles, and sensitive data from memory/stores.
- When a page is restored from BFCache, check session state before displaying sensitive data.
- APIs must verify sessions/tokens on every request rather than relying on UI state.
- After logout, navigate to a public page containing no sensitive data.
- Do not place tokens/session IDs in URLs or history.

Example headers:

~~~http
Cache-Control: no-store
Pragma: no-cache
~~~

`no-store` does not erase screenshots, clipboards, or data already copied by a user. It is a cache control layer, not a substitute for authorization and session revocation.

## 16. Logout Auditing and Notifications

Audit events can record:

- Internal account/principal.
- A non-authenticating correlation ID form of the session identifier.
- Client/application and logout scope.
- Timestamp, outcome, and reason code.
- Number of sessions/token families revoked or still pending.
- Trigger source: user, admin, incident response, or policy.

Do not log:

- Bearer-secret cookies/session IDs.
- Access tokens or refresh tokens.
- `Authorization` headers.
- Passwords, OTPs, recovery codes, or private keys.

Notifying users of logout-all or admin-triggered session revocations can help them detect unusual activity. Never send links containing sessions/tokens or information that could recover credentials.

## 17. Java/Spring Security: Logout with Server-Side Sessions

Spring Security provides logout support to handle authentication, sessions, and cookies. Example configuration:

~~~java
@Bean
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**", "/login").permitAll()
            .anyRequest().authenticated())
        .logout(logout -> logout
            .logoutUrl("/logout")
            .invalidateHttpSession(true)
            .clearAuthentication(true)
            .deleteCookies("JSESSIONID")
            .logoutSuccessUrl("/signed-out")
            .permitAll())
        .build();
}
~~~

Spring Security supports logout via POST by default when CSRF protection is enabled. Keep CSRF protection active for cookie-based applications and submit a CSRF token in forms/requests. Cookie names must match servlet/container configuration; if using Spring Session, the cookie may be named `SESSION` or a custom name.

### Shared Session Store

With Spring Session Redis/JDBC, sessions must be stored in a shared repository. Spring Security logout must invalidate the session through the configured `HttpSession`/session repository so all nodes observe that the session is no longer valid.

Verify:

- The session record is actually deleted or marked invalid in the store.
- Other nodes no longer accept the old cookie.
- Local caches do not hold active sessions for too long.
- The cookie is deleted with the exact name/path/domain.
- Redis/database outages have clear behavior and auditing.

### Clearing SecurityContext

Logout handlers must clear `SecurityContext` and invalidate the HTTP session. Do not merely remove one attribute in a controller while leaving the security context/session repository retaining the old principal.

## 18. Java: Logout Service for Tokens and Multiple Sessions

Example logout orchestration skeleton:

~~~java
record LogoutResult(
    boolean localSessionInvalidated,
    boolean refreshTokenRevoked,
    boolean globalLogoutRequested
) {}

@Service
class LogoutService {
    private final SessionRegistry sessions;
    private final RefreshTokenRevoker refreshTokens;
    private final AuditRecorder audit;

    LogoutService(
            SessionRegistry sessions,
            RefreshTokenRevoker refreshTokens,
            AuditRecorder audit) {
        this.sessions = sessions;
        this.refreshTokens = refreshTokens;
        this.audit = audit;
    }

    LogoutResult logoutCurrent(
            AuthenticatedPrincipal principal,
            String sessionId) {

        sessions.invalidate(principal.accountId(), sessionId);
        boolean revoked = refreshTokens.revokeForSession(
            principal.accountId(), sessionId);

        audit.recordLogout(
            principal.accountId(),
            "CURRENT_SESSION",
            revoked ? "COMPLETED" : "PARTIAL"
        );

        return new LogoutResult(true, revoked, false);
    }
}
~~~

This is an architectural example; `SessionRegistry` and `RefreshTokenRevoker` are application components to implement with appropriate repositories/providers. Never pass raw tokens to audits. If token revocation fails due to network errors, return a partial/pending state and use appropriate retries/outbox instead of claiming every credential was revoked.

### Revoke All Sessions

~~~java
@Transactional
void revokeAll(UUID accountId) {
    accountSecurityState.incrementSessionVersion(accountId);
    sessions.invalidateAll(accountId);
    refreshTokens.revokeAllForAccount(accountId);
    audit.recordGlobalLogout(accountId);
}
~~~

The example above assumes operations share suitable transactional semantics. If the session store, authorization server, and audit reside on separate systems, a single DB transaction cannot atomically span all of them. Use an outbox/saga, idempotent retries, progress states, and monitoring to handle partial failures.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Only deleting browser cookies | Copied cookies still work | Invalidate session server-side |
| Only invalidating session without clearing cookies | Browser keeps sending old cookie causing errors | Clear cookie with exact scope |
| Using GET for logout | CSRF/forced logout happens easily | POST and CSRF protection |
| Invalidating in one node's memory | Other nodes still accept the session | Shared session store or revocation propagation |
| Only deleting access tokens in SPA | Refresh token/server session still exists | Revoke refresh/session and clear client state |
| Assuming JWT is instantly revoked | APIs may accept JWT until `exp` | Introspection/denylist/versioning or short lifetime |
| RP logout without understanding IdP session | Next SSO auto-logs back in | Design clear RP-initiated/IdP logout |
| Thinking IdP logout deletes all RP sessions | Local sessions may stay alive | Back-channel/front-channel/local revoke per profile |
| Ignoring in-flight requests | Sensitive actions can commit after logout | Recheck session/version at commit point |
| Revoke-all ignores refresh tokens | User/attacker can mint new tokens | Revoke token families and sessions |
| Audit logs raw cookies/tokens | Logs become a credential leak source | Log only correlation IDs and metadata |
| Reporting revoke-all success when one service fails | User misunderstands revoked scope | Return partial result and monitored retries |
| Caching sensitive pages after logout | Data stays visible on shared devices | `no-store`, clear client state, and revalidate |

## 20. Logout Testing Matrix

| Test | Expected Result |
|---|---|
| Successful current-session logout | Server-side session record invalidated |
| Reuse old cookie after logout | Server rejects |
| Clear cookie only while session store stays active | Test detects copied cookie still accepted; config must be fixed |
| Cookie deleted with wrong `Path`/`Domain` | Test detects cookie still persists |
| Cross-site logout request | CSRF protection rejects |
| Send GET to logout endpoint | Does not perform state-changing logout |
| Call logout twice | Idempotent, session stays invalid |
| Two app nodes receive old cookie after logout | Both reject |
| Shared session store temporarily unavailable | Behavior follows policy; does not falsely report complete revocation |
| Refresh token after logout | Authorization server rejects revoked token |
| Old access JWT after logout | Rejected per revocation/version/introspection strategy or expires per SLA |
| OIDC RP logout endpoint failure | Local RP session still invalidated |
| OIDC back-channel Logout Token wrong issuer/audience | RP rejects |
| Replayed Logout Token | RP handles per replay protection/idempotency |
| SAML `LogoutRequest` wrong signature/issuer | SP rejects |
| Logout all sessions | All in-scope sessions revoked or partial clearly reported |
| New login concurrent with logout all | Version/ordering policy produces deterministic outcome |
| Business request in flight during logout | Commit/cancel behavior matches policy; sensitive actions recheck if needed |
| Browser back button after logout | API returns no data; UI does not display stale state per policy |
| BFCache restore after logout | App checks session before displaying sensitive data |
| Logout audit | Contains principal/scope/result, no raw cookies/tokens |
| Retry after revocation error | Idempotent; eventually reaches revoked state or reports actionable error |

Test local sessions, IdP sessions, refresh tokens, and access tokens. Use mock credentials; never copy production session cookies or tokens into test reports.

## 21. Scenario Analysis

### Scenario A: User Deletes Cookie While Attacker Stays Signed In

An clicks Logout. The application sends `Set-Cookie` with `Max-Age=0` but does not delete the session record. An attacker holds a previously copied cookie.

**Analysis:** The browser cookie was deleted, but the server session remains active. Invalidate the session in the store before or alongside clearing the cookie; verify the old cookie is rejected from every node.

### Scenario B: Logging Out of One RP Leaves IdP Session Active

An logs out of CRM and opens the HR portal. The HR portal automatically signs An in because the IdP session is still alive.

**Analysis:** Local RP logout does not equal IdP logout. If full SSO logout is required, use OIDC RP-Initiated Logout/SAML SLO and appropriate propagation mechanisms; still invalidate each RP's local session.

### Scenario C: JWT Still Calls APIs After Logout

The SPA clears the access token from memory, but a copy of the token remains in a log. The API accepts the JWT until `exp`.

**Analysis:** Deleting tokens on the client does not revoke copies. Address the leak, revoke refresh tokens, shorten access token lifetimes, and use introspection/denylists/session versioning if early revocation is needed.

### Scenario D: Logout All Encounters Partial Failure

The application invalidated local sessions, but the authorization server timed out while revoking refresh tokens. The UI still displays "Signed out of all devices."

**Analysis:** The result does not reflect actual state. Report partial/pending status, perform idempotent retries via outbox/jobs, monitor, and notify upon completion; do not claim all credentials were revoked.

### Scenario E: Money Transfer Completes After Logout

A money transfer request has already passed authentication middleware. The user clicks logout in another tab before the request commits.

**Analysis:** Invalidating a session does not automatically cancel in-flight requests. For sensitive actions, check session/account version and transaction authorization at the commit point or per published semantics.

## 22. Design and Operations Process

Before shipping logout, verify:

1. Is the logout scope current session, application, IdP, or all devices?
2. Which credentials exist: cookie sessions, access tokens, refresh tokens, IdP sessions, and RP local sessions?
3. Which session store is authoritative; do all nodes observe invalidations?
4. Are cookies deleted with the exact name, `Path`, `Domain`/host-only, `Secure`, and `SameSite`?
5. Does the logout endpoint use POST and CSRF protection?
6. Are refresh tokens/token families revoked?
7. How long can self-contained access tokens remain valid; are introspection, denylists, or version checks present?
8. To what extent is OIDC/SAML logout propagation supported, and is failure handling implemented?
9. Can in-flight requests commit after logout; which actions require re-checking?
10. Does logout-all have versioning, batching, retries, an outbox, and partial status?
11. How are browser cache, SPA state, and BFCache handled?
12. Do audits record sufficient scope/outcomes without containing credentials?
13. Are alerts configured when revocation fails or logout propagation lags?
14. Are cookie theft, node failover, IdP outages, and partial revocation rehearsed?

## 23. Key Takeaways

- **Logout is more than deleting cookies.** Sessions must be invalidated at the authoritative state store.
- **Copied cookies still work if the server session remains active.** Verify old cookies are rejected by every node.
- **Logout must handle each credential type.** Sessions, access tokens, refresh tokens, IdP sessions, and RP sessions have distinct lifecycles.
- **Self-contained JWTs do not automatically become invalid on browser logout.** Choose short lifetimes, introspection, denylists, or session versioning based on revocation needs.
- **SSO has multiple session layers.** Logging out of one RP does not automatically end the IdP session or other RPs.
- **Logout endpoints need CSRF protection and idempotent semantics.** Do not use GET to mutate state.
- **Distributed systems require revocation propagation.** One node clearing in-memory state is not enough.
- **In-flight requests may complete after logout.** For sensitive actions, re-check state at commit time.
- **Never report system-wide logout success when partial failures remain.** Track retries and actual revocation state.
- **Audits must not contain bearer secrets.** Log correlation IDs, scope, outcomes, and reason codes.

Secure logout is a revocation workflow with an explicit scope: the server invalidates the session, tokens are revoked per system capability, the browser deletes cookies and local state, RPs/IdP coordinate per protocol, and any partial failures are observable. Only when old credentials are genuinely rejected can the session be considered terminated.
