# Parameterized Tests for Multiple Modules or Data Sets in JUnit Jupiter and Spring Modulith

## 1. When Should a Test Be Parameterized?

In a **Spring Modulith** application, the same rule often needs verification across multiple data points: different SKUs, boundary/exceeding quantities, state variants, or input–expected output pairs. Writing a separate `@Test` method for every input makes test classes long and repeats setup; putting all inputs into a manual `for` loop makes it hard for CI reports to show **which case** failed.

JUnit Jupiter solves this with **`@ParameterizedTest`**: a single test method is **invoked multiple times**, receiving data from an argument source on each invocation. Every invocation appears separately in the test report and can carry a name containing key input values.

In a modular monolith, **"multiple modules"** also carries another meaning: you may want to repeat an architectural rule across `order`, `inventory`, and `notification`, or run similar integration tests with **different Spring contexts** per module. These two goals are **not the same**:

1. **Multiple data points, same module/context:** use `@ParameterizedTest` inside one `@ApplicationModuleTest` class.
2. **Multiple modules, same structural rule:** use `@ParameterizedTest` with the `ApplicationModules` model, typically **without a Spring context**.
3. **Multiple modules, each needing its own beans/context:** write **separate module test classes** or a test structure configured separately per module; do **not** try to vary `@ApplicationModuleTest(module = ...)` per argument.

This lesson belongs to the **JUnit integration** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module: building skills to verify architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, testing events/databases/integrations, and establishing a **CI quality gate** to guard against invalid dependencies and regressions.

### Learning Objectives

After this lesson, you will be able to:

- Use `@ValueSource`, `@CsvSource`, `@NullAndEmptySource`, `@EnumSource`, and `@MethodSource` appropriately.
- Write `@ParameterizedTest(name = ...)` with invocation names that make JUnit/CI reports easy to read.
- Combine data from argument sources with parameters resolved by JUnit/Spring Modulith, especially `PublishedEvents`.
- Repeat behavioral checks across multiple inputs **within one module**, while preserving bootstrap boundaries via `@ApplicationModuleTest`.
- Test different modules with **dedicated module tests**, and repeat structural checks across modules with `ApplicationModules`.
- Avoid mock, transaction, and event-state leaks across invocations; organize tests in CI by infrastructure fidelity.

## 2. Three Forms of Repetition That Must Not Be Conflated

Suppose the application has these module relationships:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    I --> C[catalog]
    N[notification] --> O
```

An arrow `A → B` means **A depends on B**. `order` uses the public API of `inventory`; `notification` can consume event types published by `order`.

| Goal | How to Organize | Needs Spring Context? | What Is Repeated |
| --- | --- | --- | --- |
| Test that quantities `-1`, `0`, and `4` are rejected | One `@ParameterizedTest` in the `order` test | Yes, when testing real `OrderService` | **Input values**, same `order` module |
| Test multiple accepted SKU/quantity pairs | `@CsvSource` or `@MethodSource` | Yes | **Business case table**, same context |
| Check `StockAvailability` with multiple SKUs | Test placed in the `inventory` package | Yes | Cases for the `inventory` module |
| Verify which logical module each type belongs to | `ApplicationModules.of(...).getModuleByType(...)` + `@MethodSource` | **No** | **Metadata of multiple modules** |
| Verify all modules follow dependency rules | `ApplicationModules.of(...).verify()` | **No** | Single verification of the **entire module graph** |
| Test two different modules with real implementations and distinct scopes | Two `@ApplicationModuleTest` classes in two packages | Yes, two separate test configurations | **Module-level bootstrapping**, not per-invocation data |

**Important technical constraint:** `@ApplicationModuleTest` is a **type-level** annotation; Spring TestContext determines and caches the test class's bootstrap configuration. Its `module`, `mode`, and `extraIncludes` values are annotation metadata, not runtime parameters that `@CsvSource` or `@MethodSource` can swap per invocation.

Thus, there is no valid syntax such as `@ApplicationModuleTest(module = moduleNameFromCsv)`. Passing `"order"`, `"inventory"` into a `@ParameterizedTest` method **only changes the argument**, not the Spring context from one module to another.

## 3. How JUnit Jupiter's `@ParameterizedTest` Works

Unlike `@Test`, which runs once, `@ParameterizedTest` executes multiple invocations driven by declared **argument sources**:

```java
package com.example.shop.testing;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class QuantityRulesTests {

    @ParameterizedTest(name = "[{index}] quantity={0} must be positive")
    @ValueSource(ints = {1, 2, 5})
    void acceptsPositiveQuantity(int quantity) {
        assertTrue(quantity > 0);
    }
}
```

JUnit creates **three invocations**. Each time, the argument source provides an `int`, the test runs the assertion, and reports the result individually. Display output may look like:

```text
acceptsPositiveQuantity(int)
├── [1] quantity=1 must be positive   PASSED
├── [2] quantity=2 must be positive   PASSED
└── [3] quantity=5 must be positive   PASSED
```

This is only an **illustrative report**, not fixed output across every IDE/CI runner.

### Required Dependency

JUnit Jupiter parameterized tests require the `junit-jupiter-params` artifact. In **Spring Boot 3.4/3.5** projects using `spring-boot-starter-test`, this artifact is typically already managed/included in the test dependency suite; you can declare it explicitly if using a custom build setup:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter-params</artifactId>
    <scope>test</scope>
</dependency>
```

Do not put both `@Test` and `@ParameterizedTest` on the same method. `@ParameterizedTest` itself represents a test template, with argument sources and invocations managed by Jupiter.

