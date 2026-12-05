# Verifying Endpoints Belong to the Target Module

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **which application module a controller belongs to** from **whether an endpoint is registered in the Spring MVC test context**.
2. Use `ApplicationModules.getModuleByType(...)` and `getModuleForPackage(...)` to determine controller ownership.
3. Use `@ApplicationModuleTest` in `STANDALONE` mode combined with `@AutoConfigureMockMvc` to test only the target module's web adapter.
4. Test HTTP requests to endpoints **allowed to be present** and endpoints **not allowed to be present** in the context.
5. Inspect `RequestMappingHandlerMapping.getHandlerMethods()` to verify **the actual registered HTTP method, path, and controller**.
6. Build an assertion iterating over every controller in the application namespace, ensuring all of them are owned by the module under test.
7. Understand pitfalls that lead to false conclusions: HTTP 404 from routing vs. data, Spring Security 401/403, `@Import`, `extraIncludes`, nested modules, Actuator, and non-MVC handlers.
8. Integrate endpoint scope checks into CI, combining `ApplicationModules.verify()`, `@ApplicationModuleTest`, event tests, and database tests.

This lesson belongs to the **Web module testing** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The track objective is to protect Spring Modulith architectural boundaries and verify module behavior via JUnit, module tests, events, databases, and integration tests. The focus of this lesson is **proving that the web test context exposes only the expected application endpoints**, not merely proving that a single request returns the right HTTP status code.

> **Illustrative environment:** Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4, Spring MVC, Java 17+, JUnit 5. In Spring Boot 4, some MVC test configuration annotation packages have changed; in actual implementation, consult the Javadoc for the exact version in use.

## 1. Three Distinct Questions About an Endpoint

Suppose the system has:

- An `orders` module exposing an order business API and having an endpoint `GET /orders/{id}`.
- A `catalog` module managing the catalog and having an endpoint `GET /catalog/products`.

When testing `orders` in isolation, distinguish:

| Question | Where to Find the Answer | Example Result |
| --- | --- | --- |
| **Which module owns the controller?** | `ApplicationModules` | `OrderController → orders`, `CatalogController → catalog` |
| **Which mappings did the controller register in the test context?** | `RequestMappingHandlerMapping` | `GET /orders/{id} → OrderController` |
| **What does sending a real request through the web test layer return?** | `MockMvc` | `GET /orders/order-100 → 200` |

These three checks complement one another but are not equivalent:

- A class located in the `orders` module is **not automatically a Spring-instantiated controller**: it might lack `@RestController`, lie outside component scanning, or have no handler methods.
- A controller registered by Spring **does not necessarily belong to the module you intend to test**: `@Import`, out-of-scope scan configs, or expanded bootstrapping can pull in another module's controller.
- HTTP **404 is not enough to prove an endpoint has no mapping**: a route may be registered yet return 404 because business data was not found.

```mermaid
flowchart TB
    A["Java class: CatalogController"] --> B["ApplicationModules<br/>Owner = catalog"]
    A --> C{"Is it bootstrapped<br/>in orders test?"}
    C -->|"Yes"| D["RequestMappingHandlerMapping<br/>has /catalog/products"]
    C -->|"No"| E["No such mapping"]
    D --> F["MockMvc can call endpoint"]
    E --> G["Out-of-scope request<br/>finds no route"]
```

Therefore, the goal is not simply counting URLs. We need to verify **the correctness of the route → controller → module relationship**.

## 2. Building a Sample App with Two Web Adapters

Package structure:

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── orders/                                <- orders module
│   ├── OrderLookup.java
│   ├── OrderSummary.java
│   ├── internal/
│   │   └── InMemoryOrderLookup.java
│   └── web/
│       └── OrderController.java           <- GET /orders/{id}
└── catalog/                               <- catalog module
    └── web/
        └── CatalogController.java         <- GET /catalog/products

src/test/java/com/acme/shop/
├── orders/
│   └── OrdersEndpointScopeTests.java
└── ModuleArchitectureTests.java
```

Application scan entry point:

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

In the default model, `orders` and `catalog` are two sibling modules. Packages `orders.web` and `orders.internal` belong to `orders`, while `catalog.web` belongs to `catalog`.

### `orders` Contracts and Service

```java
// src/main/java/com/acme/shop/orders/OrderSummary.java
package com.acme.shop.orders;

public record OrderSummary(String id, String status) {}
```

```java
// src/main/java/com/acme/shop/orders/OrderLookup.java
package com.acme.shop.orders;

