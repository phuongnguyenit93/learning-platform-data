# Callbacks: Inversion of Control and Coordination Challenges

A callback is a function or behavioral object passed into another component so that component can invoke it back once something has happened. In Java, callbacks are commonly represented using interfaces, functional interfaces, lambdas, or method references. With asynchronous processing, the caller registers a callback and continues its work; the library or data source invokes the callback later when a result, error, or event arrives.

Callbacks decouple the moment work is requested from the moment the result is received. However, they also shift part of control from the caller to the party executing the callback. The caller no longer steps sequentially through statements to obtain a result; it must prepare the continuation beforehand and let the library decide when and on which thread to run that continuation. When a workflow involves many dependent steps, parallel branches, or multiple failure points, coordinating via nested callbacks quickly scatters control flow and makes code harder to read, test, and manage across lifecycles.

## 1. What Is a Callback?

In a synchronous call, the called function typically returns a result to the caller. The caller receives the result immediately in the current control flow and decides the next step:

```java
User user = userRepository.findById(userId);
showProfile(user);
```

With a callback, the caller supplies the behavior to run once the result is ready:

```java
userClient.findById(userId, user -> showProfile(user));
```

The second snippet illustrates only the API shape; `findById` does not return `User` directly. It accepts a callback and invokes it when the result arrives. The callback might be called after a network operation finishes, after an executor task completes, or immediately inside the call if the API is implemented synchronously.

A callback is not necessarily asynchronous. The word *callback* describes passing behavior into a component so it can call back; *asynchronous* describes the caller not waiting for the result along the normal call flow. The two traits frequently appear together in I/O APIs, yet are not synonymous. When using a callback API, read its contract to know whether the callback can execute immediately or always later, whether it runs once or multiple times, and which thread executes it.

### Callbacks via Functional Interfaces

Java provides built-in callback representations in `java.util.function`, such as `Consumer<T>` for an action taking one value, `BiConsumer<T, U>` for two values, `Function<T, R>` for a transformation, and `Runnable` for parameterless work. APIs can define dedicated interfaces when they need to express success, failure, or repeated events explicitly.

Example of a callback conveying success or failure:

```java
public interface ResultCallback<T> {
    void onSuccess(T value);
    void onFailure(Throwable error);
}

public interface UserClient {
    void findById(String userId, ResultCallback<User> callback);
}
```

`ResultCallback<T>` makes explicit the two terminal outcomes the caller must handle. This is clearer than accepting only `Consumer<T>` if the API can also fail. In real applications, error types may be narrowed to a domain exception or a dedicated result type depending on the API contract.

## 2. How Do Callbacks Create Inversion of Control?

When a caller invokes a synchronous function, the caller normally controls the sequence: call the function, receive the value, then invoke the next step. With a callback, the caller registers the continuation, after which the library or data source holds authority over when that continuation runs. This phenomenon is inversion of control.

```mermaid
sequenceDiagram
    participant C as Caller
    participant L as Library / I/O source
    C->>L: findById(id, callback)
    Note over C: Caller continues other work
    L->>L: Wait for response / process data
    L->>C: callback.onSuccess(user)
    Note over C: Continuation executes
```

The caller decides *what* to do when the result arrives by providing the callback. The library decides *when* the callback runs according to its contract. If the callback runs on an executor, the caller's original thread may have finished long ago. If the callback runs on an event loop, logic inside the callback must stay short and must not block that thread.

Inversion of control is not inherently bad. It allows libraries to manage I/O, threads, and result timing without forcing callers to wait. Trouble arises when an application has many interdependent callbacks without a unified structure to represent the entire workflow.

## 3. How Does an Asynchronous Callback Work?

The following example uses `ExecutorService` to illustrate a client running work on a background thread and invoking a callback. The repository is assumed to return a user or throw an exception:

```java
public final class AsyncUserClient {
    private final ExecutorService executor;
    private final UserRepository repository;

    public AsyncUserClient(ExecutorService executor,
                           UserRepository repository) {
        this.executor = executor;
        this.repository = repository;
    }

    public void findById(String userId,
                         ResultCallback<User> callback) {
        executor.execute(() -> {
            try {
                User user = repository.findById(userId);
                callback.onSuccess(user);
            } catch (Exception error) {
                callback.onFailure(error);
            }
        });
    }
}
```

