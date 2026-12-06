# Designing Idempotent Sinks or Appropriately Scoped Transactional Mechanisms

A pipeline can normalize, filter, transform, group, join, and aggregate completely accurately in memory, yet still produce wrong reports when writing outputs. In practice, a sink (write target) may time out after **already committing**, a worker may crash after the sink writes successfully yet **before checkpointing**, two workers may concurrently write the same key, and CDC events may update or delete already-published results. Simply retrying unkeyed `INSERT`s or executing `UPDATE total = total + amount` on every delivery easily doubles target data. Conversely, marking "done" before results persist durably can drop unsaved records permanently.

In the **Result Guarantees** chapter of the **DATA_PROCESSING** module, the objective is designing an **idempotent sink** or **transactions with an appropriate atomic scope**. Learners will distinguish at-most-once, at-least-once, and exactly-once **by scope**, select grains and idempotency keys, build commit contracts, handle unknown outcomes, weigh database transactions, transactional outbox/inbox, message brokers, and object storage, then verify across Java 17, SQL, batch, streaming, and distributed processing.

> **Invariant:** a valid business event may be **received and reprocessed multiple times**, yet each effect defined as "once" must produce **one effective result** at the target; meanwhile source progress must never overtake unresolved records. Keyed idempotency and transactions are **complementary tools**, not an automatic promise of system-wide exactly-once.

## 1. "Once" Means Once for What?

Before choosing a sink, define the unit and scope of the guarantee.

| Unit | Example | Where Must Duplication Be Prevented? |
|---|---|---|
| **Delivery attempt** | Consumer receives message `e42` a second time | Transport may redeliver; never assume every delivery is a new event |
| **Business event** | A payment transaction with `(sourceId,eventId)` | Dedup/operation key with clear namespace scope |
| **Entity revision** | Order `O7` UPSERTs version 5 then receives version 4 | Conditional write / version guard |
| **Window result** | Totals by `(tenant,customer,windowStart,windowEnd)` | UPSERT/changelog with output version |
| **Join match** | Valid pair `(purchaseId,referenceVersion/rowId)` | Key by **match pair** for 1:N or N:M joins |
| **Batch chunk** | Input range `[100,200)` of snapshot v1 | Stable chunk ID, commit marker, and checkpoint |
| **External side effect** | Sending email, charging via partner API | Idempotency supported by **the executing service** or compensation protocol |

For instance, two distinct orders for the same customer, same amount, and same timestamp are **two valid events** if they carry distinct business IDs. Conversely, event `e42` redelivered under a new `attemptId` must never automatically add revenue. Never use `payload hash` or `amountCents` alone as identity.

### Current State Differs from Write History

A sink storing latest state may receive:

```text
resultKey = (T1, KH01, 10:00, 10:05)
version 1: totalCents=5000, INITIAL
version 2: totalCents=8000, UPDATE
version 3: totalCents=8000, FINAL
```

When consumers query the **state table**, current state is **8,000 cents**, not `5000+8000+8000=21000` cents. If an **audit log** must keep all three versions, include a `resultVersion` column and make consumers apply changelogs or select the latest version rather than summing snapshots like independent transactions.

## 2. At-Most-Once, At-Least-Once, and Exactly-Once by Scope

| Model | Accurate Interpretation | Risks / Conditions |
|---|---|---|
| **At-most-once delivery/effect** | Attempted at most once within defined scope | May lose work on pre-write errors; "no duplicates" does not mean "complete data" |
| **At-least-once processing** | Retries/replays until succeeding per contract | May process/write repeatedly if sink is unsafe |
| **Idempotent effect** | Repeating **the same operation, key, and payload** adds no further effect | Holds only within sink's namespace, retention, and contract |
| **Transactional commit** | Operations inside **the same transaction** commit or roll back together per backend guarantees | Does not implicitly cover other DBs, HTTP APIs, or object stores |
| **Exactly-once effect** | Each valid business unit has one effective result within the declared scope | Usually needs replay + idempotency/transactions + retention + recovery |

A broker or streaming engine may advertise "exactly-once" for **source offsets, internal state, and certain transactional sinks**, yet that **does not automatically cover** sending emails, calling HTTP endpoints, writing external DBs outside the protocol, or custom code writing files.

### Two Conditions Must Hold Simultaneously

To prevent data loss and effect duplication under at-least-once:

1. **Never skip unresolved data:** the source supports replay, and checkpoints/acks advance only past outputs or mandatory error paths confirmed safe.
2. **Replays never apply effects twice:** the sink commits in the same transaction as progress, or executes idempotent/conditional writes with stable keys.

Missing (1) risks losing results; missing (2) risks multiplying results. **In-RAM `dedup` proves neither**, because markers vanish on crashes.

## 3. Failure Window Between Output and Checkpoint

Suppose processing chunk `C=[100,200)` of snapshot `S1`:

```text
READ C
   |
   v
TRANSFORM C
   |
   v
COMMIT OUTPUT C --------------------+
   |                                |
   +----- CRASH here ---------------+--> Restart re-reads C
   |                                     -> needs idempotent sink
   v
PERSIST CHECKPOINT nextOffset=200
   |
   v
CONTINUE [200,300)
```

If **checkpoint precedes output**, crashes can cause **lost results**. If **output precedes checkpoint**, crashes can cause **replay**. Across two systems without a shared transaction, swapping the two calls cannot eliminate this window; **replays must be safe**.

| Failure Timing | Output Committed? | Checkpoint Advanced? | Recovery |
|---|---|---|---|
| Before transform | No | No | Re-read/recompute |
| After RAM compute | No | No | Re-read/recompute; never equate completed future with sink commit |
| Write sent, timed out | **Unknown** | No | Check commit marker or retry **same idempotency key** |
| After output commit, before checkpoint | Yes | No | Replay; sink detects already applied |
| Checkpoint write timed out | Yes | **Unknown** | Read durable progress then decide retry |
| After checkpoint commit | Yes | Yes | Proceed to next chunk |
| Only partial output written | Partial | No | Roll back or complete/reconcile per item |

**Timeouts are not rollbacks.** Losing connection after the server handled a request does not prove the server aborted. Retrying a non-idempotent operation after a timeout can multiply money, counts, or notifications.

## 4. Idempotency Contracts Require Key, Payload, and Horizon

An idempotent API/sink must define:

| Component | Example | Why Mandatory? |
|---|---|---|
| **Namespace** | `tenantId + service + operationType` | Two systems can share an `eventId` for different actions |
| **Operation key** | `(tenantId,"PAYMENT_CAPTURE",eventId)` | Repeated attempts of the same effect must share the same key |
| **Canonical payload** | `(accountId,amountCents,currency,eventTime,revision)` | Same key with differing payload is a conflict, not silently re-applied |
| **Result/receipt** | `operationId,commitRef,committedAt` | Retries can retrieve confirmation of an earlier commit |
| **Retention** | Retain markers across retry/replay/backfill horizon | Expiring markers early lets operations execute again |
| **Concurrency semantics** | Concurrent same-key requests serialize/conditional-write | Prevent two workers both seeing "absent" and both applying |
| **Conflict policy** | `SAME_KEY_DIFFERENT_PAYLOAD` | Separate valid retries from versioned business changes |
| **Versioning** | `schemaVersion/transformVersion` | Replays and migrations never unintentionally alter content |

