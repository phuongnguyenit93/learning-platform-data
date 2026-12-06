# The Role of StoredProcedureQuery in JPA

In a Java application using JPA, most data access can be expressed with `EntityManager.find()`, JPQL, the Criteria API, or operations on managed entities. However, many systems also have **stored procedures**—procedures defined and executed inside the database management system—to encapsulate multi-step data operations, batch calculations, or pre-existing rules.

JPA provides the **`StoredProcedureQuery`** interface so the application can invoke those procedures with a unified persistence-layer API. The strength of this interface is not turning procedural SQL into JPQL, but enabling the application to:

- Specify the **procedure name** to execute.
- **Register and pass** input and output parameters.
- Execute the procedure via `execute()`.
- Read `OUT`/`INOUT` values, result lists, and affected row counts.
- Integrate with JPA's transaction, entity/result-set mapping, and exception handling mechanisms.
- Organize procedure metadata with `@NamedStoredProcedureQuery` when needed.

As a short example, suppose the database already has a procedure named `award_loyalty_points` that takes a customer ID and the number of points to add, and returns the new total points:

```java
StoredProcedureQuery sp =
    entityManager.createStoredProcedureQuery("award_loyalty_points");

sp.registerStoredProcedureParameter(1, Long.class, ParameterMode.IN);
sp.registerStoredProcedureParameter(2, Integer.class, ParameterMode.IN);
sp.registerStoredProcedureParameter(3, Integer.class, ParameterMode.OUT);

sp.setParameter(1, customerId);
sp.setParameter(2, pointsToAdd);

sp.execute();

Number newBalance = (Number) sp.getOutputParameterValue(3);
```

This is the core API shape. In a real application, you need to know whether the procedure returns a result set or update count, how the JDBC driver/provider handles types, and how the surrounding transaction behaves. Those points are covered in detail below.

> **Key takeaway:** `StoredProcedureQuery` is **JPA's bridge to a database-managed stored procedure**. It does not define or deploy the procedure itself, does not make database-specific SQL portable, and does not automatically resynchronize every managed entity that the procedure updated directly in the database.

This lesson belongs to the **Stored Procedures** chapter of the **Data Persistence Relational Access ORM JPA** module. The examples use Jakarta Persistence (package `jakarta.persistence`); specific SQL examples use **MySQL 8** and explain the differences to watch out for with PostgreSQL, Oracle, and SQL Server.

---

## 1. What is a stored procedure?

A **stored procedure** is a program unit stored in the database containing statements and sometimes variables, branches, loops, transactions, or error handling in the DBMS's procedural language.

Some use cases:

1. Updating state and metrics across multiple tables in a single business operation.
2. Executing batch data processing close to the database.
3. Calling existing SQL logic in a legacy system that a new Java application needs to reuse.
4. Returning one or more result sets for reporting.
5. Computing a result and returning it through an `OUT` parameter.
6. Encapsulating sensitive database operations, with procedure execution privileges separated by security design.

Conceptual flow:

```text
Java service
    |
    | CALL award_loyalty_points(customerId, delta, OUT newPoints)
    v
Database procedure
    |
    +-- Validate input parameters
    +-- UPDATE loyalty_accounts
    +-- Read points after update
    +-- Assign OUT newPoints
    |
    v
Java receives the result
```

Note: a stored procedure runs **in the database** according to the DBMS rules. A stored procedure can contain both read and write operations; the name "procedure" does not imply SELECT-only.

### Distinguishing procedures and functions

In many databases:

- A **Procedure** is typically called with `CALL` or an equivalent mechanism and can use `IN`/`OUT`/`INOUT`.
- A **Function** is typically called as a value-returning expression, such as `SELECT some_function(...)`.
- Different DBMSs have different rules for return values, result sets, cursors, and transaction control.

JPA `StoredProcedureQuery` targets calling stored procedures. Do not assume that any arbitrary database function can be called the same way across every provider. When calling a vendor-specific function is required, you may need JPQL functions, native SQL, or JDBC depending on stack capabilities.

## 2. Where StoredProcedureQuery fits among data access APIs

| Tool | Primary purpose | When typically used |
|---|---|---|
| `EntityManager.find()` | Fetch an entity by primary key | CRUD/entity lifecycle |
| JPQL `Query`/`TypedQuery` | Query based on entities and Java attributes | ORM business queries |
| Criteria API | Build queries using a Java expression tree | Dynamic queries, complex filters |
| `createNativeQuery()` | Execute a native SQL statement | CTEs, window functions, vendor SQL |
| **`StoredProcedureQuery`** | **Call a stored procedure with parameters and results** | Reusing database/procedure logic |
| JDBC `CallableStatement` | Call a procedure at the JDBC level | When deeper control of JDBC/vendor features is needed |

These tools **complement each other**; no single tool completely replaces the others.

If you only need a simple SELECT on an entity, JPQL is usually more portable and requires less metadata. If the database already has a procedure with three IN parameters, one OUT parameter, and one result set, `StoredProcedureQuery` expresses that contract more clearly than trying to force `CALL ...` into an ordinary SQL string.

## 3. Typical workflow

A call typically follows these steps:

```mermaid
flowchart TD
    A[Service with EntityManager] --> B[createStoredProcedureQuery]
    B --> C[Register IN / OUT / INOUT / REF_CURSOR]
    C --> D[setParameter for IN and INOUT]
    D --> E[execute]
    E --> F{What does the procedure return?}
    F -->|Result set| G[getResultList / getSingleResult]
    F -->|Update count| H[getUpdateCount]
    F -->|OUT / INOUT| I[getOutputParameterValue]
    G --> J[Check transaction and managed entity state]
    H --> J
    I --> J
```

A Java pattern:

```java
StoredProcedureQuery procedure =
    entityManager.createStoredProcedureQuery("procedure_name");

procedure.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);

procedure.setParameter(1, 10L);

boolean firstIsResultSet = procedure.execute();
```

After `execute()`, how you retrieve data depends on the procedure's contract. A write-only procedure returning an OUT parameter differs from a procedure returning a result set. If a procedure returns multiple result sets and update counts, you must iterate through the results in the proper order.

**Do not read the Boolean value from `execute()` as "whether the procedure succeeded or failed."** It indicates the shape of the first result, not a business success code.

---

## 4. ParameterMode: four parameter modes

JPA declares `ParameterMode`:

```java
import jakarta.persistence.ParameterMode;
```

| Mode | Data direction | Registration | Typical usage |
|---|---|---|---|
| `IN` | Java → database | Yes | `setParameter(...)` |
| `OUT` | Database → Java | Yes | `getOutputParameterValue(...)` after execution |
| `INOUT` | Bidirectional | Yes | Set input then read output |
| `REF_CURSOR` | Cursor/result set from database | Yes, when supported by DB/provider | Read result set per driver/JPA mechanism |

### `IN`

Used when the procedure needs a value supplied by the caller, such as a customer ID:

```java
sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);

sp.setParameter(1, 100L);
```

### `OUT`

Used when the procedure returns a value to the caller:

```java
sp.registerStoredProcedureParameter(
    2, Integer.class, ParameterMode.OUT
);

// Do not call setParameter for pure OUT.

sp.execute();

Number value = (Number) sp.getOutputParameterValue(2);
```

In real procedures that produce result sets/update counts, consume those results before reading output parameters when required by the driver/provider; the detailed flow is covered later.

### `INOUT`

Receives a value from Java, may be modified by the procedure, and is returned back:

```java
sp.registerStoredProcedureParameter(
    1, Integer.class, ParameterMode.INOUT
);

sp.setParameter(1, 10);
sp.execute();

Number updated = (Number) sp.getOutputParameterValue(1);
```

### `REF_CURSOR`

Used when the procedure/database returns a cursor to a set of rows. `REF_CURSOR` depends heavily on the DBMS and driver; do not assume all stored procedures returning a SELECT result set require `REF_CURSOR`.

---

## 5. Practical example: preparing the loyalty table

To clearly see the role of `OUT`, we use MySQL 8 with a customer points table.

```sql
CREATE TABLE loyalty_accounts (
    customer_id BIGINT PRIMARY KEY,
    points INT NOT NULL DEFAULT 0,
    CONSTRAINT ck_loyalty_points_nonnegative
        CHECK (points >= 0)
);

INSERT INTO loyalty_accounts (customer_id, points)
VALUES (1001, 50), (1002, 0);
```

Sample business rules:

- Only positive integer points may be added.
- The account must exist.
- Add the points to the value currently stored in the database.
- Return the new point balance through an OUT parameter.
- If a condition is violated, the procedure raises an error and the caller's transaction must handle it appropriately.

### MySQL Procedure

In the MySQL CLI, `DELIMITER` is a client command that helps enter a multi-statement definition; it **is not a standard SQL statement** and cannot be pasted verbatim into every migration tool.

