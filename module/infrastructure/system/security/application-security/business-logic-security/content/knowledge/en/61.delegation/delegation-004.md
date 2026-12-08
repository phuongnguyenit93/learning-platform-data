# Delegation end time — End time of delegated authority

## 1. When delegation time expires, authority must truly end

Department head A delegates to B the authority to approve expenses within the purchasing department, up to 50 million VND, from 08:00 to 17:00. At 16:59, B opens the approval screen. At 17:01, B clicks confirm. B's login session is still active, the UI is still open, and the token has not expired. May B approve on behalf of A?

The answer must depend on the time of authority execution per the business contract, not on whether the user opened the screen before the deadline. **Delegation end time** is the moment when the ability to use a delegated authority to create new business decisions or effects ends.

If the system only hides a button after 17:00 or waits for a background job to flip state, B can continue calling the API, replaying a command, using an old token, or letting queued jobs run past the deadline. This is a business logic flaw: the identity remains valid, but the basis to act on another's behalf is gone.

This lesson focuses on binding delegation expiration to object-level permissions, state machines, time sources, transactions, tokens, idempotency, and testing adversarial event orderings. Monetary amounts and times are illustrative examples, not rules for every organization.

## 2. Distinguishing identity, direct permissions, and delegated authority

An action using delegation has at least three components:

| Component | Example | Role |
| --- | --- | --- |
| Actual performer, actor | B | Authenticated identity submitting the request |
| Delegator | A | Principal providing the authority basis |
| Delegation grant | D1 | Constrains actions, objects, time, and conditions |

B does not become A. Audit logs must preserve both actor B and delegator A, rather than recording every activity as "A approved". A client-sent `actingAs=A` field does not prove a delegation relationship.

The server must locate an appropriate grant, confirm B is the right grantee, confirm the grant belongs to the right tenant, and verify the operation lies within granted scope. If B has independent direct permissions, those permissions are a separate basis. D1 expiring does not lock B's account or erase all of B's direct permissions.

Conversely, B must not use direct permissions to leave a false trail claiming A performed or approved the operation. If the system allows falling back to a direct permission path, the decision and audit must record the true basis rather than silently keeping an "on behalf of A" label.

### 2.1. Reference grant model

```text
delegationId, revision
tenantId
delegatorId, delegateId
allowedActions
resourceScope
amountLimit, currency if applicable
startsAt, endsAt
administrativeState
parentDelegationId if redelegation is permitted
mayRedelegate
issuedAt, issuedBy, approvalReference
```

`endsAt` must not be treated as decorative metadata. It must participate in decisions wherever business effects can be created. Scope, limits, and time form one bundle of conditions on the same grant; favorable parts must not be cherry-picked from unrelated grants.

For example, D1 covers purchasing up to 50 million, while D2 covers engineering up to 200 million. B must not combine D1's purchasing scope with D2's 200-million limit to approve a 100-million expense. One action must be completely covered by a valid basis, unless the system has an explicitly designed combination rule.

## 3. Defining an unambiguous end boundary

### 3.1. Use a half-open interval

An appropriate convention is:

```text
[startsAt, endsAt)

Grant is temporally valid when:
    startsAt <= authorizationDecisionAt
    and authorizationDecisionAt < endsAt
```

Start is inclusive; end is exclusive. At `endsAt` itself, no new decision may be created based on that grant.

| Decision timestamp | Time evaluation result |
| --- | --- |
| Immediately before `startsAt` | Not yet effective |
| Exactly at `startsAt` | Effective |
| Immediately before `endsAt` | Still effective |
| Exactly at `endsAt` | Expired |
| After `endsAt` | Expired |

The granularity of "immediately before" must match the precision supported by the system. If the database stores microseconds, integration tests should not assume every Java nanosecond distinction is preserved after persistence.

### 3.2. End date differs from end instant

