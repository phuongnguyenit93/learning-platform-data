# Support override duration — Limiting the Effective Duration of Support Override Privileges

## Objectives and Scope

A support override is an exception privilege granted to a support staff member to bypass **one specific business rule**, within an approved scope. Override duration defines the time window during which that privilege may participate in the decision to execute an operation.

In the business logic security module, the goal goes beyond adding an `expires_at` column. The system must ensure exception privileges do not linger too long, are not implicitly extended, cannot pivot to other objects, and cannot be reused via retries or background jobs after the policy-permitted cutoff.

After this lesson, you will be able to:

- Distinguish approval request expiration, activation deadline, and override usage duration.
- Express business invariants for validity, renewal, and revocation.
- Design a state machine binding the privilege to staff member, tenant, object, and action.
- Check time at the business decision boundary, coordinated with transactions and idempotency.
- Handle caches, tokens, queues, and races between usage and revocation operations.
- Test time boundaries and abuse techniques aimed at prolonging privileges.

The numbers in this lesson are **illustrative policies**, not universally safe durations for every system.

## 1. How Can a Temporary Privilege Become Permanent?

Suppose a customer's self-service window to edit a delivery address has closed. Support staff can request an exception to edit the address of order `order-1042` in `tenant-A`, provided the order has not been handed over to the carrier.

Illustrative policy:

| Attribute | Value |
| --- | --- |
| Permitted staff member | Staff member designated in the request |
| Target object | One specific order in one tenant |
| Action | Change delivery address |
| Bypassable rule | Self-service address-edit window expired |
| Still-mandatory conditions | Correct tenant, valid support permission, order not yet handed over, valid address |
| Initial validity | Maximum 10 minutes from activation |
| Activation wait window | Maximum 5 minutes from approval |
| Renewal | At most once, at most 5 extra minutes, requires separate approval |
| Hard ceiling for entire chain | No later than 15 minutes from first activation |
| Successful changes allowed | At most once for the entire override chain |

The following mistakes can render the policy ineffective:

- Backend only checks `overrideEnabled = true`.
- UI countdown expires, yet the API still accepts the operation.
- Every request resets `expiresAt = now + 10 minutes`.
- Only a cron job transitions status to expired; if cron lags, the privilege stays usable.
- Opening a new ticket to obtain another override chain for the same need.
- Worker treats enqueue time as proof the action may execute at any later time.
- Two concurrent requests both consume a privilege meant to be single-use.

Short lifetimes do not compensate for overly broad scope. A 30-second override across all orders in all tenants can still cause massive damage.

## 2. Distinguishing Types of Time Limits

### 2.1. Do Not Collapse Every Milestone into One Timeout Field

| Milestone or Interval | Meaning | Example |
| --- | --- | --- |
| `requestExpiresAt` | Deadline to approve a pending request | Too-old requests must be recreated |
| `activationDeadline` | Deadline to activate an approved request | 5 minutes after approval |
| `activatedAt` | Timestamp when actual validity starts | First valid activation |
| `expiresAt` | Expiration of the current override version | Activation plus approved duration |
| `hardExpiresAt` | Unexceedable ceiling for the entire chain | First activation plus 15 minutes |
| `revokedAt` | Early revocation timestamp | Team lead cancels exception |
| Idle timeout, if any | Expiration due to lack of qualifying activity | Applies only to grant types permitting multiple operations |

Pending requests confer no execution authority. Approved-but-unactivated grants also do not carry an infinite deadline to be used whenever desired.

An active login session does not prove an override is valid. Token lifetime, session lifetime, and override lifetime are distinct conditions; when policy requires all three, the operation must satisfy all three.

### 2.2. Defining the Validity Window with Clear Conditions

In this lesson, time validity is a half-open interval:

~~~text
activatedAt <= decisionTime < effectiveExpiresAt
~~~

Where:

~~~text
effectiveExpiresAt = min(
    expiresAt,
    hardExpiresAt,
    any additional cutoff required by policy
)
~~~

At exactly `effectiveExpiresAt`, the privilege has expired. Do not use `decisionTime <= expiresAt` when the contract adopts an exclusive upper bound.

Example:

~~~text
Activated:       2026-11-22T03:00:00Z
Expires:         2026-11-22T03:10:00Z

03:09:59Z        May be valid if other conditions hold
03:10:00Z        Expired
03:10:01Z        Expired
~~~

`03:00:00Z` may display as 10:00 in UTC+7. The backend compares absolute instants, not formatted strings in browser timezones.

Precision across the database, API, and source code must be consistent. If storage retains only second precision, tests must use that same precision rather than promising nanosecond enforcement the data cannot store.

### 2.3. Absolute Timeout and Idle Timeout Do Not Replace Each Other

Absolute timeout ends a privilege after a fixed deadline. Idle timeout ends a privilege after a period without valid qualifying activity.

If idle timeout applies:

~~~text
effectiveExpiresAt = min(
    expiresAt,
    hardExpiresAt,
    lastQualifyingUseAt + idleDuration
)
~~~

Polling, opening screens, heartbeats, or rejected requests must not refresh qualifying activity time. If every request extends the privilege, a user merely needs steady traffic to keep the exception alive.

In the single-use address-edit example, one successful change consumes the privilege. Idle timeout is not the primary control there; it is useful for override types permitting multiple operations.

## 3. Business Invariants for Override Duration

A grant may be used only when all conditions hold simultaneously:

~~~text
canUseOverride =
    actor still holds required baseline support permissions
    AND grant is assigned to the exact actor
    AND actor, grant, and object belong to the exact tenant
    AND grant matches objectType, objectId, action, and bypassRule
    AND approval matches the version in use
    AND state permits usage
    AND activatedAt <= decisionTime < effectiveExpiresAt
    AND not revoked
    AND remaining uses > 0
    AND object still satisfies non-exempt invariants
~~~

In the example, the grant waives only the check "past customer self-service edit window." It does not waive "order not handed to carrier," grant refund permission, or allow access to other orders.

OWASP recommends validating permissions on every request and denying by default. For overrides, apply that on the exception-bearing execution path too; a single check when opening the support screen is insufficient. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#validate-the-permissions-on-every-request).

Time-specific invariants:

| Invariant | Enforcement |
| --- | --- |
| Duration must be finite and positive | Reject missing, zero, negative, or over-limit values |
| Clients cannot supply start times | Backend generates `activatedAt` upon valid activation |
| Do not activate stale approvals | Check `decisionTime < activationDeadline` |
| Never exceed chain ceiling | Always maintain `expiresAt <= hardExpiresAt` |
| Never self-extend on use | Operation APIs must not alter `expiresAt` |
| Never revive expired versions | Expiration is a terminal state for that version |
| Renewal creates no new usage budget | Preserve root, hard ceiling, and shared usage counter |
| Revocation takes blocking precedence | Still denied before expiration if revoked |
| Cleanup does not decide permissions | Still check timestamps even when stored state is `ACTIVE` |
| Retries create no new privilege | Idempotency keys do not regenerate lifetimes from retry time |

Never use `null`, huge numbers, or "expires year 9999" to represent long-lived operational exceptions. If the business needs a standing role, manage it with a proper permission model and review workflow.

## 4. Data Model and State Machine

### 4.1. Separating Request, Approval, and Usage Grant

Three types of records can be structured:

| Data Type | Primary Contents |
| --- | --- |
| Override request | Proposer, case, object, action, reason, requested duration, approval deadline |
| Approval | Approver, approved scope and duration, request version, activation deadline, policy version |
| Override grant | Authorized actor, scope, activation time, current expiration, hard ceiling, version, state |

Additionally, a chain root record, called `overrideRoot`, can store:

~~~text
rootId
tenantId + actorId + objectType + objectId + action + bypassRule
firstActivatedAt
hardExpiresAt
renewalCount
remainingUses
currentGrantVersion
businessEpisodeId
~~~

`businessEpisodeId` is determined by the backend from the business need. It is not an arbitrary ticket ID that clients can swap to obtain a fresh budget.

The exact scope must be chosen based on risk. For example, limiting by actor without limiting by object can be bypassed by sharing multiple support accounts; limiting only by ticket can be bypassed with multiple tickets.

