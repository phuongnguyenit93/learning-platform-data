# Promotion activation

## 1. Promotion activation is a business decision

In the Promotions chapter, **promotion activation** is the operation that transitions an approved promotion configuration into a state usable by the pricing engine. A single activation can apply discounts to thousands of orders, so this operation must protect execution permissions, the approved content, and consistency under concurrent requests.

This lesson falls within the scope of business logic security: preventing approval bypass, discount modification after approval, activation outside the assigned scope, and duplicate side effects on request retries. The focus is on business invariants, state machines, object-level authorization, transactions, and idempotency.

After this lesson, learners should be able to:

- Write invariants that define when a promotion is allowed to be activated.
- Bind an approval decision to the exact configuration version.
- Design an activation command with per-promotion authorization checks.
- Handle concurrent activations, scheduled runs, and retries without creating additional business side effects.
- Identify test scenarios designed to break the activation workflow.

### 1.1. Distinguishing three operations commonly called “activate”

| Operation | Typical actor | Business outcome |
| --- | --- | --- |
| Program activation | Authorized operations staff or scheduler | A promotion version is put into operation |
| Claiming an offer, saving a code, or enrolling | Customer | Grants an entitlement to an offer for a customer if required by policy |
| Applying an offer to an order, also called redemption | Pricing or ordering service | Calculates the discount, reserves, or consumes quota |

This lesson focuses on the first row. A customer successfully claiming a code does not allow them to change the program state. An activated program also does not mean every order is eligible for a discount.

### 1.2. Running scenario

Enterprise A prepares the `WELCOME15` program, configuration version 7:

| Attribute | Approved value |
| --- | --- |
| Tenant | Enterprise A |
| Scope | Web channel, designated product group |
| Customer condition | New customer as defined by the system |
| Discount | 15%, capped at 100,000 VND per order |
| Minimum order value | 500,000 VND before discount, based on the specified calculation basis |
| Campaign budget | 50,000,000 VND |
| Schedule | From 00:00 on 2026-12-01 until before 00:00 on 2026-12-08, timezone Asia/Ho_Chi_Minh |
| Creator and approver | Two different people per the example policy |

These numbers and policies are hypothetical for illustration. A production product must lock down the definition of new customer, monetary calculation basis, rounding mode, and stacking policy before allowing activation.

If someone changes the discount to 90% after approval, then calls the proper activation API using a valid staff account, the request can still cause financial loss. Successful login and valid JSON do not prove that the activation decision is valid.

## 2. Threat model of the activation flow

Consider external customers, staff with limited permissions, and misconfigured internal jobs. Never assume a request from an admin UI, queue, or scheduler has already passed business controls.

| Abuse method | Vulnerability condition | Impact |
| --- | --- | --- |
| Calling the API directly while the program is still in DRAFT | Backend only hides the activate button in the UI | Approval bypass |
| Swapping the program ID or tenant | Only checking a generic role such as MARKETING | Activating another unit's promotion |
| Modifying the discount after approval | Approval is bound to the program ID, not the version | Running configuration differs from the approved content |
| Sending `approved=true`, `force=true`, or `status=ACTIVE` | Binding the entire request into the entity | Client dictates the business state |
| Sending concurrent bursts of requests or using multiple idempotency keys | No unique constraint for the initial activation | Creating duplicate reservations, events, or notifications |
| Re-running an old job after a schedule edit | Job carries old configuration without re-validating | Activating a superseded version or time window |
| Concurrently activating multiple campaigns | Checking shared limits with unsynchronized queries | Exceeding budget or active campaign limits |
| Replaying an activation event after suspension | Consumer only inspects the event type | Cache or downstream service brings the offer back |

Rate limiting reduces request volume but does not fix a flaw that allows a syntactically valid request to violate business rules.

## 3. Write business invariants before writing the endpoint

A **business invariant** is a condition the system must preserve across all relevant data write paths. For an initial activation command, the following invariants can be established:

| ID | Invariant | Enforcement point |
| --- | --- | --- |
| I1 | The actor is authorized to activate the specific promotion, tenant, and operational scope | Authorization policy combined with object query |
| I2 | Only allowed source states can transition to ACTIVE | Domain service and conditional update |
| I3 | The activated version is the exact approved version whose approval has not been revoked | Version record and approval decision |
| I4 | The creator cannot self-approve if policy requires separation of duties | Approval workflow and pre-activation check |
| I5 | Configuration satisfies business bounds: discount rate, discount cap, scope, time window, and currency | Server-side configuration validator |
| I6 | Decision time falls within the effective window when activating immediately | Trusted clock and time condition |
| I7 | A version has at most one initial activation record | Unique constraint on business key |
| I8 | Retrying the same intent does not create additional business side effects | Idempotency combined with transaction |
| I9 | State change, activation record, audit, and outbox commit or roll back together | Database transaction |
| I10 | Limits shared across multiple promotions are not exceeded under concurrency | Locks or consistency mechanism on shared resources |

Not every system requires two approvers or reserving the entire budget upfront. These are policy choices that must be explicitly decided. Once chosen, every activation path must enforce them uniformly.

A concise expression for the activation condition:

```text
canActivate(actor, promotion, version, decisionTime) =
    authorized(actor, promotion, ACTIVATE)
    AND promotion.state IN {APPROVED, SCHEDULED}
    AND version.id = promotion.currentConfigVersion
    AND approval.isValidFor(version)
    AND configurationIsAcceptable(version)
    AND version.startsAt <= decisionTime < version.endsAt
    AND sharedLimitsAllowActivation(version)
```

`canActivate` must be evaluated on data protected against concurrent modification. Reading data, validating it, and then updating on a state that has since changed can still violate invariants.

## 4. Modeling the lifecycle with a state machine

A state machine for the illustrative flow:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit for approval
    PENDING_APPROVAL --> APPROVED: Approve exact version
    PENDING_APPROVAL --> DRAFT: Reject or edit config
    APPROVED --> DRAFT: Create new config version
    APPROVED --> SCHEDULED: Schedule approved version
    APPROVED --> ACTIVE: Activate within effective window
    SCHEDULED --> DRAFT: Change config or schedule
    SCHEDULED --> ACTIVE: Scheduler re-validates and activates
    ACTIVE --> SUSPENDED: Suspend
    ACTIVE --> EXPIRED: Expire
    SUSPENDED --> EXPIRED: Expire
    DRAFT --> CANCELLED: Cancel
    APPROVED --> CANCELLED: Cancel
    SCHEDULED --> CANCELLED: Cancel
```

| State | Meaning in the model | Initial activation command |
| --- | --- | --- |
| DRAFT | Configuration is being authored | Reject |
| PENDING_APPROVAL | Awaiting approval decision | Reject |
| APPROVED | Current version has been approved | Accept if remaining conditions are met |
| SCHEDULED | Scheduled for the exact version | Accept when time arrives and job is still valid |
| ACTIVE | Already has an initial activation | Do not create another activation |
| SUSPENDED | Temporarily suspended | Do not use initial activation command to reopen |
| EXPIRED or CANCELLED | No longer effective or cancelled | Reject |

If the product allows resuming a promotion from SUSPENDED, a separate `resume` command with explicit policy is required. This command preserves history and consumed counters, and re-validates the schedule, approval, and budget; it must not be treated as a new activation that resets quotas.

Editing business content while in APPROVED or SCHEDULED creates a new version and returns the workflow to DRAFT. Any scheduled job for the old version must become invalid. In this model, an ACTIVE configuration must not be edited in place; changes require a separate controlled version-replacement workflow.

Enforcing server-side sequencing and binding execution authorization to actual data are principles described in [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html). The state machine above is an illustrative design for the promotion domain, not a mandatory OWASP lifecycle.

## 5. Approval must bind to a specific configuration

### 5.1. Separating content version and state revision

Two concepts should be separated:

- `configVersion`: version of business content, such as discount rate, product group, budget, schedule, and stacking policy.
- `stateRevision`: sequential change number of the orchestration root, incremented on approval, scheduling, activation, cancellation, or switching the pointer to a new configuration.

A state change may leave `configVersion` unchanged. Conversely, changing the discount from 15% to 20% must create a new `configVersion`, even if the program name stays the same.

An approval can be stored as:

```text
ApprovalDecision
  tenantId
  promotionId
  configVersion = 7
  configurationDigest
  decision = APPROVED
  approvedBy
  approvedAt
  revokedAt
  approvalPolicyVersion
