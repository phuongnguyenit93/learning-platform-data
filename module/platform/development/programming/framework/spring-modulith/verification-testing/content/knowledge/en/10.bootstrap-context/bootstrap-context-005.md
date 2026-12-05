# `@MockBean` and Mechanisms for Replacing Collaborators

## 1. When Does a Module Test Need to Replace a Collaborator?

In Spring Modulith, `@ApplicationModuleTest` lets you test an application module using a Spring Boot test context constrained by module boundaries. By default (`BootstrapMode.STANDALONE`), the business beans of the module under test are selected for bootstrapping; business beans of dependent modules are not automatically included. However, a module service's constructor may require an API provided by another module, such as `InventoryLookup` or `PaymentGateway`.

For example: the `orders` module handles order placement requests, while the `inventory` module owns stock-checking logic. `CheckoutService` in `orders` uses the public `InventoryLookup` interface. When a module test loads only `orders`, without a real `InventoryLookup` implementation, Spring may report `UnsatisfiedDependencyException` while constructing `CheckoutService`.

That is when **replacing a collaborator** is needed: providing a simulated bean or overriding an existing bean to actively control responses from outside the boundary. Options include `@MockBean`, `@MockitoBean`, a fake from `@TestConfiguration`, a bean imported via `@Import`, or expanding the bootstrap scope to use the real bean. Each option verifies something different.

In the `SPRING_MODULITH_VERIFICATION_TESTING` learning module, replacing collaborators serves a broader goal: verifying architectural boundaries with `ApplicationModules` and dependency rules, writing meaningful module tests, testing events/databases/integrations, and building CI quality gates that prevent invalid dependencies or regressions.

**Desired outcome:** distinguish mocks from real beans, choose annotations compatible with your Spring version, write module tests with business assertions, and avoid over-mocking that blinds tests to integration bugs.

## 2. What Is a Collaborator? At Which Boundary Do You Replace It?

A collaborator is a component that the subject under test interacts with to fulfill a responsibility. In a modulith architecture, collaborators may be:

- **Module internals:** `OrderPolicy`, `OrderCalculator`, repositories belonging to `orders`.
- **Another module's API:** `InventoryLookup` from `inventory`, `PaymentGateway` from `billing`.
- **Infrastructure adapters:** HTTP clients, email senders, message publishers, clocks, or external SDKs.
- **Spring infrastructure components:** `DataSource`, transaction managers, `ApplicationEventPublisher`; in many cases these should remain real to verify application behavior.

Do not mock every dependency out of habit. For example, if `OrderPolicy` belongs to `orders` itself and contains the logic under test, mocking it skips the most critical part of the module. Conversely, an adapter calling a live payment service can make tests slow or flaky; replacing that collaborator is reasonable when you only want to verify order-placement logic.

### Common Substitution Levels

| Approach | Characteristics | Testing value | Limitations |
| --- | --- | --- | --- |
| Mockito mock | Simulated object created by Mockito; test specifies responses and verifies calls | Fine-grained control per scenario, verifies how the module uses an API | Does not execute real collaborator code |
| Fake / in-memory implementation | Simple implementation with consistent behavior | Exercises logic flows using a lightweight stateful/rule-based object | Does not guarantee production adapters, database, or network work |
| Spy | Wraps a real bean; can stub selected calls and observe interactions | Useful when you want to preserve most real behavior | Can trigger side effects and requires the real bean to be present |
| Real bean from dependent module | Runs the production implementation in the test context | Verifies wiring and cross-module integration | Requires infrastructure/data configuration and consumes more resources |

Understand the word “replace” accurately: in `STANDALONE`, **no production bean may exist at all** to replace. Spring Test's mock annotation can *create* a new mock to satisfy the constructor. In modes that load additional modules, a mock can *override* an existing production bean. Those two states differ and directly affect what the test proves.

## 3. Distinguishing `@MockBean` and `@MockitoBean` by Version

Two annotations commonly appear in Spring projects:

| Annotation | Package | Notes |
| --- | --- | --- |
| `@MockBean` | `org.springframework.boot.test.mock.mockito.MockBean` | Spring Boot's mechanism widely used in older projects. Marked deprecated starting in Spring Boot 3.4; check your project version before continuing to use it. |
| `@MockitoBean` | `org.springframework.test.context.bean.override.mockito.MockitoBean` | Spring Framework's bean override mechanism, introduced in Spring Framework 6.2; preferred on compatible newer Spring Boot stacks. |

