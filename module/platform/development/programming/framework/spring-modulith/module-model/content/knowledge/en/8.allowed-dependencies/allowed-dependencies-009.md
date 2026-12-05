# Contract Testing After Adding a New Module

When adding an Application Module to a modular monolith, the fact that the application compiles does not prove the new module conforms to the architecture or communicates properly with existing modules. An import might accidentally point to an internal package; a new dependency might exceed the allowed list; a listener might receive an event without producing the expected business outcome.

Therefore, after adding a module, verification is needed at multiple levels:

1. **Architecture structure tests** to confirm the module graph and dependency rules remain valid.
2. **Module integration tests** to verify the new module works within its own Spring context.
3. **Consumer/provider contract tests** to ensure the consuming module relies only on exposed APIs and the providing module preserves expected behavior.
4. **Event flow tests** if the new module communicates via application events.

This lesson uses the example of adding a **shipping** module to an application with **orders** and **inventory**, then builds tests that catch architectural and integration errors.

## 1. Identifying Affected Contracts When Adding a Module

Suppose the application currently has:

- **orders**: manages orders and publishes the **OrderPlaced** event.
- **inventory**: reserves stock and manages inventory quantities.
- **shipping**: a new module that receives confirmed orders to schedule delivery.

The **shipping** module needs to reference the **OrderPlaced** event from **orders**. If the event resides in the **events** Named Interface, the new module must declare a dependency on that exact interface:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.acme.shop.shipping;
~~~

After adding the module, the questions that need answers are:

- Does Spring Modulith recognize **shipping** as an Application Module?
- Does **shipping** only use contracts exposed by **orders**?
- Does the new dependency create a cycle or access an internal package?
- Does the listener in **shipping** react properly to **OrderPlaced**?
- Do existing APIs or events of **orders** still satisfy existing consumers?

Each question requires the right type of test. No single test can replace all levels of verification.

## 2. Structure Testing with ApplicationModules.verify()

First, create an architecture test at the application level:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

**ApplicationModules.of(ShopApplication.class)** analyzes the package structure to build the module model. **verify()** checks critical architectural rules, including:

- No dependency cycles between Application Modules.
- Modules do not access types belonging to internal packages of another module under closed-module rules.
- Actual outgoing dependencies conform to **allowedDependencies** if the module declares an allowlist.

When **shipping** is added, this test can catch errors such as:

~~~java
// Don't do this: shipping references orders' internal implementation.
import com.acme.shop.orders.internal.OrderRepository;
~~~

Or an unpermitted dependency:

~~~java
// shipping declares only using orders :: events,
// yet the source code imports inventory's API.
import com.acme.shop.inventory.StockReservation;
~~~

In that case, determine whether the new module actually needs that contract. If it does, expose an appropriate API and intentionally update **allowedDependencies**. Do not broaden dependency permissions just to make the test pass without reviewing the design.

**verify()** checks structural and dependency rules. It does not check the business payload of an event, the calculation result of an API, or whether a bean actually produces the right outcome at runtime.

## 3. Isolated Integration Testing for the New Module

Spring Modulith provides **@ApplicationModuleTest** to bootstrap a Spring context scoped to the Application Module under test. Add the test starter to your build configuration:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

Place the test class in the package of the module under test or one of its sub-packages. For example:

~~~java
package com.acme.shop.shipping;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class ShippingModuleTests {

    // Integration tests for the shipping module.
}
~~~

This test initializes the **shipping** module via Spring Modulith's module slicing mechanism. Component scanning, auto-configuration, and entity scanning are restricted to the module under test. As a result, the test can catch cases where a module accidentally relies on beans only created by configuration outside its boundaries.

### Choosing the Right Bootstrap Mode

**@ApplicationModuleTest** supports three bootstrap modes:

| Mode | Spring Context Scope |
|---|---|
| **STANDALONE** | Only the module under test; this is the default |
| **DIRECT_DEPENDENCIES** | The module under test and the modules it directly depends on |
| **ALL_DEPENDENCIES** | The module under test along with the entire dependency tree, including transitive dependencies |

