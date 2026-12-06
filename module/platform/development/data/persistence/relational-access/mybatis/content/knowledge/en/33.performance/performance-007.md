# Optimizing Batch Operations Based on Real Load and Driver Limits

Batching reduces overhead when an application writes many records, yet a number like “1,000 rows per batch” is not a universal optimal setting across all systems. One thousand rows of only a few integers behave very differently from one thousand rows containing large JSON, binary data, and auto-generated keys.

In MyBatis, batch effectiveness depends simultaneously on SQL shape, how `BatchExecutor` groups commands, the JDBC driver, data size, flush timing, and transaction boundaries. Simply increasing batch size can increase memory usage or lock hold time while throughput barely improves.

This lesson belongs to the **Performance** chapter of **MYBATIS**, showing how to build a measurable batch write path, distinguish technical limits, and choose sizes based on real workload.

## 1. First, Clarify What You Are Calling a Batch

There are at least four distinct sizes:

| Concept | Meaning |
|---|---|
| Input rows of a job | Total amount of data to import or update |
| Mapper calls between two flushes | Amount of work the application queues into the executor before requesting execution |
| Commands in one JDBC batch | Group of commands passed by one `Statement` or `PreparedStatement` to the driver |
| Rows in one transaction | Scope of data committed or rolled back together |

These numbers do not necessarily match. For example:

```text
One job:                        100,000 rows
Flush every:                        500 mapper calls
Commit every:                     5,000 rows
JDBC batches per flush:          depends on actual SQL groups
```

This is an example to distinguish concepts, not a recommended set of values.

### JDBC Batching and Multi-VALUES INSERT Are Not the Same

Two forms are often both called batching:

```sql
INSERT INTO customer_import (external_id, display_name)
VALUES (?, ?);
```

The statement above can be reused via JDBC `addBatch()` multiple times.

```sql
INSERT INTO customer_import (external_id, display_name)
VALUES (?, ?), (?, ?), (?, ?);
```

The second statement is a multi-row SQL statement with multiple placeholders inside a single statement. A JDBC driver may also optimize or rewrite batches using its own mechanism.

Therefore, know which form the application and driver are actually executing before applying a parameter limit or comparing performance.

## 2. How Does BatchExecutor Group Commands?

With `ExecutorType.BATCH`, MyBatis retains JDBC statements and calls `addBatch` for eligible writes. On flush, it executes the accumulated batch groups.

An important trait: reusing the current group depends on **the same mapped statement and the same SQL string**, across suitable consecutive calls. Do not assume commands appearing anywhere in the session are automatically merged into a global group.

Conceptual example:

```text
insertCustomer, SQL A
insertCustomer, SQL A
insertCustomer, SQL A
```

These calls favor being grouped together.

```text
insertCustomer, SQL A
updateCustomer, SQL B
insertCustomer, SQL A
```

The trailing call A does not automatically go back into the first group A. Interleaving can create additional statements and batch groups.

### Dynamic SQL Can Fragment Batches

Example of an insert that selects columns conditionally:

```xml
<insert id="insertCustomer">
    INSERT INTO customer_import
    <trim prefix="(" suffix=")" suffixOverrides=",">
        external_id,
        <if test="displayName != null">display_name,</if>
    </trim>
    <trim prefix="VALUES (" suffix=")" suffixOverrides=",">
        #{externalId,jdbcType=VARCHAR},
        <if test="displayName != null">
            #{displayName,jdbcType=VARCHAR},
        </if>
    </trim>
</insert>
```

A row with `displayName` and a row without `displayName` generate two different SQL strings. If they interleave, group count can grow much higher than expected from mapper call count.

Keeping a stable SQL shape can improve batch grouping, though only when it preserves data semantics. Omitting a column so the database uses a default and passing SQL `NULL` to that column are not always equivalent.

Also do not reorder commands just to group them if ordering involves foreign keys, update logic, triggers, or business rules.

## 3. Flush Is Not Commit

```mermaid
flowchart LR
    A[Call mapper multiple times] --> B[Accumulate commands in batch]
    B --> C[flushStatements]
    C --> D[Driver runs executeBatch]
    D --> E[Transaction remains open]
    E --> F[Commit or rollback]
```

With non-auto-commit transactions:

- `flushStatements()` requests execution of pending batches.
- Executed changes still belong to the current transaction.
- `commit()` confirms the transaction and also causes remaining pending commands to be processed per executor behavior.
- `rollback()` can undo flushed-but-uncommitted changes according to the database's transaction semantics.

Do not treat “flush succeeded” as proof that data is durably committed.

### Flushes Can Also Occur Outside Explicit Application Calls

When a query actually enters `BatchExecutor`'s read path, the executor must process pending batches before performing the corresponding read. Thus, interleaving queries with writes can trigger early batch flushes.