If the UI allows selecting "delegate through the end of Dec 15 in office time zone", the backend must convert that to an exclusive boundary at the start of Dec 16 in that time zone, then store the absolute instant used for comparisons. Do not construct the boundary by guessing `23:59:59.999` as end-of-day.

The business time zone must come from trusted configuration. Do not let B change browser time zone or request offsets to extend authority. In regions with daylight saving transitions, a calendar day may not be exactly 24 hours long; date advancement must follow zone rules rather than always adding a fixed number of seconds.

Retain both the approved calendar/zone information and the absolute instant to explain decisions. Execution checks use consistent absolute instants; changing the JVM default time zone must not grant D1 extra time.

### 3.3. Expiration and revocation are distinct causes

Expiration is reaching `endsAt`. Revocation is a decision rendering the grant unusable before its deadline or per an administrative condition. A grant that has not reached `endsAt` must still be rejected if revoked.

If revocation has a scheduled effective time, its application must be defined precisely. With immediate revocation, ordering between the revocation operation and authority-usage operations must be resolved at an authoritative source. Do not conclude a grant is still valid merely because a token holds a stale copy of data.

## 4. Invariants of time-bounded delegated authority

### 4.1. Authority invariants

```text
Grantor has delegation permission and authority within the granted scope.
Grantee is the exact actor permitted to use the grant.
Grant and business object belong to the allowed tenant/scope.

Never grant beyond the authority, scope, limits, or time of the parent basis.
Redelegation rights must be explicitly permitted.

A new decision uses the grant only when:
    administrative state permits;
    startsAt <= authorizationDecisionAt < effectiveEndsAt;
    business conditions and object permissions are still met.
```

A common model is that delegated authority never exceeds the current authority the delegator is allowed to transfer. When A loses a role or leaves the tenant, dependent grants must be handled per defined policy. A grant must not accidentally preserve privileges A has already lost.

Some businesses may issue an organization-approved independent delegation that behaves differently when A changes roles. If such a model exists, represent and govern it as an explicit authority type; never let it arise implicitly from forgetting to check the root relationship.

### 4.2. Expiration and effect invariants

```text
Tokens, login sessions, and caches must not extend effectiveEndsAt.

An approval not finalized before the deadline does not become valid
merely because the user opened the screen or created a draft earlier.

Retries create no extra effects for an already-completed operation.
Extension does not silently rewrite the basis of historical decisions.

Audit preserves actor, delegator, grant/revision, decision timestamp,
and the approved business content.
```

Valid time is a necessary, not sufficient, condition. B while still within the window must not approve out-of-scope expenses, exceed limits, or self-approve items B created if independence rules forbid it. Delegation is not a way to bypass separation of duties.

## 5. Choosing the decision point: intake, approval finalization, or execution?

### 5.1. No single timestamp fits every step

An operation may pass through multiple milestones:

```text
clientSentAt -> receivedAt -> queuedAt -> authorizationDecisionAt
             -> committedAt -> dispatchedAt -> externalEffectAt
```

Client-claimed `clientSentAt` is not proof that authority is still within its window. `queuedAt` shows queue entry time, not that a business approval was finalized. `committedAt` and external service effect times do not automatically coincide with the authorization check either.

Define what delegated authority is used for: creating a durable final approval, or executing an operation only while authority remains live at runtime.

### 5.2. Illustrative contract: finalizing approval after acquiring locks

In the example, B is allowed to create a final approval if authority remains valid at `authorizationDecisionAt`, captured after acquiring the necessary locks. Approval, item content, and audit are persisted in the same transaction.

```text
16:59:59.700  Request arrives at API.
16:59:59.750  Waits for item lock.
17:00:00.020  Acquires required locks.
17:00:00.021  Captures authorizationDecisionAt.
17:00:00.025  Checks D1 has expired -> does not create approval.
```

Checking D1 at request start and reusing the result after waiting on a lock violates this contract. Do not turn button-click time into finalization time using a browser-sent field.

