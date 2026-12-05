# Distinguishing Spring Transactions from Driver-Opened Transactions

When a Spring Data Neo4j (SDN) application writes data, transactions can be managed by Spring or opened directly from the Neo4j Java Driver. Both approaches can ensure a group of Cypher statements commits or rolls back together, but they have different lifecycles and participation mechanisms.

With a Spring-managed transaction, the service defines the business boundary using `@Transactional` or `TransactionTemplate`. Repositories, `Neo4jTemplate`, and `Neo4jClient` use the active transaction provided by Spring. With a Driver-opened transaction, code directly creates a `Session`, calls `beginTransaction()`, and manually commits, rolls back, and closes resources. A manually opened Driver transaction does not automatically join a Spring transaction simply because both use the same `Driver` bean.

This lesson helps you choose the right mechanism for synchronous applications, avoid accidentally splitting a single business operation into two independent transactions, and properly manage session/transaction lifecycles.

## 1. What Does a Transaction Protect?

A transaction groups data changes into a single unit. For example, when publishing a movie, an application might:

1. Update the movie status to `PUBLISHED`.
2. Record the publication timestamp.
3. Create a relationship to the approver.
4. Write an audit event node.

If the fourth step fails, business rules may require that the previous three steps also be undone. When all operations run inside the same Neo4j transaction, the database commits only if all work succeeds; if the transaction rolls back, changes from that transaction are not saved.

Transactions do not replace business validation. Before writing, the application must still verify permissions, valid states, and rules such as unique movie codes. A transaction protects the consistency of changes made within its boundary.

## 2. Two Ways to Manage Synchronous Transactions

<table>
  <table-row>
    <table-cell width="50%">
      **Spring-managed transaction**

      - Boundary placed at the service.
      - Uses `@Transactional` or `TransactionTemplate`.
      - Spring opens and completes the transaction.
      - Repositories, templates, and clients join the active transaction.
      - Suitable for most business operations in Spring applications.
    </table-cell>
    <table-cell width="50%">
      **Driver-managed transaction**

      - Code directly opens `Session` and `Transaction`.
      - Uses `session.beginTransaction()`.
      - Code manually commits or rolls back.
      - Code manually closes the transaction and session.
      - Suitable when direct Driver APIs outside repository/template flows are needed.
    </table-cell>
  </table-row>
</table>

These two are distinct transaction management mechanisms. Pick one mechanism to own the business boundary. If a Spring method is running inside a transaction and manually opens an additional Driver transaction, those two transactions are independent and can commit/roll back separately.

## 3. Spring-Managed Transactions with @Transactional

In an imperative application, SDN integrates with Spring's transaction abstraction via `Neo4jTransactionManager`. Spring Boot usually auto-configures the appropriate transaction manager when Neo4j dependencies and settings are present. When configuring the application manually, declare the transaction manager and enable transaction management in Spring configuration.

