# Ownership history

A current owner column identifies who currently owns an object, yet it is insufficient to explain whom the object has passed through or why a past action was permitted.

For example, A creates a purchase order and transfers it to B. Later, B transfers it onward to C. If the system retains only `ownerId=C`, investigating A's and B's actions lacks context. Conversely, if the system lets anyone who ever owned the order edit it, history becomes an unintended privilege path.

This lesson belongs to the **Object Ownership** chapter in business logic security. The focus is on recording, protecting, and using ownership history to explain changes while keeping current permissions, tenants, state machines, approvals, and transactions accurate.

## 1. Distinguishing current ownership, history, and provenance

| Fact | Question it answers |
|---|---|
| Current owner | Who currently owns the object according to the authoritative source? |
| Ownership history | How did ownership change from whom to whom, and on what basis? |
| Creator or maker | Who actually created the record or prepared its content? |
| Assignee | Who is currently assigned to a specific task? |
| Decision history | Who submitted, approved, rejected, or executed on which content? |

These relationships can overlap without being identical. Transferring ownership must not automatically rewrite the creator or erase the fact that someone prepared the content.

### 1.1. Three-owner example

```text
Phase 1: A owns the order, ownershipEpoch = 1
Phase 2: B owns the order, ownershipEpoch = 2
Phase 3: C owns the order, ownershipEpoch = 3

createdBy remains A
```

Having owned the order in the past does not grant A current permissions. Having been allowed to edit in the past also does not prove B's subsequent changes are valid.

When evaluating a past action, examine ownership at the relevant point in time alongside the permissions, state, content, and policy in effect then. Ownership history is one factual input, not the entire authorization decision.

### 1.2. Preserving separation-of-duties trails

If policy prohibits the maker from self-approving, transferring ownership from A to B does not make A independent of content A prepared.

Similarly, transferring back to A does not erase A's earlier actions. Relevant rules must rely on exact principals and action history rather than looking only at the latest owner.

Never treat an owner change as a way to reset approvals, accountability, or conflict relationships without explicit policy.

## 2. Invariants of ownership history

A design must protect:

1. Every accepted owner change has a record linked to the exact tenant and object.
2. The prior owner of a transfer matches the protected state at transfer time.
3. The new owner is a principal permitted to receive under policy.
4. Change ordering is deterministic within the object's scope.
5. Current owner state and the corresponding transfer record are saved consistently.
6. A transfer never deletes or rewrites relationships that already occurred.
7. Retries never create an additional business transfer.
8. History never automatically grants current permissions to past owners.
9. Readers, exporters, or editors repairing history require proper authority.
10. Unknown data is never fabricated into a seemingly complete history.

In a single-owner-at-a-time model, avoid having two owners active simultaneously for the same scope. If the business genuinely supports multiple concurrent owners, model the relationship set and corresponding permission rules rather than interpreting it as two conflicting single-owner transfers.

### 2.1. Ownership scope must be typed

A relationship can be scoped by:

```text
tenant + objectType + objectId + ownershipKind
```

For example, the business owner and the cost-center owner may be two separate relationships. Transferring the cost-center owner does not implicitly transfer all ownership rights.

An owner may also be a person or a group. Store the principal kind alongside the identifier from an authoritative source instead of mixing group IDs and user IDs in an ambiguous string.

## 3. Data model: current state and transfer events

One option is keeping current state on the object and writing change events within the same transaction.

```text
BusinessObject:
    tenantId
    objectType
    objectId
    currentOwnerType
    currentOwnerId
    ownershipEpoch
    rowVersion
    contentRevision
    createdBy
```

A transfer event may include:

```text
OwnershipChanged:
    eventId
    tenantId
    objectType
    objectId
    ownershipKind
    fromOwnerType
    fromOwnerId
    toOwnerType
    toOwnerId
    fromEpoch
    toEpoch
    transferId
    actorId
    representedSubjectId if applicable
    authorityContextRef
    reasonCode or reason reference
    effectiveAt per convention
    recordedAt
    policyVersion
    contentRevisionAtTransfer
```

Not every system needs this exact schema. What matters is preserving provenance, ordering, and linkage to the transfer decision.

