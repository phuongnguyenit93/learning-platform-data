# Distinguishing Stopping an Observation from Closing a Scope

In Micrometer Observation, `Observation` and `Scope` have two distinct lifecycles. `Observation` represents an observable activity, such as handling a request or a use case. `Scope` makes that Observation the current context in the execution flow so inner code can find the active observation and link child activities.

Therefore, calling `Observation.stop()` and calling `Scope.close()` do not substitute for each other. `stop()` ends the observed activity and notifies `ObservationHandler` instances. `close()` ends attaching the observation to the current execution context while restoring the previous context. An operation usually requires both, in the right order.

## 1. Observation and Scope Solve Two Different Problems

| Component | Role | Start | End |
| --- | --- | --- | --- |
| `Observation` | Lifecycle of an observed operation; holds name, context, key-values, and error state | `start()` | `stop()` |
| `Observation.Scope` | Makes the Observation the current context in running code | `openScope()` | `close()` |

`Observation` is the measurement subject. It can be processed by handlers to create Timers, update metrics, or create tracing spans. `Scope` manages which observation is currently active in the execution context, typically `ThreadLocal`-based in imperative code.

You can visualize this as:

~~~mermaid
flowchart TD
    A["Observation created"] --> B["observation.start()"]
    B --> C["observation.openScope()"]
    C --> D["Code runs inside Observation context"]
    D --> E["scope.close()"]
    E --> F["Previous context restored"]
    F --> G["observation.stop()"]
    G --> H["Handlers finalize Observation"]
~~~

A scope can close while the Observation is still running. This is useful when an asynchronous operation temporarily leaves the current execution thread without having completed yet. Conversely, an Observation can be started and stopped without opening a Scope if there is no need to set it as the current observation for nested code.

## 2. Observation.start() and Observation.stop()

`Observation` manages the lifecycle of a single observation:

- `start()` marks the operation as started and invokes corresponding handlers.
- `error(Throwable)` records an error of the operation so handlers can process it.
- `stop()` ends the operation and invokes the completion stage of handlers.

Handlers can use this lifecycle to record duration, execution count, error status, or tracing spans. For metrics, timers are typically finalized at the `stop` stage. For tracing, spans are finished when the Observation stops.

Example creating an Observation:

~~~java
Observation observation = Observation.createNotStarted(
    "business.checkout",
    observationRegistry
);

observation
    .lowCardinalityKeyValue("channel", "web")
    .start();
~~~

The observation name and low-cardinality key-values describe the operation. Do not use order IDs, request IDs, or unique identifying data as low-cardinality tags. If tracing-only data needs to be added, choose high-cardinality key-values according to system and backend policies.

An Observation must be stopped when the operation ends, including on exception. Never leave a started Observation abandoned, because the corresponding timer or span may remain unfinished.

## 3. Scope.openScope() and Scope.close()

`openScope()` sets the Observation as the current observation in the current execution context. Components running inside the scope can obtain the current context to create child observations, link tracing, or read metadata.

`close()` ends that context scope and restores the previous observation. If a parent scope is active, closing the child scope restores the parent as the current observation.

A scope does not end the operation. It only ends activating the context in the current execution block.

Example:

~~~java
observation.start();

try (Observation.Scope scope = observation.openScope()) {
    // Inner calls can see the current observation.
    checkoutService.execute(command);
}

observation.stop();
~~~

Try-with-resources ensures the scope is closed whether code exits normally or throws an exception. After the scope closes, the observation has not automatically stopped; `stop()` still needs to be called.

## 4. The Right Order: Close Scope First, Stop Observation Afterward

In a synchronous operation, the standard order is:

1. Create the Observation.
2. Call `start()`.
3. Open the Scope.
4. Execute the operation's code.
5. Record an error if one occurs while the Scope is still open.
6. Close the Scope.
7. Call `stop()`.

Complete example:

~~~java
public CheckoutResult checkout(CheckoutCommand command) {
    Observation observation = Observation.createNotStarted(
        "business.checkout",
        observationRegistry
    ).lowCardinalityKeyValue("channel", command.channel());

    observation.start();

    try (Observation.Scope scope = observation.openScope()) {
        try {
            return checkoutService.execute(command);
        } catch (RuntimeException error) {
            observation.error(error);
            throw error;
        }
    } finally {
        observation.stop();
    }
}
~~~