Place `@Transactional` on the service to cover all operations forming one business workflow:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MoviePublishingService {
    private final MovieRepository movieRepository;
    private final AuditRepository auditRepository;

    public MoviePublishingService(
            MovieRepository movieRepository,
            AuditRepository auditRepository) {
        this.movieRepository = movieRepository;
        this.auditRepository = auditRepository;
    }

    @Transactional
    public void publish(String movieCode, String approverCode) {
        movieRepository.markPublished(movieCode);
        movieRepository.linkApprover(movieCode, approverCode);
        auditRepository.recordPublished(movieCode, approverCode);
    }
}
```

This example assumes the repository methods perform write statements using SDN and share the same Neo4j transaction manager. If all three calls succeed, Spring commits when the method ends. If any call throws an exception triggering a transaction rollback, changes made within that transaction are undone.

SDN operations that join the active transaction:

- `Neo4jRepository` and repository methods invoked in the service.
- `Neo4jTemplate`.
- Imperative `Neo4jClient`.

Therefore, a service can coordinate multiple repositories and templates without manually passing a `Session` or `Transaction` across every method.

### Where Does the Transaction Boundary Sit?

`@Transactional` is processed by Spring AOP/proxies. When another bean calls a proxy-managed method, Spring applies transaction attributes before running the method. An internal call from one method to another on the same object (`this.otherMethod()`) typically bypasses the proxy, so the annotation on the internally called method may not establish a new transaction boundary.

Placing the transaction on a public service method called from outside the bean is easy to understand and verify. Do not scatter annotations across every repository method if the business operation requires a single transaction spanning multiple steps.

### Exception-Based Rollback

By Spring's default, a transaction rolls back when a method throws a `RuntimeException` or `Error`. Checked exceptions do not automatically trigger rollback under default rules. If the business logic requires rolling back on checked exceptions as well, declare it explicitly:

```java
@Transactional(rollbackFor = Exception.class)
public void publish(String movieCode, String approverCode)
        throws Exception {
    movieRepository.markPublished(movieCode);
    auditRepository.recordPublished(movieCode, approverCode);
    validateExternalApproval(movieCode);
}
```

Choose rollback rules according to actual exception types. If code catches an exception and does not rethrow it, Spring may treat the method as having finished normally and commit; if a rollback is desired after catching an error, mark the transaction as rollback-only using the appropriate Spring mechanism.

## 4. Using TransactionTemplate for Programmatic Control

Annotations are not always required. `TransactionTemplate` lets you run a block of work inside a Spring-managed transaction:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class MovieImportService {
    private final TransactionTemplate transactionTemplate;
    private final MovieRepository movieRepository;
    private final AuditRepository auditRepository;

    public MovieImportService(
            TransactionTemplate transactionTemplate,
            MovieRepository movieRepository,
            AuditRepository auditRepository) {
        this.transactionTemplate = transactionTemplate;
        this.movieRepository = movieRepository;
        this.auditRepository = auditRepository;
    }

    public void importOne(MovieInput input) {
        transactionTemplate.executeWithoutResult(status -> {
            movieRepository.upsert(input);
            auditRepository.recordImported(input.code());
        });
    }
}
```

`TransactionTemplate` still uses Spring's transaction manager. Repository methods inside the callback join the same transaction. This is Spring programmatic transaction management, not opening a transaction directly with the Driver.

Choose `TransactionTemplate` when transaction boundaries must be decided within code flow—for example, opening a transaction per item in an import or catching errors and handling outcomes directly around the callback. For stable boundaries around service methods, `@Transactional` is usually easier to read.

## 5. Manually Driver-Managed Transactions

The Neo4j Java Driver lets code work directly with `Driver`, `Session`, and `Transaction`. When using an explicit transaction, the application is responsible for beginning, committing/rolling back, and closing resources.

Example creating a movie and writing an audit event using a Driver transaction:

```java
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Transaction;

public class DriverMovieWriter {
    private final Driver driver;

    public DriverMovieWriter(Driver driver) {
        this.driver = driver;
    }

    public void createMovie(String code, String title) {
        try (Session session = driver.session()) {
            try (Transaction tx = session.beginTransaction()) {
                tx.run(
                    "CREATE (:Movie {code: $code, title: $title})",
                    Map.of("code", code, "title", title)
                ).consume();

                tx.run(
                    "CREATE (:AuditEvent {type: $type, movieCode: $code})",
                    Map.of("type", "MOVIE_CREATED", "code", code)
                ).consume();

                tx.commit();
            }
        }
    }
}
```

If both statements succeed, `tx.commit()` confirms the changes. If execution exits the `try` block before committing, closing an uncommitted explicit transaction rolls it back; the session is also closed by try-with-resources.

When explicit error handling is needed, you can call `rollback()` in a `catch` block and then rethrow the exception. Always ensure both the transaction and session are closed even when a query or commit fails.

### Session and Transaction Lifecycle

```text
Driver (long-lived, managed by the application)
  └── Session (short-lived, not shared across threads)
        └── Transaction (one unit of work)
              ├── tx.run(...)
              ├── tx.run(...)
              └── commit() or rollback()
        └── close Session
```

`Driver` is thread-safe, typically managed as a singleton bean and closed when the application stops. `Session` and `Transaction` are not thread-safe; create them for a single unit of work and do not share them across multiple threads concurrently. Use try-with-resources to avoid resource leaks.

