# Logout Failure — Handling Failed Sign-Outs and Reliable Session Revocation

> **Chapter:** Sign-out  
> **Topic:** Logout failure  
> **Scope:** This lesson belongs to the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. It analyzes causes of incomplete sign-out, distinguishes client-side state deletion from server-side state revocation, handles errors across multiple services/IdPs, and designs retries, idempotency, auditing, and tests to ensure old session credentials do not remain accepted.

## 1. What Is a Logout Failure?

A **logout failure** occurs when part or all of an authentication state can still be used after a user requests sign-out, or when the UI reports that the user has signed out while the server has not actually invalidated the session and related credentials.

For example, Mai clicks "Sign out" on the learning portal. The browser deletes the session cookie, but the server never receives the revocation request because the network dropped. A copy of the cookie stolen earlier remains valid on another machine. If the server relies solely on the browser having deleted its cookie to conclude logout is complete, the stolen session can still access resources.

Sign-out typically involves multiple states: browser cookies, server session records, access/refresh tokens, caches across multiple instances, sessions at the Identity Provider (IdP), sessions at federated applications (Relying Parties/Service Providers), and other devices. One step succeeding does not mean all states have been revoked.

**The security goal of local logout is to make the server reject the current session on subsequent requests.** If the user selects logout all devices or SSO logout, the system must also handle other sessions and tokens within the stated scope.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish cookie deletion, server-side session revocation, token revocation, and Single Logout.
2. Identify logout failure modes across browsers, backends, token services, caches, and IdPs.
3. Design secure, idempotent, and CSRF-resistant logout endpoints.
4. Handle partial failures, retries, timeouts, and ambiguous outcomes.
5. Ensure revocation propagates across multiple instances and regions.
6. Distinguish local logout, single-device logout, logout all devices, and federated logout.
7. Handle race conditions with in-flight requests and cache/session replicas.
8. Design auditing, UX, recovery, and tests for failure scenarios.

## 2. Logout Has Multiple Scopes

Before assessing success or failure, determine which logout scope the user requested.

| Scope | Meaning | State That Must Be Handled |
| --- | --- | --- |
| **Local logout** | Sign out of the current application | Local sessions, cookies, and app-managed tokens. |
| **Logout current device/session** | Revoke the active session on the current device | One session record and credentials referencing that session. |
| **Logout all devices** | Revoke all sessions of the account | All sessions, refresh token families, and related session credentials. |
| **IdP logout** | Terminate the session at the Identity Provider | IdP session and cookies under the IdP's domain. |
| **Single Logout (SLO)** | Coordinate sign-out between IdP and RPs/SPs | Related sessions across multiple systems per supported protocol. |
| **Revoke token** | Invalidate specific tokens or token families | Access/refresh tokens per authorization server mechanism. |

A "Sign out" button normally means local logout. Never advertise local logout as signing out of all applications if the system cannot perform or confirm that action.

### Explicit Commitments

- "Sign out of this app" means the local session has been revoked.
- "Sign out this device" requires identifying which sessions belong to that device.
- "Sign out of all devices" requires revoking all sessions/tokens within the account scope.
- "Sign out of school/enterprise account" may require IdP logout and SLO; an RP cannot directly delete cookies belonging to the IdP's domain.

## 3. Distinguishing Cookie Deletion and Session Revocation

These two operations address opposite sides:

- **Client-side cookie deletion:** the browser stops sending the cookie on future requests from that browser.
- **Server-side session revocation:** the server marks the session inactive and rejects all requests using that session ID, including stolen copies.

Common failure example:

~~~text
Browser A: holds session cookie S1
Attacker B: copied cookie S1

Mai clicks logout:
  Browser A deletes cookie S1

Attacker B resends S1:
  Server still finds session S1 = ACTIVE
  -> Request is still accepted
~~~

Therefore, local logout requires revoking the server-side record. Cookie deletion is browser-side state cleanup, not a substitute for revocation.

### Cookies Must Be Deleted with Exact Scope

For the browser to delete a cookie, the response must match the name, `Path`, and `Domain` used when creating it; other attributes should remain consistent with configuration. Example:

~~~http
Set-Cookie: __Host-app_session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
~~~

