# Renaming or Changing Types While Preserving Data

A Java application cannot keep its data model static forever. A customer name column needs to change from `customer_name` to `display_name`; a monetary amount stored as a string needs to become an integer of minor units; an `INTEGER` identifier needs to expand to `BIGINT`. These changes look simple, yet **the schema, existing data, and multiple running application versions must evolve together**. Simply editing a Java field name and running an `ALTER TABLE` can break old APIs, lose precision, or cause new and old data to diverge.

This lesson belongs to the **Data Evolution** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module builds understanding of durable storage from data modeling, schemas, queries, and indexes to transactions, isolation, and concurrency control; as well as designing Java persistence boundaries, handling connection errors, schema upgrades, security, backups, and performance optimization. The goal of this lesson is building a **safe, incremental, verifiable, and recoverable rename or type-change workflow**, rather than merely learning DDL syntax.

Examples focus on PostgreSQL and Spring JDBC/JPA. Lock duration, whether an operation rewrites the table, transactional DDL, and conversion behavior depend on the DBMS, version, and data size; never extrapolate production costs from a test on a small table.

## 1. What Must "Preserving Data" Protect?

A successful schema change does not mean data has been preserved. At least five dimensions must be considered:

| Dimension | Question to Answer | Failure Example |
|---|---|---|
| **Completeness** | Have all records needing conversion been converted? | Skipping locked rows during a batch run |
| **Semantic preservation** | Does the new value accurately express the old business value? | `12.99` converted to `12` by casting to integer |
| **Constraints** | Are primary keys, foreign keys, uniqueness, and nullability still valid? | Narrowing `BIGINT` to `INTEGER` loses large IDs |
| **Application compatibility** | Do old/new versions read and write accurately during transition? | An old instance keeps writing the old column after the new one was backfilled |
| **Recovery and traceability** | Can you verify, fix errors, or revert to a trusted state? | Dropping the source column before verifying conversions and backups |

A specific requirement should be expressed as a **data invariant**: for example, `display_name` must equal `customer_name` after sync completes; or `amount_cents` must equal **exactly** 100 times the old decimal amount, without silent rounding. This invariant dictates the verification SQL, not just the new type name.

### 1.1. Distinguishing Types of Changes

| Change | Metadata-Only Possible? | Primary Risk |
|---|---|---|
| Rename column `name` → `display_name` | In PostgreSQL usually metadata-only without rewriting row values | Old SQL/ORM/views/jobs/ETL using old name will fail |
| Rename table | Usually metadata-only | Unsynchronized SQL, migrations, permissions, and name-based integrations |
| Widen `VARCHAR(50)` → `VARCHAR(100)` | Cases exist without table rewrite | DBMS-dependent; API contracts and validation still need adjustment |
| `INTEGER` → `BIGINT` | Must not assume metadata-only | May require table/index rewrite and DDL locks; Java mapping must change |
| `TEXT` → `NUMERIC` | Usually requires per-value conversion | Unparseable data, precision/scale/rounding, rewrite duration |
| `NUMERIC` → `INTEGER` | Risk of losing information | Truncated/rounded fractions, overflow, negative values, or nulls |
| `TIMESTAMP` → `TIMESTAMPTZ` | Changes value interpretation | Assumed time zone, daylight saving time, historical data |

**There is no universal rule that "widening a type is always safe" for all types.** A type with a larger value range can still alter semantics regarding time zone, collation, precision, comparison, or wire format. Clarify which data must remain exact and which may be normalized.

## 2. Why Direct `ALTER TABLE` Is Not Always Enough

In PostgreSQL, renaming can be fast:

```sql
ALTER TABLE customers RENAME COLUMN customer_name TO display_name;
```

Data-wise, row values are usually preserved because this is a metadata change. Yet right after the rename, V1 applications still executing `SELECT customer_name FROM customers` will fail. In rolling deployments across multiple pods/instances, some V1 instances may still serve requests while V2 is being released.

Direct type changes can also be risky:

```sql
ALTER TABLE invoices
ALTER COLUMN amount_text TYPE NUMERIC(18, 2)
USING amount_text::NUMERIC(18, 2);
```

If `'unknown'` or an invalid string exists, the command can fail. If values have more than two decimal digits, casting may alter precision according to the target type's rules. The command can force scanning/rewriting large amounts of data and rebuilding indexes, causing heavy locks and I/O. **Do not use the statement above as a direct production runbook without inspecting data and DDL costs.**

### 2.1. Locks and Transactions in PostgreSQL DDL

- Many `ALTER TABLE` operations, including column renames and type changes, require strong table locks such as `ACCESS EXCLUSIVE`. Even a fast metadata operation can **wait behind other transactions**, causing subsequent queries to queue up behind the lock.
- PostgreSQL supports executing many schema changes inside transactions, yet **DDL rollback does not replace a compatibility plan across application versions**. Not all DBMSs share the same DDL transaction semantics.
- Some type conversions force a **table rewrite** and index rebuild; others can avoid rewrites. Check the exact PostgreSQL version and target type behavior.
- Set appropriate `lock_timeout` and `statement_timeout` for migrations needing fast failure; avoid holding locks after waiting too long. Test on representative data and inspect open transactions before running.

When the application can stop all writers/readers and deploy code and schema synchronously in a maintenance window, a direct change may be acceptable. When **zero/low downtime, rolling deployment, or recovery without a full DB restore** is required, a multi-phase workflow is needed.

## 3. Expand – Migrate – Contract: The Safe Evolution Model

