# Impersonation Expiration: Expiring Delegated User Access

## 1. What Does Impersonation Expiration Protect?

In the **Impersonation** chapter, impersonation is a mechanism that allows an authenticated actor to operate within the context of another user according to a granted scope. For example: a support agent views the interface or inspects a customer's shopping cart to resolve an incident.

Impersonation expiration is the termination of permission to use that context when the deadline arrives. It is not merely hiding a notification bar, deleting a cookie, or waiting for a token to disappear from the browser.

After the deadline, the system must prevent:

- Continuing to read the user's data using an expired impersonation session.
- Writing data based on a pre-expiration permission check.
- Refreshing tokens to silently extend permissions.
- Replaying requests or idempotency responses to bypass the access window.
- Keeping WebSockets, background jobs, or data download channels active indefinitely.
- Falling back to the actor's administrative permissions to re-execute the old operation.

This is a business-rule protection concern. The actor may still be validly logged into the support portal, yet permission to act on behalf of a specific subject has ended.

This lesson focuses on the deadline as a server-side authorization condition bound to the exact actor, subject, tenant, parent login session, action, and object.

## 2. Example and Identity Boundaries

Suppose support agent A is permitted to open an impersonation session for customer U to handle case K.

Illustrative policy:

| Component | Rule |
| --- | --- |
| Actor | A, authenticated with their own employee account |
| Subject | U, the user being acted on behalf of |
| Target tenant | The tenant containing U's data, which must be within A's support scope |
| Reason | Case K is valid and permits this type of access |
| Absolute duration | Maximum 10 minutes, further capped by parent conditions |
| Default | Read-only for data permitted by policy |
| Additional write permission | Only when holding a specific scope, e.g., editing a cart still in draft state |
| Prohibited actions in example | Checkout/payment, password change, MFA change, role assignment, issuing long-lived credentials |
| Termination | Expiration, active stop, or revocation all block further use |

The cart-editing scope is an additional permission in the example, not a default permission for every support session.

Three identities or contexts to distinguish:

- **Actor:** A is the person actually performing the action.
- **Subject:** U is the user whose data or business permissions are evaluated.
- **Parent login session:** A's authentication session to which the impersonation session is bound.

Do not use U's real credentials to implement this feature. An impersonation session is not a logged-in customer session and should not generate U's passwords, refresh tokens, or long-lived login rights.

A support agent may belong to a different administrative domain than the target tenant. In that case, the server must verify support scope for the target tenant rather than assuming employee privileges span all tenants.

## 3. Permission Model During Impersonation

A permitted operation must simultaneously satisfy:

~~~text
actor is authenticated and parent session is valid
AND actor still has support permission for this tenant and subject
AND case or authorization basis is still valid
AND impersonation session matches actor, subject, and parent session
AND impersonation session is still active
AND action is within impersonation scope
AND subject is permitted to perform the action on the object
AND business invariants of the operation still hold
~~~

The impersonation scope may be narrower than the subject's permissions. At the same time, the actor's administrative privileges must not be unioned with the subject's permissions to create broader access.

For example:

- If U is not allowed to view another customer's order, A acting on behalf of U is not allowed either.
- If the scope is read-only, a cart update request is still rejected.
- If the cart is locked for checkout, the cart-edit scope does not automatically allow unlocking it.
- Product prices are computed server-side; the actor cannot alter prices via payload just because they are providing support.
- A holding a separate admin role does not mean an impersonation endpoint can bypass the mode's restrictions.

If the product has separate administrative operations, they require separate authorization routes and audit trails. Never silently switch from impersonation to an admin route when a condition fails.

## 4. Business Invariants for Expiration

Core invariants:

1. Each impersonation session is bound to one actor, one subject, one target tenant, and one specific parent login session.
2. Those bindings do not change after issuance.
3. The deadline is computed by the server; clients cannot choose or override it.
4. Duration does not exceed policy caps or applicable parent deadlines.
5. New tokens must not extend an old impersonation session.
6. Expired or revoked sessions must not automatically return to ACTIVE.
7. An ACTIVE status in the DB does not replace time checks.
8. At the exact deadline, the session is expired.
9. Every impactful decision must check time at the appropriate decision point.
10. Retries neither create duplicate effects nor bypass active impersonation session checks.
11. Ending impersonation does not log out or alter U's real login session.
12. Audit logs keep actor A and subject U distinct.

