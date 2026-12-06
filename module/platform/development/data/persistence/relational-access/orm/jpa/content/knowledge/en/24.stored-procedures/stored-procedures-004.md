# Assigning Parameters and Reading Output Values

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Stored Procedures

In JPA, most data operations are performed using `EntityManager`, JPQL, the Criteria API, or repositories. However, some systems already own **stored procedures** in the database to handle reporting, govern a data-writing workflow, integrate legacy systems, or perform DBMS-specific calculations.

To call such a procedure from Java, knowing only the **procedure name** is not enough. The application must also understand **parameter types and order**, **which values are passed in**, **which values are read back**, **execution** timing, **result set** handling, **transaction** boundaries, and differences across JPA providers, SQL dialects, and JDBC drivers.

Jakarta Persistence provides `StoredProcedureQuery` together with `ParameterMode` to express common parameter modes:

- **`IN`:** Java passes a value into the procedure.
- **`OUT`:** the procedure returns a value through an output parameter.
- **`INOUT`:** Java passes an initial value and the procedure returns the processed value.
- **`REF_CURSOR`:** the procedure returns a cursor containing multiple rows; support depends on the database and provider.

This lesson progresses from a consistent database and Java example to complex result cases, common pitfalls, and practice exercises. The goal is **knowing how to accurately read the outputs of a procedure call using JPA**, without confusing output parameters with `SELECT` results or affected row counts.

---

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain when to use `StoredProcedureQuery` instead of JPQL or native queries.
2. Distinguish `IN`, `OUT`, `INOUT`, and `REF_CURSOR` parameters by data direction.
3. Call a stored procedure via `EntityManager.createStoredProcedureQuery()`.
4. Declare parameters by name or position using `registerStoredProcedureParameter`.
5. Pass values via `setParameter` and read outputs via `getOutputParameterValue`.
6. Understand what the `boolean` returned by `execute()` means and why it is **not** a business outcome.
7. Distinguish **output parameters**, **result sets**, and **update counts**.
8. Process multiple result sets/update counts before reading outputs for better portability.
9. Use `@NamedStoredProcedureQuery` to declare metadata instead of repeating configuration at every call.
10. Handle `Integer`, `Long`, `BigDecimal`, `String`, `NULL` values, and potential driver-dependent conversions.
11. Know when `REF_CURSOR` requires dedicated handling and why one cursor example cannot fit every DBMS.
12. Place write procedure calls inside appropriate transactions and not confuse `flush` with `commit`.
13. Handle exceptions, rollbacks, closing `EntityManager`, and procedure execution privileges.
14. Structure calls in services/Spring Data JPA with clear, testable APIs.
15. Verify actual SQL/database behavior before production deployment.

## 2. How do stored procedures differ from regular queries?

A JPQL query:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :paidStatus
```

returns a list of `PurchaseOrder` entities according to JPA mappings.

A stored procedure is an object **defined in the database**. It can contain multiple SQL statements, local variables, conditional branches, and output parameters.

A single call might take:

```text
INPUT:
  customerId = 15
  reportLabel = "API"

DATABASE:
  CALL sp_customer_paid_stats(...)

OUTPUT:
  paidCount = 3
  paidTotal = 420.00
  reportLabel = "API:CUSTOMER-15"
```

It may **return no result table at all** while still returning three values via OUT/INOUT. Conversely, a procedure can return multiple result sets with **no OUT parameters**.

**Three result channels to distinguish**:

| Channel | How to understand it | Typical JPA API |
|---|---|---|
| **OUT/INOUT parameter** | Value bound to an output parameter | `getOutputParameterValue(name/position)` |
| **Result set** | Set of rows returned by the procedure | `getResultList()`, occasionally `getSingleResult()` |
| **Update count** | Number of rows affected by an update operation returned as a procedure result | `getUpdateCount()` |

A multi-row result set does not automatically become an OUT parameter. Likewise, `execute()` does not return the total amount or record count; it only provides initial information about the first result type.

## 3. ParameterMode types

Import:

```java
import jakarta.persistence.ParameterMode;
```

| Mode | Does Java pass an initial value? | Does Java read output? | Example |
|---|---|---|---|
| `ParameterMode.IN` | Yes | Not as OUT | Customer ID |
| `ParameterMode.OUT` | Do not set input like IN | Yes | Total paid amount |
| `ParameterMode.INOUT` | Yes | Yes | Normalized label |
| `ParameterMode.REF_CURSOR` | Not in the scalar IN/OUT sense | Cursor result, provider-dependent support | List of orders |

### 3.1. IN

```text
Java -- customer_id = 15 --> Stored procedure
```

`IN` is an input value. Typically you will have:

```java
sp.registerStoredProcedureParameter(
    "p_customer_id", Long.class, ParameterMode.IN);

sp.setParameter("p_customer_id", customerId);
```

Do not use `getOutputParameterValue("p_customer_id")` to read it back like an OUT parameter.

### 3.2. OUT

```text
Stored procedure -- paid_total = 420.00 --> Java
```

`OUT` is registered:

```java
sp.registerStoredProcedureParameter(
    "p_paid_total", BigDecimal.class, ParameterMode.OUT);
```

After the procedure executes and intermediate results are handled appropriately, read:

```java
BigDecimal total =
    (BigDecimal) sp.getOutputParameterValue("p_paid_total");
```

### 3.3. INOUT

```text
Java -- label="API" --> procedure
Java <-- label="API:CUSTOMER-15" -- procedure
```

You must register `INOUT`, set an initial value, and then read the output value:

```java
sp.registerStoredProcedureParameter(
    "p_label", String.class, ParameterMode.INOUT);

sp.setParameter("p_label", "API");

sp.execute();

String processed =
    (String) sp.getOutputParameterValue("p_label");
```

A common mistake is registering `INOUT` but **forgetting `setParameter`** before execute.

### 3.4. REF_CURSOR

`REF_CURSOR` is not a single string or number. It represents a cursor/result set from the database, supported by specific databases and providers. Reading result sets from a cursor, its position in the result sequence, and how the database declares cursors must be verified on your real stack.

Do not apply one Oracle, PostgreSQL, or SQL Server recipe across all DBMSs.

---

## 4. End-to-end example: computing paid order statistics

Assume we have two tables:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(19, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

Sample data:

```sql
INSERT INTO customers (id, full_name) VALUES
    (10, 'Nguyen An'),
    (20, 'Tran Binh');

INSERT INTO purchase_orders
    (id, customer_id, order_status, total_amount)
VALUES
    (101, 10, 'PAID', 150.00),
    (102, 10, 'PAID', 270.00),
    (103, 10, 'NEW', 60.00),
    (104, 20, 'CANCELLED', 90.00);
