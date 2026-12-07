# Observation.Scope and Closing Scopes Within the Proper Lifecycle

`Observation.Scope` defines the region of code during which an Observation is considered current on the executing thread. When a scope is opened, `ObservationHandler` instances can place context into `ThreadLocal`, such as tracing information or data for a logging framework to add to MDC. When the scope is closed, scope-bound values are cleaned up and the previous scope is restored.

A scope has a separate lifecycle from the Observation itself. Closing the scope only ends placing the Observation in the current scope; this operation does not automatically stop the Observation and does not automatically complete duration recording. The Observation still needs to be stopped at the right time. If you forget to close a scope, context information can leak to the next task on the same thread. If you stop an Observation too early, handlers can end measurements while work is still running.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module. This module guides using Micrometer to instrument Java applications with counters, gauges, timers, distribution summaries, and controlled labels; integrating Spring Boot, exporting metrics to monitoring systems, controlling cardinality, testing instrumentation, and interpreting operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Explain `Observation.Scope` and the role of scope in the Observation lifecycle.
- Distinguish `Observation.start/stop` from `Scope.openScope/close`.
- Read the current Observation within an execution scope.
- Use try-with-resources to close a scope even when exceptions occur.
- Manage nested scopes and restore parent scopes in the proper order.
- Choose between `observe()`, `scoped()`, and manual scope management.
- Understand why `ThreadLocal` scopes do not automatically propagate to other threads.
- Use Micrometer Context Propagation or Reactor Context when switching threads.
- Test opening, closing, and restoring scopes.

## 1. Observation and Scope Solve Two Different Problems

An Observation represents an observable operation, such as processing an order, calling a payment service, or consuming a message. It has a started state, can receive error information, and ends when the operation completes.

A Scope represents the execution span during which an Observation is set as current on the current thread. Handlers can rely on scope open/close events to manage thread-bound data.

| Component | Question answered | Primary API | Meaning |
| --- | --- | --- | --- |
| Observation lifecycle | When does the operation start and end? | `start()`, `error()`, `stop()` | Controls the duration and outcome of the operation |
| Observation scope | In which block of code is the Observation current? | `openScope()`, `close()` | Sets and removes the current context on the thread |
| Observation.Context | What data do handlers need to share? | `getContext()`, `put()`, `get()` | Stores shared state between instrumentation and handlers |
| ObservationRegistry | Which Observation and handlers are being managed? | `create()`, `getCurrentObservation()` | Configures and retrieves the current Observation |

An Observation may have already been started without being placed in scope yet. In that case, the operation has started in terms of lifecycle, but APIs retrieving the current observation on the thread may not find it yet.

Conversely, a scope only has meaning when opened for an Observation. A scope is not a meter and does not create a Timer by itself. Metrics or traces are created by `ObservationHandler` instances registered in `ObservationRegistry` when the corresponding lifecycle occurs.

## 2. Observation and Scope Lifecycles

The two lifecycles are related yet independent:

~~~mermaid
flowchart TD
    A["Observation created"] --> B["start()"]
    B --> C["Observation active"]
    C --> D["stop()"]
    D --> E["Observation ended"]

    C --> F["openScope()"]
    F --> G["Scope open<br/>Observation is current on thread"]
    G --> H["close()"]
    H --> I["Scope ended<br/>Previous scope restored"]
~~~

Common events:

- Calling ~Observation.start()~ emits the start event to handlers.
- Calling ~Observation.openScope()~ opens the current scope and notifies handlers that the scope was opened.
- Calling ~Observation.Scope.close()~ closes the current scope and notifies handlers that the scope has ended.
- Calling ~Observation.error(exception)~ records an error in the Observation's context.
- Calling ~Observation.stop()~ ends the Observation and lets handlers finish Timers, spans, or related signals.

A scope is typically opened after the Observation has started and closed before the Observation stops. This order keeps the context current throughout the code block to be observed, then cleans it up before the Observation completes.

### Scope Does Not Replace stop()

The following code only closes the scope:

~~~java
try (Observation.Scope scope = observation.openScope()) {
    processOrder();
}
~~~

After the block, the Observation has still not been stopped. Without calling `stop` or using a lifecycle-managing API, the measurement may remain incomplete.

The following code only stops the Observation:

~~~java
observation.stop();
~~~

