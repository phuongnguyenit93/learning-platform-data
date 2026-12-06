# Designing Idempotent Result Publication Across Reruns

## 1. Real-World Problem: Computing Correctly Can Still Write Duplicates

In a **DATA_PROCESSING** system, a pipeline may read data, normalize, filter, transform, deduplicate, join, group, and aggregate using Java Collections or the Stream API. The output is then published to a database, file, object storage, API, or message broker for downstream systems. Even when computation logic is bug-free, **publication** can still corrupt results if a job reruns.

Suppose a batch computes daily revenue for `2026-11-28`:

1. The job reads transactions and accurately computes customer A's revenue as **1,500 cents**.
2. The job writes the result to the target table and the database commits.
3. The connection drops right before the client receives the success acknowledgment.
4. The scheduler does not know the first run committed and reruns the job.
5. If every run performs an `INSERT` with a fresh key, customer A ends up with two rows. If it adds `+1,500` to an accumulator counter, the total doubles.

Simply adding retries, checkpoints, or faster processing does not solve this. To guarantee an **effective-once result**, the design must answer: *which two publications represent the exact same logical business result?* and *how does the destination react when receiving that result again?*

After this exercise, learners will:

- Distinguish duplicate input records, repeated computation, repeated write commands, and duplicate visible outputs.
- Define a **stable publication key** and **output invariant** for each logical unit of work.
- Structure computation, staging, commit, and retries without creating duplicate publications.
- Understand single-database transaction boundaries and how to span multiple systems.
- Design tests for crashes, lost ACKs, concurrent runs, data replays, and changed outputs.

## 2. Defining "No Duplicates" Precisely

A pipeline can duplicate work at multiple layers. Choose the exact layer the system commits to protect.

| Phenomenon | Example | Appropriate mechanism |
|---|---|---|
| **Duplicate input** | `eventId=e2` appears twice in one batch | Deduplicate by event ID and time scope |
| **Re-reading input** | Consumer rereads the same event after restart | Dedup state, idempotent processing, or matching transactions |
| **Recomputing batch** | Scheduler reruns an already-processed day | Same logical batch key and input snapshot |
| **Retrying write call** | Resending a request after timeout | Sink-side idempotency key and duplicate handling |
| **Publishing two versions** | Old and corrected results both appear active | Revision/commit pointer and "active version" rule |
| **Replaying downstream notifications** | Outbox or broker redelivers publication event | Consumer dedup by event/publication ID |

Two commonly confused concepts:

- **At-least-once delivery:** the system may deliver or process the same data multiple times to avoid losing it.
- **Exactly-once effect / effective-once publication:** despite multiple attempts, the observed end state equals a single successful publication for **the same logical unit of work**.

Any "exactly once" claim must state its boundary: a single database table, a topic and consumer within the same transaction protocol, or **end-to-end** source → processing → sink → downstream. Never extrapolate end-to-end guarantees merely from using one DB transaction or a framework's exactly-once flag.

**Target invariant for this exercise:** For the same `publicationKey` and the same deterministic contents, invoking publication once or many times creates **one committed result set**. If the same key arrives with changed contents, the system must flag a conflict so operators can issue a new revision or investigate the source.

## 3. Start from the Publication Contract, Not the INSERT Statement

Suppose a batch produces a customer revenue snapshot. Define:

| Field | Meaning | Illustrative example |
|---|---|---|
| `dataset` | Result type | `customer-revenue` |
| `tenant` | Customer/organization scope | `tenant-a` |
| `businessPeriod` | Aggregated source date/window | `2026-11-28` in UTC |
| `inputSnapshotId` | Immutable source data version | `orders-snapshot-42` |
| `logicVersion` | Contract/algorithm version | `revenue-v1` |
| `revision` | Authorized correction number | `r1` |
| `publicationKey` | Stable identifier of the **logical result** | `tenant-a/customer-revenue/2026-11-28/r1` |
| `contentFingerprint` | Hash of canonicalized result contents | SHA-256 over sorted rows |
| `attemptId` | Identifier of **one execution attempt** for tracing | Fresh UUID per retry |

Construct `publicationKey` from the dimensions defining the **publication unit**, with explicit tenant, date/window, revision, and version rules. If an input snapshot or logic change alters outputs, publish under a **new revision** or a contracted update mechanism; never silently overwrite an existing key's contents.