If authority is finalized at 16:59:59.990 and commits at 17:00:00.010, the outcome can be valid under the decision-time contract just described. If business rules require the real-world effect itself to occur before 17:00, controls are needed at the corresponding effect boundary. A check before commit does not prove the commit or external service completed before the deadline.

### 5.3. Finalized approval vs. unexecuted job

A final approval validly created before expiration can remain valid evidence after D1 expires. Expiration does not by default erase history or reverse existing decisions. Policy may require re-review in certain cases, which is a separate rule.

Conversely, a task carrying only "B requested doing this later" is not necessarily authorized as completed before the deadline. If the worker is where authority is finalized, the worker must check D1 at its decision point. Do not trust an `authorized=true` flag from an earlier API call to run indefinitely.

The two cases must be represented differently: an event about an already-finalized decision versus a command requesting a new decision. Placing both in the same queue does not give them the same security semantics.

## 6. Implementing backend and transactional checks

### 6.1. Representing a time window in Java

The example below uses a record and `java.time`, modeling only the temporal part of a finite grant:

```java
import java.time.Instant;
import java.util.Objects;

public record DelegationWindow(Instant startsAt, Instant endsAt) {
    public DelegationWindow {
        Objects.requireNonNull(startsAt, "startsAt");
        Objects.requireNonNull(endsAt, "endsAt");
        if (!startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException("invalid delegation window");
        }
    }

    public boolean includes(Instant decisionAt) {
        Objects.requireNonNull(decisionAt, "decisionAt");
        return !decisionAt.isBefore(startsAt)
                && decisionAt.isBefore(endsAt);
    }
}
```

`includes()` returning `true` does not mean approval is permitted. Actor, tenant, object scope, limits, revocation state, parent relationships, and other business invariants must still be verified.

Capture time once per decision. In unit tests, inject a `Clock` to control boundaries. In a transaction using the database as the authoritative time source, fetch the timestamp from the database at the chosen point rather than having each layer call independent clocks.

### 6.2. Outline of an approval operation

The following code is Java-style pseudocode. It illustrates protective boundaries; the repositories and methods do not belong to a specific framework.

```java
ApprovalResult approveAsDelegate(TrustedContext ctx, ApproveCommand command) {
    return transactions.execute(() -> {
        // Includes verifying tenant, actor, and related parent bases.
        AuthorityProof proof = authorities.lockDelegationProof(
                ctx.tenantId(), ctx.actorId(), command.delegationId());

        Payment payment = payments.lockOwned(
                ctx.tenantId(), command.paymentId());
        requireObjectAccess(ctx, payment);

        Operation operation = operations.lockOrCreate(
                ctx.tenantId(), command.idempotencyKey(), command.payloadHash());
        requireSameCanonicalRequest(operation, command);

        if (operation.hasFinalResult()) {
            requireCurrentResultAccess(ctx, operation);
            return operation.savedResult();
        }

        Instant decisionAt = authorityTime.nowForDecision();
        requireLiveDelegation(proof, ctx, payment, decisionAt);
        requireApprovableStateAndRevision(payment, command.objectRevision());
        requireSeparationOfDuties(ctx, proof, payment);

        Approval approval = approvals.append(
                ctx.actorId(), proof, payment, decisionAt);
        payment.applyApproval(approval);
        audit.appendDelegatedDecision(ctx, proof, payment, approval);
        outbox.appendApprovalEvent(approval.id());

        return operation.complete(approval.result());
    });
}
```

`TrustedContext` comes from verified authentication, not from client-claimed actor or tenant. `payloadHash` in the command must be computed or verified by the backend from canonical content; do not trust a client-sent hash to skip content matching.

For an already-completed operation, returning the saved result is not a new use of approval authority. The implementation must distinguish this replay path: `lockDelegationProof` may load historical basis but must not require the grant to still be unexpired merely to look up an old operation. Current permission to view the result must still be checked; if read permission no longer holds, do not return sensitive data and do not perform new effects.

