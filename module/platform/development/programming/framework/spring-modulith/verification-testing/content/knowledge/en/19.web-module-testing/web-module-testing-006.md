# Mocking Cross-Module Dependencies in Web Tests

## Learning Objectives

After this lesson, you will be able to:

1. Explain why `@ApplicationModuleTest` in `STANDALONE` mode can lack a bean from another module even though production code compiles cleanly.
2. Distinguish **an API published by another module** from **internal implementations** and select the right type to mock at the boundary.
3. Use `@MockitoBean` to create a mock bean in the Spring test context, unlike `Mockito.mock(...)` or plain `@Mock`.
4. Test HTTP with `@ApplicationModuleTest` + `@AutoConfigureMockMvc` so the target module's controller and application service run **for real**, while cross-module dependencies are mocked.
5. Verify the happy path, insufficient stock, input data errors, mock invocations, and isolation across test cases.
6. Choose between `STANDALONE` + mocks, `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`, and integration tests with external modules.
7. Diagnose mocking the wrong type, missing beans, duplicate beans, security, repository/event side effects, and `@MockitoBean(enforceOverride = true)`.
8. Protect boundaries with `ApplicationModules.verify()` alongside CI quality gates, without using mocks to hide invalid architectural dependencies.

This lesson belongs to the **Web module testing** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The overarching goal is building skills to verify Spring Modulith architectural boundaries using `ApplicationModules` and dependency rules; practicing `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent regressions. Specifically, this lesson focuses on **how to mock a collaborator from another module while testing the target module's web adapter**.

> **Illustrative versions:** Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4, Java 17+, JUnit 5, Spring MVC, and Mockito. `@MockitoBean` is a Spring Framework 6.2 annotation; projects using Spring Boot 4 or older versions should check imports, starters, and dependency management for their actual version.

## 1. The Problem: Valid Code Yet Missing Beans in Module Tests

Suppose a store application has `orders` and `inventory` modules:

```text
com.acme.shop/
├── ShopApplication.java
├── inventory/
│   ├── StockAvailability.java        <- published API
│   └── internal/
│       └── DatabaseStockService.java <- real implementation
└── orders/
    ├── OrderPlacement.java           <- orders API
    ├── OrderReceipt.java
    ├── internal/
    │   ├── DefaultOrderPlacement.java
    │   └── InsufficientStockException.java
    └── web/
        ├── OrderController.java
        └── OrderExceptionHandler.java
```

An order placement request flows along:

```mermaid
flowchart LR
    H["HTTP client"] --> W["orders.web<br/>OrderController"]
    W --> O["orders.internal<br/>DefaultOrderPlacement"]
    O -->|"StockAvailability"| I["inventory<br/>public API"]
    I -.-> D["inventory.internal<br/>implementation"]
```

In production, Spring creates a bean for `DefaultOrderPlacement` and a bean implementing `StockAvailability`, wiring them via constructor injection.

However, when testing the `orders` module alone:

```java
@ApplicationModuleTest
class OrdersWebTests {
}
```

`@ApplicationModuleTest` defaults to **`BootstrapMode.STANDALONE`**. Spring Modulith only includes the `orders` module and required infrastructure in the test context, without automatically bootstrapping implementations inside the `inventory` module. Consequently:

- The `DefaultOrderPlacement` bean in `orders` **is present**.
- The Java type `inventory.StockAvailability` is still **on the classpath** and the code compiles.
- The implementation bean in `inventory.internal` **is absent from the module test context**.
- `DefaultOrderPlacement`'s constructor requires `StockAvailability`, so the context may report **`UnsatisfiedDependencyException`** or `NoSuchBeanDefinitionException`.

This is **not necessarily a design flaw**. On the contrary, it demonstrates the test is genuinely scoping down to the module. When the goal is only testing `orders`'s HTTP adapter and logic, we should **mock the exact API port on the other side of the boundary**.

## 2. Separating Module Boundaries from Test Boundaries

Keep two perspectives distinct:

| Perspective | Question | Tool |
| --- | --- | --- |
| Architectural boundary | Is `orders` **allowed** to reference `inventory.StockAvailability`? | `ApplicationModules.verify()` |
| Bootstrap boundary | Does an isolated `orders` test **instantiate real beans** from `inventory`? | `@ApplicationModuleTest(mode = ...)` |
| Mock boundary | **How** is the `StockAvailability` bean supplied in the test? | `@MockitoBean`, `@TestConfiguration`, or real module bootstrap |
| HTTP contract | Does the controller translate requests/responses properly? | `MockMvc` |
| Runtime integration | Does the real implementation work with databases/transactions? | Module integration tests, Testcontainers, event tests |

`StockAvailability` is a `public` type placed in the `inventory` base package, so under default closed-module rules, it is **`inventory`'s published API**. The `orders` module is permitted to use it unless `allowedDependencies` or other rules restrict it.

**Mocks do not alter the static dependency graph.** Even though the test bean is a Mockito mock, the Java dependency `orders.internal.DefaultOrderPlacement → inventory.StockAvailability` still exists. `verify()` still checks that boundary.

### Which Type Should Be Mocked?

| Type | Mock in `orders` Web Module Tests? | Why |
| --- | --- | --- |
| `inventory.StockAvailability` | **Yes** | Public cross-module API, ideal as a test double |
| `inventory.internal.DatabaseStockService` | **No** | Couples to internal implementation and breaks boundaries |
| `orders.internal.DefaultOrderPlacement` | Usually **no** in module tests | This is the real logic of the module under test |
| `orders.OrderPlacement` | Can mock in a **`@WebMvcTest` slice**, not the goal of this module test | Slice tests only test the controller; module tests should test the application service too |
| `ApplicationEventPublisher` | Not by default | Spring infrastructure inside the module can be event-tested with specialized tools |

Guiding principle: **keep beans inside the target module as real as possible; mock outbound ports crossing outside the module when controlling scope**.

## 3. Creating the Sample Application

Spring Boot class in the root package:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Required dependencies for the Spring MVC sample, with a compatible Spring Boot/Spring Modulith BOM or dependency management configured:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

The example focuses on **Servlet MVC + MockMvc**; do not copy imports verbatim for WebFlux. If using Java 21, newer JDKs, or Boot 4, align project configuration with the corresponding framework generation's BOM.

### `inventory` Module API

```java
// src/main/java/com/acme/shop/inventory/StockAvailability.java
package com.acme.shop.inventory;

