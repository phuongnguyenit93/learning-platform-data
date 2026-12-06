# Choosing an Executor Based on Data Access Characteristics

The executor determines how MyBatis uses JDBC statements to carry out work. Choosing the right executor can reduce statement preparation overhead or group write operations, but it does not fix slow SQL on its own, does not alter transaction boundaries, and does not make every workload faster.

The three common options are SIMPLE, REUSE, and BATCH. Selection should start from the data access pattern: operation count, SQL repetition, need for immediate results, generated keys, session lifecycle, and failure contract.

## 1. Three Options Addressing Three Focuses

| Executor | Focus | Contract to note |
| --- | --- | --- |
| SIMPLE | Executes statements normally per operation | Easy to observe errors and affected row counts at DML calls |
| REUSE | Retains statements with matching SQL for reuse within the session | Still executes each operation; requires a scope with repeated SQL |
| BATCH | Accumulates write operations and executes in batches | Errors, affected row counts, and generated keys may appear later |

Do not read this table as a performance ranking `SIMPLE < REUSE < BATCH`. They involve different trade-offs.

```mermaid
flowchart TD
    A[Identify workload] --> B{Need DML result immediately for next step?}
    B -->|Yes| C[SIMPLE or REUSE]
    B -->|No| D{Many compatible write operations to group?}
    D -->|Yes| E[Evaluate BATCH]
    D -->|No| C
    C --> F{Same SQL repeated within one session?}
    F -->|Yes| G[Benchmark REUSE vs SIMPLE]
    F -->|No| H[SIMPLE is a clear starting point]
```

The diagram is an initial screening guide. Driver, cache, transaction, and actual SQL factors still need verification.

## 2. Questions to Answer Before Changing Executors

1. Is the workload mostly reads or writes?
2. How many mapper calls occur in a single unit of work?
3. Does the final SQL repeat, or does each call take a different shape?
4. Do the calls share one session, or is the session closed after every call?
5. Does code check `rows == 1` immediately after each UPDATE?
6. Are DB-generated IDs needed before creating child records?
7. Must the entire job be atomic, or can it commit in parts?
8. Must errors be reported immediately per row, or can they be handled at chunk boundaries?

An option that only reduces prepares will not solve the cost of transferring large data volumes. An option that defers writes may clash with code using UPDATE results as an immediate business condition.

## 3. Single Queries or Low-Repetition Operations: Start with SIMPLE

For example, requests reading an account by key or updating an independent row rarely have much opportunity to reuse statements within the same session.

SIMPLE is usually an easy choice when:

- Each unit of work has few operations.
- Statements differ significantly.
- Code needs errors and affected row counts immediately.
- There is no data showing statement preparation is a significant cost.

Opening a session explicitly:

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.SIMPLE, false)) {
    // Perform unit of work then commit or rollback.
}
```

`ExecutorType` and `SqlSession` belong to `org.apache.ibatis.session`.

SIMPLE does not mean every SQL statement is lightweight or needs no tuning. If a SELECT scans millions of rows, choosing an executor does not replace checking indexes, execution plans, and filter predicates.

## 4. Same SQL, Multiple Value Sets: Consider REUSE

Suppose a job updates the same status column for many IDs using SQL:

```sql
UPDATE app_account SET enabled = #{enabled} WHERE id = #{id}
```

As IDs vary, the SQL structure can remain identical. REUSE keeps the matching JDBC statement in the session's executor and rebinds values for each execution.

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.REUSE, false)) {
    try {
        AccountMapper mapper = session.getMapper(AccountMapper.class);
        for (Long id : ids) {
            int rows = mapper.setEnabled(id, true);
            // Can handle this execution's result per the contract.
        }
        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

This example assumes the mapper is registered and `setEnabled` is an UPDATE returning `int`. Interpreting affected row counts must follow the actual SQL and driver, especially when updating to an unchanged value.

REUSE fits better when:

- Many operations share the same SQL shape.
- Operations sit inside a reasonable session scope.
- Immediate per-operation results are still needed.
- Measurements show statement preparation cost matters.

REUSE does not combine UPDATEs into a single batch execution. The number of executions can still equal the number of mapper calls.

### Factors Reducing REUSE Benefits

Dynamic SQL adding/removing many conditions, `IN` clauses with varying placeholder counts, or differing comments can produce distinct SQL texts. When SQL differs every time, few statements get reused.

Do not alter query semantics just to force identical shapes every time. A generic, hard-to-optimize SQL statement can cost more than the prepare overhead it saves.

## 5. Many Writes Without Immediate Result Needs: Evaluate BATCH

BATCH is worth testing for imports or bulk updates where many operations can be sent in groups.

A plain MyBatis skeleton:

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.BATCH, false)) {
    try {
        AccountImportMapper mapper = session.getMapper(AccountImportMapper.class);
        int pending = 0;

        for (AccountImportRow row : rows) {
            mapper.insert(row);
            if (++pending == 500) {
                List<BatchResult> results = session.flushStatements();
                verifyResults(results);
                pending = 0;
            }
        }
        if (pending > 0) {
            verifyResults(session.flushStatements());
        }

        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

This is an orchestration skeleton: `AccountImportRow` is an application command, the mapper holds a registered INSERT, and `verifyResults` must be written per JDBC and business contracts. `BatchResult` belongs to `org.apache.ibatis.executor`; `List` belongs to `java.util`.

The threshold 500 only illustrates a flush boundary. It is not a default optimal size for every DBMS.

With BATCH:

- Immediate mapper return values are not final row counts.
- Errors may arise at flush or commit.
- Update counts may contain `Statement.SUCCESS_NO_INFO` instead of exact counts.
- Generated keys may only be populated after batch execution.
- Multiple flushes can still belong to one transaction until committed.

You must accept and design around those characteristics before treating BATCH as a simple performance toggle.

## 6. When Row Counts Protect Business Invariants

Stock reservation example:

```sql
UPDATE inventory
SET available_quantity = available_quantity - #{quantity}
WHERE product_id = #{productId}
  AND available_quantity >= #{quantity}
