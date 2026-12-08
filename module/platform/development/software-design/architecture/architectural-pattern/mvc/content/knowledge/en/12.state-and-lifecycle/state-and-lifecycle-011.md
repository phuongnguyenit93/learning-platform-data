# Resource Cleanup and Component Lifecycle Termination

## 1. Why Does MVC Need Lifecycle Management?

A Model–View–Controller application does more than process data and generate UI. While serving requests, the application opens connections, reads files, spawns background execution threads, holds session state, and uses clients to call external services. These objects have a creation point, a usage scope, and a moment when they must be released.

If resources are not closed promptly, the application can exhaust connection pools, leak file handles, keep threads running after a request ends, or retain user data longer than necessary. If cleaned up too early, another component may still be using that resource and the request will fail.

Therefore, three questions must be distinguished:

- **How long does a component live?** For example, a Controller usually lives alongside the `ApplicationContext`, whereas a request lives only for a single execution.
- **Who owns the resource?** The component that creates or receives ownership of a resource must determine who is responsible for closing it.
- **When must cleanup happen?** It could be at the end of an operation, the end of a request, when a session ends, or at application shutdown.

Proper lifecycle management helps MVC keep responsibility boundaries clear, use bounded resources safely, and shut down the application cleanly.

## 2. Distinguishing Lifecycles of Requests, Sessions, Beans, and Resources

In a Spring MVC application, objects have different lifespans:

| Scope | Typical Lifecycle | Examples |
|---|---|---|
| Request | From when the server receives the request until request processing ends | `HttpServletRequest`, request attributes, request-scoped beans |
| Session | Persists across multiple requests of a session until invalidated or timed out | Shopping cart, wizard state, session-scoped beans |
| `ApplicationContext` / singleton bean | From when Spring creates the bean until the context closes | Controllers, Services, Repositories, shared clients |
| Prototype bean | Container supplies a new instance each time requested; container does not fully manage destruction after handoff | Short-lived task objects created on demand |
| Local resource | Within the scope of the operation that opened the resource | `InputStream`, `ResultSet`, file handle |

A Spring Controller is typically a singleton. Many requests can pass through the same Controller instance concurrently. Thus, per-request data should not be kept in mutable fields of a Controller.

Request-scoped beans suit data bound to the current request. Session-scoped beans suit state intentionally spanning multiple requests. Singleton beans suit shared services and generally must be thread-safe.

Importantly, **a bean's lifecycle does not automatically match the lifecycle of every resource the bean uses**. A singleton Service may open an `InputStream` inside a method; that stream must be closed immediately once the operation finishes, rather than waiting until application shutdown.

## 3. Who Is Responsible for Closing Resources?

The fundamental principle is ownership-based management: whichever component creates or takes ownership of a resource must ensure it is released exactly once, even when exceptions occur.

| Resource | Typical Managing Location | Release Timing |
|---|---|---|
| File read/write streams | Method performing the operation | Immediately upon completion or error |
| Manually opened JDBC `Connection`, `Statement`, `ResultSet` | Data-access method or framework | End of operation; framework may manage within a transaction |
| Transaction | Transaction manager / use-case boundary | Commit or roll back when the use case ends |
| Shared HTTP client | Bean owning the client in `ApplicationContext` | When the context closes |
| Executor or scheduler | Component managing background tasks | When the application shuts down or the component stops |
| Request-scoped resource | Request-scoped component owning the resource | When the request ends, or earlier once the operation completes |
| Session state | Session management component | Upon completion, cancellation, or session expiration |

Never close a dependency merely because you used it. For instance, a Service receiving a `DataSource`, `EntityManager`, or HTTP client via constructor usually does not own them. If the Service closes a shared dependency, other requests can break. Close resources opened by the method itself; let the container or owning component manage shared dependencies.

## 4. Short-Lived Resources: Use `try-with-resources`

For Java resources implementing `AutoCloseable`, prefer `try-with-resources`. Java automatically invokes `close()` when exiting the block, even if the body throws an exception.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public byte[] readPreview(Path path) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        return input.readAllBytes();
    }
}
~~~

This method closes the stream right after reading finishes. There is no need to store the stream in a Controller field or wait for a bean destruction callback.