Both integrate Mockito into **Spring's test `ApplicationContext`**. They differ from `Mockito.mock(InventoryLookup.class)` stored in a plain Java field: a plain Mockito mock does not automatically become a Spring bean and will not be injected into `CheckoutService` without corresponding bean registration configuration.

If a project uses Spring Boot prior to 3.4 / Spring Framework prior to 6.2, `@MockitoBean` may not exist in its dependencies. On newer stacks, use the current API matching your version's documentation. Avoid mixing `@MockBean` and `@MockitoBean` for the same dependency in one test, as they pass through different processing/override mechanisms.

Notably, `@MockitoBean` can **replace an existing bean or create a mock when no matching bean exists** under its default strategy. If you want the test to fail when there is no bean to replace, use `enforceOverride = true` on supported versions. Choose your strategy intentionally so a configuration error is never silently hidden.

## 4. End-to-End Example: `orders` Uses an API from `inventory`

Suppose the shop application has this layout:

```text
src/main/java/com/example/shop/
├── ShopApplication.java              // @SpringBootApplication
├── orders/
│   ├── CheckoutService.java           // @Service
│   └── OrderSubmitted.java            // domain event
├── inventory/
│   ├── InventoryLookup.java           // public API
│   └── DatabaseInventoryLookup.java   // @Service, real implementation
└── notifications/
    └── OrderNotificationListener.java

src/test/java/com/example/shop/orders/
└── CheckoutModuleTest.java            // @ApplicationModuleTest
```

With modules organized as direct sub-packages of the root application package, `orders`, `inventory`, and `notifications` are application modules. Code in `orders` references `inventory`'s API; a listener in `notifications` may consume order events without automatically appearing in `orders`'s `STANDALONE` context.

```mermaid
flowchart LR
    T[CheckoutModuleTest] --> O[orders]
    O -->|InventoryLookup API| I[inventory]
    O -.->|OrderSubmitted event| N[notifications]
    M[Mockito mock in test] -->|provides InventoryLookup bean| O
```

API definition published by `inventory`:

```java
// src/main/java/com/example/shop/inventory/InventoryLookup.java
package com.example.shop.inventory;

public interface InventoryLookup {
    boolean isAvailable(String sku, int quantity);
}
```

Event record belonging to `orders`:

```java
// src/main/java/com/example/shop/orders/OrderSubmitted.java
package com.example.shop.orders;

public record OrderSubmitted(
    String orderId,
    String sku,
    int quantity
) {}
```

Real service in the `orders` module using the inventory API and publishing an event:

```java
// src/main/java/com/example/shop/orders/CheckoutService.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryLookup;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final InventoryLookup inventory;
    private final ApplicationEventPublisher eventPublisher;

    public CheckoutService(
            InventoryLookup inventory,
            ApplicationEventPublisher eventPublisher) {
        this.inventory = inventory;
        this.eventPublisher = eventPublisher;
    }

    public String submit(String orderId, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (!inventory.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Out of stock: " + sku);
        }

        eventPublisher.publishEvent(
            new OrderSubmitted(orderId, sku, quantity));
        return "SUBMITTED:" + orderId;
    }
}
```

`CheckoutService` and `OrderSubmitted` belong to the target module; `InventoryLookup` is an interface at another module's boundary. Spring already provides `ApplicationEventPublisher` in the context, so the collaborator to replace here is primarily `InventoryLookup`. `DatabaseInventoryLookup` in `inventory` does not need to be loaded to test `orders`'s order-placement rules.

## 5. Practicing `@MockitoBean` in `@ApplicationModuleTest`

The following example targets a stack with Spring Framework 6.2+ and compatible Spring Modulith Test:

```java
// src/test/java/com/example/shop/orders/CheckoutModuleTest.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

@ApplicationModuleTest // STANDALONE
class CheckoutModuleTest {

    @Autowired
    CheckoutService checkout;

    @MockitoBean
    InventoryLookup inventory;

    @Test
    void acceptsOrderWhenProductIsAvailable() {
        given(inventory.isAvailable("SKU-1", 2))
            .willReturn(true);

        String result = checkout.submit("ORDER-1", "SKU-1", 2);

        assertThat(result).isEqualTo("SUBMITTED:ORDER-1");
        verify(inventory).isAvailable("SKU-1", 2);
    }

    @Test
    void rejectsOrderWhenStockIsInsufficient() {
        given(inventory.isAvailable("SKU-X", 3))
            .willReturn(false);

        assertThatThrownBy(() ->
            checkout.submit("ORDER-2", "SKU-X", 3))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("SKU-X");

        verify(inventory).isAvailable("SKU-X", 3);
    }

    @Test
    void validatesQuantityBeforeCallingInventory() {
        assertThatThrownBy(() ->
            checkout.submit("ORDER-3", "SKU-1", 0))
            .isInstanceOf(IllegalArgumentException.class);

        verify(inventory, never()).isAvailable("SKU-1", 0);
    }
}
```