The inner `catch` block runs while the Scope is still open, so `error()` is recorded in the operation's context. When the try-with-resources block exits, Java closes the Scope; then `finally` calls `stop()` to complete the Observation.

Do not rely on `stop()` to close the Scope automatically. If the Scope remains open after the operation ends, the current context can continue pointing to a stopped Observation and affect subsequent code running on the same thread.

## 5. What Happens If Only Scope Is Closed?

Example:

~~~java
observation.start();

try (Observation.Scope scope = observation.openScope()) {
    doWork();
}
// Forgot observation.stop()
~~~

The Scope was closed, so the current context is restored. However, the Observation is not finished yet. Handlers waiting for the `stop` event may fail to record the full duration or fail to end the tracing span.

This is an Observation lifecycle leak. It can cause the count of open operations to climb, spans to remain unfinished, or metrics not to update as expected.

Always have a single owner responsible for `stop()`, typically `finally` or the operation's terminal callback.

## 6. What Happens If Only Observation Is Stopped?

Incorrect example:

~~~java
observation.start();
Observation.Scope scope = observation.openScope();

try {
    doWork();
} finally {
    observation.stop();
    // Forgot scope.close()
}
~~~

The Observation has ended, yet the Scope is still open. The current context has not been restored. Subsequent calls on the thread can see the stale context, create incorrect parent-child relationships, or leak metadata from the previous operation.

Fix:

~~~java
observation.start();

try (Observation.Scope scope = observation.openScope()) {
    doWork();
} finally {
    observation.stop();
}
~~~

The Scope closes before `stop()` is called. The two operations have separate owners and purposes, so ensure both are executed.

## 7. Nested Scopes and LIFO Order

Within a request, there can be a parent Observation and multiple child Observations. When opening nested scopes, close them in reverse order of opening: the scope opened later closes first.

~~~java
Observation parent = Observation.createNotStarted(
    "business.checkout",
    observationRegistry
).start();

try (Observation.Scope parentScope = parent.openScope()) {
    Observation child = Observation.createNotStarted(
        "inventory.reserve",
        observationRegistry
    ).start();

    try (Observation.Scope childScope = child.openScope()) {
        inventoryService.reserve(command.items());
    } finally {
        child.stop();
    }
} finally {
    parent.stop();
}
~~~

Sequence:

1. Parent starts and opens parent scope.
2. Child starts and opens child scope.
3. Child scope closes; current context returns to parent.
4. Child stops.
5. Parent scope closes; current context returns to the context prior to parent.
6. Parent stops.

Closing out of order can restore the wrong context or break nested relationships. Use try-with-resources for each Scope and do not store scopes to close at a location with an unclear owner.

## 8. Is a Scope Needed for Every Observation?

No. If you only need to measure an independent operation and do not need to set it as the current context for inner code, you can simply start and stop:

~~~java
Observation observation = Observation.createNotStarted(
    "batch.reconcile",
    observationRegistry
).start();

try {
    reconciler.run();
} catch (RuntimeException error) {
    observation.error(error);
    throw error;
} finally {
    observation.stop();
}
~~~

Not opening a Scope does not mean the Observation does not work. Handlers still receive the start/error/stop lifecycle. A Scope is only needed when you want to propagate or access the current observation within the running code block.

Conversely, merely opening a Scope without an already-started Observation is not a substitute for the lifecycle. Create and start the Observation first, and only then open the Scope.

## 9. Scope and ObservationHandler

`ObservationHandler` receives callbacks at different lifecycle milestones. Commonly relevant callbacks include:

| Callback | Meaning |
| --- | --- |
| `onStart` | Observation starts |
| `onError` | Observation records an error |
| `onScopeOpened` | Observation's Scope is opened |
| `onScopeClosed` | Scope is closed |
| `onStop` | Observation ends |

`onScopeOpened`/`onScopeClosed` reflect activating and restoring the context. `onStart`/`onStop` reflect the operation's lifecycle. Do not conflate these two pairs of callbacks.

A handler can create a span when an Observation starts and end the span when the Observation stops. A Scope can activate that span as the current span in code running inside. When the Scope closes, the previous current span is restored; the span still exists until the Observation is stopped.

For a metrics handler, operation duration is usually tied to start/stop. Closing a Scope early does not mean the Timer has finished. For a tracing handler, closing a Scope does not mean the span has ended.

## 10. Observation Context and ThreadLocal

