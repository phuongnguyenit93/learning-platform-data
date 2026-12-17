# Dropping Database Constraints and Relying Solely on Application Checks

An application can validate data before saving: well-formed email, product quantity greater than 0, order code not yet existing, or referenced customer still active. These checks are necessary to guide users and return clear errors. However, if you validate only in the application and omit database constraints, data can still become corrupted under concurrent requests, multiple services writing simultaneously, batch jobs running directly, or a new piece of code forgetting to validate.

An **integrity constraint** is a rule enforced by the DBMS to protect data whenever a write operation occurs. Primary keys, foreign keys, `UNIQUE`, `NOT NULL`, and `CHECK` prevent duplicate, missing, or relationship-violating data. Application checks and database constraints serve complementary roles: the application helps users catch errors early; the database protects stored state across every write path.

This lesson belongs to the **Common Design Mistakes** chapter of **DATABASE_FUNDAMENTALS**. Learners will understand why application-level validation alone cannot guarantee integrity, how race conditions break "already checked" assumptions, the role of each constraint type, how to combine validation with transactions, and how to handle constraint errors in applications. Examples use PostgreSQL SQL and Java; some syntax or `NULL` behaviors may differ across DBMSs.

## 1. Why Are Application Checks Insufficient?

Consider user account registration by email. The initial flow:

1. Receive email from user.
2. Validate email format.
3. Query the database to check if the email already exists.
4. If not present, `INSERT` the new account.
5. Return registration success message.

This flow looks sensible when only one request arrives. However, two requests can run concurrently and both read the state "email does not exist yet" before either writes data.

```text
Request A                     Request B
---------                     ---------
SELECT email: not found
                              SELECT email: not found
INSERT email
                              INSERT same email
COMMIT
                              COMMIT
```

If the database lacks a `UNIQUE` constraint, both `INSERT`s can succeed. The system ends up with two accounts sharing the same email even though each request checked beforehand.

This is a form of **race condition**: the outcome of an operation depends on the interleaving order of concurrent processes. Application validation and the write operation are not a single atomic action, so state can change in between the two steps.

### 1.1. The Database Is the Shared Guardrail

A real-world system may write data from web/APIs, mobile apps, partner services, queue workers, batch imports, operational scripts, or an older application version still running during deployment. If a rule lives in only one code path, every other write path must remember to implement that exact rule. One missed write path can corrupt shared data.

Database constraints protect data regardless of whether statements originate from JDBC, an ORM, a SQL tool, or another service, as long as writes go through the DBMS and protections are not intentionally disabled.

### 1.2. Application Validation Remains Necessary

This does not mean having database constraints removes the need for application validation. Applications still need early checks to return clear messages, highlight invalid input fields, avoid futile requests, apply user-context-dependent rules, and guide users on fixing input.

However, pre-checks only improve user experience. Constraints are the final barrier protecting stored state.

## 2. Distinguishing Validation from Integrity Constraints

Both validation layers overlap yet hold different responsibilities.

| Aspect | Application Validation | Database Constraint |
| --- | --- | --- |
| Goal | Early, clear feedback; check input/business rules | Protect stored data state |
| Scope | Single request, user, business flow | All write operations against constrained tables |
| Context | Knows user, permissions, workflow state | Knows database data and relationships |
| Concurrency | Prone to race conditions if read-then-write | DBMS coordinates constraint enforcement on write |
| Messages | Can be phrased in business language | Usually returns technical errors / SQLSTATE |
| Bypass risk | An endpoint/job may forget to invoke validation | Always applied to normal write paths |
| Examples | Email has `@`, delivery date is not in the past per screen rules | Unique email, non-negative quantity, order must reference existing customer |

### 2.1. Checking for Duplicates Before Writing

The application might run:

```sql
SELECT customer_id
FROM customers
WHERE email = 'linh@example.com';
```

If no row is returned, the application proceeds. Yet the `SELECT` result only describes state at query time. Another transaction can `INSERT` the same email immediately afterward.

If the rule is that emails must be unique, the database must have a `UNIQUE` constraint. The application can still perform the `SELECT` to warn early, yet must be ready to handle an `INSERT` rejected due to concurrent conflict.

### 2.2. Business Rules vs. Integrity Rules

Not every validation rule needs to become a database constraint. For example:

- "Display name cannot be blank" can be protected by `NOT NULL` and an appropriate `CHECK`.
- "Each email may belong to only one account" fits `UNIQUE`.
- "An order must belong to an existing customer" fits `FOREIGN KEY`.
- "Whether the current user has permission to cancel an order" typically requires business and authorization checks in the application.
- "Maximum discount allowed in this campaign" may require application logic, configuration tables, and transactions; certain invariants can still be protected via `CHECK` or suitable data modeling.

Identify which rules are data invariants that must hold for every client. Those invariants should be protected by the database whenever possible.

## 3. Fundamental Constraint Types

| Constraint | Guarantee | Example |
| --- | --- | --- |
| `PRIMARY KEY` | Each row has a unique, non-`NULL` identifier | `customer_id` |
| `UNIQUE` | Value or combination of values does not duplicate per DBMS rules | `email` |
| `FOREIGN KEY` | Referenced value must match a referenced key, or `NULL` if allowed | `orders.customer_id` |
| `NOT NULL` | Column cannot accept `NULL` | `full_name` |
| `CHECK` | Row conditional expression must not evaluate to `FALSE` per DBMS semantics | `quantity > 0` |
| `EXCLUSION` | Prohibits rows with conflicting values per supported operators/data types | Non-overlapping room booking intervals in PostgreSQL |

Constraints are declared in the schema and enforced by the DBMS during `INSERT`/`UPDATE` or related operations. They can be created when defining the table or added later after existing data is verified.

### 3.1. `PRIMARY KEY`

A primary key uniquely identifies each row. A table may have a single-column primary key or a composite key.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id)
);
```

In PostgreSQL, `PRIMARY KEY` ensures key columns are non-`NULL` and unique. The DBMS creates a supporting unique index to enforce the primary key.

### 3.2. `UNIQUE`

`UNIQUE` prevents rows from sharing identical key values according to DBMS rules.

```sql
ALTER TABLE customers
ADD CONSTRAINT uq_customers_email UNIQUE (email);
```

In PostgreSQL, `UNIQUE` by default allows multiple rows with `NULL` in the key column because `NULL`s are not considered equal under default unique constraint rules. PostgreSQL offers `NULLS NOT DISTINCT` syntax in supported versions if `NULL`s should be treated as duplicates. Other DBMSs may have different rules; consult your DBMS documentation.

If business rules require an email to always have a value, combine `UNIQUE` with `NOT NULL`. `UNIQUE` alone does not mean "required".

### 3.3. `FOREIGN KEY`

Foreign keys protect relationships between tables:

```sql
CREATE TABLE orders (
    order_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

With this constraint, an order cannot reference a non-existent customer. If the application only runs a `SELECT` to check the customer before `INSERT`, the customer could still be deleted between the two operations. Foreign keys let the DBMS handle that conflict according to the declared referential policy.

### 3.4. `NOT NULL`

`NOT NULL` ensures a column holds a value:

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_name TEXT NOT NULL,
    price NUMERIC(12, 2) NOT NULL
);
```

`NOT NULL` differs from a plain `CHECK` like `CHECK (price IS NOT NULL)` in declarative intent and optimization/metadata capabilities. Use `NOT NULL` whenever a column is genuinely mandatory.

### 3.5. `CHECK`

`CHECK` enforces conditions on a row's values:

```sql
CREATE TABLE order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT ck_order_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_order_items_price CHECK (unit_price >= 0)
);
```

A common mistake is thinking `CHECK` automatically rejects `NULL` values. In PostgreSQL, `CHECK` is violated only when the expression evaluates to `FALSE`; if the expression evaluates to `NULL`/`UNKNOWN`, the row is still accepted. Therefore, `CHECK (quantity > 0)` does not replace `NOT NULL`. If `quantity` is mandatory, declare both.

## 4. `CHECK` Cannot Replace Every Rule

`CHECK` is meant for single-row conditions. Do not use `CHECK` as a general way to query other rows or enforce multi-row invariants.

For example, the rule "each customer may have only one open order" spans multiple `orders` rows. A per-row `CHECK` cannot safely enforce this rule by querying other rows.

Depending on requirements, you can use a `UNIQUE` constraint or unique partial index, `FOREIGN KEY`, exclusion constraint, transaction with appropriate locking, data structures expressing the invariant, or carefully designed triggers when standard constraints fall short.

### 4.1. Single-Row `CHECK`

For example, start date must be less than or equal to end date:

```sql
CREATE TABLE campaigns (
    campaign_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    starts_on DATE NOT NULL,
    ends_on DATE NOT NULL,
    CONSTRAINT ck_campaign_dates
        CHECK (starts_on <= ends_on)
);
```

Both columns belong to the same row, so `CHECK` can express this rule.

### 4.2. Do Not Use `CHECK` to Inspect Other Tables

Do not assume `CHECK` can contain a subquery to check row totals or another table's state. PostgreSQL does not support subqueries inside `CHECK`; even custom triggers checking multiple rows must handle concurrency carefully. If two transactions both read the total and then write, both can pass the check.

Choose protection mechanisms with clear concurrency semantics, such as `UNIQUE`, parent-row locking, `SERIALIZABLE` transactions, or alternative designs suited to the invariant.

## 5. Race Conditions: TOCTOU Bugs in Application Checks

**TOCTOU (Time Of Check to Time Of Use)** is a situation where state changes between the time of checking and the time of use. This is a common reason why pre-write validation is insufficient.

### 5.1. Two Requests Registering the Same Email Concurrently

Suppose the `customers` table lacks `UNIQUE(email)`:

```text
T0: Request A checks email -> not found
T1: Request B checks email -> not found
T2: Request A INSERT -> succeeds
T3: Request B INSERT -> succeeds
T4: Database has two rows with the same email
```

Each request executed its check properly. The flaw lies in assuming the check result remained valid at write time.

### 5.2. Enforcing `UNIQUE` in the Database

```sql
ALTER TABLE customers
ADD CONSTRAINT uq_customers_email UNIQUE (email);
```

Once the constraint exists, one of the conflicting writes will fail. The DBMS coordinates unique index/constraint enforcement so two rows cannot share the same unique key.

The application must catch the error and translate it into a response like "Email is already in use". To avoid a pre-check query, you can attempt the `INSERT` directly and handle unique violations; which approach is better depends on UX and workload.

### 5.3. Not Every Race Condition Is Solved by `UNIQUE`

Suppose an event has a limit of 10 remaining seats. Multiple concurrent requests reading 1 remaining seat and booking simultaneously can oversell the limit if checked only in the application.

You can protect this with an atomic update:

```sql
UPDATE events
SET remaining_seats = remaining_seats - 1
WHERE event_id = 42
  AND remaining_seats > 0;
