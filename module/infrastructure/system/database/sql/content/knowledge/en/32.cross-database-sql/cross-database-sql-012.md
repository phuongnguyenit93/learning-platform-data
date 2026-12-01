# Routine Syntax, Triggers, and Exception Handling

When business logic needs to execute close to the data, databases provide several mechanisms: **stored procedures**, **functions**, **triggers**, and **exception handling**. They can group multiple SQL operations into a single unit, reuse rules, automatically react to INSERT/UPDATE/DELETE statements, or raise structured errors when a condition is not satisfied.

These mechanisms differ across database management systems. PostgreSQL uses PL/pgSQL and trigger functions; MySQL provides stored procedures/functions, handlers, and row-level triggers; SQL Server uses T-SQL procedures, functions, and statement-level triggers; Oracle offers PL/SQL, packages, exception handlers, and multiple trigger types; SQLite supports triggers but does not have native stored procedures in the traditional server model.

**The key is choosing the right place for logic and understanding the DBMS's transaction and error semantics.** A trigger can protect data invariants, yet it can also introduce hard-to-observe side effects. A procedure can group multiple operations into a database API, yet it does not automatically guarantee transactional safety if the code commits incorrectly. An exception handler can turn errors into clear messages, yet if it swallows errors or continues after an invalid transaction state, data can become corrupted.

> **Principle:** Use constraints for simple, invariant data rules; use routines for multi-step operations with clear contracts; use triggers for data reactions that genuinely need to apply automatically across all writers; use exception handling to classify, roll back, and propagate errors properly. Always define who owns the transaction, execution privileges, and side effects.

This lesson belongs to **Database SQL → Cross-Database SQL**. It compares PostgreSQL PL/pgSQL, MySQL stored programs, SQL Server T-SQL, Oracle PL/SQL, and SQLite. Key topics include procedures/functions, parameters and results, trigger timing and granularity, OLD/NEW or inserted/deleted, exception/error handling, transaction semantics, recursion, security, testing, migration, and 30 exercises.

## 1. Distinguishing Constraints, Routines, Functions, and Triggers

Database mechanisms are typically used for different purposes:

| Mechanism | Typical role | Example |
| --- | --- | --- |
| PRIMARY KEY / UNIQUE | Enforce unique identity | Non-duplicate email |
| FOREIGN KEY | Enforce referential relationships | An order must have a customer |
| CHECK | Enforce row-level conditions | Non-negative amount |
| NOT NULL | Require a non-null value | Created_at must be present |
| Stored procedure | Execute a multi-step business operation | Create an order and order lines |
| Function | Compute or return a value/dataset per contract | Calculate tax, return summary |
| Trigger | React automatically to DML | Record an audit row on status change |
| Exception handler | Catch, propagate, or handle errors | Report a business error code on insufficient stock |

If a rule can be expressed using `UNIQUE`, `FOREIGN KEY`, `CHECK`, or `NOT NULL`, prefer constraints. Constraints are enforced by the DBMS across all applicable write paths, including applications, batch jobs, and manual SQL operations. If checked only in one service, another writer can bypass the rule.

### 1.1. Stored procedure

A procedure is a routine invoked to perform an action. Depending on the DBMS, it can:
- Accept IN/OUT/INOUT parameters.
- Execute multiple SQL statements.
- Perform checks and data modifications.
- Return result sets or output parameters according to the dialect.
- Participate in or manage transactions according to engine rules.

Conceptual example: `create_order(customer_id, items)` checks the customer, creates the order, creates the order lines, and records the status.

### 1.2. Function

A function typically returns a scalar value, a row, or a set of rows. Depending on the DBMS and function type, it can be used inside SQL expressions.

Examples:
- `calculate_tax(amount, region)`.
- `normalize_phone(value)`.
- `get_customer_summary(customer_id)`.

Functions may face restrictions on side effects, transaction control, or permitted statements. Do not assume that functions have the same privileges and capabilities as procedures across all DBMSs.

### 1.3. Trigger

A trigger is invoked automatically by the DBMS when an event occurs on a supported table, view, or object.

Triggers can execute:
- Before or after a DML event.
- Once per row or once per statement.
- Instead of the original operation on a view in some DBMSs.
- On DDL or database events in some management systems.

Triggers are useful when a rule must apply to **every writer**. However, they also make write behavior harder to see if they contain too much logic or if triggers fire other triggers.

### 1.4. Exception handling

Exception/error handling defines how a routine reacts when:
- No row is found.
- Multiple rows are found when one was expected.
- A UNIQUE/FK/CHECK constraint is violated.
- A timeout, deadlock, or connection failure occurs.
- A business condition is not met.
- An unexpected internal error occurs.

A good handler does more than print a message. It must decide whether the error is recoverable, what state the transaction is in, whether a rollback is required, and whether the error must be propagated to the caller.

## 2. Practice Dataset

The main SQL examples use PostgreSQL and TEMP tables. Run them within the same session; if using a different JDBC/ORM connection, recreate the tables in the corresponding connection or lab schema.

```sql
CREATE TEMP TABLE demo_routine_customers (
    tenant_id INTEGER NOT NULL,
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    email TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'BLOCKED')),
    PRIMARY KEY (tenant_id, customer_id),
    UNIQUE (tenant_id, email)
);

CREATE TEMP TABLE demo_routine_orders (
    tenant_id INTEGER NOT NULL,
    order_id BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'PAID', 'CANCELED')),
    total NUMERIC(12,2) NOT NULL CHECK (total >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES demo_routine_customers (tenant_id, customer_id)
);

CREATE TEMP TABLE demo_routine_order_audit (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    order_id BIGINT NOT NULL,
    old_status TEXT,
    new_status TEXT,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    changed_by TEXT
);

INSERT INTO demo_routine_customers (tenant_id, email)
VALUES
    (10, 'an@example.com'),
    (10, 'binh@example.com'),
    (20, 'an@example.com');

INSERT INTO demo_routine_orders
    (tenant_id, customer_id, status, total)
VALUES
    (10, 1, 'PENDING', 100.00),
    (10, 1, 'PAID', 50.00),
    (10, 2, 'PENDING', 75.00);
```

Verify the data:

```sql
SELECT * FROM demo_routine_customers ORDER BY tenant_id, customer_id;
SELECT * FROM demo_routine_orders ORDER BY tenant_id, order_id;
```

The dataset contains two tenants and two customers sharing the same email across different tenants. This illustrates why routines and triggers must preserve the tenant condition in every operation.

## 3. How Do Stored Procedures and Functions Differ?

The differences depend on the DBMS, though there is a useful general distinction:

- A procedure is invoked as a standalone action, usually with `CALL` or `EXEC`.
- A function is invoked inside an expression or query and typically returns a value or dataset.
- Functions often have stricter restrictions on transaction control or side effects than procedures.
- Mechanisms for returning result sets, output parameters, and handling errors vary by engine.

| DBMS | Procedure | Function |
| --- | --- | --- |
| PostgreSQL | `CREATE PROCEDURE`, invoked with `CALL` | `CREATE FUNCTION`, used in SQL expressions/queries |
| MySQL | `CREATE PROCEDURE`, `CALL` | `CREATE FUNCTION`, returns a single value |
| SQL Server | `CREATE PROCEDURE`, `EXEC` | Scalar/table-valued function |
| Oracle | PL/SQL procedure | PL/SQL function |
| SQLite | No native stored procedures | No server-style stored functions saved in the DB; applications can register UDFs |

Do not port routine syntax between DBMSs merely by changing parameter sigils. You must migrate the **result-return contract, privileges, transactions, and error semantics** as well.

## 4. PostgreSQL: PL/pgSQL Function

PostgreSQL uses `CREATE FUNCTION` to define functions. Example function calculating the paid order total for a customer:

```sql
CREATE OR REPLACE FUNCTION demo_paid_total(
    p_tenant_id INTEGER,
    p_customer_id BIGINT
)
RETURNS NUMERIC
LANGUAGE plpgsql
AS $$
DECLARE
    v_total NUMERIC(12,2);
BEGIN
    SELECT COALESCE(SUM(total), 0)
    INTO v_total
    FROM demo_routine_orders
    WHERE tenant_id = p_tenant_id
      AND customer_id = p_customer_id
      AND status = 'PAID';

    RETURN v_total;
END;
$$;
```

Call the function:

```sql
SELECT demo_paid_total(10, 1);
```

The function returns a scalar `NUMERIC`.

### 4.1. DECLARE, BEGIN, and RETURN

A PL/pgSQL function typically follows this structure:
- `DECLARE`: declares local variables (can be omitted if none are needed).
- `BEGIN ... END`: execution block.
- `RETURN`: returns a value matching the type declared in `RETURNS`.

SQL statements inside PL/pgSQL can reference parameter variables directly. `SELECT ... INTO variable` assigns the result to a PL/pgSQL variable; this syntax differs from `SELECT ... INTO new_table` in some DBMSs.

### 4.2. Functions returning TABLE or SETOF

To return multiple rows, PostgreSQL supports `RETURNS TABLE`:

```sql
CREATE OR REPLACE FUNCTION demo_customer_orders(
    p_tenant_id INTEGER,
    p_customer_id BIGINT
)
RETURNS TABLE (
    order_id BIGINT,
    order_status TEXT,
    order_total NUMERIC
)
LANGUAGE sql
AS $$
    SELECT o.order_id, o.status, o.total
    FROM demo_routine_orders AS o
    WHERE o.tenant_id = p_tenant_id
      AND o.customer_id = p_customer_id
    ORDER BY o.order_id
$$;
```

Call it:

```sql
SELECT *
FROM demo_customer_orders(10, 1);
```

The function returns a row set and can be queried in a `FROM` clause. PostgreSQL also supports `RETURNS SETOF some_type` and `RETURN QUERY` in PL/pgSQL.

### 4.3. SQL functions vs. PL/pgSQL functions

If only a single SQL query is needed, `LANGUAGE sql` is usually more concise. If you need variables, conditional branches, loops, or exception blocks, PL/pgSQL is more suitable.

Do not pick PL/pgSQL just because it feels “more powerful.” A simple SQL function can be easier to optimize and read.

## 5. PostgreSQL: Procedures and CALL

Procedures are defined with `CREATE PROCEDURE` and invoked with `CALL`. Example updating a customer's status:

```sql
CREATE OR REPLACE PROCEDURE demo_block_customer(
    p_tenant_id INTEGER,
    p_customer_id BIGINT
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE demo_routine_customers
    SET status = 'BLOCKED'
    WHERE tenant_id = p_tenant_id
      AND customer_id = p_customer_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            USING ERRCODE = 'P0002',
                  MESSAGE = 'Customer not found';
    END IF;
END;
$$;
```

Call it:

```sql
CALL demo_block_customer(10, 1);
```

`FOUND` reflects the status of the most recent PL/pgSQL statement that sets this flag; therefore, check it immediately after `UPDATE`, before running another statement that could overwrite the state.

### 5.1. Procedures can have IN/OUT parameters

PostgreSQL supports parameter modes such as `IN`, `OUT`, and `INOUT` according to function/procedure syntax. When output parameters are present, `CALL` can return a result row containing the output values. Check your caller and driver contracts.

### 5.2. Transaction control in PostgreSQL procedures

Unlike functions, PostgreSQL procedures can execute `COMMIT`/`ROLLBACK` in certain invocation contexts. However, transaction control is only permitted under specific conditions, such as top-level `CALL` or appropriate `CALL` chains; calling inside an explicit transaction block may disallow commits inside the procedure. Exception blocks also create subtransactions and impose restrictions on transaction control.

**Do not add COMMIT to procedures out of habit.** Usually the application/service owns the transaction; the procedure performs the work and lets the caller decide whether to commit or roll back. If a procedure genuinely manages transactions, design the calling pattern explicitly and verify the execution context.

### 5.3. A procedure is not automatically its own transaction

Multiple statements inside a procedure execute within the caller's transaction. If one statement fails and the exception is unhandled, the transaction can enter an aborted state until rolled back. Do not assume that wrapping SQL in a procedure automatically commits each step independently.

## 6. PostgreSQL: Parameters, Variables, and Results

A function can use input parameters inside SQL:

```sql
CREATE OR REPLACE FUNCTION demo_order_count(
    p_tenant_id INTEGER,
    p_customer_id BIGINT
)
RETURNS BIGINT
LANGUAGE sql
AS $$
    SELECT COUNT(*)
    FROM demo_routine_orders
    WHERE tenant_id = p_tenant_id
      AND customer_id = p_customer_id
$$;
```

In PL/pgSQL:
- Parameter variables can be referenced directly.
- `SELECT ... INTO` assigns values to variables.
- `RETURN` returns a scalar/record per contract.
- `RETURN NEXT`/`RETURN QUERY` support set-returning functions.

Never concatenate parameter values into SQL text. If dynamic SQL is genuinely required, use `EXECUTE ... USING` for values and `format('%I', ...)` for allowlisted identifiers.

### 6.1. SELECT INTO must match the intended row count

In PL/pgSQL, `SELECT ... INTO variable` takes the first row by default if multiple rows exist; when strict cardinality is required, use `INTO STRICT` to enforce exactly one row:

```sql
DECLARE
    v_email TEXT;
BEGIN
    SELECT email
    INTO STRICT v_email
    FROM demo_routine_customers
    WHERE tenant_id = p_tenant_id
      AND customer_id = p_customer_id;
END;
```

`INTO STRICT` raises `NO_DATA_FOUND` if zero rows match and `TOO_MANY_ROWS` if more than one row matches. Proper primary/unique keys and predicates remain essential.

### 6.2. Avoid ambiguous SELECT INTO usage

In PostgreSQL PL/pgSQL, `SELECT ... INTO variable` assigns into a variable. In plain PostgreSQL SQL, `SELECT ... INTO new_table` creates a table from a query in certain contexts. Distinguish between a PL/pgSQL block and an external SQL statement.

## 7. PostgreSQL: Exception Handling in PL/pgSQL

PL/pgSQL provides the `EXCEPTION` block:

```sql
CREATE OR REPLACE FUNCTION demo_safe_insert_customer(
    p_tenant_id INTEGER,
    p_email TEXT
)
RETURNS BIGINT
LANGUAGE plpgsql
AS $$
DECLARE
    v_customer_id BIGINT;
BEGIN
    INSERT INTO demo_routine_customers (tenant_id, email)
    VALUES (p_tenant_id, p_email)
    RETURNING customer_id INTO v_customer_id;

    RETURN v_customer_id;

EXCEPTION
    WHEN unique_violation THEN
        RAISE EXCEPTION
            USING ERRCODE = 'P0001',
                  MESSAGE = 'Customer email already exists in this tenant';
END;
$$;
```

Call it:

```sql
SELECT demo_safe_insert_customer(10, 'new@example.com');
```

If the email already exists in that tenant, the function raises an error with a business message.

### 7.1. Exception conditions and SQLSTATE

You can catch by condition name, such as:
- `unique_violation`
- `foreign_key_violation`
- `check_violation`
- `not_null_violation`
- `no_data_found`
- `too_many_rows`
- `serialization_failure`
- `deadlock_detected`

Or catch by SQLSTATE. Error codes allow applications to classify errors more reliably than string-matching messages. Do not catch all errors and collapse them into a generic “invalid input” message if the caller needs to know whether to retry.

### 7.2. RAISE NOTICE, WARNING, and EXCEPTION

PostgreSQL `RAISE` supports levels:
- `DEBUG`, `LOG`, `INFO`, `NOTICE`, `WARNING`: emit diagnostic messages at the corresponding level.
- `EXCEPTION`: throws an error, aborts the current statement by default, and propagates the error to the caller.

Example:

```sql
RAISE NOTICE 'Processing customer %', p_customer_id;
```

Do not use `NOTICE` as a substitute for formal audit or application logging. Notice messages may be sent to clients or logged depending on driver and server configuration.

### 7.3. GET STACKED DIAGNOSTICS

Inside an exception handler, you can inspect error details:

```sql
DO $$
DECLARE
    v_state TEXT;
    v_message TEXT;
    v_detail TEXT;
BEGIN
    INSERT INTO demo_routine_customers (tenant_id, email)
    VALUES (10, 'an@example.com');

EXCEPTION WHEN OTHERS THEN
    GET STACKED DIAGNOSTICS
        v_state = RETURNED_SQLSTATE,
        v_message = MESSAGE_TEXT,
        v_detail = PG_EXCEPTION_DETAIL;

    RAISE NOTICE 'state=%, message=%, detail=%',
        v_state, v_message, v_detail;
    RAISE;
END;
$$;
```

This example intentionally triggers a UNIQUE violation for demonstration. `RAISE;` re-raises the original error after recording it. In production, avoid logging sensitive data inside detail/hint fields.

### 7.4. Exception blocks and local rollback

A PL/pgSQL block with an `EXCEPTION` clause executes with subtransaction semantics. When an error occurs inside the block, database changes made within that block are rolled back before the handler runs, while changes outside the block remain. This lets you attempt an operation and handle errors, though it does not replace overall transaction design.

Example:

```sql
DO $$
BEGIN
    BEGIN
        INSERT INTO demo_routine_customers (tenant_id, email)
        VALUES (10, 'an@example.com');
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'Duplicate customer ignored by this block';
    END;

    RAISE NOTICE 'Outer block continues';
END;
$$;
```

If the handler only emits a NOTICE and does not re-raise, the caller may not realize the insert failed. Only swallow an error when that is **intentional business behavior**.

### 7.5. Never catch OTHERS silently

Dangerous pattern:

```sql
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
```

This turns every error — including deadlocks, permission denied, schema errors, or bugs — into a `NULL` return value. Callers cannot tell “no data found” apart from “the system failed.” Catch specific errors you can handle, and propagate unexpected ones.

## 8. PostgreSQL: Triggers and Trigger Functions

In PostgreSQL, a trigger invokes a **trigger function** defined with `RETURNS trigger`. A trigger function can access special variables:
- `NEW`: the new row in INSERT/UPDATE.
- `OLD`: the old row in UPDATE/DELETE.
- `TG_OP`: `INSERT`, `UPDATE`, `DELETE`, or `TRUNCATE`.
- `TG_TABLE_NAME`, `TG_TABLE_SCHEMA`.
- `TG_WHEN`, `TG_LEVEL`, `TG_ARGV`, and related metadata.

Example auditing order status changes:

```sql
CREATE OR REPLACE FUNCTION demo_audit_order_status()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.status IS DISTINCT FROM NEW.status THEN
        INSERT INTO demo_routine_order_audit (
            tenant_id,
            order_id,
            old_status,
            new_status,
            changed_by
        )
        VALUES (
            NEW.tenant_id,
            NEW.order_id,
            OLD.status,
            NEW.status,
            current_user
        );
    END IF;

    RETURN NEW;
END;
$$;
```

Create the trigger:

```sql
CREATE TRIGGER demo_order_status_audit
AFTER UPDATE OF status ON demo_routine_orders
FOR EACH ROW
EXECUTE FUNCTION demo_audit_order_status();
```

