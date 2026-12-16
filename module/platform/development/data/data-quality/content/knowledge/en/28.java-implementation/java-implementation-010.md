# Batch Reading with JDBC and Resource Management

**Chapter:** Java Implementation  
**Module:** `DATA_QUALITY`  
**Language:** English

A data quality job may need to read millions of records from PostgreSQL, evaluate business rules, and persist results. The naive approach—`SELECT *`, collecting every row into a `List` via JDBC, and checking them in Java—easily triggers **`OutOfMemoryError`**, holds database connections open too long, exhausts the connection pool, stalls the pipeline, and causes an aborted run to falsely report “0 errors”. Conversely, an application setting `setFetchSize(500)` can still over-buffer data, read inconsistent snapshots, or miss failing records if the author does not understand **JDBC drivers, transactions, cursors, pagination, resource management, and measurement states**.

This lesson teaches how to perform **batch reading with JDBC** correctly from both an engineering and **`DATA_QUALITY`** standpoint: safeguarding **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Examples combine Java 17+, JDBC 4.2, PostgreSQL SQL, data profiling, rules and metrics, anomaly detection, defective-record management, and pipeline monitoring. Learners also evaluate `fetchSize`, server-side cursors, keyset pagination, scoped reads, backpressure, retries, connection pools, and resource limits.