All revocation, re-issuance, and usage paths must use a consistent lock order, such as administrative basis, grant chain from root down, business object, then operation. These locks must be effective across processes. The pseudocode omits full transaction retry, lock optimization, and multi-service models.

### 6.3. Revocation racing with authority usage

Within a shared authoritative data boundary, coordination can give revocation and approval operations a consistent ordering. If revocation wins before the check point, no approval may be created using the old grant. If the approval was validly finalized first, subsequent revocation does not automatically delete the approval, unless policy has a separate re-review rule.

Locking a grant does not stop time from advancing. After acquiring necessary locks, `authorizationDecisionAt` must still be obtained and compared against `endsAt`. If the database is the time source, understand the time function used: some engines return transaction-start time for certain functions, so a transaction waiting long on a lock might read an old timestamp instead of the post-lock time.

In a multi-service system, locking a record in the payment service database does not lock revocation state in the identity service. A defined verification and consistency protocol is required, or the acceptable revocation lag must be stated explicitly. Do not promise system-wide immediate revocation merely because one service committed `REVOKED`.

## 7. Tokens, sessions, and caches must not implicitly extend authority

### 7.1. A live login session does not keep a grant alive

A login token confirms B is logged in; a grant specifies what B may do on A's behalf and during what interval. Their lifecycles differ. B can be logged in all day while only authorized to approve for A during one hour.

For a token dedicated to delegation, a reasonable constraint is:

```text
delegatedTokenExpiresAt <= effectiveDelegationEndsAt
delegatedTokenExpiresAt <= sessionExpiresAt
delegatedTokenExpiresAt <= maximum lifetime of that token type
```

If an ordinary token lives longer than D1, the backend must still verify the grant where delegated actions execute. Do not extend D1 just to align the lifetimes of the two data types.

### 7.2. Token signature does not prove current authority

A token with a valid signature may contain a revoked grant, an old scope, or an unacceptable revision. Decisions must rely on authoritative state, version checks, or a short-lived model with explicitly bounded skew.

In purely offline verification, a service cannot know of every revocation that just occurred elsewhere. Short token lifetimes limit certain risk windows but do not replace an immediate revocation commitment. Clock skew and expiration-check behavior also affect actual guarantees.

Some token verifiers allow clock-skew leeway. If leeway causes a token to be accepted after `endsAt`, do not assume business authority is extended correspondingly. Grant expiration may need separate verification using the chosen time source; any real grace extension must be approved policy, not a library-configuration side effect.

### 7.3. Refresh tokens do not mint new authority

When B exchanges a refresh token for an access token at 17:01, the system may continue maintaining B's session under B's direct permissions. It must not issue a new delegated token expiring at 18:00 by simply computing "now plus one hour" from old D1 data.

If refresh can issue delegated authority, it must query current grants and bases, checking actor, revision, state, time, and lifetime limits. Session extension must not be treated as grant extension.

### 7.4. Caches must be bounded by actual expiration

If a cache stores "D1 valid", the usable lifetime of the positive entry must not exceed `effectiveEndsAt`. Even so, a TTL up to `endsAt` does not handle early revocation, source-authority changes, or object modifications.

Version checks, invalidation, or final verification matching required consistency are needed. Caches can support display and load reduction, but must not become an independent source granting extra authority after authoritative data has expired.

The UI should display the end boundary with time zone and refresh actionable states. An already-open screen must still receive proper denials from the backend when B submits a command after expiration. A disabled button is not a security boundary.

## 8. Delegation chains: child authority does not outlive parent authority

### 8.1. Effective lifetime is the intersection of required bases

If A may delegate to B and B may redelegate to C, C's authority depends on both grants and redelegation rights. For a valid chain:

```text
effectiveStartsAt = max(startsAt of grants in the chain)
effectiveEndsAt   = min(endsAt of grants in the chain)

Chain is temporally valid when:
    effectiveStartsAt <= decisionAt < effectiveEndsAt
```