This statement is not a substitute for closing an open scope. If `openScope()` was called, close the corresponding scope before stopping the Observation.

## 3. Opening and Closing a Scope with try-with-resources

~Observation.Scope~ implements ~AutoCloseable~, so Java try-with-resources is the standard way to manage scopes:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class OrderService {

    private final ObservationRegistry observationRegistry;

    public OrderService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public void processOrder() {
        Observation observation = Observation
                .createNotStarted("order.process", observationRegistry)
                .lowCardinalityKeyValue("operation", "reserve")
                .start();

        try (Observation.Scope scope = observation.openScope()) {
            reserveInventory();
            chargePayment();
        } catch (RuntimeException | Error error) {
            observation.error(error);
            throw error;
        } finally {
            observation.stop();
        }
    }

    private void reserveInventory() {
        // Check and reserve inventory
    }

    private void chargePayment() {
        // Call payment service
    }
}
~~~

In the example:

1. The Observation is created and started.
2. `openScope()` sets the Observation as current on the thread.
3. Business calls execute inside the scope.
4. When the `try` block exits, Java automatically calls `close()` on the scope.
5. If a `RuntimeException` or `Error` occurs, the error is recorded on the Observation and rethrown.
6. `finally` calls `stop()` to end the Observation.

The key point is that try-with-resources closes the scope before entering the outer `catch` or `finally`. Therefore, the scope is cleaned up even when business logic throws an exception.

You should not hold a `Scope` in a field to close at an indeterminate time. A scope is tied to the execution block and thread that opened it; bound the scope's lifetime to an easily identifiable code block.

## 4. Using observe() When You Want Micrometer to Manage the Entire Lifecycle

If you only need to wrap a synchronous code block, you do not necessarily have to call `start()`, `openScope()`, `error()`, `close()`, and `stop()` manually. The `observe()` API performs these steps:

~~~java
Observation.createNotStarted("order.process", observationRegistry)
        .lowCardinalityKeyValue("operation", "reserve")
        .observe(() -> {
            reserveInventory();
            chargePayment();
        });
~~~

With a `Supplier`, `observe()` also returns the business result:

~~~java
Order order = Observation.createNotStarted(
                "order.load",
                observationRegistry
        )
        .observe(() -> orderRepository.findById(orderId));
~~~

In terms of execution, `observe()`:

1. Starts the Observation.
2. Opens a Scope.
3. Invokes the `Runnable` or `Supplier`.
4. Closes the Scope when the code block finishes.
5. Records any exception if thrown, then rethrows the exception.
6. Stops the Observation in `finally`.

Use `observe()` when the Observation boundary matches the boundary of the code block to run. This reduces the risk of forgetting to close the scope or stop the Observation.

### scoped() Only Manages Scope

Micrometer also provides `scoped()` to run code inside the scope of an existing Observation:

~~~java
Observation parent = Observation.start(
        "http.server.request",
        observationRegistry
);

try {
    parent.scoped(() -> {
        enrichRequestContext();
        callBusinessService();
    });
} finally {
    parent.stop();
}
~~~

`scoped()` opens and closes a Scope for the code block and reports errors to the Observation if the code block throws an exception. It does not start or stop the Observation itself.

Comparison:

| API | Starts Observation | Opens/closes Scope | Reports error | Stops Observation |
| --- | --- | --- | --- | --- |
| ~openScope()~ and ~close()~ | No | Yes | Not automatic | No |
| ~scoped(...)~ | No | Yes | Yes | No |
| ~observe(...)~ | Yes | Yes | Yes | Yes |
| Manual management | Per code | Per code | Per code | Per code |

If the Observation was already started at a calling layer, `scoped()` is suitable for making it current during a sub-processing block. If you want an API that covers the entire lifecycle, use `observe()`.

## 5. Current Observation and ThreadLocal

When a scope is opened, the current Observation can be retrieved via `ObservationRegistry`:

~~~java
Observation current = observationRegistry.getCurrentObservation();

if (current != null) {
    String name = current.getContextView().getName();
    // Use current Observation information
}
~~~

The current Observation is typically stored per thread through a context propagation mechanism. This allows components deep in the call stack to access the current context without passing the Observation through every method parameter.

For example, a logging handler can use the current context to put trace ID or span ID into MDC. A tracing handler can set the corresponding span as current so the next HTTP client call creates a child span with the right relationship.

