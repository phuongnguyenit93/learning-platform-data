# Administrator action scope

## 1. Administrative permissions must have business boundaries

An administrator may need to lock accounts, modify operational configuration, cancel orders, or grant permissions to colleagues. However, the role name `ADMIN` does not answer what they are allowed to do, on whose data, and in what state. If an endpoint only checks `isAdmin()`, an administrator account for one store could modify another store's data, or an operations account could alter policies itself to legitimize prohibited operations.

**Administrator action scope** is the scope within which an administrative action is permitted to take effect. This scope includes the specific action, tenant, target object, data fields, state, impact limits, and validity period. It also defines whether an administrator can propose, approve, execute, or delegate that action.

In business logic protection, administrative permission is one input to the authorization decision. It does not automatically override business invariants: a paid order must not have its original price silently changed, an approval must not be reused for different content, and a retried command must not produce a second effect.

After this lesson, you can:

- Describe administrative permissions using specific actions and scopes instead of roles alone.
- Separate platform administration, tenant administration, and permissions over business data.
- Design permission granting, approval, and delegation so that self-escalation is not possible.
- Enforce the same scope across single APIs, batch jobs, workers, and operational tools.
- Handle permission changes concurrent with command execution using transactions and clear effective-time policies.
- Test scope-bypass vectors via parameters, states, retries, and policy changes.

The roles, states, limits, and scenarios below belong to a hypothetical multi-tenant commerce system. They illustrate design patterns, not a universal configuration for every organization.

## 2. What dimensions make up an administrative scope?

### 2.1. Do not collapse all capabilities into one admin flag

Consider the requirement: "Allow regional administrators in the South region to cancel unpaid orders of tenant A during their shift." This sentence contains multiple independent conditions:

| Scope dimension | Question to answer | Example |
| --- | --- | --- |
| Identity | Who is actually performing the operation? | Staff member `admin-17` |
| Action | What task is allowed? | `admin.order.cancel_unpaid` |
| Tenant | Which organization owns the data? | `tenant-A` |
| Object | Which group of objects may be affected? | Orders belonging to the assigned region |
| Data fields | Which values may be changed? | Cancellation reason; excluding price or tenant |
| State | At which stage may it be performed? | Order awaiting payment, payment not started |
| Impact | What are the per-command and cumulative limits? | Order count limit per task and per shift |
| Workflow | Propose, approve, or execute? | Bulk cancellation requires separate approval |
| Time | When is the permission valid? | Within the granted period |
| Authentication condition | Does the session meet the requirements? | Sensitive actions require step-up authentication |

These dimensions must be verified against authoritative data. For example, an order's region is taken from the server-side record; the browser cannot simply send `region=South` to turn another order into an in-scope order.

### 2.2. Combining permissions and conditions properly

An authorization decision can be expressed as:

```text
ALLOW(actor, action, target, command, context) when:
  actor is active and session is valid
  an effective grant exists for the action and target scope
  current object attributes fall within that scope
  all fields requested for modification are permitted
  state transition and parameters satisfy business rules
  applicable limits or restrictions are not exceeded
  required approval is still valid and matches the command
  separation-of-duties rules are not violated
```

If any condition is missing, deny. For sensitive actions, clearly define how multiple grants combine. For example, a grant allowing cancellation of tenant A's orders and a grant allowing read access to tenant B must not be combined into permission to cancel B's orders. Permissions and scope must stay coupled within the same grant or within a combination mechanism clearly defined by policy.

Mandatory restrictions such as a suspended account, an object under investigation hold, or a forbidden state transition must still be evaluated. If a valid exception exists, it must be an explicitly modeled business flow, not an implicit "admin is always allowed" rule.

## 3. Separating platform, tenant, and business data administration

### 3.1. Technical privilege does not equal business permission

An operator may need to deploy services or view system health metrics. They do not implicitly need permission to change a customer's payout details. Conversely, a store administrator can manage store staff but must not modify platform-wide authentication policies.

These can be separated into:

- **Platform administration:** managing tenant lifecycles, shared configuration, or system operations.
- **Tenant administration:** managing assigned capabilities within a specific tenant.
- **Business administration:** performing operations such as canceling orders, creating adjustments, or approving refunds within a granted scope.
- **Permission administration:** proposing, approving, and revoking grants under a separate delegation model.

These groups can be assigned to different people. If one person needs multiple permission groups, still store and verify each capability individually; do not convert everything into an omnipotent flag.

### 3.2. Illustrative scope matrix

