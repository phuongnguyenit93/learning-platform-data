# Relationship Between Virtual Threads, `ScopedValue`, and Structured Concurrency

These three mechanisms solve three different parts of a concurrency problem:

- **Virtual threads** provide a low-cost way to run many concurrent tasks, especially when tasks frequently wait on I/O.
- **Structured concurrency** organizes related tasks into a group with a clear lifecycle, join points, and rules for error handling and task cancellation.
- **`ScopedValue`** passes contextual data across method calls and down into subtasks within a structured concurrency construct.

When combined, they form a pattern well suited for a request that calls multiple services: the request opens a context scope, spawns I/O tasks on virtual threads, awaits or cancels them according to a defined policy, and finishes once all subtasks have completed.

## 1. Each Mechanism Handles One Responsibility

| Mechanism | Question Solved | Status in JDK 26 |
|---|---|---|
| Virtual thread | Which thread does a task run on, and how do we serve many I/O-bound tasks? | Final since JDK 21, JEP 444 |
| ScopedValue | How do we pass read-only context within a bounded execution scope? | Final since JDK 25, JEP 506 |
| StructuredTaskScope | Who owns subtasks, when must they finish, and how are errors/cancellation handled? | Sixth Preview in JDK 26, JEP 525 |

### Virtual Threads: Lightweight Execution Units

A virtual thread is still a `Thread` object, but it is not pinned to a single OS thread for its entire lifetime. The JVM schedules virtual threads onto a pool of platform threads called *carrier threads*. When a virtual thread executes a blocking I/O operation that can suspend, the JVM can typically unmount it from its carrier so the carrier can run another virtual thread.

The strength of virtual threads is increasing concurrency and throughput for applications with many I/O-waiting tasks, such as HTTP calls, database queries, or socket waits. They do not make CPU-bound computations run faster. Therefore, do not spawn a virtual thread expecting it to automatically speed up compute-heavy algorithms.

Virtual threads also do not decide which tasks belong to the same request, do not aggregate results, and do not define cancellation policies when one task fails. That is the role of structured concurrency.

### Structured Concurrency: Lifecycle of a Task Group

Structured concurrency treats subtasks created to serve a parent task as a single unit of work. The parent task opens a scope, calls `fork` to launch subtasks, calls `join` to wait for results according to a chosen policy, and then closes the scope. As a result, subtasks cannot outlive or detach from the parent task's lifecycle.

In JDK 26, `StructuredTaskScope.open()` creates a virtual thread for each `fork` call by default. A scope can also be configured with another `ThreadFactory`, so structured concurrency is a task-lifecycle management model, while virtual threads are the default execution choice of this API.

With default `open()`, `join()` waits for all tasks to succeed; if one task fails, incomplete tasks are requested to cancel and `join()` throws `StructuredTaskScope.FailedException`. A different `Joiner` can be selected, such as `Joiner.anySuccessfulOrThrow()` to take the first successful result and cancel the rest. When the scope closes, `close()` waits for child threads to terminate. Because cancellation relies on interruption, subtasks must respond to interrupts and release resources properly.

### ScopedValue: Scoped Context

`ScopedValue` allows a method to bind a value to a key for a bounded execution scope. Directly or indirectly called methods can read that value via `get()` without passing extra parameters through every call layer.

For example, a request can bind `requestId`, `tenantId`, or tracing information. When the method finishes, the binding reverts to its previous state. `ScopedValue` fits context data passed one-way; it is typically easier to reason about than `ThreadLocal` because bindings can only be rebound in an explicit nested scope and automatically revert to the prior value when the nested scope ends. Bindings also do not persist indefinitely after the initial scope finishes.

`ScopedValue` bindings are per-thread. The key connection is `StructuredTaskScope`: when creating a scope, the API captures the bindings currently active on the thread owning the scope. Threads created by `fork` inherit those bindings. Consequently, all subtasks can read the same `requestId` without adding parameters to every function.

Values shared across multiple threads should be immutable; if a value is mutable, all accesses must be properly synchronized. `ScopedValue` does not automatically propagate bindings to arbitrarily created threads or external executors outside the scope. The inheritance mechanism described here is tied to subtasks within `StructuredTaskScope`.

## 2. How the Three Mechanisms Work Together

A request-handling flow can execute the following sequence:

1. Bind `requestId` using `ScopedValue.where(...).call(...)`.
2. Open a `StructuredTaskScope` inside that binding.
3. Call `fork` to run each I/O call on its own virtual thread. Each subtask inherits `requestId`.
4. Call `join` to wait according to the scope's policy; on error, remaining tasks are requested to stop.
5. Retrieve results after `join` succeeds. Upon exiting `try-with-resources`, `close` ensures subtasks have terminated.
6. When `call` finishes, the `requestId` binding automatically goes out of scope.

```mermaid
flowchart TD
    A[Request-handling flow] --> B[ScopedValue: bind requestId]
    B --> C[StructuredTaskScope.open]
    C --> D[fork: virtual thread calls service A]
    C --> E[fork: virtual thread calls service B]
    D --> F[join: wait and apply error policy]
    E --> F
    F --> G[close: wait for subtasks to finish]
    G --> H[End requestId binding]
```

## 3. Combined Example in JDK 26

The following example simulates a request that loads a profile and an order list from two endpoints. Both calls can run concurrently; `fetch` reads the same `requestId` from `ScopedValue` without receiving it as a parameter.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.StructuredTaskScope;