If the intersection is empty, the chain produces no valid authority. Time checks do not replace state and scope checks on each link.

Example:

```text
D1: A -> B, 08:00 to 17:00, bounded redelegation permitted
D2: B -> C, 10:00 to 16:00

C may only use the chain in [10:00, 16:00).
```

If B requests D2 until 19:00 while D1 ends at 17:00, a clear option is to reject configurations exceeding the parent. If the system chooses to clamp to the parent's end, it must persist and display the actual granted end time; never let the grantee believe they have access until 19:00.

Limits and scope must also be narrowed per the parent basis. Redelegation level must not automatically increase because the grantee uses another token or issues an extra child grant.

### 8.2. Revoking and re-issuing a parent grant

If D1 is revoked at 15:00, C must not continue using D2 until 16:00 merely because the D2 record has not been updated yet. Decisions must examine parent bases or rely on a published revocation-propagation mechanism with guarantees.

If A creates a new D3 for B until 18:00, D2 does not automatically re-link from D1 to D3. Intentional re-issuance or re-linking is required. Merely searching for "any unexpired grant of B" and stitching it in could preserve child authority outside approved scope.

Depth limits, cycle detection, and immutable parent links help prevent unanalyzable chains or circular chains used to bypass limits. Every grant in the chain must belong to the permitted tenant structure and scope.

## 9. Expired state, extension, and re-issuance

### 9.1. Separate administrative state from temporal state

A model may store administrative states such as `REQUESTED`, `GRANTED`, `REJECTED`, `CANCELLED`, `REVOKED`. For a granted delegation, temporal state is derived from `startsAt`, `endsAt`, and evaluation time:

```text
decisionAt < startsAt             -> NOT_STARTED
startsAt <= decisionAt < endsAt   -> WITHIN_WINDOW
endsAt <= decisionAt              -> EXPIRED

Usable only when administrativeState permits
and all temporal, scope, and authority conditions are met.
```

A background job may materialize `EXPIRED` for search, notifications, or token cleanup. Delays in that job must not extend authority: `decisionAt < endsAt` remains mandatory at the decision point.

If the model records terminal states such as `REVOKED` or `CLOSED`, logging in again or swapping tokens must not reactivate that grant. Rolling the clock backward must not revive a grant closed by an administrative decision or authoritative termination mechanism either.

### 9.2. Extension is an issuance requiring re-evaluation

Do not accept a `newEndsAt` and mutate D1 directly merely because B still holds a once-valid token. The grantee does not implicitly have extension rights, and authority from an expired D1 cannot justify extending itself.

One design approach is creating a successor grant D2, preserving `supersedes=D1`, and re-running required checks: grantor authority, grantee, scope, limits, time, approvals, and parent basis. Historical decisions continue pointing to D1 and the old revision.

Extension may occur before D1 ends or re-issuance after expiration, but D2 permits actions only within D2's window. It neither retroactively validates an operation rejected during a gap nor automatically re-activates old commands sitting in a queue.

If the business genuinely requires retroactive effective authority, that is a separate adjustment permission and workflow. Never edit historical timestamps to make it look as though an operation had been delegated beforehand.

### 9.3. Shortening or replacing a grant

To end early, use revocation or replacement with auditing and clear effective rules. If grant versioning is permitted, tokens, caches, and child chains must be evaluated against revisions; never retain authority based on an old snapshot the system has decided to invalidate.

A deadline change must record who requested, who approved, old deadline, new deadline, reason, and recording timestamp. Effective time, recording time, and usage decision timestamps are distinct pieces of data.

## 10. Retries, background jobs, and post-expiration callbacks

### 10.1. Retrying an old result does not reuse authority to create new effects

Suppose B approves successfully at 16:59:59, but the response is lost. B retries with the same idempotency key at 17:00:02. The system must distinguish three cases:

| First-attempt state | Handling of retry |
| --- | --- |
| Committed successfully | Do not approve again; return saved result if B still has read permission |
| No final decision yet | Check grant at new decision point; may be rejected as expired |
| Duplicate key with different content | Report conflict per API contract, never apply old result to new content |

A key created before the deadline does not reserve approval authority. An `IN_PROGRESS` record shows progress only, not final approval or a perpetual permit to act later.

Idempotency needs appropriate scoping, such as tenant, operation type, actor, and key, or a namespace with equivalent ownership checks. The same key must never leak another user's result. Results must bind to grant/revision, item/revision, and canonical content; changing the amount or object is no longer the same intent.

Deduplication retention must align with retry and event-replay windows. If deduplication records expire early, operation identifiers or business constraints must still prevent duplicate approvals for an already-completed action.

### 10.2. Background jobs must not become caches of expired authority

A dangerous design is storing B's token in a queue and letting a worker use it at any time. The worker may run after `endsAt`, tokens can leak, and refreshing may inadvertently extend authority.

Choose the right model:

- If the worker creates a new delegated decision, it must check authority at the decision point per contract.
- If the worker executes the effect of an already-committed valid decision, it must reference the durable decision, finalized content, and executable business state.
- If a job requires live authority across multiple steps, design checkpoints or per-step authorization; a check at the start does not cover all future steps.

Example policy permitting payout dispatch after a valid final approval:

```text
16:59:59  B finalizes approval using D1; saves approval and outbox event.
17:00:00  D1 expires for all new delegated decisions.
17:00:05  Execution service reads finalized approval, checks expense state.
17:00:06  Service dispatches exact payment command of that operation under system privilege.
```

This is not a way for B to keep approving after expiration. The execution service may perform only the finalized effect per rules, never letting B alter amount, recipient, or object via a new payload. A message claiming `alreadyApproved=true` is insufficient; it must reference authoritative evidence and content.

If policy requires re-checking upon grant revocation or before sending funds, the execution step must still apply that rule. Labeling a job "system job" does not exempt business controls or grant unbounded privilege to the consumer.

### 10.3. Late callbacks are not commands exercising B's authority

Results from a provider may arrive after D1 expires. If the command was validly dispatched, the callback must be source-verified, matched to the operation, amount, and state, and deduplicated. Do not discard results merely because B's delegation period ended, as actual money state and system state could diverge.

A valid callback does not authorize creating a new command or changing recipients either. It is evidence to update the exact existing operation. If compensation is needed, that is a separate action with its own basis, authority, and idempotency; never borrow an expired D1 to legitimize the operation.

## 11. Auditing and detecting post-expiration authority usage

### 11.1. Preserving the basis of every decision

An audit record should suffice to reconstruct:

```text
operationId, action
actorId, delegatorId, tenantId
delegationId, revision, related parent basis chain
resourceId, resourceRevision
startsAt, endsAt, effectiveEndsAt
authorizationDecisionAt, timeSource
scope, limits, and relevant administrative policy
outcome, reason code
receivedAt, executedAt if downstream analysis is needed
```

Audit logs must show the actual actor, not only the delegator. Historical grants and finalized content must remain sufficient to explain decisions even after current permissions change.

`DELEGATION_EXPIRED`, `DELEGATION_REVOKED`, `OUT_OF_SCOPE`, or equivalent reasons distinguish failures. External error responses must match caller permissions without leaking grants or objects in other tenants via detailed messages. Do not log tokens, passwords, or authentication secrets.

Business approval and audit should be persisted atomically at the authoritative source. If forwarding to another store is required, use an outbox and receiver deduplication. Failed attempts can also be recorded, but never log "approved" when the transaction rolled back.

### 11.2. Signals warranting review

