# Scope of Exactly-Once Guarantees (exactly-once)

A pipeline receives order events from a message broker, normalizes product codes, filters out invalid records, joins a reference table, and aggregates daily revenue. After writing event `E-204`'s amount to the database, the worker loses connection before acknowledging progress to the broker. Upon restart, the broker resends `E-204`. If the worker executes `total = total + amount` again, the report inflates incorrectly. If the worker acknowledges the event **before** the database write succeeds and crashes, the event's amount can be lost.

These scenarios lead to the question: **"Exactly once" means exactly once *where*?** On the network, in code, in processor state, in a single database table, or across the entire chain of effects on external systems?

In the **Result Guarantees** chapter of the **DATA_PROCESSING** module, this lesson explains the **scope** and conditions required to claim *exactly-once*. We connect this to normalization, filtering, transformation, deduplication, grouping, joining, and aggregation using Java Collections/Stream API, while analyzing batch, streaming, distributed processing, state, time windows, backpressure, failures, replay, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **at-most-once**, **at-least-once**, and **exactly-once** by observable results/effects without confusing them with code execution counts.
2. Specify **guarantee boundaries**: sources, operator state, source progress, sink transactions, and external side effects.
3. Analyze crash points across **reading, transformation, writing results, checkpointing, and acking** to pinpoint risks of loss or double counting.
4. Explain the roles of **atomic commits**, transactions, idempotency keys, deduplication, and consistent checkpoints.
5. Identify what message-broker or streaming-framework transaction mechanisms **can** guarantee versus what they **cannot automatically guarantee** in other databases or APIs.
6. Read a PostgreSQL + Java 17 JDBC example that updates **source progress and aggregates in a single transaction**.
7. Apply contracts to batch, windowed streaming, joins, retractions, late data, and logic changes.
8. Design a failure-testing matrix and reconcile final results after retries, restarts, or rescaling.

## 2. Distinguishing One Execution from One Effective Result

Consider an event with a stable identity:

```text
Event:
  eventId      = E-204
  category     = PHONE
  currency     = USD
  amountCents  = 1200

Expected business effect:
  PHONE/USD increases by exactly 1200 cents due to E-204
```

After a crash, code may run:

```text
Attempt 1: read E-204 -> compute -> write result -> lose ACK
Attempt 2: read E-204 -> check already committed -> skip duplicate write
```

The event **was read and computed twice**, yet **the durable effect on the totals table occurred once**. This is the practical meaning of **exactly-once effect** for this aggregation.

### Two Claims Not to Conflate

| Statement | Can It Hold? | Why? |
|---|---|---|
| "The callback processes each event physically once" | Cannot be assumed | Retries/replays can invoke callbacks repeatedly |
| "Each valid event contributes once to committed results" | Yes, with proper mechanisms | Relies on transactions/idempotency and event identity |
| "A message is delivered to the consumer exactly once" | Protocol-dependent | Delivery, processing, and commit are distinct boundaries |
| "Framework checkpoint succeeded so emails were sent only once" | **Does not follow** | Email sits outside the state/checkpoint transaction |
| "With exactly-once, total revenue is guaranteed accurate" | **False** | Join fanout bugs, currency mixing, wrong mappings, or bad inputs still yield wrong results |

**Exactly-once is a contract on effects within a stated scope**, not magic preventing lines of code from re-running, preventing business bugs, or pulling every external system into one transaction.

## 3. Three Common Processing Semantics

Suppose a sink increments a total upon receiving an event:

| Semantics | Interpretation of Effects | Primary Risk |
|---|---|---|
| **At-most-once** | An event may produce no effect; if it does, at most once under the chosen mechanism | Lost events on failure |
| **At-least-once** | Valid events are retried to eventually take effect if source/target stay available and retries succeed | May produce effects multiple times |
| **Exactly-once effect** | Each valid event has one committed effect within a **defined scope**, provided operational assumptions hold | Must coordinate source progress, state, sink, and identity |

"At-least-once" does not mean networks or targets will succeed *regardless of any catastrophe*. Source retention, timeouts, permanent errors, invalid data, and retry limits can stop an event from completing. These terms describe how **duplication or loss is handled across retries in a conditional model**, not substitutes for SLAs and error policies.

### 3.1. At-Most-Once: Acknowledge Before Effect Completion

```text
1. Read E-204 from source
2. Ack/commit offset at source
3. Process and write database
4. Crash between step 2 and step 3

=> Source may not resend E-204.
=> Missing 1200 cents contribution.
```

The upside is avoiding some forms of redelivery; the downside is potential result loss. It may fit loss-tolerant telemetry, yet is unsuitable when every transaction must reconcile.

### 3.2. At-Least-Once: Acknowledge Only After Sink Write

```text
1. Read E-204
2. Write database: total += 1200
3. Crash before acking offset
4. Source resends E-204
5. Write database: total += 1200 again

=> Risk of counting 2400 instead of 1200.
```

This reduces the risk of dropping records when replayable, yet requires **idempotency/dedup** at the proper scope so effects do not double.

### 3.3. Exactly-Once Effect: Tying Results and Progress Together

The goal is preventing durable states such as:

- **Progress moved past E-204** while **effect never committed**.
- **Effect already committed** and replay **adds the effect again**.

One way inside the **same transactional database** is writing both a processed marker and the result **within one transaction**. After commit, the same `eventId` must not produce a second effect. On rollback, neither the marker nor the result is published.

## 4. Draw Guarantee Boundaries Before Saying "End-to-End"

A pipeline:

```mermaid
flowchart LR
    A[Source broker or file] --> B[Source connector]
    B --> C[Normalize + Filter]
    C --> D[Dedup / Join / Window State]
    D --> E[Transactional sink]
    E --> F[Report or result table]
    D --> G[External API / email / webhook]
    H[Checkpoint + source positions] -.-> B
    H -.-> D
    I[Commit protocol] -.-> E
```

If a framework guarantees `D`'s checkpoint stays consistent with `B`'s read positions, that **is not enough** to assert that API call `G` and database transaction `E` also committed exactly once.

### 4.1. Which Scope Is Being Discussed?

| Scope | Verification Question |
|---|---|
| **Source delivery** | On crash, are events replayed? Where are offsets/acks managed? |
| **Operator state** | Do `HashMap`, keyed state, timers, and watermarks restore to the right snapshot? |
| **Internal results** | Can a partial aggregate or join pair be applied multiple times after retries? |
| **In-transaction sink** | Do progress and target data commit/rollback together? |
| **Out-of-transaction sink** | Are there idempotency keys, fencing, dedup, or separate confirmation mechanisms? |
| **Result readers** | Can consumers see staged results, aborted transactions, or stale revisions? |
| **Final business effects** | Can emails/charges/API calls fire twice even if the report table is right? |

A design must state **the source of truth**, **identities**, **transaction start and end**, **recovery path**, **ID scope**, and **side effects excluded from the guarantee**.

