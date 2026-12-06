# Thread-Safety Scope of Factories, Sessions, and Mappers

In MyBatis, a `SqlSessionFactory` is typically created once for a configuration and shared, whereas a directly used `SqlSession` must be scoped to a unit of work and must not be shared arbitrarily across threads. A Mapper obtained from a direct session also follows that session's boundaries.

When integrated with Spring, a container-provided Mapper usually operates through `SqlSessionTemplate`, a component designed to be shared and to coordinate sessions appropriately according to the transaction context. Therefore, two variables of the same `ProductMapper` type can have different thread-safety scopes depending on how they were created.

## 1. Scope table to remember

| Component | Can it be shared across threads? | Appropriate scope |
|---|---|---|
| Standard, fully configured `SqlSessionFactory` | Yes, for creating sessions and using per contract | Application infrastructure or data source configuration lifecycle |
| Direct `SqlSession`, typically `DefaultSqlSession` | No | A clearly coordinated unit of work |
| Mapper from `session.getMapper(...)` of a direct session | Not independent of the session | Same scope as the session that created it |
| MyBatis-Spring `SqlSessionTemplate` | Yes, by its usage design | Shared bean in a Spring application |
| Mapper proxy registered by Spring via MyBatis-Spring infrastructure | Can be injected and shared per the integration mechanism | Mapper bean, using sessions coordinated by the template |
| Returned entities, DTOs, or lists | No automatic guarantee | Per the application's mutability and sharing contract |

The last point is crucial: the fact that the Mapper infrastructure is safe to call does not mean every data object received from it is safe when mutated concurrently by multiple threads.

## 2. Why is SqlSessionFactory typically shared?

The factory holds the MyBatis configuration and provides a way to create independent sessions. Having each thread call `openSession()` does not mean the threads will all receive a single shared direct session.

```text
Shared SqlSessionFactory
    +-- Thread A opens SqlSession A --> Executor A / local cache A
    +-- Thread B opens SqlSession B --> Executor B / local cache B
    +-- Thread C opens SqlSession C --> Executor C / local cache C
```

One factory is usually tied to one configuration along with its corresponding data source or environment. Recreating the factory per request is both costly and complicates configuration, registries, and caches.

However, "sharing the factory" does not mean freely modifying its internal configuration while queries are running. Complete the registration of Mappers, aliases, handlers, and plugins during initialization, and then use a stable configuration.

A plugin, `TypeHandler`, or custom component that stores unsafe mutable state can also cause errors even when the factory is used in the right scope. Shared extension components should not keep per-invocation data in fields.

## 3. SqlSession is working state, not a stateless utility

A direct session involves multiple pieces of state:

- The active Executor and statements that may be retained.
- The connection and transaction state.
- The local cache along with previously read results.
- Pending batch statements awaiting flush if using a BATCH Executor.
- Open cursors and reading resources.

Two threads using the same session can affect all of those states simultaneously. One thread updates and clears the cache while another reads; one thread commits or closes the session while another is still using it.

Even if small tests do not throw errors, this sharing pattern violates the session's usage contract. You should not wait until an exception appears to treat it as a problem.

```java
// Do not place a direct SqlSession as an application-wide shared resource.
private static SqlSession sharedSession;
```

Similarly, injecting a direct session into a hand-written singleton does not make it safe. You need to verify whether the actual backing object is a session-managing template or a long-lived `DefaultSqlSession`.

## 4. A Mapper from a direct session remains tied to that session

Example:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    ProductRow product = mapper.findById(10L);
}
```

`mapper` is a proxy that executes operations through the session that created it. A Mapper does not automatically open an independent new session per call simply because it is an interface.

Therefore, do not store this Mapper in a singleton variable for subsequent requests, do not pass it to multiple concurrent tasks, and do not continue calling it after the session has closed.

```text
Direct Mapper
    --> same SqlSession that issued the Mapper
            --> same transaction / Executor / local cache
```

Putting the proxy into a `ConcurrentHashMap` or a thread-safe collection also does not fix the scope of the underlying session. The collection can protect storing and retrieving elements, but it does not change the usage contract of the stored object.

## 5. Example of improper Mapper sharing

The following snippet uses the same Mapper from one session for two tasks:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper sharedMapper = session.getMapper(ProductMapper.class);

    Future<ProductRow> first = pool.submit(
            () -> sharedMapper.findById(10L));
    Future<ProductRow> second = pool.submit(
            () -> sharedMapper.findById(20L));

    first.get();
    second.get();
}
```