However, do not assume every handler uses `ThreadLocal`. A scope only emits events so handlers can implement corresponding behavior. Adding MDC, spans, or thread-local values depends on the registered handlers and accessors.

If there is no current Observation, ~getCurrentObservation()~ can return `null`. Check for `null` before accessing the context.

### Closing Scope Cleans Up Thread-Bound Context

When `close()` is called, handlers can clear values attached to `ThreadLocal` or restore previous values. This is critical with thread pools: the same worker thread can handle many different requests over the process lifetime.

If request A's scope is not closed, the thread can continue carrying A's context while processing request B. Logs, traces, or downstream operations for B could then be mistakenly tagged with A's information.

## 6. Nested Scopes and Closing Order

A large operation can create child Observations for smaller steps. While the parent scope is open, child Observations can be started and open their own scopes.

~~~java
Observation parent = Observation.start(
        "checkout.process",
        observationRegistry
);

try (Observation.Scope parentScope = parent.openScope()) {
    validateOrder();

    Observation child = Observation.start(
            "checkout.payment",
            observationRegistry
    );

    try {
        try (Observation.Scope childScope = child.openScope()) {
            chargePayment();
        }
    } catch (RuntimeException | Error error) {
        child.error(error);
        throw error;
    } finally {
        child.stop();
    }

    // After the child scope closes, parent becomes current again.
    continueCheckout();
} catch (RuntimeException | Error error) {
    parent.error(error);
    throw error;
} finally {
    parent.stop();
}
~~~

When the child scope opens, `child` is current. When the child scope closes, the parent scope is restored. When the parent scope closes, the current Observation prior to `parent` is restored, typically `null` if there is no outer scope.

The closing rule is LIFO (Last In, First Out):

1. Open parent scope.
2. Open child scope.
3. Close child scope.
4. Close parent scope.

Try-with-resources supports this rule naturally. If multiple scopes are declared in the same try-with-resources statement, Java closes them in reverse order of opening.

Do not close the parent scope while the child scope is still open. Closing out of order can restore the wrong current context and cause `ThreadLocal` leaks.

## 7. A Scope Must Be Closed on the Thread That Opened It

A scope is normally tied to the executing thread's `ThreadLocal`. Therefore, the thread that opens a scope must also be the thread that closes it.

Do not do the following:

~~~java
Observation.Scope scope = observation.openScope();

executor.submit(() -> {
    scope.close(); // Closing scope from another thread
});
~~~

A scope is not a token that can be freely transferred between threads. That approach may fail to clean up the original thread's `ThreadLocal` properly and leave incorrect context on one or both threads.

If work moves to another thread, propagate context using the Context Propagation mechanism. On the target thread, this mechanism creates the corresponding context scope and automatically restores it when the task completes.

## 8. Propagating Observation Context Across an Executor

Micrometer Context Propagation provides `ContextSnapshot` and `ContextExecutorService` to capture current context when submitting a task and restore it on the executing thread.

