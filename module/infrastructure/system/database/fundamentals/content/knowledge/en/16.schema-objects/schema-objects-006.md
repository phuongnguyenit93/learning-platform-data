# Stored Functions and Stored Procedures: Core Purpose and Usage

A sales application needs to calculate an order line's total in several places: the order view screen, revenue reports, refund workflows, and reconciliation jobs. If each place writes the calculation in its own way, it is easy for one screen to subtract discounts while a report forgets, or for a job to use current catalog prices instead of the price locked when the order was placed.

Relational databases provide **stored functions** and **stored procedures** so named logic can live inside the DBMS. Applications can invoke that logic via SQL, pass parameters, and receive results or instruct the DBMS to execute an operation.

Both object types serve related purposes yet differ in invocation and capabilities:

- **Functions** are typically used like expressions: they take inputs, return a single value or a set of rows, and can be called inside SQL queries where permitted by the DBMS.
- **Procedures** are typically used like actions: they are invoked with a dedicated statement to carry out a workflow, potentially spanning multiple read/write steps and returning output via output parameters or result sets depending on the DBMS.

This lesson belongs to the **Schema Objects** chapter of the `DATABASE_FUNDAMENTALS` module. It connects functions and procedures to tables, keys, integrity constraints, SQL, transactions, and database operations. Primary examples use **PostgreSQL**; key differences across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite are highlighted to avoid assuming every DBMS shares identical syntax or semantics.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what stored functions and stored procedures are and how they are stored and managed in a DBMS.
- Distinguish functions from procedures by invocation style, return values, and data side effects.
- Create scalar-returning functions and set-returning functions.
- Create and invoke procedures with input parameters, multi-step logic, and error reporting.
- Understand how stored routines relate to transactions, execution privileges, and integrity constraints.
- Recognize limitations when using functions/procedures in PostgreSQL, MySQL, SQL Server, Oracle, and SQLite.
- Decide which logic belongs in the application, functions, procedures, constraints, or triggers.
- Test routines with valid inputs, invalid inputs, failing transactions, and concurrent calls.

## 2. What Is a Stored Routine?

A **stored routine** is a named program unit defined and stored inside a database so it can be invoked repeatedly without sending the full logic text from the application every time.

Two common routine types:

| Type | Common purpose | General usage |
|---|---|---|
| **Stored function** | Compute values, standardize transformations, query a dataset, or produce results. | Used in SQL expressions or called via DBMS function syntax. |
| **Stored procedure** | Execute a business action of one or more steps, coordinate writes, and return status. | Invoked with a standalone statement like `CALL` or `EXECUTE` depending on DBMS. |

Examples in a sales system:

- Function `line_total(quantity, unit_price)` computes a line item's total amount.
- Function `orders_for_customer(customer_id)` returns orders for a customer.
- Procedure `confirm_order(order_id)` checks status and transitions the order to confirmed.
- Procedure `close_month(month)` performs monthly aggregation when designed and authorized appropriately.

The term **stored routine** emphasizes that the logic lives inside the DBMS. It differs from:

- **Built-in functions:** functions provided out of the box by the DBMS such as `COUNT`, `SUM`, `LOWER`, `CURRENT_TIMESTAMP`.
- **Application functions:** code written in Java, C#, Python, JavaScript, or other languages, not schema objects defined in the DBMS.
- **Triggers:** logic triggered automatically on table or view events per DBMS rules. A trigger may invoke a trigger function or routine, but a trigger is not synonymous with a procedure.
- **Views:** objects storing query definitions; ordinary views are not parameterized procedural programs with control flow like procedures.

### 2.1. Why place logic inside the database?

Several potential benefits:

1. **Reusability:** multiple applications or batch jobs can invoke the same calculation or workflow.
2. **Centralized rules:** a logic update can be deployed in one place rather than patching multiple copies across apps.
3. **Reduced network round-trips:** a procedure can perform several DBMS operations in one call instead of sending each SQL statement over the network.
4. **Privilege control:** an application can be granted execute permission on a routine without necessarily holding direct write privileges on all tables, depending on security design.
5. **Proximity to data:** logic operates directly alongside tables and constraints in the same DBMS.

However, stored routines also carry costs:

- Logic becomes more tightly coupled to a specific DBMS and its procedural language.
- Requires versioning, code review, migrations, testing, and deployments synchronized with the application.
- Debugging, performance observability, and unit testing can be harder without good tooling.
- Oversized routines can obscure business flows and create bottlenecks when multiple apps depend on them.
- They cannot by themselves coordinate transactions across external services, message brokers, payment gateways, or third-party systems.

**Do not push all logic into the database merely because it is possible.** Choose based on data boundaries, consistency, reusability, operational needs, and team capabilities.

## 3. Distinguishing Functions and Procedures

### 3.1. Functions are typically used to produce a result

A function has a return type or a set-returning contract. Example:

```sql
-- PostgreSQL
CREATE FUNCTION shop_lab.line_total(
    p_quantity INTEGER,
    p_unit_price NUMERIC
)
RETURNS NUMERIC
LANGUAGE SQL
IMMUTABLE
STRICT
AS $$
    SELECT p_quantity * p_unit_price;
$$;
```

Call the function inside a query:

```sql
SELECT shop_lab.line_total(3, 125000.00) AS total_amount;
```

Result:

| total_amount |
|---:|
| 375000.00 |

Explanation:

- `p_quantity` and `p_unit_price` are input parameters.
- `RETURNS NUMERIC` declares the return type.
- `LANGUAGE SQL` indicates the body is written in SQL.
- `IMMUTABLE` declares that the result depends solely on arguments and never changes based on DBMS state or external data.
- `STRICT` means if any argument is `NULL`, PostgreSQL skips executing the body and returns `NULL`.
- The function can be used inside `SELECT` as an expression.

Volatility declarations like `IMMUTABLE` must match actual behavior. If a function reads tables or depends on the current time, never mark it immutable just hoping for optimization. PostgreSQL defines `IMMUTABLE`, `STABLE`, and `VOLATILE` with specific semantics.

### 3.2. Procedures are typically used to perform an action

Example: a procedure confirming an order awaiting payment:

```sql
-- PostgreSQL / PL/pgSQL
CREATE PROCEDURE shop_lab.confirm_order(
    IN p_order_id BIGINT,
    IN p_paid_at TIMESTAMPTZ
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE shop_lab.orders
    SET status = 'PAID',
        paid_at = p_paid_at
    WHERE order_id = p_order_id
      AND status = 'PENDING_PAYMENT';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Order % does not exist or is not awaiting payment',
            p_order_id;
    END IF;
END;
$$;
```

Invoke the procedure:

```sql
CALL shop_lab.confirm_order(9001, CURRENT_TIMESTAMP);
```

This procedure:

- Does not declare `RETURNS` like a function.
- Accepts two input parameters.
- Executes a conditional `UPDATE`.
- Raises an exception if no row matched, informing the caller that the order is missing or not awaiting payment.

This example assumes `shop_lab.orders` has columns `order_id`, `status`, and `paid_at`; that is a dedicated illustrative schema, not a required table structure for every application.

### 3.3. General comparison table

| Criterion | Function | Procedure |
|---|---|---|
| Primary purpose | Compute/query and return results. | Execute a command or workflow. |
| Common invocation | Inside SQL expressions or function call syntax. | `CALL`, `EXEC`, or DBMS-specific syntax. |
| Return values | Scalar value, record, row set, or specialized type. | Can return result sets, OUT/INOUT params, or status depending on DBMS. |
| Parameters | Typically IN; some DBMSs support additional modes. | Commonly supports IN, OUT, INOUT depending on product. |
| Data side effects | Depends on DBMS/language; functions used in expressions should avoid side effects. | Well-suited for multi-step write operations. |
| Transactions | Subject to specific limits when called inside SQL statements. | Some DBMSs allow transaction control inside procedures under specific conditions. |
| Use in SELECT | Permitted if function type and DBMS allow. | Normally cannot be used as an expression inside SELECT. |

These are **initial guidelines**, not absolute definitions across every product. For instance, PostgreSQL functions can perform certain writes, whereas SQL Server imposes stricter limits on user-defined functions. Always verify your target DBMS.

## 4. Creating Scalar-Returning Functions

Functions fit well when the output can be expressed cleanly from input arguments or readable data.

### 4.1. Line-item total calculation function

```sql
-- PostgreSQL
CREATE OR REPLACE FUNCTION shop_lab.calculate_line_total(
    p_quantity INTEGER,
    p_unit_price NUMERIC(18, 2)
)
RETURNS NUMERIC(20, 2)
LANGUAGE SQL
IMMUTABLE
STRICT
AS $$
    SELECT p_quantity * p_unit_price;
$$;
```

Calling the function:

```sql
SELECT
    shop_lab.calculate_line_total(2, 150000.00) AS line_total,
    shop_lab.calculate_line_total(5,  20000.00) AS another_total;
```

Expected output:

| line_total | another_total |
|---:|---:|
| 300000.00 | 100000.00 |

This function behaves like a pure mathematical function: identical quantity and unit price always produce the same result, reading no tables and ignoring time. Hence `IMMUTABLE` fits here.

**Business limitation:** This multiplication ignores discounts, taxes, fees, exchange rates, or rounding rules. When pricing logic grows complex, finalize the formula and required inputs before naming a generic routine like `calculate_total`.

### 4.2. Functions handling NULL

Because the function is declared `STRICT`, the following call returns `NULL`:

```sql
SELECT shop_lab.calculate_line_total(NULL, 150000.00);
```

This can be reasonable if missing quantity prevents calculation. Yet if business rules require quantity to be present, **protect table data with `NOT NULL` and `CHECK`**, rather than relying solely on a function.

Example:

```sql
CREATE TABLE shop_lab.order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

A routine can be invoked from various places, yet **table constraints are the direct barrier protecting every write path into the table**, including tools or apps bypassing the routine.

### 4.3. SQL functions vs. procedural-language functions

PostgreSQL supports several languages for defining functions, most commonly:

- `LANGUAGE SQL`: function body consists of one or more valid SQL statements.
- `LANGUAGE plpgsql`: supports variables, conditionals, loops, error handling, and control flow.

Example PL/pgSQL function:

```sql
CREATE OR REPLACE FUNCTION shop_lab.order_status_label(
    p_status TEXT
)
RETURNS TEXT
LANGUAGE plpgsql
IMMUTABLE
AS $$
BEGIN
    IF p_status = 'PAID' THEN
        RETURN 'Đã thanh toán';
    ELSIF p_status = 'CANCELLED' THEN
        RETURN 'Đã hủy';
    ELSIF p_status = 'PENDING_PAYMENT' THEN
        RETURN 'Chờ thanh toán';
    ELSE
        RETURN 'Trạng thái khác';
    END IF;