In imperative execution, Scope usually attaches the current observation to the thread-bound context. This allows nested code to create child observations without manually passing the parent through every method.

Relationship example:

~~~text
Thread A
  parent Observation
    open parent Scope
      child Observation
        open child Scope
        close child Scope
      stop child
    close parent Scope
  stop parent
~~~

A Scope must be closed in the exact execution context where it was opened. Under normal `ThreadLocal` mechanisms, do not pass a `Scope` object to another thread to close. Doing so can corrupt the `ThreadLocal` restoration on the current thread and leave stale context on the thread that opened the scope.

When using executors, callbacks, or thread pools, do not assume the current observation automatically follows the task. Use a context propagation mechanism compatible with Micrometer and the framework in use, or open a new Scope on the target thread when continuing the same Observation and close it right on that thread.

## 11. Observation in Asynchronous Processing

An Observation's lifecycle can outlive the Scope on the task-submitting thread. For example, a request submits async work and waits for a future to complete. The Scope only needs to open around the submission block; the Observation can keep running until the future completes.

~~~java
public CompletableFuture<Report> generate(ReportCommand command) {
    Observation observation = Observation.createNotStarted(
        "business.report.generate",
        observationRegistry
    ).start();

    CompletableFuture<Report> future;
    try (Observation.Scope scope = observation.openScope()) {
        future = reportClient.generateAsync(command);
    } catch (RuntimeException error) {
        observation.error(error);
        observation.stop();
        throw error;
    }

    return future.whenComplete((report, error) -> {
        if (error != null) {
            observation.error(error);
        }
        observation.stop();
    });
}
~~~

In the example:

- The Observation starts before submitting work.
- The Scope is opened on the calling thread and closed immediately after submission.
- The Observation remains alive while the future is running.
- When the future completes, any error is recorded and the Observation is stopped.

If the completion callback needs the current observation to create a child observation or write log/tracing context, you can open a new Scope inside the callback and close it right in that callback. Do not keep the submitting thread's Scope to close from the completion thread.

### Opening a Scope on the Callback Thread

~~~java
return future.whenComplete((report, error) -> {
    try (Observation.Scope callbackScope = observation.openScope()) {
        if (error != null) {
            observation.error(error);
        }
        auditCompletion(report, error);
    } catch (RuntimeException callbackError) {
        observation.error(callbackError);
        throw callbackError;
    } finally {
        observation.stop();
    }
});
~~~

The callback scope is created and closed on the same thread running the callback. After the scope closes, `finally` stops the Observation. If the callback runs on a different executor, context propagation and thread-safety when sharing the Observation's context must be considered according to the specific integration.

## 12. Reactive Pipelines and Context Propagation

In Reactor, execution can switch threads and is not permanently pinned to one `ThreadLocal`. Manually opening a Scope on the publisher-creating thread does not guarantee the observation context will be present on the thread executing subsequent signals.

For reactive pipelines:

- Use framework-provided Observation/Reactor integrations where appropriate.
- Ensure context is propagated via Reactor Context or configured Micrometer Context Propagation mechanisms.
- Do not keep an imperative Scope open for the entire duration an incomplete publisher is active.
- Let terminal signals finish the Observation exactly once.
- Handle `cancel` and `error` as distinct termination paths.

Example illustrating the principle: the Observation is created per subscription, while the lifecycle ends on the terminal signal:

~~~java
return Mono.defer(() -> {
    Observation observation = Observation.createNotStarted(
        "business.search",
        observationRegistry
    ).start();

    return Mono.defer(() -> searchService.search(command))
        .doOnError(observation::error)
        .doFinally(signal -> observation.stop());
});
~~~

`Mono.defer` creates a new Observation for each subscription. `doFinally` is invoked when the publisher completes, errors, or is cancelled. This example only illustrates the lifecycle; if inner operators need the current observation, you must configure context propagation or use Reactor-specific Observation instrumentation instead of assuming `ThreadLocal` follows signals automatically.

## 13. Using Scope to Create Parent-Child Relationships

While a parent scope is open, child Observations created within that code block can recognize the current context and link to the parent through appropriate observation conventions/handlers.

~~~java
Observation parent = Observation.createNotStarted(
    "business.checkout",
    observationRegistry
).start();

try (Observation.Scope parentScope = parent.openScope()) {
    inventoryService.reserve(command.items());
    paymentService.authorize(command.payment());
} finally {
    parent.stop();
}
~~~

