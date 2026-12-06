# Data Schemas and Contracts Between Applications and Storage

> **Chapter:** Schemas and Constraints  
> **Module:** DATA_PERSISTENCE_FUNDAMENTALS  
> **Context:** Designing the persistence boundary for Java applications from data structures, queries, and indexes to transactions, isolation, connection errors, schema evolution, security, backup, and performance.

## 1. Why Is a Schema a Contract, Not Just a Table Blueprint?

Suppose a Java ordering service writes a new order to the database. Initially, the `orders` table has three fields: `id`, `customer_id`, and `total`. One developer interprets `total` as **an amount in VND**, while another interprets it as **an amount in USD cents**. When a request sends `total = 100000`, both programs can write successfully, yet they interpret the monetary amount completely differently.

Similarly, if the API treats `status = "PAID"` as a valid status but the database allows any string, a script might write `status = "DONE"`; the new application has no idea how to handle it. This is an example of **a missing or inconsistent data contract**.

A **schema (data schema)** describes the entities, attributes, data types, relationships, and constraints that the storage system accepts. A **persistence contract** extends that meaning into commitments between application code and the data store: what fields mean, how reads/writes work, which conditions are enforced, when a transaction succeeds, and how legacy data is read.

A sufficiently sound design should help answer:

1. **What shape does the data take?** Tables, documents, records, fields, types, keys, relationships.
2. **What does the data mean?** Currency, timestamps, statuses, units of measure, ownership.
3. **What must never be wrong?** Invariants, unique keys, valid references, value domains.
4. **Who is allowed to read/write?** Permissions, tenant scope, auditing, and sensitive data.
5. **Which operations must happen together?** Transactions, concurrency control, consistency boundaries.
6. **Which applications depend on the schema?** Repositories, background jobs, reports, CDC, external integrations.
7. **How does it change over time?** Migrations, versioning, historical data, and recovery.

Lesson objective: after studying this, readers can **propose a data contract for a Java application, implement part of it using SQL and JDBC, distinguish responsibilities across layers, and plan safe schema changes**.

## 2. Three Perspectives on Schemas

To avoid turning storage details into business logic, it helps to distinguish three design layers:

| Perspective | Primary Question | Example with Orders |
| --- | --- | --- |
| **Conceptual** | Which entities exist and what business relationships do they have? | A customer has many orders; an order has order lines |
| **Logical** | How is the data modeled and constrained, as vendor-independently as possible? | `Order(id, customerId, status, total, lines)`, keys, uniqueness |
| **Physical** | How does the specific storage technology implement it? | PostgreSQL `UUID`, `BIGINT`, `CHECK`, B-tree index, partition |

In a document system, the logical layer might define an order and its lines as **one aggregate document**; the physical layer selects the collection, partition key, indexes, and document size limits. In a relational system, the physical layer chooses tables, foreign key constraints, and column types.

**A Java class does not have to map one-to-one to a table**, nor does a JSON object have to map one-to-one to a stored document. The domain model prioritizes behavior and business invariants; the physical schema prioritizes write/read capability, consistency control, and operations.

### 2.1. Conceptual Model Example