### How It Works

1. The test lives in `com.example.shop.orders`, so Spring Modulith takes `orders` as the target module.
2. `@ApplicationModuleTest` defaults to `STANDALONE` bootstrap.
3. `@MockitoBean InventoryLookup inventory` supplies a mock bean of type `InventoryLookup` in the test context. Spring can inject that bean into the real `CheckoutService`.
4. `given(...).willReturn(...)` controls the collaborator's response per scenario.
5. `assertThat(...)` and `assertThatThrownBy(...)` verify **business outcomes**; `verify(...)` verifies calls across the API.

For beans absent in `STANDALONE`, a mock can be **created fresh**; there is no need to import the `DatabaseInventoryLookup` implementation. Because no real repository or client is invoked, this test verifies `CheckoutService` logic at the boundary, **not actual stock queries**.

Mockito mocks are typically reset by Spring Test between test methods by default under the mock override mechanism. Even so, configure `given(...)` directly in each test that needs it and avoid relying on execution order.

`verify(inventory, never()).isAvailable("SKU-1", 0)` asserts that one specific call did not occur. When you want to ensure *zero* interactions with `inventory`, use `verifyNoInteractions(inventory)`. Pick assertions matching the strictness of the requirement.

### Don't Only Assert That Mockito Was Called

A test containing only `verify(inventory).isAvailable(...)` can pass even if `CheckoutService` returns the wrong result. Prioritize business assertions (return values, exceptions, events, state) and add `verify(...)` when collaborator usage itself is part of the contract to protect.

## 6. Legacy Spring Boot `@MockBean` Variant

If the project does not yet have `@MockitoBean` but has Spring Boot Test supporting `@MockBean`, replace the annotation and import with:

```java
import com.example.shop.inventory.InventoryLookup;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class CheckoutWithLegacyMockTest {

    @MockBean
    InventoryLookup inventory;

    // @Autowired CheckoutService checkout;
    // @Test methods with given(...), assertThat(...), verify(...)
    // similar to the section above.
}
```

`@MockBean` is the compatible choice on older Boot projects; starting with Boot 3.4, it is marked deprecated in favor of Spring Framework's mechanism. **Do not just rename the annotation and assume every option behaves identically**: check the API, override behavior, and actual dependency versions before upgrading.

Also avoid using plain Mockito `@Mock` instead of `@MockBean`/`@MockitoBean` in a Spring integration test if you expect the mock to be injected automatically into Spring-managed beans. `@Mock` creates a mock for the test class via the Mockito extension or `openMocks`, without replacing beans inside Spring's `ApplicationContext`.

## 7. Replacing Collaborators with a Fake and `@TestConfiguration`

Mocks fit well when controlling individual invocations. For scenarios needing simple, consistent behavior, a fake can be easier to read.

Example of a configuration class **`static` nested** inside the test:

```java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class CheckoutWithFakeTest {

    @Autowired
    CheckoutService checkout;

    @Test
    void acceptsKnownSku() {
        assertThat(checkout.submit("ORDER-4", "SKU-1", 2))
            .isEqualTo("SUBMITTED:ORDER-4");
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class InventoryFakeConfiguration {

        @Bean
        InventoryLookup inventoryLookup() {
            return (sku, quantity) ->
                "SKU-1".equals(sku) && quantity <= 5;
        }
    }
}
```

In Spring Boot tests, a `static nested @TestConfiguration` is typically detected and added to the enclosing test class's context. If you place `InventoryFakeConfiguration` at top level in `src/test/java` for sharing, import it explicitly with `@Import(InventoryFakeConfiguration.class)` on each test that uses it.

A fake can maintain a set of SKUs, stock counts, or transaction state to simulate multi-step flows. When a fake holds mutable state, **reset it explicitly between tests** because Spring Test may cache `ApplicationContext` and reuse singleton beans. With stateless/immutable fakes like the example above, state leakage risk is much lower.

