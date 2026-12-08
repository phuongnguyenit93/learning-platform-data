# Transferred ownership — Safely transferring object ownership

## 1. Transferring owner is a change of authority over the object

**Transferred ownership** is the state or outcome after business ownership of an object is transferred from one principal to another through an authorized process.

If policy allows the owner to read, edit, share, or manage an object, changing `owner_id` also changes who holds those capabilities. Therefore, this is both a security and business operation, not merely a display-metadata update.

This lesson belongs to the **Object Ownership** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The focus is on protecting business rules during an owner change: the right transferor, the right recipient, the right tenant, the right object version, and preserving history for independent approval.

The running example is a purchase order draft:

- An is the current owner.
- Binh is the proposed recipient taking over.
- Both are active users in the same tenant.
- Ownership transfer is only allowed while the order is in `DRAFT` under the illustrative policy.
- Binh must confirm acceptance; prior to that, An remains the owner.
- Creator, requester, and maker history must not be rewritten merely because the owner changed.

Weak designs often let an owner arbitrarily assign any `owner_id`, allow the former owner to keep using cached permissions, or overwrite the requester with the new owner to erase self-approval traces. A safe transfer flow must handle those consequences explicitly.

## 2. Current owner differs from creator, requester, and assignee

| Attribute or relationship | Meaning | Does it automatically change on owner transfer? |
| --- | --- | --- |
| Current owner | Principal holding ownership rights/responsibilities defined by policy | Yes, this is the target of the operation |
| Creator | Principal who actually created the object initially | History is not rewritten |
| Requester | Principal on the business-request side | Does not implicitly change with the owner |
| Assignee | Person assigned to a specific task | Follows separate assignment policy |
| Reviewer | Person with review authority/assignment | Not automatically granted or replaced by the new owner |
| Owning tenant | Organizational domain managing the object | Does not change in this lesson's same-tenant flow |
| Maker history | Those involved in creating/editing/submitting the request | Not erased to clear conflicts |

For example, An creates a request and then transfers draft management to Binh. An remains the creator and may remain the requester. Binh becoming the owner does not turn the request into one "never created by An."

If Binh edits unit prices or material content, maker–checker policy may add Binh to the maker set. Whether merely accepting ownership counts as maker participation must be defined by business rules; it should not be inferred solely from field names.

Ownership also does not always belong to an individual user. Some systems have team-owned or service-owned resources. This lesson uses a user principal as the owner for illustration; moving to teams/services requires additional rules on membership, acceptance capability, and execution accountability.

## 3. Defining permissions before, during, and after transfer

### 3.1. Choosing ownership semantics

Before writing the API, determine what the owner is allowed to do. For example, policy may allow an owner to edit drafts but not self-approve or change tenants.

```text
Principal's permission on object
    = applicable grant/role/relationship sources
      combined with object-level and business conditions.

Ownership is one relationship source,
not a privilege that bypasses every other constraint.
```

OWASP emphasizes checking permissions per request and against object relationships/attributes. Ownership relationship changes must be reflected in actual authorization decisions, not just on display screens. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 3.2. Illustrative flow requiring recipient acceptance

| Phase | Current owner | Recipient's permissions from the transfer request | What to avoid |
| --- | --- | --- | --- |
| No request yet | An | No new permissions | Guessing recipient ID and treating them as having accepted |
| Request `PENDING` | An | Only preview/accept/decline per transfer policy | Granting full owner permissions before acceptance |
| Transfer committed | Binh | Permissions from the new owner relationship, within policy limits | Former owner continuing to use the old relationship |
| Request cancelled/expired | An (unless another operation changed the owner) | Receives no owner permissions from that request | Old tokens or jobs reviving the request |

Pre-acceptance previews should expose only necessary data permitted to be disclosed to the recipient. Having a pending transfer request does not implicitly grant read access to all attachments, sensitive data, or internal history.

### 3.3. Does the former owner lose all permissions?

After commit, An can no longer use the **former owner relationship** as a source to authorize new actions. However, An might still hold an independent read grant or valid auditor role.

Therefore, distinguish between:

- Revoking permissions derived from the former ownership.
- Revoking every access capability An has on the object.