### 4.2. Proposed State Machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Sufficient authority and exact version
    REQUESTED --> REJECTED: Rejected
    REQUESTED --> CANCELLED: Request cancelled
    REQUESTED --> EXPIRED: Approval deadline passed
    APPROVED --> ACTIVE: Activated before deadline
    APPROVED --> EXPIRED: Activation deadline passed
    APPROVED --> REVOKED: Revoked before use
    ACTIVE --> CONSUMED: Allowed uses exhausted
    ACTIVE --> EXPIRED: Validity deadline reached
    ACTIVE --> REVOKED: Revoked
    ACTIVE --> SUPERSEDED: New renewal version became active
    SUPERSEDED --> [*]
    CONSUMED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
~~~

Renewal is a separate request and approval decision. If approved, the system creates a new version in the same chain and transitions the old version to `SUPERSEDED` in the same transaction. There is no generic "set state back to ACTIVE" endpoint.

The `EXPIRED` state can be materialized by a background job for lookup purposes. Actual authority ends the moment the time condition ceases to hold, even if the job has not run yet.

### 4.3. Activation and Renewal Policy in the Example

On initial activation:

~~~text
firstActivatedAt = trusted time at activation decision
hardExpiresAt    = firstActivatedAt + 15 minutes
expiresAt        = min(
    firstActivatedAt + approvedDuration,
    hardExpiresAt,
    parent permission expiration if bound to parent permission
)

0 < approvedDuration <= 10 minutes
~~~

On renewal:

~~~text
newExpiresAt = min(
    oldExpiresAt + approvedExtension,
    hardExpiresAt,
    parent permission expiration if any
)

0 < approvedExtension <= 5 minutes
renewalCount before renewal = 0
decisionTime < oldExpiresAt
newExpiresAt > oldExpiresAt
~~~

The example rules allow one renewal while the current version is still valid. `firstActivatedAt`, `hardExpiresAt`, and remaining usage count are not reset.

Once a version expires, a late renewal approval cannot resurrect it. Any continuing need must go through a new request and still face shared limits for the same business episode.

Policy tightening, locking the actor, or closing the case can also terminate usage early. Conversely, relaxing system policy does not automatically extend already-issued grants; approved deadlines still bind them.

## 5. Intent-Based APIs and Bounded Approvals

### 5.1. Client Requests Duration, Backend Decides Validity

A request might look like:

~~~http
POST /api/support/cases/case-204/override-requests
Idempotency-Key: request-address-change-204

{
  "objectType": "ORDER",
  "objectId": "order-1042",
  "action": "CHANGE_DELIVERY_ADDRESS",
  "requestedDurationSeconds": 600,
  "reasonCode": "CUSTOMER_CONFIRMED_CORRECTION"
}
~~~

The backend checks the case, object, tenant relationship, request permission, and valid purpose. Tenant and requester identity come from the authenticated context.

Never accept these fields as authoritative:

~~~json
{
  "approved": true,
  "activatedAt": "2026-11-22T03:00:00Z",
  "expiresAt": "2099-01-01T00:00:00Z",
  "renewalCount": 0,
  "bypassAllChecks": true
}
~~~

Write schemas must prevent mass assignment. For duration fields, validate type, unit, range, and overflow before adding to timestamps. Never let huge numbers wrap into negative deadlines or a "no expiration" branch.

If the requested duration exceeds limits, the API should return a clear error per contract. If the product chooses automatic clamping, both requester and approver must see the exact clamped effective duration.

### 5.2. Approvers Must Approve Both Scope and Duration

The approval screen must show:

- Who is allowed to use the privilege and on which object.
- Which rule is waived and which rules remain mandatory.
- Duration, activation deadline, and chain hard ceiling.
- Usage count, renewal history, and business reason.
- Additional authentication requirements if dictated by policy.

Someone authorized to approve 10 minutes is not automatically authorized to grant 24 hours. Separate permissions to approve, activate, use, renew, and revoke when the business requires separation of duties. In the example, the requester cannot self-approve their own request.

When actor, object, action, waived rule, or duration changes, verify whether it still matches the approved content. Never approve a request and then allow editing these fields prior to activation.

