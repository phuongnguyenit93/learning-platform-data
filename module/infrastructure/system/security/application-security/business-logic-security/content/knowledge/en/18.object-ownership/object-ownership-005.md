# Ownership change approval

In the **Object Ownership** chapter, changing ownership is an action that alters the permission relationship over an object. It can determine who can manage members, export data, change configuration, or continue business workflows. Therefore, the `ownerId` field must not be treated as a descriptive attribute that anyone with edit permission on the object can update.

In the business logic security module, ownership change approval must prevent object hijacking, transferring to the wrong person, reusing stale decisions, or swapping the owner while the system is checking permissions. The mechanism must combine business invariants, state machines, object-level authorization, transactions, and idempotency.

This lesson uses the example of handing over the primary ownership of a project. The illustrative policy requires the current owner to propose, the recipient to accept, and an independent party to approve before the system applies the change.

After this lesson, you will be able to:

- Distinguish object-editing permissions from permissions to propose and approve an ownership change.
- Bind all evidence to the exact object, current owner, recipient, and proposal revision.
- Design acceptance, approval, application, cancellation, and expiration as explicit steps.
- Prevent stale decisions or concurrent requests from overwriting a new ownership relationship.
- Handle derived permissions, caches, background tasks, and external outcomes after handover.

## 1. Changing owner transfers a permission relationship

Suppose a member with permission to edit a project's name and description sends:

```http
PATCH /projects/p-17
Content-Type: application/json

{
  "name": "Operations Project",
  "ownerId": "account-controlled-by-caller"
}
```

If the server binds the entire body to the entity, content-editing permission can turn into ownership hijacking. Knowing the project ID or being a member does not prove the caller is authorized to transfer the owner relationship.

Another variant is an owner-change endpoint that checks a manager role without verifying whether the recipient belongs to the tenant. Data can end up bound to an out-of-scope principal, causing APIs that derive permissions from `ownerId` to behave erroneously.

Clarify what owner means in the system's model:

| Relationship | Possible meaning | Automatically synonymous with owner? |
| --- | --- | --- |
| Creator | Who created the object historically | No |
| Primary owner | Principal holding a management permission set per policy | Per system definition |
| Assignee | Who is responsible for a task | No |
| Payer or cost center | Party tied to cost obligations | Not by default |
| Member or shared user | Holds a subset of access rights | No |

Handing over ownership is not a reason to overwrite `createdBy`, prior approvers, or those who executed earlier transactions. Historical fields must continue to reflect the actual participants.

## 2. Illustrative policy for a sensitive project

Suppose project P17 currently has owner An and proposed recipient Binh, both in tenant T1. The illustrative policy states:

1. Only the eligible current owner may open a transfer proposal through the standard path.
2. The recipient must be a valid, active staff account in the same tenant who is eligible to be an owner.
3. The recipient must be a different individual from the current owner; transferring between two accounts of the same user is a separate administrative workflow in this example.
4. The recipient must accept that exact proposal, not merely open a notification link.
5. A reviewer with authority on the project must approve, independent of both the current owner and the recipient.
6. The project must be in a state allowing handover; for example, only accepted when `ACTIVE`.
7. Each project may have at most one active transfer proposal under the chosen policy.
8. No new owner permissions take effect before the apply step commits.
9. Applying the change must re-verify conditions that may have changed, including source authority, recipient, ownership quota if any, and evidence validity.

Not every object type needs all three parties. A low-risk resource may use a simpler workflow; another object might require multiple approval tiers. The number of steps and independence level must be an explicit policy decision.

Binh's acceptance and the reviewer's approval answer two different questions:

```text
Recipient: I agree to take on this specific ownership relationship.
Reviewer: This handover is permitted under organizational policy.
```

Do not substitute one piece of evidence for the other if policy requires both.

## 3. Locking proposal contents into a snapshot

An ownership-change proposal must fully specify the proposed change:

```text
transferId
tenantId and projectId
fromOwnerPrincipalId
sourceOwnershipEpoch
toOwnerPrincipalId
proposalRevision
policy version and related handover permission scope
proposal expiration
reason and data needed for the decision
```

The recipient and reviewer must provide evidence for that exact snapshot. If the target changes from Binh to Chi after Binh has accepted, the old evidence must not be used to transfer to Chi.

Different version types serve distinct purposes:

| Version | What it helps protect |
| --- | --- |
| `proposalRevision` | Which proposal contents someone accepted or approved |
| `ownershipEpoch` | An ownership generation, incremented when an owner change takes effect |
| `projectVersion` | Detecting concurrent updates on the project record |
| Policy version | Which approval and handover rules were applied |

`ownershipEpoch` catches the case where An was owner, the project transferred to Chi, and then transferred back to An. Comparing only `ownerId == An` misses the intermediate handovers. A proposal created in an older generation must not become valid again.

Not every minor edit to a project needs to invalidate the proposal. However, decision-affecting data such as resource scope, security constraints, or handover obligations must have appropriate versioning and re-evaluation rules. Do not use a stale snapshot to mask that the object changed in meaning.

## 4. Proposal lifecycle and when the owner actually changes

Acceptance and approval can be stored as independent pieces of evidence. These two steps do not necessarily occur in a fixed order unless required by policy.

```mermaid
flowchart TD
    A["Current owner opens proposal"] --> O["OPEN: snapshot locked"]
    O --> T["Recipient accepts exact snapshot"]
    O --> R["Independent reviewer approves exact snapshot"]
    T --> G["Both valid pieces of evidence collected"]
    R --> G
    G --> Q["READY: owner not yet changed"]
    Q --> V["Re-verify and apply atomically"]
    V --> P["APPLIED: new owner effective locally"]
    O --> X["REJECTED / CANCELLED / EXPIRED"]
    Q --> X
```

In this model:

- `OPEN`: the proposal is currently accepting valid decisions.
- `READY`: sufficient evidence exists per policy, yet the owner relationship has not changed.
- `APPLIED`: the owner change at the local authoritative source has committed.
- `REJECTED`: the recipient or reviewer declined according to their respective permissions and rules.
- `CANCELLED`: the proposal was validly cancelled before the apply boundary.
- `EXPIRED`: no longer applicable due to expiration.
- `STALE`: source basis or content is no longer suitable and cannot proceed as-is.

Terminal states must never reopen when an old callback or request arrives. To transfer again after application, the new owner must initiate a new handover workflow per policy.

## 5. Opening a proposal from an authoritative source

Example endpoint:

```http
POST /projects/p-17/ownership-transfers
Idempotency-Key: transfer-p17-to-binh-01
Content-Type: application/json

{
  "targetPrincipalId": "account-binh",
  "expectedProjectVersion": 14,
  "reason": "Handing over project operations responsibility"
}
```

The server must:

1. Authenticate the actor and establish the tenant scope.
2. Load P17 within that scope and verify the actor is the current owner and has permission to open a proposal.
3. Read `fromOwnerPrincipalId` and `sourceOwnershipEpoch` from the stored project.
4. Load the recipient and check tenant, status, principal kind, and ownership eligibility.
5. Check project state and version, plus the rule that no other active proposal exists.
6. Create the snapshot and server-side expiration, then persist the proposal and audit.

Never accept `fromOwnerId`, `approvedBy`, `accepted=true`, tenant, or epoch from the request body as truth. The caller only proposes the target and intent; the server determines authority bases.

Creating a proposal must not simultaneously write the new owner. Do not grant management permissions to the recipient merely because a transfer record points to them.

If the current owner is inactive or unavailable, the standard path must follow policy. Never use a rule like "if no owner is found, let the caller claim it" as a fallback.

## 6. Recipient accepts the right object in the right role

The recipient may send:

```http
POST /projects/p-17/ownership-transfers/tr-8/accept
Content-Type: application/json

{
  "expectedProposalRevision": 2
}
```

The server verifies that the actor is the recipient principal of the current snapshot, still belongs to the tenant, and remains eligible. Having a matching name/email or knowing ID `tr-8` is insufficient.

If an invite link or token is used, verify its purpose, transfer, recipient, and expiration per system mechanism. Possessing a forwarded link does not prove the clicker is the designated recipient.

The acceptance screen must display enough context to make a decision, such as the project, current owner, handover scope, and modeled obligations. It must not implicitly grant read access to all private documents before Binh becomes owner.

Acceptance must be stored with the actual actor, snapshot, and server timestamp. If policy allows withdrawing acceptance before application, withdrawal must compete through the same state mechanism—not just clear a UI flag.

## 7. Independent and properly scoped reviewer approval

