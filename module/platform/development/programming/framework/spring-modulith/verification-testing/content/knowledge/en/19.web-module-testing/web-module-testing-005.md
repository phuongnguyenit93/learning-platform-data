# Verifying Controllers Call Only Public Application APIs

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Java `public` visibility**, **published application module APIs**, and **use-case application APIs**.
2. Structure a web adapter so that controllers call a published `OrderApplication` contract instead of directly depending on repositories, service implementations, or internal classes.
3. Explain why `ApplicationModules.verify()` does not automatically enforce the **web → public application API** rule for classes inside **the same module**.
4. Use **ArchUnit** to verify that `orders.web` does not reference `orders.internal` or internal implementation code of other modules.
5. Use **JUnit reflection** to lock down the dependency types injected into a controller and **`@WebMvcTest` + `@MockitoBean`** to verify the controller actually delegates through the application API.
6. Use **`@ApplicationModuleTest` + `MockMvc`** to test the controller with the module's real implementation while mocking external module APIs.
7. Set up CI quality gates combining structural verification, HTTP contracts, events, database, and integration tests.

This lesson belongs to the **Web module testing** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** track: building skills to verify Spring Modulith architectural boundaries using `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, and runtime test layers. The focus of this lesson is not writing another generic HTTP test, but **proving that the web adapter communicates with the application layer strictly through the published public port**.

> **Sample code versions:** Java 17+, Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4, JUnit 5, Spring MVC, and ArchUnit. MVC test annotation packages may change in Spring Boot 4; `@MockitoBean` in the examples lives in `org.springframework.test.context.bean.override.mockito` as of Spring Framework 6.2.

## 1. What Does "Call Only Public Application APIs" Mean?

In a modularized application, a controller acts as a **web adapter**: receiving HTTP requests, binding/validating data, invoking a use case, and converting the result into an HTTP response.

A useful design rule is:

> When executing business logic, a controller should depend only on **an intentional application API contract published by the module**, rather than directly calling repositories, entity managers, use-case implementation classes, or implementations of other modules.

This rule **does not forbid** a controller from using `ResponseEntity`, DTOs, mappers, or validation components within the web adapter. The word "only" constrains **the path from the web layer to application logic and external systems**, rather than meaning the controller can invoke only one Java method.

Three concepts to keep separate:

| Concept | Example | What It Guarantees |
| --- | --- | --- |
| **Java `public`** | `public class DefaultOrderService` | Other packages can reference it if the Java module/build permits |
| **API published by Spring Modulith** | `public` types in base package `orders`; or named interfaces | Other modules may reference it under Modulith boundaries |
| **Team-designed Application API** | `orders.OrderApplication` with `place(...)` | The web adapter invokes use cases through an intentional contract |

A `public` class in `orders.internal` **does not automatically become an application module API**. Conversely, a `public OrderRepository` placed directly in the `orders` base package may accidentally land in the module's default API even though the team did not intend to expose the repository.

**Conclusion:** You cannot rely solely on the `public` modifier to infer that a class is an application API intended for controllers to call.

## 2. Target Dependency Diagram

A clean way to organize it:

```mermaid
flowchart LR
    H["HTTP client"] --> W["orders.web<br/>OrderController"]
    subgraph O["module orders"]
        W --> A["orders.OrderApplication<br/>public application API"]
        A -.-> S["orders.internal<br/>DefaultOrderApplication"]
    end
    S --> C["catalog.CatalogStock<br/>catalog module API"]
    C -.-> CI["catalog.internal<br/>Stock implementation"]
```

Solid lines represent dependencies/calls from the consuming layer; dashed lines represent implementations backing an interface. In terms of Java type dependencies, **the implementation depends on the interface it implements**, not `OrderApplication` referencing back to `DefaultOrderApplication`.

Under this lesson's design rule:

- `orders.web.OrderController` is allowed to depend on `orders.OrderApplication`, `orders.PlaceOrder`, `orders.OrderReceipt`, and web support types.
- `orders.web` does **not** directly depend on `orders.internal`.
- `orders.web` does **not** directly depend on `catalog`; if a use case needs catalog data, `orders.internal.DefaultOrderApplication` performs that through `catalog.CatalogStock`.
- `orders.internal` may call `catalog` APIs according to cross-module rules, but must not access `catalog.internal`.

A direct call from a controller to `orders.internal.OrderRepository` may be valid at the **module level** because both classes still belong to `orders`. Nevertheless, it violates **the web → application API layering rule** we want to enforce.

## 3. End-to-End Example Structure

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── catalog/
│   ├── CatalogStock.java                <- published API
│   └── internal/
│       └── DemoCatalogStock.java       <- implementation
└── orders/
    ├── OrderApplication.java           <- application API
    ├── PlaceOrder.java                  <- public command
    ├── OrderReceipt.java               <- public result
    ├── internal/
    │   └── DefaultOrderApplication.java
    └── web/
        └── OrderController.java        <- HTTP adapter

src/test/java/com/acme/shop/
├── ModuleArchitectureTests.java
└── orders/
    ├── OrdersWebDependencyRulesTests.java
    ├── OrderControllerSignatureTests.java
    ├── OrderControllerSliceTests.java
    └── OrdersWebModuleTests.java
```