```

`configurationDigest` is an additional checksum over a server-generated canonical representation of the content. It does not replace the approval record, authorization, or version immutability. Never accept a client-supplied digest as proof of approval.

### 5.2. What needs to be inside the approved content

At a minimum, specify the discount rate, discount cap, calculation basis, rounding rule, currency, schedule, tenant, channel, customer condition, product scope, budget, and stacking rules.

Pay special attention to indirect references. If a version only points to “product group X” while members of X can be freely modified, the effective behavior may differ from the time of approval. One of these approaches must be chosen:

- Snapshot the member list or pin the version of the product group upon approval.
- Allow dynamic groups, but explicitly approve the dynamic rule, impact limits, and permission controls over editing the group.

Similarly, if the base price comes from the current catalog, approve the calculation rule over current prices rather than falsely claiming that all future monetary amounts are frozen.

### 5.3. Preventing races between edit, approval revocation, and activation

Vulnerable example:

```text
T1: Reads version 7 as approved.
T2: Modifies discount to 90% on the same record.
T1: Sets state to ACTIVE based on the stale check result.
```

Protection in the lesson's model:

1. Stored configuration of a version is immutable; editing content creates a new version.
2. Every command that changes the config pointer, approves, revokes approval, schedules, or activates locks the same promotion root record before deciding.
3. After acquiring the lock, the activation command reloads the current version and approval, then compares them against the requested version.
4. If the edit command wins first, activation is rejected because the version or state changed. If activation wins first, the edit command must not overwrite the ACTIVE configuration via the draft-edit path.

If only the activation endpoint locks the record while the approval-revocation endpoint takes another path, the protection protocol remains incomplete.

## 6. Object-level authorization and API contract

### 6.1. Checking both action and scope

A staff member with a marketing role is not necessarily authorized to activate every campaign. Authorization decisions must check:

- Authenticated identity and the `PROMOTION_ACTIVATE` action permission.
- The tenant the identity is permitted to operate on in the current session.
- Whether the promotion belongs to that tenant.
- The branch, brand, channel, or market region the actor is authorized to manage.
- Authority limits on discount rate, budget, or risk tier if defined by policy.

Tenant context must be verified by the server from membership relationships and access policies. An `X-Tenant-Id` header is only a client tenant selection, not proof of permission to access that tenant.

Object queries must always include tenant scope:

```sql
SELECT *
FROM promotion_root
WHERE tenant_id = :authorized_tenant_id
  AND promotion_id = :promotion_id
FOR UPDATE;
```

Unpredictable IDs do not replace authorization. Depending on anti-enumeration policy, out-of-scope objects may be returned as non-existent; the system should still record the denial reason in appropriate internal logs.

### 6.2. Using dedicated commands, not accepting arbitrary entities

An immediate activation contract can be:

```http
POST /admin/promotions/pr_42/activate
Authorization: Bearer <access-token>
Idempotency-Key: 06f67ff6-72bc-4f8f-8b32-38db14385ed2
Content-Type: application/json