If the application uses multiple databases, you can specify the database when creating a session:

```java
import org.neo4j.driver.SessionConfig;

try (Session session = driver.session(
        SessionConfig.builder().withDatabase("neo4j").build())) {
    // Perform work against the selected database.
}
```

Do not keep a session open for the entire lifetime of the application or store a session in a field shared across requests.

## 6. Driver Transaction Functions Differ from Explicit Transactions

The Driver also provides transaction functions such as `executeRead` and `executeWrite`. These are still Driver-managed transactions, but the Driver controls the transaction lifecycle and can retry the transaction function on appropriate transient errors.

```java
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;

public class DriverMovieReader {
    private final Driver driver;

    public DriverMovieReader(Driver driver) {
        this.driver = driver;
    }

    public String findTitle(String code) {
        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run(
                    "MATCH (m:Movie {code: $code}) RETURN m.title AS title",
                    Map.of("code", code)
                ).single().get("title").asString()
            );
        }
    }
}
```

For write transaction functions, use `session.executeWrite(tx -> { ... })`. The Driver manages commit/rollback and may re-run the callback on retries. Because the callback can be executed multiple times, do not place side effects outside Neo4j inside the callback, such as sending emails or writing files. Those side effects could repeat if the Driver retries the transaction function.

Explicit transactions via `beginTransaction()` are useful when code needs to control the exact commit point manually. Transaction functions are useful when you want the Driver to manage the lifecycle and retries according to Driver mechanics.

## 7. Key Difference: Driver Transactions Do Not Automatically Join Spring Transactions

This is a design mistake that easily produces inconsistent data.

Suppose a service has `@Transactional`, calls a repository to update a movie, and then opens a new Driver session to write an audit record:

```java
@Transactional
public void publish(String code) {
    movieRepository.markPublished(code); // Spring Transaction

    try (Session session = driver.session();
         Transaction tx = session.beginTransaction()) {
        tx.run(
            "CREATE (:AuditEvent {movieCode: $code})",
            Map.of("code", code)
        ).consume();
        tx.commit(); // Separate Driver Transaction
    }

    throw new IllegalStateException("Simulated failure");
}
```

When the exception occurs:

- The Spring transaction can roll back the movie update.
- The Driver transaction already committed the audit earlier, so the audit still exists.

Even when both operations use the same `Driver` bean, they do not automatically become the same transaction. The Spring transaction manager manages the transaction resources it opened and bound to the current transaction context; a session created independently with `driver.session()` does not automatically join that context.

<table>
  <table-row>
    <table-cell width="50%">
      **Single-transaction flow**

      `@Transactional`

      - Repository update
      - Neo4jTemplate write
      - Neo4jClient write

      Spring commits/rolls back the entire group.
    </table-cell>
    <table-cell width="50%">
      **Two independent transactions**

      `@Transactional`

      - Repository update

      `driver.session()` + `beginTransaction()`

      Driver commits/rolls back separately.
    </table-cell>
  </table-row>
</table>

If operations must be atomic together, use `Neo4jRepository`, `Neo4jTemplate`, or `Neo4jClient` inside the Spring transaction. Do not open a new explicit Driver transaction inside a service just to run one more Cypher statement.

## 8. When Should the Driver Be Used Directly in a Spring Application?

Situations may arise requiring low-level Driver features that repository or template abstractions do not expose. First, check whether `Neo4jClient` meets your needs. `Neo4jClient` lets you write custom Cypher while still integrating with the active Spring transaction.

Only use the raw Driver when specialized APIs are genuinely required, such as session management operations, bookmarks, or Driver features not exposed by `Neo4jClient`. If the raw Driver is used independently, let the Driver transaction own that entire group of work and manage the session/transaction explicitly.

If a service needs to coordinate SDN operations with a specialized query, prefer running that query through `Neo4jClient` or `Neo4jTemplate` so all operations join the Spring transaction.

Do not take `Driver` and create a new session in every repository method as a replacement for SDN. That approach bypasses the transaction manager, mapping, and built-in abstractions, making data consistency hard to control.

