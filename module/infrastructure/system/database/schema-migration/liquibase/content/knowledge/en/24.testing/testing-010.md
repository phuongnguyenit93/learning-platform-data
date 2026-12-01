# Generating Representative Datasets for Large Tables and Edge Cases

A migration may execute cleanly against a few dozen sample rows yet fail when applied to a production table with tens or hundreds of millions of rows. Real-world data often exhibits skewed distributions, high `NULL` rates, foreign keys concentrated on a handful of large customers, wildly varying string lengths, historical records from years ago, and anomalous values absent from simple fixtures. When test datasets fail to mirror these traits, teams underestimate backfill duration, miss constraint errors, overlook datatype overflows, or fail to spot prolonged locks.

This lesson belongs to the **Testing** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The scope of the module is to understand how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; and to practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

This lesson covers designing representative datasets for large tables and edge cases to test DDL/DML changesets, backfills, constraints, indexes, prior-version upgrades, and migration performance. The focus is profiling data before generating fixtures, faithfully modeling distributions and relationships, generating reproducible synthetic data, exercising boundary values, and retaining evidence so subsequent runs remain comparable.

After completing this lesson, you will be able to:

1. Identify data characteristics that impact migrations and performance.
2. Distinguish smoke, functional, representative, and scale/performance datasets.
3. Design fixtures preserving cardinality, skew, correlation, string lengths, and temporal distribution.
4. Generate deterministic synthetic data with fixed seeds while maintaining referential integrity.
5. Cover `NULL`, empty strings, boundaries, duplicates, Unicode, timezones, and anomalous legacy values.
6. Use representative data to test backfills, constraints, indexes, rollbacks, and idempotency.
7. Evaluate scale, runtime, locking, I/O, and application impact.
8. Organize safe, versioned, reproducible fixtures in CI/CD.

## 1. Why Small Sample Datasets Mislead Teams

Suppose a changeset adds a new column and backfills the `orders` table. On 100 rows, the `UPDATE` finishes in milliseconds. Yet in production, the table holds 80 million rows, many soft-deleted, some carrying large JSON payloads, and records heavily concentrated in a few large tenants. That exact statement can open a long-running transaction, spike WAL/redo volume, hold locks for too long, and induce replication lag.

A small fixture rarely exposes:

- Table scale and growth rate.
- Value distributions, cardinality, and skew.
- Correlations across columns.
- Rates of `NULL`, empty strings, and anomalous values.
- Fan-out ratios of child rows per foreign key.
- String lengths, JSON/BLOB sizes, and oversized values.
- Temporal distribution across old and recent records.
- Access concentration within specific tenants or partitions.
- Existing indexes, constraints, and historical data states.

A strong fixture does not need to clone all of production. It needs to reproduce the traits that govern migration logic and DBMS behavior.

### 1.1. Representativeness Does Not Mean Row-for-Row Clones

Synthetic data aims to preserve key structural properties, such as:

- `NULL` percentage in legacy columns.
- Proportions of `A`/`I`/`U`/unknown statuses.
- Distribution of orders per customer.
- Percentages of small vs. large tenants.
- Median, p95, and maximum string lengths.
- Fraction of records older than a given cutoff.
- Counts of duplicates or invalid values needing validation.
- Proportions of multi-level related records.

Real names, emails, or PII do not need to be kept when irrelevant to tests. For many migrations, a synthetic fixture with accurate statistical shape outperforms a poorly scrambled or broken production dump.

## 2. Start by Profiling the Data

Before generating fixtures, measure the properties of the source table. Where possible, profile on an approved snapshot or equivalent synthetic dataset. Never access or export sensitive data beyond authorized scope.

A useful profile typically includes:

| Category | Metrics to Inspect |
|---|---|
| Scale | Total rows, table size, index sizes |
| Cardinality | Distinct value count per column |
| Nullability | `NULL` and empty-string rates |
| Distribution | Frequencies by status, tenant, record type |
| Skew | Top keys by row count and their share |
| Length | Min, median, p95, p99, max of strings/payloads |
| Time | Min/max timestamps; distribution by day/month/year |
| Relationships | Child rows per parent key, orphan counts |
| Uniqueness | Duplicates along business keys |
| Quality | Malformed values, legacy codes, and anomalies |

### 2.1. Counting Total Rows and Storage Size

PostgreSQL example:

~~~sql
SELECT COUNT(*) AS total_rows
FROM app.orders;
~~~

Table and index sizes can be inspected via PostgreSQL catalog functions:

~~~sql
SELECT
    pg_size_pretty(pg_relation_size('app.orders')) AS table_size,
    pg_size_pretty(pg_indexes_size('app.orders')) AS indexes_size,
    pg_size_pretty(pg_total_relation_size('app.orders')) AS total_size;
~~~

These are PostgreSQL queries; other DBMS engines provide their own catalogs and size functions. Storage depends not only on row counts, but also datatypes, row formats, fill factor, compression, and indexes.

### 2.2. Profiling `NULL` Rates and Cardinality

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(status) AS non_null_status,
    COUNT(*) - COUNT(status) AS null_status,
    COUNT(DISTINCT status) AS distinct_status
FROM app.orders;
~~~

`NULL` percentage:

~~~sql
SELECT
    100.0 * SUM(CASE WHEN status IS NULL THEN 1 ELSE 0 END)
      / NULLIF(COUNT(*), 0) AS null_percent
FROM app.orders;
~~~

Compute ratios over the exact relevant population. If a migration affects only active records, profiling the whole table can mask the subset's true distribution.

### 2.3. Profiling Value Distributions

