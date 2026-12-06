# Working with REF_CURSOR When Supported by the DBMS and Provider

When a Java application using JPA calls a **stored procedure**, the result does not have to be an integer or string parameter. A procedure can return **a set of data rows** through a **`REF_CURSOR`** parameter. For databases and JPA providers supporting this mechanism, Jakarta Persistence provides `StoredProcedureQuery` with `ParameterMode.REF_CURSOR` to access results at the JPA level.

For example, an order system has a procedure taking an order status and returning a cursor to matching orders:

```sql
-- Oracle PL/SQL: example procedure signature.
PROCEDURE list_orders_by_status(
    p_status IN VARCHAR2,
    p_rows   OUT SYS_REFCURSOR
);
```

On the Java side:

```java
StoredProcedureQuery procedure =
    em.createStoredProcedureQuery(
        "list_orders_by_status", PurchaseOrder.class);

procedure.registerStoredProcedureParameter(
    "p_status", String.class, ParameterMode.IN);
procedure.registerStoredProcedureParameter(
    "p_rows", void.class, ParameterMode.REF_CURSOR);

procedure.setParameter("p_status", "PAID");

List<?> rows = procedure.getResultList();
```

This snippet illustrates the main idea, but **is not enough to guarantee it runs on every DBMS**. Support for registering `REF_CURSOR`, parameter names/types, calling procedures vs functions, row mapping, transaction management, and cursor lifetime all depend on **database + JDBC driver + JPA provider + version**.

**Lesson objectives:** understand what `REF_CURSOR` actually is, when to use it, how to call and retrieve results via `StoredProcedureQuery`, how to map entities/DTOs, handling multiple cursors, differences between Oracle and PostgreSQL, portability limits, transaction and cursor lifecycles, large-dataset optimization, security, testing, and troubleshooting.

## 1. What is `REF_CURSOR`?

In many DBMSs, a **cursor** represents state for accessing a query result set. Instead of returning a fixed number of scalar values, a procedure can **open a cursor** for a `SELECT` statement and pass a **cursor reference** back to the caller.

Concept:

```text
Java application
    |
    | Call procedure with p_status = "PAID"
    v
Database stored procedure
    |
    | OPEN p_rows FOR
    |     SELECT ... FROM purchase_orders
    |     WHERE status = 'PAID'
    v
REF_CURSOR output parameter
    |
    | Driver/provider reads the rows
    v
List<PurchaseOrder> or ResultSet
```

Points to distinguish:

- A **Cursor** is a result-set access mechanism, usually stateful and tied to a database session/connection.
- **`REF_CURSOR`** is a reference to a cursor passed via a parameter or return value depending on DB capabilities.
- **JDBC `ResultSet`** is the Java interface for reading rows from a result; a driver may expose cursor data via `ResultSet`.
- **JPA `getResultList()`** is the interface for receiving a mapped result list; it does not imply keeping a server-side cursor open for Java to read row by row.

**Do not equate `REF_CURSOR` with `List`.** `REF_CURSOR` belongs to the database interaction model; `List` is an in-JVM collection. JPA can convert cursor results into a `List`, which may materialize many rows into memory.

## 2. When does returning `REF_CURSOR` from a stored procedure make sense?

Some scenarios:

1. The database has an **existing business procedure** returning rows via `SYS_REFCURSOR` (Oracle) or `refcursor` (PostgreSQL).
2. Filtering/reconciliation logic must reside in the database due to organizational, optimization, or access-privilege requirements.
3. The system needs to run a multi-step SQL workflow and return a result list to the application.
4. A procedure must return **multiple result sets** (multiple cursors) or combine result sets with scalar `OUT` parameters.
5. The application integrates with a database interface owned by another team and cannot freely rewrite procedures into JPQL.

Conversely, if you only need:

```sql
SELECT * FROM purchase_orders WHERE status = 'PAID';
```

and the application is allowed to use direct JPA queries, JPQL or the Criteria API is usually **simpler and more portable**:

```java
List<PurchaseOrder> orders = em.createQuery(
        "select o from PurchaseOrder o " +
        "where o.status = :status " +
        "order by o.id",
        PurchaseOrder.class)
    .setParameter("status", "PAID")
    .getResultList();
```

Do not create a procedure just to turn a simple query into more complex code when there is no concrete technical or business benefit.

## 3. Four components that determine whether `REF_CURSOR` works

| Component | Role | What to verify |
|---|---|---|
| **Database** | Provides cursor type and procedure/function syntax | Does it support `SYS_REFCURSOR`/`refcursor`? How long does the cursor live? |
| **JDBC driver** | Translates JDBC calls, registers OUT parameters, and reads results | How does it support `CallableStatement`/`REF_CURSOR`? |
| **JPA provider** | Implements `StoredProcedureQuery` and result mapping | Does it support `ParameterMode.REF_CURSOR` with this DB/driver? |
| **Application** | Manages transactions, parameters, mappings, and cursor lifetime | Does it match the signature? Does it avoid reading cursors after the transaction ends? |

JPA code using `ParameterMode.REF_CURSOR` may compile cleanly and still throw an exception at runtime because the database or provider does not support that specific combination. **Compiling cleanly is not proof of interoperability.**

### Three-layer diagram

```mermaid
flowchart TD
    A["Service / Repository"]
    B["JPA StoredProcedureQuery"]
    C["JPA provider"]
    D["JDBC driver / CallableStatement"]
    E["Stored procedure / function"]
    F["Database cursor"]
    G["Entity or DTO result"]

    A --> B --> C --> D --> E --> F
    F --> D --> C --> G --> A
```

The diagram shows the **logical flow**; it does not assert that every provider internally always uses a single `CallableStatement` or the exact same data-fetching mechanism.

## 4. Essential JPA APIs

Key classes:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.StoredProcedureQuery;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.NamedStoredProcedureQuery;
import jakarta.persistence.StoredProcedureParameter;
import jakarta.persistence.SqlResultSetMapping;
import jakarta.persistence.ConstructorResult;
import jakarta.persistence.ColumnResult;
```

| API | Responsibility |
|---|---|
| `EntityManager.createStoredProcedureQuery(...)` | Create a query calling a procedure by name |
| `EntityManager.createNamedStoredProcedureQuery(...)` | Create a query from a `@NamedStoredProcedureQuery` definition |
| `registerStoredProcedureParameter(...)` | Register parameter, Java type, and `ParameterMode` |
| `setParameter(...)` | Assign values to `IN`/`INOUT` |
| `execute()` | Execute the stored procedure |
| `getResultList()` | Fetch current result set, usually mapped as a `List` |
| `getSingleResult()` | Fetch exactly one result per JPA semantics |
| `hasMoreResults()` | Advance to the next result if any |
| `getUpdateCount()` | Read current update count, if any |
| `getOutputParameterValue(...)` | Read scalar `OUT`/`INOUT` per applicable rules |
| `@SqlResultSetMapping` | Declare mapping from result columns to entities/constructor DTOs |

### 4.1. Parameter modes

`ParameterMode` values:

```java
ParameterMode.IN
ParameterMode.OUT
ParameterMode.INOUT
ParameterMode.REF_CURSOR
```

Distinction:

- `IN`: application passes data into the procedure.
- `OUT`: procedure returns a scalar value or compatible data via an output parameter.
- `INOUT`: accepts an input value and returns an output value.
- `REF_CURSOR`: parameter representing a **cursor/result set**, not a regular `OUT String`.

For `REF_CURSOR`, the common JPA registration convention uses `void.class`:

```java
sp.registerStoredProcedureParameter(
    "p_rows", void.class, ParameterMode.REF_CURSOR);
```

**Do not replace it with `List.class` or `ResultSet.class` just because you expect a `List` or `ResultSet` in Java.** The parameter is registered with mode `REF_CURSOR`; row mapping belongs to the stored procedure query's result configuration.

## 5. Data model used in examples

Suppose the system has a table:

```sql
-- Oracle-style schema illustration.
CREATE TABLE PURCHASE_ORDERS (
    ID          NUMBER(19) PRIMARY KEY,
    ORDER_CODE  VARCHAR2(80) NOT NULL,
    STATUS      VARCHAR2(30) NOT NULL,
    CREATED_AT  TIMESTAMP NOT NULL
);

CREATE UNIQUE INDEX UQ_PURCHASE_ORDERS_CODE
    ON PURCHASE_ORDERS(ORDER_CODE);

CREATE INDEX IDX_PURCHASE_ORDERS_STATUS_ID
    ON PURCHASE_ORDERS(STATUS, ID);
```

Corresponding entity:

```java
package example.order;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.LocalDateTime;

@Entity
@Table(name = "PURCHASE_ORDERS")
public class PurchaseOrder {

    @Id
    @Column(name = "ID")
    private Long id;

    @Column(name = "ORDER_CODE", nullable = false)
    private String orderCode;

    @Column(name = "STATUS", nullable = false)
    private String status;