## 9. Propagation and Nested Transactions in Spring

Spring provides propagation to decide how a method interacts with an active transaction:

| Propagation | General Behavior | Use Case |
|---|---|---|
| `REQUIRED` (default) | Joins the active transaction; creates a new one if none exists | Most business services |
| `REQUIRES_NEW` | Suspends the active transaction and opens a new one | An operation that must commit independently per explicit requirement |
| `SUPPORTS` | Joins a transaction if one exists; otherwise runs without a transaction | Operations that can run with or without a transaction |
| `MANDATORY` | Requires an active transaction | Methods only valid when called inside a transaction |
| `NOT_SUPPORTED` | Suspends the active transaction and runs without a transaction | Work that should not keep a transaction open |

Example:

```java
import org.springframework.transaction.annotation.Propagation;

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void recordIndependentAudit(String code) {
    auditRepository.recordPublished(code);
}
```

`REQUIRES_NEW` is still a Spring-managed transaction. It is not equivalent to manually opening `driver.session().beginTransaction()`. Use non-default propagation only when the business logic genuinely requires those semantics, because the independent transaction can commit even if the outer transaction rolls back.

Note that physical nested transaction capability depends on the transaction manager and database. Do not assume `NESTED` creates a savepoint in Neo4j; check `Neo4jTransactionManager` support in your version.

## 10. Threads, Async, and Transaction Boundaries

Imperative Spring transactions are typically bound to the current thread. Therefore, when code spawns a new thread, submits a task to an executor, or uses `@Async`, the caller thread's transaction is not automatically propagated to the new thread.

Example where operations in the new thread should not be expected to join the outer method's transaction:

```java
@Transactional
public void publish(String code) {
    movieRepository.markPublished(code);

    executor.execute(() ->
        auditRepository.recordPublished(code)
    );
}
```

The executor task runs outside the caller thread's transaction context. If atomicity is needed, execute the operations on the same thread/transaction before returning. If the async task is an independent business operation, place a separate transaction on the bean called inside the worker thread and design retries/idempotency for it.

Do not pass a Driver `Session` or `Transaction` to another thread. They are not thread-safe. Create a new session and transaction inside the thread executing the work.

## 11. Transactions and Batch Processing

When importing hundreds of thousands of nodes, opening a single transaction for the entire job can hold the transaction and resources open for too long. Data is usually split into batches, each with its own transaction:

```java
public void importMovies(List<MovieInput> inputs) {
    for (List<MovieInput> batch : partition(inputs, 500)) {
        transactionTemplate.executeWithoutResult(status -> {
            for (MovieInput input : batch) {
                movieRepository.upsert(input);
            }
        });
    }
}
```

The example uses `TransactionTemplate` so each batch is an independent transaction. If the fourth batch fails, the first three batches may already have committed; the job needs checkpointing or a safe rerun mechanism to continue. Choose batch size based on query duration, data volume, and actual resource limits.

`partition(inputs, 500)` in the example is a utility function splitting the list into chunks of at most 500 elements; use an implementation suited to your project or available libraries.

If the entire batch must succeed or fail together per business requirements, keep all items in the same transaction and accept the cost of a long transaction. This is a decision about business semantics, not merely performance optimization.

## 12. Detailed Comparison Table

| Criterion | Spring `@Transactional` / `TransactionTemplate` | Driver `beginTransaction()` |
|---|---|---|
| Who opens the transaction? | Spring transaction manager | Application code |
| How boundaries are defined | Service method or callback | Code block around `beginTransaction()` |
| Do Repository/Template/Client participate? | Yes, when using the same transaction manager/context | Do not automatically join a separately opened Driver transaction |
| Commit/rollback | Managed by Spring per method/callback outcome and rollback rules | Code calls `commit()`/`rollback()`; closing an uncommitted transaction rolls back |
| Session lifecycle | Transaction manager manages the session bound to the transaction | Code must close the session |
| Retry | Per Spring/application mechanism; do not assume the method is re-run automatically | Explicit transactions have no automatic transaction-function retry; `executeRead/executeWrite` have appropriate retries |
| Integration with business services | Natural in Spring applications | Requires manual management and coordination |
| When to use | Most SDN business operations | When direct Driver APIs are needed and manual lifecycle management is acceptable |