These two goals are not identical. If the product promises the former owner loses all access, all grants, groups, roles, sharing links, and related credentials must be examined. If independent grants are kept, the recipient needs to know that existing sharing policies continue to apply.

## 4. Policy and transfer state machine

### 4.1. Policy chosen for the example

1. Transfers occur only within the same tenant; the target must be an active, eligible user.
2. The request creator is the current owner and holds transfer permission per policy.
3. The recipient must be the exact designated principal, authenticated at acceptance.
4. Only objects in `DRAFT` may be transferred via this flow.
5. The request binds to the owner, ownership epoch, and content version at creation time.
6. At most one `PENDING` request exists per object.
7. Requests have an expiration; retries, page views, or resending notifications do not auto-extend it.
8. Creator, requester, maker history, and tenant remain unchanged.
9. The new owner, transfer state, derived permissions requiring update, audit, and idempotency result commit together.

Forced administrative transfers, team transfers, or cross-tenant transfers are separate variants; they must not secretly share an endpoint that skips conditions.

### 4.2. Request state differs from object state

```mermaid
stateDiagram-v2
    [*] --> PENDING: Owner proposes transfer
    PENDING --> ACCEPTED: Valid recipient accepts
    PENDING --> DECLINED: Recipient declines
    PENDING --> CANCELLED: Authorized party cancels
    PENDING --> EXPIRED: Deadline reached
    PENDING --> SUPERSEDED: Owner binding or content no longer matches
```

`PENDING` does not mean the object has changed owners. `ACCEPTED` may only be published as a successful result once the owner-changing transaction has committed.

Do not reopen the same transfer ID once closed. To propose again, create a new transfer with a new ID and fresh conditions. This distinguishes stale links, retries, and genuinely new transfers.

### 4.3. Core invariants

```text
Successful transfer from A to B:
    tenant remains unchanged
    owner changes A -> B
    ownership_epoch increments k -> k + 1
    content_version is not modified by the owner-change operation alone
    creator/requester/maker history is preserved
    transfer ACCEPTED and audit commit together with the owner change.

Unsuccessful transfer:
    no new owner is created by that operation.

Only the exact recipient, exact valid request,
and matching owner/epoch/content binding may accept.
```

`ownership_epoch` identifies the ownership generation. `row_version` handles row-level concurrency; `content_version` identifies business content. They serve different purposes and require explicit increment rules.

## 5. Illustrative data model

### 5.1. Storing current owner and transfer history separately

Core PostgreSQL schema:

```sql
CREATE TABLE tenant_member (
    tenant_id       uuid NOT NULL,
    principal_id    uuid NOT NULL,
    principal_kind  varchar(16) NOT NULL,
    state           varchar(16) NOT NULL,
    PRIMARY KEY (tenant_id, principal_id),
    CHECK (principal_kind IN ('HUMAN', 'SERVICE')),
    CHECK (state IN ('ACTIVE', 'DISABLED'))
);

CREATE TABLE purchase_order (
    tenant_id                  uuid NOT NULL,
    id                         uuid NOT NULL,
    owner_principal_id         uuid NOT NULL,
    created_by_principal_id    uuid NOT NULL,
    requester_principal_id     uuid NOT NULL,
    state                      varchar(32) NOT NULL,
    ownership_epoch            bigint NOT NULL DEFAULT 0,
    content_version            bigint NOT NULL DEFAULT 1,
    row_version                bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, owner_principal_id)
        REFERENCES tenant_member (tenant_id, principal_id),
    CHECK (ownership_epoch >= 0 AND row_version >= 0),
    CHECK (content_version > 0)
);

CREATE TABLE ownership_transfer (
    tenant_id                  uuid NOT NULL,
    id                         uuid NOT NULL,
    object_id                  uuid NOT NULL,
    from_owner_id              uuid NOT NULL,
    to_owner_id                uuid NOT NULL,
    requested_by               uuid NOT NULL,
    base_ownership_epoch       bigint NOT NULL,
    bound_content_version      bigint NOT NULL,
    transfer_version           bigint NOT NULL DEFAULT 0,
    state                      varchar(16) NOT NULL,
    policy_version             varchar(128) NOT NULL,
    created_at                 timestamptz NOT NULL,
    expires_at                 timestamptz NOT NULL,
    accepted_at                timestamptz,
    accepted_by                uuid,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, object_id)
        REFERENCES purchase_order (tenant_id, id),
    FOREIGN KEY (tenant_id, from_owner_id)
        REFERENCES tenant_member (tenant_id, principal_id),
    FOREIGN KEY (tenant_id, to_owner_id)
        REFERENCES tenant_member (tenant_id, principal_id),
    CHECK (from_owner_id <> to_owner_id),
    CHECK (requested_by = from_owner_id),
    CHECK (base_ownership_epoch >= 0 AND transfer_version >= 0),
    CHECK (bound_content_version > 0),
    CHECK (expires_at > created_at),
    CHECK (state IN (
        'PENDING', 'ACCEPTED', 'DECLINED',
        'CANCELLED', 'EXPIRED', 'SUPERSEDED'
    )),
    CHECK (
        (state = 'ACCEPTED'
         AND accepted_at IS NOT NULL
         AND accepted_by IS NOT NULL
         AND accepted_by = to_owner_id)
        OR
        (state <> 'ACCEPTED'
         AND accepted_at IS NULL
         AND accepted_by IS NULL)
    )
);

CREATE UNIQUE INDEX ownership_transfer_one_pending
ON ownership_transfer (tenant_id, object_id)
WHERE state = 'PENDING';
```