    @Column(name = "CREATED_AT", nullable = false)
    private LocalDateTime createdAt;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderCode() { return orderCode; }
    public String getStatus() { return status; }
    public LocalDateTime getCreatedAt() { return createdAt; }
}
```

The example focuses solely on reading results. In a complete application, ID generation, order creation/update APIs, validation, optimistic locking, and relationships to `OrderLine` must be designed separately.

Sample records:

| ID | ORDER_CODE | STATUS | CREATED_AT |
|---:|---|---|---|
| 101 | SO-101 | PAID | 2026-10-01 09:00:00 |
| 102 | SO-102 | PENDING | 2026-10-01 10:00:00 |
| 103 | SO-103 | PAID | 2026-10-02 11:00:00 |

We want a procedure taking `p_status = 'PAID'` and returning rows `101` and `103` via a cursor.

## 6. Oracle: creating a stored procedure returning `SYS_REFCURSOR`

Oracle PL/SQL supports `SYS_REFCURSOR` to represent a weakly typed `REF CURSOR`. Example:

```sql
CREATE OR REPLACE PROCEDURE list_orders_by_status(
    p_status IN  VARCHAR2,
    p_rows   OUT SYS_REFCURSOR
)
AS
BEGIN
    OPEN p_rows FOR
        SELECT
            o.ID         AS ID,
            o.ORDER_CODE AS ORDER_CODE,
            o.STATUS     AS STATUS,
            o.CREATED_AT AS CREATED_AT
        FROM PURCHASE_ORDERS o
        WHERE o.STATUS = p_status
        ORDER BY o.ID;
END;
/
```

Explanation:

1. `p_status` is a string `IN` parameter.
2. `p_rows` is an `OUT SYS_REFCURSOR` parameter.
3. `OPEN p_rows FOR SELECT ...` opens the cursor so the caller can read results.
4. The procedure does not need to call `COMMIT` for this read query.
5. Selected columns match the `PurchaseOrder` entity mapping in the example.

The `/` on its own line is PL/SQL block execution syntax in clients like SQL*Plus/SQLcl, not part of the procedure body sent in a JDBC call string.

### 6.1. Why not use `SELECT *`?

In stored procedures combined with ORM mapping, listing columns explicitly helps:

- Control the shape of the cursor output.
- Avoid unexpected columns when the schema evolves.
- Know exact returned aliases for `@SqlResultSetMapping`.
- Avoid depending on physical column order.
- Reduce the risk of accidentally returning sensitive data.

For entity mapping, ensure the cursor returns every column the provider needs to construct a managed entity. Missing the ID or required persistent columns can cause mapping failures or incomplete state.

### 6.2. When there is no data

If no row has `PURCHASE_ORDERS.STATUS = p_status`, the cursor can return **0 rows**. That is **not a stored procedure error**, and in JPA `getResultList()` normally returns an empty `List` when a valid cursor/result set has no rows.

Distinguish:

```text
Procedure succeeds, cursor contains 0 rows
    -> Empty list

Procedure missing / wrong signature / driver error
    -> Exception
```

Never catch all `PersistenceException`s and return `List.of()`, as that disguises database errors as "no orders found."

## 7. Calling Oracle `REF_CURSOR` with `StoredProcedureQuery`

Java example with a JPA provider/Oracle JDBC driver supporting `REF_CURSOR`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;
import java.util.ArrayList;
import java.util.List;

public class OrderProcedureRepository {

    private final EntityManager em;

    public OrderProcedureRepository(EntityManager em) {
        this.em = em;
    }

    public List<PurchaseOrder> findByStatus(String status) {
        StoredProcedureQuery sp =
            em.createStoredProcedureQuery(
                "list_orders_by_status", PurchaseOrder.class);

        sp.registerStoredProcedureParameter(
            "p_status", String.class, ParameterMode.IN);

        sp.registerStoredProcedureParameter(
            "p_rows", void.class, ParameterMode.REF_CURSOR);

        sp.setParameter("p_status", status);

        List<?> raw = sp.getResultList();
        List<PurchaseOrder> result =
            new ArrayList<>(raw.size());

        for (Object item : raw) {
            result.add((PurchaseOrder) item);
        }

        return result;
    }
}
```

In this example:

- `createStoredProcedureQuery("list_orders_by_status", PurchaseOrder.class)` specifies the procedure and how result rows map to the entity.
- `p_status` is registered as `IN`.
- `p_rows` is registered as `REF_CURSOR`.
- `getResultList()` is the JPA-level way to retrieve results when the provider supports `REF_CURSOR` queries.
- `StoredProcedureQuery` is not a generic `TypedQuery<PurchaseOrder>`; the API returns `List<?>`, so the example converts elements to the desired entity type.

**Important:** calling `getResultList()` can trigger execution of the procedure if it has not executed yet. You do not have to call both `execute()` and `getResultList()` blindly if that causes **two procedure executions**; on the same query object, `execute()` followed by fetching results is a valid sequence when multiple result sets need control. Always read API/provider docs to understand execution steps.

### 7.1. Calling `execute()` explicitly

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "list_orders_by_status", PurchaseOrder.class);

sp.registerStoredProcedureParameter(
    "p_status", String.class, ParameterMode.IN);
sp.registerStoredProcedureParameter(
    "p_rows", void.class, ParameterMode.REF_CURSOR);
sp.setParameter("p_status", "PAID");

sp.execute();
List<?> rows = sp.getResultList();
```

`execute()` returns a boolean indicating the type of the **first result**; it is not a check of "whether the procedure ran successfully" as `true = success`, `false = failure`. When a procedure has only scalar outputs or update counts, the boolean can be `false` even when execution succeeded.

### 7.2. Why pass `void.class`?

In JPA, a `REF_CURSOR` parameter uses `ParameterMode.REF_CURSOR`. The `void.class` type indicates this is not a scalar Java parameter like `Integer`, `String`, or `Long`. Entity/DTO mapping is specified for the **returned rows**, not by declaring `p_rows` as `List.class`.

### 7.3. Are parameter names mandatory?

Not necessarily. JPA supports registering **by name** or **by position**, though name-binding support and resolution can depend on the provider, driver, and procedure metadata.

Positional registration example:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "list_orders_by_status", PurchaseOrder.class);

sp.registerStoredProcedureParameter(
    1, String.class, ParameterMode.IN);
sp.registerStoredProcedureParameter(
    2, void.class, ParameterMode.REF_CURSOR);

sp.setParameter(1, "PAID");
List<?> rows = sp.getResultList();
```

**JPA procedure parameter positions start at 1.** Do not arbitrarily mix named and positional registration in the same query. If a provider has incomplete named-binding support for a database procedure, positional registration should be tested and verified.

## 8. Creating definitions with `@NamedStoredProcedureQuery`

When the same procedure is used by multiple services, the annotation puts configuration on entity metadata instead of repeating registration in each repository.

```java
import jakarta.persistence.Entity;
import jakarta.persistence.NamedStoredProcedureQuery;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureParameter;
import jakarta.persistence.Table;

@Entity
@Table(name = "PURCHASE_ORDERS")
@NamedStoredProcedureQuery(
    name = "PurchaseOrder.findByStatus",
    procedureName = "list_orders_by_status",
    resultClasses = PurchaseOrder.class,
    parameters = {
        @StoredProcedureParameter(
            name = "p_status",
            mode = ParameterMode.IN,
            type = String.class
        ),
        @StoredProcedureParameter(
            name = "p_rows",
            mode = ParameterMode.REF_CURSOR,
            type = void.class
        )
    }
)
public class PurchaseOrder {
    // @Id and mapped fields as declared.
}
```

The snippet above abbreviates the entity body to focus on metadata. When applying it for real, keep **one complete entity definition** with `@Id` and mapped fields rather than creating a second same-named `PurchaseOrder` class.

Invocation:

```java
StoredProcedureQuery sp =
    em.createNamedStoredProcedureQuery(
        "PurchaseOrder.findByStatus");

sp.setParameter("p_status", "PAID");

List<?> rows = sp.getResultList();
```

### 8.1. `name` and `procedureName` do not share the same meaning

| Attribute | Meaning |
|---|---|
| `name` | Identifying name of the named stored procedure query in JPA |
| `procedureName` | Actual procedure name in the database, which may need schema/package qualification |
| `parameters` | Parameter signature used by JPA |
| `resultClasses` | Entity class(es) used to map result sets via the appropriate mechanism |
| `resultSetMappings` | Names of defined result-set mappings |

For instance, the JPA name `PurchaseOrder.findByStatus` does not have to exist in the database. The database receives `list_orders_by_status`.

### 8.2. Calling procedures inside a schema or package

Depending on the database:

```text
SALES.list_orders_by_status
SALES.PKG_ORDERS.list_orders_by_status
```

Schema/package names may need to be placed in `procedureName` or configured per provider/driver schema rules. Do not blindly port an Oracle package name into PostgreSQL syntax; the two DBMSs have different schema/procedure models.

## 9. Mapping cursor results to managed entities

When passing `PurchaseOrder.class`:

```java
em.createStoredProcedureQuery(
    "list_orders_by_status", PurchaseOrder.class);
```

the provider attempts to map cursor rows into `PurchaseOrder` entities based on ORM metadata. Pay attention to:

1. **ID must be present**: the entity needs its primary key to establish identity.
2. **Column names/aliases** must match the mapping used by the provider.
3. **JDBC types** (`NUMBER`, `VARCHAR2`, `TIMESTAMP`, ...) must convert to the mapped Java types.
4. Entities already present in the persistence context may be returned as the **same managed instance** per the identity map.
5. Returned data must be sufficient to build a valid entity; do not arbitrarily select only two columns of a ten-column entity and treat it as a fully loaded entity.

### 9.1. Do not use a partial SELECT and map to a full entity

Problematic example:

```sql
OPEN p_rows FOR
    SELECT ID, ORDER_CODE
    FROM PURCHASE_ORDERS
    WHERE STATUS = p_status;
```

while `PurchaseOrder` also maps `STATUS` and `CREATED_AT`. The provider may report missing columns or behave non-portably.

If you only need ID and order code, use **DTO mapping** rather than forcing a partial row into a managed entity.

### 9.2. Entities already managed before calling the procedure

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 101L);

List<?> rows = callStoredProcedure();
```

If the cursor contains row ID 101 and the provider maps it to an entity in the same persistence context, JPA identity semantics affect the returned object. Do not assume database rows from the cursor automatically **overwrite** every field of a previously managed entity. Understand `refresh`, `clear`, or using a fresh context if business rules require reading the latest state.

Mapping procedure results does not turn off JPA's rules for transactions, dirty checking, versioning, or the first-level cache.

## 10. Mapping `REF_CURSOR` to a DTO using `@SqlResultSetMapping`

The application does not always want managed entities. Read-only reports often only need:

```text
ID, ORDER_CODE, STATUS
```

Define a DTO:

```java
package example.order;

public record OrderSummary(
    Long id,
    String orderCode,
    String status
) {}
```

And a result set mapping on a managed class:

```java
import jakarta.persistence.ColumnResult;
import jakarta.persistence.ConstructorResult;
import jakarta.persistence.Entity;
import jakarta.persistence.SqlResultSetMapping;

@Entity
@SqlResultSetMapping(
    name = "OrderSummaryMapping",
    classes = @ConstructorResult(
        targetClass = OrderSummary.class,
        columns = {
            @ColumnResult(name = "ID", type = Long.class),
            @ColumnResult(
                name = "ORDER_CODE", type = String.class),
            @ColumnResult(
                name = "STATUS", type = String.class)
        }
    )
)
public class PurchaseOrder {
    // Full entity, including @Id and mapped fields.
}
```

Invocation:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "list_orders_by_status",
        "OrderSummaryMapping");

sp.registerStoredProcedureParameter(
    "p_status", String.class, ParameterMode.IN);
sp.registerStoredProcedureParameter(
    "p_rows", void.class, ParameterMode.REF_CURSOR);

sp.setParameter("p_status", "PAID");

List<?> raw = sp.getResultList();
List<OrderSummary> summaries = new ArrayList<>();

for (Object item : raw) {
    summaries.add((OrderSummary) item);
}
```

**Notes:**

- `OrderSummary` is a Java DTO, not a managed entity.
- `@ConstructorResult` requires a constructor matching the **order and types** of `@ColumnResult`.
- The cursor must return aliases `ID`, `ORDER_CODE`, `STATUS` matching the mapping; verify how the driver supplies column label names/casing.
- Oracle `NUMBER` may be represented differently by the driver depending on mapping; specifying `type = Long.class` expresses conversion intent but should still be tested on the real driver/provider.
- Do not assume every provider supports every combination of `REF_CURSOR` and constructor projection identically; where limitations exist, manual JDBC mapping can be used.

### 10.1. Combining named queries and DTO mapping

```java
@NamedStoredProcedureQuery(
    name = "PurchaseOrder.summariesByStatus",
    procedureName = "list_orders_by_status",
    resultSetMappings = "OrderSummaryMapping",
    parameters = {
        @StoredProcedureParameter(
            name = "p_status",
            type = String.class,
            mode = ParameterMode.IN
        ),
        @StoredProcedureParameter(
            name = "p_rows",
            type = void.class,
            mode = ParameterMode.REF_CURSOR
        )
    }
)
```

With this approach, the service simply calls `createNamedStoredProcedureQuery` and sets inputs. Metadata can live on the same entity as `@SqlResultSetMapping` to avoid duplicate Java code, while still tracking database procedure signature changes.

## 11. `getResultList()` is not the only API to retrieve data

A stored procedure can produce:

- One result set from a `REF_CURSOR`.
- Multiple result sets from multiple `REF_CURSOR`s or statements.
- Update counts.
- Scalar `OUT` parameters such as total row count or processing status.

`StoredProcedureQuery` provides these APIs:

```java
boolean firstIsResultSet = sp.execute();
List<?> current = sp.getResultList();
boolean nextIsResultSet = sp.hasMoreResults();
int count = sp.getUpdateCount();
Object value = sp.getOutputParameterValue("p_total");
```

The lines above only **illustrate API names**, not a call sequence permitted unconditionally in all cases. You must respect the **currently active result type** and read all necessary results before retrieving scalar `OUT` parameters per portable rules.

### 11.1. `getSingleResult()` with a cursor

If a procedure genuinely returns **exactly one** row, JPA offers `getSingleResult()` with single-result semantics. However, a reporting cursor typically has **0..N rows**, so `getResultList()` is more appropriate.

| Rows in result set | `getResultList()` | `getSingleResult()` |
|---|---|---|
| 0 | Empty `List` | `NoResultException` |
| 1 | 1-element `List` | Returns one result |
| More than 1 | Multi-element `List` | `NonUniqueResultException` |

The outcomes above assume the provider has turned the cursor into a valid JPA result set. If the cursor/procedure itself is unsupported, the API may throw a technical exception before reaching 0/1/N logic.

## 12. Procedures with multiple `REF_CURSOR` parameters

A procedure may return two lists: paid orders and pending orders.

Oracle example:

```sql
CREATE OR REPLACE PROCEDURE list_order_groups(
    p_paid_rows    OUT SYS_REFCURSOR,
    p_pending_rows OUT SYS_REFCURSOR
)
AS
BEGIN
    OPEN p_paid_rows FOR
        SELECT ID, ORDER_CODE, STATUS, CREATED_AT
        FROM PURCHASE_ORDERS
        WHERE STATUS = 'PAID'
        ORDER BY ID;

    OPEN p_pending_rows FOR
        SELECT ID, ORDER_CODE, STATUS, CREATED_AT
        FROM PURCHASE_ORDERS
        WHERE STATUS = 'PENDING'
        ORDER BY ID;
END;
/
```

Register in order:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "list_order_groups", PurchaseOrder.class);

sp.registerStoredProcedureParameter(
    "p_paid_rows", void.class, ParameterMode.REF_CURSOR);
sp.registerStoredProcedureParameter(
    "p_pending_rows", void.class, ParameterMode.REF_CURSOR);

sp.execute();

List<?> first = sp.getResultList();
boolean hasAnotherResultSet = sp.hasMoreResults();
List<?> second = hasAnotherResultSet
    ? sp.getResultList()
    : List.of();
```

This example shows **sequential result handling** on a provider receiving multiple `REF_CURSOR`s per JPA. Only substitute `List.of()` for "no second result set" when that is an intentional design outcome; for procedures whose contract mandates two cursors, a missing cursor is a compatibility failure to investigate rather than quietly returning an empty list.

### 12.1. Registration order matters

In the JPA stored procedure model, **result sets from `REF_CURSOR` parameters are returned in the order the `REF_CURSOR` parameters were registered**. Thus, if the caller expects:

```text
1. paid orders
2. pending orders
```

registration must align with that contract. Whenever the procedure signature or parameter order changes, update both code and integration tests rather than relying on matching element types to guess which list is which.

### 12.2. When two cursors have different shapes

For instance, the first cursor returns `PurchaseOrder`, while the second returns statistics:

```text
Cursor 1: ID, ORDER_CODE, STATUS, CREATED_AT
Cursor 2: STATUS, TOTAL_COUNT
```

You cannot apply the same `PurchaseOrder.class` mapping to both if their result shapes are incompatible. Declare appropriate result-set mappings if the JPA provider supports per-result mapping, or use JDBC when complex ordering/mapping control is required.

Another design option is splitting into two independent procedures or returning scalar `OUT` for the count and `REF_CURSOR` for the list. Which option fits depends on DB contracts and transaction consistency needs.

## 13. Handling result sets, update counts, and scalar OUT together

A procedure can execute DML and then return cursors and a row total. In that case, do not assume every result is a `List`.

A common result-processing loop:

```java
boolean isResultSet = sp.execute();

while (true) {
    if (isResultSet) {
        List<?> rows = sp.getResultList();
        // Process current result set.
    } else {
        int updateCount = sp.getUpdateCount();
        if (updateCount == -1) {
            break; // No more result sets/update counts.
        }
        // Record updateCount if needed by business logic.
    }

    isResultSet = sp.hasMoreResults();
}