### 4.2. "Once" for Which Records?

Suppose a source contains events:

```text
E-204: OrderPlaced
E-204: identical redelivery from retry
E-205: OrderCorrected with updated amount
```

A resent `E-204` should contribute once. Yet `E-205` is a **valid correction event** that may need to retract the old contribution and apply the new one. Never treat every event sharing `orderId` as a duplicate.

**Business key**, **event ID**, **revision**, **source partition/offset**, and **idempotency key** are distinct concepts. Define them before creating unique constraints or dedup tables.

## 5. Crash-Point Matrix

Consider processing a single event:

```text
read -> normalize -> update state -> write sink -> commit -> ack
```

| Crash Point | What May Remain | Condition to Avoid Loss/Double Count |
|---|---|---|
| Before reading event | No effect | Source still retains event and allows re-reading |
| After reading, before computing | Data in RAM | Replayable, no successful ack yet |
| Mid-way updating state | Possible partial state | Checkpoints/transactions exclude half-finished updates |
| After RAM update, before sink write | Non-durable RAM state | Restore state and source position consistently |
| After sink write, before writing marker | Sink may hold effect | Shared transaction or idempotent retry |
| After writing marker, before sink write | Progress ahead of effect | Disallow committing markers alone |
| After transaction commit, before source ACK | Durable effect, source may replay | Replay must skip using committed progress/ID |
| After source ACK | Source no longer resends per progress | Effect must already be durable per contract |
| Sink timeout with unknown commit status | Ambiguous result at client | Query by idempotency key/transaction ID; never add blindly |

An **especially dangerous boundary** lies between **two systems without a shared transaction**: broker and database, database and email service, or two separate databases. Calling two APIs in sequence does not create atomicity between them.

## 6. Atomicity, Idempotency, and Dedup Are Distinct Tools

### 6.1. Atomicity: All or Nothing

A transaction updating:

```text
1. INSERT processed_event(eventId)
2. UPDATE category_total
3. UPDATE consumer_progress
COMMIT
```

If all three reside in **the same transactional database** and transactions are used properly, a failure before commit rolls back all three. On commit, all three states become visible together under the database's isolation and durability rules.

If step 2 sends an external HTTP request, rolling back the database **does not undo that HTTP request**. The transaction covers only database tables, not external effects.

### 6.2. Idempotency: Repeating Once or Many Times Yields the Same Effect

Example for a window total:

```text
Not idempotent:
  UPDATE report SET total = total + 1200

Can be idempotent:
  UPSERT report[windowKey, revision] = completeNewValue
```

Yet an `UPSERT` alone does not guarantee correctness. If an older retry with `revision=4` runs after a newer `revision=5` and overwrites `total`, the final result is still wrong. You need **version/compare-and-set rules** or transactions accepting only valid revisions.

An API with an idempotency key also requires a **key retention contract**: if the key expires while replay is still possible, an old operation could execute again after retention expiry.

### 6.3. Dedup: Recognizing Already-Applied Messages

A table with a unique key:

```sql
CREATE TABLE processed_events (
    event_id TEXT PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

This is only **the event-recognition idea**, not a complete architecture. An ID table prevents re-applying events only when **writing the ID and writing the effect share the same transaction**. If separated:

```text
Write eventId first -> crash before effect => may lose effect
Write effect first  -> crash before eventId => may double effect
```

Never use an in-RAM `HashSet` as durable dedup proof across restarts. And never use a Bloom filter to drop critical transactions: false positives can mistake new events for already-processed ones.

## 7. Transaction Combining Source Progress and Output

A notable pattern puts **source processing progress** and **output results** in **the same database**:

```mermaid
flowchart TD
    A[Receive batch sorted by source offset] --> B[BEGIN transaction]
    B --> C[Lock progress row for source partition]
    C --> D[Event already committed by offset / eventId?]
    D -->|Already committed| E[Do not add effect again]
    D -->|New| F[Insert processed_event + update totals]
    E --> G[Update next_offset]
    F --> G
    G --> H{All updates valid?}
    H -->|Yes| I[COMMIT progress + effect together]
    H -->|No| J[ROLLBACK everything]
    I --> K[ACK source when appropriate]
    J --> L[Retry / quarantine per policy]
```

If the client dies right after `COMMIT` but before source `ACK`, the source may resend the batch. The next run reads **committed progress** and skips re-adding effects. If the transaction rolls back, neither progress nor effects committed, allowing safe replay.

Conditions for this model to hold:

- The source remains replayable long enough, and snapshots/record identities do not mutate outside the contract.
- Progress represents a **fully processed input prefix**, not the highest offset seen among unfinished tasks.
- Effects and progress share a transaction with adequate isolation/durability, in the same database or a system with a suitable commit protocol.
- Concurrency across multiple consumers/attempts on the same partition is controlled.
- Records carry stable IDs and proper dedup/revision rules.
- Source ACK **never precedes** durable result persistence.
- Downstream readers query results under suitable isolation levels, never treating uncommitted data as final.

## 8. Practical SQL: Projection with Progress and Effects in One Transaction

This example uses **PostgreSQL**. We maintain a *projection* aggregating revenue by `(currency, category)`. Per-source-partition progress and the processed-ID ledger reside **in the same PostgreSQL database** as the totals.

### 8.1. Schema

```sql
-- Committed progress per partition per projection.
CREATE TABLE projection_progress (
    projection_id      TEXT NOT NULL,
    source_partition   TEXT NOT NULL,
    next_offset        BIGINT NOT NULL CHECK (next_offset >= 0),
    PRIMARY KEY (projection_id, source_partition)
);

-- Record proving an event contributed to the projection.
CREATE TABLE projection_events (
    projection_id      TEXT NOT NULL,
    event_id           TEXT NOT NULL,
    source_partition   TEXT NOT NULL,
    source_offset      BIGINT NOT NULL CHECK (source_offset >= 0),
    currency           TEXT NOT NULL,
    category           TEXT NOT NULL,
    amount_cents       BIGINT NOT NULL,
    PRIMARY KEY (projection_id, event_id),
    UNIQUE (projection_id, source_partition, source_offset)
);

-- Results maintained in the same transaction.
CREATE TABLE projection_totals (
    projection_id      TEXT NOT NULL,
    currency           TEXT NOT NULL,
    category           TEXT NOT NULL,
    event_count        BIGINT NOT NULL CHECK (event_count >= 0),
    total_cents        BIGINT NOT NULL,
    PRIMARY KEY (projection_id, currency, category)
);
```

**ID scope:** `(projection_id, event_id)` must uniquely identify **one immutable event**. If an event is amended via a revision, emit a new correction event with an explicitly defined ID/revision and **retract/correction** logic rather than overwriting old data under the same ID and treating it as a duplicate.

**Progress scope:** this learning example uses a simulated source with **contiguous** offsets `0,1,2,...` per partition. Real sources like Kafka can exhibit **offset gaps** due to compaction, control records, aborted transactions, or custom read filtering; never apply this example's "new offset must always equal next_offset" rule blindly to every Kafka topic. For real sources, an adapter must define a contract for the **prefix of readable records** and corresponding progress.

### 8.2. Writing Results When `eventId` Is Unseen

Inside a transaction, the logical flow:

```sql
-- 1. Create/lock progress by (projection_id, source_partition).
-- 2. Verify source offset and compute processed prefix.

