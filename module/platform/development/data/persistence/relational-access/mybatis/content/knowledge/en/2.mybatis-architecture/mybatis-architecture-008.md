# Executor and the Coordination Mechanism for Queries and Updates

## Lesson Objectives

When a Mapper method is invoked, MyBatis must decide whether to use cached results, whether to reuse statements, when to send batch commands down to JDBC, and when to complete transactions. The component coordinating these tasks is the **Executor**.

In the **Architecture** chapter of the **MYBATIS** module, understanding the Executor helps you write SQL explicitly and explain how parameters, results, resources, and transactions coordinate together. This knowledge is the foundation for using Mappers, `SqlSession`, `resultMap`, dynamic SQL, `TypeHandler`, caching, batching, and Spring Boot integration in a controlled way.

After this lesson, you can:

- Trace a Mapper call from `SqlSession` down to JDBC and back.
- Distinguish the Executor from handlers that process statements, parameters, and results.
- Choose among `SIMPLE`, `REUSE`, and `BATCH` based on execution behavior.
- Explain the effects of queries, updates, flush, commit, and rollback.
- Recognize common mistakes when testing or tuning data access flows.

## 1. Where Does the Executor Sit in the MyBatis Architecture?

Executor is an internal abstraction used by `SqlSession` to coordinate queries and updates. In standard usage, the application calls Mappers or `SqlSession`; it does not need to instantiate an Executor itself.

```mermaid
flowchart TD
    A[Application Service] --> B[Mapper proxy]
    B --> C[SqlSession]
    C --> D[Executor]
    D --> E[StatementHandler]
    E --> F[ParameterHandler]
    E --> G[JDBC Statement]
    G --> H[Database]
    H --> G
    G --> I[ResultSetHandler]
    I --> D
    D --> C
    C --> A
```

The diagram shows the main responsibility relationships, not every internal method call. When caching or batching is active, a Mapper call may not immediately produce a SQL execution at the DB at that moment.

| Component | Main Responsibility |
| --- | --- |
| Mapper proxy | Translates Java method calls into mapped statement operations |
| `SqlSession` | Provides query, update, flush APIs, and manages usage lifecycle |
| `MappedStatement` | Describes the statement: ID, command type, SQL generation, mappings, and options |
| `Executor` | Coordinates caching, statement strategy, batching, and transaction operations |
| `StatementHandler` | Prepares and executes the JDBC statement according to command type |
| `ParameterHandler` | Binds parameter values into the statement |
| `ResultSetHandler` | Reads and maps JDBC results into Java results |
| `TypeHandler` | Converts between Java values and JDBC types when binding or reading |

The Executor does not rewrite SQL to fix a wrong JOIN, does not decide business rules, and does not replace the DB's query optimizer. Selecting an Executor strategy changes how MyBatis organizes execution of the declared SQL.

## 2. Objects Coordinated by the Executor

### 2.1. MappedStatement: Statement Identifier and Policy

With Mapper XML, namespace combined with statement ID forms the mapped statement identifier:

```text
example.inventory.StockMapper.findById
example.inventory.StockMapper.decreaseStock
```

`MappedStatement` contains info needed for execution: operation type, SQL generation source, result mappings, statement options, and policies such as `useCache` or `flushCache`.

A mapped statement is not equivalent to a `PreparedStatement` living for the entire lifetime of the application. Metadata can be reused across many sessions, whereas JDBC resources have a different lifecycle.

### 2.2. BoundSql: Concrete SQL of a Single Call

After processing dynamic SQL against the input, MyBatis has a `BoundSql` describing the concrete SQL, parameter mappings, and additional info needed for binding.

```sql
SELECT id, stock FROM product WHERE id = ?
```

Different inputs can produce different SQL shapes:

```sql
SELECT id, stock FROM product WHERE stock >= ?

SELECT id, stock FROM product WHERE stock >= ? AND id > ?
```

