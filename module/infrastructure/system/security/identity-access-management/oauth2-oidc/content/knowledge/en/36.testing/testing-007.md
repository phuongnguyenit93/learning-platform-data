# Concurrent Login Across Multiple Tabs and Devices

A user may open the same application across multiple tabs, windows, or devices. Each tab can initiate its own login flow; one device can refresh tokens while another remains active; a user can log out in one place while requests are in flight elsewhere. If an application shares authentication state without managing transactions and session lifecycles cleanly, concurrent actions can cause account mix-ups, lost refresh tokens, inconsistent logouts, or data access after permissions were revoked.

Multi-tab and multi-device testing must verify three things: every authorization transaction is bound to the right tab/client/session; operations sharing credentials like refresh tokens are safely synchronized; and logout/revocation propagates within the right scope across tabs, devices, and APIs. Tests must cover both normal event ordering and late callbacks, retries, dropped connections, and concurrent requests.

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, this lesson guides testing concurrent login across multiple tabs and devices, including per-transaction state/nonce/PKCE, callback races, refresh token rotation, account switching, logout propagation, per-device revocation, and building reproducible concurrency tests. The content applies to web, mobile, APIs, and service-to-service; it does not depend on Java, Spring, or Spring Security.

## Concurrent States That Can Occur

A browser can have multiple tabs sharing an application's session cookie. Tabs share cookies by domain/path, yet each tab can have independent navigation flows, memory, and UI state. When a native app is installed across multiple devices, each installation can maintain its own sessions and grants.

| Scenario | Risk to Test |
|---|---|
| Tab A and Tab B both initiate sign-in | `state`, `nonce`, or PKCE verifier of one transaction overwrites the other |
| Tab B's callback arrives before Tab A's | Callback is matched to the wrong transaction or principal |
| User clicks callback/refresh twice | Authorization code or refresh token is reused |
| Two tabs refresh simultaneously | Refresh token rotation races; one tab sends an old token after the other rotated it |
| One tab switches accounts | Another tab keeps displaying or sending requests under the old principal |
| One tab logs out | Another tab retains tokens/caches or continues making requests |
| Device A is revoked | Device B gets logged out unintentionally or keeps using a revoked grant |
| Access token expires mid-request | Multiple requests simultaneously trigger refresh |
| Network drops after token endpoint processes refresh | Client does not know whether the old token was consumed or the response was lost |
| Tenant context changes | Requests or caches from the previous tenant are used in the new tenant |

You cannot test a single successful login in one browser tab and conclude session management is safe. Critical bugs often surface only when two state-mutating operations happen nearly simultaneously.

## State Model to Test

Before writing tests, identify entities with independent lifecycles:

- **Authorization transaction:** one navigation to the OP, binding state, nonce, PKCE verifier, issuer, client, and redirect URI.
- **Application session:** the app/BFF session, usually identified by a cookie or session handle.
- **OIDC subject:** verified authenticated identity, identified by verified issuer and `sub`.
- **OAuth grant:** permissions granted by the user/client for a resource or set of scopes.
- **Refresh token family:** chain of replacement tokens when the provider uses rotation; management depends on the provider.
- **Device session:** session or grant tied to a single sign-in/device if supported by the architecture.
- **Local tab state:** UI state, in-flight requests, and a tab's local token cache.

These entities are not synonymous. One user can have multiple authorization transactions, multiple application sessions, multiple grants, and multiple device sessions. A single tab should not be treated as a separate identity; multiple tabs may share one application session while still needing independent transaction state.

## Every Authorization Transaction Must Have Its Own State

When multiple tabs start the Authorization Code Flow close together, each transaction needs its own random `state`. For OIDC, `nonce` must also bind to the right transaction. PKCE generates a separate `code_verifier` and matching `code_challenge` for each authorization attempt.

Do not store a single session variable like `current_state` or `current_code_verifier` and overwrite it whenever a new tab opens. If Tab A creates transaction A and Tab B creates transaction B, A's state must remain intact when B begins.

