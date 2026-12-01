# Query and Output Data Regression Testing After Schema Changes

A schema change can break an application in many ways: SQL statements stop running, JOINs multiply rows, totals drift, NULLs are handled differently, data types get converted, APIs rename fields, or queries slow down. Therefore, migration testing does not stop at confirming `ALTER TABLE` succeeds.

**Query regression testing** verifies that queries and data behaviors relied upon by applications remain correct after changes. **Output data testing** verifies that result sets match the committed structure, row count, values, types, nullability, ordering, and business semantics.

This lesson belongs to **Database SQL → Testing and Debugging → Query and Output Data Regression Testing After Schema Changes**. It covers building a dependency inventory, defining output contracts, creating fixtures and expected results, running pre/post-migration tests, verifying schemas and backfilled data, ensuring multi-version deployment compatibility, performance testing, and CI integration.

## 1. Why Are Regression Tests Needed After Schema Changes?

A schema is a contract between the database and its consumers: APIs, repositories, ORMs, reports, ETL pipelines, background jobs, stored procedures, and external systems. A change can cause zero syntax errors while still altering output results.

For example, previously each order had a single total column:

~~~sql
CREATE TABLE don_hang (
    id BIGINT PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL,
    tong_tien DECIMAL(12,2) NOT NULL,
    trang_thai VARCHAR(20) NOT NULL
);
~~~

Later, the system extracts payments into a separate table to support multiple payments:

~~~sql
CREATE TABLE thanh_toan (
    id BIGINT PRIMARY KEY,
    don_hang_id BIGINT NOT NULL REFERENCES don_hang(id),
    so_tien DECIMAL(12,2) NOT NULL,
    trang_thai VARCHAR(20) NOT NULL
);
~~~

Legacy queries still execute, yet joining orders with payments can return multiple rows per order. Another `SUM` can double-count order totals or include failed transactions.

Types of regression:

- **Syntax:** queries fail to parse due to changed tables, columns, types, or functions.
- **Result structure:** column names, aliases, column order, types, precision, scale, or nullability change.
- **Values:** totals, dates, statuses, or calculations become wrong.
- **Cardinality:** row counts shift due to JOINs, filters, 1:N relationships, or backfilled data.
- **Semantics:** values remain type-valid while their business meaning shifts.
- **Compatibility:** old app instances break against the new schema during rolling deployments.
- **Performance:** queries return right answers yet turn slow, scan excessive rows, or hit timeouts.
- **Historical data:** backfills lose, duplicate, or mis-convert legacy rows.

A successful migration proves only that DDL ran. It does not prove consumers still receive the right data.

## 2. Testing Layers Needed

| Layer | What to Verify | Example |
| --- | --- | --- |
| Schema contract | New structure is right | Columns, types, defaults, FKs, indexes |
| Migration | Old data converted accurately | Backfill, counts, checksums |
| Query regression | Old/new SQL runs accurately | `SELECT`, `JOIN`, CTE, view |
| Output contract | Result set has right shape | Aliases, types, nullability |
| Data correctness | Values are accurate | Totals, order counts, statuses |
| Compatibility | App and schema interoperate | Old app against expanded schema |
| Performance | No regression past thresholds | Latency, reads, plans |
| End-to-end | Business flows stay intact | Create order then inspect report |

No single layer replaces the others. Correct schema metadata does not prove data is right; one passing snapshot output does not prove every other query remains compatible.

## 3. Inventorying Affected Queries and Consumers

Before modifying a schema, locate every dependency on the objects changing:

- SQL inside repositories, services, and query builders.
- ORM entities, mappings, relationships, and generated queries.
- Views, materialized views, stored procedures, functions, and triggers.
- API responses, exports, reports, and dashboards.
- Scheduled jobs, ETL pipelines, imports/exports, and reconciliations.
- Other consumers or services sharing the database.
- Operational scripts, migrations, seeds, and support tooling.
- Related indexes, constraints, generated columns, permissions, and roles.

Text search in a repository helps, yet misses dynamic SQL, in-database objects, or external BI tools.

### 3.1. Dependency Matrix

Example changing how order totals are computed:

| Component | Query / Object | Dependency | Risk |
| --- | --- | --- | --- |
| Detail API | `getOrder` | `tong_tien` | Response value and type |
| List API | `listOrders` | JOIN `thanh_toan` | Order duplication |
| Daily report | `revenueByDay` | `SUM` | Double counting |
| Export | `exportOrders` | Column aliases | Headers and column order |
| View | `v_don_hang` | Old column | Invalid view |
| Reconciliation job | `reconcile` | Payments / refunds | Discrepancy |
| ORM | `Order` entity | Mapping | Nulls or type conversion |

Each entry should record owner, inputs, schema dependencies, output contract, edge cases, frequency, blast radius, and existing tests.

### 3.2. Risk Prioritization

Prioritize deep testing for:
1. Balances, payments, inventory, permissions, and business states.
2. Queries shared across multiple consumers.
3. Queries summing money or counting entities.
4. JOINs across newly altered relationships.
5. Dynamic SQL, views, procedures, and ORM mappings.
6. Reports driving operational decisions.

Run smoke tests across the full inventory and deep tests by risk. Never use prioritization as an excuse to skip testing lower-risk queries.

