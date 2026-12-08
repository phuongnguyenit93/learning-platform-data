# Event replay scenario: valid event applied multiple times

## 1. Scenario: one payment, two point credits

In the **Replay Protection** chapter, event replay is a situation where an event that was previously emitted or processed reappears at the system's input. The event may still have an intact signature, match the schema, and arrive over an authenticated channel, yet applying the business effect again can still be wrong.

Consider a loyalty rewards program: order `ORD-2048` is paid successfully and is eligible to receive 100 points. The order service emits an `OrderPaid` event. The rewards consumer credits the points and then acknowledges receipt of the message to the broker.

| Step | Sequence of events | Consequence if protection is missing |
| --- | --- | --- |
| 1 | Broker delivers event `evt-pay-2048` to consumer A | Consumer starts processing |
| 2 | A credits 100 points and commits DB | Business effect already exists |
| 3 | A loses connection before the broker records acknowledgment | Broker does not know processing finished |
| 4 | Broker redelivers the message to consumer B | B encounters the same event again |
| 5 | B credits 100 points again | One order generates 200 points |

An attacker does not need to tamper with data to cause this bug. A normal network glitch is enough to create a replay. Someone authorized to replay messages or an abused integration account can actively trigger the situation repeatedly.

Within the scope of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, the objective is to protect the rule that **each eligible order creates at most one reward for that purchase**. The mechanism must cover transactions, object-level authorization, order state, and out-of-order events, rather than merely checking whether the event has a valid format.

The example in this lesson only simulates the point-crediting flow. Point refunds, point redemptions, or reward adjustments are separate business operations that require their own operation codes and rules. The illustrative SQL statements use named parameters and a relational database with transactions and unique constraints; row-locking syntax, timestamps, and conflict handling must suit the actual engine.

## 2. Distinguishing replay, new events, and new commands

The following three messages look different at the transport layer, yet may target the exact same effect:

```text
Message A: eventId = evt-101, orderId = ORD-2048, paymentOperationId = pay-701
Message B: eventId = evt-101, orderId = ORD-2048, paymentOperationId = pay-701
Message C: eventId = evt-999, orderId = ORD-2048, paymentOperationId = pay-701
```

A and B share the same event identity. C has a new `eventId` but still attempts to reward the same order and the same payment transaction. Storing only processed `eventId` values will block B, but may not block C.

| Concept | Question to answer | Example |
| --- | --- | --- |
| Event identity | Has the consumer processed this logical message yet? | `(consumer_scope, producer_scope, tenant_id, event_id)` |
| Business effect identity | Does a reward for this order already exist? | `(tenant_id, order_id)` in a once-per-order reward flow |
| Data version | Which source state does the event describe? | `orderVersion = 7` |
| Correlation ID | How are processing steps related to each other? | `traceId`, `correlationId` |

`traceId`, broker redelivery count, or the ID of a single network transmission cannot replace business identity. A retry can have a new trace while still representing the same effect.

Replay is also different from a legitimate adjustment request. If an administrator wants to award bonus points after a policy change, that must be a new adjustment operation with its own reason, authorization, and business key. Do not alter an old event's `eventId` to force the system to credit additional points.

## 3. Pathways that create replay

| Source | Practical situation | Protection requirement |
| --- | --- | --- |
| Broker redelivery | Consumer finished processing but failed to ack, timed out, or restarted | Processing the same event creates no additional effect |
| Producer resend | Producer is unsure whether the previous publish succeeded | Producer keeps logical identity stable; consumer still deduplicates |
| Duplicate webhook | Integration partner resends callback until a response is received | Block duplicates where effects are recorded, not only at the HTTP gateway |
| Replay from DLQ | Operator sends failed messages back to the main pipeline | Must still pass authentication, inbox, and business rules |
| Historical backfill | Replaying a range of events to rebuild data | Separate reconstruction purpose from re-executing real effects |
| Internal abuse | Principal with publish permission resubmits a known event | Permissions by source, tenant, and effect are still checked |
| Late-arriving old event | `OrderPaid` arrives after the order has been refunded | State machine and version must block effects that are no longer valid |

