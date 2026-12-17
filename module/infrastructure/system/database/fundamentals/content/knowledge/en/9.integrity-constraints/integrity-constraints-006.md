# How DEFAULT Differs from Check Constraints

Suppose a sales system has a `status` column in an orders table. When a customer creates a new order, the application typically wants the initial status to be `NEW`. However, the application must not be allowed to write an arbitrary status such as `ARCHIVED`. These two requirements look similar yet are fundamentally different:

- **`DEFAULT`** answers: *"If a write statement does not specify a value for the column, what value should the database fill in?"*
- **`CHECK`** answers: *"Does a value or combination of values being written to a row satisfy the validity rule?"*

`DEFAULT` is a **default-value provisioning rule**, whereas `CHECK` is an **integrity constraint**. Both can be declared on the same column, yet neither replaces the other's function. In many designs, `NOT NULL` is also needed to ensure the column actually holds a value.

This lesson belongs to the **Integrity Constraints** chapter of the **DATABASE_FUNDAMENTALS** module. Understanding this distinction helps with designing table structures and keys, choosing data types, writing accurate SQL, keeping data consistent in transactions, and operating reliable database management systems.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the meaning of `DEFAULT`, `CHECK`, and `NOT NULL` using practical scenarios.
2. Predict behavior when `INSERT` omits a column, specifies `DEFAULT`, passes a valid value, or passes an explicit `NULL`.
3. Understand how `CHECK` validates `INSERT` and `UPDATE`, including cases where the expression returns **UNKNOWN** due to `NULL`.
4. Distinguish default values from domain constraints, multi-column constraints, primary keys, foreign keys, and uniqueness.
5. Design PostgreSQL tables combining default values with multiple constraints for status, monetary amounts, and timestamps.
6. Recognize common pitfalls when altering schemas, passing data through APIs, and relying on `DEFAULT` to mask missing data.

## 2. Two Different Functions in One Schema

Consider a retry-count column for a job:

~~~sql
retry_count INTEGER NOT NULL DEFAULT 0 CHECK (retry_count >= 0)
~~~

Where:

- `INTEGER` defines the **data type**, meaning the kind of values representable.
- `DEFAULT 0` supplies an **initial value** if the write statement omits the column or requests the default.
- `CHECK (retry_count >= 0)` rejects **negative values**.
- `NOT NULL` rejects cases where the column **has no SQL value**.

None of these clauses fully replaces the others. Removing `DEFAULT` forces the application to supply the initial value; removing `CHECK` allows the application to write `-5`; removing `NOT NULL` allows writing an explicit `NULL`.

| Criterion | `DEFAULT` | `CHECK` |
|---|---|---|
| Purpose | Supplies a value when none is specified in the write operation. | Evaluates the validity condition of a data row. |
| Auto-generates a value? | **Yes**, when default-application conditions are met. | **No**; only accepts or rejects. |
| Applies when `INSERT` omits the column? | Yes; the default value is used if declared. | Yes; the resulting row must pass validation. |
| Applies when `INSERT` has an explicit value? | Normally **does not** override the supplied value. | Validates the proposed row/value to be written. |
| Applies on `UPDATE`? | Does not re-apply automatically unless `SET col = DEFAULT` is specified. | Validates the row state after updating. |
| Prevents `NULL`? | **No**. | Not necessarily: UNKNOWN expressions are typically accepted. |
| Guarantees uniqueness? | No. | Does not replace `UNIQUE`/`PRIMARY KEY`. |
| Role in design | Initialization policy and write convenience. | Data integrity rule enforced by the DBMS. |

**Key point:** `DEFAULT` answers *"What to fill in?"*; `CHECK` answers *"Is storing it allowed?"*. A default value must also satisfy the constraints applicable to the column and row.

## 3. How Does DEFAULT Work?

### 3.1. Setting Defaults at Table Creation

**PostgreSQL** example:

~~~sql
CREATE TABLE job_queue (
    job_id      BIGINT PRIMARY KEY,
    status      VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    retry_count INTEGER NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    note        TEXT
);
~~~