public class RequestFanOut {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static final HttpClient HTTP = HttpClient.newHttpClient();

    record PagePair(String profile, String orders) {}

    static PagePair load(URI profileUri, URI ordersUri, String requestId)
            throws InterruptedException {
        return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var profile = scope.fork(() -> fetch(profileUri));
                var orders = scope.fork(() -> fetch(ordersUri));

                // With default open(), join fails if a subtask fails.
                scope.join();

                // Only read results after join succeeds.
                return new PagePair(profile.get(), orders.get());
            }
        });
    }

    private static String fetch(URI uri)
            throws IOException, InterruptedException {
        String requestId = REQUEST_ID.get();
        System.out.printf("[%s] GET %s%n", requestId, uri);

        HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
        return HTTP.send(request, HttpResponse.BodyHandlers.ofString()).body();
    }

    public static void main(String[] args) throws Exception {
        PagePair result = load(
                URI.create("https://example.com/profile"),
                URI.create("https://example.com/orders"),
                "req-42");
        System.out.println(result);
    }
}
```

In this example, binding order is critical: `StructuredTaskScope.open()` must be called while `REQUEST_ID` is already bound. The scope captures bindings at open time; when `fork` is called, the JDK verifies that current bindings match the captured bindings. Changing bindings between opening a scope and forking tasks can trigger `StructureViolationException`.

`fetch` can throw `IOException` or `InterruptedException`. Subtask failures are wrapped by default `join()` into `StructuredTaskScope.FailedException`, with the original error as the cause. When one task fails, the remaining task is interrupted. If a task ignores interrupts or gets stuck in an uninterruptible operation, `close()` must still wait for it to finish; hence subtasks must be designed to stop and close resources when cancelled.

## 4. Choosing the Right Join Policy

`StructuredTaskScope` does not force every task group to wait for all results. A `Joiner` defines the completion condition and the return value from `join()`.

```java
try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {
    scope.fork(() -> queryPrimary());
    scope.fork(() -> queryReplica());

    // Returns the first successful result; throws if both fail.
    String value = scope.join();
}
```

This policy is useful when two endpoints provide the same kind of data and only one result is needed. If all results need to be aggregated, use the default `open()` or a `Joiner` matching your requirements. JDK 26 also allows configuring a timeout when opening a scope via the `open(joiner, configOperator)` overload; timeout expiration triggers scope cancellation and is handled through the `Joiner` policy.

## 5. Key Controls During Deployment

- **Bind context before opening the scope.** The scope captures bindings at creation time. Place `ScopedValue.where(...).call(...)` outside the scope's `try` block so subtasks receive the proper context.
- **Share immutable data.** `String`, records containing only immutable components, or read-only objects are good choices for request context. If sharing objects with mutable state, synchronize every access.
- **Handle interrupts properly.** When one branch fails or times out, remaining branches may be interrupted. Do not swallow `InterruptedException`; clean up resources and propagate or restore interrupt status per the caller's contract.
- **Bound external resources.** Virtual threads let you spawn many I/O-waiting tasks, but they do not make databases or downstream services able to withstand unlimited connections. Use connection pools, semaphores, or rate limiters aligned with real resource limits.
- **Separate CPU load from I/O load.** Virtual threads suit tasks that mostly wait on I/O. For sustained CPU-bound computation, control parallelism according to core count and machine load.
- **Do not treat `ScopedValue` as shared mutable state.** It passes scoped context; it does not provide a mechanism for safe cross-thread state updates.
- **Mind the preview status of structured concurrency.** The API may continue changing before standardization. Avoid exposing preview types widely in public contracts if the application requires long-term compatibility.

If preview cannot yet be enabled in production, you can use the stable `Executors.newVirtualThreadPerTaskExecutor()` API together with `Future` to run tasks on virtual threads. In that case, waiting, error aggregation, and cancelling related tasks must be managed explicitly; that approach does not provide the same parent-child lifecycle model as `StructuredTaskScope`.

## 6. Usage Requirements on JDK 26

Virtual threads and `ScopedValue` are stable APIs in JDK 26. `StructuredTaskScope` remains in preview in JDK 26 (JEP 525, sixth preview), so preview must be enabled at both compile time and runtime. Example with JDK 26:

```bash
javac --release 26 --enable-preview RequestFanOut.java
java --enable-preview RequestFanOut
```

Compile and run with the corresponding JDK 26. When upgrading the JDK, re-check the JEP and Java API Specification for the exact version because preview APIs may change, be removed, or become standard APIs.

## 7. How to Decide Usage

| Need | Mechanism to Consider |
|---|---|
| Serve many concurrent requests or I/O calls with readable blocking style | Virtual thread |
| One request splits into multiple branches needing coordinated waiting, aggregation, and cancellation under one lifecycle | Structured concurrency |
| Pass request ID, trace ID, or tenant context across call layers and into child branches | ScopedValue |
| A request needs both high I/O concurrency, context propagation, and structured error/cancellation management | Combine all three |

There is no need to apply all three to every piece of concurrent code. Select each mechanism for the actual problem: virtual threads for execution, structured concurrency for lifecycle relationships among tasks, and `ScopedValue` for scoped read-only context.

## References

- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506)
- [JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525)
- [Java SE 26 API: ScopedValue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html)
- [Java SE 26 API: StructuredTaskScope](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Java SE 26: Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html)
