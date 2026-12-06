# Distinguishing JDBC Batch from Multi-Row INSERT

JDBC batch and multi-row `INSERT` can both make writing many records more efficient, but they operate at two different layers. JDBC batch groups executions through the JDBC API; multi-row `INSERT` expresses multiple value tuples directly inside **a single SQL statement**.

In MyBatis, `ExecutorType.BATCH` is how you use JDBC's batch mechanism. An XML statement with `<foreach>` generating `VALUES (...), (...)` builds a single multi-row statement and can run under the `SIMPLE` executor. Seeing a collection of input elements alone is not enough to conclude which mechanism is being used.

## 1. Two Foundational Models

### JDBC Batch

The prepared SQL has a single set of placeholders:

```sql
INSERT INTO product_import (id, tenant_id, sku, display_name)
VALUES (?, ?, ?, ?)
```

The application binds multiple parameter sets and adds them to the batch:

```text
Row 1 parameters -> addBatch
Row 2 parameters -> addBatch
Row 3 parameters -> addBatch
                 -> executeBatch
```

### Multi-Row INSERT

The application builds one statement containing multiple placeholder tuples:

```sql
INSERT INTO product_import (id, tenant_id, sku, display_name)
VALUES (?, ?, ?, ?),
       (?, ?, ?, ?),
       (?, ?, ?, ?)
```

This is a single SQL execution containing three rows. There is no need to call `addBatch` just because the statement has multiple VALUES tuples.

| Aspect | JDBC batch | Multi-row INSERT |
|---|---|---|
| Primary layer of expression | JDBC API and executor | SQL syntax |
| Template SQL | Usually one row per bind in common examples | One statement containing multiple VALUES tuples |
| Typical mapper call | Call single-row method multiple times | Call list-accepting method once |
| MyBatis executor | `BATCH` when MyBatis should accumulate commands | Can use `SIMPLE` |
| Placeholders for N rows, K columns | K-placeholder SQL template, N parameter sets in batch | One statement with roughly N × K placeholders |
| Receiving results | Batch results after flush/execution | Result of a single statement |

This table describes the application-side model. The driver may optimize how statements are transmitted to the server, so it is not a claim about the final packet count or network round trips.

## 2. Drivers May Rewrite Batches into Multi-Row SQL

A JDBC driver can transform a batch of eligible INSERTs into a multi-values form when sending them to the database. In that case:

```text
Application API: JDBC batch
How driver sends it: may be multi-row INSERT or another optimization
```

