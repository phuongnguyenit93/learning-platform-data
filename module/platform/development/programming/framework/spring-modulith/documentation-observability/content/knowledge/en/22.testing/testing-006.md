# Testing Observation Conventions

## 1. Why Test Observation Conventions?

In a Spring Boot application using **Spring Modulith**, calls entering an application module's API can be instrumented as Micrometer observations. These observations provide data for creating metrics and traces, helping developers see which module is handling work, which method was invoked, and how long execution took.

An **observation convention** determines the observation name, contextual name, and accompanying key-values. A proper convention keeps data consistent across metrics, traces, logs, and dashboards. A broken convention can drop the module identifier, inject high-cardinality data into metrics, or alter observation names so dashboards and alerts no longer match.

In the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, convention testing verifies that observational data accurately reflects application module boundaries. This lesson shows you how to:

- Understand the roles of **ModulithContext** and **ModulithObservationConvention**.
- Test Spring Modulith's default convention.
- Write a custom convention and register it as a Spring bean.
- Test name, contextual name, low-cardinality, and high-cardinality key values using **TestObservationRegistry**.
- Write integration tests confirming Spring Modulith actually emits observations when calling beans through the Spring container.
- Catch cardinality issues, unselected conventions, and unclosed observation scopes.

## 2. Where Do Observation Conventions Sit in the Observation Flow?

Micrometer Observation separates recording an activity from how data is exported. Instrumented code creates an observation; **ObservationRegistry** coordinates conventions, predicates, filters, and handlers. Handlers can produce Timers, spans, or logs depending on configuration.

With Spring Modulith, module instrumentation creates a **ModulithContext** when a call enters a Spring component belonging to an application module's API. The convention matching this context is **ModulithObservationConvention**.

~~~mermaid
flowchart TD
    A[Call into module API] --> B[Module observability interceptor]
    B --> C[ModulithContext]
    C --> D[ModulithObservationConvention]
    D --> E[Observation name and KeyValues]
    E --> F[ObservationRegistry]
    F --> G[Meter handler]
    F --> H[Tracing handler]
    G --> I[Micrometer metrics]
    H --> J[Trace backend]
~~~

Each component has a distinct responsibility:

| Component | Responsibility | What to test |
| --- | --- | --- |
| ModulithContext | Holds the module, invocation, and application environment | Does the context have the right module and invocation? |
| ModulithObservationConvention | Selects name, contextual name, and key-values | Do the name and tags follow conventions? |
| ObservationRegistry | Selects conventions, predicates, filters, and handlers | Is the custom convention selected? |
| ObservationHandler | Handles observation lifecycle to produce metrics/traces/logs | Do start, error, and stop happen in the right order? |
| Meter registry | Stores Timers/Counters | Are low-cardinality tags stable? |
| Tracing bridge/exporter | Creates and exports spans | Are high-cardinality values preserved in traces? |

A convention does not create metrics or traces by itself. It only describes names and metadata. Creating Timers or spans depends on the ObservationHandlers registered on the registry.

## 3. What Data Does ModulithContext Provide?

**ModulithContext** is an **Observation.Context** implementation for modular applications. It is created with the observed module, method invocation, and Spring Environment.

Key methods:

| Method | Meaning |
| --- | --- |
| getModule() | The module being observed |
| getInvocation() | The method invocation currently executing |
| getApplicationName() | Application name if available |
| getLowCardinalityValues() | Key-values with a bounded set of values |
| getHighCardinalityValues() | Key-values that may have many distinct values |
| getContextualName() | Human-readable name tied to the invocation |

Spring Modulith defines the default convention name via **ModulithContext.DEFAULT_CONVENTION_NAME**, which has the value **module.invocations**.

### 3.1. Default Keys

Module entry observations have these main keys:

| Key | Cardinality | Meaning |
| --- | --- | --- |
| module.identifier | Low | Technical identifier, e.g., orders |
| module.name | Low | Display name of the module |
| module.invocation-type | Low | Invocation type such as bean or event listener |
| module.method | High | Method executed on the module |

