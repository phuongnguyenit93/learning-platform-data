# Authorization recheck

## Lesson objectives

Authorization recheck is re-verifying a subject's permission for a specific action and object at the moment the operation is about to take effect. An earlier check result, such as when opening a screen, uploading data, or enqueueing a job, does not automatically prove the permission is still valid when the work executes.

In TOCTOU defense, this name corresponds to the gap between check time and use time of a permission decision. A person may lose a role, have a delegation revoked, leave a tenant, or lose edit rights after the object transitions state. If the system reuses the stale allow result, the operation can still bypass business rules.

Rechecking close to write time reduces risk but does not by itself create an atomic guarantee. To coordinate with concurrent permission revocation, you must explicitly define when permission must be valid and the mechanism protecting the facts underlying the decision.

After this lesson, you will be able to:

- Identify the permissions and conditions that must be rechecked for a business command.
- Distinguish authentication, authorization decisions, and state transition conditions.
- Design boundaries for checking, updating, and revoking permissions with clear semantics.
- Handle background tasks, caches, and tokens without misusing a service account's privileges.
- Test permission revocation, delegation expiration, and object mutation schedules.

## 1. Permissions can change between two valid steps

Suppose an approver opens an expense report in the `SUBMITTED` state. When loading the screen, the server confirms they have approval permission. Before they click confirm, an administrator revokes the delegated permission.

A flow with a gap:

```text
T1: open screen -> check permission -> allow rendering Approve button
T2: approval permission is revoked and change commits
T3: user submits approve command
T4: server trusts T1 result -> writes APPROVED
```

Hiding the button after T2 may improve user experience but does not protect the server. The browser may keep the stale page, the request may already be prepared, or another client may call the endpoint directly.

The required flow is for the server to re-determine the subject's permission on that exact report when handling the command at T3. If permission has been revoked under the effective policy, no approval decision may be created.

A harder case occurs when revocation interleaves between the recheck and the write:

```text
T1: approve command rechecks, sees permission still valid
T2: permission revocation commits
T3: approve command writes data based on T1 result
```

Calling `canApprove()` one more time does not eliminate this schedule on its own. You must also design how the authorization decision is coordinated with the effect-producing operation.

## 2. Authentication does not replace object-level authorization

Separate the following questions clearly:

| Question | Relevant data |
|---|---|
| Who is the subject? | Verified session, token, or authentication mechanism |
| Which scope does the subject belong to? | Tenant, membership status, delegated scope |
| May they perform this action? | Role, grant, action policy |
| May they act on this object? | Owner, ACL, organizational unit, relationship to object |
| May they modify these attributes? | Field-level permission or change scope |
| Does the current state allow it? | State machine and business invariants |
| Does the decision still apply to this data? | Version, snapshot, and related dependencies |

A valid token proves part of the authentication context under the chosen mechanism. It does not automatically prove every permission encoded in the token remains the current authorization state.

Similarly, knowing a valid `reportId` or sending a matching `expectedVersion` does not grant approval authority. Versioning detects data changes; authorization recheck verifies whether the subject is allowed to perform the action on that data.

Tenant and subject identity must come from a trusted authentication context. Never use arbitrary `tenantId`, `approvedBy`, or `isAdmin` sent by the request to substitute for server-side decisions.

## 3. Fully defining the target of a recheck

A permission result is meaningful only when bound to full context:

```text
subject: requesting subject
actingContext: tenant and delegation relationship
resource: exact target object with parent/child relationships
operation: specific action
requestedChanges: field scope or impact scope
resourceSnapshot: relevant state and version
authorizationSnapshot: permission source and revision if any
decisionTime: policy-defined decision timestamp
```

For example, permission to upload an invoice to a report is not permission to replace approved evidence. Permission to edit one's own report is not permission to edit a report in the same department. Permission to view a document is not permission to re-share it with others.

If a command edits an order line, verify that the line belongs to the exact order and the order belongs to an authorized tenant. Do not check permission on `orderId` and then write an unbound `lineId` that does not belong to that order.

For multi-object commands, check the entire set of objects affected. A valid permission on the first object does not automatically cover the remaining objects in a batch or import.

## 4. Choose revocation semantics before choosing technique

Not every product requires the exact same cutoff point. State the model explicitly:

| Model | Meaning |
|---|---|
| Permission at intake time | A command accepted while permission was valid may proceed per committed workflow |
| Permission at execution time | Queued work must recheck before producing effects; prior revocation disallows the command |
| Bounded-latency revocation | Cached or prior decisions remain usable within an explicitly accepted window |
| Revocation coordinated with writes | Command admission and revocation are serialized on a shared decision source |

In this lesson's example, the approve command is checked at execution time. Command admission and grant revocation are coordinated to yield a clear order:

- If revocation completes before the command is admitted under the protocol, the command cannot use the old permission.
- A command that already acquired processing authority within the protected boundary may complete before a waiting revocation.
- When the user clicked the button does not decide who wins; ordering must be established by a consistent protocol.

Do not promise that revocation will erase the impact of already-committed transactions. Undoing existing effects is a separate business operation requiring its own conditions and audit trail.

If a post-commit event is emitted late, it may appear after permission was revoked even though the originating command was accepted beforehand. Distinguish re-exercising user authority from completing a validly committed system obligation.

## 5. Walkthrough scenario: approving a report via direct grant

Suppose the system uses the following data:

| Component | Relevant data |
|---|---|
| `tenant_subject` | Subject in tenant, active status, validity deadline |
| `expense_report` | Tenant, report owner, status, revision |
| `report_acl_guard` | A stable row per report holding the ACL policy revision |
| `report_grant` | Subject, report, action, active flag, validity window |
| `approval_record` | Approver, approved snapshot, decision time |
| Audit and outbox | Trail and post-commit effects to emit |

Illustrative policy:

- The approver must be an active member in the tenant.
- Must have a direct grant for the `APPROVE` action on the report.
- The approver must not be the report owner.
- The report must still be `SUBMITTED` at the exact version the decision relies upon.
- The grant must still be valid at the protocol-protected decision time.

This example does not cover permissions inherited from groups, organizational hierarchies, or an external IAM system. If real decisions also depend on those sources, the protocol must protect them or define semantics for them. You cannot use a simplified model and claim atomic revocation across all permission types.

## 6. Locking protocol for recheck and update

### 6.1. Checking inside the same transaction is necessary but insufficient

A transaction can read stale permissions and then write to a report after another transaction has revoked them, depending on isolation level and which rows are actually contended. Merely placing two statements inside one transaction block does not automatically make them conflict.

An illustrative protocol using shared guard rows:

1. Lock the subject's membership record in the tenant.
2. Lock the target report in the tenant.
3. Lock the report's `report_acl_guard` row.
4. Read the grant using an appropriate read mechanism under the locking protocol.
5. Evaluate permission, expiration, creator/approver separation, and current state.
6. Execute conditional update, record approval decision, audit, and outbox.
7. Hold relevant locks until the end of the transaction.

Paths changing membership status, changing report owner, editing grants, and transitioning report state must participate in corresponding conventions. Any operation needing multiple locks must use a consistent lock order to reduce deadlocks.

### 6.2. SQL sketch

```sql
BEGIN;

SELECT active, valid_until
FROM tenant_subject
WHERE tenant_id = :authenticatedTenantId
  AND subject_id = :authenticatedSubjectId
FOR UPDATE;

SELECT id, owner_id, status, revision
FROM expense_report
WHERE tenant_id = :authenticatedTenantId
  AND id = :reportId
FOR UPDATE;

SELECT acl_revision
FROM report_acl_guard
WHERE tenant_id = :authenticatedTenantId
  AND report_id = :reportId
FOR UPDATE;

SELECT action, active, valid_from, valid_until
FROM report_grant
WHERE tenant_id = :authenticatedTenantId
  AND report_id = :reportId
  AND subject_id = :authenticatedSubjectId
  AND action = 'APPROVE'
FOR UPDATE;

-- Service evaluates permission and conditions on protected data.
-- If missing or invalid: terminate without creating an approval decision.

UPDATE expense_report
SET status = 'APPROVED',
    revision = revision + 1
WHERE tenant_id = :authenticatedTenantId
  AND id = :reportId
  AND status = 'SUBMITTED'
  AND revision = :reviewedRevision;

-- Only when exactly one row is updated, write approval_record, audit, outbox.

COMMIT;
```