This difference affects cache keys, statement reuse potential, and batch grouping. Looking solely at the Mapper method name is not enough to assert two calls have identical execution behavior.

### 2.3. Transaction: Underlying Transaction Resource

Executor coordinates with the `Transaction` abstraction to obtain connections, commit, rollback, and close resources according to the configured mechanism.

Distinguish:

- **Executor:** MyBatis's execution coordination strategy.
- **Connection:** JDBC connection carrying transaction state at the driver/DB layer.
- **Transaction manager:** component managing transaction boundaries, belonging either to direct MyBatis mechanisms or to Spring when integrated.

Executor does not create a distributed transaction simply because multiple Mappers are called. Statements needing atomicity must actually participate in the same resource and appropriate transaction boundary.

## 3. Query Flow: When Does the Executor Touch the DB?

Consider the call:

```java
ProductStock product = mapper.findById(101L);
```

For an ordinary list/object query, the processing flow can be pictured as follows:

1. The Mapper and `SqlSession` determine the mapped statement, input, and result type.
2. MyBatis produces concrete SQL along with parameter binding info.
3. The Executor checks relevant cache conditions.
4. If no suitable cached result exists, the Executor delegates execution to `StatementHandler`.
5. `ParameterHandler` binds data; JDBC executes the SQL.
6. `ResultSetHandler` reads results and performs mapping.
7. Results are returned; caching is applied per the corresponding policy.

```mermaid
flowchart TD
    A[Query via SqlSession] --> B{Second-level cache applies and has result?}
    B -- Yes --> R[Return result]
    B -- No --> C{Local cache has result?}
    C -- Yes --> R
    C -- No --> D[Select or prepare statement]
    D --> E[Bind parameters]
    E --> F[Execute JDBC]
    F --> G[Map results]
    G --> H[Process cache per policy]
    H --> R
```

The diagram applies to the standard query path and does not cover every branch such as cursors, stored procedures, custom result handlers, or nested queries. Those branches have their own cache conditions and resource lifecycles.

### 3.1. Cache Keys Contain More Information Than the Method Name

The cache key of an ordinary query combines data such as:

- Mapped statement ID.
- `RowBounds` offset and limit.
- Concrete SQL after dynamic SQL processing.
- Input values relevant to binding.
- Environment ID when an environment is configured.

Therefore, `findById(101L)` and `findById(102L)` do not share results just because they call the same method. Conversely, two inputs producing the same SQL and the same query-relevant values can yield the same cache key even if they are two different Java objects.

### 3.2. Cache Hits Change How Logs Read

If the same query is called twice within one session and the first result remains in the local cache, the second call may not generate a new JDBC round-trip:

```text
Mapper called 2 times
SQL executed at DB only 1 time
```

Mapper call counts do not always equal SQL execution counts. When measuring performance or testing query counts, determine which layer you are measuring.

### 3.3. Mapping Can Trigger Additional Queries

Association mapping via nested selects can trigger extra queries when constructing or accessing related objects, depending on loading configuration. The Executor participates in coordination, yet does not automatically merge them into a JOIN.

Hence, choosing `REUSE` or `BATCH` does not automatically solve N+1. SQL and mapping design must be examined to reduce query counts when needed.

## 4. BaseExecutor and CachingExecutor

### 4.1. Shared Logic in BaseExecutor

`BaseExecutor` is the base class for `SimpleExecutor`, `ReuseExecutor`, and `BatchExecutor`. It centralizes shared behaviors:

- Managing local cache and query-serving state.
- Coordinating certain association-loading and nested-query scenarios.
- Managing transaction reference and closed state.
- Providing the processing skeleton for query, update, flush, commit, and rollback.
- Delegating concrete execution to each strategy.

This separation allows common rules to be reused while the statement-usage strategy can vary.

### 4.2. CachingExecutor Is the Wrapper for Second-Level Cache

