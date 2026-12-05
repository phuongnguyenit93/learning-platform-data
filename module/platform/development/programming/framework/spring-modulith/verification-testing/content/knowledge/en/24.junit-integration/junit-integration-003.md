# Test Names That Describe Behavior or Architectural Rules

## 1. Test Names Are Part of the Testing Contract

In a **Spring Modulith** application, application modules such as `order`, `inventory`, `payment`, and `notification` are deployed together in one process while maintaining distinct dependency boundaries. Each module needs verification across two dimensions: **business behavior** and **architectural rules**. When CI reports `test1() failed`, readers must open the source code to understand what went wrong; when CI reports `publishesOrderSubmitted_whenStockIsAvailable() failed`, the nature of the failure is already much clearer.

A good test name expresses **an observable requirement**: the initial condition, the action, and the expected outcome. It does not merely copy the production method name. For example, `testPlaceOrder()` does not say what the system must do; `rejectsOrderWithoutEvent_whenStockIsUnavailable()` states both the rejection condition and the consequence that must not occur.

This lesson belongs to the **JUnit integration** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module. The goal of the module is to verify boundaries using `ApplicationModules` and dependency rules, practice `@ApplicationModuleTest`, test events/databases/integrations, and build a **CI quality gate** to prevent invalid dependencies and regressions.

After learning this, you will be able to:

- Turn business requirements and architectural rules into **verifiable test names**.
- Distinguish names for **behavior tests**, **module integration tests**, **event-flow tests**, and **architecture tests**.
- Use JUnit Jupiter's `@DisplayName`, `@DisplayNameGeneration`, `@Nested`, `@ParameterizedTest(name = ...)`, and `@Tag` in their proper roles.
- Write `@ApplicationModuleTest` classes with names matching assertions, `PublishedEvents`, and mocks at module boundaries.
- Choose accurate names for `ApplicationModules.verify()` tests and design useful CI failure messages.

## 2. Two Contract Groups: Behavior and Architecture

**Behavior contracts** describe an input stimulus and observable business outcome: return value, exception, persisted record, published domain event, or listener processing result.

**Architectural contracts** describe structural constraints: no dependency cycles between modules, accessing only published APIs of other modules, and depending only on allowed modules if the project declares such rules.

| Question | Expressive Test Name | Required Assertion |
| --- | --- | --- |
| Does sufficient stock publish an event? | `publishesOrderSubmitted_whenStockIsAvailable` | `OrderSubmitted` event with matching order ID |
| Does out-of-stock avoid publishing an event? | `rejectsWithoutEvent_whenInventoryReportsOutOfStock` | Exception **and** no event published |
| How is invalid quantity handled? | `rejectsInvalidQuantity_beforeCallingInventory` | Validation error, no inventory call |
| Does `order` use the real `inventory` bean? | `placesOrder_usingRealInventoryModule` | Integration without mocks |
| Has the listener finished handling the event? | `createsReceipt_afterOrderSubmittedIsHandled` | Wait for receipt/state or resulting event |
| Is the overall module structure valid? | `applicationModulesRespectSpringModulithRules` | `ApplicationModules.verify()` completes without errors |

**Names must match the evidence.** Do not name a test `persistsOrderInDatabase` if it only mocks the repository and verifies a `save(...)` call. Do not name a test `notificationProcessesEvent` if you only use `PublishedEvents` to prove the event was published. A test name must not overclaim beyond the scope of its assertions.

```mermaid
flowchart LR
    R[Requirement or architectural rule] --> N[Test name expressing expectation]
    N --> S[Stimulus: data and action]
    S --> O[Observable outcome]
    O --> A[Assertion]
    A --> C[CI failure message]
    C -. If mismatched, fix name or assertion .-> N
```

## 3. Maintainable Naming Conventions

There is no single mandatory convention. A team should standardize on searchable Java naming syntax, moderate length, and descriptive display names when helpful for reports.

### Pattern A: Outcome First, Condition Second

```text
<expectedBehavior>_when<Condition>
<expectedBehavior>_given<Context>
```

Examples (illustrative signatures only, not complete tests):

```java
void publishesOrderSubmitted_whenStockIsAvailable() {}
void rejectsOrder_whenQuantityExceedsLimit() {}
void doesNotCreateReceipt_whenOrderWasCancelled() {}
```