// After reading all required results/update counts:
Object output = sp.getOutputParameterValue("p_total");
```

**Condition:** `sp` must be created and registered with the right parameters/mappings for the real procedure. For stored procedures returning `REF_CURSOR`, the order and format in which the provider exposes cursor results should be tested; the example above illustrates the general JPA result protocol.

### 13.1. `execute() == false` is not an error

If the first result is an update count or there are only OUT parameters, `execute()` can return `false`. Do not write:

```java
if (!sp.execute()) {
    throw new IllegalStateException("Procedure failed");
}
```

to check whether the procedure succeeded. Execution failures are normally signaled by exceptions from the provider. The boolean reflects **the first result kind**, not a business success code.

### 13.2. When to read scalar `OUT`?

In JPA stored procedures, for portability, consume all result sets and update counts before reading output parameter values unless the contract/provider specifies otherwise. Scalar `OUT` is not the default way to retrieve a `REF_CURSOR` list at the JPA layer.

With `REF_CURSOR`, standard access in `StoredProcedureQuery` uses result APIs such as `getResultList()`; do not assume you can cast `getOutputParameterValue("p_rows")` to `java.sql.ResultSet` as in raw JDBC.

## 14. Calling `REF_CURSOR` via JDBC when JPA support is insufficient

JPA is very convenient when entity mapping and persistence-context integration are needed. However, when a procedure:

- Has a specialized cursor signature.
- Uses a function return value instead of an OUT parameter unsupported by the provider.
- Returns complex combinations of results.
- Needs driver-level control over fetching/cursor behavior.
- Cannot map result sets reliably into entities/DTOs through the provider.

then **JDBC `CallableStatement`** is a practical option.

With modern Oracle JDBC, the idea is:

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Types;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public List<OrderSummary> findByStatusJdbc(
        DataSource dataSource, String status)
        throws java.sql.SQLException {

    List<OrderSummary> rows = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         CallableStatement stmt = connection.prepareCall(
             "{ call list_orders_by_status(?, ?) }")) {

        stmt.setString(1, status);
        stmt.registerOutParameter(2, Types.REF_CURSOR);
        stmt.execute();

        try (ResultSet rs = (ResultSet) stmt.getObject(2)) {
            while (rs.next()) {
                rows.add(new OrderSummary(
                    rs.getLong("ID"),
                    rs.getString("ORDER_CODE"),
                    rs.getString("STATUS")
                ));
            }
        }
    }

    return rows;
}
```

With some **older Oracle JDBC drivers**, you may encounter driver-specific cursor APIs/types such as `oracle.jdbc.OracleTypes.CURSOR` instead of `Types.REF_CURSOR`. That is a **driver-specific** detail and should not be generalized across all JDBC drivers.

### 14.1. Distinguishing JDBC `ResultSet` from JPA result lists

| JDBC | JPA |
|---|---|
| `CallableStatement` registers `OUT` cursor | `StoredProcedureQuery` registers `ParameterMode.REF_CURSOR` |
| Can call `getObject(index)` to obtain `ResultSet` per driver | Uses `getResultList()`/multiple-result APIs |
| Manually maps each row to a DTO | Can use entity/result-set mappings |
| Manually manages JDBC resources or relies on transaction manager | Provider manages most persistence resources |
| Direct control over JDBC fetch settings per driver | JPA API does not guarantee universal cursor streaming |
| Does not create managed entities in persistence context | Entity mapping can return managed entities |

Never pass a JDBC `Connection`/`ResultSet` outside the scope of its transaction/connection and use it after the connection closes.

### 14.2. Should you call `em.unwrap(Connection.class)`?

Do not assume `EntityManager.unwrap(Connection.class)` is portable. `unwrap` only succeeds when the provider supports unwrapping to the requested type. In Spring, use framework-managed connection/transaction infrastructure; Hibernate also provides provider-specific APIs for executing JDBC work.

If using JDBC within the same JPA workflow:

- Ensure the **same transaction** is shared when atomicity is needed.
- Do not manually `commit()` a connection managed by a container/transaction manager.
- If JDBC modifies data alongside JPA managed entities, handle flushing and stale persistence context state properly.

## 15. PostgreSQL: where does `refcursor` differ from Oracle `SYS_REFCURSOR`?

PostgreSQL has the `refcursor` type. A function can open a cursor and return a **cursor name/handle** valid within the appropriate transaction/session scope. This does not mean every JPA provider can call that function using `StoredProcedureQuery` identically to an Oracle procedure with an `OUT SYS_REFCURSOR`.

### 15.1. Example PostgreSQL function returning `refcursor`

```sql
CREATE OR REPLACE FUNCTION list_orders_cursor(
    p_status text
)
RETURNS refcursor
LANGUAGE plpgsql
AS $$
DECLARE
    c refcursor;
BEGIN
    OPEN c FOR
        SELECT id, order_code, status
        FROM purchase_orders
        WHERE status = p_status
        ORDER BY id;

    RETURN c;
END;
$$;
```

In SQL, calling it inside the same transaction looks like:

```sql
BEGIN;

SELECT list_orders_cursor('PAID');
-- Result is a cursor name, e.g., "<unnamed portal 1>".

-- FETCH requires the exact cursor name alive in the transaction.
-- Example if the function assigns a fixed name "orders_cursor":
-- FETCH ALL FROM orders_cursor;

COMMIT;
```

This illustrates the difference between **receiving a cursor name** and **receiving the rows of the cursor**. Never hard-code a database-generated portal name; when operating manually, read the exact name from the function result or assign a cursor name deliberately.

### 15.2. PostgreSQL JDBC function example

A common pattern with PostgreSQL JDBC accesses a function returning `refcursor` through `CallableStatement`. **`Types.OTHER`** is commonly used when registering a `refcursor` return value with PgJDBC versions documented this way:

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Types;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public List<OrderSummary> findPostgresCursor(
        DataSource dataSource, String status)
        throws java.sql.SQLException {

    List<OrderSummary> result = new ArrayList<>();

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try (CallableStatement stmt =
                 connection.prepareCall(
                     "{ ? = call list_orders_cursor(?) }")) {

            stmt.registerOutParameter(1, Types.OTHER);
            stmt.setString(2, status);
            stmt.execute();

            try (ResultSet rs = (ResultSet) stmt.getObject(1)) {
                while (rs.next()) {
                    result.add(new OrderSummary(
                        rs.getLong("id"),
                        rs.getString("order_code"),
                        rs.getString("status")
                    ));
                }
            }
        }

        connection.commit();
    }

    return result;
}
```

This is a **PostgreSQL-specific example for a function returning `refcursor` with PgJDBC supporting that call style**, not a portable JPA recipe. JDBC escape syntax and `escapeSyntaxCallMode` can affect how the driver calls functions or procedures; check the driver version/configuration when deploying.

### 15.3. Why does `autoCommit=false` matter in PostgreSQL?

A PostgreSQL cursor normally has a lifetime bound to its transaction. If the transaction ends before the caller reads the cursor, the cursor may no longer exist. Therefore:

```text
Open transaction
    |
    v
Call function opening refcursor
    |
    v
Read ResultSet / FETCH while transaction is open
    |
    v
Close cursor / statement
    |
    v
COMMIT or ROLLBACK
```

Do not open a cursor on one connection and try to FETCH from another connection. With a connection pool, two separate connection acquisitions must never be assumed to share the same database session.

### 15.4. Do not assume PostgreSQL `REF_CURSOR` equals efficient streaming

Some PgJDBC implementations returning `refcursor` as a `ResultSet` may **fetch all rows to the client** rather than fetching in batches of `fetchSize` as a developer expects. If the goal is low RAM usage while reading millions of rows, verify the actual driver/provider behavior. In PostgreSQL, a regular `SELECT` with a JDBC cursor/`fetchSize` inside a transaction can fit pure streaming needs better than a function returning `refcursor`.

### 15.5. PostgreSQL functions and procedures are not the same

In PostgreSQL:

- A function can be called via `SELECT function(...)` and return a scalar/`refcursor`/set.
- A procedure is called via `CALL procedure(...)`, with its own parameter and transaction rules.

Do not blindly copy:

```java
em.createStoredProcedureQuery("list_orders_by_status")
```

from Oracle to PostgreSQL assuming a `RETURNS refcursor` function has the same signature, result-set retrieval, and mapping. JPA/provider support for PostgreSQL functions/procedures must be **verified with integration tests**.

## 16. Other DBMSs may return result sets differently

Not every stored procedure returning data uses an OUT `REF_CURSOR`.

For instance, some DBMSs/drivers return result sets directly from `SELECT` statements executed inside a stored procedure, and JDBC accesses them via:

```java
statement.execute();
statement.getResultSet();
statement.getMoreResults();
```

In those cases, registering a `ParameterMode.REF_CURSOR` parameter when the procedure has no such parameter is a **signature mismatch**.

**Separate two questions:**

1. Does the procedure return a result set?
2. Is that result set returned **through a `REF_CURSOR` parameter** or through the driver's standard result-set mechanism?

JPA `StoredProcedureQuery` supports processing result sets and update counts, whereas `ParameterMode.REF_CURSOR` is only appropriate when the procedure/database signature uses a corresponding cursor parameter.

## 17. Transactions and cursor lifetime

`REF_CURSOR` is closely tied to the **database session, connection, and transaction**, though exact rules vary by DBMS.

General principles:

- Opening and reading a cursor should stay inside **one clearly managed unit of work**.
- In DBMSs like PostgreSQL, cursors normally close when the transaction ends.
- A JPA provider may consume the cursor while building a `List`; the resulting `List` is then Java data and does not necessarily hold the database cursor open.
- Never design an API returning a cursor handle or JDBC `ResultSet` over HTTP hoping to use it after the request ends.
- For procedures with DML, manage transaction commit/rollback per application rules.

### 17.1. Service-layer transaction example

In a Spring application:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderReportService {
    private final OrderProcedureRepository repository;

    public OrderReportService(
            OrderProcedureRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<OrderSummary> report(String status) {
        return repository.findSummariesByStatus(status);
    }
}
```