Note that if you declare both `@MockitoBean InventoryLookup` and `@Bean InventoryLookup` in the same context, the mock may override the fake or cause bean-selection ambiguity depending on names and override rules. Without a specific reason, **pick only one substitution mechanism per collaborator**.

## 8. When Should You Use Real Beans and Expand `BootstrapMode`?

`@ApplicationModuleTest` provides three module bootstrap modes:

| Mode | Application scope when testing `orders` | Impact on `InventoryLookup` |
| --- | --- | --- |
| `STANDALONE` (default) | Only the `orders` module | Real implementation from `inventory` is not auto-loaded; mock/fake required if a service needs it |
| `DIRECT_DEPENDENCIES` | `orders` and modules `orders` directly depends on | If `inventory` is a direct dependency, real beans from it can be loaded |
| `ALL_DEPENDENCIES` | `orders` and all direct/transitive module dependencies | Can load additional modules supporting real implementations deeper in the graph |

Example of a test checking that `orders` works with the real inventory adapter:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class CheckoutInventoryIntegrationTest {

    @Test
    void submitsOrderAgainstRealInventory() {
        // Prepare inventory data via a suitable fixture or repository.
        // Invoke the real CheckoutService, verify result and related changes.
    }
}
```

This is a **directional skeleton**, not a complete integration test without concrete setup/act/assert code. When `DatabaseInventoryLookup` relies on a JPA repository or `DataSource`, the context may require a test database, schema/migrations, transactions, and matching test data. `DIRECT_DEPENDENCIES` does not create a database by itself.

When you want to verify a real repository, do not mock that repository—otherwise the data-access path never runs. Conversely, if you need to test `orders` logic independently of the SQL adapter, keeping `STANDALONE` with a mocked `InventoryLookup` keeps failures focused on the target module.

### Relationship Between Collaborator Replacement and Dependency Rules

A mock may help a service boot, yet **it does not make an illegal code dependency valid**. For example, if `orders` calls `com.example.shop.inventory.internal` instead of the public API, mocking that class does not fix the architectural violation. Enforce and verify the module model separately.

## 9. Specifying Which Bean to Mock When Multiple Candidates Exist

Suppose the context has two beans of type `InventoryLookup`, each serving a different warehouse. Declaring a mock purely by type without specifying the target can become ambiguous.

On supported Spring Framework versions, `@MockitoBean` allows selecting a bean by name:

```java
import com.example.shop.inventory.InventoryLookup;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

class NamedInventoryMockExample {

    @MockitoBean(name = "primaryInventoryLookup")
    InventoryLookup primaryInventory;

    // Only use when application/test bean configuration matches.
}
```

The snippet above only demonstrates selecting a bean name; **an actual test still needs bootstrap annotations** like `@ApplicationModuleTest` and assertion logic. When an application has multiple beans of the same type, inspect the production injection contract first (names, qualifiers, `@Primary`), then target the mock accordingly.

Related concepts:

- **`@Qualifier`:** used when an injection point has multiple candidates, clarifying the constructor/test intent.
- **`@Primary`:** gives precedence to one bean during type-based selection; it does not delete other beans and does not fix duplicate bean-definition names.
- **`enforceOverride = true` (on `@MockitoBean`):** requires an existing target bean to replace rather than silently creating a mock when the target is absent. Depending on your goal, this is great for catching missing configuration, though **unsuitable** when `STANDALONE` intentionally omits the production collaborator.
- **`@MockitoSpyBean`:** Spring Test's spy mechanism, which usually requires an existing real bean to wrap. Not the default choice for out-of-module dependencies absent in `STANDALONE`.

Example illustrating the purpose of `enforceOverride`:

```java
import com.example.shop.inventory.InventoryLookup;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

// Only use in a test where the real InventoryLookup bean is already loaded.
class ReplaceExistingInventoryExample {

