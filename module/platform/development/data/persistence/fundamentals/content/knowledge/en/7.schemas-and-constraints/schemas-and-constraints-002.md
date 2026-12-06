# Column Types, Value Domains, and Required Fields

## 1. From Business Requirements to Storage Schema

In a Java application, an order can be described by an object containing an order ID, customer ID, status, monetary amount, currency, and creation timestamp. Persisting this object to a database is not merely creating columns with the same names as Java fields. You must determine **which values are allowed to exist**, **which values are required**, **which values can be unknown**, and **what the database engine will reject when multiple write paths access the data concurrently**.

Three tightly coupled decisions:

1. **Column type:** integer, exact decimal, string, date, timestamp, boolean, bytes, etc. Column type dictates how the DB represents, compares, and processes values.
2. **Domain of values:** the set of valid values according to business meaning—for example, positive quantities, status belonging to an allowed set, non-negative totals.
3. **Requiredness:** can the value be `NULL`? If data is omitted on creation, does the DB use a default or return an error? Is not knowing a value different from an empty value or `0`?

This lesson belongs to the **Schemas and Constraints** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. These decisions form the foundation for data modeling, queries and indexes, transactions, isolation, and concurrency; they also directly impact the Java persistence boundary, connection error handling, migrations, security, backup, and performance.

### Running Scenario

A course-selling service records orders with the following rules:

- Each order has a stable DB-generated `id` and an existing customer.
- `status` can only be `DRAFT`, `PAID`, or `CANCELLED`.
- `total` is an **exact**, non-negative decimal monetary amount; `currency` is a supported currency code.
- An order in `PAID` status must have `paid_at`; an unpaid order may not have that timestamp yet.
- Customer notes are optional, but `NULL` must never be silently turned into the string `"null"`.
- When a customer omits the status upon order creation, the default value is `DRAFT`. Required fields like `customer_id` must never be guessed.

A sound design turns those sentences into testable column types, DB constraints, and Java rules.

## 2. SQL Data Types Are Part of the Contract

Even though they are all "numbers," `INTEGER`, `BIGINT`, `NUMERIC`, and floating-point types have different properties. Even though they are all "dates/times," `DATE` and an absolute instant cannot substitute for each other. Choose types based on **meaning and value boundaries**, not out of habit by making every column `VARCHAR`.

### 2.1. Common Type Groups

| Need | Illustrative PostgreSQL Type | Common Java Representation | Notes |
| --- | --- | --- | --- |
| Counts, quantities | `INTEGER`, `BIGINT` | `int`, `long` | Have range limits; guard against negatives/overflow with constraints |
| Numeric identifier key | `BIGINT GENERATED ... AS IDENTITY` | `long` | Never use floating-point numbers as IDs |
| Money and exact decimals | `NUMERIC(p,s)` | `BigDecimal` | Declare precision/scale; check rounding |
| Measurements allowing approximation | `REAL`, `DOUBLE PRECISION` | `float`, `double` | Unsuitable for exact monetary decisions |
| Bounded-length strings | `VARCHAR(n)` | `String` | Consider Unicode, normalization, and collation |
| Long text | `TEXT` | `String` | Still enforce API payload limits where needed |
| True/false | `BOOLEAN` | `boolean` / `Boolean` | `NULL` can represent "unknown", distinct from `FALSE` |
| Calendar date | `DATE` | `LocalDate` | Contains no time of day or time zone |
| Absolute instant | `TIMESTAMPTZ` | `OffsetDateTime` or `Instant` via appropriate mapping | Define UTC normalization and time zone rules |
| Time of day | `TIME` | `LocalTime` | Insufficient to represent an absolute instant |
| UUID identifier | `UUID` | `UUID` | Clarify who generates IDs and how they are stored |
| Flexible structured data | `JSONB` | DTO/JSON via serializer | Fields inside JSON do not automatically inherit SQL column constraints |
| Binary data | `BYTEA` | `byte[]` / stream | Specify size limits and access permissions |

The table uses PostgreSQL for illustration; other relational DBMSs have their own syntax, types, and conversion rules. Do not copy DDL verbatim without checking the target DB.

### 2.2. Choosing Numeric Types: Range and Precision

Suppose the system stores `quantity = 12`. `INTEGER` is usually sufficient if business maximums fit. Use `BIGINT` when there is reason to need a larger range. However, `BIGINT` does not enforce "quantity is non-negative"; you still need `CHECK (quantity >= 0)`.

For totals, `NUMERIC(18,2)` in PostgreSQL allows up to 18 significant digits, with 2 digits after the decimal point. This differs from `DOUBLE PRECISION`: binary floating-point numbers cannot represent every decimal fraction such as `0.1` exactly.

```sql
CREATE TABLE numeric_examples (
    quantity    INTEGER NOT NULL CHECK (quantity >= 0),
    unit_price  NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0)
);
```

In PostgreSQL, a value inserted into `NUMERIC(p,s)` can be **rounded to scale** before storage. If the business requires rejecting `12.345` instead of storing `12.35`, check the scale in Java or apply an appropriate rule before sending data to the DB. Do not assume the DB rejects every fractional digit beyond scale.

Currency also needs a unit: the number `100` is incomplete without knowing whether it is VND or USD. Do not blindly apply a two-decimal scale to every currency; the number of minor-unit decimal places depends on the currency code and business policy.

### 2.3. Character Strings, Unicode, and Collation

`VARCHAR(200)` limits length in characters under PostgreSQL rules, not "200 UTF-8 bytes." A Vietnamese character can occupy multiple bytes in storage or transit. Java's `String.length()` counts UTF-16 code units, not UTF-8 bytes and not necessarily user-perceived characters.