-- 3. Attempt to insert event into ledger by unique key.
INSERT INTO projection_events (
    projection_id, event_id, source_partition, source_offset,
    currency, category, amount_cents
)
VALUES (
    'sales-v1', 'E-204', 'sales-0', 0,
    'USD', 'PHONE', 1200
)
ON CONFLICT (projection_id, event_id) DO NOTHING;

-- 4. ONLY IF step 3 inserted exactly one row:
INSERT INTO projection_totals (
    projection_id, currency, category, event_count, total_cents
)
VALUES ('sales-v1', 'USD', 'PHONE', 1, 1200)
ON CONFLICT (projection_id, currency, category)
DO UPDATE SET
    event_count = projection_totals.event_count
                  + EXCLUDED.event_count,
    total_cents = projection_totals.total_cents
                  + EXCLUDED.total_cents;

-- 5. Update partition progress (not shown in this short SQL snippet).
-- 6. COMMIT all within the same transaction.
```

The SQL above **illustrates ordering**; step 4 must depend on the number of rows **actually inserted** in step 3. If the event already existed, **do not** update totals again. The Java example below implements that condition and updates progress.

Never cram all historical work into one giant unbounded transaction. Commit **well-bounded small batches**, measuring lock duration, WAL, contention, latency, and retryability.

## 9. Java 17 + JDBC: Effects and Progress in One Transaction

The complete example below uses Java 17 and JDBC. It requires a database with the three tables from Section 8, a compatible PostgreSQL JDBC driver, and connection environment variables at runtime. It illustrates consuming **a partitioned source with contiguous offsets**, focusing on atomicity and idempotency rather than being a full Kafka consumer.

Each event has an immutable `eventId`, `offset`, `currency`, `category`, and `amountCents`. Producers/adapters must ensure a partition's records are delivered completely by offset without skipping unprocessed records.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public class ExactlyOnceScopeJdbcDemo {
    record Event(
            String eventId,
            long offset,
            String currency,
            String category,
            long amountCents
    ) {}

    static void validate(Event event) {
        Objects.requireNonNull(event, "event");
        if (event.offset() < 0 || event.offset() == Long.MAX_VALUE
                || event.eventId() == null
                || !event.eventId().matches("[A-Za-z0-9_-]+")
                || event.currency() == null
                || !event.currency().matches("[A-Z]{3}")
                || event.category() == null
                || !event.category().matches("[A-Z0-9_-]+")) {
            throw new IllegalArgumentException(
                    "Event missing valid identity/offset/category");
        }
    }

    static long lockProgress(
            Connection db, String projection, String partition
    ) throws SQLException {
        try (PreparedStatement insert = db.prepareStatement(
                "INSERT INTO projection_progress "
                + "(projection_id, source_partition, next_offset) "
                + "VALUES (?, ?, 0) ON CONFLICT DO NOTHING")) {
            insert.setString(1, projection);
            insert.setString(2, partition);
            insert.executeUpdate();
        }

        try (PreparedStatement select = db.prepareStatement(
                "SELECT next_offset FROM projection_progress "
                + "WHERE projection_id=? AND source_partition=? "
                + "FOR UPDATE")) {
            select.setString(1, projection);
            select.setString(2, partition);
            try (ResultSet rs = select.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Missing progress");
                }
                return rs.getLong(1);
            }
        }
    }

    static void verifySameEvent(
            Connection db, String projection, Event event
    ) throws SQLException {
        try (PreparedStatement select = db.prepareStatement(
                "SELECT currency, category, amount_cents "
                + "FROM projection_events "
                + "WHERE projection_id=? AND event_id=?")) {
            select.setString(1, projection);
            select.setString(2, event.eventId());
            try (ResultSet rs = select.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Missing dedup row");
                }
                if (!rs.getString(1).equals(event.currency())
                        || !rs.getString(2).equals(event.category())
                        || rs.getLong(3) != event.amountCents()) {
                    throw new SQLException(
                            "Same eventId with changed payload");
                }
            }
        }
    }

    static void applyIfNew(
            Connection db,
            String projection,
            String partition,
            Event event
    ) throws SQLException {
        int inserted;
        try (PreparedStatement insert = db.prepareStatement(
                "INSERT INTO projection_events "
                + "(projection_id, event_id, source_partition, "
                + "source_offset, currency, category, amount_cents) "
                + "VALUES (?, ?, ?, ?, ?, ?, ?) "
                + "ON CONFLICT (projection_id, event_id) DO NOTHING")) {
            insert.setString(1, projection);
            insert.setString(2, event.eventId());
            insert.setString(3, partition);
            insert.setLong(4, event.offset());
            insert.setString(5, event.currency());
            insert.setString(6, event.category());
            insert.setLong(7, event.amountCents());
            inserted = insert.executeUpdate();
        }

        if (inserted == 0) {
            // ID marker exists -> ensure another event isn't
            // reusing the same ID. Do not add revenue twice.
            verifySameEvent(db, projection, event);
            return;
        }

        try (PreparedStatement upsert = db.prepareStatement(
                "INSERT INTO projection_totals "
                + "(projection_id, currency, category, "
                + "event_count, total_cents) "
                + "VALUES (?, ?, ?, 1, ?) "
                + "ON CONFLICT (projection_id, currency, category) "
                + "DO UPDATE SET "
                + "event_count = projection_totals.event_count "
                + "+ EXCLUDED.event_count, "
                + "total_cents = projection_totals.total_cents "
                + "+ EXCLUDED.total_cents")) {
            upsert.setString(1, projection);
            upsert.setString(2, event.currency());
            upsert.setString(3, event.category());
            upsert.setLong(4, event.amountCents());
            upsert.executeUpdate();
        }
    }

    static void saveProgress(
            Connection db, String projection, String partition,
            long nextOffset
    ) throws SQLException {
        try (PreparedStatement update = db.prepareStatement(
                "UPDATE projection_progress SET next_offset=? "
                + "WHERE projection_id=? AND source_partition=?")) {
            update.setLong(1, nextOffset);
            update.setString(2, projection);
            update.setString(3, partition);
            if (update.executeUpdate() != 1) {
                throw new SQLException("Lost progress row");
            }
        }
    }

    static void processPartition(
            String url, String user, String password,
            String projection, String partition,
            List<Event> input,
            boolean failBeforeCommit
    ) throws SQLException {
        if (projection == null || projection.isBlank()
                || partition == null || partition.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid projection/partition");
        }

        List<Event> ordered = new ArrayList<>(input);
        for (Event event : ordered) {
            validate(event);
        }
        ordered.sort(Comparator.comparingLong(Event::offset));

        // Each processing run uses its own connection/transaction.
        try (Connection db = DriverManager.getConnection(
                url, user, password)) {
            db.setAutoCommit(false);
            try {
                // FOR UPDATE protects same-partition progress
                // against concurrent worker commits.
                long next = lockProgress(db, projection, partition);

                for (Event event : ordered) {
                    if (event.offset() < next) {
                        continue; // Offset already committed previously.
                    }
                    if (event.offset() != next) {
                        throw new IllegalStateException(
                                "Source missing offset: " + next);
                    }

                    applyIfNew(db, projection, partition, event);
                    next = Math.addExact(next, 1L);
                }

                saveProgress(db, projection, partition, next);

                if (failBeforeCommit) {
                    throw new IllegalStateException(
                            "Injected crash BEFORE COMMIT");
                }

                // Effect + dedup marker + progress commit together.
                db.commit();
            } catch (SQLException | RuntimeException ex) {
                try {
                    db.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
                throw ex;
            }
        }
    }

    static void showTotals(
            String url, String user, String password,
            String projection
    ) throws SQLException {
        try (Connection db = DriverManager.getConnection(
                url, user, password);
             PreparedStatement query = db.prepareStatement(
                "SELECT currency, category, event_count, total_cents "
                + "FROM projection_totals "
                + "WHERE projection_id=? ORDER BY currency, category")) {
            query.setString(1, projection);
            try (ResultSet rs = query.executeQuery()) {
                while (rs.next()) {
                    System.out.println(
                            rs.getString(1) + "/" + rs.getString(2)
                            + " count=" + rs.getLong(3)
                            + " cents=" + rs.getLong(4));
                }
            }
        }
    }

    public static void main(String[] args) throws SQLException {
        String url = System.getenv("JDBC_URL");
        String user = System.getenv("JDBC_USER");
        String password = System.getenv("JDBC_PASSWORD");
        if (url == null || user == null || password == null) {
            System.out.println(
                    "Requires JDBC_URL, JDBC_USER, JDBC_PASSWORD");
            return;
        }

        // Use a dedicated projection ID in the learning database.
        String projection = "sales-demo-v1";
        List<Event> part0 = List.of(
                new Event("E-01", 0, "USD", "PHONE", 1200),
                new Event("E-02", 1, "USD", "LAPTOP", 2500),
                new Event("E-03", 2, "USD", "PHONE", 300),
                new Event("E-04", 3, "USD", "PHONE", -100),
                new Event("E-05", 4, "USD", "BOOK", 500)
        );

        try {
            processPartition(url, user, password,
                    projection, "sales-0", part0, true);
        } catch (IllegalStateException expected) {
            System.out.println("ROLLBACK before COMMIT");
        }

        processPartition(url, user, password,
                projection, "sales-0", part0, false);
        // Simulate broker redelivering identical batch after COMMIT.
        processPartition(url, user, password,
                projection, "sales-0", part0, false);

        // An existing eventId reappears in another partition.
        // ID-based dedup prevents adding E-03 a second time.
        processPartition(url, user, password,
                projection, "sales-1",
                List.of(new Event("E-03", 0, "USD", "PHONE", 300)),
                false);

        showTotals(url, user, password, projection);
    }
}
```

