# Registering IN, OUT, and INOUT Parameters

## 1. Why must parameters be registered when calling a stored procedure?

In Jakarta Persistence (JPA), a **stored procedure** is a program defined and executed inside the database management system. Unlike a regular `SELECT` statement, a procedure can simultaneously accept input data, return one or more values through **output parameters**, update multiple tables, or return result sets.

For example, an application needs to calculate an order's value after discount using logic stored in the database:

- Accept an **order ID**.
- Accept a **discount percentage**.
- Accept a **call counter** and update it.
- Return the **subtotal before discount**.
- Return the **total after discount**.

Illustrative procedure signature:

```sql
CREATE PROCEDURE quote_order(
    IN    p_order_id          BIGINT,
    IN    p_discount_percent  DECIMAL(5,2),
    INOUT p_call_count        INT,
    OUT   p_subtotal          DECIMAL(14,2),
    OUT   p_total             DECIMAL(14,2)
)
...
```

When calling it with JPA, we must tell the provider **which parameter is input, which is output, and which is both read and written**, while also registering the corresponding Java types.

JPA provides:

- `EntityManager.createStoredProcedureQuery(...)` to create a procedure call.
- `StoredProcedureQuery.registerStoredProcedureParameter(...)` to register each parameter.
- `ParameterMode.IN`, `ParameterMode.OUT`, `ParameterMode.INOUT` to declare parameter direction.
- `setParameter(...)` to pass values for input parameters.
- `execute()` to execute.
- `getOutputParameterValue(...)` to retrieve output values.
- `@NamedStoredProcedureQuery` to declare named procedure metadata and reuse it.

**Registering parameters does not mean the procedure has been called.** It is the step of preparing the contract between Java and the database; the procedure only executes when the application triggers it via the corresponding API.

## 2. Overview of the stored procedure call flow

```text
Java application
    |
    | 1. createStoredProcedureQuery("quote_order")
    v
StoredProcedureQuery
    |
    | 2. register parameter 1: Long, IN
    |    register parameter 2: BigDecimal, IN
    |    register parameter 3: Integer, INOUT
    |    register parameter 4: BigDecimal, OUT
    |    register parameter 5: BigDecimal, OUT
    |
    | 3. setParameter(1, 101L)
    |    setParameter(2, 10.00)
    |    setParameter(3, 4)
    v
JPA provider / JDBC driver
    |
    | 4. execute()
    v
Database procedure
    |
    | Read IN parameters
    | Read and modify INOUT
    | Assign values to OUT
    v
JPA provider
    |
    | 5. getOutputParameterValue(3) -> 5
    |    getOutputParameterValue(4) -> 920000.00
    |    getOutputParameterValue(5) -> 828000.00
    v
Application reads results
```

Key takeaways:

1. **Register:** describe parameter position or name, type, and direction.
2. **Pass:** set initial values for `IN` and `INOUT`.
3. **Execute:** the procedure runs in the database under the connection's transaction and privileges.
4. **Retrieve:** read `OUT` parameters and post-processing values of `INOUT`.

For procedures that also return result sets or update counts, you must also understand the order of **consuming results** before reading OUT; later sections explain this.

## 3. Three parameter directions: IN, OUT, and INOUT

### 3.1. Meaning

| Direction | What does the database receive? | What can the database return? | What must Java do? |
|---|---|---|---|
| `IN` | Input value provided by caller | Does not return a result via OUT for this parameter | Register `IN` and `setParameter` |
| `OUT` | Does not require input value from caller | Value assigned by the procedure to return | Register `OUT`, execute, call `getOutputParameterValue` |
| `INOUT` | Initial input value | Value after procedure processing | Register `INOUT`, `setParameter` before, `getOutputParameterValue` after |

`IN` is used for values only read by the procedure. `OUT` is used for values computed by the procedure. `INOUT` serves both roles.

### 3.2. IN: read-only input by contract

Example:

```sql
IN p_order_id BIGINT
```

Java:

```java
procedure.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
procedure.setParameter(1, 101L);
```

This tells the provider that positional parameter 1 is a `Long` and must be provided before execution.

### 3.3. OUT: output

Example:

```sql
OUT p_subtotal DECIMAL(14,2)
```

Java:

```java
procedure.registerStoredProcedureParameter(
    4, BigDecimal.class, ParameterMode.OUT
);

// Do not call setParameter(4, ...) for pure OUT.
procedure.execute();

BigDecimal subtotal = (BigDecimal)
    procedure.getOutputParameterValue(4);
```

The caller **does not need and should not** set an initial value for an OUT-only parameter. The procedure must assign a value or return NULL per the database contract.

### 3.4. INOUT: updated input

Example:

```sql
INOUT p_call_count INT
```

Java:

```java
procedure.registerStoredProcedureParameter(
    3, Integer.class, ParameterMode.INOUT
);

procedure.setParameter(3, 4);
procedure.execute();

Integer nextCount = (Integer)
    procedure.getOutputParameterValue(3);
```

If the procedure increments by one, the returned value is 5. Crucially: **the passed-in Java variable is not automatically modified by an assignment inside the procedure**. We retrieve the new value through `getOutputParameterValue`.

### 3.5. Do not confuse INOUT with a Java reference variable

```java
Integer count = 4;
procedure.setParameter(3, count);
procedure.execute();

System.out.println(count); // Still 4.
```

`Integer` is an input value for the call. The database does not "mutate the application's Java variable."

```java
count = (Integer) procedure.getOutputParameterValue(3);
System.out.println(count); // Value returned from the procedure.
```

The right mental model is **bidirectional value exchange over JDBC/JPA**, not passing a direct pointer to the database.

## 4. Standard API in Jakarta Persistence

### 4.1. Imports

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;

import java.math.BigDecimal;
```

For code using Jakarta Persistence, the package is `jakarta.persistence`. In legacy JPA 2.x projects, the package is usually `javax.persistence`. **Do not mix annotations/APIs from both namespaces** in the same configuration if dependencies are incompatible.

### 4.2. Creating a call

```java
StoredProcedureQuery procedure =
    em.createStoredProcedureQuery("quote_order");
```

The string `"quote_order"` is the **procedure name in the database**, not an entity name or a JPQL query name. Depending on schema/catalog and provider, a schema-qualified name or database search path configuration may be needed.

### 4.3. Positional registration

```java
procedure.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);

procedure.registerStoredProcedureParameter(
    2, BigDecimal.class, ParameterMode.IN
);

procedure.registerStoredProcedureParameter(
    3, Integer.class, ParameterMode.INOUT
);

procedure.registerStoredProcedureParameter(
    4, BigDecimal.class, ParameterMode.OUT
);

procedure.registerStoredProcedureParameter(
    5, BigDecimal.class, ParameterMode.OUT
);
```

In the positional approach, registration order must match the **order in the procedure signature** used by the database/provider.

### 4.4. Named registration

```java
procedure.registerStoredProcedureParameter(
    "p_order_id", Long.class, ParameterMode.IN
);

procedure.registerStoredProcedureParameter(
    "p_discount_percent",
    BigDecimal.class,
    ParameterMode.IN
);

procedure.registerStoredProcedureParameter(
    "p_call_count",
    Integer.class,
    ParameterMode.INOUT
);

procedure.registerStoredProcedureParameter(
    "p_subtotal",
    BigDecimal.class,
    ParameterMode.OUT
);