import java.util.Optional;

public interface OrderLookup {
    Optional<OrderSummary> findById(String id);
}
```

```java
// src/main/java/com/acme/shop/orders/internal/InMemoryOrderLookup.java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderLookup;
import com.acme.shop.orders.OrderSummary;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
class InMemoryOrderLookup implements OrderLookup {

    @Override
    public Optional<OrderSummary> findById(String id) {
        return "order-100".equals(id)
                ? Optional.of(new OrderSummary(id, "PLACED"))
                : Optional.empty();
    }
}
```

The example uses in-memory data so **no database needs to be bootstrapped**. This is only illustrative data for the endpoint verification exercise, not a production repository implementation.

### `orders` Module Controller

```java
// src/main/java/com/acme/shop/orders/web/OrderController.java
package com.acme.shop.orders.web;

import com.acme.shop.orders.OrderLookup;
import com.acme.shop.orders.OrderSummary;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderLookup orders;

    public OrderController(OrderLookup orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderSummary> find(
            @PathVariable String id) {
        return ResponseEntity.of(orders.findById(id));
    }
}
```

Here `ResponseEntity.of(Optional)` returns **200** with JSON when the order is found, or **404** on `Optional.empty()`. That is, the same `GET /orders/{id}` mapping can produce two different statuses depending on data.

### `catalog` Module Controller

```java
// src/main/java/com/acme/shop/catalog/web/CatalogController.java
package com.acme.shop.catalog.web;

import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/catalog")
public class CatalogController {

    @GetMapping("/products")
    public List<String> products() {
        return List.of("book-42", "book-99");
    }
}
```

The `GET /catalog/products` endpoint exists in the application codebase, yet **is outside the HTTP scope that should be loaded into an isolated `orders` test context**.

```mermaid
flowchart LR
    T["OrdersEndpointScopeTests<br/>STANDALONE"] --> O["orders<br/>OrderController"]
    T -.->|"not bootstrapped"| C["catalog<br/>CatalogController"]
    O --> L["orders.internal<br/>InMemoryOrderLookup"]
```

## 3. Confirming Controller Ownership in the Static Model

Before testing Spring MVC, prove that `ApplicationModules` understands the packages containing the controllers.

```java
// src/test/java/com/acme/shop/ModuleOwnerContractTests.java
package com.acme.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.acme.shop.catalog.web.CatalogController;
import com.acme.shop.orders.web.OrderController;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleOwnerContractTests {

    @Test
    void controllersBelongToExpectedModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertEquals("orders", modules
                .getModuleByType(OrderController.class)
                .orElseThrow()
                .getIdentifier().toString());

        assertEquals("catalog", modules
                .getModuleByType(CatalogController.class)
                .orElseThrow()
                .getIdentifier().toString());

        assertEquals("orders", modules
                .getModuleForPackage("com.acme.shop.orders.web")
                .orElseThrow()
                .getIdentifier().toString());
    }
}
```

`getModuleByType(...)` identifies the module owning a **Java type**, whereas `getModuleForPackage(...)` queries **package** ownership. Both are static-model operations: the test does not yet know whether Spring scans the controller and creates mappings.

**Do not conclude ownership solely from a package named `web`.** If the application configures nested application modules or a custom detection strategy, a package `orders.web` might be assigned to a different boundary than expected. In that case, read the ID returned by the model rather than inferring with `startsWith("orders")`.

## 4. Bootstrapping Only `orders` with `@ApplicationModuleTest`

Place the test class **in the target module's package**, e.g., `com.acme.shop.orders`:

```java
// src/test/java/com/acme/shop/orders/OrdersEndpointScopeTests.java
package com.acme.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.servlet.mvc.method.annotation
        .RequestMappingHandlerMapping;

import static org.springframework.modulith.test
        .ApplicationModuleTest.BootstrapMode.STANDALONE;