**Never use attempt ID, process ID, runtime timestamp, or a random UUID as the publication key:** retries would generate a new key and lose the ability to recognize the same logical work. Nor use `contentFingerprint` alone as the key: two days that happen to have identical revenues are still two distinct business publications.

### Separating Attempt Identity from Result Identity

~~~text
Logical work: tenant-a / customer-revenue / 2026-11-28 / r1
    ├── attempt-001 → timeout after commit
    ├── attempt-002 → recognized ALREADY_PUBLISHED
    └── attempt-003 → still ALREADY_PUBLISHED

Publication key:  fixed across all three attempts
Attempt ID:       changes on every execution
Committed output: one snapshot, no duplicate rows added
~~~

**Fingerprint** is computed from the output via deterministic encoding: sort by key, use consistent charset and units, fix rounding rules, encode field lengths, and omit runtime-varying metadata. If comparing across languages, document the canonical byte format and hash algorithm version.

## 4. Designing a Safe Publication Flow

In batch practice, separate **computing the result** from **marking the result active**:

~~~mermaid
flowchart TD
    A["Immutable source / input snapshot"] --> B["Core pipeline<br/>normalize, filter, dedup, aggregate"]
    B --> C["Produce output + fingerprint"]
    C --> D["Publish(publicationKey, output)"]
    D --> E{"Key absent?"}
    E -- "Yes" --> F["Transaction:<br/>write manifest + all rows"]
    F --> G["COMMIT"]
    E -- "No" --> H{"Fingerprint matches?"}
    H -- "Yes" --> I["ALREADY_PUBLISHED<br/>no extra writes"]
    H -- "No" --> J["CONFLICT<br/>investigate or new revision"]
    G --> K["PUBLISHED<br/>visible result"]
~~~

This yields three clear outcomes: **PUBLISHED** (first commit), **ALREADY_PUBLISHED** (retry with identical contents), and **CONFLICT** (same identity, different data). Other anomalies such as lost connections, write errors, or validation failures must be raised for controlled retries.

Every retry should **reread publication status from durable storage** before deciding whether to write. Worker in-memory state is insufficient because workers can crash post-commit or attempts may run on different hosts.

### Three Key Principles

1. **Atomicity:** result rows and the "published" marker must appear together or not at all. In a transactional database, place both in **one transaction**.
2. **Uniqueness:** storage must enforce a unique constraint on the publication key. Doing a `SELECT` check followed by `INSERT` without a unique constraint races when two workers run concurrently.
3. **Consistency:** repeating the same publication key with differing contents must be detected. Plain `ON CONFLICT DO NOTHING` can hide a non-deterministic computation bug.

## 5. Data Problem and Oracle for the Practice Case

Assume batch inputs are order events captured in an immutable snapshot. Rules:

- Accept only `PAID` orders; normalize customer codes with `trim` and `toUpperCase(Locale.ROOT)`.
- A PAID `eventId` is counted only once; replays with identical payloads are skipped. Duplicate IDs with different payloads must raise an error.
- Sum `amountCents` using `long` integers with `Math.addExact` to catch overflow.
- Group by customer code and sort outputs by key.
- Publish the **snapshot of one logical batch**, never incrementing an existing published table.

Fixture:

| Event | Customer | Cents | Status | Action |
|---|---|---:|---|---|
| e1 | ` a ` | 1.000 | PAID | A +1.000 |
| e2 | A | 500 | PAID | A +500 |
| e2 (exact replay) | A | 500 | PAID | Drop due to duplicate eventId |
| e3 | ` b ` | 1.200 | PAID | B +1.200 |
| e4 | B | 5.000 | VOID | Excluded |
| e5 | B | 300 | PAID | B +300 |

Logical result:

| customerCode | totalCents |
|---|---:|
| A | 1.500 |
| B | 1.500 |

**Oracle for publication:** after 1, 2, or 10 calls with the same `publicationKey` and the two rows above, storage still holds **exactly 2 result rows**, with no duplicates; metadata has **one** publication. If a subsequent call attempts to publish `A=1.700` under the same key, it must receive **CONFLICT**, neither silently ignoring nor overwriting.

## 6. Implementation with PostgreSQL and Java 17

This example picks **one PostgreSQL database** as the sink because it provides transactions and unique constraints. That is an engineering choice for this exercise, not a mandate to use PostgreSQL for every pipeline.

### 6.1. Schema with Unique Key and Manifest

