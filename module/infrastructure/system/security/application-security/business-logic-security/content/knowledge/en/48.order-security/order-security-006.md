# Order ownership transfer: safely transferring order ownership

In the **Order Security** chapter, order ownership transfer is a business-authorization change: who may view, cancel, edit, or continue processing an order. If the system simply updates `owner_id` from caller-supplied data, a seemingly simple API can become an avenue for order hijacking, shipping address exposure, refund-right tampering, or moving orders among colluding accounts to abuse promotions.

This lesson sits within application business logic security. The focus is defining business invariants, modeling transfer request states, checking object-level authorization, executing changes inside transactions, handling duplicate requests, and testing multi-step attack sequences.

## 1. Objectives and starting scenario

After this lesson, you will be able to:

- Distinguish the business owner from the order creator, payer, and shipping recipient.
- Design a transfer workflow with explicit sender, recipient, expiration, and acceptance criteria.
- Keep permission checks and owner updates consistent under concurrent requests.
- Revoke permissions derived from prior ownership while preserving financial history and fulfillment obligations.
- Design idempotency, auditing, and testing for abuses spanning more than a single request.

Suppose An places an order in a store under tenant T. An wants to transfer management rights for that order to Bình, an authenticated account in the same tenant. Management rights may include viewing status and requesting cancellation before fulfillment begins. Bình's acceptance does not automatically make Bình the payer, nor does it automatically alter the shipping destination.

This is a sample policy for analysis. Another product might forbid order transfers altogether, require staff approval, or allow transfers only for specific order categories. Define the policy before building the API.

## 2. Defining exactly what is being transferred

The word "owner" often hides multiple distinct roles. Collapsing roles into a single column causes ownership transfer to accidentally alter unrelated rights and obligations.

| Role or data | Meaning | Automatically changed on management transfer? |
| --- | --- | --- |
| `created_by` | Person who initiated the order for traceability | No; preserve historical record |
| `owner_id` | Person authorized to manage the order under current policy | Yes, after transfer completes |
| `payer_id` or payment reference | Subject or instrument that paid | No |
| Recipient and shipping address | Fulfillment delivery details | No; edited through a dedicated workflow |
| Billing entity, contracting party | Subject of invoices or contractual obligations | No; requires specialized workflow |
| Tenant, store, or merchant | Data and transaction boundary | No within this transfer feature |
| Delegated viewers | Additional scoped and time-limited access | Evaluate separately; never implicitly keep or wipe all |
| `ownership_epoch` | Ownership generation to detect stale permissions | Increments on successful transfer |

Several similar operations must be distinguished:

- **Changing recipient:** alters delivery details, potentially without changing who manages the order.
- **Gifting:** the payer may retain financial rights, while the recipient holds limited post-purchase rights.
- **Delegation:** the current owner remains unchanged; another party gains bounded rights.
- **Business ownership transfer:** the owner relationship changes and permissions derived from it are re-evaluated.
- **Transferring payment or contract obligations:** a separate business operation requiring distinct conditions and approvals.

Throughout the examples below, "transfer" changes only `owner_id` and policy-bound rights attached to that relationship. All refund rights, invoice access, and personal data visibility must be decided separately.

## 3. Threat model: valid users can still abuse the flow

Attackers can have real accounts, valid sessions, and legitimate orders of their own. Thus, checking login, CSRF, and JSON validity is necessary but insufficient.

