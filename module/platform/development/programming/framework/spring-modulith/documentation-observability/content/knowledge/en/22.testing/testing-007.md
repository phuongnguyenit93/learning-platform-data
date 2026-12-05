# Testing Observation Predicates

In a Spring Boot application, an observation can produce metrics and traces through Micrometer. Spring Modulith adds module entry observations to record interactions when one module calls another module's bean API or when an event listener is invoked. When a system has many kinds of operations, we often need to exclude certain observations from the pipeline: for example, internal health checks, a noisy group of operations, or a module that does not need tracing in a specific environment.

**ObservationPredicate** is the decision point for whether an observation is created as a real observation or becomes a **no-op observation**. Because predicates affect what metrics and tracing handlers receive, you should test both the allow/deny condition and how the predicate is registered with **ObservationRegistry**.

This lesson belongs to the **Testing** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module guides using Spring Modulith to document application module boundaries and observe interactions between parts of Spring Boot through the module graph, Actuator, event metrics, tracing, and context propagation. This lesson focuses on testing ObservationPredicate with Micrometer, Spring Boot, and ModulithContext.

> Examples use Spring Boot 4.2, Spring Modulith 2.2, and compatible Micrometer managed by the Spring Boot BOM. If your project uses Spring Boot 3.x, some test annotation names and auto-configuration APIs differ; follow the documentation for your project's exact version.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `ObservationPredicate` in the observation lifecycle.
2. Distinguish predicates, filters, conventions, and handlers.
3. Understand the meaning of real observations and no-op observations.
4. Write unit tests for predicates using `TestObservationRegistry`.
5. Verify that denied observations are not recorded while business logic still executes.
6. Test multiple predicates working together under AND semantics.
7. Test predicates based on `ModulithContext` and module identifiers.
8. Verify that Spring Boot automatically registers `ObservationPredicate` beans into `ObservationRegistry`.
9. Choose between property configuration and predicates depending on condition complexity.
10. Diagnose false-passing tests caused by using the wrong registry or only testing the `test()` method.

## 2. Where Does ObservationPredicate Operate?

Micrometer Observation uses `ObservationRegistry` to create and manage observations. When code creates an observation, the registry evaluates registered predicates. If all predicates return `true`, the observation is created normally. If any predicate returns `false`, Micrometer creates a no-op observation.

~~~mermaid
flowchart TD
    A["Code requests Observation creation"] --> B["ObservationRegistry"]
    B --> C{"Evaluate ObservationPredicates"}
    C -->|"All return true"| D["Real Observation"]
    C -->|"At least one false"| E["No-op Observation"]
    D --> F["ObservationHandler"]
    F --> G["Metrics / Tracing / Other Handlers"]
    E --> H["No lifecycle events sent to handlers"]
    D --> I["Business operation continues"]
    E --> I
~~~

Predicates decide **whether to record the observation**. They do not decide whether the business operation executes. For example, if a method is wrapped in `Observation.observe(...)` and a predicate rejects the observation, the method callback still runs; only the observation telemetry is skipped.

### 2.1. Predicate Signature

Micrometer interface:

~~~java
package io.micrometer.observation;

public interface ObservationPredicate {

    boolean test(String name, Observation.Context context);
}
~~~

Two meaningful inputs:

- `name`: the technical name of the observation.
- `context`: the context carrying observation metadata; may be a base `Observation.Context` or a specialized subtype.

A predicate should answer a small, deterministic, and fast question: should this observation be recorded?

### 2.2. Multiple Predicates Combine with AND

A registry can register multiple predicates. An observation is created only if **all** predicates allow it.

| Predicate A | Predicate B | Result |
| --- | --- | --- |
| `true` | `true` | Real observation |
| `true` | `false` | No-op |
| `false` | `true` | No-op |
| `false` | `false` | No-op |

Micrometer iterates through the predicates and stops at the first predicate returning `false`. Therefore, do not write predicates with side effects or dependencies on another predicate having run.

## 3. Distinguishing Predicate, Filter, Convention, and Handler

These components all participate in Observation but solve different problems.

| Component | Responsibility | Timing / effect |
| --- | --- | --- |
| `ObservationPredicate` | Allow or deny an observation | At observation creation; `false` creates a no-op |
| `ObservationFilter` | Modify `Observation.Context` | When the observation stops, before `onStop` handlers |
| `ObservationConvention` | Define default name and key-values | When constructing an observation by convention |
| `ObservationHandler` | React to lifecycle to create metrics, spans, or other behavior | On observation start/error/event/stop |