If the original cookie was created with a different `Path`/`Domain`, a mismatched deletion instruction can leave the old cookie intact. With the `__Host-` cookie prefix, `Domain` must not be set and `Path` must be `/` per prefix rules.

Do not rely on the browser reporting cookie deletion to conclude that the server session has been revoked.

## 4. Common Logout Failure Modes

| Failure Mode | Symptom | Risk |
| --- | --- | --- |
| Client never sends request | Browser tab closed, script failed, or offline | Server session stays active. |
| Server fails to process revoke | Timeout, exception, or database unavailable | Cookie deleted, yet session remains usable elsewhere. |
| Cookie not deleted | Wrong `Path`/`Domain`, blocked response, or duplicate cookie names | Browser keeps sending the cookie. |
| Cache not invalidated | Instance A revokes, instance B keeps active cache | Session continues to be accepted at another instance. |
| Refresh token not revoked | Local session ended, yet client can mint new access tokens | API access continues via tokens. |
| IdP/SLO unresponsive | IdP offline or RP misses logout event | Sessions in other domains survive. |
| Forged/invalid logout message | Endpoint accepts unverified message | Attackers revoke wrong sessions or cause DoS. |
| Race with in-flight request | Request past authentication commits post-logout | Side effect occurs after user signed out. |
| UI reports success too early | UI navigates to login before server confirms | User assumes revoked when server has not acted. |
| Browser cache/BFCache | Sensitive page still appears on Back | Old content stays visible despite revoked session. |

A system must define failure modes and states after each step rather than returning a generic HTTP 200/500.

## 5. Secure Local Logout Sequence

A local logout flow can consist of:

1. Receive logout request on a CSRF-checked endpoint when cookies are auto-sent.
2. Identify the current session from the cookie and query state on the server.
3. Validate session/account context and permission to perform the action.
4. Revoke the session in the authoritative state store.
5. Revoke related refresh tokens or token families if managed by the app.
6. Emit a cookie-deletion response with the exact scope.
7. Write an audit event without raw session secrets.
8. Return a server-confirmed logout status.
9. Navigate the browser to a public/login page.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant S as Session Store
    participant T as Token Service
    B->>A: POST /logout + CSRF token + session cookie
    A->>A: Validate request and resolve session
    A->>S: Revoke local session
    S-->>A: Revocation committed
    A->>T: Revoke linked refresh token (if applicable)
    T-->>A: Revocation result
    A-->>B: Expire session cookie + logout status
    B->>A: Request with old cookie (if copied)
    A->>S: Resolve session status
    S-->>A: REVOKED
    A-->>B: Reject / redirect to login
~~~

Exact ordering may vary with transaction boundaries. However, the server must ensure the local session is no longer accepted before declaring local logout complete. Calling IdP logout can be a subsequent step or separate workflow; never let an unavailable IdP leave the local session active.

## 6. Logout Endpoints Need Anti-CSRF Protection

Because browsers attach session cookies automatically, an attacker can trick a user into sending a logout request from another website. This is typically logout CSRF. It can cause disruption or set up login CSRF/account confusion in certain flows.

Controls:
- Use POST or an appropriate state-changing method; never use GET to revoke.
- Validate a CSRF token bound to the session or transaction.
- Validate `Origin`/`Referer` per policy.
- Configure appropriate `SameSite` settings without relying on them as the sole layer.
- Avoid logout URLs carrying secret tokens vulnerable to log/referrer leakage.
- For logout all devices, require confirmation or step-up if defined by policy.

Logout CSRF rarely compromises an account directly, yet it remains a side-effecting action. The endpoint must be well-defined and auditable.

## 7. Idempotency: Logout May Be Called Repeatedly

Browsers may retry on timeout, users may click twice, or a logout event may be redelivered. Logout should be **idempotent**: repeated calls must not corrupt state or trigger unintended side effects.

Examples:
- Session is ACTIVE → transition to REVOKED.
- Session is already REVOKED → return an equivalent signed-out result.
- Session does not exist → do not create a new session; return a neutral public message.
- Logout event already processed → do not run side effects a second time.

Idempotency does not mean skipping verification. For SLO, issuer, signature, audience, session mapping, and replay policy must still be verified before applying the event. Only after verification should duplicates be handled idempotently.

