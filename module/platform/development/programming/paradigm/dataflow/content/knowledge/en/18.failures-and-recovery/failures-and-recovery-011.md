# Transactional Outputs, Idempotent Writes, and Deduplication

## 1. Why can an output be written multiple times?

In **Dataflow Programming**, an event flows through a graph of sources, stateful operators, and sinks. Upon successful processing, the system writes results to a database, message broker, object storage, or external service. When errors occur across processing and output boundaries, runtimes normally retry to prevent data loss.

Retries protect completion, yet they can introduce duplicate writes. Example:

1. Worker receives event `order-paid-17`.
2. Worker updates revenue in the database.
3. Database commits successfully.
4. Worker dies before acknowledging offsets or checkpoints.
5. After recovery, the source replays the event.
6. Worker updates revenue a second time.

If the update computes `total = total + amount`, revenue is counted twice. If the output targets a record with a stable key and an upsert sets the same value, retries are far safer.

**Transactional output**, **idempotent writes**, and **deduplication** are three related techniques with distinct responsibilities:

- Transactions ensure a group of mutations commit or roll back atomically within a supported boundary.
- Idempotency ensures re-executing the same operation adds no extra business impact.
- Deduplication detects an already-processed event/command so it is not applied a second time.

```mermaid
sequenceDiagram
    participant S as Source
    participant W as Dataflow worker
    participant DB as Sink database
    S->>W: Event E
    W->>DB: Update business state
    DB-->>W: Commit OK
    Note over W: Worker fails before checkpoint/ack
    S->>W: Replay event E
    W->>DB: Retry update
    Note over DB: Without idempotency, effect may be duplicated
```

The goal is not to assume networks or workers never fail. The goal is to design systems that still produce exact results when operations resend, responses vanish, or processes restart mid-flight.

## 2. Distinguishing delivery semantics

Three standard delivery levels:

| Semantics | Meaning | Risk |
| --- | --- | --- |
| **At-most-once** | Each event is tried at most once; failures can drop events. | Data loss possible. |
| **At-least-once** | System retries until confirmed; events may deliver repeatedly. | Duplicates possible. |
| **Exactly-once** | Outcome reflects once within a defined scope. | Requires coordinating transactions/state/source/sink; never automatic system-wide. |

At-least-once is typically chosen when preventing event loss matters most, handling duplicates via idempotency or deduplication. At-most-once suits non-critical telemetry when occasional dropped samples are acceptable.

### 2.1. Exactly-once must state its scope

A runtime can guarantee internal pipeline state updates once when recovering from checkpoints. That does not guarantee an external HTTP call, email, or payment command executes only once.

Always ask:

- Exactly-once for source offsets, operator state, or sink outputs?
- Do source and sink share a single transaction?
- Does the sink support transactions or idempotency?
- If a commit response is lost, can workers determine whether the commit succeeded?
- During long-delayed replays, are deduplication keys still retained?

Claiming an "exactly-once pipeline" without stating boundaries breeds misunderstanding. Specify precisely which components and failure cases are covered.

## 3. Failure windows across processing, commits, and acknowledgements

An event typically crosses these milestones:

```text
1. Read event from source
2. Apply operator/state update
3. Write output to sink
4. Commit sink transaction
5. Commit source offset/checkpoint
6. Acknowledge completion
```

Failures at each step create different outcomes:

| Failure timing | What happens on retry | Safeguard |
| --- | --- | --- |
| Before writing sink | Event reprocesses from scratch. | Retries are typically safe without prior side effects. |
| Mid-transaction, before commit | Transaction rolls back or connection closes. | Sink must verify uncommitted transactions or inspect outcomes. |
| After commit, before worker gets response | Commit may have succeeded while worker assumes failure. | Lookup by idempotency key or transaction ID. |
| After sink commit, before source offset commit | Event replays and sink receives it again. | Coordinated commits or idempotent/deduplicating sinks. |
| Source offset commits before sink commit | Event skipped on restart despite unpersisted output. | Never commit offsets early; coordinate in checkpoints/transactions. |
| After external side effect, before completion record | Side effect may resend. | API idempotency, outbox/inbox, or compensation. |

