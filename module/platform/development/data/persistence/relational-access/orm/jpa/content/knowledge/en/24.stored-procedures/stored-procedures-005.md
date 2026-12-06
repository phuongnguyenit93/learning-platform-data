# Handling Multiple Result Sets and Update Counts in JPA Stored Procedures

When calling a **stored procedure** from Jakarta Persistence (JPA), many simple examples do only one of two things: fetch an entity list or execute an update operation. In real-world applications, however, **a single procedure call can produce multiple sequential result types**:

- One or more **result sets** from `SELECT` statements.
- One or more **affected row counts** (*update counts*) from `UPDATE`, `INSERT`, or `DELETE` statements.
- **Output parameters** (*OUT/INOUT parameters*) assigned by the procedure.
- Possibly a **return value** via a DBMS- and driver-specific mechanism.

For example, a procedure processing a batch of orders might update order statuses, return the updated order list, mark the batch as checked, and return an audit log list. Calling `getResultList()` once or reading only one update count can cause the application to miss data or misinterpret execution results.

In JPA, the key tool is **`StoredProcedureQuery`** with the methods:

```java
boolean isResultSet = procedure.execute();

List<?> rows = procedure.getResultList();

int updateCount = procedure.getUpdateCount();

boolean nextIsResultSet = procedure.hasMoreResults();
```

Proper usage is not calling all four methods unconditionally in a row. They work together as a **process for iterating the current result and advancing to the next result**.

> **Most important rule:** `hasMoreResults() == false` **does not necessarily mean there are no more results**. It can also mean the next result is an **update count**, not a result set. To know for sure that everything is done, combine it with `getUpdateCount() == -1` at the proper point.

This lesson covers the result model, `StoredProcedureQuery` syntax and lifecycle, a SQL Server procedure example returning multiple result sets interleaved with update counts, retrieving OUT parameters, result mapping, transaction management, DBMS/provider differences, and common scenarios.

## 1. What can a single procedure call return?

Suppose the application calls a stored procedure:

```text
CALL process_order_batch(batchId = 77, targetStatus = 'APPROVED')
```

Inside, the procedure may execute:

```text
1. UPDATE orders ...
       -> update count: 2

2. SELECT order_id, customer_name, status FROM orders ...
       -> result set #1: 3 rows

3. UPDATE batch_jobs ...
       -> update count: 1

4. SELECT audit_id, event_type, event_at FROM order_audit ...
       -> result set #2: 2 rows

5. Assign OUT parameter affectedOrders = 2
```

From the application's perspective, the output is not just a single list:

```text
One procedure execution
    |
    +-- Part 1: UPDATE_COUNT (2)
    |
    +-- Part 2: RESULT_SET (orders)
    |
    +-- Part 3: UPDATE_COUNT (1)
    |
    +-- Part 4: RESULT_SET (audit)
    |
    +-- OUT parameter: affectedOrders = 2
```

However, **which parts are actually exposed by the JDBC driver/JPA provider** depends on the DBMS, how the procedure is written, the driver, row-count handling settings, and provider support. The list above reflects the example's logical order, not a guarantee that every environment reports the exact same number of segments.

### 1.1. What is a result set?

A **result set** is the set of rows returned by a query, such as:

```sql
SELECT order_id, customer_name, status
FROM orders
WHERE batch_id = 77;
```

Illustrative result:

| order_id | customer_name | status |
| ---: | --- | --- |
| 501 | An | APPROVED |
| 502 | Bình | APPROVED |
| 503 | Chi | APPROVED |

In `StoredProcedureQuery`, when the current result is a result set, retrieve its rows with:

```java
List<?> rows = procedure.getResultList();
```

Depending on mapping, each element can be an entity, DTO, `Object[]`, or scalar value.

An **empty result set** is still a valid result set. The Java list may be empty, which does not mean the procedure is out of results or failed to execute.

### 1.2. What is an update count?

An **update count** represents the number of affected rows reported by the DBMS/driver for a DML statement or an execution segment producing an update count.

Example:

```sql
UPDATE orders
SET status = 'APPROVED'
WHERE batch_id = 77 AND status <> 'APPROVED';
```

If two rows were in another status and got updated, the driver may report:

```text
update count = 2
```

JPA provides:

```java
int affected = procedure.getUpdateCount();
```

Distinguish these values:

| Value | Meaning when reading an update count |
| ---: | --- |
| `5` | There is an update count with value 5. |
| `1` | There is an update count with value 1. |
| `0` | **There is an update count with value 0**, still a valid result. |
| `-1` | No current update count to read; in a proper traversal loop, can signal completion. |

**Do not use `affected <= 0` to decide results are finished.** A value of 0 may simply be an `UPDATE` statement that matched zero rows.

### 1.3. An OUT parameter is not a result set

A procedure may declare an output parameter:

```text
affectedOrders OUT INTEGER
```

After executing and processing required results, the application retrieves it with:

```java
Object value =
    procedure.getOutputParameterValue("AffectedOrders");
```

An OUT value provides a **clearly named business result**. It is not automatically a result set or an update count in the JDBC result stream.

In a procedure with multiple `SELECT` and DML statements, using an OUT parameter for **the number of orders changed according to business rules** is usually clearer than assuming the first update count is always the exact figure to return to the client.

## 2. Core API of StoredProcedureQuery

`StoredProcedureQuery` is the Jakarta Persistence interface for describing, registering parameters, executing, and processing stored procedure results.

Directly relevant methods:

| Method | Role |
| --- | --- |
| `EntityManager.createStoredProcedureQuery(name)` | Create a query to call a procedure by name. |
| `registerStoredProcedureParameter(...)` | Register parameter type and mode. |
| `setParameter(...)` | Bind values for IN/INOUT parameters. |
| `execute()` | Execute and indicate whether the first result is a result set. |
| `getResultList()` | Fetch rows of the current result set when applicable. |
| `getSingleResult()` | Fetch one result under a single-value contract, not for traversing multiple result sets. |
| `getUpdateCount()` | Read current update row count, or `-1` if none. |
| `hasMoreResults()` | Advance to the next result and report whether it is a result set. |
| `getOutputParameterValue(...)` | Retrieve OUT/INOUT parameter value after execution. |

Parameter registration example:

```java
StoredProcedureQuery procedure =
    em.createStoredProcedureQuery("dbo.usp_process_order_batch");

procedure.registerStoredProcedureParameter(
    "BatchId",
    Long.class,
    ParameterMode.IN
);

procedure.registerStoredProcedureParameter(
    "TargetStatus",
    String.class,
    ParameterMode.IN
);

procedure.registerStoredProcedureParameter(
    "AffectedOrders",
    Integer.class,
    ParameterMode.OUT
);
```

Input values:

```java
procedure.setParameter("BatchId", 77L);
procedure.setParameter("TargetStatus", "APPROVED");
```

Then:

```java
boolean isResultSet = procedure.execute();
```

The Boolean value here is the **type of the first result**. It does not mean the procedure succeeded or failed:

- `true`: the first result is a result set.
- `false`: the first result is an update count **or there is no result of that kind**.

**Never write `if (!procedure.execute()) throw ...` to conclude a procedure failed.** A data-updating procedure can execute successfully while `execute()` returns `false`.

## 3. Understanding current result state

Think of `StoredProcedureQuery` as a navigator stepping through a sequence of result segments.

```text
                 execute()
                     |
                     v
          +----------------------+
          | Current result       |
          +----------------------+
                |          |
          result set    update count / none
                |          |
       getResultList()   getUpdateCount()
                |          |
                +-----+----+
                      |
                hasMoreResults()
                      |
                      v
             Next current result
                      |
                     ...
```

Crucially, **`execute()` and `hasMoreResults()` report the result kind**, whereas `getResultList()`/`getUpdateCount()` read the **content of the current result**.

### 3.1. `execute()` returns true

For example, the procedure starts with:

```sql
SELECT order_id, status
FROM orders
WHERE batch_id = @BatchId;
```

If that result set is exposed as the first result:

```java
boolean resultSet = procedure.execute();

if (resultSet) {
    List<?> rows = procedure.getResultList();
    // Process the first result set.
}
```

After reading it, the application can move to the next segment via `hasMoreResults()`.

### 3.2. `execute()` returns false

Suppose the procedure starts with an UPDATE:

```sql
UPDATE orders
SET status = @TargetStatus
WHERE batch_id = @BatchId;
```

The first result may be an update count:

```java
boolean resultSet = procedure.execute();

if (!resultSet) {
    int count = procedure.getUpdateCount();

    if (count >= 0) {
        System.out.println("Update count: " + count);
    }
}
```

However, if `getUpdateCount() == -1`, there may be no current result segment. Interpret this number according to the traversal state rather than assuming every `execute() == false` means everything is done.

### 3.3. `hasMoreResults()` returns false

`hasMoreResults()` **advances to the next result**. The Boolean outcome describes the new segment:

- `true`: the next result is a result set.
- `false`: the next result is an update count **or no more results remain**.