- New decisions recording `authorizationDecisionAt >= effectiveEndsAt` while still using that delegation basis.
- Tokens dedicated to D1 having lifetimes beyond the grant or refreshed after the grant ended.
- Child grants with deadlines later than the parent, or still used after parent revocation.
- Repeated extensions right near expiration, changing grantees, or altering scope while preserving approval marks.
- Decisions using an old revision after the system mandated invalidating that revision.
- Actor and delegator in audit logs mismatching the grant relationship.
- Consumers producing new effects based solely on enqueue time or a stale validity flag.

Do not flag every event with `executedAt > endsAt` as abuse. Examine the effect type and contract: it may be execution of a pre-deadline finalized decision, an external service response, or an independent system operation. What must be proven is the authority basis at the right step, not mere timestamp correlation.

## 12. Boundary testing and adversarial event timelines

### 12.1. Testing time windows with a controllable clock

With `s = startsAt`, `e = endsAt`, and `epsilon` matching supported precision:

| Point or configuration | Expected result |
| --- | --- |
| `s - epsilon` | Not yet effective |
| `s` | Temporally valid |
| `e - epsilon` | Temporally valid if still not before `s` |
| `e` | Expired |
| `e + epsilon` | Expired |
| `s == e` | Invalid configuration |
| `s > e` | Invalid configuration |

Example setting a fixed clock right at the end boundary:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Instant start = Instant.parse("2026-12-15T01:00:00Z");
Instant end = Instant.parse("2026-12-15T10:00:00Z");
DelegationWindow window = new DelegationWindow(start, end);
Clock clock = Clock.fixed(end, ZoneOffset.UTC);

// Test suite must assert this value is false.
boolean allowedByTime = window.includes(clock.instant());
```

Do not use `sleep` to wait until 17:00. Unit tests control the clock; integration tests additionally control lock order, commits, messages, and callbacks. Persistence round-trip tests are needed to catch precision loss or time-zone shifts.

### 12.2. Testing abusive behavior

| Scenario | Setup | Property to verify |
| --- | --- | --- |
| Open screen before deadline | Open at 16:59, call API at 17:01 | Backend rejects new delegated decision |
| Client turns clock back | Send `clientSentAt` before deadline | Does not replace authoritative time |
| Change time zone | Alter offset, browser zone, or JVM default | Does not extend grant's real deadline |
| Unexpired token | Use live login token after `endsAt` | Token does not keep D1 valid |
| Post-expiration refresh | Exchange access token when D1 ended | Mints no new delegated authority from D1 |
| Stale cache | Valid entry retained in cache past deadline | Decision point still rejects |
| Early revocation | Cache or token still holds old grant | Complies with defined consistency and revocation commitment |
| Waiting for lock past deadline | Request enters before deadline, acquires lock after | Does not use pre-wait check timestamp |
| Child grant exceeds parent | Issue child to 19:00 while parent ends at 17:00 | Rejected or granted explicit actual deadline not exceeding parent |
| Parent re-issuance | D1 ends, create D3 for B | Child grant of D1 does not auto-link to D3 |
| Self-extension | B uses old token to edit `endsAt` | No extension without authority and re-issuance flow |
| Post-expiration retry | First attempt committed but response lost | Creates no extra approval; returns result per current read permission |
| Unfinalized before deadline | Key exists while operation still processing | Key does not reserve authority |
| Payload changed on retry | Same key, swapped expense or amount | Conflict; old approval never applied to new content |
| Wrong actor or tenant | C sends B's or another tenant's delegation ID | Cannot use grant and leaks no unauthorized data |
| Mixing multiple grants | Take D1 scope, D2 limit, D3 deadline | Forms no hybrid basis outside policy |
| Loss of source authority | A has permission revoked while D1 has time left | D1 handled per published dependency model |
| Late callback | Valid command result arrives after deadline | Reconciles right operation, creates no new command |

### 12.3. Testing a complete event timeline

```text
Given:
    D1 lets B approve for A until 17:00, exclusive of end
    decision point is after acquiring item lock and required bases
    expense X is in scope, has no approval yet