Examples:

- Do not want to record observations whose names start with `internal.`: use a predicate.
- Want to add a `region` tag to observations: use a filter or convention depending on your goal.
- Want to change observation names and define low/high cardinality keys: use a convention.
- Want to create timers or spans: use a handler.

**Do not use `ObservationFilter` in place of a predicate.** Filters modify the context of an already created observation; predicates prevent the observation from being recorded in the first place.

## 4. Configuring Predicates in Spring Boot

Spring Boot automatically registers beans of the following types with `ObservationRegistry`:

- `ObservationPredicate`
- `GlobalObservationConvention`
- `ObservationFilter`
- `ObservationHandler`

Therefore, in Spring Boot applications, predicates are typically declared as beans.

### 4.1. Predicate Rejecting Observations by Name

Example rejecting observations with the `internal.` prefix:

~~~java
package com.example.shop.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationPredicate;
import org.springframework.stereotype.Component;

@Component
class IgnoreInternalObservations implements ObservationPredicate {

    @Override
    public boolean test(String name, Observation.Context context) {
        return name == null || !name.startsWith("internal.");
    }
}
~~~

The condition is written null-safely to avoid errors when an observation name has no value. With this predicate:

- `internal.health` is denied.
- `internal.cache.lookup` is denied.
- `orders.create` is allowed.
- `payments.authorize` is allowed.

### 4.2. Using Properties When Only Prefix Filtering Is Needed

Spring Boot provides the `management.observations.enable` property to suppress observations by prefix:

~~~yaml
management:
  observations:
    enable:
      denied:
        prefix: false
      another:
        denied:
          prefix: false
~~~

The configuration above suppresses observations whose names start with `denied.prefix` or `another.denied.prefix`.

If you only need to enable/disable by prefix, properties keep configuration simple. If you need to inspect `Observation.Context`, module identifiers, or combined conditions, use an `ObservationPredicate` bean.

### 4.3. Predicates Are Not a Security Policy

Do not use predicates to replace authorization or protect sensitive data. A predicate only decides whether a telemetry observation is recorded. It does not prevent users from calling an API, does not block a method from running, and does not erase data logged in another pipeline.

## 5. Preparing Test Dependencies

To test observations without connecting to Prometheus, Zipkin, or a tracing backend, use `TestObservationRegistry` from `micrometer-observation-test`.

Gradle example:

~~~gradle
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.micrometer:micrometer-observation-test'
}
~~~

Dependency roles:

- `spring-modulith-starter-insight`: enables Actuator and Spring Modulith observability support at runtime.
- `spring-modulith-observability-api`: needed at compile scope if predicate code accesses `ModulithContext` or Modulith observability APIs.
- `spring-boot-starter-test`: JUnit Jupiter, AssertJ, Mockito, and Spring Test.
- `micrometer-observation-test`: provides `TestObservationRegistry` and observation assertions.

Versions should be managed by compatible Spring Boot and Spring Modulith BOMs. Do not manually assign a Micrometer version different from the BOM-managed version without verifying compatibility.

## 6. Unit Testing with TestObservationRegistry

`TestObservationRegistry` is a registry built for testing. It records created observations and registers a validator that checks lifecycle usage, such as preventing `stop()` before `start()` or out-of-order lifecycle calls.

### 6.1. Writing the Predicate Under Test

~~~java
package com.example.shop.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationPredicate;

class IgnoreInternalObservations implements ObservationPredicate {

    @Override
    public boolean test(String name, Observation.Context context) {
        return name == null || !name.startsWith("internal.");
    }
}
~~~

### 6.2. Verifying That Denied Observations Become No-Ops

~~~java
package com.example.shop.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.tck.TestObservationRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class IgnoreInternalObservationsTests {

    @Test
    void shouldCreateNoopObservationForInternalName() {
        TestObservationRegistry registry = TestObservationRegistry.create();
        registry.observationConfig()
                .observationPredicate(new IgnoreInternalObservations());

        Observation observation = Observation.start("internal.health", registry);

        assertThat(observation.isNoop()).isTrue();
    }
}
~~~