Here is a trap:

```java
// Avoid: can miss update counts.
while (procedure.hasMoreResults()) {
    List<?> rows = procedure.getResultList();
}
```

If the next segment is an update count, `hasMoreResults()` returns `false` and the loop stops, even though more result sets may follow behind it.

To traverse properly, read both segment types and only then evaluate when everything is truly finished.

## 4. Standard loop for iterating result sets and update counts

Here is the core processing pattern:

```java
boolean isResultSet = procedure.execute();

while (true) {
    if (isResultSet) {
        // Current result is a result set.
        List<?> rows = procedure.getResultList();
        processRows(rows);
    } else {
        // Current result is an update count or finished.
        int count = procedure.getUpdateCount();

        if (count == -1) {
            break; // No more result segments to read.
        }

        processUpdateCount(count);
    }

    // Advance to the next segment.
    isResultSet = procedure.hasMoreResults();
}
```

`processRows` and `processUpdateCount` here are illustrative business methods; they must be implemented when placing this code into a real class.

**Order matters:**

1. Call `execute()` **once** to begin.
2. Based on the Boolean, choose how to read the **current segment**.
3. If it is a result set, call `getResultList()`.
4. If it is not a result set, call `getUpdateCount()`.
5. Stop only when there is no result set and the update count is `-1`.
6. After handling the current segment, call `hasMoreResults()` to advance to the next segment.

### 4.1. Why must count = 0 still continue?

Suppose:

```text
Current result #1: update count = 0
Next result #2: result set containing 10 rows
```

If the code writes:

```java
if (count <= 0) {
    break;
}
```

it will skip the second result set.

The right check is:

```java
if (count == -1) {
    break;
}
```

**0 is a valid update count**, not an end-of-results sentinel.

### 4.2. Why not call hasMoreResults() before reading the first segment?

If you call:

```java
procedure.execute();
procedure.hasMoreResults();
```

and only then process, the second call **has already advanced to the next segment**. The first segment can be skipped. This is a common mistake when someone interprets `hasMoreResults()` as "peek whether another result exists" instead of an operation that **advances result state**.

### 4.3. Why not call getResultList() on every iteration?

Because the current segment may be an update count. `getResultList()` is an API for result-set segments, not a "fetch any data" call for every segment type. Calling it when the current segment is not a result set can lead to `IllegalStateException` or a provider-specific error.

### 4.4. Do not call execute() again to fetch the second segment

`execute()` is the operation that **executes the stored procedure**. Calling it again can re-run updates and side effects of the procedure.

To read the next segment of the **same execution**, use `hasMoreResults()`, not a second `execute()`.

## 5. Practical SQL Server example returning multiple results

To clearly observe update counts interleaved with result sets, we use **Microsoft SQL Server** as the illustrative DBMS. Not every DBMS supports returning multiple result sets the same way; the procedure syntax in this section is **T-SQL**, not standard SQL/JPA.

Problem statement: a `batch` contains multiple orders. When processing the batch, the procedure needs to:

1. Change the status of orders not yet at the target status.
2. Return the list of orders in the batch.
3. Record the timestamp when the batch was checked.
4. Return the list of audit events.
5. Assign an OUT parameter for the number of orders changed.

### 5.1. Minimal schema

```sql
CREATE TABLE dbo.batch_jobs (
    batch_id BIGINT NOT NULL PRIMARY KEY,
    last_checked_at DATETIME2(3) NULL
);

CREATE TABLE dbo.orders (
    order_id BIGINT NOT NULL PRIMARY KEY,
    batch_id BIGINT NOT NULL,
    customer_name NVARCHAR(120) NOT NULL,
    status NVARCHAR(20) NOT NULL,
    CONSTRAINT fk_orders_batch
        FOREIGN KEY (batch_id)
        REFERENCES dbo.batch_jobs(batch_id)
);

CREATE TABLE dbo.order_audit (
    audit_id BIGINT NOT NULL PRIMARY KEY,
    batch_id BIGINT NOT NULL,
    event_type NVARCHAR(60) NOT NULL,
    event_at DATETIME2(3) NOT NULL,
    CONSTRAINT fk_audit_batch
        FOREIGN KEY (batch_id)
        REFERENCES dbo.batch_jobs(batch_id)
);
```

Test data:

```sql
INSERT INTO dbo.batch_jobs(batch_id, last_checked_at)
VALUES (77, NULL);

INSERT INTO dbo.orders(
    order_id, batch_id, customer_name, status
)
VALUES
    (501, 77, N'An', N'PENDING'),
    (502, 77, N'Bình', N'PENDING'),
    (503, 77, N'Chi', N'APPROVED');

INSERT INTO dbo.order_audit(
    audit_id, batch_id, event_type, event_at
)
VALUES
    (801, 77, N'BATCH_CREATED', SYSUTCDATETIME()),
    (802, 77, N'BATCH_VALIDATED', SYSUTCDATETIME());
```

### 5.2. T-SQL stored procedure

```sql
CREATE OR ALTER PROCEDURE dbo.usp_process_order_batch
    @BatchId BIGINT,
    @TargetStatus NVARCHAR(20),
    @AffectedOrders INT OUTPUT
AS
BEGIN
    -- Illustrate update counts from DML.
    -- Keep NOCOUNT OFF so the driver can receive counts.
    SET NOCOUNT OFF;

    UPDATE dbo.orders
    SET status = @TargetStatus
    WHERE batch_id = @BatchId
      AND status <> @TargetStatus;

    -- Save immediately; @@ROWCOUNT can be overwritten
    -- by subsequent statements.
    SET @AffectedOrders = @@ROWCOUNT;

    -- Result set #1: all orders in the batch after update.
    SELECT
        order_id,
        customer_name,
        status
    FROM dbo.orders
    WHERE batch_id = @BatchId
    ORDER BY order_id;

    UPDATE dbo.batch_jobs
    SET last_checked_at = SYSUTCDATETIME()
    WHERE batch_id = @BatchId;

    -- Result set #2: existing audit events for the batch.
    SELECT
        audit_id,
        event_type,
        event_at
    FROM dbo.order_audit
    WHERE batch_id = @BatchId
    ORDER BY audit_id;
END;
```

This is an intentional example of **multiple result types**. In real applications, choosing `SET NOCOUNT ON` vs `OFF` is a procedure API decision: `NOCOUNT ON` is commonly used to suppress unnecessary row-count messages, while this lesson turns it off so update counts can be observed. Each driver/provider may expose segments from a procedure slightly differently.

**`@AffectedOrders` is assigned from `@@ROWCOUNT` immediately after the UPDATE.** This gives an explicit business figure for how many orders changed status. Do not replace it with "the Nth JDBC update count," since the procedure may be edited later and emit extra DML counts.

### 5.3. Conceptual output when executed

Call:

```text
BatchId = 77
TargetStatus = APPROVED
```