Place the application class in the root package:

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

With default detection, `ApplicationModules.of(ShopApplication.class)` discovers the `catalog` and `orders` modules; `orders.web` and `orders.internal` are **subpackages belonging to the same `orders` module**.

### `catalog` Module API

```java
// src/main/java/com/acme/shop/catalog/CatalogStock.java
package com.acme.shop.catalog;

public interface CatalogStock {
    boolean hasEnough(String sku, int quantity);
}
```

A simple implementation so the example can run in a complete application:

```java
// src/main/java/com/acme/shop/catalog/internal/DemoCatalogStock.java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.CatalogStock;
import org.springframework.stereotype.Service;

@Service
class DemoCatalogStock implements CatalogStock {

    @Override
    public boolean hasEnough(String sku, int quantity) {
        return "BK-42".equals(sku) && quantity <= 5;
    }
}
```

This is a demo implementation, **not real persistence**. In `orders` module tests with `STANDALONE`, this bean is not bootstrapped; we will mock **the public interface itself**, `CatalogStock`.

## 4. Declaring the `orders` Application API

Business contracts are placed directly in the **base package** `com.acme.shop.orders`:

```java
// src/main/java/com/acme/shop/orders/PlaceOrder.java
package com.acme.shop.orders;

public record PlaceOrder(String sku, int quantity) {}
```

```java
// src/main/java/com/acme/shop/orders/OrderReceipt.java
package com.acme.shop.orders;

public record OrderReceipt(
        String id, String sku, int quantity, String state) {
}
```

```java
// src/main/java/com/acme/shop/orders/OrderApplication.java
package com.acme.shop.orders;

public interface OrderApplication {
    OrderReceipt place(PlaceOrder command);
}
```

This is the lesson's **public application API**:

- `OrderApplication` describes the **use case**, without exposing persistence or catalog calls.
- `PlaceOrder` is a command clearly specifying the data needed to place an order.
- `OrderReceipt` describes the minimal result for the web adapter to build a response.
- No implementation names, repositories, or Spring MVC types appear in the contract signature.

These types are published at the Spring Modulith module level because they reside in the `orders` base package and are `public`.

**Note:** A type residing in the base package is recognized by the framework as API, yet the design team still decides whether it is genuinely an **application-facing API**. The tests below lock down specific contracts rather than treating every `public` type identically.

## 5. Business Implementation in `internal`

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderApplication.java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.CatalogStock;
import com.acme.shop.orders.OrderApplication;
import com.acme.shop.orders.OrderReceipt;
import com.acme.shop.orders.PlaceOrder;
import java.util.Locale;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderApplication implements OrderApplication {

    private final CatalogStock stock;

    DefaultOrderApplication(CatalogStock stock) {
        this.stock = stock;
    }

    @Override
    public OrderReceipt place(PlaceOrder command) {
        if (!stock.hasEnough(command.sku(), command.quantity())) {
            throw new IllegalStateException("Stock unavailable");
        }

        String id = "ord-"
                + command.sku().toLowerCase(Locale.ROOT)
                + "-" + command.quantity();

        return new OrderReceipt(
                id, command.sku(), command.quantity(), "CREATED");
    }
}
```

`DefaultOrderApplication` is kept **package-private** so classes in `orders.web` cannot import it directly under Java visibility rules. This reduces the risk of bypassing the interface from outside `internal`.

It remains a Spring `@Service` discoverable via component scanning. Spring can inject the bean implementing `OrderApplication` without the controller **knowing the implementation name**.

To keep the example focused on dependency boundaries, the service uses a deterministic ID and no database. In production, generate IDs properly and handle transactions, persistence, and business errors. `IllegalStateException` here is **not yet mapped to an HTTP error contract**; that belongs to dedicated response/validation or error advice tests.

## 6. Controller Calling Only the Application API

```java
// src/main/java/com/acme/shop/orders/web/OrderController.java
package com.acme.shop.orders.web;