When updating:

```sql
UPDATE demo_routine_orders
SET status = 'PAID'
WHERE tenant_id = 10
  AND order_id = 1;
```

The trigger automatically inserts an audit row if `status` actually changed.

### 8.1. BEFORE and AFTER

- `BEFORE`: runs before row changes are applied; a row-level trigger can modify and return `NEW`, or return `NULL` to skip the operation for that row in certain events.
- `AFTER`: runs after the row/statement operation according to trigger timing; modifying `NEW` no longer alters the target row.
- `INSTEAD OF`: commonly used on views in PostgreSQL to replace the original operation with custom trigger logic.

Choose timing based on requirements. If normalizing a value before storage, `BEFORE` is usually appropriate. If writing an audit record based on a completed change, `AFTER` is typically clearer to express.

### 8.2. Row-level vs. statement-level

`FOR EACH ROW`: executes once for every affected row.

`FOR EACH STATEMENT`: executes once per statement, whether the statement affects 0, 1, or many rows.

For an UPDATE touching 10,000 orders:
- A row trigger may run 10,000 times.
- A statement trigger runs once.

This is a major difference in cost and implementation style. Never assume a trigger runs only once just because the application issues a single UPDATE statement.

### 8.3. BEFORE trigger returning NEW or NULL

Example normalizing email:

```sql
CREATE OR REPLACE FUNCTION demo_normalize_customer_email()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.email := lower(trim(NEW.email));
    RETURN NEW;
END;
$$;

CREATE TRIGGER demo_customer_email_normalize
BEFORE INSERT OR UPDATE OF email
ON demo_routine_customers
FOR EACH ROW
EXECUTE FUNCTION demo_normalize_customer_email();
```

`NEW` is a mutable record in a BEFORE row trigger. The trigger returns `NEW` to proceed with writing the normalized row.

Returning `NULL` from a BEFORE row trigger skips the operation on that row. Use this carefully, as it can cause fewer rows to be written than the application submitted.

### 8.4. AFTER trigger return value

For AFTER triggers, the return value of the trigger function is ignored. You can use `RETURN NULL` by convention or return NEW/OLD; what matters is the side effect. Do not rely on `RETURN NEW` in an AFTER trigger to modify the target row.

## 9. PostgreSQL: Statement Triggers and Transition Tables

PostgreSQL supports transition relations for certain statement-level AFTER triggers, giving visibility into the old and new row sets for the entire statement.

Example auditing a multi-row UPDATE:

```sql
CREATE TEMP TABLE demo_order_bulk_audit (
    order_id BIGINT,
    old_status TEXT,
    new_status TEXT,
    changed_at TIMESTAMPTZ DEFAULT now()
);

CREATE OR REPLACE FUNCTION demo_audit_order_bulk()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO demo_order_bulk_audit (
        order_id, old_status, new_status
    )
    SELECT
        n.order_id,
        o.status,
        n.status
    FROM old_rows AS o
    JOIN new_rows AS n
      ON n.tenant_id = o.tenant_id
     AND n.order_id = o.order_id
    WHERE o.status IS DISTINCT FROM n.status;

    RETURN NULL;
END;
$$;
```

Trigger using transition tables:

```sql
CREATE TRIGGER demo_order_bulk_audit
AFTER UPDATE ON demo_routine_orders
REFERENCING OLD TABLE AS old_rows NEW TABLE AS new_rows
FOR EACH STATEMENT
EXECUTE FUNCTION demo_audit_order_bulk();
```

Inside the trigger function, `old_rows` and `new_rows` are the transition relations declared on the trigger. Syntax and transition table restrictions depend on event/timing/trigger form; check PostgreSQL documentation for specific combinations. Not all triggers can combine transition relations with every event or column list.

### 9.1. Why statement triggers are useful

If an UPDATE modifies thousands of orders, you can insert audit rows in bulk from transition tables instead of executing a separate INSERT per row. This reduces PL/pgSQL overhead and internal round trips.

### 9.2. Transition tables are not permanent tables

Transition relation names exist only within the trigger statement context. Do not persist the name `new_rows` into external SQL expecting it to exist in another session.

## 10. MySQL: Stored Procedures

MySQL stored procedures support `IN`, `OUT`, and `INOUT` parameters. Example:

```sql
DELIMITER //

CREATE PROCEDURE demo_get_customer_status(
    IN p_tenant_id INT,
    IN p_customer_id BIGINT,
    OUT p_status VARCHAR(20)
)
BEGIN
    SELECT status
    INTO p_status
    FROM customers
    WHERE tenant_id = p_tenant_id
      AND customer_id = p_customer_id;
END//

DELIMITER ;
```

Invoke from the MySQL client:

```sql
CALL demo_get_customer_status(10, 1, @customer_status);
SELECT @customer_status;
```

`DELIMITER` is a client directive (such as in the `mysql` CLI) used to change the statement terminator when defining routines containing `;` internally. It is **not a SQL statement sent to the server**; JDBC drivers typically send the `CREATE PROCEDURE ... BEGIN ... END` block directly without `DELIMITER`.

### 10.1. IN, OUT, and INOUT

- `IN`: caller passes a value into the procedure.
- `OUT`: procedure assigns a value for the caller to read.
- `INOUT`: passes an initial value in and returns the updated value.

Output parameters are useful for a scalar result. If multiple rows are needed, a MySQL procedure can return a result set via a SELECT inside the procedure.

### 10.2. Procedures can control transactions

MySQL stored procedures can use `START TRANSACTION`, `COMMIT`, and `ROLLBACK` according to engine rules and execution context. However, you must decide whether the procedure or the caller owns the transaction. If a procedure commits partway through, the caller cannot roll back the entire operation as a single transaction.

Stored functions and triggers have different transaction control restrictions than procedures; do not copy procedure code verbatim into a function or trigger.

## 11. MySQL: Stored Functions

MySQL functions declare `RETURNS` with a type and must return a value:

```sql
DELIMITER //

CREATE FUNCTION demo_tax_amount(
    p_amount DECIMAL(12,2),
    p_rate DECIMAL(6,4)
)
RETURNS DECIMAL(12,2)
DETERMINISTIC
NO SQL
BEGIN
    RETURN ROUND(p_amount * p_rate, 2);
END//

DELIMITER ;
```

Use in a query:

```sql
SELECT demo_tax_amount(100.00, 0.1000);
```

### 11.1. DETERMINISTIC and data access declarations

Characteristics such as `DETERMINISTIC`, `NO SQL`, `READS SQL DATA`, or `MODIFIES SQL DATA` describe function behavior under the MySQL contract. Misdeclaring them can affect optimization, replication, or administration. Do not mark a function `DETERMINISTIC` if its output depends on time, session state, mutable tables, or external state.

### 11.2. Functions vs. procedures

A MySQL function returns a single value and can be used in expressions according to DBMS rules. It cannot be used like a procedure to return multiple result sets. Stored functions also have restrictions on statements, dynamic SQL, and transactions; verify against your exact MySQL version rather than assuming a function can do everything a procedure does.

## 12. MySQL: DECLARE HANDLER, SIGNAL, and RESIGNAL

MySQL uses `DECLARE ... HANDLER` to handle conditions:

```sql
DELIMITER //

CREATE PROCEDURE demo_insert_customer(
    IN p_tenant_id INT,
    IN p_email VARCHAR(320)
)
BEGIN
    DECLARE EXIT HANDLER FOR 1062
    BEGIN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Customer email already exists';
    END;

    INSERT INTO customers (tenant_id, email)
    VALUES (p_tenant_id, p_email);
END//

DELIMITER ;
```

Code `1062` is MySQL's common duplicate-key error number. You can also catch by SQLSTATE or a named condition.

### 12.1. CONTINUE and EXIT handlers

- `CONTINUE`: after the handler runs, execution continues at the next statement in the block according to MySQL rules.
- `EXIT`: terminates the block in which the handler is declared.
- Handlers can match SQLWARNING, NOT FOUND, SQLEXCEPTION, or specific conditions.

A cursor loop commonly uses `NOT FOUND` to mark the end of data:

```sql
DECLARE v_done BOOLEAN DEFAULT FALSE;
DECLARE v_id BIGINT;

DECLARE cur CURSOR FOR
    SELECT customer_id FROM customers;

DECLARE CONTINUE HANDLER FOR NOT FOUND
    SET v_done = TRUE;
```

In MySQL, declarations inside a block follow a strict order: variables/conditions before cursors, handlers after cursors; all `DECLARE` statements must appear at the top of the block before executable statements. Do not place `DECLARE` after INSERT/SELECT.

### 12.2. SIGNAL

`SIGNAL SQLSTATE '45000'` raises an application-defined error from a routine. You can set `MESSAGE_TEXT`, `MYSQL_ERRNO`, and related condition information.

Use SQLSTATE class `45` for user-defined exceptions per MySQL convention. Do not arbitrarily spoof system error codes.

### 12.3. RESIGNAL

Inside a handler, `RESIGNAL` re-raises the error currently being handled, optionally preserving or modifying certain properties. If you only log an error and still want the caller to know the operation failed, use `RESIGNAL` instead of silently continuing.

### 12.4. Handlers do not automatically roll back the whole transaction

`EXIT HANDLER` only controls execution flow. It does not imply that the transaction automatically rolls back according to business intent. If a handler runs `ROLLBACK`, verify whether the routine owns the transaction. Avoid rolling back a caller-managed transaction without a clear contract.

## 13. MySQL: Triggers

MySQL triggers are **FOR EACH ROW** triggers; there is no statement-level trigger equivalent to PostgreSQL or SQL Server in the standard table trigger model.