Two orders (#501 and #502) change from `PENDING` to `APPROVED`; #503 already had the target status.

Logical results may include:

| Segment | Kind | Content |
| --- | --- | --- |
| 1 | UPDATE_COUNT | 2 orders updated |
| 2 | RESULT_SET | 3 orders in batch |
| 3 | UPDATE_COUNT | 1 `batch_jobs` row updated |
| 4 | RESULT_SET | 2 audit rows |
| OUT | AffectedOrders | 2 |

This sequence reflects the procedure's intent. On SQL Server, row-count messages from statements and how the driver surfaces them can affect exact segment order/count visibility. Therefore, JPA code should **iterate by kind** rather than assuming "segment 1 is always 2, segment 2 is always orders" without verifying the environment and output contract.

## 6. Calling the procedure from JPA and registering parameters

Calling pattern with `EntityManager`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;

StoredProcedureQuery procedure =
    em.createStoredProcedureQuery(
        "dbo.usp_process_order_batch"
    );

procedure.registerStoredProcedureParameter(
    "BatchId",
    Long.class,
    ParameterMode.IN
);

procedure.registerStoredProcedureParameter(
    "TargetStatus",
    String.class,
    ParameterMode.IN
);

procedure.registerStoredProcedureParameter(
    "AffectedOrders",
    Integer.class,
    ParameterMode.OUT
);

procedure.setParameter("BatchId", 77L);
procedure.setParameter("TargetStatus", "APPROVED");
```

### 6.1. Parameter modes

| `ParameterMode` | Description |
| --- | --- |
| `IN` | Application passes value into procedure. |
| `OUT` | Procedure assigns value for application to retrieve. |
| `INOUT` | Has both input value and output value. |
| `REF_CURSOR` | Used with databases/providers supporting cursor output via the corresponding mechanism. |

T-SQL's `@AffectedOrders` uses `OUTPUT`, so in JPA it is registered as `ParameterMode.OUT`.

### 6.2. Named and positional parameters

JPA supports appropriate registration by **name** or **position**, for example:

```java
procedure.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
procedure.registerStoredProcedureParameter(
    2, String.class, ParameterMode.IN
);
procedure.registerStoredProcedureParameter(
    3, Integer.class, ParameterMode.OUT
);

procedure.setParameter(1, 77L);
procedure.setParameter(2, "APPROVED");
```

When using positional parameters, follow the exact procedure signature order; never reorder positions because Java variable names differ. Avoid mixing the two registration/binding styles in one call without a clear reason and provider verification.

**Binding named stored procedure parameters** can depend on driver, dialect, and JPA provider version. A given environment might require positional registration even though illustrative code uses names for readability. This is why integration testing against the target database/provider is essential.

## 7. Complete Java example: reading every result segment

We define a data type to hold the segments read without forcing every result set into the same entity.

The code below uses Java 17+ (for `record`) and Jakarta Persistence:

```java
package com.example.batch;

import java.util.ArrayList;
import java.util.List;
import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;

public final class BatchProcedureReader {

    public record Segment(
        int ordinal,
        String kind,
        List<?> rows,
        Integer updateCount
    ) {}

    public record BatchRunResult(
        int affectedOrders,
        List<Segment> segments
    ) {}

    public BatchRunResult run(
            EntityManager em,
            long batchId,
            String targetStatus) {

        StoredProcedureQuery procedure =
            em.createStoredProcedureQuery(
                "dbo.usp_process_order_batch"
            );

        procedure.registerStoredProcedureParameter(
            "BatchId", Long.class, ParameterMode.IN
        );

        procedure.registerStoredProcedureParameter(
            "TargetStatus", String.class, ParameterMode.IN
        );

        procedure.registerStoredProcedureParameter(
            "AffectedOrders", Integer.class, ParameterMode.OUT
        );

        procedure.setParameter("BatchId", batchId);
        procedure.setParameter("TargetStatus", targetStatus);

        List<Segment> segments = new ArrayList<>();
        int ordinal = 0;

        // Run procedure exactly once.
        boolean isResultSet = procedure.execute();

        while (true) {
            if (isResultSet) {
                // Current result set.
                List<?> rows = procedure.getResultList();

                segments.add(new Segment(
                    ordinal++,
                    "RESULT_SET",
                    new ArrayList<>(rows),
                    null
                ));
            } else {
                // Current update count or no more results.
                int count = procedure.getUpdateCount();

                if (count == -1) {
                    break;
                }

                segments.add(new Segment(
                    ordinal++,
                    "UPDATE_COUNT",
                    List.of(),
                    count
                ));
            }

            // Advance to next segment.
            isResultSet = procedure.hasMoreResults();
        }

        // Read OUT after processing result sets/counts.
        Object output =
            procedure.getOutputParameterValue("AffectedOrders");

        int affectedOrders = ((Number) output).intValue();

        return new BatchRunResult(
            affectedOrders,
            List.copyOf(segments)
        );
    }
}
```

### 7.1. Usage

Assuming `em` is created and a transaction is managed appropriately:

```java
BatchProcedureReader reader =
    new BatchProcedureReader();

BatchProcedureReader.BatchRunResult result =
    reader.run(em, 77L, "APPROVED");

System.out.println(
    "Business affected orders: " + result.affectedOrders()
);

for (BatchProcedureReader.Segment segment
        : result.segments()) {

    if ("RESULT_SET".equals(segment.kind())) {
        System.out.println(
            "Result set #" + segment.ordinal()
                + ": " + segment.rows().size() + " rows"
        );
    } else {
        System.out.println(
            "Update count #" + segment.ordinal()
                + ": " + segment.updateCount()
        );
    }
}
```

Here we **record every segment in the order supplied by the provider**. Two result sets can have different row structures, which is why `List<?>` is used instead of casting everything to `List<Order>`.

### 7.2. Why read OUT after the loop?

For procedures returning multiple result sets and update counts, the portable JPA rule is to **process JDBC-style results before retrieving OUT parameters**.

Instead of:

```java
procedure.execute();

Object count =
    procedure.getOutputParameterValue("AffectedOrders");

// And only then try to read result sets...
```

do:

```java
boolean isResultSet = procedure.execute();

// Iterate all result sets and update counts...

Object count =
    procedure.getOutputParameterValue("AffectedOrders");
```

Some JDBC drivers require finishing/advancing through result segments before OUT parameters can be accessed reliably. Even when providers sometimes hide this requirement, **processing result sets/counts before OUT is the safer structure**.

### 7.3. Why use `((Number) output).intValue()`?

An SQL `INT` parameter is usually returned by the provider as `Integer`. Casting through `Number` in the example avoids overly rigid assumptions about numeric wrappers in some environments.

However, the registered JPA type is `Integer.class` and the procedure sets OUT on every path; the example assumes `output` is non-null. In real applications, if OUT can be null, check before converting.

### 7.4. Why still record update counts when OUT exists?

Update counts can be useful to:

- Diagnose procedure behavior.
- Identify which parts of the procedure the driver reports as affecting data.
- Verify the procedure contract in integration tests.
- Detect unexpected changes in result segment ordering.

However, `affectedOrders` is the **named business result**, while the update count list is an **execution detail**. Do not sum all update counts into "number of orders processed"; the `UPDATE` on `batch_jobs` also produces an update count without updating any orders.

## 8. Step-by-step walkthrough of the loop

Suppose the provider exposes the exact sequence:

```text
C0: UPDATE_COUNT(2)
C1: RESULT_SET(3 orders)
C2: UPDATE_COUNT(1)
C3: RESULT_SET(2 audits)
C4: END
```

Loop trace:

| Step | `isResultSet` value | Read API | Data | Next |
| --- | --- | --- | --- | --- |
| 1 | `false` from `execute()` | `getUpdateCount()` | 2 | `hasMoreResults()` to C1 |
| 2 | `true` | `getResultList()` | 3 orders | `hasMoreResults()` to C2 |
| 3 | `false` | `getUpdateCount()` | 1 | `hasMoreResults()` to C3 |
| 4 | `true` | `getResultList()` | 2 audits | `hasMoreResults()` to C4 |
| 5 | `false` | `getUpdateCount()` | -1 | Stop |

`false` appears at steps 1, 3, and 5, yet only **step 5** terminates.

### 8.1. Case where the first segment is already a result set

If the procedure starts with SELECT:

```text
RESULT_SET -> UPDATE_COUNT -> RESULT_SET -> END
```

`execute()` can return `true`. The loop reads the first result set, then moves to the update count, then the next result set as normal.

You do not need a completely different loop just because the first result is a SELECT.

### 8.2. Case with no result sets

A DML-only procedure might return:

```text
UPDATE_COUNT(4) -> END
```

The loop records count 4 and finishes when `getUpdateCount() == -1`.

If `SET NOCOUNT ON` is set or the driver does not expose row counts, you might only observe:

```text
END
```

This **does not prove the procedure did not update data**. To get business counts, use an OUT parameter or an explicitly contracted result.

### 8.3. Case with update count = 0

For instance, re-running the procedure with the same `APPROVED` status:

```text
UPDATE_COUNT(0) -> RESULT_SET -> UPDATE_COUNT(1)
               -> RESULT_SET -> END
```

No order needed a status change, yet the procedure still ran its SELECTs and updated `batch_jobs`. A proper loop still reads every segment.

**This is a crucial test scenario** to catch code that accidentally uses `count == 0` as a stop condition.

## 9. Reading rows from multiple result sets

In the example procedure, the first result set has columns:

```text
order_id | customer_name | status
```

and the second result set has columns:

```text
audit_id | event_type | event_at
```

If you create a stored procedure query **without configuring entity/SQL result mapping**, multi-column results are normally returned as `Object[]` per row; exact scalar types depend on the provider/driver.

Handling example:

```java
List<?> rows = procedure.getResultList();

for (Object row : rows) {
    if (row instanceof Object[] columns) {
        System.out.println(
            java.util.Arrays.toString(columns)
        );
    } else {
        // May be a scalar or an already-mapped type.
        System.out.println(row);
    }
}
```

### 9.1. Do not force every result set into one entity

If the query is created as:

```java
em.createStoredProcedureQuery(
    "dbo.usp_process_order_batch",
    OrderEntity.class
);
```

but the procedure returns **both an order list and an audit list with different column structures**, do not assume every row of every result set can map to `OrderEntity`.

For multiple result sets with different structures, you can:

1. Use raw `List<?>` results and map each set explicitly once the contract is confirmed.
2. Declare multiple matching `@SqlResultSetMapping` entries if supported properly by your provider and JPA version.
3. Split the procedure into separate calls when the data contract becomes overly complex.
4. Use JDBC `CallableStatement` directly if precise control over multiple result sets/driver-specific features is required.

**Do not choose a mapping just because the first query's columns match an entity.** Consider the entire chain of result segments.

### 9.2. Result set order must be documented as a contract

Suppose the application defines:

```text
Result set #1 = orders
Result set #2 = audit events
```

The procedure layer must keep that order stable, and Java code must recognize that **update counts may appear in between**. When storing result sets, you can number **only the result sets themselves** rather than using the ordinal across all segments.

Example:

```java
int resultSetIndex = 0;
boolean isResultSet = procedure.execute();

while (true) {
    if (isResultSet) {
        List<?> rows = procedure.getResultList();

        if (resultSetIndex == 0) {
            // Map order list.
        } else if (resultSetIndex == 1) {
            // Map audit list.
        }

        resultSetIndex++;
    } else {
        int count = procedure.getUpdateCount();
        if (count == -1) {
            break;
        }
        // Record or ignore update count per contract.
    }

    isResultSet = procedure.hasMoreResults();
}
```

If someone later adds a debug SELECT at the start of the procedure, positional mapping will shift off by one. Therefore, **never emit ad-hoc debug SELECTs** from production procedures with a multi-result-set contract.

## 10. Converting each result set to a DTO

Not every application should pass `Object[]` up to the service layer. For clearer code, map into dedicated DTOs.

Example:

```java
package com.example.batch;

public record OrderRow(
    long orderId,
    String customerName,
    String status
) {}

public record AuditRow(
    long auditId,
    String eventType,
    Object eventAt
) {}
```

In the second DTO, `Object eventAt` stays neutral because JPA providers/drivers can return different timestamp types (such as `java.sql.Timestamp`). In real code, normalize to a specific temporal type after confirming the mapping.

### 10.1. Single-row mapper for orders

```java
static OrderRow toOrderRow(Object raw) {
    if (!(raw instanceof Object[] values)
            || values.length != 3) {
        throw new IllegalStateException(
            "Unexpected order result shape"
        );
    }

    long id = ((Number) values[0]).longValue();
    String name = (String) values[1];
    String status = (String) values[2];

    return new OrderRow(id, name, status);
}
```

### 10.2. Single-row mapper for audits

```java
static AuditRow toAuditRow(Object raw) {
    if (!(raw instanceof Object[] values)
            || values.length != 3) {
        throw new IllegalStateException(
            "Unexpected audit result shape"
        );
    }

    long id = ((Number) values[0]).longValue();
    String event = (String) values[1];
    Object at = values[2];

    return new AuditRow(id, event, at);
}
```

This mapping approach illustrates **explicit column-count checks and intentional type conversion**. It assumes the provider returns `Object[]` in SELECT column order. For higher portability, especially across providers, consider `@SqlResultSetMapping` and the driver contract.

### 10.3. Do not guess the result set by row count

A dangerous bug:

```java
if (rows.size() == 3) {
    // Assumes this must be the order list.
}
```

Row counts vary with data. An order result set can have 0, 3, or 300 rows; so can an audit result set. Identify each set by **order/mapping contract**, never by row count.

### 10.4. Do not assume every numeric field is an Integer

An SQL `BIGINT` column should typically map to `Long`, though when receiving unmapped native results, some providers/drivers may use different numeric classes. Converting via `Number.longValue()` in simple examples avoids rigid wrapper casts.

For money or high-precision numbers, preserve `BigDecimal`/precision per mapping; never cast unconditionally to `double`.

## 11. @SqlResultSetMapping with multiple result sets

JPA supports declaring **`@SqlResultSetMapping`** to map returned SQL rows to entities, scalars, or DTOs via constructors.

Example to map the order result set:

```java
@SqlResultSetMapping(
    name = "OrderRowMapping",
    classes = @ConstructorResult(
        targetClass = com.example.batch.OrderRowDto.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "customer_name", type = String.class),
            @ColumnResult(name = "status", type = String.class)
        }
    )
)
```

And audit:

```java
@SqlResultSetMapping(
    name = "AuditRowMapping",
    classes = @ConstructorResult(
        targetClass = com.example.batch.AuditRowDto.class,
        columns = {
            @ColumnResult(name = "audit_id", type = Long.class),
            @ColumnResult(name = "event_type", type = String.class),
            @ColumnResult(name = "event_at")
        }
    )
)
```

These annotations must be placed where JPA allows them (such as on a managed entity), not as standalone Java statements. `OrderRowDto` and `AuditRowDto` need constructors matching parameter order and types.

Example DTO class:

```java
package com.example.batch;

