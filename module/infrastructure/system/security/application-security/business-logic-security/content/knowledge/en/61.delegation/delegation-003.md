# Delegation start time — Effective start time of delegation

## 1. Objectives and scope

In the **Delegation** chapter, the effective start time determines from when a person may exercise authority granted by another person to operate on business objects. For example, manager A grants B approval authority for warehouse X requests starting at 09:00 on 2026-12-01. Before that time, the fact that B can see the delegation record, received a notification, or holds a valid token is not sufficient for B to exercise the delegated authority.

This is a business logic security boundary. If the backend only checks "delegation record exists" or "status is ACTIVE", the delegate could act early, skip approval steps, alter the start date, or replay an old authorization decision. Conversely, if authority depends entirely on an activation worker, a delayed worker could cause the system to wrongly reject operations that are already due to be permitted.

This lesson focuses on the start time in relation to business invariants, state, object-level authorization, transactions, and idempotency. The end time is mentioned to define a valid effective window; the examples are illustrative policies, not mandatory rules for every organization.

After this lesson, learners can:

- Distinguish the proposer's requested start date from the time authority is actually permitted for use.
- Design validity conditions independent of UI behavior or worker schedules.
- Handle approvals, late acceptances, and controlled start-date changes.
- Verify delegated authority at the decision point together with object state.
- Protect tokens, caches, background jobs, and delegation chains against premature activation.
- Test time boundaries, race conditions, and related replays.

## 2. Time model and invariants

### 2.1. Do not conflate timestamps

| Field | Meaning |
| --- | --- |
| `createdAt` | Time when the system recorded the delegation proposal |
| `requestedStartsAt` | Start time proposed by an authorized principal |
| `authorizedAt` | Time when the server recorded sufficient approvals for the exact content |
| `acceptedAt` | Time when the delegate accepted the exact content, if policy requires |
| `readyAt` | Time when the server finalized that preparation conditions were complete |
| `effectiveFrom` | Effective start boundary finalized by the backend per policy |
| `expiresAt` | End boundary, exclusive of this exact instant |
| `decisionAt` | Authoritative timestamp used to decide a specific business operation |

The creator may be permitted to choose a future start schedule. That differs from letting the client assert that delegation is already effective. The backend must verify the proposer, scope, allowed duration, and approval conditions before finalizing `effectiveFrom`.

`createdAt` does not prove authority is ready. `authorizedAt` does not automatically substitute for `acceptedAt` if delegate acceptance is required. These timestamps must come from server-verified events, not self-reported fields in the request.

### 2.2. Half-open validity interval

Under the lesson's illustrative policy:

```text
effectiveFrom <= decisionAt < expiresAt
```

At `effectiveFrom`, the start-time condition is satisfied. At `expiresAt`, the time condition is no longer satisfied. The interval must be non-empty:

```text
effectiveFrom < expiresAt
```

The time condition is only one part of the decision:

```text
a committed ready record exists
AND not revoked, cancelled, or invalidated
AND effectiveFrom <= decisionAt < expiresAt
AND caller is indeed the designated grantee
AND matches delegated tenant, action, and object
AND source authority and business conditions still satisfy policy
```

Do not interpret the time expression as "permits all actions of the grantor". Authority remains constrained by object scope, operation type, quantity or value caps, and separation-of-duties constraints.

### 2.3. Key invariants

- No effects using delegated authority before `effectiveFrom`.
- Not effective before required approval and acceptance conditions are complete.
- Modifying the start date must not silently reuse evidence for old content.
- Retries must not pick a new timestamp as the start date or create additional delegations.
- Tokens, caches, and workers must not extend the authority interval finalized by the backend.
- Do not turn backdating data into proof that a past action was permitted.
- In a delegation chain, child authority must not start earlier than source authority permits.

## 3. Choosing an explicit start policy

### 3.1. Scheduled start without retroactive authority

Suppose policy requires full approval and delegate acceptance. One way to finalize the start boundary is:

```text
effectiveFrom = MAX(
    requestedStartsAt,
    authorizedAt,
    acceptedAt,
    readyAt
)
```

If acceptance is not required, omit `acceptedAt` rather than substituting a client-passed timestamp. `readyAt` is captured when the backend first finalizes that all conditions are ready. The finalized record must only be used after its transaction commits.