| Action | Tenant admin | Finance admin | Security admin | Platform operations |
| --- | --- | --- | --- | --- |
| View orders belonging to assigned tenant | Conditional | By assignment | Not by default | Not by default |
| Cancel unpaid order | Conditional | Not by default | Not by default | Not by default |
| Create financial adjustment | Propose only if granted | Conditional, requires risk-based approval | Not by default | Not by default |
| Propose permissions for staff | Within delegated permission domain | Within delegated permission domain | Per grant policy | Not by default |
| Approve sensitive grant | Not by default | Within finance domain | Within security domain | Not by default |
| Change deployment configuration | No | No | Not by default | Within system scope |
| Access tenant data for incident troubleshooting | Not outside assigned tenant | Not outside assigned scope | Per specific grant | Requires separate data grant |
| Directly edit price of a finalized order | No | No; use business adjustment | No | No |
| Delete audit logs to hide operations | No | No | No | Not via application admin capabilities |

The matrix illustrates default permissions in the example. It does not replace object, state, or approval checks at the time of use.

Infrastructure accounts with privileges on the database or servers can act outside the application authorization layer. Therefore, infrastructure credentials must be restricted, accounts separated, and operations monitored at the operational layer. Application policy alone cannot stop someone who already has full permission to modify its own backing store.

## 4. Representing grants with an explicit scope

### 4.1. Illustrative data model

```yaml
grantId: grant-731
actorId: admin-17
permission: admin.order.cancel_unpaid
tenantIds:
  - tenant-A
regionIds:
  - region-south
allowedInputFields:
  - reasonCode
  - operatorNote
allowedOrderStates:
  - AWAITING_PAYMENT
maxTargetsPerCommand: 20
validFrom: "2026-11-22T01:00:00Z"
expiresAt: "2026-11-22T09:00:00Z"
parentGrantId: delegation-root-9
delegationAllowed: false
revokedAt: null
```

This is an example of a grant model, not a configuration file to create in a project. The server manages authorization fields. The client may only send fields belonging to the action's contract.

`allowedInputFields` applies to business fields being modified. Fields such as command ID, expected version, or idempotency key are separate control data that still require format and semantic validation, but are not permissions to modify order attributes.

Constraints in a grant may only narrow general business conditions. If a grant accidentally contains `COMPLETED` in `allowedOrderStates`, the order cancellation service must still block it when the state machine does not allow direct cancellation from that state.

### 4.2. Conventions that must avoid ambiguity

Do not use an empty list to mean "all tenants" in one place while interpreting it as "no tenants" elsewhere. There should be an explicit representation for platform-wide scope, granted only through special policy. If scope is missing or cannot be parsed, deny—do not automatically convert it into a wildcard.

If an organizational tree exists, it is necessary to determine whether a grant on a parent organization includes tenants created later. Dynamic scope can expand permissions without re-granting. The system must explicitly choose between a fixed-list scope or a current-relationship scope, and evaluate the impact whenever organizational structure changes.

For coupled restrictions, do not represent them as independent lists if doing so loses their relationship. For example, permissions on `(tenant-A, region-south)` and `(tenant-B, region-north)` must not turn into every combination of the two tenants and two regions. Store tuples or predicates with exact semantics.

## 5. Granting and delegation without creating self-escalation paths

### 5.1. Execution permission differs from granting permission

An administrator allowed to cancel orders does not automatically have permission to grant that capability to others. To delegate, they need a grant-management permission with explicit limits on recipients, permission types, scope, duration, and delegation depth.

A child grant must be a subset of the domain the grantor is allowed to delegate, not merely a subset of what they can currently execute. For example, someone with broad operational permissions due to on-call duty but without delegation permission must not create long-lived grants for other accounts.

Required checks when creating a child grant include:

1. The child permission belongs to the delegable permission set.
2. The child grant's tenants and object predicates are no broader than the delegable scope.
3. Impact limits are no higher, and approval requirements are no weaker.
4. The validity period does not exceed the parent's duration and policy grant caps.
5. The recipient is eligible and does not violate conflict-of-duty rules.
6. The parent chain is still valid and does not exceed the allowed depth.

Proving a subset relationship is easier if scope uses bounded structures such as ID sets, value ranges, or explicit scope pairs. For arbitrary predicates, do not assume comparing two policy strings proves containment. You can restrict the policy language or require specialized approval for scopes that cannot be automatically verified.

### 5.2. Revocation must affect the delegation chain