Common state rules:

```text
K = (namespace, operationId)

K absent:
  -> execute operation and save outcome atomically

K committed with identical canonical payload:
  -> return prior receipt, DO NOT apply side effects again

K committed with differing payload:
  -> CONFLICT, DO NOT arbitrarily pick newest or first payload

K IN_PROGRESS:
  -> wait, return retryable status, or reconcile
     per lease/fencing and transaction contract
```

**Payload hashes do not replace original data or business IDs.** Hashes provide fast comparison under collision assumptions; for strict reconciliation, keep canonical fields, hash/version details, and source provenance to resolve conflicts. Exclude per-attempt fields like `attemptId`, `receivedAt`, or trace IDs from business payload comparisons.

### Per-Chunk Keys Differ from Per-Event Keys

`ChunkKey=(runId,sourceSnapshotId,from,to,transformVersion)` works when **identical chunks always yield identical outputs** and the sink commits atomically per chunk. Yet changing `chunkSize` or reprocessing an event in **another chunk** alters the chunk key and stops protecting that event's business effect. To ensure "once per transaction across runs," maintain a separate **business event/operation key** or publish **a new result snapshot** rather than appending across runs.

### Idempotent INSERT Differs from Idempotent UPDATE

Example:

```sql
-- Unsafe if replaying the same payment:
UPDATE account_balances
SET balance_cents = balance_cents + :amount_cents
WHERE account_id = :account_id;

-- Can be idempotent for a keyed projection:
-- same result_key, same version, same payload -> value unchanged;
-- older version -> never overwrite backward;
-- same version with differing payload -> raise conflict.
```

`UPDATE total=total+amount` is **not idempotent**, even inside a transaction: two successful retried transactions will add twice without a ledger/inbox or idempotency marker.

## 5. Matching Grain and Output Keys to Transformations

Processing steps yield **different kinds of outputs**:

| Pipeline | Output Grain | Typical Key | Risk of Wrong Key |
|---|---|---|---|
| 1:1 Map | One row per valid event | `(sourceId,eventId)` | New UUID per retry -> duplicate rows |
| Group sum | One row per `(tenant,group,window)` | `(tenant,group,windowStart,windowEnd)` | Appending INITIAL/UPDATE/FINAL and summing them |
| Entity latest state | One row/entity | `(sourceId,entityId)` + revision guard | Late older revision overwrites backward |
| N:1 Join | One row/purchase if dimension unique | `(purchaseId,outputVersion/referenceVersion)` per policy | Omitting tenant or reference snapshot |
| N:M Join | One row/**match pair** | `(leftEventId,rightEventId,joinRuleVersion)` | Keying only `leftEventId` drops valid matches |
| Dedup marker | One row/operation | `(namespace,operationId)` | Using payload hash drops two genuine events |
| Batch output | One file/part per chunk or row | Stable `runId,chunkId,rowKey` | Chunk retries create duplicate files/rows |

**A key right for one table can be wrong for another.** Using `purchaseId` as a unique key fits N:1 Catalog joins yet wrongly collapses N:M join results. If a purchase's category changes under temporal references, define a **versioned update** rather than appending a second purchase.

### Idempotency Does Not Mean Dropping All Future Events for an `entityId`

`ORDER_CREATED` and `ORDER_PAID` for the same `orderId` are **two independent events**. In CDC, `revision=7` and `revision=8` are real updates. Dedup keys by **event/change ID**; entity versions enforce **state-transition ordering**, not dropping subsequent updates as duplicates.

## 6. Idempotent vs. Non-Idempotent Operations

| Operation | Safe to Repeat? | Conditions |
|---|---|---|
| `PUT resultKey = 8000` | Usually yes, with matching payload/version | No concurrent newer version gets overwritten |
| `INSERT ... ON CONFLICT DO NOTHING` | Prevents extra rows for duplicate keys | **Insufficient** when payloads differ or side effects must share a transaction |
| Conditional UPSERT version 7 | Possible with compare-and-set + conflict checks | Version 6 cannot overwrite 7; version 7 with different payload conflicts |
| `UPDATE count=count+1` | **No** | Needs marker ID and atomicity with increment |
| `List.add(event)` | **No** | Repeating increases list size |
| Writing file at same path | Depends on write mode and atomic publish | Overwriting a finished file differs from appending chunks |
| Sending email | Not inherently | API/provider must support operation IDs and retention, or accept at-least-once |
| Refunds/transfers | Not inherently | Needs transactions/ledgers/provider idempotency & audits |
| Appending changelog events | May emit duplicate messages | Idempotent consumers and proper version handling |

**Avoid "last write wins" by arrival time** when sources deliver updates out of order. A revision 3 arriving after revision 5 must still be rejected/marked stale despite arriving later. Also treat **same revision, different payload** as a separate conflict.

## 7. Strategy A: Writing State Tables via Conditional UPSERT

For results keyed by `(tenant,customer,window)`, design a state table holding only **the latest version**:

```sql
-- Illustrative PostgreSQL-style DDL, not portable SQL.
CREATE TABLE window_results (
    tenant_id      TEXT NOT NULL,
    customer_id    TEXT NOT NULL,
    window_start   TIMESTAMPTZ NOT NULL,
    window_end     TIMESTAMPTZ NOT NULL,
    output_version BIGINT NOT NULL,
    event_count    BIGINT NOT NULL,
    total_cents    BIGINT NOT NULL,
    final_flag     BOOLEAN NOT NULL,
    payload_hash   TEXT NOT NULL,
    PRIMARY KEY (
        tenant_id, customer_id, window_start, window_end
    ),
    CHECK (window_start < window_end),
    CHECK (event_count >= 0)
);
```

Example rules:

```text
ResultKey = (tenantId,customerId,windowStart,windowEnd)

ResultKey absent:
  -> insert v1

Incoming v2 > stored v1:
  -> atomically update to v2

Incoming v1 == stored v1, canonical payloads equal:
  -> replay, no further effect

Incoming v1 == stored v1, payloads differ:
  -> conflict, do not overwrite

Incoming v0 < stored v1:
  -> stale; do not overwrite backward
```

### Using Conditional Upsert to Block Stale Versions

In PostgreSQL:

```sql
INSERT INTO window_results (
    tenant_id, customer_id, window_start, window_end,
    output_version, event_count, total_cents,
    final_flag, payload_hash
)
VALUES (
    :tenant_id, :customer_id, :window_start, :window_end,
    :output_version, :event_count, :total_cents,
    :final_flag, :payload_hash
)
ON CONFLICT (tenant_id, customer_id, window_start, window_end)
DO UPDATE SET
    output_version = EXCLUDED.output_version,
    event_count    = EXCLUDED.event_count,
    total_cents    = EXCLUDED.total_cents,
    final_flag     = EXCLUDED.final_flag,
    payload_hash   = EXCLUDED.payload_hash
WHERE EXCLUDED.output_version > window_results.output_version;
```

This is a **version guard** for updates, not the entire protocol. When a write updates zero rows, the caller **cannot immediately tell** whether it was stale, a replay, or a same-version conflict from affected-row count alone. You must **read/reconcile under proper consistency or inside a transaction**, classifying by version and canonical payload/hash. Never blindly assume "0 rows affected" means valid content succeeded.

### Atomicity and Races on the Same Result Key

Suppose two workers send v2 and v3 concurrently. If both use an atomic conditional write on the same backend key, v2 arriving after v3 cannot regress the state. However, doing `SELECT currentVersion` then plain `UPDATE` across separate transactions races. Use atomic/optimistic locking statements, DB-side version comparisons, or single-writer ownership.

**Defining versions:** output versions must stay stable across retries/restores. Never use `System.currentTimeMillis()` as a new version on every replay, because a resent attempt could overwrite newer results. If the engine uses changelog sequences, persist them with checkpoints or derive durable result versions.

## 8. Strategy B: Transaction Combining Results and Dedup Markers in One Database

For operations that are **not naturally idempotent**, such as per-transaction balance increments, use an **inbox/processed operations** table with a unique key. Key requirement: **writing the marker and applying the effect must share the same transaction**, so neither "marked processed without applying" nor "applied without marker" exists after commit/rollback.

Illustrative PostgreSQL schema:

```sql
CREATE TABLE processed_operations (
    tenant_id       TEXT NOT NULL,
    operation_type  TEXT NOT NULL,
    operation_id    TEXT NOT NULL,
    canonical_hash  TEXT NOT NULL,
    committed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_type, operation_id)
);

CREATE TABLE account_balances (
    tenant_id      TEXT NOT NULL,
    account_id     TEXT NOT NULL,
    balance_cents  BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, account_id)
);
```

Protocol:

```text
BEGIN TRANSACTION

  INSERT processed_operations(K, canonicalHash)
    ON CONFLICT DO NOTHING

  If INSERT just succeeded:
      UPDATE account_balances
        SET balance_cents = balance_cents + amount
        WHERE businessKey = ...
      check 1 row affected, overflow constraints, and rules
      COMMIT

  If K already existed:
      read stored canonicalHash under proper transaction isolation
      same hash/payload: replay -> do not add again
      differing hash/payload: CONFLICT -> rollback/return conflict

COMMIT or ROLLBACK all related mutations
```

When two concurrent transactions insert the same `K`, **database unique constraints + conflict handling** arbitrate; never run an out-of-transaction `SELECT exists` check that lets both workers credit money.

### Correctness Points of the Transaction

- If balance update fails, **rollback** cancels the new marker too: retries can try again.
- If both marker and balance commit, retries encounter the marker and skip crediting again.
- If the client times out during commit, **status is unknown**; retrying with the same `K` must inspect the marker/receipt and never double-apply.
- If an operation arrives with the same `K` and a different payload, never treat it as a valid duplicate.

**Additional boundary:** transactions protect only data inside **the same database under its promised isolation/durability**. Sending emails or updating external systems afterward **does not roll back automatically** with the DB. Use transactional outboxes or partner protocols.

### Overflow Guards and Business Invariants

`BIGINT` balances can overflow or violate balance constraints. Transactions do not turn wrong math into right math. Enforce non-negativity, minimum balances, and integer bounds per contract; in PostgreSQL, numeric overflow errors must fail the transaction. For transfers between A and B, both updates and ledger entries belong in **the same transaction** or a reconciled distributed protocol; per-account atomicity alone does not preserve transfer invariants.

## 9. Java 17: Simulating Idempotent Effects and Retry Outcomes

This code is an **in-RAM, single-JVM model** for testing idempotency logic. It deliberately **does not claim to be a durable implementation**: once the process exits, the `Map` and balances disappear. Real databases must execute updates and markers inside **a durable transaction**; the demo teaches classifying `APPLIED`, `REPLAY`, and `CONFLICT` for the same operation key.

### Key, Payload, and Receipt Models

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

record OperationKey(String tenantId, String operationType,
                    String operationId) {}
record BalanceKey(String tenantId, String accountId) {}
record CreditCommand(OperationKey key, BalanceKey account,
                     long amountCents) {}
record CanonicalCredit(BalanceKey account, long amountCents) {}

enum OutcomeKind { APPLIED, REPLAY, CONFLICT }
record ApplyReceipt(OutcomeKind kind, OperationKey key,
                    long balanceCents) {}
```

### Single-Node Store with Conflict Checks

```java
final class InMemoryIdempotentCredit {
    private final Map<OperationKey, CanonicalCredit> committed =
        new HashMap<>();
    private final Map<BalanceKey, Long> balances =
        new HashMap<>();

    // synchronized coordinates threads within ONE JVM only.
    synchronized ApplyReceipt apply(CreditCommand command) {
        Objects.requireNonNull(command, "command");
        OperationKey key = Objects.requireNonNull(
            command.key(), "operation key"
        );
        BalanceKey account = Objects.requireNonNull(
            command.account(), "account"
        );
        if (key.tenantId() == null || key.tenantId().isBlank()
                || key.operationType() == null
                || !key.operationType().equals("CREDIT")
                || key.operationId() == null
                || key.operationId().isBlank()
                || account.tenantId() == null
                || account.tenantId().isBlank()
                || account.accountId() == null
                || account.accountId().isBlank()
                || !key.tenantId().equals(account.tenantId())
                || command.amountCents() <= 0) {
            throw new IllegalArgumentException("Invalid credit");
        }

        CanonicalCredit payload = new CanonicalCredit(
            account, command.amountCents()
        );
        CanonicalCredit previous = committed.get(key);
        if (previous != null) {
            long balance = balances.getOrDefault(account, 0L);
            return new ApplyReceipt(
                previous.equals(payload)
                    ? OutcomeKind.REPLAY : OutcomeKind.CONFLICT,
                key, balance
            );
        }

        long current = balances.getOrDefault(account, 0L);
        long next = Math.addExact(current, command.amountCents());
        // Business checks must finish BEFORE mutating state.
        balances.put(account, next);
        committed.put(key, payload);
        return new ApplyReceipt(OutcomeKind.APPLIED, key, next);
    }

    synchronized long balanceOf(BalanceKey account) {
        return balances.getOrDefault(account, 0L);
    }

    synchronized int uniqueOperations() {
        return committed.size();
    }
}
```

Retry simulation:

```java
OperationKey op = new OperationKey("T1", "CREDIT", "e-100");
BalanceKey account = new BalanceKey("T1", "KH01");
InMemoryIdempotentCredit sink = new InMemoryIdempotentCredit();

ApplyReceipt first = sink.apply(
    new CreditCommand(op, account, 1000)
);
ApplyReceipt repeated = sink.apply(
    new CreditCommand(op, account, 1000)
);
ApplyReceipt conflicting = sink.apply(
    new CreditCommand(op, account, 1500)
);

if (first.kind() != OutcomeKind.APPLIED
        || repeated.kind() != OutcomeKind.REPLAY
        || conflicting.kind() != OutcomeKind.CONFLICT
        || sink.balanceOf(account) != 1000L
        || sink.uniqueOperations() != 1) {
    throw new AssertionError("Idempotency contract violated");
}
```

**Demo limitations:**

- `synchronized` does not provide durability, distributed consensus, transactions, or cross-restart idempotency. Crashing between the two `Map` puts leaves RAM untrustworthy.
- `REPLAY` returns **the current balance** for observation, not the immutable receipt of the initial commit. Production should return a **stable operation receipt** (or commit reference) on replay, since balances change across other transactions.
- Same `operationId` with differing payload gets tagged `CONFLICT` and skipped; production must record metrics/audits and return a proper error rather than treating conflicts as success.
- Code covers only positive `CREDIT`s on `long` balances; debits, multi-account transfers, overdrafts, currencies, and cross-key concurrency need dedicated transactions/invariants.
- `Math.addExact` catches overflows before mutation, yet code does not enforce full payment-system business rules.
- Markers kept forever in a `HashMap` grow unboundedly; production needs retention/archival aligned with replay horizons and business audits.

## 10. Java 17 + JDBC: Coordinating Commit Markers and Side Effects in Transactions

This example presents an **implementation pattern** using JDBC where **the caller supplies** a `DataSource` and the PostgreSQL schema from Section 8. To reduce ambiguity, JDBC exceptions propagate to the caller instead of being swallowed and marking events successful. The code illustrates **the new-operation path**; the duplicate branch with payload verification is implemented as explained.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

final class JdbcCreditSink {
    private final DataSource dataSource;

    JdbcCreditSink(DataSource dataSource) {
        this.dataSource = java.util.Objects.requireNonNull(dataSource);
    }

    boolean applyOnce(
            String tenantId, String eventId,
            String accountId, long amountCents,
            String canonicalHash) throws SQLException {
        if (tenantId == null || tenantId.isBlank()
                || eventId == null || eventId.isBlank()
                || accountId == null || accountId.isBlank()
                || canonicalHash == null || canonicalHash.isBlank()
                || amountCents <= 0) {
            throw new IllegalArgumentException("Invalid credit");
        }

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement ps = c.prepareStatement(
                    "INSERT INTO processed_operations "
                  + "(tenant_id,operation_type,operation_id,canonical_hash) "
                  + "VALUES (?, 'CREDIT', ?, ?) "
                  + "ON CONFLICT DO NOTHING")) {
                    ps.setString(1, tenantId);
                    ps.setString(2, eventId);
                    ps.setString(3, canonicalHash);
                    inserted = ps.executeUpdate();
                }

                if (inserted == 0) {
                    // Never assume every duplicate is valid:
                    String storedHash;
                    try (PreparedStatement ps = c.prepareStatement(
                        "SELECT canonical_hash FROM processed_operations "
                      + "WHERE tenant_id = ? AND operation_type = 'CREDIT' "
                      + "AND operation_id = ?")) {
                        ps.setString(1, tenantId);
                        ps.setString(2, eventId);
                        try (ResultSet rs = ps.executeQuery()) {
                            if (!rs.next()) {
                                throw new SQLException(
                                    "Marker not visible; retry safely"
                                );
                            }
                            storedHash = rs.getString(1);
                        }
                    }
                    if (!canonicalHash.equals(storedHash)) {
                        throw new SQLException(
                            "SAME_ID_DIFFERENT_PAYLOAD"
                        );
                    }
                    c.commit();
                    return false; // REPLAY: do not add to balance.
                }

                int updated;
                try (PreparedStatement ps = c.prepareStatement(
                    "UPDATE account_balances "
                  + "SET balance_cents = balance_cents + ? "
                  + "WHERE tenant_id = ? AND account_id = ?")) {
                    ps.setLong(1, amountCents);
                    ps.setString(2, tenantId);
                    ps.setString(3, accountId);
                    updated = ps.executeUpdate();
                }
                if (updated != 1) {
                    throw new SQLException(
                        "Missing account or unexpected update count"
                    );
                }
                c.commit(); // Marker + balance share one transaction.
                return true; // APPLIED.
            } catch (SQLException | RuntimeException error) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

### Guarantee Scope of the JDBC Example

1. `ON CONFLICT DO NOTHING` is **PostgreSQL** syntax relying on `processed_operations`'s unique constraint. Other databases differ in syntax, locking, and isolation.
2. `canonicalHash` must be computed **from identical canonical payloads** (tenant/account/amount/currency/schema version...) by callers. Hashing only `eventId` hides payload conflicts. Critical domains also need hash-collision and canonicalization policies.
3. Marker and `UPDATE account_balances` share **one connection/transaction**. Updating anything other than 1 row or overflowing rolls back the marker.
4. Concurrent transactions hitting the same unique key are resolved by PostgreSQL conflict/locking rules; test under your configured isolation level, especially timeouts and aborts.
5. `c.commit()` can throw with an **unknown** outcome. Callers must retry with **the same operation key**, querying markers/receipts if needed; never mint a new ID or assume rollback definitely occurred.
6. Returning a boolean instead of a durable receipt is a simplification; production should persist/read `commitRef`, original canonical payload/version, and return stable replay responses.
7. Source checkpoints are outside this transaction. If checkpoints live in an external broker, replay can still occur; markers protect **balance mutations**, while source→DB safety still depends on offsets/acks and retention.
8. Two payloads could theoretically collide in hash or diverge via canonicalization bugs. This only illustrates; strict reconciliation may compare actual canonical fields.

**Distinguish:** transactions make multiple DB operations atomic; idempotency markers keep **repeated** operations from multiplying effects. You need both when preserving a single balance credit per event.

## 11. When Outputs and Progress Share the Same DB: Atomic Commit

A favorable setup puts **both outputs and checkpoints in the same transactional database**. Combining them in one transaction eliminates the "output committed, checkpoint uncommitted" window within that DB.

```text
BEGIN TRANSACTION
  verify checkpoint (runId, nextOffset, version)
  write main outputs and required rejected branches
  verify counts/keys/error branches per contract
  advance progress from -> to via CAS/conditional update
COMMIT

COMMIT succeeded:
  output + progress durably persisted together in DB

ROLLBACK:
  neither output nor progress published
```

Illustrative schema:

```sql
CREATE TABLE batch_progress (
    run_id            TEXT PRIMARY KEY,
    source_snapshot   TEXT NOT NULL,
    transform_version TEXT NOT NULL,
    next_offset       BIGINT NOT NULL,
    checkpoint_epoch  BIGINT NOT NULL,
    CHECK (next_offset >= 0)
);

CREATE TABLE canonical_payments (
    run_id        TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    account_id    TEXT NOT NULL,
    amount_cents  BIGINT NOT NULL,
    PRIMARY KEY (run_id, event_id)
);
```

Inside the transaction, after writing all outputs, conditionally advance progress:

```sql
UPDATE batch_progress
SET next_offset = :to_offset,
    checkpoint_epoch = checkpoint_epoch + 1
WHERE run_id = :run_id
  AND next_offset = :from_offset
  AND checkpoint_epoch = :expected_epoch
  AND source_snapshot = :expected_snapshot
  AND transform_version = :expected_transform_version;
```

Confirm **exactly one row updated** before committing. If another worker already advanced the checkpoint, roll back or reconcile; never overwrite checkpoints with older offsets or skip unverified chunks.

### Filtered and Rejected Records Carry Responsibility Too

A chunk of 100 inputs need not yield 100 outputs. With 90 valid, 8 rejected, and 2 deduplicated, the checkpoint can advance past the chunk only when:

- 90 events produced valid effects or grain-accurate grouped results.
- 8 invalid items persisted to the rejected/quarantine branch if required by contract.
- Two redeliveries classified under proper identities rather than becoming two new effects.
- Counts and states leave **zero unresolved rows**.

If the rejected branch lives in **another database**, the main DB transaction cannot protect it; coordinate via outbox intents or advance progress only after both systems confirm per protocol.

### Difference Between Atomic DB Commit and Pipeline-Wide Exactly-Once

Shared commits make output + progress **in that DB** atomic. If the source is an external broker outside the transaction, broker offsets can remain stale and redeliver data; the sink still needs keys/markers or transaction guards against replay. If external payment APIs are called outside the DB, DB commits do not roll back those APIs on failure. **Never label a local transaction as pipeline-wide exactly-once.**

## 12. When Write Targets Do Not Share a Transaction

A pipeline may concurrently need:

```text
Input event
   |
   +--> DB projection
   |
   +--> Analytics warehouse
   |
   +--> Message broker topic
   |
   +--> HTTP notification
   |
   +--> Checkpoint store
```

Calling all APIs sequentially and setting `success=true` at the end **does not make commits atomic**. If DB succeeds while HTTP times out or warehouse fails, the system sits in a **partially completed** state. Three solution families exist:

| Strategy | When Appropriate | Trade-Offs |
|---|---|---|
| **Distributed transaction / 2PC** | Participants genuinely support the same protocol | Complex; depends on availability, coordinators, backends; standard HTTP cannot join |
| **Transactional outbox + idempotent consumers** | Update DB and emit events to external systems later | Delivery may repeat; consumers must deduplicate, state converges eventually |
| **Staging + manifest or saga/reconciliation** | Files, warehouses, multi-system APIs | Intermediate states exist; needs clear commit markers, retries/compensation |

Never assume every database, broker, and object store shares the same transaction model or isolation guarantees. A broker's **exactly-once** mechanism typically spans only broker messages and offsets joined to that transaction; external databases remain separate systems.

### Dual Targets: When One Branch Succeeds

Suppose an order inserted into the DB while sending `OrderReady` to the broker timed out. Simply rolling back **Java logic** and re-inserting the order with a new ID creates two orders in the DB. The safer pattern **persists both order and outbox intent in one DB transaction**, then a worker emits the outbox until broker confirmation per contract; consumers use stable message IDs to handle redeliveries.

When an already-emitted action is **irreversible**, like a third-party bank transfer, saga compensation is not simply "deleting a DB row." You may need an **offsetting ledger entry** or an independent idempotent refund API complying with audits and business regulations.

## 13. Transactional Outbox: Committing Emit Intent with Origin Data

The **transactional outbox** pattern addresses updating a DB **and** emitting a message to another system when DB and broker share no transaction.

### Protocol

```text
DB Transaction:
  [validate + dedup inbound operation]
  [update business state / projection]
  [INSERT outbox message with stable messageId]
  COMMIT
           |
           v
Background publisher reads unconfirmed outbox rows
  -> send to broker with stable messageId
  -> broker acks per contract
  -> mark outbox delivered in DB

If crash after broker ack before mark-delivered:
  -> message may be resent
  -> consumer MUST be idempotent
```

In this diagram, the "background publisher" is **a system component learners must build/operate themselves**; this lesson does not ask to spin up background jobs in the current session.

### Sample Outbox Schema

```sql
CREATE TABLE outbox_messages (
    message_id      TEXT PRIMARY KEY,
    aggregate_key   TEXT NOT NULL,
    event_type      TEXT NOT NULL,
    payload_json    JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at    TIMESTAMPTZ
);
```

When handling `PAYMENT_CAPTURED`, insert `business state` and `outbox_messages` **in one transaction**. `message_id` must stay stable by operation/aggregate version; never mint a fresh UUID per replay of the same effect. Multiple valid mutations on the same entity need distinct per-change IDs.

### Why Can Publishers Still Emit Duplicates?

```text
1. Publisher sends message M
2. Broker receives, returns ACK
3. Publisher crashes BEFORE delivered_at is saved
4. Restart -> sees M undelivered -> sends M a second time
```

An outbox ensures **emit intent is never forgotten after DB commit**, provided the outbox persists durably and publishers keep retrying. It **does not guarantee the broker sees only one delivery**; consumers/sinks still need inbox/idempotent updates.

If multiple publishers read the same outbox, use claims/leases or proper row locking; an expired lease does not automatically cancel an in-flight remote call. Combine versioned/fenced claims, stable-key retries, and proper commit-state tracking. When per-aggregate ordering is required, preserve `aggregateVersion`/sequences or partition locks; multiple concurrent publishers do not guarantee arrival order.

### Outbox Does Not Replace Workflow State

Marking `delivered_at` on an outbox row proves only that the publisher received **a broker-contract ACK**, not that downstream finished updating the warehouse or sending emails. When end-to-end confirmation is needed, maintain a **workflow ack** or per-message/operation consumer status tracking final results.

## 14. Transactional Inbox: Consumer Reprocessing Without Multiplying Effects

On the broker-receiving side, use the **inbox pattern**:

```text
Receive message M (at-least-once)
  |
  v
BEGIN DB TRANSACTION
  insert inbox marker (consumerName, messageId)
  if marker is new:
      apply business projection / state update
  if marker already exists:
      verify payload/version; do not re-apply
COMMIT
  |
  v
Ack broker / commit source offset
```

If crashing after DB commit before broker ACK, M redelivers; the durable marker prevents double-adding. If crashing before DB commit, both marker and effect roll back so retries apply once. **This is the consistency crux:** marker and effect must share **the same transaction**.

### Scoped Inbox per Consumer

One message may need to be processed **once per distinct consumer**. Keys like `(consumerName,messageId)` avoid global `messageId` collisions. If both `BillingProjection` and `FraudAnalytics` consume the same message, one consumer's marker must not block the other.

### Inbox Retention

Purging markers after 1 hour while the broker replays 7 days opens a duplication gap. Size retention for log retention, max offline outages, backfills, purges, and audit rules; if markers are purged, enforce **snapshots/cutoffs** protecting older operations. Never pick arbitrary TTLs just to shrink RAM/DB size while claiming infinite replay immunity.

## 15. Message Brokers: Scope-Limited Transactions

Suppose an application reads from one topic, transforms, and writes to another topic. Brokers like Kafka support transactional producers coordinating output writes and consumer offsets inside a transaction under compatible configurations and consumer contracts. This helps avoid **publishing output messages without committing input offsets inside the broker** under that protocol.

However:

- Broker transactions **do not automatically include** a PostgreSQL `UPDATE` or HTTP side effect.
- Consumers need matching isolation/visibility so they never read outputs from aborted transactions.
- Retries, rebalances, and producer-epoch fencing affect transactions; crash scenarios must be tested.
- One event can emit multiple records via `flatMap` or joins; "exactly-once effect" still depends on **output grain**.
- Durable broker transaction markers cannot fix **duplicate business events** where upstream producers emitted two distinct IDs for the same transaction.

When writing from streams to databases, use keyed/versioned idempotent sinks or DB inbox transactions; never rely on partition/offset IDs as permanent business keys if data can be **backfilled from another source**.

### Never Confuse Offset Order with Entity Update Order

Increasing offsets **within a partition** record broker storage order; they do not guarantee increasing event time or entity revisions when producers emit out-of-order or multiple writers update an entity. CDC sinks should enforce revisions/sequences, tombstones, and full after-image/delta contracts instead of "last worker arrival wins."

## 16. Object Storage, File Outputs, and Manifest Publication

For batch jobs writing multiple files or parts on object storage, idempotency is usually achieved by **separating data creation from data publication**:

```text
Input snapshot S1
  |
  +-> task 0: write staging/S1/part-000-v3
  +-> task 1: write staging/S1/part-001-v3
  +-> task 2: write staging/S1/part-002-v3
                     |
                     v
          validate count/checksum/version
                     |
                     v
      publish manifest S1 COMMITTED
                     |
                     v
      readers read parts ONLY from committed manifest
```

Part filenames should be deterministic by run/chunk/attempt or resolved by a commit protocol; **never let consumers scan every file in staging**, as artifacts from failed retries/attempts may linger there.

### What Milestone Constitutes "File Write Succeeded"?

Different semantics exist:

- Writing to `BufferedWriter` or uploading individual parts **is not** publishing a complete file.
- Closing streams or calling `flush` does not always equal `fsync`/power-loss durability on local filesystems.
- On object stores, follow **platform commit/conditional-put APIs, versions, ETags/checksums, and visibility semantics**.
- Renaming temp files to final paths can be atomic under certain filesystem conditions, **not automatically** across filesystems or on object stores.
- Manifests/commit markers give readers consistent output sets only when **all readers follow that protocol**.

With immutable versioned publishing, retrying the same run **detects the committed manifest, checks checksums**, and returns the prior receipt. If the same run key points to differing data, raise **CONFLICT** instead of silently overwriting a published snapshot.

### Backfills and Whole-Table Replacement

A backfill may emit a brand-new result version rather than appending rows to old snapshots. Publish `reportVersion=v2`, then flip the active pointer from v1 to v2 using an atomic/conditional metadata update. Updating the active pointer before all v2 parts are readable exposes missing data to readers. **Retain older versions for rollback** per retention and access rules.

## 17. Streaming Windows, CDC, and Joins: Idempotency Is Not Just Insert-Once

In streaming, valid outputs **often update multiple times**:

```text
Window [10:00,10:05):
  v1 INITIAL: 3 events, 5000 cents
  v2 UPDATE : 4 events, 8000 cents (late event)
  v3 FINAL  : 4 events, 8000 cents
```

A sink that "accepts only the first insert per window key and drops later writes" **is wrong** because it drops late updates. A sink that "appends every message and adds" is also wrong. Use **versioned UPSERTs**/changelogs:

```text
key = (tenant, customer, windowStart, windowEnd)
if incomingVersion > currentVersion:
    replace result atomically
else if incomingVersion == currentVersion:
    if payload equal -> REPLAY
    else -> CONFLICT
else:
    STALE; do not overwrite backward
```

### Entity Updates and DELETEs

For full after-images keyed by `entityId` and `revision`:

| Incoming Data | Handling |
|---|---|
| Newer revision | Apply new state, retract old contribution if needed |
| Older revision | STALE, do not overwrite backward |
| Same revision, same change ID/payload | REPLAY |
| Same revision, differing payload | CONFLICT |
| Newer DELETE revision | Remove entity visible state while retaining required tombstone/version fence |

**Tombstones are vital:** if DELETE revision 7 deleted an entity, a late-redelivered UPSERT revision 6 must never resurrect it. Purging all revision metadata immediately upon DELETE lets stale UPSERTs look like brand-new records.

For non-commutative deltas/patches, never keep only the highest revision and discard intermediates; handle gaps, replays, and ordered state transitions. Under temporal/as-of joins, retain reference versions to reproduce or revise historical contributions.

### Compensating Aggregates When Groups/Windows Shift

Suppose an order currently contributes `1000` cents to BOOK, and an update changes it to `1500` cents in MEDIA:

