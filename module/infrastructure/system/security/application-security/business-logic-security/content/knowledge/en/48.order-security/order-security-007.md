# Order history integrity: protecting the integrity of order history

## 1. Why is order history part of business security?

**Order history integrity** is the ability to ensure order history accurately reflects the business changes accepted by the system, in the exact order and by the exact acting subject; changes cannot be silently edited, deleted, forged/inserted, or recorded redundantly into multiple effects.

In the Order Security chapter, history does not only serve the "my orders" screen. It is also the basis for answering critical questions:

- Who confirmed, cancelled, shipped, or adjusted the order? Was that person authorized to do so at that time?
- Which states did the order pass through? Were approval or payment steps bypassed?
- How did the total amount, shipping address, or pricing version change?
- Which request originated a refund, how was it approved, and has it actually been processed?
- When two operations ran concurrently, which change was accepted first?

For example, a `PAID` order is directly updated to `CANCELLED`, yet history does not record who cancelled it and no refund workflow occurs. Or a staff member calls an API to edit an old history entry from "customer requested cancellation" to "customer received goods." Both destroy operational evidence, even while the database runs normally and every request uses logged-in accounts.

The business logic security module treats this as a combined problem of business invariants, state machines, object-level authorization, transactions, idempotency, and abuse testing. Simply writing more logs does not solve those problems.

## 2. Distinguishing current state, business history, and technical logs

| Data category | Question answered | Typical requirements |
|---|---|---|
| Current order state | Where is the order now, at what version, using which price snapshot? | Used to make business decisions and control concurrent updates |
| Accepted business history | Which valid changes have happened to the order? | Durable, ordered, bound to committed changes |
| Security audit log | Who attempted unauthorized access, tampering, or rejected actions? | Retains trails of failed behavior too, avoids leaking sensitive info |
| Technical logs and tracing | Where did a request fail, how long did it take, which services did it cross? | Supports diagnostics; may use sampling or different retention |
| UI projection | Which timeline should the user see? | Can be filtered by permissions and lag behind the authoritative source |

A log line saying "confirm order success" emitted before the transaction commits does not prove the order was confirmed. The transaction can roll back afterward. Conversely, a rejected request may require a security log entry, yet must never produce a business event signifying the order changed state.

The data-authority model must also be explicitly chosen:

1. **Current order is the authoritative state source:** the `orders` table holds the decisive state; the `history` table records changes and must update consistently with `orders`.
2. **Event sourcing:** the sequence of accepted events is the authoritative source; current state is derived from events per a defined contract.

This lesson primarily uses the first model. Having a history table does not mean the system uses event sourcing. A table storing only descriptions like "updated order" usually lacks enough data to reconstruct the entire order.

## 3. Defining invariants before designing the history table

### 3.1. State changes and history must succeed or fail together

In the illustrative model, every accepted business change increments `order.version` by one and creates exactly one corresponding history event. There must never be a new state missing an event, or a success event while the state remains old.

```text
Before change:
    order.version = n
    order.state   = S1

After commit:
    order.version = n + 1
    order.state   = S2
    history contains event version n + 1, transitioning S1 → S2

On failure:
    order stays at version n and state S1
    no success business event exists for that change
```

If a single change requires multiple events, define an ordering within the version, such as `(orderVersion, eventIndex)`, or an independent event sequence. Never reuse the same version number across multiple events while still assuming version is history's unique key.

### 3.2. Ordering must be controlled by the server

- Version increments in the order changes are accepted per order.
- Two distinct events must not occupy the same version of the same order.
- `eventId` identifies an event; it does not inherently express order.
- Timestamps aid temporal investigation; they do not replace sequences or versions.
- Client-sent timestamps and identities must never automatically become the system's authoritative recorded time or actor.

Two requests can share identical timestamps. Clocks across services can also drift. Therefore, never determine state order solely by `ORDER BY created_at`.

### 3.3. Record only what the system has verified

Events must bind to the exact order, tenant, acting user or service, and permitted operation. Payloads are constructed from server-accepted data, not arbitrary copies of entire requests.

For example, "customer submitted refund request" differs from "refund request approved," and both differ from "provider confirmed refund." Collapsing all three into one `REFUNDED` event causes history to overclaim what actually happened.

### 3.4. Old events must not be edited to match desired outcomes

After commit, event contents must remain immutable per defined retention policies. Correct business mistakes via authorized adjustment or compensating events linked to the original event; never overwrite history to pretend mistakes never existed.