A server-side transaction store model can be represented as:

~~~text
pending_transactions:
  state-A:
    issuer: issuer-prod
    client_id: web-client
    nonce: nonce-A
    code_verifier: verifier-A
    redirect_uri: callback
    created_at: ...
    status: pending
  state-B:
    issuer: issuer-prod
    client_id: web-client
    nonce: nonce-B
    code_verifier: verifier-B
    redirect_uri: callback
    created_at: ...
    status: pending
~~~

This is a conceptual model; verifiers and nonces must be stored appropriately for the client type and protected. Records need expiration, single-use status, and binding to the proper client/session/browser transaction.

When a callback arrives:

1. Extract `state` from the authorization response.
2. Locate the matching pending transaction.
3. Verify the transaction is unexpired and unconsumed.
4. Verify the issuer/authorization response matches the initiated transaction.
5. Exchange the code using that specific transaction's `code_verifier`.
6. Verify the ID token, including issuer, audience, signature, expiration, and nonce per OIDC.
7. Mark the transaction completed atomically; repeated callbacks must be rejected.

If callback A arrives after callback B, it must still retrieve A's verifier/nonce. Never look up "the most recent transaction" to process an older callback.

## Testing Out-of-Order and Repeated Callbacks

A test suite should create two independent authorization transactions and control callback ordering:

| Step | Tab A | Tab B | Assertions |
|---|---|---|---|
| 1 | Start login A | — | Save state-A, nonce-A, verifier-A |
| 2 | — | Start login B | Save state-B, nonce-B, verifier-B |
| 3 | — | Receive callback B | Use transaction B and complete B |
| 4 | Receive callback A | — | Use transaction A, do not pick up B's state |
| 5 | Resend callback A | — | Rejected because state/code already consumed |

Key assertions:

- `state-A` and `state-B` do not collide.
- `nonce` and `verifier` are not overwritten.
- Callback A cannot use `verifier-B`.
- Callbacks with nonexistent, expired, or consumed states must be rejected.
- Authorization codes cannot be exchanged successfully a second time.
- Callbacks from another issuer/client must not be processed under the current transaction.
- An error in one tab does not discard the other tab's valid transaction.

If the client uses `sessionStorage`, test opening new tabs, tabs opened via `window.opener`, and browsers duplicating session state in certain scenarios. When using a BFF, test the server-side transaction store when concurrent requests share a session cookie.

## Testing Shared Cookies and Sessions Across Tabs

In a BFF model, multiple tabs typically send the same session cookie. The cookie identifies the application session; state/nonce/PKCE transactions must still be managed independently per authorization attempt.

Test:

- Two tabs share a session cookie and both initiate login.
- A callback in one tab does not alter the pending transaction of the other tab.
- Session ID is rotated upon login or security context changes per policy.
- Logout in one tab invalidates the server-side session.
- Expired or deleted cookies do not cause the backend to keep trusting a revoked session.
- `Secure`, `HttpOnly`, and `SameSite` cookie attributes work properly with the chosen callback flow.
- CSRF protection remains effective on state-changing endpoints.

Do not confuse browsers sharing cookies with tabs sharing all JavaScript memory. Cookies are sent across tabs within scope; access tokens held in one tab's memory typically do not automatically appear in another tab's memory.

If multiple tabs share a server-side session, switching accounts or tenants must update the security context atomically. In-flight requests must be checked so stale results from the old principal are not written into the new session.

## Testing Refresh Token Rotation Across Multiple Tabs

Refresh token rotation introduces a specific race condition. Suppose Tab A and Tab B both hold refresh token R1:

1. Tab A sends R1 to the token endpoint.
2. The authorization server accepts R1, invalidates R1, and returns R2.
3. Tab B still sends R1 because it has not learned Tab A refreshed.
4. If the provider detects reuse, it may revoke the token family or grant per policy.

