# Distinguishing Web Slice from Module Integration Tests

## Learning Objectives

After this lesson, you will be able to:

1. Accurately distinguish **`@WebMvcTest`** from **`@ApplicationModuleTest`** by test subject, Spring context, real beans, and mocked beans.
2. Write **two JUnit tests on the same HTTP endpoint**, one mocking the application use case to verify the web adapter, and the other running the real use case in the module while mocking only dependencies from other modules.
3. Explain why both tests can return HTTP `201` yet provide **two different levels of proof**.
4. Introduce a deliberate bug in the application service to observe **green web slice, red module integration**.
5. Place `@MockitoBean` at the boundary matching your test scope; do not mock the module's own real service when testing that module's wiring/business logic.
6. Understand `@ApplicationModuleTest`'s defaults (`STANDALONE`, `webEnvironment = MOCK`, `verifyAutomatically = true`) and why `@AutoConfigureMockMvc` is usually still needed.
7. Pick the right test type for mapping/validation, application services, database/transactions, events, security, or architectural boundaries.
8. Organize tests into **CI quality gates** with clear goals, avoiding both redundant overlap and missed regressions.

This lesson belongs to the **Web module testing** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** track, focusing on verifying application boundaries with `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates. **The main question** is: *how far does a web test go when it is merely a slice test, and when does it genuinely test the collaboration of an entire application module?*

> **Example scope:** Java 17+, Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4, Spring MVC, and JUnit 5. `@WebMvcTest` and `@AutoConfigureMockMvc` imports use Spring Boot 3.x; `@MockitoBean` belongs to Spring Framework 6.2. If your project uses Boot 4 or Modulith 2.x, select dependencies and imports matching your running version.

## 1. The Short Answer: Where Do They Differ?

A **web slice test** only asks:

> When an HTTP request enters the controller, does the controller read input, call **the right application API contract**, and build the right response?

A **module integration test** asks further:

> When an HTTP request enters the module, do **the real controller together with the real application service and internal beans** collaborate properly within the bootstrapped module scope?

Two diagrams serving the same `POST /orders`:

```mermaid
flowchart TB
    subgraph S["Web slice: @WebMvcTest"]
        M1["MockMvc"] --> C1["Real OrderController"]
        C1 --> A1["OrderPlacement - @MockitoBean"]
    end
    subgraph I["Module integration: @ApplicationModuleTest + MockMvc"]
        M2["MockMvc"] --> C2["Real OrderController"]
        C2 --> A2["OrderPlacement - real implementation in orders"]
        A2 --> X2["StockCatalog - @MockitoBean in catalog module"]
    end
```

**Key difference:** in the web slice, `OrderPlacement` is a mock; in module integration, `OrderPlacement` is the real service. Consequently, an HTTP 201 in a slice **does not prove** the service's business path works.

| Criterion | `@WebMvcTest(OrderController.class)` | `@ApplicationModuleTest` + `@AutoConfigureMockMvc` |
| --- | --- | --- |
| Primary goal | Web adapter/MVC contract | Integrating **application module beans** through the web adapter |
| Spring context type | MVC **slice** | Spring Boot test context **scoped to module** |
| Controller | Real | Real |
| Ordinary business services | Not scanned; provide mocks as needed | **Real if inside the bootstrapped module** |
| Cross-module dependencies | Usually absent because service is mocked | Must mock external module APIs or expand bootstrap scope |
| `MockMvc` | **Auto-configured** | Usually add **`@AutoConfigureMockMvc`** |
| Automatic module verification | Not a function of this annotation | **Enabled by default**: `verifyAutomatically = true` in Modulith 1.4 |
| Module database/repositories | Usually absent | Can run for real **if module uses JPA and test configures DB** |
| Cost | Typically narrower and faster | Typically bootstraps more beans/infrastructure |
| What it cannot prove | Business logic, transactions, events of mocked service | Entire system or other modules **excluded from scope** |

There is no "which one is always better" answer. They guard **two different faces of the same API**.

## 2. Using One Endpoint Throughout to Compare

The `com.acme.market` application has two application modules:

```text
src/main/java/com/acme/market/
├── MarketApplication.java
├── catalog/
│   ├── StockCatalog.java                 <- public API
│   └── internal/
│       └── DemoStockCatalog.java        <- implementation outside orders
└── orders/
    ├── OrderPlacement.java              <- public application API
    ├── PlaceOrder.java                   <- command
    ├── OrderReceipt.java                <- result
    ├── StockUnavailableException.java
    ├── internal/
    │   └── DefaultOrderPlacement.java   <- real orders service
    └── web/
        ├── OrderController.java
        └── OrderErrorAdvice.java