The hardest case is an **ambiguous outcome**: the worker issues commit and the network drops before returning the response. The worker cannot tell if the commit landed. Blind retries duplicate impacts; skipping retries drops impacts if the commit never occurred.

## 4. Transactional output and atomicity boundaries

Transactions group multiple operations into one indivisible unit:

- Every change commits; or
- Every change rolls back.

For example, a payment event might need to:

1. Mark the event processed.
2. Update order status.
3. Record a revenue ledger entry.
4. Enqueue a downstream notification.

When all mutations reside inside one database, wrap them in a single transaction. When they span independent systems, a regular database transaction cannot cover them all automatically.

### 4.1. Atomicity does not automatically cover source offsets

A database transaction commits business rows and inbox rows atomically. Source broker offsets typically live in another system. If the sink transaction commits and the worker dies before committing offsets, the event replays. Inbox/dedup catches that replay.

Some platforms support transactions combining outputs and offsets via unified checkpoint/transaction mechanisms. Runtimes then offer stronger guarantees, subject to connector semantics, timeouts, and constraints.

### 4.2. Transactional sinks

A transactional sink typically runs:

1. Open a transaction or mint a transaction ID.
2. Stream output records into the transaction.
3. When checkpoint/barrier succeeds, commit the transaction.
4. If the checkpoint fails, abort the transaction.

Transactions must tie to checkpoints or epochs so stale workers cannot commit after a new worker takes over. Sinks need fencing or strict transaction ownership.

### 4.3. Two-phase commit (2PC)

Two-phase commit coordinates multiple participants across two phases:

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Participant A
    participant B as Participant B
    C->>A: PREPARE
    C->>B: PREPARE
    A-->>C: READY
    B-->>C: READY
    C->>A: COMMIT
    C->>B: COMMIT
    Note over A,B: Both participants commit
```

If any participant cannot prepare, the coordinator instructs an abort. Once all report ready, the coordinator persists the commit decision and tells participants to finalize.

2PC carries operational costs and risks:

- Participants hold locks/resources while awaiting decisions.
- The coordinator becomes a critical recovery dependency.
- Long-lived transactions cause timeouts and limit throughput.
- Every participant must implement the protocol and transaction recovery.

Never hand-roll 2PC over ad-hoc API calls unless systems natively support durable prepare/commit semantics.

## 5. Idempotency: re-executing without multiplying effects

An operation `f` is idempotent if applying it repeatedly with identical input yields the same observable result as applying it once:

\[
f(f(x))=f(x)
\]

Examples:

- Setting `order.status = PAID` repeatedly leaves status `PAID`.
- Upserting a record by fixed primary key and identical payload produces the same final state.
- Setting `enabled = true` repeatedly does not increase activation counts.

Conversely:

- `balance = balance + 100` is non-idempotent.
- Generating a fresh invoice with a random ID per call is non-idempotent.
- Sending an email on every retry is non-idempotent.

### 5.1. Idempotent assignments vs. increments

| Operation | Idempotent? | Reason |
| --- | --- | --- |
| `SET status = 'PAID'` | Yes, for same entity/version and valid precondition. | Writes identical value. |
| `SET balance = 500` | State-idempotent as assignment, yet needs versions to avoid overwriting newer updates. | Same input sets same value. |
| `balance = balance + 100` | No. | Adds on every call. |
| `INSERT` with random ID | No. | Retries create new rows. |
| `UPSERT` with stable key | Potentially. | Same key updates same logical record. |
| `DELETE WHERE id = ?` | Usually state-idempotent. | Repeating delete leaves record absent. |

Even state-idempotent operations can trigger duplicate side effects such as database triggers, audit logs, or notifications. Inspect all observable effects, not merely final row columns.

### 5.2. Idempotency key

Clients or producers generate a stable key for one business intent. Every retry of that intent sends the exact same key.

Example:

```text
tenant = tenant-8
operation = capture-payment
idempotencyKey = payment-command-901