### Responses Must Not Leak Session Existence

To the client, the same "signed out" result can be returned whether the session was already revoked or did not exist, avoiding leaking valid session IDs. Internal audits can still distinguish reason codes.

## 8. Timeouts and Ambiguous Outcomes

A logout request can time out on the client while the server already committed the revocation. Or the server can time out calling the session store without knowing if the operation committed.

This is an **ambiguous outcome**: the client does not know whether the operation succeeded.

Handling strategies:
- Design revocation to be idempotent.
- Retry with the same session reference or operation ID per policy.
- When the server can inspect state, re-check the session.
- Never create a new session during a logout retry.
- Never report "revoked on all devices" when only knowing the local cookie was cleared.
- Persist operation/audit references for reconciliation across multi-service workflows.

If the client times out after the server revoked, a retry can return "signed out." If the server had not revoked yet, the retry performs the revocation. If the session store is unavailable and state cannot be determined, the UI must report an unconfirmed status while optionally deleting local cookies as a browser-side risk reduction. However, deleting local cookies must never be described as server-side revocation.

## 9. Handling Session Store and Database Failures

The session store is the authoritative state source or a cache layer with consistency guarantees. If the store is unavailable, the server cannot assume the session was revoked.

Principles:
- If the database/session store supports transactions, update revocation state inside a transaction.
- With caches, write revocation to the durable source first or use mechanisms ensuring no active cache overrides revoked state.
- Never fail open by bypassing session status checks when the store errors.
- Return a temporary error and ask for retry where appropriate.
- For sensitive actions, reject sessions when state cannot be verified per policy.
- Monitor latency, errors, replication lag, and cache invalidation failures.

A design may use an account-level session version or revocation epoch. When incremented, every session with an older version is rejected when verifiers check the current version. This mechanism is effective for logout all devices, provided cache freshness is controlled.

## 10. Logout Across Multiple Instances and Regions

In scaled-out systems, a logout request may hit instance A while the next request hits instance B. If each instance keeps a local session cache and invalidation fails to propagate in time, B may keep accepting the session.

Options:
- Shared session store with appropriate consistency.
- Pub/sub invalidation paired with short TTLs and an authoritative state source.
- Session version/account epoch checked per policy.
- Routing by session key, while still handling failover and state loss.
- Checking revocation near commit time for sensitive actions.

Never treat eventual cache invalidation as instantaneous revocation. Define an SLA: for example, once the server confirms logout, all instances must reject the session on the next request or within a published, risk-accepted window.

~~~mermaid
flowchart LR
    B["Browser"] --> A["Instance A"]
    B --> C["Instance B"]
    A --> DB["Authoritative session store"]
    C --> DB
    A --> E["Revocation event"]
    E --> C
    DB --> C
    C --> X["Reject old session"]
~~~

If a region is partitioned from the authoritative store, policy must determine whether to fail closed or enter a bounded degraded mode. For sensitive data and side-effecting actions, do not keep accepting sessions merely because that region missed a revoke event.

## 11. Access Tokens and Refresh Tokens After Logout

Local sessions and OAuth tokens can have different lifecycles.

- Deleting a session cookie does not automatically revoke issued Access Tokens.
- JWT Access Tokens can still be accepted by APIs until expiration unless APIs check revocation/introspection or another mechanism.
- Active Refresh Tokens can still mint new Access Tokens.
- Systems with token family rotation and reuse detection must revoke the relevant token family on logout.
- IdP-issued tokens may lie outside the RP's direct management control.

On logout:
1. Identify which tokens were issued by which application/authorization server.
2. Revoke the Refresh Token or token family per supported API/protocol.
3. Delete tokens from client/backend storage.
4. APIs/resource servers enforce expiry, introspection, denylist, or version policies.
5. Never send Refresh Tokens to resource server endpoints.
6. Never claim access tokens are immediately invalidated if the architecture relies solely on TTLs.

### Short-Lived Access Tokens

Short TTLs shrink the window for stolen tokens, but do not replace revocation when urgent logout is needed. For sensitive APIs, consider introspection or session/account version checks. The choice must balance latency, availability, and revocation requirements.

## 12. OIDC Logout and Single Logout Failures

