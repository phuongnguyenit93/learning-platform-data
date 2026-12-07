# Controlling Handler Errors to Keep Business Operations Stable

Micrometer Observation invokes `ObservationHandler` instances synchronously along the Observation lifecycle. A handler can create a Timer, a span, write logs, enrich the context, or manage scopes. Because handler callbacks execute directly on the thread calling `Observation`, an unhandled exception escaping a handler can interrupt the instrumented business code.

For instance, if `onStart` throws an exception, the business logic might never execute. If `onError` throws an exception, the telemetry failure can mask the original business exception. If `onScopeClosed` throws an exception, restoring the previous scope might fail to run. For handlers that purely serve observability, apply a fail-open policy: record the handler error, suppress that telemetry failure, and allow the Observation lifecycle to proceed.

Fail-open does not mean ignoring all errors in the application. It applies only to optional observation callbacks where recording metrics, tracing, or logging must never change business outcomes. Fatal JVM errors must still propagate.

## 1. At Which Points Do Handlers Participate?

An Observation has a context and may be supported by multiple handlers. When the lifecycle changes, Micrometer invokes the corresponding callbacks:

| Callback | Timing | Typical work |
|---|---|---|
| `supportsContext` | When determining whether the handler accepts this context | Check context type |
| `onStart` | Observation starts | Create span, start Timer or LongTaskTimer |
| `onScopeOpened` | Scope opens | Put tracing context into `ThreadLocal` |
| `onError` | Observed code reports an error | Attach error to span or update state |
| `onEvent` | Observation emits an event | Add span event or record event |
| `onScopeClosed` | Scope closes | Restore `ThreadLocal` or close resources |
| `onStop` | Observation ends | Stop Timer, end span, flush data |

Handlers are registered via `ObservationRegistry`. An Observation invokes only handlers whose `supportsContext(context)` returns `true`.

~~~java
ObservationRegistry registry = ObservationRegistry.create();
registry.observationConfig()
        .observationHandler(new MetricsHandler())
        .observationHandler(new AuditHandler())
        .observationHandler(new TracingHandler());
~~~

A handler may support any context or only a specific context type. Check contexts with `instanceof` or an appropriate marker interface instead of accepting everything and discovering a mismatch inside callbacks.

## 2. Why Can Handler Errors Affect Business Code?

In the `SimpleObservation` implementation, callbacks are invoked directly inside handler loops. Dispatching does not automatically catch exceptions per handler. Therefore, an exception can escape a lifecycle method and halt remaining callbacks.

This creates specific risks:

| Error location | Potential consequence |
|---|---|
| `supportsContext` | Creating the Observation fails before business logic runs |
| `onStart` | `Observation.start()` fails; instrumented code may never be invoked |
| `onScopeOpened` | Scope has already been set as current, yet the callback fails before the caller receives the `Scope` |
| `onError` | Handler exception can replace the business exception being rethrown |
| `onEvent` | Event goes unhandled and subsequent handlers may not be called |
| `onScopeClosed` | Remaining scope-close callbacks may be skipped; registry may fail to restore the previous scope |
| `onStop` | Success result or original exception can be overridden by the stop-time failure |

Specifically, `Observation.observe(...)` calls `start()` before the `try` block, runs the business code, calls `error(error)` if business code fails, and finally calls `stop()`. Thus:

- Errors in `onStart` happen before the business block executes.
- Errors in `onError` can prevent rethrowing the original exception.
- Errors in `onStop` happen inside `finally` and can mask earlier outcomes or exceptions.

That is why optional handlers need their own error boundary if the application requires telemetry not to compromise business stability.

## 3. Distinguishing Business Errors from Telemetry Errors

The two error groups have distinct meanings:

| Category | Example | Handling |
|---|---|---|
| Business error | Insufficient stock, invalid input, dependency returns error | Record on Observation via `observation.error(error)`, then preserve the service's exception contract |
| Handler error | Broken exporter, failing logger, wrong context access, tracing client throws | Record separately, isolate callback if handler is purely observational |