    @MockitoBean(enforceOverride = true)
    InventoryLookup inventory;
}
```

When the bootstrap configuration lacks a matching bean, enforcing override fails test startup, revealing that you assumed a real collaborator existed when the context did not have it.

## 10. Mocks, Fakes, and Spies: Avoid Testing the Wrong Subject

### 10.1. Mocks Replace Parts the Module Does Not Need to Verify

If the question is “How does `CheckoutService` handle out-of-stock products?”, mocking `InventoryLookup` is appropriate. You can stub `false` and assert the exception. The test proves **`orders`'s behavior given an inventory response**, not that the real inventory database returns that response.

### 10.2. Fakes Provide Consistent Behavior

If multiple test cases need a small in-memory inventory, a fake models the contract more realistically and cuts down repetitive `given(...)` setup. However, fakes can diverge from production code—for example, skipping concurrency locks, transactions, or SQL; test the real adapter at the appropriate level.

### 10.3. Spies Retain Partial Real Behavior

Spies typically execute real methods unless stubbed. That can hit databases, HTTP endpoints, or publish events. For methods with side effects, think carefully before using a spy; a full mock or an explicit integration test is usually easier to control.

### 10.4. Substituting Too Deeply Destroys Test Value

For example, if you mock both `CheckoutService` and `InventoryLookup` and just stub `checkout.submit(...)` to return `"SUBMITTED"`, you verify nothing about order logic. The subject under test must be **the real bean**, and assertions must reflect business requirements.

## 11. Event Testing: Which Collaborator to Replace, Which to Keep?

In our example, `CheckoutService` publishes `OrderSubmitted` when stock is valid. In a module test, you can:

1. Mock `InventoryLookup` to deliberately trigger the success branch.
2. Run the real `CheckoutService`.
3. Use Spring Modulith Test's `PublishedEvents` to observe domain events that were published.

An illustrative example using `PublishedEvents`:

```java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
class CheckoutEventsTest {

    @Autowired
    CheckoutService checkout;

    @MockitoBean
    InventoryLookup inventory;