| Abuse vector | Logic flaw exploited | Consequence |
| --- | --- | --- |
| Changing `orderId` to someone else's order | Checking only the `CUSTOMER` role | Hijacking or altering unauthorized orders |
| Sending `ownerId` in an order-details update API | Mass assignment into a security attribute | Bypassing the entire transfer workflow |
| Modifying `targetUserId` when accepting an invite | Not binding the invite to a specific recipient | Transferring the order to an attacker-chosen account |
| Using an old invite after another transfer | Not checking original owner and epoch | Reactivating permissions from an expired relationship |
| Concurrently accepting two invites | Checking and writing in separate transactions | Race-dependent outcome, conflicting audits |
| Transferring during warehouse dispatch | Not synchronized with fulfillment conditions | Order transferred when policy already forbade it |
| Transferring to an account in another tenant | Checking only that target account exists | Breaking tenant isolation boundaries |
| Using old management links or queued jobs | Stale permissions cached in tokens, caches, or queues | Previous owner continues acting after transfer |
| Resending requests on timeout or spamming | Missing idempotency and business limits | Duplicate invites, notifications, or repeated processing |
| Cycling transfers across multiple accounts | Promotions or limits track only current owner | Re-claiming used benefits or evading controls |

Unpredictable UUIDs can hinder order enumeration, but they do not prove permission on the order. Nor should the presence of a "Transfer" button in the UI serve as proof that a request is authorized.

## 4. Defining business invariants before implementation

An invariant set for the sample policy may include the following conditions.

### 4.1. Identity and scope invariants

1. Every order has exactly one current owner within a defined tenant.
2. The transfer initiator must be the current owner, or a subject executing a separately authorized support flow with a recorded reason.
3. The recipient must be an identified, active account within the same tenant as the order.
4. Self-transfer to the current owner is disallowed.
5. The acceptor must be the exact recipient stored in the transfer request; the accept request cannot re-specify the recipient.
6. Customer support privileges do not implicitly allow bypassing all conditions. If exceptions exist, specify which exceptions, who may approve them, and what evidence is recorded.

### 4.2. Lifecycle invariants

1. Only orders in permitted states may be transferred. In the example, this set is `DRAFT` and `CONFIRMED`, provided the order is not reserved for fulfillment and has no active cancellation or refund request.
2. An order has at most one active transfer request in `PENDING` state.
3. A transfer request must be unexpired at the acceptance decision point inside the transaction.
4. `source_owner_id` and `source_ownership_epoch` on the request must match the current order at acceptance time.
5. Accepting, revoking, or rejecting can occur only from `PENDING`; terminal states never return to `PENDING`.
6. While a transfer request is open, the system needs a clear policy on order edits—for example, blocking address and critical-term changes, or invalidating the invite when those terms change.

### 4.3. Integrity and side-effect invariants

1. Changing owner, incrementing `ownership_epoch`, marking the request `ACCEPTED`, and recording required events must succeed or fail together.
2. Ownership transfer does not change price, quantities, consumed promotions, payment data, tenant, or creator.
3. An order that already granted a one-time benefit to the old owner does not become a fresh order merely by changing owner. Identifiers tracking benefit usage must align with anti-abuse rules.
4. The previous owner's ownership-based access must become invalid once transfer finishes. Other rights, such as viewing their own payment receipts, are evaluated under separate policies.
5. A replayed command must not cause another transfer or unintended business side effects.
6. Every successful transfer traces initiator, acceptor, old owner, new owner, timestamp, and policy basis.

These invariants must be checked in the business-processing layer and backed by data constraints wherever possible. Checking only at the controller leaves bypass paths through background jobs, internal APIs, or support tools.

## 5. Separating order state from transfer request state

The order and the transfer request are two distinct entities. A `CONFIRMED` order can have a `PENDING` transfer request; there is no need to turn the order state into `TRANSFER_PENDING` if doing so complicates the fulfillment lifecycle.

```mermaid
stateDiagram-v2
    [*] --> PENDING: Current owner creates request
    PENDING --> ACCEPTED: Exact recipient accepts and conditions hold
    PENDING --> REJECTED: Recipient rejects
    PENDING --> REVOKED: Current owner revokes
    PENDING --> EXPIRED: Window expires
    PENDING --> INVALIDATED: Terms or ownership changed
    ACCEPTED --> [*]
    REJECTED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
    INVALIDATED --> [*]
```

`EXPIRED` may be recorded by a cleanup job or during a subsequent command. Even if cleanup has not run, `expires_at` must still be checked inside the accept operation. A record still reading `PENDING` does not mean the invite remains valid.