For example, to test **shipping** together with the modules it directly depends on:

~~~java
package com.acme.shop.shipping;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class ShippingIntegrationTests {
}
~~~

Choose the mode according to the test objective:

- Use **STANDALONE** to test a module in isolation and replace external beans with mocks when needed.
- Use **DIRECT_DEPENDENCIES** when verifying integration with modules the current module calls directly.
- Use **ALL_DEPENDENCIES** when a scenario genuinely requires the entire dependent module tree.

Do not expand the context to the entire application out of habit. If a module requires too many beans from other modules just to start up, that may be a sign of high coupling. Consider mocking external dependencies or redesigning the contracts.

## 4. Mocking Out-of-Module Dependencies in Isolated Tests

Suppose **shipping** calls the **OrderManagement** API of **orders**. In a **STANDALONE** test, Spring only boots the **shipping** module; the **OrderManagement** bean in the other module is not loaded into the context. That bean can be replaced with a mock:

~~~java
package com.acme.shop.shipping;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.acme.shop.orders.OrderManagement;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class ShippingModuleTests {

    @MockitoBean
    OrderManagement orderManagement;

    @Autowired
    ShippingService shippingService;

    @Test
    void requestsOrderDetailsThroughPublicApi() {
        when(orderManagement.findOrder("order-42"))
            .thenReturn(new OrderDetails("order-42", "customer-7"));

        shippingService.prepareShipment("order-42");

        verify(orderManagement).findOrder("order-42");
    }
}
~~~

This example illustrates isolating the consumer via the public contract. **OrderManagement**, **OrderDetails**, and **ShippingService** are illustrative types; in a real application, replace them with your actual APIs and business logic. The key aspect of the test is that **shipping** only knows **OrderManagement**, without needing to know **orders**' implementation classes.

If real integration testing with the **OrderManagement** bean is needed, you can choose **DIRECT_DEPENDENCIES**. In that case, the context will also load the **orders** module if it is a direct dependency of **shipping**.

## 5. Testing Public API Behavior

Consumer/provider contract testing should focus on the behavior promised by the API. For example, if **orders** exposes:

~~~java
package com.acme.shop.orders;

public interface OrderManagement {

    OrderDetails findOrder(String orderId);
}
~~~

Consumers should rely only on the signature and semantics of **findOrder**. When adding **shipping**, verify that:

- **findOrder** still returns the matching order for the requested ID.
- Invalid order states are handled according to the defined contract.
- Returned data does not accidentally expose internal entities or repositories.
- Changing **orders**' implementation does not force **shipping** to modify its source code if the public contract remains unchanged.

Tests of the providing module should verify business results and edge cases. Consumer tests should verify that it uses the public API properly. When a contract changes, run both sets of tests to catch incompatible changes.

## 6. Testing Event Contracts with Scenario

If **shipping** receives the **OrderPlaced** event, checking the module graph alone is not enough. You must confirm the event is published and the listener produces the expected result.

Spring Modulith provides **Scenario** inside tests using **@ApplicationModuleTest**. You can test an event flow as follows:

~~~java
package com.acme.shop.shipping;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.acme.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ShippingEventTests {

    @Test
    void schedulesShipmentAfterOrderPlaced(Scenario scenario) {
        scenario.publish(new OrderPlaced("order-42"))
            .andWaitForEventOfType(ShipmentScheduled.class)
            .matching(event -> event.orderId().equals("order-42"))
            .toArriveAndVerify(event ->
                assertEquals("order-42", event.orderId())
            );
    }
}
~~~

The scenario consists of:

1. Publishing the **OrderPlaced** event as the stimulus.
2. Waiting for the matching **ShipmentScheduled** event to be published.
3. Verifying the received event has the expected order ID.

**Scenario** also supports starting with a call to a Spring bean and waiting for an event or state change. For asynchronous or transactional event listeners, this API manages waiting for results instead of resorting to arbitrary **Thread.sleep()** calls.