## 4. Defining Output Contracts Before Writing Tests

An output contract specifies what consumers may rely on from a query:

- Name and alias of each column.
- Column order if consumers read by ordinal.
- SQL type, precision, scale, length.
- Nullability.
- Row count and key uniqueness.
- Row ordering if guaranteed.
- Rounding rules and units.
- Timezone and timestamp precision.
- Collation and string comparison rules.
- Representation of status, boolean, JSON.
- Meaning of NULL, defaults, and omitted fields.

Example contract for an orders API:

~~~text
order_id       : 64-bit integer, NOT NULL
customer_name  : string, NOT NULL
total_amount   : decimal(14,2), NOT NULL
paid_amount    : decimal(14,2), NOT NULL
balance_due    : decimal(14,2), NOT NULL
created_at     : UTC timestamp
status         : value from published status set
~~~

Do not just write "returns list of orders." Specify type, nullability, and semantics of every field.

### 4.1. Aliases and Column Order

Changing a query from:

~~~sql
SELECT SUM(so_tien)
FROM thanh_toan;
~~~

to:

~~~sql
SELECT SUM(so_tien) AS tong_da_thanh_toan
FROM thanh_toan;
~~~

can break mappers, JSON serializers, exports, or name-based column readers. Explicit aliases belong in the contract.

Row order is guaranteed only with `ORDER BY`. For stable results, add a unique key tie-breaker:

~~~sql
SELECT id, tao_luc
FROM don_hang
ORDER BY tao_luc, id;
~~~

When ordering is not part of the contract, tests should compare by key rather than relying on incidental execution plan order.

## 5. Designing Intentional Fixtures

Fixtures are data crafted to exercise logic branches. A small, well-structured fixture is usually far more valuable than a huge, opaque data dump.

Example for orders and payments:

| Order | Items | Payments | Status |
| --- | --- | --- | --- |
| 101 | Two item lines | Paid in full | PAID |
| 102 | One item line | None | UNPAID |
| 103 | Three item lines | Partial payment | PARTIAL |
| 104 | No item lines | None | DRAFT |
| 105 | One item line | Paid then refunded | REFUNDED |
| 106 | Two item lines | Two payments | PAID |

Cases to include:
- Zero related rows, one child row, and multiple child rows.
- Two rows sharing the same sort key.
- NULL, default, empty string, and numeric zero.
- Decimals with scale and values near maximum precision.
- Dates at day/month/year edges and DST transitions if applicable.
- Mixed case, Vietnamese diacritics, Unicode normalization, whitespace, and special chars.
- Soft-deleted records.
- Legacy orphans if testing legacy data handling.
- Duplicate keys and constraint violations.
- Legacy states needing backfill.
- Values right at type or length limits.

### 5.1. Stable Fixture IDs

Use readable fixed IDs like `9101`, `9102`, or deterministic UUIDs. Avoid assuming sequences start at 1 under parallel tests or unreset databases.

If IDs are auto-generated, capture the generated key from `INSERT` or query back via natural keys.

### 5.2. Independent Tests

Each test should create its own fixtures or use a strictly controlled shared fixture. Never let Test B depend on Test A running first.

Pattern:

~~~text
Arrange: create fixtures and DB state
Act: execute query or business operation
Assert: verify shape, values, and invariants
Cleanup: roll back or delete fixtures
~~~

Rollback works cleanly when every operation runs on the same connection and transaction. It cannot clean up commits made on separate connections, external side effects, or non-transactional DDL on certain DBMSs.

## 6. Building Independent Expected Results

The expected result is the oracle tests compare against. It must be independent of the logic under test.

Sources of expected results:
- Hand calculations on small fixtures.
- Explicitly declared expected tables.
- Independent business formulas.
- Reviewed baseline snapshots.
- Domain invariants that must always hold.

Fixture example:

| Order | Item Line | Unit Price | Quantity | Expected Total |
| --- | ---: | ---: | ---: | ---: |
| 101 | 2 | 50.00 | 2 | 100.00 |
| 101 | 3 | 25.00 | 4 | 100.00 |
| **Total** | | | | **200.00** |

Expected can be written explicitly as `Decimal("200.00")`. Never copy-paste the exact `JOIN` and `SUM` under test to compute expected, because both sides would share the same bug.

### 6.1. Snapshot / Golden Tests

Golden tests save approved outputs and compare new outputs against the snapshot. Useful for reports or large structured outputs.

Risks:
- Snapshots may capture sensitive data.
- Large diffs are hard to review.
- Developers may blindly update snapshots just to turn CI green.
- A single snapshot cannot represent every input.

Review snapshots like code and tie them to explicit schemas, dialects, and versions.

### 6.2. Invariants

Invariants are properties that must always hold:
- Allocated totals equal header totals per rounding rules.
- Zero duplicate `order_id`s in a one-row-per-order output.
- Non-negative stock quantities if required by domain.
- Every child row has a valid parent.
- Total balance before and after internal transfers stays conserved.
- Zero invalid terminal states.

Invariants frequently catch bugs missed by small snapshots.

## 7. Running Baseline and Candidate Before/After Migration

You can spin up two independent databases from the same old schema and fixture:

~~~mermaid
flowchart TD
    A["Old schema + fixture"] --> B["Baseline database"]
    A --> C["Candidate database"]
    C --> D["Run migration"]
    B --> E["Run baseline queries"]
    D --> F["Run new queries"]
    E --> G["Normalize results"]
    F --> H["Normalize results"]
    G --> I["Compare contract and invariants"]
    H --> I
    I --> J["Evaluate diffs and performance"]
~~~

Baseline and candidate must represent the exact same logical starting state. If fixtures differ, diffs cannot tell whether the migration caused a regression.

Workflow:
1. Build DB at the old version.
2. Load fixtures with edge cases.
3. Run baseline queries and capture needed outputs.
4. Build candidate from the identical starting state.
5. Run the migration.
6. Verify schema and backfilled data.
7. Run regression queries.
8. Compare shape, values, and invariants.
9. Run compatibility and performance checks.

When output changes intentionally, update expected results per a reviewed business decision—never auto-accept diffs blindly.

## 8. Verifying the Schema Contract

After migration, check:
- Table/view existence.
- Column names, types, precision, scale, and length.
- `NULL`/`NOT NULL`, defaults.
- Primary keys, unique constraints, FKs, checks.
- Indexes and column order.
- Generated/identity properties.
- Charset/collation.
- View/procedure signatures.
- Permissions and ownership.

### 8.1. PostgreSQL

~~~sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    udt_name,
    is_nullable,
    column_default,
    numeric_precision,
    numeric_scale,
    character_maximum_length
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'don_hang'
ORDER BY ordinal_position;
~~~

Check constraints:

~~~sql
SELECT
    tc.constraint_name,
    tc.constraint_type,
    kcu.column_name,
    ccu.table_name AS referenced_table,
    ccu.column_name AS referenced_column
FROM information_schema.table_constraints tc
LEFT JOIN information_schema.key_column_usage kcu
  ON tc.constraint_schema = kcu.constraint_schema
 AND tc.constraint_name = kcu.constraint_name
LEFT JOIN information_schema.constraint_column_usage ccu
  ON tc.constraint_schema = ccu.constraint_schema
 AND tc.constraint_name = ccu.constraint_name
WHERE tc.table_schema = 'public'
  AND tc.table_name = 'don_hang';
~~~

### 8.2. MySQL

~~~sql
SHOW CREATE TABLE don_hang;

SELECT
    column_name,
    column_type,
    is_nullable,
    column_default,
    extra
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name = 'don_hang'
ORDER BY ordinal_position;
~~~

### 8.3. SQL Server

~~~sql
SELECT
    c.name AS column_name,
    t.name AS data_type,
    c.max_length,
    c.precision,
    c.scale,
    c.is_nullable,
    dc.definition AS default_definition
FROM sys.columns c
JOIN sys.types t ON c.user_type_id = t.user_type_id
LEFT JOIN sys.default_constraints dc
  ON c.default_object_id = dc.object_id
WHERE c.object_id = OBJECT_ID('dbo.DonHang')
ORDER BY c.column_id;
~~~

### 8.4. Oracle

~~~sql
SELECT
    column_name,
    data_type,
    data_length,
    data_precision,
    data_scale,
    nullable,
    data_default
FROM user_tab_columns
WHERE table_name = 'DON_HANG'
ORDER BY column_id;
~~~

### 8.5. SQLite

~~~sql
PRAGMA table_info('don_hang');
PRAGMA foreign_key_list('don_hang');
PRAGMA index_list('don_hang');
~~~

SQLite foreign key enforcement must be enabled per connection via appropriate configuration. Never assume declaring an FK enforces it on connections where enforcement is off.

### 8.6. Comparing by Logical Contract

Physical types vary across DBMSs: integer/bigint, boolean, timestamp, numeric. When supporting multiple dialects, check against a logical contract and per-DBMS adapters rather than forcing identical physical type names.

## 9. Testing Data After Backfill

Schema migrations can add columns, change types, split tables, or normalize data. Verify that historical rows migrated accurately.

Example moving from order totals to a payments table:

~~~sql
CREATE TABLE thanh_toan (
    id BIGINT PRIMARY KEY,
    don_hang_id BIGINT NOT NULL REFERENCES don_hang(id),
    so_tien DECIMAL(14,2) NOT NULL,
    trang_thai VARCHAR(30) NOT NULL
);
~~~

If the migration generates an initial transaction per order, specify clearly how drafts, failed payments, refunds, and partial payments are represented. Never assume the sum of all transactions equals the paid amount.

### 9.1. Row Counts and Key Reconciliation

~~~sql
SELECT COUNT(*) AS so_don
FROM don_hang;

SELECT COUNT(DISTINCT don_hang_id) AS so_don_co_thanh_toan
FROM thanh_toan;
~~~

These two numbers need not match if draft orders have no payments yet. Expected values must follow business rules.

### 9.2. Finding Orphans

~~~sql
SELECT t.*
FROM thanh_toan t
LEFT JOIN don_hang d ON d.id = t.don_hang_id
WHERE d.id IS NULL;
~~~

When FKs are mandatory and data must be clean, expected is 0 rows.

### 9.3. Checking Against Unintended Duplication

~~~sql
SELECT don_hang_id, COUNT(*)
FROM thanh_toan
GROUP BY don_hang_id
HAVING COUNT(*) > 1;
~~~