First request:
  key=payment-command-901, amount=250000

Retry after timeout:
  key=payment-command-901, amount=250000
```

The server caches outcomes keyed by that value. When the same key arrives again:

- If payloads match, return the cached outcome.
- If payloads differ, reject because the same idempotency key is being reused for two distinct intents.

Scope idempotency keys by tenant/client and operation type to avoid collisions. Never mint fresh keys per retry.

### 5.3. Event ID vs. command ID

An event ID identifies an emitted fact. A command ID identifies a requested action. They differ:

- One command may emit multiple events.
- One event may flow to multiple independent consumers.
- Each consumer needs its own deduplication because multiple consumers legitimately process the same event separately.

## 6. Deduplication and the inbox table

Deduplication catches events processed earlier. Consumers often maintain an inbox table:

```sql
CREATE TABLE processed_event (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

The primary key `(consumer_name, event_id)` ensures a given consumer records each event ID at most once. When an event arrives:

1. Attempt to insert the inbox row.
2. If insert succeeds, proceed with business updates.
3. If the key exists, compare `payload_hash`.
4. If hashes match, treat as duplicate and return processed status.
5. If hashes differ, raise conflict; never drop silently.

**Inbox inserts and business state updates must run inside the same transaction.** If the inbox commits first and the business update fails, later retries wrongly treat it as a duplicate and skip the unfinished update.

```mermaid
flowchart TB
    E["Receive event"] --> I["Insert inbox key"]
    I --> D{"Unique key inserted?"}
    D -->|"No"| H["Compare payload hash"]
    H -->|"Same"| ACK["Return duplicate result"]
    H -->|"Different"| C["Conflict / quarantine"]
    D -->|"Yes"| U["Update business state"]
    U --> O["Commit inbox + business update"]
    O --> ACK2["Acknowledge source"]
```

### 6.1. Deduplication must be atomic with business updates

Unsafe pattern:

```text
INSERT processed_event(event_id)  -- commit
UPDATE account SET balance = balance + 100
-- worker crashes before UPDATE commits

Retry sees processed_event already exists
Retry skips event
=> business update is lost
```

Safer pattern:

```text
BEGIN
  INSERT processed_event(event_id)
  UPDATE account SET balance = balance + 100
COMMIT

If either statement fails:
  ROLLBACK both
```

If the transaction rolls back, neither the inbox marker nor the update exists, so retries re-run cleanly. If it commits and the acknowledgement vanishes, retries see the inbox key and skip double-applying the update.

### 6.2. Payload hashes and conflicts

Never ignore duplicates solely by matching event ID. If the same event ID reappears with a different amount, account, or operation type, the producer may have reused an ID improperly or data mutated.

Store a hash of the canonicalized payload or critical business fields. Canonicalization must be deterministic so logically identical payloads hash identically regardless of field serialization order.

## 7. Transactional outbox for producers

A classic producer bug:

1. Update an order in the database.
2. Publish `OrderPaid` to a broker.

If the database commits and publishing fails, downstream misses the event. If publishing succeeds and the database rolls back, downstream sees an event that never committed.

**Transactional outbox** writes business state and an outbox row inside the same database transaction:

```mermaid
flowchart TB
    C["Business command"] --> T["Database transaction"]
    T --> B["Update business row"]
    T --> O["Insert outbox row"]
    B --> COM["Commit"]
    O --> COM
    COM --> R["Outbox relay"]
    R --> Q["Message broker"]
    Q --> CON["Consumer inbox + business transaction"]
```

An outbox table might look like:

```sql
CREATE TABLE outbox_event (
    event_id TEXT PRIMARY KEY,
    aggregate_id TEXT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMP NULL,
    UNIQUE (aggregate_id, aggregate_version)
);
```

A relay reads unpublished rows, sends them to the broker, and marks them published. If the relay dies after publishing and before updating `published_at`, it resends the event. Thus outbox guarantees zero lost events between business commits and emissions, while still operating at-least-once; consumers must maintain inboxes/idempotency.

### 7.1. Polling relays vs. CDC

- **Polling relay:** periodically queries unpublished rows, claims batches, and publishes. Needs locks/leases so multiple relays do not race on identical rows.
- **Change Data Capture (CDC):** tails the database transaction log to emit outbox inserts. Cuts polling overhead while introducing connector, offset, and log-retention operations.

Either way, preserve per-aggregate ordering when entity events must emit in sequence. `created_at` alone may fail to reflect commit order cleanly; use aggregate sequences/versions.

## 8. Combining inbox and outbox

A reliable end-to-end architecture often chains:

- Producer outbox binding business commits to outbound events.
- At-least-once broker transport.
- Consumer inbox blocking duplicate processing.
- Business updates and inbox markers sharing one transaction.
- Another outbox if the consumer emits downstream events.

```mermaid
flowchart LR
    P["Producer DB<br/>business + outbox"] --> R["Outbox relay"]
    R --> B["Broker<br/>at-least-once"]
    B --> I["Consumer inbox"]
    I --> T["Business transaction"]
    T --> O["Consumer outbox"]
    O --> R2["Next relay"]
```

This does not establish one giant distributed transaction across every system. It chains retryable, idempotent local transactions linked by durable messages.

## 9. Idempotency for APIs and external side effects

When calling a payment API, a worker may time out after sending the request. A timeout does not prove the server missed it. Retrying with the same idempotency key lets the server return the original result rather than charging twice.

An idempotent API contract should define:

- Header or field carrying the idempotency key.
- Key scope: tenant, account, endpoint, or operation.
- Payload hashing and conflict behavior.
- Result retention duration.
- Response replayed on duplicate requests.
- Handling of concurrent in-flight requests sharing a key.

### 9.1. Concurrent requests sharing an idempotency key

Two identical-key requests can hit two different server replicas simultaneously. Servers need unique database constraints or atomic claims so only one replica executes the operation. The other must wait, receive an in-progress status, or receive the finished result.

Never rely solely on in-process caches or `synchronized` locks; multiple replicas can process the same key concurrently.

### 9.2. Storing requests and responses for idempotent APIs

Command APIs typically store both request hashes and responses to replay exact outcomes on retry:

```sql
CREATE TABLE api_idempotency (
    tenant_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    response_status INTEGER NULL,
    response_body JSONB NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation, idempotency_key)
);
```

Typical request flow:

1. Atomically claim `(tenant_id, operation, idempotency_key)`.
2. If claimed row already exists, compare `request_hash`.
3. If hashes differ, return conflict.
4. If completed, return stored status and body.
5. If in progress, wait or return in-progress per API contract.
6. If new, run the business transaction and store the response.

When business state and idempotency rows share one database, commit them in the same transaction so success responses never persist if business updates roll back. When side effects hit external providers, local transactions cannot cover the provider; forward the same idempotency key to the provider or use outbox/reconciliation.

Never leave `IN_PROGRESS` rows stuck forever if a worker crashes. Enforce lease/owner tokens, recovery timeouts, and outcome lookups before allowing re-execution.

### 9.3. Email, SMS, and webhooks

If providers support idempotency keys, pass keys stable across retries. If providers lack support, local markers alone cannot guarantee exactly-once:

- Writing marker before sending: crash between steps drops the notification.
- Sending before writing marker: crash between steps duplicates the notification.

Choose at-least-once (accepting duplicates), at-most-once (accepting loss), or switch to providers with idempotency/delivery receipts. For webhooks, receivers should deduplicate by event ID.

## 10. Optimistic concurrency, versions, and stale writes

Idempotency alone does not prevent stale retries from overwriting newer state.

Example:

1. Event version 7 sets order status to `PAID`.
2. Event version 8 sets order status to `REFUNDED`.
3. A late retry of version 7 arrives after version 8.
4. Without version checks, the sink reverts status back to `PAID`.

Use conditional upserts:

```sql
UPDATE order_state
SET status = :status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version < :incoming_version;
```

Or `INSERT ... ON CONFLICT ... DO UPDATE ... WHERE existing.version < excluded.version` depending on your database.

Versions must come from an authoritative ordering rule such as aggregate sequence numbers. Sender machine timestamps are fragile because clocks skew.

## 11. Retries, backoff, and poison events

Retries are integral to delivery semantics, though not every error warrants infinite retries:

| Failure type | Examples | Handling |
| --- | --- | --- |
| Transient | Timeout, connection reset, temporary rate limit. | Retry with backoff and jitter. |
| Conflict | Version mismatch, same idempotency key with different payload. | Re-read/reconcile or route to conflict handling. |
| Permanent validation | Bad schema, missing required field. | Dead-letter/quarantine; do not keep retrying. |
| Resource overload | Full queues, overloaded sink. | Backpressure, throttle concurrency, or wait before retry. |
| Unknown outcome | Uncertain whether remote commit succeeded. | Look up by transaction/idempotency key before resending. |

### 11.1. Exponential backoff and jitter

A retry schedule widens delays progressively:

\[
delay_n=\min(maxDelay, baseDelay\times 2^n)+jitter
\]

Jitter spreads retries across time so workers do not surge together when a dependency recovers. Cap total retry attempts or elapsed time, and honor `Retry-After` headers when provided.

### 11.2. Poison events

A poison event deterministically fails processing—such as invalid payloads or broken invariants. Infinite retries stall partitions and grow backlogs.

After bounded attempts, route the event to a dead-letter queue/quarantine with metadata:

- Event ID and source offset.
- Sanitized error class/message.
- Retry count and timestamps.
- Schema/logic version.
- Trace/correlation ID.

DLQ writes themselves must be idempotent so retrying DLQ handoffs never duplicates entries.

## 12. Retention of idempotency keys and dedup state

Deduplication works only while keys remain stored. Purging inbox rows after 24 hours when sources can replay 7 days allows old events to re-execute.

Base retention on:

- Maximum source replay horizon.
- Maximum producer/relay retry window.
- Backup/checkpoint restore timeframes.
- Audit and regulatory requirements.
- Inbox/outbox size and index overhead.

Strategies:

- Keep event IDs long-term in ledger tables when volume allows.
- Time-partition inboxes and drop partitions strictly past the replay horizon.
- Store compacted dedup markers or sequence high-watermarks where ordering permits.
- Retain unique business keys such as `payment_command_id` as durable constraints.

Never purge dedup state merely because an event finished processing while sources can still replay it.

## 13. Java 17: consumer inbox and business update in one transaction

This example uses JDBC and PostgreSQL. `processed_event` enforces a unique key per consumer and event ID. Inbox insertion and balance crediting share one transaction.

Minimal schema:

```sql
CREATE TABLE processed_event (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE account_balance (
    account_id TEXT PRIMARY KEY,
    balance_cents BIGINT NOT NULL
);
```

Java 17+ implementation, saved as `TransactionalInboxConsumer.java`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;

public final class TransactionalInboxConsumer {
    public record CreditEvent(
            String eventId,
            String accountId,
            long amountCents,
            String payloadHash) {}

    private final DataSource dataSource;
    private final String consumerName;

    public TransactionalInboxConsumer(
            DataSource dataSource, String consumerName) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.consumerName = Objects.requireNonNull(consumerName);
    }

    /**
     * @return true if the event changed business state; false if duplicate.
     */
    public boolean handle(CreditEvent event) throws SQLException {
        validate(event);

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                boolean inserted;
                try (PreparedStatement insert = connection.prepareStatement("""
                        INSERT INTO processed_event
                            (consumer_name, event_id, payload_hash)
                        VALUES (?, ?, ?)
                        ON CONFLICT (consumer_name, event_id) DO NOTHING
                        RETURNING event_id
                        """)) {
                    insert.setString(1, consumerName);
                    insert.setString(2, event.eventId());
                    insert.setString(3, event.payloadHash());
                    try (ResultSet result = insert.executeQuery()) {
                        inserted = result.next();
                    }
                }

                if (!inserted) {
                    verifyDuplicatePayload(connection, event);
                    connection.commit();
                    return false;
                }

                try (PreparedStatement update = connection.prepareStatement("""
                        UPDATE account_balance
                        SET balance_cents = balance_cents + ?
                        WHERE account_id = ?
                        """)) {
                    update.setLong(1, event.amountCents());
                    update.setString(2, event.accountId());
                    if (update.executeUpdate() != 1) {
                        throw new SQLException("Account not found");
                    }
                }

                connection.commit();
                return true;
            } catch (SQLException | RuntimeException error) {
                connection.rollback();
                throw error;
            }
        }
    }

    private void verifyDuplicatePayload(
            Connection connection, CreditEvent event) throws SQLException {
        try (PreparedStatement query = connection.prepareStatement("""
                SELECT payload_hash
                FROM processed_event
                WHERE consumer_name = ? AND event_id = ?
                """)) {
            query.setString(1, consumerName);
            query.setString(2, event.eventId());
            try (ResultSet result = query.executeQuery()) {
                if (!result.next()
                        || !event.payloadHash().equals(result.getString(1))) {
                    throw new SQLException(
                            "Event ID reused with a different payload");
                }
            }
        }
    }

    private static void validate(CreditEvent event) {
        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(event.eventId(), "eventId");
        Objects.requireNonNull(event.accountId(), "accountId");
        Objects.requireNonNull(event.payloadHash(), "payloadHash");
        if (event.eventId().isBlank()
                || event.accountId().isBlank()
                || event.payloadHash().isBlank()
                || event.amountCents() <= 0) {
            throw new IllegalArgumentException("Invalid credit event");
        }
    }
}
```

Behavior:

- First delivery: inbox row inserts, balance increments, and both commit atomically.
- Retry after commit: unique constraint prevents second insert; consumer verifies payload hash and returns `false` without re-crediting.
- Pre-commit error: rolls back both inbox marker and balance; retries reprocess cleanly.
- Same event ID with differing payload: caught as a conflict instead of silently dropping data.

### 13.1. Limitations of this example

- `ON CONFLICT ... RETURNING` uses PostgreSQL syntax; other engines vary.
- Assumes `payloadHash` derives from trusted canonicalized payloads.
- Local single-database transaction; source offset/broker acknowledgement sits outside this transaction.
- Consumers must acknowledge sources only after `handle` commits or verifies duplicates.
- Production systems must handle deadlocks, serialization failures, post-commit connection drops, and policy-driven retries.
- Business rules such as non-negative balances or credit limits must be enforced atomically inside the same transaction.

## 14. Java 17: transactional outbox pattern

Producers update business rows and insert outbound events within the same transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE order_id = 'order-17'
  AND status = 'PENDING';

INSERT INTO outbox_event (
    event_id, aggregate_id, aggregate_version, event_type, payload
) VALUES (
    'order-17-paid-v3',
    'order-17',
    3,
    'OrderPaid',
    '{"orderId":"order-17","version":3}'
);

COMMIT;
```