This formula prevents late approval from making authority valid in the past. It is not a mechanism for reconstructing exact commit timestamps: every business operation must still read a committed record and capture its own `decisionAt`. Do not use a timestamp generated by an uncommitted transaction to grant authority elsewhere.

A system may adopt a stricter policy: if the proposed time passes before conditions are met, a new schedule must be requested. Choose and implement one policy consistently; do not let each endpoint handle late approvals differently.

### 3.2. Late approval and acceptance examples

The timestamps in the table below fall on 2026-12-01 in the business time zone; the planned end time is 17:00:

| Proposed schedule | Fully approved | Accepted | Ready finalized | Actual start in example |
| --- | --- | --- | --- | --- |
| 09:00 | 08:30 | 08:40 | 08:41 | 09:00 |
| 09:00 | 09:07 | 09:10 | 09:11 | 09:11 |
| 09:00 | 08:30 | 10:00 | 10:01 | 10:01 |
| 09:00 | 17:05 | 17:06 | 17:07 | No valid window before 17:00; not activated |

Do not automatically push `expiresAt` out merely because preparation steps finished late. Extension is a change requiring authority and potentially re-approval. Similarly, do not record `effectiveFrom=09:00` after prerequisites only finished at 09:11 and use it to legitimize an approval at 09:05.

### 3.3. Time zones and schedule input

Effective timestamps should be compared on a single timeline, such as `Instant` in Java. If the UI accepts local date and time, the backend must apply the defined business time zone, not the server's or browser's default.

For example, 09:00 in `Asia/Ho_Chi_Minh` and 09:00 in another time zone do not represent the same instant. Being allowed to switch display time zones on the client does not mean changing the meaning of an approved schedule.

For regions with local daylight saving transitions, a local time may not exist or may occur twice. Policy must reject non-unique times or explicitly define offset selection; never let a default conversion silently push authority to start earlier than intended. Store the finalized instant along with time-zone metadata and data needed to trace the schedule.

### 3.4. Can it be used for objects created before the start date?

When an object was created and when authority is exercised are two distinct conditions. If A grants B approval authority starting at 09:00, B may be permitted to process backlog items from the previous day **after 09:00**, if delegation scope permits.

If the business only allows B to process items created from the start date onward, add a dedicated condition on the object, such as `object.createdAt >= delegation.objectEligibilityFrom`. Do not infer that condition solely from `effectiveFrom`, and do not allow clients to alter item creation timestamps to fit scope.

## 4. State and start-date changes

### 4.1. Illustrative lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL
    PENDING_APPROVAL --> PENDING_ACCEPTANCE: Approvals satisfied
    PENDING_APPROVAL --> SCHEDULED: No acceptance needed and finalized
    PENDING_ACCEPTANCE --> SCHEDULED: Accepted and future schedule finalized
    PENDING_ACCEPTANCE --> ACTIVE: Accepted and start time already reached
    SCHEDULED --> ACTIVE: Start time reached
    PENDING_APPROVAL --> CANCELLED: Proposal cancelled
    PENDING_ACCEPTANCE --> CANCELLED: Proposal cancelled
    SCHEDULED --> REVOKED: Revoked before start
    ACTIVE --> REVOKED: Revoked
    SCHEDULED --> EXPIRED: End time passed
    ACTIVE --> EXPIRED: Validity window ended
    REVOKED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

This model can omit the acceptance step per policy. When acceptance is not needed and finalization occurs after the start time has arrived, it may also transition directly to `ACTIVE` once conditions are met. Those branches are chosen by the backend; the client must not pass `acceptanceRequired=false` to skip the step itself.

The `ACTIVE` label does not replace time checks. A record whose label was updated early must still be blocked before `effectiveFrom`. Conversely, a `SCHEDULED` record with complete prerequisites can be evaluated and transitioned to `ACTIVE` inside the transaction of a valid operation once the start time has arrived, even if the worker has not run yet.

### 4.2. Approval and acceptance must bind to content

A revision should pin at least:

```text
tenantId, grantorId, delegateId
allowedActions, objectScope, quantityOrValueLimits
requestedStartsAt, expiresAt, businessZone
acceptanceRequired, redelegationAllowed
delegationRevision, policyVersion, contentDigest
```

