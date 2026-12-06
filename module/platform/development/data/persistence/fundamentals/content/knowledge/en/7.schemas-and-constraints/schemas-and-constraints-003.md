# Unique Constraints and Data Integrity

When a Java application writes orders, customers, or payment transactions to a database, a successful `INSERT` alone is not enough to prove the data is right. The system must also ensure that **no two records share an identifier forbidden from colliding**, **no references point to invalid records**, **values belong to allowed domains**, and **related changes occur consistently**.

For example, two registration requests using the same membership code may arrive simultaneously; both check and see the code does not yet exist before inserting. Without a constraint at the persistence layer, the database can save two customers with the same code, even though each Java thread "checked first."

This lesson belongs to the **Schemas and Constraints** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. While designing durable data, schemas, queries, and indexes for Java, learners need to understand what constraints protect, their limits, how to handle conflicts inside transactions, and how to evolve schemas while preserving integrity. Examples use PostgreSQL and relational SQL; syntax, deferrable checks, and concurrent locking may vary across other DBMSs.

## 1. Turning Business Rules into Data Invariants

An **invariant** is a condition that must hold true whenever the system commits a valid state. For example:

- An `order_id` represents only one order within a tenant's scope.
- A partner-issued order code maps to only one internal order within the same tenant and partner.
- An order line has a positive quantity and references an existing order.
- An active membership account cannot share a membership code with another account in the defined scope.
- A payment carrying a payment-gateway transaction ID cannot be recorded twice as two distinct business transactions.

To turn these rules into a design, answer:

1. **Which object does the rule apply to?** Customer, order, order line, or transaction?
2. **What is the uniqueness scope?** Global system, per tenant, per partner, per order, or only active records?
3. **Which states must satisfy the rule?** Always, only when finalized, or at transaction end?
4. **Who can write concurrently?** One request, multiple Java threads, multiple instances, or multiple services?
5. **How are violations handled?** Reject, report conflict, reconcile, or execute a proven idempotent operation?
6. **Does historical data comply?** A new rule can cause migrations to fail even when new code is right.

For example, "email must not repeat" is still vague. You must define **whether email can be empty**, whether comparison is case-sensitive, whether the same email is allowed across two tenants, and whether a soft-deleted account's email can be reused.

> Define constraints according to **actual business semantics**. A `UNIQUE` index on the wrong columns can block valid operations; missing `UNIQUE` on the right columns lets duplicate data slip through.

## 2. Integrity Layers and Protection Tools

| Integrity Layer | Question | Common Tools |
| --- | --- | --- |
| **Entity identity** (*entity integrity*) | Does every row have a non-null, non-duplicate key? | `PRIMARY KEY`, stable ID |
| **Value domain** (*domain integrity*) | Valid types, lengths, ranges, statuses? | Data types, `NOT NULL`, `CHECK`, domain types |
| **Business uniqueness** | Do two rows use a code forbidden from duplicating? | `UNIQUE`, predicated unique indexes |
| **Referential integrity** | Do child rows reference valid parent rows? | `FOREIGN KEY`, update/delete policies |
| **Cross-row integrity** | Can a resource be booked for overlapping intervals? | Specialized constraints, exclusion constraints, transactions/locking |
| **Transactional consistency** | Does a multi-row operation commit/roll back together? | Transactions, isolation, and concurrency control |
| **Cross-service consistency** | Do DB, queues, and external systems agree on outcomes? | Outbox, idempotency, intermediate states, and reconciliation |
| **Historical integrity** | Are events, vouchers, and versions still traceable? | Auditing, versions, constraints, and retention policies |

Constraints are **not a single kind of check**. `CHECK` protects row expressions; `FOREIGN KEY` protects relationships; `UNIQUE` protects uniqueness; transactions protect a group of changes. Rules that cannot be expressed with a simple constraint may require locked transactions, triggers, a different data model, or a business protocol.

### Division of Responsibility Between Java and the Database

```mermaid
flowchart LR
    A["API receives data"] --> B["Java validation<br/>friendly messages"]
    B --> C["Domain rules<br/>state and permissions"]
    C --> D["SQL transaction"]
    D --> E[("DB constraints<br/>final invariants")]
    E -->|"Commit succeeds"| F["Valid result"]
    E -->|"Violation"| G["Rollback / conflict"]
```

Java checks should fail fast and help users understand how to fix inputs. **Database constraints are the final line of defense** across all write paths: APIs, imports, workers, migration scripts, and concurrent instances. Never omit DB constraints simply because a form already validates.

Conversely, never use DB constraints as your sole authorization mechanism; `UNIQUE` does not know whether the caller is allowed to place an order, and `FOREIGN KEY` does not check actor access rights.

## 3. PRIMARY KEY: The Invariant Identifying Each Row

`PRIMARY KEY` identifies a row using one or more columns. In relational SQL, a PK enforces two conditions: **unique** and **non-NULL** across key components.

PostgreSQL example:

```sql
CREATE TABLE tenants (
    tenant_id UUID PRIMARY KEY,
    name      TEXT NOT NULL
);

CREATE TABLE customers (
    tenant_id   UUID NOT NULL REFERENCES tenants(tenant_id),
    customer_id UUID NOT NULL,
    full_name   TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, customer_id)
);
```

For `customers`, the tuple `(tenant_id, customer_id)` uniquely identifies a customer. Two tenants **can** use the same `customer_id` value if the design genuinely permits it; two rows sharing the full key tuple cannot.

### Technical Keys and Business Keys