```

Procedure requirements:

- Accept `p_customer_id` as the customer ID.
- Return `p_paid_count` as the count of `PAID` orders.
- Return `p_paid_total` as the sum of `PAID` order totals.
- Accept and update `p_label`, a label used in reporting.

For customer 10, expected output:

```text
customerId = 10
paidCount = 2
paidTotal = 420.00
label input = "API"
label output = "API:CUSTOMER-10"
```

For customer 20, with no PAID orders:

```text
paidCount = 0
paidTotal = 0.00
```

**Important point:** `COUNT` can be 0, whereas `SUM` with no matching rows is normally `NULL`. The procedure uses `COALESCE` to represent a total of 0 in this business example.

## 5. Defining the procedure in the database

The snippet below illustrates **MySQL** syntax. It is not portable SQL for PostgreSQL, Oracle, or SQL Server. In MySQL CLI/Workbench, `DELIMITER` is a client tool command, not part of the SQL procedure sent over JDBC.

```sql
DELIMITER $$

CREATE PROCEDURE sp_customer_paid_stats(
    IN p_customer_id BIGINT,
    OUT p_paid_count BIGINT,
    OUT p_paid_total DECIMAL(19, 2),
    INOUT p_label VARCHAR(255)
)
BEGIN
    SELECT
        COUNT(*),
        COALESCE(SUM(o.total_amount), 0)
    INTO
        p_paid_count,
        p_paid_total
    FROM purchase_orders o
    WHERE o.customer_id = p_customer_id
      AND o.order_status = 'PAID';

    SET p_label = CONCAT(
        COALESCE(p_label, 'REPORT'),
        ':CUSTOMER-',
        p_customer_id
    );
END $$

DELIMITER ;
```

Characteristics:

1. `p_customer_id` only passes data **in**.
2. `p_paid_count` only passes statistics **out**.
3. `p_paid_total` only passes the sum **out**.
4. `p_label` has an input value and is **replaced with an output value** by the procedure.
5. `SELECT ... INTO` in MySQL assigns values to OUT variables; **it does not emit a separate result set to the client** in this example.
6. The procedure does not modify tables; it only reads and computes.
7. Parameter names must match how the application registers them by name if the driver/provider supports named registration.

### 5.1. Testing the procedure directly in MySQL

```sql
SET @count_value = NULL;
SET @total_value = NULL;
SET @label_value = 'API';

CALL sp_customer_paid_stats(
    10,
    @count_value,
    @total_value,
    @label_value
);

SELECT @count_value, @total_value, @label_value;
```

If the procedure does not work correctly right inside the database, **do not rush to look for bugs in JPA**. Check the schema, data, `EXECUTE` privileges, and parameters in the database first.

### 5.2. Value of this example

Using a procedure that returns only scalar OUT/INOUT isolates the lesson on **registering, assigning, and reading parameters** from another topic: mapping result sets into entities or DTOs.

In later sections, we examine result sets, update counts, cursors, and multi-result procedures.

---

## 6. The StoredProcedureQuery API

Types to import:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;

import java.math.BigDecimal;
```

Creating the query:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_customer_paid_stats");
```

The name `"sp_customer_paid_stats"` is the **physical procedure name in the database**. It is not an entity name and not a JPQL query.

Typical workflow steps:

```text
1. createStoredProcedureQuery(procedureName)
           |
2. registerStoredProcedureParameter(...)
           |
3. setParameter(...) for IN/INOUT
           |
4. execute()
           |
5. consume result sets/update counts if any
           |
6. getOutputParameterValue(...) for OUT/INOUT
```

### 6.1. Why must parameters be registered?

JPA needs to know:

- Which parameters exist.
- Which **position or name** each parameter has.
- The corresponding Java type.
- Whether the parameter is IN, OUT, INOUT, or REF_CURSOR.

Simply calling `setParameter("p_customer_id", 10L)` without registering the appropriate parameters is not a portable pattern for `StoredProcedureQuery`.

### 6.2. Procedure names and named query names are not the same

```java
em.createStoredProcedureQuery("sp_customer_paid_stats");
```

uses the procedure name in the database.

```java
em.createNamedStoredProcedureQuery("Customer.paidStats");
```

uses the **name declared in `@NamedStoredProcedureQuery`**. The two names can differ and serve two different metadata layers.

---

## 7. Complete Java example: registering parameters by name

Suppose you have an `EntityManager em` and the driver/provider supports named procedure parameters.

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_customer_paid_stats");

sp.registerStoredProcedureParameter(
    "p_customer_id", Long.class, ParameterMode.IN);

sp.registerStoredProcedureParameter(
    "p_paid_count", Long.class, ParameterMode.OUT);

sp.registerStoredProcedureParameter(
    "p_paid_total", BigDecimal.class, ParameterMode.OUT);

sp.registerStoredProcedureParameter(
    "p_label", String.class, ParameterMode.INOUT);

// Only assign inputs for IN and INOUT.
sp.setParameter("p_customer_id", 10L);
sp.setParameter("p_label", "API");

// Execute procedure.
sp.execute();

// Sample procedure returns neither result set nor update count.
Number rawCount =
    (Number) sp.getOutputParameterValue("p_paid_count");

BigDecimal paidTotal =
    (BigDecimal) sp.getOutputParameterValue("p_paid_total");

String label =
    (String) sp.getOutputParameterValue("p_label");

long paidCount = rawCount.longValue();

System.out.println("Count: " + paidCount);
System.out.println("Total: " + paidTotal);
System.out.println("Label: " + label);
```

With the sample data for customer 10, expected output:

```text
Count: 2
Total: 420.00
Label: API:CUSTOMER-10
```

**Note:** the snippet above assumes the procedure only has output parameters, **with no result sets or update counts to consume**. For procedures producing additional results, iterate and process them before reading OUT for higher portability; see the multi-result section.

### 7.1. Why use Number for COUNT?

The actual Java type of an integer output can be affected by SQL type, JDBC driver, and provider. Some platforms return `Long`, while others may return another `Number`. For COUNT data, you can write:

```java
Object raw = sp.getOutputParameterValue("p_paid_count");

if (!(raw instanceof Number number)) {
    throw new IllegalStateException(
        "Expected numeric paid count but got: " + raw);
}

long count = number.longValue();
```

If running older Java without pattern matching for `instanceof`, write:

```java
if (!(raw instanceof Number)) {
    throw new IllegalStateException("Invalid count output");
}
long count = ((Number) raw).longValue();
```

However, watch **value scale and precision**. Do not convert a huge `BigInteger` to `long` without checking for overflow if the domain can exceed limits.

### 7.2. BigDecimal types must be consistent

`DECIMAL(19,2)` corresponds naturally to `BigDecimal`. Never use `double` for monetary values just for a simpler cast.

If the database procedure returns DECIMAL but a driver/provider returns a different type in a special configuration, perform controlled and tested conversion. Never use `new BigDecimal(double)` assuming decimal representation is always exact.

---

## 8. Registering parameters by position

Besides by name, JPA supports positional registration:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_customer_paid_stats");

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN);

sp.registerStoredProcedureParameter(
    2, Long.class, ParameterMode.OUT);

sp.registerStoredProcedureParameter(
    3, BigDecimal.class, ParameterMode.OUT);

sp.registerStoredProcedureParameter(
    4, String.class, ParameterMode.INOUT);

sp.setParameter(1, 10L);
sp.setParameter(4, "API");

sp.execute();

Number count =
    (Number) sp.getOutputParameterValue(2);