With raw JDBC, connections and dependent objects can be closed using the same mechanism:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "SELECT title FROM books WHERE id = ?")) {
    statement.setObject(1, bookId);
    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            return result.getString("title");
        }
    }
}
~~~

This example assumes JDBC types and `dataSource` are already declared. When using Spring `JdbcTemplate` or JPA repositories, let the framework manage connections and transactions according to its mechanism; do not manually acquire and close connections managed by the transaction manager.

### Why Not Close Manually with `finally`?

You can write `try/finally`, but you then have to handle failures during resource opening, multiple nested resources, and exceptions thrown during closing. `try-with-resources` clarifies ownership and handles closing exceptions more consistently.

If you must manage a resource that does not implement `AutoCloseable`, place the release operation in `finally` and verify that error paths do not skip cleanup.

## 5. Transactions and Persistence Resources

In web MVC, Controllers typically call Services to execute use cases. Transactions should sit at the appropriate business boundary, usually a Service method, so multiple read/write operations can commit or roll back together.

~~~java
@Service
public class BookService {
    private final BookRepository books;

    public BookService(BookRepository books) {
        this.books = books;
    }

    @Transactional
    public void renameBook(BookId id, String newTitle) {
        Book book = books.findById(id)
                .orElseThrow(() -> new BookNotFoundException(id));
        book.rename(newTitle);
        books.save(book);
    }
}
~~~

With proper Spring configuration, the transaction manager opens or joins a transaction before executing the method and commits/rolls back when the method finishes. The repository/JPA provider manages the persistence context and associated resources per transaction.

Never hold a transaction open while a user reads a form or waits to confirm. An HTTP request can drag on due to network delays or user pauses; long transactions hold connections and locks, degrading capacity for other requests.

For multi-step data, each step save should be its own short transaction. Never open a transaction on step one and try to hold it across multiple requests.

## 6. Terminating Singleton Bean Lifecycles in Spring

Spring manages the lifecycle of singleton beans in the `ApplicationContext`. When the context shuts down gracefully, Spring invokes registered destruction callbacks so beans can release the resources they own.

Common mechanisms:

- `@PreDestroy`: marks a method to invoke when the bean is destroyed.
- `DisposableBean.destroy()`: Spring interface-based callback.
- `@Bean(destroyMethod = "...")`: specifies a destruction method on a Java-configured bean.
- `AutoCloseable.close()` or `close`/`shutdown` methods inferred by Spring's destroy method convention.

Prefer standard callbacks such as `@PreDestroy` or declaring a destroy method when releasing owned resources. Do not invoke these callbacks manually on every request.

### Example Using `@PreDestroy`

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@Component
public class ReportWorker {
    private final ExecutorService executor =
            Executors.newFixedThreadPool(4);

    public void submit(Runnable task) {
        executor.submit(task);
    }

    @PreDestroy
    public void stop() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException exception) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

`ReportWorker` owns the executor it created, so it is responsible for shutting down the executor when the bean is destroyed. `shutdown()` stops accepting new tasks and gives submitted tasks an opportunity to finish; after the timeout, `shutdownNow()` requests running tasks to stop. Thread interruption is only a request; each task must respond to interruption properly.

`@PreDestroy` is not the right place for long business workflows or operations requiring transactional guarantees. Callbacks should complete quickly, be time-bounded, and release resources owned by the bean.

### Declaring a Bean with a Destroy Method

If a library supplies a client implementing `AutoCloseable`, Spring can manage closing it:

~~~java
@Configuration
public class PartnerClientConfiguration {
    @Bean(destroyMethod = "close")
    public PartnerApiClient partnerApiClient(PartnerSettings settings) {
        return PartnerApiClient.connect(settings);
    }
}
~~~

This example assumes `PartnerApiClient` has a `close()` method and `PartnerSettings` is a configuration bean. The client is shared across other components; consuming components must not close it themselves. Spring invokes the destroy method when the `ApplicationContext` closes.

Do not register multiple different callbacks closing the same resource if they can run repeatedly or race. Establish one clear owner and one clear release path.

## 7. Request Scope and End-of-Request Cleanup

A request-scoped bean has a lifecycle bound to a single HTTP request. Spring can invoke registered destruction callbacks when the request scope ends. This is useful for objects meaningful only during a request, though request scope should not be used to retain arbitrary resources indiscriminately.

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;
import org.springframework.web.context.annotation.RequestScope;

