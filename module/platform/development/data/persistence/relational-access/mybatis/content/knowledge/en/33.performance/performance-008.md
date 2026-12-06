# Evaluating SIMPLE, REUSE, and BATCH With Appropriate Measurements

`ExecutorType` determines how MyBatis organizes part of its work with JDBC statements. It does not change SQL business semantics, does not automatically make an unindexed query faster, and does not guarantee identical optimization behavior across all drivers.

In the **Performance** chapter of the **MYBATIS** module, this lesson compares `SIMPLE`, `REUSE`, and `BATCH` according to their actual mechanics, transaction boundaries, and when work truly happens. The goal is to pick an executor using measurements that capture the full workload—especially avoiding false conclusions from unflushed batch calls.

## 1. What Do the Three Executors Solve?

| Executor | Core Mechanism | Scenario Worth Evaluating |
| --- | --- | --- |
| `SIMPLE` | Prepares a statement per operation needing execution | Clear default, mixed workloads |
| `REUSE` | Reuses statements by SQL within executor scope | Repeated executions of identical SQL shapes in an appropriate session |
| `BATCH` | Queues writes into JDBC batches and executes on flush | Many writes that can be organized into groups |

The table describes the execution path when JDBC is needed. Caching can prevent a query from hitting the database; wrapper layers and integration configurations must also be factored into measurements.

Do not conflate these three distinct mechanisms:

- MyBatis retaining a `Statement`/`PreparedStatement` for reuse.
- A driver or connection pool maintaining its own statement cache.
- A database server caching or reusing execution plans.

They can coexist and influence results, yet `ExecutorType.REUSE` is not by itself a system-wide plan cache.

## 2. SIMPLE: The Baseline That Must Be Measured Properly

With `SIMPLE`, each operation needing execution creates/prepares a statement along MyBatis's path, binds parameters, executes, and closes statement resources per its lifecycle.

Its practical strength is predictable behavior. In a typical write mapper call, execution work happens inside that call rather than queuing for a later batch.

However, “preparing a statement per operation” does not mean the server always parses and plans from scratch at identical cost. Drivers, server-side prepares, or lower-level caches may reduce part of that work.

`SIMPLE` is a solid baseline because it reveals how much overhead reuse or batching could actually remove. If most time goes to locks, I/O, or SQL reading too much data, switching executors may yield only a small difference.

## 3. REUSE: SQL Shape and Session Scope Matter Greatly

`REUSE` retains statements to reuse for matching SQL inside the executor. Thus, its benefit depends on:

- Identical SQL occurring repeatedly.
- Executions falling within an executor/session scope where reuse remains valid.
- Statements not already being closed or cleared at relevant flush/transaction boundaries.
- The driver/pool not already optimizing away so much of that cost that little gain remains.

Example of identical SQL with differing parameters:

```sql
UPDATE inventory
SET available = ?
WHERE tenant_id = ? AND product_id = ?
```

A stable SQL shape favors reuse. By contrast, a dynamic SQL mapper might produce:

```sql
UPDATE inventory SET available = ? WHERE product_id = ?
```

and:

```sql
UPDATE inventory SET available = ?, reserved = ? WHERE product_id = ?
```

These are two different SQL strings despite sharing one mapper ID. An `IN` clause with varying placeholder counts also creates different shapes.

Do not measure only how many mapper methods were called. Know the distribution of final SQL strings and how often each shape executes within a single session scope.

### REUSE Does Not Live Across Arbitrary Transactions

Statement resources are cleaned up according to executor lifecycle and related flush/commit/rollback operations. Never assume a statement stays alive indefinitely across sessions or across every commit.

In Spring applications, sessions may be bound to transactions. If each non-transactional mapper call opens a short standalone session, `REUSE` has very little chance to reuse statements across those calls. Measuring a loop inside one long session and extrapolating the same benefit to a one-call-per-request workload is invalid.

## 4. BATCH: A Mapper Call Is Not Yet a Completed Write

With `BATCH`, MyBatis binds parameters and adds the operation to a JDBC batch. Sending and executing the batch occurs at the appropriate flush point.