OIDC supports RP-Initiated Logout, Front-Channel Logout, and Back-Channel Logout depending on OP/RP capabilities. Local logout at the RP must still execute independently.

### RP-Initiated Logout

The RP can direct the browser to the OP's `end_session_endpoint` per metadata/configuration with appropriate parameters such as `id_token_hint`, `post_logout_redirect_uri`, and `state`. A redirect or completion page from the OP does not by itself prove every other RP revoked its session.

### Front-Channel Logout

The OP uses the browser to notify RPs. This depends on the browser, cookie policies, iframes/navigation, and third-party context restrictions. An offline RP or a browser blocking requests may miss the event.

### Back-Channel Logout

The OP sends a Logout Token directly to the RP's backend endpoint. The RP must verify signature, issuer, audience, timestamps, logout event claim, `jti`, and `sid`/`sub` per specification, then map to the exact local sessions to revoke. Never trust a POST to the endpoint merely because it came from an internal network or contains a subject in the payload.

### When the IdP Is Unavailable

If a user requests local logout, the RP must still revoke the local session and delete cookies even if the OP does not respond. It can display "You have signed out of this application; your session at the identity provider may remain active" when scope clarity is needed. Never let an external SLO timeout keep the local session active.

## 13. SAML Single Logout and Correlation Errors

SAML SLO uses `LogoutRequest`/`LogoutResponse` to coordinate logout between the IdP and Service Providers. During processing, the SP must verify:
- Signature per trust configuration.
- Issuer and destination.
- `NameID` and `SessionIndex` per session mapping.
- `InResponseTo`/correlation if applicable.
- Expiration and replay.
- State of the session being revoked.

Common errors:
- SP deletes local session first, yet IdP never receives the response.
- Valid `LogoutRequest`, yet SP no longer has the session mapping.
- Forged request revokes another user's session.
- Multiple `SessionIndex` values are incompletely mapped.
- One SP is offline, leaving SLO only partially completed.

Local logout should still finish at the SP. For SLO, track each participant's status, use bounded timeouts/retries, and never declare full system logout when only partial completion occurred.

## 14. Logout All Devices

Logout all devices is usually a request to revoke every session and token of an account. Implementations can:
- Enumerate and revoke individual session records.
- Increment the account session version/revocation epoch.
- Revoke all Refresh Token families.
- Emit events to services holding caches.
- Invalidate API sessions/tokens per policy.

A database transaction can update the account epoch and create an outbox event. Services consuming the event invalidate caches and update state. If event delivery fails, consumers must retry with dead-lettering/alerts; verifiers must still have a way to check the authoritative version.

Do not revoke only the sessions shown on a "My Devices" page if refresh tokens, API keys, or other service sessions exist outside that list. Clearly define which credential types "all devices" covers.

## 15. Race Conditions with In-Flight Requests

A request might validate a session at T1, the user logs out at T2, and the request commits a side effect at T3. Checking the session only at the start of a request does not necessarily stop an already-authenticated request.

For sensitive actions:
- Check session/account state near the commit point.
- Use transactions or version checks to detect concurrent revocation.
- Explicitly define whether requests accepted prior to logout are allowed to finish.
- Do not promise that logout cancels every task already started.
- For long-running tasks, check cancellation/revocation signals at checkpoints.
- Audit timestamps for authentication, authorization, revocation, and commit.

~~~text
T1: Request A checks session S1 = ACTIVE
T2: User logs out, server marks S1 = REVOKED
T3: Request A attempts to commit fund transfer

If policy requires:
  recheck version/session status before commit
  -> detects S1 is REVOKED
  -> abort transaction

If request already committed before T2:
  logout cannot reverse completed side effects
~~~

Logout blocks new requests and can block uncommitted requests per policy; it does not automatically undo completed transactions.

## 16. Browser Cache, Multiple Tabs, and Back Navigation

After logout, a user might press Back and see previously loaded content. That may be content from browser memory/cache rather than proof the server accepted the old session.

Controls:
- Responses containing sensitive data can use appropriate `Cache-Control`, such as `no-store` per threat model.
- Frontends check session state when restoring pages from the back-forward cache if appropriate.
- Multiple tabs receive logout events to update the UI.
- Every API request must still be verified by the server.
- Never treat hiding UI elements or redirecting as revocation.
- Clear sensitive data in client state on logout.

