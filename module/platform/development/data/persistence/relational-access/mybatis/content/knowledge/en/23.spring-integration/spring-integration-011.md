# Limitations When Mixing Standalone SqlSession with Spring-Managed Sessions

A `SqlSession` opened with `sqlSessionFactory.openSession()` does not automatically become the session MyBatis-Spring manages for mapper beans. It has its own executor, local cache, and lifecycle. Yet that **does not guarantee it has an independent JDBC transaction**.

If the factory uses `SpringManagedTransactionFactory` and shares the current Spring transaction's `DataSource`, a manually opened session may obtain the exact connection Spring already bound to that transaction. The application then has two distinct sessions operating on one database transaction, while their cache and batch states are not unified.

Conversely, if the manually opened session genuinely uses an independent connection, its commit can persist even if the outer Spring transaction rolls back. Consequently, mixing session styles must be treated as a transactional architecture change, not merely an alternative API call.

## 1. Distinguishing Three Levels of Independence

| Level | Question to Answer |
|---|---|
| Session object | Is it the exact same underlying `SqlSession`? |
| JDBC resource | Do the two sessions share the same transactional connection? |
| Commit/rollback unit | Who decides whether each part's data is saved or discarded? |

Two distinct sessions can share one connection. Two connections pointing to the same database URL can still belong to two independent transactions. Running on the same thread or inside the same `@Transactional` method also does not prove all opened sessions share the same lifecycle.

In this article:

- **Spring-managed session** is the session used by mappers/`SqlSessionTemplate` via MyBatis-Spring and synchronized with the transaction.
- **Manually opened session** is a session application code retrieves directly via `openSession()` and retains, closes, or completes itself.
- **Independent transaction** should only be used when resources and commit boundaries are genuinely independent.

Keep these three concepts distinct when reading code or analyzing bugs.

## 2. Baseline Path When Using Mapper Beans

In standard integration:

```mermaid
flowchart LR
    S[Transactional Service] --> M[Mapper Bean]
    M --> T[SqlSessionTemplate]
    T --> U[MyBatis-Spring gets session for factory]
    U --> SS[Transaction-Bound Session]
    SS --> C[Spring-Managed Connection]
```

MyBatis-Spring coordinates creating or reusing sessions, registering synchronizations, and releasing sessions at the right time. The transaction manager governs committing or rolling back the connection.

Services should invoke injected mappers:

```java
@org.springframework.transaction.annotation.Transactional(
    transactionManager = "appTransactionManager"
)
public void updateProduct(long id, String name) {
    productMapper.rename(id, name);
    auditMapper.insert(id, "RENAMED");
}
```

When mappers are bound to the right transactional factory and data source, they join the designed unit of work without the service opening sessions manually.

## 3. What Changes When Calling openSession() Mid-Method?

An example worth reconsidering:

```java
@Transactional(transactionManager = "appTransactionManager")
public void updateProduct(long id, String name) {
    productMapper.rename(id, name);

    try (org.apache.ibatis.session.SqlSession raw =
             sqlSessionFactory.openSession(false)) {
        AuditMapper other = raw.getMapper(AuditMapper.class);
        other.insert(id, "RENAMED");
        raw.commit();
    }
}
```

Just by reading the snippet, you cannot immediately conclude whether the audit committed independently or remained part of the outer transaction. You must check:

1. Which transaction factory does `raw`'s factory use?
2. Which data source does it use, and does it match the Spring-managed resource?
3. Is the connection acquired through a Spring-transaction-aware mechanism?
4. Under what lifecycle is the manually opened session registered and completed?

Even when using the same `SqlSessionFactory`, `openSession()` is not a call to "get the session bound to mapper beans." It creates a new session. That new session's connection mechanism may recognize Spring transactions, yet its session and executor remain separate from the session managed by the template.

## 4. Case A: Both Sessions Share the Spring Connection

Assumptions:

- A Spring transaction is genuinely active on the current thread.
- The factory uses `SpringManagedTransactionFactory`.
- Both the factory and the transaction manager use the exact same transactional data source.

The manually opened session can obtain the connection already bound to the transaction through Spring's resource management mechanism.