### 3.1. Each version type has a distinct purpose

| Value | Purpose |
|---|---|
| rowVersion | Detects concurrent writes on the object |
| contentRevision | Identifies content being reviewed or executed |
| ownershipEpoch | Distinguishes ownership generations, even when returning to the same owner |
| policyVersion | Identifies the rules applied to a decision |
| eventId | Identifies an event for delivery and deduplication |

Editing a description can increment `rowVersion` without changing the owner. Transferring ownership can increment `ownershipEpoch` without changing the approved content value, if policy permits.

However, if the owner affects plans or approval authority, the transfer must handle those impacts per workflow; separate version columns alone do not keep invariants intact.

### 3.2. Ownership intervals for querying

From an ordered event stream, intervals can be derived:

| Effective interval | Owner | Epoch |
|---|---|---|
| [t0, t1) | A | 1 |
| [t1, t2) | B | 2 |
| [t2, open-ended) | C | 3 |

The half-open convention prevents counting both A and B as owners of a single-owner relationship at exact boundary `t1`.

If an interval table is used as a projection, closing the previous interval can be a controlled projection update. That differs from arbitrarily altering recorded source events. Clearly separate the historical source from derived representations.

Gaps, overlaps, or missing initialization boundaries must be handled per model. Never arbitrarily pick the "nearest owner" when data is insufficient to prove it.

## 4. Effective time and recorded time

There are two distinct questions:

```text
Who does the model define as owner at time T?

At time K, what had the system recorded
regarding the owner at time T?
```

Effective time indicates from when the relationship holds business meaning. Recorded time indicates when the system received or persisted the information. The two timestamps can differ during manual entry, corrections, or late-arriving integrations.

### 4.1. Transaction order matters more than arbitrary timestamps

Two events can share the same timestamp at storage resolution or carry clocks stamped by different nodes. Use `ownershipEpoch` or an authoritative ordering source to establish an object's progression.

An application timestamp captured before commit does not by itself prove the new owner was usable at all times prior to commit. If exact point-in-time conclusions are required, write and query mechanisms must provide sufficiently strict semantics.

When investigating near a transfer boundary, correlate actions with epoch, version, and transaction decision timestamps. Never conclude a violation solely by comparing two timestamp strings with different precisions or clock sources.

### 4.2. A future transfer proposal is not completed history

A proposal recorded at 09:00 scheduled to transfer at 12:00 does not prove the transfer occurred.

In this lesson's immediate-transfer model, current state changes only when the transfer transaction is accepted and commits. If a scheduled task runs late, keep the scheduled time separate and record the actual execution time per convention.

If business rules require ownership to take effect at an exact calendar timestamp even if a job has not run, a temporal model capable of enforcing that consistently across all read and write paths is needed. Never combine an unchanged current-owner table with a history claiming it already changed without a clear authoritative source.

### 4.3. Retroactive corrections do not grant retroactive permissions

A correction stating B should have been recorded as owner since yesterday does not prove B held system permissions during yesterday's operations.

Preserve pre-correction values, justification, the correcting actor, and how history is interpreted post-correction. Evaluating a past decision also depends on the facts the system actually used at that decision moment.

Never rewrite `effectiveAt` to legitimize a previously blocked action or an unauthorized approval.

## 5. Writing owner changes and history in the same transaction

In the purchase order example, a transfer is accepted only when state permits, the caller has transfer authority, and the recipient is eligible in the tenant.

Typical flow:

1. Authenticate caller and tenant.
2. Load the object within scope, applying concurrency control.
3. Recognize retries per contract and check receipt-read permission if returning a saved outcome.
4. For a new command, check transfer permission, state, version, and epoch.
5. Verify the recipient along with mandatory decisions or acceptances.
6. Capture the prior owner, apply the change, and build the event from server data.
7. Persist the object, event, command outcome, and outbox in the same local transaction.
8. Commit before reporting success.

If writing history fails, the owner must never remain changed without the contracted trail. If updating the owner fails, never retain an event claiming the transfer succeeded.

### 5.1. Java example

This snippet is Java-syntax pseudocode. Transaction, authorization, history, and idempotency ports must be implemented per actual contracts.