~~~sql
SELECT
    status,
    COUNT(*) AS row_count,
    100.0 * COUNT(*) / SUM(COUNT(*)) OVER () AS percentage
FROM app.orders
GROUP BY status
ORDER BY row_count DESC;
~~~

These numbers guide how many rows per status the fixture needs. Do not generate uniform status counts if production holds 95% `ACTIVE`, 4% `INACTIVE`, and 1% `UNKNOWN`, unless a test intentionally checks balanced branches.

## 3. Cardinality, Skew, and Cross-Column Correlation

These three properties heavily influence query plans, indexes, and migration runtimes.

**Cardinality** is the number of distinct values. A `status` column has low cardinality; `customer_id` typically has high cardinality.

**Skew** is uneven distribution. One tenant might hold 40% of rows while thousands of remaining tenants share 60%.

**Correlation** is dependence between columns. For instance, a large tenant's orders may cluster in recent months, whereas `CANCELLED` rows cluster in older records.

If a fixture picks `customer_id` uniformly and `created_at` independently at random, it erases skew and correlation and yields query plans unlike production.

### 3.1. Tenant Distribution Example

A SaaS platform has 10,000 tenants:

- 8,000 small tenants with a few hundred rows each.
- 1,900 medium tenants with tens of thousands of rows each.
- 100 large tenants with millions of rows each.

Generating 10,000 tenants with equal order counts misrepresents real workloads. Create tenant tiers by size and preserve their proportional share of total rows.

### 3.2. Measuring Top Keys

~~~sql
SELECT
    tenant_id,
    COUNT(*) AS row_count
FROM app.orders
GROUP BY tenant_id
ORDER BY row_count DESC
FETCH FIRST 20 ROWS ONLY;
~~~

Row-limiting syntax varies by DBMS; PostgreSQL can also use `LIMIT`. Fixtures should include hot-key tenants at comparable proportions, since per-tenant backfills or indexes often hit skew.

### 3.3. Preserving Correlation

Example status distribution over time:

~~~sql
SELECT
    DATE_TRUNC('month', created_at) AS month_bucket,
    status,
    COUNT(*) AS row_count
FROM app.orders
GROUP BY DATE_TRUNC('month', created_at), status
ORDER BY month_bucket, status;
~~~

This uses PostgreSQL syntax. When status and time correlate, preserve that relationship in fixtures. Independently randomizing columns produces unrealistic combinations and omits critical ones.

## 4. Choosing Data Tiers by Test Objective

Not every pipeline needs tens of millions of rows. Partition fixtures into tiers:

| Tier | Reference Scale | Objective | When Run |
|---|---:|---|---|
| Smoke | Dozens to hundreds of rows | Confirm basic migration executes | Every commit |
| Functional | Thousands to tens of thousands of rows | Mappings, constraints, edge cases | Pull requests |
| Representative | Production-like proportions and distributions, medium/large | Query plans, backfills, skew | Integration CI / nightly |
| Scale/performance | Millions or target operational volume | Duration, locking, I/O, replication | Pre-release or scheduled |

Numbers are illustrative. Choose scale based on DBMS, runner limits, CI time budgets, and migration risk.

### 4.1. Separating Fixtures by Purpose

Organize datasets into targeted groups:

- `baseline`: minimal valid data.
- `representative`: distribution matching production workload.
- `edge-cases`: `NULL`, duplicates, boundaries, and malformed values.
- `scale`: large dataset for performance measurement.
- `concurrency`: hot keys or shared partitions to induce contention.
- `legacy`: data formatted under prior schemas/releases.

Avoid dumping everything into a single monolithic seed file when different tests need selective datasets.

## 5. Designing an Edge-Case Matrix

Large tables accumulate far more edge cases than newly created tables. Build a matrix by datatype and domain rules.

| Category | Cases to Include |
|---|---|
| `NULL`/empty | `NULL`, empty string, whitespace |
| Integers | Min, max, negative, `0`, out-of-range |
| Decimals | Max precision/scale, rounding, overflow |
| Strings | Empty, length 1, max length, exceeding max |
| Unicode | Vietnamese diacritics, combining characters, emojis if supported |
| Temporal | Day boundaries, leap years, timezones, DST |
| Keys | Duplicates, huge keys, keys with gaps |
| Relationships | Parent-child, orphans, high fan-out per parent |
| JSON/BLOB | Empty, large payloads, deeply nested structures |
| Legacy | Deprecated codes, unknown values, legacy formats |
| State | Active, inactive, deleted, archived |
| Concurrency | Rows inserted/updated during backfill |

You do not need every case inside a single fixture. Split separate test cases so it is clear which data makes a migration pass versus fail.

## 6. `NULL`, Empty Strings, and Default Values

`NULL`, empty strings, and whitespace are not equivalent.

| Source Value | Possible Meaning | Migration Risk |
|---|---|---|
| `NULL` | Unknown / unentered | Missed by backfill |
| Empty string | Explicitly entered empty string | Mapped differently from `NULL` |
| Whitespace | Spaces/tabs only | Trimming or validation failures |
| `N/A` | Conventional placeholder | Requires explicit mapping |
| `unknown` | Legacy literal | Case-sensitivity mismatches |

When adding `NOT NULL`, fixtures must include `NULL`s to verify backfills or defaults. When normalizing strings, test empty strings and whitespace separately.

Example summary query:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN legacy_code IS NULL THEN 1 ELSE 0 END) AS null_rows,
    SUM(CASE WHEN legacy_code = '' THEN 1 ELSE 0 END) AS empty_rows,
    SUM(CASE WHEN TRIM(legacy_code) = '' THEN 1 ELSE 0 END) AS blank_rows