```

The application checks the affected row count. If 1, a seat was reserved; if 0, the event has no seats left or does not exist. The column can also carry a `CHECK` ensuring `remaining_seats` is non-negative.

```sql
ALTER TABLE events
ADD CONSTRAINT ck_events_remaining_seats
CHECK (remaining_seats >= 0);
```

Here, the `WHERE` condition in `UPDATE` and DBMS row-level locking coordinate so decrementing seats is atomic. `CHECK` provides an extra safeguard if another write path tries to set a negative number.

## 6. Schema Design Example with Multiple Constraints

A simple schema for customers, products, and orders:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'active',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_email UNIQUE (email),
    CONSTRAINT ck_customers_status
        CHECK (status IN ('active', 'suspended', 'closed'))
);

CREATE TABLE products (
    product_id   BIGINT GENERATED ALWAYS AS IDENTITY,
    product_name TEXT NOT NULL,
    price        NUMERIC(12, 2) NOT NULL,
    active       BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT pk_products PRIMARY KEY (product_id),
    CONSTRAINT ck_products_price CHECK (price >= 0)
);

CREATE TABLE orders (
    order_id    BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_id BIGINT NOT NULL,
    order_status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id),
    CONSTRAINT ck_orders_status
        CHECK (order_status IN ('pending', 'paid', 'cancelled', 'shipped'))
);

CREATE TABLE order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY,
    order_id      BIGINT NOT NULL,
    product_id    BIGINT NOT NULL,
    quantity      INTEGER NOT NULL,
    unit_price    NUMERIC(12, 2) NOT NULL,
    CONSTRAINT pk_order_items PRIMARY KEY (order_item_id),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES orders(order_id),
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id) REFERENCES products(product_id),
    CONSTRAINT uq_order_items_product UNIQUE (order_id, product_id),
    CONSTRAINT ck_order_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_order_items_unit_price CHECK (unit_price >= 0)
);
```

These constraints enforce foundational invariants:

- Every customer, product, order, and order item has a primary key.
- Customer email is unique and non-`NULL`.
- Statuses accept only defined values.
- Prices and quantities obey valid domains.
- Orders must reference real customers.
- Order items must reference real orders and products.
- A product appears at most once per order under the chosen data model.