procedure.registerStoredProcedureParameter(
    "p_total",
    BigDecimal.class,
    ParameterMode.OUT
);
```

JPA provides a named registration API, but the level of support for **named parameters on stored procedures** depends on the database, JDBC driver, and provider. Do not treat a provider accepting names in one environment as a guarantee that every other DB behaves identically.

### 4.5. Do not mix names and positions arbitrarily

Choose **one consistent style** per call:

- Register positions 1–5, use `setParameter(1, ...)` and `getOutputParameterValue(4)`.
- Or register by name, use `setParameter("p_order_id", ...)` and `getOutputParameterValue("p_subtotal")`.

Mixing names and positions can cause mapping errors, especially with JDBC drivers that do not support named binding for stored procedures.

### 4.6. JPA also has `REF_CURSOR`

`ParameterMode` also includes `REF_CURSOR` for certain cursor result types from procedures. **It is not INOUT and does not replace scalar OUT**. Databases have differing cursor models, so this lesson focuses on the three directions `IN`, `OUT`, and `INOUT`.

## 5. Preparing the database: an example procedure with all three directions

So the Java example can run and produce predictable results, we use **MySQL 8.x**. The DDL/SQL below uses MySQL syntax for illustration, not portable SQL for every DBMS.

### 5.1. Creating the tables

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(14,2) NOT NULL,
    CONSTRAINT fk_lines_orders
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    CONSTRAINT ck_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_price_nonnegative CHECK (unit_price >= 0)
);
```

### 5.2. Sample data

```sql
INSERT INTO purchase_orders (id)
VALUES (101);

INSERT INTO order_lines (id, order_id, quantity, unit_price)
VALUES
    (1, 101, 2, 400000.00),
    (2, 101, 1, 120000.00);
```

Total for Order 101:

```text
2 × 400000.00 = 800000.00
1 × 120000.00 = 120000.00
--------------------------
Subtotal        = 920000.00

10% discount
Total           = 828000.00
```

### 5.3. Creating the `quote_order` procedure

```sql
DELIMITER //

CREATE PROCEDURE quote_order(
    IN    p_order_id BIGINT,
    IN    p_discount_percent DECIMAL(5,2),
    INOUT p_call_count INT,
    OUT   p_subtotal DECIMAL(14,2),
    OUT   p_total DECIMAL(14,2)
)
BEGIN
    IF p_order_id IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Order ID is required';
    END IF;

    IF p_discount_percent IS NULL
       OR p_discount_percent < 0
       OR p_discount_percent > 100 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Invalid discount percent';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM purchase_orders o
        WHERE o.id = p_order_id
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Order not found';
    END IF;

    SELECT COALESCE(
        SUM(l.quantity * l.unit_price),
        0
    )
    INTO p_subtotal
    FROM order_lines l
    WHERE l.order_id = p_order_id;

    SET p_call_count =
        COALESCE(p_call_count, 0) + 1;

    SET p_total = ROUND(
        p_subtotal * (100 - p_discount_percent) / 100,
        2
    );
END //

DELIMITER ;
```

**Notes on MySQL:**

- `DELIMITER` is a directive for certain **SQL clients** like the MySQL CLI to submit the entire `CREATE PROCEDURE` block; it is not an SQL statement executed over JDBC as part of JPA.
- The `IN`, `OUT`, and `INOUT` syntax here follows MySQL. PostgreSQL, SQL Server, and Oracle have different procedural rules, data types, and calling conventions.
- `SELECT ... INTO p_subtotal` assigns to a procedure variable and **does not generate a SELECT result set for Java to iterate** in this example.
- `p_call_count` is only a parameter that is updated and returned, **not a persistent counter stored** in a table.
- This procedure computes a quote rather than inserting a new Order; if a procedure performs DML, transaction and concurrency handling must be designed accordingly.

### 5.4. Testing with an SQL client

```sql
SET @call_count = 4;
SET @subtotal = NULL;
SET @total = NULL;

CALL quote_order(
    101,
    10.00,
    @call_count,
    @subtotal,
    @total
);

SELECT
    @call_count AS call_count,
    @subtotal AS subtotal,
    @total AS total;
```

Expected:

| call_count | subtotal | total |
|---:|---:|---:|
| 5 | 920000.00 | 828000.00 |

The variables `@call_count`, `@subtotal`, and `@total` are **MySQL connection session variables** for the SQL client example. In Java/JPA, use `StoredProcedureQuery` so the database/JDBC returns outputs; **do not rely on custom session variables shared through a connection pool**.

## 6. Complete JPA example: positional registration

### 6.1. Initializing StoredProcedureQuery

```java
StoredProcedureQuery procedure =
    em.createStoredProcedureQuery("quote_order");

procedure.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
procedure.registerStoredProcedureParameter(
    2, BigDecimal.class, ParameterMode.IN
);
procedure.registerStoredProcedureParameter(
    3, Integer.class, ParameterMode.INOUT
);
procedure.registerStoredProcedureParameter(
    4, BigDecimal.class, ParameterMode.OUT
);
procedure.registerStoredProcedureParameter(
    5, BigDecimal.class, ParameterMode.OUT
);
```

### 6.2. Passing inputs

```java
procedure.setParameter(1, 101L);
procedure.setParameter(2, new BigDecimal("10.00"));
procedure.setParameter(3, 4);
```

Do not call `setParameter(4, ...)` or `setParameter(5, ...)` because they are pure OUT.

### 6.3. Executing and retrieving outputs

```java
procedure.execute();

Integer count = (Integer)
    procedure.getOutputParameterValue(3);

BigDecimal subtotal = (BigDecimal)
    procedure.getOutputParameterValue(4);

BigDecimal total = (BigDecimal)
    procedure.getOutputParameterValue(5);

System.out.println(count);     // 5
System.out.println(subtotal);  // 920000.00
System.out.println(total);     // 828000.00
```

The example procedure produces no returned result set, so OUT can be read immediately after `execute()` finishes under a compatible provider/driver. **If a procedure has result sets or update counts, process them before retrieving OUT to remain compatible with drivers/databases that require that order.**

### 6.4. Java method encapsulating the result

Define a record:

```java
package com.example.shop.reporting;

import java.math.BigDecimal;

public record OrderQuote(
    long orderId,
    int callCount,
    BigDecimal subtotal,
    BigDecimal total
) {}
```

Create a helper to call the procedure:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;

import java.math.BigDecimal;
import java.util.Objects;

public final class OrderQuoteProcedure {

    private OrderQuoteProcedure() {
    }

    public static OrderQuote calculate(
            EntityManager em,
            long orderId,
            BigDecimal discountPercent,
            int initialCallCount) {

        Objects.requireNonNull(em, "em");
        Objects.requireNonNull(
            discountPercent, "discountPercent");

        StoredProcedureQuery sp =
            em.createStoredProcedureQuery("quote_order");

        sp.registerStoredProcedureParameter(
            1, Long.class, ParameterMode.IN
        );
        sp.registerStoredProcedureParameter(
            2, BigDecimal.class, ParameterMode.IN
        );
        sp.registerStoredProcedureParameter(
            3, Integer.class, ParameterMode.INOUT
        );
        sp.registerStoredProcedureParameter(
            4, BigDecimal.class, ParameterMode.OUT
        );
        sp.registerStoredProcedureParameter(
            5, BigDecimal.class, ParameterMode.OUT
        );

        sp.setParameter(1, orderId);
        sp.setParameter(2, discountPercent);
        sp.setParameter(3, initialCallCount);

        sp.execute();

        Number countValue =
            (Number) sp.getOutputParameterValue(3);

        BigDecimal subtotal =
            (BigDecimal) sp.getOutputParameterValue(4);

        BigDecimal total =
            (BigDecimal) sp.getOutputParameterValue(5);

        return new OrderQuote(
            orderId,
            countValue.intValue(),
            subtotal,
            total
        );
    }
}
```

Using `Number` for the counter on read lets the code accept cases where JDBC/the provider returns a compatible numeric type even though registration specified `Integer.class`. For OUT DECIMAL, the example expects `BigDecimal`. If a provider/database returns another type, handle mapping/conversion explicitly rather than casting by assumption.

### 6.5. Transaction boundaries

In a Java SE application using `RESOURCE_LOCAL`:

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    OrderQuote quote = OrderQuoteProcedure.calculate(
        em,
        101L,
        new BigDecimal("10.00"),
        4
    );

    em.getTransaction().commit();

    System.out.println(quote);
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

`emf` is a configured `EntityManagerFactory`, and the corresponding classes must be imported. Even though the example procedure is primarily read-only, designing explicit transaction boundaries avoids confusion with real procedures that execute DML or require isolation. In Spring/Jakarta EE, transactions are usually managed by the framework/container; do not open a `RESOURCE_LOCAL` transaction manually inside a JTA context.

## 7. Named registration instead of positional

### 7.1. Named example

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("quote_order");

sp.registerStoredProcedureParameter(
    "p_order_id",
    Long.class,
    ParameterMode.IN
);

sp.registerStoredProcedureParameter(
    "p_discount_percent",
    BigDecimal.class,
    ParameterMode.IN
);

sp.registerStoredProcedureParameter(
    "p_call_count",
    Integer.class,
    ParameterMode.INOUT
);

sp.registerStoredProcedureParameter(
    "p_subtotal",
    BigDecimal.class,
    ParameterMode.OUT
);

sp.registerStoredProcedureParameter(
    "p_total",
    BigDecimal.class,
    ParameterMode.OUT
);

sp.setParameter("p_order_id", 101L);
sp.setParameter(
    "p_discount_percent",
    new BigDecimal("10.00")
);
sp.setParameter("p_call_count", 4);

sp.execute();

Number count = (Number)
    sp.getOutputParameterValue("p_call_count");

BigDecimal subtotal = (BigDecimal)
    sp.getOutputParameterValue("p_subtotal");

BigDecimal total = (BigDecimal)
    sp.getOutputParameterValue("p_total");
```