At-least-once delivery infrastructure can intentionally deliver duplicates to avoid dropping messages. Applications must be designed for that property. A "deduplication" option on the producer or broker does not guarantee that changes in the application DB or effects in an external service occur only once.

## 4. A valid envelope does not prove permission to apply

An illustrative envelope:

```json
{
  "eventId": "evt-pay-2048",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "tenantId": "tenant-a",
  "orderId": "ORD-2048",
  "paymentOperationId": "pay-701",
  "orderVersion": 7,
  "occurredAt": "2026-11-22T02:30:00Z"
}
```

`eventId` must be stable for the same logical event. If the producer generates a new ID on every resend, an ID-based inbox loses the ability to recognize those deliveries as duplicates; business constraints must still serve as the next line of defense.

Before touching business data, the consumer must:

1. Authenticate the producer according to the channel mechanism or agreed signature.
2. Verify that the source is authorized to emit `OrderPaid` for the corresponding tenant scope.
3. Validate schema, data types, ID lengths, and supported schema version.
4. Map `producer_scope` from the authenticated identity; do not trust an arbitrary `producer` field in the body.
5. Canonicalize meaningful fields to compute a fingerprint for detecting same-ID-different-content cases.

A signature proves origin and integrity according to the protocol; an old signature can still be valid when a message is replayed. A timestamp limits age under a specific policy, but does not prevent two deliveries of the same message within the accepted window. A nonce only blocks replay if recording the used nonce is atomic and properly scoped.

A fingerprint such as SHA-256 of the canonicalized business envelope helps compare content. It does not replace signatures or authorization. Do not include fields that vary per delivery—such as retry count or a new trace—in the fingerprint if they are not an immutable part of the event.

The canonicalization process must be clearly defined: which fields are included, how numbers and timestamps are represented, and how unsupported fields are handled. If the protocol signs raw bytes, verify those exact bytes per the protocol before canonicalizing for business comparison.

## 5. Two deduplication patterns with gaps

### 5.1. Check if processed, then record at the end

```text
if not exists(processed_event[event_id]):
    add_points(account, 100)
    insert(processed_event[event_id])
```

Two consumers can both read "does not exist", and then both credit points. This is TOCTOU: the check result is not atomically bound to the decision to claim processing rights.

If crediting points commits but the consumer crashes before recording the marker, redelivery will credit again. If the marker is recorded first in a separate transaction, the process can crash before crediting points; redelivery will skip it and the customer receives no points.

| Commit split | Failure window |
| --- | --- |
| Commit point credit, then commit processed marker | Can credit multiple times |
| Commit processed marker, then commit point credit | Can lose the effect |
| Marker and points commit together, but lack unique lock to claim identity | Two competing transactions can still both process |

### 5.2. Deduplicating with in-memory structures or a separate cache

A `Set` in Java is not shared across instances and is lost when the process restarts. A "set key if absent" command in a cache can claim a key, but does not automatically form a single transaction with the points database.

If the cache write succeeds and the process crashes before writing to the DB, rewards can be lost. If the cache expires by TTL or loses data while the ledger remains intact, replays can slip through. A cache can reduce load or assist coordination, but this example places the final guarantee in the DB holding the business effect.

## 6. Invariants and local data model

The invariants of the example:

```text
One event identity has only one committed receipt for the same business consumer.
One order has only one OrderPaid reward record in order_reward_credit.
Creating the credit and increasing the balance must commit together or roll back together.
Points and recipient account come from authoritative data, not arbitrarily from the message.
An old event must not move an order from a terminal state back to paid.
```

`consumer_scope` represents a stable business function, such as `rewards.order-paid`. It is not a pod name, hostname, or deployment version; changing the scope on every deploy makes all old receipts appear nonexistent.