```java
TransferReceipt transferOwnership(
        TransferCommand command,
        ActorContext actor) {

    return transactions.required(() -> {
        memberships.requireActiveTenantAccess(actor);

        PurchaseRequest request = requests
                .findForUpdate(actor.tenantId(), command.requestId())
                .orElseThrow(ResourceNotFound::new);

        CommandClaim claim = commandLog.claimOrReplay(
                actor, "TRANSFER_PURCHASE_REQUEST_OWNERSHIP",
                command.idempotencyKey(), fingerprintOf(command));

        if (claim.isCompletedReplay()) {
            TransferReceipt receipt = claim.savedTransferReceipt();
            receiptPolicy.requireMayRead(actor, receipt);
            return receipt;
        }

        authorizer.requireMayTransferOwnership(actor, request);

        request.requireVersion(command.expectedVersion());
        request.requireOwnershipEpoch(command.expectedOwnershipEpoch());
        request.requireState(RequestState.DRAFT);

        OwnerReference recipient = owners.resolveEligiblePerson(
                actor.tenantId(), command.recipientId());

        transferPolicy.requireAllowed(
                actor, request, recipient, command.transferIntentId());

        if (request.currentOwner().equals(recipient)) {
            throw new BusinessRuleViolation("ALREADY_CURRENT_OWNER");
        }

        OwnershipSnapshot before = request.immutableOwnershipSnapshot();

        request.transferTo(recipient);
        request.advanceOwnershipEpoch();

        OwnershipChanged event = ownershipEventsFactory.changed(
                eventIds.newId(),
                claim.commandId(),
                before,
                request.immutableOwnershipSnapshot(),
                actor,
                command.reason(),
                transferPolicy.currentPolicyReference(),
                clock.instant());

        int changed = requests.saveOwnershipIfUnchanged(request, before);

        if (changed != 1) {
            throw new ConcurrentChange();
        }

        ownershipEvents.append(event);
        outbox.appendOwnershipChanged(event.id());

        TransferReceipt receipt = TransferReceipt.completed(
                event.transferId(), request.ownershipEpoch());

        commandLog.complete(claim, receipt);
        return receipt;
    });
}
```

Required contracts:

- `actor` comes from authenticated context and trusted identity mapping, not self-asserted fields.
- Authorization checks the current owner and specific transfer permission; never allow solely because the caller appears in history.
- `resolveEligiblePerson` verifies the recipient against the tenant and policy rather than accepting an unverified global ID.
- `transferIntentId`, if required, must point to a proposal and acceptance for the exact object, source owner, recipient, epoch, and scope. The existence of just any proposal is insufficient.
- The before-snapshot is immutable. It must not hold mutable references that change alongside the entity.
- `saveOwnershipIfUnchanged` guards tenant, prior owner, epoch, version, and relevant state.
- Object, event, outbox, and command log share the illustrative transaction; outcomes return only after commit.
- The event is built from the actual change, including before/after owners, acting principal, basis, and versions. User-entered reasons are stored as explanation, not proof of authority.
- External membership, policy, or recipient sources require corresponding validity and consistency mechanisms. Locking the object alone does not lock all those sources.

The pseudocode defines transferring to the same owner via a new command as having no valid change to record. Retrying the exact completed command is handled prior to that branch.

### 5.2. Retry receipts do not grant access to the entire object

A may lose ownership after a successful transfer to B. If A loses the response, permission to read the receipt of that transfer command must be defined separately.

In this example, policy may let the sender read a limited receipt containing `transferId` and the resulting epoch. That does not allow A to continue reading order contents or subsequent transfers.

If the organization does not grant receipt-read access in a given case, replays must obey that policy as well. An idempotency key never becomes an authentication credential.

### 5.3. Conditional update

Updating the current state can take the form:

```sql
UPDATE purchase_request
SET owner_type = :validated_new_owner_type,
    owner_id = :validated_new_owner_id,
    ownership_epoch = ownership_epoch + 1,
    row_version = row_version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :request_id
  AND owner_type = :expected_old_owner_type
  AND owner_id = :expected_old_owner_id
  AND ownership_epoch = :expected_ownership_epoch
  AND row_version = :expected_row_version
  AND state = 'DRAFT';
```

