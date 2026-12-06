# Evaluating Portability Limits of Stored Procedure Calls in JPA

A **stored procedure** is a way to push part of data-processing logic down into the database management system (DBMS). In JPA applications, procedures are typically invoked via `StoredProcedureQuery`, declared via `@NamedStoredProcedureQuery`, or integrated via JDBC when specialized capabilities are required. A common misconception is:

> **JPA provides a standard API for calling stored procedures, yet that does not mean a procedure, its parameter signature, and its result-returning behavior will run unchanged across every DBMS, JDBC driver, or JPA provider.**

For example, an inventory management application has a `reserve_stock` procedure taking a product and a quantity to reserve. The application can use identical Java code to invoke the procedure across two environments. However, **the SQL creating the procedure**, **how OUT parameters are registered**, **data types**, **transactions**, **how result sets are returned**, and **error codes when out of stock** can differ.

"Portability" must therefore be evaluated at multiple levels:

1. **Java/JPA code portability:** does the code compile against standard APIs or rely on Hibernate/EclipseLink extensions?
2. **Provider and driver call portability:** are parameter names/positions, SQL types, cursors, and result-set ordering supported consistently?
3. **Stored procedure portability itself:** can the SQL/PL/SQL/T-SQL/PLpgSQL syntax, transactions, and DBMS features move to another DBMS?
4. **Business contract portability:** when switching databases, do returned results and data side effects preserve the same meaning?

This lesson presents a layer-by-layer evaluation method, standard JPA APIs, DBMS-dependent points, transactional Java examples, the adapter design pattern, a risk matrix, dependency-reduction strategies, and how to build an integration test suite for a real procedure-calling feature.

---

## 1. "Portability" has multiple levels

Suppose `InventoryService` needs to reserve 5 units of a product in stock. A planned procedure performs:

```text
reserve_stock(productId = 101, requestedQuantity = 5)
    |
    +-- Verify product exists
    +-- Check reservable quantity
    +-- Update available quantity
    +-- Record reservation history
    +-- Return status, remaining quantity
```

From Java, we want to call:

```java
StoredProcedureQuery query =
    em.createStoredProcedureQuery("reserve_stock");
```

Yet distinct levels of portability exist:

| Level | Practical question | Example issue |
| --- | --- | --- |
| **Source code** | Must Java imports/APIs change when switching providers? | `StoredProcedureQuery` is standard; native `Session.doWork(...)` is not. |
| **Mapping config** | Do providers interpret and execute it identically? | Named parameters, `REF_CURSOR`, result-set mappings. |
| **SQL/procedure** | Does the SQL procedure run on the new DBMS? | `CREATE PROCEDURE` and procedural body languages differ. |
| **Data types** | Do IN/OUT parameters convert to the right types? | `BIGINT`, `NUMERIC`, `UUID`, `TIMESTAMP WITH TIME ZONE`. |
| **Results** | Does the same call receive the same result types/sequence? | Result sets, update counts, cursors, OUT parameters. |
| **Transactions** | On rollback, do data effects undo properly? | Procedure managing its own transaction or using another connection. |
| **Errors** | Are business errors recognized identically? | Vendor error codes, `SQLSTATE`, and exception wrapping. |
| **Operations** | Can it be deployed, upgraded, and granted privileges identically? | Schema/package, execute privileges, migrations. |

Crucially, **do not grade every item under a single label of "portable" or "non-portable."** An implementation may use **standard Java APIs** while still depending entirely on **SQL Server T-SQL**.

### 1.1. Three concepts to distinguish

**API portability**

The application calls only standard Jakarta Persistence interfaces, such as:

```java
em.createStoredProcedureQuery(...);
procedure.registerStoredProcedureParameter(...);
procedure.setParameter(...);
procedure.execute();
procedure.getOutputParameterValue(...);
```

Its advantage is avoiding direct coupling to internal classes of a single provider.

**Database portability (schema and SQL portability)**

The procedure body must operate on the target DBMS. That is an entirely different problem from Java using `StoredProcedureQuery`.

**Behavioral portability**

Returned results, errors, transactions, and concurrency must preserve identical semantics when switching platforms. This is usually the hardest level: Java code may compile and the procedure may be rewritten, yet outcomes still diverge if locking behavior or affected-row calculation changes.

## 2. Dependency chain when JPA calls a stored procedure

A JPA call traverses multiple layers:

```text
+----------------------------------------------+
| Java Application / Domain / Service          |
|  - Business transactions                     |
|  - Authorization / data validation           |
|  - Calls reserveStock(...) port              |
+---------------------+------------------------+
                      |
                      v
+----------------------------------------------+
| Jakarta Persistence API                      |
|  EntityManager / StoredProcedureQuery        |
|  @NamedStoredProcedureQuery / ParameterMode  |
+---------------------+------------------------+
                      |
                      v
+----------------------------------------------+
| JPA Provider                                 |
|  Hibernate ORM, EclipseLink, ...             |
|  Translates call, binds, maps, dialect       |
+---------------------+------------------------+
                      |
                      v
+----------------------------------------------+
| JDBC Driver                                  |
|  CallableStatement, JDBC types, cursors      |
|  ResultSet, update counts, OUT parameters    |
+---------------------+------------------------+
                      |
                      v
+----------------------------------------------+
| DBMS                                         |
|  PostgreSQL / Oracle / SQL Server / MySQL ...|
|  Stored procedure, transactions, SQL dialect |
+----------------------------------------------+
```

Changing one layer can alter behavior:

- **Swapping JPA provider:** how parameters are mapped, cursor/result-set support, or SQL call syntax can differ.
- **Keeping provider, swapping JDBC driver:** OUT parameter support or timestamp types can differ.
- **Keeping Java, swapping DBMS:** the procedure body certainly needs re-verification and usually rewriting if it uses a proprietary procedural language.
- **Changing DBMS version:** SQL syntax, privileges, implicit conversions, and transaction restrictions can change.

Therefore, when stating "this procedure call is portable," always specify **portable across which versions of which layers**.

## 3. What does JPA standardize?

Jakarta Persistence provides common building blocks for stored procedure calls.

### 3.1. Creating the call

```java
StoredProcedureQuery procedure =
    em.createStoredProcedureQuery("reserve_stock");
```

The name `reserve_stock` identifies the routine the provider will call. This API is standard JPA, yet **routine names, schemas/packages, and name resolution** remain database/provider concerns.

### 3.2. Registering parameters

```java
procedure.registerStoredProcedureParameter(
    1,
    Long.class,
    ParameterMode.IN
);

procedure.registerStoredProcedureParameter(
    2,
    Integer.class,
    ParameterMode.IN
);

procedure.registerStoredProcedureParameter(
    3,
    Integer.class,
    ParameterMode.OUT
);
```

JPA provides `IN`, `OUT`, `INOUT`, and `REF_CURSOR` modes. This does not mean every SQL type and every cursor form is supported identically by all drivers.

### 3.3. Binding and executing

```java
procedure.setParameter(1, 101L);
procedure.setParameter(2, 5);

boolean firstIsResultSet = procedure.execute();
```

`execute()` returns a Boolean reflecting the **type of the first result**, not business "success/failure."

### 3.4. Reading results

```java
if (firstIsResultSet) {
    List<?> rows = procedure.getResultList();
} else {
    int count = procedure.getUpdateCount();
}
```

When multiple result segments exist, `hasMoreResults()` advances to the next segment. OUT parameters are read via `getOutputParameterValue(...)`.

### 3.5. Metadata on entities

```java
@NamedStoredProcedureQuery(
    name = "Inventory.reserveStock",
    procedureName = "reserve_stock",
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
```

This annotation must be placed in a JPA-permitted location, typically on a managed entity. It standardizes how **calls are declared in Java**, not the contents of `reserve_stock` inside the DBMS.

### 3.6. Mapping returned data

JPA provides overloads:

```java
em.createStoredProcedureQuery(
    "find_recent_orders",
    OrderEntity.class
);
```

or:

```java
em.createStoredProcedureQuery(
    "find_recent_orders",
    "OrderSummaryMapping"
);
```

With a properly declared `@SqlResultSetMapping`, the provider can map rows to entities, scalars, or constructor results. Still, multiple result sets with differing structures are a different problem from a single result set.

## 4. What does JPA NOT standardize?

The existence of `StoredProcedureQuery` **does not standardize** the following details:

| Item | Why it cannot be assumed identical |
| --- | --- |
| `CREATE PROCEDURE` syntax | Each DBMS has its own procedural language and syntax. |
| Underlying routine call syntax | `CALL`, `EXEC`, PL/SQL blocks, and function calls follow different rules. |
| Procedure vs function | A routine returning a table/value may be a function on one DBMS and a result-set procedure on another. |
| Actual named parameter binding | Drivers/providers may require specific metadata, names, and quoting. |
| `OUT`/`INOUT` value conversion | Supported SQL types and Java wrappers can differ. |
| `REF_CURSOR` | Depends on DBMS, driver, and provider. |
| Multiple result sets | How they are emitted and read can differ widely. |
| Update counts | Affected by DBMS policies, triggers, and drivers. |
| Arrays, JSON, XML, UUID, record/composite types | No single uniform stored-procedure parameter mapping across all systems. |
| Transaction management inside procedure body | DBMSs have distinct rules for COMMIT, ROLLBACK, savepoints, and implicit commits. |
| Isolation, locking, deadlocks | Mechanisms and error reporting differ. |
| Vendor `SQLSTATE`/error codes | Never use a raw vendor number as a cross-DBMS contract. |
| Execution privileges and search paths | Schemas, packages, user ownership, and definer/invoker contexts differ. |
| Optimization, plan caching, timeouts | Providers/drivers/databases have distinct characteristics. |