The `isNoop()` assertion confirms that the predicate participated in observation creation. Merely calling `predicate.test(...)` and asserting the boolean result is insufficient to prove the registry actually uses the predicate.

### 6.3. Verifying That Allowed Observations Are Recorded

~~~java
@Test
void shouldRecordObservationWhenNameIsAllowed() {
    TestObservationRegistry registry = TestObservationRegistry.create();
    registry.observationConfig()
            .observationPredicate(new IgnoreInternalObservations());

    Observation observation = Observation.start("orders.create", registry);

    assertThat(observation.isNoop()).isFalse();

    observation.stop();

    assertThat(registry)
            .hasObservationWithNameEqualTo("orders.create")
            .that()
            .hasBeenStarted()
            .hasBeenStopped();
}
~~~

This test verifies both sides of the rule:

1. Allowed observations do not become no-ops.
2. The start/stop lifecycle is recorded by `TestObservationRegistry`.

### 6.4. Verifying That Business Logic Still Runs When an Observation Is Skipped

This is an important test to avoid misunderstanding predicate semantics:

~~~java
@Test
void shouldStillExecuteBusinessCodeWhenObservationIsNoop() {
    TestObservationRegistry registry = TestObservationRegistry.create();
    registry.observationConfig()
            .observationPredicate(new IgnoreInternalObservations());

    AtomicBoolean businessCodeExecuted = new AtomicBoolean(false);

    Observation.createNotStarted("internal.health", registry)
            .observe(() -> businessCodeExecuted.set(true));

    assertThat(businessCodeExecuted).isTrue();
}
~~~

The predicate suppresses telemetry for `internal.health`; the callback still executes. If you need to block a business operation, use appropriate validation, authorization, or business rules.

## 7. Testing Predicates Based on Observation.Context

The observation name alone is not always enough to decide. Some operations share a name while having different contexts. You can write predicates based on a context subtype or data inside the context.

Example custom business context:

~~~java
class PaymentObservationContext extends Observation.Context {

    private final String paymentChannel;

    PaymentObservationContext(String paymentChannel) {
        this.paymentChannel = paymentChannel;
    }

    String getPaymentChannel() {
        return paymentChannel;
    }
}
~~~

Predicate rejecting observations for the test channel:

~~~java
class IgnoreTestPaymentObservations implements ObservationPredicate {

    @Override
    public boolean test(String name, Observation.Context context) {
        if (!(context instanceof PaymentObservationContext paymentContext)) {
            return true;
        }

        return !"TEST".equals(paymentContext.getPaymentChannel());
    }
}
~~~

Testing both cases:

~~~java
@Test
void shouldIgnoreTestPaymentChannel() {
    TestObservationRegistry registry = TestObservationRegistry.create();
    registry.observationConfig()
            .observationPredicate(new IgnoreTestPaymentObservations());

    PaymentObservationContext testContext =
            new PaymentObservationContext("TEST");

    Observation ignored = Observation.start(
            "payment.authorize", () -> testContext, registry);

    assertThat(ignored.isNoop()).isTrue();
}

@Test
void shouldKeepProductionPaymentChannel() {
    TestObservationRegistry registry = TestObservationRegistry.create();
    registry.observationConfig()
            .observationPredicate(new IgnoreTestPaymentObservations());

    PaymentObservationContext liveContext =
            new PaymentObservationContext("CARD");

    Observation recorded = Observation.start(
            "payment.authorize", () -> liveContext, registry);

    assertThat(recorded.isNoop()).isFalse();
    recorded.stop();
}
~~~

Using `Supplier<Observation.Context>` lets the observation receive a specialized context when created. Predicates must inspect the context safely and must not assume every observation shares the same subtype.

## 8. Testing Predicates for Spring Modulith

Spring Modulith uses `ModulithContext`, a subtype of `Observation.Context`, to carry module and method invocation information. Observations related to entering a module are defined by `ModulithObservations.MODULE_ENTRY`.

Module entry observations may contain metadata such as:

- `module.identifier`: technical identifier of the module.
- `module.name`: display name of the module.
- `module.method`: method invoked.
- `module.invocation-type`: invocation type, such as bean or event listener.

Therefore, predicates can make decisions based on the module identifier.

### 8.1. Example Predicate Ignoring the inventory Module

~~~java
package com.example.shop.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationPredicate;
import org.springframework.modulith.core.ApplicationModuleIdentifier;
import org.springframework.modulith.observability.ModulithContext;

