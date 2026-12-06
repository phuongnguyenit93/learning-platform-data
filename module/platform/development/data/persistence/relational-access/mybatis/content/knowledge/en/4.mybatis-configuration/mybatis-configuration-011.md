# Configuring timeout, fetchSize, and Executor Type

## 1. Three Settings Solving Three Different Problems

In the **MYBATIS** module, Java applications write SQL explicitly and use MyBatis to bind parameters, map results, and manage execution paths through Mappers and SqlSession. When queries are functionally correct yet slow, memory-heavy, or inefficient at writing data, three configuration groups are commonly examined: timeout, fetch size, and executor.

This lesson belongs to the **Configuration** chapter and focuses on picking the right setting for the right problem:

| Configuration | Primary Question | What It Does Not Solve Alone |
| --- | --- | --- |
| Statement timeout | How is the driver asked to limit statement execution time? | Total request processing time |
| Fetch size | How/in what batch size should the driver retrieve result rows? | Total row limit of the query |
| Executor | What strategy does MyBatis use to prepare, reuse, or batch statements? | SQL design, indexes, and business boundaries |

After this lesson, you should be able to configure defaults, override per statement where appropriate, choose an executor per unit of work, and verify results using both data outcomes and measurements. Numeric values in examples are for lab practice, not universal production settings.

## 2. Where These Settings Sit in the Execution Flow

```mermaid
flowchart TD
    A[Mapper invoked] --> B[SqlSession with Executor type]
    B --> C[SQL and mapped statement config]
    C --> D[Prepare or reuse JDBC statement]
    D --> E[Apply timeout and fetch size per execution mechanism]
    E --> F[Bind parameters]
    F --> G[Execute or add to batch]
    G --> H[Read data and map results]
```

Global settings act as defaults. A mapped statement can declare its own timeout and fetch size. The executor type is typically chosen per session rather than attached individually to each `<select>`.

In Spring-integrated environments, sessions are also coordinated with transaction contexts. Never modify shared factory settings per request just to switch executor or timeout for one call.

## 3. Statement Timeout: Scope and Units

### 3.1. Default Configuration

In MyBatis XML:

```xml
<settings>
    <setting name="defaultStatementTimeout" value="10"/>
</settings>
```

`defaultStatementTimeout` is measured in **seconds** and applies when a mapped statement does not declare its own timeout. MyBatis passes this hint down to the JDBC statement; enforcement, cancellation timing, and error reporting depend on the driver and database.

If no global default is configured and the statement specifies none, do not assume MyBatis sets a useful time limit on queries. Inspect JDBC/database defaults and limits instead.

Do not read `10` as 10 milliseconds. Also do not treat timeout `0` as "cancel immediately": in JDBC query-timeout semantics, `0` represents no time limit under that attribute.

### 3.2. Overriding on a Mapped Statement

```xml
<select id="findPageIdsAfter"
        resultType="long"
        timeout="3">
    SELECT id
    FROM event_log
    WHERE id &gt; #{afterId}
    ORDER BY id
    LIMIT #{limit}
</select>
```

This statement declares a 3-second timeout instead of the 10-second default. The SQL uses PostgreSQL `LIMIT` syntax; adapt the syntax for other database engines.

Do not add 3 and 10 together to get 13 seconds. This is an independent override replacing the default for this statement. If an active transaction context has a remaining deadline and the integration layer propagates it, the effective timeout may also be constrained by transaction time.

### 3.3. SQL Statement Timeout Is Not a Request Deadline

A request may pass through:

```text
waiting for worker thread
  → waiting to acquire connection
  → executing first SQL
  → Java processing
  → executing second SQL
  → calling external service
  → returning response
```

Setting per-statement timeouts does not cap the entire chain above. A request running multiple statements can still exceed a single statement's timeout.

| Limit | Part of Work to Distinguish |
| --- | --- |
| Connection wait | Time waiting for the connection source to grant a connection |
| Connect timeout | Time establishing a physical connection |
| Statement timeout | Statement execution limit per JDBC/driver mechanism |
| Lock timeout | Time waiting on locks inside the database |
| Transaction timeout | Time limit on the transaction per management mechanism |
| Request deadline | Total time the overall request is allowed to take |

These limits must be coordinated together. Do not tune statement timeout to fix an issue that is actually waiting on the connection pool.

### 3.4. Behavior After Timeout

When a driver reports a timeout, do not assume every earlier change in the transaction was rolled back automatically. The application or framework must still finalize the transaction properly.