Placeholders are bound parameters. Accept only exactly one updated row; otherwise roll back related changes and handle the conflict per contract.

A unique constraint on tenant, object type, ID, and `toEpoch` can prevent two source events from claiming the same ownership generation. Event and command identifiers still require their own semantics.

## 6. Using history properly in authorization

### 6.1. Current permissions use current relationships

A dangerous bug:

```java
// Any former owner can keep editing forever.
if (history.existsOwner(resourceId, actor.subjectId())) {
    allowUpdate();
}
```

In a single-current-owner model, the owner's edit branch must check the current source:

```text
matching tenant
AND currentOwner matches subject
AND action permitted
AND state and business conditions valid
AND data protected against concurrency
```

If a former owner retains permission to read history or view their own decisions, model that grant separately with explicit actions and scope. Never use it to allow editing or onward transfers.

### 6.2. Owner at time T is only one fact

When reviewing an old decision, knowing A owned it at T is insufficient to say A could approve:

- Roles and assignments may not have allowed the action.
- Limits or unit scope may not have been satisfied.
- A may have been the maker, violating separation of duties.
- The object may have been in a state disallowing the action.
- The decision may have bound to a different revision.
- A valid delegation may need to be evaluated separately.

Conversely, a non-owner may still be assigned to approve under policy. Never use ownership history as the sole yardstick for every past action.

### 6.3. Group history does not prove membership history

If group G was the owner at T, U being a member of G today does not prove U was a member at T.

To explain past actions, membership evidence or authorization decisions corresponding to that point in time are needed if policy depends on it. Never pull the latest member list to backfill lost context.

The same applies to roles, delegations, and organizational relationships. Retain or reference sufficient historical facts per established verification needs.

## 7. Concurrency, ownership generations, and event delivery

### 7.1. Two concurrent transfers

If A transfers to B while another command simultaneously transfers to C, both cannot succeed from the same owner and epoch if the model allows only one next transfer.

Locks or versions must ensure only one transfer wins. The other command re-reads or is rejected; never silently rewrite the losing command's source owner to the new owner to carry out an unconfirmed onward transfer.

Every write path, including admin tools and data-import jobs, must obey the same protocol. A safe handler cannot protect against an `UPDATE owner` path that bypasses history.

### 7.2. The A → B → A case

Consider:

```text
A, epoch 1
    → B, epoch 2
    → A, epoch 3
```

A command, restricted link, or old grant bound to epoch 1 does not automatically become valid again at epoch 3 merely because `ownerId` is A again.

This is why ownership generations are needed whenever policy binds permissions or intents to a specific tenure of ownership. Comparing `ownerId` alone cannot distinguish the two periods.

`ExpectedEpoch` from the client is a stale-context check, not proof of permission. The server still reads the current epoch from the authoritative source and enforces all boundaries.

### 7.3. Redelivered or out-of-order events

An outbox may deliver the same event multiple times. Consumers must deduplicate by `eventId` and preserve ownership ordering per model.

If a projection is already at epoch 5 and receives an old epoch 3 event, it must not revert the owner backward. If it receives epoch 7 while only at 5, it must wait, fetch missing events, or rebuild from the source per protocol.

Two different events claiming the same `toEpoch` must never be treated as normal duplicates. Detect the conflict rather than randomly choosing the last owner.

A lagging projection may serve display views with appropriate status indicators. It is not automatically fresh enough to authorize sensitive writes if the contract requires strict current relationships.

### 7.4. Retries must not create a new transfer

Same scope, idempotency key, and fingerprint must map to the same command result. The fingerprint must cover the object, recipient, version, epoch, and intent-defining fields.

Same key with a different recipient or `transferIntentId` must be detected per contract. A different key remains subject to version, epoch, and all transfer conditions.

If a commit outcome is unknown, reconcile before retrying side effects. Never record an extra owner-change event merely because the client missed a response.

## 8. Child objects, groups, and transfer side effects

### 8.1. Ownership inherited from a parent

An attachment may inherit permissions from a purchase order. When the order's owner changes, current permissions on the attachment may change accordingly without pretending each attachment was transferred individually.