A policy based on decision time may use:

~~~text
started_at <= decision_time < effective_expires_at
~~~

If state is also tracked, the full condition additionally requires an allowed state and all parent conditions remaining valid.

Do not use equality on both sides of the expiration boundary:

~~~text
Still valid: decision_time < effective_expires_at
Expired:     decision_time >= effective_expires_at
~~~

## 5. Computing the Deadline from Parent Constraints

### 5.1. Absolute Deadline at Issuance

For example, the server computes:

~~~text
expires_at = min(
    started_at + policy_max_duration,
    original_actor_session_absolute_expiry,
    support_authorization_expiry,
    case_access_expiry
)
~~~

Include in `min` only deadlines that actually apply. A basis without a fixed deadline still requires revocation status checks and must not remove the impersonation session's duration cap.

Example: A opens a session at 10:00:

| Condition | Deadline |
| --- | --- |
| 10-minute impersonation cap | 10:10 |
| A's parent login session | 10:30 |
| Temporary support authorization | 10:08 |
| Access to case K | 10:20 |

The resulting `expires_at` is 10:08. Do not issue a token allowing delegated operations until 10:10.

At 10:08:00, right on the deadline, the session is already expired.

### 5.2. Parent Conditions Can End Access Earlier

In addition to the deadline fixed at issuance, each use must still evaluate current conditions:

- A is disabled or loses support permissions.
- The parent login session is revoked.
- Access to case K is withdrawn.
- Scope or access conditions are no longer met.
- The subject is disabled under the policy applicable to this feature.

Those conditions can terminate access before `expires_at`.

If the subject is disabled yet support still needs to investigate the record, the product may offer a separate administrative read route. Do not treat that as a reason to continue an impersonation session against policy.

### 5.3. Extending the Parent Login Session Does Not Extend Old Sessions

A new login or extension of the parent session must not automatically raise the `expires_at` issued for impersonation.

The `parent_actor_session_id` binding must remain fixed. Do not automatically rebind an impersonation session to a new parent session when A logs in again.

In particular, distinguish the lifetime of an access token used to call APIs from the absolute lifetime of the parent login session. Rotating access tokens within the same session does not grant extra impersonation time.

## 6. State Machine and Logical Expiration

A lifecycle model:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Granted per policy
    ACTIVE --> ENDED: Actor stops manually
    ACTIVE --> REVOKED: Access revoked
    ACTIVE --> EXPIRED: Deadline reached and marked
~~~

There is no transition from EXPIRED → ACTIVE or REVOKED → ACTIVE. If opening a new session is permitted, it requires a new issuance decision, a new identifier, and fresh authorization checks.

Two concepts to distinguish:

- **Logical expiration:** `decision_time` has reached the deadline; access is no longer usable.
- **Stored EXPIRED status:** The DB or a worker has recorded the terminated state.

A record with `state = ACTIVE` and `expires_at` in the past must still be rejected. A slow worker must never extend access.

Status APIs should compute current validity from authoritative data, not return "active" simply because a cleanup job has not run yet.

If the system marks EXPIRED immediately upon detection, an appropriate commit strategy is needed. Throwing an exception that rolls back the transaction will undo that state update as well. However, even if EXPIRED is not yet persisted, rejection must still rely on the time predicate.

## 7. Check Timing and Clock Source

### 7.1. A Request Arriving Before the Deadline May Still Be Denied

Suppose the deadline is 10:08:00.000:

~~~text
10:07:59.800  Cart update request begins.
10:07:59.850  Request waits for lock on cart.
10:08:00.100  Request acquires locks to decide.
~~~

Under this lesson's policy, the request must be rejected. Time read at the start does not prove permission remains valid after waiting for locks.

An appropriate sequence:

~~~text
authenticate actor
-> enter transaction
-> identify and protect parent conditions
-> lock impersonation session
-> lock target object
-> check current permissions and data
-> obtain decision_time
-> check deadline
-> write changes and audit
-> commit
~~~