@Component
@RequestScope
public class RequestAuditContext {
    private String correlationId;

    public void setCorrelationId(String value) {
        this.correlationId = value;
    }

    public String getCorrelationId() {
        return correlationId;
    }

    @PreDestroy
    public void cleanup() {
        // Release data or resources belonging only to this request.
    }
}
~~~

This example illustrates lifecycle callbacks; if an object only holds a few plain Java values, a cleanup method is usually unnecessary. Never hold `HttpServletRequest`, streams, or request data in a singleton after the request ends.

For resources that should close immediately after one operation, still use `try-with-resources` where the resource is opened. Relying on end-of-request callbacks can keep resources held longer than needed.

### Filters and Interceptors

Servlet Filters can wrap request processing to set and clean up context across the filter/servlet chain. The typical pattern sets context before `chain.doFilter(...)` and cleans up in `finally` so cleanup runs even if the handler throws an exception.

Spring MVC interceptors provide `afterCompletion` for cleanup after synchronous handler execution completes. For asynchronously processed requests, the lifecycle involves extra callbacks and subsequent dispatches; do not assume `afterCompletion` on the initial dispatch is the final end of all async work.

If using `ThreadLocal` for correlation IDs or temporary context, always call `remove()` in `finally` on the exact thread that set the value. Thread pools reuse threads; failing to clean up can cause subsequent requests to observe data from prior requests.

## 8. Session Scope and Session Data

Session-scoped beans live across multiple requests in the same session. Spring may invoke destruction callbacks when the session is invalidated or expires, depending on the environment and session implementation.

Session scope suits short-lived state such as wizard progress or user selections. Never keep connections, file streams, transactions, or executors in a session-scoped bean. Those resources have different lifecycles and costs than a user session.

When a user completes a wizard, clear the wizard state via the application's mechanism right away rather than waiting for session timeout. Session timeout is a fallback for abandoned sessions, not the sole way to clean up completed state.

In applications using distributed or externally stored sessions, timing and execution of destruction callbacks can depend on the provider. Never attach a critical business guarantee solely to a session destruction callback; perform explicit business updates and use expiration cleanup jobs where needed.

## 9. Prototype Beans and Destruction Responsibility

For `prototype` scope, Spring creates a new instance whenever the bean is requested, yet does not fully manage destruction after handing the instance to the caller. If a prototype owns resources, the caller is responsible for releasing them.

~~~java
try (ExportSession export = exportSessionProvider.create()) {
    export.write(reportData);
}
~~~

The snippet assumes `ExportSession` implements `AutoCloseable` and the provider creates a fresh instance. The caller closes the export session upon completion.

If complex Spring destruction callbacks are needed for a prototype, `AutowireCapableBeanFactory.destroyBean(instance)` can be invoked by the owner, provided ownership and single-invocation are clearly designed. In many cases, a factory returning an `AutoCloseable` object with explicit ownership is easier to reason about.

Do not choose `prototype` merely to get a fresh object per request. Request scope or a factory method may fit better depending on the goal.

## 10. Asynchronous Tasks and Application Lifecycle

A web application may send emails, generate reports, or process images on a background executor. When the request ends, the task may still be running. Thus, task lifecycle does not equal request lifecycle.

Never pass `HttpServletRequest`, request-scoped beans, or closed streams directly into a background task. Extract required immutable data into a dedicated command/job and let the task own any resources it opens.

For instance, a report-generation task can accept a `ReportId` and query needed data when running. If the task needs to write a file, it opens and closes the stream inside the task using `try-with-resources`.

When the application shuts down, stop accepting new tasks, give running tasks a grace period to finish, and then request remaining tasks to stop. Spring supports lifecycle management for components implementing `Lifecycle` or `SmartLifecycle`; `SmartLifecycle` also allows coordinating start/stop ordering via phases and stop callbacks.

For critical work that must not be lost if the process stops, do not rely solely on an in-memory executor. Persist work to a durable queue or outbox table with retry and idempotency mechanisms. Shutdown hooks support orderly termination; they do not replace durable storage.

## 11. Resource Cleanup on Request Failure or Cancellation

A request can terminate in several ways: success, validation failure, exception, client disconnect, or timeout. Cleanup must sit at boundaries guaranteed to run across all termination paths the application controls.