Beyond length, clarify:

- **Input normalization:** should leading/trailing whitespace be trimmed? Are whitespace-only strings accepted?
- **Collation and comparison:** are strings differing in case or diacritics considered equal? Rules depend on DB/collation and business requirements.
- **Identifiers/codes:** must `"abc"` be distinguished from `"ABC"`? Do not arbitrarily apply `lower(...)` to every code.
- **Long content:** `TEXT` is flexible, which does not mean the application should accept unbounded payloads.

`CHAR(n)` has space-padding rules in some DBMSs, so do not assume it is better than `VARCHAR(n)` just because a field is always 3 characters long. For fixed-length currency codes, `VARCHAR(3)` paired with an explicit `CHECK` is also an option.

### 2.4. Calendar Dates and Timestamps

A course starting on **November 25** can use `DATE`. A payment occurring at a specific **instant** requires a temporal type representing an absolute point in time, such as `TIMESTAMPTZ` in PostgreSQL.

`TIMESTAMPTZ` stores an instant under PostgreSQL's mechanism; the original time zone name chosen by the user is not automatically retained. If the business needs to know the user selected `Asia/Ho_Chi_Minh`, store the time zone ID separately. When integrating with Java, explicitly specify which instants are UTC and avoid relying on server local time.

### 2.5. Booleans and Three-Valued State

`BOOLEAN NOT NULL DEFAULT FALSE` has two business states: `TRUE` and `FALSE`. A nullable `BOOLEAN`, however, can represent "unanswered"—distinct from "answered no." For example:

- `marketing_consent = TRUE`: consented.
- `marketing_consent = FALSE`: declined.
- `marketing_consent IS NULL`: no decision yet or not yet collected.

Only use three states when the business genuinely distinguishes them; otherwise, `NOT NULL` usually keeps logic and queries simpler.

## 3. Value Domains: A Valid Type Can Still Be Invalid Business Data

An integer `-50` is valid for `INTEGER` but may be meaningless for product quantity. A string `"UNKNOWN_AND_NOT_SUPPORTED"` is valid for `VARCHAR(30)` but invalid for defined order statuses. Thus, **column type** is the first layer; **value domain** adds business conditions.

Common constraints:

| Constraint | What It Protects | Example |
| --- | --- | --- |
| `NOT NULL` | Field cannot hold SQL `NULL` | `customer_id BIGINT NOT NULL` |
| `CHECK` | Validity condition on a row | `total >= 0` |
| `DEFAULT` | Value used when column is omitted or `DEFAULT` is passed | `status DEFAULT 'DRAFT'` |
| `PRIMARY KEY` | Row identity, non-null and unique | `id BIGINT PRIMARY KEY` |
| `UNIQUE` | No two rows share the same logical key per DB rules | `UNIQUE (order_number)` |
| `FOREIGN KEY` | Reference to a valid parent record | `customer_id REFERENCES customers(id)` |
| `CREATE DOMAIN` (PostgreSQL) | Reuse a base type and common constraints | Domain for codes or quantities |

These complement one another. `NOT NULL` does not forbid negative numbers. `CHECK (total >= 0)` does not necessarily block `NULL`. `DEFAULT` does not make a column required. All three may need to appear on the same column.

### 3.1. Expressing Domains with CHECK

```sql
CREATE TABLE course_seats (
    id           BIGINT PRIMARY KEY,
    capacity     INTEGER NOT NULL CHECK (capacity BETWEEN 0 AND 10000),
    seats_taken  INTEGER NOT NULL CHECK (seats_taken >= 0),
    CONSTRAINT ck_seats_not_exceed_capacity
        CHECK (seats_taken <= capacity)
);
```

Here, `capacity` and `seats_taken` live on the same row, so `CHECK` can protect the relationship between them. If enrollments live across multiple rows in another table, an ordinary `CHECK` cannot replace transactions and concurrency controls to ensure total enrollments never exceed capacity.

`CHECK` fits invariants on the current row. Do not try to place cross-table queries or functions depending on external state inside a `CHECK` and expect the DB to re-evaluate them automatically whenever external data changes.

### 3.2. Enums, Reference Tables, and Status Codes

There are three common ways to constrain status codes:

1. `VARCHAR` combined with `CHECK (status IN (...))`, clear when the value set is small and rarely changes.
2. A DB-specific `ENUM` type, offering typing advantages but requiring a migration plan when adding/changing values.
3. A reference table `order_status_codes` with a `FOREIGN KEY`, suitable when codes carry metadata, active flags, or separate management.

There is no single choice for every system. If business status requires complex transition history, checking membership in a list is not enough. For example, `DRAFT → PAID` may be valid while `CANCELLED → PAID` is forbidden; that is a **state transition** rule that must be enforced on update paths with concurrency control.

### 3.3. Domains in PostgreSQL

You can reuse a named rule with `CREATE DOMAIN`:

```sql
CREATE DOMAIN nonnegative_amount AS NUMERIC(18, 2)
    CHECK (VALUE >= 0);

CREATE TABLE sample_fees (
    id     BIGINT PRIMARY KEY,
    amount nonnegative_amount NOT NULL
);
```

`VALUE` represents the value being checked by the domain. A domain's `CHECK` constraint does not automatically forbid `NULL`: the example also adds `NOT NULL` on the column to express requiredness. Domains help reuse a shared meaning, but should not be used for table-specific rules or rules depending on other columns; also consider cross-DB portability and the impact of altering a domain across multiple tables.