Example BEFORE INSERT normalizing email:

```sql
DELIMITER //

CREATE TRIGGER demo_customer_email_before_insert
BEFORE INSERT ON customers
FOR EACH ROW
BEGIN
    SET NEW.email = LOWER(TRIM(NEW.email));
END//

DELIMITER ;
```

`NEW` represents the row values about to be written. In BEFORE UPDATE you can read `OLD` and modify `NEW`. In DELETE only `OLD` exists.

### 13.1. OLD and NEW

| Event | OLD | NEW |
| --- | --- | --- |
| INSERT | No old row | Row about to be inserted |
| UPDATE | Row before update | Row after update |
| DELETE | Deleted row | No new row |

In MySQL, row-level triggers process each affected row of a statement. Updating 10,000 rows can fire the trigger 10,000 times.

### 13.2. AFTER INSERT audit

```sql
DELIMITER //

CREATE TRIGGER demo_customer_audit_after_insert
AFTER INSERT ON customers
FOR EACH ROW
BEGIN
    INSERT INTO customer_audit (
        tenant_id, customer_id, action_name, changed_at
    )
    VALUES (
        NEW.tenant_id, NEW.customer_id, 'INSERT', CURRENT_TIMESTAMP
    );
END//

DELIMITER ;
```

`customer_audit` is an assumed audit table. If the main table uses a transactional engine such as InnoDB, trigger changes generally belong to the statement's transaction; if the statement rolls back, the audit insert also rolls back. Non-transactional engines have different semantics, so verify the storage engine.

### 13.3. Cannot modify NEW in an AFTER trigger

In MySQL, `NEW.column` can be assigned in a BEFORE trigger; AFTER triggers cannot alter the already-written row. If you need to normalize a field prior to saving, use a BEFORE trigger or appropriate application/constraint logic.

### 13.4. Triggers cannot execute START TRANSACTION/COMMIT

MySQL triggers cannot use transaction-control statements such as `START TRANSACTION`, `COMMIT`, or `ROLLBACK`. A trigger runs within the context of the triggering statement and transaction. Do not design a trigger as an independent self-committing worker.

### 13.5. Restrictions on modifying the table currently used by the statement

MySQL restricts triggers and stored functions from modifying a table already being used by the statement that invoked the trigger. For instance, a trigger on `orders` generally cannot arbitrarily UPDATE `orders` itself; the DBMS may raise an error. Design logic to avoid self-modification loops and use BEFORE triggers to set `NEW` when appropriate.

## 14. SQL Server: T-SQL Stored Procedures

SQL Server procedures use `CREATE PROCEDURE`/`CREATE OR ALTER PROCEDURE` and are invoked with `EXEC`:

```sql
CREATE OR ALTER PROCEDURE dbo.DemoGetCustomerStatus
    @TenantId INT,
    @CustomerId BIGINT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT status
    FROM dbo.Customers
    WHERE tenant_id = @TenantId
      AND customer_id = @CustomerId;
END;
```

Call it:

```sql
EXEC dbo.DemoGetCustomerStatus
    @TenantId = 10,
    @CustomerId = 1;
```

`SET NOCOUNT ON` suppresses row-count messages per statement, which is helpful in multi-statement procedures. It does not change query results.

### 14.1. OUTPUT parameters

```sql
CREATE OR ALTER PROCEDURE dbo.DemoGetCustomerStatusOut
    @TenantId INT,
    @CustomerId BIGINT,
    @Status NVARCHAR(20) OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT @Status = status
    FROM dbo.Customers
    WHERE tenant_id = @TenantId
      AND customer_id = @CustomerId;
END;
```

Call it:

```sql
DECLARE @status NVARCHAR(20);

EXEC dbo.DemoGetCustomerStatusOut
    @TenantId = 10,
    @CustomerId = 1,
    @Status = @status OUTPUT;

SELECT @status;
```

If the SELECT returns no rows, the output variable may retain its prior value or NULL depending on initialization and assignment behavior. Initialize variables explicitly and define the “not found” contract.

### 14.2. RETURN status differs from OUTPUT data

SQL Server procedures use `RETURN integer` for control status codes; it is not a general mechanism for returning a data row. Use result sets or OUTPUT parameters for data, and RETURN codes for status per contract.

### 14.3. Procedures can return multiple result sets

A single procedure can run multiple SELECT statements; client drivers may have to iterate through multiple result sets and update counts. Never design an API where the caller does not know the order and schema of each result set.

## 15. SQL Server: Functions

SQL Server offers several function types:
- Scalar-valued functions return a single value.
- Inline table-valued functions return a query table expression.
- Multi-statement table-valued functions build a result set via a table variable.

Scalar function:

```sql
CREATE OR ALTER FUNCTION dbo.DemoTaxAmount
(
    @Amount DECIMAL(12,2),
    @Rate DECIMAL(6,4)
)
RETURNS DECIMAL(12,2)
AS
BEGIN
    RETURN ROUND(@Amount * @Rate, 2);
END;
```

Use it:

```sql
SELECT dbo.DemoTaxAmount(100.00, 0.1000);
```

Inline table-valued function:

```sql
CREATE OR ALTER FUNCTION dbo.DemoCustomerOrders
(
    @TenantId INT,
    @CustomerId BIGINT
)
RETURNS TABLE
AS
RETURN
(
    SELECT order_id, status, total
    FROM dbo.Orders
    WHERE tenant_id = @TenantId
      AND customer_id = @CustomerId
);
```

Use it:

```sql
SELECT *
FROM dbo.DemoCustomerOrders(10, 1);
```

### 15.1. Functions have side-effect restrictions

T-SQL user-defined functions are restricted compared to stored procedures. Do not use a function as a procedure to control transactions or arbitrarily modify data. Specific restrictions depend on the function type and SQL Server version. For multi-step write operations, a procedure is usually the better abstraction.

### 15.2. Scalar UDFs and performance

A scalar UDF invoked per row can introduce substantial overhead in certain versions and execution plans. SQL Server supports scalar UDF inlining under specific conditions on supported versions, though not every function qualifies for inlining. Inspect the actual execution plan and workload rather than assuming a function always optimizes down to an inline expression.

## 16. SQL Server: TRY...CATCH, THROW, and Transaction State

Example error-handling procedure:

```sql
CREATE OR ALTER PROCEDURE dbo.DemoCreateCustomer
    @TenantId INT,
    @Email NVARCHAR(320)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    BEGIN TRY
        BEGIN TRANSACTION;

        INSERT INTO dbo.Customers (tenant_id, email)
        VALUES (@TenantId, @Email);

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF XACT_STATE() <> 0
            ROLLBACK TRANSACTION;

        THROW;
    END CATCH
END;
```

This illustrates a procedure that explicitly owns its transaction. In systems with an outer transaction, a procedure should not arbitrarily roll back the caller's entire transaction. Define ownership/nesting rules clearly and use savepoints when appropriate.

### 16.1. TRY/CATCH does not catch every error type

`TRY...CATCH` catches many runtime errors within the same execution scope, but it does not catch all compile/parse errors or errors that terminate the session. High-severity errors can sever the connection. Never treat CATCH as an absolute protective boundary.

### 16.2. XACT_STATE()

- `1`: an active transaction exists and is committable.
- `-1`: an uncommittable transaction exists; it can only be read or rolled back completely.
- `0`: no active transaction exists.

`@@TRANCOUNT` reports nesting depth, not whether the transaction is still committable. Inside CATCH, check `XACT_STATE()` when deciding whether to roll back.

### 16.3. THROW and RAISERROR

`THROW` is the modern way to raise an error or rethrow a caught error, preserving the original error information when used with no arguments inside CATCH. `RAISERROR` is an older mechanism with different behavior, retained for compatibility. Never use `PRINT` for error handling because it does not raise a structured error to the caller.

### 16.4. XACT_ABORT

`SET XACT_ABORT ON` causes many runtime errors to terminate and roll back the transaction according to SQL Server semantics. It is useful in many write procedures, though you must understand its interaction with distributed transactions, errors, and TRY/CATCH. Do not add it blindly to every routine.

## 17. SQL Server: Statement-Level Triggers with inserted/deleted

SQL Server DML triggers are **statement-level**, not row-level. An UPDATE affecting 1,000 rows fires the trigger once; old and new rows are exposed via pseudo-tables:
- `deleted`: prior versions of rows for UPDATE, or deleted rows for DELETE.
- `inserted`: new rows for INSERT, or new versions of rows for UPDATE.

Example multi-row audit:

```sql
CREATE OR ALTER TRIGGER dbo.trg_OrderStatusAudit
ON dbo.Orders
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.OrderAudit (
        tenant_id, order_id, old_status, new_status, changed_at
    )
    SELECT
        i.tenant_id,
        i.order_id,
        d.status,
        i.status,
        SYSUTCDATETIME()
    FROM inserted AS i
    JOIN deleted AS d
      ON d.tenant_id = i.tenant_id
     AND d.order_id = i.order_id
    WHERE d.status <> i.status
       OR (d.status IS NULL AND i.status IS NOT NULL)
       OR (d.status IS NOT NULL AND i.status IS NULL);
END;
```

The trigger processes the entire `inserted`/`deleted` sets and never assumes only one row was modified.

### 17.1. Common bug: SELECTing a single row from inserted

Broken pattern:

```sql
DECLARE @order_id BIGINT;
SELECT @order_id = order_id FROM inserted;
```

If a statement updates multiple rows, the variable retains only one value from the set per assignment rules, ignoring all other rows. Use set-based INSERT...SELECT/JOIN operations against `inserted`/`deleted`.