Even if the browser displays an old page, new API calls must still reject the revoked session. Cache control reduces lingering sensitive displays, but does not replace server-side session invalidation.

## 17. Mobile Apps, Offline Mode, and Lost Devices

Mobile apps may store Refresh Tokens in secure storage and Access Tokens in memory or appropriate storage. On logout:
- Call the revocation endpoint when online.
- Delete local tokens and local app state.
- Revoke server-side tokens/sessions.
- Handle ambiguous outcomes via retries/idempotency.
- Never keep refresh tokens in unprotected backups.
- When a device is lost, provide logout/revocation from another device.

If the app is offline, it can delete local credentials immediately while unable to prove the server received the revocation. The UI must distinguish local cleanup from pending server revocation. When back online, the app can send the revocation request using an operation reference; the server processes it idempotently.

For lost devices, users need a way to revoke sessions/tokens from account recovery or another security page. Never require holding the lost device to sign that device out.

## 18. UX and Messaging When Logout Is Incomplete

Messages should accurately reflect scope and status.

| Status | Appropriate Message / Behavior |
| --- | --- |
| Local session revoked, cookie deleted | "You have signed out of this application." |
| Local revoke succeeded, IdP logout timed out | "You have signed out of this application; your session at the identity provider may still be active." |
| Browser cleared cookie, server revoke unconfirmed | Do not claim logout finished; inform status is unconfirmed and guide retry/support options. |
| Logout all devices processing | Show pending state; do not say all devices are revoked yet. |
| Some RPs missed SLO | Explicitly state federated logout is incomplete if UI promises that scope. |
| Session already revoked previously | Can return idempotent success. |

Do not expose detailed technical errors like database names, session IDs, or tokens. Internal telemetry logs reason codes for operations teams to act on.

## 19. Auditing and Monitoring Logout

Auditing must distinguish the request, the local revocation outcome, and federation/token revocation outcomes.

Fields may include:
- Internal account ID.
- Session reference (not the raw session ID).
- Logout scope (`local`/`current`/`all`/`federated`).
- Request/correlation/operation ID.
- Request receipt timestamp and revocation commit timestamp.
- Actor and initiating channel.
- Session store/token service results.
- IdP/RP participants and SLO statuses.
- Failure reason, retry count, and completion timestamp.
- Version/account epoch if used.

Never log raw cookies, session IDs, authorization codes, ID Tokens, Access Tokens, Refresh Tokens, or logout tokens. Protect audit logs with access control, retention, and integrity controls.

Metrics:
- Local logout success/failure rate.
- Latency from request to revocation commit.
- Count of sessions still active post-logout.
- Cache invalidation lag.
- Token revocation failures.
- SLO completion by IdP/RP.
- Retry, timeout, and dead-letter counts.
- Requests rejected due to revoked sessions.
- Account/session version mismatches.

## 20. Local Logout Pseudocode

Illustrative Java example:

~~~java
LogoutResult logout(
        HttpRequest request,
        AuthenticatedSession session) {

    csrfVerifier.requireValid(request, session);

    // Revoke at the authoritative state source.
    RevocationResult revoked = sessionStore.revokeOnce(
        session.id(),
        session.accountId(),
        clock.instant());

    // App-managed tokens are handled separately.
    tokenRevocationService.revokeLinkedRefreshTokens(
        session.accountId(),
        session.tokenFamilyReferences());

    // Cookie is cleared with exact scope in the response.
    audit.recordLogout(
        session.accountId(),
        session.auditReference(),
        LogoutScope.LOCAL,
        revoked.status());

    return LogoutResult.localRevoked();
}
~~~

This is pseudocode. Production must define:
- Transaction boundaries between the session store and token service.
- Behavior when one service succeeds while the other times out.
- Retries/idempotency for each operation.
- Never logging raw sessions/tokens.
- Whether to delete cookies even if a secondary step like IdP logout fails.
- Returning "local revoked" only when the session store has confirmed or equivalent authoritative proof exists.

### Partial Failure

If session revocation succeeds while refresh token revocation fails, the local browser session may have ended while tokens remain valid. The system must record pending token revocation, run bounded retries, and alert; APIs must enforce TTL/introspection/revocation policies to limit access. The UI must state only the completed scope.

