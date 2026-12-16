# Distinguishing Consistent State from Exactly-Once External Effects

In **dataflow programming**, an event can traverse multiple operators, update state, emit outputs, and trigger actions in external systems. When processes crash, networks time out, or messages redeliver, pipelines must recover without corrupting state or repeating unintended business actions.

A consistent checkpoint can restore operator state alongside source read positions. However, it **does not automatically guarantee an external side effect happens only once**. For example, a pipeline can recover state accurately yet still send two emails, trigger two payment charges, or call an API twice if the side effect succeeded before the process crashed and went unrecorded.

This lesson distinguishes two guarantee scopes:

- **Exactly-once state processing:** after recovery, internal state matches applying each logical input once within the defined checkpoint/transaction boundary.
- **Exactly-once external effect:** the target system observes a single business effect per logical operation, even across request retries, lost responses, or consumer restarts.

Achieving an exactly-once external effect requires an end-to-end protocol such as idempotency keys, inbox/deduplication, transactional sinks, two-phase commit, or equivalent support on the target system. Always clarify each mechanism's scope and limits; an "exactly-once" promise is meaningless unless it specifies whether it covers state, output, or external side effects.

## 1. Two distinct guarantees

Suppose a pipeline reads order events, updates total revenue, and calls a payment service:

```mermaid
flowchart LR
    S["Order event source"] --> P["Stream processor"]
    P --> ST["Operator state"]
    P --> O["Output / checkpoint"]
    P --> X["Payment API"]
    X --> E["External payment effect"]
```

Checkpoints can record:

- Current operator state.
- Offsets or positions consumed from sources.
- Metadata needed to restore a consistent execution snapshot.

Yet an HTTP request to a Payment API executes inside another system. If the payment service recorded the transaction while its response vanished, the processor's checkpoint cannot know by itself whether the payment happened.

| Scope | Guarantee needed | Common mechanisms |
| --- | --- | --- |
| Operator state | State recovers consistently with processed inputs | Checkpoints, state snapshots, source offsets |
| Stream output | Outputs are neither dropped nor duplicated per chosen semantics | Transactional sinks, producer transactions, idempotent outputs |
| Database effect | A business change persists once per logical operation | DB transactions, unique constraints, inboxes |
| HTTP/API effect | Retries produce no additional business impact | Idempotency keys and provider-side deduplication |
| Multi-service | Workflow reaches final state or compensates cleanly | Outbox/inbox, sagas, idempotent commands |

**Exactly-once must always specify its boundary.** Exactly-once inside a state backend does not imply exactly-once in an external database, another broker, an email provider, or a payment gateway.

## 2. At-most-once, at-least-once, and exactly-once

Three terms describe how many times a logical operation may execute or be observed:

| Semantics | Behavior | Trade-off |
| --- | --- | --- |
| At-most-once | Executes at most once; may execute zero times | Prevents repeats at risk of dropping effects |
| At-least-once | Retries until confirmed per policy; may execute multiple times | Reduces loss risk but requires duplicate handling |
| Exactly-once effect | Target system observes one business effect per logical operation | Requires coordinating identity, deduplication, and commits |

### 2.1. At-most-once

A consumer may commit offsets or mark an event processed before invoking the side effect:

```text
mark event consumed
call external API
```

If the process crashes after step 1 and before the API call, the event is never reprocessed and the side effect is lost. This avoids retries while sacrificing completion guarantees.

### 2.2. At-least-once

A consumer calls the API first and ACKs/commits offsets only after receiving confirmation:

```text
call external API
receive success
commit offset / ACK
```

If the API completed the side effect while the response dropped or the process crashed pre-commit, the event redelivers and the API may be called again. At-least-once is usually the safe default when silent work loss is unacceptable, paired with idempotency or deduplication to prevent duplicate impacts.

### 2.3. Exactly-once effect

Exactly-once effect does not mean a request travels across the network only once. A request may be sent multiple times; the target system must recognize retries as representing one logical operation and apply its effect once.

Example:

```text
Request 1: idempotencyKey = capture:order-42:v1
  -> provider commits payment
  -> response lost

Request 2: idempotencyKey = capture:order-42:v1
  -> provider returns original result
  -> no second charge
```

What is guaranteed is **one business effect**, not one network transmission.

