# Errors During Cleanup and Their Relationship to Business Errors

A reactive operation can fail while using a resource, such as querying a database, reading a file, or calling an external service. After the operation finishes, the application must still close the connection, return a buffer to a pool, or release the resource. The cleanup step itself can also fail. When both the primary operation and cleanup raise errors, the pipeline needs a clear rule to preserve the important cause and avoid losing diagnostic information.

This lesson belongs to the **Resource Management** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches thinking in asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice **Mono**, **Flux**, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. In Project Reactor, **using**, **usingWhen**, and **doFinally** play distinct roles in managing resources and handling errors upon subscription termination.

## Two Operations Can Fail Together

Consider updating an order inside a transaction:

1. The application acquires a connection and begins a transaction.
2. The update statement fails due to a data constraint violation.
3. The application rolls back the transaction and closes the connection.
4. Rolling back or closing the connection may also fail, for example due to a lost network connection.

At this point there are at least two errors:

- **Business or primary operation error:** the reason the work did not complete, such as **OrderUpdateException** or a database constraint error.
- **Cleanup error:** an error occurring during rollback, connection closing, or resource release.

If only the cleanup error is propagated downstream, the caller may no longer see why the original operation failed. If only the business error is kept and the cleanup error is ignored, the system may hide a connection or resource leak. A solid error contract must specify which error is primary, which is supplemental information, and how both are observed.

## Relationship Between Primary and Cleanup Errors in Java

Java's try-with-resources has a specific rule when both the body and resource closing throw exceptions. The exception from the body is kept as the primary error; the exception thrown while closing the resource is added to the **suppressed exceptions** list of the primary error.

~~~java
try (Connection connection = dataSource.getConnection()) {
    updateOrder(connection);
}
~~~

If **updateOrder** throws **OrderUpdateException** and **connection.close()** also fails, the exception thrown remains **OrderUpdateException**. The connection-closing error can be accessed via **getSuppressed()**:

~~~java
try {
    updateOrderWithResource();
} catch (OrderUpdateException error) {
    for (Throwable cleanupError : error.getSuppressed()) {
        logger.warn("Resource cleanup failed", cleanupError);
    }
}
~~~

This rule keeps the business failure in the primary position while not losing the resource-closing error. However, this is the behavior of Java's try-with-resources. When moving to Reactor, do not assume every resource-management API automatically applies this exact suppressed-exception rule. You must understand each API's policy and define it explicitly when needed.

## Managing Synchronous Resources with using

**Mono.using** and **Flux.using** bind the lifecycle of a synchronous resource to a subscription:

~~~java
Mono<Order> order = Mono.using(
    () -> resourceFactory.open(),
    resource -> orderRepository.load(resource, orderId),
    Resource::close,
    true
);
~~~

The three functions have distinct responsibilities:

1. Resource supplier creates or opens the resource upon subscription.
2. Source factory uses the resource and returns a **Mono** or **Flux**.
3. Resource cleanup releases the resource when usage ends or is cancelled.

The last parameter **true** requests eager cleanup: clean up before forwarding the terminal signal downstream. In this mode, if cleanup throws an exception, the cleanup error can replace the original terminal signal. This means the error from the primary operation may no longer be the direct exception that downstream receives.

You can pass **false** to use non-eager mode:

~~~java
Mono<Order> order = Mono.using(
    () -> resourceFactory.open(),
    resource -> orderRepository.load(resource, orderId),
    Resource::close,
    false
);
~~~

In non-eager mode, the source's terminal signal is forwarded first, and cleanup runs afterward. Because downstream has already received the terminal signal, an error arising later during cleanup cannot replace the already-sent signal; the cleanup error may be routed by Reactor to its dropped-error handler. This approach is unsuitable if the application needs to inform callers that closing the resource failed.

For operationally significant cleanup, choose eager mode and define clearly how errors are combined. Do not pick non-eager mode just to avoid seeing cleanup errors; record those errors with an appropriate observation mechanism if policy truly requires the business signal to be delivered first.

## When Synchronous Cleanup Fails

Suppose the primary operation emits **OrderUpdateException**, while **Resource.close()** throws **ResourceCloseException**. With **using** in eager mode, cleanup executes before the terminal signal, so the cleanup error may become the downstream error. If the application needs to keep the business error as the primary error, wrap or combine the two errors according to the chosen policy instead of expecting **using** to create suppressed exceptions automatically.

An exception type can represent both:

~~~java
public final class ResourceCleanupException extends RuntimeException {
    public ResourceCleanupException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

If you decide to prioritize the cleanup error, you can keep the primary operation error as suppressed:

~~~java
RuntimeException cleanupError =
    new ResourceCleanupException("Unable to close resource", closeFailure);

cleanupError.addSuppressed(operationError);
~~~

If business rules require the primary operation error to remain the primary error, add the cleanup error as suppressed:

~~~java
operationError.addSuppressed(cleanupError);
~~~

The two representations carry different meanings. Choose the primary error according to the question the calling layer needs answered: "Why did the operation fail?" or "Why could the resource not be released?". Whichever you choose, keep both exception objects so diagnosis remains possible.

Never add the same exception object as suppressed to itself; Java throws **IllegalArgumentException** on self-suppression. When combining errors dynamically, check exception identity before calling **addSuppressed**.

## Managing Asynchronous Resources with usingWhen

Some resources must be released via asynchronous operations, such as reactive transactions, sessions, or connections whose APIs return a **Publisher**. Using **using** is insufficient here because synchronous cleanup cannot await a Publisher's completion. **Mono.usingWhen** and **Flux.usingWhen** let you define separate asynchronous cleanup for three situations: completion, error, and cancellation.

~~~java
Mono<Order> order = Mono.usingWhen(
    connectionFactory.create(),
    connection -> orderRepository.load(connection, orderId),
    connection -> connection.commitAndClose(),
    (connection, operationError) -> connection.rollbackAndClose(),
    connection -> connection.rollbackAndClose()
);
~~~

The corresponding cleanup branches:

| Situation of the resource-using Publisher | Cleanup function | Typical purpose |
|---|---|---|
| Normal completion | **asyncComplete** | Commit transaction and close connection |
| Error termination | **asyncError** | Roll back transaction and close connection |
| Subscription cancellation | **asyncCancel** | Cancel or roll back in-progress operation and release connection |

**usingWhen** waits for the corresponding cleanup Publisher to finish before emitting the terminal signal for complete or error cases. Because cleanup is part of the termination path, an error in the cleanup Publisher also affects the final outcome. If cleanup on completion fails, downstream receives the cleanup error instead of **onComplete**. If cleanup on error handling fails, the cleanup error can become the final error; explicitly preserve the initial operation error if that error should take priority.

With cancellation, downstream has actively cancelled and no longer receives terminal signals. Cleanup must still execute, but errors occurring in this cleanup branch cannot be sent back as **onError** to the cancelled Subscriber. Observe cleanup errors via logs, metrics, or operational alerting mechanisms.

## Keeping the Business Error Primary When Asynchronous Cleanup Fails

If policy requires preserving the primary operation error and attaching a rollback error as suppressed, you can handle the cleanup error right inside **asyncError**:

~~~java
Mono<Order> order = Mono.usingWhen(
    connectionFactory.create(),
    connection -> orderRepository.update(connection, orderId),
    connection -> connection.commitAndClose(),
    (connection, operationError) ->
        connection.rollbackAndClose()
            .onErrorResume(cleanupError -> {
                if (cleanupError != operationError) {
                    operationError.addSuppressed(cleanupError);
                }
                return Mono.empty();
            }),
    connection -> connection.rollbackAndClose()
);
~~~

In this example:

1. If the operation succeeds, the **asyncComplete** branch commits and closes the resource. If cleanup succeeds, the result is emitted normally; if cleanup fails, the cleanup error is emitted downstream.
2. If the operation fails, the **asyncError** branch attempts to roll back and close the resource.
3. If cleanup in the error branch also fails, the cleanup error is attached to **operationError** via **addSuppressed**, and then the cleanup Publisher completes normally so **usingWhen** propagates the primary operation error downstream.
4. If cancelled, the **asyncCancel** branch runs cleanup; add separate error observation because the Subscriber has already cancelled.

This is a business-error-first policy. In real applications, separate rollback and close into controlled steps so a rollback failure does not prevent attempting to close the connection. If both rollback and close can fail, collect both errors, choose the primary error, and attach the remaining errors as suppressed following the same principle.

## doFinally Does Not Replace Resource-Management Mechanisms

**doFinally** is invoked when the pipeline terminates via complete, error, or cancel. It is suitable for recording metrics, releasing lightweight observation state, or logging the termination cause:

~~~java
Mono<Order> order = orderRepository.load(orderId)
    .doFinally(signalType ->
        metrics.recordOrderPipelineTermination(signalType)
    );
~~~

The **doFinally** callback runs after the terminal signal has already been forwarded downstream. Therefore, it cannot delay the signal to wait for asynchronous cleanup, nor can it replace **onComplete** or **onError** with a cleanup error. If the callback throws an exception, that error does not become a business error of the pipeline; it is handled as an error raised in a side-effect hook.

For resources that must be released reliably, use **using** or **usingWhen**. Use **doFinally** to observe **SignalType.CANCEL**, **SignalType.ON_ERROR**, and **SignalType.ON_COMPLETE**, not as the sole place to close connections or transactions.

## Testing Error Precedence with StepVerifier

Tests should cover both the case where the primary operation succeeds but cleanup fails and the case where both fail. The example below uses a simple resource whose cleanup throws an error:

~~~java
RuntimeException cleanupFailure =
    new IllegalStateException("close failed");

Mono<String> source = Mono.using(
    TestResource::new,
    resource -> Mono.just("saved"),
    resource -> {
        throw cleanupFailure;
    },
    true
);

StepVerifier.create(source)
    .expectNext("saved")
    .expectErrorSatisfies(error ->
        assertSame(cleanupFailure, error)
    )
    .verify();
~~~

With eager cleanup, the primary operation produces a value, but cleanup fails before the completion signal is sent downstream. The test confirms that the cleanup error becomes the downstream error.

To verify the policy of preserving the business error and attaching the cleanup error as suppressed, you can test the error-combining function separately:

~~~java
RuntimeException operationFailure =
    new IllegalStateException("update failed");
RuntimeException cleanupFailure =
    new IllegalStateException("rollback failed");

Mono<String> source = Mono.<String>error(operationFailure)
    .onErrorResume(error -> {
        if (cleanupFailure != error) {
            error.addSuppressed(cleanupFailure);
        }
        return Mono.error(error);
    });

StepVerifier.create(source)
    .expectErrorSatisfies(error -> {
        assertSame(operationFailure, error);
        assertEquals(1, error.getSuppressed().length);
        assertSame(cleanupFailure, error.getSuppressed()[0]);
    })
    .verify();
~~~

The second example verifies the error-combination policy: the primary operation error is preserved and the cleanup error is added to suppressed. In a pipeline using **usingWhen**, place similar logic inside the **asyncError** branch as shown in the previous example.

You can test cancellation cleanup using a flag:

~~~java
AtomicBoolean released = new AtomicBoolean();

Mono<String> source = Mono.usingWhen(
    Mono.just(new TestResource()),
    resource -> Mono.<String>never(),
    resource -> Mono.fromRunnable(() -> released.set(true)),
    (resource, error) -> Mono.fromRunnable(() -> released.set(true)),
    resource -> Mono.fromRunnable(() -> released.set(true))
);

StepVerifier.create(source)
    .thenCancel()
    .verify();

assertTrue(released.get());
~~~

This test confirms that cancellation triggers the dedicated cleanup branch. If cleanup can fail, also test that the failure is recorded through metrics or logs according to operational policy.

## Common Mistakes

| Practice | Consequence | Resolution |
|---|---|---|
| Assuming cleanup cannot fail | Missed connection leaks or resource release failures | Model cleanup as an operation that can emit errors |
| Using **using** for asynchronous cleanup | Does not wait for the cleanup Publisher to complete | Use **usingWhen** |
| Using eager cleanup without specifying which error takes precedence | Cleanup error may obscure the operation error | Design a clear cause/suppressed policy |
| Using non-eager cleanup to ignore errors | Cleanup errors may be dropped after the terminal signal | Observe errors or use eager cleanup when reporting errors is needed |
| Using **doFinally** to close critical resources | Does not await cleanup and cannot alter terminal signals | Use **using** or **usingWhen** |
| Skipping cleanup on cancel | Resources may stay held after the Subscriber stops waiting | Define the **asyncCancel** branch and test cancellation |
| Keeping only the cleanup error or only the business error | Loses part of the diagnostic information | Choose a primary error and store the remaining one as suppressed |

## Design Principles

When designing a resource lifecycle for a reactive pipeline, determine:

1. Is the resource released by a synchronous API or an asynchronous Publisher?
2. How must cleanup run on complete, error, and cancel?
3. If both the primary operation and cleanup fail, which error is primary under the business contract?
4. Is the secondary error stored in **cause**, **suppressed**, or a separate operational record?
5. If cleanup on cancel fails, how does the system observe the incident when downstream no longer receives signals?
6. Do tests cover success, operation error, cleanup error, and cancellation?

Resource management in reactive code does not stop at calling **close()** or **rollback()**. Cleanup is part of the subscription lifecycle and can directly affect the terminal signal. By choosing **using** or **usingWhen** properly, defining clear error precedence, and testing all cleanup branches, the pipeline preserves both business context and the diagnostics needed for incident resolution.
