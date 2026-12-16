# Data Constraints in the Schema vs. Query Conditions

In SQL, **schema constraints** and **query conditions** can both be written as logical expressions, yet they solve two different problems. A schema constraint defines what is permitted to exist in a table's data and is checked by the database when data changes. A query condition determines which rows are selected or participate in a computation during a specific query execution.

Distinguishing these two concepts is essential in declarative programming. The schema describes the long-term contract of the data; the query describes the question currently being answered. Merely filtering valid rows in a `SELECT` statement does not guarantee stored data remains valid. Conversely, an integrity constraint does not replace filter conditions tailored to each report or screen.

This article covers common constraint types, how query conditions work, differences in scope and enforcement timing, their role for the query optimizer, and a workflow for designing and testing SQL schemas.

## 1. Two Kinds of Declarations, Two Different Contracts

Consider an accounts table. A business rule states that balances must never be negative. This rule must hold for every stored account record, regardless of whether the record was created via a web app, API, background job, or direct SQL command.

We can declare that rule in the schema:

~~~sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    owner_id   BIGINT NOT NULL,
    balance    DECIMAL(14, 2) NOT NULL,
    CONSTRAINT ck_accounts_nonnegative_balance
        CHECK (balance >= 0)
);
~~~

The `CHECK` constraint is part of the data contract. The database rejects write operations if a new or updated row violates the condition.

Meanwhile, the following query only selects accounts that currently have a non-negative balance:

~~~sql
SELECT account_id, owner_id, balance
FROM accounts
WHERE balance >= 0;
~~~

`WHERE` answers the question: "In this query, retrieve rows with a non-negative balance." It does not stop another `INSERT` or `UPDATE` from writing a negative balance. Without a table constraint, negative data can still exist and simply be skipped by this query.

| Criterion | Schema Constraint | Query Condition |
|---|---|---|
| Purpose | Protects data invariants | Selects, joins, or computes over data |
| Scope | Applies to write operations within constraint scope | Applies within a single query or query expression |
| Timing | Checked during `INSERT`, `UPDATE`, or related operations | Evaluated when the query executes |
| Effect on violation | Write operation can be rejected | Non-matching rows are excluded or omitted from results |
| Who is protected | All write paths into the table, per constraint state and config | The caller of the current query |
| Role for the engine | Provides durable facts about the data | Restricts the dataset for a specific calculation |

The exact same expression can appear in both places, yet its operational meaning differs. `CHECK (balance >= 0)` protects stored data; `WHERE balance >= 0` filters read results.

## 2. Common Integrity Constraints in a Schema

Constraints declare invariants that data must obey. Common categories include domain constraints, uniqueness, referential integrity, and per-row conditions.

### 2.1. NOT NULL: A Field Must Have a Value

~~~sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   VARCHAR(200) NOT NULL,
    created_at  TIMESTAMP NOT NULL
);
~~~

`NOT NULL` prevents a column from receiving `NULL`. It does not prevent empty strings or whitespace-only strings. If a name must contain non-blank content, add an appropriate rule such as a `CHECK` on normalized values; exact syntax depends on the DBMS.

`NOT NULL` is a rule on stored data. A query with `WHERE full_name IS NOT NULL` merely skips rows missing names in its output. It does not make the column mandatory nor fix existing rows.

### 2.2. CHECK: Restricting Value Domains or Intra-Row Relationships

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    price      DECIMAL(12, 2) NOT NULL
        CHECK (price >= 0),
    status     VARCHAR(20) NOT NULL
        CHECK (status IN ('DRAFT', 'ACTIVE', 'RETIRED'))
);
~~~

`CHECK` usually fits single-row conditions: non-negative prices, end dates not preceding start dates, bounded quantities, or statuses within an allowed set.

Example checking dates within the same row:

~~~sql
CHECK (end_date IS NULL OR end_date >= start_date)
~~~

`CHECK` is not a general tool for checking aggregate conditions across multiple rows or referencing other tables. Cross-row invariants usually require `UNIQUE`, foreign keys, exclusion constraints where supported by the DBMS, or suitable transaction design. Triggers and other mechanisms can handle complex cases, though concurrency and maintainability must be carefully assessed.

