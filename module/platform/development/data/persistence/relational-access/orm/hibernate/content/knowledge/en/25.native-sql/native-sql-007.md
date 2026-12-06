# Executing Stored Procedures with IN and OUT Parameters in Hibernate

In applications using **Hibernate ORM**, most data operations run through entities, JPQL/HQL, or the Criteria API. However, not all processing logic lives in Java. Many systems—especially legacy systems, financial software, reporting, and data integration platforms—also rely on **stored procedures** executing inside the database.

Unlike an ordinary `SELECT` statement, a stored procedure can:

- Accept multiple **input parameters** (`IN`).
- Return values via **output parameters** (`OUT`).
- Accept a value, modify it, and return it via **bidirectional parameters** (`INOUT`).
- Return one or more **result sets** or cursors.
- Execute multiple DML statements in a single call, depending on database design and permissions.
- Invoke other procedures/functions, enforce business rules, or raise database exceptions.

Hibernate/Jakarta Persistence provides `StoredProcedureQuery`, while Hibernate native APIs and JDBC provide lower-level ways to call them. The difficulty lies not only in `CALL` syntax: you must also understand **procedure signatures**, **parameter ordering**, **JDBC types**, **result retrieval order**, **transactions**, the **persistence context**, and **differences across database management systems**.

This lesson walks from a complete execution example, distinguishing `IN`/`OUT`/`INOUT`/`REF_CURSOR`, to reading multiple result sets, calling JDBC `CallableStatement` when needed, and troubleshooting common mistakes.

## 1. Where Do Stored Procedures Fit in ORM Architecture?

Consider a data access layer:

```text
Java service
    |
    +--> EntityManager.persist / find / remove
    |         |
    |         +--> Hibernate entity lifecycle / dirty checking
    |
    +--> JPQL / HQL / Criteria
    |         |
    |         +--> Hibernate query translator -> SQL
    |
    +--> StoredProcedureQuery
              |
              +--> Hibernate/JDBC callable execution
                        |
                        +--> Database stored procedure
                                  |
                                  +--> SQL / DML / OUT params / result sets
```

Hibernate can manage the transaction and JDBC connection for the call, but **does not automatically know every internal change the procedure made**. If the procedure updates tables via SQL, the persistence context is not updated the way modifying fields on a managed Java entity works.

For example, suppose a service holds a loaded `Account` and calls a procedure to credit its balance. If the application keeps reading getters on the old object, it may see the balance loaded before the call rather than the updated database state. This is an important difference between **calling a procedure** and **entity lifecycle operations**.

### When Might a Stored Procedure Be Appropriate?

- Reusing existing business logic or reporting already implemented in the database.
- Running complex SQL sequences specially tuned for the DBMS.
- Integrating legacy systems whose database API is published via procedures.
- Requiring multiple `OUT` parameters or result sets.
- Leveraging database-specific capabilities while accepting vendor coupling.
- Enforcing security policies where a role is granted `EXECUTE` on procedures rather than direct access to underlying tables.

Procedures are not automatically faster than ORM or native SQL. Performance must be measured on real workloads; input/output contract design, transactions, and error tracing still determine correctness.

## 2. Distinguishing Procedures, Functions, and Native SQL

These three mechanisms are often lumped together as “native SQL,” yet they are not the same:

| Mechanism | Concept | Conceptual Example |
|---|---|---|
| Native SQL query | Java sends SQL directly | `select * from purchase_orders where customer_id = ?` |
| Stored procedure | Java calls a database routine with a parameter signature | `call count_orders(?, ?, ?)` |
| Database function | Java calls a function returning a value per DBMS rules | `select count_orders_fn(?)` |

A function may return a scalar, record, set of rows, or cursor depending on the DBMS. A procedure may use `OUT`/`INOUT` parameters and return result sets. Definition and invocation syntax are not uniform across MySQL, PostgreSQL, Oracle, and SQL Server.

**Do not treat `SELECT some_function(...)` and `CALL some_procedure(...)` as arbitrarily interchangeable.** Choose the invocation API matching the actual database object created.

## 3. Four Common Parameter Modes

In Jakarta Persistence, `jakarta.persistence.ParameterMode` represents the mode when registering a procedure parameter.

| Mode | Data Direction | What Must Java Do? | Example |
|---|---|---|---|
| `IN` | Java -> database | Register, bind value with `setParameter` | Customer ID |
| `OUT` | Database -> Java | Register, read via `getOutputParameterValue` | Total orders |
| `INOUT` | Bidirectional | Register, bind initial value, read output after call | Invocation counter |
| `REF_CURSOR` | Database -> Java via cursor | Register per DB/provider support, process result set | Invoice list |

### Verbal Example

A procedure receives `customerId = 12` (`IN`), computes total orders, and writes it to `totalOrders` (`OUT`). Simultaneously it receives `attempts = 3` (`INOUT`), increments it to 4, and returns it.

```text
Before call:
    customerId = 12       (IN)
    totalOrders = ?       (OUT)
    attempts = 3          (INOUT)

After call:
    customerId = 12
    totalOrders = 17      (OUT, example)
    attempts = 4          (INOUT)
```

For `OUT`, the application does not set an input value. For `INOUT`, it must provide an initial value; the output after execution may differ from or equal the initial value depending on database logic.

## 4. Creating a Sample Procedure in MySQL

For a complete illustration, suppose we have an orders table:

```sql
create table purchase_orders (
    id bigint primary key,
    customer_id bigint not null,
    total_amount decimal(19, 2) not null,
    created_at timestamp not null
);

create index ix_purchase_orders_customer
    on purchase_orders(customer_id);
```

Let us create a procedure counting orders for a customer. The example below uses **MySQL syntax**, not portable standard SQL across every DBMS.

```sql
-- Run in MySQL command-line client:
DELIMITER $$

CREATE PROCEDURE count_orders(
    IN p_customer_id BIGINT,
    OUT p_total BIGINT,
    INOUT p_invocations INT
)
BEGIN
    SELECT COUNT(*)
      INTO p_total
      FROM purchase_orders
     WHERE customer_id = p_customer_id;

    SET p_invocations = COALESCE(p_invocations, 0) + 1;
END$$

DELIMITER ;
```

Meaning:

- `p_customer_id` receives the ID to count.
- `p_total` is assigned the matching row count by the database.
- `p_invocations` receives the initial count and increments it by 1.
- The query uses the index on `customer_id` if the optimizer chooses it.
- The procedure only reads the table and updates parameters; it performs no business-data DML.

**Note on `DELIMITER`:** that is a directive for certain MySQL clients, not raw SQL sent verbatim over JDBC. Flyway, Liquibase, and other migration tools have their own script parsers/conventions. Do not copy `DELIMITER` mechanically into every migration file.

### Testing the Call in the MySQL Client