## 3. Why aren't checkpoints enough for side effects?

Consider a consumer reading event E1, calling an external API, and then checkpointing state and offset. Two naive orders both leave failure windows.

### 3.1. Side effect first, checkpoint second

```mermaid
sequenceDiagram
    participant C as Consumer
    participant X as External API
    participant K as Checkpoint store
    C->>X: Execute effect for E1
    X-->>C: Success
    Note over C: Process crashes here
    C->>K: Checkpoint E1 as processed
    Note over C,K: Step is never reached
    C->>C: Restore previous checkpoint
    C->>X: Execute effect for E1 again
```

The API executed the effect, yet the checkpoint never recorded E1. On recovery, the consumer re-reads E1 and may trigger the effect a second time.

### 3.2. Checkpoint first, side effect second

```mermaid
sequenceDiagram
    participant C as Consumer
    participant K as Checkpoint store
    participant X as External API
    C->>K: Commit E1 as processed
    Note over C: Process crashes here
    C->>X: Execute effect for E1
    Note over C,X: Step is never reached
    C->>C: Restore checkpoint after E1
    Note over C: E1 is not replayed
```

The checkpoint moved past E1 before calling the API. On recovery, the consumer skips E1 and the side effect is lost.

### 3.3. Nature of the failure gap

When checkpoint stores and external systems do not share an atomic commit protocol, no simple sequential ordering eliminates both windows. Consumers cannot deduce exact external state solely from process liveness or missing responses.

Specifically, a timeout is an **unknown outcome**: the request may never have reached the server, may still be running, may have committed with a lost response, or may have been rejected. Retrying with a fresh operation identity risks creating a second effect.

## 4. Exactly-once state processing in stream processors

A stream processor can use checkpoints to save state and consumed source positions in a consistent snapshot. On crash, the runtime restores the snapshot and replays post-cut inputs.

A consistent checkpoint coordinates:

- Source positions/offsets.
- Relevant operator states.
- Checkpoint metadata and required channels per runtime model.
- Output commits when sinks participate in the exactly-once protocol.

Example:

```text
Checkpoint 10:
  source offset = 500
  customer-A total = 1200
  customer-B total = 800

Process crashes while reading offset 501..520

Restore checkpoint 10:
  restore state at offset 500
  replay events 501..520
  continue from the recovered position
```

Post-replay state matches applying events 501 through 520 once onto checkpoint 10's state, provided operator logic is deterministic or sources of nondeterminism are controlled per runtime semantics.

### 4.1. Consistent cuts and checkpoint barriers

In runtimes using checkpoint barriers, barriers traverse the dataflow graph to mark a snapshot boundary. For multi-input operators, the runtime ensures state never mixes pre-barrier data from one input with post-barrier data from another inconsistently.

Checkpoints are not simply serializing a few variables. They are coordinated snapshots pairing operator state with source progress.

### 4.2. What checkpoints can and cannot prove

Checkpoints prove state and offsets inside the runtime were persisted per protocol. They cannot prove:

- Whether an HTTP request ran on a remote server.
- Whether an email reached a provider or mailbox.
- Whether a payment was captured.
- Whether a file persisted durably to another filesystem.
- Whether a message was handled by an independent consumer.

For external systems, add transactions or idempotency at those exact boundaries.

## 5. Broker exactly-once outputs do not cover arbitrary side effects

Some streaming platforms support transactions coordinating input reads, output writes, and offset commits. Within that broker/platform boundary, outputs achieve exactly-once semantics when using proper producer transactions and consumer isolation.

A transaction might:

1. Read records from an input topic.
2. Update internal state.
3. Write output records to another topic.
4. Commit output records and source offsets inside the same broker transaction.

If the transaction aborts, outputs remain uncommitted and inputs can reprocess.

However, calling an HTTP payment API, sending an email, or writing to an external non-participating database mid-flight cannot be rolled back by the broker transaction. Exactly-once extends strictly to resources participating in the protocol.

Likewise, a framework with checkpointing and an exactly-once state backend still needs sink connectors supporting transactional commits or idempotent writes to guard external outputs.

## 6. Idempotency: the foundation for safe retries

An operation is **idempotent** if running it multiple times with the same logical input yields the same final state as running it once:

\[
f(f(x))=f(x)
\]

Examples:

- Setting order status to `PAID` can be idempotent if updated by version without triggering extra side effects each time.
- Incrementing a balance by 100,000 VND is not idempotent if repeated.
- Creating a new payment capture is usually non-idempotent if each request creates a separate transaction.
- Overwriting a file with identical bytes can be idempotent in contents, though not necessarily in audit events or timestamps.

### 6.1. Idempotency key

An idempotency key identifies a logical operation, such as:

```text
capture:order-42:v1
send-invoice:invoice-900:v1
reserve-stock:order-42:sku-7:v1
```

On retry, every attempt of the same operation must reuse the same key. Generating a new key per retry makes the provider treat attempts as distinct operations.

Keys should be:

- Stable across process restarts and retries.
- Derived from meaningful business operation IDs or event identities.
- Inclusive of operation type and version when one entity permits multiple valid operations.
- Free of secrets or sensitive data.
- Retained in dedup storage across the entire retry/replay window.

Avoid using just an order ID if one order supports multiple valid captures. Identify specific operations like capture sequence or business payment attempt.

### 6.2. Same key, different payload

Providers must detect when an existing idempotency key arrives with a different payload. If `capture:order-42:v1` initially meant 100,000 VND, a retry carrying the same key with 120,000 VND must never be silently treated as identical.

Typical stored fields:

```text
idempotencyKey
requestHash
status
result/reference
createdAt
expiresAt
```

If the key exists:

- Same request hash and completed: return stored outcome.
- Same request hash and in progress: return in-progress status or let caller poll.
- Different request hash: reject with conflict.

## 7. Deduplication and the inbox pattern

When an application owns the target database, an inbox/deduplication table handles deduplication. The consumer processes each message inside a single database transaction:

1. Insert event ID into inbox under a unique constraint.
2. If the event ID already exists, recognize the duplicate and skip reapplying.
3. If the insert succeeds, update business state.
4. Commit both inbox row and business update in the same transaction.

Pseudocode:

```text
BEGIN;

inserted = INSERT INTO processed_messages(event_id, processed_at)
           VALUES ('evt-1001', CURRENT_TIMESTAMP)
           ON CONFLICT (event_id) DO NOTHING;

IF inserted == 1:
    UPDATE account_balance
    SET balance = balance + 10000
    WHERE account_id = 'account-42';

COMMIT;
```

In real code, check the inserted row count before executing `UPDATE`; the pseudocode illustrates the transaction boundary rather than portable SQL across all engines.

The database itself must enforce uniqueness rather than checking with `SELECT` followed by `INSERT` in application code, where two concurrent consumers can both read "not found" and proceed together.

### 7.1. Inbox alone does not cover HTTP side effects

If a transaction writes the inbox and then calls an HTTP API afterward, failure windows remain:

- Commit inbox first, crash before HTTP call: event is marked processed yet the side effect never occurred.
- Call HTTP first, crash before committing inbox: retry can call the API again.

An inbox yields exactly-once effects only when business updates share the same transaction as the inbox, or when external providers implement their own idempotency/dedup protocol.

## 8. Transactional outbox: guaranteeing requests are not lost

Outbox solves a complementary problem: committing database changes and recording outbound messages atomically in one transaction.

For instance, when confirming an order, an application updates the order and requests an invoice email:

1. Open database transaction.
2. Update order state.
3. Insert outbox event.
4. Commit both together.
5. Publisher reads outbox and sends messages to the broker.
6. Publisher marks events sent or saves progress checkpoints.

```mermaid
flowchart TD
    A["Application transaction"] --> O["Update order"]
    A --> B["Insert outbox row"]
    O --> C["Database commit"]
    B --> C
    C --> P["Outbox publisher"]
    P --> Q["Message broker"]
    Q --> W["Downstream consumer"]
    W --> I["Inbox / dedup"]
    I --> E["External provider"]
```

If the process crashes after database commit and before publishing, the outbox row remains durable and the publisher sends it after restart.

### 8.1. Outbox typically delivers at-least-once

A publisher can publish a message and crash before marking the outbox row sent. On restart, it republishes the same event. Therefore consumers still need idempotency or an inbox.

Outbox guarantees business mutations and intent-to-publish commit together; it does not guarantee single consumer delivery or single external side effects by itself.

### 8.2. Combining inbox and outbox