On a test database with no existing rows for `sales-demo-v1`, expected output:

```text
ROLLBACK before COMMIT
USD/BOOK count=1 cents=500
USD/LAPTOP count=1 cents=2500
USD/PHONE count=3 cents=1400
```

The final total is `4400` cents across five unique events. The first attempt rolled back **the event log, totals, and progress together**; the next committed, and subsequent replays of the same offsets or `eventId` added zero extra effects.

### 9.1. Why Does This Example Have a Clearly Guaranteed Scope?

1. **PostgreSQL is the single commit authority** for `projection_progress`, `projection_events`, and `projection_totals`.
2. `SELECT ... FOR UPDATE` locks partition progress so two attempts cannot advance the same cursor and double-process that prefix concurrently.
3. The unique key `(projection_id,event_id)` prevents double contributions when the same event arrives across multiple partitions. When insert is skipped, the code checks that existing content does not conflict with the new event.
4. Summing executes only if inserting into the event ledger succeeded inside **the same transaction**.
5. If any step fails, rollback publishes zero parts of the batch.
6. If commit succeeds while the client misses the ACK, replay still sees committed progress/event markers in the database and avoids re-applying effects.

### 9.2. What the Demo Does **Not** Guarantee

- It does not perform real Kafka consumption/commits; the code assumes a **contiguous-offset source**. Real Kafka can have gaps, log compaction, and consumer rebalances; adapters must manage prefixes/offsets per API.
- There is no **consumer-generation fencing** outside the database. Row locks protect progress updates; claiming partition ownership, preventing stale workers from calling external APIs, and confirming offsets must be designed separately.
- It does not handle event-time windows, multi-stream joins, state outside PostgreSQL, or corrections/retractions. Supporting those requires keeping them within transactions/checkpoints or designing idempotent results.
- There is no email sending, payment API calling, object storage, or broker output. **Never claim exactly-once for those side effects**.
- There are no retries for deadlocks, serialization failures, lock timeouts, or ambiguous disconnects after `COMMIT`. Production must check transaction status using durable keys and bounded retries; **never assume a timeout means rollback**.
- The source must stay consistent; if an event arrives with the same ID and changed payload, the code **throws an error**. Valid data edits must be modeled as revisions/corrections per contract rather than silently ignored.
- The code does not bound batch sizes, timeouts, connections, or input `List` memory; production needs bounded batches/in-flight work, backpressure, and resource limits.
- A single projection can process multiple partitions sharing group keys. PostgreSQL uses row-level concurrency control on aggregates; hot keys can still create lock contention, requiring measurement and optimization without breaking correctness.
- `projection_events` grows with event volume; purging markers too early while the source can still replay breaks cross-partition dedup guarantees. Pick retention/compaction policies matching the contract.
- This is a **transaction-usage pattern**, not proof of business correctness across every normalization, map, join, or currency-rate step. Domain QA and verification on real sources are separate tasks.

## 10. Consistent Checkpoints: Bounded Guarantees of Operator State

For stateful streaming, frameworks typically manage:

```text
source offsets/positions
    + keyed state (dedup, join, aggregate)
    + timers/window state
    + checkpoint metadata
```

A consistent checkpoint ensures that on recovery, **source positions and state match the exact same data prefix**. If state already added event E-204 while the restored offset still precedes E-204, replay may add it a second time. If the offset moved past E-204 while state did not persist its effect, results go missing.

### 10.1. Illustrating Checkpoint Boundaries

```text
Input offsets: 0 1 2 3 4 5 6 7 ...

Checkpoint C:
  source next position = 5
  state includes all accepted effects for offsets 0..4

Crash after processing 5,6 but before C2:
  restore checkpoint C
  replay offsets 5,6,...
```