## 4. What should a history record contain?

| Field or field group | Meaning and notes |
|---|---|
| `eventId` | Event identifier, server-generated; used for linking and deduplication |
| `tenantId`, `orderId` | Object scope; must be checked on both read and write |
| `orderVersion` | Position of the change in the order sequence per the chosen model |
| `eventType`, `schemaVersion` | Event meaning and payload schema version |
| `fromState`, `toState` | Accepted state transition; not mandatory to change state for every event type |
| `actorType`, `actorId` | Acting user, staff member, service, or system task |
| `recordedAt` | Timestamp recorded by the system, taken from the authoritative clock or database |
| `occurredAt`, `source` | Timestamp reported by an external source and reporting source; must be distinguished from recorded time |
| `commandId`, `correlationId`, `causationId` | Links request, processing trace, and immediate cause |
| `reasonCode`, bounded notes | Business reason and supplemental explanation; user notes remain untrusted input |
| Change payload | Values or references needed to understand the change, per an allow-listed schema |
| Integrity markers if any | Algorithm version, previous hash, digest, signature, or key ID depending on threat model |

Example of an event created after the server accepts order confirmation:

```json
{
  "eventId": "evt-2401",
  "tenantId": "tenant-a",
  "orderId": "order-81",
  "orderVersion": 18,
  "eventType": "ORDER_CONFIRMED",
  "schemaVersion": 1,
  "fromState": "PENDING_CONFIRMATION",
  "toState": "CONFIRMED",
  "actorType": "CUSTOMER",
  "actorId": "user-52",
  "recordedAt": "2026-11-22T02:15:00Z",
  "source": "ORDER_API",
  "commandId": "cmd-617",
  "reasonCode": "CUSTOMER_CONFIRMED",
  "payload": {
    "acceptedPriceSnapshotId": "price-81-r2"
  }
}
```

Not all order data needs to be placed into every event. For price changes, reference the immutable snapshot and its revision. For address changes, consider keeping a reference to a separately managed data record rather than duplicating full personal details across numerous events and logs.

A change that does not alter state—such as updating the shipping method before finalization—can still be a business event worth recording. Name the event accurately instead of pretending the state changed.

## 5. The state machine dictates what enters history

History is not a backdoor for performing operations. An API like `POST /orders/{id}/history` accepting an arbitrary `toState` and mutating the order accordingly is dangerous: callers could self-declare that approval or payment succeeded.

APIs should accept **business commands** such as confirm, request cancellation, approve cancellation, record shipment, or request refund. The server verifies permissions and preconditions, performs the update, and generates the corresponding event itself.

```mermaid
stateDiagram-v2
    [*] --> PENDING_CONFIRMATION
    PENDING_CONFIRMATION --> CONFIRMED: Valid customer confirmation
    PENDING_CONFIRMATION --> CANCELLED: Cancel before confirmation
    CONFIRMED --> PAID: Verify payment
    CONFIRMED --> CANCELLED: Cancel under allowed conditions
    PAID --> PACKED: Warehouse confirms packing
    PACKED --> SHIPPED: Verify carrier handover
    SHIPPED --> DELIVERED: Record valid delivery
    PAID --> REFUND_REQUESTED: Accept refund request
    REFUND_REQUESTED --> REFUND_APPROVED: Authorized approver approves
    REFUND_APPROVED --> REFUNDED: Verify refund completed
```

The diagram illustrates one workflow and does not cover every commerce model. Postpaid orders, partial payments, or post-delivery cancellations require different states and rules. What must hold is that every transition has appropriate preconditions and evidence.

For example, customer support may be allowed to create `REFUND_REQUESTED`, yet not `REFUND_APPROVED`. An approver must not write `REFUNDED` merely by clicking approve; that state still depends on the actual outcome of the refund flow.

History must preserve these distinctions to detect bypassed approval steps. A single `updatedBy` column on the order only tells who modified it last and cannot replace that decision chain.

## 6. Writing order, history, and outbox in the same transaction

### 6.1. Write patterns that easily produce corrupt history

```text
Pattern A:
    UPDATE order
    COMMIT
    INSERT history

Risk: process crashes after commit → state changed but history is missing.

Pattern B:
    INSERT history recording success
    COMMIT
    UPDATE order

Risk: update fails → history claims a change that never occurred.
```

If order and history share the same database, putting them in the same transaction is the most direct boundary. If events must be sent to other systems, add an outbox record in that transaction; outbound delivery occurs after commit.

