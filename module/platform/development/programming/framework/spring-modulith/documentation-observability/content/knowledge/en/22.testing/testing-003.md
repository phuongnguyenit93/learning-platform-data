# Testing Module Entry Observations

## 1. Why Test Module Entry Observations?

Spring Modulith can observe when a component belonging to an application module's API is invoked. This observation records the module being entered, the invocation type, and the executed method. When Micrometer Tracing is present, the observation can become a span in a trace; when a meter handler is present, it can also produce a Timer metric.

Suppose a Spring Boot application has `order`, `inventory`, and `payment` modules. An order placement request might call:

```text
OrderController
  └── OrderManagement.placeOrder()
      ├── InventoryManagement.reserve()
      └── PaymentManagement.authorize()
```

The module graph shows how modules depend on one another. Module entry observations show at runtime which module an invocation enters. Observation testing verifies that instrumentation is actually activated, attaches the right metadata, and completes its lifecycle properly when a method succeeds or throws an error.

This lesson **"Testing Module Entry Observations"** belongs to the **Testing** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This module covers using Spring Modulith to generate documentation of application module boundaries and observe interactions between parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Distinguish module structure verification from runtime observation testing.
2. Use `@ApplicationModuleTest` to bootstrap a module in test scope.
3. Use `TestObservationRegistry` to verify that module entry observations are created and stopped.
4. Check the low-cardinality keys and high-cardinality key of an observation.
5. Test success, exception, and event listener cases.
6. Distinguish observation tests, Timer metric tests, and trace exporter tests.
7. Diagnose missing observations caused by unproxied beans, wrong registries, or disabled instrumentation.

## 2. Which Components Does a Module Entry Observation Pass Through?

Spring Modulith observability instruments Spring components belonging to an application module's API. Modulith's bean post-processor decorates observed components with an interceptor. When a call goes through the Spring bean proxy, the interceptor creates a `MODULE_ENTRY` observation and attaches module information.

General flow:

```mermaid
flowchart TD
    A["Test invokes module Spring bean"] --> B["Spring proxy / Modulith interceptor"]
    B --> C["Create MODULE_ENTRY observation"]
    C --> D["ObservationRegistry"]
    D --> E["ObservationHandler"]
    E --> F["TestObservationRegistry stores context"]
    E --> G["Meter handler creates Timer"]
    E --> H["Tracing handler creates span"]
    F --> I["Assert observation and key-values"]
    G --> J["Assert Timer in MeterRegistry"]
    H --> K["Assert span in exporter/backend test"]
```

Each layer has a distinct responsibility:

| Component | Responsibility | What to check |
| --- | --- | --- |
| Module bean proxy | Intercepts calls entering the module API | Test calls the Spring-managed bean through its proxy |
| `ModulithObservations.MODULE_ENTRY` | Defines the observation for module entry | Observation has the right name and metadata |
| `ObservationRegistry` | Receives the observation lifecycle | Modulith uses the registry that the test is inspecting |
| `ObservationHandler` | Handles start, stop, error, and scope | Appropriate handler is registered |
| `TestObservationRegistry` | Stores observations for assertions | Observation started/stopped and has expected keys |
| Meter handler | Converts observations into metrics | Timer is recorded in MeterRegistry |
| Tracing handler | Converts observations into spans | Span is exported if tracer/exporter is configured |

A test can verify that an observation is created without proving that a span reached a backend. To verify exporting, you also need to test a span exporter or trace backend test.

## 3. What Keys Does an Observation Have?

Spring Modulith defines the `MODULE_ENTRY` observation in `ModulithObservations`. Keys are grouped by cardinality:

| Key | Cardinality | Meaning | Example |
| --- | --- | --- | --- |
| `module.identifier` | Low | Technical identifier of the module | `inventory` |
| `module.name` | Low | Display name of the module | `Inventory Management` |
| `module.invocation-type` | Low | Invocation type | `bean` or `event listener` |
| `module.method` | High | Executed method | `reserve` |

Low-cardinality keys are suitable for grouping metrics and filtering dashboards. The high-cardinality key is helpful when investigating specific spans, but should not be added to Prometheus labels by default.

In code, use the official enum keys to avoid hard-coding names:

```java
ModulithObservations.MODULE_ENTRY.getName();

ModulithObservations.LowKeys.MODULE_IDENTIFIER.asString();
ModulithObservations.LowKeys.MODULE_NAME.asString();
ModulithObservations.LowKeys.INVOCATION_TYPE.asString();

ModulithObservations.HighKeys.MODULE_METHOD.asString();
```