`findSummariesByStatus` is an application-defined repository method following the `@SqlResultSetMapping` pattern above. `@Transactional(readOnly = true)` helps describe a read-oriented transaction in Spring, though it must not be treated as an absolute barrier preventing a procedure from writing to the database. Any procedure performing DML must be classified as a write operation with an appropriate transaction policy.

### 17.2. Jakarta EE / JTA

With container-managed transactions, call the procedure inside a method with an appropriate JTA transaction:

```java
@Stateless
public class OrderReportBean {
    @PersistenceContext
    private EntityManager em;

    public List<?> report(String status) {
        StoredProcedureQuery sp =
            em.createStoredProcedureQuery(
                "list_orders_by_status", PurchaseOrder.class);
        // Register REF_CURSOR + IN, set parameter, getResultList.
        return sp.getResultList();
    }
}
```

This snippet only outlines transaction/container placement; in a real implementation, register parameters and call `setParameter` before `getResultList()` as in the complete example. With EJB container-managed transactions, the method normally runs in a default `REQUIRED` transaction when invoked properly through the container.

### 17.3. Why avoid arbitrary `commit` inside stored procedures?

If the application has an enclosing transaction covering multiple operations (e.g., writing an audit log and calling a procedure), a `COMMIT` inside the procedure can break atomicity assumptions or be forbidden by the database in that call context. Stored procedure design must agree on **who owns the transaction boundary**.

Typical practice: let the application service/transaction manager control commit/rollback when calling procedures, unless a specialized contract has been explicitly designed for that database.

## 18. A cursor returning 1 million rows: does it actually save memory?

A misconception:

> "Using `REF_CURSOR` ensures Java definitely only holds one row at a time."

False.

```java
List<?> rows = sp.getResultList();
```

This API returns a **`List`**. The provider may read and materialize all rows in memory, even instantiating managed entity objects for every row. With millions of orders, that can cause:

- Heap pressure or `OutOfMemoryError`.
- The persistence context holding huge numbers of managed instances.
- Prolonged JDBC result processing.
- Large network transfers.
- Transactions/connections held open for too long.
- Request latency exceeding limits.

Even a JDBC `ResultSet` does not promise fetching one row at a time from the DB; the driver may prefetch or materialize data depending on cursor type and settings.

### 18.1. Recommendation: paginate directly in the procedure

An Oracle procedure can accept `p_limit` and `p_after_id`:

```sql
CREATE OR REPLACE PROCEDURE list_orders_page(
    p_status   IN  VARCHAR2,
    p_after_id IN  NUMBER,
    p_limit    IN  NUMBER,
    p_rows     OUT SYS_REFCURSOR
)
AS
BEGIN
    OPEN p_rows FOR
        SELECT
            ID, ORDER_CODE, STATUS, CREATED_AT
        FROM PURCHASE_ORDERS
        WHERE STATUS = p_status
          AND ID > p_after_id
        ORDER BY ID
        FETCH FIRST p_limit ROWS ONLY;
END;
/
```

This is a keyset pagination pattern for Oracle versions supporting the row-limiting clause in static PL/SQL SQL. In some versions/configurations, `FETCH FIRST p_limit ROWS ONLY` has syntax/bind restrictions and may need alternatives like `ROWNUM`/subqueries; verify against your Oracle version.

In Java:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "list_orders_page", PurchaseOrder.class);

sp.registerStoredProcedureParameter(
    "p_status", String.class, ParameterMode.IN);
sp.registerStoredProcedureParameter(
    "p_after_id", Long.class, ParameterMode.IN);
sp.registerStoredProcedureParameter(
    "p_limit", Integer.class, ParameterMode.IN);
sp.registerStoredProcedureParameter(
    "p_rows", void.class, ParameterMode.REF_CURSOR);

sp.setParameter("p_status", "PAID");
sp.setParameter("p_after_id", 100L);
sp.setParameter("p_limit", 100);

List<?> page = sp.getResultList();
```

**Validate inputs** before calling the procedure:

- `p_limit` must be within a sensible range (e.g., 1..500).
- `p_after_id` must be non-negative per the ID model.
- Ordering must be deterministic (`ORDER BY ID`).
- If filters change during pagination, rows may appear or disappear; handle per application consistency requirements.

### 18.2. Keyset vs offset

| Pagination style | How it works | Trade-off |
|---|---|---|
| Offset | Skip N rows, take M rows | Simple to use; deep offsets can be expensive |
| Keyset/cursor-based page | Fetch rows after a key/sort tuple | Usually more efficient for sequential traversal; requires a cursor key matching sort order |
| No pagination | Return everything from procedure | Acceptable for small sets, high risk as data grows |

The term "keyset cursor" in application pagination is not the same as a **database `REF_CURSOR`**. Keyset pagination relies on `WHERE` predicates and sort keys; `REF_CURSOR` is a database cursor handle.

### 18.3. JDBC streaming must be verified

`stmt.setFetchSize(100)` or `rs.setFetchSize(100)` is only a **JDBC hint** whose effect depends on driver and cursor type. Never treat `fetchSize` as proof that the server keeps at most 100 rows or that the client always uses constant memory.

## 19. Data types and column names must be compatible

A stored procedure is a contract between the database and the application. Beyond the procedure name, agree on the **shape of each cursor**.

Oracle example:

| Oracle column/type | Common Java type | Points to watch |
|---|---|---|
| `NUMBER(19)` | `Long` | Driver may use `BigDecimal` in raw JDBC; check conversion |
| `VARCHAR2` | `String` | Encoding, nullability, length |
| `TIMESTAMP` | `LocalDateTime` | Carries no timezone itself; mapping depends on JDBC/provider |
| `DATE` | `LocalDate`/`LocalDateTime` per mapping | Oracle `DATE` includes a time component; check semantics |
| `CHAR(1)` | `String` or converter | Do not assume every Y/N char is a standard boolean |
| `CLOB` | `String`/`Clob` per mapping | LOBs carry resource and read costs |

### 19.1. Does column order matter?

With `@ColumnResult`/constructor mapping, **order in the annotation** determines constructor arguments. Name/alias tells which column to read, while the position of `@ColumnResult` entries in the mapping declaration corresponds to constructor parameters.

```java
public record OrderSummary(Long id, String code, String status) {}
```

Mapping:

```java
@ConstructorResult(
    targetClass = OrderSummary.class,
    columns = {
        @ColumnResult(name = "ID", type = Long.class),
        @ColumnResult(name = "ORDER_CODE", type = String.class),
        @ColumnResult(name = "STATUS", type = String.class)
    }
)
```

Swapping `ORDER_CODE` and `STATUS` in the mapping can populate the DTO with swapped semantics even though both are `String`. The compiler may not catch this. This is why integration tests against actual results are necessary.

### 19.2. Nullability and primitive types

If a cursor returns `NULL` for a field, a DTO constructor taking primitive `long`/`int` can fail depending on mapping. Use nullable wrappers when data allows NULL:

```java
public record OrderStatistics(
    String status,
    Long totalCount
) {}
```

If `totalCount` comes from SQL `COUNT`, it may be `0` rather than null; do not confuse "no rows" with "null aggregate."

## 20. Named vs positional parameters: compatibility traps

Both styles:

```java
sp.registerStoredProcedureParameter(
    "p_status", String.class, ParameterMode.IN);
sp.setParameter("p_status", "PAID");
```

and:

```java
sp.registerStoredProcedureParameter(
    1, String.class, ParameterMode.IN);