Computations for offsets 5 and 6 may re-execute. **They must not create duplicate durable effects in published outputs** if exactly-once effects are guaranteed. For that, the sink must coordinate with checkpoints or provide dedicated idempotency.

### 10.2. Checkpoints and Sinks Must Coordinate

| System Part | What Is Needed? |
|---|---|
| Replayable source | Can re-read from checkpoint after restart |
| Checkpoint | Captures state and source positions consistently |
| Stateful operator | Restores complete keyed state/timers and metadata/versions |
| Transactional sink | Publishes outputs matching successful checkpoints per commit protocol |
| Idempotent sink | Duplicate replays create no new effects by key/revision |
| External side effect | Requires extra contract; checkpoint alone is insufficient |

**A sound framework checkpoint does not automatically turn an arbitrary `HTTP POST` into exactly-once.** If a callback calls the API before the checkpoint completes, the framework may roll back state and re-run the callback while the external API already received the first request.

### 10.3. Conceptual Two-Phase Commit

In some systems, sinks support a two-phase protocol:

```text
1. Write outputs to transaction/staging for checkpoint C.
2. PREPARE: results not yet visible to final consumers.
3. Checkpoint C completes consistently.
4. COMMIT: sink publishes C's outputs.
5. After crash, coordinator decides commit/abort
   of transaction based on saved state.
```

This requires a sink with suitable transactions or commit protocols, durable storage of transaction IDs, recovery support, handling of timeouts/orphaned transactions, and proper isolation. **You cannot directly apply 2PC to email or non-transactional HTTP APIs.**

Systems may use transactional logs, snapshot/table commits, or idempotent upserts instead of classic 2PC; specific mechanics depend on the chosen framework and sink.

## 11. Exactly-Once in Kafka and Streaming Engines: Understanding Exact Scope

### 11.1. Kafka Producer Idempotence and Transactions

Kafka provides producer idempotence and transactions that can prevent duplicate records on producer retries, while coordinating writes across multiple topics/partitions and updating consumer offsets **within a Kafka transaction** for suitable read–process–write patterns.

Yet distinguish clearly:

- **Idempotent producer** handles retries within Kafka's producer/protocol scope; it does not deduplicate **business events** emitted with duplicate IDs by multiple producers or repeated origin inputs.
- **Kafka transactions** can provide atomic visibility across output topics and committed offsets when using proper APIs and consumer isolation such as `read_committed`.
- If an application reads Kafka and writes **PostgreSQL, sends email, or calls a payment system**, Kafka transactions **do not automatically span** effects outside Kafka.
- A consumer using improper isolation may read unwanted records from aborted transactions depending on specific mechanics.

Thus, "Kafka has exactly-once" **does not** mean any Kafka → arbitrary external API pipeline achieves exactly-once effects.

### 11.2. Flink or Equivalent Engines

A streaming engine with consistent checkpoints can guarantee internal state never loses or duplicates effects on recovery **within a replayable source model and proper configuration**. End-to-end outputs still depend on the connector/sink:

| Sink | What to Clarify |
|---|---|
| Transactional database sink | Commits with checkpoint or uses in-DB progress+effect pattern |
| Transactional Kafka sink | Transaction IDs, epoch/fencing, checkpoints, and isolation |
| Files/table storage | Staging, manifests, transaction logs/snapshot publication |
| Redis/incrementing counters | Do delta increments double-count on replay? |
| Email/webhooks | Are idempotency tokens and effect lookup supported? |
| Append-only dashboards | Are multiple revisions read as separate transactions? |

Never infer behavior from a product name. Read **the contract of the specific connector and version in use**, because a framework may offer different guarantees per sink and processing mode.

## 12. Transactional Outbox, Inbox, and External Side Effects

Not all systems support shared transactions between source and destination. With a database and a message broker, two common patterns appear:

### 12.1. Transactional Outbox

Inside **one database transaction**:

```text
BEGIN
  business update
  INSERT outbox(id, payload, status)
COMMIT
```

A relay reads the outbox and sends messages to the broker. If the relay crashes after sending but before marking sent, it can resend **the same message ID**. Thus **an outbox closes the gap between database updates and intent to emit messages**, yet broker delivery remains **at-least-once**; consumers need dedup/idempotency.

### 12.2. Transactional Inbox

The consumer receives a message and writes its ID to an **inbox/processed marker** in the same transaction as the business update:

```text
BEGIN
  INSERT inbox(messageId) ON CONFLICT DO NOTHING
  if new: apply business effect
COMMIT
```

If the broker redelivers an old ID, the consumer does not re-apply the effect. Keep markers long enough for the replay window, and use unique keys and consistent transaction state.

### 12.3. Email, Webhooks, Payment APIs

If a service **lacks idempotency key support**, lacks transactions, and does not allow querying results by request ID, a client cannot generally claim retries after timeouts have exactly-once effects. A response timeout may occur **after the remote side already executed the effect**.

Options depending on impact:

- Use APIs supporting durable idempotency keys with sufficiently long TTLs.
- Query transaction status before retrying when supported externally.
- Design workflows with **compensation** and post-hoc reconciliation.
- Use outbox/inbox and explicit business states, accepting that delivery may repeat while effects are controlled at the destination.
- Where guarantees cannot be met, **disclose the limitations** instead of labeling the whole chain exactly-once.

## 13. Batch and "Running Only Once"

Bounded batch jobs can split data into immutable **work units**: files, days, source partitions, or offset ranges. Each unit's result is staged, verified, then committed. On restart, skip only units already committed with matching source fingerprints and logic versions.

```text
unit U-17:
  sourceSnapshot = snapshot-041
  logicVersion   = sales-v3
  output         = staging/U-17/attempt-2
  commitMarker   = COMMITTED with checksum
```

### 13.1. Correctness in Batch

- If a unit has not committed, rerunning the whole unit must leave **no duplicate effects**.
- If a unit has committed, a rerun should read/verify the artifact and skip recomputation.
- The combined output can be built from **each committed unit exactly once**.
- If sources or logic change, never reuse old results under the same version without validation.
- With multiple output files, use a consistent commit protocol/manifest; one temporary file is not completed.

A batch running accurately once **in a failure-free run** does not prove exactly-once across retries/crashes. Actively inject failures before and after commit points.

### 13.2. Aggregate Exactness Under Partitioning

`SUM/COUNT` can be computed partially and merged when all data slices follow the proper scope:

```text
globalSum = SUM(partialSum of committed units)
```

However:

- `AVG` must merge `(sum,count)`, never average averages.
- `COUNT(DISTINCT)` cannot sum distinct counts across overlapping units.
- Many-to-many joins can multiply rows **legitimately per relation** or via uniqueness bugs; exactly-once does not eliminate fanout.
- With multi-currency money, never sum distinct currencies together.
- Corrections must carry versions and retract old contributions rather than only adding new records.