This schema still needs application validation for rules such as whether a customer is permitted to place orders, whether a product is open for sale, which promotional pricing applies, and whether the user is authorized to create an order. Constraints do not replace all business logic.

## 7. Foreign Keys and Delete/Update Actions

Foreign keys must specify what happens when a referenced row is deleted or its key is updated.

| Action | Meaning |
| --- | --- |
| `NO ACTION` | Disallows operations that create violations; check timing depends on deferrability |
| `RESTRICT` | Rejects the operation if referencing rows remain per DBMS rules |
| `CASCADE` | Propagates key deletions/updates to referencing rows |
| `SET NULL` | Sets the foreign key column to `NULL` if the operation is permitted |
| `SET DEFAULT` | Sets the default value on the foreign key column; that value must still satisfy the relation |

For instance, to prevent deleting a customer while orders remain:

```sql
FOREIGN KEY (customer_id)
REFERENCES customers(customer_id)
ON DELETE RESTRICT
```

If `ON DELETE CASCADE` is used, deleting a customer can cascade to deleting orders and dependent data if the cascade chain is configured that way. This is a major business decision—never choose `CASCADE` merely so `DELETE` statements run more easily.

### 7.1. Soft Deletes and Foreign Keys

Many systems use soft deletes: setting `deleted_at` or `status` instead of deleting rows. Foreign keys still reference those rows because the rows remain present. The application must decide whether new orders may be created for a closed customer; this rule may require service logic or dedicated status modeling.

Never physically delete a parent row hoping the application will discover and clean up all child rows. Foreign keys prevent orphaned rows or enforce explicitly chosen behaviors.

## 8. `UNIQUE`, Composite Keys, and Unique Partial Indexes

Uniqueness rules can apply to a single column or a combination of columns.

### 8.1. Multi-Column `UNIQUE`

For example, each order can have only one line per product:

```sql
ALTER TABLE order_items
ADD CONSTRAINT uq_order_items_order_product
UNIQUE (order_id, product_id);
```

If the application checks "does this order already have a line for this product?" before inserting, two concurrent requests can still create two duplicate lines. A composite `UNIQUE` enforces this rule.

### 8.2. Unique Partial Index

PostgreSQL supports partial indexes. For example, each customer may have only one open order as defined by `status`:

```sql
CREATE UNIQUE INDEX uq_one_open_order_per_customer
ON orders (customer_id)
WHERE order_status = 'pending';
```

The index applies only to rows matching the predicate. Define "open" precisely: if `pending`, `paid`, and `processing` are all considered open, the predicate must cover all those statuses. When status changes, the index automatically validates transitions into and out of the indexed subset.

This is a DBMS-specific feature; do not assume every DBMS supports identical syntax or semantics.

## 9. `NULL` and Common Misconceptions

`NULL` represents an unknown/absent value in the data model, distinct from an empty string or zero. `NULL` semantics affect `UNIQUE`, `CHECK`, and queries.

### 9.1. `CHECK` Can Accept `NULL`

In PostgreSQL, `CHECK` rejects a row only when the expression returns `FALSE`. If the expression evaluates to `NULL`, the constraint is considered satisfied.

Example:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER CHECK (quantity >= 0)
);
```

A row with `quantity = NULL` will still be accepted. If `quantity` is mandatory, use:

```sql
quantity INTEGER NOT NULL CHECK (quantity >= 0)
```

### 9.2. `UNIQUE` and `NULL`

In PostgreSQL, `UNIQUE` by default permits multiple `NULL`s in a column because `NULL`s are not treated as equal under standard uniqueness checks. If at most one row is allowed to omit a value, consider `NOT NULL` or `NULLS NOT DISTINCT` syntax in supported versions.

Do not rely on assumptions from one DBMS when porting schemas to another DBMS. Check the documentation on `NULL` and uniqueness semantics.

### 9.3. Comparing `NULL` in Queries

Use `IS NULL` or `IS NOT NULL`, never `= NULL`:

```sql
SELECT customer_id
FROM customers
WHERE phone_number IS NULL;
```

An application should clearly distinguish "unknown", "not yet entered", "not applicable", and "empty string". Unclear `NULL` design easily leads to confusing `CHECK`/`UNIQUE` conditions.

## 10. Transactions and Constraints

Constraints are checked by the DBMS while executing write operations. If a statement violates a constraint, that statement fails; inside an explicit transaction, the transaction may enter an aborted/error state requiring rollback or handling per DBMS rules.

### 10.1. Multiple Operations in One Transaction

Example creating an order and its order items:

```sql
BEGIN;