~~~mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_LINE : contains
    PRODUCT ||--o{ ORDER_LINE : referenced_by
    ORDER {
        uuid id PK
        uuid customer_id FK
        string status
        integer total_minor
        string currency_code
        integer version
    }
    ORDER_LINE {
        uuid order_id FK
        integer line_no
        uuid product_id FK
        integer quantity
        integer unit_price_minor
    }
~~~

This is a simplified conceptual model. To support **saving drafts with no order lines yet**, the "one or more lines" relationship is only mandatory when the order is submitted; if empty drafts need to be allowed, the contract must express state-dependent conditions rather than blindly following diagram notation.

## 3. What Parts Make Up the Contract Between Application and Storage?

A contract is not just a `CREATE TABLE` statement. It can be captured in documentation, schemas, repository interfaces, tests, and operational conventions:

| Contract Component | Content to Specify |
| --- | --- |
| **Identity** | Stable primary key, business keys, deduplication strategy |
| **Fields and types** | Name, value category, length, precision/scale, nullability |
| **Semantics** | Currency units, time zone, status meanings, canonicalization rules |
| **Relationships** | Cardinality, foreign keys, referential delete/update rules |
| **Invariants** | Positive quantities, non-negative totals, allowed statuses |
| **Reads** | Queries/filters/sorts, pagination, data freshness, result limits |
| **Writes** | Atomicity, transaction boundaries, state transition conditions, idempotency |
| **Conflicts** | Versions, locks, isolation, error codes, and retry strategy |
| **Lifecycle** | Migrations, retention, auditing, backup/restore, schema version |
| **Security** | Table/row/tenant permissions, sensitive data, traceability |

Some parts are enforced by the **database**; some by the **domain/service**; some require coordination between both. For example, "quantity must be positive" can be enforced with `CHECK (quantity > 0)` in the DB, whereas "a shipped order cannot change its address" is a more complex state-transition condition.

### 3.1. Source of Truth and Derived Copies

If order data is authoritatively stored in a transactional database while a search index or cache holds a copy, the contract must clearly state **where the source of truth lives**. A slow-updating search index must not cause the system to confirm payment based on a stale status.

When multiple services share a database, it is necessary to define **who is allowed to change the schema** and how consumers detect changes. Even when each service owns its own database, contracts still exist in API/event schemas and data synchronization rules.

## 4. Designing Meaningful Data Types, Not Just "Big Enough for Numbers"

Each column must be chosen based on its **value domain** and **usage**:

| Business Data | Example PostgreSQL Type | Notes |
| --- | --- | --- |
| Order identifier | `UUID` | Do not use row position or Java object address |
| Item quantity | `INTEGER` with `CHECK > 0` | If measured in kg, use decimal/unit instead of assuming integer |
| Money in minor units | `BIGINT` and `currency_code` | Define minor unit per currency; check for overflow |
| Decimal monetary calculations | `NUMERIC(p,s)` | Specify scale and rounding; do not use `double` for exact money |
| Event timestamp | `TIMESTAMPTZ` | Store an instant; display time zone is a separate concern |
| Status | `TEXT` + `CHECK` or appropriate type | Has transition rules and evolution versioning |
| Descriptive text | `TEXT` | Charset/collation, security, search index when needed |
| Yes/no flag | `BOOLEAN` | Avoid implicit three-state semantics if NULL is undefined |
| Write-control version | `BIGINT` | Atomically incremented on each aggregate modification |

### 4.1. Deciding Precision and Scale from Requirements

`NUMERIC(18, 2)` allows up to 18 digits total, with 2 digits after the decimal point. It **does not specify the currency** or when rounding should occur. Changing from `NUMERIC(12,2)` to `NUMERIC(18,4)` can also impact APIs, reconciliation, and historical data.

If storing integer amounts in minor units, Java's `long` typically maps well to PostgreSQL's `BIGINT`; however, you must define the **minor unit for each currency**, avoiding the assumption that every currency has two decimal places.

### 4.2. Column Names Must Avoid Ambiguity

A column named `temperature` does not state its unit; `temperature_celsius` or the pair `temperature_value`, `temperature_unit` is clearer. A `created_at` column must be defined as either **the creation time in the system** or **the time the customer performed the event**.

Good field names reduce risk, but **they do not replace constraints or contracts**. For instance, a column named `quantity_positive` can still be written with a negative number if not validated.

## 5. Relational Schema Example for Orders

The following example uses PostgreSQL and focuses on core data rules. This is a **learning sample**, not a complete e-commerce schema.

~~~sql
CREATE TABLE customers (
    id UUID PRIMARY KEY,
    email TEXT NOT NULL,
    display_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_customers_email UNIQUE (email)
);

CREATE TABLE products (
    id UUID PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL
        REFERENCES customers(id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'DRAFT',
    total_minor BIGINT NOT NULL DEFAULT 0,
    currency_code VARCHAR(3) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    submitted_at TIMESTAMPTZ,
    CONSTRAINT chk_order_status
        CHECK (status IN ('DRAFT', 'SUBMITTED', 'PAID',
                         'SHIPPED', 'CANCELLED')),
    CONSTRAINT chk_order_total
        CHECK (total_minor >= 0),
    CONSTRAINT chk_order_currency
        CHECK (currency_code ~ '^[A-Z]{3}$'),
    CONSTRAINT chk_order_version
        CHECK (version >= 0),
    CONSTRAINT chk_submitted_at
        CHECK (status = 'DRAFT' OR submitted_at IS NOT NULL)
);

CREATE TABLE order_lines (
    order_id UUID NOT NULL
        REFERENCES orders(id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id UUID NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_minor BIGINT NOT NULL
        CHECK (unit_price_minor >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

### 5.1. What the Schema Above Protects

- No two `orders` rows share the same `id`.
- An order must reference an existing customer.
- The status value must belong to a finite set.
- Total amount, version, quantity, and unit price are non-negative under current rules.
- Lines belonging to an order are identified by the pair `(order_id, line_no)`.
- If the status is other than draft, `submitted_at` must be present.

### 5.2. What the Schema Above Does **Not** Yet Protect

- The `currency_code` column is only checked for a **three-letter format**, not whether the currency code is supported by the business.
- The `UNIQUE(email)` constraint compares values according to the active type/collation behavior. If login is case-insensitive, you must design a canonical key or matching comparison strategy; do not assume `A@example.com` equals `a@example.com` by default.
- There is no simple constraint ensuring `orders.total_minor` always equals the sum of `quantity × unit_price_minor` across all order lines, because the calculation spans multiple rows/tables.
- It does not know whether the caller issuing the command is authorized.
- It does not prevent a command from jumping directly from `DRAFT → PAID` if the application bypasses the state machine.
- It does not replace a transaction when both creating an order and deducting inventory.

**Lesson:** DB constraints protect a set of explicitly expressible invariants; the domain/service must protect the rest, and invariants spanning multiple records require appropriate transaction/locking boundaries.

## 6. Primary Keys, Unique Keys, and Business Identifiers

A **primary key** uniquely identifies a record. A **business key** might be a SKU code, a public order code, or a payment request key.

| Key Type | Example | Notes |
| --- | --- | --- |
| Primary key | `orders.id` (UUID) | Used for stable linking; should not change when display names change |
| Unique business key | `products.sku` | Requires defining uniqueness scope and normalization rules |
| Composite key | `(order_id, line_no)` | Some records are identified within the context of a parent record |
| Idempotency key | `(tenant_id, request_key)` | Prevents duplicate side effects when clients retry |
| Foreign key | `order_lines.order_id` | Protects references between tables |

A display code like `ORD-2026-00123` may change its generation rules by year or sales channel; using a stable internal ID avoids coupling data to display formatting.

### 6.1. Unique Constraints and Concurrent Requests

Two requests can simultaneously check "email does not exist yet" and then both create an account. Checking upfront in the application is useful for error messages, but **does not prevent race conditions** without a unique constraint or atomic write operation.

A unique constraint in the DB is the final safeguard for the uniqueness scope it describes. The application must handle violation errors, but must not treat every unique error as "email already exists": it must know **which constraint** was violated.

### 6.2. UNIQUE and NULL

The behavior of multiple `NULL` values under a `UNIQUE` constraint depends on the database product and configuration. In PostgreSQL by default, multiple rows with `NULL` in a unique column can coexist because `NULL` values are not treated as equal under that mechanism.

Therefore, if a field **must have a value and be unique**, you generally need both `NOT NULL` and `UNIQUE`. If the business only requires uniqueness when the field has a value, clarify and test the expected behavior.

## 7. Is NULL "Unknown", "Not Applicable", or "Not Entered"?

In SQL, `NULL` represents **the absence of a defined value**, not the number 0, an empty string, or `false`. The application must have concrete business conventions.

For example:

| Field | What Could `NULL` Mean? | Appropriate Design |
| --- | --- | --- |
| `submitted_at` | Order not yet submitted | Nullable when `status = DRAFT` |
| `delivered_at` | Not yet delivered or timestamp unknown | May need a separate status to distinguish |
| `weight_grams` | Not yet weighed | Do not substitute 0 if 0 is a meaningful measurement |
| `discount_minor` | Discount rule not yet applied | May require 0 or NULL depending on the contract |

### 7.1. Three-Valued Logic and CHECK

In SQL, conditions can evaluate to `TRUE`, `FALSE`, or `UNKNOWN`. Comparing `column = NULL` is not the way to find NULL values; you must use `IS NULL`.

~~~sql
SELECT id
FROM orders
WHERE submitted_at IS NULL;
~~~

In particular, a `CHECK (price > 0)` in PostgreSQL **does not reject NULL** simply because the expression evaluates to UNKNOWN; to forbid NULL, you must also add `NOT NULL`. Understanding this prevents schemas that look like they protect a value domain while still accepting "missing data".

### 7.2. Should You Set a Default?

`DEFAULT 0` is appropriate when 0 is genuinely the right initial value—for example, the total amount of an empty draft order under chosen rules. It is inappropriate if 0 would turn an unmeasured quantity into a recorded measurement.

Do not set a default like `status = 'PAID'` or a payment timestamp merely to avoid NULL. **A default value is also a business rule** and must be tested.

## 8. CHECK, Foreign Keys, and Constraint Boundaries

The database can enforce many invariants directly:

~~~sql
-- PostgreSQL: illustrating a row-level constraint.
ALTER TABLE products
ADD CONSTRAINT chk_product_stock
CHECK (available_qty >= 0);
~~~

In the schema example in section 5, `products.available_qty` already has `CHECK (available_qty >= 0)`; the statement above **only illustrates ALTER TABLE syntax** and must not be run sequentially on the sample schema with the same rule without checking for duplicate constraints.

### 8.1. Rules Involving Multiple Rows

"A submitted order must have at least one order line" is a constraint spanning the `orders` and `order_lines` tables. Standard PostgreSQL `CHECK` constraints are not designed to evaluate aggregate queries across other rows or tables.

A safe workflow could be:

1. Begin a transaction.
2. Lock or version-check the `orders` row being submitted.
3. Read and verify the list of order lines, prices, and quantities.
4. Transition the status only when the set of order lines is valid.
5. Commit all related changes; roll back if any condition fails.

If another flow can modify `order_lines` without following the locking/concurrency rules on the same aggregate, step 3 still carries race risks. **All write paths must be required to follow the same concurrency convention**.

### 8.2. ON DELETE: Do Not Choose CASCADE Out of Habit

Options like `RESTRICT`, `NO ACTION`, `CASCADE`, or `SET NULL` have major consequences:

- Should deleting a customer erase their order history?
- Should deleting a product remove purchased order lines?
- When a record is soft-deleted, should foreign keys remain intact?

For transactional and audit data, in many cases **history must not be cascade-deleted**. Privacy protection and retention policies may require dedicated anonymization/deletion workflows.

## 9. Encoding and Clarifying Business State

A schema with a `status TEXT` column and `CHECK status IN (...)` prevents out-of-set values, but does not fully express the **state transition graph**.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: SubmitOrder
    DRAFT --> CANCELLED: CancelDraft
    SUBMITTED --> PAID: ConfirmPayment
    SUBMITTED --> CANCELLED: CancelUnpaid
    PAID --> SHIPPED: Ship
    SHIPPED --> [*]
    CANCELLED --> [*]
~~~

In this illustrative model, `DRAFT → PAID` is forbidden even though `PAID` is a valid status value. The domain/service must check the source state, command, and guards. The persistence layer must protect against **checking an old status first when the data changes right before the write**.

An illustrative conditional `UPDATE`:

~~~sql
UPDATE orders
SET status = 'SUBMITTED',
    submitted_at = :submittedAt,
    version = version + 1
WHERE id = :orderId
  AND customer_id = :customerId
  AND status = 'DRAFT'
  AND version = :expectedVersion;
~~~

Parameters like `:orderId` are repository/framework notation, not direct syntax in every SQL console. If the statement updates **0 rows**, it may be due to a missing record, lack of permission, a different status, or a changed version. If **1 row**, the update has been applied at the statement level; if still inside a transaction, it cannot be considered successful until committed per the contract.

**Version** can be used to implement *optimistic locking*. It does not replace transactions for invariants spanning multiple tables if other write paths ignore the version or fail to lock the same aggregate.

## 10. Indexes Are Part of Query Design, Not a Replacement for Constraints

The logical schema must support **actual read and write patterns**. Suppose the API frequently fetches a customer's 20 most recent orders:

~~~sql
SELECT id, status, total_minor, currency_code, created_at
FROM orders
WHERE customer_id = :customerId
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

In PostgreSQL, a composite index could be:

~~~sql
CREATE INDEX idx_orders_customer_recent
ON orders (customer_id, created_at DESC, id DESC);
~~~

This index serves the customer filter and chronological ordering; you must measure with `EXPLAIN` and representative data before concluding effectiveness. Every index increases write maintenance overhead and consumes storage.

### 10.1. Constraints and Indexes Are Related, Not Synonymous

- `PRIMARY KEY` and `UNIQUE` in PostgreSQL typically have indexes created to support constraint enforcement.
- Foreign keys guarantee referential integrity, but **PostgreSQL does not automatically create indexes on every referencing column**; many workloads need explicit indexes on FK columns.
- A non-unique index speeds up queries but **does not guarantee uniqueness**.
- A partial or functional index can be useful for specialized queries or constraints, but you must know what the database product supports and how to roll out the migration.

Choose indexes based on **queries**, selectivity, data distribution, execution plans, and read/write ratios; do not index every column just because "it is an important column".

## 11. The Java Boundary: Domain Model, DTO, and Persistence Model

These three models typically serve different purposes:

| Model | Primary Responsibility | Examples |
| --- | --- | --- |
| **API DTO** | Receive/return data over HTTP or events | `CreateOrderRequest`, `OrderResponse` |
| **Domain model** | Represent behavior, invariants, and state | `Order.submit()`, `Money`, `OrderLine` |
| **Persistence model** | Map data to tables/documents and storage metadata | `OrderRow`, JPA entity, JDBC mapping |

In small applications, these models may partially overlap. However, exposing JPA entities directly to an API often increases risks:

- Clients writing disallowed fields (*mass assignment*), such as `status`, `version`, or `customer_id`.
- Exposing internal data or sensitive information.
- Serialization accidentally triggering lazy loading, N+1 queries, or circular references.
- A schema migration forcing API contract changes even when business meaning has not changed.

The **persistence boundary** should allow services to express business intent without manually handling column names or connections.

### 11.1. Repository Port: Expressing Behavior, Not Just CRUD

~~~java
import java.util.Optional;
import java.util.UUID;

record OrderSnapshot(
        UUID id,
        UUID customerId,
        String status,
        long totalMinor,
        String currencyCode,
        long version) {}

interface OrderRepository {
    Optional<OrderSnapshot> findVisibleOrder(
            UUID orderId, UUID customerId);

    boolean submitIfDraft(
            UUID orderId,
            UUID customerId,
            long expectedVersion);
}
~~~

`submitIfDraft` makes clear that this is a **conditional state transition**, avoiding the misconception that a service can call `save(Order)` to arbitrarily overwrite an entire record. The interface still needs documentation on transactions: when the method returns `true`, what errors it can throw, whether it retries internally, and how callers handle ambiguous outcomes.

## 12. JDBC: Reading and Writing with Proper Types, Scope, and Contract

The Java 17+ example below maps data read from PostgreSQL into an immutable record and performs a conditional status update. This is a **simple repository example**, not a replacement for a transaction framework, application-wide authorization, or full domain design.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.Optional;
import java.util.UUID;
import javax.sql.DataSource;

final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public Optional<OrderSnapshot> findVisibleOrder(
            UUID orderId, UUID customerId) {
        String sql = """
                SELECT id, customer_id, status, total_minor,
                       currency_code, version
                FROM orders
                WHERE id = ? AND customer_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, orderId);
            statement.setObject(2, customerId);
            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new OrderSnapshot(
                        rows.getObject("id", UUID.class),
                        rows.getObject("customer_id", UUID.class),
                        rows.getString("status"),
                        rows.getLong("total_minor"),
                        rows.getString("currency_code"),
                        rows.getLong("version")));
            }
        } catch (SQLException error) {
            throw new IllegalStateException("Unable to read order", error);
        }
    }

    @Override
    public boolean submitIfDraft(
            UUID orderId, UUID customerId, long expectedVersion) {
        String sql = """
                UPDATE orders
                   SET status = 'SUBMITTED',
                       submitted_at = CURRENT_TIMESTAMP,
                       version = version + 1
                 WHERE id = ?
                   AND customer_id = ?
                   AND status = 'DRAFT'
                   AND version = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, orderId);
            statement.setObject(2, customerId);
            statement.setLong(3, expectedVersion);
            return statement.executeUpdate() == 1;
        } catch (SQLException error) {
            throw new IllegalStateException("Unable to submit order", error);
        }
    }
}
~~~

Notes:

1. `PreparedStatement` binds parameters properly, avoiding SQL string concatenation with user input.
2. The query adds `customer_id = ?` to scope data at the repository level; **caller authority must still be verified from a trusted source**, never accepting an arbitrary `customerId` from the client.
3. The update method runs a single statement on a connection with default autocommit. If you need to write `order_lines` and deduct inventory together, move the transaction boundary up to an appropriate orchestration layer rather than opening a separate connection per operation.
4. `SQLException` is wrapped here for brevity. In production, classify retryable database/timeout errors, constraint errors, and infrastructure errors rather than treating all cases identically.
5. Transitioning to `SUBMITTED` does not yet verify "order has lines" in that `UPDATE` statement. That business guard must be protected within the same transaction or appropriate update condition.

### 12.1. Why Not Always Assign Default Values Yourself?

If the schema defines `created_at DEFAULT CURRENT_TIMESTAMP`, an `INSERT` can omit that field and let the database generate it. However, if a service needs to record a **system-determined business timestamp** distinct from the write timestamp, use a separate field; do not overload one column with multiple time meanings.

In Java, map `TIMESTAMPTZ` using `OffsetDateTime` or `Instant` as supported by the driver/ORM and test round-trips. Do not treat a zone-less `LocalDateTime` as an absolute timestamp if the business requires pinpointing an instant on the timeline.

## 13. A Valid Schema Still Requires Transactions and Isolation

Individual statements can all be valid while **the overall business operation is still wrong** if one part succeeds and another fails.

Example order-creation flow:

~~~mermaid
flowchart TD
    A["Receive CreateOrder command"] --> B["Check permissions, products, prices"]
    B --> C["Begin transaction"]
    C --> D["Conditionally decrement inventory"]
    D --> E{"Sufficient stock and no conflict?"}
    E -- No --> R["Rollback + appropriate response"]
    E -- Yes --> F["Insert orders + order_lines"]
    F --> G["Write outbox if needed"]
    G --> H{"Commit succeeded?"}
    H -- Yes --> I["Return created order result"]
    H -- Unknown --> J["Look up by idempotency key"]
    H -- Clear failure --> R
~~~

Recording revenue, inventory counts, and outgoing events to other systems requires clearly designed **consistency boundaries**. If a network message is sent mid-transaction, the database may roll back after the message has already reached the recipient. One way to handle this is the **transactional outbox**: write the outbox record in the same transaction as the business change, have a worker publish the message afterward, and ensure consumers handle duplicate deliveries safely.

### 13.1. Deducting Inventory with a Conditional Update

~~~sql
UPDATE products
SET available_qty = available_qty - :quantity
WHERE id = :productId
  AND available_qty >= :quantity;
~~~

The application checks the updated row count, requires `quantity > 0` to be validated, and protects the stock deduction alongside order creation in an appropriate transaction. If 0 rows are affected, the product may not exist or stock may be insufficient—never assume success.

### 13.2. Isolation Is Not an Unchanging Default Choice

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` behave differently across databases. Before choosing an isolation level, determine which anomalies must be prevented: lost updates, write skew, inconsistent reads, or decisions based on aggregates or multi-row lists.

Do not assume that **having a transaction automatically makes all concurrent requests behave correctly**. You must test concurrency on real data and enforce locking/conditional update rules across **every write path**.

## 14. Difference Between Data Errors and Infrastructure Errors

The repository contract must specify what happens when a write fails:

| Error Type | Typical Cause | Response Strategy |
| --- | --- | --- |
| NOT NULL / CHECK violation | Invalid input or business state | Do not retry blindly; fix input/logic |
| UNIQUE violation | Duplicate business code, repeated request | Verify key/constraint; handle idempotency if appropriate |
| FK violation | Missing reference or delete contention | Check related data, transaction boundaries |
| Optimistic lock failure | Version changed | Re-read state; return conflict or safely retry |
| Deadlock / serialization failure | Concurrent transactions contending | Roll back and perform bounded retry of the whole transaction |
| Connection timeout | Overloaded network/pool/database | Classify state; retry only when safe |
| Unknown commit outcome | Connection lost near confirmation time | Look up by stable key before resending |

With PostgreSQL, the driver can return an SQLSTATE for classification, such as `23505` for unique violation, `23503` for foreign-key violation, and `23514` for check violation. **These are PostgreSQL-specific codes** and should not be hardcoded as a generic cross-vendor domain contract.

### 14.1. Do Not Retry Non-Idempotent Operations by Generating a New ID

A client sends `CreateOrder` and gets a timeout. Because the server may have committed, retrying with a new ID can create **two orders**. Instead, design a request identifier (*idempotency key*) persisted alongside the business outcome or use a unique key agreed upon upfront by client and server.

**The schema supports this safety**, for example:

~~~sql
CREATE TABLE processed_requests (
    request_key TEXT PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Writing `processed_requests` and creating the order must share the **same transaction boundary**; creating the table alone does not guarantee deduplication. You must also verify that a request key is not reused with a payload carrying different content.

## 15. Schema Migration: Contracts Must Evolve Across Versions

Databases store data longer than a single application release. A new deployment can run alongside older instances. Therefore, changing a schema is **changing a contract with multiple consumers**.

### 15.1. The Expand → Migrate → Contract Technique

Suppose we need to add `shipping_method`, which becomes mandatory when an order transitions to `SHIPPED`.

**Expand Phase**

~~~sql
ALTER TABLE orders
ADD COLUMN shipping_method TEXT;
~~~

Initially the column allows `NULL`, so old application instances can still write. New readers must tolerate NULL, and new writers populate the field when available. Do not enforce `NOT NULL` before historical data and old applications comply.

**Migrate Phase**

1. Release application code that can **read both old and new records**.
2. Switch writers to the new rule with error monitoring.
3. Backfill old data **only when a trustworthy data source exists**; do not fabricate fake shipping methods.
4. Check consumers outside the API: reports, batch jobs, exports, CDC, and read replicas.
5. If needed, add state-appropriate constraints, such as requiring shipping method when status is `SHIPPED`.

**Contract Phase**

Once all writers and readers are compatible and the data satisfies the rule, tighten constraints, remove legacy write paths, and later drop unused old columns. For large tables, choose a controlled rollout/validation strategy to avoid long locks or reduced availability.

### 15.2. Not Every Change Is Backwards-Compatible

| Change | Risk | Risk Mitigation |
| --- | --- | --- |
| Add nullable column | Old readers usually ignore it, old writers keep working | Check ORMs, serializers, and code using `SELECT *` |
| Add NOT NULL column with no value for old data | Old writers fail, migration is difficult | Expand first, then backfill and tighten later |
| Rename/drop column | Old consumers fail immediately | Deploy new column, migrate consumers, drop old column last |
| Change data meaning | Historical data is misinterpreted | Version rules, backfill from trusted sources, reconcile |
| Change type/scale/currency | Possible precision loss or overflow | Measure actual range, test migration, check round-trips |
| Add UNIQUE | Existing data may already have duplicates | Find and resolve collisions before enforcing |
| Change collation | Sort/equality/index results may change | Test keys and queries, plan index rebuilds |

Tools like Flyway/Liquibase can manage migration versions, but **they do not automatically decide data compatibility or business behavior strategies**.

### 15.3. Do Not Mutate Schemas Directly at Startup from Every Instance

If multiple Java instances simultaneously run schema migrations on boot, they can cause contention or break deployment rollbacks. You need a migration process with clear ownership, version checks, a backup/rollback plan, and readiness checks aligned with the contract.

Do not leave ORM auto-"schema update" enabled in production without review and change control.

## 16. Schemas in Document and NoSQL Systems Are Still Contracts

A document store may accept documents with varying structures, yet a **data schema still exists at the logical level**:

~~~json
{
  "schemaVersion": 2,
  "orderId": "ORDER-1001",
  "customerId": "C-42",
  "status": "SUBMITTED",
  "total": {
    "amountMinor": 130000,
    "currency": "VND"
  },
  "lines": [
    {"productId": "P-1", "quantity": 2, "unitPriceMinor": 50000},
    {"productId": "P-2", "quantity": 1, "unitPriceMinor": 30000}
  ]
}
~~~

This document stores an order and its lines together. Correctness still requires:

- `orderId` unique within the right scope.
- `quantity > 0`, with consistent monetary and currency semantics.
- `total.amountMinor` matching the line-item calculation under the defined policy.
- State transitions with guards, authorization, and concurrency control.
- Readers capable of handling both `schemaVersion = 1` and `2` during migration.

If a system provides schema validation, conditional writes, or transactions, leverage them. If not, most of the responsibility falls on the application and write workflows. **"Schema-less" does not mean "no contract needed"**; it simply can make the contract harder to enforce centrally.

## 17. Data Security Is Part of the Contract

A schema can be completely valid in types and FKs while still creating a vulnerability if the application returns another user's orders.

### 17.1. Tenant and Owner Scoping

In the illustrative schema, each order is tied to a customer via `customer_id`. An ownership-scoped read can restrict records directly in the query predicate:

~~~sql
SELECT id, status, total_minor, currency_code
FROM orders
WHERE id = :orderId
  AND customer_id = :authorizedCustomerId;
~~~

`:authorizedCustomerId` must be derived from authenticated identity context, never taken blindly from client input. If true **tenant** isolation is required, design `tenant_id`, tenant-scoped keys/unique constraints, and corresponding access checks; do not assume `customer_id` is the tenant. Well-scoped queries are one layer of defense—they do not replace service-layer authorization or database policies.

Defense layers:

- Authenticate identity and verify permissions in the service.
- Constrain queries with trusted customer/tenant IDs.
- Enforce database privileges and least-privilege application accounts.
- Use row-level security if supported by the technology and verified for scope.
- Audit sensitive operations, especially status changes or monetary updates.

### 17.2. Sensitive Data and Retention

Emails, addresses, tokens, phone numbers, and customer profiles can be copied into logs, backups, search indexes, or analytics. You need policies for encryption in transit/at rest, access control, retention, anonymization/deletion, and derived copies.

Do not log full payloads or secret values verbatim just to debug a constraint error. Error logs can record the request ID, constraint name, and field category without exposing user data.

## 18. Backup and Restore Must Recover Both Data and Schema

A backup created from a schema is only valuable if it can **restore the exact schema version and data semantics**.

Verify:

1. Do backups preserve the required table structures, constraints, indexes, and data?
2. Does restoring into a new environment have compatible encoding, time zone/locale, extensions, and database version?
3. How will migrations re-run if a backup belongs to an older schema version?
4. After restore, are foreign keys, unique constraints, totals, and order lines still consistent?
5. What are the actual measured RPO/RTO during drills?

**Replication does not replace backups**: an accidental delete or destructive migration replicates to replicas as well. A successful dump alone does not prove the system can restore and run the application against the recovered data.

## 19. Contract Tests: Testing the Contract Instead of Only Mocking Mappers

Java unit tests can verify domain rules, but they are **not enough** to prove the schema and driver actually behave as expected.

### 19.1. Test Layers Needed

| Test Type | Examples |
| --- | --- |
| **Domain unit test** | Disallow negative quantity, disallow `DRAFT → PAID` |
| **Mapper test** | Read/write UUIDs, money, timestamps, and NULLs per convention |
| **Repository integration test** | Insert then read back on a real DB; verify queries and indexes |
| **Constraint test** | Insert negative quantity / bad FK / duplicate unique key and verify rejection |
| **Concurrency test** | Two requests with the same version: only one update succeeds |
| **Transaction test** | Failure writing an order line rolls back the entire transaction |
| **Migration test** | Data from an old schema is handled by new readers; rollback plan works |
| **Failure/recovery test** | Timeouts, restarts, connection loss after commit, backup restore |
| **Security test** | One customer/tenant cannot read or modify another's data |

### 19.2. Test Datasets Must Include Edge Cases

Do not test only a single valid order. Include:

- Empty draft orders; submitted orders with multiple lines.
- Lines with zero, negative, or out-of-bounds quantities.
- Two orders with different IDs but the same deduplication request key.
- Very large monetary amounts and unsupported currency codes.
- Deleted/non-existent customers and soft-deleted data.
- Vietnamese names, combining Unicode forms, and different time zones.
- Concurrent requests updating inventory/orders simultaneously.
- Old-version records during an active migration.

When asserting, distinguish **business correctness** from **specific implementation details**. A test checking only "the table has 5 columns" does not prove the application protects state transition invariants.

## 20. Signs of a Weak Application–Storage Contract

| Sign | Risk | Mitigation |
| --- | --- | --- |
| Generic field names like `value`, `data`, `amount` | Easy to misinterpret | Specify units, context, and domain types |
| Missing FK/unique/check where business requires them | Dirty data accumulates across write paths | Design constraints and backfill before tightening |
| API accepts raw ORM entities | Internal field exposure, mass assignment, N+1 | Separate DTO / domain / persistence models |
| Service checks inventory then writes in two separate transactions | Overselling or lost updates | Conditional updates and transactions |
| Operational scripts write statuses arbitrarily | Bypasses domain invariants | Define allowed write paths, constraints/auditing |
| Inconsistent NULL or time zone handling | Broken reports, read exceptions | Standardize nullability and time semantics |
| New deployment immediately drops columns | Old instances crash | Expand–migrate–contract |
| Tests only mock repositories | Fails to catch JDBC/schema mismatches | Integration and migration tests on a real DB |
| Retries after timeout without a stable key | Duplicate orders/payments | Idempotency and commit-outcome lookup |
| Restore has never been rehearsed | Unknown actual recovery capability | Periodic backup/restore testing |

## 21. Exercises

### Exercise 1: Write a Data Contract for an Order

Prompt: An order has an ID, buyer, status, total amount, and multiple lines. Determine:

1. Which fields can be NULL versus required.
2. Proposed primary keys, foreign keys, unique constraints, and check constraints.
3. Money and timestamp semantics.
4. Which invariants cannot be protected by simple `CHECK` constraints alone.

**Hint:** Unique `order_id`; `customer_id` referencing an existing customer; `quantity > 0`; explicit contract for total and currency; submitted orders requiring lines and state rules requiring transaction/domain logic.

### Exercise 2: Spot the NULL Issue

A table has:

~~~sql
CREATE TABLE packages (
    id UUID PRIMARY KEY,
    weight_grams INTEGER CHECK (weight_grams >= 0)
);
~~~

Question: Can `NULL` be stored in `weight_grams`? If the requirement is "every weighed package must have a non-negative weight, while unweighed packages may omit the value," how would you model it?

**Hint:** `CHECK` does not reject `NULL` by default in PostgreSQL. You can keep it nullable and add a measurement status; ensure `MEASURED` status requires a non-NULL weight using an appropriate rule.

### Exercise 3: Two Concurrent State Transitions

Two requests read a `DRAFT` order with `version = 7`. Both attempt to transition it to `SUBMITTED`. Why is `WHERE status = 'DRAFT' AND version = 7` needed in the update statement?

**Hint:** When the first request increments version to 8, the second request affects 0 rows. This detects the conflict rather than silently overwriting the state.

### Exercise 4: Zero-Downtime Migration

A new version adds `shipping_method`, required once an order is shipped. Outline the order of steps:

- Add the field while staying compatible with old application instances.
- Deploy new readers/writers.
- Backfill data if a trustworthy source exists.
- Tighten constraints.
- Remove legacy paths.

**Hint:** Do not immediately add a hard `NOT NULL` when old data lacks values; roll out in phases and test on representative data.

### Exercise 5: Verify a Repository Contract

Write a test plan for `submitIfDraft(orderId, customerId, expectedVersion)`:

1. Valid order in `DRAFT` with matching version.
2. Mismatched version.
3. Another customer sends the request.
4. Order is in `PAID`.
5. Connection drops near commit time.

**Hint:** Verify affected row counts, state invariants, non-disclosure of other customers' orders, and handling of unknown write outcomes.

## 22. Schema Design and Persistence Contract Checklist

- [ ] Domain model, API DTO, and persistence model are separated as needed.
- [ ] Fields have documented types, units, time zones, scale/precision, and meanings.
- [ ] Appropriate primary keys, business keys, FKs, UNIQUE, NOT NULL, and CHECK constraints exist.
- [ ] Semantics of NULL, defaults, and missing data boundaries are clear.
- [ ] Invariants are assigned to DB, domain/service, and transaction layers.
- [ ] Business states, transition conditions, and concurrent update controls are defined.
- [ ] Repository contract specifies when a write is considered successful and how errors are classified.
- [ ] Queries/indexes match real read patterns without arbitrary index creation.
- [ ] Tenant/customer access scope is enforced and verified.
- [ ] Idempotency, retries, and unknown commit outcomes are designed.
- [ ] Schema migration strategy is compatible with older application versions.
- [ ] Backup and restore are tested with schema, referential data, and access controls.
- [ ] Integration/contract tests run against a representative data store, covering errors, concurrency, and migrations.

## 23. Takeaways

**A data schema is part of the contract between an application and storage**, not just a list of table names or JSON structures. The contract must protect the **meaning**, **validity**, **relationships**, **access paths**, **write confirmation boundaries**, and **evolvability** of data.

In a Java application, the domain decides which changes are valid, repositories map requests into storage operations, and the database protects the constraints that can and should be enforced at the source of truth. Transactions, concurrency control, and realistic testing tie these layers into a reliable system. **A good schema is one whose data written today can still be understood, extended, and recovered by future releases without breaking business invariants.**
