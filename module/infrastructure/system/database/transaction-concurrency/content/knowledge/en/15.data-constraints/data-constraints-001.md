# Prefer Database Constraints for Directly Expressible Invariants

A transactional system often has rules that data must always obey: identifiers must not be duplicated, emails must be unique, orders must reference an existing customer, balances must not be negative, or each seat can only be booked once. Such rules are called **data invariants**.

When an invariant can be expressed directly with a database constraint, prefer having the database enforce it. `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, `FOREIGN KEY`, and specialized constraints or indexes protect data right at the storage layer, even when multiple transactions or multiple applications write concurrently.

Application-level checks remain useful for returning early feedback and improving user experience. However, a `SELECT` check before an `INSERT` cannot by itself guarantee uniqueness when two transactions run concurrently. Both can read that the data does not exist yet and then both insert. A database constraint is the final line of defense for invariants that the database can verify atomically and in accordance with transaction semantics.

## 1. Data Invariants and Sources of Enforcement

An invariant is a condition that must hold true for any accepted data state. Examples:

- Each row in `accounts` has a unique `id`.
- Each login email belongs to only one account.
- An order must reference an existing customer.
- Inventory quantity must not be less than `0`.
- A seat on a trip must not have two active bookings.
- Only one active record within a group may exist.

If checked only in Java or at the API layer, every write path must remember to execute the exact same logic. A batch job, admin script, new service, or directly executed SQL statement could bypass that check. Database constraints apply to write paths going through the database and can protect data regardless of which application is the caller.

A useful division of responsibilities:

| Layer | Responsibility |
|---|---|
| Interface/API | Early input validation, user-friendly error explanations, fast feedback. |
| Application/domain service | Enforcing business workflows, authorization checks, orchestrating multiple steps, and deciding actions. |
| Database constraint | Rejecting data states that violate invariants expressible in the schema. |
| Transaction/concurrency control | Coordinating concurrent operations and protecting rules that span multiple operations or multiple rows. |

These layers complement one another. Application checks inform users of issues before submitting data; database constraints ensure the final outcome does not depend on whether a caller remembered to check.

## 2. Fundamental Constraints

### PRIMARY KEY

`PRIMARY KEY` defines the identity of each row. Primary key values must be unique and cannot be `NULL`.

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL
);
```

The database automatically creates or uses an appropriate unique index to ensure no two rows share the same `id`. There is no need to run a `SELECT` to check if `id` exists before every insert and assume the insert will succeed; the `PRIMARY KEY` itself handles the race between transactions.

### UNIQUE

`UNIQUE` ensures a value or combination of values is not duplicated according to the DBMS rules:

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    CONSTRAINT uq_users_email UNIQUE (email)
);
```

If two concurrent transactions insert the same email, the database must coordinate the conflict on the unique key. It cannot allow both to commit a state that violates the unique constraint.

Multi-column constraint:

```sql
CREATE TABLE room_bookings (
    id BIGINT PRIMARY KEY,
    room_id BIGINT NOT NULL,
    booking_date DATE NOT NULL,
    slot_code VARCHAR(30) NOT NULL,
    CONSTRAINT uq_room_booking_slot
        UNIQUE (room_id, booking_date, slot_code)
);
```

This constraint ensures a room cannot have two bookings on the same date and in the same slot. It directly expresses an invariant using values located in the same row or unique key.

**Note on `NULL`:** how `UNIQUE` handles multiple `NULL` values varies across DBMSs and their options. If the invariant requires every row to have a value, explicitly declare `NOT NULL` instead of relying on how the unique constraint treats `NULL`.

### NOT NULL

`NOT NULL` requires a column to have a value:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL,
    name VARCHAR(200) NOT NULL
);
```

You should not rely solely on checking `sku != null` in Java. Another script or service can still insert `NULL`. `NOT NULL` directly protects this condition.

`NOT NULL` is different from an empty string or a whitespace-only string. If business rules forbid those values, add an appropriate check, such as `CHECK (length(trim(name)) > 0)` on engines supporting that syntax, while also checking collation and Unicode rules if needed.

### CHECK