```

The application needs to know whether the UPDATE affected exactly one row before announcing a successful reservation.

With SIMPLE or REUSE, the result can be read immediately under normal execution. With BATCH, the mapper call may only queue the operation; subsequent code cannot rely on the immediate return value as before.

```java
int rows = mapper.decreaseAvailable(productId, quantity);
if (rows != 1) {
    throw new IllegalStateException("Stock was not reserved");
}
```

The snippet above only makes sense when the executor and statement provide immediate execution results as the contract assumes.

You could batch and then flush to check results before the next step, but that adds boundaries and can erase most grouping benefits. Design for correctness requirements first, then benchmark optimizations.

Mappers returning `boolean` or `void` do not give batches immediate results either. In particular, a boolean computed from an immediate return count must not be read as a final DB outcome in a batch.

## 7. When Generated Keys Are Needed for Parent-Child Writes

A common flow:

```text
INSERT parent
retrieve parent ID
INSERT multiple children referencing that ID
```

With SIMPLE/REUSE and driver-supported generated keys, the ID can be obtained right after executing the parent INSERT. With BATCH, the ID may not yet be available at the mapper call.

Options to consider:

| Need | Handling approach |
| --- | --- |
| Parent ID needed immediately, few operations | SIMPLE or REUSE is usually easier to coordinate |
| Want to batch many parents then many children | Design clear execution phases and key-retrieval timing |
| IDs pre-generated by the application or another mechanism | Avoids waiting for post-flush generated keys while preserving order and foreign keys |
| Driver returns insufficient or unexpected keys | Do not guess IDs; choose a tested strategy |

Flushing parents before building children can be a valid design. It does not mean parents are committed. Children and parents can still share one transaction if boundaries are maintained properly.

Do not pick BATCH first and try to patch around it by taking the first ID and incrementing for subsequent rows.

## 8. Read-Heavy Queries: Executors Do Not Replace Fetch Size or Consumption Strategy

A report returning millions of rows is usually dominated by SQL, transferred data, result mapping, and application object retention in memory.

Choosing BATCH does not turn SELECTs into parallel query batches or memory-efficient reads. Consider:

- Exact columns and row counts actually needed.
- Execution plans and indexes.
- Offset or keyset pagination where appropriate.
- Fetch size per JDBC driver capabilities.
- Cursor or `ResultHandler` with an open session scope.
- Nested result mapping and sub-queries.

REUSE can help if there are many SELECTs with identical SQL and varying parameters in a session, but it does not reduce execution counts just by reusing statements.

If calling the same SELECT with identical parameters produces no second SQL log, it may be the local cache or second-level cache. Do not mistake result caching for an executor effect.

## 9. N+1 and Poor SQL Must Be Fixed at the Query Layer

A parent SELECT followed by a child SELECT per parent can still cause N+1 even with REUSE. It may cut down prepares for child SQL, but it does not eliminate database round trips.

BATCH does not automatically merge those SELECTs into a single child query by ID list either.

If round-trip count is the main bottleneck, evaluate JOINs, batched child reads via `IN`, or another query strategy while preserving cardinality and pagination.

Similarly, an UPDATE expressible as one proper set-based SQL statement need not be implemented as thousands of mapper calls. Compare options by final SQL and business contract, not merely executor name.

## 10. SQL Shape and Operation Order Affect Batching

The batch executor can group consecutive operations sharing the same mapped statement and matching SQL. Interleaving multiple statement types or dynamic SQL producing variants can yield multiple execution groups.

```text
INSERT A
INSERT A
UPDATE B
INSERT A
```

Do not assume all `INSERT A` calls above are merged into a single group regardless of order.

You can group work by operation type to improve batching if business rules allow. However, do not reorder when it affects foreign keys, versions, validation outcomes, or input row semantics.

Preserving original row positions is also important for import diagnostics. An optimization that makes errors hard to trace back to input rows can substantially raise operational cost.

## 11. Executor and Transaction Are Two Orthogonal Axes

| Choice | What it determines |
| --- | --- |
| SIMPLE/REUSE/BATCH | How statements are used and executed |
| Auto-commit | How statements are completed on the connection in that mode |
| Commit per entire job or per chunk | Atomicity boundary |
| Isolation | Visibility rules and concurrent transaction interaction |
| Flush size | Amount of pending work sent at each batch boundary |

Flushing every 500 then committing once differs from committing after every 500. The latter cannot roll back earlier committed chunks if the final chunk fails.

REUSE also does not permit holding a session open across multiple requests just to get more statement reuse. Session lifecycle must match the unit of work and resource bounds.

Choosing an executor does not replace concurrency safeguards such as atomic UPDATE predicates, optimistic locking, or proper locking.

## 12. Spring Configuration Must Stay Consistent per Scope

You can configure `SqlSessionTemplate` with a specific executor, provided you understand session binding to transactions:

```java
SqlSessionTemplate batchTemplate = new SqlSessionTemplate(
        sqlSessionFactory, ExecutorType.BATCH);