import com.acme.shop.orders.OrderApplication;
import com.acme.shop.orders.OrderReceipt;
import com.acme.shop.orders.PlaceOrder;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderApplication application;

    public OrderController(OrderApplication application) {
        this.application = application;
    }

    @PostMapping
    public ResponseEntity<CreatedOrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        PlaceOrder command =
                new PlaceOrder(request.sku(), request.quantity());

        OrderReceipt receipt = application.place(command);

        return ResponseEntity
                .created(URI.create("/orders/" + receipt.id()))
                .body(new CreatedOrderResponse(
                        receipt.id(),
                        receipt.sku(),
                        receipt.quantity(),
                        receipt.state()));
    }

    public record CreateOrderRequest(
            @NotBlank String sku,
            @Min(1) int quantity) {
    }

    public record CreatedOrderResponse(
            String id,
            String sku,
            int quantity,
            String state) {
    }
}
```

Inspect **the imports and constructor**:

- The controller uses `orders.OrderApplication`, `orders.PlaceOrder`, `orders.OrderReceipt`.
- The controller does **not** import `orders.internal.DefaultOrderApplication`.
- The controller does **not** call `catalog.CatalogStock` or `catalog.internal.DemoCatalogStock`.
- Spring MVC DTOs `CreateOrderRequest` and `CreatedOrderResponse` are **web layer** details; the controller converts them to/from commands/results at the application boundary.

In Spring Modulith, `OrderController` resides in `orders.web`, so it is an **internal type at the module's Java API level** by default. Still, it exposes an **HTTP endpoint** to clients. The HTTP API and cross-module Java API are **two distinct surfaces**.

### Two Dependency Flows to Distinguish

```text
HTTP client
   |
   v
OrderController [web adapter]
   |
   |  only calls OrderApplication.place(PlaceOrder)
   v
OrderApplication [public application API]
   ^
   |  implements
   |
DefaultOrderApplication [internal implementation]
   |
   |  uses CatalogStock.hasEnough(...)
   v
CatalogStock [catalog module API]
```

At runtime, the controller receives an instance implementing `OrderApplication`. At the Java dependency level, **the controller points to the interface**, while the implementation **implements the interface**. This is crucial for swapping implementations without dragging repositories or persistence details into the web adapter.

## 7. Bad Design Example: Web Adapter Calling `internal`

A common anti-pattern:

```java
// BAD EXAMPLE — do not add to the sample app
package com.acme.shop.orders.web;