If approval conditions or scope can change concurrently, they must also participate in the consistency mechanism. Simply reading inside a transaction does not make those conditions immutable.

### 7.2. Decision and Commit Are Two Distinct Moments

This lesson chooses validity at the decision time after acquiring required locks.

For example, deciding at 10:07:59.999 and committing at 10:08:00.003 can still be valid under that contract. Do not use the HTTP response timestamp in place of `accepted_at` or `decision_time`.

If a product requires data release or real-world side effects to occur strictly before the deadline, additional controls are needed at the exact release or execution point. A pre-commit check alone does not prove a stricter requirement.

### 7.3. Server-Selected Clock

Do not trust `now`, `clientSentAt`, or `expiresAt` in the request. The UI countdown timer is only for user experience.

There should be one authoritative time source in the decision domain, such as the database's real time after acquiring locks. Distinguish expressions returning:

- Transaction start time.
- Statement start time.
- Real wall-clock time at evaluation.

Do not assume a function named "current time" has the desired semantics. The implementation must be verified on the target database engine.

UTC standardizes instant representation but does not synchronize clocks on its own. The system also needs drift monitoring and a response when the time source loses reliability.

Precision when storing, signing tokens, and comparing must also align. Do not truncate `now` to seconds while keeping milliseconds on the deadline, as doing so can introduce a late acceptance window.

## 8. Refresh, Idle Timeout, and Opening New Sessions

### 8.1. Refresh Is Not Extending Impersonation

If there is a dedicated access token for this mode, the token's lifetime must not exceed the session deadline and applicable limits.

When refreshing or re-issuing a token, the server must still check:

- Exact actor, subject, tenant, and parent session.
- Impersonation session is still valid.
- Current support conditions still hold.
- Scope is not expanded.
- Absolute deadline remains unchanged.

Do not do:

~~~text
On every refresh:
    expires_at = now + 10 minutes
~~~

A client could call repeatedly and hold access forever.

An existing refresh token also does not prove permission to refresh remains. In particular, never return U's login refresh token to A for use after support mode ends.

### 8.2. Idle Timeout Is an Additional Cap

If policy specifies a maximum inactivity duration:

~~~text
effective_expires_at = min(
    absolute expires_at,
    last_qualifying_activity_at + idle_timeout,
    applicable current parent deadlines
)
~~~

Updating `last_qualifying_activity_at` must not alter the absolute `expires_at`.

Which activities count must be defined. This example only counts specific server-accepted business operations, excluding:

- Session status polling.
- Token refresh.
- Keep-alive pings.
- Rejected requests.
- Idempotency result replays.

If the client self-reports `lastActivityAt`, a user could extend the session or supply a future timestamp.

Checking the idle deadline and updating activity must be consistent under concurrent requests. An idle-expired session must not be revived simply because a new request arrives and writes `last activity` before the check.

### 8.3. Opening a New Session Is a New Decision

A may be permitted to open a new session after the previous one ends, but permissions, case validity, subject, scope, and issuance limits must be re-verified.

If the product needs to cap total impersonation duration per case or actor, additional quotas or policies are required. A 10-minute cap per session does not prevent opening hundreds of consecutive sessions.

A retry of session creation with the same idempotency key should receive the original creation decision. If that session has already expired, do not silently create a new session with the same key.

Re-logging in, refreshing, opening another tab, or a failed request is not grounds to automatically reopen impersonation.

## 9. Session Data and Transactions Protecting Operations

### 9.1. Delegated Access Record

An `impersonation_session` may contain:

| Field | Role |
| --- | --- |
| `session_id` | Identifier of the impersonation session |
| `actor_id` | The person actually granted access |
| `subject_id` | Target user |
| `target_tenant_id` | Target data scope |
| `parent_actor_session_id` | Parent login session providing the basis |
| `support_authorization_id` | Related support permission or authorization decision |
| `case_id` | Supporting case reference |
| `allowed_actions` | Server-granted scope |
| `started_at`, `expires_at` | Absolute time window |
| `last_qualifying_activity_at` | Activity counted toward idle timeout, if applicable |
| `state`, `row_version` | Lifecycle and write control |
| `ended_at`, `end_reason` | Termination trail |