For write operations, distinguish failures before sending the command, failures during execution, and failures while waiting for acknowledgment. Do not blindly auto-retry every timeout if the operation can create duplicates or if commit status is uncertain.

## 4. Fetch Size: How Rows Are Retrieved, Not Maximum Row Count

### 4.1. Global Default and Statement Override

Global default:

```xml
<settings>
    <setting name="defaultFetchSize" value="100"/>
</settings>
```

A statement can override:

```xml
<select id="scanIdsAfter"
        resultType="long"
        fetchSize="200"
        resultSetType="FORWARD_ONLY">
    SELECT id
    FROM event_log
    WHERE id &gt; #{afterId}
    ORDER BY id
</select>
```

Fetch size is a hint/request to the JDBC driver on how to fetch result rows. Exact effect depends on the driver and execution conditions. Do not treat it as a standalone guarantee of streaming or constant memory.

### 4.2. Example Distinguishing Fetch Size from LIMIT

Suppose the `WHERE` condition matches 20,000 rows:

| SQL / Configuration | Total Rows Potentially Returned |
| --- | --- |
| No LIMIT, `fetchSize=100` | Still potentially 20,000 rows |
| `LIMIT 100`, no fetch size set | At most 100 rows per SQL |
| `LIMIT 100`, `fetchSize=20` | Still at most 100 rows; fetch size affects how the driver fetches rows |

If the goal is reading a single page, implement pagination in SQL. `RowBounds` should not be assumed to rewrite every SQL query into physical pagination; check the actual execution behavior or plugins in use in your project.

### 4.3. Fetch Size and Application Memory

Even when the driver retrieves rows incrementally, a Mapper method returning `List<T>` still has to build the full result list before returning. If the result contains millions of objects, memory for the list and object graph can still grow huge.

To process incrementally, evaluate the entire data pipeline:

```text
database
  → how the driver retrieves rows
  → how MyBatis maps results
  → whether the caller retains all results in memory
```

`Cursor` or an appropriate callback mechanism can avoid buffering the entire result at the caller. If the caller immediately inserts every object into a large collection, incremental-processing benefits diminish or vanish.

### 4.4. Driver Conditions Must Be Verified

With PostgreSQL JDBC, cursor-based incremental reading typically requires a positive fetch size, a connection not in auto-commit mode, and an appropriate `ResultSet` type such as forward-only. Setting `fetchSize` alone while ignoring connection state is insufficient to assume rows arrive incrementally.

Never copy a magic value from another driver blindly onto PostgreSQL. When changing drivers or versions, verify with real datasets while observing memory, network traffic, and execution time.

## 5. Mapper Example for Testing Timeout and Fetch Size

The example assumes a PostgreSQL table:

```sql
CREATE TABLE event_log (
    id BIGINT PRIMARY KEY,
    payload VARCHAR(500)
);
```

Prepare committed test data. This table illustrates configuration only, not a complete event-log design.

### 5.1. Mapper Interface

```java
package example.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.cursor.Cursor;

public interface EventLogMapper {
    List<Long> findPageIdsAfter(
            @Param("afterId") long afterId,
            @Param("limit") int limit);

    Cursor<Long> scanIdsAfter(@Param("afterId") long afterId);

    int updatePayload(@Param("id") long id,
                      @Param("payload") String payload);
}
```

### 5.2. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.EventLogMapper">
    <select id="findPageIdsAfter"
            resultType="long"
            timeout="3"
            fetchSize="50">
        SELECT id
        FROM event_log
        WHERE id &gt; #{afterId}
        ORDER BY id
        LIMIT #{limit}
    </select>

    <select id="scanIdsAfter"
            resultType="long"
            timeout="5"
            fetchSize="100"
            resultSetType="FORWARD_ONLY"
            useCache="false">
        SELECT id
        FROM event_log
        WHERE id &gt; #{afterId}
        ORDER BY id
    </select>

    <update id="updatePayload" timeout="5">
        UPDATE event_log
        SET payload = #{payload,jdbcType=VARCHAR}
        WHERE id = #{id}
    </update>
