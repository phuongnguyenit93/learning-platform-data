# Declaring and Creating Stored Procedure Queries

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge Group:** Stored Procedures

In a Java application using JPA, most data querying and updating operations can be expressed with JPQL, the Criteria API, or repository methods. However, enterprise systems sometimes already have **stored procedures** in the database: inventory adjustment flows, period closing, fee calculation, report aggregation, or legacy system integration. In those cases, JPA provides **StoredProcedureQuery** to invoke the procedure, register parameters, execute it, and read the results.

For example, a procedure named **adjust_product_stock** that takes a product ID and a quantity delta:

~~~java
StoredProcedureQuery query =
    entityManager.createStoredProcedureQuery("adjust_product_stock");

query.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN);
query.registerStoredProcedureParameter(
    2, Integer.class, ParameterMode.IN);

query.setParameter(1, 42L);
query.setParameter(2, -3);

query.execute();
~~~

The same procedure can also be declared beforehand with **@NamedStoredProcedureQuery** and then created as a query by **logical name**:

~~~java
StoredProcedureQuery query =
    entityManager.createNamedStoredProcedureQuery(
        "Product.adjustStock"
    );

query.setParameter("p_product_id", 42L);
query.setParameter("p_delta", -3);
query.execute();
~~~

Both examples share the same idea but **differ in where the metadata is defined**: the first creates the query directly and registers parameters in code; the second relies on metadata declared via annotations. This lesson explains both approaches, parameter modes **IN, OUT, INOUT, REF_CURSOR**, retrieving multiple result types, entity/DTO mapping, transactions, error handling, differences across databases, and how to test them.

Most importantly: **JPA standardizes the procedure-calling API; it does not make the procedural language or behavior of PostgreSQL, SQL Server, Oracle, and other DBMSs identical.** The SQL sections below explicitly state which DBMS is used to avoid syntax confusion.

## 1. What is a stored procedure and when should it be used?

A **stored procedure** is a program unit defined and stored on the database side that can be called by name, accept parameters, execute SQL, and—depending on the DB—return OUT parameters, result sets, status codes, or multiple results.

Conceptual diagram:

~~~text
HTTP request / scheduled job
          |
          v
Java Service (@Transactional)
          |
          v
EntityManager
          |
          v
StoredProcedureQuery
    | register parameters
    | bind values
    | execute
    | read outputs/results
          |
          v
JDBC driver + database dialect
          |
          v
Database procedure
    | validate
    | INSERT / UPDATE / DELETE / SELECT
    | set OUT parameters
          |
          v
Transaction commit / rollback controlled by the application
~~~

Appropriate use cases include:

- A business operation needs to execute several tightly coupled SQL statements and the DB already provides a stable procedure.
- The system integrates with a legacy database whose procedure interface is shared with other applications.
- Large data aggregation or transformation tasks leverage DBMS-specific SQL capabilities.
- Processes are governed, authorized, and deployed in the database with an explicit contract.
- DBAs have tuned and maintain the procedure implementation.

Not every update needs a procedure. If an operation simply edits an entity's attributes, **find + dirty checking** may be clearer. If it only updates multiple rows matching a condition, **bulk JPQL** or native SQL may suffice. Stored procedures are not automatically faster than every JPQL query, and overusing them can increase database coupling.

### 1.1. Procedure, function, query, and transaction are four distinct concepts

| Concept | Characteristics |
|---|---|
| JPQL SELECT | Query over the entity model and Java attributes |
| Criteria API | Build structured Java queries |
| Native SQL | SQL against database tables/columns/syntax |
| Stored procedure | DB program invoked by name and parameters |
| Database function | DB function that can return a value/table; call syntax depends on DB |
| Transaction | Commit/rollback boundary for multiple operations, which may include CALL |

For example, PostgreSQL distinguishes between **CALL procedure** and **SELECT function**. Knowing that a database has a routine named **calculate_total** is not enough to be sure it should be called with `StoredProcedureQuery`: you must know whether that routine is a **procedure or a function**, how it returns data, and how the driver/provider supports that model.

### 1.2. Why not use createNativeQuery for every CALL?

Some systems can execute a `CALL` statement via native SQL. However, **StoredProcedureQuery** is specifically designed to:
- Register parameter modes IN/OUT/INOUT/REF_CURSOR;
- Bind parameters positionally or by name when supported;
- Retrieve output parameters;
- Read result sets, update counts, and multiple results using the JPA API;
- Associate procedure-call metadata with **@NamedStoredProcedureQuery**.

When a procedure has only IN parameters and returns no results, native SQL can look simple, but when OUT parameters or result sets are involved, the dedicated API usually makes the contract much clearer.

### 1.3. Prerequisites

To make a successful call:
1. The database already has the procedure with the exact name and schema.
2. The application account has **EXECUTE** privilege or equivalent.
3. The JDBC driver and JPA provider support the routine/parameter types you use.
4. Bound Java types are compatible with the parameter SQL types.
5. An appropriate transaction is active for procedures with write effects.
6. Handling for outputs/result sets is determined in advance.
7. Schema migrations deploy the procedure before the calling code runs.

Simply declaring annotations in Java **does not create a stored procedure in the database**. You must deploy the SQL procedure via Flyway, Liquibase, admin scripts, or a controlled DB deployment mechanism.

## 2. Example data model: stock adjustment

This lesson uses one workflow: products have stock quantities and adjustment history. A stored procedure modifies the stock quantity and writes an audit record in the **same transaction**.

### 2.1. SQL for PostgreSQL

The following SQL is for **PostgreSQL**, illustrating minimal DDL:

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL DEFAULT 0,
    sku VARCHAR(48) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    stock_quantity INTEGER NOT NULL
        CHECK (stock_quantity >= 0)
);

CREATE TABLE stock_adjustments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(id),
    delta INTEGER NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO products (sku, name, stock_quantity)
VALUES ('KB-001', 'Mechanical Keyboard', 20);
~~~

**stock_quantity** cannot be negative. The database CHECK constraint protects data even when written via direct SQL or another application.

### 2.2. The Product entity

~~~java
package com.example.inventory;

import jakarta.persistence.*;

@Entity
@Table(name = "products")
@NamedStoredProcedureQuery(
    name = "Product.adjustStock",
    procedureName = "adjust_product_stock",
    parameters = {
        @StoredProcedureParameter(
            mode = ParameterMode.IN,
            name = "p_product_id",
            type = Long.class
        ),
        @StoredProcedureParameter(
            mode = ParameterMode.IN,
            name = "p_delta",
            type = Integer.class
        )
    }
)
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "name", nullable = false)
    private String name;

    @Column(name = "stock_quantity", nullable = false)
    private Integer stockQuantity;

    protected Product() {}

    public Product(String sku, String name, Integer stockQuantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        if (stockQuantity == null || stockQuantity < 0) {
            throw new IllegalArgumentException("Invalid stock quantity");
        }
        this.sku = sku;
        this.name = name;
        this.stockQuantity = stockQuantity;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public Integer getStockQuantity() { return stockQuantity; }
}
~~~

The class includes **@NamedStoredProcedureQuery** for use in section 5. The annotation describes the procedure and parameters; the entity itself **is not a procedure** and does not contain the procedure's SQL logic.

### 2.3. Stored procedure performing update and audit logging

PostgreSQL PL/pgSQL:

~~~sql
CREATE OR REPLACE PROCEDURE adjust_product_stock(
    IN p_product_id BIGINT,
    IN p_delta INTEGER
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_stock INTEGER;
BEGIN
    IF p_delta = 0 THEN
        RAISE EXCEPTION 'delta must be non-zero';
    END IF;

    UPDATE products
       SET stock_quantity = stock_quantity + p_delta,
           version = version + 1
     WHERE id = p_product_id
       AND stock_quantity + p_delta >= 0
    RETURNING stock_quantity INTO v_stock;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Product missing or insufficient stock: %',
            p_product_id;
    END IF;

    INSERT INTO stock_adjustments(product_id, delta)
    VALUES (p_product_id, p_delta);
END;
$$;
~~~

In this example:
- **p_product_id** and **p_delta** are two IN parameters.
- The UPDATE only succeeds when the product exists and stock does not become negative.
- After the UPDATE, the procedure inserts an audit row.
- If conditions are not met, the procedure raises an exception; the caller must handle the transaction.
- The **version** column is incremented by SQL to demonstrate that **data modifications made by a procedure sit outside JPA's normal dirty checking**.

The SQL does not invoke COMMIT or ROLLBACK inside the procedure. A JPA service with an enclosing transaction controls commit/rollback boundaries.

### 2.4. Why consider @Version when a procedure updates an entity?

JPA uses `@Version` to detect conflicts when updating a managed entity. When a stored procedure updates a table directly:
- The provider **does not automatically know** about every change made by the procedure.
- A previously loaded managed `Product` may hold **stale stockQuantity/version in RAM**.
- If the procedure does not update `version`, some external writes outside the ORM may not be detected by optimistic locking as expected.

In the SQL example, the procedure increments `version` manually. This must be applied consistently across all write paths outside the ORM. If the version used by the provider/DB follows a more complex convention, design the procedure to be compatible; do not blindly add **version + 1** to every schema without checking the version type/strategy.

## 3. Core API: StoredProcedureQuery

The **jakarta.persistence.StoredProcedureQuery** interface is how JPA represents a stored procedure call. Typical flow:

~~~text
EntityManager
    |
    +-- createStoredProcedureQuery("procedure_name")
    |       |
    |       +-- registerStoredProcedureParameter(...)
    |       +-- setParameter(...)
    |       +-- execute()
    |       +-- getOutputParameterValue(...) if OUT exists
    |       +-- getResultList()/getUpdateCount() if results exist
    |
    +-- createNamedStoredProcedureQuery("LogicalName")
            |
            +-- uses metadata from @NamedStoredProcedureQuery
            +-- setParameter(...)
            +-- execute()
~~~

### 3.1. Creating a query directly

~~~java
StoredProcedureQuery query =
    em.createStoredProcedureQuery("adjust_product_stock");
~~~

The string passed in is the procedure name the provider/driver will use to call it in the database. If the routine resides in a separate schema, a schema-qualified name such as **inventory.adjust_product_stock** may be required depending on schema resolution configuration.

### 3.2. Creating a query from a named declaration

~~~java
StoredProcedureQuery query =
    em.createNamedStoredProcedureQuery("Product.adjustStock");
~~~

The string **Product.adjustStock** is a logical name in JPA metadata, **not** the procedure name in the database. The metadata must be recognized by the provider when initializing the persistence unit.

### 3.3. Registering parameters

With a direct query, when the procedure takes parameters, we register them:

~~~java
query.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN);