An acceptance confirms only the exact content presented. If B accepted read access starting at 09:00 and the proposal is edited to approval access starting at 08:00, the old acceptance must not be used for the new content.

Changes to schedule, grantee, grantor, objects, or permissions must pass through modification rules and corresponding re-checks. In this lesson's model, editing authority-affecting fields creates a new revision and invalidates no-longer-applicable evidence. Approvals and acceptances reference the exact revision or backend canonical representation.

### 4.3. Both moving earlier and moving later have security impacts

Moving the start earlier directly opens authority ahead of the approved schedule. Moving it later appears to only narrow authority, yet can still leave old tasks, tokens, and caches granting access under the prior boundary. Both require version control and invalidation of old decision data.

Do not expose an "activate now" endpoint that merely flips `state=ACTIVE` while bypassing `effectiveFrom` and readiness conditions. If the business allows immediate activation, that endpoint must create or apply an authorized schedule change, with approval where required, and without retroactively validating prior actions.

## 5. Java time-policy example

This example uses Java 17 syntax and handles only window finalization and time-condition evaluation. It does not verify approval validity, identity, scope, or business object state. Input timestamps for completed conditions must be obtained by the business layer from authoritative evidence.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;

public final class DelegationStartPolicy {
    public enum State {
        PENDING_APPROVAL, PENDING_ACCEPTANCE,
        SCHEDULED, ACTIVE, REVOKED, CANCELLED, EXPIRED
    }

    public enum TimeDecision {
        WINDOW_OPEN, NOT_STARTED, EXPIRED, NOT_READY
    }

    public record Window(Instant effectiveFrom, Instant expiresAt) {
        public Window {
            Objects.requireNonNull(effectiveFrom, "effectiveFrom");
            Objects.requireNonNull(expiresAt, "expiresAt");
            if (!effectiveFrom.isBefore(expiresAt)) {
                throw new IllegalArgumentException("Empty delegation window");
            }
        }
    }

    public static Window prepare(
        Instant requestedStartsAt,
        Instant authorizedAt,
        boolean acceptanceRequired,
        Optional<Instant> acceptedAt,
        Instant readyAt,
        Instant expiresAt
    ) {
        Objects.requireNonNull(requestedStartsAt, "requestedStartsAt");
        Objects.requireNonNull(authorizedAt, "authorizedAt");
        Objects.requireNonNull(acceptedAt, "acceptedAt");
        Objects.requireNonNull(readyAt, "readyAt");
        Objects.requireNonNull(expiresAt, "expiresAt");
        if (authorizedAt.isAfter(readyAt)) {
            throw new IllegalArgumentException("Authorization is not ready");
        }

        Instant effectiveFrom = later(requestedStartsAt, authorizedAt);
        if (acceptanceRequired) {
            Instant accepted = acceptedAt.orElseThrow(
                () -> new IllegalStateException("Acceptance is required")
            );
            if (accepted.isAfter(readyAt)) {
                throw new IllegalArgumentException("Acceptance is not ready");
            }
            effectiveFrom = later(effectiveFrom, accepted);
        }
        effectiveFrom = later(effectiveFrom, readyAt);
        return new Window(effectiveFrom, expiresAt);
    }

    public static TimeDecision evaluate(
        State state, Window window, Instant decisionAt
    ) {
        Objects.requireNonNull(state, "state");
        Objects.requireNonNull(window, "window");
        Objects.requireNonNull(decisionAt, "decisionAt");
        if (state != State.SCHEDULED && state != State.ACTIVE) {
            return TimeDecision.NOT_READY;
        }
        if (decisionAt.isBefore(window.effectiveFrom())) {
            return TimeDecision.NOT_STARTED;
        }
        if (!decisionAt.isBefore(window.expiresAt())) {
            return TimeDecision.EXPIRED;
        }
        return TimeDecision.WINDOW_OPEN;
    }

