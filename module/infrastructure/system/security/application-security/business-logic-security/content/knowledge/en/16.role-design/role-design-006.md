# Role removal policy

## 1. Removing a role removes an authority source

**Role removal policy** defines when a role must be removed, who is authorized to perform it, which grant source is revoked, when it takes effect, and how the system prevents old permissions from continuing to be used.

Deleting a row from a role-assignment table does not guarantee the user immediately loses permissions. Permissions may persist in tokens, sessions, caches, groups, inherited roles, direct grants, or already-queued jobs.

This lesson belongs to the **Role Design** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The focus is on revoking permissions while preserving business invariants, object-level permissions, state machines, transactions, idempotency, and audit evidence.

Running example: An holds `PURCHASE_REVIEWER` in project P1. When An changes duties, binding B1 must be revoked. The system must be able to answer:

- Is the exact binding B1, exact person, and exact tenant/project being removed?
- Does An still have another approval-grant path in P1?
- How are old tokens and sessions handled?
- If An is currently approving an order, up to which milestone may that operation complete?
- Do past decisions and scheduled jobs remain valid?
- What evidence confirms the revocation was actually enforced?

The goal is not merely updating an admin screen. The goal is changing effective authority under a verifiable contract.

## 2. Distinguishing operations often lumped together as “delete role”

| Operation | Changed target | What does not happen automatically |
|---|---|---|
| Revoke one role binding | Role grant link for one principal in one scope | Does not auto-revoke all other grants of that principal |
| Remove person from group | One membership source | Does not auto-delete direct bindings or other groups |
| Remove permission from role definition | Capabilities of holders using that definition | Does not necessarily affect other definition versions or direct grants |
| Retire a role definition | Ability to keep granting/using a role per lifecycle policy | Does not auto-complete fan-out or revoke tokens everywhere |
| Lock principal or tenant membership | System/scope participation rights | Does not auto-undo committed business side effects |
| Logout or invalidate session | One or more sessions | Does not implicitly invalidate all credentials in other apps |
| Revoke token | Related credential or authorization grant | Does not by itself determine all current object permissions |

State explicitly which operation is being performed. An API `removeRole(userId, roleName)` is ambiguous if the same user holds that role from multiple sources and multiple projects.

A binding-revocation API should accept the stable ID of the binding and verify tenant, principal, and scope from server data. If business requires “stop all of An's approval capability in P1,” that is a broader requirement: identify and process all matching grant paths, or apply a ban/lock with explicit semantics.

### 2.1. Revoking a source does not equal revoking an effective capability

An may receive approve via:

```text
B1: reviewer role granted directly in P1
B2: group FinanceReviewers bound to role in P1
G3: direct approve grant on a specific order
```

Revoking B1 only stops B1 from contributing permissions. B2 or G3 may still permit the same action. The system must not report “all approve permissions lost” after processing only one source.

This does not mean B2/G3 must always be deleted alongside B1. It means revocation targets and effective-permission outcomes must be distinguished to avoid under-revoking or over-revoking.

## 3. Defining the policy before implementation

### 3.1. When must a role be removed?

Common triggers include role changes, project/tenant transfers, end of delegation, expiration, disabled principal, reviews uncovering over-provisioning, or incidents requiring access cutoff.

Distinguish routine revocation from emergency revocation. Routine cases may require handing off work; emergency cases may require blocking first and handling backlog afterward. Never let handoff rules force keeping sensitive permissions on a suspected compromised account.

Reviewing and removing no-longer-needed permissions prevents access from accumulating beyond current duties. This is part of least-privilege and privilege-creep control discussed by OWASP. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 3.2. What must a policy answer?

| Topic | Decision needed |
|---|---|
| Target | Revoke one source, one capability within a scope, or lock the whole principal? |
| Authority | Who may revoke which binding, in which scope, and may one revoke one's own role? |
| Effective time | Measured from source commit, when execution points observe the change, or another milestone? |
| In-flight requests | Checked at intake, at write point, or also before external side effects? |
| Credentials and caches | What must be invalidated, and by what freshness mechanism? |
| Backlog work | Reassign, cancel, pause, or continue under separately defined service permissions? |
| Historical decisions | Preserve facts that occurred; must permission to use unexecuted outcomes be invalidated? |
| Evidence | Which actor, binding, reason, version, timestamp, and propagation state are stored? |
| Infrastructure errors | When freshness cannot be verified, which actions must stop? |