```sql
DELIMITER //

CREATE PROCEDURE award_loyalty_points(
    IN p_customer_id BIGINT,
    IN p_increment INT,
    OUT p_new_points INT
)
BEGIN
    IF p_increment IS NULL OR p_increment <= 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Increment must be positive';
    END IF;

    UPDATE loyalty_accounts
       SET points = points + p_increment
     WHERE customer_id = p_customer_id;

    IF ROW_COUNT() = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Loyalty account not found';
    END IF;

    SELECT points
      INTO p_new_points
      FROM loyalty_accounts
     WHERE customer_id = p_customer_id;
END//

DELIMITER ;
```

Key characteristics:

- `IN p_customer_id` receives the ID.
- `IN p_increment` receives the points to add.
- `OUT p_new_points` returns the new point balance.
- `UPDATE` modifies data immediately within the call's database transaction.
- `SELECT ... INTO p_new_points` assigns the OUT variable and **does not return a separate result set** to Java.
- `SIGNAL SQLSTATE '45000'` raises a procedure-defined error, which is a MySQL mechanism.
- If the addition exceeds the INT column limit, the database may raise a numeric/overflow error; do not ignore it.

`CREATE PROCEDURE`, `SIGNAL`, `ROW_COUNT()`, and `DELIMITER` are **MySQL-specific**. The JPA calling code below has a similar API on other DBMSs, but the DDL and SQL behavior must be adapted.

## 6. Calling a procedure with positional parameters

A JPA service:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;

public int awardPoints(
        EntityManager em,
        long customerId,
        int increment) {

    if (increment <= 0) {
        throw new IllegalArgumentException(
            "Increment must be positive"
        );
    }

    StoredProcedureQuery sp =
        em.createStoredProcedureQuery("award_loyalty_points");

    sp.registerStoredProcedureParameter(
        1, Long.class, ParameterMode.IN
    );

    sp.registerStoredProcedureParameter(
        2, Integer.class, ParameterMode.IN
    );

    sp.registerStoredProcedureParameter(
        3, Integer.class, ParameterMode.OUT
    );

    sp.setParameter(1, customerId);
    sp.setParameter(2, increment);

    sp.execute();

    Object raw = sp.getOutputParameterValue(3);

    if (!(raw instanceof Number number)) {
        throw new IllegalStateException(
            "Procedure returned an unexpected point balance"
        );
    }

    return number.intValue();
}
```

The example uses Java 16+ pattern matching `instanceof`; you can write a traditional cast if the project uses an older Java version.

This is a simple procedure scenario with an OUT parameter and no returned SELECT result set. Some providers/drivers have requirements about consuming update counts before reading OUT; the multi-result handling section below describes the general pattern.

### Important points

1. `createStoredProcedureQuery("award_loyalty_points")` takes the **procedure name in the database**.
2. `registerStoredProcedureParameter(1, Long.class, IN)` declares parameter 1.
3. JPA parameter positions start at **1**, not 0.
4. `setParameter(1, customerId)` supplies the value for IN parameter 1.
5. `OUT` parameter 3 is only read **after the procedure has executed**.
6. The data type returned by the driver/provider may need checking; do not blindly cast to `(Integer)` if the driver returns another `Number`.
7. A call that writes data must be placed inside a **valid transaction** according to application and JPA provider requirements.

Do not call `setParameter(3, ...)` for a pure `OUT` parameter, because OUT is not an input supplied by Java.

## 7. Comparing positional and named parameters

JPA has two overloads:

```java
registerStoredProcedureParameter(
    int position,
    Class type,
    ParameterMode mode
)
```

and:

```java
registerStoredProcedureParameter(
    String parameterName,
    Class type,
    ParameterMode mode
)
```

An example **by name**, if supported by the provider/driver/database:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("award_loyalty_points");

sp.registerStoredProcedureParameter(
    "p_customer_id", Long.class, ParameterMode.IN
);
sp.registerStoredProcedureParameter(
    "p_increment", Integer.class, ParameterMode.IN
);
sp.registerStoredProcedureParameter(
    "p_new_points", Integer.class, ParameterMode.OUT
);

sp.setParameter("p_customer_id", 1001L);
sp.setParameter("p_increment", 15);

sp.execute();

Number newPoints = (Number) sp.getOutputParameterValue(
    "p_new_points"
);
```

Important note: **support for named procedure parameters depends on the provider, driver, and DBMS**. Having a JPA overload that accepts a name does not mean every JDBC driver can bind names in procedures on every database.

When portability is a priority, using **positional registration** in the order matching the procedure declaration and testing against the actual DB is usually more predictable.

| Criterion | Positional | Named |
|---|---|---|
| Registration | `registerStoredProcedureParameter(1, ...)` | `registerStoredProcedureParameter("p_id", ...)` |
| Input binding | `setParameter(1, value)` | `setParameter("p_id", value)` |
| Output retrieval | `getOutputParameterValue(3)` | `getOutputParameterValue("p_result")` |
| Readability | Requires matching signature order | Clearer meaningful names |
| Portability | Usually less dependent on driver name-binding support | Depends on named parameter support |
| Risks | Wrong position and type | Wrong name, case, vendor support |

Do not mix positional registration with named registration in the same procedure call and expect the provider to always map between them accurately.

---

## 8. Meaning of the Boolean returned by execute()

The `StoredProcedureQuery` interface has:

```java
boolean firstIsResultSet = sp.execute();
```

The return value indicates whether the **first result** of the procedure is a result set, according to `StoredProcedureQuery`/JDBC semantics:

- `true`: there is a result set at the current result position.
- `false`: the current result is not a result set; it may be an update count or there may be no row-based result.

Common mistake:

```java
boolean success = sp.execute();

if (!success) {
    throw new RuntimeException("Procedure failed");
}
```

A procedure that only updates data and returns an OUT parameter can execute successfully while `execute()` returns `false` because it does not return a first result set.

**Success or failure is determined by whether execution throws an exception, whether the transaction commits successfully, and the business result contract**, not by treating the Boolean from `execute()` as a status code.

## 9. Reading OUT after procedure execution

For a simple procedure returning only OUT:

```java
sp.execute();

Object value = sp.getOutputParameterValue(3);
```

`getOutputParameterValue(...)` accepts:

- an **integer position**, if registered positionally;
- a **String name**, if registered by name and supported by the stack.

For example, output can be `null` if the procedure did not assign a value or returned NULL semantically. Therefore:

```java
Object raw = sp.getOutputParameterValue(3);

if (raw == null) {
    // Handle an intentional NULL return contract.
}
```

Do not assume OUT is always non-NULL just because the registered type is `Integer.class`; `Class<?>` describes the type to bind, not a default non-null value.

### Result consumption order can matter

By JPA contract and JDBC practice, when a procedure returns result sets or update counts, **process them before reading OUT/INOUT values**. Some databases/drivers do not allow reading OUT before the result sets are closed or consumed.

For procedures returning multiple result types, use the full workflow `execute → getResultList / getUpdateCount / hasMoreResults → getOutputParameterValue`. Do not apply the shortest example to every complex procedure.

## 10. INOUT: an input variable that is also an output

Suppose a procedure receives an existing discount level, adjusts it according to database rules, and returns the final value through the same parameter:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("normalize_discount");

sp.registerStoredProcedureParameter(
    1, Integer.class, ParameterMode.INOUT
);

sp.setParameter(1, 12);

sp.execute();

Number normalized =
    (Number) sp.getOutputParameterValue(1);
```

The procedure name `normalize_discount` is a hypothetical example; the database must have a matching procedure for the code to run.

The differences:

- With `IN`, only input is provided; do not use `getOutputParameterValue` for that parameter.
- With `OUT`, only output is retrieved; do not set an input value.
- With `INOUT`, **both set before execute and read after execute**.

INOUT is useful in legacy APIs with pre-existing signatures. For new APIs, many teams prefer separate IN + OUT parameters to make clear which parameter is input and which is output.

## 11. What if there are multiple OUT parameters?

Suppose a procedure returns:

- a processing status code;
- a newly generated ID;
- the number of affected records.

Registration:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("run_month_end_job");

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.registerStoredProcedureParameter(
    2, Integer.class, ParameterMode.OUT
);
sp.registerStoredProcedureParameter(
    3, Long.class, ParameterMode.OUT
);
sp.registerStoredProcedureParameter(
    4, Integer.class, ParameterMode.OUT
);

sp.setParameter(1, monthId);
sp.execute();

Number statusCode =
    (Number) sp.getOutputParameterValue(2);

Number jobId =
    (Number) sp.getOutputParameterValue(3);

Number affected =
    (Number) sp.getOutputParameterValue(4);
```