    private static Instant later(Instant first, Instant second) {
        return first.isAfter(second) ? first : second;
    }
}
```

`WINDOW_OPEN` means only that the readiness-state and time conditions inside the evaluator are satisfied. Do not rename that result to a full action-allow decision when other authority checks have not been run.

`prepare` is used to finalize a qualifying revision and persist the result. Do not call it again with `readyAt=now` on every operation: doing so would keep shifting the boundary or cause results to vary on retries. Proposals must also be checked separately for maximum allowed schedule horizon, end time, and proposer authority right at creation.

In the example, acceptance affects the boundary only if policy mandates it. If a product wants voluntary acceptance to also act as an activation condition, represent that choice explicitly in the revision's policy.

## 6. Finalizing delegation and exercising authority in transactions

### 6.1. Finalizing the boundary for a revision exactly once

The schedule finalization flow should execute these steps within a consistent boundary:

1. Authenticate the principal and load the proposal in the right tenant.
2. Lock or version-control the proposal; verify it is still in a state eligible for finalization.
3. Verify approval and acceptance reference the exact revision, content, and grantee.
4. Check that the grantor still holds authority to delegate the proposed actions in scope.
5. Obtain `readyAt` from the server clock, compute `effectiveFrom`, and confirm the window is non-empty.
6. Persist the window, evidence, revision, and corresponding state in the same transaction.
7. Publish the effective result only after commit.

With the same idempotency key and same content, a retry returns the finalized result rather than capturing a new `readyAt`. Same key with different content must be rejected. Two different keys both finalizing one revision must still not create two independent windows; state and unique constraints on proposal and revision must prevent that.

If finalization fails before commit, no new effective authority exists. Do not issue tokens or grant events as if the transaction succeeded. An outbox record can be written in the same transaction and notifications emitted after commit; receiving a notification never replaces per-action authorization checks.

### 6.2. Deciding authority usage at a clear point

The illustrative policy captures `decisionAt` after loading and locking the necessary decision data, immediately before executing the business state transition. This rule uses the server-side decision time, not when the user clicked the button or a timestamp in the body.

Therefore, a request arriving before the start boundary but decided after the boundary may be permitted if all other conditions hold. If the product prohibits even accepting requests before the start boundary, a separate intake condition with an authoritative timestamp is needed; when a worker later executes it, current authority must still be re-verified.

An operation validly decided at decision time may commit or return a response slightly later. Do not describe this model as an absolute guarantee that the effective boundary is compared against exact commit time. What matters is choosing a consistent decision point, recording it, and coordinating all related update paths.

### 6.3. Pseudocode for executing under delegated authority

The example below assumes the delegation record, controllable source authority, and business object reside in the same transaction domain. The functions are illustrative interfaces, not built-in Java APIs.

```java
return transaction.required(() -> {
    RequestRecord call = idempotency.claimOrLock(
        authenticatedScope,
        command.idempotencyKey(),
        canonicalFingerprint(command)
    );
    call.requireSameFingerprint(canonicalFingerprint(command));

    Delegation grant = delegations.lockByTenantAndId(
        authenticatedTenantId, command.delegationId()
    );
    BusinessObject object = objects.lockByTenantAndId(
        authenticatedTenantId, command.objectId()
    );

    authorization.requireCanAccessDelegation(currentActor, grant);
    if (call.isCompleted()) {
        authorization.requireCurrentReadAccess(currentActor, object, grant);
        return call.storedResult();
    }

    grant.requireContentRevision(command.expectedDelegationRevision());
    grant.requireDelegate(currentActor.id());
    grant.requireReadyEvidenceForCurrentRevision();

    AuthorityContext authority = authorityRepository.lockCurrentBasis(grant);
    Instant decisionAt = trustedClock.instant();
    TimeDecision time = DelegationStartPolicy.evaluate(
        grant.state(), grant.window(), decisionAt
    );
    require(time == TimeDecision.WINDOW_OPEN);

    authorization.requireDelegatedAction(
        currentActor, grant, authority, command.action(), object, decisionAt
    );
    object.requireExpectedVersion(command.expectedObjectVersion());
    object.requireActionAllowedByBusinessState(command.action());
    separationOfDuties.requireSatisfied(currentActor, grant, object);
    approvalLimits.requireSatisfied(grant, object, command.action());

    // Transition label when needed; arrival of start time was verified above.
    grant.promoteToActiveIfScheduled();
    BusinessResult result = object.apply(command.action());
    effects.insertUniqueBusinessEffect(command.businessOperationId(), object);
    objects.save(object);
    delegations.save(grant);
    audit.appendDelegatedAction(currentActor, grant, object, decisionAt);
    idempotency.complete(call, result);
    return result;
});
```

Values in `command` express only intent and expected versions. Current identity comes from the authentication context; `delegationId` is a reference to be verified, not a secret anyone who knows it can use.

`requireCurrentReadAccess` must also evaluate current read permission per policy. If read access came only from a delegation that has not started yet or has been revoked, sensitive data must not be returned merely because the caller holds an old key. When replaying a valid result, do not produce additional effects or alter the start boundary.

### 6.4. Action idempotency differs from delegation idempotency

One delegation may be used for many different actions within its allowed scope. Do not impose a "one effect per delegation" constraint unless the business genuinely intends single-use delegation.

Conversely, resending the same business intent must not produce effects twice. Idempotency and unique constraints per specific action or business operation, combined with object state transitions, are required. Using a new key must not allow approving the same already-approved item if the item's lifecycle forbids it.

If a transaction rolls back and retries, obtain a fresh `decisionAt` and re-check all current conditions; do not carry over an old time decision as permission for the new attempt. If a transaction committed but the response was lost, return the original result if read access still holds, instead of executing again.

### 6.5. Synchronizing with schedule changes and revocation

Authority usage, start-date edits, and revocation must coordinate through locks or equivalent version control. If revocation commits before the action's decision point, the action must be blocked. If the action was decided and committed first in transaction order, revocation does not erase that valid history.

Distinguish **authority content revision** from **concurrency row version**. A worker transitioning the label from `SCHEDULED` to `ACTIVE` may increment the row version without changing approved content. Conversely, shifting the start time or changing the grantee must produce a content change capable of invalidating old tokens and evidence.

Lock ordering conventions must be consistent across the grant, source authority, parent chain, and business object to minimize deadlocks. With optimistic locking, conflicts must trigger rollback and re-evaluation. An in-process mutex on one instance does not protect other instances or workers.

## 7. Tokens, caches, and background jobs must not activate early

### 7.1. A valid token is not enough for a business action

A properly signed token can authenticate the caller or carry a reference to a delegation. It does not prove that at the current instant the delegation has started and still satisfies all conditions.

If a token is dedicated to exercising delegated authority, bind it to the right grantee, tenant, delegation, revision, object or scope, action, and target service. A token issued ahead of time in preparation must not grant early usage rights merely because its signature verifies.

A "not before" field in a token can assist with early rejection, but the backend must still enforce the grant's business boundaries. Clock skew leeway at the authentication layer is not automatically leeway to start authority early. If a token represents time at second granularity while the grant retains finer precision, rounding must not open an effective window earlier than the finalized boundary.

An unexpired old token must not retain authority under an old schedule after an effective modification. Check current version or state per the revocation contract; setting a short expiration alone does not guarantee immediate invalidation.

### 7.2. Caches must preserve time boundaries and versions

Common mistakes:

- Pre-computing "allowed starting at 09:00" and caching `allowed=true` starting at 08:00.
- Keying caches by `delegateId` while omitting tenant, delegation, action, or object.
- Retaining an allow result after the schedule was pushed later or source authority was revoked.
- Retaining a pre-start deny result too long after the start boundary has arrived.

If caching grant metadata, the decision layer must still compare `decisionAt` against the window and verify freshness per policy. If caching a time-bounded decision, explicitly represent the interval over which the decision applies, the version, and the related conditions; do not treat TTL alone as sufficient.

In a model requiring revocation and schedule changes to take effect immediately in transaction order, the authorization path must rely on authoritative data or a protocol guaranteeing equivalent freshness. Caches updated by delayed events do not by themselves satisfy that requirement. When mandatory conditions cannot be verified, do not allow by default using a stale result of unknown validity.

### 7.3. Activation workers are an operational mechanism

A worker can wake up tasks or update labels when the time arrives, but must re-read the current grant and revision before acting. A message carrying `delegationId` and a planned timestamp is not a license to activate a newer revision.

```text
Only update the activation label when:
    current revision matches task revision
    AND state is eligible
    AND all readiness evidence remains valid
    AND effectiveFrom <= authoritativeNow < expiresAt