FROM app.customer;
~~~

Note that `TRIM` expressions and empty-string semantics vary across DBMS engines. Oracle treats empty strings in `VARCHAR2` as `NULL`; Oracle fixtures must reflect those semantics.

### 6.1. Test Defaults Separately for Inserts vs. Existing Rows

Adding a `DEFAULT` to a column does not always backfill existing rows identically across every DBMS and change type. Test separately:

- Values on existing rows post-migration.
- Values on new inserts omitting the column.
- Values on new inserts explicitly passing `NULL`.
- Application/ORM behavior.
- Whether the default expression depends on timestamps or sequences.

Do not assert `column_default` in catalogs alone.

## 7. Numeric Values and Datatype Boundaries

Type changes or numeric constraints need fixtures with boundary values:

- Minimum and maximum integers.
- Negative, zero, and positive values.
- Decimals exercising full precision and scale.
- Values with extra fractional digits.
- Values exceeding precision.
- Values prone to overflow during multiplication/division.
- `NULL` values.
- Strings storing numeric-looking text alongside non-numeric text.

For example, `decimal(12,2)` restricts total digits and fractional scale. Tests must cover valid values right at the boundary and out-of-bounds values to confirm the DBMS rejects or converts per rules.

### 7.1. Never Round Data Arbitrarily

If a migration converts decimal to integer or narrows scale, define an explicit policy:

- Round half-up, half-even, or truncate?
- Retain remainder elsewhere?
- Reject unrepresentable values?
- Impact on financial totals and reconciliation?

Fixtures should place values right below, exactly at, and right above rounding thresholds. Compare pre/post sums to catch drift.

## 8. String Lengths, Unicode, and Collations

For `VARCHAR`/`NVARCHAR`, fixtures should include:

- Empty string.
- Single character.
- String at exact max length.
- String exceeding max length by one character.
- Vietnamese diacritics.
- Non-BMP Unicode characters if supported by DBMS.
- Combining vs. precomposed characters.
- Leading/trailing whitespace.
- Mixed upper/lowercase.
- Strings containing quotes or escape characters.

Illustrative sample data:

~~~sql
INSERT INTO app.customer_test (id, display_name)
VALUES
    (1, 'An'),
    (2, 'Nguyễn Thị Ánh'),
    (3, 'Ánh'),
    (4, 'Name with trailing spaces  '),
    (5, 'Customer Unicode');
~~~

Unicode literals and string types depend on DBMS and encoding. Verify collation, normalization, and JDBC driver handling. Two visually identical strings may have distinct code point sequences; comparisons may treat them as equal or distinct depending on collation.

### 8.1. Max-Length Overflow Cases

Do not test only max-length strings. Include a dedicated test with an over-limit string to verify intended behavior: whether migration halts, truncates per rules, or widens the datatype.

Never silently truncate with `LEFT`/`SUBSTRING` unless business owners approved data loss.

## 9. Timestamps, Timezones, and Historical Data

Date/time migrations break easily when legacy data mixes timezones or storage conventions.

Fixtures should include:

- Timestamps right around midnight UTC.
- Timestamps around business-timezone day boundaries.
- Month start/end dates.
- Leap years and February 29.
- DST transitions if the DBMS/app uses DST-observing timezones.
- Timestamps with and without timezones.
- Very old dates and unexpectedly far future dates.
- `NULL` and default timestamps.
- Values with millisecond/microsecond/nanosecond precision.

### 9.1. Do Not Assume Timezone-Less Timestamps Are UTC

Timestamp storage and JDBC driver conversions depend on DBMS and datatype. Document the exact contract:

- Stored as UTC instant or local date-time?
- What is the business timezone?
- Does the app send offsets or local time?
- Does the migration convert timezones or merely alter datatype?
- Does user-facing display date shift?

Test the exact same instant across DBMS, JDBC, and application to verify zero hour-shift bugs.

### 9.2. Historical Data Span

If production spans 5 years while fixtures span 1 day, migrations may miss old partitions, stale indexes, or historical business rules that evolved over time. Generate data across release eras rather than scattering random timestamps uniformly.

## 10. Primary Keys, Foreign Keys, and Data Relationships

Representative datasets must preserve realistic parent-child relationships.

~~~text
tenant
  └── customer
        └── orders
              └── order_items
                    └── product
~~~

A fixture generating `orders` without valid parents fails immediately when foreign keys exist. Conversely, generating strictly one order per customer misses cases where a single customer owns tens of thousands of orders.

Cover:

- Parents with zero children.
- Parents with one child.
- Parents with high child fan-out.
- Children referencing valid parents.
- Legacy orphans if the source contains them and migration must handle them.
- Nullable foreign keys if permitted.
- Duplicate business keys.
- Multi-level or cyclic dependencies if present.

### 10.1. Generate Data in Dependency Order

With foreign keys enabled, create parents before children. To simulate legacy orphans, do so in a separate fixture with controlled constraints, or seed data before constraints are added matching the baseline test.

Never disable constraints globally and forget to re-enable them. Tests must verify constraint state after setup.

### 10.2. Checking for Orphans

~~~sql
SELECT c.customer_id, COUNT(*) AS orphan_rows
FROM app.orders c
LEFT JOIN app.customer p ON p.id = c.customer_id
WHERE c.customer_id IS NOT NULL
  AND p.id IS NULL
GROUP BY c.customer_id;
~~~

Expected result is empty when invariants require every order to have a valid customer. If a fixture intentionally injects orphans to test cleanup, document exact expected counts.

## 11. Duplicates and Uniqueness

