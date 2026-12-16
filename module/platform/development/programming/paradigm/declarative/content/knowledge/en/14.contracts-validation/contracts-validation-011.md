# Ensuring Critical Conditions Still Hold at the Persistence Boundary

An application can check data thoroughly before writing to the database, yet that is not enough to guarantee data stays valid. Multiple requests can run concurrently; data can be written by a background job, another service, an admin tool, or a bulk import. An in-memory check reflects only the state seen by a process at check time. By the time data is written, state may already have changed.

Therefore, critical conditions of the data domain must be protected at the **persistence boundary**. The database is the final place capable of enforcing shared rules across all write paths accessing the same dataset. Mechanisms such as `NOT NULL`, `CHECK`, `UNIQUE`, primary keys, foreign keys, transactions, concurrency locks, and conditional indexes help preserve invariants even when multiple components write simultaneously.

In declarative programming, we describe what must hold for persisted data. The DBMS checks those conditions when performing write operations or committing transactions. Applications still need early validation to return clear messages, yet final validity must be protected where data is actually stored.

## 1. Why Is Application-Level Validation Insufficient?

Suppose a booking system must ensure a seat has at most one active booking. A naive implementation often takes two steps:

1. Query whether the seat already has a booking.
2. If none exists, create a new booking.

For a single isolated request, this appears to work. However, two requests can execute concurrently:

```text
Request A: SELECT -> no booking yet
Request B: SELECT -> no booking yet
Request A: INSERT booking
Request B: INSERT booking
```

Without a database constraint, both requests can succeed in writing. As a result, one seat has two bookings even though each request checked beforehand.

This is a *time-of-check to time-of-use* (TOCTOU) race condition: the condition held at check time, but no longer held at use time. Other reasons application validation is insufficient include:

- Multiple instances of the same service running concurrently.
- Another API or background job writing to the same table.
- Data imported or edited via administrative tools.
- A request reading from a cache or stale replica.
- Another transaction modifying data between read and write.

If an invariant must hold across all committed data, a storage-layer mechanism must protect it. Application validation provides early detection and better UX; database constraints and transactions protect correctness against contention and multiple write paths.

## 2. Choosing Where to Protect Each Kind of Condition

Not every rule can or should live solely inside the database. Choose the appropriate responsible layer:

| Condition Type | Typical Appropriate Place | Example |
|---|---|---|
| Structure and domain of a single column | Database constraint and application validation | `quantity > 0`, `email NOT NULL` |
| Unique identifier | Primary key or unique constraint/index | An invoice code unique within a tenant |
| Referential relationship | Foreign key | Order line must belong to an existing order |
| Cross-row relationship | Unique/exclusion constraint, transaction, locks, or suitable data model | One seat has at most one active booking |
| Business permissions by caller | Authorization in service; optionally supplemented with row-level security | Users edit only their own resources |
| Rules spanning multiple systems | Workflows, sagas, outboxes, and reconciliation | Order service and shipping system |
| Presentation and feedback rules | Application/UI validation | Showing errors next to input fields |

The principle is placing invariants at the lowest layer that can consistently protect all write paths, while keeping higher-level checks to interpret business logic and return friendly errors. A database constraint does not replace authorization, and an API validator does not replace storage constraints.

## 3. `NOT NULL` and `CHECK`: Protecting Values on Each Row

`NOT NULL` requires a column to have a value. `CHECK` requires an expression on a row not to evaluate to false under DBMS semantics.