- **Surrogate keys** like UUIDs or sequences are usually stable and well-suited for references.
- **Natural/business keys** like company-issued membership codes carry meaning outside the system.
- Using a surrogate PK **does not eliminate** the need for `UNIQUE` on business codes. Two rows with different UUIDs can still violate a non-duplicate membership code rule.
- A business code is only a durable key if its issuer guarantees uniqueness, immutability, and clear scope.

Do not use emails, display names, or CSV line numbers as PKs when those values can change or be reused. ID decisions must serve record lifecycles, FK relationships, APIs, and historical data.

## 4. UNIQUE: Preventing Duplicates Within the Right Scope

`UNIQUE` ensures key values across different rows do not collide under DB comparison semantics and relevant `NULL` rules.

Suppose each partner can issue a unique order code **within each tenant**:

```sql
CREATE TABLE orders (
    tenant_id         UUID NOT NULL,
    order_id          UUID NOT NULL,
    customer_id       UUID NOT NULL,
    source_system     VARCHAR(80) NOT NULL,
    external_order_id VARCHAR(160) NOT NULL,
    status            VARCHAR(24) NOT NULL,
    total_amount      NUMERIC(19, 2) NOT NULL,
    row_version       BIGINT NOT NULL DEFAULT 0,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT pk_orders
        PRIMARY KEY (tenant_id, order_id),

    CONSTRAINT uq_orders_external_source
        UNIQUE (tenant_id, source_system, external_order_id),

    CONSTRAINT fk_orders_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id),

    CONSTRAINT ck_orders_status
        CHECK (status IN ('CREATED', 'CONFIRMED', 'PAID',
                         'CANCELLED', 'REFUNDED')),

    CONSTRAINT ck_orders_total
        CHECK (total_amount >= 0),

    CONSTRAINT ck_orders_version
        CHECK (row_version >= 0)
);
```

Rules are expressed separately:

- `PRIMARY KEY (tenant_id, order_id)` protects internal identity.
- `UNIQUE (tenant_id, source_system, external_order_id)` protects mapping from external sources.
- `FOREIGN KEY (tenant_id, customer_id)` ensures the order references a customer within the right tenant.
- `CHECK` protects status, non-negative total, and non-negative version.

In this example `external_order_id` is required; if some internal orders **have no external code**, adjust the model—such as a separate external mapping table containing only rows with source IDs. Never insert fake empty strings to bypass `NOT NULL`.

### Why Not Put UNIQUE on Just One Column?

```text
Tenant T1, Partner A, external_order_id = SO-17
Tenant T1, Partner B, external_order_id = SO-17
Tenant T2, Partner A, external_order_id = SO-17
```

These three external codes **can coexist**. Putting `UNIQUE(external_order_id)` across the whole table rejects valid orders. Putting only `UNIQUE(tenant_id, external_order_id)` accidentally forbids two partners in the same tenant from issuing the same code. The key tuple must include the **namespace of the code issuer**.

### UNIQUE Constraints vs. Unique Indexes

In PostgreSQL, creating a `PRIMARY KEY` or `UNIQUE` constraint usually creates a unique B-tree index to enforce the check. A `CREATE UNIQUE INDEX` also enforces uniqueness while supporting expressions or partial predicates that standard table constraints cannot express directly.

Key differences:

| Aspect | `UNIQUE` Constraint | Direct Unique Index |
| --- | --- | --- |
| Primary purpose | Express a table invariant | Enforce uniqueness and create an access path |
| Expressions like `lower(email)` | Not directly via standard constraint column syntax | Yes |
| Conditional rows (*partial*) | Not directly | Yes |
| `DEFERRABLE` | Supported on eligible constraints | Standalone unique indexes are not deferrable |
| Target of an FK | Subject to DB support conditions | PostgreSQL allows referencing column sets with a **non-partial** unique index, in addition to eligible PK/UNIQUE |
| Performance impact | Backed by an index, incurs write cost | Backed by an index, incurs write cost |

In PostgreSQL, an FK target must satisfy uniqueness and index/constraint eligibility rules; **a partial unique index cannot serve as an FK target** merely because it is unique over a subset of rows.

## 5. NULL and Easily Misunderstood Uniqueness Cases

In PostgreSQL by default, `UNIQUE` permits **multiple rows containing NULL** in key components; NULL values are treated as *not equal* in uniqueness checks by default.

Example:

```sql
CREATE TABLE employee_directory (
    employee_id UUID PRIMARY KEY,
    badge_code  TEXT UNIQUE
);

INSERT INTO employee_directory(employee_id, badge_code)
VALUES
    ('11111111-1111-1111-1111-111111111111', NULL),
    ('22222222-2222-2222-2222-222222222222', NULL);
-- Both rows can be accepted in PostgreSQL by default.
```

If the business **forbids missing codes**, combine `NOT NULL` with `UNIQUE`. If missing codes are allowed but you want **at most one NULL row**, PostgreSQL 15+ supports:

```sql
CREATE TABLE employee_directory_strict (
    employee_id UUID PRIMARY KEY,
    badge_code  TEXT,
    CONSTRAINT uq_badge UNIQUE NULLS NOT DISTINCT (badge_code)
);
```

`NULLS NOT DISTINCT` treats NULL values as equal during uniqueness checks. Syntax and semantics vary across DBs; check your engine and version.

### CHECK and NULL Are a Different Story

In PostgreSQL, a `CHECK` is satisfied if its expression evaluates to **TRUE or UNKNOWN (NULL)**. For instance:

```sql
CREATE TABLE inventory_adjustments (
    adjustment_id UUID PRIMARY KEY,
    quantity      INTEGER CHECK (quantity > 0)
);
```

This **still permits `quantity = NULL`** because `quantity > 0` returns UNKNOWN. To enforce always positive:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