### 4.1. Key conclusion

**A syntactically valid JPA call does not guarantee that the routine exists or behaves identically on a new database.**

This is a foundational limitation system designers must accept before placing critical business logic inside stored procedures.

## 5. Comparing several common DBMSs

Popular DBMSs all support procedures/routines, yet differ significantly.

| DBMS | Notable procedural language / features | What to verify when calling via JPA |
| --- | --- | --- |
| **PostgreSQL** | PL/pgSQL; `CREATE FUNCTION` and `CREATE PROCEDURE` | Distinguish row-returning functions from procedures; `CALL`, OUT arguments, `refcursor`, transaction restrictions per version/driver. |
| **Oracle Database** | PL/SQL; procedures, functions, packages | Package-qualified names, `REF CURSOR`, Oracle types, OUT and cursor registration. |
| **Microsoft SQL Server** | T-SQL; `CREATE PROCEDURE` and `EXEC` | Multiple result sets, row-count messages, `SET NOCOUNT`, output parameters, driver behavior. |
| **MySQL** | Stored routines; `CREATE PROCEDURE` and `CALL` | `IN`/`OUT`/`INOUT`, result sets and driver handling, client delimiter used in deployment scripts. |

This table helps **frame test questions**, not promise fixed features or limitations for every product version.

### 5.1. PostgreSQL: procedures differ from functions

PostgreSQL has functions usable inside queries:

```sql
SELECT * FROM find_recent_orders(101);
```

and procedures invoked with:

```sql
CALL reserve_stock(101, 5, NULL);
```

The snippets above **only illustrate the difference between function and procedure invocations**, not runnable signatures of pre-defined routines. Argument counts, OUT parameters, and client/provider requirements vary by PostgreSQL version.

If a PostgreSQL routine returns rows via `RETURNS TABLE`, querying with `SELECT * FROM function(...)` may fit better than JPA `StoredProcedureQuery`. Do not assume JPA calls table-returning functions indistinguishably from procedures.

### 5.2. Oracle: PL/SQL and packages

An API may live inside a package:

```text
INVENTORY_API.RESERVE_STOCK
```

Calls can involve package/owner resolution and `REF CURSOR` parameters. Declaration syntax and how the driver surfaces cursors to Java differ from a SQL Server procedure returning two `SELECT`s.

If you only tested a routine with no OUT/cursor parameters, do not conclude all Oracle routines are portable.

### 5.3. SQL Server: outputs and multiple result sets

T-SQL commonly executes procedures via `EXEC`:

```sql
EXEC dbo.usp_reserve_stock
    @ProductId = 101,
    @Quantity = 5,
    @StatusCode = @outputCode OUTPUT;
```

This is conceptual; `@outputCode` must be declared in a real T-SQL batch. Java/JPA does not need to build an `EXEC` string by concatenating inputs when `StoredProcedureQuery` supports proper parameter binding.

SQL Server can return **multiple result sets** from multiple `SELECT` statements. Update-count messages and `SET NOCOUNT` affect which segments the application observes.

### 5.4. MySQL: `CALL` and script delimiters

MySQL uses `CALL` for procedures, e.g.:

```sql
CALL reserve_stock(101, 5, @status_code);
```

Creating a routine typically uses `DELIMITER` in **client scripts** when the procedure body contains multiple SQL statements. `DELIMITER` is a SQL client tool directive, not portable SQL to send verbatim over JDBC.

Thus migration files for two DBMSs must also be maintained separately, even if Java code invokes a single abstraction.

## 6. Business example: `reserve_stock` with a minimal contract

To evaluate portability realistically, first write a **SQL-dialect-independent business contract**.

### 6.1. Data

Suppose the system has:

```sql
-- Illustrative DDL; not guaranteed to run verbatim on every DBMS.
CREATE TABLE inventory_balance (
    product_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL,
    reserved_quantity INTEGER NOT NULL,
    version BIGINT NOT NULL
);
```

A product has:

```text
product_id = 101
available_quantity = 12
reserved_quantity = 4
```

Reserving 5 more units successfully yields:

```text
available_quantity = 7
reserved_quantity = 9
```

If 20 units are requested, the procedure must reject it without violating data invariants.

### 6.2. Defining a DBMS-independent contract

```text
Routine:
    reserve_stock

Inputs:
    productId       BIGINT
    requestedAmount INTEGER

Output:
    statusCode      INTEGER

Meaning:
    0 = RESERVED
    1 = PRODUCT_NOT_FOUND
    2 = INSUFFICIENT_STOCK
    3 = INVALID_QUANTITY

Atomicity:
    On business failure, inventory does not change.
    On success, available decreases and reserved increases in the same transaction.

Concurrency:
    Two concurrent transactions must never produce negative availableQuantity.

Side effects:
    Do not emit HTTP/email directly from the routine.
```

This is an **application-defined contract**. These status codes are not JPA/SQL standards; their strength is that they can be reproduced when implementing distinct routines for each DBMS.

### 6.3. Relative portability of the contract

| Component | Relative portability | Reason |
| --- | --- | --- |
| Two IN parameters (`Long` and `Integer`) | Relatively high | Basic numeric types are widely supported, though type conversion still needs verification. |
| One OUT `Integer` | Medium | Driver/provider must support proper registration and retrieval. |
| Status codes 0/1/2/3 | High at domain level | Defined by the application; each procedure must adhere to them. |
| Atomic quantity UPDATE | Medium | Many DBMSs can do it, though locking/condition behavior needs verification. |
| Procedure body written once, run on all DBMSs | Low | Procedural languages and SQL dialects differ. |
| Application-coordinated transaction | Common contract possible | Avoid database-specific transaction control inside the procedure. |

**Designing a small contract with standard data types reduces migration effort**, yet does not turn the procedure definition into portable SQL.

## 7. Calling the minimal contract with `StoredProcedureQuery`

Suppose each DBMS has the matching routine installed with three positional parameters:

```text
1. productId       IN  BIGINT
2. requestedAmount IN  INTEGER
3. statusCode      OUT INTEGER
```

Java using Jakarta Persistence:

```java
package com.example.inventory;

import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;

public final class InventoryProcedureCaller {

    public int reserveStock(
            EntityManager em,
            long productId,
            int requestedAmount) {

        StoredProcedureQuery sp =
            em.createStoredProcedureQuery("reserve_stock");

        sp.registerStoredProcedureParameter(
            1, Long.class, ParameterMode.IN
        );
        sp.registerStoredProcedureParameter(
            2, Integer.class, ParameterMode.IN
        );
        sp.registerStoredProcedureParameter(
            3, Integer.class, ParameterMode.OUT
        );

        sp.setParameter(1, productId);
        sp.setParameter(2, requestedAmount);

        boolean resultSet = sp.execute();

        // Traverse result sets/update counts if the driver
        // exposes them before reading the OUT parameter.
        while (true) {
            if (resultSet) {
                sp.getResultList();
            } else {
                int count = sp.getUpdateCount();
                if (count == -1) {
                    break;
                }
            }

            resultSet = sp.hasMoreResults();
        }

        Object value = sp.getOutputParameterValue(3);

        if (!(value instanceof Number number)) {
            throw new IllegalStateException(
                "reserve_stock returned invalid status"
            );
        }

        return number.intValue();
    }
}
```

This code uses no Hibernate-specific API. However, it is **portable only if** the target provider/driver/DBMS actually supports this signature and OUT-return mechanism.

### 7.1. Why choose positional registration?

```java
sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
```

often keeps the call contract independent of **SQL parameter names** across dialects—one DBMS may name it `p_product_id`, another `@ProductId`. Yet it introduces another dependency: **parameter order** must be preserved strictly when creating the routine on each DBMS.

Positional registration is not magic guaranteeing every driver works; it simply reduces one axis of coupling when the contract is small and order is tightly managed.

### 7.2. Why still iterate results when the contract only needs OUT?

Some providers/drivers require consuming all segments emitted by a stored procedure before reading OUT parameters. If the routine only returns OUT and emits no result sets/update counts, the loop terminates immediately.

The more portable design is **reading/consuming results in order**, rather than assuming no other segments exist or that OUT is always readable right after `execute()`.

In high-assurance projects, routines can be written to **emit no uncontracted result sets** and configured to suppress row-count messages per DBMS. Even so, verify the exact driver/provider behavior.

### 7.3. Calling inside a transaction

Java SE example using a `RESOURCE_LOCAL` persistence unit:

```java
EntityManager em = emf.createEntityManager();

try {
    var tx = em.getTransaction();

    tx.begin();
    try {
        int code = new InventoryProcedureCaller()
            .reserveStock(em, 101L, 5);

        if (code != 0) {
            // Application rule: do not commit a rejected
            // business operation.
            tx.rollback();

            throw new IllegalStateException(
                "Reservation rejected, code=" + code
            );
        }

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackEx) {
                ex.addSuppressed(rollbackEx);
            }
        }
        throw ex;
    }
} finally {
    em.close();
}
```