This can be valid when multiple payments per order are supported. Tests must check against the new rule rather than assuming one payment per order.

### 9.4. Reconciling Amounts

~~~sql
SELECT
    d.id,
    d.tong_tien,
    COALESCE(
        SUM(
            CASE
                WHEN t.trang_thai = 'THANH_CONG'
                THEN t.so_tien
                ELSE 0
            END
        ),
        0
    ) AS da_thanh_toan
FROM don_hang d
LEFT JOIN thanh_toan t ON t.don_hang_id = d.id
GROUP BY d.id, d.tong_tien;
~~~

This is an illustrative example. Real rules must account for refunds, cancellations, fees, discounts, currencies, and rounding.

Matching counts do not prove data is accurate. Compare business keys, partitioned checksums/aggregates, and critical invariants.

## 10. Testing JOINs and Cardinality

Shifting a relationship from 1:1 to 1:N is a frequent source of regressions.

~~~sql
SELECT d.id, d.tong_tien, t.trang_thai
FROM don_hang d
LEFT JOIN thanh_toan t ON t.don_hang_id = d.id;
~~~

When an order has multiple payments, this returns multiple rows per order. That may suit a transaction screen while breaking an API contracted for one row per order.

### 10.1. Counting Rows After JOIN

~~~sql
SELECT
    COUNT(*) AS so_hang_join,
    COUNT(DISTINCT d.id) AS so_don
FROM don_hang d
LEFT JOIN thanh_toan t ON t.don_hang_id = d.id;
~~~

If joined rows exceed order count, 1:N duplication occurred. Tests must confirm cardinality matches the contract.

### 10.2. Aggregating Child Tables Before JOIN

~~~sql
WITH tong_thanh_toan AS (
    SELECT
        don_hang_id,
        SUM(so_tien) AS tong_da_thanh_toan
    FROM thanh_toan
    WHERE trang_thai = 'THANH_CONG'
    GROUP BY don_hang_id
)
SELECT
    d.id,
    d.tong_tien,
    COALESCE(t.tong_da_thanh_toan, 0) AS tong_da_thanh_toan
FROM don_hang d
LEFT JOIN tong_thanh_toan t
  ON t.don_hang_id = d.id;
~~~

Tests should cover orders with zero payments, one payment, multiple payments, mixed success/failed transactions, and refunds.

## 11. Testing NULLs, Defaults, Decimals, Timestamps, and Collations

### 11.1. NULL Differs from 0 and Empty Strings

~~~sql
SELECT
    COUNT(*) AS tong_hang,
    COUNT(ghi_chu) AS so_hang_co_ghi_chu,
    SUM(so_tien) AS tong_tien
FROM don_hang;
~~~

`COUNT(*)` counts all rows; `COUNT(column)` ignores NULL. Adding defaults or backfills alters counts and aggregates.

Tests must distinguish SQL NULL, numeric 0, empty strings, JSON `null`, and omitted JSON keys wherever those states carry distinct meanings.

### 11.2. Defaults and Legacy Data

Adding a column with `DEFAULT` has storage and backfill semantics varying by DBMS/version. Verify:
- Visible values on old rows.
- New `INSERT` omitting the column.
- `INSERT` explicitly passing NULL.
- `UPDATE` not touching the column.
- Re-running or resuming the migration if applicable.

### 11.3. DECIMAL and Floating Point

For money:
- Verify precision/scale post-migration.
- Boundary values near limits.
- Rounding and overflow.
- Driver mapping to `Decimal`/`BigDecimal`.
- Never cast to float and compare exact equality.

### 11.4. Timestamps and Timezones

Verify timezone, precision, date boundaries, DST where applicable, and serialization. Normalize to the contracted timezone/precision before comparing.

### 11.5. Collations and Unicode

Changing collation affects `ORDER BY`, `GROUP BY`, `DISTINCT`, comparisons, and unique keys. Fixtures should include mixed case, Vietnamese accents, Unicode normalization, whitespace, and lookalike strings.

## 12. Testing Aggregates and Window Functions

Aggregate queries can still run while producing wrong numbers due to new JOINs or duplicated rows.

Helpful assertions:
- Detail sums match header sums per rule.
- `COUNT(DISTINCT key)` matches expected entity counts.
- No missing or extra groups.
- `ROLLUP` subtotal NULLs distinguished from real NULLs.
- Rankings preserve ties properly.
- Running totals are not distorted by default window frames.
- Top-N matches exact semantics: N rows vs. N rank tiers.

Example:

~~~sql
SELECT
    khach_hang_id,
    SUM(tong_tien) AS tong
FROM don_hang
WHERE trang_thai <> 'HUY'
GROUP BY khach_hang_id;
~~~

This returns only customers with orders. If the API needs orderless customers with total 0, start from the customers table and `LEFT JOIN` the aggregated result. Fixtures must include orderless customers.

## 13. Testing from Database to Application Output

Result sets map through drivers into application types, then serializers emit JSON, CSV, or events:

~~~text
Database row
   ↓
Driver values + metadata
   ↓
Repository / ORM mapping
   ↓
Service transformation
   ↓
API DTO / CSV / event
   ↓