### 6.2. Java application-layer flow example

The snippet below illustrates business ports, not a standalone compilable class. `transactions`, `commands`, `orders`, `history`, and `outbox` must participate in the same local transaction. `caller` comes from the authentication context, never bound from JSON requests.

```java
ConfirmResult confirm(ConfirmCommand command, Caller caller) {
    return transactions.required(() -> {
        var commandRecord = commands.claimOrRead(
                caller.tenantId(),
                caller.userId(),
                "CONFIRM_ORDER",
                command.idempotencyKey(),
                fingerprints.forConfirm(command));

        if (commandRecord.isCompleted()) {
            authorization.requireReadOrder(
                    caller, commandRecord.orderId());
            return commandRecord.savedResult();
        }

        var before = orders.requireOwnedOrder(
                caller.tenantId(), caller.userId(), command.orderId());
        authorization.requireConfirm(caller, before);

        if (before.version() != command.expectedVersion()) {
            throw new VersionConflict();
        }
        stateMachine.requireTransition(
                before, OrderState.CONFIRMED);

        long nextVersion = Math.incrementExact(before.version());
        var after = before.confirmed(nextVersion);
        var event = events.orderConfirmed(
                before,
                after,
                caller,
                commandRecord.commandId(),
                clock.instant());

        int changed = orders.updateIfVersionAndStateMatch(
                before, after, caller);
        if (changed != 1) {
            throw new VersionConflict();
        }

        history.append(event);
        outbox.append(event);

        var result = new ConfirmResult(
                after.id(), after.version(), event.eventId());
        commands.complete(commandRecord, result);
        return result;
    });
}
```

Important contracts of the example:

- `claimOrRead` uses a database unique constraint, checks the fingerprint, and handles contention inside the adapter; do not merely pre-check with a `SELECT`.
- An already-used key with a different fingerprint must be rejected. An in-progress key needs a pending result or defined retry mechanism; never allow two requests to simultaneously claim ownership.
- `requireOwnedOrder` enforces exact tenant and owner; staff or admin flows require separate policies per operation and object.
- `events.orderConfirmed` builds its payload from accepted data, never taking `actorId`, `eventType`, or target state arbitrarily from the request.
- Failures writing history, outbox, or the idempotency result must roll back the order change as well. Never catch history write failures and still commit.
- The idempotency, history, and outbox records in the example share the same database as the order. If they live in separate services, never assume a local transaction spans them.

The adapter's conditional update can be based on SQL like:

```sql
UPDATE orders
SET state = 'CONFIRMED',
    version = :next_version
WHERE tenant_id = :trusted_tenant_id
  AND order_id = :order_id
  AND owner_id = :authenticated_user_id
  AND version = :expected_version
  AND state = 'PENDING_CONFIRMATION';
```

The `:...` placeholders are descriptive parameters bound via the chosen library's mechanism. The affected row count must be exactly one before appending history. When zero rows match, the service handles the conflict or rejects within authorized scope, never dropping the version condition to retry.

### 6.3. Storage constraints supporting business rules

Useful constraints in the one-event-per-version model:

```text
orders:
    PRIMARY KEY (tenant_id, order_id)

order_history:
    PRIMARY KEY (event_id)
    UNIQUE (tenant_id, order_id, order_version)
    FOREIGN KEY (tenant_id, order_id) → orders

command_records:
    UNIQUE (tenant_id, actor_id, operation, idempotency_key)

outbox:
    UNIQUE (event_id)
```

Uniqueness prevents two events at the same version, yet does not by itself stop version gaps, forged events, or semantically wrong payloads. Foreign keys prove an order exists, not that the caller is authorized or the transition is valid. Database constraints must work alongside the application service and state machine.

## 7. Idempotency: one intent must not become multiple changes

Retries happen naturally when clients lose network connectivity or miss responses even though the server committed. If a retry increments version again and appends a new confirmation event, history would describe multiple decisions from a single intent.

Command idempotency must bind to an appropriate scope such as tenant, subject, and operation type; fingerprints cover order, expected version, and business-impacting inputs. Once completed, return the saved result after checking current read authorization, without re-executing the command.

Distinguish three identifiers:

| Identifier | Represents | Does not guarantee on its own |
|---|---|---|
| Command idempotency key | Same intent resent via API | Preventing two distinct intents from duplicating effects if using two different keys |
| `eventId` | One created business event | Recognizing two events with different IDs referring to the same payment transaction |
| Source business identifier | E.g., provider transaction or refund ID | Proving the source was authenticated or the operation is allowed |

