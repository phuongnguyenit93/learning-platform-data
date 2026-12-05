# How Does the Static Model Differ from Runtime Behavior?

In Spring Modulith, the static module model describes the structure and dependency relationships that can be inferred from the application's source code, packages, and metadata. Runtime behavior describes what actually happens when Spring creates the `ApplicationContext`, instantiates beans, handles requests, publishes events, and executes transactions. The two perspectives are closely related yet answer different questions.

Understanding this boundary helps interpret `ApplicationModules.verify()` results accurately, design architecture tests, and supplement them with integration tests for behaviors that only emerge when the application runs.

## 1. What does the static model describe?

Spring Modulith can analyze the codebase to build an in-memory representation of how the application is divided into modules. The starting point is usually the main Spring Boot class:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.forEach(System.out::println);
```

`ApplicationModules` uses the application class's package, package structure, Java types, and related metadata to determine modules, exposed APIs, and detectable dependency relationships. By default, direct subpackages of the package containing the application class are treated as modules; configurations such as `@ApplicationModule`, named interfaces, and `allowedDependencies` adjust how the model is formed.

This model can answer architectural questions such as:

- Which modules exist in the application and where is each module's root package?
- Which module references APIs or data types exposed by another module?
- Which module is depending on an internal package that another module has not exposed?
- Do dependency relationships form cycles or violate `allowedDependencies`?
- Does a module properly declare the named interfaces that other modules are permitted to use?

`ApplicationModules.verify()` checks architectural rules against the analyzed model. Key rules include having no cycles at the module level, accessing only permitted API packages of other modules, and complying with declared dependencies when using `allowedDependencies`.

```java
class ModuleArchitectureTests {