Taking observation and key names from the API keeps tests less coupled to literal strings. When upgrading Spring Modulith or Micrometer, the compiler and API docs help detect changes earlier.

## 4. Choosing the Right Test Type

Not every test mentioning modules tests module entry observations:

| Test type | Tool | What does it verify? |
| --- | --- | --- |
| Architecture verification | `ApplicationModules.verify()` | Are module dependencies and boundaries valid? |
| Module integration test | `@ApplicationModuleTest` | Does the module start and behave properly in module scope? |
| Observation test | `TestObservationRegistry` | Is the module entry observation created, tagged with keys, and stopped properly? |
| Metrics test | `MeterRegistry` | Is the Timer/counter recorded with expected tags? |
| Tracing test | In-memory exporter or test span handler | Is the span created, parent-linked, and exported properly? |
| Actuator test | HTTP integration test | Does the endpoint expose observation data as expected? |

A complete test suite typically combines module integration tests with observation assertions. Do not use `ApplicationModules.verify()` as proof that module entry spans are working; static structural checks and runtime instrumentation serve two different goals.

## 5. Preparing Test Dependencies

Gradle example using compatible Spring Boot and Spring Modulith BOMs:

```groovy
dependencies {
    // Runtime instrumentation for module entry observations
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"

    // Support for @ApplicationModuleTest and Modulith test utilities
    testImplementation "org.springframework.modulith:spring-modulith-starter-test"

    // TestObservationRegistry and assertions for Micrometer Observation
    testImplementation "io.micrometer:micrometer-observation-test"
}
```

The Insight starter provides Spring Modulith observability support along with Actuator integration. If the application only needs observability and does not need the module Actuator, you can choose an appropriate observability dependency instead of Insight; this lab uses Insight for a common, consistent configuration.

Do not pin individual dependency versions if the project already manages versions via Spring Boot/Spring Modulith BOMs. Check the compatibility matrix for your project version before adding starters.

## 6. Writing Module Integration Tests with @ApplicationModuleTest

`@ApplicationModuleTest` boots the module containing the test class's package. By default, `STANDALONE` mode includes only the current module in the test context. You can choose:

| Bootstrap mode | Scope |
| --- | --- |
| `STANDALONE` | Current module |
| `DIRECT_DEPENDENCIES` | Current module and its direct dependencies |
| `ALL_DEPENDENCIES` | Current module and all transitive dependencies |

If the module has a bean dependency on another module while the test runs in `STANDALONE` mode, the context may fail to start. Typically, mock components from dependent modules when the goal is testing the current module; widen the bootstrap mode when you want to test true cross-module integration.

Place the test class in the module package, for example:

```java
package com.example.shop.inventory;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class InventoryIntegrationTests {
    // Test cases
}
```

Tests should invoke Spring-managed beans via constructor injection or `@Autowired`. Do not instantiate services with `new InventoryManagement(...)` because that bypasses Spring Modulith's bean post-processor and proxy.

## 7. Using TestObservationRegistry to Verify Observations

`TestObservationRegistry` is a registry designed for testing that records observation lifecycles and contexts. Micrometer provides fluent assertions such as `hasObservationWithNameEqualTo(...)`, `hasBeenStarted()`, `hasBeenStopped()`, and key-value checks.

To have Spring Modulith use the test registry, provide a `TestObservationRegistry` bean as the primary registry in the test context:

```java
package com.example.shop.inventory;

import io.micrometer.observation.tck.TestObservationRegistry;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class ObservationTestConfiguration {

    @Bean
    @Primary
    TestObservationRegistry testObservationRegistry() {
        return TestObservationRegistry.create();
    }
}
```

Import the configuration into the module test:

```java
package com.example.shop.inventory;

import io.micrometer.observation.tck.TestObservationRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(ObservationTestConfiguration.class)
class InventoryObservationTests {

    @Autowired
    InventoryManagement inventory;

    @Autowired
    TestObservationRegistry observationRegistry;

    @Test
    void createsModuleEntryObservation() {
        inventory.reserve("SKU-42");

        // Assert observation in the next section.
    }
}
```