The reviewer requires permission to approve owner changes on that specific project, not merely an unscoped general management role.

Checks include:

- The proposal belongs to the right tenant, right project, and is still accepting decisions.
- The reviewer holds sufficient permissions under current policy and scope.
- The reviewer is neither the source owner nor the recipient according to trusted personal identity.
- The reviewed snapshot matches the revision being decided.
- No prohibiting conditions apply, such as the project being deleted or handover data having changed contrary to policy.
- Reason, authentication assurance level, or additional evidence meets requirements if applicable.

Two accounts belonging to the same person do not form two independent parties. If someone acts on behalf of or via delegation, store both the actual actor and represented party, then evaluate conflicts per policy.

If the reviewer wants to change the recipient or permission scope, that is editing the proposal content. A new revision and fresh evidence for the new version are required; never change the target while approving under an old snapshot.

Timeouts do not imply consent. Lacking a reviewer may lead to expiration or task reassignment per policy, but a service account must never be treated as an independent reviewer merely to satisfy the count.

## 8. Java illustration: verifying ownership source and evidence

The following snippet checks part of the readiness conditions against verified server data. Records represent internal models, not DTOs accepting approval flags from clients. The example uses Java 16+ records.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

enum ProjectState {
    ACTIVE, ARCHIVED, DELETING
}

record OwnershipView(
        UUID tenantId,
        UUID projectId,
        UUID ownerPrincipalId,
        long ownershipEpoch,
        ProjectState state) {
}

record TransferSpec(
        UUID transferId,
        UUID tenantId,
        UUID projectId,
        long revision,
        UUID fromOwnerPrincipalId,
        long sourceOwnershipEpoch,
        UUID toOwnerPrincipalId,
        String policyVersion,
        Instant validUntil) {
}

record RecipientAcceptance(
        TransferSpec spec,
        UUID acceptedByPrincipalId,
        Instant validUntil) {
}

record IndependentApproval(
        TransferSpec spec,
        UUID reviewerPersonId,
        Instant validUntil) {
}

final class OwnershipTransferPolicy {
    private OwnershipTransferPolicy() {
    }

    static void requireReady(
            OwnershipView project,
            TransferSpec spec,
            RecipientAcceptance acceptance,
            IndependentApproval approval,
            UUID sourcePersonId,
            UUID targetPersonId,
            Instant now) {
        Objects.requireNonNull(project);
        Objects.requireNonNull(spec);
        Objects.requireNonNull(acceptance);
        Objects.requireNonNull(approval);
        Objects.requireNonNull(sourcePersonId);
        Objects.requireNonNull(targetPersonId);
        Objects.requireNonNull(now);

        require(Objects.requireNonNull(project.tenantId())
                .equals(spec.tenantId()), "TENANT_MISMATCH");
        require(Objects.requireNonNull(project.projectId())
                .equals(spec.projectId()), "PROJECT_MISMATCH");
        require(Objects.requireNonNull(project.ownerPrincipalId())
                .equals(spec.fromOwnerPrincipalId()), "SOURCE_OWNER_CHANGED");
        require(project.ownershipEpoch() == spec.sourceOwnershipEpoch(),
                "OWNERSHIP_GENERATION_CHANGED");
        require(project.state() == ProjectState.ACTIVE,
                "PROJECT_NOT_TRANSFERABLE");
        require(!Objects.requireNonNull(spec.toOwnerPrincipalId())
                .equals(spec.fromOwnerPrincipalId()), "SAME_ACCOUNT");
        require(!sourcePersonId.equals(targetPersonId), "SAME_PERSON");

        require(spec.equals(acceptance.spec()), "ACCEPTANCE_SPEC_MISMATCH");
        require(spec.toOwnerPrincipalId()
                .equals(acceptance.acceptedByPrincipalId()),
                "WRONG_RECIPIENT");
        require(spec.equals(approval.spec()), "APPROVAL_SPEC_MISMATCH");

        UUID reviewer = Objects.requireNonNull(approval.reviewerPersonId());
        require(!reviewer.equals(sourcePersonId)
                && !reviewer.equals(targetPersonId), "REVIEWER_CONFLICT");
        require(now.isBefore(spec.validUntil())
                && now.isBefore(acceptance.validUntil())
                && now.isBefore(approval.validUntil()), "EVIDENCE_EXPIRED");
    }