```sql
SET @count = NULL;
SET @invocations = 3;

CALL count_orders(12, @count, @invocations);

SELECT @count AS total_orders,
       @invocations AS invocations;
```

If customer 12 has 17 orders, the illustrative output is `total_orders=17` and `invocations=4`. Java does not need user variables like `@count` in this client example: JPA/JDBC handle `OUT`/`INOUT` parameter binding directly.

## 5. Initializing JPA `StoredProcedureQuery`

Core Jakarta Persistence APIs:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;
```

A procedure call normally follows:

1. `createStoredProcedureQuery(procedureName)`.
2. `registerStoredProcedureParameter(...)` for each parameter.
3. `setParameter(...)` for `IN` and `INOUT` parameters.
4. `execute()`.
5. `getOutputParameterValue(...)` and/or reading result sets.
6. Allowing the transaction to commit or roll back per business boundary.

With the sample procedure, we can write:

```java
public OrderCounter countOrders(
        EntityManager entityManager,
        long customerId,
        int previousInvocations) {

    StoredProcedureQuery call =
        entityManager.createStoredProcedureQuery("count_orders");

    call.registerStoredProcedureParameter(
        1, Long.class, ParameterMode.IN
    );
    call.registerStoredProcedureParameter(
        2, Long.class, ParameterMode.OUT
    );
    call.registerStoredProcedureParameter(
        3, Integer.class, ParameterMode.INOUT
    );

    call.setParameter(1, customerId);
    call.setParameter(3, previousInvocations);

    call.execute();

    Number total = (Number) call.getOutputParameterValue(2);
    Number invocations = (Number) call.getOutputParameterValue(3);

    return new OrderCounter(
        total.longValue(),
        invocations.intValue()
    );
}

public record OrderCounter(long total, int invocations) {}
```

This snippet assumes the procedure always assigns non-null values to `p_total` and `p_invocations`. If an `OUT` parameter can be null, check before calling `longValue()` or `intValue()`.

### Why Use `Number`?

Database `BIGINT` typically maps to `Long`, yet drivers and Dialects may return another `Number` subtype depending on the actual SQL type. For `DECIMAL`, `BigDecimal` is usually the right choice. Using `Number` when reading `COUNT` avoids overly narrow cast assumptions.

The Java type registered in `registerStoredProcedureParameter` must still match the SQL signature and driver mapping. Never register `Object.class` for every parameter hoping the provider always guesses the exact type.

## 6. Positional Parameters: Order Is Part of the Contract

Example procedure:

```sql
count_orders(
    IN p_customer_id BIGINT,   -- position 1
    OUT p_total BIGINT,        -- position 2
    INOUT p_invocations INT    -- position 3
)
```

In `StoredProcedureQuery`, positions normally start at **1**:

```java
call.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
call.registerStoredProcedureParameter(
    2, Long.class, ParameterMode.OUT
);
call.registerStoredProcedureParameter(
    3, Integer.class, ParameterMode.INOUT
);

call.setParameter(1, 12L);
call.setParameter(3, 3);
```

Do not call `setParameter(2, ...)` for an `OUT`-only parameter. Passing the invocation counter at position 1 by mistake could feed the database the wrong type or wrong logic.

### Changing Parameter Order Is a Breaking Change

If a DBA changes the signature from `(customerId, total, invocations)` to `(customerId, invocations, total)`, Java code using positional registration must change accordingly. Treat this like changing a database public API, requiring coordinated migrations and integration tests.

## 7. Named Parameters: Expressive, But Support-Dependent

JPA allows registering parameters by name:

```java
StoredProcedureQuery call =
    entityManager.createStoredProcedureQuery("count_orders");

call.registerStoredProcedureParameter(
    "p_customer_id", Long.class, ParameterMode.IN
);
call.registerStoredProcedureParameter(
    "p_total", Long.class, ParameterMode.OUT
);
call.registerStoredProcedureParameter(
    "p_invocations", Integer.class, ParameterMode.INOUT
);

call.setParameter("p_customer_id", 12L);
call.setParameter("p_invocations", 3);

call.execute();

Number total = (Number)
    call.getOutputParameterValue("p_total");
```

Names make code easier to read, though actual name binding/lookup depends on the JDBC driver, Hibernate version, Dialect, and database procedure metadata. Some combinations handle positional parameters more reliably.

If you encounter “parameter name not found” or registration mismatch errors, inspect the procedure signature, schema/catalog, and driver support. If named binding is unreliable in your stack, use positional binding with documented parameter order.

**Do not mix named and positional parameters in the same call** unless your provider explicitly supports and documents it.

## 8. `OUT` Parameters Are Meaningful Only After Execution

Registering an `OUT` parameter does not execute the procedure:

```java
call.registerStoredProcedureParameter(
    2, Long.class, ParameterMode.OUT
);
```

The `OUT` value is populated when the database executes the call:

```java
call.execute();

Object output = call.getOutputParameterValue(2);
```

Calling `getOutputParameterValue` too early can return invalid state or behave unexpectedly depending on the provider. To keep code unambiguous, always execute the call first.

For procedures returning both result sets/update counts and `OUT` parameters, the portable rule is **consume all required result sets and update counts before reading `OUT` parameters**, as some databases/drivers require consuming results before `OUT` values become available.

## 9. `INOUT`: Both Setting Input and Reading Output

`INOUT` differs from `OUT`. Register the mode:

```java
call.registerStoredProcedureParameter(
    3, Integer.class, ParameterMode.INOUT
);
```

Set the initial value:

```java
call.setParameter(3, 3);
```

Execute, then retrieve the output:

```java
call.execute();
Number changed = (Number) call.getOutputParameterValue(3);
```

In the sample MySQL procedure, this increments the value to 4.

### `INOUT` Can Be Null

A procedure signature may allow null. In SQL, `NULL + 1` evaluates to NULL, which is why the sample procedure uses `COALESCE(p_invocations, 0) + 1`. That behavior is defined by the procedure author, not automatically added by JPA.

If `INOUT` can be null or has special type conversions, use nullable Java types and avoid primitive unboxing that triggers `NullPointerException`.

## 10. `@NamedStoredProcedureQuery`: Declaring Calls via Metadata

Instead of repeating parameter registrations in services, JPA lets you declare metadata:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.NamedStoredProcedureQuery;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureParameter;

@Entity
@NamedStoredProcedureQuery(
    name = "PurchaseOrder.countByCustomer",
    procedureName = "count_orders",
    parameters = {
        @StoredProcedureParameter(
            name = "p_customer_id",
            mode = ParameterMode.IN,
            type = Long.class
        ),
        @StoredProcedureParameter(
            name = "p_total",
            mode = ParameterMode.OUT,
            type = Long.class
        ),
        @StoredProcedureParameter(
            name = "p_invocations",
            mode = ParameterMode.INOUT,
            type = Integer.class
        )
    }
)
public class PurchaseOrder {

    @Id
    private Long id;

    private Long customerId;
}
```