Here the application **controls the transaction**; the Java call does not guarantee the routine has no internal commit/rollback statements. That condition must be verified inside each DBMS's procedure body.

With container-managed Spring/JTA `EntityManager`s, **do not call `em.getTransaction().begin()`**; transaction boundaries are declared and managed at the framework layer.

### 7.4. Never use status code as a substitute for commit confirmation

If OUT returns `0 = RESERVED` yet `commit()` fails, never report "reservation completed." The OUT value describes the procedure execution result **within the in-flight transaction**. Commit is what confirms persistence succeeded.

## 8. Named parameters vs positional parameters

JPA allows registration by name or position where supported.

### 8.1. By name

```java
sp.registerStoredProcedureParameter(
    "productId",
    Long.class,
    ParameterMode.IN
);

sp.registerStoredProcedureParameter(
    "requestedAmount",
    Integer.class,
    ParameterMode.IN
);

sp.registerStoredProcedureParameter(
    "statusCode",
    Integer.class,
    ParameterMode.OUT
);

sp.setParameter("productId", 101L);
sp.setParameter("requestedAmount", 5);
```

Advantages:

- Readable code.
- Harder to confuse `1` with `2`.
- Clearer contract when procedures have many parameters.

However, at integration time you must check:

- Does the JPA name match the name known to the provider/driver?
- Is the DBMS case-sensitive or does it require quoting?
- Does the driver supply parameter-name metadata?
- Do names carry `@`, `:`, or schema/package-specific conventions?
- Does the provider/dialect support named registration reliably?

**A feature existing in the API does not guarantee every provider/driver/database combo supports it fully.**

### 8.2. By position

```java
sp.registerStoredProcedureParameter(1, Long.class, ParameterMode.IN);
sp.registerStoredProcedureParameter(2, Integer.class, ParameterMode.IN);
sp.registerStoredProcedureParameter(3, Integer.class, ParameterMode.OUT);
```

Advantages:

- Does not depend on database parameter names.
- Can suit drivers/providers with flaky named-parameter support.
- Simple to define for small contracts.

Risks:

- Reordering parameters in the DBMS causes wrong Java calls.
- Procedures with optional/default parameters or differing OUT positions may need special handling.
- Function/cursor signatures may not align with procedure signatures.

**Do not mix names and positions arbitrarily** in the same call without confirming provider rules.

### 8.3. Design rules

If the system genuinely needs multi-DBMS support:

1. Document the parameter contract clearly in code and migrations.
2. Pick **one consistent convention** per adapter.
3. Keep the service layer unaware whether a routine uses `"p_id"` or `"@Id"`.
4. Re-test signatures after every routine/driver version upgrade.
5. If one DBMS needs different registration, isolate that difference inside its adapter.

## 9. `IN`, `OUT`, and `INOUT`: data type differences

`ParameterMode` is standard JPA:

```java
ParameterMode.IN
ParameterMode.OUT
ParameterMode.INOUT
ParameterMode.REF_CURSOR
```

Yet modes do not automatically solve every type conversion.

### 9.1. `IN`

Value from Java down to the database:

```java
sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.setParameter(1, 101L);
```

Verify mapping of `Long` to `BIGINT` or a compatible numeric type, especially if a DBMS uses generic numeric types.

### 9.2. `OUT`

Declaration:

```java
sp.registerStoredProcedureParameter(
    2, Integer.class, ParameterMode.OUT
);
```

Retrieval:

```java
Object output = sp.getOutputParameterValue(2);
```

If the procedure can return `NULL`, handle null. If the driver returns a different numeric class, inspect the contract/provider rather than casting blindly.

### 9.3. `INOUT`

```java
sp.registerStoredProcedureParameter(
    3, BigDecimal.class, ParameterMode.INOUT
);

sp.setParameter(
    3,
    new BigDecimal("100.00")
);
```

After execution:

```java
Object adjusted = sp.getOutputParameterValue(3);
```

`INOUT` requires both input binding and output retrieval. How the DBMS defines `INOUT` and updates values must remain consistent inside the procedure.

### 9.4. Nulls and default parameters

Some routines have default values in their SQL signature. Do not assume that:

```java
sp.setParameter(2, null);
```

is equivalent to **omitting the parameter** so the database uses its default value.

The two cases can differ:

- **Passing explicit null:** the procedure receives a `NULL` and may handle it specially.
- **Omitting the parameter:** the DBMS may choose the default if the call/syntax supports it.

Because JPA/the provider constructs a call matching a specific signature, omitting a parameter with a default must be tested per database. If the API needs consistent defaults across DBMSs, it is usually easier to **compute defaults in Java** or specify them explicitly in the routine contract.

## 10. Data types: portable vs non-portable scope

Simple data types do not imply *all conversions are automatic*.

| Java / domain type | Common stored procedure parameter | Portability risk |
| --- | --- | --- |
| `Integer`/`Long` | INTEGER/BIGINT/NUMBER | Low to medium; check range, precision. |
| `BigDecimal` | DECIMAL/NUMERIC/NUMBER | Medium; scale/rounding and driver conversion. |
| `String` | VARCHAR/NVARCHAR/TEXT | Medium; Unicode/collation/length. |
| `Boolean` | BOOLEAN/BIT/NUMBER(1)/CHAR | Medium to high; representations differ. |
| `LocalDate` | DATE | Medium; provider/JDBC support. |
| `LocalDateTime` | TIMESTAMP/DATETIME2 | Medium; no timezone in `LocalDateTime`. |
| `OffsetDateTime` | TIMESTAMP WITH TIME ZONE and variants | Higher; timezone semantics differ. |
| `byte[]` | BLOB/VARBINARY | Medium; stream/size/resource handling. |
| `UUID` | UUID/UNIQUEIDENTIFIER/RAW/CHAR | Higher if binary/native mapping is expected. |
| Arrays/collections | SQL ARRAY/table-valued parameters | High; heavy DBMS/driver extensions. |
| JSON/XML | JSON/JSONB/XML/NVARCHAR/CLOB | High; native types and operators differ. |
| Composite/record/STRUCT | UDT/record/STRUCT | High; usually requires dedicated adapter. |
| Cursor | REF CURSOR/driver-specific handle | High; heavily DBMS/provider-dependent. |

### 10.1. Money and `BigDecimal`

Suppose a business operation must return a post-discount fee:

```text
amount = 123456.78
```

Java should use `BigDecimal` instead of `double` for exact currency math.

Still, verify:

- Does the SQL type have sufficient precision/scale?
- At which step does the procedure round?
- Does the provider/driver return `BigDecimal` or another wrapper?
- If `amount` overflows, where is the error raised?

Keeping the same Java class does not guarantee identical rounding rules across every DBMS.

### 10.2. Timestamps, timezones, and precision

`LocalDateTime` **contains no timezone**. If a procedure uses `CURRENT_TIMESTAMP` on each DBMS and compares it against local-time data, differences in session timezone or timestamp precision can change outcomes.

If the system needs an absolute point in time, specify clearly:

- The Java type.
- The SQL type per DBMS.
- UTC/timezone conversion rules.
- Second/millisecond/microsecond precision.
- How intervals are defined, e.g., `[from, to)`.

This is a **behavioral portability** problem, not just parameter binding.

### 10.3. Enums

If Java has:

```java
enum ReservationStatus {
    RESERVED,
    NOT_FOUND,
    OUT_OF_STOCK
}
```

DBMSs may store enums as strings, smallints, or native enum types. For cross-DBMS routines, prefer an explicit status-code contract converted in the adapter/domain rather than assuming providers bind Java enums straight to vendor SQL enums.

### 10.4. Collections and table-valued parameters

SQL Server has **table-valued parameters**; PostgreSQL has **array types** and set-accepting mechanisms; Oracle has **collection/UDT types**. They solve passing many IDs, yet **there is no single stored-procedure parameter form supported identically by standard `StoredProcedureQuery` across all databases**.

If you need to bulk-process 100,000 IDs, do not try forcing a `List<Long>` into `setParameter()` and calling it portable. Options include:

- A staging table with a batch key.
- Appropriate batch/JDBC statements.
- Vendor-specific parameter types inside a vendor adapter.
- Bulk insert followed by a procedure processing the batch ID.

Which option works best depends on data size, transactions, and infrastructure.

## 11. Procedures vs functions: an important boundary

DBMSs do not standardize the distinction uniformly:

- **Procedure:** called to perform an action; can have OUT parameters or result sets.
- **Function:** has a return value; in some DBMSs can return tables, cursors, or composite values.

Business example:

```text
get_customer_discount(customerId) -> decimal
```

On one DBMS it may be written as a numeric-returning function. On another DBMS it may be a procedure with an OUT parameter.

### 11.1. Why not treat them as strictly equivalent?

Caller syntax differs:

```sql
SELECT get_customer_discount(101);
```

versus:

```text
CALL get_customer_discount(101, OUT discount)
```

A provider may support function calls via native queries or dialect-specific mechanisms; **`StoredProcedureQuery` is not a universal abstraction for every kind of SQL function in every context**.

### 11.2. Design around business operations, not SQL shape

The domain-facing API can be:

```java
BigDecimal calculateDiscount(long customerId);
```

The PostgreSQL adapter can use a `SELECT` function call; the SQL Server adapter can use another call mechanism; another adapter can use a JPA query or Java logic.

**Keeping the Java contract independent of whether the DBMS implements it as a function or a procedure** preserves portability at the application layer.

