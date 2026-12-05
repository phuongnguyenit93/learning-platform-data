# Testing dependencies between Spring Modulith modules

A Spring Modulith module often needs capabilities provided by another module. For example, an orders module calls the public API of a payments module, a shipping module consumes order information, or a reporting module reads data published by business modules. When testing, you need to decide which dependent modules are started for real, which are replaced by test doubles, and how wide the application context scope should be.

Spring Modulith provides `@ApplicationModuleTest` to boot part of an application along module boundaries. The `mode` attribute lets you select how many dependencies are included in the test context. Choosing the right mode helps verify the required interactions while keeping tests focused, fast, and explicit about module dependencies. This is important in the `SPRING_MODULITH_APPLICATION_EVENTS` module because publishers, listeners, and collaborating modules are often connected through events or public APIs.

## 1. What is a dependency in module testing?

In a modular architecture, a dependency is a relationship where one module needs a contract or component owned by another module. For example:

```text
orders  --->  payments
orders  --->  inventory
reporting ---> orders
```

In this diagram, the `orders` module depends on the APIs of `payments` and `inventory`; `reporting` depends on the API exposed by `orders`. A test for the `orders` module may need to:

- Bootstrap only the `orders` module to test internal logic.
- Also bootstrap `payments` and `inventory` to test interactions with direct dependencies.
- Bootstrap transitive dependencies as well if the behavior under test spans multiple modules.
- Bootstrap the entire application for a small number of end-to-end integration flows.

Choosing the context scope is a decision about test depth. The wider the context, the more beans, configurations, databases, and infrastructure are initialized; tests can verify more interactions, but also tend to run slower and become more environment-dependent.

## 2. `@ApplicationModuleTest` and bootstrap modes

`@ApplicationModuleTest` is a Spring Modulith Test annotation used to create an application context focused on the module under test. The module is resolved based on the test's location/package in the application structure following Spring Modulith conventions.

The `mode` attribute controls which modules are included in the context. Commonly used modes are:

| Bootstrap mode | Initialization scope | When to use |
| --- | --- | --- |
| `STANDALONE` | Only the module under test | Testing a module independently or when dependencies are replaced with test doubles |
| `DIRECT_DEPENDENCIES` | The module under test and the modules it directly depends on | Testing collaboration with the public APIs of immediate dependencies |
| `ALL_DEPENDENCIES` | The module under test along with all direct and transitive dependencies | Testing flows requiring dependent modules across multiple layers |
| `ALL` | All application modules | Broad integration testing when verifying many modules working together |

Example:

```java
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.STANDALONE)
class OrderModuleTests {
    // Bootstrap only the orders module.
}
```

When direct dependencies are needed:

```java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderWithDependenciesTests {
    // Bootstrap orders and the modules orders directly depends on.
}
```

Enum names and APIs must match the Spring Modulith version managed by your project. Use the project's BOM to align `spring-modulith-test` or the corresponding test starter, rather than picking an incompatible standalone version alongside Spring Boot.

## 3. Dependency mode does not mean mocking dependencies

`mode` determines which modules are bootstrapped into the Spring context. It does not automatically turn external dependencies into mocks.

For example, `DIRECT_DEPENDENCIES` can initialize the real payments module if the orders module directly depends on it. A `PaymentGateway` connecting to an external system still needs to be configured or replaced with a fake/mock according to the test's purpose.

Distinguish three groups:

| Group | Common handling |
| --- | --- |
| Internal module that is a dependency under test | Initialize the real module via an appropriate bootstrap mode |
| External system such as a payment provider, email, or broker | Fake, mock, or test container depending on the assurance needed |
| Dependency unrelated to the behavior under test | Exclude from the context if possible |

If a test only needs to verify that `OrderService` invokes `PaymentPort` properly, `STANDALONE` can be used with a test double for the port. If the goal is to verify that the payments module's public contract works properly, initialize the real payments module and substitute only the external gateway.

## 4. Placing tests in the right module package

Spring Modulith resolves modules from packages and the application's module structure. Therefore, tests should live in a package belonging to the module under test, typically in the test source set under the package corresponding to the main module.

Example structure:

```text
com.example.shop
├── orders
│   ├── OrderManagement.java
│   ├── Order.java
│   └── ...
├── payments
│   ├── PaymentManagement.java
│   └── ...
└── inventory
    ├── InventoryManagement.java
    └── ...
```

Tests for the `orders` module should be placed in package `com.example.shop.orders` or an appropriate subpackage. Example:

```java
package com.example.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderManagementModuleTests {
}
```