Applications must check that `UPDATE` modified exactly one row before inserting into outbox; otherwise roll back so no event emits for a mutation that never occurred. `aggregate_version` and unique constraints ensure one event per aggregate revision per contract.

If the transaction rolls back, neither order update nor outbox row exists. On commit, relays publish later even if the producer process exits.

Relays can resend events if they crash after publishing and before marking rows published. Consumer inboxes from the previous section handle those redeliveries safely.

## 15. Ordering and idempotency across versions

Duplicates are not always identical in arrival order—for example, version 5 arriving ahead of version 4 due to retries or multiple partitions:

```text
Order O-7:
  version 4 -> PAID
  version 5 -> REFUNDED

Arrival:
  version 5
  version 4 (late retry)
```

Event-ID deduplication stops the same event from running twice, yet it cannot prevent version 4 from overwriting version 5 if their event IDs differ. You need all of:

- Event-ID deduplication.
- Per-aggregate version/sequence checks.
- Valid state-transition rules.
- Conditional updates or optimistic concurrency.

If two events carry identical versions with conflicting payloads, treat it as a conflict for reconciliation rather than picking arbitrarily.

## 16. Observing and operating transactional outputs

Metrics to monitor:

| Metric | Meaning | Warning sign |
| --- | --- | --- |
| Duplicate rate | Fraction of redelivered events. | Spikes after source/sink errors or checkpoints. |
| Idempotency hit rate | Requests returning cached outcomes. | Unusual surges may indicate retry storms. |
| Inbox/outbox backlog | Unprocessed/unpublished row count. | Continuous growth signals lagging relays/consumers. |
| Transaction duration | Time transactions remain open. | Long transactions hold locks and resources. |
| Commit/abort count | Succeeded vs. failed transactions. | Rising aborts or commit timeouts. |
| Retry attempts | Retries per dependency. | Risk of load amplification. |
| Conflict count | Payload hash/version/CAS conflicts. | Producers reusing IDs or broken ordering. |
| DLQ count | Quarantined events. | Persistent schema, logic, or dependency failures. |
| Oldest unprocessed age | Age of oldest pending item. | Risks crossing retention/replay windows. |
| Dedup storage size | Inbox/ledger table growth. | Retention or partition cleanup misconfigured. |