Exactly-once governs only **how many times defined input effects are applied**; correctness of the data processing algorithm itself must be verified separately.

## 14. Windowed Streaming: One Event Once, Results May Have Many Versions

A five-minute window:

```text
W0 = [10:00, 10:05)
```

Outputs emitted may look like:

```text
10:05 ON_TIME  W0 count=2 total=300 revision=1
10:06 UPSERT   W0 count=3 total=350 revision=2
10:07 FINAL    W0 count=3 total=350 revision=3
```

These are **three versions of the same window result**, not three separate additions of 300, 350, and 350 to revenue. An **append-only** system ignoring revisions produces wrong figures even though every update was delivered exactly-once.

### 14.1. Three Keys Not to Conflate

| Key | Purpose |
|---|---|
| `eventId` or `sourcePartition+offset` | Distinguish input events / replays |
| `(groupKey,windowStart,windowEnd,logicVersion)` | Identify **an aggregate entry** |
| `revision/transactionId` | Identify **update versions** of that same aggregate |

If the sink receives revision 3 before revision 2 due to out-of-order delivery, prevent revision 2 from overwriting the newer result. Some systems use changelogs/upserts/retractions; others emit only final results. Honor the exact downstream contract.

### 14.2. Watermarks, Late Events, and Exactly-Once

**Watermarks are not dedup mechanisms.** An event can replay while a window is open; without ID recognition, totals double. Conversely, a valid event arriving past the final deadline may be routed to `TOO_LATE`/side output and excluded from main results under **the published policy**.

Therefore, even a pipeline guaranteeing exactly-once effects over **admitted events** may still:

- Route very late events to a reconciliation stream;
- Emit multiple revisions of the same window;
- Require backfill or corrections for a past partition;
- Change outputs when logic/schema/reference versions change.

Never claim exactly-once means "there will never be late data" or "final reports will never be corrected."

## 15. Joins, Dedup, Retractions, and Ordering: Where Guarantees Are Often Misunderstood

### 15.1. One-to-Many and Many-to-Many Joins

If a valid order joins against three product rows matching three reference records and the join rule allows three matches, the output contains three rows even though the input order entered once. That is not a retry bug; it is **join cardinality**.

If the reference table was supposed to have one row per `productId`, three matches indicate a **data uniqueness or version error**, not something fixed by turning on exactly-once.

### 15.2. Stable Identity for Join Pairs

A join pair can be identified by:

```text
(leftEventId, rightEventId, joinRuleVersion)
```

If either side replays, the sink can upsert/insert with a unique key to avoid duplicate effects. Yet verify:

- Are event IDs stable and unique within the required scope?
- Can one event validly participate in multiple pairs?
- When one side receives a correction, must old pairs be retracted?
- Can events arrive late after interval-join state was evicted?

Using `Set<leftEventId>` to deduplicate join outputs can **drop valid matches** whenever one left event joins multiple right events.

### 15.3. Ordering and Non-Commutative Operations

For non-overflowing `SUM(long)`, contributions across partitions can be summed in any order to yield the same number. However:

- `FIRST/LAST` needs tie-breaking by event time/sequence;
- `double` exhibits order-dependent rounding errors;
- updates/deletes/retractions require knowing prior facts;
- sequential CEP depends on event sequence, not just an ID set;
- aggregates depending on mapping snapshots must pin versions.

Exactly-once effects do not provide event-time ordering, nor do they turn non-associative operations into associative ones.

## 16. Determinism and Reproducibility

Suppose E-204 is first processed at 10:00 and retried at 10:02:

```java
// Dangerous if exact output reproducibility on retry is required:
Instant processedAt = Instant.now();
double exchangeRate = rateService.currentRate();
String bucket = randomBucket();
```

If retries generate different outputs, event-ID dedup can block duplicate effects while still forcing a choice on **which result version gets committed**. When reproducibility is needed:

- Use `eventTime` instead of execution time where business logic fits.
- Pin `mappingVersion`, `schemaVersion`, `FX rate version`, and logic version.
- Use stable IDs/seeds for decisions that must be reproducible.
- Retain input snapshots, event payloads, and reference sources enough for backfills.
- Avoid calling mutable external services without persisting results/versions per contract.

**Deterministic processing** enables reproducibility, yet **does not replace atomic sinks**. Conversely, transactions/idempotency protect effects within a scope, yet **do not fix buggy business logic** or inputs mutating between retries.

## 17. Distributed Processing and Competing Attempts

When multiple workers handle the same partition due to rebalance, lease timeout, or retry:

```text
Worker A holds generation-7 lease, runs slowly.
Lease expires.
Worker B holds generation-8 lease, processes same data.
Worker A returns and tries to write stale output.
```

Merely having "lease expired" does not stop A from writing late. You may need:

- **Fencing tokens/epochs:** the sink rejects writes from older generations.
- Row locks or transactions with constraints allowing only one valid commit.
- Compare-and-set on source progress or result revisions.
- Per-attempt output staging, publishing only one winning attempt.
- Idempotency keys on events/results so duplicate work creates no duplicate effects.

### 17.1. Multi-Partition Progress

If partition 0 committed up to offset 100 and partition 1 up to 40, no single `globalLastOffset=100` represents both. Progress must attach to appropriate **partition/source identifiers and versions**.

When processing multiple records in parallel **within one partition**, never commit the highest offset while smaller offsets remain unfinished. Maintain a **contiguous processed prefix**, or per-record outcome tracking with safe progress aggregation.

### 17.2. Shuffle, Retries, and Speculative Execution

In distributed batch, a mapper can send shuffle blocks and crash. A task retry recreates the blocks; reducers must accept only the valid attempt/commit marker or deduplicate partials properly. If a reducer adds partials from two attempts of the same unit, outputs double.

In streaming, rescaling must migrate keyed state, timers, source positions, and metadata consistently. Changing `hash(key) mod workerCount` with empty state drops dedup history, pending interval joins, and open windows.

### 17.3. Backpressure Must Not Break Guarantees

When a sink is overloaded and RAM queues fill up:

- Pause or slow down polling, leaving unacknowledged messages at a replayable/retained source.
- Cap in-flight records/bytes and retry budgets.
- Use durable queues when absorbing long bursts.
- Never acknowledge source offsets just because an event entered an `ArrayBlockingQueue`.
- If data must be dropped under a telemetry policy, update the accuracy contract and reconcile separately.

A system with exactly-once effects **does not inherently possess infinite throughput**. If sources outpace sinks long-term, apply backpressure or scale resources while preserving commit boundaries.

## 18. Testing Guarantees via Intentional Fault Injection

**Failure-free tests** prove only that the program computes right on one execution schedule; they do not prove post-replay guarantees.

### 18.1. Ground Truth

For a frozen finite set:

```text
E-01 USD PHONE  +1200
E-02 USD LAPTOP +2500
E-03 USD PHONE   +300
E-04 USD PHONE   -100
E-05 USD BOOK    +500
```