Low-cardinality keys are suitable as metric tags because their value set is typically bounded. High-cardinality keys suit trace attributes for investigating individual operations. Never put request IDs, user IDs, order IDs, or unbounded custom data into low-cardinality values.

### 3.2. Distinguishing Observation Name and Contextual Name

- **Observation name** is the technical name identifying the observation type, defaulting to **module.invocations**.
- **Contextual name** is a more readable name for a single execution, typically describing the module and method.

Do not change the observation name per module or method. If each module generates its own meter name, dashboards and alerts become hard to aggregate, meter counts grow, and conventions fragment. Keep the technical name stable; use module.identifier for grouping.

## 4. Spring Modulith's Default Convention

Spring Modulith provides **DefaultModulithObservationConvention** as the default convention for **ModulithContext**. This implementation delegates deriving names and key-values to the data inside the context.

Behaviorally, the default convention must preserve:

- Observation name is **module.invocations**.
- Module identifier appears as a low-cardinality key.
- Module name and invocation type are kept in low-cardinality values.
- Method is kept in high-cardinality values.
- Contextual name reflects the observed invocation.

You can reference the default implementation via **DefaultModulithObservationConvention.INSTANCE** in the current API. When testing, verify the important properties instead of depending on key-value ordering or an object's internal string representation.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;
import org.springframework.modulith.observability.support.DefaultModulithObservationConvention;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;

class DefaultModulithObservationConventionTests {

    @Test
    void exposesTheExpectedConventionNameAndModuleDimensions() {
        ModulithContext context = mock(ModulithContext.class);

        when(context.getLowCardinalityValues()).thenReturn(KeyValues.of(
            KeyValue.of("module.identifier", "orders"),
            KeyValue.of("module.name", "Orders"),
            KeyValue.of("module.invocation-type", "bean")
        ));

        when(context.getHighCardinalityValues()).thenReturn(KeyValues.of(
            KeyValue.of("module.method", "placeOrder")
        ));

        when(context.getContextualName()).thenReturn("orders.place-order");

        ModulithObservationConvention convention =
            DefaultModulithObservationConvention.INSTANCE;

        assertThat(convention.supportsContext(context)).isTrue();
        assertThat(convention.getName())
            .isEqualTo(ModulithContext.DEFAULT_CONVENTION_NAME);
        assertThat(convention.getContextualName(context))
            .isEqualTo("orders.place-order");

        assertThat(convention.getLowCardinalityKeyValues(context))
            .contains(
                KeyValue.of("module.identifier", "orders"),
                KeyValue.of("module.name", "Orders"),
                KeyValue.of("module.invocation-type", "bean")
            );

        assertThat(convention.getHighCardinalityKeyValues(context))
            .contains(KeyValue.of("module.method", "placeOrder"));
    }
}
~~~

The example uses Mockito to build a context with deterministic data. When you need to verify how a real ModulithContext is constructed from an application module, add an integration test as shown in a later section.

## 5. When Do You Need a Custom Convention?

A custom convention is useful when you need to add shared metadata across all module invocations, such as:

- Environment such as development, staging, or production.
- Application version.
- A deployment group or operating region with a finite value set.
- A contextual name following an agreed internal convention.

Do not use a convention to cram all business data into metrics. Before adding any key, decide whether it belongs to low-cardinality or high-cardinality.

| Data | Where should it go? | Reason |
| --- | --- | --- |
| module.identifier | Low cardinality | Finite number of modules |
| module.name | Low cardinality | Finite set of module names |
| module.invocation-type | Low cardinality | Finite number of invocation types |
| deployment.environment | Low cardinality | Controlled environments |
| module.method | High cardinality | Method details suited for traces |
| traceId | Trace/log correlation | Value changes per trace |
| orderId | Trace/log if truly needed | Unsuitable as a metric label |
| Email or token | Do not add | Sensitive data |