This is a protocol sketch, not self-contained SQL handling every error branch. The service must verify read records, update count, manage rollbacks, and never return success before commit is confirmed.

Choose isolation and read mode appropriate to the actual DBMS so evaluated data reflects protocol state. If the engine raises a concurrency error rather than reading the latest state, the transaction must roll back and follow policy. Never combine current locks with a stale permission snapshot cached in an ORM context and assume the decision is fresh.

### 6.3. Why is a stable guard row needed?

If the grant does not exist, locking only the grant row may fail to create the desired coordination point. Adding, deleting, or replacing another grant can also affect decisions based on absence or permission sets.

A guard row created alongside the report enables ACL modification paths to coordinate even when a specific grant does not yet exist. In this model, every grant change on a report must acquire the guard and increment `acl_revision` in the corresponding transaction.

A guard does not automatically protect permission sources outside the model, such as removing a member from an external group. Bring the right dependencies into the protocol instead of naming a row "guard" and assuming all permissions are covered.

### 6.4. Revocation must follow the same convention

When revoking a subject's direct grant on a report, the revocation path must coordinate with the rows the approval path relies upon, in the defined lock order. It then disables the grant, increments the ACL revision, records an audit entry, and commits.

A valid schedule may be:

```text
A locks guard rows, checks grant, and executes approval.
R requests revocation but must wait on guard rows.
A commits and releases locks.
R revokes grant, commits, and returns success.
New approve commands can no longer be accepted using the old grant.
```

Or R completes first, in which case A reads the revoked permission and is denied approval. This is an explainable ordering; it is not a promise that every already-started request is instantly aborted the moment someone clicks revoke.

Locking by subject may cause contention across multiple operations by the same user. Finer-grained protocols can be chosen when needed, provided the guarantees and corresponding tests are preserved.

## 7. Permission expiration is not locked by the database

A grant can expire without any transaction updating it. Locking the grant row does not stop the clock from ticking.

Therefore, define the exact moment expiration is checked. In the example:

```text
validFrom <= decisionTime < validUntil
```

`decisionTime` is obtained by the server inside the protected decision boundary. If this timestamp equals `validUntil`, the grant is no longer valid.

Permission expiring after a command has been admitted under the protocol does not automatically reverse that transaction in the chosen model. If the product requires a different cutoff, such as conditions at a subsequent external action, check at that boundary or use an appropriate protocol.

Do not claim “valid at commit” if you only checked the clock beforehand. A long transaction can cross the expiration boundary between check and commit. Also understand whether the DBMS time function returns transaction start, statement start, or call time; do not assume they are always the same value.

Keep transactions short and avoid long network calls while holding locks. This reduces contention, without replacing the definition of when permission must be valid.

## 8. Java 17 example: re-evaluating policy from trusted data

The following code illustrates the permission decision logic. Snapshots must be loaded by the service within the chosen consistency protocol, from trusted sources, with required fields non-null. This function does not itself create locks, query permissions, or guarantee TOCTOU defense.

```java
import java.time.Instant;
import java.util.UUID;

public final class ApprovalAuthorization {
    public enum Action {
        READ, EDIT, APPROVE
    }

    public enum ReportState {
        DRAFT, SUBMITTED, APPROVED, CANCELLED
    }

    public record Actor(UUID tenantId, UUID subjectId) {}

    public record Membership(
            UUID tenantId,
            UUID subjectId,
            boolean active,
            Instant validUntil) {}

    public record ReportSnapshot(
            UUID tenantId,
            UUID reportId,
            UUID ownerId,
            ReportState state,
            long revision) {}

    public record DirectGrant(
            UUID tenantId,
            UUID reportId,
            UUID subjectId,
            Action action,
            boolean active,
            Instant validFrom,
            Instant validUntil) {}

    public static final class Denied extends RuntimeException {
        public Denied() {
            super("RESOURCE_NOT_ACCESSIBLE_OR_ACTION_NOT_ALLOWED");
        }
    }

    public static void requireApprove(
            Actor actor,
            Membership membership,
            ReportSnapshot report,
            DirectGrant grant,
            Instant decisionTime) {

        boolean sameReportScope = report != null
                && actor.tenantId().equals(report.tenantId());
        require(sameReportScope);

        boolean activeMembership = membership != null
                && actor.tenantId().equals(membership.tenantId())
                && actor.subjectId().equals(membership.subjectId())
                && membership.active()
                && decisionTime.isBefore(membership.validUntil());
        require(activeMembership);

        boolean applicableGrant = grant != null
                && actor.tenantId().equals(grant.tenantId())
                && report.reportId().equals(grant.reportId())
                && actor.subjectId().equals(grant.subjectId())
                && grant.action() == Action.APPROVE
                && grant.active()
                && !decisionTime.isBefore(grant.validFrom())
                && decisionTime.isBefore(grant.validUntil());
        require(applicableGrant);

        // Enforce creator/approver separation per illustrative policy.
        require(!actor.subjectId().equals(report.ownerId()));
    }

    private static void require(boolean condition) {
        if (!condition) {
            throw new Denied();
        }
    }
}
```