src/test/java/com/acme/market/
├── ModuleArchitectureTests.java
└── orders/
    ├── OrdersWebModuleTests.java         <- module integration
    └── web/
        └── OrderControllerSliceTests.java <- MVC slice
```

The `orders` module **publicly depends on** `catalog.StockCatalog`; the controller depends only on `orders.OrderPlacement`. Placing `OrderPlacement` in the `orders` base package publishes the interface under Spring Modulith's default API mechanism.

Root Spring Boot class:

```java
// src/main/java/com/acme/market/MarketApplication.java
package com.acme.market;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class MarketApplication {

    public static void main(String[] args) {
        SpringApplication.run(MarketApplication.class, args);
    }
}
```

Gradle Groovy DSL — assuming the project already manages compatible Spring Boot/Spring Modulith versions:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

The example has **no database, security, or message broker** so test results clearly expose the difference between *slice* and *module integration*, unobstructed by other infrastructure issues. JPA/event tests are selected at the end when the application has real side effects.

## 3. `catalog` Module API and `orders` Module Contract

**`catalog` module API:**

```java
// src/main/java/com/acme/market/catalog/StockCatalog.java
package com.acme.market.catalog;

public interface StockCatalog {
    boolean hasEnough(String sku, int quantity);
}
```

**Production/demo implementation of `catalog`:**

```java
// src/main/java/com/acme/market/catalog/internal/DemoStockCatalog.java
package com.acme.market.catalog.internal;

import com.acme.market.catalog.StockCatalog;
import org.springframework.stereotype.Service;

@Service
class DemoStockCatalog implements StockCatalog {

    @Override
    public boolean hasEnough(String sku, int quantity) {
        return "BK-42".equals(sku) && quantity <= 5;
    }
}
```

**`orders` application API:**

```java
// src/main/java/com/acme/market/orders/PlaceOrder.java
package com.acme.market.orders;

public record PlaceOrder(String sku, int quantity) {
}
```

```java
// src/main/java/com/acme/market/orders/OrderReceipt.java
package com.acme.market.orders;

public record OrderReceipt(
        String id, String sku, int quantity, String state) {
}
```

```java
// src/main/java/com/acme/market/orders/OrderPlacement.java
package com.acme.market.orders;

public interface OrderPlacement {
    OrderReceipt place(PlaceOrder command);
}
```

```java
// src/main/java/com/acme/market/orders/StockUnavailableException.java
package com.acme.market.orders;

public class StockUnavailableException extends RuntimeException {

    public StockUnavailableException() {
        super("Requested stock is not available");
    }
}
```

**Real service inside `orders`:**

```java
// src/main/java/com/acme/market/orders/internal/DefaultOrderPlacement.java
package com.acme.market.orders.internal;

import com.acme.market.catalog.StockCatalog;
import com.acme.market.orders.OrderPlacement;
import com.acme.market.orders.OrderReceipt;
import com.acme.market.orders.PlaceOrder;
import com.acme.market.orders.StockUnavailableException;
import java.util.Locale;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderPlacement implements OrderPlacement {

    private final StockCatalog stock;

    DefaultOrderPlacement(StockCatalog stock) {
        this.stock = stock;
    }

    @Override
    public OrderReceipt place(PlaceOrder command) {
        if (!stock.hasEnough(command.sku(), command.quantity())) {
            throw new StockUnavailableException();
        }

        String id = "order-"
                + command.sku().toLowerCase(Locale.ROOT)
                + "-" + command.quantity();

        return new OrderReceipt(
                id, command.sku(), command.quantity(), "PLACED");
    }
}
```

Here, the **key business rule** is: *do not create an order when stock is insufficient*. `place(...)` must query `StockCatalog` and throw `StockUnavailableException` when `false` is returned.

The deterministic ID string serves testing and is **not a production identification algorithm**. Without repositories or transactions in this snippet, the two tests below **do not assert persistence committed**.

## 4. Web Adapter and HTTP Contract

**Real controller:**

```java
// src/main/java/com/acme/market/orders/web/OrderController.java
package com.acme.market.orders.web;

import com.acme.market.orders.OrderPlacement;
import com.acme.market.orders.OrderReceipt;
import com.acme.market.orders.PlaceOrder;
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
            @Valid @RequestBody NewOrder request) {

        OrderReceipt receipt = orders.place(
                new PlaceOrder(request.sku(), request.quantity()));

        return ResponseEntity
                .created(URI.create("/orders/" + receipt.id()))
                .body(receipt);
    }

    public record NewOrder(
            @NotBlank String sku,
            @NotNull @Min(1) Integer quantity) {
    }
}
```

`NewOrder` is the HTTP DTO; the controller converts it to `PlaceOrder` before calling the application API. `Integer` and `@NotNull` ensure a missing `quantity` field is explicitly caught.

**Real exception advice:**

```java
// src/main/java/com/acme/market/orders/web/OrderErrorAdvice.java
package com.acme.market.orders.web;