```sql
CREATE TABLE order_line (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

In the example:

- `order_id` and `line_no` must not be missing.
- `quantity` must be a positive integer.
- `unit_price` must not be negative.
- The pair `(order_id, line_no)` uniquely identifies a line within an order.

### 3.1. Note on `NULL` in `CHECK`

SQL uses three-valued logic: `TRUE`, `FALSE`, and `UNKNOWN`. In many DBMSs, a `CHECK` rejects a row when the expression is `FALSE`; an `UNKNOWN` expression caused by `NULL` is not treated as `FALSE`. Thus:

```sql
quantity INTEGER CHECK (quantity > 0)
```

does not necessarily reject `quantity = NULL`. If a column is required to have a value, combine it with `NOT NULL`:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

This is an important example of understanding constraint semantics rather than glancing at an expression that merely looks reasonable.

### 3.2. `CHECK` Suits Conditions on a Single Row

`CHECK` typically suits relationships among columns in the same row:

```sql
CHECK (start_at <= end_at)
CHECK (discount >= 0 AND discount <= subtotal)
CHECK (min_quantity <= max_quantity)
```

Do not rely on `CHECK` to inspect data in other rows or sum across an entire table. Syntax and referencing capabilities depend on the DBMS; many DBMSs do not support or guarantee correctness for subqueries inside `CHECK`. For cross-row invariants, consider unique/exclusion constraints, locks, transactions, or alternative data models.

## 4. `PRIMARY KEY` and `UNIQUE`: Protecting Identifiers

A primary key (`PRIMARY KEY`) identifies each row using a unique, non-null value or combination of values. `UNIQUE` protects uniqueness for a column or group of columns.

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(320) NOT NULL,
    CONSTRAINT uq_customer_tenant_email UNIQUE (tenant_id, email)
);
```

In this model, the same tenant cannot have two customers with the same email under the database's comparison/collation rules. Different tenants can still use the same email.

### 4.1. `UNIQUE` and `NULL` Differ Across DBMSs

Do not assume every DBMS handles multiple `NULL` values in a unique constraint identically. For example, PostgreSQL by default allows multiple rows with `NULL` in a unique column because `NULL` is not considered equal to `NULL` in standard comparisons; PostgreSQL also offers `NULLS NOT DISTINCT` in supported versions to change this behavior. Other DBMSs have their own rules.

If an identifier value is mandatory, declare `NOT NULL` alongside `UNIQUE`. If you want multiple missing values while requiring present values to be unique, understand your DBMS's behavior and test against the actual dialect.

### 4.2. Unique Constraints and Unique Indexes

Many DBMSs implement unique constraints via a unique index. Some systems also allow creating unique indexes directly, including conditional indexes (*partial* or *filtered unique indexes*). Choose the approach matching the DBMS and purpose: constraints declare data invariants in the schema; conditional indexes can enforce uniqueness within a subset of rows.

## 5. Foreign Keys: Protecting Referential Relationships

Foreign keys guarantee that a referenced value points to a valid row in the parent table by the specified key.

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
);
```

The database rejects creating an order with a nonexistent `customer_id`, or deleting a referenced customer if deletion is disallowed per constraint configuration.

Foreign keys can specify behavior when a parent row is deleted or updated:

- `RESTRICT` or `NO ACTION`: reject while referencing child rows remain, with differences in check timing depending on the DBMS and constraint deferrability.
- `CASCADE`: propagate delete/update to child rows per the declared rule.
- `SET NULL`: set the referencing column in child rows to `NULL`, requiring that column to allow null.
- `SET DEFAULT`: set to the default value if supported by the DBMS and constraint configuration.

Choosing behavior must be based on business meaning. `ON DELETE CASCADE` is convenient for data whose lifecycle depends wholly on the parent row, yet dangerous if child rows must be retained as history or audit records.

### 5.1. Foreign Keys Do Not Automatically Solve All Scope Issues

If data is partitioned by tenant, referencing `customer_id` alone may not guarantee an order belongs to the right tenant. A model can use composite keys:

```sql
CREATE TABLE customer (
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer(tenant_id, customer_id)
);
```

A composite foreign key ensures the tenant-and-customer pair exists together in the parent table. This turns tenant ownership into a storage invariant. The application must still authenticate and verify that the caller has permission to act on that tenant.

## 6. Cross-Row Invariants: One Seat Has Only One Active Booking

Suppose a booking table stores historical statuses, yet each seat may have only one booking in `HELD` or `CONFIRMED` status at any logical time. A simple unique constraint on `seat_id` would forbid historical bookings as well, so it does not fit the requirement.

In PostgreSQL, a partial unique index can be used:

```sql
CREATE UNIQUE INDEX uq_active_booking_per_seat
ON booking(seat_id)
WHERE status IN ('HELD', 'CONFIRMED');
```

Only rows satisfying the predicate participate in the unique index. When a booking transitions to `CANCELLED` or `EXPIRED`, that row leaves the protected subset; a new booking can then be created.

Partial/filtered indexes are a DBMS-dependent feature. If the DBMS does not support them, you may need a separate reservation table, a normalized status column, another constraint design, or transactions with appropriate locking.

### 6.1. Do Not Arbitrarily Use Current Time in Index Predicates

An idea that sounds natural is creating a unique index only for rows with `expires_at > CURRENT_TIMESTAMP`. However, index predicates generally must be immutable/stable per DBMS rules; expressions depending on current time change as the clock ticks and may be disallowed or fail to update the index over time.

A cleaner design uses explicit booking statuses. A transaction or worker transitions expired holds to `EXPIRED`; the partial unique index protects active statuses. State transition must happen safely before reassigning the seat.

## 7. Exclusion Constraints and Non-Overlapping Intervals

Some invariants are not uniqueness of a single value. For example, the same meeting room cannot have two overlapping bookings. In PostgreSQL, an exclusion constraint can protect this kind of relationship:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_booking (
    booking_id BIGINT PRIMARY KEY,
    room_id BIGINT NOT NULL,
    during TSTZRANGE NOT NULL,
    EXCLUDE USING gist (
        room_id WITH =,
        during WITH &&
    )
);
```