### 3.3. Sample invariants for the example

```text
After B1 is revoked at the authoritative source,
B1 must not contribute grants to new decisions
beyond the delay window permitted by policy.

For sensitive write paths using the serialization mechanism below:
no business transaction relying on stale B1
commits after the transaction revoking B1 has committed.

Revoking B1 does not rewrite committed decision history.

Retrying the same revocation does not resurrect the binding,
produce additional authority changes, or alter the original timestamp.
```

The second invariant applies only to operations actually participating in the shared protocol. It does not implicitly cover external services, cached read paths, or an already-accepted effect waiting for delivery.

## 4. Defining effective milestones and delay commitments

### 4.1. Do not use a single “success” label for every stage

There are at least three milestones:

1. **Request accepted:** the system accepted the revocation command but may not have persisted changes at the source yet.
2. **Persisted at source:** the binding transitioned state and the authority version committed durably.
3. **Enforcement commitment met:** access paths covered by the contract have blocked the old permission or verified against the appropriate version.

If the API merely enqueues revocation, the response must reflect pending status. If the API confirms the source updated, do not overclaim that every token and every node already knows without a mechanism proving it.

### 4.2. Two common commitments

- **Bounded delay:** old permissions may still be usable within a defined maximum window, after which execution points must have sufficiently fresh data or stop allowing.
- **Serialized with sensitive write paths:** revocation and actions share a control barrier; commit order establishes a clear boundary like the invariant above.

For bounded commitments, a single TTL alone does not prove system-wide timing. Account for token layers, caches, replicas, event delivery, and isolated nodes. A node that continues allowing with stale data indefinitely has no real revocation bound.

RFC 7009 also notes possible propagation delays between servers when tokens are revoked. Internal role revocation needs its own contract rather than assuming global guarantees just because a token-revocation endpoint exists. [RFC 7009: OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.1).

### 4.3. An earlier-arriving request does not necessarily execute first

An approval request arriving at the API before a revocation request, yet waiting for a lock, should not pass merely thanks to an earlier arrival timestamp unless policy explicitly defines that and provides corresponding protections.

In this lesson's transaction model, order is determined by locks at the authority source and commits—not by client-claimed timestamps or packet arrival order at a load balancer.

## 5. How tokens, sessions, and caches retain permissions

### 5.1. A valid credential does not guarantee current permissions

A validly signed access token can contain a snapshot of roles at issuance time. A resource server checking only signature and token expiry will not automatically learn that a binding was revoked afterward.

Changing roles in the database does not alter the bytes of a token held by a client. Appropriate validity or freshness checks are needed, along with deciding whether to terminate sessions, block refresh, or revoke related credentials.

| Mechanism | Effect | Limitation to design for |
|---|---|---|
| Server-side session invalidation | Blocks sessions managed by that server | Does not automatically cover all access tokens or other apps |
| Revoke refresh token/grant | Stops continued use of revoked refresh source | Related access tokens handled per cascade; do not assume every resource server knows automatically |
| Short-lived access tokens | Limits lifetime of stale snapshots if expiry is checked properly | Not immediate revocation prior to expiry |
| Introspection | Queries token status from authorization server | Caches can be stale; an active token does not prove all current role/object permissions |
| Denylist or version/epoch check | Detects credentials/snapshots no longer accepted | Every relevant path must check a sufficiently fresh source |
| Event invalidation | Notifies caches of changes earlier | Can be delayed, lost, duplicated, or out-of-order; needs recovery and reconciliation |

RFC 7662 explicitly notes that caching introspection results trades off system load against a window of using stale token info; cached results with `exp` must not be cached past that boundary. Still, this does not replace current business-permission checks. [RFC 7662: Security Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4).

### 5.2. Epoch in a token is useful only when compared

Suppose a principal has `authz_epoch = 7`, raised to 8 after revocation. A token or cache carrying epoch 7 is detected as stale only if the execution point compares it against the current epoch via a sufficiently trusted mechanism.

Adding an `authz_epoch` claim without checking it—or comparing against a stale epoch copy with no freshness bound—does not provide immediate revocation.

Epochs should increase monotonically within the chosen scope, e.g., principal–tenant. Never reset epoch to 0 when deleting and recreating an account, and never reuse a principal ID so old credentials can match a new generation.

### 5.3. Handling duplicate and out-of-order events