Do not turn a handler error into an error of the observed Observation. If a handler throws `IllegalStateException` because it cannot reach a tracing backend, do not attach that exception to the span as if the payment operation failed.

Separating these error categories keeps dashboards and traces accurate regarding business health. Telemetry errors need their own diagnostic logs or metrics, while business errors continue propagating to callers per the service contract.

## 4. Fail-Open Rule for Optional Handlers

A fail-open wrapper performs four tasks:

1. Forward each callback to the underlying handler.
2. Catch `RuntimeException` thrown by that callback.
3. Log with the handler name and callback for investigation.
4. Return normally from the wrapper callback so other handlers and business code continue.

Do not catch all `Throwable`. Errors like `OutOfMemoryError`, `StackOverflowError`, `LinkageError`, or `ThreadDeath` signal severe JVM conditions; swallowing them can leave the process running in an unsafe state.

## 5. Building SafeObservationHandler

The example below wraps any handler. The wrapper guards both `supportsContext` and lifecycle callbacks:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

import java.util.logging.Level;
import java.util.logging.Logger;

final class SafeObservationHandler<T extends Observation.Context>
        implements ObservationHandler<T> {

    private static final Logger LOGGER =
            Logger.getLogger(SafeObservationHandler.class.getName());

    private final ObservationHandler<T> delegate;

    SafeObservationHandler(ObservationHandler<T> delegate) {
        this.delegate = delegate;
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        try {
            return delegate.supportsContext(context);
        } catch (RuntimeException error) {
            report("supportsContext", error);
            return false;
        }
    }

    private void invoke(String callback, Runnable action) {
        try {
            action.run();
        } catch (RuntimeException error) {
            report(callback, error);
        }
    }

    private void report(String callback, RuntimeException error) {
        try {
            LOGGER.log(
                    Level.WARNING,
                    "Observation handler {0} failed in {1} with {2}",
                    new Object[] {
                            delegate.getClass().getName(),
                            callback,
                            error.getClass().getName()
                    }
            );
            LOGGER.log(Level.FINE, "Observation handler failure details", error);
        } catch (RuntimeException ignored) {
            // Logging the handler error must not interrupt business execution either.
        }
    }

    @Override
    public void onStart(T context) {
        invoke("onStart", () -> delegate.onStart(context));
    }

    @Override
    public void onError(T context) {
        invoke("onError", () -> delegate.onError(context));
    }

    @Override
    public void onEvent(Observation.Event event, T context) {
        invoke("onEvent", () -> delegate.onEvent(event, context));
    }

    @Override
    public void onScopeOpened(T context) {
        invoke("onScopeOpened", () -> delegate.onScopeOpened(context));
    }

    @Override
    public void onScopeClosed(T context) {
        invoke("onScopeClosed", () -> delegate.onScopeClosed(context));
    }

    @Override
    public void onStop(T context) {
        invoke("onStop", () -> delegate.onStop(context));
    }

    @Override
    @Deprecated
    public void onScopeReset(T context) {
        invoke("onScopeReset", () -> delegate.onScopeReset(context));
    }
}
~~~

This wrapper isolates only `RuntimeException`. It does not hide fatal JVM errors. `supportsContext` returns `false` when checking the context itself fails, meaning that handler skips the current Observation.

In projects using a Micrometer version that removed the legacy scope reset API, omit the `onScopeReset` override. Check the Javadoc of the exact `micrometer-observation` version resolved.

## 6. Registering the Wrapper Instead of the Raw Handler

Register wrapped handlers on the registry:

~~~java
ObservationRegistry registry = ObservationRegistry.create();

registry.observationConfig()
        .observationHandler(
                new SafeObservationHandler<>(
                        new OptionalMetricsHandler(meterRegistry)
                )
        )
        .observationHandler(
                new SafeObservationHandler<>(
                        new OptionalAuditHandler()
                )
        );
~~~

If you register the raw handler directly, the wrapper cannot protect its callbacks. Ensure every handler needing fail-open behavior is registered through the wrapper.

A helper factory keeps configuration consistent:

~~~java
static <T extends Observation.Context> ObservationHandler<T> failOpen(
        ObservationHandler<T> handler) {
    return new SafeObservationHandler<>(handler);
}
~~~

Then:

~~~java
registry.observationConfig()
        .observationHandler(failOpen(new OptionalMetricsHandler(meterRegistry)))
        .observationHandler(failOpen(new OptionalAuditHandler()));
~~~

Never register both the raw handler and its wrapper. Doing so still invokes callbacks directly on the raw instance and exceptions can escape.

## 7. Isolating Errors So Other Handlers Are Still Invoked

Suppose there are three handlers:

- A metrics handler updating a Timer.
- An audit handler recording events into an audit system.
- A tracing handler creating spans.

If the metrics handler throws an exception in `onStart`, subsequent handlers may never receive that callback. By wrapping each handler individually, the metrics handler exception is logged and dispatching continues to audit and tracing.

~~~java
registry.observationConfig()
        .observationHandler(failOpen(metricsHandler))
        .observationHandler(failOpen(auditHandler))
        .observationHandler(failOpen(tracingHandler));
~~~

This isolates at the individual-handler level. Wrapping the whole group with one outer wrapper still lets an exception in the first handler prevent remaining handlers in the group from running.

## 8. Combining with Composite Handlers

Micrometer provides two common composites:

- `AllMatchingCompositeObservationHandler`: invokes all child handlers supporting the context.
- `FirstMatchingCompositeObservationHandler`: selects only the first matching child handler.

Composites organize dispatching. They do not replace an error-isolation policy. If a child handler can throw and needs fail-open behavior, wrap each child handler before placing it in the composite:

~~~java
ObservationHandler<Observation.Context> tracingHandlers =
        new ObservationHandler.FirstMatchingCompositeObservationHandler(
                failOpen(senderTracingHandler),
                failOpen(receiverTracingHandler),
                failOpen(defaultTracingHandler)
        );

registry.observationConfig()
        .observationHandler(tracingHandlers);
~~~

With `FirstMatchingCompositeObservationHandler`, the wrapper returns `false` if a child's `supportsContext` fails with a `RuntimeException`. The composite can proceed to evaluate the next matching child handler.

Do not confuse the two composite types: `AllMatching` is used when multiple handlers must process the same context; `FirstMatching` is used when only one handler in the group should be chosen.

## 9. Handling Errors in Handlers That Manage Scopes

Tracing handlers often create or retrieve a scope when an Observation opens a scope, then restore state when the scope closes. This area is sensitive because cleanup failures can leave `ThreadLocal` values behind on pooled threads.

Example handler managing a resource:

~~~java
final class ResourceScopeHandler
        implements ObservationHandler<Observation.Context> {

    private static final Object RESOURCE_KEY = ResourceScopeHandler.class;

    @Override
    public void onScopeOpened(Observation.Context context) {
        ResourceScope resource = openResourceScope();
        context.put(RESOURCE_KEY, resource);
    }

    @Override
    public void onScopeClosed(Observation.Context context) {
        ResourceScope resource = context.get(RESOURCE_KEY);
        if (resource == null) {
            return;
        }

        context.remove(RESOURCE_KEY);
        resource.close();
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof RequestObservationContext;
    }
}
~~~

This is a structural example; `ResourceScope` and `RequestObservationContext` represent application types. Real handlers need extra safeguards:

- If creating the resource succeeds but storing it in the context fails, close the resource immediately in a `catch` block.
- `onScopeClosed` must tolerate a missing resource because `onScopeOpened` may have failed partway through.
- Remove the resource from the context before or while closing to avoid double-closing.
- Cleanup should be idempotent if the lifecycle could be invoked again by application code.

A fail-open wrapper keeps cleanup callbacks from breaking business logic and keeps Micrometer able to restore scopes. However, the wrapper cannot release a resource a handler partially allocated before throwing. Handlers themselves must roll back partial work safely.

## 10. Why Is onScopeClosed Especially Critical?

