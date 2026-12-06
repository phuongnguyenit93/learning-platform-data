# Execution Mechanism of ExecutorType.SIMPLE

`ExecutorType.SIMPLE` is the default execution strategy of MyBatis when the configuration has not selected another executor. When a statement actually needs to go to JDBC, this executor prepares a statement for that execution, binds parameters, executes it, and then releases the statement according to the appropriate lifecycle.

SIMPLE does not keep statements for reuse across calls following the REUSE mechanism and does not accumulate multiple write commands to invoke JDBC batch like BATCH. However, it still participates in MyBatis caching and transactions; the name SIMPLE does not mean skipping `PreparedStatement` or automatically enabling auto-commit.

## 1. Where Does the Executor Sit in the Mapper Call Flow?

```text
Application calls mapper
    -> SqlSession
    -> Executor and related cache layers
    -> StatementHandler
    -> Appropriate JDBC Statement
    -> Database
    -> Result mapping / affected row count
```

`SqlSession` provides the API that applications typically use. The Executor implements the underlying strategy for queries, updates, flushes, commits, and rollbacks.

The application does not need to instantiate a `SimpleExecutor` manually. Select `ExecutorType.SIMPLE` when configuring or opening a session so that MyBatis builds the appropriate component chain, including any configured wrappers/caches or plugins.

## 2. Opening a Session with SIMPLE

```java
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    // Perform the unit of work.
}
```

The overload with `false` selects auto-commit false. Executor and auto-commit are two separate choices.

| Call | Executor | Auto-commit |
| --- | --- | --- |
| `openSession()` | Follows `defaultExecutorType`; core default is SIMPLE | `false` |
| `openSession(ExecutorType.SIMPLE)` | SIMPLE | `false` |
| `openSession(ExecutorType.SIMPLE, false)` | SIMPLE | `false` |
| `openSession(ExecutorType.SIMPLE, true)` | SIMPLE | `true` |

You can configure the default value in MyBatis XML:

```xml
<settings>
  <setting name="defaultExecutorType" value="SIMPLE"/>
</settings>
```

Or in Java configuration before the factory is used:

```java
configuration.setDefaultExecutorType(
        org.apache.ibatis.session.ExecutorType.SIMPLE);
```

A session uses the executor created for it. Do not treat `ExecutorType` as a switch that can be arbitrarily toggled back and forth between mapper calls on the same session.

## 3. SIMPLE Still Uses PreparedStatement

The following concepts control different aspects:

| Concept | Controls |
| --- | --- |
| `ExecutorType` | Strategy for creating/reusing/accumulating statements at the executor |
| `StatementType` | JDBC statement type: prepared, regular statement, or callable |
| Auto-commit | Transaction confirmation boundary |
| Result mapping | How returned data is mapped into Java objects |

A standard mapper using `#{...}` and the default statement type `PREPARED` is still executed via `PreparedStatement` when the executor is SIMPLE.

```java
@Update("UPDATE product SET unit_price = #{price} WHERE id = #{id}")
int updatePrice(@Param("id") long id, @Param("price") BigDecimal price);
```

The JDBC SQL has the form:

```sql
UPDATE product SET unit_price = ? WHERE id = ?
```

SIMPLE does not mean injecting parameters into SQL via string concatenation. Binding is still performed by MyBatis, TypeHandlers, and JDBC working together.

If a mapper selects `STATEMENT` or `CALLABLE`, the underlying statement type changes according to that configuration; this is independent of the executor being SIMPLE.

## 4. Lifecycle of a Standard Write Command

An update command can be pictured as follows:

```text
1. Retrieve the MappedStatement and parameter object.
2. Create a StatementHandler for this execution.
3. Prepare the JDBC statement.
4. Bind parameter values.
5. Invoke update execution.
6. Retrieve the row count and handle generated keys if configured accordingly.
7. Close the statement for this standard execution.
8. Return the result to the mapper caller.
```

If the same update is called three times with three sets of values, SIMPLE does not retain one JDBC statement for reuse across the three calls under MyBatis's executor strategy:

```text
Call 1 -> Prepare -> Bind -> Execute -> Close statement
Call 2 -> Prepare -> Bind -> Execute -> Close statement
Call 3 -> Prepare -> Bind -> Execute -> Close statement
```

These calls can still use the same connection and the same transaction if they belong to the same session. Closing a statement does not mean closing the connection or committing the transaction.

The driver, connection pool, or database may have its own caching/reuse mechanisms. Therefore, do not infer that SQL must always be parsed from scratch on the server solely because MyBatis uses SIMPLE. The accurate statement is that the SIMPLE executor does not retain statements for subsequent executions under the REUSE mechanism.