When the corresponding cache mechanism is enabled, `CachingExecutor` can wrap the inner execution Executor:

```text
SqlSession
    → CachingExecutor
        → SimpleExecutor / ReuseExecutor / BatchExecutor
            → JDBC
```

`CachingExecutor` coordinates second-level caching with the transaction lifecycle. The inner Executor remains responsible for statement strategy and local cache.

Having this wrapper alone does not mean every query uses the second-level cache. The namespace needs proper cache configuration, the statement must allow caching, and the call path must satisfy application conditions.

### 4.3. Two Cache Levels Do Not Have the Same Scope

| Attribute | Local cache, often called first-level | Second-level cache |
| --- | --- | --- |
| Architectural attachment | Executor/session | Namespace cache or cache-reference relationship |
| Shared across sessions | Not shared like second-level cache | Possible, after appropriate completion steps |
| Role | Avoids repeated queries and aids result processing within the same context | Reuses results across sessions |
| Related policies | `localCacheScope`, clear, update, commit, rollback | `cacheEnabled`, cache configuration, `useCache`, `flushCache` |

With `localCacheScope=SESSION`, local cache can live across multiple queries until cleared by rules. With `STATEMENT`, local cache data is cleared when the outermost query call completes; MyBatis may still need temporary state while processing a query tree.

Setting `useCache="false"` on a select mainly relates to the statement's second-level cache usage. Do not use this attribute as the sole way to disable local cache.

## 5. Three Executor Strategies

### 5.1. SIMPLE: Creating a Statement for Each Execution

`SimpleExecutor` prepares a statement for each execution needing JDBC. After normal operations, the statement is closed per the processing flow; cursor results have their own lifecycle and must be closed properly.

```text
update A → prepare → bind → execute → close
update B → prepare → bind → execute → close
```

`SIMPLE` is the common default choice, easy to follow in logs and well-suited to many CRUD flows.

`SIMPLE` does not mean each command auto-commits. Commit timing depends on the transaction and auto-commit setting, not solely on the Executor name.

### 5.2. REUSE: Reusing Statements Within Executor Scope

`ReuseExecutor` retains reusable statements keyed by concrete SQL within that Executor's context:

```text
SQL A → prepare statement A → bind parameter set 1 → execute
SQL A → reuse statement A   → bind parameter set 2 → execute
SQL B → prepare statement B → bind parameters       → execute
```

Operations still execute per call. `REUSE` does not group multiple updates into a JDBC batch.

Reuse capability has limits:

- Scope is bound to the Executor/session; not an application-wide statement store.
- Dynamic SQL generating different SQL strings affects reusability.
- Flushing or ending the transaction/lifecycle can close held statements.
- Reusing a statement does not guarantee the DB skips all parsing or planning steps; this also depends on driver, DB, and configuration.

If results are served from cache, a query may not need to reuse any statement. Result caching and execution-resource reuse are two different mechanisms.

### 5.3. BATCH: Accumulating Updates for Batch Execution

`BatchExecutor` binds parameters and uses JDBC batching for eligible update operations. A Mapper call may only append the command to the batch without executing `executeBatch()` yet:

```text
update with parameter set 1 → addBatch
update with parameter set 2 → addBatch
update with parameter set 3 → addBatch
flush → executeBatch → receive JDBC results
```

`BATCH` does not turn multiple selects into an aggregate query and does not rewrite SQL into `INSERT ... VALUES (...), (...)`. It uses JDBC batching; drivers may apply their own optimizations.

Grouping is based on the concrete SQL and mapped statement being accumulated. Consecutive calls with the same statement and same SQL shape generally have favorable grouping conditions:

```text
A → A → A       typically groups into one corresponding batch
A → B → A       may form three groups per accumulation order
```

Do not think of this as a mechanism that groups every identical SQL across the entire session regardless of position. Reordering input can increase grouping opportunities, but should only be done when ordering carries no business meaning.

