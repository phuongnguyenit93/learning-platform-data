# Determining Data Types and Record Sizes

> **Chapter:** Storage Requirements  
> **Module:** `DATA_PERSISTENCE_FUNDAMENTALS` — foundations of durable data persistence in Java: data modeling, schemas, queries, indexes, transactions, isolation, concurrency control, schema evolution, security, backup, and performance.

Before creating tables, choosing a storage technology, or estimating disk capacity, developers need to answer two questions: **what kind of data does each field actually hold** and **how many resources will one record consume when stored, indexed, and updated**? These two decisions are closely linked: data types determine value ranges, precision, comparison semantics, queryability, and part of the physical size; record size affects read/write latency, index size, backups, and operational cost.

For example, storing prices as `double` can cause binary rounding errors; storing timestamps as strings makes reliable comparison difficult; using `VARCHAR(255)` for every column does not automatically occupy 255 bytes across every DBMS, yet it leaves open choices about limits, encoding, and querying. A "300-byte data" record can also require significantly more space once row metadata, alignment, indexes, row versions, and transaction logs are included.

After this lesson, learners will be able to:

- Translate business requirements into field lists, logical types, nullability, value domains, and appropriate SQL/Java types.
- Distinguish value size, physical row size, index size, and system-wide capacity.
- Estimate UTF-8 string length, variable-length data, `NULL`, and the impact of very large fields.
- Create an example schema in PostgreSQL, map it to JDBC, and measure sizes using sample data.
- Forecast capacity from record generation rate, retention period, and update, backup, and replication overhead.

## 1. Moving from Business Requirements to Each Field's Value Domain

Choosing the right data type starts from **the meaning of the value**, not from SQL syntax. For an order event recording system, build an inventory before writing the schema:

| Question | Example answer | Impact on choice |
| --- | --- | --- |
| Is this an identifier, quantity, monetary amount, or point in time? | `event_id` is a unique identifier; `amount_minor` is an amount in the smallest currency unit | Choose `UUID`, `BIGINT`, or the corresponding semantic type; avoid `FLOAT` for money |
| What are the current and future value domains? | `tenant_id` must be positive; status has a few valid values | Choose a sufficiently large numeric range, `CHECK` constraint, or lookup table |
| Are missing values allowed? | `source_reference` may be unknown; `occurred_at` is required | Intentional `NULL` and `NOT NULL` where invariants require it |
| How many characters **and bytes**? | Descriptions may contain Vietnamese text and emoji; currency codes use ASCII codes | Account for encoding, input validation, and length limits |
| Which fields are filtered, sorted, or joined on? | Lookups by `tenant_id`, timestamp, `event_id` | Choose types with stable comparison semantics and design indexes around query patterns |
| Are values sensitive or subject to separate retention periods? | Customer notes may contain personal data | Restrict content, access control, encryption, and retention |
| Are rows updated frequently? | Order status changes; recorded events may be immutable | Account for row versions, index churn, and transaction logs |

A "record" can mean several things: a Java object, a relational row, a JSON document, a broker message, or an object in object storage. Their sizes are **not equal** even when representing the same information. This lesson uses PostgreSQL to illustrate schemas and measurements; do not apply PostgreSQL physical numbers directly to MySQL, MongoDB, Redis, or another data store.

## 2. Distinguishing Logical Types, Java Types, and Storage Types

For Java, separate three layers:

1. **Logical/business type:** monetary amount, currency code, identifier, UTC timestamp, status, text, attachments.
2. **Application type:** `long`, `BigDecimal`, `UUID`, `Instant`, `String`, `byte[]`, record/class, or value object.
3. **Storage type:** `BIGINT`, `NUMERIC(p,s)`, `UUID`, `TIMESTAMPTZ`, `VARCHAR(n)`, `TEXT`, `JSONB`, `BYTEA`, and DBMS-specific types.

