# Verifying Data Before, During, and After Conversion

A migration can run every SQL statement to completion and be marked *success* by the tool while still corrupting data: some rows skipped during backfill, a conversion rule rounding money wrongly, newly created records bypassing dual-write, or the application switching reads to a new column before data finishes syncing. Therefore, **a completed migration does not mean data was converted accurately**.

This lesson belongs to the **Data Evolution** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. In Java persistence applications, knowledge of data modeling, transactions, isolation, connections, indexes, durability, and errors must be applied to prove a schema/data change does not break business invariants. The main focus is building **data evidence before, during, and after conversion**, rather than watching migration tool exit codes alone.

> **Core principle:** every migration stage must have clear verification questions, rerunnable measurements, acceptance thresholds, and concrete actions when checks fail. Without sufficient evidence, **never cut over merely because the migration script returned success**.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish structural schema changes, data value conversions, backfill, cutover, and contract.
- Establish a baseline of source data quality, counts, distributions, invariants, and anomalies before migration.
- Define explicit, testable mappings covering nulls, invalid codes, numeric precision, and historical data.
- Design validations running **per batch** without undercounting, double-counting, or mixing incompatible snapshots.
- Prove target data completeness and equivalence to source by **identifying keys, content, and business invariants**, not just `COUNT(*)`.
- Handle concurrent writes, dual-writes, backfill, retries, idempotency, cursors/checkpoints, and data gaps.
- Distinguish checking migration metadata from verifying real data truth in the database.
- Define go/no-go criteria, rollback or roll-forward plans, and post-cutover observability.
- Write PostgreSQL SQL and Java data verification code with resource and load control.
- Design tests incorporating dirty data, concurrency, crashes, failovers, and multi-version applications.

## 2. Precisely Define What "Successful Conversion" Means

A data change has multiple outcome layers:

| Layer | Example Evidence | What Cannot Be Concluded Yet |
|---|---|---|
| **DDL applied** | Column/table/index/constraint exists | Data in the new column is accurate |
| **Backfill executed** | Job reports complete, final checkpoint | Zero skipped rows or interpretation bugs |
| **Target data complete** | No records missing required fields | All values match mapping rules |
| **Target data equivalent** | Compared per key, transformation rule, and invariants | Application reads/writes new version properly |
| **New write paths accurate** | Concurrent writer, retry, and dual-write tests | Zero uncontrolled old writers remain |
| **Cutover succeeded** | API reads new data, metrics normal | Old column can be dropped immediately |
| **Contract safe** | Rollback window elapsed, backup/restore verified | Instant recovery after a `DROP` command |

**Definition of done** is not merely 100% progress. It typically includes: every key has target data, 0 mismatches against hard invariants, exceptions categorized/resolved, zero incompatible writers, matching application behavior, and an escape path if late defects emerge.

### 2.1. Use One Consistent Running Example

Suppose the Order Service stores order status in PostgreSQL:

~~~sql
CREATE TABLE orders (
    id uuid PRIMARY KEY,
    tenant_id bigint NOT NULL,
    status_code smallint NOT NULL,
    version bigint NOT NULL DEFAULT 0,
    updated_at timestamptz NOT NULL DEFAULT now()
);
~~~

Legacy rules:

| `status_code` | Meaning |
|---|---|
| 0 | `PENDING` |
| 1 | `PAID` |
| 2 | `CANCELLED` |

The application wants to add `status_text`, switch reads to explicit strings, and later remove `status_code` in a separate release.

~~~sql
ALTER TABLE orders
ADD COLUMN status_text text;
~~~

The goal is **preserving the business meaning of orders unchanged**. For every record keyed by `(id)`, `status_text` must match `status_code` per the agreed mapping rule. While the system still accepts writes, newly generated data must satisfy compatibility too.

This example uses `text` for simplicity. Production may use enums, domain types, lookup tables, or `CHECK` depending on requirements. Using codes/symbols also requires compatibility contracts with external systems.

### 2.2. Fix the Transformation as a Function

~~~text
f(0) = "PENDING"
f(1) = "PAID"
f(2) = "CANCELLED"
f(other) = INVALID, never auto-inferred
~~~

Properties to confirm:

- **Determinism:** identical valid source values always yield the same target value.
- **Totality over accepted data:** every existing source value has a rule or goes into an exception list for resolution.
- **No loss of required information:** if multiple source values merge into one target value, prove business rules allow losing distinction.
- **Verifiability:** `f(source)` can be recomputed and compared directly against target post-backfill.
- **Writer and reader compatibility:** coexisting application versions must handle transitional states safely.

If `status_code=9` exists in production, **never map it to `PENDING` or `UNKNOWN` just to let the job pass**. Clarify why code 9 exists, whether keeping it is permitted, and the impact of data fixes.

## 3. Before Conversion: Inventory, Establish Baseline, and Check Source Quality

### 3.1. Lock Down Data Scope

First identify exactly what the migration covers:

- Which tables, schemas, tenants, partitions, shards, environments, and geographic regions.
- Active data and archived historical data.
- Soft-deleted records, long-lived `PENDING` states, hidden records, or manually imported rows.
- Dependent systems: APIs, reports, CDC, Kafka events, BI, search indexes, caches, and batch jobs.
- Which application versions, cron jobs, and admin tools write to the source column.

If baseline queries measure only 1 partition while cutover covers all data, a "100%" report uses the wrong denominator.

### 3.2. Inventory Counts and Distributions

Queries counting totals and status codes:

~~~sql
SELECT COUNT(*) AS total_orders
FROM orders;

SELECT status_code,
       COUNT(*) AS rows_per_status
FROM orders
GROUP BY status_code
ORDER BY status_code;
~~~

Detect values outside the allowed domain:

~~~sql
SELECT COUNT(*) AS unknown_status_count
FROM orders
WHERE status_code NOT IN (0, 1, 2);
~~~

In the sample schema, `status_code` is `NOT NULL`. If a real source column allows `NULL`, check separately:

~~~sql
SELECT COUNT(*) AS null_status_count
FROM orders
WHERE status_code IS NULL;
~~~

Inventory by tenant and time range to expose dirty data confined to one group:

~~~sql
SELECT tenant_id, status_code, COUNT(*) AS amount
FROM orders
GROUP BY tenant_id, status_code
ORDER BY tenant_id, status_code;
~~~

`COUNT(*)` shows **volume**, not correctness of mapping rules. Add checks on keys, relationships, invariants, and history.

### 3.3. Classify Anomalous Records Before Fixing