### Pattern B: Given–When–Then

```text
given<Context>_when<Action>_then<ObservableOutcome>
```

```java
void givenUnavailableStock_whenOrderIsPlaced_thenRejectsWithoutEvent() {}
void givenValidOrder_whenSubmitted_thenPublishesOrderSubmitted() {}
```

This pattern is convenient when there are multiple conditions, though it can easily grow too long. When a name turns into a paragraph, move the context into `@Nested` or `@DisplayName` and keep the method name focused on the outcome.

### Pattern C: Architectural Rule as a Statement

```java
void applicationModulesRespectSpringModulithRules() {}
void orderUsesOnlyPublishedInventoryAPIs() {}
void dependencyGraphContainsNoCycles() {}
```

**Be careful:** These are three different statements. If the actual assertion simply calls `ApplicationModules.verify()`, a name describing **full Modulith structural verification** is more honest than a name claiming a single isolated rule that the test does not check separately.

### Names to Avoid

| Vague Name | Problem | More Meaningful Name |
| --- | --- | --- |
| `test1` / `test2` | No contract stated | `rejectsBlankSku_beforeCheckingStock` |
| `testService` | Only names the object type | `publishesOrderSubmitted_whenAccepted` |
| `shouldWork` | Does not state the outcome | `throwsOutOfStock_whenInventoryRejectsQuantity` |
| `verifyEvent` | Unclear which event | `publishesOrderSubmittedWithMatchingId_whenAccepted` |
| `integrationTest` | Unclear what is being integrated | `placesOrder_usingRealInventoryModule` |
| `sendsEmailSuccessfully` in a mock-sender test | Name overclaims | `requestsNotification_whenOrderCompletes` |
| `allArchitectureRulesAreFine` | Too generic; may exceed assertions | `applicationModulesRespectSpringModulithRules` |

## 4. JUnit Jupiter APIs for Displaying Names

Java method names serve source search and stack traces. `@DisplayName` helps present a full sentence in the IDE and JUnit reports:

```java
package com.example.shop.order;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

@DisplayName("Order — order acceptance rules")
class OrderNamingExamples {

    @Test
    @DisplayName("When stock is available, the system publishes OrderSubmitted with the order ID")
    void publishesOrderSubmitted_whenStockIsAvailable() {
        // Naming example; the practice sections provide real assertions.
    }
}
```

Java method names should prioritize searchable ASCII; display names can be written as complete sentences. **Do not use `@DisplayName` to hide a meaningless method name**: stack traces and method-level test runners still rely on meaningful Java names.

### `@DisplayNameGeneration`

```java
package com.example.shop.order;

import org.junit.jupiter.api.DisplayNameGeneration;
import org.junit.jupiter.api.DisplayNameGenerator;
import org.junit.jupiter.api.Test;

@DisplayNameGeneration(DisplayNameGenerator.ReplaceUnderscores.class)
class OrderNamingByConventionTests {

    @Test
    void rejects_blank_sku_before_checking_stock() {
        // Underscores become spaces in the display name.
    }
}
```

`ReplaceUnderscores` only replaces underscores with spaces; it does not turn `test_1` into a useful name. JUnit Jupiter also provides `Standard`, `Simple`, and `IndicativeSentences`. Name precedence order:

1. `@DisplayName` on the class/method, if present.
2. Generator specified by `@DisplayNameGeneration`.
3. Project default generator, if configured.
4. JUnit's standard display formatting.

An example default generator configuration in `src/test/resources/junit-platform.properties`:

```properties
junit.jupiter.displayname.generator.default=org.junit.jupiter.api.DisplayNameGenerator$ReplaceUnderscores
```

`@Tag("module")` or `@Tag("architecture")` are **not test names**: they are metadata used to filter execution groups in CI. The name must still state the asserted behavior or rule.

## 5. Sample Project `order → inventory`

The example uses Java 17+, **Spring Boot 3.4/3.5**, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter 5, with compatible BOMs. It does not need a database or broker to demonstrate accurate test names and testing boundaries. On older Spring Boot versions, `@MockBean` may be required instead of `@MockitoBean`.

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── inventory/
│   │   ├── StockLookup.java
│   │   └── InMemoryStockLookup.java
│   └── order/
│       ├── CheckoutService.java
│       └── OrderSubmitted.java
└── test/java/com/example/shop/
    ├── order/
    │   ├── CheckoutBehaviorModuleTests.java
    │   └── CheckoutWithInventoryModuleTests.java
    └── ModuleArchitectureTests.java
