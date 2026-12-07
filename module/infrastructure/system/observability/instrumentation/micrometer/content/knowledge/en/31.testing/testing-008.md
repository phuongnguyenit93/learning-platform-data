# TestObservationRegistry for Verifying Observation Lifecycle and Data

Micrometer Observation is the common instrumentation layer for operations such as handling requests, calling dependent services, or executing use cases. When testing, verifying only that a business method returns the expected result is insufficient: you need to know whether the Observation was created with the right name, started and stopped at the right moments, recorded an error on exceptions, and carried the expected key-values.

`TestObservationRegistry` belongs to Micrometer Observation's testing module. It provides a test registry alongside assertions for inspecting emitted Observations. As a result, you can verify instrumentation without sending metrics to Prometheus, exporting spans to Zipkin, or starting a tracing backend.

## 1. What Problem Does TestObservationRegistry Solve?

A service may use Observation to instrument an operation:

~~~java
Observation.createNotStarted("business.checkout", observationRegistry)
    .lowCardinalityKeyValue("channel", "web")
    .observe(() -> checkoutService.execute(command));
~~~

This code can run properly from a business perspective while still having instrumentation bugs:

- The Observation name was changed unintentionally.
- A low-cardinality key-value used to group metrics is missing.
- The Observation was not stopped when an exception occurred.
- Errors were not reported via `observation.error(...)`.
- Code created an Observation but did not go through the expected lifecycle.
- A refactor dropped the Observation or created duplicate Observations.

`TestObservationRegistry` enables checking these behaviors at the Observation level. It records created Observations and provides assertions on names, lifecycle states, and context data.

~~~mermaid
flowchart TD
    A["Unit test"] --> B["Service / instrumentation"]
    B --> C["ObservationRegistry"]
    C --> D["TestObservationRegistry"]
    D --> E["Records Observations and lifecycle"]
    E --> F["TestObservationRegistryAssert"]
    F --> G["Verify name, state, key-values"]
~~~

This tests at the Observation API layer. It does not prove that a Prometheus scrape endpoint works, an exporter delivers spans successfully, or a backend has stored telemetry.

## 2. Adding the Testing Dependency

With Gradle:

~~~kotlin
dependencies {
    implementation("io.micrometer:micrometer-observation")
    testImplementation("io.micrometer:micrometer-observation-test")
}
~~~

With Maven:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-observation</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-observation-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

In a Spring Boot application, Spring Boot BOM dependency management should govern Micrometer versions. Do not set a separate version for `observation-test` that differs from `observation` used in the application.

Classes commonly used in this article:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.tck.TestObservationRegistry;
import io.micrometer.observation.tck.TestObservationRegistryAssert;
~~~

The test artifact only needs `test` scope. Do not package `TestObservationRegistry` into the application's runtime artifact.

## 3. Creating TestObservationRegistry

Create a registry per test so recorded Observations remain isolated:

~~~java
TestObservationRegistry observationRegistry =
    TestObservationRegistry.create();
~~~

Then pass the registry into the service or instrumentation under test. If the service accepts `ObservationRegistry` via its constructor, you can inject `TestObservationRegistry` directly since it implements the `ObservationRegistry` abstraction.

Do not use a shared static `TestObservationRegistry` across multiple tests. A shared registry can retain Observations from earlier tests and make assertions depend on execution order.

Example of a small service:

~~~java
public class CheckoutService {

    private final ObservationRegistry observationRegistry;

    public CheckoutService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        return Observation.createNotStarted(
                "business.checkout",
                observationRegistry
            )
            .lowCardinalityKeyValue("channel", command.channel())
            .observe(() -> performCheckout(command));
    }

    private CheckoutResult performCheckout(CheckoutCommand command) {
        // Perform validation, calculate fees, and save the order.
        return new CheckoutResult();
    }
}
~~~

The service depends only on `ObservationRegistry`. Thus, tests can pass `TestObservationRegistry`, while the real application uses the registry configured by Spring Boot.

## 4. Verifying That an Observation Was Created, Started, and Stopped

Basic test:

~~~java
import io.micrometer.observation.tck.TestObservationRegistry;
import io.micrometer.observation.tck.TestObservationRegistryAssert;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {

    @Test
    void recordsCheckoutObservation() {
        TestObservationRegistry registry =
            TestObservationRegistry.create();
        CheckoutService service = new CheckoutService(registry);

        service.checkout(new CheckoutCommand("web"));

        TestObservationRegistryAssert.assertThat(registry)
            .hasObservationWithNameEqualTo("business.checkout")
            .that()
            .hasBeenStarted()
            .hasBeenStopped()
            .hasLowCardinalityKeyValue("channel", "web");
    }
}
~~~

The assertion verifies:

- There is an Observation named `business.checkout`.
- The Observation was started.
- The Observation was stopped.
- The context contains low-cardinality key-value `channel=web`.

This directly tests instrumentation at the service boundary. If code accidentally drops the Observation call or changes its name, the test fails even though business logic still returns the right result.

## 5. Checking Low-Cardinality and High-Cardinality Key-Values

An Observation can carry two groups of key-values:

| Type | Purpose | Examples |
| --- | --- | --- |
| Low-cardinality | Used for metrics dimensions; bounded number of values | `channel=web`, `outcome=success` |
| High-cardinality | Used for tracing or per-operation diagnostics | `order.id`, `request.id` |

Instrumentation example:

~~~java
Observation.createNotStarted("business.checkout", registry)
    .lowCardinalityKeyValue("channel", "web")
    .lowCardinalityKeyValue("outcome", "success")
    .highCardinalityKeyValue("order.id", "order-123")
    .observe(() -> checkout());
~~~

Tests can verify that key-values were attached properly:

~~~java
TestObservationRegistryAssert.assertThat(registry)
    .hasObservationWithNameEqualTo("business.checkout")
    .that()
    .hasLowCardinalityKeyValue("channel", "web")
    .hasLowCardinalityKeyValue("outcome", "success")
    .hasHighCardinalityKeyValue("order.id", "order-123");
~~~

Do not turn order IDs or request IDs into low-cardinality key-values. Tests can assert key-value classification to prevent an instrumentation change from accidentally putting identifiers into metrics labels.

For sensitive data, also check whether the value is placed into the Observation at all. High-cardinality does not mean safe; values may still be recorded into spans or telemetry backends.

## 6. Verifying Success and Error Paths

When an operation fails, instrumentation must report the error to the Observation and then complete the lifecycle. The `observe(...)` API generally manages the lifecycle for synchronous code, including reporting the error and stopping when an exception escapes the callback.

Service example:

~~~java
public Receipt pay(PaymentCommand command) {
    return Observation.createNotStarted(
            "business.payment",
            observationRegistry
        )
        .lowCardinalityKeyValue("operation", "authorize")
        .observe(() -> paymentGateway.authorize(command));
}
~~~

Error-path test:

~~~java
@Test
void recordsPaymentFailure() {
    TestObservationRegistry registry =
        TestObservationRegistry.create();
    PaymentGateway gateway = command -> {
        throw new PaymentUnavailableException();
    };
    PaymentService service = new PaymentService(registry, gateway);

    assertThatThrownBy(() -> service.pay(new PaymentCommand()))
        .isInstanceOf(PaymentUnavailableException.class);

    TestObservationRegistryAssert.assertThat(registry)
        .hasObservationWithNameEqualTo("business.payment")
        .that()
        .hasBeenStarted()
        .hasBeenErrored()
        .hasBeenStopped();
}
~~~

The test verifies that the exception still propagates to the caller and that the Observation enters an errored state before stopping. If your Micrometer version uses a different assertion DSL for error states, you can use an `ObservationHandler` recording `onError` and `onStop` callbacks to check the same behavior.

Do not only assert that the exception is thrown. A service can propagate the exception correctly yet forget to notify the Observation when managing the lifecycle manually.

## 7. Testing Observation.event(...)

Events mark milestones occurring inside an operation, such as reserving inventory or calling a payment provider. An event does not stop the Observation.

For example:

~~~java
Observation observation = Observation.createNotStarted(
    "business.checkout",
    registry
);

observation.start();
try (Observation.Scope scope = observation.openScope()) {
    observation.event(Observation.Event.of("inventory.reserved"));
    observation.event(Observation.Event.of("payment.authorized"));
} finally {
    observation.stop();
}
~~~

`TestObservationRegistry` can verify that the Observation was created and stopped. When you need to assert the exact list or order of events, add a small `ObservationHandler` in the test to collect `onEvent` callbacks.

~~~java
List<String> events = new ArrayList<>();

ObservationHandler<Observation.Context> eventRecorder =
    new ObservationHandler<>() {
        @Override
        public boolean supportsContext(Observation.Context context) {
            return true;
        }

        @Override
        public void onEvent(
            Observation.Event event,
            Observation.Context context
        ) {
            events.add(event.getName());
        }
    };

registry.observationConfig().observationHandler(eventRecorder);
~~~

After executing the operation:

~~~java
assertThat(events).containsExactly(
    "inventory.reserved",
    "payment.authorized"
);
~~~

This handler complements `TestObservationRegistry`. It does not replace the test registry; the test registry still records Observations and lifecycle assertions, while the recorder verifies specific events.

## 8. Verifying Scope Opening and Closing

A `Scope` makes an Observation the current context for the running code block. If instrumentation relies on `Scope` to establish parent-child relationships or access the current observation, tests should verify both opening and closing.

`TestObservationRegistryAssert` focuses on Observation lifecycle and context. To verify `Scope` callbacks, use a handler collecting events:

~~~java
List<String> scopeEvents = new ArrayList<>();

ObservationHandler<Observation.Context> scopeRecorder =
    new ObservationHandler<>() {
        @Override
        public boolean supportsContext(Observation.Context context) {
            return true;
        }

        @Override
        public void onScopeOpened(Observation.Context context) {
            scopeEvents.add("opened:" + context.getName());
        }

        @Override
        public void onScopeClosed(Observation.Context context) {
            scopeEvents.add("closed:" + context.getName());
        }
    };

registry.observationConfig().observationHandler(scopeRecorder);
~~~

After running code that opens a scope:

~~~java
assertThat(scopeEvents).containsExactly(
    "opened:business.checkout",
    "closed:business.checkout"
);
~~~

This catches bugs where `Scope` is left unclosed. If a `Scope` is forgotten, the close callback does not appear and the context can leak into subsequent work on the same thread.

For nested scopes, test LIFO opening/closing order. The scope opened later must close first; when a child closes, the parent must become the current context again.

## 9. Testing Custom Observation.Context and ObservationHandler

Applications can define custom contexts to carry domain-specific data for an operation type:

~~~java
public final class PaymentContext extends Observation.Context {

    private final String provider;

    public PaymentContext(String provider) {
        this.provider = provider;
    }

    public String getProvider() {
        return provider;
    }
}
~~~

Specialized handler:

~~~java
public final class PaymentHandler
        implements ObservationHandler<PaymentContext> {

    private final List<String> callbacks;

    public PaymentHandler(List<String> callbacks) {
        this.callbacks = callbacks;
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof PaymentContext;
    }

    @Override
    public void onStart(PaymentContext context) {
        callbacks.add("start:" + context.getProvider());
    }

    @Override
    public void onError(PaymentContext context) {
        callbacks.add("error:" + context.getProvider());
    }

    @Override
    public void onStop(PaymentContext context) {
        callbacks.add("stop:" + context.getProvider());
    }
}
~~~

In the test, register the handler with the registry:

~~~java
List<String> callbacks = new ArrayList<>();
registry.observationConfig()
    .observationHandler(new PaymentHandler(callbacks));
~~~

Create the Observation using a supplier to provide the specialized context:

~~~java
Observation.createNotStarted(
        "payment.authorize",
        () -> new PaymentContext("provider-a"),
        registry
    )
    .observe(() -> paymentGateway.authorize(command));
~~~

Then check callbacks:

~~~java
assertThat(callbacks).containsExactly(
    "start:provider-a",
    "stop:provider-a"
);
~~~