query.registerStoredProcedureParameter(
    2, Integer.class, ParameterMode.IN);
~~~

Each registration describes:
- The parameter **position** or **name**;
- The **Java type**;
- The **parameter mode**.

Positions typically start from **1** according to the stored procedure positional registration API.

### 3.4. Binding values

~~~java
query.setParameter(1, productId);
query.setParameter(2, quantityDelta);
~~~

For IN and INOUT parameters, values must be provided when required by the procedure. Do not bind an OUT parameter like a regular IN parameter just to "give it a value."

### 3.5. Execution

~~~java
boolean firstResultIsResultSet = query.execute();
~~~

The boolean value signals the **type of the first result** per the API:
- **true**: the first result is a result set;
- **false**: the first result is not a result set (it may be an update count or there may be no result).

**false does not mean the call failed**. A procedure that only performs an UPDATE and writes an audit record can execute successfully without returning a result set.

### 3.6. StoredProcedureQuery is not a TypedQuery<Product> by default

A call that only updates data does not need a `Product` result. If the procedure returns a result set, we must declare how to map it:
- An entity class;
- A SQL result set mapping;
- Or handling scalar/`Object[]`/other result shapes supplied by the provider.

Do not force every `StoredProcedureQuery` into a `Product` list just because the procedure name contains `Product`.

## 4. Direct creation with positional parameters

Java service example for the PostgreSQL procedure in section 2:

~~~java
package com.example.inventory;

import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;

public class InventoryProcedureDao {
    private final EntityManager em;

    public InventoryProcedureDao(EntityManager em) {
        this.em = em;
    }

    public void adjustStock(long productId, int delta) {
        StoredProcedureQuery query =
            em.createStoredProcedureQuery("adjust_product_stock");

        query.registerStoredProcedureParameter(
            1, Long.class, ParameterMode.IN);

        query.registerStoredProcedureParameter(
            2, Integer.class, ParameterMode.IN);

        query.setParameter(1, productId);
        query.setParameter(2, delta);
        query.execute();
    }
}
~~~

This approach is convenient when a procedure has only a few parameters and you do not want to create named query metadata. However, if the procedure is called in multiple places, repeating parameter registration can cause drift when the signature changes.

### 4.1. Positions must match the signature

Procedure:

~~~sql
adjust_product_stock(
    IN p_product_id BIGINT,
    IN p_delta INTEGER
)
~~~

then:
- Position 1 → product ID;
- Position 2 → delta.

If accidentally swapped:

~~~java
query.setParameter(1, (long) delta);
query.setParameter(2, productId);
~~~

this may cause a type error or pass swapped values; if the DB accepts an implicit cast, the bug becomes even harder to spot. Using named registration can make call sites more readable, but **name-binding capability depends on the provider, driver, and database**.

### 4.2. Registering by name

When the provider supports named stored procedure parameters:

~~~java
StoredProcedureQuery query =
    em.createStoredProcedureQuery("adjust_product_stock");

query.registerStoredProcedureParameter(
    "p_product_id", Long.class, ParameterMode.IN);

query.registerStoredProcedureParameter(
    "p_delta", Integer.class, ParameterMode.IN);

query.setParameter("p_product_id", 42L);
query.setParameter("p_delta", -3);
query.execute();
~~~

The names here must match the procedure interface and how the provider/driver resolves SQL routine parameter names. **Do not assume every JDBC driver supports parameter names**, especially across dialects with different casing or metadata rules.

### 4.3. Do not mix the two binding styles arbitrarily

A query that registers parameters positionally should bind positionally; a query registered by name should bind by name. Mixing positional and named registration can cause errors and hurt maintainability. Pick one strategy per procedure call unless the provider explicitly documents support for a special case.

### 4.4. Do not concatenate external input into the procedure name

Insecure pattern:

~~~java
String procedure = request.getProcedureName();
em.createStoredProcedureQuery(procedure);
~~~

**The procedure name is part of the call structure, not data bound via setParameter.** Never let clients pick an arbitrary procedure name. Use a server-controlled whitelist of procedure names and verify business authorization.

### 4.5. Java types must be compatible with SQL types

| Illustrative SQL parameter | Common Java type | Notes |
|---|---|---|
| BIGINT | Long.class | Do not pick Integer for large IDs |
| INTEGER | Integer.class | Matching integer size |
| VARCHAR | String.class | Length/encoding per DB |
| NUMERIC/DECIMAL | BigDecimal.class | Monetary/decimal values |
| BOOLEAN | Boolean.class | Depending on DB/JDBC support |
| DATE | LocalDate.class or compatible type | Depends on provider/version |
| TIMESTAMP | LocalDateTime/Instant or compatible type | Timezone/precision matter |
| CURSOR | void.class/REF_CURSOR per API/provider | Highly DB-dependent |

Do not blindly rely on numeric auto-conversion: if the procedure expects DECIMAL and code registers `Double`, precision can be lost or the driver may reject it.

## 5. Declaring @NamedStoredProcedureQuery

When a procedure is used frequently and its signature is relatively stable, **@NamedStoredProcedureQuery** allows describing its logical name, database procedure name, and parameter list in JPA metadata.

Example already declared on `Product`:

~~~java
@NamedStoredProcedureQuery(
    name = "Product.adjustStock",
    procedureName = "adjust_product_stock",
    parameters = {
        @StoredProcedureParameter(
            mode = ParameterMode.IN,
            name = "p_product_id",
            type = Long.class
        ),
        @StoredProcedureParameter(
            mode = ParameterMode.IN,
            name = "p_delta",
            type = Integer.class
        )
    }
)
~~~

### 5.1. Distinguishing name and procedureName

| Annotation attribute | Meaning |
|---|---|
| name = "Product.adjustStock" | Logical lookup name in the JPA persistence unit |
| procedureName = "adjust_product_stock" | Actual procedure name in the database |
| parameters | Metadata for parameter modes, names, and Java types |
| resultClasses | Classes used to map matching result sets |
| resultSetMappings | Names of `@SqlResultSetMapping` definitions for matching result sets |
| hints | Provider/JPA query hints when supported |

**The logical name does not have to match the database routine name.** Prefixing by entity/module helps reduce name collisions across multiple stored procedure queries.

### 5.2. Calling a named procedure

~~~java
public void adjustStock(
        EntityManager em,
        Long productId,
        Integer delta) {

    StoredProcedureQuery query =
        em.createNamedStoredProcedureQuery(
            "Product.adjustStock");

    query.setParameter("p_product_id", productId);
    query.setParameter("p_delta", delta);

    query.execute();
}
~~~

Thanks to the annotation metadata, the caller **does not have to re-register** already defined parameters. Unnecessary re-registration can conflict with the provider.

### 5.3. Where should the annotation be placed?

A named stored procedure query is **persistence-unit metadata**, typically placed on an entity class (or an appropriate JPA metadata location). The procedure does not always have to return the annotated entity itself. For example, metadata placed on `Product` can describe a reporting routine returning a DTO/scalar if the corresponding mapping is declared.

Do not confuse "Product's procedure" in the logical name with JPA generating an SQL method inside the `Product` class.

### 5.4. Declaring multiple named procedures

When multiple procedures are needed on the same entity:

~~~java
@NamedStoredProcedureQueries({
    @NamedStoredProcedureQuery(
        name = "Product.adjustStock",
        procedureName = "adjust_product_stock",
        parameters = {
            @StoredProcedureParameter(
                mode = ParameterMode.IN,
                name = "p_product_id",
                type = Long.class
            ),
            @StoredProcedureParameter(
                mode = ParameterMode.IN,
                name = "p_delta",
                type = Integer.class
            )
        }
    ),
    @NamedStoredProcedureQuery(
        name = "Product.archiveOld",
        procedureName = "archive_old_products",
        parameters = {
            @StoredProcedureParameter(
                mode = ParameterMode.IN,
                name = "p_before_id",
                type = Long.class
            )
        }
    )
})
~~~

The snippet above illustrates metadata structure; **archive_old_products** must actually exist if called. In modern Java/JPA, repeatable annotations may allow writing multiple `@NamedStoredProcedureQuery` annotations directly, depending on API/version.

### 5.5. Procedure signature changes must stay synchronized

If the database adds a required parameter:
- Update the SQL procedure migration;
- Update `@StoredProcedureParameter`;
- Update callers calling `setParameter`;
- Update integration tests;
- Check backward compatibility with older deployed application versions.

In rolling-deployment environments, changing a procedure contract can cause downtime while old and new Java versions run side by side. You may need a new versioned procedure name or a backward-compatible wrapper.

## 6. ParameterMode types

JPA defines the main modes in **jakarta.persistence.ParameterMode**:

| Mode | Meaning | Application provides input? | Read output? |
|---|---|---|---|
| IN | Input parameter | Yes | No |
| OUT | Output parameter | Not in the usual sense | Yes |
| INOUT | Input and output | Yes | Yes |
| REF_CURSOR | Cursor returning a result set | Per DB contract | Read result set/cursor per provider |

Do not confuse OUT with a result set returning multiple rows. **An OUT parameter** might just be a number, string, or status; **a result set** is a table of multiple rows/columns.

### 6.1. IN

~~~java
query.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN);

query.setParameter(1, productId);
~~~

An `IN` parameter only supplies data to the procedure; it produces no new output after `execute` per the contract.

### 6.2. OUT

~~~java
query.registerStoredProcedureParameter(
    2, Long.class, ParameterMode.OUT);
~~~

After `execute`, you can use:

~~~java
Object value = query.getOutputParameterValue(2);
~~~

The result must be cast or checked for a type matching the registration and provider. Detailed example in section 7.

### 6.3. INOUT

~~~java
query.registerStoredProcedureParameter(
    2, Integer.class, ParameterMode.INOUT);

query.setParameter(2, 100);

query.execute();

Integer updatedValue =
    (Integer) query.getOutputParameterValue(2);
~~~

`INOUT` accepts an initial value from Java and can return a new value after the procedure finishes. This does not mean the Java `Integer` object is mutated in place: `Integer` is immutable, so the new value must be **read back from the output**.

### 6.4. REF_CURSOR

`REF_CURSOR` is for routines with a cursor-type result per the database/JDBC contract. Not every DB uses `REF_CURSOR` the same way; a procedure returning a direct `SELECT` result set may not need `REF_CURSOR`.

~~~java
StoredProcedureQuery query =
    em.createStoredProcedureQuery("cursor_report");

query.registerStoredProcedureParameter(
    1, void.class, ParameterMode.REF_CURSOR);
~~~

This is only an **illustrative API shape**. Which position, which Java type to register, how to execute, whether to fetch the cursor with `getResultList` or `getOutputParameterValue`, and transaction requirements can differ between Oracle/PostgreSQL and providers. Do not copy this cursor registration into production without checking the routine signature, JDBC driver, and provider documentation.

### 6.5. NULL in IN parameters

Nullable parameters are not always passed uniformly. Some database procedures have default parameters; JPA/providers may have specific rules for **leaving a parameter unbound** versus **binding explicit NULL**.

Two behaviors can differ:
1. Omitting the parameter so the DB uses the default.
2. Actually sending a NULL parameter.

For procedures with default arguments and optional callers, define a clear contract and test on the target DB/provider; do not assume **setParameter(name, null)** is always equivalent to "not sending the parameter."

## 7. OUT parameter example with SQL Server

To avoid confusing syntax across databases, this section uses **Microsoft SQL Server**, not the PostgreSQL SQL from section 2.

Suppose we need to count Products with stock at or above a threshold. SQL Server procedure:

~~~sql
CREATE OR ALTER PROCEDURE dbo.count_products_above_stock
    @minimum_stock INT,
    @product_count BIGINT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT @product_count = COUNT_BIG(*)
    FROM dbo.products
    WHERE stock_quantity >= @minimum_stock;
END;
~~~

SQL Server's **@product_count BIGINT OUTPUT** is an OUT parameter; it **is not a result set** because the value is assigned to an output variable.

### 7.1. Registration and invocation

~~~java
StoredProcedureQuery query =
    em.createStoredProcedureQuery(
        "dbo.count_products_above_stock");

query.registerStoredProcedureParameter(
    1, Integer.class, ParameterMode.IN);

query.registerStoredProcedureParameter(
    2, Long.class, ParameterMode.OUT);

query.setParameter(1, 10);

query.execute();

Long count =
    (Long) query.getOutputParameterValue(2);
~~~

The example assumes the driver/provider supports positional procedure OUT parameters and returns `Long` matching `BIGINT`. Do not cast `count` to `Integer` just because the current dataset has few Products.

### 7.2. Reading OUT after execute

Do not call:

~~~java
query.getOutputParameterValue(2);
~~~

before executing the procedure and expect the data to be there. You must execute or perform a result-fetching operation that triggers the provider to execute the call first.

If the procedure also returns multiple result sets/update counts, requirements for reading OUT may require **consuming the results first** per provider/JPA semantics. To be more portable, the usual sequence is:
1. Execute;
2. Consume any necessary result sets/update counts;
3. Read OUT;
4. Finish the transaction/context as required.

### 7.3. OUT NULL differs from OUT = 0

If a statistical routine can return NULL, the Java result is `null`. Do not auto-unbox:

~~~java
long count = (Long) query.getOutputParameterValue(2);
~~~

if the output can be null; unboxing will throw `NullPointerException`. With `COUNT_BIG` in the example, the procedure assigns a count and normally returns 0 when no Products match, but other business procedures can intentionally return NULL to represent an indeterminate state.

### 7.4. Multiple OUT parameters

A procedure can return:
- numberOfRows;
- totalAmount;
- statusCode;
- statusMessage.

Each output must be registered with the right type/mode and read by supported index/name. However, do not turn an output `statusCode` into a replacement for transaction rollback if the procedure has already made inconsistent changes. You must determine which cases report errors via OUT and which actually raise an SQL exception.

## 8. INOUT parameter: input value and new value

Logic example of a factor-adjusting procedure:

~~~text
Procedure apply_bonus(
    IN customer_id,
    INOUT bonus_points
)

Input bonus_points = 100
Database applies logic and returns bonus_points = 125
~~~

Java client:

~~~java
StoredProcedureQuery query =
    em.createStoredProcedureQuery("apply_bonus");

query.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN);

query.registerStoredProcedureParameter(
    2, Integer.class, ParameterMode.INOUT);

query.setParameter(1, 42L);
query.setParameter(2, 100);

query.execute();

Integer finalPoints =
    (Integer) query.getOutputParameterValue(2);
~~~

This illustrates a **hypothetical signature**, not concrete DDL for PostgreSQL/SQL Server. When using it for real, you must declare the routine in the target DB and choose that DB's INOUT parameter syntax.

### 8.1. Avoid confusing INOUT with Java object state

Calling `setParameter(2, initial)` does not make the Java variable **initial** a mutable reference into the DB. Output is a new value that must be retrieved via `getOutputParameterValue`.

### 8.2. When does INOUT make sense?

Suitable when a database routine contract already has an input-output variable such as:
- Before/after balance;
- Domain sequence/counter;
- State recalculated from input;
- Accumulated data.

If you simply need to read a multi-row result set, scalar outputs are not a substitute for a result set. Use the return type matching the contract.

## 9. Returning a result set and mapping entities

A procedure can execute a SELECT and return rows. In SQL Server, the following example procedure returns all columns needed to map the `Product` entity:

~~~sql
CREATE OR ALTER PROCEDURE dbo.list_products_by_stock
    @minimum_stock INT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        id,
        version,
        sku,
        name,
        stock_quantity
    FROM dbo.products
    WHERE stock_quantity >= @minimum_stock
    ORDER BY id;
END;
~~~

**Note:** this snippet targets a SQL Server schema with matching columns, not mandatory PostgreSQL DDL. The `Product` entity shown in section 2 has those fields.

### 9.1. Creating a query with a result class

~~~java
StoredProcedureQuery query =
    em.createStoredProcedureQuery(
        "dbo.list_products_by_stock",
        Product.class
    );

query.registerStoredProcedureParameter(
    1, Integer.class, ParameterMode.IN);

query.setParameter(1, 5);

@SuppressWarnings("unchecked")
List<Product> products =
    query.getResultList();
~~~

In some providers, **getResultList()** will execute the stored procedure if it has not executed yet; to control multiple results explicitly, you can call `execute` and process the first result set per the API.

Result class `Product` requires the result set to have the columns needed for entity mapping, including ID and state required by the provider. A SELECT returning only **sku, name** is not enough to map into a full `Product` entity.

### 9.2. Entities returned from a result set can be managed

When the provider maps a result set into `Product` entities per JPA, they can become managed in the persistence context and use the identity map. This differs from a **DTO projection**, which only creates plain Java objects.

However, do not conclude just because a procedure returns `Product` that:
- Every association has been eager-fetched;
- Objects remain managed after the `EntityManager` closes;
- The stored procedure is read-only with no side effects.

Consider the transaction, mapping, and context lifecycle.

### 9.3. Do not use SELECT * arbitrarily with entity result mapping

The provider may require aliases/column names compatible with the entity mapping. If the procedure returns different column names, omits the primary key, joins multiple columns with the same name, or has differing types, mapping can fail.

Selecting columns explicitly with appropriate aliases is more maintainable:

~~~sql
SELECT
    p.id,
    p.version,
    p.sku,
    p.name,
    p.stock_quantity
FROM dbo.products p
...
~~~

When an entity adds a new persistent property, the procedure result set used to map `Product` may also need updating. This is one reason read-only reports should use DTO mapping if managed entities are not needed.

### 9.4. Do not modify entities from a result set if the procedure controls the same data independently

If a procedure both updates `Product` and returns `Product` rows while the `EntityManager` already holds a managed `Product` from earlier, the identity map and in-memory state can result in data not being refreshed as the caller expects. Clarify:
- Is the procedure read-only or does it write?
- Is there an already-managed `Product` instance before CALL?
- Do you need to flush before CALL and refresh/clear after CALL?

The transaction and stale-state sections below cover this specifically.

## 10. Mapping a result set to a DTO with @SqlResultSetMapping

In a report, a procedure may return only a few columns. Instead of forcing a mapping to the `Product` entity, we can declare **@SqlResultSetMapping** with **@ConstructorResult**.

Example DTO class:

~~~java
package com.example.inventory.dto;

public class ProductStockRow {
    private final String sku;
    private final String name;
    private final Integer stockQuantity;

    public ProductStockRow(
            String sku,
            String name,
            Integer stockQuantity) {
        this.sku = sku;
        this.name = name;
        this.stockQuantity = stockQuantity;
    }

    public String getSku() { return sku; }
    public String getName() { return name; }
    public Integer getStockQuantity() { return stockQuantity; }
}
~~~

Define the mapping on an entity metadata class:

~~~java
@SqlResultSetMapping(
    name = "ProductStockRowMapping",
    classes = @ConstructorResult(
        targetClass = ProductStockRow.class,
        columns = {
            @ColumnResult(name = "sku", type = String.class),
            @ColumnResult(name = "name", type = String.class),
            @ColumnResult(
                name = "stock_quantity",
                type = Integer.class
            )
        }
    )
)
~~~

The `ColumnResult` entries correspond to the names/aliases returned by the SQL procedure's SELECT. The constructor has **exactly three parameters in order**: `String`, `String`, `Integer`.

### 10.1. SQL Server procedure returning columns for the DTO

~~~sql
CREATE OR ALTER PROCEDURE dbo.list_product_stock_rows
    @minimum_stock INT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        sku,
        name,
        stock_quantity
    FROM dbo.products
    WHERE stock_quantity >= @minimum_stock
    ORDER BY sku;
END;
~~~

### 10.2. Creating a query using the mapping name

~~~java
StoredProcedureQuery query =
    em.createStoredProcedureQuery(
        "dbo.list_product_stock_rows",
        "ProductStockRowMapping"
    );

query.registerStoredProcedureParameter(
    1, Integer.class, ParameterMode.IN);

query.setParameter(1, 5);

@SuppressWarnings("unchecked")
List<ProductStockRow> rows = query.getResultList();
~~~

Note the overloads:
- **createStoredProcedureQuery(String procedureName, Class<?>... resultClasses)** takes result classes;
- **createStoredProcedureQuery(String procedureName, String... resultSetMappings)** takes **mapping names**, not DTO class names.

The mapping must be recognized by the provider within the persistence unit. Do not invent a name and expect the provider to discover the DTO automatically.

### 10.3. Declaring a named procedure with resultSetMappings

~~~java
@NamedStoredProcedureQuery(
    name = "Product.listStockRows",
    procedureName = "dbo.list_product_stock_rows",
    parameters = {
        @StoredProcedureParameter(
            mode = ParameterMode.IN,
            name = "minimum_stock",
            type = Integer.class
        )
    },
    resultSetMappings = {
        "ProductStockRowMapping"
    }
)
~~~

Invocation:

~~~java
StoredProcedureQuery query =
    em.createNamedStoredProcedureQuery(
        "Product.listStockRows");

query.setParameter("minimum_stock", 5);

@SuppressWarnings("unchecked")
List<ProductStockRow> rows =
    query.getResultList();
~~~

As in earlier examples, the ability to bind **named SQL Server parameters** depends on the provider/driver; if unsupported, use positional registration in a direct call or configure per provider.

### 10.4. DTOs differ from entity mapping

**ProductStockRow** is a data object without persistence identity or dirty checking. Changing `stockQuantity` in the DTO (if mutable) **does not update the products table**.

DTO mapping fits:
- Reports;
- API read models;
- Procedures returning a few fields insufficient for entity mapping;
- Dashboards;
- Integrating with legacy schemas.

### 10.5. ConstructorResult and Java versions

A Java `record` also has a canonical constructor, and many modern providers support constructor projection to records. However, when broad compatibility is prioritized, a **public class with a public constructor** as shown is an easy-to-understand choice. Regardless of class or record, the types of result columns and constructor parameters must match.

### 10.6. Multiple result mappings

A stored procedure can return multiple result sets. JPA allows declaring multiple `resultClasses`/`resultSetMappings` according to API capabilities, but **the order of result sets and how the provider applies mappings must follow a specific contract**. If a procedure returns shapes that change conditionally, mapping can become very hard to maintain; sometimes it is better to split it into two procedures with stable result set shapes.

## 11. A procedure with multiple result sets and update counts

Not every procedure has just one SELECT. A routine might:
1. UPDATE a table;
2. INSERT an audit record;
3. SELECT the affected list;
4. SELECT a status summary.

Depending on DB/driver, the caller can receive:
- One or more result sets;
- Update counts;
- Output parameters;
- Or a combination of types.

### 11.1. execute() returns a boolean to identify the first result

~~~java
boolean isResultSet = query.execute();
~~~

If `true`, the first result is presented as a result set and can be read:

~~~java
List<?> firstRows = query.getResultList();
~~~

If `false`, you can inspect the update count:

~~~java
int updated = query.getUpdateCount();
~~~

**getUpdateCount()** can return `-1` when the current result is not an update count or there are no more update counts per the API. Some JDBC drivers have mechanisms that suppress update counts (e.g., SQL Server `SET NOCOUNT ON`), so do not treat a generic update count as the guaranteed business count of updated records if the procedure does not promise that.

### 11.2. hasMoreResults() advances to the next result

Conceptual diagram:

~~~text
execute()
    |
    +-- result set? ------> getResultList()
    |                           |
    |                           v
    +-- update count? ----> getUpdateCount()
                                |
                                v
                         hasMoreResults()
                                |
                                +-- next result set?
                                +-- next update count?
                                +-- no more results
~~~

In practice, **hasMoreResults() returns true if the next result is a result set**, not simply meaning "any kind of result remains." So when it is `false`, check `getUpdateCount()` to distinguish a subsequent update count from the end of results.

### 11.3. Loop pattern for processing results

~~~java
boolean resultSet = query.execute();

while (true) {
    if (resultSet) {
        List<?> rows = query.getResultList();
        handleRows(rows);
    } else {
        int count = query.getUpdateCount();

        if (count == -1) {
            break;
        }

        handleUpdateCount(count);
    }

    resultSet = query.hasMoreResults();
}
~~~

This is an illustrative skeleton. **handleRows** and **handleUpdateCount** are application methods that need to be defined, not JPA APIs. With some drivers/providers, stored procedure and result set lifecycles require special handling; test against the target DB, especially when OUT/ref cursors also appear.

### 11.4. Do not use getSingleResult arbitrarily

If a procedure can return multiple rows or zero rows:
- **getResultList()** is suitable for lists;
- **getSingleResult()** is only appropriate when exactly one row is genuinely expected.

Do not assume "the procedure returns a scalar output" will make `getSingleResult` return that scalar. **An OUT parameter must be read with `getOutputParameterValue`**, not from a result set unless the procedure actually SELECTs that value.

### 11.5. Minimize reliance on multiple result types

Routines returning multiple result sets/update counts/OUT parameters can be harder to use portably than procedures with:
- A single scalar OUT;
- Or one result set with a fixed schema;
- Or no results and only side effects.

When you have control over designing a new interface, prefer simple, versioned, and well-documented contracts. If integrating legacy multi-result procedures, build a dedicated adapter in the DAO/repository layer with thorough integration tests.

## 12. REF_CURSOR and differences across databases

Some databases support procedures or functions returning cursors. Cursors can be represented using the **REF_CURSOR** parameter mode in JPA, though specific support is not uniform.

### 12.1. Do not equate a cursor with a SELECT result set

- In SQL Server, a procedure can return a result set directly via SELECT.
- In Oracle, a stored procedure can return a `SYS_REFCURSOR` via an OUT parameter.
- In PostgreSQL, procedures/functions/cursors have their own rules, and the JDBC driver may require a transaction or specific conditions when fetching.

Do not use `REF_CURSOR` just because a procedure returns multiple rows: identify the **database routine interface**.

### 12.2. Basic JPA shape

~~~java
StoredProcedureQuery query =
    em.createStoredProcedureQuery("find_products_cursor");

query.registerStoredProcedureParameter(
    1, void.class, ParameterMode.REF_CURSOR
);

// Continue per provider contract:
// execute, getResultList, or getOutputParameterValue.
~~~

This example is an **API pattern**, not a call that runs on every DB. An Oracle routine with a cursor OUT parameter, a PostgreSQL function returning `refcursor`, and a SQL Server SELECT result set require different calling approaches.

### 12.3. Check transactions and cursor closing

A cursor may require the transaction to remain open to fetch data. If you return an iterator/cursor outside a Spring transaction and iterate later, you can hit closed-resource errors or invalid lazy retrieval.

Service organization:
- Open an appropriate transaction/`EntityManager`;
- Execute the procedure;
- Read all needed rows or stream under a controlled provider lifecycle;
- Close resources properly;
- Return completed DTOs rather than exposing raw cursors to controllers.

### 12.4. Why is REF_CURSOR less portable?

DBs differ in:
- How cursor parameters are declared;
- Parameter positions and return types;
- SQL procedure vs function syntax;
- Transaction requirements;
- JDBC metadata;
- How providers convert cursors into List/ResultSet;
- Fetch size and lifetime.

For an application aiming to support multiple RDBMSs, build a dedicated reporting abstraction with DB-specific implementations rather than expecting a single `REF_CURSOR` registration to behave identically everywhere.

## 13. Transactions: a stored procedure is part of a unit of work

An UPDATE procedure must normally be invoked inside an appropriate transaction. Spring example:

~~~java
@Service
public class InventoryService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void adjustStock(long productId, int delta) {
        if (delta == 0) {
            throw new IllegalArgumentException(
                "delta must not be 0");
        }

        StoredProcedureQuery query =
            em.createNamedStoredProcedureQuery(
                "Product.adjustStock");

        query.setParameter("p_product_id", productId);
        query.setParameter("p_delta", delta);
        query.execute();
    }
}
~~~