| Need | Suggested PostgreSQL | Suggested Java | Notes on meaning and size |
| --- | --- | --- | --- |
| Small counts or stable numeric-code status | `SMALLINT` (2 bytes), `INTEGER` (4 bytes) | `short`/`int` or explicitly mapped enum | Avoid numeric codes if the catalog changes without managed mapping |
| Numeric IDs, large counters, money in minor units | `BIGINT` (8 bytes) | `long` | Check value range, unit rules, and overflow |
| Exact decimals, exchange rates, quantities | `NUMERIC(p,s)` (variable size) | `BigDecimal` | Define precision, scale, and rounding rules |
| Approximate measurements | `REAL` (4 bytes), `DOUBLE PRECISION` (8 bytes) | `float`, `double` | Unsuitable when exact financial decimal values must be represented |
| Global identifier | `UUID` (16 bytes) | `UUID` | Smaller and often more convenient to query than string UUID representations |
| Boolean | `BOOLEAN` (1 byte of data) | `boolean` / `Boolean` | Use wrapper when state can be `NULL`; row width also has overhead |
| Timezone-independent calendar date | `DATE` (4 bytes) | `LocalDate` | Suitable for birth dates, calendar effective dates; do not use for instants |
| Absolute point in time | `TIMESTAMPTZ` (8 bytes) | `Instant` or `OffsetDateTime` | PostgreSQL stores an instant and displays it in the session timezone; it does not preserve the input offset |
| String with business limit | `VARCHAR(n)` or `TEXT` + `CHECK` | `String` | UTF-8 byte length differs from character count; variable-length type |
| JSON document queried by attribute | `JSONB` | DTO/record + serialization | Has binary, update, and dedicated index overhead; not compact by default |
| Relatively small binary content | `BYTEA` | `byte[]` / stream | Large data should generally live in object storage depending on architecture |

**Do not choose a type solely because "smaller is better".** `SMALLINT` saves space per value over `INTEGER` but has a smaller range; exceeding the limit requires a migration. `VARCHAR(20)` cannot fix a business definition that inherently requires longer Unicode text. Size must be balanced with correctness, queryability, and evolvability.

### Monetary Amounts: Minor Units or Decimals?

If a product handles a single currency with a well-defined minor unit, `amount_minor BIGINT` can represent the exact count of minor units. For example, `12345` corresponds to 123.45 currency units *when* that currency has two decimal places. Do not apply a two-decimal-place rule universally across all currencies and calculations.

When handling exchange rates, taxes, or quantities requiring more fractional digits, use `NUMERIC(19, 4)` with `BigDecimal` and a consistent `RoundingMode`:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal subtotal = new BigDecimal("123.45");
BigDecimal taxRate = new BigDecimal("0.075");
BigDecimal tax = subtotal.multiply(taxRate)
                         .setScale(2, RoundingMode.HALF_UP);
```

`NUMERIC(19,4)` allows up to 19 decimal digits, with 4 digits after the decimal point; **it does not default to 19 bytes**. `BigDecimal` preserves controlled decimal representation, whereas `new BigDecimal(0.1)` inherits inaccuracy from the `double` literal; prefer string constructors or `BigDecimal.valueOf` where appropriate.

## 3. Strings and Unicode: Character Count Differs from Byte Count

In a UTF-8 database, ASCII characters typically take 1 byte/character, many accented Vietnamese characters take 2 to 3 bytes per Unicode code point, and emoji can take 4 bytes/code point. A single visible character may consist of multiple code points, so "user-perceived characters" does not always equal the number of code points either.

PostgreSQL `VARCHAR(n)` limits the character count as counted by the database; **it does not guarantee at most `n` bytes on disk**. `TEXT` and `VARCHAR` use a similar variable-length storage mechanism when unbounded; `CHAR(n)` pads with spaces and is not a good default even for business-fixed-length strings.

```sql
SELECT
    char_length('Xin chào 👋') AS logical_characters,
    octet_length('Xin chào 👋') AS encoded_bytes;