The session identifier is not a secret sufficient to grant access. Knowing `session_id` still requires proving the right actor, parent session, and current conditions.

Do not allow an API to modify `subject_id` or `parent_actor_session_id` of an ACTIVE session. Switching to another customer must be a new decision with its own authorization, deadline, and audit.

Do not attach the support session to U's real login cookie. Doing so easily causes ending support to mistakenly affect the customer's session.

### 9.2. Consistency Scope

The transaction example below assumes parent session data, support permissions, impersonation session, target object, and idempotency can be protected within the same database or equivalent consistency domain.

An illustrative locking order:

1. Idempotency record.
2. Parent login session and support authority rows requiring checks.
3. Impersonation session.
4. Business object.
5. Quota or aggregate rows, if any.

All stop, revocation, and execution flows must follow a common protocol for shared rows. If policy requires the subject to remain active or the case to still permit access, the data determining those conditions must also be appropriately protected.

If IAM or support permissions reside in another service, do not assume an HTTP check commits atomically with the business DB. Versioning, freshness, and revocation semantics meeting the chosen assurance level must be designed.

### 9.3. Java Pseudocode: Updating Cart Within Granted Scope

This is the case where the session has been granted the additional `UPDATE_CART` scope. It does not apply to read-only sessions.

~~~java
CartUpdateResult updateCart(
        ActorAuthentication actor,
        ImpersonationReference reference,
        CartUpdateCommand cmd) {

    String fingerprint = fingerprint(
        cmd.cartId(), cmd.expectedRevision(), cmd.requestedQuantity()
    );

    return tx.required(connection -> {
        IdempotencyDecision key = idem.acquire(
            connection, actor, reference.sessionId(),
            "UPDATE_CART", cmd.idempotencyKey(), fingerprint
        );

        ImpersonationContext context = security.lockCurrentContext(
            connection, actor, reference
        );

        context.requireBindingsMatch(actor);
        context.requireCurrentParentAndSupportAuthority();
        context.requireActionAllowed("UPDATE_CART");

        Cart cart = carts.lock(
            connection, context.targetTenantId(), cmd.cartId()
        );

        authorization.requireSubjectOwnsCart(context, cart);
        authorization.requireSubjectPermission(context, cart, "UPDATE_CART");

        Instant t = timeSource.nowAfterLocks(connection);
        context.requireLiveAt(t);

        if (key.hasResult()) {
            authorization.requireResultAccess(context, cart, key);
            return key.originalResult();
        }

        cart.requireRevision(cmd.expectedRevision());
        cart.requireDraft();
        long quantity = policy.validateQuantity(cmd.requestedQuantity());
        Money total = pricing.computeServerSide(cart, quantity);

        carts.updateIfCurrent(connection, cart, quantity, total);
        sessions.recordQualifyingActivity(connection, context, t);
        audit.recordImpersonatedChange(connection, context, cart, t);

        CartUpdateResult result = CartUpdateResult.updated(cart.id());
        return idem.complete(connection, key, result);
    });
}
~~~

Accompanying contract:

- This is pseudocode; the APIs are application abstractions.
- All related local changes use the same connection and transaction.
- `tx.required` only returns success outward after commit.
- `lockCurrentContext` re-reads and protects conditions requiring consistency.
- Actor is not taken from the body; subject and tenant come from the verified context.
- `requireLiveAt` verifies state, absolute deadline, idle deadline if applicable, and applicable parent deadlines.
- Time is obtained after waiting for necessary locks, not at transaction initialization.
- `updateIfCurrent` checks revision and updated row count; failure must roll back.
- `recordQualifyingActivity` does not change absolute `expires_at`.
- Replay is only returned after active session and result-read permission checks; it does not refresh the idle timeout.
- Price is computed server-side, never accepting client-modified prices.
- Do not call slow network services while holding locks.

The example chooses to reject with an error if the session is no longer valid, without requiring writing EXPIRED in that transaction. Stored state can be cleaned up later; the time predicate must still block immediately.

### 9.4. Do Not Cache a One-Time Allow into Permanent Permission