| Finding | Possible Meaning | Action |
|---|---|---|
| `status_code` outside 0,1,2 | Legacy data or off-contract writer | Trace source, fix mapping or data per approval |
| `status_code` is `NULL` | Undefined conversion rule | Clarify valid statuses; never replace with arbitrary values |
| Invalid `tenant_id` | Tenant isolation and migration scope risk | Inspect authorization logic and import sources |
| Order missing related child records | Broken referential invariant | Inventory orphans and check FKs |
| Unreliable/inaccurate `updated_at` | Cannot serve as a strict watermark | Choose a more reliable key/checkpoint or CDC |
| Status disagrees with event stream | Pre-migration business logic bug | Investigate via authoritative events/ledger |
| Duplicate business keys | May cause duplicate failures post-change | Define merge policy before backfill |

**Never fix dirty data via bulk `UPDATE` without knowing the root cause.** Migrations often surface long-standing bugs; logging and isolating them prevents turning old bugs into harder-to-reconcile new ones.

### 3.4. Snapshots and Baseline Consistency

A live system still accepting writes changes immediately after `COUNT(*)`. Running three checks at three moments can yield totals that do not add up even when data is healthy.

When a logically consistent baseline is needed, use a read-only transaction at an isolation level holding a single snapshot in PostgreSQL:

~~~sql
BEGIN TRANSACTION
ISOLATION LEVEL REPEATABLE READ
READ ONLY;

SELECT COUNT(*) FROM orders;
SELECT status_code, COUNT(*)
FROM orders GROUP BY status_code;
SELECT COUNT(*) FROM orders
WHERE status_code NOT IN (0, 1, 2);

COMMIT;
~~~

Running queries in **the same transaction** yields the same snapshot. Avoid holding a `REPEATABLE READ` transaction very long solely to count huge tables: long snapshots affect `VACUUM`/bloat and resources. On massive tables, scan by key ranges or snapshot/CDC watermarks per runbook, explicitly noting that counts taken at different times **cannot be directly compared**.

### 3.5. Store Baseline Evidence

A migration dossier should contain at least:

- Migration/version ID, start time, and environment/cluster/shard.
- Version of `f()` mapping, source schema, and verification SQL.
- Tenant/partition scope, counts per group, and filter predicates.
- Data-quality error lists/counts and row IDs for authorized investigation.
- Snapshot, transaction ID/watermark, or measurement interval with caveats.
- Exception resolution approver, go/no-go criteria, and rollback/roll-forward plans.

Do not copy sensitive personal data into evidence reports. Store counts, carefully designed hashes, access-controlled IDs, and rerunnable queries.

## 4. Design Verification Invariants Before Running

For migrating `status_code` to `status_text`, the hard invariant is:

~~~text
For every order in scope:
  status_text = f(status_code)
and status_text is non-NULL once backfill finishes.
~~~

During dual-write, add the invariant:

~~~text
For every new order modification:
  status_code and status_text reflect the same business status,
  within the same DB transaction.
~~~

Additional invariants may include:

- No lost primary keys; no duplicate business IDs created.
- Foreign key references remain valid.
- No `PAID` orders turned into `CANCELLED` via wrong mapping.
- Monetary totals per currency and tenant remain unchanged since migration only alters status representation.
- Out-of-scope records remain untouched.
- Versions or key business fields do not decrement or reset unexpectedly.
- Tenant isolation is not breached by an admin-privileged backfill job.

**Distinguish hard invariants from monitoring signals:**

| Type | Example | When Violated |
|---|---|---|
| Hard | Zero orders with wrong mapping | Do not cut over |
| Hard | Zero lost or duplicated orders | Halt, investigate, and recover |
| Hard | New transactions follow compatible write protocol | Do not route traffic to new readers |
| Hard | Critical DB constraints validated | Do not contract old schema |
| Monitoring | Backfill throughput near target | Tune rate; not necessarily a stop |
| Monitoring | Query p95 slightly higher within budget | Consider smaller batches or off-peak runs |
| Monitoring | Replica lag rising within allowed threshold | Monitor and throttle load |

Specify pass/fail criteria before running. Waiting until mismatches appear to decide "1% error is fine" leads to rationalizing broken tests.

## 5. Distinguishing Schema Conversion from Data Conversion

Both change types relate, yet do not substitute for one another:

1. **Schema migration:** creating columns, indexes, constraints, views, or structural relationships. Tools like Flyway/Liquibase track versions, execution history, and script checksums.
2. **Data migration/backfill:** converting each existing record to the new representation, potentially long-running in batches with dedicated checkpoints, retries, and observability.

A versioned migration marked applied proves only that **the tool-managed step ran as defined by the tool**. It does not prove every production record was backfilled or that transitional writers remained accurate.

### 5.1. The Expand → Migrate → Contract Flow

~~~mermaid
flowchart LR
    A["Expand schema: add new column"] --> B["Deploy compatible writers"]
    B --> C["Batched backfill"]
    C --> D["Reconcile data and concurrent writes"]
    D --> E["Switch readers to new column"]
    E --> F["Observe, verify post-cutover"]
    F --> G["Contract: drop old column in separate release"]
~~~

Multiple application versions can coexist during rollout. Expand–contract aims to **preserve compatibility between schema and applications** until zero read/write paths rely on the old representation.

### 5.2. Why Retain Two Representations Temporarily?

If you immediately rename/drop `status_code` and roll out the new app, old instances still try accessing `status_code`. Even if data converted properly, old apps fail immediately. Conversely, if `status_text` is added and new code reads it before backfill completes, many records hold `NULL`.

The solution is staged releases with **verified compatibility milestones**. Never equate "DB schema ready" with "all writers/readers ready".

## 6. Data Types Requiring Extra Care During Mapping

Status conversion has only three codes, whereas real migrations often involve trickier mappings.

### 6.1. Money and Numeric Precision

Converting price from `numeric(18,2)` to integer minor units must not multiply in Java floating point and cast to `long` unchecked:

~~~java
public static long toMinorUnits(
        BigDecimal amount,
        int currencyFractionDigits) {

    Objects.requireNonNull(amount);
    if (currencyFractionDigits < 0 || currencyFractionDigits > 9) {
        throw new IllegalArgumentException("Unsupported currency scale");
    }

    return amount
        .movePointRight(currencyFractionDigits)
        .setScale(0, RoundingMode.UNNECESSARY)
        .longValueExact();
}
~~~

This computation merely illustrates **forbidding silent rounding** and catching overflows; fraction digits must come from defined currency/business rules rather than assuming every currency has two decimals. For legacy rows with fractional parts unrepresentable in the new unit, stop and classify instead of silently truncating.

### 6.2. Datetimes and Time Zones