An Observation's scope typically stores the current observation in the registry and may manage `ThreadLocal` state. When closing a scope, Micrometer notifies handlers and then restores the previous scope.

If an `onScopeClosed` callback throws an unisolated exception:

1. Remaining handlers in the scope-closing loop may never run.
2. Restoring the current scope to the previous scope may never execute.
3. Reused threads risk retaining stale context.
4. Subsequent requests running on that thread may observe the wrong context.

Therefore, handlers implementing scope callbacks should be wrapped individually and tested for both opening and closing paths. Do not test only that `onStart` and `onStop` suppress errors.

## 11. Do Not Confuse Handler Failure with Observation.error

`Observation.error(exception)` represents a failure of the observed work. It updates the error in the context and notifies handlers via `onError`.

Example:

~~~java
Observation.createNotStarted("payment.authorize", registry)
        .observe(() -> paymentService.authorize(command));
~~~

If `paymentService.authorize` throws an exception, Observation records the business error and rethrows the exception to the caller. A wrapper around handlers isolates only failures of telemetry callbacks; it never swallows failures from `paymentService`.

Never call `observation.error(handlerException)` from a wrapper when a handler fails. Doing so turns a telemetry error into a business failure status, and can also trigger additional `onError` callbacks and cause error loops.

## 12. Protecting ObservationFilter Separately

`ObservationFilter.map(context)` is invoked when the Observation stops, before `onStop` callbacks. A filter is not an `ObservationHandler`, so `SafeObservationHandler` does not protect it.

If a filter adds only optional metadata, it can be wrapped separately:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;

import java.util.logging.Level;
import java.util.logging.Logger;

final class SafeObservationFilter implements ObservationFilter {
    private static final Logger LOGGER =
            Logger.getLogger(SafeObservationFilter.class.getName());

    private final ObservationFilter delegate;

    SafeObservationFilter(ObservationFilter delegate) {
        this.delegate = delegate;
    }

    @Override
    public Observation.Context map(Observation.Context context) {
        try {
            Observation.Context result = delegate.map(context);
            return result != null ? result : context;
        } catch (RuntimeException error) {
            try {
                LOGGER.log(Level.WARNING, "ObservationFilter failed", error);
            } catch (RuntimeException ignored) {
                // Logging must not disrupt the Observation lifecycle either.
            }
            return context;
        }
    }
}
~~~

A filter must return a valid context. This example falls back to the original context if the delegate returns `null` or throws a `RuntimeException`. The logger logs only the filter name, callback, and exception type at `WARNING` level; full stack traces appear only at `FINE` level. Use a logger that does not spawn new Observations itself.

Apply fail-open only if the metadata added by the filter is optional. If a filter enforces a mandatory system constraint, define an explicit error policy instead of silently skipping it.

## 13. Predicates and Conventions Must Also Be Pure and Reliable

`ObservationPredicate` and `ObservationConvention` are not protected by handler wrappers:

- Predicates are called when creating an Observation to decide between a real Observation and a no-op.
- Conventions are called to obtain names, contextual names, and key-values.

These methods should be pure, fast, and free of I/O. Never query databases, networks, exporters, or external systems from `supportsContext`, `getName()`, or `getLowCardinalityKeyValues()`.

If they throw a `RuntimeException`, creating or starting the Observation can still fail. Validate inputs before creating Observations, use safe defaults for optional metadata, and test contexts with missing fields.

## 14. Do Not Log Handler Errors Through the Failing Observation Pipeline

When a handler fails, logging through a logger integrated with Observation can create another Observation. If the new Observation invokes the failing handler again, the system can enter a loop:

~~~text
Observation A
    |
    v
Telemetry handler fails
    |
    v
Logs via Observation B
    |
    v
Telemetry handler fails again
    |
    v
Observation C ...
~~~

To prevent recursion:

- Log using a logger that does not self-instrument via Observation.
- Do not start new Observations inside handler error-handling callbacks.
- Do not emit handler error metrics through the very handler that just failed.
- To count handler errors, use a separate counter on an independent registry or a diagnostic mechanism decoupled from the failing pipeline.