The caller registers and receives the result inside the callback:

```java
userClient.findById(userId, new ResultCallback<>() {
    @Override
    public void onSuccess(User user) {
        renderProfile(user);
    }

    @Override
    public void onFailure(Throwable error) {
        showLoadError(error);
    }
});
```

In this example, `findById` returns immediately after submitting the task to the executor; the repository call and callback run later on the task's execution thread. The caller does not have a `User` object at the call site for the next statement. It must place logic depending on `User` inside the callback or bridge the result into another abstraction.

This illustrative code would need further details in a production application: defining how invalid `userId` values are handled, how a missing user is represented, how the executor is shut down, and whether the callback is allowed to throw exceptions. It also must be decided whether the API guarantees the callback is invoked at most once.

## 4. Challenge One: Fragmented Control Flow

In synchronous code, you can read top-to-bottom to see the order of steps. With callbacks, continuations reside in separate functions, possibly in other classes, running later on different threads. When a process has several dependent steps, each step registers a callback for the next.

Suppose you need to load a user profile, then load the user's orders, calculate total spending, and send a notification. With callbacks, the structure can gradually turn into:

```java
userClient.findById(userId, new ResultCallback<>() {
    @Override
    public void onSuccess(User user) {
        orderClient.findByUserId(user.id(), new ResultCallback<>() {
            @Override
            public void onSuccess(List<Order> orders) {
                reportClient.calculateTotal(orders, new ResultCallback<>() {
                    @Override
                    public void onSuccess(Money total) {
                        notificationClient.sendSummary(user, total,
                            new ResultCallback<>() {
                                @Override
                                public void onSuccess(Void ignored) {
                                    System.out.println("Notification sent");
                                }

                                @Override
                                public void onFailure(Throwable error) {
                                    logFailure(error);
                                }
                            });
                    }

                    @Override
                    public void onFailure(Throwable error) {
                        logFailure(error);
                    }
                });
            }

            @Override
            public void onFailure(Throwable error) {
                logFailure(error);
            }
        });
    }

    @Override
    public void onFailure(Throwable error) {
        logFailure(error);
    }
});
```

This is a structural example illustrating the problem; the `Void` type and client signatures depend on the specific API. With deep nesting, primary logic is pushed inward. Adding conditionals, fallback branches, or cleanup steps causes nesting depth to grow rapidly. Readers must trace across many callbacks to understand the full workflow.

This phenomenon is often called *callback hell* or the *pyramid of doom*. The core issue is that control flow and dependencies are no longer expressed in one central place. Each callback embeds both business logic and registration of the next step, making reordering or reusing a step difficult.

## 5. Challenge Two: Error Handling Does Not Follow the Caller's Stack

With synchronous calls, exceptions propagate back up the call stack to a caller capable of catching them:

```java
try {
    User user = repository.findById(userId);
    renderProfile(user);
} catch (RepositoryException error) {
    showLoadError(error);
}
```

With asynchronous callbacks, a `try/catch` around the registration call typically catches only errors thrown synchronously during registration. It cannot automatically catch exceptions occurring later on another thread:

```java
try {
    userClient.findById(userId, user -> renderProfile(user));
} catch (Exception error) {
    // Cannot automatically catch asynchronous errors occurring when the callback is invoked.
    showLoadError(error);
}
```

Therefore, a callback API needs a separate error channel such as `onFailure`, `onError`, or a result type representing both success and failure. Every nested callback level must decide which errors to forward, which to turn into fallbacks, and which should terminate the flow. If one layer forgets to invoke the error callback, upstream callers may wait forever without knowing the work failed.

Furthermore, exceptions thrown by logic inside the callback itself do not return to the original caller's stack. The library invoking the callback might catch them, log them, route them to an error handler, or let them escape the execution thread. The contract must specify how this case is handled. Never assume a `try/catch` at callback registration protects code executed later.

## 6. Challenge Three: Coordinating Multiple Tasks and Parallel Branches

A workflow may need to run two independent tasks and proceed only when both finish. With callbacks, the caller must manually count completions, store intermediate state, and handle cases where one branch fails before or after the other.

For instance, a screen needs both user profile and permissions. Two calls can run in parallel:

```java
AtomicReference<User> userResult = new AtomicReference<>();
AtomicReference<Permissions> permissionResult = new AtomicReference<>();
AtomicInteger completed = new AtomicInteger();

userClient.findById(userId, callbackFor(userResult, completed));
permissionClient.findFor(userId, callbackFor(permissionResult, completed));
```

The snippet above only sketches coordination state and is not a complete implementation. A real implementation must ensure continuation runs only once when both results arrive, handle errors from either branch, prevent race conditions when both callbacks execute concurrently, and avoid holding intermediate state indefinitely if one branch never responds. Timeouts, terminal states, and a policy for cancelling remaining branches are needed.

When managing counters or shared variables manually, common bugs include:

- Both callbacks observe an incomplete state simultaneously and both trigger the aggregation step.
- One callback fails while the other branch keeps running, doing wasted work or emitting invalid results.
- Results are written to shared variables without synchronization or thread-safety rules.
- A slow branch never completes, preventing the workflow from releasing intermediate state.
- A callback is invoked more than once, causing counters to exceed bounds or side effects to execute repeatedly.

These situations call for structured coordination mechanisms such as `CompletableFuture.allOf`, `CompletionStage`, or Reactor combinators like `Mono.zip`. Those abstractions express task relationships far more clearly than manually maintaining counters and shared mutable state.

## 7. Challenge Four: Threads, Ordering, and Shared State

A callback may be invoked on the caller's thread, an executor thread, the library's event loop, or a framework-managed thread. Unless specified by the contract, the caller should not assume where the callback runs.

This introduces several risks:

**Race conditions:** two callbacks update the same object or mutate the same business state concurrently. Without synchronization, outcomes depend on execution timing.

**Non-deterministic ordering:** when multiple tasks run concurrently, callbacks complete based on response times rather than registration order. If business logic requires ordering, you must serialize execution or attach sequence/version numbers and check them before updating.

**Reentrancy:** an API might invoke the callback synchronously during registration if the result is already cached, yet asynchronously in other cases. The callback could then run before the caller finishes initializing state right after the registration statement. If the caller holds a lock while calling the API, a synchronous callback can cause a deadlock or mutate state at an unexpected moment.

**Blocking critical threads:** if a callback runs on an event loop and executes a blocking query, `Thread.sleep`, or heavy computation, other tasks sharing that event loop are also delayed.

To reduce risk, prefer immutable data, restrict shared mutable state, use proper synchronization primitives when genuinely needed, and document contracts regarding threads, ordering, and invocation count. If work must be handed off to another executor, manage bounded executors and queues; spawning a new thread per callback is not sustainable.

## 8. Challenge Five: Cancellation and Lifecycle

A callback call often needs a way for the caller to signal that the result is no longer needed. For example, a user navigates away before an API responds, the client closes an HTTP request, or one parallel branch fails so remaining branches no longer need to run.

If an API accepts a callback without returning a cancellation handle, the caller struggles to stop work and release resources. The callback may still fire after the UI component is destroyed or the request has ended. This can cause invalid state updates, retain references longer than necessary, or trigger unwanted side effects.

A well-designed API can return a handle such as `Cancellable`, `Future`, or `AutoCloseable` so the caller can unregister or request stopping the work:

```java
public interface Cancellable {
    void cancel();
}

public interface AsyncUserClient {
    Cancellable findById(String userId, ResultCallback<User> callback);
}
```

Callers need to know what happens if `cancel()` is invoked before the callback starts, while the callback is running, or after the result has been delivered. Cancellation is usually cooperative; it does not guarantee recalling a request that already reached a server or rolling back a successful write.

For callbacks registering long-lived event listeners, lifecycle also covers registration and unregistration. Forgetting to remove a listener when a component stops leaves the source holding a reference to the component and delivering unneeded events.

## 9. Challenge Six: Callbacks Do Not Automatically Provide Backpressure

One-shot callbacks usually represent the outcome of a single operation. With repeated event callbacks, a source can push events faster than the consumer can handle them. A callback shaped like `onEvent(event)` has no built-in way for the consumer to say "send only three more items."

If a source emits 10,000 events per second while the consumer processes only 2,000 per second, the application must decide where to store the excess and when to reject or drop data. An unbounded buffer can grow the heap until the application fails. Typical options include:

- Bounding the buffer and signaling overload when full.
- Dropping old or new events if the domain allows data loss.
- Keeping only the latest value for state updates such as current temperature or location.
- Asking the source to slow down if the source API or protocol supports it.
- Adapting the callback source into a reactive publisher and applying a backpressure policy at the adapter.

Not every callback needs backpressure. Yet whenever a callback represents an event stream with variable rates, you need explicit policies for queuing, memory, ordering, and data loss. Reactive Streams standardizes demand between publisher and subscriber; raw callbacks do not provide this contract.

## 10. Reducing Nested Callbacks

Callbacks suit a single small operation, a listener, or a simple integration API. When workflows span multiple steps, you can choose an abstraction representing asynchronous results to compose steps more linearly.

### Using CompletableFuture

`CompletableFuture<T>` represents a single result available in the future and offers composition operations such as `thenApply`, `thenCompose`, `thenCombine`, `allOf`, and error handling. A legacy callback API can be bridged into a future at the integration boundary:

```java
CompletableFuture<User> findUser(String userId) {
    CompletableFuture<User> future = new CompletableFuture<>();

    legacyClient.findById(userId, new ResultCallback<>() {
        @Override
        public void onSuccess(User user) {
            future.complete(user);
        }

        @Override
        public void onFailure(Throwable error) {
            future.completeExceptionally(error);
        }
    });

    return future;
}
```

After bridging, dependent steps can be composed:

```java
CompletableFuture<Summary> summary = findUser(userId)
    .thenCompose(user -> findOrders(user.id())
        .thenApply(orders -> new Summary(user, orders)))
    .exceptionally(error -> fallbackSummary(error));
```

`thenCompose` chains another asynchronous step without creating `CompletableFuture<CompletableFuture<T>>`. `thenCombine` can join two independent futures. Pick an appropriate executor for async variants and understand where continuation callbacks run; a future alone does not guarantee operations are non-blocking if inner functions block.

### Using Reactor When Streams and Backpressure Are Needed

In this module, Reactor provides `Mono` and `Flux` to represent a single result or a multi-item stream, compose operators, control demand, and manage error/cancellation signals. A single-shot callback can be wrapped into `Mono` at the integration boundary; multi-shot callbacks can be wrapped into `Flux` if the adapter handles lifecycle and overflow policies properly.

Example wrapping a callback API into a `Mono` using `Mono.create`:

```java
Mono<User> findUserReactive(String userId) {
    return Mono.create(sink -> {
        Cancellable request = legacyClient.findById(userId,
            new ResultCallback<>() {
                @Override
                public void onSuccess(User user) {
                    sink.success(user);
                }

                @Override
                public void onFailure(Throwable error) {
                    sink.error(error);
                }
            });

        sink.onCancel(request::cancel);
    });
}
```

This is an illustrative pattern assuming `legacyClient` returns `Cancellable` and the callback produces at most one terminal outcome. An adapter must ensure multiple terminal signals are not emitted, handle cases where the API calls the callback synchronously before `findById` returns the handle, and resolve races between callback completion and cancellation. If a source invokes the callback multiple times, use a suitable abstraction such as `Flux.create` or `Flux.push` and define backpressure, buffering, and listener-disposal policies. Wrapping a callback in a publisher does not automatically make the underlying source demand-aware.

Bridging to `Mono`/`Flux` enables downstream pipelines to compose with `map`, `flatMap`, `zip`, `onErrorResume`, `timeout`, and other operators. Callers can keep control flow inside one pipeline rather than nesting callbacks, while reactive frameworks can manage subscriptions alongside request lifecycles.

## 11. When Should You Use Callbacks Directly?

Callbacks remain a sensible tool when behavior is simple and the contract is clear. Examples include registering a button listener, receiving a single completion notification from a library, or integrating with a legacy API that only exposes callbacks. A simple callback typically incurs less overhead and is easier to understand than bringing an entire reactive framework into a minor operation.

Consider a composable abstraction when:

- Multiple asynchronous steps depend on one another.
- Multiple parallel branches must run and merge results.
- Errors must propagate across layers under a consistent policy.
- Timeouts, retries, cancellation, or concurrency limits are required.
- A source emits multiple elements and consumers need backpressure.
- Ordering and timing across the entire pipeline must be tested.