```sql
CREATE TABLE reward_account (
    tenant_id VARCHAR(64) NOT NULL,
    account_id VARCHAR(64) NOT NULL,
    balance BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, account_id),
    CHECK (balance >= 0)
);

CREATE TABLE reward_order_state (
    tenant_id VARCHAR(64) NOT NULL,
    order_id VARCHAR(64) NOT NULL,
    account_id VARCHAR(64) NOT NULL,
    payment_operation_id VARCHAR(128),
    source_version BIGINT NOT NULL,
    status VARCHAR(16) NOT NULL,
    eligible_points BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, account_id)
        REFERENCES reward_account (tenant_id, account_id),
    CHECK (source_version >= 0),
    CHECK (eligible_points >= 0),
    CHECK (status IN ('PENDING', 'PAID', 'REFUNDED', 'CANCELLED'))
);

CREATE TABLE consumer_inbox (
    consumer_scope VARCHAR(64) NOT NULL,
    producer_scope VARCHAR(64) NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    recorded_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_scope, producer_scope, tenant_id, event_id)
);

CREATE TABLE order_reward_credit (
    credit_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    order_id VARCHAR(64) NOT NULL,
    account_id VARCHAR(64) NOT NULL,
    payment_operation_id VARCHAR(128) NOT NULL,
    points BIGINT NOT NULL,
    source_event_id VARCHAR(128) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    UNIQUE (tenant_id, order_id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES reward_order_state (tenant_id, order_id),
    FOREIGN KEY (tenant_id, account_id)
        REFERENCES reward_account (tenant_id, account_id),
    CHECK (points > 0)
);
```

`reward_order_state` is the authoritative eligibility state for the rewards domain in this example, updated via an authenticated, version-managed flow. It is not a table that callers can write to arbitrarily. If it is a projection from the order service, update latency and ordering must be factored into the processing decisions below.

The inbox records that an event has been processed to a durable outcome; the credit records the business effect. The two unique keys solve two different problems. A receipt can exist without a new credit—for example, when the event is ignored because the state is no longer suitable, or when another envelope already created the reward for that order.

The constraint of one credit per order is a choice for this lesson. For workflows that allow multiple reward installments on the same order, the key must include the installment or a system-managed effect ID. Do not add `event_id` to this key and thereby legitimize every replay under a new ID.

## 7. Atomic handler and post-commit acknowledgment

### 7.1. Main processing flow

The handler below is pseudocode describing a local transaction. Reading data after acquiring locks must follow the semantics of the chosen isolation level; when the engine reports a conflict, roll back and re-evaluate in a new transaction.

```text
event = authenticate_authorize_and_validate(message)
fingerprint = hash_canonical_business_envelope(event)

BEGIN TRANSACTION

  INSERT consumer_inbox(scoped_event_identity, fingerprint, db_time)
  -- The unique constraint is the step that claims processing rights for the event identity.

  order = lock_reward_order_state(event.tenant_id, event.order_id)

  if order missing or order.source_version < event.order_version:
      ROLLBACK
      return RETRY_LATER

  if order.status in [REFUNDED, CANCELLED]:
      COMMIT
      return IGNORED_STALE

  if order.status != PAID:
      ROLLBACK
      return QUARANTINE_REQUIRED

  if order.payment_operation_id != event.payment_operation_id:
      ROLLBACK
      return QUARANTINE_REQUIRED

  existing_credit = find_credit(event.tenant_id, event.order_id)
  if existing_credit exists:
      verify_same_business_effect(existing_credit, order)
      COMMIT
      return BUSINESS_DUPLICATE

  points = order.eligible_points
  if points == 0:
      COMMIT
      return NO_REWARD

  INSERT order_reward_credit(
      new_credit_id, order.tenant_id, order.order_id,
      order.account_id, order.payment_operation_id,
      points, event.event_id, db_time
  )

  affected = UPDATE reward_account
             SET balance = balance + points
             WHERE account_identity_matches
               AND addition_is_within_allowed_range

  if affected != 1:
      ROLLBACK
      return ERROR_REQUIRING_CLASSIFICATION

  INSERT notification_outbox_if_required(effect_key = new_credit_id)

COMMIT
return APPLIED
```

Only after a durable result such as `APPLIED`, `BUSINESS_DUPLICATE`, `IGNORED_STALE`, `NO_REWARD`, or a verified duplicate receipt does the adapter ack the message. For `QUARANTINE_REQUIRED`, only ack after the message has been durably handed off to the error-handling pipeline per policy. If the handoff fails, do not ack as if processing finished.