If a test is placed in the root package or a package not belonging to the intended module, the resolved module may not match expectations. When a test initializes the wrong scope, first check the test's package and module boundaries; do not immediately raise the bootstrap mode to `ALL` to hide the issue.

## 5. When to use `STANDALONE`?

`STANDALONE` fits when testing a module as an isolated unit. Dependencies from other modules can be replaced with test doubles via ports or test beans.

Example where the orders module needs to call a payment port:

```java
public interface PaymentUseCase {
    PaymentResult requestPayment(PaymentRequest request);
}
```

```java
@Service
class OrderApplicationService {

    private final PaymentUseCase payments;
    private final OrderRepository orders;

    OrderApplicationService(
            PaymentUseCase payments,
            OrderRepository orders
    ) {
        this.payments = payments;
        this.orders = orders;
    }

    @Transactional
    public void submit(Order order) {
        orders.save(order);
        payments.requestPayment(PaymentRequest.forOrder(order));
    }
}
```

In a standalone test, you can supply a fake implementation for `PaymentUseCase`:

```java
@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.STANDALONE)
class OrderStandaloneTests {

    @TestConfiguration
    static class TestDependencies {

        @Bean
        PaymentUseCase paymentUseCase() {
            return request -> PaymentResult.accepted("test-payment");
        }
    }

    @Autowired
    OrderApplicationService orders;
}
```

This is an illustrative example of test configuration. Ensure test beans are imported/recognized in the context according to your project setup and do not conflict with production beans. If the Spring context already has a bean of the same type, use your Spring Test version's bean-overriding mechanism or an explicit test configuration.

The advantage of standalone tests is focusing on the logic and contracts owned by the module. The drawback is that test doubles do not verify whether the real dependent module works properly; separate tests are needed for the module providing that API.

## 6. When to use `DIRECT_DEPENDENCIES`?

Choose `DIRECT_DEPENDENCIES` when a module's behavior depends directly on the public APIs of one or more other modules and real collaboration needs to be verified.

For example, `orders` uses `payments` and `inventory`. A test can bootstrap those three modules:

```java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderDependencyIntegrationTests {

    @Autowired
    OrderApplicationService orders;

    @Autowired
    PaymentRepository payments;

    @Autowired
    InventoryRepository inventory;

    @Test
    void submitsOrderUsingPaymentAndInventoryModules() {
        // Arrange data via the appropriate API/repository.
        // Invoke the orders use case.
        // Assert the state owned by each module.
    }
}
```

This test can verify interactions through the real beans of dependent modules. However, be cautious when injecting internal repositories of another module. Tests should prefer the module's public API; directly accessing private repositories can couple tests to storage structure and defeat the purpose of module boundaries.

If the `orders` module only depends on a public abstraction of `payments`, direct dependency tests help catch contract changes or incompatible wiring. The external payment system should still be faked or run in a sandbox/test container depending on scope.

## 7. When to use `ALL_DEPENDENCIES`?

`ALL_DEPENDENCIES` fits when the behavior under test traverses multiple dependency layers. For example:

```text
reporting -> orders -> payments
                     -> inventory
```

If a test for `reporting` needs data from `orders`, and `orders`'s flow in turn depends on `payments` or `inventory`, this mode brings every dependency in the graph into the context.

```java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.ALL_DEPENDENCIES
)
class ReportingWithDependenciesTests {
    // Bootstrap reporting and its transitive dependencies.
}
```

This mode is helpful for certain module-scoped integration flows, though it can enlarge the context noticeably. If a test needs modules that are not dependencies of the module under test, `ALL_DEPENDENCIES` will not necessarily include them; distinguish the dependency graph from the entire application.

Do not pick this mode by default for every test. When a transitive dependency is irrelevant to the behavior under test, consider splitting the test or substituting the external dependency at an appropriate boundary.

## 8. When to use `ALL`?

`ALL` bootstraps all application modules. This mode fits broad integration tests, such as verifying a workflow that crosses modules without direct dependency relationships or verifying listeners across multiple modules reacting to an event.

For example, an event is published by the orders module and listened to by inventory, billing, and notifications modules. Consumers typically should not introduce a compile-time dependency back on the publishing module. Therefore, bootstrapping only the publisher module's dependencies does not guarantee every consumer's listener is initialized. A test using `ALL` or `@SpringBootTest` can be appropriate for checking that end-to-end flow.

```java
@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.ALL)
class OrderWorkflowIntegrationTests {
    // Test a workflow requiring multiple modules in the application.
}
```

Do not use `ALL` to fix a module test that is missing a bean without investigating the root cause. A full-application context can hide undeclared dependencies, slow down tests, increase configuration conflicts, and make failures harder to localize.