Names in code must match the parameters recognized by the **procedure/database/provider**. Do not treat arbitrary Java parameter names as automatic aliases of the SQL signature.

### 7.2. Advantages of named registration

- Code can be easier to read when a procedure has many parameters.
- Reduces the risk of forgetting what position 4 or 5 means.
- Makes intent between Java and SQL explicit.

### 7.3. Portability limitations

JPA defines a named API, but some databases/JDBC drivers do not support named stored procedure parameters in the way the provider expects. In that case, the call can fail at registration, binding, or execution.

For multi-DB systems or when drivers have limitations, **positional registration** is usually a safer starting point after verifying the signature and driver behavior.

### 7.4. Changing parameter order in the database

If using positions and a DBA changes the procedure signature from:

```sql
IN p_order_id,
IN p_discount_percent,
INOUT p_call_count,
OUT p_subtotal,
OUT p_total
```

to a different order, Java code must be updated accordingly. Using names can reduce order dependency **on environments that properly support named binding**, but does not eliminate impacts from schema changes, parameter renames, type changes, or execution privileges.

**A stored procedure signature is a contract that must be versioned.**

## 8. `@NamedStoredProcedureQuery`: declare once, call in many places

### 8.1. When to use named stored procedure metadata?

If a procedure is called from multiple services or the codebase wants to centralize signatures in JPA metadata, you can use:

```java
@NamedStoredProcedureQuery(
    name = "OrderQuote.calculate",
    procedureName = "quote_order",
    parameters = {
        @StoredProcedureParameter(
            name = "p_order_id",
            mode = ParameterMode.IN,
            type = Long.class
        ),
        @StoredProcedureParameter(
            name = "p_discount_percent",
            mode = ParameterMode.IN,
            type = BigDecimal.class
        ),
        @StoredProcedureParameter(
            name = "p_call_count",
            mode = ParameterMode.INOUT,
            type = Integer.class
        ),
        @StoredProcedureParameter(
            name = "p_subtotal",
            mode = ParameterMode.OUT,
            type = BigDecimal.class
        ),
        @StoredProcedureParameter(
            name = "p_total",
            mode = ParameterMode.OUT,
            type = BigDecimal.class
        )
    }
)
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    protected PurchaseOrder() {}
}
```

Required imports:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.NamedStoredProcedureQuery;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureParameter;
import jakarta.persistence.Table;
import java.math.BigDecimal;
```

The entity snippet here only illustrates **where to place metadata annotations**. If the application already has a complete `PurchaseOrder`, add the annotation to the existing entity rather than creating two same-named entities mapped to the same table arbitrarily.

### 8.2. Distinguishing the two names

```java
name = "OrderQuote.calculate"
procedureName = "quote_order"
```

- `name`: the **named query name in JPA metadata**, used in Java when calling `createNamedStoredProcedureQuery`.
- `procedureName`: the **actual procedure name in the database**.

The two names can differ; do not mistakenly think `createNamedStoredProcedureQuery("quote_order")` is right when metadata declares `name="OrderQuote.calculate"`.

### 8.3. Executing the named mapping

```java
StoredProcedureQuery sp =
    em.createNamedStoredProcedureQuery(
        "OrderQuote.calculate"
    );

sp.setParameter("p_order_id", 101L);

sp.setParameter(
    "p_discount_percent",
    new BigDecimal("10.00")
);

sp.setParameter("p_call_count", 4);

sp.execute();

Number count = (Number)
    sp.getOutputParameterValue("p_call_count");

BigDecimal subtotal = (BigDecimal)
    sp.getOutputParameterValue("p_subtotal");

BigDecimal total = (BigDecimal)
    sp.getOutputParameterValue("p_total");
```

With this approach, **the metadata has already registered the parameters** via annotations. There is no need to repeat every manual `registerStoredProcedureParameter` call on each execution.

### 8.4. Named metadata does not create the procedure in the database

The `@NamedStoredProcedureQuery` annotation **does not replace `CREATE PROCEDURE`**. It only tells JPA how to call it. The actual procedure must exist in the right schema/database used by the connection, have a compatible signature, and the caller must have `EXECUTE` privilege.

In deployment, manage procedures as schema artifacts via migrations (Flyway/Liquibase or an equivalent mechanism) appropriate for the system; do not assume JPA auto-generates procedure bodies when creating entity tables.

### 8.5. One entity can declare multiple named procedures

JPA supports the `@NamedStoredProcedureQueries` container for placing multiple definitions. They can reference different procedures for different use cases. However, avoid dumping completely unrelated metadata onto one entity just because "an annotation needs a place to sit"; an intentional entity or persistence metadata structure is easier to maintain.

## 9. Registering matching Java and SQL types

### 9.1. Reference mapping table

| SQL type in example | Direction | Suitable Java type | Notes |
|---|---|---|---|
| `BIGINT` | IN | `Long.class` | IDs or large integers |
| `INT` | INOUT | `Integer.class` | Can be read via `Number` if driver returns another numeric wrapper |
| `DECIMAL(5,2)` | IN | `BigDecimal.class` | Percentages; do not use `double` arbitrarily |
| `DECIMAL(14,2)` | OUT | `BigDecimal.class` | Monetary values |
| `VARCHAR` | OUT | `String.class` | Return messages or result codes |
| `DATE` | IN/OUT | `LocalDate.class` when supported by provider/driver | Check version and database mapping |
| `TIMESTAMP` | IN/OUT | `LocalDateTime.class`/`Instant.class` depending on semantics and provider | Distinguish timezone and actual SQL type |
| `BOOLEAN` or equivalent | IN/OUT | `Boolean.class` when supported | Some DBs represent booleans as numbers/bits differently |

This table is only a **starting point**. The JDBC driver, provider, database dialect, and how the procedure is defined can influence which wrapper type is returned on output.

### 9.2. Choose wrapper types instead of primitives in registration

The API:

```java
registerStoredProcedureParameter(
    int position,
    Class type,
    ParameterMode mode
)
```

is normally used with class objects such as `Long.class`, `Integer.class`, `BigDecimal.class`. For nullable OUT parameters, wrapper types represent missing values, whereas Java primitives cannot hold null.

### 9.3. OUT can be NULL

Suppose a procedure returns:

```sql
OUT p_error_text VARCHAR(255)
```

On success, the procedure may set `p_error_text = NULL`. Java:

```java
String errorText = (String)
    sp.getOutputParameterValue("p_error_text");