    private static void require(boolean condition, String code) {
        if (!condition) {
            throw new SecurityException(code);
        }
    }
}
```

Comparing the full `TransferSpec` illustrates that evidence cannot be reused for another transfer, target, or revision. In a real application, you can compare immutable snapshot IDs and database-protected relationships.

This method does not yet verify reviewer permissions, account statuses, current memberships, recipient quota, transfer status, or project version. Identities and evidence must be loaded from authoritative sources; withdrawn or revoked evidence must never be passed in as still valid.

Required fields must be validated when constructing the models. Check results are only meaningful if the service protects the underlying data up to the apply boundary using transactions or an appropriate consistency mechanism.

## 9. Applying the change in a transaction

When the owner is managed in a local database, the apply flow can be:

```text
BEGIN TRANSACTION
  claim authority to process the idempotency key or current operation
  protect project, transfer, and related permission data in a consistent order
  reload owner, ownershipEpoch, and projectVersion
  verify transfer is still the current proposal, neither terminal nor expired
  verify source still has sufficient authority per policy
  verify recipient remains active, same-tenant, and eligible to own
  match acceptance, approval, snapshot, and reviewer authority
  check recipient quota or permission combinations if applicable
  conditionally update owner and increment ownershipEpoch and projectVersion
  update required local permission relationships per handover plan
  transition transfer to APPLIED
  write audit, permission version, outbox, and operation result
COMMIT
```

A guarding SQL update can take the form:

```sql
UPDATE project
SET owner_principal_id = :verified_target_principal_id,
    ownership_epoch = ownership_epoch + 1,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :project_id
  AND owner_principal_id = :expected_source_principal_id
  AND ownership_epoch = :expected_source_ownership_epoch
  AND version = :locked_project_version
  AND state = 'ACTIVE';