Thus, `CHECK` does not replace `NOT NULL`. When designing data, explicitly distinguish *missing data*, *unknown value*, and *invalid value*.

## 6. Conditional Uniqueness: Active Accounts and Soft Deletes

A common requirement: "Within each tenant, an email can be used by **one active account**; soft-deleted accounts no longer reserve that email."

A conditional unique index in PostgreSQL:

```sql
ALTER TABLE customers
ADD COLUMN email TEXT,
ADD COLUMN deleted_at TIMESTAMPTZ;

CREATE UNIQUE INDEX uq_customers_active_email
ON customers (tenant_id, lower(email))
WHERE deleted_at IS NULL AND email IS NOT NULL;
```

With this example:

- Two active rows in the **same tenant** cannot have emails where `lower(email)` produces the same result.
- Two tenants can use the same email.
- Soft-deleted rows fall outside the uniqueness set due to the `deleted_at IS NULL` predicate.
- Rows without an email are excluded from the index due to `email IS NOT NULL`.
- When **restoring** a soft-deleted account, setting `deleted_at` back to NULL can still fail due to colliding with another active account's email.

**Important condition:** normalizing with `lower` only fits when the product's email comparison rules genuinely specify it. Unicode, collations, and email provider rules can mean "looks similar" does not equal "same identity." Never strip dots, `+` suffixes, or distinguishing characters without an explicit business contract.

### Partial Unique Indexes Are Not General Reference Keys

The `orders` table cannot point an FK to "active email" just because the partial unique index exists above: a row can become inactive and fall out of the predicate. FKs should point to stable IDs, such as `(tenant_id, customer_id)`, rather than an attribute that can change or exit the uniqueness predicate.

If product policy specifies **deleted emails remain reserved permanently**, the partial unique index above is wrong. You may need uniqueness across all accounts, a reserved-emails table, tombstones, or another retention policy, balancing privacy and address reuse.

## 7. Composite UNIQUE and Multi-Tenant Data

In SaaS systems, uniqueness usually belongs to a **composite key**, not a single field.

| Rule | Appropriate Key in Example | Error-Prone Key |
| --- | --- | --- |
| Product SKU unique per tenant | `(tenant_id, sku)` | Global `sku` |
| Partner order ID unique per source | `(tenant_id, source_system, external_id)` | `external_id` |
| Line sequence number unique per order | `(tenant_id, order_id, line_no)` | `line_no` |
| One active enrollment per student and course | Partial unique on `(tenant_id, student_id, course_id)` | `UNIQUE(student_id, course_id)` missing tenant or state |
| Provider transaction recorded once | `(provider_account_id, provider_transaction_id)` if provider guarantees that scope | Only `provider_transaction_id` if multiple accounts can collide |

**Uniqueness does not guarantee authorization.** A `UNIQUE(tenant_id, code)` prevents duplicate codes in a tenant, yet the API must still verify the actor has permission on that tenant and row. Including `tenant_id` on both sides of FKs lets the DB enforce same-tenant relationships.

If uniqueness must hold **cluster-wide** in a sharded/partitioned system, verify the constraint scope enforced by the engine. A local unique index on each shard does not automatically prevent two shards from holding the same key.

### Partitioned Tables in PostgreSQL

In PostgreSQL, a `PRIMARY KEY` or `UNIQUE` constraint on a **partitioned table** has restrictions: partition key columns must be included in the constraint column set for the corresponding partitioning mechanism. This is because physical indexes on individual partitions do not automatically form a global index across all rows.

For example, a table partitioned by `created_at` runs into trouble if you want `order_number` unique across all history without including the partition key. Adding `created_at` to the unique key **changes the semantics**: the same order number on different dates would no longer be considered a duplicate. In such cases, consider a separate ID/unique-key registry table, routing strategies, or technology supporting global constraints at the required scope.

## 8. FOREIGN KEY: Referential Integrity Across Records

`FOREIGN KEY` forces a tuple in a child table to reference a corresponding valid key in a parent table. In our example:

```sql
CONSTRAINT fk_orders_customer
    FOREIGN KEY (tenant_id, customer_id)
    REFERENCES customers (tenant_id, customer_id)
```

The DB prevents creating an order referencing a customer that does not exist in the same tenant. A row in tenant A cannot "borrow" a `customer_id` from tenant B to satisfy the FK.

### Do Not Confuse FKs with Child-Column Indexes

In PostgreSQL, creating an FK **does not automatically create an index on the referencing columns in the child table**. If you frequently look up orders by customer or delete/update customers, consider an index:

```sql
CREATE INDEX ix_orders_by_customer
ON orders (tenant_id, customer_id, created_at DESC);
```

Indexes improve queries and FK-related checks, but also consume space and add write overhead. Choose based on query plans and real metrics rather than indexing every column mechanically.

### Policies When a Parent Record Is Deleted

| Policy | General Meaning | When to Consider |
| --- | --- | --- |
| `RESTRICT` / `NO ACTION` | Prevents operations violating the FK, with check-timing differences depending on engine/deferrability | Orders must keep links to valid customers |
| `CASCADE` | Propagates parent delete/update to child rows as configured | Child details only make sense while parent exists and deletion is intentional |
| `SET NULL` | Clears the link by setting child referencing columns to NULL | Only appropriate when FK is nullable and business allows it |
| `SET DEFAULT` | Switches link to a default value | Target default value must exist and be valid |

Do not turn on `ON DELETE CASCADE` for payment/audit records simply to avoid parent-delete errors. Data retained for legal obligations or reconciliation typically needs archiving or anonymization strategies.

## 9. CHECK, NOT NULL, and Domain Accuracy