Large tables can harbor duplicates from historical imports or periods before uniqueness rules existed. When adding unique constraints/indexes, fixtures need:

- Strictly unique keys.
- Exact duplicates.
- Duplicates after normalization/trim/lowercase.
- `NULL`s in unique columns.
- Case-only duplicates.
- Composite-key duplicates.
- Duplicates within one tenant versus identical values allowed across separate tenants when uniqueness is tenant-scoped.

Example:

~~~sql
SELECT tenant_id, LOWER(TRIM(email)), COUNT(*)
FROM app.customer
GROUP BY tenant_id, LOWER(TRIM(email))
HAVING COUNT(*) > 1;
~~~

If a migration creates a unique index over an expression or normalized key, duplicate checks must evaluate that exact expression. Checking raw columns alone misses normalized duplicates.

### 11.1. Never Auto-Deduplicate Shared Fixtures

Keep one test proving the migration detects duplicates and halts, and a separate test verifying an approved deduplication procedure. Separating them prevents fixtures from being pre-cleaned before negative tests run.

## 12. Invalid Legacy Data and Handling Policies

Legacy data often retains codes no longer emitted by current application code:

- Deprecated status codes.
- Malformed or unstandardized currency codes.
- Invalid email formats.
- Obsolete country codes.
- Strings with control characters.
- Dangling reference IDs.
- Numeric strings formatted with locale separators.
- Data truncated by past imports.

Migrations need an explicit policy per category:

| Policy | Behavior | When Appropriate |
|---|---|---|
| `HALT` | Stop migration on invalid values | Remediation cannot be inferred automatically |
| `MAP` | Map to canonical values | Clear business rules exist |
| `QUARANTINE` | Move records to an exception area | Human review required |
| `PRESERVE` | Retain old values in a column/archive | Reconciliation required |
| `DROP` | Discard records | Only with explicit approval and audit trail |

Never let `CASE ELSE` silently turn arbitrary unknown values into `UNKNOWN` without telemetry. When using fallback mappings, count fallback rows and store evidence.

## 13. JSON, XML, BLOB, and Large Payloads

If tables hold JSON/XML or binary columns, fixtures should cover:

- `NULL`.
- Empty document or empty object/array.
- Small payloads.
- Large payloads near size limits.
- Deeply nested structures.
- Empty arrays and large arrays.
- Missing fields, `null` fields, and populated fields.
- Unicode inside keys and values.
- Malformed JSON if legacy text columns hold unvalidated strings.
- Binary values at boundary sizes and contents.

Example JSON:

~~~json
{
  "status": "ACTIVE",
  "metadata": {
    "source": "legacy-import",
    "tags": [],
    "optionalValue": null
  },
  "items": [
    {"code": "A", "quantity": 1},
    {"code": "B", "quantity": 999999}
  ]
}
~~~

This is illustrative data. Verify real JSON/JSONB/XML types and DBMS validation behavior. If a migration extracts JSON fields into dedicated columns, fixtures need missing fields, nulls, wrong types, and over-length strings.

### 13.1. Large Payloads Shift Performance Profiles

A few giant JSON rows help boundary tests yet misrepresent table-wide size distributions. Mix sizes proportionally—mostly small payloads, a medium tier, and a small tail of very large payloads if production looks that way.

## 14. Soft Deletes, Archives, and Partitions

Many systems avoid hard deletes via `deleted_at`, `is_deleted`, or archive flags. Migrations must define scope:

- Should soft-deleted rows also be backfilled?
- Do archived rows reside in separate partitions?
- Do constraints apply to deleted rows?
- Does a unique index carry a predicate covering only active rows?
- Is there expired retention data?
- Do older partitions share the exact schema of new partitions?

Fixtures should include active, soft-deleted, archived, and expired records. Seeding only active rows causes tests to miss `WHERE` filter bugs or partial index mismatches.

### 14.1. Partitioned Tables

For tables partitioned by date, tenant, or region, inspect:

- Current and historical partitions.
- Empty partitions.
- Heavily populated partitions.
- Partition boundaries.
- Missing or schema-drifted partitions.
- Local vs. global indexes per DBMS.
- Rows landing in intended partitions.
- Whether DDL/DML propagates across all partitions per DBMS semantics.

Testing one partition does not prove the entire partitioned table behaves cleanly.

## 15. Designing Table Scale and Data Distributions

Do not pick a single `total_rows` figure alone. Define a full profile:

~~~text
Table: app.orders
Total rows: 20,000,000
Tenants: 10,000
Largest tenant share: 18%
NULL status: 2.5%
Legacy status values: A=72%, I=21%, U=5%, other=2%
Rows older than 3 years: 35%
Payload p50: 300 bytes
Payload p95: 4 KB
Payload p99: 32 KB
Maximum payload: 1 MB
Soft-deleted rows: 8%
~~~

These figures are examples. Real profiles must come from authorized sources or be confirmed by domain owners.

A scale test can downscale total rows while keeping proportions and key hot tenants. Yet certain phenomena appear only at true scale—such as B-tree depth, autovacuum, checkpoints, WAL volume, and partition counts. For high-risk migrations, test near production scale or on a dedicated benchmark environment.

### 15.1. Selecting Row Counts by Objective

- Logic tests: enough rows to cover every mapping branch.
- Index tests: enough cardinality and skew for meaningful planner statistics.
- Backfill tests: enough rows to observe batching and transaction behavior.
- Lock tests: enough concurrent workload and long queries.
- Storage tests: enough payload and index volume to estimate disk usage.
- Partition tests: enough old/new partitions and boundaries.