When:
    B sends request at 16:59:59
    request waits for lock on X until 17:00:01
    worker or API captures authorizationDecisionAt and processes
    B retries same key with client timestamp before 17:00

Then:
    no approval is created based on D1
    X does not transition to approved
    client timestamp does not alter decision point
    audit accurately records expired attempt, no false success
```

Run a variant where approval already committed before 17:00 but the response was lost. Then expected outcome differs: no second approval created; old success record persists with pre-deadline basis. These two tests prevent an overly simplistic fix that rejects every request after expiration, even operations merely retrieving an already-finalized result.

Another variant racing revocation against approval must control lock acquisition order to prove both valid orderings. Sending two sequential requests cannot test the race window.

## 13. Clocks, terminal states, and resilience

### 13.1. UTC does not automatically synchronize clocks

Storing timestamps in UTC standardizes representation. It does not make machines agree on the time. If each instance reads drifting local time, the same grant can be accepted on one host and rejected on another.

Choose a decision time source, monitor drift, and specify behavior when the source is no longer sufficiently trustworthy. Never fail open when a grant cannot be looked up or its expiration status is unknown. Sensitive delegated operations may be temporarily denied per policy while other direct permissions remain evaluated independently.

Wall clocks can jump backward. Under strict guarantees, consider how grant-closure decisions are persisted, time sources, and recovery so a terminated grant is never accidentally reopened. A closed state helps only after it is recorded; it does not by itself resolve all earlier clock-skew cases.

Monotonic clocks are useful for local duration timeouts, not as substitutes for absolute grant timestamps. Do not persist monotonic counter values and compare them arbitrarily across hosts or restarts.

### 13.2. Do not rely on cron to expire authority

An expiration job can stop or run late. It should support notifications, cache cleanup, token revocation per chosen mechanism, and status indexing. Authority must terminate based on conditions at the decision point even if the background job has not run yet.

Service restarts, cache reloads, or replica recovery must not reset windows to "now plus original duration". Preserve the granted absolute end timestamp. System recovery must also reconcile revocation states and versions, not merely load a list of once-active grants.

### 13.3. Expiration does not mean deleting all evidence

Deleting a grant right at `endsAt` can destroy the basis explaining historical approvals, complicating retries and reconciliation. Grants can be moved to historical storage or restricted from use, while retaining needed references and data per retention policy.

Do not store excessive sensitive data solely for audit. Keep sufficient identifiers and snapshots for explanation, restrict read permissions, and separate decision data from shorter-lived token secrets.

## 14. Applied exercise

Design an approval delegation feature for a multi-tenant platform with these requirements:

1. A grants B approval rights in a department, with a monetary cap and an end time in an office time zone.
2. B may hold other direct permissions and a login session longer than the delegation period.
3. Queues, refresh tokens, payment callbacks, and retries after lost responses are present.
4. The organization permits one level of redelegation with expiration not exceeding the parent grant.
5. A may revoke early or propose re-issuance after the grant expires.

Write out the grant schema, decision points at each step, token/cache rules, parent chain conditions, extension mechanism, and audit data. Clearly state which cases are new delegated actions and which merely execute or retrieve results of an already-finalized decision.

Then construct three event timelines: waiting on a lock past expiration, revocation racing with approval, and token refresh after expiration while a child grant still exists. Each timeline must specify which effects are allowed, which are rejected, and which evidence explains the result.

## 15. Takeaways

Delegation end time bounds the basis to act on another's behalf, independent of whether the account remains logged in or tokens remain alive. Agree consistently on `[startsAt, endsAt)`, the decision point, and the authoritative time source.

The backend must combine expiration with actor, tenant, scope, state, parent basis, and business content. Transactions protect decisions; idempotency protects effects on retry; audit preserves the basis used. Extension is a controlled grant issuance, while background jobs, caches, and refresh tokens must never manufacture extra delegation time.