An important point is that in SQL, logical expressions can return `TRUE`, `FALSE`, or `UNKNOWN`. Most DBMSs accept a row when `CHECK` evaluates to `TRUE` or `UNKNOWN`, rejecting only `FALSE`. Therefore:

~~~sql
CHECK (quantity >= 0)
~~~

does not prevent `quantity` from being `NULL` if the column allows `NULL`. If the value is mandatory, combine it with `NOT NULL`.

### 2.3. PRIMARY KEY and UNIQUE: Protecting Uniqueness

~~~sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    company_id  BIGINT NOT NULL,
    employee_no VARCHAR(40) NOT NULL,
    email       VARCHAR(320),
    CONSTRAINT uq_employee_number
        UNIQUE (company_id, employee_no)
);
~~~

`PRIMARY KEY` defines the table's primary key, enforcing uniqueness and disallowing `NULL` in key columns. `UNIQUE` protects a candidate key or additional uniqueness rule. Here, employee numbers only need to be unique within a company, so a composite key `(company_id, employee_no)` is used.

Note that `UNIQUE` semantics with `NULL` vary across DBMSs and options. If email can be omitted yet must be unique when provided, determine the desired `NULL` behavior and choose suitable syntax. Some DBMSs support conditional/partial unique indexes:

~~~sql
-- PostgreSQL example: require uniqueness only when email is present
CREATE UNIQUE INDEX uq_employees_email_present
ON employees (company_id, lower(email))
WHERE email IS NOT NULL;
~~~

A partial unique index provides both an access structure and uniqueness enforcement across rows matching the predicate. It is a durable schema mechanism; a `WHERE` clause in `SELECT` offers no such protection.

### 2.4. FOREIGN KEY: Protecting Referential Integrity

~~~sql
CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    amount      DECIMAL(14, 2) NOT NULL CHECK (amount >= 0),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
);
~~~

A foreign key ensures every non-NULL `customer_id` in `orders` references a valid customer by the referenced key. If a customer is deleted or a key is modified, behavior is governed by referential actions such as `RESTRICT`, `CASCADE`, or `SET NULL` depending on the DBMS and declaration.

A `JOIN` query does not create an equivalent guarantee. `INNER JOIN` only returns rows with matching keys at query time; if an order references a non-existent customer, that order silently vanishes from the join result. That hides orphan data rather than preventing orphan data from being stored.

### 2.5. Multi-Column Constraints and Business Invariants

Many rules only make sense when evaluating multiple columns together:

~~~sql
CREATE TABLE reservations (
    reservation_id BIGINT PRIMARY KEY,
    starts_at      TIMESTAMP NOT NULL,
    ends_at        TIMESTAMP NOT NULL,
    CONSTRAINT ck_reservation_interval
        CHECK (ends_at > starts_at)
);
~~~

This rule ensures every reservation interval has an end time after its start time.

To prevent two time intervals for the same room from overlapping, a single-row `CHECK` is insufficient because it must compare across rows. Use exclusion constraints where supported by the DBMS, or an appropriate locking/transaction design. Checking via `SELECT` before `INSERT` is vulnerable to race conditions when two concurrent requests check and see no conflict simultaneously.

## 3. What Do SQL Query Conditions Do?

A query condition is an expression deciding which rows participate in a result or calculation. SQL has multiple places for conditions, each with distinct semantics.

### 3.1. WHERE Filters Rows Before Grouping

~~~sql
SELECT customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND amount >= 1000000;
~~~

`WHERE` filters input rows to the query. This condition can change depending on the screen, report, or task. For example, a revenue report needs only paid orders from the current month. That does not mean the schema should forbid storing `PENDING` orders or orders under one million.

`WHERE` can use columns, functions, parameters, and query-time conditions. It is not a global rule for all write operations.

### 3.2. HAVING Filters Groups After Aggregation

~~~sql
SELECT customer_id, SUM(amount) AS paid_total
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) >= 10000000;
~~~