{
  "expectedConfigVersion": 7,
  "expectedRevision": 12
}
```

The two `expected...` fields represent the version the caller believes they are operating on, not the source of truth. The server compares them against current data. Scheduling should have a separate command to validate the target time and persist the schedule for the exact version.

The activation DTO has no `discountPercent`, `approvedBy`, `tenantId`, `budgetRemaining`, `status`, or `force`. The server derives business values from managed data. Out-of-contract fields should be rejected rather than silently bound into the entity.

For admin interfaces using session cookies, CSRF protection is required on state-changing commands. This control complements object-level authorization and business invariants.

### 6.3. The scheduler is a bounded principal

A job only needs to carry identifying keys, the config version, schedule ID, and necessary tracing data. At execution time, the scheduler uses a service identity with defined permissions and scope, reloads the object, verifies the schedule has not been cancelled, and invokes the same activation domain service.

Do not accept `approved=true` from the job payload as proof of approval. A stale job, duplicate job delivery, or overly broad system account can cause the exact same class of vulnerabilities as a user request.

## 7. Transactions must protect the entire decision

### 7.1. Anti-pattern: check-then-act

```java
// Vulnerable example; do not use as an implementation pattern.
Promotion p = repository.findById(id);
if (p.isApproved()) {
    repository.markActive(id);
    messageBus.publish(new PromotionActivated(id));
}
```

This flow omits tenant, object-level authorization, approved version, and time validity. Between `findById` and `markActive`, data may have changed. If the update succeeds but publishing fails, the state and event subscribers also diverge.

### 7.2. An appropriate transaction boundary

When activation data resides in a single database, the following sequence can be used:

```text
Authenticate request and determine authorized tenant
  → Begin transaction
  → Claim idempotency request key
  → Lock promotion_root by tenant + promotionId
  → Check current object-level authorization
  → If a valid completed retry result exists, return the stored result
  → Check version, state machine, and approval
  → Lock/check shared resources if any
  → Obtain decision time from trusted source
  → Validate effective window and configuration
  → Insert activation + conditionally update state
  → Write audit + outbox + idempotency result
  → Commit
  → Return result to caller
```

PostgreSQL's `SELECT ... FOR UPDATE` locks selected rows to prevent conflicting updates or locks until the transaction ends. It does not automatically lock related records or rows that do not yet exist. Therefore, the root row and shared resources requiring protection must be explicitly locked. See [PostgreSQL 18 — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

Write paths must follow the same lock ordering to reduce deadlock risk. When acquiring multiple locks of the same kind, sort keys in a deterministic order. Retrying a deadlock error must rerun the entire transaction with a bounded retry count, not merely repeat the final statement.

Do not call email services, message brokers, or external APIs while holding locks and expect a database rollback to undo those external effects.

### 7.3. Conditional updates still require checking the row count

```sql
UPDATE promotion_root
SET state = 'ACTIVE',
    state_revision = state_revision + 1,
    activated_at = :decision_time
WHERE tenant_id = :tenant_id
  AND promotion_id = :promotion_id
  AND current_config_version = :expected_config_version
  AND state_revision = :expected_revision
  AND state IN ('APPROVED', 'SCHEDULED');