A consumer can:

- Use an inbox to deduplicate incoming messages within its database transaction.
- Update local business state.
- Write an outbox command for external effects inside the same transaction.

A relay delivers commands at-least-once. The target system applies its own idempotency keys or inbox to stop duplicate effects. This forms an end-to-end protocol chain where every boundary owns explicit identities and state.

## 9. Transactions and two-phase commit

When multiple resources support a distributed transaction protocol, a coordinator can orchestrate commits:

### Phase 1: Prepare

- Coordinator asks participants to prepare to commit.
- Each participant persists required state and replies YES/NO.
- Prepared participants must retain the ability to complete the decision per protocol.

### Phase 2: Commit or abort

- If all participants reply YES, the coordinator sends COMMIT.
- If any replies NO or fails conditions, the coordinator sends ABORT.

2PC can coordinate state/checkpoints and transactional sinks when every participant supports the protocol. It cannot pull an arbitrary HTTP API into a transaction unless that API supports prepare/commit or an equivalent protocol.

Trade-offs:

- Participants may hold locks/resources while awaiting decisions.
- Coordinator or network failures can leave transactions in doubt.
- Recovery requires decision logs and participant recovery protocols.
- Latency and complexity exceed single-database transactions.

Across independent services, sagas are usually more practical than 2PC, though sagas are sequences of actions and compensations rather than a global ACID transaction.

## 10. Sagas and compensation are not exactly-once rollbacks

An order workflow might perform:

1. Reserve inventory.
2. Capture payment.
3. Create shipment.
4. Mark order completed.

If shipment creation fails after payment capture, a saga runs compensations such as refunding payment and releasing inventory.

Compensation is a new business action—it does not erase the historical fact that payment was captured. Compensations can fail, require retries, and may not perfectly undo every original impact.

| Mechanism | Guarantee |
| --- | --- |
| Idempotency | Repeating the same logical operation creates no extra effect |
| Transaction | Changes within the transaction boundary commit or abort atomically |
| Outbox/inbox | Preserves intent/events across database boundaries and supports dedup |
| Saga compensation | Restores business state toward valid goals after workflow failures |
| Exactly-once external effect | Target observes one effect per operation identity |

Never label a saga "exactly-once." Sagas execute multiple forward steps, retries, and compensations; what matters is making every step idempotent, observable, and governed by clear failure policies.

## 11. Timeouts and unknown outcomes

A timeout never proves a side effect failed. Example:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Payment provider
    C->>P: POST /capture (key K)
    P->>P: Commit capture
    Note over P: Response delayed/lost
    C--xP: Timeout
    Note over C: Outcome is unknown
    C->>P: Retry POST /capture (same key K)
    P-->>C: Return original capture result
