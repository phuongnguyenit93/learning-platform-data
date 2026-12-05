# Testing Modules with Web Adapters Using the Appropriate Bootstrap Mode

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish testing an application module's **web adapter** from MVC slice testing and full-system HTTP testing.
2. Configure `@ApplicationModuleTest` for a module containing a `@RestController` using `webEnvironment = MOCK` and `@AutoConfigureMockMvc`.
3. Choose `BootstrapMode.STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES` for the right purpose, avoiding bootstrapping the entire application just to test a single endpoint.
4. Use `@MockitoBean` to replace a bean from another module, testing HTTP status codes, JSON, validation, and business error mapping.
5. Diagnose context initialization errors, missing `MockMvc`, Spring Security errors, data issues, and cross-module dependencies.
6. Combine web module testing with `ApplicationModules.verify()`, `@ApplicationModuleTest`, event/database tests, and CI quality gates.

This lesson belongs to the **Web module testing** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** track: building skills to verify architectural boundaries with `ApplicationModules`, dependency rules, and module, event, database, and integration test layers. The focus of this lesson is **choosing an appropriate bootstrap scope for modules with web adapters**, rather than equating an HTTP test with running the entire system.

> **Example version scope:** The Java code below illustrates Spring Boot **3.4–3.5**, Spring Modulith **1.3–1.4**, JUnit 5, and Spring MVC. In Spring Boot 4, some MVC test annotation packages have changed; use imports matching your actual Boot version. `@MockitoBean` is a Spring Framework 6.2+ / Spring Boot 3.4+ API; for older projects, check the supported mock API instead of copying imports verbatim.

## 1. Where Does a Web Adapter Live in an Application Module?

Suppose the `com.example.shop` application has two business modules: `orders` and `catalog`. The `orders` module receives HTTP requests, executes ordering rules, and calls a public contract of `catalog` to check product availability.

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── catalog/
│   └── CatalogLookup.java                <- public API of catalog
└── orders/
    ├── OrderManagement.java              <- public API of orders
    ├── internal/
    │   ├── OrderService.java             <- business service
    │   └── ProductUnavailableException.java
    └── web/
        ├── OrderController.java          <- web adapter
        └── OrderExceptionHandler.java    <- HTTP error mapping

src/test/java/com/example/shop/orders/
└── OrdersWebModuleTests.java
```

In this structure:

- `orders` is **an application module** detected as a direct subpackage of `com.example.shop`.
- `orders.web` is a **subpackage of orders**, not an independent module.
- `OrderController` translates HTTP/JSON into calls to `OrderManagement`; business processing resides in `OrderService`.
- `catalog.CatalogLookup` is a contract **outside the orders module**. With `STANDALONE` bootstrap, the implementation bean in `catalog` is not automatically pulled into the test context.

```mermaid
flowchart LR
    H["HTTP client"] --> C["orders.web<br/>OrderController"]
    subgraph O["module orders"]
      C --> S["internal<br/>OrderService"]
      E["web<br/>OrderExceptionHandler"]
    end
    S -->|"CatalogLookup"| K["module catalog"]
```

The goal of a web module test is to verify the **HTTP → controller → service within the module** flow with real Spring MVC, while explicitly deciding **whether external modules are mocked or run for real**. It differs from a unit test that only calls controller methods directly and from an end-to-end test that runs all modules, databases, and external systems.

## 2. How Does `@ApplicationModuleTest` Change Bootstrapping?

Spring Modulith provides `org.springframework.modulith.test.ApplicationModuleTest`. This annotation is built on top of `@SpringBootTest`, but restricts Spring context initialization to the test class's application module.

By default, the test:

```java
@ApplicationModuleTest
class OrdersWebModuleTests {
}
```

has two characteristics:

1. **`BootstrapMode.STANDALONE`**: initializes only the beans residing in the module under test, alongside the framework components needed for the context.
2. **`webEnvironment = SpringBootTest.WebEnvironment.MOCK`**: creates a mock web application context when the application uses a suitable web stack; **it does not open a real HTTP port**.

Spring Modulith also adjusts component scanning scope and packages related to auto-configuration/entity scanning so the test focuses on the module. Some foundational auto-configurations still participate; therefore, "STANDALONE" does not mean only plain Java objects exist, nor does it guarantee the test needs no database if the module itself has repositories requiring one.

### Three Bootstrap Modes

| `BootstrapMode` | Modules Bootstrapped | When to Choose? |
| --- | --- | --- |
| `STANDALONE` *(default)* | The test class's module | Testing the module's web adapter and services, mocking cross-module dependencies |
| `DIRECT_DEPENDENCIES` | The current module and modules it depends on **directly** | Needing to test real collaboration with adjacent modules |
| `ALL_DEPENDENCIES` | The current module and the entire outgoing dependency tree, including transitive ones | Needing to integrate multiple upstream modules of the module under test |

**No mode means "run all modules of the application."** Modules outside the test module's dependency tree will not be automatically selected just because they coexist in the project.

In the `orders → catalog` example, `STANDALONE` does not initialize the `CatalogLookup` implementation bean in `catalog`; `DIRECT_DEPENDENCIES` can include `catalog`. `ALL_DEPENDENCIES` only differs further if `catalog` itself depends on other modules.

## 3. Preparing the Project and Java Contracts

Place `ShopApplication` in the root package:

```java
// src/main/java/com/example/shop/ShopApplication.java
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