Other tables such as grants, audit, outbox, and idempotency are omitted from this illustrative schema.

Same-tenant foreign keys prevent a target who only has membership in another tenant from being linked under the same key pair. They do not verify that the membership is still `ACTIVE`, that the identity source is valid, or that the target satisfies business eligibility; application policy must still check those.

`requested_by = from_owner_id` reflects the direct-owner flow of this example. If admin-assisted transfers are supported, a model storing the actual actor and separate basis is needed rather than impersonating the owner to pass the constraint.

### 5.2. Unique pending index does not run a clock

The partial unique index enforces at most one `PENDING` row per object. PostgreSQL supports unique partial indexes to enforce uniqueness over a subset of rows. [PostgreSQL: Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html).

An overdue request whose state is still `PENDING` continues to occupy that slot. When creating a new request, the handler can lock the object and old transfer, determine it is expired, and mark it `EXPIRED` or `SUPERSEDED` per policy before inserting the new one. Background jobs may also close expired rows, but they do not replace deadline checks on the accept path.

The bindings `object_id`, source, target, epoch, and content version of a created transfer must be protected from arbitrary edits. Changing the target is a new request, not silently mutating a link already sent to someone else.

## 6. Creating a request and verifying the recipient

### 6.1. Use a dedicated action; do not expose the owner field in normal edit APIs

Example command:

```java
public record RequestOwnershipTransferCommand(
    UUID objectId,
    UUID targetPrincipalId,
    long expectedOwnershipEpoch,
    long expectedContentVersion,
    String idempotencyKey
) {}
```

Actor, tenant, source owner, policy version, and deadline are determined by the server. The target ID is a requested selection to validate, not proof that the recipient is valid.

APIs for editing descriptions or line items must not also bind `owner_principal_id`, `created_by`, or `requester` from the body. DTOs/allowlists restrict writable fields; they must still pair with object-level and action-level authorization. [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html).

### 6.2. Checks at proposal time

The backend must verify the current owner, transfer permission, allowed state, matching epoch/content version, and eligible recipient in the same tenant. It must also handle any prior pending transfer per policy, then save the request, audit, and notification outbox in the same transaction.

Creating a request does not change the owner. Do not send a "became owner" notification before the recipient accepts and the owner-change transaction commits.

### 6.3. An invitation or link does not prove recipient identity

A link containing a transfer ID should not suffice for any bearer to take over the object under the chosen model. The backend requires an authenticated session and matches the principal against the stored target.

If an invitation token is used, bind it to the exact transfer, action, required target/context, and expiration; do not let the client swap `objectId` after the token is validated. Tokens must not override server state, epoch, or deadlines.

