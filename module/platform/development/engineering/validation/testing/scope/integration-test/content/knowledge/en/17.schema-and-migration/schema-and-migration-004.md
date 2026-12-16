# Constraints, Indexes, Default Values, and Data Type Conversions

> **Chapter:** Schema and Migration  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Learning Context:** Designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to maintain a stable test suite in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **constraints**, **indexes**, **default values**, and **data types**: they protect different contracts in PostgreSQL and do not completely replace application validation.
2. Explain why **UNIQUE**, **PRIMARY KEY**, **FOREIGN KEY**, **NOT NULL**, and **CHECK** must be verified in integration tests with a real database, even when unit tests or ORM validation already pass.
3. Design indexes around **query workloads** (filtering, joins, sorting, pagination), understanding that indexes speed up reads at a write cost and do not guarantee the planner will always pick an index.
4. Recognize the difference between **database-supplied default values** and Java/JPA defaults; distinguish an omitted column from an explicitly supplied **NULL**.
5. Plan **safe data type conversions**: evaluate existing data, test casts, backfill, dual-write/read, apply compatible schema changes, and clean up old columns across multiple application versions.
6. Write PostgreSQL migrations and integration tests with **JUnit 5, Spring Boot, Flyway, JdbcTemplate, and Testcontainers**, confirming the real schema and post-transaction state.
7. Diagnose migration failures in CI, avoiding reliance on H2, unisolated fixtures, prolonged locks, misconfigured index builds, or breaking compatibility for older application deployments.

## 1. The Problem: The Schema Is Also Part of the Integration Contract

Inventory Service receives stock reservation requests via **POST /v1/reservations**. The service checks inventory and persists a reservation; later, Order Service may receive a confirmation event via Kafka. Suppose the business rules are:

- **sku** must exist in the stock table.
- **quantity > 0**, and stock cannot go negative.
- **order_id** must not have two independent reservations if the contract specifies at most one record per order.
- A new reservation defaults to **PENDING** before confirmation.
- GET list of reservations filters by status, sorts by creation time, and paginates deterministically.

A unit test can prove the Java service rejects quantity=-1. Yet if a batch job, a Kafka consumer, or another application version writes directly to the same database, is the invariant still protected? If a migration renames a column or changes a type, will the Hibernate/JDBC driver still read/write properly? If an index is poorly designed, a query may return right results yet slow down as data grows.

**Schema migrations are part of the integration across application versions, ORM/JDBC, and the real database.** Tests are valuable when they verify both API behavior and the constraints and data types enforced by PostgreSQL.

~~~mermaid
flowchart LR
    A[API / Service] --> J[Spring Data JPA or JDBC]
    J --> P[(PostgreSQL)]
    M[Flyway migrations] --> P
    P --> C[Constraints: protect data]
    P --> I[Indexes: support queries]
    P --> D[Defaults: supply values on INSERT]
    P --> T[Types / Casts: interpret data]
    X[Kafka consumer / batch job] --> P
    V[JUnit + Testcontainers] --> A
    V -. Verify real schema .-> P
~~~

### 1.1. Four Change Categories Solve Four Different Questions

| Component | Primary Question | PostgreSQL Example | Common Mistake |
|---|---|---|---|
| **Constraint** | What data is **allowed to exist**? | UNIQUE(order_id), CHECK(quantity > 0) | Validating only at the API, ignoring other write paths |
| **Index** | Which queries must be **retrieved efficiently**? | INDEX(status, created_at DESC) | Creating indexes by field name instead of workload |
| **Default value** | When INSERT omits a column, what **value** does the DB supply? | status DEFAULT 'PENDING' | Assuming a default replaces an explicit NULL |
| **Type conversion** | Can existing data be **represented in the new type**? | VARCHAR → UUID, INT → BIGINT | Casting directly when invalid legacy values exist |

**A constraint is not an index:** a UNIQUE constraint typically has a supporting index, yet its primary purpose is enforcing uniqueness. **An index is not a constraint:** indexes normally assist queries; an ordinary index does not block duplicate data. **A default is not validation:** a default value does not stop clients from writing other constraint-valid values.

## 2. Constraints: The Last Line of Data Defense

PostgreSQL evaluates constraints as transactions execute SQL, according to each constraint's enforcement timing. This is the layer closest to the data, shared by every code path writing to the database, not just a single controller.

### 2.1. PRIMARY KEY and UNIQUE

~~~sql
CREATE TABLE stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    order_id VARCHAR(80) NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT uq_reservations_order UNIQUE (order_id)
);
~~~

**PRIMARY KEY** uniquely identifies every row and forbids NULL. A table may have multiple UNIQUE constraints, but only one primary key (which can span multiple columns).

**UNIQUE(order_id)** prevents two valid rows from sharing the same order_id. This is vital when two HTTP requests or two Kafka messages carry the same business key; calling **existsByOrderId(...)** in the service prior to INSERT **does not eliminate races** between two concurrent transactions.

Still, UNIQUE alone does not define HTTP idempotency behavior. When a client resends the same orderId after a timeout, the database may reject the second record. The service must still decide whether to return the prior result for an identical payload or return a conflict error when payloads differ.

**NULL in UNIQUE has an important nuance:** by default, PostgreSQL permits multiple rows containing NULL in a UNIQUE column, because NULL is not considered equal to NULL under default uniqueness semantics. If a business key must always be present, add **NOT NULL**. Certain PostgreSQL versions support **UNIQUE NULLS NOT DISTINCT** to treat NULLs as duplicates in uniqueness checks, but use it only when that exact semantics is required and supported by your database version.

### 2.2. FOREIGN KEY: Referential Integrity

~~~sql
ALTER TABLE reservations
    ADD CONSTRAINT fk_reservations_stock
    FOREIGN KEY (sku)
    REFERENCES stock(sku)
    ON DELETE RESTRICT;
~~~

An FK ensures **reservations.sku** never references a nonexistent **stock.sku**. With **ON DELETE RESTRICT**, stock rows referenced by reservations cannot be deleted under that rule. Options like **CASCADE**, **SET NULL**, and **NO ACTION** carry different consequences and should never be chosen merely to make test cleanup easier.

Two notes:

1. **FKs warrant considering an index on the referencing side.** PostgreSQL does not automatically create an index on child column **reservations.sku** simply because you declared an FK. Deleting or updating a parent row may require scanning many child rows. Depending on workload, adding an index on the child column is necessary.
2. An FK constraint can be declared **DEFERRABLE** with appropriate modes. Not every constraint is checked immediately per statement; when deferred, errors may surface at commit or when switching check mode.

### 2.3. NOT NULL: Not Synonymous with "Meaningful Value"

~~~sql
ALTER TABLE reservations
    ALTER COLUMN order_id SET NOT NULL;
~~~

**NOT NULL** prevents NULL, yet still accepts the empty string **''** or whitespace-only strings. If the contract requires orderId to be non-empty after trimming, add an appropriate **CHECK**:

~~~sql
ALTER TABLE reservations
    ADD CONSTRAINT chk_reservation_order_not_blank
    CHECK (length(btrim(order_id)) > 0);
~~~

This is a constraint example for text/varchar types. At the HTTP layer, keep using **@NotBlank** for early feedback and clear error messages. However, Java validation does not replace the constraint, because batch imports or other services can bypass Spring controllers.

### 2.4. CHECK and NULL Semantics

~~~sql
ALTER TABLE reservations
    ADD CONSTRAINT chk_reservation_quantity_positive
    CHECK (quantity > 0);
~~~

**CHECK(quantity > 0)** rejects negative numbers and zero. However, a **CHECK** generally rejects rows only when the expression evaluates to **FALSE**; if it evaluates to **UNKNOWN/NULL**, the row can still be accepted. Therefore, a required column needs both:

~~~sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
~~~

Avoid mistakenly assuming **CHECK(quantity > 0)** automatically guarantees quantity is non-NULL. For a status column, you can similarly write:

~~~sql
status VARCHAR(20) NOT NULL
    CHECK (status IN ('PENDING', 'RESERVED', 'CANCELLED'))
~~~

When business statuses evolve, the Java enum and DB CHECK must be deployed compatibly per migration strategy; if the new app writes a new status while the old DB has not been migrated, the transaction will fail in the database.

### 2.5. Constraint Composition and Error Ordering

Suppose an INSERT has both a **duplicate order_id** and **quantity=-2**. PostgreSQL may report any single constraint violation during execution; tests should not force the database to always report **the exact same constraint first** when multiple conditions fail simultaneously, unless a deterministic validation layer runs before the DB.

To test each constraint, design fixtures where **only one condition** is violated at a time. For example:

| Scenario | Keep Other Conditions Valid | Expected Error |
|---|---|---|
| Duplicate order_id | Real SKU, quantity>0 | UNIQUE |
| Nonexistent SKU | Fresh order_id, quantity>0 | FOREIGN KEY |
| quantity=0 | Real SKU, fresh order_id | CHECK |
| status=NULL | Real SKU, fresh order_id, quantity>0 | NOT NULL |

**Good integration tests isolate the failure cause** and re-read final state, rather than sending a request with five defects and guessing which error the database reports.

### 2.6. CHECK/FK NOT VALID and VALIDATE CONSTRAINT

On tables with millions of rows, adding constraints to a live system must account for locks and legacy data validation time. PostgreSQL supports **NOT VALID** for certain constraints such as **CHECK** and **FOREIGN KEY**:

~~~sql
ALTER TABLE reservations
    ADD CONSTRAINT chk_reservations_quantity
    CHECK (quantity > 0) NOT VALID;