### 17.2. AFTER and INSTEAD OF

- `AFTER`: executes after the DML operation and constraint checks.
- `INSTEAD OF`: replaces the INSERT/UPDATE/DELETE operation on a table or view in supported scenarios; the trigger itself must implement the intended write logic.

A view can use an `INSTEAD OF` trigger to map writes onto multiple underlying tables. Ensure the trigger properly handles multi-row operations and concurrency.

### 17.3. Triggers can fire other triggers

DML inside a trigger can fire triggers on other tables. SQL Server provides settings for nested and recursive triggers. Avoid hard-to-trace trigger chains, loops, and undocumented side effects.

### 17.4. UPDATE(column) does not prove the value changed

The `UPDATE(status)` function inside a trigger only indicates that the column was targeted by the statement, not that the new value differs from the old value. Compare `inserted.status` against `deleted.status` with NULL-safe semantics when auditing actual value changes.

## 18. Oracle: PL/SQL Procedures and Functions

Oracle uses PL/SQL. Procedure:

```sql
CREATE OR REPLACE PROCEDURE demo_block_customer (
    p_tenant_id IN NUMBER,
    p_customer_id IN NUMBER
)
AS
BEGIN
    UPDATE customers
    SET status = 'BLOCKED'
    WHERE tenant_id = p_tenant_id
      AND customer_id = p_customer_id;

    IF SQL%ROWCOUNT = 0 THEN
        RAISE_APPLICATION_ERROR(-20001, 'Customer not found');
    END IF;
END;
/
```

Call it:

```sql
BEGIN
    demo_block_customer(10, 1);
END;
/
```

Function:

```sql
CREATE OR REPLACE FUNCTION demo_paid_total (
    p_tenant_id IN NUMBER,
    p_customer_id IN NUMBER
)
RETURN NUMBER
AS
    v_total NUMBER(12,2);
BEGIN
    SELECT NVL(SUM(total), 0)
    INTO v_total
    FROM orders
    WHERE tenant_id = p_tenant_id
      AND customer_id = p_customer_id
      AND status = 'PAID';

    RETURN v_total;
END;
/
```

Use it:

```sql
SELECT demo_paid_total(10, 1)
FROM dual;
```

### 18.1. IN, OUT, and IN OUT

PL/SQL parameter modes:
- `IN`: read-only value passed by the caller.
- `OUT`: assigned by the procedure/function to return a value.
- `IN OUT`: passes an initial value in and returns the modified value.

Declared types, precisions, and modes must match the contract. If the caller uses JDBC, binding OUT parameters depends on the Oracle driver and data type.

### 18.2. Packages

Oracle packages group related procedures, functions, cursors/types, and variables under a namespace:
- Package specification exposes the public API.
- Package body contains the implementation.

Packages help organize large database APIs and encapsulate implementation details. Package state can persist across a session, so be careful with connection pool session reuse and unintended state leakage between requests.

## 19. Oracle: Exception Handling

PL/SQL includes an `EXCEPTION` section:

```sql
CREATE OR REPLACE PROCEDURE demo_find_customer (
    p_tenant_id IN NUMBER,
    p_customer_id IN NUMBER
)
AS
    v_email VARCHAR2(320);
BEGIN
    SELECT email
    INTO v_email
    FROM customers
    WHERE tenant_id = p_tenant_id
      AND customer_id = p_customer_id;

    DBMS_OUTPUT.PUT_LINE(v_email);

EXCEPTION
    WHEN NO_DATA_FOUND THEN
        RAISE_APPLICATION_ERROR(-20002, 'Customer not found');

    WHEN TOO_MANY_ROWS THEN
        RAISE_APPLICATION_ERROR(-20003, 'Expected one customer');

    WHEN OTHERS THEN
        RAISE;
END;
/
```

### 19.1. Common exceptions

- `NO_DATA_FOUND`: SELECT INTO returns no rows.
- `TOO_MANY_ROWS`: SELECT INTO returns more than one row.
- `DUP_VAL_ON_INDEX`: unique/index violation.
- `ZERO_DIVIDE`: division by zero.
- `VALUE_ERROR`: conversion, length, or value error.
- `OTHERS`: all other errors.

`WHEN OTHERS THEN RAISE;` re-raises the original exception. If you only log the error without raising, the caller may assume the routine succeeded.

### 19.2. RAISE_APPLICATION_ERROR

Oracle reserves application error numbers in the range `-20000` to `-20999` via `RAISE_APPLICATION_ERROR`. Use stable error codes so clients/services can classify business errors. Never send stack traces or sensitive internal details to callers.

### 19.3. SQLCODE and SQLERRM

Inside an exception handler, `SQLCODE` and `SQLERRM` provide the current error code and message. You can log them internally and then re-raise. Avoid writing sensitive payloads or credentials to audit or error tables.

### 19.4. Exceptions do not automatically roll back the entire transaction

PL/SQL exception handlers govern control flow; the caller still determines transaction commit/rollback. If an exception propagates to the host, statement/transaction behavior also depends on the caller, driver, and transaction scope. Never assume catching an exception rolls back all preceding work.

## 20. Oracle: Triggers

Oracle supports triggers at multiple levels:
- Statement-level.
- Row-level (`FOR EACH ROW`).
- BEFORE/AFTER.
- INSTEAD OF on views.
- Compound triggers in applicable cases.
- Triggers on certain DDL and database events.

Example row-level audit:

```sql
CREATE OR REPLACE TRIGGER demo_order_status_audit
AFTER UPDATE OF status ON orders
FOR EACH ROW
WHEN (OLD.status <> NEW.status)
BEGIN
    INSERT INTO order_audit (
        tenant_id,
        order_id,
        old_status,
        new_status,
        changed_at
    )
    VALUES (
        :NEW.tenant_id,
        :NEW.order_id,
        :OLD.status,
        :NEW.status,
        SYSTIMESTAMP
    );
END;
/
```

In Oracle triggers:
- `:OLD` and `:NEW` reference old/new row values in row-level triggers.
- `:NEW` can be modified in BEFORE row triggers according to rules.
- `:OLD` cannot be assigned.
- Statement-level triggers do not use row pseudorecords the way row-level triggers do.

### 20.1. Mutating table error

Oracle restricts a row-level trigger from querying or modifying the very table currently being changed by the triggering statement in certain scenarios; this is commonly known as the **mutating table error** (`ORA-04091`). This relates to read consistency while a statement is still mid-execution.

Solutions depend on the problem:
- Use statement-level logic if sufficient.
- Use a compound trigger to collect row data in the row section and process it after the statement.
- Use constraints or an alternative schema design.
- Move the logic to a procedure or application layer where appropriate.

Do not try to bypass the error with out-of-transaction side effects that break correctness.

### 20.2. Compound triggers

A compound trigger allows multiple timing points of a single trigger to share PL/SQL state for the duration of a statement. It is useful when collecting row keys during AFTER EACH ROW and then performing set-based work in AFTER STATEMENT, avoiding queries against a mutating table inside a row trigger.

Syntax and timing sections depend on the trigger event; verify against your Oracle version. This is an advanced feature and is unnecessary for simple single-row auditing.

### 20.3. Triggers should not COMMIT on their own

Standard Oracle triggers run inside the triggering statement's transaction. Never commit the caller's transaction from a trigger. `PRAGMA AUTONOMOUS_TRANSACTION` lets a routine or trigger use an independent transaction where supported, but it can easily record audit entries for a change whose main transaction later rolls back. Use autonomous transactions only when business requirements explicitly demand independent logging and you understand the consequences.

## 21. SQLite: Triggers Supported, No Native Stored Procedures

SQLite does not provide stored procedures stored inside the database in the PostgreSQL/MySQL/SQL Server/Oracle model. Applications can:
- Register user-defined functions (UDFs) per connection.
- Use prepared statements.
- Create SQL triggers.
- Keep multi-step business logic in application transactions/services.

Example audit trigger:

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    email TEXT NOT NULL
);