For example, a provider may send two webhooks with different event IDs referencing the same payment transaction. Deduplicating solely by webhook ID could still credit payment twice. Payment flows also need invariants on the source transaction and effect type, alongside state, amount, and currency checks.

Conversely, do not deduplicate all events of the same type on the same order: an order can have multiple legitimate address updates before finalization. Deduplication keys must express the exact business meaning of the operation.

Idempotency does not replace authorization, version checks, or transition preconditions. Two requests with two different keys must still contend on the same version and obey order invariants.

## 8. Concurrent updates and event ordering

Suppose an order is at version 17, state `PENDING_CONFIRMATION`:

```text
Request A: confirm order, expectedVersion = 17
Request B: cancel order,  expectedVersion = 17

A's conditional update succeeds:
    state = CONFIRMED, version = 18
    append ORDER_CONFIRMED, orderVersion = 18

B's conditional update fails:
    does not append a success ORDER_CANCELLED
    returns conflict so caller reloads and decides
```

Do not automatically rewrite B's `expectedVersion` to 18 and execute cancellation without re-evaluation. Original conditions and intent may no longer hold once the order is confirmed.

Both pessimistic locking and optimistic locking can work, provided every write path follows the same protocol. A background job updating `state` directly without incrementing `version` and appending history breaks the entire system's invariant.

When an operation spans multiple orders, appropriate transaction rules and lock ordering are needed. Never assume order A's version can be compared directly with order B's version to establish a global order.

### Reading history consistently

To display a timeline, sort by the defined version and filter by tenant/order on the server. For stable pagination while new events continue arriving, fix a `maxVersion` ceiling for the read and paginate by cursor within that bound.

If a screen must prove current state and history match at the exact same point in time, two separate reads can observe two different moments. Use a read transaction at an appropriate isolation level or a version-based read protocol. Caches, replicas, and asynchronous projections must declare lag per product contract; never base sensitive operations on a stale timeline.

## 9. Read access, append rights, and tamper prevention

### 9.1. Object-level protection, not merely role-based

Authenticated users must still not read another order's history by changing `orderId`. Every history query must pass through tenant scope and the order's authorization policy. Never read history first and check permissions only after assembling the response.

Customer-facing projection APIs may hide internal reasons, staff identities, or anti-fraud details. Filtering the response must not alter the history source. Export endpoints, internal search, and file downloads must enforce the exact same permission boundaries.

### 9.2. Restricting write paths

- Users submit business commands; they cannot submit complete history records directly.
- Application services only have controlled append paths; provide no endpoint to edit or delete individual events to "tidy up a timeline."
- Operations accounts should not have arbitrary update privileges on history via routine admin tools.
- When using database privileges, triggers, or procedures to restrict writes, configure and verify the actual privileges of the application runtime account.
- Migrations, data imports, and bug fixes must follow dedicated procedures with clear trails and execution origins.

Blocking `UPDATE` or `DELETE` on history alone is insufficient. A compromised account can still insert forged events or skip recording if it holds rights to update orders outside standard flows. Protect both order-mutation paths and history-write paths while applying least privilege.

Highly privileged database accounts can bypass many barriers. Thus, "append-only" should be described precisely in terms of the threats and actors it blocks, rather than claiming data can never be altered under any circumstances.

### 9.3. Authoritative metadata and user notes

The actor identity comes from the authentication context or verified service identity. When on-behalf-of actions are supported, distinguish the acting operator from the represented subject along with the delegation basis.

A note reading "approved by department head" is merely plain text without a separate verified approval decision. Never interpret notes as proof of authority. Safely encode notes for their output context when displaying; when logging, prevent control characters from forging log lines.

## 10. Tamper detection with hash chains, HMAC, and independent anchors

Keeping history immutable at the application layer stops many ordinary abuses. If the threat model also includes storage modification or trail deletion by privileged actors, tamper-detection mechanisms can be added.

### 10.1. What does a hash chain prove?

An audit chain can be described as:

```text
canonicalEvent[n] = serializeCanonical(
    chainId, tenantId, orderId, orderVersion,
    eventId, eventType, schemaVersion,
    actor, recordedAt, payload
)

hash[n] = HASH(domainTag || hash[n-1] || canonicalEvent[n])
```

`serializeCanonical` must map semantically identical data to identical byte sequences per a defined contract. Specify field ordering, number representations, timestamps, nulls, encoding, and component delimiters. Never concatenate strings arbitrarily in ways where two different input sets produce the same pre-hash input.