ALTER TABLE reservations
    VALIDATE CONSTRAINT chk_reservations_quantity;
~~~

Meaning: once added as **NOT VALID**, new writes must obey the constraint, while existing rows are not fully verified until **VALIDATE CONSTRAINT** runs. You must **clean/backfill invalid legacy data** before validating.

**Do not mechanically apply NOT VALID to every constraint type.** PostgreSQL does not directly support a **UNIQUE constraint NOT VALID** pattern like CHECK/FK. For uniqueness on large tables, consider **CREATE UNIQUE INDEX CONCURRENTLY** followed by attaching the constraint under database-supported conditions; this process has limitations and not every index type can be attached as a constraint.

## 3. Indexes: Optimizing Queries by Workload, Not Guesswork

An index is a data structure supporting searching, filtering, and sorting. B-tree is standard for equality and range comparisons, while PostgreSQL also offers GIN, GiST, BRIN, and other options depending on query/data types.

### 3.1. Realistic Workload Example

An application exposes:

~~~http
GET /v1/reservations?status=PENDING&page=0&size=20
~~~

SQL:

~~~sql
SELECT reservation_id, order_id, sku, quantity, status, created_at
FROM reservations
WHERE status = 'PENDING'
ORDER BY created_at DESC, reservation_id DESC
LIMIT 20 OFFSET 0;
~~~

Reference index:

~~~sql
CREATE INDEX idx_reservations_status_created
    ON reservations (
        status,
        created_at DESC,
        reservation_id DESC
    );
~~~

This allows PostgreSQL to use the index for the equality predicate on **status** and the desired list ordering. Yet an index does not guarantee the query planner will always choose it: on small tables, differing statistics, or low selectivity, a sequential scan can be cheaper.

**Never treat the mere existence of an index as sole proof of performance.** Evaluate workloads, query plans, sufficiently representative data, and latency where appropriate.

### 3.2. Column Ordering in Composite Indexes

These two indexes are **not equivalent**:

~~~sql
CREATE INDEX idx_res_status_created
    ON reservations(status, created_at DESC);

CREATE INDEX idx_res_created_status
    ON reservations(created_at DESC, status);
~~~

When queries primarily filter **status = ?** and then ORDER BY **created_at**, putting status first narrows the scan range by status. When queries primarily fetch the latest rows across **all statuses**, starting with created_at may fit better.

No single column order is optimal for every query. List key queries, inspect WHERE/JOIN/ORDER BY, selectivity, and cardinality, and evaluate with **EXPLAIN (ANALYZE, BUFFERS)** in a safe data environment.

### 3.3. Indexing FOREIGN KEYs on the Child Side

~~~sql
CREATE INDEX idx_reservations_sku
    ON reservations(sku);
~~~

An FK enforces valid references but **does not automatically create an index on reservations.sku** in PostgreSQL. If you frequently look up reservations by SKU or delete/update stock parents, a child index avoids scanning many rows.

However, every index must also be maintained on INSERT/UPDATE/DELETE, consumes storage, and can impact write throughput. Avoid creating every conceivable column combination.

### 3.4. Partial Indexes and Predicate Scope

If the main workload queries PENDING reservations, a partial index can help:

~~~sql
CREATE INDEX idx_pending_reservations_created
    ON reservations(created_at DESC, reservation_id DESC)
    WHERE status = 'PENDING';
~~~

This index only stores rows matching **status='PENDING'**, shrinking index size when PENDING is a small subset of the data. However:

- Other queries like **status='CANCELLED'** are not similarly served by this index.
- The planner must prove the query predicate implies the index predicate. Queries using prepared parameters or complex expressions may not be matched by the planner across all plans.
- A **UNIQUE** partial index protects uniqueness only for that subset; it is **not equivalent** to a table-wide unique constraint.

If correctness requires **each orderId to have at most one reservation regardless of status**, use a table-wide UNIQUE constraint, never a unique partial index limited to PENDING.

### 3.5. Expression Indexes and Index-Only Scans

If the application regularly searches email case-insensitively:

~~~sql
CREATE INDEX idx_customers_email_lower
    ON customers (lower(email));
~~~

This example is from a hypothetical **customers** table. It serves queries using the matching **lower(email)** expression. If the app normalizes emails differently when comparing, the index may not assist as intended.

PostgreSQL also supports **INCLUDE** non-key columns to assist certain index-only scans. Even so, index-only scans depend on visibility maps and workload; there is no guarantee every SELECT avoids heap fetches. Do not blindly stuff columns into INCLUDE hoping to "never touch the table."

### 3.6. EXPLAIN and the Trap of Testing on Tiny Tables

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT reservation_id, created_at
FROM reservations
WHERE status = 'PENDING'
ORDER BY created_at DESC, reservation_id DESC
LIMIT 20;
~~~

**EXPLAIN ANALYZE actually executes the query**; for ordinary SELECTs it reads data, whereas for INSERT/UPDATE/DELETE it causes side effects unless wrapped in a controlled rolled-back transaction. Never run it carelessly on production.

With a three-row fixture, PostgreSQL may choose **Seq Scan** even when the index was created properly. Never write a CI test asserting the query planner prints **Index Scan** on a tiny dataset. Separate:

- **Schema correctness test:** index exists with the right definition.
- **Performance/plan test:** representative data scale and distribution, observing plan and latency under suitable environment conditions/thresholds.

### 3.7. Concurrent Index Creation on Live Systems

~~~sql
CREATE INDEX CONCURRENTLY idx_reservations_created
    ON reservations(created_at DESC);
~~~

**CREATE INDEX CONCURRENTLY** reduces write blocking compared to regular index creation, though it can run longer and still takes resources/locks in phases. It **cannot run inside a PostgreSQL transaction block**. If Flyway migrations run transactionally by default, that migration must be configured non-transactional per your Flyway version and environment.

If a concurrent index build fails, it may leave behind an **invalid index** that must be inspected and cleaned up per procedure. Do not assume a failed migration leaves zero changes in the database.

## 4. Default Values: Where Do Defaults Come From?

Default values are part of the **database schema**. When an INSERT omits a column that has a DEFAULT, PostgreSQL evaluates the declared default expression. Application code can also set defaults in DTOs, constructors/entities, mappers, JPA lifecycle callbacks, or services. These mechanisms have different scopes.

### 4.1. DEFAULT in PostgreSQL

~~~sql
CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id VARCHAR(80) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

On PostgreSQL versions supporting **gen_random_uuid()** under the active configuration, the database can generate UUIDs when INSERT omits the ID. For other environments/versions, verify extensions and actual function availability rather than assuming a UUID generator is always present.

Example:

~~~sql
INSERT INTO reservations(order_id)
VALUES ('ORD-42')
RETURNING reservation_id, status, created_at;
~~~

With the table defined as above, omitted columns receive their defaults. However:

~~~sql
INSERT INTO reservations(order_id, status)
VALUES ('ORD-43', NULL);
~~~

violates **NOT NULL(status)**. **An explicit NULL does not automatically become the default.** You can use the explicit DEFAULT keyword:

~~~sql
INSERT INTO reservations(order_id, status)
VALUES ('ORD-44', DEFAULT);
~~~

This matters especially with ORMs: if Hibernate includes **status=NULL** in the INSERT column list, the database default will not "rescue" it. Conversely, if the ORM sets **status=PENDING** in the Java entity before INSERT, the persisted data may look identical while **failing to prove the DB default actually works**.

### 4.2. Comparing Java/JPA Defaults and Database Defaults

| Mechanism | When Executed | Applies When Another App Writes to DB? | Testing Note |
|---|---|---|---|
| Java field initializer | At object instantiation | No | Entity-only tests do not prove DB DEFAULT |
| Constructor/service default | In application code | No | Batch jobs/consumers may take other paths |
| Bean Validation | When validation runs | Not guaranteed for all writers | Checks input contract, does not replace DB constraint |
| **@PrePersist** | JPA lifecycle prior to persist | Not for direct JDBC | Runs only through JPA lifecycle |
| Hibernate **@ColumnDefault** | Documents default in Hibernate-generated DDL | Does not update existing DB migrations | Real DDL must have DEFAULT and right INSERT semantics |
| **DB DEFAULT** | In SQL INSERT when column omitted/DEFAULT | Yes, for all SQL writers | Test via JDBC INSERT omitting the column and observe |
| **DB NOT NULL/CHECK** | In the database per constraint semantics | Yes | Test explicit NULL / invalid values |

ORM example:

~~~java
@Column(name = "status", nullable = false)
private String status = "PENDING";
~~~

When JPA persists the entity, the field usually already holds **PENDING**, and Hibernate sends that value explicitly. The DB default is not necessarily exercised. To prove the schema default works, an integration test should INSERT via **JdbcTemplate** omitting **status** and read back the real value.

### 4.3. Time Defaults and Timezones

~~~sql
created_at TIMESTAMPTZ NOT NULL DEFAULT now()
~~~

In PostgreSQL, **now()** returns the start time of the current transaction. Inside a long-running transaction, multiple rows inserted in the same transaction share the same **now()** value. When "time of each statement" is needed, evaluate **statement_timestamp()**; when real wall-clock time at invocation is needed, **clock_timestamp()** provides different semantics. Never assume a DB timestamp always equals HTTP request arrival time.

**TIMESTAMPTZ** represents an absolute point in time, while display formatting may depend on session/client timezone. **TIMESTAMP WITHOUT TIME ZONE** stores no offset information. For multi-timezone APIs, pick the type matching your contract, use **Instant/OffsetDateTime** appropriately, and test round-trips against real PostgreSQL.