Do not use a self-asserted email address as a final identifier before completing proper verification. If the product allows inviting users without accounts yet, an explicit step linking the invitation to a verified principal is required before receiving permissions.

## 7. Transactional acceptance and conditional updates

### 7.1. Lock the facts that must remain stable

The core model must keep the object and transfer stable during acceptance. If policy requires source/target memberships to stay active until commit, membership status must also be protected via locks or an equivalent mechanism.

An illustrative protocol:

1. Read routing metadata of the transfer within the proper tenant/object to learn the involved principals; this is internal lookup data and does not yet authorize the caller.
2. Acquire shared locks on the relevant membership rows in deterministic principal order.
3. Lock the object, then lock the transfer; re-read and verify immutable bindings.
4. Check permissions, idempotency, state, owner/epoch/content version, and deadline.
5. Write the new owner, transition the transfer state, and update related data in the same transaction.

Create/cancel/expire/accept and other paths needing the same lock group must follow a consistent lock order. Membership status updates must use conflicting locks accordingly; do not claim atomicity with an external directory solely because a local copy was locked.

PostgreSQL holds row locks until transaction end; conflicting writers or lockers wait according to lock mode. Locking does not replace re-reading state and enforcing policy after waiting. [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS).

### 7.2. Java application service skeleton

This example uses Spring's `TransactionTemplate` and assumes repositories share one database/transaction manager. Types and helpers represent illustrative contracts.

```java
public TransferAcceptanceOutcome acceptTransfer(
        AcceptTransferCommand cmd, TrustedActor actor) {

    return transactions.execute(tx -> {
        VerifiedTenantContext tenant = tenantContexts.resolve(
            actor, cmd.selectedTenantId());

        TransferRoute route = transfers.findScopedRoute(
            tenant, cmd.objectId(), cmd.transferId());

        LockedParticipants participants = memberships.lockInPrincipalOrder(
            tenant, route.participantIds());

        PurchaseOrder order = orders.lockByTenant(tenant, cmd.objectId());
        OwnershipTransfer transfer = transfers.lockByTenantAndObject(
            tenant, cmd.objectId(), cmd.transferId());

        transfer.requireSameRoute(route);
        transferAccess.requireReceiptAccess(actor, tenant, transfer, participants);

        IdempotencyClaim claim = idempotency.claim(
            tenant.id(), actor.principalId(), "ACCEPT_OWNERSHIP_TRANSFER",
            cmd.idempotencyKey(), fingerprints.acceptTransfer(cmd));

        if (claim.isCompleted()) {
            return claim.originalOutcome();
        }

        transfer.requirePending();
        transferPolicy.requireActorIsRecipient(actor, transfer);
        transferPolicy.requireActiveHumanParticipants(participants, transfer);
        transferPolicy.requireSourceStillOwnsCurrentDraft(order, transfer);
        transfer.requireBoundContentVersion(order.contentVersion());

        Instant decisionAt = databaseClock.currentInstant();
        TransferAcceptanceOutcome outcome;

        if (!decisionAt.isBefore(transfer.expiresAt())) {
            outcome = transferWorkflow.expireLocked(transfer, decisionAt);
        } else {
            int changed = orders.transferOwnerIfCurrent(
                tenant, order, transfer.fromOwnerId(), transfer.toOwnerId(),
                transfer.baseOwnershipEpoch(), transfer.boundContentVersion());

            if (changed != 1) {
                throw new ConcurrentOwnershipChangeException();
            }

            transfers.markAcceptedOrThrow(transfer, actor, decisionAt);
            ownershipAcl.reconcileManagedGrants(tenant, order, transfer);

            TransferReceipt receipt = audit.appendOwnershipTransferred(
                tenant, order, transfer, actor, decisionAt);
            outbox.appendOwnershipTransferred(receipt);
            outcome = TransferAcceptanceOutcome.accepted(receipt);
        }

        idempotency.complete(claim, outcome);
        return outcome;
    });
}
```

Critical contracts:

- `TransferRoute` only reads routing metadata from a tenant/object-scoped transfer; source/target are immutable after creation. After locking, `requireSameRoute` confirms the data still matches.
- Membership rows are held stable before checking statuses. The source must still be permitted to transfer under current policy; the target remains eligible to receive. Consistency guarantees of any other permission sources must also be defined if applicable.
- `requireReceiptAccess` only checks whether the caller may read the transfer result appropriately, without requiring the caller to already be the current owner. Requiring current ownership before replay could break retries after a subsequent valid transfer.
- `requireSourceStillOwnsCurrentDraft` checks owner, ownership epoch, and business state. Comparing `ownerId` alone is insufficient.
- Decision time comes from an authoritative source after lock acquisition. For instance, acceptance requires `decision_at < expires_at`; exactly at the deadline counts as expired. This is a decision-point policy, not a guarantee to commit before the deadline.
- `expireLocked` records the expired transfer and appropriate audit without changing the owner, returning a business outcome so the transaction can commit. Throwing an exception immediately after marking expiration inside the same transaction would roll back that very state update.
- `reconcileManagedGrants` only updates grants derived from ownership per chosen policy within the same transaction. Rules for keeping or removing independent grants must be explicit rather than unconditionally wiping all ACLs.
- Owner, transfer, required grant updates, audit, outbox, and idempotency result commit or roll back together. Persistence failures must not be swallowed, and success must not be returned before commit.

### 7.3. Database conditional update for the owner

```sql
UPDATE purchase_order
SET owner_principal_id = :target_from_verified_transfer,
    ownership_epoch = ownership_epoch + 1,
    row_version = row_version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :object_id
  AND state = 'DRAFT'
  AND owner_principal_id = :expected_source_owner
  AND ownership_epoch = :base_ownership_epoch
  AND content_version = :bound_content_version
  AND row_version = :locked_row_version;
```

Source/target parameters come from the verified transfer, not from an arbitrary owner ID pair in the acceptance body. Verify that the affected row count equals one.

Creator, requester, tenant, and content version are untouched by the owner-change statement. The permission transfer is recorded separately with before/after values for investigation.

## 8. Races and why ownership epoch is needed

### 8.1. Two users or two requests accepting concurrently

The same target may send two requests due to double-clicks or retries. Locks and transfer state/version ensure only one effective owner change occurs.

The same idempotency key with the same fingerprint returns the saved result. A different key sent to an already closed transfer receives a conflict under the example contract rather than incrementing the epoch again.

### 8.2. Cancel or expire racing against accept

Both actions contend on the same object/transfer under the locking protocol. The transaction executing second must re-read state and deadline; it must not rely on state read outside the transaction.

If accept commits first, cancel cannot undo it by flipping the transfer back to `CANCELLED`. Transferring back requires a new operation. If cancel or expire wins first, the old link must not change the owner.

### 8.3. Owner returns to the same ID in a different generation

Suppose there was a request An → Cuong at epoch 7. Later, a valid sequence of transfers moves the object An → Binh → An, raising the epoch to 9.

Checking only `owner == An` could make the old request appear valid again. Checking `base_ownership_epoch == 7` catches that it no longer binds to the current ownership generation. Terminal transfer states must also be preserved and never reopened.

### 8.4. Content changing while awaiting acceptance

If An changes the price or material content after sending the request, Binh should not be forced to accept content different from what was reviewed without explicit policy.

For example, binding `bound_content_version` causes acceptance to be rejected when content changes. The edit path can mark the pending request `SUPERSEDED` in the same transaction, allowing a new request afterwards if needed.

Presentational changes may be handled differently by policy, but the backend must determine them from actual data rather than trusting a client-asserted `minor_change` flag to bypass version checks.

### 8.5. Membership disabled concurrently

If the source or target is disabled before acceptance acquires the required locks/evidence, acceptance must re-evaluate and reject per policy. If local membership locks are held until commit in this model, conflicting disable operations are clearly ordered against the transfer.

If membership comes from an external service or only a cache exists, state the corresponding freshness guarantees. Do not use the word "atomic" for systems that do not participate in the same protocol.

## 9. Updating derived permissions, caches, files, and jobs

### 9.1. Do not let the former owner continue acting on a stale snapshot