Do not conclude that every select call definitely triggers a flush, because caches and actual call paths can still affect it. What to remember is that querying inside a write loop can disrupt the accumulation plan the application thought it had.

Example worth measuring and reviewing:

```text
insert row 1
select check row 1
insert row 2
select check row 2
...
```

If verification data can be prepared in one pass or one set-based query while preserving rules, the batch path can stay more stable.

## 4. A Basic Batch Write Path Using SqlSession

Example for code managing sessions and transactions directly, not inside a Spring-managed transaction mechanism.

The mapper takes a POJO with `getExternalId()` and `getDisplayName()` getters:

```java
package example.persistence;

public interface CustomerWriteMapper {
    void insert(CustomerRow row);
}
```

XML keeps a fixed SQL shape:

```xml
<mapper namespace="example.persistence.CustomerWriteMapper">
    <insert id="insert">
        INSERT INTO customer_import (external_id, display_name)
        VALUES (
            #{externalId,jdbcType=VARCHAR},
            #{displayName,jdbcType=VARCHAR}
        )
    </insert>
</mapper>
```

An import method with periodic flushes and one transaction for the entire call:

```java
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class CustomerImporter {

    private final SqlSessionFactory sessionFactory;

    public CustomerImporter(SqlSessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public long importRows(
            Iterable<CustomerRow> rows,
            int flushEvery) {
        if (flushEvery <= 0) {
            throw new IllegalArgumentException("flushEvery must be positive");
        }

        try (SqlSession session = sessionFactory.openSession(
                ExecutorType.BATCH, false)) {
            CustomerWriteMapper mapper =
                    session.getMapper(CustomerWriteMapper.class);

            long submitted = 0L;
            int pending = 0;

            try {
                for (CustomerRow row : rows) {
                    mapper.insert(row);
                    submitted++;
                    pending++;

                    if (pending == flushEvery) {
                        session.flushStatements();
                        pending = 0;
                    }
                }

                if (pending > 0) {
                    session.flushStatements();
                }

                session.commit();
                return submitted;
            } catch (RuntimeException failure) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

`submitted` is the number of input rows passed through the mapper in a successful call, not a sum of update counts confirmed by JDBC. The method returns after `commit()` completes normally; if flush or commit fails, it throws.

`Iterable` lets the caller supply a sequential source. If the caller already holds the whole file in a `List`, periodic flushing does not automatically release that input list.

### What Does This Example Bound and Not Bound?

Periodic flushing bounds how many commands and related objects the executor or driver accumulates between executions. However, the entire call still uses one transaction, so transaction scope is not chunked.

A multi-million-row job may need chunked transactions. In that case, explicitly design which chunks may complete early, how checkpoints are recorded, and how to resume after failure. Never swap `flush` for `commit` inside the loop while still claiming the whole job is atomic.

## 5. In Spring Boot, Attach BATCH to the Right Call Path

When using MyBatis Spring, transactions and sessions are usually Spring-managed. Never call commit or close on a `SqlSessionTemplate` manually to mimic the manual session example above.

You can create a template dedicated to batch write mappers:

```java
package example.config;

import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScan(
    basePackages = "example.persistence.batch",
    sqlSessionTemplateRef = "batchSqlSessionTemplate"
)
public class BatchMyBatisConfiguration {

    @Bean
    public SqlSessionTemplate batchSqlSessionTemplate(
            SqlSessionFactory sqlSessionFactory) {
        return new SqlSessionTemplate(
                sqlSessionFactory,
                ExecutorType.BATCH);
    }
}
```

The example assumes batch mappers live in the specified package and are not overlappingly registered by another scanner. With multiple datasources, select the right factory and transaction manager for the target datasource.

In the service, use a genuinely active `@Transactional` boundary and call `flushStatements()` on the batch template when needed. Spring will manage transaction commit or rollback.

Points to check:

- Is the transactional method invoked through Spring's proxy mechanism?
- Is the mapper actually bound to the `ExecutorType.BATCH` template?
- Is another executor type session being used inside the same transaction?
- Does the transaction manager manage the right datasource?

MyBatis Spring does not allow arbitrarily changing the executor type of a session already bound to the current transaction. If a workflow needs both a batch write path and another executor path, design proper transaction boundaries rather than opening manual sessions just to bypass errors.

If a batch mapper is called outside an appropriate Spring transaction, calls may be managed and completed individually under the template's session lifecycle, losing the intended batching. Verify the actual execution path rather than merely seeing a BATCH bean in configuration.

## 6. Limits to Account For by Driver and Database

### 6.1 Placeholder Count of a Statement

For a multi-row SQL statement, you can estimate:

```text
Total placeholders = row count × parameters per row + fixed parameters
```

If a system's hypothetical limit is 1,000 parameters, with 6 per row and 2 fixed parameters:

```text
Max rows under this limit = floor((1,000 - 2) / 6) = 166
```

The number 1,000 here only illustrates the calculation, not a universal JDBC limit.

With JDBC batching using the same SQL that has only 6 placeholders per command, do not automatically apply “total rows × 6” as if all were in one statement. The driver may process per command or rewrite internally; understand the execution behavior of your driver and version.

### 6.2 Packet Size and Data Payload

Limits are not just row or parameter counts. An initial estimate:

```text
Batch payload ≈ sum of encoded value sizes
              + parameter metadata
              + protocol overhead