### 4.4. Adding a DEFAULT to a Table with Existing Data

~~~sql
ALTER TABLE reservations
    ALTER COLUMN status SET DEFAULT 'PENDING';
~~~

This statement affects new INSERTs when the column is omitted/DEFAULT. It **does not automatically backfill old rows that already have status NULL**.

Therefore, transitioning an existing column from nullable to required generally requires a sequence:

1. Define the business meaning for rows currently NULL.
2. Set a default for new writers if appropriate.
3. Backfill existing rows using an auditable rule.
4. Ensure current applications no longer write explicit NULLs.
5. Add/validate NOT NULL or CHECK once data is valid.

Never blindly convert NULL to PENDING if NULL previously meant **UNKNOWN** or **migration incomplete**. Backfilling is a business transformation, not merely a SQL syntax tweak.

## 5. Data Type Conversions: SQL CAST Cannot Fix a Broken Contract

When a schema already holds data, changing a column's type usually means transforming **an old representation into a new one**. An ALTER COLUMN can fail on uncastable values, trigger a table rewrite, or hold locks. Verify input data, semantics, rollback options, and compatibility across running application versions.

### 5.1. Choosing Types by Semantic Meaning

| Business Data | PostgreSQL Types Often Considered | Risk If Chosen Poorly |
|---|---|---|
| Integer quantities | INTEGER / BIGINT | Overflow, negative values without constraint |
| Money and exact decimals | NUMERIC(p,s) | Double precision causes binary rounding errors, unclear scale/rounding |
| UUIDs | UUID | VARCHAR allows malformed strings, direct cast can fail |
| Absolute timestamps | TIMESTAMPTZ | Offset-less TIMESTAMP introduces timezone ambiguity |
| Timezone-independent calendar dates | DATE | Using timestamp causes unintended date shifts |
| Finite states | VARCHAR + CHECK / native enum where suitable | New app and old DB become incompatible when adding states |
| Queryable JSON payloads | JSONB | Legacy data is invalid JSON, indexing/querying differs from text |
| External identifier strings | VARCHAR/TEXT | Never force into integers if leading zeros or special characters exist |

For instance, an order code **"00123"** should not be cast to integer if the five-character format carries meaning. Once cast to 123, leading formatting is lost.

### 5.2. ALTER ... TYPE ... USING

Suppose a legacy table has **quantity_text TEXT** and you want to convert it to INTEGER:

~~~sql
-- Illustrative only on pre-validated data.
ALTER TABLE legacy_order_lines
    ALTER COLUMN quantity_text TYPE INTEGER
    USING quantity_text::integer;
~~~

This fails if rows contain **'N/A'**, **'3.5'**, empty strings, or out-of-range integers. ALTER COLUMN TYPE can also rewrite table data and hold heavy locks depending on the conversion and PostgreSQL version.

**Data preflight before casting**:

- How many rows are NULL, empty, or whitespace-only?
- How many rows fail to parse into the new type?
- Are any values out of min/max range or losing precision?
- Is any historical meaning lost during conversion?
- Can data be backfilled by an explicit rule or is business intervention required?

For text holding numbers, do not rely on a simple regex as 100% proof of castability: still check range, sign, whitespace, locale, and very long numbers. A safe workflow tests the planned transformation on a representative copy before changing production schemas.

### 5.3. Numeric Precision and Scale

~~~sql
CREATE TABLE invoice_amounts (
    invoice_id UUID PRIMARY KEY,
    amount NUMERIC(14,2) NOT NULL CHECK (amount >= 0)
);
~~~

**NUMERIC(14,2)** has total precision of 14 digits and scale of 2 decimal places. Converting legacy floats or text to numeric may require **rounding** rules, bounds checking, and unit alignment. For example, converting **cents BIGINT** to **amount NUMERIC(14,2)** requires dividing by **100** and checking bounds; you cannot cast cents directly to numeric and treat them as identical units.

Tests must use boundary inputs, for example:

| Legacy Input Value | Expected After Conversion | Concern |
|---|---|---|
| 125 cents | 1.25 currency units | Correct scale |
| 0 cents | 0.00 | Non-negative, no precision loss |
| 1 cent | 0.01 | Not rounded down to 0 |
| Largest accepted value | Within NUMERIC(14,2) range | Prevent overflow |
| Invalid legacy data | Reported for remediation | Never silently drop rows |

### 5.4. UUID from Text: Mapping Needed, Not Just Casting

If **order_id** was previously a string like **ORD-00123**, running:

~~~sql
ALTER TABLE reservations
    ALTER COLUMN order_id TYPE UUID
    USING order_id::uuid;
~~~

cannot convert **ORD-00123** into a valid UUID. Never "fix" this by generating random UUIDs per row without preserving the link to Order Service; that breaks business relationships.

A more compatible migration plan:

1. **Expand:** add a new nullable column **order_uuid UUID NULL**.
2. **Backfill:** fetch official UUIDs from a confirmed mapping table/source; keep legacy order_id.
3. **Dual-write:** the transitional application release writes both values consistently.
4. **Verify:** all target rows have order_uuid and mappings have no conflicts.
5. **Cutover:** the new application release reads/queries by order_uuid.
6. **Contract:** after all old readers/writers are retired, apply appropriate NOT NULL/UNIQUE constraints and only then drop the legacy column if permitted.

If no reliable mapping exists, that is a **data/business blocker**; SQL migration alone cannot invent true relationships via CAST.

### 5.5. Timestamps and Timezones: Hard-to-Reverse Conversions

~~~sql
-- Example when legacy TIMESTAMP data is confirmed to be UTC:
ALTER TABLE legacy_events
    ALTER COLUMN occurred_at TYPE TIMESTAMPTZ
    USING occurred_at AT TIME ZONE 'UTC';
~~~

This statement is valid only if legacy offset-less timestamps **were genuinely stored in UTC**. If legacy sources stored local times across regions, you need timezone metadata per row or source; otherwise, an offset-less timestamp cannot be converted into a unique absolute instant without lossy assumptions.

Integration tests should exercise DST transition boundaries (where applicable), different offsets, and JDBC/ORM round-trips. Never test a single UTC midday timestamp and declare the conversion universally sound.

### 5.6. VARCHAR → ENUM or JSONB: Checking Extensibility

When using PostgreSQL native ENUM for **status**, adding new values affects application/schema deploy order and incurs ENUM DDL constraints. With VARCHAR + CHECK, adding a status requires expanding the CHECK before the new app writes it. Neither option is universally right: weigh contracts, status addition frequency, and migration workflows.

For JSONB:

~~~sql
-- Only when all legacy payloads are valid JSON and semantics are confirmed:
ALTER TABLE legacy_events
    ALTER COLUMN payload TYPE JSONB
    USING payload::jsonb;
~~~

Malformed JSON strings cause the migration to fail. JSONB also normalizes formatting differently from raw text; do not expect byte-for-byte serialization preservation after switching types.

## 6. Multi-Step Migrations: Expand → Backfill → Verify → Contract

### 6.1. Why Can a Single ALTER TABLE Break Deployment?

Suppose a cluster runs old and new application versions simultaneously during a rolling deployment. If you drop or change the type of a column immediately, old versions still reading/writing the old schema will fail, even though the database migration succeeded.

**Zero/low-downtime migration goals** cover not just SQL execution time, but also **compatibility between the DB schema and concurrently running application versions**.

~~~mermaid
flowchart LR
    A[Expand schema: add compatible columns/constraints] --> B[Deploy app supporting both shapes]
    B --> C[Backfill historical data in batches]
    C --> D[Verify data and mappings]
    D --> E[Cutover readers/writers to new schema]
    E --> F[Contract: drop old columns/paths after safe window]
~~~

| Phase | Goal | Recommended Gate |
|---|---|---|
| **Expand** | Add new capabilities without breaking old apps | Test old and new apps against expanded schema |
| **Backfill** | Convert legacy data under control | Row counts, mapping verification, invalid-value handling |
| **Verify** | Prove all rows satisfy the new schema | Reconciliation queries, constraint validation, business tests |
| **Cutover** | New app reads/writes only the new path | Contract tests and post-rollout monitoring |
| **Contract** | Remove legacy compatibility and apply final constraints | Confirm no service/job still uses old column |

Never assume an **application rollback** automatically rolls back the schema after types changed or columns dropped. Some migrations only have a safe **roll-forward** path, requiring backups/PITR and explicit deployment control.

### 6.2. Example: Safely Converting `quantity` from INTEGER to BIGINT

Here is a technical example widening a quantity domain without changing units:

**Expand:**

~~~sql
ALTER TABLE reservations
    ADD COLUMN quantity_bigint BIGINT;
~~~

**Backfill existing data:**

~~~sql
UPDATE reservations
SET quantity_bigint = quantity::bigint
WHERE quantity_bigint IS NULL;
~~~

On large tables, a single UPDATE can create heavy locks, WAL, and bloat; in production, consider checkpointed batched backfills with rate limiting and idempotent retries. Once the new app supports dual-write and data is synchronized, verify:

~~~sql
SELECT count(*) AS missing_new_quantity
FROM reservations
WHERE quantity_bigint IS NULL;

SELECT count(*) AS conflicting_quantity
FROM reservations
WHERE quantity_bigint IS DISTINCT FROM quantity::bigint;
~~~

**Only then** consider adding NOT NULL and switching readers/writers. If the old app still writes `quantity` without `quantity_bigint`, a one-time backfill is insufficient; synchronization must be maintained across the transition window, such as through dual-write or a suitable tested mechanism.