## 6. Writing a Custom ModulithObservationConvention

Suppose you want to add **deployment.environment** to low-cardinality values so dashboards can filter by environment. The convention should preserve the default keys and only append the required key.

~~~java
package com.example.shop.observability;

import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;

final class ShopModulithObservationConvention
        implements ModulithObservationConvention {

    private final String environment;

    ShopModulithObservationConvention(String environment) {
        this.environment = environment;
    }

    @Override
    public String getName() {
        return ModulithContext.DEFAULT_CONVENTION_NAME;
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
        return ModulithObservationConvention.super
            .getLowCardinalityKeyValues(context)
            .and(KeyValue.of("deployment.environment", environment));
    }

    // Keep default high-cardinality values unchanged.
}
~~~

The crucial point is calling **ModulithObservationConvention.super.getLowCardinalityKeyValues(context)** before adding the new key. This preserves module identifier, module name, and invocation type provided by Spring Modulith.

If you return a brand-new KeyValues without combining the default values, standard tags may vanish from metrics and traces. That is an easy bug to miss if you only assert the custom key.

### 6.1. Registering the Convention as a Spring Bean

Spring Modulith allows customizing the convention by providing a **ModulithObservationConvention** bean.

~~~java
package com.example.shop.observability;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration(proxyBeanMethods = false)
class ModulithObservabilityConfiguration {

    @Bean
    ModulithObservationConvention modulithObservationConvention(
            Environment environment) {

        String deploymentEnvironment = environment.getProperty(
            "deployment.environment",
            "local"
        );

        return new ShopModulithObservationConvention(deploymentEnvironment);
    }
}
~~~

Corresponding configuration:

~~~yaml
deployment:
  environment: staging
~~~

The environment value must come from a controlled finite set. Never take arbitrary values from request headers or user input and attach them to low-cardinality keys.

Spring Modulith requires observability support at runtime. If the application uses the Insight starter, that starter provides Actuator and module observability support. When source code directly references the ModulithObservationConvention API, ensure the API artifact is on the compile classpath.

## 7. Dependencies Needed for Testing

Maven example when the application already manages versions via Spring Boot and Spring Modulith BOMs:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-observability-api</artifactId>
    </dependency>

    <!-- Only needed if tests directly reference the default implementation. -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-observability-core</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-observation-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

If tests use Mockito and AssertJ, use the test dependencies already managed by Spring Boot starter test or declare them explicitly per your project setup. Never declare a Micrometer version different from the one managed by the BOM.

**micrometer-observation-test** provides **TestObservationRegistry**, a registry built for unit testing. It stores created observations and automatically registers validators to catch lifecycle errors such as stopping before starting or stopping multiple times.

## 8. Testing a Custom Convention with TestObservationRegistry

A thorough unit test should verify all of the following simultaneously:

1. Observation name remains stable.
2. Default low-cardinality values are still present.
3. Custom key is added to low-cardinality values.
4. Default high-cardinality values are still present.
5. Observation was started and stopped.
6. No unclosed observation scope remains after the test finishes.

Example:

~~~java
package com.example.shop.observability;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.observability.ModulithContext;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.tck.TestObservationRegistry;

class ShopModulithObservationConventionTests {