For example, MySQL Connector/J has the `rewriteBatchedStatements` option governing rewriting prepared INSERT/REPLACE statements during batch execution. Rewrite support, generated keys, and update counts have specific conditions; see the [Connector/J documentation](https://dev.mysql.com/doc/connector-j/en/connector-j-connp-props-performance-extensions.html).

Therefore, do not treat the two concepts as completely separate network mechanisms. Distinguish first which API is being used, where the result contract lives, and who controls the SQL shape.

Also do not assume a single flush always equals exactly one round trip. Driver, statement type, payload size, protocol limits, and configuration all matter.

## 3. A Shared Mapper Setup for Comparison

Suppose table:

```sql
CREATE TABLE product_import (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(100) NOT NULL,
    display_name VARCHAR(200)
);
```

The example uses application-supplied IDs to avoid coupling the comparison to generated-key retrieval. With Java 17:

```java
package com.example.imports;

public record ProductRow(Long id, Long tenantId, String sku, String displayName) {
}
```

Mapper:

```java
package com.example.imports;

import java.util.List;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    @Insert({
        "INSERT INTO product_import (id, tenant_id, sku, display_name)",
        "VALUES (#{row.id}, #{row.tenantId}, #{row.sku},",
        "        #{row.displayName,jdbcType=VARCHAR})"
    })
    int insertOne(@Param("row") ProductRow row);

    int insertMany(@Param("rows") List<ProductRow> rows);
}
```

`insertOne` has its SQL in an annotation. `insertMany` is defined separately in XML within the same namespace, without duplicating statement `insertOne`.

Real inputs must be validated for ID, tenant, SKU, string lengths, and authorization before or within the appropriate business workflow. Subsequent snippets assume valid data and a registered Mapper.

## 4. Approach 1: Calling insertOne via ExecutorType.BATCH

```java
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

public void insertUsingJdbcBatch(List<ProductRow> rows) {
    if (rows == null || rows.isEmpty()) {
        return;
    }

    try (SqlSession session = sqlSessionFactory.openSession(ExecutorType.BATCH, false)) {
        try {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            int pending = 0;

            for (ProductRow row : rows) {
                mapper.insertOne(row); // Do not treat the immediate return as the real update count.
                pending++;
                if (pending == 500) {
                    verifyPlainInsertBatch(session.flushStatements());
                    pending = 0;
                }
            }
            if (pending > 0) {
                verifyPlainInsertBatch(session.flushStatements());
            }
            session.commit();
        } catch (RuntimeException | Error failure) {
            try {
                session.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

This snippet resides in a component provided with `sqlSessionFactory`. The number `500` is merely an example flush interval, not a universal optimum for all systems.

Under the BATCH executor, a write call queues work into the batch and returns an internal marker value rather than the row count processed by the database. Thus, do not write:

```java
int rows = mapper.insertOne(row);
if (rows != 1) {
    // Concluding failure here violates the BATCH contract.
}
```

You must inspect results at the appropriate flush/execution step. How MyBatis groups and executes batches is shown in [BatchExecutor](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/BatchExecutor.html).

## 5. Reading JDBC Batch Update Counts

Minimal verification example for a batch of single-row plain INSERTs:

```java
import java.sql.Statement;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;

private static void verifyPlainInsertBatch(List<BatchResult> results) {
    for (BatchResult result : results) {
        for (int count : result.getUpdateCounts()) {
            if (count == Statement.EXECUTE_FAILED) {
                throw new IllegalStateException("A batch command was reported as failed");
            }
            if (count == Statement.SUCCESS_NO_INFO) {
                continue; // Succeeded, but the driver did not provide an exact row count.
            }
            if (count != 1) {
                throw new IllegalStateException("Unexpected update count for plain INSERT: " + count);
            }
        }
    }
}
```

`SUCCESS_NO_INFO` must not be added as a negative number to a record total. It means the statement executed successfully without an exact row count. If business logic must prove per-operation cardinality, verify driver capabilities or use an appropriate verification mechanism; this helper does not turn "unknown count" into proof of "exactly one row".

When a batch command fails, the driver may stop or continue depending on its behavior; the exception and update counts array do not always share the same shape. JDBC constants and contracts are described in the [Statement API](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html).

For upserts, IGNORE clauses, triggers, or other SQL variants, row count semantics can differ from plain INSERT. Do not apply the helper above as a universal check for every operation.

## 6. Approach 2: Building One Multi-Row INSERT with foreach

XML for `insertMany`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.imports.ProductMapper">
    <insert id="insertMany">
        INSERT INTO product_import (id, tenant_id, sku, display_name)
        VALUES
        <foreach collection="rows" item="row" separator=",">
            (#{row.id}, #{row.tenantId}, #{row.sku},
             #{row.displayName,jdbcType=VARCHAR})
        </foreach>
    </insert>
</mapper>
```

Calling with a standard executor:

```java
public void insertUsingMultiRowSql(List<ProductRow> rows) {
    if (rows == null || rows.isEmpty()) {
        return;
    }

    try (SqlSession session = sqlSessionFactory.openSession(ExecutorType.SIMPLE, false)) {
        try {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            int inserted = mapper.insertMany(rows);
            if (inserted != rows.size()) {
                throw new IllegalStateException("Inserted row count mismatch");
            }
            session.commit();
        } catch (RuntimeException | Error failure) {
            try {
                session.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

This row-count check assumes the database/driver and plain INSERT report total inserted rows per the active contract. It does not apply directly to all conflict-handling variants or specialized statements.

In this approach, `<foreach>` generates multiple VALUES tuples in one SQL statement. It does not call `addBatch` per element. Each `#{...}` remains a bound parameter, not raw string interpolation. Multi-row INSERT examples are also covered in the [Mapper XML documentation](https://mybatis.org/mybatis-3/sqlmap-xml.html#insert-update-and-delete).

Empty collections must be handled upfront, because a statement without any VALUES tuple is invalid. A large `List` must also not be fed into a single unbounded statement merely because the Mapper accepts a collection.

## 7. SQL Size and Bind Parameter Counts Scale Differently

Suppose each row has four bound values:

| Row count | Single multi-row INSERT | JDBC batch with single-row template |
|---|---|---|
| 10 | Roughly 40 placeholders in the statement | 4-placeholder template, 10 parameter sets |
| 1,000 | Roughly 4,000 placeholders | 4-placeholder template, 1,000 parameter sets |
| 10,000 | Roughly 40,000 placeholders | 4-placeholder template, 10,000 parameter sets |

JDBC batch still requires memory to hold parameter data, driver state, and related objects. It is not zero-cost just because the SQL template is short. Driver rewrites may also combine parameter sets into larger statements.

Multi-row INSERT easily hits database-specific limits on parameter count, statement length, packet size, or row count. The SQL also changes shape as the row count varies, which can affect statement reuse.

Choose chunk sizes based on data width, database/driver limits, network latency, and measurement. The MyBatis Dynamic SQL library also distinguishes multi-row insert from batch insert and notes parameter-count costs in its [INSERT documentation](https://mybatis.org/mybatis-dynamic-sql/docs/insert.html).

## 8. Batch Requires Matching SQL and Call Order to Group Effectively

MyBatis BATCH groups consecutive calls when the SQL matches the same mapped statement. Do not assume it automatically reorders all work by SQL across arbitrary positions in a list.

```text
A, A, A -> Can form one suitable batch group.
A, B, A -> Not automatically combined into a single A group.
```

Dynamic SQL varying the column list also creates different shapes:

```sql
INSERT INTO product_import (id, sku) VALUES (?, ?)
```

```sql
INSERT INTO product_import (id, sku, display_name) VALUES (?, ?, ?)
```

Those shapes are not the same SQL template even though both insert products. You can group data by shape when business rules allow, but do not reorder operations if doing so affects constraints, generated keys, or inter-operation dependencies.

Interleaving a SELECT among BATCH calls can trigger an early batch flush when the database needs to be queried. Do not design a flush schedule based solely on loop counters if queries or other mechanisms inside the loop affect execution.

## 9. Combining Both Is Possible, but Understand Both Sizes

You can invoke multiple `insertMany` statements through `ExecutorType.BATCH`:

```text
Statement 1: INSERT with 100 rows -> added to batch.
Statement 2: INSERT with 100 rows -> added to batch.
Statement 3: INSERT with 20 rows  -> different shape.
Flush the corresponding groups.
```

This is a batch of multi-row statements. It does not make total size unlimited and still requires verifying update counts, errors, and generated keys.

In many use cases, starting with one simpler strategy is easier to measure and diagnose: either a batch of single-row INSERTs, or multi-row SQL with moderate chunks. Only combine them with a clear reason and performance evidence.

## 10. Flush, Statement Success, and Commit Are Distinct Milestones

| Milestone | Meaning |
|---|---|
| Calling Mapper in BATCH | May only enqueue work |
| Batch flush | Commands execute and return corresponding results |
| `insertMany` with SIMPLE returns | Statement has executed under the standard contract |
| Transaction commit | Accepts the transaction's changes |

Neither approach guarantees full data durability just because a Mapper call or a flush succeeded.

In the BATCH example, flushing every 500 rows still commits only once at the end. That remains a single transaction spanning the entire input set, potentially holding locks and resources for a long time. Flushing bounds part of the batch state; it does not split the transaction.

If you want to commit per chunk, you must explicitly accept that the job can complete partially. Checkpoints, retries, and duplicate-processing guards are required. Rolling back a later chunk does not undo an earlier committed chunk.

## 11. Mid-Dataset Failures Have Different Contracts

With JDBC batch, some commands may have already executed before another fails; the driver and database determine how executed portions are reported. With multi-row SQL, multiple rows belong to one statement, yet options like conflict handling and database transactionality still shape the outcome.

Do not infer from API shape that all rows automatically roll back. If the application needs the entire set to be atomic, use a proper transaction, disable auto-commit, and roll back at the owner upon failure.

A test should intentionally place a failing record in the middle of the dataset—such as a duplicate key—and inspect data using an independent connection after the transaction ends. Merely inspecting a counts array or catching an exception does not prove no committed changes remain.

When retrying after a failure, determine whether the previous transaction rolled back or if commit outcome is unknown. Re-inserting the entire set can create duplicates if earlier work committed per chunk or through another mechanism.

## 12. Generated Keys Must Be Verified per Combination

The examples use pre-supplied IDs to avoid mixing key retrieval into the comparison. If the database generates IDs:

- BATCH may assign keys only after execution/flush.
- Multi-row INSERT may return multiple keys, but support and ordering depend on the driver/database.
- The `keyProperty` path must point to the right object or collection.
- Driver rewrites and upsert variants can alter how counts/keys are returned.
- A single first key is not enough to derive all remaining keys by incrementing by one.

Do not assume `@SelectKey` reading "last identity" can accurately assign individual IDs to a batch of multiple objects. Choose an appropriate mechanism and verify with real data and configuration.

Having an ID populated in Java also does not prove the transaction committed. A database rollback does not automatically reset in-memory fields.

## 13. Spring Integration and Executor Selection

In Spring Boot with MyBatis-Spring, the BATCH executor typically requires an appropriate template/configuration, and Mappers must use that path. Do not open a raw session manually inside a Spring transaction and assume it commits alongside injected Mappers.

Also do not arbitrarily switch executors inside a transaction that already has a session bound to another executor. Design consistent session/template scopes with the transaction manager.

One XML `insertMany` does not require setting `defaultExecutorType=BATCH` for the whole application. You can keep SIMPLE for normal paths and choose a multi-row write strategy for the specific use case, instead of changing the meaning of every update count across the application.

## 14. Choosing and Measuring by Use Case

| Need | Points to consider |
|---|---|
| Small/medium batch of rows in one statement | Multi-row SQL can be direct and easy to call |
| Many writes sharing the same SQL template | JDBC batch is worth benchmarking |
| Many similar UPDATE/DELETEs | JDBC batch is not limited to INSERT |
| Very large input dataset | Define chunks, memory budget, and transactions clearly |
| Need exact per-command results | Verify driver counts, `SUCCESS_NO_INFO`, and error reporting |
| Need generated IDs per object | Verify key mapping for the exact chosen strategy |

A fair measurement requires identical data, schema/indexes, commit boundaries, driver, and rewrite settings. If one approach commits per row while the other commits once, results do not merely reflect batch versus multi-row SQL.

Important test cases include empty sets, a final chunk smaller than standard size, null values, a failing record mid-set, rollback, generated keys if applicable, and realistic data widths. Track total time, execution count, memory, connection hold time, and locks.

JDBC batch is an execution-grouping mechanism at the JDBC layer; multi-row INSERT is a SQL shape. Understanding both layers keeps executor choice, Mapper design, result inspection points, and transaction boundaries clear instead of conflating every list-accepting operation with a single batch mechanism.