BigDecimal total =
    (BigDecimal) sp.getOutputParameterValue(3);

String label =
    (String) sp.getOutputParameterValue(4);
```

Positions `1,2,3,4` correspond to the declaration order in the sample procedure. In JPA's stored procedure API, positional parameters typically start at **1**.

### 8.1. Should you choose names or positions?

| Criterion | By name | By position |
|---|---|---|
| Readability | Easy to see what `p_paid_total` is | Must remember position 3 |
| Reordering DB parameters | May have less impact if driver/provider supports names properly | Easy to break when order changes |
| Compatibility | Driver/database may limit named binding | Some systems handle positional more reliably |
| Contract review | Names and types must match | Position numbers, types, and order must match |
| JPA call style | `setParameter("name", value)` | `setParameter(1, value)` |

Do not be overly confident that named registration always works across every stored procedure/database. For DBMSs or drivers that do not support named parameters in callable statements the way the provider uses them, positional registration can be the more practical choice.

### 8.2. Do not mix the two mechanisms arbitrarily

Use **one clear convention per procedure call**. If you register by position and then call `getOutputParameterValue("p_paid_total")` when the query does not know that name, you may receive an `IllegalArgumentException`.

Stay consistent: register, set, and read outputs using the same named or positional scheme.

---

## 9. A service class encapsulating the call

Instead of having controllers interact directly with `StoredProcedureQuery`, define a clear result type.

```java
package demo.dto;

import java.math.BigDecimal;

public record PaidStats(
    Long customerId,
    long paidCount,
    BigDecimal paidTotal,
    String reportLabel
) {}
```

A DAO/service using an `EntityManager` managed by the caller:

```java
package demo.repository;

import demo.dto.PaidStats;

import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;

import java.math.BigDecimal;
import java.util.Objects;

public final class CustomerStatisticsProcedure {

    public PaidStats fetch(
            EntityManager em,
            long customerId,
            String inputLabel) {

        Objects.requireNonNull(em, "em");
        Objects.requireNonNull(inputLabel, "inputLabel");

        StoredProcedureQuery query = em.createStoredProcedureQuery(
            "sp_customer_paid_stats");

        query.registerStoredProcedureParameter(
            "p_customer_id", Long.class, ParameterMode.IN);

        query.registerStoredProcedureParameter(
            "p_paid_count", Long.class, ParameterMode.OUT);

        query.registerStoredProcedureParameter(
            "p_paid_total", BigDecimal.class, ParameterMode.OUT);

        query.registerStoredProcedureParameter(
            "p_label", String.class, ParameterMode.INOUT);

        query.setParameter("p_customer_id", customerId);
        query.setParameter("p_label", inputLabel);

        query.execute();

        Object rawCount =
            query.getOutputParameterValue("p_paid_count");

        if (!(rawCount instanceof Number)) {
            throw new IllegalStateException(
                "Stored procedure returned nonnumeric count");
        }

        long paidCount = ((Number) rawCount).longValue();

        BigDecimal total = (BigDecimal)
            query.getOutputParameterValue("p_paid_total");

        String label = (String)
            query.getOutputParameterValue("p_label");

        return new PaidStats(
            customerId,
            paidCount,
            total,
            label
        );
    }
}
```

This snippet is for the **sample procedure using only scalar parameters**. If the database returns additional result sets or update counts, add handling before retrieving outputs.

### 9.1. Why convert to a DTO?

- Callers do not have to remember OUT parameter positions.
- Outputs are given clear names and types.
- Anomalous values can be checked centrally in one place.
- The service can translate DB/provider exceptions into appropriate application errors.
- Avoids returning a `StoredProcedureQuery` outside the unit of work and trying to read results after the `EntityManager` is closed.

### 9.2. Do not use a JPA entity to hold arbitrary outputs

Scalar outputs such as statistics fit a DTO/record. A `Customer` entity should represent truly mapped persistent state, not be stuffed with temporary fields matching procedure outputs and treated as database-managed.

---

## 10. @NamedStoredProcedureQuery

JPA lets you declare procedure metadata beforehand using the `@NamedStoredProcedureQuery` annotation.

Example placed on the `Customer` entity:

```java
package demo.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.NamedStoredProcedureQuery;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureParameter;

@NamedStoredProcedureQuery(
    name = "Customer.paidStats",
    procedureName = "sp_customer_paid_stats",
    parameters = {
        @StoredProcedureParameter(
            name = "p_customer_id",
            mode = ParameterMode.IN,
            type = Long.class
        ),
        @StoredProcedureParameter(
            name = "p_paid_count",
            mode = ParameterMode.OUT,
            type = Long.class
        ),
        @StoredProcedureParameter(
            name = "p_paid_total",
            mode = ParameterMode.OUT,
            type = java.math.BigDecimal.class
        ),
        @StoredProcedureParameter(
            name = "p_label",
            mode = ParameterMode.INOUT,
            type = String.class
        )
    }
)
@Entity
public class Customer {
    @Id
    private Long id;

    protected Customer() {}
}
```

The class above is a **minimal metadata illustration**; if the project already has a real `Customer` entity, put the annotation on that entity instead of defining a second same-named entity in the same persistence unit.

Calling the named procedure:

```java
StoredProcedureQuery sp =
    em.createNamedStoredProcedureQuery("Customer.paidStats");

sp.setParameter("p_customer_id", 10L);
sp.setParameter("p_label", "API");

sp.execute();

Number count =
    (Number) sp.getOutputParameterValue("p_paid_count");

BigDecimal total =
    (BigDecimal) sp.getOutputParameterValue("p_paid_total");
```

Because the metadata is already declared, there is no need to repeat `registerStoredProcedureParameter` on each call.

### 10.1. Two names to distinguish

```java
name = "Customer.paidStats"
procedureName = "sp_customer_paid_stats"
```

- `name` is the **named stored procedure query** name in JPA metadata.
- `procedureName` is the procedure name in the **database**.

Calling `createNamedStoredProcedureQuery("sp_customer_paid_stats")` will fail if the annotation only declares `name = "Customer.paidStats"`.

### 10.2. When to use named metadata?

Suitable when:

- A procedure is called from multiple places.
- You want the parameter contract declared in one place.
- The project already has a convention for managing named queries.
- You want to pair a result-set mapping with procedure metadata.

Not every application needs annotations. For a procedure called from only one DAO and changing frequently, registering in code can be simpler and clearer.

---

## 11. INOUT and the difference between input and output values

A small INOUT-only example in MySQL:

```sql
DELIMITER $$

CREATE PROCEDURE sp_normalize_points(
    INOUT p_points INT
)
BEGIN
    IF p_points IS NULL OR p_points < 0 THEN
        SET p_points = 0;
    END IF;
END $$

DELIMITER ;
```

Java:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_normalize_points");

sp.registerStoredProcedureParameter(
    1, Integer.class, ParameterMode.INOUT);

sp.setParameter(1, -5);
sp.execute();

Integer normalizedPoints =
    (Integer) sp.getOutputParameterValue(1);

System.out.println(normalizedPoints); // 0
```

Notice:

- Input is `-5`.
- The procedure processes it and returns `0` through the same parameter.
- The initial value passed by Java does not become the output automatically: you must call `getOutputParameterValue`.
- The procedure only processes the parameter and does not necessarily modify any database table.
- If `NULL` is allowed as input, consider how the provider/driver handles null input on `INOUT`; verify on the real stack.

### 11.1. Do not use INOUT when only OUT is needed

If Java does not need to supply an initial value, use OUT. Declaring INOUT merely "to be sure output can be read" can force callers to provide an unnecessary input value and add complexity.

---

## 12. What boolean does execute() return?

An easy point of confusion:

```java
boolean result = sp.execute();
```

**`result` does not indicate business success or failure as a true/false flag.**

It reflects the **type of the first result** of the stored procedure call:

- `true` if the first result is a **result set**.
- `false` if the first result is an **update count** or there is no first result set.

Therefore:

```java
if (!sp.execute()) {
    throw new IllegalStateException("Stored procedure failed");
}
```

is **wrong**. A procedure with only OUT parameters can execute successfully and return `false`.

To know whether a call succeeded at the JPA/JDBC level, observe whether `execute()` throws an exception and check the **business outputs** per the procedure contract. For write operations, a successful commit is also part of the outcome.

### 12.1. What is a result set?

A procedure can emit a set of rows:

```sql
SELECT id, customer_id, total_amount
FROM purchase_orders
WHERE customer_id = p_customer_id;
```

If the procedure returns a result set first, `execute()` may return `true` and `getResultList()` is used to fetch those rows.

### 12.2. What is an update count?

A procedure can execute an `UPDATE` and the database/driver emits an **update count** as a result. `getUpdateCount()` returns the count for the current update count if present, or a value indicating no update count per the API.

A stored procedure can produce **multiple results** rather than a single result set.

---

## 13. Reading multiple result sets and update counts

For procedures returning multiple results, JPA provides:

```java
boolean execute();
List<?> getResultList();
int getUpdateCount();
boolean hasMoreResults();
Object getOutputParameterValue(...);
```

A conceptual loop:

```java
boolean isResultSet = sp.execute();

while (true) {
    if (isResultSet) {
        List<?> rows = sp.getResultList();

        System.out.println(
            "Result set rows: " + rows.size());

        // Process/map rows into DTOs here.
    } else {
        int updateCount = sp.getUpdateCount();

        if (updateCount == -1) {
            // No current result set/update count remaining.
            break;
        }

        System.out.println(
            "Updated rows: " + updateCount);
    }

    isResultSet = sp.hasMoreResults();
}

// Retrieve OUT/INOUT after processing results.
Object output =
    sp.getOutputParameterValue("p_paid_total");
```

**Goal:** do not assume a procedure returns only one result set. With some databases/drivers, you must **consume result sets and update counts before reading OUT parameters** to stay portable.

### 13.1. Why can reading OUT too early cause issues?

Some driver/procedure protocols make OUT values available only after prior results have been processed. JPA recommends retrieving output parameters after processing result sets/update counts to avoid provider-specific ordering dependencies.

With the sample procedure `sp_customer_paid_stats`, which uses `SELECT ... INTO` and emits no result set, you can call `execute` and read OUT directly. But for stored procedures with SELECTs returning rows, design an explicit sequence.

### 13.2. Result sets do not automatically create entities

If a stored procedure returns `id, customer_id, total_amount`, `getResultList()` may return `Object` arrays or entity objects depending on mapping and the `createStoredProcedureQuery` overload.

Do not cast every result to `PurchaseOrder` without configuring result mapping.

### 13.3. Update count behavior across databases

Some DBMSs emit update counts for SQL inside a procedure; some drivers or settings use `SET NOCOUNT ON` (SQL Server) to suppress row-count messages. Those details alter the number of results to process.

Do not use the number of `hasMoreResults()` calls as proof that the procedure ran the right business logic.

---

## 14. Reading result sets using resultClasses

If a procedure produces rows matching an entity mapping, you can create:

```java
StoredProcedureQuery sp = em.createStoredProcedureQuery(
    "sp_find_paid_orders",
    PurchaseOrder.class
);
```

After registering the appropriate IN parameter:

```java
sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN);

sp.setParameter(1, customerId);

boolean firstIsResultSet = sp.execute();

if (firstIsResultSet) {
    @SuppressWarnings("unchecked")
    List<PurchaseOrder> orders = sp.getResultList();

    for (PurchaseOrder order : orders) {
        System.out.println(order.getId());
    }
}
```

Important condition: the result set must include matching columns/mappings for the provider to construct the entity (including identity and required fields). If only a few aggregate columns are returned, do not map them into a full managed entity.

### 14.1. Using @SqlResultSetMapping for DTOs or complex results

JPA supports `@SqlResultSetMapping` and `@ConstructorResult` for native result set mapping scenarios. For example, a procedure returning:

```text
order_id (BIGINT)
total_amount (DECIMAL)
```

You can define a DTO `PaidOrderRow(Long id, BigDecimal amount)` and a compatible result mapping, then create a stored procedure query referencing the `resultSetMapping` name via the API.

Pay attention to constructor parameter order and JDBC types. Do not use constructor mapping assuming returned columns have different aliases than declared in metadata.

### 14.2. Output parameters remain independent

Even when using `resultClasses` or `resultSetMappings`, `OUT`/`INOUT` parameters must still be registered and read per contract. Result set mapping **does not automatically bind** OUT parameters into fields on a DTO without separate logic.

---

## 15. REF_CURSOR: cursor-based results

`ParameterMode.REF_CURSOR` is used for stored procedures returning a cursor on supporting databases/providers. Unlike a `BigDecimal` or `String` OUT, a cursor contains multiple rows.

Conceptual illustration:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_open_customer_orders");

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN);

sp.registerStoredProcedureParameter(
    2, void.class, ParameterMode.REF_CURSOR);

sp.setParameter(1, customerId);

sp.execute();

// How rows are fetched from the cursor must match
// the mapping/result handling supported by the provider.
List<?> rows = sp.getResultList();
```

**Do not copy this example as a recipe that runs on every DBMS.** Procedure cursor-opening definitions, `REF_CURSOR` positions, JDBC registration, result mapping, and result set reading differ across Oracle, PostgreSQL, and other DBMSs.

### 15.1. PostgreSQL functions and procedures are two distinct concepts

PostgreSQL has **functions** and **procedures**, using `SELECT ...` and `CALL ...` syntax respectively in appropriate contexts. Returning `refcursor`, transaction requirements, driver translation of callable syntax, and JPA provider support must be checked carefully.

A function returning `SETOF` or `TABLE(...)` may fit a native SELECT query better than calling it as a stored procedure with an OUT cursor. Do not assume every function in a database is called via `createStoredProcedureQuery()` like a MySQL procedure.

### 15.2. When should REF_CURSOR be used?

When:

- A legacy system already defines procedures returning cursors.
- The provider/driver supports it and the team has integration tests.
- You must conform to an existing DB contract.
- A clear mapping exists for rows returned by the cursor.

If the requirement is simply querying a standard list of entities, JPQL/Criteria/native queries can be simpler and more portable.

---

## 16. Passing NULL as input

With a nullable IN parameter:

```java
sp.registerStoredProcedureParameter(
    "p_filter", String.class, ParameterMode.IN);