public class OrderRowDto {
    private final Long orderId;
    private final String customerName;
    private final String status;

    public OrderRowDto(
            Long orderId,
            String customerName,
            String status) {
        this.orderId = orderId;
        this.customerName = customerName;
        this.status = status;
    }

    public Long getOrderId() { return orderId; }
    public String getCustomerName() { return customerName; }
    public String getStatus() { return status; }
}
```

When multiple result set mappings are registered, JPA provides an overload accepting mapping names:

```java
StoredProcedureQuery procedure =
    em.createStoredProcedureQuery(
        "dbo.usp_process_order_batch",
        "OrderRowMapping",
        "AuditRowMapping"
    );
```

The list of mappings corresponds to the **order of result sets**, not treating an update count as a result set needing mapping.

### 11.1. Must be verified with the provider and driver

Support for multiple result sets and stored procedure result mapping has practical differences across DBMSs/providers, especially when the procedure also returns update counts and OUT parameters. Having a multi-`resultSetMappings` overload in the JPA API does not mean every dialect/provider implements it identically across all driver configurations.

When using Hibernate ORM, EclipseLink, or another provider, write **integration tests against the real database** for multi-result-set procedures. Check:

- Order of the two result sets.
- Column structure and aliases.
- Actual numeric/timestamp types.
- Interleaved update counts.
- OUT parameters.
- Transaction state after reading everything.

### 11.2. Do not force entity mapping onto reporting data

If a result set returns only a subset of an entity's columns, mapping directly to a managed entity may be inappropriate. JPA entities usually require identity, full field mappings, and lifecycle rules.

For reports or multi-table aggregations, DTO/projection mapping is easier to control. Do not invent a fake entity solely to satisfy a result set without identity.

## 12. @NamedStoredProcedureQuery

Instead of creating the query and registering parameters on every call, JPA also lets you define procedures with annotations.

Example on a managed entity:

```java
@NamedStoredProcedureQuery(
    name = "BatchJob.processOrders",
    procedureName = "dbo.usp_process_order_batch",
    parameters = {
        @StoredProcedureParameter(
            name = "BatchId",
            mode = ParameterMode.IN,
            type = Long.class
        ),
        @StoredProcedureParameter(
            name = "TargetStatus",
            mode = ParameterMode.IN,
            type = String.class
        ),
        @StoredProcedureParameter(
            name = "AffectedOrders",
            mode = ParameterMode.OUT,
            type = Integer.class
        )
    }
)
```

This is an annotation fragment; to run it, place it on an appropriate managed class, import `jakarta.persistence.*`, and ensure the entity/persistence unit includes the named procedure definition.

Usage:

```java
StoredProcedureQuery procedure =
    em.createNamedStoredProcedureQuery(
        "BatchJob.processOrders"
    );

procedure.setParameter("BatchId", 77L);
procedure.setParameter("TargetStatus", "APPROVED");
```

Afterward, still use the `execute()`, `getResultList()`, `getUpdateCount()`, and `hasMoreResults()` loop.

### 12.1. NamedStoredProcedureQuery does not resolve multiple results automatically

The annotation **centralizes procedure name, parameter, and mapping metadata**, but does not collapse a stream of multiple result sets/update counts into a single `List<?>`. If the procedure returns multiple segments, the code must still iterate each segment per contract.

Some named procedure configurations can specify `resultClasses` or `resultSetMappings`. For result sets with different structures, pick matching mappings and verify provider compatibility.

## 13. OUT, INOUT, and REF_CURSOR

A procedure can combine parameters with result sets.

### 13.1. OUT

Example:

```java
procedure.registerStoredProcedureParameter(
    "AffectedOrders",
    Integer.class,
    ParameterMode.OUT
);
```

After executing and processing results appropriately:

```java
Integer affectedOrders =
    (Integer) procedure.getOutputParameterValue(
        "AffectedOrders"
    );
```

With the SQL Server procedure shown earlier, OUT is assigned the number of orders actually updated.

### 13.2. INOUT

For a procedure with a parameter that both accepts and outputs a value:

```java
procedure.registerStoredProcedureParameter(
    "CurrentSequence",
    Long.class,
    ParameterMode.INOUT
);

procedure.setParameter("CurrentSequence", 100L);
```

After execution:

```java
Long updatedSequence =
    (Long) procedure.getOutputParameterValue(
        "CurrentSequence"
    );