- Local resources: use `try-with-resources` to close when exiting scope.
- Transactions: let the transaction manager commit/roll back based on method outcome.
- Per-thread temporary context: clean up in `finally`.
- Request-scoped resources: use destruction callbacks where appropriate, while closing resources early as soon as operations finish.
- Background tasks: use `try/finally` or `try-with-resources` inside the task and handle cancellation/interruption.

A client can disconnect after the server has already begun processing. The server cannot always immediately abort background work or roll back an already committed operation. For operations with business impact, design idempotency, timeouts, and appropriate transaction boundaries rather than assuming closing the connection cancels all work.

## 12. Cleanup Must Be Safe and Repeatable

Cleanup methods should exhibit several properties:

**Idempotent:** calling repeatedly does not corrupt state. If a resource is already closed, subsequent cleanup should handle it safely.

**Time-bounded:** never let shutdown hang indefinitely waiting on an unresponsive connection or task.

**Does not mask the primary error:** if the main operation failed, an exception during cleanup should not hide the original cause. `try-with-resources` attaches close exceptions as suppressed exceptions; during manual cleanup, preserve and log errors properly.

**Observable:** log resource-closing events or tasks failing to stop within timeout using correlation IDs, without logging tokens, sensitive content, or full request payloads.

**Does not replace business logic:** deleting temp files is technical cleanup; cancelling orders or revoking access is a business operation needing its own use case and transaction.

## 13. Testing Lifecycles and Cleanup

Tests should verify both happy paths and failure paths:

| Scenario | What to Verify |
|---|---|
| File read succeeds | Stream is closed after reading |
| File read throws exception | Stream is still closed |
| Transaction succeeds | Commit occurs at the expected boundary |
| Business logic throws exception | Transaction rolls back per configuration |
| `ApplicationContext` closes | Singleton beans receive destroy callbacks and close owned resources |
| Executor shutdown | Stops accepting new tasks and terminates within configured timeout |
| Request finishes | Request context is released; `ThreadLocal` is removed |
| Session invalidated/timed out | Session state is cleaned up per policy |
| Prototype resource finishes | Caller closes the received instance |
| Background task interrupted | Task responds to interruption and still runs cleanup |

Unit tests can use fake resources recording whether `close()` was invoked. Spring context tests can start and close an `ApplicationContext` to verify callbacks. Integration tests suit verifying transactions, request/session scopes, and shutdown behavior in realistic environments.

Do not merely assert that a cleanup method was called; verify the resource is actually closed or the task is no longer running. For container-driven callbacks, tests must explicitly close the context to trigger lifecycle termination.

## 14. Common Mistakes

- **Closing a shared dependency in a Controller or Service:** can break other requests using that bean.
- **Holding streams or connections in singleton fields:** resources live too long, leak easily, and are unsafe under concurrent requests.
- **Relying on `@PreDestroy` to close all resources:** short-lived resources must be closed immediately where opened.
- **Assuming prototypes are automatically destroyed by Spring:** the caller holds responsibility after receiving a prototype instance.
- **Holding transactions across multiple requests or screens:** holds connections and locks far too long.
- **Using sessions to hold resources:** session timeout is not a mechanism for managing streams, connections, or threads.
- **Not cleaning up `ThreadLocal`:** thread pools can reuse context data from a previous request.
- **Not handling async work on shutdown:** background tasks may be lost or keep holding resources after the app stops.
- **Using cleanup to perform critical business logic:** shutdown or session-destruction callbacks are not guaranteed to run on abrupt process crashes.
- **Not testing exception paths:** resources closed only in the success branch will leak when operations fail.

## 15. Conclusion

Lifecycle management in MVC requires distinguishing the lifespans of requests, sessions, beans, and individual resources. Use `try-with-resources` for short-lived resources; use transaction managers for transactions; use destruction callbacks such as `@PreDestroy` or destroy methods for resources owned by singleton beans; use request/session scopes intentionally; and manage background tasks with explicit shutdown procedures.

When designing a component, determine who creates and owns each resource, how long it must live, which termination paths can occur, and what mechanism guarantees cleanup runs even on errors. Clear ownership and bounded cleanup keep the application stable both while serving requests and when shutting down.