Once this function allows proceeding, the service must still verify `SUBMITTED`, the reviewed revision, and approval invariants before writing. Authorization and state errors may use distinct internal error codes, but public responses must expose only information the subject is allowed to know.

Rules to uphold when using this pattern:

- Never construct `Membership` or `DirectGrant` from `active`, `role`, or `canApprove` flags in the request.
- Never reuse these snapshots from screen load or a long-queued job.
- `decisionTime` is supplied by the server under the defined time policy.
- Passing this function does not create an indefinitely storable permit usable after the transaction ends.
- The check result must bind to the exact `reportId`, action, and scope of changes being written.

## 9. Recheck via version or epoch: the use step must also be protected

A system may store `membershipRevision`, `aclRevision`, or `permissionEpoch` to detect stale permission decisions. They are helpful when every relevant change reliably updates the corresponding revision.

However, this approach still has a gap:

```text
read current aclRevision
compare against revision used to evaluate permission
if equal:
    write object in an independent operation
```

The ACL can change after the comparison. Similarly, merely reading versions across multiple rows does not prevent write skew between a permission-modifying transaction and an effect-producing transaction.

An optimistic protocol can confirm permission via a conditional write on a shared guard row, then hold that coordination until the end of the transaction. For example, a dedicated coordination column is updated only while `acl_revision` still matches; revocation must also write to the same guard row.

Distinguish permission revision from usage count: there is no requirement to increment a revocation epoch on every business command. A separate coordination field can be used, provided the protocol genuinely creates the required contention and ordering.

An `EXISTS` condition reading grants inside an `UPDATE` statement can express statement-level checking policy, but does not automatically prove stronger revocation semantics up to commit across all engines. Examine isolation, snapshots, and how the revocation transaction participates.

Resource version alone is also insufficient if permissions change in another table without changing the resource version. Identify the full dependency set of the decision rather than merely adding a field named `version`.

## 10. Permission caches and tokens carrying stale claims

### 10.1. Cache is a consistency choice, not an automatically fresh permission source

A cache can retain an allow result after permission has been revoked. Short TTLs reduce the lifetime of stale data but do not provide immediate revocation.

If the business requires current decisions at write time, read the authoritative source or use invalidation, epoch, and confirmation protocols strong enough for that guarantee. Do not merely add another cache-reading request and call it a recheck.

Invalidation messages can also be delayed, lost, or reordered. A cache receiving an out-of-order stale message must not roll back permission versions. Instance restarts and cache warming must follow the same policy.

### 10.2. Token signatures do not update claim contents

A validly signed token may contain roles or permission scopes as of issuance time. The signature proves contents were not tampered with under the chosen mechanism; it does not prove those roles have not been revoked since issuance.

Options may include session state checks, token introspection, subject epochs, or token lifetimes matching acceptable delay bounds. Actual guarantees must match the implementation, not just the mechanism name.

Do not store `canApprove=true` in a token or session and apply it to every report. Object-level permissions, ownership relationships, states, and delegation scopes still need evaluation for the specific command.

### 10.3. Failed permission sources must have explicit behavior

If the authorization service is unreachable, never default an indeterminate decision to allow. For sensitive operations, produce no effects when required permission evidence is missing.

An infrastructure failure does not necessarily mean the user lacks permission. Respond with temporary inability to verify per service contract, rather than mislabeling it as a permanent permission denial.