INSERT INTO orders (customer_id)
VALUES (1001)
RETURNING order_id;

-- Use the returned order_id to INSERT order_items rows.

COMMIT;
```

If an order item references a non-existent product or an invalid quantity, the foreign key or `CHECK` rejects the operation. The application must roll back the transaction so it does not leave an order missing mandatory items.

### 10.2. Constraints Do Not Automatically Form Complete Business Transactions

Constraints protect individual declared invariants. They do not understand the entire business workflow. For example, the database can ensure an order references an existing customer, yet cannot know whether the current user is authorized to place an order on behalf of that customer.

Transactions group related operations. Constraints validate permitted states. Both mechanisms must be designed together.

### 10.3. Deferrable Constraints

Some DBMSs, including PostgreSQL, support constraints whose checks can be deferred until the end of the transaction:

```sql
ALTER TABLE order_items
ADD CONSTRAINT fk_order_items_order
FOREIGN KEY (order_id)
REFERENCES orders(order_id)
DEFERRABLE INITIALLY DEFERRED;
```

This helps multi-step updates where intermediate states temporarily violate a relationship while the final state at transaction end is valid. Not all constraints are deferrable; syntax and supported constraint types vary by DBMS.

Do not use deferred constraints to mask bad data. The final state must still satisfy rules when the transaction commits.

## 11. Handling Constraint Errors in the Application

When the database rejects a write, the application must distinguish data errors, concurrency conflicts, and system failures.

In PostgreSQL, common SQLSTATE codes include:

| SQLSTATE | Meaning |
| --- | --- |
| `23502` | `NOT NULL` violation |
| `23503` | `FOREIGN KEY` violation |
| `23505` | `UNIQUE` violation |
| `23514` | `CHECK` violation |
| `23P01` | Exclusion constraint violation |

A Java application can read SQLSTATE from `SQLException` or exceptions wrapped by an ORM. Example:

```java
try {
    repository.insertCustomer(email);
} catch (SQLException error) {
    String state = error.getSQLState();

    if ("23505".equals(state)) {
        throw new EmailAlreadyRegisteredException();
    }

    throw error;
}
```

This snippet illustrates the idea of error classification. In real applications, repositories/frameworks may wrap `SQLException` in a `DataAccessException` or persistence exception; extract the root cause and constraint name via your framework/driver API.

### 11.1. Never Return Raw Database Errors to Users

Database messages can expose table names, column names, schema names, or implementation details. Translate known errors into appropriate business messages while logging technical details in a controlled manner.

Examples:

- `UNIQUE` email → "Email is already in use".
- `FOREIGN KEY` → "Cannot save because the related record no longer exists".
- `CHECK` quantity → "Quantity must be greater than 0".
- `NOT NULL` → "Missing required field".

Do not map all SQLSTATE class 23 errors to "invalid data" without distinguishing the cause. Some errors may indicate a bug or a flawed write path.

### 11.2. Conflicts Are Not Always Retryable Errors

A unique violation typically will not resolve by retrying the same payload. Serialization failures or deadlocks may warrant retrying the entire transaction if the operation is safe to repeat. Classify errors by SQLSTATE and DBMS semantics; do not blindly retry every constraint violation.

## 12. ORM Constraints Do Not Replace Database Constraints

ORMs provide annotations to describe mappings and certain rules. However, ORM metadata must be distinguished from constraints actually present in the database schema.

Example:

```java
@Entity
@Table(
    name = "customers",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uq_customers_email",
            columnNames = "email"
        )
    }
)
public class Customer {
    @Id
    private Long id;