```

`INOUT` serves two roles: accepting an initial value and returning the value after the procedure processes it. Do not skip binding the input if the procedure requires it.

### 13.3. REF_CURSOR is a separate case

Some DBMSs (commonly noted with Oracle, PostgreSQL, and differing call conventions) use **cursor outputs**. JPA provides `ParameterMode.REF_CURSOR`:

```java
procedure.registerStoredProcedureParameter(
    "result_cursor",
    void.class,
    ParameterMode.REF_CURSOR
);
```

This snippet only illustrates the mode. **Do not assume `void.class` or that cursor name is portable across all DBMSs/providers.** Oracle/PostgreSQL/drivers have specific requirements for types, parameter names/positions, how transactions keep cursors open, and how results are read.

Specifically, the SQL Server procedure illustrated earlier uses **ordinary SELECT statements returning result sets**, not an OUT `REF_CURSOR`. Do not mix the two models just because both involve the word "result."

### 13.4. Portable result processing order

When a stored procedure returns JDBC-style results and OUT parameters, follow this principle order:

```text
1. Register parameters.
2. Bind IN and INOUT.
3. execute().
4. Read result sets and update counts.
5. Read OUT/INOUT parameter values.
6. End transaction / close context.
```

This order reduces the risk of hitting driver differences related to output values and result set resources.

## 14. What does SET NOCOUNT on SQL Server change?

In SQL Server, `SET NOCOUNT` controls whether affected-row-count messages are sent for many T-SQL statements.

### 14.1. SET NOCOUNT OFF

```sql
SET NOCOUNT OFF;
```

The driver can receive row-count messages. This helps demonstrate how update counts appear alongside result sets.

However, remember:

- The number of update counts exposed by the JPA provider does not necessarily equal the number of `UPDATE` statements you see in source.
- Procedures with triggers/nested procedures/additional SQL statements may produce extra counts.
- Some clients/providers skip or coalesce certain messages.
- Do not rely on the positional ordinal of an update count if you need a stable business figure.

### 14.2. SET NOCOUNT ON

```sql
SET NOCOUNT ON;
```

Commonly used in production stored procedures when the application does not need per-statement row-count messages. Output can be cleaner, but:

**Enabling NOCOUNT ON does not mean UPDATEs do not run.** It affects the row-count messages sent, not the data modification itself.

If the application needs "number of orders processed," an OUT parameter assigned promptly from `@@ROWCOUNT` or a result set with an `affected_orders` field is usually much clearer.

### 14.3. @@ROWCOUNT vs getUpdateCount()

In T-SQL:

```sql
UPDATE dbo.orders
SET status = @TargetStatus
WHERE batch_id = @BatchId
  AND status <> @TargetStatus;

SET @AffectedOrders = @@ROWCOUNT;
```

`@@ROWCOUNT` is a value in the **T-SQL execution context of the procedure**, representing the row count affected by the relevant statement.

`getUpdateCount()` is the result **exposed by the JPA provider/driver to Java** at a specific segment in the result stream.

The two numbers may coincide in simple cases, but should not be treated as equivalent APIs. An OUT parameter assigned by the procedure itself offers a stronger, clearer business contract when multiple DML statements exist.

## 15. Should you sum all update counts?

Suppose a procedure runs:

```text
UPDATE orders            -> 2
UPDATE batch_jobs        -> 1
UPDATE notification_log  -> 4
```

The sum is 7, yet **7 is not the number of orders**. It is merely the total affected rows across all segments reported by the driver.

Thus, meanings differ:

| Metric | Possible meaning |
| --- | --- |
| Update count of `UPDATE orders` | Rows in `orders` affected by that statement. |
| Update count of `UPDATE batch_jobs` | Rows in `batch_jobs` modified. |
| Update count of `INSERT audit` | Audit rows inserted. |
| OUT `AffectedOrders` | Orders whose status changed per procedure contract. |
| Row count of orders result set | Orders returned by SELECT, not necessarily updated orders. |

If an order was already at the target status, it can appear in the orders result set while **not being updated this time**.

### 15.1. Do not use `rows.size()` in place of an update count

```java
List<?> orders = procedure.getResultList();

int affected = orders.size(); // Not necessarily the number of changed orders!
```

In our example, `orders.size() == 3` whereas `AffectedOrders == 2`.

`rows.size()` is only the number of rows **returned by the current SELECT**. It does not indicate how many rows were modified.

### 15.2. Update count = 0 does not necessarily mean business failure

If a procedure is designed to be idempotent (only updating when status differs from target), running a second time may change **0 orders** because all are already `APPROVED`. That can be a valid outcome.

However, a non-existent batch ID can also yield update count 0. If you need to distinguish "missing batch" from "valid batch with nothing to change," the procedure must have explicit validation/OUT status logic.

## 16. Iterating multiple result sets without excessive memory

`getResultList()` returns a list of results. If a procedure returns millions of rows, storing every `List<?>` from multiple result sets inside one object can consume large amounts of RAM.

The `BatchProcedureReader` class earlier recorded every `Segment` into a list to **illustrate the traversal mechanism**; it is not an optimal design for massive data exports.

For large datasets, consider:

- Selecting only needed columns inside the procedure.
- Splitting requirements into paginated procedures/queries if the domain allows.
- Avoiding returning full audit history in a call that only needs batch status.
- Using JDBC streaming/cursors with an appropriate driver if JPA does not meet requirements.
- Designing lightweight DTOs/projections instead of instantiating thousands of managed entities.
- Monitoring result set sizes and how long connections/transactions are held.

Do not assume setting `setMaxResults(100)` on `StoredProcedureQuery` portably limits every result set inside a procedure. With multiple result sets, limiting mechanisms and execution behavior differ across providers/drivers; enforce limits inside the procedure itself or use another verified API approach.

## 17. When to read results and transaction lifecycle

A stored procedure can perform DML. Therefore, it must be called inside a **valid transaction** if the application wants changes committed/rolled back as a unit.

With Java SE `RESOURCE_LOCAL`:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        BatchProcedureReader reader =
            new BatchProcedureReader();

        BatchProcedureReader.BatchRunResult result =
            reader.run(em, 77L, "APPROVED");

        // Can inspect result and business invariants.

        tx.commit();

        System.out.println(
            "Affected orders: " + result.affectedOrders()
        );
    } catch (RuntimeException ex) {
        try {
            if (tx.isActive()) {
                tx.rollback();
            }
        } catch (RuntimeException rollbackEx) {
            ex.addSuppressed(rollbackEx);
        }
        throw ex;
    }
} finally {
    em.close();
}
```

**Order: execute → process results → commit → report success.**

Do not report "orders updated successfully" merely because `execute()` returned a Boolean. Constraint errors or optimistic/concurrency issues can still occur inside the transaction; the provider or database may roll back.

### 17.1. Flush before procedure when pending changes exist

Suppose within the same `EntityManager`, the application modified a managed entity without flushing yet, and the procedure needs to read the new state.

```java
OrderEntity order = em.find(OrderEntity.class, orderId);
order.setStatus("READY");

// The procedure may read directly from the orders table.
// If it needs the newly edited data, consider flushing.
em.flush();

callProcedure(em);
```

`em.flush()` synchronizes pending changes to the database **inside the transaction**, but **does not commit**.

If the procedure reads the table via SQL and business rules require seeing the new state, an intentional flush can be necessary. Do not assume every stored procedure call automatically flushes pending changes across every provider/flush mode.

### 17.2. Procedures modifying the database can make managed entities stale

Conversely:

```java
OrderEntity order = em.find(OrderEntity.class, orderId);

callProcedureThatUpdatesOrder(em, orderId);

// Java order may still hold the old status.
```

The JPA persistence context does not automatically know about changes a procedure executes directly in the database. If you continue using a previously loaded managed entity, you may need:

```java
em.refresh(order);
```

or:

```java
em.clear();
OrderEntity fresh = em.find(OrderEntity.class, orderId);
```

**Be careful:** `refresh()` can overwrite unflushed entity changes; `clear()` detaches all managed entities, which can prevent unflushed changes from being synchronized. Design explicit data flows rather than applying these commands blindly as a default reflex.

### 17.3. OUT parameter does not mean committed

Even if:

```java
int affected = ((Number)
    procedure.getOutputParameterValue("AffectedOrders")
).intValue();
```

returns `2`, those updates may still sit inside an **uncommitted** transaction. If the transaction rolls back afterward, those two rows are not durably modified as the procedure tentatively executed.

Therefore, when returning API results, distinguish:

- "The procedure reported affecting 2 rows inside the transaction."
- "The transaction committed successfully."

Those two statements do not always mean the same thing.

## 18. With Spring `@Transactional` and JTA