## 4. NULL, NOT NULL, and the Difference Between "Missing", "Empty", and "Default"

In SQL, `NULL` denotes **no defined value in that column**. It is not the number `0`, the empty string `''`, or an application-chosen `"UNKNOWN"` status.

| Value | Possible Meaning | Check Query |
| --- | --- | --- |
| `NULL` | Unknown, not applicable, or not provided — needs explicit contract | `IS NULL` |
| `''` | Zero-length string | `= ''` |
| `'   '` | Whitespace-only string | `btrim(col) = ''` in PostgreSQL |
| `0` | An actual number zero | `= 0` |
| `FALSE` | An explicit negative decision | `= FALSE` |
| `'UNKNOWN'` | A meaningful status code defined by the application | `= 'UNKNOWN'` |

Do not use `0` for "no ID" or `1970-01-01` for "unpaid" unless there is an explicit data contract; sentinel values like these make reports, queries, and migrations unreliable.

### 4.1. SQL Three-Valued Logic

Comparison expressions involving `NULL` usually yield `UNKNOWN` (not `TRUE` or `FALSE`):

```sql
SELECT NULL = NULL;       -- UNKNOWN, displayed as NULL
SELECT 10 > NULL;         -- UNKNOWN
SELECT NULL IS NULL;      -- TRUE
SELECT NULL IS NOT NULL;  -- FALSE
```

In a `WHERE` clause, only rows where the condition evaluates to `TRUE` are selected. In PostgreSQL, a `CHECK` constraint is considered satisfied when its expression evaluates to `TRUE` **or `UNKNOWN`**; it only rejects when the expression returns `FALSE`.

Dangerous example:

```sql
CREATE TABLE broken_orders (
    total NUMERIC(18, 2) CHECK (total >= 0)
);
```

The following statement **can succeed**:

```sql
INSERT INTO broken_orders (total) VALUES (NULL);
```

The reason is `total >= 0` evaluates to `UNKNOWN`. If the business requires an amount, declare it explicitly:

```sql
total NUMERIC(18, 2) NOT NULL CHECK (total >= 0)
```

**Key learning rule:** `CHECK` protects the value domain once a value is present; `NOT NULL` protects requiredness. Do not use a simple `CHECK` predicate to replace `NOT NULL` without analyzing three-valued logic.

### 4.2. DEFAULT Is Not Synonymous with NOT NULL

```sql
status VARCHAR(16) NOT NULL DEFAULT 'DRAFT'
```

- When an `INSERT` statement **omits** the `status` column, the DB uses `'DRAFT'`.
- When an `INSERT` uses the `DEFAULT` keyword for the column, the DB uses the default.
- When a client passes **an explicit `NULL`**, `NOT NULL` rejects it; `DEFAULT` does not automatically turn `NULL` into `'DRAFT'`.

```sql
-- Using the orders table below:
INSERT INTO orders (customer_id, currency, total)
VALUES (1, 'VND', 120000.00);
-- status defaults to DRAFT

INSERT INTO orders (customer_id, currency, total, status)
VALUES (1, 'VND', 120000.00, NULL);
-- NOT NULL error; does not automatically become DRAFT
```

If a value should only be provided by the DB, let the DB generate the key/timestamp; the API should not let clients arbitrarily modify those fields. Do not invent fake defaults for genuinely required fields like `customer_id` just to make `INSERT` statements run easily.

### 4.3. Conditional Requiredness

`paid_at` can be `NULL` when an order is unpaid, but cannot be `NULL` when `status = 'PAID'`. This is **state-dependent requiredness**, expressible via a row-level `CHECK`:

```sql
CHECK (status <> 'PAID' OR paid_at IS NOT NULL)
```

Because `status` must be `NOT NULL`, this condition rejects a `PAID` row missing `paid_at`. If you want to ensure every status other than `PAID` has no `paid_at`, you can use a bidirectional condition, but only do so if the business truly forbids retaining payment time in refunded/cancelled states.

### 4.4. Optional Fields Need Semantics

A nullable `note TEXT` field permits null. Yet API rules must clarify:

- In a create request: are an omitted field and `null` treated the same?
- In a PATCH request: does an omitted field mean "keep unchanged," while `null` means "clear the note"?
- On read: return `note: null` or omit the property from JSON?
- In analytics: do we need to distinguish users who entered an empty note from users who never entered anything?

This is part of the contract between the API, Java model, and DB. Do not let serialization library defaults decide business behavior.

## 5. A Sample Schema with Complete Types, Domains, and Required Fields

Below is illustrative DDL for **PostgreSQL**. One user can have many orders; `orders` references `customers` via a foreign key. The statements are written to run top-to-bottom in a test DB.

```sql
CREATE TABLE customers (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email        VARCHAR(320) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    phone        VARCHAR(32),
    is_active    BOOLEAN NOT NULL DEFAULT TRUE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT ck_customer_email_not_blank
        CHECK (length(btrim(email)) > 0),
    CONSTRAINT ck_customer_name_not_blank
        CHECK (length(btrim(display_name)) > 0)
);

CREATE TABLE orders (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    currency    VARCHAR(3) NOT NULL,
    total       NUMERIC(18, 2) NOT NULL,
    status      VARCHAR(16) NOT NULL DEFAULT 'DRAFT',
    note        TEXT,
    paid_at     TIMESTAMPTZ,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    version     BIGINT NOT NULL DEFAULT 0,

    CONSTRAINT ck_order_currency
        CHECK (currency IN ('VND', 'USD')),
    CONSTRAINT ck_order_total
        CHECK (total >= 0),
    CONSTRAINT ck_order_status
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELLED')),
    CONSTRAINT ck_order_paid_at
        CHECK (status <> 'PAID' OR paid_at IS NOT NULL),
    CONSTRAINT ck_order_version
        CHECK (version >= 0)
);

CREATE INDEX idx_orders_customer_created
    ON orders (customer_id, created_at DESC, id DESC);
```