```

Java `String.length()` does not equal the number of bytes the driver sends. Unicode, column types, and encoding can make byte size differ from character count. Binary, JSON, or long text values cause batches to hit limits before row counts get large.

Measure both average size and large tail-distribution rows. A batch size tuned for average small rows can fail when encountering a group of very wide records.

### 6.3 Application and Driver Memory

Between two flushes, the executor holds statement info and associated parameter objects. The driver may keep bound data or its own buffers.

If the application keeps all `BatchResult`s, all input objects, or full verbose logs, flushing will not release those references. Observe actual allocations and heap under load.

### 6.4 Transaction Duration and Resources

Large batches or large transactions can increase:

- Lock hold times.
- Transaction log volume and rollback cost.
- Connection hold time from the pool.
- Latency of a single flush or commit.
- Blast radius of a failure late in the group.

Different timeouts have different scopes: connection wait, socket, statement, and transaction are not a single parameter. How the driver applies timeouts to `executeBatch` must be tested in the real environment.

## 7. Generated Keys Can Change Performance and Data Lifecycle

With `useGeneratedKeys`, MyBatis can distribute JDBC-returned keys back to parameter objects in the batch after execution.

Example mapping for a table with auto-generated ID under a matching schema:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id">
    INSERT INTO customer_import (external_id, display_name)
    VALUES (
        #{externalId,jdbcType=VARCHAR},
        #{displayName,jdbcType=VARCHAR}
    )
</insert>
```

This example assumes the mapper directly accepts a POJO with an `id` property; if the POJO is wrapped with `@Param`, the `keyProperty` path must match the actual parameter structure.

Do not call `row.getId()` immediately after each mapper call assuming the database has already generated and assigned the key. In batch paths using JDBC generated keys, execution and key assignment usually happen at flush. Pre-insert key allocation strategies, such as some uses of `selectKey`, are a different case.

Test on the target driver:

- Are keys returned for all commands in the batch?
- Are keys assigned to the right input objects?
- Does the driver's batch optimization still apply when generated keys are requested?
- Are keys needed immediately to write child tables, forcing early flushes?

If the business allows pre-allocated IDs, that may be an architectural option worth measuring separately. Never change key strategy solely because a tiny insert benchmark is faster while ignoring other data requirements.

## 8. Reading Batch Results Correctly

A mapper method returning `int` in batch mode does not necessarily return the updated row count when called. `BatchExecutor` may return a sentinel marker value while the command awaits execution.

Therefore, do not do:

```java
int affected = 0;
for (CustomerRow row : rows) {
    affected += mapper.insertAndReturnCount(row);
}
```

and treat `affected` as total rows written.

After flushing, `List<BatchResult>` provides results for the executed groups. Each `BatchResult` holds the update counts returned by JDBC.

| Update Count Value | JDBC Meaning |
|---|---|
| Non-negative number | Affected row count reported by the driver for that command |
| `Statement.SUCCESS_NO_INFO` | Command succeeded, but exact row count is unavailable |
| `Statement.EXECUTE_FAILED` | Command reported as failed when the driver provides corresponding results |

Do not sum negative values as row counts. Nor should `SUCCESS_NO_INFO` be treated as failure merely because you did not receive `1`.

With updates, upserts, or triggers, “affected row count” also depends on the statement and how the database/driver reports counts. Pick verification criteria per business rules; do not assume every successful command corresponds to exactly one new row.

If flush throws an exception, update details may live in `BatchUpdateException`, the JDBC exception chain, and the batch exception wrapped by MyBatis. The driver may stop at the failing command or continue partially; do not assume one uniform update-count layout across all drivers.

## 9. Choosing Batch Size Through Controlled Measurement

### Step 1: Define a Representative Workload

Sample data should reflect:

- Command mix: insert, update, upsert, or mixed.
- Column widths and value size distributions.
- Null ratios and number of dynamic SQL shapes.
- Real indexes, foreign keys, triggers, and generated keys.
- Relevant concurrency and network latency.

An empty table without indexes on a local database does not adequately represent a production table with constraints and multiple writers.

### Step 2: Hold Other Factors Constant