import com.acme.market.orders.StockUnavailableException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderErrorAdvice {

    @ExceptionHandler(StockUnavailableException.class)
    public ProblemDetail outOfStock(
            StockUnavailableException exception) {

        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setTitle("Stock unavailable");
        problem.setProperty("code", "OUT_OF_STOCK");
        return problem;
    }
}
```

Minimal endpoint contract:

| Request | When Application Handles | HTTP Result |
| --- | --- | --- |
| `{"sku":"BK-42","quantity":2}` | In stock | `201`, JSON receipt and `Location` |
| `{"sku":"BK-42","quantity":8}` | Out of stock | `409`, `code=OUT_OF_STOCK` |
| `{"sku":"","quantity":0}` | Fails validation | `400`, service not called |

Both test types below can check status/JSON, yet **how they reach those results differs**.

## 5. Test #1: `@WebMvcTest` Testing the Controller, Mocking `OrderPlacement`

Place the test in `com.acme.market.orders.web`:

```java
// src/test/java/com/acme/market/orders/web/OrderControllerSliceTests.java
package com.acme.market.orders.web;

import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import com.acme.market.orders.OrderPlacement;
import com.acme.market.orders.OrderReceipt;
import com.acme.market.orders.PlaceOrder;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderControllerSliceTests {

    @Autowired
    MockMvc mvc;

    // Mock the exact port used by the controller.
    @MockitoBean
    OrderPlacement orders;

    @Test
    void validJsonIsMappedToApplicationCommand()
            throws Exception {

        PlaceOrder command = new PlaceOrder("BK-42", 2);
        given(orders.place(command)).willReturn(
                new OrderReceipt(
                        "order-bk-42-2", "BK-42", 2, "PLACED"));

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                        {"sku":"BK-42","quantity":2}
                        """))
                .andExpect(status().isCreated())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(header().string(
                        "Location", "/orders/order-bk-42-2"))
                .andExpect(jsonPath("$.id")
                        .value("order-bk-42-2"))
                .andExpect(jsonPath("$.sku").value("BK-42"))
                .andExpect(jsonPath("$.quantity").value(2))
                .andExpect(jsonPath("$.state").value("PLACED"));

        then(orders).should().place(command);
    }

    @Test
    void invalidJsonFieldsNeverReachApplication()
            throws Exception {

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"sku":"","quantity":0}
                        """))
                .andExpect(status().isBadRequest());

        then(orders).shouldHaveNoInteractions();
    }
}
```

### What Exactly Does This Test Prove?

Passing tells us:

1. Spring MVC receives `POST /orders` and binds JSON to `NewOrder`.
2. `OrderController` builds the exact `PlaceOrder("BK-42", 2)`.
3. The controller **calls the right application port**, `OrderPlacement.place(...)`.
4. The controller turns the **pre-mocked** result into the right `201`, `Location`, and JSON response.
5. Validation rejects bad requests **without calling the application API**.

The test **does not** prove:

- Whether `DefaultOrderPlacement` is actually a valid Spring bean.
- Whether `DefaultOrderPlacement.place(...)` calls `StockCatalog`.
- Whether `stock.hasEnough(...) == false` is handled properly.
- Whether `catalog` is an allowed dependency or `orders` mistakenly imports `catalog.internal`.
- Whether transactions, database writes, events, or listeners of the real service behave as expected.

Because `@WebMvcTest` initializes only the MVC slice, **services are usually excluded from the context**. `@MockitoBean OrderPlacement` supplies the exact collaborator the controller needs; this is using a mock **aligned with the slice goal**.

### Can a Web Slice Test Advice and 409 Responses?

Yes, though it tests only **MVC error mapping**, without running the business branch causing the error:

```java
import com.acme.market.orders.StockUnavailableException;