| Operation | Subject | Core conditions | Result |
| --- | --- | --- | --- |
| Create request | Current owner | Order eligible, recipient valid, no active request | Creates `PENDING`; owner unchanged |
| View offer | Designated recipient | Authorized to view exact offer | Returns only minimal info needed to decide |
| Accept | Designated recipient | Unexpired, source owner and epoch still match, order still eligible | Updates owner and closes request |
| Reject | Designated recipient | Request still `PENDING` | Ends as `REJECTED` |
| Revoke | Current owner | Request belongs to current ownership relation | Ends as `REVOKED` |
| Invalidate | Related business flow | Change makes offer no longer valid | Ends as `INVALIDATED` |

Do not design paths from `REVOKED` or `EXPIRED` back to `ACCEPTED`. If both parties want to try again, a new request must be created from the order's current state.

## 6. Data model supporting security decisions

A minimal model might look like this. This is illustrative; exact column types and constraints depend on the database used.

```text
orders
  id
  tenant_id
  created_by
  owner_id
  payer_id
  state
  fulfillment_state
  financial_operation_state
  ownership_epoch
  version
  transfer_terms_version

order_transfer_requests
  id
  tenant_id
  order_id
  source_owner_id
  source_ownership_epoch
  target_owner_id
  transfer_terms_version
  status
  created_at
  expires_at
  completed_at
  accepted_by
  invitation_secret_hash          # present only if design requires an invite secret
  policy_version
  reason_code

command_idempotency
  tenant_id
  actor_id
  command_type
  idempotency_key
  request_fingerprint
  result_reference
  completed_at

outbox_events
  event_id
  aggregate_id
  event_type
  payload
  created_at
  published_at
```

### 6.1. Why are both `version` and `ownership_epoch` needed?

`version` typically increments on any order record change to detect lost updates. `ownership_epoch` increments only when ownership changes. A management token issued to An at epoch 7 must become invalid when the order moves to Bình at epoch 8, even if the order later returns to An at epoch 9.

Comparing `owner_id` alone cannot detect the sequence An → Bình → An. An old invite from An's first ownership tenure must still be rejected after that sequence.

`transfer_terms_version` represents the version of critical terms the recipient previews before accepting—such as item summary, total, or delivery mode. If those change, the invite must be invalidated or require reconfirmation. Never use `policy_version` in place of the order data version: the two track different kinds of changes.

### 6.2. What should data constraints enforce?

- Foreign keys or equivalent checks ensuring the request binds to the exact order and tenant. Where supported, use composite keys combining tenant and object ID.
- Constraint `source_owner_id != target_owner_id`.
- Unique constraint for the chosen idempotency scope.
- Mechanism ensuring at most one `PENDING` request per order—such as a conditional unique index if supported by the DBMS, or a single coordination row on the order protected by transactions and locks.
- Consistency between status and completion fields, e.g., an `ACCEPTED` request must have `accepted_by` and `completed_at`.

The "one `PENDING`" constraint also reserves the slot for an expired record not yet updated. When creating a new request, the transaction should close the expired old invite first before creating the new one. Never rely on a background schedule to free up request creation.

These constraints complement authorization; they do not replace checking who is executing the command.

## 7. Designing APIs around business commands

Avoid generic APIs letting clients directly write security attributes:

```http
PATCH /orders/{orderId}
Content-Type: application/json

{"ownerId":"user-B"}
```

A command-oriented design clarifies intent and conditions:

```http
POST /orders/{orderId}/ownership-transfers
Idempotency-Key: <key>

{"targetUserId":"user-B","reasonCode":"TRANSFER_MANAGEMENT"}
```

```http
POST /orders/{orderId}/ownership-transfers/{transferId}/accept
Idempotency-Key: <key>

{}
```

```http
POST /orders/{orderId}/ownership-transfers/{transferId}/reject
POST /orders/{orderId}/ownership-transfers/{transferId}/revoke
```

