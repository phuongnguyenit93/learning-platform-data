# Testing with an application context

## Why test with a real ApplicationContext?

A unit test can call a service directly and mock its repository to verify business rules. That approach is useful, yet it does not prove a Spring application can instantiate the required beans and wire them properly.

Many failures only surface when Spring builds the ApplicationContext: missing beans, mismatched conditional configurations, unscanned components, wrong dependency injection, non-working transaction proxies, unregistered listeners, or incompatible persistence configurations. Testing with an ApplicationContext verifies that components assemble and work in an environment close to how the application runs in reality.

In Spring Modulith, you need to choose an appropriate context scope. Some tests need only the module under development; some also need the modules it depends on; and some need the full application along with integrated infrastructure. Initializing a small scope keeps tests fast and clarifies which module is being verified.

## What does an ApplicationContext include?

An ApplicationContext is Spring's container managing beans, dependency injection, lifecycle, event multicaster, environment, resources, and many foundational mechanisms.

When a test initializes a context, Spring performs steps such as:

1. Reading application configuration and test configuration.
2. Scanning components and bean definitions within the selected scope.
3. Instantiating beans, resolving dependencies, and applying bean post-processors.
4. Creating proxies for mechanisms such as transactions or method security when configured.
5. Applying profiles, property sources, and configuration conditions.
6. Completing ApplicationContext refresh before running test methods.

A test that merely starts the context and verifies no exception occurs already checks basic wiring. To prove a module behaves properly, invoke use cases or publish events and assert meaningful outcomes.

~~~mermaid
flowchart TD
    T[Test class] --> B[Spring test bootstrap]
    B --> E[Environment and profiles]
    B --> C[Component scanning and configuration]
    C --> D[Dependency injection and proxies]
    D --> A[ApplicationContext ready]
    A --> U[Invoke module use case]
    U --> V[Assert state and behavior]
~~~

## Choosing the type of test context

Not every test needs to boot the entire application. Pick the context type based on the scope of behavior to verify:

| Test type | Scope | When appropriate |
|---|---|---|
| Unit test | No Spring context started | Testing pure logic in a service or mapper |
| ApplicationModuleTest | A module and dependencies per bootstrap mode | Testing wiring, public APIs, and behavior within module boundaries |
| SpringBootTest | Full application or selected application configuration | Testing integration across multiple modules and production-like config |
| Slice test | A single slice such as MVC or persistence | Testing one framework layer with a restricted set of beans |
| ApplicationContextRunner | Small test-controlled context | Testing auto-configuration and bean creation conditions |

A module test does not need to start a web server if the goal is only checking services and event listeners. An HTTP API test can use a web slice. A flow spanning many modules may require SpringBootTest or explicitly configured multi-module contexts.

Starting a larger context than necessary slows tests down, increases coupling between tests, and obscures failure locations. Conversely, a context that is too narrow may skip configuration or beans required by real behavior.

## Using Spring Modulith's @ApplicationModuleTest

Spring Modulith provides @ApplicationModuleTest to initialize an ApplicationContext along module boundaries. Place the test class in a package belonging to the module under test so Spring Modulith identifies the corresponding module.

Example:

~~~java
package com.example.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrdersModuleContextTests {

    @Autowired
    OrderManagement orderManagement;

    @Test
    void startsOrdersModuleContext() {
        assertThat(orderManagement).isNotNull();
    }
}
~~~

This example confirms the Orders module context starts and the public API OrderManagement is registered. That is an initial wiring check; add use case tests to verify behavior and side effects.

ApplicationModuleTest fits when verifying a module within its declared architectural scope. It catches early when a module accidentally depends on internal beans or configuration from another module without going through an exposed dependency.

## Choosing a bootstrap mode

@ApplicationModuleTest supports bootstrap modes to control which modules are included in the context:

| Bootstrap mode | Initialization scope | Purpose |
|---|---|---|
| STANDALONE | The module under test | Testing the module independently via its public API and appropriately supplied dependencies |
| DIRECT_DEPENDENCIES | The module under test along with direct dependencies | Testing integration with modules the current module declares it depends on |
| ALL_DEPENDENCIES | The module under test along with all transitive dependencies | Testing flows requiring multiple related modules |

Example selecting DIRECT_DEPENDENCIES:

~~~java
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersWithDirectDependenciesTests {
}
~~~

Use STANDALONE when testing a module in isolation and substituting out-of-module dependencies with test doubles or appropriate adapters. Use DIRECT_DEPENDENCIES when a use case needs to call public APIs of directly dependent modules. Choose ALL_DEPENDENCIES when the behavior under test traverses a deeper dependency chain.

Never choose ALL_DEPENDENCIES merely to get a test running when a bean is missing. Inspect which dependency is being pulled in and why the module needs it. If a module needs another module, that dependency should be explicit in the architecture and through an exposed API.