## 4. Choosing the Right Argument Source

| Source | Best Suited When | Example |
| --- | --- | --- |
| `@ValueSource` | Single column of supported primitives, `String`, or `Class` values | Quantities `-1`, `0`, `4` |
| `@CsvSource` | Multiple readable text columns with type conversion | SKU, quantity, expected |
| `@NullSource` / `@EmptySource` / `@NullAndEmptySource` | Testing `null` and empty strings/collections as applicable | Missing SKU |
| `@EnumSource` | All or a subset of enum constants | Status types or processing channels |
| `@MethodSource` | Complex cases, objects, records, enums, exception types | Diverse case tables and expectations |
| `@ArgumentsSource` | Reusable argument source via `ArgumentsProvider` | Contract test suites shared across classes |

### 4.1. `@CsvSource`: Acceptance and Rejection Cases

```java
@ParameterizedTest(name = "[{index}] sku={0}, quantity={1} -> available={2}")
@CsvSource({
    "SKU-READY, 1, true",
    "SKU-READY, 3, true",
    "SKU-READY, 4, false",
    "SKU-OUT,   1, false"
})
void inventoryAvailabilityMatchesContract(
        String sku, int quantity, boolean expected) {
    assertThat(stock.available(sku, quantity)).isEqualTo(expected);
}
```

This is an **illustrative method** that must be placed inside a test class having the `stock` bean and corresponding JUnit/AssertJ imports; Section 8 provides the complete class for the `inventory` module. JUnit converts `"3"` to `int` and `"false"` to `boolean` according to its conversion rules.

With `@CsvSource`, distinguish between **quoted empty strings** and **unquoted empty columns**: an unquoted empty value is typically interpreted as `null`, whereas an empty quoted string `''` is interpreted as `""`. For values containing commas, quotes, or newlines, use proper CSV quoting or switch to `@MethodSource` to avoid parsing errors.

### 4.2. `@NullAndEmptySource`: Input Boundaries

```java
@ParameterizedTest(name = "sku={0}: rejects invalid SKU")
@NullAndEmptySource
@ValueSource(strings = {" ", "\t"})
void rejectsBlankSku(String sku) {
    assertThatThrownBy(() -> checkout.place(sku, 1))
            .isInstanceOf(IllegalArgumentException.class);
}
```

This example assumes `checkout` is a use-case bean in the `order` module; `@NullAndEmptySource` contributes `null` and `""`, while `@ValueSource` contributes space/tab strings. Argument sources combine to test the same rule. With `String.isBlank()`, all four cases must be rejected.

### 4.3. `@EnumSource`: Checking a Set of States

Example of a pure Java rule: only **terminal** states are allowed to close an order.

```java
package com.example.shop.testing;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

class OrderStateRulesTests {

    enum OrderState {
        DRAFT, CONFIRMED, COMPLETED, CANCELLED
    }

    static boolean isTerminal(OrderState state) {
        return state == OrderState.COMPLETED
                || state == OrderState.CANCELLED;
    }

    @ParameterizedTest(name = "state={0} is a terminal state")
    @EnumSource(
        value = OrderState.class,
        names = {"COMPLETED", "CANCELLED"}
    )
    void terminalStatesAreRecognized(OrderState state) {
        assertThat(isTerminal(state)).isTrue();
    }
}
```

This example **requires no Spring context**; it demonstrates that parameterization is a JUnit feature independent of Spring Modulith. For all enum constants, you can write `@EnumSource(OrderState.class)` when every value obeys the same contract; do not test a subset and name it as though all states were checked.

### 4.4. `@MethodSource`: Strongly Typed Case Sets

When you need to pass `String`, `int`, `Class`, custom objects, or multiple expected values, create a factory method returning `Stream<Arguments>`:

```java
static Stream<Arguments> unavailableOrders() {
    return Stream.of(
        Arguments.of("SKU-OUT", 1),
        Arguments.of("SKU-NOT-FOUND", 2),
        Arguments.of("SKU-OLD", 3)
    );
}

@ParameterizedTest(name = "[{index}] {0}, quantity={1}: out of stock")
@MethodSource("unavailableOrders")
void rejectsUnavailableStock(String sku, int quantity) {
    // Add business assertions in the module test class in Section 7.
}
```

In a regular test class, the factory method is declared **`static`**, takes no arguments, and returns an appropriate stream/collection/iterable. JUnit can allow non-static factory methods when the test instance lifecycle is `PER_CLASS`; however, **using `static`** keeps examples less dependent on meta-annotations/lifecycle behavior of a specific `@ApplicationModuleTest` version.

Do not access `@Autowired` fields from a `static` factory method: the Spring context may not be ready when JUnit enumerates arguments. Data sources should be **pure fixtures**; use Spring beans inside the test method body after the context is prepared.

## 5. Parameter Ordering: Source Arguments First, `ParameterResolver` Last

In a test with Spring Modulith, in addition to data from `@CsvSource`/`@MethodSource`, JUnit may inject `TestInfo` and Modulith provides `PublishedEvents` or `Scenario` through extensions.

Per Jupiter rules:

1. **Indexed arguments** from argument sources are declared **first**, matching column order.
2. Any `ArgumentsAccessor` or custom argument aggregator comes **after indexed arguments**.
3. **Parameters supplied by extension `ParameterResolver`s** are placed **last**.

Correct example:

```java
@ParameterizedTest(name = "sku={0}, quantity={1}")
@CsvSource({"SKU-A, 1", "SKU-B, 2"})
void publishesEventForAvailableStock(
        String sku,
        int quantity,
        PublishedEvents events) {
    // sku, quantity: CsvSource; events: Modulith ParameterResolver.
}
```