Error-path tests should verify the error callback appears between start and stop. Specialized handlers should also test `supportsContext` to ensure they do not process HTTP or non-payment Observations.

## 10. Testing Multiple Handlers Receiving One Observation

An application may simultaneously use a metrics handler, tracing handler, and custom handler. Tests should verify that composite handlers are configured with the intended semantics.

With an all-matching strategy, every handler supporting the context is invoked. With first-matching, only the first matching handler is invoked. The two strategies serve different purposes:

| Strategy | Use case |
| --- | --- |
| All-matching | Metrics and tracing must both process the same Observation |
| First-matching | Handlers are mutually exclusive alternatives for the same context |

Tests can register two independent recorders, run one Observation, and verify both receive start/stop. If only one recorder receives callbacks, inspect the composite handler and registration order.

In Spring Boot, default metrics/tracing handlers may already be auto-configured. Before registering additional handlers, check what is already in the registry to avoid creating duplicate Timers or spans.

## 11. Testing Nested Observations

A use case may create a parent Observation and child Observations:

~~~java
Observation.createNotStarted("business.checkout", registry)
    .observe(() -> {
        Observation.createNotStarted("inventory.reserve", registry)
            .observe(() -> inventory.reserve(command.items()));

        Observation.createNotStarted("payment.authorize", registry)
            .observe(() -> payment.authorize(command.payment()));
    });
~~~

Tests can verify that each Observation name was created and completed. When you need to verify the parent-child relationship at the tracing layer, inspect spans/trace context using a tracing test exporter or appropriate test tracer. Merely seeing two Observations in `TestObservationRegistry` does not prove the child span has the right parent span.

Nested Observations also need verification that scopes close in order. If code manages scopes manually, use try-with-resources and verify with a scope recorder callback.

## 12. Testing Asynchronous Handling

Do not wrap `observe(...)` around a call that simply returns a `CompletableFuture` if you want to measure until the future completes. `observe(...)` manages a synchronous lifecycle around the callback; if the callback returns a future immediately, the Observation stops before background work finishes.

For asynchronous operations, keep the Observation open until terminal completion and only open a `Scope` around submission if needed:

~~~java
public CompletableFuture<Report> generate(ReportCommand command) {
    Observation observation = Observation.start(
        "business.report.generate",
        observationRegistry
    );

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

Tests complete the future and join before asserting:

~~~java
TestObservationRegistry registry = TestObservationRegistry.create();
AsyncReportService service = new AsyncReportService(
    registry,
    command -> CompletableFuture.completedFuture(new Report())
);

service.generate(new ReportCommand()).join();

TestObservationRegistryAssert.assertThat(registry)
    .hasObservationWithNameEqualTo("business.report.generate")
    .that()
    .hasBeenStarted()
    .hasBeenStopped();
~~~

For futures running on another executor, tests must wait for completion via `future`/`join` or an appropriate latch before reading results. Do not use `Thread.sleep` for synchronization because it creates flaky tests.

If you need to test context propagation across threads, `TestObservationRegistry` only verifies Observation lifecycle. Add Context Propagation or tracing integration tests on a real executor.

## 13. Using TestObservationRegistry in Spring Boot

In unit tests, the simplest approach is passing `TestObservationRegistry` directly into the service. In `@SpringBootTest`, the application typically already has an `ObservationRegistry` created by auto-configuration.

There are two strategies:

1. Test service behavior using `TestObservationRegistry` in standalone unit tests.
2. Test Spring Boot configuration using the real `ObservationRegistry` from the `ApplicationContext` and inspect the corresponding handlers/endpoints.

Do not arbitrarily replace the default `ObservationRegistry` with `TestObservationRegistry` across the entire context, because replacing the bean can remove auto-configured metrics or tracing handlers. If you need to test customizers or auto-configuration, use a context test with explicit configuration and inspect the registered handlers.

Example Spring Boot test verifying the registry bean exists:

~~~java
@SpringBootTest
class ObservationConfigurationTest {

    @Autowired
    ObservationRegistry observationRegistry;

    @Test
    void createsObservationRegistry() {
        assertThat(observationRegistry).isNotNull();
    }
}
~~~

This test only confirms Spring creates the registry. To verify a specific operation, invoke the service and inspect the corresponding handler, meter, or span.

## 14. Distinguishing Observation Tests from Metrics Tests and Tracing Tests

These tests verify different layers:

| Tool | What it verifies | What it does not prove |
| --- | --- | --- |
| `TestObservationRegistry` | Observation name, lifecycle, context, and key-values | Timer was exported or span reached backend |
| `SimpleMeterRegistry` | Counter, Gauge, Timer, and in-memory measurements | Prometheus naming or HTTP export |
| `PrometheusMeterRegistry` | Prometheus exposition and normalized metric names | Prometheus server scraped successfully |
| Tracing test exporter/reporter | Spans, attributes, parent-child, and test export payload | Production backend stored trace |
| End-to-end test with collector/backend | Telemetry path through receiver and test backend | Behavior across all production environments |

`TestObservationRegistry` does not replace other registry tests. It verifies the Observation contract emitted by instrumentation. If code creates the Observation properly but the meter handler is not configured, `TestObservationRegistry` can still pass while no Timer exists.

## 15. Common Testing Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Observation not found | Wrong name, code did not create Observation, or test did not call service | Check name and invoke the operation |
| Observation started but not stopped | Manual lifecycle missing `finally` or terminal callback | Ensure `stop` on all exit paths |
| Missing error state | Code did not call `observation.error(error)` | Report error before stopping |
| Missing low-cardinality key-value | Key-value attached on unexecuted branch or wrong key name | Assert exact key and value |
| Test passes yet no Timer exists | Meter handler not registered or test only used Observation registry | Add separate `MeterRegistry` test |
| Missing event | Event not emitted or recorder does not support context | Check `event` call and `supportsContext` |
| Scope not closed | Missing try-with-resources or close on error path | Use try-with-resources |
| Async test reads registry too early | Future has not completed yet | `join` or await terminal signal |
| Order-dependent tests | Mutable registry shared across tests | Create a fresh `TestObservationRegistry` per test |
| Context lacks parent | Scope/context propagation not set up | Verify scope and tracing/context integration |

## 16. Workflow for Writing Observation Tests

For each critical instrumentation point:

1. Create a new `TestObservationRegistry`.
2. Pass the registry into the service or component under test.
3. Execute the business operation.
4. Assert the Observation name.
5. Assert started and stopped states.
6. Assert error state on failure paths.
7. Assert low-cardinality and high-cardinality key-values per contract.
8. Use recorder handlers if verifying events or Scope callbacks.
9. For async operations, wait for terminal completion before asserting.
10. Write separate tests for `MeterRegistry`, tracing exporters, and export endpoints.

Test at least the success, error, timeout, cancellation, and async branches if the service supports them. You do not need to test every internal implementation detail; focus on the observability contract relied on by dashboards, alerts, and tracing.

## 17. Checklist

- [ ] `micrometer-observation-test` is on test scope.
- [ ] `observation-test` version matches Micrometer Observation in the app.
- [ ] Each test creates its own `TestObservationRegistry`.
- [ ] Service accepts `ObservationRegistry` via constructor or suitable abstraction.
- [ ] Observation name is verified accurately.
- [ ] Start/stop lifecycle is verified.
- [ ] Error paths are tested and exceptions still propagate to the caller.
- [ ] Low-cardinality and high-cardinality key-values match their intended roles.
- [ ] Event and Scope callbacks are tested when instrumentation uses them.
- [ ] Async tests await future/publisher completion before asserting.
- [ ] Metrics and tracing exports have appropriate separate tests.

`TestObservationRegistry` allows verifying Observations emitted by the application before data is turned into metrics or traces. It checks names, lifecycles, and contexts directly while catching missing stops, missing errors, or wrong key-values. Combining it with recorder handlers for events/scopes and separate registry/export tests forms a clear test suite across all instrumentation without confusing Observation lifecycles with backend telemetry storage.