Example:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import io.micrometer.context.ContextExecutorService;
import io.micrometer.context.ContextSnapshotFactory;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class AsyncOrderService {

    private final ObservationRegistry registry;
    private final ExecutorService executor =
            Executors.newFixedThreadPool(4);

    private final ContextSnapshotFactory snapshotFactory =
            ContextSnapshotFactory.builder().build();

    public AsyncOrderService(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void submit() {
        Observation parent = Observation.start(
                "order.submit",
                registry
        );

        ExecutorService contextAwareExecutor =
                ContextExecutorService.wrap(executor, snapshotFactory);

        try (Observation.Scope scope = parent.openScope()) {
            contextAwareExecutor.submit(() -> {
                // Parent context is restored on the worker thread.
                Observation.createNotStarted("order.persist", registry)
                        .observe(this::persistOrder);
            });
        } catch (RuntimeException | Error error) {
            parent.error(error);
            throw error;
        } finally {
            // This parent only measures the submit operation, not background processing time.
            parent.stop();
        }
    }

    private void persistOrder() {
        // Persist order
    }
}
~~~

`ContextExecutorService` captures context at submission time and restores registered context on the executing thread. When the task completes, context is restored to its pre-task state. In the example, the parent Observation only measures the submission operation; the child Observation ~order.persist~ measures the actual work on the worker.

If you want a parent Observation to measure the entire asynchronous work, manage the lifecycle by the completion signal of the `Future` or `CompletionStage`. Only call `error()` on failure and `stop()` after work has genuinely completed. Do not let `observe()` return an incomplete `Future` and assume the Observation automatically waits for that `Future`.

Do not keep the submitting thread's scope open until a task on another thread finishes. The scope on the submitting thread should close as soon as the submission block ends; context on the worker thread is restored by Context Propagation.

## 9. Scopes in Reactor and Reactive Pipelines

Reactive pipelines can switch threads between operators. `ThreadLocal` scopes do not automatically follow Reactor signals. Reactor Context is where per-subscription context is stored, while Micrometer Context Propagation supports bridging between Reactor Context and `ThreadLocal` when needed.

With Reactor 3.5.3 and above, automatic context propagation can be enabled:

~~~java
import reactor.core.publisher.Hooks;

Hooks.enableAutomaticContextPropagation();
~~~

When using Observation with Reactor, ensure `ObservationThreadLocalAccessor` is configured with the appropriate `ObservationRegistry`. Versions of Reactor, Micrometer Context Propagation, Micrometer, and Micrometer Tracing must be compatible with each other.

If code is outside a reactive chain and needs to capture `ThreadLocal` into Reactor Context, you may need the ~contextCapture()~ operator. When code is inside a reactive chain, prefer placing the Observation into Reactor Context according to your application's model.

Do not open an `Observation.Scope` manually and assume the scope will persist across an entire `Mono` or `Flux`. Subscriptions can execute on multiple threads and at different points in time. Let Reactor Context or supported integration manage context restoration for each callback.

## 10. Scope and Observation Are Not the Same Resource

Distinguish two types of cleanup:

- Scope cleanup: removing or restoring the current context on the thread.
- Observation cleanup: finalizing the measurement, Timer, span, or related handlers.

Closing a scope does not mean the span has ended. Stopping an Observation does not mean an open scope is closed on your behalf. An operation may require both.

Example:

~~~java
Observation observation = Observation.start(
        "inventory.reserve",
        observationRegistry
);

try (Observation.Scope scope = observation.openScope()) {
    reserveInventory();
} finally {
    observation.stop();
}
~~~

In this structure, try-with-resources ensures the scope closes before `finally` runs. `finally` ensures the Observation stops even if `reserveInventory()` throws an exception.

### When Do You Need Manual Scope Management?

Some situations require calling `openScope()` yourself:

- Only a sub-segment of an Observation needs the current context.
- The Observation is started at one layer, while the scope is only opened at the execution layer.
- A scope needs to be opened for an existing Observation inside a callback.
- Parent/child relationships need to be managed within a specific synchronous code block.
- Current Observation or context needs to be inspected within a limited scope.

If an entire method needs to be observed from start to finish, `observe()` is usually shorter and less risky.

## 11. Testing Opening and Closing Scopes

You can use an in-memory `ObservationRegistry` to check the current Observation. Tests should verify both the state inside the scope and the state after the scope closes.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class ObservationScopeTest {

    @Test
    void restoresCurrentObservationAfterScopeCloses() {
        ObservationRegistry registry = ObservationRegistry.create();

        Observation parent = Observation.start("parent", registry);

        try {
            try (Observation.Scope parentScope = parent.openScope()) {
                assertThat(registry.getCurrentObservation())
                        .isSameAs(parent);

                Observation child = Observation.start("child", registry);

                try {
                    try (Observation.Scope childScope = child.openScope()) {
                        assertThat(registry.getCurrentObservation())
                                .isSameAs(child);
                    }

                    assertThat(registry.getCurrentObservation())
                            .isSameAs(parent);
                } finally {
                    child.stop();
                }
            }

            assertThat(registry.getCurrentObservation()).isNull();
        } finally {
            parent.stop();
        }
    }
}
~~~

The test verifies:

- `parent` becomes current when the parent scope opens.
- `child` replaces `parent` as current inside the child scope.
- Closing the child scope restores `parent`.
- Closing the parent scope returns the registry to having no current Observation.
- Both Observations are stopped.

### Testing Exception Safety

Add a test for the exception path:

~~~java
@Test
void closesScopeWhenWorkThrows() {
    ObservationRegistry registry = ObservationRegistry.create();
    Observation observation = Observation.start("operation", registry);

    try {
        try (Observation.Scope scope = observation.openScope()) {
            assertThat(registry.getCurrentObservation())
                    .isSameAs(observation);

            throw new IllegalStateException("operation failed");
        }
    } catch (IllegalStateException expected) {
        observation.error(expected);
    } finally {
        observation.stop();
    }

    assertThat(registry.getCurrentObservation()).isNull();
}
~~~

The test confirms the scope is closed even if inner code throws an exception. If the scope were not closed, the current Observation could remain on the thread after the test.

### Testing with ObservationHandler

If you want to confirm handlers receive scope events, you can register a test handler and record open/close counts. The handler can observe the scope lifecycle callbacks. Open and close counts must match for every execution path, including when code throws exceptions or scopes are nested.

Handler tests help catch bugs that checking only the current Observation cannot reveal, such as a custom handler failing to restore MDC properly.

## 12. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Calling `openScope()` without `close()` | Context can leak to the next task on the thread | Use try-with-resources |
| Thinking `close()` automatically stops the Observation | Timer or span is not finished | Call `stop()` according to lifecycle |
| Calling `stop()` while forgetting to close scope | Current context may remain active | Close scope before stopping |
| Holding `Scope` in a field or shared variable | Hard to control closing time and owning thread | Limit Scope to a single block |
| Closing scope on a different thread | `ThreadLocal` of the opening thread may not be cleaned up | Use Context Propagation |
| Closing parent before child | Current scope restored in wrong order | Close LIFO via try-with-resources |
| Using `observe()` and manually opening another unnecessary scope for the same Observation | Confusing nested scopes, error-prone management | Open scopes manually only when needed |
| Calling `observe()` for an async task and immediately returning a `Future` | Observation may stop before async work completes | Manage lifecycle by completion |
| Thinking Scope creates metrics by itself | Missing corresponding handler or Observation lifecycle | Register `ObservationHandler` and manage start/stop |
| Assuming `ThreadLocal` automatically crosses Reactor | Callbacks on other threads do not see current Observation | Use Reactor Context and Context Propagation |
| Calling `reset()` or `makeCurrent()` as everyday APIs | Uses low-level/deprecated APIs and easily breaks scope state | Use `openScope()`/`close()` |
| Testing only the success path | Bugs can leak context on exception | Test both exceptions and nested scopes |

## 13. Scope Management Checklist

Before deploying instrumentation to production, verify:

1. Has the Observation been started before opening a scope?
2. Is the Scope bounded within a clear code block?
3. Does every `openScope()` have a corresponding `close()`?
4. Is the Scope closed on the same thread that opened it?
5. Are nested scopes closed in reverse order?
6. Is the Observation stopped after the scope closes?
7. Are exceptions sent via `observation.error()` and handled properly afterward?
8. Does async work use Context Propagation or an appropriate integration mechanism?
9. Do reactive pipelines use Reactor Context instead of relying on raw `ThreadLocal`?
10. Do tests verify current Observation before, during, and after the scope?

## Conclusion

`Observation.Scope` defines the execution window during which an Observation is current on the current thread. `openScope()` opens the scope, and `close()` cleans up the context and restores the previous scope. `Observation.start()`/`stop()` manage the operation's lifecycle; these two API pairs complement each other and do not replace one another.

Use try-with-resources for all manual scopes, close scopes in LIFO order, and stop the Observation after the observed scope finishes. When work switches threads or runs in Reactor, use Context Propagation or Reactor Context to restore context in the right place. Testing both exception paths and nested scopes helps detect context leaks before they affect subsequent requests or tasks.

## References

- [Micrometer Observation: Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html) — Observation lifecycle, scope lifecycle, and `ObservationRegistry`.
- [Micrometer Observation: Components](https://docs.micrometer.io/micrometer/reference/observation/components.html) — `Observation.Context`, `ObservationHandler`, and how handlers process the lifecycle.
- [Micrometer Observation: Instrumentation](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html) — context propagation across `Executor` and Reactor.
- [Micrometer Tracing: Configuring](https://docs.micrometer.io/tracing/reference/configuring.html) — using `Observation.Scope` to set the current tracing context and closing scopes with try-with-resources.
- [Observation.Scope Javadoc](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/Observation.Scope.html) — `AutoCloseable`, `close()`, and current Observation of a scope.