sp.setParameter(1, "PAID");
```

have their place in JPA. However, for procedures with multiple OUT cursors, drivers can be sensitive to **parameter position** and parameter names stored under database identifier case/schema rules.

Principles:

1. Register all required parameters before executing.
2. Use the exact `IN`, `OUT`, `INOUT`, and `REF_CURSOR` modes.
3. If declaring positionally, maintain exact database signature order.
4. Never pass a Java input value for `REF_CURSOR`.
5. If named registration fails, verify driver/provider support before switching to positional.
6. When the schema changes a procedure signature, update both application code and tests.

### 20.1. Procedure overloading

Oracle and some databases support overloading inside packages or multiple similar signatures. If two procedures share a name with different parameter counts/types, how the JPA provider/JDBC resolves the overload must be verified. When possible, avoid ambiguous overloads or call with schema/package-qualified names and exact signatures.

## 21. Security: a procedure is not automatically safe just by living in the DB

Stored procedures can act as an authorization boundary, but only when properly designed.

### 21.1. Pass inputs via bound parameters

Right:

```java
sp.setParameter("p_status", status);
```

Never concatenate request input into procedure names or arbitrary dynamic SQL:

```java
String sql = "SELECT ... WHERE STATUS = '" + userInput + "'";
```

If a stored procedure uses dynamic SQL internally, it must also use bind variables/validation per database rules, never building SQL strings via unsafe concatenation.

### 21.2. Tenant scope and access rights

A stored procedure does not automatically apply **JPA filters** such as tenant filters, soft-delete conditions, or Hibernate-specific filters to its internal SQL. If requirements dictate returning only the current tenant's orders, the procedure must include the corresponding predicate or the database must enforce appropriate row-level security.

Example signature:

```sql
PROCEDURE list_orders_for_tenant(
    p_tenant_id IN NUMBER,
    p_status    IN VARCHAR2,
    p_rows      OUT SYS_REFCURSOR
);
```

Never blindly trust a `p_tenant_id` sent by a client. The application must determine tenant identity from the authenticated context, and database roles/grants/RLS must be reviewed separately per security policy.

### 21.3. Execution rights and table read rights

Databases may distinguish:

- `EXECUTE` privilege on the procedure.
- `SELECT` privilege on tables.
- Owner/invoker/definer security semantics.

Do not assume a procedure accessing tables under a definer context is automatically safe for every input. Audit internal SQL statements, parameter privileges, tenant boundaries, and schema object resolution.

### 21.4. Do not log sensitive data

When debugging `REF_CURSOR`, you can log:

```text
procedure=list_orders_by_status, durationMs=42, rowCount=100
```

but never log full result rows containing personal, payment, or internal data by default. Logging must be restricted per operational policy.

## 22. Concurrency and consistency levels

A cursor opened inside a transaction does not guarantee identical snapshot behavior across every DB and transaction isolation level.

Example:

```text
T1: Call procedure opening cursor for orders with STATUS='PAID'
T2: Update one order to 'REFUNDED' and COMMIT
T1: Continue reading the cursor
```

Which rows T1 observes depends on the database engine, isolation level, and how the cursor is materialized/fetched. Do not write business logic relying on the assumption that "`REF_CURSOR` always holds a snapshot at `OPEN` time" across all DBs.

If high consistency is needed for reporting:

- Verify database transaction isolation and semantics.
- Understand snapshot/read consistency offered by the engine.
- Set time limits for long transactions.
- Use checkpoints/dedicated reporting models if immutable data is required.
- For multi-cursor reports, verify whether both result sets are computed under a consistent transaction/snapshot.

### 22.1. Optimistic locking

Reading entities via `REF_CURSOR` does not replace `@Version`. If an entity is later updated in another transaction, the application still needs appropriate concurrency control.

### 22.2. Bulk DML in procedures and the persistence context

If a procedure executes:

```sql
UPDATE PURCHASE_ORDERS
SET STATUS = 'ARCHIVED'
WHERE STATUS = 'PAID';
```

the JPA provider does not necessarily know that managed `PurchaseOrder` instances were changed in the database. This is the same issue as native SQL/bulk JPQL: the persistence context can become stale.

An intentional approach:

```java
em.flush();   // If pending changes need synchronizing.
callProcedureThatUpdatesOrders();
em.clear();   // Detach entities at risk of being stale.
```

`clear()` detaches **all** managed entities, does not commit, and does not clear every second-level cache. Use it only when understanding its impact; for large DML operations, running in a dedicated transaction/context can be easier to manage.

## 23. Common errors when working with `REF_CURSOR`

| Symptom | Common cause | Resolution |
|---|---|---|
| Procedure does not exist | Wrong name/schema/package or missing privilege | Verify database object and grants |
| Wrong number/types of arguments | Missing/extra parameters, wrong mode/type/order | Cross-check exact signature |
| `REF_CURSOR` unsupported | Database/driver/provider combo lacks support | Check version; use JDBC if needed |
| Cursor no longer exists | Transaction ended or different connection | Read inside same transaction/connection |
| `getResultList()` cannot read | Provider doesn't expose cursor as expected, missing mapping | Check support matrix and result handling |
| `ClassCastException` casting row | Result shape/mapper didn't produce expected entity/DTO | Use appropriate `resultClasses`/`resultSetMappings` |
| Missing column/identifier | Cursor SELECT omitted ID or required entity columns | Return full entity columns or use DTO |
| Wrong column alias | `@ColumnResult` doesn't match result column name | Align aliases/mapping and casing |
| Entity has stale data | Identity map or procedure DML bypassed context | Refresh/clear/fresh context as required |
| Scalar OUT unreadable | Result sets/update counts not yet consumed | Read results first per JPA rules |
| `execute() == false` treated as error | Confused result-kind boolean with success/failure | Handle result kinds and exceptions properly |
| PostgreSQL cursor fails under autocommit | Cursor closes after transaction | Disable autocommit and keep transaction open until read completes |
| PG function called like Oracle procedure | Signature/driver invocation differences | Use DB-appropriate API/call |
| Memory spikes | `getResultList()` materializes huge entity counts | Paginate in procedure, use DTOs, bound rows |
| Slow query | Missing indexes, heavy sorts/joins, too many rows | Inspect execution plan, tune SQL/indexes |
| Wrong tenant data | Procedure bypassed JPA filters | Enforce tenant predicates/RLS explicitly |
| Resource leak | Unclosed JDBC `ResultSet`/`CallableStatement` | Use try-with-resources or manage provider lifecycle |
| Works in dev, fails in prod | Driver/DB/JPA provider versions differ | Run integration tests on real deployment matrix |

### 23.1. Missing `ParameterMode.REF_CURSOR` in dependencies

If the compiler does not recognize `REF_CURSOR`, the application may be using a JPA API version that is too old or the wrong dependency. JPA 2.1 introduced `StoredProcedureQuery`/`REF_CURSOR`; in modern Jakarta Persistence, the package is `jakarta.persistence`.

Do not work around it by defining a custom `REF_CURSOR` enum. Check versions and the dependency graph.

### 23.2. Mismatched namespace

If code imports:

```java
import javax.persistence.StoredProcedureQuery;
```

while the project uses Jakarta Persistence:

```java
import jakarta.persistence.StoredProcedureQuery;
```

compile/classpath errors or provider incompatibilities can occur. Align Jakarta API, ORM provider, and dependency versions.

### 23.3. Zero result rows even though the procedure ran

Distinguish:

1. The cursor is genuinely empty per SQL conditions.
2. Wrong input status or differing collation/casing.
3. The procedure returned a cursor in a different position.
4. Wrong result-set mapping.
5. The query ran against a different schema/tenant.
6. The transaction snapshot does not see uncommitted/newer rows from another transaction.

Do not jump to blaming `getResultList()`; the procedure may legitimately be returning an empty cursor.

## 24. Layer-by-layer diagnostics

### 24.1. Check the database signature

Verify:

- Procedure or function?
- Schema/package name?
- Parameter order?
- `IN/OUT/INOUT/REF_CURSOR` types?
- Result-set column names/types?
- `EXECUTE` privilege granted?

If the DB hosts multiple schema versions, confirm the application is actually connecting to the expected database/schema.

### 24.2. Check the JDBC driver

Before blaming the JPA provider, try a minimal `CallableStatement` call in a suitable test environment. If JDBC cannot fetch `REF_CURSOR` either, the issue may lie in the driver, driver configuration, transaction, or DB signature.

### 24.3. Check the JPA provider

If JDBC works but `StoredProcedureQuery` fails:

- Verify the provider supports `REF_CURSOR` on that database/dialect.
- Try positional registration instead of named registration when appropriate.
- Check `void.class` and `ParameterMode.REF_CURSOR`.
- Check entity/result-set mappings.
- Check how the provider exposes multiple results.

### 24.4. Observe SQL/driver calls

JPA logging may show the procedure name/call syntax, though not necessarily all SQL running **inside** the procedure. To analyze performance, use database-side tracing/monitoring and execution plans.

Do not count SQL statements logged by the ORM and conclude the procedure ran only one `SELECT`; the procedure may contain many SQL statements and branches.

## 25. Integration testing for `REF_CURSOR`

`REF_CURSOR` is a case that **requires integration tests with the real database/driver/provider** far more than a simple JPQL query. Mocking `StoredProcedureQuery` cannot verify cursor support in the driver.

### 25.1. Test matrix

| Test case | Data | Expected outcome |
|---|---|---|
| 2 matching orders | 2 `PAID` rows | List of 2 entities/DTOs |
| No rows | Non-existent status | Empty list |
| Null status | Null input | Behavior per contract, never accidentally returning all rows |
| Many rows | 10,000 rows | Within designed memory/time limits |
| Cursor mapping missing column | Procedure SELECT omits columns | Error reported clearly in test environment |
| Multiple `REF_CURSOR`s | Two results | Exact order/mapping |
| Scalar OUT + `REF_CURSOR` | Count + list | Outputs read properly after results |
| PostgreSQL missing transaction | Auto-commit enabled | Detects failure and validates transaction model |
| Rollback | Procedure with DML | Database rolls back properly |
| Multi-tenant | Data across tenants | Never leaks another tenant's data |
| Provider/JDBC upgrade | New version | Procedure contract continues working |

### 25.2. General JUnit test sketch

```java
@Test
void returnsPaidOrdersFromCursor() {
    // Prepare fixtures in the test database:
    // SO-101 PAID, SO-102 PENDING, SO-103 PAID.

    List<PurchaseOrder> rows =
        repository.findByStatus("PAID");

    assertEquals(2, rows.size());
    assertEquals(
        List.of(101L, 103L),
        rows.stream()
            .map(PurchaseOrder::getId)
            .toList());
}
```

This is a skeleton: initialize repository/JPA, transactions, and fixtures appropriate to the test environment. Tests on H2 or an in-memory database do not replace tests against Oracle/PG for specialized `REF_CURSOR` features.

### 25.3. Verification during provider upgrades

Especially with stored procedure features:

- Pin compatible versions of ORM provider, JDBC driver, and database.
- Re-test when upgrading major versions.
- Do not only check "method threw no exception"; assert **row counts, row types, aliases, order, and transaction behavior**.
- When using multiple cursors, verify each cursor's mapping rather than only total counts.

## 26. Comparing JPA, JDBC, and JPQL for list-returning queries

| Requirement | JPQL/Criteria | JPA `StoredProcedureQuery` + `REF_CURSOR` | JDBC `CallableStatement` |
|---|---|---|---|
| Simple entity query | Usually the natural choice | Possibly over-engineered | Possibly too low-level |
| Integrating existing procedure | Cannot replace all procedural logic | Great fit when provider supports it | Good fit |
| Managed entity mapping | Natural | Can map | Must map manually or combine with other mechanisms |
| DTO projection | Yes | Possible via `SqlResultSetMapping` | Manually map `ResultSet` |
| DB-specific `REF_CURSOR` | Not directly | Via `ParameterMode.REF_CURSOR` when supported | Via driver-specific registration |
| Cursor/fetch control | Managed by provider | Limited to JPA API | More direct control, still driver-dependent |
| Portability | Relatively high | Lower; depends on DB/procedure/provider | Lower in procedure call details |
| Resource management | Provider/JPA | Provider/JPA | Application/framework must close resources |
| Complex multiple cursors | Not directly | Multiple-result API available; needs testing | Can control each `ResultSet` directly |
| Database-specific features | Limited by JPQL | Can invoke specialized SPs | More direct access |

**No single option wins every scenario.** When a database procedure is a mandatory contract and the provider supports it well, `StoredProcedureQuery` keeps JPA code concise. When cursor APIs are highly specialized or each `ResultSet` must be read manually, JDBC can bring fewer surprises.

## 27. Common misconceptions

### 27.1. "If a procedure returns a result set, you must register `REF_CURSOR`"

False. Some databases return result sets directly from a procedure without an OUT cursor parameter. Read the exact DB **signature/mechanism**.

### 27.2. "`REF_CURSOR` is a Java `List<PurchaseOrder>`"

False. `REF_CURSOR` is a reference to a database result; JPA may convert it into a `List`, which is a separate processing step.

### 27.3. "`void.class` means the procedure returns no data"

False. With `ParameterMode.REF_CURSOR`, `void.class` is how the cursor parameter's Java type is declared in the JPA API; row data types are controlled separately via result mappings.

### 27.4. "If it runs on Oracle, the exact code runs on PostgreSQL"

False. Oracle `SYS_REFCURSOR` and PostgreSQL `refcursor` differ in syntax, how drivers/providers call functions vs procedures, transaction lifetime, and output handling.

### 27.5. "`execute()` returning false means the procedure failed"

False. The boolean expresses the first result kind per the API, not business success/failure.

### 27.6. "`getResultList()` always streams"

False. `List` can materialize all results and a managed entity graph; for large row counts, paginate/limit and monitor memory.

### 27.7. "Using a cursor guarantees consistent data at all isolation levels"

False. Visibility/snapshots depend on the database, transaction, and cursor semantics.

### 27.8. "JPA filters still apply automatically to SQL inside a procedure"

Never assume that. SQL inside the procedure must enforce tenant, soft-delete, or security predicates per contract.

### 27.9. "Read-only procedures don't need to care about transactions"

False for DBs/cursor lifetimes that require an active transaction, especially standard PostgreSQL `refcursor`. Transactions also affect snapshots, connections, and cleanup.

### 27.10. "Once JPA maps entities, they always have fresh data from the cursor"

False. The persistence context identity map and earlier state can affect returned Java objects; DML inside procedures can also bypass dirty checking.

## 28. Workflow for designing a `REF_CURSOR` integration

Before writing code, decide step by step:

1. **Why is a procedure needed?** Business/reconciliation logic, access privileges, or legacy contract?
2. **What does the database actually return?** OUT `SYS_REFCURSOR`, function `RETURNS refcursor`, or regular result set?
3. **Which API does the driver support?** `Types.REF_CURSOR`, `Types.OTHER`, or a custom type?
4. **Does the JPA provider support that exact DB/driver/version combination?**
5. **Which parameters are `IN`, `OUT`, `INOUT`, `REF_CURSOR`?** Named or positional?
6. **Which column aliases/types does the cursor SELECT return?**
7. **Should results map to entities or DTOs?** Are managed state and dirty checking needed?
8. **Does the procedure return one or multiple cursors?** What result order/mapping is needed?
9. **Who holds the transaction and connection?** Where must the cursor be read?
10. **What is the maximum row count?** Are limits/keyset pagination needed?
11. **How is security handled?** Database grants, tenant scope, dynamic SQL, data masking?
12. **Where are integration tests against a real database?** Are there tests for empty results, multi-cursor, rollback, and upgrades?

This is a decision flow anchored in system contracts, not just a Java syntax checklist.

## 29. Exercise 1 — Calling Oracle `SYS_REFCURSOR`

Given the procedure:

```sql
PROCEDURE find_paid_orders(
    p_customer_id IN NUMBER,
    p_rows OUT SYS_REFCURSOR
);
```

**Requirements:**

1. Write a `StoredProcedureQuery` registering `p_customer_id` as `Long.class`/`IN`.
2. Register `p_rows` as `void.class`/`REF_CURSOR`.
3. Map the cursor to `PurchaseOrder` or a DTO.
4. Return an empty list when no rows exist without swallowing driver/provider errors.
5. Explain why you should not default to casting `getOutputParameterValue("p_rows")` to `ResultSet` in the JPA API.

**Hint:**

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "find_paid_orders", PurchaseOrder.class);

sp.registerStoredProcedureParameter(
    "p_customer_id", Long.class, ParameterMode.IN);
sp.registerStoredProcedureParameter(
    "p_rows", void.class, ParameterMode.REF_CURSOR);

sp.setParameter("p_customer_id", 123L);
List<?> orders = sp.getResultList();
```