Moving a zoneless timestamp column to an instant requires clarifying the original time zone. If old data stored `"2024-11-01 08:00"` without recording whether it was Vietnam time or UTC, forcing a time zone can shift history.

Verify:

- source time zone, daylight saving rules where applicable, and ambiguous instants;
- millisecond/microsecond precision;
- whether business rules store absolute instants or local wall-clock time;
- impact on date-range queries, partition keys, and reports.

### 6.3. Strings and Identifiers

Converting `varchar` to enum, normalizing names, changing charsets, or merging keys requires handling whitespace, Unicode normalization, case sensitivity, empty strings, and invalid data. Creating `UNIQUE` on normalized values may cause previously distinct records to collide.

Never assume two customers are identical solely due to matching names and birth dates unless an official identity-matching and reconciliation policy exists.

### 6.4. `NULL` and Default Values

`NULL` can mean "unknown", "not applicable", or "unprocessed"; filling defaults for all `NULL`s can distort history. Mapping rules must specify every case, including soft-deleted records and rows written by old app versions.

**Criterion:** transformations must have business specifications, failure conditions, and boundary tests—not merely a SQL cast that runs without syntax errors.

## 7. During Conversion: Verify Writer Compatibility Before Backfill

Live systems may have many writers: HTTP APIs, import jobs, event consumers, batch updaters, and admin tools. Migration is safe only when you know what **every remaining writer** will do with both old/new columns throughout rollout.

### 7.1. Why "Deploy Dual-Write Then Backfill" Needs Verification Gates

Suppose a rolling update runs:

~~~text
Instance A: old version, UPDATEs only status_code
Instance B: new version, UPDATEs status_code + status_text
Backfill: updating status_text
New reader: starts reading status_text
~~~

Instance A can update an order from `PENDING` to `PAID` **after backfill wrote `PENDING` into `status_text`**. Without synchronization, `status_code=1` while `status_text=PENDING`. Having some new instances dual-write is insufficient; confirm zero old writers remain to cause drift, or enforce compatibility in the database.

### 7.2. Three Transition Strategies

| Approach | Condition | Risks to Control |
|---|---|---|
| Roll out compatible writers everywhere, then backfill | Full control over all write sources and deployed versions | Hidden jobs, lingering instances, app rollback |
| DB trigger syncing new column from old during transition | Trigger applies cleanly across DML types with acceptable performance | Trigger order, bulk updates, replication, conflict rule when both columns supplied |
| Pause writes in maintenance window, convert all, reopen | System permits explicit downtime | SLA, request backlog, testing write resumption |

When transitioning from `status_code` to `status_text`, **never let both representations be independent sources of truth**. Initially `status_code` remains authoritative and `status_text` is derived. Switching write authority to `status_text` requires a separate rollout and corresponding compatibility/rollback rules.

### 7.3. Spring Example Dual-Writing Two Columns in One Transaction

~~~java
public enum OrderStatus {
    PENDING, PAID, CANCELLED
}

public static short legacyCode(OrderStatus status) {
    return switch (status) {
        case PENDING -> 0;
        case PAID -> 1;
        case CANCELLED -> 2;
    };
}

@Transactional
public void setStatus(long tenantId, UUID orderId,
                      OrderStatus status, long expectedVersion) {
    int updated = jdbc.update(
        """
        UPDATE orders
        SET status_code = ?,
            status_text = ?,
            version = version + 1,
            updated_at = now()
        WHERE tenant_id = ? AND id = ? AND version = ?
        """,
        legacyCode(status), status.name(),
        tenantId, orderId, expectedVersion
    );

    if (updated != 1) {
        throw new ConcurrentModificationException(
            "Order not found or version mismatch"
        );
    }
}
~~~

This snippet illustrates a service bound to the `DataSource`'s transaction manager, invoked through a Spring proxy. SQL updates both values **in a single statement**, avoiding transactions committing only one column. The version predicate prevents lost updates from concurrent stale reads.

Never use two independent connections/transactions to update two columns and call it atomic dual-write. If one column commits and the other fails, data diverges.

### 7.4. Verify Compatible Writers with Evidence

A deployment checklist should record:

- Running versions of all instances/workers and containers.
- Which scheduled jobs, admin scripts, ETL, and consumers still write `status_code`.
- Traces or metrics proving new `UPDATE`s flow through the dual-write path.
- Tests in a production-like environment with live writes during backfill.
- An app rollback plan that **does not revert to old writers** once schema reaches an incompatible state.
- Alerting detecting any mismatch rise after any deploy.

Checking Git commits or CD `"deployed"` status alone does not prove all writers actually switched.

## 8. Checkpointed Batched Backfill with Concurrent Write Protection

A single `UPDATE` on a table with hundreds of millions of records creates huge transactions, holds locks, spikes WAL, increases replica lag, and complicates failure recovery. To shrink blast radius, backfill in batches bounded by row count, rate, and runtime.

### 8.1. Keyset Pagination Instead of `OFFSET`

Select primary keys in stable order:

~~~sql
SELECT id
FROM orders
WHERE (:last_id IS NULL OR id > CAST(:last_id AS uuid))
ORDER BY id
LIMIT :batch_size;
~~~

Once a batch of IDs is fetched, update **those exact IDs** from current source values rather than relying on a `status_code` read long earlier:

~~~sql
UPDATE orders
SET status_text = CASE status_code
    WHEN 0 THEN 'PENDING'
    WHEN 1 THEN 'PAID'
    WHEN 2 THEN 'CANCELLED'
    ELSE NULL
END
WHERE id = ANY(CAST(:batch_ids AS uuid[]))
  AND status_code IN (0, 1, 2)
  AND status_text IS DISTINCT FROM CASE status_code
    WHEN 0 THEN 'PENDING'
    WHEN 1 THEN 'PAID'
    WHEN 2 THEN 'CANCELLED'
    ELSE NULL
  END;
~~~

This SQL is a logical pattern, not universal bind syntax for every JDBC template. In PostgreSQL, implementations can create a `java.sql.Array` of type `uuid` or use `NamedParameterJdbcTemplate` with placeholder expansion; bind parameters properly and never concatenate UUID strings from input into SQL.

**Why compute the value inside `UPDATE`?** If the app selects `status_code=0`, waits, then runs `UPDATE status_text='PENDING'` after another writer changed `status_code=1`, target data diverges. Computing directly from the current row at `UPDATE` time under appropriate row locks avoids stale Java-side values. Still, all writers must honor the protocol; an old writer running afterward can still cause divergence.

### 8.2. Checkpoints Advance by *Scanned Batch*, Not *Updated Rows*