```mermaid
flowchart TD
    TM[Transaction Manager] --> C[Transaction Connection]
    A[Template-Managed Session] --> C
    B[Session Opened via openSession] --> C
    A --> CA[Local Cache and Executor A]
    B --> CB[Local Cache and Executor B]
```

Key consequence: sharing a connection does not make two sessions share a local cache, batch queue, or full session completion state.

### 4.1. `raw.commit()` Does Not Necessarily Perform a Physical Commit

When `SpringManagedTransaction` sees that the connection belongs to a Spring transaction, it does not physically commit the connection in place of the transaction manager.

Therefore:

```java
raw.commit();
```

may complete work at the raw session's executor/cache level without producing an independent JDBC commit. The outer transaction can still roll back DML already executed over that connection.

The method name `commit` is not enough to infer a durable data boundary. You need to know whether the underlying transaction layer has authority to commit the connection.

### 4.2. `raw.rollback()` Does Not Create a Scoped Rollback Region

Under the same assumptions, calling rollback on the raw session is not a mechanism to "undo only the SQL just run by the raw session" on the shared connection. It may act on the raw session's executor state without physically rolling back the Spring-managed connection.

If the entire transaction must be canceled, propagate an error or mark rollback via Spring's transaction API per contract. If a separate transaction is needed, design a separate transaction using the right mechanism.

### 4.3. `raw.close()` Does Not Mean Rolling Back Executed DML

In a typical standalone manual session, a reader might expect closing without committing to discard changes. That expectation must not be applied mechanically when the underlying connection belongs to Spring.

The raw session may run its own close/rollback logic at the executor level, yet `SpringManagedTransaction` still does not physically roll back the Spring-owned connection. If the outer transaction later commits, DML executed by the raw session on the shared connection can still be persisted.

This also makes second-level caching hard to keep consistent: the raw session has its own cache lifecycle while its database changes may commit on the outer connection's lifecycle. For instance, the raw session may drop pending cache updates on close while the outer transaction commits the DML on the shared connection.

Do not view these cases as resource optimization tricks; they are reasons to avoid mixing models.

## 5. Local Cache Is Not Synchronized Between Two Sessions

Suppose a mapper has a read statement bypassing second-level cache:

```xml
<select id="findWithoutSecondLevelCache"
        resultType="com.example.domain.Product"
        useCache="false">
    SELECT id, name, price FROM product WHERE id = #{id}
</select>
```

With `SESSION`-scoped local caching, the following scenario can return stale data:

```text
Spring-managed Session A:
  SELECT product 10 -> holds name = old in local cache A

Manually opened Session B, same connection:
  UPDATE product 10 SET name = new
  Local cache B is cleared; cache A is not cleared

Session A:
  SELECT same statement/params -> may receive name = old from cache A
```

DML going through executor B only clears local cache B. MyBatis has no mechanism to detect that session A also holds cached results from the same connection or row.

This is a form of stale data that can occur inside a single database transaction without external processes or distributed caches.

Calling `clearCache()` on raw session B does not clear cache A. Scattering clear calls everywhere also does not solve batching, second-level caching, and completion ownership issues. The preferred fix is to route both reads and writes through the same Spring-managed session path.

## 6. One Session's BATCH Queue Does Not Belong to the Other

Suppose the mapper bean uses a BATCH executor inside a Spring transaction:

```text
Session A (BATCH):
  INSERT product 10 -> queued only, executeBatch not yet called

Manually opened Session B:
  SELECT product 10 -> sends SQL to connection
```

A SELECT in a BATCH executor usually flushes pending work in that executor. However, a SELECT executed by executor B does not flush executor A's queue.

As a result, B may not see record 10 even though A and B share a connection. Until A's DML executes, no change exists in the database for B to read.

Similarly:

- `raw.flushStatements()` flushes only the raw session's executor.
- Flushing the raw session does not control pending batches inside the mapper bean's session.
- Closing the raw session can discard its own unexecuted batch along the close/rollback path.
- Committing the outer transaction does not automatically turn every improperly completed raw session into one with full synchronization.

Combining a Spring-managed BATCH session with a manually opened SIMPLE session is not a safe way to bypass executor-switching limits in the same transaction. Bypassing MyBatis-Spring's check merely removes protection without creating consistency between the two executors.