## 9. Dependencies between modules and event listeners

In an event-driven architecture, the module publishing an event does not necessarily depend on the modules listening to that event. For example:

```text
orders --publishes OrderCompleted--> application event bus
                                      |       |        |
                                      v       v        v
                                  inventory billing notifications
```

The `orders` module only needs to expose the event contract. The `inventory`, `billing`, and `notifications` modules register their own listeners. You should not introduce reverse dependencies from `orders` to every consumer solely to test them.

Accordingly, there are three distinct ways to organize tests:

1. Test the publisher inside the `orders` module, verifying the event is emitted with the right payload.
2. Test each listener inside the listener-owning module by actively publishing the corresponding event and verifying that module's behavior.
3. Use a few broad integration tests with `ALL` or `@SpringBootTest` to verify workflows across multiple modules.

This layering keeps dependency directions clean and lets failures be pinpointed to the module that owns the behavior.

## 10. Replacing external dependencies with mocks or fakes

Module dependencies and external infrastructure dependencies need different strategies. Another module within the same application can be started for real to check contracts. External systems such as a payment provider, SMTP, object storage, or message broker usually need fakes, mocks, or test containers.

In Spring versions supporting `@MockitoBean`, you can replace a bean in the context with a mock:

```java
@ApplicationModuleTest
class OrderGatewayTests {

    @MockitoBean
    PaymentGateway paymentGateway;

    @Autowired
    OrderApplicationService orders;

    @Test
    void requestsPaymentThroughGateway() {
        // Configure mock behavior, invoke the use case, and verify the result.
    }
}
```

`@MockitoBean` comes from Spring Test in recent Spring Framework lines. On older versions, a project may use Spring Boot's `@MockBean` or a custom test configuration. Choose the annotation matching your BOM and Spring version.

Fakes work well when simulating stateful behavior—for instance, a payment gateway returning pending then success. Mocks work well when verifying a specific interaction. Testcontainers fits when verifying real protocol semantics and behavior of a database or broker.

Do not mock every module dependency in every test. If all dependencies are mocked, the test only confirms the module under test calls mocks properly without proving contracts between modules remain compatible.

## 11. Dependency tests and Spring context configuration

When widening the bootstrap mode, the number of loaded beans and configurations grows as well. Common issues include:

- Missing beans because a dependent module was not bootstrapped.
- Two modules declaring beans with incompatible names or types.
- Auto-configuration attempting to connect to an external database/broker in tests that do not need that infrastructure.
- Test configurations getting component-scanned beyond their intended scope.
- Production beans being created alongside replacement fakes.
- Tests depending on local developer machine profiles or properties.

Resolve these in order:

1. Check which module is inferred from the test's package.
2. Determine whether the dependency is an internal module or an external system.
3. Pick the smallest bootstrap mode covering the behavior under test.
4. For external dependencies, explicitly configure fakes/mocks or Testcontainers.
5. Scope profiles, properties, and test configurations only to the tests that need them.
6. If the context grows too wide, split tests into smaller classes instead of adding global overrides.

A `NoSuchBeanDefinitionException` can indicate either an unbootstrapped dependency or a test relying on a bean outside the module. Do not jump straight to `ALL`; first identify which module owns that bean and whether the dependency matches the intended architecture.

## 12. Testing dependencies through public APIs

A module should expose an API that consumers are permitted to use. Dependency tests should interact through that API rather than accessing internal classes or repositories.

For example, the `payments` module exposes:

```java
public interface PaymentManagement {
    PaymentResult requestPayment(PaymentRequest request);
}
```

The `orders` module injects `PaymentManagement` and does not depend on `payments`'s implementation or repository. In a direct-dependency test, start the real `payments` module and call the `orders` use case; assertions can inspect results via the appropriate API or exposed state.

If a test needs to query `payments`'s internal tables directly, that may signal the test is coupled to implementation details. Consider verifying through business outcomes or exposed read APIs instead. When `payments`'s own persistence needs verification, write tests inside the `payments` module.

## 13. Testing dependencies with application events

An application event is a different communication contract from a direct API call. Dependency tests need to clarify whether the target is the publisher, the listener, or the entire workflow.

| Target | Appropriate test scope |
| --- | --- |
| Publisher emits the right event and payload | Test inside the publisher module, using `ApplicationEventPublisher` or `@RecordApplicationEvents` where suitable |
| Listener handles the event properly | Test inside the listener-owning module, publish the input event, and check side effects |
| Listener uses a service from a direct dependency | `DIRECT_DEPENDENCIES` if the real dependent module is needed |
| Flow crosses transitive dependencies | `ALL_DEPENDENCIES` |
| One event triggers multiple unrelated consumers | Broad integration test with `ALL` or `@SpringBootTest` |