OWASP describes time-limiting transaction authorizations, controlling state sequences, and placing checks tied to execution. This lesson applies those principles to design support override privileges; 5, 10, and 15 minutes are illustrative business choices. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html#29-authorization-credentials-should-only-be-valid-during-a-limited-time-period).

## 6. Checking at the Business Decision Boundary

### 6.1. Explicitly Choosing When an Operation Counts as Authorized

A request arriving at the server before expiration is not automatically permitted to execute after waiting for locks or sitting in a queue.

In this synchronous example, the decision boundary is the check-and-accept step inside the transaction after acquiring necessary locks. Sample `decisionTime` right at that check step. The decision becomes a successful operation only if the transaction commits.

This contract lets a validly accepted operation finish committing past the expiration mark. It forbids new operations from reusing the grant past that mark.

If the business requires a stricter boundary, such as accepting commands right before dispatching externally, place the check at that boundary and design corresponding coordination. Never promise "all effects halt on the dot" when effects already dispatched externally cannot be recalled.

### 6.2. Transaction Coordinating Privilege, Usage Count, and Business Change

Illustrative flow:

1. Authenticate actor and check access to case, object, and operation.
2. Start transaction and process idempotency record using a unique key.
3. Lock the chain root, active grant, and order in a consistent order.
4. Obtain trusted time after waiting for required locks.
5. Verify scope, version, expiration, revocation, usage count, and order state.
6. Consume one use from the root and update the address in the same transaction.
7. Save audit event, idempotency outcome, and outbox if needed.
8. Commit.

If updating the address fails and the transaction rolls back, the usage consumption also rolls back. If two requests compete for the last use, only one request is accepted to make the change.

Locking the grant record alone does not protect all invariants. The "order not handed over" condition must also coordinate with the handover flow. Handover, revocation, renewal, and override usage flows must follow compatible lock ordering or version conditions.

Do not hold transactions open across calls to the shipping service to fake atomicity. The external system may have received the command even if the application transaction subsequently fails.

### 6.3. Concurrent Expiration, Revocation, and Usage

Define a meaningful ordering:

- Revocation recorded before the operation-acceptance boundary: operation must be blocked.
- Operation accepted and committed in order before revocation: revocation does not undo the created result.
- Two operations both wanting the last use: contention must be resolved atomically.
- Concurrent renewal and usage: there must never be two active versions or restoration of consumed uses.

Record locks, version-based compare-and-set, or appropriate serialization mechanisms can be used. What matters is that all relevant write paths obey one consistent model, not just the support endpoint.

If the actor's baseline permissions can be revoked in another system, also define synchronization and acceptable latency. Locking a grant in the database does not make authorization data across all services instantaneous.

### 6.4. Idempotency Does Not Extend Privileges

Distinguish two situations after expiration:

| Situation | Handling |
| --- | --- |
| A new operation or prior attempt produced no business effect | Must check grant at current boundary; reject if expired |
| Exact retry of an already-committed operation | May return stored result if actor is currently permitted to view results; do not re-run mutation |

Idempotency keys should be scoped by tenant, actor, and action type. Store a request fingerprint including object, modification content, and appropriate override ID. Same key with different payload must be handled as a conflict.

Idempotency records need a claim mechanism and unique constraint so two requests cannot process the first attempt concurrently. Never merely run a read "key not found" and let both proceed.

For grant-creation requests, retries return the exact previously issued grant and timestamps. Never create a new grant with `activatedAt = retry time`.

## 7. Java Examples and Atomic Update Conditions

The snippets below illustrate logic, not complete applications. Repositories, transaction management, policy lookup, and time sources must be implemented appropriately for the system.

### 7.1. A Time-Check Function with Clear Boundaries

~~~java
enum OverrideState {
    ACTIVE, EXPIRED, REVOKED, CONSUMED, SUPERSEDED
}

record OverrideGrant(
        UUID tenantId,
        UUID actorId,
        UUID orderId,
        String action,
        String bypassRule,
        OverrideState state,
        Instant activatedAt,
        Instant expiresAt,
        Instant hardExpiresAt,
        Instant revokedAt,
        long version) {}

