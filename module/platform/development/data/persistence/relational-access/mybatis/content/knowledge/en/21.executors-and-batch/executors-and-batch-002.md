# Statement Reuse with ExecutorType.REUSE

`ExecutorType.REUSE` instructs MyBatis to retain matching JDBC statements for reuse within the executor scope of a session. If multiple operations produce the same SQL while binding different values, MyBatis can reduce the number of statement preparations compared to SIMPLE.

REUSE is neither a result cache nor a batch. An UPDATE still executes when called; values are rebound for each invocation. Its primary effect is on statement lifecycle, not skipping database access or combining all operations into a single execution.

## 1. Placing REUSE in the Right Context

Three common executors:

| Executor | Focus | When standard DML executes |
| --- | --- | --- |
| SIMPLE | Creates and uses a statement per operation in the standard way | When the operation is called |
| REUSE | Reuses statements with matching SQL within the session | When the operation is called |
| BATCH | Accumulates operations that can execute in batches | May wait until flush or a related execution point |

For a sequence of operations with the same SQL in one session, visualize:

```text
SIMPLE
  prepare -> bind values A -> execute -> close statement
  prepare -> bind values B -> execute -> close statement

REUSE
  prepare -> bind values A -> execute
  reuse   -> bind values B -> execute
  end of scope -> close retained statement
```

This is a conceptual description of the JDBC statement lifecycle. The JDBC driver, pool, and database also have their own optimization layers.

```mermaid
flowchart LR
    A[Mapper call] --> B[Final SQL]
    B --> C{Matching statement already in executor?}
    C -->|No| D[Prepare statement]
    C -->|Yes| E[Reuse statement]
    D --> F[Bind call values]
    E --> F
    F --> G[Execute on DB]
```

## 2. Opening a Session with REUSE

Plain MyBatis:

```java
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.REUSE, false)) {
    // Call mappers within this session scope.
}
```

The `false` argument specifies non-auto-commit in a standard JDBC transaction path. Executor type and auto-commit are two separate choices.

You can set a default in configuration:

```xml
<settings>
    <setting name="defaultExecutorType" value="REUSE"/>
</settings>
```

A global default affects places that open sessions without specifying an executor explicitly. Only change it after understanding all usage scopes; there is no need to change the entire application just to try a task with a repeated SQL pattern.

Where you specifically want REUSE, select it explicitly at the point where the session is opened. Do not instantiate an executor yourself and attach it to a session in business code.

## 3. An UPDATE Example: Same SQL, Multiple Value Sets

Suppose table `app_account` has primary key `id` and boolean column `enabled`.

Mapper:

```java
public interface AccountMapper {
    @Update("""
        UPDATE app_account
        SET enabled = #{enabled}
        WHERE id = #{id}
        """)
    int setEnabled(
            @Param("id") Long id,
            @Param("enabled") boolean enabled);
}
```

The annotation belongs to `org.apache.ibatis.annotations`; the example uses a Java 17 text block.

Update flow:

```java
public long enableAccounts(List<Long> accountIds) {
    try (SqlSession session = sqlSessionFactory.openSession(
            ExecutorType.REUSE, false)) {
        try {
            AccountMapper mapper = session.getMapper(AccountMapper.class);
            long affectedRows = 0;

            for (Long accountId : accountIds) {
                affectedRows += mapper.setEnabled(accountId, true);
            }

            session.commit();
            return affectedRows;
        } catch (RuntimeException failure) {
            session.rollback();
            throw failure;
        }
    }
}
```

`List` belongs to `java.util`. The factory is configured with standalone JDBC MyBatis and has the mapper registered.

Each call produces the same SQL with equivalent placeholders:

```sql
UPDATE app_account SET enabled = ? WHERE id = ?
```

Different IDs do not change the SQL shape because values are bound separately. REUSE can retain the statement and re-parameterize it for each ID.

The method still calls the DB for each UPDATE. It does not automatically turn the loop into a single UPDATE covering multiple IDs, and it has no batch waiting point like BATCH.

`affectedRows` is the sum of row counts reported by the driver across operations, not necessarily the number of distinct accounts in the list. If the list contains duplicate IDs or updates an unchanged value, interpret it according to the business contract and how the driver reports affected rows.

## 4. Reuse Is Based on SQL, Not Values

In REUSE, the final SQL is the key factor in finding a statement that can be reused. This leads to different cases:

| Operation | Can the SQL be identical? | Reuse potential |
| --- | --- | --- |
| `WHERE id = #{id}`, changing ID | Yes | Suitable for reuse |
| Adding or removing a dynamic condition | Not necessarily | May create separate statements per shape |
| `IN` with varying placeholder counts | Usually different | May produce multiple statements |
| Injecting values into SQL with `${...}` | SQL may change per value | Reduces reuse potential and creates data boundary issues |
| Same meaning but different comments or whitespace | SQL text may differ | Not normalized into the same key by default |

REUSE is not a semantic analyzer that matches all logically equivalent SQL statements. Two queries that look similar in business terms do not necessarily have the same SQL text used by the executor.

Do not concatenate values into SQL to try to control reuse. The right approach remains keeping the necessary structure and binding data with `#{...}`.

### Dynamic SQL Still Works

REUSE does not forbid dynamic SQL. A session can encounter multiple SQL shapes and retain corresponding statements according to its mechanism.

However, if almost every call produces new SQL, the reuse benefit is lower. The number of retained statements can also grow in a long-lived session.

Do not force all conditions into a single hard-to-optimize SQL pattern solely to keep the text identical. Execution plan efficiency and business correctness matter more than theoretical reductions in prepare calls.

## 5. Reuse Scope Lies Within the Session/Executor

Two separate sessions do not automatically share statements retained by MyBatis's REUSE:

```text
session A: prepares and retains statement A
session B: has its own executor scope, does not directly borrow statement A
```

JDBC statements are tied to a connection and its state. REUSE does not create a shared `PreparedStatement` pool across all connections in a connection pool.

Therefore, an application that opens a new session for every mapper call may gain no reuse benefit across those calls. Patterns with multiple operations sharing SQL within the same session scope demonstrate the effect more clearly.

Do not stretch a session across multiple requests or share it among multiple threads just to increase the statement hit rate. A session also holds transactions, local cache, and other resources; altering its lifecycle that way can introduce greater cost and risk than benefit.

## 6. When Are Statements Released?

REUSE keeps statements in the executor for reuse and releases them at appropriate termination or flush points.

| Operation | What to understand |
| --- | --- |
| `session.flushStatements()` | With REUSE, can close retained statements; does not send a pending DML batch |
| `session.commit()` | Involves statement and transaction handling, changing the subsequent reuse scope |
| `session.rollback()` | Terminates along the failure path and handles associated resources |
| `session.close()` | Ends the session and releases resources per configuration |
| `session.clearCache()` | Clears local cache; not equivalent to closing all reused statements |

With REUSE, `flushStatements()` can return an empty `BatchResult` list because there is no batch queue like BATCH. An empty list does not mean no statements were ever executed or that the transaction was committed.

Calling flush after every UPDATE can defeat the very statement reuse scope you are trying to leverage. Only flush at boundaries with a concrete reason.

After commit, the same session object can continue to be used if the contract allows, but statements must be prepared again after the cleaned lifecycle. Keeping sessions short-lived per unit of work remains easier to reason about.

## 7. REUSE Differs from Local Cache and Second-Level Cache

| Mechanism | What is reused | Can it skip executing a SELECT? |
| --- | --- | --- |
| REUSE executor | Matching JDBC statement | Statement reuse alone does not do that |
| Local cache | Query results within session scope per configuration | Possible |
| Second-level cache | Results per namespace or corresponding cache configuration | Possible |
| Driver/server cache | Underlying statement or plan mechanism | Depends on how that layer works |

A SELECT called twice with the same parameters may not send the second call to JDBC because of the local cache. If you only look at logs and see fewer SELECTs, you cannot conclude that is an effect of REUSE.

Conversely, REUSE can reduce the number of `prepareStatement` calls while the number of executions stays unchanged. That is the primary effect to measure.

`useCache = false` controls second-level cache usage for the relevant statement; it does not automatically disable the local cache. When designing a REUSE experiment, control all cache layers that could eliminate the executions you intend to observe.

## 8. REUSE Does Not Guarantee the Server Only Parses Once

A call to `Connection.prepareStatement(...)` can be handled by a driver in various ways. The driver may use client-side prepared statements, server-side prepared statements, or its own cache. A connection pool may also wrap another reuse layer.

Therefore:

- Reducing API prepare calls does not automatically reduce server-side parses or compiles by the same proportion.
- Server execution plans still depend on DB configuration and behavior.
- Real-world gains may be small if the driver or pool already performs similar optimizations.
- Statement optimization does not solve queries that scan too many rows or lack indexes.

Do not treat REUSE as a blanket promise that every query will get faster. Choose it based on the operation pattern and measure on the real combination of driver, pool, and DB.

Attributes attached to JDBC statements such as fetch size, timeout, or statement type also need consistent usage and verification along the execution path. Do not assume every mapper call always creates a fresh statement to reapply settings the way SIMPLE does.