## 12. `REF_CURSOR`: standard in the API, heavily dependent at runtime

`ParameterMode.REF_CURSOR` exists in the JPA API. However, **actual support for cursor outputs** depends on the DBMS and driver.

An illustrative mode declaration:

```java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("list_open_orders");

sp.registerStoredProcedureParameter(
    1,
    void.class,
    ParameterMode.REF_CURSOR
);
```

This is an **API illustration**, not a call runnable across every DBMS: routine name, cursor position, registered class, access rights, and result-set retrieval depend on the provider/database.

### 12.1. Why is `REF_CURSOR` hard to port?

Across different DBMSs, you can encounter:

- Cursors assigned via an OUT parameter.
- Cursors scoped to the transaction lifetime.
- Procedures returning `SELECT` result sets directly without an OUT cursor.
- Table-returning functions queried via `SELECT`.
- Drivers requiring JDBC-specific types or special parameters.
- Providers supporting only certain cursor/result-mapping combinations.

Therefore, **"JPA has `REF_CURSOR`" is insufficient to conclude an application can switch between Oracle, PostgreSQL, and SQL Server without modifying integration code.**

### 12.2. How to reduce coupling

If the application simply needs a list of rows over a straightforward schema, consider:

- Direct JPQL/Criteria queries instead of procedures.
- Native `SELECT` with DTOs/`@SqlResultSetMapping`.
- A DBMS-specific adapter that consumes the cursor and returns `List<OrderSummary>`.
- Standardizing JSON/DTO contracts at the application layer without letting cursor objects leak into services/controllers.

If `REF_CURSOR` is still used, put it in the **high-portability-risk list** and write integration tests for each target DBMS/provider/version.

## 13. Multiple result sets and update counts

A procedure may perform:

```text
UPDATE -> result set #1 -> UPDATE -> result set #2
```

JPA offers:

```java
boolean isResultSet = sp.execute();

while (true) {
    if (isResultSet) {
        List<?> rows = sp.getResultList();
        // Process current result set.
    } else {
        int count = sp.getUpdateCount();
        if (count == -1) {
            break;
        }
        // Process current update count, including count = 0.
    }

    isResultSet = sp.hasMoreResults();
}
```

This is the standard pattern for traversing result segments exposed by the provider.

### 13.1. `execute()`'s Boolean is not a business status

If `sp.execute()` returns `false`, that **does not mean the procedure failed**. The first result may be an update count or there may be no result set.

### 13.2. `hasMoreResults()` returning `false` does not always mean the end

`hasMoreResults()` advances to the next segment. It returns `false` if the next segment **is not a result set**; in that case call `getUpdateCount()`. Only when there is no result set and the update count is `-1` does the loop terminate.

### 13.3. Update count 0 is still a result

An `UPDATE` affecting zero rows can return update count `0`. If code writes:

```java
if (count <= 0) break;
```

subsequent result sets may be skipped. Use the exact `-1` sentinel.

### 13.4. Why is portability limited?

- SQL Server can emit multiple result sets and row-count messages.
- Another DBMS/provider may use an OUT cursor instead of direct `SELECT` result sets.
- Drivers may surface or suppress certain update counts.
- Mapping multiple result sets can depend on the provider and routine signature.
- Retrieving OUT parameters may require consuming all prior result segments first.

**Designing a routine returning "the second result set is the audit list" requires integration tests with the real driver/provider.** Never rely on Java mocks to verify the sequence emitted by a DBMS.

## 14. Update counts are not a universal business contract

Suppose a routine runs:

```text
UPDATE inventory       -> 1
INSERT reservation_log -> 1
UPDATE batch_summary   -> 1
```

Total update counts equal 3, yet only **one product was reserved**.

Therefore, do not write:

```java
int businessAffected = count1 + count2 + count3;
```

when each count belongs to a different table.

### 14.1. SQL Server `SET NOCOUNT`

In T-SQL:

```sql
SET NOCOUNT ON;
```

suppresses row-count messages. That **does not stop `UPDATE`s from running**; it changes the row-count information sent to the client.

For the exact same routine, toggling `NOCOUNT` or adding a trigger can alter the number of update counts surfaced by the driver.

### 14.2. Contract recommendation

If business logic needs a specific count, define an OUT parameter:

```text
AffectedInventoryRows OUT INTEGER
```

or an explicit result set:

```text
status_code | affected_inventory_rows
------------+------------------------
0           | 1
```

The goal is **defining the semantic meaning of output data**, not relying on the number of statements inside the procedure body.

## 15. `@SqlResultSetMapping`: API-portable, SQL-shape-dependent

Suppose a routine returns columns:

```text
order_id | customer_name | total_amount
```

JPA can use `@SqlResultSetMapping` to map to a DTO:

```java
@SqlResultSetMapping(
    name = "OrderSummaryMapping",
    classes = @ConstructorResult(
        targetClass = OrderSummary.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "customer_name", type = String.class),
            @ColumnResult(name = "total_amount", type = BigDecimal.class)
        }
    )
)
```

The annotation must be placed in a valid JPA metadata location, e.g., on a managed entity. `OrderSummary` needs a matching constructor. The snippet above is a **fragment**, not a standalone Java class.

### 15.1. What is standardized?

- JPA mapping metadata syntax.
- Semantics of entity, column, and constructor mappings in the API.
- Creating queries using mapping names.

### 15.2. What still needs checking?

- Does the routine return **exactly those three columns** and aliases?
- Does the DBMS alter alias casing or quoting?
- Does the returned `NUMERIC` type convert compatibly to `BigDecimal`?
- Does the provider convert `BIGINT` properly to `Long`?
- Do two result sets apply two different mappings in the right order?
- Does a new DBMS emit an extra informational column or change aliases?

A syntactically valid mapping can still fail or return bad data when switching routines or SQL dialects.

### 15.3. Do not map partial reporting rows to a managed entity

If a `SELECT` returns only `order_id` and `total_amount`, forcing it into a complete managed `OrderEntity` may miss required columns or misrepresent entity state. DTOs usually fit reporting/aggregation result sets better.

## 16. `NamedStoredProcedureQuery`: unifies metadata, not SQL

Example:

```java
@NamedStoredProcedureQuery(
    name = "Inventory.reserve",
    procedureName = "reserve_stock",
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
```

The application can call:

```java
StoredProcedureQuery sp =
    em.createNamedStoredProcedureQuery("Inventory.reserve");
```

Yet on a new DBMS, the `reserve_stock` routine must still:

- Be deployed and granted privileges.
- Have exact parameter order/types.
- Return status codes per contract.
- Apply proper transaction/locking behavior.
- Return OUT/result sets in a way the provider supports.

**`NamedStoredProcedureQuery` reduces duplication of call metadata; it does not turn the routine body into portable SQL.**

### 16.1. Versioning the contract

If the signature changes:

```text
V1: reserve_stock(productId, qty, statusCode OUT)
V2: reserve_stock(tenantId, productId, qty, statusCode OUT)
```

every adapter must be updated alongside the migration. For rolling upgrades, `reserve_stock_v1` and `reserve_stock_v2` may need to coexist until all nodes update.

Never reorder positional parameters without versioning. That causes severe runtime data-corruption bugs if two parameters share numeric types.

## 17. Transaction semantics are a major portability limit

A stored procedure can execute:

- `SELECT`.
- `INSERT`/`UPDATE`/`DELETE`.
- Row/table locks.
- Temporary tables.
- Dynamic SQL.
- Calls to other routines.
- Internal transaction control attempts.

Portability depends on how these actions interact with the application's transaction.

### 17.1. JPA-managed transactions

In Java SE:

```java
EntityTransaction tx = em.getTransaction();

tx.begin();
try {
    // Call stored procedure.
    tx.commit();
} catch (RuntimeException e) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw e;
}
```

This is the `RESOURCE_LOCAL` model.

In Spring/JTA:

```java
@Transactional
public ReservationResult reserve(...) {
    // Call procedure using EntityManager.
}
```

The framework/container transaction manager coordinates commit/rollback. Do not call `getTransaction().begin()` on a JTA `EntityManager`.

### 17.2. Procedures with internal `COMMIT`

If a routine executes `COMMIT` inside its body, rules depend on the DBMS and call context:

- Some DBMSs allow it in certain contexts and forbid it in others.
- Some routines/functions cannot control transactions at all.
- Implicit transactions or DDL causing implicit commits may exist.
- Exception handling may roll back one statement while keeping the transaction alive, or put the transaction into an uncommittable state.

**You cannot assume a SQL procedure containing `COMMIT` behaves identically when called from JPA across all DBMSs.**

For portability, usually **let the application/transaction manager own the transaction boundary**, avoiding vendor-specific transaction control inside routines unless truly required and thoroughly tested.

### 17.3. Flush before calling

Suppose the application modifies a managed entity:

```java
InventoryBalance balance =
    em.find(InventoryBalance.class, 101L);

balance.setAvailableQuantity(12);

// Routine needs to see new state within the transaction:
em.flush();

callReserveStock(em, 101L, 5);
```

`flush()` synchronizes pending JPA changes to the database **without committing**. If the routine immediately reads the table, proactive flushing ensures it sees the state required by the business flow.

Do not rely on an assumption that every provider auto-flushes on the exact same schedule before **every** stored procedure call, especially under different query hints or flush modes.

### 17.4. Stale state after calling