`run_month_end_job` is an illustrative procedure that must be implemented in the DB if executed. Handling multiple result sets/update counts must still be considered if that procedure returns them.

All OUT values are business results defined by the database. They **do not automatically carry the same meaning** as `getUpdateCount()`:

- `OUT affected`: the number the procedure explicitly chooses to return.
- `getUpdateCount()`: the update count of a current statement/result provided by the JDBC mechanism.

Do not equate the two concepts.

## 12. Executing a read-only procedure returning a result set

Suppose an orders table already exists:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(19,2) NOT NULL,
    created_at DATETIME NOT NULL
);
```

A MySQL procedure returning a customer's PAID orders:

```sql
DELIMITER //

CREATE PROCEDURE list_paid_orders(
    IN p_customer_id BIGINT
)
BEGIN
    SELECT
        id,
        customer_id,
        order_code,
        status,
        total_amount,
        created_at
    FROM purchase_orders
    WHERE customer_id = p_customer_id
      AND status = 'PAID'
    ORDER BY created_at DESC, id DESC;
END//

DELIMITER ;
```

Unlike the `SELECT ... INTO` example above, `SELECT ... FROM ...` here returns a **result set** to the caller.

How results are received in JPA depends on whether we want entities or DTOs. The next sections cover both cases.

---

## 13. Mapping a returned result set to an entity

If the columns in the result set match the mapping of the `PurchaseOrder` entity, JPA can materialize the rows into entities:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @Column(name = "status", nullable = false)
    private String status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {}
}
```

Where `Customer` is an entity mapped to the corresponding table and having an `@Id`.

Invocation:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "list_paid_orders",
        PurchaseOrder.class
    );

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.setParameter(1, customerId);

sp.execute();

List<PurchaseOrder> orders = ((List<?>) sp.getResultList())
    .stream()
    .map(PurchaseOrder.class::cast)
    .toList();
```

Here:

- The `createStoredProcedureQuery(procedureName, resultClass)` overload specifies how to map the result set to an entity.
- Required entity columns, especially ID and mapped FKs, must appear in the result set as required by the provider.
- If the procedure returns multiple result sets, the code must identify the current result set and the mapping for each set.
- An entity-mapped result set usually produces objects that can participate in the persistence context, unlike plain DTOs.
- `getResultList()` returns the results of the **current result set**; it does not combine all result sets by default.

Do not apply entity mapping to SQL returning only two columns if the provider requires all entity columns. For narrow reporting results, DTO mapping is usually more appropriate.

## 14. Mapping a procedure result set to a DTO

JPA supports **`@SqlResultSetMapping`**, which can be used for native queries and for result sets returned by stored procedures.

Example DTO:

```java
package com.example.orders.dto;

import java.math.BigDecimal;

public record PaidOrderRow(
    Long orderId,
    String orderCode,
    BigDecimal totalAmount
) {}
```

Register the mapping on a managed entity scanned by the persistence unit:

```java
@SqlResultSetMapping(
    name = "PaidOrderRowMapping",
    classes = @ConstructorResult(
        targetClass = com.example.orders.dto.PaidOrderRow.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "order_code", type = String.class),
            @ColumnResult(
                name = "total_amount",
                type = java.math.BigDecimal.class
            )
        }
    )
)
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;
    // Other mapped fields.
}
```

Procedure returning aliases matching the mapping:

```sql
DELIMITER //

CREATE PROCEDURE list_paid_order_rows(
    IN p_customer_id BIGINT
)
BEGIN
    SELECT
        id AS order_id,
        order_code AS order_code,
        total_amount AS total_amount
    FROM purchase_orders
    WHERE customer_id = p_customer_id
      AND status = 'PAID'
    ORDER BY id DESC;
END//

DELIMITER ;
```

JPA:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "list_paid_order_rows",
        "PaidOrderRowMapping"
    );

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.setParameter(1, customerId);

sp.execute();

List<PaidOrderRow> rows =
    ((List<?>) sp.getResultList()).stream()
        .map(PaidOrderRow.class::cast)
        .toList();
```

Characteristics:

- `@ColumnResult.name` must match the returned **SQL alias/column label**.
- The order of `@ColumnResult` entries determines the order of constructor arguments.
- The `PaidOrderRow` DTO does not become a managed entity.
- There is no dirty checking when modifying the DTO.
- The SQL procedure must actually return a result set with matching columns.

This connects `StoredProcedureQuery` with native SQL DTO mapping without turning the DTO into an entity.

## 15. StoredProcedureQuery can use multiple result-class mappings

JPA provides overloads (depending on API version) for stored procedure queries to describe one or more result sets:

```java
em.createStoredProcedureQuery(
    "procedure_name",
    SomeEntity.class
);

em.createStoredProcedureQuery(
    "procedure_name",
    "SomeSqlResultSetMapping"
);
```

Varargs overloads can accept multiple classes or multiple result set mapping names when a procedure returns distinct result sets. Read the exact API contract and verify the shape and order of result sets returned by the DB.

Do not assume:

```java
em.createStoredProcedureQuery("procedure_name", OrderDto.class);
```

automatically converts any SQL column set into a DTO constructor across every JPA provider if `OrderDto` is not an entity and has no explicit mapping. When portable DTO mapping is the goal, use `@SqlResultSetMapping + @ConstructorResult` as shown above.

## 16. Procedures returning multiple result sets and update counts

A procedure may execute:

```sql
UPDATE ...;
SELECT ...;
SELECT ...;
```

Depending on the database/driver, the caller may receive:

1. An update count.
2. First result set.
3. Second result set.
4. One or more additional update counts.
5. `OUT`/`INOUT` values.

JPA provides:

```java
boolean hasCurrentResultSet = sp.execute();

List<?> currentRows = sp.getResultList();

int affectedRows = sp.getUpdateCount();

boolean nextIsResultSet = sp.hasMoreResults();
```

**Do not call all four methods unconditionally in that exact sequence**, because `getResultList()` is only valid when the current result is actually a result set, while `getUpdateCount()` is used when the current result is an update count.

### How to read multiple results

A general pattern:

```java
boolean isResultSet = sp.execute();

while (true) {
    if (isResultSet) {
        List<?> rows = sp.getResultList();

        // Process the current result set.
        consumeRows(rows);
    } else {
        int count = sp.getUpdateCount();

        if (count == -1) {
            // No current update count / no more results.
            break;
        }

        consumeUpdateCount(count);
    }

    isResultSet = sp.hasMoreResults();
}

// After processing result sets/update counts,
// read OUT/INOUT values if the procedure has them.
Object output = sp.getOutputParameterValue(3);
```

`consumeRows` and `consumeUpdateCount` are **illustrative methods** that the application needs to define. The output call at the end is only valid if the procedure registered an OUT parameter at position 3.

Important:

- `execute() == false` is **not** the loop termination condition.
- `hasMoreResults() == false` is also **not enough** to conclude everything is finished: the next result may be an update count.
- `getUpdateCount() == -1` in the non-result-set branch indicates there is no update count at the current position.
- Only after finishing result sets/update counts should you read `OUT`/`INOUT` values.
- Some drivers/providers have limitations when a procedure returns multiple result sets; verify with integration tests on the actual database.

If a procedure only returns one result set and has no update counts of interest, the code can be much simpler. The general pattern is for **multi-result contracts**, not a requirement to write a long loop for every query.

## 17. Do not confuse update count with business results

Consider the procedure:

```sql
UPDATE loyalty_accounts SET points = points + p_increment
WHERE customer_id = p_customer_id;
```

JDBC may report an update count, while the procedure may also define `OUT p_new_points`.

The two results differ:

| Result | Meaning |
|---|---|
| `getUpdateCount()` | Number of affected rows according to JDBC/current result information |
| `getOutputParameterValue(...)` | Value explicitly assigned by the procedure to an OUT parameter |
| `getResultList()` | Rows of a result set returned by the procedure |
| `execute()` | Indicates the shape of the first result, **not the row count** |

Do not use `getUpdateCount()` as the new point balance, and do not use `OUT p_new_points` as the number of updated rows unless the procedure contract specifies it.

---

## 18. Naming procedures with NamedStoredProcedureQuery

JPA supports `@NamedStoredProcedureQuery` metadata, typically placed on an entity:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "loyalty_accounts")
@NamedStoredProcedureQuery(
    name = "LoyaltyAccount.awardPoints",
    procedureName = "award_loyalty_points",
    parameters = {
        @StoredProcedureParameter(
            mode = ParameterMode.IN,
            type = Long.class
        ),
        @StoredProcedureParameter(
            mode = ParameterMode.IN,
            type = Integer.class
        ),
        @StoredProcedureParameter(
            mode = ParameterMode.OUT,
            type = Integer.class
        )
    }
)
public class LoyaltyAccount {

    @Id
    @Column(name = "customer_id")
    private Long customerId;