`WHERE` picks orders entering the grouping step. `HAVING` picks groups whose total revenue meets the threshold. These two conditions serve two different data levels.

If business rules state no customer may have a total credit limit exceeding a threshold, `HAVING` only detects groups currently exceeding the threshold in query results. It does not prevent writing new credit entries. Cross-row aggregate invariants require an appropriate enforcement design, such as locked transactions or atomic updates, not just a read query.

### 3.3. ON Defines Row-Pairing Conditions

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';
~~~

Conditions in `ON` determine which rows are considered matches in a join. With `LEFT JOIN`, customers are retained even without paid orders; `orders` columns become `NULL`.

If the status condition is moved to `WHERE`:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

rows without matching orders are dropped because `o.status` is `NULL` and the comparison yields `UNKNOWN`. The result becomes similar to an `INNER JOIN` with respect to that condition. This is a semantic difference of condition placement, not a difference in schema constraints.

### 3.4. Query Conditions Can Depend on Parameters and Context

A query can accept parameters per user or point in time:

~~~sql
SELECT order_id, amount
FROM orders
WHERE customer_id = :customer_id
  AND created_at >= :from_time
  AND created_at < :to_time;
~~~

The selected time window changes per request. Do not turn this condition into a schema constraint, because older orders remain valid even when a user is viewing the current month's report.

Query conditions are typically transient questions over data: "what to fetch?", "what to pair with?", "which groups to keep?". Schema constraints are durable declarations: "what data is allowed to exist?".

## 4. The Same Rule Can Appear in Both Places Without Replacing Each Other

A condition can serve both as a data invariant and as a query filter. For example, inventory quantity must not be negative:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT ck_inventory_nonnegative
CHECK (quantity >= 0);
~~~

A screen showing only in-stock products can use:

~~~sql
SELECT product_id, quantity
FROM inventory
WHERE quantity > 0;
~~~

The two conditions are related yet not synonymous:

- `CHECK (quantity >= 0)` allows zero stock and forbids negative stock on write.
- `WHERE quantity > 0` fetches only products currently in stock in query results.
- `WHERE quantity >= 0` merely filters non-negative rows; it does not block writing negative rows.
- `CHECK (quantity > 0)` would be a stricter rule forbidding out-of-stock states, which may not fit business needs.

Putting the right rule in the right place avoids two common errors: using filters to hide invalid data, or turning a temporary display rule into a permanent constraint that prevents valid data from being stored.

## 5. Do Conditions in DML Protect Data?

`INSERT`, `UPDATE`, and `DELETE` statements can also contain conditions. Those conditions control one specific operation, yet do not automatically become schema constraints.

### 5.1. Conditional UPDATE

~~~sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE product_id = :product_id
  AND quantity >= :requested;
~~~

The `WHERE` condition stops the statement from updating the row if current stock is insufficient. The application can inspect the affected row count to see whether the operation succeeded.

This is a useful conditional update pattern, especially when check and mutation happen inside the same statement. However, if another write path updates `quantity` without a similar condition, data can still go negative unless the schema has `CHECK`. Therefore, combine atomic update logic with `CHECK (quantity >= 0)` to guard the invariant across all write paths.

### 5.2. SELECT Then INSERT Risks Race Conditions

A common implementation pattern:

~~~text
1. SELECT to check if account code already exists
2. If absent, INSERT the account
~~~

Two concurrent transactions can both read and observe the code does not exist. Both then execute `INSERT`. Without a `UNIQUE` constraint in the database, duplicate data can be created.

A `UNIQUE` constraint enforces uniqueness even under concurrent writers. The application can catch uniqueness violations and return an appropriate response. `UPSERT` or `ON CONFLICT` mechanisms also rely on a unique key or unique index to detect conflicts; syntax and handling details vary by DBMS.

### 5.3. DELETE Conditions Also Do Not Replace Referential Rules

~~~sql
DELETE FROM customers
WHERE customer_id = :customer_id
  AND status = 'INACTIVE';
~~~