Required imports:
- **org.springframework.stereotype.Service**;
- **org.springframework.transaction.annotation.Transactional**;
- **jakarta.persistence.PersistenceContext** and `EntityManager`.

With Spring-managed transactions, the method does not call **em.getTransaction().begin()** or commit when the `EntityManager` is bound to the current transaction. Spring handles the boundary when advice is actually applied.

### 13.1. Procedure success does not mean transaction commit

~~~text
@Transactional service
    |
    |-- CALL adjust_product_stock(...)
    |        UPDATE products
    |        INSERT stock_adjustments
    |
    |-- Java runs additional business logic
    |
    +-- commit succeeds → data is persisted
         or
        rollback → changes in the transaction are discarded
~~~

If CALL runs SQL successfully but a subsequent validation causes the transaction to roll back, the database does not retain uncommitted changes from that transaction.

### 13.2. Do not self-COMMIT inside a procedure when JPA manages the transaction

Some DBMSs allow transaction control inside certain procedure types under specific conditions, but this **is not arbitrarily compatible with every JDBC/JPA transaction**. In PostgreSQL, for instance, transaction control inside a procedure is restricted when `CALL` runs inside a transaction block.

If the application expects an atomic `@Transactional` service, the procedure should respect the current transaction and not terminate it itself. This condition must be agreed upon between the DB procedure author and the Java service.

### 13.3. Procedure errors and rollback

For example, the stock-adjustment procedure raises an exception if stock is insufficient. Java typically receives an error wrapped by JDBC/the provider, which may be:
- **PersistenceException**;
- **RollbackException** at commit;
- Spring **DataAccessException** or another wrapper;
- Vendor-specific SQL exception wrapped inside.

Do not catch every error and keep using the failed transaction. After an SQL error, the transaction may be marked rollback-only or be in a state where the DB cannot continue. Handle it at the service boundary, roll back, and return an appropriate business error.

### 13.4. Database constraints remain vital

Even if the service validates `delta`, the database still needs:
- `CHECK stock_quantity >= 0`;
- FK on `stock_adjustments.product_id`;
- `UNIQUE` on SKU;
- `EXECUTE` privilege on the procedure;
- Appropriate transactions and locking.

Constraints protect data when multiple apps call the procedure or direct native SQL runs. Do not rely solely on Java validation to preserve data integrity.

### 13.5. @Transactional self-invocation

In the standard Spring proxy model, a `@Transactional` method may not be advised when called from another method on the **same instance**. Therefore:

~~~java
public void runJob() {
    adjustStock(42L, -3); // May be self-invocation.
}
~~~

is not proof that `adjustStock`'s transaction annotation was applied. Ensure the call goes through a Spring proxy, use a separate bean, or use `TransactionTemplate` when appropriate.

## 14. Synchronizing the persistence context when a procedure modifies data

A crucial point about stored procedures: SQL inside a procedure can **bypass JPA's dirty checking** for existing managed entities.

### 14.1. Managed objects can become stale

~~~java
Product product = em.find(Product.class, productId);
Integer before = product.getStockQuantity(); // 20

StoredProcedureQuery query =
    em.createNamedStoredProcedureQuery(
        "Product.adjustStock");

query.setParameter("p_product_id", productId);
query.setParameter("p_delta", -3);
query.execute();

// Procedure may have written stock_quantity = 17 to the DB.
// product.getStockQuantity() is not guaranteed to become 17 automatically.
~~~

JPA does not automatically re-read every entity affected by a procedure. If you keep using the managed `Product` loaded before CALL, the object in RAM may still hold 20 and the old version.

### 14.2. Flush before a procedure if there are relevant pending changes

Suppose code modified a managed `Product` without flushing yet, and then a procedure also UPDATEs that `Product`:

~~~java
Product managed = em.find(Product.class, id);
// managed has been modified via some domain method.

em.flush(); // Write pending context changes before CALL.

callProcedure(id, -3);
~~~

**em.flush() affects the entire persistence context**, not just the current `Product`. It makes pending changes in the same transaction visible to the DB before the procedure runs, though it can also trigger SQL/constraints for other entities.

Without flushing, a late JPA flush could overwrite the procedure's changes with old state or cause an optimistic lock conflict. Depending on provider/flush mode, a query may trigger an auto-flush, but do not rely on automatic ordering when correctness depends on explicit order.

### 14.3. Refresh after a procedure if the same managed instance is needed

~~~java
Product product = em.find(Product.class, id);

// Illustrates API order within an appropriate transaction.
em.flush();
callProcedure(id, -3);

em.refresh(product);

Integer updated = product.getStockQuantity();
Long updatedVersion = product.getVersion();
~~~

**em.refresh(product)** asks to reload state from the DB into the managed instance, suitable when you need to continue using that exact `Product` reference in the current context. Before refreshing, account for pending modifications: refresh can replace unflushed entity state. Ordering therefore matters.

### 14.4. Clear then find if a fresh context is desired

~~~java
em.flush();
callProcedure(id, -3);

em.clear();

Product reloaded = em.find(Product.class, id);
~~~

After `clear`:
- All managed entities in the context are detached;
- Old `Product` references are no longer dirty-checked;
- `find` loads a managed instance for the post-clear context.

Do not put `clear` inside a shared helper without understanding its impact on other managed entities in the same transaction.

### 14.5. Procedures updating multiple tables

A period-closing routine can alter `Order`, `OrderLine`, `Account`, and `LedgerEntry`. You cannot just refresh one `Product` and assume the entire context is consistent. Choose to:
- Deliberately refresh the managed entities you need;
- Clear the context before re-reading;
- Or isolate the procedure call at a separate boundary with clear DTO/ID data flow.

Do not treat old Java objects after CALL as the absolute source of truth for newly changed data.

### 14.6. Optimistic locking with direct procedure writes

In the SQL example, the procedure increments **version** manually. If JPA holds a managed `Product` with the pre-CALL version and later tries to UPDATE it, optimistic locking can detect the version mismatch.

However, if another procedure does not update `version`, the application can lose expected conflict detection. Define an explicit contract across all write paths:
- ORM updates;
- Bulk JPQL;
- Native SQL;
- Stored procedures;
- Triggers;
- Other applications sharing the same DB.

No Java annotation automatically makes every external SQL update follow the version policy.

## 15. Spring Data JPA @Procedure

Spring Data JPA provides the **@Procedure** annotation to call stored procedures through repository methods. This is a Spring Data feature, not a standard JPA `EntityManager` method.

Example:

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Procedure(procedureName = "adjust_product_stock")
    void adjustStock(
        @Param("p_product_id") Long productId,
        @Param("p_delta") Integer delta
    );
}
~~~

Illustrative imports:
- **org.springframework.data.jpa.repository.JpaRepository**;
- **org.springframework.data.jpa.repository.query.Procedure**;
- **org.springframework.data.repository.query.Param**.

### 15.1. Calling the repository inside a service transaction

~~~java
@Service
public class InventoryService {
    private final ProductRepository repository;

    public InventoryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void adjustStock(long id, int delta) {
        repository.adjustStock(id, delta);
    }
}
~~~

The procedure call still runs inside an appropriate transaction. Handle stale managed entities if the service loaded `Product` earlier and keeps using it after CALL.

### 15.2. procedureName vs name in @Procedure

In Spring Data JPA, the declaration styles have different meanings:

~~~java
@Procedure(procedureName = "adjust_product_stock")
~~~

typically specifies the **database procedure name**, whereas:

~~~java
@Procedure(name = "Product.adjustStock")
~~~

typically references the **logical NamedStoredProcedureQuery name** declared in JPA metadata.

Check the Spring Data JPA version you are using and its corresponding annotation attribute names; do not equate either with the Java method name.

### 15.3. OUT parameters via repository

For a procedure with a single OUT parameter, Spring Data JPA can map it to the repository method's return value under appropriate configuration. With multiple OUT parameters, some patterns support returning a `Map` based on named stored procedure metadata; details depend on API/version.

Conceptual example:

~~~java
@Procedure(procedureName = "count_products_above_stock")
Long countProductsAboveStock(
    @Param("minimum_stock") Integer minimumStock
);
~~~

This example **only illustrates a single-OUT contract**; to run, the database signature and Spring Data OUT mapping must be configured properly. Do not infer from the Java signature that a procedure with no OUT that selects a result set will automatically return `Long`.

### 15.4. When to use a repository vs EntityManager?

| Case | Usually sensible choice |
|---|---|
| Simple procedure, few parameters, 1 OUT | Spring Data `@Procedure` can be concise |
| Need standard JPA without Spring dependency | `EntityManager` `StoredProcedureQuery` |
| Need complex resultSets and mappings | `EntityManager`/custom repository |
| Need multiple results/update counts | Dedicated `StoredProcedureQuery` adapter |
| Legacy integration across multiple dialects | Interface + per-DB implementations |
| Need clear contract and testability | Dedicated DAO/service rather than direct controller calls |

**@Procedure does not make database differences disappear.** SQL Server, Oracle, and PostgreSQL still have their own rules for procedure outputs and cursors.

## 16. Database portability and procedures/functions

The SQL examples above use two DBs to illustrate that **you cannot share a single procedure DDL across all DBMSs**.

### 16.1. PostgreSQL

- Supports **CREATE PROCEDURE** and **CALL**.
- **CREATE FUNCTION** has a different return model; functions are typically called via `SELECT` or the corresponding JDBC/provider mechanism.
- `REF_CURSOR` and transactions have specific rules.
- Procedures containing transaction-control statements have restrictions on how `CALL` is invoked inside a transaction block.
- Schema names, identifier casing, and OUT/INOUT semantics can differ from other DBs.

### 16.2. SQL Server