**Expand–Migrate–Contract** splits a breaking change into small steps:

1. **Expand:** add new columns/types without deleting old structures; old app versions continue running.
2. **Migrate:** deploy applications able to read/write during transition, backfill legacy data in batches, and verify both representations match.
3. **Cutover:** switch primary reading/writing to the new representation once zero old instances are confirmed and data is synced.
4. **Contract:** drop old columns/logic **after** the compatibility window and with an appropriate rollback/restore plan.

```mermaid
flowchart TD
    A[V1: old schema] --> B[Expand: add new field]
    B --> C[V2: write both fields, read old source]
    C --> D[V1 writers eliminated?]
    D -->|No| C
    D -->|Yes| E[Final backfill and reconciliation]
    E --> F{Data verification passed?}
    F -->|No| G[Fix data / rerun batches]
    G --> E
    F -->|Yes| H[V3: switch reads to new field]
    H --> I[Contract: stop old writes, then drop old field]
```

**Why keep the old source authoritative while V1 still exists?** V1 can write **only the old column**. If V2 prioritizes reading the new column immediately after one backfill pass, V2 may read a stale value from the new column even though V1 just updated the old column. There are three coordination options: (a) during coexistence, V2 **reads the old column as authoritative**; (b) use well-designed and tested triggers/database synchronization so every writer keeps both columns in sync; (c) pause writers during transition. The examples below use option (a) to avoid complex in-DB sync.

## 4. Column Rename Example: `customer_name` → `display_name`