If a root grant is revoked while child grants remain active, revocation fails to achieve its goal. You can check chain validity at use time or invalidate child grants through a mechanism with consistency guarantees. Caches must obey the chosen revocation requirement and not keep allowing access solely because stale data has not reached its TTL.

For example, if policy requires revocation to take effect immediately for new commands, relying solely on long-lived signed tokens carrying permissions is insufficient. You need the ability to check permission versions, grant status, or a corresponding revocation mechanism.

### 5.3. Preventing self-modification of rules to bypass controls

The following permissions can indirectly create greater impact than a direct action:

- Lowering mandatory approval thresholds or assigning oneself as an approver.
- Modifying role templates so every tenant admin gains platform-wide permissions.
- Moving a customer into an object group under one's own supervision.
- Changing an object's owner or tenant before acting on it.
- Disabling logging, alerting, or transaction limits.

Therefore, modifying policies and modifying scope-determining relationships are also sensitive actions. They require dedicated permissions, policy versioning, impact checks, and independent approval when needed. Someone only permitted to perform business operations is not implicitly allowed to alter authorization conditions for those same operations.

## 6. Binding administrative commands to approved content

### 6.1. Approving a specific intent

A line saying "admin action approved" is not enough for a bulk cancellation or financial adjustment command. Approvers must know what action they are approving, on which objects, and with what parameters.

A command can store:

```text
command_id, command_revision
actor_id, requester_id
action, tenant_id
target_ids or target-set snapshot identifier
normalized_parameters and request_fingerprint
expected_target_versions or permitted modification conditions
reason_code, incident_or_change_reference
requested_at, expires_at
approval_id, approver_id
policy_version
state, execution_result
```

The fingerprint is computed from canonically represented content to detect tampering; it does not replace the data approvers need to read. Changing the action, tenant, target set, or sensitive parameters must create a new revision and re-evaluate approval.

For operations requiring two independent people, the requester must not self-approve. Approvers must also have authority over the specific scope and impact level of the command, not just a generic approve permission.

### 6.2. Illustrative command lifecycle

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit for approval
    PENDING_APPROVAL --> APPROVED: Sufficient approvals
    PENDING_APPROVAL --> REJECTED: Reject
    APPROVED --> ACCEPTED: Re-verify and accept command
    APPROVED --> EXPIRED: Expired before acceptance
    APPROVED --> INVALIDATED: Content or conditions changed
    ACCEPTED --> EXECUTING: Start processing
    EXECUTING --> SUCCEEDED: Completed
    EXECUTING --> PARTIALLY_SUCCEEDED: Partially completed
    EXECUTING --> FAILED: Determined failed
    DRAFT --> CANCELLED: Cancel proposal
    PENDING_APPROVAL --> CANCELLED: Cancel proposal
    APPROVED --> CANCELLED: Cancel before acceptance
```

`PARTIALLY_SUCCEEDED` applies only to actions where policy permits partial processing, such as a batch of multiple independent orders. For an action that must be atomic within the same database, do not use this state to mask a partially written transaction.

A command that has produced external effects may require reconciliation before a final outcome is determined. Do not conclude `FAILED` solely from a timeout and then re-run it with a new identifier. Canceling an unexecuted proposal and compensating an already-occurred effect are two distinct actions.

## 7. Enforcing scope at data write time

### 7.1. Unpaid order cancellation API example

```http
POST /admin/tenants/tenant-A/orders/order-501/cancel-unpaid
Idempotency-Key: cancel-order-501-example
Content-Type: application/json

{
  "expectedOrderVersion": 12,
  "reasonCode": "DUPLICATE_ORDER",
  "operatorNote": "Reconciled with original request"
}
```

In this example, the action is only valid when the order is in `AWAITING_PAYMENT` state and payment is in `NOT_STARTED` state. Orders that are currently paying, payment-authorized, or captured must go through their corresponding workflows; they must not be forced into the unpaid cancellation branch.

The server must:

- Obtain the actor from the authenticated session, not accept `actorId` or `isAdmin` from the payload.
- Determine permitted tenants from grants; `tenant-A` in the URL is still only the requested target.
- Load the order by both ID and permitted tenant, then verify region or object-group scope against the actual record.
- Accept only fields belonging to the contract; do not directly map the payload onto the entire entity.
- Check version, current state, and business conditions before modifying.

Fields such as `tenantId`, `ownerId`, `price`, `paymentState`, `approvedBy`, and `state` must not be modified via this endpoint. Having a setter in Java does not mean an attribute is permitted to be updated from an administrative request.

### 7.2. Keeping the decision and mutation consistent

Conceptual flow within the same local transaction:

```text
authenticate actor
validate command schema