Never shrink scale merely to keep CI fast when the goal is evaluating performance.

## 16. Generating Reproducible Synthetic Data

Fixtures should be deterministic: the same seed and generator version must produce identical data or identical guaranteed traits.

This enables:

- Comparing results across commits.
- Reproducing bugs reliably.
- Benchmarking migration duration over time.
- Detecting regressions.
- Avoiding random data shifts across runs.

Record:

- Seed.
- Generator version.
- Distribution rules.
- Row counts.
- DBMS/version.
- Data generation order.
- Fixture version/hash.
- Per-job varying parameters.

### 16.1. Using Fixed Seeds

When using random generators, pass a fixed seed or derive values deterministically from row keys. Avoid uncontrolled randomness in SQL/Java test data builders.

If generation order can vary under parallelism, avoid relying solely on a single global random stream. Derive row values from primary keys so each row always gets identical data.

### 16.2. Separating Seed Data from Production Changesets

Test data should be loaded by dedicated test fixtures/setups, never mixed into production changelogs unless it is genuine product reference data.

Example directory layout:

~~~text
src/test/resources/
  db/
    baseline/
      release-2.4/
    fixtures/
      representative/
      edge-cases/
      scale/
    assertions/
      orders-after-migration.sql
~~~

Paths are suggestions. Fixtures must never accidentally be included in the production root changelog.

## 17. Example Generating Large Datasets with PostgreSQL

PostgreSQL offers `generate_series` to generate integer sequences. The example below populates `orders` with deterministic status, tenant, and timestamp distributions derived from ID:

~~~sql
INSERT INTO app.orders (
    id,
    tenant_id,
    legacy_status,
    created_at,
    amount
)
SELECT
    n,
    CASE
        WHEN n % 100 < 18 THEN 1
        ELSE 2 + (n % 9999)
    END,
    CASE
        WHEN n % 100 < 72 THEN 'A'
        WHEN n % 100 < 93 THEN 'I'
        WHEN n % 100 < 98 THEN 'U'
        ELSE 'X'
    END,
    TIMESTAMP '2020-01-01 00:00:00'
        + (n % 2200) * INTERVAL '1 day',
    ((n % 1000000)::numeric / 100)::numeric(12,2)
FROM generate_series(1, 1000000) AS n;
~~~

This is an illustration, not a universal distribution. Verify:

- Whether tenant 1 truly receives the expected share.
- Whether status percentages match specs.
- Whether timestamps mirror production trends or merely cyclic modulo patterns.
- Whether amounts include negative/boundary cases needing tests.
- Whether foreign keys exist.
- Whether IDs collide with baseline fixtures.

Modulo arithmetic gives deterministic repeatability, though it does not generate independent random distributions. For sharper heavy-tail modeling, use lookup distribution tables or dedicated mapping functions.

### 17.1. Create Parents Before Children

Example creating tenants:

~~~sql
INSERT INTO app.tenant (id, name)
SELECT n, 'tenant-' || n
FROM generate_series(1, 10000) AS n;
~~~

Only afterward insert `orders` referencing `tenant_id`. If hot-key tenants carry massive row counts, ensure the generator preserves those weights rather than distributing evenly.

### 17.2. Avoiding Accidental Key Collisions

Before running fixtures, reserve dedicated ID ranges for tests. Use isolated ID ranges or fresh test schemas/databases. Never pick random IDs that could collide with baseline records.

## 18. Generating Weighted Distributions

A clean way to control shape is using a profile table or mapping so each tier receives an exact row count.

Example tenant profile:

~~~text
group       tenant_count     orders_per_tenant
small       8000             100
medium      1900             10000
large       100              1000000
~~~

This scale is very large; local runs can apply a scaling factor while preserving ratios. Document the scale factor explicitly so benchmark numbers are never misread.

Store `fixture_profile` inside the test database or generator config. Never place test profile tables inside production schemas.

### 18.1. Keeping Skew Realistic

Avoid creating a single giant tenant if production has multiple hot tenants. Define several size tiers and inspect top-N distributions after seeding.

### 18.2. Preserving Time Correlations

For instance, large tenants may hold newer records than small tenants. If `tenant_id` and `created_at` are generated independently, queries filtering by tenant and time experience different cardinality and selectivity from production. Express correlation rules in the generator and verify them with assertions.

## 19. Dedicated Edge-Case Fixtures

Avoid stuffing every error condition into the representative dataset, since certain tests expect migrations to halt intentionally.

Organize datasets clearly:

| Fixture | Content | Expected Outcome |
|---|---|---|
| `valid-minimal` | Minimal valid records | Migration passes |
| `representative` | Production-like distribution | Migration passes and invariants hold |
| `boundary-values` | Min/max/length/precision/time boundaries | Boundary outcomes accurate |
| `invalid-legacy` | Invalid codes, orphans, duplicates | `HALT` or quarantine per policy |
| `nullable-mix` | `NULL`, empty strings, whitespace | Mappings accurate |
| `large-payload` | Large JSON/BLOBs | No unexpected truncation/timeouts |
| `high-skew` | Hot tenants/keys | Acceptable performance and query plans |
| `concurrent-write` | Rows mutated during backfill | Consistency preserved per design |

Separating fixtures by expected outcome lets CI distinguish tests expecting migration success from negative tests expecting controlled rejection.

## 20. Testing Migrations on Large Fixtures

A thorough test workflow:

1. Provision a test database matching production DBMS/version.
2. Build baseline schema from the source release artifact.
3. Load representative and edge-case fixtures.
4. Assert pre-migration data profile.
5. Run Liquibase `validate`.
6. Run `status` and review `update-sql`.
7. Measure duration, locks, and resource usage.
8. Run `update`.
9. Verify schema, data, and `DATABASECHANGELOG`.
10. Run application tests or domain queries.
11. Run rollback/recovery on a disposable database if appropriate.
12. Archive profile, seed, logs, and metrics.

### 20.1. Pre-Migration Checks

Record row counts, status distributions, `NULL` counts, duplicate counts, orphan counts, and data checksums/summaries where appropriate.

Example:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(status) AS non_null_status,
    COUNT(DISTINCT tenant_id) AS tenant_count,
    MIN(created_at) AS oldest_order,
    MAX(created_at) AS newest_order
FROM app.orders;
~~~

You do not need to dump raw row values. Retain aggregate summaries for comparison and privacy protection.

### 20.2. Post-Migration Checks

Run the exact same profile queries post-migration and compare against invariants:

- Did total rows shift unexpectedly?
- Are status mappings accurate?
- Are any `NULL` rows unhandled?
- Did duplicates or orphans increase?
- Does the new column have accurate datatype/nullability/default?
- Are indexes/constraints in valid states?
- Were any changesets unexpectedly marked `MARK_RAN`?

Do not demand strict equality on every aggregate when a migration intentionally alters data; define expected deltas beforehand.

## 21. Verifying Integrity via Invariants

An invariant states a condition that must always hold after migration.

Examples:

- Every order references an existing tenant.
- `status` falls strictly within allowed values.
- Total row count did not drop outside approved scope.
- `amount` fits valid precision/scale.
- Zero duplicates exist along business keys.
- `created_at` remained untouched by non-temporal migrations.
- Per-tenant monetary totals stayed intact within approved rounding rules.

Example assertions:

~~~sql
SELECT COUNT(*) AS invalid_status_rows
FROM app.orders
WHERE status IS NULL
   OR status NOT IN ('ACTIVE', 'INACTIVE', 'UNKNOWN');
~~~

~~~sql
SELECT COUNT(*) AS orphan_rows
FROM app.orders o
LEFT JOIN app.tenant t ON t.id = o.tenant_id
WHERE t.id IS NULL;
~~~

Expected results are normally `0`, though explicitly document if a fixture intentionally seeds exceptions.

### 21.1. Aggregate Reconciliation

For type-conversion or monetary backfill migrations, compare grouped sums:

~~~sql
SELECT
    tenant_id,
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount
FROM app.orders
GROUP BY tenant_id;
~~~

If data transforms intentionally, define expected total calculations upfront. Table-wide totals can hide offsetting errors across groups; reconcile by tenant, status, or time bucket.

## 22. Evaluating Migration Performance

Large datasets let you measure:

- Total `update` duration.
- Per-changeset duration.
- Rows read and written.
- Lock waits and lock hold duration.
- WAL/redo/transaction log growth.
- CPU, memory, disk I/O, and temp space.
- Replication lag.
- Application query latency.
- Table/index storage before and after.

### 22.1. Measuring Duration per Changeset

Liquibase logs show overall and per-changeset timings. For finer granularity, pipelines can capture timestamps before/after stages or inspect DBMS telemetry.

Do not inspect only total runtime if one changeset spiked while another shrank.

### 22.2. Never Treat a Single Benchmark Number as a Production SLA

Runtimes depend on CPU, storage, caches, concurrent load, DBMS tuning, statistics, networking, and replication. Developer laptop benchmarks do not represent production when infrastructure differs substantially.

Use benchmarks for relative comparisons across commits in a fixed environment; confirm major releases on an environment closely matching production specs.

## 23. Testing Indexes and Query Plans Under Realistic Distributions

An index can look effective on uniform data yet offer little help when one value covers 99% of rows. Conversely, composite indexes require column ordering aligned with query workloads.

In PostgreSQL, inspect with:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM app.orders
WHERE tenant_id = 1
  AND status = 'ACTIVE';
~~~

`EXPLAIN ANALYZE` executes the query; run only on test databases or pre-vetted safe queries. Plans depend on statistics and caches. After seeding large datasets, refresh statistics per DBMS procedures before comparing plans.

Never assume an index is effective merely because the object exists.

## 24. Concurrent Data Mutations During Migration

Production is not a static snapshot. The application continues inserting and updating rows during backfills.

Concurrency fixtures must simulate:

- New rows inserted after backfill begins.
- Rows updated concurrently.
- Two transactions updating the same key.
- Hot-key tenants causing contention.
- Batches executing alongside live application queries.
- Rows soft-deleted between steps.
- Retries re-processing an already completed batch.

The goal is proving the migration neither skips nor overwrites newer data improperly.

### 24.1. Testing Checkpoints and Batch Boundaries

For ID-range backfills, fixtures need:

- Contiguous IDs.
- IDs with wide gaps.
- IDs generated after job start.
- Deleted rows.
- An empty batch.
- A final batch smaller than batch size.
- A bad row causing a batch failure.

Never assume IDs are gapless or timestamps increase monotonically unless the system guarantees it.

## 25. Datasets for Partitions and Historical Tables

For partitioned or historical tables, fixtures should contain:

- Latest partition.
- Oldest partition still within retention.
- Empty partition.
- Heavily populated partition.
- Rows near partition boundaries.
- Rows with `NULL` timestamps if schema permits.
- Missing or uncreated partitions when testing failures.
- Differing schemas/indexes from historical upgrades.

If migrations operate only on current partitions while production retains older partitions, legacy rows get skipped. Tests must verify real DBMS DDL/DML scope.

## 26. Fixture Governance and Privacy