public interface StockAvailability {
    boolean hasEnough(String sku, int quantity);
}
```

Demo implementation in `inventory.internal`:

```java
// src/main/java/com/acme/shop/inventory/internal/DemoStockService.java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
class DemoStockService implements StockAvailability {

    @Override
    public boolean hasEnough(String sku, int quantity) {
        return "BK-42".equals(sku) && quantity <= 5;
    }
}
```

This implementation only helps illustrate the difference between **running all application modules** and **testing only `orders`**. In a `STANDALONE` module test, `DemoStockService` is **not the target bean to mock**: we only need to mock the `StockAvailability` interface.

## 4. Contract and Real Service of the `orders` Module

```java
// src/main/java/com/acme/shop/orders/OrderPlacement.java
package com.acme.shop.orders;

public interface OrderPlacement {
    OrderReceipt place(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/shop/orders/OrderReceipt.java
package com.acme.shop.orders;

public record OrderReceipt(
        String id, String sku, int quantity, String state) {
}
```

Business exception:

```java
// src/main/java/com/acme/shop/orders/internal/InsufficientStockException.java
package com.acme.shop.orders.internal;

public class InsufficientStockException extends RuntimeException {

    public InsufficientStockException(String sku) {
        super("Insufficient stock for requested product");
    }
}
```

Use-case implementation, **using only the external module API**:

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderPlacement.java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.OrderPlacement;
import com.acme.shop.orders.OrderReceipt;
import java.util.Locale;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderPlacement implements OrderPlacement {

    private final StockAvailability stock;

    DefaultOrderPlacement(StockAvailability stock) {
        this.stock = stock;
    }

    @Override
    public OrderReceipt place(String sku, int quantity) {
        if (!stock.hasEnough(sku, quantity)) {
            throw new InsufficientStockException(sku);
        }

        String id = "order-"
                + sku.toLowerCase(Locale.ROOT)
                + "-" + quantity;

        return new OrderReceipt(id, sku, quantity, "PLACED");
    }
}
```

The ID is built from SKU and quantity so tests have predictable results; **do not use this algorithm for production ID generation**. The example has no database, payment, or event publisher yet; real side effects must be added and tested separately at the integration level.

### Why Not Mock `DefaultOrderPlacement`?

If you also mock `OrderPlacement`, the test only checks that the controller forwards requests to the interface. That fits an **MVC slice test**, but fails to test how `DefaultOrderPlacement` handles `StockAvailability` outcomes.

In this lesson we want to preserve:

```text
MockMvc
  -> OrderController (real)
     -> DefaultOrderPlacement (real inside orders)
        -> StockAvailability (mock at boundary with inventory)
```

This lets tests catch both web adapter serialization/routing bugs **and** business branching bugs in the `orders` use case.

## 5. Web Adapter and Error Mapping

```java
// src/main/java/com/acme/shop/orders/web/OrderController.java
package com.acme.shop.orders.web;

import com.acme.shop.orders.OrderPlacement;
import com.acme.shop.orders.OrderReceipt;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderPlacement orders;

    public OrderController(OrderPlacement orders) {
        this.orders = orders;
    }

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<OrderReceipt> create(
            @Valid @RequestBody CreateOrderRequest request) {

        OrderReceipt receipt = orders.place(
                request.sku(), request.quantity());

        return ResponseEntity
                .created(URI.create("/orders/" + receipt.id()))
                .body(receipt);
    }

    public record CreateOrderRequest(
            @NotBlank String sku,
            @NotNull @Min(1) Integer quantity) {
    }
}
```

The controller knows nothing about `inventory`'s implementation. It depends only on `OrderPlacement` in the `orders` base package, while the service depends on `inventory.StockAvailability`.

Map `InsufficientStockException` to `409 Conflict`:

```java
// src/main/java/com/acme/shop/orders/web/OrderExceptionHandler.java
package com.acme.shop.orders.web;

import com.acme.shop.orders.internal.InsufficientStockException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderExceptionHandler {

    @ExceptionHandler(InsufficientStockException.class)
    public ProblemDetail outOfStock(
            InsufficientStockException exception) {

        ProblemDetail detail =
                ProblemDetail.forStatus(HttpStatus.CONFLICT);
        detail.setTitle("Insufficient stock");
        detail.setDetail("Requested quantity is unavailable");
        detail.setProperty("code", "OUT_OF_STOCK");
        return detail;
    }
}
```

In setups with Jackson supporting `ProblemDetail`, `code` is serialized as an extension property on the error JSON. Do not return stack traces or sensitive details in responses.

**Demo scope:** This handler specifically handles out-of-stock errors. `@Valid` errors are left to Spring MVC under the test setup, since here what matters is status `400` and **not calling inventory** on invalid data; standardizing the full error contract is covered in a dedicated lesson.

## 6. Why Plain `@Mock` Does Not Solve Missing Beans

Plain Mockito can create a mock:

```java
import org.mockito.Mock;

@Mock
StockAvailability stock;
```

However, `@Mock` **does not register a Spring bean** in `@ApplicationModuleTest`'s `ApplicationContext`. Even with `MockitoExtension` initializing mock fields, Spring does not automatically know `DefaultOrderPlacement` should be injected with that field.

Similarly:

```java
StockAvailability stock = org.mockito.Mockito.mock(
        StockAvailability.class);
```

only creates a Java object without altering Spring's bean factory.

For integration/module tests with a Spring context, use:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
StockAvailability stock;
```

`@MockitoBean` registers a **Mockito mock in the test `ApplicationContext`**. Real beans instantiated in the same context can receive that mock via constructor injection.

| Tool | Creates a Spring Bean in Module Tests? | Purpose |
| --- | --- | --- |
| `Mockito.mock(...)` | No | Plain Java unit tests |
| `@Mock` + `MockitoExtension` | No | Unit tests or Mockito field instantiation |
| `@InjectMocks` | No; constructs/injects subject outside Spring | Unit tests without starting context |
| `@MockitoBean` | **Yes** | Supplies/replaces beans in Spring test context |
| `@TestConfiguration` + `@Bean` returning fake | Yes, if imported properly | Hand-written test double with richer state/behavior |

In **Spring Boot 3.4+**, prefer Spring Framework's `@MockitoBean`. Spring Boot test's `@MockBean` is an older API marked deprecated as of Boot 3.4; projects on older Boot versions must use the compatible annotation rather than assuming the new import always compiles.

## 7. Writing a Web Module Test with `@MockitoBean`

Place the test class **in the `orders` package**:

```java
// src/test/java/com/acme/shop/orders/OrdersWebModuleTests.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.modulith.test
        .ApplicationModuleTest.BootstrapMode.STANDALONE;

@ApplicationModuleTest(
        mode = STANDALONE,
        webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrdersWebModuleTests {

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderPlacement application;

    @MockitoBean
    StockAvailability stock;

    // @Test methods in the next sections.
}
```

Breakdown of each component:

1. `@ApplicationModuleTest` uses the test class's package to select **the `orders` module**. `STANDALONE` is the default; the example states it explicitly for clarity.
2. `webEnvironment = MOCK` is `@ApplicationModuleTest`'s default and opens no HTTP port.
3. `@AutoConfigureMockMvc` provides `MockMvc` for the Spring MVC web context.
4. `@Autowired OrderPlacement application` retrieves **`orders`'s real bean**, implemented by `DefaultOrderPlacement`.
5. `@MockitoBean StockAvailability stock` provides a mock Spring bean for the port **outside the `orders` module**, satisfying `DefaultOrderPlacement`'s constructor.

**What does not happen?** Spring does not automatically bootstrap `inventory.internal.DemoStockService` just because a mock was declared. We did not change the mode to `DIRECT_DEPENDENCIES`; the test scope remains the `orders` module and test infrastructure.

### Why Not Use `enforceOverride = true`?

By default, `@MockitoBean` can **replace an existing bean or create a new mock bean if none exists**. That is essential in `STANDALONE`, because `inventory`'s implementation is intentionally absent from the context.

```java
// NOT suitable for the STANDALONE test scenario above:
@MockitoBean(enforceOverride = true)
StockAvailability stock;
```

`enforceOverride = true` requires **a corresponding bean to already exist to replace**; otherwise, context creation fails. This option is useful in tests **expecting a real bean to be present** to catch missing beans, not in module tests intentionally excluding external modules from bootstrapping.

## 8. Testing the Happy Path: Mocking Stock Responses

In `OrdersWebModuleTests`, add static imports:

```java
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.springframework.http.MediaType;
```

Test the `POST /orders` contract:

```java
@Test
void createsOrderWhenInventoryHasEnoughStock() throws Exception {
    given(stock.hasEnough("BK-42", 2)).willReturn(true);

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                    "Location", "/orders/order-bk-42-2"))
            .andExpect(jsonPath("$.id")
                    .value("order-bk-42-2"))
            .andExpect(jsonPath("$.sku").value("BK-42"))
            .andExpect(jsonPath("$.quantity").value(2))
            .andExpect(jsonPath("$.state").value("PLACED"));

    then(stock).should().hasEnough("BK-42", 2);
}
```

Checkpoints:

- MVC bound JSON into `CreateOrderRequest` and called the real controller.
- The controller called the real `OrderPlacement`; the service used the `StockAvailability` API.
- Mockito returned `true` as stubbed, so the service took the order-creation branch.
- The HTTP response has the status, header, and JSON matching the contract.
- `then(stock).should()` proves execution actually crossed the **outbound module API port** with the right arguments.

This is more than a pure controller test; it protects how **`orders`'s web adapter + application service** collaborate with the inventory boundary without depending on real inventory database state.

### Why Must `given(...).willReturn(true)` Be Declared?

By Mockito default, methods returning `boolean` return **`false` if unstubbed**. If you forget:

```java
given(stock.hasEnough("BK-42", 2)).willReturn(true);
```

the test will enter the out-of-stock branch and return 409 instead of 201. That is not necessarily a web adapter bug; it is **Mockito's default mock behavior**.

Declare test data explicitly for each case, even when Mockito's default value happens to match the expected outcome.

## 9. Testing External Module Rejection: 409

A solid web module test should verify the **error contract** when an external collaborator returns an unfavorable result:

```java
@Test
void returnsConflictWhenInventoryCannotFulfill()
        throws Exception {

    given(stock.hasEnough("BK-42", 8)).willReturn(false);

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42","quantity":8}
                    """))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.status").value(409))
            .andExpect(jsonPath("$.code")
                    .value("OUT_OF_STOCK"));

    then(stock).should().hasEnough("BK-42", 8);
}
```

This test **does not mock `OrderPlacement`**. It executes the real `DefaultOrderPlacement` to confirm the service converts `false` from inventory into `InsufficientStockException`, which `OrderExceptionHandler` maps to 409.

This is a key difference from `@WebMvcTest` tests that mock the application service: module tests verify **the business handling of external module API results** as well.

If the contract includes `detail` or `title`, assert them too when they are stable client-facing fields. Avoid coupling to full `exception.getMessage()` strings or unpublished technical details.

## 10. Testing Invalid Input: Never Touching the External Module Mock

Invalid input must be blocked before invoking business logic:

```java
@Test
void rejectsInvalidOrderWithoutCallingInventory()
        throws Exception {

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"","quantity":0}
                    """))
            .andExpect(status().isBadRequest());

    then(stock).shouldHaveNoInteractions();
}
```

`@NotBlank`, `@NotNull`, and `@Min(1)` only take effect when a Bean Validation provider is configured; in Spring Boot 3, `spring-boot-starter-validation` typically supplies this infrastructure.

Beyond checking status 400, `shouldHaveNoInteractions()` proves the request never crossed **the web boundary** to call the inventory port.

### Broken JSON Must Not Call External APIs Either

```java
@Test
void rejectsUnreadableJsonWithoutCallingInventory()
        throws Exception {

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42","quantity":
                    """))
            .andExpect(status().isBadRequest());

    then(stock).shouldHaveNoInteractions();
}
```

Syntactically invalid JSON is typically rejected during deserialization, before Bean Validation and before the controller. If the project has a `@RestControllerAdvice` standardizing input errors, add assertions for the machine-readable error code; do not assume all Spring setups return the same error body.

### Should You Always Use `verifyNoMoreInteractions`?

`then(stock).shouldHaveNoMoreInteractions()` can be helpful when the team enforces a policy that a use case calls inventory strictly once. However, overusing it makes tests brittle if a valid implementation later adds another query or metric call.

For invalid-input cases, **zero interactions** is usually a clear contract. For happy paths, prefer asserting business-meaningful calls and only check no further interactions when that is an agreed design rule.

## 11. Mockito Matchers and Parameterized Data

When logic involves multiple SKU/quantity combinations, use argument matchers properly:

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;

given(stock.hasEnough(eq("BK-42"), anyInt()))
        .willReturn(true);
```

**Do not mix matchers and raw values in the same mock invocation**, e.g.:

```java
// WRONG: one argument uses a matcher, the other is a literal.
// given(stock.hasEnough("BK-42", anyInt())).willReturn(true);
```

When you want to be sure the controller preserves the exact request quantity, stub and verify **concrete arguments**:

```java
given(stock.hasEnough("BK-42", 2)).willReturn(true);
// ...
then(stock).should().hasEnough("BK-42", 2);
```

This is better than `anyString(), anyInt()` when the test aims to catch bugs mapping quantity or SKU from HTTP down to the application service.

### Checking Whether Individual Tests Are Isolated

By default for `@MockitoBean` (Spring Framework 6.2), mocks are **reset after each test method**, preventing prior stubbings/interactions from leaking into the next test even though the Spring context may be cached.

Do not share a `static Mock` holding long-lived state across tests. Likewise, do not assume **every** shared mutable bean in the context is automatically reset like a Mockito mock; if real modules hold stateful in-memory repositories or caches, manage fixtures/transactions or resets appropriately.

## 12. Do Not Mock the Wrong Layer

Consider two test types:

### MVC Slice: Mock the Module's Own Application API

```java
// Controller-only test; a different configuration from a module test.
package com.acme.shop.orders.web;

import com.acme.shop.orders.OrderPlacement;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@WebMvcTest(OrderController.class)
class OrderControllerSliceTests {

    @MockitoBean
    OrderPlacement orders;

    // Tests HTTP mapping, JSON, validation, controller delegation.
}
```

In a slice test, the real `DefaultOrderPlacement` service does not run; you mock **the port the controller calls directly**.

### Module Test: Mock the Cross-Module Port

```java
@ApplicationModuleTest
@AutoConfigureMockMvc
class OrdersWebModuleTests {

    @MockitoBean
    StockAvailability stock;

    // Both controller and DefaultOrderPlacement are real beans of orders.
}
```

Neither annotation is universally "better." Choose **to mock at the boundary matching the scope under test**.

| Approach | Real Beans Tested | Appropriate Mock |
| --- | --- | --- |
| `OrderController` unit test | Only the controller object | `OrderPlacement` via plain Mockito |
| `@WebMvcTest(OrderController.class)` | Spring MVC controller/advice | `OrderPlacement` via `@MockitoBean` |
| `@ApplicationModuleTest(STANDALONE)` + MockMvc | `orders` controller and application service | `StockAvailability` |
| `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` | `orders` + real `inventory` if `inventory` is a direct dependency | Usually do not mock `StockAvailability` when testing real integration |
| Full integration test | Configured modules and resources | Mock only external systems if needed |

Using `@ApplicationModuleTest` while also mocking `OrderPlacement` can cause business bugs inside the `orders` module to slip through, diminishing the value of the module test.

## 13. Choosing `BootstrapMode` and When to Remove Mocks

`@ApplicationModuleTest` has three modes:

| Mode | Initialized Modules | Test Strategy |
| --- | --- | --- |
| `STANDALONE` *(default)* | Only the current module | Mock API ports belonging to external modules |
| `DIRECT_DEPENDENCIES` | Current module + direct dependency modules | Use real implementations of immediate dependencies when needed |
| `ALL_DEPENDENCIES` | Current module + transitive dependency modules | Run a broader-scope integration test |

Because `DefaultOrderPlacement` references `inventory.StockAvailability`, the model has dependency `orders → inventory`. When you genuinely want to test **integration between `orders` and `inventory`**, write a separate test:

```java
import static org.springframework.modulith.test
        .ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES;

@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)
@AutoConfigureMockMvc
class OrdersInventoryIntegrationTests {
    // Do not declare @MockitoBean StockAvailability if wanting to use
    // the real inventory bean. Prepare necessary data/resources.
}
```

Here `DemoStockService` can be instantiated because the `inventory` module is bootstrapped. If real `inventory` uses a database or external infrastructure, the test must supply an appropriate environment or choose another isolation approach.

### Why Keeping `@MockitoBean` While Expanding Modes Causes Confusion

`@MockitoBean` does not only **create a bean when absent**—it also **replaces an existing bean**. If you switch the mode to `DIRECT_DEPENDENCIES` yet leave:

```java
@MockitoBean
StockAvailability stock;
```

the test will still **use the mock instead of `DemoStockService`**, misleading you into thinking real inventory integration was tested. To test the real implementation, **remove the corresponding mock** and prepare appropriate fixtures/databases.

**Do not use `ALL_DEPENDENCIES` as a catch-all fix for missing beans.** It reduces test isolation and may start databases or unrelated modules irrelevant to the HTTP contract under test. Choose the mode based on the test goal before deciding which beans to mock.

## 14. Adding Multiple Cross-Module Mocks Deliberately

In practice, a use case might reference several modules: inventory, pricing, payment, notifications.

For example, when **`DefaultOrderPlacement` has been extended** to actually inject `PaymentAuthorization` from the `payments` module, the test class may need:

```java
@MockitoBean
StockAvailability stock;

@MockitoBean
PaymentAuthorization paymentAuthorization;
```

`PaymentAuthorization` here is a **hypothetical extension example**: you would first declare the public interface in `payments` and use it in production code before the test snippet becomes complete. Do not add mock fields merely because another module exists in the project.

Too many mocks in a single web module test can signal **high coupling**:

- The current module synchronously calls too many modules.
- One endpoint orchestrates multiple independent use cases.
- Some interactions might fit **domain events** or a dedicated coordinating application service better.
- The test has to know more internal interaction details than desired.

Spring Modulith also recommends reviewing dependencies on too many external-module beans. Still, **do not blindly replace every synchronous call with events**: if the business case needs an immediate stock check to decide the HTTP response, a synchronous call can be justified. Analyze transactions, latency, consistency, and failure modes before refactoring.

## 15. Duplicate Bean Types, Qualifiers, and Bean Names

With `@MockitoBean`, Spring resolves beans by **type**, and when needed by **bean name/qualifier**. If the context contains two implementations of the same interface, declaring only the type creates ambiguity.

Hypothetical example where a module test **intentionally introduces two `StockAvailability` beans**, disambiguated as:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
@Qualifier("regionalStock")
StockAvailability regionalStock;
```

Or when the bean name in the context is known:

```java
@MockitoBean(name = "regionalStock")
StockAvailability regionalStock;
```

These examples **only apply if the real project declares matching qualifiers/bean names** and the service's injection point is designed consistently. In the initial `STANDALONE` example with no inventory bean, `@MockitoBean StockAvailability stock` suffices without inventing a `name`.

### Clues That Require Inspecting the Context

| Situation | How to Investigate |
| --- | --- |
| `NoUniqueBeanDefinitionException` | Multiple beans of the same type exist; add qualifier or redesign injection |
| Mock bean created yet service receives another bean | Check bean type, name, qualifier, and bootstrap mode |
| `@MockitoBean(enforceOverride = true)` fails | Real bean may have been excluded by module slicing |
| Mocking a scoped/prototype bean fails | Per Spring Framework 6.2 API, Mockito bean override supports singletons; pick a different test strategy |
| Adding a mock does not clear the error | Missing bean may be an **intra-module** dependency or JPA/security infrastructure rather than an external collaborator |

Add logging:

```properties
logging.level.org.springframework.modulith=DEBUG
```

to observe which modules are bootstrapped. If still hard to diagnose, inspect bean definitions by type in the test `ApplicationContext`; do not escalate to `ALL_DEPENDENCIES` before knowing which module owns the missing bean.

## 16. Mocks Cannot Hide Invalid Architectural Dependencies

Compare two references:

```java
// VALID if not blocked by allowedDependencies:
import com.acme.shop.inventory.StockAvailability;
```

```java
// VIOLATION EXAMPLE: orders accesses inventory's internal implementation.
import com.acme.shop.inventory.internal.DemoStockService;
```

In the second example, `DemoStockService` is package-private, so Java already blocks imports from `orders`. Suppose someone makes the implementation `public`: the Java code might compile, yet Spring Modulith still detects **access to `inventory`'s internals**.

Do not "work around" this by:

- Mocking the internal implementation in tests.
- Opening all modules or packages to avoid boundary errors.
- Disabling `verifyAutomatically` just to let tests pass.

Fix the production dependency to use **the published API `inventory.StockAvailability`**, then apply `@MockitoBean` to that exact type in tests.

### Independent Architecture Verification

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.acme.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void inventoryPortIsOwnedByInventory() {
        var modules = ApplicationModules.of(ShopApplication.class);

        assertEquals("inventory", modules
                .getModuleByType(StockAvailability.class)
                .orElseThrow()
                .getIdentifier().toString());
    }

    @Test
    void crossModuleDependenciesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks cross-module rules across detected modules, such as dependency cycles, internal access, and `allowedDependencies`. It **does not execute HTTP requests**, verify Mockito interactions, or validate database transactions.

`@ApplicationModuleTest` also performs automatic module structure verification by default in the versions noted at the start. Even so, a standalone `ApplicationModules.verify()` test remains valuable as an explicit quality gate, especially if web integration tests are skipped or run in a separate task.

### Restricting `orders` to Depend Only on `inventory`

For example, declare:

```java
// src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory")
package com.acme.shop.orders;
```

Then `verify()` also checks that `orders` does not exceed the listed dependencies. Note that `allowedDependencies = "inventory"` permits referencing **`inventory`'s default API**, without opening all of `inventory.internal`.

If `orders` later needs another module by design, update the rule with review and corresponding tests; do not add `:: **` or drop the rule as a quick fix.

## 17. Managing Fixtures and Mock State

A web module test suite should stay deterministic across runs:

| Data Kind | How to Control |
| --- | --- |
| `StockAvailability` outcome | Stub explicitly in each test |
| Arguments passed to `inventory` port | `then(stock).should().hasEnough(...)` |
| Validation failures | `shouldHaveNoInteractions()` |
| Spring web context | Created by `@ApplicationModuleTest` + `@AutoConfigureMockMvc` |
| Mockito mock state | Rely on `@MockitoBean` default reset; avoid static mocks |
| Data saved in `orders` module | Use transaction rollback or fixture resets when repositories exist |
| Published events | Use dedicated event/module test assertions, do not infer from HTTP status |

Avoid overly broad stubs like:

```java
// Can cause tests to miss SKU/quantity mapping bugs:
given(stock.hasEnough(
        org.mockito.ArgumentMatchers.anyString(),
        org.mockito.ArgumentMatchers.anyInt()))
        .willReturn(true);
```

in every scenario. For `POST /orders`, we typically want to ensure `"BK-42"` and `2` actually reach the use case; stubbing and verifying concrete arguments catches mapping bugs.

### `@TestConfiguration` as a Fake Instead of Mockito

If mocking many states makes Mockito setup noisy, create a fake with clearly managed state:

```java
// Illustrates an alternative; do not combine simultaneously with @MockitoBean
@TestConfiguration
class InventoryFakeConfiguration {

    @Bean
    StockAvailability stockAvailability() {
        return (sku, quantity) ->
                "BK-42".equals(sku) && quantity <= 5;
    }
}
```

When using this, import the configuration into the appropriate test context; **do not simultaneously declare `@MockitoBean StockAvailability`** when intending to use the fake. A fake can suit complex multi-data tests, though it introduces shared mutable state risks if not reset.

## 18. Distinguishing Bootstrap, Mock, and HTTP Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `NoSuchBeanDefinitionException: StockAvailability` | `inventory` excluded from STANDALONE, no mock bean declared | Add `@MockitoBean StockAvailability` |
| Added `@Mock` yet bean still missing | Plain Mockito mock not registered in Spring context | Switch to `@MockitoBean` or test configuration |
| `enforceOverride = true` fails test | No real inventory bean present to replace | Use default `enforceOverride = false` for STANDALONE |
| POST returns 409 when expecting 201 | Unstubbed boolean mock returns false in Mockito | `given(...).willReturn(true)` with matching arguments |
| Mockito `Wanted but not invoked` | Controller skipped service, wrong args, or request blocked | Check status, validation, mock args, and execution path |
| Mockito `InvalidUseOfMatchersException` | Mixing matchers and raw values | Use matchers for all arguments in the same call |
| POST returns 400 | JSON binding/Bean Validation failure | Check JSON, DTO, validation starter |
| POST returns 401/403 | Spring Security/CSRF rejected before controller | Supply appropriate test principal/authorities and CSRF |
| Cannot inject `MockMvc` | Missing `@AutoConfigureMockMvc` or wrong web stack | Verify MVC, annotations, and test dependencies |
| `NoUniqueBeanDefinitionException` | Multiple beans implement the same interface | Use consistent qualifiers/bean names |
| `verify()` reports boundary violation | Production code has wrong dependency; unrelated to mock | Fix cross-module API/imports |
| Enabled `DIRECT_DEPENDENCIES` yet mock still active | `@MockitoBean` overrides real bean | Remove mock when testing real integration |
| Module tests pass yet production hits DB error | Tests mock inventory without testing real inventory DB | Add integration/Testcontainers tests for inventory |
| Cached context leaves non-mock state behind | Real stateful bean in test not reset automatically | Organize fixtures/transactions/resets properly |

### Five-Step Diagnostic Workflow

1. **Locate the missing bean:** inspect its type and owning package. Does it belong to an external module, or is it actually an unconfigured internal bean?
2. **Read bootstrap scope:** `STANDALONE`, `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`, `extraIncludes`, and test class package.
3. **Inspect mocks:** `@MockitoBean` annotation, type, qualifier, `enforceOverride`, stubbings, and per-test resets.
4. **Inspect HTTP outcome:** check status before interpreting `then(stock).should()`; 400/403 can stop the request before business logic.
5. **Check architecture:** run `ApplicationModules.verify()`; when real integration is needed, remove mocks and provision databases/brokers for bootstrapped modules.

## 19. Testing with Spring Security and Events

### Security Can Prevent the Mock from Ever Being Called

If the app has Spring Security, an unauthenticated `POST` or one missing a CSRF token can be rejected by filters before reaching the controller:

```java
// Example for tests with spring-security-test.
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

given(stock.hasEnough("BK-42", 2)).willReturn(true);

mvc.perform(post("/orders")
        .with(user("customer").roles("CUSTOMER"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
                {"sku":"BK-42","quantity":2}
                """))
        .andExpect(status().isCreated());