Note: **Scenario**'s stimulus runs within a transaction callback to ensure events and transactional listeners are processed through the proper mechanism. The callback may open a new transaction; database changes caused by the stimulus are not rolled back by default with the test transaction. Clean up test data explicitly, for example using the cleanup operations provided by Scenario.

## 7. Reviewing Dependency Contracts After Adding a Module

In addition to general structure tests, you can create a dependency review table for the new module:

| Item | What to confirm | How to test |
|---|---|---|
| Module discovered | Correct root package and module appears in the model | **ApplicationModules.of(...).verify()** |
| Proper API usage | Consumer imports types from API package or Named Interface | Import review and module tests |
| Allowed dependencies | Outgoing dependencies match **allowedDependencies** | **verify()** |
| No cycles | Dependency graph has no cycles | **verify()** |
| Beans wired | Provider/consumer boot properly in the right context | **@ApplicationModuleTest** |
| Stable API behavior | Business results satisfy the contract | Unit/integration contract tests |
| Events handled properly | Listener produces expected event or state | **Scenario** |

A new module can be structurally valid yet behave incorrectly. Conversely, business tests might pass while the module is importing an internal package. Maintain both architectural tests and behavioral tests.

## 8. Integrating Tests into CI

A module verification pipeline can run in this sequence:

1. Compile source and tests to catch type, import, or API signature errors.
2. Run architecture tests containing **ApplicationModules.verify()**.
3. Run unit tests for the new module's business logic.
4. Run **@ApplicationModuleTest** for the new module and affected consumers.
5. Run necessary event scenarios or integration tests.

When adding a module, ensure tests of modules depending on modified APIs are also run. If using Spring Modulith's change-aware test execution, you can configure **spring-modulith-junit** to select tests based on modified modules and modules depending on them. This mechanism optimizes test execution scope; it does not replace pipeline configuration and checking build results.

## 9. Common Testing Mistakes

**Running only verify() and concluding the contract is sound.** **verify()** checks module structure and dependency rules; it does not verify business outcomes. Add API or event tests for behavior you need to protect.

**Using @SpringBootTest for every module test.** An application-wide context can mask the fact that a module relies on beans outside its boundaries. Use **@ApplicationModuleTest** to see the module's scope clearly and choose which dependencies to include.

**Widening the bootstrap mode just to fix missing-bean errors.** Including all dependencies can make tests overly broad and hard to isolate. If you only need to check how a consumer calls a contract, mock out-of-module beans with **@MockitoBean**.

**Mocking the very API under test.** If the goal is to verify the provider fulfills the contract properly, do not mock that provider in the test. Test the providing module separately, then test the consumer with mocks at the appropriate boundary.

**Testing only implementation classes.** Consumers depend on public APIs. Tests should invoke through the API or event contract so changing implementations does not render the tests meaningless.

**Skipping cleanup in event tests.** Transactional scenarios can leave behind data after the test finishes. Design explicit cleanup so tests can run repeatedly and reliably.

## 10. Post-Addition Workflow for a New Module

When introducing a new module into the application, execute in order:

1. Confirm the new module has an appropriate root package and public contracts.
2. Declare **allowedDependencies** matching the exact API packages or Named Interfaces the module needs to use.
3. Run **ApplicationModules.of(ShopApplication.class).verify()** to check the application-wide structure.
4. Write **@ApplicationModuleTest** in the new module's package to test the module slice.
5. Mock out-of-module dependencies when testing in isolation; choose an expanded bootstrap mode when real dependency integration is genuinely needed.
6. Write consumer/provider tests for affected APIs.
7. If communicating via events, use **Scenario** to verify stimulus and outcome.
8. Run the entire relevant test suite in CI before accepting the change.

When all these levels of testing pass together, the team has strong evidence that the new module is wired properly through public contracts, obeys dependency rules, and preserves the behavior other modules rely on.

## References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): checking the module graph, internal package access, and dependency rules.
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): spring-modulith-starter-test, @ApplicationModuleTest, bootstrap modes, @MockitoBean, and Scenario.
- [Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html): bootstrap configuration for module integration tests.