`actor_id` comes from the authentication context. `tenant_id` comes from the verified tenant context and must be matched against the order and invite. `source_owner_id`, status, epoch, expiration, and policy version are established server-side. Any tenant header sent by the user remains untrusted input requiring verification.

DTOs for standard order-update APIs should contain only fields genuinely allowed to be edited. Never map entire JSON payloads into the entity hoping the UI will not send `ownerId`, `tenantId`, `payerId`, `status`, or `ownershipEpoch`.

### 7.1. Restricting data before the recipient accepts

The recipient needs to know what rights they are about to assume, but does not necessarily have permission to read the entire order yet. Provide a dedicated preview containing reference ID, redacted item descriptions, total if appropriate, and the scope of responsibilities being assumed.

Never use invite-viewing permission to immediately return full shipping addresses, internal notes, payment details, or the previous owner's documents. After a successful transfer, old data must still be filtered by the new owner's permissions; order management rights do not automatically grant access to all historical data.

## 8. Transactions: checking permissions against the state being written

A classic flaw is checking the owner before the transaction, then updating by ID afterward:

```java
// Unsafe example regarding concurrency logic.
Order order = repository.findById(orderId);
checkOwner(currentUser, order);
checkTransferable(order);

// Ownership or fulfillment state may already have changed here.
repository.updateOwner(orderId, targetUserId);
```

Correct authorization at read time does not guarantee valid updates at write time. Locking or conditional updates are required to bind the decision to a still-valid state.

### 8.1. Creating a transfer request

Inside a transaction, the request-creation flow should:

1. Validate the command and check or claim idempotency within the authenticated actor scope.
2. Read and lock the order by both `tenant_id` and `order_id`.
3. Verify the actor is the current owner and the order is in an allowed state.
4. Verify the specific recipient: distinct from owner, same tenant, active, and eligible to receive.
5. Check any existing `PENDING` request under the same locking protocol; close expired requests, or return conflict if still valid.
6. Save the request with source owner, source epoch, proposed terms, and server-determined expiration.
7. Save audit, outbox notification event, and idempotency result.
8. Commit before returning success.

Notifications may be delivered asynchronously after the transaction, but an invite must never be sent for an uncommitted request.

### 8.2. Accepting a transfer request

The Java snippet below is pseudocode demonstrating transaction boundaries and decision order, not a copy-pasteable implementation. `require...` helpers, idempotency, and repositories must be implemented per the target system.

```java
TransferResult accept(Principal principal, AcceptTransferCommand cmd) {
    return transaction.run(() -> {
        // Subject and tenant come from the verified context.
        Actor actor = authenticatedActor(principal);

        Replay replay = idempotency.claimOrReplay(
            actor.tenantId(), actor.id(), "ACCEPT_ORDER_TRANSFER",
            cmd.idempotencyKey(), fingerprint(cmd.orderId(), cmd.transferId())
        );
        if (replay.isCompleted()) {
            // Return only the minimal receipt for this exact command, never fresh order data.
            return replay.minimalReceipt();
        }

        // All conflicting permission or state mutation flows lock in this order.
        Order order = orders.lock(actor.tenantId(), cmd.orderId());
        Transfer transfer = transfers.lock(
            actor.tenantId(), cmd.orderId(), cmd.transferId()
        );

        requireRecipient(actor, transfer);

        if (transfer.isAccepted()) {
            // Allow re-confirming the exact same completed outcome.
            requireAcceptedBy(actor, transfer);
            TransferResult receipt = receiptOf(transfer);
            idempotency.complete(receipt);
            return receipt;
        }

        requirePending(transfer);
        Instant decisionTime = databaseDecisionTimeAfterLocks();
        requireNotExpired(transfer, decisionTime);
        requireSameOwnerAndEpoch(order, transfer);
        requireTransferableNow(order);
        requireRecipientEligibleNow(actor, order);
        requireUnchangedTransferTerms(order, transfer);
        requirePolicyAllowsAcceptanceNow(order, transfer, actor);

        UserId oldOwner = order.ownerId();
        order.changeOwnerTo(transfer.targetOwnerId());
        order.incrementOwnershipEpoch();
        order.incrementVersion();
        transfer.accept(actor.id(), decisionTime);

        audit.append(ownershipTransferred(order, transfer, actor, oldOwner));
        outbox.append(ownershipTransferredEvent(order, transfer, oldOwner));

        TransferResult receipt = receiptOf(transfer);
        idempotency.complete(receipt);
        return receipt;
    });
}
```