    @Column(name = "points", nullable = false)
    private Integer points;

    protected LoyaltyAccount() {}
}
```

There are two names:

- `name = "LoyaltyAccount.awardPoints"` is the **JPA metadata name**.
- `procedureName = "award_loyalty_points"` is the **stored procedure name in the database**.

When calling it:

```java
StoredProcedureQuery sp =
    em.createNamedStoredProcedureQuery(
        "LoyaltyAccount.awardPoints"
    );

sp.setParameter(1, 1001L);
sp.setParameter(2, 25);

sp.execute();

Number newPoints =
    (Number) sp.getOutputParameterValue(3);
```

Differences compared to manual registration:

- `@StoredProcedureParameter` already describes the parameters.
- You do not need to re-register the three parameters via `registerStoredProcedureParameter(...)` on every call.
- The JPA name lets you reuse procedure metadata without repeating the procedure name string across services.

If the procedure changes its signature in the database, the annotation and binding code must also be updated accordingly. This is not an automatic synchronization mechanism between the database schema and Java.

### NamedStoredProcedureQuery with parameter names

If the DB/provider supports named registration, the annotation can declare:

```java
@StoredProcedureParameter(
    name = "p_customer_id",
    mode = ParameterMode.IN,
    type = Long.class
)
```

and the code:

```java
sp.setParameter("p_customer_id", 1001L);
```

Do not assume this is portable across all JDBC drivers; choose positional registration when the current stack does not support names.

## 19. Metadata `resultClasses` and `resultSetMappings`

A named stored procedure query can declare how result sets are mapped.

Entity result example:

```java
@NamedStoredProcedureQuery(
    name = "PurchaseOrder.listPaid",
    procedureName = "list_paid_orders",
    resultClasses = {PurchaseOrder.class},
    parameters = {
        @StoredProcedureParameter(
            mode = ParameterMode.IN,
            type = Long.class
        )
    }
)
```

DTO SQL mapping example:

```java
@NamedStoredProcedureQuery(
    name = "PurchaseOrder.listPaidRows",
    procedureName = "list_paid_order_rows",
    resultSetMappings = {"PaidOrderRowMapping"},
    parameters = {
        @StoredProcedureParameter(
            mode = ParameterMode.IN,
            type = Long.class
        )
    }
)
```

In the DTO case, `PaidOrderRowMapping` must be declared via `@SqlResultSetMapping` on a managed type belonging to the persistence unit.

When executing:

```java
StoredProcedureQuery sp =
    em.createNamedStoredProcedureQuery(
        "PurchaseOrder.listPaidRows"
    );

sp.setParameter(1, customerId);
sp.execute();

List<PaidOrderRow> rows =
    ((List<?>) sp.getResultList()).stream()
        .map(PaidOrderRow.class::cast)
        .toList();
```

If the procedure returns multiple result sets, consider the order of `resultClasses`/`resultSetMappings` and `hasMoreResults()`; do not think a single mapping declaration automatically merges all rows from every result set into one list.

## 20. Calling procedures via Spring Data JPA

Spring Data JPA provides the `@Procedure` annotation for repository methods, encapsulating a stored procedure call when the parameter/result shape fits.

Conceptual example:

```java
public interface LoyaltyAccountRepository
        extends JpaRepository<LoyaltyAccount, Long> {

    @Procedure(name = "LoyaltyAccount.awardPoints")
    Integer awardPoints(
        Long customerId,
        Integer increment
    );
}
```

However, note:

- `@Procedure(name = "...")` in Spring Data can reference a **`@NamedStoredProcedureQuery` name**.
- `@Procedure(procedureName = "...")` references the **database procedure name** according to Spring Data semantics.
- Binding method arguments, IN/OUT parameters, and return values depends on metadata, parameter names, and provider capabilities.
- With multiple OUT parameters, Spring Data may support mapping results via its own mechanisms.
- Spring Data `@Procedure` is not Jakarta Persistence's `StoredProcedureQuery` interface.
- Repository code must be designed and tested against the **Spring Data JPA version** in use; do not assume a minimal interface method can invoke every database signature.

For procedures with multiple result sets or complex OUT parameters, a **custom repository** using `EntityManager.createStoredProcedureQuery(...)` usually gives clearer code and control over the result-reading sequence.

### When deeper control is needed

```java
@Repository
public class LoyaltyProcedureRepository {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public int award(long customerId, int delta) {
        StoredProcedureQuery sp =
            em.createStoredProcedureQuery(
                "award_loyalty_points"
            );

        sp.registerStoredProcedureParameter(
            1, Long.class, ParameterMode.IN
        );
        sp.registerStoredProcedureParameter(
            2, Integer.class, ParameterMode.IN
        );
        sp.registerStoredProcedureParameter(
            3, Integer.class, ParameterMode.OUT
        );

        sp.setParameter(1, customerId);
        sp.setParameter(2, delta);

        sp.execute();

        return ((Number) sp.getOutputParameterValue(3))
            .intValue();
    }
}
```

This is standard JPA calling directly under Spring, clearly illustrating the operations covered. For procedures with result sets/update counts, complete the result-consumption logic as shown in section 16.

---

## 21. StoredProcedureQuery inside a transaction

A read-only procedure may be called in a read-only transaction depending on design; a procedure with UPDATE/INSERT/DELETE must be treated as a **database write operation**.

Example:

```java
@Service
public class LoyaltyService {

    private final LoyaltyProcedureRepository procedures;

    public LoyaltyService(LoyaltyProcedureRepository procedures) {
        this.procedures = procedures;
    }

    @Transactional
    public int awardPoints(long customerId, int delta) {
        if (delta <= 0) {
            throw new IllegalArgumentException(
                "Points must be positive"
            );
        }

        return procedures.award(customerId, delta);
    }
}
```

Under standard Spring transaction management, `@Transactional` defines the transaction boundary; the repository participates in the current transaction with default propagation when invoked through the corresponding proxy.

### Execute does not mean committed

When:

```java
sp.execute();
```

runs, the procedure may have executed an UPDATE inside the transaction. But if the transaction has not yet committed:

- The changes can still be rolled back.
- A subsequent error can cause the entire transaction to fail.
- Database isolation determines when other transactions see the data.
- A procedure with its own SQL transaction control can alter this model or be rejected by the DBMS; do not arbitrarily place `COMMIT` inside a procedure called from a JPA-managed transaction.

**Do not treat `execute()` returning without throwing an exception as a guarantee that all changes are durable.** Commit and end-of-transaction constraints must still succeed.

## 22. Flushing before calling a procedure: when is it needed?

Suppose within the same persistence context:

```java
Customer customer = em.find(Customer.class, customerId);
customer.changeTier("GOLD");

// Then call a procedure that depends on Customer's tier
// to calculate loyalty points.
```

The `customer.tier` change is still only in managed Java state; the SQL UPDATE may be pending. If the procedure reads the Customer table directly, it may see the **old value** if JPA has not flushed the SQL UPDATE yet.

A proactive approach:

```java
customer.changeTier("GOLD");

em.flush(); // Push pending SQL to the DB within the transaction.

StoredProcedureQuery sp =
    em.createStoredProcedureQuery("recalculate_loyalty");
// register / bind parameters ...

sp.execute();
```

Key points:

- `flush()` does not commit.
- Flushing can synchronize **all** pending changes in the persistence context, not just Customer.
- `AUTO` flush mode may cause the provider to auto-sync before certain operations; exact timing with stored procedures, affected tables, and native/JDBC calls should not be assumed from ordinary JPQL query behavior.
- If the procedure depends on pending changes, an **explicit flush** at an intentional boundary clarifies ordering.
- If there are no relevant pending changes, there is no need to flush just because you are about to call a procedure.

Do not use `flush()` as a trick to "force a commit" before a procedure.

## 23. Managed entity data can become stale after a procedure

For example, the `loyalty_accounts` table currently has `points = 50`.

Within the same EntityManager:

```java
LoyaltyAccount account =
    em.find(LoyaltyAccount.class, 1001L);

// points = 50
```

Then call a procedure:

```java
// Stored procedure UPDATEs points to 75.
awardPoints(...);
```

The database may already have the value 75 in the transaction, but **the `account` entity in the persistence context may still hold `points = 50`**. Because:

- JPA dirty checking tracks changes made to managed entities in memory.
- The procedure executes SQL directly underneath the provider and **does not automatically update Java fields in every previously loaded managed object**.
- The first-level cache/persistence context may return the same object ID holding stale state.

This is a critical difference between modifying entities via domain methods and updating directly in the database.

### `refresh()` after a procedure

If you need to re-read the new state for a managed entity:

```java
LoyaltyAccount account =
    em.find(LoyaltyAccount.class, 1001L);

callAwardPointsProcedure(...);

em.refresh(account);