Basic dependencies, illustrated for Gradle Groovy DSL when the project already manages Spring Modulith versions via a BOM:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

This example uses Spring MVC/Servlet. If the application uses pure Spring WebFlux or Spring Boot 4, select the corresponding starters, imports, and testing tools. A dependency snippet alone is **not enough** to determine compatible versions; use a BOM/parent matching the running Spring Boot version.

### The `catalog` Module API

```java
// src/main/java/com/example/shop/catalog/CatalogLookup.java
package com.example.shop.catalog;

public interface CatalogLookup {
    boolean available(String sku);
}
```

In the `STANDALONE` testing phase, we only need this **contract type** on the classpath, without initializing `catalog`'s real service or repository.

### API and Service in the `orders` Module

```java
// src/main/java/com/example/shop/orders/OrderManagement.java
package com.example.shop.orders;

public interface OrderManagement {
    String place(String sku);
}
```

```java
// src/main/java/com/example/shop/orders/internal/ProductUnavailableException.java
package com.example.shop.orders.internal;

public class ProductUnavailableException extends RuntimeException {

    public ProductUnavailableException(String sku) {
        super("Product unavailable: " + sku);
    }
}
```

```java
// src/main/java/com/example/shop/orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.catalog.CatalogLookup;
import com.example.shop.orders.OrderManagement;
import org.springframework.stereotype.Service;

@Service
class OrderService implements OrderManagement {

    private final CatalogLookup catalog;

    OrderService(CatalogLookup catalog) {
        this.catalog = catalog;
    }

    @Override
    public String place(String sku) {
        if (!catalog.available(sku)) {
            throw new ProductUnavailableException(sku);
        }
        return "ord-" + sku;
    }
}
```

`OrderService` implements `orders`'s own `OrderManagement` contract and uses another module's public API `CatalogLookup`. Generating a fixed ID from the SKU is only to make the test easy to observe; real systems typically have repositories, generated IDs, and transactions that require integration-level testing.

## 4. Creating the Web Adapter and Error Mapping

```java
// src/main/java/com/example/shop/orders/web/OrderController.java
package com.example.shop.orders.web;

import com.example.shop.orders.OrderManagement;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderManagement orders;

    OrderController(OrderManagement orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<CreatedOrder> create(
            @Valid @RequestBody NewOrder request) {

        String id = orders.place(request.sku());

        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new CreatedOrder(id));
    }

    public record NewOrder(@NotBlank String sku) {}
    public record CreatedOrder(String orderId) {}
}
```

`@Valid` combined with `@NotBlank` requires a Bean Validation provider to be present; in Spring Boot 3, `spring-boot-starter-validation` is the usual choice. Without the proper dependency, a test expecting HTTP 400 for a blank SKU may not behave as intended.

Define how business errors map to HTTP 409:

```java
// src/main/java/com/example/shop/orders/web/OrderExceptionHandler.java
package com.example.shop.orders.web;

import java.util.Map;
import com.example.shop.orders.internal.ProductUnavailableException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OrderExceptionHandler {

    @ExceptionHandler(ProductUnavailableException.class)
    ResponseEntity<Map<String, String>> handleUnavailable(
            ProductUnavailableException exception) {

        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(Map.of("error", "PRODUCT_UNAVAILABLE"));
    }
}
```

The types `OrderController`, `OrderExceptionHandler`, and `OrderService` all belong to the `orders` module, even though they reside in different subpackages. There is no need to turn `orders.web` into a separate module to test `orders`'s web adapter.

## 5. Testing HTTP with `@ApplicationModuleTest` and `MockMvc`

