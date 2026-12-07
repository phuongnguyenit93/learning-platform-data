# Testing Nested Observations, Errors, Events, and Scope Closing

Micrometer Observations are often nested along the structure of an operation: an HTTP request calls a service, the service queries a database or calls a dependency, and child operations complete before the parent operation. A test that only checks whether code returns the right value is not enough to prove telemetry is correct. You must verify the parent-child relationship, events, errors attached to the right Observation, and Scope closing so the previous context is restored.

Micrometer provides the `micrometer-observation-test` module with `TestObservationRegistry`. This registry records Observations for AssertJ assertions and automatically registers `ObservationValidator` to detect invalid lifecycle sequences. It can be combined with custom test handlers to verify parent-child relationships and the current Observation state.

## Objectives

After this lesson, you will be able to:

- Create and test parent-child Observations.
- Verify that a child Observation is assigned its parent when created within the parent's Scope.
- Attach a parent explicitly when a child cannot be created within the current Scope.
- Check that errors and events are recorded on the right Observation.
- Distinguish child errors from errors propagating up to the parent.
- Verify that the current Observation is restored after a child Scope closes.
- Ensure Scopes close in LIFO order and on the right thread.
- Use `TestObservationRegistry` and `ObservationValidator`.
- Test cases where exceptions occur inside nested Scopes.
- Test across asynchronous boundaries without relying on implicit ThreadLocals.

## Why Test Nested Observations?

A single request typically creates multiple causally linked Observations:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Payment service]
    B --> C[Database query]
    B --> D[Payment gateway call]
    D --> E[Retry event]
    C --> F[Child completes]
    E --> G[Child gateway completes]
    F --> H[Parent continues]
    G --> H
    H --> I[HTTP request completes]
~~~

If the parent-child relationship is wrong, traces may display spans as siblings even though one operation was called inside another. If a child Scope is not closed, the current Observation may still point to the child when parent code resumes. If an error is unintentionally recorded only on the parent or only on the child, operators will struggle to tell which operation actually failed.

A test suite should verify at least four aspects:

| Aspect | What to verify |
|---|---|
| Nesting relationship | Does the child have the right parent and get created within the right scope? |
| Error | Is the exception recorded on the Observation that raised it; does propagation to the parent match exception handling? |
| Event | Does the event appear inside the corresponding Observation's context? |
| Scope | Does the child become current when its Scope opens, is the parent restored when the child closes, and is there no remaining current Observation at the end? |

## Setting Up TestObservationRegistry

Micrometer provides a dedicated testing dependency. If the project manages versions with the Micrometer BOM or Spring Boot dependency management, there is no need to specify an explicit version:

~~~gradle
dependencies {
    testImplementation("io.micrometer:micrometer-observation-test")
}
~~~

With Maven:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-observation-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

Examples use JUnit 5 and AssertJ. In Spring Boot, test starters usually provide these two dependencies already; in a plain Java project, declare JUnit Jupiter and AssertJ per your project's dependency management.

Create a registry in each test:

~~~java
import io.micrometer.observation.tck.TestObservationRegistry;

TestObservationRegistry registry = TestObservationRegistry.create();
~~~

`TestObservationRegistry` records the context of each Observation. It also automatically registers `ObservationValidator` to catch mistakes such as:

- Calling `stop` before `start`.
- Calling `stop` multiple times.
- Recording events or errors after the Observation has stopped.
- Violating lifecycle rules supported by the validator.

When the validator detects a violation, it throws `InvalidObservationException` with details and callback history. This helps tests catch faulty instrumentation right where the error occurs.

`TestObservationRegistry` is not a `MeterRegistry` and does not create Timers, Counters, or tracing backend spans by itself. It focuses on testing Observation lifecycles, contexts, key-values, and events. To check meters, add a `SimpleMeterRegistry` with `DefaultMeterObservationHandler`; to check spans, use a tracing test exporter or corresponding span handler.

## Creating Parent and Child Observations

When creating an Observation within an active Scope, Micrometer automatically sets the current Observation as the parent if the child's context has no parent yet. Therefore, the common pattern is creating the child inside the parent's processing block:

~~~java
Observation parent = Observation.createNotStarted(
    "http.server.requests",
    registry
);

parent.observe(() -> {
    Observation child = Observation.createNotStarted(
        "db.query",
        registry
    );

    child.observe(() -> repository.findById("order-42"));
});
~~~

While `parent` runs inside its Scope, `registry.getCurrentObservation()` returns `parent`. A child created during that interval inherits `parent` from the current Observation. Tracing handlers can use this relationship to create a child span under the parent span.