    @Test
    void preservesDefaultKeysAndAddsEnvironment() {
        ModulithContext context = mock(ModulithContext.class);

        when(context.getLowCardinalityValues()).thenReturn(KeyValues.of(
            KeyValue.of("module.identifier", "orders"),
            KeyValue.of("module.name", "Orders"),
            KeyValue.of("module.invocation-type", "bean")
        ));

        when(context.getHighCardinalityValues()).thenReturn(KeyValues.of(
            KeyValue.of("module.method", "placeOrder")
        ));

        when(context.getContextualName()).thenReturn("orders.place-order");

        var convention = new ShopModulithObservationConvention("test");
        var registry = TestObservationRegistry.create();

        Observation.createNotStarted(
            convention,
            () -> context,
            registry
        ).observe(() -> {
            // Execute the observed unit of work in the unit test.
        });

        assertThat(registry)
            .doesNotHaveAnyRemainingCurrentObservation()
            .hasObservationWithNameEqualTo(
                ModulithContext.DEFAULT_CONVENTION_NAME
            )
            .that()
            .hasLowCardinalityKeyValue("module.identifier", "orders")
            .hasLowCardinalityKeyValue("module.name", "Orders")
            .hasLowCardinalityKeyValue("module.invocation-type", "bean")
            .hasLowCardinalityKeyValue("deployment.environment", "test")
            .hasHighCardinalityKeyValue("module.method", "placeOrder")
            .hasBeenStarted()
            .hasBeenStopped();

        assertThat(convention.getContextualName(context))
            .isEqualTo("orders.place-order");
    }
}
~~~

This test verifies that the convention is applied when creating an observation through the Micrometer API. It does not prove that Spring Modulith instrumented an actual bean in the application context; that requires an integration test.

### 8.1. Why Use TestObservationRegistry?

**TestObservationRegistry** stores observation contexts and provides AssertJ assertions to verify name, contextual name, low/high-cardinality values, events, start/stop, and errors.

Beyond asserting output, the registry also helps detect lifecycle bugs. For example, if code calls stop twice or leaves an observation unstopped, the validator can throw **InvalidObservationException** with a history of operations.

You do not need to spin up a tracing backend or Prometheus server for every convention unit test. A test registry and a context with deterministic data are all that is needed.

## 9. Testing Cardinality

A convention can produce the right names while still creating dangerous metric cardinality. Therefore, test low/high-cardinality rules explicitly.

Suppose a module invocation has:

- Module ID is orders.
- Invocation type is bean.
- Environment is staging.
- Method is placeOrder.

Expectation:

| Key | Value | Group |
| --- | --- | --- |
| module.identifier | orders | Low |
| module.invocation-type | bean | Low |
| deployment.environment | staging | Low |
| module.method | placeOrder | High |

You can add assertions ensuring per-request identifying data is not placed in low-cardinality values:

~~~java
var lowValues = convention.getLowCardinalityKeyValues(context);

assertThat(lowValues)
    .contains(KeyValue.of("module.identifier", "orders"))
    .contains(KeyValue.of("deployment.environment", "staging"));
~~~

If you need to verify that a key does not appear, convert values into a list or stream and inspect each key. The goal is ensuring no dynamic keys enter the low-cardinality set.

Do not use request IDs, customer IDs, order IDs, session tokens, or full URIs as metric tags. When you need to investigate a specific request, use trace/log correlation.

## 10. Testing the Convention Bean in the Spring Context

Unit tests can instantiate the convention directly via its constructor. However, production applications use the convention through a bean. You need to confirm the bean is created and discoverable by Spring Modulith.

You can check the bean in a Spring Boot test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

@SpringBootTest
class ModulithObservationConventionBeanTests {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void registersOneModulithObservationConvention() {
        Map<String, ModulithObservationConvention> conventions =
            applicationContext.getBeansOfType(
                ModulithObservationConvention.class
            );

        assertThat(conventions).hasSize(1);
        assertThat(conventions.values().iterator().next().getName())
            .isEqualTo(ModulithContext.DEFAULT_CONVENTION_NAME);
    }
}
~~~

This example assumes the application has exactly one convention bean. If the project intentionally supplies multiple beans, determine which bean auto-configuration selects and avoid having two conventions support the same context without explicit precedence rules.

Successfully registering the bean does not mean instrumentation is running. You still need to invoke a module API component through the Spring container and verify that an observation is created.

## 11. Integration Testing Real Module Instrumentation

An integration test verifies all three pieces: module instrumentation is enabled, the convention bean is used, and an observation appears when calling the module API.