After ownership transfer, actions relying on ownership must read the current relationship or check the ownership epoch with sufficient freshness. A token/session claim `is_owner = true` does not automatically update when the database changes the owner.

If strict write ordering is required, owner edit paths and transfer paths must lock/check the object together, enforcing owner/epoch/state predicates on write. That way, a former owner's command queued behind a transfer sees the new relationship before taking effect.

Authorization caches or projections must scope by principal, tenant, object, and required relationship version. Publishing invalidation events helps refresh, but nodes holding stale caches still need bounded staleness appropriate to the risk.

### 9.2. Distinguishing derived grants from independent grants

Owner permissions can be computed directly from the object or materialized as grants carrying provenance like `OWNER_DERIVED`. If materialized, the transfer must consistently remove/update grants managed under that mechanism.

An auditor grant or explicit share must not be mistaken for a derived permission just because the holder happens to be the former owner. Conversely, keeping all ACLs intact may violate a promise that the former owner loses access. Classify sources and record clear outcomes in policy/receipts as appropriate.

### 9.3. Attachments and signed URLs

Attachments inheriting permissions from a parent must use the current owner relationship per policy rather than storing a separate stale owner. If attachments have independent ACLs, transfer rules must specify how those ACLs change.

Issued signed URLs may remain accessible until expiration under their capability model. If immediate download revocation after transfer is required, an online check or link/credential design supporting that requirement is needed; changing `owner_id` alone does not cancel every issued URL.

### 9.4. Pending jobs and executing services

Jobs created by the former owner need explicit policy: proceed under an accepted intent, re-check ownership at runtime, cancel, or reassign to the new owner.

If re-checking is required, the job stores the object, tenant, ownership epoch, and appropriate delegation basis, then verifies at execution time. Do not rewrite `requested_by` to the new owner to make the job look valid.

Notifications, search indexes, and projections may update asynchronously. They should not be the sole authority for sensitive write permissions if an unacceptable staleness window exists.

## 10. Never use transfers to bypass approvals or tenant isolation

### 10.1. Creator/requester must not be changed to "launder" conflicts

An creates an order, transfers ownership to Binh, and then requests reviewer permissions. If the backend only compares the reviewer against the current owner, An can self-approve their own created request.

Maker–checker policy must use true historical relationships and verified identities, not just a mutable ownership field. The actor executing the transfer, source, and target must be stored separately without overwriting the creator.

If actually transferring the business requester is needed, that is a distinct action with its own policy, evidence, and impact on approval rounds. Do not bundle it into owner transfer to evade extra checks.

### 10.2. Extending to under-review states requires dedicated design

The core example only permits transferring drafts. If the product allows transferring during `PENDING_APPROVAL` or after `APPROVED`, determine:

- Was ownership a fact that reviewers approved?
- Should the round close, create a new snapshot, or require re-approval?
- Does the recipient conflict with reviewers who already recorded decisions?
- How do assignments, limits, or execution responsibilities change?
- Can already triggered side effects continue, or is an adjustment workflow needed?

Do not keep prior approvals valid for different content/context merely because the line-item list is unchanged. Nor should old decisions be deleted; if invalidating their usability is required, record a new action and update validity status.

### 10.3. Changing owner is not changing tenant

A target belonging to tenant B must not receive an object in tenant A via a same-tenant API merely because a valid principal ID exists elsewhere.

Guest or cross-organization models must define participation rights within the owning tenant or use a dedicated cross-tenant operation. Moving tenants can affect child data, storage, grants, audits, and retention; it is not an arbitrary variant of editing an owner.

## 11. Auditing, receipts, and post-transfer remediation

### 11.1. Record what happened and why it was permitted

An audit record may include:

```text
tenant_id, object_id, transfer_id
receiving actor and proposing actor
from_owner, to_owner
before/after ownership_epoch
bound content_version
policy_version, transfer reason/basis
decision_at, request/command/correlation ID
```

Do not log raw invitation tokens or authentication secrets. Permission to view ownership history may differ from permission to read the full object and must be checked separately.

`OwnershipTransferred` is an event about a committed change. `TransferRequested` only describes a proposal. Never emit the final completion event when merely creating an invitation.