Logs/traces should carry event IDs, idempotency keys, transaction/checkpoint IDs, aggregate keys, versions, retry attempts, and sink outcomes. Keep sensitive payloads and raw unbounded keys out of high-cardinality metric labels.

## 17. Common design pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Committing source offsets before sinks | Events lost if sink hasn't written. | Commit offsets only after durable output or via checkpoint transactions. |
| Writing sink then ACKing without replay protection | Crash pre-ACK duplicates writes. | Inbox/idempotency or transactional sinks. |
| Writing inbox before business update in separate transaction | Retries skip events while updates remain missing. | Combine inbox and business state in one transaction. |
| Minting fresh idempotency keys per retry | Server sees each retry as new work. | Reuse stable keys per business intent. |
| Returning success on same key with differing payload | Two distinct commands silently merge. | Store payload hashes and reject conflicts. |
| Dedup retention shorter than replay horizon | Purged events replay and double-apply. | Match retention to max replay horizon. |
| Assuming outbox relays publish once | Crashes post-publish resend events. | Idempotent/inbox-backed consumers. |
| Assuming HTTP timeouts prove server didn't run | Retries create duplicate side effects. | Query or retry with identical idempotency key. |
| Deduplicating without version checks | Stale events overwrite newer state. | Conditional updates by version/sequence. |
| Infinite retries on every failure | Poison events block partitions and grow backlogs. | Classify errors, bound retries, DLQ. |
| Calling external side effects inside DB transactions | Bloats locks without external atomicity. | Outbox plus provider/consumer API idempotency. |