Place the test **under the `orders` module package** so Spring Modulith knows which module to bootstrap:

```java
// src/test/java/com/example/shop/orders/OrdersWebModuleTests.java
package com.example.shop.orders;

import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.example.shop.catalog.CatalogLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrdersWebModuleTests {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    CatalogLookup catalog;

    @Test
    void createsOrderThroughHttpAdapter() throws Exception {
        given(catalog.available("book-42")).willReturn(true);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"sku":"book-42"}
                        """))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.orderId")
                        .value("ord-book-42"));

        then(catalog).should().available("book-42");
    }
}
```

**What actually happens?**

1. `@ApplicationModuleTest` creates a Spring test context scoped to the `orders` module; `STANDALONE` is used because `mode` is not specified.
2. `webEnvironment = MOCK` uses a mock web environment without opening a TCP port.
3. `@AutoConfigureMockMvc` provides the `MockMvc` bean, allowing requests to be dispatched through Spring MVC's `DispatcherServlet`, message converters, and configured MVC components.
4. `@MockitoBean CatalogLookup` creates a mock replacing the real bean in the `catalog` module. As a result, `OrderService` still gets its required dependency even though `catalog` is not bootstrapped.
5. The test goes through **`orders`'s real controller and service**; it does not simply call `OrderController.create(...)` directly like a plain unit test.

`@AutoConfigureMockMvc` is a **necessary addition** for the `MockMvc` example in Spring Boot 3. In Boot 4, this annotation's import changes (for example, to `org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc`), but the idea of module bootstrapping and mock MVC configuration remains the same.

> `@ApplicationModuleTest(webEnvironment = MOCK)` **does not mean `MockMvc` automatically appears**. `webEnvironment` chooses the type of web environment; `@AutoConfigureMockMvc` takes care of configuring the HTTP test object in that environment.

## 6. Testing Validation and Error Mapping

A web adapter does not just return 201 for valid cases. With the same `OrdersWebModuleTests` configuration, add:

```java
@Test
void rejectsBlankSkuBeforeCallingBusinessService() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":""}
                    """))
            .andExpect(status().isBadRequest());

    then(catalog).shouldHaveNoInteractions();
}

@Test
void mapsUnavailableProductToConflict() throws Exception {
    given(catalog.available("missing")).willReturn(false);

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"missing"}
                    """))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.error")
                    .value("PRODUCT_UNAVAILABLE"));

    then(catalog).should().available("missing");
}
```

The two tests above are **additional methods in the same `OrdersWebModuleTests` class** from section 5, so they use the `mvc` and `catalog` fields declared there.

Different assertion groups serve different purposes:

| Check | Purpose | What Is Running for Real? |
| --- | --- | --- |
| 201 + `$.orderId` | HTTP status, JSON response, route, service delegation | MVC + `orders` controller + service |
| 400 for `sku=""` | JSON binding and Bean Validation | MVC validation, no need to call catalog |
| 409 + error code | Mapping business exception to HTTP contract | Service + `@RestControllerAdvice` |
| Mockito `should()` | Confirming calls across the external module dependency port | Mock replacing `catalog`'s implementation |

If the application has **Spring Security**, requests also pass through the filter chain. When an endpoint requires authentication, the test must prepare user/authorities and CSRF tokens according to the security policy (typically via `spring-security-test`). You should not default to `@AutoConfigureMockMvc(addFilters = false)` just to make tests pass, as doing so bypasses an important part of the web contract.

## 7. Choosing Bootstrap Mode Instead of Expanding Reflexively

Suppose `orders` directly depends on `catalog`, and `catalog` in turn depends on `pricing`:

```mermaid
flowchart LR
    O["orders<br/>web adapter"] --> C["catalog"]
    C --> P["pricing"]
```

| Test Goal | Recommended Mode | How to Handle Dependencies |
| --- | --- | --- |
| Verify request/response, validation, error mapping of orders | `STANDALONE` | Mock `CatalogLookup` |
| Verify orders genuinely interacts with catalog's API and beans | `DIRECT_DEPENDENCIES` | Use catalog's implementation and configuration; mock external parts if needed |
| Verify a dependency flow including `pricing` further upstream | `ALL_DEPENDENCIES` | Initialize the dependent module chain, prepare real resources |

Example expanding to direct dependencies:

```java
import static org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES;

@ApplicationModuleTest(
        mode = DIRECT_DEPENDENCIES,
        webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrdersWithCatalogTests {
    // Test when wanting to use the real CatalogLookup bean
}
```