## 7. Second-Level Cache Has Per-Session Lifecycle

Even if two sessions reference the same cache namespace, each executor can manage its pending cache entries via the transactional cache mechanism.

A `raw.commit()` call may publish cache changes per the raw session's lifecycle before the outer JDBC transaction actually completes. If the outer transaction later rolls back, cache and database can fall out of sync in ways the author did not expect.

The reverse risk also exists: closing the raw session may drop pending cache changes while the shared connection is committed by the outer transaction. Previously cached reads may fail to invalidate as expected.

Do not assume sharing a cache namespace gives two sessions a shared transactional cache unit. Keep SQL execution sessions and cache completion on the same integrated path.

Disabling second-level caching removes one source of complexity, yet it does not fix commit/rollback authority, local caching, or batching. It does not turn a mixed-session model into a consistent design.

## 8. Case B: The Manually Opened Session Truly Uses a Separate Transaction

If the raw session uses an independent connection—for instance through a separate factory/data source not participating in the current Spring transaction—the issue shifts to atomicity.

```text
Spring Transaction A:
  INSERT product

Independent Transaction B:
  INSERT audit
  COMMIT B

Transaction A:
  error occurs
  ROLLBACK A
```

B's audit record can remain persisted even though A's product rolled back. If business rules require both records to exist together or disappear together, the design fails the requirement.

Not every manually opened factory behaves this way. A factory using plain JDBC transactions and a pool unaware of Spring transactions usually acquires a separate connection; however, proxy data sources or other configurations can alter connection acquisition. Verify the actual resources.

If an independent commit is genuinely intentional, express it with an explicit Spring transaction mechanism so maintainers immediately see the consequences. Do not hide a commit boundary inside a repository that manually opens sessions.

## 9. Independent Connections Can Lock-Wait Against the Outer Transaction

A subtle problem:

1. Transaction A updates a row and holds a lock.
2. A synchronously calls code that opens transaction B on another connection.
3. B attempts to update the same row and waits for A to finish.
4. A waits for B to return before A can finish.

The application may stall until lock timeout or hit a workflow-level deadlock. Do not simply raise timeouts or connection pool sizes while ignoring this wait dependency.

`REQUIRES_NEW` can encounter the same lock contention if the outer transaction holds resources needed by the inner transaction. It is a tool for explicit boundaries, not a way to make database constraints disappear.

## 10. Exception Translation and Resource Management Become Inconsistent

Mappers invoked through `SqlSessionTemplate` benefit from exception translation into Spring's hierarchy when applicable. A raw session does not automatically get that same coordination layer merely from sharing the factory.

The service layer may receive two different exception hierarchies from two data-access paths. If code catches one style and misses the other, rollback behavior and business responses become inconsistent.

Raw sessions must also be closed properly. If retained across requests or tasks, they can hold local caches, statements, and resource references longer than expected. If a session escapes its scope uncompleted, do not assume Spring will close it just because an outer method carries an annotation.

A manually opened `SqlSession` lacks the thread-safety guarantees of the template. Do not pass it to `parallelStream`, `CompletableFuture`, or share it across requests.

## 11. Quick Fixes That Fail to Solve the Root Cause

| Attempted Fix | Why It Is Insufficient |
|---|---|
| Calling `raw.commit()` after every DML | May not physically commit if connection belongs to Spring; if independent, breaks atomicity |
| Calling `raw.rollback()` to undo only raw session | Does not create SQL-scoped rollback on a shared connection |
| Adding `clearCache()` | Affects only the target session's local cache; does not unify batching or transactions |
| Disabling second-level cache | Does not fix session lifecycle, local cache, or connection ownership |
| Changing transaction factory to allow manual commit | May detach mappers from Spring mechanisms and create two unintended transactions |
| Switching to auto-commit | Can finalize data early, breaking the desired rollback unit |
| Using a raw session to bypass SIMPLE/BATCH restriction | Bypasses safeguard while leaving two unsynchronized executors |
| Manually closing mapper/template session | Interferes with Spring-owned resources; template forbids manual commit/rollback/close |

When a temptation arises to open a raw session inside a Spring service, identify the actual need: missing mapper operation, batching, independent transaction, or JDBC coordination? Each need has a cleaner integrated path.