Details that determine the safety of this flow:

- Looking up the invite must simultaneously bind tenant, order, and invite ID. Never pair an invite from order A with the route of order B.
- Returning an already-accepted result does not re-grant ownership. If the order was later transferred onward, the historical receipt may still be returned to the prior acceptor, while current-data APIs must verify current permissions.
- Expiration time is sampled from a unified time source after acquiring needed locks. Know whether the database clock function returns transaction start time or actual statement execution time; a transaction waiting long on locks must not use an old timestamp to accept an expired invite.
- If the target account can be suspended or leave the tenant during acceptance, recipient eligibility checks also need a defined serialization point. Lock the relevant membership record in a consistent order, or use versioning and matching update protocols. Merely reading an `active` flag while ignoring races with revocation commands is insufficient if policy requires active membership at transfer time.
- Currently active policy must still apply. `policy_version` on the invite serves traceability; it is not a ticket to bypass a newly enacted security prohibition.
- Any failure between updating the owner and updating the request must roll back both. Writing outbox and audit inside the same transaction avoids state changes lacking business trails.

If you want to persist `EXPIRED` when expiration is detected, design a committed rejection outcome or use a separate finalization flow. Updating to `EXPIRED` and then throwing an exception that rolls back the whole transaction will not persist the expired state. Even if that state is not persisted, acceptance must still be blocked.

### 8.3. Locks must be respected by all conflicting flows

An accept transaction locking the order will not solve races if the fulfillment flow reads conditions elsewhere and dispatches shipment commands without joining the same protocol.

Two common approaches:

- **Pessimistic locking:** transfer, fulfillment reservation, cancellation, and related condition-changing commands all lock the order's coordination record, re-read state, and then write. Always use a single lock acquisition order to reduce deadlocks.
- **Conditional updates:** update only if owner, epoch, state, and version still match expectations; check the updated row count. If zero rows changed, reload and decide whether to reject or retry. Changes to the transfer request and outbox must still sit inside the same transaction.

Conceptual example of a conditional update:

```sql
UPDATE orders
SET owner_id = :target_owner,
    ownership_epoch = ownership_epoch + 1,
    version = version + 1
WHERE tenant_id = :tenant
  AND id = :order_id
  AND owner_id = :source_owner
  AND ownership_epoch = :source_epoch
  AND version = :expected_version
  AND state IN ('DRAFT', 'CONFIRMED')
  AND fulfillment_state = 'NOT_RESERVED'
  AND financial_operation_state = 'NONE';
```

This SQL illustrates only the order-record protection predicates; it does not perform the whole business logic. Invite state, recipient, expiration, membership, and proposed terms must still be checked, protected, and updated consistently in the transaction. An updated row count of one is a necessary condition for the success branch, not complete proof of authorization.

Never use "last request wins" for ownership transfers. On deadlock or version conflict, retries must re-evaluate the decision against fresh state; never replay a write pre-approved on stale data.

## 9. Synchronizing with fulfillment and external systems

Database transactions only protect changes participating in those transactions. They cannot automatically roll back a parcel already handed over to a shipping partner.

An easy-to-explain policy is that **an order can no longer be transferred once reserved for fulfillment**:

1. Fulfillment flow locks the order, checks state, and marks `fulfillment_state = RESERVED` before creating the external request event.
2. Accept flow checks `NOT_RESERVED` under the same locking protocol.
3. If fulfillment wins the race, ownership transfer is rejected and the invite may be invalidated.
4. If transfer wins, fulfillment must subsequently read the new owner and current data. If invites must be cancelled before reserving the order, both updates must share the same transaction.
5. When external systems consume ownership-sensitive info, events must carry the relevant version or epoch and handlers must be able to detect stale commands.