Document the inheritance mechanism clearly and maintain reliable parent references. If an attachment is moved to another parent, parent-relationship history also affects answering who had permissions at an earlier time.

Never use the current parent to infer child ownership at all past points in time. Investigations may need both parent-link history and parent-owner history.

If a child has an independent owner, transferring the root must not silently change the child's owner outside policy. Distinguish both models clearly in schemas and handlers.

### 8.2. Group owners

Transferring an object from person A to group G does not mean every member of G becomes an individual owner in history.

Ownership history should record the relationship to G. Which actions a member may perform depends on group membership and role policies at the relevant time.

If a group is renamed, dissolved, or merged, preserve enough identifiers and provenance to explain historical relationships. Never replace historical group IDs with the name of a new group solely because they share a display label.

### 8.3. Approvals, assignments, and dependent permissions

Transferring ownership can affect:

| Component | Question to decide |
|---|---|
| Existing approval decisions | Is owner an attribute affecting the meaning or authority of the decision? |
| Assignee | Keep, reassign, or require confirmation? |
| Sharing or delegation grants | Are they bound to the object or a specific ownership epoch? |
| Generated documents and reports | Do current permissions still let the former owner receive data? |
| Pending execution | Was authority accepted at the prior milestone or must it be re-checked? |

History must record or link these meaningful decisions. Neither assume all dependent permissions stay valid, nor erase prior decisions as if they never occurred.

A transfer event can trigger follow-up tasks, yet audits must distinguish requested processing from completed processing. Outbox entries do not by themselves prove every cache or external system has updated.

### 8.4. Cross-tenant transfer is a separate flow

Changing owners within a tenant does not implicitly permit transferring data to another tenant.

If the business supports cross-tenant transfers or copying, dedicated authority, identity mapping, source links, and data policies are required. History belonging to the source tenant also needs appropriate access controls; never copy all sensitive details to the target tenant merely to preserve a provenance label.

A historical relationship in tenant A never grants permission to edit or read a new object in tenant B. Maintain scope across all identifiers and queries.

## 9. Protecting and correcting history

### 9.1. Do not allow editing history via normal update endpoints

Draft-edit or owner-transfer DTOs must not accept client-supplied history lists. Fields like `fromOwner`, `actorId`, `epoch`, and `recordedAt` must be set by authoritative sources.

Accounts that append events should not by default hold permissions to edit or delete old records. Administrative tools need scoped, justified, and separately audited remediation paths.

You cannot claim a table is immutable solely because the UI lacks an edit button. Database permissions, operational privileges, backups, and verifiability must match the threat model.

### 9.2. Correcting errors with clearly linked records

One correction pattern is appending an event specifying which record or interval was wrong, proposed correction data, justification, and approver.

Distinguish between:

```text
a new ownership transfer in the present

versus

correcting how a past event was recorded
```

Correction events require ordering and versioning per model and must never masquerade as a transfer that actually occurred earlier.

If a correction affects the current owner, the current-state change must still pass corresponding authority and consistency protocols. Never use a "fix history" feature to silently alter current permissions.

Rebuilding historical views after corrections may require knowing both effective time and when information was recorded. Never erase pre-correction trails and pretend the system always knew the corrected facts.

### 9.3. Data import and baselines

When migrating from a legacy system, you may know only the current owner without the full change chain.

Record a baseline with clear provenance, for example:

```text
OWNERSHIP_BASELINE_IMPORTED

Confirmed owner at import time: B
Source: authoritative data batch reference
History prior to this point: insufficient data
```

Never fabricate transfers from A to B without evidence. Nor should you treat the record creation date as the date B became owner merely because it is the only timestamp left.

If full history can be imported, validate ordering, tenant, principal mapping, timestamp precision, and overlapping intervals. Conflicting records must be flagged rather than picking one owner alphabetically.

### 9.4. Changed or deleted identities

Display names can change, accounts can close, and personal data may be governed by retention policies.

Retain appropriate stable identifiers or references so past actions are never attributed to a new user who reuses a username. Display labels must never serve as authorization keys.