    @Test
    void verifiesModuleArrangement() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This is a code structure check. It does not need to send HTTP requests, execute full business workflows, connect to a database, or run every conditional branch to determine how modules depend on one another.

## 2. What does runtime behavior describe?

Runtime begins when the application boots. Spring Boot creates the `ApplicationContext`, evaluates configuration conditions, registers beans, applies proxies, and initializes required components. Afterward, requests, messages, or application events can trigger specific methods.

Runtime behavior depends on factors that the static model cannot assert from a dependency edge alone:

- Profiles, properties, and conditions such as `@Profile` and `@ConditionalOnProperty` decide which beans are actually registered.
- Execution flows decide which methods are invoked, in what order, and under which conditions.
- Spring proxies apply transactions, security, caching, or retries at invocation time.
- Application events are only processed when published and when matching listeners are triggered.
- Async execution, transaction commits, listener failures, and retries affect actual outcomes.
- Databases, HTTP services, message brokers, and external systems have their own state, latency, and failures.

Therefore, having a dependency edge in the static model does not mean a method in the target module will be called on every run. Conversely, an interaction created dynamically through reflection, bean lookup by name, or communication with external systems may not appear as a standard Java dependency edge in the model.

## 3. Comparing the two perspectives

| Aspect | Static module model | Runtime behavior |
|---|---|---|
| Input data | Packages, bytecode, types, annotations, and metadata | `ApplicationContext`, bean instances, active configuration, and live data |
| Primary question | Which modules is the code allowed to depend on? | At runtime, which components are actually created and interact? |
| Relationships | Architectural relationships inferred from structure and references | Method calls, event delivery, transactions, and system interactions |
| Conditions | Does not execute all business conditional branches | Depends on profiles, properties, bean conditions, and execution flows |
| Verification timing | Typically during tests or builds; can also be rechecked at startup | During context creation and while the application operates |
| Suitable tools | `ApplicationModules`, `verify()`, architecture tests | Spring integration tests, module integration tests, event tests, and runtime observability |
| Limitations | Does not prove business logic runs correctly or external systems are available | A single run or test suite does not cover every execution path and configuration |

You should not use one perspective to completely replace the other. The static model helps keep architectural boundaries stable; runtime testing and observability confirm that components actually collaborate properly when the application runs.

## 4. Example: direct bean dependency

Suppose the `orders` module calls the `inventory` module through a Spring bean:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class OrderManagement {

    private final InventoryManagement inventory;

    OrderManagement(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    void complete(Order order) {
        inventory.reserve(order.getProductId(), order.getQuantity());
    }
}
```

If `InventoryManagement` is a type exposed by the `inventory` module, the model can record that `orders` depends on `inventory`. This is an architectural relationship that must be accounted for even if the `complete()` method is only called in a rare flow.

At runtime, Spring must supply a matching bean for the constructor. If the bean is excluded from the context by a profile or configuration condition, the application may fail to start. If the bean is created successfully, the call to `reserve()` only occurs when the execution flow reaches `complete()`.

Thus, the static model tells you that the dependency exists in the code; runtime determines whether the bean is created and whether the call actually happens.

## 5. Example: events reverse dependency direction and processing flow

Events let a module publish an event without needing to know which modules will receive it. Consider the `orders` module exposing the `OrderCompleted` event in its API:

```java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {
}
```

The `orders` module publishes the event after completing an order state change:

```java
package com.acme.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderManagement {

    private final ApplicationEventPublisher events;

    OrderManagement(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    void complete(Order order) {
        order.complete();
        events.publishEvent(new OrderCompleted(order.getId()));
    }
}
```

The `inventory` module listens to that event:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderCompleted {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update inventory for the completed order.
    }
}
```

This example highlights two directions that must be distinguished:

1. **Dependency direction in the static model:** `inventory` references the `OrderCompleted` type exposed by `orders`, so `inventory` depends on `orders`'s event contract.
2. **Event flow direction at runtime:** `orders` publishes `OrderCompleted`, and then the listener in `inventory` receives and processes the event.

```text
Static dependency model:
inventory ───── depends on OrderCompleted type ─────> orders

Runtime event flow:
orders ───── publish OrderCompleted ─────> inventory listener
```

The arrows in the two lines represent two different concepts. The first arrow shows which module references which module's contract. The second arrow shows where the event is published and where it is received. If you read a dependency graph as a runtime sequence diagram, you can reach the wrong conclusion about dependency direction.

`@ApplicationModuleListener` is Spring Modulith's way of declaring a listener for module integration. This annotation combines asynchronous processing, a transaction-bound listener, and a separate transaction for the listener. The Event Publication Registry can record publications for transactional listeners, mark them complete upon successful processing, and retain incomplete publications for appropriate recovery mechanisms.

A declared event does not mean the listener has processed it successfully. Runtime behavior also depends on the publisher's transaction, commit timing, async configuration, whether the listener is registered, errors in the listener, and publication persistence configuration.

## 6. `verify()` and the runtime verifier have different roles

The following call is commonly used in architecture tests:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

It analyzes the codebase and reports errors if module structure violates enabled rules. This call does not boot a full Spring `ApplicationContext` by itself and does not confirm that every bean can be instantiated in the deployment environment.

Spring Modulith also provides runtime support via the `spring-modulith-runtime` dependency. When `spring.modulith.runtime.verification-enabled=true` is enabled, `RuntimeApplicationModuleVerifier` can check module arrangement during application startup and halt the application if violations are detected. This configuration brings architectural verification into startup, yet the check itself is still based on the module model and architectural rules.

Gradle example:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-runtime'
}
```

`application.properties` example:

```properties
spring.modulith.runtime.verification-enabled=true
```

Runtime support also includes `ApplicationModuleInitializer`. Spring Modulith runs initializers in an order based on the module dependency structure. This initialization order uses the dependency model to coordinate startup; it is not a record of the order in which business methods are invoked during the application's lifecycle.

## 7. Choosing the right type of check

| Goal | Recommended check | What to confirm |
|---|---|---|
| Prevent modules from accessing internal packages | `ApplicationModules.of(...).verify()` | The model has no access permission violations |
| Prevent dependency cycles | Architecture tests | The module-level dependency graph is a directed acyclic graph |
| Restrict allowed module dependencies | `allowedDependencies` and `verify()` | Every edge is in the permitted list |
| Check beans created per profile | Spring integration test with the matching profile | Context starts successfully and expected beans exist |
| Check service call flows | Integration test invoking actual use cases | Business outcomes and interactions between beans are correct |
| Check event listeners | Module integration test publishing events and asserting post-processing results | Listener is registered, transaction commits, and processing completes |
| Check recovery of failed events | Event Publication Registry tests | Failed or incomplete publications are observed and handled per policy |
| Understand interactions while running | Runtime observability and tracing | Actual interaction flow, processing duration, and emerging errors |

For module integration tests, Spring Modulith provides `@ApplicationModuleTest` to bootstrap the module scope under test. This is a complementary verification layer to `verify()`: tests can observe actual beans and interactions within the Spring context. When testing `@ApplicationModuleListener`, design tests to account for transaction commit timing and asynchronous processing; merely publishing an event and asserting immediately can yield flaky results.

## 8. Workflow combining the two perspectives

A practical workflow can proceed in the following order:

1. **Identify boundaries:** use `ApplicationModules.of(ShopApplication.class)` to inspect detected modules, API packages, and dependencies.
2. **Set rules:** declare named interfaces and `allowedDependencies` to constrain contracts between modules.
3. **Lock down architecture:** run `verify()` in tests or builds to catch internal access, unlisted dependencies, and cycles.
4. **Verify context:** write integration tests for key profiles and configurations to confirm beans are actually registered.
5. **Verify interactions:** test service calls, events, transactions, and observable runtime outcomes.
6. **Monitor in deployment:** use logs, metrics, traces, and the Event Publication Registry where appropriate to catch interactions or errors that only appear in real environments.

If a static test fails, fix the module structure or contract before adding exceptions. If the static model is valid but runtime fails, inspect Spring configuration, bean creation conditions, transactions, async execution, and external dependencies. This separation helps pinpoint the right layer of the problem.

## 9. Conclusions you should not draw

- **"`verify()` passing means the application can run."** Incorrect. It confirms the checked architectural rules, not the entire Spring context, database, or external systems.
- **"Having a dependency edge means the target module is always called."** Incorrect. Edges represent relationships inferred from code and metadata; calls still depend on execution paths.
- **"No edge means no runtime interaction is possible."** Not guaranteed. Reflection, dynamic bean lookups, message brokers, and HTTP can create interactions not represented as direct Java type references.
- **"The runtime verifier tests all business flows."** Incorrect. The runtime verifier checks module arrangement during startup; integration tests and runtime observability are still required.
- **"Event flow and dependency direction always point the same way."** Incorrect. Listeners typically depend on the event type exposed by the publisher module, whereas events flow from publisher to listener.

When reading a dependency graph, always determine whether it describes architectural dependency relationships or execution flow. Then use the appropriate kind of check to verify what that model alone cannot prove.

## References

- [Spring Modulith – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith – Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [ApplicationModuleListener API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)