```text
mapper.insert(a) -> add to batch
mapper.insert(b) -> add to batch
mapper.insert(c) -> add to batch
flushStatements() -> execute batch
commit() -> finalize transaction if successful
```

How the driver transmits data and optimizes batches specifically depends on implementation, configuration, and statement type. Do not assert that every batch always turns into one multi-row SQL statement or strictly one network round trip.

### Update Return Values Are Not Yet Actual Row Counts

A mapper method returning `int` under the batch executor may receive an internal sentinel value instead of the final update count. Never sum return values from `insert()`/`update()` and report them as rows written.

Batch execution outcomes are observed post-flush via `BatchResult` and JDBC update counts. Special values such as `Statement.SUCCESS_NO_INFO` mean execution succeeded without a specific row count; `Statement.EXECUTE_FAILED` indicates a failed element when the driver reports it accordingly.

If the driver throws `BatchUpdateException`, result details may reflect only part of the batch. Do not assume all subsequent commands ran, or that prior commands committed.

### Generated Keys Are Usually Ready Only After the Appropriate Execution Phase

For JDBC-returned generated keys, assigning keys to batch objects is typically tied to the batch execution phase per key-generator configuration and driver capabilities. Do not use an ID as though it were guaranteed present immediately after each `mapper.insert()`.

If business logic needs the key right away to insert child records, design flush ordering, ID generation, or write strategy explicitly. Never switch code that expects immediate keys over to `BATCH` without re-testing.

## 5. Batches Are Grouped by SQL, Statement, and Order

In MyBatis's default batch mechanism, consecutive operations matching in SQL and mapped statement can be grouped together. Interleaving another statement or altering dynamic SQL can create extra groups.

For example:

```text
A, A, A, A -> favors one consecutive group
A, B, A, B -> can split into multiple groups
```

Having the same mapper ID is not enough if the final SQL changes. Identical SQL strings from two different mapped statements should also not be assumed to always merge into one group.

Grouping operations can improve batching, yet reordering can affect foreign keys, locks, triggers, and business logic. Reorder only when operations genuinely permit it.

A query that has to hit the database under a batch executor can cause pending writes to flush before reading. Do not put a SELECT in the middle of a loop and still assume all writes wait until the end. Equally, do not assert every SELECT call always incurs a round trip or always flushes, because caching and execution layers can affect the real path.

## 6. Flush, Commit, and Transaction Size Are Three Separate Decisions

- **Flush:** send pending batches to JDBC execution and retrieve corresponding results.
- **Commit:** finalize the transaction.
- **Chunk transactions:** finish one transaction and start another independent scope.

Flushing every 500 records does not mean committing every 500 records. Flushed records can still belong to a large uncommitted transaction, continuing to hold locks and consume database transaction logs.

Conversely, committing every record drastically alters cost and atomicity. Do not compare `SIMPLE` committing row by row against `BATCH` committing once for the entire set and credit all gains to the executor.

Flush size must balance trade-offs:

| Too Small a Group | Too Large a Group |
| --- | --- |
| Frequent batch execution overhead | Retains many parameters/objects in memory |
| Harder to capture grouping gains | Large payloads and driver overhead |
| Potentially more round trips | Errors surface late, harder to isolate |
| | Risk of hitting limits or timeouts |

No single size fits every driver, SQL statement, and row width. Beyond row counts, account for byte size and bind parameter count per operation.

## 7. Batch Example in Plain MyBatis

The following example illustrates one transaction containing multiple flushes. `InventoryUpdate` is the parameter object; `InventoryMapper.updateAvailable` has stable SQL and does not depend on write outcomes before flushing.