```text
sum[BOOK]  -= 1000
sum[MEDIA] += 1500
entityState[order] = new after-image/revision
```

These three logical mutations need **one consistency boundary** or a replayable/reconcilable changelog. Applying MEDIA then crashing before retracting BOOK inflates reports. Shared transactions, output changelogs tied to consistent keyed-state checkpoints, or explicit compensation are valid choices depending on runtime.

### N:M Joins and Output Identity

A purchase can match multiple valid reference rows in an N:M join. Keying output solely by `purchaseId` merges **genuine distinct matches**; use pair identities or another business-specified grain. Conversely, if an N:1 join hits duplicate dimension keys, do not "fix" it by picking a random row; that is a data contract violation to detect.

## 18. Distributed Execution: Concurrent Writers, CAS, and Fencing

In clusters, state ownership shifts during rebalances or rescaling:

```text
epoch 7: worker A owns partition P, writing v5
coordinator reassigns P
epoch 8: worker B owns P, wrote v6

worker A recovers from long pause, tries writing v5
-> sink must reject stale epoch/version.
```

Setting `isLeader=false` in A's RAM is insufficient, because A may pause and miss notifications. Sinks/state stores need **fencing tokens/owner epochs** or conditional writes to stop stale writers at commit boundaries. Across multiple partitions, track epochs and offsets/checkpoints per partition; avoid taking the largest offset and skipping unfinished partitions.