Verification checks contents, ordering, versions, and hash links. However, a hash chain has no secret: someone who can alter all data and hashes can recompute the whole chain. It detects changes relative to a trusted reference value; it does not create that trusted reference by itself.

### 10.2. HMAC and signatures have their own limits

HMAC uses a secret key; digital signatures use a signing key and corresponding verification mechanism. They make altering data while keeping valid proofs harder for anyone lacking the key. Keys must be managed separately from the protected data per the threat model, with key identifiers and rotation policies.

If the application itself is compromised and still authorized to sign arbitrary payloads, an attacker can abuse the signing path. Cryptographic proofs also do not prove an action was authorized by the right person if the inputs at signing time were already wrong.

Per-event signatures do not prove a sequence is complete: signed events can still be deleted. Check sequences, chaining, and trusted start/end markers to detect missing or reordered records.

### 10.3. Detecting tail truncation requires an anchor

If an attacker deletes trailing events and updates `order.version` and the head digest in the same database, the remaining chain can still self-verify. An independent anchor can store:

```text
chainId, highestAcceptedVersion, headDigest, anchoredAt,
algorithmVersion, anchor verification info
```

The anchor must reside in an appropriately independent control domain—such as properly configured immutable storage or a separate audit system. If the anchor is editable with the same credentials, the added protection is very limited.

Batch anchoring only protects up to the anchored point; newer trailing events still have an exposure window before reaching the external anchor. Designs must state this window and how data loss is detected, rather than marketing hash chains as replacements for transactions, authorization, or backups.

## 11. Outbox, messaging, and history projections

Outbox solves atomically committing local changes and event-publishing intent. It does not turn network delivery into exactly-once delivery in all cases.

```text
Local transaction:
    update order
    + append history
    + append outbox
    + save command result

After commit:
    publisher reads outbox and sends message
    consumer receives, deduplicates, and updates projection
```

A publisher can send successfully and crash before marking sent. Therefore messages can repeat. Consumers must update projections and applied-event markers in their own single transaction, or via an equivalent guarantee.

Per order, a consumer can key off version:

- Receives next expected version: apply if event is valid and payload meets contract.
- Receives exact already-applied event: ignore duplicate effect.
- Receives future version ahead of sequence: buffer/wait or request missing backfill; never skip gaps and treat the timeline as complete.
- Receives same version with different event or contents: treat as a conflict requiring investigation, not a routine duplicate.

If storing messages before prerequisites arrive, distinguish "received" from "applied." Marking complete immediately upon receiving an out-of-order future event can cause a consumer to lose that event on subsequent processing.

A search or customer timeline projection can be wiped and rebuilt if the event contract supports it. Never rebuild the authoritative order state from an incomplete history and blindly treat the result as ground truth. In the model where `orders` is the authoritative state source, recovery must reconcile state, history, and relevant external systems.

Webhooks from payment or shipping providers also cross a trust boundary. Authenticate the source, reconcile transaction/object, and verify state transitions before emitting internal business events. A `status: delivered` body in an unauthenticated request is insufficient grounds to append `ORDER_DELIVERED`.

## 12. Corrections, retention, and sensitive data

### 12.1. Correcting errors with a new decision

If staff mistakenly recorded delivery, do not edit the old `ORDER_DELIVERED` event into `ORDER_SHIPPED`. Execute an authorized adjustment operation recording reason, actor, approval if needed, and link to the corrected event. The state machine must determine the post-adjustment state, rather than merely adding a note while leaving the current state untouched.

Similarly, amending a locked address or adjusting pricing must reference a new revision and propagate to fulfillment and payment per workflow. A "data edited" event does not automatically bring related systems into consistency.

### 12.2. Immutable history does not mean keeping everything forever

Data retention policies must be defined per data type and purpose. Minimize putting phone numbers, detailed addresses, payment tokens, or authentication secrets into payloads. Sensitive data can live in a controlled store referenced from events.

If business rules require masking, deleting, or anonymizing data under policy, design the integrity impact upfront. Altering payloads inside a hash chain breaks verification; never silently recompute all hashes and claim history never changed. Options such as storing references, redaction proofs, or minimal info must be evaluated against concrete requirements.

Backups, archives, and anchor stores also require appropriate access policies, retention periods, and recoverability. An altered primary history with intact independent backups and anchors aids forensics; backups sitting under the same compromised account scope may be insufficient.

