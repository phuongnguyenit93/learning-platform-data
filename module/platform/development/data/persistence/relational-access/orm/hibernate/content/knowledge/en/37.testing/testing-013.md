# Cross-Checking Results via Independent SQL When Real Constraints Must Be Verified in Hibernate ORM

## 1. Why Inspect the Database with an Independent SQL Query?

An order-creation service:

~~~java
PurchaseOrder order = orderService.create(command);
assertNotNull(order.getId());
assertEquals("DRAFT", order.getStatus());
~~~

passes its test. Yet that only shows the Java object holds the expected ID and status. It does not prove:

- The row was actually written to the database.
- The foreign key points to the right Customer.
- The Order and Customer belong to the same organization.
- A UNIQUE constraint prevents duplicate order numbers.
- A database trigger or default value executed.
- Whether another native SQL writer could insert invalid data.
- That Hibernate-generated queries and independent database queries return identical results.

In certain situations, verifying outcomes using the exact repository/mapping under test creates a **closed verification loop**. If a mapping is broken identically on both write and read paths, the test can still pass.

For instance, code writes `organization_id = 7` yet an association mapping reads the wrong column, or a repository query accidentally omits a tenant predicate. Calling the same entity/repository within the persistence context may let the first-level cache return the old object without issuing SQL. The test assumes the database saved properly without ever checking actual stored state.

An independent SQL query via JDBC/`JdbcTemplate` can inspect rows and constraints directly in the database:

~~~sql
SELECT
    o.id,
    o.organization_id,
    o.customer_id,
    c.organization_id AS customer_organization_id,
    o.order_number,
    o.status
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.id = :orderId;
~~~

The result can be checked against the business invariant:

~~~text
order.organization_id = customer.organization_id
~~~

This is the purpose of **independent SQL cross-checking**: verifying data was saved by the database and constraints are enforced per contract, through a read path independent of the mapping/query under test.

### Learning Objectives

After this lesson, you can:

1. Distinguish assertions on entities in the persistence context from assertions on real rows.
2. Explain why `flush()`, `clear()`, `refresh()`, and commits carry different meanings.
3. Use JDBC/`JdbcTemplate` to inspect data directly.
4. Write independent SQL to cross-check foreign keys, business keys, tenants, and soft deletes.
5. Verify UNIQUE, CHECK, FK, triggers, defaults, generated columns, and precision.
6. Confirm native SQL/bulk DML updated the exact intended rows.
7. Uncover mapping, association, and query bugs masked by the first-level cache.
8. Separate data bugs from transaction visibility or isolation bugs.
9. Inspect SQLSTATE/constraint metadata without depending on fragile error messages.
10. Design fixtures and integration tests against the real production database.
11. Avoid having verification SQL repeat the ORM's wrong assumptions verbatim.
12. Choose a cross-checking depth commensurate with test risk and cost.

Examples use Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Data JPA, Spring JDBC, PostgreSQL, and Testcontainers. Specific SQL must be adjusted to match your project's production database.

## 2. ORM Assertions and Database Assertions Prove Two Different Things

| Verification approach | What it proves | Limitations |
|---|---|---|
| Asserting on newly created object | Domain method/state in memory | May not be flushed; does not prove DB |
| Calling getters on managed entity | Current state in persistence context | May not have emitted SQL |
| Calling repository query | ORM/repository behavior | May hit cache or share wrong mapping |
| Flushing then reading via new entity | ORM write and read via separate context | Still relies on Hibernate mapping on read path |
| Independent JDBC query | Direct row values/SQL joins in DB | Must control SQL and transaction visibility explicitly |
| Querying database catalogs | Declared constraints/indexes/triggers/policies | Runtime enforcement still needs testing separately |
| Attempting invalid writes | Database enforces constraint | Must run on exact engine and independent transaction |

### 2.1. Not Every Test Needs Independent SQL

A unit test for a domain method:

~~~java
order.cancel();
assertEquals(OrderStatus.CANCELLED, order.getStatus());
~~~

may only need to check object state. No JDBC is needed if the question is purely a domain transition.

Independent SQL is helpful when the question is:

- Did Hibernate write the right columns?
- Does the database genuinely block cross-tenant relationships?
- Did the trigger write the audit row?
- Did native SQL affect the exact intended row set?
- Does post-commit data satisfy invariants?

### 2.2. Independent SQL Does Not Replace Business Assertions

SQL can confirm `status = 'DRAFT'`, yet cannot prove the user was authorized to create the order. Application authorization still requires testing at the service/API boundary.

### 2.3. Two Complementary Verification Paths

~~~text
Application command
      |
      v
Domain + Hibernate write
      |
      v
Database constraints / triggers
      |
      +----------------------+
      |                      |
      v                      v
ORM read assertion     Independent SQL assertion
      |                      |
      +----------+-----------+
                 |
                 v
         Business invariant
~~~

ORM assertions confirm the application contract. SQL assertions verify database state via an independent read path.

## 3. First-Level Cache Can Let Tests "Re-Read" Without Reading the Database

Hibernate's Session/EntityManager maintains a persistence context (first-level cache). A managed entity is indexed by entity type and identifier.

Example:

~~~java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class, orderId);

order.setStatus("CONFIRMED");

PurchaseOrder again = entityManager.find(
    PurchaseOrder.class, orderId);

assertSame(order, again);
assertEquals("CONFIRMED", again.getStatus());
~~~

The second `find()` may simply return the same Java object without emitting a SELECT. The assertion never checks the database.

### 3.1. Modifying an Object Does Not Guarantee It Was Written

~~~java
order.setStatus("CONFIRMED");
assertEquals("CONFIRMED", order.getStatus());
~~~

Dirty checking emits SQL only on flush. If the transaction rolls back, the database retains no change.

### 3.2. Repository Queries May Also Fail to Prove Complete Object State

A JPQL query may execute SQL to retrieve IDs while Hibernate reuses already-managed entity instances. Those instances' properties may reflect pre-existing context state. Hence a list query returning right IDs does not prove every scalar field matches the current DB row.

### 3.3. Reading via JDBC Bypasses the Identity Map

~~~java
String status = jdbcTemplate.queryForObject(
    "select status from purchase_orders where id = ?",
    String.class,
    orderId
);
~~~

JDBC queries execute SQL directly through the DataSource without asking Hibernate for L1 instances. It is a straightforward way to verify row values.

## 4. Distinguishing flush, clear, refresh, and commit

These APIs are often conflated when writing tests.

| Operation | Effect | Commits transaction? |
|---|---|---|
| `entityManager.flush()` | Syncs pending persistence-context changes to DB within transaction | No |
| `entityManager.clear()` | Detaches all managed entities | No |
| `entityManager.detach(entity)` | Detaches one entity | No |
| `entityManager.refresh(entity)` | Reloads entity state from database | No |
| `transaction.commit()` | Finishes transaction and makes changes durable per DB semantics | Yes |
| Opening new transaction/context | Reads under another transaction/persistence context | Depends on new transaction |

### 4.1. flush() Forces SQL to Send, Yet Is Not Durable

~~~java
order.setStatus("CONFIRMED");
entityManager.flush();
~~~

After flush, Hibernate has sent the UPDATE within the current transaction. A JDBC query on the **same connection/transaction** sees that change. Yet if the transaction rolls back, the row reverts to its prior state.

### 4.2. clear() Prevents Reading Stale Entities from L1

~~~java
entityManager.flush();
entityManager.clear();
~~~

After `clear()`, a subsequent `find()` cannot return the old managed instance from L1. Still, it reads through Hibernate mappings; when verifying physical columns or triggers, an independent JDBC query can be more suitable.

### 4.3. clear() Before flush() Can Lose Pending Changes

~~~java
order.setStatus("CONFIRMED");
entityManager.clear(); // Entity detached prior to flush.
~~~

Unflushed changes may never be written. When verifying recently modified data, flush first and clear second.

### 4.4. refresh() Is Not Equivalent to Independent SQL

~~~java
entityManager.refresh(order);
~~~

Refresh instructs the provider to reload entity state, yet still relies on Hibernate mappings and can impact collection/lock semantics. It does not independently verify triggers, columns, joins, or constraints.

### 4.5. Commit Establishes a Clearer Durability Boundary

When tests must prove data is visible to other transactions, commit the write transaction and open a new read transaction. A JDBC query inside the write transaction does not prove other transactions see committed data.

## 5. An Independent JDBC Query via JdbcTemplate