```

A singleton template does not hold a single raw session across all requests. Batch or reuse benefits only appear when calls are coordinated inside an appropriate scope.

If the same transaction already has a session bound for a factory with one executor type, do not arbitrarily switch to another executor via a different template. MyBatis-Spring may reject that switch to maintain consistency.

Splitting transactions just to use a different executor also alters atomicity. Treat that as a business decision, not a configuration trick.

Do not manually call commit, rollback, or close on the template. Let Spring's transaction manager complete the declared scope.

## 13. Do Not Change the Global Default Before Auditing Callers

Core configuration might be:

```xml
<settings>
    <setting name="defaultExecutorType" value="SIMPLE"/>
</settings>
```

Switching to REUSE or BATCH affects every site that opens a session without choosing explicitly. Audit existing assumptions:

- Do callers need immediate update counts?
- Are generated keys read right after INSERT?
- Is there per-row error catching logic during imports?
- Are SELECTs interleaved among writes?
- Is the actual session scope long enough to group or reuse?
- Do boolean mappers interpret immediate DML results?

Configuration takes effect when creating the session/executor; do not view it as a hot switch for active sessions.

A controllable rollout path is choosing the executor for one clearly bounded task, measuring and testing it first, and only then considering broader use.

## 14. Measure Against Concrete Hypotheses

| Hypothesis | Metrics to observe |
| --- | --- |
| REUSE reduces preparation overhead | Prepare count, execute count, and duration on the same workload |
| BATCH reduces write-sending overhead | Batch executions, group count, flush time, and total duration |
| Batch memory grows too large | Pending operations, retained objects, and heap as flush size varies |
| Query is slow due to DB | Execution plan, rows read, DB time, and lock waits |
| Session too short to benefit | Session count, borrowed connections, and calls per scope |

Approaches must use equivalent data, identical commit boundaries, and identical correctness requirements. Never compare per-row-commit SIMPLE against single-commit BATCH and attribute the entire difference to the executor.

Drivers and pools may have their own statement caches or batch optimizations. JDBC API call counts do not always equal network round trips or server parses, so state clearly which layer is being measured.

Do not invent a fixed row-count threshold above which BATCH always wins. Row width, bind parameter count, driver, SQL, and error handling all affect the outcome.

## 15. Practical Selection Matrix

| Workload characteristic | Starting choice | Conditions to verify |
| --- | --- | --- |
| One or few independent operations | SIMPLE | Correct SQL and transactions |
| Many operations with same SQL, immediate results needed | REUSE vs SIMPLE | Same session, meaningful prepare cost, bounded retained statements |
| Many INSERT/UPDATEs where results can wait | BATCH | Flush, update counts, errors, and keys are designed |
| Conditional UPDATE deciding next business step | SIMPLE or REUSE | Accurate row-count interpretation for DB/driver |
| Parent-child writes depending on DB-generated IDs | SIMPLE/REUSE or phased batch | When keys become ready |
| Large multi-row reports | Pick by statement pattern, optimize reading separately | Cursor, fetch size, SQL, and memory |
| N+1 | Fix query strategy | Executors do not eliminate SELECT count |
| SQL changes on nearly every call | SIMPLE is a clear baseline | Reuse/batch gains may be low |

## 16. Testing Before Accepting the Choice

Prove not only speed, but the contract:

- All operations execute with the right bound values.
- Business-required results are available at the right time.
- Generated keys populate the right objects.
- Mid-job failures roll back to the desired boundary.
- Batch errors at flush/commit report sufficient diagnostic info.
- No connection or statement leaks on success or failure.
- Transaction scopes are not altered merely to make benchmarks look better.

For REUSE, verify both fewer prepares and complete executes. For BATCH, trigger an error after a successful flush to confirm prior uncommitted work rolls back properly. With Spring, run through real configuration and proxies rather than mocking mappers alone.

## 17. Key Takeaways

SIMPLE works well when a clear execution path is needed and statement optimization opportunities are limited. REUSE is worth testing when identical SQL repeats in one session yet per-operation results remain necessary. BATCH suits bulk writes when the application accepts deferred execution and deferred errors.

Choose based on workload and correctness contract first, then measure prepares, executes, flushes, memory, and transactions in a realistic environment. The executor is an execution-layer tool; SQL, session lifecycle, and business invariants still determine most of a data access design's quality.