```

This example only works when role `CUSTOMER` is permitted by the application and compatible Spring Security test infrastructure is present. **Do not disable filters with `addFilters = false` just to turn tests green**, unless the explicit goal is testing contracts without security and a separate security test suite exists.

### Mocking Inventory Does Not Verify Events or Databases

If `DefaultOrderPlacement` also persists orders via a repository or publishes `OrderPlaced`, web tests with a mocked `StockAvailability` **do not prove**:

- The repository wrote to a real database.
- The transaction committed and data can be read back.
- The event was published and listeners in another module handled or retried it successfully.
- Payment and inventory systems are genuinely synchronized.

Add **dedicated `@ApplicationModuleTest` event tests**, repository/transaction tests, and integration tests with real resources. Do not treat HTTP 201 in an unpersisted example as proof that real side effects completed.

## 20. Setting Up CI Quality Gates

A proper pipeline should protect simultaneously:

| Check Group | Example | Goal |
| --- | --- | --- |
| **Module structure** | `ApplicationModules.verify()` | Dependencies between `orders` and `inventory` are valid |
| **HTTP module test** | `OrdersWebModuleTests` | `orders`'s real controller + service use the boundary mock properly |
| **Validation/error contract** | 400/409 tests and zero interactions on bad input | Invalid data never leaks into business logic |
| **Cross-module integration** | `DIRECT_DEPENDENCIES` without inventory mock | Real implementations collaborate when required |
| **Events and DB** | Module/event/database tests | Verify transactions and side effects |

With Gradle:

```bash
./gradlew test
```

With Maven Wrapper:

```bash
./mvnw test
```

Use these commands only when the project has the appropriate build tool, dependencies, and test runtime configured. If integration tests live in a separate task/profile, CI must run **those configured tasks as well**; default `test` does not guarantee all groups run.

### Do Not Use Mocks to Dodge Bad Architecture

If a direct call appears from `orders.web` to `inventory.internal`, mocking the inventory API cannot fix the production dependency direction. `ApplicationModules.verify()` and supplemental ArchUnit rules are still needed to block violations. Green tests achieved by mocking every dependency **do not mean** architecture or business correctness is sound.

## 21. Hands-On Exercise

**Scenario:** The team is building the `orders` module with a `POST /orders` endpoint needing stock checks from `inventory`. They want fast, reliable web module tests without requiring a real inventory database.

**Tasks:**

1. Create `ShopApplication` and the `orders` and `inventory` modules per sections 1–5.
2. Place `StockAvailability` in the `inventory` base package; place its implementation in `inventory.internal`.
3. Place `OrderPlacement` and `OrderReceipt` in the `orders` base package; implement `DefaultOrderPlacement` in `orders.internal`.
4. Create `OrderController` and `OrderExceptionHandler` in `orders.web`, returning 201 on success and 409 when out of stock.
5. Create `OrdersWebModuleTests` under `com.acme.shop.orders` with `@ApplicationModuleTest(STANDALONE)` and `@AutoConfigureMockMvc`.
6. Try running the context **without `@MockitoBean`** to observe the missing `StockAvailability` bean error, then add `@MockitoBean StockAvailability stock`.
7. Write a 201 test with `given(stock.hasEnough("BK-42", 2)).willReturn(true)`, asserting the `Location` header and JSON body.
8. Write a 409 test when the inventory mock returns `false`; assert `code=OUT_OF_STOCK` and Mockito interactions.
9. Write a 400 test with blank SKU/quantity 0, then assert `stock` had no interactions.
10. Try changing to `@MockitoBean(enforceOverride = true)`; explain why it is unsuitable in `STANDALONE` when the inventory bean is excluded from context.
11. In another test class, use `DIRECT_DEPENDENCIES` **without declaring a stock mock** to test against the real `inventory` implementation; compare speed, setup, and isolation.
12. Write `ApplicationModules.of(ShopApplication.class).verify()` and run it alongside web module tests in CI.
13. If real code also uses a database/events, add integration tests proving runtime effects and transactions.

**Completion criteria:** You correctly mock **the external module's API**, without mocking internal implementations or the service under test itself; understand how mocks enter the Spring context; distinguish test outcomes from `DIRECT_DEPENDENCIES`; and have quality gates guarding both architectural boundaries and HTTP contracts.

## 22. Self-Check Questions

1. Why doesn't `@ApplicationModuleTest(STANDALONE)` instantiate `DemoStockService` even though production has that bean?
2. How does `@Mock StockAvailability` differ from `@MockitoBean StockAvailability` in a Spring test context?
3. Why does mocking `DefaultOrderPlacement` reduce the value of a web module test compared to mocking `StockAvailability`?
4. What error can `@MockitoBean(enforceOverride = true)` cause when no real inventory bean exists in the context?
5. Why must `hasEnough(...)` be stubbed to return `true` for the 201 test instead of relying on Mockito defaults?
6. How do you assert that invalid requests are blocked **before** invoking a cross-module dependency?
7. If you switch to `DIRECT_DEPENDENCIES` while keeping `@MockitoBean`, are you actually testing real `inventory`?
8. If `orders` depends on `inventory.internal`, does mocking the inventory API make that dependency valid?
9. When the 201 test passes yet production fails when saving to the database, what additional tests are needed?
10. Why can having too many `@MockitoBean` fields in one module test be a sign to revisit module design?

## Summary

In web module tests, **mock cross-module dependencies at the published API**, rather than mocking internal implementations or the module's own service when testing intra-module integration. With `@ApplicationModuleTest(STANDALONE)`, Spring Modulith retains the target module's beans while excluding external modules; `@MockitoBean` registers a mock bean to satisfy constructor injection on the real service. Use `@AutoConfigureMockMvc` to verify HTTP 201/400/409 and Mockito assertions to verify exact data crossing the boundary. When real integration is needed, expand bootstrap intentionally **and remove the corresponding mock**. Finally, keep `ApplicationModules.verify()` in CI alongside event, database, and integration tests to prevent both **invalid architectural dependencies** and **runtime regressions**.

### References

- [Spring Modulith — Integration Testing Application Modules: Efferent Dependencies and Bootstrap Modes](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — ApplicationModuleTest API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Framework 6.2 — `@MockitoBean` and `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Framework 6.2 — `MockitoBean` API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoBean.html)
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