void requireTimeValid(OverrideGrant grant, Instant decisionTime) {
    if (grant.state() != OverrideState.ACTIVE
            || grant.revokedAt() != null) {
        throw new OverrideDenied("OVERRIDE_NOT_ACTIVE");
    }

    if (grant.activatedAt() == null
            || grant.expiresAt() == null
            || grant.hardExpiresAt() == null
            || !grant.activatedAt().isBefore(grant.expiresAt())
            || grant.expiresAt().isAfter(grant.hardExpiresAt())) {
        throw new OverrideDenied("OVERRIDE_TIME_DATA_INVALID");
    }

    if (decisionTime.isBefore(grant.activatedAt())
            || !decisionTime.isBefore(grant.expiresAt())
            || !decisionTime.isBefore(grant.hardExpiresAt())) {
        throw new OverrideDenied("OVERRIDE_OUTSIDE_VALID_WINDOW");
    }
}
~~~

This function does not rely solely on the `ACTIVE` state. A record not yet cleaned up is still blocked once timestamps are past expiration.

The passed timestamp must come from a backend-trusted source. Never pass `clientNow`, request timestamps, or timestamps captured when opening the screen.

Never use Java `assert` for mandatory controls, as assertions can be disabled. Violations must follow an explicit denial branch.

### 7.2. Time Validation Is Only Part of Authorization

~~~java
void requireScope(
        Actor actor,
        Order order,
        OverrideGrant grant) {

    boolean sameTenant =
            actor.tenantId().equals(grant.tenantId())
            && order.tenantId().equals(grant.tenantId());

    boolean exactScope =
            actor.id().equals(grant.actorId())
            && order.id().equals(grant.orderId())
            && "CHANGE_DELIVERY_ADDRESS".equals(grant.action())
            && "SELF_SERVICE_ADDRESS_WINDOW".equals(grant.bypassRule());

    if (!sameTenant || !exactScope) {
        throw new OverrideDenied("OVERRIDE_SCOPE_MISMATCH");
    }

    supportPolicy.requireCurrentSupportPermission(actor, order);

    // This invariant is not exempted by the override.
    if (order.isHandedToCarrier()) {
        throw new OverrideDenied("ORDER_ALREADY_HANDED_TO_CARRIER");
    }
}
~~~

Do not write `if (grantValid) skipAllValidation()`. Business structure must point out the exact check being replaced:

~~~java
validateAddress(newAddress);
requireTenantAndObjectPermission(actor, order);
requireNotHandedToCarrier(order);

if (order.isSelfServiceAddressWindowClosed()) {
    requireValidAddressWindowOverride(actor, order, grant, decisionTime);
}

applyAddressChange(order, newAddress);
~~~

If no exception is needed because the operation is permitted under normal flow, process under normal policy; do not pointlessly consume the grant. Explicitly record under which authority the outcome occurred for auditing.

### 7.3. Consuming a Use Within the Same Transaction

Abridged SQL example for a root with at most one shared use:

~~~sql
UPDATE support_override_root
SET remaining_uses = remaining_uses - 1,
    version = version + 1
WHERE id = :root_id
  AND tenant_id = :tenant_id
  AND actor_id = :actor_id
  AND current_grant_version = :grant_version
  AND revoked_at IS NULL
  AND hard_expires_at > :decision_time
  AND remaining_uses > 0
  AND version = :expected_root_version;
~~~

Accept only if exactly one row is updated. Update the order, store idempotency results, and record the audit event in the same transaction as this decrement.

The SQL above **is not the entire authorization check**. It assumes the active grant has already been read and locked or protected by version conditions, validity time has been checked, scope matched, and all renewal/revocation flows coordinate with the root. Without those assumptions holding, a lone `UPDATE` is insufficient protection.

With optimistic concurrency, conflicts must trigger re-reading and re-evaluating with a fresh timestamp. Never keep reusing an old `decisionTime` after a long wait-and-retry loop.

## 8. Time Sources, Caches, and Tokens

### 8.1. Time Sources Are Part of the Trust Boundary

Store absolute instants, usually represented in UTC, and use a consistent time source for related decisions.

In a simple application, a `Clock` can be injected to obtain `Instant` and facilitate testing. In multi-node systems, designate an authoritative source, such as the time of the component performing atomic state transitions, rather than assuming every node's clock matches perfectly.