Expected results by unique valid IDs:

| Group | Count | Total Cents |
|---|---:|---:|
| USD/PHONE | 3 | 1,400 |
| USD/LAPTOP | 1 | 2,500 |
| USD/BOOK | 1 | 500 |
| **Total** | **5** | **4,400** |

Reprocessing identical IDs/payloads after crashes **must not** alter these totals. If a valid correction arrives with a new ID, update the baseline per the correction contract before comparing.

### 18.2. Fault-Injection Matrix

| Test Case | What to Verify |
|---|---|
| Crash before reading event | Source remains replayable, zero missing effects |
| Crash after read, before state update | Replay yields identical final result |
| Crash between dedup marker and totals inside transaction | Both roll back |
| Crash after writing totals before updating progress inside transaction | No half-committed state |
| Commit succeeds, ACK lost | Replay does not increment totals |
| Timeout with uncertain COMMIT outcome | Lookup via progress/event marker; never add blindly |
| Two workers handle same partition | Only one valid commit chain, no lost prefix |
| Same eventId in two partitions | One contribution if same business event |
| Same eventId with different payload | Raise conflict or apply revision per contract |
| Record offset below committed prefix | Do not re-apply effect |
| Missing source record within prefix | Never skip offsets/ack arbitrarily |
| Aborted Kafka transaction | Properly isolated consumer excludes aborted output |
| Non-transactional sink | Idempotency/recovery tested independently |
| Outbox relay sends duplicate | Inbox/consumer produces zero duplicate effects |
| Join with valid fanout | Compare **multiset of pairs**, not just row counts |
| Late event past finalized window | Follows side-output/recompute policy |
| Out-of-order UPSERT revisions | Stale revisions do not overwrite newer ones |
| Checkpoint/restore mid-window | State/timers/source positions share exact boundary |
| Rescale workers | Keyed state and progress migrate consistently |
| Dedup marker expires while source still replays | Detect duplication risk, adjust retention |
| Slow downstream / backpressure | Never ack early or drop data outside contract |
| Mapping/logic version change | Never reuse old outputs under incompatible identity |

### 18.3. Property-Based Testing

Given a fixed set of unique event IDs with no corrections:

```text
Effect(run input once)
  = Effect(run input then replay all)
  = Effect(run input with multiple crashes/restarts)
```

Against an exact baseline, compare results **per key/currency/window and event ID**, not just total row counts. Dropping E-01 while doubling E-05 can give matching counts in some datasets; counting totals alone misses bugs.

When testing very late data, **the set of accepted events** is determined by watermark/allowed-lateness policies. Do not demand identical outputs across different arrival schedules if policy intentionally treats some events as too late in one schedule.

### 18.4. Testing Sink Idempotency

Practical tests should check:

- Does the unique key/constraint block duplicate event IDs?
- Is progress committed atomically with aggregates?
- Can two concurrent requests with the same ID both create effects?
- On post-commit timeout, does a lookup find the processed marker?
- If an older version arrives after a newer version, does the sink reject it?
- On transaction rollback, what state do outputs and markers remain in?
- After dedup retention expires, can the source still replay old events?

For external APIs, test **against the provider's idempotency documentation** rather than assuming an HTTP `POST` happens once because the client sent it once.

## 19. Metrics and Operational Evidence

| Metric/Log | Question It Answers |
|---|---|
| `source_records_read` | How many records did the source deliver, including redeliveries? |
| `distinct_event_ids_committed` | How many unique IDs have committed effects? |
| `duplicate_events_skipped` | How many replays/dedups occurred? |
| `transaction_commits` / `rollbacks` | Actual commit/rollback frequencies |
| `source_progress_by_partition` | How far has each partition committed its prefix? |
| `checkpoint_age` / `restore_count` | Are recoveries restoring from consistent checkpoints? |
| `sink_idempotency_conflicts` | Are multiple attempts hitting the same ID? |
| `sink_revision_conflicts` | Are older updates arriving after newer ones? |
| `late_events` / `very_late_events` | Events separated from the main path due to time |
| `window_upserts` / `retractions` | Are emitted outputs being updated? |
| `outbox_pending` / `inbox_duplicates` | Is the relay backlogged or sending duplicates? |
| `state_bytes` / `dedup_retention_age` | Are state and ID markers retained long enough? |
| `retry_rate` / `backpressure_time` | Are sink errors inflating load? |
| `reconciliation_diff` | Do final results differ from valid source inputs? |

A system can show `duplicate_events_skipped > 0` **while still achieving exactly-once effects**: it indicates retries occurred and duplicate effects were blocked. Conversely, zero duplicate metrics do not prove zero duplicates if the system fails to detect or measure them.

Never put `eventId` or arbitrary customer keys into time-series metric labels: cardinality explodes. Use aggregate metrics, controlled audit logs, and ID lookups during investigations.

## 20. Design Workflow for a Verifiable Guarantee

### Step 1 — Define the Effect

State the effect that must happen exactly once:

```text
Each valid OrderCreated event with a unique eventId
is inserted into the ledger table once
and contributes once to revenue totals
under the same currency and logic version.
```

Never write vaguely "exactly-once pipeline" without naming tables/rows/APIs and business keys.

### Step 2 — Define Scope and Assumptions

Which sources are replayable? Are offsets/IDs stable? How long is retention? Which targets support transactions? Which support only idempotency tokens? Does the data contain corrections, late events, multiple currencies, or versioned mappings?

### Step 3 — Choose the Commit Protocol

For a single database: consider **effect + processed marker + progress in one transaction**. For Kafka-to-Kafka: consider Kafka transactions when appropriate. For files/table storage: use staging/manifest/snapshot commits. For external APIs: use idempotency/reconciliation/compensation per contract.

### Step 4 — Define Recovery Paths

When crashing at each point, what remains durable and where does the source replay from? How are ambiguous commit timeouts looked up by ID? How are stale leases fenced? Do checkpoints cover timers/window state and mapping versions?

### Step 5 — Protect Resources

Bound in-flight records/bytes, transaction durations, queues, connections, retries, and marker retention. Sink bottlenecks need backpressure rather than early acks or dropping records to make throughput numbers look good.

### Step 6 — Generate Evidence

Run baselines, replays, crash injections, multi-worker contention, late/correction scenarios, version migrations, and key/ID reconciliation. Document scopes **not guaranteed** and how exceptions are handled.

## 21. Common Mistakes