Production data may hold PII, financial details, or trade secrets. Never copy it into CI merely for realistic shapes.

Prioritize:

1. Deterministic synthetic data.
2. Approved, properly anonymized snapshots.
3. Controlled minimized data samples.
4. Domain-owner-verified synthetic fixtures.

Anonymization must preserve test-relevant traits while preventing re-identification. Naively replacing emails with random strings destroys length distributions, duplicates, common domains, and cross-table joins.

### 26.1. Preserving Relationships During Anonymization

When masking `customer_id` or `email`, apply consistent mapping across every related table. Randomizing tables independently breaks foreign keys and joins.

Deterministic tokenization can preserve test keys, provided mapping secrets are protected and never shared with production secrets. Never commit reversible mappings into repositories.

### 26.2. Keep Sensitive Data Out of Logs

Test logs should record aggregates, counts, and assertion verdicts. Avoid printing full rows, emails, tokens, addresses, or personal payloads. If samples are needed for debugging, store them with strict access control and retention.

## 27. Versioning and Reproducing Fixtures

Fixtures are part of the test contract. Changing a generator alters benchmark outcomes even when migrations stay unchanged.

Version-control:

- Generator source or seed scripts.
- Fixture profiles.
- Seeds and parameters.
- Baseline schema version.
- DBMS/version.
- Expected assertions.
- Fixture artifact hashes if stored separately.

When editing a fixture, document why and its impact. Never alter distributions merely to turn failing tests green without updating criteria.

### 27.1. Fixtures Must Match the Baseline

Fixtures targeting an old release must load right after building that exact source schema. Current-schema fixtures may reference columns absent from older baselines.

Maintain fixtures per source version:

~~~text
fixtures/
  release-2.4/
    customer-legacy.sql
    orders-legacy.sql
  release-2.5/
    customer-legacy.sql
    orders-legacy.sql
  current/
    representative.sql
    edge-cases.sql
~~~

This structure is illustrative. Avoid duplicating fixtures needlessly; share common data with version-specific adapters where release schemas differ.

## 28. Cleaning Up and Isolating Test Databases

Large datasets consume substantial storage and time. Design lifecycles carefully:

- Isolated database/schema per CI job.
- Never share `DATABASECHANGELOGLOCK` across jobs.
- Tag fixtures with pipeline run IDs.
- Clean up after archiving logs and metrics.
- Enforce TTLs on orphaned test databases.
- Never clean up a database actively under failure investigation.
- Never use production databases for seeding or testing rollbacks.

When using separate schemas inside one database, verify metadata tables, sequences, roles, and object names are isolated as well. Changing the default schema alone fails if two jobs share the same metadata lock.

## 29. Integrating Fixtures with Liquibase Testing

An upgrade test flow can look like:

~~~text
1. Start DBMS container at pinned version.
2. Create test database/schema.
3. Run source release changelog.
4. Load legacy fixture.
5. Run pre-migration profile assertions.
6. Run Liquibase validate and status.
7. Generate update-sql for review.
8. Run update.
9. Run post-migration schema/data assertions.
10. Run application queries or Spring Boot integration tests.
11. Collect timing/lock/DBMS metrics.
12. Archive artifacts, logs, fixture profile, and results.
13. Destroy test database once evidence is saved.
~~~

For failure-case tests, use a dedicated disposable database and verify the migration stops as expected. Never let tests intentionally corrupt shared schemas.

### 29.1. Do Not Seed Fixtures via Production Changesets Unintentionally

True production reference data can live in Liquibase changesets. However, large test datasets and invalid edge-case rows must never be included in the production root changelog.

Separating test setup from migration artifacts prevents accidentally deploying millions of synthetic or malformed rows to production.

## 30. Example Backfill Test with Representative Data

Suppose `orders` has `legacy_status` and the migration adds `status`. The dataset should contain:

- 70% `A`.
- 20% `I`.
- 5% `U`.
- 2% `NULL`.
- 2% empty/whitespace.
- 1% unrecognized values.

This is an illustrative profile. Tests must document exact policy for empty/whitespace and unknown values.

Post-migration, verify mappings:

~~~sql
SELECT legacy_status, status, COUNT(*) AS row_count
FROM app.orders
GROUP BY legacy_status, status
ORDER BY legacy_status, status;
~~~

Check un-migrated rows:

~~~sql
SELECT COUNT(*) AS missing_status
FROM app.orders
WHERE status IS NULL;
~~~

Check out-of-domain values:

~~~sql
SELECT COUNT(*) AS invalid_status
FROM app.orders
WHERE status NOT IN ('ACTIVE', 'INACTIVE', 'UNKNOWN');
~~~

Remember SQL three-valued logic: `NOT IN` does not catch `NULL` rows the way many expect. Check `NULL` separately or include `status IS NULL` explicitly.

### 30.1. Verifying Fallback Row Counts

If unrecognized values map to `UNKNOWN`, count fallback rows separately and compare against expected counts. If that count spikes, the migration may be silently swallowing anomalous data.

## 31. Common Mistakes in Fixture Design