Structurally invalid example:

```java
// Do not place PublishedEvents before indexed arguments.
@ParameterizedTest
@CsvSource({"SKU-A, 1"})
void invalidOrderOfParameters(
        PublishedEvents events, String sku, int quantity) {
    // May encounter argument/parameter resolution errors.
}
```

`@Autowired` Spring beans can also be test method parameters via `SpringExtension`, yet for multi-column `@ParameterizedTest` methods it is usually cleaner to inject beans via properly configured fields/constructors and reserve method parameters for **data + `PublishedEvents`**.

**Regarding versions:** The business examples below follow a compatible BOM stack of Java 17+, Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter 5. On Spring Boot 4.x/Spring Modulith 2.x, check the JUnit version and test APIs shipped in the starter; the distinction between argument sources and module bootstrapping remains the same.

## 6. Preparing the Three-Module Sample Application

### 6.1. Structure and Dependencies

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── inventory/
│   │   ├── StockAvailability.java
│   │   └── StockAvailabilityService.java
│   ├── order/
│   │   ├── OrderService.java
│   │   └── OrderPlaced.java
│   └── notification/
│       └── NotificationFacade.java
└── test/java/com/example/shop/
    ├── order/OrderParameterizedModuleTests.java
    ├── inventory/InventoryParameterizedModuleTests.java
    └── ModuleContractsTests.java
```

Maven dependencies excerpt (project already configured with compatible Spring Boot and Modulith BOMs):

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

In this stack, `spring-boot-starter-test` includes JUnit Jupiter/parameterized tests, AssertJ, Mockito, and Spring Test. `spring-modulith-starter-test` provides `@ApplicationModuleTest` and `PublishedEvents`/`Scenario`. These dependency blocks are not a complete `pom.xml`.

### 6.2. Root Application Class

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

### 6.3. API and Implementation of `inventory`

File `src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

File `src/main/java/com/example/shop/inventory/StockAvailabilityService.java`:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class StockAvailabilityService implements StockAvailability {
    @Override
    public boolean available(String sku, int quantity) {
        return "SKU-READY".equals(sku) && quantity <= 3;
    }
}
```

`StockAvailability` belongs to the root package of `inventory`, making it the **default public API** under standard module detection. The illustrative implementation uses fixed rules; the `inventory` module test will verify this implementation directly without a database.

### 6.4. Events and Business Logic of `order`

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final StockAvailability stock;
    private final ApplicationEventPublisher events;
    private final int maxQuantity;

    public OrderService(StockAvailability stock,
                        ApplicationEventPublisher events,
                        @Value("${orders.max-quantity:3}") int maxQuantity) {
        this.stock = stock;
        this.events = events;
        this.maxQuantity = maxQuantity;
    }

    public UUID place(String sku, int quantity) {
        if (sku == null || sku.isBlank()
                || quantity <= 0 || quantity > maxQuantity) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        UUID id = UUID.randomUUID();
        events.publishEvent(new OrderPlaced(id, sku, quantity));
        return id;
    }
}
```

This business logic has three data groups: **validation** blocks invalid input before calling inventory, **out of stock** triggers rejection without publishing an event, and **in stock** publishes `OrderPlaced` with the right payload.

### 6.5. Independent Bean in `notification`

File `src/main/java/com/example/shop/notification/NotificationFacade.java`:

```java
package com.example.shop.notification;

import org.springframework.stereotype.Service;

@Service
public class NotificationFacade {
    public String status() {
        return "ready";
    }
}
```

This bean only serves the **module ownership** verification example later; it is not a consumer of `OrderPlaced`. Having the bean present in source/classpath does **not** mean it is created in a `STANDALONE` test for `order`.

## 7. Complete Example: Multiple Data Sets in One `order` Module Test