For instance, a test in the inventory module can publish `OrderCompleted` and verify that the reservation is updated. That test does not need the orders module started if it only checks the listener. A broader workflow test can start multiple modules to verify the publisher and listeners are wired together within the application.

If a listener is asynchronous or runs after commit, wait for the completion condition with `Scenario` or an await mechanism with a timeout. Never assume `publishEvent()` returning means every listener has finished.

## 14. Choosing a bootstrap mode by goal

Use the following decision table:

| Question | Initial choice |
| --- | --- |
| Only need to test module logic and internal APIs? | `STANDALONE` |
| Need direct module dependencies running for real? | `DIRECT_DEPENDENCIES` |
| Need the entire chain of modules used by direct dependencies? | `ALL_DEPENDENCIES` |
| Need multiple modules without direct dependencies running together? | `ALL` or `@SpringBootTest` |
| Need to test an external service? | Keep appropriate module scope and replace the service with a fake/mock or container |
| Need to test a real broker? | Integration test with a test broker, not merely widening module bootstrap |

Choose the mode based on the question the test must answer, not on a desire to "boot as much as possible." Small test contexts reveal missing dependency declarations and reduce CI execution cost.

## 15. Organizing the test suite for speed and reliability

A module can have multiple test classes with different bootstrap modes:

```text
orders/
├── OrderApplicationService.java
├── PaymentManagement.java
└── ...

test/
└── orders/
    ├── OrderUnitTests.java                  // Unit tests, no context bootstrap
    ├── OrderStandaloneTests.java            // STANDALONE
    ├── OrderDependencyTests.java             // DIRECT_DEPENDENCIES
    └── OrderWorkflowIntegrationTests.java    // ALL or SpringBootTest
```

You do not necessarily need all four files for every module. This layout merely illustrates separating goals. Keep full-application tests to the necessary minimum and let most tests run in small module contexts or unit tests.

Spring Test can cache application contexts based on configuration. If every test class introduces different mocks, properties, or imports, the number of contexts created can grow. Group tests sharing the same configuration where reasonable, without sharing mutable state across tests. Test data should have unique identifiers and be cleaned up per lifecycle.

## 16. Common mistakes when testing dependencies

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `ALL` for every module test | Large context, slow tests, heavy configuration coupling | Pick the smallest appropriate mode |
| Assuming `DIRECT_DEPENDENCIES` mocks dependencies | Tests may call real modules or miss external beans | Separate bootstrap mode from mocking strategy |
| Placing tests outside the module package | Spring Modulith may resolve the wrong module | Place tests in the corresponding package |
| Mocking every other module | Contracts between modules go untested | Keep selected internal dependencies real in integration tests |
| Injecting another module's internal repository | Tests couple to implementation | Use public APIs and test persistence in the owning module |
| Raising mode to fix missing beans without root-cause analysis | Masks unclear dependencies | Identify which module owns the bean and why it is needed |
| Treating event consumers as dependencies of the publisher | Creates unnecessary reverse dependencies | Test listeners in consumer modules; use broad workflow tests when needed |
| Not isolating external services | Tests depend on network, credentials, and environment state | Use fakes/mocks or test containers |
| Testing async flows with immediate assertions | Flaky tests because listeners have not completed | Use `Scenario` or await with a timeout |
| Sharing data across contexts | Tests interfere with each other | Separate data, explicit cleanup, and clear transactions |

## 17. Workflow for building dependency tests

When writing tests for a Spring Modulith module, follow this sequence:

1. Identify the module under test and the business behavior to prove.
2. List direct module dependencies, transitive dependencies, and external systems.
3. Place tests inside a package belonging to the module under test.
4. Pick `STANDALONE`, `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`, or `ALL` per required scope.
5. Keep module dependencies real if the goal is to verify inter-module contracts.
6. Replace external infrastructure with fakes/mocks or test containers as appropriate.
7. Interact via public APIs and event contracts, avoiding internal details of other modules.
8. For async or after-commit events, wait for completion state with appropriate test support.
9. Separate module-level tests from a small set of full-application workflow tests.
10. Monitor context startup time and test suite stability in CI.

Dependency testing confirms that a module can collaborate with the modules it genuinely depends on while preserving meaningful architectural boundaries. When you choose bootstrap modes purposefully, use real modules where contracts must be verified, and substitute external infrastructure with appropriate test doubles, the test suite validates essential integration without pulling in the entire application for every test.