The `@Primary` bean ensures components requiring `ObservationRegistry` receive the test registry. If the project has a custom observation registry or multiple contexts, verify the actual registry used by Modulith auto-configuration; merely injecting a registry into the test is not enough if the interceptor is using a different registry.

### 7.1. Asserting Name, Lifecycle, and Low-Cardinality Keys

Example assertion:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.modulith.observability.ModulithObservations;

assertThat(observationRegistry)
    .doesNotHaveAnyRemainingCurrentObservation()
    .hasObservationWithNameEqualTo(
        ModulithObservations.MODULE_ENTRY.getName()
    )
    .that()
    .hasBeenStarted()
    .hasBeenStopped()
    .hasLowCardinalityKeyValue(
        ModulithObservations.LowKeys.MODULE_IDENTIFIER.asString(),
        "inventory"
    )
    .hasLowCardinalityKeyValue(
        ModulithObservations.LowKeys.INVOCATION_TYPE.asString(),
        "bean"
    );
```

This assertion confirms:

1. No observation scope is left open on the current thread.
2. An observation of the module entry type exists.
3. The observation was started and stopped.
4. The module identifier is `inventory`.
5. The invocation came from a bean API.

If the module has a custom display name, you can also check `MODULE_NAME`. Avoid relying on the display name in routing logic or metric queries if the identifier is sufficient for identification.

### 7.2. Asserting the High-Cardinality Method Key

The executed method is recorded in the high-cardinality key:

```java
ModulithObservations.HighKeys.MODULE_METHOD.asString()
```

Its value may depend on the convention/version and how the method is described. In tests, verify the value according to the convention your application commits to; do not copy an example string and assume every version returns the exact same format.

If the application provides a custom `ModulithObservationConvention`, tests should verify that convention rather than tying tests to the default convention.

## 8. Testing Success and Exception Observations

A module entry observation must stop whether the method returns normally or throws an exception. This is important because an unclosed observation lifecycle can leak scopes or tracing context into subsequent processing.

Example module service:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryManagement {

    public void reserve(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        // Reserve inventory.
    }
}
```

Success test:

```java
@Test
void recordsSuccessfulModuleEntry() {
    inventory.reserve("SKU-42");

    assertThat(observationRegistry)
        .hasObservationWithNameEqualTo(
            ModulithObservations.MODULE_ENTRY.getName()
        )
        .that()
        .hasBeenStarted()
        .hasBeenStopped();
}
```

Exception test:

```java
@Test
void recordsModuleEntryFailure() {
    assertThatThrownBy(() -> inventory.reserve(" "))
        .isInstanceOf(IllegalArgumentException.class);

    assertThat(observationRegistry)
        .hasObservationWithNameEqualTo(
            ModulithObservations.MODULE_ENTRY.getName()
        )
        .that()
        .hasBeenStarted()
        .hasBeenStopped();
}
```

In real tests, clear the registry before each test or use a dedicated context/registry to prevent observations from previous tests from making assertions ambiguous. When an operation calls multiple modules, multiple observations with the same name may exist; use predicate/metadata assertions to select the right observation rather than only checking that "an observation exists." The example above checks that the exception is thrown and the observation stopped; if you need to verify error tags or span status, check the corresponding `MeterRegistry`/tracing handler separately.

## 9. Testing Event Listener Invocations

Module entry observations do not appear only when calling bean APIs; module event listeners can also be observed. The corresponding invocation type value is `event listener`.

When events are processed asynchronously or transactionally, do not publish an event and assert immediately. Use `Scenario` inside `@ApplicationModuleTest` to describe the stimulus, completion condition, and assertions:

```java
@ApplicationModuleTest
class OrderEventObservationTests {

    @Test
    void observesModuleEventListener(Scenario scenario) {
        scenario.publish(new OrderPlaced("order-42"))
            .andWaitForStateChange(() -> orderProjection.find("order-42"))
            .andVerify(result -> assertThat(result).isPresent());
    }
}
```

After the scenario completes, verify that the observation has:

- Observation name equal to `ModulithObservations.MODULE_ENTRY.getName()`.
- `MODULE_IDENTIFIER` equal to the identifier of the module containing the listener.
- `INVOCATION_TYPE` equal to `event listener`.
- Lifecycle stopped.

`Scenario` executes the stimulus inside a transaction callback so that events are delivered to transactional listeners. This means database changes created by the stimulus may not roll back automatically like standard test transactions; clean up using Scenario's API or explicit data cleanup.