class IgnoreInventoryModuleObservations implements ObservationPredicate {

    private static final ApplicationModuleIdentifier IGNORED_MODULE =
            ApplicationModuleIdentifier.of("inventory");

    @Override
    public boolean test(String name, Observation.Context context) {
        if (!(context instanceof ModulithContext modulithContext)) {
            return true;
        }

        return !IGNORED_MODULE.equals(
                modulithContext.getModule().getIdentifier());
    }
}
~~~

This predicate only excludes observations whose `ModulithContext` belongs to the `inventory` module. HTTP, database, or custom observations with other contexts remain allowed.

This is an example for understanding module-based filtering. Before using it in production, confirm the business reason and its impact on troubleshooting; dropping module entry spans can leave distributed traces with an incomplete path across modules.

### 8.2. Testing the Excluded Module Context

Use Mockito to create a mocked context and module:

~~~java
package com.example.shop.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.tck.TestObservationRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModuleIdentifier;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ObservedModule;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class IgnoreInventoryModuleObservationsTests {

    @Test
    void shouldIgnoreInventoryModuleEntry() {
        TestObservationRegistry registry = TestObservationRegistry.create();
        registry.observationConfig()
                .observationPredicate(new IgnoreInventoryModuleObservations());

        ObservedModule module = mock(ObservedModule.class);
        when(module.getIdentifier())
                .thenReturn(ApplicationModuleIdentifier.of("inventory"));

        ModulithContext context = mock(ModulithContext.class);
        when(context.getModule()).thenReturn(module);

        Observation observation = Observation.start(
                "module.entry", () -> context, registry);

        assertThat(observation.isNoop()).isTrue();
    }
}
~~~

The test uses mocks to focus on the predicate's decision. It does not verify whether Spring Modulith actually creates a `ModulithContext` during a module call; that belongs to integration testing.

### 8.3. Testing That Other Modules Remain Recorded

~~~java
@Test
void shouldKeepOrdersModuleEntry() {
    TestObservationRegistry registry = TestObservationRegistry.create();
    registry.observationConfig()
            .observationPredicate(new IgnoreInventoryModuleObservations());

    ObservedModule module = mock(ObservedModule.class);
    when(module.getIdentifier())
            .thenReturn(ApplicationModuleIdentifier.of("orders"));

    ModulithContext context = mock(ModulithContext.class);
    when(context.getModule()).thenReturn(module);

    Observation observation = Observation.start(
            "module.entry", () -> context, registry);

    assertThat(observation.isNoop()).isFalse();

    observation.stop();

    assertThat(registry)
            .hasObservationWithNameEqualTo("module.entry")
            .that()
            .hasBeenStarted()
            .hasBeenStopped();
}
~~~

Two tests should cover both the excluded module and a retained module. If you only test the `false` branch, a predicate could accidentally reject all observations and still pass.

## 9. Testing Spring Boot Auto-Registration of Predicate Beans

The unit tests above registered the predicate directly with:

~~~java
registry.observationConfig()
        .observationPredicate(predicate);
~~~

In Spring Boot applications, predicates are usually registered as beans. Spring Boot automatically discovers `ObservationPredicate` beans and adds them to the auto-configured `ObservationRegistry`.

Example configuration:

~~~java
@TestConfiguration(proxyBeanMethods = false)
class ObservationPredicateTestConfiguration {

    @Bean
    ObservationPredicate ignoreInternalObservations() {
        return (name, context) -> name == null || !name.startsWith("internal.");
    }
}
~~~

Wiring verification test:

~~~java
@SpringBootTest
@Import(ObservationPredicateTestConfiguration.class)
class ObservationPredicateBeanRegistrationTests {

    @Autowired
    ObservationRegistry observationRegistry;

    @Test
    void shouldRegisterPredicateBeanInObservationRegistry() {
        Observation ignored =
                Observation.start("internal.health", observationRegistry);

        assertThat(ignored.isNoop()).isTrue();

        Observation accepted =
                Observation.start("orders.create", observationRegistry);

        assertThat(accepted.isNoop()).isFalse();
        accepted.stop();
    }
}
~~~

This test verifies more than calling `test()` directly:

1. Spring creates the predicate bean.
2. Spring Boot discovers the bean by type.
3. The predicate is registered into `ObservationRegistry`.
4. Observations created via the registry actually obey the predicate.