If the inventory or payment service creates its own Observation, the parent's scope supplies the current context so the tracing integration builds the nested relationship. If the parent scope is closed too early, child observations created afterward may no longer see the parent context.

Scope does not replace passing business data. It only provides the observation context for instrumentation. Parameters such as order ID, command, or transaction still must be passed through business APIs according to normal design.

## 14. Common Lifecycle Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Closing Scope yet forgetting to stop Observation | Handlers miss completion stage; Timer/span may remain unfinished | Call `stop` in `finally` or terminal callback |
| Stopping Observation yet forgetting to close Scope | Current context can leak on the thread | Use try-with-resources for Scope |
| Calling `stop` before Scope closes | Context of stopped Observation may stay current for remaining code | Close Scope first, stop afterward |
| Closing scopes out of LIFO order | Wrong parent/current context restored | Close nested scopes in reverse order |
| Closing Scope on another thread | Can corrupt thread-bound context | Close on the scope-opening thread or open a new scope on target thread |
| Keeping Scope open across async wait time | Holds context on submitting thread and pollutes thread pool context | Close scope after submit, keep Observation until terminal event |
| Opening Scope without starting Observation | Incorrect lifecycle and handlers miss expected start | Start first, then `openScope` |
| Calling `stop` multiple times from multiple callbacks | Handlers may receive duplicate completion lifecycles or throw errors | Choose a single owner/terminal path |
| Catching error after already stopping | Handlers miss error state before completion | Call `error` before `stop` |

## 15. Testing the Difference Between Scope and Observation

You can attach a test `ObservationHandler` to record the callback sequence. The example below focuses on lifecycle events:

~~~java
List<String> events = new ArrayList<>();

ObservationHandler<Observation.Context> handler =
    new ObservationHandler<>() {
        @Override
        public boolean supportsContext(Observation.Context context) {
            return true;
        }

        @Override
        public void onStart(Observation.Context context) {
            events.add("start");
        }

        @Override
        public void onScopeOpened(Observation.Context context) {
            events.add("scope-open");
        }

        @Override
        public void onScopeClosed(Observation.Context context) {
            events.add("scope-close");
        }

        @Override
        public void onStop(Observation.Context context) {
            events.add("stop");
        }
    };

ObservationRegistry registry = ObservationRegistry.create();
registry.observationConfig().observationHandler(handler);

Observation observation = Observation.createNotStarted(
    "demo.operation",
    registry
).start();

try (Observation.Scope scope = observation.openScope()) {
    // Perform work.
}
observation.stop();
~~~

With the corresponding handler implementation, the expected sequence is:

~~~text
start
scope-open
scope-close
stop
~~~

Tests should cover additional scenarios:

- Not opening a Scope while still starting and stopping the Observation.
- Throwing an exception inside a Scope, verifying `error` is recorded before `stop`.
- Nesting parent/child and verifying LIFO `scope-close`.
- Scope closed when an async callback completes on the target thread.
- Cancelling a reactive publisher and verifying the Observation is still stopped.
- No second terminal callback stopping the same Observation again.

Scope callbacks and Observation callbacks must be tested separately. Merely asserting that a Timer was recorded does not prove that the Scope was closed and the current context was restored.

## 16. Workflow for Choosing the Right Lifecycle

When instrumenting an operation:

1. Create the Observation from `ObservationRegistry`.
2. Attach a name and key-values with appropriate cardinality.
3. Call `start()` exactly once.
4. Open a Scope only if inner code needs the current observation or context propagation.
5. Close each Scope exactly once, in the right execution context and in LIFO order.
6. Call `error(Throwable)` before `stop()` when the operation fails.
7. Call `stop()` exactly once when the logical operation truly finishes.
8. For async, do not keep a Scope open on the submitting thread while waiting; keep the Observation until completion and open a separate scope on the callback thread if needed.
9. For Reactor, rely on Reactor Context/context propagation and terminal signals, not raw `ThreadLocal`.
10. Test `start`/`stop` and `scope` `open`/`close` lifecycles separately.

`Observation.stop()` ends the observed operation and triggers handler completion. `Scope.close()` only ends attaching the Observation to the current execution context and restores the previous context. Closing a Scope without stopping leaves the Observation unfinished; stopping without closing a Scope can leak context. Managing the two lifecycles separately, in the right order, ensures metrics, tracing, and nested observations accurately reflect the execution flow.
