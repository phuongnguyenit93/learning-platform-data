# Avoiding Initialization Cycles and Potentially Unbounded Blocking Work

## Objectives

After this lesson, you will be able to:

- Identify direct and indirect dependency cycles among `LazyConstant` instances.
- Understand why cycles can cause `get()` to throw `IllegalStateException` or create deadlocks across multiple threads.
- Design a unidirectional dependency graph for safe lazy initialization.
- Avoid placing network calls, database queries, or unbounded lock waits inside computing functions.
- Understand the limitations of timeouts, interruption, and cancellation with respect to `LazyConstant.get()`.
- Separate holder initialization from executing long-running asynchronous tasks.

## 1. Why Are Cycles and Blocking Tasks Risky?

`LazyConstant<T>` is designed to compute a value on the first `get()` call and then retain the created value unchanged. The computing function executes on the thread calling `get()`. If multiple threads access an uninitialized holder concurrently, only one thread executes the function; the remaining threads wait for the result.

This design fits values that can be created once with finite initialization time, such as parsers, metadata, or immutable configurations. It carries risk when the computing function:

- Calls back into the same holder currently initializing, directly or via a dependency chain.
- Calls another `LazyConstant` that eventually circles back to the original holder.
- Waits on network, database, file, lock, or another task without a time bound.
- Holds a lock while calling `get()` on another holder, creating inconsistent lock ordering across threads.

A cycle can cause initialization to fail. An unbounded blocking operation can stall both the initializing thread and any other threads waiting on the same holder. The API provides no timeout or cancellation for `get()`.

## 2. Direct and Indirect Cycles

### Direct Cycle

A computing function must not call `get()` on the same `LazyConstant` it is currently initializing:

~~~java
private static final LazyConstant<String> NAME =
    LazyConstant.of(LazyCycleExample::createName);

private static String createName() {
    return "service-" + NAME.get();
}
~~~

When `NAME.get()` is called for the first time, `createName()` executes. The function calls `NAME.get()` again while the first initialization has not yet completed. The JDK detects the recursive invocation and throws `IllegalStateException`. The holder fails to initialize.

### Indirect Cycle Across Multiple Holders

A cycle is often harder to spot when each component appears to depend on only one other component:

~~~java
final class LazyCycleExample {
    private static final LazyConstant<ConfigA> A =
        LazyConstant.of(LazyCycleExample::createA);

    private static final LazyConstant<ConfigB> B =
        LazyConstant.of(LazyCycleExample::createB);

    private static ConfigA createA() {
        return new ConfigA(B.get());
    }

    private static ConfigB createB() {
        return new ConfigB(A.get());
    }
}
~~~

Suppose the application calls `A.get()`:

1. `LazyConstant` `A` begins computing `ConfigA`.
2. `createA()` calls `B.get()`, so `B` begins computing `ConfigB`.
3. `createB()` calls `A.get()` again.
4. `A`'s initialization is in progress on the same thread, so the JDK detects recursion and throws `IllegalStateException`.

In this case, neither `A` nor `B` has a successfully initialized value. Subsequent calls may attempt to run the computing functions again; as long as the cycle remains unfixed, the failure will repeat.

## 3. Cross-Thread Cycles Can Create Deadlocks

Recursion detection does not replace safe dependency ordering across threads.

Consider two holders `A` and `B`, where `A`'s supplier calls `B.get()` and `B`'s supplier calls `A.get()`. If two threads start concurrently:

~~~text
Thread 1                         Thread 2
---------                        ---------
A.get() starts initializing      B.get() starts initializing
A supplier calls B.get()         B supplier calls A.get()
Waits for B to finish            Waits for A to finish
         \\                       //
          \\____ mutual wait _____//
~~~

Each thread is executing one holder's computing function while waiting for the other holder. This is a circular wait order that can lead to deadlock. With an implementation synchronizing per holder, this situation can leave each thread holding its own lock while waiting for the other holder's lock. The API does not guarantee detecting or breaking all cross-thread dependency cycles; do not rely on recursive invocation checks to resolve this scenario.