## 18. Workflow for designing retry-safe outputs

### Step 1 — Inventory side effects

List every database write, published message, HTTP call, email, file output, and state mutation. Identify which natively support transactions or idempotency.

### Step 2 — Choose delivery semantics

Select at-most-once, at-least-once, or exactly-once within explicit scopes. Specify how source offsets, checkpoints, and sink commits coordinate.

### Step 3 — Establish stable identities

Choose event IDs or idempotency keys scoped by consumer/tenant/operation and preserved across every retry. Define canonical payload hashes.

### Step 4 — Place transaction boundaries

Bind inbox markers and business updates into one transaction. On producers, bind business changes and outbox inserts. Acknowledge only after commits succeed.

### Step 5 — Protect ordering and versions

Enforce aggregate sequences/versions, conditional writes, and state transition invariants. Event-ID dedup never replaces version checks.

### Step 6 — Design retention

Keep inbox/idempotency markers at least as long as retry/replay horizons or rely on long-lived unique business keys. Plan safe partitioning and pruning.

### Step 7 — Classify retries

Retry transient errors with backoff/jitter. Reconcile conflicts. Quarantine/DLQ validation errors. Query transaction/idempotency keys on unknown outcomes before resending.

### Step 8 — Test with fault injection

Kill workers after sink commits and before ACKs; drop connections mid-commit; send concurrent same-key retries; replay expired-window scenarios; resend identical IDs with altered payloads; crash relays post-publish; restore from checkpoints.