Consumer
~~~

A `BIGINT` can become `long`, `integer`, or `string`. A `DECIMAL` can become `Decimal`/`BigDecimal`, `string`, or floating point. Timestamps can lose timezone or precision during serialization.

### 13.1. Repository Tests

Verify SQL, row counts, values, driver types, NULLs, generated keys, and alias mappings.

### 13.2. API Tests

Verify JSON keys, number/string/boolean types, `null` vs. omitted keys, date formatting, pagination, sorting, and monetary precision. Confirm whether deprecated fields remain exposed during compatibility windows.

### 13.3. Export / Report Tests

Verify headers, column order when contracted, UTF-8, decimal/date formatting, subtotals, CSV escaping, row counts, and grand totals.

You do not need to repeat every assertion at every layer. Combine focused repository tests with targeted end-to-end tests verifying real mappings.

## 14. Compatibility During Rolling Deployments

Applications and schemas rarely deploy atomically. Old apps, new apps, long-running workers, and un-upgraded external consumers can coexist.

### 14.1. Expand-Contract

A multi-step pattern for breaking schema changes:

1. **Expand:** add new columns/tables while keeping old structures.
2. Deploy app code compatible with the expanded schema.
3. Dual-write both structures under controlled rules if needed.
4. Backfill old data in batches.
5. Reconcile old and new data.
6. Switch consumers to the new structure.
7. Monitor until zero old consumers remain.
8. **Contract:** drop old structures in a later release.

~~~mermaid
flowchart TD
    A["Old schema + old app"] --> B["Expand: add new structure"]
    B --> C["Deploy compatible app"]
    C --> D["Backfill legacy data"]
    D --> E["Reconcile old and new"]
    E --> F["Switch consumers to new schema"]
    F --> G["Monitor old consumers"]
    G --> H["Contract: drop old structure"]
~~~

### 14.2. Compatibility Matrix

| Application | Old Schema | Expanded Schema | Contracted Schema |
| --- | --- | --- | --- |
| Old app | Must run | Must run within compatibility window | Not expected to run |
| Transitional app | Per design | Must run | Version-dependent |
| New app | If supported | Must run | Must run |

Not every version pair needs support. Document the deployment strategy and lifetime of each version.

### 14.3. Backfills Require Dedicated Tests

Test batch boundaries, error resumption, safe idempotent re-runs, row counts, checksums, NULL/legacy values, trigger/audit side effects, lock contention, and concurrent writes during backfill.

## 15. Migration Testing on Legacy Data

Tests starting from an empty schema do not reflect production. Build a DB from historical migrations up to supported versions, load fixtures or anonymized snapshots, and upgrade.

Steps:
1. Build database from the old version.
2. Load representative data.
3. Capture counts and checksums.
4. Execute migrations in real order.
5. Inspect schema and migration history.
6. Reconcile newly migrated data.
7. Run the query regression suite.
8. Run compatibility and performance checks.

If production can sit at version N-3, test the upgrade path from N-3, not just from N.

### 15.1. Recovery

Test:
- Migration failing midway.
- Retrying migration.
- Partially applied migration.
- Backup restoration.
- Forward-fix.
- Lock duration and maintenance windows.
- Backfill resumption.

Not every destructive migration can be rolled back. Irreversible changes require backups and forward-fix plans.

## 16. DDL and Transactions Differ Across DBMSs

Do not assume all DDL rolls back identically:

- PostgreSQL supports transactional DDL for many commands, though some commands are forbidden inside transaction blocks.
- MySQL implicitly commits many DDL statements; atomic DDL in newer versions does not mean multi-DDL scripts roll back like DML transactions.
- Oracle implicitly commits most DDL.
- SQL Server supports transactional DDL for many commands with exceptions.
- SQLite supports transactional schema changes in many cases depending on command and version.

Migration frameworks may split transactions by dialect. Run tests against the exact production DBMS, version, and config.

## 17. Isolation, Cleanup, and Parallel Tests

### 17.1. Cleanup Strategies

- Transaction rollback: fast when all changes share one connection/transaction.
- `TRUNCATE`/`DELETE` fixtures: account for FKs, triggers, and sequences.
- Dedicated database/schema per suite: clean isolation.
- Ephemeral container per CI job: prevents state leakage.
- Dedicated schema per parallel worker where supported by DBMS.

### 17.2. Parallel Tests

Two tests sharing IDs or truncating the same table collide. Options:
- Namespace IDs/tenants per test run.
- Dedicated DB/schema.
- Never share mutable connections.
- Seed fixtures with a run ID.
- Lock only when resources must genuinely be shared.

Never run regression tests against production databases. Production-like data must be anonymized and access-restricted.

## 18. Integration Test Example with Python, pytest, and psycopg

This example assumes the test schema is migrated and contains `don_hang` and `thanh_toan`. Adjust column names per project.

~~~python
from decimal import Decimal
import os

import psycopg
import pytest


@pytest.fixture
def conn():
    dsn = os.environ["TEST_DATABASE_URL"]
    connection = psycopg.connect(dsn)
    try:
        yield connection
    finally:
        connection.rollback()
        connection.close()