```

Typical Maven dependencies in a project with managed versions:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

File `src/main/java/com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Public API of `inventory` — `StockLookup.java`:

```java
package com.example.shop.inventory;

public interface StockLookup {
    boolean isAvailable(String sku, int quantity);
}
```

Real implementation — `InMemoryStockLookup.java`:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InMemoryStockLookup implements StockLookup {

    @Override
    public boolean isAvailable(String sku, int quantity) {
        return "SKU-READY".equals(sku) && quantity <= 3;
    }
}
```

The interface lives in the root package of `inventory`, meaning it is the module's **default public API** under standard organization. `order` does not use classes located in `inventory.internal`.

File `src/main/java/com/example/shop/order/OrderSubmitted.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderSubmitted(UUID orderId, String sku, int quantity) {}
```

File `src/main/java/com/example/shop/order/CheckoutService.java`:

```java
package com.example.shop.order;

import java.util.UUID;

import com.example.shop.inventory.StockLookup;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final StockLookup inventory;
    private final ApplicationEventPublisher events;
    private final int maxQuantity;

    public CheckoutService(StockLookup inventory,
                           ApplicationEventPublisher events,
                           @Value("${orders.max-quantity:5}") int maxQuantity) {
        this.inventory = inventory;
        this.events = events;
        this.maxQuantity = maxQuantity;
    }

    public UUID place(String sku, int quantity) {
        if (sku == null || sku.isBlank()
                || quantity <= 0 || quantity > maxQuantity) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        if (!inventory.isAvailable(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        UUID id = UUID.randomUUID();
        events.publishEvent(new OrderSubmitted(id, sku, quantity));
        return id;
    }
}
```

The sample business logic has three branches: invalid input is rejected before querying stock; valid input with unavailable stock is rejected; valid input with available stock publishes `OrderSubmitted`.

## 6. Behavior Tests with Matching Names and Assertions

File `src/test/java/com/example/shop/order/CheckoutBehaviorModuleTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import java.util.UUID;

import com.example.shop.inventory.StockLookup;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("module")
@DisplayName("Order — order acceptance and event publication")
@ApplicationModuleTest
@TestPropertySource(properties = "orders.max-quantity=3")
class CheckoutBehaviorModuleTests {

    @Autowired CheckoutService checkout;
    @MockitoBean StockLookup inventory;

    @Test
    @DisplayName("Stock available → publishes OrderSubmitted with matching order ID")
    void publishesOrderSubmitted_whenStockIsAvailable(PublishedEvents events) {
        given(inventory.isAvailable("SKU-01", 2)).willReturn(true);

        UUID orderId = checkout.place("SKU-01", 2);

        assertThat(events.ofType(OrderSubmitted.class)
                .matching(OrderSubmitted::orderId, orderId))
                .hasSize(1);
        then(inventory).should().isAvailable("SKU-01", 2);
    }

    @Test
    @DisplayName("Out of stock → rejects without publishing OrderSubmitted")
    void rejectsWithoutEvent_whenInventoryReportsOutOfStock(
            PublishedEvents events) {
        given(inventory.isAvailable("SKU-OUT", 1)).willReturn(false);

        assertThatThrownBy(() -> checkout.place("SKU-OUT", 1))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("OUT_OF_STOCK");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
        then(inventory).should().isAvailable("SKU-OUT", 1);
    }
}
```

These two tests run with the **real `CheckoutService` bean** while `StockLookup` is mocked at the `order → inventory` boundary. `@ApplicationModuleTest` uses `STANDALONE` to bootstrap only the `order` module; `PublishedEvents` captures outbound events. The tests do **not** verify that `inventory` actually reserves stock or that a consumer in another module handled the event.

The name `rejectsWithoutEvent_whenInventoryReportsOutOfStock` accompanies **two assertions** — throwing an exception and publishing no event — because together they express a single order-rejection contract. The name `inventoryReservesStockSuccessfully` would be a false claim in this test class because the dependency is mocked.

## 7. `@ParameterizedTest(name = ...)`: Naming Each Data Case

When multiple inputs must obey **the same rule**, JUnit Jupiter supports `@ParameterizedTest`. Do not just use a generic name like `invalidInputTest`; state the *kind of limit* in the method name, and let the invocation name indicate *which value* failed.

You can add the following method to `CheckoutBehaviorModuleTests` from Section 6:

```java
@ParameterizedTest(
    name = "[{index}] quantity={0}: rejects before calling inventory"
)
@ValueSource(ints = {-1, 0, 4})
void rejectsQuantityOutsideAllowedRange_beforeCheckingInventory(
        int quantity) {
    assertThatThrownBy(() -> checkout.place("SKU-01", quantity))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessage("INVALID_ORDER");

    then(inventory).shouldHaveNoInteractions();
}
```

Add two imports:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
```

In the test context using `orders.max-quantity=3`, the values `-1`, `0`, and `4` are all invalid. Each invocation is displayed with its `quantity` in reports. All three cases assert both the exception and **no calls to the inventory API**, so the name and assertions match.

**Distinguishing group name and invocation name:**

- The method name describes the general rule: "Rejects quantity outside allowed range before calling inventory."
- `@ParameterizedTest(name = ...)` identifies the specific run: `quantity=0` or `quantity=4`.
- When a test also has `@DisplayName`, that can act as the method's label; the `name` setting continues to determine the label of each invocation. Do not rely on a specific IDE's report format to infer that JUnit renamed the Java method.

Do not put random data, tokens, emails, or secrets into `@ParameterizedTest(name = ...)`, because display names can appear in CI logs and artifacts.

### When Do You Need `@CsvSource` or `@MethodSource`?

If a rule depends on **multiple parameters**, `@CsvSource` is convenient for listing examples such as SKU, quantity, and expected result. For complex data, `@MethodSource` lets you supply `Arguments.of(...)` with suitable labels. Still, cases in the same method must share **one consistent assertion contract**. If each row requires completely different behavior, split them into separately named tests so failures are easier to understand.

## 8. `@Nested` Helps Separate Context from Method Names

Overly long names such as `givenExistingOrderAndAvailableStockAndPaymentApproved_whenCheckoutRuns_then...` are usually a sign to separate context. `@Nested` groups tests by state while keeping method names focused on specific outcomes.

Add a nested class inside `CheckoutBehaviorModuleTests`:

```java
@Nested
@DisplayName("When SKU is invalid")
class InvalidSku {

    @Test
    @DisplayName("Rejects before checking inventory")
    void rejectsBlankSku_beforeCallingInventory() {
        assertThatThrownBy(() -> checkout.place(" ", 1))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("INVALID_ORDER");

        then(inventory).shouldHaveNoInteractions();
    }
}
```

You need to import `org.junit.jupiter.api.Nested`. This is a **non-static inner class** that shares the outer test class's fields and static imports. In supported versions of Spring TestContext, the outer class's test configuration is typically inherited under nested test configuration rules; if the project alters inheritance via `@NestedTestConfiguration`, check that configuration accordingly.

In a hierarchical report, readers see:

```text
Order — order acceptance and event publication
└── When SKU is invalid
    └── Rejects before checking inventory
```

Three levels already supply sufficient context, so there is no need to repeat every detail in the method name. Prefer `@Nested` when there genuinely are multiple context groups; for a single simple case, a direct method name is usually clearer.

## 9. Naming Integration Tests That Use Real Module Dependencies

The name of a module test using mocks must **not** claim that out-of-module beans work for real. When the goal changes to verifying `inventory`'s implementation, the test configuration must change as well:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@Tag("module-integration")
@DisplayName("Order and Inventory — direct integration")
@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class CheckoutWithInventoryModuleTests {

    @Autowired CheckoutService checkout;

    @Test
    @DisplayName("Uses real inventory implementation to accept an available SKU")
    void placesOrder_usingRealInventoryModule() {
        UUID id = checkout.place("SKU-READY", 2);
        assertThat(id).isNotNull();
    }
}
```

This test uses the real `InMemoryStockLookup` implementation because `order → inventory` is a direct dependency. It does **not** use `@MockitoBean`, so the name `usingRealInventoryModule` is faithful to the evidence. In the minimal example, the inventory implementation is in-memory rather than database-backed; therefore, the test must **not** be named `reservesRealDatabaseInventory`.

If `inventory` in turn depends on a `catalog` module, `DIRECT_DEPENDENCIES` may not be enough to instantiate `inventory` beans. You can mock deeper dependencies or choose `ALL_DEPENDENCIES` for a cross-module integration scenario. The test name should reflect the **fidelity of the infrastructure used**, not just the annotation present.

## 10. Architectural Names: Accurately Describing the Rule the Framework Checks

In Spring Modulith, passing module tests are not enough to prove **all dependencies are valid**. A class in `order` could still import `inventory.internal.SomeImplementation`, crossing the public API boundary. A dedicated architecture test should have a name expressing **structural invariants**.

Spring Modulith provides `ApplicationModules` to analyze the model and verify structure:

```java
package com.example.shop;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
@DisplayName("Spring Modulith Architecture — modules respect boundaries")
class ModuleArchitectureTests {

    @Test
    @DisplayName("Modules comply with Modulith structural rules")
    void applicationModulesRespectSpringModulithRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This is a **plain JUnit test requiring no Spring `ApplicationContext`**; `ApplicationModules.of(...).verify()` analyzes the module model and throws an exception upon detecting violations of the rules Spring Modulith enforces, such as module cycles or illegal access to non-public parts.

The name `applicationModulesRespectSpringModulithRules` is deliberate: a single `verify()` call checks **multiple structural rules**. A name like `orderDoesNotCallPaymentGatewayDirectly` would be overly specific without a dedicated assertion. If you need to enforce custom rules such as "controllers must not call repositories", write a separate structural/ArchUnit test instead of assuming `ApplicationModules.verify()` covers every team convention.

### Making Dependency Constraints Explicit in the Model

Spring Modulith supports declaring `allowedDependencies` to restrict which modules a module is allowed to depend on. An optional example in `src/main/java/com/example/shop/order/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

When a project chooses to enforce this rule, `order` is allowed to reference `inventory` according to public API rules, but cannot arbitrarily add dependencies on other modules. Then `verify()` has an **explicitly declared** constraint to verify. In a model without `allowedDependencies`, do not name a test as though the project automatically forbids every dependency other than `inventory`.

### When to Split into Multiple Architecture Tests?

If independent invariants have separate verification mechanisms, split them:

| Desired Rule | Name When Backed by an Actual Assertion |
| --- | --- |
| All default and declared Modulith rules | `applicationModulesRespectSpringModulithRules` |
| No dependency cycles (separate check) | `applicationModuleGraphContainsNoCycles` |
| No access to `inventory.internal` (separate check) | `orderUsesOnlyPublishedInventoryAPIs` |
| Web adapters do not access repositories directly (custom ArchUnit rule) | `webAdaptersDoNotDependOnPersistenceAdapters` |

Do not create empty `@Test` methods just for nice names. **Every name must be backed by a real assertion**; otherwise, CI may report false greens.

## 11. Names for Event-Flow and Database Tests Must Be Exact

In Spring Modulith, `PublishedEvents` and `Scenario` provide **two different kinds of evidence**:

| What the Test Verifies | Appropriate Name | What to Assert |
| --- | --- | --- |
| `order` publishes an event | `publishesOrderSubmitted_whenCheckoutSucceeds` | Source event with right payload/ID |
| `notification` listener processes an event | `marksNotificationSent_afterOrderSubmittedIsHandled` | Resulting state or event from the consumer |
| Repository persists an order successfully | `persistsOrderEntity_whenTransactionCommits` | Data exists after an actual commit |
| Transaction is rolled back | `doesNotPersistOrder_whenTransactionRollsBack` | DB state observed after rollback |
| Message externalization | `externalizesOrderSubmitted_toBrokerWhenConfigured` | Actual message published to test broker |

For the first case, `PublishedEvents` from Section 6 suffices. For asynchronous listeners or `@TransactionalEventListener`, checking only "the event was published" **does not prove the consumer ran**.

### Structural Example of `Scenario`

The snippet below illustrates **naming and waiting criteria**; it **cannot run standalone yet** without `notificationWorkflow`, `NotificationSent`, a listener, and a transaction manager:

```java
@Test
@DisplayName("When OrderSubmitted is handled, notification produces a result for that order")
void publishesNotificationSent_afterOrderSubmittedIsHandled(
        Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderSubmitted(orderId, "SKU-01", 1))
            .andWaitAtMost(Duration.ofSeconds(5))
            .forEventOfType(NotificationSent.class)
            .matching(event -> event.orderId().equals(orderId))
            .toArriveAndVerify(event ->
                    assertThat(event.orderId()).isEqualTo(orderId));
}
```

In a real test file, you need to import `Scenario`, `Duration`, `UUID`, `Test`, and the domain types. Note:

1. `Scenario.publish(...)` triggers the stimulus; the real listener of the receiving module must be loaded.
2. `forEventOfType(...).matching(...)` waits for the **resulting event with the matching correlation ID**, not an arbitrary event in the suite.
3. When a listener in `notification` inversely depends on `order`, `ALL_DEPENDENCIES` of an `order` test does **not** automatically load `notification`; use `extraIncludes` or a dedicated test in the consumer module.
4. The timeout is a test condition, not a guarantee that the event can never arrive afterward. `Scenario` requires appropriate transaction infrastructure for the stimulus.

**Regarding databases:** If a test only asserts that `repository.save(...)` was called on a mock, its name should say "requests save" rather than "persisted to DB". To use a name like `persistsOrderEntity_whenTransactionCommits`, you need a real repository, datasource/schema, an actually committed transaction, and observation of data after commit. `@Transactional` on a test method rolls back by default, so you must clearly distinguish state **inside the test transaction** from state **after commit**.

## 12. JUnit Reports, CI, and Group Naming Conventions

A CI pipeline may run many types of tests and produce reports. When a failure occurs, PR reviewers need to know the **contract name**, **module involved**, and **scope of evidence** before opening the code.

| Element | Suggestion | Function |
| --- | --- | --- |
| Class name | `CheckoutBehaviorModuleTests` | Groups tests by module and purpose |
| Method name | `rejectsWithoutEvent_whenInventoryReportsOutOfStock` | Clear behavioral contract |
| `@DisplayName` | "Out of stock → rejects, no OrderSubmitted published" | Readable in IDE/test reports |
| `@ParameterizedTest(name = ...)` | "quantity=4: rejects before calling inventory" | Distinguishes each invocation |
| `@Tag("module")` | Module integration test group | Used as a test task filter |
| `@Tag("architecture")` | Architecture group | Creates an independent quality gate |

Illustrative example of meaningful log output (not fixed JUnit formatting):

```text
FAILED: Order — order acceptance and event publication
        Out of stock → rejects without publishing OrderSubmitted
        Expected: no OrderSubmitted event
        Actual:   one OrderSubmitted event

FAILED: Spring Modulith Architecture — modules respect boundaries
        Modules comply with Modulith structural rules
        Cause: invalid inter-module dependency
```

Actual messages depend on the engine, runner, and assertion framework. You can use AssertJ's `as("...")` to attach extra business context to an assertion, while avoiding repeating the entire method name.

### Grouping Tests in Gradle/JUnit Platform

```kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("module")
    }
}
```

This configuration snippet **only runs tests tagged `module` in that task**. If CI applies this filter to every job, architecture tests might inadvertently be skipped. Configure a separate task/stage or tag setup so the **architecture gate is always executed**, alongside other important integration tests per policy.

Choose stable method/class names: many tools search or filter tests by technical name, while `@DisplayName` serves presentation. When refactoring, rename tests alongside their assertions; do not change to a prettier name while keeping an assertion that tests something else.

## 13. Checklist for Spotting "Pretty but Wrong" Test Names

Before committing, compare the name against setup–act–assert:

| Sign | Why It Is Problematic | How to Fix |
| --- | --- | --- |
| Name says "succeeds" but only asserts `isNotNull()` | Does not prove the actual business outcome | Add content assertions and appropriate state/event checks |
| Name says "saved to DB" but uses a mock repository | No real persistence happens | Rename to "invokes repository", or use a real test DB |
| Name says "consumer processes" but only uses `PublishedEvents` | Only proves the source event was published | Add `Scenario` or assertions on listener output |
| Name says "independent module" but uses full `@SpringBootTest` | Does not verify module isolation | Use `@ApplicationModuleTest(STANDALONE)` |
| Name says "all dependencies forbidden" without declaring rules | Assertion has no basis for that constraint | Declare `allowedDependencies` or an appropriate custom rule |
| One test has 8 unrelated branches | Name cannot express all contracts | Split tests by outcome |
| Name includes private helper details | Implementation refactors make the name obsolete | Name by observable behavior |
| Name contains secrets, emails, or production data | Sensitive data leaks into CI logs/artifacts | Use harmless fixtures and stable labels |

### Process for Improving Legacy Tests

1. Read the assertions first; do not start from the old name.
2. Identify the scope: unit, module, cross-module, architecture, or full application.
3. Write one sentence of the form **"When ..., the system must ..."** or **"Module ... must not ..."**.
4. Convert that sentence into a searchable method name; use `@DisplayName` for report clarity.
5. If assertions do not yet prove the name, **add assertions or lower the claim in the name**.
6. Test a deliberate failure: is the failure message sufficient to investigate?

## 14. Self-Practice Exercises

1. Rename `testOrder1`, `testOrder2`, and `testService` to names clearly stating behavior and conditions; explain which assertions back each name.
2. Run `CheckoutBehaviorModuleTests`. Try intentionally publishing an event with the wrong `orderId` and see whether the test name helps diagnose the bug.
3. Add `@ParameterizedTest(name = ...)` for quantities `-1`, `0`, `4`. Compare how a single regular test versus three labeled invocations appear in reports.
4. Use `@Nested` to group "Invalid SKU" and "Out of stock"; choose method names that avoid repeating context.
5. Switch a test using `@MockitoBean StockLookup` to `DIRECT_DEPENDENCIES` with the real implementation. Rename the test to reflect **integration fidelity**.
6. Create `package-info.java` with `allowedDependencies = "inventory"` for `order`, intentionally introduce a dependency on another module, and run `ApplicationModules.verify()`.
7. Add a listener in `notification`, emit a resulting `NotificationSent` event, and use `Scenario` to wait for the matching correlation ID. Choose two distinct test names for the event **being published** and the event **being handled**.
8. Write a repository/JPA test with a test database: compare the name "calls save" with "data exists after commit" and the assertion depth each name requires.
9. Use `@Tag("module")` and `@Tag("architecture")` in CI; test a tag filter that runs only module tests, then fix the setup so the architecture gate is not skipped.
10. During code review, require every test to answer: "What does the name claim? Did setup create that condition? Which part do the assertions prove?"

## 15. Pre-Merge Checklist

| Question | Passing Criterion |
| --- | --- |
| Does the name state behavior or a rule, not just an API name? | Readers understand the contract without opening code |
| Are the condition and outcome observable? | Setup–act–assert matches the name |
| Is `@DisplayName` consistent with the method name? | They do not describe two different outcomes |
| Do parameterized test invocations distinguish input cases? | CI/logs point out the failing case |
| Is publishing an event confused with handling an event? | Name aligns with `PublishedEvents` vs. `Scenario` |
| Is a mock confused with real integration? | Name reflects the actual beans/infrastructure used |
| Does the architecture test have a real assertion? | `ApplicationModules.verify()` or suitable custom rule |
| Are tags used for grouping without skipping quality gates? | Architecture and regression suites still run |
| When the test fails, are the name and message enough for triage? | Identifies the module, contract, and relevant data |

**Key takeaway:** A good test name is a concise description of a **contract protected by assertions**. In Spring Modulith, clearly state behavior at module boundaries and distinguish tests for source events, event flows, real persistence, and architectural rules. `@DisplayName`/`@Nested`/`@ParameterizedTest` improve report readability; `@ApplicationModuleTest` scopes business execution; `ApplicationModules.verify()` maintains the architectural quality gate in CI. When names and evidence match, a failing test becomes actionable information rather than just a red mark in the pipeline.

### References

- [JUnit Jupiter User Guide — Display Names](https://docs.junit.org/5.14.4/writing-tests/display-names.html)
- [JUnit Jupiter User Guide — Parameterized Tests](https://docs.junit.org/5.14.4/writing-tests/parameterized-tests.html)
- [JUnit Jupiter User Guide — Nested Tests](https://docs.junit.org/5.14.4/writing-tests/nested-tests.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API — `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
