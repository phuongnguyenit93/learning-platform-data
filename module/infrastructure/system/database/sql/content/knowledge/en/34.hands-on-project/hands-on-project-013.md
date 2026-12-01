# Documenting Assumptions, Statements, Expected Results, and Limitations When Working with SQL

A SQL query may run correctly on the author's machine yet fail when moved to another environment. The cause may be different data, a different DBMS version, a different timezone, different parameters, different access permissions, or an undocumented business assumption. Even when a query runs successfully, readers can still misinterpret the result if they do not know the currency unit, status filtering rules, NULL rules, row ordering, and data limitations.

**Good SQL documentation must help others understand why the statement exists, what conditions make it valid, how to rerun it, and what result is considered correct.** The documentation should clearly state assumptions, input schema and data, dialect/version, parameters, execution order, transactions, output contract, expected results, possible errors, and known limitations.

This lesson belongs to **Database SQL → Hands-On Practice → Documenting Assumptions, Statements, Expected Results, and Limitations**. It presents a method for writing verifiable documentation, how to distinguish facts from assumptions, how to record statements and expected results, how to manage changes, and a complete hands-on example.

## 1. Why Document SQL?

SQL rarely exists in isolation. It depends on schema, data, permissions, transactions, DBMS version, and business rules. A statement such as:

~~~sql
SELECT customer_id, SUM(amount)
FROM orders
GROUP BY customer_id;
~~~

does not provide enough information for others to know:
- Does it include only confirmed orders, or also draft and cancelled orders?
- Is `amount` the total before or after discounts?
- Is money stored in VND, USD, or the smallest currency unit?
- Are refunded orders included?
- Is the time range filtered by UTC or local time?
- Should customers without orders appear with a total of 0?
- Is result ordering required?
- Can it run on PostgreSQL, MySQL, or SQL Server?
- What role and permissions does the executor need?
- What result confirms the statement is working properly?

If the answers live only in the author's memory, the query can easily be misused when the author leaves the project or when business rules change.

Documentation supports:

- **Reproducibility:** others can rerun the same statement under the same conditions.
- **Verification:** expected results and invariants help detect incorrect outputs.
- **Maintenance:** reveals which tables/columns and business decisions the query depends on.
- **Review:** reviewers can evaluate impact, risks, and limitations.
- **Operations:** on-call engineers know how to run, monitor, stop, and troubleshoot failures.
- **Audit:** enables tracing SQL versions, schemas, parameters, and execution evidence.
- **Handover:** knowledge does not depend on a single individual.

Documentation does not need to record everything obvious about SQL. It needs to record what a reader cannot safely infer from the statement alone.

## 2. What Questions Should SQL Documentation Answer?

A SQL specification can be organized into the following groups:

| Group | Questions to answer |
| --- | --- |
| Purpose | Which business need does the query address? |
| Scope | Which types of data are included and excluded? |
| Assumptions | What conditions must hold for the result to be meaningful? |
| Data sources | Which tables, views, and functions are read/written? |
| Environment | DBMS, version, schema, timezone, collation? |
| Parameters | Name, type, unit, valid values, and default? |
| Statements | Exact SQL and execution order? |
| Transaction | Requires the same connection, how are commit/rollback handled? |
| Output | Column names, types, NULLs, units, and ordering? |
| Expected results | Which fixture and what exact output? |
| Checks | Which invariants, row counts, and reconciliations must hold? |
| Errors | Expected errors and how to handle them? |
| Limitations | Scale, depth, timing, permissions, and dialect? |
| Operations | How to run, monitor, stop, and recover? |
| History | Who changed what, from which version, and why? |

Not every query needs a document of the same length. A small SELECT might only need purpose, parameters, output, and an example. A migration, financial report, or data-writing job needs far more detail.

## 3. Distinguishing Assumptions, Facts, and Decisions

This is the core part. Documentation easily misleads readers if assumptions are written as if they were verified facts.

### 3.1. Confirmed Facts

Examples:
- Table `orders` has primary key `id`.
- `orders.customer_id` references `customers.id`.
- `amount` has type `NUMERIC(14,2)`.
- The query was run on PostgreSQL 16 in the staging environment.

Facts should have a verification source: schema migration, catalog, deployment configuration, API contract, or business owner.

### 3.2. Assumptions Requiring Confirmation