If the listener resides in a different module from the test, choose the appropriate bootstrap mode/includes and ensure the listener bean is present in the test context. Do not open the entire application if you only need to test one module and out-of-scope dependencies can be mocked.

## 10. Testing Timer Metrics Separately from Observations

`TestObservationRegistry` proves that an observation is created and handled. It does not by itself prove that a Timer metric is recorded in a Prometheus registry.

To test metrics:

1. Use an appropriate `MeterRegistry`, such as `SimpleMeterRegistry` in tests.
2. Register `DefaultMeterObservationHandler` on the exact `ObservationRegistry` in use.
3. Invoke the module bean through the Spring proxy.
4. Query the Timer by meter name and low-cardinality tags.

Illustrative example when a test manually configures the registry and handler:

```java
MeterRegistry meters = new SimpleMeterRegistry();
ObservationRegistry observations = ObservationRegistry.create();

observations.observationConfig()
    .observationHandler(
        new DefaultMeterObservationHandler(meters)
    );
```

In a Spring Boot integration test, prefer checking the `MeterRegistry` and observation registry actually used by the application context; avoid creating a separate registry in the test that is not wired into the Modulith interceptor.

With the default convention, the Timer meter is named `module.invocations`. Example assertion:

```java
Timer timer = meterRegistry.find("module.invocations")
    .tag("module.identifier", "inventory")
    .timer();

assertThat(timer).isNotNull();
assertThat(timer.count()).isEqualTo(1);
```

Meter/tag names may be normalized by the registry or change when the application supplies a custom convention. Verify via `/actuator/metrics/module.invocations` and test against the exact schema committed to by the project.

## 11. Testing Spans and Exporters

Creating an observation does not mean a span has been exported. To test tracing end-to-end, configure a tracer bridge and exporter for testing:

- With OpenTelemetry, use an in-memory span exporter/test exporter and query finished spans.
- With Brave, use an appropriate test span handler/recorder.
- Call the module bean through the Spring context, then check that the span has the expected name, trace ID, parent span ID, attributes, and status.
- If the test crosses an HTTP request or message boundary, verify that context is propagated to the next service/consumer.

Do not use `TestObservationRegistry` in place of span exporter assertions. The test registry verifies Observation lifecycle and key-values; it does not guarantee that the tracing handler or exporter sent the span.

When testing module entry spans in a trace:

1. Confirm that the span corresponding to module entry is present.
2. Confirm that the span carries the right module identifier.
3. Confirm the parent/child relationship is right when modules are called in nested fashion.
4. Confirm the error status when a method throws an exception.
5. Confirm the span has ended and the exporter has flushed before asserting.
6. Do not require every trace to always appear if sampling in the test is not set deterministically.

In tests that need to inspect spans, configure 100% sampling or a deterministic test sampler to avoid flaky results. This is a test-only configuration, not a production sampling recommendation.

## 12. What Observation Tests Do Not Automatically Verify

| What you want to verify | Is an observation test enough? | What else is needed |
| --- | --- | --- |
| Modulith interceptor creates the observation | Yes | `TestObservationRegistry` |
| Observation has the right module identifier/type | Yes | Low-cardinality key assertions |
| Observation stops after the method | Yes | Lifecycle assertions |
| Timer metric is recorded | Not by default | `MeterRegistry` + meter handler |
| Span is exported | No | In-memory exporter or test span handler |
| Trace context over HTTP | No | HTTP integration test and header/parent span checks |
| Event listener processed the event | Not via observation alone | `Scenario` or business outcome assertions |
| Module dependencies are valid | No | `ApplicationModules.verify()` |
| Actuator endpoint returns module graph | No | HTTP/Actuator integration test |

This separation prevents tests from giving the false impression that "observability is tested" when only one segment of the pipeline has been verified.

## 13. Reasons Tests May Not See Observations