A simple test handler can collect observations belonging to ModulithContext:

~~~java
package com.example.shop.observability;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import org.springframework.modulith.observability.ModulithContext;

final class RecordingModulithObservationHandler
        implements ObservationHandler<Observation.Context> {

    private final List<Observation.Context> completed =
        new CopyOnWriteArrayList<>();

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof ModulithContext;
    }

    @Override
    public void onStop(Observation.Context context) {
        completed.add(context);
    }

    List<Observation.Context> completed() {
        return List.copyOf(completed);
    }
}
~~~

In a Spring Boot test:

~~~java
package com.example.shop.observability;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import io.micrometer.common.KeyValue;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.modulith.observability.ModulithContext;

// Import OrderManagement and PlaceOrderCommand from the application's real module API.

@SpringBootTest(properties = "deployment.environment=test")
class ModuleEntryObservationIntegrationTests {

    @Autowired
    ObservationRegistry observationRegistry;

    @Autowired
    OrderManagement orderManagement;

    @Test
    void recordsObservationWhenCallingModuleApi() {
        var recorder = new RecordingModulithObservationHandler();

        observationRegistry.observationConfig()
            .observationHandler(recorder);

        // Call the Spring-managed API bean, do not instantiate with new.
        orderManagement.placeOrder(new PlaceOrderCommand("order-123"));

        var observed = recorder.completed().stream()
            .filter(ModulithContext.class::isInstance)
            .map(ModulithContext.class::cast)
            .filter(context -> context.getModule()
                .getIdentifier().toString().equals("orders"))
            .findFirst()
            .orElseThrow();

        assertThat(observed.getModule().getIdentifier().toString())
            .isEqualTo("orders");
        assertThat(observed.getLowCardinalityKeyValues())
            .contains(KeyValue.of("deployment.environment", "test"));
    }
}
~~~

**OrderManagement** and **PlaceOrderCommand** are illustrative names; replace them with the real module API in your application. Ensure the bean is invoked through the Spring container so the module observability interceptor can apply.

To inspect key-values after the convention is applied, you can capture the values on Observation.Context inside the handler or use TestObservationRegistry in unit tests. Integration tests should focus on verifying the real path: the bean is instrumented, the context identifies the right module, and the custom convention was selected.

### 11.1. Why Not Call Methods on Manually Created Objects?

Spring Modulith uses proxies/interceptors to observe Spring components belonging to a module API. If a test calls an object created with new, or calls an internal method via self-invocation bypassing the proxy, observations may not be created.

When a test sees no observations, check:

- Is the component part of a recognized module API?
- Is the bean Spring-managed?
- Does the call go through the proxy/interceptor?
- Is Spring Modulith observability support on the runtime classpath?
- Is ObservationRegistry configured and not a no-op registry?
- Does the test call the exact instrumented method?

## 12. Testing Convention Name and Contextual Name

Observation names must remain stable so metrics and dashboards keep working after method refactoring. For module invocations, keep **ModulithContext.DEFAULT_CONVENTION_NAME** as the observation name.

Contextual names may vary in presentation, but should stay short, readable, and free of dynamic request data.

Example check:

~~~java
@Test
void keepsObservationNameStable() {
    var convention = new ShopModulithObservationConvention("test");

    assertThat(convention.getName())
        .isEqualTo(ModulithContext.DEFAULT_CONVENTION_NAME);
}
~~~

If a custom convention overrides the contextual name, test across representative modules and different invocation types. Never build contextual names from full method arguments, URIs containing IDs, or event payload contents.

## 13. Distinguishing Convention from Observation Filter and Handler

These three extension points are often confused:

| Extension point | Responsibility | Example |
| --- | --- | --- |
| ModulithObservationConvention | Choose name and key-values for module observations | Add deployment.environment |
| ObservationFilter | Modify context before an observation stops | Remove or normalize a key-value |
| ObservationHandler | React to lifecycle to create metrics, traces, or logs | Record a Timer or span |