In this option, there must be a **real `CatalogLookup` implementation bean** belonging to `catalog` and configuration for required resources. If `catalog` lacks an implementation or needs an unconfigured database, the test still fails. Choosing `DIRECT_DEPENDENCIES` does not automatically create missing beans.

If you want to include the entire chain:

```java
import static org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode.ALL_DEPENDENCIES;

@ApplicationModuleTest(
        mode = ALL_DEPENDENCIES,
        webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrdersUpstreamIntegrationTests {
    // Test orders module together with transitive dependencies
}
```

**Do not use `ALL_DEPENDENCIES` as a fix-all for every missing-bean error.** Tests will become poorly isolated, run slowly, and may pull in JPA, brokers, and external systems. When the goal is only `orders`'s HTTP contract, mocking external module contracts is usually clearer and more stable.

### When to Use `extraIncludes`?

`@ApplicationModuleTest` supports `extraIncludes = {"module-name"}` to add modules outside the selected mode's scope. This is an **intentional choice**, not a substitute for purposeful dependency design:

```java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.STANDALONE,
        extraIncludes = "catalog"
)
class OrdersIncludingCatalogTests {
}
```

If you have to use `extraIncludes` too often, review your module boundaries or how tests are depending on implementations of multiple modules. For web adapters, keep tests minimal and only include modules required for the stated integration goal.

## 8. Testing Outside the Module Package: Specifying Module and Application Class

Spring Modulith usually infers the module to run from **the test class's package**. Placing `OrdersWebModuleTests` in `com.example.shop.orders` (or a subpackage of it) requires the least configuration.

If organizing tests in a shared test package outside the modules, Spring Modulith **1.3+** supports explicit declaration:

```java
// src/test/java/com/example/shop/testing/OrdersHttpContractTests.java
package com.example.shop.testing;

import com.example.shop.ShopApplication;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
        module = "orders",
        classes = ShopApplication.class
)
@AutoConfigureMockMvc
class OrdersHttpContractTests {
    // MockMvc/MockitoBean and @Test methods can be placed here
}
```

`module = "orders"` is the **logical identifier** discovered by `ApplicationModules`; it is not the class name `OrderController`. `classes` helps locate the main Spring Boot class when the test's location is not enough to infer configuration.

For projects with a custom module naming strategy, print the list of `getIdentifier()` values before hardcoding a `module` string.

## 9. Why Not Just Use `@WebMvcTest`?

`@WebMvcTest`, `@ApplicationModuleTest`, and `@SpringBootTest` have different goals:

| Criterion | `@WebMvcTest` | `@ApplicationModuleTest` + `@AutoConfigureMockMvc` | Full-Application `@SpringBootTest` |
| --- | --- | --- | --- |
| Unit under test | MVC slice: controller and MVC infrastructure | Application module with web adapter and beans in the module | The entire application as configured |
| Business services in module | Usually mocked/imported explicitly | Can be initialized for real if within module scope | Usually initialized for real |
| Other module dependencies | Mock required beans | Mock or choose bootstrap mode | Usually initialized per application config |
| Ability to spot intra-module wiring errors | Limited to MVC slice | Well-suited for catching intra-module wiring | Broadest, but costly |
| Ability to test HTTP without opening a port | Yes, with MockMvc | Yes, with `webEnvironment = MOCK` and MockMvc | Yes, if using MOCK and MockMvc config |

Example specifically for an MVC slice:

```java
// Test placed in com.example.shop.orders.web to access OrderController
package com.example.shop.orders.web;

import com.example.shop.orders.OrderManagement;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(controllers = OrderController.class)
class OrderControllerSliceTests {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OrderManagement orders;
}
```

In `@WebMvcTest`, `OrderManagement` is mocked, so the test **does not go through the real `OrderService`**. This is a great choice for HTTP serialization, validation, and mapping when you want a narrow test. With `@ApplicationModuleTest`, you want to test the HTTP adapter collaborating with real components **inside the same module**.

**Do not put both `@WebMvcTest` and `@ApplicationModuleTest` on the same class** expecting the framework to merge the two bootstrap mechanisms. They use different test context setups (`@WebMvcTest` is a slice, `@ApplicationModuleTest` is based on `@SpringBootTest`); pick one strategy per test class.

## 10. When Do You Need `webEnvironment = RANDOM_PORT`?