| Symptom | Common cause | How to resolve |
| --- | --- | --- |
| No `MODULE_ENTRY` observation | Missing Modulith observability runtime dependency | Add compatible Insight/observability support |
| Bean exists but no module entry | Bean is not part of an observed API or test calls an object created with `new` | Call a Spring-managed component exposed by the module |
| Test registry records no observations | Modulith interceptor uses a different registry | Check `ObservationRegistry` beans and context injection |
| Observation has name but lacks module keys | Custom convention/filter altered metadata | Check `ModulithObservationConvention` and filters |
| Observation starts but never stops | Async method or incomplete scope/lifecycle | Wait for completion properly and check lifecycle |
| Module test context fails to start | Module needs a bean from another module while using STANDALONE | Mock the dependency or pick an appropriate bootstrap mode |
| Observation exists but no Timer | Missing matching meter handler/registry | Check `DefaultMeterObservationHandler` |
| Observation exists but no span | Missing tracing handler/bridge or sampling dropped the span | Check tracer, handler, and sampler |
| Span exists but not seen in backend | Exporter/collector has not flushed or endpoint failed | Use an in-memory exporter in tests or inspect the exporter |
| Event listener test finishes too early | Event is handled asynchronously/transactionally | Use `Scenario` and a completion condition |
| Assertion sees multiple observations with same name | Operation calls multiple modules or tests share a context | Filter by module identifier/invocation type and reset the registry |

### Investigation Flow

```mermaid
flowchart TD
    A["Module entry observation missing"] --> B{"Is Insight/observability runtime present?"}
    B -- "No" --> C["Add runtime instrumentation"]
    B -- "Yes" --> D{"Does the call go through a Spring bean API?"}
    D -- "No" --> E["Call the bean via ApplicationContext/proxy"]
    D -- "Yes" --> F{"Do Modulith and the test use the same ObservationRegistry?"}
    F -- "No" --> G["Check registry beans and @Primary test bean"]
    F -- "Yes" --> H{"Is an observation handler storing context?"}
    H -- "No" --> I["Register TestObservationRegistry/handler"]
    H -- "Yes" --> J["Check predicates, filters, and lifecycle"]
```

## 14. Lab

Practice with an `inventory` module that exposes the API bean `InventoryManagement.reserve(...)`:

1. Add the Insight starter at runtime and the Modulith test starter in test scope.
2. Add `micrometer-observation-test` for `TestObservationRegistry`.
3. Create a test class in package `com.example.shop.inventory` and annotate it with `@ApplicationModuleTest`.
4. Import a `@TestConfiguration` providing `TestObservationRegistry` as a `@Primary` bean.
5. Inject `InventoryManagement` from the Spring context and call `reserve("SKU-42")`.
6. Assert that an observation exists with the name from `ModulithObservations.MODULE_ENTRY.getName()`.
7. Assert that the observation started/stopped and has `MODULE_IDENTIFIER=inventory`, `INVOCATION_TYPE=bean`.
8. Call the method with invalid input; assert that an exception is thrown and the observation stops.
9. Create an event listener in the module; use `Scenario` to wait for processing and verify `INVOCATION_TYPE=event listener`.
10. If Timer testing is needed, attach a meter handler and assert the `module.invocations` meter on the context's registry.
11. If trace testing is needed, configure an in-memory exporter and verify spans and parent relationships separately.
12. Run tests with the required real beans/dependencies; mock other modules when cross-module integration is not the goal.

Completion checklist:

- [ ] Distinguish architecture verification, module integration tests, and observation tests.
- [ ] Use `@ApplicationModuleTest` inside the package of the module under test.
- [ ] Use the exact `TestObservationRegistry` in the context used by the Modulith interceptor.
- [ ] Invoke the Spring-managed module API bean through its proxy.
- [ ] Assert the observation name via `ModulithObservations.MODULE_ENTRY`.
- [ ] Assert module identifier and invocation type.
- [ ] Assert that the observation starts and stops.
- [ ] Test both successful methods and methods throwing exceptions.
- [ ] Use `Scenario` for event listeners/transactional events.
- [ ] Separate observation assertions from Timer and span exporter assertions.
- [ ] Configure deterministic sampling in tracing tests.
- [ ] Do not conclude the module graph is valid solely because observations are created.

## 15. References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, and `Scenario`.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability, module entry spans, and metadata.
- [Spring Modulith — ModulithObservations API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.html): `MODULE_ENTRY`, low-cardinality and high-cardinality keys.
- [Spring Modulith — ModuleObservabilityBeanPostProcessor API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/ModuleObservabilityBeanPostProcessor.html): mechanism that decorates module beans to create module entry observations.
- [Micrometer — Testing Observations](https://docs.micrometer.io/micrometer/reference/observation/testing.html): `TestObservationRegistry` and fluent assertions.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): registry, handlers, predicates, filters, and lifecycle.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): ObservationRegistry and handlers in Spring Boot.