If a routine updates a table directly, an already-loaded managed entity does not update its Java fields automatically:

```java
InventoryBalance b =
    em.find(InventoryBalance.class, 101L);

callReserveStock(em, 101L, 5);

// b.getAvailableQuantity() may hold stale state.
```

You may need:

```java
em.refresh(b);
```

or a fresh `EntityManager`/persistence context for the next read step. Remember that `refresh` can overwrite unsynchronized changes and `clear` detaches all managed entities. Design around the transaction flow rather than calling either blindly.

### 17.5. Locking and isolation

A buggy reservation algorithm:

```text
SELECT available
if available >= qty:
    UPDATE available = available - qty
```

suffers from a race condition between two transactions without proper locking or atomic conditions.

One database-side approach:

```sql
UPDATE inventory_balance
SET available_quantity = available_quantity - :qty,
    reserved_quantity = reserved_quantity + :qty
WHERE product_id = :id
  AND available_quantity >= :qty;
```

The SQL above illustrates the bind pattern of a query, **not something to copy-paste verbatim into every SQL procedure**. The routine must inspect affected rows and return status per the domain contract.

Whether using Oracle, PostgreSQL, or SQL Server, verify that the algorithm prevents **lost updates and negative stock**, not merely that Java receives an OUT code.

## 18. Exceptions and error codes are not automatically portable

A routine can raise errors:

- Product does not exist.
- Insufficient stock.
- Unique constraint violation.
- Deadlock.
- Lock timeout.
- Data type conversion error.
- `EXECUTE` permission denied.
- Procedure does not exist.
- Database connection lost.

The JPA provider may wrap them into `PersistenceException` or a related exception. The root cause may be an `SQLException` with an `SQLState` and vendor-specific error code.

### 18.1. Do not compare vendor codes in domain services

Avoid hard-coding in business logic:

```java
if (sqlException.getErrorCode() == 2627) {
    // Logic applying only to one SQL Server error code.
}
```

expecting it to work on PostgreSQL/Oracle/MySQL.

Instead, introduce a translation layer:

```text
Vendor error / SQLException
           |
           v
DBMS-specific adapter
           |
           v
Domain exception / status
    OutOfStock
    DuplicateReservation
    TemporaryDatabaseConflict
```

For predictable business outcomes, use explicit OUT status codes; for infrastructure errors, classify exceptions deliberately and ensure proper rollback.

### 18.2. Retrying is not automatic

A deadlock transaction can benefit from retry mechanisms, yet you cannot retry blindly if the procedure:

- Sends emails.
- Calls external APIs.
- Publishes events outside the transaction.
- Writes data lacking idempotency design.
- Performs irreversible operations.

Retries require error classification and idempotency/concurrency design. Those guarantees sit outside `StoredProcedureQuery`.

## 19. Access privileges, schemas, and routine naming

A procedure name:

```java
em.createStoredProcedureQuery("reserve_stock");
```

can be resolved by the DBMS based on:

- Default schema of the user/session.
- Search path.
- Package/owner.
- Quoted identifiers.
- Case sensitivity.
- Current catalog/database.
- Active synonyms or aliases.

### 19.1. Schema-qualified names

One system may require:

```java
em.createStoredProcedureQuery(
    "inventory.reserve_stock"
);
```

Another system may use different package names, schema names, or naming conventions. Keep full database object names out of domain interfaces; place them in the appropriate adapter/configuration.

### 19.2. `EXECUTE` privileges

A role may need `EXECUTE` privilege on the routine alongside or instead of direct table read/write privileges.

For procedures running under owner/definer privileges, security boundaries also depend on:

- Which data the caller is actually permitted to touch.
- Whether the procedure enforces tenant/ownership checks itself.
- Whether dynamic SQL uses unchecked inputs.
- Whether sensitive data leaks through result sets or error messages.

**"Using stored procedures" does not automatically make an application more secure**, especially when routines run with elevated privileges.

### 19.3. Injection inside procedures

JPA parameter binding prevents concatenating input into **the call**. Yet if the routine writes dynamic SQL internally:

```text
"SELECT ... WHERE name = '" + inputName + "'"
```

SQL injection risk remains **at the database layer**. Each DBMS has its own dynamic SQL binding mechanism that must be used properly.

## 20. Result contract: versioning matters more than API names

Suppose routine V1 returns:

```text
status_code OUT INTEGER
```

V2 changes to:

```text
status_code OUT VARCHAR
message OUT VARCHAR
```

Java calling `registerStoredProcedureParameter(..., Integer.class, ...)` breaks until the adapter is updated.

Breaking changes include:

- Changing parameter order.
- Changing `IN` to `INOUT` or vice versa.
- Changing SQL type/precision/scale.
- Renaming routine/schema/package.
- Adding or reordering result sets.
- Changing column aliases/types in a result set.
- Changing status code semantics.
- Changing transaction ownership.
- Changing null/default argument handling.
- Changing isolation/locking so side effects differ.

### 20.1. Writing a DBMS-independent contract

Example:

```yaml
operation: reserveStock
version: 1
inputs:
  productId: int64
  requestedQuantity: int32
outputs:
  statusCode:
    type: int32
    values:
      0: RESERVED
      1: PRODUCT_NOT_FOUND
      2: INSUFFICIENT_STOCK
      3: INVALID_QUANTITY
transaction:
  owner: application
  invariant:
    - availableQuantity >= 0
    - reservedQuantity >= 0
errorPolicy:
  retryableInfrastructureErrors: adapter_defined
```

This is an **illustrative YAML describing a contract**, not a file required in the repository. It serves to implement and test identical behavior across different adapters.

### 20.2. Per-DBMS migrations

Migrations can be organized as:

```text
migrations/
    postgresql/
        V001__inventory_tables.sql
        V002__reserve_stock_function_or_procedure.sql
    sqlserver/
        V001__inventory_tables.sql
        V002__reserve_stock_procedure.sql
    oracle/
        V001__inventory_tables.sql
        V002__reserve_stock_package.sql
```

This directory layout only illustrates deployment organization; it is not a request to alter project layout in this lesson.

The key idea is **implementing the same domain contract version through DBMS-specific migrations**. That is usually far more practical than trying to force one procedural SQL file to run unmodified across all systems.

## 21. Port–Adapter architecture to isolate DBMS differences

When you need to switch DBMSs without rewriting the domain, isolate stored procedure calls behind a business-meaningful interface.

### 21.1. Domain contract

```java
package com.example.inventory;

public interface StockReservationPort {
    ReservationOutcome reserve(
        long productId,
        int quantity
    );
}
```

DTO:

```java
package com.example.inventory;

public enum ReservationOutcome {
    RESERVED,
    PRODUCT_NOT_FOUND,
    INSUFFICIENT_STOCK,
    INVALID_QUANTITY
}
```

The service calls only the interface:

```java
package com.example.inventory;

public final class ReservationService {
    private final StockReservationPort port;

    public ReservationService(
            StockReservationPort port) {
        this.port = port;
    }

    public ReservationOutcome reserve(
            long productId,
            int quantity) {

        if (productId <= 0 || quantity <= 0) {
            return ReservationOutcome.INVALID_QUANTITY;
        }

        return port.reserve(productId, quantity);
    }
}
```

There is no `StoredProcedureQuery`, `REF_CURSOR`, or vendor procedure name in the service.

### 21.2. JPA adapter

```java
package com.example.inventory;

import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;

public final class JpaStockReservationAdapter
        implements StockReservationPort {

    private final EntityManager em;

    public JpaStockReservationAdapter(EntityManager em) {
        this.em = em;
    }

    @Override
    public ReservationOutcome reserve(
            long productId,
            int quantity) {

        StoredProcedureQuery sp =
            em.createStoredProcedureQuery("reserve_stock");

        sp.registerStoredProcedureParameter(
            1, Long.class, ParameterMode.IN
        );
        sp.registerStoredProcedureParameter(
            2, Integer.class, ParameterMode.IN
        );
        sp.registerStoredProcedureParameter(
            3, Integer.class, ParameterMode.OUT
        );

        sp.setParameter(1, productId);
        sp.setParameter(2, quantity);

        boolean isResultSet = sp.execute();

        while (true) {
            if (isResultSet) {
                sp.getResultList();
            } else if (sp.getUpdateCount() == -1) {
                break;
            }

            isResultSet = sp.hasMoreResults();
        }

        Object output = sp.getOutputParameterValue(3);
        if (!(output instanceof Number n)) {
            throw new IllegalStateException(
                "Invalid reserve_stock OUT value"
            );
        }

        return switch (n.intValue()) {
            case 0 -> ReservationOutcome.RESERVED;
            case 1 -> ReservationOutcome.PRODUCT_NOT_FOUND;
            case 2 -> ReservationOutcome.INSUFFICIENT_STOCK;
            case 3 -> ReservationOutcome.INVALID_QUANTITY;
            default -> throw new IllegalStateException(
                "Unknown status code: " + n
            );
        };
    }
}
```

This is an illustrative adapter. In Spring, `EntityManager` can be injected and transactions managed at the service. In Java SE, use an `EntityManager` scoped to the appropriate transaction.

### 21.3. Dedicated adapters per DBMS

If PostgreSQL implements the logic using a scalar-returning function instead of an OUT procedure, you can create:

```java
public final class PostgreSqlReservationAdapter
        implements StockReservationPort {
    // Call function appropriately for PostgreSQL.
    // Translate result to ReservationOutcome.
}
```