If the application uses multiple `ObservationRegistry` instances created manually with `ObservationRegistry.create()`, predicate beans in the Spring context are not automatically registered into those custom registries. Custom registries must be configured separately.

### 9.1. Test Slices in Spring Boot 4.2

When using test slices, Spring Boot 4.2 provides:

- `@AutoConfigureMetrics` from `spring-boot-micrometer-metrics-test`.
- `@AutoConfigureTracing` from `spring-boot-micrometer-tracing-test`.

These annotations can auto-configure `ObservationRegistry` in their respective slice tests. For tests meant to verify an application context predicate bean, ensure the test actually loads the configuration containing that bean.

`RestTestClient` and `WebTestClient` auto-configured for tests are not automatically instrumented like regular application clients. Spring Boot records observations for the application under test; requests issued by the test harness do not become client metrics or application root traces. If you want to test incoming trace context handling, send a request with a known `traceparent` header.

## 10. Testing Multiple Predicates

Suppose an application has two policies:

- Predicate A excludes observations with prefix `internal.`.
- Predicate B excludes observations named `debug.dump`.

Configuration:

~~~java
@Test
void shouldRequireAllPredicatesToAllowObservation() {
    TestObservationRegistry registry = TestObservationRegistry.create();

    registry.observationConfig()
            .observationPredicate((name, context) ->
                    name == null || !name.startsWith("internal."))
            .observationPredicate((name, context) ->
                    !"debug.dump".equals(name));

    Observation internal = Observation.start("internal.health", registry);
    Observation debug = Observation.start("debug.dump", registry);
    Observation business = Observation.start("orders.create", registry);

    assertThat(internal.isNoop()).isTrue();
    assertThat(debug.isNoop()).isTrue();
    assertThat(business.isNoop()).isFalse();

    business.stop();
}
~~~

If multiple predicates are registered by different configurations, test the combined outcome through the registry. Do not test each class solely in isolation and assume the overall configuration is correct.

### 10.1. Checking Short-Circuiting and Side Effects

Micrometer stops evaluating after the first predicate returns `false`. Thus, registration order can affect which predicate gets called during a given observation creation.

Never write predicates to:

- Increment business counters.
- Call a database or remote API.
- Mutate domain state.
- Depend on another predicate having already run.
- Write large logs for every observation.

Predicates run on the observation creation hot path; keep their logic cheap, deterministic, and side-effect-free.

## 11. What to Assert in Tests

A solid test suite does not only check the returned boolean. Choose assertions based on the behavior you want to guarantee.

| What to verify | Suitable assertion |
| --- | --- |
| Predicate rejects observation | `observation.isNoop()` is `true` |
| Predicate allows observation | `observation.isNoop()` is `false` |
| Allowed observation completes lifecycle | `hasBeenStarted()` and `hasBeenStopped()` |
| Excluded observation does not appear in test registry | No matching recorded observation |
| Business callback still runs | Assert state/result of the business operation |
| Context is classified properly | Check `ModulithContext`, module identifier, or context subtype |
| Bean registered by Spring Boot | Create observation via injected `ObservationRegistry` bean |
| Multiple predicates combine properly | Test cases where each predicate denies and where all allow |

### 11.1. Verifying No Observations Are Leaked or Left Open

When testing an allowed operation, you can use:

~~~java
assertThat(registry)
        .hasObservationWithNameEqualTo("orders.create")
        .that()
        .hasBeenStarted()
        .hasBeenStopped()
        .doesNotHaveError();
~~~

If the operation throws an exception, check the error state using your Micrometer version's assertion API. Do not merely assert that an observation exists; an observation might have started without stopping due to broken lifecycle handling.

### 11.2. Testing That Exceptions Are Not Masked by Predicates

Predicates must not determine whether a business operation succeeds or fails. You can test that a callback still throws its exception even when the observation is skipped:

~~~java
@Test
void shouldNotHideBusinessExceptionWhenObservationIsNoop() {
    TestObservationRegistry registry = TestObservationRegistry.create();
    registry.observationConfig()
            .observationPredicate(new IgnoreInternalObservations());

    assertThatThrownBy(() ->
            Observation.createNotStarted("internal.job", registry)
                    .observe(() -> {
                        throw new IllegalStateException("job failed");
                    }))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("job failed");
}
~~~