Whether to preserve historical labels or look up current labels must follow business needs and data policy. If some details are no longer retained, history tools must reflect that limitation instead of filling in a guessed identity.

## 10. Querying, displaying, and reconciling history

### 10.1. Reading history is a separate action

History can reveal personnel, organizational relationships, transfer reasons, and internal operations. Someone permitted to read current content is not automatically allowed to view every historical field.

A transfer-stream query may look like:

```sql
SELECT event_id,
       from_owner_type,
       from_owner_id,
       to_owner_type,
       to_owner_id,
       from_epoch,
       to_epoch,
       effective_at,
       recorded_at
FROM ownership_change
WHERE tenant_id = :authorized_tenant_id
  AND object_type = :authorized_object_type
  AND object_id = :authorized_object_id
ORDER BY to_epoch;
```

Parameters prefixed with `authorized` represent server-verified scope. The query does not replace checking permission to view the object's history.

If correction events, baselines, or multiple relationship kinds exist, full historical views must apply corresponding semantics. Simply doing `ORDER BY timestamp` or picking the last row does not resolve those cases.

### 10.2. Do not let the UI obscure meaning

A timeline should distinguish:

- Accepted transfers.
- Pending or rejected proposals.
- Scheduled milestones versus execution timestamps.
- Historical record corrections.
- Imported data baselines.
- Insufficient data or lagging projections.

When displaying current user names for historical identifiers, avoid implying those were certainly the labels used at the earlier time.

Never use a "former owner" badge as an indicator that editing remains available. Action buttons must rely on current permissions and still be re-verified server-side.

### 10.3. Reconciling current state against historical sources

Checks can verify:

| Check | Anomaly to investigate |
|---|---|
| Current owner and epoch match latest applied transfer event | Possible update path bypassing history |
| `fromOwner` and `fromEpoch` match prior link in chain | Transfer based on stale state or conflicting source data |
| `toEpoch` is unique within scope | Semantically duplicate events or faulty concurrent writes |
| Tenant and object references are consistent | Cross-tenant or wrong object-type linkage |
| Modeled intervals do not illegally overlap | Incorrect effective times or projection build error |
| Transfer decision has corresponding evidence | Missing approval or acceptance required by policy |
| Emitted events match source | Lost events, delayed delivery, or content mismatch |

Reconcile against a consistent data snapshot. Reading current state before a transfer and reading history after it can raise false alarms.

A centralized projection that has not yet received all events does not by itself prove source history was deleted. Account for lag and reconcile against the authoritative source.

### 10.4. Rebuilding without re-executing

Timeline builders or projection rebuild tools must only construct views per contract. They must never genuinely transfer owners, re-send acceptance invites, or execute financial actions merely from replaying past events.

If the system uses events for both projections and business side effects, consumers need deduplication and proper replay paths. A historical event is not a fresh command carrying current permissions.

## 11. Caches, dependent permissions, and exported data

Authorization decisions may bind to `ownershipEpoch`. When the owner changes, permitted outcomes relying on the old epoch must be handled under stated consistency guarantees.

Epoch-keyed caches help only if the system learns the current epoch from a sufficiently fresh source. Never read an old epoch out of the cache and use it to validate that same cache entry.

For child resources inheriting permissions, caches must track root dependencies or have corresponding invalidation mechanisms. Changing a root owner without invalidating child caches can preserve access for the former owner.

History files or reports also require authorization. Former owners must not automatically be able to download every export about the object after transfer.

If a link or download right binds to an epoch, enforce that binding along the access path per contract. Simply putting the epoch in the filename does not expire the link.

Audits of reading or exporting sensitive history should record the object, tenant, accessor, and scope without copying all sensitive contents into logs.

## 12. Testing ownership history correctness

### 12.1. Required test data

Prepare multiple tenants, users, and groups covering:

- Creator remains owner.
- Creator transferred to someone else.
- Object transferred through multiple owners.
- Ownership returns to the same person under a new epoch.
- Group changes members after a past action.
- Baseline-only data without prior history.
- Same local object ID appearing in two tenants.

If all test fixtures have `createdBy` equal to the current owner, bugs that confuse the two relationships may go undetected.

### 12.2. Scenario matrix