As a result, the user can be logged out even though one tab just refreshed successfully. That is why refreshes must be synchronized across tabs if they share a refresh token.

### Synchronization Models

Prefer a BFF architecture when suitable: the backend holds the refresh token and executes a single refresh per session/grant; tabs simply call the backend. The backend needs locking or single-flight coordination per grant so two concurrent requests never refresh the same token.

For public clients running directly in the browser, if a refresh token is shared across tabs, an inter-tab coordination mechanism is required. The Web Locks API or an atomic lock in IndexedDB can ensure only one tab refreshes at a time. `BroadcastChannel` can broadcast status messages such as "token updated" or "re-login required," but should never broadcast access tokens or refresh tokens in messages.

`localStorage` events or `BroadcastChannel` are notification mechanisms only; by themselves they are not reliable distributed locks. If building a custom lease/lock, handle crashed tabs, timeouts, returning stale lock holders, and atomic token updates. Prevent two tabs from both thinking they are the leader.

### Serialized Refresh Workflow

1. Tab checks whether the access token has sufficient remaining lifetime.
2. If refresh is needed, the tab acquires the lock for the grant/session.
3. After acquiring the lock, re-read token state because another tab may have just refreshed.
4. If the token was already updated, do not call the token endpoint again.
5. Otherwise, send the current refresh token.
6. Upon receiving a successful response, persist the replacement tokens atomically before releasing the lock.
7. Notify other tabs that state changed; omit credentials from the notification.
8. If refresh fails due to expired/revoked/reused grant, mark the session as needing reauthentication per policy.
9. Release the lock on all paths, including exceptions or timeouts.

Example notification without credentials:

~~~json
{
  "type": "auth_state_changed",
  "reason": "token_refreshed",
  "session_version": 18
}
~~~

Tabs receiving the notification must read the updated state from protected storage or call the backend. Never trust the broadcast message itself as authorization proof.

## Testing Refresh Races and Lost Responses

Do not test only two simultaneous refresh requests. Test these sequences:

| Scenario | Expected Result |
|---|---|
| Two tabs simultaneously detect an expired access token | Only one refresh request is sent for the same refresh token family |
| Tab B waits for lock while Tab A succeeds | Tab B reads the new token and does not send the old one |
| Tab A crashes before persisting the new token | System detects uncertain state; other tabs do not blindly send the old token |
| Token endpoint rotated token but response was lost | Client handles uncertain state per policy/provider; does not retry old token infinitely |
| Two refresh requests run due to lock expiration | Race/reuse is detected; stale response does not overwrite newer tokens |
| Stale tab wakes up after sleep | Cannot use a refresh token that has already been replaced |
| Refresh token is revoked | All tabs sharing the session/grant transition to login-required per policy |
| Refresh response arrives late after logout | New tokens are never written to a logged-out session |

Lost responses are critical: the server may have consumed the old refresh token while the client never received the new one. No single retry strategy applies across all providers. Design must account for the authorization server's rotation/reuse-detection behavior; in some cases, requiring re-login is safer than retrying the old token.

## Preventing Stale Responses from Overwriting New State

Another race occurs when an operation starts in an old session but finishes after the user switches accounts or logs out.

Example:

1. Tab A starts a refresh or API call as principal P1.
2. User switches to principal P2 or logs out.
3. Session/token caches are cleared and new state is created.
4. Response from the old request arrives late.
5. Old callback writes P1's tokens or data into P2's state.

Use a session generation/version or transaction epoch:

- Increment the version on every login, logout, account switch, or security context change.
- Record the version when each request begins.
- Apply responses only if the current version still matches.
- Abort in-flight requests where possible; the backend must still verify session and permissions upon processing.
- Never allow stale refresh responses to update the token store of a superseded session.

The version detects stale responses; it is not a credential. The server remains authoritative for session state.

## Testing Multi-Tab Concurrent Logout