This constraint rejects two rows if they share the same `room_id` and their time ranges intersect under the range overlap operator `&&`. Clarify whether intervals are closed or half-open at endpoints—for example, `[start, end)` commonly allows one meeting to end at the exact moment the next meeting begins.

Exclusion constraints and range types are PostgreSQL-specific features. In other DBMSs, use locks, transactions with appropriate isolation, time-slot tables, or another storage model. Do not replace them with a plain overlap-checking `SELECT` followed by `INSERT` without concurrency protection.

## 8. Transactions: Keeping Multiple Changes Within One Unit

A business operation may change multiple rows yet must be treated as a single unit. Money transfer is an example:

1. Debit the source account balance.
2. Credit the destination account balance.
3. Record the transfer history.

If step 1 succeeds and step 2 fails, data becomes corrupted without rollback. Transactions group operations and commit only when the entire unit of work succeeds.

```sql
BEGIN;

UPDATE account
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount;

-- Application must verify affected row count is 1.

UPDATE account
SET balance = balance + :amount
WHERE account_id = :target_id;

-- Verify affected row count and insert transfer record.

COMMIT;
```

This is a flow outline; the application must roll back if any step fails conditions, check source/target accounts, verify matching currency, and keep related updates inside the same transaction. Placeholders like `:amount` are named-parameter syntax common in frameworks; plain JDBC typically uses `?`, the PostgreSQL protocol uses `$1`, `$2`, and SQL Server typically uses `@name`.

### 8.1. Atomicity Does Not Automatically Guarantee Every Invariant

Transactions guarantee atomicity of operations within the transaction boundary, yet do not automatically make all logic correct. If the `UPDATE` lacks `balance >= :amount`, a transaction can still commit a negative balance. Combine transactions with `CHECK (balance >= 0)` and proper update predicates.

Transactions also do not by default cover side effects outside the database such as sending emails, calling payment gateways, or publishing messages. Those effects need separate designs such as transactional outboxes, idempotency, and retry mechanisms.

## 9. Protecting Read-Modify-Write Operations Under Contention

When multiple transactions modify the same row concurrently, several common strategies apply.

### 9.1. Conditional Updates

Instead of reading a value and computing in the application, push the condition into the update statement itself:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;
```

If the affected row count equals 1, the deduction occurred while the condition held. If it equals 0, inventory was insufficient or no matching product existed. The DBMS executes the statement atomically, eliminating the gap between checking and updating in separate read-then-write steps.

Keep `CHECK (available >= 0)` as well to protect the invariant against other write paths and application bugs.

### 9.2. Pessimistic Locking

A transaction can lock rows before checking and modifying:

```sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = :product_id
FOR UPDATE;

-- Check quantity and update within the same transaction.