Choose `CompletableFuture` when the problem primarily involves a single result or a few asynchronous tasks to combine. Choose `Mono`/`Flux` when you need a data-stream model, multiple items, demand/backpressure, and Reactor operators. You can keep callbacks at the adapter boundary and transition to the right abstraction inside the application.

## 12. Testing Callback-Based Code

Testing callbacks requires verifying that the callback is invoked at the right time, the right number of times, and with the expected result or error. Do not use `Thread.sleep` hoping work has finished, as tests become flaky under varying machine speeds or system load.

For a simple asynchronous callback, `CountDownLatch` can provide a bounded wait in tests:

```java
CountDownLatch completed = new CountDownLatch(1);
AtomicReference<User> result = new AtomicReference<>();
AtomicReference<Throwable> failure = new AtomicReference<>();

userClient.findById("u-42", new ResultCallback<>() {
    @Override
    public void onSuccess(User user) {
        result.set(user);
        completed.countDown();
    }

    @Override
    public void onFailure(Throwable error) {
        failure.set(error);
        completed.countDown();
    }
});

assertTrue(completed.await(2, TimeUnit.SECONDS));
assertNull(failure.get());
assertEquals("u-42", result.get().id());
```

The snippet assumes a test framework and domain types are declared. The timeout in `await` ensures the test fails clearly if the callback is never invoked. Such waiting is only for test threads; never use a latch to block an event loop or request-serving thread in production code.

Beyond the happy path, test error callbacks, absence of duplicate invocations, no invocations after cancellation if required by contract, ordering across multiple events, and behavior when the callback runs synchronously or on another thread. Fake clients can be used to emit results and errors deterministically in desired orders rather than relying on real networks or wall-clock timing.

## 13. Checklist for Designing a Callback API

Before using or publishing a callback API, clarify the following questions:

| Question | What to Specify |
| --- | --- |
| When is the callback invoked? | Synchronously within the call or asynchronously later? |
| Which thread runs the callback? | Caller thread, executor, event loop, or framework-managed thread? |
| How many times is the callback called? | Once upon completion or multiple times for an event stream? |
| How are errors represented? | Error callback, exception, result type, or a separate channel? |
| Can the callback throw exceptions? | Who catches and handles exceptions thrown inside the callback? |
| Is ordering guaranteed? | Do events preserve emission order or completion order? |
| Can it be cancelled? | What handle does the caller receive and how far does cancellation reach? |
| What if the consumer is slow? | Demand control, bounded buffer, drop policy, or overload signaling? |
| Who owns resources? | Who closes executors, removes listeners, and releases connections? |
| Can it be tested in isolation? | Can success, error, timeout, cancellation, and duplicate callbacks be simulated? |

## 14. Common Pitfalls

- **Assuming callbacks are always asynchronous:** an API may invoke a callback immediately inside the call if data is ready. Read and test the invocation-timing contract.
- **Using `try/catch` around registration to catch all errors:** exceptions occurring later on another thread must be routed through the callback's error channel.
- **Forgetting to handle error branches:** a workflow may never finish or silently drop failures if a layer fails to forward errors.
- **Nesting callbacks for every step:** deep nesting scatters control flow and error policies; consider `CompletableFuture` or Reactor for composition.
- **Sharing unsynchronized mutable variables:** concurrent callbacks can introduce race conditions and corrupted state updates.
- **Leaving invocation count undefined:** a completion callback invoked multiple times can repeat side effects.
- **Lacking cancellation or listener-removal mechanisms:** background work and references may outlive the caller's interest in the result.
- **Letting callbacks block an event loop:** a blocking call inside a callback can delay many unrelated requests.
- **Leaving event-stream queues unbounded:** continuous push callbacks can exhaust memory when the consumer lags.

Callbacks are an important foundation for many asynchronous APIs and a common integration style in Java libraries. When a workflow has a single step, callbacks can be simple and effective. When workflows involve multiple steps, parallel branches, errors, timeouts, cancellation, or variable-rate event streams, coordinating callbacks manually drives complexity up sharply. Understanding inversion of control and these limitations helps pick the right abstraction: keep callbacks at integration boundaries, use `CompletableFuture` for coordinating single results, and use `Mono`/`Flux` when composing data streams with the Reactive Streams backpressure contract.