Note: Switching from INTEGER to BIGINT can change Java mappings (Integer → Long), serialization, validation, and arithmetic logic. Tests must include values exceeding INTEGER range if widening the domain is the goal, while verifying API/client compatibility.

## 7. An Illustrative Flyway Migration Chain with PostgreSQL

**Flyway** and **Liquibase** are popular migration tools in the Spring Boot ecosystem. This lesson uses **Flyway SQL migrations** as examples without requiring projects to switch from Liquibase to Flyway.

### 7.1. Versioning Principles

A Spring Boot project can place scripts at:

~~~text
src/main/resources/db/migration/
  V1__create_inventory_tables.sql
  V2__add_reservation_search_indexes.sql
  V3__add_expiration_constraint.sql
~~~

Each file is tracked by version, name, and checksum in **flyway_schema_history**. Once a migration has been deployed to a shared environment, **do not modify an already-applied V1 file** and expect checksums to match; normally, add a new migration to update the schema.

The following snippets form an **ordered example set**, not advice to replace migrations in an active project. Especially when legacy data exists, verify legacy data satisfies constraints before adding UNIQUE/NOT NULL.

### 7.2. V1: Creating the Schema from Scratch

~~~sql
-- V1__create_inventory_tables.sql
CREATE TABLE stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL
        CONSTRAINT chk_stock_nonnegative CHECK (available >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id VARCHAR(80) NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_reservations_order UNIQUE (order_id),
    CONSTRAINT fk_reservations_stock
        FOREIGN KEY (sku) REFERENCES stock(sku)
        ON DELETE RESTRICT,
    CONSTRAINT chk_reservations_quantity
        CHECK (quantity > 0),
    CONSTRAINT chk_reservations_status
        CHECK (status IN ('PENDING', 'RESERVED', 'CANCELLED'))
);
~~~

**Expected evidence from V1:**

- Cannot create stock with negative available count.
- Cannot create reservations with duplicate order_id.
- Cannot reference a nonexistent sku.
- Cannot insert quantity=0 or an invalid status.
- INSERT omitting reservation_id/status/created_at receives the right defaults.

In a real application, if **gen_random_uuid()** is unavailable in the target version/environment, the migration must provision the required extension/function or let the application supply UUIDs under a clear contract. Running Testcontainers with the exact target PostgreSQL major version catches discrepancies early.

### 7.3. V2: Query-Supporting Indexes

~~~sql
-- V2__add_reservation_search_indexes.sql
CREATE INDEX idx_reservations_status_created
    ON reservations(
        status,
        created_at DESC,
        reservation_id DESC
    );

CREATE INDEX idx_reservations_sku
    ON reservations(sku);
~~~

These two indexes serve two different workloads:

- APIs filtering reservations by **status** and sorting by **created_at**.
- Looking up reservations by **sku** or checking references when updating/deleting stock.

This uses ordinary **CREATE INDEX**, which can run inside a migration transaction depending on PostgreSQL/Flyway configuration. On very large tables with critical production traffic, evaluate **CREATE INDEX CONCURRENTLY** and separate transaction settings rather than silently applying V2 as a zero-impact operation.

### 7.4. V3: Adding `expires_at` and Checking Data

~~~sql
-- V3__add_expiration_constraint.sql
ALTER TABLE reservations
    ADD COLUMN expires_at TIMESTAMPTZ;

ALTER TABLE reservations
    ADD CONSTRAINT chk_reservations_expiry_after_creation
    CHECK (
        expires_at IS NULL
        OR expires_at > created_at
    ) NOT VALID;
~~~

Adding nullable **expires_at** keeps old apps that do not write expires_at working. CHECK **NOT VALID** skips scanning all historical rows at creation time while enforcing the rule on new or updated rows per PostgreSQL semantics.

In a subsequent migration/phase after backfilling/verifying legacy rows:

~~~sql
ALTER TABLE reservations
    VALIDATE CONSTRAINT chk_reservations_expiry_after_creation;
~~~

Do not automatically force **expires_at NOT NULL** if **CANCELLED** or legacy reservations are permitted to have no expiration. The business contract must decide which fields may be NULL.

### 7.5. Should `CREATE INDEX CONCURRENTLY` Be Used in Flyway?

If choosing a concurrent index on an already large table:

~~~sql
-- Example of a migration configured to run outside a transaction.
CREATE INDEX CONCURRENTLY idx_reservations_expiration
    ON reservations(expires_at)
    WHERE expires_at IS NOT NULL;
~~~

**Do not run this statement inside a PostgreSQL transaction block.** In Flyway, configure the corresponding migration as **non-transactional**, using script configuration or settings supported by your Flyway version. Example contents of a companion script configuration file alongside the SQL migration (not SQL itself):

~~~properties
executeInTransaction=false
~~~

The configuration filename must match the SQL migration filename according to the conventions of your project's Flyway version (e.g., a supported per-migration config file). Before adding it to a pipeline, verify with your exact Flyway/Gradle version and real PostgreSQL. Never paste properties lines into a `.sql` script expecting PostgreSQL to understand them.

After execution, check index validity:

~~~sql
SELECT
    c.relname AS index_name,
    i.indisvalid,
    i.indisready
FROM pg_index i
JOIN pg_class c ON c.oid = i.indexrelid
WHERE c.relname = 'idx_reservations_expiration';
~~~

**indisvalid=false** indicates an invalid index after a failed build. Handle it via a safe cleanup workflow (e.g., DROP INDEX CONCURRENTLY outside a transaction when appropriate) before retrying. Do not treat a passing INSERT in CI as proof that all indexes built cleanly.

### 7.6. Flyway History and Drift Detection

In a Flyway-enabled environment, you can inspect:

~~~sql
SELECT installed_rank, version, description, type,
       checksum, installed_on, success
FROM flyway_schema_history
ORDER BY installed_rank;
~~~

Purpose:

- Determine which migrations ran and in what order.
- Catch checksum/script drift during validation.
- Distinguish unapplied migrations from failed ones.
- Check whether CI is targeting a different schema/database than expected.

**Never manually edit flyway_schema_history via UPDATE/DELETE to turn a pipeline green.** Migration tools provide conditional repair commands; use them only after understanding real database state under a controlled process. Repair does not fix leftover data or DDL from a failed migration.

## 8. Designing JUnit Integration Tests for the Real Schema

### 8.1. Why PostgreSQL Testcontainers Instead of Mocks?

A mock repository can throw **DataIntegrityViolationException**, but cannot verify that:

- PostgreSQL enforces UNIQUE/FK/CHECK as declared in schema migrations.
- DEFAULT values actually populate when INSERT omits columns.
- UUID/TIMESTAMPTZ types round-trip cleanly over JDBC.
- Indexes were created with the desired columns and order.
- Flyway properly applied V1/V2/V3 on an empty database.

**H2** can suit certain fast tests, yet is not equivalent to PostgreSQL for native types, dialects, constraint deferral, indexes, transaction locks, or migrations. Since this lesson verifies **real PostgreSQL**, use a PostgreSQL container matching your target major version.

### 8.2. Test Execution Diagram

~~~mermaid
sequenceDiagram
    participant T as JUnit Test
    participant C as Spring TestContext
    participant F as Flyway
    participant DB as PostgreSQL Testcontainer
    T->>DB: Start container
    T->>C: Build Spring application context
    C->>F: Execute migrations V1..Vn
    F->>DB: DDL / constraints / indexes
    T->>DB: JDBC fixture: stock
    T->>DB: INSERT valid or invalid reservation
    DB-->>T: Rows / constraint error
    T->>DB: Query state, index, defaults
    T->>DB: Clean up test-owned rows
~~~

**Lifecycle note:** Exact ordering among Spring TestContext/JUnit/Testcontainers can vary by integration/version, but connection details must point to a validly started container before the datasource opens connections. With **@DynamicPropertySource**, Spring receives dynamic URL/credential suppliers; manage container lifecycle consistently with context caching.

### 8.3. JUnit Test Class Against a Real Database

The example below assumes a Spring Boot project using **spring-boot-starter-jdbc** (or compatible starter) providing **JdbcTemplate**, **Flyway** enabled, and the V1/V2/V3 migrations from section 7 in application resources. It also requires JUnit 5, Spring Boot Test, PostgreSQL JDBC driver, and compatible Testcontainers Java modules.