Some rules can be enforced directly on a single row.

Example order lines:

```sql
CREATE TABLE order_lines (
    tenant_id      UUID NOT NULL,
    order_id       UUID NOT NULL,
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    sku            VARCHAR(80) NOT NULL,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price     NUMERIC(19, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (tenant_id, order_id, line_no),
    CONSTRAINT fk_lines_order
        FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders (tenant_id, order_id)
);
```

These constraints protect:

- An order line must belong to an existing order.
- One order cannot have two lines with the same `line_no`.
- Quantity is a positive integer.
- Unit price uses an appropriate fixed-point decimal type and is non-negative.

However, business correctness also includes:

- Does `orders.total_amount` match the sum of lines, taxes, fees, and finalized discounts?
- Is there enough inventory to accept the order?
- Can a `PAID` order revert to `CREATED`?
- Could two payments create duplicate accounting obligations?

These rules typically involve **multiple rows or state history**, and cannot be handled by a single-row `CHECK` alone.

### Limits of CHECK

In PostgreSQL, `CHECK` is designed for conditions on the **current row**. Do not use subqueries or assume `CHECK` can safely inspect other rows to verify totals. Use transactions with synchronously updated summary tables, triggers, or another design when cross-row invariants must be enforced.

If a `CHECK` calls a user-defined function whose behavior changes over time, old rows may no longer satisfy the new rule even though the constraint is not re-checked across the whole table. Prefer stable expressions, explicit versioning, and clear migrations when logic changes.

## 10. Cross-Row Integrity: Non-Overlapping Time Intervals

`UNIQUE` protects **equality** of a key tuple, yet sometimes the rule is "time intervals must not overlap."

For example, room booking: the same room cannot have two confirmed bookings with overlapping time ranges. `UNIQUE(room_id, start_at)` is insufficient: two schedules with different start times can still overlap.

In PostgreSQL you can use an **exclusion constraint** with range types and GiST; standalone illustrative example separate from the orders schema:

```sql
-- Requires permission to install the extension in the target database.
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_bookings (
    booking_id UUID PRIMARY KEY,
    room_id    INTEGER NOT NULL,
    during     TSTZRANGE NOT NULL,
    state      TEXT NOT NULL
        CHECK (state IN ('CONFIRMED', 'CANCELLED')),
    CHECK (NOT isempty(during)),
    EXCLUDE USING gist (
        room_id WITH =,
        during WITH &&
    ) WHERE (state = 'CONFIRMED')
);
```

This structure uses the `&&` operator to check interval overlap and applies the constraint to `CONFIRMED` rows. It helps block competing booking transactions within the scope enforced by the constraint. Agree on interval bounds `[)`, time zones, open/unbounded intervals, rebooking rules, and cancellation strategies before production use.

This is a PostgreSQL-specific feature; in other DBs, the design may require resource locking and overlap checks inside a transaction at an appropriate isolation level.

## 11. Why Checking in Java Before INSERT Can Still Fail

Suppose a tenant can only have one membership code `VIP-42`.

```text
Time            Request A                Request B
---------------------------------------------------------------
T1              SELECT exists -> false
T2                                       SELECT exists -> false
T3              INSERT VIP-42
T4                                       INSERT VIP-42
T5              COMMIT                   COMMIT
```

If the table lacks a constraint, both can write successfully. This is a **check-then-act race condition**.

With `UNIQUE(tenant_id, membership_code)`, the DB coordinates uniqueness checks under concurrent writes. One transaction may wait on the other, and if both contend for the same value, **both cannot commit** two rows violating the same constraint.

**Never assume a preceding SELECT prevents races**, even inside a transaction at the default isolation level. Database constraints are the direct safeguard for uniqueness invariants.

### Snapshots and Uniqueness

In PostgreSQL, uncommitted rows may not be visible in another transaction's normal snapshot, yet unique index checks still account for conflicts with concurrent transactions. Thus a uniqueness error or lock wait can happen even if an earlier `SELECT` returned "no rows."

This also explains why conflict handling is not simply `if (!exists) save`. Decisions must rely on actual `INSERT` outcomes and transaction state.

## 12. INSERT, ON CONFLICT, and Idempotent Protocols

In PostgreSQL, `INSERT ... ON CONFLICT` helps handle contention on a unique index or constraint during INSERT. Example:

```sql
INSERT INTO orders (
    tenant_id, order_id, customer_id,
    source_system, external_order_id, status, total_amount
)
VALUES (
    :tenant_id, :order_id, :customer_id,
    :source_system, :external_order_id, 'CREATED', :total_amount
)
ON CONFLICT (tenant_id, source_system, external_order_id)
DO NOTHING
RETURNING order_id;
```

- If inserted, `RETURNING` returns the newly created order ID.
- If skipped due to conflict on the specified key tuple, `RETURNING` returns no rows.
- `DO NOTHING` **does not mean** the new request has the same payload and intent as the prior record.
- After skipping insertion, the application should read the existing mapping and **compare relevant business fields**; if content differs, report a conflict or follow an update contract.

**Concurrency detail:** in PostgreSQL `READ COMMITTED`, an `INSERT ... ON CONFLICT DO NOTHING` can skip insertion due to a conflict with a concurrent transaction whose row is **not yet visible in the same statement's snapshot**. If you need to look up the existing record, use a **separate SELECT afterward**, inside a transaction with an appropriate isolation/retry policy; do not rely on a single nested SQL expression always seeing the row that triggered `DO NOTHING`.

### ON CONFLICT DO UPDATE Does Not Automatically Make Commands Business-Correct

Blind update example:

```sql
INSERT INTO some_table (business_key, value)
VALUES (:business_key, :value)
ON CONFLICT (business_key)
DO UPDATE SET value = EXCLUDED.value;
```

Syntactically valid, yet it can **overwrite finalized business values** if two different requests share the same `business_key`. Only upsert fields allowed to change, apply version/state guards, and retain history when needed. For payments or ledger entries, consider append-only models and adjustment entries rather than arbitrary overwrites.

### Difference Between Uniqueness and Idempotency

| Key | What It Identifies | Example |
| --- | --- | --- |
| `order_id` | An order entity | Order O-17 |
| `(source, external_order_id)` | Mapping of an order code from a source | Partner A, order X-100 |
| `idempotency_key` | An intent to execute a command that may be resent | Initial payment request and retry |
| `message_id` | A message in a processing stream | Event redelivered by a broker |
| `row_version` | State version of a row | Order updated from v5 to v6 |

One order can legitimately receive multiple payments or multiple refunds, depending on business rules. Putting `UNIQUE(order_id)` on a payments table may **forbid valid operations**. Define uniqueness by the true **business unit**, such as provider transaction ID within a provider account namespace.

For safe retries, persist the idempotency key and request fingerprint durably for a sufficient retention period; the same key with a different payload must be detected as a conflict. Many systems must combine unique constraints, idempotency, transactions, and external provider reconciliation.

## 13. Transactions and Constraint Evaluation Timing

Many constraints are checked during statement execution; some types can be **deferred until transaction end** (*deferred*), depending on the engine and declaration.

PostgreSQL example of a deferrable unique constraint:

```sql
CREATE TABLE seat_assignments (
    event_id      UUID NOT NULL,
    attendee_id   UUID NOT NULL,
    seat_number   INTEGER NOT NULL,
    PRIMARY KEY (event_id, attendee_id),
    CONSTRAINT uq_seat_per_event
        UNIQUE (event_id, seat_number)
        DEFERRABLE INITIALLY IMMEDIATE
);
```

If two attendees need to **swap seats** in the same event, an intermediate update might temporarily create a duplicate `seat_number`. Inside a transaction:

```sql
BEGIN;
SET CONSTRAINTS uq_seat_per_event DEFERRED;

UPDATE seat_assignments
SET seat_number = CASE
    WHEN attendee_id = :attendee_a THEN :seat_b
    WHEN attendee_id = :attendee_b THEN :seat_a
    ELSE seat_number
END
WHERE event_id = :event_id
  AND attendee_id IN (:attendee_a, :attendee_b);

COMMIT;
```

If two attendees still share a seat in an event at transaction end, `COMMIT` fails. Keep in mind:

- In PostgreSQL, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, and `EXCLUDE` have respective deferrability support; `NOT NULL` and `CHECK` cannot be deferred in the same way.
- A `DEFERRABLE` constraint cannot serve as the conflict arbiter in PostgreSQL `INSERT ... ON CONFLICT`.
- A `UNIQUE` constraint created via table syntax can be declared deferrable; a **standalone unique index** has no equivalent option.
- Clarify which transactions may enter intermediate states and keep transaction durations reasonably short.

Do not use deferred constraints to mask sloppy write ordering; they are useful when the business genuinely requires intermediate states, but errors can surface at `COMMIT` and Java must handle rollback/response accordingly.

## 14. Referential Integrity and Multiple Operations in One Transaction

Suppose we create an order and order lines:

```sql
BEGIN;

INSERT INTO orders (
    tenant_id, order_id, customer_id,
    source_system, external_order_id, status, total_amount
)
VALUES (
    :tenant_id, :order_id, :customer_id,
    :source_system, :external_order_id, 'CREATED', :total_amount
);

INSERT INTO order_lines (
    tenant_id, order_id, line_no, sku, quantity, unit_price
)
VALUES
    (:tenant_id, :order_id, 1, :sku_a, 2, :price_a),
    (:tenant_id, :order_id, 2, :sku_b, 1, :price_b);

COMMIT;
```

If an order line violates `CHECK` or an FK, the entire transaction must roll back so an order is never treated as complete without its lines. In real applications, the total must be calculated and finalized under tax/discount/rounding rules; the schema here only ensures value domains and **does not prove the total matches line details**.

### DB Writes and Event Publishing

A DB transaction does not cover an HTTP request to an external system. If the application saves an order and crashes before publishing an event, downstream services may never know the order was created.

A common pattern is the **transactional outbox**: in the same transaction, persist the order and an outbox event row. A worker publishes events after commit. Consumers must deduplicate because events can be redelivered.

Uniqueness on `event_id` and `processed_message_id` supports deduplication, but must be scoped properly per consumer and paired with the business transaction. Never mark a message "processed" in a separate transaction before the business side effect completes.

## 15. Java/JDBC: Catching Constraint Errors and Rolling Back Properly

This Java 17 snippet illustrates creating an order inside a transaction. Tables and constraints match the schema above.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

public final class OrderWriter {
    private final DataSource dataSource;

    public OrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public UUID create(
            UUID tenantId,
            UUID customerId,
            String source,
            String externalId,
            BigDecimal total) throws SQLException {

        UUID orderId = UUID.randomUUID();

        String sql = """
                INSERT INTO orders (
                    tenant_id, order_id, customer_id,
                    source_system, external_order_id,
                    status, total_amount
                )
                VALUES (?, ?, ?, ?, ?, 'CREATED', ?)
                """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement statement =
                             connection.prepareStatement(sql)) {
                    statement.setObject(1, tenantId);
                    statement.setObject(2, orderId);
                    statement.setObject(3, customerId);
                    statement.setString(4, source);
                    statement.setString(5, externalId);
                    statement.setBigDecimal(6, total);
                    statement.executeUpdate();
                }