Examples:
- Every `CONFIRMED` order must have at least one order line.
- `CANCELLED` orders are excluded from revenue.
- All `amount` values in the report use the same currency.
- Timestamps are stored in UTC.
- Historical data has been fully backfilled before running the report.

If there is no proof yet, state clearly that it is an assumption and note the consequence if the assumption is wrong.

### 3.3. Business Decisions

Examples:
- Revenue is recognized at the time an order transitions to `CONFIRMED`.
- Refund transactions are subtracted from the paid amount.
- Cancelled orders do not appear in the revenue report.
- The report uses UTC dates rather than the user's local date.

Business decisions should point to a spec/ticket document or approver. SQL only implements that decision; the SQL statement itself is not the authoritative source defining business rules.

### 3.4. Assumption Register Table

| ID | Description | Type | Source/Status | Impact if Wrong |
| --- | --- | --- | --- | --- |
| A-01 | Count only `CONFIRMED` orders | Business decision | Spec REV-12 | Incorrect revenue |
| A-02 | `amount` uses the same currency | Assumption | Pending confirmation | Cannot sum across currencies |
| A-03 | `created_at` is stored in UTC | Confirmed fact | Schema/config | Shifted report dates |
| A-04 | `CONFIRMED` orders have at least one line | Assumption | Unconfirmed | Orders without lines are excluded |

Do not mark something as "confirmed" if it was only inferred from a few sample rows.

## 4. Defining Query Scope and Purpose

The purpose should describe verifiable behavior, not merely state a technical label.

Weak description:

> Customer revenue query.

Clearer description:

> Returns the total value of orders with status `CONFIRMED` per customer within the input time range. Customers without matching orders still appear with a total of 0. Each customer has exactly one row. Values are in VND, scale 2 decimal places.

A good description should state:
- Who consumes the result.
- The business question being answered.
- Data scope.
- Inclusion/exclusion rules.
- Aggregation grain: one row per customer, order, day, or product.
- The point in time at which data is captured.
- Whether the query is read-only or writes data.

### 4.1. Explicitly Stating Out of Scope

Examples:
- Does not convert foreign currencies.
- Does not include cancelled orders.
- Does not include tax if tax is stored separately.
- Does not include archived data.
- Does not guarantee the latest data if read from a replica with lag.

Stating what is out of scope prevents consumers from interpreting results beyond their true meaning.

## 5. Recording Environment and Dialect

SQL is a language with many dialects. Documentation should explicitly record where a statement is supported and any relevant differences.

Information to record:
- DBMS: PostgreSQL, MySQL, SQL Server, Oracle, SQLite...
- Specific version or supported version range.
- Driver/ORM and version if run through an application.
- Schema/database/catalog.
- Encoding and collation when processing strings.
- Session timezone and business timezone.
- Isolation level/autocommit when transactions are involved.
- Required role/permissions.
- Enabled extensions, functions, or features.
- Settings affecting recursion, timeout, or query planner.

Example:

| Attribute | Example Value |
| --- | --- |
| DBMS | PostgreSQL |
| Version | 16.x |
| Schema | public |
| Client | psql / psycopg 3 |
| Session timezone | UTC |
| Encoding | UTF-8 |
| Isolation | READ COMMITTED |
| Transaction mode | Autocommit for standalone SELECT |
| Role | report_reader |
| Extension | None required |

This is illustrative information, not a default configuration for every project.

### 5.1. Never Include Secrets

Do not put into documentation:
- Passwords.
- Access tokens.
- Connection strings containing credentials.
- Private keys.
- Unnecessary personal data.
- Sensitive production values.

You may record environment variable names like `DATABASE_URL`, secret names in a secret manager, or role names; never record secret values.

## 6. Describing Schema and Data Sources

Readers need to know which objects a query depends on and the relationships between them.

A description table:

| Table | Columns Used | Role | Keys/Relationships |
| --- | --- | --- | --- |
| customers | id, name | Customer | PK id |
| orders | id, customer_id, status, created_at | Order header | PK id, FK customer_id |
| order_lines | order_id, quantity, unit_price | Order line | FK order_id |

You should state:
- PK/FK and cardinality.
- Unique constraints.
- Nullable columns.
- Important data types.
- Soft-delete conventions.
- Status enum/domain.
- Currency and units.
- Partitioning/retention if applicable.
- Which views or derived tables are used.

You do not necessarily need to copy the entire DDL if the schema is large. You can point to a migration/version or versioned schema document, provided you indicate the relevant parts.