In a Spring application, transactions are normally managed by the framework:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BatchApplicationService {

    @PersistenceContext
    private EntityManager em;

    private final BatchProcedureReader reader =
        new BatchProcedureReader();

    @Transactional
    public BatchProcedureReader.BatchRunResult process(
            long batchId, String targetStatus) {
        return reader.run(em, batchId, targetStatus);
    }
}
```

Here:

- `@Transactional` declares the transaction boundary.
- Do not manually call `em.getTransaction().begin()` on a Spring/container-managed `EntityManager`.
- The procedure and other JPA operations can participate in the corresponding transaction, depending on transaction manager configuration.
- Commit occurs after the method returns via the transaction interceptor; commit-stage exceptions can still reach the caller.

### 18.1. Do not swallow exceptions to report success

Avoid:

```java
@Transactional
public boolean process(long id) {
    try {
        // Stored procedure updates data...
        return true;
    } catch (RuntimeException ex) {
        return false; // Can mask errors and interfere with rollback policy.
    }
}
```

If a persistence error invalidates the transaction, catching and returning normally can lead to commit errors or unclear outcomes. Let the transaction manager roll back per policy, or explicitly mark rollback-only if you must handle the exception inside the transaction.

### 18.2. Resource-local vs JTA

`EntityTransaction` is only for `EntityManager`s belonging to a `RESOURCE_LOCAL` persistence unit. A JTA `EntityManager` has transactions coordinated by the container/transaction manager; do not use `em.getTransaction()` to begin/commit manually.

Regardless of transaction type, **the rules for iterating `StoredProcedureQuery` result sets and update counts remain separate logic** that must be handled properly.

## 19. Resource lifecycle when reading multiple results

A procedure with multiple result sets can hold JDBC resources, statements, and connections longer than a small `SELECT`.

Good practices:

1. Open `EntityManager` within a clear unit-of-work scope.
2. Begin the transaction before procedure DML operations.
3. Iterate result sets/update counts in proper order.
4. Retrieve OUT parameters after processing required segments.
5. Close/release resources via the `EntityManager`/transaction lifecycle or framework-managed mechanism.
6. Never return an unprocessed `StoredProcedureQuery` out of a service and close the `EntityManager`.
7. Avoid keeping a database transaction open while streaming a large HTTP response to a client.

### 19.1. Do not share a `StoredProcedureQuery` across threads

`StoredProcedureQuery` is bound to an `EntityManager` and holds mutable state: registered parameters, bindings, execution state, and the result-segment cursor.

Never store one instance as a singleton so multiple requests call `execute()`/`hasMoreResults()` on it. That can interleave request data and is not thread-safe JPA usage.

### 19.2. Do not use `hasMoreResults` to peek ahead

Suppose a procedure has four result segments. If thread A calls `hasMoreResults()` to "check" and thread B calls next, both advance the result cursor. Even within a single thread, calling it multiple times without reading the current segment skips results.

The clearest structure is **one sequential loop with one owner of the `StoredProcedureQuery`**, rather than letting multiple service layers manipulate the cursor.

## 20. Counting rows from SELECT vs counting rows from UPDATE

A procedure that both updates and SELECTs has at least three kinds of counts:

### 20.1. Rows affected by an UPDATE statement

```java
int updateCount = procedure.getUpdateCount();
```

This is the count reported by the driver/provider for the **current update count segment**.

### 20.2. Rows in a result set returned by SELECT

```java
List<?> rows = procedure.getResultList();
int selectedRows = rows.size();
```

This is the row count in **one specific result set**, not representative of all procedure segments.

### 20.3. Business metric computed by the procedure

```java
int affectedOrders = ((Number)
    procedure.getOutputParameterValue("AffectedOrders")
).intValue();
```

This is an **OUT parameter** determined by the SQL logic.

Comparison example:

| Metric | Value |
| --- | ---: |
| UPDATE changing order statuses | 2 |
| SELECT returning all orders in batch | 3 |
| UPDATE marking `batch_jobs` | 1 |
| SELECT audit rows | 2 |
| OUT `AffectedOrders` | 2 |

If the API wants "number of approved orders," that might be 3; "number of orders whose status changed" is 2; "number of audit entries" is 2. Name and define these concepts explicitly.

**Do not return an ambiguous `affectedRows` field if callers cannot tell which statement it refers to.**

## 21. Why isn't `executeUpdate()` the main API for multiple result sets?

`Query.executeUpdate()` is used for UPDATE/DELETE queries and some stored procedures designed to return only a single update count.

However, for a procedure with:

```text
UPDATE -> SELECT -> UPDATE -> SELECT
```

`executeUpdate()` is not the right mechanism to traverse all result segments. It does not replace the sequence:

```java
execute()
getResultList()
getUpdateCount()
hasMoreResults()
```

Therefore:

- If a procedure performs only one DML operation and the application only needs the row count, a specialized update API may fit depending on the provider.
- If a procedure has multiple result sets or multiple update counts, use **`execute()` and the traversal loop**.
- If you only need the business count of modified records, consider an OUT parameter and a clearly contracted procedure rather than inferring from an arbitrary count.

### 21.1. `getSingleResult()` is not how to fetch the second result set

`getSingleResult()` means fetching one result under a single-row contract, not "get result #1" or "get the next result set."

For a procedure returning multiple sets, do not write:

```java
Object first = procedure.getSingleResult();
Object second = procedure.getSingleResult();
```

expecting two calls to advance across two result sets automatically. You must manage state via `hasMoreResults()`.

## 22. Should you use JDBC `CallableStatement` directly?

JPA is convenient when the project already uses `EntityManager`, mappings, and transactions. However, **complex multi-result-set stored procedures** are an area subject to significant DBMS/driver/provider differences.

JDBC provides a lower-level API:

```java
CallableStatement stmt =
    connection.prepareCall("{call dbo.usp_process_order_batch(?, ?, ?)}");
```

With JDBC, you can iterate:

```java
boolean isResultSet = stmt.execute();

while (true) {
    if (isResultSet) {
        try (ResultSet rs = stmt.getResultSet()) {
            // Read rows of the current result set.
        }
    } else {
        int count = stmt.getUpdateCount();
        if (count == -1) {
            break;
        }
        // Handle current update count.
    }

    isResultSet = stmt.getMoreResults();
}
```

The logic pattern mirrors JPA, while JDBC grants direct control over `ResultSet`, statement/cursor handling, and driver-specific capabilities.

### 22.1. When to consider JDBC?

- Streaming very large row counts using driver-supported mechanisms.
- Precise control over multiple result sets with differing schemas.
- JPA provider does not support a DBMS-specific cursor/OUT parameter type.
- JDBC-specific requirements for fetch size, multiple active result sets, or metadata.
- Handling detailed update counts or warnings not fully surfaced by the JPA layer.

If an application using Spring/JPA moves one operation to JDBC, **coordinate transaction/connection sharing properly** rather than opening a separate connection and assuming it joins the `EntityManager`'s transaction.

### 22.2. Do not mix JDBC ResultSets and JPA carelessly

When using raw JDBC, code must close `ResultSet`, `CallableStatement`, and manage connections per framework rules. If JPA and JDBC share a database, using two connections in different transactions can cause the procedure to see different state or lack shared atomicity.

Choose tools based on actual requirements rather than assuming JPA always covers every specialized procedural feature of a DBMS.

## 23. Result-reading order mistakes and how to fix them

### Mistake 1 — Calling `getResultList()` only once

```java
procedure.execute();
List<?> rows = procedure.getResultList();
```

If the first segment is an update count, this can be invalid. If the procedure has multiple result sets, the code also misses later segments.

**Right approach:** check `execute()` and iterate using `hasMoreResults()`.

### Mistake 2 — Looping only while `hasMoreResults()` returns true

```java
while (procedure.hasMoreResults()) {
    procedure.getResultList();
}
```

This skips the first segment and can stop at an update count.

**Right approach:** handle the first segment from `execute()`, then advance results; when Boolean is `false`, check `getUpdateCount()`.

### Mistake 3 — Treating `false` as an error or completion

`execute() == false` or `hasMoreResults() == false` may simply indicate a **current update count**.

**Right approach:** check `getUpdateCount()`.

### Mistake 4 — Treating update count = 0 as completion

`0` is a valid DML result.

**Right approach:** treat only `-1` as signaling no current update count in the `false` branch of the loop.

### Mistake 5 — Calling `execute()` multiple times to get multiple result sets

Doing so can re-run the procedure and repeat update side effects.

**Right approach:** `execute()` once, `hasMoreResults()` to advance within the same execution.

### Mistake 6 — Using `getSingleResult()` instead of `hasMoreResults()`

`getSingleResult()` is not a next-result-set command.

**Right approach:** call `getResultList()` on each result-set segment and `hasMoreResults()` to advance.

### Mistake 7 — Reading OUT before processing result sets

May not be portable across drivers, especially with multiple result sets and update counts.

**Right approach:** iterate all segments first, then retrieve the OUT parameter.

### Mistake 8 — Summing all update counts into processed orders

A procedure may update multiple tables. Total affected rows do not represent one uniform business meaning.

**Right approach:** read a dedicated OUT parameter or explicitly named result.

### Mistake 9 — Using `rows.size()` instead of updated row count

A result set can contain rows that were not modified this run.

**Right approach:** distinguish selected row count from affected row count.

### Mistake 10 — Mapping every result set to one entity class

Sets may have different columns and types.

**Right approach:** define separate mappings/DTOs per each set's contract.

### Mistake 11 — Guessing the result set type by row count

Both orders and audits can happen to have 2 rows.

**Right approach:** identify results by controlled ordering or explicit mappings.

### Mistake 12 — Assuming SQL Server `NOCOUNT ON` prevents DML from running

`NOCOUNT` controls row-count messages, not the `UPDATE`/`DELETE` itself.

**Right approach:** read the OUT contract or verify committed data.

### Mistake 13 — Thinking `StoredProcedureQuery` refreshes the persistence context automatically

Procedures modify the database while already-loaded managed entities can become stale.

**Right approach:** flush before calling when needed; intentionally refresh/clear/reload after calling.

### Mistake 14 — Returning success before commit

A populated OUT parameter does not prove the transaction committed.

**Right approach:** commit successfully before confirming the business outcome.

### Mistake 15 — Sharing a `StoredProcedureQuery` across threads

The result cursor and parameter bindings are mutable state.

**Right approach:** one query/context per unit of work.

### Mistake 16 — Not testing against a real database/provider

Multi-result-set support depends on the driver/dialect and how SQL emits row counts.

**Right approach:** integration tests on the exact DBMS, driver, and JPA provider used in production.

## 24. Mandatory test cases

For a stored procedure with multiple result segments, build a minimal integration test suite:

| Scenario | What to verify |
| --- | --- |
| At least one row changes status | OUT `affectedOrders` and post-UPDATE data are accurate. |
| Zero rows need changing | Update count 0 (if exposed) does not skip subsequent result sets. |
| Batch does not exist | Distinguish empty result from business error per contract. |
| Orders result set is empty | Subsequent segments are still read. |
| Audit result set is empty | Empty result set is not mistaken for end of sequence. |
| Update count precedes SELECT | `execute() == false` is handled properly. |
| Update count between two SELECTs | `hasMoreResults() == false` does not stop early. |
| OUT parameter | Readable after iterating segments. |
| Procedure raises DB error | Transaction rolls back; success is not returned. |
| Procedure modifies already-loaded managed data | Context can be stale; reload flow handles it properly. |
| Toggling `NOCOUNT ON`/`OFF` | Application does not hard-depend on exact count segment counts. |
| Upgrading driver/provider version | Multi-result-set contract remains supported. |

### 24.1. Why use a real database?

Mocking `StoredProcedureQuery` can prove your Java loop picks the right branches, but **cannot verify**:

- How many update counts the driver returns.
- Segment ordering from the stored procedure.
- When OUT parameters become available.
- Java types for `BIGINT`, `DATETIME2` columns.
- How the provider applies `@SqlResultSetMapping`.
- Transaction rollback when SQL Server raises an error mid-procedure.

Those points must be verified with **integration tests** on a real environment or suitable container database. This lesson does not require running tests; this is how testing should be designed when implementing real systems.

### 24.2. Do not test update counts with brittle assumptions

If the application's contract is "`AffectedOrders = 2`", tests should prioritize:

1. OUT parameter `AffectedOrders` equals 2.
2. Order statuses after commit are correct.
3. Both result sets contain expected contents.

If you need to assert exact update counts, document that it is **the contract of the chosen procedure and driver**, not a universal portable JPA guarantee.

## 25. Empty results, nulls, and errors

Do not lump every edge case into one category.

### 25.1. Empty result set

```java
List<?> rows = procedure.getResultList();