Do not log the entire context or payload on error. Contexts may hold URLs, IDs, or sensitive data. Log only the handler name, callback, exception type, and a controlled correlation identifier.

## 15. Limiting Which Exceptions Are Isolated

The example wrapper catches only `RuntimeException`. This fits programming errors and runtime failures an optional handler might encounter.

Do not catch all `Throwable`:

| Error type | Recommended policy |
|---|---|
| `RuntimeException` from an optional handler | Log and isolate |
| Exceptions thrown by exporters or logging clients as `RuntimeException` | Log and isolate if telemetry is optional |
| `OutOfMemoryError` | Let propagate |
| `StackOverflowError` | Let propagate |
| `LinkageError` | Let propagate and resolve runtime/dependency issues |
| `ThreadDeath` | Do not swallow |

If a handler can throw checked exceptions across another abstraction, convert them deliberately into a dedicated exception at that boundary. Never use catch-all blocks to mask arbitrary error states.

## 16. Policies by Handler Type

Not every handler carries the same criticality:

| Handler | Criticality | How to decide |
|---|---|---|
| Metrics handler | Usually optional telemetry | Fail-open so requests do not depend on exporters |
| Observational logging/audit | Depends on audit requirements | Fail-open if merely observational logs; mandatory audits need their own durable mechanism |
| Tracing exporter | Usually optional telemetry | Fail-open if dropping traces is acceptable |
| Context propagation | Can affect correlation and baggage | Evaluate separately; ensure cleanup and fallbacks |
| Business-policy enforcement handler | Not pure telemetry | Do not wrap fail-open if errors must block the operation |

If a handler performs authorization, validation, or business controls, it should not be treated as a telemetry handler merely because it is registered on `ObservationRegistry`. Never use fail-open to bypass security checks or business rules.

## 17. Keep Handlers Fast and Non-Blocking to Business Threads

Handlers are invoked synchronously during the lifecycle. Slow callbacks increase latency even without throwing exceptions.

Guidelines:

1. Avoid network calls or synchronous writes to external systems in `onStart`, `onError`, and `onStop`.
2. When external transmission is required, use clients with timeouts and proper buffering/batching.
3. Bound queue sizes and define behavior when queues are full.
4. Never block event-loops or request-serving threads waiting on exporters.
5. Never use unbounded retries inside callbacks.
6. Avoid global locks that force Observations to wait on one another.

Fail-open addresses exceptions; it does not cure latency from blocking handlers. A handler that never throws yet takes 500 ms in `onStop` still adds 500 ms to request latency.

## 18. Handlers Are Singletons: Managing Concurrent State

A handler is typically registered once and called concurrently by many Observations. Therefore:

- Do not store the current context in a single mutable field.
- Do not share a single `Timer.Sample` across requests.
- Use `Observation.Context` to keep per-Observation data isolated.
- Use thread-safe structures for shared counters or caches.
- Do not retain contexts after `onStop` without an explicit reason and release mechanism.

Example storing per-observation state in context:

~~~java
private static final Object START_TIME_KEY = new Object();

@Override
public void onStart(Observation.Context context) {
    context.put(START_TIME_KEY, System.nanoTime());
}

@Override
public void onStop(Observation.Context context) {
    Long startedAt = context.get(START_TIME_KEY);
    if (startedAt == null) {
        return;
    }

    long elapsedNanos = System.nanoTime() - startedAt;
    recordElapsed(elapsedNanos);
    context.remove(START_TIME_KEY);
}
~~~

Each Observation has its own context, so timestamps are never overwritten across requests. In practice, when measuring time, prefer `Timer` or `Timer.Sample` to leverage Micrometer's clock and unit conventions.

## 19. Testing That Handler Errors Do Not Break Business Logic

Tests should prove:

- A handler failing in `onStart` does not prevent business code from running.
- Healthy handlers registered after it still receive callbacks.
- Errors in `onStop` do not replace a successful return value.

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.assertj.core.api.Assertions.assertThat;

class SafeObservationHandlerTest {