                // Compact example writes only orders; in practice write
                // order_lines and outbox in the SAME transaction.
                connection.commit();
                return orderId;
            } catch (SQLException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

Key points:

- `PreparedStatement` binds parameters safely; never concatenate input data into SQL.
- The database enforces `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, and `CHECK` even if Java already validated.
- `commit()` can throw errors, especially with deferred constraints; the `catch` block covers the commit step as well.
- If an error occurs inside a PostgreSQL transaction, you must **roll back** before reusing the transaction/connection.
- `UUID.randomUUID()` generates an internal ID; it does not replace the uniqueness constraint on `externalId`.
- In Spring environments, a transaction manager handles `commit/rollback`; do not manually manage connections like this if `@Transactional` is active and the framework manages the connection.

### Classifying Errors for Meaningful API Responses

Common PostgreSQL SQLSTATE codes:

| SQLSTATE | Error Type | Handling Strategy |
| --- | --- | --- |
| `23505` | `unique_violation` | Identify which constraint failed; return 409 Conflict or consider idempotent retry |
| `23503` | `foreign_key_violation` | Check related records, tenant scope, and workflow |
| `23502` | `not_null_violation` | Check required fields and input mapping |
| `23514` | `check_violation` | Check value domain and business rules |
| `40001` | `serialization_failure` | Can retry **the entire transaction** if safe to repeat |
| `40P01` | `deadlock_detected` | Retry the entire transaction under bounded policy; investigate root cause |

Never map every `23505` error to "order already exists": it could be a collision on a technical PK, unique email, or source code. When distinguishing constraints, inspect the **constraint name** from driver-provided structured metadata (and authorized deployment rules) rather than parsing localized error message strings. Never return raw SQL, index names, or personal data from exceptions to clients.

**Safe retries:** retry only when the action can be semantically repeated, with a retry limit and deduplication mechanism. Never retry infinitely on a UNIQUE violation for the same key with a different payload.

## 16. JPA/Hibernate and the Boundary Between Validation and Constraints

JPA allows declaring metadata such as:

```java
import jakarta.persistence.*;
import java.util.UUID;

@Entity
@Table(
    name = "membership_accounts",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uq_membership_tenant_code",
            columnNames = {"tenant_id", "membership_code"}
        )
    }
)
public class MembershipAccount {
    @Id
    @Column(name = "account_id", nullable = false)
    private UUID accountId;

    @Column(name = "tenant_id", nullable = false)
    private UUID tenantId;

    @Column(name = "membership_code", nullable = false)
    private String membershipCode;

    protected MembershipAccount() {}
}
```

Mapping metadata **does not prove** the constraint actually exists in production: that depends on schema deployment, DDL migrations, and ORM configuration. In real environments, use controlled migrations, verify actual constraints, and handle errors at the service boundary.

Several notes:

- `@Column(unique = true)` expresses single-column uniqueness for ORM-generated DDL; it does not replace migrations and can miss tenant scoping.
- `@Table(uniqueConstraints = ...)` represents basic composite keys, but cannot replace PostgreSQL-specific partial/expression unique indexes.
- Bean Validation such as `@NotNull` and `@Positive` provides early feedback, yet does not protect all writers or races.
- Constraint exceptions may occur at `flush()` **or `commit()`**; a repository's `save()` call does not necessarily execute SQL immediately.
- When a transaction is marked rollback-only, do not catch the exception and try to keep committing; separate conflict handling outside the failed transaction.

### Illustrative Limits of the Entity

`MembershipAccount` only demonstrates uniqueness metadata. If you need tenant-scoped composite FKs, composite primary keys, soft-delete states, or versions, design entity mappings and DDL consistently. Never assume a two-column `@UniqueConstraint` completes tenant isolation or API authorization.

## 17. How Constraints and Indexes Affect Performance

Enforcing integrity carries **engineering cost**, though omitting constraints is usually far more expensive because corrupted data is hard to repair.

| Structure | Incurred Cost | Benefit |
| --- | --- | --- |
| PK/UNIQUE index | Storage, index writes, WAL, conflict checking | Protects identity/uniqueness and key lookups |
| FK | Reference checks on parent/child changes; potential waits/locks | Prevents orphan records and invalid references |
| CHECK / NOT NULL | Condition evaluation on writes | Blocks invalid values at the source |
| Partial / expression index | Predicate/expression evaluation, index maintenance | Enforces conditional rules; can reduce index size |
| Exclusion constraint | Specialized index and conflict resolution | Protects overlap/range rules |
| Trigger / custom logic | Execution cost, harder observability if complex | Enforces rules not easily expressed as simple constraints |

A unique index is both a constraint and an access path. If a query is already served by an index generated by a PK or UNIQUE constraint, **do not create a duplicate index** just to "speed things up."

Choosing column order in composite indexes/constraints requires considering uniqueness scope **and** query patterns. For instance, `(tenant_id, source_system, external_order_id)` supports lookups specifying tenant and source; a query filtering only on `external_order_id` may not leverage the index prefix well. If another lookup is needed, add a secondary index only after measuring.

For large systems, monitor lock wait times, uniqueness error counts, I/O/WAL, commit latency, and index maintenance costs. Constraints can expose contention bottlenecks when many requests compete for the same key; solve those in the business model or load distribution, not by deleting constraints to hide the problem.

## 18. Adding Constraints to Tables That Already Have Data

Production data may have existed for years before a team adds a uniqueness rule. Never assume `ALTER TABLE ADD UNIQUE` will succeed or leave uptime unaffected.

### 18.1. Surveying Duplicate Data

For a legacy table `legacy_orders` and external code tuple needing uniqueness:

```sql
SELECT
    tenant_id,
    source_system,
    external_order_id,
    COUNT(*) AS duplicates