Things to handle:

- Clock synchronization and drift monitoring.
- Sampling time after lock waits, not reusing samples from request start.
- Normalizing precision during storage and comparison.
- Detecting anomalous time jumps.
- For sensitive operations, denying when time cannot be determined within established trust bounds.

Do not silently add a "grace period" to override deadlines to mask clock skew. If tolerance is needed, it must be a published part of policy; post-expiration tolerance is simply extra time the privilege remains usable.

Monotonic clocks are useful for measuring durations inside one process, but do not replace shared timestamps across nodes and restarts. If a wall clock steps backward, an old `ACTIVE` grant might appear valid again; combine trusted time sources, anomaly handling, and terminal states protected against resurrection.

### 8.2. Caches Must Not Make Privileges Live Longer

A cache storing `canOverride = true` for 30 minutes can defeat a grant meant to live only 10 minutes.

If caching is used, store the identifier, version, state, and required timestamps, and check expiration on every use. Positive cache TTLs should never extend past the grant's validity deadline. However, that addresses only time expiration, not early revocation.

To commit to immediate revocation at the acceptance boundary, check authoritative state or use an equivalent coordination mechanism. Delayed invalidation events cannot provide that guarantee. If revocation latency is accepted, define and measure its bounds.

Never fail open to "allow" when a cache or authorization service fails. A degraded support system needs controlled fallback procedures, not automatic unlimited override privileges.

### 8.3. Signed Tokens Can Still Carry Stale Authority

A token containing:

~~~json
{
  "overrideId": "override-81",
  "grantVersion": 2,
  "objectId": "order-1042",
  "action": "CHANGE_DELIVERY_ADDRESS",
  "exp": 1795317000
}
~~~

A signature detects payload tampering when verified properly, but does not by itself tell whether the grant was revoked, exhausted, or superseded.

If the token is merely a reference, the service must check current state. If designed as a self-contained offline capability, accept and bound the inability to revoke immediately; that model requires an explicit risk decision.

Long-lived session tokens must never carry a `supportOverride = true` claim and skip the grant record. When issuing sub-permissions or delegation tokens for workers, scope and lifetime must never exceed the parent privilege under the chosen contract.

## 9. Background Jobs: Is Validity at Enqueue Time Enough?

### 9.1. Choose a Clear Contract

There are two distinct models:

| Model | Time Condition | Consequence |
| --- | --- | --- |
| Worker needs the override at execution time | Worker re-checks permissions at the chosen execution boundary | Enqueued before deadline yet running after deadline may still be rejected |
| Business operation already validly accepted; worker only delivers committed effect | Permissions checked when accepting the business command; worker only delivers that exact command | Expiration does not necessarily cancel an already-accepted effect |

For example, if "address change" has not yet been accepted into the business domain and the job merely holds an intent to call an address-change API later, the worker must not treat one check at enqueue time as eternal authority.

If the new address was already validly accepted and saved in a pre-deadline transaction, the outbox may simply sync that exact change to another system. Delivering the outbox post-deadline does not automatically constitute a new override use.

The second model must not become a workaround: creating a generic command "allowed to edit everything in the future" right before expiration. Accepted commands must freeze the exact actor, tenant, object, action, data, and operation ID.

### 9.2. Do Not Refresh Deadlines in Queues or Retries

Reference payloads can include:

~~~text
operationId
tenantId
actorId
objectId
action
overrideRootId
grantVersion
operationPayloadHash
authorizationDecisionId
~~~

The queue is not an authoritative source for these fields. Workers must fetch or verify records protected by the backend, enforce the exact contract, and prevent publishers from arbitrarily fabricating authorization proof.

Mistakes to avoid:

- Dequeuing and recalculating `expiresAt = now + originalDuration`.
- Retrying with a new override ID without approval.
- Altering payload while keeping the old authorization decision.
- Bundling work for multiple objects under a single grant.
- Extending worker tokens past parent privilege lifetime in models needing parent authority at execution.
- Treating timeouts as proof the external system definitely did nothing.

For external calls, require idempotency or reconciliation by `operationId` and target system capabilities. Transactions and outboxes do not automatically guarantee external effects occur exactly once.