- Typically uses **CREATE OR ALTER PROCEDURE** and **@name** parameters;
- OUT parameters are declared with **OUTPUT**;
- `SELECT` inside a procedure can return a result set;
- **SET NOCOUNT ON** affects how update count messages are presented;
- The JDBC driver has specific rules for stored procedure calls and output retrieval.

### 16.3. Oracle

- Often organizes stored procedures in schemas/packages;
- Has `IN`, `OUT`, `IN OUT` parameters;
- Can use `SYS_REFCURSOR`;
- `package.procedure` names and invocation syntax may need dedicated driver/provider configuration;
- `NUMBER`/`DATE`/`TIMESTAMP` and JDBC Java types must be clearly defined.

### 16.4. MySQL/MariaDB and others

- Has its own **CREATE PROCEDURE** and **CALL** syntax;
- Supports OUT/INOUT depending on product and version;
- Certain cursor/returned result set characteristics differ from PostgreSQL/Oracle;
- The driver may require metadata privileges or special configuration to resolve parameters.

Guidance table:

| Aspect | Can use common JPA API? | Still need to verify DB/provider? |
|---|---|---|
| `createStoredProcedureQuery` | Yes | Name, routine capability |
| IN parameter registration | Yes | Type and position/name |
| OUT/INOUT | Yes | JDBC support, retrieval |
| `REF_CURSOR` | Yes in API | Strongly needed |
| `@NamedStoredProcedureQuery` | Yes | Actual procedure existence |
| Entity result mapping | Yes | Columns/types/aliases |
| SQL procedure DDL | Not portable | Mandatory |
| Internal transaction control | Not portable | Mandatory |
| Error codes/SQLState | Not uniform | Mandatory |
| Multiple result sets | Supported in API | Needs testing |

### 16.5. Stored procedures differ from database functions

PostgreSQL example:

~~~sql
CREATE OR REPLACE FUNCTION multiply_two(
    a INTEGER,
    b INTEGER
)
RETURNS INTEGER
LANGUAGE sql
AS $$
    SELECT a * b;
$$;
~~~

Called in SQL:

~~~sql
SELECT multiply_two(3, 4);
~~~

This is a **scalar-returning function**, not a procedure created with `CREATE PROCEDURE`. In Java, you can consider a native query:

~~~java
Number result = (Number) em.createNativeQuery(
    "select multiply_two(?1, ?2)"
)
.setParameter(1, 3)
.setParameter(2, 4)
.getSingleResult();
~~~

Calling functions via `StoredProcedureQuery` or JDBC `CallableStatement` can involve extension/provider-specific patterns, so do not treat a PostgreSQL function as an equivalent procedure to call with `CALL`.

## 17. Migrations, versioning, and contract control

Because procedures live in the database, a project must manage them like versioned source code.

### 17.1. Using migrations

Example layout:

~~~text
src/main/resources/db/migration/
    V1__create_products.sql
    V2__create_stock_adjustments.sql
    V3__create_adjust_product_stock_procedure.sql
~~~

The filenames illustrate Flyway conventions. If using Liquibase, structure changesets accordingly. Do not expect **hibernate.hbm2ddl.auto=update** to automatically install or update PL/pgSQL or Transact-SQL procedures.

### 17.2. Controlling schema names

If the procedure resides in the `inventory` schema:

~~~java
em.createStoredProcedureQuery(
    "inventory.adjust_product_stock"
);
~~~

A fully qualified name prevents session default-schema changes from accidentally calling a same-named object in another schema. However, quoting, case-sensitive identifiers, and schema names must match the dialect.

### 17.3. Least-privilege EXECUTE permissions

The application's database account can be granted `EXECUTE` on the procedure instead of direct write privileges on every table, depending on the security model. Still, **procedures may run with owner/definer privileges** in some DBs, so audit actual privileges and avoid dynamic SQL injection in database-side code.

JPA parameter binding keeps input values safe on the client side, **it does not guarantee the stored procedure body contains no unsafe dynamic SQL**.

### 17.4. Changing contracts during rolling deployments

Suppose app version A calls a two-parameter procedure; app version B needs three parameters. If a migration alters the procedure incompatibly, A may break while still running.

Strategies:
- Create a new procedure **adjust_product_stock_v2**;
- Keep an old wrapper during the transition phase;
- Add a default parameter if the DB supports it and it has been tested;
- Deploy migrations in a compatible order;
- Test both old and new app versions against the DB rollout plan.

### 17.5. Never accept procedure names from request data

Expose business-named service methods such as **adjustStock**, **closePeriod**, **buildReport**. Never build an endpoint where users arbitrarily choose a procedure name and JSON parameters to invoke on the DB; this breaks authorization and input validation boundaries.

## 18. Error handling and resilience

Stored procedures can fail for many reasons:
- Wrong parameter types or missing parameters;
- Missing procedure or wrong schema;
- Missing `EXECUTE` privilege;
- Data violating FK, UNIQUE, CHECK constraints;
- Deadlock or lock timeout;
- Optimistic locking/version conflict;
- Business error explicitly raised by the procedure;
- Driver/provider lacking support for OUT/cursor;
- Procedure executing long logic causing a timeout.

### 18.1. Do not swallow exceptions and report success

Wrong:

~~~java
try {
    query.execute();
} catch (RuntimeException ignored) {
    // Return HTTP 200?
}
~~~

Ignoring errors can mask a rollback-only transaction or uncommitted data. For writes, let the transaction roll back and translate the error at an appropriate boundary:

~~~java
@Transactional
public void adjustStock(long productId, int delta) {
    try {
        callAdjustStock(productId, delta);
    } catch (PersistenceException ex) {
        // May log non-sensitive error code/trace ID,
        // then rethrow so the transaction rolls back.
        throw ex;
    }
}
~~~

When you know the exact database error code representing "insufficient stock," translate it into a clear business error. Do not rely on DB/language-dependent error message strings as a long-term interface if you can use SQLSTATE/vendor codes or an OUT status contract.

### 18.2. Timeouts

A stored procedure can run for minutes. JPA query hints and JDBC statement timeouts are supported depending on the provider/driver:

~~~java
query.setHint(
    "jakarta.persistence.query.timeout",
    5000
);
~~~

The JPA hint timeout value is normally in milliseconds. However, databases/drivers/providers may handle timeouts differently; verify real behavior, rollback, and cleanup. Do not assume a timeout immediately cancels all server-side work cleanly.

### 18.3. Idempotency and retries

If a procedure applies a stock adjustment of **delta -3**, calling it twice subtracts 6. When a timeout occurs after CALL but before the response returns, the client may not know whether the transaction committed.

To retry safely, design at the business level:
- Request ID or idempotency key;
- Unique constraint on that key in the DB;
- Procedure checks the key and applies the adjustment only once;
- Store the outcome so duplicate requests return the original result;
- Transaction ensures checking/writing history/updating stock happen together.

Do not automatically retry every procedure just because the error is a timeout or deadlock, especially for operations with non-idempotent side effects.

### 18.4. Long transactions and lock contention

A procedure updating many rows can hold locks until commit. Do not call it inside a transaction that also waits on HTTP requests to other systems or unrelated CPU work. For batch jobs, consider chunking and checkpoints, though if the business requires full atomicity, you must not split the transaction arbitrarily.

## 19. Performance: procedures do not replace query design

### 19.1. One CALL per entity can create N round trips

Example:

~~~java
for (Long productId : ids) {
    callAdjustStock(productId, -1);
}
~~~

One procedure call can be faster than multiple client-side statements for **one product**, but calling it N times for N rows still incurs N round trips and overhead. For very large batches, consider a procedure accepting a set of IDs via a staging table/TVP/array depending on the DB, or set-based SQL in one routine.

### 19.2. DB set-based SQL is usually preferable

Instead of looping 10,000 UPDATEs inside a procedure, SQL can update multiple rows matching conditions in one statement if business rules allow. Use EXPLAIN/plans/statistics to inspect:
- Index scans;
- Lock waits;
- Rows affected;
- Trigger cost;
- Transaction log I/O;
- Network round trips;
- Procedure plan cache/parameter sensitivity.

**Stored procedures are not automatically faster than JPQL or JDBC batching**; results must be measured under real workloads.

### 19.3. Avoid returning excessive result rows

A SELECT procedure returning a million `Product` entities can bloat the persistence context and heap. For large exports, consider paging/cursors/streaming with proper lifecycle, DTO mapping, or a separate DB workflow. Do not read everything into a `List` if the goal is merely streaming a response.

### 19.4. Procedures returning entities can still cause N+1

If a result set maps to `Product` and code reads **p.getCategory()** on each `Product` with a LAZY association, N+1 queries can fire. That does not disappear just because the source is a stored procedure. If the report needs `categoryName`, the procedure can return a DTO containing the `categoryName` column.

### 19.5. Monitoring and tracing

In operations, monitor:
- Procedure name (do not log secrets);
- Call duration;
- Transaction ID/correlation ID if available;
- Relevant row/result counts;
- Error code/SQLSTATE;
- DB load and lock waits;
- Retry count;
- Successful/failed call metrics.

Do not log all parameters if they contain personal data, tokens, or sensitive financial details.

## 20. Integration testing procedures

**Unit tests** mocking `EntityManager` can verify code calls `register`/`setParameter`, but **do not prove the procedure actually exists or returns the right results**. Integration tests must run against a real database or a sufficiently compatible environment.

### 20.1. Preparing the test database

PostgreSQL example:
1. Run migrations creating `products`/`stock_adjustments`.
2. Run migration creating the `adjust_product_stock` procedure.
3. Insert a `Product` with `stockQuantity=20`.
4. Invoke via `EntityManager` inside a transaction.
5. Verify `products` and `stock_adjustments`.
6. Roll back/clean up per test under appropriate isolation.