```

When outcomes are unknown:

1. Never generate a new operation ID for retries.
2. Retry with the exact same idempotency key if supported by the provider.
3. Or query operation status by key/reference.
4. If the provider supports neither idempotency nor status lookups, reconcile before resending.
5. Record state as `UNKNOWN` rather than labeling it `FAILED` without evidence.

Retrying with a fresh key risks triggering a second payment capture while the first already succeeded.

## 12. External providers lacking idempotency support

Not every API supports idempotency keys. Against such providers, consumers cannot prove exactly-once effects merely by recording event IDs in their own database, because a crash window remains between the API call and committing the dedup row.

Options:

- Check whether the provider supports client references, unique merchant references, or status lookups.
- Pass unique business operation IDs enforced by the provider against duplicates.
- Route commands through an owned adapter/gateway maintaining dedup and reconciliation.
- Accept at-most-once (risking missed effects) or at-least-once (risking duplicates) per business tolerance.
- Run automated or manual reconciliation on ambiguous outcomes.

Never claim exactly-once if a provider lacks idempotency primitives, unique references, or transaction protocols and your system cannot verify outcomes.

## 13. Java example: retrying with an idempotency key

This Java 17 example models a payment provider with idempotency keys. The provider persists keys and receipts inside the same `synchronized` operation; receiving the same key and identical payload returns the original receipt without creating a second charge. Reusing the key with a different payload is rejected.

In the demo, the first call creates a charge while the client simulates losing the response. The retry reuses the same key, receives the original receipt, and total charges stay at one.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class IdempotentExternalEffectDemo {
    record PaymentCommand(
            String orderId,
            long amountCents,
            String currency
    ) {}

    record PaymentReceipt(
            String paymentId,
            String idempotencyKey,
            String orderId,
            long amountCents,
            String currency
    ) {}

    static final class ResponseLostException extends RuntimeException {
        ResponseLostException() {
            super("simulated response timeout");
        }
    }

    static final class IdempotentPaymentProvider {
        private final Map<String, PaymentReceipt> results =
                new HashMap<>();
        private long nextPaymentId = 1;

        synchronized PaymentReceipt capture(
                String idempotencyKey,
                PaymentCommand command) {
            Objects.requireNonNull(idempotencyKey);
            Objects.requireNonNull(command);

            PaymentReceipt previous = results.get(idempotencyKey);
            if (previous != null) {
                boolean sameRequest =
                        previous.orderId().equals(command.orderId())
                        && previous.amountCents() == command.amountCents()
                        && previous.currency().equals(command.currency());
                if (!sameRequest) {
                    throw new IllegalStateException(
                            "idempotency key reused with different payload");
                }
                return previous;
            }

            // In this demo, storing the receipt and recording the charge are one operation.
            PaymentReceipt receipt = new PaymentReceipt(
                    "pay-" + nextPaymentId++,
                    idempotencyKey,
                    command.orderId(),
                    command.amountCents(),
                    command.currency());
            results.put(idempotencyKey, receipt);
            return receipt;
        }

        synchronized int chargeCount() {
            return results.size();
        }
    }

    public static void main(String[] args) {
        IdempotentPaymentProvider provider =
                new IdempotentPaymentProvider();
        PaymentCommand command =
                new PaymentCommand("order-42", 12_500, "VND");

        // Key binds to the logical capture operation, not to an attempt.
        String key = "capture:order-42:v1";

        try {
            provider.capture(key, command);
            // Provider committed, yet response vanished before client
            // recorded the receipt or checkpoint.
            throw new ResponseLostException();
        } catch (ResponseLostException timeout) {
            System.out.println("firstAttempt=UNKNOWN");
        }

        // Retry uses the identical key and payload.
        PaymentReceipt retryResult = provider.capture(key, command);
        System.out.println("retryPaymentId=" + retryResult.paymentId());
        System.out.println("chargeCount=" + provider.chargeCount());
    }
}
```

Save as `IdempotentExternalEffectDemo.java`, compile, and run on JDK 17+:

```text
javac IdempotentExternalEffectDemo.java
java IdempotentExternalEffectDemo
```

Output:

```text
firstAttempt=UNKNOWN
retryPaymentId=pay-1
chargeCount=1
```

### Example analysis

- The idempotency key identifies capture version 1 of `order-42`; retries never mint new keys.
- The provider checks the key before charging again.
- Matching key and payload return the existing receipt.
- Matching key with differing amount or currency is rejected to prevent merging distinct operations.
- A response timeout does not cause the client to assume payment failed.

This models a provider with an atomic in-JVM idempotency store. In production, the provider itself must atomically coordinate persisting idempotency records with executing payments. If a provider writes keys only after calling an upstream processor without transactions or dedup protocols, that provider still suffers the same failure gap.

## 14. Java example: inbox and business update in the same database transaction

When side effects live inside the consumer's own database, pair a unique inbox key with the business update inside one transaction:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);