```

Exactly one row must be updated. If zero, stop and roll back changes from the new execution; do not proceed to emit events as if activation succeeded.

This SQL statement is a state and version guard layer. It does not by itself prove that approval is valid or that the caller is authorized. Those conditions must be checked and protected within the same transaction protocol.

### 7.4. Permissions revoked mid-flight

“Checking current permissions” needs an unambiguous operational meaning. If permissions are checked from long-lived tokens or stale caches, a user whose permissions were revoked may still operate for a window of time.

If revocation must take strict effect at the decision point, membership or policy data must participate in the same consistency mechanism: for example, locking the permission record in the database and requiring the revocation path to use a compatible lock. If the authorization system is an external service, define data freshness bounds, decision points, and appropriate versioning/invalidation mechanisms; a local transaction cannot by itself resolve cross-service races.

## 8. Idempotency and business uniqueness are two defense layers

### 8.1. Distinguishing a retry from a new intent

A caller may fail to receive a response even though the transaction committed. Retrying with the same idempotency key helps the server recognize it as the same intent.

The lookup key should include:

```text
(tenantId, actorId, operation, idempotencyKey)
```

`operation` here is the command type, such as `PROMOTION_INITIAL_ACTIVATE`. The server-generated fingerprint must include the method, canonical path or object ID, tenant, and semantic parameters such as the two version fields. Do not include the current wall-clock time in the fingerprint, since a retry seconds later is still the same request.

| Scenario | Handling |
| --- | --- |
| Same key, same fingerprint, already succeeded | After checking current read access, return the stored result |
| Same key, different fingerprint | Reject as conflict; do not modify business data |
| Same key, first request not yet finished | Wait with a bound or return retry status per contract; do not run side effects concurrently |
| Different key, same promotion and already activated version | Business unique constraint prevents creating a new activation |
| Key expired beyond retention window | Still must check state and business lock before creating side effects |

[Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests) illustrates using keys to replay requests and compare parameters. Key scope, error persistence, and retention duration in this lesson are contracts of the promotion service, not assumed to match Stripe.

### 8.2. An atomic result-persistence pattern

A `command_result` table with a unique key on the scope above can be used. Within the same business transaction:

1. Attempt to insert a row for the key via `INSERT ... ON CONFLICT DO NOTHING` and track whether the insert succeeded.
2. For duplicate requests, read and lock the existing row; verify the fingerprint.
3. For new requests, execute activation and populate the success response before committing.
4. If execution fails, roll back both the new key row and business data.

In this commit-only-success-result model, an incomplete new key row is never committed separately. Duplicate requests must have a lock-wait timeout, and if the prior request rolls back, re-attempt claiming the key. Never read an incomplete result and return success.

Do not catch a unique violation and continue executing SQL within a failed PostgreSQL transaction. Use `ON CONFLICT`, an appropriate savepoint, or open a fresh transaction depending on the chosen design.

Result replay happens before checking `expectedRevision` for a new command: the first activation already incremented the revision, yet a valid retry of the same intent must still receive the success result. However, authentication and current authorization on the object must be checked before replaying data to the caller.

### 8.3. Business locks exist independently of idempotency keys

Example constraints for the initial activation table:

```sql
-- Assumes promotion_version has a unique key
-- (tenant_id, promotion_id, config_version) and immutable content.
CREATE TABLE promotion_activation (
    activation_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    promotion_id UUID NOT NULL,
    config_version BIGINT NOT NULL,
    activated_by UUID NOT NULL,
    activated_at TIMESTAMPTZ NOT NULL,
    state_revision BIGINT NOT NULL,
    CONSTRAINT uq_initial_activation
        UNIQUE (tenant_id, promotion_id, config_version),
    CONSTRAINT fk_activation_version
        FOREIGN KEY (tenant_id, promotion_id, config_version)
        REFERENCES promotion_version
            (tenant_id, promotion_id, config_version)
);
```

Including tenant in the foreign key prevents linking one tenant's activation to another tenant's version. The unique constraint preserves the single-initial-activation invariant even when callers use different keys or idempotency records have been purged.

This is only the illustrative schema portion for activation. Tables for configuration, approvals, command results, audit, and outbox must be defined separately before running the example above.

Intrinsic constraints such as `starts_at < ends_at`, non-negative amounts, or percentage bounds can use `CHECK` and `NOT NULL`. Multi-row total budget rules or actor permissions should not be modeled as a simple `CHECK`. See constraint scopes in [PostgreSQL 18 — Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html).

## 9. Java pseudocode for the application service

The following example is **design-oriented pseudocode**, not a standalone compilable Java class. Helpers for transactions, locking, authorization, and idempotency must be implemented according to the explained contracts. `tx.required` returns the result to the caller only after a successful commit.

```java
ActivationResult activate(Principal actor,
                          AuthorizedTenant tenant,
                          UUID promotionId,
                          ActivateCommand command,
                          String idempotencyKey) {
    validateRequestShape(command, idempotencyKey);
    requireAuthenticated(actor);
    requireTenantMembership(actor, tenant);

    RequestFingerprint fingerprint = fingerprintOf(
        "PROMOTION_INITIAL_ACTIVATE", tenant.id(), promotionId, command);

    return tx.required(() -> {
        CommandSlot slot = commandResults.claimOrLoadForUpdate(
            tenant.id(), actor.id(), "PROMOTION_INITIAL_ACTIVATE",
            idempotencyKey, fingerprint);

        PromotionRoot root = promotions.lockByTenantAndId(
            tenant.id(), promotionId).orElseThrow(NotFound::new);

        authorization.requireActivateNow(actor, tenant, root);

        // Helper replays only if fingerprint matches; creates no new side effects.
        if (slot.hasCompletedResult()) {
            return slot.savedActivationResult();
        }

        root.requireConfigVersion(command.expectedConfigVersion());
        root.requireRevision(command.expectedRevision());
        root.requireInitialActivationSourceState();

        PromotionVersion version = versions.loadImmutable(
            tenant.id(), promotionId, root.currentConfigVersion());
        ApprovalDecision approval = approvals.loadFor(version.key());
        approval.requireValidFor(version);
        approvalPolicy.requireSeparationOfDuties(version, approval);

        // All commands contending for the same limits must follow the same locking protocol.
        SharedLimits limits = sharedLimits.lockFor(version);
        configurationPolicy.validate(version);

        Instant decisionTime = databaseClock.currentInstant();
        version.requireEffectiveAt(decisionTime);
        limits.requireCanActivate(version);

        Activation activation = activations.insertInitial(
            root, version, actor.id(), decisionTime);
        limits.recordActivationIfRequired(activation, version);

        long newRevision = promotions.markActiveConditionally(
            root, command, activation, decisionTime); // requires exactly 1 row

        audit.appendActivation(actor, root, version, approval,
                               activation, newRevision, decisionTime);
        outbox.appendActivated(activation, newRevision);

        ActivationResult result = ActivationResult.from(
            activation, newRevision);
        commandResults.complete(slot, result);
        return result;
    });
}
```

Key points to uphold during implementation:

- `claimOrLoadForUpdate` verifies the fingerprint both when a result already exists and when contending on the key.
- `requireActivateNow` checks the actor's permission on the tenant-loaded object, not merely a role annotation on the controller.
- Approvals may only be modified or revoked via write paths that lock the same `promotion_root`; saved configuration versions are never mutated in place.
- `insertInitial`, limit updates, state transition, audit, outbox, and request result share the same connection/transaction.
- If an error occurs after inserting the activation, the entire transaction must roll back. A commit failure must also never return a success response.
- Never send events or emails directly inside transaction helpers.

If using Spring, ensure the transaction mechanism is actually active at the call site and relevant exceptions trigger rollback as configured. Method naming or adding annotations does not substitute for verifying application transaction boundaries.

## 10. Time, schedules, and shared limits

### 10.1. Defining the time window as a half-open interval

Use the convention:

```text
startsAt <= decisionTime < endsAt
```

The instant equal to `startsAt` is allowed; `endsAt` is not. Store timestamps as instants; business timezones are used when entering, interpreting, and displaying schedules. Never use the user's device clock to grant activation permission.

Obtain `decisionTime` after acquiring locks that may wait, right before updating the decision. In PostgreSQL, `CURRENT_TIMESTAMP`/`now()` reflects the transaction start time, whereas `clock_timestamp()` reflects real wall-clock time at invocation. Transactions that wait long on locks may need the latter for validity decisions. See [PostgreSQL 18 — Current Date/Time](https://www.postgresql.org/docs/18/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

Specify the decision point: for example, checking validity immediately prior to state update. Do not claim that checking time at the start of a transaction guarantees commit happens before `endsAt`. The discount application flow must still re-validate the effective window at pricing time.

### 10.2. Delayed or replayed schedulers

If a job arrives late and `decisionTime >= endsAt`, the system does not activate, even if the original schedule was valid. If a job arrives early, wait or reschedule per contract. If the program was cancelled, replaced by a new version, or had approval revoked, the stale job must be rejected.

Jobs may use a stable key derived from `scheduleId` for retries. The activation unique constraint is still necessary because a schedule might be dispatched across multiple jobs or different keys.

### 10.3. Locking one promotion does not protect cross-promotion limits

Suppose a channel may run only one exclusive promotion at a time. Two transactions lock two different promotions, both count zero ACTIVE promotions, and both activate. Per-promotion locking cannot prevent this race.

A shared coordination row keyed by `(tenant, channel, exclusiveGroup)` can be locked, checked, and updated within the same transaction. Every path that grants or releases that right must follow the same protocol. If future time intervals must be reserved, check interval overlaps rather than merely counting current active states.

The same applies to budgets: determine whether activation pre-reserves budget or merely enables a consumption cap. If pre-reserving, record the reservation atomically and do not create a second reservation on retry. If not pre-reserving, do not describe activation as guaranteeing funds remain for all future discounts; the redemption flow must control budget consumption separately.

## 11. Event publishing and post-activation protection

### 11.1. Outbox avoids gaps between commit and publish

In this lesson's design, a single transaction atomically writes:

```text
promotion_root → ACTIVE
promotion_activation → new activation
audit → activation decision
outbox → PromotionActivated
command_result → success response
```

An outbox worker publishes events after commit. If publishing succeeds but the worker stops before marking the entry sent, the event may be redelivered. Consumers therefore must deduplicate by `eventId`, and recording processed status must be atomic with the local state changes the consumer makes.

If a consumer calls an external service, idempotency or corresponding reconciliation on the external side effect is required. A local “processed” table does not by itself guarantee an email or external API is invoked only once.

Useful payload fields include `eventId`, `tenantId`, `promotionId`, `configVersion`, `activationId`, `stateRevision`, and decision timestamp. Omit unnecessary personal data and do not treat an event as an authorization decision for subsequent commands.

### 11.2. Preventing stale events from reviving a program

Suppose the actual sequence is:

```text
revision 13: ACTIVE
revision 14: SUSPENDED
```

If a consumer receives revision 14 first and later receives revision 13, it must not overwrite the cache back to ACTIVE. Consumers must inspect revisions and handle duplicates, stale messages, or gaps according to the chosen protocol. When required state is missing, reload authoritative state rather than guessing from a single event.

Even if a job transitioning to EXPIRED is delayed, the pricing engine must reject requests once time has expired. Persisted state and caches are only part of the decision data.

### 11.3. Activation does not replace checks at redemption

When calculating discounts for an order, the system must still verify that the program is currently effective, the applicable version, customer, products, order value, discount cap, budget, and stacking rules. Discount amounts are calculated server-side; never trust client-supplied `finalPrice` or `discountAmount`.

During an emergency suspension, define the impact on in-flight reservations or already-locked prices. The system needs a policy for stale cache data and an authoritative check source at the offer commitment point. Merely writing SUSPENDED in the admin UI does not guarantee every downstream component stops applying immediately.

## 12. Error contracts and retry responses

A convention that can be used:

| Case | Illustrative HTTP | Business code |
| --- | --- | --- |
| Unauthenticated | 401 | `AUTHENTICATION_REQUIRED` |
| Unauthorized on object | 403 or 404 per existence-hiding policy | `PROMOTION_ACCESS_DENIED` or `NOT_FOUND` |
| Invalid state or version | 409 | `INVALID_ACTIVATION_STATE`, `STALE_PROMOTION_VERSION` |
| Same key, different request | 409 | `IDEMPOTENCY_KEY_REUSED` |
| Outside activation window or policy violation | 422 | `ACTIVATION_WINDOW_INVALID`, `PROMOTION_POLICY_REJECTED` |
| Already activated by another intent | 409 | `PROMOTION_ALREADY_ACTIVATED` |
| Transaction rolled back due to transient contention | 503 per service retry contract | `ACTIVATION_RETRY_REQUIRED` |

These HTTP codes are design choices and must be consistent across the API. Never return stack traces, other tenants' data, or approval details to unauthorized callers.

Retrying with the exact key may receive the original success response even if the current state is now SUSPENDED. That response must reflect the completed command outcome, such as `activationId`, `configVersion`, `activatedAt`, and `revisionAtActivation`; to inspect current state, callers use a read-state API. Never interpret a replayed response as reopening the promotion.

## 13. Testing logic attack scenarios

The following scenarios are a test plan for implementation. They are not a claim that the pseudocode in this lesson has been executed or passed tests.

| Scenario | Setup or action | Expected observation |
| --- | --- | --- |
| Bypass approval | Call activate in DRAFT and PENDING_APPROVAL | Rejected; no activation, reservation, or activation event |
| Forge internal parameters | Add `approved=true`, `status=ACTIVE`, `force=true` | Fails contract validation and server checks |
| Cross-tenant access | Use tenant A actor with tenant B promotion | Not activated and no tenant B data leaked |
| Out-of-scope within same tenant | Actor only manages web channel, requests another channel | Rejected by object-level authorization |
| Wrong version approval | Version 7 approved, version 8 is draft | Version 8 does not inherit version 7 approval |
| Separation-of-duties violation | Creator self-approves when policy forbids it | Cannot reach an activatable state |
| Approval revocation | Revoke before activate obtains decision authority | Does not activate on invalidated decision |
| Concurrent configuration edit | Block two transactions at lock point, contend edit and activate | Outcome follows valid ordering; unapproved config never runs |
| Retry after lost response | Commit first call then simulate disconnect; resend same key | Same activationId, no extra business records |
| Same key, different payload | Change `expectedConfigVersion` or target object | Key conflict, no new side effects |
| Two requests with same key | Use barrier for two transactions reaching key claim together | Single execution; second receives result or wait response per contract |
| Two different keys | Two requests for same promotion and version | Only one initial activation and one quota grant effect |
| Time boundary edges | Test just before start, at start, just before end, and at end | Matches `start <= t < end` convention |
| Lock wait exceeds window | Request arrives before end but acquires lock after end | Does not use stale clock to allow activation |
| Stale or redelivered job | Cancel schedule/change version then re-deliver job | Does not activate wrong version or duplicate effects |
| Shared limit contention | Two promotions contend for last exclusive slot or reservation | Does not exceed defined limit |
| Mid-transaction failure | Inject failure after activation insert or before outbox write | No partial success state remains |
| Duplicate or out-of-order consumer | Replay ACTIVE after SUSPENDED with higher revision | No duplicate effects, does not revive program |
| Revoked permission | Revoke membership/permission per defined decision point | Matches revocation effectiveness contract, including request replay |
| Idempotency record cleanup | Purge expired key per policy then send similar intent | Business constraint still prevents second activation |

For concurrency tests, use two independent connections or transactions and barriers/latches to control ordering. Do not rely on random `sleep` calls and conclude there is no race condition.

Do not check status codes alone. After each scenario, verify root state, running version, activation count, reservations, success audit, outbox, and idempotency results. Denial logs may exist even when the business transaction rolls back; distinguish them from audits confirming successful activation.

A useful property to assert across multiple operation sequences:

```text
For every tenant, promotion, and configVersion:
    initial activation record count <= 1