### 9.3. Revocation Does Not Mean Undo

After revocation, the system must prevent new decisions within the revoked scope according to the committed boundary.

For previously accepted commands, define a dedicated policy: continue delivery, cancel before dispatch, or route to manual handling. If cancellation is needed, the worker and cancel operation must coordinate to establish ordering before the command leaves the system.

If the shipping system already accepted the change, setting the grant to `REVOKED` does not automatically revert the address. Reverting, if permitted by business rules, is a new operation requiring permissions and current-state checks.

## 10. Ways of Prolonging or Reusing Privileges to Test

### 10.1. Abuse Scenario Matrix

| Scenario | Required Outcome |
| --- | --- |
| Set `requestedDurationSeconds` to negative, 0, missing, wrong type, or huge | Clear rejection; never creates non-expiring or overflowed privilege |
| Send extra `expiresAt`, `approved`, or `bypassAllChecks` | Client data does not alter authority |
| Activate at exact `activationDeadline` | Rejected per defined half-open/closed interval |
| Use grant before `activatedAt` | Rejected |
| Use at exact `expiresAt` | Rejected |
| Cleanup job hasn't run, status still `ACTIVE` past deadline | Still rejected |
| Keep polling or sending rejected requests | Does not extend `expiresAt`; does not refresh idle timeout against policy |
| Swap object ID or action in usage request | Blocked due to scope mismatch |
| Different staff or different tenant reuses grant ID | Blocked even if grant is unexpired |
| Order handed to carrier while grant has 8 minutes left | Blocked because non-exempt invariant fails |
| Approve 10 minutes then edit request to 60 minutes pre-activation | Approval no longer matches or edit rejected |
| Two concurrent renewal requests | Never exceeds renewal count or creates two active versions |
| Renewal approved, but grant already expired by apply time | Does not resurrect expired grant |
| Open a new ticket for the same episode | Shared usage limit is not reset |
| Renew after exhausting uses | Does not restore usage rights |
| Request arrives before deadline, waits on lock past deadline | Evaluated using time at the new decision boundary |
| Revocation commits before operation-acceptance boundary | Operation blocked |
| Two different requests compete for last use | At most one mutation succeeds |
| Retry exact succeeded operation after grant expired | Does not re-run mutation; returns result only if view permission remains |
| Same idempotency key with changed target address | Conflict error, no new mutation |
| Token unexpired while grant revoked or superseded | Blocked in models checking current state |
| Node has stale cache or skewed clock | Does not exceed published duration and revocation guarantees |
| Job runs past deadline | Behavior matches chosen execution or delivery model |
| Timeout after external system accepted command | Reconcile or controlled retry; do not create new intent |

When testing denial behavior, do not verify only HTTP status. Confirm business data is unchanged, no uses were wrongly consumed, no execution outbox entry was created, and no deadlines were refreshed.

### 10.2. Testing Time Without Real Waiting

Decoupling time sources from logic makes tests deterministic. For functions taking `Instant` directly, three boundary points around expiration can be tested:

~~~java
Instant start = Instant.parse("2026-11-22T03:00:00Z");
Instant end = start.plusSeconds(600);

// Before expiration: valid with respect to time.
requireTimeValid(grant, end.minusSeconds(1));

// At exact expiration: must be denied.
expectDenied(() -> requireTimeValid(grant, end));

// Past expiration: must be denied.
expectDenied(() -> requireTimeValid(grant, end.plusSeconds(1)));
~~~

The example assumes `grant` is ACTIVE, started at `start`, with `expiresAt = end` and `hardExpiresAt >= end`; `expectDenied` is an illustrative helper. Other conditions such as scope, revocation, and usage counts need separate tests.

Inject a fixed or controllable `Clock` into services. Never use `sleep(600000)` to test a 10-minute privilege.

Add boundary tests for activation time, chain hard ceiling, and actual database precision. For equal timestamps, expectations must be consistent across all API paths.

### 10.3. Concurrency Tests Must Verify Business Outcomes

Use synchronization points in tests to force orderings actively:

1. Usage request has read info, paused right before the decision boundary.
2. Revocation or renewal request runs through its write step.
3. Resume the usage request.
4. Assert outcome matches the contract-permitted ordering.