`CHECK` ensures an expression on a row satisfies a condition upon insert or update:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(19, 2) NOT NULL,
    CONSTRAINT ck_accounts_balance_nonnegative
        CHECK (balance >= 0)
);
```

If two transactions update an account concurrently, the database will not accept a row state with `balance < 0`. The application can check the balance beforehand to provide a friendly error message, but `CHECK` protects the final condition in the database.

An important point in SQL is that a `CHECK` expression is generally considered satisfied when it evaluates to `TRUE` or `UNKNOWN`; only `FALSE` causes a constraint violation. Therefore, `CHECK (balance >= 0)` alone does not necessarily reject `NULL`. To require a column to both have a value and be non-negative, combine them:

```sql
balance DECIMAL(19, 2) NOT NULL
    CHECK (balance >= 0)
```

`CHECK` is well suited for invariants on the row itself: non-negative quantities, end date not before start date, percentages within an allowed range, or statuses belonging to an accepted set of values.

```sql
CREATE TABLE promotions (
    id BIGINT PRIMARY KEY,
    starts_at TIMESTAMP NOT NULL,
    ends_at TIMESTAMP NOT NULL,
    discount_percent DECIMAL(5, 2) NOT NULL,
    CONSTRAINT ck_promotion_period CHECK (ends_at > starts_at),
    CONSTRAINT ck_promotion_discount
        CHECK (discount_percent > 0 AND discount_percent <= 100)
);
```

## 3. FOREIGN KEY Protects Relationships Between Tables

`FOREIGN KEY` ensures a referencing value matches a referenced key, according to `NULL` rules and declared delete/update actions.

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total DECIMAL(19, 2) NOT NULL CHECK (total >= 0),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

An order referencing a non-existent `customer_id` cannot be committed. If another transaction concurrently deletes or creates the customer, the database coordinates the referential check according to foreign key and transaction semantics.

### Behavior When a Parent Row Is Deleted

A foreign key can declare what happens when a referenced row is deleted or the referenced key changes. Common options:

| Action | Meaning |
|---|---|
| `RESTRICT` / `NO ACTION` | Rejects or defers the delete/change if referencing child rows still exist, depending on the engine and check timing. |
| `CASCADE` | Deletes or updates the corresponding child rows. |
| `SET NULL` | Sets the child row's referencing column to `NULL`; that column must allow `NULL`. |
| `SET DEFAULT` | Sets the referencing column to its default value; that value must still satisfy the foreign key if checked. |

Example:

```sql
FOREIGN KEY (customer_id)
REFERENCES customers(id)
ON DELETE RESTRICT
```

Choose the action based on the data lifecycle. `CASCADE` is useful when child rows have no independent meaning without the parent row, but it can unexpectedly delete large amounts of data if relationships are poorly designed. For financial data or order history, it is usually necessary to preserve history and prevent deleting referenced customers.

Foreign keys do not replace access control checks. They only guarantee referential integrity; whether a user is authorized to create an order or view a customer remains the responsibility of the application or security layer.

## 4. Uniqueness Invariants Under Concurrency

A key reason to prefer constraints is that checking beforehand with a normal query is prone to race conditions.

Suppose the system must ensure each customer has only one active subscription. An implementation using only application checks:

```text
T1: SELECT whether customer 42 already has an ACTIVE subscription -> no
T2: SELECT whether customer 42 already has an ACTIVE subscription -> no
T1: INSERT ACTIVE subscription
T2: INSERT ACTIVE subscription
T1: COMMIT
T2: COMMIT
```

Both transactions can see that no row exists yet. Without an appropriate constraint, both can commit and create a duplicate state.

With a DBMS that supports unique partial indexes, this can be expressed directly:

```sql
CREATE UNIQUE INDEX uq_one_active_subscription_per_customer
ON subscriptions (customer_id)
WHERE status = 'ACTIVE';
```

Only rows with `status = 'ACTIVE'` participate in the unique index. When two transactions concurrently insert an active subscription for the same customer, the index guarantees that two rows matching the condition cannot both exist after both commit. This partial index syntax is engine-specific; check the documentation for the DBMS in use.

If the DBMS does not support partial unique indexes, consider modeling the active state with a separate association table where `customer_id` is the primary or unique key, or using a coordinating row/appropriate transaction locking. Do not assume a standalone `NOT EXISTS` query protects the rule when multiple transactions run concurrently.

### Uniqueness by Normalized Value

If email is treated as case-insensitive, `UNIQUE(email)` may not enforce the rule properly depending on collation. One option is to store the normalized value in a separate column and place a unique constraint on that column:

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    email_normalized VARCHAR(320) NOT NULL,
    CONSTRAINT uq_users_email_normalized UNIQUE (email_normalized)
);
```