def test_tong_thanh_toan_moi_don(conn):
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO don_hang (id, tong_tien)
            VALUES (9101, 200.00), (9102, 100.00)
            """
        )

        cur.execute(
            """
            INSERT INTO thanh_toan
                (id, don_hang_id, so_tien, trang_thai)
            VALUES
                (9201, 9101, 50.00, 'THANH_CONG'),
                (9202, 9101, 150.00, 'THANH_CONG'),
                (9203, 9102, 30.00, 'THAT_BAI')
            """
        )

        cur.execute(
            """
            SELECT
                d.id,
                COALESCE(
                    SUM(
                        CASE
                            WHEN t.trang_thai = 'THANH_CONG'
                            THEN t.so_tien
                            ELSE 0
                        END
                    ),
                    0
                ) AS da_thanh_toan
            FROM don_hang d
            LEFT JOIN thanh_toan t ON t.don_hang_id = d.id
            WHERE d.id IN (9101, 9102)
            GROUP BY d.id
            ORDER BY d.id
            """
        )
        actual = cur.fetchall()

    expected = [
        (9101, Decimal("200.00")),
        (9102, Decimal("0")),
    ]
    assert actual == expected
~~~

The test covers an order with multiple payments and an order with only a failed transaction, comparing `Decimal` instead of float. Fixture rollback works because `INSERT` and `SELECT` share the same connection. If the code under test opens another connection and commits, the fixture rollback cannot clean up that data.

### 18.1. Checking Schema Metadata

~~~python
def test_schema_don_hang(conn):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT column_name, data_type, is_nullable,
                   numeric_precision, numeric_scale
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'don_hang'
            ORDER BY ordinal_position
            """
        )
        columns = cur.fetchall()

    by_name = {row[0]: row[1:] for row in columns}
    assert "id" in by_name
    assert "tong_tien" in by_name
    assert by_name["tong_tien"][0] == "numeric"
    assert by_name["tong_tien"][1] == "NO"
~~~

Schema tests do not replace query tests. A column with the right type can still hold wrong data or be joined incorrectly.

## 19. Stable Output Comparison

### 19.1. Ordering

If ordering is part of the contract, assert the exact order and ensure the query has an `ORDER BY` with sufficient tie-breakers. If ordering is not part of the contract, compare by key:

~~~python
actual_by_id = sorted(actual, key=lambda row: row["id"])
expected_by_id = sorted(expected, key=lambda row: row["id"])
assert actual_by_id == expected_by_id
~~~

### 19.2. Decimal

~~~python
from decimal import Decimal

assert actual_amount == Decimal("200.00")
~~~

If scale is part of the contract, also verify metadata or serialization format. Never convert `Decimal` to float for exact equality comparisons.

### 19.3. NULL

Distinguish SQL NULL, 0, empty string, JSON `null`, and omitted keys. Mappers can conflate these cases if not explicitly tested.

### 19.4. Timestamp

Normalize timezone and precision according to the contract. Do not truncate milliseconds if the API guarantees microseconds.

### 19.5. Floating Point

If the domain uses approximate numbers, use a justified tolerance:

~~~python
assert abs(actual - expected) <= tolerance
~~~

Tolerance must be grounded in magnitude and business precision requirements, never loosened just to make a test pass.

## 20. Property-Based and Metamorphic Testing

Fixed fixtures verify concrete examples. Property-based testing generates many inputs to verify general invariants.

Examples:
- Line-item totals equal header totals per the formula.
- Stock quantities stay non-negative.
- Reordering input rows does not change totals.
- Adding a failed transaction does not increase the successfully paid amount.
- Splitting a payment into two parts with the same sum does not change the paid amount.
- Adding a customer with no orders does not change total revenue.

Metamorphic testing verifies relationships between two runs:
1. Run the query on fixture S.
2. Add an order of 10.00 for customer A.
3. Re-run.
4. Customer A's total increases by exact 10.00; other customers remain unchanged.

### 20.1. Invariant Check Queries

~~~sql
-- Find duplicate order keys in a set requiring uniqueness.
SELECT id, COUNT(*)
FROM don_hang
GROUP BY id
HAVING COUNT(*) > 1;

-- Find orphan payments.
SELECT t.id
FROM thanh_toan t
LEFT JOIN don_hang d ON d.id = t.don_hang_id
WHERE d.id IS NULL;

-- Find negative amounts if forbidden by the domain.
SELECT id, tong_tien
FROM don_hang
WHERE tong_tien < 0;
~~~

Expected can be 0 rows, but only when business rules genuinely forbid those cases. For example, a credit note may validly carry a negative amount.

## 21. Differential Testing Across Multiple DBMSs

If the application supports multiple DBMSs, run the same business logic across each dialect and compare normalized outputs.

What needs normalization:
- Integer/decimal/date/time.
- Boolean representation.
- NULL ordering.
- Collation.
- JSON representation.
- Error codes/classes per adapter.
- Metadata names/types if dialects differ.

~~~text
Business test case
       |
       +-- PostgreSQL adapter --> PostgreSQL test DB
       |
       +-- MySQL adapter -------> MySQL test DB
       |
       +-- SQL Server adapter --> SQL Server test DB
       |
       +-- Oracle adapter ------> Oracle test DB
       |
       +-- SQLite adapter ------> SQLite test DB
       |
       v
Normalize by output contract
       |
       v