### 6.1. Explicitly Stating Cardinality

Examples:
- One customer has 0-n orders.
- One order has 1-n order_lines.
- One order has 0-n payments.
- Each payment belongs to exactly one order.

Cardinality determines whether a JOIN can multiply rows. This is one of the most important assumptions when writing aggregate queries.

## 7. Documenting Parameters

Each parameter should have a name, type, unit, valid domain, default, and NULL handling behavior.

| Parameter | Type | Meaning | Valid Values | Default |
| --- | --- | --- | --- | --- |
| start_at | timestamp | Start of time range | Required | None |
| end_at | timestamp | End of time range | Greater than start_at | None |
| status | varchar | Order status | CONFIRMED | CONFIRMED |
| customer_id | bigint | Filter one customer | Positive integer or NULL | NULL = all |

Clarify whether time ranges are inclusive/exclusive. A common convention is a half-open interval:

~~~sql
WHERE created_at >= :start_at
  AND created_at < :end_at
~~~

If `start_at` is the start of a day and `end_at` is the start of the next day, this avoids having to guess end-of-day timestamp precision.

### 7.1. Bind Parameters, Never Concatenate Strings

Use parameter binding:

~~~sql
SELECT id, status
FROM orders
WHERE customer_id = :customer_id;
~~~

The exact placeholder syntax depends on the driver. Never concatenate user input directly into SQL. Parameter binding is typically for **values**; table names, column names, and `ORDER BY` directions are identifiers/syntax and must be whitelisted or mapped from allowed options.

### 7.2. Separating Test Values from Production Values

Documentation may record:
- Sample values used in tests.
- Example execution commands with placeholders.
- That production values are supplied from runtime configuration.

Do not copy PII or production payment data into documentation examples.

## 8. Recording Exact Statements and Execution Order

Do not just write "run the report query." Include the verbatim SQL or reference a versioned/hashed SQL file.

For multi-statement workflows, document the order and dependencies:

1. Validate parameters.
2. Start a transaction if needed.
3. Read/lock data.
4. Run update or aggregation statements.
5. Verify row counts and invariants.
6. Commit or rollback.
7. Record results and release the connection.

Example documentation for a SELECT statement:

~~~sql
SELECT
    c.id AS customer_id,
    c.name AS customer_name,
    COUNT(o.id) AS confirmed_order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.id
 AND o.status = 'CONFIRMED'
GROUP BY c.id, c.name
ORDER BY c.id;
~~~

Explain clearly why the status predicate is placed in `ON`: `LEFT JOIN` still preserves customers with no `CONFIRMED` orders. Moving that predicate down to `WHERE` would filter out customers without matching orders and change the semantics.

### 8.1. Multi-Step SQL

If multiple statements depend on one another, the documentation must state clearly:
- Whether they run on the same connection/session.
- Whether there is an explicit transaction.
- Whether autocommit is enabled or disabled.
- Which statement must run first.
- Which statements are safe to retry.
- Commit conditions.
- On failure, which parts are rolled back.
- Whether there are side effects outside the DB.

### 8.2. Dynamic SQL

If statements are generated dynamically, document:
- Which parts of the SQL vary.
- Which identifiers are allowed.
- How identifiers are whitelisted/escaped.
- How values are bound.
- An example of rendered SQL.
- All possible query shapes that can be generated.
- How query fingerprints are logged without exposing sensitive data.

Do not merely show template code and assume readers know what the final SQL looks like.

## 9. Expected Results Must Be Specific

Expected results should specify:
- Row count.
- Column names and types.
- Sample rows, or all rows for small fixtures.
- Ordering if part of the contract.
- NULL/default behavior.
- Units and rounding.
- Related invariants.
- Error outcomes for invalid inputs.

Weak description:

> The query returns the correct revenue.

Verifiable description:

> With the fixture in Section 10, the query returns exactly 3 rows in ascending `customer_id` order. An has `125.00`, Binh has `120.00`, and Chi has `0.00`. The `revenue` column has type `NUMERIC` and is NOT NULL. `CONFIRMED` orders are counted; `CANCELLED` and `DRAFT` are excluded.

### 9.1. Do Not Invent Artificial Ordering

If a query has no `ORDER BY`, do not write the expected result as an ordered list with mandatory sequence. You can write "3 rows, compare by `customer_id`" or add `ORDER BY` to the query if ordering is a requirement.

### 9.2. Expected Result vs. Expected Error