Middleware can check early to reject bad requests, but a valid result at the start does not replace final verification at the protected operation.

Do not pass `authorized = true` down to a queue and use it minutes later. A context snapshot can aid audit logging, but is not on its own a fresh execution authorization after the deadline.

In Java, avoid mutating a shared `Authentication` object to U's identity and letting it persist across other requests. If using per-request or `ThreadLocal` context, clean up and propagate async context in a controlled manner. Workers receiving an old context must still enforce validity rules at execution time.

## 10. Idempotency When Impersonation Has Expired

### 10.1. Do Not Re-Execute and Do Not Leak More

Scenario:

~~~text
10:07:59.900  Cart update succeeds, commits.
10:08:00.100  Client loses response, retries with same key.
10:08:00.100  Impersonation session has expired.
~~~

The system must preserve the first attempt's result and not update the cart again. However, under this lesson's policy, the impersonation endpoint also stops returning U's data through an expired session.

The appropriate outcome is an expired-session error on the retry, while the business record and previous idempotency entry remain intact.

If the product needs agents to look up receipts afterward, provide a separate inspection route based on the actor's current permissions and permitted data. Do not reuse an expired session as an indefinite read permission.

These are two simultaneous requirements:

~~~text
retry does not cause a second side effect
AND retry does not bypass current access permission checks
~~~

Do not place `return cachedResponse` ahead of all impersonation checks just because that is how idempotency is handled on a normal endpoint.

### 10.2. Keys Must Be Bound to Context

Do not let a key from A acting for U be used to retrieve responses from another session or another subject.

The namespace and fingerprint should bind the appropriate components:

- Authenticated actor.
- Target tenant.
- Impersonation session.
- Operation type.
- Business payload, target object, and relevant revision.

The same key with a different payload must be rejected as a conflict. Subject or tenant identifiers must not be arbitrarily taken from the client to look up someone else's response.

Reading key status inside a transaction does not mean permission to return the contents to the caller. Access permission must be checked before returning the response.

### 10.3. Mode Switching Is Not Grounds for Automatic Retry

After expiration, do not automatically re-send the request with:

- Normal actor permissions.
- A new impersonation session.
- Another subject.
- A new key to evade the error.

If the user actively opens a new session and attempts a new action, business constraints must still protect against duplicate effects. Idempotency bound to a different session will not automatically recognize two requests as the same intent.

For operations that are not naturally idempotent, business identifiers or appropriate unique constraints are needed. In the cart example, `expectedRevision` helps prevent re-applying a change on an old revision; it does not replace all deduplication mechanisms across other business domains.

## 11. Ending the Mode and Returning to Actor Context

### 11.1. Ending Impersonation Does Not Log Out the Customer

When A selects "Stop impersonating", the server verifies session ownership or corresponding revocation rights, then terminates that session.

Do not:

- Delete U's real login session.
- Change the password or disable U's account.
- Create a new U login session.
- Switch to a subject passed in a redirect.
- Use browser-stored data to restore a privileged identity.

A's parent login session may still be valid. The UI can return A to the support area after an explicit mode switch via the server-authenticated actor context.

### 11.2. Stop Endpoint After Expiration

An authenticated actor may be allowed to call a stop endpoint or view minimal metadata of their own session after the deadline passes.

This is actor-level session management permission, not continuing to act on behalf of U. This endpoint must not return carts, orders, or subject data outside its specifically granted scope.

The stop command should be idempotent: a session already ENDED, EXPIRED, or REVOKED returns the appropriate terminal status without reopening. Audit logs retain the actual termination reason.

If the actor has logged out, all impersonation operations tied to that parent session must be blocked per policy; record cleanup can be handled by the system.

### 11.3. Do Not Fall Back When the Impersonation Reference Fails

If a request is sent in impersonation mode but the session is expired or invalid, return a clear error after verifying permission to receive error details.

Do not do:

~~~text
Unable to verify impersonation:
    discard this context
    rerun using actor's ADMIN role
~~~

That turns expiration into a privilege escalation path and causes audit logs to misrepresent the operation's intent.

The client should also not automatically retry a write command under another mode. Switching modes must be a new decision, never silently altering the authorization basis of an already-submitted request.