Invoking the named query:

```java
StoredProcedureQuery call =
    entityManager.createNamedStoredProcedureQuery(
        "PurchaseOrder.countByCustomer"
    );

call.setParameter("p_customer_id", 12L);
call.setParameter("p_invocations", 3);

call.execute();

Number total = (Number)
    call.getOutputParameterValue("p_total");

Number invocations = (Number)
    call.getOutputParameterValue("p_invocations");
```

There are two distinct names:

- `name` is the **query name in the persistence unit**, e.g., `PurchaseOrder.countByCustomer`.
- `procedureName` is the **database object name**, e.g., `count_orders`.

Do not confuse `createNamedStoredProcedureQuery(...)` with `createStoredProcedureQuery(...)`. The first looks up declared query metadata; the second takes the database procedure name directly.

### When to Use Named Metadata?

Use it when a signature is stable, called in multiple places, and centralized mapping metadata is desired. When procedures vary by deployment or need JDBC-specific handling, dynamic registration or `CallableStatement` can be easier to control.

## 11. Procedure Name, Schema, and Catalog

In multi-schema projects, `count_orders` alone may be ambiguous. The database may resolve names via current schema, search path, default catalog, user, or package.

Depending on the DBMS, procedures may require qualified names like:

```text
count_orders
reporting.count_orders
dbo.find_orders
finance_package.process_payment
```

Do not mix qualification rules across DBMSs. Oracle packages, SQL Server schemas, and PostgreSQL search paths do not share identical semantics.

Recommendations:

- Document the schema/catalog/package owning each procedure.
- Fix `EXECUTE` permissions for the database role.
- Synchronize migrations with application deployments.
- Never accept dynamic procedure names from user input.
- If a procedure is overloaded, verify how the driver/Hibernate resolves the exact signature and parameter types.

`@NamedStoredProcedureQuery` reduces repeated metadata, but does not replace database schema version management.

## 12. What Does the Boolean Returned by `execute()` Mean?

Common misconception: `StoredProcedureQuery.execute()` returns `boolean`, yet that is **not a “procedure succeeded” flag**.

For a stored procedure's `Query.execute()`, the boolean indicates the type of the first result per contract:

- `true`: the first result is a result set.
- `false`: the first result is an update count or there is no initial result set.

Example:

```java
boolean firstIsResultSet = call.execute();
```

Do not write:

```java
if (!call.execute()) {
    throw new IllegalStateException("Procedure failed");
}
```

A procedure returning only `OUT` parameters routinely returns `false` while succeeding completely.

To verify procedure success, rely on exceptions, transaction status, and well-defined business status codes/`OUT` parameters—not that boolean.

## 13. Procedures Returning Status Codes via `OUT`

Some database APIs use status codes:

```text
p_status_code OUT INTEGER
p_status_text OUT VARCHAR
```

Java example:

```java
call.execute();

Number statusCode =
    (Number) call.getOutputParameterValue("p_status_code");

String statusText =
    (String) call.getOutputParameterValue("p_status_text");

if (statusCode.intValue() != 0) {
    throw new BusinessProcedureException(statusText);
}
```

Make the contract explicit:

- Does `0` definitely mean success?
- Can `OUT` be null?
- Has a SQL exception already rolled back the transaction?
- Can the procedure return warnings even on success?
- Should business failures surface as `OUT` statuses or SQL exceptions?

Do not assume “0 means success” unless the procedure defines it. Never ignore `OUT` status codes and rely solely on `execute()` not throwing an exception.

## 14. Procedures Returning Result Sets

A stored procedure can return rows like a query. For example, a customer-orders reporting procedure might return:

```text
id | customer_id | total_amount
10 | 12          | 350000.00
11 | 12          | 220000.00
```

Approaches vary:

- The database returns a JDBC result set directly from the procedure.
- The database returns a result set via an `OUT` `REF_CURSOR`.
- The database supports multiple result sets/update counts in a single call.
- The procedure returns scalars via `OUT` with no result set.

How rows are returned depends on the DBMS. There is no single `REF_CURSOR` pattern that works verbatim across MySQL, PostgreSQL, Oracle, and SQL Server.

### Reading a Result Set with JPA

When a procedure returns a result set recognized by the provider:

```java
StoredProcedureQuery call =
    entityManager.createStoredProcedureQuery("find_orders");

call.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
call.setParameter(1, 12L);

boolean firstIsResultSet = call.execute();

if (firstIsResultSet) {
    List<?> rows = call.getResultList();
    // Map/cast according to declared result mapping.
}
```

Without a declared entity/result mapping, each row can be a scalar or `Object[]` depending on column count and provider. Never cast results straight to an entity type if the SQL does not return all required mapped columns/aliases.

## 15. Mapping a Result Set to an Entity

If the result set actually represents complete rows of an entity, you can specify the result class:

```java
StoredProcedureQuery call =
    entityManager.createStoredProcedureQuery(
        "find_orders",
        PurchaseOrder.class
    );
```

This does **not** mean any arbitrary result set maps to an entity. The stored procedure must return all columns required by the entity mapping, including its identifier and mandatory fields. Aliases, inheritance discriminators, association keys, and detailed mappings must be verified.

If only a few columns are returned for a report, use a DTO/result-set mapping rather than constructing partial entities. Mapping managed entities also interacts with the first-level cache; non-ORM data risks staleness if the procedure modifies rows.

### `@SqlResultSetMapping`

For complex results, JPA provides `@SqlResultSetMapping` with `@EntityResult`, `@FieldResult`, `@ColumnResult`, and `@ConstructorResult` to declare mappings.

DTO projection metadata example:

```java
@SqlResultSetMapping(
    name = "OrderTotalsMapping",
    classes = @ConstructorResult(
        targetClass = OrderTotals.class,
        columns = {
            @ColumnResult(name = "customer_id", type = Long.class),
            @ColumnResult(name = "total_amount", type = BigDecimal.class)
        }
    )
)
@Entity
public class PurchaseOrder {
    @Id
    private Long id;
}
```

DTO:

```java
public record OrderTotals(
    Long customerId,
    BigDecimal totalAmount
) {}
```

You can then specify the result-set mapping when creating `StoredProcedureQuery` or via named stored procedure metadata, depending on the JPA API/provider. Alias names must match the columns returned by the procedure. If output consists solely of a scalar `OUT` parameter, `@SqlResultSetMapping` is unnecessary.

## 16. What Is `REF_CURSOR`?

A cursor lets the database return a row set through a handle/parameter. In JPA, `ParameterMode.REF_CURSOR` describes this parameter type where supported by the DBMS and provider.

Illustrative Oracle PL/SQL example:

```sql
CREATE OR REPLACE PROCEDURE find_orders (
    p_customer_id IN NUMBER,
    p_orders OUT SYS_REFCURSOR
)
AS
BEGIN
    OPEN p_orders FOR
        SELECT id, customer_id, total_amount, created_at
          FROM purchase_orders
         WHERE customer_id = p_customer_id;
END;
/
```

`SYS_REFCURSOR` is an Oracle type. The trailing `/` is an execution command for SQL tools like SQL*Plus/SQLcl, not part of the body sent verbatim through every JDBC migration tool.

### Registering `REF_CURSOR` via JPA

Conceptual example:

```java
StoredProcedureQuery call =
    entityManager.createStoredProcedureQuery(
        "find_orders",
        PurchaseOrder.class
    );

call.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);

call.registerStoredProcedureParameter(
    2, void.class, ParameterMode.REF_CURSOR
);

call.setParameter(1, 12L);
call.execute();

// With supporting driver/provider, the cursor may be exposed
// as a result set and read via getResultList().
List<?> rows = call.getResultList();
```

Passing `void.class` for `REF_CURSOR`, cursor retrieval order, and mapping support depend on provider/version/Dialect/driver. On Oracle, the driver may expose cursors through a distinct JDBC mechanism. Treat this as an **API pattern to verify with integration tests**, not code guaranteed across every DBMS.

### Do Not Arbitrarily Mix Cursors with Scalar `OUT`s

If a procedure has both `REF_CURSOR` and `OUT` status parameters, understand the processing order for result sets, update counts, and `OUT` parameters per JPA and the driver. Read or close cursors within the proper lifecycle, transaction, and connection scope.

## 17. How Do Oracle, PostgreSQL, SQL Server, and MySQL Differ?

| DBMS | Common Procedure Call | Common Way Rows Are Returned | Key Checks |
|---|---|---|---|
| MySQL | `CALL proc(?, ...)` | Direct result set; `OUT`/`INOUT` parameters | JDBC driver, parameter types, multiple results |
| PostgreSQL | `CALL proc(...)` for procedures; `SELECT fn(...)` for functions | `SETOF`/table functions, cursors/`REFCURSOR` per design | Procedure vs. function, driver callable behavior, transaction/cursor |
| Oracle | PL/SQL procedure, possibly in a package | `SYS_REFCURSOR`, `OUT` scalars | Parameter binding, package name, cursor handling |
| SQL Server | `EXEC dbo.proc ...` on SQL side | Direct result sets, `OUTPUT` parameters, `RETURN` code | Multiple result sets/update counts, `SET NOCOUNT ON` |

Never design a repository assuming every DBMS shares identical `CALL` syntax, `OUT` types, and transaction semantics. Hibernate Dialects help in some scenarios, yet **cannot turn every stored procedure into a fully portable SQL API**.

## 18. PostgreSQL: Distinguishing Functions and Procedures

PostgreSQL supports `CREATE PROCEDURE` and `CALL` starting in PostgreSQL 11, while functions have a longer history and are invoked with `SELECT`. A legacy system may call an object a “stored procedure” when it is actually implemented as a database function.

Example PostgreSQL function returning an order count:

```sql
CREATE OR REPLACE FUNCTION count_orders_fn(
    p_customer_id bigint
)
RETURNS bigint
LANGUAGE sql
AS $$
    SELECT COUNT(*)
    FROM purchase_orders
    WHERE customer_id = p_customer_id
$$;
```

It can be called via native SQL:

```java
Object raw = entityManager.createNativeQuery(
        "select count_orders_fn(:customerId)"
    )
    .setParameter("customerId", 12L)
    .getSingleResult();

long count = ((Number) raw).longValue();
```

This is a **function `SELECT`**, not a `CALL` to a procedure. Exact scalar Java types depend on the driver/provider.

PostgreSQL procedures use `CALL` and have specific transaction-control rules. Do not assume a procedure can issue `COMMIT` inside a transaction block managed by Spring/Hibernate. For PostgreSQL `refcursor`, cursor and transaction lifetimes matter greatly; never return a cursor handle and close the transaction before reading the rows.

### When Is Direct JDBC Needed on PostgreSQL?

When callable metadata, procedure `OUT`/`INOUT`, or `refcursor` handling conflicts with `StoredProcedureQuery` expectations, direct JDBC or PostgreSQL-native SQL can be clearer. Keep transactions managed by Hibernate and test against your exact PostgreSQL/driver versions.

## 19. SQL Server: Result Sets, `OUTPUT`, and Return Status

SQL Server can return result sets and `OUTPUT` parameters. Conceptual example:

```sql
CREATE OR ALTER PROCEDURE dbo.find_customer_orders
    @customer_id BIGINT,
    @match_count INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT id, customer_id, total_amount
      FROM dbo.purchase_orders
     WHERE customer_id = @customer_id;

    SELECT @match_count = COUNT(*)
      FROM dbo.purchase_orders
     WHERE customer_id = @customer_id;
END;
```

`SET NOCOUNT ON` suppresses extra row-count messages, often simplifying result-set processing on the client. It does **not** collapse a procedure with multiple `SELECT` statements into a single result set.

SQL Server also has procedure return status codes, distinct from `OUTPUT` parameters and distinct from JPA `execute()`'s boolean. When a contract requires reading the return code specifically, `CallableStatement` or a driver API may be necessary.

Reading result sets/update counts before `OUTPUT` parameters is especially important when a procedure returns multiple results. Follow the driver contract and avoid reading `OUT` values prematurely.

## 20. Oracle: `NUMBER`, `VARCHAR2`, and Cursor Mapping

Oracle PL/SQL `OUT NUMBER` may be mapped by the driver to `BigDecimal` or another numeric type depending on registration/conversion. Never blindly cast every `NUMBER` to `Long` without verifying.

Example:

```sql
CREATE OR REPLACE PROCEDURE account_summary (
    p_account_id IN NUMBER,
    p_balance OUT NUMBER,
    p_status OUT VARCHAR2
)
AS
BEGIN
    SELECT balance
      INTO p_balance
      FROM accounts
     WHERE id = p_account_id;

    p_status := 'OK';
END;
/
```

If `SELECT ... INTO` finds zero rows or too many rows, PL/SQL can raise an exception unless handled explicitly in the procedure. Java receives a database exception through JDBC/Hibernate rather than automatically translating it to `p_status='NOT_FOUND'`.

With `SYS_REFCURSOR`, close/consume the result set per driver rules. With `CallableStatement`, `Types.REF_CURSOR` or Oracle-specific type constants on older drivers may be required. Always verify your driver version.

## 21. Multiple Result Sets and Update Counts

A stored procedure may:

1. Run an UPDATE and emit an update count.
2. Return a first SELECT result set.
3. Return a second result set.
4. Return an `OUT` status.