Integer updatedPoints = account.getPoints();
```

Assuming `getPoints()` exists and the procedure has completed its write inside the current transaction. `refresh` asks to reload database state into the managed entity.

Note: `refresh` can **overwrite unflushed changes** on the entity; if there are pending changes, you must decide whether to flush or roll back before refreshing according to business logic.

### `clear()` and reloading

You can:

```java
em.flush(); // When there are pending changes to keep.
callStoredProcedure(...);
em.clear();

LoyaltyAccount reloaded =
    em.find(LoyaltyAccount.class, customerId);
```

`clear()` detaches **all managed entities** from the persistence context. It is a heavy tool that can discard unflushed changes on other entities; do not use it indiscriminately just to get one updated point balance. For a specific entity, `refresh(account)` is usually more precise if used at the right moment.

## 24. Can you call a procedure and then continue modifying the same managed entity?

Example:

```java
LoyaltyAccount account = em.find(
    LoyaltyAccount.class, customerId
);

// Procedure updates points in the database.
callAwardPointsProcedure(...);

// Java Account may still hold old points.
account.setSomeOtherField("X");
```

If the provider later sends an UPDATE from the managed entity, there is a risk of overwriting the points column based on stale state, depending on the mapping, dirty checking, and the provider's SQL update strategy.

Take care:

- If a procedure and ORM update the same tables/rows in one transaction, design a clear **ordering**.
- Flush pending state before the procedure if the procedure depends on it.
- After the procedure, refresh relevant managed entities when they need further use.
- For some operations, choose not to keep the relevant entities in the persistence context simultaneously.
- Use `@Version` or an appropriate concurrency strategy when multiple transactions update concurrently.
- Do not assume a procedure increments the version field JPA uses unless the procedure is explicitly written to do so.

A stored procedure is **not an automatic extension of JPA dirty checking**.

## 25. Optimistic locking with @Version and procedures

Entity:

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

When JPA updates a managed entity, the provider may generate SQL like:

```sql
UPDATE loyalty_accounts
SET points = ?, version = ?
WHERE customer_id = ? AND version = ?;
```

But when a procedure directly runs:

```sql
UPDATE loyalty_accounts
SET points = points + p_increment
WHERE customer_id = p_customer_id;
```

it **does not automatically** guarantee updating `version` under JPA's optimistic locking rules.

Consequences:

- Another transaction holding a managed entity with an old version may fail to detect that the procedure changed the data if `version` did not change.
- Subsequent updates may overwrite state unexpectedly.
- If the procedure is responsible for updating `version`, it must apply the exact version strategy/condition required by the data model.
- Do not manually mutate `version` in the Java object to "match" the database without understanding the provider.

For data with write contention, design the procedure and JPA to follow one consistent concurrency policy. You can use row locks/database atomic updates, optimistic version checks, or versioned WHERE clauses, depending on requirements.

## 26. Stored procedures and atomicity

One benefit of a procedure is that it can run multiple SQL statements close to the database, for example:

```text
CALL settle_invoice:
  1. Check unpaid invoice
  2. Update invoice.status
  3. Insert ledger record
  4. Write audit marker
```

However, "multiple SQL statements in one procedure" **does not automatically guarantee atomicity in every environment**. Atomicity also depends on:

- Whether the procedure runs inside a real transaction.
- How the DBMS handles autocommit and transaction control.
- Whether the procedure executes `COMMIT`/`ROLLBACK` itself, and whether the DBMS allows it in the current call context.
- Whether there are side effects outside the database.
- Whether any trigger or operation uses a non-transactional storage engine.
- Whether the application rolls back the transaction when an exception occurs.

Design principle for JPA-managed transactions: **centralize transaction boundaries in the service**, avoiding uncontrolled internal `COMMIT` calls inside procedures if the entire use case must roll back together.

### A transaction combining entity changes and a procedure

```java
@Transactional
public void settleOrder(Long orderId) {
    PurchaseOrder order = em.find(
        PurchaseOrder.class, orderId
    );

    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    order.markForSettlement();

    em.flush();

    StoredProcedureQuery sp =
        em.createStoredProcedureQuery("settle_invoice");

    sp.registerStoredProcedureParameter(
        1, Long.class, ParameterMode.IN
    );

    sp.setParameter(1, orderId);
    sp.execute();

    // If the procedure changes order state,
    // refresh or reload per business requirements.
}
```

`PurchaseOrder.markForSettlement()` and the `settle_invoice` procedure are hypothetical business examples; they are not runnable APIs unless the domain/procedure is defined.

---

## 27. Procedure errors and transaction state

A procedure can fail due to:

- Unique/foreign key/check constraint violations.
- Target data not found for update.
- Invalid input signaled by the procedure via a DBMS mechanism.
- Deadlock or lock timeout.
- Missing `EXECUTE` privilege on the procedure or privileges on internal objects.
- Parameter count/type mismatch.
- Lost database connection.
- Errors in internal SQL.

JPA may throw `PersistenceException` or a provider-specific exception; Spring may translate/wrap them into `DataAccessException` types or transaction exceptions.

Example:

```java
@Transactional
public int award(long customerId, int delta) {
    StoredProcedureQuery sp =
        em.createStoredProcedureQuery("award_loyalty_points");

    // Register and bind parameters.

    sp.execute(); // May throw RuntimeException.
    return ((Number) sp.getOutputParameterValue(3))
        .intValue();
}
```

If `execute()` fails due to SQL/JDBC, **do not catch the error and continue using the same transaction and EntityManager as if nothing happened**. The transaction may be marked rollback-only or the database transaction may be aborted, leaving the persistence context out of sync.

Safe default approach:

1. Let the error propagate to the transaction boundary or mark for rollback appropriately.
2. Roll back the failed transaction.
3. Classify the error at an outer layer without leaking internal SQL.
4. Only retry in a new transaction when the cause is recoverable and business rules permit.
5. On retry, re-fetch required state rather than relying on managed objects from the failed transaction.

## 28. Output status codes and SQL exceptions do not replace each other

A procedure might choose to return:

```text
OUT status_code = 0    -> success
OUT status_code = 10   -> account does not exist
OUT status_code = 20   -> invalid point increment
```

This is a **procedure-specific business contract**, not a JPA enum.

One way to handle it:

```java
int status = ((Number) sp.getOutputParameterValue(2))
    .intValue();

switch (status) {
    case 0 -> handleSuccess();
    case 10 -> handleMissingAccount();
    case 20 -> handleInvalidIncrement();
    default -> throw new IllegalStateException(
        "Unknown procedure status"
    );
}
```

`handleSuccess`/`handleMissingAccount` are illustrative methods. Not every procedure uses OUT status codes.

Distinguish between:

- **SQL exception**: execution failed at the database/provider level, usually requiring rollback.
- **OUT status code**: a value the procedure actively computed and returned; you still need to know whether the procedure performed partial writes before returning that code.
- **Boolean from `execute()`**: shape of the first result set, not a status.
- **Update count**: number of rows affected by a statement, not an error code.

If a procedure returns `status=10` after partially updating data earlier, the service must decide whether to roll back per the business contract; do not infer that "returning a status code" means the database automatically rolled back.

## 29. REF_CURSOR and cursor-based results

Some DBMSs (notably Oracle, and PostgreSQL under appropriate mechanisms) support returning a row set via a cursor or reference cursor. JPA declares:

```java
ParameterMode.REF_CURSOR
```

**API skeleton** example:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "find_orders_cursor",
        "PaidOrderRowMapping"
    );

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);

// For example, void.class is used by some providers
// for REF_CURSOR; verify against your DBMS/provider.
sp.registerStoredProcedureParameter(
    2, void.class, ParameterMode.REF_CURSOR
);

sp.setParameter(1, customerId);

sp.execute();

// Exact way to read the result set/cursor
// depends on the provider/driver and actual procedure.
List<?> rows = sp.getResultList();
```

**Do not copy this code verbatim to call the MySQL procedure `list_paid_orders` from earlier.** MySQL procedures returning SELECT result sets usually do not require declaring `REF_CURSOR` like an Oracle-style cursor OUT parameter.

Notes:

- The DBMS must have a suitable routine supporting that cursor.
- Parameter registration order, `REF_CURSOR` registration type, and how the result set is retrieved must follow the driver/provider in use.
- Cursor lifetime can depend on the transaction and connection.
- A cursor can hold database resources until results are consumed/closed.
- Do not read a cursor after the transaction/connection has closed without specific support.
- If you only need to return a simple list of rows, a procedure returning a SELECT result set can be easier to use on DBMSs that support it.

`REF_CURSOR` is a useful capability for stored procedures with a cursor interface, **not a mandatory requirement for every `StoredProcedureQuery`**.

## 30. MySQL, PostgreSQL, Oracle, SQL Server: key differences