File `src/test/java/com/example/shop/order/OrderParameterizedModuleTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.junit.jupiter.params.provider.Arguments.arguments;

import java.util.UUID;
import java.util.stream.Stream;

import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("module")
@DisplayName("Order — business data tables")
@ApplicationModuleTest
@TestPropertySource(properties = "orders.max-quantity=3")
class OrderParameterizedModuleTests {

    @Autowired OrderService orders;
    @MockitoBean StockAvailability stock;

    @ParameterizedTest(
        name = "[{index}] sku={0}, qty={1}: publishes OrderPlaced"
    )
    @CsvSource({
        "SKU-A, 1",
        "SKU-B, 2",
        "SKU-C, 3"
    })
    void publishesEventForEachAcceptedOrder(
            String sku, int quantity, PublishedEvents events) {

        given(stock.available(sku, quantity)).willReturn(true);

        UUID orderId = orders.place(sku, quantity);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(event ->
                        event.orderId().equals(orderId)
                        && event.sku().equals(sku)
                        && event.quantity() == quantity))
                .hasSize(1);
        then(stock).should().available(sku, quantity);
    }

    @ParameterizedTest(
        name = "[{index}] quantity={0}: blocked before checking inventory"
    )
    @ValueSource(ints = {-1, 0, 4})
    void rejectsInvalidQuantitiesBeforeAccessingInventory(
            int quantity, PublishedEvents events) {

        assertThatThrownBy(() -> orders.place("SKU-A", quantity))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("INVALID_ORDER");

        then(stock).shouldHaveNoInteractions();
        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }

    @ParameterizedTest(name = "[{index}] SKU={0}: rejected")
    @NullAndEmptySource
    @ValueSource(strings = {" ", "\t"})
    void rejectsBlankSkuWithoutPublishingEvent(
            String sku, PublishedEvents events) {

        assertThatThrownBy(() -> orders.place(sku, 1))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("INVALID_ORDER");

        then(stock).shouldHaveNoInteractions();
        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }

    static Stream<Arguments> unavailableOrders() {
        return Stream.of(
            arguments("SKU-OUT", 1),
            arguments("SKU-NOT-FOUND", 2),
            arguments("SKU-OLD", 3)
        );
    }

    @ParameterizedTest(
        name = "[{index}] sku={0}, qty={1}: out of stock"
    )
    @MethodSource("unavailableOrders")
    void rejectsUnavailableStockWithoutPublishingEvent(
            String sku, int quantity, PublishedEvents events) {

        given(stock.available(sku, quantity)).willReturn(false);

        assertThatThrownBy(() -> orders.place(sku, quantity))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("OUT_OF_STOCK");

        then(stock).should().available(sku, quantity);
        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

### Analyzing the Evidence Gathered

1. `@ApplicationModuleTest` infers the `order` module from the test class's package; default bootstrap mode is `STANDALONE`.
2. `@MockitoBean StockAvailability` provides a **mock at the boundary with `inventory`**. `OrderService` remains a **real** Spring bean of the `order` module.
3. `@CsvSource` creates three accepted invocations; each stubs the mock for that invocation's SKU/quantity and verifies the **corresponding `OrderPlaced` payload**.
4. `@ValueSource` tests three invalid quantity values. `shouldHaveNoInteractions()` proves validation blocks invalid requests before calling the external module.
5. `@NullAndEmptySource` combines with `@ValueSource` to test `null`, empty string, and whitespace-only strings.
6. `@MethodSource` provides out-of-stock cases sharing the same exception type and **no event published** outcome.
7. `PublishedEvents` is the **last** parameter in each parameterized method so JUnit processes source arguments first and the Modulith resolver afterward.

The total invocation count here is **3 + 3 + 4 + 3 = 13**; each invocation is reported individually. This does not mean Spring boots **13 `ApplicationContext`s**: when test configuration does not change, Spring TestContext reuses the same cached context across invocations.

**Limitation of this test:** Acceptance cases use simulated responses from `StockAvailability`. The test proves **`order` reacts properly to the inventory API**, not that real inventory logic is right for every SKU. That is the goal of the `inventory` module test in the next section.

### Why Not Put All Branches into One `@CsvSource`?

A huge table like `SKU,quantity,stockAvailable,expectedException,expectedEvent` forces the test body into `if/else` branches, unused stubs, and completely different assertions. This makes test names vague and failures difficult to diagnose.

**Parameterize cases sharing the same contract**: "valid input → publish matching event", "invalid input → validation", "out of stock → no publish". If each row verifies a different kind of outcome, splitting into separate parameterized methods or `@Nested` groups produces clearer reports.

## 8. Dedicated Test for `inventory`: Multiple Inputs, Different Context

File `src/test/java/com/example/shop/inventory/InventoryParameterizedModuleTests.java`:

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@Tag("module")
@DisplayName("Inventory — stock availability contract")
@ApplicationModuleTest
class InventoryParameterizedModuleTests {

    @Autowired StockAvailability stock;

    @ParameterizedTest(
        name = "[{index}] sku={0}, qty={1} -> {2}"
    )
    @CsvSource({
        "SKU-READY, 1, true",
        "SKU-READY, 3, true",
        "SKU-READY, 4, false",
        "SKU-OUT,   1, false"
    })
    void returnsExpectedAvailability(
            String sku, int quantity, boolean expected) {

        assertThat(stock.available(sku, quantity))
                .isEqualTo(expected);
    }
}
```

The test resides in the `inventory` package; `@ApplicationModuleTest` in `STANDALONE` loads `inventory` instead of `order`. `StockAvailabilityService` is a **real** bean, with no mocks. Four invocations verify two available SKU/quantity pairs and two unavailable cases.

Comparison:

| Test Class | Target Module | Primary Business Dependency | What Is Guaranteed |
| --- | --- | --- | --- |
| `OrderParameterizedModuleTests` | `order` | `StockAvailability` is mocked | `OrderService` rules and outbound event |
| `InventoryParameterizedModuleTests` | `inventory` | Real `StockAvailabilityService` | How `inventory`'s implementation determines availability |

**This is the proper way to parameterize behavior across multiple modules:** use **separate module test classes** for each module to bootstrap, and parameterize inputs sharing a contract within each class. When `order` needs the real `inventory` bean to verify collaboration, write another test in the `order` package using:

```java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderInventoryContractTests {
    // @Test / @ParameterizedTest using real OrderService
    // together with real StockAvailabilityService.
}
```

This is only an **annotation template**, not a standalone runnable test. `DIRECT_DEPENDENCIES` loads `order`'s direct dependencies; if `inventory` also depends on `catalog`, the scope may need adjustment or deeper dependencies faked. Do not widen to `ALL_DEPENDENCIES` just to avoid diagnosing missing beans.

## 9. Parameterized Architecture Tests Across **Multiple Modules**

If you need to repeat the same **structural question** across multiple modules, you do not need to start a separate context per module. Spring Modulith provides `ApplicationModules` to analyze the code model.

A concrete contract: **each public API type in the case table must belong to its declared logical application module**. The following class is a plain JUnit Jupiter test without `@SpringBootTest` or `@ApplicationModuleTest`.

File `src/test/java/com/example/shop/ModuleContractsTests.java`:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.params.provider.Arguments.arguments;