```

If both the application and database use UTF-8, Java can measure the actual encoded payload bytes:

```java
import java.nio.charset.StandardCharsets;

String description = "Xin chào 👋";
int javaCodeUnits = description.length();  // Counts UTF-16 code units.
int utf8Bytes = description.getBytes(StandardCharsets.UTF_8).length;
```

`String.length()` in Java counts UTF-16 code units, not visible characters and not UTF-8 bytes. To bound content properly, define a clear *policy* for character limits, byte limits, or both; enforce it at both the API and database layers instead of arbitrarily truncating strings and causing data loss.

**Do not treat maximum size as average size.** A `description TEXT` field may usually be empty, sometimes 80 bytes, yet a small fraction of rows may be tens of KB. Measure representative samples by percentiles (p50, p95, p99, max) and analyze unusually large rows separately. Compression or out-of-line storage mechanisms such as PostgreSQL TOAST make the relationship between original text size and physical size more complex.

## 4. Designing an Order Event Record

Suppose a Java system receives order-change events from multiple tenants. Business requirements call for lookups by tenant and timestamp; preventing duplicate event writes; representing monetary amounts accurately; and storing a short note plus optional extensible attributes.

```mermaid
flowchart LR
    A["Business requirements"] --> B["Value domains and constraints"]
    B --> C["SQL types / Java types"]
    C --> D["Records and indexes"]
    D --> E["Measure real data"]
    E --> F["Growth forecasting"]
    F --> G["Adjust schema and retention"]
```

Illustrative PostgreSQL schema:

```sql
CREATE TABLE purchase_event (
    event_id UUID PRIMARY KEY,
    tenant_id BIGINT NOT NULL CHECK (tenant_id > 0),
    order_id BIGINT NOT NULL CHECK (order_id > 0),
    amount_minor BIGINT NOT NULL CHECK (amount_minor >= 0),
    currency_code VARCHAR(3) NOT NULL
        CHECK (currency_code ~ '^[A-Z]{3}$'),
    status VARCHAR(24) NOT NULL
        CHECK (status IN ('CREATED', 'PAID', 'CANCELLED', 'REFUNDED')),
    occurred_at TIMESTAMPTZ NOT NULL,
    source_reference VARCHAR(64),
    description TEXT,
    attributes JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    version INTEGER NOT NULL DEFAULT 0 CHECK (version >= 0)
);

-- For querying a tenant's event list ordered by time.
CREATE INDEX idx_purchase_event_tenant_time
    ON purchase_event (tenant_id, occurred_at DESC, event_id);
```

Key decisions:

- `event_id UUID PRIMARY KEY` enforces uniqueness; adding a primary key also creates the corresponding index in PostgreSQL.
- `tenant_id` and `order_id` use `BIGINT` for a large ID range, though ID allocation rules and tenant access checks are still needed at the access layer.
- `currency_code VARCHAR(3)` restricts values to exactly three uppercase ASCII letters in this example; validating against supported currency codes requires additional logic or a lookup table.
- `status` uses a bounded string with `CHECK` for readability; if the status domain changes, schema and compatible code must be deployed together. Using small integers or a dedicated `ENUM` entails different trade-offs for migrations and querying.
- `description TEXT` and `attributes JSONB` are flexible but require policies limiting JSON size, attribute count, and access permissions; otherwise a few huge records can dominate storage and latency.
- `version` is for optimistic locking on updates, requiring `WHERE version = ?` to control concurrency; merely having a `version` column does not prevent lost updates by itself.

The index `idx_purchase_event_tenant_time` serves the pattern:

```sql
SELECT event_id, order_id, status, occurred_at
FROM purchase_event
WHERE tenant_id = 42
  AND occurred_at < TIMESTAMPTZ '2026-11-01 00:00:00+00'