## 12. Alternatives

### 12.1. Move the Operation to a Spring-Managed Mapper

If the goal is simply running another statement, add a mapper method and inject the appropriate mapper. This is usually the simplest way to stay within the same session and transaction.

```java
@Transactional(transactionManager = "appTransactionManager")
public void rename(long id, String name) {
    products.rename(id, name);
    audits.insert(id, "RENAMED");
}
```

Mapper scanning must bind both mappers to the right template/factory. Having the same annotation on the service will not fix incorrect wiring.

### 12.2. Use a Dedicated BATCH Template for the Entire Use Case

If batching is needed, configure the import mappers via a BATCH template and use it consistently inside the import transaction. Do not mix in a manually opened SIMPLE session for remaining steps without designing flush points and read paths.

If the use case needs a query inside that same BATCH transaction, the query mapper can also use the same BATCH executor, understanding that queries may flush pending work.

### 12.3. Create an Explicit Separate Spring Transaction When Business Requires It

A separate bean can express an independent transaction:

```java
@org.springframework.stereotype.Service
public class IndependentAuditService {
    private final AuditMapper audits;

    public IndependentAuditService(AuditMapper audits) {
        this.audits = audits;
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "appTransactionManager",
        propagation = org.springframework.transaction.annotation
            .Propagation.REQUIRES_NEW
    )
    public void write(long productId, String action) {
        audits.insert(productId, action);
    }
}
```

Calls must go through the bean proxy, not self-invocation. Committing an audit independently makes sense only if business rules accept the audit existing when the outer transaction fails; locks, foreign keys, and connection demand must also be considered.

Do not pick `REQUIRES_NEW` by default for every audit. For example, an audit referencing an uncommitted product from the outer transaction may fail to insert or block waiting. Boundaries must follow data requirements.

### 12.4. Use TransactionTemplate or JdbcTemplate for Their Intended Purpose

`TransactionTemplate` expresses programmatic transactions while still using Spring's transaction manager. `JdbcTemplate` runs JDBC operations coordinated with the same transactional data source without holding a raw session.

These tools do not replace atomicity design, but they keep resource management under one unified mechanism.

## 13. Process for Reviewing Code That Mixes Sessions

When refactoring an existing service:

1. Locate all occurrences of `openSession()`, `commit()`, `rollback()`, `close()`, and direct connection acquisition along the call path.
2. Record each factory, transaction factory, data source, template, and transaction manager involved.
3. Determine which connection each session uses during an active transaction; do not merely compare URLs.
4. Check which session holds local cache entries and which has unflushed batch operations.
5. Document the expected outcome if an error occurs after each operation.
6. Consolidate operations belonging to the same unit of work onto the Spring-managed mapper/template path.
7. Retain independent transactions only where business logic requires them and express them explicitly via Spring configuration.

MyBatis-Spring logs and data source connection inspection can help. Pool connection proxies can make object representations misleading; use proper resource inspection tools instead of just comparing `toString()` strings.

## 14. Testing Boundaries Before Concluding the Fix Is Complete

Essential tests include:

| Scenario | What to Verify |
|---|---|
| Write via mapper bean then fail at next step | All data requiring atomicity rolls back |
| Read A, write B, read A again | No stale data from an unexpected session's local cache |
| BATCH write then read in the same use case | Flush/read ordering meets business expectations |
| Checked exception failure | Rollback rules are declared properly |
| Deliberately chosen independent transaction | Data persists or rolls back within the committed scope |
| Other writers and second-level cache | Invalidation does not depend on a raw session closed with the wrong lifecycle |

If reproducing an old bug, test both setups separately: raw session sharing the Spring connection and raw session truly independent. Rollback outcomes can differ completely even when the `openSession()` code looks identical.

Read data back from a fresh transaction/connection after the outer call completes. A self-rolling-back `@Transactional` test can mask real commits or force all operations into the test transaction; control this actively.

The greatest drawback of mixing session styles is losing a unified ownership model: a session may be separate while its connection is shared, or its connection may be separate while business logic assumes a shared rollback. Keeping data operations on Spring-managed mapper/template paths and expressing transaction boundaries with Spring mechanisms eliminates most of that ambiguity.