If SQL Server uses named OUT parameters and distinct driver behavior:

```java
public final class SqlServerReservationAdapter
        implements StockReservationPort {
    // Call T-SQL procedure per contract.
    // Handle update counts/OUT properly.
}
```

These are class sketches, not standalone compilable snippets. The point is **never forcing domain services to carry JDBC/provider details**.

### 21.4. Selecting the implementation per environment

The application can wire the matching adapter for the configured database at startup rather than scattering:

```java
if (isPostgres) {
    // Different SQL...
} else if (isSqlServer) {
    // Different SQL...
}
```

across every use case.

Advantages:

- Vendor differences stay centralized in one place.
- Easy to write contract tests against the shared domain interface.
- Can migrate a feature from a procedure to JPQL/JDBC without changing the service.
- Dedicated place to translate vendor error codes into domain errors.

**Drawback:** increases the number of implementations/migrations and maintenance overhead. Only invest in a multi-DBMS adapter layer if actual portability is required, not merely for abstract neatness.

## 22. When should stored procedures NOT be used?

Stored procedures fit when they bring concrete advantages, not for every CRUD task.

### 22.1. Use cases favoring JPQL/Criteria

For example:

- Finding products by category and price range.
- Fetching paginated order lists.
- Counting records by status.
- Loading an entity graph using a fetch plan.
- Updating a managed entity with simple optimistic locking.

JPA/JPQL/Criteria achieve higher portability because the provider translates queries via mappings/dialects.

Example:

```jpql
SELECT p
FROM Product p
WHERE p.status = :status
  AND p.price >= :minimumPrice
```

is usually easier to maintain across DBMSs than a dedicated stored procedure created solely to execute that `SELECT`.

### 22.2. When stored procedures have an edge

- Complex DML logic that needs processing close to the data.
- Multi-step bulk algorithms aiming to reduce round trips.
- Relying on specialized DBMS features JPA cannot express well.
- Pre-existing procedures inherited from legacy systems.
- Database access policies requiring operations to be encapsulated inside routines.
- Measured performance gains proven under workload.

In those cases, **accepting controlled DBMS coupling** can be wiser than chasing absolute portability.

### 22.3. When JDBC may fit better than JPA `StoredProcedureQuery`

- Handling complex multiple `REF_CURSOR`/result sets.
- Streaming rows with cursor/driver-specific settings.
- Passing table-valued parameters or vendor SQL types.
- Accessing `CallableStatement`/`ResultSetMetaData`/SQL warnings.
- JPA provider lacks support for a specific OUT or function-call type.

In Spring/JPA apps, coordinate **connection/transaction managers** when using JDBC; never open a standalone connection outside the transaction assuming shared atomicity.

## 23. Portability risk matrix

An initial evaluation table might look like this.

| Call characteristic | Risk | Explanation |
| --- | --- | --- |
| Procedure with 2 integer IN, 1 integer OUT | **Low–medium** | Simple API; still must verify OUT and signature. |
| Named parameters | **Medium** | Metadata/naming/casing/provider support varies. |
| Positional parameters | **Low–medium** | Depends on signature order. |
| Scalar-returning function via `SELECT` | **Medium–high** | Not a single uniform `StoredProcedureQuery` form. |
| Procedure returning one simple result set | **Medium** | Mapping and driver must align. |
| Multiple result sets and interleaved update counts | **High** | Behavior/ordering/NOCOUNT/driver-sensitive. |
| `REF_CURSOR` | **High** | Cursor lifecycle and provider/database-specific. |
| Array/JSON/UDT parameters | **High** | SQL types and drivers differ. |
| Procedure with internal `COMMIT`/`ROLLBACK` | **High** | Transaction semantics differ. |
| Vendor-specific dynamic SQL | **High** | Syntax, privileges, errors, optimizer. |
| Application-defined OUT status code | **Low at domain layer** | Must be implemented faithfully on every DBMS. |
| DBMS-specific SQL migrations | **Acceptable if isolated** | Extra work, yet keeps boundaries clear. |

**This is directional design guidance**, not a statistical metric or a guarantee for any specific product version.

### 23.1. Five-dimension scoring method

To evaluate a project, score each dimension from 0 to 2:

- **0:** uses universal, verified APIs/data types.
- **1:** minor differences, manageable inside an adapter.
- **2:** deep dependence on DBMS/provider-specific features.

Five dimensions:

1. **Signature:** IN/OUT/INOUT/cursor/types.
2. **Result shape:** number of result sets, update counts, mapping.
3. **Transaction:** rollback, concurrency, internal `COMMIT`.
4. **Dialect:** SQL body, function/procedure semantics.
5. **Operations:** migrations, privileges, versions, error codes.

Sample scoring:

| Dimension | Minimal stock-reservation procedure | Multi-cursor reporting procedure |
| --- | ---: | ---: |
| Signature | 1 | 2 |
| Result shape | 0 | 2 |
| Transaction | 1 | 1 |
| Dialect | 2 | 2 |
| Operations | 1 | 2 |
| **Total** | **5/10** | **9/10** |

These numbers are **an example internal rubric**, not a JPA standard. It is useful for discussing adapter and test investment; never apply a mechanical score cutoff to decide whether software runs across all databases.

## 24. Define portability requirements before writing code

A team should clearly answer:

1. Does the product currently run on one DBMS or must it support multiple DBMSs?
2. Do we need to swap JPA providers while keeping the DBMS, or swap the DBMS itself?
3. Which exact database/driver/provider versions must be supported?
4. Can routines be rewritten per DBMS?
5. What application contracts must stay identical: statuses, data, transactions, ordering, errors?
6. Must we maintain one SQL script, or are per-DBMS migrations acceptable?
7. Which vendor-specific features have non-negotiable performance/compliance reasons?
8. Do we have integration test infrastructure for all target DBMSs?
9. Are large datasets, N+1 avoidance, or streaming hard requirements?
10. Is switching DBMS a theoretical possibility or a scheduled product milestone?

If a product **has no requirement to support a second DBMS**, writing multiple adapters adds unnecessary cost. Still, keep **business contracts decoupled from procedure details** to reduce application-layer lock-in.

## 25. Contract test suite for procedure calls

Portability cannot be confirmed merely because Java compiles. You must test with **real JPA provider + JDBC driver + DBMS**.

### 25.1. Mandatory test cases for `reserve_stock`

| Test case | Input / state | Expected outcome |
| --- | --- | --- |
| Successful reservation | Stock 12, reserve 5 | OUT `RESERVED`; available 7, reserved +5. |
| Insufficient stock | Stock 4, reserve 5 | OUT `INSUFFICIENT_STOCK`; data unchanged. |
| Missing product | Non-existent ID | OUT `PRODUCT_NOT_FOUND`; no invalid rows inserted. |
| Invalid quantity | 0 or negative | `INVALID_QUANTITY`; tables unchanged. |
| Reserve exact remaining stock | Stock 5, reserve 5 | Succeeds; available 0, non-negative. |
| Reserve again | Stock 0, reserve 5 | Rejected; never goes negative. |
| Two concurrent requests | Same product, competing for stock | Total reserved never exceeds initial stock. |
| Rollback after procedure returns success | Explicit transaction rollback | Data state reverts to before transaction. |
| Caller lacks privilege | Role without `EXECUTE` | Appropriate error raised; data unchanged. |
| Null/unexpected OUT parameter | Faulty routine or contract drift | Adapter catches error clearly; never returns success. |
| Driver/provider swap | Same contract | Signature, OUT, and transaction behavior stay intact. |
| Pending changes in persistence context | Modify data then call | Flush/visibility flow verified. |
| Managed entity loaded before call | Procedure updates table | Refresh/reload flow avoids stale state. |

### 25.2. Testing across multiple DBMSs

A test matrix:

```text
Contract suite
    |
    +-- PostgreSQL adapter
    |      +-- PostgreSQL version X
    |      +-- JDBC driver Y
    |      +-- JPA provider Z
    |
    +-- SQL Server adapter
    |      +-- SQL Server version A
    |      +-- JDBC driver B
    |      +-- JPA provider Z
    |
    +-- Oracle adapter (if supported)
           +-- Oracle version M
           +-- JDBC driver N
           +-- JPA provider Z
```

`X`/`Y`/`Z` are placeholders to be filled with **actual versions**. When changing JPA providers, add the provider variant to the matrix as well.

### 25.3. Why mocking is insufficient?

A unit test mocking `StoredProcedureQuery` can verify:

```java
sp.setParameter(1, productId);
sp.setParameter(2, quantity);
```

was called correctly. Yet a mock cannot verify:

- Whether the procedure exists in the schema.
- Whether the driver accepts named/positional OUT.
- Whether type conversions match.
- How result sets/update counts actually arrive.
- Whether transactions roll back properly.
- Whether two concurrent requests cause negative stock.
- Whether procedure/migration syntax runs on the target DBMS.

**Integration tests are mandatory whenever a system claims support for a specific DBMS/driver/provider combination.**

### 25.4. Testcontainers or test database environments

In suitable projects, Testcontainers can launch DBMS instances for integration tests; note:

- Some DBMSs require special licenses/configuration.
- Container image/version must match production closely.
- Migrations must run before tests execute.
- Tests should create isolated data and clean up properly.
- Concurrency tests must synchronize two real transactions, not simulate sequentially.
- Never treat an in-memory database from a different vendor as proof of support for another vendor.