Compare values and invariants
~~~

Not every extension needs to exist on every DBMS. Tests must explicitly note vendor-specific features and portable fallbacks.

## 22. Testing Views, Procedures, Triggers, and ORMs

A schema change can invalidate dependent objects or leave them running with stale logic.

Check:
- Views compile and return the right columns/values.
- Materialized views refresh at the right time.
- Stored procedure/function signatures.
- Triggers do not double-write or skip audit entries.
- Permissions and ownership.
- Dependency chains.
- Views no longer reference dropped/old columns.
- ORM mappings and generated SQL reflect the new schema.

Existing metadata does not prove the body logic is right. Execute objects against fixtures and assert output.

## 23. Performance Regression

A query can stay correct while slowing down because:
- Indexes were dropped or no longer fit.
- Implicit casts caused by new types.
- Stale statistics.
- Increased JOIN cardinality.
- Predicates became non-sargable.
- Sorts/hashes spill to disk.
- Partition pruning stopped working.
- CTEs/views materialize unexpectedly.
- New data distribution differs from before.

### 23.1. Controlled Benchmarks

- Use datasets large enough with realistic distributions.
- Compare identical inputs and data states.
- Warm up when appropriate.
- Repeat multiple runs; examine median and percentiles.
- Distinguish cold cache vs. warm cache.
- Record DBMS version, config, hardware, and concurrency.
- Never run heavy benchmarks on production.

### 23.2. Execution Plans

PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    khach_hang_id,
    SUM(tong_tien)
FROM don_hang
WHERE tao_luc >= DATE '2026-01-01'
GROUP BY khach_hang_id;
~~~

`EXPLAIN ANALYZE` actually executes the query; use only in safe environments if the query has side effects.

SQL Server provides Actual Execution Plan and `SET STATISTICS IO, TIME ON`. MySQL provides `EXPLAIN ANALYZE` in supported versions. Oracle provides execution plans and SQL Monitor depending on configuration/licensing. SQLite provides `EXPLAIN QUERY PLAN`.

Avoid asserting exact full plan text because optimizers validly switch plans across versions and statistics. Use latency budgets and meaningful guardrails such as avoiding full scans on large tables in hot paths, abnormal cardinality estimates, or disk spills.

### 23.3. Performance Budgets

| Query | Dataset | Example Target p95 | Guardrail |
| --- | --- | --- | --- |
| getOrder | 1 million orders | under 100 ms | PK lookup |
| listOrders | 1 million orders | under 300 ms | Pagination and index |
| revenueByDay | 12 months | under 2 s | No JOIN duplication |
| customerBalance | 10 million ledger rows | under 500 ms | Index by customer/time |

These are examples, not universal standards. Real thresholds must derive from SLOs and the target environment.

## 24. CI/CD for Query Regression

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Build application"]
    B --> C["Start isolated test DB"]
    C --> D["Run migrations from supported version"]
    D --> E["Schema contract tests"]
    E --> F["Load fixtures"]
    F --> G["Query regression suite"]
    G --> H["Data invariants and API tests"]
    H --> I["Performance smoke checks"]
    I --> J["Save sanitized reports"]
~~~

Pipelines can be split into:
- Fast tests on every pull request.
- Migration integration tests from prior versions.
- App/schema compatibility tests during the expand phase.
- Data reconciliation on anonymized copies.
- Periodic or pre-release performance tests.
- Read-only production smoke checks after deployment.

### 24.1. Pin DBMS Versions and Config

Testing on a different version than production can miss subtle semantics. Pin container image/version, extensions, encoding, timezone, collation, and critical settings. When supporting multiple major versions, run an intentional CI matrix.

### 24.2. Database Containers

Service containers or Testcontainers create isolated databases per job. Pin image tags, health checks, charset, timezone, extensions, and configs. Default container images do not necessarily match production.

### 24.3. Artifacts

Store migration version, DBMS version, test names, sanitized expected/actual diffs, query fingerprints, timings, and fixture versions. Never store credentials, connection strings with passwords, or raw personal data.

## 25. Managing Baselines and Expected Results

When business logic legitimately changes, expected results may also need updating. Process:
1. Identify which tests and outputs changed.
2. Cross-check against specs/tickets or business decisions.
3. Build fixtures reproducing the change.
4. Compute expected results independently.
5. Update snapshots/expected outputs.
6. Review diffs and output contracts.
7. Retain tests for legacy behaviors that remain valid.
8. Record which version/schema the baseline applies to.

Never update snapshots solely to turn CI green. If a diff cannot be explained, investigate first.

Version fixtures and snapshots by schema version or dialect where needed. Do not reuse one snapshot across every DBMS if valid representations differ.

## 26. Investigating Failed Regression Tests

Root causes may include misordered migrations, wrong fixtures, stale column references, JOIN duplication, incomplete backfills, timezone/locale differences, unrefreshed caches, mapping bugs, or production-mismatched DBMS configs.

Workflow:
1. Confirm DBMS/version and migration version.
2. Re-run the single failing test with fixed fixtures.
3. Inspect migration history and schema metadata.
4. Compare actual/expected by business key.
5. Classify the mismatch: schema, type, value, cardinality, ordering, or performance.
6. Check backfills, FKs, unique constraints, and indexes.
7. Inspect execution plans if performance-related.
8. Reproduce on the same dialect/version/config.
9. Fix the root cause and add a regression test for the discovered case.