## 30. Exercise 2 — Two `REF_CURSOR`s and one scalar OUT

Procedure:

```sql
PROCEDURE get_order_dashboard(
    p_paid OUT SYS_REFCURSOR,
    p_failed OUT SYS_REFCURSOR,
    p_total OUT NUMBER
);
```

**Requirements:**

- Register two `REF_CURSOR`s and one scalar `OUT`.
- Describe the order of consuming result sets.
- Read the scalar output only following the safe JPA sequence.
- Specify the mapping of each cursor.
- Handle the case where the number of returned result sets violates the contract.

**Questions:** Why is `p_total` not a `REF_CURSOR` parameter? Why cannot `execute() == false` be interpreted as procedure failure?

## 31. Exercise 3 — DTO mapping

Given a procedure returning columns:

```text
ORDER_ID NUMBER(19)
ORDER_CODE VARCHAR2(80)
TOTAL_AMOUNT NUMBER(15,2)
```

**Requirements:** create record `OrderTotal(Long id, String code, BigDecimal amount)`; define `@SqlResultSetMapping` with `@ConstructorResult` and three `@ColumnResult`s in exact order/types; invoke via `createStoredProcedureQuery(procedureName, mappingName)`.

**Hint:** do not map a result shape missing many columns to a managed `PurchaseOrder` just to avoid creating a DTO.