ORDER BY occurred_at DESC, event_id DESC
LIMIT 50;
```

Use `EXPLAIN (ANALYZE, BUFFERS)` with realistic data to verify index effectiveness. For stable multi-page pagination, handle the time + ID key pair, time boundaries, and ordering when records share identical timestamps; the example above shows only the filter/sort, not full cursor pagination logic.

### Java and JDBC Mapping

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.UUID;
import javax.sql.DataSource;

record PurchaseEventInput(
    UUID eventId,
    long tenantId,
    long orderId,
    long amountMinor,
    String currencyCode,
    String status,
    Instant occurredAt,
    String sourceReference,
    String description,
    String attributesJson
) {}

final class PurchaseEventRepository {
    private final DataSource dataSource;

    PurchaseEventRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void insert(PurchaseEventInput e) throws SQLException {
        String sql = """
            INSERT INTO purchase_event
              (event_id, tenant_id, order_id, amount_minor, currency_code,
               status, occurred_at, source_reference, description, attributes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CAST(? AS JSONB))
            """;
        try (Connection conn = dataSource.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setObject(1, e.eventId());
            ps.setLong(2, e.tenantId());
            ps.setLong(3, e.orderId());
            ps.setLong(4, e.amountMinor());
            ps.setString(5, e.currencyCode());
            ps.setString(6, e.status());
            ps.setObject(7, OffsetDateTime.ofInstant(
                e.occurredAt(), ZoneOffset.UTC));
            ps.setString(8, e.sourceReference());
            ps.setString(9, e.description());
            ps.setString(10, e.attributesJson());
            ps.executeUpdate();
        }
    }
}
```

This example uses Java 17+ and text block syntax. Callers should validate required fields, length limits, tenant authorization, JSON validity, and value domains before invoking the repository; database constraints are the final line of defense. For a single `INSERT`, the connection uses the pool's default auto-commit setting if configured that way. If a business operation writes to multiple tables, the service must manage a shared transaction rather than opening independent connections for each repository.

## 5. Estimating Record Size: From Value to Physical Row

Summing type widths only yields a **payload estimate**, not a measurement on disk. Separate the components:

```text
Approximate physical row size
  = metadata/header + null bitmap + alignment
  + column value sizes (including headers for variable-length fields)
  + compression/TOAST or out-of-line storage effects

Table and index footprint
  = row data + free space / fillfactor / page overhead
  + unvacuumed row versions + TOAST data + indexes
```

In PostgreSQL, row layout, page layout, alignment, and variable-length column storage depend on version and configuration; only some types like `BIGINT`, `UUID`, `INTEGER`, and `TIMESTAMPTZ` have fixed widths as listed earlier. `NULL` typically stores no value payload itself, though it may require indicator bits and affect alignment. `TEXT`, `VARCHAR`, `NUMERIC`, and `JSONB` are variable-length data; large values may be compressed or moved to TOAST.

**Hypothetical example of an average event** with observed or estimated byte lengths:

| Field | Type | Assumed value bytes |
| --- | --- | ---: |
| `event_id` | `UUID` | 16 |
| `tenant_id`, `order_id`, `amount_minor` | 3 × `BIGINT` | 24 |
| `currency_code` | 3 ASCII characters | 3 |
| `status` | `CREATED`, 7 ASCII characters | 7 |
| `occurred_at` | `TIMESTAMPTZ` | 8 |
| `source_reference` | Example ASCII string | 24 |
| `description` | Sample UTF-8 text | 120 |
| `attributes` | Assumed encoded JSON payload | 70 |
| `created_at` | `TIMESTAMPTZ` | 8 |
| `version` | `INTEGER` | 4 |
| **Total value bytes (estimated)** | **Excluding overhead** | **284** |

The 284-byte total here **is only a sum of assumptions**, including an estimated 70 bytes for attribute content; `JSONB` has an internal representation different from text JSON. 284 bytes **is not** the physical size of a `purchase_event` row in PostgreSQL. Use `pg_column_size` and relation sizes to replace assumptions with actual measurements; do not multiply 284 by the row count and treat it as disk usage.