A batch may read 1,000 IDs yet update only 80 because the rest were already dual-written or backfilled. Basing the cursor on max ID of **updated rows** causes unnecessary rescans or stalls when a batch updates nothing.

Proper workflow:

1. `SELECT` up to N IDs greater than the last committed cursor in key order.
2. If empty, proceed to full-table reconciliation; **never** infer completion from the cursor alone.
3. `UPDATE` selected IDs from current source with guards avoiding redundant writes.
4. Check constraints, unknown codes, batch errors, and scanned row counts.
5. `COMMIT` the batch transaction; only after commit succeeds, persist the checkpoint to the last **scanned** ID.
6. If commit outcome is unknown, the job replays the batch; repeated `UPDATE`s must preserve identical outcomes with no extra side effects.

When checkpoints reside in a separate DB or external file, coordinate carefully with batch commits. When atomic commit across both is impossible, ensure **idempotent replay** and a final reconciliation catching any missed rows.

### 8.3. Illustrative Java Batch Using `JdbcTemplate`

~~~java
public record BatchResult(UUID lastSeenId, int scanned, int updated) {}

public BatchResult backfillOneBatch(
        JdbcTemplate jdbc, UUID lastSeenId, int requestedSize) {

    int batchSize = Math.min(Math.max(requestedSize, 1), 500);

    List<UUID> ids = jdbc.query(
        """
        SELECT id FROM orders
        WHERE (?::uuid IS NULL OR id > ?::uuid)
        ORDER BY id
        LIMIT ?
        """,
        (rs, rowNum) -> rs.getObject("id", UUID.class),
        lastSeenId, lastSeenId, batchSize
    );

    if (ids.isEmpty()) {
        return new BatchResult(lastSeenId, 0, 0);
    }

    // NamedParameterJdbcTemplate expands the UUID collection into placeholders.
    // Example must run inside a dedicated transaction per batch.
    String sql = """
        UPDATE orders
        SET status_text = CASE status_code
            WHEN 0 THEN 'PENDING'
            WHEN 1 THEN 'PAID'
            WHEN 2 THEN 'CANCELLED'
            ELSE NULL END
        WHERE id IN (:ids)
          AND status_code IN (0, 1, 2)
          AND status_text IS DISTINCT FROM CASE status_code
            WHEN 0 THEN 'PENDING'
            WHEN 1 THEN 'PAID'
            WHEN 2 THEN 'CANCELLED'
            ELSE NULL END
        """;

    MapSqlParameterSource params =
        new MapSqlParameterSource("ids", ids);
    int updated = namedJdbc.update(sql, params);

    return new BatchResult(ids.get(ids.size() - 1), ids.size(), updated);
}
~~~

This is a **structural sketch**, not a standalone compilable file: `namedJdbc` is a class dependency or parameter to declare, and transaction/checkpoint management sits outside the method. With PostgreSQL JDBC, placeholder casting syntax may need adjustment for specific prepared statements and drivers. In real implementations, avoid loading entire tables into memory and guard against DB/timeout errors.

### 8.4. Guarding Against Concurrent Writes and New Inserts

UUID keysets scan all rows **existing** at a point in time. However, random UUIDs do not increase monotonically with time; a row inserted after the cursor passed its UUID position can be missed.

Therefore **never treat a cursor as complete proof** while writes continue:

- Before backfilling, new writers must populate target data per protocol, or the DB must enforce mapping.
- Run table/partition-wide scans for `NULL`, mismatch, and unknown codes afterward.
- If mismatches remain, conditionally backfill those mismatched rows rather than only advancing the old cursor.
- Cut over only when reconciliation proves every row in scope has valid target data and active writers uphold invariants.

A `"100% batch"` flag excludes newly inserted rows behind the cursor unless these conditions hold.

### 8.5. Idempotency and Retries

`SET status_text=f(status_code)` backfills are designed so reruns do not alter counts or business meanings. Yet if a job also **sends emails, emits events, increments counters, or charges money** per row, reruns duplicate side effects.

Separate side effects from technical backfills. If representation changes require emitting events, use stable identifiers and idempotent produce/consume handling, and verify events are truly necessary. Changing a derived column usually **should not** look like a user transitioned the order status again.

## 9. During Conversion: Measure Progress Without Being Misled

### 9.1. Coverage, Mismatches, and Unknowns

~~~sql
SELECT COUNT(*) FILTER (WHERE status_text IS NULL) AS missing_target,
       COUNT(*) FILTER (
         WHERE status_code NOT IN (0, 1, 2)
       ) AS unknown_source,
       COUNT(*) FILTER (
         WHERE status_text IS DISTINCT FROM CASE status_code
           WHEN 0 THEN 'PENDING'
           WHEN 1 THEN 'PAID'
           WHEN 2 THEN 'CANCELLED'
           ELSE NULL END
       ) AS mismatched
FROM orders;
~~~

Write mismatch checks **NULL-safely**: PostgreSQL `IS DISTINCT FROM` treats `NULL` as comparable. Using `status_text != expression` invokes SQL three-valued logic turning `NULL` comparisons into `UNKNOWN`, undercounting mismatches.

Break checks down by tenant or partition to uncover localized issues rather than letting clean global averages hide severe problems in a small segment:

~~~sql
SELECT tenant_id,
       COUNT(*) AS total,
       COUNT(*) FILTER (WHERE status_text IS NULL) AS missing,
       COUNT(*) FILTER (
         WHERE status_text IS DISTINCT FROM CASE status_code
           WHEN 0 THEN 'PENDING'
           WHEN 1 THEN 'PAID'
           WHEN 2 THEN 'CANCELLED'
           ELSE NULL END
       ) AS mismatch
FROM orders
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

### 9.2. Progress Percentages with Shifting Denominators

If total rows grow from new `INSERT`s, `updated/total` can drop even while batches progress cleanly. If a job uses 9 AM's total against 10 AM's successes, percentages can exceed 100% or mask new rows.

Solutions:

- Separate the **baseline scope** at the recorded snapshot/watermark from **post-watermark new writes**.
- Measure scanned, updated, skipped, failed, and remaining over the same scope or annotate discrepancies.
- Track hard unknown/mismatch counts rather than progress percentage alone.
- Use verifiable persistent checkpoints rather than an in-memory RAM counter.

### 9.3. Load from Verification Queries

`COUNT` and comparison queries on large tables can scan heavily. Running them too often causes I/O, CPU, and cache pressure, impacting system transaction latency.

Options:

- Partition/tenant-scope counts or run within controlled lock windows.
- Lower full-scan frequency; per-batch metrics suffice for short-term monitoring.
- Run deep reconciliation on replicas **only when lag and snapshot semantics are understood and acceptable**; never use a lagging replica as cutover proof for latest primary data.
- Configure `statement_timeout`, `work_mem`, and job concurrency per operational limits.
- Pair periodic scans with progress metrics to spot drift before expensive final checks.