CREATE TABLE account_balance (
    account_id VARCHAR(100) PRIMARY KEY,
    balance_cents BIGINT NOT NULL
);
```

JDBC pseudocode:

```java
connection.setAutoCommit(false);
try {
    int inserted = insertProcessedEventIfAbsent(
            connection, event.eventId());

    if (inserted == 1) {
        updateBalance(
                connection,
                event.accountId(),
                event.deltaCents());
    }

    connection.commit();
} catch (Exception error) {
    connection.rollback();
    throw error;
}
```

`insertProcessedEventIfAbsent` must rely on the database primary key/unique constraint and return 1 only when a fresh row inserts. If the event already exists, the business update does not run again.

Here, dedup record and balance update share one database transaction: crashes before commit roll back both; crashes after commit encounter duplicates blocked by the existing event ID. This achieves an exactly-once effect within that database transaction and uniqueness contract.

If an HTTP API call also follows the balance update, that call sits outside the transaction and needs its own idempotency or outbox handling.

## 15. Choosing mechanisms by side effect type

| Side effect | Preferred mechanism | What to verify |
| --- | --- | --- |
| Row write in same database | Transaction + unique inbox key | Inbox and business write share one transaction |
| Event publish after DB update | Transactional outbox | Publisher is at-least-once; consumer deduplicates |
| Output to transactional broker | Broker transaction + source offsets | Covers only resources inside the transaction |
| Payment API call | Provider idempotency key + status lookup | Key retention, payload conflicts, retry behavior |
| Email send | Provider idempotency/client ref or notification dedup | Does provider dedup before actually sending? |
| File write | Deterministic object key + conditional/versioned write | Rename/replace and durability semantics |
| Multi-service orchestration | Saga with idempotent steps and compensations | Compensations can fail; not true rollback |
| System lacking dedup support | Reconciliation and unique business references if any | Cannot claim exactly-once |

## 16. Retention of deduplication records

Idempotency records work only while still retained when retries happen. If a provider expires keys after 24 hours while consumers replay after 7 days, late replays trigger fresh side effects.

Size retention against:

- Maximum consumer retry window.
- Maximum duration messages wait in brokers/DLQs.
- Replay/backfill horizons.
- Business reconciliation windows.
- Regulatory/audit requirements.

If retaining full records indefinitely is impractical, keep lightweight tombstones/versions or business operation ledgers longer than detailed payloads. Never let an old operation ID look "new" simply because dedup records were purged.

## 17. Ordering and concurrent duplicates

Idempotency keys block repeating the same operation, yet they do not sort different operations.

Example:

```text
Account version 8: set status = ACTIVE
Account version 9: set status = SUSPENDED
```

If version 9 arrives before version 8, the consumer must not let the stale event overwrite newer state. Enforce monotonic sequences/versions with conditional updates:

```sql
UPDATE account
SET status = :new_status,
    version = :new_version
WHERE account_id = :id
  AND version < :new_version;