## Verifying public APIs and module boundaries

A module should be consumed through its exposed public API. Application context tests verify that external use cases can interact with the module through that API without touching internal repositories or services.

Example:

~~~java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderConfirmationContextTests {

    @Autowired
    OrderManagement orderManagement;

    @Test
    void confirmsOrderThroughPublicApi() {
        OrderId orderId = OrderId.of("ORD-1001");

        orderManagement.confirm(orderId);

        // Assert state via the exposed read API or business outcome.
    }
}
~~~

Fixtures and state checks should align with the module's actual public API. Do not inject an internal repository purely for test convenience if that repository is not part of the module contract.

If a module needs a collaborator from another module, tests should use the public API or exposed contract. This keeps tests aligned with how modules actually integrate and keeps boundaries under verification.

## When to use @SpringBootTest?

@SpringBootTest initializes a context based on the application's Spring Boot configuration. It fits behaviors requiring multiple modules or application-wide configuration working together.

Example:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class OrderWorkflowIntegrationTests {

    @Autowired
    OrderManagement orderManagement;

    @Autowired
    BillingQueries billingQueries;

    @Test
    void confirmsOrderAndCreatesBillingEntry() {
        OrderId orderId = OrderId.of("ORD-2001");

        orderManagement.confirm(orderId);

        // Wait for or query the result per workflow semantics.
    }
}
~~~

WebEnvironment.NONE avoids starting a web server when a test only needs the application context. When verifying HTTP endpoints, choose MOCK or RANDOM_PORT depending on the test goal.

Reserve @SpringBootTest for high-value integration flows. If every service test uses the full context, the test suite slows down substantially and becomes brittle whenever application-wide configuration changes.

## Combining test contexts with profiles and properties

Test contexts need deterministic environment configuration. Use profiles and properties to supply endpoints, databases, or feature flags suitable for tests.

~~~java
@SpringBootTest
@ActiveProfiles("test")
@TestPropertySource(properties = {
    "spring.main.web-application-type=none",
    "orders.events.externalization.enabled=false"
})
class OrdersApplicationContextTests {
}
~~~

Property names in this example are illustrative; use the actual properties defined by your application. Never place production secrets or real credentials in test resources.

For dynamic properties such as a test server port or container URL, use @DynamicPropertySource:

~~~java
@SpringBootTest
class OrdersWithDynamicPropertiesTests {

    @DynamicPropertySource
    static void registerProperties(DynamicPropertyRegistry registry) {
        registry.add("integration.endpoint", () -> "http://localhost:18080");
    }
}
~~~

Keep test configuration separate from production configuration. If a test needs a fake bean, register it explicitly via test configuration or bean overriding rather than relying on a profile that accidentally disables multiple components.

## Adding test beans and replacing dependencies

Use @TestConfiguration to declare beans meant only for tests:

~~~java
@TestConfiguration
class OrdersTestConfiguration {