When `status`, `retry_count`, or `created_at` is omitted, the DBMS uses the corresponding default expressions. For `note`, which has no default and is nullable, the new value is typically `NULL`.

~~~sql
INSERT INTO job_queue (job_id)
VALUES (1)
RETURNING job_id, status, retry_count, created_at, note;
~~~

The result has `status = 'PENDING'`, `retry_count = 0`, `created_at` set to the DBMS-determined timestamp, and `note = NULL`. This is an initial value, **not a validation constraint**.

### 3.2. When Is DEFAULT Used?

In PostgreSQL and many relational DBMSs, there are two common ways:

**Method 1 – omit the column in the `INSERT` column list:**

~~~sql
INSERT INTO job_queue (job_id, note)
VALUES (2, 'Pending processing');
~~~

**Method 2 – use the `DEFAULT` keyword explicitly:**

~~~sql
INSERT INTO job_queue (job_id, status, retry_count)
VALUES (3, DEFAULT, DEFAULT);
~~~

Both examples use the default values for `status` and `retry_count`. Do not confuse the SQL keyword `DEFAULT` with the text string `'DEFAULT'`: the string is a user-supplied literal value and does not trigger the default mechanism.

### 3.3. Passing Explicit NULL Is Not the Same as Omitting the Column

This is a crucial distinction. On a table with `status VARCHAR(16) NOT NULL DEFAULT 'PENDING'`:

~~~sql
-- Valid: uses DEFAULT to receive 'PENDING'.
INSERT INTO job_queue (job_id, status)
VALUES (4, DEFAULT);

-- Fails: explicit NULL passed, violating NOT NULL.
INSERT INTO job_queue (job_id, status)
VALUES (5, NULL);
~~~

In the second statement, `DEFAULT` **does not automatically replace `NULL` with `'PENDING'`**. If the column is nullable, a similar statement succeeds in writing `NULL` despite having a `DEFAULT`.

This affects applications sending JSON or using ORMs: an **omitted field** and a **field sent as null** can lead to different outcomes. API contracts, mapping code, and SQL statements must be designed consistently.

### 3.4. Default Values Can Be Expressions

Beyond constants, the DBMS may support permitted functions/expressions in default declarations:

~~~sql
CREATE TABLE events (
    event_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    event_type  TEXT NOT NULL DEFAULT 'CREATED'
);
~~~

`CURRENT_TIMESTAMP` is evaluated by the DBMS according to its clock rules. In PostgreSQL, it represents the start time of the current transaction, so multiple rows inserted in the same transaction can receive the same timestamp. The `GENERATED ... AS IDENTITY` syntax is a **dedicated identity-generation mechanism**, not merely a constant default.

In PostgreSQL, a column's default expression **cannot directly reference another column of the same row**. If you need a column whose value is computed from other columns, investigate **generated columns**, query-time calculations, or other DBMS-supported features. Do not write `DEFAULT (quantity * unit_price)` assuming the DBMS will accept it.

### 3.5. Does DEFAULT Automatically Re-Run on UPDATE?

**No.** Standard default values apply when inserting a row that needs a value for the column. Updating another attribute does not cause `created_at` to change or `retry_count` to reset to 0:

~~~sql
UPDATE job_queue
SET note = 'Analyzing'
WHERE job_id = 1;
~~~

If you intentionally want to reset a column to its default, PostgreSQL supports:

~~~sql
UPDATE job_queue
SET retry_count = DEFAULT
WHERE job_id = 1;
~~~

To track the **most recent update timestamp**, include an `updated_at` attribute and update it via application logic, triggers, or DBMS-specific features. Declaring `updated_at DEFAULT CURRENT_TIMESTAMP` **only sets the initial value**, and does not auto-update on every `UPDATE`.

## 4. How Does CHECK Work?

### 4.1. CHECK Expresses a Validity Condition

`CHECK (expression)` requires the expression to hold when a row is inserted or updated. Example:

~~~sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity   INTEGER NOT NULL CHECK (quantity >= 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0)
);
~~~

`CHECK (quantity >= 0)` **does not assign** quantity 0 if the application forgets to send a quantity. It only rejects negative numbers:

~~~sql
-- Valid: quantity is non-negative.
INSERT INTO inventory (product_id, quantity, unit_price)
VALUES (101, 0, 199000.00);

-- Fails: negative quantity.
INSERT INTO inventory (product_id, quantity, unit_price)
VALUES (102, -3, 199000.00);

-- Fails: quantity missing, violates NOT NULL.
INSERT INTO inventory (product_id, unit_price)
VALUES (103, 199000.00);
~~~

Each failing statement should be run individually when testing. If run inside the same PostgreSQL transaction, after one error the transaction enters an aborted state and requires `ROLLBACK` before executing subsequent statements.

### 4.2. CHECK Does Not Only Inspect One Column

A `CHECK` constraint can verify **relationships among multiple columns of the same row**:

~~~sql
CREATE TABLE discount_rules (
    rule_id         BIGINT PRIMARY KEY,
    minimum_spend   NUMERIC(12, 2) NOT NULL CHECK (minimum_spend >= 0),
    maximum_spend   NUMERIC(12, 2) NOT NULL CHECK (maximum_spend >= 0),
    discount_rate   NUMERIC(5, 4) NOT NULL
                    CHECK (discount_rate BETWEEN 0 AND 1),
    CONSTRAINT spend_range_valid
        CHECK (maximum_spend >= minimum_spend)
);
~~~

Here, `CHECK (maximum_spend >= minimum_spend)` cannot be replaced by `DEFAULT`. A default value cannot enforce that **two distinct numbers must maintain a valid relationship**.