If you have a reference to the parent but cannot create the child inside the parent's Scope, attach the parent explicitly:

~~~java
Observation child = Observation.createNotStarted(
    "db.query",
    registry
).parentObservation(parent);
~~~

`parentObservation(parent)` sets the parent-child relationship directly. This is useful when child Observation creation happens elsewhere in code or after the parent's Scope has closed. It does not automatically propagate ThreadLocals or open the parent's Scope on the current thread.

### Parent-Child and Scope Are Distinct Concepts

Parent-child describes the relationship between two Observations. Scope describes which Observation is currently active on a thread at a given moment.

| Operation | Effect |
|---|---|
| Create child inside parent Scope | Child automatically receives parent from current Observation |
| Call `child.parentObservation(parent)` | Attaches parent-child relationship explicitly |
| Open child Scope | Child becomes current on the current thread |
| Close child Scope | Previous current Observation is restored |
| Stop child | Ends child's lifecycle; does not stop parent |
| Stop parent | Ends parent's lifecycle; does not replace closing Scope |

Do not assume that because a child has a parent, the parent's Scope is always open. Likewise, do not keep a Scope open solely to express a parent-child relationship when `parentObservation` already satisfies that requirement.

## Testing Nested Observations, Events, and Child Errors

The following example creates a parent HTTP Observation and a child database Observation. The child emits a retry event and throws an exception. The parent catches the exception to continue processing, so the error belongs to the child and does not mark the parent as errored.

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.tck.TestObservationRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

class NestedObservationTest {

    @Test
    void recordsChildErrorAndEventAndRestoresParent() {
        TestObservationRegistry registry = TestObservationRegistry.create();

        Observation parent = Observation.createNotStarted(
            "http.server.requests",
            registry
        );

        parent.observe(() -> {
            assertThat(registry.getCurrentObservation()).isSameAs(parent);

            Observation child = Observation.createNotStarted(
                "db.query",
                registry
            );

            assertThat(child.getContext().getParentObservation())
                .isSameAs(parent);

            IllegalStateException failure =
                new IllegalStateException("database unavailable");

            assertThrows(IllegalStateException.class, () ->
                child.observe(() -> {
                    child.event(Observation.Event.of("db.retry"));
                    throw failure;
                })
            );

            // Child scope has closed; parent is current again.
            assertThat(registry.getCurrentObservation()).isSameAs(parent);
        });

        // Parent scope has also closed after observe completes.
        assertThat(registry)
            .doesNotHaveAnyRemainingCurrentObservation()
            .hasAnObservation(context -> {
                context.hasNameEqualTo("http.server.requests")
                    .hasBeenStarted()
                    .hasBeenStopped()
                    .doesNotHaveError();
            })
            .hasAnObservation(context -> {
                context.hasNameEqualTo("db.query")
                    .hasBeenStarted()
                    .hasBeenStopped()
                    .hasError()
                    .hasEvent("db.retry");
            });
    }
}
~~~

This test verifies multiple things in a single flow:

1. Parent is current while the parent body executes.
2. Child is created inside the parent Scope and receives the right parent.
3. The retry event is emitted on the child.
4. The exception is recorded on the child.
5. The child stops and the child's Scope closes.
6. The parent is restored as current.
7. The parent finishes normally because the child's exception was caught.
8. After the parent finishes, the registry has no remaining current Observation.

`hasBeenStarted()` and `hasBeenStopped()` verify lifecycle. `hasError()` and `doesNotHaveError()` distinguish child failure from parent outcome. `hasEvent()` verifies the event is in the right Observation's context.

## When Exceptions Propagate, the Parent Can Also Record an Error

If a child exception is not caught inside the parent body, the exception escapes the parent body. In that case, both the child and parent can record the same exception at their respective Observation levels:

~~~java
@Test
void propagatingChildFailureMarksParentAndChildAsFailed() {
    TestObservationRegistry registry = TestObservationRegistry.create();

    Observation parent = Observation.createNotStarted(
        "http.server.requests",
        registry
    );

    assertThrows(IllegalArgumentException.class, () ->
        parent.observe(() -> {
            Observation child = Observation.createNotStarted(
                "payment.gateway",
                registry
            );

            child.observe(() -> {
                throw new IllegalArgumentException("gateway rejected request");
            });
        })
    );

    assertThat(registry)
        .doesNotHaveAnyRemainingCurrentObservation()
        .hasAnObservation(context -> {
            context.hasNameEqualTo("http.server.requests")
                .hasError()
                .hasBeenStopped();
        })
        .hasAnObservation(context -> {
            context.hasNameEqualTo("payment.gateway")
                .hasError()
                .hasBeenStopped();
        });
}
~~~