### 12.3. Detecting missing history after an incident

When discovering an order changed without history, never fabricate an event with an old timestamp pretending it is original evidence. Preserve incident trails, reconcile backups/outbox/related systems, and explicitly document which records were recovered or backfilled later and on what basis.

Distinguish inferred business timestamps from recovery-recording timestamps. Making recovery origins explicit prevents turning an estimate into authoritative history.

## 13. Attack scenarios and invariant-based testing

Tests must inspect order, history, outbox, idempotency records, and external side effects. Merely seeing an error response does not prove the system did not emit a bad event or change state before failing.

| Scenario | How to execute | Outcome to prove |
|---|---|---|
| Actor spoofing | Send different `actorId` or `actorType` in payload | Authoritative actor comes from auth context; forged data does not dictate history |
| Time spoofing | Send past or future `recordedAt` | Recorded time is server-controlled; source time, if stored, is clearly separated |
| Cross-object access | Change `orderId` to another user's or tenant's order | Cannot read or write history; response leaks no order details |
| Bypass approval step | Directly call refund completion from unapproved state | State machine rejects; no misleading success event exists |
| Price tamper via history | Send payload trying to add an event changing total | No history-write path can bypass pricing-adjustment rules |
| History write failure | Inject failure after order update before append finishes | Transaction rolls back; order, history, outbox, and command result stay aligned |
| Outbox write failure | Append history inside transaction then fail outbox | Entire change rolls back per local design |
| Two concurrent actions | Synchronize confirm and cancel reading the same version | Only one wins that version; loser writes no success event |
| Retry after lost response | Commit then drop response to client, resend same key | Returns saved result; no version increment or extra event appended |
| Same key, different intent | Reuse key with different order or expected version | Rejected on fingerprint conflict; old result not overwritten |
| Different key, same source effect | Send two webhooks with distinct event IDs for same payment transaction | Source-transaction invariant prevents crediting funds again |
| Duplicate message delivery | Publisher or broker delivers same event multiple times | Consumer applies only one effect to projection |
| Out-of-order messages | Deliver version 20 before 19 | Wait/backfill mechanism activates; timeline not declared complete |
| Same version, different content | Send a different event for an already-applied version | Flags conflict and preserves forensic evidence; not ignored as routine duplicate |
| Modify old record | Attempt `UPDATE`/`DELETE` via ordinary app account | Blocked per configured controls; no routine API bypasses it |
| Insert forged event | Attempt `INSERT` into history without standard order transition | Write permissions and update protocols prevent or reconciliation detects |
| Tail deletion | Delete last event and rewrite local head in test environment | Independent anchor detects loss of anchored range; unanchored window defined |
| Malicious notes | Input HTML or newlines mimicking system log entries | Not executed in UI; cannot forge log structure |
| Data recovery | Restore from backup or rebuild projection | Versions, event chains, anchors, and source basis reconciled |

Concurrency tests need synchronization points so two operations genuinely collide in the critical region. Running two requests sequentially does not prove race safety. Time tests should use controllable clocks, while rollback tests should inject faults right between transaction steps.

For every business mutation path on an order in the chosen model, two foundational properties can be checked:

```text
Accepted change:
    version increments by exactly one
    + exact corresponding event exists
    + outbox and command result commit together

Rejected change or failed transaction:
    business state unchanged
    + no success event exists for that change
```

Security audit logs for rejected attempts can still be persisted via a separate mechanism; they must never be misinterpreted as evidence that the order changed successfully.

## 14. Investigating a suspicious timeline

When a customer reports "my order changed state on its own," trace the authoritative links:

1. Identify exact tenant/order, current version, and which data source is being read: primary DB, replica, or projection.
2. Inspect the version sequence, state-transition events, and non-state-changing edits; look for version gaps or conflicting events sharing a version.
3. Reconcile actor, command, permissions or approvals, and the accepted intent's fingerprint.
4. Follow correlation/causation across outbox, messages, payment transactions, or shipping updates; distinguish verified source data from self-declared data.
5. If integrity proofs exist, verify the chain with the exact algorithm, key, and independent anchor—never merely compare hashes stored alongside the row.
6. Record findings and remediation via an audited procedure, clearly distinguishing original events from post-incident recovery or adjustments.

A design succeeds when it can explain any change from an authorized command down to the committed state and corresponding event, while showing how edits, deletions, insertions, or duplicate processing are detected within the chosen threat scope. That is the foundation for making order history trustworthy business data.