    @Bean
    Clock testClock() {
        return Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
~~~

Import the configuration into a test with @Import:

~~~java
@SpringBootTest
@Import(OrdersTestConfiguration.class)
class OrderTimeBehaviorTests {
}
~~~

An external dependency such as a payment gateway or email client can be replaced by a mock in the context. In Spring Framework versions supporting Mockito bean overrides, use @MockitoBean:

~~~java
@SpringBootTest
class OrderPaymentContextTests {

    @MockitoBean
    PaymentGateway paymentGateway;

    @Autowired
    OrderManagement orderManagement;

    @Test
    void handlesPaymentGatewayResponse() {
        given(paymentGateway.authorize(any()))
            .willReturn(PaymentAuthorization.approved());

        // Invoke the use case and verify the outcome.
    }
}
~~~

@MockitoBean belongs to Spring Test's bean-override mechanism in the corresponding Spring Framework versions. On older Spring Boot/Spring Framework versions, projects may use @MockBean; follow the declared dependency version.

Mock only external systems or collaborators the test does not aim to verify. If the goal is testing real transactions, repositories, or event listeners, do not mock the component under test itself.

## Verifying bean wiring and configuration conditions

A context test can verify that critical beans are created properly:

~~~java
@SpringBootTest
class OrdersWiringTests {

    @Autowired
    ApplicationContext context;

    @Test
    void registersRequiredComponents() {
        assertThat(context.getBean(OrderManagement.class)).isNotNull();
        assertThat(context.getBean(OrderRepository.class)).isNotNull();
        assertThat(context.getBean(OrderConfirmedListener.class)).isNotNull();
    }
}
~~~

Do not turn every test into a checklist asserting beans exist. A bean being instantiated does not prove its methods work or its transactions are right. Use wiring checks for key components, then verify behavior through use cases.

For conditional beans, test both enabled and disabled property branches. For example, if externalization is enabled only when broker configuration is present, verify that the adapter is created under valid configuration and does not break the context when the feature is disabled by design.

If multiple beans share a type, verify qualifiers or primary selection work properly. When a context instantiates the wrong implementation, behavioral tests catch the bug better than merely asserting bean counts.

## Verifying application events in a real context

ApplicationContext tests are useful for confirming publishers and listeners are registered properly by Spring. Events can be recorded with @RecordApplicationEvents:

~~~java
@SpringBootTest
@RecordApplicationEvents
class OrderEventContextTests {

    @Autowired
    OrderManagement orderManagement;

    @Autowired
    ApplicationEvents applicationEvents;

    @Test
    void publishesOrderConfirmed() {
        orderManagement.confirm(OrderId.of("ORD-3001"));

        assertThat(applicationEvents.stream(OrderConfirmed.class))
            .hasSize(1);
    }
}
~~~

ApplicationEvents records events within test scope. This verifies an event was published; it does not by itself prove all asynchronous listeners completed or side effects committed.

To verify listeners, wait for final outcomes with Awaitility or the Spring Modulith Scenario API. If an event is handled after commit, the test must allow the publisher's transaction to commit for real.

## Testing transactions and after-commit listeners

A context test can verify that transaction configuration and listeners work together. Key cases:

- Transaction commits: the after-commit listener is invoked per its declared phase.
- Transaction rolls back: the after-commit listener does not process uncommitted changes.
- Listener has its own transaction: the listener's side effects commit or roll back independently per configuration.
- Listener fails: publication state and recovery mechanisms obey the configured Event Publication Registry.

Spring Test automatically rolls back transactions attached to test methods or test classes by default. If a test publishes an event inside that transaction, AFTER_COMMIT listeners may not run because the transaction never commits. Use a test without an enclosing transaction or explicitly end the transaction with TestTransaction when appropriate.

~~~java
@Test
@Transactional
void commitsTransactionToTriggerAfterCommitListener() {
    orderManagement.confirm(OrderId.of("ORD-3002"));

    TestTransaction.flagForCommit();
    TestTransaction.end();

    // After the transaction ends, await the listener's side effect.
}
~~~

This example must be used with a test transaction managed by Spring Test. Never call TestTransaction if the test is not running inside a test transaction. Once the transaction ends, verify side effects using an independent query or Awaitility.

## Testing asynchronous listeners

Asynchronous listeners may start after the command method returns. Consequently, immediate assertions often produce flaky tests.

Example using Awaitility:

~~~java
@Test
void updatesProjectionAfterEventCommit() {
    orderManagement.confirm(OrderId.of("ORD-4001"));

    await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
            assertThat(orderSummaryRepository.findByOrderId(
                OrderId.of("ORD-4001")
            )).isPresent()
        );
}
~~~

Wait on a meaningful condition, such as a projection version matching the event version or a record being committed. Avoid fixed Thread.sleep durations because tests may run faster or slower than the sleep duration across machines.

If multiple listeners exist, await each side effect or an aggregate condition covering all of them. Never wait only for the fastest listener and conclude the whole context has finished processing the event.

Also configure the test executor with sufficient capacity. A shut-down executor or an undersized queue can prevent listeners from dispatching even when the beans exist.

## Testing modules with the Scenario API

Spring Modulith provides the Scenario API for writing event-flow tests. Scenario can publish an event, wait for downstream events, and assert the contents of received events.

~~~java
@ApplicationModuleTest
class OrderScenarioTests {

    @Autowired
    Scenario scenario;

