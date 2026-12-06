# Limits on Sharing Standalone SqlSessions Across Threads

A `SqlSession` opened directly from `SqlSessionFactory` is a stateful object and is not safe to share across multiple threads. For tasks running concurrently, the practical rule is that each task owns its own session, performs its unit of work, and closes the session within that same scope.

A configured `SqlSessionFactory` can be shared to create sessions. A Mapper obtained from a raw session remains tied to that session, so passing the mapper to another thread does not eliminate the session-sharing problem.

## 1. Objects with different scopes

| Object | Typical usage scope | Sharing across concurrent tasks |
| --- | --- | --- |
| Initialized `SqlSessionFactory` | Application lifecycle | Can be reused to open sessions |
| Raw `SqlSession` from `openSession` | One unit of work | Do not share |
| Mapper from `rawSession.getMapper(...)` | Same scope as the raw session | Do not use to indirectly share a raw session |
| JDBC `Connection` beneath a raw session | Per transaction/session | Do not let independent tasks operate on it together |
| `SqlSessionTemplate` in MyBatis–Spring | Integration component managing sessions by context | Has a different sharing contract from a raw session |

"Shared factory" means multiple tasks can call the factory to obtain their own sessions, not that the factory hands out a single session for every task to reuse.

Finish building the configuration, registering mappers, and creating the factory before sharing it across worker threads. Do not mix concurrent queries with arbitrary modifications to the MyBatis configuration while the application is running.

## 2. Why is a raw SqlSession stateful?

A session coordinates several interconnected components:

```text
SqlSession
    -> Executor and active statements
    -> Local cache
    -> Transaction state / uncommitted changes
    -> JDBC Connection
    -> Data-reading resources, if any
```

Two tasks do not merely contend over a Java method. They can also collide on the same connection and the same transaction boundary.

Example:

```text
Task A: updates product A
Task B: updates product B
Task A: commits
Task B: encounters an error and rolls back
```

If both use the same session, A's commit may already have confirmed B's write on the same transaction. B's rollback afterward cannot be understood as canceling only B's work.

Even when read-only, a session still holds a local cache, executor, and JDBC resources. Do not infer that "not calling update" makes a raw session thread-safe.

## 3. Anti-pattern: storing a session in a shared service field

```java
public final class ProductService {
    private final org.apache.ibatis.session.SqlSession session;

    public ProductService(org.apache.ibatis.session.SqlSessionFactory factory) {
        this.session = factory.openSession();
    }

    public long count(long categoryId) {
        return session.getMapper(ProductMapper.class)
                .countByCategoryId(categoryId);
    }
}
```

If `ProductService` is an object shared across multiple requests, requests can run on the same session. Besides concurrency issues, the session lives too long, holding caches and resources outside proper scope.

The field to retain here is usually the factory, while the session is opened inside the specific method or unit of work:

```java
public final class ProductService {
    private final org.apache.ibatis.session.SqlSessionFactory factory;

    public ProductService(org.apache.ibatis.session.SqlSessionFactory factory) {
        this.factory = factory;
    }

    public long count(long categoryId) {
        try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
            return session.getMapper(ProductMapper.class)
                    .countByCategoryId(categoryId);
        }
    }
}
```

This single-read example closes the session after each call. For an operation with multiple mapper calls needing a shared transaction, open one session for the whole unit of work on the same thread instead of mechanically opening a new session for every single statement.

## 4. A Mapper proxy is not detached from the session that created it

The following pattern still shares a raw session even though only the mapper is passed:

```java
ProductMapper mapper = sharedSession.getMapper(ProductMapper.class);
executor.submit(() -> mapper.countByCategoryId(10L));
executor.submit(() -> mapper.countByCategoryId(20L));
```

The mapper proxy delegates calls to the session from which it was created. You cannot treat the mapper as a pure stateless API and ignore the underlying session object.

The right approach for independent tasks is obtaining the mapper inside the task's own session scope:

```java
executor.submit(() -> {
    try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        return mapper.countByCategoryId(10L);
    }
});
```

Do not store this mapper for use after the session closes. The same applies to cursors or objects that still depend on loading data while the session is open.

## 5. Complete example: each read task uses its own session

Mapper:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {

    @Select("SELECT COUNT(*) FROM product WHERE category_id = #{categoryId}")
    long countByCategoryId(@Param("categoryId") long categoryId);
}
```

Concurrent reader:

```java
package example.service;