If cached decisions are used during an incident, that must be an explicit policy with bounded scope, duration, and accepted consistency risk. Do not turn fallback to stale allows into implicit behavior.

## 11. External IAM and limits of network rechecks

If permission data lives in a different system from the business database, two IAM calls do not create a shared transaction:

```text
call IAM -> allowed
permission changes in IAM
write business database
```

Calling IAM again right before writing only narrows the gap. Stronger guarantees require a true coordination protocol or choosing explicitly bounded semantics.

A time-bounded authorization decision or lease can bind subject, tenant, object, action, snapshot, and expiration. Yet it only provides properties supported by the issuance and verification protocol:

- Being signed does not make a decision immediately revocable.
- Having an expiration does not make a decision single-use.
- Having a nonce does not prevent reuse without atomic consumption.
- Having a resource version does not cover external permission sources.

If accepting an allow decision for a lease window, understand that as the chosen consistency model. If the business cannot tolerate that delay, change the execution boundary or coordination mechanism instead of claiming an extra API call eliminated TOCTOU.

## 12. Background tasks and execution identity

A command enqueued while the user held permission may execute after they have left the tenant. A worker running under a broad service account must not implicitly use its own privileges to complete a request that has lost authority.

A job should store sufficient context for re-evaluation:

```text
initiatingSubjectId
tenantId
resourceId and target relationships
operationType
requestedChanges or locked snapshot
expectedResourceRevision
operationId / idempotency context
applicable delegation policy
```

These fields must be generated and protected server-side. They do not become independent authentication simply by sitting in a queue.

Under the execution-time checking model, the worker re-verifies membership status, grants, object scope, and business state before producing effects. Do not treat `authorized=true` in the job payload as final proof.

Separate two cases:

1. A job still waiting for authority to execute a command on a user's behalf: recheck under user authorization policy.
2. A job emitting or completing effects of an already validly committed command: execute as a recorded system obligation, with its own deduplication and conditions.

Conflating these two cases can cause the system either to continue unauthorized operations or to halt a validly accepted obligation without proper handling.

## 13. Idempotency and permission outcomes on retry

Authorization recheck and idempotency have distinct responsibilities:

| Mechanism | Responsibility |
|---|---|
| Authorization recheck | Whether a new execution is allowed to produce effects |
| Version checking | Whether the resource snapshot still matches the intent |
| Idempotency | Whether the same intent already produced effects previously |

If a command already committed but the response was lost, retries must return the prior outcome rather than re-executing. The server still checks permission to read that result; read permission does not necessarily share the exact conditions of creating a new decision.

For example, the report has transitioned to `APPROVED` and cannot be approved anew. That does not mean retrying an already-succeeded decision should be treated as a new approve command and fail with a state conflict.

Conversely, a user who lost view access to the report may no longer receive details of the old outcome. Returning an access error on result lookup does not prove the prior command never committed.

A new uncommitted command must not borrow an idempotency record from another tenant or payload to skip rechecks. Keys and fingerprints require explicit scoping, and durable outcomes must stay consistent with the business transaction.

## 14. Recording permission decisions and error responses

Audit logs should explain why a command was accepted:

- Subject, tenant, object, and action.
- Relevant permission source or grant, within allowed storage scope.
- Revision or epoch involved in the decision, if any.
- Resource snapshot, decision timestamp, and transaction outcome.
- Operation ID and necessary idempotency correlation info.

Do not store tokens, full sensitive claims, or unnecessary personal data to prove policy compliance. Successful audit records must stay consistent with the committed business decision.

Permission denials can be recorded in an appropriate channel with explicit failure status. Never let a transaction rollback leave a successful approval recorded in an uncoordinated external system.

Responses to callers should avoid disclosing whether an out-of-scope report or grant exists. Use generic policy-compliant messages accompanied by secret-free support reference codes.

If no effect occurred because permission could not be verified, you may state the operation was not applied once confirmed. If a failure near commit leaves the outcome uncertain, do not use a new permission error to assert the prior command failed.

## 15. Testing permission revocation with controlled schedules

### 15.1. Revocation after early check but before execution

```text
A opens screen or creates job while holding permission.
Pause before the effective recheck step.
R revokes the grant and commits.
Resume A.
```