Here:

- `id` is a DB-generated primary key; it identifies the row and must not change like a title or note.
- `customer_id` is both `NOT NULL` and a `FOREIGN KEY`. These are two distinct conditions: **an ID is required** and **the ID must reference an existing customer**.
- `currency` is restricted to the currencies supported in the example. A real application must define how new codes and corresponding fractional rules are supported.
- `total` is an exact, non-negative, non-`NULL` decimal.
- `status` defaults to `DRAFT` while still constrained to the valid code set.
- `paid_at` is optional with a state-dependent rule.
- `note` allows `NULL` and does not silently default to an empty string.
- `version` is ready for optimistic locking when two requests update concurrently.
- `created_at`/`updated_at` are initialized on insert. **DEFAULT does not automatically refresh `updated_at` on UPDATE**; write logic must update it or use an explicitly designed trigger.

The `customers` table does not yet place a unique constraint on email because email comparison rules may need clarification. The system must decide on case sensitivity, normalization, and shared emails across accounts before adding an appropriate unique rule. If policy requires emails to be unique as stored verbatim, `UNIQUE (email)` can be used; if case-insensitivity is required, design an appropriate normalized key, collation, or index.

### 5.1. Testing Directly with SQL

```sql
-- Create customer, assuming DB returns id = 1.
INSERT INTO customers (email, display_name)
VALUES ('student@example.com', 'Java Learner')
RETURNING id;

-- Valid: omit status and note, DB uses DRAFT and NULL.
INSERT INTO orders (customer_id, currency, total)
VALUES (1, 'VND', 120000.00)
RETURNING id, status, note, version;

-- Invalid: negative total.
INSERT INTO orders (customer_id, currency, total)
VALUES (1, 'VND', -5.00);

-- Invalid: unsupported currency.
INSERT INTO orders (customer_id, currency, total)
VALUES (1, 'XYZ', 100.00);

-- Invalid: PAID without payment timestamp.
INSERT INTO orders (customer_id, currency, total, status)
VALUES (1, 'VND', 100.00, 'PAID');

-- Invalid: customer_id = NULL.
INSERT INTO orders (customer_id, currency, total)
VALUES (NULL, 'VND', 100.00);

-- Invalid: customer_id not present in customers.
INSERT INTO orders (customer_id, currency, total)
VALUES (999999, 'VND', 100.00);
```

The failing statements are shown to be **run individually as separate test cases**. If a tool executes all of them in a single transaction and one violates a constraint, PostgreSQL puts the transaction in an aborted error state until `ROLLBACK` or handling via a savepoint. Do not run a batch containing an error and assume subsequent statements failed because of the schema.

### 5.2. Observing NULL and Defaults

```sql
SELECT
    id,
    status,
    note,
    note IS NULL AS note_was_absent,
    paid_at,
    total
FROM orders
ORDER BY id;
```

An order created with `note` omitted will have `note IS NULL = TRUE`. The default `status` of `DRAFT` is a real business state, distinct from "status unknown."

### 5.3. CHECK Protects a Single Row, Not Enough for the Whole System

An order has multiple detail lines:

```sql
CREATE TABLE order_items (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id   BIGINT NOT NULL REFERENCES orders(id),
    product_id BIGINT NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    CONSTRAINT uq_order_item_product UNIQUE (order_id, product_id)
);
```

These constraints protect each order line, related IDs, and duplicate products within the same order. But does `orders.total` equal `SUM(quantity * unit_price)` across lines? **No simple row-level CHECK on `orders` automatically enforces that multi-row sum**. You must design transactional write workflows, locking/contention prevention, or recomputation from an authoritative source. If multiple services can modify order items independently, the total invariant must be defined even more rigorously.

## 6. UNIQUE, PRIMARY KEY, and FOREIGN KEY: Domain Boundaries

### 6.1. PRIMARY KEY and Identity

`PRIMARY KEY` combines uniqueness and non-nullability. A table can use a natural key or surrogate key; the choice must consider whether the value can change. Email or product name often changes, so a stable `id` avoids updating foreign keys across many tables when users edit data.

### 6.2. UNIQUE and Optional Fields

`UNIQUE` can apply to one or multiple columns:

```sql
ALTER TABLE customers
ADD CONSTRAINT uq_customer_email UNIQUE (email);
```

In PostgreSQL, a default unique constraint allows multiple `NULL` values because nulls are treated as distinct in uniqueness checks. That **does not affect the email example** because `email` is `NOT NULL`, but it matters for fields like `phone` if made unique later. If the business requires "at most one row with null," use an appropriate structure/constraint (PostgreSQL supports `NULLS NOT DISTINCT` in newer versions).

Pay attention to **collation and normalization**: are `'Alice@Example.com'` and `'alice@example.com'` considered duplicates? The answer depends on policy, normalized data, and DB comparison behavior. Do not solve this with a simplistic regex; validating email syntax and enforcing uniqueness rules are two separate problems.

### 6.3. FOREIGN KEY and Required Fields

A `FOREIGN KEY` only ensures a valid target **when a value is present to check**; with a nullable single-column FK, a row with null references nothing. If every order must belong to a customer, write `customer_id BIGINT NOT NULL REFERENCES customers(id)`.

