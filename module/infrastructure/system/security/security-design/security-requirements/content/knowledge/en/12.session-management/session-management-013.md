# Session rotation after login

## 1. What security change must post-login rotation produce?

**Session rotation after login** is replacing the session identifier or access credential at the moment of transitioning from pre-login state to authenticated state. In web applications using server-side sessions, the typical behavior is that the server issues a new session ID and resets the session cookie after successfully verifying the user.

The goal is not merely making the cookie look different. Whoever holds the pre-login session ID must not use that ID to enjoy the identity, authentication level, or privileges granted after login.

Example:

```text
Before login:
    cookie APPSESSION=S0
    unauthenticated session, holding only language and anonymous cart

After successful login:
    cookie APPSESSION=S1
    session bound to verified identity

Requirement:
    S1 differs from S0, is server-generated and unpredictable;
    S0 is no longer an access credential for the authenticated session;
    no automatic mapping allows a holder of S0 to obtain S1 or S1's privileges.
```

If the server simply attaches `userId` to session `S0` without changing access bindings, a party who already knew `S0` beforehand can use the post-login session. This is session fixation risk. Rotation also separates pre- and post-authentication trust contexts cleanly, though it does not replace cookie protection, CSRF defense, authorization, or incident revocation.

In security requirements specifications, fully describe the **transition point, ID generation source, carried-over state, validity of the old ID, and outcome if the transition fails**. Writing only “regenerate session after login” is insufficient to design or accept a multi-flow, multi-node system.

## 2. Distinguishing rotation from easily confused operations

| Operation | What changes? | Sufficient to prove secure post-login rotation? |
| --- | --- | --- |
| Resend cookie with same value | May change expiry or cookie attributes | No, the old ID remains in use |
| Change session ID | Replaces session lookup/access credential | Insufficient if the old ID still leads to new privileges |
| Create new session record | Replaces state storage location | Insufficient if the old session still has an auth context or aliases to the new session |
| Delete cookie in browser | Removes one client-side copy | Does not invalidate ID copies on other clients |
| Refresh access token | Issues subsequent token per token model | Must verify privileges, session binding, and prior token validity |
| Rotate CSRF token | Replaces anti-forgery proof per design | Does not replace session rotation |
| Change password | Replaces user’s long-term credential | Does not automatically prove old session IDs lost validity |

A system may keep a **logical session management ID** for audit tracking or concurrent slot counting while rotating the **session ID used as a bearer credential**. These two ID types must be distinguished so proper rotation neither accidentally allocates extra concurrent sessions nor breaks administrative history.

Rotation also must not extend the entire session lifecycle unnecessarily. For instance, rotating IDs against fixation or periodically must not automatically nullify idle timeout and absolute timeout. Baseline timestamps for limits must follow the agreed session policy rather than always resetting to when a new ID was created.

## 3. Lock down authentication boundaries and in-scope login paths

### 3.1. When is login considered complete?

An application may require password, MFA, risk checks, and additional approvals. “Password verified successfully” does not always equal “login complete”. The specification must state what authentication level suffices to grant a privileged application session.

Illustrative flow:

```text
ANONYMOUS
    -> PRIMARY_FACTOR_VERIFIED
    -> MFA_PENDING
    -> AUTHENTICATED
```

If intermediate states exist, they may access only functions needed for that step. Protected endpoints must not check merely that `userId` is set and treat MFA as complete. When crossing an assurance-elevation boundary, credentials from the prior step must not automatically become keys to the new level.

Post-login rotation in this article focuses on the transition to `AUTHENTICATED`. Systems may also require rotation at boundaries such as MFA completion or step-up; those boundaries must be listed separately so IDs issued at intermediate steps are not missed.

### 3.2. Do not test only the main login form

Scope must cover every path that actually creates an authenticated application session, such as:

- Username/password forms.
- Federated/SSO login callbacks.
- Supported magic-link or passwordless login flows.
- Auto-login from a long-lived credential if the app supports that feature.
- Account recovery flows capable of issuing a login session.
- Switching accounts within the same browser.

These paths need not share the same protocol, yet must achieve the same postconditions for the local session. An Identity Provider authenticating a user does not prove the application rotated the local ID or disabled access via the pre-authentication ID.

Do not exclude a recovery or callback path merely because it does not invoke the form-login handler. Code organization does not alter the trust boundaries security requirements must protect.

## 4. Requirement-sound session transition sequence

### 4.1. Separate credential verification from session issuance

A workflow can be divided into steps with clear responsibilities:

1. Validate login transaction, input data, and anti-forgery protection per design.
2. Verify credentials and complete required authentication factors.
3. Produce a trusted server-side authentication result: canonical identity, assurance level, and data needed for authorization decisions.
4. Transition session, generate a new ID, and ensure the old ID cannot reach post-login privileges.
5. Send the new cookie/session credential over the designated channel.
6. Report login completion only once session-issuance conditions succeed per contract.

The authentication result in step 3 is not a client-sent `userId`, `role`, or `mfaComplete` object. It must originate from verification and trusted identity sources of the system.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Authentication component
    participant P as Session system
    participant R as Protected endpoint
    B->>A: Login with pre-auth session S0
    A->>A: Verify all required factors
    A->>P: Transition session with trusted auth result
    P->>P: Issue S1, attach new context, cut access via S0
    P-->>A: Transition succeeded
    A-->>B: Login result and cookie S1
    B->>R: Request using S1
    R-->>B: Result per authenticated user's permissions
    Note over P,R: Requests using S0 receive no S1 privileges
```

### 4.2. Do not save a privileged authentication context onto the old ID first

The following sequence can create a flawed window:

```text
Attach principal and permissions to S0.
Save S0 as a logged-in session.
Only afterward rotate S0 to S1.
```

A parallel request carrying `S0` can slip in between steps and be handled as authenticated. The flaw does not vanish just because the window is short.

Requirements must state that attaching the new authentication context and cutting off use of the old ID form a consistent transition at authorization decision points. In concrete implementations, one may use a platform’s safe ID-change operation or create a new session and invalidate the old one; check the actual contract rather than relying solely on API names.

### 4.3. Postconditions of a successful session transition

A login is complete from a session-management standpoint when:

- The new ID is server-issued using an appropriately unpredictable generator and collides with no other session.
- The new session’s authentication context belongs to the right transaction and verified identity.
- The old ID is rejected by in-scope enforcement points for exercising privileges or retrieving the new session’s context.
- No alias, redirect, or recovery endpoint mints a new session based solely on the old ID.
- Data retained from pre-login passed approved state-transition rules.
- Cookie/token attributes and timeout policies are applied accurately.

Successful login does not automatically require revoking all other sessions of the account. Rotation typically targets the pre-authentication session being transitioned. If policy calls for ending sessions on other devices, that is a separate revocation/concurrent-session requirement to describe explicitly.

## 5. Retain needed data without retaining untrusted state

### 5.1. Allowlist instead of copying everything

An anonymous session may hold data the user wants preserved: language, theme, shopping cart, or in-progress form steps. Preserving experience does not mean copying every session attribute verbatim.

| Pre-login data | Requirement handling |
| --- | --- |
| Locale, UI preferences | Keep only values from a valid set |
| Cart reference | Verify ownership and merge rules before binding to account |
| Form progress | Retain only permitted data; still validate business rules on use |
| Post-login redirect target | Validate per redirect policy; do not use arbitrary URLs verbatim |
| Principal or user ID | Create from authoritative auth result; distrust values in anonymous session |
| Roles, permissions, permitted tenants | Recompute/recheck from trusted authorization sources |
| MFA or step-up status | Create from the corresponding completed auth transaction |
| Session-bound CSRF state | Re-issue/re-bind per design after session transition |

One way to phrase the requirement:

> The system transfers only attributes listed in the session-transition contract. Every attribute must have explicit validation rules and clear ownership origin. Attributes dictating identity or permissions must not be taken from pre-authentication state that clients can influence.

Even when the session store sits on the server, data inside may originate from untrusted input. “Already stored server-side” does not turn an `isAdmin=true` value into a valid authorization decision.

### 5.2. CSRF and auth transactions have separate lifecycles

A new session ID and a CSRF token serve two distinct purposes. If the CSRF token is bound to the old session, specify clearly when it regenerates, how the frontend obtains the new value, and behavior when an old tab sends a pre-login token.

Do not issue a new session ID to someone holding an old ID just so they can fetch a fresh CSRF token. A client already holding a valid new session can obtain new CSRF state through the corresponding protected flow; the old ID must never act as a ticket exchangeable for the new session.

For SSO, transaction-binding values such as `state` or `nonce` must be handled per actual protocol and design. Local rotation does not replace callback checks, and passing callback checks does not replace local rotation.

## 6. Issuing new cookies properly

### 6.1. Replace the right cookie and right scope

A login response can be illustrated as follows; this is not a mandatory config for every application:

```http
HTTP/1.1 200 OK
Set-Cookie: APPSESSION=<new-opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"authenticated":true}
```

`SameSite` value, cookie name, scope, and lifetime must be finalized for actual flows, especially with SSO/callbacks. Do not use one config example to assume compatibility across all apps.

The new cookie must replace the session cookie subsequent requests will send. If the earlier cookie used a different `Path` or `Domain`, setting a same-named cookie under a new scope may leave duplicate-named cookies rather than replacing the old one. Inventory scopes the app actually uses and handle them per contract.

Deleting old cookies when needed must also target the exact relevant name and scope. However, browser-side deletion is only client cleanup; the old ID must still lose access to the authenticated session at enforcement points.

### 6.2. Cookie attributes do not replace invalidating the old ID

`Secure` restricts sending cookies over insecure channels per browser behavior, while `HttpOnly` restricts access via standard JavaScript. `SameSite` limits certain cookie-sending contexts. These attributes protect distinct risk paths, yet do not invalidate an ID already known before login.

If choosing a `__Host-` prefixed cookie, satisfy prefix constraints on supporting browsers: `Secure`, `Path=/`, and no `Domain`. `HttpOnly` remains an attribute to set explicitly per policy. Using the prefix also does not replace server checks that the old ID never leads to new privileges.

### 6.3. Do not leak the new ID via secondary channels

For apps choosing cookies as the session channel, do not also return session IDs in redirect URLs, HTML, analytics data, or a JSON field merely for frontend convenience. Each copy creates another path prone to logging or sharing.

Login responses containing sensitive state must not be cached as shared content across users. Control proxy/cache configs, request/response logs, and monitoring tools so raw cookies or `Set-Cookie` headers are not collected. Test evidence containing real tokens must also be handled as sensitive data.

## 7. Concurrent requests, multiple tabs, and multiple nodes

### 7.1. An old ID must never act as an automatic recovery door

A forwarding mechanism like the following defeats rotation’s purpose:

```text
Receive S0 post-login -> look up table S0:S1 -> return S1 or handle as S1.
```

It grants any party holding `S0` access to the new session. To support multiple tabs, tabs sharing the new cookie within the same browser profile will adopt it per browser behavior; stale in-flight requests may be asked to retry or start an appropriate flow. Never keep new privileges active for the old ID just so every stale request succeeds.

If multiple cookie-setting responses arrive out of order, the browser might retain an invalidated value. Designs must control where cookies are issued, detect requests bearing stale state, and provide safe recovery. Never fix UX glitches by re-enabling the authentication context under the old ID.

### 7.2. Two competing login completions

Two requests might concurrently complete the same login transaction due to double-clicks, timeouts, or retries. If each independently rotates the session, they can spawn multiple sessions, overwrite cookies, or inadvertently restore terminated state.

Requirements need a policy for duplicate/conflicting transactions:

- Bind the transition outcome to the authentication transaction and matching principal.
- Permit only valid outcomes per the agreed session-issuance model.
- Do not let an arbitrary retry key fetch someone else’s credentials.
- Conflict-losing outcomes must never leave the old ID privileged or write back stale state.

Not every app must return the exact same credential on retry. It may require safely restarting login. What must be guaranteed is that retries create no bypass around authentication boundaries or violate concurrent-session policies.

### 7.3. Session stores and caches must enforce postconditions together

If node A switched to `S1` while node B still accepts `S0` with the new principal, rotation fails requirements. Specify the authoritative source, commit point, and cache/replica behavior upon receiving an old ID.

For login boundaries, there should be no grace period where the pre-auth ID uses post-auth privileges. If the architecture cannot guarantee this, change the implementation or respecify system capabilities; one cannot simply compare cookies on node A and declare the whole flow safe.

Locks in a single process’s memory do not protect transactions across multiple nodes. Concrete mechanisms may rely on atomic operations, versioning, or suitable session-store coordination. The property to prove is the observable outcome at authorization decision points, not merely the name of the mechanism used.

### 7.4. Login racing with logout or account-wide revocation

While login is finishing, logout, credential change, or session revocation may occur. If a stale auth result still gets persisted after revocation, it can recreate access privileges against policy.

The system must specify effective ordering and which state/version must be checked when committing a session transition. For example, if policy requires a revocation command to block pending old login transactions, session issuance must recognize that condition. Do not assume an earlier credential check remains sufficient to grant a session later.

## 8. Handling failures without falling back to an elevated old ID

| Failure scenario | Security outcome to preserve |
| --- | --- |
| Authentication failed or MFA incomplete | No full-privilege session; pre-login state must not be elevated |
| Failed to create new ID/record | Never report login complete with old session exercising new privileges |
| Cannot guarantee cutting old ID’s privileges | Do not commit transition success until postconditions are guaranteed |
| Error writing authentication context | Do not issue a session with incomplete context or wrong principal |
| Response carrying new cookie lost | Never restore privileges under old ID; allow safe recovery/re-login flow |
| Stale request arrives after transition | Do not update-revive old ID or copy privileges from new session |
| Store/cache fails to supply trusted state | Apply agreed failure behavior; never silently skip rotation controls |

Separate the event “credentials verified” from “application session issued successfully”. If audits log login success immediately after password check while session transition fails, operational logs misrepresent what the client actually received.

A newly created session not yet used by the client must be cleaned up per lifecycle policy. Recovery must also account for session slots and retries so network glitches do not generate floods of orphaned sessions. Maintaining access via the old ID is not needed to solve this.

## 9. Expressing the contract in pseudocode

The example below shows ordering and constraints. It is not a framework API, not executed code, and cannot replace verifying real session-store contracts.

```text
finishLogin(authenticationTransaction, oldSessionId):
    authentication = verifyRequiredAuthentication(authenticationTransaction)
    require authentication complete and from trusted transaction

    atomically with respect to session authorization:
        require transaction still valid and not revoked/conflicting
        oldState = read permitted pre-authentication state
        carriedState = validateAllowlistedState(oldState, authentication.subject)
        newSessionId = generateUnpredictableUniqueId()

        create new session with:
            principal from authentication
            assurance from authentication
            permissions from trusted authorization source
            validated carriedState
            lifetimes per policy, without arbitrarily resetting all timestamps

        prevent oldSessionId from accessing new session context/privileges
        create no alias allowing oldSessionId exchange for newSessionId
        record transition outcome of the transaction

    send newSessionId via designated session channel
    log audit without raw session ID
    return login-complete result