    @Test
    void handlerFailureDoesNotStopBusinessOperationOrOtherHandlers() {
        ObservationRegistry registry = ObservationRegistry.create();
        AtomicInteger businessCalls = new AtomicInteger();
        AtomicInteger healthyStarts = new AtomicInteger();

        ObservationHandler<Observation.Context> broken =
                new ObservationHandler<>() {
                    @Override
                    public void onStart(Observation.Context context) {
                        throw new IllegalStateException("metrics backend unavailable");
                    }

                    @Override
                    public void onStop(Observation.Context context) {
                        throw new IllegalStateException("stop failed");
                    }

                    @Override
                    public boolean supportsContext(Observation.Context context) {
                        return true;
                    }
                };

        ObservationHandler<Observation.Context> healthy =
                new ObservationHandler<>() {
                    @Override
                    public void onStart(Observation.Context context) {
                        healthyStarts.incrementAndGet();
                    }

                    @Override
                    public boolean supportsContext(Observation.Context context) {
                        return true;
                    }
                };

        registry.observationConfig()
                .observationHandler(new SafeObservationHandler<>(broken))
                .observationHandler(healthy);

        String result = Observation.createNotStarted("checkout", registry)
                .observe(() -> {
                    businessCalls.incrementAndGet();
                    return "accepted";
                });

        assertThat(result).isEqualTo("accepted");
        assertThat(businessCalls).hasValue(1);
        assertThat(healthyStarts).hasValue(1);
    }
}
~~~

This test uses a simulated failing handler to prove failing callbacks are isolated. In real applications, also test actual metrics/tracing handlers with mocked dependencies to verify timeouts, exceptions, and cleanup states.

## 20. Preserving Business Exceptions When onError and onStop Fail

Another test verifies the original exception still reaches the caller:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

class SafeObservationHandlerBusinessExceptionTest {

@Test
void preservesBusinessExceptionWhenHandlersFail() {
    ObservationRegistry registry = ObservationRegistry.create();
    RuntimeException businessFailure =
            new IllegalArgumentException("invalid order");

    ObservationHandler<Observation.Context> broken =
            new ObservationHandler<>() {
                @Override
                public void onError(Observation.Context context) {
                    throw new IllegalStateException("tracing failed");
                }

                @Override
                public void onStop(Observation.Context context) {
                    throw new IllegalStateException("metrics stop failed");
                }

                @Override
                public boolean supportsContext(Observation.Context context) {
                    return true;
                }
            };

    registry.observationConfig()
            .observationHandler(new SafeObservationHandler<>(broken));

    assertThatThrownBy(() ->
            Observation.createNotStarted("checkout", registry)
                    .observe((Runnable) () -> {
                        throw businessFailure;
                    })
    ).isSameAs(businessFailure);
}
}
~~~

The expected outcome is that the caller receives the exact `businessFailure`. Handler failures are logged separately and do not replace the business exception.

## 21. Testing Scope Restoration After Errors

A handler failing during scope closure can leave the current scope attached if the callback exception escapes. Verify the registry has no lingering current Observation after the `observe` block ends:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class SafeObservationHandlerScopeTest {

@Test
void restoresCurrentScopeWhenScopeCloseHandlerFails() {
    ObservationRegistry registry = ObservationRegistry.create();

    ObservationHandler<Observation.Context> brokenScopeHandler =
            new ObservationHandler<>() {
                @Override
                public void onScopeClosed(Observation.Context context) {
                    throw new IllegalStateException("scope cleanup failed");
                }

                @Override
                public boolean supportsContext(Observation.Context context) {
                    return true;
                }
            };

    registry.observationConfig()
            .observationHandler(new SafeObservationHandler<>(brokenScopeHandler));

    Observation.createNotStarted("checkout", registry)
            .observe(() -> {});

    assertThat(registry.getCurrentObservation()).isNull();
}
}
~~~

This is an essential test for tracing handlers or handlers managing `ThreadLocal`. It confirms the wrapper prevents scope-closing exceptions from blocking the registry from restoring previous state.

## 22. Tracking Handler Errors Without Creating Loops