| DBMS | Common procedure capabilities | Points to verify |
|---|---|---|
| MySQL | `CREATE PROCEDURE`, `CALL`, IN/OUT/INOUT, SELECT result sets | Driver handling of OUT parameters and update counts; `DELIMITER` is a client command only |
| PostgreSQL | Separate functions and procedures; `CALL` for procedure, `SELECT` for function | OUT/INOUT rules, `refcursor`, implicit transactions, and driver/provider mapping |
| Oracle | PL/SQL packages/procedures, OUT, REF CURSOR | Schema/package-qualified names, parameter registration, cursor type, and dialect |
| SQL Server | Stored procedures with result sets, OUTPUT parameters, and return status | JDBC output parameter handling, multiple results/update counts, and named parameter support |

**A Java method using `StoredProcedureQuery` may look very similar across stacks, while the database routines do not share the same signature or semantics.**

For example, a PostgreSQL function:

```sql
SELECT * FROM find_paid_orders(1001);
```

is not automatically equivalent to:

```sql
CALL find_paid_orders(1001);
```

because the two statements may invoke different routine types. When migrating from a MySQL procedure to a PostgreSQL function, you cannot simply keep the same name and expect `StoredProcedureQuery` to handle the entire conversion.

### Managing vendor-specific behavior

Separate:

- **Domain contract**: "award points", "list orders".
- **Persistence adapter**: JPA procedure call and mapping.
- **DDL/migrations**: DBMS-specific procedure definitions.
- **Integration tests**: verify driver/provider against the target DB.

Avoid letting controller code know specific procedure names and OUT parameters. Those details belong in the repository/adapter.

---

## 31. Does StoredProcedureQuery create the procedure?

No. For example:

```java
em.createStoredProcedureQuery("award_loyalty_points");
```

only creates a Java query object pointing to a procedure **expected to already exist** in the database. JPA does not generate `CREATE PROCEDURE` DDL to create it.

In real projects, procedures are typically managed via:

- Flyway or Liquibase migrations.
- SQL scripts deployed alongside application versions.
- Database deployment pipelines.
- Reviewed schema change workflows.

When changing a procedure's signature:

```text
award_loyalty_points(IN customerId, IN increment, OUT points)
               ↓
award_loyalty_points(IN customerId, IN campaignId, IN increment, OUT points)
```

positional registration and types in Java must change accordingly. Otherwise, you may hit "wrong number/type of arguments" errors or, worse, pass **the right type with the wrong meaning** if parameters share compatible types.

A procedure name is not a version-independent contract.

## 32. Schemas and procedure names

Some databases support schema- or package-qualified procedures:

```text
loyalty.award_loyalty_points
billing.settlement_pkg.settle_invoice
```

JPA:

```java
em.createStoredProcedureQuery(
    "loyalty.award_loyalty_points"
);
```

How qualified names are supplied, quoting rules, case sensitivity, and search path privileges depend on the database/provider. Do not pass schema or procedure names directly from client input into execution code.

If a multi-tenant application uses schema-per-tenant, define a **controlled** schema-selection strategy at the persistence layer; do not use unchecked concatenation of user-supplied schema/procedure names.

## 33. StoredProcedureQuery does not automatically protect against SQL injection inside the procedure

Java calling:

```java
sp.setParameter(1, customerId);
```

binds the value, avoiding string concatenation in the call syntax.

However, inside the procedure itself, dangerous dynamic SQL can still exist:

```sql
-- Unsafe pattern if concatenating input directly into dynamic SQL:
SET @sql = CONCAT('SELECT * FROM orders WHERE code = ''',
                  p_code, '''');
```

If the procedure executes dynamic SQL built by directly concatenating input, injection can still occur **on the database side**.

Security rules:

1. Bind parameters at the JPA layer.
2. Inside the procedure, use static SQL or parameterize dynamic SQL per the DBMS.
3. Enforce `EXECUTE` privileges and data privileges inside the procedure.
4. Never accept free-form procedure names, schemas, or SQL text from requests.
5. Limit the kinds of operations the database account is allowed to perform.
6. Control SQL error exposure and sensitive data logging.
7. Enforce tenancy/authorization checks before calling the procedure and inside the DB where appropriate.

`StoredProcedureQuery` is an API layer, not an auditing mechanism or sandbox for all SQL invoked by a procedure.

## 34. Authorization for data access inside a procedure

A service might call:

```java
awardPoints(customerId, delta);
```

But who is authorized to award points to `customerId`?

Distinguish between:

- **API/user permission**: is the user allowed to award points?
- **DB account permission**: does the connection user have `EXECUTE` privilege on the procedure?
- **Inside-procedure permission**: which DBMS security model does the procedure execute under?
- **Tenant data permission**: does `customerId` belong to an authorized tenant?

A procedure `award_loyalty_points` that only receives `customerId` does not automatically know how the user was authenticated at the web layer. If the application passes an unauthorized `customerId`, the procedure can still update that account unless blocked by database policy.

Therefore, permission checks must be explicitly designed at the application/domain or database security layer. **Parameterizing a call does not mean business authorization has been enforced.**

## 35. Performance scenarios where stored procedures are worth considering

Stored procedures can offer benefits when:

- Combining multiple Java–database round trips into a single call.
- Performing set-based operations on many rows directly inside the DBMS.
- Reusing a query plan or complex SQL logic already tuned for the database.
- Running batch data work and returning a compact result.
- Avoiding loading an entire entity graph into the JVM just to compute an aggregate.

But there are also costs:

- Tight coupling to vendor-specific syntax and deployment.
- Harder debugging/observability than JPQL for some teams.
- Procedure and Java code versioning must be coordinated.
- Long procedures can hold locks/transactions for a long time.
- Putting too much application logic in the database complicates testing and authorization.
- Direct updates can make the persistence context stale.
- A procedure returning multiple large result sets still consumes network bandwidth, memory, and JDBC resources.

**You cannot conclude that stored procedures are always faster than JPQL or native SQL.** To decide, measure round trips, rows processed, query plans, lock contention, transaction duration, and operational cost on a representative workload.

## 36. StoredProcedureQuery or JDBC CallableStatement?

A classic JDBC call might use:

```java
try (CallableStatement call = connection.prepareCall(
        "{call award_loyalty_points(?, ?, ?)}")) {

    call.setLong(1, customerId);
    call.setInt(2, increment);
    call.registerOutParameter(3, Types.INTEGER);

    call.execute();

    int points = call.getInt(3);
}
```

JPA:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("award_loyalty_points");

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.registerStoredProcedureParameter(
    2, Integer.class, ParameterMode.IN
);
sp.registerStoredProcedureParameter(
    3, Integer.class, ParameterMode.OUT
);

sp.setParameter(1, customerId);
sp.setParameter(2, increment);
sp.execute();

Number points = (Number) sp.getOutputParameterValue(3);
```

Comparison:

| Criterion | JPA StoredProcedureQuery | JDBC CallableStatement |
|---|---|---|
| EntityManager integration | Yes | Must integrate connection/transaction separately |
| ParameterMode | `IN/OUT/INOUT/REF_CURSOR` | JDBC parameter APIs/Types |
| Entity/result set mapping | Leverages JPA mappings | Manual mapping or separate library |
| Control over JDBC vendor details | Through provider, with limits | Deeper |
| SQL/procedure portability | Still database-dependent | Also database-dependent |
| Ease of use in ORM service | Usually convenient | Requires care with connection/persistence context |
| When provider lacks niche feature | May be limited | Can use JDBC directly |

Do not call `connection.commit()` directly when the connection is managed by Spring/JPA's transaction manager, unless you truly understand and intend to override/control the transaction boundary.

If JDBC must be used from an ORM application, coordinate connections, flushes, and the persistence context carefully. Not every case requires "unwrapping" the `EntityManager` to call JDBC.

---

## 37. Distinguishing stored procedures from database triggers

| Criterion | Stored procedure | Trigger |
|---|---|---|
| Execution timing | Usually invoked explicitly by caller | Automatically fired on matching data events |
| JPA caller | `StoredProcedureQuery` or JDBC | Usually not invoked directly |
| Parameters | Can have IN/OUT/INOUT | Follows DB trigger mechanism |
| Results | Can return result sets/OUT | Does not necessarily return a result set to caller |
| Change tracking | Must understand SQL effects on DB | Can also make ORM state stale if trigger modifies columns |
| Versioning | Procedure migration | Trigger migration |

If a JPA INSERT fires a trigger that computes points, the application does **not** need to call `StoredProcedureQuery` for that trigger. If you need to invoke an explicit point-recalculation routine, `StoredProcedureQuery` is a separate option.

Both triggers and procedures can modify data outside normal dirty checking and require considering refresh/versioning.

## 38. A function return value is not a procedure OUT parameter

Database function example:

```sql
SELECT calculate_discount(1001, 500000);
```

This can return a scalar. That is a SQL query/function shape, not necessarily an OUT parameter registered via `ParameterMode.OUT`.

If you want to read a scalar function via SQL:

```java
Object raw = em.createNativeQuery(
    "SELECT calculate_discount(?, ?)"
)
.setParameter(1, customerId)
.setParameter(2, amount)
.getSingleResult();
```

This example is **database-specific native SQL**, not `StoredProcedureQuery`. SQL syntax and result type depend on the DBMS.

Some providers have dedicated mechanisms to register a function return parameter or invoke functions via JDBC escape syntax. Do not equate:

- SQL function return value;
- procedure OUT parameter;
- result set;
- SQL update count.

Your Java interface design should accurately reflect the database routine's contract.

## 39. Data types and NULL when binding procedure parameters

A procedure accepting BIGINT and DECIMAL:

```java
sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);