if (errorText != null) {
    // Handle error/diagnostic per business contract.
}
```

Do not call `errorText.isBlank()` before checking for null. For numeric types, likewise do not auto-unbox a nullable `Integer`/`Long` OUT value.

### 9.4. DECIMAL and BigDecimal

```java
new BigDecimal("10.00")
```

accurately represents the decimal input better than `new BigDecimal(0.1)` for binary floats that cannot represent exact decimals.

On output, MySQL `DECIMAL` data is typically read by JDBC as `BigDecimal`. When comparing:

```java
boolean equal = total.compareTo(
    new BigDecimal("828000.00")
) == 0;
```

`BigDecimal.equals` compares scale as well, so `828000.0` and `828000.00` may not be equal under `equals`. `compareTo` is appropriate when comparing **numeric value**.

### 9.5. Do not cast to a mismatched type out of convenience

If a procedure returns a DECIMAL amount, avoid:

```java
Double total = (Double)
    sp.getOutputParameterValue(5);
```

unless you have verified the provider/driver returns `Double` by contract. Casting to a type different from the actual wrapper can cause `ClassCastException`, or conversion can lose precision.

**The type defined at registration must align with the SQL signature and how the provider/JDBC converts data.**

## 10. Calling `execute()` and reading results in the proper order

### 10.1. `execute()` returns a boolean, not an OUT value

```java
boolean firstIsResultSet = sp.execute();
```

The return value of `execute()` indicates **whether the first result of the procedure call is a result set**, per `StoredProcedureQuery` semantics.

It is **not** a general indicator of "whether the procedure succeeded or failed."

For instance, a procedure that only assigns OUT parameters and emits no result set may return `false` from `execute()` while still executing successfully:

```java
boolean hasResultSet = sp.execute();

System.out.println(hasResultSet); // May be false: no result set.

BigDecimal total = (BigDecimal)
    sp.getOutputParameterValue(5); // Output can still be valid.
```

Do not write:

```java
if (!sp.execute()) {
    throw new IllegalStateException("Procedure failed");
}
```

because `false` can simply mean **there is no result set at the first result**.

### 10.2. Processing order when a procedure returns multiple result types

A procedure may contain:

- One or more `SELECT` statements returning result sets.
- One or more DML statements producing update counts.
- Scalar `OUT` and `INOUT` parameters.

According to JPA guidance, **result sets and update counts should be processed before retrieving OUT**, because some databases/JDBC drivers do not allow reading outputs until prior results have been consumed.

General flow:

```text
execute()
    |
    +-- Result set #1? --> getResultList()
    |
    +-- Update count? --> getUpdateCount()
    |
    +-- Result set #2? --> getResultList()
    |
    +-- End of results --> getOutputParameterValue(...)
```

### 10.3. Result iteration pattern

```java
boolean isResultSet = sp.execute();

while (true) {
    if (isResultSet) {
        List<?> rows = sp.getResultList();

        // Process the current result set.
        // Example only: element type depends on result mapping.
        for (Object row : rows) {
            System.out.println(row);
        }
    } else {
        int updateCount = sp.getUpdateCount();

        if (updateCount == -1) {
            break; // No more update counts/result sets.
        }

        System.out.println(
            "Affected rows: " + updateCount);
    }

    isResultSet = sp.hasMoreResults();
}

// After processing result sets/update counts:
Object output = sp.getOutputParameterValue(4);
```

This pattern is for procedures that actually produce multiple results. For the `quote_order` procedure above (which only uses `SELECT ... INTO` to assign variables), a result-set loop is generally unnecessary.

Remember to import `java.util.List`. For multi-column native result sets, each row may be `Object[]`; if entity result mapping is used, rows may be managed entities. Do not assume every procedure result is always `List<Product>`.

### 10.4. `getUpdateCount()` is not an output parameter

`getUpdateCount()` reads the affected row count of the **current DML result** in the procedure's result stream. It is completely different from:

```java
sp.getOutputParameterValue(4);
```

Even if a procedure has an OUT parameter named `p_updated_rows`, the caller must retrieve it via the output API and not assume it equals the JDBC update count. A procedure can run multiple DML statements or compute a different metric.

## 11. Distinguishing OUT parameters from result sets

### 11.1. Scalar OUT

```sql
OUT p_total DECIMAL(14,2)
```

Reading:

```java
BigDecimal total = (BigDecimal)
    sp.getOutputParameterValue(5);
```

This is **an OUT value**.

### 11.2. Procedure returning a result set

A procedure may run:

```sql
SELECT id, order_id, quantity, unit_price
FROM order_lines
WHERE order_id = p_order_id;
```

This is a **multi-row result set**, not a scalar OUT. In Java, it can be retrieved with `getResultList()` and configured with an appropriate mapping.

### 11.3. A procedure can have both

When a procedure has both a result set and OUT parameters, separate:

- **Row structure:** result set mapping (scalar, `Object[]`, `@SqlResultSetMapping`, or entity mapping).
- **Parameter direction:** registering `IN`/`OUT`/`INOUT`.
- **Processing order:** consume result sets/update counts first, then retrieve OUT when needed for compatibility.

Registering OUT **does not automatically turn a result set into an OUT value**, and having a result-set mapping **does not replace registering output parameters**.

### 11.4. `REF_CURSOR` is a separate case

Some databases return a cursor through a special parameter. JPA has `ParameterMode.REF_CURSOR`, which is a different mechanism from `OUT BigDecimal`. Calling and reading cursors must follow the database/provider. Do not arbitrarily use `ParameterMode.OUT` for a cursor and expect JPA to return a properly mapped entity list.

## 12. Stored procedures with query results and managed entities

### 12.1. Output can be scalar or entity

Suppose a procedure lists Orders and the database returns a result set. JPA can be configured to map rows into entities:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "list_orders_for_customer",
        PurchaseOrder.class
    );
```

If the result set contains columns matching `PurchaseOrder`'s metadata and the provider/database supports the call, the mapped entities can become **managed in the persistence context**.

### 12.2. OUT parameters are still not managed entities

An OUT `BigDecimal`, `Integer`, or `String` is simply a value returned by the database:

```java
Object total = sp.getOutputParameterValue("p_total");
```

This scalar value has no dirty checking, does not belong to the identity map, and cannot be "refreshed" via `EntityManager.refresh` like an entity.

### 12.3. Do not confuse processed row counts with managed entity counts

A procedure can modify 1,000 rows via DML without the application automatically having 1,000 managed entities. Conversely, a result set mapped to entities can load instances into the context.

**Registering IN/OUT/INOUT describes procedure parameters; result-set mapping describes the returned row data type.** The two concepts work together without replacing each other.

## 13. Transactions: when a procedure reads or writes the database

### 13.1. A procedure can modify multiple tables

A real-world procedure might:

- Deduct inventory.
- Insert an order.
- Write audit history.
- Compute totals.
- Return the updated row count via OUT.
- Return processing status via OUT or exception.

If the procedure contains DML, a clear **transaction boundary** is needed to avoid partial updates.

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    StoredProcedureQuery sp =
        em.createStoredProcedureQuery("apply_inventory_change");

    // Register and pass parameters here.
    sp.execute();

    // Retrieve output after handling necessary results.
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

This is an illustrative skeleton; the `apply_inventory_change` procedure and its signature must be defined separately in the database before the code can run.

### 13.2. Flush before calling a procedure that depends on new state

Suppose the application just modified a managed entity, then calls a procedure that reads that table:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

// Modify a mapped attribute within the transaction.
order.changeStatus(OrderStatus.PAID);

// If the procedure needs to observe pending ORM changes:
em.flush();

StoredProcedureQuery sp =
    em.createStoredProcedureQuery("summarize_paid_orders");