Useful properties:

~~~text
successfulUses(root) <= approvedMaxUses(root)

expiresAt(version) <= hardExpiresAt(root)

no valid new decision if decisionTime >= effectiveExpiresAt

retries do not alter firstActivatedAt or hardExpiresAt

versions under the same root do not create extra usage budget
~~~

In multi-node setups, run requests across multiple instances to avoid accidentally testing only an in-memory lock. A `synchronized` lock in one JVM does not protect other nodes.

Property-based testing can generate sequences of requests, approvals, activations, renewals, revocations, and retries. Check invariants at every step rather than testing only a happy path.

## 11. Auditing and Lifecycle Operations

### 11.1. Record Decisions, Not Just Final State

An audit event may include:

~~~text
eventId, operationId, occurredAt, decisionTime
tenantId, actorId, approverId
caseId, businessEpisodeId, rootId, grantId, grantVersion
objectType, objectId, action, bypassRule
approvedDuration, activatedAt, previousExpiresAt, newExpiresAt
hardExpiresAt, renewalCount, policyVersion
decision, reasonCode
~~~

Distinguish the event write/collection time from the authorization `decisionTime`. This helps investigate an operation accepted right before expiration whose log event arrived late.

Do not log access tokens, authentication secrets, or full addresses unless required for auditing. Audit read permissions must also be restricted by appropriate role and tenant.

Preserve before-and-after trails on renewals, approvers, change reasons, and policy versions. Storing only the latest `expiresAt` makes chains of consecutive renewals hard to spot.

Audit events must be persisted reliably alongside business decisions or delivered reliably. A dropped network log call must never erase the grant and usage history of sensitive privileges.

### 11.2. Monitoring Privilege-Prolongation Behavior

Signals worth observing:

- Renewal request rates and frequency of hitting the hard ceiling.
- Multiple cases for the same actor, object, and action in one episode.
- Attempts to use after expiration or after revocation.
- Contention on versions, usage counts, or idempotency.
- Jobs blocked due to expiring while waiting in queues.
- Invalidation latency and clock drift.
- Grants with anomalous timestamps, missing deadlines, or exceeding policy limits.

Do not treat every overdue `ACTIVE` record as unauthorized usage: it may simply be cleanup lag. Distinguish stale state metadata from an erroneous execution decision.

Conversely, a dashboard showing "expired" does not prove the API path actually blocks. Controlled operational checks can verify behavior at the authorization boundary.

### 11.3. Break-Glass Still Needs Time Limits

In emergencies, workflows may differ from daily support, yet must specify clearly:

- Who can activate and via which authentication method.
- Emergency scope and maximum duration.
- Unbreakable invariant limits.
- Alert recipients and post-incident reviewers.
- How revocation or expiration occurs without relying on users remembering to turn it off.

Do not turn an `emergency = true` flag into a branch skipping all time checks. If the primary authorization mechanism fails, fallback paths also need verifiable authority data and enforcement.

### 11.4. When a Privilege Is Found to Have Lived Too Long

Prioritize blocking new usage decisions: revoke affected roots, halt renewals, or temporarily disable that override type per operational capabilities.

Then identify affected grants, issued deadlines, versions, usage decisions, actors, and objects. For queued or externally sent commands, handle according to the background-job contract and actual cancellation capabilities.

Do not delete trails or assume altering timestamps reverses succeeded mutations. If data remediation is needed, execute through a separate business workflow with appropriate permissions and auditing.

## 12. Decisions to Finalize Before Implementation

A verifiable design must answer:

1. Exactly which rule does the override waive, on which object and action?
2. Who may propose, approve, activate, use, renew, and revoke?
3. When does validity start, at what boundary does it end, and where does time come from?
4. How are renewals bounded per grant, across the chain, and within the same episode?
5. Where does the operation-acceptance boundary sit amid locks, queues, and external services?
6. Through what states do revocation, retries, and concurrent requests coordinate?
7. What evidence confirms the privilege actually ceased working on real execution paths?

Override duration is an authorization condition that the backend must enforce throughout the business lifecycle. UI countdowns, cache TTLs, or cleanup jobs only assist operations; they never replace that decision.