## 32. Exercise 4 — PostgreSQL transaction lifetime

A PostgreSQL function returns `refcursor`; Java code:

```java
Connection con = dataSource.getConnection();
// con currently has autoCommit=true
CallableStatement call = con.prepareCall(
    "{ ? = call list_orders_cursor(?) }");
```

**Requirements:** explain why the cursor can disappear when the transaction ends; redesign the logic to open a transaction, call the function, read rows, and close the cursor before committing. Compare using PgJDBC `Types.OTHER` for a function returning `refcursor` with Oracle JDBC `Types.REF_CURSOR`.

**Takeaway:** `REF_CURSOR` is a driver/database contract, not a completely uniform portable Java data type.

## 33. Exercise 5 — Optimizing large result sets

Procedure `list_all_order_lines` returns 3 million rows; a service calls:

```java
List<?> all = sp.getResultList();
```

**Requirements:**

- Explain risks to the heap, first-level persistence context, and long-running transactions.
- Propose adding `p_limit`, `p_after_id` to the signature.
- Write SQL using `WHERE id > :lastId ORDER BY id` for keyset paging.
- Distinguish keyset paging from a database `REF_CURSOR`.
- Explain why `setFetchSize(100)` does not guarantee streaming in the driver.

## 34. Exercise 6 — Tenant security

Procedure:

```sql
PROCEDURE list_orders_by_status(
    p_status IN VARCHAR2,
    p_rows OUT SYS_REFCURSOR
);
```

In a multi-tenant system, each user may only view orders belonging to their tenant.

**Requirements:** redesign the signature or database security context to enforce tenant restrictions; explain why Hibernate/JPA tenant filters do not automatically protect SQL running inside a procedure; specify that tenant identity must come from the authenticated context.

## 35. Exercise 7 — Comparing JDBC and JPA

Implement the same Oracle procedure in two ways:

1. `StoredProcedureQuery` + `ParameterMode.REF_CURSOR` + `getResultList()`.
2. JDBC `CallableStatement` + `registerOutParameter` + `ResultSet`.

**Compare:** entity mapping capability, cursor lifetime, resources to close, error handling, transaction integration, portability, and when each version is easier to maintain.

## 36. Exercise 8 — Testing empty results and errors

Design at least four tests:

- `PAID` has 2 rows.
- `CANCELLED` has 0 rows.
- Wrong procedure name.
- Valid procedure but result mapping lacks the ID column.

**Requirements:** distinguish a valid empty `List` from a technical error. Never catch all exceptions and return an empty list.

## 37. Self-check questions

**1. What is `REF_CURSOR`?**

A reference to a database cursor/result set that can be returned by a procedure/function to the caller per DB-supported mechanisms.

**2. Which database in the examples owns `SYS_REFCURSOR`?**

Oracle PL/SQL.

**3. What corresponding type does PostgreSQL have?**

`refcursor`, though its function/procedure and JDBC mechanisms differ from Oracle.

**4. Which JPA APIs call a stored procedure?**

`EntityManager.createStoredProcedureQuery` or `createNamedStoredProcedureQuery`.

**5. Which mode is used for a cursor parameter in JPA?**

`ParameterMode.REF_CURSOR`.

**6. Why does `REF_CURSOR` registration commonly use `void.class`?**

It specifies the Java type in the JPA API for a cursor parameter; row data types are controlled separately via result mappings.

**7. What does `getResultList()` return when a cursor is valid but has no rows?**

An empty list.

**8. Does `getResultList()` guarantee low-memory streaming?**

No. The provider may materialize the entire `List` and managed entities.

**9. Does every procedure returning a result set need an `OUT REF_CURSOR`?**

No. Some databases return result sets directly.

**10. Does `execute() == false` mean the stored procedure failed?**

No. It reflects the type of the first result, not a success code.

**11. With multiple `REF_CURSOR`s, what determines JPA result order?**

The registration order of the `REF_CURSOR` parameters under the appropriate JPA protocol.

**12. When should scalar `OUT` parameters be read for portability?**

After consuming required result sets and update counts.

**13. What minimum requirement matters most for JPA entity result mapping?**

The primary key and required mapped columns with matching aliases/types to construct a valid entity.

**14. If only three columns from a large table are needed, should you map an entity or a DTO?**

A DTO/projection is usually more suitable when managed entities are unnecessary.

**15. What can `@SqlResultSetMapping` be used for?**

Describing how result columns map to entities or constructor DTOs per configuration.

**16. Why does PostgreSQL `refcursor` usually require an unfinished transaction?**

Because cursors typically have transaction-bound lifetimes; committing can invalidate the cursor before `FETCH`.

**17. Which OUT type did the PgJDBC example use for a function `RETURNS refcursor`?**

`Types.OTHER` in the illustrated driver-specific call; verify against the actual version.

**18. Can a JDBC `ResultSet` be returned out of a method after closing the connection?**

No; it is tied to active database/statement/connection resources.

**19. Can a procedure bypass JPA tenant/soft-delete filters?**

Yes. SQL inside the procedure must enforce security predicates or database policies itself.

**20. Does a procedure executing `UPDATE` automatically update managed JPA entities in the context?**

Do not assume so. The persistence context can become stale after database-side DML.

**21. Does `setFetchSize(100)` guarantee `REF_CURSOR` holds only 100 rows?**

No. It is a JDBC hint, depending on the driver and cursor implementation.

**22. Should `COMMIT` be called inside a stored procedure when a JPA service owns the transaction?**

Usually no, unless it is an intentional specialized contract whose consequences are understood.

**23. Why are integration tests on a real database required?**

Because cursor modes, driver OUT registration, function/procedure calling conventions, and mapping support are not fully portable.

**24. If the JPA provider does not support the DB's `REF_CURSOR`, what is a reasonable option?**

JDBC `CallableStatement` or adapting the database interface to driver/provider capabilities.

**25. If only a simple `SELECT` on an entity is needed, is `REF_CURSOR` always required?**

No. JPQL/Criteria are usually simpler and more portable.

**26. Why did Oracle use `Types.REF_CURSOR` in the JDBC example while PG used `Types.OTHER`?**

Because drivers register/represent cursors differently; there is no guarantee one type code works identically across all DBMSs.

**27. Why can `createStoredProcedureQuery("name", Entity.class)` fail even when the procedure runs?**

The cursor result lacks matching columns/aliases/types for entity mapping, or the provider does not support that mapping path.

**28. When processing multiple cursors, should you call `getSingleResult()` for every cursor?**

No. Each cursor has `0..N` cardinality; `getResultList()` is generally appropriate.

**29. Can one DB procedure call execute multiple SQL statements internally?**

Yes. The ORM may log only one call while the procedure runs many SQL operations.

**30. What is the first question to confirm before using `REF_CURSOR`?**

Whether the database procedure/function actually returns a `REF_CURSOR` in its signature or returns a result set via another mechanism.

## 38. Summary

Working with `REF_CURSOR` in JPA is a coordination problem across the **database stored procedure interface**, **JDBC driver**, **JPA provider**, and **transaction lifecycle**.

Core principles:

1. **`REF_CURSOR` is a database cursor reference**, not a Java `List`; `getResultList()` is only the JPA interface receiving rows processed by the provider.
2. **JPA supports `ParameterMode.REF_CURSOR` in `StoredProcedureQuery`** when the DBMS/driver/provider combination allows it. Register the cursor parameter with `void.class` and declare entity or result-set mappings separately for rows.
3. **Oracle `SYS_REFCURSOR` and PostgreSQL `refcursor` differ** in call syntax, cursor lifetime, and driver conventions; never copy code verbatim between the two DBs without testing.
4. **A procedure returning a result set does not necessarily use `REF_CURSOR`.** Read the exact signature and how the driver exposes results before registering parameters.
5. **Multiple cursors, update counts, and scalar OUT values require explicit processing order.** `execute()` returns a boolean about result kind, not success/failure.
6. **Entity mapping and DTO mapping have distinct trade-offs.** Do not map partial rows into full entities; use `@SqlResultSetMapping`/`@ConstructorResult` when only a projection is needed.
7. **Transaction/cursor lifetime must be controlled.** Especially in PostgreSQL, read cursors inside the right transaction/connection and close resources promptly.
8. **`REF_CURSOR` does not guarantee efficient streaming.** For large datasets, bound queries, paginate inside the procedure, and measure actual memory and SQL.
9. **Stored procedures do not automatically apply all JPA filters/validations.** Enforce tenant boundaries, access privileges, and sensitive-data protection at the proper layers.
10. **Integration tests against the target database/driver/provider are essential** before relying on `REF_CURSOR` in production.

By explicitly defining *procedure inputs*, *each returned cursor's shape*, *Java mapping*, and *transaction boundaries*, you can use `StoredProcedureQuery` to integrate dataset-returning stored procedures while maintaining control over correctness, performance, and upgradability. When a specialized cursor mechanism is unsupported by the JPA provider, use JDBC deliberately rather than forcing a portable API to do what it does not promise.