```java
import java.sql.Statement;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

public void updateInventory(List<InventoryUpdate> updates, int flushSize) {
    if (flushSize <= 0) {
        throw new IllegalArgumentException("flushSize must be positive");
    }

    try (SqlSession session = sqlSessionFactory.openSession(
            ExecutorType.BATCH, false)) {
        try {
            InventoryMapper mapper = session.getMapper(InventoryMapper.class);
            int pending = 0;

            for (InventoryUpdate update : updates) {
                mapper.updateAvailable(update);
                pending++;
                if (pending == flushSize) {
                    verifyBatchResults(session.flushStatements());
                    pending = 0;
                }
            }

            if (pending > 0) {
                verifyBatchResults(session.flushStatements());
            }
            session.commit();
        } catch (RuntimeException failure) {
            session.rollback();
            throw failure;
        }
    }
}

private static void verifyBatchResults(List<BatchResult> results) {
    for (BatchResult result : results) {
        for (int count : result.getUpdateCounts()) {
            if (count == Statement.EXECUTE_FAILED) {
                throw new IllegalStateException(
                    "A batch element failed: "
                        + result.getMappedStatement().getId()
                );
            }
        }
    }
}
```

`sqlSessionFactory` is a class dependency. This pattern uses plain MyBatis, not manual session management inside an already Spring-managed MyBatis-Spring transaction.

The helper illustrates detecting returned failure markers. It does not prove each UPDATE affected exactly one row. If business rules require exact row counts, also handle zero update counts, count-less success markers, and whether the driver supplies the required information.

The driver may also throw immediately during `flushStatements()` rather than returning an array containing `EXECUTE_FAILED`. On error, inspect the cause chain, `BatchUpdateException`, chained next exceptions, and batch group details.

Closing the session releases resources. Rollback handling in real applications must preserve the original failure if rollback itself fails; do not let a logging wrapper mask the original execution exception.

## 8. Choosing Executors in Spring Requires Proper Boundaries

With MyBatis-Spring, the executor is selected via configuration or an appropriate `SqlSessionTemplate`/factory. A batch template can look like:

```java
new SqlSessionTemplate(sqlSessionFactory, ExecutorType.BATCH)
```

This is an illustrative configuration expression and does not by itself bind mappers to that template. Which factory/template a mapper uses must be configured consistently.

Do not switch executors mid-flight within a session already bound to a transaction. MyBatis-Spring enforces constraints on the executor type of a session participating in a transaction; calling a different template within the same scope may be rejected if incompatible.

If using a separate transaction for batching, explicitly design its scope, Spring proxy invocation, and desired atomicity. Splitting one business operation into multiple transactions just to dodge an executor constraint can introduce partial-commit states.

Measure Spring workloads with the expected production setup, including transaction manager, datasource, session lifecycle, and mapper bindings. A standalone `openSession()` benchmark helps understand mechanics, not replace integrated-path evaluation.

## 9. Designing a Fair Comparison

Pick a specific question, such as: “For 10,000 UPDATEs of the same SQL shape, one transaction, the current driver, and grouped flushes, which executor achieves the best throughput within our memory budget?”

Variables to keep equivalent:

| Factor | Must Control |
| --- | --- |
| SQL and data | Same predicates, updated columns, key distribution, and value widths |
| Actual impact | Same matched row counts, constraints, triggers, and generated keys |
| Transactions | Same transaction count and commit boundaries |
| Operation order | Same order when comparing executors, or clearly document changes |
| Driver/database | Same versions and relevant options |
| Session | Scope matching the use case |
| Load | Same concurrency and submission rate |
| Cache/warm-up | Explicitly record state and preparation |

If also testing batch sizes, treat that as a separate experimental dimension. Do not change executor, commit size, SQL, and driver options together and attribute the result to one single factor.

Measure on representative data. Updating the same few rows in a loop may only measure lock/cache contention for a scenario completely unlike updating thousands of distributed keys.

## 10. Where Should the Timer Start and End?

### 10.1. Measuring Total Completed Work

For write operations, the primary timer should encompass the required parts of the use case:

```text
open required session/transaction scope
  -> all mapper calls
  -> all flushes
  -> commit
  -> close/release per defined boundary
```

Connection acquisition can be included or timed separately depending on the question, provided the same definition is used across options.

If the timer stops right after the `mapper.update()` loop in `BATCH`, substantial execution work may not have occurred yet. That number only reflects queuing work into the batch, not completed write throughput.

### 10.2. Timing Phases to Understand Causes

Sub-timers may include:

- Enqueue/bind time through the mapper.
- Time for each `flushStatements()`.
- Commit duration.
- Connection acquisition time and total connection hold time.