    @Test
    void emitsShipmentPreparedAfterOrderConfirmation() {
        OrderConfirmed event = new OrderConfirmed(
            UUID.randomUUID(),
            OrderId.of("ORD-5001")
        );

        scenario.publish(event)
            .andWaitForEventOfType(ShipmentPrepared.class)
            .toArriveAndVerify(next ->
                assertThat(next.orderId()).isEqualTo(event.orderId())
            );
    }
}
~~~

Scenario is well suited for testing event chains and listeners within module scope. When database side effects must be verified, pair it with repository or public query API assertions. If events traverse a real broker, write separate broker integration tests.

Specific APIs and Scenario configuration depend on your Spring Modulith version. Use test support matching your project's dependencies.

## Testing dependencies between modules

A module context test can help uncover missing dependencies or out-of-boundary dependencies. Verify that a module accesses only exposed APIs and that dependent modules bootstrap properly.

When checking the entire module architecture, add a structural test:

~~~java
class ModuleArchitectureTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
~~~

This is a separate architecture check, not a substitute for ApplicationContext tests. ApplicationModules.verify() checks structure and dependencies against Spring Modulith rules; context tests check bean wiring and runtime behavior when Spring starts.

If a context only starts when importing an internal repository from another module, that may indicate the module is crossing boundaries. Prefer fixing the design to depend on a public API instead of adding test imports to hide the issue.

## Testing persistence and external dependencies

An ApplicationContext test can use a test database, embedded service, or container depending on the level of integration to verify.

| Component | Testing approach |
|---|---|
| Repository/JPA mappings | Test database matching production dialect and schema |
| Transaction manager | Invoke real use cases and verify commit/rollback |
| Kafka/RabbitMQ adapter | Test broker when verifying serialization, routing, and acknowledgement |
| HTTP client | Mock server or test server for HTTP contracts |
| Clock | Fixed clock for deterministic time testing |
| File/object storage | Adapter test or fake storage with matching behavior |

Do not replace all persistence with mocks in tests intended to verify transactions. Transaction semantics, constraints, and queries depend on the real database.

You do not need to start every external service for every context test. Use test doubles for dependencies outside the scope under test, alongside a small number of dedicated integration tests verifying adapters against real systems or equivalent containers.

## Optimizing speed and context isolation

Spring Test caches ApplicationContexts across tests with equivalent configurations. Leveraging the cache cuts startup time, whereas varying context configurations triggers cache misses.

To keep tests fast and reliable:

- Share test configurations when tests have the same scope.
- Avoid adding differing properties or mock beans unnecessarily to individual classes.
- Use module contexts instead of full application contexts when sufficient.
- Avoid @DirtiesContext unless a test genuinely renders the context unusable.
- Clean up test data instead of rebuilding the context solely for database isolation.
- Use unique IDs and explicit transaction boundaries.
- Close test resources such as containers, executors, or servers in line with their lifecycle.

Context caching does not automatically reset database data. Use an appropriate cleanup or transaction rollback strategy. For async listeners, rolling back the test transaction may not remove side effects committed in separate transactions; tests need explicit cleanup.

## Diagnosing ApplicationContext startup failures

When a test reports an ApplicationContext failure, start from the root cause in the exception chain rather than reading only the final line.

| Symptom | Common cause | Where to check |
|---|---|---|
| NoSuchBeanDefinitionException | Bean was not scanned or module is outside bootstrap scope | Check packages, component scanning, bootstrap mode, and dependencies |
| NoUniqueBeanDefinitionException | Multiple beans share the same type | Check qualifiers, primary beans, and test configurations |
| UnsatisfiedDependencyException | Constructor dependency could not be created | Follow the cause chain to the first failing bean |
| BeanCreationException | Error in factory method or lifecycle callback | Check properties, external resources, and initialization |
| Circular dependency | Beans form a dependency cycle | Fix dependency direction or split responsibilities |
| Failed to configure DataSource | Missing URL, driver, or test database | Check test profiles and properties |
| Listener does not run | Bean not registered, transaction uncommitted, or executor issue | Check event publication, phase, and async configuration |
| Test passes alone but fails in suite | Shared data, context state, or parallel execution | Isolate fixtures and cleanup |

Never add a dummy bean just to make the context start if that bean is a component meant to be verified. First determine whether the test uses the wrong bootstrap mode or the module genuinely lacks a declared dependency.

## Workflow for designing ApplicationContext tests

When adding tests for a Spring Modulith module, proceed in order:

1. Identify the behavior to test and the module that owns it.
2. Choose unit test, ApplicationModuleTest, SpringBootTest, or slice test per scope.
3. Pick the smallest bootstrap mode that still includes required dependencies.
4. Place the test class in the proper package so Spring Modulith resolves the module.
5. Configure test profiles and properties explicitly.
6. Use the module's public API to invoke use cases.
7. Verify bean wiring and business outcomes, not merely context startup.
8. When events are involved, verify publishing separately from listener completion and side effects.
9. Verify transaction commit/rollback and async behavior against real configuration.
10. Expand the context or add test doubles only for clear reasons.
11. Keep fixtures isolated, leverage context caching, and clean up resources.

Testing with an ApplicationContext verifies that Spring assembles modules properly within the chosen scope. Starting with module contexts, using public APIs, establishing deterministic environment configuration, and testing both side effects and transactions protects module boundaries while catching wiring errors before deployment.

## References

- Spring Modulith Reference — Testing Application Modules: https://docs.spring.io/spring-modulith/reference/testing.html
- Spring Modulith Reference — Application Module Structure: https://docs.spring.io/spring-modulith/reference/fundamentals.html
- Spring Boot Reference — Testing: https://docs.spring.io/spring-boot/reference/testing/index.html
- Spring Framework Reference — Testing: https://docs.spring.io/spring-framework/reference/testing.html
- Spring Framework Reference — Transaction-bound Events: https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html