    @Column(nullable = false)
    private String email;
}
```

Annotations may be used by the provider when generating schemas or checking mappings. If the production schema is managed by migrations, confirm that migrations actually created `UNIQUE` and `NOT NULL` in the database. Declaring annotations in source code does not prove constraints exist in the running environment.

### 12.1. Schema Generation vs. Migrations

Two common approaches:

- ORM auto-generates/updates schema from mappings, usually suited for learning or controlled experimentation.
- Versioned migrations like Flyway/Liquibase or similar tools manage schema changes by version.

In production, explicit migrations support code review, ordering control, and consistent schema reproduction. After deployment, verify constraints exist in the DBMS catalog and inspect migration status.

### 12.2. Validation Annotations Do Not Equal DB Constraints

Some frameworks offer Bean Validation annotations such as `@NotNull`, `@Size`, `@Email`. These generally validate objects at the application layer. `@Column(nullable = false)` is mapping metadata that may affect schema generation, yet if the live schema lacks `NOT NULL`, the DBMS will not protect against `NULL` merely because the annotation exists in code.

Understand which annotations run at runtime validation, which describe mappings, and which migrations actually alter the database.

## 13. Adding Constraints to Databases with Existing Data

Adding constraints to large live tables can fail due to violating legacy rows, or trigger locks and impact workloads.

### 13.1. Audit Data First

Before adding `UNIQUE`:

```sql
SELECT email, COUNT(*)
FROM customers
GROUP BY email
HAVING COUNT(*) > 1;
```

Before adding `NOT NULL`:

```sql
SELECT COUNT(*)
FROM customers
WHERE email IS NULL;
```

Before adding `CHECK`:

```sql
SELECT COUNT(*)
FROM order_items
WHERE quantity <= 0 OR quantity IS NULL;
```

Before adding `FOREIGN KEY`:

```sql
SELECT oi.order_id
FROM order_items oi
LEFT JOIN orders o ON o.order_id = oi.order_id
WHERE o.order_id IS NULL;
```

Queries must be tailored to your actual schema and `NULL` policy. If violations are found, determine how to repair or remove data per business decisions; never delete records automatically just to let a migration pass.

### 13.2. Safe Rollout Process

1. Identify the constraint and its impact on existing data.
2. Count violating rows and agree on remediation.
3. Deploy application validation to reduce new bad writes.
4. Clean/backfill data in controlled batches.
5. Create the constraint or index using a DBMS-appropriate method.
6. Verify the constraint is enabled and data is valid.
7. Monitor write errors, locks, latency, and logs after rollout.

Step 3 does not replace step 5. It reduces error volume during transition; the DBMS still needs the constraint for final protection.

### 13.3. PostgreSQL `NOT VALID` and `VALIDATE CONSTRAINT`

PostgreSQL allows certain constraints such as `CHECK` and `FOREIGN KEY` to be added with `NOT VALID` to avoid scanning and validating all existing data immediately during the `ADD` step. The constraint still applies to new changes per PostgreSQL behavior; once legacy data is cleaned, run `VALIDATE CONSTRAINT` to verify all rows.

Example:

```sql
ALTER TABLE orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES customers(customer_id)
NOT VALID;