## 13. Testing Transactions

A transaction test should demonstrate both commit and rollback cases.

**Commit case:**

1. Call a `@Transactional` service to update a movie and write an audit record.
2. Let the method complete normally.
3. Re-read via repository or Cypher.
4. Verify both the movie state and the audit record exist.

**Rollback case:**

1. Call the service performing the same changes.
2. Trigger a `RuntimeException` after the write steps.
3. Re-read after the transaction ends.
4. Verify both the movie state and the audit revert to pre-transaction data.

**Testing independent transactions:**

1. Inside a `@Transactional` service, update a node using a repository.
2. Open a separate explicit Driver transaction and commit an audit record.
3. Throw an exception so the Spring transaction rolls back.
4. Verify the node update rolled back while the committed audit record still remains.

The third test demonstrates why not to mix two transactions when atomicity is expected. When using test methods annotated with `@Transactional`, note that data may roll back after the test; if you need to observe committed state, inspect outside the test transaction or configure the test accordingly.

## 14. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Repository rolls back but raw Driver query data remains | Driver session opened an independent transaction and committed | Use `Neo4jClient`/`Neo4jTemplate` inside the Spring transaction |
| Repository method does not roll back on error | No Spring transaction wraps the full business workflow or exception was caught | Place `@Transactional` on the service and check rollback rules |
| Checked exception does not roll back | Spring rolls back runtime exceptions and errors by default | Configure `rollbackFor` if needed |
| `@Transactional` annotation has no effect | Self-invocation bypasses proxy or transaction manager is missing | Call through the Spring bean proxy and verify configuration |
| Sessions/connections held for a long time | Forgot to close Session/Transaction or stored session in a field | Use try-with-resources and keep session scope short |
| Errors when sharing a session across requests | Session and Transaction are not thread-safe | Create a separate session per unit of work |
| Transaction excludes async tasks | Imperative transactions are bound to the caller thread | Open a separate transaction in the worker or keep operations in the same transaction |
| Driver callback sends duplicate emails | `executeWrite` may retry transaction functions | Place only retry-safe Neo4j operations in the callback; handle side effects outside the callback |
| Batch job holds a transaction too long | Entire job runs in one large transaction | Split into batches and use per-batch transactions if business rules allow |

## 15. Process for Choosing a Mechanism

1. Identify which operations must commit or roll back together.
2. If operations use repositories, `Neo4jTemplate`, or `Neo4jClient`, place the boundary at the service using `@Transactional` or `TransactionTemplate`.
3. If raw Driver is needed, check first whether `Neo4jClient` can satisfy the requirement.
4. If opening transactions with the Driver, manually manage `Session`, `Transaction`, commit/rollback, and close.
5. Do not assume a manually opened Driver transaction will join a running Spring transaction.
6. Avoid running operations requiring atomicity on another thread or in an independent transaction.
7. For large batches, choose per-batch or whole-job transactions based on business requirements.
8. Test commit, rollback, exceptions, and the case of two independent transactions.

## 16. Self-Check

1. Which Spring component executes `@Transactional` in an SDN application?
2. Why can repositories and `Neo4jClient` join the same Spring-managed transaction?
3. Is `TransactionTemplate` a transaction manually opened by the Driver? Explain.
4. When using `driver.session().beginTransaction()`, which lifecycle operations must code manage?
5. Why does sharing the same `Driver` bean not make an explicit transaction automatically join a Spring transaction?
6. What happens if a Driver transaction commits while the outer Spring transaction rolls back?
7. What is the difference between `beginTransaction()` and `session.executeWrite(...)`?
8. Why should an `executeWrite` callback not send emails or write files?
9. Why does an imperative transaction not propagate automatically to an `@Async` thread?
10. When should separate per-batch transactions be used in a large import?

## References

- [Spring Data Neo4j — Managing Transactions](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Neo4j Java Driver — Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver — Sessions and Transactions](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Session.html)