### Two Separate Conditions

1. **Ownership/fencing:** only the valid owner epoch can mutate protected state/outputs.
2. **Idempotency/business versions:** even for the right owner, replays and older revisions must never double-apply or regress state.

Fencing without event dedup still lets crashes inside a **new owner epoch** reprocess an event and double-credit money. Conversely, dedup markers without fencing let stale workers overwrite newer snapshots sharing `resultKey` when markers and outputs sit in separate consistency boundaries.

### Scope Limits of Distributed Transactions

Multi-node transaction protocols may require consensus/locking; during network partitions where ownership is ambiguous, strict invariants may force **refusing writes** rather than allowing dual owners. A TTL-based distributed lock does not prove an old remote task stopped. To strictly prevent stale writes, enforce epoch checks at the authoritative write target.

## 19. Backpressure, Quotas, and Retention Are Part of Result Guarantees

Results cannot stay correct if retry queues, outboxes, idempotency markers, or uncommitted state grow unboundedly. Yet "drop when RAM fills" breaks committed contracts. Define quotas and saturation behavior:

| Resource | Appropriate Limit | When Limit Reached |
|---|---|---|
| In-flight sink writes | `maxInFlightRequests`, connection limits | Wait/backpressure or return retryable rejection |
| Pending task queue | Item count + bytes + wait age | Pause source, hold durable offsets/retries |
| Unsent outbox | Message count, bytes, oldest age | Alert, throttle producers, scale publishers within order scope |
| Inbox/dedup state | Marker count, bytes, retention | Archive/purge only past proven replay horizon |
| Window/keyed state | Key cardinality, window TTL, checkpoint bytes | Evict after valid expiry; never drop windows still owing late updates |
| Pending joins | Per-key count/bytes, event-time deadline | Backpressure, spill, unmatched/correction path |
| Batch staging outputs | Disk/object quota, chunk attempts | Fail safely, clean old attempts post-commit marker |
| UNKNOWN_COMMIT requests | Unreconciled count, age | Reconcile/idempotent retry; never resend unboundedly |

### Concurrency Caps on Async Sinks

A `Semaphore(20)` limits **in-flight pending requests** only if permits are held **until stages truly complete per protocol**. Calling `writeAsync()` and releasing the permit immediately lets remote requests exceed 20 despite few Java threads.