~~~java
import java.time.OffsetDateTime;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
@SpringBootTest
class ReservationSchemaIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @Autowired JdbcTemplate jdbc;

    private final String token = UUID.randomUUID().toString();
    private final String sku = "SKU-SCHEMA-" + token;
    private final String orderId = "ORD-SCHEMA-" + token;

    @BeforeEach
    void seedParentStock() {
        jdbc.update(
            "INSERT INTO stock(sku, available) VALUES (?, ?)",
            sku, 3
        );
    }

    @AfterEach
    void cleanup() {
        // Child before parent; clean up only test-owned rows.
        jdbc.update(
            "DELETE FROM reservations WHERE sku = ?", sku
        );
        jdbc.update(
            "DELETE FROM stock WHERE sku = ?", sku
        );
    }

    @Test
    void omittedColumnsReceivePostgresDefaults() {
        jdbc.update(
            """
            INSERT INTO reservations(order_id, sku, quantity)
            VALUES (?, ?, ?)
            """,
            orderId, sku, 2
        );

        String status = jdbc.queryForObject(
            "SELECT status FROM reservations WHERE order_id = ?",
            String.class, orderId
        );
        UUID id = jdbc.queryForObject(
            "SELECT reservation_id FROM reservations WHERE order_id = ?",
            UUID.class, orderId
        );
        OffsetDateTime createdAt = jdbc.queryForObject(
            "SELECT created_at FROM reservations WHERE order_id = ?",
            OffsetDateTime.class, orderId
        );

        assertEquals("PENDING", status);
        assertNotNull(id);
        assertNotNull(createdAt);
    }

    @Test
    void explicitNullDoesNotUseStatusDefault() {
        assertThrows(DataIntegrityViolationException.class, () ->
            jdbc.update(
                """
                INSERT INTO reservations(
                    order_id, sku, quantity, status
                )
                VALUES (?, ?, ?, NULL)
                """,
                orderId, sku, 2
            )
        );
        assertEquals(0, countReservations());
    }

    @Test
    void quantityCheckRejectsZero() {
        assertThrows(DataIntegrityViolationException.class, () ->
            jdbc.update(
                """
                INSERT INTO reservations(order_id, sku, quantity)
                VALUES (?, ?, 0)
                """,
                orderId, sku
            )
        );
        assertEquals(0, countReservations());
    }

    @Test
    void uniqueConstraintRejectsDuplicateOrderId() {
        jdbc.update(
            """
            INSERT INTO reservations(order_id, sku, quantity)
            VALUES (?, ?, 1)
            """,
            orderId, sku
        );

        assertThrows(DataIntegrityViolationException.class, () ->
            jdbc.update(
                """
                INSERT INTO reservations(order_id, sku, quantity)
                VALUES (?, ?, 1)
                """,
                orderId, sku
            )
        );
        assertEquals(1, countReservations());
    }

    @Test
    void foreignKeyRejectsMissingSku() {
        String absentSku = "ABSENT-" + token;

        assertThrows(DataIntegrityViolationException.class, () ->
            jdbc.update(
                """
                INSERT INTO reservations(order_id, sku, quantity)
                VALUES (?, ?, 1)
                """,
                orderId, absentSku
            )
        );
        assertEquals(0, countReservations());
    }

    @Test
    void indexAndExpirationColumnExistAfterMigration() {
        Integer found = jdbc.queryForObject(
            """
            SELECT count(*)
            FROM pg_indexes
            WHERE schemaname = current_schema()
              AND tablename = 'reservations'
              AND indexname = 'idx_reservations_status_created'
            """,
            Integer.class
        );
        assertEquals(1, found);

        Integer expiryColumn = jdbc.queryForObject(
            """
            SELECT count(*)
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = 'reservations'
              AND column_name = 'expires_at'
            """,
            Integer.class
        );
        assertEquals(1, expiryColumn);
    }

    @Test
    void expiryConstraintRejectsPastExpiration() {
        assertThrows(DataIntegrityViolationException.class, () ->
            jdbc.update(
                """
                INSERT INTO reservations(
                    order_id, sku, quantity, created_at, expires_at
                )
                VALUES (?, ?, 1,
                        TIMESTAMPTZ '2026-01-02 00:00:00+00',
                        TIMESTAMPTZ '2026-01-01 00:00:00+00')
                """,
                orderId, sku
            )
        );
        assertEquals(0, countReservations());
    }

    private int countReservations() {
        return jdbc.queryForObject(
            "SELECT count(*) FROM reservations WHERE order_id = ?",
            Integer.class, orderId
        );
    }
}
~~~

### 8.4. Interpreting the Value of Each Assertion

| Test | Integration Path Tested | Evidence |
|---|---|---|
| **omittedColumnsReceivePostgresDefaults** | JDBC INSERT omitting columns → PostgreSQL defaults | Real UUID, PENDING, and created_at |
| **explicitNullDoesNotUseStatusDefault** | JDBC explicit NULL → NOT NULL | DB contains no test-created row |
| **quantityCheckRejectsZero** | DB CHECK on INSERT | SQL rejected; no reservation persisted |
| **uniqueConstraintRejectsDuplicateOrderId** | PostgreSQL unique index/constraint | Only one row after duplicate attempt |
| **foreignKeyRejectsMissingSku** | PostgreSQL FK | Cannot write row referencing missing SKU |
| **indexAndExpirationColumnExistAfterMigration** | Applied Flyway schema | Index and column present in catalog |
| **expiryConstraintRejectsPastExpiration** | New CHECK after V3 | Invalid expires_at is not persisted |

Tests are structured so each failure violates **only the single constraint under test**. They do not mock the database, do not depend on data from prior runs, and clean up in FK order.

**Important:** The test relies on standard **JdbcTemplate** autocommit without placing **@Transactional** on the class/methods, so a failing INSERT does not leave a long test transaction in an aborted state blocking subsequent SELECTs. If a project configures test transactions or auto-commit differently, adjust boundaries accordingly; in PostgreSQL, after a SQL error inside a transaction, that transaction stays aborted until rollback.

**Runnability note:** The test assumes a Spring Boot application class, Flyway migrations, PostgreSQL driver, and compatible dependencies already exist. You cannot copy a single test file into an empty folder and run it without those components.

### 8.5. HTTP/Service Tests and Schema Tests Are Complementary Evidence

A separate suite can send **POST /v1/reservations** via MockMvc or an HTTP client and assert:

- Invalid quantities are blocked at the API before hitting the DB when the contract requires it.
- Valid requests create the reservation, decrement stock, and return the contract response.
- Duplicate orderIds produce no duplicate side effects and return the defined HTTP status/idempotent result.
- After a service failure, the database contains no partial state.

Schema tests using JdbcTemplate verify constraints/defaults **independently of controllers**. API tests through real services verify Java logic, transactions/ORM, and exception mapping. Both are needed for schema changes risking multi-component contracts.

## 9. Testing Migrations Against Existing Data

### 9.1. An Empty Database Is Insufficient to Prove Migration Safety

Booting an empty PostgreSQL Testcontainers instance and running every script from V1 to latest is a necessary check: it catches syntax errors, versioning issues, inter-script dependencies, and many constraint errors. Yet production is not an empty database.

Real-world examples:

- V1 has existed for years.
- Millions of reservations have **status=NULL** or legacy status values.
- Some orderIds are duplicates from legacy flows or differ only in casing.
- A table stores **amount** as text containing **'N/A'**.
- Legacy rows have **expires_at** earlier than **created_at** from invalid legacy imports.

A new migration can **pass cleanly from an empty schema** yet fail when applied to a database holding legacy data. Hence there should be **two kinds of migration tests**:

1. **Fresh-install test:** run all migrations on a clean database.
2. **Upgrade-path test:** create the schema at a supported older version, seed an intentional legacy dataset, then run subsequent migrations up to the current version.

For a product with multiple deployed versions, also clarify **which schema milestones** upgrades are supported from. Never assume testing V(n−1) → Vn covers every multi-year deployment.

### 9.2. Structure of a Data-Bearing Upgrade Test

~~~mermaid
flowchart TD
    A[Clean PostgreSQL] --> B[Flyway migrate to V_old]
    B --> C[Seed legacy fixture: valid and edge cases]
    C --> D[Run migrations V_old+1 ... V_new]
    D --> E{Migration succeeded?}
    E -->|No| F[Collect SQL/locks/history, inspect rollback]
    E -->|Yes| G[Reconcile row counts and mappings]
    G --> H[Validate constraints]
    H --> I[Exercise new app write/read paths]
    I --> J[Test old app compatibility if still supported]
~~~

Example evaluating **quantity INTEGER → BIGINT**:

| Fixture in Old Schema | Expected After Backfill | Why Needed |
|---|---|---|
| quantity=1 | quantity_bigint=1 | Normal value |
| quantity=0 if legacy allowed it | Business decision prior to new CHECK | Avoid silently "filtering out" rows |
| quantity=2147483647 | quantity_bigint=2147483647 | Max int boundary |
| quantity=NULL if legacy allowed it | Explicit handling or keep nullable in expand phase | Avoid placing NOT NULL too early |
| Row updated mid-backfill | Both columns eventually consistent | Prove dual-write/sync |

Upgrade tests can use the **Flyway API** or a CI step controlling migration to a target version, seeding via JDBC, then migrating onward. Provision a dedicated test database/schema and avoid running **clean** on shared databases.

### 9.3. Verifying Backfills with Data Invariants

Do not merely assert "migration exit code 0." For migrated data:

~~~sql
SELECT count(*) AS missing
FROM reservations
WHERE quantity_bigint IS NULL;

SELECT count(*) AS mismatched
FROM reservations
WHERE quantity_bigint IS DISTINCT FROM quantity::bigint;
~~~

For valid rows that must be preserved, both values should satisfy business expectations (typically zero after backfill completes). You can also verify:

- Total row count before/after did not shrink unintentionally.
- Business keys remain queryable via both old and new paths during transition.
- Metadata/audit fields were not unexpectedly altered.
- New constraints reject invalid new input without dropping preserved legacy rows.
- The new application reads migrated data identically to newly created data.

When backfills execute in batches, **unconverted rows** may temporarily exist. Gates must evaluate the appropriate **rollout phase** rather than demanding zero NULLs immediately after expand.

### 9.4. Simulating Failed Migrations and Recovery

A test can intentionally seed a legacy row violating a soon-to-be-added constraint, run the migration, and verify:

1. The migration **fails explicitly**, without falsely recording "success."
2. Original data is neither deleted nor altered uncontrollably.
3. Schema/history/invalid indexes are inspected post-failure.
4. A documented data-fix or roll-forward path exists; rerunning does not duplicate side effects.