## 21. State Machine for a Logout Workflow

A workflow can be modeled as:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> LOCAL_REVOKED: session revoke committed
    REQUESTED --> LOCAL_FAILED: store unavailable / error
    LOCAL_FAILED --> RETRY_PENDING: retry scheduled
    RETRY_PENDING --> LOCAL_REVOKED: retry succeeds
    RETRY_PENDING --> LOCAL_FAILED: retry exhausted
    LOCAL_REVOKED --> COOKIE_CLEARED: response sent
    COOKIE_CLEARED --> TOKEN_REVOCATION_PENDING: token work remains
    COOKIE_CLEARED --> LOCAL_COMPLETE: no linked token work
    TOKEN_REVOCATION_PENDING --> LOCAL_COMPLETE: token revoke succeeds
    TOKEN_REVOCATION_PENDING --> PARTIAL_COMPLETE: retry exhausted
    LOCAL_COMPLETE --> FEDERATION_PENDING: SLO requested
    FEDERATION_PENDING --> GLOBAL_COMPLETE: all required participants complete
    FEDERATION_PENDING --> PARTIAL_COMPLETE: participant timeout/failure
    PARTIAL_COMPLETE --> [*]
    GLOBAL_COMPLETE --> [*]
    LOCAL_COMPLETE --> [*]
    LOCAL_FAILED --> [*]
~~~

State names are illustrative; the system must clearly define "complete" against the user's requested scope. Never collapse local completion and global SLO completion into a single boolean.

## 22. Common Implementation Mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Only clearing client cookies | Copied cookies still accepted by server | Revoke session server-side. |
| Calling logout via GET | CSRF or crawlers trigger side effects | Use POST and CSRF protection. |
| Reporting success before revoke commits | User misinterprets security state | Confirm only the scope completed by server. |
| Revoking on one instance while cache stays active elsewhere | Session continues to be accepted | Shared store, invalidation, and freshness SLA. |
| Not revoking Refresh Tokens | Client obtains new Access Tokens post-logout | Revoke token family and check API policies. |
| Waiting for IdP logout before revoking local session | IdP outage keeps local session active | Revoke local first/independently of SLO. |
| Not verifying Logout Token/Request | Forged logout causes DoS or wrong revocation | Verify issuer, signature, audience, event, and mapping. |
| Retries trigger extra side effects | Inconsistent repeated revokes/events | Idempotent operations and operation IDs. |
| Ignoring in-flight requests | Side effects commit post-logout | Recheck state/version near commit. |
| Deleting cookie with wrong `Path`/`Domain` | Browser keeps sending cookie | Use exact cookie scope. |
| Ignoring back-forward cache | Old data stays visible post-logout | Cache policies and client state cleanup. |
| Logout all devices clears only current browser | Sessions/tokens on other devices keep working | Account epoch and revoke all tokens/sessions. |
| No auditing of partial failures | Unknown which participants failed to log out | Track every step and participant. |

## 23. Testing Logout Failures

| Test Case | Expected Result |
| --- | --- |
| Normal local logout | Server revokes session and browser receives cookie expiry. |
| Cookie stolen prior to logout | Requests with old cookie rejected after revoke commit. |
| Browser clears cookie while server revoke fails | Do not declare server logout complete; retry/alert per policy. |
| Session already revoked before logout request | Return idempotent outcome, no state errors. |
| Logout request missing CSRF token | Rejected. |
| Logout endpoint called via GET | Does not perform revocation. |
| Cookie with different `Path`/`Domain` | Test confirms old cookie is not sent; deletion uses exact scope. |
| Session store times out before commit | Do not fail open; unconfirmed status. |
| Timeout after revoke committed | Retry returns already-revoked state. |
| Instance A revokes, instance B gets next request | B rejects session within SLA. |
| Cache invalidation event lost | Authoritative source/version still prevents accepting old session. |
| Refresh token revocation fails | Record partial failure, retry; API has bounded TTL/revocation. |
| IdP unavailable | Local logout still completes; SLO reports partial/pending. |
| OIDC logout token wrong signature/audience | Does not revoke session. |
| Valid OIDC logout token repeated | Handled idempotently. |
| SAML `LogoutRequest` wrong issuer/`SessionIndex` | Rejected. |
| One SLO RP times out | Reports partial completion, retries per policy. |
| Logout all devices | All in-scope sessions/tokens revoked. |
| Two concurrent logout requests | Only one state transition; both receive consistent outcomes. |
| Business request in flight during logout | Applies recheck-at-commit policy. |
| Sensitive page opened via Back after logout | API calls fail; cached data handled per policy. |
| Mobile app offline logout | Local secrets deleted; server revocation marked pending if unsent. |
| Account deprovisioned | Sessions/tokens revoked within SLA and all instances reject. |
| Audit/log review | No raw sessions, cookies, tokens, or logout tokens. |