A revocation event at epoch 8 may arrive after a new grant event at epoch 9. Do not apply old events by overwriting a newer projection or resurrecting an old binding.

Epoch can serve as a cache-invalidation signal followed by re-reading the current permission snapshot. If a projection applies deltas, it needs ordering/versioning and gap detection. Simply taking the highest epoch and dropping all older deltas can lose an unapplied revocation change.

Events and caches assist distribution; authoritative sources, tombstones, and freshness protocols determine which permissions remain usable.

## 6. Versioned and traceable revocation data model

### 6.1. Retain revoked bindings rather than reusing them

A binding can transition from `ACTIVE` to `REVOKED`. If the same role/scope must be granted again later, create a new binding with a new ID and new grant evidence rather than clearing `revoked_at` on B1 to resurrect it.

This distinguishes two separate grants, prevents old events from affecting the new grant, and preserves explainability of historical decisions.

### 6.2. Core PostgreSQL schema

```sql
CREATE TABLE principal_authz_guard (
    tenant_id     uuid NOT NULL,
    principal_id  uuid NOT NULL,
    epoch         bigint NOT NULL DEFAULT 0 CHECK (epoch >= 0),
    PRIMARY KEY (tenant_id, principal_id)
);

CREATE TABLE role_binding (
    tenant_id          uuid NOT NULL,
    id                 uuid NOT NULL,
    principal_id       uuid NOT NULL,
    role_code          varchar(128) NOT NULL,
    scope_json         jsonb NOT NULL,
    constraints_json   jsonb NOT NULL,
    state              varchar(16) NOT NULL,
    binding_version    bigint NOT NULL DEFAULT 0,
    valid_from         timestamptz NOT NULL,
    valid_until        timestamptz,
    revoked_at         timestamptz,
    revoked_by         uuid,
    revocation_reason  varchar(128),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, principal_id)
        REFERENCES principal_authz_guard (tenant_id, principal_id),
    CHECK (state IN ('ACTIVE', 'REVOKED')),
    CHECK (binding_version >= 0),
    CHECK (valid_until IS NULL OR valid_until > valid_from),
    CHECK (
        (state = 'ACTIVE' AND revoked_at IS NULL AND revoked_by IS NULL)
        OR
        (state = 'REVOKED' AND revoked_at IS NOT NULL AND revoked_by IS NOT NULL)
    )
);
```

This is an illustrative core for direct bindings in a single database; role catalog, audit, outbox, and idempotency stores are additional system components.

`ACTIVE` still requires checking validity timestamps. A binding past `valid_until` must not be used merely because a job has not updated its state. The guard table must match the principal's lifecycle and must never be silently recreated at initial epoch when control data is missing.

Restrict write permissions so the application account cannot arbitrarily delete tombstones, change principal/scope of locked bindings, or alter revocation history. Constraints only enforce data shape; they do not verify caller authority to remove a binding.

## 7. Serializing revocation with sensitive business operations

### 7.1. A shared authority barrier

In the illustrative model, each principal–tenant has one guard row. Rules:

1. A sensitive action acquires a **shared lock** on the guard before reading current permissions and holds it until the business transaction completes.
2. Revoking a binding acquires an **exclusive lock** on the same guard, updates the binding, increments epoch, writes audit/outbox, and commits.
3. Every internal permission change covered by this guarantee must follow the same protocol. The business path reads permissions from the authoritative source after acquiring the lock.

In PostgreSQL, this can use:

```sql
-- Business execution path, holding lock until end of transaction.
SELECT epoch
FROM principal_authz_guard
WHERE tenant_id = :tenant_id
  AND principal_id = :principal_id
FOR SHARE;

-- Revocation path, requiring a lock that conflicts with execution path.
SELECT epoch
FROM principal_authz_guard
WHERE tenant_id = :tenant_id
  AND principal_id = :principal_id
FOR UPDATE;
```

`FOR SHARE` conflicts with the relevant exclusive updates/locks here; do not replace it with `FOR KEY SHARE` assuming it blocks all epoch updates. PostgreSQL explicitly documents row-lock modes and conflict matrices. [PostgreSQL: Row-Level Locks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS).

The example assumes `READ COMMITTED`, reading bindings/permissions in a statement after acquiring the guard, reading from primary, and holding the lock through commit. Other isolation levels require handling snapshot/serialization semantics and full operation retries appropriately.

### 7.2. Two valid orderings