If Java calls `getResultList()` only once, it can miss later results or misread the active result.

A pattern for iterating `StoredProcedureQuery` results:

```java
StoredProcedureQuery call =
    entityManager.createStoredProcedureQuery("complex_report");

// Register parameters and set inputs beforehand here.

boolean isResultSet = call.execute();

while (true) {
    if (isResultSet) {
        List<?> rows = call.getResultList();
        processRows(rows);
    } else {
        int updateCount = call.getUpdateCount();

        if (updateCount == -1) {
            break; // No more result sets/update counts.
        }

        recordUpdateCount(updateCount);
    }

    isResultSet = call.hasMoreResults();
}

// After processing results/update counts:
Object status = call.getOutputParameterValue("p_status");
```

`execute()` indicates the first result kind, `hasMoreResults()` advances to the next result, and `getUpdateCount()` gives the row count of the current update result or `-1` when no update count remains. In practice, code must account for provider/driver quirks, particularly with `REF_CURSOR` or multiple results.

**Never use the boolean from `execute()` as a success flag.**

## 22. Reading Result Sets Before `OUT` Parameters

Jakarta Persistence recommends a portable rule: JDBC result sets and update counts should be processed before extracting `OUT` parameter values. Some databases/drivers supply `OUT` values only after the client consumes all rows or closes result sets.

Safe sequence:

```text
register IN/OUT/INOUT
       |
set IN/INOUT values
       |
execute
       |
consume result sets / update counts
       |
read OUT/INOUT outputs
       |
commit/rollback transaction
```

For procedures that have only `OUT` values and no result sets, reading `OUT` right after `execute` is appropriate. With `REF_CURSOR`, verify ordering and APIs against your actual DBMS/provider.

## 23. JDBC `CallableStatement`: Direct Control Over SQL Types

When JPA/Hibernate wrappers fall short, JDBC `CallableStatement` is the underlying API for calling procedures.

Example calling MySQL `count_orders`:

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.Types;

public OrderCounter viaJdbc(
        Connection connection,
        long customerId,
        int previousInvocations) throws SQLException {

    try (CallableStatement statement =
            connection.prepareCall("{call count_orders(?, ?, ?)}")) {

        statement.setLong(1, customerId);

        statement.registerOutParameter(2, Types.BIGINT);

        statement.registerOutParameter(3, Types.INTEGER);
        statement.setInt(3, previousInvocations);

        statement.execute();

        long total = statement.getLong(2);
        boolean totalWasNull = statement.wasNull();

        int invocations = statement.getInt(3);
        boolean invocationsWasNull = statement.wasNull();

        if (totalWasNull || invocationsWasNull) {
            throw new SQLException(
                "Procedure returned unexpected NULL output"
            );
        }

        return new OrderCounter(total, invocations);
    }
}
```

`{call ...}` is JDBC escape syntax that the driver translates into a database-appropriate call where supported. Do not confuse it with fixed native SQL syntax across all DBs.

### Why Does `wasNull()` Matter?

JDBC primitive getters like `getInt` and `getLong` can return `0` for SQL `NULL`. To distinguish a real `0` from `NULL`, call `wasNull()` **immediately after the corresponding getter**. Calling the next getter first causes `wasNull()` to reflect the most recently read column/parameter instead.

For nullable types, `getObject` plus null checking can be clearer if the driver supports the desired mapping.

## 24. Using JDBC via Hibernate `Session.doReturningWork()`

Do not open a separate `DriverManager.getConnection()` in a service if the procedure must participate in the Hibernate-managed transaction. Hibernate provides `Session.doWork` and `Session.doReturningWork` to run JDBC on the Session's connection.

```java
import org.hibernate.Session;

@Transactional
public OrderCounter countViaJdbc(
        long customerId,
        int previousInvocations) {

    Session session = entityManager.unwrap(Session.class);

    return session.doReturningWork(connection -> {
        try (CallableStatement statement =
                connection.prepareCall("{call count_orders(?, ?, ?)}")) {

            statement.setLong(1, customerId);
            statement.registerOutParameter(2, Types.BIGINT);
            statement.registerOutParameter(3, Types.INTEGER);
            statement.setInt(3, previousInvocations);

            statement.execute();

            long total = statement.getLong(2);
            int invocations = statement.getInt(3);

            return new OrderCounter(total, invocations);
        }
    });
}
```

This snippet assumes non-null `OUT` values and omits `wasNull()` checks to focus on integration. Production code must validate nulls, SQL types, and exceptions per the procedure contract.

### Proper Resource Management

- Close `CallableStatement` with try-with-resources.
- Close `ResultSet`s obtained from cursors when finished.
- **Never close the `Connection`** provided by Hibernate via `doWork`/`doReturningWork`.
- Never call `connection.commit()` if the transaction is managed by Spring/JPA/Hibernate.
- Keep all JDBC operations within the appropriate Session/transaction scope.

`Session.doReturningWork` returns a value from the callback; `Session.doWork` fits when the callback does not need to return a Java value.

## 25. Hibernate Native `ProcedureCall`

In addition to standard JPA `StoredProcedureQuery`, Hibernate offers native APIs such as `org.hibernate.procedure.ProcedureCall` and `ProcedureOutputs`. These are useful when handling outputs or provider-specific procedure behaviors.

Conceptually:

```text
Session
  -> createStoredProcedureCall(procedureName)
  -> register parameters
  -> bind inputs
  -> execute / obtain outputs
  -> read result sets and output params