Suppose the application uses this table:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_name TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO customers(customer_name)
VALUES ('Lan Nguyen'), ('Minh Tran');
```

The goal is renaming the field in domain language to `display_name`, while V1 instances may still run during V2 rollout.

### 4.1. Expand: Add the New Column Without Dropping the Old One

```sql
ALTER TABLE customers ADD COLUMN display_name TEXT;
```

The new column starts **nullable**, because the table already has data. Do not add `NOT NULL` immediately before ensuring every existing row has a value and every active writer populates the new column. PostgreSQL can add a nullable column without a default quickly, yet the DDL still acquires a lock and requires checking production conditions.

### 4.2. Deploy V2: Read Old Column and Write Both Columns

For customer names, while V1/V2 coexist, establish **`customer_name` as the authoritative source**:

```java
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerNameService {
    private final JdbcTemplate jdbc;

    public CustomerNameService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void changeName(long customerId, String newName) {
        Objects.requireNonNull(newName, "newName");
        if (newName.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }

        int updated = jdbc.update("""
                UPDATE customers
                SET customer_name = ?, display_name = ?, updated_at = now()
                WHERE id = ?
                """, newName, newName, customerId);
        if (updated != 1) {
            throw new IllegalArgumentException("Customer not found");
        }
    }

    public String readNameDuringTransition(long customerId) {
        return jdbc.queryForObject(
                "SELECT customer_name FROM customers WHERE id = ?",
                String.class, customerId);
    }
}
```

In V2, the `UPDATE` writes **both columns in the same SQL statement and transaction**, avoiding a situation where one column commits and the other does not across separate autocommit statements. V1 still writes and reads `customer_name`; V2 also reads `customer_name` so it never sees stale data due to a V1 write that skipped `display_name`.

`@Transactional` takes effect when the method is called through a Spring transaction proxy and `JdbcTemplate` uses the managed datasource. For a single `UPDATE`, the statement is already atomic in the DB; the annotation also matters when business logic expands to multiple SQL statements that must commit together. **Do not return `display_name` to APIs requiring freshness during this phase**, unless reliable synchronization exists across all writers.

### 4.3. Complete Backfill Only After V1 Writers Stop

Preliminary backfills can run earlier, but final reconciliation must occur once **no writers write only the old column**. Check pods, jobs, operational scripts, consumers, imports/exports, scheduled batches, and external clients. Watching V2 instance counts rise is insufficient to confirm all old writers have stopped.

For large tables, run multiple short batches rather than one massive transaction:

```sql
WITH batch AS (
    SELECT id
    FROM customers
    WHERE display_name IS DISTINCT FROM customer_name
    ORDER BY id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
UPDATE customers AS c
SET display_name = c.customer_name
FROM batch AS b
WHERE c.id = b.id
RETURNING c.id;
```

Rerun batches in short transactions, committing after each batch. `IS DISTINCT FROM` compares safely with `NULL`; `SKIP LOCKED` skips locked rows, so **a batch returning no rows does not prove data matches everywhere** while contention remains. Run a full verification pass when stable; never hold transactions/row locks while making HTTP calls or doing out-of-DB processing.

```sql
SELECT count(*) AS mismatched_rows
FROM customers
WHERE display_name IS DISTINCT FROM customer_name;
-- Must be 0 before accepting read cutover.

SELECT count(*) AS null_new_names
FROM customers
WHERE display_name IS NULL;
-- Must be 0 if the new name disallows NULL.
```

V2 still writes both columns concurrently; a V2 `UPDATE` after backfill keeps them matched. Once all V1 writers stop, perform a **final reconciliation** and confirm no other write path skips `display_name`.

### 4.4. Cutover: Switch Readers to the New Column

Once data and applications are ready, release V3 reading `display_name`. Keep **dual write** for a while so rolling back to V2 remains easy, provided all writers follow the new convention. Then stop writing the old column in code, make the new column authoritative, and verify over an operational cycle before dropping the old column.

Do not change reads, change writes, and drop the column in the same deploy. With JPA, check `@Column(name = "display_name")`, named queries, native SQL, projections, `RowMapper`, migrations, database views, stored procedures, ETL, CDC publications, and consumers. A column disappearing from a Java entity does not mean external systems stopped depending on it.

### 4.5. Contract: Enforce Constraints and Drop the Old Column

Once all data matches and writers populate the new column fully, enforce non-null constraints. In PostgreSQL, a controlled rollout for large tables adds an unvalidated check constraint first, then validates it to avoid certain long table-scan locks:

```sql
ALTER TABLE customers
ADD CONSTRAINT customers_display_name_nn
CHECK (display_name IS NOT NULL) NOT VALID;

ALTER TABLE customers
VALIDATE CONSTRAINT customers_display_name_nn;

-- Once lock levels and DDL window are checked:
ALTER TABLE customers
ALTER COLUMN display_name SET NOT NULL;
```

`NOT VALID` on a check constraint **skips checking historical rows when added**, yet the constraint is enforced for rows inserted/updated from then on; therefore add it **after** appropriate backfilling. With a validated check proving non-null, some PostgreSQL versions can avoid rescanning during `SET NOT NULL`; verify this and lock behavior on your exact version. After setting `NOT NULL`, the redundant check constraint may be dropped if desired per schema standards.

Only when **no external code/SQL uses `customer_name`** and the decided rollback window has passed, run:

```sql
ALTER TABLE customers DROP COLUMN customer_name;
```

In PostgreSQL, dropping a column may only mark metadata and **not immediately reclaim disk space**. It remains a breaking change requiring a table lock; do not treat a successful drop as proof that all consumers were upgraded.

## 5. Type Change Example: Monetary Amount `TEXT` → `BIGINT` Minor Units

Suppose a legacy system stores monetary amounts as decimal strings `amount_text = '125.40'` in **a currency with two decimal digits**. The new system wants `amount_cents BIGINT` to avoid handling money with `double` and to represent each minor unit exactly.

This is not a simple rename. Clearly define **input domain, rounding rules, negative values, nulls, target type limits, and units**. If data spans multiple currencies with different decimal digits, the `× 100` rule **does not apply universally**; base conversion on each currency and its business contract.

### 5.1. Schema Setup and Sample Data

```sql
CREATE TABLE invoice_lines (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    amount_text TEXT NOT NULL
);

INSERT INTO invoice_lines(amount_text)
VALUES ('125.40'), ('0.05'), ('1000');
```

Conversion goals for the sample data:

| Old `amount_text` | New `amount_cents` | Explanation |
|---|---:|---|
| `'125.40'` | 12540 | 125 major units and 40 hundredths |
| `'0.05'` | 5 | Must not convert to `0` |
| `'1000'` | 100000 | Values without decimals default fractional part to 0 |

If the app previously stored `'12,50'`, `'12.345'`, `'N/A'`, `' 12.50 '`, negative numbers, or currency-prefixed strings, decide **cleaning/exclusion/reconciliation rules** before converting; never silently round or turn unparseable values into 0.

### 5.2. Expand: Add Nullable New Column

```sql
ALTER TABLE invoice_lines ADD COLUMN amount_cents BIGINT;
```

To prevent bad casts, inspect each group of values first. The example below requires **non-negative**, dot decimal separator, up to two fractional digits, and no extra characters. Step one **does not cast to numeric yet**, so invalid values will not trigger cast errors:

```sql
SELECT id, amount_text
FROM invoice_lines
WHERE amount_text !~ '^[0-9]+([.][0-9]{1,2})?$'
   OR length(split_part(amount_text, '.', 1)) > 17;
```

The 17-integer-digit limit is a **conservative guard for this example** to avoid numbers overflowing `BIGINT` when multiplied by 100. It can exclude strings with many leading zeros even if mathematically representable; clean such cases deliberately rather than ignoring them. Only when the query above returns **zero rows** should you run the next numeric range check:

```sql
SELECT id, amount_text
FROM invoice_lines
WHERE amount_text::NUMERIC > 92233720368547758.07;
```

`92233720368547758.07` is the largest value corresponding to max `BIGINT` in hundredths. On data passing these checks, multiplying `amount_text::NUMERIC * 100` preserves two decimal digits and converts accurately to `BIGINT`. **Do not combine regex filtering and an unsafe cast in one `WHERE ... OR ...` assuming SQL always evaluates the regex first**; the optimizer does not promise short-circuit order. Validation queries must run on data consistent with the backfill/cutover timeframe.

If invalid values are found, export IDs for resolution against authoritative sources and record fixing decisions. A migration must never lose data merely to "push the type change through".

### 5.3. Transitional Application Writes Both Old and New Representations

While V1 still writes `amount_text`, V2 still reads the old representation as authoritative. V2 writes **both columns in the same transaction** after exact conversion:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InvoiceAmountWriter {
    private final JdbcTemplate jdbc;

    public InvoiceAmountWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void changeAmount(long lineId, BigDecimal amount) {
        if (amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Amount must be nonnegative");
        }

        // Forbid rounding away fractional digits: allow only values
        // representable exactly with two decimal places.
        BigDecimal exact = amount.setScale(2, RoundingMode.UNNECESSARY);
        long cents = exact.movePointRight(2).longValueExact();
        String legacy = exact.toPlainString();

        int updated = jdbc.update("""
                UPDATE invoice_lines
                SET amount_text = ?, amount_cents = ?
                WHERE id = ?
                """, legacy, cents, lineId);

        if (updated != 1) {
            throw new IllegalArgumentException("Invoice line not found");
        }
    }
}
```

`RoundingMode.UNNECESSARY` requires exact scale conversion; if significant fractional digits would be dropped, Java throws `ArithmeticException` instead of silently rounding. `longValueExact()` also throws on overflow or remaining fractional parts. With multiple currencies, negative quantities, taxes, exchange rates, or varying minor units, replace the entire conversion with **approved domain rules** rather than reusing this example for all money.

A V1 writer can still update **only `amount_text`**. Therefore V2 must not read `amount_cents` as authoritative while V1 remains active. To avoid conflicts, forbid one place writing amounts with the new conversion while another reads unbackfilled cents without a state transition plan.

### 5.4. Backfill After Data Is Valid and Old Writers Stop

Once confirmed no V1 writers remain, run short batches; here each batch processes rows lacking the new value:

```sql
WITH batch AS (
    SELECT id
    FROM invoice_lines
    WHERE amount_cents IS NULL
    ORDER BY id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
UPDATE invoice_lines AS i
SET amount_cents = (i.amount_text::NUMERIC * 100)::BIGINT
FROM batch AS b
WHERE i.id = b.id
RETURNING i.id;
```

Prerequisite: **every `amount_text` is parseable, has at most two decimal digits, and fits the range**, verified before batches run; active V2 writers must keep both columns synced. Commit each batch separately and log range and succeeded row counts for restart after mid-run failures. For large tables, batch by ID ranges and save checkpoints, while never skipping rows via `SKIP LOCKED` and treating them as permanently done.

After backfill, check **every representation**, not only `NULL` counts:

```sql
SELECT count(*) AS missing_amounts
FROM invoice_lines
WHERE amount_cents IS NULL;

SELECT count(*) AS mismatched_amounts
FROM invoice_lines
WHERE amount_cents IS DISTINCT FROM
      (amount_text::NUMERIC * 100)::BIGINT;

SELECT id, amount_text, amount_cents
FROM invoice_lines
WHERE amount_cents IS DISTINCT FROM
      (amount_text::NUMERIC * 100)::BIGINT
ORDER BY id
LIMIT 100;
```

**Both counts must be 0** before switching reads, and reconciliation queries must run when the data source is sufficiently stable. If mismatches remain, fix the root cause (old writer, wrong mapping, dirty data), then rerun sync batches; do not drop the old column merely because "most rows look right". In multi-node systems, "no V1 remaining" includes jobs, ETL, consumers, admin scripts, and components outside the HTTP service deployment.

### 5.5. Cutover and Contract for the Type Change

After verification, the new app version can read `amount_cents`, recheck values under live traffic, and keep dual writes briefly so reverting to old readers stays possible. Then stop writing `amount_text` and drop it only when certain zero consumers use the old value.

```sql
ALTER TABLE invoice_lines
ADD CONSTRAINT invoice_amount_cents_nn
CHECK (amount_cents IS NOT NULL) NOT VALID;

ALTER TABLE invoice_lines
VALIDATE CONSTRAINT invoice_amount_cents_nn;

ALTER TABLE invoice_lines
ALTER COLUMN amount_cents SET NOT NULL;

-- Final contract, run in a separate release after compatibility period:
ALTER TABLE invoice_lines DROP COLUMN amount_text;
```

Non-negativity constraints on `amount_cents` and range limits can be added per business needs. When moving to `BIGINT`, Java should use `long`/`Long`, map JDBC/JPA types accurately, and **never use `int` or binary floating-point `double` for monetary values requiring precision**. DB type changes can also affect JSON APIs, Avro/Protobuf schemas, CSV exports, reports, and comparisons/aggregates.

## 6. Data Types with Special Conversion Traps

| Conversion | Risk | Protection |
|---|---|---|
| `INTEGER` → `BIGINT` | Resizing data/indexes may require rewrite and strong locks | Check DDL cost, related indexes/PK/FK; upgrade Java `Integer`/`int` → `Long`/`long` at the right time |
| `BIGINT` → `INTEGER` | Out-of-range values fail or lose information | Check `min/max`; do not cast while out-of-range values exist |
| `TEXT` → `NUMERIC(p,s)` | Unparseable, wrong locale, rounding, or precision overflow | Validate format, range, units, rounding policy; use `BigDecimal` for exact math |
| `NUMERIC` → `DOUBLE PRECISION` | Precision loss in decimal values using floating point | Accept only if domain tolerates approximation; never use for financial ledgers |
| `TIMESTAMP` → `TIMESTAMPTZ` | Local values without time zone may resolve to wrong instants | Identify origin time zone per dataset; handle DST/ambiguous inputs |
| String → enum/lookup | Legacy values missing from new enum, case sensitivity | Profile distinct values, define explicit mapping and normalize per domain decision |
| String/binary → JSON/JSONB | Legacy data is invalid JSON, changes representation/queries | Parse + schema-validate, keep raw input for error handling, compare semantics |
| Collation/encoding change | Sort order, equality/uniqueness comparisons can change | Audit normalization/collation, detect values that may collide afterward |

### 6.1. Time Zone Example: Do Not Guess Time Zones

If legacy `occurred_local TIMESTAMP WITHOUT TIME ZONE` genuinely stores **local time in a known region**, convert to an instant via an auditable rule:

```sql
ALTER TABLE events ADD COLUMN occurred_at_utc TIMESTAMPTZ;

UPDATE events
SET occurred_at_utc = occurred_local AT TIME ZONE 'Asia/Ho_Chi_Minh'
WHERE occurred_at_utc IS NULL;
```

This SQL is only valid if **every value in the dataset actually belongs to that time zone**. If part of the data entered from another time zone, or contains ambiguous/nonexistent DST times, the exact instant cannot be recovered solely from a zoneless `TIMESTAMP` column. Rely on ingestion history, per-record time zones, or confirmed business rules before converting. In Java, distinguish `LocalDateTime` (no offset/zone) from `Instant`/`OffsetDateTime` (representing an instant/appropriate offset); do not assume the JVM default time zone matches the data environment.

### 6.2. Changing Primary Keys or Foreign Keys Requires Inspecting the Whole Dependency Graph

If `orders.id INTEGER` is referenced by `order_items.order_id INTEGER`, changing only `orders.id` to `BIGINT` without auditing child tables and Java DTOs causes mapping mismatches or constraint failures. Migrations must inspect **all FK columns, indexes, sequences/identities, API IDs, message schemas, and external systems**. Changing an ID name or ID type may require a multi-table, multi-service transition workflow rather than one `ALTER COLUMN`.

If creating new IDs and switching FKs, maintain an **old ID → new ID mapping table**, verify zero duplicates/omissions, and keep the mapping while old consumers still use old IDs. Never alter business-meaningful identifiers without planning for URLs, caches, logs, and data already emitted externally.

## 7. Bidirectional Compatibility in Rolling Deployments

In many systems, **the new schema is applied before the new app runs**. Yet for some period afterward, V1, V2, old jobs, unfinished backfills, and in-flight requests from prior versions coexist. Transitions must be checked against a **version matrix**, not just SQL statement order.

| Phase | Active Schema | Allowed Writers | Allowed Readers | Condition Before Next Step |
|---|---|---|---|---|
| A. Initial | Old column only | V1 writes old | V1 reads old | Inventory all dependencies |
| B. Expand | Both old and new columns, new nullable | V1 writes old | V1 reads old | DDL succeeds, V1 remains stable |
| C. Deploy V2 | Both | V1 writes old; V2 writes both | V1/V2 both read **old** | No V1 or equivalent writers remain |
| D. Backfill/verify | Both | Only writers writing both | Read old as authoritative | Mismatch equals 0; no divergent write paths |
| E. Cutover | Both | Writers write both, then switch to new | V3 reads new; V2 may still read old while dual write stays active | V2/V1 readers stopped; rollback window passed |
| F. Contract | New column only | V4 writes only new | V4 reads only new | Zero code/integrations using old schema |

**Crucial point:** in phase E, while V2 readers still read the old column, **do not stop dual writes**. In phase F, once the old column is dropped, a restarted old V1/V2 pod can fail immediately. Thus application image/version rollback policies must align with the schema's evolution level.

### 7.1. Commonly Forgotten Write Paths

- Background workers and scheduled jobs running on separate deployment schedules.
- Operational scripts, manual `psql`, batch imports, and BI tools with direct `UPDATE` rights.
- Consumers processing old events from queues and applying different transformation logic.
- ORM dirty checking writing stale entity state and overwriting another writer's updates if mappings/versions are misconfigured.
- CDC connectors, logical replication, or caches/search indexes still expecting old column names and types.
- Downstream systems parsing JSON/Avro/Protobuf with incompatible types or field names.

When multiple writers cannot update simultaneously, a **DB trigger syncing two columns** is an option, yet requires clear authoritative-source rules, loop/side-effect prevention, and testing for trigger order, bulk imports, replication, contention, and write cost. Triggers can protect data inside the DB during transition, **but do not automatically synchronize external services**. Do not deploy bidirectional triggers blindly: when both columns carry differing values, decide which wins or reject the write.

## 8. Batched Backfill Without Long Transactions

Updating tens of millions of rows in one transaction can hold row locks long, generate massive WAL, increase replica lag, cause bloat, and make rollbacks expensive. In PostgreSQL, you can batch by ID and commit per group; however, group selection must avoid **permanently skipping locked rows**.

### 8.1. Rerunnable Batch Pattern

```text
Loop:
  BEGIN
  Select up to N unsynced rows using a clear check condition
  UPDATE from current source data, RETURNING modified IDs
  COMMIT
  Record metrics: modified count, rate, errors, replica lag, lock wait

After returning few or 0 rows in a batch:
  Do not conclude completion from SKIP LOCKED
  Re-verify entire invariant; process skipped rows
  Cut over only when mismatched row count is truly 0
```

To avoid rescanning from the start too often on large tables, use a **high-water mark** by ID or time, while handling late-arriving rows, updated values, and rows previously skipped by `SKIP LOCKED`. A naive checkpoint `last_id = 100000` can leave a locked row ID 99999 permanently skipped. Solutions include catch-up sweeps, per-row status tables, or retryable claims; **globally, mismatches must still be verified**.

### 8.2. Correctness Under Concurrent Updates

Suppose backfill selects row 42 with old name `Lan`; concurrently, a new request renames it to `Linh`. If the job loaded `Lan` into Java and later executes `UPDATE display_name = 'Lan'`, it can overwrite the new value. A safer pattern **locks the row and copies from the source column directly in SQL** during update, while all active writers follow the authoritative-source and dual-write convention. Locking and update conditions depend on isolation level and query shape.

Do not `SELECT` from a read replica to obtain backfill values to write to the primary when latest data is required: replica lag can cause stale overwrites. If backfilling via CDC, track log positions, lag, and version-ordered update policies so old events do not overwrite newer events.

### 8.3. Load Throttling and Rerunnability

- Choose batch size by measurement: latency, row lock count, WAL, replica lag, and transaction duration—not a hardcoded 10,000 rows for every table.
- Use a dedicated connection pool/concurrency limit or quota so migration does not starve business requests.
- Configure lock timeouts, deadlines, jittered backoff, and retry limits for contention errors; distinguish invalid-data errors from transient errors.
- Keep transformations **idempotent**: rerunning must not re-multiply values. `SET amount_cents = amount_text::NUMERIC * 100` is rerunnable; `SET amount_cents = amount_cents * 100` is not.
- Log script/version run, batch range, updated counts, errors, and IDs needing manual handling; plan pause and resume from verified state.
- Enforce least privilege and limit logging personal data; do not dump full customer details just to debug a migration.

## 9. Evaluating DDL, Indexes, and Constraints on PostgreSQL

Schema changes can affect locks, indexes, statistics, and the query planner. Before running on production, evaluate at least:

| Step | Impact to Inspect | Risk Mitigation |
|---|---|---|
| `ALTER TABLE ADD COLUMN` | Acquires DDL lock; some defaults/constraints cost more | Add nullable first, add constraints after backfill |
| `RENAME COLUMN` | Usually fast metadata change, yet acquires table lock | Use expand/contract if rolling deployment needs both old/new names |
| `ALTER COLUMN TYPE ... USING` | May rewrite table/indexes, causing heavy locks and I/O | Validate data, test staging with representative data, or migrate gradually via new column |
| `SET NOT NULL` and `VALIDATE CONSTRAINT` | Checks data; acquires locks of varying strength | Add appropriate CHECK, backfill first, validate using supported mechanics |
| Building new index | Consumes CPU/IO; regular build can block writes | Consider `CREATE INDEX CONCURRENTLY` when write blocking must be minimized |
| Dropping old column/index | Breaks old code; may retain metadata/space until maintenance | Defer until zero old readers/writers remain; measure locks and schedule |

If an index is needed for queries on the new column, PostgreSQL provides:

```sql
CREATE INDEX CONCURRENTLY idx_customers_display_name
ON customers (display_name);
```

**`CREATE INDEX CONCURRENTLY` cannot execute inside an explicit transaction block** and has specific failure rules; a failure can leave an invalid index requiring inspection/cleanup per DB version docs. Do not assume migration tools automatically run this outside transactions: Flyway/Liquibase or the runner must be configured appropriately. An index on display name is also not always needed; create it only if queries truly benefit and collation/search semantics are defined.

For short DDL operations risking lock contention, use bounded wait limits in a dedicated migration transaction:

```sql
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '10s';
ALTER TABLE customers ADD COLUMN IF NOT EXISTS alternate_name TEXT;
COMMIT;
```

This is an **example of timeout configuration**, not a step to run in the `customer_name` → `display_name` migration from section 4. If a timeout occurs or an existing column has a different type, stop and investigate rather than proceeding on guesses. `IF NOT EXISTS` does not prove an existing column has the right type, constraints, or semantics. `statement_timeout` and `lock_timeout` do not replace execution/rollback plans, especially when migrations exceed one statement.

## 10. Verifying Data Before, During, and After Cutover

A reliable migration requires **quantitative evidence** that data was converted accurately:

1. **Baseline:** record row counts per group, null counts, min/max, parse-error rates, and anomalies before running.
2. **During backfill:** measure updated rows, rate, errors, remaining mismatched rows, replica lag, lock waits, and memory/I/O; keep a list of unconvertible rows.
3. **Before cutover:** confirm zero old writers remain; run mismatch checks across all data or a reliable snapshot/reconciliation, validate constraints, and verify Java mappings.
4. **After cutover:** verify real business transactions, API read results, newly created data, and zero drift between old/new representations during the dual-write window.
5. **Before contract:** monitor queries/writes on the old column from jobs, BI, ETL, and apps for a sufficiently long period; confirm backups/recoverability.

### 10.1. Row Counts Are Necessary but Insufficient

If both source and target tables have 1,000,000 rows, 10,000 rows could still hold wrongly converted values. Similarly, equal total monetary sums **do not prove each invoice is accurate** because errors can cancel out. Combine:

- **Per-row** checks by ID and equivalent transformation (`IS DISTINCT FROM` when nulls exist).
- Constraint checks: `NULL`, uniqueness, FKs, value ranges, and business states.
- Grouped aggregate reconciliation (by tenant, month, status) to spot anomalous clusters.
- Targeted boundary sampling: 0, very large, invalid, Unicode, null, boundary time zones, and data created/edited during backfill.
- Canonicalized checksum/hash comparisons when needed; **matching hashes or totals cannot replace all semantic checks**.

### 10.2. Snapshot Selection and Reconciliation Timing

If a record is continuously modified by writers between two reconciliation `SELECT` queries, mismatch counts may reflect **different read timestamps**, not migration bugs. In PostgreSQL `READ COMMITTED`, each statement gets its own snapshot; for consistent reporting across statements, consider a read-only transaction with suitable isolation, or briefly pausing writers/doing a controlled cutover. Holding snapshots very long on large tables carries MVCC/vacuum costs, so balance lock duration, scan time, and version-based reconciliation carefully.

When reconciling financial or identity data across systems, use authoritative sources and explicit operation IDs/versions; never let a lagging read replica serve as proof a record is missing.

## 11. Recovering When Migration Is Incomplete or Results Are Wrong

Distinguish **application rollback**, **DDL rollback**, and **data recovery**:

| State | What Can Be Done? | Limitations |
|---|---|---|
| `ADD COLUMN` done, readers not switched | Keep old app, continue or clean up new column once verified safe | DDL can still affect locks and metadata |
| Mid-backfill, new data incomplete | Pause, fix root cause, rerun idempotent batches | Do not read new column as authoritative before validation passes |
| Cutover to new reads, dual write active | Can switch readers back to old if old column stays accurate and all writers maintain it | If any writer writes only new, old column becomes stale |
| Old writes stopped or old column dropped | Usually needs forward fix, verified reverse migration, or restore | Do not assume redeploying V1 is enough to recover lost data |
| Lossy rounding/cast | Full recovery only from original source/trusted backup | Cannot reconstruct lost digits from rounded numbers |

**Backup/PITR must be verified by restore drills**, not merely by a backup job reporting `SUCCESS`. Before high-risk migrations, know how long restore takes, which restore point satisfies RPO/RTO, who holds authority to execute it, and how it affects **new writes from other applications**. Restoring an entire DB to an earlier point can lose valid data created afterward; sometimes restoring into a separate environment and extracting/reconciling specific rows is needed.

A **forward fix** is often more sensible than rolling back schema once multiple apps use the new type: add a corrective column, patch mapping/converters, rerun backfill, verify, and perform a controlled cutover. Keep an audit trail and do not overwrite user-edited data without conflict rules.

## 12. Flyway, Liquibase, and Splitting Migrations Across Releases

In Spring applications, Flyway or Liquibase typically **versions migrations**, records history, and guarantees change ordering. Tools only orchestrate scripts: **they do not prove the new schema is safe with old apps or that casting does not lose data**.

An illustrative release schedule:

```text
Release 1: EXPAND migration (add nullable new column)
Release 2: V2 app writes both, reads old
Dedicated job: backfill + scan/reconciliation, runnable in multiple passes
Release 3: stop V1 writers, confirm mismatch=0, switch reads to new
Release 4: stop old writes, add constraints and monitor metrics
Release 5: CONTRACT migration (drop old column after compatibility period)
```

With migration tools:

- **Never edit the contents of a versioned migration already applied in another environment** to silently change its effect. Create a new migration or use tightly governed history repair when genuinely required.
- Do not let every pod's startup backfill tens of millions of rows while scaling out. Large backfills should be **singly coordinated jobs or have claim/idempotency mechanisms**, progress tracking, and quotas.
- Be careful with PostgreSQL migrations needing **non-transactional execution**, such as `CREATE INDEX CONCURRENTLY`; configure runners per tool and DB version capabilities.
- Do not use Hibernate `ddl-auto=update` to replace verified migrations in production. ORM mappings must reflect each release's schema; database migrations must have their own release order and rollback policy.
- Do not deploy the contract release before confirming consumers using the old schema have exited the system. Check schema compatibility across APIs, events, and external batches too.

With multi-tenant or sharded databases, migrations must be tracked **per database/shard**. One updated shard does not mean all shards are ready. Require version/health gates before routing requests or schema-dependent code to shards not yet at that version.

## 13. Testing Compatibility Boundaries and Mid-Flight Failures

Do not merely verify that a SQL script finishes on a clean fixture. A solid plan must test **old/new coexistence and failures at each milestone**:

| Scenario | How to Test | Evidence Required |
|---|---|---|
| V1 running on expanded schema | Upgrade schema while keeping V1 app | All V1 reads/writes still succeed |
| V1 and V2 concurrently updating a row | Run two instances/connections and coordinate write schedules | V2 reads old authoritative source, avoiding stale new values |
| V2 writing across two business steps | Trigger exception/rollback | Both columns either commit together or roll back together |
| Backfill stopped mid-batch | Kill worker or controlled fault injection | Committed batches remain valid; rerun does not corrupt via duplicate conversion |
| Row locked during `SKIP LOCKED` | Hold a row lock in another connection | Job does not treat skipped row as done; final reconciliation catches it |
| Invalid monetary strings | Insert `'12.345'`, `'N/A'`, oversized numbers | Migration rejects or quarantines; does not round or replace with 0 |
| Monetary boundary conversion | Test `0.01`, max `BIGINT` in cents, negative values | Accurate mapping for agreed domain; overflow detected |
| Time zone change | Data across regions/DST boundaries | Does not fabricate instants for under-specified values |
| Deploy V3 then roll back app | V3 reads new, revert to V2 while dual write exists | V2 still reads old column accurately within rollback window |
| Run V1 after contract | Attempt old queries after column drop | Test confirms expected failure to guard against untimely code rollback |
| DDL during long transactions | Hold transaction on connection A, run migration on B | `lock_timeout` triggers; app does not stall beyond budget |
| Actual constraint checks | Write missing/null row after constraint validation | DB rejects violating values; mapping/app handles error properly |

With PostgreSQL, run integration tests on a DB version matching production. Inspect `EXPLAIN` and query statistics to verify new columns/indexes serve real workloads. In transactional tests, note that Spring Test can open a transaction and roll back afterward, thereby **hiding errors that occur only at commit**. Include tests crossing real commit boundaries, inspect results via an independent connection, and use barriers/latches rather than hoping `Thread.sleep` triggers a race condition.

Never run destructive tests or kill connections in production. For large tables, build representative datasets matching row counts, index sizes, invalid-value distributions, and update rates to estimate migration time, WAL/replica lag, disk space, and lock wait.

## 14. Comprehensive Scenario: Changing Customer Code from Integer to String

An application currently uses `customers.customer_code INTEGER`, yet new requirements allow regional prefixes like `VN-000123`. Directly altering the column to `TEXT` and changing the Java field from `Integer` to `String` appears simple, yet historical data is referenced by `orders.customer_code`, URLs, caches, and emitted events.

A sound workflow:

1. **Clarify code semantics:** is this a mutable display code or an immutable primary-key identifier? If it is a display code, prefer keeping an **immutable surrogate key** (`customer_id BIGINT/UUID`) as the FK and adding a new `customer_code`; avoid forcing every FK to change for a new formatting rule.
2. **Expand:** add `customer_code_new TEXT` or a code mapping table, keeping old keys and columns so V1 continues running; enforce unique constraints at the confirmed scope (global or per-tenant).
3. **Define mapping:** e.g., `123` → `VN-000123` only with proof all old codes belong to region `VN`; do not assume customer prefixes if data spans regions. Save mapping/audit records for reconciliation.
4. **Release compatible V2:** write both representations while still meaningful. If new codes contain letters unrepresentable in the old type, **full dual-write is impossible for all new values**; either gate issuing new-format codes until after cutover or design compatibility adapters with explicit contracts.
5. **Backfill and verify:** compare row counts, per-customer mappings, uniqueness, FKs, downstream data, and API paths. Check for collisions, such as two distinct normalization rules yielding the same new code.
6. **Cutover:** move the whole system to the new code, updating read/write endpoints, DTOs, and events; keep the old code as a read-only alias during transition if needed.
7. **Contract:** remove old fields/constraints once all clients, reports, and consumers are ready; retain the mapping table if historical links require long-term lookup.

This example shows a type change **is not always a bijection**. When the new format permits values unrepresentable in the old column, preserving V1 compatibility requires **deferring incompatible new data generation** or actively ending V1 support; dual-write alone cannot overcome value-domain limits.

## 15. Common Misconceptions

- **"Renaming a column in PostgreSQL is fast so it will not affect the application."** False: data may stay intact, yet V1 SQL/ORM can no longer find the old name; DDL still needs locks.
- **"Adding a new column and running backfill once means reads can switch."** False if old writers still write the old column or batches skip locked rows.
- **"`COALESCE(new_column, old_column)` is always safe."** Wrong when the new column holds **non-null yet stale** values because an old writer updated the old column after backfill.
- **"`VARCHAR` to `INTEGER` only needs `CAST`."** False: dirty data, overflows, meaningful leading zeros, and nulls can alter semantics.
- **"Equal row counts in two tables mean no data was lost."** False: reconcile per-row content and invariants, not just counts.
- **"`NUMERIC` to `DOUBLE` does not affect money."** False: binary floating point cannot represent every decimal value accurately.
- **"If a migration fails, just redeploy the old app version."** False once old columns are dropped or data unrepresentable in the old schema has been written.
- **"`@Transactional` wrapping the whole backfill is safer."** Not by default: one giant transaction holds locks, generates WAL, and lengthens rollbacks; short batches and verification are needed.
- **"Running fast on staging means production will be fast too."** Uncertain: indexes, row counts, replication, concurrent writers, and long transactions change costs substantially.
- **"Having backups means instant rollback."** False: restores must be tested, meet RTO/RPO, and protect valid writes occurring after the backup timestamp.
- **"Updating only the JPA entity is enough."** False if native SQL, views, stored procedures, event schemas, ETL jobs, API contracts, or BI reports still use the old structure.

## 16. Data-Preserving Rename/Type-Change Rollout Checklist

1. **Are goals and mappings clear?** Are null rules, units, precision, rounding, time zones, characters, and old/new IDs specified?
2. **Has pre-change data been profiled?** Are there invalid rows, post-normalization duplicates, overflows, or unrepresentable values?
3. **Are dependencies inventoried?** Are apps, repositories, native SQL, jobs, ETL, views, triggers, events/APIs, indexes, PK/FKs, and external docs affected?
4. **Is a rolling deployment needed?** If so, are the V1/V2/V3 compatibility matrix and authoritative-source cutover point defined?
5. **Do old writers still exist?** Are mechanisms in place so V1 cannot leave stale values in the new column before cutover?
6. **Is backfill safely rerunnable?** Are batching, checkpoints, resource limits, and sweep reconciliation of skipped rows implemented?
7. **Have values and constraints been verified?** Mismatch=0, valid null/unique/FK rules, no business-invalid rounding or time-zone shifts?
8. **Has DDL been tested under realistic load?** Are `lock_timeout`, rewrite/index/WAL/disk estimates, maintenance windows, or migration splits prepared?
9. **Are rollback/forward-fix boundaries explicit?** After which step is V1 unusable, and after which step is restore/reconciliation required?
10. **Have backups and recovery actually been verified?** Are RPO/RTO, isolated-environment restore plans, and audit trails ready?
11. **Is the Spring migration runner ordered properly?** Are Flyway/Liquibase, transaction modes, backfill jobs, per-shard schema versions, and access rights managed?
12. **Was post-cutover monitoring performed?** Did you observe new writes, legacy queries, schema errors, mismatches, p95/p99, and replica lag before contract?

**Conclusion:** Safe renaming or type changing is not just writing an `ALTER TABLE` command, it is **governing a transition of the source of truth**. Add new structures first, let old and new code coexist under explicit rules, convert data with accurate and rerunnable transformations, verify invariants under real concurrency, and only then switch reads/writes and drop old structures. In Java applications, managing transactions, version compatibility, retries, backups, and recoverability determines whether schema evolution truly **preserves data and business meaning**.