COMMIT;
```

`FOR UPDATE` is common syntax in PostgreSQL and several other DBMSs, though locking details and syntax vary across DBMSs. Locks must be held within the transaction; do not hold them longer than necessary as that reduces throughput and causes contention waits.

### 9.3. Optimistic Locking

When conflicts are infrequent, use a `version` column:

```sql
UPDATE document
SET body = :new_body,
    version = version + 1
WHERE document_id = :id
  AND version = :expected_version;
```

If one row is updated, the caller wrote based on the expected version. If zero rows are updated, data changed since the caller read it; the application must reload, merge, or report a conflict.

Optimistic locking detects stale updates, yet does not replace unique constraints or foreign keys. It protects a specific kind of update conflict on the checked version.

## 10. Isolation Levels and Transaction Limits

Isolation levels define anomalies transactions may observe when running concurrently. DBMSs implement them differently, but commonly discussed phenomena include:

- **Dirty read:** reading uncommitted data from another transaction.
- **Non-repeatable read:** re-reading the same row and getting a different value because another transaction committed.
- **Phantom read:** re-running the same condition query and seeing the matching row set change.
- **Lost update:** one transaction's update overwrites another transaction's change.
- **Write skew:** transactions read an overlapping dataset and write to disjoint rows whose combined result breaks a shared invariant.

Do not assume isolation-level names produce identical behavior across every DBMS. Some systems use MVCC, some combine locking; `SERIALIZABLE` may detect conflicts and require the application to retry the transaction.

### 10.1. Constraints Are Often Stronger Barriers Than Application Checks

Unique constraints protect uniqueness even when two transactions try to insert simultaneously. One transaction succeeds; the other is rejected when the conflict is detected. This is usually simpler and more reliable than building a custom "check first then insert" flow.

For complex invariants that cannot be expressed directly as constraints, choose an appropriate isolation level, locks, or data model. If using serializable transactions, the application must be ready to retry the entire transaction on serialization failures—not merely retry the final statement.

## 11. Idempotency: Preventing One Request from Applying Multiple Times

Retries are necessary on timeouts or network failures, yet callers may not know whether the previous transaction committed. Resubmitting a payment or order-creation request can create duplicate records.

A common pattern is a unique idempotency key per business scope:

```sql
CREATE TABLE payment_request (
    tenant_id BIGINT NOT NULL,
    idempotency_key VARCHAR(100) NOT NULL,
    request_hash VARCHAR(64) NOT NULL,
    payment_id BIGINT,
    response_payload JSONB,
    PRIMARY KEY (tenant_id, idempotency_key)
);
```

`JSONB` is a PostgreSQL data type; in other DBMSs, use the JSON type or equivalent payload storage type supported by the engine.

When receiving a request:

1. Create or claim the idempotency key inside a transaction.
2. If the key did not exist, run business logic and store the result.
3. If the key already exists with the same request content, return the recorded result per the contract.
4. If the key already exists with different content, reject because the caller misused the key.

The composite primary key enforces uniqueness in the database. The application must still design processing status, mid-flight failures, and response persistence so retries can safely recover the right outcome. Idempotency does not automatically make all external side effects happen once; outboxes or destination-side idempotency are still needed where appropriate.

## 12. Deferred Constraints and Update Ordering

Some operations temporarily create intermediate states that violate a constraint, while the final state at transaction end is valid. Examples include swapping two uniquely constrained values or creating two mutually referencing rows in one transaction.

Some DBMSs, including PostgreSQL, support *deferrable constraints*:

```sql
ALTER TABLE task_dependency
ADD CONSTRAINT fk_task_dependency
FOREIGN KEY (depends_on_task_id)
REFERENCES task(task_id)
DEFERRABLE INITIALLY DEFERRED;
```

The constraint is checked at commit time rather than after each statement, according to deferral configuration. This does not mean invalid data can be committed; the transaction must still satisfy the constraint at the final check point.

Deferrability and supported constraint types vary across DBMSs. Use them only when necessary, because errors surface at commit rather than at the statement creating the intermediate state, making diagnosis harder.

## 13. Migrations: Adding Invariants to Existing Data

Adding a constraint to a table already holding data is not just a schema change. Legacy rows may violate the new rule; full-table validation may lock or impact system load depending on the DBMS.

A safe rollout process typically includes:

1. **Inspect existing data:** locate nulls, duplicates, orphan references, or out-of-range values.
2. **Clean data:** remediate or handle exceptions per business decisions.
3. **Deploy compatible application code:** ensure all new write paths obey the rule.
4. **Create the constraint/index:** choose a method suitable for the DBMS and table scale.
5. **Validate legacy data:** verify the entire dataset satisfies the condition.
6. **Remove transitional logic:** remove temporary checks or legacy compatibility code once safe.

### 13.1. Expand-and-Contract

For systems requiring zero-downtime deployment, an expand-and-contract strategy can be used:

- **Expand:** add compatible columns or constraints, allowing old and new versions to operate concurrently during transition.
- **Backfill:** update legacy data in batches, monitoring progress and errors.
- **Switch:** shift the application to read/write the new model.
- **Validate:** verify invariants across the entire dataset.
- **Contract:** drop old columns, write paths, or rules once no version depends on them.

Do not add `NOT NULL` or unique constraints to large tables without inspecting data and lock impact. Online/concurrent index creation syntax, phased constraint validation, and lock levels depend on the DBMS; check documentation and test on production-like data.

### 13.2. Constraint Failures During Migration

If a migration fails because legacy rows violate the constraint, do not silently drop the constraint just to let deployment proceed. Identify violating rows, decide how to fix the data, re-run validation, and finish only once the invariant is protected. For critical data, migrations need logging, reconciliation counts, and a recovery plan.

## 14. Multi-Tenant Data Protection and Access Control

In multi-tenant systems, invariants are not merely "foreign key points to an existing row". Relationships must point to rows belonging to the right tenant. You can use composite keys as in the foreign-key example, or combine with row-level security (RLS) if the DBMS supports it.

RLS can restrict which rows a database role may read or modify by policy. However:

- Policies must be configured and tested using the exact role the application connects with.
- Connections using admin or table-owner privileges may bypass policies depending on DBMS and configuration.
- Session context or tenant identifiers must be set securely, never trusting arbitrary caller-supplied values.
- RLS does not replace composite foreign keys when referential consistency across tenants must be enforced.

Access control is a separate protective layer. Constraints ensure data has valid structure; authorization/RLS determines who is allowed to view or mutate data.

## 15. Transactional Outbox for External Side Effects

Suppose after creating an order, the application must publish an `OrderCreated` event to a message broker. If the order commits and publishing fails, the system has an order with no event. If publishing happens first and the transaction rolls back, consumers receive an event for a nonexistent order.

A transactional outbox bridges this gap by writing business data and an outbox row in the same transaction:

```sql
BEGIN;