```

Method names, overloads, and function-call support can change across Hibernate major versions. Do not mix Hibernate 5 code with Hibernate 6/7 without checking Javadocs. When `StoredProcedureQuery` handles the signature cleanly, prefer the standard API to reduce provider coupling.

## 26. Calling Functions Differs from Calling Procedures

For scalar-returning functions, JDBC escape syntax typically looks like:

```text
{ ? = call function_name(?) }
```

Whereas procedures typically look like:

```text
{ call procedure_name(?, ?) }
```

A function's return value is not automatically equivalent to a standard `OUT` parameter in every JPA provider. Hibernate native procedure APIs may offer methods to configure function calls depending on version; for simple PostgreSQL function SELECTs, a native SQL projection can be more direct.

How to choose:

- **Procedure with `IN`/`OUT`/`INOUT`:** consider `StoredProcedureQuery`.
- **Scalar function usable in `SELECT`:** consider native SQL query/projection.
- **Special signatures, multiple cursors, or return codes:** consider `CallableStatement` or Hibernate-specific APIs.
- **Need portable domain semantics:** keep the contract in the service and implement separate adapters per DBMS.

## 27. Java, SQL, and JDBC Types Must Align

Each parameter has three views:

1. Type in the database signature.
2. JDBC type understood by the driver.
3. Java class Hibernate/JPA uses to bind and read.

Examples:

| General SQL Type | Typical Java Type | Common JDBC Type | Notes |
|---|---|---|---|
| BIGINT | `Long` | `Types.BIGINT` | `COUNT`/`OUT` may become another `Number` subtype |
| INTEGER | `Integer` | `Types.INTEGER` | `NULL` differs from `0` |
| DECIMAL/NUMERIC | `BigDecimal` | `Types.DECIMAL` | Watch precision/scale |
| VARCHAR | `String` | `Types.VARCHAR` | Character set/collation |
| DATE | `LocalDate` / `java.sql.Date` | `Types.DATE` | Mapping depends on JDBC/provider |
| TIMESTAMP | `LocalDateTime` / `Timestamp` | `Types.TIMESTAMP` | Timezone and precision |
| BOOLEAN/BIT | `Boolean` or numeric type | `Types.BOOLEAN` / `Types.BIT` | DBMS support varies |
| Cursor | driver-specific object/`ResultSet` | `Types.REF_CURSOR` where supported | Provider/version-specific |

Never coerce `DECIMAL` to `double` for money due to precision loss. For `TIMESTAMP`, define timezone semantics explicitly rather than assuming the driver uses UTC.

### Precision and Scale

A procedure parameter of type `DECIMAL(19,2)` should be called with an exact `BigDecimal`:

```java
BigDecimal amount = new BigDecimal("150000.75");
```

Do not construct `BigDecimal` directly from a binary-error-prone `double` literal when exact decimal values are required.

## 28. Null Inputs and Outputs

Not every parameter permits `NULL`. JDBC/JPA need enough type metadata to bind null properly.

Nullable `IN` example:

```java
call.setParameter("p_note", null);
```

Some drivers require explicit type registration or JDBC `setNull(index, Types.VARCHAR)`. Registering `String.class` in Hibernate/JPA usually supplies type info, though it does not eliminate all Dialect and overload differences.

For `OUT`:

```java
Object output = call.getOutputParameterValue("p_optional_total");

if (output == null) {
    // Handle absence per contract.
} else {
    BigDecimal total = (BigDecimal) output;
}
```

Define whether null means “no data,” “not computable,” “unauthorized,” or “error.” Never treat a null `OUT` as `0` unless the business contract allows it.

## 29. Transaction Boundaries When Calling Stored Procedures

A procedure call may read data or run DML. Business operations normally need an explicit transaction:

```java
@Service
public class AccountService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public TransferOutcome transfer(
            long fromId,
            long toId,
            BigDecimal amount) {

        StoredProcedureQuery call =
            entityManager.createStoredProcedureQuery(
                "transfer_funds"
            );

        // Register IN/OUT parameters per real signature.
        // Bind inputs, execute, read status, and handle errors.
        return mapOutcome(call);
    }
}
```

This snippet is a design skeleton: `mapOutcome` and registrations must be implemented against the actual procedure contract before use. It is not a complete copy-paste demo.

### Who Owns `COMMIT`?

Typically, with Spring/Hibernate transactions, the service transaction boundary owns commit/rollback. Do not let procedures arbitrarily commit on their own if the business operation requires multiple Java and database steps to be atomic together.

However, DBMSs have special rules: some procedures permit transaction control under specific conditions, some use autonomous transactions, and some forbid committing inside a caller transaction. If a stored procedure contains internal transaction control, verify your exact DBMS semantics and compatibility with the transaction manager.

### `@Transactional(readOnly = true)` Is Not a Security Barrier

A read-only transaction hint can optimize certain read paths, but does not guarantee every DBMS blocks a procedure from writing data. If a procedure executes DML, configure transactions and permissions to match the operation rather than relying on the annotation for authorization.

## 30. Flush Before a Procedure Reads New State

Hibernate holds some Java modifications in the persistence context until flush.

Suppose:

```java
Customer customer = entityManager.find(Customer.class, 12L);
customer.setStatus("ACTIVE");

// Procedure queries the customers table and must see the new status.
call.execute();
```

If the `UPDATE` has not flushed, the procedure can see stale database state inside the same transaction. Auto-flush behavior before stored procedures depends on flush mode and provider synchronization metadata; **never rely on assuming Hibernate always knows which tables a procedure reads**.

When correctness depends on ordering, flush explicitly:

```java
entityManager.flush();
call.execute();
```

Flushing sends pending SQL within the transaction, **not a commit**. If the transaction rolls back, flushed changes roll back as well.

## 31. Clear or Refresh After a Procedure Writes Data

Conversely, if a procedure updates tables, Hibernate may not know which managed entities changed.

```java
Account account = entityManager.find(Account.class, accountId);
BigDecimal before = account.getBalance();

callProcedureThatUpdatesAccount(accountId);

// Managed object may still hold state from before the procedure ran.
BigDecimal potentiallyStale = account.getBalance();
```

Two approaches:

### Refresh a Single Entity Needed Again

```java
entityManager.refresh(account);

BigDecimal current = account.getBalance();
```

`refresh` asks the provider to reload state from the database into the current persistence context. Understand lazy relations, pending changes, and cascade refreshes; never refresh blindly if the entity holds unsaved changes you want to keep.

### Flush Before, Clear After

```java
entityManager.flush();
call.execute();
entityManager.clear();
```

`clear()` detaches **all** managed entities in the context, not only tables touched by the procedure. If unflushed pending changes exist, `clear` can lose them. Therefore, flush first, execute the procedure, and then clear if appropriate.

Another option is isolating procedure calls in their own transaction/persistence context. Choice depends on the domain workflow.

## 32. Second-Level Cache and Query Cache

`entityManager.clear()` clears only the first-level persistence context. It **does not automatically clear Hibernate's second-level cache**.

When a procedure or native SQL modifies database rows without the ORM tracking every affected table, cache entries can become stale. Verify provider-specific cache synchronization/invalidation or evict explicitly.

JPA provides cache eviction:

```java
entityManagerFactory.getCache()
    .evict(Account.class, accountId);
```

This illustrates evicting a single entity entry. If a procedure alters numerous tables, collections, or query results, evicting one `Account` is insufficient. Evicting the entire cache can be very expensive and should not be the default reflex.

With Hibernate native APIs, there are ways to declare synchronized entities/query spaces for certain query types. Verify stored procedure support, cache providers, and invalidation behavior on your Hibernate version and call path.

## 33. Procedures with Multiple Side Effects Must Be Documented

A procedure named `recalculate_invoice` might not update only `invoices`:

```text
recalculate_invoice(invoice_id)
  |
  +--> update invoices
  +--> update invoice_lines
  +--> insert audit_log
  +--> update customer_balance
  +--> create notification_outbox