sp.registerStoredProcedureParameter(
    2, BigDecimal.class, ParameterMode.IN
);
```

If SQL requires decimal precision, binding `BigDecimal` is more suitable than `Double` when handling money.

### NULL input

```java
sp.setParameter(2, null);
```

can cause issues if the provider/driver cannot infer the right SQL type, or if the procedure does not allow NULL. Depending on the database, you may need explicit type registration, cast/type-specific handling, or default values in the procedure contract.

Important: **do not pass NULL thoughtlessly** for required parameters. Validate input in Java before calling the procedure, and place constraints/business checks in the database when needed.

### OUT NULL

If the procedure does not assign OUT or assigns SQL NULL:

```java
Object raw = sp.getOutputParameterValue(3);
```

it can be null. The DTO/domain API must define what that means. Do not immediately force it into a primitive `int` by unboxing:

```java
Integer count = (Integer) raw;
int value = count; // Possible NullPointerException.
```

### Returned numeric types

If the driver returns `BigDecimal` instead of `Integer`, `((Number) raw).intValue()` is a simple conversion but risks losing fractional digits or overflowing. For integer points with clear constraints, use consistent database/registration types; when precision is required, check range/scale before converting.

## 40. Avoid using procedures to bypass the entity lifecycle

An anti-pattern:

```java
// Order is managed.
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

// Call procedure to change Order status in the database.
callChangeOrderStatusProcedure(orderId, "PAID");

// Read status from the same old instance, assuming it updated.
String current = order.getStatus();
```

Here `current` may still hold the status prior to the procedure.

If the goal is to update a simple managed entity, usually all you need is:

```java
order.markPaid();
```

and rely on dirty checking/transactions. `StoredProcedureQuery` shines when logic genuinely belongs in the DB or there is a clear reason to call a routine.

Do not turn every CRUD operation into a stored procedure just because procedures seem "more powerful" or "guaranteed faster."

## 41. Order of operations when mixing JPA and procedures

A workflow that includes both managed updates and a procedure should have a clear order:

```text
BEGIN transaction
  1. Load managed entities needed for checks.
  2. Validate business rules and permissions.
  3. Modify entities via domain methods.
  4. Flush if the procedure must see earlier changes.
  5. Call the stored procedure.
  6. Consume result sets and OUT values.
  7. Refresh/reload entities changed by the procedure if needed.
  8. Commit transaction.
END
```

Not every use case needs all eight steps. Decision tree:

- Procedure only reads tables not modified by JPA? Explicit flush may not be needed.
- Procedure writes to tables with no associated managed entities? Refresh may not be needed.
- Procedure only returns a report? Handle DTO/result set without modifying entity state.
- Procedure and ORM both write the same row? Control versioning, flush, refresh, and ordering.

When a procedure is very long or has external side effects, review transaction boundaries and asynchronous architecture rather than keeping a database transaction open for too long.

## 42. Error handling and rollback in Spring

A service:

```java
@Transactional
public int awardPoints(long customerId, int increment) {
    return procedureRepository.award(customerId, increment);
}
```

If the procedure raises an SQL exception and the exception propagates out of the transactional method, Spring rolls back by default for many unchecked exceptions via its transaction interceptor.

Avoid:

```java
@Transactional
public int awardPoints(long customerId, int increment) {
    try {
        return procedureRepository.award(customerId, increment);
    } catch (PersistenceException ex) {
        // Unsafe: swallowing error and assuming transaction is healthy.
        return -1;
    }
}
```

Risks:

- The JDBC transaction may already be aborted.
- The transaction is marked rollback-only.
- The final commit fails even though the method returned -1.
- The persistence context may no longer be consistent.
- The caller assumes "partial success" when in fact it rolled back.

Usually safer: roll back the transaction and then **outside the boundary** translate the error into a business response. For retryable cases, create a **new transaction** and ensure idempotency.

### Error messages

Do not expose raw SQL, stack traces, procedure bodies, or database credentials to clients. You can return a stable error code such as:

```json
{
  "code": "LOYALTY_ACCOUNT_NOT_FOUND",
  "message": "Matching loyalty account not found"
}
```

To return accurate codes, distinguish business procedure errors from unknown database errors using structured error mapping rather than merely searching for English substrings in `SQLException.getMessage()`.

## 43. Controlling timeouts and resource usage

A stored procedure can run for a long time and hold locks and connections open.

In JPA, `Query` supports hints, though timeout enforcement for procedures depends on the provider/JDBC driver/database:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("rebuild_report");

sp.setHint(
    "jakarta.persistence.query.timeout",
    5000
);
```

The timeout hint value is typically interpreted in milliseconds in JPA, but **providers may not support it or may not be able to enforce an exact timeout in every scenario**. A procedure waiting on locks or executing SQL on the DB side may have its own timeout settings.

Distinguish between:

- Query timeout at the ORM/JDBC level.
- Transaction timeout in Spring/transaction manager.
- Database statement timeout.
- Lock wait timeout.
- Network/socket timeout.

Do not rely on a single hint to guarantee a procedure always terminates in exactly five seconds.

### Closing resources

JPA manages connections and result resources within the `EntityManager`/transaction lifecycle, but when a procedure returns cursors or large result sets, consume the data intentionally. Do not keep a `StoredProcedureQuery`/cursor alive across multiple requests or after the transaction has closed.

`EntityManager` is not thread-safe. Do not cache a mutable `StoredProcedureQuery` instance so multiple threads swap parameters on it.

## 44. Common errors when using StoredProcedureQuery

| Symptom | Possible cause | Resolution |
|---|---|---|
| Procedure not found | DDL not deployed, wrong schema/name/case | Check migrations and `procedureName` |
| Wrong number of parameters | DB signature differs from registration | Align positions, modes, and types |
| OUT parameter cannot be read | Not `execute()`d yet, wrong position/mode, or results not consumed | Read in proper order |
| `execute()` returns false even though DB wrote | `false` does not mean failure | Check exceptions and results |
| `getResultList()` reports no result set | Current result is an update count or procedure does not SELECT | Check `execute()`/`getUpdateCount()`/`hasMoreResults()` |
| Named parameter binding fails | DB/driver/provider does not support names | Use positional registration |
| `ClassCastException` from OUT | JDBC returns a different `Number` subtype | Check `Number` and convert safely |
| DTO mapping cannot find alias | Procedure SELECT missing SQL alias | Declare consistent `@SqlResultSetMapping` and SQL |
| Entity result missing fields | Procedure does not return all mapped entity columns | SELECT required mapped columns or use a DTO |
| Managed entity values remain stale | Procedure UPDATE did not update persistence context | `refresh`/reload at the right point |
| ORM overwrites values procedure just changed | Managed entity is stale and flushes later | Define flush/refresh/version strategy |
| Procedure does not see recent Java updates | Pending JPA changes not flushed yet | Flush before procedure when needed |
| Version not incremented after procedure | SQL in procedure bypassed `@Version` | Design consistent concurrency handling |
| `SQLException` caught and failed transaction reused | Transaction aborted/rollback-only | Roll back and create a new context/transaction |
| Multiple results exist but only one read | Procedure returns update counts + multiple result sets | Iterate with `hasMoreResults()` |
| OUT returns null and causes NPE | Procedure did not assign it or value is nullable | Check null per contract |
| Function cannot be called via procedure query | DB distinguishes functions from `CALL` | Use API/SQL matching routine type |
| SQL works in MySQL but fails in PostgreSQL | Routine language/dialect differs | Implement vendor-appropriate migrations and adapters |
| Query timeout hint has no effect | Provider/driver/DB does not support it | Configure timeouts across multiple layers |
| `EXECUTE` permission error | DB account lacks privilege | Grant least-privilege permissions |
| Another tenant's data modified | Only ID passed, missing authorization | Enforce tenant and business authorization |
| Huge result set causes high memory | Procedure SELECT unbounded | Page/filter/stream per supported driver |
| Named query points to wrong procedure | Confused `name` with `procedureName` | Separate metadata name and DB name |
| Fails when called outside transaction | Procedure writes data without an active transaction | Place transaction boundary at the service |
| Multiple threads mutate same `StoredProcedureQuery` | Mutable query object is not thread-safe | Create a query per call inside the appropriate `EntityManager` |