This is reasonable behavior when a child failure causes the entire request to fail. If the application has a fallback and handles the child error, catch the exception at the appropriate boundary so the parent proceeds with a business-level success or degraded result.

Do not write tests assuming every child error must fail the parent. The outcome depends on whether the exception is handled inside the parent's body.

## Verifying Events Are Attached to the Right Observation

Events represent milestones in a lifecycle, such as cache miss, retry, or message acknowledged. An event is emitted on a specific Observation:

~~~java
Observation child = Observation.createNotStarted("inventory.lookup", registry);

child.observe(() -> {
    child.event(Observation.Event.of("cache.miss"));
    child.event(Observation.Event.of("remote.fetch.started"));
    inventoryClient.fetch("sku-100");
});
~~~

Tests should check that events belong to the right child:

~~~java
assertThat(registry)
    .hasAnObservation(context -> {
        context.hasNameEqualTo("inventory.lookup")
            .hasEvent("cache.miss")
            .hasEvent("remote.fetch.started");
    });
~~~

If both parent and child emit events with similar names, inspect each Observation separately. Do not merely check that an event exists somewhere in the registry; an event attached mistakenly to the parent can make traces display timestamps in the wrong place.

Event names should be stable and low-cardinality. Avoid event names containing request IDs, order IDs, dynamic URLs, or exception messages. Per-invocation details should be stored in span attributes or logs per data policy.

## Verifying Scope Closing in LIFO Order

Scopes are managed as a thread-local stack. If a parent Scope is opened and then a child Scope is opened, the child must close before the parent:

~~~java
Observation parent = Observation.start("http.server.requests", registry);

try (Observation.Scope parentScope = parent.openScope()) {
    Observation child = Observation.start("db.query", registry);

    try (Observation.Scope childScope = child.openScope()) {
        // Child is current in this block.
        repository.findById("order-42");
    }
    finally {
        child.stop();
    }

    // Child scope is closed; parent is current again.
}
finally {
    parent.stop();
}
~~~

Use try-with-resources to guarantee Scope closing even when code throws exceptions. Call `stop` in `finally` to finish the Observation. Both operations have distinct responsibilities: `close` restores the current context, while `stop` ends the lifecycle.

Micrometer 1.17 and later provide Scope validation options on the `TestObservationRegistry` builder. You can enable checks for closing in reverse order of opening and opening/closing on the same thread:

~~~java
TestObservationRegistry registry = TestObservationRegistry.builder()
    .validateScopesClosedInReverseOrderOfOpening(true)
    .validateScopesOpenedAndClosedOnTheSameThread(true)
    .build();
~~~

These two options detect bugs that are hard to notice in ordinary tests:

- Closing the parent Scope while the child Scope is still open.
- Opening a Scope on one thread and closing it on another thread.
- Leaving a current Observation behind after the operation finishes.

These builder options exist starting in Micrometer 1.17. On older versions, you can still check the current Observation and write custom assertions for the Scope stack, without calling builder methods absent from the project's dependency.

## Testing Scope Restoration When a Child Throws an Exception

A dedicated test can confirm the parent is restored even when the child fails:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.tck.TestObservationRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ObservationScopeTest {

    @Test
    void restoresParentScopeWhenChildFails() {
        TestObservationRegistry registry = TestObservationRegistry.builder()
            .validateScopesClosedInReverseOrderOfOpening(true)
            .validateScopesOpenedAndClosedOnTheSameThread(true)
            .build();

        Observation parent = Observation.start(
            "http.server.requests",
            registry
        );

        try (Observation.Scope parentScope = parent.openScope()) {
            assertThat(registry.getCurrentObservation()).isSameAs(parent);

            Observation child = Observation.start("db.query", registry);
            assertThat(child.getContext().getParentObservation()).isSameAs(parent);

            try (Observation.Scope childScope = child.openScope()) {
                assertThat(registry.getCurrentObservation()).isSameAs(child);
                throw new IllegalStateException("query failed");
            }
            catch (IllegalStateException exception) {
                child.error(exception);
            }
            finally {
                child.stop();
            }

            assertThat(registry.getCurrentObservation()).isSameAs(parent);
        }
        finally {
            parent.stop();
        }

        assertThat(registry.getCurrentObservation()).isNull();
        assertThat(registry)
            .doesNotHaveAnyRemainingCurrentObservation();
    }
}
~~~