```

If the worker runs early, do not activate authority; reschedule per system rules. If it runs late, the API does not need to wait for the worker to allow an action whose start boundary has passed and whose conditions are met: the API evaluates the window itself under transaction control. If the entire validity window has already elapsed, the worker must not transition to `ACTIVE` merely because the task is named "activate".

### 7.4. Scheduling an action differs from having authority to act now

A product may allow B at 08:00 to prepare a command scheduled to run at 09:00. Creating a schedule is a separate action that must be authorized. It does not mean B can use future delegation at 08:00 to approve, reserve resources, or produce business effects.

When the command's turn arrives, the worker must obtain the authoritative execution time and re-verify the grantee, grant, revision, source authority, object state, and limits. Do not treat `scheduledFor` or the original submission time as proof of current authority.

The queue must preserve verified principal provenance and intent rather than letting the worker use broad service-account privileges to perform an action whose basis has disappeared. Fields such as `onBehalfOf` in messages must also be checked against an authoritative grant.

## 8. Scope, identity, and delegation chains

### 8.1. Record both the actor and the grantor

When B exercises authority delegated by A, the actual action is still performed by B. Do not overwrite B's entire identity with A in the processing context and lose provenance.

At minimum, distinguish:

```text
actorId       Principal or process actually calling and executing
grantorId     Principal granting authority under the grant
delegateId    Designated grantee
delegationId  Delegation basis used
```

Separation-of-duties constraints must inspect the identities required by policy. For example, B must not use A's name to approve an item B created if rules forbid creator self-approval. If A is the creator and policy also forbids approving on A's behalf for A's items, B performing the action must not automatically circumvent that condition.

A direct approver and a delegate representing the same source authority do not automatically form two independent parties either. How independence is calculated must be modeled per the approval workflow, not merely by counting two distinct user ID strings.

### 8.2. Grantee's independent permissions are a separate basis

Before the delegation start date, B may still hold separate valid permissions on certain objects. Blocking unstarted delegated authority does not mean blocking all of B's actions.

If B acts using their own permission, the backend must evaluate that basis properly and audit the right source. Do not log that the action relied on a future delegation, nor combine own permissions with part of an inactive delegation to construct an unauthorized composite privilege.

### 8.3. Grantor losing authority before the start date

One risk is that A creates a schedule today, but before the start date A leaves the team or loses approval authority. In this lesson's current-authority non-amplification model, delegation must not continue supplying authority that the source no longer permits.

Therefore, source-authority verification must occur per policy at use time or via an invalidation mechanism with appropriate guarantees. Checking only that A had authority at creation time is insufficient for this model. If the product allows an independent transfer type to survive A losing authority, represent that as a separately approved issuance mechanism rather than treating all delegations that way by default.

### 8.4. Redelegation must lie within the chain's intersection

If A is allowed to delegate to B and B is allowed to redelegate to C, each edge must allow redelegation and satisfy all conditions. For a valid chain, the time bounds cannot exceed:

```text
chainEffectiveFrom = MAX(effectiveFrom of all grants in the chain)
chainExpiresAt     = MIN(expiresAt of all grants in the chain)
```

If `chainEffectiveFrom >= chainExpiresAt`, there is no valid usage window. Scope and limits must also lie within what the entire chain permits, rather than taking the broadest role of any single link.

For example, A delegates to B starting at 10:00; a child grant must not allow C to use that source authority starting at 09:00. The intersection formula is only a constraint to uphold—it does not grant B authority to issue a child grant before B is permitted to do so. Block by default if no current redelegation authority exists; if preparing future child grants is supported, require a dedicated preparation and approval flow that still grants no early usage rights.

Block cycles and cap depth per policy to avoid non-terminating evaluation paths or self-justifying authority loops. When a parent grant is rescheduled, revoked, or changes revision, child grants must not continue using stale parent data without re-verifying validity.

## 9. Clocks, precision, and resilience

### 9.1. Choose an authoritative time source

Do not use client time or browser time zone as `decisionAt`. Instances must use a consistently operated time source so one node does not open authority earlier than another.

If using database time, understand whether the value is captured at transaction start or at the specific statement point. If a transaction starts before the boundary and then waits long for a lock, a timestamp pinned at transaction start does not have the same meaning as the decision point chosen in this lesson.

Monitor clock skew and abnormal jumps. A fast clock can make authority appear due prematurely compared to reference time; a backward clock jump can make active authority appear not yet started. Do not fix the issue by trusting user timestamps or arbitrarily adding early-grace windows.

Monotonic clocks are useful for measuring elapsed time within a process. They do not replace a durable timestamp compared across restarts or across multiple systems.

### 9.2. Standardize precision and boundary handling

Store, convert, and compare `effectiveFrom` and `decisionAt` at the specified precision. Do not let one component truncate to seconds while another keeps milliseconds and accidentally open authority early.

With `tick` as the precision unit used by the system:

```text
decisionAt = effectiveFrom - tick  -> not yet allowed to use this authority
decisionAt = effectiveFrom         -> satisfies start condition
decisionAt = effectiveFrom + tick  -> satisfies start condition
```

The latter two outcomes must still satisfy end time, permissions, and state. If the business has a pre-start preparation window, define which actions are allowed in that window with separate permissions; do not open the entire delegated authority before the boundary under the name "grace tolerance".

### 9.3. No retroactive validation through recovery or import

After a failure, reconcile committed records and effects that occurred before resuming. Do not recreate a grant with an old start date and infer that an earlier premature task was valid.

Historical import or administrative data-correction flows must separate recording history from granting authority for new actions. Preserve provenance and the modifier's authority; do not alter the audit log of an already-executed decision to make it look as if it occurred after the valid boundary.

## 10. Business logic attack test scenarios

### 10.1. Schedule finalization and readiness conditions

| Scenario | Expected outcome |
| --- | --- |
| Full approvals and acceptance before 09:00 schedule | Finalizes `effectiveFrom=09:00` if other conditions hold |
| Late approval or acceptance | Boundary is no earlier than completion and ready-finalization time |
| Prerequisites met only after `expiresAt` | No empty window created and no automatic extension |
| Not yet accepted when policy requires it | Does not transition to ready |
| Client passes `authorizedAt`, `acceptedAt`, or `readyAt` | Not used in place of server evidence |
| Approve 09:00 schedule then edit to 08:00 | Old revision's approval cannot be used |
| Delegate accepts read permission then content changes to approval permission | Requires evidence matching new content |
| Retry finalization with same key and content | Same revision, same saved window; no fresh `readyAt` |
| Two different keys both finalize one revision | Only one authoritative finalization result |
| Changing client display time zone | Does not change actual approved instant |
| Entering nonexistent or ambiguous local time | Handled per explicit policy, never silently activated early |

### 10.2. Authority usage, tokens, and scope

| Scenario | Invariant to verify |
| --- | --- |
| Authority comes only from delegation, decision one tick before start | No business effects |
| Decision at exact start boundary | Proceeds to remaining permission and state checks |
| State set to ACTIVE before start time arrived | Still blocked by `effectiveFrom` |
| Start time arrived, worker has not flipped SCHEDULED yet | Allowed to execute if all conditions are valid |
| Properly signed token issued ahead of start time | Does not bypass business start boundary |
| Old token after schedule was moved later | Cannot continue using old schedule outside validity contract |
| Someone else knows the delegation ID | Cannot use it if not the grantee or lacking valid authority basis |
| Selecting an object outside tenant or assigned warehouse scope | Rejected at object check |
| Start time arrived, grantor lost source authority | Rejected under this lesson's current-authority model |
| B uses valid independent permission before delegation start | May be permitted via own permission and must audit the right basis |
| B acts in A's name to approve item created by B | Cannot bypass separation-of-duties rules |
| Child grant proposes starting before parent grant | Cannot grant usage earlier than the entire chain allows |
| Task submitted early, worker runs before start time | No effect; does not trust client-claimed `scheduledFor` |

### 10.3. Transactions, replays, and operational failures

| Scenario | Mandatory outcome |
| --- | --- |
| Revocation races with authority usage | Only outcomes matching transaction order, never using invalidated snapshot |
| Moving start later concurrently with operation | Operation must rely on revision and window valid at decision point |
| Stale worker runs after schedule changed | Does not activate based on old revision |
| Two attempts with the same business intent | No duplicate effects, even with two different idempotency keys |
| Lost response after commit | Retry returns saved result if read permission holds, no re-execution |
| Failure after object update, before saving result | All transaction writes roll back |
| Transaction conflict followed by retry | Re-reads grant, authority, state, and obtains new decision timestamp |
| Restart while waiting for start | Decision relies on durable data, not in-memory timers |
| Cache holds allow per old schedule | Does not bypass freshness and current-boundary checks |
| Required authority path or data unreachable | Does not allow by default assuming grant is about to start or has started |

Time tests should use an injected clock and fixed test data rather than sleeping to wait for real wall-clock boundaries. For race conditions, create deliberate contention at locks or version updates and inspect persisted state, effect counts, revision, and final audit records. Checking only HTTP status or the `ACTIVE` label is insufficient.

## 11. Audit and signals to observe

An authority usage decision should be traceable to:

- Actual actor, grantor, grantee, tenant, and delegation ID.
- Content revision, policy version, and approval/acceptance basis.
- Proposed schedule, `authorizedAt`, `acceptedAt` when applicable, `readyAt`, and finalized `effectiveFrom`.
- `decisionAt`, end time, and reason for allow or deny.
- Action, target object, object revision, and business effect identifier.
- Source authority chain used, if redelegated.

If a person holds multiple authority bases, record the actual basis that authorized the action. Do not attach a future delegation to the audit log merely because it exists on the same account.

Monitor attempts to act before start time, requests to shift start earlier, use of old tokens or tasks after changes, repeated skipping of acceptance steps, clock skew across instances, and grants that are ready but whose activation label updates late.

Do not log tokens or authentication secrets. Read access to delegation metadata and audit logs must also be properly scoped; letting a grantee view schedule info does not give them permission to read business data before the corresponding read authority starts.

Reconciliation can detect actions with `decisionAt < effectiveFrom`, evidence referencing wrong revisions, or child grants exceeding parent windows. Those findings drive investigation and audited adjustments, never rewriting timestamps to cover up an invalid action.

## 12. End-to-end example and self-check questions

Suppose A grants B approval authority for a group of warehouse X requests from 09:00 to 17:00 on 2026-12-01 in `Asia/Ho_Chi_Minh`:

1. Backend verifies A can delegate that authority, stores the proposed schedule along with scope, limits, and revision 1.
2. Approvals complete at 08:30, B accepts exact revision 1 at 08:40, server finalizes readiness at 08:41.
3. `effectiveFrom` is finalized as 09:00, corresponding to `2026-12-01T02:00:00Z`; the record commits in `SCHEDULED` state.
4. At 08:59:59, B calls the approval API using this delegation. Backend blocks it because the boundary has not arrived, even though B holds a token and saw the delegation notification.
5. At 09:00, the worker has not yet updated the label. The API can still lock the grant and item, evaluate the window, verify source authority, limits, and separation of duties, and execute validly.
6. If the item was created by B and policy forbids self-approval, the request is still rejected. Reaching the start time does not remove that constraint.
7. After a valid approval commits, the client loses the response. Retry retrieves the original result if read access still holds, creates no second approval, and does not alter the start boundary.
8. If A changes the schedule to 10:00 before a subsequent action, the change goes through an authorized flow with revision control; tokens and tasks under the old schedule must no longer grant authority under the 09:00 boundary once the change takes effect.

Before implementation, ensure you can answer:

- Who proposes the start date, and under what conditions does the backend finalize the boundary?
- If approval or acceptance is late, what is the actual start boundary? May the end time be altered?
- How do conditions differ at `effectiveFrom` versus immediately before it?
- Which timestamp is used as the decision point, and who is authoritative to produce it?
- How do schedule changes invalidate old evidence, tokens, caches, and tasks?
- Is the grantee using independent authority or delegated authority, and which basis does the audit record?
- Do early workers, late workers, or system restarts alter the authority boundary?
- If delegation chains exist, what prevents child authority from starting earlier than the source permits?

Delegation start time is protected when the backend finalizes an evidence-backed boundary, preserves exact revisions, and evaluates it alongside identity, scope, source authority, and business state at execution time. Schedules, tokens, or activation labels provide inputs to the decision; they do not replace the conditions required to produce a permitted effect.