### Step 9 — Measure and reconcile

Monitor duplicates, backlogs, commits/aborts, retries, conflicts, and state versions. Reconcile business ledgers against source events to confirm zero loss or duplication.

## 19. Self-assessment exercises

**Exercise A — Failure window.** A sink commits successfully while the worker dies before committing source offsets. On restart, what can happen and what guards it?

**Hint:** The source may replay the event. Use transactional checkpoints if supported, or inbox/idempotent sinks to prevent re-applying side effects.

**Exercise B — Idempotency.** Why is `balance = balance + 100` non-idempotent while `status = PAID` usually is?

**Hint:** Increments mutate state on each run; assigning the same value leaves final state unchanged, though versions/conditions are still needed to prevent overwriting newer updates.

**Exercise C — Inbox transaction.** If an inbox marker commits before updating an account and the worker crashes in between, what bug occurs on retry?

**Hint:** Retries see the marker and skip the event while the business update never happened. Commit both in the same transaction.

**Exercise D — Outbox.** A relay publishes an event successfully then crashes before marking the outbox row published. How should the consumer handle this?

**Hint:** The relay will republish. Consumers use inbox/event IDs inside business transactions to process idempotently.

**Exercise E — Idempotency key conflict.** Two requests share an idempotency key with different amounts. What should the server do?