| Order | Outcome |
|---|---|
| Action acquires shared lock first | Revocation waits. Action may commit under pre-revocation permissions; revocation transaction commits afterward |
| Revocation acquires exclusive lock first | Action waits. After revocation commits, action reads fresh permissions; B1 can no longer serve as an allow source |

Because the shared lock is held until commit, an action that read old permissions cannot commit after the revocation transaction under this protocol: the revocation transaction cannot acquire the exclusive lock while the action is still running.

If valid B2 still grants the same capability, the action can still be permitted via B2. The barrier does not turn removing B1 into a ban on every other grant path.

### 7.3. Guarantee scope and cost

Transactions must be short; never hold the guard while waiting on user input or remote HTTP calls. Revocation may have to wait for in-flight actions; a lock timeout is an error/incomplete state—never report durable revocation before the transaction commits.

For changes affecting multiple principals such as retiring a role or editing a shared group, bumping one guard is insufficient. An appropriate role/group barrier, ordered locking across affected scopes, or an equivalent mechanism is needed. An in-progress fan-out must not be reported as already revoked across all holders.

If a decision uses multiple guards, the system needs deterministic lock ordering and the strongest mode for the same lock to avoid deadlocks. Never mix incompatible protocols across revocation, re-granting, and execution paths.

## 8. Java skeleton for binding revocation

The following example uses Spring's `TransactionTemplate`. Dependencies and result types are illustrative contracts, not a complete runnable program ready for copy-paste execution.

```java
public RevocationReceipt revokeRoleBinding(
        RevokeBindingCommand cmd, TrustedActor operator) {

    return transactions.execute(tx -> {
        // Shared for operator, exclusive for target; if same ID, use exclusive.
        // Helper acquires guards in deterministic order and holds until end of transaction.
        guards.lockForRoleRemoval(
            operator.tenantId(), operator.principalId(), cmd.targetPrincipalId());

        RoleBinding binding = bindings.findByTenantPrincipalAndId(
            operator.tenantId(), cmd.targetPrincipalId(), cmd.bindingId());

        managementPolicy.requireCanRevoke(operator, binding);

        IdempotencyClaim claim = idempotency.claim(
            operator.tenantId(), operator.principalId(), "REVOKE_ROLE_BINDING",
            cmd.idempotencyKey(), fingerprints.revokeBinding(cmd));

        if (claim.isCompleted()) {
            return claim.originalReceipt();
        }

        if (binding.isRevoked()) {
            RevocationReceipt original = revocations.receiptFor(binding.id());
            idempotency.complete(claim, original);
            return original;
        }

        binding.requireExpectedVersion(cmd.expectedBindingVersion());
        removalRules.requireAllowed(operator, binding);

        Instant revokedAt = databaseClock.currentInstant();
        int changed = bindings.revokeIfActive(
            binding, operator.principalId(), revokedAt, cmd.reasonCode());

        if (changed != 1) {
            throw new ConcurrentRoleBindingChangeException();
        }

        long newEpoch = guards.incrementEpoch(
            binding.tenantId(), binding.principalId());

        RevocationReceipt receipt = revocations.appendSourceRevoked(
            binding, operator, newEpoch, revokedAt, cmd.reasonCode());

        outbox.appendRoleBindingRevoked(receipt);
        idempotency.complete(claim, receipt);
        return receipt;
    });
}
```

Mandatory conditions behind this example:

- `TrustedActor` comes from verified authentication. Target principal, binding, and scope are matched against server data in the authoritative tenant; the client cannot pick another tenant by editing the body.
- `lockForRoleRemoval` holds the operator guard so relevant internal administrative permissions can also be checked consistently, while holding the target guard to block actions using stale permissions. All writers within this guarantee must follow the same protocol.
- `managementPolicy` verifies exact revocation authority on the specific binding/scope, not merely `isAdmin`. Replay on this API requires current administrative authority per chosen policy.
- Fingerprint includes binding, target, expected version, and business content such as reason per contract. Same key with different content is rejected.
- If the binding is already revoked, the original result is looked up within the verified tenant/principal. Repeated calls do not increment epoch or alter the original revocation timestamp just for a retry.
- `revokeIfActive` checks tenant, ID, principal, state, and binding version, increments binding version once, and must modify exactly one row.
- Binding, epoch, audit/receipt, outbox, and idempotency result share the transaction. A write failure at any step rolls back everything; return success only after transaction completion.
- The receipt confirms the **binding source was revoked** and the new epoch. It does not by itself assert that every effective capability is gone or every async channel has updated.