**Primary runnable examples use PostgreSQL + pgJDBC.** `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and `try-with-resources` are standard JDBC interfaces; **streaming, prefetch, and cursor mechanics differ across drivers**. Queries labeled `PostgreSQL` must not be assumed portable to MySQL, SQL Server, Oracle, or BigQuery. All figures and customer/transaction IDs in this lesson are **synthetic**; never use real user data or real currency. Production deployments must verify driver versions, session settings, access permissions, security policies, and approved SLAs.

## Learning Objectives

After completing this lesson, you will be able to:

1. Describe the `DataSource → Connection → PreparedStatement → ResultSet` lifecycle and ownership/closure responsibilities of each resource.
2. Distinguish `fetchSize`, JDBC batch writes, `OFFSET/LIMIT` pagination, keyset pagination, chunking, server cursors, and streaming.
3. Use `try-with-resources` to close JDBC objects cleanly on both success and exception paths.
4. Read millions of records in **bounded memory** instead of materializing an entire `ResultSet` into a `List`.
5. Configure PostgreSQL pgJDBC forward-only cursors under the required conditions (transaction, auto-commit, fetch size) and **verify** runtime behavior.
6. Use `PreparedStatement` with typed parameter binds; enforce tenant/source/business-date scoping to avoid SQL injection and cross-tenant reads.
7. Understand `READ COMMITTED`, `REPEATABLE READ`, and snapshot consistency across one cursor vs multiple pages or transactions.
8. Select deterministic ordering, composite cursors, immutable source snapshots, or snapshot attestation for keyset pagination.
9. Control deadlines, query timeouts, cancellations, job aborts, connection pools, backpressure, and read-replica lag.
10. Separate raw physical receipts, logical business IDs, source revisions, duplicates, conflicts, and defective-record policies.
11. Produce `rows_seen`, `eligible_count`, `invalid_count`, `missing_count`, and `check_error` metrics with accurate **denominators** and measurement states.
12. Use `rs.wasNull()` or nullable typed getters so SQL NULL never becomes 0; read timestamps with proper logical types and timezones.
13. Classify runtime failures as `CHECK_ERROR/UNKNOWN` rather than declaring `COMPLETE/PASS` from partial data.
14. Write automated tests for 60 boundary cases—from completely absent sources to mid-cursor failures, retries, late arrivals, duplicate revisions, and timeouts.
15. Integrate JDBC scan outcomes into evidence-backed quality gates supporting versioning, auditability, backfill/replay, and rollback.

## 1. What Does “Batch Reading” Actually Mean?

“Batch reading” conflates **at least four** distinct mechanisms:

| Term | Exact Definition | Example | Guarantees Full Source Coverage? |
| --- | --- | --- | --- |
| **JDBC fetch size** | Hint to the driver for roughly how many rows to fetch per network round trip; behavior is driver-dependent. | `statement.setFetchSize(500)`. | **No**. Cursor/driver behavior, query plans, and consumers still matter. |
| **Server-side cursor** | Server maintains query state while the client streams rows incrementally. | pgJDBC cursor-based fetch. | **No**. Transactions, connections, or timeouts can abort mid-stream. |
| **SQL pagination** | Each page executes a bounded `SELECT`. | `LIMIT 500` + keyset cursor. | **No**. Must exhaust every page over a consistent snapshot. |
| **JDBC batch write** | Groups multiple `INSERT/UPDATE/DELETE` statements for batched transmission. | `addBatch()/executeBatch()`. | Not a read mechanism; has its own transaction/partial-failure semantics. |
| **Business batch** | Events belonging to a period/tenant/source/snapshot. | `A/CHECKOUT/2026-12-09`. | Only once expected sources/manifests/keys are reconciled. |
| **Chunk checkpoint** | Marks a completed key range/partition for restartability. | Page sequence, key bounds. | Only when checkpoints commit atomically with valid evidence. |

**Core takeaway:** finishing a JDBC cursor or `while (rs.next())` loop does not prove source data is complete. It proves only that the client consumed all rows returned by **one query/transaction in its observed state**. Proving completeness requires an **expected source registry, authoritative manifest, snapshot, eligible keys, and reconciliation**.

### 1.1. Two Independent Dimensions: Operational and DQ Correctness

A sound implementation must satisfy both simultaneously:

~~~text
Operational correctness:
  bounded memory, connection count and lifespan
  no leaked ResultSet/Statement/Connection
  deterministic cancellation and timeout behavior
  safe recovery, observability and authorization

Data-quality correctness:
  expected business population covered
  consistent source/reference/policy snapshot
  no silently skipped or counted-twice logical keys
  rule failures distinguished from checker failures
  accepted/quarantine/hold decisions traceable
~~~

For instance, a loop reading 999 of 1,000 rows before dropping the network connection might log 0 violations simply because the bad row was #1000; it must **never** publish `PASS`. Conversely, a query returning all 1,000 rows containing exact retries still does not yield 1,000 distinct business IDs.

### 1.2. Recommended Architecture

~~~mermaid
flowchart TD
    A[Expected source and rule inventory] --> B[Pin source, reference, policy snapshots]
    B --> C[Authorize tenant, source and business window]
    C --> D[Acquire bounded JDBC connection]
    D --> E[Read-only transaction and prepared SELECT]
    E --> F[Driver fetch/cursor or keyset pages]
    F --> G[Bounded row consumer and DQ validators]
    G --> H[Bounded findings/aggregate metrics]
    H --> I[Exact expected-key and mandatory-rule reconciliation]
    I --> J{Complete, valid and supported by evidence?}
    J -->|Yes| K[Versioned DQ outcome and release policy]
    J -->|No, violation| L[FAIL or QUARANTINE with evidence]
    J -->|Check failed or missing| M[CHECK_ERROR/PENDING and HOLD]
    K --> N[Release connection, publish safe metrics]
    L --> N
    M --> N
~~~

Never hold a **long-running read transaction** open while calling external APIs, writing huge export files, dispatching notifications, or waiting on analyst input. Isolate side effects into separate stages backed by an idempotent state/evidence store.

## 2. JDBC Lifecycle and Resource Ownership

### 2.1. Objects Involved

| Object | Purpose | Who Should Close It? |
| --- | --- | --- |
| `DataSource` | Supplies connections, often pooled. | Application/pool lifecycle; **do not** close per query. |
| `Connection` | One database session/transaction. | Owning unit-of-work via `finally`/try-with-resources. |
| `PreparedStatement` | Precompiled SQL with bound parameters. | Owning unit-of-work once complete. |
| `ResultSet` | JDBC iterator over query results. | Closed once iteration finishes, before statement/connection. |
| `InputStream/Reader` from a column | Streams large objects (LOBs) if present. | Managed within driver lifecycle; never retain after `ResultSet` closes. |
| `Transaction` | Not an `AutoCloseable` in core JDBC. | Explicit commit/rollback per contract; closing connection does not replace an explicit decision. |
| `ExecutorService` for network timeouts | Application thread pool. | Application lifecycle; never spawn one pool per record. |

**Rule:** whichever scope creates or borrows a resource is responsible for reliable cleanup. With connection pools, `Connection.close()` normally **returns the connection to the pool** rather than closing the underlying TCP socket; you still must never omit `close()` expecting the pool to reclaim it automatically.

### 2.2. Correct: Nested `try-with-resources`

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class SimpleJdbcReader {
    private SimpleJdbcReader() {}

    public static long countRows(DataSource source)
            throws SQLException {
        try (Connection c = source.getConnection();
             PreparedStatement ps =
                 c.prepareStatement("SELECT COUNT(*) FROM dq_receipts");
             ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException(
                    "COUNT(*) returned no result row");
            }
            return rs.getLong(1);
        }
    }
}
~~~

This demonstrates **resource closure**, not a `completeness` check; `SELECT COUNT(*)` still only counts observed receipts in the active snapshot. In Java, resources declared in `try-with-resources` close in **reverse declaration order**: `ResultSet` → `PreparedStatement` → `Connection`. Exceptions thrown during cleanup attach as **suppressed exceptions** on the primary failure; logging/error handling must retain both original and suppressed exceptions rather than overwriting them.

### 2.3. Bug: Returning a `ResultSet` from a Method Whose Connection Already Closed

~~~java
// BUG: returned ResultSet depends on a Connection that was
// closed upon exiting try-with-resources.
public static ResultSet broken(DataSource ds)
        throws SQLException {
    try (Connection c = ds.getConnection();
         PreparedStatement ps =
             c.prepareStatement("SELECT 1")) {
        return ps.executeQuery();
    }
}
~~~

Fix: **iterate and consume the `ResultSet` inside the scope** where the connection and statement remain open, or return a **bounded materialized summary DTO**. Never pass a `ResultSet` into async callbacks executing after the method returns without governing its lifecycle.

### 2.4. Bug: Opening a Connection/Statement Per Row

~~~java
// BUG: N+1 database queries and connection pool exhaustion.
for (String customerId : customerIds) {
    try (Connection c = source.getConnection();
         PreparedStatement ps = c.prepareStatement(
             "SELECT status FROM customers WHERE id=?")) {
        ps.setString(1,customerId);
        // one round trip per customer ...
    }
}
~~~

Better: **set-based SQL joins/anti-joins**, bounded batch lookups, or an authorized, versioned cached reference snapshot. Dropping `tenant_id` from joins “to go faster” creates false parents, cross-tenant matches, and data leaks.

### 2.5. Never Share `Connection`/`ResultSet` Across Threads

Transaction state, cursor position, statement cancellation, and driver internals are normally **thread-unsafe** across concurrent threads sharing one `Connection`/`ResultSet`. Each scan worker should own a dedicated connection within a clear scope. For parallel scans, partition across **strictly disjoint key ranges/partitions**, bound connections via pool limits, and reconcile against the expected manifest so nothing is dropped or double-counted. Never store a shared `static Connection` across DQ threads.

## 3. Why Is `SELECT *` into a `List` Dangerous?

### 3.1. Size by Heap Usage, Not Row Count Alone

Suppose 5 million rows deserialize to Java objects averaging 600 bytes each (hypothetical); holding all of them requires at least:

\[
5{,}000{,}000\times600\ \text{bytes}
=3\ \text{GB}
\]

before accounting for list/array headers, Strings, JDBC buffers, GC copy headroom, or concurrent jobs. `fetchSize=500` **does not** save you if the loop executes `allRows.add(mapRow(rs))` until exhaustion, pinning all 5 million objects.

~~~java
// BUG for unbounded tables; fetchSize does not cap the List.
var allRows = new java.util.ArrayList<Object>();
while (rs.next()) {
    allRows.add(rs.getObject("payload"));
}
~~~

### 3.2. Correct: Incremental Processing with Bounded State

~~~java
// Skeleton pattern; validate() callback must stay memory-bounded
// and avoid logging raw customer payloads.
long rowsSeen = 0;
while (rs.next()) {
    rowsSeen++;
    // validate current row, update counters,
    // write findings to bounded buffer/evidence store
    // using separate controlled unit of work.
}
~~~

If a rule needs exact distinct counts over millions of keys, an in-heap `HashSet` of every ID **still OOMs** even without keeping full rows. Alternatives: push `COUNT(DISTINCT)`/anti-joins down to the database (under proper snapshot and grain), stream ordered keys checking only the previous key under deterministic global order, or use disk-backed/external state with unique constraints and bounded write batches. **Never** substitute approximate sketches on critical hard uniqueness gates when the policy requires exactness.

### 3.3. Projections, Predicates, Ordering, and Indexes

Select only columns the validators require instead of `SELECT *` dragging in PII, JSON blobs, binaries, and wide columns. Scope the query explicitly:

~~~sql
-- PostgreSQL pattern: one required business day/source.
SELECT receipt_id,logical_event_id,source_revision,
       payload_fingerprint,event_type,
       amount_minor,currency,occurred_at,ingested_at
FROM dq_receipts
WHERE tenant_id=?
  AND source_system=?
  AND business_date=?
ORDER BY logical_event_id,source_revision,receipt_id;
~~~

Bind parameters via `PreparedStatement` with typed setters. Never slap on `LIMIT` to “save memory” and still report full coverage; when paginating, consume **all pages** on a consistent snapshot. Note that `ORDER BY` may spill/sort on the server—verify execution plans and indexes. Client-side streaming lowers JVM heap without eliminating server sort/join cost.

## 4. Practice Dataset: Raw Receipts Differ from Business Keys

To measure quality accurately, we build a PostgreSQL fixture containing **9 physical receipts** representing only **6 distinct logical event IDs**, including one exact retry, one legitimate correction, and one same-revision payload conflict.

### 4.1. Grain and Identity

| Identity | Purpose | Example |
| --- | --- | --- |
| `receipt_id` | Each physical message received | 1–9 |
| `(tenant,source,date,logical_event_id)` | Business ID of the event within contract scope | E101 |
| `source_revision` | Source version of the logical event | E105 rev1, rev2 |
| `payload_fingerprint` | Separates exact retries from same-revision conflicts | E103 fp-a/fp-b |
| `source_snapshot_id` | Authoritative immutable input view | S1 |
| `rule_id,rule_version` | Rule semantics per policy | PAID_AMOUNT_NONNEGATIVE/v1 |
| `check_run_id` | Execution attempt of the checker | run-001 |

Distinct physical receipts do not imply distinct business operations. Revision 2 correcting an event does not create a second payment. If `event_id` must be unique across all history, never arbitrarily add `business_date` to the identity just to permit cross-day duplicates.

### 4.2. Raw Receipts Schema Allowing Valid Retries

~~~sql
-- PostgreSQL lab inside an isolated session.
CREATE TEMP TABLE dq_receipts (
  receipt_id BIGINT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  logical_event_id TEXT,
  source_revision INTEGER,
  payload_fingerprint TEXT,
  event_type TEXT,
  amount_minor BIGINT,
  currency TEXT,
  occurred_at TIMESTAMPTZ,
  ingested_at TIMESTAMPTZ
);

INSERT INTO dq_receipts VALUES
 (1,'A','CHECKOUT',DATE '2026-12-09',
  'E101',1,'fp-101','PAID',100,'VND',
  TIMESTAMPTZ '2026-12-09 09:00:00+07',
  TIMESTAMPTZ '2026-12-09 09:00:02+07'),
 (2,'A','CHECKOUT',DATE '2026-12-09',
  'E101',1,'fp-101','PAID',100,'VND',
  TIMESTAMPTZ '2026-12-09 09:00:00+07',
  TIMESTAMPTZ '2026-12-09 09:01:00+07'),
 (3,'A','CHECKOUT',DATE '2026-12-09',
  'E102',1,'fp-102','PAID',-5,'VND',
  TIMESTAMPTZ '2026-12-09 09:02:00+07',
  TIMESTAMPTZ '2026-12-09 09:02:03+07'),
 (4,'A','CHECKOUT',DATE '2026-12-09',
  'E103',1,'fp-103-a','PAID',300,'VND',
  TIMESTAMPTZ '2026-12-09 09:03:00+07',
  TIMESTAMPTZ '2026-12-09 09:03:04+07'),
 (5,'A','CHECKOUT',DATE '2026-12-09',
  'E103',1,'fp-103-b','PAID',301,'VND',
  TIMESTAMPTZ '2026-12-09 09:03:00+07',
  TIMESTAMPTZ '2026-12-09 09:03:05+07'),
 (6,'A','CHECKOUT',DATE '2026-12-09',
  'E104',1,'fp-104','PAID',NULL,'VND',
  TIMESTAMPTZ '2026-12-09 09:04:00+07',
  TIMESTAMPTZ '2026-12-09 09:04:01+07'),
 (7,'A','CHECKOUT',DATE '2026-12-09',
  'E105',1,'fp-105-r1','PAID',900,'VND',
  TIMESTAMPTZ '2026-12-09 09:05:00+07',
  TIMESTAMPTZ '2026-12-09 09:05:01+07'),
 (8,'A','CHECKOUT',DATE '2026-12-09',
  'E105',2,'fp-105-r2','PAID',1000,'VND',
  TIMESTAMPTZ '2026-12-09 09:05:00+07',
  TIMESTAMPTZ '2026-12-09 09:06:00+07'),
 (9,'A','CHECKOUT',DATE '2026-12-09',
  'E106',1,'fp-106','REFUND',-70,'VND',
  TIMESTAMPTZ '2026-12-09 09:05:00+07',
  TIMESTAMPTZ '2026-12-10 00:10:00+07');
~~~

`payload_fingerprint` here is an **illustrative label**. Production needs canonical serialization, a versioned hash algorithm, proper grain, and collision controls—never treat literal `fp-...` strings as cryptographic hashes. The append-only raw receipt table must not enforce `UNIQUE (tenant,event_id)`, which would block legitimate retries and corrections.

### 4.3. Authoritative Manifests and Expected Keys

~~~sql
CREATE TEMP TABLE dq_expected_scopes (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  required BOOLEAN NOT NULL,
  PRIMARY KEY (tenant_id,source_system,business_date)
);

INSERT INTO dq_expected_scopes VALUES
 ('A','CHECKOUT',DATE '2026-12-09',TRUE),
 ('B','CHECKOUT',DATE '2026-12-09',TRUE),
 ('C','CHECKOUT',DATE '2026-12-09',TRUE);

CREATE TEMP TABLE dq_source_manifest (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  manifest_state TEXT NOT NULL,
  source_snapshot_id TEXT,
  expected_distinct_keys BIGINT,
  PRIMARY KEY (tenant_id,source_system,business_date)
);

INSERT INTO dq_source_manifest VALUES
 ('A','CHECKOUT',DATE '2026-12-09','COMPLETE','S1',6),
 ('B','CHECKOUT',DATE '2026-12-09','PENDING',NULL,NULL);

CREATE TEMP TABLE dq_expected_keys (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  logical_event_id TEXT NOT NULL,
  PRIMARY KEY (
    tenant_id,source_system,business_date,logical_event_id
  )
);

INSERT INTO dq_expected_keys VALUES
 ('A','CHECKOUT',DATE '2026-12-09','E101'),
 ('A','CHECKOUT',DATE '2026-12-09','E102'),
 ('A','CHECKOUT',DATE '2026-12-09','E103'),
 ('A','CHECKOUT',DATE '2026-12-09','E104'),
 ('A','CHECKOUT',DATE '2026-12-09','E105'),
 ('A','CHECKOUT',DATE '2026-12-09','E106');
~~~

Scope `B` has a `PENDING` manifest and zero raw receipts; scope `C` sits in the required scope registry with neither manifest nor raw receipts. Both scopes **disappear completely** if queries only scan raw receipts. Scope `A` has a `COMPLETE` manifest expecting 6 keys, yet its raw receipts contain a same-revision conflict and validity defects, preventing an overall PASS.

### 4.4. Basic SQL Profiling

~~~sql
-- PostgreSQL.
SELECT COUNT(*) AS physical_receipts,
       COUNT(DISTINCT logical_event_id)
         AS distinct_business_ids,
       COUNT(DISTINCT (
         logical_event_id,source_revision
       )) AS distinct_event_revisions
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09';
~~~

Expect `physical_receipts=9`, `distinct_business_ids=6`, `distinct_event_revisions=7`. Note that row-constructor `COUNT(DISTINCT (...))` is PostgreSQL syntax; verify dialect support and NULL behavior when porting. These three counts alone still do not expose E103’s conflict, E104’s missing amount, or E102’s negative amount.

### 4.5. Expected Findings

| Event | Receipt(s) | Meaning |
| --- | --- | --- |
| E101 | 1,2 | Exact retry: single logical event. |
| E102 | 3 | `PAID` negative amount -5 → validity FAIL. |
| E103 | 4,5 | Same event/revision, differing fingerprints → CONFLICT/HOLD. |
| E104 | 6 | `PAID` NULL amount → completeness FAIL. |
| E105 | 7,8 | Source correction rev1→rev2, current amount 1000 if contract permits. |
| E106 | 9 | Negative REFUND permitted hypothetically; late ingestion ~15h05m. |
| B/09 | none | Manifest PENDING → UNKNOWN. |
| C/09 | none | Required scope missing manifest → UNKNOWN/MISSING_RESULT. |

Permitting negative E106 is a **synthetic policy for REFUND**, not a universal accounting rule. Demos use anonymous synthetic IDs; never log real sensitive data while profiling or scanning production rows.

## 5. JDBC Fetch Size: A Hint, Never a Row Cap

### 5.1. What Does `setFetchSize` Actually Control?

`Statement.setFetchSize(int)` is a **driver hint** suggesting how many rows to retrieve per network fetch. It **does not**:

- Inject `LIMIT N` into SQL.
- Guarantee each network packet holds exactly N rows.
- Guarantee the driver uses a server-side cursor.
- Make `ResultSet.next()` stop after N rows.
- Prevent the application from stuffing millions of rows into a `List`.
- Prove the full source manifest has been processed.
- Auto-commit checkpoints or release connections after each fetch.

Setting `500` yields varying round trips depending on driver, `ResultSet` type, transaction settings, and server config. Verify actual runtime behavior with memory profilers, network diagnostics, driver telemetry, and query plans.

### 5.2. PostgreSQL pgJDBC: Key Conditions for Cursor Fetching

In modern pgJDBC, cursor-based fetching normally requires:

1. `Connection` inside an active transaction: **auto-commit disabled (`false`)**. When auto-commit is `true`, transactions terminate immediately and server portals cannot persist across fetches.
2. `ResultSet.TYPE_FORWARD_ONLY`. Scrollable result sets typically force different buffering/materialization.
3. `setFetchSize(n)` with a **positive `n`** on the statement (e.g., 500).
4. A `SELECT` query/statement form where the driver supports cursor fetching under active protocol flags (verify at runtime).
5. **Consuming the cursor completely before ending the transaction.** Committing or rolling back early closes the portal/cursor.
6. Never holding a transaction/cursor open while waiting on users, HTTP requests, or unbounded slow consumers.

~~~java
// PostgreSQL pgJDBC: core cursor-read structure.
connection.setAutoCommit(false);
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT receipt_id FROM dq_receipts ORDER BY receipt_id",
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY)) {
    ps.setFetchSize(500);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long receiptId = rs.getLong(1);
            // Bounded processing; do not append to an unbounded List.
        }
    }
}
// Caller must commit/rollback and close connection cleanly.
~~~

This is a fragment rather than a full resource-managed helper (complete implementations appear in sections 7–10). Never flip `autoCommit=false` on a pooled connection and forget to restore/rollback; leaked transactions pin snapshots, locks, and vacuum horizons.

### 5.3. Do Not Confuse Driver Prefetch with SQL `LIMIT`

SQL:

~~~sql
SELECT receipt_id
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY receipt_id;
~~~

returns all 9 matching rows in the snapshot regardless of whether fetch size is 1, 2, 500, or larger. Adding `LIMIT 2` returns only 2 rows—that **alters the query dataset**, not just batch tuning.

### 5.4. `setMaxRows` Is a Different Cap

`Statement.setMaxRows(100)` caps total rows the JDBC `ResultSet` returns per JDBC specification. While useful to protect exploratory ad-hoc queries from runaway scans, **never use it for critical full-scope DQ checks and declare PASS**. A source expecting 100,000 keys cannot be certified by inspecting whichever 100 rows returned first.

### 5.5. Tuning `fetchSize`

| Condition | Consideration | Avoid Concluding |
| --- | --- | --- |
| Very small fetch size | Excessive network round trips and latency. | “Smaller reads are more accurate.” |
| Very large fetch size | Larger client buffers/heap and fetch bursts. | “Fewer round trips is always optimal.” |
| Very wide rows | 500 wide rows with JSON/LOBs can eat many MB. | “500 is always safe.” |
| Slow consumer validation | Long cursor/tx holding time pressures vacuum and pools. | “Slow scans mean higher completeness.” |
| High tenant concurrency | Must cap connection pools and concurrent scans. | “Opening one connection per tenant is fine.” |
| Driver ignores cursor mode | May materialize full result despite `setFetchSize`. | “Setting the hint proves heap is bounded.” |

Measure **p95 row width**, heap, GC pauses, DB cursor memory, query p95, connection hold time, and per-tenant fairness. No single universal `fetchSize` suits every `DATA_QUALITY` job.

## 6. Driver Differences: PostgreSQL, MySQL, SQL Server, Oracle

### 6.1. Read-Mechanism Comparison Matrix

| Driver / Engine | Large-Scan Read Approach | Mandatory Verification Points |
| --- | --- | --- |
| **PostgreSQL pgJDBC** | Active transaction (`autoCommit=false`), `TYPE_FORWARD_ONLY`, positive `fetchSize` for cursor portal path where supported. | Pooling reset behavior, portal lifetime, row buffering, isolation level, driver version. |
| **MySQL Connector/J** | Cursor fetch typically requires `useCursorFetch=true`, server-side prepared statements, and positive `fetchSize`; legacy row-by-row streaming mode uses specific config/fetch values depending on version. | Exact driver version flags, server prep-stmt support, connection exclusivity during stream, timeouts. |
| **SQL Server Microsoft JDBC** | `responseBuffering=adaptive` and streaming `ResultSet` behavior; `fetchSize` does not mirror pgJDBC cursor portals. | Cursor/result-set types, adaptive buffering, client heap, isolation. |
| **Oracle JDBC** | Row prefetch and `setFetchSize` control batch retrieval; cursor/LOB prefetching follows driver-specific rules. | Row prefetch defaults, LOB lengths, session options, resource lifetimes. |
| **H2 / SQLite JDBC in tests** | Cursor/buffering semantics differ significantly, often materializing full results in memory. | Never extrapolate memory/cursor proofs from test DBs to production drivers. |

**Note on BigQuery:** never equate a GoogleSQL client or BigQuery Storage Read API with PostgreSQL JDBC fetch-size semantics; BigQuery uses query jobs and dedicated read/page APIs. This lesson focuses on Java JDBC over RDBMS engines without assuming uniform server cursors everywhere.

### 6.2. MySQL Streaming Specifics

On certain Connector/J versions, cursor fetching needs `useCursorFetch` and `useServerPrepStmts` with positive fetch size; an alternate legacy streaming mode uses a sentinel fetch size (such as `Integer.MIN_VALUE`) on forward-only result sets. Never assume those flags are portable JDBC or invariant across driver upgrades. Read the **manual for your exact driver version** and benchmark memory, throughput, auto-commit behavior, and concurrent statements.

Moreover, an actively streaming `ResultSet` on a MySQL connection commonly **blocks executing any other query on that connection** until rows finish or close. Never issue per-row SQL lookups on the same streaming connection inside `while(rs.next())`; pre-join in SQL or use bounded reference snapshots / a separate pooled connection.

### 6.3. SQL Server Response Buffering and TDS

Microsoft’s JDBC Driver supports adaptive response buffering so huge results aren’t buffered wholesale into the JVM in many scenarios. Yet true runtime behavior hinges on statement options, result-set concurrency, LOB reads, and server cursors. Calling `setFetchSize(500)` never guarantees “the server buffers exactly 500 rows”, because drivers buffer by TDS packets and internal rules.

### 6.4. Oracle Prefetch and LOBs

Row prefetch of 100 works cleanly for narrow rows, whereas huge CLOB/BLOB columns inflate heap fast and require streaming `Reader`/`InputStream` consumption within the active `ResultSet` lifecycle. Whenever structural DQ rules do not inspect full payloads/LOBs, exclude LOB columns from projections.

### 6.5. Evidence-Backed Driver Verification Record

Log a structured driver verification record during testing:

~~~text
engine + server version
JDBC driver artifact + version
JDBC URL properties (redacted)
resultset type / concurrency
autoCommit / transaction isolation / readOnly
fetchSize / network timeout / query timeout
SQL query revision + row width + row count
client peak heap / GC / round trips
connection holding time / server resource cost
observed cursor/fetch behavior
DQ result counts + source snapshot + measurement state
~~~

Never record credentials or JDBC secrets in benchmark artifacts. If cursor behavior hasn’t been runtime-verified, honestly document “fetch hint configured; streaming mode unverified” rather than asserting bounded heap as fact.

## 7. Transactions, Snapshots, and Consistency Across Multi-Row Reads

### 7.1. `READ COMMITTED` Sees Shifting Snapshots Across Statements

In PostgreSQL under `READ COMMITTED`, each statement receives its own snapshot. One cursor streaming within a single `SELECT` differs sharply from issuing 20 separate `SELECT ... LIMIT/OFFSET` queries: new rows committed mid-loop become visible to later pages. A newly inserted smaller key between pages shifts subsequent offsets, skipping or duplicating rows even under deterministic `ORDER BY`. **Snapshot drift** prevents multi-statement scans from reflecting a single point in time.

### 7.2. `REPEATABLE READ` Helps—At an Operational Cost

Running multiple queries inside **one PostgreSQL `REPEATABLE READ` transaction** locks in a consistent transaction snapshot. However:

- Long-lived read transactions pin old row versions, increasing vacuum pressure and table bloat.
- Connection pool slots remain occupied throughout the scan.
- Queries checking expected manifests and raw receipts must share the same consistency scope; external sources outside the DB still require independent snapshot/finality tracking.
- Read replicas can lag behind authoritative primary state despite being internally `REPEATABLE READ`.
- Never call external services and pretend their responses belong to the same DB snapshot.

**Option 1:** short transactions pushing set-based joins/aggregates down to SQL where SQL excels. **Option 2:** bounded cursor scans inside a timeout/lease-guarded transaction. **Option 3:** checkpointed keyset chunks over **immutable versioned source snapshots** (never mutable live tables). Every option must prove coverage and recovery.

### 7.2/7.3. Commit vs Rollback?

For read-only work completing cleanly, calling `commit()` terminates the read transaction explicitly; on exceptions or cancellations, call `rollback()`. **Never commit a DQ `PASS` verdict merely because `SELECT` finished**: rule outcomes, expected manifests/finality, external references, and mandatory executions must reconcile first.

Regarding `Connection.setReadOnly(true)`, JDBC defines it partly as a hint whose enforcement varies by driver and DB; it never replaces database role permissions. Inside pools, borrow/close connections within strict scopes and verify the pool resets session properties if mutated. Examples below borrow dedicated connections from `DataSource` and close them immediately post-scan.

### 7.4. Read Snapshot vs Business Snapshots

~~~text
DB transaction snapshot:
  rows visible to database transaction

Authoritative source snapshot:
  source event batch/offset ranges/manifest version

Reference snapshot:
  FX rate / parent / dimension version used by rule

Business output candidate snapshot:
  exact rows proposed for consumer serving
~~~

`REPEATABLE READ` on one PostgreSQL session **neither** proves upstream producers delivered everything, locks Kafka offsets, **nor** guarantees external reference consistency. Every DQ verdict must pin **exact snapshot IDs** so a PASS on S1 cannot certify candidate S2.

### 7.5. Transaction Isolation Does Not Replace Check Idempotency

Retries can run a worker twice on identical rows, or two workers can race. `REPEATABLE READ` alone does not prevent:

- Two workers emitting duplicate side effects.
- Two evaluation attempts creating duplicate output rows.
- Quarantine findings getting recorded twice.

Enforce durable unique constraints on the **evaluation ledger** keyed by `(scope,rule_version,input_snapshot_id)` and/or `run_id` semantics, using atomic upserts or outbox patterns. Retries must be **safe on re-execution**, not assumed “exactly once” from read isolation.

## 8. Java 17+: Scope, Access Control, and Typed Parameters

### 8.1. Define Scope Explicitly

Instead of `scan(String sql)` accepting arbitrary strings, model `DqScope` explicitly:

~~~java
import java.time.LocalDate;

public record DqScope(
        String tenantId,
        String sourceSystem,
        LocalDate businessDate,
        String sourceSnapshotId) {

    public DqScope {
        if (tenantId == null || tenantId.isBlank()
                || sourceSystem == null
                || sourceSystem.isBlank()
                || businessDate == null
                || sourceSnapshotId == null
                || sourceSnapshotId.isBlank()) {
            throw new IllegalArgumentException(
                "Incomplete DQ scope/snapshot");
        }
    }
}
~~~

`DqScope` is a value object, **not an authorization check**. Security enforcement must verify caller role, owner, purpose, tenant, and source permissions before granting access; clients must never pick arbitrary tenant IDs unchecked.

### 8.2. Typed Parameter Binding—Never Concatenate SQL

**Wrong:**

~~~java
String sql = "SELECT * FROM dq_receipts WHERE tenant_id='"
    + userInputTenant + "'"; // SQL injection risk
~~~

**Right for syntax and data scoping:**

~~~java
String sql = """
    SELECT receipt_id,logical_event_id,event_type,
           amount_minor
    FROM dq_receipts
    WHERE tenant_id=?
      AND source_system=?
      AND business_date=?
    ORDER BY receipt_id
    """;

try (PreparedStatement ps = c.prepareStatement(sql)) {
    ps.setString(1,scope.tenantId());
    ps.setString(2,scope.sourceSystem());
    ps.setDate(3,java.sql.Date.valueOf(scope.businessDate()));
    // Execute and consume inside owning Connection scope.
}
~~~

`PreparedStatement` binds **values**, not schema/table/column identifiers. When assets are chosen dynamically, a trusted catalog must map approved asset IDs to fixed, allowlisted SQL templates—never interpolate table names from HTTP requests.

### 8.3. PostgreSQL `TEMP` Tables Exist Only Within One Session

Section 4’s fixture uses `CREATE TEMP TABLE`. A separate JDBC `DataSource.getConnection()` session **cannot see** temporary tables created inside a standalone `psql` session. To run the Java lab:

- Create the fixture **on the very `Connection`** used for scanning without closing it between setup and read; or
- Create persistent tables in an **isolated lab schema** accessible to the `DataSource`; or
- Inject a test fixture loader into the shared connection/transaction.

Classes below reference `dq_receipts`; confirm table visibility in your test setup. Never create production tables automatically inside a read scanner to “work around” missing temp tables.

### 8.4. Tenant Filters and Access Controls Must Align

Multi-tenant systems may combine database row-level security with **full business-scope binds**. When joining parent dimensions, include tenant, source, and effective-time predicates per contract. Dropping tenant equality “for speed” risks false parents, join fanout, and cross-tenant data leakage.

## 9. Java 17+: Bounded Scanner Using `try-with-resources`

### 9.1. Returned Counts Represent Physical Metrics Only

~~~java
public record RawScanCounts(
        long physicalReceipts,
        long paidPhysicalReceipts,
        long negativePaidPhysicalReceipts,
        long nullAmountPaidPhysicalReceipts) {

    public RawScanCounts {
        if (physicalReceipts < 0 || paidPhysicalReceipts < 0
                || negativePaidPhysicalReceipts < 0
                || nullAmountPaidPhysicalReceipts < 0
                || paidPhysicalReceipts > physicalReceipts) {
            throw new IllegalArgumentException(
                "Invalid raw scan counts");
        }
    }
}
~~~

Naming it `PhysicalReceipts` is deliberate: physical counts are neither distinct business IDs nor final DQ denominators when retries or revisions exist.

### 9.2. Streaming Repository Inside a PostgreSQL Transaction

~~~java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class PgRawReceiptScanner {
    private PgRawReceiptScanner() {}

    private static final String SQL = """
        SELECT receipt_id,event_type,amount_minor
        FROM dq_receipts
        WHERE tenant_id=?
          AND source_system=?
          AND business_date=?
        ORDER BY receipt_id
        """;

    public static RawScanCounts readAll(
            DataSource dataSource, DqScope scope)
            throws SQLException {
        try (Connection c = dataSource.getConnection()) {
            c.setReadOnly(true);
            c.setTransactionIsolation(
                Connection.TRANSACTION_REPEATABLE_READ);
            c.setAutoCommit(false);

            try {
                long rows = 0, paid = 0;
                long negative = 0, missingAmount = 0;

                try (PreparedStatement ps =
                         c.prepareStatement(
                            SQL,
                            ResultSet.TYPE_FORWARD_ONLY,
                            ResultSet.CONCUR_READ_ONLY)) {
                    ps.setString(1,scope.tenantId());
                    ps.setString(2,scope.sourceSystem());
                    ps.setDate(
                        3,Date.valueOf(scope.businessDate()));

                    // pgJDBC: transaction + forward-only
                    // + positive fetch size for cursor path.
                    ps.setFetchSize(500);
                    ps.setQueryTimeout(60);

                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            if (Thread.currentThread()
                                    .isInterrupted()) {
                                throw new SQLException(
                                    "DQ scan interrupted","57014");
                            }
                            rows = Math.addExact(rows,1);
                            String eventType =
                                rs.getString("event_type");
                            if ("PAID".equals(eventType)) {
                                paid = Math.addExact(paid,1);
                                long amount =
                                    rs.getLong("amount_minor");
                                if (rs.wasNull()) {
                                    missingAmount =
                                        Math.addExact(missingAmount,1);
                                } else if (amount < 0) {
                                    negative =
                                        Math.addExact(negative,1);
                                }
                            }
                        }
                    }
                }

                c.commit(); // End read transaction.
                return new RawScanCounts(
                    rows,paid,negative,missingAmount);
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

Expected result on the 9-receipt fixture within the same connection/lab schema:

~~~text
physicalReceipts=9
paidPhysicalReceipts=8
negativePaidPhysicalReceipts=1 (E102)
nullAmountPaidPhysicalReceipts=1 (E104)
~~~

This method **never returns DQ PASS**: it has not verified source snapshot ID inside SQL, resolved revisions/conflicts, or inspected expected scopes B and C. It is a low-level scan primitive controlled by an orchestrator. Production must pin snapshots at the data store and bind attestation to the check run.

### 9.3. `SQLException` Must Never Become a Completed Count

If SQL or the network fails after 5 rows, rollback and **propagate the error to the controller**:

~~~text
measurement_state = CHECK_ERROR
outcome = UNKNOWN
rows_seen_partial = 5 (diagnostic only)
total_rows = UNKNOWN
release = HOLD when mandatory
~~~

Never return `new RawScanCounts(5,3,0,0)` as if scanning finished. `setQueryTimeout(60)` behavior depends on the driver and does not enforce an end-to-end deadline across many fetches + consumer work; enforce wall-clock leases, deadlines, and cancellation in orchestration.

### 9.4. A Scanner Only Measures What It Explicitly Checks

`"PAID".equals(eventType)` is null-safe in Java yet **silently skips `event_type=NULL/unknown`**. Production requires a dedicated `event_type` validity rule and must never equate raw paid receipt counts with eligible business operations when retries/revisions exist. Every DQ metric must explicitly declare denominator, grain, and snapshot.

### 9.5. Connection State Under Pooling

Here, `PgRawReceiptScanner` borrows and owns the `Connection`, so `close()` returns it to the pool. Connection pools and drivers enforce differing reset policies for `autoCommit`, `readOnly`, isolation level, schema, and timezone—verify pool configuration. If a caller injects an externally owned `Connection`, **never close or commit it inside the helper**; separate borrowed vs caller-owned APIs clearly. Never share a `static Connection` across worker threads.

## 10. Mapping `ResultSet` Without Losing SQL `NULL` Semantics

### 10.1. `getLong`/`getInt` Pitfalls with SQL `NULL`

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;

public final class JdbcNullableValues {
    private JdbcNullableValues() {}

    public static Long nullableLong(
            ResultSet rs, String column)
            throws SQLException {
        long value = rs.getLong(column);
        return rs.wasNull() ? null : value;
    }

    public static Integer nullableInt(
            ResultSet rs, String column)
            throws SQLException {
        int value = rs.getInt(column);
        return rs.wasNull() ? null : value;
    }
}
~~~

`ResultSet.getLong("amount_minor")` returns primitive `0` on SQL `NULL`; `rs.wasNull()` must be called **immediately after** reading that column. Omitting it turns E104’s NULL amount into **valid 0**, causing false PASSes in completeness/validity. Worse yet, `invalid_count=NULL` from an unexecuted rule turns into `0`, falsely opening a quality gate!

### 10.2. Mapping DTOs to Proper Logical Types

~~~java
import java.time.OffsetDateTime;

public record ReceiptRow(
    long receiptId,
    String logicalEventId,
    Integer sourceRevision,
    String payloadFingerprint,
    String eventType,
    Long amountMinor,
    String currency,
    OffsetDateTime occurredAt,
    OffsetDateTime ingestedAt) {
}
~~~

On PostgreSQL `timestamptz` with JDBC 4.2 support in pgJDBC:

~~~java
ReceiptRow row = new ReceiptRow(
    rs.getLong("receipt_id"),
    rs.getString("logical_event_id"),
    JdbcNullableValues.nullableInt(rs,"source_revision"),
    rs.getString("payload_fingerprint"),
    rs.getString("event_type"),
    JdbcNullableValues.nullableLong(rs,"amount_minor"),
    rs.getString("currency"),
    rs.getObject("occurred_at",OffsetDateTime.class),
    rs.getObject("ingested_at",OffsetDateTime.class)
);
~~~

Keep mapping strictly **inside** the open `ResultSet` scope. `OffsetDateTime` holds an instant plus offset, not an IANA zone ID; converting to a business date in `Asia/Ho_Chi_Minh` still requires `ZoneId`/calendar rules. For SQL `timestamp without time zone` or MySQL `DATETIME`, never coerce blindly into UTC without an explicit source timezone policy.

### 10.3. Data Findings Differ from Infrastructure Failures

~~~java
public enum RecordDecision {
    ACCEPT, WARN, REJECT, QUARANTINE, HOLD
}

public enum MeasurementState {
    COMPLETE,
    PARTIAL_WITH_CONFIRMED_FAIL,
    PENDING,
    CHECK_ERROR,
    MISSING_RESULT
}

public enum RuleOutcome {
    PASS, FAIL, UNKNOWN, NOT_APPLICABLE
}
~~~

E104 having `amount_minor=NULL` is a **data-level missing finding**; losing the JDBC connection while fetching E104 is **`CHECK_ERROR/UNKNOWN`**. If E102’s negative amount was already observed before the connection dropped, you have at least one confirmed violation while **total count stays unknown**—record `PARTIAL_WITH_CONFIRMED_FAIL`/`FAIL` per policy alongside execution `CHECK_ERROR`, and never report the scan complete.

### 10.4. Java Must Not Auto-Resolve Payload Conflicts

A streaming callback receiving E103 `fp-103-a` followed by E103 `fp-103-b` **must never** pick “last row wins” just because it arrived later in the `ResultSet`. Compare full `(tenant,source,business ID,revision)` and canonical fingerprints; differing payloads on the same revision require **`QUARANTINE/HOLD`**. Preserving evidence beats silent overwrite.

### 10.5. Beware String Equality and Unicode Collation Gaps

Java `String.equals` compares exact code-unit sequences, whereas SQL collations may be case-insensitive or accent-insensitive. If Java canonicalizes keys one way while SQL `GROUP BY` uses another collation, exact distinct counts diverge. Maintain a **versioned canonical key** aligned across SQL and Java rather than assuming identical equality rules.

### 10.6. Never Accumulate Unbounded DTOs or Log Raw Records

~~~java
// BUG: streaming across the network, yet unbounded on heap.
List<ReceiptRow> all = new ArrayList<>();
while (rs.next()) {
    all.add(mapReceipt(rs)); // grows linearly with total rows
}
~~~

Return **compact verified summaries** or stream into a **bounded persistent sink**. Never log `row.toString()` over real records containing sensitive IDs, amounts, timestamps, or metadata; emit `run_id`, reason codes, and opaque evidence references under policy.

## 11. Ordered Streaming by Business Key Without Unbounded `HashSet`s

### 11.1. Why Ordering Is Part of the Algorithm

To detect exact retries and same-revision fingerprint conflicts without holding every event ID in a `HashMap`, ask SQL to sort rows:

~~~sql
-- PostgreSQL. NULL business IDs must be classified separately.
SELECT logical_event_id,source_revision,
       receipt_id,payload_fingerprint,event_type,
       amount_minor
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY logical_event_id NULLS FIRST,
         source_revision NULLS FIRST,
         receipt_id;
~~~

When all receipts sharing a logical ID arrive contiguously, Java only holds **state for the active ID** and flushes when the ID changes. Still verify server execution plans and indexes, as sorting millions of unindexed rows spills to DB disk/temp space. `NULLS FIRST` is PostgreSQL syntax; use appropriate dialect handling when porting.

### 11.2. Group-Level Streaming Must Retain Conflict Flags

Per-logical-ID state machine:

~~~text
start group for E103
  read receipt4: revision1, fingerprint fp-103-a
  read receipt5: revision1, fingerprint fp-103-b
  classify same-revision conflict
  group_result = QUARANTINE
on next ID:
  persist bounded group summary/evidence
  reset group state
~~~

If a single pathological event spans millions of receipts or revisions, even a per-group `Map<revision,fingerprint>` can blow up. **Cap in-memory revisions per event**, spill evidence to durable storage, or pre-aggregate per `(logical_event_id,source_revision)` in SQL so Java only consumes compact conflict summaries. Bounded memory must hold under pathological inputs, not just typical ones.

### 11.3. PostgreSQL Pre-Aggregation for Exact Retries and Conflicts

~~~sql
SELECT tenant_id,source_system,business_date,
       logical_event_id,source_revision,
       COUNT(*) AS physical_receipts,
       COUNT(DISTINCT payload_fingerprint)
         AS distinct_fingerprints,
       COUNT(*) FILTER (
         WHERE payload_fingerprint IS NULL
       ) AS missing_fingerprint_rows
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
GROUP BY tenant_id,source_system,business_date,
         logical_event_id,source_revision
ORDER BY logical_event_id,source_revision;
~~~

Expected:

- E101/rev1: 2 receipts, 1 fingerprint → **exact retry candidate**.
- E103/rev1: 2 receipts, 2 fingerprints → **same-revision conflict**.
- E105 rev1 and rev2: **two distinct source revisions**.

Since `COUNT(DISTINCT fingerprint)` ignores `NULL`, always count missing fingerprints explicitly. Zero distinct fingerprints never proves retries match—it can signal missing fingerprint generation.

### 11.4. Finishing the Last Group Does Not Prove the Source Is Complete

When Java flushes E106’s group, it has only finished rows returned by the query. Because B’s manifest is `PENDING` and C’s manifest is absent, **overall batch completeness remains unverified**. Always reconcile expected inventory **outside** raw `ResultSet` iteration.

### 11.5. Full-Key `ORDER BY` Prevents Cross-Boundary Mixing

Ensure query scoping pins tenant/source/date before grouping, or include them at the front of `ORDER BY` when scanning multiple scopes. Differing SQL collations can reorder or collapse `'abc'` vs `'ABC'`; align SQL ordering with Java’s comparator before trusting ordered streaming.

## 12. Keyset Pagination: Another Batch-Reading Pattern

### 12.1. `OFFSET` and Keyset Differ Fundamentally

~~~sql
-- PostgreSQL: large OFFSET walks and discards many rows.
SELECT receipt_id
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY receipt_id
OFFSET 1000000 LIMIT 500;

-- Keyset by stable receipt_id inside an immutable snapshot:
SELECT receipt_id
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND receipt_id > 1000
ORDER BY receipt_id
LIMIT 500;
~~~

Large `OFFSET` forces the database to scan and skip prior rows repeatedly; keyset pagination uses an indexed range predicate from the last seen key. However, **keyset does not create snapshot consistency on its own**: rows inserted with smaller keys, updates changing sort keys, or deletions between page queries still skip or duplicate records relative to an as-of point. Use an immutable snapshot, pinned cutoff, or stable transaction isolation.

### 12.2. Cursors Must Match the Full `ORDER BY` Tuple

If ordering is `(business_date,logical_event_id,source_revision,receipt_id)`, paginating by `receipt_id` alone is wrong. PostgreSQL composite row comparison:

~~~sql
-- Pattern on full identity order when columns are NOT NULL.
SELECT business_date,logical_event_id,
       source_revision,receipt_id
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND (
       business_date,logical_event_id,
       source_revision,receipt_id
      ) > (
       DATE '2026-12-09','E103',1,5
      )
ORDER BY business_date,logical_event_id,
         source_revision,receipt_id
LIMIT 500;
~~~

**Important caveat:** SQL tuple comparison with `NULL` does not induce a total order matching `NULLS FIRST`; the query above assumes non-NULL cursor keys. When raw inputs contain NULL IDs or revisions, **separate invalid keys first** or use total-order encoding with explicit null flags rather than silently skipping rows. When `business_date` is constant, `(logical_event_id,revision,receipt_id)` suffices while retaining every tie-breaker.

### 12.3. Java 17+: Single-Page Reader with Fixed Query Templates

~~~java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class PgReceiptPages {
    private PgReceiptPages() {}

    public static List<Long> readReceiptIdsPage(
            Connection connection,
            DqScope scope,
            Long afterReceiptId,
            int pageSize) throws SQLException {
        if (pageSize < 1 || pageSize > 1000) {
            throw new IllegalArgumentException(
                "Page size must be 1..1000");
        }
        if (afterReceiptId != null
                && afterReceiptId < 0L) {
            throw new IllegalArgumentException(
                "Negative cursor not allowed");
        }

        final String base = """
            SELECT receipt_id
            FROM dq_receipts
            WHERE tenant_id=?
              AND source_system=?
              AND business_date=?
            """;
        final String sql = base +
            (afterReceiptId == null
                ? " ORDER BY receipt_id LIMIT ?"
                : " AND receipt_id > ?"
                  + " ORDER BY receipt_id LIMIT ?");

        try (PreparedStatement ps =
                 connection.prepareStatement(sql)) {
            ps.setString(1,scope.tenantId());
            ps.setString(2,scope.sourceSystem());
            ps.setDate(
                3,Date.valueOf(scope.businessDate()));
            int i = 4;
            if (afterReceiptId != null) {
                ps.setLong(i++,afterReceiptId);
            }
            ps.setInt(i,pageSize);
            ps.setQueryTimeout(30);

            List<Long> page = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    page.add(rs.getLong("receipt_id"));
                }
            }
            return List.copyOf(page);
        }
    }
}
~~~

This returns **one bounded page of at most 1,000 IDs**. Notice `readReceiptIdsPage` borrows a caller-owned `Connection` and intentionally **never closes or commits it**; the orchestrator must hold snapshot consistency across pages until the terminal empty page, verify completion, and reconcile the manifest before declaring the scan complete. Never concatenate all returned pages into a giant `List` of millions of items.

### 12.4. Page Boundaries and Row-Count Correctness

With `pageSize=3` across 9 receipts:

~~~text
page1: receipt IDs 1,2,3 -> cursor3
page2: 4,5,6 -> cursor6
page3: 7,8,9 -> cursor9
page4: [] -> end-of-query
~~~

This holds only under stable visibility; an insert at `receipt_id=2.5` or an update altering sort order between page 1 and page 2 misses or duplicates rows. Even if auto-generated receipt IDs strictly increase, late upstream arrivals for earlier business dates prevent inferring source finality from max `receipt_id`.

### 12.5. Never Treat Page Cursor Position as a Completeness Denominator

If page 3 fails, `rows_seen_partial=6` and `last_cursor=6` never mean “6/6 business keys PASS”. Cursors mark **technical progress**, not business completeness. To support safe restarts, commit stable snapshot IDs, query/rule versions, cursor state, and chunk completion atomically, then replay idempotently and reconcile expected keys at the end.

## 13. Chunking, Checkpointing, and Crash Recovery

### 13.1. What Belongs Inside a Valid Checkpoint?

~~~text
job_id / run_id / attempt_id
tenant/source/business period
source_snapshot_id / reference_snapshot_id
rule_id / rule_version / policy_version
query_revision / parameter types / collation
chunk_lower_bound / chunk_upper_bound
last_processed_full_key (if ordered)
chunk_result_state / finding-ledger checkpoint
processed_unique_chunk_id
checked_at / worker lease token / fencing generation
~~~

Saving only `last_receipt_id=600` is insufficient: upon restart, new rows with IDs < 600 may have arrived in a live table, or policies/references may have changed. Checkpoints must pin an **immutable snapshot** alongside persisted results.

### 13.2. Committing the Cursor Before Findings Causes Data Loss

~~~text
read rows 1..500
persist last_cursor=500
process fails before writing finding for row 470
restart from 501
row 470 was never evaluated
~~~

The cursor raced ahead of durable DQ findings. Safe protocol:

~~~text
1. Read a deterministic chunk on immutable snapshot.
2. Derive findings and measured coverage for chunk.
3. Commit findings + chunk completion + next cursor atomically
   in a durable output ledger, or use idempotent keys
   with transactional outbox/replay reconciliation.
4. Only then acknowledge chunk completion.
5. Retry incomplete chunks using same semantic version.
~~~

When source and DQ output span separate databases or external systems, a single local JDBC transaction **cannot commit atomically across both**. Rely on idempotent operation keys, durable output ledgers, and reconciliation rather than assuming exactly-once from cursor stability alone.

### 13.3. Half-Open Bounds for Chunk Ranges

~~~text
chunk1: receipt_id >= 1 AND receipt_id < 4
chunk2: receipt_id >= 4 AND receipt_id < 7
chunk3: receipt_id >= 7 AND receipt_id < 10
~~~

Hash-bucket partitioning over canonical business keys also works provided the hash function, bucket count, normalization, and version stay **constant** across retries; never change bucket counts mid-run without invalidating the work manifest. Sparse gaps in key ranges do not prove missing source events—check expected source registries.

### 13.4. Receipts for One Business ID Can Span Chunks

Chunking by `receipt_id` can split E101’s retry, E103’s conflicting fingerprints, and E105’s revisions across chunks. Summing per-chunk distinct counts then **double-counts**. Solutions:

- Shard chunks by **versioned normalized business key** so every revision of an ID lands in one chunk; or
- Stage durable per-key states and run **global reconciliation** after chunk ingestion finishes.

Never report global uniqueness or completeness PASS after chunks complete without cross-chunk reconciliation.

### 13.5. Fencing Prevents Stale Workers from Overwriting Results

If worker A stalls past timeout, the scheduler assigns the chunk to worker B; if A wakes up later, A must not corrupt results. Lease generation / fencing tokens plus unique chunk/semantic evaluation keys reject stale writers. Run states:

~~~text
PENDING -> LEASED -> RUNNING -> PREPARED
  -> COMMITTED -> VERIFIED

timeout or JDBC error -> RETRYABLE_ERROR / CHECK_ERROR
stale lease result -> REJECT_STALE_RESULT
~~~

Durability lives in the **task/evaluation ledger**, not inside long-held read transactions. Never keep a JDBC `Connection` open while waiting on worker leases.

### 13.6. Bounded Buffers and Backpressure

~~~text
read window: up to 500 receipts in client memory
validation: deterministic CPU-only rules, bounded state
finding buffer: at most 200 safe finding references
flush: separate bounded output transaction/pool
checkpoint: persisted with chunk results
~~~

An unbounded `LinkedBlockingQueue` between reader and writer will OOM despite server cursors. Enforce bounded queues/permits and explicit backpressure while budgeting per-worker memory and total pool capacity. Remember that source reads and output writes on separate connections are non-atomic—idempotent replay and final exact reconciliation remain mandatory.

## 14. JDBC `executeBatch()` Is Not Batch Reading

### 14.1. `addBatch`/`executeBatch` Is for Writes

~~~java
// Output finding-ledger write fragment on a separate connection.
// Tables, indexes, permissions, and idempotency policy pre-exist.
String sql = """
    INSERT INTO dq_finding_ledger
      (evaluation_id,rule_id,logical_event_id,reason_code)
    VALUES (?,?,?,?)
    ON CONFLICT (
      evaluation_id,rule_id,logical_event_id,reason_code
    ) DO NOTHING
    """;

try (PreparedStatement ps =
         outputConnection.prepareStatement(sql)) {
    for (Finding f : boundedFindings) {
        ps.setString(1,f.evaluationId());
        ps.setString(2,f.ruleId());
        ps.setString(3,f.logicalEventId());
        ps.setString(4,f.reasonCode());
        ps.addBatch();
    }
    int[] updates = ps.executeBatch();
    // Verify durable output transaction and coverage.
}
~~~

PostgreSQL-specific fragment: `Finding`, `outputConnection`, and `boundedFindings` are managed in an outer scope. Production unique keys usually need **tenant, source, input snapshot, and rule version**; `ON CONFLICT DO NOTHING` can conceal payload mismatches if the key omits evidence details. Never ignore a skipped write if differing reasons or evidence share a key.

### 14.2. `BatchUpdateException` and Partial Updates

`executeBatch()` may return update counts or `SUCCESS_NO_INFO`, and may throw `BatchUpdateException` carrying partial update counts. Auto-commit, driver settings, and transaction mode dictate which statements succeeded prior to failure. Never rely on update-count arrays alone to declare durability; commit, query back committed chunk IDs, verify the output ledger, and reprocess idempotently.

### 14.3. Do Not Write Outputs via Another Statement on a Streaming Connection

Some drivers block extra statements while a `ResultSet` streams, and PostgreSQL read-only transactions reject writes anyway. Clean separation:

~~~text
SOURCE:
  read-only JDBC connection with bounded cursor

OUTPUT:
  separate connection/transaction for durable DQ finding chunks

CONTROLLER:
  pinned source snapshot + idempotent output keys
  checkpoint atomicity + final keyset reconciliation
~~~

Never “fix” blocked writes by enabling `autoCommit=true` on the source connection and destroying cursor/snapshot consistency.

## 15. Completely Silent Sources Must Still Be Checked

### 15.1. Expected-Left Join Instead of Observed-Left

~~~sql
-- PostgreSQL: section 4 fixture.
WITH observed AS (
  SELECT tenant_id,source_system,business_date,
         COUNT(*) AS physical_receipts,
         COUNT(DISTINCT logical_event_id)
           AS observed_business_ids
  FROM dq_receipts
  WHERE business_date=DATE '2026-12-09'
  GROUP BY tenant_id,source_system,business_date
)
SELECT e.tenant_id,e.source_system,e.business_date,
       m.manifest_state,m.source_snapshot_id,
       m.expected_distinct_keys,
       COALESCE(o.physical_receipts,0)
         AS physical_receipts,
       COALESCE(o.observed_business_ids,0)
         AS observed_business_ids,
       CASE
         WHEN m.tenant_id IS NULL THEN 'MISSING_MANIFEST'
         WHEN m.manifest_state <> 'COMPLETE' THEN 'PENDING'
         WHEN m.expected_distinct_keys IS NULL
           THEN 'UNKNOWN_EXPECTED_COUNT'
         WHEN COALESCE(o.observed_business_ids,0)
              = m.expected_distinct_keys
           THEN 'COUNT_MATCH_NEEDS_KEYSET_AND_RULE_CHECK'
         ELSE 'COUNT_MISMATCH'
       END AS check_stage
FROM dq_expected_scopes AS e
LEFT JOIN dq_source_manifest AS m
  ON m.tenant_id=e.tenant_id
 AND m.source_system=e.source_system
 AND m.business_date=e.business_date
LEFT JOIN observed AS o
  ON o.tenant_id=e.tenant_id
 AND o.source_system=e.source_system
 AND o.business_date=e.business_date
WHERE e.required
ORDER BY e.tenant_id;
~~~

Expected:

- **A:** 9 physical receipts, 6 business IDs, expected 6 → `COUNT_MATCH_NEEDS_KEYSET_AND_RULE_CHECK`, **not** PASS due to conflict and validity defects.
- **B:** 0 observed, manifest `PENDING` → `PENDING/UNKNOWN`.
- **C:** 0 observed, required manifest absent → `MISSING_MANIFEST/UNKNOWN`.

A Java scanner iterating only A’s raw rows **never realizes B and C should exist**. The controller must hold an expected source inventory, register mandatory rule expectations even when zero rows arrive, and reconcile expected vs executed checker coverage.

### 15.2. Distinct Count Does Not Prove Exact Keyset Parity

~~~sql
WITH actual AS (
  SELECT DISTINCT tenant_id,source_system,business_date,
         logical_event_id
  FROM dq_receipts
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
    AND logical_event_id IS NOT NULL
),
missing AS (
  SELECT tenant_id,source_system,business_date,logical_event_id
  FROM dq_expected_keys
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
  EXCEPT SELECT * FROM actual
),
extra AS (
  SELECT * FROM actual
  EXCEPT
  SELECT tenant_id,source_system,business_date,logical_event_id
  FROM dq_expected_keys
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
)
SELECT 'MISSING' AS difference,* FROM missing
UNION ALL
SELECT 'EXTRA' AS difference,* FROM extra
ORDER BY difference,logical_event_id;
~~~

Expect zero missing/extra **raw IDs** for A, yet because E103 conflicted, raw key presence still does not mean usable accepted data. Source raw completeness, mandatory rule coverage, and curated product readiness are **three separate conclusions**.

### 15.3. NULL Business Keys Require Their Own Finding

~~~sql
SELECT COUNT(*) FILTER (
         WHERE logical_event_id IS NULL
       ) AS null_business_keys,
       COUNT(*) FILTER (
         WHERE source_revision IS NULL
       ) AS null_revision_rows,
       COUNT(*) FILTER (
         WHERE payload_fingerprint IS NULL
       ) AS null_fingerprint_rows
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09';
~~~

Expect 0/0/0 on the fixture. A mutation test must inject an invalid NULL key to prove `COUNT(DISTINCT)` never hides defective rows. Similarly, `NOT IN (SELECT key FROM raw)` over a nullable subquery evaluates to `UNKNOWN`, dropping missing keys silently.

### 15.4. `COMPLETE` Expected 0 Differs from a Silent Source

If an authoritative manifest verifies `expected_distinct_keys=0` and observed=0, report `COMPLETE_ZERO` with ratio `0/0` undefined/N/A rather than 100%. When the manifest is absent/PENDING or the checker errored, 0 observed is `UNKNOWN`, never PASS.

## 16. Uniqueness: Retries, Revisions, and Conflicts

### 16.1. Per-Revision Fingerprint Checks

~~~sql
-- PostgreSQL. Count missing fingerprints separately.
SELECT tenant_id,source_system,business_date,
       logical_event_id,source_revision,
       COUNT(*) AS physical_receipts,
       COUNT(DISTINCT payload_fingerprint)
         AS distinct_fingerprints,
       COUNT(*) FILTER (
         WHERE payload_fingerprint IS NULL
       ) AS null_fingerprints
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
GROUP BY tenant_id,source_system,business_date,
         logical_event_id,source_revision
ORDER BY logical_event_id,source_revision;
~~~

E101/rev1: 2 receipts, same fingerprint; E103/rev1: 2 fingerprints → **CONFLICT**. E105 rev1 and rev2 are two source revisions, not automatically duplicate business effects. The source contract must guarantee monotonic revision ordering and canonical payload hashing.

### 16.2. Never Use “Last Receipt Wins” on Conflicts

~~~sql
-- DANGEROUS prior to classifying same-revision conflicts.
SELECT DISTINCT ON (
  tenant_id,source_system,business_date,logical_event_id
)
  logical_event_id,amount_minor,source_revision
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY tenant_id,source_system,business_date,
         logical_event_id,source_revision DESC,
         receipt_id DESC;
~~~

This picks E103 amount 301 simply because receipt 5 arrived later, hiding a **same-revision payload conflict** as if it were a legitimate revision. Never rely on `ORDER BY` or transaction sequence to “resolve” business conflicts.

### 16.3. Selecting Current Logical Candidates After Conflict Screening

~~~sql
WITH per_revision AS (
  SELECT tenant_id,source_system,business_date,
         logical_event_id,source_revision,
         COUNT(DISTINCT payload_fingerprint)
           AS fingerprints,
         COUNT(*) FILTER (
           WHERE payload_fingerprint IS NULL
         ) AS null_fingerprints
  FROM dq_receipts
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
  GROUP BY tenant_id,source_system,business_date,
           logical_event_id,source_revision
),
bad_event AS (
  SELECT DISTINCT tenant_id,source_system,business_date,
         logical_event_id
  FROM per_revision
  WHERE logical_event_id IS NULL
     OR source_revision IS NULL
     OR fingerprints <> 1
     OR null_fingerprints > 0
),
good_receipts AS (
  SELECT r.*
  FROM dq_receipts AS r
  WHERE r.tenant_id='A'
    AND r.source_system='CHECKOUT'
    AND r.business_date=DATE '2026-12-09'
    AND r.logical_event_id IS NOT NULL
    AND r.source_revision IS NOT NULL
    AND NOT EXISTS (
      SELECT 1
      FROM bad_event AS b
      WHERE b.tenant_id=r.tenant_id
        AND b.source_system=r.source_system
        AND b.business_date=r.business_date
        AND b.logical_event_id=r.logical_event_id
    )
),
current_event AS (
  SELECT DISTINCT ON (
    tenant_id,source_system,business_date,logical_event_id
  )
    logical_event_id,event_type,amount_minor,currency,
    source_revision,receipt_id
  FROM good_receipts
  ORDER BY tenant_id,source_system,business_date,
           logical_event_id,source_revision DESC,
           receipt_id DESC
)
SELECT * FROM current_event ORDER BY logical_event_id;
~~~

Expect 5 current candidates E101/E102/E104/E105/E106, with E103 HELD. This selects candidates **before business validity/accuracy rules**: negative E102 and NULL E104 remain violations. `DISTINCT ON` is PostgreSQL-specific, and selecting the highest revision assumes trustworthy source revision numbering.

### 16.4. Exact Retries Do Not Prove Duplicate Charges

Seeing two E101 physical receipts does not prove two payment charges occurred. You need an external operation ledger or provider attestation keyed by business operation identity rather than inferring “exactly once” from JDBC fetches or raw receipt deduplication. Read-only transactions never wrap external side effects.

## 17. Validity and Completeness Over Current Candidates

### 17.1. Illustrative Contract Rules

Suppose contract requires `PAID` events to have `amount_minor >= 0`, while `REFUND` obeys a different rule permitting negative values. Across the 4 non-conflicted `PAID` candidates after holding E103:

~~~text
E101 PAID 100  -> valid
E102 PAID -5   -> invalid
E104 PAID NULL -> missing required
E105 PAID 1000 -> valid corrected revision
E103 HELD conflict -> NOT verified current candidate
~~~

`eligible_paid_current=4` is the denominator for **validating current non-conflicted PAID candidates**, distinct from 8 raw PAID receipts. Overall release remains `FAIL/HOLD` due to E103’s conflict and E102/E104’s defects.

### 17.2. Counting Over Current Business Candidates

~~~sql
-- PostgreSQL: illustrative post-current-selection rules.
WITH current_candidates(
  logical_event_id,event_type,amount_minor
) AS (
  VALUES ('E101','PAID',100::BIGINT),
         ('E102','PAID',-5::BIGINT),
         ('E104','PAID',NULL::BIGINT),
         ('E105','PAID',1000::BIGINT),
         ('E106','REFUND',-70::BIGINT)
)
SELECT
  COUNT(*) FILTER (
    WHERE event_type='PAID'
  ) AS eligible_paid_ids,
  COUNT(*) FILTER (
    WHERE event_type='PAID' AND amount_minor IS NULL
  ) AS missing_paid_amount_ids,
  COUNT(*) FILTER (
    WHERE event_type='PAID' AND amount_minor < 0
  ) AS negative_paid_amount_ids
FROM current_candidates;
~~~

Expect `eligible_paid_ids=4`, `missing_paid_amount_ids=1`, `negative_paid_amount_ids=1`. The `VALUES` CTE models output from the current-candidate stage; production queries read from a verified current table/ledger that has already isolated conflicts. Never exclude `amount_minor IS NULL` from the denominator simply because `< 0` yields SQL `UNKNOWN`.

### 17.3. Distinguishing Outcomes from Measurement States

| Scenario | Measurement State | Rule Outcome |
| --- | --- | --- |
| Full scan, zero violations | `COMPLETE` | `PASS` |
| Full scan, E102 negative | `COMPLETE` | `FAIL` |
| Partial scan catches E102 before timeout | `PARTIAL_WITH_CONFIRMED_FAIL` + SQL failure evidence | `FAIL`, total `UNKNOWN` |
| Source B manifest not finalized | `PENDING` | `UNKNOWN` |
| Source C required yet manifest absent | `MISSING_RESULT`/`PENDING` | `UNKNOWN` |
| Checker drops connection / lacks permissions | `CHECK_ERROR` | `UNKNOWN` |
| Optional field inapplicable | `COMPLETE` with `NOT_APPLICABLE` per rule | Excluded from eligible denominator |

A single confirmed critical violation can **block release** even when full total counts remain unknown—yet never report “total errors = 1” before finishing the cursor.

### 17.4. Simple Java Classifier Without Throwing on Dirty Data

~~~java
public enum AmountState {
    PASS, MISSING, NEGATIVE, NOT_APPLICABLE
}

public final class DqAmountRule {
    private DqAmountRule() {}

    public static AmountState classify(
            String eventType, Long amountMinor) {
        if (!"PAID".equals(eventType)) {
            return AmountState.NOT_APPLICABLE;
        }
        if (amountMinor == null) {
            return AmountState.MISSING;
        }
        return amountMinor < 0L
            ? AmountState.NEGATIVE
            : AmountState.PASS;
    }
}
~~~

This classifier **assumes** `eventType` was already validated elsewhere. If `eventType` is NULL or unknown, never mark `NOT_APPLICABLE` and drop the row from overall validity coverage; enforce an explicit `EVENT_TYPE_REQUIRED/VALID_ENUM` rule and track `UNKNOWN_EVENT_TYPE` inside checker coverage.

## 18. Accuracy: Batch JDBC Must Still Reconcile Against Reference Truth

### 18.1. Validity Never Replaces Accuracy

Suppose the ledger is an independent authoritative source pinned at `LEDGER-S1`. E102 has `PAID amount=-5`, failing validity; yet if the ledger also records `-5`, accuracy comparison may agree. Conversely, E105’s corrected `1000` can pass nonnegative validity while failing ledger accuracy (`expected=950`). **Valid format and sign never guarantee factual accuracy.**

~~~sql
-- PostgreSQL fixture. E103 is excluded from accuracy measurement:
-- it is HELD due to conflicting same-revision payloads.
CREATE TEMP TABLE dq_authoritative_amount (
  logical_event_id TEXT PRIMARY KEY,
  expected_amount_minor BIGINT NOT NULL,
  expected_currency TEXT NOT NULL,
  reference_snapshot_id TEXT NOT NULL
);

INSERT INTO dq_authoritative_amount VALUES
 ('E101',100,'VND','LEDGER-S1'),
 ('E102',-5,'VND','LEDGER-S1'),
 ('E104',400,'VND','LEDGER-S1'),
 ('E105',950,'VND','LEDGER-S1'),
 ('E106',-70,'VND','LEDGER-S1');
~~~

This fixture pins **one specific tenant/source/date**; production requires full compound identity keys, reference finality/effective-time rules, and explicit currency/minor-unit contracts. Never copy raw amounts into a “reference” table and claim accuracy passed.

### 18.2. Comparing Values by Business Key and Nullability

~~~sql
-- Consumes current candidates after conflict screening.
WITH current_candidates(
  logical_event_id,event_type,amount_minor,currency
) AS (
  VALUES ('E101','PAID',100::BIGINT,'VND'),
         ('E102','PAID',-5::BIGINT,'VND'),
         ('E104','PAID',NULL::BIGINT,'VND'),
         ('E105','PAID',1000::BIGINT,'VND'),
         ('E106','REFUND',-70::BIGINT,'VND')
),
ledger AS (
  SELECT * FROM dq_authoritative_amount
  WHERE reference_snapshot_id='LEDGER-S1'
),
diff AS (
  SELECT COALESCE(c.logical_event_id,l.logical_event_id)
           AS logical_event_id,
         CASE
           WHEN c.logical_event_id IS NULL
             THEN 'MISSING_CURRENT_SOURCE'
           WHEN l.logical_event_id IS NULL
             THEN 'EXTRA_CURRENT_SOURCE'
           WHEN c.amount_minor IS NULL
             THEN 'MISSING_REQUIRED_AMOUNT'
           WHEN c.currency IS NULL
             THEN 'MISSING_REQUIRED_CURRENCY'
           WHEN c.amount_minor IS DISTINCT FROM
                l.expected_amount_minor
             THEN 'AMOUNT_MISMATCH'
           WHEN c.currency IS DISTINCT FROM
                l.expected_currency
             THEN 'CURRENCY_MISMATCH'
           ELSE 'PASS'
         END AS status
  FROM current_candidates AS c
  FULL OUTER JOIN ledger AS l
    ON l.logical_event_id=c.logical_event_id
)
SELECT * FROM diff
WHERE status <> 'PASS'
ORDER BY logical_event_id;
~~~

Expect E104 `MISSING_REQUIRED_AMOUNT` and E105 `AMOUNT_MISMATCH`. E103 is absent from `current_candidates` due to source conflict; log `NOT_EVALUABLE/PENDING_CONFLICT` explicitly in the evaluation ledger—**never** drop E103 from expected keys or call it PASS. E102 matches ledger accuracy while failing validity.

### 18.3. N+1 Lookups Pin Connections Too Long

Iterating a million receipts in JDBC and issuing `SELECT ledger_amount WHERE id=?` row by row triggers one million round trips and pins source cursors/transactions excessively. Whenever source and compatible reference snapshots live in the same DB, prefer **set-based `JOIN`/anti-join** queries; for external ledgers, stage authorized versioned reference snapshots with bounded lookups. Never make synchronous per-row HTTP calls inside an open read transaction.

## 19. Consistency: Parent References and Temporal Joins

### 19.1. An Unmatched Parent Might Still Be Pending

~~~sql
CREATE TEMP TABLE dq_customer_link (
  logical_event_id TEXT PRIMARY KEY,
  customer_ref TEXT NOT NULL
);

INSERT INTO dq_customer_link VALUES
 ('E101','C1'),('E102','C2'),('E104','C4'),
 ('E105','C5'),('E106','C6');

CREATE TEMP TABLE dq_customer_reference (
  customer_ref TEXT PRIMARY KEY,
  valid_from DATE NOT NULL,
  valid_to DATE NOT NULL,
  CHECK (valid_to > valid_from)
);

INSERT INTO dq_customer_reference VALUES
 ('C1',DATE '2026-01-01',DATE '2027-01-01'),
 ('C2',DATE '2026-01-01',DATE '2027-01-01'),
 ('C4',DATE '2026-01-01',DATE '2027-01-01'),
 ('C5',DATE '2026-01-01',DATE '2027-01-01');

SELECT l.logical_event_id,l.customer_ref,
       CASE WHEN p.customer_ref IS NULL
              THEN 'UNRESOLVED_PARENT'
            ELSE 'PARENT_MATCHED'
       END AS reference_state
FROM dq_customer_link AS l
LEFT JOIN dq_customer_reference AS p
  ON p.customer_ref=l.customer_ref
 AND DATE '2026-12-09' >= p.valid_from
 AND DATE '2026-12-09' < p.valid_to
ORDER BY l.logical_event_id;
~~~

E106/C6 fails to match. If the authoritative customer reference snapshot is still `PENDING`, classify it as `PENDING_REFERENCE`; only confirm an orphan failure once parent finality confirms C6’s absence. Keep validity filters inside the `LEFT JOIN ... ON` clause—moving `p.valid_from` into `WHERE` converts the outer join into an inner join and silently drops orphan rows!

### 19.2. SCD Validity Overlaps and Join Fanout

With Slowly Changing Dimensions (SCD), a child can accidentally match two overlapping parent versions. Count matched parent versions: `0` = missing/pending, `1` = valid, `> 1` = `AMBIGUOUS_PARENT_OVERLAP`. Slapping on `LIMIT 1` or picking an arbitrary parent alters semantics under the guise of optimization.

### 19.3. Never Cross Tenants When Using a Privileged Service Account

In production, foreign-key grains normally bind tenant, source, business identity, and effective time. Even when a JDBC service account holds broad read access across tenants, enforce strict tenant scoping and full join predicates. Findings and parent references must likewise remain restricted by tenant, role, and purpose.

## 20. Timeliness: Event Instants, Ingest Instants, and Business Dates

### 20.1. Computing Elapsed Lag Over Consistent Instant Semantics

~~~sql
-- PostgreSQL: TIMESTAMPTZ represents timeline instants.
SELECT logical_event_id,receipt_id,
       occurred_at,ingested_at,
       EXTRACT(
         EPOCH FROM (ingested_at - occurred_at)
       ) AS ingestion_lag_seconds
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY logical_event_id,receipt_id;
~~~

E106’s lag is **15 hours 05 minutes = 54,300 seconds**. For exact retry E101, receipt 2 arrived later than receipt 1. Timeliness contracts must specify whether lag is measured against **first valid arrival**, **latest revision arrival**, or **each physical receipt**. Never sum retry lags and average them when the SLA measures first valid arrival.

### 20.2. Java 17: Local-Day Half-Open Instant Bounds

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

public final class DqDayWindow {
    private DqDayWindow() {}

    public record InstantRange(
            Instant startInclusive,
            Instant endExclusive) {
        public InstantRange {
            if (startInclusive == null || endExclusive == null
                    || !startInclusive.isBefore(endExclusive)) {
                throw new IllegalArgumentException(
                    "Invalid instant window");
            }
        }
    }

    public static InstantRange localDay(
            LocalDate day, ZoneId zone) {
        if (day == null || zone == null) {
            throw new IllegalArgumentException(
                "Calendar day and zone are required");
        }
        Instant start = day.atStartOfDay(zone).toInstant();
        Instant end = day.plusDays(1)
            .atStartOfDay(zone).toInstant();
        return new InstantRange(start,end);
    }

    public static long elapsedSeconds(InstantRange range) {
        return Duration.between(
            range.startInclusive(),
            range.endExclusive()).getSeconds();
    }
}
~~~

Under `America/New_York` rules, local day `2026-03-08` lasts 23 hours and `2026-11-01` lasts 25 hours. Hence **never** add a hardcoded `86,400` seconds to compute a local calendar day’s end. `atStartOfDay(zone)` applies tzdb gap adjustment rules; domains rejecting midnight gaps/overlaps should verify offsets explicitly via `ZoneRules.getValidOffsets`.

### 20.3. Calendar SLAs Differ from Elapsed Lag

~~~text
ingestion_lag =
  first_ingested_instant - event_instant

business_readiness_lateness =
  verified_ready_instant - original_business_deadline_instant

business_deadline_instant =
  local calendar deadline resolved using approved business zone
~~~

A backfill fixing E102 after the deadline may turn **current validity PASS**, yet historical `on_time_at_original_deadline` remains `FAIL`. Never move the original deadline forward to match re-publication, nor replace `business_date` with `DATE(ingested_at)` in completeness reconciliation.

### 20.4. Receipt Date and Business Date Are Not Interchangeable

E106 belongs to `business_date=09` yet was ingested on day `10`. Querying solely `DATE(ingested_at)=business_date` omits E106. While ingestion-time indexes help detect newly arrived receipts that trigger period re-checks, DQ completeness must still reconcile **expected keys by business date** against the source manifest.

### 20.5. JDBC Timestamp Types

With PostgreSQL `timestamptz` and pgJDBC, `getObject("occurred_at", OffsetDateTime.class)` yields an offset instant when supported; convert via `.toInstant()` before computing elapsed lag. With `timestamp without time zone`, MySQL `DATETIME`, or SQL Server `datetime2`, values hold wall-clock fields only and require explicit timezone/offset policies. Never apply `LocalDateTime.atZone(ZoneId.systemDefault())` as an implicit UTC bridge, since JVM host zones vary.

## 21. Distinguishing Data Errors from JDBC, Driver, and Database Failures

### 21.1. Error Classification Table

| Symptom | Data-Quality Interpretation | Handling |
| --- | --- | --- |
| E102 `PAID` negative amount read cleanly | `VALIDITY_FAIL`, measurement may be `COMPLETE` | Finding/REJECT/HOLD per policy. |
| E104 NULL amount | `COMPLETENESS_FAIL` on required field | Preserve missing reason; never convert to 0. |
| E103 two fingerprints on same revision | `UNIQUENESS/CONSISTENCY_CONFLICT` | Quarantine/hard gate. |
| Source B expected yet manifest pending | `PENDING/UNKNOWN` | Wait for finality and retry check. |
| Source C required yet manifest absent | `MISSING_RESULT/UNKNOWN` | Investigate source registry/manifest. |
| JDBC timeout / lost connection mid-cursor | `CHECK_ERROR/UNKNOWN` | Rollback/close and retry pinned snapshot. |
| JDBC fails to cast time column | `CHECK_ERROR` if schema/adapter bug; `INVALID_TIME` if safe parser caught malformed source value | Separate row-level invalidity from infra failure. |
| DB out of disk / permission denied | `CHECK_ERROR/UNKNOWN` | Incident/permissions fix; never PASS. |
| Client cancellation | `CANCELLED/UNKNOWN` (run lifecycle) | Cleanup, checkpoint/rerun per policy. |
| Expected mandatory rule never ran | `MISSING_RESULT/UNKNOWN` | Block release. |

### 21.2. `SQLState` and `SQLException` Subclasses

JDBC surfaces `SQLException.getSQLState()`, `getErrorCode()`, chained causes, and subclasses including `SQLTransientException`, `SQLNonTransientException`, `SQLRecoverableException`, and `SQLTimeoutException`. Never govern retries via a bare boolean or error string matching:

- `SQLState` class `08` typically signals connection exceptions—verify specifics per driver/server version.
- Serialization/deadlock failures may retry safely when pinned to the **same logical snapshot/operation** with idempotency guards.
- Syntax errors, missing permissions, and schema mismatches must never retry endlessly as transient faults.
- Query timeouts reflect heavy plans, lock contention, network issues, or overload—enforce retry budgets, backoff, and alerts.
- `BatchUpdateException` may reflect partial batch commits—reconcile write-side ledgers before retrying.

### 21.3. Java: Preserving Causes Without Faking Success

~~~java
import java.sql.SQLException;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class DqJdbcFailures {
    private static final Logger LOG =
        Logger.getLogger(DqJdbcFailures.class.getName());

    public static void recordFailure(
            String safeRunId, SQLException e) {
        // Never log raw SQL bind values, PII or credentials.
        LOG.log(Level.WARNING,
            "DQ JDBC failure run=" + safeRunId
            + " sqlState=" + e.getSQLState()
            + " vendorCode=" + e.getErrorCode());
        // Persist run_state=CHECK_ERROR, outcome=UNKNOWN,
        // and access-controlled diagnostic reference.
    }
}
~~~

This logger avoids printing stack traces or messages that might leak bind values. In production, direct detailed diagnostics to redacted, access-controlled sinks while keeping shared metrics scrubbed of JDBC URLs, tokens, or user identifiers.

### 21.4. Conditional, Bounded Retries

~~~text
max_attempts = reviewed configuration
backoff = exponential with bounded jitter
retry only classified transient/recoverable errors
resume only on pinned source/reference/policy snapshot
idempotent chunk + finding ledger keys required
never assume prior partial effects absent
check lease/fencing token before commit
alert after retry budget exhausted
~~~

Never retry a live query after source mutations and append results onto the same `evaluation_id`—that mixes **two distinct populations**. When snapshots shift, open a new evaluation version or re-evaluate the full impacted scope per contract.

### 21.5. Query Timeout Is Not a Job Deadline

`setQueryTimeout(30)` bounds statement execution per driver semantics, yet multiple fetches + consumer work + batch writes can run far longer. Enforce an orchestrator **wall-clock deadline**, cancellation token, lease expiry, connection-acquire timeout, and clean interrupt handling. On deadline breach, mark `CHECK_ERROR/CANCELLED`, block publication, close statements/connections, and requeue cleanly without leaving zombie threads behind.

### 21.6. `Statement.cancel` and Thread Interruption

`Statement.cancel()` requests cancellation without guaranteeing instant server cleanup. `Thread.interrupt()` alone will not unblock every JDBC call immediately. Design driver-aware timeouts/aborts and cleanup, never sharing a connection across concurrent requests. If a network drop leaves write commits ambiguous, read back durable ledgers and reconcile prior to retrying.

## 22. Connection Pools, Backpressure, and Resource Caps

### 22.1. A Pool Is Not an Unbounded Buffer

Suppose a pool allows 20 connections while each streaming scan holds one connection for 15 minutes. Launching 100 tenants concurrently leaves 80 stalled and starves sibling services. Blindly raising pool size to 100 can overload DB workers, memory, and I/O—**lowering overall throughput**. Coordinate:

~~~text
max_worker_concurrency
source_read_pool_size
output_write_pool_size
connection_acquire_timeout
per-tenant fairness/priority
max transaction duration
query timeout + end-to-end job deadline
bounded read and finding queues
retry budget / jitter / circuit breaker
~~~

Size limits via load testing under realistic traffic and gate criticality rather than guessing static constants.

### 22.2. Bounding Concurrency Before Acquiring Connections

~~~java
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;

public final class BoundedDqExecutor {
    private final Semaphore slots;

    public BoundedDqExecutor(int maxConcurrentScans) {
        if (maxConcurrentScans < 1) {
            throw new IllegalArgumentException(
                "maxConcurrentScans must be positive");
        }
        this.slots = new Semaphore(
            maxConcurrentScans,true);
    }

    public <T> T withScanSlot(Callable<T> work)
            throws Exception {
        Objects.requireNonNull(work);
        slots.acquire();
        try {
            return work.call(); // Owns and closes its JDBC connection.
        } finally {
            slots.release();
        }
    }
}
~~~

This `Semaphore` bounds concurrency **inside a single JVM**; across 12 application pods, global pool caps can still be exceeded. Distributed deployments require global scheduler leases, quotas, or fleet-coordinated pool limits. Because `slots.acquire()` waits indefinitely, production should prefer `tryAcquire(timeout)` tied to job deadlines and cancellation.

### 22.3. Separating Read and Write `DataSource`s

Isolating a **read pool** from a **write pool** stops streaming readers from starving finding commits. If both pools hit the same database server, however, budget **combined** sessions, I/O, and memory. Never block inside a read cursor waiting on an output pool slot (risking resource deadlock); use bounded queues and decoupled stages.

### 22.4. Connection Leak Alerts Are Diagnostics, Not Bugs to Silence

Leak-detection timers can trip during legitimate long streaming scans. Instead of disabling leak alerts outright, monitor connection checkout durations, statement execution times, fetch intervals, and `idle in transaction` age while verifying exception-path closure.

### 22.5. Keep `ResultSet` Callbacks Fast

Callbacks should stick to simple parsing/validation, bounded counter updates, or pushing **finding references** into a backpressured bounded sink. Avoid:

- Sending HTTP/email calls per row.
- Waiting on third-party systems or human approvals.
- Running full scans on the same connection.
- Serializing giant unbounded JSON/object graphs.
- Logging every row verbatim (overwhelming log pipelines).
- Retrying endlessly inside callbacks while keeping cursors open.

Move external lookups into pre-joined reference snapshots or separate bounded stages backed by idempotent replay state.

### 22.6. Read Replicas Cut Load Yet Risk Staleness

Offloading scans to a read replica relieves primary load, yet a lagging replica may lack snapshot S2 even after candidate outputs built from S2. A `PASS` evaluated on replica S1 **never certifies S2**. Always record replica replay positions / snapshot IDs and emit `PENDING_REFERENCE/CHECK_ERROR` whenever replication lags behind required snapshots.

## 23. When to Push Down into SQL Instead of Pulling into Java

### 23.1. Set-Based Pushdown for Data Profiling Aggregates

Relational databases optimize set-based aggregations, joins, and indexes directly where bytes live:

~~~sql
-- PostgreSQL: physical profiling only on the fixture.
SELECT event_type,
       COUNT(*) AS physical_receipts,
       COUNT(*) FILTER (
         WHERE amount_minor IS NULL
       ) AS null_amount_rows,
       COUNT(*) FILTER (
         WHERE amount_minor < 0
       ) AS negative_amount_rows
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
GROUP BY event_type
ORDER BY event_type;
~~~

Expect 8 PAID receipts (1 NULL, 1 negative) and 1 negative REFUND receipt. **Never** substitute physical counts for business grain. Over millions of rows, SQL aggregation eliminates network transfer and JVM CPU compared to streaming raw rows purely to count—provided server CPU/I/O/spill costs and snapshot isolation are accounted for.

### 23.2. When Batch Java Streaming Makes Sense

Java JDBC batch streaming fits best when:

- Rules form stateful machines or complex transforms awkward to maintain safely in SQL under stable scope/snapshots.
- You reuse certified Java validation libraries/schemas with canonical error codes.
- You apply golden-tested, versioned Java serialization/canonicalization.
- Bounded records move into a validated staging sink via idempotent chunks.
- The database lacks required logic and data volumes fit allocated scan budgets.

Conversely, for `COUNT(NULL)`, `MIN/MAX`, or indexed `NOT EXISTS`/`JOIN` checks, inspect SQL pushdown first rather than rebuilding joins with N+1 Java queries.

### 23.3. Finding the First Error Fast Differs from Counting All Errors

~~~sql
-- Early-failure screening on a scope.
SELECT receipt_id
FROM dq_receipts
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND event_type='PAID'
  AND (amount_minor IS NULL OR amount_minor < 0)
LIMIT 1;
~~~

Returning a row proves a **confirmed failure** capable of blocking a critical gate. You still cannot report `invalid_total=1`, because total errors stay `UNKNOWN` until a full scan or exact aggregate runs. If that `LIMIT 1` query times out, zero rows returned never equals zero errors.

### 23.4. Exhausting `ResultSet` Does Not Guarantee `COMPLETE` Source Coverage

A table scanner can run cleanly while an upstream producer still failed to deliver 40% of expected IDs. Certifying completeness requires:

~~~text
authoritative expected source/day scope grid
source manifest state and expected keyset
input snapshot ID/finality
all mandatory rules expected and executed
no critical rule failure
source to candidate keyset reconciliation
evaluation/checker execution evidence
~~~

Missing any mandatory evidence produces `PENDING/CHECK_ERROR/MISSING_RESULT` or `FAIL` per policy—never “100%” just because the loop reached EOF.

### 23.5. SQL Plans and JDBC Fetching Combine Into Total Cost

An unindexed `ORDER BY logical_event_id` can sort 100M rows server-side **before** sending the first batch to Java; `fetchSize=500` does nothing to avoid that sort. Verify plans with `EXPLAIN (ANALYZE, BUFFERS)` in lab/safe runs to inspect partition pruning, sort spills, cardinality estimates, and index scans. Note that `EXPLAIN ANALYZE` actually executes the SQL (including writes if applied to DML), so never treat it as a harmless dry-run for production mutations.

### 23.6. Cap Memory by Byte Row Width, Not Fixed Row Count `N`

If 500 decoded DTOs consume 20 KB each, one fetch holds ~10 MB before overhead; across 10 workers, client heap and driver buffers add up rapidly. Profile row-size distributions (p50/p95/p99), JSON/LOB weights, output queue occupancy, GC pauses, and peak RSS, pruning wide columns from projections. Where drivers materialize results wholly, switch to verified driver streaming options or keyset chunks.

## 24. Turning JDBC Metrics into Evidenced `DATA_QUALITY` Outcomes

### 24.1. Three Distinct Status Layers

| Layer | Subject | Outcome |
| --- | --- | --- |
| **Row decision** | Logical event/field | `ACCEPT/WARN/REJECT/QUARANTINE/HOLD` + reason. |
| **Rule evaluation** | Rule/version over eligible IDs and snapshot | `COMPLETE/PARTIAL/PENDING/CHECK_ERROR/MISSING_RESULT`, counts/outcome. |
| **Product release** | Candidate + mandatory source/rule inventory | `READY/BLOCKED/HOLD` per hard gates. |

Closing a JDBC `Connection` cleanly is operational success—it **does not** cleanse E102’s negative amount. `COMPLETE/FAIL` means measurement succeeded and proved bad data, whereas `CHECK_ERROR/UNKNOWN` means the checker lacked sufficient evidence. Each triggers a different operational runbook.

### 24.2. Evaluation Ledgers Require Explicit Grain

~~~text
tenant_id / source_system / business_period
input_snapshot_id / reference_snapshot_id
rule_id / rule_version / policy_version
eligibility contract / business-key grain
attempt_id / check_run_id
started_at / completed_at / checked_as_of
eligible_distinct_keys / invalid_distinct_keys
measurement_state / outcome / reason_summary
evidence_ref / authorizing_owner
~~~

One check attempt may retry several times. While only one approved current evaluation applies to a scope/rule/snapshot, attempt history must persist every retry. Never confuse `run_id` (execution) with `event_id` (business event).

### 24.3. NULL Counts Are Not True Zeros

~~~sql
-- PostgreSQL lab.
CREATE TEMP TABLE dq_rule_results (
  evaluation_id TEXT PRIMARY KEY,
  source_snapshot_id TEXT NOT NULL,
  rule_id TEXT NOT NULL,
  rule_version INTEGER NOT NULL,
  measurement_state TEXT NOT NULL,
  outcome TEXT NOT NULL,
  eligible_count BIGINT,
  invalid_count BIGINT,
  CHECK (eligible_count IS NULL OR eligible_count >= 0),
  CHECK (invalid_count IS NULL OR invalid_count >= 0),
  CHECK (
    measurement_state <> 'COMPLETE'
    OR (
      eligible_count IS NOT NULL
      AND invalid_count IS NOT NULL
      AND invalid_count <= eligible_count
    )
  )
);
~~~

`invalid_count=0` is valid only when `measurement_state='COMPLETE'`, the expected population reconciled, and all mandatory checks executed. On `PENDING/CHECK_ERROR`, `invalid_count=NULL` encodes `UNKNOWN`; Java must map nullable integers faithfully as shown in section 10. Schema `CHECK` constraints catch structural errors only, never source/referential defects.

### 24.4. Hard Gates Verify Expected Inventory

~~~text
required_sources_covered?
source_manifests_final?
source/current/accepted business keys reconciled?
mandatory_rule_instances_all_present?
no CHECK_ERROR/PENDING for critical rules?
no confirmed critical DQ failures?
reference/policy snapshots match candidate?
historical SLA and privacy checks passed?
~~~

Once all required evidence passes policy, the candidate reaches `READY`. Critical violations yield `BLOCKED`; missing evidence yields `HOLD/UNKNOWN`. Never use weighted quality scores to compensate for missing sources or critical duplicate operations.

### 24.5. SQL Assertions Must Fail CI Explicitly

~~~sql
-- PostgreSQL lab: intentionally raises EXCEPTION because the fixture
-- contains E102 negative PAID amount and E104 missing amount.
DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM dq_receipts
    WHERE tenant_id='A'
      AND source_system='CHECKOUT'
      AND business_date=DATE '2026-12-09'
      AND event_type='PAID'
      AND (
        amount_minor IS NULL OR amount_minor < 0
      )
  ) THEN
    RAISE EXCEPTION
      'DQ hard gate: PAID amount finding exists';
  END IF;
END
$$;
~~~

This block **intentionally fails in the lab**. A bare `SELECT mismatches` returns rows while exiting 0; CI pipelines must propagate SQL errors as nonzero exit codes (e.g., `psql -X -v ON_ERROR_STOP=1`). Notice this single assertion tests one validity rule, not the entire mandatory source/rule gate.

### 24.6. Skipped Checkers Mean `MISSING_RESULT`

If mandatory `SOURCE_COMPLETENESS` never got scheduled, zero result rows appear. Never average whatever results happen to exist and call everything `PASS`: diff expected mandatory rule instances against actual evaluation-ledger rows. `MISSING_RESULT` is absent measurement, never “zero errors”.

## 25. Operational Observability: Track Performance Alongside Quality

### 25.1. Metrics Requiring Explicit Denominators and Scope

| Metric / SLI | Definition / Condition |
| --- | --- |
| `jdbc_connections_in_use` | Active checked-out connections per source/output pool. |
| `jdbc_connection_wait_p95` | Connection acquire latency including timeouts. |
| `jdbc_statement_execution_p95` | Fixed by query revision, driver, dataset, and comparable load. |
| `jdbc_scan_wall_time_p95` | Fetch + consumer loop, not `executeQuery` alone. |
| `jdbc_physical_rows_per_second` | Physical rows/s, never business operations/s. |
| `jdbc_peak_heap_bytes` | Heap/RSS/GC by worker concurrency. |
| `jdbc_fetch_round_trips` | Actual network fetches via driver telemetry—never estimate `rowCount/fetchSize`. |
| `jdbc_transaction_hold_seconds` | Lifetime of DB read transactions/snapshots. |
| `jdbc_query_timeout_count` | Checker errors, not failing DQ record counts. |
| `jdbc_retry_attempts` | Execution retries, never summed into unique business events. |
| `source_manifest_coverage` | Verified final manifests / expected required scopes. |
| `mandatory_rule_coverage` | Completed mandatory evaluations / expected rule instances. |
| `business_key_coverage` | Matched distinct expected keys / expected distinct keys. |
| `invalid_business_key_rate` | Distinct eligible invalid IDs / distinct eligible IDs. |
| `conflicted_event_count` | Logical IDs carrying same-revision payload conflicts. |
| `last_verified_snapshot_age` | Age of the newest actually verified source snapshot. |
| `source_to_usable_lag` | Ready timestamp vs business deadline. |
| `late_revalidation_lag` | Time from late correction receipt to affected-period re-verification. |

Never measure latency p95 strictly over successful runs by **dropping** timed-out attempts; latency dashboards turn falsely green as heavy runs fail. Pair error/coverage rates right beside latency, keeping physical receipts, business keys, and DQ findings in separate denominators.

### 25.2. Auditable Run Evidence

~~~text
safe check_run_id and asset/scope refs
source_snapshot_id / reference_snapshot_id
rule_version / policy_version / SQL revision
JVM and JDBC driver versions
fetch strategy / batch size / resultset type
connection transaction isolation and scope
started_at / ended_at / row progression
physical receipts and distinct ID counts separately
expected and executed source/rule instances
measurement_state / outcome / evidence_ref
~~~

Assigning `sourceSnapshotId="S1"` on a Java DTO **proves nothing** about which snapshot the DB connection read; enforce snapshot attestation in data architecture. Logs contain only safe refs and aggregate metrics—never PII, tokens, or DB credentials.

### 25.3. Tenant Fairness and Read-Replica Lag

Tenant A with 100M receipts can monopolize pools and starve Tenant B’s thousand-row checks past SLA. Enforce bounded global work queues, priorities, and per-tenant quotas while still reconciling full expected scopes. Replicas lagging behind primary source S2 cannot certify S2 via a quick scan of S1—emit `PENDING_REFERENCE/CHECK_ERROR`.

### 25.4. Multi-Signal Alerting Policy

Illustrative gate policy:

~~~text
IF mandatory_evaluation_coverage < 100%
  OR critical_checker_errors > 0
  OR source_manifest_required_coverage < 100%
THEN release = HOLD

IF confirmed_critical_dq_violations > 0
THEN release = BLOCKED

Operational alerts:
  pool checkout p95, queue depth, transaction age,
  GC pressure, source-to-usable SLA, stale snapshot age.
~~~

Thresholds require owner approval. Never treat a `0-row` batch as `PASS` when an expected scope lacks a verified manifest.

## 26. Tuning Benchmarks Without Changing DQ Semantics

### 26.1. Comparing Fetch Sizes on Identical Snapshots

Benchmark `128`, `500`, and `2000` over **identical source snapshots, SQL projections/orderings, policies, and concurrency**. Verify invariant row counts, exact finding IDs/reasons, keyset parity, alongside peak heap, round trips, query/scan p95, connection hold time, DB CPU/I/O/temp spills, pool waits, and retries. Also check write-side ingest throughput whenever adding indexes.

### 26.2. Hypothetical Comparison Table (Not Real Measurements)

| Metric | Fetch128 | Fetch500 | Fetch2000 |
| --- | ---: | ---: | ---: |
| Physical receipts | 1,000,000 | 1,000,000 | 1,000,000 |
| Distinct logical IDs | 990,000 | 990,000 | 990,000 |
| Exact finding IDs | 1,200 | 1,200 | 1,200 |
| JVM peak heap | 220 MB | 310 MB | 610 MB |
| Scan wall-time p95 | 48 s | 29 s | 27 s |
| Connection hold p95 | 48 s | 29 s | 27 s |
| Mandatory rule coverage | 100% | 100% | 100% |

These figures are **purely synthetic**. With a 512 MB JVM heap cap, `fetch2000` violates budget despite having the lowest p95; on wide JSON/LOB rows, even `fetch128` may overflow. There is no universal optimal `fetchSize`.

### 26.3. Sampling Differs from Mandatory Full DQ Checks

Exploratory profiling may sample inputs, labeled `PROVISIONAL/SAMPLED` with explicit error bounds. Never use sampling to certify exact source completeness or critical uniqueness gates. `LIMIT 1` finding one defect proves a failure occurred, **not** that only one defect exists; `LIMIT 100` finding zero defects **never** proves full `PASS`.

### 26.4. SQL Plan and JDBC Fetch Combine into Server Load

An unindexed `ORDER BY logical_event_id` sorts hundreds of millions of rows before sending fetch 1; `setFetchSize(500)` never cuts server sort/join cost. Run `EXPLAIN (ANALYZE, BUFFERS)` safely in lab workloads to verify pruning, row estimates, index vs seq scans, and temp spills. Remember `EXPLAIN ANALYZE` executes the statement—never run it blindly on production DML.

### 26.5. Measure Optimization End-to-End Through Usable Data

If a new index speeds a scan from 20m down to 2m while delaying upstream ingestion by 30m, **business timeliness worsens**. Measure source expected → verified usable snapshot → consumer deadline. On critical checker timeouts, return `CHECK_ERROR/UNKNOWN` and HOLD rather than disabling rules or sampling to keep dashboards green.

## 27. Anti-Patterns to Avoid

| Anti-pattern | Hazard | Proper Practice |
| --- | --- | --- |
| `SELECT *` on a 100M-row table | Pulls LOBs/PII, inflates network and heap. | Narrow projections and approved scope. |
| `setFetchSize(500)` + `List.add` all rows | OOM despite cursor fetching. | Bounded state/aggregates. |
| `setFetchSize` with `autoCommit=true` on pgJDBC assuming cursors | Driver likely buffers full result. | Verify cursor transaction path at runtime. |
| Returning `ResultSet` after `Connection` closes | Invalid closed cursor/result set. | Consume inside `try-with-resources`. |
| Failing to close pooled `Connection` | Pool exhaustion. | Strict scoped ownership and `close()`. |
| Sharing one `Connection` across worker threads | Transaction/cursor corruption. | One connection per unit-of-work. |
| Per-row parent SQL queries | N+1 round trips, long cursors. | Set-based joins / reference snapshots. |
| Calling `getLong` without `wasNull()` | `NULL` silently becomes valid `0`. | Explicit nullable numeric mapping. |
| Grouping purely on raw receipts | Retries inflate business metrics. | Stable business keys and revision policy. |
| Picking “last receipt” with `DISTINCT ON` on conflicts | Masks same-revision corruption. | Detect fingerprint conflicts first. |
| `NOT IN` over nullable subquery | Missing keys vanish into `UNKNOWN`. | `NOT EXISTS` + explicit NULL-key checks. |
| Querying only observed raw rows | Entirely absent sources vanish. | Expected source/manifest registries. |
| Running `LIMIT 100` and reporting full `PASS` | Unverified population coverage. | Full snapshot scan or exact SQL reconciliation. |
| `OFFSET` across live mutable tables | Skips/duplicates pages. | Immutable snapshots + full keyset ordering. |
| Writing cursor checkpoint before findings | Crash drops violations permanently. | Atomic/idempotent chunk output + checkpoint. |
| Summing per-chunk distinct counts | Double-counts IDs spanning chunks. | Global reconciliation or business-key sharding. |
| Synchronous REST calls inside open read cursors | Long transactions and pool exhaustion. | Staged reference snapshots / decoupled async workflows. |
| Retrying failed SQL onto the same evaluation ID | Mixes snapshots / duplicates output. | Pin snapshots, idempotent ledgers, fencing. |
| Labeling all SQL errors “data invalid” | Confuses infra outages with data faults. | Separate `CHECK_ERROR` from rule findings. |
| Dropping timed-out jobs from latency p95 | Artificially clean p95 metrics. | Track coverage and error rates beside latency. |
| Certifying S2 using lagging replica at S1 | Stale attestation. | Verify snapshot/replay positions match. |
| Skipping SQL/Java Unicode/timestamp parity | Keysets and day buckets drift. | Canonical contracts and typed timezones. |
| Logging full `ReceiptRow`s | Security/PII leaks. | Safe reason codes and opaque evidence refs. |
| Raising pool size infinitely to reduce waits | Overloads DB and worsens SLA. | Bounded concurrency and quotas. |
| Skipped checkers defaulting to 0 | `MISSING_RESULT` masquerades as `PASS`. | Expected mandatory registry → `UNKNOWN/HOLD`. |

## 28. Sixty Boundary Test Cases for JDBC and `DATA_QUALITY`

Every test must record `test_id`, source/reference/policy snapshots, required scope, expected state, SQL/Java execution status, findings, and evidence. All cases use **synthetic data**; an unexecuted test fails test coverage rather than proving “0 defects”.

### 28.1. Group A — JDBC Lifecycle, Fetch, and Memory (T01–T15)

| Test | Scenario | Expected Result |
| --- | --- | --- |
| **T01** | `DataSource.getConnection()` fails. | `CHECK_ERROR`, never emit empty `PASS`. |
| **T02** | `ResultSet` returned after `Connection` closes. | Caught invalid lifecycle; consume in scope. |
| **T03** | SQL error mid-`rs.next()`. | `try-with-resources` closes all; rollback, `UNKNOWN` total. |
| **T04** | `ResultSet.close()` also throws `SQLException`. | Original failure preserved with suppressed cleanup error. |
| **T05** | 5M rows materialized into `ArrayList`. | Bounded-memory guard fails test before OOM. |
| **T06** | Fetch hint 500 yet driver buffers entire result. | Driver diagnostic catches buffering; do not claim streaming. |
| **T07** | pgJDBC with `autoCommit=true`. | Reject assumption of active server cursor path. |
| **T08** | pgJDBC forward-only + tx + positive fetchSize. | Runtime cursor behavior and heap verified. |
| **T09** | `setFetchSize(0)` driver behavior. | Never assume 0 enables batch streaming. |
| **T10** | `setMaxRows(100)` against 1,000 expected IDs. | Refuses full `PASS` despite `ResultSet` ending cleanly. |
| **T11** | Wide JSON/LOB rows with `fetchSize=2000`. | Memory benchmark tunes projection/fetch. |
| **T12** | LOB `Reader` retained after `ResultSet` closes. | Invalid resource lifecycle caught. |
| **T13** | 50 workers competing for pool of 20. | Concurrency capped; bounded waits/timeouts enforced. |
| **T14** | One `Connection` shared across two cursor threads. | Rejected/serialized; dedicated owned connections required. |
| **T15** | Statement cancelled mid-fetch. | `CHECK_ERROR/CANCELLED`, zero stale `PASS`; cleanup verified. |

### 28.2. Group B — Keyset, Transactions, and Checkpoints (T16–T30)

| Test | Scenario | Expected Result |
| --- | --- | --- |
| **T16** | `READ COMMITTED`, rows inserted between `OFFSET` pages. | Snapshot drift detected; no exact `PASS`. |
| **T17** | Keyset `pageSize=3` on immutable receipts 1..9. | Pages 1–3, 4–6, 7–9, empty page. |
| **T18** | Keyset cursor using only receipt ID despite composite `ORDER BY`. | Rejected for missing tie-breakers. |
| **T19** | Nullable cursor column. | Null handling / total ordering enforced without silent skips. |
| **T20** | Late source row for earlier `business_date` post-checkpoint. | Triggers re-evaluation of affected snapshot rather than assuming done. |
| **T21** | Cursor 500 persisted before finding for row 470. | Missing finding caught; atomic chunk completion enforced. |
| **T22** | Stale-lease worker A writes after worker B. | Fencing token rejects stale write. |
| **T23** | Source revisions E105 r1/r2 split across chunks. | Global/business-key aggregation resolves current version accurately. |
| **T24** | E103 conflicting receipts split across chunks. | Cross-chunk conflict detected; never last-writer-wins. |
| **T25** | E101 exact retry split across chunks. | Business event counted once; physical receipts twice. |
| **T26** | Very long `REPEATABLE READ` transaction. | Alert fires on transaction age / vacuum / pool hold. |
| **T27** | Transaction committed before `ResultSet` finishes reading. | Invalid cursor or incomplete scan flagged. |
| **T28** | Replica at S1 lagging behind candidate S2. | S1 `PASS` cannot approve S2. |
| **T29** | Ambiguous DB commit after network drop. | Read back durable output ledger/idempotency before retry. |
| **T30** | Chunk retried after `rule_version` changed. | Opens fresh evaluation identity; never mixes metric versions. |

### 28.3. Group C — Six `DATA_QUALITY` Dimensions (T31–T45)

| Test | Scenario | Expected Result |
| --- | --- | --- |
| **T31** | 9 raw receipts vs 6 logical IDs. | Both counts keep separate grains. |
| **T32** | Expected keys E101–E106 exact raw set match. | Raw keyset `MATCH`, still not full product `PASS`. |
| **T33** | Source B `PENDING`, 0 observed. | `PENDING/UNKNOWN`, never `0/0 PASS`. |
| **T34** | Source C required, manifest absent. | `MISSING_MANIFEST/UNKNOWN`. |
| **T35** | Verified manifest expected 0, raw 0. | `COMPLETE_ZERO`, ratio `0/0` N/A. |
| **T36** | PAID E104 `amount=NULL`. | Required completeness `FAIL`; `wasNull=true`. |
| **T37** | PAID E102 `amount=-5`. | Validity `FAIL`, even if ledger matches `-5`. |
| **T38** | E103 same revision, differing fingerprints. | `QUARANTINE/HOLD`, never last-receipt-wins. |
| **T39** | E101 exact retry, identical fingerprint. | Retry increments physical receipt count, not confirmed duplicate charge. |
| **T40** | E105 rev1=900, rev2=1000. | Corrected current amount 1000 per revision contract. |
| **T41** | Ledger expects 950 for E105. | Accuracy mismatch, kept separate from validity. |
| **T42** | Customer C6 parent finality unverified. | `PENDING_REFERENCE`, not premature confirmed orphan. |
| **T43** | Two overlapping SCD parent versions. | Consistency `FAIL` fanout, never `LIMIT 1`. |
| **T44** | E106 `business_date=09`, ingested day 10. | Timeliness lag 54,300s, never filtered out. |
| **T45** | Late correction currently `PASS` after missed deadline. | Historical on-time `FAIL` preserved. |

### 28.4. Group D — Failures, Monitoring, and Governance (T46–T60)

| Test | Scenario | Expected Result |
| --- | --- | --- |
| **T46** | `getLong(invalid_count)` reads SQL `NULL`. | `wasNull` maps to `UNKNOWN`, not `0`. |
| **T47** | `SQLException` after 8/9 receipts. | `CHECK_ERROR/UNKNOWN` total, never `PASS`. |
| **T48** | Partial scan finds E102 prior to timeout. | Confirmed `FAIL`, total invalid count `UNKNOWN`. |
| **T49** | Permission denied on reference table. | `CHECK_ERROR`, never treated as empty reference table. |
| **T50** | JDBC driver reads local wall time mistakenly as UTC. | Semantic timeliness regression `FAIL`; pin types/zone. |
| **T51** | Row callback blocks 30s calling REST per row. | Long-tx alert fires; move to bounded external stage. |
| **T52** | Bounded queue fills up. | Reader backpressures and stays cancel-safe without OOM. |
| **T53** | Worker retries SQL syntax error 100 times. | Classified non-transient; bounded retry budget + alert. |
| **T54** | Connection leak check after `RuntimeException`. | `try-with-resources` returns connection to pool cleanly. |
| **T55** | 10 mandatory checks expected, 9 executed. | `MISSING_RESULT/HOLD` despite 9 `PASS`es. |
| **T56** | `SELECT` catches E102 yet test runner exits 0. | CI propagates assertion failure cleanly. |
| **T57** | `LIMIT 100` runs faster than full scan. | Scope mismatch rejects bogus “optimization”. |
| **T58** | Logs print raw `ReceiptRow` or customer email. | Security failure caught; redact and restrict logs. |
| **T59** | Fast checks over stale source snapshot. | `PENDING/UNKNOWN`; requires read-replica snapshot attestation. |
| **T60** | Weighted score 99.9%, one critical duplicate operation. | `BLOCK`; hard gate remains independent. |

### 28.5. Five Hands-On Drills

**Drill A — Cursor dies before last page**

~~~text
input: 9 receipts, pageSize3, immutable snapshot S1
mutate: throw SQLException during page3 after receipt7
expected: partial progress only, no COMPLETE/PASS;
  cleanup + retry same S1 and idempotent ledger
~~~

**Drill B — Null numeric amount**

~~~text
input: E104 PAID amount_minor=NULL
mutate: mapper uses getLong without wasNull
expected: golden test rejects false value0;
  reported MISSING_REQUIRED_AMOUNT
~~~

**Drill C — Split same-revision conflict**

~~~text
input: E103 receipt4 and receipt5 in different chunks
mutate: per-chunk latest wins, no cross-chunk compare
expected: global conflict detected; QUARANTINE/HOLD
~~~

**Drill D — Source completely absent**

~~~text
input: required source C has no manifest/receipts
mutate: query GROUP BY raw receipts only
expected: source C not silently lost from DQ report;
  MISSING_MANIFEST/UNKNOWN and HOLD
~~~

**Drill E — Stale source / reference snapshots**

~~~text
input: DQ evaluation pass on source S1
mutate: candidate product built from source S2
expected: snapshot mismatch; new S2 evaluation
  required before release, prior evidence retained
~~~

Execute drills strictly on synthetic data inside isolated harnesses. An unrun drill never counts as PASS. Never run chaos drills against live production systems or shared user pools.

## 29. Practice Exercises

### Exercise A — JDBC Resources and Large Data

A service scans 5 million rows, each decoded object hypothetically occupying 600 bytes under a 1 GB JVM heap limit:

~~~java
List<Object> all = new ArrayList<>();
while (rs.next()) {
    all.add(rs.getObject("payload"));
}
~~~

**Tasks:**

1. Why doesn’t `setFetchSize(500)` prevent OOM here?
2. Estimate the minimum object payload memory for 5 million objects (excluding overhead).
3. Redesign the architecture to retain strictly bounded state.
4. Name the three JDBC resources that must close and their closure order.
5. Why shouldn’t a `ResultSet` be returned out of a `try-with-resources` block that closes its `Connection`?
6. If a `SQLException` strikes mid-loop, what is the proper DQ state?
7. List three operational metrics that should be measured.
8. If each row carries a 2 MB CLOB, is `fetchSize=500` still safe?

### Exercise B — Driver Fetch, Transactions, and Pagination

A developer writes:

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql)) {
    ps.setFetchSize(500);
    ResultSet rs = ps.executeQuery();
    // no ResultSet.close; autoCommit defaults true
}
~~~

**Tasks:**

1. Which conditions for pgJDBC cursor-based fetching are missing?
2. Fix the resource closure and transaction flow in Java 17.
3. Contrast `fetchSize=500` with SQL `LIMIT 500`.
4. Why can `setMaxRows(500)` break a quality gate?
5. How can MySQL Connector/J differ from pgJDBC in cursor configuration?
6. Compare large `OFFSET` vs keyset pagination across 1M rows.
7. Should multi-page reads use `READ COMMITTED` or `REPEATABLE READ`?
8. What happens if `ORDER BY id` scans rows whose IDs change after page 1?

### Exercise C — Six DQ Dimensions on the Nine-Receipt Fixture

~~~text
physical receipts=9; distinct logical IDs=6
distinct event revisions=7; expected A IDs=E101..E106
B manifest=PENDING; C manifest=MISSING
~~~

**Tasks:**

1. Why is `9/6` not a completeness rate?
2. How do E101, E103, and E105 differ regarding retries vs revisions?
3. How many non-conflicted current `PAID` eligible IDs exist, and which ones are invalid?
4. E105 current is `1000` vs ledger `950`: which DQ dimension fails?
5. E106’s parent C6 lacks verified reference finality: what is the right verdict?
6. How many seconds late did E106 arrive?
7. E102 is negative yet matches the ledger: contrast validity vs accuracy.
8. Java reads all 9 raw rows cleanly, while B and C went unchecked: what is overall completeness?
9. With E103 on HOLD, how many usable current candidates exist before validity rules?
10. Write a two-way SQL anti-join keyset reconciliation query.

### Exercise D — Checkpoints and Recovery

~~~text
source snapshot S1 immutable
chunk1 receipt IDs 1..3
chunk2 receipt IDs 4..6
chunk3 receipt IDs 7..9

after chunk2:
  last_cursor persisted as 6
  finding for receipt5 NOT persisted
worker crashes
~~~

**Tasks:**

1. How does this checkpoint lose a violation?
2. What is the correct commit protocol for chunk results + cursor?
3. If source snapshot shifts to S2, can you resume cursor 6 under the same evaluation ID?
4. Why can summing per-chunk distinct counts double-count?
5. Design a unique idempotency key for findings.
6. What happens if the stale worker wakes up after its lease passed to a new worker?
7. After a network drop leaves output commit status unknown, is blindly retrying `INSERT` safe?
8. How can chunk partitioning minimize cross-chunk logical event state?

### Exercise E — JDBC Nullable Values and Time Semantics

~~~text
E104.amount_minor = SQL NULL
E106.occurred_at = 2026-12-09 09:05+07
E106.ingested_at = 2026-12-10 00:10+07
business_timezone = Asia/Ho_Chi_Minh
future test timezone = America/New_York
~~~

**Tasks:**

1. What primitive value does `rs.getLong("amount_minor")` return for E104?
2. Which API distinguishes SQL NULL from numeric `0`?
3. Why is `LocalDateTime` not automatically a UTC instant?
4. What is E106’s ingestion lag in the fixture?
5. How do you construct a local-day window from `LocalDate.atStartOfDay(ZoneId)`?
6. Why can New York have 23-hour and 25-hour local days?
7. If timestamp parsing throws in the checker, is that data FAIL or `CHECK_ERROR`?
8. If a backfill fixes data on day 12, does historical on-time status flip to PASS?

### Exercise F — Tuning, Monitoring, and Fail-Closed Gates

~~~text
fetch128: 48s p95, 220MB heap
fetch500: 29s p95, 310MB heap
fetch2000: 27s p95, 610MB heap
JVM heap limit=512MB
mandatory rule instances=2000
completed instances=1920
CHECK_ERROR count=50
MISSING_RESULT count=30
~~~

**Tasks:**

1. Which fetch candidate violates the heap budget?
2. Compute mandatory rule coverage.
3. Why doesn’t a 29s p95 scan prove release readiness?
4. List four resource metrics and four DQ metrics.
5. A query returns zero findings because the checker never ran: what is the state?
6. A confirmed critical invalid row appears prior to timeout: can it block release?
7. Why must latency metrics include timed-out attempts?
8. Suggest performance improvements that neither raise heap limits nor drop records.

### Exercise G — Production `DATA_QUALITY` Architecture

~~~text
100 required tenant/source/day scopes
96 authoritative manifests verified COMPLETE
2000 mandatory rule instances
1920 completed, 50 CHECK_ERROR, 30 MISSING_RESULT
100 million physical receipts per day
98 million distinct business operations per day
late corrections arrive up to 72 hours
source read pool=20 connections
output write pool=10 connections
12 app pods running concurrent scanners
~~~

**Tasks:**

1. Calculate manifest and mandatory rule coverage.
2. Can you declare completeness or batch `READY`?
3. Explain `100M` vs `98M` without guessing 2M exact duplicates.
4. Design pinned snapshots + chunk manifests + an idempotent finding ledger.
5. Enforce fleet-wide concurrency caps rather than per-JVM caps alone.
6. Handle timeouts, interrupts, and retries without dropping findings.
7. Schedule revalidation for late corrections arriving up to 72 hours.
8. Propose six DQ dimensions with one rule/signal per dimension.
9. List at least 10 SLIs/SLOs to monitor alongside query latency.
10. Draft an executive summary stating the release verdict and remediation plan.

## 30. Suggested Answers and Explanations

### Answers A — Resource Lifecycle and Memory

1. `setFetchSize(500)` only hints network fetch batching. The loop still invokes `all.add(...)` on every row, retaining all 5M objects in heap until the end. Network streaming never bounds heap when the consumer collects every object.
2. \(5{,}000{,}000 \times 600 = 3{,}000{,}000{,}000\) bytes ≈ **3 GB decimal**, exceeding the 1 GB heap before object headers, list arrays, and GC overhead.
3. Wrap `try (Connection; PreparedStatement; ResultSet)`, project only needed columns, bind full tenant/source/date predicates, update bounded counters/validators per row, and push findings to a bounded sink. Offload large distinct/grouping operations to SQL or durable per-key state rather than unbounded `HashSet`s.
4. Close `ResultSet`, `PreparedStatement`, and `Connection` in reverse declaration order; `try-with-resources` automates this even on exceptions. Close any streamed LOB readers/streams within driver lifecycle limits.
5. A `ResultSet` is backed by its open statement and connection; once closed, iteration fails. Consume inside the owning scope or return bounded DTO summaries.
6. Emit `CHECK_ERROR/UNKNOWN` indicating incomplete measurement; if a critical data violation appeared prior to the error, preserve the confirmed finding while keeping total count `UNKNOWN` and gating via `HOLD/BLOCK` per policy—never report partial counts as complete.
7. Examples: `peak_heap_bytes`, `connection_hold_p95`, `query_timeout_count`, `connection_pool_wait_p95`, `mandatory_rule_coverage`.
8. No—500 × 2 MB ≈ **1 GB raw payload** before decoding, LOB buffers, and JVM overhead. Omit LOBs unless required by rules, stream LOBs boundedly, shrink `fetchSize`, and benchmark the driver.

### Answers B — Fetch, Transactions, and Pagination

1. pgJDBC cursor fetching normally requires `autoCommit=false`, `TYPE_FORWARD_ONLY` result sets, positive fetch size, and driver-supported `SELECT` execution. The snippet lacks explicit transaction boundaries and cursor confirmation.
2. Open `Connection` in `try-with-resources`, set `readOnly`, isolation, and `autoCommit=false` prior to execution, create a forward-only `PreparedStatement` with bound params and positive `fetchSize`, consume a nested `ResultSet` fully, then `commit()` or `rollback()` before closing (see `PgRawReceiptScanner` in section 9).
3. `setFetchSize(500)` chunks network fetches while returning all matching rows; `LIMIT 500` alters the SQL query to return at most 500 rows, making a single page invalid for full-population certification.
4. `setMaxRows(500)` truncates results silently relative to larger expected business populations, requiring `PARTIAL` or alternative verification rather than full `PASS`.
5. Connector/J uses driver-specific options like `useCursorFetch`, server-prepared statements, and version-specific streaming modes rather than pgJDBC’s portal defaults.
6. Large `OFFSET` pays linear skip costs and drifts across live edits; keyset uses indexed bounds cleanly yet still requires immutable snapshots, full tie-breaking cursors, and global reconciliation.
7. `READ COMMITTED` exposes shifting snapshots across multi-statement scans; `REPEATABLE READ` freezes one transaction snapshot cleanly yet holds vacuum/pool pressure on long jobs. Immutable versioned snapshots often serve multi-hour jobs best.
8. Live inserts/updates/deletes shift sort order, causing skipped or duplicated pages; pin snapshots, carry full stable cursors, or invalidate and restart cleanly.

### Answers C — DQ on the Fixture

1. 9 is physical receipts and 6 is distinct logical IDs; `9/6=150%` divides two mismatched grains rather than measuring completeness. Expected A is 6, and raw exact IDs match `E101..E106`, yet product readiness fails/holds due to conflicts and invalid rows.
2. E101 has two identical receipts for the same revision/fingerprint → exact retry candidate. E103 shares a revision with differing fingerprints → conflict/quarantine. E105 advances rev1→rev2 with an updated payload → valid correction under policy (`1000`).
3. Excluding HELD E103, 4 current `PAID` candidates remain (`E101/E102/E104/E105`): E102 fails nonnegative validity (`-5`), E104 lacks required amount (`NULL`), while E101 and E105 pass nonnegative validity.
4. E105 current `1000` vs ledger `950` → **accuracy mismatch** (`AMOUNT_MISMATCH`), while still passing nonnegative validity.
5. With customer reference finality unconfirmed, missing C6 is `PENDING_REFERENCE/UNKNOWN`, not yet a confirmed orphan; once finalized and still absent, it becomes a confirmed consistency failure.
6. From `2026-12-09 09:05+07` to `2026-12-10 00:10+07` = **15 hours 05 minutes = 54,300 seconds**.
7. E102 (`-5`) matches ledger `-5`, so accuracy passes while validity `amount>=0` fails—record each dimension separately.
8. No—even with all 9 raw receipts read for A, required source B is `PENDING` and C lacks a manifest; batch completeness is `UNKNOWN/HOLD` per policy.
9. Before validity checks, 5 non-conflicted current candidates (`E101/E102/E104/E105/E106`); never call all 5 “valid current” while E102/E104 remain broken.
10. Use `expected EXCEPT actual` for missing and `actual EXCEPT expected` for extra over the full compound key; flag NULL source IDs separately as `INVALID_NULL_KEY` and reconcile multiplicity/decisions (see SQL in section 15).

### Answers D — Checkpoints and Recovery

1. Cursor `6` saved before receipt 5’s finding became durable; restarting from `7` skips receipt 5 forever, dropping the violation permanently.
2. Compute chunk findings/coverage on pinned snapshot S1, commit findings + chunk completion + next cursor **atomically** in the output ledger (or idempotent outbox + reconciliation), then ack the checkpoint and retry incomplete chunks.
3. **No—never continue** cursor `6` onto snapshot S2 under the old `evaluation_id`: memberships and revisions may have shifted. Create a new evaluation version or trigger snapshot invalidation/revalidation.
4. E101, E103, and E105 span multiple receipts/revisions that can cross chunks; summing per-chunk distincts over-counts shared logical IDs. Run global distinct reconciliation or partition by canonical business key.
5. Example: `(tenant_id,source_system,business_date,logical_event_id,rule_id,rule_version,source_snapshot_id,reason_code)` when policy enforces one finding per reason/entity, paired with separate attempt/chunk ledger keys. Check conflicts rather than letting `DO NOTHING` erase mismatched evidence.
6. Fencing/lease generation tokens reject the stale worker’s late writes, preserving the durable owner’s state.
7. Never blindly retry `INSERT`: read back durable output ledgers/checkpoints to classify committed vs uncommitted chunks, then retry idempotently under pinned snapshots/constraints.
8. Shard by stable canonical business keys so all revisions of an ID stay together, or stage per-key outputs followed by global cross-chunk reconciliation.

### Answers E — Nullable Values and Time

1. `rs.getLong("amount_minor")` returns primitive `0L` for SQL `NULL`, masking missing data.
2. Call `rs.wasNull()` immediately after `getLong`, or use tested driver-supported nullable typed getters mapping to `Long` alongside explicit measurement state.
3. `LocalDateTime` holds local wall-clock fields with neither offset nor IANA timezone; without a source timezone/offset policy, local wall times can be ambiguous around DST. Never implicitly bind UTC or `ZoneId.systemDefault()`.
4. E106’s lag is `15h 05m = 54,300s` on timeline instants—distinct from business calendar days (it belongs to day 09).
5. Compute `start=day.atStartOfDay(zone).toInstant()` and `end=day.plusDays(1).atStartOfDay(zone).toInstant()`, querying `occurred_at>=start AND occurred_at<end` with typed instants rather than `BETWEEN ... 23:59:59`.
6. Spring-forward gives a 23-hour day and fall-back gives a 25-hour day in New York timezone rules; compute boundaries via `ZoneId` rather than adding 24 hours.
7. If a safe parser caught malformed source timestamp text, record `INVALID_TIMESTAMP`; if a JDBC driver/schema/permissions failure crashed the checker, record `CHECK_ERROR/UNKNOWN`.
8. No—backfilling clean data can turn current validity `PASS` on re-evaluation, yet missing the original deadline remains a historical timeliness `FAIL/late`.

### Answers F — Performance and Fail-Closed Gates

1. `fetch2000` peaks at 610 MB, breaching the 512 MB heap limit in the synthetic table; never select it solely for lowest p95. Factor in GC, RSS, and concurrency so even `fetch500` gets load-tested properly.
2. `1920/2000 = 96%` mandatory completion coverage, leaving 80 incomplete (`50 CHECK_ERROR`, `30 MISSING_RESULT`).
3. A 29s scan p95 reflects execution speed only—source manifests, exact keysets, 80 missing/error checks, and critical data defects remain unresolved; release stays `HOLD`.
4. Resource metrics: heap p95/peak, connection hold p95, pool wait p95, timeout count, scan p95/CPU/I/O. DQ metrics: source manifest coverage, mandatory rule coverage, invalid eligible-key rate, conflict quarantines, last verified snapshot age, readiness lateness.
5. `MISSING_RESULT/UNKNOWN` when the checker never executed—never “0 violations” or `COMPLETE/PASS`.
6. Yes—confirmed critical invalid rows block release immediately under policy even mid-scan, while total invalid count stays `UNKNOWN` and the SQL attempt error is logged.
7. Excluding timed-out jobs makes success-only p95 look artificially fast as complex jobs drop out; always report error rates, coverage, and timeouts alongside latency.
8. Narrow column projections / drop unneeded LOBs, add scoped SQL predicates/indexes, push aggregates down, enforce bounded parallelism, cache verified reference snapshots, tune joins/sorts—and assert identical exact findings and coverage.

### Answers G — Production Architecture

1. Manifest coverage is `96/100 = 96%` and mandatory rule completion is `1920/2000 = 96%`; 4 source scopes and 80 mandatory rule instances lack sufficient evidence.
2. **No.** Mandatory sources and rules are incomplete, forcing `HOLD/UNKNOWN` even if scanners finished reading all arrived raw receipts.
3. 100M physical receipts vs 98M distinct business operations reflect two grains; the 2M gap mixes exact retries, legitimate corrections, conflicting revisions, rebroadcasts, and invalid IDs—never guess “2M exact duplicate payments”.
4. Pin authoritative source/reference/policy snapshots; issue deterministic key-bounded chunk manifests; persist findings, chunk completions, and checkpoints atomically/idempotently; reconcile expected↔accepted keysets and mandatory coverage at completion.
5. Across 12 pods, uncoordinated per-pod pools of 20 overshoot DB capacity. Define a **global concurrency budget** tied to DB limits using distributed leases/semaphores or scheduler quotas, size per-pod pools accordingly, prioritize critical tenants, and cap combined read+write DB load.
6. Classify `SQLState`/retryability, enforce bounded exponential backoff with jitter, job deadlines, clean cancellation/rollback/closure, worker fencing tokens, pinned snapshots, and idempotent replay—never catch `SQLException` and return empty findings.
7. Route late corrections ≤72h by **business date and source identity**, flag affected past partitions for re-evaluation against proper rule/reference snapshots, retain prior audits and missed original deadlines, invalidate cached `PASS`es, and never restrict scans solely to current `ingested_at`.
8. Completeness: expected keyset/required fields. Validity: event enum / nonnegative PAID amounts. Accuracy: ledger amounts per business ID. Consistency: parent temporal matching. Uniqueness: same-revision fingerprint conflicts / operation-effect ledger. Timeliness: event→first ingestion lag and verified ready time vs original deadline.
9. At least 10 SLIs: connections in use, connection wait p95, scan wall p95, query timeout rate, heap/GC pauses, transaction hold p95, physical rows/s, source manifest coverage, mandatory rule coverage, exact business-key coverage, conflict quarantine rate, reference snapshot age, source-to-usable lag, late recheck lag, and replica lag.
10. Sample executive summary:

   > The synthetic daily dataset holds 100M physical receipts across 98M distinct business operations; we do not classify the 2M difference as duplicate business effects without revision/conflict breakdown. Currently 96/100 required source manifests are verified and 1,920/2,000 mandatory DQ rule instances completed, leaving 50 errored and 30 missing checks. Lacking full evidence, batch readiness remains **HOLD**. Next steps: resolve missing source manifests and failed/missing rule instances, enforce chunk checkpointing/fencing with idempotent finding ledgers, benchmark streaming driver behavior under fleet-wide pool limits, and re-evaluate affected business dates for 72h late corrections prior to considering release.

Under all circumstances, fast query p95 or high weighted scores never compensate for a missing critical business event or an unhandled `CHECK_ERROR`.

## 31. Safe JDBC Batch Reader Implementation Checklist

### 31.1. Data Scope and Business Contract

- [ ] `tenant/source/business_date` resolved strictly from trusted configuration/auth context.
- [ ] Source manifests/finality and expected scope registries stay independent of raw receipts.
- [ ] Exact `source_snapshot_id`, `reference_snapshot_id`, and rule/policy versions are pinned.
- [ ] Business identity grain separates receipts, logical events, source revisions, and operation effects.
- [ ] Exact retries, valid corrections, and same-revision conflicts are handled separately.
- [ ] NULL logical IDs, revisions, and fingerprints are never silently skipped.
- [ ] Rule denominators use eligible distinct business IDs per contract rather than raw `COUNT(*)`.
- [ ] Golden expected-keyset fixtures and two-way reconciliation queries have automated tests.
- [ ] Silent-source rules distinguish expected-empty (`COMPLETE_ZERO`) from pending-empty (`PENDING/UNKNOWN`).
- [ ] Timeliness compares event/ingest/ready instants against business-zone calendars and deadlines.
- [ ] Snapshot mismatches between DQ checks and candidate outputs block `PASS`.

### 31.2. JDBC Lifecycle and Memory

- [ ] `DataSource` configured externally with zero hardcoded credentials.
- [ ] Clear `Connection` ownership guarantees closure on all paths including exceptions.
- [ ] `PreparedStatement` and `ResultSet` managed inside nested `try-with-resources`.
- [ ] Queries project only needed columns—no `SELECT *` or unused LOBs.
- [ ] Typed SQL parameter binds include full tenant/source/date predicates.
- [ ] `ResultSet` is never returned outside its owning connection/statement scope.
- [ ] Mutable `Connection`/`ResultSet` objects are never shared across threads.
- [ ] `getLong`/`getInt` always pair with `wasNull()` on nullable columns/metrics.
- [ ] No unbounded `List` or `HashSet` accumulation regardless of `fetchSize`.
- [ ] Finding buffers and queues enforce strict size caps and backpressure.
- [ ] Peak heap, GC, row widths, and driver buffers benchmarked realistically.
- [ ] Java nullability, timestamp, and Unicode semantics match SQL types and policies.

### 31.3. Driver, Cursors, Isolation, and Pagination

- [ ] JDBC driver and database server versions logged; cursor paths runtime-verified.
- [ ] pgJDBC cursor reads enforce active transaction, `autoCommit=false`, `TYPE_FORWARD_ONLY`, and positive `fetchSize`.
- [ ] Driver options for MySQL, SQL Server, and Oracle are never blindly copied from PostgreSQL.
- [ ] `setFetchSize` treated strictly as a fetch hint—not SQL `LIMIT` or full-scan proof.
- [ ] `setMaxRows`/`LIMIT` never silently truncates critical full-scope populations.
- [ ] Isolation levels and source snapshots stay consistent across multi-page/multi-query runs.
- [ ] Pagination specifies deterministic full-key ordering with all tie-breakers.
- [ ] Cursor nullability, sort ordering, and collations verified cleanly.
- [ ] Terminal page logic and exact expected coverage covered by tests.
- [ ] Long transactions, vacuum bloat, replica lag, and pool hold times budgeted explicitly.
- [ ] Network fetch, statement timeout, query timeout, and end-to-end job deadlines kept distinct.
- [ ] Cancel, interrupt, rollback, close, and suppressed exceptions handled cleanly.

### 31.4. Chunking, Output Writes, and Idempotency

- [ ] Chunk ranges are non-overlapping, deterministic, and versioned.
- [ ] Cross-chunk retries, revisions, and conflicts undergo global reconciliation.
- [ ] Finding-ledger keys capture full semantic identity; `DO NOTHING` never masks payload conflicts.
- [ ] Findings output and cursor checkpoints use atomic or idempotent commit/outbox guarantees.
- [ ] Mid-chunk crashes between read and write cannot silently lose findings.
- [ ] Retries stay pinned to identical source/reference/policy snapshots with attempt auditability.
- [ ] Lease/fencing tokens reject stale worker writes.
- [ ] Ambiguous output commits reconcile against durable ledgers prior to retrying.
- [ ] External APIs/side effects never run inside source read cursor loops.
- [ ] Output writers run on dedicated pool quotas and transaction budgets.
- [ ] Exactly-once business effects use dedicated operation ledgers where required.

### 31.5. Monitoring and Release Controls

- [ ] Expected mandatory rule registry tracks completed, missing, and errored executions.
- [ ] SQL errors, `PENDING`, and `MISSING_RESULT` states preserved cleanly—never coerced to zero.
- [ ] Confirmed critical failures block immediately while partial totals stay `UNKNOWN`.
- [ ] Driver/SQL exceptions classified accurately as retryable vs non-retryable.
- [ ] `CHECK_ERROR` post-timeout never publishes `PASS`.
- [ ] SQL CI assertions verified fail-fast using intentional defect mutations.
- [ ] p50/p95/p99 latency dashboards expose error, timeout, and coverage rates alongside timings.
- [ ] Pool waits/utilization, cursor/query durations, peak heap, and throughput monitored.
- [ ] Source-to-usable lateness and late-correction recheck lag tracked.
- [ ] Privacy, tenant isolation, secure evidence refs, and retention verified.
- [ ] Canary/shadow runs specify clear scope, owner sign-off, and rollback/last-known-good plans.

## 32. Mini-Project: An Auditable JDBC Batch Reader

### 32.1. Goal

Build a **`DATA_QUALITY` scanner** in Java 17+ and PostgreSQL that streams receipts in bounded memory, preserves snapshot consistency, detects violations, and writes auditable evaluation records. Base it solely on section 4’s synthetic fixture—never run against production databases or external files outside your self-managed lab.

### 32.2. Practice Steps

1. Create a PostgreSQL lab schema or load the temporary fixture **on the exact JDBC `Connection`** scanned; confirm 9 physical receipts, 6 distinct logical IDs, and 7 distinct revisions.
2. Create the expected scopes, source manifests, and expected keys from section 4; verify B is `PENDING` and C is missing a manifest.
3. Configure a small bounded-pool `DataSource` with read-only source permissions and zero hardcoded credentials.
4. Implement `DqScope` binding tenant, source, business date, and snapshot without trusting unchecked client tenant selection.
5. Implement `PgRawReceiptScanner` using `try-with-resources`, `TYPE_FORWARD_ONLY`, positive `fetchSize`, read-only transactions, and rollback on errors.
6. Run three `fetchSize` settings over the same fixture confirming identical physical counts (do not infer production speed rankings from this tiny fixture).
7. Read nullable `amount_minor` and verify E104 `NULL` never becomes `0`.
8. Compute raw physical PAID counts separately, then run SQL/Java business-key reconciliation isolating E101 retries, E103 conflict, and E105 correction.
9. Build current candidates holding out E103; verify 4 current `PAID` IDs, negative E102, and missing E104.
10. Add a ledger snapshot expecting `950` for E105; prove accuracy mismatch even though current amount `1000` is nonnegative.
11. Add customer references omitting C6; record `PENDING_REFERENCE` when reference finality is unverified.
12. Compute E106’s 54,300s first-ingestion lag, keeping `business_date=09` despite day-10 ingestion.
13. Implement keyset pagination with stable composite cursors per policy and verify `pageSize=3` across immutable S1.
14. Inject a `SQLException` mid-pagination and verify `CHECK_ERROR`, `UNKNOWN` total, clean resource closure, and zero `PASS` output.
15. Inject a crash after checkpoint persistence but before finding commit; confirm durable idempotent replay preserves E103’s conflict.
16. Separate output finding-ledger writes from read transactions using bounded queues/pools and semantic IDs/fencing.
17. Build a mandatory evaluation registry plus a CI-failing SQL gate catching E102/E104, confirming tests execute at least once.
18. Emit a structured monitoring report covering heap, query latency, pool wait, source coverage, mandatory rule coverage, conflicts, stale snapshots, and business lateness.
19. Write an operational runbook covering retries, cancellation, redacted logs, privacy/retention, canaries, and rollbacks.
20. Produce a complete reconciliation matrix aligning expected keys, raw/business/current counts, finding reasons, measurement states, and release verdict.

### 32.3. Golden Outcomes to Match

~~~text
raw physical receipts for A:               9
distinct logical IDs for A:                6
distinct event revisions for A:            7
exact retry:                                E101
same-revision fingerprint conflict:         E103
legitimate revision candidate:              E105 rev2
raw PAID physical receipts:                 8
raw PAID negative physical rows:            1 (E102)
raw PAID NULL amount physical rows:         1 (E104)
safe current candidates before validity:   5
safe current PAID eligible IDs:            4
current PAID negative IDs:                  1 (E102)
current PAID missing amount IDs:            1 (E104)
ledger amount mismatch:                     E105
unresolved parent:                          E106 (PENDING ref)
late event:                                 E106 (54300s)
source B:                                   PENDING/UNKNOWN
source C:                                   MISSING_MANIFEST/UNKNOWN
JDBC mid-fetch failure:                     CHECK_ERROR/UNKNOWN
SQL hard-gate assertion:                    FAIL as expected
release while critical findings unresolved: BLOCKED/HOLD
~~~

### 32.4. Expected Learner Deliverables

~~~text
architecture diagram and data-grain contract
source/read pool and transaction policy
Java classes for scope, scanner, rule classification
SQL fixtures and source/expected reconciliation
keyset pagination and safe checkpoint pseudocode
60 test-case outcomes and mutation evidence
resource benchmark with same-result proof
monitoring and quality-gate report
privacy/security controls and rollback plan
~~~

This list describes deliverables **within the learner’s own lab workspace**—no additional repository files are required here. Running the SQL/Java fragments may require assembling them into a lab project with matching JDBC driver dependencies; this lesson does not claim live compile/integration execution.

### 32.5. Suggested Grading Rubric

| Criterion | Points |
| --- | ---: |
| Full scope/expected manifests and business grain | 20 |
| JDBC resource lifecycle, typed params, and bounded heap | 20 |
| Cursor/isolation/keyset checkpoint consistency | 15 |
| Six DQ dimensions, rules, and expected-keyset reconciliation | 20 |
| Error taxonomy, idempotent outputs, and hard gates | 15 |
| Performance, monitoring, privacy, and runbook | 10 |
| **Total** | **100** |

Evaluation rubrics **must never** let raw throughput compensate for a missing critical business event, unfinalized reference, or unresolved JDBC checker failure.

## 33. Summary

- **JDBC fetch size hints driver retrieval batching**, never acting as SQL `LIMIT`, forcing server cursors automatically, or bounding memory if code buffers rows in a `List`.
- **`try-with-resources` and explicit ownership** ensure `ResultSet`, `PreparedStatement`, and `Connection` close cleanly even on failure; pooled connections must still be closed to return to the pool.
- **PostgreSQL pgJDBC cursor streaming requires an active transaction, `autoCommit=false`, `TYPE_FORWARD_ONLY`, and positive `fetchSize`** where supported; MySQL, SQL Server, and Oracle have distinct streaming and prefetch rules.
- **Read-only and `REPEATABLE READ` never verify source completeness**: you still need independent expected source manifests, pinned input/reference/policy snapshots, and mandatory checker coverage.
- **Paged and chunked scans must preserve every business key**: deterministic ordering, full composite cursors, immutable snapshots, atomic/idempotent finding persistence, fencing tokens, and global reconciliation.
- **Never equate raw receipts with business operations**: the fixture has 9 receipts, 6 logical IDs, retry E101, conflict E103, and correction E105—counting rows alone corrupts completeness and uniqueness.
- **SQL `NULL` is not numeric zero**: `ResultSet.getLong/getInt` requires `wasNull()` on nullable columns, or E104’s NULL amount turns silently into valid `0`.
- **Data faults differ from checker faults**: confirmed bad rows trigger `FAIL`/quarantine per rules, whereas lost connections, timeouts, and skipped jobs yield `CHECK_ERROR/MISSING_RESULT/UNKNOWN` rather than “zero violations”.
- **All six DQ dimensions demand matching grain and reference snapshots**: completeness by expected keyset, validity by policy, accuracy by ledger, consistency by temporal parent match, uniqueness by event/revision/operation identity, and timeliness by instants against original business deadlines.
- **Measure optimization across the entire pipeline**: JDBC scan p95, pool saturation, heap, SQL plan, index/write amplification, and source-to-usable lateness; faster scans that drop rows or delay upstream sources are invalid optimizations.
- **Quality releases require verifiable evidence**: exact source↔candidate keysets, mandatory rule completion, persisted failures, crisp critical hard gates, matched source/reference snapshots, and enforced privacy/tenant boundaries.

In `DATA_QUALITY`, batch reading with JDBC succeeds only when **bounded resource management + exact dataset scope + rigorous measurement evidence** work together. Only then are pipeline monitoring signals and release gates truly trustworthy.