Checks requiring comparisons **across multiple rows** or **between two tables** (e.g., customer exists, order code is unique) belong to `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, or appropriate transactional/enforcement mechanisms. In PostgreSQL, you should not use `CHECK` with subqueries against other tables to simulate foreign keys.

### 4.3. CHECK Applies to Both INSERT and UPDATE

Suppose stock of product 101 is 0; the following statement is rejected because it produces a negative value:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101;
~~~

A `CHECK` constraint protects data when multiple write paths share the table, rather than relying solely on form inputs. However, **a row-level CHECK alone does not solve all transaction concurrency problems**. When multiple transactions modify quantities simultaneously, locking, isolation levels, and conditional updates must also be considered.

### 4.4. CHECK and Three-Valued Logic of NULL

In SQL, conditional expressions can return **TRUE**, **FALSE**, or **UNKNOWN**. Under standard `CHECK` semantics:

| CHECK Expression Result | Is the Row Accepted? |
|---|---|
| **TRUE** | Yes, if no other constraints are violated. |
| **FALSE** | No; CHECK violation. |
| **UNKNOWN** (usually from NULL) | Yes, if no other constraints are violated. |

Example:

~~~sql
CREATE TABLE samples (
    sample_id BIGINT PRIMARY KEY,
    score     INTEGER CHECK (score BETWEEN 0 AND 100)
);

-- Accepted: CHECK condition evaluates to UNKNOWN because score = NULL.
INSERT INTO samples (sample_id, score)
VALUES (1, NULL);

-- Rejected: CHECK condition evaluates to FALSE.
INSERT INTO samples (sample_id, score)
VALUES (2, -10);
~~~

If `score` **must be provided**, combine:

~~~sql
score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100)
~~~

Do not view `CHECK (score >= 0)` as an alternative syntax for `NOT NULL`. The two constraints address two distinct requirements.

## 5. DEFAULT and CHECK Working Together in a Practical Table

Let us build a `sales_orders` table. A new order defaults to status `NEW` and zero discount; all monetary amounts are non-negative, discount does not exceed subtotal; and a paid order must have a payment timestamp.

### 5.1. PostgreSQL Schema

~~~sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    subtotal NUMERIC(12, 2) NOT NULL
             CHECK (subtotal >= 0),

    discount_amount NUMERIC(12, 2) NOT NULL DEFAULT 0
                    CHECK (discount_amount >= 0),

    status VARCHAR(12) NOT NULL DEFAULT 'NEW'
           CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    paid_at TIMESTAMPTZ,

    CONSTRAINT discount_not_exceed_subtotal
        CHECK (discount_amount <= subtotal),

    CONSTRAINT paid_requires_time
        CHECK (status <> 'PAID' OR paid_at IS NOT NULL)
);
~~~

Explanation of each rule:

| Component | Role | What Happens If Violated? |
|---|---|---|
| `discount_amount DEFAULT 0` | When discount is omitted, initializes to 0. | Does not automatically reject out-of-range values. |
| `status DEFAULT 'NEW'` | When status is omitted, initializes as new order. | Does not automatically block other statuses. |
| `created_at DEFAULT CURRENT_TIMESTAMP` | Initializes record creation timestamp. | Does not ensure application-supplied timestamps are business-valid. |
| `CHECK (subtotal >= 0)` | Disallows negative subtotal. | Negative values are rejected. |
| `CHECK (discount_amount >= 0)` | Disallows negative discount. | Negative values are rejected. |
| `CHECK (discount_amount <= subtotal)` | Cross-column constraint within row. | Discount exceeding subtotal is rejected. |
| `CHECK (status IN (...))` | Restricts allowed status codes. | Other status codes are rejected. |
| `CHECK (status <> 'PAID' OR paid_at IS NOT NULL)` | Paid orders must have a payment timestamp. | `PAID` with `paid_at = NULL` is rejected. |
| `NOT NULL` on core columns | Requires values to be present. | Explicit `NULL` is rejected. |

The last timestamp constraint checks **only in one direction**: if `status = 'PAID'`, `paid_at` must exist. It does not forbid `NEW` status from having a `paid_at`. If business rules require status and timestamp to correspond **bidirectionally**, add the appropriate condition.

### 5.2. Inserting a Valid Order and Receiving DEFAULTs

~~~sql
INSERT INTO sales_orders (subtotal)
VALUES (150000.00)
RETURNING order_id, subtotal, discount_amount,
          status, created_at, paid_at;
~~~

The new row has `subtotal = 150000.00`, `discount_amount = 0`, `status = 'NEW'`, `created_at` set by the DBMS, and `paid_at = NULL`. It is accepted because all constraints are satisfied.

An application can use defaults partially while supplying other columns:

~~~sql
INSERT INTO sales_orders
    (subtotal, discount_amount, status, paid_at)
VALUES
    (200000.00, DEFAULT, 'PAID', CURRENT_TIMESTAMP)
RETURNING order_id, subtotal, discount_amount, status, paid_at;
~~~

Here `discount_amount` receives 0 from `DEFAULT`, while `status` and `paid_at` are specified by the statement. The `paid_requires_time` constraint is satisfied.

### 5.3. Rejected Scenarios

The following statements **demonstrate errors** and should be run independently:

**Invalid status — rejected by CHECK:**

~~~sql
INSERT INTO sales_orders (subtotal, status)
VALUES (150000.00, 'ARCHIVED');
~~~

The value `'ARCHIVED'` was explicitly provided. `DEFAULT 'NEW'` does not override it; `CHECK (status IN (...))` rejects it.

**Explicit NULL — rejected by NOT NULL:**

~~~sql
INSERT INTO sales_orders (subtotal, discount_amount)
VALUES (150000.00, NULL);
~~~

Despite having `DEFAULT 0`, `NULL` was passed explicitly and violates `NOT NULL`.

**Discount exceeding subtotal — rejected by multi-column CHECK:**

~~~sql
INSERT INTO sales_orders (subtotal, discount_amount)
VALUES (150000.00, 160000.00);
~~~

Discount and subtotal are individually non-negative, yet `discount_amount <= subtotal` is FALSE.

**Paid without timestamp — rejected by CHECK:**

~~~sql
INSERT INTO sales_orders (subtotal, status)
VALUES (150000.00, 'PAID');
~~~

Here `paid_at` is omitted and becomes NULL. There is no suitable DEFAULT for `paid_at`, and status `PAID` causes `paid_requires_time` to fail.

### 5.4. UPDATE Must Still Satisfy CHECK

Suppose order `order_id = 1` was just added by the first `INSERT` into a fresh table. Moving to paid status requires updating the timestamp as well:

~~~sql
UPDATE sales_orders
SET status = 'PAID',
    paid_at = CURRENT_TIMESTAMP
WHERE order_id = 1
  AND status = 'NEW';
~~~

`CHECK` evaluates **the row after the update**. The statement only writes when conditions are valid. Check the affected row count; if order 1 does not exist or its status has already changed, zero rows are updated.

To reset the discount amount to its default:

~~~sql
UPDATE sales_orders
SET discount_amount = DEFAULT
WHERE order_id = 1;
~~~

Here `DEFAULT` is invoked **explicitly**; the value 0 must still satisfy `CHECK`. By contrast, a statement updating only `status` **will not automatically reset** `discount_amount`.

## 6. Decision Diagram: When to Use DEFAULT, CHECK, or NOT NULL?

~~~mermaid
flowchart TD
    A["Have an attribute to store"] --> B{"When creating a row without sending a value,<br/>is there a valid initial value?"}
    B -->|Yes| C["Consider DEFAULT"]
    B -->|No| D["Do not force DEFAULT"]
    C --> E{"Is the data required<br/>to be present?"}
    D --> E
    E -->|Yes| F["Add NOT NULL"]
    E -->|No| G["Can allow NULL"]
    F --> H{"Are there value rules<br/>or cross-column relationships?"}
    G --> H
    H -->|Yes| I["Add appropriate CHECK"]
    H -->|No| J["No CHECK needed for that rule"]
    I --> K["Also check UNIQUE, FK,<br/>transactions, and business logic"]
    J --> K
~~~

Selection examples for common fields:

| Attribute | Does DEFAULT Make Sense? | What CHECK/NOT NULL Is Needed? | Remarks |
|---|---|---|---|
| `retry_count` | Often yes: `0` on job creation. | `NOT NULL CHECK (retry_count >= 0)`. | Zero retries is a known initial state. |
| `created_at` | Often yes: `CURRENT_TIMESTAMP`. | `NOT NULL`; may have specific time rules. | DBMS initializes creation time, but does not auto-maintain `updated_at`. |
| `order_status` | Yes if every new order genuinely starts in `NEW`. | `NOT NULL CHECK (status IN (...))`. | Do not use a default status to hide an undetermined event. |
| `discount_amount` | Can be `0` if "not entered" truly means "no discount". | `NOT NULL` and range check. | If discount is pending calculation, 0 can cause errors. |
| `unit_price` | Usually **no**: unknown price differs from zero price. | `NOT NULL CHECK (unit_price >= 0)` when price is mandatory. | Do not treat every unpriced item as free. |
| `delivered_at` | Usually no. | Nullable; combine with status condition. | When not delivered yet, there is no delivery timestamp. |
| `phone` | Usually no. | Nullable if phone is optional; validate format if supplied. | Empty string is not always synonymous with missing value. |
| `quantity` | Only if business truly defaults to buying one unit. | `NOT NULL CHECK (quantity > 0)`. | `DEFAULT 1` is wrong if the user must actively choose quantity. |
| `customer_id` | Should not invent dummy values like 0. | `NOT NULL` and `FOREIGN KEY` when customer link is mandatory. | Positive-number CHECK does not prove customer exists. |

A helpful design check is asking: **"If nobody supplies this field, does the system genuinely *know* the right value or is it just *guessing*?"** Only choose DEFAULT in the first case.

## 7. Misconceptions About DEFAULT and CHECK

### 7.1. "With DEFAULT, NULL Is Impossible"

False. `DEFAULT` only provides a value when applied. If the column allows NULL, a statement specifying `NULL` successfully stores NULL:

~~~sql
CREATE TABLE task_notes (
    id BIGINT PRIMARY KEY,
    category TEXT DEFAULT 'GENERAL'
);

INSERT INTO task_notes (id, category)
VALUES (1, NULL);
~~~

After this statement, row 1 has `category = NULL`, not `'GENERAL'`. If a category is mandatory, use `NOT NULL`. If categories must come from a list, also use `CHECK` or an appropriate lookup model.

### 7.2. "With CHECK, NOT NULL Is Unnecessary"

False in many cases. Because `CHECK` accepts UNKNOWN, `CHECK (amount >= 0)` does not reject `NULL` by itself. If `amount` must have a value, add `NOT NULL`. A `CHECK` expression can be written to directly forbid NULL, yet `NOT NULL` is the explicit declaration recognized and optimized by the DBMS with its own semantics.

### 7.3. "CHECK Automatically Fixes Bad Values into Valid Ones"

False. `CHECK` does not round, normalize, or convert `'paid'` into `'PAID'`. It evaluates the condition after relevant expressions/casts are processed by the DBMS and rejects if FALSE. If normalization before storage is needed, define processing in the application, SQL statements, generated columns, or appropriate triggers.

### 7.4. "DEFAULT Is Always a Valid Value"

Not guaranteed. A developer can still declare a default value that **conflicts** with a constraint:

~~~sql
CREATE TABLE bad_configuration (
    id BIGINT PRIMARY KEY,
    state TEXT NOT NULL DEFAULT 'UNKNOWN'
        CHECK (state IN ('NEW', 'DONE'))
);

-- Rejected when DEFAULT 'UNKNOWN' is used.
INSERT INTO bad_configuration (id)
VALUES (1);
~~~

Do not take the fact that table creation succeeded as proof that all future inserts are valid. **Values produced by DEFAULT must pass CHECK and other constraints.**

### 7.5. "DEFAULT CURRENT_TIMESTAMP Always Keeps Timestamps Updated"

Not true for `updated_at` with only DEFAULT. It is normally initialized at row insertion. You must explicitly update it on modifications or use DBMS-supported auto-update mechanisms. `created_at` and `updated_at` have **different lifecycle meanings**.

### 7.6. "Using CHECK Is Enough to Protect All Data Rules"

False. `CHECK` generally applies to conditions on **a single row**. Rules like unique emails, existing product IDs, and preventing overselling under concurrent transactions involve `UNIQUE`, `FOREIGN KEY`, transaction control, and other mechanisms.

## 8. Changing DEFAULT or CHECK When a Table Already Has Data

### 8.1. Does Changing DEFAULT Update Old Rows?

In PostgreSQL, **changing the DEFAULT expression of an existing column does not automatically rewrite values in already-stored rows**. Example:

~~~sql
CREATE TABLE example_settings (
    id BIGINT PRIMARY KEY,
    category TEXT
);

INSERT INTO example_settings (id, category)
VALUES (1, NULL);

ALTER TABLE example_settings
ALTER COLUMN category SET DEFAULT 'GENERAL';

INSERT INTO example_settings (id)
VALUES (2);

SELECT id, category
FROM example_settings
ORDER BY id;
~~~

The result shows row 1 remains `NULL`, while row 2 receives `'GENERAL'`. If old data needs updating, design an appropriate `UPDATE`/migration operation and only replace NULL with the new value when **business semantics allow**.

This describes **altering the DEFAULT of an existing column**. Behavior when **adding a brand-new column with DEFAULT** can differ by DBMS and version, so do not extrapolate from this example.

### 8.2. Adding CHECK Can Fail Due to Legacy Data

Suppose `inventory` already contains rows with `quantity < 0`; adding the constraint:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT quantity_nonnegative
CHECK (quantity >= 0);
~~~

By default in PostgreSQL, adding a CHECK validates existing rows; the operation fails if legacy data violates it. You must inspect and fix data via a trustworthy workflow before applying. Some DBMSs offer deferred constraint validation/verification mechanisms, but these should not be used to permanently tolerate invalid data.

If the table already had `CHECK (quantity >= 0)` in its definition, there is no need to re-add the same constraint; the snippet above merely illustrates a **migration scenario** on a table lacking that rule.

### 8.3. Safe Migration Process

1. **Define the desired rule:** is the new default or check valid across all ingestion cases?
2. **Measure existing data:** check for NULLs, out-of-domain values, invalid statuses, and total affected rows.
3. **Determine remediation:** backfill genuine values, convert with verification, or quarantine invalid records; do not bulk-inject dummy values just to pass CHECK.
4. **Test compatibility:** do all INSERT/UPDATE statements, APIs, and import jobs satisfy the new rule?
5. **Apply changes and monitor:** assess lock impact, runtime, application errors; prepare a rollback plan if migration fails.

## 9. DEFAULT, CHECK, and Data from APIs or ORMs

Suppose an order-receiving API accepts JSON. Three ways of sending `discount_amount` can lead to three different outcomes:

~~~json
{"subtotal": 100000}
~~~

~~~json
{"subtotal": 100000, "discount_amount": null}
~~~

~~~json
{"subtotal": 100000, "discount_amount": 0}
~~~

If the application translates accurately into `INSERT` statements:

- **Omitted field:** can omit the column in the statement, letting the DBMS apply `DEFAULT 0`.
- **Field with JSON null:** if translated into an **explicit SQL NULL**, it violates `NOT NULL`.
- **Field with 0:** explicitly stores 0; outcome matches the default value but **does not trigger DEFAULT**.

How an application/ORM translates JSON **depends on coding and configuration**. An ORM may send NULL even when the API omitted the field, bypassing the DBMS DEFAULT. Whenever relying on DEFAULT, inspect the actual generated SQL.

For partial updates (**PATCH**), "omitting a field" normally means **keep** the existing value, while "sending null" may be defined as **clearing the value**. This is an API contract designed by the system, not an automatic SQL rule.

Moreover, `DEFAULT 0` can mask **missing input signals**. In a payment system, lacking an `amount` is a critical error and should never silently become 0. Declare `NOT NULL`, `CHECK`, and **no DEFAULT** for fields that must be supplied by the caller.

## 10. Short Lab: Predict and Verify Results

Consider a standalone PostgreSQL table:

~~~sql
CREATE TABLE tickets (
    ticket_id  BIGINT PRIMARY KEY,
    priority   INTEGER NOT NULL DEFAULT 3
               CHECK (priority BETWEEN 1 AND 5),
    state      TEXT NOT NULL DEFAULT 'OPEN'
               CHECK (state IN ('OPEN', 'RESOLVED')),
    resolved_at TIMESTAMPTZ,
    CHECK (state <> 'RESOLVED' OR resolved_at IS NOT NULL)
);
~~~

Review the expected outcome table below. Failing statements should be run separately if testing in PostgreSQL.

| Statement | Outcome | Reason |
|---|---|---|
| `INSERT INTO tickets(ticket_id) VALUES (1)` | Succeeds | `priority = 3`, `state = 'OPEN'` via DEFAULT; `resolved_at = NULL` is valid. |
| `INSERT INTO tickets(ticket_id, priority) VALUES (2, DEFAULT)` | Succeeds | Requests DEFAULT, then passes CHECK. |
| `INSERT INTO tickets(ticket_id, priority) VALUES (3, 9)` | Fails | `9` is outside range 1–5. |
| `INSERT INTO tickets(ticket_id, priority) VALUES (4, NULL)` | Fails | `NOT NULL` rejects explicit NULL. |
| `INSERT INTO tickets(ticket_id, state) VALUES (5, 'ARCHIVED')` | Fails | Status not in allowed set. |
| `INSERT INTO tickets(ticket_id, state) VALUES (6, 'RESOLVED')` | Fails | Resolved status missing `resolved_at`. |
| `INSERT INTO tickets(ticket_id, state, resolved_at) VALUES (7, 'RESOLVED', CURRENT_TIMESTAMP)` | Succeeds | Has resolution timestamp and valid values. |

For ticket 1, the statement:

~~~sql
UPDATE tickets
SET priority = 4
WHERE ticket_id = 1;
~~~

accepts the change because `priority = 4` satisfies CHECK. `state` remains `OPEN` and is not reset by DEFAULT.

To transition ticket 1 to resolved:

~~~sql
UPDATE tickets
SET state = 'RESOLVED',
    resolved_at = CURRENT_TIMESTAMP
WHERE ticket_id = 1 AND state = 'OPEN';
~~~

This statement updates both related attributes to satisfy the row-level CHECK. The application still must check updated row count and handle status race conditions if multiple people edit the ticket concurrently.

## 11. Self-Check Questions

**Question 1.** A table has `status TEXT NOT NULL DEFAULT 'NEW' CHECK (status IN ('NEW','DONE'))`. What happens if `INSERT` omits status, passes `'BAD'`, or passes `NULL`?

*Answer:* omitting receives `NEW`; `'BAD'` is rejected by CHECK; NULL is rejected by `NOT NULL`. DEFAULT does not automatically fix explicitly passed values.

**Question 2.** Does `CHECK (score >= 0)` prevent `score = NULL`? Why?

*Answer:* no. Comparing `NULL >= 0` produces UNKNOWN, and CHECK accepts UNKNOWN. `NOT NULL` is needed if score is mandatory.

**Question 3.** If you want all new orders to start in status `NEW` while allowing transitions to `PAID`, do you need both DEFAULT and CHECK?

*Hint:* DEFAULT sets the initial status; CHECK restricts valid statuses; NOT NULL ensures status is not missing.

**Question 4.** Does `DEFAULT CURRENT_TIMESTAMP` on `updated_at` automatically update the timestamp when only `status` is edited?

*Answer:* no; requires explicit column updates, triggers, or dedicated mechanisms.

**Question 5.** Why should you avoid `amount NUMERIC(12,2) NOT NULL DEFAULT 0` for payment data when the amount must strictly be supplied by the sender?

*Answer:* missing values could be recorded as 0, hiding input errors. The application should supply the amount and use NOT NULL/CHECK to validate.

**Question 6.** A table has `discount_amount DEFAULT 0 CHECK (discount_amount >= 0)`, without `NOT NULL`. Can inserting `discount_amount = NULL` succeed?

*Answer:* yes, because DEFAULT does not apply when NULL is passed explicitly; the CHECK expression evaluates to UNKNOWN and is accepted.

**Question 7.** Which constraint should be used to prevent two users from sharing the same `username`? Are `DEFAULT` or `CHECK` enough?

*Answer:* `UNIQUE` is needed for the non-duplication rule, combined with `NOT NULL` and valid-value checks; DEFAULT/CHECK do not replace multi-row uniqueness checks.

**Question 8.** Why does adding `CHECK (quantity >= 0)` to a table with existing data require auditing current rows beforehand?

*Answer:* rows with negative quantity will not satisfy the new constraint; adding the constraint may fail or require a validation phase. Legacy data must be resolved per business rules first.

## 12. Key Takeaways

1. **`DEFAULT` provides an initial value**, while **`CHECK` validates correctness**; one does not replace the other.
2. **Explicit `NULL` is not automatically replaced by DEFAULT**. If a column must have a value, add **`NOT NULL`**.
3. **CHECK rejects FALSE but typically accepts UNKNOWN**; when constraining nullable columns, understand three-valued logic.
4. DEFAULT **does not re-run automatically on every UPDATE**. To use defaults during updates, request them explicitly or use dedicated mechanisms.
5. In the relational model, **DEFAULT, CHECK, PRIMARY KEY, UNIQUE, FOREIGN KEY, and transactions** address different requirements. Reliable design chooses the right combination of rules based on data semantics and business workflows.