**PostgreSQL supports transactional DDL for many statements**, but not every migration has the same rollback scope. Statements running outside transactions (e.g., **CREATE INDEX CONCURRENTLY**) can leave invalid objects or intermediate state. Never treat "Flyway failed" as proof the database reverted cleanly in every case.

## 10. Rolling Deployments: Application and Schema Compatibility

### 10.1. Two-Version Application Matrix

Suppose application **A1** still writes **quantity INTEGER**, while **A2** supports **quantity_bigint BIGINT**. During a rolling deploy, A1 and A2 may run side-by-side:

| Schema | App A1 (Old) | App A2 (New) | Notes |
|---|---|---|---|
| Only quantity INTEGER | Works | Works only if A2 still supports old path | Do not enable new reader too early |
| Both quantity and nullable quantity_bigint | Works | Can dual-read/write | Expand phase, must maintain sync |
| quantity_bigint backfilled, both write paths synced | Works | Works | Safe milestone for cutover |
| Only quantity_bigint remains, quantity dropped | **May fail** | Works | Safe only after A1 leaves the fleet |

This is not an automatic guarantee of compatibility; test against actual app builds and schemas. For instance, if A1 runs **INSERT INTO reservations VALUES(...)** without an explicit column list, merely adding a nullable column breaks the INSERT due to column count mismatch. SQL writers should list columns explicitly and be tested during expand.

### 10.2. Deployment Ordering for New Constraints

When adding status **EXPIRED**, the current DB CHECK permits only **PENDING, RESERVED, CANCELLED**:

~~~sql
-- Conceptual: replace existing constraint with version allowing EXPIRED.
ALTER TABLE reservations
    DROP CONSTRAINT chk_reservations_status;

ALTER TABLE reservations
    ADD CONSTRAINT chk_reservations_status
    CHECK (
        status IN ('PENDING', 'RESERVED', 'CANCELLED', 'EXPIRED')
    );
~~~

The new app **must not start writing EXPIRED before the schema accepts it**. Conversely, if the old app has enum logic that does not recognize EXPIRED and reads new rows, it may fail converting to a Java enum.

Sequence:

1. Expand the DB to permit the new status.
2. Deploy readers/writers able to handle both old and new statuses (possibly in two steps so readers precede writers).
3. Enable writing the new status after verifying compatibility.
4. Monitor consumers, batch jobs, and other APIs reading the field.

**A successful CHECK migration does not prove every consumer of the new data is compatible.** Cross-system integration/contract tests remain necessary when multiple services exist.

### 10.3. Indexes Do Not Bypass Backward Compatibility Checks

Creating a new index generally does **not alter row structure**. It is usually safer than dropping a column, yet still carries operational cost:

- Increased I/O, WAL, and CPU/disk usage during build.
- Can affect write queries and query plans after analyze.
- Risks locking/invalid indexes if deployed improperly.
- If the new index is UNIQUE, it alters the **permitted dataset**, which can cause legacy apps to hit duplicate violations.

Therefore, never assume every **CREATE INDEX** is a "performance-only, always-safe" change.

### 10.4. Checkpoints Before Destructive Migrations

Before **DROP COLUMN**, incompatible **ALTER TYPE**, or adding **NOT NULL**, answer:

- How many old application instances are still running?
- Are any Kafka consumers or batch jobs using the old schema?
- Are long-running transactions or background tasks touching the old column?
- Will the migration scan/rewrite the table or block writes?
- Have backups/PITR and recovery plans been evaluated?
- If deployment fails, can the application roll back without rolling back the database?

**The contract phase** should come only after verifying these dependencies, not just after unit tests in a single app repository pass.

## 11. Distinguishing Failures Across Layers When Integration Tests Fail

| Symptom | Likely Layer | First Check |
|---|---|---|
| **relation "reservations" does not exist** | Migration/schema/`search_path` | Flyway history, JDBC URL, `current_schema()` |
| **column "expires_at" does not exist** | Migration unapplied, new app mapping deployed too early | Target schema and deploy order |
| **duplicate key value violates unique constraint** | PostgreSQL UNIQUE | Duplicate payload, fixture, retry/concurrency, unique definition |
| **violates foreign key constraint** | PostgreSQL FK | Parent row committed yet? Seed/cleanup order |
| **violates check constraint** | PostgreSQL CHECK | Domain value, conversion, CHECK NULL semantics |
| **null value violates not-null constraint** | DB NOT NULL or ORM sending explicit NULL | Was DB DEFAULT bypassed? |
| **invalid input syntax for type uuid** | PostgreSQL cast/JDBC binding | Legacy value, mapping, converter |
| **numeric field overflow** | DB type/precision/scale | New value range, rounding, units |
| **cannot cast type ...** | SQL migration TYPE USING | Needs transformation rule and legacy value check |
| **Flyway checksum mismatch** | Migration history/versioning | Was an applied script edited? |
| **CREATE INDEX CONCURRENTLY cannot run inside a transaction block** | Migration execution mode | Separate non-transactional migration properly |
| **Slow query after adding index** | Query plan/stats/workload | EXPLAIN, ANALYZE stats, cardinality, selectivity |
| **Connection refused** | Testcontainers/DB lifecycle | Is container running? Which JDBC URL is cached in Spring context? |
| **Timeout on ALTER TABLE** | Lock/long transaction/rewrite | `pg_stat_activity`, lock waits, migration plan |
| **H2 green, PostgreSQL red** | Dialect/type/constraint differences | Use PostgreSQL Testcontainers for critical tests |

**Do not diagnose root cause from HTTP 500 alone.** Trace the request to JDBC SQLState, constraint name, migration version, and transaction state. Logs should aid investigation without leaking credentials or personal data into CI artifacts.

### 11.1. Reading Constraint Names Identifies the Violated Invariant

For example, when PostgreSQL reports a UNIQUE violation:

~~~text
ERROR: duplicate key value violates unique constraint
       "uq_reservations_order"
~~~

Meaningful constraint names distinguish duplicate orders from FK/quantity errors. In Spring JDBC/JPA, exceptions are translated into the **DataAccessException** hierarchy; depending on context, SQLState/constraint names reside in nested causes.

**Never expose raw SQL exceptions in HTTP responses to end users.** Map business-meaningful errors to safe HTTP statuses/codes while keeping sufficient detail in server logs/traces.

### 11.2. Failed Migrations and Rerun Safety

With migrations having non-transactional side effects, rerunning may hit **relation/index already exists** or partially backfilled data. Before retrying:

1. Inspect real database catalog and data state.
2. Determine how far the script progressed.
3. Decide whether to roll back, drop invalid objects, or roll forward.
4. Inspect Flyway history and checksums.
5. Re-test against an environment clone before applying to production.

**IF NOT EXISTS** is not a silver bullet: it can make a migration silently skip an existing object with **the wrong definition**. Always verify structure, not just existence.

## 12. Fixture and Transaction Strategies for Migration Tests

### 12.1. Given Data Must Expose the Right Defect

A UNIQUE test should insert **two reservations with the same order_id** while keeping all other fields valid. An FK test should use a fresh orderId and valid quantity, with an intentionally absent SKU. An INTEGER-to-BIGINT conversion test should include boundary values and NULL if the old schema permitted it.

~~~text
Given: stock SKU-IT-7 available=3
When:  INSERT reservation orderId=ORD-IT-7, quantity=1
Then:  row is persisted and status defaults to PENDING

Given: stock SKU-IT-7 available=3
       reservation ORD-IT-7 already exists
When:  INSERT a second time with same orderId and other columns valid
Then:  PostgreSQL rejects UNIQUE
       count(orderId=ORD-IT-7)=1
~~~

Avoid creating a single fixture with invalid data in multiple columns and expecting tests to distinguish each constraint's exception; if the DB hits a different first error than expected, tests become brittle and hard to diagnose.

### 12.2. Cleanup Must Not Break Parallel Tests

With a shared Testcontainers DB:

- Use unique prefixes and UUIDs for SKU/orderId/test run.
- Delete **child rows before parent rows** per foreign keys.
- Never run **TRUNCATE stock CASCADE** on a shared DB during parallel runs.
- Stop/drain Kafka consumers before cleaning up state the consumer might still write to.
- For batched backfills, isolate a dedicated database/schema or namespace per experiment.

When testing a **unique race**, two requests must intentionally share **the same business key** within **one scenario**; other scenarios must use distinct keys.

### 12.3. Test-Managed Transactions and Aborted Transaction Errors

In JUnit with Spring TestContext, slices such as **@DataJpaTest** typically open a test transaction and roll it back after each method. This is handy for quick fixtures, yet:

- **flush** sends SQL without committing.
- Queries inside the same transaction see uncommitted changes.
- A PostgreSQL transaction experiencing a SQL error cannot execute normal queries until rolled back.
- HTTP requests through a RANDOM_PORT server or Kafka consumers run in different transactions; JUnit rollback will not clean up their side effects.

When writing tests to prove **constraints and commits**, choose explicit transaction boundaries. For instance, section 8 omits **@Transactional** on test methods so JdbcTemplate autocommit executes independent statements. To test deferred constraints at commit, explicitly open a transaction, create the condition, and assert failure at **commit** rather than assuming failure at INSERT.

### 12.4. Never Clean the Whole Schema with Flyway Clean on Shared Data

**Flyway clean** drops objects in managed schemas, causing data loss. It is appropriate only when:

- The database/schema exclusively belongs to a single test or job.
- Operators have guaranteed it cannot point to shared staging/production.
- Clean is explicitly enabled with guardrails.

Never use clean to "fix" a failed migration on a shared database. Provision a fresh database/container/schema per CI job and destroy it per test lifecycle.