In particular, if `description` grows from 120 to 4,000 bytes for most records, average size and pages read can shift dramatically. Even if only 1% of records are 4,000 bytes long, the simple average for the description field alone is `0.99 × 120 + 0.01 × 4,000 = 158.8` bytes before compression and overhead; the length distribution matters more than a single "maximum VARCHAR" number.

## 6. Measuring Sizes in PostgreSQL

**Always measure real data or representative sample data.** Below are read-only queries to run after creating the table and loading test data:

```sql
-- Character length and byte length of strings in rows.
SELECT
    event_id,
    char_length(description) AS description_chars,
    octet_length(description) AS description_bytes,
    pg_column_size(attributes) AS attributes_stored_bytes,
    pg_column_size(purchase_event) AS estimated_tuple_bytes
FROM purchase_event
LIMIT 20;

-- Average column width collected by PostgreSQL statistics.
-- Run ANALYZE with appropriate privileges after loading representative data.
SELECT attname, avg_width
FROM pg_stats
WHERE schemaname = 'public'
  AND tablename = 'purchase_event'
ORDER BY avg_width DESC;

-- Relation, index, and TOAST storage sizes.
SELECT
    pg_size_pretty(pg_relation_size('public.purchase_event')) AS main_table,
    pg_size_pretty(pg_indexes_size('public.purchase_event')) AS indexes,
    pg_size_pretty(pg_total_relation_size('public.purchase_event')) AS total;
```

Interpreting the measurements:

- `char_length` and `octet_length` show the difference between characters and bytes; `NULL` returns `NULL`, not 0.
- `pg_column_size(value)` returns the representation size of the value as measured; measuring an entire row via a record expression gives an indicator, but **does not replace** measuring the entire relation on disk.
- `pg_stats.avg_width` is a statistical estimate from the analyzed sample. Accuracy depends on sample representativeness and when `ANALYZE` ran.
- `pg_relation_size` measures the main table fork, `pg_indexes_size` measures total index size, and `pg_total_relation_size` includes the relation, indexes, and associated TOAST. Do not add index size on top of `pg_total_relation_size` again.

To observe the distribution of large values, use percentile statistics on the encoded byte length of descriptions:

```sql
SELECT
    count(*) AS rows_count,
    avg(octet_length(description)) AS avg_description_bytes,
    percentile_cont(0.5) WITHIN GROUP
        (ORDER BY octet_length(description)) AS p50_bytes,
    percentile_cont(0.95) WITHIN GROUP
        (ORDER BY octet_length(description)) AS p95_bytes,
    max(octet_length(description)) AS max_bytes
FROM purchase_event
WHERE description IS NOT NULL;
```

On very large tables, a full-table scan to compute percentiles can be expensive in I/O and CPU; use sampling or collected statistics where appropriate. `pg_total_relation_size / count(*)` can sometimes help estimate average cost per row, but it is easily skewed if the table is empty, has many empty pages, has dead tuples, or recently underwent many `DELETE` operations. Do not base capacity commitments on a single query.

## 7. Capacity Forecasting by Load and Retention

After measuring, translate record size into resource requirements. For data stored in one main table and its indexes, a simple planning formula is:

```text
Active records ≈ new records per day × retention days

Primary data footprint
  ≈ active records × (average row bytes + average index bytes)
    + headroom for free pages, updates, dead tuples, and operations

System-wide capacity
  = primary + replicas + WAL/logs + backups + other temporary data
```

**Hypothetical sizing example (not measured results):**

| Parameter | Value |
| --- | ---: |
| New events per day | 1,000,000 |
| Online retention period | 30 days |
| Average row size including overhead | 480 bytes |
| Average index allocation per record | 220 bytes |
| Data and index cost per record | 700 bytes |