@Test
void mapsBusinessExceptionToConflict() throws Exception {
    given(orders.place(new PlaceOrder("BK-42", 8)))
            .willThrow(new StockUnavailableException());

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42","quantity":8}
                    """))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.code")
                    .value("OUT_OF_STOCK"));
}
```

This is an **additional method** in `OrderControllerSliceTests`. It verifies `OrderErrorAdvice` handles a simulated exception properly. It **does not** verify that the real service throws that exception when stock is insufficient.

## 6. Test #2: `@ApplicationModuleTest` Testing Controller + Real Service

Place the test in **`orders`'s base package**:

```java
// src/test/java/com/acme/market/orders/OrdersWebModuleTests.java
package com.acme.market.orders;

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

import com.acme.market.catalog.StockCatalog;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
        .AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@ApplicationModuleTest
@AutoConfigureMockMvc
class OrdersWebModuleTests {

    @Autowired
    MockMvc mvc;

    // Do not mock OrderPlacement: this is the logic under test.
    // Mock only the public API of the catalog module outside orders.
    @MockitoBean
    StockCatalog stock;

    @Test
    void realOrdersServiceAcceptsAvailableStock()
            throws Exception {

        given(stock.hasEnough("BK-42", 2))
                .willReturn(true);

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
                .andExpect(jsonPath("$.state")
                        .value("PLACED"));

        then(stock).should().hasEnough("BK-42", 2);
    }

    @Test
    void realOrdersServiceRejectsUnavailableStock()
            throws Exception {

        given(stock.hasEnough("BK-42", 8))
                .willReturn(false);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"sku":"BK-42","quantity":8}
                        """))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code")
                        .value("OUT_OF_STOCK"));

        then(stock).should().hasEnough("BK-42", 8);
    }

    @Test
    void validationFailureDoesNotCallCatalog()
            throws Exception {

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"sku":"","quantity":0}
                        """))
                .andExpect(status().isBadRequest());

        then(stock).shouldHaveNoInteractions();
    }
}
```

### What Is Bootstrapped Here?

In Spring Modulith 1.4:

- `@ApplicationModuleTest` builds on `@SpringBootTest` while restricting **component scanning**, **auto-configuration packages**, and **entity scanning** to the selected modules.
- Default `mode = STANDALONE`: **`orders`** runs; **`catalog`** is not bootstrapped.
- Default `webEnvironment = MOCK`: no real HTTP server starts.
- Default `verifyAutomatically = true`: Spring Modulith performs module structure verification during test initialization.
- `@AutoConfigureMockMvc` provides `MockMvc` so tests invoke the controller through MVC like simulated HTTP requests.
- `@MockitoBean StockCatalog` provides a **mock bean for the external module's public API**. It does not bootstrap `catalog`'s `DemoStockCatalog`.

In the test above, **both key beans are real**:

1. `OrderController` — Spring MVC component in `orders.web`.
2. `DefaultOrderPlacement` — service in `orders.internal`, injected via `OrderPlacement`.

When a request arrives, the actual flow is:

```mermaid
sequenceDiagram
    participant T as JUnit/MockMvc
    participant W as Real OrderController
    participant S as Real DefaultOrderPlacement
    participant C as StockCatalog MockitoBean
    T->>W: POST /orders, SKU=BK-42, quantity=2
    W->>S: place(new PlaceOrder("BK-42", 2))
    S->>C: hasEnough("BK-42", 2)
    C-->>S: true
    S-->>W: OrderReceipt
    W-->>T: 201 + JSON + Location
```

The test proves **both HTTP mapping and use-case branching**. If the real service drops the stock check or passes the wrong quantity, this test catches it even while a mocked web slice test still passes.

### Why Is `@MockitoBean StockCatalog` Considered Mocking at the Right Boundary?

The `orders` module depends on the **public interface** in `catalog`'s base package. Because `STANDALONE` bootstraps only `orders`, `DemoStockCatalog` is absent from the test context. `@MockitoBean` adds a `StockCatalog` bean for Spring to inject into `DefaultOrderPlacement`.

Conversely, if you declare:

```java
// AVOID in module tests intended to verify the real service:
@MockitoBean
OrderPlacement orders;
```

Spring replaces the real `OrderPlacement` with a mock. The test effectively turns back into an MVC slice, even though it bears `@ApplicationModuleTest`. **The annotation name does not guarantee business code runs if that code itself is mocked.**

## 7. Proving with a Mutation: Green Slice, Red Module Test

Suppose a developer accidentally **inverts the condition** in `DefaultOrderPlacement`:

```java
// BAD MUTATION: replace the if check in section 3's service.
if (stock.hasEnough(command.sku(), command.quantity())) {
    throw new StockUnavailableException();
}
```

Now when stock returns `true`, the service throws; when stock returns `false`, the service creates an order.

Results:

| Test | Expected After Mutation | Explanation |
| --- | --- | --- |
| Slice `validJsonIsMappedToApplicationCommand` | **PASS** | `OrderPlacement` is mocked; real `if` never runs |
| Slice `mapsBusinessExceptionToConflict` | **PASS** | Exception thrown by mock |
| Module `realOrdersServiceAcceptsAvailableStock` | **FAIL**: got 409 instead of 201 | Real condition was inverted |
| Module `realOrdersServiceRejectsUnavailableStock` | **FAIL**: got 201 instead of 409 | Real condition was inverted |

This is **empirical proof** separating the two test kinds, not just definitions.

Another mutation is removing `@Service` from `DefaultOrderPlacement`:

- `@WebMvcTest` usually **still passes**, since `OrderPlacement` is mocked.
- `@ApplicationModuleTest` can **fail to create the context**, because the controller requires a real `OrderPlacement` bean yet no implementation is scanned.

**Takeaway:** Slice tests intentionally isolate the controller from implementations. The price of that isolation is blindness to implementation bugs. Module integration tests fill that exact gap.

## 8. Same HTTP Status, Different Assertion Meaning

Suppose both tests include:

```java
.andExpect(status().isCreated())
.andExpect(jsonPath("$.state").value("PLACED"));
```

Inspect **where the response comes from**:

| Question | In Web Slice | In Module Integration |
| --- | --- | --- |
| Who creates `OrderReceipt`? | Pre-stubbed by the test in `given(...).willReturn(...)` | Created by real `DefaultOrderPlacement` |
| Who decides whether stock suffices? | Test **skips** that logic | Real service consulting mocked `StockCatalog` |
| What if the service has an algorithm bug? | Invisible if API mock stays unchanged | Detectable via response/interactions |
| What if DTO/controller mapping breaks? | Detectable | Detectable |
| What if real `StockCatalog` has a bug? | Invisible | **Also invisible**, since external module is mocked |
| What if `orders`'s repository has a bug? | Invisible | Visible only when **real** repository is bootstrapped/tested |

Therefore, do not count `status().isCreated()` tests to measure quality. Ask **which real code executed** and **which observation point is guarded**.

### A Strong Check at Both Levels

In the slice:

```java
then(orders).should().place(
        new PlaceOrder("BK-42", 2));
```

ensures the controller calls **the right application API with the right input**.

In the module test:

```java
then(stock).should().hasEnough("BK-42", 2);
```

ensures the real service called **the right public API of the `catalog` module**.

These two assertions protect **two different edges in the graph**:

```text
Controller --[slice test]--> OrderPlacement
OrderPlacement implementation --[module test]--> StockCatalog
```

Still, Mockito's `then(...).should()` verifies only **runtime interactions**. It does not by itself prove the dependency is permitted under Spring Modulith's model—that job belongs to architecture verification.

## 9. How the Two Test Types Handle Cross-Module Dependencies Differently

An error commonly seen when first moving from slices to module integration:

```text
UnsatisfiedDependencyException:
DefaultOrderPlacement requires StockCatalog
```

In `@WebMvcTest`, `DefaultOrderPlacement` does not run, so mocking `OrderPlacement` suffices. In `@ApplicationModuleTest(STANDALONE)`, `DefaultOrderPlacement` is instantiated for real, requiring `StockCatalog`, while `catalog`'s implementation is excluded from the context.

**Do not switch to `ALL_DEPENDENCIES` whenever a bean is missing.** Choose by goal:

| Test Goal | Proper Approach |
| --- | --- |
| Controller mapping/validation | `@WebMvcTest`, mock `OrderPlacement` |
| `orders` use case + HTTP, `catalog` isolated | `@ApplicationModuleTest(STANDALONE)`, mock `StockCatalog` |
| Real integration between `orders` and `catalog` | `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)`, **remove `StockCatalog` mock** |
| Testing multiple transitive dependencies | `ALL_DEPENDENCIES` only intentionally |
| Full HTTP server/security/network | Live server/full integration tests with real credentials and infra |

**Important note:** When switching to `DIRECT_DEPENDENCIES`, if `@MockitoBean StockCatalog` remains declared, the mock can **override** `catalog`'s real implementation. Then the test fails to prove real `catalog` integration even though the mode expanded.

### Do Not Use `enforceOverride = true` to Fix Missing Beans in `STANDALONE`

In Spring Framework 6.2, `@MockitoBean` by default can **create a new mock bean** when no target bean exists in the context. However:

```java
@MockitoBean(enforceOverride = true)
StockCatalog stock;
```

requires an existing bean to **replace**. In `STANDALONE`, `catalog`'s bean is intentionally absent, so this setting is **unsuitable** and can break bootstrapping.

## 10. `@ApplicationModuleTest` Does Not Mean Full-System Integration

The word "integration" in **module integration test** has a specific scope: collaboration of **Spring beans within the bootstrapped modules**, not the entire application by default.

Key `@ApplicationModuleTest` settings:

```java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.STANDALONE,
        verifyAutomatically = true,
        webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrdersWebModuleTests {
    // ...
}
```

All values above are **corresponding defaults** in Spring Modulith 1.4, except `@AutoConfigureMockMvc` must be added to get `MockMvc` in this web test model.

`BootstrapMode` changes **which modules enter the context**, whereas `verifyAutomatically` controls **whether structural verification runs automatically in the module test**. They are not two ways of expressing the same thing.

```java
// Variant for testing real catalog implementation:
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
@AutoConfigureMockMvc
class OrdersWithCatalogIntegrationTests {
    // DO NOT use @MockitoBean StockCatalog if wanting to run
    // the real implementation of the catalog module.
}
```

In this example, `orders` has one direct dependency, `catalog`; `DIRECT_DEPENDENCIES` widens bootstrap so `DemoStockCatalog` can be created. The snippet above is a **configuration template**; add test methods and data dependencies when implementing for real.

### Do Not Confuse with `@SpringBootTest`

`@SpringBootTest` tests a Spring Boot application context per selected configuration; by default it can pull in many more modules. `@ApplicationModuleTest` uses Spring Boot's test mechanism too, yet **constrains it via Spring Modulith structure**.

Saying "module integration tests are full application integration tests" is **wrong about scope**. Saying "module integration tests are just unit tests" is **also wrong**, because Spring builds a context and wires many real beans.

## 11. Common Confusion: Automatic Verification and Architecture

`@ApplicationModuleTest` in Spring Modulith 1.4 defaults to:

```java
verifyAutomatically = true
```

This helps catch structural violations supported by Spring Modulith when module tests bootstrap. However, **never remove the standalone architecture quality gate**, since CI might run only `@WebMvcTest` or filter tests by name.

```java
// src/test/java/com/acme/market/ModuleArchitectureTests.java
package com.acme.market;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void allModuleBoundariesAreValid() {
        ApplicationModules.of(MarketApplication.class).verify();
    }
}
```

This test guards the dependency graph (e.g., **no access to another module's internal implementations**, **no dependency cycles**, and compliance with `allowedDependencies` if declared), regardless of which endpoints are called.

**Do not use `@WebMvcTest` or HTTP 200 results to conclude** that `orders` depends only on `catalog`'s public API. Slice tests do not run `verify()`.

### Conversely, `verify()` Does Not Guard Every Layer Rule Either

If a controller in `orders.web` directly calls a repository in `orders.internal`, both classes **still belong to the `orders` module**. `ApplicationModules.verify()` may pass under **cross-module rules**, yet the team wants every controller to go through an application port.

With that policy, use a **dedicated ArchUnit rule** for `orders.web → orders.internal`; do not assign that responsibility to `@WebMvcTest` or default `verify()`.

## 12. Common Pitfalls and How to Recognize Them

| Symptom | Classification | Resolution |
| --- | --- | --- |
| `@WebMvcTest` reports missing `OrderPlacement` | MVC slice doesn't scan services | Add `@MockitoBean OrderPlacement` |
| `@ApplicationModuleTest` reports missing `StockCatalog` | Cross-module dependency in STANDALONE | Add `@MockitoBean StockCatalog` |
| Module test runs yet real service isn't tested | `OrderPlacement` was mocked | Remove internal service mock; keep external API mock |
| Slice test passes yet out-of-stock logic is broken | Real service never ran | Add module integration test for the `false` branch |
| Module context starts yet controller lacks `MockMvc` | MVC test client unconfigured | Use `@AutoConfigureMockMvc` |
| HTTP test returns 401/403 instead of 201 | Security filters block before controller | Supply principal/role/CSRF per policy; don't disable filters arbitrarily |
| `verify()` fails while HTTP passes | Dependency/module rule violated | Fix production imports/APIs/allowed dependencies |
| `DIRECT_DEPENDENCIES` test still uses mocked catalog | Forgot to remove `@MockitoBean StockCatalog` | Remove mock when running real catalog |
| `@WebMvcTest` misses expected `@ControllerAdvice` | Advice absent from slice or filtered out | Check slice scanning/intentional `@Import` |
| Module test cannot see repository/entity | Missing JPA setup/module scan or datasource | Configure DB and entities within scope |
| `@Transactional` test sees row yet commit unknown | Test transaction may wrap `MockMvc` | Test commit/rollback outside test transactions |
| Event test sees `PublishedEvents` yet cross-module listener didn't run | Listener lies outside STANDALONE | Write consumer module test with `Scenario` |

### Short Diagnostic Sequence

1. **Identify the question:** testing HTTP mapping or real intra-module wiring/use cases?
2. **Check the annotation:** `@WebMvcTest` or `@ApplicationModuleTest`?
3. **Check which bean is mocked:** `OrderPlacement` (intra-module) or `StockCatalog` (cross-module)?
4. **Check bootstrapped modules:** `STANDALONE` or expanded dependencies?
5. **Check the assertion:** measuring a pre-stubbed mock response or a real service branch outcome?
6. **Check the architecture gate:** is `ApplicationModules.verify()` in required CI checks?

## 13. What to Choose When Databases, Transactions, and Events Exist?

**Module integration test does not automatically mean database integration test.** The sample above has no repository, so it proves only controller and service collaboration.

In real applications:

| Contract to Protect | Test Choice | Note |
| --- | --- | --- |
| URL, request DTO, validation, response JSON, advice | `@WebMvcTest` | Mock `OrderPlacement` |
| Business service, intra-module wiring via HTTP | `@ApplicationModuleTest` + MockMvc | Keep service real; mock external APIs |
| Persistence/rollback in `orders` | Module test with **real** JPA/repository and test DB | Read DB after request; avoid concluding from `saveAndFlush` |
| Events published by `orders` during HTTP handling | Module test + `PublishedEvents` | Verify payload; publish doesn't prove commit |
| Listeners in `notifications` module | `notifications` module test + `Scenario` | Bootstrap subscriber properly, await event/outcome |
| Real integration of `catalog`'s API too | `DIRECT_DEPENDENCIES` or integration test | Remove `StockCatalog` mock if real bean is the goal |
| Real HTTP server/network filters | `RANDOM_PORT` or full integration test | HTTP client and server use separate threads/transactions |

Example when the implementation **actually emits events**:

```java
// Illustrates an additional assertion; do not apply verbatim
// to the demo DefaultOrderPlacement which does not publish events yet.
@Test
void emitsOrderPlaced(PublishedEvents events) throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42","quantity":2}
                    """))
            .andExpect(status().isCreated());

    assertThat(events.ofType(OrderPlaced.class))
            .hasSize(1);
}
```

This snippet requires production code to **actually have `OrderPlaced` and `ApplicationEventPublisher`**, and the test to run under `@ApplicationModuleTest` with `PublishedEvents` resolution. It only illustrates **extensibility of module testing**, not a test to copy into the event-free sample in section 3.

For security, both `@WebMvcTest` and module web tests can run filters when Spring Security is present; however, **whether the real policy is inside the test context** determines the value of assertions. Never disable `addFilters` by default just to get status 201.

## 14. Test Selection Strategy by Isolation Level

A pragmatic decision flow:

```mermaid
flowchart TD
    Q["What do you want to prove?"] --> A{"Only mapping/validation/advice?"}
    A -->|"Yes"| W["@WebMvcTest + mock application port"]
    A -->|"No"| B{"Need real logic and wiring inside one module?"}
    B -->|"Yes"| M["@ApplicationModuleTest + MockMvc"]
    B -->|"No"| C{"Need real dependent modules?"}
    C -->|"Yes"| D["Deliberate DIRECT/ALL_DEPENDENCIES"]
    C -->|"No"| E["System-wide full integration/end-to-end"]
    M --> F["Mock external module public APIs as needed"]
    W --> G["Still run architecture gate in CI"]
    F --> G
    D --> G
    E --> G