Spring JDBC can share the same DataSource as JPA:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderSqlVerifier {
    private final JdbcTemplate jdbcTemplate;

    public OrderSqlVerifier(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public OrderRowSnapshot findSnapshot(Long id) {
        return jdbcTemplate.queryForObject("""
            SELECT id, organization_id, customer_id,
                   order_number, status, total_amount
            FROM purchase_orders
            WHERE id = ?
            """,
            (rs, rowNum) -> new OrderRowSnapshot(
                rs.getLong("id"),
                rs.getLong("organization_id"),
                rs.getLong("customer_id"),
                rs.getString("order_number"),
                rs.getString("status"),
                rs.getBigDecimal("total_amount")
            ),
            id
        );
    }
}
~~~

Verification DTO:

~~~java
public record OrderRowSnapshot(
    Long id,
    Long organizationId,
    Long customerId,
    String orderNumber,
    String status,
    BigDecimal totalAmount
) {}
~~~

This read path is independent of entity mappings, though it still uses the same DataSource/connection infrastructure. Remember Spring can bind `JdbcTemplate` into the active managed transaction if one is open.

### 5.1. Parameter Binding

Always use `?` or named parameters:

~~~java
jdbcTemplate.queryForObject(
    "select status from purchase_orders where id = ?",
    String.class,
    id
);
~~~

Never concatenate IDs or input strings into SQL strings. Test code should preserve safe habits rather than testing patterns vulnerable to SQL injection.

### 5.2. RowMapper Must Map Explicitly

`RowMapper` should extract only the columns under verification. Never reuse Hibernate's entity mapper in the verification path, as that defeats assertion independence.

### 5.3. Independent SQL Can Use NamedParameterJdbcTemplate

~~~java
MapSqlParameterSource params =
    new MapSqlParameterSource()
        .addValue("orderId", orderId)
        .addValue("organizationId", organizationId);

List<Map<String, Object>> rows =
    namedParameterJdbcTemplate.queryForList("""
        SELECT id, organization_id, status
        FROM purchase_orders
        WHERE id = :orderId
          AND organization_id = :organizationId
        """, params);
~~~

Named parameters make multi-condition queries easier to read and avoid parameter-order mistakes.

## 6. Cross-Checking Relationships with an Independent JOIN

Suppose an Order must reference a Customer in the same organization. SQL:

~~~sql
SELECT
    o.id AS order_id,
    o.organization_id AS order_org_id,
    o.customer_id,
    c.id AS customer_id_found,
    c.organization_id AS customer_org_id
FROM purchase_orders o
LEFT JOIN customers c
    ON c.id = o.customer_id
WHERE o.id = :orderId;
~~~

Assertions:

~~~java
assertEquals(snapshot.orderOrganizationId(),
             snapshot.customerOrganizationId());
assertEquals(snapshot.customerId(),
             snapshot.joinedCustomerId());
~~~

### 6.1. Why LEFT JOIN?

`LEFT JOIN` preserves the Order even when the Customer is missing. With `INNER JOIN`, an orphaned Order vanishes from the result set and the test sees only "no row," making it hard to tell a missing Order from a missing Customer.

### 6.2. Detecting Orphan Rows

~~~sql
SELECT o.id, o.customer_id
FROM purchase_orders o
LEFT JOIN customers c ON c.id = o.customer_id
WHERE c.id IS NULL;
~~~

The result must be empty if `customer_id` is mandatory and FKs are expected to hold. This data-audit query is helpful for migrations/legacy cleanup.

### 6.3. Detecting Cross-Organization References

~~~sql
SELECT
    o.id,
    o.organization_id AS order_org,
    c.organization_id AS customer_org
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.organization_id <> c.organization_id;
~~~

The result must be empty. This query verifies the invariant directly without relying on how Hibernate maps the association.

### 6.4. Checking the Entire Graph

For Order → Customer, OrderItem → Order, OrderItem → Product, Shipment → Warehouse, write individual queries or join queries covering every edge's predicates. Never inspect only the root Order and infer the whole graph is valid.

## 7. Cross-Checking Business Keys and Uniqueness

A business key is often unique per organization:

~~~sql
UNIQUE (organization_id, order_number)
~~~

Check for duplicates:

~~~sql
SELECT organization_id, order_number, COUNT(*) AS row_count
FROM purchase_orders
GROUP BY organization_id, order_number
HAVING COUNT(*) > 1;
~~~

The result must be empty when business rules require uniqueness across all rows.

### 7.1. When Codes Are Unique Only Across Active Rows

With soft delete:

~~~sql
SELECT organization_id, order_number, COUNT(*) AS row_count
FROM purchase_orders
WHERE deleted_at IS NULL
GROUP BY organization_id, order_number
HAVING COUNT(*) > 1;
~~~

Verification must match the business key's exact scope. If a unique constraint spans the whole table yet tests only check active rows, duplicates among deleted rows go unnoticed.

### 7.2. Testing Constraints by Deliberately Inserting Duplicates

~~~java
assertThrows(DataIntegrityViolationException.class, () ->
    jdbcTemplate.update("""
        INSERT INTO purchase_orders(
            organization_id, customer_id, order_number,
            status, created_at, total_amount, version
        ) VALUES (?, ?, ?, 'DRAFT', CURRENT_TIMESTAMP, 10.00, 0)
        """,
        organizationId, customerId, existingOrderNumber
    )
);
~~~

This is an independent database constraint test. Run against the real schema and engine holding the real constraint; running on H2 proves only that H2 rejected it.

### 7.3. Pre-Insert Uniqueness Checks Do Not Replace Constraints

Application code:

~~~java
if (!repository.existsByOrganizationIdAndOrderNumber(orgId, number)) {
    repository.save(order);
}
~~~

does not guard against two concurrent transactions. Verification SQL must test real races/constraints whenever uniqueness matters.

## 8. Cross-Checking Composite Foreign Keys via SQL

With schema:

~~~sql
FOREIGN KEY (organization_id, customer_id)
REFERENCES customers(organization_id, id)
~~~

An invalid INSERT:

~~~sql
INSERT INTO purchase_orders(
    organization_id, customer_id, order_number,
    status, created_at, total_amount, version
)
VALUES (
    7, 82, 'SO-CROSS',
    'DRAFT', CURRENT_TIMESTAMP, 10.00, 0
);
~~~

If Customer 82 belongs to organization 8, the database must reject it.

### 8.1. Distinguish Application Guards from Database Guards

Constructors can reject:

~~~java
if (!orderOrgId.equals(customer.getOrganizationId())) {
    throw new IllegalArgumentException();
}
~~~

That is a domain check. To prove the FK, tests must deliberately bypass constructors/services via JDBC or native SQL.

### 8.2. Constraint Violations Must Roll Back

An FK-violating statement should not be caught and the transaction continued as normal. PostgreSQL normally marks the transaction aborted after a statement error; roll back the transaction or use explicitly designed savepoint handling.

### 8.3. Checking Data After the Constraint Exists

Constraints can be created `NOT VALID` in migrations or omitted in one environment. Cross-check with:

~~~sql
SELECT o.id
FROM purchase_orders o
LEFT JOIN customers c
  ON c.organization_id = o.organization_id
 AND c.id = o.customer_id
WHERE c.id IS NULL;
~~~

The result must be empty. This query catches both orphans and organization mismatches under the composite key.

## 9. Checking CHECK Constraints and Out-of-Domain Data

Examples:

~~~sql
CHECK (total_amount >= 0)
CHECK (quantity > 0)
CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED'))
~~~

Cross-check SQL:

~~~sql
SELECT id, total_amount
FROM purchase_orders
WHERE total_amount < 0;
~~~

~~~sql
SELECT id, status
FROM purchase_orders
WHERE status NOT IN ('DRAFT', 'CONFIRMED', 'CANCELLED');
~~~

### 9.1. NULL Semantics

In SQL, CHECK expressions evaluating to TRUE or UNKNOWN may pass depending on database semantics; `CHECK (quantity > 0)` does not replace `quantity NOT NULL`. If quantity is required, declare NOT NULL as well.

### 9.2. Check Nulls and Out-of-Range Separately

~~~sql
SELECT COUNT(*)
FROM order_items
WHERE quantity IS NULL OR quantity <= 0;
~~~

This is a data audit. Constraints enforce at write time while audit queries verify existing rows; both complement each other.

### 9.3. Constraint Tests Must Not Assert Only Exceptions

After deliberately attempting an invalid insert, verify the transaction rolled back and no invalid row remains in the database. If the test transaction aborted, re-read in a fresh transaction.

## 10. Cross-Checking Soft Deletes

Soft delete typically uses `deleted_at` or boolean `is_deleted`. Example:

~~~sql
UPDATE purchase_orders
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = :orderId;
~~~

Check:

~~~sql
SELECT id, deleted_at
FROM purchase_orders
WHERE id = :orderId;
~~~

### 10.1. Entity State May Differ from Database State

After bulk/native UPDATE, a managed entity may still hold `deletedAt = null` in L1. An independent JDBC query in the same transaction sees the new value if running on the same transaction/connection after the statement.

### 10.2. Counting Active vs. Deleted Rows

~~~sql
SELECT
    COUNT(*) FILTER (WHERE deleted_at IS NULL) AS active_count,
    COUNT(*) FILTER (WHERE deleted_at IS NOT NULL) AS deleted_count
FROM purchase_orders
WHERE organization_id = :orgId;
~~~

This uses PostgreSQL syntax. For portable SQL, use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`. Test native aggregates on the target database.

### 10.3. Soft Delete Does Not Mean Physical Delete

~~~sql
SELECT COUNT(*)
FROM purchase_orders
WHERE id = :orderId;
~~~

can still return 1 after soft delete. When active-filtered repositories return empty, independent SQL confirms the row remains with `deleted_at` populated.

### 10.4. Checking Active Unique Keys

If business permits reusing `order_number` after soft delete, check for duplicate active rows and test inserts/restores per partial unique index rules. A query counting all rows indiscriminately cannot verify partial uniqueness.

## 11. Cross-Checking Generated Values and Database Defaults

Table:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_number TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

After persist/flush:

~~~java
entityManager.persist(order);
entityManager.flush();
~~~

Direct read:

~~~java
OffsetDateTime createdAt = jdbcTemplate.queryForObject(
    "select created_at from purchase_orders where id = ?",
    OffsetDateTime.class,
    order.getId()
);
~~~

### 11.1. Verifying True Database Defaults

If Hibernate sent `created_at` because the entity held a value, the DB default was bypassed. To test the default, INSERT via JDBC **omitting `created_at`**:

~~~sql
INSERT INTO purchase_orders(order_number)
VALUES ('SO-DEFAULT')
RETURNING id, created_at;
~~~

`RETURNING` is PostgreSQL-specific. Use `GeneratedKeyHolder`/JDBC or re-query by key if compatible with your database/driver.

### 11.2. Checking Triggers

If a trigger mutates status or creates an audit row, query both the main table and audit table directly after INSERT/UPDATE. Never assert only in-memory entity fields, since triggers run inside the database.

### 11.3. Generated Values May Require Refresh

Hibernate may need generated-value mappings or explicit refresh to sync object state after triggers/defaults. Independent SQL separates:

- DB wrote the right value yet the entity has not refreshed.
- Hibernate wrote a value different from expected.
- The trigger/default did not run.

## 12. Cross-Checking Timestamps, Timezones, and Precision

On PostgreSQL:

~~~sql
SELECT
    created_at,
    created_at AT TIME ZONE 'UTC' AS created_at_utc
FROM purchase_orders
WHERE id = :id;
~~~

### 12.1. Compare per Contract

If a `timestamptz` column stores an instant, tests should compare equivalent `Instant`s instead of relying on session-timezone display strings.

### 12.2. Precision

Databases may store microseconds while Java `Instant` holds nanoseconds. Writing:

~~~java
Instant value = Instant.parse(
    "2026-11-15T10:20:30.123456789Z");
~~~

may read back rounded/truncated to column precision. Independent SQL reveals what the database actually stored.

### 12.3. Decimals

~~~sql
SELECT total_amount,
       scale(total_amount) AS stored_scale
FROM purchase_orders
WHERE id = :id;
~~~

`scale()` is a PostgreSQL function. For portable tests, read `BigDecimal` and verify `scale()`/`compareTo` per contract. Never use `equals` when scale is not part of semantics.

### 12.4. Do Not Compare Formatted Text Instead of Values

Timestamps, numerics, and UUIDs serialize differently across tools. Read typed JDBC values where possible; if comparing raw strings, normalize format and timezone before asserting.

## 13. Verifying Native SQL and Bulk DML

A service using Hibernate bulk update:

~~~java
int updated = entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    where o.organizationId = :orgId
      and o.status = 'DRAFT'
    """)
    .setParameter("status", "CONFIRMED")
    .setParameter("orgId", organizationId)
    .executeUpdate();
~~~

Direct cross-check:

~~~sql
SELECT id, status
FROM purchase_orders
WHERE organization_id = :orgId
  AND status = 'CONFIRMED';
~~~

### 13.1. Affected Row Count Is Not Enough

`updated == 10` indicates 10 rows were affected per statement semantics. It does not prove they were the exact 10 intended Orders. Independent SQL can verify the set of IDs or post-update state conditions.

### 13.2. Bulk DML Can Bypass Entity Callbacks

JPQL bulk updates do not run individual entity lifecycles like normal dirty checking. If an audit field is populated only in `@PreUpdate`, bulk updates may skip updating it. Cross-checking audit columns via SQL catches this.

### 13.3. Native SQL Can Bypass Hibernate Filters

If native SQL omits an organization predicate, Session filters do not inject it automatically. Cross-check the affected row set to verify the query touched only the intended scope.

### 13.4. L1 May Be Stale After Bulk Updates

After bulk DML, managed entities can hold old state. Do not assert using stale getters; use proper clear/refresh or independent JDBC queries. If clearing, flush pending changes beforehand.

## 14. Verifying Triggers and Audit Tables

Suppose a database trigger records history:

~~~sql
CREATE TABLE order_audit (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    old_status VARCHAR(30),
    new_status VARCHAR(30),
    changed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

After update:

~~~sql
UPDATE purchase_orders
SET status = 'CONFIRMED'
WHERE id = :id;
~~~

Cross-check:

~~~sql
SELECT old_status, new_status, changed_at
FROM order_audit
WHERE order_id = :id
ORDER BY id DESC
LIMIT 1;
~~~

### 14.1. Confirming Exactly One Audit Event

~~~sql
SELECT COUNT(*)
FROM order_audit
WHERE order_id = :id
  AND new_status = 'CONFIRMED';
~~~

If triggers must create one row per status transition, tests must account for transaction retries/duplicates and trigger timing.

### 14.2. Hibernate Callbacks Differ from Database Triggers

`@PostUpdate` runs along the ORM lifecycle; triggers run per database statement. JDBC/native writers fire DB triggers without firing JPA callbacks. Independent SQL is the proper way to verify trigger behavior.

### 14.3. Transaction Rollback

If a trigger writes audits in the same transaction and that transaction rolls back, audit rows also roll back. Tests must inspect both the main table and audit table after rollback in a fresh transaction.

## 15. Verifying UNIQUE and FK Constraints Actually Exist in the Schema

Auditing data alone does not prove constraints are declared. If the database happens to have zero duplicates today, a missing UNIQUE constraint goes unnoticed.

Inspect catalog/schema metadata too.

### 15.1. PostgreSQL: Constraints

~~~sql
SELECT
    conname,
    contype,
    pg_get_constraintdef(oid) AS definition,
    convalidated
FROM pg_constraint
WHERE conrelid = 'purchase_orders'::regclass
ORDER BY conname;
~~~

Common `contype` values:

- `p`: primary key.
- `u`: unique.
- `f`: foreign key.
- `c`: check.

`convalidated` indicates whether the constraint is validated per PostgreSQL status.

### 15.2. PostgreSQL: Indexes

~~~sql
SELECT
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = current_schema()
  AND tablename = 'purchase_orders'
ORDER BY indexname;
~~~

For partial indexes, `indexdef` displays the predicate. Migration integration tests can assert index names/definitions.

### 15.3. PostgreSQL: Triggers

~~~sql
SELECT
    trigger_name,
    event_manipulation,
    action_timing,
    action_statement
FROM information_schema.triggers
WHERE event_object_table = 'purchase_orders';
~~~

### 15.4. Catalog Assertions and Runtime Assertions Are Separate

Catalogs confirm a constraint/index/trigger is declared. Actual invalid insert/update tests confirm the database enforces it at runtime. Both are useful for critical constraints.

## 16. Independent SQL Must Be Independent in Assumptions, Not Just API

A common test pitfall:

1. A Hibernate query is buggy because it forgot the organization predicate.
2. A JDBC query copies that exact buggy WHERE clause.
3. Both return matching results.
4. The test passes while the invariant remains broken.

A strong SQL assertion starts from the **business invariant**, never by copying query implementation.

### 16.1. Same-Organization Invariant Example

Business rule:

~~~text
Every Order and its referenced Customer must belong to the same organization.
~~~

Verification SQL:

~~~sql
SELECT COUNT(*)
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.organization_id <> c.organization_id;
~~~

Expect count = 0.

### 16.2. Total Amount Invariant Example

If `totalAmount` must equal the sum of line totals:

~~~sql
SELECT
    o.id,
    o.total_amount,
    COALESCE(SUM(i.quantity * i.unit_price), 0) AS computed_total
FROM purchase_orders o
LEFT JOIN order_items i ON i.order_id = o.id
WHERE o.id = :id
GROUP BY o.id, o.total_amount;
~~~

This independently checks Java calculations. If discounts, taxes, shipping, or rounding follow special rules, SQL must match the **exact contract** or check a valid subset invariant. Never write a naive SQL sum and treat it as source of truth when domain rules are richer.

### 16.3. Avoid Tautological Assertions

If both the service and the SQL assertion share a helper `calculateTotal()`, the test is not independent. For critical financial rules, use independently derived input/output fixtures and check rows/ledgers/aggregates against the contract.

## 17. Cross-Checking Aggregates and Calculations

Example: Order's total quantity must equal the sum of line quantities:

~~~sql
SELECT
    o.id,
    o.total_quantity,
    COALESCE(SUM(i.quantity), 0) AS actual_quantity
FROM purchase_orders o
LEFT JOIN order_items i ON i.order_id = o.id
WHERE o.id = :orderId
GROUP BY o.id, o.total_quantity;
~~~

### 17.1. Multi-Table JOINs Can Multiply Sums

Joining both Items and Shipments simultaneously can repeat each Item per Shipment, inflating `SUM(i.quantity)`. Cross-check queries should:

- Aggregate each child table separately.
- Use subqueries/CTEs per association.
- Or aggregate joining one child set at a time.

Example:

~~~sql
WITH item_totals AS (
    SELECT order_id, SUM(quantity) AS total_quantity
    FROM order_items
    GROUP BY order_id
),
shipment_totals AS (
    SELECT order_id, COUNT(*) AS shipment_count
    FROM shipments
    GROUP BY order_id
)
SELECT
    o.id,
    COALESCE(i.total_quantity, 0) AS total_quantity,
    COALESCE(s.shipment_count, 0) AS shipment_count
FROM purchase_orders o
LEFT JOIN item_totals i ON i.order_id = o.id
LEFT JOIN shipment_totals s ON s.order_id = o.id
WHERE o.id = :orderId;
~~~

### 17.2. NULL and COALESCE

`SUM` over zero rows typically returns NULL. When business semantics dictate 0, use `COALESCE`. Never use `COALESCE` to hide missing mandatory data; distinguish whether absence means zero or a violation.

### 17.3. Rounding

SQL NUMERIC arithmetic and Java `BigDecimal` can diverge if one side scales/rounds earlier. Financial cross-checks must specify scale, rounding mode, and rounding points per line/order.

## 18. Multi-Tenant Data Cross-Checking

A query:

~~~sql
SELECT
    o.id,
    o.organization_id,
    c.organization_id AS customer_org
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.organization_id = :orgId;
~~~

checks data inside a specific organization.

### 18.1. Database-Wide Cross-Check

~~~sql
SELECT o.id
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.organization_id <> c.organization_id;
~~~

Useful for migrations, audits, and global constraint checks.

### 18.2. Do Not Inspect Only Rows Returned by Repositories

Tenant-filtered repositories skip wrong-tenant rows. Table-wide SQL detects cross-tenant records that repository queries would never surface.

### 18.3. RLS Affects SQL Verifiers

If PostgreSQL RLS is active and tests run under the app role, SQL verifiers may also see only tenant-scoped rows. That is right for testing runtime isolation, yet for table-wide audits use a dedicated controlled test role with appropriate privileges; never use superuser to test RLS enforcement.

### 18.4. Separate Two Test Objectives

- Runtime role: prove users/tenants cannot read or write outside scope.
- Audit/admin test role: verify database-wide invariants, constraints, and historical data.

Never use one role alone and claim both objectives were tested.

## 19. Cross-Checking Soft Deletes and Related Data

An invariant might state:

> Never create a new Order for a soft-deleted Customer.

SQL checking existing data:

~~~sql
SELECT o.id, o.customer_id
FROM purchase_orders o
JOIN customers c
  ON c.id = o.customer_id
 AND c.organization_id = o.organization_id
WHERE c.deleted_at IS NOT NULL
  AND o.created_at >= :policyStart;
~~~

This query finds Orders created after policy enforcement that reference a deleted Customer.

### 19.1. Clarify Temporal Semantics

If a Customer was deleted today yet an Order was created last year, that relationship may be valid. Compare `created_at` and `deleted_at` per exact business rules; do not naively demand every Order always point to a currently active Customer.

### 19.2. Constraints Do Not Easily Enforce State in Another Table

FKs only check row existence/referenced keys. They do not check `customers.deleted_at IS NULL`. Enforcing across all writers may require triggers, an alternative schema model, or locked transaction logic. Independent SQL verifies the invariant post-workflow.

### 19.3. Restore

When restoring a Customer, check business keys/relationships and related rows. Restoring a Customer does not imply all historical Orders become valid in current workflows automatically.

## 20. Cross-Checking Optimistic Locking and Versions

Entity:

~~~java
@Version
private long version;
~~~

After update:

~~~sql
SELECT id, status, version
FROM purchase_orders
WHERE id = :id;
~~~

### 20.1. Check Version Increments

When an update succeeds through Hibernate, the version normally bumps per provider strategy. Assert the DB value after flush/commit, not merely the entity field before flush.

### 20.2. Check Stale Updates

1. T1 and T2 load the same row/version.
2. T1 updates/commits.
3. T2 attempts update/flush.
4. T2 must receive an optimistic conflict.
5. A JDBC query in a fresh transaction confirms only T1's update persisted.

### 20.3. Bulk DML May Not Bump Version Automatically

Bulk JPQL/native UPDATE skips normal entity dirty checking. If version must increment, design the query explicitly:

~~~sql
UPDATE purchase_orders
SET status = :status,
    version = version + 1
WHERE id = :id
  AND organization_id = :orgId
  AND version = :expectedVersion;
~~~

Verify row count and new version via independent SQL.

## 21. Cross-Checking Transaction Rollbacks

A test:

~~~java
@Transactional
@Test
void rollbackDoesNotPersistOrder() {
    PurchaseOrder order = repository.save(newOrder());
    entityManager.flush();

    assertNotNull(order.getId());
}
~~~

If the test framework rolls back the transaction after the method, SQL queries inside that same transaction still see the row. That **does not prove the row committed**.

### 21.1. Reading in a Fresh Transaction

To test rollback/commit visibility, separate the write transaction and read transaction cleanly:

~~~text
T1: INSERT -> FLUSH -> ROLLBACK
T2: SELECT -> row absent
~~~

or:

~~~text
T1: INSERT -> FLUSH -> COMMIT
T2: SELECT -> row visible
~~~

### 21.2. Spring TransactionTemplate

~~~java
Long id = transactionTemplate.execute(status -> {
    PurchaseOrder order = repository.save(newOrder());
    entityManager.flush();
    return order.getId();
});

Integer count = transactionTemplate.execute(status ->
    jdbcTemplate.queryForObject(
        "select count(*) from purchase_orders where id = ?",
        Integer.class,
        id
    )
);
~~~

This assumes the first `TransactionTemplate` commits cleanly when its callback ends normally. The second executes in a separate transaction. Ensure `EntityManager`/`JdbcTemplate` bind to the right transaction manager/DataSource.

### 21.3. Intentional Rollback Test

~~~java
transactionTemplate.executeWithoutResult(status -> {
    jdbcTemplate.update(
        "insert into audit_probe(id) values (?)",
        probeId
    );
    status.setRollbackOnly();
});

Integer count = jdbcTemplate.queryForObject(
    "select count(*) from audit_probe where id = ?",
    Integer.class,
    probeId
);
assertEquals(0, count);
~~~

### 21.4. Never Query in the Same Transaction and Call It a Commit Assertion

A SELECT in the same transaction observes its own uncommitted writes. It does not prove other transactions are permitted to see the row.

## 22. Isolation and Snapshots When Cross-Checking

A test using two connections:

~~~text
T1: UPDATE order status
T2: SELECT order status
T1: COMMIT
T2: SELECT again
~~~

What T2 sees depends on isolation and statement timing.

### 22.1. READ COMMITTED

In PostgreSQL, each READ COMMITTED statement sees a fresh snapshot. T2 misses the update before commit, then sees it on the SELECT after commit.

### 22.2. REPEATABLE READ

Transaction T2 may keep reading from the snapshot established at its first statement. Independent SQL inside the same T2 will not necessarily see newer state.

### 22.3. Post-Commit Cross-Checking Should Use a Fresh Transaction

If verifying committed state, open a new transaction with matching isolation. Never use a stale-snapshot transaction to conclude data was not saved.

### 22.4. Read Replicas

If the application reads from replicas with replication lag, an SQL verifier hitting a read replica right after primary commit may miss the row. Test write/read consistency against primary or wait per replication mechanisms; never confuse lag with failed persistence.

## 23. Independent SQL for Pagination and Ordering

A repository returning a Page:

~~~java
Page<PurchaseOrder> page =
    repository.findByOrganizationId(
        organizationId,
        PageRequest.of(0, 20,
            Sort.by(DESC, "createdAt").and(
                Sort.by(DESC, "id")
            )
        )
    );
~~~

Cross-check SQL:

~~~sql
SELECT id, created_at
FROM purchase_orders
WHERE organization_id = :orgId
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 0;
~~~

### 23.1. Stable Order

Include ID as a tie-breaker to prevent non-deterministic ordering when multiple rows share timestamps.

### 23.2. Count Query

~~~sql
SELECT COUNT(*)
FROM purchase_orders
WHERE organization_id = :orgId;
~~~

Compare `totalElements` against Page metadata. When repositories join to-many relations, verify count queries handle duplicate roots and `DISTINCT` semantics properly.

### 23.3. Never Copy Hibernate's Exact Query

Write verification SQL independently from the expected scope/order. Copying generated SQL and comparing against itself misses missing predicates or wrong joins.

## 24. Cross-Checking Column Mappings and Associations

Entity:

~~~java
@Column(name = "organization_id")
private Long organizationId;

@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

Independent SQL:

~~~sql
SELECT
    id,
    organization_id,
    customer_id,
    status,
    total_amount
FROM purchase_orders
WHERE id = :id;
~~~

### 24.1. Check Column Names

If an annotation accidentally maps `organization_id` to another or legacy column, SQL reading the physical schema exposes unexpected values.

### 24.2. Check Association Joins

Read both `customer_id` from Order and `Customer.id` directly. If Hibernate's association returns a wrong Customer due to a bad `JoinColumn`, independent SQL separates mapping bugs from data bugs.

### 24.3. Check Nullability

A Java primitive `long` field cannot hold null, yet the database column might be nullable if the schema is wrong. JDBC `getLong()` returns 0 for SQL NULL; call `wasNull()` or use wrapper mappings to avoid mistaking NULL for 0.

~~~java
long raw = rs.getLong("organization_id");
Long organizationId = rs.wasNull() ? null : raw;
~~~

### 24.4. Check Enum Conversions

If an entity uses a converter/STRING/ORDINAL, query the raw column via SQL to confirm the real stored code. Never assert only Java enums after a converter that could be identically wrong on both read and write.

## 25. Cross-Checking Row Counts and Duplicates from JOINs

A repository query with JOIN:

~~~hql
select o
from PurchaseOrder o
join o.items i
where i.sku = :sku
~~~

can return deduplicated root entities per Hibernate semantics while SQL result rows carry duplicate root IDs when multiple Items share a SKU.

Independent SQL:

~~~sql
SELECT o.id, COUNT(i.id) AS matching_items
FROM purchase_orders o
JOIN order_items i ON i.order_id = o.id
WHERE i.sku = :sku
GROUP BY o.id;
~~~

### 25.1. Compare Root Count and Row Count

~~~sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT o.id) AS distinct_orders
FROM purchase_orders o
JOIN order_items i ON i.order_id = o.id
WHERE i.sku = :sku;
~~~

When the two counts diverge, the join produces multiple rows per Order. That may be expected, yet must be understood before pagination/counting.

### 25.2. ORM DISTINCT Does Not Alter SQL Invariants

Hibernate may deduplicate root entity instances. Independent SQL reveals actual joined rows, duplicate keys, and aggregate semantics.

## 26. Cross-Checking Data Modified by Cascade/Orphan Removal

An aggregate:

~~~java
order.getItems().remove(item);
~~~

with `orphanRemoval = true` triggers child row DELETE on flush.

SQL:

~~~sql
SELECT COUNT(*)
FROM order_items
WHERE id = :itemId;
~~~

### 26.1. Physical Delete or Soft Delete?

With `@SQLDelete`/soft-delete mappings, the row may remain with a deleted marker. SQL assertions must inspect the exact column, not just `COUNT(*)`.

### 26.2. Cascade REMOVE

Deleting an Order can cascade-delete Items per mapping/DB FK behavior. Independent SQL checks both parent and children after commit/rollback.

### 26.3. FK ON DELETE Differs from JPA Cascade

Database `ON DELETE CASCADE` executes when the parent row is physically deleted. JPA `CascadeType.REMOVE` executes via the ORM lifecycle. Bulk/native deletes can fire DB cascades without running entity callbacks. Tests must check the actual mechanism used.

## 27. Cross-Checking Multiple Invariants with CTEs

PostgreSQL CTE:

~~~sql
WITH orphan_orders AS (
    SELECT o.id
    FROM purchase_orders o
    LEFT JOIN customers c
      ON c.id = o.customer_id
     AND c.organization_id = o.organization_id
    WHERE c.id IS NULL
),
duplicate_numbers AS (
    SELECT organization_id, order_number
    FROM purchase_orders
    WHERE deleted_at IS NULL
    GROUP BY organization_id, order_number
    HAVING COUNT(*) > 1
),
negative_totals AS (
    SELECT id
    FROM purchase_orders
    WHERE total_amount < 0
)
SELECT
    (SELECT COUNT(*) FROM orphan_orders) AS orphan_count,
    (SELECT COUNT(*) FROM duplicate_numbers) AS duplicate_count,
    (SELECT COUNT(*) FROM negative_totals) AS negative_count;
~~~

### 27.1. Using CTEs in Migration Verification

After backfilling data, a CTE summarizes violation counts prior to adding FK/UNIQUE/CHECK constraints. If any count is non-zero, the migration pipeline can halt for data remediation.

### 27.2. Do Not Turn Tests into Unreadable Mega-Queries

Splitting queries by invariant gives clearer failure messages: orphans, cross-org, duplicate business keys, invalid totals. Combined CTEs suit audits/reports or migration gates.

### 27.3. Full-Dataset Audits Can Be Costly

Integration tests normally seed small datasets; production audits may need indexes, chunking, and read replicas. Never run full table scans inside every unit test.

## 28. Independent SQL When Testing Migrations

Migration adding a composite FK:

~~~sql
ALTER TABLE purchase_orders
ADD CONSTRAINT fk_order_customer_same_org
FOREIGN KEY (organization_id, customer_id)
REFERENCES customers(organization_id, id);
~~~

Migration tests need two assertion types:

1. The constraint is declared in the schema.
2. The constraint genuinely blocks violating data.

### 28.1. Catalog Assertion

~~~sql
SELECT pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conname = 'fk_order_customer_same_org';
~~~

### 28.2. Runtime Assertion

Attempt inserting an Order in organization 7 referencing a Customer in organization 8 via JDBC. Expect `DataIntegrityViolationException`/FK-violation SQLSTATE.

### 28.3. Legacy Data

Migrations may create constraints as `NOT VALID`. Catalog assertions must check `convalidated`; runtime assertions confirm new writes are enforced; data audits confirm historical rows have zero violations before validating.

### 28.4. Hibernate Validate Does Not Replace Catalog Checks

Hibernate schema validation does not verify all constraint definitions, partial index predicates, trigger bodies, or RLS policies. SQL catalog queries serve as the independent verification path for those objects.

## 29. SQLSTATE and Constraint Names When Testing Errors

PostgreSQL SQLSTATE codes:

- `23505`: `unique_violation`.
- `23503`: `foreign_key_violation`.
- `23514`: `check_violation`.
- `23502`: `not_null_violation`.

### 29.1. Do Not Assert Long Error Messages

Messages change across database versions, locales, drivers, or constraint names. When application error mapping relies on SQLSTATE, test against the real database engine and verify that exact code.

### 29.2. Constraint Names Help Map Errors

A name like `uq_orders_org_number` identifies duplicate order numbers. Since Hibernate/Spring may wrap exceptions across layers, traverse the root cause carefully.

### 29.3. Do Not Catch Every DataIntegrityViolationException as Duplicate

The error may be FK, CHECK, NOT NULL, or UNIQUE. Map only the intended constraint/SQLSTATE; handle/log others appropriately.

### 29.4. Transactions After Errors

PostgreSQL transactions normally cannot execute further queries after a statement error until rolled back. Tests must open a fresh transaction to inspect database state instead of querying inside the aborted transaction.

## 30. JDBC Verifiers Can Share a Transaction with JPA

In Spring, JPA `EntityManager` and `JdbcTemplate` can participate in the same transaction when sharing the same DataSource and properly configured transaction manager.

Example:

~~~java
@Transactional
public void updateAndVerify(Long id) {
    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class, id);
    order.confirm();

    entityManager.flush();

    String status = jdbcTemplate.queryForObject(
        "select status from purchase_orders where id = ?",
        String.class,
        id
    );

    assertEquals("CONFIRMED", status);
}
~~~

### 30.1. Same Transaction Sees Uncommitted Changes

A JDBC query running after flush in the same transaction normally sees updates written by that transaction. This verifies row-level state prior to commit.

### 30.2. Not Every Setup Automatically Shares Connections

If JPA and JDBC use separate DataSources, transaction managers, or transaction propagations, queries may run on separate connections/transactions. Inspect real wiring rather than assuming `@Transactional` alone guarantees sharing.

### 30.3. Transaction Synchronization

Spring's transaction manager binds connections/resources per thread. Never pass an `EntityManager`/JDBC Connection to another thread. Async workers need their own transactions/contexts.

### 30.4. Test Commit Visibility Using a Fresh Transaction

When proving data committed and is visible to other transactions, never query only inside the same transaction. Use `TransactionTemplate` or a service proxy to run a second transaction after the write transaction finishes.

## 31. JDBC Verifiers Must Not Depend on Hibernate Mappings

A verifier:

~~~java
public boolean orderAndCustomerShareOrganization(
        Long orderId) {
    Integer violations = jdbcTemplate.queryForObject("""
        SELECT COUNT(*)
        FROM purchase_orders o
        JOIN customers c ON c.id = o.customer_id
        WHERE o.id = ?
          AND o.organization_id <> c.organization_id
        """,
        Integer.class,
        orderId
    );
    return violations != null && violations == 0;
}
~~~

uses physical table/column names. It never calls `PurchaseOrder.getCustomer()`, nor relies on `@JoinColumn` or `EntityGraph`.

### 31.1. Keep SQL Verifiers in Tests, Not Necessarily Production

Verifiers can be test helpers under `src/test`, avoiding becoming a second production repository. This keeps verification paths independent without duplicating production data-access code unnecessarily.

### 31.2. If Sharing a Production Helper

If a SQL verifier is used in both production and tests, tests may merely prove the helper behaves consistently with itself. For critical invariants, keep direct SQL assertions or an independent test to avoid circular verification.

### 31.3. Keep Verification SQL Readable

A concise, clearly named query like `findOrderStorageSnapshot` is usually better than a generic abstraction covering all tests. Avoid test frameworks generating obscure SQL that is hard to audit.

## 32. Comparing ORM Results Against Independent SQL Results

Example:

~~~java
PurchaseOrder order = repository
    .findByIdAndOrganizationId(orderId, organizationId)
    .orElseThrow();

entityManager.flush();

OrderRowSnapshot stored =
    sqlVerifier.findSnapshot(orderId);

assertEquals(order.getId(), stored.id());
assertEquals(order.getOrganizationId(), stored.organizationId());
assertEquals(order.getCustomerId(), stored.customerId());
assertEquals(order.getOrderNumber(), stored.orderNumber());
assertEquals(order.getStatus(), stored.status());
assertEquals(0, order.getTotalAmount()
    .compareTo(stored.totalAmount()));
~~~

### 32.1. Note That ORM Entities Might Already Have Mutated

Here the object is compared to the database row post-flush within the same transaction. That fits when proving Hibernate wrote the exact state. If triggers alter a field, the entity may not have refreshed yet; expectations must distinguish DB-generated state from in-memory state.

### 32.2. Do Not Compare Fields with Differing Semantics

Examples:

- `Instant` nanoseconds vs. timestamp microseconds.
- `BigDecimal` scale.
- Java enum vs. DB code.
- Boolean vs. integer flag.
- Java UUID vs. JDBC type representation.

Normalize per contract before comparing.

### 32.3. Compare Associations via FK Values

When verifying a persisted association, comparing `customer_id` and composite organization IDs in SQL suffices. Loading the entire `Customer` entity via Hibernate is unnecessary.

## 33. Cross-Checking Generated IDs and Sequences

After:

~~~java
entityManager.persist(order);
entityManager.flush();
Long id = order.getId();
~~~

JDBC:

~~~java
Integer count = jdbcTemplate.queryForObject(
    "select count(*) from purchase_orders where id = ?",
    Integer.class,
    id
);
assertEquals(1, count);
~~~

### 33.1. Do Not Assume Contiguous Sequences

Sequences/identities can gap due to rollbacks, caching, or allocation. Verify row existence at the generated ID rather than asserting the next ID equals previous + 1.

### 33.2. Sequence State Is a Separate Check

To inspect generators, query sequence metadata using database-specific syntax; do not deduce sequence state solely from persisted IDs. Sequences may be cached/allocated in blocks by Hibernate generators.

### 33.3. Assigned IDs

When the application assigns UUIDs, SQL verifiers confirm the exact UUID was written. Test generators/application code separately if UUIDs require specific formats/versions/namespaces.

## 34. Cross-Checking Against Database Views or Materialized Views

A system with a summary view:

~~~sql
CREATE VIEW active_order_totals AS
SELECT organization_id, COUNT(*) AS order_count,
       SUM(total_amount) AS total_amount
FROM purchase_orders
WHERE deleted_at IS NULL
GROUP BY organization_id;
~~~

Tests can compare:

1. Repository query results.
2. Direct SQL results from the view.
3. Independent aggregates from the base table.

### 34.1. Views Are Separate Read Models

If views serve reporting, querying the view verifies its mapping and permissions. Aggregating the base table checks whether the view definition itself is accurate.

### 34.2. Materialized Views Have Refresh Semantics

Materialized views can remain stale until `REFRESH`. Tests must invoke refreshes per workflow or test eventual consistency; never expect instant updates like ordinary views.

### 34.3. View Security

PostgreSQL view owner/`security_invoker` behavior and RLS can alter visible data. Test using the exact database role.

## 35. Cross-Checking Multi-Query Consistency with SQL

A service performs:

1. Query Order.
2. Query Items.
3. Update Shipment.

Independent SQL can inspect post-commit:

~~~sql
SELECT
    o.id,
    o.total_amount,
    COUNT(i.id) AS item_count,
    COALESCE(SUM(i.quantity), 0) AS total_quantity
FROM purchase_orders o
LEFT JOIN order_items i ON i.order_id = o.id
WHERE o.id = :id
GROUP BY o.id, o.total_amount;
~~~

### 35.1. Run After Commit

When a service executes multiple statements in a transaction, reading post-commit in a fresh transaction confirms the final state visible to other callers per isolation.

### 35.2. Different Snapshots Within One Transaction

Under READ COMMITTED, statements can observe different snapshots. When business requires cross-table invariants at commit, verify with post-commit aggregate queries or suitable constraints/triggers.

### 35.3. Do Not Confuse Final-Query Validity with All-Time Invariants

A post-commit query verifies state at read time. It does not prove no race window occurred earlier. Concurrency tests must coordinate independent transactions.

## 36. Cross-Checking Concurrency Across Two Transactions

Example of two requests creating the same business key:

~~~text
T1: SELECT check order_number SO-001 -> absent
T2: SELECT check order_number SO-001 -> absent
T1: INSERT SO-001 -> commit
T2: INSERT SO-001 -> UNIQUE violation
~~~

SQL verifier after both transactions:

~~~sql
SELECT organization_id, order_number, COUNT(*)
FROM purchase_orders
WHERE organization_id = :orgId
  AND order_number = 'SO-001'
GROUP BY organization_id, order_number;
~~~

Expect one row with count = 1.

### 36.1. Never Share One Connection for Both Transactions

Both transactions must use two independent connections/EntityManagers. Sharing a thread-bound EntityManager does not simulate concurrency.

### 36.2. Coordinate Races with Barriers/Latches

Synchronize both workers right after the check-before-insert step to force the race deliberately. Use timeouts so tests never hang.

### 36.3. Cross-Check Final State with JDBC

Once both transactions finish, open a fresh read transaction to count rows and confirm only one key exists.

### 36.4. Test Database Must Match Production Engine

Unique conflicts, lock waits, and SQLSTATE differ between H2 and PostgreSQL. Whenever correctness depends on concurrency, run on the target DB.

## 37. Testing Data After Rollback and Exceptions

When an insert violates an FK:

1. The statement throws an exception.
2. The transaction is marked rollback-only/aborted.
3. The test must roll back.
4. A new transaction reads back row counts.

Example:

~~~java
assertThrows(RuntimeException.class, () ->
    transactionTemplate.executeWithoutResult(status -> {
        jdbcTemplate.update(
            "insert into purchase_orders(...) values (...)"
        );
    })
);

Integer count = transactionTemplate.execute(status ->
    jdbcTemplate.queryForObject(
        "select count(*) from purchase_orders where order_number = ?",
        Integer.class,
        "SO-INVALID"
    )
);
assertEquals(0, count);
~~~

This is a skeleton; use real INSERT statements and project exception types. When Spring's transaction manager wraps exceptions, assert the appropriate root cause/SQLSTATE.

### 37.1. Do Not Keep Reading Inside a Failed Transaction

PostgreSQL aborted transactions after constraint errors normally forbid further SELECTs until rollback. Verification queries must run after rollback, never right after the failing statement inside the same transaction.

### 37.2. Test-Framework Rollback

A `@Transactional` test method rolling back at completion can still see data inside that same transaction. To verify rollback, use a new transaction after the test transaction ends or structure `TransactionTemplate` explicitly.

## 38. SQL Verifiers with Testcontainers

When production is PostgreSQL, independent SQL must run on PostgreSQL when verifying PostgreSQL constraint/trigger/type behavior.

~~~java
@Testcontainers
@SpringBootTest
class OrderStorageInvariantTest {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    OrderService orderService;

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Test
    void persistedOrderReferencesCustomerInSameOrganization() {
        // Arrange fixtures.
        // Call application service.
        // Flush/commit as required.

        Integer violations = jdbcTemplate.queryForObject("""
            SELECT COUNT(*)
            FROM purchase_orders o
            JOIN customers c ON c.id = o.customer_id
            WHERE o.id = ?
              AND o.organization_id <> c.organization_id
            """,
            Integer.class,
            orderId
        );

        assertEquals(0, violations);
    }
}
~~~

### 38.1. Container Version

Pin image versions to the production support matrix. Never use `latest`, which can shift tests unexpectedly when images update.

### 38.2. Migrations

Ensure Flyway/Liquibase runs against the container before tests. Hibernate `create-drop` should not replace migrations when testing production schemas.

### 38.3. ServiceConnection

`@ServiceConnection` requires a supporting Spring Boot version and matching Testcontainers integration module. Otherwise, use `@DynamicPropertySource` to supply URL/user/password.

### 38.4. RLS and Runtime Roles

When checking RLS, an SQL verifier running under the app role sees only data within policy scope. Use an auditor role for global invariant audits and the runtime role for authorization tests.

## 39. Independent SQL When Testing Upgrades from Old Schemas

A migration adding `organization_id` and a composite FK must cross-check data before/after:

~~~sql
SELECT o.id
FROM purchase_orders o
LEFT JOIN customers c
  ON c.organization_id = o.organization_id
 AND c.id = o.customer_id
WHERE c.id IS NULL;
~~~

### 39.1. Before Migration

Query legacy data to uncover Orders referencing non-existent Customers or ambiguous inferred organization mappings.

### 39.2. After Backfill

Run the cross-org/orphan query; results must be empty prior to validating the FK.

### 39.3. After Adding the Constraint

Inspect catalogs for the composite FK with exact columns/order, `convalidated = true`, and attempt inserting a violation.

### 39.4. Sample Violating Rows

Do not only assert `COUNT = 0`; on failure, pull sample IDs for diagnostics. Tests can assert counts while printing IDs in assertion failure messages.

### 39.5. Migrating Large Datasets

Table-wide SQL audits can be heavy. In migration pipelines, batch/partition or run against replicas/snapshots; evaluate performance/lock impacts separately.

## 40. Cross-Checking Database Catalogs: Useful PostgreSQL Queries

### 40.1. Inspecting Columns and Types

~~~sql
SELECT
    column_name,
    data_type,
    udt_name,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = current_schema()
  AND table_name = 'purchase_orders'
ORDER BY ordinal_position;
~~~

### 40.2. Inspecting Constraints

~~~sql
SELECT
    conname,
    contype,
    pg_get_constraintdef(oid),
    convalidated
FROM pg_constraint
WHERE conrelid = 'purchase_orders'::regclass;
~~~

### 40.3. Inspecting Indexes

~~~sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'purchase_orders';
~~~

### 40.4. Inspecting Triggers

~~~sql
SELECT trigger_name, action_timing, event_manipulation,
       action_statement
FROM information_schema.triggers
WHERE event_object_table = 'purchase_orders';
~~~

### 40.5. Inspecting RLS

~~~sql
SELECT
    c.relname,
    c.relrowsecurity,
    c.relforcerowsecurity
FROM pg_class c
WHERE c.oid = 'purchase_orders'::regclass;
~~~

Policy definitions live in `pg_policies`. These catalog queries are PostgreSQL-specific and require a role permitted to read catalog metadata.

## 41. Cross-Checking Query Behavior with EXPLAIN

Independent SQL serves two distinct goals:

- **Correctness:** are rows/relationships/constraints right?
- **Performance:** how does the database execute the query?

### 41.1. Correctness Query

~~~sql
SELECT COUNT(*)
FROM purchase_orders
WHERE organization_id = :orgId
  AND deleted_at IS NULL;
~~~

### 41.2. Performance Query

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, order_number, created_at
FROM purchase_orders
WHERE organization_id = 7
  AND deleted_at IS NULL
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

### 41.3. Do Not Assert Exact Timings in Unit Tests

Execution time fluctuates with CPU, cache, containers, concurrent load, and CI hosts. Record plans/metrics in benchmark suites, rather than failing correctness tests over a few milliseconds.

### 41.4. Tiny Test Data Cannot Prove Index Efficiency

PostgreSQL may pick a Seq Scan on a small table even with valid indexes. Performance tests need large, representative datasets.

## 42. SQL Verifiers Need Care Around Tenant Security

A verification query:

~~~sql
SELECT *
FROM purchase_orders
WHERE id = :id;
~~~

can read data across organizations if the test uses a database role bypassing RLS. That may be intentional when checking global invariants, yet does not prove runtime access policies.

### 42.1. Separate Test Roles

- `app_runtime`: permissions and RLS matching the application.
- `test_auditor`: read permissions across rows for global invariant checks, restricted to test/audit scopes.

Never run application repository tests under the auditor's broad privileges.

### 42.2. Verify Application Queries Leak No Rows

Call services/APIs as principal in organization 7, pass organization 8's ID, and verify responses disclose no data.

### 42.3. Verify Database Policies

Use `app_runtime`, set transaction-scoped organization context, and run direct SQL attempting cross-organization reads/writes. That tests RLS for real.

### 42.4. Caches Can Bypass SQL Policies

Managed entities or application cache hits may skip emitting SQL. Thus RLS tests must verify persistence context/cache boundaries too, not merely direct SELECTs.

## 43. Avoiding Brittle SQL Assertions

Fragile assertion styles:

- Exact string matching of Hibernate-generated SQL.
- Asserting specific aliases like `purchaseor1_0`.
- Asserting SELECT column order when not a contract.
- Asserting full error messages.
- Asserting contiguous sequence IDs.
- Asserting timestamp nanoseconds finer than DB precision.
- Asserting one rigid query count when Hibernate versions alter SQL strategies.

### 43.1. Assert Data and Invariants

Prefer:

- Physical columns hold exact values.
- Foreign keys join to the right rows.
- Duplicate count equals 0.
- Constraint violations are rejected.
- Row counts/affected IDs match.
- Commit/rollback visibility is right.

### 43.2. When SQL Shape Needs Checking

If SQL shape is a requirement (e.g., native queries must include partial-index predicates or tenant filters), capture SQL and verify key properties while staying resilient to unstable aliases/formatting. Execution plans need separate tests.

### 43.3. A Verifier Must Never Duplicate Implementation Logic

Derive SQL from business invariants and schema contracts. If the verifier copies the repository query verbatim, both fail identically.

## 44. Common Pitfalls and Fixes

| Symptom | Cause | Fix |
|---|---|---|
| Entity getter right yet DB row wrong | Asserted only in-memory object | Flush then JDBC query |
| Second `find()` emits no SQL | Entity already managed in L1 | Independent SQL or fresh context |
| Test sees row despite rollback | Queried in same transaction | Read in new transaction after rollback |
| JDBC query misses freshly persisted row | Unflushed or different connection/transaction | Flush and verify transaction binding |
| SQL verifier and repository both return wrong data | Copied buggy WHERE/join assumptions | Write SQL from independent invariants |
| Order joins Customer of wrong org | ID-only FK or legacy data | Composite FK + cross-org audit query |
| `INNER JOIN` misses orphans | Orphaned rows dropped from result | `LEFT JOIN` and check null parent |
| Duplicate business keys missed | Query omitted namespace/soft-delete scope | `GROUP BY` organization and predicate |
| Trigger creates no audit row | Missing trigger/migration or timing mismatch | Catalog assertion + runtime SQL test |
| Entity state differs from row after trigger | Entity unrefreshed / missing generated-value mapping | Read raw row via JDBC and inspect mapping |
| Native update affects multiple tenants | SQL omitted org predicate | Verify affected IDs and row states |
| Getters stale after bulk DML | Stale L1 | Timely clear/refresh or JDBC |
| CHECK violation missed | Nullable/UNKNOWN column or missing constraint | `NOT NULL` + catalog/runtime assertions |
| Unique violation throws at commit instead of save | Flush/deferred constraint timing | Assert transaction outcome |
| SQLSTATE test fails on H2 | Vendor codes differ | Run on exact production DB |
| Timestamp assertion off | Precision/timezone conversion | Normalize per column contract |
| Aggregate SQL inflates totals | Joining multiple collections multiplies rows | Aggregate child tables separately |
| RLS verifier misses rows | SQL ran as app role | Separate auditor role for global audits |
| RLS test fails to block cross-tenant | Ran as owner/superuser | Runtime role and transaction-local context |
| Catalog query passes yet constraint unenforced | `NOT VALID`/disabled or wrong definition | Check `convalidated` + insert violation |
| Page count query off | To-many join creates duplicates | `COUNT(DISTINCT)` or dedicated count query |
| Independent query sees stale data | Transaction snapshot/replica lag | Fresh transaction, primary, or consistency policy |
| Concurrency test fails to trigger race | Shared connection/transaction | Two transactions/connections and barrier |

## 45. Hands-On Exercises

### Exercise A — Exposing First-Level Cache Masking

1. Load an Order via `EntityManager`.
2. Change status without flushing.
3. Call `find()` again and observe identical instance.
4. Flush, query via `JdbcTemplate` inside the same transaction.
5. Clear context and reload via Hibernate.
6. Compare all three results.

### Exercise B — Cross-Checking Composite Foreign Keys

1. Seed Organizations 7 and 8.
2. Create a Customer in organization 8.
3. Call the service to create an organization 7 Order for that Customer and confirm the domain guard.
4. Insert cross-org directly via JDBC.
5. Confirm PostgreSQL FK rejects it.
6. Run an SQL `LEFT JOIN` audit confirming zero orphan/cross-org rows.

### Exercise C — Checking Unique Business Keys

1. Create two Orders sharing `order_number` in two organizations.
2. Confirm valid when business keys are org-scoped.
3. Attempt a duplicate within one organization via JDBC.
4. Confirm unique violation.
5. Query `GROUP BY`/`HAVING` to check for duplicate rows.
6. Try soft-delete/restore per partial unique policy if applicable.

### Exercise D — Triggers and Generated Values

1. Migration adds default `created_at` and an audit trigger.
2. Insert via Hibernate, flush.
3. Query raw row via JDBC.
4. Insert via JDBC omitting `created_at`.
5. Confirm DB default.
6. Update via native SQL and confirm the trigger still fires.
7. Roll back transaction and confirm no audit row exists.

### Exercise E — Transaction Visibility

1. T1 inserts/flushes an Order.
2. SQL verifier in T1 sees the row.
3. T1 rolls back.
4. T2 does not see the row.
5. Repeat with T1 committing.
6. T2 sees the row.

### Exercise F — Multi-Query Aggregates

1. Seed an Order with Items and Shipments.
2. Write a query joining both collections and observe multiplied sums.
3. Write CTEs aggregating each table separately.
4. Verify `totalQuantity`/`ShipmentCount`.
5. Compare against Java domain calculations on independent fixtures.

### Exercise G — SQLSTATE and Schema Catalogs

1. Query `pg_constraint` to inspect FK/UNIQUE/CHECK.
2. Query `pg_indexes` to inspect partial indexes.
3. Query triggers and RLS metadata.
4. Attempt inserts violating each constraint.
5. Inspect SQLSTATE/root causes.
6. Avoid asserting long locale-dependent messages.

### Exercise H — RLS and SQL Verifiers

1. Create `app_runtime` and `auditor` roles.
2. Enable RLS by organization.
3. Run queries as `app_runtime` for org 7 and org 8.
4. Attempt cross-org inserts/updates.
5. Use `auditor` to verify table-wide invariants.
6. Confirm caches/L1 do not leak across security scopes.

### Exercise I — Testcontainers and Migrations

1. Start a PostgreSQL container of the exact version.
2. Run Flyway/Liquibase from a clean schema.
3. Hibernate validates mappings.
4. Run repository/service tests.
5. Run independent SQL confirming data and constraints.
6. Run upgrades from an older migration version.

## 46. Checklist for Selecting Independent SQL

1. Is the target domain state, ORM mapping, persisted row, or database constraint?
2. Could the current assertion simply be reading a managed L1 object?
3. Were pending changes flushed before querying?
4. Does the test check within the same transaction, post-commit, or from another transaction?
5. Should the persistence context be cleared/closed?
6. Does the SQL verifier use JDBC/`JdbcTemplate` independently of entity mappings?
7. Was the query written from business invariants instead of copied from repository SQL?
8. Is `LEFT JOIN` needed to expose orphaned rows?
9. Are business keys grouped by the exact organization/namespace?
10. Do soft-delete predicates match uniqueness policies?
11. Are composite FKs checked via both catalogs and invalid inserts?
12. Are CHECK/`NOT NULL` checked separately, including NULL semantics?
13. Are triggers/defaults/generated columns verified directly in the DB?
14. Are timestamps/decimals/UUIDs compared per precision/type contract?
15. Did bulk/native DML hit the exact intended ID set?
16. Can SQL aggregates multiply rows when joining multiple collections?
17. Did the transaction abort after a constraint error?
18. Do rollback tests read from a fresh transaction?
19. Do concurrency tests have two real connections/transactions?
20. Do RLS tests use runtime and auditor roles for their respective purposes?
21. Do catalog assertions check validated constraints/index predicates/triggers?
22. Is the test database engine the production engine when verifying vendor semantics?
23. Are SQLSTATE assertions matched to the exact database version/driver?
24. Does the test accidentally depend on unstable messages, aliases, ID sequences, or overly exact timing?
25. Are table-wide SQL audits bounded in scope/cost?

## 47. Summary: Verifying Real Rows Through an Independent Read Path

~~~mermaid
flowchart TD
    A[Execute use case via Hibernate] --> B[Flush as required]
    B --> C{Which verification level?}
    C -->|Object state| D[Assert domain/entity]
    C -->|Persisted values| E[Independent JDBC SELECT]
    C -->|Relationship integrity| F[SQL JOIN / orphan / cross-scope query]
    C -->|Constraint definition| G[Database catalogs]
    C -->|Constraint enforcement| H[Attempt violating INSERT/UPDATE]
    C -->|Commit visibility| I[Fresh read transaction]
    D --> J[Compare against business invariant]
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
~~~

Principles to remember:

1. **Entity getters do not prove rows were written.** Entities can sit solely in the persistence context.
2. **`flush()` sends SQL without committing.** Reading in the same transaction checks written state; reading in a new transaction checks commit visibility.
3. **`clear()` removes managed instances from L1, while `refresh()` still reads via Hibernate mappings.** Independent JDBC queries excel at checking physical columns/joins/triggers.
4. **SQL verifiers must be independent in assumptions.** Write from business invariants rather than copying the implementation query under test.
5. **`LEFT JOIN` exposes orphans**, `GROUP BY`/`HAVING` exposes duplicate business keys, and full-organization-key `JOIN`s verify cross-scope relationships.
6. **Database constraints require two checks:** catalogs prove declarations; violating inserts/updates prove runtime enforcement.
7. **Bulk/native SQL, triggers, and database defaults must be read directly.** Entity state can be stale or ORM lifecycle callbacks skipped.
8. **Transaction rollbacks, isolation, and read replicas can shift what verifiers observe.** Pick the exact connection, transaction, and timing.
9. **Aggregate queries must prevent row multiplication.** Joining multiple to-many tables inflates sums; aggregate child relations individually when needed.
10. **SQLSTATE and constraint names carry value on the exact target engine**, while unstable error messages should be avoided.
11. **RLS and tenant scope require proper database roles.** Runtime authorization testing differs from global data auditing.
12. **Testcontainers with the production database verifies vendor-specific behavior**, migrations, native SQL, locking, and critical constraints.

Independent SQL cross-checking does not mean adding an extra SELECT to every assertion. Use it where object state or ORM reads cannot prove what matters: **what the database stored, whether relationships hold, whether constraints genuinely protect data, and whether other transactions see committed results**. An independent read path derived from invariants and executed on the right database exposes bugs that the ORM path itself can inadvertently hide.