`eligible_points` in this example is the already-established result of the reward policy for the order, not a value requested by the message, and must not be arbitrarily recalculated under a new policy on every replay. The recipient account comes from the authoritative order state. A business key blocking duplicate rewards is not sufficient protection if the very first execution can credit points to an account arbitrarily chosen by the message sender.

Row locking on order state keeps conditions stable while deciding the reward. Flows that update refund or cancellation state must coordinate through the same data and concurrency mechanism. If the refund side modifies a different data store that has not yet synced here, the local transaction cannot automatically know that.

### 7.2. Classifying lag and stale events

Do not treat every "order not yet seen as paid" case as a bad event and commit a receipt to skip it forever.

| Authoritative state at consumer | Action |
| --- | --- |
| No projection yet, or version lower than event | Roll back, defer, or bounded retry; do not commit a completion receipt yet |
| Version recent enough, order still valid for exact payment transaction | Continue checking credit and apply if absent |
| Version recent enough, order already `REFUNDED` or `CANCELLED` | Do not credit points; may commit receipt for the ignore decision |
| Version recent enough, but status or payment ID conflicts | Do not alter order based on message; route to error handling with evidence |

For example, `OrderPaid` version 7 arrives when local state is already `REFUNDED` version 9: do not revert state to `PAID`, and do not issue a new reward. If `OrderPaid` was applied earlier and a refund occurs later, the refund flow needs a separate idempotent reward-reversal operation; the inbox does not perform reward reversal on its own.

With an eventually lagging projection, the system can only make decisions within its designed consistency guarantees. If the product strictly requires never granting rewards once an order is refunded at the source, a protocol or coordination point protecting that rule is needed, or a pending-confirmation and compensation reward model. Do not describe an asynchronous projection as instantaneously consistent data.

### 7.3. Increasing balance with conditional update

Example for the point-crediting step:

```sql
UPDATE reward_account
SET balance = balance + :points
WHERE tenant_id = :tenant_id
  AND account_id = :account_id
  AND :points > 0
  AND balance <= :max_balance - :points;
```

`max_balance` is a system-defined limit within the representable range of the data type. The calling layer validates `points` before binding. Performing the addition in the DB prevents two different orders from reading the old balance concurrently and overwriting each other's result.

If exactly one row is not updated, do not commit the credit and inbox. Classify missing account, exceeded limit, or data error to retry or handle errors appropriately; increasing retry count infinitely will not fix an exceeded business limit.

### 7.4. Failures around commit time

| Failure point | Durable data | What must redelivery do? |
| --- | --- | --- |
| Before starting transaction | No effect yet | Process normally |
| After inbox insert, before commit | On transaction rollback, no receipt or points from this attempt remain | Retry in a new transaction |
| After credit insert, before adding balance | On rollback, the credit is also cancelled | Do not skip just because the insert statement ran once |
| After commit, before ack | Receipt, credit, and balance all exist together | Verify duplicate receipt, do not credit again |
| Connection lost during commit, outcome unknown | May or may not have committed | Look up/reclaim with the same identity; do not assume complete failure |

When the commit outcome is unknown, retries still use the same event and business identity. If the first attempt committed, the unique constraint and stored data steer the retry onto the duplicate path. If the first attempt rolled back, the retry can process normally.

## 8. Handling unique conflicts without masking errors

### 8.1. Inbox key conflict

When inserting into the inbox hits the exact conflict on the event identity key:

1. Roll back the current transaction; do not assume it can still be used after a constraint exception.
2. Read the committed receipt in a new transaction from a source with appropriate consistency guarantees.
3. Compare the fingerprint against the newly authenticated content.
4. If the fingerprint matches, treat it as the same event already having a durable outcome and do not apply the effect again.
5. If the fingerprint differs, treat it as an event identity conflict; record evidence and route to error handling rather than returning as a normal duplicate.

If no committed receipt can be read yet, do not conclude "already processed" merely because an error occurred. Check error classification, competing transaction status, and read source, then retry or report error per policy.

Only exceptions from the exact expected constraint should enter this branch. A foreign key error, connection error, data type error, or a different unique constraint does not mean "the message was already processed".

### 8.2. Reward credit key conflict

When the same order is sent under a new `eventId`, the inbox insert may succeed. The handler must still search for a credit by `(tenant_id, order_id)`.