~~~sql
CREATE TABLE published_batch (
    publication_key TEXT PRIMARY KEY,
    content_sha256   BYTEA NOT NULL,
    row_count        INTEGER NOT NULL CHECK (row_count >= 0),
    committed_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE published_customer_total (
    publication_key TEXT NOT NULL
        REFERENCES published_batch(publication_key),
    customer_code   TEXT NOT NULL,
    total_cents     BIGINT NOT NULL,
    PRIMARY KEY (publication_key, customer_code)
);
~~~

`PRIMARY KEY(publication_key)` on the manifest prevents two publications with the same key. `PRIMARY KEY(publication_key, customer_code)` prevents duplicate customers within a snapshot. Crucially, **the manifest and all result rows are written in one transaction**: if inserting the second row fails, the transaction rolls back both the manifest and the first row.

Readers fetch all rows of a committed publication:

~~~sql
SELECT customer_code, total_cents
FROM published_customer_total
WHERE publication_key = 'tenant-a/customer-revenue/2026-11-28/r1'
ORDER BY customer_code;
~~~

The manifest is **durable proof of one completed publication** inside this database. It does not prove downstream systems outside this database have received the data.

### 6.2. Computing Aggregates with Java Collections and Stream API

The following code is the processing layer `SalesAggregation.java`. It produces deterministic output before calling the sink; event deduplication is independent of publication deduplication:

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class SalesAggregation {
    record Order(String eventId, String customerCode,
                 long amountCents, String status) {}

    record CustomerTotal(String customerCode, long totalCents) {}

    static List<CustomerTotal> aggregate(List<Order> source) {
        Map<String, Order> uniquePaidEvents = new LinkedHashMap<>();
        for (Order order : source) {
            if (order == null || order.status() == null) {
                throw new IllegalArgumentException("Missing event or status");
            }
            if (!"PAID".equalsIgnoreCase(order.status().trim())) {
                continue;
            }
            if (order.eventId() == null || order.eventId().isBlank()
                    || order.customerCode() == null
                    || order.customerCode().isBlank()
                    || order.amountCents() < 0) {
                throw new IllegalArgumentException("Invalid paid event");
            }
            Order existing = uniquePaidEvents.putIfAbsent(
                    order.eventId(), order);
            if (existing != null && !existing.equals(order)) {
                throw new IllegalArgumentException(
                        "Same eventId with different payload");
            }
        }

        Map<String, Long> totals = uniquePaidEvents.values().stream()
                .collect(Collectors.toMap(
                        o -> o.customerCode().trim()
                                .toUpperCase(Locale.ROOT),
                        Order::amountCents,
                        Math::addExact,
                        TreeMap::new
                ));

        return totals.entrySet().stream()
                .map(e -> new CustomerTotal(e.getKey(), e.getValue()))
                .toList();
    }
}
~~~

The code uses `LinkedHashMap.putIfAbsent` to retain the first occurrence of each PAID event. Here, "same payload" is `record.equals()` over raw fields; production systems must specify which post-normalization differences count as equivalent. Status transitions or value-adjustment events require a dedicated **event version/correction policy** rather than treating all same-ID messages as identical replays.

The output list is sorted by `customerCode` via `TreeMap`, independent of `HashMap` order. This list feeds both fingerprinting and publication.

### 6.3. Publisher: One Transaction, Two Success Outcomes

`IdempotentPublisher.java` below uses JDBC and an application-supplied `DataSource`. It requires the PostgreSQL JDBC driver and a test database with the two tables above.

~~~java
import javax.sql.DataSource;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class IdempotentPublisher {
    public record CustomerTotal(String customerCode, long totalCents) {}

    public enum PublishOutcome {
        PUBLISHED, ALREADY_PUBLISHED
    }

    public static PublishOutcome publish(
            DataSource dataSource, String publicationKey,
            List<CustomerTotal> output) throws SQLException {

        Objects.requireNonNull(dataSource, "dataSource");
        Objects.requireNonNull(output, "output");
        if (publicationKey == null || publicationKey.isBlank()) {
            throw new IllegalArgumentException("Empty publication key");
        }
        List<CustomerTotal> rows = List.copyOf(output);
        Set<String> keys = new HashSet<>();
        for (CustomerTotal row : rows) {
            if (row == null || row.customerCode() == null
                    || row.customerCode().isBlank()
                    || !keys.add(row.customerCode())) {
                throw new IllegalArgumentException(
                        "Invalid or duplicate customer code");
            }
        }
        byte[] fingerprint = fingerprint(rows);

        // Connection belongs solely to this call; do not share
        // a transaction with any other application operation.
        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);
            try {
                int created;
                try (PreparedStatement statement =
                             connection.prepareStatement("""
                                 INSERT INTO published_batch
                                     (publication_key, content_sha256, row_count)
                                 VALUES (?, ?, ?)
                                 ON CONFLICT (publication_key) DO NOTHING
                                 """)) {
                    statement.setString(1, publicationKey);
                    statement.setBytes(2, fingerprint);
                    statement.setInt(3, rows.size());
                    created = statement.executeUpdate();
                }

                if (created == 1) {
                    try (PreparedStatement statement =
                                 connection.prepareStatement("""
                                     INSERT INTO published_customer_total
                                         (publication_key, customer_code,
                                          total_cents)
                                     VALUES (?, ?, ?)
                                     """)) {
                        for (CustomerTotal row : rows) {
                            statement.setString(1, publicationKey);
                            statement.setString(2, row.customerCode());
                            statement.setLong(3, row.totalCents());
                            statement.addBatch();
                        }
                        statement.executeBatch();
                    }
                    connection.commit();
                    return PublishOutcome.PUBLISHED;
                }

                // Already exists: do not reinsert rows.
                // Compare fingerprint to detect same key, differing content.
                try (PreparedStatement statement =
                             connection.prepareStatement("""
                                 SELECT content_sha256, row_count
                                 FROM published_batch
                                 WHERE publication_key = ?
                                 """)) {
                    statement.setString(1, publicationKey);
                    try (ResultSet result = statement.executeQuery()) {
                        if (!result.next()) {
                            throw new SQLException(
                                    "Missing manifest after key conflict");
                        }
                        boolean same = result.getInt("row_count")
                                == rows.size()
                                && MessageDigest.isEqual(
                                        result.getBytes("content_sha256"),
                                        fingerprint);
                        if (!same) {
                            throw new SQLException(
                                    "Publication key reused for new content");
                        }
                    }
                }

                connection.commit();
                return PublishOutcome.ALREADY_PUBLISHED;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static byte[] fingerprint(List<CustomerTotal> rows) {
        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(
                    "SHA-256 is unavailable", exception);
        }

        // Domain separator: changing canonical format requires a new version.
        digest.update("customer-total-v1\0"
                .getBytes(StandardCharsets.UTF_8));
        rows.stream()
                .sorted(Comparator.comparing(CustomerTotal::customerCode))
                .forEach(row -> {
                    byte[] key = row.customerCode()
                            .getBytes(StandardCharsets.UTF_8);
                    digest.update(ByteBuffer.allocate(Integer.BYTES)
                            .putInt(key.length).array());
                    digest.update(key);
                    digest.update(ByteBuffer.allocate(Long.BYTES)
                            .putLong(row.totalCents()).array());
                });
        return digest.digest();
    }
}
~~~

**Note on connecting the two Java classes:** each class defines its own `CustomerTotal` record so they can be read independently. In a real application, share **one common model** or explicitly convert `SalesAggregation` output into `IdempotentPublisher.CustomerTotal` before calling `publish(...)`.

**Why does this work in PostgreSQL?** `ON CONFLICT DO NOTHING` uses the unique constraint to arbitrate when two transactions insert the same publication key concurrently. Under `READ COMMITTED`, the second transaction waits for the first to finish; upon seeing a conflict, the subsequent `SELECT` reads the committed manifest to compare fingerprints. If the first rolls back, a subsequent retry can become the first writer. Both the manifest and all result rows of a publication reside in **one transaction**.

**Example limitations:** the code assumes a single PostgreSQL database whose manifest is never altered/deleted out-of-band, a single transaction-owning publisher, and consumers reading only committed data. It does not guarantee transactions across databases and brokers, nor define quotas, idempotency metadata TTLs, deletion permissions, or system-wide concurrency limits. At large scale, staging tables and a single version-publication command may be preferable to inserting row by row directly.

### 6.4. Illustrating Outcomes on Repeated Calls

~~~text
Key = tenant-a/customer-revenue/2026-11-28/r1
Output = [(A, 1500), (B, 1500)]

Call 1: publish(key, output) → PUBLISHED
Call 2: publish(key, output) → ALREADY_PUBLISHED
Call 3: publish(key, output) → ALREADY_PUBLISHED

DB: published_batch          = 1 row for key
DB: published_customer_total = 2 rows for key

Call 4: publish(key, [(A, 1700), (B, 1500)])
        → SQLException: Publication key reused for new content
        → Retains the original two committed snapshot rows
~~~

On a **timeout immediately after commit**, the caller may not know the first call succeeded. Retrying with the same key and data returns `ALREADY_PUBLISHED`. That is why publication status must be checked at the **sink**, never guessed from the previous attempt's response.

## 7. What Happens at Each Failure Point?

| Failure point | Possible state | Safe action |
|---|---|---|
| Before computation finishes | Publisher not called | Rerun with the same input snapshot |
| After computation, before transaction | Nothing written | Recompute or reuse verified output |
| After inserting manifest, before inserting rows | Transaction uncommitted | Roll back; retry with same key |
| After inserting partial rows, before commit | Uncommitted rows in transaction | Full rollback; consumers never see uncommitted data |
| After commit, before ACK received | Possibly published without caller knowing | Retry and receive `ALREADY_PUBLISHED` |
| Two workers publish the same key concurrently | Unique constraint arbitrates | One publisher wins; the other verifies fingerprint |
| Same key with differing output | Data/contract conflict | Block write, investigate, or issue approved revision |
| Publisher dies and scheduler reruns | Old worker may have committed | New worker reuses the same logical key |

One mistake to avoid is **marking "DONE" in an orchestration table before the sink commits**: if the job dies after marking DONE, the scheduler may skip an unpublished result. Conversely, writing the sink and then updating a **separate-database** orchestration table leaves a window that can trigger retries; the sink must recognize duplicate publications, or use a suitable transactional outbox/state machine.

## 8. When to Use INSERT, UPSERT, Versioned Snapshots, or Outbox?

| Output pattern | Typically suitable strategy | Pitfall |
|---|---|---|
| Immutable snapshot by day/batch/revision | Publication key + manifest + transaction | Changed content under same key must raise conflict |
| Latest-state table by business key | UPSERT guarded by monotonic version/sequence | Late old updates can overwrite newer state |
| Cumulative counters/totals | Dedup events before `total += delta` or store absolute totals | Retrying `UPDATE value = value + delta` double-counts |
| Files / object storage | Write to versioned staging path, verify, then commit/pointer swap | Rename/copy is not atomic by default on every store |
| Database → broker | Transactional outbox + relay + idempotent consumer | Relay may redeliver after timeouts |
| Multi-partition streaming | Engine checkpoints/transactions + sink key/sequence | Restoring offsets alone does not prevent sink duplicates |

### 8.1. Immutable Snapshots and Late Events

Suppose window `[10:00, 10:05)` was published as revision `r1`. A valid late event changes the total. **Never reuse key r1 and silently overwrite it**. Two clear options exist:

1. **Versioned snapshot:** publish `r2` with the new row set and update `current_revision` via a controlled operation; consumers query only the active revision.
2. **Materialized upsert:** use a business key like `(tenant, windowStart, customerCode)` and update only when `incomingRevision > storedRevision` or a defined sequence; stale revisions are ignored.

If downstream reads all revisions and runs `SUM`, revenue will still double-count even though **each revision was published only once**. Therefore, the downstream contract must require reading only the **active** snapshot, reading a changelog with update semantics, or filtering corrections by revision.

### 8.2. Transactional Outbox When Publishing Across Multiple Systems

Suppose a batch writes results to a database and must then emit a `RevenueSnapshotPublished` event to a broker. Without a shared transaction, the two independent actions can fail between steps.

~~~mermaid
flowchart LR
    A["Pipeline"] --> B["DB transaction:<br/>result + outbox event"]
    B --> C["Commit DB"]
    C --> D["Outbox relay<br/>may retry"]
    D --> E["Message broker"]
    E --> F["Consumer:<br/>dedup by eventId"]
    F --> G["Downstream result"]
~~~

Within **one database transaction**, insert both the snapshot and an outbox row with a deterministic `eventId` (e.g., derived from publication key and event type). The relay reads the outbox and delivers at least once. If the broker accepts the message but the relay crashes before marking it sent, the relay resends; consumers need a unique constraint on `eventId` or an idempotent update.

An outbox prevents dropped notifications across the DB-write/event-emit gap, yet **does not by itself deliver exactly-once guarantees** across the broker and consumers. Outputs and notifications share atomicity only inside the initial database; downstream side effects still require deduplication.

### 8.3. Fencing Under Concurrent Execution

With multiple workers, a retry may overlap with a slow old worker still running. Unique constraints protect **a single publication key** in the PostgreSQL example; if a worker also writes staging files, swaps pointers, or calls external APIs, protect those side effects as well.

A **fencing token** assigns a monotonically increasing generation to the authorized writer. The sink validates generation right inside the write boundary; requests from older generations are rejected. A scheduler-side lease alone is insufficient if stale in-flight requests can arrive after the lease expires.

## 9. Combining with Batch, Streaming, and Distributed Processing

### Batch: Pinning Inputs, Processing, and Publishing by Revision

A run selects input snapshot `orders-snapshot-42`, filters invalid records, normalizes customer codes, joins a fixed exchange-rate table version, and aggregates. For retries to yield identical outputs, **pin reference data as well**, plus rounding, time zones, and deterministic ordering wherever order matters. New data arriving later for the same day constitutes **a different logical revision** or follows a backfill contract.

When using parallel Java Streams, grouping operations must use proper associative combiners. Avoid uncontrolled `double` sums for money; for arithmetic-sensitive figures, use `long` in smallest units with `Math.addExact`, or `BigDecimal` with consistent scale/rounding.

### Streaming: Windowed Outputs and Update Revisions

In streaming, a single window may emit **multiple intentional updates** before and after the watermark, depending on allowed lateness and triggers. The publication key must distinguish:

- Window identity: `(tenant, key, windowStart, windowEnd)`.
- Update order: `revision`, sequence, or checkpoint generation per contract.
- Output uniqueness: key and revision, **never** the worker's request timestamp.

In changelog streams, a later update may **replace** the prior value rather than adding to it like a new sale. Dedup state must be retained longer than the replay horizon; an overly short TTL lets old events get re-counted. Watermarks track event-time progress, not idempotent sink publication.

### Distributed: Do Not Infer from "Each Task Runs Once"

A partition may retry, rescale, or migrate to another worker. A `taskAttemptId` identifies only an execution attempt, never the logical result. Identify outputs by partition/window/revision and enforce sink commit protocols, transactions, or manifests at the final publication layer.

For file sinks, standard practice writes each attempt to an isolated staging path, validates it, and publishes **one versioned manifest** under the storage's commit rules. Never rely on random filenames or assume `rename` on every object store is atomic like POSIX filesystems.

## 10. Test Design: Deliberately Triggering Retries and Crashes

Testing only the happy path proves only the first run works. Idempotency must be verified under **failures and reruns**.

| Test | Execution | Oracle |
|---|---|---|
| First publish | Call `publish(key, rows)` on empty DB | `PUBLISHED`, 1 manifest and exact N rows |
| Sequential retries | Repeat same key and rows multiple times | `ALREADY_PUBLISHED`, row counts unchanged |
| Different row order | Permute rows while keeping contents | Canonical hash matches, no new publication |
| Same key, different content | Change one amount | `CONFLICT`, original data untouched |
| Mid-transaction failure | Inject fault after manifest or mid-row inserts | Clean rollback; subsequent run can publish |
| Lost ACK after commit | Commit succeeds while caller simulates timeout | Retry detects already published, writes nothing |
| Two concurrent workers | Two connections call with same key | One commits; the other sees existing or conflict appropriately |
| Duplicate input events | e2 appears multiple times in fixture | A/B totals accurate, no source inflation |
| Empty output | Valid batch with zero qualifying rows | Manifest has row_count 0 if contract allows |
| Recompute with changes | Same logical batch but changed input/logic | Produces valid new revision; does not masquerade as retry |
| Streaming late event | Window updates r1 then r2 | Consumer sees active version only, never sums both snapshots |
| Outbox relay retry | Relay emits same event multiple times | Downstream consumer processes effect once |

For PostgreSQL, run transaction and concurrency tests against a **real test database** (e.g., PostgreSQL via Testcontainers) to verify `ON CONFLICT`, isolation, and rollbacks. Mocking `DataSource` cannot prove database concurrency guarantees.

Verify postconditions with queries:

~~~sql
SELECT COUNT(*) AS rows_published,
       SUM(total_cents) AS sum_cents
FROM published_customer_total
WHERE publication_key = 'tenant-a/customer-revenue/2026-11-28/r1';

-- Fixture expectation: rows_published = 2, sum_cents = 3000.
~~~

After faults, check not only the result table; inspect the **manifest, output rows, and downstream notifications** if present. Using a fixed `Clock` and immutable fixtures keeps window-based rerun scenarios reproducible.

## 11. Operational Observability and Conflict Resolution

A pipeline can report RUNNING while endlessly resending identical results or silently discarding new outputs. Monitor:

| Metric or structured log | Meaning |
|---|---|
| `publish_attempt_total` | Total attempts, including retries |
| `publish_first_commit_total` | Newly committed publications |
| `publish_already_exists_total` | Detected retries |
| `publish_conflict_total` | Same key with differing content |
| `publish_failure_total{reason}` | DB errors, timeouts, validation, transaction failures |
| `publish_latency_seconds` | Time from request to confirmed outcome |
| `pending_publications` | Eligible batches not yet published |
| `outbox_pending / outbox_retry_total` | Downstream notification delivery progress |
| `duplicate_event_total` | Duplicate inputs dropped per policy |
| Inventory by `publicationKey`, revision, and manifest | Reconcile logic versions against committed outputs |

Metric labels should have bounded cardinality such as pipeline name, version, and publication outcome; detailed `publicationKey` or `eventId` belongs in access-controlled logs/traces. Never log sensitive payloads to explain why fingerprints differed.

Upon `CONFLICT`, operators must inspect the **input snapshot**, algorithm version, reference tables, timezone/rounding config, and revision of both runs. If it was an intentional data correction, issue a new revision and update pointers/changelogs per contract. If unexpected, isolate and fix the pipeline; never delete manifests just to "let it rerun" without assessing downstream impact.

## 12. Extension Exercises

**Scenario:** A sales system has a daily batch aggregation and a 5-minute windowed streaming dashboard. Broker events are delivered at least once; orders may arrive late; a worker may crash while sending outputs.

1. Define `publicationKey` for the daily batch and for the streaming window snapshot. Distinguish attempt, input version, and revision.
2. Using Section 5's fixture, add a duplicate PAID event with the same ID and a different amount. Specify handling rules and assertions.
3. Design manifest and result tables for two tenants; prove keys cannot collide across tenants.
4. Draw transaction boundaries for writing results, updating "DONE" status, and emitting broker notifications. If no shared transaction exists, add an outbox.
5. Simulate a lost ACK after commit and restart the batch with the same publication key. Inspect the tables and retry status.
6. Introduce a late event changing an already-published window's total. Design a new revision and a query ensuring dashboards show only the active version.
7. State the exact "effective-once" boundary the system guarantees, and identify which adapters or consumers still need deduplication.

A complete solution includes **business invariants**, key structure, commit/retry diagrams, fault-injection tests, and queries verifying final row counts—including the case where publication succeeded but the caller never received confirmation.

## 13. Production Readiness Checklist

- [ ] Logical publication unit is explicitly defined by tenant, dataset, time, revision, and processing version as needed.
- [ ] Publication key is stable across retries; attempt ID is used solely for tracing.
- [ ] Sources and references are pinned for reproducibility; outputs have canonical fingerprints.
- [ ] Sink enforces strong unique constraints/commit protocols; never relies on `SELECT` then `INSERT`.
- [ ] Manifest and result rows share a transaction or an equivalent verified publication protocol.
- [ ] Retries after timeouts/commits neither add rows nor inflate totals.
- [ ] Same key with differing fingerprint raises a conflict rather than silently overwriting.
- [ ] Late events, corrections, and backfills have explicit revisions/sequences handled properly by consumers.
- [ ] Streaming sources, dedup state, checkpoints, and sinks have accurately documented guarantee boundaries.
- [ ] Where brokers/downstream exist, outbox and consumer idempotency are tested under retries.
- [ ] Tests cover crashes, mid-transaction faults, concurrent attempts, and lost post-commit ACKs.
- [ ] Metrics distinguish first commits, retries, conflicts, failures, and backlogs, with runbooks ready.

A sound pipeline protects **both computation and publication**. When the same logical work always maps to a stable key, the sink writes inside a uniquely constrained transaction, and retries verify committed state, systems can rerun batches, restart consumers, or reschedule workers without duplicating published results. Across multiple systems and continuous streaming updates, preserve this core principle while extending the contract with revisions, durable state, commit protocols, outboxes, and consumer idempotency.