Then:

```text
N = 1,000,000 × 30 = 30,000,000 records

Base capacity = 30,000,000 × (480 + 220)
              = 21,000,000,000 bytes
              ≈ 21 GB (decimal)

30% planning headroom = 21 × 1.30 = 27.3 GB
```

The figure 27.3 GB is a **planning estimate for data and indexes on one primary in this hypothetical scenario**. It does not yet include WAL, replicas, snapshots/backups, other tables, temporary structures, MVCC retention of deleted rows, data spikes, or real variance between small and large records. If there are two physical replicas of the same scale, that data alone may require roughly three copies; separate budgets must be allocated for each node, backups, and logs. Time-based table partitioning and deletion/archiving policies help manage retention, but do not shrink individual records.

### How Do Heavy Writes and MVCC Change the Calculation?

*Live* size does not capture full runtime storage usage. In PostgreSQL, `UPDATE` can create new row versions; indexes can also incur writes, while cleanup depends on VACUUM and system load. Thus, for the same 30 million active rows, a heavily updated table can consume more disk than an append-only immutable event table.

Beyond disk space, wide rows lead to:

- Fewer rows per page, increasing pages read and cache memory needed.
- Higher network bandwidth and Java heap usage when `SELECT *` returns unneeded large columns.
- Higher WAL, replication, and backup overhead under heavy writes or updates to large fields.
- Wider indexes when many columns are added to keys/`INCLUDE`; more indexes speed up some queries but increase insert/update overhead.

Planning must separate **row count**, **per-row size**, **large-value distribution**, **update frequency**, and **query characteristics**.

## 8. Choosing Data Types Is Also Choosing How to Query and Maintain

### Separate Frequently Queried Fields from Large Payloads

If every request only needs `event_id`, `status`, and `occurred_at`, do not force it to load long `description` or large `attributes`:

```sql
SELECT event_id, status, occurred_at
FROM purchase_event
WHERE tenant_id = ?
ORDER BY occurred_at DESC
LIMIT 50;
```

Large fields can be fetched when the user opens details, or split into another table or object storage when justified by size, access pattern, and lifecycle. Do not split merely to "reduce column count": extra joins have a cost, and separating related data can make atomic updates harder.

### `JSONB` or Typed Columns?

`JSONB` fits unstable or extensible attributes, while required fields, frequently filtered fields, constrained fields, or join keys should generally be strongly typed columns. A GIN index on JSONB can improve searchability but increases storage size and write cost; measure the real workload before adding one. If `attributes->>'priority'` is queried frequently, consider promoting it to a column or using an appropriate indexed expression.

### Identifiers and Keys

`UUID` has a 16-byte binary representation in PostgreSQL, whereas a standard UUID string has 36 characters; the `UUID` type enforces syntax and proper comparisons. However, its impact on index locality and page splits depends on ID distribution, generation order, and index type; do not assert that UUID is always slower or faster than `BIGINT`. Measure under actual write volume and queries.

### Security and Encryption

Full-database disk encryption typically does not change logical column types, whereas application-level field encryption can enlarge payloads due to nonces, tags, encoding, or metadata. Encrypting values can change filtering, sorting, and indexing capabilities; security and record size must be designed together. Do not write sensitive personal data into arbitrary JSON fields without access controls.

## 9. Length Constraints, Schema Changes, and Java Compatibility

Choosing smaller types must not truncate data or lose precision. Common mistakes include:

| Initial choice | Risk | Prevention |
| --- | --- | --- |
| `INTEGER` for unbounded growing IDs | Approaching 32-bit limit forces type change | Estimate ID allocation rate and lifecycle; choose an appropriate range |
| `DOUBLE PRECISION` for money | Representation/arithmetic decimal errors | `BIGINT` minor units or `NUMERIC` per business rules |
| `VARCHAR(20)` for multilingual names | Valid names rejected; character counting differs from UI expectations | Derive limits from user requirements; measure bytes and characters |
| `TIMESTAMP WITHOUT TIME ZONE` for an instant | Timezone ambiguity across systems | `TIMESTAMPTZ` + `Instant` for absolute points in time |
| Storing all metadata as unconstrained JSON | Inconsistent data, hard to query, easy bloat | Typed columns for core fields; schemas/limits for extensions |
| Storing multi-MB files directly in hot rows | Queries, backups, and bandwidth become costly | Consider object storage with metadata in DB |
| Assuming `NULL` = 0 or empty string | Loses distinction between "unknown" and "zero/empty" | Define semantics and apply `NOT NULL` where needed |

When a schema needs to expand, follow a migration sequence compatible across application versions:

1. Add new columns/structures or widen limits using tested migrations; evaluate table locks, data rewrites, and index impact.
2. Deploy Java code that can read both old and new shapes during the transition period if needed.
3. Backfill in monitored batches, checking rows with out-of-range or invalid data.
4. Switch write/read paths to the new shape, verifying queries and actual storage sizes.
5. Drop old types/columns once no running application version depends on them.

Do not assume every `ALTER COLUMN TYPE` executes instantaneously or without locking; behavior depends on the type conversion, table size, and DBMS version. An initial design with sensible headroom reduces painful migrations, though it does not replace the need for schema evolution.

## 10. Practice Exercise: Budgeting a Record Type

A Java application has a `document_upload` table with `id`, `owner_id`, `file_name`, `content_type`, `size_bytes`, `checksum`, `object_key`, `created_at`, and `scan_status`. The system ingests about 200,000 files/day and retains metadata online for 90 days.

Complete these steps:

1. Choose PostgreSQL and Java types for each field. Explain why `size_bytes` typically needs `BIGINT`, `created_at` represents an instant, and `checksum` requires a standardized algorithm and representation length.
2. Propose a business limit for `file_name` and how to measure UTF-8 characters/bytes; explain why entire file contents are not stored in a `VARCHAR`.
3. Generate sample data with ASCII names, Vietnamese text, emoji, and some `NULL` fields. Measure `octet_length`, `pg_column_size`, and `pg_total_relation_size`; distinguish logical size from physical size.
4. Estimate active records: `200,000 × 90 = 18,000,000`. Use measured row/index sizes to forecast capacity, then add headroom, WAL, replicas, and backups.
5. Predict common queries (`WHERE owner_id = ? ORDER BY created_at DESC`) and propose a suitable index; measure query latency and index size after creation.
6. Specify the retention policy, metadata and external object deletion, and a plan if the filename limit must increase or the checksum algorithm changes later.

The expected output is not a single "bytes/record" number, but a table of assumptions, a constrained schema, representative measurement data, and a capacity model that can be updated as load changes.

## 11. Pre-Signoff Storage Requirements Checklist

- [ ] Every field has a defined business meaning, value range, and `NULL` semantics.
- [ ] SQL and Java types preserve money, precision, identifiers, timestamps, and Unicode data.
- [ ] Length limits and realistic length distributions exist for variable-length fields; oversized payloads are handled intentionally.
- [ ] Row size is measured using representative data, not merely summed from DDL column widths.
- [ ] Indexes are chosen from query patterns, estimated, and measured separately.
- [ ] Forecasts account for write rate, retention period, updates/MVCC, WAL, replicas, backups, and headroom.
- [ ] Input validation and DB constraints enforce invariants even with multiple writers.
- [ ] Compatible migration plans exist when numeric ranges, string lengths, or data representations change.
- [ ] Metrics track storage usage, row counts, index sizes, query latency, and growth rates over time.

**Decision principle:** start from meaning and value ranges, choose storage types that preserve business semantics, measure sizes on representative data, and forecast tables, indexes, and operational copies together. This keeps Java persistence correct during transaction processing while providing an evidence base to control performance, capacity, security, and recoverability.