FROM legacy_orders
GROUP BY tenant_id, source_system, external_order_id
HAVING COUNT(*) > 1
ORDER BY duplicates DESC;
```

Also inspect:

- Do key columns contain NULLs or empty strings?
- Are there Unicode characters, whitespace, case differences, or external system codes needing normalization?
- Do two duplicate-code rows represent the same entity, or two valid entities sharing a code?
- Which FKs, payments, audit logs, and outbox rows point to rows that might need merging?
- Does the new rule apply to all data or only active states?

**Never arbitrarily delete "duplicate" rows** just to make a migration pass. Business decisions are required to preserve history and update references consistently.

### 18.2. Adding a Unique Index in a Controlled Manner

In PostgreSQL, consider:

```sql
-- Example on a legacy table lacking an equivalent index.
-- Run outside a transaction block.
CREATE UNIQUE INDEX CONCURRENTLY uq_legacy_external_order
ON legacy_orders (tenant_id, source_system, external_order_id);
```

`CREATE INDEX CONCURRENTLY` reduces certain write-blocking locks while building an index, yet:

- It still consumes CPU/I/O/WAL and can take a long time if many transactions are active.
- It can fail if duplicate data exists or concurrent writes create duplicates during the build.
- On failure, PostgreSQL can leave behind an **invalid index**; check the catalog and clean up per runbook before retrying.
- It cannot run inside a transaction block.
- For keys with nullable columns, default uniqueness still follows NULL semantics; pick the right policy before creating the index.

If the index is eligible (non-partial, non-expression, compatible settings), it can be attached to a `UNIQUE` constraint via `ALTER TABLE ... ADD CONSTRAINT ... UNIQUE USING INDEX ...`. Do not use this procedure for partial or expression unique indexes, as they are incompatible with standard constraint syntax.

### 18.3. Adding FK/CHECK on Legacy Data

PostgreSQL supports `NOT VALID` followed by `VALIDATE CONSTRAINT` for certain constraints like FK and CHECK:

```sql
-- Standalone example on a legacy table with the relevant columns.
ALTER TABLE legacy_order_lines
ADD CONSTRAINT fk_legacy_lines_order
FOREIGN KEY (tenant_id, order_id)
REFERENCES legacy_orders (tenant_id, order_id)
NOT VALID;

-- After fixing invalid rows:
ALTER TABLE legacy_order_lines
VALIDATE CONSTRAINT fk_legacy_lines_order;
```

Ensure the parent table already has an eligible referenced key `(tenant_id, order_id)`; otherwise the statement fails. `NOT VALID` does not mean new writes may violate the constraint: for PostgreSQL FKs/CHECKs, the new constraint is enforced on new writes while legacy rows await the validation step.

**There is no general `UNIQUE NOT VALID` shortcut** to skip checking old uniqueness in PostgreSQL; to add uniqueness without excessive disruption, clean duplicates and use an appropriate index-building/migration strategy.

### 18.4. Safe Rollout Sequence

1. Finalize business rules, scope, NULL handling, and historical data to preserve.
2. Run discovery queries, quantify conflicts, and categorize root causes.
3. Update new writers to follow the contract; maintain race protection during transition.
4. Clean/reconcile historical data in batches and verify references.
5. Create constraints/indexes in a way that minimizes downtime for your DB version.
6. Verify the constraint actually exists, the index is valid, and perform controlled violation tests.
7. Monitor emerging errors, lock waits, p95 write latency, and newly created records.
8. Remove legacy compatibility write paths only after confirming all producers have switched.

If primary keys or uniqueness must change on partitioned data, migration plans are more complex; check each child table, consumer, replication, and backup.

## 19. Verifying Constraints in Testing and Operations

A system can have correct DDL on a developer's laptop while missing constraints in production because a migration failed or never ran. Verification must check the **actual schema of the target environment**.

### 19.1. Key Verification Scenarios

| Test | Expected Outcome |
| --- | --- |
| Insert two rows with the same UNIQUE tuple in the same tenant | Second row rejected or handled per upsert contract |
| Insert two rows with the same code in different allowed tenants/namespaces | Both accepted |
| Insert NULL key or empty email | Behavior matches `NOT NULL`, unique semantics, and input rules |
| Insert an order referencing a customer from another tenant | Composite FK rejects |
| Insert an order line with `quantity <= 0` | CHECK rejects |
| Two requests concurrently inserting the same key | Two violating rows cannot both commit |
| Restore a soft-deleted record whose email collides | Partial uniqueness rejects on conflict |
| Swap two seats in a transaction with deferred unique | Commit succeeds only if final state is valid |
| Migration encounters historical duplicates | Detected and resolved before marking complete |
| Restore backup then replay events | Uniqueness and FKs stay consistent; retries do not duplicate records |

**Do not write tests that merely mirror DDL structure.** Test error-prone business boundaries: two independent threads/transactions, retries after timeouts, NULLs, case-folding, soft-delete/restore, and legacy imports. For concurrent tests, use a real DB or equivalent environment, because mock repositories do not simulate database uniqueness or locking mechanics.

### 19.2. Monitoring Integrity Errors

Useful metrics:

- Constraint violation counts by constraint name and business operation (without logging sensitive data).
- Duplicate order creation or idempotent retry rates.
- FK violations from imports and workers.
- Transaction rollback, deadlock, and serialization failure rates.
- Lock/commit wait times and changes in p95/p99 write latency.
- Orphan records discovered in systems lacking FKs or in external stores.
- Migration state, invalid unique indexes, and backfill progress.

A spike in UNIQUE errors can signal **excessive API retries**, a broken idempotency protocol, or shifting user behavior. Before "reducing errors" by dropping a constraint, identify the root cause in the request layer and business model.

### 19.3. Backup, Recovery, and External Data

Backups of a transactional database must restore to a **consistent logical point in time** across tables sharing FKs and mappings. Restoring orders from one timestamp and external ID mappings from another can cause misidentification during replay.

If data also lives in object storage, search indexes, or external systems, DB constraints alone cannot guarantee cross-store consistency. Define the authoritative source, reconciliation mechanisms, and projection rebuilds. RPO/RTO must also be verified via real restores, including idempotency and outbox state tables.

## 20. Case Study: Multi-Tenant Course Enrollment

An online learning platform manages `students`, `courses`, and `enrollments`. Requirements:

- Each student belongs to one tenant.
- Each course belongs to one tenant.
- A student may have **only one active enrollment** per course; cancelled enrollments can be recreated as a new enrollment.
- Enrollments have a start date and status; APIs may be retried.
- Enrolling a tenant A student into a tenant B course must be prevented.

Illustrative PostgreSQL design:

```sql
CREATE TABLE students (
    tenant_id UUID NOT NULL,
    student_id UUID NOT NULL,
    display_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, student_id)
);