import example.persistence.ProductMapper;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ConcurrentProductReader {
    private final SqlSessionFactory factory;
    private final ExecutorService executor;

    public ConcurrentProductReader(
            SqlSessionFactory factory,
            ExecutorService executor) {
        this.factory = Objects.requireNonNull(factory);
        this.executor = Objects.requireNonNull(executor);
    }

    public List<Long> countByCategories(List<Long> categoryIds)
            throws InterruptedException, ExecutionException {
        List<Future<Long>> futures = new ArrayList<>();

        for (Long categoryId : categoryIds) {
            long requiredCategoryId = Objects.requireNonNull(
                    categoryId, "categoryId is required");

            futures.add(executor.submit(() -> {
                try (SqlSession session = factory.openSession()) {
                    ProductMapper mapper = session.getMapper(ProductMapper.class);
                    return mapper.countByCategoryId(requiredCategoryId);
                }
            }));
        }

        List<Long> counts = new ArrayList<>();
        for (Future<Long> future : futures) {
            counts.add(future.get());
        }
        return counts;
    }
}
```

In the example:

- The factory and executor are injected so the application manages their lifecycles.
- Each lambda opens its own session and closes it with `try-with-resources`.
- The mapper is not leaked outside the lambda.
- Futures are read in input order, so the list of counts corresponds to the order of categories, even though completion order may differ.

This class does not shut down the executor because it does not own the passed-in executor's lifecycle. The application should configure thread count, queue, timeout, and shutdown appropriately.

If one future fails, other submitted tasks may still be running; a single `get()` throwing an exception does not automatically cancel them. When designing task cancellation, also do not assume `cancel(true)` will always immediately abort a SQL statement currently executing in the driver. Tasks must still have their own resource-closing scope as in the example.

## 6. Write tasks need separate transactions if they are independent

Each worker can use this pattern for an independent write unit of work:

```java
executor.submit(() -> {
    try (org.apache.ibatis.session.SqlSession session = factory.openSession(false)) {
        try {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            // Call write statements for the same unit of work here.

            session.commit();
            return null;
        } catch (RuntimeException exception) {
            session.rollback();
            throw exception;
        }
    }
});
```

This snippet illustrates transaction scope; the mapper needs the application's actual write methods.

If A commits and B rolls back, those are two separate outcomes. This pattern is only valid when business logic allows tasks to complete independently.

It does not provide an "all tasks commit together or roll back together" requirement. Calling `Future.get()` to wait for all tasks to finish only synchronizes waiting; it does not merge database transactions that already exist on different connections.

If multiple updates must be atomic in one database, a straightforward approach is performing them in one transaction, one session, and one thread. You can parallelize non-data-access computation beforehand, then execute the writes within a clear transaction boundary. A batch design may also suit better than splitting across multiple parallel transactions.

## 7. synchronized does not create independent transactions

Wrapping each method call with a lock:

```java
synchronized (sharedSession) {
    mapper.updateSomething();
}
```

may serialize a call segment, but it does not automatically split the local cache, connection, or transaction into separate scopes per request. Unless commit/rollback and all other statements are inside one full locking contract, operations can still interleave unexpectedly.

Even when locking the entire unit of work, keeping one session alive across multiple requests makes managing caches, errors, and resource closing harder. It also eliminates most of the purpose of running concurrently.

Do not use locks as a way to turn a shared raw session into a per-task session architecture. Instead, open a separate session in the right scope.

## 8. ThreadLocal does not automatically solve session lifecycle

`ThreadLocal<SqlSession>` only stores a per-thread reference. It does not automatically open, commit, rollback, or close the session at the right time.

In a thread pool, a worker thread is reused across multiple requests or jobs. Forgetting to clear `ThreadLocal` can cause a later request to encounter a closed session, a stale transaction, or a resource held too long.

Also do not use `InheritableThreadLocal` to pass a session to child threads. Inheriting the same reference is still sharing the same raw session; it does not create a new transaction for the child thread.

If a framework already manages sessions by context, use that mechanism. Do not build a manual ThreadLocal layer just to pass a session across async boundaries.

## 9. Boundary with SqlSessionTemplate in Spring

MyBatis–Spring's `SqlSessionTemplate` is designed to coordinate calls with the appropriate session per transaction context and can be used as a shared component. Mapper beans created by Spring integration do not have the same lifecycle contract as mappers obtained from an application-opened raw session.

Therefore, both statements below need proper scope:

| Object under consideration | Usage |
| --- | --- |
| Mapper from `rawSession.getMapper(...)` | Bound to the raw session; do not share it across concurrent tasks |
| Properly configured MyBatis–Spring managed Mapper | Can be injected into a shared service; the integration component manages sessions per context |

Do not conclude from a Spring mapper working in a singleton service that any raw mapper proxy is safe to share. Nor should you manually call `close()` or commit on a session managed by the integration component.

## 10. The calling thread's transaction does not automatically flow into async

A service with `@Transactional` on the calling thread does not automatically propagate the same transaction to executor tasks:

```text
Request thread has transaction T1
    -> submits worker A
    -> submits worker B