If you need to add a tag to every observation regardless of which convention is used, consider **ObservationFilter**. If you need to create Timers or spans, use a handler. If you need to customize metadata specifically for module invocations, use **ModulithObservationConvention**.

Do not use a handler to manually re-set all the metadata already provided by the convention. Doing so scatters responsibility and makes testing harder.

## 14. Testing Errors and Observation Lifecycle

An observation lifecycle includes start, scope, error, event, and stop. When work throws an exception, instrumentation must record the error and still close the observation.

Example with a standalone observation:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.springframework.modulith.observability.ModulithContext;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.tck.TestObservationRegistry;

@Test
void recordsErrorAndStopsObservation() {
    var registry = TestObservationRegistry.create();
    var context = mock(ModulithContext.class);

    when(context.getLowCardinalityValues()).thenReturn(
        KeyValues.of(KeyValue.of("module.identifier", "payments"))
    );
    when(context.getHighCardinalityValues()).thenReturn(KeyValues.empty());

    var convention = new ShopModulithObservationConvention("test");
    var failure = new IllegalStateException("payment rejected");

    assertThatThrownBy(() ->
        Observation.createNotStarted(convention, () -> context, registry)
            .observe(() -> {
                throw failure;
            })
    ).isSameAs(failure);

    assertThat(registry)
        .doesNotHaveAnyRemainingCurrentObservation()
        .hasObservationWithNameEqualTo(
            ModulithContext.DEFAULT_CONVENTION_NAME
        )
        .that()
        .hasBeenStarted()
        .hasBeenStopped()
        .hasError();
}
~~~

This test verifies the Micrometer Observation lifecycle. It does not replace business tests for module exceptions, but it helps catch instrumentation that fails to close scopes or record errors.

If an error occurs inside a module API, integration tests should verify that the exception still propagates per the method contract and that the observation stops properly. Never swallow exceptions just to make observability tests pass.

## 15. Common Pitfalls When Testing Conventions

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| No observations | Module observability not enabled or registry is no-op | Check runtime dependencies and ObservationRegistry |
| Observation name changed unexpectedly | Custom convention overrode getName() | Keep ModulithContext.DEFAULT_CONVENTION_NAME unless renaming is intentional |
| Lost module.identifier | Custom convention replaced all low-cardinality values | Combine with ModulithObservationConvention.super |
| Lost module.method in traces | Custom convention replaced high-cardinality values | Preserve default high-cardinality values |
| Metric cardinality spikes | Putting request ID, user ID, or method arguments into low-cardinality values | Move dynamic details to high-cardinality or logs |
| Convention bean not selected | Bean missing, outside context, or another convention also supports the context | Inspect ApplicationContext and convention selection |
| Unit test passes but runtime has no spans | Unit test only verified convention, not module instrumentation | Write an integration test calling the API bean through Spring |
| Test sees no observation on method call | Calling manually created object or self-invocation bypassing proxy | Use a Spring-managed bean and call via the API |
| Observation never stops | Manual lifecycle control missing a finally block | Use observe or ensure stop runs in finally |
| Contextual name contains dynamic IDs | Convention concatenates request data into the name | Use stable names; put IDs in traces/logs when needed |
| Test depends on KeyValues ordering | Assertion compares list by position | Check each required key-value individually |
| Metrics and traces show different metadata | Convention or filter only applies to part of the pipeline | Inspect actual registry, handlers, and convention |

## 16. Recommended Testing Workflow

A concise yet reliable workflow includes:

1. **Test the default convention:** verify name, module identifier, module name, invocation type, and method.
2. **Test the custom convention:** verify added keys and preservation of default keys.
3. **Test cardinality:** verify finite keys are low cardinality and dynamic data is kept out of metric tags.
4. **Test lifecycle:** verify observation start/stop, errors, and no dangling open scopes.
5. **Test the Spring bean:** verify the convention is registered in the ApplicationContext.
6. **Test module instrumentation:** call the module API through the Spring container and verify ModulithContext appears.
7. **Test export at the integration layer:** verify metrics/traces receive expected metadata in a suitable test environment.