If production uses SQL Server for OUT/results, test those parts on SQL Server; do not substitute H2 and assume SQL Server syntax has been verified.

### 20.2. Testing success with IN parameters

JUnit pseudocode example with a resource-local `EntityManager`:

~~~java
@Test
void adjustmentUpdatesStockAndAudit() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Long productId = findTestProductId(em, "KB-001");

        StoredProcedureQuery query =
            em.createStoredProcedureQuery(
                "adjust_product_stock");

        query.registerStoredProcedureParameter(
            1, Long.class, ParameterMode.IN);

        query.registerStoredProcedureParameter(
            2, Integer.class, ParameterMode.IN);

        query.setParameter(1, productId);
        query.setParameter(2, -3);
        query.execute();

        em.clear();

        Product reloaded =
            em.find(Product.class, productId);

        assertEquals(
            Integer.valueOf(17),
            reloaded.getStockQuantity()
        );

        Long adjustments = em.createQuery(
            """
            select count(a)
            from StockAdjustment a
            where a.product.id = :productId
            """,
            Long.class
        )
        .setParameter("productId", productId)
        .getSingleResult();

        assertEquals(1L, adjustments);

        tx.commit();
    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }
}
~~~

The example assumes a `StockAdjustment` entity mapping `stock_adjustments`, a helper `findTestProductId`, and clean fixtures. If no `StockAdjustment` entity exists yet, use an appropriate native SQL count or define that class in the project. This is an illustrative test structure, not a standalone compilable class without helpers/imports.

### 20.3. Testing insufficient stock errors

If current stock is 2, calling `delta=-3` must be rejected by the procedure:
- The transaction must not commit successfully;
- `Product` stock remains 2 after rollback;
- No new `stock_adjustments` row exists from the failed call.

Use a new transaction to verify DB state. Do not assert exact error message text if messages can vary by database/localization; prefer intentional error classification.

### 20.4. Testing rollback after CALL

Steps:
1. Begin transaction.
2. Call `adjust_product_stock` with a valid delta.
3. Verify inside the transaction if needed.
4. Roll back.
5. Open a new `EntityManager`.
6. Verify `Product` stock and history retain no uncommitted changes.

This test distinguishes **successful execution** from **successful transaction commit**.

### 20.5. Testing stale managed Product

~~~java
Product before = em.find(Product.class, id);
Integer oldStock = before.getStockQuantity();

callAdjustStock(em, id, -1);

// Do not assume before automatically updated in Java.
em.refresh(before);

assertEquals(
    Integer.valueOf(oldStock - 1),
    before.getStockQuantity()
);
~~~

Example illustrating the need for refresh. When testing on a DB with `@Version`, verify that `version` increments per the procedure contract.

### 20.6. Testing OUT parameters

With a SQL Server test container/database:
- Install procedure `count_products_above_stock`;
- Register IN/OUT;
- Execute;
- Retrieve `Long` output;
- Compare against DB count for a fixed dataset;
- Test a non-matching threshold returns 0.

### 20.7. Testing result set mapping

Install procedure `list_product_stock_rows`:
- SELECT aliases `sku`, `name`, `stock_quantity`;
- Declare `ProductStockRowMapping`;
- Call procedure with `minimum_stock`;
- Assert DTO fields and Java types;
- Test zero rows;
- Test that changing an alias in the procedure is caught by tests rather than failing in production.

### 20.8. Testing database-specific behavior

If the system uses:
- Named parameters;
- OUT/INOUT;
- `REF_CURSOR`;
- Multiple result sets;
- Default NULL arguments;
- Schema-qualified routines;
- Statement timeouts;
- Procedures inside rolling-back transactions;

then each capability must be tested with the **exact target driver/provider/DB version**. Do not simulate via unit tests and extrapolate portable behavior.

## 21. Common errors and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| Procedure not found | Wrong `procedureName`/schema or missing migration | Check DB catalog/schema and migrations |
| Named procedure not found | Wrong annotation logical name | Call `createNamedStoredProcedureQuery` with the exact `name` |
| Calling logical name as DB name | Confusing `name` and `procedureName` | Keep the two namespaces distinct |
| Wrong parameter position | Signature and registration index mismatch | Cross-check DDL, align positions |
| Wrong parameter type | Incompatible `BIGINT`/`DECIMAL`/JDBC type | Pick `Long`/`BigDecimal`/matching type |
| Driver does not bind named parameter | Provider/DB does not support names | Try positional registration per contract |
| OUT always null | Not executed, wrong mode/index, results not consumed | Check lifecycle and signature |
| `getResultList` has no data | Routine only has OUT or UPDATE | Use `getOutputParameterValue`/`getUpdateCount` |
| `execute` returns false | First result is not a result set | Do not treat `false` as an error |
| `getSingleResult` throws exception | Procedure returned 0 or multiple rows | Use `getResultList` or fix contract |
| Mapping `Product` reports missing column | Result set lacks all mapped entity fields | SELECT all required columns or use DTO |
| DTO constructor mismatch | Wrong `@ColumnResult` order/type | Align SQL aliases and constructor |
| `REF_CURSOR` does not work | Driver/provider/DB routine contract differs | Follow dialect docs and integration tests |
| Function called like a procedure | `CREATE FUNCTION` differs from `CREATE PROCEDURE` | Choose native SELECT or matching API |
| Query reports permission denied | Missing `EXECUTE` | Grant least privilege on the right schema |
| After SQL update, `Product` stays old | Managed entity is stale | Flush before, refresh/clear after |
| Optimistic lock conflict | Procedure incremented version, managed instance is old | Refresh or use a new transaction flow |
| Concurrent updates undetected | Procedure ignores `version` | Design external-write version policy |
| CALL runs but transaction rolls back | `execute` is not `commit` | Handle at the transaction boundary |
| Catch exception and continue | Transaction is already rollback-only | Roll back and use a new transaction |
| Repeated timeouts deduct stock multiple times | Non-idempotent retry | Request ID/idempotency key |
| Procedure SQL fails on another DB | DDL/call syntax differs by DBMS | Use per-DB migrations/implementations |
| Reading multiple result sets fails | Multiple results/update counts | Handle `execute`/`hasMoreResults`/`getUpdateCount` |
| Tests pass on H2 but fail in prod | Dialect/driver differs | Integration test on matching DB type |
| Procedure changes out of sync with app | Incompatible signature migration | Versioning and rollout plan |
| Arbitrary procedure call exposed | Client chooses procedure name | Expose only whitelisted business methods |
| Performance does not improve | N calls/N round trips, locks, query plan | Optimize set-based SQL and measure |

## 22. Practice exercises

The exercises focus on **declaring and creating `StoredProcedureQuery`**, registering parameters, mapping outputs, and transactions. If an exercise specifies SQL Server, do not run that SQL verbatim on PostgreSQL.

### Exercise 1. Direct procedure query creation

Given the PostgreSQL procedure:

~~~sql
adjust_product_stock(IN p_product_id BIGINT, IN p_delta INTEGER)
~~~

Write a Java method to:
- `createStoredProcedureQuery`;
- register two IN parameters positionally;
- `setParameter` with `productId=42`, `delta=-3`;
- `execute`.

Explain why **execute() == false** can still indicate success.

### Exercise 2. Named registration

Rewrite Exercise 1 using named registration for **p_product_id** and **p_delta**. When switching drivers/databases, what support conditions must be verified?

### Exercise 3. Named query annotation

Declare `@NamedStoredProcedureQuery` with:
- `name = Product.adjustStock`;
- `procedureName = adjust_product_stock`;
- two IN `StoredProcedureParameter`s.

Then use `EntityManager.createNamedStoredProcedureQuery`. Why should you not create it with **createStoredProcedureQuery("Product.adjustStock")**?

### Exercise 4. Wrong naming

A developer writes:

~~~java
em.createNamedStoredProcedureQuery(
    "adjust_product_stock"
);
~~~

while the annotation has **name="Product.adjustStock"**. Analyze the error and fix the call. If there is no annotation, which API should be used to call the procedure by DB name?

### Exercise 5. OUT mode

SQL Server procedure:

~~~sql
dbo.count_products_above_stock(
    @minimum_stock INT,
    @product_count BIGINT OUTPUT
)
~~~

Write Java code to register IN at position 1, OUT at position 2, execute, and retrieve the `Long` output. Do not use `getSingleResult` to read an OUT parameter.

### Exercise 6. INOUT

A procedure accepts an INOUT parameter `bonus_points`. Write Java code to register `ParameterMode.INOUT`, `setParameter` with an initial value, execute, and read the final value. Explain why the original `Integer` variable is not mutated automatically.

### Exercise 7. REF_CURSOR

Describe:
- How `REF_CURSOR` differs from a direct `SELECT` result set.
- Why a PostgreSQL cursor example cannot be used unchanged on SQL Server.
- How transaction/cursor lifetime affects the service.
- Which provider/driver documentation needs checking.

### Exercise 8. Product result class

A procedure only SELECTs `sku` and `name`. A developer calls:

~~~java
em.createStoredProcedureQuery(
    "list_products",
    Product.class
);
~~~

Why might mapping to `Product` fail? Write two alternatives: returning all mapped columns, or using a DTO `resultSetMapping`.

### Exercise 9. @SqlResultSetMapping DTO

Create `ProductStockRow(String sku, String name, Integer stockQuantity)` and `@SqlResultSetMapping` using `ConstructorResult`/`ColumnResult`. Write `createStoredProcedureQuery` taking the mapping name.

### Exercise 10. Constructor order error