Helpful diffs highlight the exact offending keys:

~~~text
Query: listOrdersForCustomer
Migration: 042 -> 043

Expected rows: 2
Actual rows:   3

Unexpected:
  order_id=101, payment_id=9202

Contract:
  One row per order

Observed:
  JOIN now returns one row per payment

Result:
  FAIL: output cardinality changed
~~~

Key-based failure messages pinpoint root causes far faster than massive JSON blobs.

## 27. Post-Schema-Change Regression Testing Checklist

### Before Migration

- Inventoried dependent queries, views, procedures, jobs, APIs, and reports?
- Defined output contracts?
- Created fixtures covering 0-1-n, NULL, duplicates, and boundary values?
- Computed expected results independently?
- Identified intentional changes?
- Does test DBMS/version match production?

### After Migration

- Migration history at the right version?
- Tables/columns/types/defaults/nullability match?
- PKs/FKs/unique/check constraints/indexes match?
- Legacy data fully backfilled?
- Zero unexpected orphans or duplicates?
- Queries still compile and run?
- Output names/types/nullability match?
- Row counts and cardinality match?
- Totals, counts, rankings, dates/times, and NULLs accurate?
- API/ORM/export mappings accurate?
- Views/procedures/triggers/permissions still working?
- Old/new apps compatible across the deployment window?

### Before Deployment

- Query regression suite passes?
- Invariants and reconciliation pass?
- Performance smoke checks within budget?
- Recovery/forward-fix plan in place?
- CI artifacts free of secrets?
- Metrics/logs ready to detect post-deploy issues?

## 28. Practical Principles

- **Test the contract, not just the SQL.** A running query does not prove consumers receive the right shape and meaning.
- **Fixtures must expose relationships.** Multiple child rows, zero child rows, NULLs, and duplicates uncover JOIN/aggregate bugs.
- **Expected results must be independent.** Never reuse the logic under test to compute oracle values.
- **Ordering is only contractual with `ORDER BY`.** When order matters, define tie-breakers.
- **Migrations must run on legacy data.** Empty schemas do not represent production.
- **Test compatibility.** Rolling deployments allow multiple app versions to coexist.
- **Performance is functional behavior.** Correct answers that breach SLOs are still regressions.
- **Snapshots require review.** Snapshots do not replace business specs.
- **Test each dialect.** Identical syntax does not guarantee identical semantics.

## 29. Official Documentation References

Consult references matching your DBMS, driver, and migration framework:

- **PostgreSQL:** [Information Schema](https://www.postgresql.org/docs/current/information-schema.html), [System Catalogs](https://www.postgresql.org/docs/current/catalogs.html), [EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html), [Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html).
- **MySQL:** [INFORMATION_SCHEMA](https://dev.mysql.com/doc/refman/8.4/en/information-schema.html), [SHOW CREATE TABLE](https://dev.mysql.com/doc/refman/8.4/en/show-create-table.html), [EXPLAIN](https://dev.mysql.com/doc/refman/8.4/en/explain.html).
- **SQL Server:** [Catalog Views](https://learn.microsoft.com/en-us/sql/relational-databases/system-catalog-views/catalog-views-transact-sql), [sys.columns](https://learn.microsoft.com/en-us/sql/relational-databases/system-catalog-views/sys-columns-transact-sql), [Execution Plans](https://learn.microsoft.com/en-us/sql/relational-databases/performance/execution-plans).
- **Oracle:** [Data Dictionary Views](https://docs.oracle.com/en/database/oracle/oracle-database/23/refrn/data-dictionary-views.html), [DBMS_METADATA](https://docs.oracle.com/en/database/oracle/oracle-database/23/arpls/DBMS_METADATA.html), [Execution Plans](https://docs.oracle.com/en/database/oracle/oracle-database/23/tgsql/generating-and-displaying-execution-plans.html).
- **SQLite:** [PRAGMA](https://www.sqlite.org/pragma.html), [EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html), [Foreign Key Support](https://www.sqlite.org/foreignkeys.html).
- **Python:** [pytest fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html), [psycopg transactions](https://www.psycopg.org/psycopg3/docs/basic/transactions.html).
- **Migration frameworks:** [Flyway](https://documentation.red-gate.com/flyway), [Liquibase](https://docs.liquibase.com/).

## 30. Conclusion

Regression testing after schema changes must prove three things:

1. **Schema matches the contract:** tables, columns, types, constraints, indexes, and dependent objects are created properly.
2. **Data and queries are right:** migrations neither drop nor duplicate data; SQL returns the committed shape, values, cardinality, NULLs, and ordering.
3. **The application operates properly:** mappings, APIs, jobs, reports, and versions interoperate; performance stays within acceptable limits.

A solid workflow starts from a dependency inventory, output contracts, intentional fixtures, and independent expected results. Next, stand up a DB on the old version, run migrations, verify schemas, run query regressions, reconcile invariants, and check compatibility and performance in CI.

What needs protecting when a schema changes is **the meaning of the data consumers depend on**. Regression tests turn that meaning into an executable contract that catches discrepancies before they reach production.