sp.setParameter("p_filter", null);
```

This must be verified on your specific stack:

- Does the procedure accept `NULL` for that parameter?
- Does the provider pass SQL NULL or skip binding per policy? Some providers have dedicated settings for passing null procedure parameters.
- Does the DB procedure have a default parameter and distinguish "not passed" from "passed NULL"?
- If an INOUT input is NULL, does the driver register/bind it appropriately?
- With overloaded procedures, is an explicit type needed so the database resolves the right overload?

### 16.1. Do not confuse NULL OUT with an error

An OUT parameter can legitimately return `NULL`:

```java
Object raw =
    sp.getOutputParameterValue("p_optional_value");

if (raw == null) {
    // Distinguish by contract: "no data",
    // or an error recorded by the procedure via another status code?
}
```

Do not immediately cast and call `.toString()` without checking for null.

### 16.2. NULL and 0 can carry different meanings

For example:

- `paidCount = 0`: confirms there are no PAID orders.
- `paidTotal = 0.00`: sum of PAID orders is 0.
- `paidTotal = NULL`: may mean the procedure had no value or could not calculate it.

Do not blindly `COALESCE` every output to 0 if business rules need to distinguish "not computable" from "none."

---

## 17. Data types and converting outputs

Suggested consistent mapping examples:

| SQL/Database type | Commonly chosen Java type | Notes |
|---|---|---|
| BIGINT | `Long` | Driver may return a different `Number` in some scenarios |
| INT | `Integer` | Do not confuse with `Long` |
| DECIMAL(p,s) | `BigDecimal` | Never use `double` for money |
| VARCHAR | `String` | Can be NULL |
| DATE | `java.sql.Date` or date type supported by provider | Depends on driver/version and mapping |
| TIMESTAMP | `java.sql.Timestamp` or `LocalDateTime` as supported | Timezone and precision need verification |
| BOOLEAN/BIT | `Boolean` | DBMS mapping differs |
| REF_CURSOR | Result set/cursor mapping | Not a simple scalar cast |

### 17.1. Do not cast integers blindly

Wrong:

```java
Long count = (Long)
    sp.getOutputParameterValue("p_paid_count");
```

If the provider returns `BigInteger` or `Integer`, the cast will fail. When variants must be handled, use `Number` and convert after checking:

```java
Object value = sp.getOutputParameterValue("p_paid_count");

if (value == null) {
    throw new IllegalStateException(
        "Procedure did not return paid_count");
}

if (!(value instanceof Number)) {
    throw new IllegalStateException(
        "Expected numeric output");
}

long count = ((Number) value).longValue();
```

However, using `Number` does not replace domain range checks. If values can be very large, use checked conversions such as `longValueExact()` on `BigInteger`/`BigDecimal`.

### 17.2. Do not hard-code output types solely from a SELECT expression

For instance, `COUNT(*)` in the database may be inferred by a provider/driver as a different type than common Java integers. The best contract is checking the actual SQL parameter type of the procedure, JDBC metadata, and integration tests.

---

## 18. How do stored procedures work with transactions?

Read-only stored procedures can be called outside explicit transactions in some configurations. But when a procedure **writes data** or a business use case requires consistency, an appropriate transaction is required.

Example in Java SE using a `RESOURCE_LOCAL` persistence unit:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    try {
        StoredProcedureQuery sp =
            em.createStoredProcedureQuery("sp_update_loyalty_points");

        sp.registerStoredProcedureParameter(
            1, Long.class, ParameterMode.IN);

        sp.registerStoredProcedureParameter(
            2, Integer.class, ParameterMode.IN);

        sp.setParameter(1, customerId);
        sp.setParameter(2, extraPoints);

        sp.execute();

        tx.commit();
    } catch (RuntimeException failure) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw failure;
    }
} finally {
    em.close();
}
```

The procedure `sp_update_loyalty_points` is only a hypothetical example: the database must define a procedure with a matching contract for this code to run.

### 18.1. Calling a procedure does not replace commit

`sp.execute()` succeeding does not mean the transaction has committed. If the transaction rolls back afterward, database changes belonging to the transaction may be discarded.

### 18.2. Does a procedure commit on its own?

Some DBMS/procedure settings allow or restrict transaction control inside a procedure. Across PostgreSQL, SQL Server, MySQL, and Oracle, rules differ and also depend on whether the procedure is called inside a client-managed transaction.

Do not design a JPA call assuming the database procedure "always self-commits" if you want the application to retain control of the unit of work. Define clearly **who owns the transaction boundary**: the Java transaction manager or the procedure/database.

### 18.3. A procedure can participate in multiple SQL statements

A procedure can UPDATE several tables inside the same database transaction. If the DBMS supports matching transaction semantics, rollback cancels uncommitted UPDATEs. However, external side effects or vendor-supported autonomous transactions may not follow the same rollback.

---

## 19. Flushing before calling a procedure

A subtle scenario: the application modified a managed entity in the persistence context without flushing yet, and then calls a procedure that reads database data.

```java
Customer customer = em.find(Customer.class, customerId);
customer.changeStatus(CustomerStatus.ACTIVE);

// Do not assume the procedure sees the new field automatically
// if the change only lives in the persistence context.

StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_customer_paid_stats");
```

Here the procedure executes SQL directly in the database. If the business result depends on changes just made to managed entities, think about **flush ordering**.

### 19.1. Intentional flush inside a transaction

```java
tx.begin();

Customer customer = em.find(Customer.class, customerId);
customer.changeStatus(CustomerStatus.ACTIVE);

em.flush(); // Synchronize relevant state to DB within TX.

// The procedure can read the newly flushed data
// under the same transaction's visibility.
callProcedure(em, customerId);

tx.commit();
```

Do not conclude that a stored procedure call always triggers flushing identically to every JPQL query across all providers and configurations. Use explicit `flush` when logic depends on data newly written in the same transaction.

### 19.2. Flush is still not commit

If `em.flush()` emitted SQL, then the procedure failed and the transaction rolled back, uncommitted changes are discarded. Do not publish external events claiming "saved successfully" merely because the procedure could read the flushed data within the same transaction.

### 19.3. Be careful when a procedure modifies a managed entity's row

If a procedure UPDATEs a row for which the `EntityManager` holds a managed instance:

```text
Persistence context:
  Customer#10.points = 20

Procedure:
  UPDATE customers SET points = 30 WHERE id = 10

Persistence context may still hold:
  Customer#10.points = 20
```

JPA **does not automatically synchronize every managed entity** with SQL executed by a procedure outside its dirty checking.

You may need `em.refresh(customer)` where appropriate, or `em.clear()`/a fresh context. Avoid flushing stale pending changes that overwrite the procedure's results. Design operation ordering, locking/versioning, and cache invalidation explicitly.

---

## 20. @NamedStoredProcedureQuery and multiple results

The annotation can declare:

- `name` and `procedureName`.
- `parameters` list.
- `resultClasses` and/or `resultSetMappings` per the JPA contract.
- `hints` if supported by the provider.

Structural example:

```java
@NamedStoredProcedureQuery(
    name = "PurchaseOrder.findPaidByCustomer",
    procedureName = "sp_find_paid_orders",
    parameters = {
        @StoredProcedureParameter(
            name = "p_customer_id",
            mode = ParameterMode.IN,
            type = Long.class
        )
    },
    resultClasses = PurchaseOrder.class
)
```

The procedure must return columns matching the `PurchaseOrder` entity, and the provider must understand the result-set mapping. This is declarative metadata; the application still needs to call `createNamedStoredProcedureQuery`, `setParameter`, `execute`, and process the result set.

Do not add `resultClasses` to a procedure returning only scalar outputs expecting JPA to construct entities from OUT values.

---

## 21. Spring Data JPA and stored procedures

Spring Data JPA supports declaring stored procedures via `@Procedure` and repository mechanisms. However, mapping multiple `OUT`/`INOUT`/result sets depends on Spring Data version, JPA provider, and procedure contract.

Simple example where a procedure returns one scalar OUT:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    @Procedure(procedureName = "sp_count_paid_orders")
    Long countPaidOrders(
        @Param("p_customer_id") Long customerId
    );
}
```

This example assumes the **database defines** `sp_count_paid_orders` with IN `p_customer_id` and a single OUT count matching a contract Spring Data/the provider can map to the return value. This is not an implementation of the multi-OUT `sp_customer_paid_stats` procedure from earlier.

### 21.1. When procedures are complex, use a custom repository

If a procedure has:

- Multiple OUT parameters.
- INOUT.
- Multiple result sets/update counts.
- `REF_CURSOR`.
- Custom DTO mapping.
- Sensitive result-reading order.

then a custom repository using `EntityManager.createStoredProcedureQuery` usually gives clearer control.

Service example:

```java
@Service
public class CustomerReportService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public PaidStats getPaidStats(long customerId) {
        return procedure.fetch(em, customerId, "API");
    }
}
```

Here `procedure` is a `CustomerStatisticsProcedure` dependency injected/supplied appropriately in the application; the snippet focuses on the service boundary. Import Spring `@Service`, `@Transactional`, and Jakarta `@PersistenceContext` in real runnable code.

### 21.2. @Transactional(readOnly=true) does not strictly block write procedures

Spring `readOnly = true` expresses read-only intent and may apply optimizations/hints to the connection/provider. It is not a security policy guaranteeing the database will reject every write procedure. If a procedure has side effects, classify the service as a write operation, use an appropriate transaction, and restrict `EXECUTE` privileges.

### 21.3. Do not call em.getTransaction() on a JTA-managed EM

If Spring/Jakarta EE manages the `EntityManager` under JTA or a transaction manager, do not copy `RESOURCE_LOCAL` code to call `EntityTransaction.begin()` manually. Use the configured transaction manager/framework API.

---

## 22. Common mistakes when assigning parameters

### 22.1. Forgetting to register a parameter

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_customer_paid_stats");

sp.setParameter("p_customer_id", 10L);
```

If the query does not know this parameter, you may get `IllegalArgumentException` or a binding error. Register all parameters via the API or use named metadata.

### 22.2. Registering the wrong ParameterMode

For example, DB declares `INOUT p_label` but Java registers `IN`:

```java
sp.registerStoredProcedureParameter(
    "p_label", String.class, ParameterMode.IN);
```

The application will lack the proper contract to read output; the driver may raise an error. The Java mode must match the procedure signature.

### 22.3. Forgetting to set the INOUT value

```java
sp.registerStoredProcedureParameter(
    "p_label", String.class, ParameterMode.INOUT);

sp.execute();
```

If the input needs initialization, omitting `setParameter` can cause an error or unexpected values. Set the input explicitly.

### 22.4. Passing the wrong type

```java
sp.registerStoredProcedureParameter(
    "p_customer_id", Long.class, ParameterMode.IN);

sp.setParameter("p_customer_id", "10");
```

`"10"` is a `String`, not a `Long`. Do not rely on the database implicitly coercing types on every driver.

### 22.5. Wrong position

```java
sp.setParameter(2, 10L);
```

In the example, position 2 is OUT count, not IN `customerId`. Passing to the wrong position can raise an error or feed wrong data to the procedure.

### 22.6. Reading output before execute

```java
sp.getOutputParameterValue("p_paid_total");
sp.execute();
```

Outputs are generally not available before the procedure executes. Execute first and process results before reading output.

### 22.7. Mistaking `execute()` false for failure

`boolean first = sp.execute()` is not a business success flag; `false` can still be a completely successful procedure call.

### 22.8. Reading output as a result set

```java
List<?> rows = sp.getResultList();
```

is not how to fetch `p_paid_total` from an OUT parameter of the sample procedure, which has no result set. Use `getOutputParameterValue`.

### 22.9. Casting output to the wrong type

`(Long) output` can throw `ClassCastException` if the provider/driver returns another `Number` type. Verify the actual type on the deployed database.

### 22.10. Reading OUT while result sets are unprocessed

With multi-result procedures, some drivers require consuming result sets/update counts before outputs become accessible. Design an explicit result-reading step.

### 22.11. Forgetting a transaction when a procedure writes

If a procedure performs UPDATE/INSERT/DELETE, configure a transaction boundary and rollback handling. Calling `execute` does not equal `commit`.

### 22.12. Not flushing managed state before a reading procedure

A procedure reading the database may not see changes still sitting only in the persistence context. Flush deliberately inside the transaction if business logic requires it.

### 22.13. Thinking a procedure update refreshes entities automatically

If a procedure modifies a row managed by the `EntityManager`, the managed entity can become stale. Refresh/clear/re-create the context per policy.

---

## 23. Portability pitfalls across databases and providers

### 23.1. MySQL/MariaDB

Stored procedures are commonly declared with `CREATE PROCEDURE` and `IN`/`OUT`/`INOUT`. `DELIMITER` syntax belongs to client scripts. The driver/JPA provider must have appropriate metadata access privileges; check named parameter support, OUT handling, and transactions.

### 23.2. SQL Server

Has T-SQL procedures with `OUTPUT` parameters and sometimes return statuses. SQL Server can emit multiple update counts from statements inside a procedure; `SET NOCOUNT ON` is often used when unnecessary rowcount messages are unwanted. Still, the JPA/provider combination must be tested on the real JDBC driver.

A procedure with a **return code** is not the same as a regular OUT parameter in every API; verify the signature/callable syntax supported by the provider.

### 23.3. Oracle

PL/SQL packages, procedures, functions, and `SYS_REFCURSOR` have specific calling and mapping rules. `REF_CURSOR` typically requires verifying result mapping, parameter positions, and transactions. Do not extrapolate from MySQL syntax to Oracle.

### 23.4. PostgreSQL

Distinguish `CALL` procedures from `SELECT` functions. In particular, `refcursor`, result sets, `INOUT`, transaction control, and JDBC callable statement handling can differ significantly from MySQL.