</mapper>
```

Page limits must be validated at the controller or service layer: positive, bounded by a sensible maximum, and never accepting arbitrary sizes that exhaust resources. `ORDER BY id` makes ordering deterministic; keyset pagination must also define how rows added or modified during traversal behave.

`useCache="false"` relates to the statement's second-level cache; it does not mean every cache across all layers is disabled. When measuring executed SQL, control both local cache and session scope.

## 6. Putting Defaults in a Complete Configuration

A plain Java configuration for practice:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <settings>
        <setting name="defaultStatementTimeout" value="10"/>
        <setting name="defaultFetchSize" value="100"/>
        <setting name="defaultExecutorType" value="SIMPLE"/>
    </settings>

    <environments default="learning">
        <environment id="learning">
            <transactionManager type="JDBC"/>
            <dataSource type="UNPOOLED">
                <property name="driver" value="org.postgresql.Driver"/>
                <property name="url" value="${db.url}"/>
                <property name="username" value="${db.username}"/>
                <property name="password" value="${db.password}"/>
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper resource="mapper/EventLogMapper.xml"/>
    </mappers>
</configuration>
```

Place this configuration and Mapper XML on the classpath, pass `db.url`, `db.username`, and `db.password` at startup, and include the PostgreSQL driver at runtime. `UNPOOLED` merely keeps the lab free of separate pool lifecycle management; it is not a general recommendation for high-load services.

These configuration defaults do not override explicit values declared on individual statements. Nor do you need to redefine the entire configuration just to open one batch session; executor type can be selected directly when opening a session.

## 7. Reading a Cursor Within the Proper Resource Scope

Example method using Cursor:

```java
public static long countIds(SqlSessionFactory factory, long afterId)
        throws java.io.IOException {
    try (SqlSession session = factory.openSession(false);
         org.apache.ibatis.cursor.Cursor<Long> cursor =
                 session.getMapper(EventLogMapper.class)
                        .scanIdsAfter(afterId)) {
        long count = 0;
        for (Long id : cursor) {
            // Perform bounded processing for each value.
            count++;
        }
        return count;
    }
}
```

`SqlSessionFactory` and `SqlSession` belong to `org.apache.ibatis.session`. The example only counts values without buffering all results in memory. The Cursor is closed before the session in reverse order of resource declaration.

Never return a Cursor from a method that has already closed its `SqlSession` before iterating. Creating the Cursor does not mean all rows have already been read and mapped.

Slow row-by-row processing inside a long transaction can hold connections, snapshots, or database resources for a substantial time. For large datasets, consider keyset-paged reads, per-item processing duration, and required consistency levels.

JDBC timeouts also do not automatically enforce an overall deadline spanning Java processing between row reads. To cap an entire scan job, manage job deadlines explicitly and close resources cleanly.

## 8. Three Executor Types: SIMPLE, REUSE, and BATCH

### 8.1. SIMPLE

`SIMPLE` is MyBatis's default executor type when not configured otherwise. It executes operations along the standard path, without retaining statements for reuse like `REUSE` and without batching writes like `BATCH`.

This is the easiest choice to observe for CRUD and interactive workflows. An update call follows standard synchronous execution and can return affected row counts per JDBC behavior.

`SIMPLE` does not mean disabling local cache or second-level cache. Executor type and cache configuration are separate concerns.

### 8.2. REUSE

`REUSE` reuses eligible statements within the executor/session scope. It can help when the same SQL shape is invoked repeatedly inside one unit of work.

Distinctions to keep in mind:

- Reusing a statement is not reusing query results.
- Parameter values must still be bound for the current call.
- This does not create an arbitrary shared `PreparedStatement` pool across all sessions and connections.
- It does not replace driver or database statement/plan caches.

If dynamic SQL generates many distinct SQL strings, statement reuse decreases. Measure statement-preparation counts and total time rather than drawing conclusions from the executor name alone.

### 8.3. BATCH

`BATCH` accumulates eligible write operations for batch execution. It is commonly considered for importing or updating many rows.

Consecutive calls with the same mapped statement and identical SQL shape can be grouped appropriately. If switching statements or dynamic SQL alters the SQL shape, batch groups may split.

`BATCH` does not mean generating a multi-row INSERT automatically, nor that each Mapper call has finished executing at the database.

### Quick Comparison

| Type | Focus | Things to Observe |
| --- | --- | --- |
| SIMPLE | Standard execution | Per-operation latency and actual SQL |
| REUSE | Reduces re-preparing matching statements within a session | Prepare count and SQL repetition |
| BATCH | Accumulates writes and executes on flush | Batch size, failure timing, batch results, and transactions |

Do not set `BATCH` globally simply because the application has one bulk import job. Interactive features may require execution and error-reporting semantics different from importing thousands of records.

## 9. Selecting the Executor When Opening a Session

Plain Java can select it directly:

```java
try (SqlSession session =
         factory.openSession(ExecutorType.REUSE, false)) {
    EventLogMapper mapper = session.getMapper(EventLogMapper.class);
    // Invoke operations for the same unit of work.
}
```

`ExecutorType` belongs to `org.apache.ibatis.session`. The `false` argument controls auto-commit, not toggling the executor.

The executor type is chosen per session. Do not pull a Mapper from a `SIMPLE` session expecting a method annotation to turn that single call into `BATCH`.

Sessions are not thread-safe to share across concurrent threads. Running concurrent tasks requires separate session scopes and appropriate resource limits.

## 10. Batch: Distinguishing Mapper Call, Flush, and Commit

```mermaid
sequenceDiagram
    participant A as Application
    participant M as Mapper / BatchExecutor
    participant D as JDBC / Database
    A->>M: updatePayload for records
    M->>M: Bind and add to batch
    A->>M: flushStatements()
    M->>D: Execute batch groups
    D-->>A: Batch execution results
    A->>M: commit()
    M->>D: Finalize transaction
```

Three milestones have distinct meanings:

1. **Mapper call:** may merely queue the operation in the batch.
2. **Flush:** sends queued operations to JDBC for execution and returns results.
3. **Commit:** finalizes the transaction, making changes durable per database semantics.

Flush does not mean commit. If all operations remain in the same uncommitted transaction, rollback still handles changes already flushed per the transaction contract.

When a query must hit the database through `BatchExecutor`, pending writes may be flushed prior to the query. Thus, an interleaved SELECT during an import flow can alter execution boundaries you observe. Do not apply that expectation mechanically to a query served from cache without hitting that execution path.

### Do Not Inspect Mapper Return Values Like Single Updates

In `BATCH` mode, the `int` returned immediately by a Mapper update method is not the final affected row count as in standard execution. Never treat it as proof that individual rows succeeded.

Inspect results after flushing via `BatchResult` and driver behavior. JDBC may report exact row counts or special values such as `Statement.SUCCESS_NO_INFO`; errors may also surface as exceptions carrying partial-execution details.

If business logic strictly requires each command to update one row, design appropriate verification. Never treat "no exception" or `SUCCESS_NO_INFO` as proof of exact row counts for every command.

## 11. Example: Updating Many Rows Using Batch

The following method accepts id/payload pairs, flushes in bounded chunks, and commits once for the entire unit of work:

```java
public static void updatePayloads(
        SqlSessionFactory factory,
        java.util.Map<Long, String> updates,
        int batchSize) {
    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize must be positive");
    }
    if (updates == null) {
        throw new IllegalArgumentException("updates must not be null");
    }
    if (updates.isEmpty()) {
        return;
    }
    for (Long id : updates.keySet()) {
        if (id == null || id <= 0) {
            throw new IllegalArgumentException("Invalid record ID");
        }
    }

    try (SqlSession session =
             factory.openSession(ExecutorType.BATCH, false)) {
        try {
            EventLogMapper mapper =
                    session.getMapper(EventLogMapper.class);
            int pending = 0;
            for (java.util.Map.Entry<Long, String> entry
                    : updates.entrySet()) {
                mapper.updatePayload(entry.getKey(), entry.getValue());
                pending++;
                if (pending == batchSize) {
                    session.flushStatements();
                    pending = 0;
                }
            }
            if (pending > 0) {
                session.flushStatements();
            }
            session.commit();
        } catch (RuntimeException exception) {
            session.rollback();
            throw exception;
        }
    }
}
```

This example illustrates batch and transaction lifecycle; it does not verify that every ID exists or every command updated exactly one row. An application with that contract must inspect `BatchResult`, validate data, or adopt another strategy.

Here the input is already held in a `Map`; chunked flushing does not eliminate memory used by the input collection itself. For very large imports, stream or chunk input reading rather than loading everything upfront.

If an error occurs during a later flush, the `catch` block triggers transaction rollback. Chunks flushed earlier are not yet committed. Tests should open a new session to verify database state after the transaction finishes.

### Flushing per Chunk vs. Committing per Chunk Differ

| Organization | Characteristics |
| --- | --- |
| Multiple flushes, one final commit | Single transaction boundary; may hold locks and transaction open longer |
| Separate transaction and commit per chunk | Shrinks individual transaction scope, yet earlier chunks remain saved if a later chunk fails |

Do not change commit strategy while ignoring the business contract. When committing per chunk, specify partial-success handling, checkpoints, and idempotent retry behavior.