For invalid input, the expected outcome may be:
- Validation error in the application before sending SQL.
- Constraint violation from the DBMS.
- 0 rows updated.
- Timeout according to threshold.
- Permission denied.

Clearly state which errors are considered normal and which layer is responsible for handling them. Never swallow an error and describe it as a successful outcome.

## 10. End-to-End Example: Customer Total Revenue Report

We use PostgreSQL as the illustrative dialect. This is a small schema with a fixed fixture and concrete output so others can rerun it.

### 10.1. Purpose

Return the total value of `CONFIRMED` orders per customer. Customers without `CONFIRMED` orders still appear with a total of 0. Each customer has exactly one row. Monetary amounts use a sample unit with two decimal places.

### 10.2. Assumptions and Decisions

| ID | Description | Type |
| --- | --- | --- |
| A-01 | Include only orders with status `CONFIRMED` | Example decision |
| A-02 | `DRAFT` and `CANCELLED` are excluded | Example decision |
| A-03 | Each order is calculated as the sum of `quantity * unit_price` across its lines | Model assumption |
| A-04 | All prices in the fixture share the same currency | Example assumption |
| A-05 | `CONFIRMED` orders must have at least one order line | Assumption requiring confirmation in a real system |
| A-06 | Tax, shipping, and discounts are not applied in this example | Example limitation |

### 10.3. Schema and Fixture

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0)
);

INSERT INTO customers (id, name) VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi');

INSERT INTO orders (id, customer_id, status, created_at) VALUES
    (101, 1, 'CONFIRMED', '2026-01-05 10:00:00+00'),
    (102, 1, 'CANCELLED', '2026-01-10 10:00:00+00'),
    (103, 2, 'CONFIRMED', '2026-01-12 10:00:00+00'),
    (104, 3, 'DRAFT',     '2026-02-01 10:00:00+00');

INSERT INTO order_lines (id, order_id, quantity, unit_price) VALUES
    (1001, 101, 2, 50.00),
    (1002, 101, 1, 25.00),
    (1003, 102, 1, 80.00),
    (1004, 103, 3, 40.00),
    (1005, 104, 2, 30.00);
~~~

### 10.4. Manual Expected Calculation

- Order 101 for An: `2 * 50.00 + 1 * 25.00 = 125.00`.
- Order 102 is `CANCELLED`: excluded.
- Order 103 for Binh: `3 * 40.00 = 120.00`.
- Order 104 for Chi is `DRAFT`: excluded.
- Chi must still appear because the report retains all customers, with total 0.

Expected:

| customer_id | customer_name | revenue |
| ---: | --- | ---: |
| 1 | An | 125.00 |
| 2 | Binh | 120.00 |
| 3 | Chi | 0.00 |

Expected row count: 3. Expected total revenue: `245.00`.

### 10.5. SQL Query

~~~sql
WITH order_totals AS (
    SELECT
        o.id AS order_id,
        o.customer_id,
        SUM(ol.quantity * ol.unit_price) AS order_total
    FROM orders AS o
    JOIN order_lines AS ol
      ON ol.order_id = o.id
    WHERE o.status = 'CONFIRMED'
    GROUP BY o.id, o.customer_id
)
SELECT
    c.id AS customer_id,
    c.name AS customer_name,
    COALESCE(SUM(ot.order_total), 0)::NUMERIC(14,2) AS revenue
FROM customers AS c
LEFT JOIN order_totals AS ot
  ON ot.customer_id = c.id
GROUP BY c.id, c.name
ORDER BY c.id;
~~~

### 10.6. Why Write It in Two Layers?

The `order_totals` CTE computes each order's total first. The outer `SELECT` sums orders per customer. `LEFT JOIN` retains customers without matching orders.

This approach clarifies the grain of each step:
- `order_totals`: one row per `CONFIRMED` order with at least one order line.
- Final `SELECT`: one row per customer.

If you directly join multiple unrelated 1-n tables (for example `order_lines` and `payments`) and sum order lines, an order with multiple payments can duplicate line rows. Separating aggregation by grain prevents that bug.

### 10.7. Additional Verification Checks

Row count check:

~~~sql
SELECT COUNT(*) AS result_rows
FROM customers;
~~~

Because the main query must return one row per customer, the expected row count equals the number of customers in the fixture: 3.

Total check:

~~~sql
WITH result AS (
    WITH order_totals AS (
        SELECT
            o.id AS order_id,
            o.customer_id,
            SUM(ol.quantity * ol.unit_price) AS order_total
        FROM orders o
        JOIN order_lines ol ON ol.order_id = o.id
        WHERE o.status = 'CONFIRMED'
        GROUP BY o.id, o.customer_id
    )
    SELECT
        c.id,
        COALESCE(SUM(ot.order_total), 0) AS revenue
    FROM customers c
    LEFT JOIN order_totals ot ON ot.customer_id = c.id
    GROUP BY c.id
)
SELECT SUM(revenue) AS total_revenue
FROM result;
~~~

Expected `total_revenue = 245.00`. This is a secondary assertion and does not replace per-customer comparison because a matching grand total can still mask misallocation across customers.

### 10.8. Output Contract

| Column | Expected Type | NULL? | Meaning |
| --- | --- | --- | --- |
| customer_id | BIGINT | No | Customer key |
| customer_name | VARCHAR(100) | No | Display name |
| revenue | NUMERIC(14,2) | No | Sum of CONFIRMED orders |

Output ordering: `customer_id` ascending. Currency: assumes a single currency in the fixture; a real system must have explicit currency rules.

## 11. Explicitly Stating Statement Limitations

Limitations are not merely technical limits. They can be business, data, or operational boundaries.

Common categories:

### 11.1. Business Limitations

- Counts only a specific set of statuses.
- Does not handle multi-currency.
- Does not include taxes/fees/vouchers.
- Does not include archived data.
- Does not support refunds or chargebacks.
- Does not support orders modified retroactively.

### 11.2. Data Limitations

- Assumes foreign keys are enforced.
- Assumes legacy data has been backfilled.
- Assumes no orphan records.
- Assumes every `CONFIRMED` order has order lines.
- Assumes `quantity` and `unit_price` are valid.

### 11.3. Technical Limitations

- Runs only on PostgreSQL 16+.
- Requires `SELECT` permissions on source tables.
- Requires indexes on join keys and filter columns.
- Does not support dynamic schema names.
- Cannot run inside a read-only transaction if the query performs writes.
- Subject to timeout or row limits.
- May not be suitable on a replica with lag if real-time data is required.

### 11.4. Performance Limitations

Record the measured dataset, environment, latency, concurrency, and acceptance threshold. Example:
- Dataset: 5 million `orders`, 20 million `order_lines`.
- Environment: staging sized equivalently to production.
- p95: target under 500 ms.
- Query timeout: 3 seconds.
- Expected indexes: `orders(status, customer_id)`, `order_lines(order_id)`.

This is only an example. Do not assert that an index is mandatory without inspecting the query plan on a real workload.

### 11.5. Result Limitations

- Without `ORDER BY`, ordering is not guaranteed.
- `SUM` can return `NULL` when there are no input rows; `COALESCE` is needed if the contract requires `0`.
- `LEFT JOIN` and predicate placement in `ON` vs. `WHERE` affect retention of unmatched rows.
- Decimal rounding must follow a documented rule.
- Replicas may return stale data.
- Pagination may skip or duplicate rows if the sort key is unstable while data changes.

State limitations in verifiable terms, avoiding vague phrases like "the query may be slow when data is large."

## 12. Documenting Expected Errors and Failure Behavior

Operational documentation needs to explain how a statement can fail.

Example:

| Scenario | Expected Behavior | Handling |
| --- | --- | --- |
| `start_at >= end_at` | Validation error | Do not send SQL |
| Missing `SELECT` permission | Permission error | Grant the proper role through standard process |
| Timeout | Query cancelled per policy | Log and investigate query plan |
| Mismatched schema version | Migration/version check fails | Do not run query |
| Connection lost | Outcome may be unknown for writes | Reconcile using operation ID |
| Constraint violation | Statement/transaction fails per DBMS | Rollback and report error |

For pure `SELECT` queries, losing a connection usually just prevents the client from receiving results; for write statements, losing a connection during `COMMIT` can leave an indeterminate outcome. Blindly retrying a non-idempotent write operation is discouraged.

### 12.1. SQLSTATE/Error Codes

If operations rely on error codes, document the DBMS and specific code groups. Do not assume the same error shares the same code across PostgreSQL, MySQL, SQL Server, and Oracle. Application docs should describe how the adapter maps DBMS errors into business error categories.

### 12.2. Partial Failure