Never set up a dashboard running full-table `COUNT(*)` every second and then blame the migration when production slows down.

## 10. Content Reconciliation: `COUNT(*)` Is Only the First Check

Suppose source has 100,000 rows and target also has 100,000 rows. That **does not prove** both sets share identical records or values: one missing ID and one duplicated ID keep the total unchanged.

### 10.1. Compare by Keys, Detect Missing Rows

When migrating to a new table `orders_v2`, use an anti-join to detect missing rows:

~~~sql
SELECT o.id
FROM orders o
LEFT JOIN orders_v2 n ON n.id = o.id
WHERE n.id IS NULL
LIMIT 100;
~~~

Similarly find extra records in target:

~~~sql
SELECT n.id
FROM orders_v2 n
LEFT JOIN orders o ON o.id = n.id
WHERE o.id IS NULL
LIMIT 100;
~~~

If target holds an intentional subset or filtered domain, include matching scope predicates in both queries. Never report intentionally excluded rows as missing.

### 10.2. Compare Values Against Mapping

For a new column on the same table:

~~~sql
SELECT id, tenant_id, status_code, status_text
FROM orders
WHERE status_text IS DISTINCT FROM CASE status_code
    WHEN 0 THEN 'PENDING'
    WHEN 1 THEN 'PAID'
    WHEN 2 THEN 'CANCELLED'
    ELSE NULL
END
LIMIT 100;
~~~

For a separate target table, join on keys and compare each business attribute. For technical columns like `migrated_at` or `updated_at` touched by batch jobs, **do not blindly assert equality** unless contracts require it.

### 10.3. Monetary Totals and Preserved Aggregates

When migrating orders or ledgers, verify aggregates by currency, tenant, time window, and status:

~~~sql
SELECT tenant_id, status_code,
       COUNT(*) AS orders_count
FROM orders
GROUP BY tenant_id, status_code;
~~~

Compare against the corresponding `status_text` grouping **within a properly designed consistent snapshot**. Aggregate counts are supporting invariants; per-key checks remain needed to catch swapped values between two orders.

For money, never sum float/double values to reconcile exact totals; use `numeric`/`BigDecimal` or exact currency minor units. Matching grand totals also does not prove every payment went to the right recipient.

### 10.4. Hashes and Checksums to Reduce Data Transfer

Large systems may generate fingerprints on canonicalized row representations and compare by key:

~~~text
canonicalRow = tenantId | orderId | mappedStatus | amount | currency
fingerprint  = HASH(canonicalRow)
~~~

To make hashing reliable, specify canonicalization strictly:

- Unambiguous field order and delimiters.
- Encoding of `NULL`, empty strings, and Unicode.
- Timestamp formatting and time zone.
- Decimal scale and currency formatting.
- Row ordering if hashing a collection.
- Hash algorithm and acceptable collision bounds.

Hashes spot differences fast, yet **do not replace** key checks, constraints, and business invariants. On a fingerprint mismatch, drill down to which field differed. Never compare checksums from two snapshots at different times and conclude data loss while primary still receives writes.

### 10.5. Targeted Sample Checks

Alongside full reconciliation, targeted sampling catches edge-case logic bugs:

- Newest records, oldest records, every tenant/partition.
- Records with rare statuses or boundary state transitions.
- Records modified concurrently during backfill.
- Records with `NULL`, unusual Unicode, extreme monetary amounts, and boundary time zones when relevant.
- Records from legacy imports or anomaly-prone sources.

Sampling uncovers bugs outside assumptions, yet **does not prove whole-set accuracy** when strict completeness is required. When hard invariants can be checked across the entire dataset via throttled SQL, prefer full verification.

## 11. Enforcing Invariants with Constraints Once Data Is Ready

Once target data is proven non-null and mapping-consistent, add constraints to block new writers from breaking invariants.

PostgreSQL example:

~~~sql
ALTER TABLE orders
ADD CONSTRAINT orders_status_text_present
CHECK (status_text IS NOT NULL) NOT VALID;

ALTER TABLE orders
ADD CONSTRAINT orders_status_text_domain
CHECK (status_text IN ('PENDING', 'PAID', 'CANCELLED')) NOT VALID;
~~~

`CHECK NOT VALID` constraints apply to new `INSERT`/`UPDATE`s immediately without scanning all historical rows. Once zero violating rows remain, run:

~~~sql
ALTER TABLE orders
VALIDATE CONSTRAINT orders_status_text_present;

ALTER TABLE orders
VALIDATE CONSTRAINT orders_status_text_domain;
~~~

**Deployment timing note:** while any writer writes only `status_code` without `status_text`, the `present` constraint causes its `INSERT`/`UPDATE`s to fail. Ensure compatible writers or transitional triggers exist before adding constraints. Adding/validating constraints can also acquire locks and consume I/O on large tables; evaluate PostgreSQL version, lock timeouts, and production impact beforehand.

While retaining both columns and wanting DB-level mapping protection, add an equivalence `CHECK`:

~~~sql
ALTER TABLE orders
ADD CONSTRAINT orders_status_mapping_consistent
CHECK (
    status_code IN (0, 1, 2)
    AND status_text IS NOT NULL
    AND status_text = CASE status_code
        WHEN 0 THEN 'PENDING'
        WHEN 1 THEN 'PAID'
        WHEN 2 THEN 'CANCELLED'
        ELSE NULL
    END
) NOT VALID;
~~~

After reconciling and confirming all writers populate both values, `VALIDATE` this constraint. Later, when switching primary representation to `status_text` and dropping `status_code`, adjust constraints accordingly in the contract release; do not leave a `CHECK` referencing a column about to be dropped.

**Do not misunderstand:** successful constraint validation strongly proves **that exact constraint expression across rows existing at check time**, not every business rule outside that expression.

## 12. When Can Read Paths Switch to the New Column?

Switch only once verified criteria hold:

1. Target schema exists on every database/shard served.
2. All active writers synchronize representations per contract.
3. Backfill covered the intended scope.
4. Full reconciliation or equivalently scoped verification shows `mismatch=0` for hard invariants.
5. Necessary constraints are added/validated or equivalent enforcement is active.
6. New read paths passed canary/test runs accurately.
7. Replicas, CDC, caches, and read models are updated appropriately; stale copies are not used to validate primary cutover.
8. Rollback runbooks, app rollout tracking, and decision owners are in place.

Never treat a dashboard showing 100% progress as the sole condition.