These sub-timers sit inside the total timer; do not add them onto the total again. If commit automatically flushes remaining items, account for that when interpreting commit duration.

Measure with a monotonic clock such as `System.nanoTime()` inside the JVM. Do not subtract wall-clock timestamps from two unsynchronized machines to infer the cost of a small phase.

## 11. Metrics That Should Be Reported

| Metric | Purpose |
| --- | --- |
| Full use-case duration | Latency of work completed within the chosen boundary |
| Successful throughput | Rows/operations durably committed per unit time |
| p50/p95 distribution | Variance and slow tail under load |
| Prepare/execute/batch counts | Verifies overhead-reduction mechanism |
| Group counts and batch sizes | Shows how batches actually coalesced |
| CPU, allocations, GC | Java-side cost |
| Retained memory awaiting flush | Risk of oversized groups |
| Database CPU/I/O/locks | Server-side bottlenecks |
| Errors and timeouts | Avoids inflated throughput by ignoring failures |

Distinguish operations requested, executed, and committed. When the driver reports `SUCCESS_NO_INFO`, do not fabricate an exact total update count from absent data.

Also verify final row counts or required business invariants. An option that appears fast because its UPDATE matched no records is not equivalent to one that actually modified the right rows.

## 12. Interpret Results by Mechanism, Not Executor Name

Common result patterns you may see:

### REUSE Nearly Equals SIMPLE

Hypotheses to check:

- Each session performs only a few operations.
- Dynamic SQL generates many distinct shapes.
- Driver/pool already eliminated most prepare overhead.
- Database SQL execution itself dominates the cost.

Do not conclude `REUSE` is broken simply because no dramatic improvement appears.

### BATCH Is Fast in the Loop Yet Total Time Barely Changes

The measurement may simply have shifted work into flush/commit. Check the total timer and server metrics. Network overhead may also have dropped while locks or I/O remain dominant.

### Larger Batches Worsen p95 and Memory

Groups may retain too many parameters, create large execution spikes, or increase driver/server pressure. Higher average throughput is insufficient if it breaches the application's tail-latency and memory budgets.

### A Driver Optimization Changes BATCH Dramatically

Some drivers can optimize or rewrite batches under specific conditions and settings. Verify statement types, generated keys, equivalence, and actual data; never claim a setting applies uniformly to every SQL statement.

When reporting, state the configurations affecting results and the workload to which conclusions apply.

## 13. Cases Requiring Dedicated Measurements

- **Repeated SELECTs:** `REUSE` can affect prepares; `BATCH` does not turn SELECTs into result sets read in write batches.
- **Cursors:** cursor creation time excludes full consumption; executors do not replace resource-lifecycle management.
- **Multi-row SQL:** one multi-tuple INSERT and multiple INSERTs added to a JDBC batch are two distinct strategies.
- **Generated keys:** fetching and mapping keys can alter overhead and grouping behavior.
- **Mid-batch failures:** detection timing and failed-element reporting differ from single-statement execution.
- **Write-then-read:** interleaved queries can flush batches and alter grouping.
- **Multiple threads:** each task needs an appropriate session scope; plain `SqlSession` is not an arbitrarily shared concurrent object.

Do not use results from one job shape to dictate the same executor across every mapper in an application.

## 14. Selection Checklist

1. Characterize read/write workload, operation count, and immediate key/update-count needs.
2. Hold SQL, data, and commit boundaries equivalent during comparisons.
3. With `REUSE`, check whether SQL genuinely repeats inside the same session.
4. With `BATCH`, verify consecutive groups, flushes, generated keys, and error handling.
5. Include mapper, flush, and commit inside total evaluated duration.
6. Verify business outcomes and actually succeeded row counts.
7. Watch memory, pool, and database behavior as group size or load increases.
8. Pick the option meeting the use case's goals, then test under realistic integrated configuration.

`SIMPLE`, `REUSE`, and `BATCH` are execution-organization tools with distinct strengths. Reliable conclusions come from completed work, clear transaction scopes, and measurements explaining the underlying mechanism—not from timing a mapper loop alone.