### 5.4. Comparison Table

| Criterion | SIMPLE | REUSE | BATCH |
| --- | --- | --- | --- |
| Statement | Prepared for each execution | Reusable by SQL within Executor | Keeps statement and eligible batch groups |
| Updates at JDBC | Per call | Per call | May wait until flush |
| Row count from update call | Normally available immediately | Normally available immediately | Not yet actual per-command row count |
| Primary focus | Simple execution flow | Reducing repeated statement creation where eligible | Organizing multiple writes in batches |
| Watch out | Transaction boundaries must still be right | Not a result cache | Errors and row counts may surface at flush |

There is no universally fastest choice. SQL shape, operation count, network latency, driver, indexes, contention, and commit overhead all affect outcomes.

## 6. Update Flow and Cache Invalidation

Consider a stock-decrement operation:

```sql
UPDATE product
SET stock = stock - ?
WHERE id = ? AND stock >= ?
```

The flow typically includes:

1. `SqlSession` identifies the update mapped statement.
2. Executor handles cache invalidation for the corresponding scopes.
3. The concrete strategy executes immediately or adds the operation to a batch.
4. The caller receives an immediate result or waits for batch results.
5. The transaction is committed or rolled back at the designed boundary.

Underneath, calling an update clears the local cache. For second-level cache, invalidation follows statement/cache policy; insert, update, and delete mapped statements usually have default `flushCache` appropriate for write operations.

Note:

- Local cache can be cleared before knowing the updated row count. An update affecting `0` rows does not mean local cache is definitely preserved.
- Second-level cache does not track every table across the whole DB. Other namespaces querying the same data need properly coordinated cache design.
- Other applications or JDBC statements outside MyBatis's cache mechanism can modify data without the cache knowing automatically.

Caching does not replace transaction consistency or application-level data invalidation strategies.

## 7. Flush, Commit, and Rollback

### 7.1. Batch Flush Sends Pending Commands to JDBC

With `BATCH`, `flushStatements()` executes pending update groups and returns a `BatchResult` list:

```java
List<BatchResult> results = session.flushStatements();
```

After flush, the DB may have executed the commands, acquired locks, or detected constraint violations. If the transaction has not committed and the DB supports rolling back those changes, they still belong to work that can be rolled back.

**Flush does not mean commit.** Flushing after each data chunk can limit pending commands, yet does not turn chunks into independent transactions.

### 7.2. Queries Can Trigger Early Batch Execution

When a select genuinely enters `BatchExecutor`'s DB query path, pending batches are flushed before the query executes. Interleaving writes and reads can defeat the intention of accumulating a large batch:

```text
queue update A
queue update B
select needing DB access
    → flush A and B
    → execute select
```

Keep the condition "genuinely enters the DB query path": returning a result from cache or another path must not be mechanically assumed to have run `executeBatch()`.

Re-reading within the same transaction can see that transaction's own changes after statements have executed. This does not prove data is committed for other transactions to observe.

### 7.3. Commit Coordinates Flush and Transaction

When using MyBatis directly with session-managed JDBC transactions, commit includes processing pending operations needing execution and then completing the transaction per the configured mechanism.

If flush fails, commit cannot be considered successful. The application must handle the error and roll back at the proper transaction boundary.

Second-level cache has a mechanism to buffer changes per transaction lifecycle. Collected cacheable entries do not necessarily appear immediately to other sessions. Beyond explicit commit, closing a session and finishing a read-only session can also participate in finalizing cache state depending on usage. Do not use cache as proof that a write transaction committed at the DB.

### 7.4. Rollback Discards Uncommitted Work

Distinguish:

- Commands still in the batch not yet executed: pending work is discarded along the rollback flow.
- Commands already flushed to the DB but uncommitted: rolling back the transaction reverts changes if they fall within rollbackable scope.