### 12.1. Shadow Reads to Compare Results Before Cutover

While old reads stay authoritative, run the new read logic in parallel on a small fraction of traffic or in a dedicated job:

~~~text
Authoritative read: status_code=1 -> PAID
Candidate read:     status_text=PAID
Outcome: MATCH
~~~

If they differ:

~~~text
Authoritative read: status_code=1 -> PAID
Candidate read:     status_text=PENDING
Outcome: MISMATCH, do not switch users to candidate
~~~

Shadow reads must bound DB load and log security; if both reads occur at different timestamps under concurrent writes, avoid mistaking normal read races for data migration bugs. Read both representations in the **same row/snapshot** whenever possible.

### 12.2. Switching via Reversible Feature Flags

Organize as:

~~~text
READ_MODE = LEGACY
  -> CANARY_NEW (1% traffic)
  -> NEW (100%)
  -> OBSERVE
  -> CONTRACT (separate deployment)
~~~

If errors surface during `CANARY_NEW`, revert to `LEGACY` while the old column remains accurately written. **Feature-flag rollback cannot save old data that stopped receiving updates**: during the rollback window, keep both representations synced or prepare roll-forward/rebuild plans.

Feature flags speed up routing switches without substituting for data quality. Never delete the old source immediately upon hitting 100% new read traffic.

## 13. Post-Cutover: Verify Application Behavior and New Data

Switching readers to `status_text` is only one milestone. Continue verifying **new writes** and **live read paths** under the new representation.

### 13.1. Three Post-Cutover Check Groups

**A. Structure and Data Checks**

- `status_text` is non-NULL on required records.
- Zero `status_text` values outside the valid set.
- `status_text` matches `status_code` while both columns are maintained.
- Zero lost/duplicated keys or orphan records.
- Critical constraints and indexes remain active in the actual schema.
- Tenant/partition scoping stays accurate without leaks through new queries.

**B. Business Read/Write Path Checks**

- Newly created orders read back with expected statuses.
- `PENDING` → `PAID` and `PENDING` → `CANCELLED` transitions follow valid rules.
- Concurrent updates do not overwrite statuses.
- Transaction rollbacks revert all changes to valid states.
- Legacy APIs/event consumers/reports do not misinterpret `status_text`.
- Search indexes, caches, and read replicas reflect the new representation within acceptable lag.

**C. Operational Checks**

- Error rates, SQLSTATEs, connection pools, deadlocks, lock waits, and p95/p99 latency vs. baseline.
- Query plans and indexes for `WHERE status_text` and `GROUP BY status_text`.
- Additional WAL generation, replication lag, batch load, and table/index bloat.
- Fallback rate to old reads and dual-write mismatch counts.
- Target-data growth across all new tenants, including records with UUIDs sorting earlier than prior cursors.

### 13.2. Post-Cutover Snapshot Check

~~~sql
SELECT
    COUNT(*) AS total,
    COUNT(*) FILTER (WHERE status_text IS NULL) AS null_target,
    COUNT(*) FILTER (
        WHERE status_text NOT IN ('PENDING', 'PAID', 'CANCELLED')
    ) AS invalid_target,
    COUNT(*) FILTER (
        WHERE status_text IS DISTINCT FROM CASE status_code
            WHEN 0 THEN 'PENDING'
            WHEN 1 THEN 'PAID'
            WHEN 2 THEN 'CANCELLED'
            ELSE NULL
        END
    ) AS mapping_mismatch
FROM orders;
~~~

While data remains dual-written, this `SELECT` on primary sees a consistent snapshot of rows at statement start. `mapping_mismatch=0` at 11:00 does not prove writers cannot cause drift at 11:01; hence **enforce in the database** and monitor across a stability window.

### 13.3. Comparing Before–After Counts Is Not Comparing Two `COUNT`s Hours Apart

Suppose 9 AM had 1 million orders and 12 PM has 1.02 million orders. Never report that the migration created 20,000 duplicates just because totals grew. Account for valid `INSERT`/`DELETE` activity in between.

Ways to prevent misinterpretation:

- Compare the fixed baseline key set or use a reliable watermark.
- Reconcile valid application-generated delta since baseline.
- Use consistent snapshots when comparing representations at a point in time.
- Check row by row using keys and mapping functions instead of comparing grand totals alone.
- Track topology/leader markers across failovers; avoid conclusions drawn from a lagging replica.

### 13.4. Verify Performance Impact of the New Schema

Switching `WHERE status_code = 1` to `WHERE status_text = 'PAID'` can alter selectivity, index size, and execution plans. Accurate values do not guarantee the new query runs as fast as the old query.

Checks:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM orders
WHERE tenant_id = 42
  AND status_text = 'PAID'
ORDER BY updated_at DESC, id DESC
LIMIT 50;
~~~

`EXPLAIN ANALYZE` **actually executes the `SELECT`**, so run it only per policy on suitable workloads/data. On `UPDATE`/`DELETE`, `EXPLAIN ANALYZE` executes DML too unless wrapped in a controlled rollback transaction, so never run casually on production.

If new indexes are required, plan locks and resources. In PostgreSQL, `CREATE INDEX CONCURRENTLY` has transaction-block and failure-handling constraints; never mechanically embed it inside a single transactional migration script.

## 14. Plan Rollback and Forward Fix from the Start

### 14.1. Code Rollback Differs from Data Rollback

Rolling readers back from new to old can be fast **while the old column stays accurately populated**. Yet if post-cutover writers switched to updating only `status_text`, `status_code` grows stale. Flipping the flag back then serves outdated data.

Distinguish:

- **Traffic/reader rollback:** revert read path while old representation remains valid.
- **Writer rollback:** run old app version again; may break against new schema/logic.
- **Schema rollback:** undo DDL changes; unsafe if new data is unrepresentable in the old column.
- **Data rollback:** restore or reverse-transform rows; can lose newer valid writes if mishandled.
- **Forward fix:** fix mappings, re-backfill broken rows, or deploy compatible code and stay on the new schema.

**No generic `DOWN` migration can undo all data transformations and all subsequent transactions.**

### 14.2. When Should You Forward Fix?

For bugs like "a batch of `status_code=2` rows missed backfill" while the original representation remains intact, a conditional forward fix repairs only mismatched rows and reconciles. It is usually far safer than restoring the whole DB to an old snapshot, which loses orders and payments created afterward.

However, if business mapping was fundamentally wrong or original data was erased irrecoverably, pause writes and execute recovery per runbook with domain experts. Avoid auto-fixing rows before identifying the source of divergence.

### 14.3. Contract Is the Riskiest Step