This test confirms that a no-op observation does not swallow business code exceptions.

## 12. Common Testing Mistakes

| Mistake | Why the test might still pass | How to fix |
| --- | --- | --- |
| Only calling `predicate.test(...)` | Does not verify that the registry uses the predicate | Create an observation through the registry and assert `isNoop()` |
| Testing predicate on registry A while code uses registry B | Predicate does not apply to production code's registry | Inject the same registry into code and tests |
| Testing only the rejection case | Predicate might reject all observations | Test the allow branch as well |
| Testing only the base context branch | May miss Modulith-specific contexts | Test `ModulithContext` and module identifiers |
| Thinking no-op means business logic does not run | Confusing telemetry with business execution | Assert that the callback still executes |
| Using `ObservationFilter` to drop observations | Filters do not decide whether an observation becomes no-op | Use `ObservationPredicate` |
| Predicate queries a database | Slow, flaky tests and added overhead on observation creation | Prepare needed data in context or static configuration |
| Predicate mutates context | Unpredictable ordering and side effects on handlers | Use `ObservationFilter` or a convention |
| Testing only predicate class, skipping Spring wiring | Bean might not be loaded or custom registry might miss it | Add a Spring context test |
| Hard-coding observation names without checking | Names may vary by convention or version | Use constants/documentation for the observation or inspect actual output |
| Mocking context without testing instrumentation | Predicate works with mocks but runtime may build a different context | Add an integration test through real module flow |
| Assuming dropped spans drop all logs | Logging may be a separate pipeline | Verify handlers and logging configuration independently |

## 13. Diagnosing Failing Tests

| Symptom | Possible cause | Check steps |
| --- | --- | --- |
| Observation should be dropped but `isNoop()` is `false` | Predicate not registered or name/context mismatch | Check registry, bean wiring, and predicate inputs |
| Observation is allowed but missing from TestObservationRegistry | Observation not stopped, test uses different registry, or different name | Check lifecycle and registry passed into code |
| Predicate does not receive `ModulithContext` | Testing another custom observation or Modulith instrumentation did not create module entry observation | Check insight starter, module API, and bean call path |
| Unit test passes but Spring Boot integration test fails | Predicate bean not loaded or different registry used | Check `@TestConfiguration`, component scanning, and registry beans |
| All observations are dropped | Another predicate always returns false | Check all predicate beans and property configuration |
| Observation metrics vanish while business requests succeed | Predicate may drop observations or metrics handler is absent | Check `isNoop()`, meter registry, and handlers |
| Module trace is missing a segment | Predicate drops module entry observation or sampling/exporter drops trace | Check context predicate, sampling decision, and tracing pipeline |
| Test passes alone but fails in full suite | Test uses global registry or shared state | Use a dedicated registry per test; avoid global mutable state |

### 13.1. Investigation Workflow

1. Identify the actual observation name and context at the creation site.
2. Check whether the predicate receives those exact two values.
3. Create a fresh `TestObservationRegistry` for unit tests.
4. Register the predicate on that exact registry.
5. Assert `isNoop()` on both allow and deny branches.
6. Verify that the business callback still executes.
7. Once unit tests pass, verify Spring Boot bean wiring.
8. If the predicate involves Modulith, verify module entry observations and `ModulithContext` in an integration test.
9. Finally, check metrics/tracing handlers and exporters.

## 14. Checklist for a Production-Ready Test Suite

- [ ] Predicate condition is simple and easy to explain.
- [ ] Predicate safely handles nullable observation names or contexts if allowed by the API.
- [ ] Allow branch is tested.
- [ ] Deny branch is tested.
- [ ] Tests confirm denied observations are no-ops.
- [ ] Tests confirm business operations still run.
- [ ] Start/stop lifecycle is tested for allowed observations.
- [ ] Relevant context subtypes are tested, especially `ModulithContext` when filtering module spans.
- [ ] Excluded module identifiers and retained module identifiers are both tested.
- [ ] Multiple predicates combining via AND are tested.
- [ ] Spring Boot auto-registration of predicate beans is tested.
- [ ] Tests do not share global registry state across tests.
- [ ] No I/O or business side effects occur inside predicates.
- [ ] Clear operational justification exists before dropping observations from tracing/metrics.

## 15. Hands-On Exercises

### Exercise 1 — Name-Based Predicate