The condition ensures only inactive customers are deleted in this operation. It does not guarantee the customer has no referencing orders. Foreign keys protect referential integrity on deletion according to declared referential actions.

## 6. Scope and Timing of Constraint Enforcement

To understand what a constraint actually protects, examine where it is checked and its enforcement status.

### 6.1. Constraints Are Checked When Data Changes

Normally, constraints are checked during write operations that can alter the relevant condition. For example, `CHECK` is evaluated on inserted or updated rows; `UNIQUE` and foreign keys inspect related table data. Violating writes are rejected and the transaction may need to roll back depending on error handling.

A `WHERE` condition in `SELECT` plays no part in write protection. It only decides which rows appear in read output.

### 6.2. Immediate and Deferred Constraints

Some DBMSs support deferring constraint checks until transaction commit (deferred), while many constraints default to checking immediately per statement (immediate). Deferability and which constraint types can be deferred depend on the DBMS.

For instance, when swapping two unique key values within a single transaction, immediate checking on each `UPDATE` can reject the intermediate state. A deferrable unique constraint allows the transaction to complete its changes and validates the final state. Consult DBMS documentation before relying on this capability.

### 6.3. Unvalidated or Disabled Constraints

During migrations or bulk loads, some DBMSs allow adding constraints without validating existing data, or temporarily disabling constraint checks. This state affects what the engine and applications can trust.

When a constraint is unvalidated, historical data may still violate it even though new writes are checked. When disabled, write paths can create invalid data. A constraint name appearing in the schema does not prove all existing rows obey it.

Deployment processes should verify enabled/validated/trusted status per DBMS, clean up legacy violations, revalidate, and rely on the constraint only after ensuring it is genuinely enforced.

## 7. How Constraints and Query Conditions Help the Optimizer

SQL is declarative. The author describes the result set and rules, while the optimizer selects the physical plan. Schema constraints and query conditions supply two different kinds of information to this process.

### 7.1. Constraints Supply Durable Truths

If a table has `PRIMARY KEY (customer_id)`, the optimizer knows each `customer_id` identifies at most one row. If `orders.customer_id` is an enforced foreign key referencing `customers.customer_id`, the engine gains knowledge about the relationship between the two tables.

Depending on the DBMS and query shape, this knowledge can help:

- Estimate join cardinality.
- Choose nested-loop, hash join, or merge join algorithms.
- Infer a join cannot multiply rows from a side guaranteed unique.
- Eliminate a join when conditions and used columns prove it cannot affect the result.
- Detect a condition is redundant or unsatisfiable.

Not every DBMS performs all of these optimizations in every scenario. The optimizer is permitted to rely only on constraints it can trust.

### 7.2. Query Predicates Bound the Current Dataset

~~~sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-01-01';
~~~

The optimizer can use a matching index, push conditions down to the data source, or reorder operations to shrink processed row counts. This predicate helps optimize the current query execution; it does not assert that every row in `orders` is paid or created after that date.

Repeating the same filter predicate across many queries does not establish a schema invariant. To guarantee valid stored state, use constraints or proper write controls.

### 7.3. Incorrect or Untrusted Constraints Can Cause Wrong Inferences

If a schema declares a unique key while real data contains duplicates because the constraint is disabled or unvalidated, applications and the engine may rely on assumptions that no longer hold. This can yield wrong results or poor optimization plans.

Thus, declaring constraints must go hand in hand with maintaining validity, auditing legacy data, and monitoring write paths. The schema is an enforceable contract, not merely documentation of intent.

## 8. Schema Constraints, Application Validation, and Triggers

These three layers can complement one another, yet their protection scopes differ.

| Mechanism | Primary Role | Limitations |
|---|---|---|
| Schema constraint | Protects invariants at storage layer | Some complex multi-row rules need other mechanisms |
| Application validation | Early checks, user-friendly messages, format validation | Can be bypassed by other processes or suffer race conditions |
| Trigger | Executes reactive logic on writes | Less visible in data flow; can create side effects and DBMS coupling |