## 45. Code-reading exercises

### Scenario A: `execute() == false`

```java
boolean result = sp.execute();

if (!result) {
    throw new IllegalStateException("Procedure failed");
}
```

**Issue:** `false` only indicates that the current result is not a result set. If the procedure only performs an update + OUT, the call may have succeeded.

### Scenario B: calling `getOutputParameterValue` before `execute()`

```java
Object out = sp.getOutputParameterValue(3);
sp.execute();
```

**Issue:** The procedure has not executed yet, so the output has no valid value. Execute first and read results in sequence.

### Scenario C: OUT parameter set like an IN parameter

```java
sp.registerStoredProcedureParameter(
    3, Integer.class, ParameterMode.OUT
);
sp.setParameter(3, 0);
```

**Issue:** A pure OUT parameter does not accept input values. Do not bind it like IN; only retrieve output after the procedure completes.

### Scenario D: wrong positional parameters

Procedure signature:

```text
award_loyalty_points(customer_id BIGINT, increment INT, new_points OUT INT)
```

Java:

```java
sp.setParameter(1, increment);
sp.setParameter(2, customerId);
```

**Issue:** Can cause a type error or, worse, wrong business logic if parameter types are compatible. Always match the **DB declaration order**.

### Scenario E: procedure updates an already-managed row

```java
LoyaltyAccount a = em.find(LoyaltyAccount.class, id);
callAwardPointsProcedure(id, 10);
System.out.println(a.getPoints());
```

**Issue:** `a` may still hold the old point balance. Call `refresh(a)` when you need to see the new database state within the transaction and have no pending changes to preserve.

### Scenario F: procedure reads unflushed Java state

```java
order.markPaid();
callReportProcedure(order.getId());
```

**Issue:** The procedure may read the old status if the SQL UPDATE has not been flushed yet. Consider `em.flush()` before the call according to the workflow.

### Scenario G: `REF_CURSOR` on a MySQL SELECT procedure

**Issue:** A procedure returning a result set via SELECT does not automatically require registering `REF_CURSOR`. Read the result set per the MySQL/JDBC/JPA contract; `REF_CURSOR` is a cursor feature specific to certain DBMSs.

### Scenario H: entity result when only SELECTing ID

**Issue:** JPA needs matching columns to hydrate an entity; an ID-only query should use scalar/DTO mapping if you do not intend to construct a full entity.

### Scenario I: procedure returning an update count and a result set

**Issue:** Do not call `getResultList()` immediately when `execute()` returns false. Check the current update count and advance with `hasMoreResults()`.

### Scenario J: procedure with an internal `COMMIT`

**Issue:** Committing inside a procedure may not be allowed by the DBMS inside a JPA-managed transaction or may break full use-case rollback. Design consistent transaction boundaries and verify per vendor.

## 46. Self-check questions

**Q1.** Does `StoredProcedureQuery` automatically create the database procedure?

No. It calls a procedure already deployed in the DB. DDL/migrations manage creating and modifying procedures.

**Q2.** How does `INOUT` differ from `OUT`?

`INOUT` both accepts input and returns output. `OUT` only returns output.

**Q3.** Where do positional procedure parameters start?

At **1** in JPA registration/binding, not 0.

**Q4.** Does `execute()` returning `false` mean the procedure failed?

No. It represents the shape of the current result, not an error code.

**Q5.** Can entities be returned from a procedure's result set?

Yes, if the result set and mapping match, e.g., `createStoredProcedureQuery("name", PurchaseOrder.class)`.

**Q6.** Can DTOs be returned from a result set?

Yes, via `@SqlResultSetMapping + @ConstructorResult` and the overload taking the mapping name.

**Q7.** Why is `em.flush()` needed before some procedures?

So the procedure sees pending SQL changes in the persistence context when business rules require it, without committing early.

**Q8.** Why might `em.refresh()` be needed after a procedure?

Because SQL inside the procedure can update the DB without automatically updating the state of managed entities already in the context.

**Q9.** Does JPA guarantee that named stored procedure parameters work on every DB?

Do not assume it; verify provider/driver support and prefer positional registration when portability is uncertain.

**Q10.** When should JDBC `CallableStatement` be used instead of `StoredProcedureQuery`?

When deep vendor/JDBC features are needed that the JPA abstraction cannot express or support properly, while managing connections/transactions carefully.

## 47. Workflow for designing a reliable stored procedure call

When a service is tasked with calling a procedure, walk through this checklist of questions:

**1. Is the DB routine a procedure or a function?** Determine the call syntax and actual return mechanism.

**2. Which schema/package holds the procedure name?** Ensure migrations have deployed it to the right database.

**3. What parameters are in the signature?** Document order, mode, SQL type, Java type, and nullability.

**4. What does the procedure return?** Only OUT, one result set, multiple result sets, update counts, or a cursor?

**5. Which result set mapping fits?** Full entity, DTO via `SqlResultSetMapping`, or scalar values?

**6. Who manages the transaction?** Avoid internal `COMMIT` when the service needs atomicity of a JPA transaction.

**7. Does the procedure read data just modified via JPA?** If yes, decide on flushing beforehand.

**8. Does the procedure write to tables of managed entities?** If yes, decide on appropriate refresh/reload/clear and keep `@Version` consistent.

**9. How are business/database errors represented?** Exceptions, OUT status codes, SQLSTATE/vendor codes?

**10. How important is portability?** When using DB-specific procedures, isolate adapters and migrations by vendor.

**11. Is there tenant/user security?** Bind inputs, verify privileges, and avoid unsafe dynamic SQL.

**12. What about performance, timeouts, and locks?** Measure round trips, execution time, returned row counts, and contention.

**13. Has integration testing been run against the real DB?** Stored procedure behavior, OUT handling, and cursor support depend on the vendor/driver.

Decision diagram:

```mermaid
flowchart TD
    A[Need to execute data operation] --> B{Routine already in DB or strong reason for procedure?}
    B -->|No| C[Prefer JPQL / Criteria / entity lifecycle]
    B -->|Yes| D{Procedure or function?}
    D -->|Scalar function| E[Consider native SQL / suitable function API]
    D -->|Procedure| F[StoredProcedureQuery]
    F --> G[Register parameter modes and types]
    G --> H[Bind IN / INOUT]
    H --> I[Flush pending changes if procedure needs them]
    I --> J[execute inside transaction]
    J --> K[Consume result sets / update counts]
    K --> L[Read OUT / INOUT]
    L --> M[Refresh managed entities if DB was updated]
    M --> N[Commit or roll back based on outcome]
```

## 48. Summary

The role of `StoredProcedureQuery` in JPA is to **integrate database stored procedures into the persistence layer of a Java application**. It focuses on **invocation, parameters, results, and transaction coordination**, rather than turning SQL logic inside procedures into part of JPA dirty checking.

Basic usage:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("award_loyalty_points");

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.registerStoredProcedureParameter(
    2, Integer.class, ParameterMode.IN
);
sp.registerStoredProcedureParameter(
    3, Integer.class, ParameterMode.OUT
);

sp.setParameter(1, customerId);
sp.setParameter(2, delta);

sp.execute();

Number newBalance =
    (Number) sp.getOutputParameterValue(3);
```

Key principles:

1. **Procedures are created and managed by the database**, not by `StoredProcedureQuery`.
2. **`ParameterMode`** describes data direction: `IN`, `OUT`, `INOUT`, `REF_CURSOR`.
3. **`execute()` returns a Boolean about the result set**, not a business success flag.
4. **OUT values are read after execution**; if there are multiple result sets/update counts, consume them in proper order.
5. **Result sets can be mapped to entities or DTOs** with appropriate result mappings.
6. **`@NamedStoredProcedureQuery` declares the call** to avoid repeating procedure metadata.
7. **Transactions must be clearly defined**: `execute` does not replace `commit`, and SQL errors usually require rollback.
8. **Flush before and refresh after** when the procedure interacts with the state of JPA-managed entities.
9. **JPA does not make SQL dialects portable**; signature, procedure/function, and cursor support differ across MySQL, PostgreSQL, Oracle, and SQL Server.
10. **Security, concurrency, and performance** remain design responsibilities of both the application and the database.

When these points are properly understood, `StoredProcedureQuery` is an effective tool for leveraging legacy stored procedures or centralized database operations while maintaining a clear boundary between **ORM-managed entities**, **database-executed logic**, and **the service's business contract**.