Moreover, a client-side future timeout can fire while the server **is still running the request**. Strict remote caps require confirmed cancellation or server-side leases/tracking plus `UNKNOWN` outcome handling. Never equate "Java task timed out" with "external effect rolled back."

### Retries Can Cause Load Storms

Suppose a sink commits 1,000 ops/sec yet receives 1,200 new/sec plus 300 retries/sec. Backlogs surge; spawning more retry threads does not magically raise downstream capacity. Instead:

- Enforce **retry budgets** with backoff/jitter.
- Reuse **stable operation IDs**, never minting new IDs per attempt.
- Apply **rate limits + concurrency caps + bounded queues** at downstream boundaries.
- Classify permanent errors (bad schema, same-ID conflict) so they aren't retried fruitlessly.
- Monitor uncommitted message age, checkpoint slowdowns, and outbox depth.
- Use circuit breakers when dependencies degrade, with controlled probing/recovery.

**Under sink overload, checkpoints/acks must never overtake unpersisted events.** If sources cannot pause and durable buffers are exhausted, failing cleanly while preserving source replay beats silent data loss.

## 20. Observability and Reconciliation: Measure Committed Progress

| Metric | Meaning and Action |
|---|---|
| `input_delivery_attempts` | Deliveries received, including replays |
| `unique_business_events` | Distinct business events accepted by identity |
| `sink_write_attempts` | Write requests dispatched to sink |
| `sink_committed_operations` | **Operation keys** effectively committed |
| `sink_replay_hits` | Retries returning cached receipts without re-applying effects |
| `sink_payload_conflicts` | Same key with differing content; investigate source/version |
| `sink_unknown_commit_outcomes` | Ambiguous commit outcomes from timeouts/network drops |
| `dedup_marker_entries` / `marker_oldest_age` | Idempotency retention health |
| `checkpoint_lag` / `source_offset_lag` | Unresolved input backlog |
| `outbox_pending_count` / `outbox_oldest_age` | Emit intents awaiting contracted ACK |
| `inbox_duplicate_count` | Redelivered messages handled without new effects |
| `stale_version_writes` / `fenced_writes` | Stale workers/revisions blocked from overwriting |
| `window_retractions` / `late_updates` | Output changes caused by late events or corrections |
| `partial_chunk_commits` | Incomplete chunk writes needing reconciliation |
| `sink_ack_latency_p95` / `backpressure_duration` | Real performance at commit boundary |
| `reconciliation_mismatches` | Sink results diverging from snapshot/reference recomputation |

### Never Treat Attempted as Committed

A pipeline receiving 1,000 attempts—100 replays, 20 invalid, and 880 valid originals—**does not automatically** yield 1,000 sink effects. If those 880 events group into 50 buckets, output grain is also not 880 rows. Track **deliveries, unique valid events, committed operations, and effective results** as separate quantities.

To reconcile numbers:

1. Pin **identical snapshots/cutoffs** across source, references, and transforms.
2. Define event identity/dedup, currencies, nulls, and time policies.
3. Compute a **reference batch** at the exact target grain, verifying counts, sums, and versions.
4. Compare against the sink by **business/result key** and latest state—never sum every UPDATE/retry in audit logs.
5. Isolate mismatches across missing inputs, duplicate effects, stale versions, join fan-outs, partial commits, and late corrections.
6. Retain commitRefs/checksums/manifests so discrepancies can be located and fixed idempotently.

### Invariant Relating Effort and Effects

In an observation window where every attempt is classified exactly once:

\[
\mathrm{attempts}=
\mathrm{accepted}+\mathrm{rejected}
\]

holds only if buckets are disjoint, share the same scope/cutoff, and never double-count an attempt across state transitions. An attempt accepted into a queue **has not necessarily** produced a committed effect; it may still be pending. Across replays, one committed effect can correspond to many attempts. Never enforce **`committed=attempts`** as a completeness check.

## 21. Test Matrix: Injecting Faults Right at Commit Boundaries

Tests running once on healthy networks miss the nastiest bugs: **commits succeeding while clients think they failed**, or **progress advancing while outputs never persisted**.

| Test Case | Setup | Mandatory Result |
|---|---|---|
| First-time operation | `K1` + payload A | APPLIED once |
| Retry same key/payload | Resend `K1` + A repeatedly | REPLAY/cached receipt; state unchanged |
| Same key, differing payload | `K1` + B | CONFLICT, never arbitrarily picks new |
| Two events, same amount | `K1` and `K2` both +1000 | Both apply; never dedup by amount |
| Two workers, same key | Send `K1` concurrently across threads/nodes | Unique constraint/transaction applies once |
| Amount overflow | Sum exceeds `long/BIGINT` | Transaction rolls back; marker unrecorded |
| Crash before sink | Compute in RAM then kill | Replay; zero dropped data |
| Timeout with unknown outcome | Server commits then drops connection | Retry same key / query marker; never add twice |
| Sink commit before checkpoint | Kill after sink ACK | Idempotent replay, zero doubled output |
| Checkpoint before sink | Simulate flawed ordering | Test demonstrates data-loss risk; reject design |
| Partial chunk | Only 73/100 outputs exist | Do not checkpoint whole chunk; reconcile missing |
| Shared DB transaction | Fail after marker insert before balance update | Roll back both; retry applies once |
| Same-version window output | Resend v2 | Do not append or duplicate |
| Stale window output | v3 arrives before v2 | v2 does not regress v3 |
| Same version, differing payload | v2(A) and v2(B) | CONFLICT |
| Late update | INITIAL → UPDATE → FINAL | State table reflects only accurate latest total |
| DELETE then stale UPSERT | DELETE v7, receive UPSERT v6 | Tombstone prevents resurrection |
| N:M join | One purchase matches multiple dimension rows | Pair-keyed idempotency preserves all matches |
| Outbox crash after broker ACK | Sent, unmarked delivered | May resend, yet inbox prevents double-apply |
| Inbox crash before DB commit | Marker and projection uncommitted | Retry processes normally |
| Inbox crash after DB commit | Broker offset uncommitted | Redelivery does not double projection |
| Mixed reference snapshots | Worker A uses v1, B uses v2 | Fail/rollback or version outputs per policy; never mix silently |
| Unpublished manifest | Staging parts uploaded, marker absent | Consumers do not see incomplete output |
| Two attempts, same chunk | Speculative execution/retry | One effective part/commit |
| Stale worker post-rebalance | Epoch 7 writes after epoch 8 | Fencing/conditional write blocks stale owner |
| Too-short marker retention | Replay event after marker purge | Exposes gap; requires retention/snapshot protection |
| Backpressure | Slow sink, full queue | Inputs remain un-acked, retried or safely failed |

### Testing Boundaries in Java 17

`OperationKey`, `BalanceKey`, `CreditCommand`, and `InMemoryIdempotentCredit` from Section 9 can drive deterministic checks:

```java
import java.util.concurrent.CompletableFuture;

InMemoryIdempotentCredit credits = new InMemoryIdempotentCredit();
OperationKey key = new OperationKey("T1", "CREDIT", "operation-77");
BalanceKey balanceKey = new BalanceKey("T1", "C77");
CreditCommand first = new CreditCommand(key, balanceKey, 500L);

// Simulate caller resending after missing the prior receipt.
ApplyReceipt applied = credits.apply(first);
ApplyReceipt retry = credits.apply(first);
if (applied.kind() != OutcomeKind.APPLIED
        || retry.kind() != OutcomeKind.REPLAY
        || credits.balanceOf(balanceKey) != 500L) {
    throw new AssertionError("Retry doubled the credit");
}

// Two concurrent callers try applying the same operation key.
OperationKey concurrentKey =
    new OperationKey("T1", "CREDIT", "operation-78");
CreditCommand concurrent =
    new CreditCommand(concurrentKey, balanceKey, 700L);

var a = CompletableFuture.supplyAsync(
    () -> credits.apply(concurrent)
);
var b = CompletableFuture.supplyAsync(
    () -> credits.apply(concurrent)
);
ApplyReceipt ar = a.join();
ApplyReceipt br = b.join();
if (credits.balanceOf(balanceKey) != 1200L
        || credits.uniqueOperations() != 2
        || (ar.kind() == OutcomeKind.APPLIED
            ? 1 : 0)
         + (br.kind() == OutcomeKind.APPLIED
            ? 1 : 0) != 1) {
    throw new AssertionError("Concurrent idempotency failed");
}
```

**Note:** `synchronized` verifies coordination between tasks inside **one running JVM**, never replacing unique constraints, transactions, or multi-worker fencing. Production verification must use real databases, concurrent transactions, process kills at commit boundaries, timeouts during committed writes, restarts from old offsets, and post-test target reconciliation.

### Simulating Commit Followed by Lost ACK

A realistic test harness should support:

```text
1. Send operation K with stable payload P.
2. Sink executes a real commit (DB transaction or commit marker).
3. Test proxy drops response so client observes timeout.
4. Caller retries identical K/P.
5. Sink returns receipt of prior commit, DOES NOT re-apply.
6. Verify business state + processed marker + audit log.
```

If retry returns a different receipt or increments totals, idempotency is broken. If the client changes the operation ID on timeout, the test must flag a caller contract violation. Also inject faults **mid-commit**, since client timeouts there can legitimately correspond to either commit or rollback.

## 22. Decision Matrix for Choosing Write Mechanisms

| Situation | Usually Suitable Choice | Conditions and Limits |
|---|---|---|
| Single keyed/versioned state table | Conditional UPSERT/CAS | Needs stable result keys/versions and same-version conflict checks |
| Balance increment + marker in one DB | Transaction + unique inbox marker | Marker and side effect must share one transaction |
| Output and checkpoint in same DB | One transaction with conditional checkpoint update | Pin snapshot, check affected rows and error branches |
| DB must emit events to broker | Transactional outbox + idempotent consumer | Deliveries can repeat; publisher retries + consumer inbox |
| Broker→broker with transaction support | Broker transaction/offset protocol | Covers only broker scope and compatible consumer isolation |
| Kafka/broker→DB | Inbox/idempotent DB sink + post-commit offsets | Broker offsets sit outside DB transactions; retries occur |
| Multi-file/part batch writes | Staging + manifest publish + immutable versions | Readers view only committed manifests; clean failed attempts |
| Partner HTTP API | API idempotency keys + status lookup | Client alone cannot create atomicity without provider support |
| Transfers across two non-shared-tx systems | Saga/ledger/reconciliation per contract | Compensation is new business work, not magic rollback |
| Stream windows with late updates | Versioned UPSERT or changelog/retraction | Never drop UPDATE after INITIAL; never sum all versions |
| Distributed keyed outputs | Version guards + owner-epoch fencing + checkpoints | Blocks stale owners and replays; doesn't fix wrong join grain |

### What If the Receiver Does Not Support Idempotency?

You cannot promise **exactly-once effects** across an API lacking transactions, idempotency keys, result queries, or ways to distinguish committed calls on timeout. Ways to **reduce risk**:

- Durably persist operation intent first; send once, then reconcile via partner status if available.
- Separate `PENDING`, `CONFIRMED`, and `UNKNOWN` states; never retry blindly.
- For compensatable side effects, design independent compensating operations with IDs and audits.
- Where business tolerates bounded loss or duplication, declare **at-most-once or at-least-once** rather than claiming exactly-once.
- Switch to a sink/provider offering proper idempotency/transactions if zero duplicate effects is mandatory.

Never **fake idempotency** with client-side `synchronized`; it fails on client crashes, multi-process deployments, network drops, and remote commits.

## 23. Checklist Before Declaring Result Guarantees

1. **What is the "once" unit?** Delivery, event, operation, entity revision, window result, join match, or chunk?
2. **Idempotency keys** properly scoped by namespace, tenant, operation type, and stable IDs across retries and backfills?
3. **Canonical payloads and conflict policies** distinguish same-key/same-content from same-key/different-content?
4. **Markers and business effects** share one transaction when operations are not naturally idempotent?
5. **Transaction scope** explicitly stated: DB, broker, or object store—without overclaiming across HTTP/multi-sinks?
6. **Output keys/grain** fit 1:1 maps, groups, windows, CDC, and N:M joins?
7. **UPSERT version guards** block stale updates and detect same-version conflicts? Do versions survive replays/restores?
8. **DELETE/tombstones** retain enough revision fences so stale updates never resurrect deleted entities?
9. **Late updates/retractions** replace/adjust prior totals rather than appending as new transactions?
10. **Checkpoints/offsets** advance only past safely resolved inputs, including mandatory rejected branches?
11. **Commit outcome timeouts** use `UNKNOWN`, marker lookups, or same-key retries rather than treating timeouts as rollbacks?
12. **Partial chunk writes** roll back or reconcile rather than declaring the whole chunk done?
13. **Multi-sink systems** use outbox/inbox, genuine shared transactions, or sagas/reconciliation?
14. **File/object outputs** use staging, versions, checksums, manifest commits, and reader isolation to committed data?
15. **Distributed execution** uses CAS, unique constraints, owner epochs/fencing, and state migration across rebalances?
16. **Retention** of idempotency markers, tombstones, snapshots, and outboxes spans contracted replay/retry/backfill windows?
17. **Resources/backpressure** cap in-flight items, queues, bytes, state, pending joins, and retry budgets without silent drops?
18. **Observability/reconciliation** distinguishes attempted, accepted, committed, replayed, conflict, and unknown outcomes?
19. **Failure testing** kills post-commit pre-checkpoint, simulates missing ACKs, concurrent duplicate writes, outbox replays, mixed versions, and rescaling?
20. **Exactly-once scope** accurately documented with backend/source/sink proof rather than relying on framework/API buzzwords?

**Conclusion:** a trustworthy sink is more than `save()` returning success. For DATA_PROCESSING workloads read, normalized, filtered, joined, grouped, and aggregated across batch, streaming, or distributed pipelines, explicitly define **effect grain**, **stable idempotency keys**, **replay vs. conflict distinction**, **atomic transaction boundaries**, and **safe progress-advancement triggers**. Conditional UPSERTs fit versioned state tables; transactions + dedup markers protect non-idempotent increments; transactional outbox/inbox bridges systems that redeliver; staging/manifests protect file publication; and fencing plus checkpoints protect ownership handoffs. Only by proving these boundaries across replays, timeouts, crashes, and reconciliation can a system commit **one effective result per unit within its defined scope** without silently losing or multiplying outputs.