## 12. Browsers, Multiple Tabs, and Caching

### 12.1. UI Helps Users Recognize the Mode

The interface should clearly indicate:

- A is acting on behalf of U.
- Target tenant or scope.
- Primary scope and deadline.
- How to end the mode.

A countdown timer helps avoid acting right near the deadline, though the server remains the authority.

Upon receiving an expiration error, the UI stops sending impersonation actions, closes or refreshes relevant components, and allows returning to the actor context via the designed flow. Do not just hide the banner while APIs still carry the old session.

### 12.2. Multiple Tabs Require Clear Context

If a browser-wide cookie only holds the "current subject", switching customers in the first tab can cause the second tab to issue commands against the wrong customer.

There should be an explicit mode reference per request or tab context, with the server verifying the corresponding actor, subject, and tenant. The specific mechanism depends on architecture, but must not rely on an ambiguous global variable.

Stopping one session must block that exact session. If policy requires stopping all sessions of an actor, it needs an explicit action and basis.

Cookie-based endpoints still require request protections under the application's anti-forgery and session management mechanisms. Adding impersonation must not weaken existing controls.

### 12.3. Caches Must Distinguish Actor and Subject

Do not use a URL-only cache key for responses that can differ by actor, subject, tenant, and mode. A response for U must never be served to another context because the URL matches.

Sensitive data requires appropriate caching policies. After ending the mode, the UI should purge subject data held in application state or cache to prevent accidental display.

This cannot recall data a legitimate user already received earlier. The goal of expiration is to block new authorization and data issuance per contract, not retroactively erase all existing copies.

## 13. WebSockets, Streams, Jobs, and Download Paths

### 13.1. A Valid Handshake Does Not Grant Infinite Access

A WebSocket opened before the deadline can remain alive past the deadline. If the server only authenticates during the handshake, the client keeps a read or write channel beyond the time limit.

It is necessary to specify and enforce:

- Checking the deadline on protected messages or side effects.
- Blocking new events when permissions expire.
- Unsubscribing or closing connections per policy.
- Not relying solely on browser-side timers.

Server-side connection-closing timers aid operations, but time checks on the processing path remain necessary to tolerate scheduling delays.

For long-lived data streams, choose an appropriate decision unit such as each message or each batch emission. When new data must be blocked after expiration, check before the server emits that data unit; client packet arrival time cannot be used as the server-controlled boundary.

### 13.2. A Job Created Before the Deadline May Not Run After the Deadline

A job carrying a request to perform an action on behalf of U later must re-verify permissions per policy at execution time. Do not treat enqueuing before the deadline as indefinite authorization.

Distinguish two cases:

| Task | Meaning |
| --- | --- |
| Sending a notification about a validly committed change | Consequence of a recorded decision |
| Job executing an undecided change | A new action requiring corresponding authorization conditions |

Notification consumers must verify events and prevent duplicate processing. Consumers for new actions must also verify the session or a clearly designed separate execution authorization.

Do not create a long-lived job just to move side effects outside impersonation checks.

### 13.3. File Download Tokens Can Outlive the Deadline

If the support session is allowed to generate signed download links, the link's expiration must be designed alongside the impersonation contract.

A URL that remains usable after the session expires can become an unintended independent access path. Merely shortening the token's `exp` does not support immediate revocation if the receiver does not check session status.

It may be necessary to:

- Prohibit that type of artifact in this mode.
- Use a proxy that checks the active session before serving data.
- Or issue a narrow independent grant with lifetime and revocation semantics permitted by policy.

In the illustrative restricted read-only policy, do not allow bulk exports, API key issuance, or long-lived download grants by default. Those actions require separate decisions, not inference from permission to view a screen.

## 14. Designs That Easily Defeat Expiration