The application or database must ensure `email_normalized` is computed consistently from email. When possible, use a generated/computed column or functional unique index as supported by the engine to prevent different write paths from producing inconsistent normalized values.

Do not blindly use `LOWER(email)` as the normalization rule for every system without defining Unicode, IDN, whitespace, and collation policies. Identifier normalization rules must be consistent across registration, login, updates, and data imports.

## 5. Constraints for Time Ranges and Specialized Conditions

Some invariants are more complex than single-column `UNIQUE` yet can still be expressed by the database using specialized constraints or indexes.

### Disallowing Overlapping Schedules

Suppose a room cannot have two bookings that overlap in time. Checking with `SELECT` before inserting is subject to a race: two transactions check at the same time and do not see each other's booking.

In PostgreSQL, you can use an exclusion constraint with a range type:

```sql
-- PostgreSQL example; requires the btree_gist extension to compare room_id
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_bookings (
    id BIGINT PRIMARY KEY,
    room_id BIGINT NOT NULL,
    during TSTZRANGE NOT NULL,
    CONSTRAINT ex_room_booking_no_overlap
        EXCLUDE USING gist (
            room_id WITH =,
            during WITH &&
        )
);
```

This constraint rejects two rows with the same `room_id` and overlapping `during` ranges. This is a PostgreSQL-specific example, not portable SQL syntax. On other DBMSs, you may need range locks, coordinating locks, Serializable isolation, or a different data model.

### Conditional Uniqueness

The rule "each group may have at most one record marked as default" can also use a unique partial index:

```sql
CREATE UNIQUE INDEX uq_one_default_address_per_customer
ON addresses (customer_id)
WHERE is_default = TRUE;
```

The index protects the invariant when concurrent transactions mark two different addresses as default for the same customer. If partial indexes are not supported, you can store `default_address_id` on the customer row with an appropriate foreign key, or use another synchronization mechanism.

## 6. Database Constraints and Multi-Row Invariants

Not every business rule can be written as a simple `CHECK`. A standard `CHECK` is designed to evaluate an expression on the row being inserted or updated. It is not a general-purpose tool for computing a `SUM` across a table, counting rows, or inspecting other rows.

Example invariant:

> Total seats booked for an event must not exceed the event's capacity.

Attempting to write a `CHECK` based on `SELECT SUM(...)` from the booking table is generally unsupported or unsafe under DBMS constraint semantics. Even if a trigger queries the total, two transactions could read the same old total and both insert, leading to write skew if the trigger does not lock or synchronize properly.

For multi-row invariants, consider in order:

1. Can the rule be transformed into `UNIQUE`, `FOREIGN KEY`, `EXCLUDE`, or a database-supported constraint?
2. Can the controlled resource be represented by a single row and updated with an atomic conditional update?
3. Can coordinating row locks or range locks be used with the exact semantics of the engine?
4. Is `SERIALIZABLE` isolation or an equivalent dependency-detection mechanism needed?
5. If using a trigger, does the trigger handle concurrency contention and deadlocks properly?

### Capacity Limit Example

Suppose an event has `capacity = 100` and `reserved = 98`. Two transactions both want to book three seats. If both read `reserved = 98` and insert three bookings, the total could reach `104`.

One way to model this is to store a `reserved` counter on the event row and perform a conditional update:

```sql
UPDATE events
SET reserved = reserved + 3
WHERE id = :eventId
  AND reserved + 3 <= capacity;
```

The database performs the check and update on the same row. Only the transaction whose update succeeds proceeds to create the booking within the same transaction. If the affected row count is `0`, capacity is insufficient or the event does not exist. You can add:

```sql
CHECK (reserved >= 0 AND reserved <= capacity)
```

to guard the counter's domain. However, the application must ensure every path that creates or cancels a booking updates `reserved` in the same transaction; if a write path bypasses the counter, the aggregated data can drift from the booking details.

Another approach is to rely on the booking rows and use locking/Serializable isolation covering the entire booking set. The right choice depends on throughput, data model, required accuracy, and DBMS capabilities.