If a credit already exists, verify that it matches the account, payment operation ID, and established reward, then commit the new receipt without increasing the balance. If those fields conflict, do not merge them into the same effect solely because the order ID matches.

Row-locking the order state helps handlers following the same protocol check the credit sequentially. The unique constraint remains the final backstop for other write paths or race conditions. If inserting the credit actually hits a conflict, roll back the whole transaction and retry in a new transaction to read the committed credit. Do not continue crediting points after a unique error and do not ack based on a receipt that was just rolled back.

### 8.3. Multiple instances and locking errors

All instances must share the same inbox space and business constraints. Two independent inbox stores for the same function writing into one balance source do not create a shared deduplication guarantee.

Maintain a consistent lock ordering, such as order state before account; for batches covering multiple orders or accounts, sort locks by convention. Deadlocks and serialization failures require rolling back and retrying the whole transaction with bounded counts and appropriate backoff. Do not create an infinite retry loop where a bad message holds resources forever.

## 9. Effects outside the DB require a separate boundary

Suppose after crediting points, the service also sends a notification. Sending directly inside the transaction creates a scenario where the notification is delivered while the DB rolls back; sending after commit without a durable record can lose the notification if the process crashes.

An outbox can hold the send intent in the same transaction as the credit:

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Database
    participant R as Outbox relay
    participant N as Notification service
    B->>C: OrderPaid
    C->>D: BEGIN + inbox + credit + balance + outbox
    D-->>C: COMMIT succeeded
    C-->>B: ACK
    R->>D: Read committed outbox
    R->>N: Send with stable effect key
    N-->>R: Result