In this test, the exception escaping the child Scope causes try-with-resources to close `childScope`. The `catch` block records the error on `child` and handles the error at the child boundary; `finally` stops `child`. Execution resumes inside `parentScope`, where the assertion confirms the current Observation has returned to `parent`. When the parent body finishes, `parentScope` closes and `finally` stops `parent`. `parent` receives no error signal because the exception was handled inside its body.

This test checks cleanup across multiple layers. When code changes, forgetting to close either the child Scope or the parent Scope will be caught by the validator or the current Observation assertion.

## Using TestObservationRegistry to Catch Invalid Lifecycles

`ObservationValidator` is automatically registered inside `TestObservationRegistry`. It checks lifecycle sequences such as start, error, event, and stop. The following operations are invalid:

| Invalid sequence | Reason |
|---|---|
| `stop` before `start` | Observation ended before starting |
| `stop` twice | Single lifecycle ended multiple times |
| `error` after `stop` | Error reported after Observation ended |
| `event` after `stop` | Event emitted outside lifecycle |
| Scopes closed out of order when LIFO check enabled | Current Observation stack corrupted |
| Scope opened and closed on different threads when thread check enabled | Scope tied to thread-local context |

When the validator detects an error, `InvalidObservationException` includes a message and relevant operation history. Use the exception stack trace to locate the instrumentation emitting the invalid lifecycle.

There is no need to write a complete custom validator for every test. Use the built-in validator to enforce the lifecycle contract; only write custom handlers when verifying specific metadata or application behavior.

## Testing with TestObservationRegistry and SimpleMeterRegistry Simultaneously

`TestObservationRegistry` verifies Observations; `SimpleMeterRegistry` verifies meters. You can register both types of handlers on the same registry:

~~~java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.tck.TestObservationRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ObservationMetricsTest {

    @Test
    void recordsTimerForChildObservation() {
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        TestObservationRegistry observations = TestObservationRegistry.create();

        observations.observationConfig().observationHandler(
            DefaultMeterObservationHandler.builder(meters).build()
        );

        Observation parent = Observation.createNotStarted(
            "http.server.requests",
            observations
        );

        parent.observe(() -> {
            Observation child = Observation.createNotStarted(
                "db.query",
                observations
            );

            child.observe(() -> repositoryCall());
        });

        Timer childTimer = meters.get("db.query").timer();

        assertThat(childTimer.count()).isEqualTo(1);
        assertThat(observations)
            .doesNotHaveAnyRemainingCurrentObservation()
            .hasAnObservation(context ->
                context.hasNameEqualTo("db.query")
                    .hasBeenStarted()
                    .hasBeenStopped()
            );

        meters.close();
    }

    private void repositoryCall() {
        // Simulate a database operation.
    }
}
~~~

The child's Timer is created with the corresponding Observation name. The parent can also create its own Timer if `DefaultMeterObservationHandler` receives both Observations. Tests should check each meter by expected name and tags instead of only counting total meters in the registry.

`TestObservationRegistry` does not replace exporter testing. If you need to verify Prometheus naming, OTLP payloads, or span export, add integration tests for the corresponding registry/exporter.

## Checking Parent-Child in Tracing

`TestObservationRegistry` confirms the parent relationship in the Observation context. It does not prove the tracing backend created the right parent-child spans. When using Micrometer Tracing, additionally inspect spans using the test exporter or span handler of the bridge in use.

Assertions should include:

- The child span's parent span ID matches the parent span's ID.
- The child span starts and finishes within a reasonable range of the parent span.
- Error status is attached to the child span when the child fails.
- The parent has error status when an exception escapes the parent.
- Events are recorded as span events on the right span.
- No duplicate spans are created from double nested instrumentation.

Test exporter class names depend on the tracing bridge (Brave or OpenTelemetry). Keep tests at the abstraction layer when possible and use concrete implementations only in integration tests.

## Testing Across Asynchronous Boundaries

Observation Scope relies on the thread's current context. When code hands off to an executor or another thread, the current Observation does not automatically appear on the new thread merely because the task was created inside the parent Scope.

A test should verify two cases:

1. Without context propagation: the worker thread lacks the caller thread's current Observation.
2. With a propagation mechanism: the worker receives the proper parent or context snapshot, creates an appropriate child, and closes the Scope on the worker thread itself.

If you need to set a parent explicitly, create the child and call `parentObservation(parent)`. If you need the current context and related ThreadLocals restored in the worker, use Micrometer Context Propagation with a `TaskDecorator` or `ContextSnapshot` matching the executor.