| Symptom | Cause | Improvement |
|---|---|---|
| Fast in tests, slow in production | Fixture too small | Add representative/scale datasets |
| Index test passes yet prod queries crawl | Missing real skew/cardinality | Preserve distributions and refresh statistics |
| `NOT NULL` fails in production | Fixture lacked `NULL`s | Add `NULL`s and test backfill |
| Unique index fails | Fixture lacked duplicates | Seed duplicates on raw/normalized business keys |
| Type cast fails | No malformed legacy values | Add malformed and boundary values |
| Dates shift post-migration | Fixture used simple UTC only | Test timezones, DST, and day boundaries |
| Foreign key fails | Children seeded before parents or broken links | Build dependency graph and consistent fixtures |
| Backfill skips rows | Assumed contiguous ID ranges | Add gaps, late inserts, and deleted rows |
| Performance non-reproducible | Shifting random seeds | Use deterministic seeds and versioned generators |
| Benchmarks fluctuate wildly | Cache, stats, and hardware variance | Pin environment and average across runs |
| Tests expose personal data | Uncontrolled production dumps | Use synthetic data or proper anonymization |
| Test fixture deploys to production | Test seeds inside root changelog | Separate test resources from deployable changelogs |
| CI runs out of disk | Scale fixtures lack cleanup | Enforce job/DB isolation and TTLs |
| Tests check row counts only | Missed corrupted mappings with equal totals | Assert invariants by group and key |
| Anonymization destroys skew | Independent random replacement | Tokenize deterministically preserving distribution |
| Old partitions untested | Seeded latest partition only | Add historical/boundary partitions |
| Passes on H2, fails on target DBMS | Dialect/locking/transaction differences | Test real DBMS/version |
| Unknown values mapped silently | `CASE ELSE` lacks assertions | Count fallback rows and define explicit policy |

## 32. Checklist for Generating Large-Table Representative Datasets

- [ ] Test objective identified: logic, upgrade, performance, locking, or concurrency.
- [ ] Total rows and table/index storage profiled.
- [ ] Cardinality and `NULL` rates measured.
- [ ] Skew and top hot keys/tenants identified.
- [ ] Correlations across status, time, and tenant inspected.
- [ ] Min/median/p95/p99/max captured for wide/variable-length columns.
- [ ] Old, new, and representative temporal distributions included.
- [ ] `NULL`, empty, whitespace, and default cases included.
- [ ] Min/max, overflow, precision, and scale boundaries included.
- [ ] Unicode, collations, and near/over max-length strings included.
- [ ] Timezones, DST, leap days, and timestamp boundaries covered where relevant.
- [ ] Raw and normalized business-key duplicates included.
- [ ] Parent-child, orphan, and high fan-out relationships covered.
- [ ] Soft-deletes, archives, and old/new partitions included where relevant.
- [ ] Small, large, and boundary-structured JSON/XML/BLOBs included.
- [ ] Valid, unknown, and malformed legacy codes included.
- [ ] Generator deterministic with fixed seeds/versions.
- [ ] Fixtures contain zero unapproved sensitive data.
- [ ] Synthetic data preserves target referential integrity.
- [ ] Pre- and post-migration profile assertions implemented.
- [ ] Invariants verify mapping accuracy and data preservation.
- [ ] Scale tests match target table dimensions appropriately.
- [ ] Concurrent write/batch boundaries tested for online migrations.
- [ ] Tests use matching DBMS/version and driver.
- [ ] Fixtures isolated from production root changelog.
- [ ] Test databases isolated with controlled cleanup.
- [ ] Fixture version, seed, DBMS version, metrics, and results archived.
- [ ] Never rely on a single aggregate to declare data valid.

## 33. Self-Check Questions

**1. Why are 1,000 valid rows insufficient to test a migration on a 100-million-row table?**

Because they do not reflect scan/update durations, locking, WAL/redo volume, I/O, index behavior, skew, or data distributions at large scale.

**2. How do cardinality and skew differ?**

Cardinality is the count of distinct values; skew describes unevenness in how rows distribute across those values.

**3. Why must correlation between tenant and timestamp be preserved?**

Because query selectivity, data layout, and workload can depend jointly on both columns; generating them independently distorts query plans and performance.

**4. Should `NULL`, empty strings, and whitespace be lumped together?**

Not by default. They carry distinct semantics and can behave differently across SQL, DBMS engines, and applications.

**5. What are the benefits of deterministic synthetic data?**

Using the same seed and generator lets teams reproduce bugs, compare benchmarks, and detect regressions.

**6. Why test duplicates after normalization?**

Unique indexes or constraints may apply to `LOWER`/`TRIM` expressions, turning values with differing raw text into duplicates.

**7. Should production data be used in CI?**

Only when explicitly approved, protected, and properly anonymized. Prefer synthetic data with representative distributions.

**8. Why include fixtures for older partitions?**

Migrations may skip older partitions or encounter differing schemas/indexes due to historical upgrades.

**9. Why is comparing `COUNT(*)` alone insufficient?**

Row counts can remain identical while mappings fail, values swap, or one group loses rows while another duplicates them.

**10. Should test fixtures be included in production changelogs?**

No, unless they are genuine product reference data. Test seeds and edge cases must stay separate from deployable artifacts.

**11. When are scale/performance tests required?**

Whenever a migration scans/backfills large tables, creates indexes/constraints, changes datatypes, holds locks, or risks impacting replication and query latency.

**12. What evidence should be saved to reproduce tests?**

DBMS/version, baseline schema, fixture profile, seed, generator version, Liquibase artifact, metrics, and assertion results.

**Conclusion:** A strong Liquibase test dataset captures the traits that decide migration outcomes: scale, cardinality, skew, correlations, relationships, historical artifacts, and boundary values. Profile before generating, separate smoke/functional/representative/scale fixtures, use deterministic seeds, preserve referential integrity, and test `NULL`s, duplicates, datatypes, Unicode, temporal boundaries, and large payloads. Post-migration, verify grouped invariants, schemas, history, and performance rather than comparing raw row counts alone. When fixtures are versioned, isolated from production changelogs, and reproducible, teams catch large-table defects early and gather trustworthy evidence before releasing.