Application validation is helpful for returning errors close to the user, yet constraints are needed as the final integrity guardrail for invariants the DBMS can express. Triggers suit certain rules reacting to data changes, though they should not replace a simple `CHECK` or `UNIQUE` when a constraint already expresses the rule cleanly.

Access rules like "users may view only orders belonging to their organization" are authorization concerns, which can use row-level security in DBMSs supporting it. `WHERE tenant_id = :tenant_id` in an ordinary query filters only that query; it does not automatically protect every other `SELECT`. This is another example of how a read predicate cannot replace a system-level security policy.

## 9. Designing Schemas and Queries for Their Proper Purpose

Use this workflow when translating a business rule into SQL:

1. **Identify durable invariants.** Ask whether the rule must hold for all stored records or only for a specific report, screen, or job.
2. **Select the right schema mechanism.** Use `NOT NULL`, `CHECK`, `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, or DBMS-specific features.
3. **Clarify scope and NULLs.** Specify whether the rule applies to all rows or a subset, which columns may be missing, and how values compare.
4. **Design query predicates separately.** Use `WHERE`, `ON`, `HAVING`, and parameterized conditions per specific question, understanding placement and semantics.
5. **Protect concurrent writes.** Use constraints, transactions, atomic updates, or suitable locks instead of plain pre-write checks.
6. **Migrate and validate existing data.** Find violating rows before adding constraints; fix data and confirm constraints are enabled and trusted.
7. **Test both writes and reads.** Test violating `INSERT`/`UPDATE`, filter queries, joins, `NULL`s, duplicates, and concurrent transactions.

The table below summarizes where to place conditions:

| Requirement | Suitable Declaration Site | Reason |
|---|---|---|
| Account IDs cannot duplicate | `PRIMARY KEY` or `UNIQUE` | Protects all write paths |
| Balance cannot be negative | `CHECK` (plus `NOT NULL` if mandatory) | Protects per-row invariant |
| Orders must reference existing customers | `FOREIGN KEY` | Protects referential relationship |
| Report includes only paid orders | `WHERE` | Read-time criterion |
| Keep only customers whose total spend exceeds threshold | `HAVING` | Condition on grouped results |
| Keep all customers even without paid orders | `LEFT JOIN` with status predicate in `ON` | Preserves unmatched left-side rows |
| Users see only their organization's data | Authorization policy such as row-level security | Protects every access path by identity |

## 10. Common Design Mistakes

- **Using WHERE to hide bad data:** the query skips violating rows, yet bad data remains stored and can corrupt other queries.
- **Confusing CHECK with filter conditions:** `CHECK` guards writes; `WHERE` bounds read results.
- **Placing conditions in the wrong place in outer joins:** moving a predicate from `ON` to `WHERE` can drop unmatched rows.
- **Forgetting three-valued logic:** `UNKNOWN` from `NULL` can behave unexpectedly in `WHERE`, `CHECK`, and conditional expressions.
- **Validating only in the application:** another client or concurrent requests can bypass checks and store invalid data.
- **Using CHECK for multi-row rules:** aggregates or non-overlapping rules usually need other mechanisms.
- **Assuming declared constraints are necessarily enforced:** migrations may leave constraints unvalidated or disabled.
- **Turning report criteria into invariants:** e.g., allowing only paid orders to be stored even though order lifecycles require `PENDING`, `FAILED`, or `CANCELLED`.
- **Overusing triggers:** hidden logic obscures side effects and update flows when a simple constraint suffices.

## 11. Principles to Remember

Schema constraints describe what must be true of stored data. Query conditions describe which rows or groups should participate in a specific computation. An expression can appear in both places, yet its effect depends on where it is declared and when it is evaluated.

Place durable invariants where the database can enforce them, use predicates to express each query's question, and understand the semantics of `WHERE`, `ON`, `HAVING`, and `NULL`. When rules span multiple rows or transactions, choose concurrency-safe enforcement mechanisms. When schemas evolve, validate existing data and verify constraint enforcement status.

**The schema states what data is allowed to exist; the query states what data needs to be examined in this computation.** Keeping these two roles distinct keeps data trustworthy and enables the engine to optimize within the semantic boundaries declared by the author.