**Hint:** Compare payload hashes/canonical requests and reject with conflict rather than returning the cached result as if identical.

**Exercise F — Dedup retention.** The source replays up to 14 days while the inbox retains 3 days. What is the risk?

**Hint:** Old events replayed past day 3 appear new and re-execute. Retention must span the replay horizon or rely on durable unique business keys.

**Exercise G — Versions and duplicates.** Event version 8 updated state; later event version 7 arrives under a different ID. Is event-ID dedup enough?

**Hint:** No. Enforce version/sequence checks and reject stale writes.

**Exercise H — Exactly-once side effects.** A worker sends an email successfully then times out before receiving the response. Can a local database transaction alone prevent sending duplicate emails?

**Hint:** No. You need provider-level idempotency/delivery dedup or must accept explicit at-least-once/at-most-once trade-offs.

## 20. Key takeaways

**Transactional outputs** bundle mutations inside atomic commit/rollback boundaries; **idempotency** ensures retrying one intent never multiplies effects; **deduplication** detects already-applied events/commands. At-least-once routinely pairs with inbox/outbox and idempotent sinks to prevent duplicates.

Keep inbox markers and business updates in the same transaction, keep business changes and outbox inserts together on producers, preserve idempotency keys across retries, and enforce versions to block stale writes. Exactly-once holds strictly across coordinated source/state/sink boundaries; external side effects still require explicit idempotency contracts or compensation strategies.