## 7. Constraints Deferrable Until End of Transaction

Some DBMSs support *deferrable constraints*. Instead of checking immediately after each statement, the database checks at a designated point, typically at the end of the transaction.

This is useful when a transaction needs to pass through an intermediate state that temporarily violates the constraint while the final state remains valid.

For example, swapping the positions of two rows in a list with a unique constraint on `(list_id, position)`. If you update the first row to the position currently held by the second row first, a non-deferrable unique constraint may reject it immediately. A deferrable constraint allows the transaction to perform the swap steps and then validates the final state on commit.

PostgreSQL example:

```sql
CREATE TABLE list_items (
    id BIGINT PRIMARY KEY,
    list_id BIGINT NOT NULL,
    position INTEGER NOT NULL,
    CONSTRAINT uq_list_item_position
        UNIQUE (list_id, position)
        DEFERRABLE INITIALLY DEFERRED
);
```

Check timing can be controlled via `SET CONSTRAINTS` on engines that support it. Not every constraint type or every engine supports deferral. Deferrable also does not mean skipping validation; the final state must still satisfy the constraint when the transaction commits.

## 8. How Should Constraints and Application Checks Work Together?

A well-designed application validates at multiple points, each serving a different purpose.

**Before writing:** validate inputs to return early feedback, such as a malformed email or a booking quantity exceeding the user-entered limit.

**Within business workflows:** verify permissions, state transitions, multi-step conditions, and policies that cannot be expressed as simple constraints.

**At the database:** declare structural and data invariants that can be enforced directly. The database is the final authority determining whether a committed state violates a constraint.

Example with email:

```text
API receives email
    ↓
Syntax check for early feedback
    ↓
INSERT users(email, ...)
    ↓
UNIQUE(email) protects against two concurrent requests
    ↓
On unique violation: translate into an appropriate business error
```

Do not rely on:

```sql
SELECT COUNT(*) FROM users WHERE email = :email;
-- if 0 then INSERT
```

as a uniqueness guarantee. The query can be useful to show a warning ahead of time, but between `SELECT` and `INSERT`, another transaction can insert the same email. `UNIQUE` is the decisive protection.

## 9. Handling Constraint Errors in the Application

When the database rejects a statement, the application must identify the violation type and map it to an appropriate response. Do not turn every SQL error into a generic "invalid data" message.

Common error categories:

| Constraint type | Example | Potentially appropriate business response |
|---|---|---|
| `UNIQUE` | Email or booking code is already in use | Report that the value already exists or ask to reload. |
| `PRIMARY KEY` | ID already exists | Generate another ID or report a data conflict. |
| `FOREIGN KEY` | Referenced customer does not exist or was deleted | Ask the user to select a valid entity again. |
| `NOT NULL` | Missing required field | Return a validation error for the corresponding field. |
| `CHECK` | Negative quantity or out-of-range percentage | Return a domain rule violation message. |
| Exclusion/specialized constraint | Two schedules overlap | Report that the resource is no longer available. |

Some drivers or DBMSs provide specific SQLSTATE and constraint metadata. For instance, PostgreSQL commonly uses `23505` for unique violation, `23503` for foreign key violation, `23514` for check violation, and `23502` for not-null violation. These codes are PostgreSQL-specific; for other engines, use the corresponding driver's error codes and metadata. When possible, map by constraint name rather than parsing error message text that may vary across locales or versions.

### Transaction State After an Error

The transaction scope affected by an error depends on the DBMS. For example, PostgreSQL marks a transaction as aborted after a failed statement; the caller must roll back or roll back to a savepoint before continuing. Other engines and frameworks have different behaviors.

The application must not catch a unique violation and continue using the persistence context or transaction as if nothing happened. Determine the transaction state, roll back when needed, and only retry when business logic permits.

### Do Not Blindly Retry Constraint Violations

If an insert violates `UNIQUE` because another account already registered that email, repeating the same `INSERT` will keep failing. This is usually a business outcome to return to the caller, not a transient error to retry.

Deadlocks or serialization failures may be transient errors suitable for retrying the entire transaction. Constraint violations usually reflect a state or input that breaks a rule; handle them according to the constraint type.

## 10. UPSERT Does Not Replace Constraint Design

Many DBMSs support UPSERT, such as `INSERT ... ON CONFLICT` or equivalent syntax. UPSERT typically relies on a unique constraint or unique index to detect conflicts.

