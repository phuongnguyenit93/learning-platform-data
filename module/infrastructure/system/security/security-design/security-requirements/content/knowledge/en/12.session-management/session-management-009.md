# Logout and session invalidation

## 1. Logout must invalidate the session, not just change the UI

The user clicks “Log out”, the UI returns to the login page, and the cookie disappears. Those signs do not prove the session has ended. If a copy of the old session ID is still accepted by APIs, whoever holds that copy can keep using the session.

In security requirements design, distinguish two actions:

- **Logout** is the process initiated by a user or authorized principal to terminate a login scope.
- **Session invalidation** is the system making session state or credentials no longer accepted to authenticate, continue, or renew that session.

Logout typically encompasses server-side invalidation and client-side state cleanup. Invalidation can also arise from expiration, account lock, policy changes, administrative termination, or risk detection.

The security objective can be written as an invariant:

> After the effective termination time, no identifier or renewal credential within the terminated session’s scope may produce a new access decision based on that session, even if sent again from another client.

OWASP requires invalidating the session at least server-side upon logout; its guidance also covers session IDs belonging to the same logical session, including IDs generated through ID rotations. See [OWASP Session Management — Logout Button](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#logout-button).

## 2. Define scope before writing requirements

“Log out” has multiple meanings. Without naming scope explicitly, frontend, backend, and identity systems may perform different actions while all reporting success.

| Scope | What must be terminated | What must not be assumed automatically |
|---|---|---|
| Current application session | Active logical session and related credentials per policy | Independently logged-in devices are also logged out |
| A selected session | A session from the list the actor is authorized to manage | Caller may terminate any session ID they happen to know |
| All account sessions in the app | Sessions belonging to the specified account, app, and tenant | Sessions across all external applications also end |
| All devices in managed scope | Sessions and auto-login paths of those devices | All device-trust mechanisms are revoked if policy has not specified them |
| Federated identity logout | Sessions at the app and identity provider per protocol, config, and policy | A single redirect guarantees every other app has ended its session |

A single logical session may have multiple identifiers due to rotation or temporary compatibility mechanisms. Logging out the current session should not delete only the exact ID present on that request while missing other IDs representing the same session.

Browser tabs typically share cookies within the same scope. Logging out a cookie-based session can affect those tabs simultaneously. That is a consequence of sharing a session, distinct from logging out a device holding an independently authenticated session.

### Examples of clearly scoped requirements

> The “Log out on this device” button must terminate the current application session and all refresh or auto-recovery credentials belonging to that session. Independently authenticated sessions on other devices are not terminated by this operation.

> The “Log out all my sessions” function must terminate all existing sessions of the account in the current application and tenant at the specified revocation timestamp. New sessions created by valid authentication after that timestamp follow new-login policy.

These two requirements are not synonymous. The UI must express the difference clearly so users understand the effect of their choice.

## 3. Inventory all state capable of sustaining login

An application session may be sustained across multiple components:

```text
Browser or client application
    ├── session cookie or bearer token
    ├── remember-me credential
    └── UI state, already-loaded data

Application server
    ├── session record and revocation state
    ├── per-node authentication cache
    └── connections or jobs bound to the session

Identity system / authorization server
    ├── refresh tokens and token relationships
    ├── SSO session
    └── grant state per protocol in use
```

Not every architecture contains all components above. Inventory what actually exists and specify which components fall within logout scope.

### 3.1. Client-side session ID

Deleting cookies or tokens from the client reduces the chance of continued session use on that client. However, previously stolen copies do not disappear on their own. The server must be able to verify that the session has been terminated.

Conversely, invalidating server-side while leaving sensitive data visible on screen can leak information on shared machines. Session security and protection of displayed data require handling on both sides.

### 3.2. Session auto-recovery credentials

If only the session ID is deleted while a valid remember-me credential remains, the application may silently log back in on the very next request. A “logged out” message then fails user expectations.

Requirements must specify whether logout revokes remember-me credentials for the current session or device. For logging out all sessions, evaluate every auto-recovery path within the promised scope.

A “trust this device to reduce authentication steps” credential may serve a different purpose from remember-me. Do not treat the two as one object if the design separates them. Events such as suspected device loss may require revoking both under a dedicated policy.

### 3.3. Access tokens and refresh tokens

Refresh tokens allow obtaining new tokens under the protocol in use. Already-issued access tokens may continue to be accepted by resource servers if resource servers check only signatures and expiration.

Therefore, “revoking the refresh token” does not prove “all associated access tokens are rejected immediately”. The specification must define token relationships, cascading revocation, and how resource servers learn of revocation decisions.

RFC 7009 defines OAuth token revocation and allows policies affecting related tokens or grants; do not assume all implementations share identical propagation behavior. See [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html#section-2).

## 4. State model and termination invariants

A simple model for server-side stateful sessions:

```mermaid
stateDiagram-v2
    [*] --> Active: Authenticate and issue session
    Active --> Active: Valid activity or ID rotation
    Active --> Revoked: Logout or revocation
    Active --> Expired: Expired per policy
    Revoked --> [*]
    Expired --> [*]
```

In this model, `Revoked` and `Expired` are terminal states of the logical session. A fresh authentication creates a new session; old requests must not move a terminated session back to `Active`.

Invariants to specify include:

1. A terminated session must not be used to authenticate new requests after the effective timestamp.
2. No old ID, rotated ID, or renewal credential in the same scope may restore a terminated session.
3. A session-save operation started before logout must not write active state back after logout.
4. Logout retries must not bring the session back to active or widen the scope of impact.
5. Terminating one session must not alter another session’s principal or cross tenant boundaries.

These are system properties to maintain. Choosing record deletion, status flags, tombstones, or version increments is an implementation choice; each must satisfy the same specified invariants.

### How long to retain revocation evidence?

If using a denylist or tombstone to recognize revoked tokens, do not purge this data while old tokens can still be accepted along any execution path. Retention duration must consider token lifetime, allowed clock skew, and configured stale-acceptance windows.

Data cleanup must be distinct from restoring privileges. Purging a revocation record is safe only once all corresponding old credentials can no longer be valid by design.

## 5. Defining completion time and revocation latency

“Immediate logout” is not a clear enough requirement for architectures with multiple nodes and caches.

At minimum, define these milestones:

```text
T_request   : system receives a valid logout request
T0          : revocation decision is committed at the authoritative source
T_effective : deadline by which all enforcement points in scope must reject
T_complete  : point at which the system is permitted to report logout complete
```

### 5.1. Example timing contract

Suppose an application picks an illustrative limit `delta = 5 seconds`:

> After the logout decision is committed at `T0`, all new authentication decisions at in-scope APIs and nodes must reject credentials of the terminated session no later than `T0 + 5 seconds`. During decision propagation, status returned to the client must distinguish request received from completed if full-scope effect is not yet guaranteed.

The five-second figure is an example choice, not a universal threshold. A system with stricter needs may require every decision started after commit to reject, necessitating different state checks and caching strategies.

If the system promises “logout complete” means invalidated across the entire scope, return completion only after a mechanism guarantees that condition. Mechanisms may rely on enforcement-point acknowledgments or designed consistency guarantees and time bounds. Merely emitting an event and assuming every place received it is insufficient.

### 5.2. Account for caches and replicas

A node might cache `session=active` for 60 seconds. If the system promises rejection within five seconds without an early cache-invalidation mechanism, the two design decisions conflict.

Check all of:

- In-process caches and shared caches.
- Replicas with lag and different deployment regions.
- Gateways caching authentication results.
- Resource servers verifying tokens without calling the state source.
- Fallback paths when the revocation source is unreachable.

TTL is only one component of the latency budget. Event emission time must not be used in place of when services actually stop accepting credentials.

## 6. Opaque sessions and self-contained tokens require different mechanisms

| Architecture | How invalidation is represented | What must be proven |
|---|---|---|
| Opaque ID looking up session store | Delete or update session state via consistent operation | Caches and replicas do not keep granting privileges past the limit |
| Self-contained token with state check | Check denylist, session status, or revoked version | All resource servers perform the check and obey staleness policy |
| Self-contained token checked offline only | Wait for expiry or change verification mechanism | Cannot promise instant single-token revocation solely by deleting client data |
| Refresh token with short-lived access token | Revoke renewal path and handle issued tokens per policy | Remaining access token acceptance window is explicitly stated and approved |

A valid signature only proves the token was issued with the checked key and algorithm, not that the session is still permitted to exist.

Rotating signing keys to log out a single session generally has a much wider blast radius than that session. Do not use this as a default per-session revocation solution without an appropriate key-management and impact design.

If requirements allow tokens to remain accepted until expiry, the UI and specification must state that exact limit. Do not label a mechanism “all access revoked immediately” when it only stops minting new tokens.

## 7. Logout concurrent with refresh and session saves

### 7.1. Races that can resurrect a session

Consider a scenario:

```text
Request R reads session S as Active
Logout L transitions S to Revoked and commits
Request R finishes, saving its stale copy of S with state Active
Tokens of S remain able to access
```

If the storage layer permits unconditional writes of stale copies, invalidation has been reversed. A similar race occurs when refresh checks a token before logout and issues a new credential after logout.

The specification must require check-and-update operations to prevent stale state from overwriting terminal state. Options like version checks, transactions, locks, or conditional writes must be evaluated at the exact storage boundary.

### 7.2. Rotation must not escape logout scope

Suppose the same logical session has ID A, and after rotation has ID B. During a transition window, both A and B are accepted. If logout blocks only B, a holder of A could still access or obtain ID C.

Therefore, a stable identifier or relationship is needed to recognize credentials belonging to the same logical session. Termination must act on that relationship, not merely one random token string present on the request.

A useful invariant is:

```text
If logicalSession.state is terminal:
    do not authenticate using credentials of that session;
    do not issue credentials continuing that session;
    do not save back an Active copy of that session.
```

This is requirement pseudocode, not standalone runnable implementation code. Actual guarantees depend on how checks and commits coordinate across components.

### 7.3. Late cookies must not restore a session

A refresh response may reach the browser after a logout response and write an old or new cookie back. The UI should handle response ordering to avoid confusing UX, yet the security barrier remains server-side rejection of credentials belonging to terminated sessions.

One cannot rely solely on the final cookie deletion in the browser to resolve all competing request orderings.

## 8. Logging out all sessions and account versions

A design may use `sessionEpoch` or a similar value tied to the account within application and tenant scope:

```text
Current account: epoch = 8
Issued session: accountEpoch = 8

Log out all sessions:
    increment epoch from 8 to 9 at the authoritative source

Verification rule:
    session is valid only if session epoch matches current allowed epoch
```

This is one way to represent bulk revocation, not a replacement for all session checks. Evaluate:

- Do resource servers actually read and enforce the epoch or merely trust an old token claim?
- How often is the epoch cache refreshed?
- Are refresh tokens and remember-me credentials subject to this same binding?
- Could an account sharing a display identifier in another tenant be impacted accidentally?
- How are in-flight logins started before the epoch increment handled?

A login request started before revocation may have read the old epoch. When issuing and committing the session, it must satisfy policies preventing privilege recreation from revoked state. Do not solve this by blindly attaching the new epoch to an old authentication result if policy requires re-authentication after a risk event.

Requirements must state which existing sessions as of what timestamp bulk logout affects, and the conditions for creating new sessions afterward. It is not necessarily an account lock; locking an account is a separate state with different scope and administrative permissions.

## 9. In-flight requests, queues, and long-lived connections

Session revocation does not undo effects that already occurred. Distinguish new access decisions from work admitted before logout.

| Activity type | Question requirements must answer |
|---|---|
| HTTP request past authentication check | Allowed to finish or re-checked before sensitive steps? |
| Job waiting in queue | Must session or permissions be re-checked when execution starts? |
| Long file download | Continue transfer, stop immediately, or stop at next checkpoint? |
| WebSocket or event stream | Upon session invalidation, close connection, stop sending data, and stop accepting commands? |
| Committed transaction | Is there a separate business cancellation or compensation mechanism? |

For example, a data-export request is queued before logout. If policy specifies jobs run only while session and permissions remain valid at execution time, the worker must re-check before exporting. If a job is treated as an independent delegation once admitted, the specification must state that explicitly and control that delegation separately.

One cannot check WebSockets only at handshake and promise logout stops all access over the connection. A mechanism is needed to detect revocation or re-evaluate permissions for actions and data throughout the connection’s lifecycle within chosen limits.

## 10. Client-side handling and residual data

### 10.1. Deleting the right cookie

Example response for a host-only cookie issued with `Path=/`:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

This example applies to a cookie with that exact name and scope. When deleting other cookies, match the corresponding name, domain scope, and path. Never add `Domain` to a `__Host-` prefixed cookie. If the application previously issued multiple cookies across different scopes, handle every cookie actually within logout scope.

A deleted cookie is only client-side cleanup. The server must still reject the old value if resent manually.

### 10.2. UI data and caches

After logout, the application must clear state holding user info from UI memory and managed client storage per design. On shared machines, account for hitting Back, opening another tab, restoring pages, or switching accounts.

A `Cache-Control: no-store` policy on sensitive responses helps limit storage in HTTP caches, yet is not a guarantee of retracting all data copies. See [OWASP — Web Content Caching and Clear-Site-Data](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#web-content-caching-and-clear-site-data).

If using `Clear-Site-Data`, evaluate client support and the scope of cleared data carefully; one origin may host multiple app parts. Do not wipe unrelated data merely for co-existing on the browser without an appropriate product decision.

Logout cannot retrieve downloaded files, screenshots, or info the user already copied. Data-protection requirements must distinguish preventing new access from erasing copies beyond application control.

### 10.3. Closing browsers or uninstalling apps is not a revocation protocol

Tab-close events may never fire, browsers may restore sessions, and native apps can be killed abruptly by the OS. Do not rely on a client callback to perform mandatory revocation.

Server-side timeouts and administrative events must still operate when clients go offline or fail to send logout. Even if a user clears app data on a device, that does not prove token copies elsewhere lost validity.

## 11. Protecting the logout operation itself

### 11.1. Right principal and right scope

Endpoints terminating a chosen session must verify the caller has permission to manage that session in the relevant tenant. Knowing a `sessionId` does not grant permission to terminate someone else’s session.

For administrative actions, record the acting principal, affected principal, scope, reason, and outcome. Do not accept a client-sent `userId` and revoke all sessions without authorization checks.

### 11.2. CSRF and post-logout navigation

For cookie-based application logout endpoints, design state-changing operations with appropriate anti-forgery protection, such as using POST and checking CSRF per the application’s mechanism. Simply switching from GET to POST does not complete CSRF protection.

Federated identity logout flows have protocol-specific rules and redirects; do not replace protocol message validation with a generic HTTP rule.

Post-logout redirect targets must belong to an allowlist or be protocol-bound. Do not accept arbitrary URLs from query parameters and redirect, as that can create open redirects and aid phishing.

### 11.3. Retries and responses

Logout operations should be idempotent in effect: resending a valid request must not revive the session, must not terminate scopes beyond the original request, and must not produce unintended changes.

Requests carrying an already-terminated session can receive a uniform response per design without leaking whether the session ever existed. However, idempotency must not permit bypassing authentication or authorization for actions like logging out all sessions of another account.

RFC 7009 returns HTTP 200 both when a token is successfully revoked and when the submitted token is invalid. That is the semantics of the OAuth revocation endpoint, not independent proof that every federated application ended its session. See [RFC 7009 — Revocation Response](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.2).

## 12. Federated identity logout has multiple independent outcomes

In an SSO application, both the local application session and the identity provider session can exist simultaneously. Ending the local session does not automatically end the identity provider session. If the user returns to the login flow while the identity provider still holds a session, a new application session may be created without re-entering a password.

That does not mean the old session was restored. It may be a fresh login based on a still-valid SSO session. The issue is whether the scope promised to the user aligns with that behavior.

OpenID Connect RP-Initiated Logout defines a mechanism for an application to request the OpenID Provider log the user out; post-logout redirect addresses must be registered per specification rules. See [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

A workflow may need to report independent outcomes:

```text
Current application session: terminated
In-scope renewal credentials: revoked / pending / error
Identity provider session: confirmed ended / unconfirmed
Other federated applications: per scope and protocol capabilities
```

If the identity provider is unreachable, do not revive the local session merely to restore old UX. The system must preserve revocation already achieved, handle remaining gaps, and display accurate limitations.

For logout messages received from external systems, authenticate the source and protocol bindings per the implemented protocol, and accurately map the affected sessions or principals. Never trust a self-declared `userId` or `sessionId` payload and execute revocation.

## 13. When revocation encounters errors

Logout steps can fail individually. Specifications should distinguish at least:

| Condition | Security outcome and response to define |
|---|---|
| Revocation decision not yet committed | Do not claim the server invalidated the session; handle retry and messaging appropriately |
| Committed but propagation to some nodes lags | Maintain staleness bounds, track unconverged parts, and never report completion beyond contract |
| Invalidated server-side but client failed to delete cookie | Old cookie must not regain privileges; continue client cleanup when possible |
| Terminated locally but identity provider logout failed | Keep local session ended and report SSO status accurately as unconfirmed |
| Revocation state source unreachable during request handling | Apply staleness policy and deny sensitive operations when no basis remains to confirm session validity |

If the client deletes local credentials despite failed server revocation to protect the current device, messaging must still reflect the exact limitation. External token copies may remain usable; local cleanup is not proof of successful revocation.

For auditing, it may be necessary to persist a pending event alongside the revocation transaction and forward it to logging via a recoverable mechanism. Do not let a post-commit logging delivery error cause the system to lose all evidence of session termination.

## 14. Verifiable requirements set

The example below assumes an application with opaque sessions, refresh credentials, multiple nodes, and a log-out-all-sessions option. The five-second milestone is purely an illustrative policy of that application.

| ID | Requirement | Acceptance criteria |
|---|---|---|
| LSI-01 | Current-session logout must terminate the logical session and all IDs accepted for that session | Replaying pre- and post-rotation IDs from a separate client fails authentication after effective time |
| LSI-02 | Renewal and remember-me credentials within logout scope must not recreate a terminated session | After logout, refresh calls and auto-login flows using old credentials fail per policy |
| LSI-03 | All nodes and APIs in scope must reject new authentication decisions for the terminated session at most five seconds after `T0` | Measure replays across nodes, replicas, and caches warmed prior to logout |
| LSI-04 | In-flight session-save or refresh requests must not reverse termination state | Control read–logout–write ordering; session does not return active and new tokens from it are rejected |
| LSI-05 | Current-session logout does not affect independently authenticated sessions on other devices, unless published by policy | Test two sessions in parallel and verify exact scope |
| LSI-06 | Log-out-all-sessions must revoke the exact set of sessions as of the specified milestone within the right account, app, and tenant | Test multiple devices, concurrent refreshes, and accounts in other tenants |
| LSI-07 | Only authorized principals may terminate a selected session or all sessions of a target account | Swapping session ID, account ID, and tenant in requests cannot bypass authorization checks |
| LSI-08 | Cookie-based application logout endpoints must defend against forged requests per design | Requests lacking required CSRF evidence cause no unintended termination |
| LSI-09 | Logout responses must clear issued client credentials and wipe sensitive UI state per scope | Check cookie scope, shared tabs, account switching, and page-back paths |
| LSI-10 | Do not report full-scope logout complete when only a request was received or a required system failed | Inject faults into session store, event propagation, and identity provider; responses distinguish states |
| LSI-11 | Long-lived connections and jobs bound to a session must obey specified termination policies | Log out while a WebSocket is open and a job is queued; no actions occur past prohibited points |
| LSI-12 | Retried logout operations must not restore the session or expand revocation scope | Resend on lost response and after the session has been terminated |
| LSI-13 | Audits must trace principal, logical session, scope, reason, timestamp, and outcome without storing raw tokens | Reconcile events against revocation decisions and inspect logs/tracing data |
| LSI-14 | Post-logout redirects may only go to valid targets per application or protocol policy | Out-of-allowlist URLs are rejected, preventing open redirects |

Each requirement must map to responsible components. For instance, LSI-03 does not belong solely to the logout endpoint; it also depends on how every location validates sessions and tolerated data staleness.

## 15. Critical test scenarios

### Scenario A — Replay after cookie deletion

Capture a copy of a test session’s credential before logout. Perform normal logout, then send the old credential from another client unaffected by cookie deletion.

Observe authentication outcomes at all enforcement points in scope. Redirecting to the login page on the original browser is not the only result to verify.

### Scenario B — Refresh crossing logout timing

Pause a refresh after reading the session but before committing the new credential. Execute logout and allow the refresh to proceed. Inspect returned tokens, session records, and API callability using that token.

Valid outcomes must preserve the termination invariant. Do not declare success merely because the logout endpoint returned the expected HTTP status while refresh created a continuation path.

### Scenario C — Cache knowing session prior to revocation

Warm caches on nodes A and B, log out via node A, then replay via node B. Keep probing past the chosen time bound while measuring decision propagation latency.

Testing only on the node handling logout or an uncached node can miss stale-state acceptance paths.

### Scenario D — Log out all sessions during a new login

Create multiple sessions, hold an in-flight login or refresh flow, then execute log-out-all-sessions. Afterward let the in-flight flows finish under varied orderings.

Verify the exact set of revoked sessions and conditions for fresh authentication after the revocation milestone. Do not use a vague criterion like “eventually all devices return to the login page” in place of real permission checks.

### Scenario E — Unresponsive identity provider

Block connectivity to the identity provider in the test environment, run SSO logout, then separately inspect local session status and external logout status.

The revoked local session must not reactivate. The UI must not claim all federated sessions ended if the system neither confirmed nor guaranteed it.

### Scenario F — Residual data and connections

While a page with sensitive data, a second tab, a WebSocket, and a queued job are active, perform logout. Verify halting new requests, halting incoming data, UI state, and job behavior per policy.

These tests verify distinct boundaries. Passing one boundary does not substitute for the remaining boundaries.

Logout is completely specified when it is clear which session ends, which credentials are affected, where and within how long decisions take effect, how competing operations are handled, and what evidence proves old credentials can no longer continue the session. A “logged out” page is merely the visible presentation of that outcome.