## 5. Write Mapper Calls Execute Immediately, but May Not Be Committed Yet

With SIMPLE, write commands are not queued into a JDBC batch of `BatchExecutor`. A standard update statement has already been sent to JDBC before the mapper returns the row count.

```java
int affectedRows = mapper.updatePrice(42L, new BigDecimal("120000"));
```

`affectedRows` reflects the execution result reported by JDBC according to the driver's behavior. It is not proof that the transaction has committed.

```text
Update execution succeeded
    !=
Transaction commit succeeded
```

If auto-commit is false, the changes still belong to a pending transaction. If a later operation fails and the application rolls back properly, the earlier updates can be undone.

Syntax errors or constraints checked at statement execution time typically surface immediately at the corresponding mapper call. However, some conditions or errors may only appear at commit, such as deferred constraint checks depending on the DBMS or connection errors. Do not treat every mapper call that returned successfully as a guarantee that the entire business operation succeeded.

## 6. Complete Example: Multiple Updates in the Same Transaction

Mapper:

```java
package example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface ProductMapper {

    @Update("UPDATE product SET unit_price = #{price} WHERE id = #{id}")
    int updatePrice(@Param("id") long id, @Param("price") BigDecimal price);

    @Select("SELECT unit_price FROM product WHERE id = #{id}")
    BigDecimal findPriceById(@Param("id") long id);
}
```

Input model using Java 17:

```java
package example.model;

import java.math.BigDecimal;
import java.util.Objects;

public record PriceChange(long productId, BigDecimal price) {
    public PriceChange {
        Objects.requireNonNull(price, "price is required");
        if (price.signum() < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
    }
}
```

Service using MyBatis directly:

```java
package example.service;

import example.model.PriceChange;
import example.persistence.ProductMapper;
import java.util.List;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ProductPriceWriter {
    private final SqlSessionFactory factory;

    public ProductPriceWriter(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void applyChanges(List<PriceChange> changes) {
        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                ProductMapper mapper = session.getMapper(ProductMapper.class);

                for (PriceChange change : changes) {
                    int rows = mapper.updatePrice(
                            change.productId(), change.price());
                    if (rows != 1) {
                        throw new IllegalStateException(
                                "Product was not updated: " + change.productId());
                    }
                }

                session.commit();
            } catch (RuntimeException exception) {
                session.rollback();
                throw exception;
            }
        }
    }
}
```

This example assumes the mapper is registered, uses an appropriate JDBC transaction, the table supports transactions, and the project contract expects each update to report one row. Matched/changed row reporting behavior must be verified with the driver if reassigning the currently stored value.

Each update in the loop executes under SIMPLE. The entire loop remains within a single transaction because commit happens only at the end. If a product does not meet the update condition, rollback undoes the prior uncommitted writes according to the database's transactional capability.

These are sequential statements, not a JDBC batch. Being in the same transaction does not turn them into a single `executeBatch()` call.

## 7. SELECT Does Not Necessarily Always Create a New Statement

SIMPLE describes the execution behavior when JDBC must be reached. Caching can prevent a SELECT from reaching that step.

```java
BigDecimal first = mapper.findPriceById(42L);
BigDecimal second = mapper.findPriceById(42L);
```

Within the same session, with the same query/params and an active local cache, the second read can be served from the cache. The second-level cache, if configured appropriately, can also satisfy the query before `SimpleExecutor` has to create a JDBC statement.

Therefore, the statement "every mapper call in SIMPLE always creates a new statement" is too broad. The accurate understanding is:

> Every standard SQL execution that actually goes through SIMPLE to JDBC uses a statement prepared for that execution, rather than retaining the statement in the executor for reuse across calls.

Standard write commands through the executor also clear the local cache, so a SELECT after an update does not simply keep the local cache result from before the update. Second-level cache and namespace configuration still need to be examined separately.

## 8. What Does flushStatements Mean in SIMPLE?

`SqlSession` provides the API:

```java
java.util.List<org.apache.ibatis.executor.BatchResult> results =
        session.flushStatements();
```

In the default SIMPLE mechanism, there are no pending write commands in a JDBC batch to flush. Flushing in `SimpleExecutor` normally does not return batch results like `BatchExecutor`.

There is no need to call `flushStatements()` after each SIMPLE update to "send the SQL out". The SQL has already been executed during that mapper call. What remains to decide is commit or rollback when auto-commit is false.

Also do not treat flush as commit. The two operations have different roles, even if the application later switches to BATCH.

## 9. Statements Are Closed, but the Transaction Remains Alive

For a standard update or a select returning materialized results, the statement is released after that execution's work completes. The connection and transaction can remain alive so subsequent mapper calls participate in the same unit of work.