Write an `ObservationPredicate` that rejects observations with the `internal.` prefix. Use `TestObservationRegistry` to assert that `internal.health` is a no-op and `orders.create` is recorded.

### Exercise 2 — Business Logic Still Executes

Wrap a callback incrementing an `AtomicInteger` inside a rejected observation. Assert that the counter still increments exactly once.

### Exercise 3 — Context-Based Predicate

Create a `PaymentObservationContext` with channels `TEST` and `CARD`. Write a predicate that drops `TEST` and keeps `CARD`. Test both cases via `Observation.start(name, contextSupplier, registry)`.

### Exercise 4 — Filtering Module Entry Observations

Write a predicate that ignores `ModulithContext` with module identifier `inventory`. Mock `ObservedModule` and `ModulithContext`; verify `inventory` is a no-op while `orders` is recorded.

### Exercise 5 — Testing Multiple Predicates

Register two independent predicates: one filtering a prefix and one filtering a specific name. Test all four input combinations to confirm AND semantics.

### Exercise 6 — Spring Boot Bean Wiring

Declare a predicate with `@Bean` in a test configuration. Inject `ObservationRegistry` and verify that observations matching the prefix are rejected when created through Spring Boot's registry.

### Exercise 7 — Comparing Properties and Predicates

Use `management.observations.enable` to disable a prefix. Then replace it with a predicate reading `Observation.Context`. Compare simplicity and control between the two approaches.

### Exercise 8 — Checking Impact on Module Tracing

In an application with `orders` and `inventory` modules, invoke a bean API from `orders` to `inventory`. Record module entry observations before and after adding a predicate. Verify that business results do not change, then assess how a trace missing a module entry affects troubleshooting.

## 16. Review Questions

1. What does `ObservationPredicate` decide when an observation is created?
2. If one predicate returns `false`, what kind of observation does Micrometer create?
3. Does the business callback execute when an observation is a no-op?
4. Do multiple predicates in the same registry combine with AND or OR?
5. Why should you test through `TestObservationRegistry` instead of only calling `predicate.test()`?
6. How does `ObservationFilter` differ from `ObservationPredicate` in timing and effect?
7. When should you use the `management.observations.enable` property?
8. Why should context-based predicates also test context subtypes?
9. What module information does `ModulithContext` carry?
10. What kind of observation does `ModulithObservations.MODULE_ENTRY` represent?
11. Why test both excluded modules and retained modules?
12. How do you verify Spring Boot auto-registers a predicate bean?
13. Why should predicates avoid calling databases or remote services?
14. Why is a no-op observation not a security mechanism?
15. When module spans disappear, how do you distinguish predicate filtering from sampling and exporter failures?

## 17. Takeaway

**`ObservationPredicate` decides whether an observation is recorded or becomes a no-op; it does not decide whether a business operation executes.** A registry can have multiple predicates, and all must return `true` for an observation to be created normally.

Use `TestObservationRegistry` to test real behavior: rejected observations must be no-ops, allowed observations must be recorded, and business callbacks must still run. With Spring Boot, add integration tests verifying that predicate beans are registered into `ObservationRegistry`. With Spring Modulith, also test `ModulithContext` and module identifiers to ensure policies affect only the intended module entry observations.

Keep predicates fast, pure, and predictable. Use properties for simple prefix rules; use predicates for context-based conditions. Before dropping module spans, weigh the impact on distributed trace completeness and system debuggability.

### Official References

- [Spring Boot 4.2 — Observability: ObservationPredicate and preventing observations](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
- [Spring Boot 4.2 — Testing Spring Boot Applications: testing observations, metrics, and tracing](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html).
- [Spring Modulith 2.2 — Production-ready Features: Observing Application Modules](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html).
- [Spring Modulith 2.2 API — ModulithContext](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithContext.html).
- [Spring Modulith 2.2 API — ModulithObservations](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithObservations.html).
- [Spring Modulith 2.2 API — ObservedModule](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ObservedModule.html).
- [Micrometer 1.18 — Observation Components: Predicates, Filters, and Handlers](https://docs.micrometer.io/micrometer/reference/observation/components.html).
- [Micrometer 1.18 — Testing Observations with TestObservationRegistry](https://docs.micrometer.io/micrometer/reference/observation/testing.html).
- [Micrometer — TestObservationRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-observation-test/latest/io/micrometer/observation/tck/TestObservationRegistry.html).