```

The outbox table is an extension when effects outside the DB are needed, not one of the four minimal tables in the earlier section. The notification effect key should be derived from the created credit, such as `credit_id` plus notification type. Do not use a new `eventId` to generate a new notification for an old credit.

The relay can send duplicates if it sent successfully but failed to record the result. The receiver needs a corresponding idempotency mechanism if the requirement is to create only one logical notification. For external services that do not support idempotency, state the limitation explicitly and design reconciliation; an outbox does not magically turn every network call into exactly-once.

The same principle applies to refunds, issuing vouchers, or calling partner APIs. The consumer inbox only protects the effects included within its own transaction; it does not automatically cover another system.

## 10. Intentional replay: DLQ, backfill, and receipt retention

### 10.1. Reprocessing messages from DLQ

Fixing configuration or deploying a patch does not turn an old event into a new business transaction. Replay tools must preserve the original event identity and still go through the same path of authentication, fingerprint checks, inbox, and credit checks.

Operators must have permission on the right source and tenant, with a recorded reason and replay scope. A `force=true` flag bypassing all duplicate checks will break invariants. When an old outcome genuinely needs changing, use an approved adjustment workflow instead of deleting receipts and replaying in bulk.

Messages with invalid schemas or identity conflicts must have a durable error-handling path along with retry limits. Blindly acking them destroys investigation capability; infinite retries create a poison-message loop. Quarantine policies must define who can view, fix, replay, and what conditions permit proceeding.

### 10.2. Rebuilding projections does not mean re-issuing rewards

A backfill may need to re-read all events to build reporting views. Use a separate data target or business consumer for reconstruction, with clearly bounded side effects. A reporting consumer must not simultaneously trigger point-crediting, voucher issuance, or real notifications.

If changing the scope is necessary for reconstruction, the new scope is only appropriate for an intentionally isolated target and purpose. Renaming `consumer_scope` on a consumer that credits into the same balance is not a safe way to replay history. The credit constraint helps block duplicates in this model, but should not be used to justify an uncontrolled replay process.

### 10.3. Receipt expiration does not erase business history

Inbox retention must consider broker message retention, potential DLQ replay windows, backups, and backfill needs. An arbitrary TTL shorter than the allowed replay window reopens the door for old events.

In this example, if the inbox has been pruned while the credit and business unique constraint still exist, an old `OrderPaid` still will not credit extra points. If credits or business deduplication markers are also deleted while old events are still accepted, the no-duplicate guarantee can be lost.

Archiving or deleting historical data requires a design that preserves evidence of already-applied effects—such as durable business markers aligned with data retention policy, or a historical cutoff boundary past which the system strictly refuses reprocessing. You cannot both delete all deduplication traces and promise to accept unlimited replays without re-creating effects.

Timestamps and freshness windows can add protection for live channels. Valid backfill events can be very old, so they require a separately authorized and scoped mode; do not turn off all replay protection just to bypass time limits.

## 11. Java adapter sketch: separating business decision from ack

The following Java snippet illustrates coordination boundaries, not a complete implementation for a specific broker library. `applyInLocalTransaction` returns a success outcome only after the transaction has committed or after verifying an already-committed duplicate receipt.

```java
public void onMessage(BrokerMessage message) {
    VerifiedEvent event = verifier.authenticateAndValidate(message);
    ProcessingResult result = handler.applyInLocalTransaction(event);

    switch (result) {
        case APPLIED, EVENT_DUPLICATE, BUSINESS_DUPLICATE,
             IGNORED_STALE, NO_REWARD -> message.ack();

        case RETRY_LATER -> message.retryAccordingToPolicy();

        case QUARANTINE_REQUIRED -> {
            quarantine.storeDurably(message);
            message.ack();
        }
    }
}
```

The types in the snippet are illustrative interfaces. A real adapter must also classify authentication errors, DB errors, and other exceptions to decide between retry and quarantine; if storing in quarantine fails, it must not ack. Do not put `ack()` inside a `finally` block, because that block runs even when the transaction fails.

Also verify whether the library and runtime configuration auto-ack before the handler finishes. Java method boundaries do not prove commit boundaries, especially when transactions are managed via interceptors or asynchronous mechanisms. The rule to uphold is **durable DB outcome first, ack second**.

For offset-based APIs, map the same principle to offset commits and processing order. Committing an offset covering a message without a durable result can drop that message after a restart.

## 12. Testing replay with controlled data and fault injection

### 12.1. Test matrix

| Scenario | Input or fault point | Outcome to verify |
| --- | --- | --- |
| Sequential replay | Send the same valid event three times | One inbox receipt, one credit, exact +100 points |
| Concurrent replay | Two instances receive the same event | Only one effect committed; the other enters duplicate path or valid retry |
| New ID, old business effect | Two `eventId`s for the same order and payment transaction | May have two receipts, but only one credit and +100 points |
| Old ID, different payload | Same event identity but changed order or payment ID | Fingerprint conflict, no additional credit, error-handling evidence |
| Pre-commit failure | Inject fault after inbox or credit insert | No receipt, credit, or balance change remains from rolled-back transaction |
| Post-commit, pre-ack failure | DB commits then crash consumer | Redelivery does not credit twice; committed receipt is still recognized |
| Unknown commit outcome | Connection lost at commit boundary | Subsequent attempt converges to one credit, not guessing outcome from network error |
| Lagging projection | Local version lower than event | Completion receipt not committed yet; processed once data catches up |
| Out-of-order events | State `REFUNDED` version 9 before `OrderPaid` version 7 | Does not revert order to `PAID`, no new reward |
| Wrong tenant or source | Source lacks permission to emit for the order's tenant | No effect recorded even if body matches schema |
| Wrong recipient account | Message supplies an account different from the order's | Does not use account arbitrarily requested by message |
| Two orders on same account | Two independent events, 100 points each | Two credits, total +200, no lost balance update |
| Balance limit exceeded | Addition violates allowed condition | Roll back both inbox and credit; proper error classification |
| Inbox pruned per retention | Credit remains, replay old event | No extra credit created, no balance increase |
| Replay from DLQ | Resubmit same message after deployment fix | Still goes through full deduplication gates |
| External DB effect redelivered | Relay resends same outbox effect key | Receiver result matches published idempotency guarantee |

The "new ID, old business effect" case uses an authorized producer to simulate a buggy producer retry or improper replay operation. Do not assume an external party can arbitrarily alter `eventId` while still passing proper authentication and signatures.

### 12.2. Forcing the race in the right place

For concurrent replay tests, use two DB connections and two independent handlers. A barrier placed right before the inbox insert forces both to contend for the event identity. Do not use a connection pool of size 1 and conclude the handler is safe when the entire test was serialized.

```text
prepare account balance = 0 and order eligible for 100 points
commit preparation data