Even though the code waits for both tasks before closing the session, they can still access the session concurrently. Waiting for completion only avoids a lifecycle issue; it does not make the session thread-safe.

If you omit the wait step as well, there is the added risk of closing the session while tasks have not finished running.

Wrapping a few calls in `synchronized` also easily leaves transaction sharing and lifecycle difficult to manage. The standard design should provision sessions per unit of work rather than sharing one session and building complex coordination around it.

## 6. Using MyBatis directly: each task manages its own session

Suppose the Mapper returns a flat model:

```java
public interface ProductMapper {
    ProductRow findById(@Param("id") long id);
}
```

```xml
<select id="findById" resultType="example.ProductRow">
    SELECT id, name
    FROM product
    WHERE id = #{id}
</select>
```

The XML namespace must match the interface's fully qualified name; `ProductRow` has matching properties and accessors. A read helper with clear resource scope:

```java
public static ProductRow loadProduct(SqlSessionFactory factory, long id) {
    try (SqlSession session = factory.openSession()) {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        return mapper.findById(id);
    }
}
```

Each task calling this method gets its own session:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
try {
    List<Future<ProductRow>> futures = new ArrayList<>();

    for (Long id : productIds) {
        futures.add(pool.submit(() -> loadProduct(sqlSessionFactory, id)));
    }

    for (Future<ProductRow> future : futures) {
        ProductRow row = future.get();
        process(row);
    }
} finally {
    pool.shutdown();
}
```

The executor/future types belong to `java.util.concurrent`. The example focuses on session scoping for read tasks; complete application code also needs error handling, interruption policies, and bounds on queued workload.

Returned results should remain usable after the session closes. If a model relies on lazy loading or a resource requiring an open session, returning it across this boundary by default is inappropriate.

For write tasks using MyBatis directly, each unit of work must also manage commit/rollback of its own session. These separate transactions do not automatically combine into a single transaction for the entire group of tasks.

## 7. How MyBatis-Spring uses SqlSessionTemplate

In a Spring application, a Mapper registered via `@MapperScan` or an equivalent mechanism typically executes through `SqlSessionTemplate`.

The template can be a shared singleton bean. When an appropriate Spring transaction is active, it retrieves the session bound to that transaction and corresponding resource; when there is no enclosing transaction, it still manages the session for the call according to the template's mechanism.

```text
Shared Spring Mapper
    --> shared SqlSessionTemplate
            +-- Thread A / Transaction A --> session A
            +-- Thread B / Transaction B --> session B
```

Not all threads share one direct session merely because they inject the same Mapper bean. This is the main difference compared to holding onto a Mapper created from `session.getMapper(...)`.

A service can use standard constructor injection:

```java
@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional(readOnly = true)
    public ProductRow find(long id) {
        return productMapper.findById(id);
    }
}
```

The example assumes the Mapper is properly registered by Spring, and the factory and transaction manager use the appropriate data source. The service does not keep per-request data in shared mutable fields.

Do not manually call `commit`, `rollback`, or `close` on `SqlSessionTemplate`. It is shared, while the actual session lifecycle remains managed by the integration infrastructure.

## 8. Spring transactions do not automatically follow tasks to other threads

In the standard synchronous JDBC transaction model, transaction resources are bound to the executing thread. A `@Transactional` method submitting tasks to an executor does not automatically propagate the current transaction to those threads.

```java
@Transactional
public void runWork() {
    mapper.updateSomething();
    pool.submit(() -> mapper.updateSomethingElse());
}
```

Using the same Spring Mapper does not guarantee that the two write commands participate in the same transaction. The submitted task may run at a different time, on a different session, and with a different completion boundary.

If each task needs its own transaction, have the task call a `@Transactional` method on another Spring bean through its proxy:

```java
pool.submit(() -> workerService.processOne(workId));
```

```java
@Transactional(transactionManager = "appTransactionManager")
public void processOne(long workId) {
    // Mappers in this unit of work participate in the task's transaction.
}
```

This creates per-task scoping when configured and invoked properly. It does not provide an "all tasks roll back together" guarantee if another task fails.

Do not pass a `SqlSession`, `Connection`, or direct-session-bound Mapper across threads to try to keep the same transaction. You must redesign the unit of work or data coordination strategy.

## 9. Mapper thread safety does not replace database concurrency control

Two threads with separate sessions can still read and update the same record. MyBatis does not automatically prevent all lost update bugs or check entity versions on its own.

For example, a stock decrement operation needs an appropriate SQL condition:

```sql
UPDATE stock
SET available = available - :quantity
WHERE id = :id
  AND available >= :quantity;