| Scenario | Outcome to verify |
|---|---|
| Valid transfer A to B | Current state and event match before, after, tenant, and epoch |
| Unauthorized user sends transfer command | Does not change owner or create a success history record |
| Client supplies spoofed `fromOwner` or `actorId` | Event uses server data and real identity |
| Recipient belongs to another tenant outside allowed flows | Does not create out-of-scope ownership link |
| Transfer to same owner via new command | Does not record a spurious change per example contract |
| Retry same command after lost response | Same outcome; does not bump epoch or append extra transfer |
| Same key with different recipient | Detects key reuse for a different command |
| A transfers to B then tries to edit | Denied; past ownership grants no current edit right |
| A → B → A, using grant or command from first epoch | Does not restore old permissions merely because `ownerId` matches again |
| A is maker then transfers to B | Anti-self-approval rule preserves original provenance |
| Group G owned at T, U joined G only recently | Does not use current membership to prove authority at T |
| Pending or future-scheduled transfer proposal | Not displayed as an already completed current change |
| Stale event arrives after newer event | Projection does not revert owner backward |
| Two different events claim the same `toEpoch` | Conflict detected; never picks randomly |
| Missing history prior to baseline | Displays data limitations rather than fabricating past owners |
| Reading history of another tenant's object | Returns no unauthorized content or metadata |
| Authorized correction of past records | Preserves justification and correction trail without faking retroactive rights |
| Rebuilding projections | Does not issue invitations, real transfers, or unintended side effects |

### 12.3. Concurrency and fault injection

Key integration cases:

1. Two transfer commands starting from the same owner and epoch.
2. Owner transfer concurrent with content edits.
3. Owner transfer concurrent with submission or approval decisions per policy scope.
4. Failure after updating owner but before appending event.
5. Failure after appending event but before writing outbox or command log.
6. Successful commit followed by lost response.
7. Consumer receives redelivered, out-of-order, or gap-epoch events.
8. Reconciliation running while a new transfer is committing.
9. Transferring root while child resources are accessed via cache.

When a transaction fails, state and history must roll back together per model. When commit status is unclear, reconcile before repeating side effects.

Lock and transaction tests require a database matching deployment characteristics. A mock always returning owner A cannot prove protection against concurrent transfers.

### 12.4. Verify what must remain unchanged on denial

```text
current owner and ownershipEpoch unchanged by failed command
rowVersion does not partially increment
createdBy and content provenance remain intact
no success-transfer event appended
no outbox emitted for an unaccepted transfer
child permissions unchanged outside policy
existing decisions or history not deleted
no out-of-scope historical details leaked in errors
```

A trail of the blocked attempt may be logged separately. It must never be confused with a successful owner transfer.

### 12.5. Verifying timelines against current authoritative state

Given the same authoritative snapshot:

- Each successive transfer event matches the prior owner and epoch.
- New ownership epochs are never used twice within the same scope.
- Current owner matches the head of the applied chain.
- Boundary queries follow interval conventions.
- Post-correction views distinguish what was known before and after correction.
- Baselines are never interpreted as full history since object creation.
- Current-permission queries never substitute "previously owned" for "currently owns."

If history has insufficient or conflicting facts, tools must surface the issue rather than presenting a falsely certain timeline.

## 13. Applied exercise

Design ownership history for purchase orders transferable between users and groups within the same tenant.

1. Identify current owner, creator, assignee, and which relationships require separate histories.
2. Design the transfer event alongside required versions and epochs.
3. Choose conventions for effective time, recorded time, and handling timestamps near commit.
4. Diagram the transaction updating owner, writing history, outbox, and idempotency outcome.
5. Define current read permissions, history read permissions, and the former transferor's receipt.
6. Describe impacts on child objects, approvals, grants, caches, and execution.
7. Handle imported baselines, error corrections, and inactive identities.
8. Write test cases for A → B → A, two concurrent transfers, and late old events.
9. Select reconciliation checks that detect an owner update path bypassing history.

A trustworthy ownership history shows how the relationship changed and what basis justified accepting that change. It must help explain the past without opening current permissions, while preserving provenance, tenant boundaries, and business workflow invariants.