| Design | Business Flaw | Remediation |
| --- | --- | --- |
| Timeout only hides banner | Server still allows API calls | Enforce deadline server-side |
| Checking only `state = ACTIVE` | Slow worker extends access | Check both state and time |
| Refresh resets TTL from `now` | Mode can be kept indefinitely | Immutable absolute deadline |
| Valid token treated as valid session | Ignores ended session or parent condition | Verify against current state contract |
| Checking only at request start | Lock wait past deadline still writes | Re-decide after acquiring locks |
| Returning idempotency response before session check | Data leak via stale response | Check current permission before replay |
| Context error falls back to actor | Request switches to privileged route | Reject bad mode, switch mode explicitly |
| Copying U's credentials | Access outlives support session | Use bounded impersonation context |
| Ending support by logging out U | Disrupts real customer session | End only the impersonation session |
| WebSocket checks handshake only | Channel still reads or writes past limit | Control messages and close per policy |
| Job holds `authorized` snapshot | Executes late using stale rights | Check at execution time or separate grant |
| Cache lacks mode and subject | Serves data to wrong context | Partition cache and verify access |

## 15. Boundary Testing and Attack Scenarios

### 15.1. Test Matrix

| Scenario | What Must Be Proven |
| --- | --- |
| Just before deadline | Succeeds if all other conditions are met |
| Exactly at deadline | Rejected |
| Just after deadline | Rejected, independent of worker |
| State still ACTIVE but past time | Cannot read or write using that session |
| Request starts before deadline, acquires lock after | Uses fresh decision time and rejects |
| Decision before deadline, commit after | Follows chosen contract, not confused with HTTP response time |
| Parent actor session expires earlier | Impersonation session does not outlive parent |
| Parent session revoked before deadline | Blocks new operations |
| Actor logs in again | Old session does not auto-bind to new parent |
| Actor loses support permission | Cannot continue using old token |
| Case loses access permission | Current parent condition is enforced |
| Subject no longer meets policy | Impersonation cannot bypass restriction |
| Client alters `expiresAt` or `now` | Does not alter deadline or authoritative clock |
| Repeated refreshes | Does not alter absolute `expires_at` |
| Pings or status polling | Does not refresh idle timeout per example |
| Idle-expired request arrives and writes activity | Does not revive session |
| Token re-issuance | Token does not exceed effective deadline |
| Session creation retry with same key after old session expired | Does not auto-open a new session |
| Retry after commit, before expiration | Can return old result if still authorized |
| Retry after commit, after expiration | Blocks mode access, causes no new side effect |
| Duplicate key with different payload or context | Does not retrieve wrong response |
| New key for same old effect | Revision or business constraint prevents duplicate effect |
| Wrong actor, subject, or tenant | Cannot use the session reference |
| Read-only scope sends write command | Rejected even while session is valid |
| Price tampering or skipping checkout steps | Business invariants still hold |
| Ending support session | Does not log out U |
| Session expired and actor has ADMIN role | Does not fall back and execute old command |
| Two tabs acting on two subjects | No cross-tab context confusion |
| WebSocket crosses deadline | Cannot continue effects under ended permission |
| Job runs after deadline | Follows execution rules, no indefinite snapshot |
| Generated download links or artifacts | Do not create access longer than granted permission |
| Cache returns data after mode switch | No data leak to another actor or subject |

### 15.2. Concurrency Testing

Use multiple real connections against the target database engine to test:

- Parent session revocation racing with cart update.
- Ending impersonation racing with a write command.
- Request waiting on object lock past the deadline.
- Two requests racing to update activity and check idle timeout.
- Refresh racing with revocation.
- Retries after deadlock or rollback errors.

One coordination pattern:

1. Transaction A holds the object lock.
2. B starts before the deadline and gets blocked.
3. Advance decision time past the deadline using an appropriate test mechanism.
4. Release A's lock.
5. Verify B does not use a stale timestamp to update data.

The implementation that retrieves the real DB time must also be tested. Mocking `timeSource` will not catch a function returning transaction start time.

Use barriers, latches, or coordination primitives to hit exact contention points, rather than just sending sequential requests or sleeping randomly.

### 15.3. Data to Verify After Commit

Do not rely solely on HTTP 200 or 403. After each scenario, verify:

- Business changes exist only if the decision was valid.
- No partial changes remain after rollback.
- Revisions and monetary amounts match server data.
- Absolute deadline did not increase due to refresh, replay, or activity.
- Audit records accurate actor, subject, tenant, and session.
- No new idempotency result points to an uncommitted side effect.
- Retries do not deduct quota or cause effects a second time.
- U's real session and unrelated support sessions are not mistakenly terminated.