You do not need to run Prometheus, Grafana, or a tracing backend for every unit test. Use an integration environment only when verifying exporters, protocols, or backend ingestion.

## 17. Lab: Testing a Convention for the orders Module

**Scenario:** An application has orders, inventory, and payments modules. The team wants to add environment to every module observation while keeping default metadata intact.

| Step | Task | Completion criteria |
| --- | --- | --- |
| 1 | Add observability API and Insight runtime dependencies | Source compiles against convention API; module instrumentation is present |
| 2 | Write ShopModulithObservationConvention | Name remains module.invocations |
| 3 | Add deployment.environment | Key sits in low-cardinality values |
| 4 | Register convention bean | Spring context holds the right convention |
| 5 | Write unit test with TestObservationRegistry | Verify name, low/high values, start/stop |
| 6 | Check cardinality | No request ID or user ID in low-cardinality values |
| 7 | Write integration test calling orders API bean | Module entry observation has identifier orders |
| 8 | Test exception case | Observation stops and error is recorded |
| 9 | Cross-check metrics and traces in test environment | Metadata aligns with convention and handler configuration |

### 17.1. Self-Check Questions

1. **What does an observation convention determine?** Observation name, contextual name, and key-values.
2. **Which interface is Spring Modulith's convention for module invocations?** ModulithObservationConvention.
3. **What context does the convention receive?** ModulithContext.
4. **What is the default observation name?** module.invocations.
5. **Why preserve default low-cardinality values when customizing?** So metrics and dashboards continue to identify module identifier, module name, and invocation type.
6. **Which group does module.method belong to?** High-cardinality keys.
7. **What does TestObservationRegistry help check?** Observation name, key-values, events, lifecycle, and remaining open scopes.
8. **Does a convention unit test prove module instrumentation is active?** No; you need an integration test calling a module API Spring bean through the container.
9. **When should ObservationFilter be used instead of a convention?** When adding or normalizing metadata more broadly, independent of a specific convention.
10. **Should order ID be placed in a low-cardinality key?** No; it is a dynamic value unsuitable for metric tags.

## 18. Takeaway

**ModulithObservationConvention** is the extension point for controlling metadata on module invocation observations. **ModulithContext** supplies the module, invocation, application name, and default key-values. The default observation name is **module.invocations**; module identifier, module name, and invocation type are low-cardinality, while module method is high-cardinality.

When writing a custom convention, preserve default key-values first before adding finite-cardinality metadata. Use **TestObservationRegistry** to verify name, contextual name, low/high values, and lifecycle. Then use Spring Boot integration tests to confirm the convention bean is registered and module APIs actually produce observations through the Spring container.

Unit tests verify metadata rules; integration tests verify instrumentation; exporter/backend tests verify data travels end-to-end through the pipeline. Combining these three layers keeps module spans, metrics, and traces consistently identified, supporting verification of modular architecture in operation.

### References

- [Spring Modulith 2.2 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html): module entry spans, module tags, and custom ModulithObservationConvention.
- [Spring Modulith 2.2 API — ModulithObservationConvention](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithObservationConvention.html): convention API for ModulithContext.
- [Spring Modulith 2.2 API — ModulithContext](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithContext.html): context, default convention name, and key-values.
- [Spring Modulith 2.2 API — ModulithObservations.LowKeys](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html): low-cardinality keys.
- [Spring Modulith 2.2 API — ModulithObservations.HighKeys](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithObservations.HighKeys.html): high-cardinality keys.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): convention, registry, handler, filter, and cardinality.
- [Micrometer — Testing Observations](https://docs.micrometer.io/micrometer/reference/observation/testing.html): micrometer-observation-test, TestObservationRegistry, and assertions.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): configuring observations in test contexts.