1. **Believing exactly-once means callbacks never re-run.** Recovery routinely replays and re-executes.
2. **Claiming "end-to-end" while controlling only operator checkpoints.** External sinks/APIs can still duplicate effects.
3. **Acking the source before durable effect commits.** Mid-way crashes lose events.
4. **Writing effects before acking without idempotency.** Pre-ACK crashes cause double counting.
5. **Writing `processed_event` markers and totals in two separate transactions.** Opens half-committed states.
6. **Using an in-RAM `HashSet` as the dedup log across restarts.** State vanishes on crash.
7. **Using a Bloom filter to drop transactions as if exact.** False positives drop valid data.
8. **Deduplicating all updates by business key instead of event ID.** Drops valid corrections/revisions.
9. **Retaining dedup markers shorter than the replay horizon.** Old events create fresh effects once markers expire.
10. **Assuming timeouts guarantee rollback.** Targets may have committed while responses were lost.
11. **Assuming Kafka transactions span every database/API.** Transactions have explicit boundaries.
12. **Assuming outboxes deliver exactly-once to every consumer.** Relays can resend; inbox/idempotency remains necessary.
13. **Confusing many-to-many join output with retry duplicates.** One event can validly yield multiple pairs.
14. **Appending all window revisions and SUMming them.** Double-counts versions of the same result.
15. **Failing to store source positions alongside state.** Replay or skipping corrupts totals.
16. **Partitioning and committing the highest offset.** Can skip unfinished smaller offsets.
17. **Relying on leases without fencing.** Stale workers can write late.
18. **Calling non-idempotent external services inside callbacks and trusting checkpoints.** Callback retries will invoke them again.
19. **Assuming exactly-once guarantees clean input data or zero late events.** Still need validation, mapping, watermarks, and reconciliation.
20. **Optimizing throughput via early acks or dropping records.** Breaks promised result guarantees.

## 22. Practical Exercises

**Exercise 1 — Distinguishing Semantics.** Describe at-most-once and at-least-once when a consumer reads `E-204` and updates `total = total + 1200`. For each, pinpoint the crash point that causes lost or duplicate effects.

**Exercise 2 — EOS Scope.** A framework recovers keyed state and Kafka offsets consistently, while workers also send order confirmation emails. Can you claim emails are sent only once? Propose an improved architecture.

**Exercise 3 — Transactions.** Why must `INSERT processed_events` and `UPDATE totals` share one transaction to prevent double-counting? Construct two crash scenarios when they run in two separate transactions.

**Exercise 4 — Idempotency.** An API received a payment request and timed out. Why must you not immediately resend the same payment with a new request ID? What API contract and status checks are needed?

**Exercise 5 — SQL.** In the PostgreSQL example, explain the roles of `PRIMARY KEY(projection_id,event_id)`, `UNIQUE(projection_id,source_partition,source_offset)`, and `SELECT ... FOR UPDATE`. What different kinds of duplication/contention does each prevent?

**Exercise 6 — Crash Injection.** Run the Java demo twice with the same projection ID, injecting an error before commit on the first run. Inspect `projection_progress`, `projection_events`, and `projection_totals` after rollback and after successful retry.

**Exercise 7 — Offsets.** Why does the JDBC example require contiguous offsets yet must not be applied mechanically to every Kafka topic? Explain how a source adapter must guarantee a processed prefix before saving progress.

**Exercise 8 — Cross-Partition Dedup.** Event `E-03` appears in `sales-0` and `sales-1` with identical payload. Why can `(projectionId,eventId)` protect totals? What must happen if payloads differ?

**Exercise 9 — Outbox.** A service commits DB state and an outbox row in one transaction; a relay sends to Kafka and crashes before marking sent. What can happen when the relay restarts? Design safe consumer handling.

**Exercise 10 — Non-Transactional Sinks.** A job writes results to an API supporting only `POST` with no idempotency key or transaction lookup. Can exactly-once effects be guaranteed across timeouts? State the limits and compensation/reconciliation options.

**Exercise 11 — Window Revisions.** A window emits ON_TIME 300, UPSERT 350, then FINAL 350. Design keys and a revision mechanism so dashboards show **350**, not 1,000.

**Exercise 12 — Joins.** An order has three distinct payment events satisfying a join. Why would a unique key on `orderId` alone drop valid pairs? Propose a join-result key.

**Exercise 13 — Late Events.** An event's event time belongs to the prior day yet arrives after the final window and state eviction. Does exactly-once automatically include it in the prior day's total? Design a side-output/backfill with logic versions.

**Exercise 14 — Source + State.** A checkpoint holds state up to offset 100 while source position is only 99. What happens on replay without dedup? Explain how checkpoints must coordinate.

**Exercise 15 — Dual Workers.** Worker A holds generation-7 lease, worker B holds generation 8, and A returns to write after B. Explain fencing tokens and where commit checks must reside.

**Exercise 16 — Retention.** The source can replay events from 30 days ago while the dedup table retains markers for only 7 days. What risk emerges? Propose retention/snapshots or durable identity designs.

**Exercise 17 — Logic Bugs.** A duplicate key in a reference table makes a join double revenue. Why can an exactly-once pipeline still report wrong totals? Design cardinality and reconciliation tests.

**Exercise 18 — Distributed Execution.** A batch job has three workers computing partial SUMs and one mapper crashes after sending blocks. Design attempt IDs/commit markers so reducers never sum partials from two attempts of the same unit.

**Exercise 19 — Time and Replay.** A rule uses `Instant.now()` to pick the reporting date. After restart, the same event runs on a new day. How do you ensure reproducible results matching the time contract?

**Exercise 20 — End-to-End Verification.** Build a matrix covering crashes before/during/after transactions, duplicate source deliveries, checkpoint restores, sink timeouts, event corrections, and autoscaling. List invariants by ID, progress, and result groups to measure.

### Hints for Exercises 1 and 11

**Exercise 1:**

```text
At-most-once:
  ACK then crash before UPDATE -> E-204 may lose its effect.

At-least-once:
  UPDATE then crash before ACK -> replay may add a second time.

Exactly-once effect:
  committed marker/progress and effect are coordinated,
  duplicate replays must not add 1200 again.
```

**Exercise 11:** use result key `(logicVersion, groupKey, windowStart, windowEnd)` and store `revision`. When receiving a newer revision, replace the old value conditionally by version; do not treat ON_TIME, UPSERT, and FINAL as three separate orders.

## 23. Takeaways

**Exactly-once does not mean an event is physically executed only once.** In practice, a callback may run multiple times due to replays or retries; the guarantee is that **each valid event has one committed effect within the declared scope**. This requires replayable sources, stable identities, consistent state/offsets, and sinks with matching transactions, idempotency, or commit protocols.

In **DATA_PROCESSING**, clearly draw guarantee boundaries across source, normalization, dedup, join, aggregation, windows, checkpoints, and sinks. With transactional databases, you can persist **effect + processed marker + progress in one transaction**. For streaming engines, state checkpoints are only part of the picture; for Kafka transactions, Kafka guarantees do not automatically cover external APIs; for outboxes, consumers generally still must block duplicates. For late data, revisions, and corrections, final results also depend on time contracts, versioning, and algorithms. **Declare exactly-once only when you have documented its scope, assumptions, and failure-test evidence**, while reconciling figures by event ID, business key, currency, and window.