Logout spans multiple layers: ending the application session, revoking tokens/grants, and ending the SSO session at the OP. Not every product performs all layers in one action, so tests must specify exact requirements.

### Logout in One Tab

When a user logs out in Tab A:

- Backend invalidates the server-side session within the intended scope.
- Session cookies are cleared or expired.
- Tab B receives a session-ended signal and clears local state/caches.
- New requests from Tab B are rejected.
- In-flight requests must not complete sensitive operations if the session was revoked prior to final authorization.
- Late-arriving refresh responses must not restore the session.

`BroadcastChannel` or storage events can notify other tabs to update UI. Messages should contain only event type and session version—never tokens, cookies, or PII. If a tab is frozen or misses the message, the backend must still reject requests against the invalidated session.

### RP Logout, OP Logout, and Token Revocation

Distinguish:

- **Local/RP session logout:** ends the session in the current application.
- **OP/SSO logout:** asks the OpenID Provider to end the SSO login session per protocol and provider capability.
- **Token/grant revocation:** revokes the refresh token or grant at the authorization server; self-contained access tokens may stay valid until `exp` unless the resource server checks online state.

If implementing OIDC logout notifications such as front-channel or back-channel logout, test that sessions are identified accurately via `sid`/`sub` and issuer, logout tokens are verified per spec, and only the targeted sessions are invalidated. Do not let a logout event for one client or session accidentally terminate all of a user's sessions unless policy requires it.

## Testing Multiple Devices

A user may be signed in across phone, tablet, and desktop. Each login or device should typically manage its own grant/session so one device can be revoked without disrupting others.

| Scenario | Expected Result |
|---|---|
| Same account signs in on Device A and Device B | Two device sessions are tracked distinctly per system model |
| Refresh on A | Does not break B's refresh token/session when grants are separate |
| Logout A | A ends; B continues working if policy allows |
| Revoke Device A from account management page | A's grant/session is revoked; B stays active |
| Sign out of all devices | All sessions/grants within the selected scope are invalidated |
| Account locked | Sensitive requests across all devices are denied per policy |
| Device A lost | A's grant/session can be revoked remotely without physical access to the device |
| Device A uses old token after revocation | Resource server blocks per introspection, denylist, session state, or designed TTL |

Never share a single refresh token across multiple devices if per-device revocation is required. If a provider issues one shared grant across client sessions, understand its revocation scope; if per-device revocation is needed, the architecture requires separately manageable grants/token families or session handles.

A device label such as "An's iPhone" is for management and display only. It is not cryptographic proof that requests originate from that device. Sessions can bind to key thumbprints or certificates if using sender-constrained tokens, while still verifying bindings and handling compromised devices.

## Testing Account and Tenant Switching Across Tabs

Switching accounts or tenants alters the security context. With multiple tabs, avoid scenarios where Tab A displays the old principal while the shared cookie already switched to the new principal, causing A's requests to execute under the wrong account.

Required tests:

- Tab A and B are open as principal P1; Tab A switches to P2.
- Tab B sends a request after the session switched; the server must enforce clear designed behavior: either reflect the new session or prompt UI refresh/re-auth, never mixing P1 and P2 data.
- Late responses from P1 must not be written to P2's cache.
- Switching Tenant A to Tenant B; old requests from Tenant A must not execute under Tenant B's context.
- Pending callback from P1 arriving after account switch; must not unintentionally log P1 back in.
- Every callback transaction must bind to the exact issuer, client, and session.

For applications requiring independent accounts per tab, design explicit session isolation, such as separate browser profiles or session namespaces. Cookies on the same domain are generally shared across tabs; never assume each tab gets its own cookies automatically.

## Comprehensive Test Matrix