If the requirement is to test a **real HTTP port**, server configuration, or filters/serialization in an embedded server environment, you can use:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrdersHttpServerTests {
    // Use a supported HTTP client to send requests to the random port
}
```

This is still a module-scoped test in Spring Modulith, but it **starts an embedded server** on a random port. An appropriate HTTP client might be `TestRestTemplate` in Spring Boot versions that support it, or the newer HTTP test client for that version.

Notes:

- `RANDOM_PORT` does not automatically turn the test into a full-system end-to-end test; bootstrap mode still decides which modules are initialized.
- Cross-module dependencies must still be mocked or intentionally bootstrapped.
- Testing transactions over real HTTP can differ from tests running transactions directly on the test thread; do not assume a `@Transactional` on the test will roll back operations executed on the server thread.
- When you only need to verify controller mapping, JSON, and HTTP status, **`MOCK + MockMvc` is usually preferable** since no real network port is needed.

If the module uses **WebFlux** instead of Spring MVC, choose `WebTestClient` and the auto-configuration matching your Spring Boot version; do not copy `MockMvc` from the Servlet stack over to the reactive stack.

## 11. Diagnosing Bootstrap and Web Test Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `NoSuchBeanDefinitionException: CatalogLookup` | `STANDALONE` test does not bootstrap the `catalog` module | Use `@MockitoBean CatalogLookup`, or deliberately choose `DIRECT_DEPENDENCIES` |
| Cannot inject `MockMvc` | `MOCK` web context exists, but MockMvc is not configured | Add `@AutoConfigureMockMvc`, check web/test starters |
| POST returns 404 | Controller is not in the bootstrapped module, wrong mapping, or wrong test package | Verify package/module, URL, and MVC configuration |
| Test expects 201 but returns 401/403 | Spring Security filter chain, authentication, or CSRF | Use test users and CSRF matching policy; do not disable filters arbitrarily |
| Blank SKU does not return 400 | Missing Bean Validation provider, missing `@Valid`/`@NotBlank` | Check validation starter and DTO annotations |
| Returns 500 instead of 409 | `@RestControllerAdvice` not scanned or exception differs from expected | Ensure advice is within module scope and handles the exact exception type |
| Test runs slowly, needs database and broker | Mode too broad or module itself uses JPA/broker | Narrow the mode, mock boundaries appropriately, provide Testcontainers if testing real integration |
| Module test bootstraps the wrong module | Test class placed in the wrong package or uses wrong ID | Place test under module package, or declare `module`/`classes` |
| Context is valid, but request skips service | Used `@WebMvcTest` and mocked internal service | Switch to module test if real intra-module wiring is the goal |
| `verifyAutomatically` reports boundary error | Invalid static dependency, not just a web context issue | Fix cross-module imports/APIs; do not rush to disable verification |

### Reading Bootstrap Logs to Confirm Scope

When investigating, enable DEBUG logging for Spring Modulith in tests:

```properties
logging.level.org.springframework.modulith=DEBUG
```

The logs confirm **which module is running** and which additional modules are bootstrapped. This is especially useful when a test is accidentally placed in the root application package instead of under `orders`, or when increasing the mode pulls in unnecessary modules.

### Do Not Disable Auto-Verification to "Fix" Errors

`@ApplicationModuleTest` has the `verifyAutomatically` attribute (default **`true`**). If model construction detects an invalid dependency, an unsafe workaround is changing it to:

```java
@ApplicationModuleTest(verifyAutomatically = false)
class TemporaryTest {
}
```

This setting should only be used when there is a clear verification reason and a standalone `ApplicationModules.verify()` test controlling the risk. It **does not make an invalid dependency valid**. The quality of a web module test depends on the model accurately reflecting agreed-upon boundaries.

## 12. Combining Web Tests with Architecture, Events, and Database

A web adapter is the **entry point** of a module, not the entire system. A balanced test suite can include:

| Test Layer | Question to Answer | Example |
| --- | --- | --- |
| `ApplicationModules.verify()` | Do cross-module dependencies violate boundaries? | Does `orders` sneakily call `catalog.internal`? |
| `@WebMvcTest` | Does the HTTP adapter handle request/response correctly? | JSON, path, validation |
| `@ApplicationModuleTest` + MockMvc | Does the web adapter collaborate properly with internal module beans? | POST → `OrderService` → mock `CatalogLookup` |
| `@ApplicationModuleTest` with real dependencies | Does the module collaborate properly with selected upstream modules? | `orders` using real `catalog` |
| Event tests | Was the event published and handled properly by listeners? | `OrderPlaced` recorded |
| Database/integration tests | Are transactions, repositories, and connections right? | Save order and read it back from DB |

For an independent architecture quality gate:

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifyModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

For real order flows backed by a database, besides mocked HTTP tests, add repository/transaction tests with an appropriate test DB (e.g., Testcontainers). For business logic publishing `OrderPlaced`, add module/integration tests proving the event is published and consumed as expected; **an HTTP 201 alone does not prove the transaction committed or listeners ran**.

### Organizing CI Execution

In a Gradle project already configured with JUnit 5 and appropriate dependencies:

```bash
./gradlew test
```

Or Maven:

```bash
./mvnw test
```

Include web module tests, architecture verification, and required integration tests in the pipeline. If tests are split into multiple tasks or profiles, ensure CI actually runs every needed group; a standalone `test` command only runs tests configured by the build tool for that task.

Monitor execution time and failures by group: if a simple HTTP contract test forces many external systems to start, recheck the bootstrap mode before accepting the added cost.

## 13. Hands-On Exercise

**Scenario:** The team wants to ensure the `POST /orders` endpoint works properly, without having to start a real database and the `catalog` module on every controller change.

**Tasks:**

1. Create two modules `orders`, `catalog`, and the `ShopApplication` class following the structure in section 1.
2. Write `CatalogLookup`, `OrderManagement`, `OrderService`, `OrderController`, and `OrderExceptionHandler` as shown in the examples. Ensure tests have the appropriate MVC, validation, and Spring Modulith dependencies.
3. Place `OrdersWebModuleTests` under `com.example.shop.orders`, annotated with `@ApplicationModuleTest(webEnvironment = MOCK)` and `@AutoConfigureMockMvc`.
4. Start **without `@MockitoBean CatalogLookup`** to observe the missing cross-module dependency bean error in `STANDALONE`; then add the mock and rerun.
5. Write tests returning HTTP 201 for a valid SKU, 400 for a blank SKU, and 409 when the product is unavailable; verify the JSON and mock invocations.
6. Enable `org.springframework.modulith=DEBUG` logging, record which module is bootstrapped, and explain why `catalog` did not run in step 5.
7. Create a real `CatalogLookup` implementation in the `catalog` module, try `DIRECT_DEPENDENCIES` on a practice branch and remove the mock; explain the change in scope and the beans that become required.
8. Compare a `@WebMvcTest(OrderController.class)` test mocking `OrderManagement` against an `@ApplicationModuleTest` using the real `OrderService`.
9. Write `ApplicationModules.of(ShopApplication.class).verify()` in an architecture test; add event/database tests if the real ordering flow uses them.

**Completion criteria:** You can explain why `MOCK` does not automatically imply `MockMvc` is available, when `@MockitoBean` is needed, how the three bootstrap modes differ, and why web module tests do not replace database, event, or end-to-end testing.

## 14. Self-Check Questions

1. By default, which modules does `@ApplicationModuleTest` bootstrap and what `webEnvironment` does it use?
2. Why is `@AutoConfigureMockMvc` needed in the example even though `webEnvironment = MOCK` is set?
3. In `STANDALONE`, what happens when `OrderService` requires a `CatalogLookup` bean implemented in the `catalog` module?
4. When should external modules be mocked, and when should `DIRECT_DEPENDENCIES` be used?
5. Why is `ALL_DEPENDENCIES` not implicitly equivalent to starting the entire application?
6. How does `@WebMvcTest` differ from `@ApplicationModuleTest` in terms of the beans verified by the test?
7. What changes when choosing `RANDOM_PORT` instead of `MOCK`?
8. If POST returns 403 in a project with Spring Security, why shouldn't you disable all filters just to make the test pass?
9. Does HTTP 201 prove that events were consumed and the transaction committed? What test types would you add?

## Summary

For modules with web adapters, **bootstrapping the right scope matters more than bootstrapping broadly**. Use `@ApplicationModuleTest` with `webEnvironment = MOCK` and `@AutoConfigureMockMvc` to test HTTP through the module's controller and internal beans without opening a real server. Keep `STANDALONE` when isolating a module and mocking external APIs with `@MockitoBean`; only use `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` when the goal genuinely requires integrating upstream modules. `@WebMvcTest` fits narrow MVC slices, while `RANDOM_PORT` is for HTTP testing through a real server. Combine `ApplicationModules.verify()`, web tests, `@ApplicationModuleTest`, event tests, database tests, and integration tests in CI to prevent both **invalid dependencies** and **behavioral regressions**.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — ApplicationModuleTest API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith — BootstrapMode API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.BootstrapMode.html)
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