When deleting a customer, the DB can block deletion because orders exist, or execute the declared `ON DELETE` action. Do not blindly put `ON DELETE CASCADE` on transactional data that needs history preserved; decide based on ownership, retention obligations, and deletion rules. With soft-delete rules, an ordinary FK does not automatically treat a row with `deleted_at` set as non-existent.

### 6.4. Strong DB Constraints and Java Validation Coexist

- Java validates early to return user-friendly messages and reduce invalid requests hitting the DB.
- The DB acts as the safeguard across every write path, including batches, background jobs, scripts, and concurrent requests.
- Never assume controller validation protects a global invariant or multi-row relationship against race conditions.
- When the DB rejects data, the service should map the error to a business message; never expose stack traces, SQL, or sensitive parameters to users.

## 7. Representing Required Fields in Java and JDBC

A good schema only realizes its full value when the Java boundary maps types and nulls consistently. Common situations:

| PostgreSQL | Java | Common Mistake |
| --- | --- | --- |
| `BIGINT NOT NULL` | `long` / `Long` | Using primitive `long` defaulting to `0`, hiding a missing request ID |
| `NUMERIC(18,2)` | `BigDecimal` | Using `double` and introducing rounding errors |
| `VARCHAR NOT NULL` | Validated `String` | Java `String` can still be `null`; Java's type does not prevent it |
| `BOOLEAN NOT NULL` | `boolean` | Failing to distinguish "omitted" from `false` in a request DTO |
| Nullable `BOOLEAN` | `Boolean` | Primitive `boolean` cannot express "unknown" |
| `DATE` | `LocalDate` | Confusing calendar dates with timestamps |
| `TIMESTAMPTZ` | `OffsetDateTime` or mapped `Instant` | Assuming the JVM default time zone |
| Nullable `TEXT` | Nullable `String` | Writing the string `"null"` to the DB or converting null to empty string |

### 7.1. Input DTOs Differ from Validated Entities

An incoming network request is **untrusted data**. If JSON omits `customerId` and the framework binds it to a primitive `long` defaulting to `0`, the application might return "customer 0 not found" instead of "missing customerId." Use `Long` in input DTOs to detect omitted values, check for `null`, and only then convert to `long` once validated.

For monetary amounts, use `BigDecimal` and validate non-negativity, scale, and range. Do not pass a JSON number through `double` if unit-level accuracy is required.

### 7.2. JDBC Illustration: Writing Typed Data

Example using Java 17, PostgreSQL, and the `orders` table above. `RETURNING id` is PostgreSQL syntax.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Set;
import javax.sql.DataSource;