import com.acme.shop.orders.internal.PublicOrderRepository;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class BadOrderController {

    private final PublicOrderRepository repository;

    BadOrderController(PublicOrderRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/orders/count")
    long countOrders() {
        return repository.count();
    }
}
```

This snippet assumes a `public PublicOrderRepository` in `orders.internal`. The `Public...` name and `public` modifier **do not make the repository an application API**. The controller bypasses `OrderApplication`, depends on storage details, and risks leaking persistence rules up to the HTTP layer.

Subtlety: because `orders.web` and `orders.internal` belong to **the same `orders` module**, an `ApplicationModules.verify()` check may still **pass**. Spring Modulith primarily enforces rules between **detected modules**, and does not by default force every class within the same module to communicate through base-package interfaces.

This is why you must add **package/layer-level ArchUnit rules** if the team wants to protect this design automatically.

## 8. Checking Controller and API Placement with ApplicationModules

A pure architecture test:

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.acme.shop.orders.OrderApplication;
import com.acme.shop.orders.web.OrderController;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void controllerAndApplicationApiBelongToOrders() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertEquals("orders", modules
                .getModuleByType(OrderController.class)
                .orElseThrow()
                .getIdentifier().toString());

        assertEquals("orders", modules
                .getModuleByType(OrderApplication.class)
                .orElseThrow()
                .getIdentifier().toString());

        assertEquals("orders", modules
                .getModuleForPackage("com.acme.shop.orders.web")
                .orElseThrow()
                .getIdentifier().toString());
    }

    @Test
    void crossModuleDependenciesMustRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The two test methods provide **different assurances**:

| Check | What It Asserts | What It Does Not Assert |
| --- | --- | --- |
| `getModuleByType(...)` | Controller and interface are assigned to `orders` | Whether the controller calls `orders.internal` |
| `getModuleForPackage(...)` | Web package belongs to the right module | Whether only an application API is injected |
| `verify()` | Modules do not violate Spring Modulith-checked boundaries | Whether adapters in **the same module** only go through application interfaces |

**Distinguish framework rules from team rules:** Spring Modulith allows classes inside the same module to interact internally; the policy "controllers call only public application APIs" is an **additional constraint**, not something `verify()` covers by default.

## 9. ArchUnit: Forbidding Web Adapters from Referencing Internal Implementations

ArchUnit inspects **dependencies between Java types**: fields, constructors, method calls, method signatures, annotations, and various bytecode-level references.

Add ArchUnit to the test classpath. If the project uses a BOM managing compatible versions:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'com.tngtech.archunit:archunit-junit5'
}
```

If the project's dependency management does not manage the ArchUnit version, declare a compatible version explicitly; do not assume every BOM manages every artifact.

### Rule 1 — `orders.web` Must Not Depend on `orders.internal`

```java
// src/test/java/com/acme/shop/orders/OrdersWebDependencyRulesTests.java
package com.acme.shop.orders;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;

class OrdersWebDependencyRulesTests {

    @Test
    void webAdapterMustNotDependOnOrdersImplementation() {
        var imported = new ClassFileImporter()
                .withImportOption(
                        ImportOption.Predefined.DO_NOT_INCLUDE_TESTS)
                .importPackages("com.acme.shop");

        noClasses()
                .that().resideInAPackage(
                        "com.acme.shop.orders.web..")
                .should().dependOnClassesThat()
                .resideInAPackage(
                        "com.acme.shop.orders.internal..")
                .check(imported);
    }
}
```

If someone modifies `OrderController` to inject `PublicOrderRepository` in `orders.internal.persistence`, ArchUnit catches the **dependency from the web package into the internal package**, even when the repository is `public`.

`dependOnClassesThat()` goes beyond scanning `import` statements in source text: it operates on **class relationships discovered when importing bytecode**. An unused import line generally is not enough to form an actual dependency; conversely, references appearing in constructors or method calls are analyzed.

### Rule 2 — Controller Does Not Directly Call the `catalog` Module

Suppose the team mandates that all order-endpoint business logic must flow through `OrderApplication`. Then the web adapter must not bypass the application layer to call `CatalogStock`:

```java
@Test
void webAdapterMustNotCallCatalogDirectly() {
    var imported = new ClassFileImporter()
            .withImportOption(
                    ImportOption.Predefined.DO_NOT_INCLUDE_TESTS)
            .importPackages("com.acme.shop");

    noClasses()
            .that().resideInAPackage(
                    "com.acme.shop.orders.web..")
            .should().dependOnClassesThat()
            .resideInAPackage(
                    "com.acme.shop.catalog..")
            .check(imported);
}
```

This is an **additional test method** inside `OrdersWebDependencyRulesTests`. This rule is stricter than `verify()`: a controller using `catalog.CatalogStock` directly could be **permitted by Spring Modulith** because `CatalogStock` is part of `catalog`'s module API; however, it violates the team's policy that **controllers coordinate solely through `OrderApplication`**.

No single default rule fits every system. Some web adapters intentionally aggregate data from multiple application APIs; in such cases, the team must choose a different contract or place orchestration into a clearly scoped application service.

### Can the Two Rules Be Combined?

Yes. For example, forbidding the web package from depending on either its own module's internals or another module's internals:

```java
noClasses()
        .that().resideInAPackage("com.acme.shop.orders.web..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
                "com.acme.shop.orders.internal..",
                "com.acme.shop.catalog.internal..")
        .check(imported);
```

This snippet focuses on **implementation internals**. It does not forbid `orders.web → catalog.CatalogStock` since that is `catalog`'s public API; to lock down **controllers go only through `OrderApplication`**, keep Rule 2 as well.

### Limitations of Package Rules

The rules above do not automatically judge the **business semantics** of an interface. If someone puts a `public OrderRepository` in the `orders` base package and injects it into the controller, the "no access to `internal`" rule still passes. That is why **constructor contracts and API inventories** are needed in the next sections.

ArchUnit also does not prove how many times a dependency is called at runtime or whether reflection/dynamic lookup is used to obtain beans. For dynamic mechanisms, additional testing and code review are needed.

## 10. Locking Constructors: Controller Injects Only `OrderApplication`

A small JUnit assertion can pin down **the entry point from the controller into the application layer**:

```java
// src/test/java/com/acme/shop/orders/OrderControllerSignatureTests.java
package com.acme.shop.orders;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.acme.shop.orders.web.OrderController;
import org.junit.jupiter.api.Test;

class OrderControllerSignatureTests {

    @Test
    void controllerInjectsOnlyPublishedApplicationPort() {
        var constructors =
                OrderController.class.getDeclaredConstructors();

        assertEquals(1, constructors.length);
        assertArrayEquals(
                new Class<?>[]{OrderApplication.class},
                constructors[0].getParameterTypes());
    }
}
```

If a developer changes the constructor to:

```java
// Illustrates a change that should be rejected:
public OrderController(
        OrderApplication application,
        CatalogStock stock) {
    // ...
}
```

the signature test fails because the controller no longer injects only `OrderApplication`. The ArchUnit rule from the previous section also detects the `orders.web → catalog` dependency.

**Limitation:** Constructor tests only protect dependency-injection signatures. They do not detect static method calls, factories, or `ApplicationContext.getBean(...)`. Hence, this is **a supplementary contract layer**, not a replacement for ArchUnit rules or code review.

In larger projects, you can write a rule checking all `@RestController`s in a defined namespace and allowing a **set of application interfaces** instead of locking one class at a time; e.g., the set `OrderApplication`, `OrderQuery` if a module designs two ports. Still, define that set from **use-case design**, rather than automatically permitting every interface whose package name matches.

## 11. Locking Down the Default API Surface

Spring Modulith treats `public` types in the base package as the module's default API. If the team expects the `orders` base package to contain only `OrderApplication`, `PlaceOrder`, and `OrderReceipt`, add an inventory test for those public types.

```java
package com.acme.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.tngtech.archunit.core.domain.JavaModifier;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class OrdersPublishedApiInventoryTests {

    @Test
    void publicTypesInOrdersBasePackageStayIntentional() {
        var imported = new ClassFileImporter()
                .withImportOption(
                        ImportOption.Predefined.DO_NOT_INCLUDE_TESTS)
                .importPackages("com.acme.shop.orders");

        Set<String> publicBaseTypes = imported.stream()
                .filter(type -> type.getPackageName()
                        .equals("com.acme.shop.orders"))
                .filter(type -> type.getModifiers()
                        .contains(JavaModifier.PUBLIC))
                .map(type -> type.getName())
                .collect(Collectors.toSet());

        assertEquals(Set.of(
                "com.acme.shop.orders.OrderApplication",
                "com.acme.shop.orders.PlaceOrder",
                "com.acme.shop.orders.OrderReceipt"
        ), publicBaseTypes);
    }
}
```

If a developer moves `public OrderRepository` or another public implementation into the base package, this test requires the team to **review and intentionally update the contract**, instead of accidentally widening the module API.

Notes:

- This rule is an example for a sample package with **only three public types**. When `package-info`, shared APIs, nested classes, or legitimate new types exist, adjust the policy.
- Comparing the exact `Set` fits modules with closed, rarely changing contracts. For modules extended frequently, you can verify **mandatory** types and rely on review for new ones.
- This is not an official "list Spring Modulith public application APIs" API call. We use ArchUnit to read the classpath and build **a team-chosen rule**.

### What About Named Interfaces?

Not every application API has to sit directly in the base package. Spring Modulith allows publishing a subpackage with `@NamedInterface`:

```java
// Alternative example if placing the API in orders.application
@org.springframework.modulith.NamedInterface("application")
package com.acme.shop.orders.application;
```

Then `OrderApplication` can reside in `orders.application` and be exposed as a named interface to **other modules**. However, controllers **inside `orders` itself** still have Java access to internals if visibility allows. A named interface **does not automatically restrict** controllers to calling only application interfaces; if you place the API in a different package, update **your ArchUnit rules and inventory tests** to match the design.

## 12. `@WebMvcTest`: Proving the Controller Calls the Right Application Port

Architecture checks tell us **which classes a controller is allowed to depend on**. To verify that when an HTTP request arrives, the controller **actually calls `OrderApplication.place(...)` with the right command**, use a Spring MVC slice test:

```java
// src/test/java/com/acme/shop/orders/OrderControllerSliceTests.java
package com.acme.shop.orders;

import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import com.acme.shop.orders.web.OrderController;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(controllers = OrderController.class)
class OrderControllerSliceTests {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OrderApplication application;

    @Test
    void delegatesValidatedCommandToPublicApplicationApi()
            throws Exception {

        var command = new PlaceOrder("BK-42", 2);
        var receipt = new OrderReceipt(
                "ord-bk-42-2", "BK-42", 2, "CREATED");

        given(application.place(command)).willReturn(receipt);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"sku":"BK-42","quantity":2}
                        """))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id")
                        .value("ord-bk-42-2"));

        then(application).should().place(command);
    }
}
```

Explanation:

1. `@WebMvcTest` initializes the controller's **MVC slice**, without running the real `DefaultOrderApplication`.
2. `@MockitoBean OrderApplication` replaces the application port so the test focuses strictly on the **web adapter**.
3. JUnit sends JSON, Spring MVC binds it to `CreateOrderRequest`, and the controller builds `PlaceOrder`.
4. `then(application).should().place(command)` verifies the command was actually dispatched to the intended interface.
5. Spring MVC serializes the result to return HTTP 201 and JSON.

This verifies **delegation behavior through the interface**. It does not prove the real service works, does not prove the database persisted anything, and cannot prevent a controller from also calling another implementation on an untested code path. That is why ArchUnit is still needed.

### Protecting Validation at the Web Boundary

```java
@Test
void invalidRequestNeverCallsApplicationApi() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"","quantity":0}
                    """))
            .andExpect(status().isBadRequest());

    then(application).shouldHaveNoInteractions();
}
```

The snippet above is an additional method **inside `OrderControllerSliceTests`**. It requires a Bean Validation starter/provider on the classpath. The goal is to confirm invalid data is never forwarded across the application boundary.

If Spring Security is present, the POST test may receive HTTP 401/403 due to missing authentication or CSRF; in that case, configure a test principal/CSRF per real policy rather than disabling all filters to get 201.

## 13. `@ApplicationModuleTest`: Running Real Services While Preserving Module Boundaries

After testing the controller in isolation, test the **entire `orders` module** with the real implementation of the application API:

```java
// src/test/java/com/acme/shop/orders/OrdersWebModuleTests.java
package com.acme.shop.orders;

import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import com.acme.shop.catalog.CatalogStock;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@ApplicationModuleTest
@AutoConfigureMockMvc
class OrdersWebModuleTests {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    CatalogStock stock;

    @Test
    void controllerUsesRealApplicationServiceThroughItsPort()
            throws Exception {

        given(stock.hasEnough("BK-42", 2)).willReturn(true);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"sku":"BK-42","quantity":2}
                        """))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id")
                        .value("ord-bk-42-2"))
                .andExpect(jsonPath("$.state")
                        .value("CREATED"));

        then(stock).should().hasEnough("BK-42", 2);
    }
}
```

Here:

- `@ApplicationModuleTest` defaults to `STANDALONE` and `webEnvironment = MOCK`, bootstrapping beans of **the `orders` module**.
- `@AutoConfigureMockMvc` provides `MockMvc`.
- `OrderController` receives the **real `OrderApplication` bean** provided by `DefaultOrderApplication` in `orders.internal`.
- `@MockitoBean CatalogStock` substitutes the `catalog` module's API port while `catalog` is not bootstrapped.
- The `stock.hasEnough(...)` assertion proves the HTTP flow runs through the real module implementation up to **the external module's public API**, without instantiating `catalog.internal`'s implementation.

```mermaid
flowchart LR
    M["MockMvc"] --> C["OrderController<br/>real"]
    C --> A["OrderApplication<br/>interface"]
    A -.-> S["DefaultOrderApplication<br/>real orders bean"]
    S --> K["CatalogStock<br/>MockitoBean"]
```

**Do not confuse the two test goals:**

| `@WebMvcTest` | `@ApplicationModuleTest` |
| --- | --- |
| Real controller + **mock `OrderApplication`** | Real controller + **real `OrderApplication` service** |
| Verifies mappings, DTOs, and calls to the application port | Verifies wiring/call flow inside the module |
| Does not need `CatalogStock` because real service does not run | Needs mocked `CatalogStock` or bootstrapped `catalog` module |
| Fast and narrow MVC slice | Broader, aligned with module boundaries |

These two test types complement each other. **Do not place `@WebMvcTest` and `@ApplicationModuleTest` on the same class**, as they are two different bootstrap mechanisms. Each test should have one clear goal.

## 14. Why `verify()` Is Still Necessary, Yet Insufficient

`ApplicationModules.verify()` checks constraints recognized by Spring Modulith, typically:

1. No **cyclic dependencies** between modules.
2. No unauthorized access to **internal types of other modules** when modules are closed.
3. Compliance with declared `allowedDependencies` limits.

Example:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

Outcomes:

| Dependency | Can `verify()` Catch Violations? | What Extra Rule Is Needed? |
| --- | --- | --- |
| `orders.internal → catalog.CatalogStock` | Valid if `catalog` API is published and obeys other constraints | No ban needed if part of intended design |
| `orders.internal → catalog.internal.DemoCatalogStock` | Yes, because it enters another module's internals | `verify()` guards cross-module boundaries |
| `orders.web → orders.internal.PublicOrderRepository` | **Not automatically**, because both are in `orders` | ArchUnit forbidding web → internal |
| `orders.web → catalog.CatalogStock` | **May be valid**, since it is another module's public API | ArchUnit forbidding web from calling external modules directly, forcing `OrderApplication` |
| Controller injects `OrderApplication` **and** a second interface in `orders` base package | Still valid at module level | JUnit constructor signature and review of allowed application ports |
| Controller uses `ApplicationContext.getBean(...)` via reflection/dynamic lookup | No guarantee all runtime targets are detected | Runtime tests, restricting service locators, and code review |

In particular, **a module's API** and **the application API contract meant for controllers** do not always coincide. The `orders` module might expose an `OrderQuery` for other modules, while the order-creation controller should only inject `OrderApplication`. That design is a **team convention** and needs corresponding tests.

## 15. Testing When the API Lives in a Named Interface

A large application may place application-facing APIs into a subpackage instead of the base package:

```text
orders/
├── package-info.java
├── application/
│   ├── package-info.java         <- @NamedInterface("application")
│   └── OrderApplication.java
├── internal/
└── web/
```

```java
// src/main/java/com/acme/shop/orders/application/package-info.java
@org.springframework.modulith.NamedInterface("application")
package com.acme.shop.orders.application;
```

This annotation publishes a **named interface of the `orders` module**; it does not turn `orders.application` into an independent application module.

Other modules can be granted access to the named interface via configuration:

```java
// Example in package-info.java of a consuming module
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: application")
package com.acme.shop.billing;
```

**However, for controllers inside `orders` itself**, a named interface annotation does not automatically restrict which classes a controller calls. ArchUnit and constructor contract tests must still be adjusted to match the desired boundary—for instance, allowing `orders.application.OrderApplication` while forbidding `orders.internal.*`.

If you are following the example structure in sections 3–13, **do not apply this new package rule simultaneously** without moving `OrderApplication` and updating imports and tests. This is an **alternative structural option**, not an instruction to add the annotation to the same sample.

## 16. Designing Quality Gates in CI

A solid quality gate should have four layers:

| Verification Layer | Tool | Goal |
| --- | --- | --- |
| **Module structure** | `ApplicationModules.of(...).verify()` | Boundaries between `orders` and `catalog` are valid |
| **Web → application rules** | ArchUnit | `orders.web` does not call `orders.internal`, nor bypass `orders` to call `catalog` |
| **Controller contract** | JUnit reflection + `@WebMvcTest` | Only approved application ports are injected; HTTP requests invoke the right API |
| **In-module integration** | `@ApplicationModuleTest` + MockMvc | Controller + real application service collaborate; external module APIs intentionally mocked |

With Gradle configured for JUnit 5 and dependencies:

```bash
./gradlew test
```

Or Maven:

```bash
./mvnw test
```

In CI, ensure architecture tests, slice tests, and module tests are all included in **tasks/profiles that actually execute**. If integration tests use Testcontainers, databases, or brokers in a separate task, configure the quality gate to run that task as well on relevant changes.

### Example of an Intentionally Violating Pull Request

Suppose a developer edits `OrderController` to directly call a public repository in `orders.internal.persistence`:

| Test | Possible Observed Outcome | Meaning |
| --- | --- | --- |
| `ApplicationModules.verify()` | Still green | The dependency is **inside `orders`** |
| ArchUnit `webAdapterMustNotDependOnOrdersImplementation` | **Red** | Web adapter is accessing internal implementation |
| `controllerInjectsOnlyPublishedApplicationPort` | **Red** if constructor changed | Controller added an out-of-contract dependency |
| `@WebMvcTest` | Likely red from missing mock or changed calls | Interaction contract with application port changed |
| `@ApplicationModuleTest` | Might stay green if flow still returns right response | Functional testing does not replace architectural boundaries |

Do not change tests just to "turn green again" by allowing all `internal` packages. Decide: is the new dependency architecturally sound? If a new application use case is needed, extend the **public application API** and update checks per the architectural decision.

### When Adding a New Endpoint

When the team adds `GET /orders/{id}`, design an `OrderQuery` as a query API instead of letting the controller inject a repository:

```java
// Example new public application API in com.acme.shop.orders
package com.acme.shop.orders;

import java.util.Optional;

public interface OrderQuery {
    Optional<OrderReceipt> findById(String id);
}
```

After approving the new use case:

1. Update the API inventory if locking down the list of public types.
2. Update the constructor rule to permit `OrderApplication` and `OrderQuery`, rather than banning all new dependencies.
3. Keep the ArchUnit rule forbidding controllers from referencing `orders.internal`.
4. Add `@WebMvcTest` and `@ApplicationModuleTest` for the new endpoint.

Quality gates should **protect intentional architecture**, not turn every legitimate API evolution into an unresolvable failure.

## 17. Diagnosing Common Confusions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `verify()` passes yet controller injects repository | Repository and controller are both in `orders` | Add web → internal ArchUnit rule and constructor contract |
| `public` class in `orders.internal` mistaken for API | Confusing Java visibility with Spring Modulith API | Inspect base package/named interfaces; don't rely on `public` alone |
| Interface placed in `orders.application` unusable by other modules | Subpackages are internal by default | Publish named interface or move API to base package |
| Controller in `orders.web` still serves HTTP requests | Java module API and HTTP API are separate surfaces | Understand that internal controller types can still serve routes |
| `@WebMvcTest` cannot find `OrderApplication` | MVC slice does not bootstrap business services | Use `@MockitoBean OrderApplication` |
| `@ApplicationModuleTest` missing `CatalogStock` bean | `STANDALONE` does not bootstrap `catalog` | Use `@MockitoBean CatalogStock` or expand bootstrap purposefully |
| HTTP tests pass while ArchUnit fails | Endpoint works functionally yet bypasses layer boundaries | Fix dependency so controller calls application port |
| ArchUnit fails after valid refactoring | Packages/APIs or rules changed per new decision | Review contract and update tests with rationale |
| Validation test returns 403 instead of 400 | Spring Security/CSRF runs before validation | Supply appropriate principal/CSRF instead of disabling security arbitrarily |
| Module tests pass yet database/events fail in production | Sample uses mocks or no persistence | Add transaction, event, database, and integration tests |
| Controller uses reflection/service locator missed by ArchUnit | Static analysis has limits for dynamic dependencies | Avoid unnecessary service locators; add code review and runtime tests |

### Investigation Workflow

1. **Inspect constructor dependencies and imports** of the controller. Is there `OrderApplication`, or are there implementations/repositories?
2. **Confirm module ownership** with `ApplicationModules.getModuleByType(...)` and check `verify()`.
3. **Run ArchUnit** for web → internal and web → external module rules per contract.
4. **Run MVC slice tests** to confirm requests invoke the right application port.
5. **Run module integration tests** to confirm the controller collaborates with real module services.
6. **If side effects exist**, run corresponding database, event, and integration tests.

## 18. Hands-On Exercise

**Scenario:** The team is reviewing the `orders` module. A developer wants to shorten the code by injecting a repository or `CatalogStock` directly into `OrderController`. You need to design tests allowing the controller to call **only published and approved application APIs**.

**Tasks:**

1. Create `ShopApplication`, the `orders` and `catalog` modules, and the package tree from section 3.
2. Create `OrderApplication`, `PlaceOrder`, and `OrderReceipt` in the `orders` base package; put the implementation in `orders.internal`.
3. Create `OrderController` in `orders.web`, injecting only `OrderApplication`.
4. Write `ModuleArchitectureTests` to verify controller/interface ownership and run `verify()`.
5. Write an ArchUnit rule forbidding `orders.web → orders.internal`; add a rule forbidding `orders.web → catalog` if that matches team policy.
6. Write `OrderControllerSignatureTests` asserting only a constructor with parameter `OrderApplication` exists.
7. Use `@WebMvcTest(OrderController.class)` and `@MockitoBean OrderApplication`; send a JSON POST, assert 201, and verify `place(PlaceOrder)` was invoked.
8. Use `@ApplicationModuleTest` + `MockMvc`, mocking `CatalogStock` to test the controller with `orders`'s real implementation.
9. On a practice branch, create `public PublicOrderRepository` in `orders.internal`, and make the controller depend on it directly. Observe that **`verify()` may still pass**, while ArchUnit and constructor rules fail. Restore the proper boundary.
10. Try injecting `CatalogStock` directly into the controller; compare `verify()` and the web → catalog rule results.
11. Add a new query API `OrderQuery` for a real use case; update the inventory/constructor assertions **intentionally** and rerun CI.
12. If the module persists orders to a database or publishes `OrderPlaced`, create additional persistence/transaction and event tests; do not treat HTTP 201 as proof those tasks completed.

**Completion criteria:** You can explain why `public` alone is insufficient to define an application API; write rules forbidding controllers from referencing implementations; test both controller signatures and behavior; show why same-module code still needs layering policies beyond `verify()`; and integrate these checks into quality gates.

## 19. Self-Check Questions

1. Does a `public OrderRepository` class in `orders.internal` automatically become a Spring Modulith published API?
2. Why might `verify()` not reject a controller directly calling a repository when both reside in `orders`?
3. What is the difference between **Java public**, **application module API**, and **application use-case API**?
4. What does the ArchUnit rule `noClasses().that().resideInAPackage("..orders.web..").should().dependOnClassesThat().resideInAPackage("..orders.internal..")` protect?
5. Why is it useful to check `OrderController`'s constructor even when ArchUnit already forbids importing `internal`?
6. What does `@WebMvcTest` with `@MockitoBean OrderApplication` prove that `ApplicationModules.getModuleByType(...)` cannot prove?
7. How does `@ApplicationModuleTest` with `@MockitoBean CatalogStock` differ from `@WebMvcTest` mocking `OrderApplication`?
8. How do named interfaces let **other** modules access an API in a subpackage? Do they automatically prevent same-module controllers from accessing internals?
9. Why can't an HTTP 201 test replace architecture, event, or transaction tests?
10. When adding `OrderQuery` for a new use case, which quality gate rules should be updated and which should remain unchanged?

## Summary

To **verify controllers call only public application APIs**, you need more than a single HTTP test or `ApplicationModules.verify()`. Spring Modulith defines module APIs via **base packages/named interfaces** and verifies boundaries **between modules**, without automatically enforcing **controller → application interface → internal implementation** layering inside the same module. Place use-case contracts like `OrderApplication` in the published API, and have controllers inject interfaces rather than repositories or implementations. Use **ArchUnit** to block web adapters from referencing `internal`/external modules, **JUnit** to lock dependency signatures, **`@WebMvcTest`** to confirm calls through the application port, and **`@ApplicationModuleTest`** to test real wiring inside the module. Run everything in CI alongside `verify()`, and add event, database, and integration tests when modules have corresponding runtime behavior.

### References

- [Spring Modulith — Fundamentals: Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [ArchUnit — User Guide: Package Dependency Checks](https://www.archunit.org/userguide/html/000_Index.html#_package_dependency_checks)
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