If a workflow has multiple SQL statements, record:
- Which statements already ran.
- Whether a transaction covers all of them.
- Whether rollback is possible.
- Whether external side effects outside the database occurred.
- How to inspect state after losing a connection.
- Whether an idempotency key or operation ID exists.

## 13. Documenting Transactions and Connection Ownership

For multi-statement workflows, explicitly document connection affinity:

~~~text
Checkout connection C1
BEGIN
Statement A on C1
Statement B on C1
Check invariants on C1
COMMIT or ROLLBACK on C1
Release C1
~~~

Do not open `BEGIN` on connection A and execute `UPDATE` on connection B. With a connection pool, check out a single client and use it for every statement in the transaction.

Transaction documentation should state:
- Initial autocommit mode.
- Isolation level.
- Expected transaction duration.
- Locks acquired.
- Lock acquisition order.
- Commit condition.
- Rollback condition.
- Retryable errors.
- Idempotency strategy.
- Cleanup and connection discard if rollback fails.

If there is only a standalone `SELECT`, an explicit transaction is unnecessary unless a consistent snapshot across multiple statements is required.

## 14. Documenting Security and Permissions

A statement may be functionally correct yet run with an overly broad role or accept unsafe input.

Document:
- Minimum required role.
- `SELECT`/`INSERT`/`UPDATE`/`DELETE` on which objects.
- Whether `SECURITY DEFINER` or elevated privileges are used.
- Parameter binding.
- Identifier whitelisting in dynamic SQL.
- Tenant/data isolation.
- Row-level security policies if any.
- Sensitive data in outputs.
- Logging/redaction rules.

Never put credentials in documentation. Run examples should use placeholders and a secret manager.

## 15. Documenting Performance and Observability

You do not need to store full execution plans for every query, but critical queries should include enough details to detect when workload characteristics change.

You can document:
- Query ID or business name.
- Large tables and key indexes.
- Cardinality estimates.
- Latency baseline and p95/p99.
- Rows read/written.
- Lock waits/timeouts.
- Query plan link or versioned artifact.
- Benchmark date and DBMS version.
- Dataset scale.
- Conditions for rerunning the benchmark.

PostgreSQL example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    customer_id,
    SUM(amount)
FROM orders
WHERE created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
GROUP BY customer_id;
~~~

`EXPLAIN ANALYZE` executes the query. Run it in an appropriate environment; never run a statement with side effects just to obtain a plan without understanding the consequences.

Avoid asserting that a specific plan text will remain fixed forever. The optimizer can legitimately change plans based on statistics, versions, configuration, and data distribution. Documentation should capture performance targets and meaningful guardrails.

## 16. Reproducing Results in Another Environment

To let someone else rerun the query, documentation should provide sufficient preconditions:

1. DBMS and version.
2. Schema/migration version.
3. Fixture or approved test data source.
4. Role/permissions.
5. Session timezone/collation/isolation.
6. Parameters and parameter types.
7. Verbatim SQL.
8. Execution order.
9. Expected result.
10. Cleanup procedure and success criteria.

Do not promise byte-for-byte reproducibility across every DBMS if semantics differ. Define one canonical dialect and document adapters/fallbacks for other dialects.

### 16.1. Repeatable Fixtures

Fixtures should:
- Have deterministic IDs.
- Include cleanup.
- Never touch real data.
- Be repeatable or have a clear reset step.
- Not depend on test execution order.
- Not depend on specific sequence values.
- Clearly state the fixture version.

For large datasets, document how the anonymized snapshot was taken, its checksum, and creation timestamp.

### 16.2. Result Snapshots

A snapshot may be CSV/JSON or an expected table. Record:
- Query version.
- Schema version.
- DBMS/version.
- Parameter set.
- Decimal/timezone normalization.
- Whether sorting is applied.
- How sensitive data is stripped.
- Baseline reviewer.

A snapshot does not replace a spec; it is evidence for a defined set of inputs.

## 17. Managing Documentation Versions and Changes

SQL and documentation must change together whenever semantics change.

A record should contain:
- Stable Query ID.
- Owner/team.
- Version or commit SHA.
- Supported schema/migration version.
- Updated date.
- Reviewer.
- Link to spec/ticket.
- Change log.
- Status: draft, approved, deprecated.

Example change log:

| Version | Change | Reason | Impact | Reviewer |
| --- | --- | --- | --- | --- |
| 1.0 | Create per-customer report | Initial requirement | Reporting API | Data Team |
| 1.1 | Exclude `CANCELLED` orders | Fix revenue rule | Output changes | Business Owner |
| 1.2 | Add `currency` | Multi-currency support | Output contract changed | Finance |