This lesson presents **test design** only, without executing tests.

## 26. Testing multiple result sets and `REF_CURSOR`

For routines returning complex data, add these test cases:

| Scenario | What to verify |
| --- | --- |
| First result set empty | Subsequent segments are still read. |
| Update count 0 | Not mistaken for end of results. |
| Update count between two result sets | Loop does not exit early. |
| `NOCOUNT ON`/`OFF` in SQL Server | Business logic does not misread counts. |
| OUT parameter after result sets | Readable after traversal. |
| `REF_CURSOR` output | Driver/provider reads with right types and transaction. |
| Column alias changed | Mapping catches incompatibility. |
| `BIGINT`/`DECIMAL`/`TIMESTAMP` | Types and precision are accurate. |
| Multiple result sets with distinct schemas | Each set maps correctly per contract. |
| Fetching many rows | Memory/time/resource usage stays within limits. |

A good test question is not just "how many rows did `getResultList()` return?" but also **"which result set ordinal is this, which contract does it belong to, and was it preceded by an update count?"**

## 27. When to drop down to JDBC `CallableStatement`?

If `StoredProcedureQuery` cannot satisfy a vendor-specific feature, JDBC `CallableStatement` offers lower-level control:

```java
try (CallableStatement statement =
        connection.prepareCall("{call reserve_stock(?, ?, ?)}")) {

    statement.setLong(1, productId);
    statement.setInt(2, quantity);
    statement.registerOutParameter(3, java.sql.Types.INTEGER);

    boolean isResultSet = statement.execute();

    while (true) {
        if (isResultSet) {
            try (ResultSet rs = statement.getResultSet()) {
                while (rs.next()) {
                    // Read current rows.
                }
            }
        } else {
            int count = statement.getUpdateCount();
            if (count == -1) {
                break;
            }
        }

        isResultSet = statement.getMoreResults();
    }

    int status = statement.getInt(3);
    if (statement.wasNull()) {
        throw new IllegalStateException("Missing OUT status");
    }
}
```

This snippet uses `java.sql.CallableStatement`, `java.sql.ResultSet`, and a supplied connection. The `{call ...}` escape syntax and driver support for the routine signature still must be verified.

### 27.1. Switching to JDBC does not increase portability automatically

JDBC `CallableStatement` still runs through **the driver and DBMS**. It exposes controls that JPA hides, yet:

- Vendor-specific SQL types remain.
- Named parameter support still varies.
- Functions and procedures still differ.
- Transactions and isolation still depend on the DBMS.
- Driver-specific extensions can introduce new coupling.

Thus JDBC is a **technical choice when lower-level capability is needed**, not an automatic fix that makes stored procedures portable.

### 27.2. Combining JDBC and JPA transactions

When JPA manages a transaction, never open a completely independent connection assuming the JDBC query joins the same transaction.

In Spring, use a `DataSource`/`JdbcTemplate` wired consistently with the active transaction manager. With Hibernate-specific access, provider connection callbacks exist, though that **reduces provider portability**.

Keep those details inside the adapter so the domain does not depend on how connections are acquired.

## 28. Trade-offs when optimizing performance

Stored procedures are often chosen for performance. Distinguish carefully:

- **Fewer round trips:** grouping multiple statements into one call reduces app–DB chatter.
- **Less data transferred:** a procedure returning a summary can beat loading thousands of entities.
- **Leveraging DBMS capabilities:** locking, window functions, temporary tables, partition-specific logic.
- **Higher coupling:** logic ties to the DBMS language and routine deployment plans.
- **Higher test cost:** outputs, transactions, and driver behavior must be verified across every target DBMS.

### 28.1. Optimizations must be measured

A use case processing 1 million rows can suit server-side SQL better than looping over JPA entities. Base decisions on:

- Total execution duration.
- Number of round trips.
- Rows read/written.
- Transaction lock duration.
- Application and DB memory usage.
- Query plans and indexes.
- Concurrent load.
- Migration deployment/rollback cost.

If a stored procedure is 30% faster on one DBMS yet must be rewritten for three others, the team must decide whether performance or portability takes priority for the product.

### 28.2. "Vendor lock-in" is not always a design flaw

Relying on a specialized feature can be the right call when:

- Only one DBMS is officially supported.
- The feature solves a clearly measured bottleneck.
- DBMS migration cost is accepted and documented.
- Business interfaces remain stable.
- Migrations, documentation, and integration tests are in place.

The issue is not **"never use vendor-specific procedures,"** but **"never misjudge the extent of their coupling."**

## 29. Reducing risk with design principles

A solid design checklist:

1. **Define the domain contract first**: inputs, outputs, status/errors, transactions, concurrency invariants.
2. **Keep parameter types simple** unless native types are truly needed.
3. **Limit complex result sets** and avoid relying on update counts lacking business meaning.
4. **Prefer explicit OUT/DTO contracts** when exact figures or statuses are needed.
5. **Let the application own transactions** when atomicity with JPA operations is required.
6. **Isolate routine names, parameter registration, and vendor error codes** inside adapters.
7. **Write separate migrations per DBMS** rather than assuming universal procedural SQL.
8. **Flag high-risk features**: `REF_CURSOR`, UDTs, native JSON, arrays, table-returning functions, dynamic SQL, internal transaction control.
9. **Test the exact provider + driver + DBMS versions** the product officially supports.
10. **Design rollback/versioning** whenever routine schemas change.
11. **Monitor performance and security** after deployment.
12. **Never use JPA API compilation compatibility alone** as proof of behavioral portability.

## 30. Common misconceptions

### Mistake 1 — "Using `StoredProcedureQuery` makes procedures run on every database"

False. The Java API is standard, while the procedure body, signature, and driver behavior can remain vendor-specific.

### Mistake 2 — "SQL stored procedures are standard SQL"

Many procedural languages are DBMS extensions: PL/SQL, T-SQL, PL/pgSQL. One migration script rarely runs unmodified everywhere.

### Mistake 3 — "Named parameters are always more portable than positional parameters"

Not strictly. Named registration depends on metadata/naming/provider; positional depends on signature order. Choose based on the supported stack and contract.

### Mistake 4 — "OUT `Integer` will always return an exact `Integer`"

Often yes, yet conversion, nullability, and driver support still need checking. For other types, handle conversion deliberately.

### Mistake 5 — "Functions and procedures are interchangeable through `StoredProcedureQuery`"

Not always. Table/scalar-returning functions may require native `SELECT` or a different calling style per DBMS.

### Mistake 6 — "`REF_CURSOR` is in `ParameterMode`, so it works everywhere"

False. This is a high-risk area across DBMSs, providers, and drivers.

### Mistake 7 — "`execute() == false` means the procedure failed"

False. The boolean describes the first result type, not business success.

### Mistake 8 — "`hasMoreResults() == false` means no more results"

False. The next segment may be an update count; inspect `getUpdateCount()`.

### Mistake 9 — "Update count 0 means results ended"

False. `0` is a valid count; `-1` is the sentinel for no current count in the traversal loop.

### Mistake 10 — "Summing all update counts gives business rows affected"

False if the routine updates multiple tables or distinct purposes.

### Mistake 11 — "`@SqlResultSetMapping` guarantees every alias/column comes back right"

No. Mapping still depends on result shapes and DBMS conversions.

### Mistake 12 — "Passing null is the same as omitting a parameter with a default"

Never assume that. Null and omitted arguments can mean different things.

### Mistake 13 — "JPA `flush` is `commit`"

False. `flush` synchronizes SQL within the transaction; `commit` completes the persistence transaction.

### Mistake 14 — "When a procedure updates data, managed entities auto-refresh"

No. The persistence context can be stale and needs deliberate refresh/reloading.

### Mistake 15 — "A procedure returning OUT success proves the transaction committed"

No. Commit can still fail or roll back afterward.

### Mistake 16 — "One mock test proves multi-DB compatibility"

No. Mocks never test drivers, syntax, type conversions, locking, or DBMS transactions.

### Mistake 17 — "JDBC `CallableStatement` eliminates vendor lock-in"

No. JDBC is also subject to DBMS/driver differences; multiple vendor adapters may still be needed.

### Mistake 18 — "Stored procedures automatically prevent SQL injection"

No. Dynamic SQL inside the routine body can still be injectable.

### Mistake 19 — "Procedure names don't need schema/package consideration"

Often false. Search paths, package owners, and quoting can change which routine is resolved.

### Mistake 20 — "Just switch DBMSs and re-run all migrations"

No. Business semantics, concurrency, error codes, timezones, result sets, and operations all matter.

### Mistake 21 — "Every routine should be rewritten in Java for portability"

Not always true. Some bulk/atomic DB operations carry higher cost and risk if moved to the application. Weigh trade-offs rationally.

### Mistake 22 — "One adapter suffices for every provider/driver version"

Not guaranteed. If driver behavior shifts, adapters or contract tests may need updates.

## 31. Practice exercises

### Exercise 1 — Classifying portability

An application calls:

```java
em.createStoredProcedureQuery("dbo.usp_close_month");
```

The procedure is written in T-SQL with temporary tables and `TRY...CATCH`.

**Question:** At what level is this call portable?

**Suggested answer:** `createStoredProcedureQuery` is standard JPA API. However, `dbo`, T-SQL, temporary tables, and exception handling are SQL Server-specific; moving to another DBMS requires rewriting the routine and re-verifying behavior.