CREATE TABLE customer_audit (
    audit_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    action_name TEXT NOT NULL,
    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TRIGGER customer_after_insert
AFTER INSERT ON customers
FOR EACH ROW
BEGIN
    INSERT INTO customer_audit (customer_id, action_name)
    VALUES (NEW.customer_id, 'INSERT');
END;
```

SQLite triggers are **row-level**. A multi-row INSERT fires the trigger once per row.

### 21.1. OLD and NEW in SQLite

| Event | OLD | NEW |
| --- | --- | --- |
| INSERT | Unavailable | Available |
| UPDATE | Available | Available |
| DELETE | Available | Unavailable |

Trigger bodies can contain SQL statements permitted by SQLite grammar. There is no statement-level trigger equivalent to PostgreSQL or SQL Server.

### 21.2. RAISE in triggers

SQLite supports `RAISE()` inside triggers to control errors:

```sql
CREATE TRIGGER prevent_negative_amount
BEFORE INSERT ON payments
FOR EACH ROW
WHEN NEW.amount < 0
BEGIN
    SELECT RAISE(ABORT, 'amount must be non-negative');
END;
```

Common behaviors:
- `RAISE(ABORT, message)`: aborts the current statement with a constraint error.
- `RAISE(FAIL, message)`: raises an error, but differs from ABORT regarding prior changes already applied within the statement.
- `RAISE(ROLLBACK, message)`: rolls back the current transaction.
- `RAISE(IGNORE)`: skips the rest of the trigger/statement per SQLite rules without raising a normal error.

Choose the behavior carefully; `FAIL` and `ABORT` are not synonymous. Check your SQLite version because support for passing expressions as the message varies across versions.

### 21.3. User-defined functions are not stored functions

Python/C/JavaScript applications can register functions on a SQLite connection. Such functions belong to the runtime/connection rather than being standalone routines saved in the database file for every client. Each connection must register the UDF via its driver API.

## 22. Trigger Timing and Granularity: Comparison

| DBMS | Row-level | Statement-level | Before/After | INSTEAD OF |
| --- | --- | --- | --- | --- |
| PostgreSQL | Yes | Yes | Yes | Yes, especially views |
| MySQL | Yes | No equivalent table-level statement trigger | Yes | No SQL Server-style trigger model |
| SQL Server | No row-level; statement-level using inserted/deleted sets | Yes | AFTER/INSTEAD OF | Yes |
| Oracle | Yes | Yes | Yes | Yes on views |
| SQLite | Yes | No | BEFORE/AFTER | No general equivalent mechanism |

This table summarizes common models and does not replace version-specific documentation. Several DBMSs also support DDL/database-event triggers or specialized trigger types.

## 23. Trigger Recursion, Cascades, and Side Effects

A trigger can perform DML on another table, firing another trigger. A trigger can also update its own source table, causing recursion depending on DBMS and configuration. Foreign key cascades can trigger related operations according to engine semantics.

### 23.1. Side-effect diagram

```text
UPDATE orders
    |
    v
order status trigger
    |
    +--> INSERT order_audit
    |        |
    |        v
    |    audit trigger?
    |
    +--> UPDATE customer_stats
             |
             v
         customer_stats trigger
```

If chains of side effects go uncontrolled, a simple operation can trigger many hidden SQL statements and nested triggers.

### 23.2. Avoiding infinite trigger recursion

Preventive measures:
- Avoid updating the same table again when modifying `NEW` in a BEFORE trigger suffices.
- Write only when values actually change.
- Set explicit guard conditions in triggers.
- Avoid two triggers mutating each other's tables in a cycle.
- Understand DBMS recursion and nested-trigger settings.
- Write tests for multi-row updates and cascades.
- Keep trigger logic small and observable.

Do not rely on a session/global “trigger running” flag for logic locking if connection pooling or nested invocations can leak state.

### 23.3. Trigger ordering

Multiple triggers on the same timing and event may execute in an order governed by DBMS rules and configuration. Never rely on trigger creation order unless the engine guarantees it. If two behaviors require a strict sequence, merge them into a single ordered routine/trigger or use supported engine ordering features and test them.

### 23.4. Audit triggers and transactions

When audit rows are written inside the same transaction:
- When the main DML commits, the audit row commits.
- When the main DML rolls back, the audit row rolls back.

This is usually the desired behavior for data-change auditing. If an audit entry must survive even when a transaction fails, that is a separate requirement needing independent logging design; never adopt autonomous transactions thoughtlessly.

### 23.5. Never call external services from triggers

Triggers should perform database changes with clear transaction semantics. Calling HTTP endpoints, sending emails, or publishing messages directly from a trigger risks:
- The message succeeds while the transaction rolls back.
- The transaction commits while the network call fails.
- The trigger holds database locks while waiting on remote services.
- Retries cause duplicate deliveries.

A better pattern is the **transactional outbox**: the trigger, procedure, or application writes an outbox row in the same transaction, and a separate worker publishes it after commit with retry and idempotency.

## 24. Transaction Ownership and Error Handling

Before writing a routine, clarify:
- Does the caller start the transaction or does the routine?
- Is the routine allowed to commit?
- When a step fails, what scope gets rolled back?
- Does the handler rethrow?
- Which errors should be retried?
- Can the routine be called inside a larger transaction?

### 24.1. Application-owned transactions

A common pattern:
1. The service starts a transaction.
2. It calls a procedure or runs multiple SQL statements.
3. On success, it commits.
4. On failure, it rolls back and propagates the error.
5. It sends a success response only after commit.

Keeping procedures free of `COMMIT` lets callers compose multiple operations inside one broader transaction.

### 24.2. Routine-owned transactions

If a procedure manages its own transaction, the contract must specify:
- Callers must not wrap it in a conflicting transaction.
- Exactly where the procedure commits.
- How far mid-procedure errors roll back.
- How callers handle partial outcomes.

Nested transaction behavior varies across DBMSs. In SQL Server, nested `BEGIN TRAN` mainly increments `@@TRANCOUNT` rather than creating independent nested transactions; savepoints have distinct semantics. PostgreSQL savepoints/subtransactions and Oracle/MySQL transaction rules also differ. Never assume every nested `BEGIN` starts an independent transaction.

### 24.3. Savepoints for recoverable parts

An individual step may fail while the caller still wants to continue other work. You can use `SAVEPOINT` if the DBMS, driver, and transaction state support it:

```sql
BEGIN;

INSERT INTO demo_routine_customers (tenant_id, email)
VALUES (10, 'new-one@example.com');

SAVEPOINT optional_step;

-- An optional operation that may fail.
INSERT INTO demo_routine_customers (tenant_id, email)
VALUES (10, 'an@example.com');

-- On error handled by application:
ROLLBACK TO SAVEPOINT optional_step;

COMMIT;
```

This illustrates a scenario requiring error control from the client or an appropriate PL block; once a statement fails in PostgreSQL, the transaction stays in an aborted state until rolled back to a savepoint. Do not execute the entire sequence in an unhandled client script expecting subsequent statements to run.

### 24.4. Do not retry every exception

Transient errors such as serialization failures or deadlocks can be retried after rolling back the entire transaction and re-executing the whole unit of work. Never retry:
- Validation errors.
- Business-meaningful unique conflicts.
- Permission denied errors.
- Syntax errors.
- Data conversion errors.

Retries must enforce limits, backoff, and idempotency. Never retry a single statement in the middle of an already-aborted transaction.

## 25. Error Contract Between Database and Application

A well-designed routine defines possible errors and their semantics.

| Error group | Example | Typical handling |
| --- | --- | --- |
| Validation/business | Negative amount, invalid status | Return client/4xx error |
| Not found | Missing customer | 404 or business result per contract |
| Conflict | Duplicate email, version mismatch | 409 or idempotent handling |
| Authorization | Missing tenant/object access | 403/404 per policy |
| Transient concurrency | Deadlock, serialization failure | Roll back and retry with limit |
| Resource timeout | Statement timeout | Cancel, clean up, report retryability per context |
| Infrastructure | Connection lost | Do not assume commit outcome |
| Internal bug | Unexpected exception | Log with correlation ID, return generic error |

### 25.1. Do not expose raw SQL errors to end users

Raw error messages can reveal:
- Internal table and column names.
- SQL fragments.
- Data values.
- Schema names.
- Constraint details.
- Stack traces or environment information.

Log details internally under access control; return appropriate error codes/messages externally without leaking internal details.

### 25.2. Preserve SQLSTATE/vendor codes

Applications should classify errors using SQLSTATE or vendor error codes provided by the driver, rather than matching message text that varies by locale or version. For example, PostgreSQL unique violation uses SQLSTATE `23505`; other DBMSs have their own codes.

### 25.3. Propagate errors after logging

Handlers should log and then `RAISE`/`RESIGNAL`/`THROW`/`RAISE;` according to dialect whenever the caller needs to know the operation failed. Do not convert every failure into a default value such as 0 or NULL.

## 26. Security: Routine Execution Privileges

Stored routines and triggers can run under privileges different from the caller's. This is both powerful and dangerous.

### 26.1. PostgreSQL SECURITY INVOKER/DEFINER

Functions run with invoker privileges by default; `SECURITY DEFINER` executes with the owner's privileges. When using DEFINER:
- Pin/control `search_path`.
- Schema-qualify sensitive objects.
- Restrict owner privileges.
- Validate inputs and authorization.
- Avoid dynamic SQL constructed from input.
- `GRANT EXECUTE` only to required roles.

`SECURITY DEFINER` can open privilege-escalation paths if object resolution, `search_path`, or dynamic SQL is unsafe.

### 26.2. MySQL SQL SECURITY

MySQL routines and views support `SQL SECURITY DEFINER` or `INVOKER` per object and syntax. Manage definer accounts carefully, as routine privileges may exceed the caller's. Do not grant broad EXECUTE privileges on sensitive routines without proper authorization checks.

### 26.3. SQL Server EXECUTE AS and module signing

SQL Server supports `EXECUTE AS` and module signing/certificates to grant scoped execution rights. Understand ownership chaining, execution context, and caller permissions. Avoid granting `db_owner` simply to make a procedure run.

### 26.4. Oracle AUTHID

Oracle PL/SQL provides `AUTHID DEFINER` and `AUTHID CURRENT_USER` to control definer vs. invoker execution rights in the appropriate context. High-privilege packages/procedures require narrow APIs, least-privilege grants, and strict input validation.

### 26.5. SQLite

SQLite database files rely heavily on filesystem and process permissions. Triggers and UDFs run inside the application process; control who can access the file and which UDFs are registered. Do not treat triggers inside a SQLite file as a security boundary against users who can modify the file.

## 27. Routines and SQL Injection

Stored routines are not automatically immune to SQL injection. Risk arises whenever dynamic SQL is built through string concatenation.

Unsafe:
```text
sql = "SELECT ... WHERE email = '" + p_email + "'"
EXECUTE sql
```

Safer:
- PostgreSQL: `EXECUTE ... USING`.
- MySQL: prepared statements/parameter binding per API; avoid raw concatenation and understand stored program limitations.
- SQL Server: `sp_executesql` with parameters.
- Oracle: `EXECUTE IMMEDIATE ... USING`.
- Application: driver parameter binding.

Dynamic identifiers still require allowlisting or dedicated quoting; bound values cannot substitute for table or column names.

### 27.1. Do not use routines to mask arbitrary dynamic SQL

An endpoint calling `CALL do_anything(user_supplied_sql)` is not safe simply because the caller used a prepared statement to invoke the procedure. Dangerous raw SQL can still execute inside the routine. Control dynamic SQL wherever it is constructed.

## 28. Triggers and Multi-Row Data

A common mistake is writing triggers assuming a statement touches only a single row. Yet applications can execute:

```sql
UPDATE demo_routine_orders
SET status = 'CANCELED'
WHERE tenant_id = 10
  AND status = 'PENDING';
```

This statement can modify many rows at once.

Understand each DBMS's model:
- PostgreSQL/MySQL/Oracle row triggers run once per row.
- PostgreSQL/Oracle also offer statement-level triggers.
- SQL Server triggers execute per statement over `inserted`/`deleted` sets.
- SQLite triggers run per row.

### 28.1. Performance impact

A row trigger executing one audit INSERT per row can generate massive internal DML volume. This is not inherently wrong, but it must be measured. When a DBMS supports statement transition tables or inserted sets, you can write audits in bulk.

### 28.2. Semantic impact

If a trigger skips rows by returning NULL (PostgreSQL BEFORE row) or modifies `NEW`, the number of written rows can differ from what the application sent. Applications should account for actual affected row counts and outcomes.

### 28.3. Do not rely on trigger row processing order

Row processing order must never be treated as business ordering. If business sequence or order matters, represent it explicitly via columns and `ORDER BY` queries rather than depending on which row a trigger processes first.

## 29. Testing Routines and Triggers

Routines and triggers require integration tests against a real DBMS, not just mocked repositories.

### 29.1. Testing the routine contract

- Valid parameters.
- Row not found.
- Multiple rows when one is expected.
- Unique/FK/CHECK violations.
- NULL and boundary values.
- Caller privileges.
- Result set / output parameter schema accuracy.
- Stable error codes / SQLSTATEs per contract.

### 29.2. Testing the trigger contract

- Single-row INSERT.
- Multi-row INSERT.
- UPDATE that leaves values unchanged.
- UPDATE that changes values.
- DELETE.
- Parent without children.
- Trigger chains/cascades.
- Transaction rollback.
- Multi-tenant keys.
- No unintended recursion.

### 29.3. Testing rollback

In an integration test:
1. Start a transaction.
2. Execute the operation that fires the trigger.
3. Verify both main and audit rows exist inside the transaction.
4. Roll back.
5. Verify neither exists afterward (when sharing a transaction / transactional engine).

Do not verify rollback simply by querying within the same aborted transaction; roll back and query again on a valid transaction/connection.

### 29.4. Testing errors and rethrows

Trigger an intentional error and confirm:
- Does the handler catch the right error?
- Does the caller receive the expected error code?
- Is the transaction still usable or aborted?
- Was the rollback scope correct?
- Does the log include a correlation ID?
- Is sensitive data omitted from leaks?

### 29.5. Testing concurrency

Two sessions simultaneously create or update the same resource:
- Does the unique constraint protect consistency?
- Does the audit trigger capture each change properly?
- Can deadlocks occur?
- Are retries idempotent?
- Does a stock-checking procedure have a race condition?

A `SELECT stock; IF stock > 0 THEN UPDATE` procedure can fail when two sessions read the same stock concurrently. Use atomic UPDATEs, proper locking, or appropriate isolation rather than merely placing the logic inside a procedure.

## 30. Observability and Operations

Routines and triggers execute SQL that the application does not invoke statement by statement. Ensure visibility into:
- Routine name and version/migration.
- Query/statement count.
- Duration and rows affected.
- Error code/SQLSTATE.
- Trigger side effects.
- Transaction age/rollback.
- Deadlock/lock waits.
- Execution plans of SQL inside routines.
- Caller/request/job correlation IDs where available.

### 30.1. Logging inside triggers

Avoid logging full row payloads to audit/log tables unnecessarily. Select meaningful changed columns, mask sensitive fields, and bound storage growth. Audit tables need retention policies, indexes, and dedicated access controls.

### 30.2. Schema changes to routines

When modifying procedures, functions, or triggers:
- Use versioned migrations.
- Check dependencies.
- Deploy compatibly with the currently running application version.
- Avoid partial rollouts where the app invokes a signature that does not yet exist.
- Test forward and rollback migrations.
- Verify execute permissions and owner/definer settings after migration.

### 30.3. Triggers become hidden logic without documentation

A table with five triggers that each call other routines turns a simple UPDATE into a mystery. Maintain a catalog/documentation covering:
- Event/timing.
- Table/view.
- Routine function/procedure.
- Side effects.
- Transaction behavior.
- Owner/security.
- Firing conditions.
- Owning team/contact.

## 31. Exception Handling Comparison Table

| DBMS | Primary mechanism | Raising application errors | Re-raising |
| --- | --- | --- | --- |
| PostgreSQL | `EXCEPTION WHEN ...` in PL/pgSQL | `RAISE EXCEPTION` | `RAISE;` |
| MySQL | `DECLARE HANDLER` | `SIGNAL SQLSTATE` | `RESIGNAL` |
| SQL Server | `TRY...CATCH` | `THROW`/`RAISERROR` | `THROW;` inside CATCH |
| Oracle | `EXCEPTION WHEN ...` | `RAISE_APPLICATION_ERROR` or `RAISE` | `RAISE;` |
| SQLite | Error codes/driver exceptions; trigger `RAISE()` | `RAISE(ABORT/FAIL/ROLLBACK, ...)` in triggers | Application decides rollback/rethrow |

Function names and syntax differ, while the design goal remains similar: callers must distinguish business errors, data errors, transient errors, and system failures.

## 32. Common Anti-Patterns

| Anti-pattern | Consequence | Better alternative |
| --- | --- | --- |
| Replacing all business services with triggers | Hidden logic, hard to trace | Restrict triggers to clear invariants/data reactions |
| Wrapping a single simple SELECT in a procedure | Unnecessary abstraction | Direct SQL or an appropriate view/function |
| Functions with hidden side effects | Surprising behavior inside SELECT | Procedures/services for commands |
| Swallowing all exceptions | Caller assumes success | Catch specific errors, rethrow unexpected ones |
| Returning NULL for every failure | Loses distinction between not found and failure | Explicit error contract |
| Trigger assuming single-row input | Breaks on multi-row DML | Set-based/row-aware logic |
| SQL Server trigger SELECTing one row from inserted | Drops other affected rows | Join/insert-select from inserted/deleted |
| MySQL trigger attempting COMMIT | Invalid operation | Caller owns the transaction |
| Oracle row trigger querying mutating table | ORA-04091 | Compound or statement-level redesign |
| PostgreSQL using lastval for ID when trigger hits another sequence | May return wrong sequence value | `RETURNING` |
| Trigger calling HTTP/email directly | Side effects drift from transaction outcome | Transactional outbox |
| Trigger updating its own source table | Recursion/loops | BEFORE `NEW` modification or redesign |
| Multiple triggers relying on unguaranteed order | Unpredictable outcomes | Merge logic or use supported ordering |
| Procedure unexpectedly calling COMMIT | Caller cannot roll back the full unit | Explicit transaction ownership |
| Retrying all error types | Duplicate side effects, load spikes | Separate transient vs. permanent errors |
| Retrying a statement inside an aborted transaction | Continued failures | Roll back transaction and retry whole unit |
| Building dynamic SQL via concatenation | SQL injection | Bind values + allowlist identifiers |
| Overly broad SECURITY DEFINER/DEFINER | Privilege escalation | Least privilege, review `search_path`/owner |
| Logging full rows in audit tables | PII leakage and storage bloat | Select columns, redaction, retention |
| Failing to test multi-row trigger execution | Bugs appear only on bulk updates | Set-based integration tests |
| Using triggers to maintain easily computed counts | Concurrency/consistency complexity | Suitable aggregate/query/materialized strategy |

## 33. Workflow for Designing a Routine or Trigger

### Step 1 — Write the contract

Example `create_order`:
- Input: tenant, customer, item list.
- Output: order ID.
- Conditions: active customer, valid items, non-negative total.
- Side effects: order, order lines, outbox event.
- Errors: missing customer, invalid item, conflict.
- Transaction: caller-owned.
- Idempotency: unique request key.

### Step 2 — Consider constraints first

Place `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`, and `NOT NULL` in the schema. Never replace an available constraint with a trigger when a constraint can enforce the rule.

### Step 3 — Choose procedure vs. application service

If logic requires multiple statements close to the data, a routine may fit well. If the workflow coordinates multiple external services, orchestration usually belongs in an application or job worker. Never put HTTP calls, email, or payment gateways inside triggers.

### Step 4 — Use triggers only when every writer must comply

Examples include auditing status changes or normalizing data across all write paths. Keep triggers small, and specify timing, row/statement granularity, and multi-row semantics clearly.

### Step 5 — Define the error contract

Distinguish between:
- Not found.
- Duplicate/conflict.
- Invalid state.
- Transient concurrency.
- Permission.
- Infrastructure/internal errors.

Pick SQLSTATE/vendor codes and map them cleanly in the application.

### Step 6 — Identify the transaction owner

Never commit or roll back arbitrarily. Specify whether a procedure is allowed to manage transactions; ordinary triggers run inside the triggering statement's transaction.

### Step 7 — Review security

Check EXECUTE grants, definer/invoker mode, owner, `search_path`, dynamic SQL, tenant scope, and secrets/logging.

### Step 8 — Test on the target DBMS

Test multi-row DML, trigger chains, rollbacks, exceptions, concurrency, driver result sets, and migrations.

### Step 9 — Measure and observe

Track query counts, duration, affected rows, locks, plans, trigger overhead, and transaction lifetime.

## 34. Practice Exercises

PostgreSQL exercises use the `demo_routine_*` tables from Section 2 within the same session. MySQL, SQL Server, Oracle, and SQLite exercises require their respective databases; do not run one dialect on another DBMS.

### Exercise 1 — Constraint or trigger?
An amount column must never be negative. Compare a CHECK constraint against a BEFORE trigger. Why is a constraint usually the clearer choice?

### Exercise 2 — Stored procedure
Write a PostgreSQL procedure taking tenant_id/customer_id and setting customer status to BLOCKED. Raise an error with an error code if the customer does not exist.

### Exercise 3 — Scalar function
Write a function returning total PAID orders per customer. Use COALESCE so customers with no orders return 0.

### Exercise 4 — Set-returning function
Write a `RETURNS TABLE` function listing a customer's orders. Query it in a FROM clause and verify ordering.

### Exercise 5 — SELECT INTO STRICT
Write a PL/pgSQL function using INTO STRICT to look up an email by key. Test zero rows and multiple rows; distinguish NO_DATA_FOUND/TOO_MANY_ROWS.

### Exercise 6 — PostgreSQL exceptions
Catch `unique_violation` when creating a customer and raise a business error. Explain SQLSTATE and why you should not catch `OTHERS` and return NULL.

### Exercise 7 — GET STACKED DIAGNOSTICS
Write an exception handler reading RETURNED_SQLSTATE and MESSAGE_TEXT, logging safely, and re-raising with `RAISE`.

### Exercise 8 — Subtransactions
Create a nested PL/pgSQL block with an exception handler. Trigger a duplicate INSERT inside the inner block and let the outer handler continue. Identify which changes roll back locally.

### Exercise 9 — Procedure transaction control
Write a PostgreSQL procedure example using COMMIT and verify which CALL contexts allow it. Explain why you cannot commit inside a function.

### Exercise 10 — BEFORE trigger
Write a trigger normalizing email via lower/trim. Compare BEFORE vs. AFTER and explain `RETURN NEW`.

### Exercise 11 — AFTER audit trigger
Write a trigger recording old_status/new_status when order status changes. Use `IS DISTINCT FROM` to handle NULL correctly.

### Exercise 12 — Row vs. statement
An UPDATE modifies 5,000 rows. Compare how many times a row trigger and a statement trigger fire in PostgreSQL/MySQL/SQL Server.

### Exercise 13 — Transition tables
Write a PostgreSQL `AFTER UPDATE FOR EACH STATEMENT` trigger using OLD TABLE/NEW TABLE to audit multiple rows. Explain applicability limits.

### Exercise 14 — MySQL procedure OUT
Write a procedure accepting tenant/customer and returning status via an OUT parameter. Invoke it using a session variable.

### Exercise 15 — MySQL DECLARE HANDLER
Write an EXIT HANDLER catching duplicate key errors and raising `SIGNAL SQLSTATE '45000'`. When should you use `RESIGNAL`?

### Exercise 16 — MySQL cursor loop
Write a cursor reading customer IDs using `CONTINUE HANDLER FOR NOT FOUND` and a done flag. Why must all `DECLARE` statements sit at the top of the block?

### Exercise 17 — MySQL triggers
Write a BEFORE INSERT trigger normalizing email and an AFTER INSERT trigger recording audit rows. Why do MySQL table triggers only run `FOR EACH ROW`?

### Exercise 18 — SQL Server procedures
Write a procedure with input and output parameters. Distinguish OUTPUT data from RETURN status codes.

### Exercise 19 — SQL Server TRY/CATCH
Write a procedure using XACT_ABORT, BEGIN TRAN, TRY/CATCH, XACT_STATE, and THROW. Determine when rollback occurs.

### Exercise 20 — SQL Server multi-row trigger
Write an AFTER UPDATE trigger auditing all rows from `inserted`/`deleted`. Why is SELECTing into a scalar variable from `inserted` broken?

### Exercise 21 — SQL Server UPDATE(column)
Explain why `UPDATE(status)` does not prove that status actually changed. Write an old/new comparison that handles NULL properly.

### Exercise 22 — Oracle procedures/functions
Write a procedure updating a customer and a function returning order totals. Use `SQL%ROWCOUNT` to check affected rows.

### Exercise 23 — Oracle exceptions
Catch `NO_DATA_FOUND`, `TOO_MANY_ROWS`, and `DUP_VAL_ON_INDEX`; use `RAISE_APPLICATION_ERROR` for business errors.

### Exercise 24 — Oracle triggers
Write a row-level audit trigger using `:OLD`/`:NEW`. Compare statement-level triggers against row-level triggers.

### Exercise 25 — Oracle mutating table
Describe a row trigger querying the table currently being updated and causing `ORA-04091`. Propose a compound trigger or alternative design.

### Exercise 26 — SQLite triggers
Write a BEFORE INSERT trigger using `RAISE(ABORT)` when amount is negative. Compare ABORT, FAIL, and ROLLBACK.

### Exercise 27 — SQLite UDFs
Register a function on a Python `sqlite3` connection and invoke it from SELECT. Why do other connections need separate registration?

### Exercise 28 — Transactional outbox
Design a trigger/procedure or application transaction writing an order and an outbox row. A worker publishes after commit with idempotency. Why avoid direct HTTP calls inside a trigger?

### Exercise 29 — Security definer
A PostgreSQL `SECURITY DEFINER` function runs dynamic SQL from input. Identify `search_path`, identifier, and owner privilege risks, and how to restrict privileges.

### Exercise 30 — Cross-DBMS routine API
Design a `create_order` operation for PostgreSQL, MySQL, SQL Server, Oracle, and SQLite. Specify signatures, output IDs/results, transaction ownership, error mapping, trigger side effects, multi-row behavior, execute permissions, and integration tests.

## 35. Pre-Deployment Checklist

### Choosing the Mechanism
- [ ] Can the rule be enforced with a constraint instead of a trigger?
- [ ] Does the procedure/function have a clear input/output contract?
- [ ] Does the trigger genuinely need to run for every writer?
- [ ] Have row-level vs. statement-level semantics been decided?
- [ ] Are external non-DB workflows kept out of triggers?

### Transactions and Errors
- [ ] Who owns the transaction?
- [ ] Does the procedure commit/roll back, or leave management to the caller?
- [ ] Does the handler catch the right conditions?
- [ ] Are unexpected errors propagated?
- [ ] Is transaction state checked after an error?
- [ ] Are retries limited to transient failures and backed by idempotency?

### Triggers
- [ ] Are OLD/NEW or inserted/deleted handled properly?
- [ ] Has multi-row DML been tested?
- [ ] Does the trigger avoid unintended recursion?
- [ ] Does logic avoid relying on unguaranteed trigger order?
- [ ] Does auditing share the transaction as required?
- [ ] Are direct external service calls avoided?

### Security and Operations
- [ ] Are EXECUTE grants and definer/invoker settings least-privilege?
- [ ] Does dynamic SQL bind values and allowlist identifiers?
- [ ] Are search_path/schema/owner controlled?
- [ ] Do logs avoid leaking PII/secrets?
- [ ] Are versioned migrations and a rollback plan in place?
- [ ] Are integration tests run on the real DBMS/driver?
- [ ] Are query counts, durations, locks/deadlocks, and trigger metrics monitored?

## 36. Mechanism Selection Diagram

```text
                    NEED TO ENFORCE A DATA RULE
                                |
                                v
                   Can a constraint enforce it?
                         /              \
                       Yes               No
                       |                  |
                       v                  v
                PK/FK/UNIQUE/CHECK   Must it react automatically
                                     across every DML writer?
                                        /       \
                                      Yes        No
                                      |           |
                                      v           v
                                   Trigger   Multi-step logic?
                                                 /       \
                                               Yes        No
                                               |           |
                                               v           v
                                           Procedure  Query/function
                                               |
                                               v
                                    Who owns the transaction?
                                               |
                                               v
                                     Clear error contract
                                               |
                                               v
                             Test multi-row, rollback, security
```

## 37. Summary

Stored procedures, functions, triggers, and exception handling are powerful tools for placing logic close to data, yet each carries its own contract and constraints. Procedures suit multi-step operations with clear inputs and outputs. Functions suit computations or datasets usable inside queries per DBMS rules. Triggers react automatically to DML, which helps with auditing or writer-wide invariants, though they can obscure side effects. Constraints remain the primary choice for fundamental data rules.

Cross-DBMS differences matter greatly: PostgreSQL offers PL/pgSQL functions/procedures and trigger functions; MySQL provides handlers, SIGNAL/RESIGNAL, and row-level triggers; SQL Server provides TRY/CATCH, XACT_STATE, and statement-level triggers with inserted/deleted; Oracle offers PL/SQL exceptions, packages, `:OLD`/`:NEW`, compound triggers, and mutating-table rules; SQLite provides triggers without native server-style stored procedures. Never translate syntax alone while ignoring differences in transactions, privileges, result sets, and trigger timing.

A resilient design specifies who owns transactions, which errors are retryable, which handlers must rethrow, how triggers behave on multi-row statements, which side effects commit atomically, and what privileges routines execute under. Keep dynamic SQL parameterized, privileges minimal, logs safe, migrations controlled, and integration tests running against the actual DBMS. When these boundaries are explicit, routines and triggers become predictable, operable components of your data architecture rather than a hidden layer of hard-to-debug logic.