Do not open a Scope on thread A and close it on thread B. Enable same-thread validation in `TestObservationRegistry` to catch this mistake. A Scope must be closed on the same thread that opened it; context propagation must restore context on the target thread following the task's lifecycle.

## Recommended Test Matrix

| Scenario | Key assertions |
|---|---|
| Parent and child succeed | Both start/stop; child has parent; current returns to parent after child |
| Child emits event | Event appears on child |
| Child fails and parent catches | Child has error; parent has no error |
| Child fails and propagates | Both child and parent have error |
| Exception inside child Scope | Child Scope closes; parent Scope restored |
| Exception inside parent Scope | Parent Scope closes; registry has no remaining current |
| Multiple nested Scopes | Closed in LIFO order |
| Scope across threads | Opened/closed on same thread or uses context propagation |
| Observation rejected by predicate | No actual Observation lifecycle; handlers not expected to run |
| Meter handler registered | Parent/child Timers have expected count and tags |
| Tracing handler registered | Span parent-child and error/events are correct |

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating child outside parent Scope without setting parent | Child trace becomes a standalone span | Create inside parent Scope or call `parentObservation` |
| Assuming parent-child implies nested Scopes | Test misses current-context bugs | Check parent relationship and current Observation separately |
| Catching exception at wrong layer | Parent marked errored despite business fallback, or child error lost | Place catch at the business handling boundary |
| Checking only that exception is thrown | Unknown which Observation recorded the error | Assert `hasError` on each Observation |
| Checking only that event exists | Event may have been attached to parent by mistake | Assert event on the specific Observation |
| Forgetting to close Scope | Current Observation leaks into next operation | Use try-with-resources |
| Closing parent before child | Scope stack corrupted | Close in LIFO order |
| Opening Scope on one thread, closing on another | ThreadLocal/context corrupted | Propagate context and open/close Scope inside same worker |
| Using `TestObservationRegistry` as a `MeterRegistry` | Cannot verify Timers or Counters | Combine with `SimpleMeterRegistry` and meter handler |
| Thinking `TestObservationRegistry` verifies span export | Misses bridge/exporter bugs | Add tracing tests with a test exporter |
| Creating the same Observation repeatedly in one test | Hard-to-determine context and test order | Create a separate registry for each test |
| Predicate accidentally rejects Observation | No callbacks despite registered handler | Check predicate and Observation name |
| Reusing an already stopped Observation | Lifecycle validator throws error or produces wrong telemetry | Create a new Observation per operation |

## Takeaways

- An Observation created within an active Scope automatically takes the current Observation as its parent if no other parent is set.
- You can call `parentObservation` to attach a parent explicitly when not creating the child inside the parent Scope.
- Parent-child relationship and current Scope are two separate things to test.
- `TestObservationRegistry` records contexts and provides AssertJ assertions for name, events, key-values, error, start, and stop.
- `ObservationValidator` is registered automatically to detect invalid lifecycles.
- When a child error is caught in the parent, the child can record an error while the parent still succeeds.
- When an exception propagates out of the parent, the parent can also record the same error.
- Scopes must be closed in LIFO order and on the same thread that opened them.
- Use try-with-resources to guarantee Scope closing when exceptions occur.
- `TestObservationRegistry` tests Observations; use `SimpleMeterRegistry` to test meters and a tracing test exporter to test spans.
- Context does not cross thread boundaries automatically; use Context Propagation or explicit parent attachment and proper worker Scope management.

A strong Observation test verifies both data and lifecycle: the child belongs to the right parent, errors and events appear in the right place, Scopes always close, and the current context is restored. When these conditions are checked automatically, traces and metrics accurately reflect application execution structure.

## References

- [Micrometer: Testing Observations](https://docs.micrometer.io/micrometer/reference/observation/testing.html) — `TestObservationRegistry`, AssertJ assertions, and `ObservationValidator`.
- [Micrometer: Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html) — Observation lifecycle, Scope, and `ObservationRegistry`.
- [Micrometer: Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html) — creating Observations, opening Scopes, error handling, and handlers.
- [Observation API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/Observation.html) — `parentObservation`, `observe`, `event`, `error`, and `Scope`.
- [ObservationRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/ObservationRegistry.html) — current Observation and current Scope.
- [Micrometer Tracing: Configuring with Micrometer Observation](https://docs.micrometer.io/tracing/reference/configuring.html) — linking Observation Scope with spans and ThreadLocals.