## 13. Integrating Schema Migrations with API, ORM, and Messaging

### 13.1. JPA/Hibernate Mappings Must Keep Pace with Real Schemas

Suppose an entity is:

~~~java
@Entity
@Table(name = "reservations")
class Reservation {
    @Id
    @Column(name = "reservation_id")
    private UUID id;

    @Column(name = "order_id", nullable = false)
    private String orderId;

    @Column(name = "status", nullable = false)
    private String status;

    // ...
}
~~~

When the DB adds nullable **expires_at**, the old entity does not need to read that column and can keep running. When the DB converts **order_id** from VARCHAR to UUID or drops an old column, **String orderId** mappings and old SQL may break.

Thus, **Hibernate validation checks only part of the picture**, and does not prove data backfills or all consumers are compatible. In JPA environments, consider:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
~~~

So migrations own schema changes while Hibernate validates entity mapping compatibility. **Never use ddl-auto=update** as a production migration tool: it does not substitute for reviewing locks, backfills, constraints, indexes, and compatibility.

### 13.2. Default Values Across ORM, JDBC, and API

Suppose an entity initializes:

~~~java
private String status = "PENDING";
~~~

If the service explicitly passes **PENDING**, API tests through Hibernate can pass even if the DB lacks **DEFAULT 'PENDING'**. Yet a batch job or Kafka consumer running direct SQL omitting status will write NULL or fail NOT NULL.

Therefore, two separate pieces of evidence are required:

- **Application integration:** controller/service/ORM produces the business-expected status.
- **Schema integration:** JDBC INSERT omitting the column receives the right default in PostgreSQL.

One test cannot substitute for the other when multiple write paths exist.

### 13.3. Data Shared Over Kafka Must Evolve Schemas Gradually

Inventory Service may persist a reservation and emit an event:

~~~json
{
  "eventId": "EVT-001",
  "orderId": "ORD-101",
  "reservationStatus": "PENDING",
  "quantity": 2
}
~~~

When the database shifts **order_id VARCHAR → order_uuid UUID**, the event contract does not have to change simultaneously. You can:

1. Expand the DB with the new order_uuid.
2. Maintain mapping between legacy orderId and orderUuid in the service.
3. During transition, emit **orderUuid** alongside **orderId** for legacy consumers if versioning contracts allow.
4. Upgrade consumers to understand both old and new forms.
5. Retire the legacy field only once the whole system has migrated and API/event versioning permits.

**Never equate a database column rename with an automatic event field rename.** Serializers/schema registries/consumers hold separate contracts. Tests must observe actual events and receiver DB state when messaging is in scope.

### 13.4. Outbox and Constraints Must Share the Same Transaction Boundary

With transactional outbox:

~~~text
POST /v1/reservations
    → Spring @Transactional service
         → UPDATE stock
         → INSERT reservation
         → INSERT outbox_event
    → COMMIT PostgreSQL
    → Outbox publisher reads row and sends to Kafka
    → Consumer processes event, writes inbox/dedup
~~~

When adding a new UNIQUE constraint on reservations or changing **order_id**'s type, verify:

- When reservation INSERT is rejected by UNIQUE/CHECK, does the transaction roll back **outbox_event**?
- Does the event payload match consumer schemas/formats?
- Can the publisher read outbox rows with the new column type?
- Does retrying the same eventId avoid duplicate consumer processing?
- After cutover, do legacy apps/consumers still receive required events?

A green database migration does not prove Kafka integration is green. Still, a migration can break messaging by altering columns that publishers/consumers rely on, so **schema testing and messaging integration must connect via suitable evidence**.

## 14. Running Migration Tests in Gradle and CI

### 14.1. Tiering Suites

| Tier | Reference Command/Components | When to Run | What Is Verified |
|---|---|---|---|
| Unit tests | **./gradlew test** | Fast PR feedback | Domain validation, mappers, logic without DB |
| Schema integration | **./gradlew integrationTest** or custom suite | Every PR altering schema/important app code | Flyway + real PostgreSQL, constraints/defaults/indexes/types |
| Upgrade migration tests | CI job using old schema version + legacy fixtures | When adding/dropping/altering columns or constraints | Backfill, data preservation, compatibility |
| Service integration | @SpringBootTest + PostgreSQL container | PR/deploy gate | API → service → DB, transactions, error mapping |
| Messaging integration | Kafka + DB Testcontainers | Critical async flows | Outbox/inbox, idempotency, message contracts |
| Performance/migration rehearsal | Sanitized data copy, representative environment | Before large migrations | Locks, table rewrites, index builds, query plans |

**Gradle Test tasks and JVM Test Suites** can organize an **integrationTest** task. Adding a custom task **does not make check run it automatically**; CI must invoke the right task or configure **check.dependsOn(integrationTest)** per project policy.

### 14.2. Conceptual Pipeline Example

~~~mermaid
flowchart TD
    PR[Pull request] --> U[Unit tests]
    U --> M[Schema migration from empty DB]
    M --> C[PostgreSQL constraint/default/index tests]
    C --> Q{Potentially incompatible schema change?}
    Q -->|Yes| L[Upgrade tests from old schema + legacy rows]
    Q -->|No| S[Service integration tests]
    L --> S
    S --> K[Messaging contract/consumer tests if relevant]
    K --> G[Gate: build artifacts + reports]
~~~

Not every change needs a full large-database rehearsal on every PR, yet **every important migration needs at least real-DB verification**, and high-risk changes like ALTER TYPE, ADD NOT NULL, or UNIQUE on existing data require upgrade-path tests.

### 14.3. Environment Conditions for CI

- CI runners have an allowed container runtime and sufficient RAM/CPU/disk for PostgreSQL Testcontainers.
- PostgreSQL images are pinned by exact version/digest rather than uncontrolled **latest**.
- JDBC URL, port, and credentials come **dynamically** from the container; never hardcode developer machine ports.
- Flyway/Liquibase runs under the right profile; verify **flyway_schema_history** and ensure no unintended embedded DB is used.
- Fixtures are isolated across jobs and test classes; cleanup respects FKs and async consumers.
- Dedicated test databases/schemas are used, never pointing accidentally to staging or production.
- Builds fail when migrations/tests fail; never enable **ignoreFailures** on critical gates.
- Archive JUnit XML, migration logs, PostgreSQL logs on error, root SQLState/constraint names, and test run identifiers.

### 14.4. Correct Schema Tests Are Not Migration Performance Tests

A container with 10 rows proves an **ALTER TABLE** is syntactically valid. It **does not** tell you:

- How long an ALTER TYPE rewriting a 500-million-row table will take.
- How much disk/WAL `CREATE INDEX CONCURRENTLY` needs under production workload.
- Whether long-running transactions will block the migration from acquiring locks in time.
- Whether post-migration query plans suit real data distributions.

For major migrations, rehearse on **data simulating representative volume/distribution** or a sanitized copy per policy. Reports should record table size, lock wait time, scan/index build duration, PostgreSQL version, and rollback/roll-forward plans.

### 14.5. Schema Drift and Reproducible Environments

In a fresh CI job, migration history must match the commit's source code. If a developer manually edited the local schema, the app may run locally and fail in CI. Always:

1. Run migrations on a clean database reproducibly.
2. Never mix Hibernate auto-updated schemas with versioned migrations.
3. Use test configurations closely matching production drivers/dialects/migrations.
4. Check version/description/checksum in history.
5. With multiple schemas or tenants, test against the exact target schema/`search_path` rather than assuming `public`.

For organizations sharing a database across multiple services, enforce **schema ownership** and inter-team migration contracts. No service should drop a column used by another without checking dependencies.

## 15. Anti-Patterns and Fixes

| Anti-Pattern | Why Wrong / Risky | Proper Practice |
|---|---|---|
| "We use @NotNull, so DB NOT NULL is unnecessary" | Other consumers/batch jobs bypass Java validation | DB constraints + HTTP validation |
| "Having UNIQUE makes retries idempotent" | Unique throws an error instead of returning old result | Idempotency contract and concurrency handling |
| "Adding an FK makes PostgreSQL auto-index the child" | FKs do not automatically index referencing columns | Create index when workload needs it and weigh write cost |
| "Index everything for fast queries" | Wastes storage, hurts write throughput, planner may skip | Design from query plans and data |
| "CREATE INDEX CONCURRENTLY is just a normal ALTER" | Cannot run inside a transaction block | Non-transactional migration and invalid-index handling |
| "DEFAULT fixes every NULL" | Explicit NULL bypasses DEFAULT | NOT NULL + backfill + writer compatibility |
| "Java constructor default proves DB default" | ORM may send explicit values | JDBC INSERT omitting column and check row |
| "CHECK(quantity>0) blocks NULL" | UNKNOWN evaluates permissively | Add NOT NULL |
| "Cast VARCHAR to UUID directly" | Legacy strings may not be UUIDs, mappings can break | Profile data, expand/backfill/cutover |
| "ALTER TYPE doesn't affect live traffic" | Can lock, scan/rewrite, break old apps | Analyze workload, multi-phase migration |
| "Deployed V1 has a bug, so edit V1" | Checksum/history drift | Add a new migration and control state |
| "Green migration on empty DB is enough" | Legacy data can break migration | Upgrade-path tests with old fixtures |
| "Index exists means query uses Index Scan" | Planner chooses by cost and statistics | EXPLAIN on representative workload |
| "H2 tests prove PostgreSQL behavior" | Different engine, dialect, schema semantics | PostgreSQL Testcontainers |
| "save() returning an entity means SQL committed" | ORM may defer flush/commit | Verify transaction boundary and post-commit DB state |
| "JUnit @Transactional guarantees server rollback" | Different transaction scope | Fixture cleanup and independent connections/transactions |
| "@DirtiesContext clears DB data" | Only evicts ApplicationContext | Clean DB/schema explicitly |
| "Flyway clean resets every DB" | Risk of wiping non-test data | Use only on exclusive disposable test DBs/schemas |
| "New app passes, so old app still runs" | Rolling deploy shares schema across two versions | Compatibility matrix and contract tests |
| "DB schema change makes Kafka events compatible" | Event contracts have independent versioning | Messaging integration, dual-fields/readers |