This model does not automatically form a transaction with an external identity provider. If operator/target permissions also come from external sources, determine freshness and sync protocols for those sources rather than relying solely on holding an internal guard.

## 9. Pending work, past decisions, and external effects

### 9.1. Requests awaiting a reviewer

Removing a reviewer may leave a round with no eligible reviewer. The workflow must reassign, pause, or terminate per policy. Never automatically insert the requester as reviewer to “avoid getting stuck.”

Reassignment is a separate action with its own permissions and audit. It does not erase maker history, change reviewed content, or resurrect old decisions under the new reviewer's identity.

### 9.2. Committed decisions are historical facts

If An validly approved before the binding was revoked, never rewrite audit to say “An never had permission” or delete the decision to match current state.

However, **continued usability of the outcome** may depend on policy:

- Allow keeping outcomes accepted before revocation.
- Require re-review for outcomes not yet executed.
- Selectively invalidate if revocation resulted from account compromise or questionable decisions.

When invalidating, record a new action and reason, link the original decision, and update effective state/projections. Never erase the fact that the decision had once been accepted by the system.

### 9.3. Previously committed jobs and outbox entries

An action committed before revocation may have produced an outbox entry to issue an order. Delivering that message after revocation does not violate the commit-ordering guarantee above; that guarantee applies to the transaction accepting the action at the source.

Explicitly decide: does the accepted intent continue under bounded service authority, or must permissions be re-checked before the final effect? If re-checked, the execution point needs sufficiently fresh permission/validity data and an appropriate cancellation/compensation path.

Never turn a message containing `requested_by = An` into proof that permissions remain valid. Likewise, never ignore a callback confirming a real external effect occurred merely because An's role was just removed; record and reconcile that fact.

### 9.4. Not everything can be undone by revoking a role

Downloaded files, sent emails, issued orders, or effects in external systems do not vanish when a role is removed. Stopping future permissions, cancelling pending tasks, and compensating completed effects are distinct tasks.

Compensation steps need their own state machines, permissions, and idempotency. Retrying a resource cancellation/revocation command must not refund resources or trigger compensating effects multiple times.

## 10. Edge cases and lifecycle governance

### 10.1. Revoking the last administrator

A tenant may need to guarantee a valid administrative/recovery path remains. If an invariant “do not lose the last admin” exists, checking `count(admins) > 1` outside a transaction is insufficient: two concurrent operations can both see two remaining and remove both.

Serialize on a shared tenant-admin guard or suitable isolation/constraints, and handle retries. At the same time, establish an independent workflow for when the last account is compromised; never turn administrative-continuity rules into a mandate to keep a dangerous account active.

### 10.2. Groups or sync can re-grant permissions

Removing a direct binding while keeping an automatic group mapping can make the role reappear on the next sync cycle. Identify which system is the source of truth for assignments and fix the right source, or place explicit suppression/deny per clear policy.

Reconcile nested memberships, inherited roles, title-based assignments, and delegation grants. Do not inspect only the single table the admin screen displays.

### 10.3. Retiring a role definition

Stopping new grants, revoking current bindings, and stopping acceptance of old role versions are three steps that must be coordinated. Deleting a definition prematurely can break audit explainability or drop the evaluator into an unsafe missing-config branch.

Retain historical identifiers/versions per retention policy, block new grants in the appropriate state, and track migration/revocation of holders. A missing definition must never default to allow.

### 10.4. Re-granting is a new grant

If An is reassigned duties later with a new binding B2, a late revocation event for B1 must not mistakenly revoke B2 merely because they share the same role code. Conversely, a grant event for B2 must not erase B1's tombstone.

Every event must carry the exact aggregate ID, version/epoch, and semantics sufficient for consumers not to confuse two grant lifecycles.

## 11. Monitoring and revocation evidence

Audit logs for role removal should capture operator, target principal, tenant, binding ID, role definition/version, scope, reason, before/after state, new epoch, recorded timestamp, and command/correlation ID.

Sensitive business paths should record the binding/epoch used to reach a decision. This enables reconciling whether an action committed before or after revocation using transaction data rather than merely comparing two clocks from different machines.

Useful metrics:

| Metric | What to check |
|---|---|
| Time from request to source commit | Are lock waits or errors delaying revocation completion? |
| Age of undelivered revocation events | Does the outbox/relay have a backlog? |
| Epoch at execution point vs source | Which channels rely on overly stale data? |
| Actions blocked due to stale permissions | Are tokens/clients/jobs still retrying after revocation? |
| Anomalous binding/role re-grants | Are sync mappings or unhandled escalation paths present? |
| Work still assigned to users losing access | Does workflow need reassignment or pausing? |

A “verified enforced” state must rely on concrete channels and evidence. You cannot assert every node applied the change merely because an event was published or one consumer acked it.

Do not log raw tokens, secrets, or sensitive scope details where unauthorized readers can access them. Read access to audit logs and permission to perform revocations must also follow tenant/object scopes.

## 12. Essential test scenarios

| Scenario | Guarantee to verify |
|---|---|
| Revoke active binding | Binding changes state, epoch increments, and audit/outbox commit together |
| Retry with same key after lost response | Returns original result without incrementing epoch or creating new revocation |
| Same key with altered target/binding/reason per fingerprint | Rejected as conflict |
| Repeat call with new key for already-revoked binding | Does not resurrect or alter original revocation timestamp |
| Operator lacks permission on scope or tenant | Does not alter permission source, does not leak out-of-scope binding data |
| Remove B1 while B2 still grants same capability | Outcome reflects remaining valid source; does not report all access lost |
| Expired binding with cleanup job not yet run | No longer contributes permissions merely because state is still ACTIVE |
| Old token with valid signature/expiry | Handled per committed freshness/revocation mechanism |
| Stale introspection result or cache | Does not exceed policy-permitted staleness bound |
| Delayed, duplicate, or out-of-order revocation event | Does not resurrect old source, does not drop deltas without recovery |
| Node loses connection to authority source | After defined limit, does not continue sensitive actions indefinitely on stale data |
| Action acquires shared guard before revocation | Revocation waits; if action commits, its commit precedes revocation commit |
| Revocation acquires exclusive guard before action | Action waits and reads fresh permissions, not using stale B1 |
| Failure after binding update, before epoch/audit/outbox | Entire transaction rolls back |
| Lock timeout or deadlock during revocation | Does not report committed; retry must re-read and re-check from scratch |
| Two people concurrently remove last two admins | Does not break recovery invariant if policy requires it |
| Group sync or role inheritance still has grant path | Detected and handled per revocation target |
| Job enqueued before revocation, runs after revocation | Follows defined continue/re-check/cancel policy |
| Valid decision committed before revocation | History not rewritten; usability handled via separate action if needed |
| New B2 granted, then late B1 revocation event arrives | Does not mistakenly impact new binding lifecycle |
| Delete/recreate principal or guard | Does not reset epoch or reuse identity allowing old credentials to reactivate |

For concurrency tests, use real connections and transactions, actively holding/releasing guards to force both orderings. Inspect committed state from another connection rather than merely asserting `removeRole()` was called.

For propagation, simulate stopped consumers, warm caches, out-of-order events, and nodes disconnected from the authority source. Measure behavior across every read/write path in the contract rather than inferring system guarantees from an admin API returning success.

The code skeletons and schemas in this lesson are design illustrations; they have not been run as a complete application.

## 13. Applied exercise

A person has direct reviewer in P1, reviewer via a group in P2, and a temporary grant on one P1 order. They also hold an access token, web session, report-export job, and an order-issuance command already in the outbox. Administration requests “stopping all approval capability in P1 as soon as revocation is confirmed.”

Design:

1. How does this target differ from removing one specific role binding? Which grant paths must be checked?
2. What milestone is “as soon as confirmed,” and which enforcement points actually participate in that guarantee?
3. Which authority sources, guards/versions, or mechanisms keep in-flight requests from crossing the committed boundary?
4. How are tokens, sessions, caches, and group sync handled without over-removing valid permissions in P2?
5. Under what policy are jobs, outbox items, and past decisions continued, re-checked, or invalidated?
6. How do audit, idempotency, and tombstones prevent retries or late events from re-granting permissions?
7. Which tests prove behavior when the authority source or distribution channels fail?

A complete role removal policy must identify the exact authority source, exact scope, and exact validity boundary. Revocation is trustworthy only when enforcement points stop using stale permission sources outside the committed contract, while decision history and business effects remain accurately preserved.