if (rows.isEmpty()) {
    // Valid result set containing zero rows.
}
```

After reading it, you can still call `hasMoreResults()` for subsequent segments.

### 25.2. Update count = 0

```java
int count = procedure.getUpdateCount();

if (count == 0) {
    // Statement reported affecting zero rows.
}
```

More result sets may still follow.

### 25.3. No current update count

```java
int count = procedure.getUpdateCount();

if (count == -1) {
    // In the non-result-set branch of the loop,
    // this signals no more segments remain to read.
}
```

Do not call `getUpdateCount()` arbitrarily right when `execute() == true` and infer everything is done; at that moment the current segment is a result set, and `-1` from the API does not describe the next segment.

### 25.4. Null OUT parameter

A procedure can set OUT to NULL, or leave it unassigned by logic. If the contract allows null, check:

```java
Object value =
    procedure.getOutputParameterValue("SomeOptionalOut");

if (value == null) {
    // Handle per business contract.
}
```

Do not evaluate `((Number) value).intValue()` before knowing `value` is non-null.

### 25.5. Procedure throws an error

An error inside SQL/the procedure can surface as `PersistenceException` or a related provider-translated exception. When the procedure contains DML, handle transaction rollback and do not treat rows already read from earlier result sets as committed.

## 26. Security and impact control

Calling a stored procedure **is not automatically safer** than writing JPQL. A procedure can bulk-update or delete data.

Principles:

1. **Validate inputs:** valid batch ID, status in allowed set, batch size limits.
2. **Restrict execution privileges:** do not let every caller invoke a procedure with database-wide update privileges.
3. **Enforce tenant boundaries:** in multi-tenant systems, the procedure must verify or receive tenant ID from a trusted source.
4. **Never concatenate strings into uncontrolled dynamic SQL inside the procedure:** JPA parameters only protect how Java passes values; hand-built dynamic SQL inside the procedure remains dangerous.
5. **Control transactions:** procedures with side effects need proper rollback or idempotency handling.
6. **Minimize returned data:** do not return sensitive fields in a result set just because the procedure can SELECT across multiple tables.
7. **Log selectively:** log transaction IDs, result kinds, durations, and appropriate counts; avoid logging personal data row by row.

### 26.1. Callers must not pick procedure names from input

Never do:

```java
String procedureName = request.getParameter("procedure");

em.createStoredProcedureQuery(procedureName);
```

without a strict whitelist and authorization checks. `procedureName` is a **privileged DB operation identifier**, not a safe parameter value simply because `StoredProcedureQuery` binds IN params.

### 26.2. OUT values do not replace authorization

A procedure can return `AffectedOrders = 2` even if the caller was unauthorized to touch those two orders unless the procedure and application layer enforce permissions. **A technically valid query result does not prove security or business validity.**

## 27. Optimizing multi-result procedure design

A procedure returning multiple result sets can reduce round trips between application and database, but also makes **the communication contract more complex**.

When designing, consider:

- Each result set has a **stable column schema** and clear naming.
- Avoid accidental debug `SELECT`s that shift ordering.
- OUT parameters serve clear business purposes.
- Avoid relying on update counts from auxiliary DML when business logic needs an exact number.
- Establish a consistent `SET NOCOUNT` policy on SQL Server.
- Version and migrate procedures alongside the application.
- Maintain integration tests verifying multiple result sets and counts.
- Avoid returning huge row counts in a single call.
- Define a clear error code/exception contract when a step fails.

### 27.1. When should a procedure be split?

If a single procedure currently does everything:

```text
Update orders
-> Fetch orders
-> Fetch audits
-> Fetch statistics
-> Fetch customer history
-> Fetch related products
```

it can become hard to maintain:

- The multi-result-set contract breaks easily when editing SQL.
- Provider mapping becomes complex.
- One result segment can grow huge.
- Hard to authorize datasets independently.
- Hard to paginate each result set independently.

Depending on the use case, you can split into **a command procedure** returning OUT/summary and **dedicated queries** for reports. However, if multiple result sets require a consistent snapshot in one processing pass, keeping them in one procedure/transaction can be a reasonable choice.

There is no rule that "more SELECTs in a procedure is always faster." Measure workload, round trips, and result overhead.

## 28. API service handling example

A service can transform procedure outputs into a clear DTO instead of returning `StoredProcedureQuery` to the HTTP layer.

Example business result:

```java
public record ProcessBatchResponse(
    long batchId,
    int affectedOrders,
    int resultSetCount,
    int updateCountParts
) {}
```

The application can transform:

```java
BatchProcedureReader.BatchRunResult raw =
    reader.run(em, batchId, "APPROVED");

int resultSetParts = 0;
int updateCountParts = 0;

for (BatchProcedureReader.Segment segment
        : raw.segments()) {

    if ("RESULT_SET".equals(segment.kind())) {
        resultSetParts++;
    } else if ("UPDATE_COUNT".equals(segment.kind())) {
        updateCountParts++;
    }
}

ProcessBatchResponse response =
    new ProcessBatchResponse(
        batchId,
        raw.affectedOrders(),
        resultSetParts,
        updateCountParts
    );