| Group | Key Test Case | Security Assertion |
|---|---|---|
| Authorization transaction | Two tabs start login together, callbacks arrive out of order | State/nonce/verifier never mixed |
| Callback replay | Resend callback or authorization code | Transaction/code used at most once |
| Browser session | Multiple tabs share cookie | Session context consistent; no transaction overwrites |
| Refresh rotation | Multiple tabs refresh concurrently | No stale refresh token resent due to race |
| Refresh timeout | Lost or late response | No restoration of old token/session |
| Logout | Logout in one tab | Other tabs cannot continue using revoked session |
| OP logout | SSO/front-channel/back-channel logout | Only scoped sessions/issuers/clients affected |
| Multi-device | Two devices on same account | Sessions/grants have distinct management scopes |
| Device revocation | Revoke one device | Other devices unaffected beyond policy |
| Account switch | P1 switches to P2 | P1 tokens/caches/responses never leak to P2 |
| Tenant switch | Tenant A switches to B | No cross-tenant access and no applying A's permissions to B |
| Security logging | Race/replay/refresh errors | No tokens, cookies, or verifiers in logs |

## Building Reproducible Concurrency Tests

Race conditions are hard to reproduce using sleeps or random runs. Control timing deterministically with barriers, latches, controllable promises, or test hooks:

1. Prepare a mock OP/token endpoint or controlled sandbox environment.
2. Create two distinct transactions/sessions and test tokens.
3. Place a barrier so both tabs pause right before refresh or callback.
4. Release the barrier in the target order to force deterministic races.
5. Record request IDs, event ordering, synthetic token family references, and outcomes.
6. Assert token endpoint call counts, transaction states, and session versions.
7. Repeat across varying callback orders, timeouts, logouts, and retries.

Never use fixed sleeps as the sole synchronization mechanism; that makes tests hardware-dependent and flaky. To simulate network latency, use a fake clock or controllable network stub.

Pseudocode test scenario example:

~~~text
given:
  session S with refresh token R1
  tabA and tabB share session S
  token endpoint rotates R1 to R2

when:
  tabA and tabB both detect expired access token
  release both refresh attempts at the same barrier

then:
  exactly one request consumes R1
  R2 is stored atomically
  the waiting tab reads the current token state
  no request reuses R1
  no credential is broadcast or logged
~~~

This pseudocode describes assertions, not a required API or library.

## Safe Testing and Test Data

Use only test-environment accounts, clients, issuers, and tokens. Never use production refresh tokens to trigger races or test replay. The test suite should:

- Use synthetic user data and test tenants.
- Be able to reset sessions/grants between runs.
- Use dedicated test keys never trusted in production.
- Redact tokens, cookies, authorization codes, verifiers, and assertions in logs.
- Exclude tokens from test reports, screenshots, and CI artifacts.
- Restrict test account permissions and revoke them afterward.
- Include checks confirming test fixtures contain no real credentials.

When testing logout/revocation, use test tokens with short TTLs and minimal permissions. Never let race tests revoke real grants or lock out real accounts.

## Example: Web Portal Open in Multiple Tabs

A user opens the Portal in two tabs. Both tabs share the same BFF session cookie:

1. Tab A begins OIDC login and creates transaction A.
2. Tab B begins login when the user reopens the portal; the backend creates a separate transaction B.
3. Callback B returns first and completes transaction B.
4. Callback A returns later; the backend looks up transaction A and verifies A's nonce/verifier.
5. The access token expires; both tabs call APIs near-simultaneously.
6. The BFF performs only one refresh for the grant/session; the other request waits or uses the new access token.
7. The user logs out in Tab A; the BFF invalidates the session and clears the cookie.
8. Tab B receives the session-ended notification; even if it missed the message, subsequent requests are rejected by the backend.
9. Late-arriving refresh responses must not recreate the session.

Testing must prove callbacks do not mix, two tabs do not cause refresh replay, and logout takes effect on the backend even while Tab B remains open.

## Example: User Signed In on Phone and Desktop

A user signs into the same account on phone A and desktop B. Each sign-in has its own device session/grant:

1. A and B receive distinct tokens per client/session and policy.
2. A refreshes its token; B's state remains unchanged.
3. The user opens the device management page on B and revokes A.
4. The authorization server revokes A's grant/refresh token.
5. The backend updates session A's state; APIs reject new requests from A per the designed revocation mechanism.
6. B keeps working unless policy mandates logging out all sessions.
7. If the user selects sign out of all devices, both A and B are invalidated.

Tests must distinguish revoking one device from revoking all sessions. Never let an action labeled "sign out this device" accidentally revoke all grants on the account.

## Common Mistakes

- Using a single shared `state`, `nonce`, or PKCE verifier across all tabs.
- Storing a single pending transaction and overwriting it when a new tab starts login.
- Processing callbacks with the latest transaction instead of the matching `state`.
- Failing to mark callbacks/codes consumed atomically.
- Letting two tabs concurrently refresh a rotated refresh token.
- Using `BroadcastChannel` to broadcast access tokens or refresh tokens.
- Treating `localStorage` events as a reliable distributed lock.
- Retrying an old refresh token after a response may have been lost.
- Allowing late-arriving refresh responses to restore a session after logout.
- Clearing only browser cookies without invalidating server-side sessions.
- Assuming RP logout automatically logs out the OP and revokes all tokens.
- Sharing one refresh token across multiple devices when per-device revocation is needed.
- Revoking a device without checking grant/token family scope.
- Failing to prevent an old principal's responses/caches from overwriting new account state.
- Using fixed sleeps instead of barriers, making concurrency tests unstable.
- Running replay/rotation tests with production credentials.

## Testing Checklist

- [ ] Every authorization transaction has its own `state`, `nonce`, and PKCE verifier.
- [ ] Pending transactions are keyed by `state` and have a TTL.
- [ ] Out-of-order callbacks still resolve the right transaction.
- [ ] Repeated callbacks, invalid/expired states, and already used codes are rejected.
- [ ] Multiple tabs sharing cookies do not mix transactions or principals.
- [ ] Session IDs/security contexts rotate upon login or account switch per policy.
- [ ] Refresh token rotation is serialized across tabs sharing a grant.
- [ ] Waiting tabs re-read token state after acquiring the lock.
- [ ] Stale refresh responses do not overwrite new tokens or restore logged-out sessions.
- [ ] Timeouts after the token endpoint consumes a refresh token are handled per provider policy.
- [ ] Logout in one tab invalidates the backend session and updates other tabs.
- [ ] Front-channel/back-channel logout affects only scoped sessions.
- [ ] Each device has a distinct session/grant when independent revocation is required.
- [ ] Single-device revocation and all-session revocation are tested separately.
- [ ] Account switches/tenant switches do not mix stale caches, tokens, or responses.
- [ ] Concurrency tests use barriers/fake clocks rather than random sleeps.
- [ ] Logs/test reports contain no tokens, cookies, codes, verifiers, or private keys.
- [ ] All tests use test-environment credentials and synthetic data.

## Self-Check

1. Why does each tab need its own authorization transaction even when tabs share a session cookie?
2. When callback A arrives after callback B, how should `state` and the PKCE verifier be resolved?
3. What race condition does refresh token rotation create when two tabs share a grant?
4. Why is `BroadcastChannel` suitable for status notifications but unsafe for sending tokens?
5. How should a client handle the case where the token endpoint rotated a refresh token but the response was lost?
6. Why must a late-arriving refresh response never update a session after logout?
7. How do RP logout, OP logout, and token revocation differ?
8. Why should device sessions/grants be separated if per-device revocation is needed?
9. During an account switch, how do you prevent responses or caches from the old principal from leaking into the new principal?
10. How do you build stable concurrency tests without relying on fixed sleeps?

Learners master this topic when they can design multi-tab and multi-device test suites, catch callback/refresh/logout races, verify session and revocation scopes, and prove stale state cannot overwrite or remain accessible after a user switches accounts, tenants, or devices.