import java.util.stream.Stream;

import com.example.shop.inventory.StockAvailability;
import com.example.shop.notification.NotificationFacade;
import com.example.shop.order.OrderService;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
@DisplayName("Architecture — module ownership and dependencies")
class ModuleContractsTests {

    private static final ApplicationModules MODULES =
            ApplicationModules.of(ShopApplication.class);

    static Stream<Arguments> expectedModuleOwnership() {
        return Stream.of(
            arguments("order", OrderService.class),
            arguments("inventory", StockAvailability.class),
            arguments("notification", NotificationFacade.class)
        );
    }

    @ParameterizedTest(
        name = "[{index}] {1} belongs to module {0}"
    )
    @MethodSource("expectedModuleOwnership")
    void publicTypesBelongToExpectedModules(
            String expectedName, Class<?> publicType) {

        ApplicationModule actual = MODULES.getModuleByType(publicType)
                .orElseThrow();

        assertThat(actual.getIdentifier().toString())
                .isEqualTo(expectedName);
    }

    @Test
    void applicationModulesRespectStructuralRules() {
        MODULES.verify();
    }
}
```

### Two Kinds of Architectural Verification in the Same Class

- **Parameterized ownership test**: checks the mappings **declared in `expectedModuleOwnership()`**. It answers "which module owns this type?" and does not by itself prove all dependency rules.
- **`MODULES.verify()`**: verifies **Spring Modulith structural rules across the entire module graph**, including dependency cycles, access to non-public internals, and declared `allowedDependencies`. This is a more critical quality gate than simply checking package existence.

Note the use of `getIdentifier()` instead of `getName()`, since `getName()` has been deprecated since Spring Modulith 1.3. `getModuleByType(...)` returns `Optional<ApplicationModule>`, so `orElseThrow()` makes the test fail clearly if a type is not recognized inside any application module.

**Do not assume ownership verification implies valid dependencies.** A type can reside in the right module while still illegally importing a class from `inventory.internal`. Conversely, `MODULES.verify()` does not replace specific **module ownership** checks if the team wants to lock package layout during refactoring.

### Iterating by Module Name Instead of Type

You can use `@ValueSource(strings = {"order", "inventory", "notification"})` with `MODULES.getModuleByName(name)` to verify required modules exist. This is **metadata verification**, not module bootstrapping:

```java
@ParameterizedTest(name = "Logical module {0} must exist")
@ValueSource(strings = {"order", "inventory", "notification"})
void expectedModuleNamesArePresent(String name) {
    assertThat(MODULES.getModuleByName(name)).isPresent();
}
```

This snippet is an **additional method for `ModuleContractsTests`**, requiring the import `org.junit.jupiter.params.provider.ValueSource`. Logical names must be determined from the actual model, especially when the project configures module names that differ from package names.

## 10. Sharing Data Tables Across Test Classes Without Sharing Contexts

Two modules may need the **same set of input data**, such as boundary SKUs/quantities, yet should **not** share one Spring context booting both modules.

The recommended model is:

```mermaid
flowchart TD
    S[Factory method producing pure data] --> O[OrderParameterizedModuleTests]
    S --> I[InventoryParameterizedModuleTests]
    O --> OC[ApplicationContext: order STANDALONE + mock inventory]
    I --> IC[ApplicationContext: inventory STANDALONE]
    OC --> A[Order contract assertions]
    IC --> B[Inventory contract assertions]
```

Data sources **can be shared**, while **beans and module contexts stay separate**. For example, create a test utility class:

```java
package com.example.shop.testing;

import static org.junit.jupiter.params.provider.Arguments.arguments;

import java.util.stream.Stream;
import org.junit.jupiter.params.provider.Arguments;

public final class OrderCaseSources {

    private OrderCaseSources() {}

    public static Stream<Arguments> positiveQuantities() {
        return Stream.of(
            arguments("SKU-READY", 1),
            arguments("SKU-READY", 2),
            arguments("SKU-READY", 3)
        );
    }
}
```

A test class references the external factory method by its fully qualified name:

```java
@ParameterizedTest(name = "sku={0}, quantity={1}")
@MethodSource(
    "com.example.shop.testing.OrderCaseSources#positiveQuantities"
)
void acceptsSupportedInput(String sku, int quantity) {
    // Assertions specific to the module this test class belongs to.
}
```

The second snippet is an **illustrative skeleton**: to run it, place it inside a class with real use-case methods and assertions. External factory methods must satisfy JUnit's `@MethodSource` rules (typically `static` and `public` when accessed from another class). They must never hold an `ApplicationContext` or mutable mocks in a shared singleton.

If two modules have **different contract definitions** for the same input, do not force them onto one expected-output table just to save a few lines of code. Sharing **domain-valid inputs** does not imply identical expected results across modules.

### `@CsvFileSource` for Long Case Tables

When the row count is large and easier to maintain as data, JUnit offers `@CsvFileSource`:

```java
@ParameterizedTest(name = "case {index}: {0}, quantity={1}")
@CsvFileSource(
    resources = "/cases/order-quantities.csv",
    numLinesToSkip = 1
)
void acceptsRowsFromCsv(String sku, int quantity) {
    // Use real services and assertions of the target module.
}
```

This example **depends on a resource not yet created**: `src/test/resources/cases/order-quantities.csv` must exist with a matching header and rows, e.g., `sku,quantity` on the first line. Never put sensitive production data or tokens in CSV fixtures; values may be printed in test reports.

For sensitive architectural rules (such as the list of **mandatory modules**), fixtures should be treated as **versioned contracts** in the repository. Never silently generate expected module names directly from the model just read and conclude all modules are right: such a test only checks the model's output against itself and will miss unexpectedly deleted or renamed modules.

## 11. Per-Invocation Lifecycle, Mock Resets, and Context Cache

A subtle bug in parameterized tests is **one case leaving behind state that breaks another**. Separate three layers:

| Layer | Typical Lifecycle | Risk |
| --- | --- | --- |
| **JUnit invocation** | One argument tuple triggers one run with corresponding `@BeforeEach`/`@AfterEach` callbacks | Mutable fixtures or static variables couple invocations |
| **Test instance** | Depends on `@TestInstance(PER_METHOD/PER_CLASS)` and test framework meta-annotations | Fields mutated by the test can persist across runs under `PER_CLASS` |
| **Spring `ApplicationContext`** | Cached by Spring TestContext per test class configuration | Singleton beans, databases, executors, and infrastructure are **not recreated** per invocation |

With `@MockitoBean`, Spring Test manages mock resetting according to the annotation/test support policy, resetting after tests by default. That is why the test in Section 7 **stubs and verifies independently within each invocation**, without relying on stubs or call counts from earlier invocations.

### Why Is `@BeforeEach` Still Necessary?

If you use a fake bean with mutable state or fixtures outside Mockito, reset them explicitly before each case:

```java
@BeforeEach
void resetFixture() {
    fakeStock.clearReservations();
}