```

The example assumes the entity has `changeStatus` and a corresponding summary procedure. Key point: if the procedure needs to read pending changes in the persistence context, **flush before the call** to synchronize pending SQL inside the transaction.

Do not assume the provider always flushes before every stored procedure in every flush mode and configuration. `FlushModeType.AUTO` has its own semantics, and in data-dependent cases an explicit synchronization point is easier to reason about.

### 13.3. Flush is not commit

`em.flush()` synchronizes ORM changes down to the database **inside the transaction**. A procedure running in the same transaction can read those changes; however, other transactions normally cannot see them until commit.

After `sp.execute()` and reading OUT, the transaction can still roll back. Therefore, an OUT `"SUCCESS"` from the procedure **is not proof that the final commit succeeded**.

### 13.4. Self-managed transactions inside procedures require care

Some databases allow procedures to control transactions in certain contexts; others enforce strict limits. If a procedure performs `COMMIT` or `ROLLBACK` itself, application/JPA boundaries may no longer hold as expected.

In JPA applications, agree clearly on who owns the transaction: application/framework or procedure/database. Do not write procedures that commit arbitrarily when the application expects atomicity across the entire use case.

### 13.5. Spring `@Transactional`

In Spring:

```java
@Service
public class QuoteService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public OrderQuote quote(
            long orderId,
            BigDecimal discountPercent) {

        return OrderQuoteProcedure.calculate(
            em,
            orderId,
            discountPercent,
            0
        );
    }
}
```

The example assumes `quote_order` only reads tables and computes OUT without persisting changes. If the procedure contains DML, **do not mark the service read-only** out of habit: transaction/driver/database configuration may reject writes or behave unexpectedly.

With a Spring-managed `EntityManager`, do not call `em.getTransaction().begin()` manually. Transactions are managed by the interceptor/framework via `@Transactional`.

## 14. INOUT and transactions are two different things

An INOUT parameter:

```sql
INOUT p_call_count INT
```

does not mean it is persisted and kept permanently in the database. It is a value within the **procedure call**; the application receives the updated result after execution.

Example:

```java
sp.setParameter(3, 4);
sp.execute();

int updatedCount =
    ((Number) sp.getOutputParameterValue(3)).intValue();
```

Then:

```java
sp2.setParameter(3, updatedCount);
```

only when the application **explicitly passes back** `updatedCount` does the next call receive that value. The database does not implicitly persist the counter into a table row.

If business rules require a durable counter across requests, store it in a table with proper locking/constraints and concurrency handling; INOUT by itself does not solve persistence or concurrency.

## 15. A procedure updating the database can make managed entities stale

### 15.1. The persistence context does not automatically know every SQL change

Suppose the application loaded a `Product`:

```java
Product product = em.find(Product.class, productId);
```

Then another procedure executes an UPDATE on `products`. The JPA provider does not necessarily update the fields of the already-managed `product`.

```text
Initially:
  Managed Product.price = 100000
  DB Product.price      = 100000

Stored procedure UPDATE:
  DB Product.price      = 90000

Managed Product.price   = 100000 (potentially stale)
```

An OUT returning the new price does not mean the provider automatically synchronized managed fields.

### 15.2. Refresh when needing to reuse the managed entity

```java
sp.execute();

// After processing procedure results:
em.refresh(product);

BigDecimal current = product.getUnitPrice();
```

`refresh` only works on a valid **managed entity** and reloads it from the current transaction's view. Check if the entity has unflushed pending changes, as `refresh` can overwrite in-memory modifications.

### 15.3. Clear if discarding the entire old context

```java
em.flush(); // If pending changes need to be saved.
sp.execute();
// ...
em.clear();
```

`clear` detaches all managed entities in the context, not just `Product`. Afterward, to modify entities further, reload or attach the right instances per the entity lifecycle. Do not use `clear` carelessly in large services.

### 15.4. Native procedures can bypass optimistic locking

If a procedure directly UPDATEs a table with `@Version`, it does not automatically obey optimistic locking applied by the ORM when dirty-checking managed entities. A procedure updating a table needs a strategy for the version column, such as comparing expected version and incrementing version on write.

Do not treat `StoredProcedureQuery` as a normal entity update lifecycle call with `@PreUpdate`, `cascade`, and automatic version checks.

## 16. Registering parameters for a stored procedure does not mean calling a function

Databases may distinguish:

- **Procedure:** called using `CALL` syntax or equivalent.
- **Function:** returns a value via an SQL expression, sometimes invoked inside `SELECT`.

MySQL example:

```sql
CALL quote_order(...);
```

In PostgreSQL and other databases, how procedures/functions are called, result types, and `OUT`/`INOUT` parameters can differ significantly. Do not switch from `CREATE PROCEDURE` to `CREATE FUNCTION` and keep the JPA code unchanged assuming identical behavior.

JPA `StoredProcedureQuery` is designed for stored procedure calls; some providers offer APIs supporting functions or specific syntax. If you need to invoke a scalar-returning function, an SQL expression/native query or appropriate extension may be required.

## 17. PostgreSQL, SQL Server, Oracle: what needs to be checked?

The `quote_order` example in this lesson uses MySQL to keep syntax consistent. When moving to another DB, verify **all four layers**:

1. **Routine definition:** is it a procedure or function? What are the `IN`/`OUT`/`INOUT` syntax, return value, and cursor rules?
2. **JDBC driver:** how are outputs registered, result sets/update counts handled, and named parameters supported?
3. **JPA provider:** how does it translate `StoredProcedureQuery` into JDBC calls? How well does it support result mapping and null binding?
4. **Transaction/schema:** does the caller have `EXECUTE` privilege, which schema owns the routine, and how are commits and errors handled?

### 17.1. PostgreSQL

PostgreSQL has both procedures and functions with different invocation characteristics. Depending on version and JDBC driver, procedure `OUT`/`INOUT` parameters may map results specifically. Do not assume MySQL `CALL` examples with user variables or OUT ordering apply verbatim.

If code needs multi-DB support, write integration tests on the target PostgreSQL version and driver, especially when routines return multiple result sets or cursors.

### 17.2. SQL Server

T-SQL supports `OUTPUT` parameters and return-status conventions. Affected row counts, multiple result sets, and update count messages can interact with `SET NOCOUNT ON` in procedures.

With JPA, distinguish what is an **OUT parameter** versus a **return status/update count**. Do not call `getOutputParameterValue` for an unregistered result or confuse the boolean from `execute()` with a return status.

### 17.3. Oracle

Oracle has package procedures, OUT parameters, and `REF CURSOR`s with their own rules. Schema/package-qualified names and matching result mappings may be required. `REF_CURSOR` differs from scalar OUT; do not rely on MySQL calling patterns when working with Oracle packages.

### 17.4. How to write portable applications

Not every stored procedure is SQL-portable. A practical strategy is:

- Keep the service-level contract stable, e.g., `OrderQuote calculate(...)`.
- Isolate database calls in an adapter/repository.
- Manage routine DDL per dialect.
- Test actual signatures and results on every supported DB.
- Avoid named binding if target providers/drivers do not guarantee it.
- Use the exact Java types and output mappings required by each environment.

## 18. Common mistakes when registering and passing parameters

### 18.1. Wrong position

SQL declares:

```sql
IN p_order_id,
IN p_discount_percent,
INOUT p_call_count,
OUT p_subtotal,
OUT p_total
```

but code writes:

```java
sp.registerStoredProcedureParameter(
    3, BigDecimal.class, ParameterMode.OUT
);
```

which fails because position 3 is actually `INOUT INT`. Errors may surface at registration, binding, execution, or output retrieval, depending on the provider/JDBC driver.

**How to avoid:** check every ordinal against the database signature; keep mapping in one place.

### 18.2. Wrong mode

```java
sp.registerStoredProcedureParameter(
    4, BigDecimal.class, ParameterMode.IN
);
```

while the database declares `OUT`. The provider may fail to register the JDBC output properly, preventing retrieval via `getOutputParameterValue`.

Registering `INOUT` as `IN` also loses the ability to read updated outputs per the contract.

### 18.3. Forgetting `setParameter` for IN

```java
sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);

// Forgot sp.setParameter(1, orderId).
sp.execute();
```

The provider may report an unbound parameter or the database may receive invalid input. Do not assume an unset IN parameter validly defaults to NULL.

### 18.4. Forgetting the input value for INOUT

```java
sp.registerStoredProcedureParameter(
    3, Integer.class, ParameterMode.INOUT
);