CREATE TABLE courses (
    tenant_id UUID NOT NULL,
    course_id UUID NOT NULL,
    title TEXT NOT NULL,
    PRIMARY KEY (tenant_id, course_id)
);

CREATE TABLE enrollments (
    tenant_id UUID NOT NULL,
    enrollment_id UUID NOT NULL,
    student_id UUID NOT NULL,
    course_id UUID NOT NULL,
    state TEXT NOT NULL
        CHECK (state IN ('ACTIVE', 'CANCELLED', 'COMPLETED')),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, enrollment_id),
    FOREIGN KEY (tenant_id, student_id)
        REFERENCES students (tenant_id, student_id),
    FOREIGN KEY (tenant_id, course_id)
        REFERENCES courses (tenant_id, course_id)
);

-- Only one ACTIVE enrollment per student and course
-- within the same tenant.
CREATE UNIQUE INDEX uq_active_enrollment
ON enrollments (tenant_id, student_id, course_id)
WHERE state = 'ACTIVE';
```

**Analysis:**

1. PK `(tenant_id, enrollment_id)` identifies a specific enrollment instance, even after cancellation.
2. Tenant-composite FKs block cross-organization references.
3. The partial unique index prevents two `ACTIVE` enrollments for the same student/course in a tenant.
4. If both `ACTIVE` and `COMPLETED` must be mutually exclusive, the predicate `state = 'ACTIVE'` is **not enough**; redefine the rule.
5. When cancelling an enrollment, the old row can preserve history; a new enrollment with a new ID can be created.
6. API retries of the same request should use an idempotency key or intent recognition mechanism, separate from current-state uniqueness.
7. If transitioning `CANCELLED → ACTIVE`, the DB checks the partial unique index and rejects if another ACTIVE enrollment already exists.
8. If tuition, progress, or study time must be coordinated across tables, additional transactions and rules are needed.

### Self-Check Questions

1. Why can `UNIQUE(order_id)` on a payment table be the wrong constraint, even if it seems to "prevent duplicate payments"?
2. When is `UNIQUE(tenant_id, external_id)` missing scope information?
3. Why does default `UNIQUE(email)` not forbid multiple `NULL` values in PostgreSQL?
4. When you want emails to be non-empty and non-duplicate, which constraints must be combined?
5. What consequence does a partial unique index for active records have when restoring a soft-deleted record?
6. Why might `CHECK(quantity > 0)` fail to reject `NULL`?
7. Which bug does a tenant-composite FK prevent that an FK on only the local ID can miss?
8. Why can two requests both seeing `exists == false` still collide on `INSERT`?
9. Does `ON CONFLICT DO NOTHING` prove two requests share the same payload?
10. What differs between a `UNIQUE DEFERRABLE` constraint and a direct unique index in PostgreSQL?
11. When is an exclusion constraint needed instead of UNIQUE?
12. Why can a simple `CHECK` not protect the total amount across multiple order lines?
13. When adding UNIQUE to an old table with duplicate rows, what must be surveyed and resolved?
14. How can `CREATE UNIQUE INDEX CONCURRENTLY` fail and what must be checked after failure?
15. Why can constraint errors surface during Java's `commit()` instead of `save()`?
16. How do you test contention between two transactions without relying on a mock repository?
17. Why does knowing an order's primary key not mean a user is authorized to read that order?
18. During recovery and event replay, what properties must mapping/idempotency tables have to avoid creating duplicate data?

**Extension exercise:** extend the `enrollments` schema with a **15-minute seat reservation**. Design how to prevent two requests from taking the course's last spot, expire stale holds, handle retries, and synchronize payment state. Explain which parts can be expressed with UNIQUE/CHECK/FK and which require transactions and business concurrency control.

Unique constraints and data integrity form the foundation for a persistence system to **protect business truth right at the storage layer**. `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, and `FOREIGN KEY` uphold distinct invariants; transactions, isolation, and conflict handling keep those invariants intact across concurrent writes. When a team designs the right uniqueness scopes, clarifies NULL and status semantics, inspects legacy data before migrations, and handles errors deliberately in Java, they reduce duplicate data, avoid broken references, and establish a reliable basis for querying, backup, recovery, and schema evolution.