record NewOrder(
        Long customerId,
        String currency,
        BigDecimal total,
        String note
) {}

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long create(NewOrder input) throws SQLException {
        if (input.customerId() == null || input.customerId() <= 0) {
            throw new IllegalArgumentException("Missing valid customerId");
        }
        if (input.currency() == null
                || !Set.of("VND", "USD").contains(input.currency())) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        if (input.total() == null || input.total().signum() < 0) {
            throw new IllegalArgumentException("total must be non-negative");
        }

        BigDecimal total;
        try {
            total = input.total().setScale(2, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                    "total has too many decimal places", ex);
        }
        if (total.precision() > 18) {
            throw new IllegalArgumentException("total exceeds NUMERIC(18,2)");
        }

        String sql = """
            INSERT INTO orders (customer_id, currency, total, note)
            VALUES (?, ?, ?, ?)
            RETURNING id
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, input.customerId());
            statement.setString(2, input.currency());
            statement.setBigDecimal(3, total);

            if (input.note() == null) {
                statement.setNull(4, Types.VARCHAR);
            } else {
                statement.setString(4, input.note());
            }

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    throw new SQLException("DB did not return order ID");
                }
                return rows.getLong(1);
            }
        }
    }
}
```

Understand these choices clearly:

1. The DTO uses `Long customerId` to detect missing fields; the repository uses validated `long`.
2. `setBigDecimal` preserves decimal semantics. `setScale(2, UNNECESSARY)` rejects inputs needing rounding while expanding exact equivalents like `10` to `10.00`.
3. `setNull` passes a typed SQL null, unlike `setString(4, "null")`.
4. The statement omits `status`, `created_at`, `updated_at`, and `version` so the DB applies defaults; the application does not pass `NULL` for those columns.
5. `try-with-resources` closes the statement, result set, and returns the connection to the pool.
6. Java validation fails fast; the DB retains `NOT NULL`, `CHECK`, and FK as independent safeguards. If the customer is deleted or changed after client checks, the DB can reject the FK/logic at write time.

This example only illustrates inserting a single row. When an operation spans an order, multiple `order_items`, and an outbox, the service must place related writes in the **same transaction**; multiple repository methods each opening their own auto-commit connection do not form a transaction.

### 7.3. Reading SQL NULL Correctly

With `ResultSet.getLong("customer_id")`, if the SQL column is null, the primitive returns `0` and you must check `wasNull()` to distinguish it; better yet, make `customer_id` non-nullable in the schema. For nullable columns, use an appropriate getter and explicitly check for null; `getObject` with a supported type can be helpful.

For example:

```java
String note = rows.getString("note");
if (note == null) {
    // No note; do not equate with empty string.
}
```

Do not silently replace every missing value with `0` or `""` in a mapper if the business needs to distinguish absence.

## 8. Interaction Between Constraints, Transactions, and Concurrency

### 8.1. Constraint Violations During Writes

DB constraints are evaluated under the engine's rules at write time. In PostgreSQL, an `INSERT` violating `NOT NULL`, `CHECK`, or an FK raises an error. If inside a transaction, the application must handle it via rollback or an appropriate savepoint; do not continue treating the transaction as successful.

An `SQLException` may carry an SQLSTATE and driver details. In PostgreSQL, common codes include:

| SQLSTATE | Error Type | Service Handling |
| --- | --- | --- |
| `23502` | not_null_violation | Return required-field error or server data error |
| `23503` | foreign_key_violation | Invalid reference or blocked delete operation |
| `23505` | unique_violation | Duplicate key or request conflict |
| `23514` | check_violation | Value outside defined domain |
| `22003` | numeric_value_out_of_range | Numeric value out of range |
| `40001` | serialization_failure | Can retry the entire transaction if safe |
| `40P01` | deadlock_detected | Roll back and consider bounded retry |

Mapping errors by **constraint name** often produces clearer messages; however, do not rely on DB error text as a stable API. Never expose raw SQL, secret keys, or sensitive data from the driver to clients.

### 8.2. Constraints Protect Domains, Not All Race Conditions

Example of remaining seats:

```sql
CREATE TABLE workshops (
    id              BIGINT PRIMARY KEY,
    seats_remaining INTEGER NOT NULL CHECK (seats_remaining >= 0)
);
```

Two requests both see one seat left. If Java reads `1` and both unconditionally set `0` with an unguarded `UPDATE`, the constraint still sees a non-negative number, yet the system may confirm **two** registrations for one seat. Therefore, check and update atomically:

```sql
UPDATE workshops
SET seats_remaining = seats_remaining - 1
WHERE id = :workshop_id
  AND seats_remaining > 0;
```

The service proceeds to create the registration **only if exactly one row was updated**, and must run inside the same transaction as the registration `INSERT`. The `CHECK` constraint prevents negative numbers as a last line of defense, while conditional updates and transactions enforce the invariant under contention.

For multi-row or multi-table invariants, evaluate transaction isolation, locking, and `write skew` risks; a row-level `CHECK` alone cannot prove an aggregate rule always holds.

### 8.3. CHECK and Concurrent Locking

`CHECK (version >= 0)` prevents negative versions, but cannot detect one user overwriting another's edit. With optimistic locking, include the version condition directly in the `UPDATE`:

```sql
UPDATE orders
SET note = :note,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :order_id
  AND version = :expected_version;
```

If 0 rows are updated, the order may not exist or its version has changed. The service must classify this by permissions, state, and API contract. Never treat 0 rows as success when the user requested updating a specific record.

## 9. Required Fields That Change Across the Business Lifecycle

A new order may lack `paid_at`, yet once it transitions to `PAID` it must have one. Such requirements should be expressed by **record state**, not by a fake timestamp default like `1970-01-01`.

Example controlled state transition:

```sql
UPDATE orders
SET status = 'PAID',
    paid_at = CURRENT_TIMESTAMP,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :order_id
  AND status = 'DRAFT'
  AND version = :expected_version;
```

This statement transitions `DRAFT → PAID` only when the version still matches and sets the payment time atomically. `CHECK (status <> 'PAID' OR paid_at IS NOT NULL)` in the DB blocks any other write path trying to set `PAID` without a timestamp.

However, `CHECK` alone does not forbid every invalid state transition, because it only observes the row **after** the change. Rules like "do not transition CANCELLED back to PAID" must be protected by conditional updates, transactions, or an architecture-appropriate mechanism.

If a field is only required in certain states, do not declare it unconditionally `NOT NULL` and stuff fake values into it. Explicitly design the states, transition conditions, and update timing.

## 10. Schema Evolution When Adding a Required Field

In a DB with many existing rows, a new requirement "every order must have a `sales_channel`" cannot be rolled out safely by adding a `NOT NULL` column and assuming all historical data has values. You must plan compatibility across application versions, schema, and stored data.

### 10.1. Expand → Backfill → Tighten Pattern

PostgreSQL example:

```sql
-- Phase 1: add nullable column so old app versions do not break.
ALTER TABLE orders
ADD COLUMN sales_channel VARCHAR(20);

-- Phase 2: deploy new application that begins writing sales_channel.
-- Phase 3: backfill historical rows with business-justified values.
-- Illustrative example, only if old orders are genuinely known to come from web:
UPDATE orders
SET sales_channel = 'WEB'
WHERE sales_channel IS NULL;

-- Phase 4: block values outside the valid domain.
ALTER TABLE orders
ADD CONSTRAINT ck_order_sales_channel
CHECK (sales_channel IN ('WEB', 'MOBILE', 'PARTNER')) NOT VALID;

-- PostgreSQL: scan existing rows and mark constraint as validated.
ALTER TABLE orders
VALIDATE CONSTRAINT ck_order_sales_channel;

-- Phase 5: once all rows have values and new writers comply,
-- tighten requiredness.
ALTER TABLE orders
ALTER COLUMN sales_channel SET NOT NULL;
```

**Note:** Phase 4 only checks the allowed set **when the field has data**; `NULL` is still not rejected by this `CHECK`. You must verify/backfill thoroughly before running `SET NOT NULL`. The feasibility, table-scan duration, and locking level of `SET NOT NULL` depend on the PostgreSQL version, table size, and rollout plan; do not assume it is instantaneous or lock-free.

In PostgreSQL, a new `CHECK ... NOT VALID` is still enforced for newly inserted/updated rows; `VALIDATE CONSTRAINT` checks existing data. Distinguish DB features supporting `NOT VALID` from adding `NOT NULL`.

If historical data contains orders from multiple channels that cannot be inferred, **never assign them all to `WEB`** just to fill nulls. Use source data to backfill, or explicitly define an `UNKNOWN` state if the business permits.

### 10.2. Changing Value Domains and Widths

When adding `status = 'REFUNDED'`, both the DB and application must be deployed in compatible order. If the DB permits the new value before old consumers/apps know how to read it, errors can occur. If the new app writes it before the DB relaxes `CHECK`, writes fail. Plan for the overlap window where multiple versions run concurrently.

When widening from `INTEGER` to `BIGINT` or changing `NUMERIC(12,2)` to `NUMERIC(18,2)`, inspect impacts on Java DTOs, APIs, indexes, exports, reports, and replicas. Type changes can rewrite table data or hold locks; measure and roll out using versioned migrations.

### 10.3. Do Not Overwrite Historical Data with a Wrong Default

Turning a nullable column into a required one changes business meaning. Before backfilling, ask:

- Was the old data genuinely absent or lost on ingestion?
- Is there another source to recover the true value?
- Should an "unknown" state be added instead of guessing?
- Do reporting systems interpret `NULL` in a specific way?
- Can old backups and logs restore cleanly into the new schema?

A migration is only complete when the application can **read and write both old and new data correctly**, not merely when `ALTER TABLE` finishes.

## 11. Indexes and Performance Tied to Column Types

Type and constraint choices affect access costs:

- `BIGINT` generally takes more bytes than `INTEGER`; do not use excessive width when limits are known, yet do not pick a type too small and risk overflow.
- `NUMERIC` fits exact decimals but has different processing costs than integers/floats; choose correctness first, then measure.
- `VARCHAR` and `TEXT` have indexing, collation, and comparison characteristics; indexing a normalized expression like `lower(email)` should be evaluated with real queries.
- `UNIQUE` and `PRIMARY KEY` are usually backed by DB indexes; writes must maintain those structures.
- `FOREIGN KEY` does not automatically create an index on the child referencing column in PostgreSQL; adding an index may be needed for frequent joins, lookups, or parent deletes/updates.
- Complex `CHECK` expressions can add write overhead; functions in constraints must be chosen carefully.
- Columns with many `NULL` values can affect statistics and query plans; indexing or partial indexes should be driven by actual workloads.

Example:

```sql
-- Useful if frequently fetching orders by customer and most recent timestamp.
CREATE INDEX idx_orders_customer_recent
ON orders (customer_id, created_at DESC, id DESC);
```

**Do not create duplicate indexes on the same columns if an equivalent index already exists.** The sample schema already declared `idx_orders_customer_created` for this query; the SQL above only illustrates index shape, not an instruction to run it again in the same DB. Before adding an index, inspect `EXPLAIN`, row counts, and write overhead, then re-measure after the change.

Adding indexes speeds up many reads but can slow inserts/updates and increase storage and migration duration. Under heavy write loads, balance against p95/p99 latency and actual throughput.

## 12. Security and Correctness at the Data Boundary

A right column type alone does not guarantee safe data usage. Core rules:

1. **Parameterized queries:** use `PreparedStatement` / query parameters instead of concatenating input strings into SQL. `CHECK` constraints do not stop SQL injection.
2. **Authorization:** a user allowed to edit a note is not necessarily allowed to change `status`, `total`, or `customer_id`. Only allow changes to fields explicitly exposed in the API.
3. **Least-privilege DB roles:** the application account should not have permissions to arbitrarily alter schemas or disable constraints.
4. **Multi-tenancy:** every query and update must enforce ownership/tenant scope. `NOT NULL` on `tenant_id` is necessary if every record requires a tenant, but alone it does not stop users from accessing another tenant.
5. **Payload limits and secret protection:** enforce API size limits, protect sensitive data access, secure connections, and avoid logging SQL with sensitive parameters.
6. **Format and unit validation:** monetary amounts, timestamps, emails, and identifiers need clear parsing/normalization rules—never accept arbitrary strings just because the DB allows `VARCHAR`.
7. **Backup and recovery:** backups must preserve schemas and corresponding constraints; rehearse restores, verify checksums, and validate data post-recovery.

A system can have thorough constraints and still be broken if a service lets a user change `customer_id` to someone else's customer; the DB only knows that ID exists, not whether the caller has permission. Authorization rules must be enforced against user context and business rules.

## 13. Common Design Mistakes

| Mistake | Why It Is Dangerous | How to Avoid |
| --- | --- | --- |
| Using `VARCHAR` for everything | Loses type checking; numeric sorting/querying can break | Use SQL types matching meaning |
| Using `DOUBLE` for exact money | Binary rounding errors; totals/comparisons become unreliable | `NUMERIC/DECIMAL` and `BigDecimal` |
| Using `CHECK (x >= 0)` without `NOT NULL` | `NULL` slips through via three-valued logic | Declare requiredness explicitly |
| Assuming `DEFAULT` replaces client-sent `NULL` | DEFAULT does not apply on explicit null | Design DTOs and INSERT statements clearly |
| Replacing all `NULL`s with empty string or `0` | Loses "unknown" information and skews analytics | Define the meaning of each state |
| Validating only in the frontend | Jobs/batches and other write paths bypass it | Enforce DB constraints and Java validation |
| Making email unique without comparison policy | Logical duplicates or false rejections depending on collation | Clarify canonicalization/unique keys |
| Adding `NOT NULL` to an old table without backfill | Migration fails or assigns wrong defaults | Expand, evidence-based backfill, validate, contract |
| Using `CHECK` to validate multi-table sums | Cannot protect concurrent changes across rows | Transactions, locks, conditional writes, and total design |
| Using Java `@NotNull` as a DB constraint substitute | Validator may not run on every write path | Keep `NOT NULL`/constraints in schema |
| Combining `created_at` and `updated_at` | Fails to separate creation time and modification time | Two columns with clear update rules |
| Returning raw SQL errors to clients | Can leak data and system internals | Map SQLSTATE/constraints to safe messages |

## 14. Process for Choosing Type and Requiredness for a New Field

Before adding a field to a schema, answer in order:

1. **Meaning:** what does the data describe? Which unit, time zone, scope, or identity?
2. **Type and bounds:** integer, exact decimal, calendar date, instant, string, or JSON? What is the maximum range?
3. **Requiredness:** is it required at creation? When can it be unknown or not applicable? How does `NULL` differ from empty values?
4. **Default:** is there a default that is **genuinely business-accurate**? Who sets it: app or DB?
5. **Domain and relationships:** can `CHECK`, `UNIQUE`, FK, or a reference table be used? Are there state transition rules?
6. **Concurrency and transactions:** does the condition involve multiple rows/tables or prior state on update?
7. **API and Java:** do parsers, DTOs, validation, and JDBC/ORM mappers handle null and types properly?
8. **Schema evolution:** how will historical data be backfilled? Will older app versions still write during rollout?
9. **Operations:** which indexes serve queries, can backups/historical schemas restore cleanly, and how are permissions and retention managed?
10. **Testing:** create valid, boundary, null, out-of-domain, concurrency-conflict, and rollback test cases to prove the rules.

Naming constraints meaningfully, such as `ck_order_total`, makes debugging errors and writing migrations much easier than relying on obscure auto-generated names.

## 15. Comprehensive Practice Exercise

Use a test PostgreSQL instance and a small Java application. Run on synthetic data; store DDL in versioned migrations if your learning environment uses a migration tool.

### Part A — Classify Fields and Domains

For the `orders` entity, create a specification table:

| Field | Proposed Type | Required? | Domain / Value Source |
| --- | --- | --- | --- |
| `id` | `BIGINT IDENTITY` | Yes | DB-generated, primary key |
| `customer_id` | `BIGINT` | Yes | FK to existing customer |
| `currency` | `VARCHAR(3)` | Yes | `VND`/`USD` in example |
| `total` | `NUMERIC(18,2)` | Yes | `>= 0`, exact scale |
| `status` | `VARCHAR(16)` | Yes | `DRAFT`/`PAID`/`CANCELLED`, default `DRAFT` |
| `note` | `TEXT` | No | `NULL` or string, per API limit |
| `paid_at` | `TIMESTAMPTZ` | Conditional | Required if `PAID` |
| `version` | `BIGINT` | Yes | `>= 0`, incremented on update |

Explain which cases need `NOT NULL`, `DEFAULT`, `CHECK`, FK, or service-layer constraints.

### Part B — Run Edge Cases

1. Create a customer with a valid name; test empty and whitespace-only names.
2. Create an order omitting `status`; verify it receives `DRAFT`.
3. Send explicit `status = NULL`; verify `NOT NULL` error.
4. Send `total = -0.01`, `NULL`, and an out-of-range value; record error types.
5. Try `total = 1.234`; compare DB behavior with Java `RoundingMode.UNNECESSARY` validation.
6. Create a `PAID` order without `paid_at`; verify `CHECK` rejects it.
7. Create an order referencing a non-existent `customer_id`; verify FK rejection.
8. Read `note` as `NULL` vs `''`; prove the two results differ.
9. Run two updates with the same `expected_version`; only one succeeds when version-guarded.
10. Write an SQL case intentionally making a `CHECK` expression evaluate to `UNKNOWN`; explain why `NOT NULL` is needed.

### Part C — Migration

Suppose you want to add a required `sales_channel`:

1. Add the nullable column.
2. Deploy the new write path under an explicit contract.
3. Find data sources to backfill old rows, noting rows that cannot be inferred.
4. Add and validate the domain check, ensuring no nulls remain before `SET NOT NULL`.
5. Test old and new application versions against the same schema during the transition window.
6. Test restoring a backup of the old schema and upgrading its data to the new schema.

### Part D — Self-Assessment Questions

1. How do `NUMERIC(18,2)` and `DOUBLE PRECISION` differ when storing money?
2. Do `NOT NULL` and `CHECK (x > 0)` have overlapping or identical functionality?
3. Why can `CHECK (total >= 0)` allow `NULL`?
4. When `status` has `DEFAULT 'DRAFT'`, does an INSERT sending `NULL` receive `DRAFT`?
5. How should `''`, `NULL`, `0`, and `FALSE` be handled?
6. Why does a nullable foreign key fail to guarantee an order must belong to a customer?
7. If two transactions concurrently decrement inventory, is `CHECK (stock >= 0)` enough to protect how many orders are confirmed?
8. Can Java's `@NotNull` replace DB `NOT NULL`?
9. Why does a new required field need a backfill strategy before tightening the schema?
10. When should you use `VARCHAR + CHECK`, a reference table, or a DB-specific enum?
11. Why does `updated_at DEFAULT CURRENT_TIMESTAMP` not update automatically on `UPDATE`?
12. How do you classify invalid input, missing FK, and concurrency conflicts without leaking internal SQL?

A durable schema must describe **data meaning**, not just storage slot sizes. Column types govern representation; value domains define valid data; `NOT NULL` and `DEFAULT` govern missing fields; `CHECK`, unique keys, and foreign keys enforce their respective rules. Combining them with Java validation, transactions, concurrency control, and migrations keeps data accurate as the application grows and gains multiple write paths.