### 11.2. Retry receipts are historical evidence

Receipts should use clear field names like `owner_after_transfer` and `ownership_epoch_after_transfer`, rather than describing them as the permanent current owner.

If Binh later transfers to Cuong, retrying An → Binh still returns the old receipt under receipt-read policy. It must not revert the object back to Binh or bump the epoch. Viewing the current owner requires querying current state with appropriate permissions.

### 11.3. Remediate mistakes with a new operation

If a transfer was made in error and already committed, do not edit old events or delete transfer history. Execute an authorized transfer back or recovery action with a new epoch and new audit entry.

Do not let an "undo" request bypass the current owner's rights or the object's changed state. Restoring a past owner improperly can become another hijacking if it relies solely on authority that existed in the past.

## 12. Required test scenarios

| Scenario | Outcome to guarantee under example model |
| --- | --- |
| Valid request creation | Owner unchanged; only pending transfer and required data/audit exist |
| Correct target accepts, same tenant, unexpired | Owner/epoch, transfer, required ACL changes, audit/outbox, and idempotency commit together |
| Someone other than target holds link or transfer ID | Receives no permissions |
| Target only holds membership in another tenant | Rejected |
| Source no longer owns or lost transfer eligibility | Cannot accept using stale authority |
| Target disabled while pending | Re-evaluated per policy; cannot accept under invalid conditions |
| Object is no longer a draft | Cannot use draft flow to change owner |
| Content version changes after proposal | Cannot accept different content with stale binding |
| Two concurrent pending transfers | Does not violate single-pending constraint per object |
| Pending expired but cleanup job has not run | Accept blocked; new creation handles old pending in transaction |
| Accept exactly at expiry boundary | Treated as expired per chosen convention |
| Cancel/expire races with accept | Only one valid terminal state commits |
| Owner goes An → Binh → An then old proposal used | Old epoch is no longer valid |
| Same key/content after lost response | Returns original outcome; does not change owner or bump epoch again |
| Same key with different transfer/object | Conflict rejected |
| New key for already accepted transfer | Does not execute a second transfer |
| Failure writing ACL, audit, outbox, or idempotency | Owner and transfer state roll back together |
| Former owner uses old request/cache/session | Causes no new side effects from lost ownership beyond freshness guarantees |
| Former owner retains independent read grant | Behavior matches grant retention/removal policy without conflating sources |
| Transfer followed by former requester self-approving | Still blocked by maker–checker policy |
| General PATCH includes owner/creator/requester | No mass assignment of sensitive relationships |
| Attachments, download URLs, search, and jobs after transfer | Match defined inheritance, validity, and freshness policies |
| Undo after object changed state or transferred onward | Historical permission cannot overwrite current owner |

For race conditions, use two real connections/transactions, actively holding/releasing locks to test both orderings. Read committed data from another connection and verify owner, epoch, transfer state, grants, and events.

Do not merely assert that the API returned success or that an owner-update mock was called. Ensure no new owner exists without the transfer/audit, and no success event exists for a rolled-back transaction.

The schemas and Java skeleton in this lesson illustrate design concepts; they are not runnable as a complete application.

## 13. Applied exercise

A user creates an order, transfers ownership to a colleague while retaining an independent read grant, and has a pending job queued. While the invitation is pending, the creator modifies the total amount. After acceptance is retried, the object is transferred onward by another operation and later returned to the initial owner.

Design:

1. Which relationships change and which historical facts must remain unchanged?
2. How must the transfer bind owner, epoch, content version, and recipient?
3. When may the target view a preview, read full data, and exercise owner effects?
4. Under what policies are the former owner's read grant, caches, file URLs, and pending job handled?
5. What mechanism prevents the old invitation from becoming valid again when the owner ID returns to its previous value?
6. What lock ordering and write predicates do the accept, cancel, expiry, and content-edit paths use?
7. How must retry receipts and recovery actions be named/evidenced so they are not mistaken for current state or an unlimited undo right?

Safe ownership transfer must accurately update current permission relationships while preserving provenance and business history. An owner change is complete only when transfer/acceptance authority, data bindings, derived permissions, and commit evidence all conform to defined policy.