```

If no prior anonymous session existed, the system must still create a new session from the trusted auth result; never adopt a client-chosen ID as the authenticated session ID. If a framework preserves attributes during ID change, the application must still satisfy carried-state validation requirements.

## 10. Requirement set and acceptance evidence

| ID | Requirement | Evidence to collect |
| --- | --- | --- |
| LR-01 | Every in-scope local post-login session-issuance path traverses a secure transition boundary | Inventory of flows/endpoints and verification results per flow, including callbacks |
| LR-02 | Post-login ID is server-generated, differs from pre-login ID, and is never adopted verbatim from clients | Compare IDs in tests; send client-chosen IDs; review suitable ID generation mechanism |
| LR-03 | Pre-login ID cannot perform privileged requests or obtain post-login session context/ID | Two independent clients, one keeping old ID and retrying post-login |
| LR-04 | Never report login complete until transition guarantees postconditions | Simulate session creation, context save, and invalidation errors; grant no privileges under old ID |
| LR-05 | Carried-over state belongs to allowlist; principal/permission/MFA data come from trusted sources | Inject pre-login attributes; outcomes do not affect new session principal or permissions |
| LR-06 | New cookie has right name, scope, and attributes without introducing secondary ID leak paths | Inspect responses, cookie jars, redirects, and logs across in-scope flows |
| LR-07 | Postcondition that old ID lost privileges holds across all nodes/caches serving protected endpoints | Replay old ID across enforcement points after transition completes |
| LR-08 | Duplicate/concurrent requests do not revive old sessions or grant wrong-transaction context | Multi-request races, cross-node retries, and out-of-order responses |
| LR-09 | Rotation obeys logical-session, quota, and timeout policies | Do not inflate slots or reset absolute deadlines against policy merely due to ID change |
| LR-10 | Audits distinguish credential verification from successful session issuance and log no raw session credentials | Sample events show outcome, transition type, and correlation ID with no raw tokens/cookies |

The requirement “old ID loses privileges” must be checked once transition has completed per contract. Do not test only a convenient node or one lucky request missing cache. If describing in-flight requests, state the decision point and which tasks must re-check; never use “immediately” to mask unspecified semantics.

## 11. Actionable acceptance scenarios

### 11.1. Two clients holding separate pre- and post-login IDs

Use two independent cookie jars in an authorized test environment:

```text
1. Client A starts a valid anonymous session and keeps a copy of S0.
2. Under test setup, client B uses S0 to initiate login.
3. B completes all required auth factors; receives S1.
4. Confirm S1 differs from S0.
5. B uses S1 to access resources with proper permissions.
6. A continues using S0 to call the same resources.
7. A receives no data, performs no privileged actions,
   obtains no S1, and is not transitioned into the authenticated session.