// Forgot sp.setParameter(3, initialCount).
```

`INOUT` is **input and output**, so it normally needs an initial value before execution. If null input must be supported, verify procedure semantics and how the provider/JDBC driver passes null.

### 18.5. Attempting to set OUT

```java
sp.registerStoredProcedureParameter(
    4, BigDecimal.class, ParameterMode.OUT
);

sp.setParameter(4, BigDecimal.ZERO);
```

`setParameter` must not be used to pass values for pure OUT-only parameters by contract. If the application needs an initial value read and updated by the procedure, the database signature must be **INOUT**, and Java must register `ParameterMode.INOUT`.

### 18.6. Reading OUT before execute

```java
Object subtotal = sp.getOutputParameterValue(4);
// Procedure call has not executed yet.
```

No valid result exists to read before the procedure runs. Correct order: register, set inputs, execute, consume required results, then retrieve outputs.

### 18.7. Misinterpreting `execute()` returning false

```java
boolean hasResultSet = sp.execute();

if (!hasResultSet) {
    // Wrong if treating false = procedure failed.
}
```

`false` usually just indicates the first result is not a result set. OUT values can still exist.

### 18.8. Wrong Java type

```java
sp.registerStoredProcedureParameter(
    2, String.class, ParameterMode.IN
);
sp.setParameter(2, "10.00");
```

while the SQL parameter is DECIMAL. The database might implicitly coerce strings in some cases, but do not rely on implicit conversion. Use `BigDecimal.class` and `new BigDecimal("10.00")`.

### 18.9. Named parameter unsupported by driver

Registering and binding by name may fail on a specific database/provider. When encountering named-binding errors, verify support and use **positional registration** matching the signature; never fall back to raw SQL string concatenation of parameters.

### 18.10. Missing procedure or insufficient privileges

`CREATE PROCEDURE` has not run in the schema the application connects to, or the connected user lacks `EXECUTE` privilege. Changing `IN` to `OUT` will not fix this error.

Check migrations, schema/catalog, datasource, execution privileges, and procedure qualification.

### 18.11. Procedure returns NULL and Java unboxes

```java
Integer count = (Integer)
    sp.getOutputParameterValue(3);

int primitive = count; // NullPointerException if count is null.
```

If OUT/INOUT is allowed to be null, handle null before unboxing or apply an intentional default policy.

### 18.12. Result sets exist but OUT is read too early

With DBs/drivers requiring all result sets/update counts to be read first, calling `getOutputParameterValue` right after `execute` can raise an error or return unready results. Use `getResultList`, `hasMoreResults`, and `getUpdateCount` along the result stream.

## 19. Variation: procedure returning a result code and message

Not every procedure should raise an exception for every business condition. Some systems define:

```sql
CREATE PROCEDURE perform_action(
    IN  p_entity_id BIGINT,
    OUT p_status_code INT,
    OUT p_message VARCHAR(255)
)
...
```

Java:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("perform_action");

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.registerStoredProcedureParameter(
    2, Integer.class, ParameterMode.OUT
);
sp.registerStoredProcedureParameter(
    3, String.class, ParameterMode.OUT
);

sp.setParameter(1, entityId);
sp.execute();

Integer statusCode = (Integer)
    sp.getOutputParameterValue(2);

String message = (String)
    sp.getOutputParameterValue(3);
```

This example is an **illustrative signature** without a procedure body. A real application must agree on:

- What does `statusCode = 0` mean?
- Which codes are business errors, and which require rollback?
- Can `message` be null?
- If the DB raises an SQL exception, should OUT still be read?
- When status is success but commit fails, what is returned to the caller?

Do not merely check `statusCode == 0` and assume the transaction committed. **An OUT code is a business signal from the procedure, not a replacement for transaction outcome.**

## 20. SQL exceptions and rollback

### 20.1. Errors can occur at multiple steps

Errors commonly appear when:

- Registering the wrong mode/type/position.
- Missing a parameter bind or passing the wrong type.
- Provider/JDBC lacks named-binding support.
- Database cannot find the procedure.
- Procedure `SIGNAL`/`RAISE`s an error.
- SQL constraint/lock/timeout is violated.
- Commit fails after the procedure ran.

JPA may wrap SQL exceptions in `PersistenceException` or another exception depending on operation/provider. Avoid writing code that only catches a single DB's error message string if portability matters.

### 20.2. Rolling back a failed transaction

```java
em.getTransaction().begin();

try {
    StoredProcedureQuery sp =
        em.createStoredProcedureQuery("quote_order");

    // register, set, execute, read outputs ...

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
}
```

If an SQL/procedure error invalidates the transaction, do not try to patch a few fields and commit the broken transaction as if nothing happened. Roll back and start a new transaction/context per application conventions.

### 20.3. OUT may have been returned before commit

A procedure updating data and returning a successful OUT does not guarantee deferred constraints, serialization errors, or commit-time checks have passed. Code must treat a write use case as complete only when **commit succeeds**.

### 20.4. Do not expose sensitive database information

SQL error messages can contain table names, schemas, constraints, or internal details. When returning errors to an HTTP API, map them to safe business error codes, log details server-side with proper authorization, and avoid returning raw stack traces to clients.

## 21. Null inputs and INOUT with an initial null value

### 21.1. Null carries its own semantics

In the MySQL example:

```sql
SET p_call_count = COALESCE(p_call_count, 0) + 1;
```

The procedure specifies that null is treated as 0 before incrementing. Theoretically, INOUT receiving null can yield 1.

However, **passing NULL to stored procedure parameters does not always behave identically across providers/drivers**. Some providers have specific policies for skipping nulls vs explicitly passing SQL NULL.

If business logic does not require null, passing an explicit value is clearer:

```java
sp.setParameter(3, 0);
```

### 21.2. Distinguishing unbound from bound null

- **Not calling `setParameter`:** no value was provided from Java for the parameter.
- **Calling `setParameter(position, null)`:** the application intentionally passes null, if the provider permits it for that type.
- **Procedures with SQL defaults:** not every INOUT/driver applies defaults identically when Java omits binding.

Therefore, do not use "omitting bind" as an implicit way to request defaults. Agree on semantics with the procedure signature and test in the actual environment.

### 21.3. Validation in Java and the database

```java
if (discountPercent == null
        || discountPercent.compareTo(BigDecimal.ZERO) < 0
        || discountPercent.compareTo(
            new BigDecimal("100.00")) > 0) {
    throw new IllegalArgumentException(
        "Discount must be in [0, 100]");
}
```

Validation in Java gives early, user-friendly feedback. Validation inside the procedure is still needed if multiple callers can invoke it directly. **Do not treat one validation layer as a complete replacement for the other.**

## 22. Encapsulating StoredProcedureQuery in a service/repository

### 22.1. Separating contract from provider details

A simple design:

```text
REST Controller / Consumer
          |
          v
QuoteService (transaction, validation)
          |
          v
OrderQuoteRepository (StoredProcedureQuery)
          |
          v
Database procedure quote_order
```

The service works with domain values like `OrderQuote`; the repository handles parameter ordering, modes, and output mapping.

### 22.2. Positional repository

```java
@Repository
public class OrderQuoteRepository {

    @PersistenceContext
    private EntityManager em;

    public OrderQuote quote(
            long orderId,
            BigDecimal discountPercent,
            int initialCallCount) {

        StoredProcedureQuery sp =
            em.createStoredProcedureQuery("quote_order");

        sp.registerStoredProcedureParameter(
            1, Long.class, ParameterMode.IN
        );
        sp.registerStoredProcedureParameter(
            2, BigDecimal.class, ParameterMode.IN
        );
        sp.registerStoredProcedureParameter(
            3, Integer.class, ParameterMode.INOUT
        );
        sp.registerStoredProcedureParameter(
            4, BigDecimal.class, ParameterMode.OUT
        );
        sp.registerStoredProcedureParameter(
            5, BigDecimal.class, ParameterMode.OUT
        );

        sp.setParameter(1, orderId);
        sp.setParameter(2, discountPercent);
        sp.setParameter(3, initialCallCount);

        sp.execute();

        int callCount = ((Number)
            sp.getOutputParameterValue(3)).intValue();

        BigDecimal subtotal = (BigDecimal)
            sp.getOutputParameterValue(4);

        BigDecimal total = (BigDecimal)
            sp.getOutputParameterValue(5);

        return new OrderQuote(
            orderId, callCount, subtotal, total);
    }
}
```