## 16. Practical Exercises

### Exercise A — Designing Constraints and Test Suite

A payment API stores:

~~~text
payment_id UUID
external_request_id VARCHAR(100)
account_id UUID
amount NUMERIC(14,2)
status VARCHAR(20)
created_at TIMESTAMPTZ
~~~

Rules:

- Each **external_request_id** must be unique.
- **amount > 0**.
- **account_id** must reference an existing account.
- Initial status is **PENDING**.
- created_at is supplied by the database when omitted on INSERT.

Tasks:

1. Write **CREATE TABLE** with appropriate PRIMARY KEY, UNIQUE, FK, NOT NULL, CHECK, and DEFAULT.
2. Create at least **six JUnit integration cases** on PostgreSQL Testcontainers: valid data, duplicate key, missing account, amount=0, explicit NULL, omitted default.
3. For each negative case, craft a fixture violating **only one** constraint.
4. Re-read the database after errors to prove no partial records exist.
5. Explain why running the same tests against a mock repository does not prove PostgreSQL FK/UNIQUE/CHECK enforcement.

### Exercise B — Indexes for Two Different Workloads

Workload:

~~~sql
-- Query 1: fetch the 20 most recent orders for a customer.
SELECT id, created_at
FROM orders
WHERE customer_id = :customerId
ORDER BY created_at DESC, id DESC
LIMIT 20;

-- Query 2: find PENDING orders nearing expiration.
SELECT id, expires_at
FROM orders
WHERE status = 'PENDING'
  AND expires_at <= :deadline
ORDER BY expires_at ASC
LIMIT 100;
~~~

Propose suitable indexes for each query; if using a partial index for PENDING, analyze when PostgreSQL can or cannot choose the index. Note costs on INSERT/UPDATE and how to evaluate with **EXPLAIN (ANALYZE, BUFFERS)** on representative data.

**Passing criteria:** Do not just say "index every WHERE column"; address equality, range, ORDER BY, LIMIT, data skew, and write volume.

### Exercise C — Distinguishing Defaults from Explicit NULL

A table has:

~~~sql
status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
~~~

Predict the outcome of:

~~~sql
INSERT INTO tasks(task_id) VALUES ('T-1');

INSERT INTO tasks(task_id, status)
VALUES ('T-2', DEFAULT);

INSERT INTO tasks(task_id, status)
VALUES ('T-3', NULL);
~~~

Assume **tasks(task_id, status)** has a valid schema and task_id is unique. Write an integration test on real PostgreSQL to confirm the outcome, then explain why a Java entity with field initializer **status="PENDING"** does not prove the DB DEFAULT exists.

### Exercise D — Converting `amount_cents BIGINT` to `NUMERIC`

Legacy app stored **amount_cents BIGINT**; new app wants **amount NUMERIC(14,2)**. The table already contains:

~~~text
payment A: amount_cents = 125
payment B: amount_cents = 1
payment C: amount_cents = 0
payment D: amount_cents = very large legacy value
~~~

Tasks:

1. Define the conversion rule (1/100) and valid bounds.
2. Design expand/backfill/verify/contract with dual-write during rolling deploy.
3. Pick boundary fixtures to test precision/scale and overflow.
4. Propose reconciliation SQL after backfill and row-count checks.
5. Explain why **ALTER TYPE USING amount_cents::numeric** alone is wrong in units.

### Exercise E — Converting Text `orderId` to UUID

A table contains `order_id`:

~~~text
ORD-001
ORD-002
5a421333-9789-4a16-9a98-c9d7e0b9778c
ORD-003
~~~

The new app needs **order_uuid UUID** to join with Order Service, which holds an authoritative mapping table between legacy codes and UUIDs.

Design:

- Expand by adding nullable order_uuid.
- Backfill from the authoritative mapping; report unmatched rows.
- Dual-write and verify no old writers create rows missing order_uuid.
- Validate mapping uniqueness and consistency.
- Cutover readers, then contract when ready.

**Question:** Why does generating random UUIDs for unmapped rows corrupt business data even though the database accepts UUIDs?

### Exercise F — Investigating CI Migration Failures

A CI job hits three separate errors:

1. **relation does not exist** when running JPA repository tests.
2. **CREATE INDEX CONCURRENTLY cannot run inside a transaction block**.
3. **duplicate key value violates unique constraint** after adding UNIQUE to a legacy table.

Outline a separate diagnostic plan for each:

- (1) datasource/schema/Flyway profile/history and migration order.
- (2) migration execution mode, PostgreSQL constraints, and cleaning up invalid indexes after failed builds.
- (3) preflight duplicate check, business-driven cleanup/backfill before adding unique, then verifying retry.

Do not "solve" any of these three using **@DirtiesContext** or by editing previously applied migration files.

### Exercise G — Connecting Migrations with Kafka and Rollbacks

Inventory Service persists **reservation** and **outbox_event** in one transaction; a publisher sends events to Kafka. A migration changes **order_id** to **order_uuid**.

Sketch Given–When–Then flows for:

- Valid reservation request: DB saves reservation/outbox properly, Kafka receives event.
- Duplicate orderId triggering constraint: no new outbox created and stock not decremented twice.
- Legacy consumer reading only text orderId: keeps working during dual-field phase, or has an explicit version contract.
- Message retry: does not duplicate reservation/inbox writes.

Identify which cases need PostgreSQL Testcontainers, which need a real Kafka broker, and why asserting only HTTP responses is insufficient.

## 17. Schema Migration and Integration Test Review Checklist

- [ ] Clearly separate **constraints**, **indexes**, **defaults**, and **type conversions** by responsibility.
- [ ] PK/UNIQUE, FK, NOT NULL, CHECK reflect true invariants, including NULL and whitespace semantics.
- [ ] Write negative scenarios violating each constraint individually.
- [ ] Test UNIQUE under concurrency when business keys can arrive from multiple requests/consumers.
- [ ] For FKs, evaluate child-side indexes per workload instead of assuming FKs auto-create indexes.
- [ ] Indexes are chosen for WHERE/JOIN/ORDER BY and measured on representative data.
- [ ] Never write tests forcing the planner to use Index Scan on a handful of rows.
- [ ] Partial indexes have accurately scoped predicates and never replace table-wide uniqueness when required.
- [ ] CREATE INDEX CONCURRENTLY runs outside transactions with a plan for handling invalid indexes.
- [ ] DEFAULTs are verified using INSERTs **omitting columns** or SQL DEFAULT, not just JPA initializers.
- [ ] Explicit NULL, blank text, and omitted fields are understood and tested distinctly.
- [ ] `created_at`/TIMESTAMPTZ timestamps have clear timezone and `now()` semantics.
- [ ] Legacy data is profiled prior to ALTER TYPE/NOT NULL/UNIQUE.
- [ ] Conversions (INTEGER/BIGINT, cents/NUMERIC, VARCHAR/UUID, TIMESTAMP/TIMESTAMPTZ) preserve semantic meaning.
- [ ] Leading zeros, timezones, and canonical mappings are not lost during backfills.
- [ ] Potentially destructive migrations have an **expand/backfill/verify/cutover/contract** plan and old/new app compatibility matrix.
- [ ] Both **fresh installation** and **upgrade path** tests with legacy fixtures exist for high-risk changes.
- [ ] Migrations have consistent versions/checksums; deployed scripts and Flyway history are never manually altered.
- [ ] Flyway/Liquibase runs for real on PostgreSQL Testcontainers matching target driver/major version.
- [ ] Spring ORM mappings/schemas are validated without relying on auto `ddl-auto=update`.
- [ ] JUnit tests verify SQL state post-transaction without confusing flush with commit or first-level cache.
- [ ] Test-managed transaction rollback is never used to infer side effects in HTTP servers or separate consumers.
- [ ] Fixtures use dedicated IDs, clean up in FK order, and never delete other jobs' data.
- [ ] Spring TestContext cache and PostgreSQL container lifecycles align, preventing datasources pointing to stopped containers.
- [ ] When outbox/Kafka is present, payload compatibility, transaction boundaries, idempotency, and consumer state are verified.
- [ ] CI provides a container runtime, proper Gradle/JUnit suites, migration logs/JUnit reports, and failing gates on constraint violations.
- [ ] For large-data migrations, locks/index builds/table rewrites are rehearsed with a matching recovery plan.
- [ ] Test conclusions state exact **evidence scope**, never treating an empty-DB migration pass as safety across all production data.

**Key Takeaway:** **Constraints** define permitted data states, **indexes** accelerate workload access, **default values** supply values when INSERT omits columns, and **type conversions** alter how data is represented and interpreted. A safe migration preserves **historical data**, **compatibility across application versions**, and **real PostgreSQL behavior**. Verify using **JUnit, Spring TestContext, and Testcontainers**, re-read database state after both success and failure scenarios, and organize fixtures and CI with strong isolation so any discrepancy leaves clear evidence.