If a product permits transfers after commands have been dispatched externally, confirmation, compensation, and pending states must be defined. You cannot simply update `owner_id` and assume all systems agree on the new owner.

## 10. Idempotency for duplicate requests and uncertain outcomes

Timeouts do not prove a transaction failed. A client may resend a command when the first attempt already committed but the response was lost.

### 10.1. Key scope and fingerprint

A reasonable scope for this example is:

```text
(tenant_id, actor_id, command_type, idempotency_key)
```

The fingerprint is computed from the normalized command intent, including order ID, invite ID or recipient depending on command type, plus fields altering the outcome. Do not hash raw JSON strings if property ordering carries no business meaning.

| Case | Desired behavior |
| --- | --- |
| Same key, same actor, same content, completed | Return same minimal receipt |
| Same key, changed recipient or invite ID | Reject because key was used for a different command |
| Two requests with same key arrive concurrently | One claims the slot; the other waits boundedly or receives in-progress status |
| Same command using a new key | State machine and data constraints continue blocking duplicate effects |
| Different actor uses same key string | Never receive the original actor's private result |
| Idempotency record retention expired | Terminal states and invariants still block illegal re-transfer |

Slot reservation, business updates, and result storage need clear transaction design. In same-transaction storage designs, a concurrent request might not yet see an uncommitted in-progress record and must rely on unique constraints plus wait or conflict handling. Never treat "read missing key then insert" as sufficient.

Idempotency does not replace authorization. Someone other than the recipient cannot accept an invite even if they know the key used. Replay results should also exclude full order snapshots, because read permissions may have changed after the command completed.

### 10.2. Side effects still need deduplication

Outbox guarantees events are persisted alongside business changes for redelivery. Delivery and consumption mechanisms usually must tolerate the same event arriving multiple times.

Use `event_id` for consumers to identify already-processed events, placing consumer updates within an appropriate consistency boundary. For email or SMS providers, evaluate provider deduplication and sending design; never claim "exactly-once delivery" merely because an outbox exists.

Rate limits by actor, order, and recipient help curb invite spam. Caps on total transfers or cooldown periods between transfers are separate anti-abuse rules that must be enforced consistently if required by the product.

## 11. Invites, tokens, and stale permissions after transfer

### 11.1. Invite links must not replace identity

If an invite uses a secret in a URL, that secret must be unpredictable, time-limited, and bound to a single transfer request. Storing a hash of the secret instead of plaintext reduces impact if invite records are read illegitimately.

Nevertheless, in this lesson's model, the acceptor must still log in as the exact target account. Knowing a link is insufficient to claim ownership. Email invites for users without accounts yet require a dedicated flow verifying the email address and binding the authenticated account to the invite; never let the browser submit an arbitrary `targetUserId` at the final step.

Never log invite secrets in logs, audits, or analytics payloads. Avoid putting secrets in URLs where they can be captured in browser history, referrers, or tracking tools. Pages opened from links should only present a confirmation step; never use `GET` to accept ownership transfers since links can be prefetched by email scanners or previewers.

### 11.2. Epochs are only useful when checked

After transfer, audit every place that might still hold the conclusion "An is owner":

- Management endpoints, detail views, document downloads, and order list queries.
- Action tokens for order cancellation, delivery edits, or opening management pages.
- Permission caches, content caches, signed download URLs, and URLs embedded in old emails.
- WebSockets, push notifications, and order-tracking subscriptions.
- Queued background jobs not yet executed.
- Support APIs and internal access relying on precomputed permissions.

A capability may carry `order_id`, `subject_id`, `ownership_epoch`, `action`, and expiration. Upon use, the server must verify signature, action scope, and current epoch or an equivalent revocation mechanism. Incrementing the epoch in data without checking it on token use will not revoke access.