```

A and B do not automatically join T1 merely because they were submitted in that method's body. Spring's standard transaction mechanism binds to the current thread's context; async creates a boundary that must be designed explicitly.

If each worker needs its own transaction, the worker should invoke a service method properly managed by a transaction proxy, or use an explicit transaction mechanism inside the worker. Calls must actually pass through the application's active proxy/configuration.

If a worker uses a Spring mapper without an enclosing business transaction, multiple mapper calls may not be grouped into one transaction as the author wishes. Injecting a mapper does not replace defining transaction boundaries.

A rollback on the request thread does not automatically undo separate transactions already committed by workers.

## 11. Separate sessions do not mean a shared data snapshot

Two independent sessions have separate local caches and transactions. They can read different data states if they start at different times or observe different commits.

Even if all sessions use the same isolation level name, that does not automatically create a shared snapshot for an entire parallel report. If a report requires consistency across multiple queries, design based on actual database guarantees and transaction boundaries rather than merely setting the same isolation parameter for every worker.

Second-level cache, if configured, is a separate mechanism. It is not a reason to share a raw session, and it does not automatically turn independent transactions into a single consistent unit.

## 12. Controlling task count and connection count

Each executing session typically needs a connection during its work window. Increasing thread count far beyond the connection pool's capacity can leave many tasks waiting, increase timeouts, or push load onto the database.

Factors to coordinate:

| Factor | Meaning |
| --- | --- |
| Concurrent worker count | Limits how much work accesses data in parallel |
| Connection pool size | Limits connections the application can use |
| Transaction hold time | Affects how long connections and locks are held |
| Task queue | Affects memory, latency, and load rejection capability |
| Chunking/batching strategy | Can reduce open/close resource overhead for small work items |

There is no requirement for one session per data element if a task processes a reasonable batch. What must be preserved is that one task owns its session and transaction scope; do not let multiple independent tasks operate concurrently on that session.

Keeping a session open while waiting on a slow network API or an unrelated task also increases resource hold time. Limit transaction scope to the work that requires consistency.

## 13. Failure symptoms and what to check

| Symptom | What to check |
| --- | --- |
| Session/connection closed when worker runs | Calling thread closed the session before the task executed |
| One task's commit affects another task | Tasks are sharing the same session/connection/transaction |
| Erratic behavior under load | Raw session or raw-session-bound mapper is being shared |
| Worker reuses stale state | Session lives too long or ThreadLocal was not cleaned up |
| Async transaction does not rollback as expected | Calling thread's transaction does not enclose the worker |
| Prolonged connection waiting | Task count, session hold time, or pool sizing is unsuitable |

Not every connection timeout is caused by session sharing; it may simply be too many independent sessions holding connections. Observe task IDs, session open/close times, and pool state together.

A single error-free test run does not prove a raw session is safe to share. Races may only appear under a different execution order, and transaction errors can silently corrupt data without throwing an exception.

## 14. Testing per-task session scope

An appropriate integration test should verify:

1. Concurrent tasks open separate sessions and use mappers only within that scope.
2. Sessions are closed both when queries succeed and when a worker throws an error.
3. One worker rolling back does not roll back another worker's committed data under the independent contract.
4. The calling thread does not close resources that a worker still needs.
5. Connection counts return to the pool after tasks finish or fail.
6. With Spring, workers actually have or lack transactions as designed.

When testing data consistency, add synchronization points between workers to control read/write order. Do not share a single session in the test for convenience in passing variables; that alters the very transaction model under test.

## 15. Keep resource ownership clear

Share the factory, open a raw session at the unit of work, and close it in the same scope. Obtain mappers from that session and use them within the session-owning task. When using Spring, let `SqlSessionTemplate` and the transaction manager enforce their management contract.

Thread boundaries are also boundaries where transactions, caches, and resources must be re-examined. When tasks are truly independent, separate sessions keep ownership clear; when business logic requires shared atomicity, design a suitable transaction boundary instead of passing a single raw session across multiple threads.