A failed batch may already have executed several commands successfully before the driver reported an error. Thus, "batch threw an exception" does not mean "no command ran." Atomicity requires transactions, DB support, and proper rollback.

With auto-commit, you do not have the same rollback guarantee for a sequence of updates as when they are inside an explicit transaction. Do not use auto-commit for examples requiring all-or-nothing semantics.

## 8. Example: Stock Update Needing Immediate Row Count

### 8.1. Model and Mapper

The example uses a minimal table; IDs are supplied externally:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    stock INTEGER NOT NULL
);

INSERT INTO product (id, stock) VALUES (101, 10);
```

Result object:

```java
package example.inventory;

public class ProductStock {
    private Long id;
    private Integer stock;

    public ProductStock() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Integer getStock() {
        return stock;
    }

    public void setStock(Integer stock) {
        this.stock = stock;
    }
}
```

Mapper interface:

```java
package example.inventory;

import org.apache.ibatis.annotations.Param;

public interface StockMapper {
    ProductStock findById(@Param("id") long id);

    int decreaseStock(
        @Param("id") long id,
        @Param("quantity") int quantity
    );
}
```

Corresponding Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.inventory.StockMapper">
    <resultMap id="stockResult" type="example.inventory.ProductStock">
        <id property="id" column="id" />
        <result property="stock" column="stock" />
    </resultMap>

    <select id="findById" resultMap="stockResult">
        SELECT id, stock
        FROM product
        WHERE id = #{id}
    </select>

    <update id="decreaseStock">
        UPDATE product
        SET stock = stock - #{quantity}
        WHERE id = #{id}
          AND stock &gt;= #{quantity}
    </update>
</mapper>
```

Assume the Mapper is registered and `SqlSessionFactory` is connected to the DB. No second-level cache is declared in this XML so local cache and updates can be observed easily.

### 8.2. Using SIMPLE and Explicit Transactions

The following method lives in a service using MyBatis directly. Session types are imported from `org.apache.ibatis.session`, and `StockMapper` belongs to the package above:

```java
public void reserve(
        SqlSessionFactory factory,
        long productId,
        int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("Quantity must be greater than 0");
    }

    try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
        try {
            StockMapper mapper = session.getMapper(StockMapper.class);
            int affected = mapper.decreaseStock(productId, quantity);

            if (affected != 1) {
                throw new IllegalStateException(
                    "Product does not exist or insufficient stock"
                );
            }

            // Related write operations must share this same transaction.
            session.commit();
        } catch (RuntimeException ex) {
            session.rollback();
            throw ex;
        }
    }
}
```

`false` in `openSession` selects non-auto-commit in the example. Checking for a positive quantity is necessary: a negative number could cause subtraction in SQL to increase stock unintentionally.

With `SIMPLE`, the update call has an immediate result to inspect. The `stock >= quantity` condition is checked inside the DB update statement, reducing the risk of reading stock and computing the new value in Java before writing.

This pattern illustrates the basic flow. In complete infrastructure code, if rollback also fails, preserve the original cause alongside the rollback error details for diagnostics.

## 9. Same Mapper with BATCH: Result Contract Changes

Do not take the previous section's code, simply replace `SIMPLE` with `BATCH`, and keep checking `affected != 1` right after each call.

With `BATCH`, the immediate `int` returned from update is a value serving MyBatis's batch mechanism, not the actual row count. Row counts must be obtained from results after flush.

The example below reserves one unit for each product. It requires the driver to return exact row counts; if the driver reports unknown, the example intentionally fails so it does not falsely assert stock was sufficient:

```java
import java.sql.Statement;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

// Method placed in a service using MyBatis directly.
public void reserveOneEach(
        SqlSessionFactory factory,
        List<Long> productIds) {
    if (productIds == null || productIds.isEmpty()) {
        throw new IllegalArgumentException("List must contain data");
    }
    for (Long id : productIds) {
        if (id == null) {
            throw new IllegalArgumentException("ID must not be null");
        }
    }

    try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
        try {
            StockMapper mapper = session.getMapper(StockMapper.class);

            for (Long id : productIds) {
                mapper.decreaseStock(id, 1);
                // Do not draw conclusions on affected row count here.
            }

            List<BatchResult> results = session.flushStatements();
            for (BatchResult result : results) {
                for (int count : result.getUpdateCounts()) {
                    if (count == Statement.SUCCESS_NO_INFO) {
                        throw new IllegalStateException(
                            "Driver did not provide exact row counts"
                        );
                    }
                    if (count != 1) {
                        throw new IllegalStateException(
                            "A product did not update exactly one row"
                        );
                    }
                }
            }

            session.commit();
        } catch (RuntimeException ex) {
            session.rollback();
            throw ex;
        }
    }
}
```

The illustrative methods belong in an appropriate Java class, with `StockMapper` in the same package or imported. The lesson does not include factory-building configuration or application startup code.

Read batch results accurately:

- `BatchResult` represents one execution group, not necessarily one Mapper call.
- Update counts report the outcomes of commands in the group as returned by the driver.
- `Statement.SUCCESS_NO_INFO` means execution succeeded without providing row count; it is not equivalent to `1`.
- `Statement.EXECUTE_FAILED`, if it appears in related batch information, is not a successful update row count. Many errors are reported via exceptions at flush time.
- If IDs repeat, the example deducts one unit per occurrence. To allow each product to appear only once, validate or normalize input per business rules.

For problems needing an immediate decision after each conditional update, `SIMPLE` is usually easier to control. `BATCH` fits when batch-level checking is acceptable and the driver has been verified against the target DB.

With large datasets, periodic flushing can reduce pending parameters and statements held in memory. Yet very long transactions can still hold locks and DB resources for a long time even with multiple flushes. If also splitting commits, you must accept that already-committed groups are not reverted by a failure in a later group.

## 10. Executor in Spring-Integrated Applications

When using MyBatis with Spring, Mappers normally operate via `SqlSessionTemplate` and transaction resources are managed by Spring.

Key principles:

1. Place transaction boundaries at the appropriate business layer via Spring's transaction mechanism.
2. Let Spring manage commit, rollback, and resource release within that context.
3. Do not manually open a session mid-flow and assume the new session shares the same transaction as Spring-managed Mappers.
4. Do not arbitrarily change Executor type within an active transaction that already has a session bound to a different type; configuration and usage scope must stay consistent.

Conceptual example for a service with an injected Mapper:

```java
@Transactional
public void reserve(long productId, int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("Quantity must be greater than 0");
    }
    int affected = stockMapper.decreaseStock(productId, quantity);
    if (affected != 1) {
        throw new IllegalStateException("Insufficient stock or product not found");
    }
}
```

`@Transactional` here belongs to Spring's transaction mechanism. The example assumes the call genuinely goes through the configured transaction mechanism and the Mapper uses a strategy that returns row counts immediately. If using `BATCH`, results still must be handled after flush.

Self-invocation within the same object or misconfigured transaction managers can result in different transactions than intended. Executor behavior can only be evaluated accurately when you know which resources actually participate in which transaction.

## 11. Observing and Testing Executor Behavior

### 11.1. Distinguishing Metric Layers

| Metric | Question Answered |
| --- | --- |
| Mapper call count | How many times did business logic request an operation? |
| Statement creation count | Are JDBC resources being reused? |
| JDBC execution count | How many queries, updates, or batches were actually sent? |
| DB processing time | How long did the DB take to execute SQL? |
| Total transaction duration | How long did waiting for connection, locks, network, mapping, and commit take? |

Total runtime of a single run is not enough to conclude `REUSE` or `BATCH` is better. Warm caches, data, contention, and how the driver handles batching can all skew results.

### 11.2. Meaningful Test Scenarios

