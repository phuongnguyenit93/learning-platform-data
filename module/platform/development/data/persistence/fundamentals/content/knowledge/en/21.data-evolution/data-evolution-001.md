# Why Schemas and Storage Formats Must Change Over Time

Persistent data usually outlives the Java application version that created it. A system that initially only sold goods in Vietnamese Dong may later need multiple currencies. A table storing addresses in a single text string may no longer suffice when filtering by country and postal code is required. A JSON event stored months ago may be replayed to a new consumer. Indexes, constraints, compression schemes, and encryption requirements must also change along with data volume, query behavior, and security regulations.

**Data evolution** is the controlled modification of data models, constraints, and representations across multiple system versions while preserving business invariants and the ability to read/write historical data.

In this lesson:

- **Schema** specifies tables, columns, data types, keys, constraints, relationships, and structures on which queries depend.
- **Storage/serialization format** defines how data is encoded or packaged, such as JSON, Protobuf, Avro, binary files, event payloads, cache records, and DBMS-managed storage structures.
- **Data contract** describes the meaning, units of measurement, required fields, ownership, consistency guarantees, and compatibility requirements between components.

This lesson belongs to the **Data Evolution** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners connect persistence design for Java with relational models, queries and indexes, transactions, isolation, security, backup, performance optimization, and data lifecycle.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the business, technical, and operational reasons that require schemas and formats to change.
2. Distinguish between **structural**, **semantic**, **data type**, **serialization**, and **physical storage** changes.
3. Analyze compatibility between old code, new code, old data, and new data.
4. Plan **expand → deploy compatible readers/writers → backfill → verify → contract**.
5. Write rerunnable batch migrations that do not overwrite new data and include checkpoints.
6. Design versioned transformations for events/caches/search indexes without breaking replay capability.
7. Identify the impact of DDL on locks, transactions, indexes, rollback, and backups.
8. Test, monitor, and operate a data change safely under real load.

## 2. Application Code Is Short-Lived; Data Has a Long Lifecycle

A Java release can be upgraded in a single deployment, but:

- Rows in the database may have been created years ago.
- Backups and transaction logs may retain data in the old structure.
- Some replicas, workers, or mobile clients may still use the previous version.
- Event queues, caches, search indexes, and reports may contain old copies or payloads.
- Historical data may have been valid once, yet no longer conforms to new rules.

~~~text
Time ----------------------------------------------------------------->

Application: v1 --------- v2 --------- v3 --------- v4
Data:        |v1 records|v1 + v2 records| v1 data may still remain |
Consumer:    c1 -------- c1 + c2 ---------- c2
Event log:   E(v1), E(v1), E(v2), E(v3) ... may be replayed
Backup:      snapshot s1        snapshot s2
~~~

This gives rise to three requirements:

1. **New code must understand old data:** it cannot assume every row has already been written under the new schema.
2. **Old and new code can coexist:** rolling deployments and rollbacks cannot immediately break old SQL statements.
3. **New data must fit the recovery path:** if old code does not understand new records, rolling back code can cause business logic errors even without SQL errors.

A migration marked as executed in Flyway/Liquibase **does not prove** every row has been backfilled; schema state and data state are two separate things that must be verified independently.

## 3. Why Do Systems Need to Change Schemas?

### 3.1. Business Evolution

For example, initially the orders table only stored the total amount:

~~~sql
CREATE TABLE orders (
    id           BIGINT PRIMARY KEY,
    total_amount NUMERIC(18, 2) NOT NULL CHECK (total_amount >= 0),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

When all orders were in VND, the application could implicitly assume `total_amount = 250000` meant 250,000 VND. When supporting USD, EUR, and other currencies, the value `250000` alone no longer has sufficient meaning; `currency` must be added and conversion, rounding, and invoicing rules must be reviewed.

Other examples:

- From a single customer address to multiple shipping addresses.
- From a single payment to multiple payment and refund transactions.
- From a simple status to an audited status history.
- From a single-tenant application to multi-tenant with isolated access rights.
- From a single language to multilingual content.

**Schema changes are usually only part of a business change.** If historical orders already exist, the meaning of each old field must be determined before converting.

### 3.2. Data Grows in Size and Queries Change Shape

A table with a few thousand rows may run fine without indexes. When there are hundreds of millions of rows:

- `SELECT` statements that scan the table become expensive.
- Indexes tailored to actual filter predicates and `ORDER BY` clauses are needed.
- Partitioning by time, tenant, or an appropriate key may be needed.
- Old data may need to be stored in a cheaper tier, with new query and recovery rules.
- Heavy reporting may require summary tables, materialized views, or an analytical warehouse.

This is an evolution of **access or storage structures**, which may not change the public API. However, a new index also incurs write and memory costs; partitioning does not automatically solve all slow queries. You must measure `EXPLAIN`, real load, and operational costs before changing.

### 3.3. Need for Stronger Data Protection

A system may discover that columns currently permit invalid states:

- Missing `UNIQUE`, resulting in customers with duplicate codes.
- Missing `FOREIGN KEY`, resulting in orphaned child rows.
- `NULL` was previously allowed, but the business now requires a value.
- An `INTEGER` type is approaching its limit.
- A timestamp column lacks a clear time zone.
- Concurrent changes are overwritten due to missing versioning/locking.

Strengthening database constraints helps protect even write paths that do not go through Java. However, if existing data already violates the constraints, you must first **detect and clean the data**; adding the constraint directly often fails or causes disruption.

### 3.4. Security Compliance and Data Lifecycle

Initially a field might be stored in plain text; later it must be encrypted, tokenized, access-restricted, or deleted according to retention periods. This change touches many places:

- Main tables, read replicas, materialized views.
- Logs and events containing snapshots.
- Backups and export files.
- Search indexes and caches.
- Encryption key rotation procedures.

Changing from `identity_number TEXT` to an encrypted value is not just `ALTER COLUMN`. You need to preserve the ability to read old data, convert data in batches, check access permissions, and avoid logging plaintext.

### 3.5. Fixing Initial Design Models

An application might store addresses as JSON:

~~~sql
CREATE TABLE customer_profiles (
    customer_id BIGINT PRIMARY KEY,
    details     JSONB NOT NULL
);
~~~

If later you need a one-to-many relationship, postal code validation, or searching by city, you can create a table:

~~~sql
CREATE TABLE customer_addresses (
    id           BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    city         TEXT NOT NULL,
    postal_code  TEXT,
    address_type TEXT NOT NULL
);
~~~

However, historical JSON data might lack `city`, contain multiple addresses, or use non-standard formatting. The conversion requires business logic and an exception queue; you cannot simply copy the entire JSON into new columns.

## 4. Distinguishing Structure, Format, and Semantics

| Layer | Example Change | What Must Stay Correct |
|---|---|---|
| **Logical schema** | Adding columns, splitting tables, adding FK | Query contracts and invariants |
| **Data semantics** | `amount` from default VND to multi-currency | Units, interpretation of old data |
| **Data type** | `INTEGER` → `BIGINT`; `DOUBLE` → `NUMERIC` | Value range, precision, overflow |
| **Serialization** | JSON v1 → v2, Protobuf adding fields | Ability to read historical data/events |
| **Access mechanism** | Indexes, partitions, materialized views | Performance, locks, write overhead |
| **DBMS physical layer** | Compression, page layout, file format after upgrade | Backup/restore/upgrade capability |
| **Encryption** | Changing keys, algorithms, or ciphertext storage | Decrypting old values, security |
| **Derived data** | Search document/cache DTO with new fields | Synchronization and projection rebuilds |

### 4.1. Changing Semantics Without Changing Schema Is Still Dangerous

Suppose an `amount BIGINT` column previously stored **minor units**, but the new release begins treating the same integer as **major currency units**. The database still accepts valid values, SQL does not error, yet business calculations are wrong by a factor of 100 or 1000.

**Schema validation cannot catch semantic changes.** Units of measure, rounding rules, versioning, migrations, and data reconciliation checks must be explicitly documented.

### 4.2. DBMS Format Differs from Application-Owned Formats

PostgreSQL or another DBMS manages page storage, WAL, and physical indexes. Applications usually do not directly write individual data pages. When upgrading the engine, vendor-supported procedures must be followed: compatibility of files, replication, backups, extensions, and tooling.

Conversely, JSON/Avro/Protobuf are formats managed by applications and integration systems. **SQL schema migration** and **engine physical format upgrades** are two different processes, even though both affect persistent data.

## 5. Compatibility Between Old and New Code

Before deploying, examine the matrix:

| Reader | Writer / Data | Test Question |
|---|---|---|
| v1 | v1 | Do old features still work correctly? |
| v2 | v1 | Does the new reader understand historical rows? |
| v1 | v2 | Does the old reader understand new values during a rolling deploy? |
| v2 | v2 | Do new features work correctly with the new schema? |

Adding a nullable column is usually easier to deploy than dropping a column still in use. However, **even adding a JSON field does not automatically guarantee compatibility** if old consumers reject unknown fields.

Breaking changes include:

- Dropping or renaming a column that old instances still query.
- Tightening to `NOT NULL` while old writers still omit the field.
- Narrowing numeric types and losing old data.
- Changing value semantics even though the column name stays the same.
- Renaming a required event field.
- Changing enum ordinals, causing stored numbers to change meaning.
- Changing primary keys while caches, URLs, events, and child tables still reference the old key.

Instead of simply saying "backward compatible", explicitly state **which reader version reads data from which writer version**. The terms backward/forward compatibility can vary in phrasing across technologies and producer/consumer roles.

## 6. Case Study: Adding Currency to a VND-Only System

Suppose the `orders` table currently has `total_amount NUMERIC(18,2)`; all historical rows and v1 writers **have been verified** to only create VND orders. The new requirement is to support multiple currencies.

### 6.1. Mistake: Changing Schema and Enabling the Feature Immediately

~~~text
App v1: reads total_amount, always assumes VND
App v2: reads total_amount + currency
DB does not have currency yet -> v2 fails

Or:
App v2 creates USD while v1 is still running.
App v1 reads the USD order and interprets it as VND -> business error.
~~~

Even when SQL does not error, the system has violated its data contract. A **gated rollout** is needed: structure and code can be upgraded first, while the behavior that generates new data is only enabled once consumers/readers are ready.

### 6.2. EXPAND: Adding a Column While Preserving Compatibility

PostgreSQL:

~~~sql
ALTER TABLE orders
ADD COLUMN currency VARCHAR(3);
~~~

Old code can continue reading the columns it already knows. New code must accept `currency IS NULL` on old rows.

If all old writers are verified to only create VND orders, a default can be set so that INSERT statements omitting `currency` during the transition phase still carry the right meaning:

~~~sql
ALTER TABLE orders
ALTER COLUMN currency SET DEFAULT 'VND';
~~~

**Note:** `SET DEFAULT` does not automatically backfill existing rows that are still null. Do not apply a VND default if any legacy write path could create orders in another currency.

DDL on large tables can still wait on locks held by other transactions; "adding a column" does not mean zero lock planning is needed. Measure based on the DBMS, version, and active workload.

### 6.3. New Reader with a Verified Fallback

~~~java
import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;

public record MonetaryAmount(BigDecimal amount, String currency) {}

public MonetaryAmount toMoney(ResultSet rows) throws SQLException {
    String currency = rows.getString("currency");

    if (currency == null) {
        // Only safe if historical orders are verified to actually be VND.
        currency = "VND";
    }

    return new MonetaryAmount(
        rows.getBigDecimal("total_amount"),
        currency
    );
}
~~~

This is an example of mapping logic; `toMoney` needs to be placed in an appropriate Java class. For money, use `BigDecimal` rather than casting through `double` when exact decimal representation is required. Supported currencies, precision, rounding, and monetary calculation rules must be designed in the business layer.

While v1 readers that default to VND still exist, **do not allow writing USD orders**. A fallback does not replace controlling writer behavior.

### 6.4. BACKFILL: Converting Historical Data in Batches

When all old orders are known to be VND:

~~~sql
-- PostgreSQL: run multiple passes, each pass in a short transaction.
WITH chunk AS (
    SELECT id
    FROM orders
    WHERE currency IS NULL
    ORDER BY id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
UPDATE orders AS o
SET currency = 'VND'
FROM chunk
WHERE o.id = chunk.id
RETURNING o.id;
~~~

This statement only updates rows that are still `NULL` at the time the lock is acquired. Key operational points:

1. Run bounded batches; do not default to one transaction for millions of rows.
2. Only modify rows needing conversion, avoiding overwriting a currency already populated by a new writer.
3. Monitor remaining missing rows, lock wait, WAL/redo, replication lag, and SQL latency.
4. Pause, retry, or adjust batch size when the database shows signs of overload.
5. Ensure new writers no longer create unintended null rows; otherwise the backfill will never finish.
6. Re-scan rows skipped by `SKIP LOCKED` or created during execution.

If historical data contains records whose **currency cannot be determined**, do not blindly fill VND just to reach 0 null rows. This is an exception requiring reconciliation and a business decision.

### 6.5. VERIFY and CONTRACT

After backfill, check:

~~~sql
SELECT COUNT(*) AS missing_currency
FROM orders
WHERE currency IS NULL;

SELECT currency, COUNT(*) AS row_count
FROM orders
GROUP BY currency
ORDER BY row_count DESC;
~~~

Once all writers are verified to write valid values, constraints can be added to the schema:

~~~sql
ALTER TABLE orders
ADD CONSTRAINT orders_currency_format
CHECK (currency ~ '^[A-Z]{3}$') NOT VALID;

ALTER TABLE orders
VALIDATE CONSTRAINT orders_currency_format;
~~~

In PostgreSQL, `CHECK` with the expression above does not reject `NULL`, because a check expression evaluating to UNKNOWN is accepted. To truly require `currency`:

~~~sql
ALTER TABLE orders
ALTER COLUMN currency SET NOT NULL;
~~~

The `SET NOT NULL` step has its own lock/data-check requirements; on large tables it must be evaluated beforehand. `NOT VALID` is a PostgreSQL technique used for certain constraints; it does not mean it skips checking all new rows after creation. Only add constraints when readers/writers and historical data are ready.

Only when no v1 instance or consumer still interprets `total_amount` as VND by default should the multi-currency feature be enabled. Removing the old fallback/default later is a separate decision based on API contracts and historical data.

### 6.6. Rollback Can Become Dangerous After Feature Activation

If v2 has written USD orders, reverting to v1 that defaults all orders to VND will corrupt data interpretations even though the `total_amount` column still exists. Therefore:

- Keep a feature flag during the period when rolling back to v1 is still possible.
- After enabling the feature, prepare a **roll-forward** path to fix v2.
- Or only roll back to an old version that has been patched to handle new currencies properly.
- Do not use `DROP COLUMN currency` as a way to "go back" once foreign-currency data already exists.

This is the difference between **code rollback** and **data semantics rollback**.

## 7. Expand → Migrate → Contract for Other Changes

~~~mermaid
flowchart LR
    A["Old schema"] --> B["Expand: add compatible structure"]
    B --> C["New reader/writer supports both forms"]
    C --> D["Backfill or forward sync"]
    D --> E["Verify invariants and stop old writers"]
    E --> F["Contract: remove old format/field"]
~~~

Changing from `customers.full_name` to `display_name` is an example:

1. Add a nullable `display_name` column.
2. New readers prefer the new column and fall back to the old column.
3. Establish **one authoritative synchronization mechanism** while old and new writers coexist; a single write service or a controlled trigger can be used.
4. Backfill without overwriting new changes.
5. Verify the two fields are semantically equivalent and no old consumers remain.
6. Only then drop `full_name`.

A direct `ALTER TABLE ... RENAME COLUMN` can break old code immediately during a rolling deploy. If dual-writing both columns in multiple places without conflict resolution rules, concurrent updates can cause the two copies to diverge.

### 7.1. Moving an Address String to a Relational Table

Moving `orders.shipping_address_text` to a separate address table is even more complex than renaming a column:

- Old strings may lack country or postal code, or use many formats.
- An order may need multiple address types.
- Identity, foreign keys, uniqueness, and authoritative source must be defined.
- Backfill must detect rows that cannot be reliably parsed.
- If old code continues writing strings, new data must be synchronized or re-read appropriately.

Do not invent cities or postal codes from historical strings just to satisfy a new constraint. Accepting a controlled transitional state is usually better than "normalizing" data incorrectly.

## 8. Backfill Is a Contended Write Operation

A backfill running on a production database is a **writer**: it faces deadlock, lock wait, concurrent modification, and connection loss risks just like the application.

### 8.1. Overwrite Bug from Stale Snapshots

~~~text
T1 (backfill): reads row 42 in old state
T2 (API):      updates row 42 with new value
T1 (backfill): writes converted data from stale snapshot

Risk: T1 overwrites T2's change if there is no guard condition.
~~~

Prevention approaches depending on rules:

- Only update when target column is still null: `WHERE target IS NULL`.
- Check version: `WHERE version = :observedVersion`.
- Compute from source column **directly inside the SQL UPDATE** on the locked row when appropriate.
- Use short transactions and explicit locks for data that must be updated.
- Require new writers to update transitional formats properly.

There is no single universal query that solves every race: what matters is stating the **migration invariant** and verifying it against concurrent execution schedules.

### 8.2. Idempotent Batching

Example of migrating to a new table:

~~~sql
CREATE TABLE order_addresses_new (
    order_id BIGINT PRIMARY KEY,
    address_text TEXT NOT NULL
);
~~~

An insert pass by key range:

~~~sql
INSERT INTO order_addresses_new (order_id, address_text)
SELECT id, shipping_address_text
FROM orders
WHERE id >= :start_id
  AND id < :end_id
  AND shipping_address_text IS NOT NULL
ON CONFLICT (order_id) DO NOTHING;
~~~

Parameters `:start_id` and `:end_id` use the notation of libraries supporting named parameters; plain JDBC `PreparedStatement` must replace them with `?` and bind in order. `ON CONFLICT DO NOTHING` prevents duplicates on rerun, but **does not sync new changes to already-inserted rows**. Catch-up requires a separate mechanism.

### 8.3. Checkpoints Must Match Committed Work

If a job records "reached ID 5000" before committing the batch containing IDs 4900–5000, a crash can skip unconverted rows. Checkpoints must be saved **after batch commit** or designed atomically with the write unit.

Also consider:

- New IDs created during the scan.
- Lower IDs inserted late or updated during backfill.
- Rows skipped due to `SKIP LOCKED`.
- Data that cannot be converted because it is invalid.
- Non-idempotent transforms requiring an operation ID/ledger.

Do not rely on unstable `OFFSET` pagination on frequently changing tables to guarantee zero missed rows. Keyset batching, snapshot + CDC, or catch-up scans must be chosen based on the actual data model.

### 8.4. Trade-Off Between One Large Transaction and Multiple Batches

One large transaction can revert all changes on failure, but can hold locks long, generate large WAL, increase rollback time, and exhaust the connection pool. Splitting into multiple batches controls resource usage but **is no longer atomic across the entire dataset**.

Therefore, during partial backfill, read/write code must understand both data forms. Do not enforce `NOT NULL` or remove old read paths before backfill completes and is verified.

## 9. Changing Data Types Must Preserve Semantics and Precision

Changing data types can be very easy in Java code yet difficult for historical data. Distinguish **widening a value range** from **changing interpretation**.

### 9.1. `INTEGER` to `BIGINT`

When IDs or counters approach the `INTEGER` limit, migrating to `BIGINT` may be needed. However, impact extends beyond a single column:

- Java `int/Integer` fields must be reviewed to use `long/Long`.
- Foreign keys on related tables and ID-generating sequences must be compatible.
- REST APIs, events, cache keys, and export tools may be using smaller numeric types.
- JavaScript consumers have precision limits for integers under the `Number` representation.
- DDL may rewrite/reindex data and acquire locks in DBMS-specific ways.

Changing only `orders.id` to `BIGINT` while repositories still cast to `int` does not solve overflow at the application layer.

### 9.2. `FLOAT/DOUBLE` to `NUMERIC/DECIMAL`

A monetary system may need to move from binary floating-point numbers to decimal representation. In Java:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("123.45");
BigDecimal tax = amount.multiply(new BigDecimal("0.10"))
                       .setScale(2, RoundingMode.HALF_UP);
~~~

The `HALF_UP` example only illustrates one rounding rule; real financial/tax domains must explicitly define currency, precision, scale, and rounding.

During migration, you must:

1. Check whether old data contains errors from `double` arithmetic.
2. Specify how to convert to `NUMERIC(p,s)`, avoiding arbitrary rounding.
3. Compare totals and line items in consistent currency units.
4. Protect settled or invoiced data from unauthorized mutation.
5. Test boundary values, negative numbers, overflow, and numbers with many decimal digits.

A successful `CAST` does not prove the new value preserves accounting semantics.

### 9.3. Timestamps and Time Zones

If legacy data stores `TIMESTAMP WITHOUT TIME ZONE`, a value `2026-03-01 09:00:00` may represent local time without zone metadata. When migrating to a type representing an absolute instant:

- You must know which time zone the old values belong to.
- If the system operated across regions, the origin of data creation may need to be considered.
- DST rules can make a local time nonexistent or occur twice.
- Java `LocalDate`, `LocalDateTime`, `Instant`, and `OffsetDateTime` have different semantics.
- The API and DB session may use different default time zones.

Do not blindly attach UTC to all historical timestamps without evidence; such a migration can shift transaction history by hours.

### 9.4. Unicode and Collations

Changing encoding, collation, or Unicode normalization can affect:

- Comparing accented names.
- Locale-specific text sorting.
- Unique indexes on emails/names/text keys.
- Building search keys and full-text indexes.
- Export/import compatibility.

A collation change can cause two previously distinct values to become equivalent under a new rule. Duplicates must be audited and indexes/constraints tested before large-scale rollout.

## 10. JSON, Avro, Protobuf, and Persistent Events Need a Versioning Strategy

Relational tables are not the only things that evolve. A Java application may write millions of JSON events to a broker or outbox; old events are retained for audit, replay, cache rebuilding, and projections.

### 10.1. V1/V2 Event Example

V1 supports only one currency unit:

~~~json
{
  "eventId": "evt-1001",
  "type": "OrderCreated",
  "schemaVersion": 1,
  "orderId": 42,
  "totalCents": 120000
}
~~~

V2 supports multiple currencies:

~~~json
{
  "eventId": "evt-1002",
  "type": "OrderCreated",
  "schemaVersion": 2,
  "orderId": 43,
  "totalMinorUnits": 120000,
  "currency": "VND"
}
~~~

Moving from `totalCents` to `totalMinorUnits` is not just renaming a field. The new name must come with a definition of **minor unit** and interpretation per currency, because each currency has different decimal digits/handling rules.

If a v1 consumer only reads `totalCents` and a v2 producer stops emitting that field, the consumer may fail or silently use an incorrect default. Both events above are valid JSON, yet not necessarily compatible in their **read contract**.

### 10.2. Types of Changes to Consider

| Change | Compatibility Risk |
|---|---|
| Add optional JSON field | Strict consumers may reject unknown fields |
| Remove required field | Old readers may crash or use incorrect defaults |
| Rename field | Consumers need aliases, adapters, or version bump |
| String → number | Parsers, validators, precision, and casting may differ |
| Add enum value | Old consumers must handle unknown values intentionally |
| Change Protobuf field number | Old binary payloads may be misinterpreted |
| Add Avro field | Must check reader/writer schemas and corresponding defaults |
| Change compression or encryption codec | Readers need matching codec/key versions |
| Change meaning while keeping type | Schema validators may not detect it |

**Protobuf:** field numbers/tags are part of the binary contract. Do not reuse an old tag for a new field with a different meaning; when removing fields, apply `reserved` rules per the technology.

**Avro:** readability depends on matching writer schema and reader schema, aliases, defaults, and schema resolution rules. A change should only be considered compatible after checking the producer–consumer directions that must be supported.

**JSON:** the format itself does not force consumers to ignore unknown fields. Java deserialization libraries can be configured as strict or lenient, so you must test against real configurations.

### 10.3. Version Is a Contract, Not Just Metadata

Some systems use a `schemaVersion` field and explicit conversion functions:

~~~java
public sealed interface OrderCreatedEvent
        permits OrderCreatedV1, OrderCreatedV2 {}

public record OrderCreatedV1(long orderId, long totalCents)
        implements OrderCreatedEvent {}

public record OrderCreatedV2(
        long orderId, long totalMinorUnits, String currency)
        implements OrderCreatedEvent {}
~~~

This example illustrates managing multiple versions in Java; actual execution requires serializers and conversion logic. Versions can be normalized into **one internal model** for consumers, while preserving historical semantics.

If a record lacks currency and the system cannot prove what the old unit was, the adapter must not guess an arbitrary currency.

### 10.4. Replay Forces New Code to Understand Old Formats

A new consumer may be asked to replay events stored months ago. Therefore, retain:

- Schemas/codecs sufficient to read versions still within the replay window.
- Semantic transformation rules between old versions and the new model.
- Means to decrypt data encrypted with old key versions within security policy limits.
- Tests for old events containing rare data or missing fields.
- Retention policies and handling of sensitive information in event logs.

A schema registry or compatibility check in CI catches many structural errors, but **cannot replace semantic testing**. Keeping an integer type while switching from minor units to major units can still produce wrong monetary amounts.

## 11. Caches, Projections, and Search Indexes Also Need to Evolve

A change in a source table can ripple across many places:

~~~text
orders in PostgreSQL
    |
    +-- REST/GraphQL DTO
    +-- outbox events / message broker
    +-- Redis cache
    +-- search documents
    +-- reporting projections
    +-- export / backups
~~~

If `currency` is added to `orders` but revenue summary reports are forgotten, a `SUM(total_amount)` across different currencies can produce meaningless numbers. Caches still storing old objects may fail to deserialize with new classes. Search indexes still using old mappings may reject new fields.

### 11.1. Evolving Read Models

A safe deployment pattern for projections or search indexes:

1. Create a new index/projection under the new schema.
2. Backfill from the authoritative source.
3. Catch up on changes occurring during backfill via outbox, CDC, or an equivalent controlled mechanism.
4. Verify IDs, counts, source versions, checksums, or sample contents.
5. Switch read paths/aliases to the new projection.
6. Monitor lag, mapping errors, and rare data edge cases.
7. Clean up the old projection only after no dependencies remain.

If a rebuild reads an old snapshot without a catch-up step, recent changes can be **lost in the newly built index**, even though the source database is accurate. If events arrive out of order, consumer version checks/idempotency are needed to prevent old updates from overwriting newer documents.

### 11.2. Deleted Data and Tombstones

A delete event may arrive before a redelivered old update event. If a projection deleted the document without keeping a deletion version marker, the old update can "resurrect" the document.

Solutions can use tombstones/versions, retention, and atomic version-checked updates from the source. Purging tombstones too early while still allowing old event replays can break anti-resurrection guarantees.

For personal data, retention of tombstones/outbox/logs must balance deletion requirements and security; do not retain sensitive payloads indefinitely merely to ease rebuilds.

### 11.3. Caches and Serialized Java Objects

If Redis caches hold objects serialized with old class/field names, new code may fail to read them. One strategy is namespacing new keys by version and letting old caches expire, while accounting for **cache stampede** when many replicas reload from the DB simultaneously.

TTL does not guarantee immediate compatibility right after deploy. During the window when old entries remain, new code must know how to handle them or selectively ignore/evict old caches in a throttled manner.

## 12. Schema Migration Tools in the Java Ecosystem

**Flyway** and **Liquibase** are popular tools for managing ordered migrations, storing execution history, and coordinating deployments. They solve **controlled migration execution**, not automatically determining which migration is safe for the business.

A typical change sequence:

~~~text
Pull request:
  EXPAND migration + schema/DDL review
  update entity/repository/DTO
  historical data tests and coexisting reader/writer tests
  backfill, metrics, rollback/roll-forward design

Deploy:
  run EXPAND before new code requiring new columns
  deploy code capable of reading old data
  deploy new writers while preserving old version contracts
  backfill + verify
  enable new feature when conditions are met
  CONTRACT after all old consumers have left
~~~

### 12.1. Do Not Rely on ORM Auto-Update for Production Migrations

Hibernate/JPA can generate or validate schemas, but automatically altering production schemas has limitations:

- Does not understand business-meaningful data transformations.
- Does not guarantee safe handling of anomalous historical data.
- May run DDL at bad times when multiple instances start up.
- Does not decide batch sizes, locks, or execution timing.
- Does not coordinate with non-DB consumers.

Prefer reviewed, versioned migrations with application mapping validation; schema auto-generation is better suited for tests or controlled environments.

### 12.2. DDL Can Lock and Not All Commands Run in Transactions

In PostgreSQL, adding a large index sometimes requires:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON orders (created_at);
~~~

The `CONCURRENTLY` option reduces certain forms of blocking compared to regular index creation, but has its own I/O and duration costs; notably, **it cannot run inside an explicit transaction block**. Migration tools must be configured appropriately for this step.

Also keep in mind:

- An `ALTER TABLE` may require locks even if it only changes metadata.
- Some data type changes may rewrite the table.
- A unique index can fail if duplicate data already exists.
- A DDL step can cause replica lag or consume substantial logs.
- Lock syntax and policies differ across PostgreSQL, MySQL/InnoDB, SQL Server, and Oracle.

Do not copy a DDL runbook verbatim across DBMSs without evaluating the engine/version.

### 12.3. Questions to Prepare Before Migration

- Does the command require a table rewrite or index rebuild?
- What is the lock mode? Could it wait behind long-running transactions?
- Can appropriate `lock_timeout` and `statement_timeout` be set to avoid stalling workloads?
- Must the DDL run outside a transaction?
- If it fails mid-way, can the migration retry and what is the intermediate state?
- During failover or replica lag, what is the impact on the application?
- Is there a rollback/roll-forward or recovery runbook if data corruption is detected?

A migration that "runs fast locally" is insufficient evidence for production with different scale and load.

## 13. Transaction Boundaries, Isolation, and Concurrent Writers

A migration can alter the state of many rows currently being updated by the API. Transaction boundaries and write conditions must be designed to avoid lost updates.

### 13.1. One Large Transaction or Many Small Transactions?

One large transaction offers atomicity across the whole set, but can hold locks long, bloat WAL/redo, consume memory, and slow down rollbacks. Multiple small batches commit faster operationally, but if a later batch fails, earlier batches have already committed.

**Consequence:** the application must tolerate a phase where data is partially converted. Readers with fallbacks and writers maintaining old/new contracts are part of migration design, not arbitrary temporary hacks.

### 13.2. Isolation Does Not Replace Migration Invariants

A backfill transaction can commit validly yet still overwrite new data if its `UPDATE` lacks guard conditions. State the invariant, for example:

~~~text
If currency already has a valid value -> backfill does not modify.
If currency is NULL and order is definitely from the VND-only period -> fill VND.
If historical currency cannot be verified -> isolate and reconcile.
~~~

From that invariant, choose the SQL, version checks, locking, and handling of affected row counts.

### 13.3. Constraints Are the Last Guardrail, Not Magic

Once data is valid, adding `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, and `NOT NULL` prevents new data from violating rules. However:

- Constraints do not infer currencies for old orders.
- A constraint can only be checked/validated according to specific DBMS rules.
- Historical data may not yet conform; it must be cleaned first.
- Some cross-table invariants require transactions/locking or dedicated designs.

A successful DDL migration must not be taken as proof that all business rules hold.

## 14. Code Rollback, Data Roll-Forward, and Backups

### 14.1. Rollback Is Not Always Safe

Adding a nullable column is usually easier to revert to old code than:

- Enabling USD writes when old code only understands VND.
- Dropping the source column after data conversion.
- Rounding numbers to lower precision, losing original values.
- Merging two records into one and discarding distinguishing info.
- Encrypting with a key the old release cannot use.

Once new data exists carrying semantics that old code does not understand, **roll-forward** to fix software is usually needed, or an updated compatible old release. Do not assume running a `down migration` restores the entire system to its previous state.

### 14.2. Backups Require Restore Testing

Before high-risk migrations, have an appropriate backup/restore plan:

- Is the backup consistent with transaction logs?
- What are the RPO (acceptable data loss) and RTO (recovery time)?
- What happens to valid orders created after an old snapshot if restoring to it?
- Are application, schema version, and consumers compatible with the restored database?
- Do backups contain secrets or personal data requiring protection?

Restoring the entire database to an earlier point can lose valid business activity. In many situations, an **audited compensating migration** is better suited than overwriting everything via restore.

### 14.3. Classifying Reversibility

| Change Type | Example | Typical Recovery Needed |
|---|---|---|
| Reversible before new writes | Adding an unused nullable column | Roll back code or drop column once verified |
| Reversible with preserved data | Rename while both old/new columns are valid | Conditionally switch read/write paths back |
| Lossy | Narrowing types, rounding, dropping source column | Requires backup source or compensating fix; not self-reversible |
| Semantic change | Starting to write USD into a VND-only system | Roll-forward or patched compatible old code |
| Physical/engine change | Upgrading storage/DB version | Vendor-supported backup/restore/upgrade procedures |

Evaluate "rollbackability" at the **data and business level**, not merely by whether a script has inverse DDL commands.

## 15. Testing Data Evolution

An empty database cannot adequately simulate production behavior with historical data.

### 15.1. Version Test Matrix

| Scenario | What to Verify |
|---|---|
| App v1 + old schema | Old features still work |
| App v1 + expanded schema | Old code does not fail when new columns appear |
| App v2 + expanded schema + old rows | Fallback/adapter reads historical data properly |
| App v1/v2 running concurrently | No erroneous writes or semantic misinterpretations occur |
| App v2 + partial backfill | Both converted and unconverted rows read accurately |
| App v2 + contracted schema | No references to old columns/formats remain |
| Old consumer + new event | Compatible per contract or upgraded beforehand |
| New consumer + old event | Can replay and transform semantics |
| Restore old backup | App/schema brought to compatible state |
| Backfill stopped then restarted | Does not duplicate or overwrite new data |

### 15.2. Test Datasets with Difficult Cases

Include:

- `NULL` values, empty strings, and missing fields.
- Very large numbers, high-decimal numbers, varying precisions.
- Unicode, Vietnamese diacritics, and other languages.
- Dates near time zone/DST boundaries.
- Legacy status/enum codes and unknown values.
- Duplicate/orphan data previously accepted by the old system.
- Records modified concurrently with backfill.
- Historical orders from which new fields cannot be reliably inferred.

### 15.3. Failure Injection and Concurrency Testing

Coordinate two sessions:

~~~text
Migration: reads row 42 with currency NULL
New API:   fills currency USD for row 42
Migration: attempts to backfill VND

Expected: migration must not overwrite USD.
~~~

Similarly, test job crashes after batch commit but before logging, network failures around commit, DDL lock timeouts, index rebuilds during source updates, and consumers reading historical events.

Tests must verify **final DB state and invariants**, not merely assert that a mock repository was called.

### 15.4. Pre- and Post-Migration Data Reconciliation

Example:

~~~sql
SELECT COUNT(*) AS missing_currency
FROM orders
WHERE currency IS NULL;

SELECT currency, COUNT(*)
FROM orders
GROUP BY currency;

SELECT id, currency
FROM orders
WHERE currency IS NOT NULL
  AND currency NOT IN ('VND', 'USD', 'EUR');
~~~

Currency codes in the example are illustrative. Monetary reconciliation must use consistent currencies/units and rounding rules; do not sum USD and VND orders into an unlabeled total.

Beyond row counts, include checksums, key sets, sample data, version diffs, or aggregate checks appropriate to the conversion type.

## 16. Monitoring and Deployment Runbooks

### 16.1. Key Metrics

| Metric | Question Answered |
|---|---|
| Schema migration version | Which schema is deployed in each environment? |
| Backfill remaining/completed | How many rows still need conversion? |
| Backfill throughput/errors | Is the job running fast and stably? |
| Rows requiring manual reconciliation | Is there ambiguous or invalid historical data? |
| DDL/row lock wait | Is the migration blocking requests? |
| DB CPU/I/O/WAL/replica lag | How is conversion cost affecting the DB? |
| App error rate, p95/p99 | Is new code causing more errors or latency? |
| Old-format read/write count | Are clients or jobs still depending on old data? |
| Projection/search lag | Have copies caught up with source changes? |
| Event deserialization failures | Can consumers still read historical payloads? |

A migration tool reporting success is only one milestone. Continue observing after enabling the new feature and once infrequently running jobs/consumers execute.

### 16.2. Pre-, During-, and Post-Deployment Runbook

**Before deployment:**

1. Document change motivation, old/new contracts, and invariants.
2. Inventory producers, consumers, reports, caches, search, exports, and backups.
3. Build a code/schema/format version matrix and deployment order.
4. Measure DDL lock/rewrite/index cost and plan load headroom.
5. Prepare metrics, alerts, kill switches, backfill checkpoints, and recovery plans.
6. Test with data having production-like characteristics.

**During deployment:**

1. Run EXPAND before new code depends on new columns.
2. Deploy compatible readers/writers and keep feature gates when needed.
3. Backfill in batches under controlled load thresholds.
4. Handle failed rows, monitor drift, and recover jobs after failures.
5. Verify no old writers/readers remain before enabling new behavior or contracting.

**After deployment:**

1. Check constraints, error metrics, and data reconciliation.
2. Verify consumer/event replay and projections.
3. Monitor through full operational cycles, including daily/weekly jobs.
4. Drop old structures only after dependencies are gone and data is preserved.
5. Record migration decisions and data semantics for future changes.

## 17. Common Pitfalls

| Pitfall | Consequence | Remedy |
|---|---|---|
| Changing schema in a single deploy | Breaks replicas and old jobs | Expand–migrate–contract |
| New code reads only new data | Cannot read historical rows | Fallback/adapter and backfill |
| Enabling new format/unit while old readers run | Semantic errors, sometimes without exceptions | Feature gate, compatibility matrix |
| Backfill overwriting from stale snapshots | Lost concurrent updates | Conditional SQL/version check |
| Backfilling all rows in one transaction | Large locks/logs, hard to recover | Small batches, checkpoints, monitoring |
| Using defaults to fill unknown data | Creates "valid" yet wrong data | Reconcile and isolate exceptions |
| Treating a new migration version as complete | Backfill/consumers may not be ready | Track data state separately |
| Trusting JSON schema validity alone | Consumers may misinterpret fields | Producer–consumer and semantic contract tests |
| Relying on ORM auto-update for production migrations | Uncontrolled transformations/DDL | Reviewed migration tooling |
| Forgetting events/caches/search | Derived data diverges | Versioning, rebuild, replay |
| Assuming down migrations always reverse data | Loss of written information | Classify rollbackability, roll-forward |
| Not testing restores | Backups may be unusable in real incidents | Rehearsal and runbook |
| Stopping monitoring right after deploy | Bugs surface only in late-running jobs/consumers | Observe multiple cycles |

## 18. Practical Exercises

### Exercise 1. New Java Code and Old Data

A service adds a required `customerType` field to its entity and DB. Why can't you just change the class and deploy?

**Hint:** Old rows lack it, old writers omit it, and consumers may not know the new field yet. Expand, deploy compatible readers, backfill, and only then tighten constraints.

### Exercise 2. Adding Currency

When is it safe to start writing USD orders in the case study?

**Hint:** Once all relevant readers/consumers understand `currency` and no code path defaults all orders to VND; merely having the column added earlier is not enough.

### Exercise 3. Contended Backfill

A job read `currency IS NULL` right before the API wrote USD, and is about to write VND. What should be done?

**Hint:** `UPDATE ... WHERE currency IS NULL` or optimistic version checks, along with tests for two concurrent transactions.

### Exercise 4. Tightening Constraints

A table has 10,000 null rows in a column about to be made `NOT NULL`. Can you just run `ALTER COLUMN SET NOT NULL`?

**Hint:** Verify data, backfill, and writers first. Evaluate lock/validation duration on the actual DBMS and version.

### Exercise 5. Changing JSON Events

Old consumers only read `totalCents`, while the new producer only sends `totalMinorUnits` and `currency`. Why can things break even though the JSON is valid?

**Hint:** Consumers no longer see the old field and may misinterpret units. Version/adapt the contract and test with both versions.

### Exercise 6. Rollback Trouble

After writing a thousand USD orders, the team plans to roll back the app to v1 which only understands VND. Is this safe?

**Hint:** No. This is a point of semantic incompatibility; use roll-forward or a v1 build patched to handle the new currency.

### Exercise 7. Protobuf Field Tags

A Protobuf field is no longer used; should its tag number be immediately reused for a different meaning?

**Hint:** No. Old payloads could be decoded incorrectly; use `reserved` field numbers/names.

### Exercise 8. Backfill Finished, Index Has Not Caught Up

A new index was built from a snapshot while the source kept receiving updates. What must happen before switching the alias?

**Hint:** Catch up on the delta since the snapshot via events/CDC or a catch-up scan, and verify source versions, data, and lag.

### Exercise 9. Changing Monetary Types

Is moving from `DOUBLE PRECISION` to `NUMERIC(18,2)` just a DDL change?

**Hint:** No. Check historical precision, rounding, units, settled data, and how Java uses `BigDecimal`.

### Exercise 10. Recovery Planning

A migration dropped a column containing historical data not copied anywhere else. Does a down script recreating that column restore the data?

**Hint:** No. Recreating structure does not recreate lost values; backups/reconciliation sources or compensating logic are needed.

### Exercise 11. Migration Tool Reports Success

Flyway marked the new schema version as applied, yet backfill is 20% incomplete and consumers still read the old format. Can we CONTRACT immediately?

**Hint:** No. Schema version does not prove data and all dependent systems are ready. Contract only after defined conditions are satisfied.

### Exercise 12. Ambiguous Historical Data

A group of old orders has `total_amount` but no source confirming `currency`. Should VND be filled by default to reach 100% backfill?

**Hint:** No. Classify, reconcile, and record an auditable business decision; do not turn uncertain assumptions into "valid" data.

## 19. Takeaways

- **Data outlives code.** Schemas and formats must evolve as business rules, scale, queries, security, and technology change.
- **Compatibility includes semantics.** Old and new code must interpret units, statuses, data types, and historical records accurately, not just parse structures.
- **Change in phases.** Expand schema, deploy compatible readers/writers, backfill with concurrency control, verify, then contract.
- **Backfill is real data writing.** Short transactions, idempotency, checkpoints, version/condition checks, and reconciliation are essential tools.
- **Do not rely solely on tools.** Flyway/Liquibase, Hibernate, and schema registries provide technical mechanics; correctness must be defined and tested.
- **Copies must evolve too.** Caches, events, search indexes, reports, and backups need compatibility or rebuild/replay plans.
- **Code rollback differs from data rollback.** Once data carrying new semantics is written, verified roll-forward and recovery plans are needed.

A successful migration is not just finishing an `ALTER TABLE` statement; it is the process of **moving a system from an old data contract to a new contract without losing correctness of stored data or ongoing operations**. Compatibility-oriented design, incremental changes, verification on real data, and post-deployment observability allow the Java persistence layer to evolve alongside the product instead of becoming a bottleneck when requirements change.