If permissions are cached, emitting a cache-invalidation event after commit still leaves a window where stale cache entries are used. For sensitive operations requiring immediate revocation, check authoritative state or use a versioning and consistency mechanism meeting that requirement. Short TTLs only bound the risk window; they do not provide instant revocation.

For data already sent to a browser or downloaded files, transferring ownership cannot make a user forget copies already received. Designs must minimize shared data prior to transfer and distinguish ongoing access rights from previously disclosed data.

## 12. Preserving financial rules and benefit controls

Ownership transfer is easily misused to break rules wrongly tied to the current account.

### 12.1. Refunds

Suppose An paid, then transferred management rights to Bình. If the refund API defaults to pulling the bank account from the current owner, Bình could receive An's money without any authorizing policy.

Clearly separate:

- Who may request cancellation or refund given order state.
- Which payment transaction is refundable, how much refundable value remains, and what other refund requests exist.
- Which refund destination is permitted under payment policy.
- Who may view payment instrument data or receipts.

In the sample policy, transferring owner does not modify payment references and does not allow freely re-choosing refund destinations. If a product supports transferring financial entitlements, that must be a separately designed and approved workflow.

### 12.2. Promotions and limits

If a promotion is single-use per order, record usage by the order's stable identifier and benefit event. Never reset counters because the owner changed. If a promotion is capped per buyer, household, or organization, preserve relationships needed to enforce that rule, not solely the new `owner_id`.

Repeated circular transfers, transfers right before refunds, or multiple accounts receiving orders from one source are monitorable signals. Interpret them against product policy; risk signals do not automatically prove every transaction is fraudulent.

## 13. Audits and operational error handling

A successful transfer event should record enough information to reconstruct the decision:

```json
{
  "eventType": "ORDER_OWNERSHIP_TRANSFERRED",
  "eventId": "evt-example",
  "tenantId": "tenant-T",
  "orderId": "order-example",
  "transferId": "transfer-example",
  "initiatedBy": "user-A",
  "acceptedBy": "user-B",
  "previousOwnerId": "user-A",
  "newOwnerId": "user-B",
  "previousOwnershipEpoch": 7,
  "newOwnershipEpoch": 8,
  "policyVersion": "order-transfer-policy-v3",
  "correlationId": "correlation-example"
}
```

The system adds a server timestamp and exception basis if applicable. Never record invite tokens, cookies, card details, or full shipping addresses in this event. Audits must be protected from unauthorized modification and have scoped access because they themselves reveal relationships between accounts.

Business errors should tell legitimate users the next step without becoming an order-enumeration oracle. Internally distinguish reasons like `RECIPIENT_MISMATCH`, `TRANSFER_EXPIRED`, `ORDER_NOT_TRANSFERABLE`, `STALE_OWNERSHIP`, and `IDEMPOTENCY_CONFLICT`, while external APIs apply a consistent disclosure policy. For unauthorized actors, avoid confirming whether an order or recipient exists.

Track metrics such as rejections for recipient mismatch, stale invite usage, rapid successive transfers, concurrency conflicts, and event-publishing errors. This data helps detect abuse and workflow bugs, never an excuse to log extra secrets.

## 14. Testing multi-step logic attack chains

Tests must verify durable state and post-operation permissions, not just HTTP codes. For concurrency scenarios, use controlled synchronization so two transactions meet at the exact test point; do not merely fire two requests hoping a race happens.