```

If Java refreshes only `Invoice` while continuing to use a managed `CustomerBalance`, the data can be stale. If the procedure writes audit/outbox rows, exceptions or retries can create duplicates unless designed to be idempotent.

Therefore, the procedure contract should document:

- Which tables/aggregates are read or written.
- `IN`/`OUT`/`INOUT` parameters and data types.
- Result sets and their return order.
- Business status codes and SQL exceptions.
- Transaction behavior, locking, and isolation requirements.
- Whether it is retryable and requires an idempotency key.
- Required database permissions.
- Cache/persistence-context invalidation needed by callers.

This is the “API contract” between the Java layer and the database, not merely a `CALL` statement.

## 34. Exception Handling and Rollback

Procedures can raise errors such as:

- Missing procedure or wrong schema.
- Missing `EXECUTE` permission.
- Wrong argument count or types.
- Constraint violations.
- Deadlocks or lock timeouts.
- Division by zero, conversion errors, or SQL exceptions raised explicitly by the procedure.
- Failures in intermediate DML steps.

JPA/Hibernate normally wrap or translate SQL exceptions into persistence exceptions. Do not collapse every procedure error into a single generic business exception that discards `SQLState` and vendor error codes.

Skeleton example:

```java
@Transactional
public void executeBusinessOperation() {
    try {
        StoredProcedureQuery call =
            entityManager.createStoredProcedureQuery(
                "business_operation"
            );

        // register/bind according to DB signature
        call.execute();
    } catch (PersistenceException ex) {
        // Log procedure name, correlation ID, SQLState,
        // and non-sensitive diagnostic info if available.
        throw ex; // let transaction manager roll back.
    }
}
```

Never log raw PINs, credentials, full account numbers, or confidential input bindings. If an exception is caught and “swallowed” to return success, the transaction may commit inconsistent state or still be marked rollback-only.

### Conditional Retries

Retry deadlocks or serialization failures only when:

- The operation can be re-executed safely.
- The retry runs in an appropriate new transaction.
- Retry attempts and backoff are bounded.
- There are no irreversible external side effects outside the transaction.
- The procedure supports idempotency if duplicate execution is possible.

Do not retry all database errors: constraint violations and signature mismatches will not fix themselves.

## 35. `EXECUTE` Privileges and Security

Stored procedures can act as a database access boundary. In restricted environments, an application role is granted `EXECUTE` on a procedure without necessarily holding direct DML privileges on underlying tables; exact behavior depends on the DBMS security model, definer/invoker rights, and ownership chaining.

Even with parameter binding, **dynamic SQL built via string concatenation inside a procedure is still vulnerable to SQL injection**.

Conceptually unsafe example:

```sql
-- Pseudocode: DO NOT follow
SET @sql = CONCAT(
    'SELECT * FROM users WHERE name = ''',
    p_user_input,
    ''''
);
```

Binding in Java protects values at the Java–JDBC boundary; it does not sanitize unsafe dynamic SQL inside the procedure body.

Principles:

- Use bind variables/prepared statements for data inside procedures.
- Never accept arbitrary dynamic table or procedure names from users.
- Apply least privilege to database roles.
- Distinguish input validation from SQL parameter binding.
- Review definer/invoker mode and ownership.
- Audit destructive or high-privilege calls per system policy.

## 36. Performance: One `CALL` Does Not Mean One Operation

A single procedure call can hide hundreds of SQL statements and loops. Counting one `CALL` from Java does not prove the operation is efficient.

Measure:

- Procedure calls per request.
- Execution time inside the database.
- Execution plans of core internal SQL statements.
- Indexes and cardinality.
- Lock contention, deadlocks, and transaction duration.
- Size of `OUT` result sets/cursors.
- Network round trips, especially when calling a procedure per entity.
- Caching, row transfer, and memory usage.

### Avoid N+1 Procedure Calls

```java
for (Long customerId : customerIds) {
    callCountOrdersProcedure(customerId);
}
```

With 10,000 customers, that can become 10,000 database round trips. In some use cases, a set-based query:

```sql
select customer_id, count(*)
from purchase_orders
where customer_id in (...)
group by customer_id;
```

is far more efficient. For large ID lists, table-valued parameters, staging tables, or temp tables may fit depending on the DBMS. Benchmark rather than assuming procedure calls automatically beat projection queries.

## 37. Spring Data JPA `@Procedure`

Spring Data JPA provides `@Procedure` to declare stored procedure calls on repositories. Conceptual example:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Procedure(procedureName = "count_orders")
    // Signature mapping and OUT handling must match
    // your Spring Data JPA version and actual DB procedure.
    Object countOrders(/* IN/INOUT parameters */);
}
```

This illustrates integration direction, **not runnable complete code**. When procedures have multiple `OUT`/`INOUT` values and result sets, repository method signatures, `@Param`, or named metadata must follow your Spring Data version's documentation. When mappings become ambiguous, using a custom repository/service with `StoredProcedureQuery` or JDBC is clearer.

Do not confuse Spring Data JPA's `@Procedure` with Jakarta Persistence's `@NamedStoredProcedureQuery`. They live at different layers.

## 38. Testing on the Real DBMS and Managing Migrations

Stored procedures are database-dependent code. H2 or in-memory databases usually do not emulate MySQL/Oracle/SQL Server/PostgreSQL procedure behavior faithfully. When production uses a specific DBMS, integration tests should run on that exact engine/version, typically via Testcontainers or a managed test database.

Test suites should verify:

1. The procedure exists in the schema after migrations run.
2. The application DB role holds `EXECUTE` privilege.
3. `IN` parameters bind values properly.
4. `OUT` parameters return expected types and values.
5. `INOUT` parameters accept and update values.
6. Zero-row or null `OUT` cases.
7. Result sets/multiple result sets read in proper order.
8. Numeric precision and date/time/timezone conversions.
9. Transaction rollback reverts DML per contract.
10. Pre-procedure flush and post-DML stale persistence context handling.
11. Timeouts, SQL exceptions, and constraint failures map properly.
12. Deploying a new procedure version does not break existing Java callers.

### Conceptual `IN`/`OUT`/`INOUT` Test

```java
@Test
@Transactional
void countOrdersReturnsOutAndInOut() {
    // Test fixture creates exactly 2 purchase_orders for customerId=12.

    StoredProcedureQuery call = entityManager
        .createStoredProcedureQuery("count_orders");

    call.registerStoredProcedureParameter(
        1, Long.class, ParameterMode.IN
    );
    call.registerStoredProcedureParameter(
        2, Long.class, ParameterMode.OUT
    );
    call.registerStoredProcedureParameter(
        3, Integer.class, ParameterMode.INOUT
    );

    call.setParameter(1, 12L);
    call.setParameter(3, 7);
    call.execute();

    Number total = (Number) call.getOutputParameterValue(2);
    Number invocations =
        (Number) call.getOutputParameterValue(3);

    assertEquals(2L, total.longValue());
    assertEquals(8, invocations.intValue());
}
```

The test assumes the sample MySQL migration is applied and fixtures are isolated; running this test does not replace validating your actual schema/environment.

### Testing Rollback with Write Procedures

Create a procedure that updates a table inside a transaction, call it, and deliberately roll back. Re-query from a fresh transaction/`EntityManager` to confirm data returned to its prior state if the database contract defines the operation as transactional.

If a procedure self-commits or triggers non-transactional side effects, tests must catch that rather than assuming rollback always reverts everything.

## 39. Common Errors

### “Procedure Not Found Even Though the Name Is Right”

Check schema/catalog, default search path, role privileges, target database connection, and case sensitivity. Java may be connecting to a different database than where migrations ran.

### “No Such Parameter” When Using Names

Check the procedure signature, driver metadata, and named registration support. Try 1-based positional binding if provider/driver name support is unstable.

### “Wrong Number of Arguments”

Registered parameter count does not match the procedure signature, or an overload resolved incorrectly. Remember to register `OUT`/`INOUT` positions even though no input is set for `OUT`-only parameters.

### “Casting to `Long` Fails”

The driver may return `BigDecimal`, `BigInteger`, or another `Number` subtype. Inspect the database SQL type and JDBC mapping; avoid brittle casts.

### “`execute()` Returned `false`, Thought the Procedure Failed”

That boolean indicates only the first result kind, **not a success flag**.

### “`OUT` Parameter Has No Value Yet”

You may not have called `execute()`, may not have consumed all result sets, or the driver enforces strict ordering. Check mode, type, metadata, and cursor handling.

### “Procedure Updated the Row, Yet `find()` Still Returns Old Data”

The entity is managed in the persistence context. Call `refresh()` or `clear()`/use a separate context, plus an appropriate cache strategy.

### “Procedure Does Not See Earlier Java Edits”

Hibernate has not flushed pending state. Call `flush()` before a procedure that must read fresh database state.

### “`REF_CURSOR` Works on Oracle, Fails on PostgreSQL”

DBMSs differ in procedure/function/cursor syntax and JDBC semantics. Never reuse a single cursor-registration pattern blindly across different DBs.

### “Too Many Result Sets/Row Counts”

The procedure genuinely returns multiple results or SQL Server emits update counts. Loop with `hasMoreResults/getUpdateCount`; consider `SET NOCOUNT ON` per SQL Server contract.

### “Transaction Rolled Back, Yet Side Effects Persisted”

The procedure has internal transaction control/autonomous transactions or called external systems. Redesign atomicity and audit/outbox handling, and verify DBMS semantics.

### “Procedure Is Fast in SQL Console, Slow in Application”

May stem from N calls in a loop, session settings, parameter sniffing, connection state, network latency, transaction locks, or fetching oversized result sets. Measure execution plans and end-to-end latency.

## 40. Design and Operations Checklist

Before shipping a procedure call to production, answer:

- Is the object truly a procedure or a function?
- Which database/schema/package does it belong to?
- What is the exact `IN`/`OUT`/`INOUT`/`REF_CURSOR` signature?
- Is parameter ordering versioned?
- Does the driver reliably support named registration?
- Are nullability and SQL–Java/JDBC type mappings clear?
- Does the procedure return `OUT`s, result sets, or both?
- Are there multiple result sets and update counts?
- Have you distinguished boolean `execute()` from business status?
- Are result sets mapped cleanly to entities or DTOs?
- Are cursors consumed and closed within the right transaction?
- Who owns transaction commit/rollback?
- Does the procedure self-commit or use autonomous transactions?
- Must pending entity changes be flushed before the call?
- Must managed entities be refreshed/cleared after the call?
- Could L2/query caches become stale?
- Are exceptions/`SQLState`/vendor codes preserved for diagnostics?
- Are `EXECUTE` permissions and internal dynamic SQL locked down?
- Is there an idempotency/retry policy for write operations?
- Are migrations and application versions compatible?
- Was it tested on the exact DBMS/JDBC driver/Hibernate version?

## 41. Safe Procedure Call Sequence Diagram

```mermaid
sequenceDiagram
    participant App as Java service
    participant EM as EntityManager / Hibernate
    participant JDBC as JDBC driver
    participant DB as Database procedure
    App->>EM: Begin transaction
    App->>EM: flush if pending changes exist
    App->>EM: createStoredProcedureQuery
    App->>EM: register IN OUT INOUT
    App->>EM: set IN and INOUT inputs
    App->>EM: execute
    EM->>JDBC: Callable execution
    JDBC->>DB: CALL / provider-specific invocation
    DB-->>JDBC: Result sets / update counts / OUT values
    JDBC-->>EM: Procedure results
    App->>EM: Read result sets/update counts
    App->>EM: Read OUT and INOUT
    App->>EM: refresh/clear if procedure modified data
    App->>EM: Commit or rollback
```

This flow represents a general design guide. For cursors and DBMS-specific features, `OUT`/result-set extraction order may need adjustments per driver/provider contract.

## 42. Summary: A Stored Procedure Is a Database API

When working with stored procedures, **the database signature and semantics form the contract**, not merely a line of SQL for Java to invoke.

Key takeaways:

1. **`StoredProcedureQuery` is the standard JPA API** for calling procedures and registering parameters.
2. **`IN` takes input, `OUT` yields output, `INOUT` does both**; `REF_CURSOR` handles cursors where DB/provider support exists.
3. **Positional registration starts at 1**; order must match the database signature.
4. **Named registration is clearer but depends on driver/provider**; never assume uniform support across environments.
5. **`@NamedStoredProcedureQuery` defines reusable metadata**, while `procedureName` is the database object name.
6. **`execute()` returns a boolean indicating the first result type, not success/failure**.
7. **Consume result sets/update counts before reading `OUT`** as the safe portable rule when procedures return multiple results.
8. **Procedures, functions, and native SELECTs are not interchangeable**; PostgreSQL, Oracle, MySQL, and SQL Server differ in semantics.
9. **`CallableStatement` is the drop-down to JDBC** when direct control over SQL types, cursors, multiple results, or return codes is needed.
10. **Use `Session.doWork/doReturningWork` to share Hibernate's connection/transaction**; never close a Session-managed connection.
11. **Flush before a procedure when it needs to read pending changes**; refresh/clear after a procedure alters tables outside ORM synchronization.
12. **`EXECUTE` privileges, transactions, error handling, caches, retries, and integration tests** matter just as much as parameter registration syntax.

A solid implementation does not try to hide all DBMS differences behind a vague abstraction. It defines the procedure contract explicitly, picks Java APIs strong enough for that signature, keeps transactions consistent, manages the persistence context after side effects, and tests against the real target database. Done right, stored procedures become a well-controlled part of the Data Persistence layer rather than a source of hard-to-reproduce bugs.