### 23.5. Hibernate and other JPA providers

Hibernate ORM has its own extensions and rules for `CallableStatement` and procedure results. EclipseLink or other providers may generate SQL or handle cursors differently.

**Never promise that simply changing a JDBC URL makes every JPA stored procedure work on a new DBMS.** Stored procedures are a strong point of database coupling; integration tests per provider + driver + DBMS + version combination are essential.

---

## 24. Exception handling and rollback

A procedure call can fail at:

- `createStoredProcedureQuery` if the name/configuration is invalid.
- `registerStoredProcedureParameter` if the declaration is wrong.
- `setParameter` if the name/position/type is wrong.
- `execute` due to missing procedure, lack of privileges, SQL error, or constraint violation.
- `getResultList`/`hasMoreResults` during result handling.
- `getOutputParameterValue` due to mode, position, lifecycle, or type.
- `commit` due to database/locking errors.

`RESOURCE_LOCAL` pattern:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    try {
        StoredProcedureQuery sp =
            em.createStoredProcedureQuery("sp_update_loyalty_points");

        sp.registerStoredProcedureParameter(
            1, Long.class, ParameterMode.IN);

        sp.registerStoredProcedureParameter(
            2, Integer.class, ParameterMode.IN);

        sp.setParameter(1, customerId);
        sp.setParameter(2, delta);

        sp.execute();

        tx.commit();
    } catch (RuntimeException failure) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
        }
        throw failure;
    }
} finally {
    em.close();
}
```

This example assumes `sp_update_loyalty_points` is a write procedure defined in the DB. If `commit()` fails due to a connection drop right at confirmation time, the application may not know for sure whether the database committed. For write procedures with side effects, use an **idempotency key** and a retry/reconciliation policy rather than blind retries.

### 24.1. Do not hide the original error

If rollback also fails, do not replace the original exception with the cleanup exception without preserving context. `Throwable.addSuppressed` helps diagnostics. If an error happens after the procedure altered an external system outside the DB, database rollback will not undo that external effect.

### 24.2. Resource lifecycle

`StoredProcedureQuery` is tied to an `EntityManager`/context and associated JDBC resources. Never return a `StoredProcedureQuery` object outside the scope of a closed `EntityManager` expecting to read results later. Collect outputs, map them to DTOs, and close resources at the right time.

---

## 25. EXECUTE privileges and data security

A production application needs a database principal with least-privilege permissions:

- Grant `EXECUTE` only on procedures the application actually uses.
- If a procedure writes data, check procedure owner/definer/execution context privileges per DBMS.
- Do not grant the application account privileges to create/alter procedures unless required.
- Do not write passwords or sensitive data to logs.
- Do not use procedures to bypass business authorization rules in services.
- Never concatenate procedure names/SQL from user input without a controlled allowlist.

### 25.1. Parameter binding prevents injection at the call layer

Right:

```java
sp.setParameter("p_customer_id", customerId);
```

Do not build a procedure call SQL string by concatenating user-entered values:

```java
String sql = "CALL sp_customer_paid_stats(" +
    userInput + ", ...)";
```

However, **safe binding in Java does not guarantee code inside the procedure is safe** if the procedure concatenates dynamic SQL from parameters without proper validation/binding.

### 25.2. Do not treat procedures as "safe black boxes"

Understand what data the procedure reads/writes, its locking, transaction control, dynamic SQL, logging, and side effects. A procedure can hide a substantial amount of work behind one short `execute()` call in Java.

---

## 26. Monitoring and performance tuning

A stored procedure call can encompass multiple SQL statements, JOINs, cursors, and computational steps. Therefore:

- Measure **total execution and result-reading time**, not just the time to create `StoredProcedureQuery`.
- Inspect query plans for SQL inside the procedure.
- Check indexes on filter/join columns such as `customer_id`, `order_status`.
- Check result set/cursor sizes.
- Avoid procedures returning millions of rows when an API only needs a few summary metrics.
- Do not assume a procedure is faster than JPQL simply because it lives in the database.
- Do not call a heavy procedure hundreds of times in a loop when batching/grouping or a proper query works.

Example index matching the statistics query:

```sql
CREATE INDEX idx_orders_customer_status
ON purchase_orders(customer_id, order_status);
```

Indexes improve certain execution plans, though effectiveness depends on data distribution and the database optimizer. Inspect `EXPLAIN`/execution plans on the real DB.

---

## 27. Practice Exercise A — Basic OUT

1. Create the schema and sample data.
2. Define `sp_customer_paid_stats` in MySQL.
3. Call the procedure directly using MySQL CLI/Workbench to verify the contract.
4. Create a `StoredProcedureQuery` using the physical name.
5. Register all four parameters.
6. Set `p_customer_id=10` and `p_label='API'`.
7. Call `execute()`.
8. Read `p_paid_count`, `p_paid_total`, `p_label`.
9. Verify expected results: `2`, `420.00`, and `API:CUSTOMER-10`.
10. Test customer 20 and verify results `0` and `0.00`.

## 28. Practice Exercise B — Calling by position

1. Call the same procedure while registering parameters at positions 1–4.
2. Set inputs at positions 1 and 4.
3. Read outputs at positions 2, 3, and 4.
4. Compare results with the named-call approach.
5. Intentionally swap positions in an error test.
6. Observe provider/driver messages and explain why procedure contract ordering matters.

## 29. Practice Exercise C — INOUT

1. Create `sp_normalize_points(INOUT p_points INT)`.
2. Pass `-5`, read result `0`.
3. Pass `50`, read result `50`.
4. Test `NULL` input if supported by driver/provider.
5. Mistakenly register as `IN` and observe output retrieval behavior.
6. Explain the difference between passing input and reading output for the same parameter.

## 30. Practice Exercise D — @NamedStoredProcedureQuery

1. Place the annotation on the existing `Customer` entity.
2. Declare `name="Customer.paidStats"`.
3. Declare `procedureName="sp_customer_paid_stats"`.
4. Declare all parameters and modes.
5. Call `em.createNamedStoredProcedureQuery("Customer.paidStats")`.
6. Set inputs, execute, and read outputs.
7. Try mistakenly passing `procedureName` to the named API to see the difference.
8. Evaluate whether metadata belongs in annotations or DAOs in your project.

## 31. Practice Exercise E — Result set vs OUT

Design a second test procedure:

```sql
-- Pseudocode: exact syntax depends on DBMS.
PROCEDURE sp_report(
    IN customer_id,
    OUT total_paid
):
    SELECT ...;           -- emits result set
    SET total_paid = ...; -- scalar output