Reconciling multiple tables requires a consistent snapshot or appropriate synchronization. Do not read two parts of data on opposite sides of a commit and conclude there is a discrepancy.

## 16. Audit and Responses Upon Expiration

Session audit logs should retain:

- Who requested and who was granted access.
- Subject, tenant, and case.
- Parent actor session.
- Scope, basis, and policy version.
- `started_at`, `expires_at`, and deadlines that constrained issuance.
- Time and reason for termination.
- Which actor stopped or revoked it.
- Impactful decisions along with `decision_time`.
- Attempts to use the session after termination.

Do not log as if U directly acted. A change must identify A as actor and U as subject, along with the authorizing `session_id`.

Do not log tokens, cookies, signing secrets, or full sensitive subject data. Permission to view audit logs is a separate permission.

Useful metrics include:

- Number of active sessions by scope group.
- Rates of expiration, manual stop, and revocation.
- Attempts to use expired sessions.
- Requests waiting on locks past the deadline.
- Refreshes or activity showing signs of abnormal access extension.
- Wrong actor, wrong subject, and wrong parent session attempts.
- Long-lived connections or jobs not terminated per contract.
- Latency of status updates and cache invalidation.

Do not use every `session_id` or `subject_id` as an unbounded metric label. Use aggregate metrics and controlled logs for specific investigations.

Expiration responses should be clear so the client exits the mode, such as business code `IMPERSONATION_EXPIRED`. Do not leak information about another actor's session to someone merely guessing IDs.

If a change committed before expiration yet the client did not receive the result, the message must not claim the change definitely did not occur. The system needs a reconciliation path with appropriate permissions rather than instructing the client to retry blindly.

## 17. Self-Analyzing a Support Session

Session S belongs to actor A, subject U, parent P, `expires_at = 10:08:00.000`.

| Scenario | Correct Handling in Example |
| --- | --- |
| A refreshes token at 10:07:59 | Must not grant access past 10:08 |
| API receives request at 10:07:59.900, decides at 10:08:00.010 | Expired; arrival time does not save permission |
| Record S is still ACTIVE at 10:09 because worker stopped | Still reject |
| Cart updated before deadline, retried after deadline | Do not write again; impersonation endpoint denies access via S |
| A logs in again as P2 | S remains bound to P, does not auto-revive |
| UI hides banner but keeps old WebSocket | Server must still block ended access |
| A chooses to stop S | Do not log out U's account |
| S request fails yet A has separate admin role | Do not auto-re-execute under admin privileges |
| Notification of a committed change is sent after deadline | Process per recorded decision, do not grant new impersonation action |
| Job wants to modify U's data after deadline | Requires valid execution condition, cannot use expired S |

If different components reach different conclusions for these cases, the system may be using multiple definitions of "valid session" simultaneously.

## 18. Implementation Checklist

- Are actor, subject, target tenant, and parent actor session clearly separated?
- Is dedicated impersonation access created instead of copying the subject's credentials?
- Is the deadline issued by the server and capped by parent constraints?
- Can refresh, activity, or re-login accidentally extend an old session?
- Does the idle timeout rule define qualifying activities?
- Is the exact deadline treated as expired across all processing paths?
- Are both state and time checked without depending on a worker?
- Is decision time obtained after waiting on locks using an authoritative source?
- Are current actor, parent, case, and subject conditions re-verified?
- Is impersonation scope less than or equal to permitted rights without merging admin roles?
- Are object ownership, state, pricing, and approval steps still protected?
- Must idempotency replays pass active session and current permission checks?
- Does ending the mode avoid logging out the customer and avoid privilege fallback?
- Do multiple tabs, caches, and async contexts preserve the right actor and subject?
- Do WebSockets, streams, jobs, and download links share the same expiration contract?
- Can audit logs prove who acted on behalf of whom, under which session, and at what instant?

A safe impersonation session only permits acting within the granted window and scope. When that access ends, all usage paths must stop relying on it, while committed decisions and the real actor's identity remain preserved for reconciliation.