~~~sql
-- Only in a separate release, when no code or constraint references it:
ALTER TABLE orders DROP COLUMN status_code;
~~~

After `DROP`, direct `status_text = f(status_code)` verification against the current table is gone. If new code harbors a logic bug, old-app rollback options shrink drastically. Retain:

- Full data reconciliation evidence and business approval.
- Migration trace, mapping docs, and post-cutover metrics.
- Verified restore-tested backups before erasing irreproducible data.
- Proof zero readers/writers/CDC/reports still use the old column.
- Stable observation duration pre-contract per published criteria.

When taking backups, verify restore capability, required WAL or PITR setup, access permissions, and decryption keys. **Backup success does not equal restore success.**

## 15. Testing Migrations with Representative Data and Fault Injection

### 15.1. Unit Testing Mappings

~~~java
@Test
void statusMappingIsExact() {
    assertEquals("PENDING", mapStatus((short) 0));
    assertEquals("PAID", mapStatus((short) 1));
    assertEquals("CANCELLED", mapStatus((short) 2));
    assertThrows(
        IllegalArgumentException.class,
        () -> mapStatus((short) 9)
    );
}
~~~

`mapStatus` must live in application code or a test helper. Unit tests prove mapping logic in one Java branch, **not** that backfill SQL matches or that production lacks code 9.

### 15.2. Dirty Data Tests

Build test fixtures containing:

- Valid `status_code` values and out-of-domain codes.
- Records spanning multiple tenants.
- Historical rows, soft-deleted rows, and records inserted right around backfill time.
- Same ID undergoing multiple status changes across transactions over time.
- Monetary values exceeding `BIGINT` bounds or decimals with precision lost on type conversion.
- Unicode strings in varying normalization forms and timestamps at time-zone boundaries when relevant.

Tests must confirm the job **stops or quarantines unconvertible data** rather than silently fabricating values.

### 15.3. Concurrent Write vs. Backfill Tests

Use two independent connections/transactions on staging PostgreSQL:

~~~text
T1 (backfill): reads ID batch containing order O7
T2 (writer):   updates O7 from PENDING to PAID
T1:            updates status_text from current value
T2:            COMMITs via dual-write protocol
Assert:        status_code=1 and status_text='PAID'
~~~

Actual lock/wait order may vary. Prove that **every schedule permitted by the DB** under the design leaves both representations aligned at commit. Use latches/barriers/fault injection to hit exact interleavings instead of flaky `Thread.sleep` calls.

### 15.4. Crash and Batch Replay Tests

~~~text
Batch selects 1,000 IDs
UPDATES 200 rows missing target
DB COMMIT succeeds
JVM crashes before saving checkpoint

Job restarts:
  reads old checkpoint
  reprocesses same ID set
  UPDATE skips already-matching rows
  reconciliation still PASSES
~~~

When checkpoints and data updates do not share one DB transaction, design for this scenario via idempotent replay. Conversely, updating checkpoints **before** `COMMIT` risks skipping uncommitted batches on crash; strictly forbid that order.

### 15.5. Multi-Version Rollout Tests

Run old and new app versions interleaving writes in a production-like environment. Without triggers or compatibility protocols, tests should reproduce mismatches to expose risks, then verify the chosen mitigation eliminates them.

After routing traffic to new readers, test flipping the flag back to old readers. Once old data stopped updating, tests must reject unsafe rollback rather than celebrating flag toggles.

### 15.6. Durability, Replica, and Failover Tests

A dual-write transaction may commit on primary while a validation replica has not yet replayed the commit. Validating on a replica before cutover without watermark/snapshot bounds can falsely report "backfill incomplete" or "complete".

Test:

- Replica lag during backfill; system still evaluates the right verification mark.
- Authoritative and candidate reads query the same primary or matching snapshots.
- Ambiguous `COMMIT` outcome: job treats timeouts as unknown rather than rollback, reconciles, and replays idempotently.
- Failover does not lose checkpoints or mix primary timelines.
- Backup restore re-establishes schema/app-compatible state.

Never pause WAL or deliberately crash production primaries; use controlled fault-injection testbeds.

## 16. Investigating Mismatches: Never Bulk-Fix Before Finding Root Cause

When verification catches mismatches, common culprits include:

| Symptom | Hypothesis | How to Check |
|---|---|---|
| `status_text` is `NULL` on new rows | Old writer omitted new column | Check client/job versions and row creation time |
| Stale `status_text` after `status_code` edit | One path missed dual-write | Traces, audits, SQL workloads, relevant transaction logs |
| Mismatches climb after every batch | Backfill writing from stale source reads | Inspect `UPDATE` SQL and where mapping computes |
| Mismatches clustered per tenant | One tenant/shard undeployed | Cross-check deployment inventory and job scope |
| Counts match yet hashes differ | Wrong mapping or swapped values | Compare per key and individual fields |
| Counts differ due to archive logs | Inconsistent data scope | Align snapshots and filters |
| Wrong amounts in specific currencies | Assumed shared fraction digits | Check currency policy and rounding/overflow |
| Missing rows past final checkpoint | New UUID sorted before cursor | Check inserts during scan and writer compatibility |
| Replica check misses rows | Replica lag | Compare LSN/progress on primary/standby |
| New app fails though columns valid | Serializer/enum mapping or query incompatibility | Integration tests with real binaries/configs |

Response workflow:

1. Halt or gate rollout/cutover if hard invariants fail.
2. Record migration version, timestamp, error scope, diagnostic queries, and counts.
3. Find the mismatch root cause rather than wiping with an unguarded `UPDATE`.
4. Fix mappings, reprocess failed subsets, patch writers, or roll back per runbook.
5. Re-run reconciliation across **the entire affected scope**, not only patched records.
6. Update tests/monitoring so the same bug class cannot recur.

## 17. Go/No-Go: Cutover Decision Criteria

Sample decision table:

| Criterion | Evidence | Decision If Unmet |
|---|---|---|
| Scope locked | Inventory of tables/tenants/shards/partitions | NO-GO |
| Zero unhandled out-of-domain sources | `unknown_status=0` report or approved exception list | NO-GO if no rule exists |
| All writers compatible | Version inventory, traces, concurrency tests | NO-GO |
| Backfill covered full scope | Checkpoints, scanned IDs, remaining scan | NO-GO |
| Target data complete | `null_target=0`, anti-join `missing=0` | NO-GO |
| Accurate mappings | `mismatch=0` per reconciliation and constraints | NO-GO |
| Critical constraints valid | DB metadata, constraint checks | NO-GO |
| Canary reads accurate | Shadow comparison, API integration tests | NO-GO |
| Performance within budget | p95/p99, lock waits, CPU, WAL/replica lag | Delay or throttle down |
| Rollback/forward-fix ready | Runbooks, tested backup restores | NO-GO |
| Post-cutover monitoring active | Dashboards, alerts, owners, watch period | NO-GO |