```

1. Execute using `StoredProcedureQuery`.
2. Record the boolean returned by `execute()`.
3. Use `getResultList()` for the first result set.
4. Use `hasMoreResults()` and `getUpdateCount()` when multiple results exist.
5. After finishing, read the OUT parameter.
6. Explain why `execute()==false` does not prove the procedure failed.

## 32. Practice Exercise F — Null output and conversion

1. Create a procedure with an OUT `VARCHAR` that can return NULL.
2. Verify `getOutputParameterValue` returns null.
3. Do not call `toString()` before checking null.
4. Create an OUT `DECIMAL` with fractional values.
5. Verify `BigDecimal` preserves precision.
6. Create an OUT `BIGINT` with a large number and test `Number` conversion.
7. Test a mismatched result mapping/constructor type and record the error.

## 33. Practice Exercise G — Write procedures and transactions

1. Create a procedure that updates loyalty points.
2. Begin a resource-local transaction.
3. Call the procedure to add points.
4. Roll back instead of committing.
5. Open a new `EntityManager` and verify points are unchanged.
6. Repeat and commit successfully.
7. Load the same `Customer` in a context holding old state and observe stale state when the procedure modifies the row.
8. Deliberately refresh or use a fresh context to read accurate data.
9. Trigger a constraint/error to observe the exception and rollback handling.

**Note:** if the procedure performs vendor-specific transaction control internally, revisit the assumptions of this exercise. Experiments should use a procedure that does not self-commit so the application controls the transaction.

## 34. Practice Exercise H — Portability checks

If multiple database environments are available:

1. Run the MySQL procedure with a compatible MySQL driver.
2. Note named/positional parameter support.
3. Check the SQL types returned by the driver for OUT `BIGINT`/`DECIMAL`.
4. Implement an equivalent procedure on another DBMS using its own syntax.
5. Test result sets and update counts.
6. Verify cursor handling if supported by the DBMS.
7. Do not just swap JDBC URLs and assume the procedure definition is portable.
8. Record database, JDBC driver, and JPA provider versions.

---

## 35. Checklist before finalizing a procedure call

| Question | What to verify |
|---|---|
| Which schema owns the procedure? | Name, schema, package if required by DBMS |
| Does Java have `EXECUTE` privilege? | DB principal and execution context |
| Registered by name or position? | Consistent, supported by driver/provider |
| What parameters are in the signature? | Name/position/type/mode |
| Has INOUT had its input set? | Not just registered and read |
| Can OUT be NULL? | Null handling and business contract |
| Could numeric types vary? | Controlled `Number`/`BigDecimal` conversion |
| Does the procedure return result sets? | Mapping and proper consumption order |
| Are there update counts? | `getUpdateCount`/`hasMoreResults` |
| Is OUT read after processing results? | Protocol portability |
| Is `REF_CURSOR` involved? | Provider/DBMS-specific mapping |
| Does the procedure write data? | Transaction boundary and rollback |
| Are managed entities updated by the procedure? | Flush ordering, refresh/clear |
| Are there external side effects? | Idempotency and rollback distinction |
| Tested against a real DB? | Not just unit tests with mocks |
| Is logging adequate? | No sensitive data leaked |
| Are result limits and timeouts configured? | Performance and resource safety |

---

## 36. Review questions

1. How does `StoredProcedureQuery` differ from a standard JPQL query regarding its result contract?
2. What is the data direction of an `IN` parameter?
3. Which method reads an `OUT` parameter?
4. Which operations does `INOUT` require on the Java side?
5. How does `REF_CURSOR` differ from an `OUT BigDecimal`?
6. What information does `registerStoredProcedureParameter` require?
7. When using positional parameters, is the first position 0 or 1?
8. Why might named registration not be portable across every driver?
9. For which `ParameterMode`s should `setParameter` be used?
10. Why can a procedure succeed even when `execute()` returns false?
11. Do `getResultList` and `getOutputParameterValue` read the same kind of data?
12. What does `getUpdateCount` represent?
13. Why must we care about processing result sets/update counts before OUT?
14. When are `resultClasses` or `@SqlResultSetMapping` needed?
15. How does `@NamedStoredProcedureQuery.name` differ from `procedureName`?
16. Does a procedure with only scalar OUT parameters need `resultClasses`?
17. Why shouldn't you assume `COUNT(*)` is always `Long` without checking the driver?
18. Why should `DECIMAL` use `BigDecimal`?
19. Can OUT return NULL, and how should it be handled?
20. Why doesn't `execute` automatically commit a `RESOURCE_LOCAL` transaction?
21. How does `flush()` differ from `commit()` before calling a procedure?
22. When a procedure modifies a row while JPA holds an old managed entity, what risk arises?
23. Why might refresh/clear be necessary after a write procedure?
24. Why are stored procedures not portable by default when changing DBMSs?
25. How can PostgreSQL functions and procedures be invoked differently?
26. Why does `REF_CURSOR` require checking the provider/driver?
27. Does Spring `@Transactional(readOnly=true)` strictly forbid write procedures?
28. If a transaction rolls back after a procedure, do external side effects outside the DB disappear automatically?
29. Why shouldn't `StoredProcedureQuery` be returned outside a closed `EntityManager` scope?
30. What errors commonly appear at `getOutputParameterValue`?
31. When a procedure returns multiple results, why shouldn't you just call `getResultList` once?
32. How do you verify a procedure call properly without confusing a database error with a JPA mapping error?

---

## 37. Quick reference sheet

| Need | API / JPA |
|---|---|
| Create procedure call by physical name | `em.createStoredProcedureQuery("sp_name")` |
| Use named metadata | `em.createNamedStoredProcedureQuery("Query.name")` |
| Register IN by name | `registerStoredProcedureParameter("p", Type.class, ParameterMode.IN)` |
| Register OUT by position | `registerStoredProcedureParameter(2, Type.class, ParameterMode.OUT)` |
| Register INOUT | `ParameterMode.INOUT` |
| Register cursor | `ParameterMode.REF_CURSOR` if supported by DB/provider |
| Pass input | `setParameter(nameOrPosition, value)` |
| Execute procedure | `execute()` |
| Retrieve OUT | `getOutputParameterValue(nameOrPosition)` |
| Read current result set | `getResultList()` |
| Read current update count | `getUpdateCount()` |
| Advance to next result | `hasMoreResults()` |
| Declare named procedure | `@NamedStoredProcedureQuery` |
| Atomic data writes | Appropriate transaction boundary |
| Sync pending managed state before procedure | `em.flush()` when needed within a valid transaction |
| Reload entity after procedure modifies row | `em.refresh` or fresh context per policy |

### Summary diagram

```text
            JAVA / JPA
                |
                | createStoredProcedureQuery
                v
       StoredProcedureQuery
                |
     +----------+----------+
     | register parameters |
     +----------+----------+
                |
           set IN/INOUT
                |
             execute
                |
        +-------+-------+
        |               |
    Result sets      Update counts
    getResultList    getUpdateCount
        |               |
        +-------+-------+
                |
          hasMoreResults
                |
        getOutputParameterValue
                |
                v
          DTO / Service result
                |
                v
         commit / rollback
          (if write TX)
```

**Final rule:** to call stored procedures safely from JPA, **match the exact signature** (name/position/Java type/`ParameterMode`), **explicitly assign inputs**, **execute**, **process result sets/update counts if any**, and then **read `OUT`/`INOUT`** per contract. Do not treat `execute()` as a business success flag, do not confuse OUT with result sets, and do not assume stored procedures are portable across databases. For write procedures, transactions, flush ordering, managed entity state, and idempotency matter just as much as reading parameters correctly.