```

This is a DTO summarizing what was read. In a real application, the response should return the **business data requested by the client**, without needing to expose auxiliary JDBC update count segment totals.

### 28.1. Do not return 200/204 before transaction completion

With Spring-managed transactions, the method return still passes through the transaction interceptor before reaching the HTTP layer. If commit fails, the exception must propagate properly.

With manual Java SE management, only return a success response after `tx.commit()` succeeds.

### 28.2. APIs do not need to know how many counts the driver exposed

A REST client normally wants:

```json
{
  "batchId": 77,
  "affectedOrders": 2
}
```

rather than:

```json
{
  "firstJdbcCount": 2,
  "secondJdbcCount": 1,
  "thirdJdbcCount": 0
}
```

Thus, count traversal belongs inside the persistence/adapter layer; the application layer exposes a stable business contract.

## 29. Practice scenarios

### Exercise 1 — UPDATE before SELECT

A stored procedure returns:

```text
UPDATE_COUNT(5)
RESULT_SET(10 rows)
END
```

**Question:** What does `execute()` normally return when the first segment exposed is `UPDATE_COUNT`?

**Explanation:** `false`. Code must call `getUpdateCount()` first, handle 5, then call `hasMoreResults()` to advance to the result set.

### Exercise 2 — `false` does not mean completion

A procedure returns:

```text
RESULT_SET
UPDATE_COUNT(2)
RESULT_SET
END
```

**Question:** Why does a loop that only runs while `hasMoreResults() == true` fail?

**Explanation:** When the next step is an update count, `hasMoreResults()` returns `false` even though more segments remain. Check `getUpdateCount()` and continue.

### Exercise 3 — Update count 0

A procedure runs twice with the same target status. On the second run, `UPDATE orders` modifies zero rows.

**Question:** Should the loop stop when count is 0?

**Explanation:** No. `0` is a valid update count; continue to read subsequent result sets.

### Exercise 4 — `getResultList()` at the wrong time

```java
boolean first = procedure.execute(); // false due to update count
List<?> rows = procedure.getResultList();
```

**Explanation:** Do not call `getResultList()` if the current result is not a result set. Read `getUpdateCount()` when Boolean is `false`, unless `-1` signals completion.

### Exercise 5 — OUT parameter with multiple SELECTs

A procedure has two SELECTs and OUT `AffectedOrders`.

**Question:** What should the portable processing order be?

**Explanation:** `execute()`, iterate result sets/counts, then `getOutputParameterValue(...)`.

### Exercise 6 — Two counts with different meanings

There is `UPDATE orders` (2 rows) and `UPDATE batch_jobs` (1 row).

**Question:** Does the sum 3 mean three orders were updated?

**Explanation:** No. Two orders and one batch record were updated. Use a clearly named OUT parameter such as `AffectedOrders = 2`.

### Exercise 7 — First result set is empty

A procedure returns:

```text
RESULT_SET(0 rows)
RESULT_SET(4 rows)
END
```

**Question:** When `getResultList().isEmpty()`, are results finished?

**Explanation:** Not necessarily. An empty result set is still a valid result segment. Call `hasMoreResults()` to read the next segment.

### Exercise 8 — Wrong mapping type

A procedure returns an orders set and an audit set with different columns, yet the query declares every result set as `OrderEntity.class`.

**Explanation:** Mapping can fail or produce bad data. Choose multiple matching `@SqlResultSetMapping`s or map each set explicitly to DTOs.

### Exercise 9 — `NOCOUNT ON`

A procedure uses `SET NOCOUNT ON` and no update counts are visible from the driver.

**Question:** Can you conclude the procedure updated zero rows?

**Explanation:** No. `NOCOUNT` affects row-count messages; rely on the OUT contract/data and transaction.

### Exercise 10 — Unwanted audit rows

An API only needs the count of orders whose status changed, yet the procedure returns 100,000 audit rows.

**Explanation:** Change the procedure contract or separate APIs/queries per need. Avoid using a stored procedure returning massive data just to read one OUT parameter when the architecture can avoid it.

### Exercise 11 — Re-executing the procedure

```java
procedure.execute();
procedure.execute();
```

**Question:** Do two calls fetch two result sets?

**Explanation:** No. This can execute the procedure twice, repeating update side effects. Use `hasMoreResults()`.

### Exercise 12 — Direct update makes entity stale

Entity `Order#501` was loaded with `em.find` before the procedure. The procedure changes status and returns a result set.

**Explanation:** Managed `Order#501` may retain its old status in the persistence context. If fresh state is needed, use refresh/clear/reload deliberately without discarding unflushed changes.

### Exercise 13 — Rollback after reading OUT

The procedure reports `AffectedOrders = 2`, then the transaction fails and rolls back.

**Question:** Can you tell the client two orders changed successfully?

**Explanation:** No. OUT describes impact during execution; transaction rollback means changes were not committed.

### Exercise 14 — Null OUT value

A procedure allows `AffectedOrders` to be null when the batch ID is missing.

**Explanation:** Check for null before calling `Number.intValue()`; classify "batch not found" per the business contract.

### Exercise 15 — Portability testing

The JDBC driver for the same procedure is upgraded. Previously the app saw 2 update counts; now it sees 3.

**Explanation:** Inspect SQL/`NOCOUNT`/driver/provider behavior. If the contract only needs `AffectedOrders` and two result sets, the business layer should not depend on auxiliary count totals.

## 30. Self-check questions

**1. Can `StoredProcedureQuery` return more than one result set?**

Yes, depending on the procedure, DBMS, driver, and JPA provider.

**2. Can `StoredProcedureQuery` return update counts interleaved with result sets?**

Yes; this is why both segment kinds must be traversed.

**3. What does `execute() == true` mean?**

The first result is a result set, not a claim that the transaction committed.

**4. Does `execute() == false` mean the procedure failed?**

No. The first result may be an update count or there may be no result of that kind.

**5. Does `hasMoreResults()` only inspect without changing position?**

No. It advances to the next result segment.

**6. Does `hasMoreResults() == false` guarantee everything is finished?**

No. The next segment may be an update count.

**7. When should `getResultList()` be called?**

When the current result is a result set.

**8. What does `getUpdateCount() == 0` mean?**

A valid update count of 0; not a termination signal.

**9. How is `getUpdateCount() == -1` used in the loop?**

In the non-result-set branch, it indicates there is no current update count and serves as the termination point.

**10. Why not call `execute()` multiple times to fetch the next result set?**

Because it executes the procedure, potentially re-running DML.

**11. When should OUT parameters be read if there are multiple JDBC results?**

After processing all result sets and update counts.

**12. Is `getResultList().size()` the number of updated rows?**

No. It is the number of rows returned by SELECT in the current result set.

**13. Should you sum every update count to return `affectedOrders`?**

No, if the procedure updates multiple tables or different kinds of records.

**14. Does `SET NOCOUNT ON` in SQL Server prevent UPDATEs?**

No. It affects row-count messages, not DML execution.

**15. Is multiple result-set support identical across all DBMSs?**

No. SQL dialects, drivers, and providers determine many practical details.

**16. Can one entity result class be used for two result sets with different columns?**

No. Provide matching mappings per set or handle raw/DTOs.

**17. What is `@SqlResultSetMapping` used for?**

Describing how SQL results map to entities, scalars, or DTOs.

**18. Does `@NamedStoredProcedureQuery` automatically consume every result set?**

No. It declares procedure metadata; traversal code must still be right.

**19. Do bulk updates from a procedure automatically refresh managed entities already loaded in the persistence context?**

Do not assume so; the context can be stale.

**20. Is having an OUT parameter equal to 2 enough to confirm durable deletion/updates?**

No. The transaction must still commit successfully.

**21. When should JDBC `CallableStatement` be considered?**

When complex multi-result-set or driver-specific features are needed that the JPA layer does not support reliably.

**22. Why are integration tests against a real database required?**

Because count totals, segment order, column types, and OUT/cursor behavior depend on the DBMS/driver/provider.

**23. Should an open `StoredProcedureQuery` be returned out of a service after closing the `EntityManager`?**

No. The query and its results depend on the persistence context/connection lifecycle.

**24. Does an empty result set prove the procedure has no more results?**

No. Further update counts or result sets may remain.

## 31. Core takeaways

When calling a stored procedure from JPA, **a single `execute()` can produce a whole sequence of result sets and update counts**. Therefore, the application must process **according to the current state**, not assume every procedure returns only one `List<?>` or one affected row count.

Foundational workflow:

```java
boolean isResultSet = procedure.execute();

while (true) {
    if (isResultSet) {
        List<?> rows = procedure.getResultList();
        // Process rows.
    } else {
        int count = procedure.getUpdateCount();

        if (count == -1) {
            break;
        }

        // Handle update count, including count = 0.
    }

    isResultSet = procedure.hasMoreResults();
}

// After processing result sets/counts:
Object out = procedure.getOutputParameterValue("AffectedOrders");
```

Remember four decisive distinctions:

1. **`execute()` and `hasMoreResults()` report result kinds**, not direct business success/failure.
2. **`false` does not mean out of results**; check `getUpdateCount()`, and `0` differs from `-1`.
3. **SELECT row counts, update counts, and OUT parameters are three distinct concepts**; return the right metric for the business logic.
4. **Procedures updating the database do not automatically refresh the persistence context or commit transactions**; handle flushing, reloading, exceptions, and commits properly.

Finally, **returning multiple result sets is not fully portable across DBMSs, JDBC drivers, and JPA providers**. For production use, explicitly define each result set's schema/order, row-count policy, OUT parameters, mappings, and transactions; then verify with integration tests on a real database. Following these practices ensures the application reads every procedure result completely, avoiding missed data or inaccurate update counts.