```text
Session / transaction
    |-- Update statement A: open, execute, close
    |-- Update statement B: open, execute, close
    |-- Select statement C: open, read results, close
    |-- Commit or rollback
    |-- Close session / return connection
```

If using a cursor, the read resource has a lifecycle longer than the call returning the cursor. Do not apply the model "the statement is definitely closed as soon as the mapper returns" to a cursor that is still being iterated. Keep and close the cursor/session according to the streaming contract.

Choosing SIMPLE does not exempt you from closing the session, does not make a session safe for sharing across multiple threads, and does not automatically shorten transactions if application code keeps them open for a long time.

## 10. Brief Comparison with REUSE and BATCH

| Aspect | SIMPLE | REUSE | BATCH |
| --- | --- | --- | --- |
| Statement reuse at executor | Does not retain for reuse across standard executions | Has mechanism to reuse matching statements | Retains statements and accumulates write operations in batches |
| Standard writes | Executes during mapper call | Executes during mapper call | May wait for flush |
| Immediate returned row count | Follows JDBC result of that execution | Follows JDBC result of that execution | Do not interpret as final row count per command |
| Commit | Follows transaction boundary | Follows transaction boundary | Flushes and ends transaction according to management mechanism |

The strategies do not replace transaction design. SIMPLE can update many rows within one transaction; BATCH can also be committed piecemeal if the application splits boundaries that way.

REUSE is not a result cache, and BATCH does not mean every operation is automatically atomic. Separate three questions: how statements are managed, whether queries use caching, and when the transaction ends.

## 11. When SIMPLE Is the Right Choice

SIMPLE is a straightforward execution baseline for standard data access flows:

- Write commands need the immediate row count result to make the next decision.
- SQL statements vary, with no clear benefit from keeping statements in the executor.
- The unit of work has a moderate number of mapper calls and there is no evidence yet that batching is needed.
- Errors need to be diagnosed close to the statement being called.

Do not switch executors solely because the number of updates in Java code looks large. Measure on actual data, driver, and latency. A well-written set-based SQL update can sometimes replace thousands of mapper calls regardless of which executor is chosen.

SIMPLE may prepare statements multiple times at the MyBatis layer, but total cost also depends on the driver/pool, server plan cache, transaction, and query duration. The executor name alone is not enough to conclude whether a workload is fast or slow.

## 12. Using with MyBatis-Spring

In Spring, mappers typically go through `SqlSessionTemplate`. The executor can be configured per template or via the system's appropriate default.

Do not manually open a raw SIMPLE session inside a service already participating in a Spring transaction and assume it will certainly join that same transaction. Use a consistent integration mechanism.

Components participating in the same transaction need compatible executors per the MyBatis-Spring contract. Do not treat having two templates configured with different executors as permission to arbitrarily switch types within the same active transaction.

For a service using SIMPLE, the `@Transactional` boundary still determines the atomicity of multiple mapper calls. SIMPLE only governs how statements are executed inside that boundary.

## 13. Testing the SIMPLE Mechanism

A useful test suite can verify:

| Scenario | What to observe |
| --- | --- |
| Single update | SQL executes and row count is returned before commit |
| Multiple updates then rollback | Uncommitted changes are not persisted |
| Second update fails | Error surfaces in execution flow and prior work is rolled back properly |
| Two identical SELECTs | May hit cache; do not use this case naively to count statements |
| SELECT after write | Cache and re-read data follow configuration |
| Calling flush in SIMPLE | No pending batch writes need to be sent |
| Cursor if applicable | Resource stays alive properly until processing finishes |

To count `prepareStatement` calls, use appropriate JDBC/DataSource instrumentation and control result caching. Do not just count mapper calls and infer the actual statement count.

To verify commit/rollback, read state from another session after the transaction scope ends. An object remaining in the local cache is not proof that data has been committed.

## 14. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| SIMPLE means using a plain JDBC Statement | Statement type is determined by `StatementType`; default is usually PREPARED |
| SIMPLE auto-commits each command | Auto-commit and transactions are separate configurations |
| Every mapper call prepares a statement | SELECTs can be served from cache |
| Each executed update means it cannot be rolled back | Until committed, it still belongs to a pending transaction |
| Same transaction means it is batched | SIMPLE still executes commands per call |
| Flush is mandatory to send SIMPLE updates | Standard updates have already run; flush does not create a pending batch |
| Closing a statement closes the session | Statement, connection, session, and transaction have different scopes |

When using SIMPLE, read each write mapper call as a separate JDBC execution within the chosen transaction boundary. Keep caching, statement type, and commit/rollback as separate concepts to accurately evaluate a MyBatis application's behavior.