    @Test
    void publishesOrderEvent(PublishedEvents events) {
        given(inventory.isAvailable("SKU-1", 2))
            .willReturn(true);

        checkout.submit("ORDER-5", "SKU-1", 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .anySatisfy(event -> {
                assertThat(event.orderId()).isEqualTo("ORDER-5");
                assertThat(event.sku()).isEqualTo("SKU-1");
                assertThat(event.quantity()).isEqualTo(2);
            });
    }
}
```

The example shows that mocking/faking an external dependency **does not mean** replacing `ApplicationEventPublisher` or the target module's event-publishing code. `PublishedEvents` utilities in Spring Modulith Test require compatible dependency versions; adjust assertions to match your project's API version if needed.

Distinguish **an event being published** from **a listener in another module handling it**. Under `STANDALONE`, the real listener in `notifications` is normally absent, so the test above proves `orders` publishes the event—not that an email notification is sent. To test cross-module event handling, select an integration context containing the real listener bean and configure transactions, event publication, retries, and matching test infrastructure.

## 12. Databases and Other Integrations: Limits of Mocking

| Goal | Collaborator to replace? | What still must be verified? |
| --- | --- | --- |
| Order decision logic when out of stock | Mock `InventoryLookup` | Result/exception and business branches |
| SQL stock query in `inventory` | Do not mock the repository or SQL adapter under test | Schema, JPA mappings, queries, transactions, and real data |
| Publishing `OrderSubmitted` from `orders` | Can mock inventory API; keep service and publisher real | Event payload and publication timing |
| Handling event to send email in `notifications` | Can fake SMTP/external email provider; keep listener real | Is the listener triggered and interacting per contract? |
| Real HTTP connection to a provider | Use a test server / HTTP stub as appropriate | Serialization, error mapping, timeouts, retries |
| Verifying multi-module wiring | Keep cross-module beans under test real | Bootstrap mode, database configuration, fixtures, and integration assertions |

Distinguish two very different kinds of mocking:

- **Mocking another module's interface:** decouples `orders` from `inventory`, ideal for `orders` module tests.
- **Mocking core classes of the module under test:** usually strips away the very logic you need to verify. Only use if the test has a narrower objective and you understand the trade-off.

Nor does `@MockitoBean` broadly replace Spring Boot infrastructure initialization. If the test still uses a real JPA repository belonging to the target module, the database and transaction infrastructure can still be initialized. When hitting DataSource, migration, or schema errors, do not blindly mock every class to dodge the failure; ask whether the test is supposed to be a data integration test.

## 13. Verifying Architectural Boundaries Alongside Module Tests

Spring Modulith provides the `ApplicationModules` model to check inter-module dependencies:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

For example, if `orders` should only use `inventory`'s public API, express that boundary through package structure and appropriate module rules. `ApplicationModules.verify()` validates architectural dependencies against the module model **without starting a full Spring Boot context** to execute business logic.

Meanwhile:

- `@ApplicationModuleTest` + mocks/fakes verifies the target module's real beans and behavior against boundary responses.
- Expanded module tests or integration tests verify wiring and behavior of real collaborators across required modules.
- `ApplicationModules.verify()` verifies dependency direction and access restrictions between modules.

Thus, a module test passing with mocks **does not by itself confirm valid architectural boundaries**; a passing architecture check **does not prove real databases or collaborators work**. The two checks complement each other.

A baseline CI quality gate should run architecture verification alongside module tests with business assertions, supplemented by integration tests for critical database, event, messaging, or HTTP flows.

## 14. Diagnosing Errors When Replacing Collaborators

| Symptom | Possible cause | Where to check |
| --- | --- | --- |
| `UnsatisfiedDependencyException` on `STANDALONE` bootstrap | No bean for an API from another module | Check mock/test configuration annotations, test package, and constructor |
| `@MockitoBean` not on classpath | Spring Test stack too old | Use compatible `@MockBean` or upgrade project dependencies |
| Mock is present, yet test calls real bean | Mocked wrong bean when multiple candidates exist, or bean does not use that collaborator | Check bean names, `@Qualifier`, configuration sources, and wiring |
| Two beans of the same type | Fake and real adapter both registered | Choose one bootstrap strategy or configure qualifier/primary intentionally |
| `enforceOverride = true` reports missing bean | Context lacks the target production bean | Clarify whether mode intentionally isolates or should load the real dependent module |
| Test passes, yet no event is observed | Business branch didn't publish event, or assertion scope is wrong | Verify stimulus, `PublishedEvents`, and whether listener module is in context |
| Passes locally, fails in CI | Different profile beans/fixtures, mismatched mock, cached context, or missing infra | Compare profiles, datasource, test data, resets, and logs |
| Mock returns default value causing assertion failure | Stubbed wrong arguments or hit another branch | Use `given(...)`/`verify(...)` and inspect actual inputs |

Investigate starting from the context root cause:

1. Identify the target module and active `BootstrapMode`.
2. Identify which module the collaborator belongs to and whether it is a public API.
3. Check whether it is supplied by a real bean, Mockito mock, fake, or imported test bean.
4. Read the root cause of bean creation or assertion failures before adding new annotations.
5. Add assertions verifying the target module's real behavior.
6. Re-run `ApplicationModules.verify()` and related integration tests if module dependencies changed.

## 15. Practice Exercises and Self-Check Questions

Suppose `orders` uses `InventoryLookup` from `inventory`; `CheckoutService` receives this interface via its constructor and publishes `OrderSubmitted` after a successful order.

1. Why can `@ApplicationModuleTest` in `STANDALONE` mode report a missing `InventoryLookup` even though `DatabaseInventoryLookup` exists in the project?
2. On Spring Framework 6.2+, which annotation should you declare to create a mock in the Spring test context? What about on older Spring Boot versions before that annotation existed?
3. Why is plain `@Mock InventoryLookup` different from `@MockitoBean InventoryLookup`?
4. When `InventoryLookup` returns `false`, what assertions does the test need to verify business rules? Is `verify(...)` alone enough?
5. If you want to test `DatabaseInventoryLookup`'s SQL, should you mock that adapter itself? What needs to be prepared?
6. If you want to guarantee that a production bean already exists before a mock replaces it, which option does `@MockitoBean` offer?
7. Does mocking `InventoryLookup` cause `notifications`'s `OrderNotificationListener` to be loaded in `STANDALONE`?
8. Which test suite catches `orders` accessing `inventory`'s internal package even if module tests using mocks all pass?

**Reference answers:** (1) `STANDALONE` selects only the target module and does not auto-load external business implementations; (2) `@MockitoBean`, whereas older projects can use `@MockBean`; (3) `@Mock` does not register itself into the Spring context; (4) business exception/state assertions are primary, `verify` only confirms interaction; (5) no, you need the real bean and database/schema/fixtures/transactions; (6) `enforceOverride = true` on supported versions; (7) no; (8) `ApplicationModules.of(ShopApplication.class).verify()` with declared module rules.

**Takeaway:** Replacing collaborators is how you **control test boundaries**. Use `@MockitoBean`/`@MockBean` or fakes when testing module logic in isolation; keep real beans when testing integration; and always run `ApplicationModules.verify()` to check architectural dependencies. A good module test makes clear *which objects are real, which are substituted, and what the assertions prove*.