| Category | Scenario | What must be proven |
| --- | --- | --- |
| Happy path | An invites Bình; Bình accepts when order eligible | Owner changes once, epoch increments by one, request closes, audit and outbox exist |
| Object-level auth | Cường swaps `orderId` to An's order | No invite created, no order data leaked, owner unchanged |
| Data spoofing | Send `sourceOwnerId`, `ownerId`, or `tenantId` in non-editable DTO | Rejected or ignored per contract; security fields unchanged |
| Wrong recipient | Cường holds link but is not Bình | Cannot view out-of-scope details or accept |
| Mismatched objects | Use `transferId` of order A on order B's path | No valid target object found to act upon |
| Cross-tenant | Recipient or actor belongs to another tenant | No transfer; no accounts or out-of-scope orders leaked |
| Self-transfer | An picks An | No request created, epoch unchanged |
| Expiration | Request arrives before deadline but waits on locks past deadline | Rejected per defined decision timestamp |
| Revocation | An revokes then Bình uses old link | Cannot accept |
| Circular transfer | An → Bình → An, then use invite from initial epoch | Rejected because source epoch no longer matches |
| Changed terms | Key data changes after invite sent | Invite invalidated or reconfirmation forced per policy |
| Recipient eligibility | Bình suspended or leaves tenant during acceptance | Outcome follows chosen serialization point, not stale check |
| Two create requests | Two requests with different keys invite on same order | At most one active request; unique constraint not bypassed by app logic |
| Duplicate accept | Two requests (same or different keys) accept same invite | Single business transfer; consistent replay result |
| Accept vs. revoke | Bình accepts concurrently with An revoking | Only one branch from `PENDING` wins; no half-accepted/half-revoked state |
| Accept vs. dispatch | Accept races with reserving order for shipment | Both obey same protocol; no transfer once blocked |
| Idempotency key | Reuse key with different target or transfer | Rejected; does not return another command's result |
| Timeout after commit | Lost response then client retries | Returns old receipt, does not increment epoch again or write extra events |
| Pre-commit failure | Error after owner update before outbox write | Owner, request, and idempotency result roll back together |
| Duplicate event delivery | Consumer receives same `event_id` twice | Deduplicated business side effects do not repeat |
| Stale permissions | An uses old cancel token, management URL, or stale cache | All rights relying solely on old ownership are denied per revocation requirements |
| Refunds | Bình requests changing refund destination after transfer | Financial rights not inferred from new owner |
| Promotions | Transferring across multiple accounts to re-claim benefit | Usage history not improperly reset |
| Private history | Bình reads An's receipts or payment info | Sees only data permitted by policy |

Good transaction tests also inspect post-failure state: no new owner remains if the request is not `ACCEPTED`, no notification sent for uncommitted invites, and no success idempotency record for a rolled-back transaction.

## 15. Practice exercise: from abusable API to invariant-enforced command

Given the initial design:

```java
void transfer(String orderId, String targetUserId) {
    requireLoggedIn();
    Order order = orders.find(orderId);
    if (order.state() != SHIPPED) {
        orders.setOwner(orderId, targetUserId);
        email.sendTransferNotice(targetUserId, orderId);
    }
}
```

Analyze this design using the following questions:

1. Who is permitted to call this? Is there proof the caller owns that exact order?
2. Why is "not `SHIPPED`" insufficient to describe transferable states?
3. Did the recipient consent and qualify within the right tenant?
4. When two requests run concurrently or fulfillment begins between read and write, what protects invariants?
5. If the update succeeds but sending email fails, what happens when the client retries?
6. After transfer, where are old links and both parties' refund rights handled?

A proper fix requires all relevant components: offer-creation command, recipient-bound acceptance command, state machine, source owner and epoch, transaction or conditional update, idempotency, outbox, audit, and post-transfer authorization checks. For products forbidding transfers, the right fix may be removing the ability to write `owner_id` through standard APIs and keeping only a controlled support exception workflow.

## 16. Implementation reminders

- Start by defining which permissions transfer; creator, payer, shipping recipient, and owner are distinct roles.
- Accepting an offer is valid only for the exact recipient, in the right tenant, before expiration, while source ownership remains intact.
- Authorization decisions must rely on state protected alongside the write operation. All conflicting flows must join that protocol.
- Changing owner, incrementing epoch, closing the offer, and writing business trails must be consistent; notifications and external integrations must handle failures and duplicates separately.
- Old permissions must become invalid wherever used, including tokens, caches, background jobs, and data read paths.
- Test command chains, races, and post-commit effects to catch flaws that login checks or request schemas cannot stop.