Thresholds can vary by data criticality: display-only reports might tolerate listed discrepancies, whereas ledgers or authorization keys require **zero mismatches**. Accepted exceptions must be pre-defined, formally approved, and never disguised as absolute passes.

## 18. Scenario Exercises

### Exercise A — Migration Tool Reports `SUCCESS`

Flyway marked the new schema version applied, yet 8% of orders still have `status_text = NULL`.

**Question:** Is the migration done? What should be checked next?

**Hint:** No. Applied DDL does not equal completed backfill. Measure coverage, locate missing rows by tenant/partition, check writer compatibility, and finish reconciliation before cutover.

### Exercise B — Before and After `COUNT` Differ

Baseline was 1,000,000 records at 08:00; target has 1,005,000 at 10:00. Over those 2 hours, the app received 5,000 new orders.

**Question:** Can you conclude target duplicated 5,000 records?

**Hint:** No. Compare matching scope/snapshots and valid deltas. Totals across two timestamps never prove duplicates alone.

### Exercise C — Status Updated During Backfill

Backfill wrote `status_text=PENDING` for O7. An old worker then ran `UPDATE status_code=1` without touching `status_text`.

**Question:** What must happen before new readers go live?

**Hint:** Eliminate/coordinate the old writer or add compatible triggers, fix mismatches, re-reconcile, and enforce invariants via constraints when ready. Do not merely speed up backfill.

### Exercise D — Cursor Reached End of Table

A job scanned orders by UUID up to max ID and reported 100% scanned. During the run, a new `INSERT` arrived with a UUID smaller than the cursor.

**Question:** Was that row backfilled?

**Hint:** Possibly not. New writers must populate the target and full remaining/mismatch scans must run. Cursors alone never prove all live rows were handled.

### Exercise E — `WHERE status_text != expected`

A mismatch query used `!=`, yet rows with `status_text = NULL` were not counted as mismatches.

**Question:** Why, and how do you fix it?

**Hint:** SQL uses three-valued logic. Use `IS DISTINCT FROM` and count `NULL`s explicitly, plus check out-of-domain source codes.

### Exercise F — Decimal Money to Minor Units

A system converted `12.345` to `1235` minor units via rounding. Some historical records rounded differently from accounting rules.

**Question:** What verifications are needed?

**Hint:** Exact per-currency conversions, detecting unrepresentable numbers and overflows, comparing by key and accounting totals, avoiding float, and forbidding silent rounding.

### Exercise G — App Rollback After Stopping Dual-Write

A new app version updated only `status_text`. Two days later, ops flipped a feature flag back to reading `status_code`.

**Question:** Why is this rollback unsafe?

**Hint:** `status_code` became stale. Ensure bidirectional compatibility or have forward-fix/recovery procedures before reverting readers.

### Exercise H — Validating on a Read Replica

Primary just committed 10,000 backfilled rows, yet the replica has not replayed them. A validation job on the replica reports 10,000 missing records.

**Question:** Should you trust that conclusion to roll back?

**Hint:** Not automatically. Check replica replay position and snapshots, or reconcile against primary/appropriately guaranteed sources.

### Exercise I — Lost ACK on Checkpoint

The DB committed a batch, yet the job timed out writing the checkpoint to an external system. The job restarts and reruns the batch.

**Question:** What property must hold?

**Hint:** Idempotent replay; never advance checkpoints ahead of confirmed commits; read back/reconcile on unknown commit outcomes. Zero duplicate business side effects.

### Exercise J — Equal Hashes

Two tables have identical `COUNT` and identical weak aggregate hashes, yet one order's recipient was swapped with another order's.

**Question:** Why is this insufficient evidence?

**Hint:** Sums and weak aggregate hashes miss swaps/collisions or flawed canonicalization. Use identifying keys, per-row comparisons, business invariants, and sound hash policies.

## 19. Data Migration Verification Checklist

### Pre-Conversion

- [ ] Documented mappings and unconvertible values.
- [ ] Locked tables/tenants/partitions/shards and baseline snapshot/watermark.
- [ ] Measured counts, distributions, `NULL`s, duplicates, orphans, unknown codes, and invariants.
- [ ] Checked money, datetimes, Unicode, and boundary cases where relevant.
- [ ] Inventoried all writers/readers, jobs, and multi-version applications.
- [ ] Prepared go/no-go criteria, exception handling, backups, and recovery runbooks.

### Mid-Conversion

- [ ] Schema expansion does not break current application versions.
- [ ] Writers sync representations or equivalent transition strategy is active.
- [ ] Backfill runs in small batches with durable checkpoints and idempotent retries.
- [ ] Cursors are not treated as proof all live rows were handled.
- [ ] `NULL`/mismatch/unknown checks run per tenant and partition.
- [ ] Monitoring CPU, I/O, WAL, replica lag, lock waits, pools, and latency.
- [ ] Dirty data stops or quarantines rather than silently getting defaults.
- [ ] Tested concurrency and lost ACKs across migration stages.

### Post-Conversion

- [ ] Target data achieves full coverage and accurate mapping across scope.
- [ ] Required constraints added and validated once writers conform.
- [ ] Shadow reads/canaries pass under matching snapshots.
- [ ] Old and new app versions operate cleanly per rollout plan.
- [ ] Business invariants hold under live concurrent transactions.
- [ ] Query plans, indexes, error rates, and latencies remain within limits.
- [ ] Reconciliation monitors new writers and replica/copy lag continuously.
- [ ] Rollback/forward-fix remains viable; source not dropped before contract time.
- [ ] Results, anomalies, owners, and recovery evidence safely archived.

## 20. Conclusion

Verifying data during schema evolution is a **continuous evidence-building process**. Before conversion, understand source data, identifying keys, value domains, and existing anomalies. During conversion, ensure writers are compatible, backfills replay safely, and new records do not slip out of scope. After cutover, verify data equivalence, invariants, application read/write behavior, performance, and recoverability.

Three questions every migration must answer:

1. **Before:** Across which scope is source data valid, and what evidence proves it?
2. **During:** Under which concurrent schedules could live transactions and backfill batches cause data drift, and what prevents it?
3. **After:** Does target match per key and business invariant, do readers/writers use the right representation, and what do we do if late defects appear?

A successful migration is more than applied DDL and finished jobs. It is the state where **data is proven compliant with its contract, the system maintains that correctness live, and safe recovery options exist if errors surface late**.