```

Two consumers may also receive the same duplicate event simultaneously. Running `SELECT` then `INSERT` is unsafe; unique constraints and transactions must ensure only one consumer applies the business update.

On external providers, idempotency keys must be handled atomically. When two requests with the same key arrive concurrently, the provider must serialize or use unique constraints so only one creates the side effect.

## 18. Exactly-once and nondeterministic operations

Even when each input applies once to state, outputs can vary across runs if operators depend on:

- System wall-clock reads during execution.
- Unsaved or unseeded random generators.
- Mutable external API responses.
- Unsnapshotted mutable lookup tables.
- Unspecified parallel execution ordering.

When outcomes must be reproducible, embed nondeterministic inputs inside events/state or use recoverable versions/snapshots. Checkpoints restore internal state; they do not automatically make external lookups deterministic.

## 19. Observing and reconciling exactly-once

Metrics to monitor:

| Metric | Meaning |
| --- | --- |
| `source_replay_total` | Events replayed after recovery |
| `duplicate_event_total` | Deduplicated events |
| `idempotency_hit_total` | Requests served cached outcomes by key |
| `idempotency_conflict_total` | Same key with differing payload |
| `external_effect_unknown_total` | Operations with ambiguous outcomes |
| `external_effect_retry_total` | External effect retry attempts |
| `outbox_backlog` | Pending outbox commands/events |
| `inbox_duplicate_total` | Previously processed messages detected |
| `checkpoint_restore_total` | Checkpoint restores |
| `reconciliation_mismatch_total` | Discrepancies between local state and providers |

Reconciliation compares:

- Internal logical operation IDs.
- Provider references/payment IDs.
- Amounts, currencies, and final statuses.
- Event versions and commit timestamps.

Never log secrets or sensitive payment details. Trace using controlled correlation IDs and operation IDs.

## 20. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Assuming checkpoints make HTTP effects exactly-once | External APIs repeat or get skipped | Provider idempotency or shared transactions |
| Committing offsets before side effects | Crashes lose side effects | At-least-once delivery plus idempotency |
| Side effect before commit, then retry with new key | Duplicate business impact | Keep operation keys stable across retries |
| Saving inbox only, then calling external API | Crash window between inbox commit and API call | Outbox + provider idempotency |
| Outbox without consumer deduplication | Relayed redeliveries repeat side effects | Consumer inbox or provider idempotency |
| Deduplicating via `SELECT` then `INSERT` | Concurrent consumers slip past check | Unique constraints and transactions |
| Reusing idempotency keys across different payloads | Returns wrong cached receipt or merges commands | Store request hashes and reject conflicts |
| Expiring dedup records too soon | Old replays re-trigger effects | Match retention to retry/replay horizons |
| Treating saga compensation as rollback | Original side effect still happened | Track compensations as distinct operations |
| Claiming exactly-once on APIs without dedup | No guard against provider duplicates | Reconcile or document weaker semantics |

## 21. Practice exercises

### Exercise 1 — Checkpoints and payments

A consumer calls a payment API successfully, then crashes before checkpointing its offset. On restart, the event replays. What can happen?

**Hint:** The API may capture a second charge if retried as a new operation. Reuse the exact same idempotency key so the provider returns the committed receipt.

### Exercise 2 — Checkpoint before side effect

A consumer commits its offset before sending an email, then crashes immediately after commit. Outcome?

**Hint:** The event will not replay while the email remains unsent; the side effect is lost. Use an outbox or protocol persisting send intent durably.

### Exercise 3 — Outbox

A publisher sends a message successfully then crashes before marking the outbox row sent. What happens on restart?

**Hint:** The message may resend. Consumers need inbox/deduplication or provider idempotency.

### Exercise 4 — Same key, different payload

The first request uses `capture:order-42:v1` for 100,000 VND. A retry uses the same key for 120,000 VND. What should the provider do?

**Hint:** Reject with conflict because the same key represents two distinct payloads; neither charge again nor return the old receipt as if identical.

### Exercise 5 — Inbox inside the same database

A consumer inserts the event ID into an inbox and updates a balance in one transaction, then crashes before commit. What happens on redelivery?

**Hint:** Both the inbox insert and balance update rolled back, so redelivery runs a fresh transaction. Had it crashed after commit, the unique constraint would block duplicates.

### Exercise 6 — Provider without idempotency

An email API has neither idempotency keys nor status lookups. The consumer times out unsure whether the email sent. Can you guarantee exactly-once?

**Hint:** You cannot prove it from the consumer side alone. You need provider/gateway dedup support or must accept at-most/at-least-once trade-offs with reconciliation.

## 22. Checklist for designing exactly-once effects

Before claiming a pipeline achieves exactly-once, verify:

1. Does exactly-once cover operator state, broker outputs, databases, or external providers?
2. How are source offsets and operator state checkpointed consistently?
3. Do side effects sit inside or outside the transaction?
4. Are there failure gaps between effect commits and checkpoints/ACKs?
5. Do logical operations keep stable IDs across retries and replays?
6. Do providers offer idempotency keys, unique references, or status lookups?
7. How are matching keys with different payloads handled?
8. How long are dedup records retained relative to retry/replay horizons?
9. Do inbox rows and business updates commit in the same database transaction?
10. Are outbox rows committed alongside business mutations?
11. Do consumers/providers handle duplicates and out-of-order events?
12. Are timeouts recorded as `UNKNOWN` and reconciled properly?
13. Are side effects compensable; do compensations carry their own retries/idempotency?
14. Are crashes tested across every boundary between calls, responses, commits, and ACKs?
15. Which metrics detect duplicates, unknown outcomes, and reconciliation mismatches?

## 23. Summary

**Consistent internal state** and **exactly-once external effects** are distinct guarantee scopes. Checkpoints restore operator state consistently with source positions; they do not automatically extend transactions across HTTP APIs, payment gateways, email providers, or separate databases.

At-least-once delivery provides a practical foundation to avoid losing work, at the cost of potential duplicates. Achieving exactly-once effects requires every retry of a logical operation to carry a stable identity, with targets deduplicating atomically or participating in shared transactions. Inboxes and outboxes bridge database/broker boundaries; 2PC applies only where all participants support the protocol; sagas rely on compensation rather than erasing historical side effects.

Define exact boundaries explicitly, model failure windows, place idempotency keys/inboxes/outboxes at the right boundaries, and reconcile uncertain outcomes. Pipelines can then recover consistent state without triggering unintended duplicate business actions.