@ParameterizedTest
@CsvSource({"SKU-A, 1", "SKU-B, 2"})
void reservesOneItemPerCase(String sku, int quantity) {
    // Perform behavior and verify fake state.
}
```

This is an **illustrative template**, assuming the test has `fakeStock` with appropriate `clearReservations()` and reservation APIs. It is not part of Section 6's stateless `StockAvailabilityService` example. The reason for `@BeforeEach` is **fixture isolation**, not a request to recreate the Spring context.

### Should Parallel Execution Be Enabled?

JUnit Platform can run tests in parallel when configured. However, for parameterized module tests using a **cached Spring context**, singleton mocks, test DBs, listeners, and external resources, uncontrolled parallel execution lets invocations interleave, corrupting stubbing/verification or DB fixtures.

Prefer sequential execution when cases share state; if running in parallel, ensure **data/connections/mocks/contexts** are genuinely isolated with proper scheduling. Use `@ResourceLock` or split into separately configured test classes when locking shared resources, rather than adding `Thread.sleep(...)` to dodge race conditions.

### Avoid `@DirtiesContext` on Every Invocation

`@DirtiesContext` forces Spring to evict the context from cache, which can multiply bootstrap counts dramatically when a test has dozens or hundreds of cases. Use it only when a test truly renders the context unsafe for reuse; for DB/mock state, **rollback, reset, and cleanup** are usually far more accurate.

To inspect cache behavior:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
logging.level.org.springframework.modulith=DEBUG
```

TestContext cache logs show which contexts are created or reused; Spring Modulith logs identify which module is bootstrapping and which dependent modules are loaded.

## 12. Parameterized Tests with Transactions and Databases

For modules with JPA/JDBC repositories, each case may need isolated data. `@ApplicationModuleTest` can still load repositories, entities, datasources, and transaction managers; parameterizing a test does not turn an integration test into a unit test.

A **configuration skeleton** for a module test with a repository:

```java
@ApplicationModuleTest
class OrderPersistenceCases {

    @Autowired OrderRepository repository;

    @ParameterizedTest(name = "[{index}] sku={0}, qty={1}")
    @CsvSource({"SKU-A, 1", "SKU-B, 2"})
    @Transactional
    void persistsOrderForEachInput(String sku, int quantity) {
        // Create entity with a unique orderId.
        // Call real repository, flush/re-read, and assert data.
        // Test transaction rolls back by default after each invocation.
    }
}
```

**This is not yet a standalone compilable test**, because Section 6's main example does not define `OrderRepository`, entities, or a datasource; imports must also be added. Real database testing with a schema and transaction manager is required if the method name claims persistence.

In Spring TestContext, `@Transactional` on a parameterized test method normally creates a **test-managed transaction per invocation** and **rolls back by default**. However:

- This applies only when the context has an appropriate `PlatformTransactionManager`.
- JUnit's `@BeforeEach`/`@AfterEach` typically run inside the test-managed transaction, whereas `@BeforeAll`/`@AfterAll` do not participate in each case's transaction.
- If a listener runs `AFTER_COMMIT`, rolling back at the end of the test can prevent the listener from **firing** as it would in production.
- If the test uses `Scenario`, a real HTTP server, or async listeners, separate transactions/threads may occur; data committed there **will not automatically roll back** with the test invocation's transaction.

### Data Strategies for Many Invocations

| Test Type | Prerequisites | Cleanup |
| --- | --- | --- |
| Synchronous repository inside test-managed transaction | H2/Testcontainers, schema, unique ID per case | Per-invocation rollback where appropriate |
| Real committed transaction | Explicitly controlled transaction boundaries | Delete records by ID or isolated database |
| Async listener updating DB | Wait for completion state; check listener error logs | Clean up after the listener truly finishes |
| Many cases running in parallel against DB | Per-case keys/tenants/schemas or non-conflicting data | No shared mutable fixtures |

For `@CsvFileSource` with hundreds of cases, avoid running heavy migrations or spinning up a fresh Testcontainer per invocation unless intentional. Separate **infrastructure startup cost** from **per-invocation data** so the suite stays both reliable and fast.

## 13. Using `Scenario` with Parameterized Data for Event Flows