```

Exactly one row must be updated. If zero rows are affected, the transfer must not be marked successful. The SQL predicate does not replace evidence and permission checks inside the transaction.

If a mandatory local step such as updating permissions or writing the outcome fails, roll back the entire local transaction. Never leave the owner changed while the transfer remains unapplied, or report transfer success while the old owner remains.

Never hold a database transaction open while waiting for the recipient or reviewer. Human steps are connected via durable stored state; the apply transaction is a short boundary executed once evidence is ready.

## 10. Contention, ownership generations, and recipient quotas

### Two proposals or two applications

If policy permits only one active proposal, opening a proposal must protect that state with appropriate locks, versions, or constraints. Two requests must not both read "no transfer exists" and create two independent valid handover paths.

Even with duplicate-proposal prevention, the apply step must still check source owner and epoch. A bug at creation time must not allow two transfers to both succeed against the same ownership generation.

### Owner changes and then returns

```text
epoch 7: An is owner, opens proposal TR-8 to transfer to Binh
epoch 8: another valid workflow transfers to Chi
epoch 9: a new workflow transfers back to An
```

TR-8 must not be reused simply because the current owner is An again. It was created for epoch 7 and must be treated as inapplicable to epoch 9.

### Recipient concurrently receives multiple projects

If one person may own at most a capped number of projects, two transfers across two different projects can concurrently exceed the quota. Locking individual projects does not protect the recipient's shared quota.

A consistency mechanism over quota data or the relevant set of ownership relationships is required. Choose a consistent lock order so parallel handover workflows do not needlessly deadlock.

### Cancelling or withdrawing acceptance during application

These actions must compete over authoritative state. If cancellation wins before the apply boundary, do not change the owner. If application has already committed, do not return "cancelled, nothing changed"; reversing it requires a new workflow or policy-compliant exception handling.

## 11. Derived permissions and retained permissions after handover

Changing `ownerId` may change a subset of permissions, yet it does not automatically determine every other membership or credential.

| Permission source | What must be specified |
| --- | --- |
| Permissions derived directly from owner | When the former owner loses and the new owner gains corresponding capabilities |
| Separately assigned roles | Kept, removed, or re-evaluated per handover plan |
| Object shares | Whether they persist and who manages them after handover |
| Delegations granted by former owner | Whether they depend on current ownership |
| Permission tokens or caches | Mechanism preventing stale decisions from granting access beyond contract |
| Keys or external integrations | Whether credentials must be handed over, revoked, or rotated via a separate workflow |

In this example, owner permissions are derived from the current owner. An editor role separately assigned to An is not automatically removed unless the handover plan specifies removing it. If the goal is for An to retain zero permissions, specify and enforce that revocation scope explicitly.

New permissions must also not expand beyond the approved owner semantics. A project ownership transfer must not automatically grant tenant-wide administrator roles to Binh.

Caches, tokens, or permission projections need appropriate versioning and validity semantics. Do not merely clear cache on one machine and claim every enforcement point now sees the new owner. Sensitive action gates must read or verify the authority source per stated guarantees.

Historical records such as creator, payee, or prior approvers must never be overwritten with the new owner to simplify data. Doing so can break anti-self-approval rules and the auditability of existing transactions.

## 12. External systems and late-arriving events

If a local owner change must also update a document store, deployment platform, or third-party provider, a single local transaction does not span those external changes.

Determine which source is the authoritative owner record:

- If the local database is authoritative, `APPLIED` may confirm only that the local relationship changed; external sync steps require their own state.
- If the external system is truly authoritative, do not report handover complete before receiving appropriate proof from that source.

The design needs stable operation IDs, an outbox or equivalent durable mechanism, deduplication, and reconciliation. If enforcement points are temporarily inconsistent, establish an explicit policy for sensitive actions during the transition window.

A timeout does not prove the external owner did not change. Never spin up a new operation or revert the local owner before knowing the outcome. Compensating after a handover has occurred is a new action requiring its own conditions and authority.

For late events, match transfer, operation, and ownership generation. A delayed "An transferred to Binh" event from an old epoch must never overwrite Binh's subsequent valid transfer to Chi.

Projection consumers should use authoritative versions or ordering so stale states cannot overwrite newer states. Arbitrary timestamps inside messages do not by themselves prove causality.

## 13. Idempotency, expiration, and terminal evidence

After a successful application where the response was lost, retrying with the same intent must return the matching outcome without bumping the epoch or causing additional side effects.

| Scenario | Required behavior |
| --- | --- |
| Same key, same transfer and applied revision | Do not re-execute; return outcome per current view permissions |
| Same key but different project or target | Reject reuse of key for a different intent |
| Different key on an already applied transfer | Do not trigger a second owner change |
| Acceptance or approval from an old revision | Does not count toward current content |
| Stale link after cancellation or expiration | Does not revive transfer or change owner |
| Duplicate callback | Does not bump epoch or grant permissions again |

An idempotency key is not an access credential. After handover, An may no longer hold permission to read the full project; viewing transfer receipts requires its own policy and must return only permitted fields.

Proposal, acceptance, and approval deadlines must be checked against authoritative time at the defined boundary. Expiration never implies acceptance or approval; creating a new proposal must go through all mandatory steps again.

Retain necessary history or tombstones per policy to recognize closed transfers, duplicate messages, and late-arriving outcomes. Purging records too early can make stale links or old operations impossible to reconcile.

## 14. Tenant migration and access recovery are separate workflows

The example permits handover only between principals in the same tenant. The server must verify tenant relationships for the project, source owner, recipient, and reviewer using authoritative data.

Moving a project to another tenant can affect child data, members, obligations, integrations, and security policies. Never implement it by widening this endpoint to patch `tenant_id`.

When the current owner leaves the company or becomes unreachable, the system may provide an administrative recovery workflow. That workflow requires dedicated permissions, evidence, independence checks, scope, and auditing. Never pretend the former owner consented by forging acceptance or signatures under their name.

Admin tools, imports, CLIs, and workers must also obey the same boundaries or an explicitly authorized exception path. A secure public endpoint cannot protect the system if routine admin scripts still allow arbitrary owner edits.

Permissions to edit policies, identity mappings, or execution credentials are also part of the trust boundary. Someone who can make themselves a reviewer or alter personal identity mappings can defeat independence if those changes go uncontrolled.

## 15. Permission, content, and lifecycle test matrix

| Test case | Outcome to preserve |
| --- | --- |
| Valid owner proposes, right recipient accepts, independent reviewer approves | Owner changes only after the valid apply step |
| User with description-edit permission sends `ownerId` | Ownership relationship does not change |
| Out-of-scope user opens transfer using real project ID | Does not create proposal or leak unauthorized data |
| Recipient belongs to another tenant or is inactive | Cannot be applied via the normal path |
| One person uses two accounts as source and target | Blocked under the example's distinct-person policy |
| Source owner or recipient acts as reviewer | Insufficient independent evidence |
| Third party knows the accept link | Cannot accept in place of the designated recipient |
| Target or revision modified after evidence collected | Old acceptance or approval cannot be reused |
| Project transitions to `DELETING` | Transfer cannot apply merely because prior evidence was complete |
| Expired, cancelled, or rejected transfer | Cannot reopen via stale link or request |
| Two accounts of the same reviewer used to evade conflict | Decision relies on appropriate personal identity |

Always include a valid control case. If every request is blocked due to wrong routes, missing data, or invalid targets, the test suite has not proven ownership controls.

Verify owner, epoch, version, permission relationships, transfer state, audit, and outbox after the operation. An error response is insufficient if the owner still changed or an external handover intent was emitted.

## 16. Testing concurrency and mid-step failures

| Scenario | Invariant or behavior to maintain |
| --- | --- |
| Two requests open a transfer simultaneously | Never produces two active proposals violating policy |
| Two workers apply the same transfer | Only one owner change and epoch increment |
| Cancel or withdraw acceptance races with apply | Outcome follows the decision boundary; no false cancellation after commit |
| Owner changes and returns to the same principal | Proposal from old epoch remains unusable |
| Recipient disabled or reviewer loses authority before apply | Re-evaluated under chosen validity policy |
| Two projects concurrently transfer to someone near quota | Shared quota is not exceeded due to locking only per project |
| Failure after updating owner but before saving transfer | Mandatory local state rolls back together |
| Response lost after commit | Retry does not change owner or bump epoch again |
| External provider changed owner before timing out | Reconcile old operation; do not assume unapplied |
| Stale event arrives after a newer transfer | Does not overwrite newer-generation owner |
| Permission cache still holds old owner | Behavior matches stated freshness guarantees |
| Import or admin API attempts direct owner edit | Blocked or routed through authorized exception workflow |

Transaction and contention tests require controlled execution schedules and appropriate storage. Mocking two successful updates or calling endpoints sequentially does not prove mutual exclusion under concurrency.

For external side effects, capture outbound calls at an independent test boundary to detect effects sent before a request failed. Do not inspect only local database state after rollback.

## 17. Auditing and status visibility for participants

Audits must explain:

```text
project, tenant, transfer, and revision
source owner, target owner, and sourceOwnershipEpoch
actual actor opening the proposal
recipient acceptance or rejection, timestamp, and snapshot
actual reviewer, permission scope, and decision
policy version and key conditions evaluated
application timestamp, project version, and before–after ownershipEpoch
operation, external sync outcome, cancellation, or related reconciliation
```

Clearly distinguish "awaiting recipient," "awaiting reviewer," "ready but not yet applied," "owner changed locally," and "syncing or reconciling." An acceptance email is not proof that Binh already holds owner permissions.

Notifications should emit from committed intent. Notification delivery failures are retried without reversing or repeating the handover decision.

Participants may view only data suited to their role. Reviewers or recipients need decision context, yet do not automatically gain read access to every project document. Restrict status APIs, notification links, and receipts after ownership has changed.

Monitor attempts to alter owners via PATCH, use wrong-revision evidence, apply stale-epoch proposals, and invoke exception admin actions. Never log invitation tokens, credentials, or integration secrets for monitoring.

## 18. Applying ownership change approval to your system

1. Define which permissions and obligations the owner relationship carries, separate from creators or assignees.
2. Specify who may propose, who must accept, and who must independently approve.
3. Lock the snapshot covering object, source, target, ownership generation, revision, and policy.
4. Design evidence and proposal states without changing the owner before the apply boundary.
5. Re-check source authority, recipient eligibility, reviewer, state, and quota at application time.
6. Update the owner and mandatory local data in a versioned, deduplicated transaction.
7. Explicitly specify which permissions are lost or retained, and how caches, tokens, and external systems behave.
8. Separate tenant migration, administrative recovery, and compensation into dedicated authorized workflows.
9. Test target swapping, self-approval, stale epochs, concurrent application, timeouts, and late events.

Ownership change approval protects a specific transfer of authority. Evidence is valid only when bound to the right source, right recipient, and right object generation, then consumed at an apply boundary that concurrent operations cannot bypass.