When testing call counts between flushes, keep commit boundaries, writer count, and dataset equivalent. Changing flush size, commit size, and driver options simultaneously prevents knowing which factor caused differences.

### Step 3: Test a Small Range Then Narrow Down

An initial test sweep could include 50, 100, 250, 500, and 1,000 commands, if those sizes lie within known workload limits. These are exploration points, not a recommendation to default to 1,000.

For very wide rows, start smaller or add an estimated byte limit. With multiple SQL shapes, record how many actual JDBC groups are produced per flush.

### Step 4: Measure Both Throughput and Latency

| Metric | Meaning |
|---|---|
| Rows completed and committed successfully per second | Useful application work throughput |
| Flush duration, including distribution and slow outliers | Likelihood of creating long execution spikes |
| Commit duration | Cost of finalizing the transaction |
| Total job duration | Includes parsing inputs and preparing data |
| Heap, allocations, and GC | Cost of retaining parameters and buffers |
| Connections and pool wait time | Impact on other requests |
| Lock waits, logs, and database resources | Server-side impact |
| Errors, timeouts, and retries | Stability of the configuration under load |

Measuring “rows passed to mapper per second” without flush and commit may reflect only in-memory queuing speed.

### Step 5: Choose the Stable Efficiency Region

When bumping batch size from one tier to the next improves throughput very little while sharply increasing heap or flush latency, the larger size may not be worthwhile.

Prefer a configuration band that meets target throughput with acceptable resource headroom and latency. Then re-run with large datasets, concurrency, and wide rows to confirm the conclusion holds.

## 10. Transaction Design and Recoverability After Failure

Two common organizational patterns exist:

| Pattern | Consequence |
|---|---|
| Multiple flushes, one final commit | Entire job can roll back in one transaction; transaction may become large |
| Flush and commit in chunks | Shrinks transaction scope; earlier chunks may already be committed when a later chunk fails |

Choose per the business contract. Do not optimize by splitting commits if users require all-or-nothing atomicity, unless a suitable compensating business design is in place.

With chunked commits, define:

- Identifying keys for the job and each data row.
- Which checkpoint reflects committed chunks.
- How to re-run without creating duplicate records or unintended repeated updates.
- How to check state if the connection drops right around commit time.

If the server committed yet the client missed the response, a connection exception does not prove nothing was written. A subsequent rollback is also not guaranteed proof that the earlier commit did not occur. State reconciliation and idempotency handle this situation.

Never blindly retry an entire batch on the assumption “an exception means zero rows succeeded”. Durable state depends on transactions and failure timing, not merely the batch API.

## 11. Test Boundaries That Can Corrupt Data

An adequate test suite should verify these behaviors on the target driver and database:

1. Row counts smaller than, equal to, and larger than the flush threshold are all processed completely, including the final remainder.
2. Multiple SQL shapes still produce correct results and group counts are understood.
3. Constraint violations at the start, middle, or end of a group are detected at the expected time.
4. After a successful flush followed by a write failure, the uncommitted transaction rolls back as designed.
5. With chunked commits, committed chunks remain intact and resume logic avoids duplicates.
6. Nulls, Unicode, and wide values do not trigger unexpected type errors or limit breaches.
7. Generated keys are assigned properly and never read before they are ready.
8. Update counts are never erroneously summed with negative JDBC constants.

Re-read data from an appropriate post-commit context to verify durable results. Checking only that the mapper loop threw no exceptions is insufficient, because work may still be pending flush.

Embedded databases help test basic logic, yet they do not replace testing packet limits, generated-key behavior, failure continuation, or production-driver optimizations.

## 12. Adjustments That Often Fail to Deliver Expected Results

| Adjustment | Why It May Be Ineffective | What to Check |
|---|---|---|
| Continuously raising batch size | Hits saturation, increases heap and latency | Throughput curve and flush durations |
| Switching to BATCH while still selecting every row | Can trigger early flushes and extra round trips | Actual call path inside the loop |
| Using dynamic SQL with many variants | Commands struggle to coalesce into one group | Consecutive SQL strings and mapped statements |
| Summing mapper return values | Real update counts are not available yet | Post-flush results and JDBC contract |
| Retaining all BatchResults for end-of-job logging | Extends lifetime of parameters and results | References held by application code |
| Benchmarking only on tiny data | Hides byte limits and conversion costs | Wide values, nulls, and realistic distributions |
| Enabling driver rewrite options then skipping tests | Execution or key-return semantics can change | Same workload, data requirements, and driver version |
| Splitting commits just to boost benchmark scores | Changes job atomicity | Business contract and resume mechanism |

A good batch configuration answers three questions: **which SQL groups does each flush contain, how much data does a transaction span, and which limit hits first under real workload?** Once those three are clearly measured, sizing becomes a decision grounded in throughput, latency, and correctness rather than word-of-mouth numbers.