The example uses Spring `@Repository` and `@PersistenceContext`. Required imports: `org.springframework.stereotype.Repository`, `jakarta.persistence.PersistenceContext`, `EntityManager`, `StoredProcedureQuery`, `ParameterMode`, and `BigDecimal`. The procedure is assumed to return only OUT parameters with no result sets to consume.

### 22.3. Service validating inputs and transactions

```java
@Service
public class QuoteService {

    private final OrderQuoteRepository repository;

    public QuoteService(OrderQuoteRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderQuote quote(
            long orderId,
            BigDecimal discountPercent) {

        if (orderId <= 0) {
            throw new IllegalArgumentException(
                "Invalid order ID");
        }

        if (discountPercent == null
                || discountPercent.compareTo(BigDecimal.ZERO) < 0
                || discountPercent.compareTo(
                    new BigDecimal("100.00")) > 0) {
            throw new IllegalArgumentException(
                "Discount out of range [0, 100]");
        }

        return repository.quote(
            orderId,
            discountPercent,
            0
        );
    }
}
```

Example using Spring `@Service` and `@Transactional`. `readOnly=true` is only appropriate when the procedure has no database-modifying side effects; if the procedure executes DML, use a write transaction and consider managed entity versions/state.

### 22.4. Why keep StoredProcedureQuery out of controllers?

If a controller directly registers five parameters, HTTP layers end up knowing too much about the database signature. Whenever the procedure changes name/order/types, multiple endpoints break. A repository/adapter isolates these details and lets services be tested against business contracts.

### 22.5. Do not reuse one StoredProcedureQuery across requests

A `StoredProcedureQuery` is created tied to a single `EntityManager` and the parameter/result state of that call. Never store the query object in a static field or singleton service for multiple threads to mutate and execute concurrently.

You can reuse **named query metadata**, but each invocation should create a new query instance from the appropriate `EntityManager`.

## 23. Procedures with multiple result sets: designing the return interface

A complex procedure can return simultaneously:

- A list of orders.
- A list of order lines.
- An OUT total processed line count.
- An INOUT call counter.

In that case, **reading output parameters alone is not enough** to fulfill the contract. You must specify which result set has which shape and in what order.

An interface might return:

```java
public record ProcedureReport(
    List<OrderRow> orders,
    List<OrderLineRow> lines,
    int processedCount,
    int callCount
) {}
```

`OrderRow` and `OrderLineRow` are separate DTOs to define. Data from result sets is mapped to DTOs using an appropriate result mapping/mapper, while `processedCount` and `callCount` are read from OUT/INOUT.

With multiple result sets, the standard API provides `execute`, `getResultList`, `getUpdateCount`, and `hasMoreResults`. How two result sets from one procedure are mapped can depend on the provider and database. If the application API requires high portability, consider splitting into simpler procedures or using JDBC inside a clean adapter.

## 24. When should JDBC `CallableStatement` be used directly?

JPA `StoredProcedureQuery` is a good choice when the application primarily uses JPA and the procedure has a compatible signature.

However, some use cases require low-level features:

- Specialized output SQL type/scale configuration.
- Complex multiple result sets.
- Database-specific parameters such as structured types/arrays.
- Function return statuses or specialized cursors.
- Driver-specific escaping and callable syntax.
- Fine-grained control over result count ordering and output registration.

In such cases, JDBC `CallableStatement` inside an adapter layer may fit better.

### 24.1. JDBC layout for comparison

```java
try (Connection connection = dataSource.getConnection();
     CallableStatement statement =
         connection.prepareCall(
             "{call quote_order(?, ?, ?, ?, ?)}")) {

    statement.setLong(1, 101L);
    statement.setBigDecimal(
        2, new BigDecimal("10.00"));
    statement.setInt(3, 4);

    statement.registerOutParameter(
        3, Types.INTEGER);
    statement.registerOutParameter(
        4, Types.DECIMAL);
    statement.registerOutParameter(
        5, Types.DECIMAL);

    statement.execute();

    int count = statement.getInt(3);
    BigDecimal subtotal =
        statement.getBigDecimal(4);
    BigDecimal total =
        statement.getBigDecimal(5);
}
```

Required imports: `java.sql.Connection`, `CallableStatement`, `Types`, `java.math.BigDecimal`, and `javax.sql.DataSource`.

This is a **standalone JDBC** example using a `DataSource` and its own connection. In a Spring/JTA app, if you mix JDBC with JPA by grabbing a connection outside the transaction, it may not share the `EntityManager`'s transaction. When the same transaction is needed, use the framework/driver mechanism to acquire the transaction-bound connection rather than assuming any `dataSource.getConnection()` automatically joins the context.

### 24.2. Comparing JPA and JDBC

| Aspect | StoredProcedureQuery | CallableStatement |
|---|---|---|
| Direction registration | `ParameterMode.IN/OUT/INOUT` | `registerOutParameter`, JDBC setters |
| Java types | `Class<?>` in registration | JDBC `Types` for OUT; setters/getters per SQL type |
| Tied to JPA `EntityManager` | Yes | Not automatic; requires integration |
| Managed entity results | Possible when result mapping targets an entity | Does not manage entities |
| Database-specific features | Depends on provider and JPA support level | More direct JDBC control |
| Requires transaction handling | Yes | Yes |
| Portability | Per JPA + DB/driver | Per JDBC + DB/driver |

The goal is not "JPA is always better than JDBC," but picking the right abstraction level needed.

## 25. Integration testing stored procedures

### 25.1. Why mocking is not enough?

A unit test can verify that the repository called:

```java
registerStoredProcedureParameter(
    3, Integer.class, ParameterMode.INOUT
)
```

but it **does not prove** the real MySQL procedure accepts that signature, SQL type, or OUT ordering.

Stored procedures depend on:

- Database engine/version.
- Deployed SQL routine.
- JDBC driver.
- JPA provider.
- Privileges/schemas.
- Transactions and result-set returning mechanics.

Therefore, integration tests against the **target database or a genuinely compatible test database** are needed to verify the contract.

### 25.2. Data and expectations

For Order 101 with two lines:

```text
2 × 400000.00 + 1 × 120000.00 = 920000.00
10% discount => 828000.00
Initial INOUT count 4 => 5
```

This is an easily verifiable result set.

### 25.3. JUnit integration test example

```java
@Test
void procedureReturnsInOutAndOutValues() {
    OrderQuote quote = OrderQuoteProcedure.calculate(
        em,
        101L,
        new BigDecimal("10.00"),
        4
    );

    assertEquals(101L, quote.orderId());
    assertEquals(5, quote.callCount());

    assertEquals(
        0,
        quote.subtotal().compareTo(
            new BigDecimal("920000.00"))
    );

    assertEquals(
        0,
        quote.total().compareTo(
            new BigDecimal("828000.00"))
    );
}
```

The example assumes the test has prepared the schema/procedure/data and an appropriate context/transaction. JUnit imports `org.junit.jupiter.api.Test` and matching assertions.

### 25.4. Important test cases

| Case | Input | Expected |
|---|---|---|
| Normal | ID 101, 10%, count 4 | count 5, subtotal 920000, total 828000 |
| No discount | ID 101, 0%, count 0 | total equals subtotal |
| Full discount | ID 101, 100%, count 1 | total 0 |
| Order without Lines | Order exists, no Lines | subtotal 0, total 0 |
| Missing Order | Non-existent ID | Procedure raises error per SQLSTATE |
| Negative discount | -1% | Rejected by procedure or validation |
| Discount over 100 | 101% | Rejected by procedure or validation |
| Nullable OUT | Procedure intentionally leaves OUT unassigned | Caller handles null per contract |
| Named registration | Supported environment | Result matches positional |
| Multiple result sets | Procedure has SELECT output | Result sets processed before OUT |
| Rollback | Procedure runs DML then transaction rolls back | No changes committed |
| Concurrency | Multiple concurrent calls | Outcome matches isolation/locking |