**Repeated query:** call `findById` twice with the same ID in one session; observe SQL while local cache is active. Then clear cache or use another session to compare.

**Update between two reads:** query stock, update, then query again in the same session. Check local cache clearing and data after the change.

**Failed batch:** queue multiple writes, trigger a constraint error, flush, and rollback. Check data through an independent transaction after rollback rather than only looking at in-memory objects.

**Batch interleaved with select:** queue updates then run a select requiring DB access. Observe when the batch flushes and distinguish it from commit time.

**Comparing SIMPLE and REUSE:** use multiple parameter values with the same SQL shape while controlling result caching so cache hits do not mask statement differences.

Testing SQL, row counts, rollback, and batching should run on a DB/driver matching the target environment. Mocking Mappers cannot test how `executeBatch()` actually behaves.

### 11.3. Caution When Counting Calls with Plugins

MyBatis allows plugins to intercept extension points, including certain Executor methods. However, internal calls between methods on the same object may not pass through the plugin proxy the way you expect.

Plugin logging on one method does not automatically prove every internal branch or every JDBC round-trip was observed. To count SQL executions, pick the right layer, potentially combining JDBC logging or DB metrics.

## 12. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| Every Mapper call executes SQL immediately | Cache may return results; BATCH may defer updates |
| REUSE reuses query results | REUSE focuses on reusing statements |
| BATCH combines selects into one query | BATCH primarily organizes updates via JDBC batching |
| The int return from update is always row count | With BATCH, check results after flush |
| Flush means data is committed | Flush executes pending work; commit completes the transaction |
| If a batch fails, zero rows were written | Some statements may have executed; proper transaction rollback is needed |
| useCache=false disables every cache level | Does not replace local cache policy |
| An update automatically keeps all namespaces consistent | Cache scope and other write sources still require design |
| Changing Executor fixes slow SQL or N+1 | Must address SQL, execution plans, and association loading |
| Sessions can be shared freely across threads | Ordinary SqlSessions must not be shared that way |

## 13. Self-Check Exercises

### Exercise 1 — Tracing Queries

With `SIMPLE`, session-scoped local cache, and no second-level cache:

```text
findById(101)
findById(101)
decreaseStock(101, 1)
findById(101)
commit
```

Explain which calls can use cache, why the update affects the subsequent read, and why commit remains distinct from SQL execution.

**Answer guide:** The second read can use local cache. The update clears local cache, so the next read must fetch appropriate post-update data. Changes still require commit; reading the transaction's own changes does not prove other transactions can see them yet.

### Exercise 2 — Choosing a Strategy by Contract

One feature must deduct stock and immediately decide whether to record an order. Another feature imports many rows and only needs to confirm the entire batch before commit. Choose a starting strategy and list what metrics should be measured before optimizing.

**Answer guide:** The first feature can start with `SIMPLE` to inspect row counts immediately. The import feature can evaluate `BATCH`, checking driver behavior, batch size, flush timing, partial failures, and transaction boundaries. Do not choose based solely on row count.

### Exercise 3 — Spotting Transaction Confusion

A program flushes after every 500 commands, fails at command 1,200, and wants to keep the first 1,000 commands. Can we conclude the first 1,000 commands are durably saved solely from the two flushes?

**Answer guide:** No. If all belong to one uncommitted transaction, flush does not create independent durable checkpoints. To preserve earlier groups when a later group fails, design per-group commits and accept the corresponding atomicity semantics.

## 14. Key Takeaways

The Executor coordinates caching, statements, batching, and transaction integration in MyBatis. It delegates detailed work to handlers; SQL and business rules remain up to the application.

When analyzing an operation, identify **the Executor type, concrete SQL, cache state, and actual transaction boundary**. With `BATCH`, add the questions: **has pending work been flushed yet, and where are actual row counts verified?** These questions connect Java behavior with what happens at JDBC and the DB.