When a domain event from `order` is processed by a listener in `notification`, checking only `PublishedEvents` for the source event **does not prove the consumer completed**. Spring Modulith provides `Scenario` to trigger stimuli and wait for resulting events or state.

A **structural example** for a project that already has a real listener and resulting event:

```java
@ParameterizedTest(name = "[{index}] sku={0}, quantity={1}")
@CsvSource({"SKU-A, 1", "SKU-B, 2"})
void notificationFlowCompletesForEachOrder(
        String sku, int quantity, Scenario scenario) {

    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPlaced(orderId, sku, quantity))
            .andWaitAtMost(Duration.ofSeconds(5))
            .forEventOfType(NotificationSent.class)
            .matching(event -> event.orderId().equals(orderId))
            .toArriveAndVerify(event ->
                    assertThat(event.orderId()).isEqualTo(orderId));
}
```

This block **cannot run standalone with the sample application yet**: it needs `NotificationSent`, a real listener in `notification`, `Scenario`/`Duration`/`UUID` imports, a transaction manager, and a context containing the consumer module. A corresponding test class can use `@ApplicationModuleTest(extraIncludes = "notification")` in the `order` package, with a mock/fake `StockAvailability` if `OrderService` requires injection; however, **publishing** the event directly does not test `OrderService.place(...)` logic.

With JUnit, the two `@CsvSource` arguments `sku` and `quantity` always come **before** the extension-supplied `Scenario` parameter. Each invocation needs a unique `orderId` to avoid picking up events from other test cases. Timeouts and cleanup must match the real listener, database, and infrastructure.

**Distinguish two kinds of evidence:**

- `PublishedEvents` confirms **an event was published** in the test under run.
- `Scenario` can confirm **a resulting event or state change after a stimulus**, provided the required listener is loaded and transactions/infrastructure are working.

When the goal is testing messaging over real Kafka/RabbitMQ, `Scenario` inside a Spring context **does not replace** integration tests for the broker, serialization, retries, and idempotency. Add appropriate infrastructure tests instead of calling an in-memory Spring event test "end-to-end".

## 14. Common Errors and How to Diagnose Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| JUnit does not run `@ParameterizedTest` | Missing `junit-jupiter-params`, Jupiter engine, or build config | Check Spring Boot test starter, dependencies, and JUnit Platform |
| `ParameterResolutionException` | Wrong parameter order: `PublishedEvents` before source arguments | Put indexed arguments first, extension-resolved arguments last |
| `@MethodSource` cannot find factory | Wrong name, non-static factory under incompatible lifecycle, or not visible | Use `static Stream<Arguments>` with exact name; check external factory visibility |
| CSV values parsed incorrectly | Misused commas/quotes/empty cells | Check `@CsvSource` syntax or switch to `@MethodSource` |
| One invocation passes, next fails | Mock/fake/database retains state across cases | Stub per case, use unique IDs, roll back/clean up per invocation |
| `order` test needs an `inventory` bean but it is missing | `STANDALONE` does not load external implementations | Supply `@MockitoBean`/fake or use `DIRECT_DEPENDENCIES` |
| Parameter `"inventory"` does not switch test module | `@ApplicationModuleTest` is **class-level** bootstrap metadata, not per-input | Separate module test classes; use `ApplicationModules` for multi-module metadata tests |
| Context starts unexpectedly many times | `@DirtiesContext`, differing profiles, properties, or mocks | Inspect cache logs and avoid unnecessary config variations |
| Event assertion matches another event | Missing correlation ID filter or shared data | Attach unique ID per invocation and strict predicates |
| `Scenario` times out | Listener not loaded, transaction uncommitted, or async failure | Verify `extraIncludes`/mode, transaction manager, and listener logs |
| Data remains after test case | Secondary/async transaction committed | Perform deliberate cleanup; do not rely on global JUnit rollback |
| CI shows ambiguous test names | `@ParameterizedTest(name = ...)` lacks distinguishing data | Include index/SKU/quantity or case labels, avoiding secrets |
| Architecture gate stays green when a module changes outside expected table | Test only checks listed cases or lacks sufficient constraints | Check `getModuleByType` against fixed expectations and always run `verify()` |

When investigating, ask in order: **Did JUnit create the invocations → did the source supply the right values → did parameter resolvers work → which module is the Spring context → are mocks/fixtures clean → do assertions match the contract?**

## 15. Designing CI Quality Gates and Reading Reports

A pipeline can be separated into verification layers:

1. **Unit + parameterized tests:** fast pure-data rules, no Spring needed.
2. **Module parameterized tests:** test each module with `@ApplicationModuleTest(STANDALONE)`, mocking/faking external APIs as appropriate.
3. **Cross-module tests:** only flows needing real implementations use `DIRECT_DEPENDENCIES`/`ALL_DEPENDENCIES` or `extraIncludes`.
4. **DB/event integration:** repositories, transactions, listeners, and real/containerized brokers matching the proof level.
5. **Architecture gate:** `ApplicationModules.verify()` as a mandatory standalone JUnit test, independent of whether a few business invocations pass.
6. **Full-application regression:** a `@SpringBootTest` suite verifying whole-application startup and integration.

Illustrative test report example:

```text
Order — business data tables
├── sku=SKU-A, qty=1: publishes OrderPlaced       PASSED
├── sku=SKU-B, qty=2: publishes OrderPlaced       PASSED
├── sku=SKU-C, qty=3: publishes OrderPlaced       PASSED
├── quantity=-1: blocked before checking inventory PASSED
├── quantity=0: blocked before checking inventory  PASSED
└── quantity=4: blocked before checking inventory  FAILED

Inventory — stock availability contract
├── sku=SKU-READY, qty=1 -> true                  PASSED
├── sku=SKU-READY, qty=3 -> true                  PASSED
├── sku=SKU-READY, qty=4 -> false                 PASSED
└── sku=SKU-OUT, qty=1 -> false                   PASSED

Architecture — module ownership and dependencies
├── OrderService belongs to module order          PASSED
├── StockAvailability belongs to module inventory PASSED
└── applicationModulesRespectStructuralRules      PASSED
```

This is a **simulated report** illustrating how to read failures, not actual code execution output. The `FAILED` mark pinpoints the exact boundary input that regressed without guessing which test method failed.

`@Tag("module")` and `@Tag("architecture")` help CI select groups, but be careful: if Gradle/Maven only runs the `module` tag in a job, `architecture` tests may not run. Architecture must have a **mandatory stage or task**, regardless of any selective module test filtering used to shorten feedback time.

Typical Maven/Gradle applications run JUnit via `./mvnw test` or `./gradlew test` depending on the project. With multiple datasources or Testcontainers, the CI runner must provide the required infrastructure; annotation names alone cannot provision a database or broker.

## 16. Exercises and Pre-Commit Checklist

### Exercises

1. Use `@ValueSource(ints = {-1, 0, 4})` to prove `OrderService` rejects input before calling `StockAvailability`. Then add `3` and explain why the test cases no longer share the same contract.
2. Write a `@CsvSource` verifying sufficient stock with `SKU-A`/`SKU-B`/`SKU-C`; include both SKU and quantity in each invocation name, and verify the `OrderPlaced` payload and correlation ID.
3. Combine `@NullAndEmptySource` with `@ValueSource(strings = {" ", "\t"})`; confirm no `OrderPlaced` is published for any input.
4. Use `@MethodSource` returning `Stream<Arguments>` with three out-of-stock cases; deliberately declare `PublishedEvents` before `sku` to observe `ParameterResolutionException`.
5. Convert an `order` test from `STANDALONE` + `@MockitoBean` to `DIRECT_DEPENDENCIES` using the real `inventory` implementation. Compare the kinds of bugs each test detects.
6. Write an `@ApplicationModuleTest` class in the `inventory` package, parameterizing SKU/quantity. Why should you not use `@CsvSource` inside an `order` test to claim `inventory` was bootstrapped?
7. Build an `expectedModuleOwnership()` table with `OrderService`, `StockAvailability`, and `NotificationFacade`. Deliberately move one type to another package to see the architecture test catch the ownership change.
8. Add `allowedDependencies` to the `order` module, introduce a dependency into `inventory.internal`, and run `ApplicationModules.verify()`. Explain why a module test with mocks can still overlook structural issues if the architecture gate is not run.
9. Create a JPA repository for `order`, using a parameterized test and `@Transactional`. Inspect data after each invocation and distinguish synchronous rollback from committed side effects of an `AFTER_COMMIT` listener.
10. Add a listener in `notification`, create `NotificationSent`, and parameterize `Scenario` with a distinct `orderId` per run. Observe what happens when the listener is not bootstrapped or the timeout is too short.
11. Enable DEBUG for `org.springframework.test.context.cache`, run dozens of invocations, and measure how many Spring contexts are created; explain why invocation count does not necessarily equal context count.
12. Run CI with only the `module` tag, then ensure the `@Tag("architecture")` test still runs in a dedicated gate.

### Checklist

| Question | Passing Criterion |
| --- | --- |
| Do all cases in one method share **one contract**? | No conflicting assertion branches just to pack data together |
| Does the invocation name pinpoint the failing case? | Includes index/SKU/quantity or a clear case label |
| Are indexed arguments placed before extension arguments? | `PublishedEvents`/`Scenario` follow source arguments |
| Does `@MethodSource` avoid early Spring bean dependencies? | Pure factory method, typically `static` |
| Is the test using the **right module context**? | `@ApplicationModuleTest` matches the class package/annotations |
| Is parameter `"order"` mistaken for switching bootstrapped modules? | Separate test classes or `ApplicationModules` metadata used instead |
| Are mocks/fixtures isolated across invocations? | Stubbed per run, reset per policy, order-independent |
| Are DB/async/transactions involved? | Cleanup/rollback matches actual transactions |
| Are events filtered by correlation ID? | No false matches from other invocations |
| Do multi-module tests include an architecture gate? | Mandatory `ApplicationModules.verify()` runs |

**Key takeaway:** `@ParameterizedTest` varies **the data for each run**, whereas `@ApplicationModuleTest` determines **the Spring context per class/module**. To test business logic across multiple modules, write **separate module tests** for each scope and parameterize data within each scope. To repeat **structural rule checks** across multiple modules, use `ApplicationModules` with `@MethodSource` or `@ValueSource` while keeping `verify()` as a CI quality gate. When you understand all three layers — *argument source → test context → module architecture* — your test suite stays readable while catching both business regressions and invalid dependencies.

### References

- [JUnit Jupiter User Guide — Parameterized Classes and Tests](https://docs.junit.org/5.14.4/writing-tests/parameterized-classes-and-tests.html)
- [JUnit Jupiter User Guide — Display Names](https://docs.junit.org/5.14.4/writing-tests/display-names.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Javadoc — `ApplicationModuleTest` and `BootstrapMode`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith 1.4 Javadoc — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith 1.4 Javadoc — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework Reference — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework Reference — `@MockitoBean` and `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