Do not just write "updated SQL." Record what changed and how the results changed.

### 17.1. When a Query Is Deprecated

Record:
- End-of-use date.
- Replacement consumer.
- Last supported version.
- Which objects can be dropped.
- Conditions confirming no callers remain.
- How to roll back if an old consumer reappears.

## 18. Reusable SQL Documentation Template

Below is a copyable template for each important query. Omit sections that do not apply, but keep contract, assumptions, SQL, and expected results.

~~~markdown
# [Query ID] — [Query Name]

## 1. Metadata
- Owner:
- Status:
- Version / commit:
- DBMS and version:
- Schema/migration version:
- Last reviewed:
- Related spec/ticket:

## 2. Purpose
- Consumer:
- Business question:
- Grain: one row per ...
- In scope:
- Out of scope:

## 3. Assumptions and Decisions
| ID | Description | Type | Source/status | Impact |
| --- | --- | --- | --- | --- |

## 4. Data Sources
| Object | Columns | Role | PK/FK/cardinality |
| --- | --- | --- | --- |

## 5. Environment
- DBMS/version:
- Driver/ORM:
- Timezone:
- Collation/encoding:
- Isolation/autocommit:
- Role/permissions:
- Extensions/config:

## 6. Parameters
| Name | SQL type | Required | Unit/domain | Default |
| --- | --- | --- | --- | --- |

## 7. Statement
~~~sql
-- Verbatim SQL here
~~~

- Execution order:
- Connection/transaction:
- Bind parameters:
- Retry/rollback:

## 8. Output Contract
| Column | Type | Nullable | Meaning/unit |
| --- | --- | --- | --- |

- Row grain:
- Ordering:
- Precision/rounding:
- Timezone:
- NULL behavior:

## 9. Fixture and How to Run
- Schema/migration:
- Seed data:
- Run command:
- Cleanup:

## 10. Expected Result
- Expected row count:
- Expected rows:
- Invariants:
- Expected errors:

## 11. Limitations and Risks
- Business limits:
- Data assumptions:
- DBMS/version limits:
- Performance budget:
- Permissions/security:
- Consistency/replica lag:

## 12. Operations and Debugging
- Query ID/fingerprint:
- Logs/metrics:
- Timeout:
- Recovery/reconciliation:

## 13. Change Log
| Version | Change | Reason | Impact | Reviewer |
| --- | --- | --- | --- | --- |
~~~

## 19. Documentation Example for a Write Statement

For write statements, the expected result is not just a result set. You must describe before/after data states and transaction behavior.

Example updating order status:

~~~sql
UPDATE orders
SET status = 'CONFIRMED'
WHERE id = :order_id
  AND status = 'DRAFT';
~~~

Documentation must state:
- `order_id` is `BIGINT` and required.
- Only `DRAFT` orders can transition to `CONFIRMED`.
- Expected `affected rows = 1` on successful transition.
- `Affected rows = 0` if the order does not exist or its status is no longer `DRAFT`.
- Other statuses are not automatically transitioned.
- Whether any triggers/audits execute.
- Whether a shared transaction with history logging is required.
- Whether retries are safe.

Expected:
| Before Status | Affected Rows | After Status |
| --- | ---: | --- |
| DRAFT | 1 | CONFIRMED |
| CONFIRMED | 0 | CONFIRMED |
| CANCELLED | 0 | CANCELLED |
| Non-existent ID | 0 | No row |

If writing history is mandatory, both statements must be in the same transaction:

~~~sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE id = :order_id
  AND status = 'DRAFT';

-- Application checks affected rows = 1.
-- If not: ROLLBACK.

INSERT INTO order_history(order_id, action)
VALUES (:order_id, 'CONFIRMED');

COMMIT;
~~~

SQL comments do not automatically check row counts. The application must read the `UPDATE` result and decide whether to `COMMIT` or `ROLLBACK` on the same connection.

## 20. Documentation Example for a Migration

A migration requires additional details compared to a `SELECT`:
- Before/after schema versions.
- Exact DDL.
- Whether an implicit commit occurs per the DBMS.
- Expected locks and downtime.
- Data backfill.
- Batch size and resume marker.
- Re-runnability.
- Count/checksum verification.
- Old/new application compatibility.
- Rollback or forward-fix plan.
- Backup/recovery.
- Conditions for contracting/dropping old columns.