ALTER TABLE orders
VALIDATE CONSTRAINT fk_orders_customer;
```

This capability has limitations depending on constraint type and PostgreSQL version. `UNIQUE`/`PRIMARY KEY` typically require a separate indexing workflow, such as creating a unique index concurrently and attaching the constraint via supported syntax. Check lock levels and version documentation before deploying on large tables.

## 14. Common Anti-Patterns

| Anti-Pattern | Why It Is Dangerous | Fix |
| --- | --- | --- |
| `SELECT` duplicate check then `INSERT`, no `UNIQUE` | Race condition creates duplicate data | `UNIQUE` in DBMS, application handles conflict |
| Validating only in a single API | Batch/jobs or other services can bypass it | Constraints protect shared invariants |
| Using `CHECK` instead of `NOT NULL` | `CHECK` can accept `UNKNOWN`/`NULL` | Declare `NOT NULL` explicitly |
| Using application code to enforce foreign keys | Parent row can be deleted between check and write | `FOREIGN KEY` |
| Relying on ORM annotations without migrations | Production schema may lack constraints | Migrations and catalog verification |
| Catching all constraint errors and ignoring them | Hides bugs and silently drops writes | Classify errors, handle only expected conflicts |
| Using `CASCADE` without careful thought | Deleting one row can wipe out critical data | Choose FK behavior per business rules |
| Using triggers checking multiple rows without locking | Triggers can also hit race conditions | Use appropriate constraints/locking/isolation |
| Dropping constraints for fast imports and forgetting to re-enable | Bad data persists long-term | Controlled disable/re-enable workflow and validation |
| Fixing errors only on the frontend | APIs and other write paths can still send bad data | Multi-layered validation and DB constraints |

## 15. What Should Be Checked in the Application vs. Constrained in the Database?

| Rule | Application | Database |
| --- | --- | --- |
| Required form input field | Validate for early feedback | `NOT NULL` if stored data is mandatory |
| Valid email format | Validate and normalize | `UNIQUE` + `NOT NULL` if email must be unique and always present |
| Referenced ID exists | Can pre-check for early warning | `FOREIGN KEY` |
| Quantity must be positive | Validate input | `NOT NULL` + `CHECK` |
| Status belongs to valid set | Validate workflow | `CHECK` or lookup/FK depending on model |
| User has permission to edit row | Authorization | Additional DB privileges if needed, never replaces business authorization |
| Total budget does not exceed limit | Business check and coordination | Transaction/locking or data model suited to protect invariant |
| One email per account | Can pre-check | `UNIQUE` |
| External code does not collide | Early check | `UNIQUE` on business key |
| End time is after start time | Input validation | Intra-row `CHECK` |

A useful guideline: if a rule must hold regardless of who writes to the database, find a way to enforce it in the DBMS. If a rule depends on request context or user permissions, the application still must enforce it. Many rules require both layers.

## 16. Testing Constraints

Constraints should be tested as part of the schema and data write paths.

### 16.1. Positive Testing

Verify valid data is accepted: creating a customer with a new email, creating an order referencing an existing customer, creating an order item with positive quantity, updating status to an allowed value, and deleting a parent row according to designed FK behavior.

### 16.2. Negative Testing

Verify the DBMS rejects invalid data: inserting duplicate emails, inserting `NULL` into `NOT NULL` columns, inserting zero or negative quantities, inserting an order referencing a non-existent customer, updating status outside the allowed set, and deleting a referenced parent row when using `RESTRICT`.

### 16.3. Concurrency Testing

A concurrency test can open two connections and attempt to write the same email or composite key simultaneously. The expected result is that only one operation succeeds when uniqueness is required; the other receives a handleable conflict.

Do not rely solely on mocked repositories. Run integration tests against the same DBMS/version or compatible environment to test exact constraint semantics, `NULL` handling, locking, and SQLSTATEs.

### 16.4. Migration Testing

- Build the schema from scratch and apply all migrations.
- Upgrade an older schema populated with real or realistic scenario data.
- Verify constraints exist, are validated, and none were missed.
- Inspect execution time, locks, and query impact.
- Verify rollback/forward-fix strategies per project migration practices.

## 17. Practice Exercises with Answers

### Exercise 1 — Why Is `SELECT` Before `INSERT` Insufficient?

Two requests concurrently check that an email does not exist and then both `INSERT`. With application validation alone, what can happen?

**Answer:** Both can pass the check and write two duplicate rows. A database `UNIQUE` constraint prevents the duplicate state.

### Exercise 2 — Choosing Constraints for Email

An email must have a value and must not be duplicated. Which constraints are needed?

**Answer:** `NOT NULL` and `UNIQUE`. `UNIQUE` alone may permit multiple `NULL`s depending on the DBMS.

### Exercise 3 — Does `CHECK` Prevent `NULL`?

A `quantity` column has `CHECK(quantity > 0)` without `NOT NULL`. Can `NULL` be stored?

**Answer:** Yes in PostgreSQL, because `CHECK` does not reject `UNKNOWN`/`NULL` expressions. `NOT NULL` must be added.

### Exercise 4 — Choosing `FOREIGN KEY`

The `orders` table has `customer_id`. How do you guarantee the referenced customer exists?

**Answer:** Declare a `FOREIGN KEY` from `orders.customer_id` to the key in `customers`. The application can pre-check for early feedback.

### Exercise 5 — Choosing Composite `UNIQUE`

Each product may appear only once in a given order. How should this be constrained?

**Answer:** `UNIQUE(order_id, product_id)` on `order_items`.

### Exercise 6 — Single-Row Rule

`starts_at` must precede `ends_at`. Which mechanism should be used?

**Answer:** `CHECK(starts_at < ends_at)` along with `NOT NULL` if both timestamps are mandatory.

### Exercise 7 — Multi-Row Rule

Each customer may have at most one `pending` order. Is a per-row `CHECK` sufficient?

**Answer:** No. In PostgreSQL, you can use a unique partial index on `customer_id` with predicate `order_status = 'pending'`, or another mechanism suited to the DBMS.

### Exercise 8 — Deleting Parent Rows

A customer has referencing orders. If you want to forbid deleting the customer while orders exist, which FK action should be used?

**Answer:** `RESTRICT` or `NO ACTION` depending on desired semantics and check timing.

### Exercise 9 — Is `CASCADE` Always Good?

If deleting a customer uses `ON DELETE CASCADE` to also delete orders and payments, should this be enabled by default?

**Answer:** No. Historical retention, accounting, and business relationship requirements must be evaluated. Cascading can delete critical data unintentionally.

### Exercise 10 — PostgreSQL Constraint Errors

What does SQLSTATE `23505` indicate?

**Answer:** Unique violation. The application can translate it into a business message such as code/email already exists.

### Exercise 11 — ORM Annotations

An entity has `@Column(nullable = false)`, yet the live database lacks `NOT NULL`. Will the DBMS automatically reject `NULL`?

**Answer:** No. Annotations do not automatically alter the production schema if migrations/schema generation have not created the actual constraint.

### Exercise 12 — Checking Data Before Migration

Before adding `UNIQUE(email)`, which query finds duplicate data?

**Answer:**

```sql
SELECT email, COUNT(*)
FROM customers
GROUP BY email
HAVING COUNT(*) > 1;
```

### Exercise 13 — Updating Seat Counts

Two requests concurrently book the last seat. Why is an `UPDATE` conditioned on `remaining_seats > 0` better than `SELECT` then `UPDATE`?

**Answer:** Condition checking and updating are executed atomically on the row by the DBMS; the application checks row count to know whether the seat was reserved. A non-negative `CHECK` provides additional protection.

### Exercise 14 — Should Constraints Be Dropped for Imports?

A batch import hits a foreign key error. Should you drop the constraint to speed up the import and leave it off?

**Answer:** No. Determine import ordering, missing reference data, and remediation. If a DBMS-supported process temporarily disables constraints, it must be controlled, verified, and re-enabled/validated before completion.

### Exercise 15 — Is Testing Sufficient?

All mocked repository unit tests pass. Can we conclude `UNIQUE` and `FK` work in the database?

**Answer:** Not yet. Integration tests on the DBMS are needed to execute constraint-violating `INSERT`/`UPDATE`/`DELETE` statements and test concurrency/migrations.

## 18. Design and Review Checklist

When reviewing a schema or data-writing API, ask:

- [ ] Which invariants must hold for every client writing to the database?
- [ ] Are primary keys declared?
- [ ] Do business keys requiring uniqueness have `UNIQUE`?
- [ ] Do mandatory columns have `NOT NULL`?
- [ ] Do critical value domains have `CHECK` or suitable data types?
- [ ] Do table relationships have `FOREIGN KEY`s?
- [ ] Are `ON DELETE`/`ON UPDATE` actions aligned with business rules?
- [ ] Have `UNIQUE`/`NULL` semantics been confirmed for the DBMS?
- [ ] Do multi-row rules need unique partial indexes, exclusion constraints, locking, or isolation?
- [ ] Does application validation return early, clear errors?
- [ ] Does the application handle expected SQLSTATE/constraint violations?
- [ ] Are ORM annotations reflected in actual migrations?
- [ ] Have migrations checked and cleaned legacy data?
- [ ] Were post-migration constraints verified and validated?
- [ ] Are positive, negative, and concurrency integration tests in place?
- [ ] Do zero batch/job/service write paths bypass shared invariants?
- [ ] Is logging sufficient for investigation without exposing sensitive data?

## 19. Summary

Relying solely on application checks is a design mistake because checks and data writes can be separated by concurrency, multiple clients, and differing write paths.

1. **Application validation improves user experience.** It catches invalid data early and delivers friendly messages.
2. **Database constraints protect shared invariants.** `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, and `CHECK` keep invalid states out of storage.
3. **Race conditions break check-then-write assumptions.** `UNIQUE`, atomic updates, locks, and transactions address corresponding scenarios.
4. **`NULL` and constraint behaviors must be understood per DBMS.** `CHECK` can accept `UNKNOWN`; `UNIQUE` and `NULL` behave differently across DBMSs.
5. **ORM annotations do not prove constraints exist in production.** Migrations and live schema inspection confirm the database is protected.
6. **Constraint errors must be handled intentionally.** Classify SQLSTATEs, translate expected conflicts into business messages, and avoid blind retries.
7. **Testing must run against the DBMS.** Positive, negative, concurrency, and migration tests prove constraints actually work.

Use the application for early validation and error explanation, while placing critical data invariants in the database. When every write path goes through the same protective layer, data is far more reliable and the application spends less effort handling inconsistent states.