```

From a cost/reliability standpoint:

- **Many narrow slice tests** excel at locking down request, JSON, validation, and MVC error variations.
- **Fewer, well-chosen module integration tests** protect wiring and real application service behavior.
- **Broad integration tests** should target boundaries genuinely needing verification: database engines, brokers, HTTP clients, dependent modules, or authentication providers.
- **Independent architecture tests** must still run, because HTTP tests do not verify the dependency graph.

Do not multiply `@ApplicationModuleTest` classes just so every test is called "integration"; if a test only checks a JSON field, an MVC slice offers better signal and lower cost.

## 15. CI Quality: Run Both Without Unnecessary Duplication

In a JUnit 5-configured project, run the entire suite with Gradle:

```bash
./gradlew test
```

Or Maven Wrapper:

```bash
./mvnw test
```

Example responsibility-separated quality gate:

| Gate | Test Class | Passing Condition |
| --- | --- | --- |
| **Architecture** | `ModuleArchitectureTests` | `ApplicationModules.verify()` reports zero violations |
| **MVC contract** | `OrderControllerSliceTests` | Mapping, validation, JSON, and delegation pass |
| **Module behavior** | `OrdersWebModuleTests` | Real service handles both `stock=true` and `stock=false` properly |
| **Database/event integration** | Dedicated tests when features exist | Commit/rollback/event delivery match contract |

Two key reminders:

1. If CI filters only `*SliceTests`, it can **skip** `OrdersWebModuleTests` and architecture tests. Run required groups as **required checks**, rather than judging only by green test counts.
2. If integration tests/Testcontainers are placed in a separate task/profile, default `test` **is not guaranteed** to run everything. Configure required pipeline steps matching project layout.

**Useful allocation pattern:** test thorough HTTP details in slices; cover representative use cases in module integration (success, business failure, invalid input); place architecture verification in an independent test. You do not need to duplicate the entire JSON validation matrix across both layers unless service collaboration itself is under test.

## 16. Hands-On Exercise: Proving an Observable Difference

**Scenario:** The `orders` module exposes `POST /orders`; the service must consult `catalog` before placing orders. The team currently has a green MVC slice test and wants to know **whether order-placement logic is actually tested**.

**Steps:**

1. Create the `com.acme.market` structure, `orders`, and `catalog` modules from sections 2–4.
2. Run `OrderControllerSliceTests` with `@WebMvcTest(OrderController.class)` and `@MockitoBean OrderPlacement`; verify status 201 and the `place(PlaceOrder("BK-42", 2))` call.
3. Run `OrdersWebModuleTests` with `@ApplicationModuleTest` + `@AutoConfigureMockMvc` and `@MockitoBean StockCatalog`; verify HTTP 201 when catalog returns `true` and 409 when catalog returns `false`.
4. Observe **which bean is mocked** in each class: the slice mocks `OrderPlacement`, while the module test mocks `StockCatalog`. Explain why.
5. On an experimental branch, invert the `if` condition inside `DefaultOrderPlacement` as in section 7. Rerun and observe: **slice passes yet module integration fails**. Restore the correct code.
6. Try removing `@Service` from `DefaultOrderPlacement`; observe the module test fails context startup while the slice can still run. Restore the annotation.
7. In the module test, try mistakenly putting `@MockitoBean OrderPlacement` instead of `StockCatalog`. Explain why that eliminates proof the real service works; then restore it.
8. Add `ModuleArchitectureTests` calling `ApplicationModules.of(MarketApplication.class).verify()`; do not use HTTP tests to bypass this rule.
9. When integrating real catalog, create a **separate test class** using `DIRECT_DEPENDENCIES` and **remove `@MockitoBean StockCatalog`**. Verify results with `DemoStockCatalog`.
10. Wire these groups into CI. If the real project uses persistence, add a module/database test measuring state **after the request**, rather than inferring from HTTP 201.

**Completion criteria:** You can distinguish them by **identifying which classes actually execute**, not just by annotation names. You have both slice tests and module tests on the same endpoint, a mutation making them disagree, and an architecture gate kept active in CI.

## 17. Self-Check Questions

1. In `@WebMvcTest(OrderController.class)`, why is `@MockitoBean OrderPlacement` usually needed?
2. In `@ApplicationModuleTest(STANDALONE)`, why do you need `@MockitoBean StockCatalog` while **not** mocking `OrderPlacement`?
3. How does the same `status().isCreated()` assertion carry different meaning across the two tests?
4. When the service's stock-check condition is inverted, why can the MVC slice still pass?
5. Does `@ApplicationModuleTest` auto-create `MockMvc` like `@WebMvcTest`?
6. What are the default `mode`, `webEnvironment`, and `verifyAutomatically` values for `@ApplicationModuleTest` in Spring Modulith 1.4?
7. Does `@ApplicationModuleTest` mean testing the entire application and every other module?
8. If you switch to `DIRECT_DEPENDENCIES` while keeping `@MockitoBean StockCatalog`, have you tested real `catalog`?
9. Why can't HTTP tests replace `ApplicationModules.verify()`?
10. If a controller in the same module directly calls `orders.internal`, what additional team rule layer may be needed?
11. When tests use a real database, what must you do to prove data committed instead of relying solely on HTTP 201?
12. Why can a pipeline running only `*SliceTests` create a false sense of safety?

## Summary

**Web slice** and **module integration tests** differ primarily in **the boundary of real beans executed**. With `@WebMvcTest`, Spring bootstraps only the MVC slice; `OrderController` is real while `OrderPlacement` is mocked to test mapping, validation, responses, and delegation. With `@ApplicationModuleTest(STANDALONE)` combined with `@AutoConfigureMockMvc`, both the controller and `DefaultOrderPlacement` run for real inside `orders`, while `catalog`'s `StockCatalog` is mocked at the **public API boundary**. Consequently, module tests catch business and wiring bugs that slice tests intentionally omit. Still, they **do not run the entire system by default**, and cross-module mocks still require matching integration tests when appropriate. In CI, keep **MVC contract tests, module behavior tests, and `ApplicationModules.verify()`**, along with database/event tests whenever use cases have real side effects.

### References

- [Spring Boot 3.5 — Testing Spring Boot Applications / Auto-configured Spring MVC Tests](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
- [Spring Boot 3.5 — `@WebMvcTest` API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/web/servlet/WebMvcTest.html)
- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — `@ApplicationModuleTest` API](https://docs.spring.io/spring-modulith/docs/1.4.0/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith 1.4 — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/1.4/verification.html)
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [Spring Framework 6.2 — `@MockitoBean` and `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-mockitobean.html)