END;
$$;
```

This function maps status codes to display labels. However, if multiple languages or applications require localization, **a lookup table or the application's presentation layer** is often better than hardcoding display strings in the DBMS.

## 5. Functions Returning a Set of Rows

A function does not have to return only a single number or string. Several DBMSs allow functions to return **tables or row sets**, useful for turning a parameterized query into a named object.

### 5.1. PostgreSQL: RETURNS TABLE

```sql
-- PostgreSQL
CREATE OR REPLACE FUNCTION shop_lab.orders_for_customer(
    p_customer_id BIGINT
)
RETURNS TABLE (
    order_id BIGINT,
    status TEXT,
    created_at TIMESTAMPTZ
)
LANGUAGE SQL
STABLE
AS $$
    SELECT o.order_id,
           o.status::TEXT,
           o.created_at
    FROM shop_lab.orders AS o
    WHERE o.customer_id = p_customer_id
    ORDER BY o.created_at DESC, o.order_id DESC;
$$;
```

Invoke in `FROM`:

```sql
SELECT *
FROM shop_lab.orders_for_customer(101);
```

You can further filter or JOIN the function's output like a row source in PostgreSQL syntax.

`STABLE` here means the function's output is stable within the scope of a single SQL statement per PostgreSQL semantics; it can still read table data, and results across separate statements can change.

### 5.2. When to use set-returning functions?

They can fit when:

- Multiple queries share the same parameterized data filter.
- You want to name a meaningful business result set.
- Query logic needs encapsulation for access control or reuse.
- The DBMS supports table-valued functions and optimizes them adequately.

Avoid creating functions for every trivial `SELECT`. Deeply nested functions can obscure execution plans, hinder optimization, or hide important filter predicates.

Always inspect **actual execution plans**. A tidy function name does not guarantee the inner query optimizes as well as inline SQL.

## 6. Creating Multi-Step Procedures

Procedures generally fit when a business operation consists of multiple related SQL steps.

### 6.1. Example: transitioning order status

Assume a simple rule:

- Only orders in `PENDING_PAYMENT` can be confirmed as paid.
- Upon confirmation, record the payment timestamp.
- If the order is missing or in another state, raise an error.

The procedure in section 3 implements this conditional transition. Another variant could return messages via `OUT` parameters depending on DBMS support.

The PostgreSQL example below raises an error if no row is updated:

```sql
CREATE OR REPLACE PROCEDURE shop_lab.cancel_pending_order(
    IN p_order_id BIGINT
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE shop_lab.orders
    SET status = 'CANCELLED'
    WHERE order_id = p_order_id
      AND status = 'PENDING_PAYMENT';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Cannot cancel order %: it is missing or not pending',
            p_order_id;
    END IF;
END;
$$;
```

Call:

```sql
CALL shop_lab.cancel_pending_order(9001);
```

If cancellation also requires restoring stock, writing history, or creating a refund record, the procedure can coordinate multiple tables in the same DBMS. In that case, explicitly define **update ordering, locking, conditions, and rollback behavior**.

### 6.2. Procedures do not automatically make external multi-system actions atomic

Suppose a procedure:

1. Updates an order in PostgreSQL.
2. Calls a payment gateway API.
3. Sends an email.
4. Writes to an external shipping system.

Those external systems **do not automatically join the same ACID transaction** just because the calls originated from a procedure. The DBMS cannot roll back a sent email or a captured charge at an external provider.

For multi-system integration, use appropriate patterns such as **transactional outbox**, sagas, idempotency, and reconciliation workflows. A stored procedure can insert an outbox event inside the local transaction, and an external worker reads and dispatches the event after commit.

## 7. Transactions and COMMIT Control

### 7.1. Caller-managed transactions

In the PostgreSQL examples above, the procedure merely updates state and raises an error on unmet conditions. The application or SQL session manages the transaction:

```sql
BEGIN;

CALL shop_lab.confirm_order(9001, CURRENT_TIMESTAMP);

-- Other related changes can happen here.

COMMIT;
```

If the procedure raises an unhandled exception, PostgreSQL marks the active transaction as aborted; the caller must roll back or handle it via an appropriate savepoint mechanism.

**In this pattern, the caller manages the transaction.** This boundary is simple to reason about: the procedure is one step within the caller's transaction, rather than declaring the entire workflow committed on its own.

### 7.2. Can procedures control transactions?

The answer depends on the DBMS:

- **PostgreSQL:** procedures invoked via `CALL` can execute `COMMIT`/`ROLLBACK` under specific conditions—such as top-level calls outside an explicit caller-opened transaction block; functions cannot control transactions this way. Restrictions apply to nested calls and special configurations.
- **MySQL:** stored procedures can use transaction control statements within supported limits; stored functions and triggers face stricter restrictions.
- **SQL Server:** stored procedures can use `BEGIN TRANSACTION`, `COMMIT`, `ROLLBACK`; nested transactions rely primarily on the `@@TRANCOUNT` counter rather than independent nested transactions.
- **Oracle:** procedures run in the session's transaction context; PL/SQL supports `COMMIT`/`ROLLBACK`, plus specialized options like autonomous transactions that carry important caveats.
- **SQLite:** does not support stored procedures persisted in the database like the server DBMSs above; applications manage transactions via API/SQL.

Never write a procedure containing `COMMIT` and assume applications can call it inside arbitrary transactions identically across all DBMSs. Clearly define **who owns the transaction boundary** and test mid-flow failures.

### 7.3. Transactions do not replace constraints

Suppose a procedure checks `quantity > 0` before inserting a line item. Another application with direct table write privileges bypasses the procedure. If the table lacks `CHECK (quantity > 0)`, bad data can still enter.

Therefore:

- Use **PK/FK/UNIQUE/NOT NULL/CHECK** to enforce data invariants expressible at the schema level.
- Use **transactions** to group changes that must succeed or fail together.
- Use **procedures** to encapsulate multi-step operations when helpful.
- Use **permissions** to restrict who may use each write path.

These four mechanisms reinforce each other; none replaces the others.

## 8. Parameters, Data Types, and Return Values

### 8.1. IN input parameters

`IN` parameters pass data into a routine. In many DBMSs, `IN` is the default if omitted.

PostgreSQL example:

```sql
CREATE OR REPLACE PROCEDURE shop_lab.set_product_active(
    IN p_product_id BIGINT,
    IN p_is_active BOOLEAN
)
LANGUAGE SQL
AS $$
    UPDATE shop_lab.products
    SET is_active = p_is_active
    WHERE product_id = p_product_id;
$$;
```

Call:

```sql
CALL shop_lab.set_product_active(501, FALSE);
```

This snippet assumes `shop_lab.products` has `product_id` and `is_active`. If the ID does not exist, the update affects zero rows; if business rules require reporting an error, the procedure must check affected row counts.

### 8.2. OUT and INOUT

Several DBMSs support:

- `IN`: passes a value into the routine.
- `OUT`: the routine writes a result to the output parameter.
- `INOUT`: the parameter carries an input value in and receives an updated value out.

PostgreSQL procedures support `OUT` and `INOUT` parameters according to `CALL` and driver rules; functions have their own return mechanisms. MySQL and SQL Server declare and pass output parameters differently.

Illustrative PostgreSQL example:

```sql
CREATE OR REPLACE PROCEDURE shop_lab.count_customer_orders(
    IN p_customer_id BIGINT,
    OUT p_order_count BIGINT
)
LANGUAGE plpgsql
AS $$
BEGIN
    SELECT COUNT(*)
    INTO p_order_count
    FROM shop_lab.orders
    WHERE customer_id = p_customer_id;
END;
$$;
```

How `OUT`-parameter procedures are invoked and how output rows are surfaced depend on the SQL interface/driver; in PostgreSQL, `CALL` includes placeholder arguments for `OUT` parameters, while client tools may display the resulting row differently.

### 8.3. Parameter types are part of the contract

Parameters must match column types and domain semantics:

| Data | Common type | What to specify |
|---|---|---|
| ID | `BIGINT`, UUID, or equivalent | Range, generation method, binding behavior. |
| Quantity | `INTEGER` or suitable integer type | Whether fractional units are allowed, upper bounds. |
| Money | `NUMERIC/DECIMAL` or smallest-unit integer model | Currency, scale, rounding, and bounds. |
| Timestamp | Timezone-aware or local type per DBMS | Absolute instant vs. wall-clock local time. |
| Status | `VARCHAR`, enum, or lookup table | Allowed value domain and extensibility. |

Never accept monetary values as arbitrary strings and cast them loosely inside a procedure. Drivers should bind **typed parameters**; routines should still validate business preconditions and rely on data constraints.

## 9. Functions and Procedures in Popular DBMSs

Concepts overlap, yet syntax, procedural languages, and capabilities differ substantially.

| DBMS | Function | Procedure | Notes |
|---|---|---|---|
| **PostgreSQL** | `CREATE FUNCTION`; can return scalar, record, or set/table. Called in valid expressions. | `CREATE PROCEDURE`, invoked via `CALL`. | Supports SQL and PL/pgSQL; procedures can control transactions under specific conditions. |
| **MySQL** | `CREATE FUNCTION`, typically used in SQL expressions; restricts permitted statements. | `CREATE PROCEDURE`, invoked via `CALL`. | Supports IN/OUT/INOUT; routines have specific rules/limits on transactions, binary logging, and data access. |
| **SQL Server** | Scalar or table-valued user-defined functions; used in expressions/queries. | Stored procedures, typically invoked via `EXEC` or `EXECUTE`. | UDFs restrict side effects and certain statements; procedures fit actions. |
| **Oracle Database** | PL/SQL functions, callable from SQL when meeting conditions. | PL/SQL procedures, invoked via `EXEC`, `CALL`, or PL/SQL blocks. | Offers packages to group related functions/procedures and state. |
| **SQLite** | No `CREATE FUNCTION` to store SQL routines inside the DB file like server DBMSs; apps register custom functions via API. | No equivalent built-in stored procedures. | Supports triggers, views, and app-registered functions; procedural logic lives in the application. |

### 9.1. PostgreSQL: functions in SELECT, procedures via CALL

Function:

```sql
SELECT shop_lab.calculate_line_total(2, 100000.00);
```

Procedure:

```sql
CALL shop_lab.cancel_pending_order(9001);
```

The two invocation styles highlight their distinct roles. PostgreSQL allows functions with rich return types and procedures with output parameters, yet do not assume a procedure can sit inside arbitrary SQL expressions.

### 9.2. MySQL: stored functions and procedures

MySQL function example:

```sql
-- MySQL; standalone example
DELIMITER //

CREATE FUNCTION line_total(
    p_quantity INT,
    p_unit_price DECIMAL(18, 2)
)
RETURNS DECIMAL(20, 2)
DETERMINISTIC
NO SQL
RETURN p_quantity * p_unit_price//

DELIMITER ;
```

`DELIMITER` is a MySQL client command often used in CLI tools to change the statement terminator when defining routines containing semicolons. It is **not a SQL command sent directly to the server**.

Calling the function:

```sql
SELECT line_total(2, 150000.00);
```

MySQL procedure:

```sql
DELIMITER //

CREATE PROCEDURE mark_order_cancelled(IN p_order_id BIGINT)
BEGIN
    UPDATE orders
    SET status = 'CANCELLED'
    WHERE order_id = p_order_id
      AND status = 'PENDING_PAYMENT';
END//

DELIMITER ;
```

Call:

```sql
CALL mark_order_cancelled(9001);
```

MySQL functions include characteristic declarations like `DETERMINISTIC`, `NO SQL`, or `READS SQL DATA`; these must accurately reflect the body and binary logging rules. Never mark a function `DETERMINISTIC` if it depends on mutable data or current time.

### 9.3. SQL Server: functions and procedures have distinct invocation syntax

Illustrative scalar function:

```sql
-- SQL Server / T-SQL
CREATE FUNCTION dbo.line_total(
    @quantity INT,
    @unit_price DECIMAL(18, 2)
)
RETURNS DECIMAL(20, 2)
AS
BEGIN
    RETURN @quantity * @unit_price;
END;
GO
```

Calling the function:

```sql
SELECT dbo.line_total(2, 150000.00) AS line_total;
```

Illustrative procedure:

```sql
CREATE PROCEDURE dbo.cancel_pending_order
    @order_id BIGINT
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE dbo.orders
    SET status = 'CANCELLED'
    WHERE order_id = @order_id
      AND status = 'PENDING_PAYMENT';
END;
GO
```

Call:

```sql
EXEC dbo.cancel_pending_order @order_id = 9001;
```

`GO` is a batch separator understood by tools like SQL Server Management Studio / sqlcmd; it is not a T-SQL statement executed by the engine itself.

SQL Server user-defined functions strictly restrict modifying database state, calling procedures, and side effects. Do not take a PostgreSQL function that mutates data and assume a T-SQL UDF can do the same.

### 9.4. SQLite: application-registered functions

SQLite has no stored procedures or stored functions created via `CREATE FUNCTION`/`CREATE PROCEDURE` like the server DBMSs above. However, applications can register **application-defined SQL functions** through the SQLite library API and invoke them in queries.

Conceptual example:

```sql
-- Works only if the application registered calculate_line_total.
SELECT calculate_line_total(quantity, unit_price)
FROM order_items;
```

The function definition resides in application code or a library registered on each connection, not as a persistent routine inside the SQLite schema. With multiple processes or connections, every connection must register the function as required by the library.

## 10. Execution Privileges and Security

Stored routines can act as an **authorization boundary**. Instead of granting applications direct update privileges on multiple tables, a DBA can allow the application to call a controlled procedure.

### 10.1. GRANT EXECUTE

PostgreSQL example:

```sql
GRANT EXECUTE
ON PROCEDURE shop_lab.cancel_pending_order(BIGINT)
TO order_service_role;
```

And for a function:

```sql
GRANT EXECUTE
ON FUNCTION shop_lab.calculate_line_total(INTEGER, NUMERIC)
TO order_service_role;
```

The syntax specifies parameter types to pinpoint the routine, especially when overloaded. Granting execute on a routine **does not automatically resolve all read/write permissions**; access still depends on routine security mode, owner privileges, and accessed tables.

### 10.2. Invoker rights vs. definer/owner rights

Several DBMSs let routines run with either the caller's privileges or the definer's/owner's privileges. PostgreSQL provides `SECURITY INVOKER` and `SECURITY DEFINER`; MySQL provides `SQL SECURITY DEFINER/INVOKER`; SQL Server has execution context and ownership chaining mechanisms.

- **Invoker rights:** the routine runs under the caller's permission context per DBMS rules.
- **Owner/definer rights:** the routine can access objects the caller cannot access directly, when configured.

`SECURITY DEFINER` or similar mechanisms can help enforce least privilege, yet if a routine fails to lock down object names, parameters, and search paths properly, it can become a **privilege escalation vector**.

### 10.3. Be cautious with dynamic SQL

Risk example:

```text
Directly concatenating user-supplied table names or values
into a dynamic SQL string and calling EXECUTE.
```

If input contains SQL syntax characters, the application or routine can suffer SQL injection or access unintended objects.

Rules:

- Use **parameterization** for data values.
- For table/column names or syntax parts that cannot be bound as values, map from an **allowlist**.
- In PostgreSQL, when using `SECURITY DEFINER`, pin `search_path` safely and use schema-qualified object names.
- Grant `EXECUTE` strictly to the minimal required roles.
- Never leak passwords, tokens, or sensitive records into error messages or logs.

## 11. Errors, Outcomes, and Operational Observability

### 11.1. A routine must have a clear error contract

With `cancel_pending_order`, when `UPDATE` modifies zero rows, there are several possibilities:

- The order ID does not exist.
- The order is already paid.
- The order is already cancelled.
- The order is in another non-cancellable state.

You can return a generic error as in the example, or distinguish details by querying current state. **Never leak another customer's data** just to return detailed error messages to an unauthorized caller.

### 11.2. PostgreSQL error handling with EXCEPTION

PL/pgSQL provides an `EXCEPTION` block:

```sql
CREATE OR REPLACE PROCEDURE shop_lab.safe_update_order_status(
    IN p_order_id BIGINT,
    IN p_new_status TEXT
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE shop_lab.orders
    SET status = p_new_status
    WHERE order_id = p_order_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Order % not found', p_order_id;
    END IF;

EXCEPTION
    WHEN check_violation THEN
        RAISE EXCEPTION 'The requested status is not allowed';
END;
$$;
```

This example assumes the table has a `CHECK` constraint on status. In PostgreSQL, an exception block creates an internal subtransaction for its body; when an error is caught, changes inside that block are handled per PL/pgSQL semantics. Avoid broad catch-all handlers that swallow every error and continue as if nothing failed.

### 11.3. Separating business outcomes from technical failures

| Situation | Outcome category | Handling direction |
|---|---|---|
| Order is already PAID, cannot cancel | Disallowed business outcome | Return appropriate state; do not restock inventory. |
| Order ID does not exist | Not found or unauthorized to know | Return safe response per API policy. |
| CHECK/FK/UNIQUE violation | Data integrity failure | Roll back transaction scope and log error code. |
| Deadlock or serialization failure | Concurrency conflict | Safe to retry the entire transaction per policy. |
| Connection lost during COMMIT | Outcome uncertain to client | Query by idempotency key or business ID before retrying. |
| Routine not found by DBMS | Deployment/schema/version error | Verify migrations, schema, privileges, and app version. |

**Never treat all routine failures as identical.** Error codes, SQLSTATEs, rollback behavior, and retry safety depend on the DBMS.

## 12. Functions, Procedures, Constraints, and Triggers: Picking the Right Tool

| Need | Usually suitable tool | Why |
|---|---|---|
| Compute an expression from inputs, e.g., line total | Pure function or application logic | Clear output and easy to test. |
| Query a parameterized row set | Table-valued/set-returning function or parameterized SELECT/repository | Composes cleanly with other queries if DBMS supports it. |
| Perform multi-step writes in the same DBMS | Procedure or application-side transaction | Encapsulates workflow and error handling. |
| Enforce unique keys | `UNIQUE`/`PRIMARY KEY` | DBMS protects every write path, not just routine calls. |
| Prevent negative values | `CHECK` and `NOT NULL` | Rule lives directly in the schema. |
| Auto-log audit records on row changes | Trigger or explicit write path | Depends on automation needs, traceability, and cost. |
| Coordinate payment APIs, emails, external services | Application/worker, outbox, or saga | DBMS transactions do not span external systems. |
| Complex ad-hoc reports, one-off queries | SELECT/CTE/view or analytics tool | No need for a stored routine. |

### 12.1. Do not use functions instead of constraints

Suppose a function `is_valid_quantity(q)` exists and the application calls it before inserting. Another process writing directly to the table might skip the function; without a constraint, invalid data still enters.

If the rule can be declared directly:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

declaring it on the table is usually the stronger safeguard. Functions can still help reuse calculations or complex checks, but should not replace core schema constraints out of convenience.

### 12.2. Triggers are not manually invoked procedures

Triggers fire automatically on events like `INSERT`, `UPDATE`, or `DELETE`, as supported by the DBMS. Procedures are called explicitly by applications or other routines.

Conceptual examples:

- A trigger stamps update timestamps whenever any client edits a table.
- Procedure `cancel_order` performs cancellation when requested by the application.
- Function `calculate_total` returns a value for queries to consume.

Objects can be combined, yet burying too much hidden logic in triggers and procedures makes it hard to tell **what a single write operation actually modifies**.

## 13. Performance and Testing Stored Routines

### 13.1. Stored routines are not automatically faster than direct SQL

Routines can cut network round-trips between app and DBMS by batching steps. However:

- Calling a function per row in a large query can add function-call or computation overhead.
- A procedure may contain unindexed queries or scan too many rows.
- Nested routines obscure query plans and execution flow.
- A routine can become a contention hotspot if concurrent transactions update the same row or resource.
- Storing logic in the DBMS does not guarantee ideal caching, plans, or statistics.

**Measure before and after** with representative data, execution plans, call counts, p50/p95/p99 latencies, CPU/I/O, lock waits, and deadlocks.

### 13.2. Functions in multi-row queries

Example:

```sql
SELECT oi.order_id,
       oi.line_no,
       shop_lab.calculate_line_total(
           oi.quantity,
           oi.unit_price_at_order
       ) AS line_total
FROM shop_lab.order_items AS oi;
```

The function runs per result row. Over dozens of rows, overhead may be negligible; over tens of millions of rows, measure carefully. If a calculation is simple and used once, a direct expression:

```sql
SELECT order_id,
       line_no,
       quantity * unit_price_at_order AS line_total
FROM shop_lab.order_items;
```

can be easier to read or optimize. Functions earn their keep when the formula has real reuse value, a clear contract, and verified cost.

### 13.3. Measuring multi-step procedures

For an order-creation procedure, measure:

- Number of SQL statements executed.
- Rows read and modified.
- Lock wait time and deadlock counts.
- How long transactions stay open.
- Rollback and business-error rates.
- Retry rates and post-retry outcomes.
- Impact on concurrent read queries.

A procedure performing many steps in one call cuts round-trips, yet holding locks too long over unnecessary logic reduces overall throughput.

## 14. Testing Functions and Procedures

### 14.1. Testing functions with input–output matrices

For `calculate_line_total(quantity, unit_price)`:

| quantity | unit_price | Expected result |
|---:|---:|---:|
| 1 | 100000.00 | 100000.00 |
| 3 | 125000.00 | 375000.00 |
| 0 | 100000.00 | 0 mathematically; though business tables may forbid 0 quantity. |
| 2 | 0.00 | 0.00 |
| `NULL` | 100000.00 | `NULL` due to `STRICT` in PostgreSQL. |
| 2 | `NULL` | `NULL` due to `STRICT` in PostgreSQL. |

Note: a mathematical function can evaluate `0`, whereas a table constraint forbids zero quantity. **Testing the function and testing table constraints are separate concerns**.

### 14.2. Testing procedures with valid and invalid states

For `cancel_pending_order`, test:

| State before call | Action | Expected outcome |
|---|---|---|
| Order PENDING_PAYMENT | Call cancel once | Transitions to CANCELLED. |
| Order CANCELLED | Call cancel again | Unchanged; returns status/error per contract. |
| Order PAID | Call cancel | Not cancelled by this procedure. |
| Missing ID | Call cancel | No rows modified; raises appropriate error. |
| Constraint failure on update | Call cancel | Transaction handles error cleanly, leaving no partial state. |

If the procedure restores stock, verify **stock is never double-credited on repeated cancellations**. Conditional state transition and restocking must happen in the same transaction.

### 14.3. Testing rollbacks

An important test case: the procedure completes step A, then step B fails. Verify both A and B roll back per contract.

Example order-creation flow:

1. Deduct inventory.
2. Insert order.
3. Insert order items.
4. One item violates a FK.
5. Transaction rolls back.

The expected “all-or-nothing” outcome is **inventory restored to pre-operation values and no partial order left committed**. If split across multiple transactions or involving external side effects, also test compensating mechanisms.

### 14.4. Concurrency and idempotency testing

- Two requests confirming the same order simultaneously: only one valid state transition succeeds.
- Two requests cancelling an order simultaneously: stock is not restored twice.
- Same request key retried after a timeout: does not create two orders.
- Two transactions buying the last unit of a product: does not oversell quantity.
- One transaction hits a deadlock: safely retries the whole operation without repeating non-idempotent side effects.

## 15. Deployment, Versioning, and Privilege Management

Stored routines are part of the schema and must be managed like tables and indexes:

1. Place routines in clearly named schemas.
2. Name them after verbs/actions or result meanings, e.g., `calculate_line_total`, `cancel_pending_order`.
3. Document parameters, data types, return values, side effects, and error contracts.
4. Store definitions in source control and migrations.
5. Verify deployment ordering: referenced tables and constraints must exist before routines referencing them.
6. Grant least-privilege access to calling roles.
7. Run tests before and after migrations, especially when changing signatures or return types.
8. Monitor execution times, errors, call counts, and deadlocks.

### 15.1. Changing a function's signature

Changing parameter types or return types of `calculate_total` can affect calling queries and routines. PostgreSQL supports function overloading by name and parameter types, while altering a return type typically requires an explicit migration strategy; do not assume `CREATE OR REPLACE FUNCTION` handles every change.

Check:

- SQL queries calling the function.
- Dependent views, triggers, and other functions/procedures.
- `EXECUTE` privileges tied to the signature.
- Whether older application instances still call the previous signature.
- Whether the migration can roll out in phases or requires coordinated deployment.

### 15.2. Dropping routines

When no longer needed, drop routines using supported DBMS syntax. PostgreSQL example:

```sql
DROP FUNCTION IF EXISTS shop_lab.calculate_line_total(INTEGER, NUMERIC);
DROP PROCEDURE IF EXISTS shop_lab.cancel_pending_order(BIGINT);
```

With overloaded functions, PostgreSQL requires parameter types to identify the exact routine to drop. Never use `CASCADE` merely to bypass dependency errors without inventorying dependent views, routines, and applications.

## 16. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Using a procedure inside a `SELECT` expression | Invalid syntax; procedures do not return values like functions depending on DBMS. | Use a function or invoke the procedure separately. |
| Using a function to hide a complex write workflow | Hidden side effects, DBMS incompatibility, optimizer issues. | Use a procedure or application-level transaction where appropriate. |
| Marking a function `IMMUTABLE` despite reading tables or time | DBMS caches/optimizes on false assumptions, yielding wrong results. | Match volatility accurately to real dependencies. |
| Assuming functions can never write data | Overlooks DBMS differences; PostgreSQL functions can have side effects. | Check product rules and avoid side effects in expression functions. |
| Procedure executes `COMMIT` unexpectedly | Caller loses transaction control or hits DBMS incompatibility. | Agree upfront whether caller or routine owns the transaction. |
| Catching and ignoring all errors | Data ends up in unexpected states. | Handle only anticipated errors; propagate unexpected ones. |
| Using routines instead of constraints | Direct write paths bypass checks. | Enforce core rules with constraints and permissions. |
| Granting overly broad EXECUTE rights | Users invoke out-of-scope operations. | Dedicated roles, least privilege, careful definer/invoker control. |
| Concatenating dynamic SQL from inputs | SQL injection or accessing wrong objects. | Bind parameters and allowlist object identifiers. |
| Calling a function over millions of rows unmeasured | High CPU usage or poor execution plans. | Compare with inline expressions and benchmark realistically. |
| Procedure restocks inventory before confirming cancellation | Double restocking or refunding paid orders. | Use conditional state transitions and restock in the same transaction. |
| Expecting SQLite to support PostgreSQL-style stored procedures | Routine migrations fail. | Place procedural logic in application code or use what SQLite actually supports. |

## 17. Checklist for Choosing Between Functions and Procedures

Before creating a routine, answer:

1. **What output is needed?** A value, a row set, a status, or an action?
2. **Does the logic have side effects?** Pure calculation/read, or mutating one or more tables?
3. **Where is it called from?** Inside `SELECT`, views, triggers, APIs, or jobs?
4. **Who owns the transaction?** Caller, routine, or an external coordinator?
5. **Which integrity rules must always hold?** Can PK/FK/UNIQUE/CHECK/NOT NULL express them?
6. **How are errors communicated?** Exceptions, return codes, OUT parameters, or result sets?
7. **Who is allowed to invoke it?** Which roles need `EXECUTE`, and whose privileges does the routine run under?
8. **What does the DBMS support?** Do syntax, procedural languages, set returns, transaction control, and call semantics differ?
9. **Is reuse truly needed?** Does a simple one-off SQL statement actually justify a stored routine?
10. **How will it be measured and tested?** Normal cases, edge cases, errors, concurrency, rollbacks, and performance.

### Quick selection matrix

| If the need is... | Start by considering... |
|---|---|
| Computing a value with clear inputs/outputs | Function. |
| Returning a parameterized row set | Table-valued/set-returning function or parameterized SELECT. |
| Updating multiple tables in one workflow | Procedure or application-layer transaction. |
| Blocking invalid data across every write path | Constraint. |
| Reacting automatically to every row change | Trigger, if automation and side effects are well managed. |
| Calling multiple external services outside the DBMS | Application/worker with outbox or saga; not stored procedures alone. |
| Small, one-time logic | Direct SQL statement may be simpler. |

## 18. Scenario Exercises

**Scenario 1 — Line total calculation.** Several screens need `quantity × unit_price` using identical rules. Should you consider a function or a procedure?

**Hint:** A function fits because the output is a value used in expressions/queries. If the formula is trivial and used in one place only, a direct SQL expression may suffice.

**Scenario 2 — Order confirmation.** An action must verify status, update the order, and write a history record. Function or procedure?

**Hint:** A procedure usually fits a multi-step operation with side effects; wrap changes in a transaction and clarify that the caller owns commit.

**Scenario 3 — Function marked IMMUTABLE.** A function reads `products.current_price` yet is marked `IMMUTABLE`. Product prices change while the optimizer still reuses stale assumptions. Where is the bug?

**Hint:** Incorrect volatility declaration. A function reading table data is not immutable simply because the same argument seems to return consistent results temporarily.

**Scenario 4 — Procedure commits itself.** An application opens a transaction, calls a procedure that runs `COMMIT` internally, and then wants to roll back everything if a later step fails. Can it assume rollback undoes the procedure's committed changes?

**Hint:** No. Once committed, those changes are persisted in that transaction. Align transaction boundaries and verify the DBMS's transaction-control rules.

**Scenario 5 — Using a function instead of CHECK.** The app calls a validation function for positive quantity before `INSERT`, while a batch import writes straight to the table. What can go wrong?

**Hint:** The batch import bypasses the function. Add `NOT NULL` and `CHECK (quantity > 0)` on the table to guard all write paths.

**Scenario 6 — Cancelling an order twice.** A cancellation procedure adds inventory back first, then updates status. Two cancel requests arrive simultaneously. What is the risk?

**Hint:** Inventory may be credited twice. Perform a conditional status update and restock only when exactly one transaction successfully transitions the status, all within the same transaction.

**Scenario 7 — SQLite.** A team wants to run `CREATE PROCEDURE cancel_order ...` inside an SQLite file. Is this possible as a built-in stored procedure?

**Hint:** No. SQLite lacks built-in stored procedures like PostgreSQL/MySQL/SQL Server. Keep procedural logic in the application and register custom functions via the API if needed in SQL expressions.

**Scenario 8 — Execution privileges.** An application needs to cancel orders via a procedure without direct update privileges on all tables. What must be reviewed?

**Hint:** Dedicated least-privilege roles, `EXECUTE` on the procedure, definer vs. invoker rights, and how the procedure accesses tables. If using definer rights, lock down `search_path`, dynamic SQL, and parameters.

**Scenario 9 — Function called across many rows.** A query invokes a function on 20 million rows just to multiply two numbers. Should it stay a function simply for reuse?

**Hint:** Measure invocation overhead and execution plans; an inline expression may be simpler and faster. Reuse does not automatically equal better performance.

**Scenario 10 — MySQL delimiter.** Someone sees `DELIMITER //` in a procedure script and sends that line verbatim over JDBC to the server. Why does it fail?

**Hint:** `DELIMITER` is a MySQL command-line client directive, not a SQL server statement. Drivers must send routine definitions using supported APIs without passing client directives as SQL.

**Scenario 11 — SQL Server UDF.** A team ports a PostgreSQL function containing an `UPDATE` statement to a SQL Server UDF and hits restrictions. Does SQL Server lack functions?

**Hint:** No. SQL Server has scalar and table-valued functions, but restricts side effects/data modifications differently from PostgreSQL. Consider a procedure or application logic instead.

**Scenario 12 — Sending email from a procedure.** A procedure updates an order and calls an email service; the DBMS transaction later rolls back. Does the sent email vanish?

**Hint:** No. External side effects do not participate in DBMS transactions. Consider writing an outbox record inside the transaction and letting a worker send emails post-commit with retries and idempotency.

## Summary

**Stored functions** fit when you want a named result—a scalar value or a row set—callable within SQL contexts supported by the DBMS. **Stored procedures** fit when invoking an intentional action, typically involving multiple read/write steps, error handling, and database-scoped coordination.

Both routine types support logic reuse and place rules close to data, yet **never replace keys, constraints, transactions, permissions, or external integration patterns**. Capabilities of functions and procedures vary considerably across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite—especially regarding side effects, parameters, transaction control, and invocation syntax.

Before creating a routine, clarify **inputs, outputs, side effects, transaction boundaries, error contracts, and execution privileges**. Keep routines focused, manage them via migrations, test valid/error cases, and measure on realistic workloads. That is how stored functions and procedures support applications while preserving database integrity and operability.