worker A: authenticate event, wait at barrier
worker B: authenticate same event, wait at barrier
release barrier
wait for both workers to complete per retry policy

read committed data from authoritative source
assert inbox receipt count for event identity = 1
assert credit count for order = 1
assert balance = 100
```

Also run a test with two different IDs for the same order. That test verifies the business gate rather than only the inbox. Assertions must verify recipient account, tenant, points, and payment ID as well; counting one credit row is insufficient if that single row was written to the wrong object.

### 12.3. Simulating crashes and lost acks

Place a fault-injection point after the transaction returns success but before ack, then let the message be redelivered. The expected result is that the balance does not increase further, not "no exception observed".

For pre-commit faults, wait for the DB to confirm the transaction rolled back before inspecting. A disconnected process may still hold the transaction while the engine cleans up; reading too early or checking only application memory does not prove data was rolled back.

Do not use sleep timers as the sole mechanism to trigger races. Use barriers, latches, fault-injection points, and controlled timeouts. Test mechanisms may create fault conditions, but must not expose a flag in production clients to bypass the inbox or unique constraints.

### 12.4. Arithmetic invariants of the fixture

For an account starting at balance 0, with only the reward-crediting flow in scope and no other operations:

```text
balance = sum of points of order_reward_credit belonging to the account
each (tenant_id, order_id) has at most one credit
duplicate receipts do not change the sum of points
```

In a system that has point redemptions or reward reversals, reconcile across the entire corresponding ledger of effects. Do not apply a credit-only summation formula to a balance that already includes point-deduction operations.

## 13. Observing and investigating replay events

A processing record should be able to link `consumer_scope`, authenticated source, tenant, `eventId`, order ID, payment ID, credit ID, fingerprint, business outcome, and correlation ID. Do not log signing secrets, access tokens, or sensitive payment data.

Outcomes should be distinguished:

- **Normal event duplicate:** same identity and same fingerprint; often appears around retries or ack failures.
- **Business duplicate:** different ID but reward already exists; inspect producer or replay tooling.
- **Identity conflict:** same ID but different content; investigate, do not mix with normal duplicates.
- **Stale event:** newer state has already removed permission to apply the effect.
- **Insufficient data:** projection has not caught up; monitor lag and wait times.
- **Processing error:** deadlocks, connection errors, limit violations, or data violations needing distinct policies.

Track rates by category, message age, retry counts, quarantine volume, projection lag, and operator-initiated replays. A spike in duplicates after a restart may be expected infrastructure behavior; a spike in fingerprint conflicts or one order sent under thousands of IDs requires different investigation.

Reconciling the ledger and balances must use a consistent snapshot to avoid reading two sides at different commit times. When discrepancies appear, preserve evidence and fix via controlled business workflows. Deleting the inbox and replaying everything is not the default fix for an incorrect balance.

## 14. Checklist for event replay scenarios

- [ ] Defined which logical events and business effects may occur only once.
- [ ] Source, event type, tenant, and target object are authenticated and authorized within the proper scope.
- [ ] `eventId` is stable and `consumer_scope` does not change per instance or deployment.
- [ ] Same identity with different payload is detected via fingerprint under clear rules.
- [ ] Inbox has a unique constraint; business effect also has a unique key independent of the envelope.
- [ ] Receipt, credit, balance, and required outbox commit together or roll back together.
- [ ] Ack occurs only after a durable result or durable error handoff.
- [ ] Unique errors are matched to the exact constraint; retries always use a new transaction when needed.
- [ ] Stale events and lagging projections have distinct handling.
- [ ] DLQ replay, backfill, retention, and scope changes are purposefully designed.
- [ ] Tests cover concurrency, lost ack, unknown commit outcomes, and new IDs for the same business effect.
- [ ] Effects in external services have their own idempotency guarantees and reconciliation mechanisms.

Under the conditions of this model, multiple deliveries of an event will converge to a single local reward effect. That guarantee comes from business identity, data constraints, and transactions, maintained across replays, state changes, and processing failures.