Example adding a new column:

~~~sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
~~~

Documentation should not just say "add display_name." It must specify:
- Where legacy values are backfilled from.
- Whether `NULL` is allowed during the initial phase.
- Which application begins writing to the new column.
- When the column is set to `NOT NULL`.
- Whether an index is needed, and whether it is created online/concurrently.
- Which consumers still read the old column.
- Conditions for dropping the old column.

## 21. Common Documentation Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Writing only the SQL | Unknown purpose and rules | Document purpose, scope, and grain |
| Omitting DBMS/version | Others run the wrong dialect | Document the environment |
| Unsourced assumptions | Results are misinterpreted | Tag assumption type and status |
| Missing parameter type/unit | Wrong binding or shifted time/currency | Add a parameter contract table |
| Expected says only "correct" | Cannot assert | Document row count, rows, invariants |
| Expected uses the same query logic | Both sides share the same bug | Calculate independently on a fixture |
| Omitting `ORDER BY` | Tests depend on arbitrary order | Specify ordering or compare by key |
| Omitting grain | Unnoticed JOIN row multiplication | Clarify one row per which entity |
| Ignoring `NULL` | Differences in `COUNT`/`SUM`/`LEFT JOIN` | Document NULL/default semantics |
| Omitting currency/timezone | Wrong totals or dates | Specify units and timezone |
| Testing only empty schemas | Misses backfill issues | Test with legacy data |
| Omitting transactions | Partial writes | Specify connection, commit/rollback |
| Omitting limitations | Misused at wrong scale/DBMS | State data/performance/version boundaries |
| Not updating docs | SQL and docs drift apart | Review them together |
| Putting credentials in examples | Secret exposure | Use placeholders/secret manager |
| No owner | Unclear who confirms behavior | Assign owner and reviewer |
| Unreviewed snapshots | Regressions get approved | Review diffs and reasons |
| Recording only a single run | Not reproducible | Include fixture, version, parameters, environment |

## 22. Review Checklist for SQL Documentation

### Purpose and Assumptions
- [ ] Query name and purpose are clear.
- [ ] Consumer and grain are defined.
- [ ] In-scope/out-of-scope items are documented.
- [ ] Facts, assumptions, and decisions are distinguished.
- [ ] Verification sources for business rules are cited.

### Environment and Inputs
- [ ] DBMS/version is documented.
- [ ] Schema/migration version is documented.
- [ ] Relevant driver/ORM and session settings are documented.
- [ ] Timezone/collation/encoding are documented when impactful.
- [ ] Minimum required role/permissions are stated.
- [ ] Parameters include type, unit, domain, and default.

### SQL and Transactions
- [ ] Verbatim SQL or versioned file is referenced.
- [ ] Statement order is documented.
- [ ] Dynamic SQL has whitelist rules.
- [ ] Transaction owner/connection is stated.
- [ ] Commit/rollback and retry behavior are described.
- [ ] External side effects outside the database are identified.

### Results and Limitations
- [ ] Output column names, types, nullability, and units are clear.
- [ ] Row grain and cardinality are clear.
- [ ] `ORDER BY`/tie-breakers are documented if needed.
- [ ] Expected results are concrete.
- [ ] Invariants and expected errors are clear.
- [ ] Data, business, version, and performance limitations are documented.
- [ ] Rerun and cleanup steps are described.

### Governance
- [ ] Owner, reviewer, and version are present.
- [ ] Change log explains changes.
- [ ] No secrets or unnecessary PII are included.
- [ ] Execution evidence is stored securely.
- [ ] Documentation is updated alongside SQL/schema changes.

## 23. Conclusion

Long-lived SQL documentation must clarify four parts:

1. **Assumptions and scope:** which data is counted, which business rules apply, and which conditions must hold.
2. **Statements and environment:** DBMS/version, schema, parameters, permissions, statement order, and transactions.
3. **Expected results:** output contract, row count, sample values, invariants, and error behavior.
4. **Limitations:** dialect, data, performance, consistency, permissions, and unsupported cases.

Write documentation specific enough that a teammate can prepare the right environment, execute the exact statement, verify the output, and recognize when results fall outside the committed scope. Whenever SQL, schema, or business rules change, update the documentation in the same change and record the version/reviewer. Documentation then becomes part of a verifiable engineering contract rather than explanatory notes written after coding.