A procedure returns columns `sku`, `stock_quantity`, `name`. The mapping lists `sku`, `name`, `stock_quantity` into a constructor with a different order. Explain when this mismatch causes a runtime error versus silently misassigned data types.

### Exercise 11. Multiple results

A procedure runs an UPDATE then SELECTs rows. Explain the meanings of the `execute` boolean, `getUpdateCount`, `getResultList`, and `hasMoreResults`. Why does `hasMoreResults=false` not necessarily mean there is no subsequent update count?

### Exercise 12. Updates outside the persistence context

Inside a transaction:

~~~java
Product p = em.find(Product.class, id);
callAdjustStock(em, id, -2);
System.out.println(p.getStockQuantity());
~~~

Why might the printed value be stale? Rewrite using `refresh` or `clear + find` and explain the difference in scope of impact.

### Exercise 13. Flush before CALL

A service modifies several managed entities without flushing, and then a procedure computes a sum or updates based on that data. Why can an explicit flush before CALL matter? Does flush affect only the modified entity or the entire persistence context?

### Exercise 14. Optimistic locking

`Product` has `@Version`. A procedure updates `stockQuantity` directly without changing `version`. Analyze the risk of lost updates and propose a version-updating contract compatible with JPA's write path.

### Exercise 15. Atomic transactions

A procedure adjusts stock and inserts into `stock_adjustments` in the same transaction. After CALL, the service throws a `RuntimeException` triggering rollback. Should either table retain committed changes? Why is successful `execute` insufficient to confirm data persistence?

### Exercise 16. Retry idempotency

A client sends a `delta=-3` request, hits a timeout, and resends. If the procedure runs twice, what can happen? Design an idempotency key and a `UNIQUE` constraint on request ID to prevent duplicate adjustments.

### Exercise 17. @Procedure in Spring Data JPA

Declare a repository method using `@Procedure(procedureName="adjust_product_stock")` and a version using `@Procedure(name="Product.adjustStock")`. Distinguish between using the DB name and the logical JPA name.

### Exercise 18. Procedure and function

A PostgreSQL routine is defined with **CREATE FUNCTION calculate_discount** and returns numeric. Should you assume it is called with `CALL` like a stored procedure? Write a native SQL SELECT call for the function via `EntityManager`.

### Exercise 19. Testing OUT parameters

Using a SQL Server test database, create a procedure counting `Product`s and verify the `Long` output equals the expected value. Why is mocking `query.getOutputParameterValue` alone insufficient to prove the DB signature is correct?

### Exercise 20. Result set mapping tests

Write an integration test for a procedure returning `ProductStockRow`. Test empty list, single row, multiple rows, NULL if schema allows, exact aliases, and exact constructor mapping.

### Exercise 21. Distinguishing multiple result types

A procedure returns:
1. An UPDATE count;
2. A ResultSet of `Product`s;
3. An OUT `status_code`.

Design a DAO adapter handling all three, specifying the order of reading results and OUT per provider without exposing `StoredProcedureQuery` directly to controllers.

### Exercise 22. EXECUTE privileges

An application has a DB account granted only `EXECUTE` on procedures, with no direct `UPDATE` rights on tables. State the benefits/limitations and the risk if the procedure body constructs dynamic SQL from unescaped input.

### Exercise 23. Backward-compatible migration

Version A of the app calls a two-parameter procedure; version B needs a third parameter. Design a rollout so running instances of version A do not break when the DB migration deploys first.

### Exercise 24. Batch optimization

A job calls a stored procedure 20,000 times to add a value to each `Product`. Propose a set-based or staging-table solution depending on the database, and explain how to measure round trips, SQL execution time, and lock contention.

### Exercise 25. Diagnosing a real-world bug

Log:

~~~text
CALL inventory.adjust_stock product=42 delta=-3
execute(): false
service returned 500 "Procedure failed"
DB row was successfully updated in transaction
~~~

Explain why the code might have misinterpreted the boolean from `execute`. Show how to distinguish result type from an actual exception, and note that the commit could still have rolled back later.

### Exercise 26. Building a safe test suite

Write an integration test plan covering:
- Procedure migration;
- Product fixtures;
- IN/OUT/result mapping;
- Stock constraint violation;
- Rollback;
- Stale managed entity;
- Version increment;
- Transaction timeout;
- `EXECUTE` privileges;
- Retry idempotency;
- Target driver/provider.

Explain why an in-memory database of a different dialect is insufficient for `REF_CURSOR` and SQL Server OUT cases.

## 23. Quick reference table

| Need | JPA API / configuration |
|---|---|
| Create direct procedure call | `em.createStoredProcedureQuery("db_procedure")` |
| Create from logical metadata name | `em.createNamedStoredProcedureQuery("Product.adjustStock")` |
| Declare logical and DB procedure names | `@NamedStoredProcedureQuery(name, procedureName, ...)` |
| Declare parameter | `@StoredProcedureParameter(mode, name, type)` |
| Register positional IN | `registerStoredProcedureParameter(1, Long.class, IN)` |
| Register positional OUT | `registerStoredProcedureParameter(2, Long.class, OUT)` |
| Bind IN/INOUT | `setParameter(index/name, value)` |
| Execute | `execute()` |
| Read OUT | `getOutputParameterValue(index/name)` |
| Read result set | `getResultList()` |
| Read single result row | `getSingleResult()` when contract guarantees it |
| Read update count | `getUpdateCount()` |
| Advance to next result | `hasMoreResults()` |
| Map entity result | `createStoredProcedureQuery(name, Product.class)` |
| Map DTO result | `@SqlResultSetMapping + @ConstructorResult` |
| Use mapping name | `createStoredProcedureQuery(name, "MappingName")` |
| Named query result mapping | `@NamedStoredProcedureQuery(resultSetMappings=...)` |
| Cursor parameter | `ParameterMode.REF_CURSOR` (per DB/provider) |
| Spring Data repository method | `@Procedure(procedureName=...)` or `@Procedure(name=...)` |
| Sync state before CALL | `em.flush()` if DB must see pending changes |
| Read new state after CALL | `em.refresh(managed)` or `em.clear()+find` |
| Commit/rollback | Service/JPA transaction boundary |
| Deploy procedure SQL | Flyway/Liquibase migrations / DB scripts |

## 24. Checklist before introducing StoredProcedureQuery to a project

1. **Is the routine a procedure or a function?** Choose the matching CALL/SELECT/API.
2. **Does the procedure already exist in the database?** Are migrations and `EXECUTE` privileges in place?
3. **Are the schema/procedure names correct?** Is a schema-qualified name needed?
4. **Are you using the JPA logical name or DB name?** Distinguish `createNamedStoredProcedureQuery` from `createStoredProcedureQuery`.
5. **Is the signature documented?** Parameter order/names/types/modes.
6. **Have you chosen named or positional registration consistently?** Does the driver support named binding?
7. **Are all IN parameters passed via `setParameter`?** Are nullable/default parameters clearly specified?
8. **Are OUT/INOUT registered with the right types?** Read after `execute` and appropriate result consumption?
9. **Does `REF_CURSOR` match the routine and provider?** Have transaction/cursor lifecycles been tested?
10. **Should the result set map to an entity or DTO?** Entity mapping needs complete columns/identity.
11. **Does `@SqlResultSetMapping` match aliases/types/constructor order?**
12. **Does the procedure return multiple result sets/update counts?** Is there an adapter handling them properly?
13. **Do you understand what `execute()`'s boolean means?** `false` is not an error.
14. **Are transaction boundaries clear?** The procedure should not self-COMMIT against business rules.
15. **Should you flush before CALL?** Pending changes in the persistence context can affect results.
16. **After CALL, could managed entities be stale?** Are refresh/clear/readback arranged properly?
17. **Is `@Version` preserved across external SQL updates?**
18. **Is atomicity guaranteed across tables the procedure updates?** Constraints and transactions?
19. **Do exceptions roll back cleanly?** Never swallow errors and continue a broken transaction.
20. **Can timeouts/retries cause double execution?** Is an idempotency key needed?
21. **Are callers restricted from picking arbitrary procedure names?** Expose only permitted business operations.
22. **Have least-privilege DB rights and dynamic SQL inside the procedure been audited?**
23. **Is there a versioned contract migration/rollback plan?** Avoid breaking running apps.
24. **Has performance been measured with real call/row volumes?** `CALL` does not optimize itself.
25. **Are there integration tests on the production-equivalent DB/driver/provider?**
26. **Are monitoring and correlation IDs in place?** Without logging sensitive data.

## 25. Summary

**Declaring and creating stored procedure queries in JPA** follows two main paths:

~~~text
1. Direct creation:
   em.createStoredProcedureQuery("db_procedure")
     → registerStoredProcedureParameter(...)
     → setParameter(...)
     → execute()
     → read output/results if any

2. Metadata declaration:
   @NamedStoredProcedureQuery(
       name = "LogicalName",
       procedureName = "db_procedure",
       parameters = ...
   )

   em.createNamedStoredProcedureQuery("LogicalName")
     → setParameter(...)
     → execute()
     → read output/results if any
~~~

Remember to distinguish **IN / OUT / INOUT / REF_CURSOR**, **OUT parameters vs result sets**, **logical JPA names vs database procedure names**, and **successful `execute` vs successful transaction `commit`**. For procedures returning data, pick the right result mapping: **entity class** when you need JPA-managed entities and have all mapped columns, or **DTO via `@SqlResultSetMapping`** when you only need a read model.

Finally, stored procedures act directly on the database, so **managed entities can become stale after CALL**. Plan **flush before, refresh or clear after** when needed, preserve transactions and optimistic locking, deploy procedures via migrations, and test thoroughly on the target database/provider. These principles turn stored procedures from hard-to-control SQL calls into **a clear, testable, and reliably operated business interface**.