```

This tests the session-transition boundary when the pre-login ID is known. Setting an ID under test control does not prove an ID-seeding vector exists in production; that belongs to threat modeling and separate attack-surface testing.

Do not use two tabs sharing one cookie jar as sole proof: the new cookie may update across both tabs automatically, causing the test client to accidentally send `S1` when intending to test `S0`.

### 11.2. Multi-step login case

```gherkin
Feature: Post-login session inherits no privileges from prior-step ID

  Scenario: Completing MFA and transitioning to full-privilege session
    Given a login transaction has completed only the first authentication factor
    And a test client holds the ID of the state before MFA completion
    When the user completes MFA and the system issues the authenticated session
    Then the new session has an authentication context matching verified results
    And the prior-step ID cannot exercise full privileges of the new session
    And client-set MFA attributes do not dictate the outcome
```

This scenario must be adapted to the application’s actual states rather than assuming every system has the same number of rotations. What must be proven is that lower-assurance credentials retain no higher-assurance access privileges.

### 11.3. Valuable boundary cases

- No pre-login anonymous session: server still issues a fresh ID.
- Client-chosen or non-existent ID: never accepted verbatim as the authenticated ID.
- Failed login: old ID holds no complete authentication context.
- Anonymous state containing fake `role=admin`, tenant, or MFA flag: never inherited as privileges.
- Valid shopping cart and locale: preserved per rules without copying the whole session indiscriminately.
- Two requests completing the same transaction across two nodes: no context overwrite or old-ID restoration.
- Login callback, main login, and access recovery: all satisfy agreed local postconditions.
- Old request running concurrently with login: gains no privileges just because a session object updated.
- New cookie response lost or arriving after an older response: safe recovery without re-enabling old ID.
- Logout/revocation racing with login commit: obeys policy effective ordering.

HTTP status codes are only part of the evidence. The old ID may receive `401`, a login redirect, or be treated as sessionless depending on contract. What must be verified is no data leaks, no privileged action occurs, and no path exists to fetch the new session with the old ID.

The scenarios above are acceptance criteria for the designed system; they are not product test results already executed while authoring this lesson.

## 12. Audit and common specification mistakes

A session transition event can log login type, outcome, authentication level, and a non-credential correlation ID. Example:

```json
{
  "eventType": "session.login_rotation",
  "loginFlow": "primary_login_with_mfa",
  "outcome": "SUCCESS",
  "principalRef": "account-734",
  "authenticationLevel": "mfa_complete",
  "oldCredentialAccess": "NO_AUTHENTICATED_ACCESS",
  "correlationId": "login-flow-c93a"
}
```

Log values are merely system-recorded descriptions, not a substitute for evidence that requests with the old ID were rejected. Audits and user-identifying data must be protected under appropriate access/retention scopes.

Common specification pitfalls:

- **Requiring only that the cookie changes value:** misses aliases, caches, and old-ID validity.
- **Rotating the ID after already saving privileges into the old session:** creates an unintended privilege-escalation window.
- **Keeping the old ID usable for a few seconds to support multiple tabs:** lets the old-ID holder share new privileges.
- **Copying all session attributes:** carries untrusted state into authenticated context.
- **Testing only the login form:** misses callbacks or secondary session-issuance paths.
- **Resetting all timeouts upon ID change:** turns rotation into out-of-policy session extension.
- **Logging raw pre/post IDs:** creates a new credential source for anyone with log read access.
- **Assuming calling a framework API is sufficient proof:** ignores configs, custom handlers, and real app store/cache behavior.

## 13. Self-check questions

1. At which step does the system define login complete, and which flows can create an authenticated local session?
2. What guarantees that requests holding the pre-login ID gain no new privileges, even during transition?
3. Which attributes transfer, who validates them, and which auth data must be recreated from trusted sources?
4. Does the new cookie properly replace the old cookie by scope? Do any responses or side channels re-emit the old ID?
5. How are multiple nodes, duplicate requests, lost responses, and racing logouts handled?
6. Does rotation increase logical session count or reset timeouts against policy?
7. Does acceptance evidence use two independent clients and verify real access control with the old ID?

Post-login session rotation meets its objective when the authenticated session receives fresh access credentials, a trusted authentication context, and a clean boundary from pre-login state. Requirements must describe both success and failure paths so the old ID never becomes a backdoor to new privileges.