### 25.5. Do not use H2 to prove every MySQL feature

An in-memory database can be convenient for basic unit/integration tests, but stored procedures and how drivers handle OUT/INOUT are **features that readily differ across DBs**. For MySQL routines, run at least one test suite against a real MySQL environment (e.g., via test containers if infrastructure permits).

Do not label a test "verified MySQL procedure" merely because a mock provider or another database returned expected values.

## 26. Error troubleshooting table

| Symptom | Common cause | Resolution |
|---|---|---|
| `Parameter not registered` | Exact name/position not registered before set/get | Register every parameter |
| `Parameter has not been bound` | IN/INOUT was not set | `setParameter` before execute |
| `Wrong number of arguments` | Fewer/more parameters than signature | Match DB count and order |
| `Cannot register OUT parameter` | Wrong mode/type or unsupported by driver/provider | Check SQL type, JPA mode, driver |
| OUT always null | Procedure didn't assign, read wrong position, driver not ready | Check procedure body, results, and read order |
| INOUT unchanged | Not read via `getOutputParameterValue`, procedure didn't update | Check SQL logic and output API |
| `execute()` returns false | First result is not a result set | Do not treat false as failure |
| Named parameter unrecognized | Provider/DB lacks support or wrong name | Use positional registration when needed |
| `ClassCastException` reading OUT | Java type mismatches driver's returned value | Use exact type, `Number` when appropriate |
| `NullPointerException` on unbox | OUT can be null | Check null before converting to primitive |
| `Procedure does not exist` | Wrong schema/catalog or missing migration | Check datasource and deployment |
| `Permission denied / EXECUTE` | Connected user lacks privilege | Grant appropriately scoped privilege |
| Reading output says inaccessible | Result sets/update counts not yet processed | Consume results first |
| Procedure reads stale ORM data | Pending entity changes not flushed | Flush when procedure needs new state |
| Managed entity keeps old price | Procedure DML outside dirty checking | Intentional refresh/clear/reload |
| Version conflict after procedure | Native DML shifted ORM version | Align optimistic locking protocol |
| Data lost after "successful" call | Transaction rolled back or commit failed | Distinguish procedure result from commit outcome |
| Fails on only one database | Syntax/routine/JDBC semantics differ | Isolate per-DB adapter and integration tests |
| Procedure miscalculates sum | Wrong SQL aggregate, double/decimal, or test data | Check SQL and DECIMAL precision |

## 27. Practice exercises

### Exercise 1 — Distinguishing the three modes

Given the signature:

```sql
CREATE PROCEDURE example_modes(
    IN p_a BIGINT,
    OUT p_b VARCHAR(50),
    INOUT p_c INT
)
...
```

List which parameters need `setParameter`, which need `getOutputParameterValue`, and the corresponding JPA modes. Explain why `p_c` needs both operations.

### Exercise 2 — Positional registration

From the lesson's `quote_order`, write all five `registerStoredProcedureParameter` calls for positions 1–5, three `setParameter` calls, and three output-reading calls.

Explain why position 3 uses `INOUT` while 4–5 use `OUT`.

### Exercise 3 — Named registration

Convert Exercise 2 to named registration and interaction. List what must be verified when a driver reports it does not support named stored procedure parameters.

### Exercise 4 — Testing discount values

For Order 101 with subtotal `920000.00`, test discounts `0.00`, `10.00`, `25.00`, and `100.00`. Predict `total` in each case and compare with OUT `p_total`.

Do not use `double` to check DECIMAL accuracy.

### Exercise 5 — INOUT does not mutate Java variables

Assign `Integer count = 10`, pass it into INOUT, call the procedure, then print `count` before and after calling `getOutputParameterValue`. Explain why the original variable does not automatically become 11.

### Exercise 6 — OUT differs from result set

Write one procedure returning only OUT `p_subtotal` and one procedure returning order line rows via `SELECT`. In Java, compare `getOutputParameterValue` with `getResultList`.

When can a single procedure use both mechanisms?

### Exercise 7 — Handling multiple result sets

Design a procedure returning a result set of `OrderLine`s, an update count from DML, and an OUT row count. Use `execute`, `getResultList`, `getUpdateCount`, and `hasMoreResults` to process them before reading OUT.

Observe real driver behavior rather than assuming every DB emits results in the exact same order.

### Exercise 8 — NamedStoredProcedureQuery

Place `@NamedStoredProcedureQuery` and five `@StoredProcedureParameter` annotations on a valid entity. Call `createNamedStoredProcedureQuery`, pass IN/INOUT, and read OUT.

Explain the difference between `name` and `procedureName`.

### Exercise 9 — Ordering error

Intentionally swap the registrations for positions 3 and 4 in test code. Observe the error type on execute and output retrieval. Then fix it to match the SQL signature.

Do not remove all registrations as a trick to "make it appear to run"; find the exact contract mismatch.

### Exercise 10 — Null input

Test the case where `p_call_count` receives NULL (if supported by provider and driver). Predict the result based on `COALESCE(p_call_count, 0) + 1`.

Distinguish "bound null" from "unbound," and state the Java policy when null is disallowed.

### Exercise 11 — Stale managed state

Inside a transaction, load a managed `Product`. Call a procedure that UPDATEs the `Product`'s price, then read the getter on the old `Product`. Compare with an SQL query and `em.refresh(product)`.

Explain why an OUT returning the new price does not automatically update fields of the managed entity.

### Exercise 12 — Rollback and commit

Create a procedure that updates a table with DML and has an OUT status. Call the procedure in a transaction, then roll back. Use a new read transaction to check the data.

Why does an OUT `"success"` not prove commit?

### Exercise 13 — Optimistic locking

Given an entity with `@Version`, write the rules required if a procedure modifies the same row: check expected version, increment version, and signal a conflict when no row is updated.

Why can a native UPDATE with only `WHERE id=?` break ORM expectations?

### Exercise 14 — JPA and JDBC

Call the same `quote_order` using `StoredProcedureQuery` and `CallableStatement`. Compare how OUT is registered, how INOUT is passed, and how outputs are retrieved.

State the condition for JDBC to participate in the same JPA transaction when a framework manages connections.

### Exercise 15 — Portability

Build a comparison table between MySQL and another database (e.g., PostgreSQL, SQL Server, or Oracle) covering procedure signatures, named parameters, result sets, and OUT types.

Identify which parts of the adapter must change and which parts of the service-level record `OrderQuote` can stay the same.

## 28. Core takeaways

**Registering IN, OUT, and INOUT parameters in JPA declares the contract between `StoredProcedureQuery` and the database procedure signature.** `IN` accepts values passed from Java; `OUT` returns values computed by the procedure; `INOUT` both accepts an initial value and returns a post-processing value.

The proper workflow is **create query → register name/position, type, and mode → set IN/INOUT values → execute → process result sets/update counts if any → retrieve OUT/INOUT**. Do not set pure OUT parameters, do not read outputs before execution, do not treat `execute()` returning boolean `false` as a failure signal, and do not assume INOUT mutates Java variables in place.

Parameters can be registered dynamically via `registerStoredProcedureParameter` or declared in metadata via `@NamedStoredProcedureQuery` and `@StoredProcedureParameter`. Named registration is readable but requires checking driver/database support; positional registration requires matching signature order exactly.

Finally, stored procedures execute inside the database and can involve DML, result sets, OUT parameters, SQL errors, or side effects on JPA-managed data. Maintain clear transaction boundaries, flush pending changes when needed, handle stale entities and optimistic locking deliberately, and test against the actual target DB/provider. **The right mode, right type, right position, and right result-reading order are the foundation for calling stored procedures safely with JPA.**