Expected outcome under execution-time check policy: no approval decision created, no report state transition, and no success event emitted. Read final state via a fresh connection to confirm.

### 15.2. Concurrent revocation against protected boundary

With the example's locking protocol:

```text
A acquires guard locks and evaluates valid permission.
R begins revocation and must wait.
A finishes transaction.
R resumes and commits revocation.
Submit a new command to verify the old grant is no longer usable.
```

Do not place a barrier requiring R to finish revoking before A can commit if A holds the very lock R needs. That test setup causes coordinator-induced deadlock rather than TOCTOU defense proof.

If the design uses optimistic coordination, construct a schedule where one side updates the guard revision first and confirm the other cannot commit on the stale decision.

### 15.3. Additional test matrix

| Scenario | Outcome to verify |
|---|---|
| Screen opened with permission, command sent after revocation | Server does not reuse UI-era permission |
| Job waits long then permission revoked | Worker does not use service account privilege to approve on user's behalf |
| Token still valid but grant revoked | Behavior matches published consistency model |
| Cache holds stale allow result | Does not exceed chosen TTL guarantee or confirmation protocol |
| Report owner changed before approval | Self-approval prohibition rule still enforced |
| Line or document moved to another object | Parent/child relationships rechecked, not just initial ID |
| Subject deactivated in tenant | No new effect created using stale membership status |
| Grant not yet active or expired | Rejected per trusted decision time |
| Decision time equals validUntil | Grant not treated as valid under half-open interval model |
| Same actor, grant from another tenant | No cross-tenant permission use |
| Grant has EDIT but command requires APPROVE | Permission not broadened to another action |
| Permission source times out or indeterminate | Does not default to allow |
| Grant changes while resource version stays unchanged | Separate permission protection detects or coordinates properly |
| Command commits, response lost, then subject loses permission | Not re-executed; result read permission evaluated separately |
| Direct admin or import grant edit paths exist | Do not bypass guard row or epoch relied upon by protocol |
| Transaction fails after recheck | No leftover success state or success audit |

Tests must use independent transactions and observe at the right boundaries. A unit test calling `requireApprove()` with `grant.active=false` checks policy logic, not concurrent permission change defense.

## 16. Implementation patterns to avoid

| Implementation pattern | Remaining gap | Remediation |
|---|---|---|
| Checking permission only at login | Permissions and objects can change afterward | Check per command and object at effect time |
| Trusting authorized flag from frontend or job | Stale results or untrusted data | Rebuild decision from protected context and permission source |
| Calling canApprove right before update without coordination | Permission can still be revoked in between | Define validity point and appropriate lock/version protocol |
| Transaction only on the report | Permission data in other rows or systems remains unprotected | Cover all permission decision dependencies |
| Locking grant only when it exists | Lacks coordination point for permission set mutations | Stable guard or model-appropriate equivalent |
| Treating short TTL as instant revocation guarantee | Window to use stale permission remains | Disclose delay or use stronger confirmation |
| Treating resource version alone as permission proof | Version does not grant rights and may not change on ACL edits | Check permission alongside necessary authority revisions |
| Worker using its own broad privilege | Becomes an over-privileged proxy beyond delegation scope | Separate user-behalf commands from committed system obligations |
| Calling IAM twice and claiming atomicity | No shared transaction with permission system | Explicit coordination protocol or clear lease consistency model |

## 17. Designing recheck for a new operation

Before implementing, answer:

1. At which point in time must permission still be valid for the command to be allowed?
2. Which identity, tenant, object, action, fields, and permission sources does the decision depend on?
3. How do those sources change, and do revocation or edit paths participate in the same protocol?
4. What preserves the check result until use: locks, conditional updates, pinned snapshots, or bounded leases?
5. How are time-based expiration, caching, and external permissions interpreted?
6. Do workers, imports, and retries pass through the same mandatory check boundary?
7. Which tests prove an effective revocation cannot be bypassed by a stale decision?

Authorization recheck is valuable when the permission decision is reconstructed for the exact command, from the right sources, and bound to an execution point with clear semantics. Coordinating the check step with transactions, versions, permission lifecycles, and retry handling prevents stale allow results from becoming a bypass around business rules.