@ApplicationModuleTest(
        mode = STANDALONE,
        webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrdersEndpointScopeTests {

    @Autowired
    MockMvc mvc;

    @Autowired
    RequestMappingHandlerMapping mappings;

    // @Test methods are added in the following sections.
}
```

**Mechanism:**

- `@ApplicationModuleTest` identifies the module containing the test class's package. Default `STANDALONE` bootstraps **the `orders` module**, without automatically adding `catalog`.
- `WebEnvironment.MOCK` creates a mock Servlet web context without opening a real HTTP server.
- `@AutoConfigureMockMvc` creates `MockMvc` to dispatch requests through Spring MVC's `DispatcherServlet`.
- `RequestMappingHandlerMapping` is the registry of MVC handler methods **actually registered in the test context**.

Even with restricted bootstrapping, some infrastructure mappings such as default error handling may still appear depending on Spring Boot configuration. We will **filter controllers belonging to the application namespace**, rather than requiring the registry to contain only one entry.

**Version note:** `org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc` is the Spring Boot 3.x import; starting with Spring Boot 4, MVC test packages are reorganized. Update the import to match your actual Spring Boot version before running tests.

## 5. Sending Requests to Target Module Endpoints

Add a test method to **the same `OrdersEndpointScopeTests` class**:

```java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@Test
void ordersEndpointIsCallable() throws Exception {
    mvc.perform(get("/orders/order-100"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("order-100"))
            .andExpect(jsonPath("$.status").value("PLACED"));
}
```

This test proves:

1. `GET /orders/order-100` is routed by Spring MVC to a controller in the test context.
2. The controller calls the real `OrderLookup` inside the `orders` module.
3. The response is serialized to JSON matching the contract.

However, **a positive test alone does not prove the context lacks other controllers**. A full-application `@SpringBootTest` could also return 200 for this request. We must additionally verify **which endpoints are allowed to be registered and which are not**.

## 6. Verifying Out-of-Module Endpoints Are Not Served

With `STANDALONE` and no interfering custom imports or security, try sending a request to `catalog`'s route:

```java
@Test
void catalogEndpointIsNotExposedByOrdersTest() throws Exception {
    mvc.perform(get("/catalog/products"))
            .andExpect(status().isNotFound());
}
```

In the sample application, **404** is expected because `CatalogController` is not bootstrapped. This is a useful practical check, though it has limitations:

- Spring Security might reject the request **before reaching any handler**, returning 401/403 even if the controller does not exist.
- Another fallback controller or router might register a catch-all path.
- The URL might have changed so 404 occurs **even though the controller is still in the context**.
- The `/catalog/products` route might exist yet return 404 due to data/logic; checking status alone cannot distinguish these two cases.

Therefore, **do not use status 404 as the sole proof that no out-of-module endpoint exists**. The registry check in the next section directly verifies whether a mapping is registered.

### Same Status 404, Two Meanings

```java
@Test
void missingOrderReturnsBusinessNotFound() throws Exception {
    mvc.perform(get("/orders/unknown"))
            .andExpect(status().isNotFound());
}
```

This is a 404 **inside a valid route**: `GET /orders/{id}` is registered, and `OrderLookup` returns `Optional.empty()`. Conversely, `GET /catalog/products` in the `orders` test is expected to have **no route**.

| Request | Mapping Exists in `orders` Test? | Expected HTTP Status | Meaning |
| --- | --- | --- | --- |
| `GET /orders/order-100` | Yes: `/orders/{id}` | 200 | Both route and data are valid |
| `GET /orders/unknown` | Yes: `/orders/{id}` | 404 | Order not found |
| `GET /catalog/products` | No, if bootstrapping only `orders` | 404 | No `catalog` controller in test scope |

## 7. Inspecting All Actually Registered Handler Methods

In Spring MVC, `RequestMappingHandlerMapping` manages the mapping between **`RequestMappingInfo`** and **`HandlerMethod`**. We can retrieve the registry via:

```java
Map<RequestMappingInfo, HandlerMethod> registered =
        mappings.getHandlerMethods();
```

Key information:

| API | Meaning |
| --- | --- |
| `getHandlerMethods()` | Reads method mappings registered by Spring MVC |
| `RequestMappingInfo.getPatternValues()` | Gets route patterns, e.g., `/orders/{id}` |
| `getMethodsCondition().getMethods()` | Inspects constrained HTTP methods, e.g., `GET` |
| `getConsumesCondition()` | Request Content-Type condition, when declared |
| `getProducesCondition()` | Response media type condition, when declared |
| `HandlerMethod.getBeanType()` | Controller class defining the handler method |
| `HandlerMethod.getMethod().getName()` | Name of the mapped Java method |

Example printing mappings belonging to the application namespace:

```java
@Test
void printApplicationControllerMappings() {
    mappings.getHandlerMethods().entrySet().stream()
            .filter(entry -> entry.getValue().getBeanType()
                    .getName().startsWith("com.acme.shop."))
            .flatMap(entry -> entry.getKey().getPatternValues()
                    .stream()
                    .map(pattern -> String.format("%s %s -> %s#%s",
                            entry.getKey()
                                    .getMethodsCondition()
                                    .getMethods(),
                            pattern,
                            entry.getValue().getBeanType().getName(),
                            entry.getValue().getMethod().getName())))
            .sorted()
            .forEach(System.out::println);
}
```

In the minimal example, the output looks roughly like:

```text
[GET] /orders/{id} -> com.acme.shop.orders.web.OrderController#find
```

This is **illustrative output**, not a mandatory verbatim snapshot. Depending on configuration, Spring MVC may also have mappings for `BasicErrorController`, static resources, library endpoints, or other framework handlers. Filtering by the `com.acme.shop.` namespace keeps focus on web adapters owned by the development team.

### One Route Can Have Multiple Conditions

Two mappings sharing the `/orders` pattern can still differ by `GET`/`POST`, `consumes`, `produces`, or headers. Thus **matching only the path string is insufficient** when asserting an exact HTTP contract.

Example using `getMethodsCondition().getMethods()` to ensure the `GET /orders/{id}` route exists:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import com.acme.shop.orders.web.OrderController;
import org.springframework.web.bind.annotation.RequestMethod;

@Test
void getOrderRouteIsRegisteredOnOrderController() {
    boolean found = mappings.getHandlerMethods()
            .entrySet()
            .stream()
            .anyMatch(entry ->
                    entry.getValue().getBeanType()
                            .equals(OrderController.class)
                    && entry.getKey().getPatternValues()
                            .contains("/orders/{id}")
                    && entry.getKey().getMethodsCondition()
                            .getMethods().contains(RequestMethod.GET));

    assertTrue(found, "GET /orders/{id} must belong to OrderController");
}
```

This asserts the **registered route pattern**, independent of whether a specific order exists. If the controller changes its path or HTTP method without updating the test, the test signals that the web contract changed.

## 8. Verifying No Other Module's Controller Is Present

Add a direct assertion against the registry:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import com.acme.shop.catalog.web.CatalogController;
import com.acme.shop.orders.web.OrderController;

@Test
void onlyExpectedApplicationControllersAreRegistered() {
    var controllerTypes = mappings.getHandlerMethods()
            .values()
            .stream()
            .map(handler -> handler.getBeanType())
            .filter(type -> type.getName()
                    .startsWith("com.acme.shop."))
            .collect(java.util.stream.Collectors.toSet());

    assertTrue(controllerTypes.contains(OrderController.class));
    assertFalse(controllerTypes.contains(CatalogController.class));
}
```

This test is stronger than just calling `GET /catalog/products` and expecting 404: it verifies **`CatalogController` has no handler methods in the module test's registry**.

However, listing two specific classes only protects those two classes. With dozens of controllers, a controller from a third module could slip into the context unnamed by the test. The solution is to build an assertion over **every handler in the application namespace**, asking the `ApplicationModules` model which module owns that controller.

## 9. Quality Gate: Every Application Handler Must Belong to the Target Module

This is the most important part of the lesson. We combine **the static model** and **the runtime registry**:

```java
// Can be placed directly in OrdersEndpointScopeTests.
import static org.junit.jupiter.api.Assertions.assertTrue;
import com.acme.shop.ShopApplication;
import java.util.ArrayList;
import java.util.List;
import org.springframework.modulith.core.ApplicationModules;

@Test
void allApplicationHandlerMethodsBelongToOrders() {
    ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    List<String> unexpected = new ArrayList<>();

    mappings.getHandlerMethods().forEach((info, handler) -> {
        Class<?> controllerType = handler.getBeanType();

        // Only inspect controllers owned by the application.
        if (!controllerType.getName().startsWith("com.acme.shop.")) {
            return;
        }

        String owner = modules.getModuleByType(controllerType)
                .map(module -> module.getIdentifier().toString())
                .orElse("<no module assigned>");

        if (!"orders".equals(owner)) {
            unexpected.add(String.format(
                    "controller=%s owner=%s routes=%s",
                    controllerType.getName(),
                    owner,
                    info.getPatternValues()));
        }
    });

    assertTrue(unexpected.isEmpty(),
            () -> "Unexpected application endpoints in orders test: "
                    + unexpected);
}
```

**How it works:**

1. `mappings.getHandlerMethods()` provides the MVC endpoints **actually registered**.
2. Selects only controllers in the application namespace `com.acme.shop.`, avoiding mistaking platform mappings for business endpoints.
3. `modules.getModuleByType(controllerType)` determines the module owning the controller class.
4. If the owner is anything other than `orders` or the type belongs to no module, the assertion fails and prints the class name and routes for investigation.

This is a **bootstrap scope test**, not just an HTTP contract test. It catches a `CatalogController` pulled into the context even when the test does not know the `/catalog/products` path in advance.

### Limitations of the Assertion Above

- It only checks **handler methods currently in `RequestMappingHandlerMapping`**. An unscanned controller or one with no mappings will not appear; you must still have positive tests for required endpoints.
- It does not automatically check **functional routers** (e.g., `RouterFunction`) or endpoints registered via mechanisms other than MVC `@RequestMapping`.
- If a controller is proxied by a special mechanism, `HandlerMethod.getBeanType()` may need to be unwrapped to the user class before looking up ownership. For ordinary `@RestController`s in the example, the returned type is the controller class.
- The `com.acme.shop.` prefix filter must match **the actual root packages** of the application. If the project has `@Modulithic(additionalPackages = ...)`, include those additional namespaces when verifying.
- The assertion checks **class ownership**; it does not prove a route is sound in terms of API design, security, or REST conventions.

You should not merely allow any class whose package starts with `com.acme.shop.orders` and treat it as valid. With nested modules (e.g., `orders.payments`), classes sharing the same package prefix can still belong to **a different submodule**. Querying `getModuleByType(...)` is more accurate than inferring ownership from package strings.

## 10. When Expanding Bootstrap, Endpoint Expectations Must Change Too

A test can intentionally initialize additional modules to test collaboration. In that case, **do not keep the "all endpoints belong to orders" assertion** when the test design itself permits another module's controllers.

| `@ApplicationModuleTest` Config | Bootstrapped Modules | Endpoint Contract to Verify |
| --- | --- | --- |
| `mode = STANDALONE` | Only `orders` | Application controllers belong to `orders` |
| `mode = DIRECT_DEPENDENCIES` | `orders` + modules `orders` directly depends on | Controllers belong to the allowed module set if they have mappings |
| `mode = ALL_DEPENDENCIES` | `orders` + transitive dependencies | Controllers belong to the allowed module set if they have mappings |
| `extraIncludes = "catalog"` | Explicitly includes `catalog` regardless of dependency direction | `CatalogController` may be present in the test context |

In **the two independent modules example** from section 2, `orders` does not reference any class in `catalog`. Therefore switching from `STANDALONE` to `DIRECT_DEPENDENCIES` **does not automatically pull in `catalog`**. Scope only expands when there is an actual dependency or `extraIncludes` is intentionally used.

### Trying Expansion with `extraIncludes`

```java
package com.acme.shop.orders;

import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(extraIncludes = "catalog")
@AutoConfigureMockMvc
class OrdersWithCatalogEndpointsTests {
    // With catalog included and an appropriate web context,
    // GET /catalog/products may be registered.
}
```

Do not copy `allApplicationHandlerMethodsBelongToOrders()` verbatim into this class and call the failure a framework bug: **the scope was changed intentionally**.

### Assertion for an Allowed Set of Modules

When testing multi-module integration, replace `"orders".equals(owner)` with:

```java
import java.util.Set;

Set<String> allowedOwners = Set.of("orders", "catalog");

// Inside the handler loop:
if (!allowedOwners.contains(owner)) {
    unexpected.add("Unexpected endpoint owner " + owner
            + " for " + controllerType.getName());
}
```

The snippet above is a replacement fragment inside the test logic from section 9, **not a complete Java class**. Create two clearly purposed test suites: one asserting **`orders` module isolation**, and one asserting **permitted integration with `catalog`**.

## 11. Catching Controllers Pulled Into the Context Unintentionally

A common cause is directly importing configuration/handler beans:

```java
// ILLUSTRATION OF WRONG SCOPE — do not put in main isolation tests
@Import(com.acme.shop.catalog.web.CatalogController.class)
@ApplicationModuleTest
@AutoConfigureMockMvc
class OrdersAccidentallyImportingCatalogTests {
}
```

If Spring creates this class as a controller bean, `RequestMappingHandlerMapping` can register `GET /catalog/products` **even though the bootstrap mode is still STANDALONE**. This illustrates why relying only on test annotation names or bootstrap logs is insufficient to prove all endpoints in the context are within scope.

The handler-scanning test in section 9 will catch `CatalogController` with owner `catalog`.

Similarly, an overly broad `@ComponentScan` in test configuration or `@Import` bringing in inappropriate `@Configuration` classes can accidentally pull in extra controllers. To fix this:

1. Find out why that bean/controller was created.
2. Check `@Import`, `@ComponentScan`, `extraIncludes`, and custom test configurations.
3. Narrow the configuration if isolation testing is the goal; or adjust the allowed owner set if genuinely testing integration.
4. Rerun registry assertions and HTTP tests.

**Do not "fix" it by ignoring the foreign endpoint in the report** unless an architectural decision permits it.

## 12. Distinguishing Public Java API from Endpoint Existence

A controller inside `orders.web` may be a **module-internal** detail under Spring Modulith's package rules, yet serve external HTTP requests for the application.

These two concepts do not conflict:

- **Java module API**: types that other modules are permitted to reference directly, e.g., `orders.OrderLookup`.
- **HTTP API**: paths/methods implemented by the web adapter, e.g., `GET /orders/{id}`.

`orders.web.OrderController` may be a type that the `catalog` module cannot import directly, while HTTP clients can still call its endpoints when the full application runs.

| Check | What It Confirms |
| --- | --- |
| `getModuleByType(OrderController.class)` | Controller belongs to the `orders` application module |
| `getNamedInterfaces()` | Which Java types of `orders` are exposed to other modules |
| `RequestMappingHandlerMapping` | Which controller methods are registered as MVC endpoints |
| `MockMvc` | Requests pass through MVC processing and what status/body are returned |
| `ApplicationModules.verify()` | Java dependencies between modules obey boundaries |

**Do not treat `@RestController` as a `@NamedInterface`**, and do not assume a `public` Java class automatically creates an HTTP endpoint. Understand the web framework mechanism and the module model separately.

## 13. Testing Outside the Module Package

Normally, placing `OrdersEndpointScopeTests` in `com.acme.shop.orders` is the shortest way for Spring Modulith to infer the module to test.

If the test resides in a shared package `com.acme.shop.testing`, you can specify the module explicitly (Spring Modulith 1.3+):

```java
// src/test/java/com/acme/shop/testing/OrdersHttpScopeTests.java
package com.acme.shop.testing;

import com.acme.shop.ShopApplication;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
        module = "orders",
        classes = ShopApplication.class
)
@AutoConfigureMockMvc
class OrdersHttpScopeTests {
    // @Autowired MockMvc, RequestMappingHandlerMapping, and tests.
}
```

`module = "orders"` uses the **module logical identifier**, not the display name or full package path. When an application uses a custom module naming strategy, print `ApplicationModules.stream().map(getIdentifier...)` to find the actual ID.

If you place the test in package `com.acme.shop.catalog` yet expect it to bootstrap only `orders`, the outcome will contradict default module inference. Check **the test class's package name** before suspecting `MockMvc` or route mappings.

## 14. Spring Security, Actuator, and Non-MVC Handlers

### Security Can Obscure Route Checks

In an application with Spring Security, a request to a nonexistent URL can be rejected by filters before MVC resolves a handler, returning 401 or 403 instead of 404. Therefore:

- Use **the mapping registry** to confirm whether a controller/route is registered.
- Use HTTP tests with appropriate principals, roles, and CSRF to verify security contracts.
- Do not automatically add `@AutoConfigureMockMvc(addFilters = false)` just to turn 403 into 404. If genuinely testing without security, state that purpose clearly and keep separate security tests.

Example when testing an authenticated endpoint:

```java
// Requires spring-security-test on the test classpath.
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

mvc.perform(get("/orders/order-100")
        .with(user("customer").roles("CUSTOMER")))
        .andExpect(status().isOk());
```

The example assumes the application policy permits the `CUSTOMER` role. For state-changing requests via POST/PUT/DELETE with CSRF enabled, also add `.with(csrf())` per the security configuration.

### Framework Mappings Are Not Business Endpoints from Other Modules

Spring Boot may register `/error` or infrastructure handlers. With Actuator, management endpoints may reside in a separate management context or port. They are not necessarily managed by the application's primary `RequestMappingHandlerMapping` in the same way as business controllers.

When verifying isolation:

- **Do not** assert that total `getHandlerMethods().size()` is always 1.
- **Do not** treat a framework handler under `org.springframework...` as a business module violation.
- **Do not** rely on controller annotation scanning to assume **every route** in the system is inventoried; static resources, functional routing, or WebFlux may also exist.

If the project uses **Spring WebFlux** instead of Spring MVC, inspect `RequestMappingHandlerMapping` in the reactive package (`org.springframework.web.reactive.result.method.annotation`) or `RouterFunctionMapping` depending on how endpoints are declared. This lesson intentionally focuses on **Spring MVC with `@RestController`**.

### Multiple Web Contexts and Management Port

When running `webEnvironment = MOCK`, assertions verify **the current test context**. If Actuator is separated onto a management context/port in deployment, tests do not implicitly check every endpoint on the management port. To protect management APIs, add tests and configuration targeting the appropriate context/port.

## 15. CI Quality Gate for Endpoint Ownership

A reliable test suite should protect three constraints:

1. **Static ownership:** `OrderController` belongs to `orders`; `CatalogController` belongs to `catalog`.
2. **Runtime registration/scope:** standalone `orders` tests must have `GET /orders/{id}` and must not register application controllers from other modules.
3. **HTTP behavior:** valid requests, missing data, and response contracts work properly through MVC.

Add an independent architecture verification test:

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

| Test Group | What Errors It Catches | What It Does Not Prove |
| --- | --- | --- |
| `getModuleByType(...)` | Controller moved to wrong package/module | Whether the controller registered endpoints |
| `RequestMappingHandlerMapping` | Missing routes, changed method/path, out-of-module controllers entering context | Whether endpoint returns right business data |
| `MockMvc` | Routing, status, JSON, validation, response behavior | Does not prove all mappings belong only to the module |
| `ApplicationModules.verify()` | Dependency cycles, accessing internals, `allowedDependencies` violations | Does not verify all Spring MVC endpoints |
| `@ApplicationModuleTest` with integration tests | Wiring/module behavior, events, and database per config | Cannot replace all end-to-end tests |

Place tests in `src/test/java` and have CI run JUnit 5 via Gradle/Maven:

```bash
./gradlew test
```

Or:

```bash
./mvnw test
```

If the team separates integration tests into another profile or task, the pipeline must run those tasks as well. Module HTTP tests using in-memory services do not prove transactions committed, events were published, or listeners succeeded. Add `@ApplicationModuleTest` with database/Testcontainers and event tests when production features require them.

**Do not use `verify()` as a substitute for scope tests**: a `@Import(CatalogController.class)` in a test can expose unwanted endpoints while production static dependencies remain valid. Conversely, a passing HTTP test does not prove the module model has no invalid dependencies.

## 16. Diagnosing Common Discrepancies

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `OrderController` belongs to `orders` but has no mapping | Class not instantiated as bean, missing annotation, test bootstraps wrong module | Inspect registry, package scanning, and `@RestController` |
| `GET /orders/order-100` returns 404 | Route missing or service has no data | Check mappings first, then check business outcome |
| `GET /catalog/products` returns 200 in `orders` test | Catalog controller bootstrapped or imported into context | Check `extraIncludes`, `@Import`, component scan, and handler owners |
| `GET /catalog/products` returns 403 | Spring Security blocks before routing | Check security and registry; do not infer endpoint existence from 403 |
| Registry has more handlers than controllers | Framework mappings, `/error`, Actuator, or multiple methods per controller | Filter by application namespace and actual owner |
| Sees `/orders/{id}`, yet test calling `/orders/id` fails | Mapping exists; data for `id` missing or another filter intervenes | Check test data and service logic |
| Switching test to `DIRECT_DEPENDENCIES` brings in another controller | Real module dependency or extra import/config | Adjust allowed owner set or revert to `STANDALONE` |
| Using `orders.` prefix assigns ownership wrongly | Nested modules or non-default detection strategy | Use `getModuleByType(...)` |
| Handler class from another module not detected | Namespace filter `com.acme.shop.` too narrow | Include configured application root packages |
| Checker misses functional endpoints | Endpoints declared with `RouterFunction`/WebFlux | Use registry/infrastructure suited to that web stack |
| HTTP tests pass, yet DB/events fail | Tests use in-memory services or mocks | Add DB/event integration tests |

### 5-Step Investigation Workflow

1. **Owner:** determine which module actually owns the controller class via `ApplicationModules.getModuleByType(...)`.
2. **Bootstrap:** check `STANDALONE` vs. expanded mode, test class package, `extraIncludes`, and `@Import`.
3. **Registry:** print `RequestMappingHandlerMapping.getHandlerMethods()` to read registered methods/paths/controllers.
4. **HTTP:** call routes via `MockMvc`, inspecting status, JSON, and filter/security handling.
5. **Quality gate:** run owner/scope assertions, `ApplicationModules.verify()`, and related behavioral tests.

## 17. Hands-On Exercise

**Scenario:** The development team wants to confirm that `orders` module tests **do not accidentally expose `catalog` module endpoints**, while still verifying order lookup behavior over HTTP.

**Steps:**

1. Create `ShopApplication`, modules `orders` and `catalog`, APIs, and controllers per section 2.
2. Write `ModuleOwnerContractTests` to verify `OrderController → orders` and `CatalogController → catalog`.
3. Create `OrdersEndpointScopeTests` under `com.acme.shop.orders` with `@ApplicationModuleTest(mode = STANDALONE)` and `@AutoConfigureMockMvc`.
4. Write HTTP tests where `GET /orders/order-100` returns 200 and `GET /orders/unknown` returns 404 due to missing data.
5. Try `GET /catalog/products` and explain why 404 is expected in a standalone context without Spring Security.
6. Print the `RequestMappingHandlerMapping` registry; explicitly identify pattern `/orders/{id}`, HTTP method GET, and `OrderController#find`.
7. Write an assertion that route `GET /orders/{id}` is registered; then write an assertion that all application handlers have owner `orders`.
8. On a practice branch, add `@Import(CatalogController.class)` to another test class; observe how the registry changes and the quality gate catches the foreign owner. Revert to the clean configuration.
9. Try `extraIncludes = "catalog"` to bootstrap both modules; explain why an integration test can be valid even when `CatalogController` appears.
10. Write an `ApplicationModules.of(ShopApplication.class).verify()` test and run it alongside the HTTP/scope test group in CI.
11. If the app implements Spring Security, add login/authorization tests before using HTTP status codes to infer routing. If the module uses a database or events, add integration tests proving state and transactions.

**Completion criteria:** You can distinguish **class ownership**, **endpoint registry**, and **HTTP behavior**; write an automated quality gate preventing controllers from other modules from leaking into a web module test; and identify cases where the allowed owner set should be updated for integration purposes.

## 18. Self-Check Questions

1. Why is `ApplicationModules.getModuleByType(OrderController.class)` insufficient to prove `GET /orders/{id}` exists in the Spring MVC context?
2. Why can two requests both return 404 when one has no route and the other is a valid route returning empty data?
3. What key information does `RequestMappingHandlerMapping.getHandlerMethods()` provide to verify an endpoint?
4. If a controller from another module is `@Import`ed into a standalone test, will `verify()` necessarily catch it?
5. Why should you query `getModuleByType(handler.getBeanType())` instead of checking if the package string starts with `orders`?
6. In a test using `extraIncludes = "catalog"`, is the assertion "all endpoints belong to orders" still the right contract? What check should replace it?
7. If `MockMvc` returns 403 for an out-of-module URL in an app with Spring Security, what can you conclude about the registry?
8. Why can't MVC's `RequestMappingHandlerMapping` substitute for listing all functional routes or reactive handlers?
9. What additional tests are needed when the `orders` module uses a database and publishes events beyond HTTP?

## Summary

To **verify endpoints belong to the target module**, don't just send a request and look at the HTTP status. Use **`ApplicationModules.getModuleByType(...)`** to prove which module owns a controller, **`RequestMappingHandlerMapping.getHandlerMethods()`** to see which methods/paths/controllers are actually registered, and **`MockMvc`** to verify the response contract. In `@ApplicationModuleTest(mode = STANDALONE)`, establish a quality gate ensuring all application handlers belong to the target module; when using `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`, or `extraIncludes`, explicitly update the set of allowed modules. Combine these tests with **`ApplicationModules.verify()`**, event tests, database tests, and integration tests in CI to protect both **architectural boundaries** and **runtime behavior**.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — ApplicationModuleTest API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Framework 6.2 — RequestMappingHandlerMapping API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/servlet/mvc/method/annotation/RequestMappingHandlerMapping.html)
- [Spring Framework 6.2 — RequestMappingInfo API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/servlet/mvc/method/RequestMappingInfo.html)
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