```

In the Mapper, bind parameters with `#{...}` and check the affected row count according to the execution mechanism in use. Depending on business requirements, you may also need optimistic locking, pessimistic locking, or database constraints.

These are two independent questions:

- Are threads using Java/MyBatis objects within their proper scope?
- Do concurrent transactions properly protect data invariants?

Solving the first does not automatically solve the second. Conversely, a well-locked SQL statement does not make sharing a `DefaultSqlSession` across threads a valid practice.

## 10. Returned results and custom state still need their own contract

With local cache, the same session can return the same object reference for repeated queries. If the application passes that reference to another thread and mutates it concurrently, the risk lies in the shared data object.

A regular `List` is also not automatically safe when one thread iterates while another adds or removes elements. MyBatis infrastructure does not deep-copy every result to make all processing threads independent.

Design options include keeping data scoped to the task, using appropriate immutable models, or creating copies as needed. Copying the outer list shell does not automatically copy mutable elements inside.

In a read-only second-level cache, multiple readers may even receive the same reference depending on configuration. You must maintain the contract of not mutating shared data; do not rely on each thread having its own session to conclude that all objects are independent.

## 11. Cursors and read resources should not be passed arbitrarily between threads

An iterating cursor is bound to a session, statement, ResultSet, and connection. Do not return a cursor from a task whose session has already closed and expect another thread to continue reading safely.

If read data needs parallel processing, you can read a batch of flat models within the valid scope, close the reading resource, and then distribute the loaded values. Queues and task counts must be bounded so parallel processing does not turn into accumulating the entire dataset in memory.

With a Spring transaction, do not assume switching to another thread preserves routing data source context or other thread-local information. Those contexts require their own propagation and cleanup mechanism if the architecture relies on them.

## 12. Bound parallelism according to actual resources

Being able to open a separate session per task does not mean you should spawn an unbounded number of tasks. Sessions draw connections from the same pool and place load on the same database.

If the number of tasks far exceeds the capacity of the pool or database, the result can be longer connection waits, increased timeouts, and higher lock contention.

Choose the degree of parallelism based on workload type, pool size, connection hold duration, and database load. Do not create a separate factory or separate pool per task just to bypass current limits.

For batches or tasks with long transactions, watch the volume of data and statements held in each session. Multiple independent sessions can still create collective memory pressure if each session retains too much state.

## 13. How to verify the design

| Scenario | What to verify |
|---|---|
| Multiple tasks using MyBatis directly | Each task has its own session open/close scope |
| Multiple requests injecting the same Spring Mapper | Mapper goes through the template and sessions are coordinated per context |
| One task fails | Its resources are closed and the transaction follows the configured policy |
| Tasks run on an executor | Transaction boundaries are created where intended, without assuming propagation from the calling thread |
| Two tasks write to the same record | Data invariants are protected by appropriate SQL/transactions |
| Results are shared across multiple threads | Mutability and modification rights are controlled |
| Load exceeds available connections | Queues, wait times, and concurrency limits remain within design bounds |

Do not write a session-sharing test that passes a few times and conclude that sessions are thread-safe. The design must adhere to the API contract; load and integration tests help verify coordination and business outcomes, not change that contract.

## 14. Rules to apply

Share a stably configured factory, provision direct sessions per unit of work, and keep Mappers obtained from a session within that same scope. In Spring, inject Mappers managed by MyBatis-Spring and let the template select the session according to the transaction.

When moving to parallel processing, separately define the session scope, transaction scope, and mutation rights for returned data. These three scopes must align clearly so the application both uses MyBatis properly and preserves concurrent data correctness.