The Javadoc also notes that implementations are permitted to synchronize on the `LazyConstant` object itself. Therefore:

- Do not use the holder as a monitor: avoid `synchronized (MY_CONSTANT)`.
- Do not hold an application lock while calling `get()` if the supplier might need another lock.
- Do not create mutually dependent suppliers accessed in different orders across different threads.
- Design a consistent initialization order and eliminate dependency cycles before running concurrently.

## 4. Designing an Acyclic Dependency Graph

Represent dependencies directionally: A → B means A's computing function calls `B.get()`. The graph must be unidirectional with no path returning to the starting node.

Valid example:

~~~mermaid
flowchart TD
    S[Settings] --> R[Repository]
    S --> C[Cache]
    R --> V[Service]
    C --> V
~~~

Both `Repository` and `Cache` depend on `Settings`; `Service` uses both components. Neither component calls back up to `Service`.

~~~java
final class Components {
    private static final LazyConstant<Settings> SETTINGS =
        LazyConstant.of(Settings::load);

    private static final LazyConstant<Repository> REPOSITORY =
        LazyConstant.of(() -> new Repository(SETTINGS.get()));

    private static final LazyConstant<Cache> CACHE =
        LazyConstant.of(() -> new Cache(SETTINGS.get()));

    private static final LazyConstant<Service> SERVICE =
        LazyConstant.of(() -> new Service(REPOSITORY.get(), CACHE.get()));

    static Service service() {
        return SERVICE.get();
    }
}
~~~

`Settings`, `Repository`, `Cache`, and `Service` are illustrative components. When `service()` is called, dependencies are created in the required order. Multiple branches can share a common holder without creating a cycle.

If two components must invoke each other after creation, extract the shared coordination into a third abstraction, or use a dependency injection mechanism that explicitly supports such reference relationships. Avoid having A's constructor call `B.get()` while B's constructor calls `A.get()`.

## 5. Distinguishing LazyConstant Cycles from Class Initialization Cycles

A `LazyConstant` can be declared in a static field without computing its content immediately. However, if a static initializer calls `get()`, the supplier can execute while the class is still being initialized.

Example of a problematic design pattern:

~~~java
final class ServiceRegistry {
    static final LazyConstant<Service> SERVICE =
        LazyConstant.of(Service::new);

    static final Registry REGISTRY =
        Registry.create(SERVICE.get());
}
~~~

Field `REGISTRY` calls `SERVICE.get()` right during class initialization. If the constructor or factory subsequently accesses another class whose static initializer loops back to `ServiceRegistry`, a class initialization cycle can occur. Under Java's class initialization rules, such a cycle can lead to initialization errors or observation of incomplete state depending on thread interactions.

A better structure is to keep static initializers simple—only declaring holders—and call `get()` from methods invoked after related classes have finished initializing. For complex dependency graphs, use a composition root or container responsible for creating and wiring components in a clear order.

Do not assume converting every field to `LazyConstant` automatically resolves circular dependencies in static initialization.

## 6. Do Not Place Potentially Unbounded Blocking Work in the Supplier

A `LazyConstant` supplier runs directly on the thread calling `get()`. If the supplier performs synchronous I/O, the calling thread must wait for that operation to finish:

~~~java
private static final LazyConstant<RemoteConfig> CONFIG =
    LazyConstant.of(() -> RemoteConfig.loadFromServer());
~~~

If `loadFromServer()` waits indefinitely on the network, the first `CONFIG.get()` call can also wait indefinitely. Other threads calling `CONFIG.get()` during that time block waiting for the same initialization.

Operations requiring particular caution:

- HTTP requests without a request timeout or connect timeout.
- Database queries without a query timeout, socket timeout, or pool limit.
- Reading files or streams from devices that may stop responding.
- Waiting on locks, semaphores, queues, or latches without a deadline.
- Waiting on a future whose background task might never complete.
- Calling another service while that service depends back on the current component.

If a value must be loaded from an external source, configure timeouts on the I/O API itself. Example with HTTP Client:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();
~~~