Statement or batch timeouts do not guarantee the entire import job finishes within that single duration. Measure and manage overall job duration, flushes, and commits separately.

## 12. When Integrating with Spring Boot

In MyBatis-Spring, `SqlSessionTemplate` and transaction context manage session acquisition. Services normally use injected Mappers and Spring transaction boundaries instead of manually opening/closing sessions as in plain Java.

Applicable guidelines:

- Configure timeout and fetch size on MyBatis `Configuration` or statements per project conventions.
- Choose the template/integration executor suited to the workload group.
- Do not switch executor mid-transaction when the session is already bound with another executor type.
- If splitting batch work onto a separate template or transaction scope, re-evaluate business atomicity.
- Do not manually call commit/rollback on a Spring-managed session to imitate plain Java examples.

A Spring transaction with a timeout can propagate remaining time down to the appropriate JDBC execution path. Test using your project's actual transaction manager, DataSource, and driver configuration; seeing an annotation alone does not prove all layers honor the same timeout.

When auto-configuration is active, inspect final values on the factory/template actually used by Mappers. Avoid declaring multiple configuration sources leaving ambiguity over which takes effect.

## 13. Configuration Verification Matrix

| Item to Verify | How to Test in a Learning Environment | What to Record |
| --- | --- | --- |
| Statement-level timeout | Create a controlled slow query | Failure timing, exception type, transaction state |
| Global timeout | Use a statement without timeout override | Effective value and driver behavior |
| Fetch size | Read a large dataset across multiple test values | Duration, memory, row count, driver preconditions |
| List vs. Cursor | Same dataset, two consumption approaches | Memory usage and connection-hold time |
| REUSE | Repeat identical SQL in one session | Prepare count and total elapsed time |
| BATCH | Same dataset, multiple batch sizes | Batch-add time, flush time, commit time, data outcome |
| Batch rollback | Intentionally fail a command in a later batch | Final state checked from a fresh session |

Test timeout failures and slow SQL in an isolated test environment. Never deliberately hold locks or slow queries against a shared database serving real users.

When comparing runs, keep data, indexes, concurrency, and drivers constant. Control caching, run enough representative iterations, and avoid changing timeout, fetch size, executor, and SQL simultaneously so you know which variable caused the difference.

## 14. Common Mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Assuming timeout is in milliseconds | Actual limit differs from expectation | Verify the unit of each property |
| Using statement timeout instead of pool wait timeout | Requests still stall before SQL runs | Measure and configure the right layer |
| Raising timeouts to hide poor SQL | Locks and resources stay held longer | Inspect execution plans, indexes, and data |
| Treating fetch size as page size | Reads far more rows than expected | Limit rows in SQL when paginating |
| Returning huge Lists while only tuning fetch size | Object memory still climbs | Change consumption style and bound volume |
| Enabling BATCH globally for everything | Execution and error-reporting timing shift | Choose executor per workload |
| Reading BATCH update int return as real row count | Wrong success conclusions | Inspect flush results and driver contract |
| Treating flush as commit | Misunderstands rollback and durability | Separate batch execution from transaction completion |
| Mutating shared config executor per request | Concurrent behavior becomes unpredictable | Pick the right session/template and scope |

## 15. Practice Exercises and Self-Check Questions

Prepare a sufficiently large `event_log` dataset in a test environment and perform in order:

1. Use `SIMPLE` to read one page, checking limit and ordering.
2. Use `Cursor` to scan the same condition, counting results without collecting into a `List`.
3. Test different fetch sizes under verified driver conditions; record both memory and time.
4. Compare `SIMPLE` with `REUSE` for repeated SQL within one session scope.
5. Use `BATCH` to update test data, flush in chunks, and commit once.
6. Intentionally trigger an error in a later chunk; verify rollback from a fresh session.
7. Test a statement-level timeout and state clearly what happened to the transaction.

Before finishing, ensure you can answer:

- Which timeout measures waiting for a connection, and which applies to a statement?
- Why does `fetchSize=100` not mean the query returns only 100 rows?
- Why can a `Cursor` still hold resources for a long time?
- In what scope does `REUSE` reuse statements, and how does it differ from result caching?
- Why does calling a batch Mapper method not prove data was executed or committed?
- When committing per chunk, can retrying a failed chunk create duplicates or double writes?
- What measurements prove changing executor or fetch size actually improved the job?

Timeouts bound one slice of time, fetch size shapes row retrieval, and executors organize execution strategy. Combining all three properly with SQL, mappings, transactions, and observability keeps MyBatis applications reliable as workload scales.