INSERT INTO orders(order_id, customer_id, status)
VALUES (:order_id, :customer_id, 'CREATED');

INSERT INTO outbox(event_id, aggregate_id, event_type, payload)
VALUES (:event_id, :order_id, 'OrderCreated', :payload);

COMMIT;
```

The `payload` column in the outbox table can be `JSONB` in PostgreSQL or a schema-controlled JSON/text type in other DBMSs.

A background publisher reads unsent outbox rows and publishes them to the broker. Publishing can be retried; consumers must handle `event_id` idempotently because outboxes usually guarantee at-least-once delivery rather than end-to-end exactly-once delivery.

Outboxes bind event emission to the data commit within one database transaction. They do not turn a distributed workflow into an atomic transaction; delivery status, retries, dead-lettering, and deduplication must still be monitored.

## 16. Performance and Operations of Constraints

Constraints protect correctness, yet carry costs. Unique constraints require index checks; foreign keys require verifying parent rows; check constraints evaluate expressions; locks can make transactions wait on one another.

Key considerations:

- Choose keys and indexes that support relationship-checking queries.
- For foreign keys, consider indexing child-table columns if joins, parent deletes, or parent updates need fast lookups; many DBMSs do not automatically index the child side.
- Avoid overly long transactions and lock resources in a consistent order to reduce deadlocks.
- Monitor constraint violations, deadlocks, lock waits, and serialization retries.
- Check query plans and commit latency after adding indexes/constraints.
- Do not disable constraints on normal write paths just to speed up writes if doing so breaks invariants.

If a constraint causes high overhead, measure and optimize the model, indexes, or transactions. Never remove critical data guardrails without an equivalent protective mechanism.

## 17. Mapping Storage Errors to Business Errors

Databases typically return error codes or constraint names when operations violate constraints. Applications should map known errors into stable business responses:

| Storage Error | Potentially Appropriate Business Response |
|---|---|
| Unique violation on idempotency key | Return processed request result or key conflict |
| Unique violation on seat booking | Seat was just booked by someone else |
| Foreign key violation | Referenced resource is no longer valid |
| Check violation on quantity | Quantity is outside the permitted domain |
| Optimistic version conflict | Data has changed; ask caller to reload |
| Serialization failure | Retry the full transaction per policy |

Do not parse free-form error message strings for business decisions because wording changes by version, driver, or locale. Use SQLSTATE, vendor error codes, and constraint names when reliably supplied by the driver.

Internal logs should include correlation ID, constraint name, operation type, and sufficient context for investigation. Never return raw SQL, sensitive table names, or internal data directly to end users.

## 18. Testing Invariants at the Persistence Boundary

Validator unit tests are valuable, yet they do not prove the database actually enforces constraints. Integration tests running on a production-compatible DBMS and version are essential, because constraint syntax and semantics vary across engines.

Test categories to include:

1. **Valid values:** inserts/updates succeed with valid data.
2. **Boundary values:** test min, max, empty, null, and numeric precision.
3. **Constraint violations:** test duplicate keys, orphan foreign keys, and failing checks.
4. **Transaction rollback:** intentionally fail a mid-transaction step and verify no partial changes remain.
5. **Concurrency:** two transactions simultaneously book one seat or claim one idempotency key; only one valid outcome commits.
6. **Optimistic locking:** two callers update the same version; one caller receives a conflict.
7. **Tenant isolation:** attempt creating cross-tenant references and verify the database rejects them.
8. **Migrations:** run migrations on a dataset copy containing valid rows, invalid rows, and realistic table sizes.
9. **Outbox/retry:** commit data while simulating publisher failure; verify events resend without duplicate application by consumers.
10. **DB privileges:** run tests using the real application database role, not only a superuser.

### 18.1. Concurrency Testing Needs Explicit Synchronization

To reproduce race conditions, open two separate connections and use a barrier/latch so both transactions reach the check point before proceeding to write. Once both finish, verify invariants by querying the database directly.

Do not simply spawn two threads and hope they collide at the right instant. A reliable concurrency test controls relative ordering enough to trigger the target scenario, with timeouts to avoid hanging the suite.

## 19. Checklist for Protecting Invariants at the Persistence Boundary

1. Which invariants must hold for every committed row?
2. Is the condition on one column, one row, multiple rows, or relationships across tables?
3. Can `NOT NULL`, `CHECK`, `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, or exclusion constraints be used?
4. Are `NULL`, collation, and uniqueness semantics of the DBMS thoroughly understood?
5. Is tenant ownership protected by composite keys or an equivalent mechanism?
6. Is there a race between checking and writing?
7. Are conditional updates, pessimistic locks, optimistic locks, or specific isolation levels needed?
8. Do multiple changes need to sit within the same transaction?
9. Could retries create duplicate side effects; is an idempotency key present?
10. Do external side effects need a transactional outbox or saga?
11. Will a new constraint fail on legacy data; how are migration, backfill, and validation rolled out?
12. Are there indexes supporting relationship checks and related queries?
13. How are constraint errors mapped to business errors and observed?
14. Do integration tests run on a real DBMS, including concurrency and tenant boundaries?
15. Does the application role have least privilege while still remaining protected by constraints and policies?

Critical conditions must remain true after data is persisted, even when multiple requests or services operate simultaneously. Placing invariants at the persistence boundary ensures all write paths share one consistent rule; transactions and concurrency mechanisms keep related changes in valid state; migrations and integration tests ensure those rules endure throughout the system lifecycle. This turns business requirements into data contracts enforceable and verifiable by the DBMS.