Connect timeout bounds the connection establishment time; request timeout bounds the request execution time per the HTTP Client contract. When used inside a supplier, handle checked I/O exceptions according to application conventions and do not swallow errors.

Timeouts on underlying operations give the computing function a chance to finish or fail within finite time. This is not a timeout on `LazyConstant.get()` itself; the supplier itself must call APIs configured with appropriate timeouts.

## 7. Interruption Is Not LazyConstant Cancellation

`LazyConstant.get()` has no overload accepting a `Duration`, deadline, or cancellation token. Per the JDK 26 Javadoc:

- The computing function executes on the thread calling `get()`.
- When multiple threads race to initialize, only one thread executes the function; other threads block until a result is produced.
- Interruption does not cancel `LazyConstant` initialization.
- If the computing function blocks indefinitely, other threads using the same holder may also block indefinitely.
- The API provides no timeout or cancellation for initialization.

This means you should not expect `Thread.interrupt()` or cancelling a task calling `get()` to automatically stop the supplier. If the underlying operation supports interruption, the supplier must handle the exception properly and restore the interrupt status per Java conventions:

~~~java
private static RemoteConfig loadConfig() {
    try {
        return remoteClient.fetchWithTimeout();
    } catch (InterruptedException error) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Configuration loading interrupted", error);
    } catch (IOException error) {
        throw new UncheckedIOException(error);
    }
}
~~~

`remoteClient.fetchWithTimeout()` is an illustrative method that should enforce a client-level timeout. Restoring the interrupt preserves the signal for upstream callers; the exception is converted to unchecked because `Supplier.get()` does not declare checked exceptions.

If the supplier fails and throws an exception, the `LazyConstant` remains uninitialized. A subsequent `get()` call may rerun the supplier. Design bounded retries and safe side effects; do not let every request continuously trigger an unbounded chain of retries.

## 8. Separating Holder Creation from Long-Running Asynchronous Tasks

If background work must be launched, the supplier can simply create and return an asynchronous handle quickly rather than waiting for the work to finish. The `LazyConstant` then holds the handle, while timeouts and cancellation are managed at the task layer.

Illustrative example:

~~~java
private static final LazyConstant<CompletableFuture<RemoteConfig>> CONFIG_TASK =
    LazyConstant.of(() ->
        CompletableFuture.supplyAsync(
            RemoteConfig::load,
            configExecutor
        )
    );

static RemoteConfig config(Duration waitLimit)
        throws InterruptedException, ExecutionException, TimeoutException {
    return CONFIG_TASK.get().get(
        waitLimit.toMillis(),
        TimeUnit.MILLISECONDS
    );
}
~~~

`configExecutor` is an application-managed executor and must have appropriate resource bounds. The supplier only creates the task and returns `CompletableFuture`; `LazyConstant.get()` does not wait for configuration loading to complete. `Future.get(timeout, unit)` bounds each caller's wait time.

Understand the trade-offs clearly:

- `LazyConstant` initializes the `CompletableFuture` handle only once; it does not recreate the future if the future completes exceptionally.
- `Future.get` timeout only ends that caller's wait. The background task may continue running.
- `CompletableFuture.orTimeout` completes the future with a timeout exception, but does not guarantee stopping underlying I/O or running code. Because the future is shared in `LazyConstant`, applying a timeout directly to the shared future can also cause all callers to observe the same timeout result.
- True cancellation requires keeping an appropriate cancellation handle and using an underlying API supporting cancellation; the task must cooperate with cancellation requests and close resources in use.
- An exhausted or shut-down executor can also prevent work from completing. Configure queues, pool sizes, rejection policies, and shutdown lifecycles.

This is an architectural option when you need to separate handle creation time from result retrieval time. Do not use it if the requirement is for every caller to obtain a value synchronously directly from `get()` without separate waiting logic.

## 9. Observing State Without Triggering Initialization

`isInitialized()` and `orElse(other)` do not invoke the computing function. They are useful for observation or code paths that do not want to wait:

~~~java
if (CONFIG.isInitialized()) {
    use(CONFIG.get());
} else {
    useFallback();
}
~~~

However, this is not a synchronization pattern guaranteeing the holder will remain uninitialized after the check. Another thread may initialize it right after `isInitialized()` returns. If you need the value, call `get()` and accept its waiting semantics. If you need a non-blocking path, use `orElse(fallback)` and handle the fallback case:

~~~java
RemoteConfig current = CONFIG.orElse(DEFAULT_CONFIG);
~~~

`orElse` returns the initialized content if present, otherwise the fallback value; it neither waits for nor triggers the supplier. Yet returning the fallback does not mean initialization was cancelled or will not happen later.

## 10. Error Handling and Controlled Retries

If the supplier throws an exception or error, `LazyConstant` remains uninitialized and a later `get()` call can retry. This differs from an already-created future that completed exceptionally, because that future is still a value stored inside the `LazyConstant`.

When a supplier can fail transiently:

1. Configure timeouts on the client or data-source API.
2. Bound retry counts and backoff durations.
3. Ensure each attempt is safe to repeat; avoid creating duplicate transactions or resources.
4. Log failure causes, initialization durations, and attempt counts.
5. Provide explicit fallback paths or error reporting to callers.
6. Avoid holding application locks while performing I/O or retries.

Do not use an infinite retry loop inside the supplier. Because only one thread runs the supplier while other threads wait, infinite retries can turn a service error into an application-wide bottleneck.

## 11. Checklist for Designing Safe LazyConstants

- [ ] Map the dependency graph and verify there are no cycles.
- [ ] Do not call back into the same holder currently being initialized.
- [ ] Do not create cross-dependencies invoked in different orders across multiple threads.
- [ ] Do not synchronize directly on `LazyConstant` or hold application locks while calling `get()`.
- [ ] Do not call `get()` from static initializers if the supplier could create a class initialization cycle.
- [ ] Keep the computing function short, finitely bounded, and with minimal side effects.
- [ ] Set connect timeouts, request timeouts, query timeouts, or socket timeouts at the I/O layer.
- [ ] Do not treat interruption as a cancellation mechanism for `LazyConstant`.
- [ ] If using background tasks, manage timeouts, cancellation, executors, and resource closing at the task layer.
- [ ] Bound retries and ensure the supplier is safe to rerun after failures.
- [ ] Measure initialization duration, waiting thread counts, timeout errors, and retry counts under realistic load.

## 12. API Status in JDK 26

`java.lang.LazyConstant` is a **preview API** in JDK 26 under JEP 526 (Second Preview). Compiling and running examples requires JDK 26 with `--enable-preview` enabled at both compile time and runtime. The API may change or be removed in a future release; confirm the status of your target JDK before adopting it in an application. If production cannot accept preview dependencies, use a stable lazy initialization mechanism fitting the component lifecycle while still applying the principles of acyclic dependency graphs, timeouts, and cancellation covered above.

## Conclusion

`LazyConstant` is suited for values initialized once with clear dependencies and finite computation time. Direct or indirect cycles within the same initialization cause `get()` to throw `IllegalStateException`; cross-thread circular dependencies can even cause deadlocks as suppliers wait on each other's holders. The supplier runs on the caller thread, has no built-in timeout or cancellation, and interruption does not automatically abort initialization. Design acyclic dependency graphs, avoid blocking I/O inside suppliers, set timeouts at the actual resource layer, and separate long-running asynchronous work from holder creation.

## References

- [Java 26 API – LazyConstant: Exception handling, Thread Safety and Implementation Note](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html)
- [Java 26 Core Libraries Guide – Lazy Constants](https://docs.oracle.com/en/java/javase/26/core/lazy-constants.html)
- [JEP 526: Lazy Constants (Second Preview)](https://openjdk.org/jeps/526)
- [Java Language Specification, Java SE 26 – Initialization of Classes and Interfaces](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-12.html)
- [Java 26 API – HttpClient.Builder.connectTimeout](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [Java 26 API – HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