### Failure Injection Testing

In test environments, simulate:
- database/session store timeouts;
- dropped cache pub/sub messages;
- token revocation endpoint returning 5xx;
- unresponsive IdP;
- an offline RP;
- browser closing the tab immediately after sending logout;
- response lost after server commit;
- business request committing concurrently with revocation.

Verify both stored state and subsequent request behavior. A 200 status code is not enough to prove sessions/tokens are invalidated across every component.

## 24. Scenario Exercise

An enterprise application has three API instances and uses Redis caches for sessions. When a user logs out, instance A deletes the cookie and deletes the key in local Redis. Instance B retains the session in an in-memory cache for 60 minutes. Refresh Tokens are stored on the backend and are not revoked. The IdP is under maintenance, causing SLO to time out. The UI still displays "Signed out from all devices."

**Analysis Tasks:**

1. Which states were actually revoked?
2. Why are cookie deletion and local cache clearing insufficient?
3. How can instance B continue accepting the session?
4. What risk does the active Refresh Token introduce?
5. How should the IdP outage affect local logout?
6. How would you redesign logout all devices using session version/account epoch?
7. How should the UI and audits describe the partial failure?

**Analysis Guidance:** Local logout must commit revocation to an authoritative state source, and every instance must check appropriate state/version. Cookies are just cleanup. Refresh Token families must be revoked or bounded by TTL/introspection; failures must be recorded pending and retried. An IdP outage must not keep local sessions active; only SLO remains pending. The UI must not claim all devices are logged out while B or tokens remain valid. Use an account epoch, shared state, outbox/retries, and test requests against every instance.

## 25. Review Checklist

- [ ] Scopes for local/current device/all devices/IdP/SLO are clearly defined.
- [ ] Local logout revokes the server-side session; does not only delete cookies.
- [ ] Logout endpoint has CSRF protection and does not use GET for side effects.
- [ ] Cookies are deleted with exact name, `Path`, `Domain`, and attributes.
- [ ] Revoke operations are idempotent and handle ambiguous timeouts.
- [ ] Server does not fail open when the session store is unavailable.
- [ ] Every instance/region rejects revoked sessions within SLA.
- [ ] Refresh Tokens/token families are handled explicitly; Access Token TTL/revocation limits are properly understood.
- [ ] OIDC/SAML logout messages are verified and mapped to exact sessions.
- [ ] IdP/SLO failures do not block local logout completion.
- [ ] Logout all devices handles sessions, tokens, and caches across the entire scope.
- [ ] In-flight requests have clear race/commit policies.
- [ ] Browser caches/multiple tabs/mobile offline are handled.
- [ ] UX distinguishes local complete, partial complete, and global SLO complete.
- [ ] Audits record each step, participant, retry, and reason code.
- [ ] Logs contain no cookies, session IDs, authorization codes, or tokens.
- [ ] Failure-injection tests exist for stores, caches, token services, IdPs, and downstream RPs.

## 26. Key Takeaways

**Sign-out is truly effective only when the server rejects old session credentials within the committed scope.** Deleting cookies cleans up the browser but does not revoke stolen copies; local sessions, refresh tokens, caches, IdP sessions, and RP sessions each have separate lifecycles. Logout designs require server-side revocation, idempotency, partial failure handling, consistent state propagation, and accurate messaging of completed scope.

During reviews, ask: **At which source was the session revoked? If the response timed out, did the server commit or not? Can another instance still accept the old cookie? Can the Refresh Token still mint new tokens? If the IdP is offline, does local logout still finish? Are users accurately informed about partial failures and logout all devices?**