Logging is the simplest option to record failing callbacks. If metrics for handler errors are needed, use a separate registry or a recording path decoupled from the failing `ObservationRegistry`.

A usable model:

| Data | How to record |
|---|---|
| Handler name | Log field or bounded tag |
| Callback name | `onStart`, `onError`, `onStop`, `onScopeClosed` |
| Exception type | Exception class name |
| Failure count | Separate counter if the metrics registry is healthy |
| Stack trace | Controlled logging, never attached to metric tags |

Never use exception messages or request IDs as tags. If a handler fails continuously, apply rate limiting or log sampling so a telemetry outage does not turn into a log flood.

## 23. Common Mistakes

**Assuming Micrometer automatically swallows handler exceptions.** Lifecycle dispatching invokes callbacks directly. When fail-open is needed, wrap handlers and handle `RuntimeException` in every callback.

**Wrapping only onStart.** Failures can occur in `supportsContext`, `onError`, `onEvent`, `onScopeOpened`, `onScopeClosed`, or `onStop`. Wrappers must cover all callbacks.

**Wrapping a group of handlers in one try/catch.** One failing handler can prevent remaining handlers in the group from running. Wrap each child handler.

**Catching Throwable and ignoring it.** This can mask fatal JVM errors. Isolate only expected exceptions from optional handlers.

**Routing handler errors into Observation.error.** This corrupts business state and can trigger extra error callbacks.

**Testing only created metrics.** Also verify business results, original exceptions, downstream handlers continuing to run, and scope restoration.

**Neglecting cleanup after partial failures.** Wrappers cannot free resources a handler partially allocated. Handlers must roll back and clean up safely.

**Using logging that re-instruments the failing Observation.** This can cause callback recursion. Use an independent logger.

**Assuming fail-open solves slow callbacks.** Wrappers isolate exceptions; they do not eliminate latency from I/O or blocking.

**Applying fail-open to business enforcement checks.** Authorization, validation, and mandatory policies must have their own error rules.

## 24. Implementation Checklist

Before deploying a custom handler, verify:

- [ ] Confirmed whether the handler is truly optional for business execution.
- [ ] Identified all callbacks implemented by the handler.
- [ ] Wrapped `supportsContext` and every callback that could throw `RuntimeException`.
- [ ] When `supportsContext` fails, the wrapper skips the handler for that context.
- [ ] Handler errors are logged with a logger that does not create recursive Observations.
- [ ] Fatal JVM `Error`s are not caught.
- [ ] Subsequent handlers still run when an earlier handler fails.
- [ ] `onScopeClosed` cannot block scope restoration.
- [ ] Handler performs safe state rollback and cleanup after partial errors.
- [ ] Filters, predicates, and conventions are protected separately if they contain failure-prone logic.
- [ ] No blocking I/O or unbounded retries inside callbacks.
- [ ] Tests exist for `onStart`, `onError`, `onStop`, and scope cleanup.
- [ ] Original business exceptions still propagate to callers.

## 25. Conclusion

`ObservationHandler` sits directly on the Observation execution path. Because callbacks run synchronously, a `RuntimeException` from a handler can block business code, stop other handlers from running, mask original exceptions, or prevent scopes from being restored.

For handlers serving purely telemetry, use a fail-open wrapper to catch and log `RuntimeException` independently across `supportsContext`, `onStart`, `onError`, `onEvent`, `onScopeOpened`, `onScopeClosed`, and `onStop`. Wrap each child handler individually so failures remain properly isolated; never catch fatal `Error`s. Handlers must still roll back partial resources on mid-callback failures, while filters, predicates, and conventions need their own protection policies. Test business outcomes, original exceptions, and scope restoration to guarantee telemetry never degrades application stability.

## References

- [Micrometer – Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer – Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)
- [Micrometer – SimpleObservation source](https://github.com/micrometer-metrics/micrometer/blob/main/micrometer-observation/src/main/java/io/micrometer/observation/SimpleObservation.java)
- [Micrometer – ObservationHandler API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/ObservationHandler.html)