### Exercise 2 — Named or positional parameters?

Two DBMSs use parameter names `p_order_id` and `@OrderId` while sharing the exact same signature order.

**Hint:** Positional registration can keep the Java adapter more shared, provided signature order stays exact. If each DBMS uses a different order, use separate adapters instead of forcing a mismatched convention.

### Exercise 3 — Procedure returning OUT `Integer`

Java registers:

```java
sp.registerStoredProcedureParameter(
    3, Integer.class, ParameterMode.OUT
);
```

A routine on another DBMS returns the text `"OK"`.

**Explanation:** This is a contract breaking change. Do not fix it with reckless casts; align the output contract or use an adapter translating the vendor representation to a domain status.

### Exercise 4 — Multiple result sets

A procedure returns:

```text
RESULT_SET orders
UPDATE_COUNT(0)
RESULT_SET audits
```

**Question:** Why is `while (sp.hasMoreResults())` wrong?

**Answer:** `hasMoreResults()` returns `false` when the next segment is an update count even though another result set follows. Read `getUpdateCount()` and continue.

### Exercise 5 — OUT parameters and transactions

A procedure returns `status = RESERVED` yet the transaction rolls back afterward.

**Answer:** Never treat stock as durably reserved. The business layer must treat successful commit as the completion criterion.

### Exercise 6 — Bulk UUIDs

A procedure accepts an array of 20,000 UUIDs via a SQL Server table-valued parameter. The system must migrate to PostgreSQL.

**Hint:** High-risk portability area. Write two adapters, use a shared staging table keyed by batch ID, or use vendor-specific arrays/TVPs per DBMS; test type conversions and size limits.

### Exercise 7 — PostgreSQL table-returning function

A PostgreSQL routine is invoked as:

```sql
SELECT * FROM find_paid_orders(101);
```

**Question:** Must it be called via `StoredProcedureQuery` to be "proper JPA"?

**Answer:** No. Native query/DTO mapping can be used. Table-returning functions do not necessarily share a portable invocation style with OUT procedures or SQL Server `SELECT` result sets.

### Exercise 8 — Error codes

A SQL Server adapter checks a specific vendor error code to recognize a unique violation.

**Hint:** Keep error translation inside the SQL Server adapter. The domain should only see `DuplicateReservation` or an equivalent business result, independent of SQL Server error numbers.

### Exercise 9 — Concurrent transactions

Two users try to reserve 4 units each from stock 5.

**Question:** Is testing two sequential Java calls returning the right status enough?

**Answer:** No. Run true concurrency tests to confirm `available` never goes negative and only one reservation succeeds per inventory invariants.

### Exercise 10 — `REF_CURSOR`

An Oracle procedure returns two OUT cursors; the team plans to migrate to SQL Server.

**Hint:** Do not treat `ParameterMode.REF_CURSOR` as a naturally portable contract. Define two DTO lists in the application port and implement retrieval appropriately inside each DBMS adapter.

### Exercise 11 — Constructor mapping

A query specifies `@ColumnResult(name="total_amount", type=BigDecimal.class)`, while a new routine returns alias `amount_total`.

**Explanation:** Standard Java metadata still compiles, yet runtime result mapping fails. This is a behavioral/schema contract break requiring synchronized migration and integration testing.

### Exercise 12 — `NOCOUNT` and update counts

A SQL Server procedure enables `SET NOCOUNT ON`; the application stops receiving counts as before.

**Answer:** This does not prove `UPDATE` failed to run. Business metrics should rely on explicitly contracted OUT/status result sets rather than auxiliary row-count messages.

### Exercise 13 — Reducing coupling with adapters

Domain requirement:

```java
ReservationOutcome reserve(long productId, int quantity);
```

One DBMS uses an OUT `Integer`; another uses a function returning `String`.

**Hint:** Implement two adapters converting both into `ReservationOutcome`. The service remains unchanged across dialects.

### Exercise 14 — Should a procedure be used?

A use case only fetches names and prices of 20 products for a catalog page.

**Hint:** JPQL/Criteria with DTO projection is usually far more portable and maintainable than a dedicated reporting procedure just to `SELECT` two columns.

### Exercise 15 — Portability risk review

A routine has: three IN params, one `REF_CURSOR` OUT, one `JSONB` OUT, two debug `SELECT`s, and an internal `COMMIT`.

**Hint:** High risk across signature, result shape, dialect, and transactions. Reduce risk by splitting contracts, removing debug `SELECT`s from the API, returning explicit DTOs/statuses, and letting the transaction manager coordinate where feasible.

## 32. Self-check questions

**1. Why is `StoredProcedureQuery` standardized while stored procedures are not fully portable?**

Because JPA standardizes the calling API, whereas routine definition languages, data types, cursors, transactions, and how drivers return results are not unified across DBMSs.

**2. Which technical layers must be evaluated?**

Application/domain, Jakarta Persistence API, JPA provider/dialect, JDBC driver, and DBMS.

**3. What values does `ParameterMode` have?**

`IN`, `OUT`, `INOUT`, and `REF_CURSOR`.

**4. Are named parameters always better than positional parameters?**

No. Named depends on naming/driver/provider support; positional depends on signature order.

**5. Is passing `null` always identical to omitting a parameter with a default?**

No.

**6. Can table-returning functions and result-set procedures be treated as strictly identical?**

No. DBMSs have different syntax and semantics; native `SELECT` or dedicated adapters may be needed.

**7. Why does `REF_CURSOR` fall in the high-risk group?**

Because cursor support, registration, lifecycle, and reading depend heavily on DBMS/provider/driver.

**8. Does `execute() == false` mean the procedure failed?**

No. It says the first result is not a result set.

**9. Does `hasMoreResults() == false` prove everything is done?**

No. The next segment may be an update count; check `getUpdateCount()`.

**10. How does update count `0` differ from `-1`?**

`0` is a valid affected row count; `-1` indicates no current update count in the traversal loop.

**11. Are OUT status codes and update counts the same?**

No. OUT is defined by the business contract; update count reflects DML segments exposed by the driver.

**12. Does `@NamedStoredProcedureQuery` make the procedure's SQL body portable?**

No. It standardizes Java metadata.

**13. Can you keep the same Java domain interface even when each DBMS needs a different routine?**

Yes. Use Port–Adapter and map outputs to shared DTOs/domain outcomes.

**14. If a procedure updates a table, do already-loaded managed entities auto-refresh?**

Do not assume so. Handle stale state deliberately.

**15. Does `flush` equal `commit`?**

No. `flush` synchronizes SQL within the transaction without completing the transaction.

**16. Why test concurrency when switching DBMSs?**

Because isolation, locking, and atomicity can differ, causing lost updates or negative balances despite identical Java code.

**17. Are mocked unit tests enough to prove multi-DB compatibility?**

No. Integration tests on real DBMS/driver/provider combinations are required.

**18. Does switching to JDBC solve vendor lock-in completely?**

No. JDBC still depends on DBMS/driver behaviors; multiple vendor adapters may still be needed.

**19. Why use DTOs for multi-result-set reports?**

To provide clear contracts and avoid relying on mapping partial columns into managed entities.

**20. At which layer should vendor-specific errors be handled?**

In the adapter/infrastructure layer, translating into uniform domain errors or statuses.

**21. What else must "portable across DBMSs" specify?**

Which verified DBMS versions, JDBC drivers, JPA providers, routine signatures, and behaviors were tested.

**22. Why version routine contracts?**

To control breaking changes in parameters, result sets, status codes, and transaction semantics across migrations and rolling deployments.

**23. Is using stored procedures in a single-DBMS product always wrong?**

No. It can be a sensible trade-off when performance/features warrant it and dependencies are managed clearly.

**24. When should JPQL/Criteria be preferred?**

When requirements are well expressed by standard queries/CRUD and portability is a priority.

**25. What is the most concise definition of procedure-call portability?**

**The application preserves the same business contract when swapping target providers/drivers/DBMSs, with known and verified changes.** Using standard APIs is one step, not the complete condition.

## 33. Final takeaways

**Portability of stored procedure calls is a multi-layer problem.** `StoredProcedureQuery`, `@NamedStoredProcedureQuery`, `ParameterMode`, and `@SqlResultSetMapping` provide a standard JPA interface, yet **procedures do not become portable SQL** just by calling them through that interface.

Key limits to recognize:

- **Procedural languages and routine invocation** differ across DBMSs; functions do not always behave like procedures.
- **`OUT`/`INOUT`, `REF_CURSOR`, named/positional parameters, and specialized SQL types** have varying support across providers/drivers.
- **Multiple result sets, update counts, and result ordering** require proper traversal logic and verification on real databases.
- **Transactions, flushing, stale persistence contexts, locking, and concurrency** can behave differently even with identical Java code.
- **Result mappings, error codes, schema names, and `EXECUTE` privileges** are all part of the integration contract.
- **Port–Adapter, explicit status/DTO contracts, per-DBMS migrations, and cross-platform integration tests** are controlled ways to reduce coupling.

Good design does not need to promise "switch DBMSs without editing a single line." It must **explicitly separate what is standard JPA, what is vendor-specific, and what must be re-tested when changing DBMSs**. Doing so lets applications harness stored procedures while keeping clean architectural boundaries, lowering lock-in risk, and preserving business behavior across changing environments.