begin transaction
  claim idempotency record for the scoped command
  load and synchronize effective grant and relevant policy version
  load order with authorized tenant scope and concurrency control
  verify object scope, permitted fields, current state and expected version
  verify approval when required
  reserve relevant administrative impact quota when required
  perform the permitted state transition
  record command result, audit event and durable outbox event
commit

return accepted or completed result according to the action contract
```

This is an algorithmic description, not standalone runnable code. It emphasizes that scope verification and mutation must not be separated into two unprotected points in time. If the order's region or tenant changes, or payment starts between the check and the write, the earlier decision may no longer hold.

Record locking, version-conditional updates, or equivalent mechanisms can be used. For example, an update must constrain ID, resolved tenant, expected version, and permitted state simultaneously. If the update does not affect the expected number of rows, do not return success; handle the conflict or reject according to the contract.

Optimistic locking on the order only protects changes that participate in updating that version. It does not automatically protect against a grant revoked in another table, changed policy configuration, or cumulative quotas across multiple orders. Related data needs its own synchronization mechanism and consistent lock ordering when locks are used.

In the order cancellation example, the payment flow must also coordinate on the same state or appropriate version. If only the cancellation flow respects the lock while the payment flow ignores it, conflicting outcomes can still occur.

### 7.3. Defining the effective time of revocation

You must answer precisely: "What happens if permission is revoked at the exact moment a command is submitted?" One illustrative policy is:

- Command acceptance and grant revocation are serialized over an authoritative permission state.
- If revocation takes effect before the command is accepted, the command is rejected.
- If the command was accepted beforehand, it proceeds under the policy for in-flight commands; new commands are blocked.
- For especially sensitive commands, policy may require re-verification prior to external effects and allow safe cancellation if not yet executed.

The effective boundary must match the actual storage and execution design. Writing a `policyVersion` into logs is useful for traceability, but does not by itself prevent decisions based on stale permissions. Caches or remote authorization services must meet the consistency level required by the business.

## 8. Batch operations, search, and background tasks must not expand scope

### 8.1. Permission on one object does not grant bulk operations

Canceling one order and canceling ten thousand orders differ in impact. Separate permissions or capabilities can be used for batch operations, along with per-command size limits, cumulative quotas, and risk-based approvals.

A batch command must not check permission on the first item and assume the remaining items are valid. Every target must be checked, or an equivalent set-based check with full guarantees must be used. A batch mixing IDs from multiple tenants must be handled according to an explicit policy; no out-of-scope item may be modified.

With partial processing, the result must indicate which targets succeeded, were rejected, conflicted, or are still processing, within what the actor is permitted to see. Retries may only resume the parts without effects under the original identifier, not re-run the entire batch as a new command.

### 8.2. Preventing the target set from expanding after approval

Suppose an approver previews 50 orders matching an "unpaid" filter, but the worker runs an hour later and re-queries the same filter to get 5,000 orders. If approval was only for the 50 orders, running on the new set exceeds the approved content.

Two design choices must be distinguished:

1. **Fixed snapshot:** lock the list of IDs or an identified snapshot; approval is bound to that set. At execution time, still verify each object's current state and scope.
2. **Explicitly authorized dynamic set:** the approver approves the predicate, time range, count limit, and impact limit; the worker enforces those exact constraints.

A preview screen does not automatically create a snapshot. If objects change after preview, there must be a policy to check versions, exclude items, or require re-approval. Do not use a preview as proof that all subsequent states remain valid.

### 8.3. Preserving context during background execution

A worker needs the command ID, initiating actor, tenant, target set or snapshot, locked parameters, grant basis, and approval. This data must be stored in a trusted location and protected from unauthorized modification. Workers should load accepted commands rather than accept arbitrary content and execute it with broad service account privileges.

An outbox written in the same transaction as the command prevents losing events after commit. Consumers still need deduplication. If external database-external effects exist, use stable business identifiers for retries and reconciliation; an outbox does not by itself stop external systems from creating duplicate effects.

Before a worker runs, the defined effective-time policy must be applied: re-verify permissions if required, or execute strictly within the accepted commitment scope. Do not let a service account inadvertently allow parameters the original actor was not authorized to propose.

### 8.4. Read permissions also have an impact scope

Search, reporting, data export, and downloading batch results must restrict tenants, objects, and data fields just like single-item APIs. Someone allowed to view an aggregated list is not necessarily allowed to download an export containing raw data.

A file download URL may persist after permissions are revoked. Appropriate expiration, authentication, and permission checks must be enforced at download time, not only when the report is generated. Idempotency results containing sensitive data must also be protected on re-reads.

## 9. Idempotency and impact quotas

### 9.1. Distinguishing a retry from a new intent

An idempotency key helps recognize resends of the same command. The key scope may include tenant, actor, and action; the record stores the fingerprint of normalized content, command ID, and API-contract result.

- Same key and same content: return the status or result of the prior command after checking current view permissions.
- Same key but different content: report a conflict without altering the semantics of the already-accepted command.
- Command in progress: return processing status without creating another independent task.

Two administrators might use two different keys for the same approved proposal. Therefore, additional business constraints are needed—for instance, one proposal revision may be bound to at most one execution command. State transitions and approval consumption must be atomic so two competing requests cannot both succeed.

For batch commands, per-target state and sufficiently stable identifiers must be stored to resume after interruption. Simply storing a "batch started" flag is not enough to know which items already produced effects.

### 9.2. Quotas must resist splitting

If each command allows canceling at most 20 orders, a user could still send 100 commands. To control impact, limits can be added per actor, tenant, shift, or appropriate time window.

Cumulative limits must be checked and reserved atomically on a shared resource. Counting commands in one query and writing a new command separately can allow concurrent transactions to exceed the quota. When a command fails or is canceled, returning quota must also follow policy and happen at most once.

Rate limits restrict velocity; idempotency prevents repeated effects of the same intent; impact quotas limit total business scale. These three mechanisms solve different problems and must work together.

## 10. Emergency permissions and operational tools

During incident response, an administrator may need temporarily broader permissions. An emergency flow should specify:

- Who can propose, who approves, or what basis authorizes an emergency exception.
- Action, tenant, objects, duration, and maximum impact level.
- Step-up authentication requirements and related incident ID.
- Which conditions are superseded and which invariants remain mandatory.
- How revocation, notifications to monitoring teams, and post-incident review work.

For example, emergency permission may allow viewing diagnostics for a tenant outside the regular schedule. It does not implicitly allow adjusting balances, changing payout accounts, or deleting audit logs. If a special business exception exists, it must be modeled as a separate controlled action.

Command-line tools and runbooks should invoke protected business commands, recording the individual actor and command ID. A script running under a shared all-powerful account without recording the requester weakens both authorization and investigation.

Cases requiring direct data fixes need a separate operational procedure: precisely identifying the data set, side effects, approvals, verification, and recovery. In applications with outboxes, caches, or derived data, editing one database row does not guarantee a consistent business state. Do not turn exception-fixing paths into ordinary administrative APIs.

## 11. Auditing must explain both permissions and outcomes

A useful audit event for an administrative action should link:

| Data group | Contents |
| --- | --- |
| Subject | Real actor, executing account, admin session or delegation |
| Scope | Tenant, object type, IDs or target-set snapshot |
| Intent | Action, command ID, revision, reason code, change or incident reference |
| Authorization | Grant ID, related delegation chain, policy version, approval ID |
| Change | Modified business fields, before and after states where appropriate |
| Outcome | Rejected, accepted, executing, succeeded, partial, or determined failure |
| Traceability | Correlation ID, idempotency record, timestamps, and external effect identifiers |

Do not write passwords, tokens, authentication codes, or full customer profiles into logs. For sensitive modified data, log field types, masked values, or references to protected records rather than copying verbatim.

"Command accepted" and "effect completed" events must be distinguished. Auditing committed changes should be durably persisted in the same transaction or via a durable outbox. Rejection events need an appropriate write path so they are not lost when a business transaction rolls back.

The application must not grant the same person permission to delete traces of operations they just performed. Protecting the audit store from infrastructure admins requires additional controls at the storage and operational layers, not just an application permission.

Signals worth investigating include repeated out-of-scope tenant attempts, creating grants right before sensitive operations, many small commands just below approval thresholds, changing policies and immediately executing, and repeated emergency-privilege usage. Alerts should be tied to evidence and context; do not infer intent from a single metric alone.

## 12. Testing scope bypasses and common flaws

### 12.1. Logic attack test matrix

| Scenario | How to test | What must be asserted |
| --- | --- | --- |
| Wrong-tenant admin | Use grant A with B's URL or ID | Cannot read, modify, or trigger tasks affecting B |
| Wrong region within same tenant | Select an order outside the assigned region | Rejected based on the object's true attributes |
| Incorrect grant combination | Have cancel permission in A and read permission in B | Does not derive cancel permission in B |
| Mass assignment | Add `tenantId`, `state`, `price` to payload | Out-of-contract fields not updated; out-of-schema input should be rejected |
| State machine bypass | Directly cancel an order being paid or already paid | Does not enter the unpaid cancellation branch |
| Self-granting | Call grant API to add permissions to oneself | Does not succeed outside policy-permitted workflows |
| Over-scoped delegation | Create child grant broader than parent tenant, impact, or duration | Rejected; no effective grant created |
| Parent grant revocation | Use child grant after revocation | Blocked per the defined effective-time policy |
| Post-approval edit | Change target set or parameters of an approved command | Old approval does not authorize new content |
| Self-approval | Requester approves a proposal requiring two people | Does not create a valid approval |
| Policy-modification abuse | Lower approval threshold then run business operation | Policy change is subject to separate permission and approval |
| Object scope change | Move region or tenant while command is pending | Current checks apply; stale decision not used unconditionally |
| Concurrent permission revocation | Synchronize revocation and command acceptance transactions | Result obeys the designed effective-time boundary |
| Payment racing with cancellation | Let two flows act on the same order concurrently | No result violates state machine or payment invariants |
| Mixed-scope batch | Mix valid IDs with out-of-scope IDs | No unauthorized item is modified |
| Target set changes after preview | Increase matching objects before worker runs | Approved snapshot or dynamic limits are enforced accurately |
| Same-key retry | Resend same command multiple times | One command and business-correct effect count |
| Different keys, same proposal | Two actors execute the same approved revision | At most one approval consumption and one valid command |
| Splitting impact | Multiple small commands running concurrently | Cumulative quota is not exceeded |
| Duplicate worker delivery | Replay an already-processed message | Completed effects are not repeated |
| Post-revocation result read | Download old report or idempotency result | No data disclosed outside current permissions |

Tests must verify final data, command status, approvals, quotas, outbox, and effects on simulated services if present. An HTTP 403 does not prove the system is safe if a worker still receives a mutation command.

For race conditions, actively create overlapping timing using barriers or test synchronization primitives. Two sequential requests do not verify the boundary between permission checks and data updates.

### 12.2. Design flaws to recognize

**`isAdmin()` as the sole condition.** Overly broad roles erase action and object boundaries. Business services must evaluate scoped permissions together with state conditions.

**Trusting tenant from headers or URLs.** That is request input. It must be cross-checked against grants and objects loaded from a trusted source.

**Checking at the UI or gateway and skipping inside the service.** Other call paths can still reach the same logic. Core rules must protect where mutations happen.

**Sharing one admin account across multiple people.** Loses the real actor, hinders individual revocation, and breaks separation of duties. Use individual identities and record delegation context if needed.

**Approving only a task name.** "Approve running batch" does not bind tenant, target set, or parameters. Approvals need to bind to specific content and a validity period.

**Treating dry-run as authorization.** Dry-run only reflects data at preview time. At write time, scope, state, and limits must still be verified.

**Giving workers full privileges because they run internally.** An internal source does not prove valid intent. Workers must execute bound commands under the policy for pending authorizations.

**Logging as a substitute for pre-operation controls.** Audits aid investigation, but do not protect money or state already modified erroneously. Block invariant violations before commit.

## 13. Design exercise

A multi-tenant platform wants to provide a feature where "administrators cancel unpaid orders by assigned region." One command can contain multiple orders and execute in the background. An order may begin payment while the command is pending; an administrator's grant may also be revoked at any time.

Design:

1. Permissions and scope schema, including tenant, region, allowed input fields, states, and validity period.
2. Policies separating single-order cancellation, bulk cancellation, grant issuance, and approval.
3. How to bind target-set snapshots to approvals; how to handle objects that change after approval.
4. Transaction boundaries coordinating order cancellation, payment, quotas, command results, and outbox.
5. Idempotency keys, deduplication business identifiers, and per-target retry mechanisms.
6. Effective-time boundary when revoking a parent grant or actor's grant during command acceptance.
7. Audit events for rejection, acceptance, execution, and completion.
8. At least eight tests covering cross-tenant access, self-escalation, post-approval tampering, concurrency, and duplicate message delivery.

The design must explain why an administrator with a valid account still cannot expand tenants, alter the price of a finalized order, over-delegate scope, or cause impact exceeding approved content. At the same time, every valid operation must have a clear execution path, preserve invariants, and leave sufficient operational evidence.