## 9. REUSE and Spring Need a Sufficient Session Scope

In MyBatis-Spring, you can configure a template to use REUSE:

```java
SqlSessionTemplate template = new SqlSessionTemplate(
        sqlSessionFactory, ExecutorType.REUSE);
```

The template is typically a managed bean, not recreated per request. In Spring Boot, check existing integration configurations before declaring additional beans.

When an appropriate Spring transaction wraps multiple mapper calls, operations can go through the session bound to that transaction and have scope to reuse statements.

Without a shared transaction, the template may open and release a session per call. Using the same singleton template does not mean a single `PreparedStatement` is held across all requests.

Do not arbitrarily switch executor types once a transaction already has a session bound to the same factory. MyBatis-Spring enforces executor consistency within that scope and may reject mid-transaction changes.

Do not manually call commit or close on the template to try to release statements. Transaction and session ownership belongs to the active Spring mechanism.

## 10. Measure Correctly: Fewer Prepares, Same Executions

A controlled test can use an UPDATE with identical SQL across many distinct IDs inside a non-auto-commit transaction.

| Metric | SIMPLE in sample case | REUSE in sample case |
| --- | --- | --- |
| Business operations | N | N |
| UPDATE executions | N | N |
| Observable JDBC-layer statement preparations | Can be close to N | Can be close to 1 with identical SQL and no intermediate release points |
| Commits | Per chosen boundary | Same boundary for fair comparison |

This is an expectation for the sample pattern, not a guarantee across every driver or plugin.

You can use a DataSource/Connection wrapper in tests to count prepare and execute calls. Account for all `prepareStatement` overloads used, especially with generated keys, and separate verification queries from workload metrics.

Prepare call counts observed through a wrapper are not necessarily server parse counts. If the goal is DB-side cost, add appropriate server-side metrics.

### Avoiding Measurement Bias

- Both approaches must run the same SQL, operation count, and commit boundaries.
- Fixture data must be equivalent; do not let the second run merely update the same values again and compare different outcomes.
- Control local cache and second-level cache if the workload involves SELECTs.
- Observe duration, execute count, memory, and statement resources together.
- Do not draw conclusions from a tiny run where initialization and warm-up costs dominate.

You do not need a massive benchmark if the question is simply whether code reuses statements in the right scope. A targeted behavioral test that counts calls can answer that.

## 11. Patterns That Reduce the Benefit of REUSE

| Execution pattern | Why it should be reviewed |
| --- | --- |
| Opening and closing a separate session per operation | No cross-operation reuse scope |
| SQL changes on nearly every call | Few statements are reused |
| Flushing constantly for no reason | Retained statements are released prematurely |
| Too many unique SQL statements in an overly long session | Can retain many statements and resources |
| Only a single keyed SELECT | May have zero reuse |
| Goal is reducing round trips for many INSERTs | REUSE still executes each operation individually; evaluate BATCH or multi-row SQL separately |

A loop of many statements is not by itself a reason to choose REUSE. You need to know whether they share SQL and resource scope.

If considering BATCH to reduce operation-sending overhead, you must accept a different contract for execution timing, errors, and affected row counts. Do not switch executors while keeping all assumptions of SIMPLE/REUSE code.

## 12. Testing Important Boundaries

| Case | Expectation |
| --- | --- |
| Same SQL, different values, same session | Values are rebound properly; statement can be reused |
| Dynamic SQL changes shape | No mixing of parameters or conditions between statements |
| Same SELECT with different parameters | Correct results; do not confuse statement reuse with result caching |
| Commit then continue executing | Statement scope is handled and re-prepared appropriately |
| Explicit flush | Not mistaken for commit; reused resources are released properly |
| UPDATE failure mid-transaction | Rollback and resource cleanup work properly |
| Two independent sessions | Do not share MyBatis statements unsafely |
| Spring multiple calls | Executor and session align with the actual transaction |

A good test confirms both that prepare calls decrease in the right pattern and that execute calls remain complete with correct data. Simply seeing fewer DB calls without knowing if it is caching or dropped operations does not prove REUSE works properly.

## 13. Key Takeaways

`ExecutorType.REUSE` reuses JDBC statements within a session/executor scope when SQL matches. It rebinds values and still executes each operation, differing from result caching and from batch queuing.

Choose REUSE when you have many operations sharing the same SQL shape within a reasonable unit-of-work scope. Keep sessions short, understand statement release points, and measure prepare separately from execute to see real gains without mistaking them for caching or driver optimizations.