For every committed initial activation:
    a valid approval decision exists for the exact version at decision time
    a corresponding success audit exists
    a corresponding outbox event exists
    shared limits are not exceeded under chosen policy
```

When using a mock clock in tests, ensure application and database time sources are jointly controlled per test design, or design integration tests against a single observable time source.

## 14. Audit and incident response

A successful activation audit should contain enough data to answer who put which configuration into operation and under which approval decision:

- Actor or service identity, tenant, and promotion.
- Configuration version, approval decision reference, and relevant policy version.
- Before/after state, revision, activationId, and decision timestamp.
- Request/job correlation ID; idempotency reference handled per logging policy.

Audit records must restrict modification/deletion and have appropriate retention policies. Never log access tokens, session cookies, or full sensitive payloads.

Signals worth monitoring include repeated activations from DRAFT, wrong tenant attempts, key reuse with different payloads, spikes in version conflicts, out-of-schedule job activations, config changes immediately prior to launch, and outbox/cache lag exceeding operational thresholds.

During an incident, suspending a program is a state transition requiring authorization, audit, and state propagation just like other commands. Investigation workflows must distinguish committed activations, retried requests, and replayed events to avoid misinterpreting them as multiple independent campaigns.

## 15. Design takeaways

Safe activation is the decision allowing **the right principal** to put **the right approved version** into operation **at the right time**, within a process that preserves declared limits.

A complete design connects defense layers together: a state machine defines valid transitions; object-level authorization restricts actors; immutable versions preserve approved content; transactions and database constraints handle contention; idempotency handles retries; and outbox plus revisions keep downstream systems aligned with committed history.

Finally, activation only enables a promotion for use. Granting discounts on individual orders still requires checking eligibility, time windows, and quotas in the offer application flow.