PostgreSQL example:

```sql
INSERT INTO user_preferences (user_id, theme)
VALUES (:userId, :theme)
ON CONFLICT (user_id)
DO UPDATE SET theme = EXCLUDED.theme;
```

The unique constraint on `user_id` ensures each user has at most one preference row. UPSERT defines how the application reacts when an insert hits a unique conflict: update the existing row.

This does not mean every conflict should automatically update. For a login email, an email already belonging to someone else must not be overwritten with a new user's information. For preferences, updating to the latest value may be a reasonable policy. Determine the business semantics before choosing `DO UPDATE`, `DO NOTHING`, or returning an error.

UPSERT also does not by itself solve multi-row invariants, write skew, or changes spanning multiple tables. It only resolves a specific insert/update conflict on the designated unique key.

## 11. Limitations to Understand When Choosing Constraints

### CHECK Is Not a General-Purpose Multi-Row Query Tool

A standard `CHECK` should validate values of the current row. Do not use it as a general way to query other tables, count rows, or sum related records. Database support for subqueries in check constraints is also limited and may not guarantee correctness when data in other tables changes.

### Triggers Must Be Designed for Concurrency

Triggers can enforce more complex logic than declarative constraints, but a trigger does not automatically make a check query safe under concurrent transactions. A trigger that "counts rows and inserts if under a limit" can still suffer from write skew if two transactions read the same old count.

If using triggers to protect multi-row invariants, explicitly design locking, access order, isolation level, and deadlock/serialization handling. Test with genuinely concurrent transactions.

### Constraints Do Not Replace All Business Rules

Rules such as "a manager must approve before payment", "only department employees may edit records", or "send an email after an order is confirmed" require business logic, authorization checks, and side-effect orchestration. Some states can be constrained with `CHECK` or foreign keys, but constraints cannot replace the entire workflow.

### DBMS-Dependent Behavior

Differences to verify include:

- How multiple `NULL` values are treated in unique constraints.
- Whether partial/filtered unique indexes, functional indexes, and exclusion constraints are supported.
- Which expressions `CHECK` supports and when they are evaluated.
- Whether constraints can be `DEFERRABLE`.
- How foreign keys acquire locks and interact with concurrent deletes/updates.
- Error codes, SQLSTATE, rollback scope, and retry behavior.

Do not take a PostgreSQL example and assume it runs or has the same semantics on MySQL, SQL Server, Oracle, or SQLite.

## 12. Introducing Constraints into Schemas and Migrations

Adding a constraint to a table that already contains data can fail if existing rows violate the rule. A safe migration must consider both existing data and live write traffic during rollout.

General process:

1. **Define the invariant:** clearly write down the condition that must hold, data scope, and permitted exceptions.
2. **Find violating data:** query for duplicate rows, `NULL`s, out-of-range values, or orphaned references.
3. **Decide how to handle legacy data:** fix, merge, delete, or route through a business workflow; do not arbitrarily pick a winning record without a rule.
4. **Deploy the constraint:** choose the constraint/index type and validation timing suitable for the engine.
5. **Assess operational impact:** creating a unique index or adding a foreign key on a large table can take substantial time, locks, or resources. Use online/concurrent mechanisms if supported and appropriate by the engine.
6. **Update the application:** translate constraint errors into business outcomes while keeping early input checks where needed.
7. **Verify after deployment:** test valid data, invalid data, and two competing transactions.

Example of finding duplicate emails before adding a unique constraint:

```sql
SELECT email, COUNT(*) AS occurrences
FROM users
GROUP BY email
HAVING COUNT(*) > 1;
```

Finding child rows without a parent row:

```sql
SELECT o.id, o.customer_id
FROM orders o
LEFT JOIN customers c ON c.id = o.customer_id
WHERE c.id IS NULL;
```

Finding negative balances before adding a check constraint:

```sql
SELECT id, balance
FROM accounts
WHERE balance < 0;
```

Results must be resolved according to data policy before the constraint can be enabled successfully. For tables with continuous writes, you must also control new transactions during cleanup and constraint creation so new violations do not arise between the two steps.

### Meaningful Constraint Naming

Clear names make logs, metrics, and error handling easier to understand:

```text
pk_users
uq_users_email
fk_orders_customer
ck_accounts_balance_nonnegative
uq_room_booking_slot
```

Specific names tied to the table and invariant are usually more helpful than unreadable auto-generated names. Names must be unique within the scope required by the DBMS.

## 13. Testing Constraints Under Concurrent Load

Testing a single invalid `INSERT` and verifying the database returns an error is not enough. Concurrency invariants must be tested using multiple independent transactions.

### Test Two Requests Registering the Same Email

Prepare an email that does not exist yet. Use two connections attempting to insert that email simultaneously:

```text
T1: BEGIN
T2: BEGIN

T1: INSERT users(email = 'same@example.test')
T2: INSERT users(email = 'same@example.test')

T1: COMMIT
T2: COMMIT or receives unique violation
```

The final state must contain exactly one row with that email. The test should also confirm the application translates the losing transaction's error into an appropriate response and does not leave behind stray profiles or inconsistent side effects.

### Test Two Transactions Booking the Same Seat

With `UNIQUE(event_id, seat_no)`, have two transactions concurrently insert the same seat for the same event. The final state must have only one booking. Do not use a "has the seat been booked yet?" query as proof of safety; the unique constraint must be the final arbiter.

### Test Foreign Key Against Parent Deletion

Have one transaction insert a child row while another deletes the parent row. The outcome must follow the declared foreign key policy: one operation waits or fails, or the corresponding cascade behavior occurs. No orphaned child rows may remain.

### Test CHECK Under Competing Updates

Have multiple transactions deduct inventory. After all complete, verify `available >= 0` and confirmed orders match the deducted quantity. `CHECK` acts as a guardrail for the value domain; atomic update logic and transactions ensure related changes are saved consistently.

### Test Multi-Row Invariants

If a rule depends on a sum or multiple rows, construct a scenario similar to write skew. Confirm that locking, specialized constraints, or Serializable isolation actually prevents invalid final states. A per-row `CHECK` does not prove a global invariant.

For repeatable tests, use barriers/latches to coordinate two transactions so both pass the read step before writing. Avoid relying solely on `sleep`, as thread scheduling does not guarantee the desired ordering.

## 14. Common Mistakes

- **Checking only with `SELECT` before insert:** two transactions can both see that the row does not exist yet. Use `UNIQUE` or an appropriate database mechanism.
- **Assuming `CHECK` automatically rejects `NULL`:** `UNKNOWN` results are typically not treated as violations. Combine with `NOT NULL` when required.
- **Using `CHECK` to validate multi-row sums:** this is not a general-purpose mechanism and may be unsupported or unsafe under concurrency. Use specialized constraints, coordinating rows, locks, or Serializable isolation.
- **Assuming triggers are always safe:** triggers can still have race conditions if they read data and decide to write without synchronization.
- **Catching every database error and retrying:** unique violations are usually business conflicts to report back; blind retries will fail repeatedly.
- **Declaring constraints only in the ORM:** annotations do not guarantee the production schema actually has the constraint, especially when using migrations or native SQL. Inspect the actual schema.
- **Setting `ON DELETE CASCADE` without understanding its scope:** it can delete history or dependent data that should not be lost.
- **Adding constraints to legacy data without cleanup:** migrations can fail or hold table locks for a long time.
- **Testing only single transactions in isolation:** fails to verify races between concurrent transactions.

## 15. How to Decide Whether to Use a Constraint

When encountering a data rule, determine clearly:

1. Can the rule be expressed on a single row using `NOT NULL` or `CHECK`?
2. Is the rule uniqueness across one or more columns, or conditional uniqueness, suitable for `UNIQUE`/a unique index?
3. Is the rule a referential relationship suitable for `FOREIGN KEY`?
4. Does the engine offer a specialized constraint for ranges or overlaps?
5. If the rule spans multiple rows, can it be transformed into a unique constraint, a counter/coordinating row, or an atomic update operation?
6. If not, what range locks, Serializable isolation, synchronized trigger, or business protocol is needed?
7. How will the application handle constraint errors and transaction state?

If an invariant can be expressed directly by the database, declare it in the schema and treat it as a data contract. Keep application-level checks to improve user experience, but never let correctness depend entirely on pre-write checks. For rules that cannot be expressed directly, design a concurrency mechanism covering all relevant data and test it with genuinely concurrent transactions.
